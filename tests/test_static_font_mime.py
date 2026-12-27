import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

# A fresh process prevents module cache or MIME registrations in other tests
# from making the test pass without the application's registration.
PROBE = r"""
import mimetypes
import sys
from pathlib import Path
from fastapi.testclient import TestClient

root = Path(sys.argv[1])
ext = sys.argv[2]
sys.path.insert(0, str(root))
assert "app.main" not in sys.modules, "APP_ALREADY_IMPORTED"
mimetypes.init()
for suffix in (".woff", ".woff2"):
    mimetypes.types_map.pop(suffix, None)
    mimetypes.common_types.pop(suffix, None)
    assert mimetypes.guess_type("font" + suffix, strict=True)[0] is None
    assert mimetypes.guess_type("font" + suffix, strict=False)[0] is None
from app.main import app
assert Path(sys.modules["app.main"].__file__).resolve() == root / "app/main.py"
name = "static/vendor/bootstrap-icons/fonts/bootstrap-icons." + ext
expected = (root / name).read_bytes()
assert expected.startswith({"woff": b"wOFF", "woff2": b"wOF2"}[ext])
client = TestClient(app, base_url="http://testserver", follow_redirects=False)
try:
    response = client.get("/" + name)
    assert response.status_code == 200, "FONT_HTTP_STATUS"
    mime = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    assert mime == "font/" + ext, "FONT_HTTP_MIME " + ext + " " + mime
    assert response.content == expected, "FONT_HTTP_BODY"
finally:
    client.close()
"""


class StaticFontMimeTests(unittest.TestCase):
    def _check(self, ext):
        # Do not inherit application credentials, .env, or data directories.
        with tempfile.TemporaryDirectory() as work:
            cwd = Path(work)
            for name in ("static", "connectiq"):
                (cwd / name).symlink_to(ROOT / name, target_is_directory=True)
            env = {
                "PATH": os.defpath,
                "ADMIN_SESSION_SECRET": "static-font-mime-synthetic-test-only",
                "SUPLA_REDIRECT_URI": "https://garminsupla.example.invalid/oauth/callback",
            }
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-c", PROBE, str(ROOT), ext],
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_woff_content_type_without_system_mapping(self):
        self._check("woff")

    def test_woff2_content_type_without_system_mapping(self):
        self._check("woff2")


if __name__ == "__main__":
    unittest.main()
