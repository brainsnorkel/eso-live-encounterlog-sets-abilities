"""
Crutch Alerts' position markers, read from the copy of the addon the user
has installed: where a raid stands for a mechanic, as the addon shows it.

Design: Crutch Alerts' markers. Crutch Alerts, by Kyzeragon, has no markers
of the user's. Every place it marks is a number in its own Lua, and its
saved variables hold switches and sizes only (checked: the one x and y keys
in them are places of its panels on the screen). So the places are read
from the installed addon each time, and nothing of it is in the app: no
licence is stated for it, several layouts are credited there to other
players, and a copy would go stale at the addon's next update. With no
addon installed there are no markers.

No Lua is run. The places are in two tables of icons/WorldIcons.lua, read
as text by a small reader of Lua's table form (read_table): comments,
keys written bare or in brackets, tables in tables, strings and numbers.
True, false and nil are read as such, and one number over another
(183/255) as the number it makes. A value that is anything else, a name
such as C.RED, a call or a function, is kept as the text it was written
with (Opaque) and never worked out. An icon's size is such a value: a
function that reads a setting.

    local data = {
        ["Name1"] = {x = 1, y = 2, z = 3, texture = "...dds", size = Getter},
    }
    local iconGroups = {
        ["Group"] = {size = Getter, icons = {
            {x = 1, y = 2, z = 3, texture = "...dds", color = C.RED, text = "N"},
        }},
    }

x, y and z are the game's raw world centimetres, with y the height of the
ground: the addon lifts an upright icon by half its size itself. Three
sets are outside the two tables, in the file of their zone, and are read
from there: the ground circle of the Halls of Fabrication's triplets (the
numbers a function falls back on), the two places of Dreadsail Reef's
brands (a table) and the word "Exit" in Ossein Cage (a call's numbers,
whose height is the word's middle and is lowered by half its size, since a
Marker's height is the ground's). The files are the
ones the addon's manifest loads, found by name: of the 106 Lua files in
the installed folder 8 are ones the manifest does not name
(zones/trials/Sunspire.lua beside zones/trials/sunspire/Sunspire.lua),
which the game never reads.

Measured on version 2.30.0 as installed: 60 names in the first table and
16 groups of 118 icons in the second, 182 places with the three sets
outside them, and every one the same to the centimetre as in the study
made of the addon by hand. The five files read have 92 KB together and
5,100 words in the largest; they take 15 to 30 ms the first time, and
after that a call asks the disk for their times and sizes alone, about
2 ms. forget() drops what is held.

The tables name no zone and no boss. Which set belongs where is in the
zone's own code, which switches a set on for one boss, and a setting
chooses between rival layouts of one place. That code is not read: it is
Lua that runs, not a table. So SETS here says it, by the addon's names of
its sets: the zone, the settings that must be on or off, the setting the
size comes from, and the difficulty where the addon looks at it. DEFAULTS
has what the addon takes for a setting nobody changed. SETS was written
from the zone files and icons/WorldIcons.lua of 2.30.0 and DEFAULTS from
its main/CrutchAlerts.lua, and both **must be looked at when the addon
adds a set or a setting**: a set SETS does not know is not shown, since
nothing says where it belongs. unknown_sets() lists those, missing_sets()
the sets known here that are read from the installed addon no more,
missing_healths() the boss healths of HARD_MODE_HEALTH it has no more, and
changed_defaults() the settings whose default the installed addon has
changed, for a look on patch day (scripts/check_addon_markers.py).

Only the places a raid stands by are in SETS. Left out: the eight "Sphere"
places no code shows (LEFT_OUT), the seasonal hidden presents, the points
that are only measured from and never drawn (the Maw of Lorkhaj's pads,
Taleria's platform) and the strips of Storm Breath, which are telegraphs
of a moment.

What is shown: every set of the fight's zone that the settings and the
fight's difficulty leave on. The boss and the phase are not applied. A set
sits in its own boss's room, so the map decides: map_world turns a place
into a share of a map and drops what is off the map or on another floor.

The difficulty does not part that way. The layouts of the Chimera's three
rooms for hard mode, veteran and normal lie over each other (the second
glyph of hard mode is the first of normal), four of the Orphic mirrors are
there on veteran only, and so are Xoryn's Tempest and, on hard mode alone,
Lokkestiiz's places. The addon shows one layout, and so does read(), by
its *veteran* and *hard_mode*. Given all together, which is what this
module did first, the Chimera's rooms hold 36 numbers, 21 of them within
3 m of another number (the installed 2.30.0, 2026-12-28).

Veteran is on the log's ZONE_CHANGED line. Hard mode is not, and the addon
does not ask the game for it either: it compares the first boss's greatest
health with a number, and the log has every unit's greatest health.
HARD_MODE_HEALTH has the two numbers and hard_mode() the answer for a
fight. Of the maintainer's split logs (2026-12-28), 21 of the 42 veteran
ones of Sunspire hold Lokkestiiz's hard-mode health. None of the 16 of
Sanity's Edge holds the Chimera's, and 14 hold half of it, which the addon
takes for veteran. A difficulty the caller does not know is taken for
veteran, as 169 of the 185 logs of the seven zones are, and for not hard
mode: so a set of hard mode alone is shown only to a caller that says hard
mode, and no two layouts of one spot are ever given together.

The settings are the account's, the one that logged the fight
(Logger.handle), from the Options in the addon's saved variables, which
lua_tables reads; an account that is not there has the defaults, as it
would in the game, and so has everyone when there is no file. The addon
can keep one table for every account instead (installationWide), which is
then the one read. A file that is there and does not read, held by
another program or half written, is UNREADABLE and no markers: at the
defaults, which it was at first, a set the account had switched off was
drawn and of two rival layouts the other one, with nothing to say so (the
second review of #550). It lasts until the game has written the file, or
the other program has let it go.

A zone with sets that the settings or the difficulty leave none of is
SWITCHED_OFF and not NOTHING_HERE. With nothing changed in the addon that
is Ossein Cage, whose 59 places are off until its user turns them on.

An icon is drawn as the addon does where the Marker can say it: standing
unless the account's "flat" is on (an icon with text that says faceCamera
stands always), as wide as the size setting times the getter's factor
divided by 1.5 (the default of 150 gives 90 cm), and as see-through as
placedPositioning.opacity (0.8). A text that has no picture is half as
wide as that: the addon writes an icon's text at half the icon's size, and
a Marker that is a text alone is as wide as its font is high. So the
Chimera's numbers, on icons of 180 cm that show nothing else, are 90 cm.
Drawn at 180 a 1 was 1.3 m high where the addon's is 0.64. In the
isometric view they stand on the ground as every upright marker does; in
the game such a text hangs in the middle of its icon, 45 cm higher. The
addon's pictures are not the app's to ship, so a marker has a shape, a
colour and a text of the app's own, worked out from the texture's name
(glyph): the addon's textures are diamonds in four colours with a digit,
a circle, a square and chevrons. The path is given too, for a window that
draws the user's own file.

Every file is someone else's: a path stays inside the AddOns folder by
player_icon_book's rules, the path of a picture that a marker carries too
(a texture named //server/share/x.dds or ../../x.dds is a marker without a
picture), a file is at most MAX_FILE long (asked for
before it is read), tables are at most MAX_DEPTH deep, a number that is
not finite is no number, and what cannot be read is no markers and never
an error.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import NamedTuple

import lua_tables
from addon_folder import manifest_of
from addon_markers import (
    CHEVRON,
    CIRCLE,
    CRUTCH,
    DIAMOND,
    ICON,
    NO_FILE,
    NO_FOLDER,
    NONE,
    NOTHING_HERE,
    PICTURE,
    RING,
    SQUARE,
    SWITCHED_OFF,
    UNREADABLE,
    Found,
    Logger,
    Marker,
    Places,
    ask_paths_again,
    picture_path,
)
from player_icon_book import inside

ADDON = "CrutchAlerts"
AUTHOR = "Kyzeragon"
SAVED_FILE = "CrutchAlerts.lua"
SAVED_TABLE = "CrutchAlertsSavedVariables"
SHARED_TABLE = "CrutchAlertsInstallationWide"   # one table for every account, when the user asks for it

MAX_FILE = 1024 * 1024      # the longest file read; the longest of the addon's has 30 KB
MAX_TOKENS = 200_000        # words in one file; WorldIcons.lua has 5,100
MAX_STRAY = 100             # characters Lua has no use for, before a file is taken for no Lua
MAX_DEPTH = 8               # tables in tables; the addon's go four deep
MAX_VALUES = 20_000         # values in one table; the larger of the two has 700
MAX_PLACE = 10_000_000      # cm from the world's corner: 100 km, where a zone has about 5
MAX_SIZE = 5_000.0          # cm across
MAX_TEXT = 24
MAX_PATH = 200
MAX_OPAQUE = 120
_KEPT = 64                  # files held read

# The settings an icon's see-through comes from, by how the addon draws it
POSITIONING = "drawing.placedPositioning.opacity"
ORIENTED = "drawing.placedOriented.opacity"
FLAT = "drawing.placedPositioning.flat"

# What the addon takes for a setting nobody changed (defaultOptions in
# main/CrutchAlerts.lua, version 2.30.0), by its path in Options
DEFAULTS = {
    POSITIONING: 0.8,
    FLAT: False,
    ORIENTED: 0.6,
    "sunspire.showLokkIcons": True,
    "sunspire.lokkIconsSoloHeal": False,
    "sunspire.lokkIconsSize": 150,
    "sunspire.showYolIcons": True,
    "sunspire.yolLeftIcons": False,
    "sunspire.yolIconsSize": 150,
    "hallsoffabrication.showTripletsIcon": True,
    "hallsoffabrication.showAGIcons": True,
    "hallsoffabrication.agIconsSize": 150,
    "kynesaegis.showFalgravnIcons": True,
    "kynesaegis.falgravnIconsSize": 150,
    "lucentcitadel.showCavotIcon": True,
    "lucentcitadel.cavotIconSize": 100,
    "lucentcitadel.showOrphicIcons": True,
    "lucentcitadel.orphicIconsNumbers": False,
    "lucentcitadel.orphicIconSize": 150,
    "lucentcitadel.showTempestIcons": True,
    "lucentcitadel.tempestIconsSize": 150,
    "osseincage.showTwinsIcons": False,
    "osseincage.useAOCHIcons": False,
    "osseincage.useMiddleIcons": False,
    "osseincage.twinsIconsSize": 100,
    "sanitysedge.showChimeraIcons": True,
    "sanitysedge.chimeraIconsSize": 150,
    "sanitysedge.showAnsuulIcon": True,
    "sanitysedge.ansuulIconSize": 150,
    "dreadsailreef.stackBrands": True,
}


class Rule(NamedTuple):
    """Where a set of the addon belongs and when the addon shows it.

    ``zone`` is the zone's id and ``group`` the name its markers carry
    (Marker.group): the set's own, or the family of an icon the addon
    names singly (LokkBeam for LokkBeam1). ``wants`` is the settings that
    decide, each a path into Options and the value it must have, and every
    one must hold. ``size`` is the path of the size setting and the factor
    the addon's getter puts on it; () for a set that has a size of its own.
    ``veteran`` and ``hard_mode`` are True or False where the addon shows
    the set at that difficulty only, None where it does not look."""

    zone: int
    group: str
    wants: tuple
    size: tuple = ()
    veteran: bool | None = None
    hard_mode: bool | None = None


# The three sets read from a zone's own file, under names of this module's
TRIPLETS_CIRCLE = "TripletsCircle"
BRAND_SPOTS = "BrandSpots"
EXIT_LABEL = "OCExitLabel"


def _named(stem: str, ends: str) -> tuple:
    return tuple(stem + end for end in ends.split())


def _sets() -> dict:
    """SETS, from rows of (zone, group, the addon's names, wants, size,
    veteran, hard mode)."""
    lokk, yol = ("sunspire.lokkIconsSize", 0.9), ("sunspire.yolIconsSize", 0.9)
    orphic, twins = "lucentcitadel.orphicIconSize", ("osseincage.twinsIconsSize", 0.9)
    chimera = ("sanitysedge.chimeraIconsSize", 1.8)
    beasts = "Gryphon Lion Wamasu"
    rows = (
        # Sunspire: Lokkestiiz's places are shown on hard mode alone
        (1121, "LokkBeam", _named("LokkBeam", "1 2 3 4 5 6 7 8 LH RH"),
         {"sunspire.showLokkIcons": True, "sunspire.lokkIconsSoloHeal": False}, lokk, True, True),
        (1121, "SHLokkBeam", _named("SHLokkBeam", "1 2 3 4 5 6 7 8 9 H"),
         {"sunspire.showLokkIcons": True, "sunspire.lokkIconsSoloHeal": True}, lokk, True, True),
        (1121, "YolWing", _named("YolWing", "2 3 4"),
         {"sunspire.showYolIcons": True, "sunspire.yolLeftIcons": False}, yol),
        (1121, "YolHead", _named("YolHead", "2 3 4"),
         {"sunspire.showYolIcons": True, "sunspire.yolLeftIcons": False}, yol),
        (1121, "YolLeftWing", _named("YolLeftWing", "2 3 4"),
         {"sunspire.showYolIcons": True, "sunspire.yolLeftIcons": True}, yol),
        (1121, "YolLeftHead", _named("YolLeftHead", "2 3 4"),
         {"sunspire.showYolIcons": True, "sunspire.yolLeftIcons": True}, yol),
        # Halls of Fabrication: both are on wherever the player is in the zone
        (975, "AGExecute", ("AGExecute",),
         {"hallsoffabrication.showAGIcons": True}, ("hallsoffabrication.agIconsSize", 0.8)),
        (975, TRIPLETS_CIRCLE, (TRIPLETS_CIRCLE,), {"hallsoffabrication.showTripletsIcon": True}),
        # Kyne's Aegis
        (1196, "Falgravn2ndFloor", ("Falgravn2ndFloor",),
         {"kynesaegis.showFalgravnIcons": True}, ("kynesaegis.falgravnIconsSize", 0.9)),
        # Lucent Citadel: the mirrors by number or by compass letter; the
        # four at N, E, S and W are there on veteran only, like the Tempest
        (1478, "CavotSpawn", ("CavotSpawn",),
         {"lucentcitadel.showCavotIcon": True}, ("lucentcitadel.cavotIconSize", 0.9)),
        (1478, "OrphicNum", _named("OrphicNum", "2 4 6 8"),
         {"lucentcitadel.showOrphicIcons": True, "lucentcitadel.orphicIconsNumbers": True}, (orphic, 0.9)),
        (1478, "OrphicNum", _named("OrphicNum", "1 3 5 7"),
         {"lucentcitadel.showOrphicIcons": True, "lucentcitadel.orphicIconsNumbers": True}, (orphic, 0.9), True),
        (1478, "OrphicDirections", ("OrphicDirections",),
         {"lucentcitadel.showOrphicIcons": True, "lucentcitadel.orphicIconsNumbers": False}, (orphic, 0.8)),
        (1478, "OrphicDirectionsVet", ("OrphicDirectionsVet",),
         {"lucentcitadel.showOrphicIcons": True, "lucentcitadel.orphicIconsNumbers": False}, (orphic, 0.8), True),
        (1478, "Tempest", _named("Tempest", "1 2 3 4 5 6 7 8 H1 H2"),
         {"lucentcitadel.showTempestIcons": True}, ("lucentcitadel.tempestIconsSize", 0.9), True),
        # Ossein Cage, the twins: one of two layouts, and the middle beside it
        (1548, "OCAOCH", ("OCAOCH",),
         {"osseincage.showTwinsIcons": True, "osseincage.useAOCHIcons": True}, twins),
        (1548, "OCAlt", ("OCAlt",),
         {"osseincage.showTwinsIcons": True, "osseincage.useAOCHIcons": False}, twins),
        (1548, "OCMiddle", ("OCMiddle",),
         {"osseincage.showTwinsIcons": True, "osseincage.useMiddleIcons": True}, twins),
        (1548, EXIT_LABEL, (EXIT_LABEL,), {"osseincage.showTwinsIcons": True}),
        # Sanity's Edge: the Chimera's rooms, a layout for each difficulty
        (1427, "AnsuulCenter", ("AnsuulCenter",),
         {"sanitysedge.showAnsuulIcon": True}, ("sanitysedge.ansuulIconSize", 0.9)),
        *((1427, name, (name,), {"sanitysedge.showChimeraIcons": True}, chimera, True, True)
          for name in _named("SEChimeraHM", beasts)),
        *((1427, name, (name,), {"sanitysedge.showChimeraIcons": True}, chimera, True, False)
          for name in _named("SEChimeraVet", beasts)),
        *((1427, name, (name,), {"sanitysedge.showChimeraIcons": True}, chimera, False, False)
          for name in _named("SEChimeraNorm", beasts)),
        # Dreadsail Reef: in the game only the player's own spot, for a brand's length
        (1344, BRAND_SPOTS, (BRAND_SPOTS,), {"dreadsailreef.stackBrands": True}),
    )
    sets = {}
    for zone, group, names, wants, *rest in rows:
        for name in names:
            sets[name] = Rule(zone, group, tuple(wants.items()), *rest)
    return sets


# The sets the replay shows, by the addon's name of each (see the module)
SETS = _sets()

# Names in the addon's tables that are known and never shown: no code of
# the addon shows them
LEFT_OUT = frozenset(_named("Sphere", "1 2 3 4 5 6 7 8"))

# The zones a set belongs to
ZONES = frozenset(rule.zone for rule in SETS.values())

# The greatest health of the boss whose hard mode decides a set, by zone:
# Lokkestiiz in Sunspire and the Chimera in Sanity's Edge. These are the
# numbers the addon's zone files compare the first boss's health with
# (2.30.0), to be looked at with SETS (missing_healths says when they are
# others); the module says what the logs hold
HARD_MODE_HEALTH = {1121: 97_025_800, 1427: 93_144_792}


# ------------------------------------------------------- Lua's table form --

class Opaque(NamedTuple):
    """A value of a table that is no table, string, number, true, false or
    nil: a name (C.RED), a call, a sum or a function, as the text it was
    written with. It is never worked out."""

    text: str


class _Bad(ValueError):
    """A file that does not read as Lua's table form."""


NAME, NUMBER, STRING, OP, END = "name", "number", "string", "op", "end"

_TOKEN = re.compile(r"""
    (?P<space>\s+)
  | (?P<block>--\[(?P<block_level>=*)\[)
  | (?P<comment>--[^\n]*)
  | (?P<long>\[(?P<long_level>=*)\[)
  | (?P<string>"(?:[^"\\\n]|\\[\s\S])*"|'(?:[^'\\\n]|\\[\s\S])*')
  | (?P<number>0[xX][0-9a-fA-F]+|(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?)
  | (?P<name>[A-Za-z_][A-Za-z0-9_]*)
  | (?P<op>\.\.\.|\.\.|==|~=|<=|>=|::|[-+*/%^\#<>=(){}\[\];:,.~&|])
""", re.VERBOSE)

_ESCAPE = re.compile(r"\\([0-9]{1,3}|.)", re.DOTALL)
_ESCAPES = {"n": "\n", "t": "\t", "r": "\r"}
_NO_END = (END, "", 0, 0)
_WORDS = {"true": True, "false": False, "nil": None}
_OPEN, _SHUT = ("(", "[", "{"), (")", "]", "}")
_BLOCK_OPEN, _BLOCK_SHUT = ("function", "if", "do", "repeat"), ("end", "until")


def _tokens(text: str) -> list:
    """*text* as Lua's words, each (kind, value, where it starts, where it
    ends), without its comments. A string or a long bracket that never
    closes ends the reading: looked for again at each one, a file of them
    would take the square of its length."""
    tokens: list = []
    at, end, stray = 0, len(text), 0
    match = _TOKEN.match
    while at < end:
        found = match(text, at)
        if found is None:
            stray += 1
            if stray > MAX_STRAY or text[at] in "\"'":
                raise _Bad("not Lua, or a string that never closes")
            at += 1
            continue
        kind, stop = found.lastgroup, found.end()
        if kind in ("block", "long"):
            close = "]" + found.group(kind + "_level") + "]"
            shut = text.find(close, stop)
            if shut < 0:
                raise _Bad("a long bracket that never closes")
            if kind == "long":
                tokens.append((STRING, text[stop:shut], at, shut + len(close)))
            stop = shut + len(close)
        elif kind == STRING:
            tokens.append((STRING, _unescaped(text[at + 1:stop - 1]), at, stop))
        elif kind in (NUMBER, NAME, OP):
            tokens.append((kind, found.group(), at, stop))
        if len(tokens) > MAX_TOKENS:
            raise _Bad("too long")
        at = stop
    return tokens


def _unescaped(text: str) -> str:
    if "\\" not in text:
        return text

    def one(match) -> str:
        code = match.group(1)
        if code[0] in "0123456789":
            return chr(int(code)) if int(code) < 256 else ""
        return _ESCAPES.get(code, code)

    return _ESCAPE.sub(one, text)


def _number(text: str):
    """A number as Lua writes it; Opaque for one that is not finite, or too
    long to be one (Python refuses to read a whole number of 4,300 digits)."""
    if len(text) <= 40:
        try:
            if text[:2] in ("0x", "0X"):
                return int(text, 16)
            value = float(text)
            if math.isfinite(value):
                return int(text) if text.isdigit() else value
        except ValueError:
            pass
    return Opaque(text[:MAX_OPAQUE])


class _Reader:
    """Reads one table out of a file's words, from its opening brace."""

    def __init__(self, text: str, tokens: list, at: int):
        self.text, self.tokens, self.at = text, tokens, at
        self.values = 0

    def _peek(self, ahead: int = 0) -> tuple:
        at = self.at + ahead
        return self.tokens[at] if at < len(self.tokens) else _NO_END

    def _is(self, ahead: int, kind: str, *values: str) -> bool:
        token = self._peek(ahead)
        return token[0] == kind and (not values or token[1] in values)

    def table(self, depth: int = 0) -> dict:
        """The table whose brace is next: its named fields by name, its
        fields in brackets by their key, the rest counted from 1."""
        if depth > MAX_DEPTH:
            raise _Bad("tables too deep")
        self.at += 1
        out: dict = {}
        place = 1
        while not self._is(0, OP, "}"):
            if self._is(0, END):
                raise _Bad("a table that never closes")
            self.values += 1
            if self.values > MAX_VALUES:
                raise _Bad("too many values")
            if self._is(0, OP, "["):
                key = self._key()
            elif self._is(0, NAME) and self._is(1, OP, "="):
                key = self._peek()[1]
                self.at += 2
            else:
                key, place = place, place + 1
            out[key] = self._value(depth)
            if self._is(0, OP, ",", ";"):
                self.at += 1
            elif not self._is(0, OP, "}"):
                raise _Bad("two values with nothing between them")
        self.at += 1
        return out

    def _key(self):
        """The key of a ``[key] = value`` field, past its equals sign."""
        self.at += 1
        kind, value = self._peek()[:2]
        if kind in (STRING, NUMBER) and self._is(1, OP, "]"):
            key = value if kind == STRING else _number(value)
            self.at += 2
        else:
            key = self._opaque(until="]")
            self.at += 1
        if not self._is(0, OP, "="):
            raise _Bad("a key without a value")
        self.at += 1
        return key

    def _value(self, depth: int):
        kind, value = self._peek()[:2]
        if kind == OP and value == "{":
            return self.table(depth + 1)
        if kind == STRING and self._ends(1):
            self.at += 1
            return value
        if kind == NAME and value in _WORDS and self._ends(1):
            self.at += 1
            return _WORDS[value]
        signed = 1 if kind == OP and value == "-" else 0
        if self._is(signed, NUMBER):
            number = _number(self._peek(signed)[1])
            below = 1
            after = signed + 1
            if self._is(after, OP, "/") and self._is(after + 1, NUMBER):    # 183/255, a colour's share
                below = _number(self._peek(after + 1)[1])
                after += 2
            if self._ends(after) and not isinstance(number, Opaque) and not isinstance(below, Opaque) and below:
                number = number if below == 1 else number / below
                if math.isfinite(number):
                    self.at += after
                    return -number if signed else number
        return self._opaque()

    def _ends(self, ahead: int) -> bool:
        return self._is(ahead, OP, ",", ";", "}")

    def _opaque(self, until: str = "}") -> Opaque:
        """Step over a value this reader does not work out, to the comma
        that ends it or to the bracket that closes what it is in. Brackets
        and the blocks of a function are counted, so that a comma or a
        brace inside one ends nothing."""
        start = stop = self._peek()[2]
        depth = 0
        while True:
            kind, value, _begin, end = self._peek()
            if kind == END:
                raise _Bad("a value that never ends")
            if kind == OP and value in _OPEN or kind == NAME and value in _BLOCK_OPEN:
                depth += 1
            elif kind == OP and value in _SHUT or kind == NAME and value in _BLOCK_SHUT:
                if depth == 0:
                    if value != until:
                        raise _Bad("a bracket that closes nothing")
                    break
                depth -= 1
            elif depth == 0 and until == "}" and kind == OP and value in (",", ";"):
                break
            stop = end
            self.at += 1
        return Opaque(" ".join(self.text[start:stop].split())[:MAX_OPAQUE])


def _table(text: str, tokens: list, name: str) -> dict | None:
    """The table a file gives the name *name* (``local name = {`` or
    ``name = {``); None when it has none. Not ``other.name = {``, and not
    a field of that name inside another table or a call's brackets."""
    depth = 0
    for at in range(len(tokens) - 2):
        kind, value = tokens[at][:2]
        if kind == OP:
            depth += (value in _OPEN) - (value in _SHUT)
        elif (depth == 0 and value == name and kind == NAME
              and tokens[at + 1][:2] == (OP, "=") and tokens[at + 2][:2] == (OP, "{")
              and not (at and tokens[at - 1][:2] == (OP, "."))):
            return _Reader(text, tokens, at + 2).table()
    return None


def read_table(text: str, name: str) -> dict | None:
    """The table that Lua source gives the name *name*, as dicts in dicts:
    a named field by its name, a field in brackets by its key, the others
    counted from 1. A value that is no table, string, number, true, false
    or nil is an Opaque. None when the text has no such table or does not
    read as one. No Lua is run."""
    try:
        return _table(text, _tokens(text), name)
    except _Bad:
        return None


# ------------------------------------------------------------- the icons --

class _Icon(NamedTuple):
    """One place of a set, with what does not hang on a setting. *colour*
    is the addon's tint as shares of 1, three or with its see-through four,
    () for none, or the name of one of the addon's colours until the book
    is made. *flat* is None where the account's setting says. *size_cm* is
    0 where the set's size setting says. *opacity* is the setting the
    see-through comes from."""

    x: float
    y: float
    z: float
    texture: str = ""
    text: str = ""
    colour: tuple | str = ()
    flat: bool | None = None
    size_cm: float = 0.0
    opacity: str = POSITIONING
    shape: str = ""             # one this module chose, over the texture's


def _is_place(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) <= MAX_PLACE


def _plain(value, most: int) -> str:
    """A string of a file as text to show or a path to look for: without
    what does not print, and no longer than *most*."""
    if not isinstance(value, str):
        return ""
    return "".join(ch for ch in value[:4 * most] if ch.isprintable())[:most]


def _place(record) -> tuple | None:
    if not isinstance(record, dict):
        return None
    place = tuple(record.get(axis) for axis in ("x", "y", "z"))
    return tuple(map(float, place)) if all(map(_is_place, place)) else None


def _icon(record, in_group: bool) -> _Icon | None:
    """An icon of one of the two tables. In a group, an icon with a text
    is drawn as a control in space: it stands whatever the "flat" setting
    says when it has faceCamera or a direction of its own. Without a text
    the addon draws a plain marker, as it does for every icon of the first
    table."""
    place = _place(record)
    if place is None:
        return None
    texture = _plain(record.get("texture"), MAX_PATH)
    text = _plain(record.get("text"), MAX_TEXT) if in_group else ""
    if not texture and not text:
        return None
    stands = bool(text) and (record.get("faceCamera") is True or "orientation" in record)
    return _Icon(*place, texture, text, _tint(record.get("color")), False if stands else None)


def _tint(value) -> tuple | str:
    """An icon's colour: the name of one of the addon's (C.RED gives RED),
    or its shares of 1 written out."""
    if isinstance(value, Opaque):
        found = re.fullmatch(r"(?:\w+\s*\.\s*)*(\w+)", value.text)
        return found.group(1) if found else ()
    return _colour(value)


def _colour(table) -> tuple:
    """{1, 0.5, 0} or with a fourth for the see-through, as shares of 1."""
    if not isinstance(table, dict) or len(table) not in (3, 4):
        return ()
    shares = tuple(table.get(n) for n in range(1, len(table) + 1))
    if all(isinstance(s, (int, float)) and not isinstance(s, bool) and 0 <= s <= 1 for s in shares):
        return tuple(map(float, shares))
    return ()


def _world_icons(text: str) -> tuple:
    """icons/WorldIcons.lua as ((a set's name, its icons), ...): the names
    of the first table, an icon each, then the groups of the second."""
    tokens = _tokens(text)
    singles, groups = _table(text, tokens, "data"), _table(text, tokens, "iconGroups")
    sets = []
    for name, record in (singles or {}).items():
        icon = _icon(record, False)
        if isinstance(name, str) and icon is not None:
            sets.append((name, (icon,)))
    for name, group in (groups or {}).items():
        icons = group.get("icons") if isinstance(group, dict) else None
        if isinstance(name, str) and isinstance(icons, dict):
            numbered = sorted(key for key in icons if isinstance(key, int))
            found = tuple(icon for icon in (_icon(icons[key], True) for key in numbered) if icon is not None)
            if found:
                sets.append((name, found))
    if not sets:
        raise _Bad("neither table, or no icon in them")
    return tuple(sets)


def _colours(text: str) -> dict:
    """main/Constants.lua: the addon's colours by name, from its lines of
    ``C.RED = {1, 0, 0}``; the ones before a table that does not read."""
    tokens = _tokens(text)
    colours = {}
    at = 0
    while at < len(tokens) - 4:
        if (tokens[at][0] == NAME and tokens[at + 1][:2] == (OP, ".") and tokens[at + 2][0] == NAME
                and tokens[at + 3][:2] == (OP, "=") and tokens[at + 4][:2] == (OP, "{")):
            reader = _Reader(text, tokens, at + 4)
            try:
                colour = _colour(reader.table())
            except _Bad:
                break
            if colour:
                colours[tokens[at + 2][1]] = colour
            at = reader.at
        else:
            at += 1
    return colours


def _triplets_circle(text: str) -> tuple:
    """zones/trials/HallsOfFabrication.lua: the ground circle of the
    triplets' Shock Field. Its place and its radius in metres are what
    EnableTripletsCircle falls back on: a line for each of x, y, z and
    radius that gives the name itself or a number (``x = x or 1234``,
    with the addon's number). The addon draws it red, flat, with the
    see-through of its oriented textures."""
    tokens = _tokens(text)
    for at in range(1, len(tokens)):
        if tokens[at][:2] == (NAME, "EnableTripletsCircle") and tokens[at - 1][:2] == (NAME, "function"):
            found: dict = {}
            for here in range(at + 1, min(at + 400, len(tokens) - 4)):
                kind, name = tokens[here][:2]
                if (kind, name) == (NAME, "function"):
                    break
                if (kind == NAME and name in ("x", "y", "z", "radius") and tokens[here + 1][:2] == (OP, "=")
                        and tokens[here + 2][:2] == (NAME, name) and tokens[here + 3][:2] == (NAME, "or")
                        and tokens[here + 4][0] == NUMBER):
                    found.setdefault(name, _number(tokens[here + 4][1]))
            place, radius = _place(found), found.get("radius")
            if place is not None and _is_place(radius) and 0 < radius * 200 <= MAX_SIZE:
                return (_Icon(*place, f"{ADDON}/assets/floor/circle.dds", "", "RED", True,
                              radius * 200, ORIENTED),)
            break
    return ()


def _brand_spots(text: str) -> tuple:
    """zones/trials/dreadsailreef/DreadsailReef.lua: where a pair with
    matching brands stacks, its table BRAND_SPOTS. The addon puts one of
    the game's own pictures there, 1.5 m across and magenta, facing the
    camera and solid: its CreatePlacedIcon works out the see-through set
    for placed icons (drawing.placedIcon.opacity) and then hands the
    colour on without it. The numbers are this module's: the addon's two
    icons are alike."""
    spots = _table(text, _tokens(text), "BRAND_SPOTS") or {}
    icons = []
    for key in sorted(key for key in spots if isinstance(key, int)):
        place = _place(spots[key])
        if place is not None:
            icons.append(_Icon(*place, "/esoui/art/actionbar/stateoverlay_vulnerable.dds", str(key),
                               (1.0, 0.0, 1.0, 1.0), False, 150.0, shape=CIRCLE))
    return tuple(icons)


def _labels(text: str) -> tuple:
    """zones/trials/osseincage/Twins.lua: a word hung in the world by
    ``CreateSpaceLabel("Exit", x, y, z, fontSize, ...)``, white and not
    see-through. The size is twice the font's, since a text of more than
    two letters is drawn smaller than its marker is wide
    (positions_markers.text_px): the font of 120 cm is 144 there. The
    call's height is the word's middle and not the ground, so it is
    lowered by half that size, as a Marker has it: what draws a standing
    marker lifts it by as much again."""
    tokens = _tokens(text)
    icons = []
    shape = (OP, "("), STRING, (OP, ","), NUMBER, (OP, ","), NUMBER, (OP, ","), NUMBER, (OP, ","), NUMBER
    for at in range(len(tokens) - len(shape)):
        if tokens[at][:2] != (NAME, "CreateSpaceLabel"):
            continue
        words = tokens[at + 1:at + 1 + len(shape)]
        if all(word[0] == want or word[:2] == want for word, want in zip(words, shape)):
            label = _plain(words[1][1], MAX_TEXT)
            x, y, z, font = (_number(word[1]) for word in words[3::2])
            fits = _is_place(font) and 0 < font * 2 <= MAX_SIZE
            place = _place({"x": x, "y": y - font, "z": z}) if fits and _is_place(y) else None
            if label and place is not None and len(icons) < 8:
                icons.append(_Icon(*place, "", label, (1.0, 1.0, 1.0, 1.0), False, font * 2.0))
    return tuple(icons)


def _default_options(text: str) -> dict:
    """main/CrutchAlerts.lua: the addon's own defaults."""
    return _table(text, _tokens(text), "defaultOptions") or {}


def _listed(text: str) -> dict:
    """The Lua files a manifest loads, but for a line with $(language) in
    it, each by its name without folders in small letters: the first of a
    name where two folders have one (default.lua in 2.30.0, which is not
    read here)."""
    files: dict = {}
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if line.lower().endswith(".lua") and line[0] not in ";#" and "$" not in line:
            files.setdefault(line.replace("\\", "/").rsplit("/", 1)[-1].lower(), line)
    return files


# -------------------------------------------------------------- the files --

class _Read(NamedTuple):
    """A file as one of the functions above reads it, or why not."""

    value: object = None
    why: str = ""


_held: dict = {}    # (a file's path, the function that read it): (its time and size, what it read as)


def _load(path: Path | None, parse) -> _Read:
    """*parse* of the text of the file at *path*, read again only when its
    size or its time has changed, and the pictures' paths are then asked
    about again too. What does not read as expected is held as well, and
    not tried again until the file changes. A file another program holds
    is not: it is asked for again the next time."""
    try:
        at = path.stat() if path is not None else None
    except OSError:
        at = None
    if at is None:
        return _Read(why=NO_FILE)
    key, stamp = (str(path), parse), (at.st_mtime_ns, at.st_size)
    held = _held.get(key)
    if held is not None and held[0] == stamp:
        return held[1]
    ask_paths_again()
    if at.st_size > MAX_FILE:
        read = _Read(why=UNREADABLE)
    else:
        try:
            data = path.read_bytes()
        except OSError:
            return _Read(why=UNREADABLE)
        try:
            if len(data) > MAX_FILE:
                raise _Bad("grew while it was read")
            read = _Read(parse(data.decode("utf-8", errors="replace")))
        except _Bad:
            read = _Read(why=UNREADABLE)
    if len(_held) >= _KEPT:
        _held.clear()
    _held[key] = (stamp, read)
    return read


def _addon_file(addons: Path, listed: dict, name: str, parse) -> _Read:
    """The addon's file of this name, of those its manifest loads."""
    line = listed.get(name.lower())
    path = inside(addons / ADDON, line) if line else None
    return _load(path, parse)


def _installed(addons: Path) -> _Read:
    """The files the installed addon's manifest loads (_listed)."""
    try:
        manifest = manifest_of(addons / ADDON)
    except (OSError, ValueError):
        manifest = None
    return _load(manifest, _listed)


def _book(addons: Path) -> _Read:
    """Every set of the installed addon as ((name, its icons), ...), with
    the colours the addon names worked out. NO_FILE with no addon there,
    UNREADABLE when its tables are not where or what they were."""
    listed = _installed(addons)
    if listed.why:
        return listed
    icons = _addon_file(addons, listed.value, "WorldIcons.lua", _world_icons)
    if icons.why:
        return _Read(why=UNREADABLE)
    sets = list(icons.value)
    for name, file, parse in ((TRIPLETS_CIRCLE, "HallsOfFabrication.lua", _triplets_circle),
                              (BRAND_SPOTS, "DreadsailReef.lua", _brand_spots),
                              (EXIT_LABEL, "Twins.lua", _labels)):
        found = _addon_file(addons, listed.value, file, parse).value
        if found:
            sets.append((name, found))
    colours = _addon_file(addons, listed.value, "Constants.lua", _colours).value or {}
    return _Read(tuple((name, tuple(_tinted(icon, colours) for icon in icons)) for name, icons in sets))


def _tinted(icon: _Icon, colours: dict) -> _Icon:
    """*icon* with the colour it names looked up: in the addon's own, then
    by the name in this module's palette, else none."""
    if not isinstance(icon.colour, str):
        return icon
    shares = colours.get(icon.colour) or tuple(part / 255 for part in _PALETTE.get(icon.colour.lower(), ()))
    return icon._replace(colour=shares)


# ----------------------------------------------------------- the settings --

def _saved_tables(saved: Path | None) -> dict:
    """The tables of the addon's saved variables, {} with no file there;
    _Bad for a file that is there and is not given or does not read (the
    module has why), a link among them, which is not followed."""
    if saved is None:
        return {}
    path = inside(Path(saved), SAVED_FILE)
    read = _load(path, _saved_text)
    if path is None or read.why == UNREADABLE:
        raise _Bad("the settings cannot be read")
    return read.value or {}


def _saved_text(text: str) -> dict:
    """The two tables the settings can be in, each read by itself
    (lua_tables), so that one that does not read leaves the other: that
    one is None here."""
    tables: dict = {}
    for name in (SAVED_TABLE, SHARED_TABLE):
        try:
            tables.update(lua_tables.parse(text, name))
        except lua_tables.LuaTableError:
            tables[name] = None
    return tables


def _within(table, *keys):
    for key in keys:
        table = table.get(key) if isinstance(table, dict) else None
    return table if isinstance(table, dict) else {}


def _options(saved: Path | None, handle: str) -> dict:
    """The Options of the account *handle* as saved, {} for an account that
    has none: the defaults then apply. An account that keeps the addon's
    one table for every account has that table. _Bad when the one that is
    asked for is there and does not read."""
    tables = _saved_tables(saved) if handle else {}
    options = _within(_told(tables, SAVED_TABLE), "Default", handle, "$AccountWide", "Options")
    if options.get("installationWide") is True:
        shared = _told(tables, SHARED_TABLE)
        if isinstance(shared, dict) and shared:
            return shared
    return options


def _told(tables: dict, name: str):
    """The saved table of that name, {} for none."""
    table = tables.get(name, {})
    if table is None:
        raise _Bad("the settings do not read")
    return table


def _setting(options: dict, path: str):
    """The setting at *path* of the account's Options; the addon's default
    where it is not saved, or is saved as another kind of value than the
    default is."""
    default = DEFAULTS[path]
    value = options
    for part in path.split("."):
        value = value.get(part) if isinstance(value, dict) else None
    if isinstance(default, bool):
        return value if isinstance(value, bool) else default
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return default
    return value


def _shown(rule: Rule, options: dict, veteran: bool, hard_mode: bool) -> bool:
    if any(_setting(options, path) is not wanted for path, wanted in rule.wants):
        return False
    return rule.veteran in (None, veteran) and rule.hard_mode in (None, hard_mode)


def hard_mode(zone_id, healths) -> bool | None:
    """Whether a fight in the zone *zone_id* was on hard mode, for read():
    True when the hard-mode health of the zone's boss in HARD_MODE_HEALTH
    is among *healths*, the greatest health of each enemy the log has in
    the fight, as whole numbers. False when it is not, which is also the
    answer for a fight with another boss of the zone: the sets that hang
    on hard mode are that one boss's. None for a zone where no set hangs
    on it and when no health is given (the module has the reasoning)."""
    wanted = HARD_MODE_HEALTH.get(_zone(zone_id))
    try:
        healths = tuple(healths)
    except TypeError:
        return None
    return wanted in healths if wanted is not None and healths else None


# ------------------------------------------------------------ the markers --

# This module's own colours for the colours the addon's textures are named
# after, as red, green and blue
_PALETTE = {
    "red": (214, 40, 40),
    "blue": (52, 120, 246),
    "orange": (245, 150, 40),
    "magenta": (224, 64, 224),
    "white": (255, 255, 255),
}

_DIAMOND = re.compile(r"diamond(?:_([a-z]+))?(?:_([0-9]{1,2}))?")


def glyph(texture: str) -> tuple:
    """What to draw for one of the addon's textures without having it, by
    its NAME: (the shape, its colour as red, green and blue or None where
    the name has none, the text on it). ``diamond_red_3`` is a red diamond
    with a 3; ``floor/circle`` is a ring on the ground and ``shape/circle``
    a disc; a name that says nothing is PICTURE, and no texture is NONE."""
    if not texture:
        return NONE, None, ""
    parts = texture.replace("\\", "/").lower().split("/")
    stem = parts[-1].removesuffix(".dds")
    if stem == "circle" and parts[-2:-1] == ["floor"]:
        return RING, None, ""
    diamond = _DIAMOND.fullmatch(stem)
    if diamond:
        return DIAMOND, _PALETTE.get(diamond.group(1) or ""), diamond.group(2) or ""
    if stem in ("circle", "square"):
        return (CIRCLE if stem == "circle" else SQUARE), None, ""
    if stem.startswith("chevron"):
        return CHEVRON, None, ""
    return PICTURE, None, ""


def _byte(share: float) -> int:
    return round(255 * min(1.0, max(0.0, share)))


def _marker(icon: _Icon, rule: Rule, options: dict, addons: Path) -> Marker:
    """The Marker of one icon. Its picture is the texture's path as far as
    a marker may carry one (addon_markers.picture_path): a path that
    leaves the AddOns folder is dropped, as the other readers drop it, and
    the game's own art is given without its first slash, as theirs is.
    The shape, the colour and the text do not hang on that path: the
    shape and the text are the icon's own where it has one, else the
    texture's name gives them (glyph), and the colour is the name's, else
    the icon's tint, else white."""
    shape, named, digit = glyph(icon.texture)
    alpha = icon.colour[3] if len(icon.colour) == 4 else _setting(options, icon.opacity)
    if named is None:
        named = tuple(map(_byte, icon.colour[:3])) or _PALETTE["white"]
    size = icon.size_cm
    if not size and rule.size:
        path, factor = rule.size
        # A text without a picture is as wide as its font is high: half the icon (the module)
        size = _setting(options, path) * factor / 1.5 * (1.0 if icon.texture else 0.5)
    return Marker(
        source=CRUTCH, zone_id=rule.zone, kind=ICON, x=icon.x, y=icon.y, z=icon.z,
        size_cm=min(MAX_SIZE, max(1.0, size)),
        flat=_setting(options, FLAT) if icon.flat is None else icon.flat,
        shape=icon.shape or shape,
        rgba=(*named, _byte(alpha)),
        text=icon.text or digit,
        picture=picture_path(addons, icon.texture.removeprefix("/")),
        group=rule.group,
    )


def _zone(zone_id) -> int | None:
    try:
        return int(zone_id)
    except (TypeError, ValueError):
        return None


def read(places: Places, zone_id, logger: Logger, *, veteran: bool | None = None,
         hard_mode: bool | None = None) -> Found:
    """The addon's markers for the zone *zone_id*, as the account that
    logged the fight had them switched: every set of the zone that its
    settings and the fight's difficulty leave on (see the module).
    *veteran* is whether the log's zone is at veteran difficulty and
    *hard_mode* what hard_mode() says of the fight. None is "not known"
    and is taken for veteran and for not hard mode; a fight that is not
    veteran is never on hard mode. The files are read again only when they
    change, which the disk is asked each time: this is for a fight being
    shown, not for each frame of one. The answer is a Found whatever is in
    the files."""
    if places is None or places.addons is None:
        return Found(why=NO_FOLDER)
    try:
        addons = Path(places.addons)
        book = _book(addons)
        if book.why:
            return Found(why=book.why)
        zone = _zone(zone_id)
        options = _options(places.saved, getattr(logger, "handle", "") or "")
        veteran = True if veteran is None else bool(veteran)
        hard = veteran and bool(hard_mode)
        here = [(SETS[name], icons) for name, icons in book.value
                if name in SETS and SETS[name].zone == zone]
        markers = [_marker(icon, rule, options, addons) for rule, icons in here
                   if _shown(rule, options, veteran, hard) for icon in icons]
    except (OSError, ValueError, TypeError, ArithmeticError, LookupError):
        return Found(why=UNREADABLE)  # a shape no one foresaw is a file that cannot be read
    return Found(tuple(markers)) if markers else Found(why=SWITCHED_OFF if here else NOTHING_HERE)


def forget() -> None:
    """Drop what is held of the files, so that each is read again."""
    _held.clear()


def unknown_sets(places: Places) -> tuple:
    """The names of the installed addon's two tables that SETS does not
    know and LEFT_OUT does not name: sets a later version has added, which
    are not shown until they have a row. For a look on patch day; () when
    there are none, or no addon to read."""
    book = _book(Path(places.addons)) if places is not None and places.addons is not None else _Read()
    return tuple(name for name, _icons in book.value or () if name not in SETS and name not in LEFT_OUT)


def missing_sets(places: Places) -> tuple:
    """The names this module knows, in SETS and LEFT_OUT, that were not
    read from the installed addon, sorted: a set the addon has dropped or
    given another name, a set whose places read no more, and every set of
    a table or a function that the reader no longer finds. The other side
    of unknown_sets: a set renamed is in both, under its old name here and
    its new one there. For a look on patch day; () when every one was
    read.

    The reader takes a table it cannot find for an empty one, so that one
    table of the two is enough (a later version may move every icon into
    the groups). Without this the sets of the other are lost from the
    replay and nothing says so: with the first table of the installed
    2.30.0 under another name, 60 of the 79 names are listed and 39 places
    are left of 57; with the second, 16 and 21; with EnableTripletsCircle
    under another name, the one set and 56 (the check's run of 2026-12-28
    on a scratch copy: scripts/check_addon_markers.py).

    With no addon to read, or tables that do not read, the answer is every
    name: none of them was read. That is not unknown_sets' answer for the
    same, which is (): whoever wants to tell an addon that is not there
    from one that has dropped everything asks read() first, as the check
    does."""
    book = _book(Path(places.addons)) if places is not None and places.addons is not None else _Read()
    read = {name for name, _icons in book.value or ()}
    return tuple(sorted((set(SETS) | LEFT_OUT) - read))


def missing_healths(places: Places) -> tuple:
    """The zones of HARD_MODE_HEALTH whose number no file of the installed
    addon has any more, sorted. The addon then compares the boss's health
    with another, as after a patch that changed it, and here every fight
    there would be taken for one that is not hard mode, with nothing to say
    so. A number in a comment is not one the addon compares with: 2.30.0
    notes Lokkestiiz's of an earlier patch in one. For a look on patch day,
    as missing_sets, and like it every zone when there is no addon to read:
    it reads the Lua files the manifest loads (84 in 2.30.0, 0.2 s)."""
    left = dict(HARD_MODE_HEALTH)
    addons = Path(places.addons) if places is not None and places.addons is not None else None
    listed = (_installed(addons).value or {}) if addons is not None else {}
    for name in listed:
        written = _addon_file(addons, listed, name, _numbers).value or ()
        left = {zone: health for zone, health in left.items() if health not in written}
    return tuple(sorted(left))


def _numbers(text: str) -> frozenset:
    """The numbers of a file of the addon's, but for those in its comments."""
    return frozenset(_number(word[1]) for word in _tokens(text) if word[0] == NUMBER)


def changed_defaults(places: Places) -> dict:
    """The settings of DEFAULTS whose default in the installed addon is
    another, each as (this module's, the addon's; None where the addon has
    the setting no more). For a look on patch day; {} when all agree, or
    there is no addon to read."""
    if places is None or places.addons is None:
        return {}
    addons = Path(places.addons)
    listed = _installed(addons)
    theirs = _addon_file(addons, listed.value or {}, f"{ADDON}.lua", _default_options).value
    changed = {}
    for path, mine in DEFAULTS.items() if theirs else ():
        value = theirs
        for part in path.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        if value != mine or isinstance(value, bool) != isinstance(mine, bool):
            changed[path] = (mine, value)
    return changed
