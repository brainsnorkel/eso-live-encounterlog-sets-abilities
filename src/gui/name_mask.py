"""
Design: Hidden names. A screenshot of a fight, or a fight pasted into a
chat, shows the handles and character names of everyone in the group. The
Hide names switch (issue #72) keeps the name of the player whose client
writes the log and hides everyone else's, in every place the app shows a
name: the fight pane's rows and hover texts, the build, damage and
death-recap windows, the dps graph's legend, the timeline strip's hover
and pop-ups, and the Copy fight text. Enemy, pet, set and ability names
are never hidden.

Who is kept is read from the log, not configured: the game writes
``isLocalPlayer`` on every player's UNIT_ADDED line, ``T`` for the one
client writing the log (checked over 899 split logs: exactly one per log,
the same handle on 14 characters, the flag in the same place since the
oldest log of 2025). The engine puts it on each fight entry's player as
``is_local``. A reviewed log written by a friend therefore keeps the
friend, which is what "the handle of the person logging" means.

Which names are player names: a name is hidden when it is not the local
player's handle or character name and either starts with ``@`` or is the
character name of another player of the fight. The ``@`` rule reaches
every nested place a handle appears (the source of a heal in a death recap,
a caster in the penetration section, a timeline interval's source and
target) without threading the player list into each; the character-name
set reaches a player the log gave no handle. That set is read from the
entry's ``player_names``, every player unit the engine saw, rows or not:
a player whose PLAYER_INFO never reached the log has no row in the table
but still casts, heals and dies in the fight's other data (the review of
2026-10-27 found the gap when the set was read from the rows alone).
``anon`` (the engine's word for a player with neither handle nor name),
an anonymous group member's lettered ``anon-a`` (anon_names) and enemy
names fall through: neither names anyone, and no enemy, pet, set or
ability name starts with ``@``. An entry with no local player at all hides every name,
the safe direction.

A companion is named after its owner, "<owner>'s Companion" (companions.py).
The owner part is hidden or kept as the owner's own name would be, and the
"'s Companion" after it always shows, so the logging player's companion
stays readable and another player's reads "@▒▒▒▒'s Companion".

How a hidden name looks: the maintainer asked for a blurred or pixelated
name, the look of a screenshot with the names smudged out. The pages
drawn as rich text (the fight pane and the three windows) get a pixelated
word of the hidden name's length, its ``@`` left readable as text so the
row still reads as a handle. That word is **not** the real name pixelated.
Pixelated or blurred text can be read back when the font, the size and
the rendering are known (they are all public here) and the words are
short, so a picture meant to hide a handle would carry it. Instead the
mask makes a stand-in word from a keyed hash of the name (``stand_in``:
the key is random per run, so the same name gives the same word in every
row, window and pop-up of a run, and nothing persists), draws it in the
page's font at the requested size and weight, downscales it smoothly by
the block size and scales it back with nearest-neighbour. The result has
the blocky texture of a pixelated word, the ascender and descender
pattern of a word nobody has ever seen. The length is kept so the row's
columns stay where they were; a handle's length identifies nobody.

Where text is all there is (a tooltip, the strip's pop-up, the graph's
legend, a window title, the clipboard) a hidden name is ``@`` followed by
one shade block per hidden character: a QLabel cannot ask a view for an
image. A copy made for Discord takes a DiscordMask, which also writes the
handles it keeps as inline code, so the paste mentions nobody
(session_recap has the design).

The page asks for the image by URL, ``mask:<word>?color=rrggbb&pt=<n>&b=<0|1>``
(``image_html``), answered by ``FightView.loadResource`` from
``mask_image`` with the view's font family and device pixel ratio, cached
for the run by its parameters, as the link glyphs are (see gui.glyphs).
The word is lower-case letters and underscores for spaces, so the URL
needs no escaping and a malformed one is refused.

A folder names somebody too: the log is in the Windows user's own
(``C:\\Users\\<name>\\Documents\\...``), and so are the splits and the archives
beside it. With the switch on the window shows a file by its name alone
(issue #194), in an error's words as well, since an OSError's end with the
file's whole path (file_names_only, issue #567). One place needs more than
the name: the page before the first fight tells a new player where the log
is looked for, and gets the path from the game's own folder on
(from_game_folder). Settings' folder fields, the system's file dialogs and
the split log's *copy path* keep the whole path, which is what they are for.
"""

import hashlib
import html
import re
import secrets
from collections.abc import Iterable
from math import ceil
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QUrl, QUrlQuery
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter

from addon_folder import GAME_FOLDER
from anon_names import is_anon
from companions import NAME_SUFFIX

MASK_SCHEME = "mask"
BLOCK = "▒"  # medium shade: one per hidden character where text is all there is
# The pixel block is this share of the line height: 4 px at 9 pt. Finer
# and a letter shape shows through; coarser and the word becomes a bar
BLOCKS_PER_LINE = 4
# The letter pools a stand-in is drawn from, weighted like a word: most
# letters at x-height, some reaching up, a few hanging down
_X_HEIGHT = "acemnorsuvwxz"
_ASCENDERS = "bdfhklt"
_DESCENDERS = "gjpqy"
_WORD = re.compile(r"^[a-z_]{1,64}$")
# A handle within a line of words (text_in): '@' and what follows up to a
# space, a comma, a middle dot or a bracket, a companion's "'s Companion"
# taken with it
_HANDLE_IN_TEXT = re.compile(r"@[^\s,·()]+?(?:" + re.escape(NAME_SUFFIX) + r"|(?=[\s,·()]|$))")
# A path's folders: from a drive, a UNC share or a root, folder by folder
# (spaces and apostrophes allowed, as in 'Home PC' and "Kim O'Neil"),
# never past a ';', ':' or a double quote, nor past the '->' between a
# rename's two files; a folder ends in a slash, so a quote closing a file
# name is never taken. A drive with nothing after it is not cut: it names
# nobody, and 'delete at once on C:\' needs it. A slash with a space after
# it, as in '3 / 10', begins no path
_FOLDERS = re.compile(r"(?:[A-Za-z]:(?![\\/'\",;:.)\]]*(?:\s|$))[\\/]+"
                      r"|(?<![A-Za-z]:)\\\\"
                      r"|(?<![\w.])/(?=\S))"
                      r"(?:[^\\/\r\n;:\"<>|]*[\\/]+)*")
# The folders the game makes in its own on the way to the log
_THE_GAMES = frozenset(("live", "pts", "logs"))
_KEY = secrets.token_bytes(16)  # per run: a stand-in never outlives the process

_images: dict = {}


def _body(name: str) -> str:
    """The characters a hidden name stands for: the handle without its @."""
    return name.removeprefix("@")


def _owner(name: str) -> tuple[str, str]:
    """(owner, "'s Companion") for a companion's name, (name, "") for any
    other: only the owner part of a companion's name can be hidden."""
    if name.endswith(NAME_SUFFIX) and len(name) > len(NAME_SUFFIX):
        return name[:-len(NAME_SUFFIX)], NAME_SUFFIX
    return name, ""


def stand_in(name: str) -> str:
    """A word of *name*'s length (its @ not counted) that carries nothing
    of it: letters from a keyed hash of the name, the same for the same
    name within a run, with the name's spaces kept as spaces."""
    body = _body(str(name)) or "x"
    digest = hashlib.blake2b(str(name).encode("utf-8"), key=_KEY, digest_size=64).digest()
    letters = []
    for index, char in enumerate(body):
        if char == " ":
            letters.append(" ")
            continue
        byte = digest[index % len(digest)]
        pool = (_X_HEIGHT if byte % 10 < 6 else _ASCENDERS if byte % 10 < 9
                else _DESCENDERS)
        letters.append(pool[(byte >> 4) % len(pool)])
    return "".join(letters)


def image_html(word: str, color: str, pt: float, bold: bool = False) -> str:
    """The <img> a page uses to ask for the pixelated *word* (a stand_in)
    in *color* ('#rrggbb') at *pt* points, bold or not."""
    token = word.replace(" ", "_")
    return (f'<img src="{MASK_SCHEME}:{token}?color={color.lstrip("#")}'
            f'&amp;pt={float(pt):.2f}&amp;b={1 if bold else 0}" '
            f'alt="hidden name" style="vertical-align:middle">')


def mask_request(url: QUrl) -> tuple[str, str, float, bool] | None:
    """(word, color, pt, bold) from a mask: URL the page asked for, None
    when any part is malformed."""
    if url.scheme() != MASK_SCHEME:
        return None
    token = url.path()
    if not _WORD.match(token):
        return None
    query = QUrlQuery(url)
    color = query.queryItemValue("color")
    if len(color) != 6 or any(c not in "0123456789abcdefABCDEF" for c in color):
        return None
    try:
        pt = float(query.queryItemValue("pt") or 0)
    except ValueError:
        return None
    if not 3.0 <= pt <= 72.0:
        return None
    bold = query.queryItemValue("b") == "1"
    return token.replace("_", " "), f"#{color}", pt, bold


def mask_image(word: str, color: str, pt: float, bold: bool, base_font: QFont,
               dpr: float = 1.0) -> QImage | None:
    """The pixelated *word* at *pt* points in *base_font*'s family, drawn
    in *color* at device pixel ratio *dpr*, the line's height tall and the
    word's advance wide; None for an empty word, a colour that is not one
    or a size that is not one."""
    paint = QColor(color)
    if not word or not paint.isValid() or not 3.0 <= float(pt) <= 72.0:
        return None
    dpr = max(1.0, float(dpr))
    key = (word, paint.name(), round(float(pt), 2), bool(bold), base_font.family(), dpr)
    if key not in _images:
        _images[key] = _draw(word, paint, float(pt), bool(bold), base_font, dpr)
    return _images[key]


def _draw(word: str, color: QColor, pt: float, bold: bool, base_font: QFont,
          dpr: float) -> QImage:
    font = QFont(base_font)
    font.setPointSizeF(pt)
    font.setBold(bold)
    metrics = QFontMetricsF(font)
    width = max(1, ceil(metrics.horizontalAdvance(word)))
    height = max(1, ceil(metrics.height()))
    device_w, device_h = max(1, round(width * dpr)), max(1, round(height * dpr))
    image = QImage(device_w, device_h, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    image.setDevicePixelRatio(dpr)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setFont(font)
    painter.setPen(color)
    painter.drawText(QRectF(0, 0, width, height), Qt.AlignLeft | Qt.AlignVCenter, word)
    painter.end()
    # Pixelate: average each block, then blow the blocks back up
    block = max(2, round(height / BLOCKS_PER_LINE)) * dpr
    small = image.scaled(max(1, ceil(device_w / block)), max(1, ceil(device_h / block)),
                         Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    pixelated = small.scaled(device_w, device_h, Qt.IgnoreAspectRatio, Qt.FastTransformation)
    pixelated.setDevicePixelRatio(dpr)
    return pixelated


class NameMask:
    """Which names a fight's rendering hides, and how. An inactive mask
    (the default everywhere) is the identity."""

    def __init__(self, active: bool = False, keep: Iterable[str] = (),
                 hidden: Iterable[str] = ()):
        self.active = bool(active)
        self._keep = frozenset(keep)
        self._hidden = frozenset(hidden)

    @classmethod
    def for_entry(cls, entry, hide: bool) -> "NameMask":
        """The mask for a fight entry: inactive unless *hide*; otherwise
        keeping the local player's handle and character name and knowing
        the other players' character names, from the entry's full roster
        (player_names) when it has one, else from its rows."""
        if not hide:
            return cls()
        keep, hidden = set(), set()
        roster = getattr(entry, "player_names", None) or getattr(entry, "players", None) or []
        for p in roster:
            names = {name for name in (str(p.get("name") or ""), str(p.get("character") or ""))
                     if name and not is_anon(name)}
            if p.get("is_local"):
                keep |= names
            else:
                hidden |= names
        return cls(True, keep, hidden - keep)

    @classmethod
    def for_entries(cls, entries, hide: bool) -> "NameMask":
        """The mask for several fights at once (a boss's pulls in a row):
        every fight's local player kept, every other player hidden."""
        if not hide:
            return cls()
        keep, hidden = set(), set()
        for entry in entries:
            mask = cls.for_entry(entry, True)
            keep |= mask._keep
            hidden |= mask._hidden
        return cls(True, keep, hidden - keep)

    @property
    def hidden(self) -> frozenset:
        """The names the mask hides by name: the other players' handles
        and character names it was made with, as the log writes them; none
        while the mask is off, when it hides nothing. For a caller that
        looks through a text in a way of its own, which hides() and
        text_in() cannot do for it: a marker's label is looked through
        whatever its capitals and for a handle without its @
        (gui.positions_markers.names_a_player). It is not all the mask
        hides: a handle that is not kept is hidden by its @ alone (hides),
        and no list holds those."""
        return self._hidden if self.active else frozenset()

    def hides(self, name) -> bool:
        """Whether *name* is another player's, or names another player's
        companion, and the mask is on."""
        if not self.active:
            return False
        name = str(name or "")
        if name in self._hidden:
            return True
        name, _ = _owner(name)
        if not name or name in self._keep:
            return False
        return name.startswith("@") or name in self._hidden

    def _split(self, name: str) -> tuple[str, str]:
        """(the part hidden, the part kept) of a name the mask hides: a
        companion's owner and its "'s Companion", unless the whole name is
        another player's (a character can be called "Bob's Companion")."""
        return (name, "") if name in self._hidden else _owner(name)

    def text(self, name) -> str:
        """*name* as plain text: itself, or @ and a block per character
        (a companion's: its owner's part only)."""
        name = str(name or "")
        if not self.hides(name):
            return name
        name, suffix = self._split(name)
        return ("@" if name.startswith("@") else "") + BLOCK * len(_body(name)) + suffix

    def text_in(self, text, hidden: str | None = None) -> str:
        """*text*, a line that names players among other words (an event's
        who and detail, gui.events_tab), with each name the mask hides as
        text() writes it: every handle, a companion's "<handle>'s
        Companion" with it, and every other player's character name the
        fight knows, as a whole word. With *hidden*, each is that word
        instead (a companion's suffix kept), for a screen reader."""
        text = str(text or "")
        if not self.active or not text:
            return text

        def swap(match):
            name = match.group(0)
            if not self.hides(name):
                return name
            if hidden is None:
                return self.text(name)
            return hidden + self._split(name)[1]

        out = _HANDLE_IN_TEXT.sub(swap, text)
        characters = sorted((name for name in self._hidden if not name.startswith("@")),
                            key=len, reverse=True)
        if characters:
            words = re.compile(r"(?<![\w@" + BLOCK + r"])(?:" + "|".join(map(re.escape, characters))
                               + r")(?!\w)")
            out = words.sub(swap, out)
        return out

    def html(self, name, color: str, pt: float, bold: bool = False) -> str:
        """*name* for a rich-text page: escaped, or @ and the pixelated
        stand-in in *color* at *pt* points (image_html; a companion's: its
        owner's part only)."""
        name = str(name or "")
        if not self.hides(name):
            return html.escape(name)
        name, suffix = self._split(name)
        at = "@" if name.startswith("@") else ""
        return at + image_html(stand_in(name), color, pt, bold) + html.escape(suffix)


def inline_code(text: str) -> str:
    """*text* as Discord inline code: between two backticks, a backtick
    inside it written as an apostrophe, so no text can end its code early
    (a handle comes from a log file, which anyone can write, though no
    handle of the game was found to hold one: session_recap has the
    count). A longer fence around it, Markdown's own answer, does not
    hold in Discord, which reads three backticks in a row as the start of
    a code block before it looks for inline code (the review of PR #292)."""
    return "`" + text.replace("`", "'") + "`"


class DiscordMask(NameMask):
    """The mask of a copy made for Discord (session_recap has the design):
    a NameMask whose text() writes each handle it leaves readable as
    inline code, `@handle`, where Discord looks for nobody to mention. A
    companion's owner alone is in the code, "`@handle`'s Companion"; a
    hidden name stays the blocks it was, which name nobody; a character
    name, an enemy and "anon" are no handles and stay as they are. The
    copies name players one at a time, so text_in() and html() are the
    NameMask's own."""

    def text(self, name) -> str:
        name = str(name or "")
        if self.hides(name):
            return super().text(name)
        owner, suffix = _owner(name)
        return inline_code(owner) + suffix if owner.startswith("@") else name


NO_MASK = NameMask()  # the identity: what every renderer uses when given none


def file_names_only(text) -> str:
    """*text* with every path in it cut to its file name (see the module)."""
    return _FOLDERS.sub("", str(text or ""))


def from_game_folder(path) -> str:
    """*path*, where the log is looked for, from the game's own folder on,
    with the Documents folder it is in before it:
    ``Documents\\Elder Scrolls Online\\live\\Logs\\Encounter.log``. That names
    nobody and still says where to look. For a log kept anywhere else, a
    folder of the reader's own below the game's included, it is the file's
    name, since any of its folders can be somebody's name. To cut the home
    folder off alone would not do: it leaves ``OneDrive - <company>``, and a
    log under ``D:\\<name>`` is not in it."""
    path = Path(path)
    parts = [part.casefold() for part in path.parts]
    if GAME_FOLDER.casefold() not in parts:
        return path.name
    start = len(parts) - 1 - parts[::-1].index(GAME_FOLDER.casefold())
    if not _THE_GAMES.issuperset(parts[start + 1:-1]):
        return path.name
    if start and parts[start - 1] == "documents":
        start -= 1
    return str(Path(*path.parts[start:]))
