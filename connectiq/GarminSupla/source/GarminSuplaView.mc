import Toybox.Application;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.System;
import Toybox.Timer;
import Toybox.WatchUi;

class GarminSuplaView extends WatchUi.View {

    private var _pairingCode = null;
	private var _serverNotConfigured = false;
    private var _status = null;
	private var _itemId = null;
	private var _itemType = null;
	private var _itemName = null;
	private var _confirmationRequired = true;
	private var _statusTimer;
	private var _items = [];
	private var _selectedIndex = 0;
	private var _itemConnected = false;
	private var _itemState = "unknown";
	private var _usingStoredWifiConfig = false;
	private var _itemIcon = "default";
	private var _doubleSwingGateClosedBitmap = null;
	private var _doubleSwingGateOpenedBitmap = null;
	private var _doubleSwingGateUnknownBitmap = null;
	private var _doubleSwingGateOfflineBitmap = null;
	private var _slidingGateClosedBitmap = null;
	private var _slidingGateOpenedBitmap = null;
	private var _slidingGateUnknownBitmap = null;
	private var _slidingGateOfflineBitmap = null;
	private var _lightOnBitmap = null;
	private var _lightOffBitmap = null;
	private var _lightUnknownBitmap = null;
	private var _lightOfflineBitmap = null;
	private var _switchOnBitmap = null;
	private var _switchOffBitmap = null;
	private var _switchUnknownBitmap = null;
	private var _switchOfflineBitmap = null;
	private var _rollerShutterOpenedBitmap = null;
	private var _rollerShutterPartialBitmap = null;
	private var _rollerShutterClosedBitmap = null;
	private var _rollerShutterOfflineBitmap = null;
	private var _rollerShutterUnknownBitmap = null;
	private var _awningClosedBitmap = null;
	private var _awningPartiallyOpenedBitmap = null;
	private var _awningOpenedBitmap = null;
	private var _awningOfflineBitmap = null;
	private var _awningUnknownBitmap = null;
	private var _garageGateClosedBitmap = null;
	private var _garageGateOpenedBitmap = null;
	private var _garageGateOfflineBitmap = null;
	private var _garageGateUnknownBitmap = null;
	private var _sceneBitmap = null;
	private var _sceneOfflineBitmap = null;
	private var _sceneUnknownBitmap = null;
	private var _watchBackgroundBitmap = null;
	private var _connectionStatusOnline = null;
	private var _connectionStatusOffline = null;
	private var _connectionStatusCached = null;
	private var _pairingConfigureServer = null;
	private var _pairingTitle = null;
	private var _pairingEnterCode = null;
	private var _pairingInGarminSupla = null;
	private var _statusConnecting = null;
	private var _statusWaitingForPairing = null;
	private var _statusPairingApproved = null;
	private var _statusWatchConnected = null;
	private var _statusConnectionError = null;
    private var _statusConnected = null;
    private var _statusConfigureGarminSupla = null;
    private var _statusSending = null;
    private var _statusActionSent = null;
    private var _itemStateOpenedText = null;
    private var _itemStateClosedText = null;
    private var _itemStateLightOnText = null;
    private var _itemStateLightOffText = null;
    private var _itemStateSwitchOnText = null;
    private var _itemStateSwitchOffText = null;
    private var _itemStateCollapsedText = null;
    private var _itemStateExpandedText = null;
    private var _itemStateUnknownText = null;

	function initialize() {
		View.initialize();

		_statusTimer = new Timer.Timer();

        // A 240 px background cost about 57 KiB on the fenix 6S.
        // Decide once, before allocating the bitmap. onUpdate clears to black.
        if (System.getSystemStats().totalMemory >= 196608) {
            _watchBackgroundBitmap = Application.loadResource(
                Rez.Drawables.WatchBackground
            );
            System.println("GarminSupla background: bitmap");
        } else {
            System.println("GarminSupla background: black");
        }

        _connectionStatusOnline =
            Application.loadResource(
                Rez.Strings.ConnectionStatusOnline
            );

        _connectionStatusOffline =
            Application.loadResource(
                Rez.Strings.ConnectionStatusOffline
            );

        _connectionStatusCached =
            Application.loadResource(
                Rez.Strings.ConnectionStatusCached
            );

        _pairingConfigureServer =
            Application.loadResource(
                Rez.Strings.PairingConfigureServer
            );

        _pairingTitle =
            Application.loadResource(
                Rez.Strings.PairingTitle
            );

        _pairingEnterCode =
            Application.loadResource(
                Rez.Strings.PairingEnterCode
            );

        _pairingInGarminSupla =
            Application.loadResource(
                Rez.Strings.PairingInGarminSupla
            );

        _statusConnecting =
            Application.loadResource(
                Rez.Strings.StatusConnecting
            );

        _statusWaitingForPairing =
            Application.loadResource(
                Rez.Strings.StatusWaitingForPairing
            );

        _statusPairingApproved =
            Application.loadResource(
                Rez.Strings.StatusPairingApproved
            );

        _statusWatchConnected =
            Application.loadResource(
                Rez.Strings.StatusWatchConnected
            );

        _statusConnectionError =
            Application.loadResource(
                Rez.Strings.StatusConnectionError
            );

        _statusConnected =
            Application.loadResource(
                Rez.Strings.StatusConnected
            );

        _statusConfigureGarminSupla =
            Application.loadResource(
                Rez.Strings.StatusConfigureGarminSupla
            );

        _statusSending =
            Application.loadResource(
                Rez.Strings.StatusSending
            );

        _statusActionSent =
            Application.loadResource(
                Rez.Strings.StatusActionSent
            );

        _itemStateOpenedText =
            Application.loadResource(
                Rez.Strings.ItemStateOpened
            );

        _itemStateClosedText =
            Application.loadResource(
                Rez.Strings.ItemStateClosed
            );

        _itemStateLightOnText =
            Application.loadResource(
                Rez.Strings.ItemStateLightOn
            );

        _itemStateLightOffText =
            Application.loadResource(
                Rez.Strings.ItemStateLightOff
            );

        _itemStateSwitchOnText =
            Application.loadResource(
                Rez.Strings.ItemStateSwitchOn
            );

        _itemStateSwitchOffText =
            Application.loadResource(
                Rez.Strings.ItemStateSwitchOff
            );

        _itemStateCollapsedText =
            Application.loadResource(
                Rez.Strings.ItemStateCollapsed
            );

        _itemStateExpandedText =
            Application.loadResource(
                Rez.Strings.ItemStateExpanded
            );

        _itemStateUnknownText =
            Application.loadResource(
                Rez.Strings.ItemStateUnknown
            );

		applyApplicationLanguage();

        _status = _statusConnecting;

	}

function clearItemBitmaps() as Void {

    _doubleSwingGateClosedBitmap = null;
    _doubleSwingGateOpenedBitmap = null;
    _doubleSwingGateUnknownBitmap = null;
    _doubleSwingGateOfflineBitmap = null;

    _slidingGateClosedBitmap = null;
    _slidingGateOpenedBitmap = null;
    _slidingGateUnknownBitmap = null;
    _slidingGateOfflineBitmap = null;

    _lightOnBitmap = null;
    _lightOffBitmap = null;
    _lightUnknownBitmap = null;
    _lightOfflineBitmap = null;

    _switchOnBitmap = null;
    _switchOffBitmap = null;
    _switchUnknownBitmap = null;
    _switchOfflineBitmap = null;

    _rollerShutterOpenedBitmap = null;
    _rollerShutterPartialBitmap = null;
    _rollerShutterClosedBitmap = null;
    _rollerShutterOfflineBitmap = null;
    _rollerShutterUnknownBitmap = null;

    _awningClosedBitmap = null;
    _awningPartiallyOpenedBitmap = null;
    _awningOpenedBitmap = null;
    _awningOfflineBitmap = null;
    _awningUnknownBitmap = null;

    _garageGateClosedBitmap = null;
    _garageGateOpenedBitmap = null;
    _garageGateOfflineBitmap = null;
    _garageGateUnknownBitmap = null;

    _sceneBitmap = null;
    _sceneOfflineBitmap = null;
    _sceneUnknownBitmap = null;
}

	function loadCurrentItemBitmap() as Void {

		clearItemBitmaps();

		if (
			_itemIcon != null
			&& _itemIcon.equals("garage_gate")
		) {

			if (!_itemConnected) {

				_garageGateOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.GarageGateOffline
					);

			} else if (_itemState.equals("closed")) {

				_garageGateClosedBitmap =
					Application.loadResource(
						Rez.Drawables.GarageGateClosed
					);

			} else if (_itemState.equals("opened")) {

				_garageGateOpenedBitmap =
					Application.loadResource(
						Rez.Drawables.GarageGateOpened
					);

			} else {

				_garageGateUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.GarageGateUnknown
					);
			}

			return;
		}

		if (
			_itemIcon != null
			&& _itemIcon.equals("sliding_gate")
		) {

			if (!_itemConnected) {

				_slidingGateOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.SlidingGateOffline
					);

			} else if (_itemState.equals("closed")) {

				_slidingGateClosedBitmap =
					Application.loadResource(
						Rez.Drawables.SlidingGateClosed
					);

			} else if (_itemState.equals("opened")) {

				_slidingGateOpenedBitmap =
					Application.loadResource(
						Rez.Drawables.SlidingGateOpened
					);

			} else {

				_slidingGateUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.SlidingGateUnknown
					);
			}

			return;
		}

		if (
			_itemIcon != null
			&& _itemIcon.equals("double_swing_gate")
		) {

			if (!_itemConnected) {

				_doubleSwingGateOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.DoubleSwingGateOffline
					);

			} else if (_itemState.equals("closed")) {

				_doubleSwingGateClosedBitmap =
					Application.loadResource(
						Rez.Drawables.DoubleSwingGateClosed
					);

			} else if (_itemState.equals("opened")) {

				_doubleSwingGateOpenedBitmap =
					Application.loadResource(
						Rez.Drawables.DoubleSwingGateOpened
					);

			} else {

				_doubleSwingGateUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.DoubleSwingGateUnknown
					);
			}

			return;
		}

		if (
			_itemType != null
			&& _itemType.equals("light")
		) {

			if (!_itemConnected) {

				_lightOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.LightOffline
					);

			} else if (_itemState.equals("on")) {

				_lightOnBitmap =
					Application.loadResource(
						Rez.Drawables.LightOn
					);

			} else if (_itemState.equals("off")) {

				_lightOffBitmap =
					Application.loadResource(
						Rez.Drawables.LightOff
					);

			} else {

				_lightUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.LightUnknown
					);
			}

			return;
		}

		if (
			_itemIcon != null
			&& _itemIcon.equals("switch")
		) {

			if (!_itemConnected) {

				_switchOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.SwitchOffline
					);

			} else if (_itemState.equals("on")) {

				_switchOnBitmap =
					Application.loadResource(
						Rez.Drawables.SwitchOn
					);

			} else if (_itemState.equals("off")) {

				_switchOffBitmap =
					Application.loadResource(
						Rez.Drawables.SwitchOff
					);

			} else {

				_switchUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.SwitchUnknown
					);
			}

			return;
		}

		if (
			_itemIcon != null
			&& _itemIcon.equals("roller_shutter")
		) {

			if (!_itemConnected) {

				_rollerShutterOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.RollerShutterOffline
					);

			} else if (_itemState.equals("opened")) {

				_rollerShutterOpenedBitmap =
					Application.loadResource(
						Rez.Drawables.RollerShutterOpened
					);

			} else if (_itemState.equals("closed")) {

				_rollerShutterClosedBitmap =
					Application.loadResource(
						Rez.Drawables.RollerShutterClosed
					);

			} else if (_itemState.equals("unknown")) {

				_rollerShutterUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.RollerShutterUnknown
					);

			} else {

				_rollerShutterPartialBitmap =
					Application.loadResource(
						Rez.Drawables.RollerShutterPartial
					);
			}

			return;
		}

		if (
			_itemIcon != null
			&& _itemIcon.equals("awning")
		) {

			if (!_itemConnected) {

				_awningOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.AwningOffline
					);

			} else if (_itemState.equals("collapsed")) {

				_awningClosedBitmap =
					Application.loadResource(
						Rez.Drawables.AwningClosed
					);

			} else if (_itemState.equals("expanded")) {

				_awningOpenedBitmap =
					Application.loadResource(
						Rez.Drawables.AwningOpened
					);

			} else if (_itemState.equals("unknown")) {

				_awningUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.AwningUnknown
					);

			} else {

				_awningPartiallyOpenedBitmap =
					Application.loadResource(
						Rez.Drawables.AwningPartiallyOpened
					);
			}

			return;
		}

		if (
			_itemIcon != null
			&& _itemIcon.equals("scene")
		) {

			if (!_itemConnected) {

				_sceneOfflineBitmap =
					Application.loadResource(
						Rez.Drawables.SceneOffline
					);

			} else if (_itemState.equals("unknown")) {

				_sceneUnknownBitmap =
					Application.loadResource(
						Rez.Drawables.SceneUnknown
					);

			} else {

				_sceneBitmap =
					Application.loadResource(
						Rez.Drawables.Scene
					);
			}
		}
	}

	function applyApplicationLanguage() as Void {

		var storedLanguage =
			Application.Storage.getValue(
				"application_language"
			);

		if (storedLanguage == null) {
			return;
		}

		var language =
			storedLanguage.toString();

		if (language.equals("pl")) {

			_connectionStatusOnline = "Połączono";
			_connectionStatusOffline = "Rozłączono";
			_connectionStatusCached = "Z pamięci";

			_pairingConfigureServer = "Skonfiguruj serwer";
			_pairingTitle = "Sparuj zegarek";
			_pairingEnterCode = "Wprowadź ten kod";
			_pairingInGarminSupla = "w GarminSupla";

			_statusConnecting = "Łączenie...";
			_statusWaitingForPairing = "Parowanie...";
			_statusPairingApproved = "Zatwierdzono";
			_statusWatchConnected = "Zegarek połączony";
			_statusConnectionError = "Błąd połączenia";

			_statusConnected = "Połączono";
			_statusConfigureGarminSupla = "Skonfiguruj";
			_statusSending = "Wysyłanie...";
			_statusActionSent = "Wysłano";

			_itemStateOpenedText = "OTWARTA";
			_itemStateClosedText = "ZAMKNIĘTA";
			_itemStateLightOnText = "WŁĄCZONE";
			_itemStateLightOffText = "WYŁĄCZONE";
			_itemStateSwitchOnText = "WŁĄCZONY";
			_itemStateSwitchOffText = "WYŁĄCZONY";
			_itemStateCollapsedText = "ZWINIĘTA";
			_itemStateExpandedText = "ROZWINIĘTA";
			_itemStateUnknownText = "NIEZNANY";

			System.println(
				"View application language: pl"
			);

			return;
		}

		if (!language.equals("en")) {
			return;
		}

		_connectionStatusOnline = "Online";
		_connectionStatusOffline = "Offline";
		_connectionStatusCached = "Cached";

		_pairingConfigureServer = "Configure server";
		_pairingTitle = "Pair your watch";
		_pairingEnterCode = "Enter this code";
		_pairingInGarminSupla = "in GarminSupla";

		_statusConnecting = "Connecting...";
		_statusWaitingForPairing = "Waiting for pairing";
		_statusPairingApproved = "Pairing approved";
		_statusWatchConnected = "Watch connected";
		_statusConnectionError = "Connection error";

		_statusConnected = "Connected";
		_statusConfigureGarminSupla =
			"Configure GarminSupla";
		_statusSending = "Sending...";
		_statusActionSent = "Action sent";

		_itemStateOpenedText = "OPENED";
		_itemStateClosedText = "CLOSED";
		_itemStateLightOnText = "ON";
		_itemStateLightOffText = "OFF";
		_itemStateSwitchOnText = "ON";
		_itemStateSwitchOffText = "OFF";
		_itemStateCollapsedText = "COLLAPSED";
		_itemStateExpandedText = "EXPANDED";
		_itemStateUnknownText = "UNKNOWN";

		System.println(
			"View application language: en"
		);
	}

	function prepareForPairing() as Void {

		_statusTimer.stop();

		_serverNotConfigured = false;
		_pairingCode = null;

		_items = [];
		_selectedIndex = 0;

		_itemId = null;
		_itemType = null;
		_itemName = null;

		_confirmationRequired = true;
		_itemConnected = false;
		_itemState = "unknown";
		_usingStoredWifiConfig = false;
		_itemIcon = "default";

		_status = _statusConnecting;

		WatchUi.requestUpdate();
	}

    function setPairingCode(code) as Void {
		_serverNotConfigured = false;
        _pairingCode = code;
        _status = _statusWaitingForPairing;

        WatchUi.requestUpdate();
    }

	function setPairingApproved() as Void {
		_status = _statusPairingApproved;

		WatchUi.requestUpdate();
	}

	function setAuthenticated() as Void {

		_pairingCode = null;
		_status = _statusWatchConnected;

		WatchUi.requestUpdate();
	}

	function setError() as Void {
		_status = _statusConnectionError;

		if (_itemName != null) {
			_itemConnected = false;
			_itemState = "unknown";

			loadCurrentItemBitmap();

		}

		WatchUi.requestUpdate();
	}

	function setServerNotConfigured() as Void {
		_pairingCode = null;
		_serverNotConfigured = true;
		_status = "Garmin Connect";

		WatchUi.requestUpdate();
	}

    function onLayout(dc as Dc) as Void {
    }

	function onShow() as Void {

		if (WatchUi.View has :setActionMenuIndicator) {

			setActionMenuIndicator({
				:enabled => true
			});
		}
	}

	function getItemPositionText() as Lang.String {

		if (_items.size() == 0) {
			return "";
		}

		return
			(_selectedIndex + 1).toString()
			+ "/"
			+ _items.size().toString();
	}

    function getItemStateText() as Lang.String {

        if (_itemState.equals("opened")) {
            return _itemStateOpenedText.toString();
        }

        if (_itemState.equals("closed")) {
            return _itemStateClosedText.toString();
        }

        if (_itemState.equals("collapsed")) {
            return _itemStateCollapsedText.toString();
        }

        if (_itemState.equals("expanded")) {
            return _itemStateExpandedText.toString();
        }

        if (_itemState.equals("unknown")) {
            return _itemStateUnknownText.toString();
        }

        if (
            _itemType != null
            && _itemType.equals("light")
        ) {
            if (_itemState.equals("on")) {
                return _itemStateLightOnText.toString();
            }

            if (_itemState.equals("off")) {
                return _itemStateLightOffText.toString();
            }
        }

        if (
            _itemType != null
            && _itemType.equals("switch")
        ) {
            if (_itemState.equals("on")) {
                return _itemStateSwitchOnText.toString();
            }

            if (_itemState.equals("off")) {
                return _itemStateSwitchOffText.toString();
            }
        }

        return _itemState.toUpper();
    }

    function getCompactDigitCount(value) as Lang.Number {

        var count = 1;
        var remaining = value;

        while (remaining >= 10) {
            remaining =
                (remaining / 10).toNumber();

            count += 1;
        }

        return count;
    }

    function getCompactNumberWidth(value) as Lang.Number {

        var digitCount =
            getCompactDigitCount(value);

        return
            digitCount * 8
            + (digitCount - 1) * 2;
    }

    function drawCompactDigit(
        dc,
        digit,
        x,
        y
    ) as Void {

        var top =
            digit == 0
            || digit == 2
            || digit == 3
            || digit == 5
            || digit == 6
            || digit == 7
            || digit == 8
            || digit == 9;

        var upperLeft =
            digit == 0
            || digit == 4
            || digit == 5
            || digit == 6
            || digit == 8
            || digit == 9;

        var upperRight =
            digit == 0
            || digit == 1
            || digit == 2
            || digit == 3
            || digit == 4
            || digit == 7
            || digit == 8
            || digit == 9;

        var middle =
            digit == 2
            || digit == 3
            || digit == 4
            || digit == 5
            || digit == 6
            || digit == 8
            || digit == 9;

        var lowerLeft =
            digit == 0
            || digit == 2
            || digit == 6
            || digit == 8;

        var lowerRight =
            digit == 0
            || digit == 1
            || digit == 3
            || digit == 4
            || digit == 5
            || digit == 6
            || digit == 7
            || digit == 8
            || digit == 9;

        var bottom =
            digit == 0
            || digit == 2
            || digit == 3
            || digit == 5
            || digit == 6
            || digit == 8
            || digit == 9;

        if (top) {
            dc.fillRectangle(
                x + 2,
                y,
                4,
                2
            );
        }

        if (upperLeft) {
            dc.fillRectangle(
                x,
                y + 2,
                2,
                4
            );
        }

        if (upperRight) {
            dc.fillRectangle(
                x + 6,
                y + 2,
                2,
                4
            );
        }

        if (middle) {
            dc.fillRectangle(
                x + 2,
                y + 5,
                4,
                2
            );
        }

        if (lowerLeft) {
            dc.fillRectangle(
                x,
                y + 6,
                2,
                4
            );
        }

        if (lowerRight) {
            dc.fillRectangle(
                x + 6,
                y + 6,
                2,
                4
            );
        }

        if (bottom) {
            dc.fillRectangle(
                x + 2,
                y + 10,
                4,
                2
            );
        }
    }

    function drawCompactNumber(
        dc,
        value,
        x,
        y
    ) as Void {

        var digitCount =
            getCompactDigitCount(value);

        var divisor = 1;
        var i = 1;

        while (i < digitCount) {
            divisor *= 10;
            i += 1;
        }

        var remaining = value;
        i = 0;

        while (i < digitCount) {

            var digit =
                (remaining / divisor).toNumber();

            drawCompactDigit(
                dc,
                digit,
                x + i * 10,
                y
            );

            remaining -=
                digit * divisor;

            divisor =
                (divisor / 10).toNumber();

            i += 1;
        }
    }

    function drawCompactItemPosition(
        dc,
        centerX,
        y
    ) as Void {

        var current =
            _selectedIndex + 1;

        var total =
            _items.size();

        var currentWidth =
            getCompactNumberWidth(current);

        var totalWidth =
            getCompactNumberWidth(total);

        var slashWidth = 6;
        var gap = 3;

        var completeWidth =
            currentWidth
            + gap
            + slashWidth
            + gap
            + totalWidth;

        var x =
            (centerX - completeWidth / 2).toNumber();

        dc.setColor(
            Graphics.COLOR_WHITE,
            Graphics.COLOR_TRANSPARENT
        );

        drawCompactNumber(
            dc,
            current,
            x,
            y
        );

        var slashX =
            x + currentWidth + gap;

        dc.fillRectangle(
            slashX + 4,
            y + 1,
            2,
            2
        );

        dc.fillRectangle(
            slashX + 3,
            y + 3,
            2,
            2
        );

        dc.fillRectangle(
            slashX + 2,
            y + 5,
            2,
            2
        );

        dc.fillRectangle(
            slashX + 1,
            y + 7,
            2,
            2
        );

        dc.fillRectangle(
            slashX,
            y + 9,
            2,
            2
        );

        drawCompactNumber(
            dc,
            total,
            slashX + slashWidth + gap,
            y
        );
    }

    function onUpdate(dc as Dc) as Void {

        dc.setColor(
            Graphics.COLOR_WHITE,
            Graphics.COLOR_BLACK
        );

        dc.clear();

		dc.setColor(
			Graphics.COLOR_WHITE,
			Graphics.COLOR_TRANSPARENT
		);

        var width = dc.getWidth();
        var height = dc.getHeight();

		if (_watchBackgroundBitmap != null) {

			var backgroundWidth =
				_watchBackgroundBitmap.getWidth();

			var backgroundHeight =
				_watchBackgroundBitmap.getHeight();

			dc.drawBitmap(
				(width - backgroundWidth) / 2,
				(height - backgroundHeight) / 2,
				_watchBackgroundBitmap
			);
		}

		if (_itemName != null) {

            // Dyskretny nagłówek aplikacji.
            dc.drawText(
                width / 2,
                height * 0.07,
                Graphics.FONT_XTINY,
                "GarminSupla",
                Graphics.TEXT_JUSTIFY_CENTER
            );

            var hasMultipleItems =
                _items.size() > 1;

            var arrowX = width / 2;
            var chevronHalfWidth = 6;
            var chevronHeight = 5;

            if (hasMultipleItems) {

                // Górny chevron
                var arrowTopY =
                    (height * 0.19).toNumber();

                dc.drawLine(
                    arrowX - chevronHalfWidth,
                    arrowTopY + chevronHeight,
                    arrowX,
                    arrowTopY
                );

                dc.drawLine(
                    arrowX,
                    arrowTopY,
                    arrowX + chevronHalfWidth,
                    arrowTopY + chevronHeight
                );
            }

			// Nazwa itemu
            dc.drawText(
                width / 2,
                height * 0.22,
                Graphics.FONT_SMALL,
                _itemName,
                Graphics.TEXT_JUSTIFY_CENTER
            );

			// Online / Offline + status dot
			var connectionText = null;
			var connectionColor = Graphics.COLOR_WHITE;

            if (_usingStoredWifiConfig) {

                connectionText =
                    _connectionStatusCached;

				connectionColor =
					Graphics.COLOR_YELLOW;

            } else if (_itemConnected) {

                connectionText =
                    _connectionStatusOnline;

                connectionColor =
                    Graphics.COLOR_GREEN;

            } else {

                connectionText =
                    _connectionStatusOffline;

                connectionColor =
                    Graphics.COLOR_RED;
            }

			var connectionY =
				(height * 0.34).toNumber();

			var connectionFont =
				Graphics.FONT_XTINY;

			var connectionWidth =
				dc.getTextWidthInPixels(
					connectionText,
					connectionFont
				);

			var dotRadius = 5;
			var dotGap = 6;

			var groupWidth =
				(dotRadius * 2)
				+ dotGap
				+ connectionWidth;

			var groupX =
				(width - groupWidth) / 2;

			var dotX =
				groupX + dotRadius;

			var connectionFontHeight =
					dc.getFontHeight(
							connectionFont
					);

			var dotY =
					connectionY
					+ (connectionFontHeight / 2);

			dc.setColor(
				connectionColor,
				Graphics.COLOR_TRANSPARENT
			);

			dc.fillCircle(
				dotX,
				dotY,
				dotRadius
			);

			dc.setColor(
				connectionColor,
				Graphics.COLOR_TRANSPARENT
			);

			dc.drawText(
				groupX
					+ (dotRadius * 2)
					+ dotGap,
				connectionY,
				connectionFont,
				connectionText,
				Graphics.TEXT_JUSTIFY_LEFT
			);

			// CLOSED / OPENED / UNKNOWN
			var stateColor = Graphics.COLOR_WHITE;

			if (_usingStoredWifiConfig) {

				stateColor =
					Graphics.COLOR_YELLOW;

			} else if (!_itemConnected) {

				stateColor =
					Graphics.COLOR_RED;

			} else if (
				_itemState.equals("opened")
				|| _itemState.equals("on")
				|| _itemState.equals("expanded")
			) {

				stateColor =
					Graphics.COLOR_GREEN;

			} else if (
				_itemState.equals("closed")
				|| _itemState.equals("off")
				|| _itemState.equals("collapsed")
			) {

				stateColor =
					Graphics.COLOR_LT_GRAY;

			} else if (_itemState.equals("unknown")) {

				stateColor =
					Graphics.COLOR_RED;
			}

			dc.setColor(
				stateColor,
				Graphics.COLOR_TRANSPARENT
			);

			dc.drawText(
				width / 2,
				height * 0.46,
				Graphics.FONT_MEDIUM,
				getItemStateText(),
				Graphics.TEXT_JUSTIFY_CENTER
			);

			dc.setColor(
				Graphics.COLOR_WHITE,
				Graphics.COLOR_TRANSPARENT
			);

			if (
				_itemIcon != null
				&& _itemIcon.equals("garage_gate")
			) {

				var garageGateBitmap = null;

				if (
					!_itemConnected
					&& _garageGateOfflineBitmap != null
				) {
					garageGateBitmap =
						_garageGateOfflineBitmap;

				} else if (
					_itemState.equals("closed")
					&& _garageGateClosedBitmap != null
				) {
					garageGateBitmap =
						_garageGateClosedBitmap;

				} else if (
					_itemState.equals("opened")
					&& _garageGateOpenedBitmap != null
				) {
					garageGateBitmap =
						_garageGateOpenedBitmap;

				} else if (
					_garageGateUnknownBitmap != null
				) {
					garageGateBitmap =
						_garageGateUnknownBitmap;
				}

				if (garageGateBitmap != null) {

					var bitmapWidth =
						garageGateBitmap.getWidth();

					var bitmapHeight =
						garageGateBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						garageGateBitmap
					);
				}
			}

			if (
				_itemIcon != null
				&& _itemIcon.equals("sliding_gate")
			) {

				var slidingGateBitmap = null;

				if (
					!_itemConnected
					&& _slidingGateOfflineBitmap != null
				) {
					slidingGateBitmap =
						_slidingGateOfflineBitmap;

				} else if (
					_itemState.equals("closed")
					&& _slidingGateClosedBitmap != null
				) {
					slidingGateBitmap =
						_slidingGateClosedBitmap;

				} else if (
					_itemState.equals("opened")
					&& _slidingGateOpenedBitmap != null
				) {
					slidingGateBitmap =
						_slidingGateOpenedBitmap;

				} else if (
					_slidingGateUnknownBitmap != null
				) {
					slidingGateBitmap =
						_slidingGateUnknownBitmap;
				}

				if (slidingGateBitmap != null) {

					var bitmapWidth =
						slidingGateBitmap.getWidth();

					var bitmapHeight =
						slidingGateBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						slidingGateBitmap
					);
				}
			}

			if (
				_itemIcon != null
				&& _itemIcon.equals("double_swing_gate")
			) {

				var gateBitmap = null;

				if (
					!_itemConnected
					&& _doubleSwingGateOfflineBitmap != null
				) {
					gateBitmap =
						_doubleSwingGateOfflineBitmap;

				} else if (
					_itemState.equals("closed")
					&& _doubleSwingGateClosedBitmap != null
				) {
					gateBitmap =
						_doubleSwingGateClosedBitmap;

				} else if (
					_itemState.equals("opened")
					&& _doubleSwingGateOpenedBitmap != null
				) {
					gateBitmap =
						_doubleSwingGateOpenedBitmap;

				} else if (
					_doubleSwingGateUnknownBitmap != null
				) {
					gateBitmap =
						_doubleSwingGateUnknownBitmap;
				}

				if (gateBitmap != null) {

					var bitmapWidth =
						gateBitmap.getWidth();

					var bitmapHeight =
						gateBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						gateBitmap
					);
				}
			}

			if (
				_itemType != null
				&& _itemType.equals("light")
			) {

				var lightBitmap = null;

				if (
					!_itemConnected
					&& _lightOfflineBitmap != null
				) {
					lightBitmap =
						_lightOfflineBitmap;

				} else if (
					_itemState.equals("on")
					&& _lightOnBitmap != null
				) {
					lightBitmap =
						_lightOnBitmap;

				} else if (
					_itemState.equals("off")
					&& _lightOffBitmap != null
				) {
					lightBitmap =
						_lightOffBitmap;

				} else if (
					_lightUnknownBitmap != null
				) {
					lightBitmap =
						_lightUnknownBitmap;
				}

				if (lightBitmap != null) {

					var bitmapWidth =
						lightBitmap.getWidth();

					var bitmapHeight =
						lightBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						lightBitmap
					);
				}
			}

			if (
				_itemType != null
				&& _itemIcon.equals("switch")
			) {

				var switchBitmap = null;

				if (
					!_itemConnected
					&& _switchOfflineBitmap != null
				) {
					switchBitmap =
						_switchOfflineBitmap;

				} else if (
					_itemState.equals("on")
					&& _switchOnBitmap != null
				) {
					switchBitmap =
						_switchOnBitmap;

				} else if (
					_itemState.equals("off")
					&& _switchOffBitmap != null
				) {
					switchBitmap =
						_switchOffBitmap;

				} else if (
					_switchUnknownBitmap != null
				) {
					switchBitmap =
						_switchUnknownBitmap;
				}

				if (switchBitmap != null) {

					var bitmapWidth =
						switchBitmap.getWidth();

					var bitmapHeight =
						switchBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						switchBitmap
					);
				}
			}

			if (
				_itemType != null
				&& _itemIcon.equals("roller_shutter")
			) {

				var rollerShutterBitmap = null;

				if (
					!_itemConnected
					&& _rollerShutterOfflineBitmap != null
				) {
					rollerShutterBitmap =
						_rollerShutterOfflineBitmap;

				} else if (
					_itemState.equals("opened")
					&& _rollerShutterOpenedBitmap != null
				) {
					rollerShutterBitmap =
						_rollerShutterOpenedBitmap;

				} else if (
					_itemState.equals("closed")
					&& _rollerShutterClosedBitmap != null
				) {
					rollerShutterBitmap =
						_rollerShutterClosedBitmap;

				} else if (
					_itemState.equals("unknown")
					&& _rollerShutterUnknownBitmap != null
				) {
					rollerShutterBitmap =
						_rollerShutterUnknownBitmap;

				} else if (
					_rollerShutterPartialBitmap != null
				) {
					rollerShutterBitmap =
						_rollerShutterPartialBitmap;
				}

				if (rollerShutterBitmap != null) {

					var bitmapWidth =
						rollerShutterBitmap.getWidth();

					var bitmapHeight =
						rollerShutterBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						rollerShutterBitmap
					);
				}
			}

			if (
				_itemType != null
				&& _itemIcon.equals("awning")
			) {

				var awningBitmap = null;

				if (
					!_itemConnected
					&& _awningOfflineBitmap != null
				) {
					awningBitmap =
						_awningOfflineBitmap;

				} else if (
					_itemState.equals("collapsed")
					&& _awningClosedBitmap != null
				) {
					awningBitmap =
						_awningClosedBitmap;

				} else if (
					_itemState.equals("expanded")
					&& _awningOpenedBitmap != null
				) {
					awningBitmap =
						_awningOpenedBitmap;

				} else if (
					_itemState.equals("unknown")
					&& _awningUnknownBitmap != null
				) {
					awningBitmap =
						_awningUnknownBitmap;

				} else if (
					_awningPartiallyOpenedBitmap != null
				) {
					awningBitmap =
						_awningPartiallyOpenedBitmap;
				}

				if (awningBitmap != null) {

					var bitmapWidth =
						awningBitmap.getWidth();

					var bitmapHeight =
						awningBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						awningBitmap
					);
				}
			}

			if (
				_itemType != null
				&& _itemIcon.equals("scene")
			) {

				var sceneBitmap = null;

				if (
					!_itemConnected
					&& _sceneOfflineBitmap != null
				) {
					sceneBitmap =
						_sceneOfflineBitmap;

				} else if (
					_itemState.equals("unknown")
					&& _sceneUnknownBitmap != null
				) {
					sceneBitmap =
						_sceneUnknownBitmap;

				} else if (
					_sceneBitmap != null
				) {
					sceneBitmap =
						_sceneBitmap;
				}

				if (sceneBitmap != null) {

					var bitmapWidth =
						sceneBitmap.getWidth();

					var bitmapHeight =
						sceneBitmap.getHeight();

					dc.drawBitmap(
						(width - bitmapWidth) / 2,
						(height * 0.76).toNumber()
							- (bitmapHeight / 2),
						sceneBitmap
					);
				}
			}

            if (hasMultipleItems) {

                var compactLayout =
                    width == 240
                    && height == 240;

                var itemPositionY =
                    height * 0.91;

                var arrowBottomY =
                    (height * 0.87).toNumber();

                if (compactLayout) {

                    itemPositionY =
                        height * 0.87;

                    // Na 240x240 rysujemy dolny chevron
                    // pod kompaktowym licznikiem,
                    // żeby nie nachodził na ikonę.
                    arrowBottomY =
                        (height * 0.93).toNumber();

                    drawCompactItemPosition(
                        dc,
                        width / 2,
                        itemPositionY.toNumber()
                    );

                } else {

                    // Standard counter for larger displays.
                    dc.drawText(
                        width / 2,
                        itemPositionY,
                        Graphics.FONT_XTINY,
                        getItemPositionText(),
                        Graphics.TEXT_JUSTIFY_CENTER
                    );
                }

                // Dolny chevron
                dc.drawLine(
                    arrowX - chevronHalfWidth,
                    arrowBottomY,
                    arrowX,
                    arrowBottomY + chevronHeight
                );

                dc.drawLine(
                    arrowX,
                    arrowBottomY + chevronHeight,
                    arrowX + chevronHalfWidth,
                    arrowBottomY
                );
            }

			return;
		}

        dc.drawText(
            width / 2,
            height * 0.12,
            Graphics.FONT_MEDIUM,
            "GarminSupla",
            Graphics.TEXT_JUSTIFY_CENTER
        );

		var pairingTitleY =
			(height * 0.26).toNumber();

		dc.drawText(
			width / 2,
			pairingTitleY,
			Graphics.FONT_TINY,
			_serverNotConfigured
                ? _pairingConfigureServer
                : _pairingTitle,
			Graphics.TEXT_JUSTIFY_CENTER
		);

		if (_pairingCode != null) {

			var codeY =
				pairingTitleY
				+ dc.getFontHeight(
					Graphics.FONT_TINY
				)
				+ 10;

			dc.drawText(
				width / 2,
				codeY,
				Graphics.FONT_MEDIUM,
				_pairingCode,
				Graphics.TEXT_JUSTIFY_CENTER
			);

			var instructionY =
				codeY
				+ dc.getFontHeight(
					Graphics.FONT_MEDIUM
				)
				+ 10;

			dc.drawText(
				width / 2,
				instructionY,
				Graphics.FONT_TINY,
				_pairingEnterCode,
				Graphics.TEXT_JUSTIFY_CENTER
			);

			instructionY +=
				dc.getFontHeight(
					Graphics.FONT_TINY
				);

			dc.drawText(
				width / 2,
				instructionY,
				Graphics.FONT_TINY,
				_pairingInGarminSupla,
				Graphics.TEXT_JUSTIFY_CENTER
			);
		}

		var statusY =
				(height * 0.76).toNumber();

		dc.drawText(
			width / 2,
			statusY,
			Graphics.FONT_TINY,
			_status,
			Graphics.TEXT_JUSTIFY_CENTER
		);
	}

    function onHide() as Void {
    }

	function setStoredWifiItems(
		items
	) as Void {

		applyApplicationLanguage();

		_usingStoredWifiConfig = true;

		_pairingCode = null;
		_items = items;

		if (_items.size() == 0) {
			setNotConfigured();
			return;
		}

		if (_selectedIndex >= _items.size()) {
			_selectedIndex = 0;
		}

		System.println(
			"View loaded stored WIFI config: "
			+ _items.size()
			+ " item(s)"
		);

		selectCurrentItem();
	}

	function setConfiguredItems(
		items
	) as Void {

		applyApplicationLanguage();

		_usingStoredWifiConfig = false;

		_pairingCode = null;
		_items = items;

		if (_items.size() == 0) {
			setNotConfigured();
			return;
		}

		if (_selectedIndex >= _items.size()) {
			_selectedIndex = 0;
		}

		System.println(
			"View loaded "
			+ _items.size()
			+ " item(s)"
		);

		selectCurrentItem();
	}

	function selectCurrentItem() as Void {

		if (_items.size() == 0) {
			setNotConfigured();
			return;
		}

		var item =
			(_items as Lang.Array<Lang.Object or Null>)[
				_selectedIndex
			];

		if (!(item instanceof Lang.Dictionary)) {
			setError();
			return;
		}

		var itemId = item["id"];
		var itemType = item["type"];
		var itemName = item["name"];

		if (
			itemId == null
			|| itemType == null
			|| itemName == null
		) {
			setError();
			return;
		}

		_itemId = itemId.toString();
		_itemType = itemType.toString();
		_itemName = itemName.toString();

		_confirmationRequired =
			item["confirmation_required"] == true;

		_itemConnected =
			item["connected"] == true;

		var itemState = item["state"];

		if (itemState != null) {
			_itemState = itemState.toString();
		} else {
			_itemState = "unknown";
		}

		var itemIcon = item["icon"];

		if (itemIcon != null) {
			_itemIcon = itemIcon.toString();
		} else {
			_itemIcon = "default";
		}

		loadCurrentItemBitmap();

		_status = _statusConnected;

		System.println(
			"Selected item "
			+ (_selectedIndex + 1)
			+ "/"
			+ _items.size()
			+ ": "
			+ _itemName
			+ " icon="
			+ _itemIcon
		);

		WatchUi.requestUpdate();
	}

	function selectNextItem() as Void {

		if (_items.size() <= 1) {
			return;
		}

		_selectedIndex += 1;

		if (_selectedIndex >= _items.size()) {
			_selectedIndex = 0;
		}

		selectCurrentItem();
	}

	function selectPreviousItem() as Void {

		if (_items.size() <= 1) {
			return;
		}

		_selectedIndex -= 1;

		if (_selectedIndex < 0) {
			_selectedIndex = _items.size() - 1;
		}

		selectCurrentItem();
	}

	function setNotConfigured() as Void {

		applyApplicationLanguage();

		_pairingCode = null;
		_items = [];

		_itemId = null;
		_itemType = null;
		_itemName = null;

		_status = _statusConfigureGarminSupla;

		WatchUi.requestUpdate();
	}

	function applyToggleState() as Void {

		if (
			_itemType != null
			&& (
				_itemType.equals("light")
				|| _itemType.equals("switch")
			)
		) {

			if (_itemState.equals("on")) {
				_itemState = "off";
			} else if (_itemState.equals("off")) {
				_itemState = "on";
			}

			loadCurrentItemBitmap();

			WatchUi.requestUpdate();
		}
	}

	function resetActionStatus() as Void {
		_status = _statusConnected;

		WatchUi.requestUpdate();
	}

	function setActionSending() as Void {
        _status = _statusSending;
        WatchUi.requestUpdate();
    }

    function setActionSuccess() as Void {
        _status = _statusActionSent;

		WatchUi.requestUpdate();

		_statusTimer.stop();

		_statusTimer.start(
			method(:resetActionStatus),
			2000,
			false
		);
    }

	function getItemId() {
        return _itemId;
    }

    function getItemType() {
        return _itemType;
    }

	function isItemConnected() as Lang.Boolean {
		return _itemConnected;
	}

	function isUsingStoredWifiConfig() as Lang.Boolean {
		return _usingStoredWifiConfig;
	}

    function isConfirmationRequired() as Lang.Boolean {
        return _confirmationRequired;
    }

}
