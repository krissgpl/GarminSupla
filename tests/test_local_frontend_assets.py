import hashlib
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "static/vendor"
EXPECTED = {
    "bootstrap/bootstrap.min.css": "cd1826581e4f2b80af4f1e05897b316c7698441063cffaefbbdeec382ee4cd72",
    "bootstrap/bootstrap.bundle.min.js": "35f4547d9364111aca4850347356bc5660a994f0d8b694d88f995098a7b547fa",
    "bootstrap-icons/bootstrap-icons.min.css": "a5d6387a32ca3baec4d02336b5b3edab50c9dd518355576a011ea3dd9c1d884e",
    "bootstrap-icons/fonts/bootstrap-icons.woff": "f55513b7b591cb84a3b87ff0e34ea24d4831d6fedc22e54b911ca64b5b544a15",
    "bootstrap-icons/fonts/bootstrap-icons.woff2": "6c75710364a1ca5604267716f6d28997b26319fdb078cf11e0b42ab66ff2ea61",
    "bootstrap/bootstrap.min.css.map": "e9aee45c230b90ebf082c3ef23d4a9840de50825588a5507a2a00135abb12c34",
    "bootstrap/bootstrap.bundle.min.js.map": "28c3f2d26809d4ff503455c392c5f61ef917dd221e3bf88cd9d38049f66bde85",
}
LICENSES = {"bootstrap/LICENSE", "bootstrap/LICENSE-POPPER", "bootstrap-icons/LICENSE"}
class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("src"):
            self.urls.append(a["src"])
        if tag == "link" and "stylesheet" in (a.get("rel") or "").split():
            self.urls.append(a["href"])

class LocalFrontendAssetTests(unittest.TestCase):
    def test_exact_published_asset_hashes(self):
        for path, digest in EXPECTED.items():
            with self.subTest(path=path):
                self.assertEqual(hashlib.sha256((VENDOR / path).read_bytes()).hexdigest(), digest)
    def test_vendor_manifest(self):
        manifest = json.loads((VENDOR / "manifest.json").read_text())
        self.assertEqual(set(manifest["files"]), set(EXPECTED) | LICENSES)
        self.assertEqual({p.relative_to(VENDOR).as_posix() for p in VENDOR.rglob("*") if p.is_file()}, set(manifest["files"]) | {"manifest.json"})
        for name, info in manifest["files"].items():
            data = (VENDOR / name).read_bytes()
            self.assertEqual(info, {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)})
    def test_local_styles_and_scripts(self):
        parser = Links()
        parser.feed((ROOT / "templates/base.html").read_text())
        self.assertEqual(parser.urls, ["/static/vendor/bootstrap/bootstrap.min.css", "/static/vendor/bootstrap-icons/bootstrap-icons.min.css", "/static/css/app.css", "/static/vendor/bootstrap/bootstrap.bundle.min.js", "/static/js/app.js"])
    def test_icon_font_paths(self):
        css = (VENDOR / "bootstrap-icons/bootstrap-icons.min.css").read_text()
        urls = re.findall(r'url\(\s*["\']?([^"\')\s]+)["\']?\s*\)', css)
        paths = {u.split("?", 1)[0].removeprefix("./") for u in urls}
        self.assertEqual(paths, {"fonts/bootstrap-icons.woff", "fonts/bootstrap-icons.woff2"})
        self.assertEqual(len(urls), len(re.findall(r"url\s*\(", css, re.I)))
        self.assertNotRegex(css, r"(?i)@import\b")
        for ext, magic in [("woff", b"wOFF"), ("woff2", b"wOF2")]:
            self.assertTrue((VENDOR / ("bootstrap-icons/fonts/bootstrap-icons." + ext)).read_bytes().startswith(magic))
    def test_source_maps(self):
        for path in ("bootstrap.min.css", "bootstrap.bundle.min.js"):
            data = (VENDOR / "bootstrap" / path).read_bytes()
            self.assertEqual(re.findall(rb"sourceMappingURL=([^\s*]+)", data), [(path + ".map").encode()])
            self.assertEqual(json.loads((VENDOR / "bootstrap" / (path + ".map")).read_bytes())["version"], 3)
    def test_licenses(self):
        for name in LICENSES:
            text = (VENDOR / name).read_text()
            self.assertIn("Permission is hereby granted", text)
            self.assertIn("Copyright", text)

if __name__ == "__main__":
    unittest.main()
