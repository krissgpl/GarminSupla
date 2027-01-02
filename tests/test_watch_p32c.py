import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api import watch_auth
from app.models.api.watch import WatchAction
from app.models.oauth import OAuthToken
from app.models.settings import Settings, WatchDevice, WatchItem
from app.routers.api import watch
from app.security.watch_limits import WatchLimits
from app.services.setup_service import MappingConflict, SetupService
from app.services.watch_action_service import WatchActionService
from app.services.watch_service import WatchService
from app.stores.settings_store import SettingsStore
from app.watch_app import watch_app


class LimitTests(unittest.TestCase):
    def test_windows(self):
        for endpoint, count in dict(me=30, metadata=30, action=60, config=60).items():
            now = [0]
            limits = WatchLimits(clock=lambda: now[0])
            for _ in range(count):
                limits.check(endpoint, "a")
            limits.check(endpoint, "b")
            now[0] = 59.4
            with self.assertRaises(HTTPException) as error:
                limits.check(endpoint, "a")
            self.assertEqual(error.exception.headers["Retry-After"], "1")
            now[0] = 60
            limits.check(endpoint, "a")

    def test_concurrent(self):
        limits = WatchLimits(clock=lambda: 0)
        def take(_):
            try:
                limits.check("action", "a")
                return 1
            except HTTPException as e:
                self.assertEqual(e.status_code, 429)
                return 0
        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(pool.map(take, range(75))), 60)

    def test_capacity(self):
        limits = WatchLimits(capacity=1)
        limits.check("config", "a")
        with self.assertRaises(HTTPException):
            limits.check("me", "b")
        self.assertEqual(len(limits.windows), 1)

    def test_rejected_before_store(self):
        with patch.object(watch_auth, "watch_limits", WatchLimits(preauth=1)), patch.object(
            watch_auth.watch_service, "authenticate", return_value=None
        ) as auth, TestClient(watch_app) as client:
            for n, code in enumerate([401, 429]):
                r = client.get("/api/v1/watch/me", headers={"Authorization": f"Bearer bad{n}"})
                self.assertEqual(r.status_code, code)
            auth.assert_called_once()
            self.assertIn("retry-after", r.headers)

    def test_block_before_action(self):
        limits = WatchLimits()
        for _ in range(60):
            limits.check("action", "a")
        with patch.object(watch_auth, "watch_limits", limits), patch.object(
            watch_auth.watch_service, "authenticate", return_value=fixture()
        ), patch.object(watch.watch_action_service, "execute") as execute, TestClient(watch_app) as client:
            r = client.post("/api/v1/watch/action", headers={"Authorization": "Bearer synthetic"},
                            json={"item_id": "x", "action": "toggle"})
            self.assertEqual(r.status_code, 429)
            execute.assert_not_called()


def fixture():
    return WatchDevice(id="a", token_hash="synthetic", created_at="test",
                       items=[WatchItem(id="x", type="light", name="A", supla_id=123)])


class BindingTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.store = SettingsStore(str(Path(d.name) / "config.json"))
        self.store.save(Settings(watches=[fixture(), fixture().model_copy(update={"id": "b"})]))
        self.setup = SetupService(store=self.store)
        self.action = WatchActionService()
        self.action._settings_store = self.store

    def grant(self, reauthorize=True):
        self.store.persist_oauth_tokens(
            self.store.load().supla,
            OAuthToken(access_token="test", refresh_token="refresh", expires_in=60, token_type="Bearer"),
            reauthorize=reauthorize,
        )

    def test_refresh(self):
        self.grant(False)
        self.assertEqual(self.setup.get_watch_items("a")[0].id, "x")

    def test_hidden(self):
        self.grant()
        self.assertEqual(self.setup.get_watch_items("a"), [])
        with patch.object(watch, "watch_config_service") as config:
            config.get_settings.return_value = self.store.load()
            self.assertFalse(watch.get_watch_config(fixture()).configured)
            config.get_item_statuses.assert_not_called()

    def test_copy_and_pair(self):
        self.grant()
        with self.assertRaises(MappingConflict):
            self.setup.copy_watch_items("a", "b", authorization_revision=1)
        self.assertIsNone(WatchService(self.store).register_watch(copy_from_watch_id="a"))

    def test_stale_tab(self):
        self.grant()
        with self.assertRaises(MappingConflict):
            self.setup.save_watch_items(fixture().items, "a", authorization_revision=0)

    def test_collision(self):
        self.grant()
        with patch.object(self.action, "_execute_toggle_channel") as send:
            self.assertFalse(self.action.execute("a", "x", WatchAction.TOGGLE).success)
            self.setup.save_watch_items(fixture().items, "a", authorization_revision=1)
            self.assertFalse(self.action.execute("a", "x", WatchAction.TOGGLE).success)
            send.assert_not_called()
            self.action.execute("a", "r1:x", WatchAction.TOGGLE)
            send.assert_called_once()

    def test_new_config_uses_bound_id(self):
        self.grant()
        self.setup.save_watch_items(fixture().items, "a", authorization_revision=1)
        with patch.object(watch, "watch_config_service") as config:
            config.get_settings.return_value = self.store.load()
            config.get_item_statuses.return_value = {}
            self.assertEqual(watch.get_watch_config(fixture()).items[0].id, "r1:x")
        self.setup.copy_watch_items("a", "b", authorization_revision=1)
        self.assertEqual(self.setup.get_watch_items("b")[0].supla_id, 123)
        registered, _ = WatchService(self.store).register_watch(copy_from_watch_id="b")
        self.assertEqual(registered.items_revision, 1)
        self.grant()
        self.assertFalse(self.setup.get_watch_items(registered.id))

    def test_legacy_record_with_nonzero_grant_is_quarantined(self):
        data = self.store.load().model_dump()
        del data["watches"][0]["items_revision"]
        data["supla"]["authorization_revision"] = 4
        legacy = Settings.model_validate(data)
        with patch.object(self.store, "load", return_value=legacy):
            self.assertEqual(self.setup.get_watch_items("a"), [])
            self.assertFalse(self.action.execute("a", "x", WatchAction.TOGGLE).success)

    def test_revision_required_on_dashboard_writes(self):
        from app.models.api.setup import WatchItemsCopyRequest, WatchItemsUpdateRequest
        for model, kwargs in [(WatchItemsUpdateRequest, {"items": []}),
                              (WatchItemsCopyRequest, {"source_watch_id": "a"})]:
            with self.assertRaises(ValueError):
                model(**kwargs)
            with self.assertRaises(ValueError):
                model(**kwargs, authorization_revision=False)
