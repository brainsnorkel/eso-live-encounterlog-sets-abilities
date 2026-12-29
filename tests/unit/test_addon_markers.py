"""The markers Elms Markers, M0R Markers and Breadcrumbs save, as the Fight
replay reads them (addon_markers): the game's folders, the logging
character's rule, the three formats and their share strings, the files kept
between readings, and files that are not what they should be.

Every file here is made up in the shape of the real ones, with handles,
names, ids and numbers of its own, in a folder of the test's."""

import builtins
import os
import random
import sys
import time
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

import addon_markers as am
import lua_tables
import player_icon_book
from addon_markers import (
    BREADCRUMBS,
    ELMS,
    M0R,
    NO_FILE,
    NO_FOLDER,
    NOTHING_HERE,
    SAME_NAME,
    UNREADABLE,
    Found,
    Logger,
    Marker,
    Places,
)

REPO = Path(__file__).resolve().parent.parent.parent
# Who logged: the log's id of a character has 19 or 20 digits. The keys the
# game saves characters under have 16, and are never that id
ME = Logger("5000000000000000009", "A Character", "@someone")
ANOTHER = Logger("5000000000000000018", "Another Character", "@someone")
MINE, OTHER, THIRD = "8796093000000001", "8796093000000002", "8796093000000003"
SAVED_FILES = {ELMS: "ElmsMarkers", M0R: "M0RMarkers", BREADCRUMBS: "Breadcrumbs"}


@pytest.fixture(autouse=True)
def nothing_kept():
    am.forget()
    yield
    am.forget()


@pytest.fixture
def game(tmp_path) -> Places:
    """The game's folders as it lays them out, empty: live/AddOns,
    live/SavedVariables and live/Logs."""
    live = tmp_path / "Elder Scrolls Online" / "live"
    for name in ("AddOns", "SavedVariables", "Logs"):
        (live / name).mkdir(parents=True)
    return Places(live / "AddOns", live / "SavedVariables")


def lua(value, depth: int = 0) -> str:
    """A value as the game writes it: a table's brace on the line after
    its key, four spaces a level, a comma after each value."""
    pad = "    " * depth
    if isinstance(value, dict):
        rows = [pad + "{"]
        for key, item in value.items():
            name = f'["{key}"]' if isinstance(key, str) else f"[{key}]"
            if isinstance(item, dict):
                rows += [f"{pad}    {name} = ", lua(item, depth + 1) + ","]
            else:
                rows.append(f"{pad}    {name} = {lua(item)},")
        return "\r\n".join([*rows, pad + "}"])
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return repr(value)


def save(game: Places, name: str, **tables) -> Path:
    """Write SavedVariables/<name>.lua with these tables."""
    text = "".join(f"{table} =\r\n{lua(value)}\r\n" for table, value in tables.items())
    path = game.saved / f"{name}.lua"
    path.write_bytes(text.encode("utf-8"))
    return path


def icon(source: str, zone: int, x, y, z, **more) -> Marker:
    return Marker(source, zone, am.ICON, float(x), float(y), float(z), **more)


# ------------------------------------------------------- the two folders --

def test_the_folders_beside_the_live_log(game):
    log = game.addons.parent / "Logs" / "Encounter.log"
    assert am.places(log=log) == game
    assert am.places(log=str(log)) == game


def test_the_folders_under_documents(game):
    documents = game.addons.parent.parent.parent
    assert am.places(documents=documents) == game


def test_with_no_folder_there_are_no_places(tmp_path):
    assert am.places() == Places(None, None)
    assert am.places(log=tmp_path / "Logs" / "Encounter.log", documents=tmp_path) == Places(None, None)
    assert am.places(chosen=tmp_path / "missing") == Places(None, None)


def test_saved_variables_is_the_folder_beside_addons_when_it_is_there(game):
    game.saved.rmdir()
    assert am.places(chosen=game.addons) == Places(game.addons, None)


def install(addons: Path, name: str, lua_lines=(), files=None, manifest: str = ".txt") -> Path:
    """An installed addon: its folder, a manifest named after it, and one
    Lua file with *lua_lines* (or *files*, name -> lines)."""
    folder = addons / name
    folder.mkdir(parents=True, exist_ok=True)
    files = files if files is not None else {name + "Data.lua": lua_lines}
    for file, lines in files.items():
        (folder / file).parent.mkdir(parents=True, exist_ok=True)
        (folder / file).write_text("\n".join(lines) + "\n", encoding="utf-8")
    (folder / (name + manifest)).write_text(
        f"; a comment\n## Title: {name}\n## Version: 1.0.0\n\n" + "\n".join(files) + "\nbindings.xml\n",
        encoding="utf-8")
    return folder


@pytest.mark.parametrize("picked", ["AddOns", "live", "ElmsMarkers", "LibCustomIcons"])
def test_the_folder_chosen_in_settings_and_then_no_other(game, tmp_path, picked):
    """A choice may be the AddOns folder, the folder above it or an
    addon's own folder, as it may for the players' icons."""
    install(game.addons, "ElmsMarkers")
    install(game.addons, "LibCustomIcons", manifest=".addon")
    chosen = {"AddOns": game.addons, "live": game.addons.parent}.get(picked, game.addons / picked)
    elsewhere = tmp_path / "other" / "live"
    (elsewhere / "AddOns").mkdir(parents=True)
    assert am.places(chosen=chosen, log=elsewhere / "Logs" / "Encounter.log", documents=tmp_path) == game


def test_a_choice_that_holds_no_addon_is_still_the_choice(game, tmp_path):
    empty = tmp_path / "empty" / "AddOns"
    empty.mkdir(parents=True)
    install(game.addons, "ElmsMarkers")
    log = game.addons.parent / "Logs" / "Encounter.log"
    assert am.places(chosen=empty, log=log) == Places(empty, None)
    assert am.places(chosen=tmp_path / "gone", log=log) == Places(None, None)


def test_of_the_log_and_documents_the_first_that_holds_markers_is_taken(game, tmp_path):
    """The folder beside the log first; the one under Documents when the
    first holds none of the four addons and nothing they saved."""
    documents = tmp_path / "Documents"
    under = documents / "Elder Scrolls Online" / "live"
    (under / "AddOns").mkdir(parents=True)
    log = game.addons.parent / "Logs" / "Encounter.log"
    assert am.places(log=log, documents=documents) == game  # neither holds any: the first there is
    install(under / "AddOns", "Breadcrumbs")
    assert am.places(log=log, documents=documents) == Places(under / "AddOns", None)
    (game.saved / "ElmsMarkers.lua").write_text("ElmsMarkersSavedVariables = { }")
    assert am.places(log=log, documents=documents) == game  # what an addon saved counts
    (game.saved / "ElmsMarkers.lua").unlink()
    install(game.addons, "CrutchAlerts", manifest=".addon")
    assert am.places(log=log, documents=documents) == game


def test_which_of_the_four_addons_a_folder_holds_markers_of(game):
    assert am.held_in(game.addons) == ()
    install(game.addons, "CrutchAlerts", manifest=".addon")
    (game.saved / "ElmsMarkers.lua").write_text("ElmsMarkersSavedVariables = { }")
    assert am.held_in(game.addons) == (ELMS, am.CRUTCH)     # installed, or with something saved: in SOURCES' order
    install(game.addons, "ElmsMarkers")
    install(game.addons, "AnotherAddon")
    assert am.held_in(game.addons) == (ELMS, am.CRUTCH)
    assert am.held_in(game.addons / "gone") == ()


def test_no_test_finds_folders_outside_its_own():
    """The guard of tests/conftest.py (_no_real_addons): a folder that is
    not under the tests' temporary folders is not found, so a test that
    forgets to name a folder of its own reads nothing of the game's. The
    drive's root is such a folder wherever the checkout is, which can be
    under the temporary one itself."""
    root = Path(REPO.anchor)
    assert am.addons_folder.__wrapped__(chosen=root) == root
    assert am.addons_folder(chosen=root) is None
    assert am.places(chosen=root) == Places(None, None)
    assert am.places(documents=root) == Places(None, None)


# ----------------------------------------------------------- Elms Markers --

def marker(x, y, z, number) -> dict:
    """One marker as the game writes it: its four items in hash order."""
    return {4: number, 1: x, 2: y, 3: z}


def character(positions=None, name: str = "A Character", **settings) -> dict:
    return {"configStringExport": "", "version": 7, "locked": True, "selectedIconSize": 64,
            "$LastCharacterName": name, **settings, "positions": positions or {}, "enabled": True}


def elms(game: Places, accounts: dict) -> Path:
    return save(game, "ElmsMarkers", ElmsMarkersSavedVariables={"Default": accounts})


def elms_zone(game: Places, zone: dict, **settings) -> Path:
    return elms(game, {ME.handle: {MINE: character({1196: zone}, **settings)}})


def test_elms_markers_are_read_by_key_in_the_order_of_their_numbers(game):
    """The game writes a zone's markers out of order, with holes where one
    was removed, and a marker's icon before its place."""
    elms_zone(game, {16: marker(51250, 20010, 61500, 13), 1: marker(50000, 20000, 60000, 1),
                     46: marker(49000, 19990, 58000, 21)})
    assert am.read(ELMS, game, 1196, ME) == Found((
        icon(ELMS, 1196, 50000, 20000, 60000, size_cm=110.0, shape=am.NONE, text="1"),
        icon(ELMS, 1196, 51250, 20010, 61500, size_cm=110.0, shape=am.ARROW),
        icon(ELMS, 1196, 49000, 19990, 58000, size_cm=110.0, shape=am.SQUARE, rgba=(155, 0, 0, 255), text="MT"),
    ))


def test_an_exact_repeat_of_an_elms_marker_is_dropped(game):
    """The addon's import appends without looking, so a string pasted
    twice doubles a set. The same place with another icon is another
    marker."""
    elms_zone(game, {1: marker(500, 600, 700, 2), 2: marker(500, 600, 700, 2), 3: marker(500, 600, 700, 3),
                     4: marker(501, 600, 700, 2), 5: marker(500, 600, 700, 2)})
    found = am.read(ELMS, game, 1196, ME)
    assert [(m.x, m.text) for m in found.markers] == [(500.0, "2"), (500.0, "3"), (501.0, "2")]


@pytest.mark.parametrize("row", [
    marker(500, 600, 700, 0), marker(500, 600, 700, 72), marker(1200000, 120000000, 1200000, 500),
    marker(500, 600, 700, 4267), marker(500, 600, 700, -1), marker(500, 600, 700, 1.5),
    marker(500, 600, 700, "1"), marker(500, "600", 700, 1), marker(500, 600, True, 1),
    marker(500, 600, {1: 1}, 1), marker(10_000_001, 600, 700, 1), marker(500, -10_000_001, 700, 1),
    {1: 500, 2: 600, 3: 700}, {4: 1, 1: 500, 2: 600}, {}, "a marker", 5, True,
])
def test_a_row_that_is_no_marker_is_dropped(game, row):
    """An icon number the addon has no picture for (1 to 71 in 3.1.0) is a
    row the game never shows; so is anything that is not four numbers."""
    elms_zone(game, {1: row, 2: marker(1, 2, 3, 71)})
    assert am.read(ELMS, game, 1196, ME) == Found((
        icon(ELMS, 1196, 1, 2, 3, size_cm=110.0, shape=am.CIRCLE, rgba=(128, 136, 144, 255)),))


def test_a_zone_of_rows_that_are_no_markers_has_nothing(game):
    elms_zone(game, {1: marker(1, 2, 3, 487), 2: marker(1, 2, 3, 4267)})
    assert am.read(ELMS, game, 1196, ME) == Found(why=NOTHING_HERE)


def test_only_so_many_rows_of_a_zone_are_kept_from_a_saved_file(game):
    """The rows past the most are not kept, repeats or not: a zone of one
    marker saved 5,000 times and then 50 others is that one marker."""
    zone = {n: marker(500, 600, 700, 2) for n in range(1, am.MAX_MARKERS + 1)}
    zone.update({am.MAX_MARKERS + n: marker(500 + n, 600, 700, 2) for n in range(1, 51)})
    elms_zone(game, zone)
    assert [m.x for m in am.read(ELMS, game, 1196, ME).markers] == [500.0]
    del zone[1]                                             # one row fewer: the first of the others is in
    am.forget()
    elms_zone(game, zone)
    assert [m.x for m in am.read(ELMS, game, 1196, ME).markers] == [500.0, 501.0]


@pytest.mark.parametrize(("setting", "size_cm"), [(64, 110.0), (96, 165.0), (32, 55.0), (500, 330.0), (1, 20.625),
                                                 ("big", 110.0), (None, 110.0)])
def test_every_elms_marker_has_the_characters_one_size(game, setting, size_cm):
    """A marker has no size of its own: the character's "Icon size", 12 to
    192 with 64 the untouched one, scales them all."""
    settings = {} if setting is None else {"selectedIconSize": setting}
    row = character({1196: {1: marker(1, 2, 3, 1), 2: marker(4, 5, 6, 2)}}, **settings)
    if setting is None:
        del row["selectedIconSize"]
    elms(game, {ME.handle: {MINE: row}})
    assert [m.size_cm for m in am.read(ELMS, game, 1196, ME).markers] == [size_cm, size_cm]


@pytest.mark.parametrize(("number", "shape", "rgba", "text"), [
    (1, am.NONE, am.WHITE, "1"), (12, am.NONE, am.WHITE, "12"), (13, am.ARROW, am.WHITE, ""),
    (14, am.CHEVRON, (0, 182, 118, 255), ""), (15, am.SQUARE, (0, 3, 220, 255), ""),
    (16, am.SQUARE, (0, 149, 7, 255), ""), (17, am.SQUARE, (220, 97, 0, 255), ""),
    (18, am.SQUARE, (220, 97, 0, 255), "OT"), (19, am.SQUARE, (220, 0, 191, 255), ""),
    (20, am.SQUARE, (155, 0, 0, 255), ""), (21, am.SQUARE, (155, 0, 0, 255), "MT"),
    (22, am.SQUARE, (217, 177, 0, 255), ""), (23, am.DIAMOND, (0, 3, 220, 255), ""),
    (24, am.DIAMOND, (0, 3, 220, 255), "1"), (27, am.DIAMOND, (0, 3, 220, 255), "4"),
    (28, am.DIAMOND, (0, 149, 7, 255), ""), (37, am.DIAMOND, (220, 97, 0, 255), "4"),
    (38, am.DIAMOND, (220, 0, 191, 255), ""), (39, am.DIAMOND, (155, 0, 0, 255), ""),
    (43, am.DIAMOND, (155, 0, 0, 255), "4"), (44, am.DIAMOND, (217, 177, 0, 255), ""),
    (45, am.NONE, am.WHITE, "a"), (70, am.NONE, am.WHITE, "z"), (71, am.CIRCLE, (128, 136, 144, 255), ""),
])
def test_what_is_drawn_for_an_elms_icon_without_its_picture(game, number, shape, rgba, text):
    elms_zone(game, {1: marker(1, 2, 3, number)})
    assert am.read(ELMS, game, 1196, ME).markers == (
        icon(ELMS, 1196, 1, 2, 3, size_cm=110.0, shape=shape, rgba=rgba, text=text),)


def test_every_elms_icon_number_has_something_to_draw():
    assert sorted(am._ELMS_LOOKS) == list(range(1, am.ELMS_ICONS + 1))
    for shape, rgba, text in am._ELMS_LOOKS.values():
        assert shape in am.SHAPES and len(rgba) == 4 and all(0 <= part <= 255 for part in rgba)
        assert shape != am.NONE or text  # a text alone has a text


# -------------------------------------------- the logging character's rule --

def two_characters(game: Places) -> None:
    elms(game, {"@someone": {
        MINE: character({1196: {1: marker(1, 2, 3, 1)}}),
        OTHER: character({1196: {1: marker(10, 20, 30, 2), 2: marker(11, 21, 31, 3)},
                          1263: {1: marker(7, 8, 9, 4)}}, name="Another Character^Fx"),
    }})


def places_of(found: Found) -> list:
    return [(m.x, m.y, m.z) for m in found.markers]


def test_only_the_logging_characters_markers_come_back(game):
    """Two characters hold different sets for one zone: the replay shows
    the logger's, never a merge and never the other's in its place."""
    two_characters(game)
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3)]
    assert places_of(am.read(ELMS, game, 1196, ANOTHER)) == [(10, 20, 30), (11, 21, 31)]
    assert am.read(ELMS, game, 1263, ME) == Found(why=NOTHING_HERE)
    assert places_of(am.read(ELMS, game, 1263, ANOTHER)) == [(7, 8, 9)]


def test_the_character_is_found_by_its_name_and_never_by_an_id(game):
    """The name the game wrote beside the data, without the '^Fx' some
    languages put after it. The log's id of a character is not the key its
    table is under, so no id finds a table: not even one that is a key."""
    two_characters(game)
    theirs = [(10, 20, 30), (11, 21, 31)]
    assert places_of(am.read(ELMS, game, 1196, Logger("", "Another Character"))) == theirs
    assert places_of(am.read(ELMS, game, 1196, Logger("5000000000000000027", "Another Character"))) == theirs
    assert places_of(am.read(ELMS, game, 1196, Logger("", "Another Character^Mx"))) == theirs
    assert am.read(ELMS, game, 1196, Logger(OTHER)) == Found(why=NOTHING_HERE)
    assert am.read(ELMS, game, 1196, Logger(OTHER, "", "@someone")) == Found(why=NOTHING_HERE)
    assert places_of(am.read(ELMS, game, 1196, Logger(OTHER, "A Character", "@someone"))) == [(1, 2, 3)]


@pytest.mark.parametrize("logger", [Logger(), Logger("5000000000000000027"), Logger("", "Nobody At All"),
                                    Logger("5000000000000000027", "Nobody At All", "@someone"),
                                    Logger("", "another character"), Logger("", "", "@someone"),
                                    Logger(MINE, "", "@someone"), Logger("", "@someone", "@someone")])
def test_an_unknown_character_has_nothing_here(game, logger):
    two_characters(game)
    assert am.read(ELMS, game, 1196, logger) == Found(why=NOTHING_HERE)


@pytest.mark.parametrize("source", [ELMS, BREADCRUMBS])
def test_a_namesake_under_another_account_is_another_character(game, source):
    """A friend's log by a character with the name of one of the reader's:
    the reader's markers are not the logger's. The name alone decides only
    where the log gives no account."""
    others = {"@first": {OTHER: "Someone Else"}, "@second": {MINE: "A Character"}}
    if source == ELMS:
        elms(game, {account: {key: character({1196: {1: marker(1, 2, 3, 1)}}, name=name)
                              for key, name in people.items()} for account, people in others.items()})
    else:
        breadcrumbs(game, {account: {key: crumbs({1196: {1: line(1, 2, 3, 4, 5, 6)}}, name=name)
                                     for key, name in people.items()} for account, people in others.items()})
    assert am.read(source, game, 1196, ME) == Found(why=NOTHING_HERE)           # @someone is not in the file
    assert am.read(source, game, 1196, ME._replace(handle="@first")) == Found(why=NOTHING_HERE)
    assert places_of(am.read(source, game, 1196, ME._replace(handle="@second"))) == [(1, 2, 3)]
    assert places_of(am.read(source, game, 1196, ME._replace(handle=""))) == [(1, 2, 3)]


@pytest.mark.parametrize("source", [ELMS, BREADCRUMBS])
def test_markers_are_shown_for_a_character_whose_addon_is_switched_off(game, source):
    """The file has the switch as it was at the last logout, not as it was
    in the fight, and the reader ticked the addon (read)."""
    if source == ELMS:
        row = character({1196: {1: marker(1, 2, 3, 1)}})
        elms(game, {ME.handle: {MINE: {**row, "enabled": False}}})
    else:
        row = crumbs({1196: {1: line(1, 2, 3, 4, 5, 6)}})
        breadcrumbs(game, {ME.handle: {MINE: {**row, "enabled": False}}})
    assert places_of(am.read(source, game, 1196, ME)) == [(1, 2, 3)]


def test_of_two_tables_that_fit_the_loggers_own_account_is_taken(game):
    elms(game, {"@first": {OTHER: character({1196: {1: marker(9, 9, 9, 1)}}, name="Same Name")},
                "@second": {THIRD: character({1196: {1: marker(1, 2, 3, 1)}}, name="Same Name")}})
    assert places_of(am.read(ELMS, game, 1196, Logger("", "Same Name", "@second"))) == [(1, 2, 3)]
    assert places_of(am.read(ELMS, game, 1196, Logger("", "Same Name", "@first"))) == [(9, 9, 9)]
    # with no account in the log, which of the two logged cannot be told; with another, neither did
    assert am.read(ELMS, game, 1196, Logger("", "Same Name")) == Found(why=SAME_NAME)
    assert am.read(ELMS, game, 1196, Logger("", "Same Name", "@third")) == Found(why=NOTHING_HERE)


def test_two_characters_of_one_name_and_account_show_only_what_both_hold(game):
    """One name twice under one account, as a character deleted and made
    again leaves it. The log's id says nothing of which of them logged, so
    a zone where the two differ shows neither's markers, and says why; it
    never shows the first of the two for want of a sign."""
    both = {1: marker(1, 2, 3, 1), 2: marker(4, 5, 6, 2)}
    elms(game, {"@someone": {
        MINE: character({1196: both, 1263: {1: marker(7, 8, 9, 4)}, 1344: {1: marker(1, 1, 1, 1)}}),
        OTHER: character({1196: dict(reversed(both.items())), 1263: {1: marker(7, 8, 10, 4)}}),
        THIRD: character({1196: {1: marker(9, 9, 9, 1)}}, name="Another Character"),
    }, "@elsewhere": {"8796093000000004": character({1196: {1: marker(8, 8, 8, 1)}})}})
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3), (4, 5, 6)]      # the same in both
    assert am.read(ELMS, game, 1263, ME) == Found(why=SAME_NAME)                   # another marker
    assert am.read(ELMS, game, 1344, ME) == Found(why=SAME_NAME)                   # one has some, one none
    assert am.read(ELMS, game, 1000, ME) == Found(why=NOTHING_HERE)                # neither has any
    assert places_of(am.read(ELMS, game, 1196, ANOTHER)) == [(9, 9, 9)]            # a name that is one character


def test_two_characters_of_one_name_drawn_by_other_settings_differ(game):
    """The same markers at another size are not what was on the screen."""
    zone = {1196: {1: marker(1, 2, 3, 1)}}
    elms(game, {"@someone": {MINE: character(zone), OTHER: character(zone, selectedIconSize=96)}})
    assert am.read(ELMS, game, 1196, ME) == Found(why=SAME_NAME)
    assert am.read(ELMS, game, 1263, ME) == Found(why=NOTHING_HERE)     # where neither has markers, no doubt


def test_the_characters_table_is_looked_for_not_taken_from_a_fixed_path(game):
    """One level more above the characters, or none at all, as another call
    of the addon to the game would write it."""
    mine = {MINE: character({1196: {1: marker(1, 2, 3, 1)}})}
    save(game, "ElmsMarkers", ElmsMarkersSavedVariables={"Default": {"@someone": {"NA Megaserver": mine}}})
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3)]
    assert am.read(ELMS, game, 1196, ME._replace(handle="@other")) == Found(why=NOTHING_HERE)
    am.forget()
    save(game, "ElmsMarkers", ElmsMarkersSavedVariables=mine)       # no account is named: the name decides
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3)]


# ----------------------------------------------------------- Breadcrumbs --

def line(x1, y1, z1, x2, y2, z2, colour=(1, 1, 1), **more) -> dict:
    row = {"y2": y2, "x1": x1, "colour": dict(enumerate(colour, 1)), "z2": z2, "z1": z1, "x2": x2, "y1": y1}
    return {**row, **more}


def crumbs(lines=None, name: str = "A Character", **settings) -> dict:
    return {"colour": {1: 1, 2: 1, 3: 1}, "version": 1, "width": 6, "alpha": 1, "enabled": True,
            "$LastCharacterName": name, **settings, "savedLines": lines or {}}


def breadcrumbs(game: Places, accounts: dict) -> Path:
    return save(game, "Breadcrumbs", BreadcrumbsSavedVariables={"Default": accounts})


def segment(zone: int, ends, rgba=(255, 255, 255, 255), size_cm: float = 30.0) -> Marker:
    first, second = (tuple(map(float, end)) for end in (ends[:3], ends[3:]))
    return Marker(BREADCRUMBS, zone, am.LINE, *first, end=second, size_cm=size_cm, flat=True, rgba=rgba)


def test_breadcrumbs_lines_with_their_colours(game):
    """A line is its two ends and a colour of three shares from 0 to 1;
    its style (texture) and the keys a recorded path leaves are passed
    over, and a line with no colour has the character's own."""
    hundreds = {zone: {} for zone in range(2, 400)}
    no_colour = line(7, 8, 9, 10, 11, 12)
    del no_colour["colour"]
    breadcrumbs(game, {ME.handle: {MINE: crumbs({**hundreds, 1344: {
        2: line(61234, 30150, 80432, 66810, 30175, 84977, (1, 0.5, 0), texture=2),
        1: line(100.5, 200.25, 300, 400, 500, 600.75, (0.5, 0, 1), use=True),
        5: no_colour,
        7: line(1, 2, 3, 4, 5, 6, (0, 1, 0.9999)),
    }})}})
    assert am.read(BREADCRUMBS, game, 1344, ME) == Found((
        segment(1344, (100.5, 200.25, 300, 400, 500, 600.75), (127, 0, 255, 255)),
        segment(1344, (61234, 30150, 80432, 66810, 30175, 84977), (255, 127, 0, 255)),
        segment(1344, (7, 8, 9, 10, 11, 12)),
        segment(1344, (1, 2, 3, 4, 5, 6), (0, 255, 254, 255)),
    ))
    assert am.read(BREADCRUMBS, game, 200, ME) == Found(why=NOTHING_HERE)  # one of the empty zone tables
    for own, drawn in (({1: 0, 2: 0.5, 3: 1}, (0, 127, 255, 255)), ({1: 0, 2: 0, 3: 0}, (0, 0, 0, 255)),
                       ({1: 1, 2: 1}, (255, 255, 255, 255)), ("red", (255, 255, 255, 255))):  # white: no colour
        breadcrumbs(game, {ME.handle: {MINE: crumbs({1344: {
            1: no_colour, 2: line(1, 2, 3, 4, 5, 6, (0, 1, 0))}}, colour=own)}})
        am.forget()
        assert [m.rgba for m in am.read(BREADCRUMBS, game, 1344, ME).markers] == [drawn, (0, 255, 0, 255)]


@pytest.mark.parametrize("row", [
    {"x1": 1, "y1": 2, "z1": 3, "x2": 4, "y2": 5}, line(1, 2, 3, 4, 5, "6"), line(1, 2, 3, 4, 5, 10_000_001),
    line(True, 2, 3, 4, 5, 6), {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6}, {}, "a line", 4,
])
def test_a_row_that_is_no_line_is_dropped(game, row):
    breadcrumbs(game, {ME.handle: {MINE: crumbs({1344: {1: row, 2: line(1, 2, 3, 4, 5, 6)}})}})
    assert am.read(BREADCRUMBS, game, 1344, ME) == Found((segment(1344, (1, 2, 3, 4, 5, 6)),))


@pytest.mark.parametrize(("colour", "rgb"), [((2, -1, 0.5), (255, 0, 127)), (("red", 0, 0), (255, 255, 255)),
                                             ((1, 1), (255, 255, 255)), ((0, 0, 0), (0, 0, 0))])
def test_a_colour_out_of_its_range_is_brought_in_and_one_that_is_none_is_white(game, colour, rgb):
    breadcrumbs(game, {ME.handle: {MINE: crumbs({1344: {1: line(1, 2, 3, 4, 5, 6, colour)}})}})
    assert am.read(BREADCRUMBS, game, 1344, ME).markers[0].rgba == (*rgb, 255)


@pytest.mark.parametrize(("settings", "size_cm", "alpha"), [
    ({}, 30.0, 255), ({"width": 12}, 60.0, 255), ({"width": 3, "alpha": 0.5}, 15.0, 127),
    ({"width": 100, "alpha": 0}, 120.0, 25), ({"width": "wide", "alpha": "solid"}, 30.0, 255),
])
def test_every_line_has_the_characters_width_and_opacity(game, settings, size_cm, alpha):
    """A line has neither of its own: "Line width" over 20 is its width
    in metres, 6 when untouched, and "Line opacity" its see-through."""
    breadcrumbs(game, {ME.handle: {MINE: crumbs({1344: {1: line(1, 2, 3, 4, 5, 6)}}, **settings)}})
    assert am.read(BREADCRUMBS, game, 1344, ME) == Found((
        segment(1344, (1, 2, 3, 4, 5, 6), (255, 255, 255, alpha), size_cm),))


def test_only_the_logging_characters_lines_come_back(game):
    breadcrumbs(game, {"@someone": {
        MINE: crumbs({1344: {1: line(1, 2, 3, 4, 5, 6)}}),
        OTHER: crumbs({1344: {1: line(10, 20, 30, 40, 50, 60), 2: line(40, 50, 60, 70, 80, 90)},
                       1000: {1: line(7, 7, 7, 8, 8, 8)}}, name="Another Character"),
    }})
    assert places_of(am.read(BREADCRUMBS, game, 1344, ME)) == [(1, 2, 3)]
    assert places_of(am.read(BREADCRUMBS, game, 1344, ANOTHER)) == [(10, 20, 30), (40, 50, 60)]
    assert places_of(am.read(BREADCRUMBS, game, 1000, Logger("", "Another Character"))) == [(7, 7, 7)]
    assert am.read(BREADCRUMBS, game, 1000, ME) == Found(why=NOTHING_HERE)
    assert am.read(BREADCRUMBS, game, 1344, Logger("5000000000000000027", "Nobody")) == Found(why=NOTHING_HERE)
    assert am.read(BREADCRUMBS, game, 1344, Logger(OTHER)) == Found(why=NOTHING_HERE)     # a key is no log's id


def test_two_characters_of_one_name_with_other_lines_show_neither(game):
    one = {1: line(1, 2, 3, 4, 5, 6)}
    breadcrumbs(game, {"@someone": {
        MINE: crumbs({1344: one, 1196: one, 1263: one, 1000: {1: line(1, 2, 3, 4, 5, 6, (1, 0, 0))}}),
        OTHER: crumbs({1344: dict(one), 1196: {1: line(1, 2, 3, 4, 5, 7)}, 1000: one}, width=6),
    }})
    assert places_of(am.read(BREADCRUMBS, game, 1344, ME)) == [(1, 2, 3)]          # the same in both
    assert am.read(BREADCRUMBS, game, 1196, ME) == Found(why=SAME_NAME)            # another end
    assert am.read(BREADCRUMBS, game, 1000, ME) == Found(why=SAME_NAME)            # another colour
    assert am.read(BREADCRUMBS, game, 1263, ME) == Found(why=SAME_NAME)            # one has a line, one none
    am.forget()
    breadcrumbs(game, {"@someone": {MINE: crumbs({1344: one}), OTHER: crumbs({1344: one}, alpha=0.5)}})
    assert am.read(BREADCRUMBS, game, 1344, ME) == Found(why=SAME_NAME)            # drawn more see-through


# ------------------------------------------------------------ M0R Markers --

# Five markers from the least place (100000, 60000, 120000), in hex:
# 1 has only a text; 2 is a 2.5 m see-through red circle flat on the ground;
# 3 a half-metre green text alone; 4 a role's picture fixed upright; 5 a
# texture by its path
STRING = ("<1000]1700000000]186a0:ea60:1d4c0]2.5:2;0.5:3]-90:2;0:4]45:2;90:4]"
          "80ff0000:2;00ff00:3]^1:2;^7:3;^13:4;some/Folder/picture.dds:5]"
          "0:32:0:A,64:0:c8:B\ue000 b\ue001\ue002\ue003\ue004,c8:64:12c:,12c:32:190:two\\nlines,190:32:1f4:E>")


def five(addons: bool = False, group: str = "", scale: float = 1.0) -> tuple:
    return (
        icon(M0R, 1000, 100000, 60000, 120000, size_cm=100.0 * scale, shape=am.NONE, text="A", group=group),
        icon(M0R, 1000, 100100, 60000, 120200, size_cm=250.0 * scale, flat=True, shape=am.CIRCLE,
             rgba=(255, 0, 0, 128), text="B: b,];>", group=group, turn=45.0),
        icon(M0R, 1000, 100200, 60075, 120300, size_cm=50.0 * scale, shape=am.NONE, rgba=(0, 255, 0, 255),
             group=group),
        icon(M0R, 1000, 100300, 60000, 120400, size_cm=100.0 * scale, shape=am.CIRCLE, text="two\nlines",
             group=group),
        icon(M0R, 1000, 100400, 60000, 120500, size_cm=100.0 * scale, shape=am.CIRCLE, text="E",
             picture="some/Folder/picture.dds" if addons else "", group=group),
    )


def test_an_m0r_string_is_hex_from_its_least_place_with_lists_by_number():
    """A marker that stands has its y at its middle and is lowered to the
    ground by half its size; one with a pitch of -90 lies flat where it
    is; one turned and not pitched is fixed upright."""
    assert am.decode_m0r(STRING) == five()


def test_an_m0r_texture_by_its_path_is_a_picture_when_there_is_a_folder_to_look_in(game):
    assert am.decode_m0r(STRING, game.addons) == five(addons=True)
    assert am.decode_m0r(STRING, None)[4].picture == ""


@pytest.mark.parametrize(("colour", "rgba"), [
    ("ff8000", (255, 128, 0, 255)), ("25ffffff", (255, 255, 255, 37)), ("00AA0000", (170, 0, 0, 0)),
    ("fff8000", (255, 128, 0, 255)), ("ff80", am.WHITE), ("red", am.WHITE), ("", am.WHITE),
    ("0x25ffffff", am.WHITE), ("1234567890", am.WHITE),
])
def test_an_m0r_colour_of_eight_digits_starts_with_its_alpha(colour, rgba):
    """rrggbb, or aarrggbb for a marker that is see-through, as the game's
    ZO_ColorDef writes one; what is no colour leaves the marker white."""
    assert am.decode_m0r(f"<1000]1]0:0:0]]]]{colour}:1]^1:1]0:0:0:>")[0].rgba == rgba


@pytest.mark.parametrize(("pitch", "yaw", "flat", "lowered"), [
    ("", "", False, 100.0), ("-90:1", "0:1", True, 0.0), ("90:1", "180:1", True, 0.0),
    ("0:1", "45:1", False, 100.0), ("", "45:1", False, 100.0), ("-60:1", "", True, 50.0),
    ("-45:1", "", False, 70.71), ("29:1", "", False, 87.46), ("flat:1", "", False, 100.0),
])
def test_how_an_m0r_marker_stands_or_lies(pitch, yaw, flat, lowered):
    """Lowered by half its size (2 m here) times the cosine of its pitch;
    flat when pitched more than 45 degrees."""
    found = am.decode_m0r(f"<1000]1]0:3e8:0]2:1]{pitch}]{yaw}]]^1:1]0:0:0:>")[0]
    assert found.flat is flat
    assert found.y == pytest.approx(1000.0 - lowered, abs=0.01)
    assert (found.x, found.z, found.size_cm) == (0.0, 0.0, 200.0)


@pytest.mark.parametrize(("pitch", "yaw", "turn"), [
    ("-90:1", "0:1", 0.0), ("-90:1", "", 0.0), ("-90:1", "90:1", 90.0), ("-60:1", "239:1", 239.0),
    ("-90:1", "-30:1", 330.0), ("-90:1", "450:1", 90.0), ("-90:1", "round:1", 0.0), ("-90:1", "12.5:1", 12.5),
    ("90:1", "0:1", 180.0), ("90:1", "", 180.0), ("90:1", "200:1", 20.0),        # its back is seen
    ("270:1", "0:1", 0.0), ("-270:1", "0:1", 180.0), ("450:1", "0:1", 180.0),    # the same three, by another number
    ("", "45:1", 0.0), ("0:1", "45:1", 0.0), ("29:1", "45:1", 0.0),              # one that stands faces the viewer
])
def test_how_far_an_m0r_marker_on_the_ground_is_turned(pitch, yaw, turn):
    """By its yaw, against the clock as seen from above, 0 with its top to
    the north: the addon gives both to SetTransformRotation."""
    assert am.decode_m0r(f"<1000]1]0:0:0]]{pitch}]{yaw}]]^6:1]0:0:0:>")[0].turn == turn


def test_each_m0r_marker_has_its_own_turn():
    found = am.decode_m0r("<1000]1]0:0:0]]-90:1,2,3]0:1;180:3;101:2]]^6:1,2,3]0:0:0:,1:0:0:,2:0:0:>")
    assert [marker.turn for marker in found] == [0.0, 101.0, 180.0]


@pytest.mark.parametrize(("texture", "shape"), [
    ("^1", am.CIRCLE), ("^2", am.HEXAGON), ("^3", am.SQUARE), ("^4", am.DIAMOND), ("^5", am.OCTAGON),
    ("^6", am.CHEVRON), ("^7", am.NONE), ("^8", am.CIRCLE), ("^13", am.CIRCLE), ("^21", am.CIRCLE),
    ("^22", am.NONE), ("^0", am.NONE), ("^x", am.NONE), ("^", am.NONE), ("some/texture.dds", am.CIRCLE),
])
def test_the_shape_of_an_m0r_texture(texture, shape):
    """The first six numbers are shapes the app draws, 7 is blank for a
    text alone, the rest are pictures with a circle to stand for them. A
    number the addon has no texture for shows the text alone, as there."""
    assert am.decode_m0r(f"<1000]1]0:0:0]]]]]{texture}:1]0:0:0:x>")[0].shape == shape
    assert am.decode_m0r("<1000]1]0:0:0]]]]]]0:0:0:x>")[0].shape == am.NONE  # in no list: its text alone


def test_an_m0r_marker_that_is_no_place_keeps_its_number(game):
    """The lists count every item of the string, also one that cannot be
    read, and a number past the last item is passed over."""
    found = am.decode_m0r("<1000]1]0:0:0]3:3,9,0,x,-1]]]ff0000:2;00ff00:3:4]^1:1,2,3]1:1:1:a,zz:1:1:b,2:2:2:c,,>")
    assert [(m.x, m.text, m.rgba, m.size_cm) for m in found] == [
        (1.0, "a", am.WHITE, 100.0), (2.0, "c", (0, 255, 0, 255), 300.0)]


@pytest.mark.parametrize(("size", "size_cm"), [("2.5", 250.0), (".5", 50.0), ("3.", 300.0), ("0", 100.0),
                                               ("-2", 100.0), ("big", 100.0), ("1e3", 100.0), ("nan", 100.0),
                                               ("inf", 100.0), ("99999", 100000.0), ("", 100.0)])
def test_an_m0r_size_is_metres_and_what_is_no_size_is_one(size, size_cm):
    assert am.decode_m0r(f"<1000]1]0:0:0]{size}:1]-90:1]]]^1:1]0:0:0:>")[0].size_cm == size_cm


def test_the_games_marks_are_taken_out_of_an_m0r_text():
    # as the addon writes them: a ':' of the text is U+E000 in the string
    text = "|cFF8000KH|r & |cff0000MT|r\\nStart |t32\ue00032\ue000esoui/art/icons/x.dds|t!"
    assert am.decode_m0r(f"<1000]1]0:0:0]]]]]]0:0:0:{text}>")[0].text == "KH & MT\nStart !"
    assert len(am.decode_m0r("<1000]1]0:0:0]]]]]]0:0:0:" + "x" * 5000 + ">")[0].text) == am.MAX_TEXT


@pytest.mark.parametrize(("scale", "size_cm"), [(1.0, 200.0), (0.5, 100.0), (2.0, 400.0), (50, 400.0),
                                                (0, 20.0), ("big", 200.0), (float("nan"), 200.0)])
def test_the_addons_size_multiplier_scales_a_marker_about_its_middle(scale, size_cm):
    """globalMult, 0.1 to 2 on the addon's slider: the marker's width
    changes, the ground under it does not."""
    found = am.decode_m0r("<1000]1]0:3e8:0]2:1]]]]^1:1]0:0:0:>", scale=scale)[0]
    assert (found.size_cm, found.y) == (size_cm, 900.0)


@pytest.mark.parametrize("text", [
    "", "no string at all", "<1000]1]0:0:0]]]]]]0:0:0:", "1000]1]0:0:0]]]]]]0:0:0:>", "<1000]1]0:0:0]]]]]0:0:0:>",
    "<zone]1]0:0:0]]]]]]0:0:0:>", "<-1000]1]0:0:0]]]]]]0:0:0:>", "<1000]1]0:0]]]]]]0:0:0:>",
    "<1000]1]0:0:zz]]]]]]0:0:0:>", "<1000]1]0:0:0:0]]]]]]0:0:0:>", "<1000]1]-1:0:0]]]]]]0:0:0:>",
    None, 5, b"<1000]1]0:0:0]]]]]]0:0:0:>", ["<"],
    pytest.param("<" + "]" * 50_000, id="50,000 brackets and no end"),
    pytest.param("<" * 50_000, id="50,000 starts"),
    pytest.param("<1000]" * 20_000, id="20,000 starts of a string"),
    pytest.param("<1000]1]0:0:0]]]]]]0:0:0:>" + "x" * am.MAX_STRING, id="longer than any string"),
])
def test_what_is_no_m0r_string_is_no_markers(text):
    started = time.perf_counter()
    assert am.decode_m0r(text) == ()
    assert time.perf_counter() - started < 1.0  # the missing '>' is not searched for in every way


def test_an_m0r_string_of_too_many_markers_is_cut():
    found = am.decode_m0r("<1000]1]0:0:0]]]]]]" + ",".join(f"{n:x}:0:0:" for n in range(am.MAX_MARKERS + 50)) + ">")
    assert len(found) == am.MAX_MARKERS and found[-1].x == am.MAX_MARKERS - 1


def test_an_m0r_marker_past_any_place_is_dropped():
    found = am.decode_m0r("<1000]1]989680:0:0]]-90:1,2]]]]1:0:0:far,0:0:0:edge>")
    assert [m.text for m in found] == ["edge"]


def pieces(text: str, size: int = 60) -> dict:
    """A profile as the addon saves it: its string cut into pieces (1,900
    letters there), written here out of order as the game may."""
    cut = {n + 1: text[at:at + size] for n, at in enumerate(range(0, len(text), size))}
    return dict(reversed(cut.items()))


def m0r(game: Places, profiles: dict, loaded=None, nesting=("Default", "$InstallationWide", "$AccountWide"),
        table: str = "M0RMarkersSavedMarkers", **more) -> Path:
    inner = {"version": 1, "loadedProfile": loaded or {}, "globalMult": 1, **more, "Profiles": profiles}
    for key in reversed(nesting):
        inner = {key: inner}
    return save(game, "M0RMarkers", **{table: inner})


def other_string(zone: int, x: int) -> str:
    return f"<{zone}]1700000000]{x:x}:0:0]]-90:1]]]^3:1]0:0:0:>"


def test_m0r_markers_are_the_profile_loaded_for_the_zone(game):
    """The pieces of the profile loadedProfile names, joined in the order
    of their numbers; the same for every character."""
    m0r(game, {1000: {"Default": pieces(other_string(1000, 1)), "Mine": pieces(STRING),
                      "Preset: one of the addon's": pieces(other_string(1000, 2))},
               1196: {"Default": pieces(other_string(1196, 3)), "Mine": pieces(other_string(1196, 4))}},
        loaded={1000: "Mine", 1263: "Mine"})
    assert am.read(M0R, game, 1000, ME) == Found(five(addons=True, group="Mine"))
    assert am.read(M0R, game, 1000, Logger()) == Found(five(addons=True, group="Mine"))
    # no profile named for the zone: 'Default'
    assert [(m.x, m.group, m.shape, m.flat) for m in am.read(M0R, game, 1196, ME).markers] == [
        (3.0, "Default", am.SQUARE, True)]
    assert am.read(M0R, game, 1263, ME) == Found(why=NOTHING_HERE)  # a profile named, none saved
    assert am.read(M0R, game, 1344, ME) == Found(why=NOTHING_HERE)


def test_an_m0r_zone_with_presets_and_no_default_profile_has_nothing(game):
    m0r(game, {1000: {"Preset: one of the addon's": pieces(STRING)}})
    assert am.read(M0R, game, 1000, ME) == Found(why=NOTHING_HERE)


def test_an_m0r_profile_longer_than_any_string_is_not_kept(game):
    """decode_m0r would refuse such a string in any case, so the markers
    are the same either way: this is about what is held of the file."""
    whole = other_string(1000, 5)
    fits = pieces(whole + " " * (am.MAX_STRING - len(whole)), 1900)
    over = pieces(whole + " " * (am.MAX_STRING - len(whole) + 1), 1900)
    m0r(game, {1000: {"Default": over, "At the most": fits, "Other": pieces(whole)}})
    book, why = am._book(game, M0R)
    assert why == "" and sorted(book.zones[1000]) == ["At the most", "Other"]
    assert len(book.zones[1000]["At the most"]) == am.MAX_STRING
    assert am.read(M0R, game, 1000, ME) == Found(why=NOTHING_HERE)


@pytest.mark.parametrize("label", ["Étage", "Зона", "1\ue0002", "MT", "back\\\\slash É"])
def test_an_m0r_letter_that_a_cut_falls_in_is_whole_again(game, label):
    """The addon cuts its string every 1,900 bytes, whatever stands there.
    Cut here at each byte of the string in turn, in the text the game
    writes; the profile's name has such letters too."""
    string = f"<1000]1]0:0:0]]]]]]0:0:0:{label},1:0:0:next>".encode()
    head = ('M0RMarkersSavedMarkers =\n{\n["Default"] =\n{\n["$InstallationWide"] =\n{\n["$AccountWide"] =\n{\n'
            '["loadedProfile"] =\n{\n[1000] = "Übung",\n},\n["Profiles"] =\n{\n[1000] =\n{\n["Übung"] =\n{\n')
    said = label.replace("\ue000", ":").replace("\\\\", "\\")
    for at in range(1, len(string)):
        if string[at - 1:at] == b"\\":
            continue        # the game writes a backslash as two, and never half of them
        cut = b'[1] = "' + string[:at] + b'",\n[2] = "' + string[at:] + b'",\n'
        am.forget()
        (game.saved / "M0RMarkers.lua").write_bytes(head.encode() + cut + b"},\n},\n},\n},\n},\n},\n}\n")
        found = am.read(M0R, game, 1000, ME)
        assert [(m.text, m.group) for m in found.markers] == [(said, "Übung"), ("next", "Übung")], at


def test_bytes_of_an_m0r_file_that_are_no_letter_are_a_mark_that_says_so(game):
    """In a label, and in a profile's name, by which the one loaded is
    still found."""
    save(game, "M0RMarkers", M0RMarkersSavedMarkers={"Default": {"$InstallationWide": {"$AccountWide": {
        "loadedProfile": {1000: "Pull a?b"},
        "Profiles": {1000: {"Pull a?b": {1: "<1000]1]0:0:0]]]]]]0:0:0:a?b>"}}}}}}})
    path = game.saved / "M0RMarkers.lua"
    path.write_bytes(path.read_bytes().replace(b"a?b", b"a\xc3b"))
    assert [(m.text, m.group) for m in am.read(M0R, game, 1000, ME).markers] == [("a\ufffdb", "Pull a\ufffdb")]


def test_an_m0r_profile_whose_string_is_for_another_zone_loads_nothing(game):
    """As in the game, which says the markers are for a different zone."""
    m0r(game, {1196: {"Default": pieces(STRING)}})
    assert am.read(M0R, game, 1196, ME) == Found(why=NOTHING_HERE)


@pytest.mark.parametrize("nesting", [("Default", "$InstallationWide", "$AccountWide"),
                                     ("Default", "@someone", "$AccountWide"), ("Default",), (),
                                     ("NA Megaserver", "Default", "@someone", "$AccountWide")])
def test_the_table_that_holds_the_profiles_is_looked_for(game, nesting):
    """No real file was at hand when this was written: the levels above
    the profiles are the game's, by the call the addon makes."""
    m0r(game, {1000: {"Default": pieces(STRING)}}, nesting=nesting)
    assert am.read(M0R, game, 1000, ME) == Found(five(addons=True, group="Default"))


def test_the_profiles_of_the_whole_installation_come_before_an_accounts(game):
    wide = {"$InstallationWide": {"$AccountWide": {"Profiles": {1000: {"Default": pieces(STRING)}}}}}
    old = {"@someone": {"$AccountWide": {"Profiles": {1000: {"Default": pieces(other_string(1000, 5))}}}}}
    save(game, "M0RMarkers", M0RMarkersSavedMarkers={"Default": {**old, **wide}})
    assert am.read(M0R, game, 1000, ME) == Found(five(addons=True, group="Default"))


def test_the_addons_older_table_is_read_when_the_new_one_has_no_profiles(game):
    inner = {"Default": {"@someone": {"$AccountWide": {"Profiles": {1000: {"Default": pieces(STRING)}}}}}}
    save(game, "M0RMarkers", ACACUC_M0RMarkers={"version": 223}, Markers=inner,
         M0RMarkersSavedMarkers={"Default": {"$InstallationWide": {"$AccountWide": {"version": 1}}}})
    assert am.read(M0R, game, 1000, ME) == Found(five(addons=True, group="Default"))


def test_the_addons_size_multiplier_is_read_from_beside_the_profiles(game):
    m0r(game, {1000: {"Default": pieces(STRING)}}, globalMult=1.5)
    assert am.read(M0R, game, 1000, ME) == Found(five(addons=True, group="Default", scale=1.5))


@pytest.mark.parametrize("profiles", [
    {}, {1000: {}}, {1000: "a profile"}, {1000: {"Default": "one string"}}, {1000: {"Default": {}}},
    {1000: {"Default": {1: 5}}}, {1000: {"Default": {1: STRING[:40], 2: {1: "nested"}}}},
    {"a zone": {"Default": {1: STRING}}}, {1000: {7: {1: STRING}}},
    {1000: {"Default": {n: "x" * 1900 for n in range(1, 120)}}},
])
def test_profiles_that_are_not_strings_in_pieces_are_nothing(game, profiles):
    m0r(game, profiles)
    assert am.read(M0R, game, 1000, ME) == Found(why=NOTHING_HERE)


def test_an_m0r_file_without_profiles(game):
    save(game, "M0RMarkers", M0RMarkersSavedMarkers={"Default": {"$InstallationWide": {"$AccountWide": {"version": 1}}}})
    assert am.read(M0R, game, 1000, ME) == Found(why=NOTHING_HERE)
    am.forget()
    save(game, "M0RMarkers", ACACUC_M0RMarkers={"version": 223})
    assert am.read(M0R, game, 1000, ME) == Found(why=UNREADABLE)


# ------------------------------------------- pictures the addons name --

ELMS_DATA = [
    "ElmsMarkers = {",
    '    name = "ElmsMarkers",',
    "    defaults = {",
    "        selectedIconSize = 64,",
    "    },",
    "  }",
    "",
    "  ElmsMarkers.iconData = {",
    '    [1] = "elmsmarkers/icons/one.dds",',
    '    [2] = "elmsmarkers/icons/two.dds", -- a comment after it',
    "    -- a comment between",
    "",
    '    [13] = "AnotherAddon/icons/an arrow.dds"',
    '    [72] = "elmsmarkers/icons/new in a later version.dds",',
    "    [5] = someFunction(),",
    '    [6] = { "elmsmarkers/icons/six.dds" },',
    "  }  ",
    "",
    "  ElmsMarkers.optionMap = {",
    '    ["1"] = 1,',
    '    [7] = "elmsmarkers/icons/not in the table.dds",',
    "  }",
]


def test_an_elms_markers_picture_is_the_path_the_installed_addon_names(game):
    """The table is read from the addon's own Lua as lines of text, and the
    path is as the addon spells it. A number the table has no line for has
    no picture, and one past 71 that a later version names is a marker."""
    install(game.addons, "ElmsMarkers", ELMS_DATA)
    elms_zone(game, {n: marker(n, 2, 3, number) for n, number in enumerate((1, 2, 13, 72, 5, 6, 7, 73), 1)})
    found = am.read(ELMS, game, 1196, ME)
    assert [(m.x, m.picture, m.shape, m.text) for m in found.markers] == [
        (1.0, "elmsmarkers/icons/one.dds", am.NONE, "1"),
        (2.0, "elmsmarkers/icons/two.dds", am.NONE, "2"),
        (3.0, "AnotherAddon/icons/an arrow.dds", am.ARROW, ""),
        (4.0, "elmsmarkers/icons/new in a later version.dds", am.CIRCLE, ""),
        (5.0, "", am.NONE, "5"), (6.0, "", am.NONE, "6"), (7.0, "", am.NONE, "7"),
    ]


def test_without_the_addon_an_elms_marker_has_no_picture_and_the_same_shape(game):
    elms_zone(game, {1: marker(1, 2, 3, 13), 2: marker(4, 5, 6, 72)})
    assert am.read(ELMS, game, 1196, ME) == Found((icon(ELMS, 1196, 1, 2, 3, size_cm=110.0, shape=am.ARROW),))
    assert am.read(ELMS, Places(None, game.saved), 1196, ME).markers[0].picture == ""


@pytest.mark.parametrize("path", ["../../outside.dds", "/esoui/art/icons/x.dds", "//server/share/x.dds",
                                  "C:/Windows/x.dds", "elmsmarkers/../../x.dds", "elmsmarkers/icons/NUL.dds",
                                  "elmsmarkers/icons/x.dds:stream", "elmsmarkers/icons./x.dds",
                                  pytest.param("x" * 201, id="longer than a path")])
def test_a_picture_path_that_leaves_the_addons_folder_is_no_picture(game, path):
    """The marker stays, with the app's own shape; its path is not handed
    on (player_icon_book.inside)."""
    install(game.addons, "ElmsMarkers", ["ElmsMarkers.iconData = {", f'    [1] = "{path}",',
                                         '    [2] = "elmsmarkers/icons/two.dds",', "}"])
    elms_zone(game, {1: marker(1, 2, 3, 1), 2: marker(4, 5, 6, 2)})
    assert [(m.picture, m.text) for m in am.read(ELMS, game, 1196, ME).markers] == [
        ("", "1"), ("elmsmarkers/icons/two.dds", "2")]


def _link(link: Path, target: Path) -> None:
    """Make *link* lead to the folder *target*: a junction on Windows,
    which needs no privilege, a symbolic link elsewhere."""
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def test_a_picture_path_through_a_link_is_no_picture(game, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    folder = install(game.addons, "ElmsMarkers", ["ElmsMarkers.iconData = {",
                                                  '    [1] = "ElmsMarkers/linked/one.dds",',
                                                  '    [2] = "ElmsMarkers/icons/two.dds",', "}"])
    _link(folder / "linked", elsewhere)
    elms_zone(game, {1: marker(1, 2, 3, 1), 2: marker(4, 5, 6, 2)})
    assert [m.picture for m in am.read(ELMS, game, 1196, ME).markers] == ["", "ElmsMarkers/icons/two.dds"]


def test_only_the_lua_files_the_manifest_lists_inside_the_addon_are_read(game, tmp_path):
    """A file the manifest names outside the addon's folder is not read,
    nor one in the folder that the game would not load."""
    table = ["ElmsMarkers.iconData = {", '    [1] = "elmsmarkers/icons/one.dds",', "}"]
    outside = game.addons / "Elsewhere"
    outside.mkdir()
    (outside / "Data.lua").write_text("\n".join(table))
    folder = install(game.addons, "ElmsMarkers", files={"../Elsewhere/Data.lua": table, "Main.lua": ["-- nothing"]})
    (folder / "NotListed.lua").write_text("\n".join(table))
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    assert am.read(ELMS, game, 1196, ME).markers[0].picture == ""
    am.forget()
    install(game.addons, "ElmsMarkers", files={"Main.lua": ["-- nothing"], "sub/Data.lua": table})
    assert am.read(ELMS, game, 1196, ME).markers[0].picture == "elmsmarkers/icons/one.dds"


def test_a_folder_without_a_manifest_of_its_name_is_no_installed_addon(game):
    folder = install(game.addons, "ElmsMarkers", ELMS_DATA)
    (folder / "ElmsMarkers.txt").rename(folder / "Other.txt")
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    assert am.read(ELMS, game, 1196, ME).markers[0].picture == ""


def test_the_addons_table_is_read_again_when_its_files_change(game):
    install(game.addons, "ElmsMarkers", ["ElmsMarkers.iconData = {", '    [1] = "elmsmarkers/icons/one.dds",', "}"])
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    assert am.read(ELMS, game, 1196, ME).markers[0].picture == "elmsmarkers/icons/one.dds"
    install(game.addons, "ElmsMarkers", ["ElmsMarkers.iconData = {", '    [1] = "elmsmarkers/icons/another.dds",', "}"])
    assert am.read(ELMS, game, 1196, ME).markers[0].picture == "elmsmarkers/icons/another.dds"


def test_a_later_table_of_the_same_name_replaces_an_earlier_one(game):
    install(game.addons, "ElmsMarkers", files={
        "First.lua": ["ElmsMarkers.iconData = {", '    [1] = "elmsmarkers/icons/first.dds",',
                      '    [2] = "elmsmarkers/icons/two.dds",', "}"],
        "Second.lua": ["ElmsMarkers.iconData = { -- again", '    [1] = "elmsmarkers/icons/second.dds",', "}"]})
    elms_zone(game, {1: marker(1, 2, 3, 1), 2: marker(4, 5, 6, 2)})
    assert [m.picture for m in am.read(ELMS, game, 1196, ME).markers] == ["elmsmarkers/icons/second.dds", ""]


def test_a_long_run_of_blanks_in_an_addons_table_is_passed_over_at_once(game):
    """The pattern for a line of the table once shared such a run out
    between two of its parts in every way when a letter followed: 30,000
    blanks took 9 s, in a file that may have 2 MB."""
    blanks = " " * 30_000
    install(game.addons, "ElmsMarkers", [
        "ElmsMarkers.iconData = {", f'    [1] = "elmsmarkers/icons/one.dds"{blanks}x',
        f'    [2] = "elmsmarkers/icons/two.dds",{blanks}x', f'    [3] = "elmsmarkers/icons/three.dds"{blanks},{blanks}',
        f'    [4] = "elmsmarkers/icons/four.dds"{blanks}-- a note', "}"])
    elms_zone(game, {n: marker(n, 2, 3, n) for n in (1, 2, 3, 4)})
    started = time.perf_counter()
    found = am.read(ELMS, game, 1196, ME)
    assert time.perf_counter() - started < 1.0
    assert [m.picture for m in found.markers] == ["", "", "elmsmarkers/icons/three.dds", "elmsmarkers/icons/four.dds"]


def test_an_addons_file_another_program_holds_is_asked_for_again(game, monkeypatch):
    """A file that is there and cannot be opened says nothing of its
    table: the pictures are missing for that asking, and what was made of
    the refusal is not kept until the addon's files change."""
    folder = install(game.addons, "ElmsMarkers", ELMS_DATA)
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    read_bytes, held = Path.read_bytes, [folder / "ElmsMarkersData.lua"]

    def busy(self):
        if self in held:
            raise PermissionError("another program has it")
        return read_bytes(self)

    monkeypatch.setattr(Path, "read_bytes", busy)
    assert [(m.picture, m.text) for m in am.read(ELMS, game, 1196, ME).markers] == [("", "1")]
    held.clear()                                            # the file itself has not changed
    assert [m.picture for m in am.read(ELMS, game, 1196, ME).markers] == ["elmsmarkers/icons/one.dds"]

    am.forget()
    held.append(folder / "ElmsMarkers.txt")                 # the manifest, held the same way
    assert [m.picture for m in am.read(ELMS, game, 1196, ME).markers] == [""]
    held.clear()
    assert [m.picture for m in am.read(ELMS, game, 1196, ME).markers] == ["elmsmarkers/icons/one.dds"]


def test_a_folder_listed_as_a_lua_file_is_passed_over_and_the_table_kept(game, monkeypatch):
    """What is no file is not a file held for a moment: the table read
    from the others is kept, and not read again at each asking."""
    table = ["ElmsMarkers.iconData = {", '    [1] = "elmsmarkers/icons/one.dds",', "}"]
    folder = install(game.addons, "ElmsMarkers", files={"Main.lua": table, "Folder.lua": []})
    (folder / "Folder.lua").unlink()
    (folder / "Folder.lua").mkdir()
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    reads = []
    read_installed = am._read_installed
    monkeypatch.setattr(am, "_read_installed", lambda *args: reads.append(args) or read_installed(*args))
    for _ in range(3):
        assert am.read(ELMS, game, 1196, ME).markers[0].picture == "elmsmarkers/icons/one.dds"
    assert len(reads) == 1


def test_an_addons_lua_past_the_most_read_is_never_opened(game, monkeypatch):
    """An installed addon's Lua is read up to _MAX_LUA bytes in all, each
    file's size asked of the disk before it is opened."""
    table = ["ElmsMarkers.iconData = {", '    [1] = "elmsmarkers/icons/one.dds",', "}"]
    folder = install(game.addons, "ElmsMarkers", files={"Notes.lua": ["-- " + "x" * 300], "Data.lua": table})
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    real_stat, read_bytes, opened, said = os.stat, Path.read_bytes, [], {}

    def stat(asked, *args, **kwargs):
        at = real_stat(asked, *args, **kwargs)
        if isinstance(asked, (str, os.PathLike)) and Path(asked) in said:
            return os.stat_result((*at[:6], said[Path(asked)], *at[7:10]))
        return at

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(Path, "read_bytes", lambda self: opened.append(self.name) or read_bytes(self))

    def picture() -> str:
        am.forget()
        opened.clear()
        return am.read(ELMS, game, 1196, ME).markers[0].picture

    notes = (folder / "Notes.lua").stat().st_size
    assert picture() == "elmsmarkers/icons/one.dds" and "Data.lua" in opened
    said[folder / "Data.lua"] = am._MAX_LUA + 1             # the disk says it is a byte too long
    assert picture() == "" and "Data.lua" not in opened
    # the most is for the files together: what the first took is not there for the second
    said[folder / "Data.lua"] = am._MAX_LUA - notes + 1
    assert picture() == "" and "Data.lua" not in opened and "Notes.lua" in opened
    said[folder / "Data.lua"] = am._MAX_LUA - notes
    assert picture() == "elmsmarkers/icons/one.dds"


def test_the_most_read_of_an_addons_lua_is_counted_in_bytes_and_not_in_letters(game, monkeypatch):
    """The most is in bytes, as the disk counts a file, and a letter can
    take three of them. Counted in letters, what a file of such letters
    took was a third of its size, and four files of them were opened to
    4.7 MB where the most is 2 MB (the review of the security page, which
    says 2 MB of them in all)."""
    table = ["ElmsMarkers.iconData = {", '    [1] = "elmsmarkers/icons/one.dds",', "}"]
    folder = install(game.addons, "ElmsMarkers", files={"Notes.lua": ["-- " + "名" * 300], "Data.lua": table})
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    notes, data = ((folder / name).stat().st_size for name in ("Notes.lua", "Data.lua"))
    assert notes > 900                                      # three bytes a letter
    read_bytes, opened = Path.read_bytes, []
    monkeypatch.setattr(Path, "read_bytes", lambda self: opened.append(self.name) or read_bytes(self))

    def picture() -> str:
        am.forget()
        opened.clear()
        return am.read(ELMS, game, 1196, ME).markers[0].picture

    monkeypatch.setattr(am, "_MAX_LUA", notes + data)       # room for both, to the byte
    assert picture() == "elmsmarkers/icons/one.dds" and "Data.lua" in opened
    monkeypatch.setattr(am, "_MAX_LUA", notes + data - 1)   # a byte short for the second
    assert picture() == "" and "Data.lua" not in opened and "Notes.lua" in opened


def test_the_manifest_is_read_at_each_asking_that_finds_markers_and_the_lua_once(game, monkeypatch):
    """What the security page says of the two addons' picture lists
    (docs/security.md, What the app takes in). The manifest is read each
    time the addon has markers saved for the fight asked about: what tells
    whether its files have changed is worked out from the manifest's text
    (player_icon_book.stamp). The Lua it lists is read when something has
    changed, so once here. Neither is opened for a fight the addon has no
    markers for."""
    install(game.addons, "ElmsMarkers", ELMS_DATA)
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    read_bytes, opened = Path.read_bytes, []
    monkeypatch.setattr(Path, "read_bytes", lambda self: opened.append(self.name) or read_bytes(self))
    times = []
    for _ in range(3):
        opened.clear()
        assert am.read(ELMS, game, 1196, ME).markers[0].picture == "elmsmarkers/icons/one.dds"
        times.append((opened.count("ElmsMarkers.txt"), opened.count("ElmsMarkersData.lua")))
    assert times == [(2, 1), (1, 0), (1, 0)]                # the first: for the stamp, then for the list
    opened.clear()
    assert am.read(ELMS, game, 1000, ME) == Found(why=NOTHING_HERE)         # no markers in that zone
    assert am.read(ELMS, game, 1196, ANOTHER) == Found(why=NOTHING_HERE)    # nor that character's
    assert "ElmsMarkers.txt" not in opened and "ElmsMarkersData.lua" not in opened


def test_the_security_page_gives_each_limit_as_the_code_has_it():
    """docs/security.md, What the app takes in: the limits the marker
    addons' files are read within, each beside the constant that holds
    it, so that a change of one is a change of the page. A picture's own
    are in test_positions_markers_gui, beside the module that has them."""
    import crutch_markers
    import lua_tables
    import player_icon_book
    page = (REPO / "docs" / "security.md").read_text(encoding="utf-8")
    mb = 1024 * 1024
    said = {
        "and at most 4 MB, which the disk is asked before the file is opened": am.MAX_SAVED == 4 * mb,
        "with tables at most 32 deep and 100,000 values": (lua_tables.MAX_DEPTH, am.MAX_VALUES) == (32, 100_000),
        "each at most 1 MB; a Lua file at most 200,000 words, with tables in tables at most 8 deep and 20,000 "
        "values in one": (crutch_markers.MAX_FILE, crutch_markers.MAX_TOKENS, crutch_markers.MAX_DEPTH,
                          crutch_markers.MAX_VALUES) == (mb, 200_000, 8, 20_000),
        "at most 64 files that the manifest lists, 2 MB of them in all, and 1,000 pictures":
            (am._MAX_LISTED, am._MAX_LUA, am._MAX_PICTURES) == (64, 2 * mb, 1_000),
        "The manifest of each is read too, at most 16 MB as LibCustomIcons' is, each time the addon has markers "
        "saved for the fight that is asked about": player_icon_book.MAX_FILE == 16 * mb,
        "what the Lua it lists holds is kept, and that Lua is read again when the manifest or one of those files "
        "has changed": True,
    }
    for words, holds in said.items():
        assert words in page, words
        assert holds, words


def test_only_so_many_files_and_so_many_pictures_of_an_addon_are_taken(game, monkeypatch):
    table = ["ElmsMarkers.iconData = {", *(f'    [{n}] = "elmsmarkers/icons/{n}.dds",' for n in range(1, 8)), "}"]
    install(game.addons, "ElmsMarkers", files={"One.lua": ["-- 1"], "Two.lua": ["-- 2"], "Three.lua": table})
    elms_zone(game, {n: marker(n, 2, 3, n) for n in range(1, 8)})

    def pictures() -> int:
        am.forget()
        return sum(bool(m.picture) for m in am.read(ELMS, game, 1196, ME).markers)

    assert pictures() == 7
    monkeypatch.setattr(am, "_MAX_PICTURES", 5)
    assert pictures() == 5
    monkeypatch.setattr(am, "_MAX_LISTED", 2)               # the table is in the third file listed
    assert pictures() == 0
    monkeypatch.setattr(am, "_MAX_LISTED", 3)
    assert pictures() == 5


M0R_MAIN = [
    "MM = MM or {}",
    "",
    "MM.builtInTextureList = {",
    "",
    *(f'\t"M0RMarkers/textures/shape{n}.dds",' for n in range(1, 9)),
    "",
    *(f'\t"esoui/art/made/up/Picture{n}.dds",' for n in range(9, 22)),
    '\t"M0RMarkers/textures/a later one.dds"',
    "}",
    "",
    "local textureLookup = {}",
]


def test_an_m0r_numbered_texture_is_the_path_in_the_installed_addons_list(game):
    """A list without numbers: a texture's number is its place in it. The
    addon looks its textures up in small letters."""
    install(game.addons, "M0RMarkers", M0R_MAIN, manifest=".addon")
    found = am.decode_m0r("<1000]1]0:0:0]]]]]^1:1;^13:2;^22:3;^23:4]0:0:0:,1:0:0:,2:0:0:,3:0:0:>", game.addons)
    assert [(m.shape, m.picture) for m in found] == [
        (am.CIRCLE, "m0rmarkers/textures/shape1.dds"), (am.CIRCLE, "esoui/art/made/up/picture13.dds"),
        (am.CIRCLE, "m0rmarkers/textures/a later one.dds"), (am.NONE, "")]
    m0r(game, {1000: {"Default": pieces(STRING)}})
    assert am.read(M0R, game, 1000, ME).markers[3].picture == "esoui/art/made/up/picture13.dds"


# ------------------------------------------------------- why there is none --

@pytest.mark.parametrize("source", [ELMS, M0R, BREADCRUMBS])
def test_no_folder_and_no_file(game, source):
    assert am.read(source, Places(None, None), 1196, ME) == Found(why=NO_FOLDER)
    assert am.read(source, Places(game.addons, None), 1196, ME) == Found(why=NO_FILE)
    assert am.read(source, game, 1196, ME) == Found(why=NO_FILE)
    assert am.read(source, Places(game.addons, game.saved / "missing"), 1196, ME) == Found(why=NO_FILE)


HALF = 'ElmsMarkersSavedVariables =\r\n{\r\n    ["Default"] = \r\n    {\r\n        ["@someone"] = \r\n'


@pytest.mark.parametrize("source", [ELMS, M0R, BREADCRUMBS])
@pytest.mark.parametrize("data", [
    b"", b"\x00\x01\x02\xff\xfe binary rubbish \x89PNG\r\n\x1a\n" * 50, HALF.encode(), b"return { }",
    b"SomeOtherTable =\r\n{\r\n}\r\n", b"ElmsMarkersSavedVariables = 5\r\nBreadcrumbsSavedVariables = 5\r\n",
    b"ElmsMarkersSavedVariables = os.exit()", ("X = " + "{" * 10_000 + "}" * 10_000).encode(),
    b"ElmsMarkersSavedVariables = {" + b"1," * (am.MAX_VALUES + 1) + b"}",
], ids=["empty", "binary", "half written", "a return", "another table", "numbers", "a call", "10,000 deep",
        "too many values"])
def test_a_file_that_is_not_the_addons_tables_is_unreadable(game, source, data):
    (game.saved / (SAVED_FILES[source] + ".lua")).write_bytes(data)
    assert am.read(source, game, 1196, ME) == Found(why=UNREADABLE)


@pytest.mark.parametrize("size", [100 * 1024 * 1024, am.MAX_SAVED + 1], ids=["100 MB", "a byte over the most"])
@pytest.mark.parametrize("source", [ELMS, M0R, BREADCRUMBS])
def test_a_file_the_disk_says_is_100_mb_is_never_opened(game, source, size, monkeypatch):
    """The size is asked for first, and the most a saved file may have is
    this module's own (MAX_SAVED), below the reader's."""
    path = game.saved / (SAVED_FILES[source] + ".lua")
    path.write_bytes(b"ElmsMarkersSavedVariables = { }")
    real_stat, real_open, opened = os.stat, builtins.open, []

    def stat(asked, *args, **kwargs):
        at = real_stat(asked, *args, **kwargs)
        if isinstance(asked, (str, os.PathLike)) and Path(asked) == path:
            return os.stat_result((*at[:6], size, *at[7:10]))
        return at

    def watched_open(file, *args, **kwargs):
        if isinstance(file, (str, os.PathLike)) and Path(file) == path:
            opened.append(file)
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(builtins, "open", watched_open)
    assert am.read(source, game, 1196, ME) == Found(why=UNREADABLE)
    assert opened == []


@pytest.mark.parametrize("source", [ELMS, M0R, BREADCRUMBS])
def test_a_saved_file_that_is_a_folder_is_unreadable(game, source, reads):
    (game.saved / (SAVED_FILES[source] + ".lua")).mkdir()
    assert am.read(source, game, 1196, ME) == Found(why=UNREADABLE)
    assert reads == []  # what is no file is not handed to the reader


def test_a_saved_file_that_is_a_link_is_not_followed(game, tmp_path, monkeypatch):
    """Where a link leads is not asked: the file must be in the
    SavedVariables folder itself (player_icon_book.inside)."""
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    real = elms_zone(Places(None, elsewhere), {1: marker(1, 2, 3, 1)})
    link = game.saved / "ElmsMarkers.lua"
    try:
        link.symlink_to(real)
    except OSError:
        # No symbolic link can be made here (Windows without the privilege):
        # the disk's answer is stood in for, the rest is the same
        link.write_bytes(real.read_bytes())
        is_link = player_icon_book._is_link
        monkeypatch.setattr(player_icon_book, "_is_link", lambda path: Path(path) == link or is_link(path))
    reads = []
    monkeypatch.setattr(lua_tables, "read", lambda *args, **kwargs: reads.append(args) or {})
    assert am.read(ELMS, game, 1196, ME) == Found(why=UNREADABLE)
    assert reads == []


def test_the_saved_folder_reached_through_a_link_is_the_users_own(game, tmp_path):
    """The folder itself may be a link, as the AddOns folder may: OneDrive
    and Proton both put the game's folders behind one."""
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    through = tmp_path / "through"
    try:
        _link(through, game.saved)
    except OSError as error:
        pytest.skip(f"no link can be made here: {error}")
    assert places_of(am.read(ELMS, Places(game.addons, through), 1196, ME)) == [(1, 2, 3)]


def test_nothing_here_for_a_zone_or_a_character_without_markers(game):
    elms(game, {ME.handle: {MINE: character({1196: {}, 1263: {1: marker(1, 2, 3, 1)}}),
                            OTHER: character(name="Another Character")}})
    assert am.read(ELMS, game, 1196, ME) == Found(why=NOTHING_HERE)
    assert am.read(ELMS, game, 1000, ME) == Found(why=NOTHING_HERE)
    assert am.read(ELMS, game, 1263, ANOTHER) == Found(why=NOTHING_HERE)
    assert am.read(ELMS, game, 1263, ME).why == ""
    assert am.read(ELMS, game, "1263", ME) == am.read(ELMS, game, 1263, ME)  # the log's own text of it
    for no_zone in (None, "", "Kyne's Aegis", 1263.5, True, -1, [1263], {}, "1" * 30):
        assert am.read(ELMS, game, no_zone, ME) == Found(why=NOTHING_HERE)
        assert am.read(M0R, Places(None, None), no_zone, ME) == Found(why=NO_FOLDER)


def test_a_file_with_no_character_in_it_has_nothing_here(game):
    save(game, "ElmsMarkers", ElmsMarkersSavedVariables={"Default": {}})
    save(game, "Breadcrumbs", BreadcrumbsSavedVariables={})
    assert am.read(ELMS, game, 1196, ME) == Found(why=NOTHING_HERE)
    assert am.read(BREADCRUMBS, game, 1196, ME) == Found(why=NOTHING_HERE)


def test_an_unknown_source_and_crutch_alerts(game, monkeypatch):
    assert am.read("another addon", game, 1196, ME) == Found(why=NO_FILE)
    asked = []
    crutch = types.ModuleType("crutch_markers")
    crutch.read = lambda *args, **more: asked.append((args, more)) or Found(why=NOTHING_HERE)
    monkeypatch.setitem(sys.modules, "crutch_markers", crutch)
    assert am.read(am.CRUTCH, game, 1196, ME) == Found(why=NOTHING_HERE)
    assert asked == [((game, 1196, ME), {"veteran": None, "hard_mode": None})]


def test_the_fights_difficulty_goes_on_to_crutch_alerts_and_changes_no_other_source(game, monkeypatch):
    """Crutch Alerts has a layout for each difficulty in one spot: the
    replay shows the fight's, which only the caller knows."""
    asked = []
    crutch = types.ModuleType("crutch_markers")
    crutch.read = lambda *args, **more: asked.append((args, more)) or Found(why=NOTHING_HERE)
    monkeypatch.setitem(sys.modules, "crutch_markers", crutch)
    am.read(am.CRUTCH, game, "1427", ME, veteran=True, hard_mode=False)
    am.read(am.CRUTCH, game, 1427, ME, hard_mode=True)
    assert asked == [((game, "1427", ME), {"veteran": True, "hard_mode": False}),
                     ((game, 1427, ME), {"veteran": None, "hard_mode": True})]
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    plain = am.read(ELMS, game, 1196, ME)
    assert plain.markers and am.read(ELMS, game, 1196, ME, veteran=False, hard_mode=True) == plain
    with pytest.raises(TypeError):
        am.read(am.CRUTCH, game, 1427, ME, True, False)     # by name only: two switches in a row are misread


@pytest.mark.parametrize("error", [OSError("gone"), ValueError("no number"), TypeError("no table"),
                                   KeyError("positions"), IndexError(4), AttributeError("items"),
                                   ZeroDivisionError(), OverflowError(), UnicodeDecodeError("utf-8", b"", 0, 1, "x")])
@pytest.mark.parametrize("source", [ELMS, M0R, BREADCRUMBS, am.CRUTCH])
def test_a_reader_that_fails_gives_unreadable_and_no_error(game, monkeypatch, source, error):
    """Whatever a file's shape does to the code that reads it, the window
    gets a Found."""
    def fails(*args, **more):
        raise error

    crutch = types.ModuleType("crutch_markers")
    crutch.read = fails
    monkeypatch.setitem(sys.modules, "crutch_markers", crutch)
    monkeypatch.setitem(am._READERS, source, fails)
    assert am.read(source, game, 1196, ME) == Found(why=UNREADABLE)


# --------------------------------------------------- read once, then kept --

@pytest.fixture
def reads(monkeypatch) -> list:
    """Every reading of a saved file while the test runs."""
    seen, real = [], lua_tables.read

    def read(path, *args, **kwargs):
        seen.append(Path(path).name)
        return real(path, *args, **kwargs)

    monkeypatch.setattr(lua_tables, "read", read)
    return seen


def later(path: Path, seconds: int = 2) -> None:
    """Give *path* a later time of change and leave its size."""
    at = os.stat(path)
    os.utime(path, ns=(at.st_atime_ns, at.st_mtime_ns + seconds * 1_000_000_000))


def test_a_saved_file_is_read_once_and_a_zones_markers_come_from_what_is_kept(game, reads):
    two_characters(game)
    for _ in range(3):
        assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3)]
        assert places_of(am.read(ELMS, game, 1263, ANOTHER)) == [(7, 8, 9)]
        assert am.read(ELMS, game, 1000, ME) == Found(why=NOTHING_HERE)
    assert reads == ["ElmsMarkers.lua"]


def test_a_saved_file_is_read_again_when_its_size_or_its_time_changes(game, reads):
    """The game writes the file at logout and at /reloadui."""
    path = elms_zone(game, {1: marker(1, 2, 3, 1)})
    first = os.stat(path)
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3)]
    elms_zone(game, {1: marker(1, 2, 3, 1), 2: marker(4, 5, 6, 2)})  # longer,
    os.utime(path, ns=(first.st_atime_ns, first.st_mtime_ns))        # and written at the same time
    assert os.stat(path).st_mtime_ns == first.st_mtime_ns and os.stat(path).st_size > first.st_size
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3), (4, 5, 6)]
    assert len(reads) == 2
    size = path.stat().st_size
    elms_zone(game, {1: marker(1, 2, 3, 1), 2: marker(4, 5, 9, 2)})  # as long, another marker
    later(path)
    assert path.stat().st_size == size
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3), (4, 5, 9)]
    assert len(reads) == 3
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3), (4, 5, 9)]
    assert len(reads) == 3


def test_a_file_caught_half_written_is_refused_once_and_read_when_it_is_whole(game, reads):
    path = elms_zone(game, {1: marker(1, 2, 3, 1)})
    whole = path.read_bytes()
    path.write_bytes(whole[:len(whole) // 2])
    assert am.read(ELMS, game, 1196, ME) == Found(why=UNREADABLE)
    assert am.read(ELMS, game, 1196, ME) == Found(why=UNREADABLE)
    assert len(reads) == 1  # what cannot be read is kept too
    path.write_bytes(whole)
    assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3)]
    assert len(reads) == 2


def test_a_file_that_goes_and_comes_back(game, reads):
    path = elms_zone(game, {1: marker(1, 2, 3, 1)})
    assert am.read(ELMS, game, 1196, ME).markers
    whole = path.read_bytes()
    path.unlink()
    assert am.read(ELMS, game, 1196, ME) == Found(why=NO_FILE)
    path.write_bytes(whole)
    later(path)
    assert am.read(ELMS, game, 1196, ME).markers
    assert len(reads) == 2


@pytest.mark.parametrize("source", [ELMS, M0R, BREADCRUMBS])
def test_a_saved_file_another_program_holds_is_asked_for_again(game, source, monkeypatch, reads):
    """Unreadable while it is held, and for no longer: the file has not
    changed when it is free again, so a refusal that was kept would last
    until the game next wrote the file."""
    path = {ELMS: lambda: elms_zone(game, {1: marker(1, 2, 3, 1)}),
            M0R: lambda: m0r(game, {1196: {"Default": pieces(other_string(1196, 1))}}),
            BREADCRUMBS: lambda: breadcrumbs(game, {ME.handle: {MINE: crumbs({1196: {1: line(1, 2, 3, 4, 5, 6)}})}}),
            }[source]()
    real_open, held = builtins.open, [True]

    def busy(file, *args, **kwargs):
        if held[0] and isinstance(file, (str, os.PathLike)) and Path(file) == path:
            raise PermissionError("another program has it")
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", busy)
    for _ in range(2):
        assert am.read(source, game, 1196, ME) == Found(why=UNREADABLE)
    held[0] = False
    assert len(am.read(source, game, 1196, ME).markers) == 1
    assert len(am.read(source, game, 1196, ME).markers) == 1
    assert len(reads) == 3  # asked for at each refusal, and kept once it was given


def test_each_sources_file_and_each_folders_file_is_kept_apart(game, tmp_path, reads):
    elms_zone(game, {1: marker(1, 2, 3, 1)})
    breadcrumbs(game, {ME.handle: {MINE: crumbs({1196: {1: line(1, 2, 3, 4, 5, 6)}})}})
    other = Places(None, tmp_path / "other saved")
    other.saved.mkdir()
    elms_zone(other, {1: marker(7, 8, 9, 1)})
    for _ in range(2):
        assert places_of(am.read(ELMS, game, 1196, ME)) == [(1, 2, 3)]
        assert am.read(BREADCRUMBS, game, 1196, ME).markers[0].kind == am.LINE
        assert places_of(am.read(ELMS, other, 1196, ME)) == [(7, 8, 9)]
    assert reads == ["ElmsMarkers.lua", "Breadcrumbs.lua", "ElmsMarkers.lua"]
    am.forget()
    am.read(ELMS, game, 1196, ME)
    assert len(reads) == 4


def test_only_so_many_files_are_kept(tmp_path, reads):
    folders = []
    for n in range(am._MAX_KEPT + 4):
        folders.append(Places(None, tmp_path / f"saved {n}"))
        folders[-1].saved.mkdir()
        elms_zone(folders[-1], {1: marker(n, 2, 3, 1)})
        assert places_of(am.read(ELMS, folders[-1], 1196, ME)) == [(n, 2, 3)]
    assert len(am._kept) == am._MAX_KEPT
    am.read(ELMS, folders[-1], 1196, ME)
    assert len(reads) == len(folders)
    am.read(ELMS, folders[0], 1196, ME)  # dropped for a newer one: read again
    assert len(reads) == len(folders) + 1


# ------------------------------------------------------- the share strings --

def test_an_elms_share_string():
    text = "/1196//50000,20000,60000,1//1196//51250,20010,61500,13//1196//49000,19990,58000,21/"
    assert am.decode_elms(text) == (
        icon(ELMS, 1196, 50000, 20000, 60000, size_cm=110.0, shape=am.NONE, text="1"),
        icon(ELMS, 1196, 51250, 20010, 61500, size_cm=110.0, shape=am.ARROW),
        icon(ELMS, 1196, 49000, 19990, 58000, size_cm=110.0, shape=am.SQUARE, rgba=(155, 0, 0, 255), text="MT"),
    )


def test_an_elms_string_names_the_zone_of_each_entry_and_skips_what_is_between():
    text = "pasted: /1196//50000,20000,60000,1/\n  /1263//98100,35960,104390,45/ and more"
    assert [(m.zone_id, m.x, m.text) for m in am.decode_elms(text, size=128)] == [(1196, 50000.0, "1"),
                                                                                (1263, 98100.0, "a")]
    assert {m.size_cm for m in am.decode_elms(text, size=128)} == {220.0}


@pytest.mark.parametrize("text", [
    "/1196//-50,20000,60000,1/", "/1196//50000,20000.5,60000,1/", "/1196//50000, 20000,60000,1/",
    "/1196//50000,20000,60000,1", "/1196//1,2,3,4,5/", "/1196//1,2,3,0/", "/1196//1,2,3,999/",
    "/1196//1,2,3/", "/1196//12345678901,2,3,4/", "/1196//1,2,10000001,4/",
    "", "no entries", None, 7, b"/1196//1,2,3,4/",
    pytest.param("/1196//1,2,3," + "9" * 5000 + "/", id="an icon number of 5,000 digits"),
])
def test_what_the_addons_pattern_does_not_take_is_no_entry(text):
    assert am.decode_elms(text) == ()


def test_two_elms_entries_that_share_a_slash_are_one_and_a_repeat_is_dropped():
    assert [m.x for m in am.decode_elms("/1196//1,2,3,4/1196//5,6,7,8/")] == [1.0]
    assert [m.x for m in am.decode_elms("/1196//1,2,3,4//1196//1,2,3,4//1263//1,2,3,4/")] == [1.0, 1.0]


def test_an_elms_string_takes_its_pictures_from_the_installed_addon(game):
    install(game.addons, "ElmsMarkers", ELMS_DATA)
    assert [m.picture for m in am.decode_elms("/1196//1,2,3,1//1196//1,2,3,72/", game.addons)] == [
        "elmsmarkers/icons/one.dds", "elmsmarkers/icons/new in a later version.dds"]


def test_an_elms_string_is_read_up_to_the_longest_string_and_no_further():
    first, second = "/1196//1,2,3,4/", "/1196//5,6,7,8/"
    whole = first + " " * (am.MAX_STRING - len(first) - len(second)) + second
    assert len(whole) == am.MAX_STRING and [m.x for m in am.decode_elms(whole)] == [1.0, 5.0]
    # a letter more before the second entry: its last slash is past the most, and it is no entry
    assert [m.x for m in am.decode_elms(first + " " + whole[len(first):])] == [1.0]
    assert [m.x for m in am.decode_elms(first + " " * am.MAX_STRING + second)] == [1.0]


def test_an_elms_string_of_too_many_markers_is_cut():
    text = "".join(f"/1196//{n},2,3,4/" for n in range(am.MAX_MARKERS + 50))
    assert len(text) < am.MAX_STRING
    found = am.decode_elms(text)
    assert len(found) == am.MAX_MARKERS and found[-1].x == am.MAX_MARKERS - 1


def crumbs_string(zone: int, origin, colours, points, lines) -> str:
    """A Breadcrumbs share string: every number in hex with a semicolon
    after it, a count before each of the three lists, a colour as RRGGBB,
    a point as its distance from *origin* and a line as the numbers of its
    colour and its two points."""
    parts = [f"{zone:X}", *(f"{n:X}" for n in origin), f"{len(colours):X}", *(f"{rgb:06X}" for rgb in colours),
             f"{len(points):X}", *(f"{n:X}" for point in points for n in point),
             f"{len(lines):X}", *(f"{n:X}" for one in lines for n in one)]
    return "".join(part + ";" for part in parts)


# A made-up path: three lines round a corner, 15 m, 8 m and 15 m, the first
# and the last in orange and the one between in light blue
PATH_ZONE, PATH_ORIGIN = 1263, (51000, 20500, 73000)
PATH_POINTS = ((0, 0, 0), (1500, 0, 0), (1500, 20, 800), (0, 20, 800))
PATH = crumbs_string(PATH_ZONE, PATH_ORIGIN, (0xFF7F00, 0x00C8FF), PATH_POINTS, ((1, 1, 2), (2, 2, 3), (1, 3, 4)))


def test_a_breadcrumbs_share_string():
    assert PATH == "4EF;C738;5014;11D28;2;FF7F00;00C8FF;4;0;0;0;5DC;0;0;5DC;14;320;0;14;320;3;1;1;2;2;2;3;1;3;4;"
    first, second, third, fourth = (tuple(least + more for least, more in zip(PATH_ORIGIN, point))
                                    for point in PATH_POINTS)
    orange, blue = (255, 127, 0, 255), (0, 200, 255, 255)
    assert am.decode_breadcrumbs(PATH) == (
        segment(1263, (*first, *second), orange), segment(1263, (*second, *third), blue),
        segment(1263, (*third, *fourth), orange))
    assert am.decode_breadcrumbs(PATH)[1] == segment(1263, (52500, 20500, 73000, 52500, 20520, 73800), blue)
    assert am.decode_breadcrumbs(PATH.replace(";", ";\r\n ")) == am.decode_breadcrumbs(PATH)
    # the counts say where the string ends: what follows is not read, as in the game
    assert am.decode_breadcrumbs(PATH + " and what was typed after it; zz;") == am.decode_breadcrumbs(PATH)
    assert {(m.size_cm, m.rgba[3]) for m in am.decode_breadcrumbs(PATH, width=12, alpha=0.5)} == {(60.0, 127)}


def test_a_breadcrumbs_lines_colour_number_is_read_in_hex_as_the_addon_reads_it():
    """The addon writes it in decimal and reads it in hex: with ten colours
    or more a string does not come back as it went, and it is read here as
    the game would read it."""
    colours = ";".join(f"{n:02X}0000" for n in range(1, 18))
    text = f"3E8;0;0;0;11;{colours};2;0;0;0;64;0;0;3;10;1;2;A;1;2;12;1;2;"
    assert [m.rgba for m in am.decode_breadcrumbs(text)] == [(0x10, 0, 0, 255), (0x0A, 0, 0, 255), am.WHITE]


@pytest.mark.parametrize("text", [
    "", ";;;", "4EF;", "4EF;C738;5014;11D28;", "4EF;C738;5014;11D28;2;FF7F00;",
    PATH[:-3], PATH.replace("5DC", "5GC"), PATH.replace("FF7F00", "orange"), PATH.replace("3;4;", "3;5;"),
    PATH.replace("3;4;", "3;0;"), PATH.replace("4EF;", "-4EF;"), PATH.replace("C738", "0xC738"),
    "4EF;0;0;0;FFFFFFFF;", "4EF;0;0;0;0;FFFFFFFF;", "4EF;0;0;0;0;0;FFFFFFFF;", "4EF;0;0;0;0;0;0;",
    "4EF;0;0;0;0;1;989681;0;0;1;1;1;1;", None, 12, b"4EF;",
    pytest.param("1;" * 200_000, id="longer than any string"),
    pytest.param("1;0;0;0;0;" + "FFFFF;" + "0;0;0;" * 60_000, id="more points than are kept"),
])
def test_a_breadcrumbs_string_that_ends_early_or_is_not_hex_is_no_lines(text):
    assert am.decode_breadcrumbs(text) == ()


def test_a_breadcrumbs_string_of_too_many_lines_is_cut():
    """The first lines are the ones kept: the last of them is told here by
    its colour."""
    count = am.MAX_MARKERS + 50
    lines = [(2 if n == am.MAX_MARKERS - 1 else 1, 1, 2) for n in range(count)]
    text = crumbs_string(1263, (0, 0, 0), (0xFF0000, 0x0000FF), ((0, 0, 0), (100, 0, 0)), lines)
    assert len(text) < am.MAX_STRING
    found = am.decode_breadcrumbs(text)
    assert len(found) == am.MAX_MARKERS
    assert found[-1].rgba == (0, 0, 255, 255) and found[-2].rgba == (255, 0, 0, 255)


# -------------------------------------- shapes no one foresaw never raise --

def rubbish(rng: random.Random, depth: int = 0):
    """A value of any kind where a table of the addon's was expected."""
    kind = rng.randrange(12 if depth < 4 else 8)
    if kind == 0:
        return rng.choice([True, False])
    if kind == 1:
        return rng.choice([0, 1, -1, 71, 72, 1196, 10 ** 9, -10 ** 17, 2 ** 60])
    if kind == 2:
        return rng.choice([0.5, -0.5, 1e300, -1e300, 1e-300, 64.0])
    if kind in (3, 4):
        return rng.choice(["", "Default", "@someone", "\ue000", "<1000]1]0:0:0]]]]]]0:0:0:>", "x" * 300, STRING])
    if kind in (5, 6, 7):
        return marker(*(rng.choice([1, 2.5, "3", True, 10 ** 8]) for _ in range(4)))
    keys = [1, 2, 3, 4, 1196, 1000, "positions", "savedLines", "Profiles", "loadedProfile", "Default", "colour",
            "x1", "y1", "z1", "x2", "y2", "z2", "$LastCharacterName", "selectedIconSize", "width", "alpha",
            "globalMult", MINE, "@someone", "$InstallationWide", -5, 2.5, ""]
    return {rng.choice(keys): rubbish(rng, depth + 1) for _ in range(rng.randrange(6))}


@pytest.mark.parametrize("seed", range(40))
def test_tables_of_any_shape_give_a_found_and_never_an_error(game, seed):
    rng = random.Random(seed)
    for source, table in ((ELMS, "ElmsMarkersSavedVariables"), (BREADCRUMBS, "BreadcrumbsSavedVariables"),
                          (M0R, "M0RMarkersSavedMarkers")):
        for _ in range(6):
            am.forget()
            tables = {table: {key: rubbish(rng) for key in ("Default", "positions", "savedLines", "Profiles",
                                                            MINE)[:rng.randrange(1, 6)]}}
            save(game, SAVED_FILES[source], **tables)
            for zone in (1196, 1000):
                found = am.read(source, game, zone, rng.choice([ME, Logger(), Logger("", "A Character"),
                                                                Logger("", "Default"), Logger("", "x" * 300)]))
                assert isinstance(found, Found)
                assert bool(found.markers) != bool(found.why)
                assert found.why in ("", NOTHING_HERE, UNREADABLE, SAME_NAME)
                for one in found.markers:
                    assert isinstance(one, Marker) and one.zone_id == zone and one.source == source


@pytest.mark.parametrize("seed", range(20))
def test_strings_of_any_kind_decode_to_markers_or_to_none(seed):
    rng = random.Random(seed)
    letters = "<>]:;,^/\\0123456789abcdefABCDEFxn.- \n|\ue000"
    for model in (STRING, PATH, "/1196//50000,20000,60000,1//1196//51250,20010,61500,13/"):
        for _ in range(60):
            text = list(model)
            for _ in range(rng.randrange(1, 12)):
                at = rng.randrange(len(text))
                text[at:at + rng.randrange(3)] = rng.choices(letters, k=rng.randrange(4))
            text = "".join(text)
            for decode in (am.decode_m0r, am.decode_breadcrumbs, am.decode_elms):
                for one in decode(text):
                    assert isinstance(one, Marker)
                    assert all(abs(part) <= am.MAX_COORD for part in (one.x, one.z, *(one.end or ())))
