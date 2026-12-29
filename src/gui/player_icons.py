"""
The players' custom icons (player_icon_book) as the app draws them: whose
icon may be shown, and its picture at a size, on a theme, at a moment.

Design: Whose face it is (issue #384). The raid addons put a player's own
picture over their character's head in the game, and people know their group
by it. The app shows it where a reader looks for one player among many: the
fight table, the Instance tab's players, the positions window's canvas and
table, and the player window's header. Not in sentences, chips, hover texts
or copies, nor beside abilities, where a face reads as one more ability. (The
one hover with icons in it is there for them: a stack of them pointed at on
the canvas, positions_stacks.)

Every surface asks one gate, icon_for, and lays itself out by its answer
alone. A column, a gap or a timer that came from anything else would tell a
reader which of the hidden names have an icon, and an icon names its player
as surely as the name does: there is none for a name Hide names hides, and
the page of a hidden group is the page of a group without icons. No icon,
too, for an anonymous player or a companion (they have no handle), with the
setting off, in the system's high contrast, as for the instance art, or when
the file cannot be read.

The pictures are whatever their players made: photographs, white line
drawings, black ones. They are drawn smooth, with their own proportions, with
no frame, shadow or tint that could read as a status. One made for the
game's dark world can vanish on a white page, so a picture that is not
opaque, of which under a tenth of the square stands out from the page
(CONTRAST) and more would from the other theme's colour, gets a small square
of that colour behind it. At the 3:1 of a control's outline one icon in eight
had one, most of them plain to see without and the square louder than the
picture; at 1.6:1 it is 1.5% on the light page and 3.5% on the dark, the ones
that do vanish (1,500 of the icons, looked at both ways at 20 px). The muted
form, grey and at two thirds strength, is a player who has left the fight
and, on the canvas, one who is dead or lost; it never moves. (At half
strength a 16 px one could not be found on the dark canvas.)

A moving icon plays by the clock, not by a count of ticks, so one player's
icon is at the same frame everywhere and a slow machine skips frames instead
of slowing down. Where icons keep still it is at its resting frame: the first
of its first ten with a quarter of its pixels to be seen, since some fade in
from nothing.

A page asks for an icon by an address, picon:<n>, whose number is given out
once a run to each icon, size, theme and form. A page's own count would not
do: Qt keeps a picture a page was given (QTextDocument.addResource, which the
movement uses) when the next page is set, so picon:1 there would be the last
page's player, after Hide names was switched on too. The number says nothing
of the player.
"""

from __future__ import annotations

import re
import time
from collections import OrderedDict
from functools import lru_cache
from typing import NamedTuple

from PySide6.QtCore import QRectF, QStandardPaths, Qt
from PySide6.QtGui import QColor, QImage, QPainter

import addon_folder
import addon_markers
import player_icon_book
from gui.instance_art import high_contrast
from player_icon_book import ADDON, Icon, IconBook

SCHEME = "picon"
PERIOD_MS = 80  # the median icon has 12.5 frames a second
CACHE_BYTES = 16 * 1024 * 1024  # the drawn frames kept
PICTURES = 32  # the files kept: 852 KB the largest, a group's twelve and to spare
REST_AMONG = 10  # the frames a resting one is looked for among
REST_SHARE = 0.25
OPAQUE = 0.97  # from here a picture has its own ground
STANDS_OUT = 0.10  # the share of the square that must, to need no plate
CONTRAST = 1.6
MUTED_OPACITY = 0.65
GROUND = {False: "#ffffff", True: "#2d2d2d"}  # the page, by dark; the other is the plate
PLATE = {False: "#2d2d2d", True: "#e6e6e6"}
PLATE_CORNER = 3
_SAMPLE = 16  # pixels a side a picture is judged at

_show = True      # Settings → Display → Player icons
_animate = True   # ... → Animate them
_still = False    # Reduce motion
_found = addon_folder.Found(None, None, "")
_book = IconBook()
_stamp: tuple = ()
_generation = 0   # of the book, so that a picture of the last one is never shown


class Face(NamedTuple):
    """An icon as one surface draws it: *side* px square, on a *dark* page
    or a light one, *muted* or not, moving or not, of the book read in
    *generation*."""
    icon: Icon
    side: int
    dark: bool
    muted: bool
    moves: bool
    generation: int


# ------------------------------------------------------------ the settings --

def documents() -> str:
    """The system's Documents folder (the tests give their own)."""
    return QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)


def configure(show: bool = True, animate: bool = True, chosen: str = "", log=None) -> None:
    """Take the settings: icons shown, animated, the AddOns folder the user
    *chosen* ('' to look for it) and the live *log* it is looked for beside.
    The tables are read again when the folder or the addon in it is not what
    it was."""
    global _show, _animate, _found, _book, _stamp, _generation, _drawn_bytes
    found = addon_folder.find(ADDON, chosen or None, log or None, documents())
    stamp = player_icon_book.stamp(found.addon)
    _show, _animate, _found = bool(show), bool(animate), found
    if stamp != _stamp:
        _book, _stamp = player_icon_book.read_book(found.addon), stamp
        _generation += 1
        _pictures.clear()
        _drawn.clear()
        _drawn_bytes = 0


def set_still(on: bool) -> None:
    """Reduce motion (gui.fight_view.set_reduce_motion passes it on)."""
    global _still
    _still = bool(on)


def report(chosen: str = "", log=None) -> str:
    """What Settings says of the addon a save would use: found, with its
    version and how many players it has icons for, and where; or what there
    is instead. Changes nothing.

    The folder is where the raid addons' markers are looked for too
    (addon_markers), and a reader may have chosen it for those alone. So one
    chosen without this addon and with some of theirs is not called a wrong
    one: told to clear the field, the reader lost the markers again. They
    are asked of the folder the markers are read from, which is the one
    above where a marker addon's own folder was chosen."""
    found = addon_folder.find(ADDON, chosen or None, log or None, documents())
    if found.addons is None:
        return ("The game's AddOns folder was not found, so no icons are shown. "
                "Choose it with Browse.")
    if found.addon is None:
        if found.how == addon_folder.CHOSEN:
            markers = addon_markers.addons_folder(chosen) or found.addons
            held = [addon_markers.SOURCE_NAMES[source] for source in addon_markers.held_in(markers)]
            if held:
                return (f"No {ADDON} in this folder, so no icons are shown. Found for the Fight "
                        f"replay's markers: {', '.join(held)}.")
            return (f"No {ADDON} in this folder, so no icons are shown. Clear the field to "
                    "go back to the folder the app finds itself.")
        return f"{ADDON} is not installed, so no icons are shown. Looked in\n{_wrapped(found.addons)}"
    stamp = player_icon_book.stamp(found.addon)
    there = _book if stamp == _stamp else player_icon_book.read_book(found.addon)
    if not there:
        return f"{ADDON} is in this folder, but its icon lists could not be read.\n{_wrapped(found.addon)}"
    return (f"Found {' '.join(part for part in (ADDON, there.version) if part)}, with icons for "
            f"{there.players():,} players, in\n{_wrapped(found.addon)}")


def _wrapped(path) -> str:
    """A path a wrapped label can break after each folder."""
    return re.sub(r"([\\/])", "\\1\u200b", str(path))


def state() -> tuple:
    """What the pages drawn now depend on; another one after a change of
    setting, of the addon or of the system's contrast says to draw them
    again."""
    return (animated(), _generation) if enabled() else ()


def found() -> addon_folder.Found:
    return _found


def book() -> IconBook:
    return _book


def enabled() -> bool:
    """Whether any icon is shown at all."""
    return _show and bool(_book) and not high_contrast()


def animated() -> bool:
    return _animate and not _still


# ---------------------------------------------------------------- the gate --

def icon_for(name, names=None) -> Icon | None:
    """The icon to show for the player *name* (as the log gives it) under
    the Hide names mask *names*; None for none. See the module."""
    name = str(name or "")
    if not enabled() or (names is not None and names.hides(name)):
        return None
    icon = _book.icon(name, animated())
    return icon if icon is not None and _picture(icon) is not None else None


def has_icon(name, names=None) -> bool:
    return icon_for(name, names) is not None


def face(name, names, side: int, dark: bool, muted: bool = False) -> Face | None:
    """The Face of the player *name*, None where icon_for has none."""
    icon = icon_for(name, names)
    if icon is None:
        return None
    muted = bool(muted)
    return Face(icon, max(1, int(side)), bool(dark), muted,
                icon.moves and animated() and not muted, _generation)


# ------------------------------------------------------------ the pictures --

_pictures: OrderedDict = OrderedDict()  # Icon -> Picture or None
_rests: dict = {}                       # (generation, Icon) -> its resting frame
_plates: dict = {}                      # (generation, Icon, dark) -> whether it needs one
_drawn: OrderedDict = OrderedDict()     # (Face, ratio, frame) -> QImage
_drawn_bytes = 0


def _picture(icon: Icon):
    if icon not in _pictures:
        _pictures[icon] = player_icon_book.read_picture(_book, icon)
        while len(_pictures) > PICTURES:
            _pictures.popitem(last=False)
    _pictures.move_to_end(icon)
    return _pictures[icon]


def _raw(icon: Icon, number: int) -> QImage:
    """Frame *number* as its file has it, at its own size."""
    return _decoded(_generation, icon, number)


@lru_cache(maxsize=4)  # a first drawing asks for one frame three times
def _decoded(_generation: int, icon: Icon, number: int) -> QImage:
    width, height, pixels = _picture(icon).frame(number)
    # copy(): the QImage would read the bytes after they are gone
    return QImage(pixels, width, height, 4 * width, QImage.Format_RGBA8888).copy()


def _sample(image: QImage) -> list:
    """The picture as (red, green, blue, alpha) at _SAMPLE px a side, its
    proportions not kept: the shares asked of it are of its own area."""
    small = image.scaled(_SAMPLE, _SAMPLE, Qt.IgnoreAspectRatio,
                         Qt.SmoothTransformation).convertToFormat(QImage.Format_RGBA8888)
    data = bytes(small.constBits())   # of an image that is held: a view does not hold it
    return [data[i:i + 4] for i in range(0, len(data), 4)]


def _rest(icon: Icon) -> int:
    key = (_generation, icon)
    if key not in _rests:
        _rests[key] = next(
            (number for number in range(min(REST_AMONG, icon.frames))
             if sum(p[3] >= 128 for p in _sample(_raw(icon, number)))
             >= REST_SHARE * _SAMPLE * _SAMPLE), 0)
    return _rests[key]


def _luminance(rgb) -> float:
    parts = [c / 255 for c in rgb]
    parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def _standing_out(sample: list, ground: str) -> float:
    """The share of *sample* that reaches CONTRAST on *ground*."""
    colour = QColor(ground)
    back = (colour.red(), colour.green(), colour.blue())
    base = _luminance(back)
    out = 0
    for *rgb, alpha in sample:
        share = alpha / 255
        lit = _luminance([c * share + b * (1 - share) for c, b in zip(rgb, back)])
        out += (max(lit, base) + 0.05) / (min(lit, base) + 0.05) >= CONTRAST
    return out / len(sample)


def _needs_plate(icon: Icon, dark: bool) -> bool:
    key = (_generation, icon, dark)
    if key not in _plates:
        sample = _sample(_raw(icon, _rest(icon)))
        opaque = sum(p[3] >= 250 for p in sample) / len(sample)
        seen = _standing_out(sample, GROUND[dark])
        _plates[key] = (opaque < OPAQUE and seen < STANDS_OUT
                        and _standing_out(sample, PLATE[dark]) > seen)
    return _plates[key]


def frame_now(face: Face, now: float | None = None) -> int:
    """The frame *face* is at: by the clock, or its resting one."""
    if not face.moves:
        return _rest(face.icon)
    return int((time.monotonic() if now is None else now) * face.icon.fps) % face.icon.frames


def image(face: Face, ratio: float = 1.0, frame: int | None = None) -> QImage:
    """*face* drawn *ratio* device pixels to one, at *frame* (frame_now
    without); empty when its file went away under the app."""
    global _drawn_bytes
    ratio = max(1.0, float(ratio))
    if face.generation != _generation or _picture(face.icon) is None:
        return blank(face.side, ratio)  # a page not drawn again yet
    frame = frame_now(face) if frame is None else frame
    key = (face, ratio, frame)
    if key not in _drawn:
        _drawn[key] = _draw(face, ratio, frame)
        _drawn_bytes += _drawn[key].sizeInBytes()
        while len(_drawn) > 1 and _drawn_bytes > CACHE_BYTES:
            _drawn_bytes -= _drawn.popitem(last=False)[1].sizeInBytes()
    _drawn.move_to_end(key)
    return _drawn[key]


def blank(side: int, ratio: float) -> QImage:
    edge = max(1, round(side * ratio))
    out = QImage(edge, edge, QImage.Format_ARGB32_Premultiplied)
    out.fill(Qt.transparent)
    out.setDevicePixelRatio(ratio)
    return out


def _draw(face: Face, ratio: float, frame: int) -> QImage:
    out = blank(face.side, ratio)
    edge = out.width()
    picture = _raw(face.icon, frame).scaled(edge, edge, Qt.KeepAspectRatio,
                                            Qt.SmoothTransformation)
    if face.muted:
        grey = (picture.convertToFormat(QImage.Format_ARGB32)
                .convertToFormat(QImage.Format_Grayscale8).convertToFormat(QImage.Format_ARGB32))
        grey.setAlphaChannel(picture.convertToFormat(QImage.Format_Alpha8))
        picture = grey
    painter = QPainter(out)
    painter.setRenderHint(QPainter.Antialiasing)
    if face.muted:
        painter.setOpacity(MUTED_OPACITY)
    if _needs_plate(face.icon, face.dark):
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(PLATE[face.dark]))
        painter.drawRoundedRect(QRectF(0, 0, face.side, face.side), PLATE_CORNER, PLATE_CORNER)
    # In logical pixels, whatever the picture's own ratio says
    width, height = picture.width() / ratio, picture.height() / ratio
    picture.setDevicePixelRatio(1.0)
    painter.drawImage(QRectF((face.side - width) / 2, (face.side - height) / 2, width, height),
                      picture)
    painter.end()
    return out


# ---------------------------------------------------------- icons on a page --

_numbers: dict = {}  # Face -> its number, for the run
_faces: list = []    # number -> Face
_ADDRESS = re.compile(SCHEME + r":(\d+)")


def side_for(line_px: int) -> int:
    """The icon's side beside text of *line_px* px a line: a little over
    the line, which the cell's lost padding gives back, so a row with an
    icon is no taller than one without (measured at 80 to 200% text)."""
    return min(round(1.25 * line_px), line_px + 6)


def html(face: Face) -> str:
    """The <img> a page asks for *face* with. Its name stands beside it, so
    a screen reader is told nothing of it."""
    number = _numbers.get(face)
    if number is None:
        number = _numbers[face] = len(_faces)
        _faces.append(face)
    return (f'<img src="{SCHEME}:{number}" width="{face.side}" height="{face.side}" '
            f'alt="" style="vertical-align:top">')


def face_at(address: str) -> Face | None:
    """The Face of an address (picon:<n>), None for one never given out."""
    match = _ADDRESS.fullmatch(address)
    number = int(match.group(1)) if match else len(_faces)
    return _faces[number] if number < len(_faces) else None


def faces_in(page: str) -> dict:
    """The addresses a page's HTML asks for -> their faces."""
    out = {}
    for match in _ADDRESS.finditer(page):
        found_face = face_at(match.group(0))
        if found_face is not None:
            out[match.group(0)] = found_face
    return out


def cells(players, names, line_px: int, dark: bool) -> list | None:
    """The icon column of a table of *players* (rows with 'name' and
    'left'), a cell's HTML each, '' for a player without an icon; None when
    nobody listed has one to show, and the table has no such column."""
    if not enabled():
        return None
    side = side_for(line_px)
    faces = [None if p.get("companion") else
             face(p.get("name"), names, side, dark, muted=bool(p.get("left"))) for p in players]
    if not any(faces):
        return None
    # A width of its own, or the build card's spare one, which spans the
    # columns, goes to this one: 100 px of it before the names
    return [f"<td valign='top' width='{side}' style='padding-top:0;padding-bottom:0'>"
            f"{html(f) if f else ''}</td>" for f in faces]
