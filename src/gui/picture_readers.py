"""
Design: A build holds the picture readers the app uses, and no other.

Qt reads a picture through a reader. PNG, BMP and five older formats are
part of Qt itself; every other format is a plugin in the build's
``imageformats`` folder, and Qt loads whichever plugins it finds there, for
any picture it is given. The app reads four formats: PNG (the ability
icons, the banners it captures), JPEG (the trials' and arenas' art), WebP
(the game's maps in grey, issue #438) and ICO (the windows' icon). So a
build needs three plugins: ``qico``, ``qjpeg`` and ``qwebp``.

What a build held before (issue #390). PyInstaller copies every plugin of
the Qt on the machine that builds, and the ``excludes`` of the spec
(esolog-tail.spec) do not stop it: they name Python modules, and a plugin
is not one. Measured on 2026-12-14 with PySide6 6.12.1 and PyInstaller
6.22.3, on Windows:

- the release build, which CI makes with PySide6-Essentials, held nine
  readers: GIF, ICNS, ICO, JPEG, SVG, TGA, TIFF, WBMP and WebP, and with
  them the icon reader that draws an icon from an SVG file;
- a build on a machine with the whole PySide6 held a tenth, PDF, and with
  it Qt's PDF library (4.6 MB), although the spec excludes
  ``PySide6.QtPdf``.

So what a build could read was decided by the machine that made it, and
was six or seven readers more than the app has a use for. A reader is
code that parses a file; one the app never uses can only ever be given a
file the app did not mean to read.

The rule. ``left_out`` names the plugins a build leaves out: every plugin
of ``imageformats`` but READERS, and the SVG icon reader, by any of the
three systems' spellings of the file. The spec drops them from what
PyInstaller collected. Nothing else is dropped. The libraries the left-out
readers were built on stay where PyInstaller put them, as weight no part
of the build loads: Qt's SVG library (0.6 MB) and, on a machine with the
whole PySide6, its PDF library. A library is loaded only by a plugin or a
module that names it. On Windows no file of the changed bundle names
either (measured, by the names each file of the bundle imports); which
files name them on Linux and macOS was not measured.

The check. FORMATS is what Qt answers when it holds READERS alone: the
seven formats of its own and the plugins' six names (``cur`` and ``ico``;
``jfif``, ``jpeg`` and ``jpg``; ``webp``). A test builds that folder from the
developer's Qt and asks. The built app asks its own Qt the same question
(self_check.picture_formats, on every bundle CI makes, on each system) and
fails on a format more or a format less, so a reader that reaches a build
some other way, or one lost with a later PyInstaller, stops the build. The
formats cannot show the SVG icon reader, which adds none: with it put back
Qt's answer is the same thirteen names (measured on the built app). So the
check also lists the two plugin folders of each place Qt loads from
(``plugins_left_in``) and fails on any file ``left_out`` names. One such
place is the executable's own folder, which Qt adds when the app makes its
application object: the check makes none, so a reader put there would not
show in the formats either (measured: with ``qgif.dll`` in an
``imageformats`` folder beside the executable the formats were the thirteen),
and the folder is listed by its name. On Windows a second thing kept
old readers: the installer copied a new version over the old one and
removed nothing (scripts/check_installer_update.py).

The module is with the windows' code because it is about Qt, and no
window imports it. The spec imports it while it builds and self_check
before anything of Qt is loaded, so it imports nothing of Qt at the top,
as the gui package itself does not, and asks Qt inside the two functions
that need it.
"""

import sys
from pathlib import Path

# The plugins of Qt's imageformats folder a build keeps, by their names
# without the system's prefix and ending: qico.dll, libqjpeg.so
READERS = ("qico", "qjpeg", "qwebp")

# What Qt reads with those three: its own seven formats and the plugins' six
FORMATS = ("bmp", "cur", "ico", "jfif", "jpeg", "jpg", "pbm", "pgm", "png", "ppm", "webp",
           "xbm", "xpm")

# The icon reader built on the SVG reader: an icon from an SVG file
_SVG_ICONS = "qsvgicon"


def _plugin(name: str) -> tuple[str, str] | None:
    """(kind, name) of the Qt plugin a bundle holds at *name*, a path with
    either slash: ('imageformats', 'qgif') for
    PySide6/plugins/imageformats/qgif.dll and for
    PySide6/Qt/plugins/imageformats/libqgif.so. None for any other file."""
    parts = name.replace("\\", "/").split("/")
    if len(parts) < 3 or parts[-3] != "plugins":
        return None
    stem = parts[-1].split(".")[0]
    return parts[-2], stem.removeprefix("lib")


def left_out(name: str) -> bool:
    """Whether the file a bundle would hold at *name* is a picture reader
    the app does not use (see the module)."""
    plugin = _plugin(name)
    if plugin is None:
        return False
    kind, reader = plugin
    if kind == "imageformats":
        return reader not in READERS
    return kind == "iconengines" and reader == _SVG_ICONS


def formats_read() -> list[str]:
    """The picture formats this process's Qt reads, as Qt names them."""
    from PySide6.QtGui import QImageReader
    return sorted(bytes(name).decode("ascii") for name in QImageReader.supportedImageFormats())


def plugins_left_in() -> list[str]:
    """The plugins a build leaves out that the app's Qt would still find,
    each as folder/file: the files ``left_out`` names in the two plugin
    folders of every place Qt loads plugins from. Those are the places Qt
    names now and the executable's own folder, which Qt adds only once the
    app has its application object."""
    from PySide6.QtCore import QCoreApplication
    found = set()
    for place in (*QCoreApplication.libraryPaths(), Path(sys.executable).parent):
        for kind in ("iconengines", "imageformats"):
            folder = Path(place) / kind
            if folder.is_dir():
                found.update(f"{kind}/{path.name}" for path in folder.iterdir()
                             if left_out(f"plugins/{kind}/{path.name}"))
    return sorted(found)
