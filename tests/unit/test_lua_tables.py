"""The reader of the tables the game writes into SavedVariables files
(lua_tables): what it takes, what it refuses, and its limits. Every file
here is made up in the shape of the real ones."""

import builtins
import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))

import lua_tables
from lua_tables import LuaFileError, LuaTableError, array, parse

# A file as the game writes one: CRLF, four spaces a level, a table's brace
# on the line after its key, a comma after every value, and a list out of
# order with a hole in it
SAVED = (
    'MadeUpSavedVariables =\r\n'
    '{\r\n'
    '    ["Default"] = \r\n'
    '    {\r\n'
    '        ["@someone"] = \r\n'
    '        {\r\n'
    '            ["8796093000000001"] = \r\n'
    '            {\r\n'
    '                ["version"] = 7,\r\n'
    '                ["scale"] = 0.5000000000,\r\n'
    '                ["enabled"] = true,\r\n'
    '                ["locked"] = false,\r\n'
    '                ["$LastCharacterName"] = "A Character",\r\n'
    '                ["note"] = "",\r\n'
    '                ["positions"] = \r\n'
    '                {\r\n'
    '                    [1196] = \r\n'
    '                    {\r\n'
    '                        [3] = \r\n'
    '                        {\r\n'
    '                            [4] = 13,\r\n'
    '                            [1] = 50000,\r\n'
    '                            [2] = 20000,\r\n'
    '                            [3] = -60000,\r\n'
    '                        },\r\n'
    '                        [1] = \r\n'
    '                        {\r\n'
    '                            [4] = 1,\r\n'
    '                            [1] = 51250,\r\n'
    '                            [2] = 20010,\r\n'
    '                            [3] = 61500,\r\n'
    '                        },\r\n'
    '                    },\r\n'
    '                    [1263] = \r\n'
    '                    {\r\n'
    '                    },\r\n'
    '                },\r\n'
    '            },\r\n'
    '        },\r\n'
    '    },\r\n'
    '}\r\n'
)


def test_a_file_in_the_games_shape_is_read_as_dicts():
    character = parse(SAVED)["MadeUpSavedVariables"]["Default"]["@someone"]["8796093000000001"]
    assert character["version"] == 7 and type(character["version"]) is int
    assert character["scale"] == 0.5 and type(character["scale"]) is float
    assert character["enabled"] is True and character["locked"] is False
    assert character["$LastCharacterName"] == "A Character" and character["note"] == ""
    assert character["positions"] == {
        1196: {3: {4: 13, 1: 50000, 2: 20000, 3: -60000}, 1: {4: 1, 1: 51250, 2: 20010, 3: 61500}},
        1263: {},
    }


def test_a_list_is_a_dict_from_1_and_array_puts_it_in_order():
    """The game writes a list in hash order and with holes: array() gives
    its items by their numbers."""
    zone = parse(SAVED)["MadeUpSavedVariables"]["Default"]["@someone"]["8796093000000001"]["positions"][1196]
    assert list(zone) == [3, 1]
    assert [marker[4] for marker in array(zone)] == [1, 13]
    assert parse('A = {"a", "b", "c"}')["A"] == {1: "a", 2: "b", 3: "c"}
    assert array({2: "b", "name": "x", 1: "a", 2.5: "no", 10: "j"}) == ["a", "b", "j"]
    assert array("no table") == [] and array(None) == [] and array({}) == []


def test_keys_of_every_kind_the_game_and_an_addon_write():
    table = parse('A = { ["a b"] = 1, [12] = 2, [-3] = 3, name = 4, [1.5] = 5, [7.0] = 6,'
                  ' [ "spaced" ] = 7, [0x10] = 8, "first", "second", [""] = 9 }')["A"]
    assert table == {"a b": 1, 12: 2, -3: 3, "name": 4, 1.5: 5, 7: 6, "spaced": 7, 16: 8,
                     1: "first", 2: "second", "": 9}
    # Lua has one kind of number: [7.0] is the key 7, which array() counts
    assert [type(key) for key in table if key == 7] == [int]


def test_the_number_1_and_the_text_1_are_two_keys():
    """As in Lua, where t[1] and t["1"] are two fields."""
    assert parse('A = { [1] = "n", ["1"] = "s" }') == {"A": {1: "n", "1": "s"}}
    assert parse('A = { ["1"] = "s", "n" }') == {"A": {"1": "s", 1: "n"}}


def test_a_later_value_for_a_key_replaces_an_earlier_one():
    assert parse('A = { ["k"] = 1, ["k"] = 2 }\nA = { ["k"] = 3 }') == {"A": {"k": 3}}


def test_nil_is_left_out_and_still_counts_in_a_list():
    assert parse('A = { ["gone"] = nil, "a", nil, "c" }\nB = nil') == {"A": {1: "a", 3: "c"}}


@pytest.mark.parametrize(("lua", "value"), [
    ("0", 0), ("-12", -12), ("3.25", 3.25), ("-0.5", -0.5), (".5", 0.5), ("5.", 5.0),
    ("1e3", 1000.0), ("-2.5E-2", -0.025), ("314.16e-2", 3.1416), ("0x1F", 31), ("-0xff", -255),
    ("0.6000000238", 0.6000000238), ("123456789012345678", 123456789012345678),
    ("12345678901234567890", 1.2345678901234567e19),
])
def test_numbers(lua, value):
    read = parse(f"A = {lua}")["A"]
    assert read == value and type(read) is type(value)


@pytest.mark.parametrize("lua", ["inf", "-inf", "nan", "-nan(ind)", "1.#INF", "1e999", "-1e999",
                                 "9" * 400, "0x" + "f" * 17, "1.2.3", "12abc", "1e", "- 5", "+5", "0x"])
def test_a_number_that_is_not_finite_or_is_no_number_is_refused(lua):
    with pytest.raises(LuaTableError):
        parse(f"A = {{ [1] = {lua} }}")


@pytest.mark.parametrize("digits", ["9" * 20_000, "9" * 20_000 + "." + "9" * 20_000, "-" + "9" * 20_000],
                         ids=["digits", "digits after a point", "a minus first"])
@pytest.mark.parametrize("lua", ["A = {}x", "A = {{ {}x }}", "A = {{ [{}x] = 1 }}"],
                         ids=["a value", "an item", "a key"])
def test_a_long_run_of_digits_before_a_letter_is_refused_at_once(lua, digits):
    """The pattern for a number once shared such a run out between its two
    parts in every way: each of these took 5.6 s or more, and takes a
    thousandth of a second now."""
    started = time.perf_counter()
    with pytest.raises(LuaTableError):
        parse(lua.format(digits))
    assert time.perf_counter() - started < 1.0


@pytest.mark.parametrize(("lua", "text"), [
    (r'"plain"', "plain"),
    (r'"a \"quoted\" word"', 'a "quoted" word'),
    (r'"back\\slash"', "back\\slash"),
    (r'"line\nnext\ttab\rreturn"', "line\nnext\ttab\rreturn"),
    (r'"\65\066\0679"', "ABC9"),
    (r'"caf\195\169"', "café"),
    (r'"\238\128\128"', "\ue000"),
    ('"raw café \ue001"', "raw café \ue001"),
    (r"'single \'quoted\' \"too\"'", "single 'quoted' \"too\""),
    ('"continued\\\nline"', "continued\nline"),
    ('"continued\\\r\nline"', "continued\nline"),
    (r'"\q is q"', "q is q"),
    (r'"\a\b\f\v"', "\a\b\f\v"),
    (r'"{ [1] = 2, -- no comment"', "{ [1] = 2, -- no comment"),
])
def test_strings_take_luas_escapes(lua, text):
    assert parse(f"A = {{ [1] = {lua}, [{lua}] = 1 }}")["A"] == {1: text, text: 1}


@pytest.mark.parametrize("lua", [r'"\256"', '"no end', '"a line\nbreak"', "'no end", r'"ends in a slash\"'])
def test_a_string_that_is_no_string_is_refused(lua):
    with pytest.raises(LuaTableError):
        parse(f"A = {{ [1] = {lua} }}\n")


def test_bytes_that_are_no_utf8_are_replaced_not_refused(tmp_path):
    path = tmp_path / "Saved.lua"
    path.write_bytes(b'\xef\xbb\xbfA = { ["name"] = "caf\xe9", ["ok"] = "\\255" }\r\n')
    assert lua_tables.read(path) == {"A": {"name": "caf\ufffd", "ok": "\ufffd"}}


def test_comments_of_both_kinds_are_stepped_over():
    text = ('-- a line before\nA = -- after the equals\n{ --[[ a long one\n over lines ]] ["k"] --[==[ ]] ]==] = 1,\n'
            '  name -- between a name and its equals\n = 2, -- { "not read" }\n}\n--[[ the end ]]')
    assert parse(text) == {"A": {"k": 1, "name": 2}}
    assert parse("A = 1 -- no line end") == {"A": 1}


@pytest.mark.parametrize("lua", [
    "A = function() end",
    "A = { [1] = function() return 1 end }",
    "A = { [1] = os.exit() }",
    "A = { [1] = print }",
    "A = { [1] = other }",
    'A = { [1] = "a" .. "b" }',
    "A = { [1] = 1 + 1 }",
    "A = { [1] = #B }",
    "A = { [1] = [[a long string]] }",
    "A = { [1] = [==[a long string]==] }",
    "A = { [true] = 1 }",
    "A = { [false] = 1 }",
    "A = { [nil] = 1 }",
    "A = { [{}] = 1 }",
    "A = { [1] 2 }",
    "A = { [1 = 2 }",
    "A = { [1] = 2 [2] = 3 }",
    "A = { , }",
    "A = { [1] = }",
    "A = { } }",
    "A = }",
    "A = ",
    "A",
    "A = { [1] = 2,",
    "A = { [1] = ",
    'A = { ["positions"] = \r\n    {\r\n        [1196] = \r\n',
    "A.b = { }",
    'A["b"] = { }',
    "local A = { }",
    "return { }",
    "{ }",
    "1 = 2",
    "true = 1",
    "A = { nil = 1 }",
    "A = { function = 1 }",
    "A == 1",
    "A = { [1] == 2 }",
    "A = 1 B",
    "A = { [1] = 1 } --[[ never closed",
    "A = \x00",
    "\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR",
    "A = { [1] = 1 } \x01",
])
def test_anything_the_game_does_not_write_is_refused(lua):
    with pytest.raises(LuaTableError):
        parse(lua)


def test_what_is_refused_names_a_line_and_quotes_nothing():
    """The file holds people's names: none may reach a log by an error."""
    with pytest.raises(LuaTableError) as refused:
        parse('A =\n{\n    ["@someone"] = "A Character" oops\n}')
    assert "line 3" in str(refused.value)
    assert "someone" not in str(refused.value) and "Character" not in str(refused.value)
    assert isinstance(refused.value, ValueError)


def test_a_table_too_deep_is_refused_without_the_reader_going_deep():
    """One loop, no call into itself: 10,000 tables inside each other are
    refused at the limit and are no RecursionError."""
    assert parse("A = " + "{" * lua_tables.MAX_DEPTH + "}" * lua_tables.MAX_DEPTH)
    with pytest.raises(LuaTableError, match="deep"):
        parse("A = " + "{" * (lua_tables.MAX_DEPTH + 1) + "}" * (lua_tables.MAX_DEPTH + 1))
    with pytest.raises(LuaTableError, match="deep"):
        parse("A = " + "{" * 10_000 + "}" * 10_000)
    with pytest.raises(LuaTableError, match="deep"):
        parse("A = " + '{ ["k"] = ' * 10_000)
    assert parse("A = {{{1}}}", max_depth=3) == {"A": {1: {1: {1: 1}}}}
    with pytest.raises(LuaTableError):
        parse("A = {{{1}}}", max_depth=2)


def test_more_values_than_the_limit_are_refused():
    assert parse("A = {1, 2, 3}", max_items=4)
    with pytest.raises(LuaTableError, match="values"):
        parse("A = {1, 2, 3, 4}", max_items=4)
    with pytest.raises(LuaTableError, match="values"):
        parse("A = {" + "1," * (lua_tables.MAX_ITEMS + 1) + "}")


def test_only_one_named_table_is_read_and_the_others_are_stepped_over():
    text = ('First = { ["a"] = "}", [2] = \'{\', -- {\n [3] = { 1, 2 } }\n'
            'Wanted = { ["k"] = { 1 } }\n'
            'Last = { [1] = function() end }')
    assert parse(text, "Wanted") == {"Wanted": {"k": {1: 1}}}
    assert parse(text, "First") == {"First": {"a": "}", 2: "{", 3: {1: 1, 2: 2}}}
    assert parse(text, "Missing") == {}
    with pytest.raises(LuaTableError):
        parse(text)  # the whole text has a function in it
    with pytest.raises(LuaTableError):
        parse(text, "Last")


def test_only_stops_at_the_end_of_the_named_one():
    assert parse('A = { 1 }\nthis is no Lua at all {{{', "A") == {"A": {1: 1}}
    assert parse('N = 5 rubbish(', "N") == {"N": 5}
    assert parse('S = "text" B = {', "S") == {"S": "text"}


def test_only_steps_over_values_of_every_kind():
    text = 'A = 1\nB = "two"\nC = true\nD = -4.5\nE = \'f}ve\'\nF = nil\nG -- named late\n = { 7 }\nWanted = { 8 }'
    assert parse(text, "Wanted") == {"Wanted": {1: 8}}
    assert parse(text, "G") == {"G": {1: 7}}


@pytest.mark.parametrize("lua", [
    "Other = { [1] = [[long]] }\nWanted = { }",
    "Other = { [1] = 1\nWanted = { }",
    'Other = { [1] = "no end\nWanted = { }',
    "Other = function() end\nWanted = { }",
    "Other = \nWanted = { }",
    "Other = { --[[ never closed }\nWanted = { }",
])
def test_a_table_stepped_over_must_still_end(lua):
    with pytest.raises(LuaTableError):
        parse(lua, "Wanted")


# ------------------------------------------------------------- files --

def test_read_gives_a_files_tables(tmp_path):
    path = tmp_path / "Saved.lua"
    path.write_bytes(SAVED.encode("utf-8"))
    assert lua_tables.read(path) == parse(SAVED)
    assert lua_tables.read(str(path), "MadeUpSavedVariables") == parse(SAVED)
    assert lua_tables.read(path, "Another") == {}


def test_a_file_over_the_limit_is_refused_by_its_size_and_never_opened(tmp_path, monkeypatch):
    """The disk is asked how long the file is before it is read: one that
    says 100 MB is not opened."""
    path = tmp_path / "Saved.lua"
    path.write_bytes(b"A = { 1 }")
    real_stat, real_open, opened = os.stat, builtins.open, []

    def stat(asked, *args, **kwargs):
        at = real_stat(asked, *args, **kwargs)
        if isinstance(asked, (str, os.PathLike)) and Path(asked) == path:
            return os.stat_result((*at[:6], 100 * 1024 * 1024, *at[7:10]))
        return at

    def watched_open(file, *args, **kwargs):
        if isinstance(file, (str, os.PathLike)) and Path(file) == path:
            opened.append(file)
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(os, "stat", stat)
    monkeypatch.setattr(builtins, "open", watched_open)
    with pytest.raises(LuaTableError, match="bytes"):
        lua_tables.read(path)
    assert opened == []
    monkeypatch.setattr(os, "stat", real_stat)
    assert lua_tables.read(path) == {"A": {1: 1}} and opened == [path]


def test_the_limit_of_a_file_is_the_callers(tmp_path):
    path = tmp_path / "Saved.lua"
    path.write_bytes(b"A = { 1, 2, 3 }")
    assert lua_tables.read(path, max_file=15) == {"A": {1: 1, 2: 2, 3: 3}}
    with pytest.raises(LuaTableError):
        lua_tables.read(path, max_file=14)


def test_no_more_of_a_file_is_read_than_the_disk_said_it_has(tmp_path, monkeypatch):
    """A file that grows between the asking and the reading is not read
    past the size that was checked: here 1,000 values follow the 15 bytes
    the disk owned up to, and what is read is the 15, half a table."""
    path = tmp_path / "Saved.lua"
    path.write_bytes(b"A = { 1, 2, 3, " + b"4, " * 1000 + b"}")
    real_stat = os.stat

    def stat(asked, *args, **kwargs):
        at = real_stat(asked, *args, **kwargs)
        if isinstance(asked, (str, os.PathLike)) and Path(asked) == path:
            return os.stat_result((*at[:6], 15, *at[7:10]))
        return at

    assert len(lua_tables.read(path)["A"]) == 1003
    monkeypatch.setattr(os, "stat", stat)
    with pytest.raises(LuaTableError, match="ends inside a table"):
        lua_tables.read(path)


def test_a_file_that_is_not_there_or_is_a_folder_is_refused_the_same_way(tmp_path):
    for path in (tmp_path / "missing.lua", tmp_path, "\0"):
        with pytest.raises(LuaTableError):
            lua_tables.read(path)


def test_a_file_the_disk_would_not_give_is_told_from_one_that_is_no_table(tmp_path, monkeypatch):
    """A caller that keeps what it read must not keep the first: another
    program may have had the file for that moment only."""
    path = tmp_path / "Saved.lua"
    path.write_bytes(b"A = { 1 }")
    real_open = builtins.open

    def busy(file, *args, **kwargs):
        if isinstance(file, (str, os.PathLike)) and Path(file) == path:
            raise PermissionError("another program has it")
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", busy)
    with pytest.raises(LuaFileError):
        lua_tables.read(path)
    monkeypatch.setattr(builtins, "open", real_open)
    assert lua_tables.read(path) == {"A": {1: 1}}
    for missing in (tmp_path / "missing.lua", tmp_path, "\0"):
        with pytest.raises(LuaFileError):
            lua_tables.read(missing)

    assert issubclass(LuaFileError, LuaTableError)
    for refused, limit in ((b"A = { 1", lua_tables.MAX_FILE), (b"A = Get()", lua_tables.MAX_FILE), (b"A = { 1 }", 3)):
        path.write_bytes(refused)
        with pytest.raises(LuaTableError) as error:
            lua_tables.read(path, max_file=limit)
        assert not isinstance(error.value, LuaFileError)


def test_a_file_half_written_is_refused(tmp_path):
    """The game may be caught writing: a file cut anywhere before its
    table's last brace is refused."""
    path = tmp_path / "Saved.lua"
    data = SAVED.encode("utf-8")
    for cut in range(1, len(data) - 3, 37):
        path.write_bytes(data[:cut])
        with pytest.raises(LuaTableError):
            lua_tables.read(path)
