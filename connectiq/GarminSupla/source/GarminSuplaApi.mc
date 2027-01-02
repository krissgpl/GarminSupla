import Toybox.Application;
import Toybox.Communications;
import Toybox.Lang;
import Toybox.PersistedContent;
import Toybox.System;
import Toybox.Timer;

typedef WebResponseData as
    Null or
    Lang.Dictionary or
    Lang.String or
    PersistedContent.Iterator;

class GarminSuplaApi {

    private const POLL_INTERVAL_MS = 3000;
	private const CONFIG_REFRESH_INTERVAL_MS = 5000;
	private const WIFI_REFRESH_GRACE_MS = 10000;
    private const WIFI_REFRESH_RETRY_MS = 1000;

	private var _baseUrl;
    private var _view;
    private var _pairingId = null;
    private var _pollTimer;
    private var _pollInProgress = false;

	private var _configTimer;
    private var _checkingToken = null;
    private var _limitedAt = null;

    function pauseMs() as Lang.Number {
        // Cover the server's 60 s window and stagger simultaneous retries.
        return 62000 + (System.getTimer() & 1023);
    }

    function delayMs() as Lang.Number {
        if (_limitedAt == null) { return 0; }
        var elapsed = System.getTimer() - _limitedAt;
        if (elapsed < 0 || elapsed >= 62000) {
            _limitedAt = null;
            return 0;
        }
        return 62000 - elapsed;
    }

    // One verification at a time. Never replay a command.
    function confirmRejection() as Void {
        if (_checkingToken != null) { return; }
        var t = Application.Storage.getValue("watch_token");
        if (!(t instanceof Lang.String)) { return; }
        stopConfigPolling();
        _checkingToken = t;
        verifyWatch(t);
    }

    function throttle() as Void {
        _limitedAt = System.getTimer();
        _configTimer.stop();
        _configTimer.start(method(:retryVerifyWatch), pauseMs(), false);
    }
	private var _configInProgress = false;
	private var _ignoreNextConfigResponse = false;
	private var _wifiRefreshStartedAt = null;
	private var _wifiAvailable = null;


function reloadServerUrl() as Void {

    var serverUrl =
        Application.Properties.getValue(
            "serverUrl"
        );

    var value = serverUrl.toString();

    while (
        value.length() > 0
        && value.substring(
            value.length() - 1,
            value.length()
        ).equals("/")
    ) {
        value = value.substring(
            0,
            value.length() - 1
        );
    }

    if (value.length() == 0) {
        _baseUrl = null;
        return;
    }

    // Watch API uses HTTPS port 8008.
    // Avoid appending the port twice.
    if (
        value.length() < 5
        || !value.substring(
            value.length() - 5,
            value.length()
        ).equals(":8008")
    ) {
        value = value + ":8008";
    }

    _baseUrl = value + "/api/v1";
}

    function initialize(view) {
        _view = view;

		reloadServerUrl();

        _pollTimer = new Timer.Timer();
		_configTimer = new Timer.Timer();
    }

	function getSystemLanguageCode(
		language
	) as Lang.String {

		switch (language) {
			case System.LANGUAGE_ARA:
				return "ara";
			case System.LANGUAGE_BUL:
				return "bul";
			case System.LANGUAGE_CES:
				return "ces";
			case System.LANGUAGE_CHS:
				return "chs";
			case System.LANGUAGE_CHT:
				return "cht";
			case System.LANGUAGE_DAN:
				return "dan";
			case System.LANGUAGE_DEU:
				return "deu";
			case System.LANGUAGE_DUT:
				return "dut";
			case System.LANGUAGE_ENG:
				return "eng";
			case System.LANGUAGE_EST:
				return "est";
			case System.LANGUAGE_FIN:
				return "fin";
			case System.LANGUAGE_FRE:
				return "fre";
			case System.LANGUAGE_GRE:
				return "gre";
			case System.LANGUAGE_HEB:
				return "heb";
			case System.LANGUAGE_HRV:
				return "hrv";
			case System.LANGUAGE_HUN:
				return "hun";
			case System.LANGUAGE_IND:
				return "ind";
			case System.LANGUAGE_ITA:
				return "ita";
			case System.LANGUAGE_JPN:
				return "jpn";
			case System.LANGUAGE_KOR:
				return "kor";
			case System.LANGUAGE_LAV:
				return "lav";
			case System.LANGUAGE_LIT:
				return "lit";
			case System.LANGUAGE_NOB:
				return "nob";
			case System.LANGUAGE_POL:
				return "pol";
			case System.LANGUAGE_POR:
				return "por";
			case System.LANGUAGE_RON:
				return "ron";
			case System.LANGUAGE_RUS:
				return "rus";
			case System.LANGUAGE_SLO:
				return "slo";
			case System.LANGUAGE_SLV:
				return "slv";
			case System.LANGUAGE_SPA:
				return "spa";
			case System.LANGUAGE_SWE:
				return "swe";
			case System.LANGUAGE_THA:
				return "tha";
			case System.LANGUAGE_TUR:
				return "tur";
			case System.LANGUAGE_UKR:
				return "ukr";
			case System.LANGUAGE_VIE:
				return "vie";
			case System.LANGUAGE_ZSM:
				return "zsm";
		}

		return "unknown";
	}

	function resolveApplicationLanguage(
		preference
	) as Lang.String {

		if (
			preference instanceof Lang.String
			&& preference.equals("pl")
		) {
			return "pl";
		}

		if (
			preference instanceof Lang.String
			&& preference.equals("en")
		) {
			return "en";
		}

		var systemLanguage =
			System.getDeviceSettings().systemLanguage;

		if (
			systemLanguage
			== System.LANGUAGE_POL
		) {
			return "pl";
		}

		return "en";
	}

	function storeApplicationLanguageFromConfig(
		config
	) as Void {

		if (!(config instanceof Lang.Dictionary)) {
			return;
		}

		var preference =
			config["application_language"];

		var effectiveLanguage =
			resolveApplicationLanguage(
				preference
			);

		Application.Storage.setValue(
			"application_language",
			effectiveLanguage
		);

		System.println(
			"Application language: "
			+ effectiveLanguage
		);
	}

    function configValueEquals(
        left,
        right
    ) as Lang.Boolean {

        if (
            left == null
            || right == null
        ) {
            return left == null
                && right == null;
        }

        return left.toString()
            .equals(right.toString());
    }

    function updateStoredWifiConfig(
        config
    ) as Void {

		if (!isWifiAvailable()) {

			System.println(
				"WIFI snapshot update skipped: WIFI not available"
			);

			return;
		}

        if (!(config instanceof Lang.Dictionary)) {
            return;
        }

        var storedConfig =
            Application.Storage.getValue(
                "wifi_sync_config"
            );

        var shouldStore = false;

        if (!(storedConfig instanceof Lang.Dictionary)) {

            shouldStore = true;

        } else if (
            !configValueEquals(
                storedConfig["configured"],
                config["configured"]
            )
            || !configValueEquals(
                storedConfig["application_language"],
                config["application_language"]
            )
        ) {

            shouldStore = true;

        } else {

            var storedItems =
                storedConfig["items"];

            var liveItems =
                config["items"];

            if (
                !(storedItems instanceof Lang.Array)
                || !(liveItems instanceof Lang.Array)
                || storedItems.size()
                    != liveItems.size()
            ) {

                shouldStore = true;

            } else {

                for (
                    var index = 0;
                    index < liveItems.size();
                    index += 1
                ) {

                    var storedItem =
                        storedItems[index];

                    var liveItem =
                        liveItems[index];

                    if (
                        !(storedItem instanceof Lang.Dictionary)
                        || !(liveItem instanceof Lang.Dictionary)
                    ) {

                        shouldStore = true;
                        break;
                    }

                    if (
                        !configValueEquals(
                            storedItem["id"],
                            liveItem["id"]
                        )
                        || !configValueEquals(
                            storedItem["type"],
                            liveItem["type"]
                        )
                        || !configValueEquals(
                            storedItem["name"],
                            liveItem["name"]
                        )
                        || !configValueEquals(
                            storedItem["icon"],
                            liveItem["icon"]
                        )
                        || !configValueEquals(
                            storedItem["status_enabled"],
                            liveItem["status_enabled"]
                        )
                        || !configValueEquals(
                            storedItem["confirmation_required"],
                            liveItem["confirmation_required"]
                        )
                    ) {

                        shouldStore = true;
                        break;
                    }
                }
            }
        }

        if (!shouldStore) {
            return;
        }

        Application.Storage.setValue(
            "wifi_sync_config",
            config
        );

        System.println(
            "Updated WIFI config snapshot"
        );
    }

	function getWatchMetadata()
		as Lang.Dictionary {

		var deviceSettings =
			System.getDeviceSettings();

		var firmwareVersion =
			deviceSettings.firmwareVersion;

		var connectIqVersion =
			deviceSettings.monkeyVersion;

		var metadata = {
			"part_number" =>
				deviceSettings.partNumber,

			"firmware_version" =>
				Lang.format(
					"$1$.$2$",
					firmwareVersion
				),

			"connect_iq_version" =>
				Lang.format(
					"$1$.$2$.$3$",
					connectIqVersion
				),

			"system_language" =>
				getSystemLanguageCode(
					deviceSettings.systemLanguage
				),

			"app_version" =>
				Application.loadResource(
					Rez.Strings.AboutVersion
				).toString()
		};

		var deviceId =
			deviceSettings.uniqueIdentifier;

		if (deviceId != null) {
			metadata["device_id"] =
				deviceId;
		}

		return metadata;
	}

    function isWifiRefreshGraceActive()
        as Lang.Boolean {

        if (_wifiRefreshStartedAt == null) {
            return false;
        }

        var elapsed =
            System.getTimer()
            - _wifiRefreshStartedAt;

        if (
            elapsed < 0
            || elapsed >= WIFI_REFRESH_GRACE_MS
        ) {
            _wifiRefreshStartedAt = null;

            return false;
        }

        return true;
    }

    function scheduleWifiConfigRetry() as Void {

        _configTimer.stop();

        _configTimer.start(
            method(:refreshConfig),
            WIFI_REFRESH_RETRY_MS,
            false
        );
    }

    function scheduleWifiVerifyRetry() as Void {

        _configTimer.stop();

        _configTimer.start(
            method(:retryVerifyWatch),
            WIFI_REFRESH_RETRY_MS,
            false
        );
    }

	function startWifiRefresh() as Void {

		System.println(
			"Starting WIFI refresh"
		);

		if (!(Communications has :startSync)) {

			System.println(
				"WIFI sync not supported"
			);

			return;
		}

        _wifiRefreshStartedAt =
            System.getTimer();

		Communications.startSync();
	}

	function sendMetadata() as Void {

		var token =
			Application.Storage.getValue(
				"watch_token"
			);

		if (token == null) {

			System.println(
				"Cannot send watch metadata: no watch token"
			);

			loadConfig();

			return;
		}

		var url =
			_baseUrl + "/watch/metadata";

		var params =
			getWatchMetadata();

		var options = {
			:method =>
				Communications.HTTP_REQUEST_METHOD_PUT,

			:headers => {
				"Authorization" =>
					"Bearer " + token.toString(),

				"Content-Type" =>
					Communications.REQUEST_CONTENT_TYPE_JSON
			},

			:responseType =>
				Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
		};

		System.println(
			"PUT " + url
		);


		Communications.makeWebRequest(
			url,
			params,
			options,
			method(:onMetadataResponse)
		);
	}

	function onMetadataResponse(
		responseCode as Lang.Number,
		data as WebResponseData
	) as Void {

		System.println(
			"Watch metadata HTTP: "
			+ responseCode
		);

		if (responseCode == 429) {
            throttle();

            return;
        }

        if (responseCode == 401) {
            confirmRejection();
            return;
        }

		if (responseCode != 200) {
			System.println(
				"Unable to update watch metadata"
			);
		}

		loadConfig();
	}

	function start() as Void {

		if (_baseUrl == null) {
			System.println(
				"GarminSupla server URL not configured"
			);

			_view.setServerNotConfigured();

			return;
		}

		var token =
			Application.Storage.getValue(
				"watch_token"
			);

		if (token == null) {

			System.println(
				"No stored watch token"
			);

			startPairing();
			return;
		}

		System.println(
			"Stored watch token found"
		);

		verifyWatch(
			token.toString()
		);
	}

	function verifyWatch(token as Lang.String) as Void {
        if (delayMs() > 0) {
            _checkingToken = null;
            _configTimer.stop();
            _configTimer.start(method(:retryVerifyWatch), pauseMs(), false);
            return;
        }

		var url =
			_baseUrl + "/watch/me";

		var options = {
			:method =>
				Communications.HTTP_REQUEST_METHOD_GET,

			:headers => {
				"Authorization" =>
					"Bearer " + token
			},

			:responseType =>
				Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
		};

		System.println(
			"GET " + url
		);

		Communications.makeWebRequest(
			url,
			{},
			options,
			(_checkingToken == null ? method(:onVerifyWatchResponse) : method(:onConfirmResponse))
		);
	}

	function loadConfig() as Void {
        if (_checkingToken != null) { return; }
        if (delayMs() > 0) {
            scheduleNextConfigRefresh();
            return;
        }

		 if (_configInProgress) {
			return;
		}

		var token =
			Application.Storage.getValue(
				"watch_token"
			);

		if (token == null) {
			clearCredentials();
			startPairing();
			return;
		}

		var url =
			_baseUrl + "/watch/config";

		var options = {
			:method =>
				Communications.HTTP_REQUEST_METHOD_GET,

			:headers => {
				"Authorization" =>
					"Bearer " + token.toString()
			},

			:responseType =>
				Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
		};

		_configInProgress = true;

		Communications.makeWebRequest(
			url,
			{},
			options,
			method(:onConfigResponse)
		);
	}

	function scheduleNextConfigRefresh() as Void {

		_configTimer.stop();

		_configTimer.start(
			method(:refreshConfig),
			CONFIG_REFRESH_INTERVAL_MS,
			false
		);
	}

	function refreshConfig() as Void {

		if (_configInProgress) {
			scheduleNextConfigRefresh();
			return;
		}

		loadConfig();
	}

	function stopConfigPolling() as Void {

		_configTimer.stop();
		_configInProgress = false;
	}

	function onConfigResponse(
		responseCode as Lang.Number,
		data as WebResponseData
	) as Void {

		System.println(
			"Watch config HTTP: "
			+ responseCode
		);

		_configInProgress = false;

		if (_ignoreNextConfigResponse) {

			_ignoreNextConfigResponse = false;

			System.println(
				"Ignoring stale watch config response after action"
			);

			scheduleNextConfigRefresh();

			return;
		}

		if (
			responseCode == 200
			&& data instanceof Lang.Dictionary
		) {

			storeApplicationLanguageFromConfig(
				data
			);

			updateStoredWifiConfig(
				data
			);

			_wifiRefreshStartedAt = null;

			var configured =
				data["configured"];

			var items =
				data["items"];

			if (
				configured == true
				&& items instanceof Lang.Array
				&& items.size() > 0
			) {

				System.println(
					"Watch config loaded: "
					+ items.size()
					+ " item(s)"
				);


				_view.setConfiguredItems(
					items
				);

				scheduleNextConfigRefresh();

				return;
			}

			System.println(
				"Watch has no configured items"
			);

			_view.setNotConfigured();

			scheduleNextConfigRefresh();

			return;
		}

		if (responseCode == 429) {
            throttle();

            return;
        }

        if (responseCode == 401) {
            confirmRejection();
            return;
        }

		System.println(
			"Unable to load watch config"
		);

        if (loadStoredWifiConfig()) {

            System.println(
                "Watch config restored from WIFI snapshot"
            );

            _wifiRefreshStartedAt = null;

            scheduleNextConfigRefresh();

            return;
        }

        if (isWifiRefreshGraceActive()) {

            System.println(
                "Keeping current view while WIFI refresh completes"
            );

            scheduleWifiConfigRetry();

            return;
        }

        _view.setError();

        scheduleNextConfigRefresh();
	}

	function clearCredentials() as Void {
        Application.Storage.deleteValue("wifi_sync_config");
        Application.Storage.deleteValue("wifi_sync_pending_action");

		Application.Storage.deleteValue(
			"watch_id"
		);

		Application.Storage.deleteValue(
			"watch_token"
		);

		System.println(
			"Stored watch credentials cleared"
		);
	}

	function isWifiAvailable() as Lang.Boolean {

		if (_wifiAvailable != null) {
			return _wifiAvailable == true;
		}

		var connectionInfo =
			System.getDeviceSettings()
				.connectionInfo;

		_wifiAvailable =
			connectionInfo.hasKey(:wifi);

		System.println(
			"WIFI available: "
			+ _wifiAvailable
		);

		return _wifiAvailable == true;
	}

	function loadStoredWifiConfig() as Lang.Boolean {

        if (!isWifiAvailable()) {

            System.println(
                "Stored WIFI config ignored: WIFI not available"
            );

            return false;
        }

		var storedConfig =
			Application.Storage.getValue(
				"wifi_sync_config"
			);

		if (!(storedConfig instanceof Lang.Dictionary)) {

			System.println(
				"No stored WIFI sync config"
			);

			return false;
		}

		storeApplicationLanguageFromConfig(
			storedConfig
		);

		var configured =
			storedConfig["configured"];

		var items =
			storedConfig["items"];

		if (
			configured != true
			|| !(items instanceof Lang.Array)
			|| items.size() == 0
		) {

			System.println(
				"Stored WIFI sync config invalid"
			);

			return false;
		}

		System.println(
			"Using stored WIFI sync config: "
			+ items.size()
			+ " item(s)"
		);

		_view.setStoredWifiItems(
			items
		);

		return true;
	}

	function scheduleVerifyRetry() as Void {

		_configTimer.stop();

		_configTimer.start(
			method(:retryVerifyWatch),
			CONFIG_REFRESH_INTERVAL_MS,
			false
		);
	}

	function retryVerifyWatch() as Void {

		var token =
			Application.Storage.getValue(
				"watch_token"
			);

		if (token == null) {
			startPairing();
			return;
		}

		verifyWatch(
			token.toString()
		);
	}

	function onConfirmResponse(code as Lang.Number, data as WebResponseData) as Void {
        var checked = _checkingToken;
        _checkingToken = null;
        if (!(checked instanceof Lang.String)
            || !checked.equals(Application.Storage.getValue("watch_token"))) {
            return;
        }
        if (code == 401 && data instanceof Lang.Dictionary
            && data["detail"] instanceof Lang.String
            && data["detail"].equals("Invalid watch token.")) {
            clearCredentials();
            startPairing();
            return;
        }
        if (code == 429) {
            throttle();
            return;
        }
        if (code == 200) {
            scheduleNextConfigRefresh();
        } else {
            scheduleVerifyRetry();
        }
    }

    function onVerifyWatchResponse(
		responseCode as Lang.Number,
		data as WebResponseData
	) as Void {

		System.println(
			"Watch verification HTTP: "
			+ responseCode
		);

		if (responseCode == 200) {

			System.println(
				"Stored watch credentials valid"
			);

			sendMetadata();

			return;
		}

		if (responseCode == 429) {
            throttle();

            return;
        }

        if (responseCode == 401) {
            confirmRejection();
            return;
        }

		System.println(
			"Watch verification failed"
		);

        if (loadStoredWifiConfig()) {

            System.println(
                "Watch view restored from WIFI snapshot"
            );

            _wifiRefreshStartedAt = null;

            scheduleVerifyRetry();

            return;
        }

        if (isWifiRefreshGraceActive()) {

            System.println(
                "Keeping current view while WIFI refresh completes"
            );

            scheduleWifiVerifyRetry();

            return;
        }

        _view.setError();

        scheduleVerifyRetry();

	}

    function startPairing() as Void {

		stopConfigPolling();

		_view.prepareForPairing();

        var url = _baseUrl + "/watch/pair";

        var options = {
            :method =>
                Communications.HTTP_REQUEST_METHOD_POST,

            :headers => {
                "Content-Type" =>
                    Communications.REQUEST_CONTENT_TYPE_JSON
            },

            :responseType =>
                Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
        };

        System.println(
            "POST " + url
        );

        Communications.makeWebRequest(
            url,
            {},
            options,
            method(:onPairingResponse)
        );
    }

	function onPairingResponse(
        responseCode as Lang.Number,
        data as WebResponseData
    ) as Void {

        System.println(
            "Pairing HTTP status: "
            + responseCode
        );


        if (responseCode == 429) {
            _pollTimer.stop();
            _pollTimer.start(method(:startPairing), pauseMs(), false);
            return;
        }

        if (
            responseCode == 200
            && data instanceof Lang.Dictionary
        ) {

            var code = data["code"];
            var pairingId = data["pairing_id"];

            if (
                code != null
                && pairingId != null
            ) {

                _pairingId =
                    pairingId.toString();

                _view.setPairingCode(
                    code.toString()
                );

                startPolling();

                return;
            }
        }

        _view.setError();
    }

	function scheduleNextPoll() as Void {

		_pollTimer.stop();

		_pollTimer.start(
			method(:pollPairing),
			POLL_INTERVAL_MS,
			false
		);
	}

    function startPolling() as Void {

        if (_pairingId == null) {
            return;
        }

        System.println(
            "Starting pairing polling"
        );

        scheduleNextPoll();
    }

    function stopPolling() as Void {

        _pollTimer.stop();
        _pollInProgress = false;

        System.println(
            "Pairing polling stopped"
        );
    }

    function pollPairing() as Void {

        if (
            _pairingId == null
            || _pollInProgress
        ) {
            return;
        }

        _pollInProgress = true;

        var url =
            _baseUrl
            + "/watch/pair/"
            + _pairingId;

        var options = {
            :method =>
                Communications.HTTP_REQUEST_METHOD_GET,

            :responseType =>
                Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
        };

        System.println(
            "GET pairing status"
        );

        Communications.makeWebRequest(
            url,
            {},
            options,
            method(:onPairingStatusResponse)
        );
    }

	function consumePairing() as Void {

		if (_pairingId == null) {
			_view.setError();
			return;
		}

		var url =
			_baseUrl
			+ "/watch/pair/"
			+ _pairingId
			+ "/consume";

		var options = {
			:method =>
				Communications.HTTP_REQUEST_METHOD_POST,

			:headers => {
				"Content-Type" =>
					Communications.REQUEST_CONTENT_TYPE_JSON
			},

			:responseType =>
				Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
		};

		System.println(
			"POST pairing consume"
		);

		Communications.makeWebRequest(
			url,
			{},
			options,
			method(:onConsumeResponse)
		);
	}

	function onConsumeResponse(
		responseCode as Lang.Number,
		data as WebResponseData
	) as Void {

		System.println(
			"Consume HTTP status: "
			+ responseCode
		);


		if (responseCode == 429) {
            _pollTimer.stop();
            _pollTimer.start(method(:pollPairing), pauseMs(), false);
            return;
        }

        if (responseCode == 404) {

			System.println(
				"Pairing session expired before consume; requesting new code"
			);

			_pairingId = null;

			startPairing();

			return;
		}

		if (
			responseCode == 200
			&& data instanceof Lang.Dictionary
		) {

			var watchId =
				data["watch_id"];

			var token =
				data["token"];

			if (
				watchId != null
				&& token != null
			) {

				Application.Storage.setValue(
					"watch_id",
					watchId.toString()
				);

				Application.Storage.setValue(
					"watch_token",
					token.toString()
				);

				System.println(
					"Watch credentials saved"
				);

				_pairingId = null;

				_view.setAuthenticated();

				sendMetadata();

				return;
			}
		}

		System.println(
			"Invalid consume response"
		);

		_view.setError();
	}

	function onPairingStatusResponse(
		responseCode as Lang.Number,
		data as WebResponseData
	) as Void {

		_pollInProgress = false;

		System.println(
			"Pairing status HTTP: "
			+ responseCode
		);

		System.println(
			"Pairing status response: "
			+ data
		);

		if (responseCode == 429) {
            _pollTimer.stop();
            _pollTimer.start(method(:pollPairing), pauseMs(), false);
            return;
        }

        if (responseCode == 404) {

			System.println(
				"Pairing session expired; requesting new code"
			);

			stopPolling();

			_pairingId = null;

			startPairing();

			return;
		}

		if (
			responseCode == 200
			&& data instanceof Lang.Dictionary
		) {

			var pairingStatus =
				data["status"];

			if (pairingStatus != null) {

				var statusText =
					pairingStatus.toString();

				System.println(
					"Pairing status: "
					+ statusText
				);

				if (statusText.equals("pending")) {

					System.println(
						"Pairing still pending"
					);

					scheduleNextPoll();
					return;
				}

				if (statusText.equals("approved")) {

					System.println(
						"Pairing approved"
					);

					stopPolling();

					_view.setPairingApproved();

					consumePairing();

					return;
				}
			}
		}

		System.println(
			"Invalid pairing status response"
		);

		stopPolling();
		_view.setError();
	}

	function executeAction(
        itemId as Lang.String,
        action as Lang.String
    ) as Void {

        if (delayMs() > 0 || _checkingToken != null) {
            _view.setError();
            return;
        }

        var token =
            Application.Storage.getValue(
                "watch_token"
            );

        if (token == null) {
            System.println(
                "Cannot execute action: no watch token"
            );

            _view.setError();
            return;
        }

		if (_view.isUsingStoredWifiConfig()) {

			System.println(
				"Executing action through WIFI sync: "
				+ action
			);

			if (!(Communications has :startSync)) {

				System.println(
					"WIFI sync not supported"
				);

				_view.setError();

				return;
			}

			Application.Storage.setValue(
				"wifi_sync_pending_action",
				{
					"item_id" => itemId,
					"action" => action
				}
			);

			System.println(
				"WIFI sync pending action stored"
			);

			Communications.startSync();

			return;
		}

        var url =
            _baseUrl + "/watch/action";

        var params = {
            "item_id" => itemId,
            "action" => action
        };

        var options = {
            :method =>
                Communications.HTTP_REQUEST_METHOD_POST,

            :headers => {
                "Authorization" =>
                    "Bearer " + token.toString(),

                "Content-Type" =>
                    Communications.REQUEST_CONTENT_TYPE_JSON
            },

            :responseType =>
                Communications.HTTP_RESPONSE_CONTENT_TYPE_JSON
        };

        System.println(
            "POST " + url
        );

		_view.setActionSending();

		if (_configInProgress) {
			System.println(
				"Config request in progress during action; "
				+ "next config response will be ignored"
			);

			_ignoreNextConfigResponse = true;
		}

        Communications.makeWebRequest(
            url,
            params,
            options,
            method(:onActionResponse)
        );
    }

    function onActionResponse(
        responseCode as Lang.Number,
        data as WebResponseData
    ) as Void {

        System.println(
            "Watch action HTTP: "
            + responseCode
        );

        System.println(
            "Watch action response: "
            + data
        );

        if (
            responseCode == 200
            && data instanceof Lang.Dictionary
        ) {
            var success = data["success"];

            if (success == true) {
                System.println(
                    "Watch action succeeded"
                );

				var itemType =
					_view.getItemType();

				_view.applyToggleState();

				_view.setActionSuccess();

				if (
					itemType != null
					&& (
						itemType.equals("light")
						|| itemType.equals("switch")
					)
				) {
					scheduleNextConfigRefresh();
				} else {
					loadConfig();
				}

				return;

            }
        }

        if (responseCode == 429) {
            throttle();
            _view.setError();
            return;
        }

        if (responseCode == 401) {
            confirmRejection();
            return;
        }

        System.println(
            "Watch action failed"
        );

        _view.setError();
    }

}
