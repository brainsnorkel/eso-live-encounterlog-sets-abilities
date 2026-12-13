"""
The score banner in the fight list: a small picture of the banner captured
for a run, under the run's result.

Design: the score banner at the foot of a run (issue #357). A trial's or an
arena's block opens with the instance's art on its header (gui.instance_art,
#249) and ends at its result row; with the run's score banner captured
(banner_capture, #167) that row shows it, so the block closes as it opened.
It was drawn in the real window first, over an evening of four runs and the
ten banners saved by then (2026-12-13), in six ways:

- As wide as the list: three rows at 461 px, but 175 px at 930 px, which
  left 24 of 34 fights in view.
- In place of the result's words: the words are what a search of the eye, a
  screen reader and high contrast go by, and say vitality as left of 36.
- A strip on the right of the result, as the header has: at the default
  window's 342 px the words leave no room for it.
- 44 px high: the title reads, the score line only just.
- **60 px high, under the words: the score line reads at a pixel ratio of 1
  and 1.5, the picture is 320 px wide, which the default window's list just
  holds, and it stays that size in a wide one.** Two rows of the list, once
  a run. THUMB_LINES is what is left of it without its foot (below).
- On the Instance tab, which has the art across its top: a second large
  picture straight under the first, with the bosses pushed down the page.
  The tab keeps its links to the banner.

The picture is part of the result row, not a row of its own, so the list's
rows, its keys and what a screen reader hears are what they were. A click on
the picture opens the saved PNG, as the Score banner link does: someone who
clicks a small picture wants the large one, and the instance, which a click
on the words opens, is often on screen already (the UX review of #357).

The foot of the saved picture is cut (KEPT): the crop leaves 0.4 of the
banner's height under it (banner_capture.PAD_VERTICAL), 22% of the picture,
where the top half of a line of chat or of an addon's panel showed in three
of the six banners of the day. 14% off took all of them and no score line.

Not every banner is shown (usable, thumb_size). The row then has its words
alone, with fight_list.BANNER_CUE after them, and the links of the fight's
result strip are still there:

- With Hide names on, none: a picture's names cannot be masked, and a
  banner can hold the frame of a target, group frames or a line of chat.
- One whose shape is not a banner's (SHAPES): whole ones are 4.7 to 5.3
  times as wide as high. Those saved before the crop followed the banner
  (#289, v0.48.0) are 11 to 15 times, group frames and addons' panels
  beside the banner, and one was of another program on another monitor
  (#261); the files are found again by name, so they would all be back. One
  grabbed while it was still being drawn is 2.9 times, half its words gone.
- One whose file is in the cloud alone (CLOUD_ONLY): the folder is beside
  the log by default, in Documents, which OneDrive often keeps, and reading
  such a file waits for its download, on the thread that draws the window.
  It is asked again before each reading of the picture (fitted), since a
  file can be sent up while the app runs.

What was found for a file stands until the list is built or laid out anew
(recheck), not for one drawing: a row that grew between two layouts would be
drawn over the one under it.
- With Instance art and score banners off, or the system set to high
  contrast: one switch for the pictures in the list (instance_art.enabled).
"""

import os
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QImage, QImageReader, QPainterPath

from gui import instance_art

# The picture's height in lines of the list's text (52 px at the usual size,
# 320 px wide), and the px under it: the next run's art is the next row, and
# the two pictures closer together read as one
THUMB_LINES = 3.25
THUMB_GAP = 12
# How much of the saved picture is shown, from its top (see the module)
KEPT = 0.86
# The least width worth drawing, px
MIN_WIDTH = 120
# A saved picture's width over its height, the least and the most (see the
# module)
SHAPES = (4.0, 8.0)
# Windows' marks on a file whose content is elsewhere: offline, recalled when
# opened, recalled when read
CLOUD_ONLY = 0x1000 | 0x40000 | 0x400000
# Fitted pictures kept, a few per run on screen
FITTED_KEPT = 16

_cache = None


def _cloud_only(path: Path) -> bool:
    """Whether reading *path* would fetch it first; OSError when it is gone."""
    return bool(getattr(os.stat(path), "st_file_attributes", 0) & CLOUD_ONLY)


class ThumbCache:
    """The saved banners' sizes, each read once from its file's header, and
    the last few pictures fitted to a row."""

    def __init__(self):
        self._sizes: dict[str, QSize | None] = {}
        self._fitted: OrderedDict = OrderedDict()

    def usable(self, path) -> QSize | None:
        """The size of the banner at *path* when it is one to show, else
        None: no file, one that cannot be read or is in the cloud alone, or
        a picture of another shape (see the module)."""
        key = str(path or "")
        if not key:
            return None
        if key not in self._sizes:
            self._sizes[key] = self._read_size(Path(key))
        return self._sizes[key]

    def recheck(self):
        """Ask again about every banner: a file can have gone up to the cloud
        or come down, or been deleted or put back, since. For a caller about
        to lay the rows out (see the module)."""
        self._sizes.clear()

    @staticmethod
    def _read_size(path: Path) -> QSize | None:
        try:
            if _cloud_only(path):
                return None
        except OSError:
            return None
        size = QImageReader(str(path)).size()
        if size.isEmpty() or not SHAPES[0] <= size.width() / size.height() <= SHAPES[1]:
            return None
        return size

    def fitted(self, path, size: QSize, dpr: float = 1.0) -> QImage | None:
        """What is shown of the banner at *path* (KEPT), scaled to *size* px
        at pixel ratio *dpr*; None when it cannot be read, which usable()
        answers until the next recheck()."""
        key = (str(path), size.width(), size.height(), round(dpr * 100))
        fitted = self._fitted.get(key)
        if fitted is None:
            try:
                image = QImage() if _cloud_only(Path(path)) else QImage(str(path))
            except OSError:
                image = QImage()
            if image.isNull():
                self._sizes[str(path)] = None
                return None
            shown = image.copy(0, 0, image.width(), max(1, round(image.height() * KEPT)))
            fitted = shown.scaled(max(1, round(size.width() * dpr)),
                                  max(1, round(size.height() * dpr)),
                                  Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            fitted.setDevicePixelRatio(dpr)
            self._fitted[key] = fitted
            while len(self._fitted) > FITTED_KEPT:
                self._fitted.popitem(last=False)
        else:
            self._fitted.move_to_end(key)
        return fitted


def cache() -> ThumbCache:
    global _cache
    if _cache is None:
        _cache = ThumbCache()
    return _cache


def thumb_size(path, room: int, line_height: int, dpr: float = 1.0,
               hide_names: bool = False) -> QSize | None:
    """The size in px at which the banner at *path* is drawn in *room* px of
    width, for text *line_height* px high: THUMB_LINES lines high, less when
    the room or the picture's own pixels are less. None when it is not shown
    (see the module)."""
    if not path or hide_names or not instance_art.enabled():
        return None
    picture = cache().usable(path)
    if picture is None:
        return None
    shape = picture.width() / (picture.height() * KEPT)
    width = min(line_height * THUMB_LINES * shape, picture.width() / dpr, room)
    if width < MIN_WIDTH:
        return None
    return QSize(round(width), round(width / shape))


def paint_thumb(painter, path, rect: QRect) -> bool:
    """The banner at *path* filling *rect*, its corners rounded as the
    Instance tab's strip has them; False when it cannot be read."""
    fitted = cache().fitted(path, rect.size(), painter.device().devicePixelRatioF())
    if fitted is None:
        return False
    shape = QPainterPath()
    shape.addRoundedRect(QRectF(rect), instance_art.STRIP_RADIUS, instance_art.STRIP_RADIUS)
    painter.save()
    painter.setRenderHint(painter.RenderHint.Antialiasing)
    painter.setClipPath(shape, Qt.IntersectClip)
    painter.drawImage(rect.topLeft(), fitted)
    painter.restore()
    return True
