
import hashlib
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import app
from app.watch_app import watch_app

from app.api import watch_auth
from app.routers.api import watch

from app.models.settings import Settings
from app.models.oauth import OAuthToken

from app.stores.settings_store import SettingsStore

from app.services.oauth_service import OAuthService
from app.services.supla_service import SuplaService
from app.services.watch_service import WatchService
from app.services.watch_action_service import WatchActionService
from app.services.watch_config_service import WatchConfigService

from app.clients.supla_client import SuplaClient
from app.core.exception_handlers import (
    register_exception_handlers
)

from app.exceptions import (
    ApiError,
    UnauthorizedError,
    RefreshTokenError,
    GateStateUnavailableError
)

WATCH_TOKEN = "synthetic-watch-token"

HEADERS = {
    "Authorization": "Bearer " + WATCH_TOKEN
}

PREFIX = "/api/v1/watch"

ACTION = {
    "item_id": "synthetic-light",
    "action": "toggle"
}

class WatchAuthBoundaryTests(unittest.TestCase):

    def setUp(self):

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.store = SettingsStore(
            str(Path(directory.name) / "config.json")
        )

        config = Settings.model_validate({
            "supla": {
                "server": "https://supla.invalid",
                "client_id": "synthetic-client",
                "client_secret": "synthetic-secret",
                "redirect_uri":
                    "https://garmin.invalid/oauth/callback",
                "access_token": "access-old",
                "refresh_token": "refresh-old"
            },
            "watches": [{
                "id": "synthetic-watch",
                "name": "Synthetic",
                "token_hash": hashlib.sha256(
                    WATCH_TOKEN.encode()
                ).hexdigest(),
                "created_at": "2026-01-01T00:00:00Z",
                "enabled": True,
                "items": [{
                    "id": "synthetic-light",
                    "type": "light",
                    "name": "Synthetic light",
                    "supla_id": 10,
                    "enabled": True
                }]
            }]
        })

        self.store.save(config)
        self.initial = self.store.load()

        supla = SuplaService()
        supla._settings_store = self.store
        supla._oauth_service = OAuthService(
            store=self.store
        )

        config_service = WatchConfigService()
        config_service._settings_store = self.store
        config_service._supla_service = supla

        action_service = WatchActionService()
        action_service._settings_store = self.store
        action_service._supla_service = supla

        for obj, attr, value in (
            (
                watch_auth,
                "watch_service",
                WatchService(store=self.store)
            ),
            (
                watch,
                "watch_config_service",
                config_service
            ),
            (
                watch,
                "watch_action_service",
                action_service
            )
        ):

            patcher = patch.object(
                obj, attr, value
            )

            patcher.start()
            self.addCleanup(patcher.stop)

        self.clients = [
            TestClient(
                target,
                base_url="https://testserver",
                raise_server_exceptions=False
            )
            for target in (watch_app, app)
        ]

        for client in self.clients:
            self.addCleanup(client.close)

    def verify_watch(self, client):

        response = client.get(
            PREFIX + "/me",
            headers=HEADERS
        )

        self.assertEqual(
            response.status_code, 200
        )

        current = self.store.load().watches[0]
        original = self.initial.watches[0]

        for field in (
            "id", "token_hash",
            "credential_revision", "items",
            "enabled"
        ):
            self.assertEqual(
                getattr(current, field),
                getattr(original, field)
            )

    def assert_upstream_error(
        self, response, status, code
    ):

        self.assertEqual(
            response.status_code, status
        )

        self.assertNotIn(
            "www-authenticate",
            response.headers
        )

        self.assertEqual(
            response.json()["error"], code
        )

        for value in (
            WATCH_TOKEN,
            "synthetic-secret",
            "access-old",
            "refresh-old"
        ):
            self.assertNotIn(
                value, response.text
            )

    def test_01_real_watch_authentication(self):

        for client in self.clients:

            self.verify_watch(client)

            for headers in (
                {},
                {
                    "Authorization":
                        "Bearer invalid-token"
                }
            ):

                for path, method in (
                    ("/me", "GET"),
                    ("/config", "GET"),
                    ("/action", "POST")
                ):

                    kwargs = {"headers": headers}

                    if method == "POST":
                        kwargs["json"] = ACTION

                    response = client.request(
                        method,
                        PREFIX + path,
                        **kwargs
                    )

                    self.assertEqual(
                        response.status_code, 401
                    )

                    self.assertEqual(
                        response.headers.get(
                            "www-authenticate"
                        ),
                        "Bearer"
                    )

        current = self.store.load()
        current.watches[0].enabled = False
        self.store.save(current)

        for client in self.clients:

            response = client.get(
                PREFIX + "/me",
                headers=HEADERS
            )

            self.assertEqual(
                response.status_code, 401
            )

            self.assertEqual(
                response.headers.get(
                    "www-authenticate"
                ),
                "Bearer"
            )

    def test_02_config_refresh_rejected(self):

        with patch.object(
            SuplaClient, "get_channels",
            side_effect=UnauthorizedError()
        ), patch.object(
            SuplaClient, "refresh_token",
            side_effect=RefreshTokenError(
                "synthetic provider rejection"
            )
        ) as refresh:

            for client in self.clients:

                response = client.get(
                    PREFIX + "/config",
                    headers=HEADERS
                )

                self.assert_upstream_error(
                    response, 503,
                    "supla_oauth_expired"
                )

                self.verify_watch(client)

        self.assertEqual(refresh.call_count, 2)

    def test_03_action_refresh_rejected(self):

        with patch.object(
            SuplaClient,
            "execute_channel_action",
            side_effect=UnauthorizedError()
        ), patch.object(
            SuplaClient, "refresh_token",
            side_effect=RefreshTokenError(
                "synthetic provider rejection"
            )
        ) as refresh:

            for client in self.clients:

                response = client.post(
                    PREFIX + "/action",
                    headers=HEADERS,
                    json=ACTION
                )

                self.assert_upstream_error(
                    response, 503,
                    "supla_oauth_expired"
                )

                self.verify_watch(client)

        self.assertEqual(refresh.call_count, 2)

    def test_04_second_upstream_401(self):

        replacement = OAuthToken(
            access_token="access-new",
            refresh_token="refresh-new",
            token_type="Bearer",
            expires_in=3600
        )

        with patch.object(
            SuplaClient, "get_channels",
            side_effect=UnauthorizedError()
        ) as read, patch.object(
            SuplaClient, "refresh_token",
            return_value=replacement
        ) as refresh:

            for client in self.clients:

                response = client.get(
                    PREFIX + "/config",
                    headers=HEADERS
                )

                self.assert_upstream_error(
                    response, 502,
                    "supla_unauthorized"
                )

                self.verify_watch(client)

        self.assertEqual(read.call_count, 4)
        self.assertEqual(refresh.call_count, 2)

    def test_05_missing_oauth_configuration(self):

        for field in (
            "access_token",
            "refresh_token",
            "client_secret"
        ):

            with self.subTest(field=field):

                current = self.store.load()

                current.supla = (
                    self.initial.supla.model_copy(
                        deep=True
                    )
                )

                setattr(
                    current.supla, field, None
                )

                self.store.save(current)

                with patch.object(
                    SuplaClient, "get_channels",
                    side_effect=UnauthorizedError()
                ), patch.object(
                    SuplaClient, "refresh_token"
                ) as refresh:

                    for client in self.clients:

                        response = client.get(
                            PREFIX + "/config",
                            headers=HEADERS
                        )

                        self.assert_upstream_error(
                            response, 502,
                            "supla_api_error"
                        )

                        self.verify_watch(client)

                    refresh.assert_not_called()

    def test_06_normal_watch_operations(self):

        with patch.object(
            SuplaClient, "get_channels",
            return_value=[]
        ), patch.object(
            SuplaClient, "get_scenes",
            return_value=[]
        ), patch.object(
            SuplaClient,
            "execute_channel_action",
            return_value=None
        ) as action:

            for client in self.clients:

                response = client.get(
                    PREFIX + "/config",
                    headers=HEADERS
                )

                self.assertEqual(
                    response.status_code, 200
                )

                self.assertTrue(
                    response.json()["configured"]
                )

                response = client.post(
                    PREFIX + "/action",
                    headers=HEADERS,
                    json=ACTION
                )

                self.assertEqual(
                    response.status_code, 200
                )

                self.assertTrue(
                    response.json()["success"]
                )

                self.verify_watch(client)

        self.assertEqual(action.call_count, 2)

    def test_07_nonwatch_error_contract_preserved(self):

        test_app = FastAPI()

        register_exception_handlers(test_app)

        @test_app.get("/api/v1/setup/expired")
        def expired():
            raise RefreshTokenError(
                "synthetic"
            )

        @test_app.get("/api/v1/setup/unauthorized")
        def unauthorized():
            raise UnauthorizedError()

        with TestClient(
            test_app,
            base_url="https://testserver"
        ) as client:

            for path, code in (
                ("expired", "oauth_expired"),
                ("unauthorized", "unauthorized")
            ):

                response = client.get(
                    "/api/v1/setup/" + path
                )

                self.assertEqual(
                    response.status_code, 401
                )

                self.assertEqual(
                    response.json()["error"],
                    code
                )

    def test_08_other_error_contracts_preserved(self):

        for error, status, code in (
            (
                ApiError("Synthetic failure"),
                502,
                "supla_api_error"
            ),
            (
                GateStateUnavailableError(
                    "Synthetic unavailable state"
                ),
                409,
                "gate_state_unavailable"
            )
        ):

            with self.subTest(status=status):

                with patch.object(
                    SuplaClient,
                    "execute_channel_action",
                    side_effect=error
                ):

                    for client in self.clients:

                        response = client.post(
                            PREFIX + "/action",
                            headers=HEADERS,
                            json=ACTION
                        )

                        self.assert_upstream_error(
                            response, status, code
                        )

                        self.verify_watch(client)
