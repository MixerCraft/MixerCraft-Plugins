"""Tests for the checks themselves: python -m unittest scripts/test_validate.py -v"""
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402

GOOD = {"id": "com.example.one", "name": "One", "version": "1.0.0", "author": "t", "type": "node", "main": "index.js",
        "icon": "icon.svg", "mixercraft": {"description": "d", "tags": ["a"], "minVersion": "0.1.0"}}


def make_zip(path, manifest=GOOD, extra=None, files=None):
    with zipfile.ZipFile(path, "w") as z:
        if manifest is not None:
            z.writestr("plugin.json", json.dumps(manifest))
        for n, c in (files if files is not None else {"index.js": "require('mixercraft-plugin')", "PAGE.md": "# x", "icon.svg": "<svg/>"}).items():
            z.writestr(n, c)
        for n, c in (extra or {}).items():
            z.writestr(n, c)


class Checks(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def check(self, name="One.mc"):
        e, w, entry = validate.check_package(self.d / name)
        return e, w, entry

    def test_a_good_package_passes_and_is_described(self):
        make_zip(self.d / "One.mc")
        e, w, entry = self.check()
        self.assertEqual((e, w), ([], []))
        self.assertEqual(entry["id"], "com.example.one")
        self.assertTrue(entry["screens"])
        self.assertEqual(entry["file"], "plugins/One.mc")
        self.assertEqual(entry["format"], "mc")

    def test_a_wrapping_folder_is_accepted(self):
        with zipfile.ZipFile(self.d / "Wrapped.mc", "w") as z:
            z.writestr("thing/plugin.json", json.dumps(GOOD))
            z.writestr("thing/index.js", "1")
        e, _, entry = self.check("Wrapped.mc")
        self.assertEqual(e, [])
        self.assertIsNotNone(entry)

    def test_a_tarball_works(self):
        with tarfile.open(self.d / "T.midiMixerPlugin", "w:gz") as t:
            for n, c in {"package/plugin.json": json.dumps(GOOD), "package/index.js": "1"}.items():
                i = tarfile.TarInfo(n)
                i.size = len(c)
                t.addfile(i, io.BytesIO(c.encode()))
        e, _, entry = self.check("T.midiMixerPlugin")
        self.assertEqual(e, [])
        self.assertEqual(entry["format"], "midiMixerPlugin")

    def test_unsafe_paths_are_errors(self):
        make_zip(self.d / "Bad.mc", extra={"../evil.js": "x"})
        e, _, _ = self.check("Bad.mc")
        self.assertTrue(any("unsafe path" in m for m in e), e)

    def test_missing_main_and_manifest_problems(self):
        make_zip(self.d / "NoMain.mc", files={"other.js": "1"})
        self.assertTrue(any("`main`" in m for m in self.check("NoMain.mc")[0]))
        make_zip(self.d / "NoManifest.mc", manifest=None)
        self.assertTrue(any("plugin.json" in m for m in self.check("NoManifest.mc")[0]))
        make_zip(self.d / "BadVer.mc", manifest=dict(GOOD, version="one"))
        self.assertTrue(any("version" in m for m in self.check("BadVer.mc")[0]))
        make_zip(self.d / "BadMin.mc", manifest=dict(GOOD, mixercraft={"minVersion": "x"}))
        self.assertTrue(any("minVersion" in m for m in self.check("BadMin.mc")[0]))
        (self.d / "Junk.mc").write_bytes(b"nope")
        self.assertTrue(any("cannot be opened" in m for m in self.check("Junk.mc")[0]))

    def test_names_and_duplicates(self):
        make_zip(self.d / "a&b.mc")
        self.assertTrue(any("file name" in m for m in self.check("a&b.mc")[0]))
        make_zip(self.d / "A.mc")
        make_zip(self.d / "B.mc")
        results, errors, _ = validate.check_all([str(self.d / "A.mc"), str(self.d / "B.mc")])
        self.assertEqual(errors, 1)
        self.assertIn("already used by A.mc", results[1][1][0])

    def test_warnings_for_missing_extras(self):
        make_zip(self.d / "Bare.mc", manifest={k: v for k, v in GOOD.items() if k not in ("icon", "mixercraft")}, files={"index.js": "1"})
        e, w, _ = self.check("Bare.mc")
        self.assertEqual(e, [])
        self.assertTrue(any("PAGE.md" in m for m in w) and any("icon" in m for m in w) and any("tags" in m for m in w))


class Site(unittest.TestCase):
    def test_the_site_builds_with_hashes(self):
        import build_index
        d = Path(tempfile.mkdtemp())
        (d / "plugins").mkdir()
        make_zip(d / "plugins" / "One.mc")
        os.environ["PLUGINS_ROOT"] = str(d)
        validate.ROOT, validate.PLUGINS = d, d / "plugins"
        try:
            build_index.build_site(d / "site")
        finally:
            del os.environ["PLUGINS_ROOT"]
        idx = json.loads((d / "site" / "index.json").read_text())
        self.assertEqual(idx["format"], "mixercraft-plugin-index")
        self.assertEqual(len(idx["plugins"][0]["sha256"]), 64)
        self.assertTrue((d / "site" / "plugins" / "One.mc").is_file())
        self.assertIn("One", (d / "site" / "index.html").read_text())

    def test_icons_become_small_pngs(self):
        import base64
        import build_index
        try:
            import cairosvg
        except (ImportError, OSError):
            self.skipTest("cairosvg is not installed")
        d = Path(tempfile.mkdtemp())
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 5"><rect width="10" height="5"/></svg>'
        png = cairosvg.svg2png(bytestring=svg.encode(), output_width=20, output_height=10)
        for name, icon, content in (("Svg.mc", "icon.svg", svg), ("Png.mc", "icon.png", png)):
            make_zip(d / name, manifest=dict(GOOD, icon=icon), files={"index.js": "1", icon: content})
            out = base64.b64decode(build_index.store_icon(d / name))
            self.assertEqual(out[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual((int.from_bytes(out[16:20], "big"), int.from_bytes(out[20:24], "big")), (96, 96))
        make_zip(d / "Broken.mc", files={"index.js": "1", "icon.svg": "not a picture"})
        self.assertIsNone(build_index.store_icon(d / "Broken.mc"))


if __name__ == "__main__":
    unittest.main()
