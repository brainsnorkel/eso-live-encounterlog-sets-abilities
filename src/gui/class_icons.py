"""
Design: The class beside the name (issue #509). A player's class was a
muted word after their name ('DK', 'Sorc'), which drifted with the name's
length, so twelve rows had to be read one by one to find the healer's
class or count the Arcanists. The game's own class icon, in a column of
its own after the role letter, lines the classes up where the eye can run
down them, and the word goes from the screen.

Which surfaces: the tables where a reader looks for one player among many,
the fight table and the Instance tab's players, as for the players' own
icons (gui.player_icons). Not in sentences, hover texts or copies: a
paste carries text alone and keeps the word ('[D] @name DK'), and the
build page already names the class in full. The positions window's table
is left for a later change.

The pictures are the game's, from its files, in data/icons/abilities with
the ability icons (scripts/extract_ability_icons.py, the refresh-ability-
icons skill). The game has two sets, both grey with a white face: the
keyboard UI's (class_dragonknight, 32 px, a dark outline) and the gamepad
UI's (gp_class_dragonknight, 64 px, a grey one). Measured at 16 px, as the
share of the square that reaches 3:1 against the page, the least of the
seven and the mean (2026-12-15):

  ==============  ==================  ==================
  set             light (#ffffff)     dark (#2d2d2d)
  ==============  ==================  ==================
  keyboard        22%, 33%            7%, 14%
  gamepad         15%, 23%            10%, 21%
  ==============  ==================  ==================

So the light theme draws the keyboard set, whose outline holds on white,
and the dark theme the gamepad set, whose white face is the larger. Each
is drawn a little over the line's height, as the players' own icons are
(player_icons.side_for: 20 px for a 16 px line), in a cell without the
padding above and below that would make its row taller.

The word stays wherever the icon is not drawn: a player whose class the
log left 0 ('?': 679 of the 8,981 players' UNIT_ADDED lines in the
maintainer's raw logs, of which 4 units ever had a row), a companion
('lvl 20'), a page drawn without the icon cache, and a
picture missing from the bundle. A table with no icon at all has no
column for them, and reads as it did before.

The icon is a link that goes nowhere: its hover names the class
(tooltips), and the fight view's search finds it by that name or by
the word it stands in for, 'NB' as well as 'Nightblade' (find_names). Its alt text is the name too, which is what a screen reader
hears (gui.fight_view.accessible_text). Hide names leaves it, as it left
the word: a class names nobody.
"""

import html

CLASS_HREF = "esolog:class/"

# The row's class word (esolog_tail.CLASS_ABBR) -> the class's name and
# its icon's name in the game's files
CLASSES = {
    "DK": ("Dragonknight", "dragonknight"),
    "Sorc": ("Sorcerer", "sorcerer"),
    "NB": ("Nightblade", "nightblade"),
    "Warden": ("Warden", "warden"),
    "Necro": ("Necromancer", "necromancer"),
    "Templar": ("Templar", "templar"),
    "Arcanist": ("Arcanist", "arcanist"),
}


def stem(abbr, dark: bool) -> str | None:
    """The icon's stem for the class word *abbr* on a *dark* page or a
    light one; None for a word that is no class."""
    known = CLASSES.get(str(abbr or ""))
    if known is None:
        return None
    return f"{'gp_' if dark else ''}class_{known[1]}"


def name_of(abbr) -> str:
    """The class's name for its word, '' for a word that is no class."""
    known = CLASSES.get(str(abbr or ""))
    return known[0] if known else ""


def icon_html(abbr, icons, px: int, dark: bool) -> str:
    """The class's icon, *px* square, as a link whose hover names it; ''
    when there is none to draw (see the module): *icons* is the view's
    IconCache, None for a page drawn without pictures."""
    picture = stem(abbr, dark)
    if icons is None or picture is None or not icons.has(picture):
        return ""
    name = html.escape(name_of(abbr), quote=True)
    return (f'<a href="{CLASS_HREF}{html.escape(str(abbr), quote=True)}" '
            f'style="text-decoration:none"><img src="icon:{picture}" width="{px}" '
            f'height="{px}" alt="{name}" style="vertical-align:middle"></a>')


def tooltips() -> dict:
    """The hover text of every class icon's link: the class's name."""
    return {f"{CLASS_HREF}{abbr}": f"<b>{html.escape(name)}</b>"
            for abbr, (name, _stem) in CLASSES.items()}


def find_names() -> dict:
    """What the fight view's search matches each class icon's link by:
    the class's name and the word the icon took the place of."""
    return {f"{CLASS_HREF}{abbr}": f"{name} {abbr}" for abbr, (name, _stem) in CLASSES.items()}
