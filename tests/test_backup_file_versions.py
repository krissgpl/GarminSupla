import hashlib
import io
import json
import os
import stat
import tarfile
import tempfile
import unittest
from pathlib import Path

from scripts.verify_file_backup import verify_archive
from scripts.restore_file_backup import restore_file_backup


class BackupVersionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / 'files.tar.gz'
        self.target = self.root / 'gsrestore12345678'

    def entries(self, version):
        files = {
            '.env': b'ADMIN_SESSION_SECRET=synthetic-admin\n',
            'docker-compose.yml': b'services: {}\n',
            'deploy/caddy/Caddyfile': b'# synthetic\n',
            'data/config.json': b'{"synthetic":true}',
            'certs/fullchain.pem': b'synthetic certificate',
            'certs/private.key': b'synthetic private material',
        }
        admin = b'{"session_version":7,"totp_last_used_counter":42,"recovery_code_hashes":[]}'
        if version == 1:
            files['data/admin.json'] = admin
        else:
            files['admin-data/admin.json'] = admin
            files['secrets/watch.env'] = b'ADMIN_SESSION_SECRET=synthetic-watch\n'
        return files

    def make(self, version, files=None, *, extra=None, bad_hash=False, bad_mode=False, duplicate=False):
        if files is None:
            files = self.entries(version)
        records = [dict(path=n, size=len(b), sha256=hashlib.sha256(b).hexdigest())
                   for n,b in files.items()]
        if bad_hash:
            records[0]['sha256'] = '0'*64
        manifest = dict(format=f'garminsupla-files/v{version}',
                        created_utc='2026-01-01T00:00:00+00:00',
                        complete_system_backup=False,
                        excludes=['caddy_docker_volumes','historical_data_copies','lock_files'],
                        files=records)
        with tarfile.open(self.archive, 'w:gz') as archive:
            def add(name, content, mode=0o600):
                item = tarfile.TarInfo(name)
                item.mode = mode
                item.size = len(content)
                archive.addfile(item, io.BytesIO(content))
            for i,(name, content) in enumerate(files.items()):
                add(name, content, 0o644 if bad_mode and i==0 else 0o600)
            if duplicate:
                name=next(iter(files)); add(name, files[name])
            if extra is not None:
                archive.addfile(extra)
            add('manifest.json', json.dumps(manifest).encode())
        self.archive.chmod(0o600)
        return files

    def rejected(self):
        with self.assertRaises(ValueError):
            verify_archive(self.archive)
        with self.assertRaises(ValueError):
            restore_file_backup(self.archive, self.target)
        self.assertFalse(self.target.exists())

    def test_01_verify_v1(self):
        files=self.make(1)
        self.assertEqual(verify_archive(self.archive),len(files))

    def test_02_verify_v2(self):
        files=self.make(2)
        self.assertEqual(verify_archive(self.archive),len(files))

    def restore(self, version):
        files=self.entries(version)
        files['data/pairing.json']=b'{}'
        files['deploy/caddy/secrets/example.env']=b'SYNTHETIC=1\n'
        self.make(version,files)
        self.assertEqual(restore_file_backup(self.archive,self.target),len(files))
        actual={p.relative_to(self.target).as_posix() for p in self.target.rglob('*') if p.is_file()}
        self.assertEqual(actual,set(files))
        for name,content in files.items():
            path=self.target/name
            self.assertEqual(path.read_bytes(),content)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o600)
        for path in [self.target]+[p for p in self.target.rglob('*') if p.is_dir()]:
            self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o700)

    def test_03_restore_v1(self):
        self.restore(1)
        self.assertFalse((self.target/'admin-data').exists())

    def test_04_restore_v2(self):
        self.restore(2)
        self.assertFalse((self.target/'data/admin.json').exists())

    def test_05_v2_missing_watch_env(self):
        files=self.entries(2); del files['secrets/watch.env']; self.make(2,files); self.rejected()

    def test_06_v2_missing_admin(self):
        files=self.entries(2); del files['admin-data/admin.json']; self.make(2,files); self.rejected()

    def test_07_v2_mixed_admin(self):
        files=self.entries(2); files['data/admin.json']=b'legacy'; self.make(2,files); self.rejected()

    def test_08_v1_extra_watch_env(self):
        files=self.entries(1); files['secrets/watch.env']=b'wrong format'; self.make(1,files); self.rejected()

    def test_09_v1_extra_private_admin(self):
        files=self.entries(1); files['admin-data/admin.json']=b'wrong format'; self.make(1,files); self.rejected()

    def test_10_unknown_version(self):
        self.make(3); self.rejected()

    def test_11_traversal(self):
        files=self.entries(2); files['admin-data/../admin.json']=b'wrong'; self.make(2,files); self.rejected()

    def test_12_symlink(self):
        item=tarfile.TarInfo('data/pairing.json'); item.type=tarfile.SYMTYPE; item.linkname='admin-data/admin.json'; item.mode=0o600
        self.make(2,extra=item); self.rejected()

    def test_13_hardlink(self):
        item=tarfile.TarInfo('data/pairing.json'); item.type=tarfile.LNKTYPE; item.linkname='admin-data/admin.json'; item.mode=0o600
        self.make(2,extra=item); self.rejected()

    def test_14_checksum_mismatch(self):
        self.make(2,bad_hash=True); self.rejected()

    def test_15_unsafe_member_mode(self):
        self.make(2,bad_mode=True); self.rejected()

    def test_16_duplicate_member(self):
        self.make(2,duplicate=True); self.rejected()

    def test_17_history_lock_tmp_not_allowed(self):
        for name in ('admin-data/admin.json.lock','admin-data/admin.tmp','data/config.broken.json','secrets/extra.env'):
            with self.subTest(name=name):
                files=self.entries(2); files[name]=b'excluded'; self.make(2,files); self.rejected()

    def test_18_existing_restore_destination(self):
        self.make(2)
        self.target.mkdir(mode=0o700)
        marker=self.target/'marker'; marker.write_bytes(b'preserve')
        with self.assertRaises((ValueError,FileExistsError)):
            restore_file_backup(self.archive,self.target)
        self.assertEqual(marker.read_bytes(),b'preserve')
        self.assertEqual(list(self.target.iterdir()),[marker])
