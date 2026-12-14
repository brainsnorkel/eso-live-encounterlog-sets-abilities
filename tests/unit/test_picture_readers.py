#!/usr/bin/env python3
"""The picture readers a build holds (gui.picture_readers, issue #390): which of
Qt's plugins the spec leaves out, that the readers it keeps read exactly the
formats the build's own check allows, and that the app's own pictures are
among them."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gui import picture_readers

REPO = Path(__file__).resolve().parents[2]

try:
    import PySide6  # noqa: F401
    HAVE_QT = True
except ImportError:  # pragma: no cover - the suite needs Qt elsewhere too
    HAVE_QT = False

# Asked of Qt in a process of its own: the folders Qt looks for plugins in
# are the process's, and this one's hold every reader
ASK = """
import json, os, sys
from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QImage
QCoreApplication.setLibraryPaths([sys.argv[1]])
# The app's own folder, which Qt adds to its places once the app has its
# application object: the check is asked before that
sys.executable = os.path.join(sys.argv[1], "app", "esolog-gui.exe")
from gui import picture_readers
print(json.dumps({"formats": picture_readers.formats_read(),
                  "left_in": picture_readers.plugins_left_in(),
                  "read": [not QImage(path).isNull() for path in sys.argv[2:]]}))
"""


class TestWhichPluginsABuildLeavesOut(unittest.TestCase):

    def test_a_reader_the_app_does_not_use_is_left_out(self):
        for name in ("PySide6/plugins/imageformats/qgif.dll",
                     "PySide6\\plugins\\imageformats\\qsvg.dll",
                     "PySide6/plugins/imageformats/qpdf.dll",
                     "PySide6/plugins/imageformats/qtga.dll",
                     "PySide6/Qt/plugins/imageformats/libqtiff.so",
                     "PySide6/Qt/plugins/imageformats/libqicns.dylib",
                     "PySide6/Qt/plugins/imageformats/libqmacheif.dylib",
                     "PySide6/Qt/plugins/imageformats/libqjpegxl.so"):
            self.assertTrue(picture_readers.left_out(name), name)

    def test_the_readers_the_app_uses_are_kept(self):
        self.assertEqual(picture_readers.READERS, ("qico", "qjpeg", "qwebp"))
        for name in ("PySide6/plugins/imageformats/qico.dll",
                     "PySide6\\plugins\\imageformats\\qjpeg.dll",
                     "PySide6/plugins/imageformats/qwebp.dll",
                     "PySide6/Qt/plugins/imageformats/libqico.so",
                     "PySide6/Qt/plugins/imageformats/libqjpeg.so",
                     "PySide6/Qt/plugins/imageformats/libqwebp.so",
                     "PySide6/Qt/plugins/imageformats/libqjpeg.dylib",
                     "PySide6/Qt/plugins/imageformats/libqwebp.dylib"):
            self.assertFalse(picture_readers.left_out(name), name)

    def test_the_icon_reader_for_svg_is_left_out(self):
        """It draws an icon from an SVG file, the reader's other way in."""
        for name in ("PySide6/plugins/iconengines/qsvgicon.dll",
                     "PySide6/Qt/plugins/iconengines/libqsvgicon.so"):
            self.assertTrue(picture_readers.left_out(name), name)

    def test_nothing_else_is_left_out(self):
        for name in ("PySide6/plugins/platforms/qwindows.dll",
                     "PySide6/plugins/styles/qmodernwindowsstyle.dll",
                     "PySide6/Qt/plugins/platforms/libqxcb.so",
                     "PySide6/Qt/plugins/iconengines/libqother.so",
                     "PySide6/Qt6Gui.dll",
                     "PySide6/Qt6Svg.dll",
                     "data/icons/abilities/imageformats.png",
                     "imageformats",
                     "qgif.dll"):
            self.assertFalse(picture_readers.left_out(name), name)

    def test_the_spec_leaves_them_out_of_the_bundle(self):
        spec = (REPO / "esolog-tail.spec").read_text(encoding="utf-8")
        self.assertIn("from gui.picture_readers import left_out", spec)
        self.assertRegex(spec, r"a\.binaries = \[entry for entry in a\.binaries "
                               r"if not left_out\(entry\[0\]\)\]")
        # Before the bundle is collected
        self.assertLess(spec.index("a.binaries = [entry"), spec.index("COLLECT("))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestWhatTheKeptReadersRead(unittest.TestCase):

    def _ask(self, *pictures, also=(), beside=()):
        """What Qt reads with only the readers a build keeps: its formats,
        the plugins it finds that a build leaves out, and whether it read
        each of *pictures*. *also*: plugins put back, each as kind/name
        without the system's prefix and ending. *beside*: plugins put in
        the folder of the executable instead."""
        from PySide6.QtCore import QLibraryInfo
        plugins = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        names = []
        for kind in ("imageformats", "iconengines"):
            # A build has no iconengines folder: the one plugin PyInstaller
            # collects for it is left out
            if kind == "imageformats" or any(name.startswith(kind) for name in also):
                (Path(tmp.name) / kind).mkdir()
            for plugin in sorted((plugins / kind).iterdir()):
                stem = plugin.name.split(".")[0].removeprefix("lib")
                if f"{kind}/{stem}" in also or (
                        kind == "imageformats"
                        and not picture_readers.left_out(f"PySide6/plugins/{kind}/{plugin.name}")):
                    shutil.copyfile(plugin, Path(tmp.name) / kind / plugin.name)
                    names.append(plugin.name)
        self.assertEqual(len(names), len(picture_readers.READERS) + len(also), names)
        for name in beside:
            kind, stem = name.split("/")
            found = [plugin for plugin in (plugins / kind).iterdir()
                     if plugin.name.split(".")[0].removeprefix("lib") == stem]
            self.assertEqual(len(found), 1, name)
            (Path(tmp.name) / "app" / kind).mkdir(parents=True)
            shutil.copyfile(found[0], Path(tmp.name) / "app" / kind / found[0].name)
        env = dict(os.environ, PYTHONPATH=str(REPO / "src"), QT_QPA_PLATFORM="offscreen")
        done = subprocess.run([sys.executable, "-c", ASK, tmp.name, *map(str, pictures)],
                              capture_output=True, text=True, env=env, timeout=120, check=False)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout.strip().splitlines()[-1])

    def test_they_read_the_formats_a_build_is_checked_for(self):
        answer = self._ask()
        self.assertEqual(answer["formats"], sorted(picture_readers.FORMATS))
        self.assertEqual(answer["left_in"], [])

    def test_a_plugin_put_back_is_found_by_its_file(self):
        """The SVG icon reader adds no format, so Qt's list of formats
        cannot show it; the plugin folders can."""
        answer = self._ask(also=("iconengines/qsvgicon", "imageformats/qgif"))
        self.assertEqual([name.split(".")[0].replace("/lib", "/") for name in answer["left_in"]],
                         ["iconengines/qsvgicon", "imageformats/qgif"])
        self.assertEqual(sorted(set(answer["formats"]) - set(picture_readers.FORMATS)), ["gif"])

    def test_a_plugin_beside_the_executable_is_found_too(self):
        """The running app loads plugins from its own folder as well. Qt
        adds that place with the application object, which the build's
        check does not make: so its formats do not show such a reader, and
        the folder is listed by name."""
        answer = self._ask(beside=("imageformats/qgif",))
        self.assertEqual([name.split(".")[0].replace("/lib", "/") for name in answer["left_in"]],
                         ["imageformats/qgif"])
        self.assertEqual(answer["formats"], sorted(picture_readers.FORMATS))

    def test_they_read_the_apps_own_pictures(self):
        """An ability's icon (PNG), an instance's art (JPEG), a map in grey
        (WebP) and the window icon's kind of file (ICO, made here: icon.ico
        is not tracked)."""
        from PySide6.QtGui import QImage
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        icon = Path(tmp.name) / "icon.ico"
        self.assertTrue(QImage(16, 16, QImage.Format.Format_ARGB32).save(str(icon), "ICO"))
        png = next((REPO / "data" / "icons" / "abilities").glob("*.png"))
        jpg = next((REPO / "data" / "art" / "instances").glob("*.jpg"))
        webp = next((REPO / "data" / "maps" / "shades").glob("*/*.webp"))
        self.assertEqual(self._ask(png, jpg, webp, icon)["read"], [True, True, True, True])

    def test_every_picture_the_app_bundles_is_of_a_kept_format(self):
        spec = (REPO / "esolog-tail.spec").read_text(encoding="utf-8")
        folders = re.search(r"for d in (\([^)]*\))", spec).group(1)
        kinds = set()
        for folder in re.findall(r"'(data/[^']+)'", folders):
            kinds |= {path.suffix.lstrip(".").lower() for path in (REPO / folder).rglob("*")
                      if path.is_file() and path.suffix != ".json"}
        self.assertEqual(kinds, {"png", "jpg", "webp"})
        self.assertLessEqual(kinds | {"ico"}, set(picture_readers.FORMATS))


if __name__ == "__main__":
    unittest.main()
