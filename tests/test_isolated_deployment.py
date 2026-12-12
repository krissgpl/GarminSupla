import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.stores.admin_store import AdminStore


class IsolatedDeploymentTests(unittest.TestCase):
    def environment(self, role=None, path=None):
        env = os.environ.copy()
        for name in ("GARMIN_SUPLA_SERVICE_ROLE", "ADMIN_DATA_PATH"):
            env.pop(name, None)
        if role is not None:
            env["GARMIN_SUPLA_SERVICE_ROLE"] = role
        if path is not None:
            env["ADMIN_DATA_PATH"] = str(path)
        return env

    def test_legacy_default(self):
        with patch.dict(os.environ, self.environment(), clear=True):
            self.assertEqual(AdminStore().path, Path("data/admin.json"))

    def test_watch_default_refused(self):
        with patch.dict(os.environ, self.environment("watch"), clear=True):
            with self.assertRaises(RuntimeError):
                AdminStore()

    def test_watch_explicit_refused(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "admin.json"
            with patch.dict(os.environ, self.environment("watch", target), clear=True):
                with self.assertRaises(RuntimeError):
                    AdminStore(str(target))
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_invalid_role_refused(self):
        for role in ("", "WATCH", "other"):
            with patch.dict(os.environ, self.environment(role), clear=True):
                with self.assertRaises(RuntimeError):
                    AdminStore()

    def test_admin_requires_selector(self):
        with patch.dict(os.environ, self.environment("admin"), clear=True):
            with self.assertRaises(RuntimeError):
                AdminStore()

    def test_admin_explicit_selector(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "admin.json"
            with patch.dict(os.environ, self.environment("admin", target), clear=True):
                self.assertEqual(AdminStore().path, target)

    def test_watch_app_import(self):
        result = subprocess.run([sys.executable, "-B", "-c",
            "from app.watch_app import watch_app; assert watch_app.routes"],
            env=self.environment("watch"), capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0)

    def test_watch_admin_tools_refused(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "admin.json"
            for module in ("scripts.create_admin", "scripts.reset_admin_password", "scripts.reset_admin_2fa"):
                with self.subTest(module=module):
                    result = subprocess.run([sys.executable, "-B", "-m", module],
                        env=self.environment("watch", target), input=b"", capture_output=True, timeout=30)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(b"Administrator storage disabled for service role.", result.stderr)
            self.assertEqual(list(Path(d).iterdir()), [])
