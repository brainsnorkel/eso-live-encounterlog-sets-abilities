"""The check of the installed marker addons against the app's hand-written
tables (scripts/check_addon_markers.py).

Every addon folder here is made up, in a temporary folder, in the shape of
the addon's own: what the readers look a thing up by is the addon's (the
names of its folder, its tables and its sets), and nothing else is. The
paths, the numbers and every line around them are written for these tests."""

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))

import check_addon_markers as check

import addon_markers
import crutch_markers
from addon_markers import BREADCRUMBS, CRUTCH, ELMS, M0R

ELMS_KNOWN = range(1, addon_markers.ELMS_ICONS + 1)
M0R_KNOWN = range(1, addon_markers.M0R_TEXTURES + 1)


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def manifest(version: str | None, *files: str) -> str:
    lines = ["; A made-up manifest", "## Title: Something", "## APIVersion: 101000", "## AddOnVersion: 77"]
    if version is not None:
        lines.append(f"## Version: {version}")
    return "\n".join([*lines, "", *files, "lang/$(language).lua", "Something.xml", ""])


def install_elms(addons: Path, numbers=ELMS_KNOWN, version: str | None = "", table: str | None = None) -> None:
    """An Elms Markers whose table names *numbers*, each by its key."""
    if table is None:
        table = "\n".join(["ElmsMarkers.iconData = { -- made up", *(
            f'    [{number}] = "ElmsMarkers/made/up/{number}.dds",' for number in numbers), "}"])
    write(addons / "ElmsMarkers" / "ElmsMarkers.txt",
          manifest(check.written_for(ELMS) if version == "" else version, "Data.lua"))
    write(addons / "ElmsMarkers" / "Data.lua", f"ElmsMarkers = ElmsMarkers or {{}}\n{table}\nlocal after = 1\n")


def install_m0r(addons: Path, count: int = addon_markers.M0R_TEXTURES, version: str | None = "",
                more: str = "") -> None:
    """An M0R Markers whose list has *count* textures, and *more* lines."""
    table = "\n".join(["MM.builtInTextureList = {", *(
        f'    "M0RMarkers/Made/Up/{number}.dds", -- the next number' for number in range(1, count + 1)), more, "}"])
    write(addons / "M0RMarkers" / "M0RMarkers.addon",
          manifest(check.written_for(M0R) if version == "" else version, "main.lua"))
    write(addons / "M0RMarkers" / "main.lua", f"local MM = M0RMarkers\n{table}\n")


def install_breadcrumbs(addons: Path, version: str = "") -> None:
    """A Breadcrumbs as the addon is: no version in its manifest, and one
    in its Lua."""
    version = version or check.written_for(BREADCRUMBS)
    write(addons / "Breadcrumbs" / "Breadcrumbs.txt", manifest(None, "Breadcrumbs.lua"))
    write(addons / "Breadcrumbs" / "Breadcrumbs.lua",
          f'Breadcrumbs = Breadcrumbs or {{}}\nBreadcrumbs.version = "{version}"\nBreadcrumbs.savedVersion = 1\n')


def crutch_defaults(**changed) -> str:
    """A main/CrutchAlerts.lua whose defaultOptions are DEFAULTS, but for
    the settings given by path with dots as two underscores (None for a
    setting that is gone)."""
    blocks: dict = {}
    for path, value in crutch_markers.DEFAULTS.items():
        value = changed.get(path.replace(".", "__"), value)
        at = blocks
        *folders, last = path.split(".")
        for folder in folders:
            at = at.setdefault(folder, {})
        if value is not None:
            at[last] = value

    def written(table: dict, indent: str) -> list:
        lines = []
        for key, value in table.items():
            if isinstance(value, dict):
                lines += [f"{indent}{key} = {{", *written(value, indent + "    "), f"{indent}}},"]
            else:
                lines.append(f"{indent}{key} = {str(value).lower() if isinstance(value, bool) else value},")
        return lines

    return "\n".join(["local defaultOptions = {", *written(blocks, "    "), "}", "local later = {}", ""])


# The three sets crutch_markers reads from a zone's own file, and the names it
# reads from icons/WorldIcons.lua. Which of those are groups is made up here:
# every third by the alphabet
OF_A_ZONE = (crutch_markers.TRIPLETS_CIRCLE, crutch_markers.BRAND_SPOTS, crutch_markers.EXIT_LABEL)
OF_THE_ICONS = sorted((set(crutch_markers.SETS) | crutch_markers.LEFT_OUT) - set(OF_A_ZONE))
GROUPS = OF_THE_ICONS[::3]
SINGLES = [name for name in OF_THE_ICONS if name not in GROUPS]
EVERY_SET = sorted([*OF_THE_ICONS, *OF_A_ZONE])


def crutch_icons(*more: str, singles: str = "data", groups: str = "iconGroups", without=()) -> str:
    """An icons/WorldIcons.lua with every name of SETS and LEFT_OUT that is
    read from it, at made-up places: SINGLES with an icon each in the table
    *singles*, GROUPS with two icons each in the table *groups*. Then a set
    under each name of *more*, and none under the names of *without*."""
    ones = [f'    ["{name}"] = {{x = {1000 + n}, y = 500, z = {2000 + n}, texture = "CrutchAlerts/made/up.dds", '
            "size = GetSomeSize},"
            for n, name in enumerate([*SINGLES, *more]) if name not in without]
    many = [f'    ["{name}"] = {{size = GetSomeSize, icons = {{[1] = {{x = {3000 + n}, y = 500, z = {4000 + n}, '
            f'texture = "CrutchAlerts/made/up.dds"}}, [2] = {{x = {3100 + n}, y = 500, z = {4100 + n}, text = "A"}}}}}},'
            for n, name in enumerate(GROUPS) if name not in without]
    return "\n".join(["local function GetSomeSize() return 1 end", f"local {singles} = {{", *ones, "}",
                      f"local {groups} = {{", *many, "}", ""])


def crutch_zones(circle: str = "EnableTripletsCircle", spots: str = "BRAND_SPOTS",
                 label: str = "CreateSpaceLabel", healths=None) -> dict:
    """The three zone files crutch_markers reads a set from, by the path the
    manifest lists each under: the function, the table and the call it looks
    for under the names given, and made-up numbers in them. And one with the
    boss healths the addon tells hard mode by: *healths* by zone, those of
    HARD_MODE_HEALTH when None."""
    healths = crutch_markers.HARD_MODE_HEALTH if healths is None else healths
    return {
        "zones/trials/Bosses.lua": "\n".join([
            "local function IsHardMode(most)", *(
                f"    if most == {health} then return true end -- of zone {zone}" for zone, health in healths.items()),
            "end", ""]),
        "zones/trials/HallsOfFabrication.lua": "\n".join([
            f"local function {circle}(x, y, z, radius)", "    x = x or 5000", "    y = y or 500", "    z = z or 6000",
            "    radius = radius or 5", "    return x, y, z, radius", "end", ""]),
        "zones/trials/dreadsailreef/DreadsailReef.lua": "\n".join([
            f"local {spots} = {{", "    [1] = {x = 7000, y = 500, z = 8000},", "    [2] = {x = 7100, y = 500, z = 8100},",
            "}", ""]),
        "zones/trials/osseincage/Twins.lua": "\n".join([
            "local function ShowTheWord()", f'    Crutch.Drawing.{label}("Out", 9000, 600, 9500, 40)', "end", ""]),
    }


def install_crutch(addons: Path, version: str = "", icons: str | None = None, defaults: str | None = None,
                   zones: dict | None = None, listed=None) -> None:
    """A Crutch Alerts with every set crutch_markers knows, but for what is
    given: the text of its icons, of its defaults, its zone files by path,
    and the zone files its manifest lists (all of them when None)."""
    zones = crutch_zones() if zones is None else zones
    write(addons / "CrutchAlerts" / "CrutchAlerts.addon",
          manifest(version or check.written_for(CRUTCH), "main/CrutchAlerts.lua", "icons/WorldIcons.lua",
                   *(zones if listed is None else listed)))
    write(addons / "CrutchAlerts" / "icons" / "WorldIcons.lua", crutch_icons() if icons is None else icons)
    write(addons / "CrutchAlerts" / "main" / "CrutchAlerts.lua", crutch_defaults() if defaults is None else defaults)
    for path, text in zones.items():
        write(addons / "CrutchAlerts" / path, text)


def install_all(addons: Path) -> Path:
    install_elms(addons)
    install_m0r(addons)
    install_breadcrumbs(addons)
    install_crutch(addons)
    return addons


def text_of(addons: Path) -> tuple:
    lines, status = check.report(addons)
    return "\n".join(lines), status


def missing(addons: Path) -> list:
    """The sets crutch_markers knows that it did not read from the addon in
    *addons*, as the check asks for them (crutch_markers.missing_sets)."""
    return list(crutch_markers.missing_sets(addon_markers.Places(addons, None)))


# ------------------------------------------------------------- the versions --

def test_every_reader_names_the_version_it_was_written_for():
    """The check compares with what the docstrings say: each must say."""
    assert set(check.READERS) == set(addon_markers.SOURCES) == set(addon_markers.ADDON_FOLDERS)
    for source in addon_markers.SOURCES:
        assert re.fullmatch(r"[0-9]+(\.[0-9]+)+", check.written_for(source)), source
    assert set(check.TABLES) == {ELMS, M0R}
    assert check.TABLES[ELMS][0] == addon_markers.ELMS_ICONS and check.TABLES[M0R][0] == addon_markers.M0R_TEXTURES


def test_the_version_is_the_manifests(tmp_path):
    folder = tmp_path / "Thing"
    assert check.installed_version(folder) is None                      # nothing there
    write(folder / "Thing.lua", 'Thing.version = "9.9"\n')
    assert check.installed_version(folder) is None                      # no manifest: the game loads nothing
    write(folder / "Thing.txt", "\ufeff" + manifest("1.2.3", "Thing.lua"))
    assert check.installed_version(folder) == ("1.2.3", "manifest")
    write(folder / "Thing.addon", manifest("2.0 beta", "Thing.lua"))     # the game takes the .addon first
    assert check.installed_version(folder) == ("2.0 beta", "manifest")


def test_without_one_there_the_version_is_the_first_in_the_listed_lua(tmp_path):
    folder = tmp_path / "Thing"
    write(folder / "Thing.txt", manifest(None, "one.lua", r"more\Two.lua", "../Elsewhere/three.lua"))
    assert check.installed_version(folder) == ("", "")                  # AddOnVersion is no version
    write(folder / "unlisted.lua", 'Thing.version = "0.1"\n')
    write(tmp_path / "Elsewhere" / "three.lua", 'Thing.version = "0.2"\n')
    assert check.installed_version(folder) == ("", "")                  # not listed, and not in the folder
    write(folder / "more" / "Two.lua", 'local t = {\n    name = "Thing",\n    version = "3.1.0",\n}\n')
    assert check.installed_version(folder) == ("3.1.0", "Lua")
    write(folder / "one.lua", '-- version = "0.3"\nThing.savedVersion = 4\nThing.version = "1.11"\n')
    assert check.installed_version(folder) == ("1.11", "Lua")           # the first file that names one


def test_all_as_the_tables_have_it_is_no_failure(tmp_path):
    text, status = text_of(install_all(tmp_path / "AddOns"))
    assert status == 0, text
    assert "<-- unknown" not in text and text.endswith("nothing unknown in the 4 installed")
    assert f"Elms Markers {check.written_for(ELMS)}: the version addon_markers.decode_elms was written for" in text
    assert f"M0R Markers {check.written_for(M0R)}: the version addon_markers.decode_m0r was written for" in text
    assert (f"Breadcrumbs {check.written_for(BREADCRUMBS)}, from its Lua (the manifest names none): the version "
            "addon_markers.decode_breadcrumbs was written for") in text
    assert f"Crutch Alerts {check.written_for(CRUTCH)}: the version crutch_markers was written for" in text
    assert "its table names the 71 icon numbers the app knows, 1 to 71, and no other" in text
    assert "its table names the 21 texture numbers the app knows, 1 to 21, and no other" in text
    assert f"no set without a rule: SETS has {len(crutch_markers.SETS)}" in text
    assert "  every one of those sets was read from the addon\n" in text
    assert "  the 2 boss healths of crutch_markers.HARD_MODE_HEALTH are in its files\n" in text
    assert f"the {len(crutch_markers.DEFAULTS)} defaults of crutch_markers.DEFAULTS are the addon's" in text
    assert re.search(r"  [0-9]+ places in [1-9] of the [0-9]+ zones the rules name", text)


def test_an_addon_that_is_not_installed_is_said_and_is_no_failure(tmp_path):
    addons = tmp_path / "AddOns"
    install_elms(addons)
    write(addons / "M0RMarkers-old" / "M0RMarkers.addon", manifest("0.1"))       # a copy under another name
    text, status = text_of(addons)
    assert status == 0 and text.endswith("nothing unknown in the 1 installed")
    for name, reader in (("M0R Markers", "addon_markers.decode_m0r"), ("Breadcrumbs", "addon_markers.decode_"),
                         ("Crutch Alerts", "crutch_markers")):
        assert f"{name}: not installed, not checked ({reader}" in text


def test_no_addon_at_all_is_a_failure(tmp_path):
    (tmp_path / "AddOns" / "SomethingElse").mkdir(parents=True)
    text, status = text_of(tmp_path / "AddOns")
    assert status == 1 and text.endswith("none of the four addons is installed in this folder: nothing was checked")


def test_another_version_is_unknown(tmp_path):
    addons = tmp_path / "AddOns"
    install_elms(addons, version="9.0.0")
    install_breadcrumbs(addons, version="9.1")
    text, status = text_of(addons)
    assert status == 1 and text.endswith("2 unknown: the lines marked")
    assert (f"Elms Markers 9.0.0: addon_markers.decode_elms was written for {check.written_for(ELMS)}. Look at "
            "ELMS_ICONS and _ELMS_LOOKS, what each picture shows, then name the new version in the docstring"
            "   <-- unknown") in text
    assert "Breadcrumbs 9.1, from its Lua (the manifest names none): addon_markers.decode_breadcrumbs was" in text
    # The table is as the app knows it, and said to be
    assert "  its table names the 71 icon numbers the app knows, 1 to 71, and no other\n" in text


def test_an_addon_that_names_no_version_is_unknown(tmp_path):
    addons = tmp_path / "AddOns"
    install_m0r(addons, version=None)
    text, status = text_of(addons)
    assert status == 1
    assert "M0R Markers: installed, and neither its manifest nor its Lua names a version; addon_markers." in text


# ---------------------------------------------------- the numbers of a table --

def test_the_numbers_a_table_names_are_read_through_the_apps_decoders(tmp_path):
    install_elms(tmp_path / "a")
    assert check.named_numbers(ELMS, tmp_path / "a") == set(ELMS_KNOWN)
    install_m0r(tmp_path / "a")
    assert check.named_numbers(M0R, tmp_path / "a") == set(M0R_KNOWN)
    # Past what the app knows, as far as a key is read, and in both ways of writing an entry
    install_elms(tmp_path / "b", [*ELMS_KNOWN, 72, 73, 80, 4001, 9999])
    assert check.named_numbers(ELMS, tmp_path / "b") == {*ELMS_KNOWN, 72, 73, 80, 4001, 9999}
    install_m0r(tmp_path / "b", 23, more='    [4000] = "M0RMarkers/Made/Up/far.dds",\n    [9999] = "Other/far.dds",')
    assert check.named_numbers(M0R, tmp_path / "b") == {*M0R_KNOWN, 22, 23, 4000, 9999}
    # A number past the app's whose path leaves the AddOns folder: no marker carries
    # such a picture, and the number is the table's all the same. One of the app's
    # numbers with such a path has no picture there
    install_elms(tmp_path / "d", table="\n".join([
        "ElmsMarkers.iconData = {", *(f'    [{number}] = "ElmsMarkers/made/up/{number}.dds",' for number in range(2, 72)),
        '    [1] = "../Elsewhere/one.dds",', '    [72] = "../Elsewhere/new.dds",', "}"]))
    assert check.named_numbers(ELMS, tmp_path / "d") == set(range(2, 73))
    install_m0r(tmp_path / "d", 21, more='    [22] = "../Elsewhere/new.dds",')
    assert check.named_numbers(M0R, tmp_path / "d") == {*M0R_KNOWN, 22}
    # No addon, and no table in it
    assert check.named_numbers(ELMS, tmp_path / "none") == set()
    assert check.named_numbers(M0R, tmp_path / "none") == set()
    install_elms(tmp_path / "c", table="ElmsMarkers.icons = {\n}")
    assert check.named_numbers(ELMS, tmp_path / "c") == set()


def test_the_strings_asked_with_fit_the_decoders():
    """One string holds CHUNK markers: no more than a decoder reads."""
    assert check.CHUNK <= addon_markers.MAX_MARKERS
    assert check.CHUNK * len(f"/1//{check.HIGHEST},0,0,{check.HIGHEST}/") < addon_markers.MAX_STRING
    assert check.CHUNK * len(f"^{check.HIGHEST}:{check.CHUNK};{check.CHUNK:x}:0:0:,") < addon_markers.MAX_STRING


def test_an_icon_number_past_the_apps_is_listed(tmp_path):
    addons = tmp_path / "AddOns"
    install_elms(addons, [*ELMS_KNOWN, 72, 73, 74, 80, 1500])
    text, status = text_of(addons)
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert ("  icon numbers past addon_markers.ELMS_ICONS (71) in its table, 5: 72 to 74, 80, 1500. The replay draws "
            "the addon's picture for such a marker, or a plain circle when that cannot be read   <-- unknown") in text


def test_an_icon_number_the_table_names_no_more_is_listed(tmp_path):
    addons = tmp_path / "AddOns"
    install_elms(addons, [number for number in ELMS_KNOWN if number not in (5, 6, 40)])
    text, status = text_of(addons)
    assert status == 1
    assert ("  icon numbers of the 71 the app knows that are not in its table, or have no picture there, 3: "
            "5 to 6, 40   <-- unknown") in text


def test_a_table_that_is_not_found_is_unknown(tmp_path):
    addons = tmp_path / "AddOns"
    install_elms(addons, table="ElmsMarkers.pictures = {\n    [1] = \"ElmsMarkers/made/up/1.dds\",\n}")
    install_m0r(addons, count=0)
    text, status = text_of(addons)
    assert status == 1 and text.endswith("2 unknown: the lines marked")
    assert "  its table of icons was not read: ElmsMarkers.iconData is not in its Lua as addon_markers" in text
    assert "  its table of textures was not read: MM.builtInTextureList is not in its Lua as addon_markers" in text


def test_a_texture_number_past_the_apps_is_listed(tmp_path):
    addons = tmp_path / "AddOns"
    install_m0r(addons, 22)
    text, status = text_of(addons)
    assert status == 1
    assert "  texture numbers past addon_markers.M0R_TEXTURES (21) in its table, 1: 22. The replay draws" in text
    install_m0r(tmp_path / "fewer", 19)
    text, status = text_of(tmp_path / "fewer")
    assert status == 1 and "that are not in its table, or have no picture there, 2: 20 to 21" in text


def test_many_numbers_are_cut_short():
    assert check._spans([3, 1, 2, 7]) == "1 to 3, 7"
    assert check._spans(range(1, 200, 2)).endswith(f"{2 * check.LISTED - 1} and {100 - check.LISTED} more")


# ------------------------------------------------------------- Crutch Alerts --

def test_a_set_with_no_rule_is_listed(tmp_path):
    addons = tmp_path / "AddOns"
    install_crutch(addons, icons=crutch_icons("MadeUpThing1", "MadeUpGroup"))
    text, status = text_of(addons)
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert ("  sets with no rule in crutch_markers.SETS, which the replay does not show, 2: MadeUpThing1, MadeUpGroup"
            "   <-- unknown") in text
    assert "defaults of crutch_markers.DEFAULTS are the addon's" in text


def test_a_boss_health_that_is_another_now_is_listed(tmp_path):
    """As after a patch that changed the boss: the addon's new version has
    the new number, and the replay would take no fight for hard mode."""
    addons = tmp_path / "AddOns"
    zone, health = min(crutch_markers.HARD_MODE_HEALTH.items())
    install_crutch(addons, zones=crutch_zones(healths={**crutch_markers.HARD_MODE_HEALTH, zone: health + 1_000}))
    text, status = text_of(addons)
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert ("  boss healths of crutch_markers.HARD_MODE_HEALTH that none of its files has, by which the replay knows "
            f"hard mode, 1: zone {zone}'s {health:,}. Look at what the zone's file compares the first boss's health "
            "with   <-- unknown") in text
    assert "defaults of crutch_markers.DEFAULTS are the addon's" in text     # the rest is still looked at


def test_a_default_that_is_another_is_listed(tmp_path):
    addons = tmp_path / "AddOns"
    path, mine = next((path, value) for path, value in crutch_markers.DEFAULTS.items()
                      if isinstance(value, bool))
    size, wide = next((path, value) for path, value in crutch_markers.DEFAULTS.items()
                      if type(value) is int)
    gone = next(other for other in crutch_markers.DEFAULTS if other not in (path, size))
    install_crutch(addons, defaults=crutch_defaults(**{path.replace(".", "__"): not mine,
                                                       size.replace(".", "__"): wide + 25,
                                                       gone.replace(".", "__"): None}))
    text, status = text_of(addons)
    assert status == 1 and text.endswith("3 unknown: the lines marked")
    assert (f"  the default of {path} is {str(not mine).lower()}, and crutch_markers.DEFAULTS has "
            f"{str(mine).lower()}   <-- unknown") in text
    assert f"  the default of {size} is {wide + 25}, and crutch_markers.DEFAULTS has {wide}" in text
    assert f"  the default of {gone} is gone, and crutch_markers.DEFAULTS has " in text
    assert "no set without a rule" in text


@pytest.mark.parametrize("defaults", ["local otherOptions = {\n    a = 1,\n}\n", "", "local defaultOptions = {"])
def test_defaults_that_are_not_found_are_unknown(tmp_path, defaults):
    """crutch_markers.changed_defaults gives none for such a file, which
    would read as "all agree"."""
    addons = tmp_path / "AddOns"
    install_crutch(addons, defaults=defaults)
    assert crutch_markers.changed_defaults(addon_markers.Places(addons, None)) == {}
    text, status = text_of(addons)
    assert status == 1
    assert "  its defaults were not found: no table defaultOptions in the CrutchAlerts.lua its manifest lists" in text


def test_tables_of_places_that_do_not_read_are_unknown(tmp_path):
    addons = tmp_path / "AddOns"
    install_crutch(addons, icons="local data = 5\nlocal iconGroups = nil\n")
    text, status = text_of(addons)
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert "  its tables of places were not read: icons/WorldIcons.lua is not listed in its manifest, or" in text
    assert "no set without a rule" not in text       # nothing is said of what was not read
    assert "read from the addon" not in text
    assert missing(addons) == EVERY_SET   # asked alone, none of them was read
    assert missing(tmp_path / "nowhere") == EVERY_SET


def test_the_made_up_addon_has_every_set_the_module_knows(tmp_path):
    """The fixture holds a set under each of the 79 names, in both tables of
    the icons and in the three zone files: else a test below that takes one
    away would show nothing."""
    assert len(EVERY_SET) == len(crutch_markers.SETS) + len(crutch_markers.LEFT_OUT)
    assert len(GROUPS) > 20 and len(SINGLES) > 40
    addons = tmp_path / "AddOns"
    install_crutch(addons)
    book = dict(crutch_markers._book(addons).value)
    assert sorted(book) == EVERY_SET
    assert all(len(book[name]) == 2 for name in (*GROUPS, crutch_markers.BRAND_SPOTS))
    assert all(len(book[name]) == 1 for name in (*SINGLES, crutch_markers.TRIPLETS_CIRCLE, crutch_markers.EXIT_LABEL))
    assert missing(addons) == []


@pytest.mark.parametrize("renamed, lost", [({"singles": "places"}, SINGLES), ({"groups": "groupsOfIcons"}, GROUPS)])
def test_a_table_of_the_icons_under_another_name_is_listed(tmp_path, renamed, lost):
    """crutch_markers takes a table it does not find for an empty one, and
    the other still reads: unknown_sets has nothing to say, and every set of
    the table that is not found is gone from the replay."""
    addons = tmp_path / "AddOns"
    install_crutch(addons, icons=crutch_icons(**renamed))
    assert crutch_markers.unknown_sets(addon_markers.Places(addons, None)) == ()
    assert missing(addons) == lost
    text, status = text_of(addons)
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert "no set without a rule" in text and "every one of those sets" not in text
    assert ("  sets of SETS and LEFT_OUT that were not read from the addon, which the replay shows no more, "
            f"{len(lost)}: {', '.join(lost[:check.LISTED])} and {len(lost) - check.LISTED} more. The addon has dropped "
            "them, or the table or the function they are read from has another name   <-- unknown") in text


@pytest.mark.parametrize("renamed, lost", [
    ({"circle": "EnableTheCircle"}, crutch_markers.TRIPLETS_CIRCLE),
    ({"spots": "SPOTS_OF_BRANDS"}, crutch_markers.BRAND_SPOTS),
    ({"label": "CreateLabelInSpace"}, crutch_markers.EXIT_LABEL)])
def test_a_set_of_a_zone_file_that_reads_no_more_is_listed(tmp_path, renamed, lost):
    addons = tmp_path / "AddOns"
    install_crutch(addons, zones=crutch_zones(**renamed))
    assert missing(addons) == [lost]
    text, status = text_of(addons)
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert f"which the replay shows no more, 1: {lost}. The addon has dropped them, or the table or the " in text


def test_a_zone_file_the_manifest_lists_no_more_is_listed(tmp_path):
    addons = tmp_path / "AddOns"
    zones = crutch_zones()
    install_crutch(addons, zones=zones, listed=[path for path in zones if not path.endswith("Twins.lua")])
    assert missing(addons) == [crutch_markers.EXIT_LABEL]
    assert text_of(addons)[1] == 1


def test_sets_the_addon_has_dropped_are_listed(tmp_path):
    """A single one, a group, one of LEFT_OUT, and one that is there with
    nothing in it that reads as an icon."""
    addons = tmp_path / "AddOns"
    never_shown = min(crutch_markers.LEFT_OUT)
    no_place = next(name for name in SINGLES if name not in crutch_markers.LEFT_OUT and name != SINGLES[0])
    icons = crutch_icons(without=(SINGLES[0], GROUPS[0], never_shown))
    assert f'["{no_place}"] = {{x = ' in icons
    install_crutch(addons, icons=icons.replace(f'["{no_place}"] = {{x = ', f'["{no_place}"] = {{east = '))
    lost = sorted({SINGLES[0], GROUPS[0], never_shown, no_place})
    assert len(lost) == 4 and missing(addons) == lost
    text, status = text_of(addons)
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert f"which the replay shows no more, 4: {', '.join(lost)}. The addon has dropped them, or " in text
    assert "defaults of crutch_markers.DEFAULTS are the addon's" in text     # the rest is still looked at


def test_the_sets_not_read_are_asked_of_crutch_markers(tmp_path, monkeypatch):
    """The check has no reading of the addon of its own, and reaches for
    nothing the module keeps to itself: its line is what the module's
    missing_sets says, for the folders it was asked about."""
    addons = tmp_path / "AddOns"
    install_crutch(addons)
    assert text_of(addons)[1] == 0
    assert not hasattr(check, "missing_sets")
    source = Path(check.__file__).read_text(encoding="utf-8")
    assert "crutch_markers.missing_sets(" in source
    assert not re.search(r"\b(?:crutch_markers|addon_markers)\._(?!_)", source)
    asked = []

    def said(places):
        asked.append(places)
        return ("MadeUpOne", "MadeUpTwo")

    monkeypatch.setattr(crutch_markers, "missing_sets", said)
    text, status = text_of(addons)
    assert asked == [addon_markers.Places(addons, None)]
    assert status == 1 and text.endswith("1 unknown: the lines marked")
    assert ("  sets of SETS and LEFT_OUT that were not read from the addon, which the replay shows no more, "
            "2: MadeUpOne, MadeUpTwo. The addon has dropped them, or the table or the function they are read from "
            "has another name   <-- unknown") in text
    monkeypatch.setattr(crutch_markers, "missing_sets", lambda places: ())
    text, status = text_of(addons)
    assert status == 0 and "  every one of those sets was read from the addon\n" in text


# ---------------------------------------------------------------- the command --

def snapshot(folder: Path) -> list:
    return sorted((str(path), path.stat().st_size, path.stat().st_mtime_ns) for path in folder.rglob("*"))


def test_the_command_reads_the_folder_named_and_writes_nothing(tmp_path, capsys):
    addons = install_all(tmp_path / "live" / "AddOns")
    (tmp_path / "live" / "SavedVariables").mkdir()
    before = snapshot(tmp_path)
    assert check.main(["--addons", str(addons)]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"AddOns folder: {addons}\nElms Markers ") and "nothing unknown in the 4 installed" in out
    assert check.main(["--addons", str(tmp_path / "live")]) == 0             # the folder above, as Settings takes it
    assert f"AddOns folder: {addons}\n" in capsys.readouterr().out
    assert snapshot(tmp_path) == before
    install_m0r(addons, 25)
    assert check.main(["--addons", str(addons)]) == 1
    assert "22 to 25" in capsys.readouterr().out


def test_the_command_stops_without_a_folder(tmp_path):
    with pytest.raises(SystemExit, match="No AddOns folder at "):
        check.main(["--addons", str(tmp_path / "nowhere")])


def test_with_no_folder_named_it_is_found_as_the_app_finds_it(tmp_path, monkeypatch, capsys):
    """By the app's settings, its log and the Documents folder, none of
    them the maintainer's here."""
    import platformdirs

    import app_config
    import app_startup

    settings = {"addons.dir": ""}
    monkeypatch.setattr(app_config, "AppConfig", lambda: settings)
    monkeypatch.setattr(app_startup, "resolve_log_path", lambda config: tmp_path / "live" / "Logs" / "Encounter.log")
    monkeypatch.setattr(platformdirs, "user_documents_dir", lambda: str(tmp_path / "Documents"))
    with pytest.raises(SystemExit, match="No AddOns folder: name it with --addons"):
        check.main([])
    beside_log = tmp_path / "live" / "AddOns"
    install_elms(beside_log)
    assert check.find_addons(None) == beside_log
    assert check.main([]) == 0
    assert f"AddOns folder: {beside_log}\n" in capsys.readouterr().out
    in_documents = tmp_path / "Documents" / "Elder Scrolls Online" / "live" / "AddOns"
    install_m0r(in_documents)
    assert check.find_addons(None) == beside_log                             # the first that holds markers
    settings["addons.dir"] = str(in_documents)
    assert check.find_addons(None) == in_documents                           # the one chosen, and no other
