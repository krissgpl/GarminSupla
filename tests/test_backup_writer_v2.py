import json
import os
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.check_backup import validate
from scripts.create_backup import create_backup
from scripts.verify_file_backup import verify_archive
from scripts.restore_file_backup import restore_file_backup
from scripts.create_backup_set import create_backup_set


class BackupWriterV2Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / 'install'
        self.certs = self.base / 'certs'
        self.admin = self.base / 'admin'
        self.secrets = self.base / 'secrets'
        self.out = self.base / 'out'
        for p in (self.root, self.root/'data', self.root/'deploy', self.root/'deploy/caddy', self.certs, self.admin, self.secrets, self.out):
            p.mkdir(mode=0o700)
        self.watch = self.secrets/'watch.env'
        self.archive = self.out/'files.tar.gz'
        self.files = {
            self.root/'.env': b'ADMIN_SESSION_SECRET=synthetic-admin\n',
            self.root/'docker-compose.yml': b'services: {}\n',
            self.root/'deploy/caddy/Caddyfile': b'# synthetic\n',
            self.root/'data/config.json': b'{"synthetic":true}',
            self.admin/'admin.json': b'{"synthetic-admin":true}',
            self.watch: b'ADMIN_SESSION_SECRET=synthetic-watch\n',
            self.certs/'fullchain.pem': b'synthetic-cert',
            self.certs/'private.key': b'synthetic-key',
        }
        for p, data in self.files.items():
            self.put(p, data)

    def put(self, path, data=b'synthetic'):
        path.write_bytes(data)
        path.chmod(0o600)

    def options(self):
        return {'admin_dir': self.admin, 'watch_env': self.watch}

    def create(self, **kw):
        create_backup(self.root, self.certs, self.archive, check_offline=False, **kw)

    def manifest(self):
        with tarfile.open(self.archive, 'r:gz') as archive:
            return json.load(archive.extractfile('manifest.json'))

    def test_01_v1_writer_compatible(self):
        self.put(self.root/'data/admin.json')
        self.create()
        self.assertEqual(self.manifest()['format'], 'garminsupla-files/v1')
        self.assertEqual(verify_archive(self.archive), 7)

    def test_02_v2_writer_verified_and_restored(self):
        self.create(**self.options())
        self.assertEqual(self.manifest()['format'], 'garminsupla-files/v2')
        self.assertEqual(verify_archive(self.archive), 8)
        target = self.out/'gsrestorev2writer'
        self.assertEqual(restore_file_backup(self.archive, target), 8)
        self.assertEqual((target/'admin-data/admin.json').read_bytes(), self.files[self.admin/'admin.json'])
        self.assertEqual((target/'secrets/watch.env').read_bytes(), self.files[self.watch])
        self.assertFalse((target/'data/admin.json').exists())
        self.assertEqual(stat.S_IMODE((target/'secrets/watch.env').stat().st_mode), 0o600)

    def test_03_partial_selection(self):
        for opts in ({'admin_dir': self.admin}, {'watch_env': self.watch}):
            with self.subTest(opts=list(opts)), self.assertRaises(ValueError):
                self.create(**opts)
        self.assertFalse(self.archive.exists())

    def test_04_no_legacy_fallback(self):
        self.watch.unlink()
        with self.assertRaises((ValueError, OSError)):
            self.create(**self.options())
        self.assertFalse(self.archive.exists())

    def test_05_mixed_layout(self):
        self.put(self.root/'data/admin.json')
        with self.assertRaises(ValueError):
            self.create(**self.options())
        self.assertFalse(self.archive.exists())

    def test_06_incomplete_migration_lock(self):
        self.put(self.root/'data/admin.json.lock')
        with self.assertRaises(ValueError):
            self.create(**self.options())

    def test_07_unresolved_temp_file(self):
        self.put(self.admin/'admin.tmp')
        with self.assertRaises(ValueError):
            self.create(**self.options())

    def test_08_relative_path(self):
        with self.assertRaises(ValueError):
            self.create(admin_dir=Path('admin'), watch_env=self.watch)

    def test_09_symlink_parent(self):
        alias = self.base/'alias'
        alias.symlink_to(self.admin, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.create(admin_dir=alias, watch_env=self.watch)

    def test_10_symlink_file(self):
        self.watch.unlink()
        self.watch.symlink_to(self.root/'.env')
        with self.assertRaises(ValueError):
            self.create(**self.options())

    def test_11_hardlink_file(self):
        os.link(self.watch, self.base/'alias')
        with self.assertRaises(ValueError):
            self.create(**self.options())

    def test_12_file_permissions(self):
        self.watch.chmod(0o644)
        with self.assertRaises(ValueError):
            self.create(**self.options())

    def test_13_directory_permissions(self):
        self.admin.chmod(0o755)
        with self.assertRaises(ValueError):
            self.create(**self.options())

    def test_14_overlapping_sources(self):
        other = self.admin/'watch.env'
        self.put(other)
        with self.assertRaises(ValueError):
            self.create(admin_dir=self.admin, watch_env=other)

    def test_15_destination_inside_source(self):
        with self.assertRaises(ValueError):
            create_backup(self.root, self.certs, self.admin/'archive.tar.gz', check_offline=False, **self.options())
        self.assertFalse((self.admin/'archive.tar.gz').exists())

    def test_16_offline_refusal(self):
        with patch('scripts.create_backup.check_services_stopped', side_effect=RuntimeError('synthetic running service')):
            with self.assertRaises(RuntimeError):
                create_backup(self.root, self.certs, self.archive, **self.options())
        self.assertFalse(self.archive.exists())

    def test_17_changed_external_source(self):
        from scripts.create_backup import open_external
        def changed(path):
            fd = open_external(path)
            if path == self.watch:
                self.put(self.watch, b'changed')
            return fd
        with patch('scripts.create_backup.open_external', side_effect=changed):
            with self.assertRaises(ValueError):
                self.create(**self.options())
        self.assertFalse(self.archive.exists())

    def test_18_backup_set_forwards_v2_parameters(self):
        directory = self.out/'backup-set'
        def stop(root):
            pass
        def volume(project, image, root, cert, output):
            self.put(output)
        def verify(path):
            return verify_archive(path.parent/'files.tar.gz'), 2
        with patch('scripts.create_backup_set._check_compose_project'), \
             patch('scripts.create_backup_set.check_services_stopped', side_effect=stop), \
             patch('scripts.create_backup.check_services_stopped', side_effect=stop), \
             patch('scripts.create_backup_set.validate_volumes'), \
             patch('scripts.create_backup_set.create_caddy_volume_backup', side_effect=volume), \
             patch('scripts.create_backup_set.verify_set', side_effect=verify):
            self.assertEqual(create_backup_set(self.root, self.certs, 'synthetic', 'synthetic:local', directory, **self.options()), (8, 2))
        self.assertEqual(verify_archive(directory/'files.tar.gz'), 8)
        self.assertTrue((directory/'backup-set.json').is_file())

    def test_19_v2_preflight(self):
        self.assertEqual(validate(self.root, self.certs, **self.options()), [])
        self.assertTrue(validate(self.root, self.certs))

    def test_20_pairing_and_history_policy(self):
        self.put(self.root/'data/pairing.json')
        self.put(self.root/'data/config.json.before-migration')
        self.put(self.root/'data/config.json.lock')
        self.put(self.admin/'admin.json.lock')
        self.create(**self.options())
        paths = {r['path'] for r in self.manifest()['files']}
        self.assertIn('data/pairing.json', paths)
        self.assertNotIn('data/config.json.before-migration', paths)
        self.assertFalse(any(p.endswith('.lock') for p in paths))
        self.assertEqual(verify_archive(self.archive), 9)
