"""Crutch Alerts' position markers (crutch_markers): the addon's tables read
as text, which set belongs to which zone and setting, and what a file that
is not what it should be gives.

Every file here is made up in the shape of the addon's own, in a temporary
folder. What the reader looks a thing up by is the addon's: the names of
its sets, its settings, its tables, its files and its textures, and the
two functions a place is read out of. Nothing else is: the numbers, and
every line of Lua around them, are written for these tests."""

import itertools
import math
import os
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

import crutch_markers as crutch
import player_icon_book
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
    Logger,
    Places,
)

SOMEONE = Logger("8796093000000001", "A Character", "@someone")
STRANGER = Logger("8796093000000002", "Another Character", "@nobody")

EXTRAS = (crutch.TRIPLETS_CIRCLE, crutch.BRAND_SPOTS, crutch.EXIT_LABEL)
GROUPS = ("Falgravn2ndFloor", "OCAOCH", "OCAlt", "OCMiddle", "OrphicDirections", "OrphicDirectionsVet",
          "AGExecute", *(f"SEChimera{level}{beast}" for level in ("HM", "Vet", "Norm")
                         for beast in ("Gryphon", "Lion", "Wamasu")))
SINGLES = tuple(name for name in crutch.SETS if name not in GROUPS + EXTRAS)

# Sunspire's sets with nothing saved, at a difficulty nobody gave: taken for
# veteran and not hard mode. With hard mode Lokkestiiz's are there as well
YOL = {"YolWing", "YolHead"}
LOKK = {"LokkBeam", *YOL}

MANIFEST = """\
; A made-up manifest in the shape of the addon's
## Title: CrutchAlerts
## Version: 9.9.9
## SavedVariables: CrutchAlertsInstallationWide CrutchAlertsSavedVariables

main/CrutchAlerts.lua
main/Constants.lua
lang/default.lua
lang/$(language).lua
zones/trials/dreadsailreef/DreadsailReef.lua
zones/trials/HallsOfFabrication.lua
zones/trials/osseincage/Twins.lua
icons/WorldIcons.lua
drawing/Drawing.xml
"""

HEAD = """\
local Crutch, C = CrutchAlerts, CrutchAlerts.Constants

-- ---- a size, read from a setting ----
local function GetSomeSize()
    return Crutch.savedOptions.somewhere.someSize * 0.9 -- "data = {" in a note is no table
end

--[[ a long note:
local data = { ["Nothing"] = {x = 1, y = 1, z = 1, texture = "no.dds", size = GetSomeSize} }
]]
local icons = {}
"""

TAIL = """\

-- ---- what follows the tables is code, and is not read ----
function Crutch.ShowOne(name)
    local one = data[name]
    if (one) then
        icons[name] = PutSomewhere(one.texture, one.x, one.y, one.z, one.size() / 2)
    end
end
"""


def world_icons(more_data: str = "", more_groups: str = "") -> str:
    """A WorldIcons.lua with every name of SETS that is read from it and invented places: the
    n-th single icon at (1000 + n, 500, 2000 + n), the n-th group's four
    icons from (5000 + 10 n, 600, 7000 + 10 n)."""
    out = [HEAD, "local data = {", "    -- A made-up layout"]
    for n, name in enumerate(SINGLES):
        out.append(f'    ["{name}"] = {{x = {1000 + n}, y = 500, z = {2000 + n}, texture = '
                   f'"CrutchAlerts/assets/shape/diamond_red_{n % 8 + 1}.dds", size = GetSomeSize}},')
    shape = "CrutchAlerts/assets/shape"
    out += [f'    -- ["Gone1"] = {{x = 1, y = 2, z = 3, texture = "{shape}/diamond_red_1.dds", size = GetSomeSize}},',
            f'    ["Sphere1"] = {{x = 7, y = 8, z = 9, texture = "{shape}/diamond_red_1.dds", '
            + "size = function() return 64 end},",
            more_data, "}", "", "-- The groups", "local iconGroups = {"]
    for n, name in enumerate(GROUPS):
        x, z = 5000 + 10 * n, 7000 + 10 * n
        out += [f'    ["{name}"] = {{', "        size = GetSomeSize,", "        icons = {",
                f'            {{x = {x}, y = 600, z = {z}, texture = "{shape}/diamond_blue_2.dds"}}, -- 2',
                f'            {{x = {x + 1}, y = 600, z = {z + 1}, texture = "{shape}/circle.dds", '
                + 'text = "Q1", color = C.RED, faceCamera = true},',
                f'            {{x = {x + 2}, y = 600, z = {z + 2}, text = "3", faceCamera = true}},',
                f'            {{x = {x + 3}, y = 600, z = {z + 3}, texture = "{shape}/circle.dds", '
                + 'color = {0, 1, 0, 0.5}, text = "S"}, -- S',
                "        },", "    },"]
    out += [more_groups, "}", TAIL]
    return "\n".join(out)


CONSTANTS = """\
local C = {}
CrutchAlerts.Constants = C

-- the colours, each three or four shares of 1
C.WHITE = {1, 1, 1}
C.RED = {0.8, 0.2, 0.2} -- not the addon's own red: it is read from here
C.ODD = {51/255, 0, 1}
C.RED_2 = {1, 0, 0, 0.2}
C.PLAIN = C.WHITE -- one name for another: no table, and passed over
C.A_TURN = {-math.pi/4, 0, 0}
C.WORDS = {
    [SOME_NAME_OF_THE_GAME] = "A WORD",
}
"""

# The circle's place is what the function falls back on. Its name and the
# four names it falls back for are what the reader looks for
FABRICATION = """\
local drawn
local function EnableTripletsCircle(x, y, z, radius)
    if (drawn) then
        TakeAway(drawn)
    end
    x = x or 4200
    y = y or 610
    z = z or 5100
    radius = radius or 2.5
    drawn = PutOnTheGround(x, y, z, radius)
end
-- EnableTripletsCircle(1, 2, 3) in a note is no call

function Crutch.WhenTheZoneLoads()
    EnableTripletsCircle()
end
"""

DREADSAIL = """\
local SOME_ID = 1
local BRAND_SPOTS = {
    [1] = {x = 7100, y = 450, z = 9300, displayName = "1 / here"},
    [2] = {x = 7200, y = 451, z = 9400, displayName = "2 / there"},
}
local counted = 0
"""

# The word is hung by a call of this name, whose first five values are read
TWINS = """\
local function WhenTheFightStarts()
    if (Crutch.savedOptions.somewhere.someSwitch) then
        shownWord = Crutch.Drawing.CreateSpaceLabel("Exit", 11200, 3050, 12700, 90, C.WHITE, true)
    end
end
"""


def default_options(**changed) -> str:
    """A main/CrutchAlerts.lua whose defaultOptions are DEFAULTS, but for
    the settings given by path with dots as two underscores."""
    blocks: dict = {}
    for path, value in crutch.DEFAULTS.items():
        value = changed.get(path.replace(".", "__"), value)
        at = blocks
        *folders, last = path.split(".")
        for folder in folders:
            at = at.setdefault(folder, {})
        if value is not None:
            at[last] = value

    def written(table, indent) -> list:
        lines = []
        for key, value in table.items():
            if isinstance(value, dict):
                lines += [f"{indent}{key} = {{ -- a block", *written(value, indent + "    "), f"{indent}}},"]
            else:
                lines.append(f"{indent}{key} = {str(value).lower() if isinstance(value, bool) else value},")
        return lines

    return "\n".join(["-- A made-up file in the shape of the addon's", "local defaultOptions = {",
                      "    installationWide = false,", '    someWord = "THIS", -- or "THAT"', "    someList = {},",
                      *written(blocks, "    "), "}", "local later = {}", ""])


FILES = {
    "CrutchAlerts.addon": MANIFEST,
    "icons/WorldIcons.lua": world_icons(),
    "main/Constants.lua": CONSTANTS,
    "main/CrutchAlerts.lua": default_options(),
    "zones/trials/HallsOfFabrication.lua": FABRICATION,
    "zones/trials/dreadsailreef/DreadsailReef.lua": DREADSAIL,
    "zones/trials/osseincage/Twins.lua": TWINS,
}


def saved_lua(value, indent: str = "") -> str:
    """A value as the game writes it to a saved-variables file."""
    if isinstance(value, dict):
        inner = indent + "    "
        fields = "".join(f'{inner}[{key if isinstance(key, int) else chr(34) + key + chr(34)}] = '
                         f"{saved_lua(item, inner)},\n" for key, item in value.items())
        return f"\n{indent}{{\n{fields}{indent}}}"
    if isinstance(value, bool):
        return str(value).lower()
    return f'"{value}"' if isinstance(value, str) else repr(value)


def saved_file(accounts: dict, shared: dict | None = None) -> str:
    text = "CrutchAlertsSavedVariables =" + saved_lua(
        {"Default": {handle: {"$AccountWide": {"Options": {**options, "version": 1}}}
                     for handle, options in accounts.items()}}) + "\n"
    if shared is not None:
        text += "CrutchAlertsInstallationWide =" + saved_lua(shared) + "\n"
    return text


def install(tmp_path, saved: str | None = None, **changed) -> Places:
    """The made-up addon in a folder of its own, with *changed* files in
    place of FILES' (a path with / as two underscores and no ending; None
    leaves a file out), and what is saved for it."""
    addons, variables = tmp_path / "AddOns", tmp_path / "SavedVariables"
    files = dict(FILES)
    for name, text in changed.items():
        key = next(path for path in FILES if path.rsplit(".", 1)[0].replace("/", "__") == name)
        files[key] = text
    for name, text in files.items():
        if text is not None:
            write(addons / "CrutchAlerts" / name, text)
    variables.mkdir(parents=True, exist_ok=True)
    if saved is not None:
        write(variables / "CrutchAlerts.lua", saved)
    return Places(addons, variables)


def write(path: Path, text) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8", newline="\r\n")


def groups(found) -> set:
    return {marker.group for marker in found.markers}


def everywhere(places, logger=STRANGER, **more) -> list:
    return [marker for zone in sorted(crutch.ZONES) for marker in crutch.read(places, zone, logger, **more).markers]


@pytest.fixture(autouse=True)
def _nothing_held():
    """Each test reads its own files: none held from the one before."""
    crutch.forget()
    yield
    crutch.forget()


# ------------------------------------------------------- Lua's table form --

def test_a_table_is_read_with_its_comments_keys_and_values():
    text = """
    -- data = {1} is only a note
    local other = { data = {"not this one"} }
    local data = {
        -- a line of its own
        ["Name One"] = {x = 4321, y = -765.5, z = 0x10, texture = "Some/path.dds", on = true, off = false, none = nil}, -- 1
        [7] = 'single \\'quotes\\'', --[[ a long note, } and all ]]
        bare = "a \\"quoted\\" word\\n",
        "first"; "second",
        long = [[a long
string]],
        deep = {icons = {{1, 2}, {3}}},
        small = 1.5e-3,
    }
    """
    table = crutch.read_table(text, "data")
    assert table["Name One"] == {"x": 4321, "y": -765.5, "z": 16, "texture": "Some/path.dds",
                                 "on": True, "off": False, "none": None}
    assert table[7] == "single 'quotes'"
    assert table["bare"] == 'a "quoted" word\n'
    assert (table[1], table[2]) == ("first", "second")
    assert table["long"] == "a long\nstring"
    assert table["deep"] == {"icons": {1: {1: 1, 2: 2}, 2: {1: 3}}}
    assert table["small"] == pytest.approx(0.0015)
    assert type(table["Name One"]["x"]) is int


def test_a_value_that_is_no_plain_one_is_kept_as_its_text_and_never_worked_out():
    table = crutch.read_table("""
    local t = {
        size = GetLokkIconsSize,
        color = C.RED,
        made = function() return 100, {1, 2} end,
        picked = function(a) if (a) then return {a, 1} else return 2 end end,
        called = Some.Call("x, }", {1, 2}, other(3)),
        sum = 150 * 0.9,
        joined = "a" .. "b",
        [SOME_CONSTANT] = "by a name",
        [Crutch.ID[1]] = 5,
        after = 12,
    }""", "t")
    assert table["size"] == crutch.Opaque("GetLokkIconsSize")
    assert table["color"] == crutch.Opaque("C.RED")
    assert table["made"] == crutch.Opaque("function() return 100, {1, 2} end")
    assert table["picked"].text.startswith("function(a) if (a)")
    assert table["called"] == crutch.Opaque('Some.Call("x, }", {1, 2}, other(3))')
    assert table["sum"] == crutch.Opaque("150 * 0.9")
    assert table["joined"] == crutch.Opaque('"a" .. "b"')
    assert table[crutch.Opaque("SOME_CONSTANT")] == "by a name"
    assert table[crutch.Opaque("Crutch.ID[1]")] == 5
    assert table["after"] == 12  # the reading went on past every one of them


def test_one_number_over_another_is_a_number():
    assert crutch.read_table("C.X = 1\nlocal t = {183/255, -1/4, 1, 5/0}", "t") == {
        1: pytest.approx(183 / 255), 2: -0.25, 3: 1, 4: crutch.Opaque("5/0")}


@pytest.mark.parametrize("text", [
    "local other = {1}",                        # no table of that name
    "Crutch.data = {1}",                        # a field of something else
    "local data = 5",                           # no table
    "-- local data = {1}",                      # in a note
    "--[[ local data = {1} ]]",
    'local s = "local data = {1}"',             # in a string
    "local data = {1, 2",                       # never closes
    "local data = {x = (1}",                    # a bracket that closes nothing
    "local data = {x = 1)}",
    "local data = {x = function() return 1}",   # a function that never ends
    'local data = {"never closes}',
    "local data = {[[never closes}",
    "local data = {1} --[==[ never closes ]]",
    "local data = {[1 = 2}",
    "local data = {[1] 2}",
    "local data = {1} local s = 'never closes",
    "",
])
def test_what_is_no_table_of_that_name_reads_as_none(text):
    assert crutch.read_table(text, "data") is None


def test_a_number_that_is_not_finite_or_too_long_is_no_number():
    table = crutch.read_table("local t = {1e999, -1e999, " + "9" * 5000 + ", 0x" + "f" * 5000 + ", 12}", "t")
    assert all(isinstance(table[n], crutch.Opaque) for n in (1, 2, 3, 4))
    assert table[5] == 12
    assert isinstance(crutch._number("1e999"), crutch.Opaque)          # where a number is a key, or is read alone
    assert crutch._number("0x10") == 16 and crutch._number("2.5") == 2.5


def test_tables_too_deep_and_too_many_values_are_refused():
    def nested(depth):
        return "local t = " + "{" * depth + "}" * depth

    assert crutch.read_table(nested(crutch.MAX_DEPTH + 1), "t") is not None
    assert crutch.read_table(nested(crutch.MAX_DEPTH + 2), "t") is None
    assert crutch.read_table("local t = " + "{" * 150_000, "t") is None       # and no recursion error
    assert crutch.read_table("local t = {" + "1," * crutch.MAX_VALUES + "}", "t") is not None
    assert crutch.read_table("local t = {" + "1," * (crutch.MAX_VALUES + 1) + "}", "t") is None
    assert crutch.read_table("x = 1 " * crutch.MAX_TOKENS + "local t = {1}", "t") is None


def test_rubbish_reads_as_none_and_never_raises():
    dice = random.Random(20261228)
    for _ in range(40):
        rubbish = bytes(dice.randrange(256) for _ in range(4000)).decode("utf-8", errors="replace")
        assert crutch.read_table(rubbish, "data") is None
    whole = world_icons()
    letters = '{}[]()"\'-=,.;\\\n\x00 abc019/*'
    for _ in range(150):
        cut = dice.randrange(len(whole))
        broken = whole[:cut] + "".join(dice.choice(letters) for _ in range(dice.randrange(1, 6))) \
            + whole[cut + dice.randrange(0, 30):]
        for name in ("data", "iconGroups"):
            assert isinstance(crutch.read_table(broken, name), (dict, type(None)))
        try:
            crutch._world_icons(broken)
        except crutch._Bad:
            pass


def test_a_file_of_openers_that_never_close_is_given_up_at_the_first():
    """Not looked for again at each: that would be the square of the length."""
    for opener in ('"\\"', "--[[ ", "[==[", "' '\n'"):
        assert crutch.read_table("local data = {1}\n" + opener * 100_000, "data") is None
    assert crutch.read_table('local data = {1}\n"' + '\\"' * 200_000, "data") is None


def test_a_value_left_out_or_run_together_is_read_as_it_stands():
    """The reader is no judge of Lua: what the game would refuse may read."""
    assert crutch.read_table("local data = {x = , y = 2}", "data") == {"x": crutch.Opaque(""), "y": 2}
    assert crutch.read_table("local data = {1 2}", "data") == {1: crutch.Opaque("1 2")}


# --------------------------------------------------------------- the sets --

def test_every_setting_a_set_names_has_its_default():
    for name, rule in crutch.SETS.items():
        assert rule.zone in crutch.ZONES and rule.group and rule.wants, name
        for path, wanted in rule.wants:
            assert isinstance(crutch.DEFAULTS[path], bool) and isinstance(wanted, bool), (name, path)
        if rule.size:
            path, factor = rule.size
            assert type(crutch.DEFAULTS[path]) is int and 0 < factor < 3, (name, path)
        else:
            assert name in EXTRAS, name
    assert not crutch.LEFT_OUT & crutch.SETS.keys()
    assert crutch.ZONES == {975, 1121, 1196, 1344, 1427, 1478, 1548}


def test_the_made_up_addon_has_every_set_and_no_other(tmp_path):
    places = install(tmp_path)
    book = crutch._book(places.addons)
    assert book.why == ""
    names = [name for name, _icons in book.value]
    assert sorted(names) == sorted([*crutch.SETS, "Sphere1"])     # the note's "Gone1" and "Nothing" are no sets
    assert crutch.unknown_sets(places) == ()
    assert sum(len(icons) for _name, icons in book.value) == len(SINGLES) + 1 + 4 * len(GROUPS) + 1 + 2 + 1


def test_the_sets_of_a_zone_with_nothing_saved(tmp_path):
    places = install(tmp_path)
    by_zone = {zone: groups(crutch.read(places, zone, SOMEONE)) for zone in sorted(crutch.ZONES)}
    assert by_zone == {
        975: {"AGExecute", "TripletsCircle"},
        1121: YOL,
        1196: {"Falgravn2ndFloor"},
        1344: {"BrandSpots"},
        1427: {"AnsuulCenter", "SEChimeraVetGryphon", "SEChimeraVetLion", "SEChimeraVetWamasu"},
        1478: {"CavotSpawn", "OrphicDirections", "OrphicDirectionsVet", "Tempest"},
        1548: set(),
    }
    assert crutch.read(places, 1548, SOMEONE).why == SWITCHED_OFF       # it has sets there, off by default
    # a caller that knows nothing of the fight is given what one that says veteran is
    for zone in sorted(crutch.ZONES):
        assert crutch.read(places, zone, SOMEONE) == crutch.read(places, zone, SOMEONE, veteran=True, hard_mode=False)


def test_a_set_of_another_zone_is_not_returned(tmp_path):
    places = install(tmp_path)
    for zone in crutch.ZONES:
        for marker in crutch.read(places, zone, SOMEONE).markers:
            assert marker.zone_id == zone and marker.source == CRUTCH and marker.kind == ICON
            assert marker.end is None
    assert not LOKK & groups(crutch.read(places, 975, SOMEONE, hard_mode=True))
    assert groups(crutch.read(places, "1121", SOMEONE, hard_mode=True)) == LOKK   # as the log writes it
    for nowhere in (1, 0, -5, "", "Sunspire", None, 1121.5 + 0.25j):
        found = crutch.read(places, nowhere, SOMEONE)
        assert (found.markers, found.why) == ((), NOTHING_HERE)


def test_an_icon_of_the_first_table_is_a_marker_at_its_place(tmp_path):
    places = install(tmp_path)
    markers = {(m.x, m.z): m for m in crutch.read(places, 1121, SOMEONE, hard_mode=True).markers}
    n = SINGLES.index("LokkBeam3")
    marker = markers[(1000 + n, 2000 + n)]
    assert (marker.y, marker.group, marker.shape, marker.flat) == (500, "LokkBeam", DIAMOND, False)
    assert marker.size_cm == pytest.approx(90)             # 150, the getter's 0.9, and the 1.5 of EnableIcon
    assert marker.rgba == (214, 40, 40, 204)               # the name's red, and 0.8 see-through
    assert marker.text == str(n % 8 + 1)
    assert marker.picture == f"CrutchAlerts/assets/shape/diamond_red_{n % 8 + 1}.dds"
    assert type(marker.x) is float


def test_the_icons_of_a_group_are_drawn_as_the_addon_draws_them(tmp_path):
    places = install(tmp_path)
    n = GROUPS.index("AGExecute")
    plain, lettered, number, flat_letter = crutch.read(places, 975, SOMEONE).markers[:4]
    assert [(m.x, m.y, m.z) for m in (plain, lettered, number, flat_letter)] == [
        (5000 + 10 * n + step, 600, 7000 + 10 * n + step) for step in range(4)]
    assert {m.group for m in (plain, lettered, number, flat_letter)} == {"AGExecute"}
    assert plain.size_cm == pytest.approx(80)               # this group's getter has 0.8
    assert (plain.shape, plain.rgba, plain.text) == (DIAMOND, (52, 120, 246, 204), "2")
    # a circle in the colour the addon's constants give its name, with the icon's text
    assert (lettered.shape, lettered.rgba, lettered.text) == (CIRCLE, (204, 51, 51, 204), "Q1")
    assert lettered.picture == "CrutchAlerts/assets/shape/circle.dds"
    # text alone, white
    assert (number.shape, number.rgba, number.text, number.picture) == (NONE, (255, 255, 255, 204), "3", "")
    # a colour written out, with its own see-through
    assert (flat_letter.shape, flat_letter.rgba, flat_letter.text) == (CIRCLE, (0, 255, 0, 128), "S")
    assert not any(m.flat for m in (plain, lettered, number, flat_letter))


def test_the_three_sets_outside_the_tables(tmp_path):
    places = install(tmp_path, saved=saved_file({"@someone": {"osseincage": {"showTwinsIcons": True}}}))
    ring = crutch.read(places, 975, SOMEONE).markers[-1]
    assert (ring.group, ring.shape, ring.flat) == ("TripletsCircle", RING, True)
    assert (ring.x, ring.y, ring.z, ring.size_cm) == (4200, 610, 5100, 500)     # a radius of 2.5 m
    assert ring.rgba == (204, 51, 51, 153)                 # the constants' red, the 0.6 of oriented textures
    assert ring.picture == "CrutchAlerts/assets/floor/circle.dds"

    first, second = crutch.read(places, 1344, SOMEONE).markers
    assert [(m.x, m.y, m.z, m.text) for m in (first, second)] == [(7100, 450, 9300, "1"), (7200, 451, 9400, "2")]
    assert (first.group, first.shape, first.flat, first.size_cm) == ("BrandSpots", CIRCLE, False, 150)
    assert first.rgba == (255, 0, 255, 255)                # placed icons are not see-through
    # the game's own art, without its first slash: as the other readers give such a path
    assert first.picture == "esoui/art/actionbar/stateoverlay_vulnerable.dds"

    word = crutch.read(places, 1548, SOMEONE).markers[-1]
    assert (word.group, word.shape, word.text, word.flat) == ("OCExitLabel", NONE, "Exit", False)
    assert (word.x, word.z, word.size_cm) == (11200, 12700, 180)
    assert word.y == 3050 - 180 / 2                                    # the word's middle, lowered to its foot
    assert word.rgba == (255, 255, 255, 255)


def test_a_zone_file_that_is_gone_or_changed_takes_only_its_own_set(tmp_path):
    places = install(tmp_path, zones__trials__HallsOfFabrication=None,
                     zones__trials__dreadsailreef__DreadsailReef="local BRAND_SPOTS = GetSpots()\n",
                     zones__trials__osseincage__Twins="CreateSpaceLabel(text, x, y, z, 120)\n",
                     saved=saved_file({"@someone": {"osseincage": {"showTwinsIcons": True}}}))
    assert groups(crutch.read(places, 975, SOMEONE)) == {"AGExecute"}
    assert crutch.read(places, 1344, SOMEONE).why == NOTHING_HERE
    assert groups(crutch.read(places, 1548, SOMEONE)) == {"OCAlt"}
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL


def test_the_triplets_circle_needs_its_place_and_its_radius(tmp_path):
    for line in ("    x = x or 4200\n", "    radius = radius or 2.5\n"):
        crutch.forget()
        places = install(tmp_path / line.split()[0], zones__trials__HallsOfFabrication=FABRICATION.replace(line, ""))
        assert groups(crutch.read(places, 975, SOMEONE)) == {"AGExecute"}
    places = install(tmp_path / "huge", zones__trials__HallsOfFabrication=FABRICATION.replace("2.5", "1e999"))
    assert groups(crutch.read(places, 975, SOMEONE)) == {"AGExecute"}


# ----------------------------------------------------------- the settings --

def test_a_setting_switches_a_set_off_and_its_rival_on(tmp_path):
    places = install(tmp_path, saved=saved_file({
        "@someone": {"sunspire": {"yolLeftIcons": True, "lokkIconsSoloHeal": True}},
        "@another": {"sunspire": {"showYolIcons": False, "showLokkIcons": False}},
    }))
    assert groups(crutch.read(places, 1121, SOMEONE, hard_mode=True)) == {"SHLokkBeam", "YolLeftWing", "YolLeftHead"}
    assert groups(crutch.read(places, 1121, SOMEONE)) == {"YolLeftWing", "YolLeftHead"}
    assert crutch.read(places, 1121, Logger(handle="@another"), hard_mode=True).why == SWITCHED_OFF
    assert groups(crutch.read(places, 1121, STRANGER, hard_mode=True)) == LOKK


def test_why_a_zone_has_none_tells_switched_off_from_none_there(tmp_path):
    """By the settings, and by the difficulty where each set of the zone
    hangs on one. A zone the addon has nothing for, and one whose only set
    is not read from it, have nothing here."""
    off = {"sanitysedge": {"showAnsuulIcon": False}, "dreadsailreef": {"stackBrands": False}}
    places = install(tmp_path, saved=saved_file({"@someone": off}), zones__trials__osseincage__Twins="\n",
                     icons__WorldIcons=world_icons().replace('["SEChimera', '["Gone').replace('["OC', '["Gone'))
    assert crutch.read(places, 1427, SOMEONE) == ((), SWITCHED_OFF)
    assert crutch.read(places, 1344, SOMEONE) == ((), SWITCHED_OFF)
    assert crutch.read(places, 1548, SOMEONE) == ((), NOTHING_HERE)     # its sets are not in this copy
    assert crutch.read(places, 1000, SOMEONE) == ((), NOTHING_HERE)     # no set belongs there
    crutch.forget()
    hard = install(tmp_path / "hard", icons__WorldIcons=world_icons().replace('["Yol', '["Gone'))
    assert crutch.read(hard, 1121, SOMEONE) == ((), SWITCHED_OFF)       # Lokkestiiz's, of hard mode alone
    assert groups(crutch.read(hard, 1121, SOMEONE, hard_mode=True)) == {"LokkBeam"}


def test_the_rival_layouts_of_one_place_never_show_together(tmp_path):
    """Whatever is saved and whatever the difficulty: a setting chooses
    between two layouts of one place, and the difficulty between the
    Chimera's three. In each zone that has rivals, every way that its own
    switches can stand is tried at every difficulty, with the other zones'
    switches left to a die."""
    hard, vet, norm = ({f"SEChimera{level}{beast}" for beast in ("Gryphon", "Lion", "Wamasu")}
                       for level in ("HM", "Vet", "Norm"))
    rivals = (({"LokkBeam"}, {"SHLokkBeam"}), ({"YolWing", "YolHead"}, {"YolLeftWing", "YolLeftHead"}),
              ({"OCAlt"}, {"OCAOCH"}), ({"OrphicNum"}, {"OrphicDirections", "OrphicDirectionsVet"}),
              (hard, vet), (hard, norm), (vet, norm))
    difficulties = [{"veteran": veteran, "hard_mode": hard_mode}
                    for veteran in (None, True, False) for hard_mode in (None, True, False)]
    contested = {group for pair in rivals for side in pair for group in side}
    own: dict = {}      # the zone -> the switches its sets hang on
    for rule in crutch.SETS.values():
        own.setdefault(rule.zone, set()).update(path for path, _wanted in rule.wants)
    zones = {rule.zone for rule in crutch.SETS.values() if rule.group in contested}
    assert zones == {1121, 1427, 1478, 1548}
    switches = [path for path, default in crutch.DEFAULTS.items() if isinstance(default, bool)]
    dice = random.Random(7)
    seen: set = set()
    addons = install(tmp_path).addons      # one addon, read once: only what is saved differs
    for zone in zones:
        paths = sorted(own[zone])
        for number, stand in enumerate(itertools.product((True, False), repeat=len(paths))):
            values = {**{path: dice.random() < 0.5 for path in switches}, **dict(zip(paths, stand, strict=True))}
            saved = tmp_path / f"{zone}-{number}"
            write(saved / "CrutchAlerts.lua", saved_file({"@someone": options_of(values)}))
            for difficulty in difficulties:
                shown = groups(crutch.read(Places(addons, saved), zone, SOMEONE, **difficulty))
                seen |= shown
                for one, other in rivals:
                    assert not (shown & one and shown & other), (values, difficulty, shown)
    assert seen >= contested                            # each was there at some time


def test_the_ossein_cage_layouts(tmp_path):
    def shown(**twins):
        crutch.forget()
        places = install(tmp_path, saved=saved_file({"@someone": {"osseincage": twins}}))
        return groups(crutch.read(places, 1548, SOMEONE))

    assert shown() == set()
    assert shown(useAOCHIcons=True, useMiddleIcons=True) == set()        # the icons are off by default
    assert shown(showTwinsIcons=True) == {"OCAlt", "OCExitLabel"}
    assert shown(showTwinsIcons=True, useAOCHIcons=True) == {"OCAOCH", "OCExitLabel"}
    assert shown(showTwinsIcons=True, useMiddleIcons=True) == {"OCAlt", "OCMiddle", "OCExitLabel"}


def test_the_orphic_mirrors_by_number_or_by_letter(tmp_path):
    places = install(tmp_path, saved=saved_file({"@someone": {"lucentcitadel": {"orphicIconsNumbers": True}}}))
    assert groups(crutch.read(places, 1478, SOMEONE)) == {"CavotSpawn", "OrphicNum", "Tempest"}
    assert sum(m.group == "OrphicNum" for m in crutch.read(places, 1478, SOMEONE).markers) == 8
    assert sum(m.group == "OrphicNum" for m in crutch.read(places, 1478, SOMEONE, veteran=False).markers) == 4
    assert groups(crutch.read(places, 1478, STRANGER)) == {
        "CavotSpawn", "OrphicDirections", "OrphicDirectionsVet", "Tempest"}


def test_the_defaults_apply_where_nothing_is_saved_for_the_account(tmp_path):
    saved = saved_file({"@another": {"sunspire": {"showLokkIcons": False}}})
    places = install(tmp_path, saved=saved)

    def shown(logger, where=places) -> set:
        return groups(crutch.read(where, 1121, logger, hard_mode=True))

    assert shown(Logger(handle="@another")) == YOL          # the one account that switched them off
    assert shown(SOMEONE) == LOKK                           # an account not in the file
    assert shown(Logger()) == LOKK                          # nobody
    assert shown(Logger(handle="@ANOTHER")) == LOKK         # looked up as written
    assert shown(SOMEONE, Places(places.addons, None)) == LOKK                  # no folder of saves
    assert shown(SOMEONE, Places(places.addons, tmp_path / "none")) == LOKK
    for nothing in ("", 'CrutchAlertsSavedVariables =\n{\n    ["Default"] = "words",\n}\n',
                    saved_file({"@someone": {"sunspire": "words", "drawing": 5}}),
                    'CrutchAlertsSavedVariables =\n{\n    ["Default"] = \n    {\n        ["@someone"] = 4,\n    },\n}\n'):
        crutch.forget()
        write(places.saved / "CrutchAlerts.lua", nothing)
        assert shown(SOMEONE) == LOKK, nothing


def test_settings_that_do_not_read_are_unreadable_and_not_the_defaults(tmp_path):
    """At the defaults a set the account has switched off was drawn, with
    nothing to say so. The file half written, as it is caught while the
    game writes it, and what is no table."""
    off = saved_file({"@someone": {"sunspire": {"showYolIcons": False}}})
    places = install(tmp_path, saved=off)
    path = places.saved / "CrutchAlerts.lua"
    assert crutch.read(places, 1121, SOMEONE) == ((), SWITCHED_OFF)
    for broken in (off[:len(off) // 2], "CrutchAlertsSavedVariables = GetThem()\n", "\x00\x01 not a table",
                   b"\xff\xfe\x00{"):
        crutch.forget()
        write(path, broken)
        assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE), broken
        assert groups(crutch.read(places, 1121, Logger())) == YOL      # nobody's settings are asked for
    crutch.forget()
    write(path, off)
    assert crutch.read(places, 1121, SOMEONE) == ((), SWITCHED_OFF)


def test_the_table_of_every_account_that_does_not_read_is_missed_only_when_it_is_asked_for(tmp_path):
    broken = "CrutchAlertsInstallationWide = GetThem()\n"
    places = install(tmp_path, saved=saved_file(
        {"@someone": {"installationWide": True}, "@another": {"installationWide": False}}) + broken)
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)
    assert groups(crutch.read(places, 1121, Logger(handle="@another"))) == YOL


def test_settings_another_program_holds_are_asked_for_again(tmp_path, monkeypatch):
    places = install(tmp_path, saved=saved_file({"@someone": {"sunspire": {"yolLeftIcons": True}}}))
    path = places.saved / "CrutchAlerts.lua"
    read_bytes = Path.read_bytes
    held = [True]

    def busy(self):
        if held[0] and self == path:
            raise PermissionError("another program has it")
        return read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", busy)
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)       # and not the other layout
    held[0] = False                                         # the file itself has not changed
    assert groups(crutch.read(places, 1121, SOMEONE)) == {"YolLeftWing", "YolLeftHead"}


def test_a_setting_saved_as_another_kind_of_value_is_the_default(tmp_path):
    places = install(tmp_path, saved=saved_file({"@someone": {
        "sunspire": {"showLokkIcons": 0, "yolLeftIcons": "true", "lokkIconsSize": True, "yolIconsSize": "300"},
        "drawing": {"placedPositioning": {"opacity": "none", "flat": 1}}}}))
    found = crutch.read(places, 1121, SOMEONE, hard_mode=True)
    assert groups(found) == LOKK
    assert all((m.size_cm, m.flat, m.rgba[3]) == (pytest.approx(90), False, 204) for m in found.markers)
    for odd in (math.inf, -math.inf, math.nan):
        assert crutch._setting({"sunspire": {"lokkIconsSize": odd}}, "sunspire.lokkIconsSize") == 150


def test_the_saved_sizes_the_flat_switch_and_the_see_through(tmp_path):
    places = install(tmp_path, saved=saved_file({"@someone": {
        "lucentcitadel": {"orphicIconSize": 230, "tempestIconsSize": 75, "cavotIconSize": 0},
        "sanitysedge": {"chimeraIconsSize": 10_000_000},
        "drawing": {"placedPositioning": {"opacity": 0.5, "flat": True, "useDepthBuffers": False},
                    "placedOriented": {"opacity": 7}, "placedIcon": {"opacity": -1}}}}))
    sizes = {m.group: m.size_cm for m in everywhere(places, SOMEONE)}
    assert sizes["OrphicDirections"] == pytest.approx(230 * 0.8 / 1.5)
    assert sizes["Tempest"] == pytest.approx(45)
    assert sizes["Falgravn2ndFloor"] == pytest.approx(90)              # not saved: the default
    assert sizes["CavotSpawn"] == 1                                    # never nothing
    assert sizes["SEChimeraVetLion"] == crutch.MAX_SIZE                # nor past the most
    others = [m.size_cm for m in everywhere(places) if m.group.startswith("SEChimera")]
    assert others == pytest.approx([180, 180, 90, 180] * 3)            # the third is a text alone

    plain, lettered, number, flat_letter = crutch.read(places, 975, SOMEONE).markers[:4]
    assert (plain.flat, lettered.flat, number.flat, flat_letter.flat) == (True, False, False, True)
    assert (plain.rgba[3], lettered.rgba[3], number.rgba[3], flat_letter.rgba[3]) == (128, 128, 128, 128)
    ring = crutch.read(places, 975, SOMEONE).markers[-1]
    assert (ring.flat, ring.rgba[3]) == (True, 255)                    # a share of 1 at most
    brand = crutch.read(places, 1344, SOMEONE).markers[0]
    assert (brand.flat, brand.rgba[3]) == (False, 255)                 # solid whatever is saved, as in the game
    assert all(m.flat for m in crutch.read(places, 1121, SOMEONE).markers)


def test_only_an_icon_with_a_text_can_say_that_it_stands(tmp_path):
    """Without a text the addon draws a plain marker, and never looks at
    faceCamera or at a direction."""
    group = """    ["Falgravn2ndFloor"] = {size = GetSomeSize, icons = {
        {x = 1, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/diamond_blue_1.dds", faceCamera = true},
        {x = 2, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/diamond_blue_2.dds", orientation = {0, 1, 0}},
        {x = 3, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = C.RED, text = "a",
         orientation = {0, math.pi, 0}},
        {x = 4, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = C.RED, text = "b",
         faceCamera = false},
    }},"""
    flat = saved_file({"@someone": {"drawing": {"placedPositioning": {"flat": True}}}})
    places = install(tmp_path, saved=flat, icons__WorldIcons=world_icons(more_groups=group))
    assert [m.flat for m in crutch.read(places, 1196, SOMEONE).markers] == [True, True, False, True]
    assert [m.flat for m in crutch.read(places, 1196, STRANGER).markers] == [False] * 4


def test_one_table_for_every_account_is_read_when_the_account_asks_for_it(tmp_path):
    shared = {"sunspire": {"yolLeftIcons": True}}
    places = install(tmp_path, saved=saved_file(
        {"@someone": {"installationWide": True, "sunspire": {"showYolIcons": False}},
         "@another": {"installationWide": False}}, shared))
    assert groups(crutch.read(places, 1121, SOMEONE, hard_mode=True)) == {"LokkBeam", "YolLeftWing", "YolLeftHead"}
    assert groups(crutch.read(places, 1121, Logger(handle="@another"), hard_mode=True)) == LOKK
    crutch.forget()
    write(places.saved / "CrutchAlerts.lua", saved_file(
        {"@someone": {"installationWide": True, "sunspire": {"showYolIcons": False}}}))    # asked for, not there
    assert groups(crutch.read(places, 1121, SOMEONE, hard_mode=True)) == {"LokkBeam"}
    crutch.forget()
    write(places.saved / "CrutchAlerts.lua", saved_file(
        {"@someone": {"installationWide": True, "sunspire": {"showYolIcons": False}}}, {}))    # there, with nothing in it
    assert groups(crutch.read(places, 1121, SOMEONE, hard_mode=True)) == {"LokkBeam"}


def test_the_difficulty_leaves_out_what_the_addon_shows_at_another(tmp_path):
    """One layout of the Chimera's rooms at a time, as in the game, and
    never the three over each other: given together, the real addon's 36
    numbers there have 21 within 3 m of another."""
    places = install(tmp_path, saved=saved_file({"@solo": {"sunspire": {"lokkIconsSoloHeal": True}}}))

    def shown(zone, logger=SOMEONE, **more):
        return groups(crutch.read(places, zone, logger, **more))

    ansuul = {"AnsuulCenter"}
    hard, vet, norm = ({f"SEChimera{level}{beast}" for beast in ("Gryphon", "Lion", "Wamasu")} | ansuul
                       for level in ("HM", "Vet", "Norm"))
    assert shown(1427, veteran=True, hard_mode=True) == hard
    assert shown(1427, veteran=True, hard_mode=False) == vet
    assert shown(1427, veteran=False, hard_mode=False) == norm
    assert shown(1427, veteran=False, hard_mode=True) == norm           # no hard mode off veteran
    # what is not known is veteran, and is not hard mode
    assert shown(1427) == vet
    assert shown(1427, veteran=True) == vet
    assert shown(1427, hard_mode=False) == vet
    assert shown(1427, hard_mode=True) == hard
    assert shown(1427, veteran=False) == norm

    mirrors = {"CavotSpawn", "OrphicDirections"}
    assert shown(1478, veteran=False) == mirrors
    assert shown(1478, veteran=True) == shown(1478) == mirrors | {"OrphicDirectionsVet", "Tempest"}
    assert shown(1478, hard_mode=True) == shown(1478)                   # nothing there hangs on hard mode

    # Lokkestiiz's places, either layout of them: on hard mode alone
    solo = Logger(handle="@solo")
    for veteran, hard_mode in ((None, None), (True, None), (True, False), (None, False), (False, None),
                               (False, False), (False, True)):
        assert shown(1121, veteran=veteran, hard_mode=hard_mode) == YOL, (veteran, hard_mode)
        assert shown(1121, solo, veteran=veteran, hard_mode=hard_mode) == YOL, (veteran, hard_mode)
    for veteran in (None, True):
        assert shown(1121, veteran=veteran, hard_mode=True) == LOKK
        assert shown(1121, solo, veteran=veteran, hard_mode=True) == {"SHLokkBeam", *YOL}
    assert shown(1196, veteran=False, hard_mode=False) == shown(1196, hard_mode=True) == {"Falgravn2ndFloor"}


def test_hard_mode_is_the_boss_health_the_addon_looks_for():
    """Made-up healths but for the two the module holds, which are the
    game's: what the addon compares the first boss's health with."""
    lokkestiiz, chimera = crutch.HARD_MODE_HEALTH[1121], crutch.HARD_MODE_HEALTH[1427]
    # Written out: with another digit no fight there would be hard mode, and nothing would say so
    assert crutch.HARD_MODE_HEALTH == {1121: 97_025_800, 1427: 93_144_792}
    assert crutch.hard_mode(1121, [4_000_000, lokkestiiz, 51_000]) is True
    assert crutch.hard_mode("1121", (lokkestiiz,)) is True                 # the zone as the log writes it
    assert crutch.hard_mode(1121, iter([lokkestiiz])) is True
    assert crutch.hard_mode(1121, [4_000_000, lokkestiiz // 2, lokkestiiz + 1]) is False
    assert crutch.hard_mode(1121, [chimera]) is False                      # another zone's number
    assert crutch.hard_mode(1427, {chimera}) is True
    assert crutch.hard_mode(1427, {chimera // 2}) is False                 # veteran's, half of it
    # not known: no health given, or a zone where no set hangs on hard mode
    for zone, healths in ((1121, ()), (1121, None), (1121, 5), (1478, [lokkestiiz]), (None, [lokkestiiz]),
                          ("Sunspire", [lokkestiiz]), (7, [])):
        assert crutch.hard_mode(zone, healths) is None, (zone, healths)
    # every zone the table names has a set that hangs on hard mode, and no other zone has
    assert {rule.zone for rule in crutch.SETS.values() if rule.hard_mode is not None} == crutch.HARD_MODE_HEALTH.keys()


def test_what_hard_mode_says_goes_straight_into_read(tmp_path):
    places = install(tmp_path)
    health = crutch.HARD_MODE_HEALTH[1121]
    for healths, expected in (([health, 12_000], LOKK), ([health // 2], YOL), ([], YOL)):
        found = crutch.read(places, 1121, SOMEONE, veteran=True, hard_mode=crutch.hard_mode(1121, healths))
        assert groups(found) == expected


def options_of(values: dict) -> dict:
    """Options as saved, from settings by their paths."""
    options: dict = {}
    for path, value in values.items():
        *folders, last = path.split(".")
        at = options
        for folder in folders:
            at = at.setdefault(folder, {})
        at[last] = value
    return options


@pytest.fixture(scope="module")
def addons(tmp_path_factory) -> Path:
    """The made-up addon as it is, for the tests that change only what is
    saved for it: written once, and nobody's to change."""
    return install(tmp_path_factory.mktemp("crutch")).addons


def at_its_difficulty(addons, saved, name: str, values: dict):
    """What read() gives in the zone of the set *name*, at the difficulty
    the addon shows that set at, for an account with *values* saved in the
    folder *saved*, a new one each time: nothing held is of another's."""
    rule = crutch.SETS[name]
    write(saved / "CrutchAlerts.lua", saved_file({"@someone": options_of(values)}))
    return crutch.read(Places(addons, saved), rule.zone, SOMEONE, veteran=rule.veteran, hard_mode=rule.hard_mode)


# One name of each group of markers; the last, so OrphicNum's is one of veteran
ONE_OF_EACH = sorted({rule.group: name for name, rule in crutch.SETS.items()}.values())


@pytest.mark.parametrize("name", ONE_OF_EACH)
def test_every_switch_of_a_set_takes_it_away(addons, tmp_path, name):
    """Each setting a set hangs on, turned the other way by itself."""
    rule = crutch.SETS[name]
    wants = dict(rule.wants)
    assert rule.group in groups(at_its_difficulty(addons, tmp_path / "as wanted", name, wants))
    for path, wanted in wants.items():
        turned = at_its_difficulty(addons, tmp_path / path, name, {**wants, path: not wanted})
        assert rule.group not in groups(turned), path


# Each group's size setting, and how wide in cm its markers are with that
# setting at 300 and with nothing saved. Written out by hand from the
# addon's getters and its defaults, and not worked out from SETS and DEFAULTS
SIZES = {
    "LokkBeam": ("sunspire.lokkIconsSize", 180, 90), "SHLokkBeam": ("sunspire.lokkIconsSize", 180, 90),
    **dict.fromkeys(("YolWing", "YolHead", "YolLeftWing", "YolLeftHead"), ("sunspire.yolIconsSize", 180, 90)),
    "AGExecute": ("hallsoffabrication.agIconsSize", 160, 80),
    "Falgravn2ndFloor": ("kynesaegis.falgravnIconsSize", 180, 90),
    "CavotSpawn": ("lucentcitadel.cavotIconSize", 180, 60),
    "OrphicNum": ("lucentcitadel.orphicIconSize", 180, 90),
    **dict.fromkeys(("OrphicDirections", "OrphicDirectionsVet"), ("lucentcitadel.orphicIconSize", 160, 80)),
    "Tempest": ("lucentcitadel.tempestIconsSize", 180, 90),
    **dict.fromkeys(("OCAOCH", "OCAlt", "OCMiddle"), ("osseincage.twinsIconsSize", 180, 60)),
    "AnsuulCenter": ("sanitysedge.ansuulIconSize", 180, 90),
    **dict.fromkeys((f"SEChimera{level}{beast}" for level in ("HM", "Vet", "Norm")
                     for beast in ("Gryphon", "Lion", "Wamasu")), ("sanitysedge.chimeraIconsSize", 360, 180)),
}


@pytest.mark.parametrize("name", [name for name in ONE_OF_EACH if crutch.SETS[name].size])
def test_every_set_has_the_size_of_its_own_setting(addons, tmp_path, name):
    """Every other size setting is saved as 45, so a set that read its
    neighbour's would be 24, 27 or 54 cm wide."""
    rule = crutch.SETS[name]
    path, wide, untouched = SIZES[rule.group]
    wants = dict(rule.wants)
    others = {other: 45 for other, default in crutch.DEFAULTS.items() if type(default) is int}
    assert path in others and len(others) == 10

    def widths(folder: str, values) -> set:
        found = at_its_difficulty(addons, tmp_path / folder, name, values)
        return {round(marker.size_cm, 6) for marker in found.markers
                if marker.group == rule.group and marker.picture}

    assert widths("300", {**wants, **others, path: 300}) == {wide}
    assert widths("untouched", wants) == {untouched}


def test_a_text_without_a_picture_is_half_as_wide_as_its_icon(addons, tmp_path):
    """The addon writes a text at half its icon's size, and a marker that
    is a text alone is as wide as its font is high. The Chimera's numbers
    are such texts: 90 cm on icons of 180, that show nothing else."""
    for folder, values, widths in (("untouched", {}, [180, 180, 90, 180]),
                                   ("300", {"sanitysedge.chimeraIconsSize": 300}, [360, 360, 180, 360])):
        found = at_its_difficulty(addons, tmp_path / folder, "SEChimeraVetLion", values)
        lion = [marker for marker in found.markers if marker.group == "SEChimeraVetLion"]
        assert [(marker.text, bool(marker.picture)) for marker in lion] == [
            ("2", True), ("Q1", True), ("3", False), ("S", True)]
        assert [marker.size_cm for marker in lion] == pytest.approx(widths)


def test_every_group_with_a_size_setting_is_in_the_table_above():
    assert {rule.group for rule in crutch.SETS.values() if rule.size} == SIZES.keys()
    assert {crutch.SETS[name].group for name in ONE_OF_EACH} == {rule.group for rule in crutch.SETS.values()}


def test_a_saved_file_that_is_a_link_is_not_read(tmp_path, monkeypatch):
    """Where a link leads is not asked (player_icon_book.inside): the
    settings are there and are not read."""
    off = saved_file({"@someone": options_of({"kynesaegis.showFalgravnIcons": False})})
    places = install(tmp_path, saved=off)
    assert crutch.read(places, 1196, SOMEONE).why == SWITCHED_OFF          # read
    crutch.forget()
    link = places.saved / "CrutchAlerts.lua"
    elsewhere = tmp_path / "elsewhere.lua"
    link.replace(elsewhere)
    try:
        link.symlink_to(elsewhere)
    except OSError:
        # No symbolic link can be made here (Windows without the privilege):
        # the disk's answer is stood in for, the rest is the same
        write(link, off)
        is_link = player_icon_book._is_link
        monkeypatch.setattr(player_icon_book, "_is_link", lambda path: Path(path) == link or is_link(path))
    opened = []
    read_bytes = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: opened.append(self) or read_bytes(self))
    assert crutch.read(places, 1196, SOMEONE) == ((), UNREADABLE)
    assert opened and link not in opened and elsewhere not in opened


@pytest.mark.parametrize("texture", [
    "//server/share/diamond_red_2.dds",
    "\\\\\\\\server\\\\share\\\\diamond_red_2.dds",        # \\server\share\... once Lua has read it
    "../../diamond_red_2.dds",
    "CrutchAlerts/../../outside/diamond_red_2.dds",
    "C:/Windows/diamond_red_2.dds",
    "NUL/diamond_red_2.dds",
])
def test_a_texture_that_leaves_the_addons_folder_is_a_marker_without_a_picture(tmp_path, texture):
    """The marker is still drawn, by the texture's name: only the path,
    which a window would open, is not passed on."""
    data = f'    ["YolWing2"] = {{x = 91, y = 92, z = 93, texture = "{texture}", size = GetSomeSize}},'
    places = install(tmp_path, icons__WorldIcons=world_icons(data))
    (wing,) = [m for m in crutch.read(places, 1121, SOMEONE).markers if (m.x, m.z) == (91, 93)]
    assert wing.picture == ""
    assert (wing.group, wing.shape, wing.text, wing.rgba) == ("YolWing", DIAMOND, "2", (214, 40, 40, 204))


def test_a_texture_in_the_addons_folder_or_of_the_game_keeps_its_path(tmp_path, monkeypatch):
    textures = {91: "CrutchAlerts/assets/shape/diamond_red_2.dds", 94: "/esoui/art/made/up/picture.dds",
                97: "OtherAddon/linked/diamond_red_4.dds"}
    data = "\n".join(f'    ["YolWing{n}"] = {{x = {x}, y = 92, z = 93, texture = "{texture}"}},'
                     for n, (x, texture) in enumerate(textures.items(), 2))
    places = install(tmp_path, icons__WorldIcons=world_icons(data))
    linked = places.addons / "OtherAddon" / "linked"
    is_link = player_icon_book._is_link
    monkeypatch.setattr(player_icon_book, "_is_link", lambda path: Path(path) == linked or is_link(path))
    pictures = {m.x: m.picture for m in crutch.read(places, 1121, SOMEONE).markers if m.group == "YolWing"}
    assert pictures == {91: "CrutchAlerts/assets/shape/diamond_red_2.dds",
                        94: "esoui/art/made/up/picture.dds",          # as the other readers give the game's art
                        97: ""}                                       # through a link: not followed


def test_a_picture_once_refused_is_asked_for_again_when_the_addons_files_change(tmp_path, monkeypatch):
    """The answer about a path is kept while the files stay the same: the
    disk is not asked at every reading."""
    def wing(z: int) -> str:
        places = install(tmp_path, icons__WorldIcons=world_icons(
            f'    ["YolWing2"] = {{x = 91, y = 92, z = {z}, texture = "CrutchAlerts/assets/made_up.dds"}},'))
        (marker,) = [m for m in crutch.read(places, 1121, SOMEONE).markers if m.x == 91]
        assert marker.z == z
        return marker.picture

    is_link = player_icon_book._is_link
    linked = tmp_path / "AddOns" / "CrutchAlerts" / "assets"
    with monkeypatch.context() as patched:
        patched.setattr(player_icon_book, "_is_link", lambda path: Path(path) == linked or is_link(path))
        assert wing(93) == ""
    places = Places(tmp_path / "AddOns", tmp_path / "SavedVariables")
    assert [m.picture for m in crutch.read(places, 1121, SOMEONE).markers if m.x == 91] == [""]
    assert wing(9_300) == "CrutchAlerts/assets/made_up.dds"           # another length: another file to the disk


# ------------------------------------------------------------- the glyphs --

@pytest.mark.parametrize("texture, expected", [
    ("CrutchAlerts/assets/shape/diamond_red_1.dds", (DIAMOND, (214, 40, 40), "1")),
    ("CrutchAlerts/assets/shape/diamond_blue_8.dds", (DIAMOND, (52, 120, 246), "8")),
    ("CrutchAlerts/assets/shape/diamond_orange.dds", (DIAMOND, (245, 150, 40), "")),
    ("CrutchAlerts\\assets\\shape\\Diamond_Magenta.DDS", (DIAMOND, (224, 64, 224), "")),
    ("CrutchAlerts/assets/shape/diamond.dds", (DIAMOND, None, "")),
    ("CrutchAlerts/assets/shape/diamond_teal_12.dds", (DIAMOND, None, "12")),    # a colour this module has not
    ("CrutchAlerts/assets/shape/circle.dds", (CIRCLE, None, "")),
    ("CrutchAlerts/assets/floor/circle.dds", (RING, None, "")),
    ("CrutchAlerts/assets/floor/square.dds", (SQUARE, None, "")),
    ("CrutchAlerts/assets/shape/chevron.dds", (CHEVRON, None, "")),
    ("CrutchAlerts/assets/shape/chevronthin.dds", (CHEVRON, None, "")),
    ("CrutchAlerts/assets/somepicture.dds", (PICTURE, None, "")),
    ("/esoui/art/actionbar/stateoverlay_vulnerable.dds", (PICTURE, None, "")),
    ("CrutchAlerts/assets/shape/diamond_red_1_old.dds", (PICTURE, None, "")),
    ("", (NONE, None, "")),
])
def test_a_shape_a_colour_and_a_text_from_a_textures_name(texture, expected):
    assert crutch.glyph(texture) == expected


def test_a_colour_the_addon_names_is_looked_up_then_guessed_from_its_name(tmp_path):
    group = """    ["OCMiddle"] = {size = GetSomeSize, icons = {
        {x = 1, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = C.ODD, text = "a"},
        {x = 2, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = Crutch.Constants.BLUE, text = "b"},
        {x = 3, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = C.NEVERHEARDOF, text = "c"},
        {x = 4, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = GetColor(1), text = "d"},
        {x = 5, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = {2, 0, 0}, text = "e"},
        {x = 6, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/circle.dds", color = C.RED_2, text = "f"},
        {x = 7, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/diamond_red.dds", color = C.ODD},
    }},"""
    saved = saved_file({"@someone": {"osseincage": {"showTwinsIcons": True, "useMiddleIcons": True}}})
    places = install(tmp_path, saved=saved, icons__WorldIcons=world_icons(more_groups=group))
    colours = {m.text: m.rgba for m in crutch.read(places, 1548, SOMEONE).markers if m.group == "OCMiddle"}
    assert colours == {
        "a": (51, 0, 255, 204),         # 51/255 in the constants
        "b": (52, 120, 246, 204),       # not in the constants: this module's blue, by the name
        "c": (255, 255, 255, 204),      # a name that says nothing
        "d": (255, 255, 255, 204),
        "e": (255, 255, 255, 204),      # no share of 1
        "f": (255, 0, 0, 51),           # a colour with its own see-through
        "": (214, 40, 40, 204),         # a texture named for a colour keeps it
    }
    crutch.forget()
    (places.addons / "CrutchAlerts" / "main" / "Constants.lua").unlink()
    colours = {m.text: m.rgba for m in crutch.read(places, 1548, SOMEONE).markers if m.group == "OCMiddle"}
    assert (colours["a"], colours["b"], colours["f"]) == ((255, 255, 255, 204), (52, 120, 246, 204),
                                                           (255, 255, 255, 204))
    assert crutch.read(places, 975, SOMEONE).markers[1].rgba == (214, 40, 40, 204)    # RED by its name


# ------------------------------------------------- sets the table has not --

MORE_DATA = '    ["NewThing1"] = {x = 11, y = 12, z = 13, texture = "CrutchAlerts/assets/shape/diamond_red_1.dds", ' \
            "size = GetSomeSize},"
MORE_GROUPS = """    ["NewGroup"] = {
        size = GetSomeSize,
        icons = {
            {x = 21, y = 22, z = 23, texture = "CrutchAlerts/assets/shape/diamond_blue_1.dds"},
        },
    },"""


def test_a_set_the_table_does_not_know_is_listed_and_not_shown(tmp_path):
    places = install(tmp_path, icons__WorldIcons=world_icons(MORE_DATA, MORE_GROUPS))
    assert crutch.unknown_sets(places) == ("NewThing1", "NewGroup")          # and not Sphere1, which is left out
    assert not {(11.0, 13.0), (21.0, 23.0), (7.0, 9.0)} & {(m.x, m.z) for m in everywhere(places)}
    assert len(everywhere(places)) == len(everywhere(install(tmp_path / "plain")))


def test_unknown_sets_of_no_addon_are_none(tmp_path):
    assert crutch.unknown_sets(Places(None, None)) == ()
    assert crutch.unknown_sets(Places(tmp_path / "nowhere", None)) == ()
    assert crutch.unknown_sets(install(tmp_path, icons__WorldIcons="local data = 5")) == ()
    assert crutch.unknown_sets(None) == ()


# The made-up addon has the first of the eight names that are known and never
# shown (LEFT_OUT). These are the other seven, for an addon with a set under
# every name the module knows
SPHERES = "\n".join(f'    ["Sphere{n}"] = {{x = {30 + n}, y = 8, z = 9, texture = '
                    '"CrutchAlerts/assets/shape/diamond_red_1.dds", size = GetSomeSize},' for n in range(2, 9))
EVERY_NAME = tuple(sorted({*crutch.SETS, *crutch.LEFT_OUT}))


def test_with_every_set_read_none_is_missing(tmp_path):
    whole = install(tmp_path / "whole", icons__WorldIcons=world_icons(SPHERES))
    assert crutch.missing_sets(whole) == ()
    assert crutch.unknown_sets(whole) == ()
    # The names that are never shown are asked for like the others: FILES' addon has one of the eight
    assert crutch.missing_sets(install(tmp_path / "plain")) == tuple(f"Sphere{n}" for n in range(2, 9))
    assert len(EVERY_NAME) == len(crutch.SETS) + len(crutch.LEFT_OUT) == 79


def test_a_set_the_addon_has_no_more_is_missing(tmp_path):
    """Dropped from its table, there with a place that reads no more, or
    in a zone's file that the manifest's folder has no more."""
    icons = world_icons(SPHERES)
    assert icons.count('    ["YolWing3"] = {x = ') == 1
    dropped = install(tmp_path / "dropped", icons__WorldIcons=icons.replace('    ["YolWing3"] = ', '    -- ["YolWing3"] = '))
    assert crutch.missing_sets(dropped) == ("YolWing3",)
    assert crutch.unknown_sets(dropped) == ()
    no_place = install(tmp_path / "no-place",
                       icons__WorldIcons=icons.replace('["YolWing3"] = {x = ', '["YolWing3"] = {east = '))
    assert crutch.missing_sets(no_place) == ("YolWing3",)
    assert "YolWing" in groups(crutch.read(no_place, 1121, SOMEONE))          # its two neighbours are still shown
    no_file = install(tmp_path / "no-file", icons__WorldIcons=icons, zones__trials__HallsOfFabrication=None)
    assert crutch.missing_sets(no_file) == (crutch.TRIPLETS_CIRCLE,)
    several = install(tmp_path / "several", icons__WorldIcons=icons.replace('["YolWing3"] = {x = ', '["YolWing3"] = {east = ')
                      .replace('["AnsuulCenter"] = {x = ', '["AnsuulCenter"] = {east = '),
                      zones__trials__osseincage__Twins="local nothing = 1\n")
    assert crutch.missing_sets(several) == tuple(sorted(["YolWing3", "AnsuulCenter", crutch.EXIT_LABEL]))


def test_a_set_under_another_name_is_missing_and_its_new_name_unknown(tmp_path):
    """One set renamed is in both lists. A table or a function renamed is
    in this one alone: the reader takes what it cannot find for empty, and
    unknown_sets has nothing to say of it."""
    icons = world_icons(SPHERES)
    renamed = install(tmp_path / "set", icons__WorldIcons=icons.replace('["YolWing3"]', '["YolWingThree"]'))
    assert crutch.missing_sets(renamed) == ("YolWing3",)
    assert crutch.unknown_sets(renamed) == ("YolWingThree",)
    assert icons.count("local iconGroups = {") == 1 and icons.count("\nlocal data = {\n") == 1
    table = install(tmp_path / "groups", icons__WorldIcons=icons.replace("local iconGroups = {", "local groupsOfIcons = {"))
    assert crutch.missing_sets(table) == tuple(sorted(GROUPS))
    assert crutch.unknown_sets(table) == ()
    singles = install(tmp_path / "singles", icons__WorldIcons=icons.replace("\nlocal data = {\n", "\nlocal places = {\n"))
    assert crutch.missing_sets(singles) == tuple(sorted({*SINGLES, *crutch.LEFT_OUT}))
    assert crutch.unknown_sets(singles) == ()
    function = install(tmp_path / "function", icons__WorldIcons=icons, zones__trials__HallsOfFabrication=FABRICATION
                       .replace("EnableTripletsCircle", "EnableTheCircle"))
    assert crutch.missing_sets(function) == (crutch.TRIPLETS_CIRCLE,)


def test_with_no_addon_to_read_every_set_is_missing(tmp_path):
    """None of them was read, which is not unknown_sets' answer for the
    same: an addon that is not installed, no folder, and tables that do
    not read."""
    for places in (None, Places(None, None), Places(tmp_path / "nowhere", None),
                   install(tmp_path / "odd", icons__WorldIcons="local data = 5"),
                   install(tmp_path / "gone", icons__WorldIcons=None)):
        assert crutch.missing_sets(places) == EVERY_NAME
        assert crutch.unknown_sets(places) == ()
    (tmp_path / "AddOns" / "CrutchAlerts").mkdir(parents=True)                 # a folder the game loads nothing from
    assert crutch.missing_sets(Places(tmp_path / "AddOns", None)) == EVERY_NAME
    assert EVERY_NAME == tuple(sorted(EVERY_NAME)) and len(set(EVERY_NAME)) == len(EVERY_NAME)


def test_a_boss_health_the_addon_compares_with_no_more_is_missing(tmp_path):
    lokkestiiz, chimera = crutch.HARD_MODE_HEALTH[1121], crutch.HARD_MODE_HEALTH[1427]
    both = f"local HEALTH = {lokkestiiz}\nlocal function IsHard(most)\n    return most == {chimera}\nend\n"
    for name, text, missing in (
            ("both", both, ()),
            ("neither", "", (1121, 1427)),
            ("another", both.replace(str(lokkestiiz), str(lokkestiiz + 1)), (1121,)),
            ("comments", f"-- once {lokkestiiz}\n--[[ {lokkestiiz} ]]\nlocal HEALTH = {chimera}\n", (1121,)),
            ("longer", f"local HEALTH = {lokkestiiz}0\nlocal OTHER = {chimera}\n", (1121,)),
            ("a string", f'local HEALTH = {lokkestiiz}\nlocal WORDS = "{chimera}"\n', (1427,))):
        places = install(tmp_path / name, zones__trials__HallsOfFabrication=FABRICATION + text)
        assert crutch.missing_healths(places) == missing, name
    # In a file the manifest does not load, as an older one an update leaves behind; and with no addon to read
    places = install(tmp_path / "left behind")
    write(places.addons / "CrutchAlerts" / "zones" / "trials" / "Older.lua", both)
    for nothing in (places, None, Places(None, None), Places(tmp_path / "nowhere", None)):
        assert crutch.missing_healths(nothing) == (1121, 1427)


def test_a_default_the_addon_has_changed_is_listed(tmp_path):
    assert crutch.changed_defaults(install(tmp_path / "same")) == {}
    places = install(tmp_path / "changed", main__CrutchAlerts=default_options(
        sunspire__yolLeftIcons=True, osseincage__twinsIconsSize=120, sanitysedge__showAnsuulIcon=None,
        sunspire__showLokkIcons=1))
    assert crutch.changed_defaults(places) == {
        "sunspire.yolLeftIcons": (False, True),
        "osseincage.twinsIconsSize": (100, 120),
        "sanitysedge.showAnsuulIcon": (True, None),
        "sunspire.showLokkIcons": (True, 1),
    }
    assert crutch.changed_defaults(Places(None, None)) == {}
    assert crutch.changed_defaults(Places(tmp_path / "nowhere", None)) == {}
    assert crutch.changed_defaults(install(tmp_path / "gone", main__CrutchAlerts=None)) == {}
    assert crutch.changed_defaults(install(tmp_path / "odd", main__CrutchAlerts="local defaultOptions = {")) == {}


# ------------------------------------------------ files that are not right --

def test_no_folder_and_no_addon(tmp_path):
    assert crutch.read(Places(None, None), 1121, SOMEONE) == ((), NO_FOLDER)
    assert crutch.read(None, 1121, SOMEONE) == ((), NO_FOLDER)
    assert crutch.read(Places(tmp_path / "nowhere", None), 1121, SOMEONE) == ((), NO_FILE)
    (tmp_path / "AddOns" / "CrutchAlerts").mkdir(parents=True)
    assert crutch.read(Places(tmp_path / "AddOns", None), 1121, SOMEONE) == ((), NO_FILE)
    # the tables without a manifest are a folder the game loads nothing from
    write(tmp_path / "AddOns" / "CrutchAlerts" / "icons" / "WorldIcons.lua", world_icons())
    assert crutch.read(Places(tmp_path / "AddOns", None), 1121, SOMEONE) == ((), NO_FILE)
    # an older copy under another name is not the addon
    write(tmp_path / "AddOns" / "CrutchAlerts-bak" / "CrutchAlerts.addon", MANIFEST)
    assert crutch.read(Places(tmp_path / "AddOns", None), 1121, SOMEONE) == ((), NO_FILE)


NO_TABLES = [
    None,                                               # listed, and not there
    "",
    "local data = 5\nlocal iconGroups = nil\n",
    "local data = {\n",                                 # cut short
    "local data = {}\nlocal iconGroups = {}\n",
    'local data = {["LokkBeam1"] = {x = "a", y = 2, z = 3, texture = "t.dds"}}',   # no icon that reads
    'local data = {["LokkBeam1"] = {x = 1e999, y = 2, z = 3, texture = "t.dds"}}',
    'local data = {["LokkBeam1"] = {x = 99999999999, y = 2, z = 3, texture = "t.dds"}}',
    'local data = {["LokkBeam1"] = {x = 1, y = 2, texture = "t.dds"}}',
    'local data = {["LokkBeam1"] = {x = 1, y = 2, z = 3}}',                        # nothing to draw
    'local data = {["LokkBeam1"] = {x = 1, y = 2, z = true, texture = "t.dds"}}',
    'local data = {["LokkBeam1"] = "LokkBeam2"}',
    "return",
    b"\x00\xff\xfe\x80" * 5000,
    b"DDS |\x00\x00\x00" + bytes(range(256)) * 40,
    "local data = " + "{" * 50_000,
    'local data = {["LokkBeam1"] = {x = 1, y = 2, z = 3, texture = "never closes}}',
]


# Numbered: a test's name goes into the environment, which holds no long one
@pytest.mark.parametrize("tables", NO_TABLES, ids=[str(n) for n in range(len(NO_TABLES))])
def test_tables_that_do_not_read_are_unreadable(tmp_path, tables):
    places = install(tmp_path, icons__WorldIcons=tables)
    for zone in (1121, 975, 7):
        assert crutch.read(places, zone, SOMEONE) == ((), UNREADABLE)
    assert crutch.unknown_sets(places) == ()


def test_one_table_of_the_two_is_enough(tmp_path):
    """A later version may move every icon into the groups."""
    whole = world_icons()
    cut = whole.index("local iconGroups")
    only_groups = install(tmp_path / "groups", icons__WorldIcons=HEAD + whole[cut:])
    assert groups(crutch.read(only_groups, 1196, SOMEONE)) == {"Falgravn2ndFloor"}
    assert crutch.read(only_groups, 1121, SOMEONE).why == NOTHING_HERE
    crutch.forget()
    only_data = install(tmp_path / "data", icons__WorldIcons=whole[:cut])
    assert groups(crutch.read(only_data, 1121, SOMEONE)) == YOL


def test_an_icon_that_does_not_read_leaves_the_others(tmp_path):
    data = "\n".join([
        '    ["YolWing2"] = {x = 91, y = 92, z = 1e999, texture = "CrutchAlerts/assets/shape/diamond_red_2.dds"},',
        '    ["YolWing3"] = {x = 91, y = 92, z = 93, texture = 12, text = "no text in this table"},',
        '    ["YolWing4"] = {x = 94, y = 95, z = 96, texture = "' + "long/" * 100 + '\\1\\2x.dds"},',
        '    [5] = {x = 1, y = 2, z = 3, texture = "CrutchAlerts/assets/shape/diamond_red_2.dds"},'])
    group = """    ["Falgravn2ndFloor"] = {size = GetSomeSize, icons = {
        {x = 31, y = 32, z = 33, text = "%s"},
        {x = 34, y = 35, texture = "CrutchAlerts/assets/shape/diamond_blue_1.dds"},
        "words",
        {x = 37, y = 38, z = 39, texture = "CrutchAlerts/assets/shape/diamond_blue_1.dds"},
    }},
    ["AGExecute"] = "words",
    ["OCAlt"] = {size = GetSomeSize, icons = 4},""" % ("W" * 100 + "\\n\\t")
    places = install(tmp_path, icons__WorldIcons=world_icons(data, group))
    wing = [m for m in crutch.read(places, 1121, SOMEONE).markers if m.group == "YolWing"]
    assert [(m.x, m.z) for m in wing] == [(94, 96)]                    # the later YolWing lines replace the first
    assert len(wing[0].picture) == crutch.MAX_PATH and wing[0].picture.isprintable()
    floor = [m for m in crutch.read(places, 1196, SOMEONE).markers]
    assert [(m.x, m.z, m.text) for m in floor] == [(31, 33, "W" * crutch.MAX_TEXT), (37, 39, "1")]
    assert groups(crutch.read(places, 975, SOMEONE)) == {"TripletsCircle"}


def test_a_file_over_the_limit_is_not_read(tmp_path, monkeypatch):
    whole = world_icons()
    padding = "-- " + "x" * 97 + "\n"
    places = install(tmp_path, icons__WorldIcons=None)
    path = places.addons / "CrutchAlerts" / "icons" / "WorldIcons.lua"
    path.parent.mkdir(parents=True)
    path.write_bytes((padding * (crutch.MAX_FILE // len(padding) + 1) + whole).encode())
    assert path.stat().st_size > crutch.MAX_FILE

    opened = []
    read_bytes = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda self: opened.append(self) or read_bytes(self))
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)
    assert path not in opened and opened                               # asked for its size, and left shut
    path.write_bytes((padding * 100 + whole).encode())                 # the same tables in a file that is not
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL
    assert path in opened


def test_a_file_that_grew_while_it_was_read_is_not_taken(tmp_path, monkeypatch):
    """The size is asked for before the read, and what the read gave is
    counted again."""
    places = install(tmp_path)
    path = places.addons / "CrutchAlerts" / "icons" / "WorldIcons.lua"
    read_bytes = Path.read_bytes

    def grown(self):
        return (b" " * (crutch.MAX_FILE + 1) if self == path else b"") + read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", grown)
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)
    monkeypatch.setattr(Path, "read_bytes", read_bytes)
    crutch.forget()
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL


def test_the_file_read_is_the_one_the_manifest_loads(tmp_path):
    """An older file left in the folder is not the addon's any more."""
    old = world_icons().replace("x = 1000,", "x = 4444,")
    assert old != world_icons()
    moved = MANIFEST.replace("icons/WorldIcons.lua", "icons\\world\\WorldIcons.lua")
    places = install(tmp_path, CrutchAlerts=moved, icons__WorldIcons=old)
    write(places.addons / "CrutchAlerts" / "icons" / "world" / "WorldIcons.lua", world_icons())
    assert SINGLES[0] == "LokkBeam1"                        # the icon at x = 1000: one of hard mode
    assert 4444 not in {m.x for m in everywhere(places, hard_mode=True)}
    assert 1000 in {m.x for m in everywhere(places, hard_mode=True)}

    crutch.forget()
    unlisted = install(tmp_path / "unlisted", CrutchAlerts=MANIFEST.replace("icons/WorldIcons.lua\n", ""))
    assert crutch.read(unlisted, 1121, SOMEONE) == ((), UNREADABLE)
    noted = install(tmp_path / "noted", CrutchAlerts=MANIFEST.replace("icons/WorldIcons.lua", "; icons/WorldIcons.lua"))
    assert crutch.read(noted, 1121, SOMEONE) == ((), UNREADABLE)


@pytest.mark.parametrize("line", [
    "../Other/icons/WorldIcons.lua",
    "/AddOns/Other/icons/WorldIcons.lua",
    "C:/Other/WorldIcons.lua",
    "icons/../../Other/icons/WorldIcons.lua",
    "icons /WorldIcons.lua",
    "NUL/WorldIcons.lua",
])
def test_a_manifest_cannot_name_a_file_outside_the_addon(tmp_path, line):
    places = install(tmp_path, CrutchAlerts=MANIFEST.replace("icons/WorldIcons.lua", line))
    write(tmp_path / "AddOns" / "Other" / "icons" / "WorldIcons.lua", world_icons())
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)


def test_nothing_raises_whatever_is_in_the_files(tmp_path):
    dice = random.Random(404)
    rubbish = [b"", b"\x00" * 3000, bytes(dice.randrange(256) for _ in range(6000)),
               ("{" * 30_000).encode(), ('"' * 9999).encode(), b"--[[" * 5000, ("9" * 6000 + " = {").encode(),
               b'local data = {["LokkBeam1"] = {x = 1, y = 2, z = 3, texture = "\\0\\1\\255"}}',
               b"\xef\xbb\xbflocal data = {}", world_icons().encode("utf-16")]
    places = install(tmp_path, saved=saved_file({"@someone": {}}))
    for name in (*FILES, None):
        path = places.addons / "CrutchAlerts" / name if name else places.saved / "CrutchAlerts.lua"
        whole = path.read_bytes()
        for content in (*rubbish, whole):       # and the file put right again, for the next one's turn
            crutch.forget()
            write(path, content)
            for zone in (1121, 975, 1344, 1548):
                found = crutch.read(places, zone, SOMEONE, veteran=True)
                assert found.why in ("", NO_FILE, UNREADABLE, NOTHING_HERE, SWITCHED_OFF)
                assert bool(found.markers) != bool(found.why)
            assert isinstance(crutch.unknown_sets(places), tuple)
            assert isinstance(crutch.missing_sets(places), tuple)
            assert isinstance(crutch.missing_healths(places), tuple)
            assert isinstance(crutch.changed_defaults(places), dict)


def test_what_no_one_foresaw_is_unreadable_and_no_error(tmp_path, monkeypatch):
    assert crutch.read(Places(5, None), 1121, SOMEONE) == ((), UNREADABLE)       # no folder's name at all
    places = install(tmp_path)
    assert groups(crutch.read(places, 1121, None)) == YOL    # nobody logged it
    assert groups(crutch.read(places, 1121, Logger(handle=None))) == YOL
    monkeypatch.setitem(crutch.DEFAULTS, "sunspire.yolIconsSize", "wide")
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)


def test_a_folder_where_a_file_should_be_is_unreadable(tmp_path):
    places = install(tmp_path, icons__WorldIcons=None)
    (places.addons / "CrutchAlerts" / "icons" / "WorldIcons.lua").mkdir(parents=True)
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)
    other = install(tmp_path / "other")
    (other.saved / "CrutchAlerts.lua").mkdir()
    assert crutch.read(other, 1121, SOMEONE) == ((), UNREADABLE)


# ------------------------------------------------- read again when changed --

def counted(monkeypatch, name: str) -> list:
    calls: list = []
    parse = getattr(crutch, name)

    def counting(text):
        calls.append(len(text))
        return parse(text)

    monkeypatch.setattr(crutch, name, counting)
    return calls


def later(path: Path, seconds: int = 5) -> None:
    """Move a file's time on: a second write within the clock's step would
    not show otherwise."""
    at = path.stat()
    os.utime(path, ns=(at.st_atime_ns, at.st_mtime_ns + seconds * 1_000_000_000))


def test_the_addons_files_are_read_again_only_when_they_change(tmp_path, monkeypatch):
    tables, colours = counted(monkeypatch, "_world_icons"), counted(monkeypatch, "_colours")
    places = install(tmp_path)
    path = places.addons / "CrutchAlerts" / "icons" / "WorldIcons.lua"
    for zone in (1121, 975, 1478, 1121):
        crutch.read(places, zone, SOMEONE)
    crutch.unknown_sets(places)
    assert (len(tables), len(colours)) == (1, 1)

    later(path)                                             # the same length, another time
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL
    assert (len(tables), len(colours)) == (2, 1)

    at = path.stat()
    write(path, world_icons(MORE_DATA))                     # another length, the time put back
    os.utime(path, ns=(at.st_atime_ns, at.st_mtime_ns))
    assert crutch.unknown_sets(places) == ("NewThing1",)
    assert (len(tables), len(colours)) == (3, 1)

    write(path, "local data = {")                           # what does not read is held too
    later(path, 10)
    for _ in range(3):
        assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)
    assert len(tables) == 4

    write(path, world_icons())                              # and mended, it is read again
    later(path, 20)
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL
    assert len(tables) == 5


def test_the_saved_settings_are_read_again_only_when_they_change(tmp_path, monkeypatch):
    saved = counted(monkeypatch, "_saved_text")
    places = install(tmp_path, saved=saved_file({"@someone": {"sunspire": {"yolLeftIcons": True}}}))
    path = places.saved / "CrutchAlerts.lua"
    for _ in range(3):
        assert groups(crutch.read(places, 1121, SOMEONE)) == {"YolLeftWing", "YolLeftHead"}
    crutch.read(places, 975, STRANGER)
    assert len(saved) == 1
    write(path, saved_file({"@someone": {"sunspire": {"yolLeftIcons": False}}}))    # the game wrote it at a logout
    later(path)
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL
    assert len(saved) == 2
    path.unlink()
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL
    assert len(saved) == 2


def test_a_file_that_could_not_be_opened_is_asked_for_again(tmp_path, monkeypatch):
    places = install(tmp_path)
    path = places.addons / "CrutchAlerts" / "icons" / "WorldIcons.lua"
    read_bytes = Path.read_bytes
    held = [True]

    def busy(self):
        if held[0] and self == path:
            raise PermissionError("another program has it")
        return read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", busy)
    assert crutch.read(places, 1121, SOMEONE) == ((), UNREADABLE)
    held[0] = False                                         # the file itself has not changed
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL


def test_an_addon_installed_later_is_found(tmp_path):
    places = Places(tmp_path / "AddOns", tmp_path / "SavedVariables")
    assert crutch.read(places, 1121, SOMEONE) == ((), NO_FILE)
    install(tmp_path)
    assert groups(crutch.read(places, 1121, SOMEONE)) == YOL


def test_no_more_than_a_few_files_are_held(tmp_path, monkeypatch):
    assert crutch._KEPT == 64
    monkeypatch.setattr(crutch, "_KEPT", 8)
    most = 0
    for run in range(8):
        crutch.read(install(tmp_path / str(run)), 1121, SOMEONE)
        most = max(most, len(crutch._held))
    assert 1 < most <= 8
