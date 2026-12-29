"""
Design: The role as an icon (issue #556). A player's role was a letter in the
tables (T, H or D, in the role's colour) and, in the fight replay, the shape
round their number: a square, a diamond or a circle. The letters and the
shapes had to be learned. Three icons say it now: a shield for a tank, a cross
for a healer, a sword for a damage dealer.

Which surfaces: the lists where a reader looks for one player among many. The
fight table, the Healing tab's ranking, the Deaths tab's and the Instance
tab's tables have the icon where the letter stood, in the role's colour, as
large as the class icon (gui.class_icons); the replay has it in its badge and
its table, in the text's colour, and its marks take the shield's and the
cross's shape (gui.positions_canvas says why neither is coloured there). Not
in the pickers, in 'anon (T, DK)', in hover texts or in copies: a paste
carries text alone, and keeps the letter, a selection's too
(FightView.createMimeDataFromSelection).

The letter stays wherever there is no icon: a companion's C, a role the app
does not know (#323: a U), and a page drawn without the icon cache.

The drawings are the app's own, on a grid of 16 units, filled with one
colour. The game's role icons (esoui/art/tutorial/lfg_tank_up.dds and
gamepad/gp_lfg_tank.dds, the healer's and the damage dealer's beside them)
were looked at first. Measured at 16 px, the game's cut to their own edges
first, as the share of the square that reaches 3:1 against the page, from the
least of the three to the most (2026-12-29):

    ============================  ==================  ==================
    set                           light (#ffffff)     dark (#2d2d2d)
    ============================  ==================  ==================
    drawn, in the role's colour   22% to 45%          20% to 45%
    the game's, 32 px             34% to 56%          12% to 32%
    the game's, 64 px             14% to 25%          21% to 43%
    ============================  ==================  ==================

The game's lose their outline at 16 and 20 px, where the healer's is a blot;
the drawn ones keep it, need no file, and take any colour.

In a table the icon is a link that goes nowhere, as the class icon is: its
hover names the role (tooltips), the view's search finds it by that name
(find_names), which begins with the letter it took the place of, and its alt
text is the name, which is what a screen reader hears
(gui.fight_view.accessible_text). A page asks for it by an address, a tank's
is role:T?color=1565c0&px=20, which FightView.loadResource answers from here
(image): one picture per role, colour, size and ratio, kept for the session.
"""

from __future__ import annotations

import html
from functools import cache

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QTransform

SCHEME = "role"
ROLE_HREF = "esolog:role/"
# The roles with an icon, by the letter the engine writes, and their names
NAMES = {"T": "Tank", "H": "Healer", "D": "DPS"}
GRID = 16  # the drawings' square, in units of their own

_images: dict[tuple, QImage] = {}


def _bar(x: float, y: float, w: float, h: float) -> QPainterPath:
    path = QPainterPath()
    path.addRect(QRectF(x, y, w, h))
    return path


@cache
def path(role) -> QPainterPath | None:
    """The drawing of *role* on its grid of 16 units, None for a role that
    has none. It is shared: map it, never change it."""
    if role == "T":
        shield = QPainterPath()
        shield.moveTo(8, 1)
        shield.lineTo(14, 3)
        shield.cubicTo(14, 9, 12, 13, 8, 15)
        shield.cubicTo(4, 13, 2, 9, 2, 3)
        shield.closeSubpath()
        return shield
    if role == "H":
        return _bar(6, 2, 4, 12).united(_bar(2, 6, 12, 4))
    if role == "D":
        blade = QPainterPath()
        blade.moveTo(8, -1)
        for x, y in ((9.6, 1.5), (9.6, 10), (6.4, 10), (6.4, 1.5)):
            blade.lineTo(x, y)
        blade.closeSubpath()
        sword = blade.united(_bar(4, 10.6, 8, 1.8)).united(_bar(7.1, 12.4, 1.8, 4))
        # Upright on the grid, drawn leaning, its point up and to the right
        return QTransform().translate(8, 8).rotate(45).translate(-8, -8).map(sword)
    return None


def placed(role, x: float, y: float, side: float) -> QPainterPath | None:
    """The drawing of *role* in the square of *side* whose corner is at
    (*x*, *y*); None for a role that has none."""
    drawing = path(role)
    if drawing is None:
        return None
    return QTransform().translate(x, y).scale(side / GRID, side / GRID).map(drawing)


def image(role, color, px: int, dpr: float = 1.0, on=None) -> QImage | None:
    """The icon of *role*, *px* logical pixels square, in *color* (a name
    QColor accepts, '#1565c0'), drawn at device pixel ratio *dpr* on nothing,
    or on a square of the colour *on*; None for a role that has none, a size
    that is not one, or a colour that is not one."""
    drawing, paint = path(role), QColor(color)
    if drawing is None or int(px) <= 0 or not paint.isValid():
        return None
    dpr = max(1.0, float(dpr))
    key = (role, paint.name(), int(px), dpr, on)
    if key not in _images:
        edge = max(1, round(px * dpr))
        picture = QImage(edge, edge, QImage.Format_ARGB32_Premultiplied)
        picture.fill(QColor(on) if on else Qt.transparent)
        picture.setDevicePixelRatio(dpr)
        painter = QPainter(picture)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(px / GRID, px / GRID)
        painter.fillPath(drawing, paint)
        painter.end()
        _images[key] = picture
    return _images[key]


# ---------------------------------------------------------- icons on a page --

def address(role, color: str, px: int, on: str = "") -> str:
    """What a page asks for an icon by (image's *role*, *color*, *px* and
    *on*, the colours '#rrggbb')."""
    ground = f"&on={on.lstrip('#')}" if on else ""
    return f"{SCHEME}:{role}?color={color.lstrip('#')}&px={px}{ground}"


def icon_html(role, icons, px: int, color: str) -> str:
    """The icon of *role*, *px* square, in *color* ('#rrggbb'), as a link
    whose hover names it; '' when there is none to draw (see the module):
    *icons* is the view's IconCache, None for a page drawn without
    pictures."""
    name = NAMES.get(str(role or ""))
    if icons is None or name is None:
        return ""
    return (f'<a href="{ROLE_HREF}{role}" style="text-decoration:none">'
            f'<img src="{html.escape(address(role, color, px))}" width="{px}" '
            f'height="{px}" alt="{html.escape(name, quote=True)}" '
            f'style="vertical-align:middle"></a>')


def tooltips() -> dict:
    """The hover text of every role icon's link: the role's name."""
    return {f"{ROLE_HREF}{role}": f"<b>{html.escape(name)}</b>" for role, name in NAMES.items()}


def find_names() -> dict:
    """What the fight view's search matches each role icon's link by."""
    return {f"{ROLE_HREF}{role}": name for role, name in NAMES.items()}
