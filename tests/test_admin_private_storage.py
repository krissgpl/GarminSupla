import os
import stat
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app.models.admin import AdminAccount
from app.stores.admin_store import AdminStore


class AdminPrivateStorageTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=False)
        self.env.start()
        self.addCleanup(self.env.stop)
        os.environ.pop("ADMIN_DATA_PATH", None)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.private = self.root / "private"
        self.private.mkdir(mode=0o700)
        self.path = self.private / "admin.json"
        self.legacy = self.root / "legacy" / "admin.json"
        self.account = AdminAccount(
            username="synthetic", password_hash="synthetic-hash",
            created_at="2026-01-01T00:00:00Z", session_version=3,
            totp_enabled=True, totp_secret_encrypted="synthetic-encrypted",
            totp_last_used_counter=10, recovery_code_hashes=["synthetic-recovery"],
        )
        AdminStore(str(self.legacy)).save(self.account)
        self.legacy_bytes = self.legacy.read_bytes()
        os.environ["ADMIN_DATA_PATH"] = str(self.path)

    def store(self):
        return AdminStore()

    def initialize(self):
        s = self.store()
        s.create(self.account)
        return s

    def tearDown(self):
        self.assertEqual(self.legacy.read_bytes(), self.legacy_bytes)

    def test_01_explicit_selector_and_creation(self):
        s = self.store()
        self.assertEqual(s.path, self.path)
        self.assertFalse(s.exists())
        s.create(self.account)
        self.assertEqual(s.load(), self.account)
        for file in (self.path, self.private / "admin.json.lock"):
            self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o600)
        self.assertFalse((self.private / "admin.tmp").exists())

    def test_02_legacy_selection_when_absent(self):
        os.environ.pop("ADMIN_DATA_PATH")
        self.assertEqual(AdminStore().path, Path("data/admin.json"))
        self.assertEqual(AdminStore(str(self.legacy)).load(), self.account)

    def test_03_invalid_selector_never_falls_back(self):
        for value in ("", "data/admin.json", str(self.root / ".." / "admin.json"),
                      "/app/data/admin.json", str(self.private / "other.json")):
            with self.subTest(value=value), patch.dict(os.environ, {"ADMIN_DATA_PATH": value}):
                with self.assertRaises(ValueError):
                    AdminStore()
        self.assertFalse(self.path.exists())

    def test_04_constructor_conflict_rejected(self):
        self.assertEqual(AdminStore(str(self.path)).path, self.path)
        with self.assertRaises(ValueError):
            AdminStore(str(self.legacy))

    def test_05_missing_directory_not_created(self):
        self.private.rmdir()
        s = self.store()
        for operation in (s.exists, s.load, lambda: s.create(self.account)):
            with self.assertRaises(OSError):
                operation()
        self.assertFalse(self.private.exists())

    def test_06_missing_account_cannot_be_saved(self):
        s = self.store()
        with self.assertRaises(FileNotFoundError):
            s.load()
        with self.assertRaises(FileNotFoundError):
            s.save(self.account)
        self.assertFalse(self.path.exists())

    def test_07_explicit_create_cannot_overwrite(self):
        s = self.initialize()
        before = self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            s.create(self.account.model_copy(update={"session_version": 0}))
        self.assertEqual(self.path.read_bytes(), before)

    def test_08_wrong_directory_mode(self):
        self.private.chmod(0o755)
        with self.assertRaises(ValueError):
            self.store().create(self.account)
        self.assertFalse(self.path.exists())

    def test_09_symlink_directory_rejected(self):
        self.private.rmdir()
        self.private.symlink_to(self.legacy.parent, target_is_directory=True)
        with self.assertRaises(OSError):
            self.store().load()

    def test_10_symlink_file_rejected(self):
        self.path.symlink_to(self.legacy)
        with self.assertRaises(OSError):
            self.store().load()
        with self.assertRaises(OSError):
            self.store().create(self.account)

    def test_11_hardlink_rejected(self):
        os.link(self.legacy, self.path)
        with self.assertRaises(ValueError):
            self.store().load()
        self.path.unlink()

    def test_12_unsafe_file_mode_rejected(self):
        s = self.initialize()
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            s.load()

    def test_13_symlink_lock_rejected(self):
        (self.private / "admin.json.lock").symlink_to(self.legacy)
        with self.assertRaises(OSError):
            self.store().create(self.account)
        self.assertFalse(self.path.exists())

    def test_14_stale_tmp_never_truncated(self):
        s = self.initialize()
        tmp = self.private / "admin.tmp"
        tmp.write_bytes(b"synthetic-stale")
        tmp.chmod(0o600)
        before = self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            s.save(self.account)
        self.assertEqual(tmp.read_bytes(), b"synthetic-stale")
        self.assertEqual(self.path.read_bytes(), before)

    def test_15_invalid_state_not_reinitialized(self):
        s = self.initialize()
        self.path.write_bytes(b"invalid")
        for operation in (s.load, lambda: s.save(self.account)):
            with self.assertRaises(ValueError):
                operation()
        with self.assertRaises(FileExistsError):
            s.create(self.account)
        self.assertEqual(self.path.read_bytes(), b"invalid")

    def test_16_security_state_preserved(self):
        s = self.initialize()
        self.assertTrue(s.consume_totp_counter("synthetic", "synthetic-encrypted", 11))
        s.save(self.account)
        self.assertEqual(s.load().totp_last_used_counter, 11)
        used = s.consume_recovery_code("synthetic", 3, "synthetic-encrypted", "synthetic-recovery")
        self.assertIsNotNone(used)
        self.assertEqual(used.session_version, 4)
        self.assertEqual(used.recovery_code_hashes, [])
        with self.assertRaises(ValueError):
            s.save(self.account)
        self.assertEqual(s.load(), used)

    def test_17_concurrent_counter_consumption(self):
        self.initialize()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.store().consume_totp_counter(
                "synthetic", "synthetic-encrypted", 11), range(2)))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(self.store().load().totp_last_used_counter, 11)

    def test_18_concurrent_creation(self):
        def create(_):
            try:
                self.store().create(self.account)
                return True
            except FileExistsError:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(create, range(2))), [False, True])
        self.assertEqual(self.store().load(), self.account)

    def test_19_temporary_symlink_rejected(self):
        s = self.initialize()
        (self.private / "admin.tmp").symlink_to(self.legacy)
        before = self.path.read_bytes()
        with self.assertRaises(OSError):
            s.save(self.account)
        self.assertEqual(self.path.read_bytes(), before)

    def test_20_fifo_rejected_without_blocking(self):
        os.mkfifo(self.path, 0o600)
        with self.assertRaises(ValueError):
            self.store().load()
