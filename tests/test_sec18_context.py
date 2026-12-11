
import hashlib
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.models.settings import Settings
from app.models.setup import SetupForm
from app.models.oauth import OAuthToken
from app.models.admin import AdminAccount
from app.models.api.watch import WatchAction

from app.stores.settings_store import SettingsStore

from app.services.oauth_service import OAuthService
from app.services.setup_service import SetupService
from app.services.supla_service import SuplaService
from app.services.watch_action_service import WatchActionService
from app.services.watch_config_service import WatchConfigService

from app.clients.supla_client import SuplaClient

from app.api.admin_auth import (
    SESSION_COOKIE,
    require_admin_web
)

from app.core.exception_handlers import (
    register_exception_handlers
)

from app.routers.web import oauth
from app.routers.api import watch as watch_router

from app.exceptions import (
    ApiError,
    UnauthorizedError
)

SERVER_A = "https://server-a.invalid"
SERVER_B = "https://server-b.invalid"

SESSION = "synthetic-session"

CASES = (
    ("light", "toggle_channel", WatchAction.TOGGLE),
    ("switch", "toggle_channel", WatchAction.TOGGLE),
    (
        "roller_shutter",
        "execute_roller_shutter_action",
        WatchAction.OPEN
    ),
    (
        "awning",
        "execute_awning_action",
        WatchAction.EXPAND
    ),
    ("scene", "execute_scene", WatchAction.TOGGLE),
    ("gate", "execute_gate_action", WatchAction.TOGGLE)
)

def token(access, refresh):
    return OAuthToken(
        access_token=access,
        refresh_token=refresh,
        token_type="Bearer",
        expires_in=3600
    )

class ContextTests(unittest.TestCase):

    def setUp(self):

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.store = SettingsStore(
            str(Path(directory.name) / "config.json")
        )

        items = []

        for i, (kind, method, action) in enumerate(
            CASES, 10
        ):

            item = {
                "id": kind,
                "type": kind,
                "name": "Synthetic " + kind,
                "supla_id": i,
                "enabled": True
            }

            if kind == "gate":
                item["sensor_channel_id"] = 20

            items.append(item)

        config = Settings.model_validate({
            "supla": {
                "server": SERVER_A,
                "client_id": "client-a",
                "client_secret": "secret-a",
                "redirect_uri":
                    "https://garmin.invalid/oauth/callback",
                "access_token": "access-a",
                "refresh_token": "refresh-a"
            },

            "watches": [{
                "id": "synthetic-watch",
                "name": "Synthetic",
                "token_hash": hashlib.sha256(
                    b"synthetic-token"
                ).hexdigest(),
                "created_at": "2026-01-01T00:00:00Z",
                "enabled": True,
                "items": items
            }]
        })

        self.store.save(config)

        self.initial = self.store.load()

        self.oauth = OAuthService(
            store=self.store
        )

        self.setup = SetupService(
            store=self.store
        )

        self.supla = SuplaService()

        self.supla._settings_store = self.store
        self.supla._oauth_service = self.oauth

        self.actions = WatchActionService()

        self.actions._settings_store = self.store
        self.actions._supla_service = self.supla

        self.config = WatchConfigService()

        self.config._settings_store = self.store
        self.config._supla_service = self.supla

    def change(self):

        self.setup.save_setup(
            SetupForm(server=SERVER_B),
            client_id="client-b",
            client_secret="secret-b"
        )

        with patch.object(
            SuplaClient,
            "exchange_code",
            return_value=token(
                "access-b", "refresh-b"
            )
        ):

            self.oauth.complete_authorization(
                "synthetic-code"
            )

    def action(self, kind, action):

        return self.actions.execute(
            watch_id="synthetic-watch",
            item_id=kind,
            action=action
        )

    def test_01_all_action_types_block_changed_auth(self):

        for kind, method, action in CASES:

            with self.subTest(kind=kind):

                # Reset only the synthetic test store.
                self.store.save(
                    self.store.load().model_copy(
                        update={
                            "supla":
                                self.initial.supla.model_copy(
                                    deep=True
                                )
                        },
                        deep=True
                    )
                )

                original = getattr(
                    self.supla, method
                )

                def interrupted(*args, **kwargs):

                    self.change()

                    return original(
                        *args, **kwargs
                    )

                with patch.object(
                    self.supla,
                    method,
                    side_effect=interrupted
                ), patch.object(
                    SuplaClient,
                    "execute_channel_action"
                ) as channel, patch.object(
                    SuplaClient,
                    "execute_scene_action"
                ) as scene, patch.object(
                    SuplaClient,
                    "get_channels"
                ) as read:

                    with self.assertRaises(ApiError):

                        self.action(kind, action)

                    channel.assert_not_called()
                    scene.assert_not_called()
                    read.assert_not_called()

    def test_02_normal_action_types(self):

        observed = []

        def channel(client, access, cid, command):
            observed.append((
                client._server,
                access,
                cid,
                command
            ))

        def scene(client, access, sid, command):
            observed.append((
                client._server,
                access,
                sid,
                command
            ))

        def channels(client, access, include=None):

            self.assertEqual(
                client._server, SERVER_A
            )

            self.assertEqual(
                access, "access-a"
            )

            return [{
                "id": 20,
                "connected": True,
                "state": {"hi": True}
            }]

        with patch.object(
            SuplaClient,
            "execute_channel_action",
            new=channel
        ), patch.object(
            SuplaClient,
            "execute_scene_action",
            new=scene
        ), patch.object(
            SuplaClient,
            "get_channels",
            new=channels
        ):

            for kind, method, action in CASES:

                with self.subTest(kind=kind):

                    self.assertTrue(
                        self.action(
                            kind, action
                        ).success
                    )

        self.assertEqual(
            len(observed), 6
        )

        self.assertTrue(all(
            server == SERVER_A
            and access == "access-a"
            for server, access, cid, cmd
            in observed
        ))

        self.assertEqual(
            [x[3] for x in observed],
            [
                "toggle", "toggle",
                "reveal", "shut",
                "execute", "open"
            ]
        )

    def test_03_dashboard_blocks_mixed_auth(self):

        def channels(*args, **kwargs):

            self.change()

            return []

        with patch.object(
            SuplaClient,
            "get_channels",
            side_effect=channels
        ), patch.object(
            SuplaClient,
            "get_iodevices"
        ) as devices, patch.object(
            SuplaClient,
            "get_scenes"
        ) as scenes:

            with self.assertRaises(ApiError):

                self.supla.get_available_watch_items()

            devices.assert_not_called()
            scenes.assert_not_called()

    def test_04_watch_blocks_mixed_auth(self):

        initial = self.store.load()

        def channels(*args, **kwargs):

            self.change()

            return []

        with patch.object(
            SuplaClient,
            "get_channels",
            side_effect=channels
        ), patch.object(
            SuplaClient,
            "get_scenes"
        ) as scenes:

            with self.assertRaises(ApiError):

                self.config.get_item_statuses(
                    initial.watches[0].items,
                    authorization=initial
                )

            scenes.assert_not_called()

    def test_05_watch_router_passes_snapshot(self):

        initial = self.store.load()

        with patch.object(
            watch_router,
            "watch_config_service",
            self.config
        ), patch.object(
            self.config,
            "get_settings",
            return_value=initial
        ), patch.object(
            self.config,
            "get_item_statuses",
            return_value={}
        ) as statuses:

            result = watch_router.get_watch_config(
                watch=initial.watches[0]
            )

        self.assertTrue(result.configured)

        self.assertIs(
            statuses.call_args.kwargs[
                "authorization"
            ],
            initial
        )

    def client(self):

        app = FastAPI()

        register_exception_handlers(app)

        app.include_router(oauth.router)

        admin = AdminAccount(
            username="synthetic-admin",
            password_hash="synthetic-hash",
            created_at="2026-01-01T00:00:00Z"
        )

        app.dependency_overrides[
            require_admin_web
        ] = lambda: admin

        patcher = patch.object(
            oauth,
            "oauth_service",
            self.oauth
        )

        patcher.start()
        self.addCleanup(patcher.stop)

        client = TestClient(
            app,
            base_url="https://testserver",
            raise_server_exceptions=False
        )

        self.addCleanup(client.close)

        return client

    def make_incomplete(self):

        current = self.store.load()

        current.supla.client_secret = None

        self.store.save(current)

    def test_06_incomplete_callback_returns_400(self):

        client = self.client()

        started = client.get(
            "/oauth/login",
            headers={
                "Cookie":
                    SESSION_COOKIE + "=" + SESSION
            },
            follow_redirects=False
        )

        self.assertEqual(
            started.status_code, 307
        )

        state = parse_qs(
            urlsplit(
                started.headers["location"]
            ).query
        )["state"][0]

        cookie = started.cookies.get(
            oauth.OAUTH_STATE_COOKIE
        )

        self.assertTrue(cookie)

        self.make_incomplete()

        before = self.store.path.read_bytes()

        client.cookies.clear()

        with patch.object(
            SuplaClient, "exchange_code"
        ) as exchange:

            result = client.get(
                "/oauth/callback",
                params={
                    "state": state,
                    "code": "synthetic-code"
                },
                headers={
                    "Cookie": (
                        SESSION_COOKIE + "=" + SESSION
                        + "; "
                        + oauth.OAUTH_STATE_COOKIE
                        + "=" + cookie
                    )
                },
                follow_redirects=False
            )

            exchange.assert_not_called()

        self.assertEqual(
            result.status_code, 400
        )

        self.assertEqual(
            self.store.path.read_bytes(),
            before
        )

    def test_07_incomplete_login_returns_400(self):

        client = self.client()

        self.make_incomplete()

        before = self.store.path.read_bytes()

        with patch.object(
            SuplaClient,
            "build_authorize_url"
        ) as authorize:

            result = client.get(
                "/oauth/login",
                headers={
                    "Cookie":
                        SESSION_COOKIE + "=" + SESSION
                },
                follow_redirects=False
            )

            authorize.assert_not_called()

        self.assertEqual(
            result.status_code, 400
        )

        self.assertEqual(
            self.store.path.read_bytes(),
            before
        )

    def test_08_refresh_preserves_composite_auth(self):

        observed = []

        def channels(client, access, include=None):

            observed.append((
                client._server, access
            ))

            if access == "access-a":
                raise UnauthorizedError()

            return []

        def read(client, access, *args, **kwargs):

            observed.append((
                client._server, access
            ))

            return []

        with patch.object(
            SuplaClient,
            "get_channels",
            new=channels
        ), patch.object(
            SuplaClient,
            "get_iodevices",
            new=read
        ), patch.object(
            SuplaClient,
            "get_scenes",
            new=read
        ), patch.object(
            SuplaClient,
            "refresh_token",
            return_value=token(
                "access-new", "refresh-new"
            )
        ) as refresh:

            result = (
                self.supla.get_available_watch_items()
            )

        self.assertEqual(result, [])
        self.assertEqual(refresh.call_count, 1)

        self.assertEqual(
            observed,
            [(SERVER_A, "access-a")]
            + [(SERVER_A, "access-new")] * 3
        )

        self.assertEqual(
            self.store.load().supla.token_revision,
            1
        )

    def test_09_normal_dashboard_read(self):

        with patch.object(
            SuplaClient,
            "get_channels",
            return_value=[]
        ), patch.object(
            SuplaClient,
            "get_iodevices",
            return_value=[]
        ), patch.object(
            SuplaClient,
            "get_scenes",
            return_value=[]
        ):

            self.assertEqual(
                self.supla.get_available_watch_items(),
                []
            )

    def test_10_normal_watch_read(self):

        initial = self.store.load()

        with patch.object(
            SuplaClient,
            "get_channels",
            return_value=[]
        ), patch.object(
            SuplaClient,
            "get_scenes",
            return_value=[]
        ):

            result = self.config.get_item_statuses(
                initial.watches[0].items,
                authorization=initial
            )

        self.assertEqual(
            len(result), 6
        )
