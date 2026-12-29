"""
The tables an addon saves, read from the game's SavedVariables files as
data. No Lua is run.

Design: Reading a saved-variables file. The game keeps what an addon saves
in <user folder>\\live\\SavedVariables\\<Addon>.lua, written again at each
logout and /reloadui. The file is Lua source, and the game loads it by
running it. This app does not: the file is another program's, any addon can
write to it, and a line of Lua can do anything. It is read as text instead,
and only the one shape the game writes is taken:

    ElmsMarkersSavedVariables =
    {
        ["Default"] =
        {
            ["@someone"] =
            {
                ["8796093000000001"] =
                {
                    ["version"] = 7,
                    ["positions"] =
                    {
                        [1196] =
                        {
                            [2] =
                            {
                                [4] = 13,
                                [1] = 50000,

A name, an equals sign and a value, where a value is a string, a number,
true, false, nil or a table of values under string or number keys
('["name"] =', "[12] =", "name =", or no key for a list's next item).
Strings take Lua 5.1's escapes, the decimal ones too ("\\195\\169" is the
two bytes of an é), numbers a minus, a point, an exponent or 0x, and
comments of both kinds are stepped over. Anything else is refused with a
LuaTableError and nothing is returned: a function, a call, a name used as a
value, a long string in [[ ]], arithmetic. So is a number that is not
finite (the game writes one as inf or nan, and 1e999 reads as one), a table
more than MAX_DEPTH deep, more than MAX_ITEMS values in all, and a file
over MAX_FILE, which is asked for before it is read. True or false as a key
is refused too, because Python would take them for the keys 1 and 0: none
of the 169 files in the maintainer's SavedVariables folder has one. A file
the disk will not give, because it is not there or another program holds
it, is refused with a LuaFileError: a LuaTableError that says nothing of
what the file holds, so a caller that keeps what it read asks again.

A table is a dict. A list is one too, with the keys 1 to n: the game writes
a list in hash order and with holes where an item was taken out, so in the
maintainer's ElmsMarkers.lua of 2026-12-22 every marker's four items are
written [4], [1], [2], [3], a zone's markers start at [16], and two zones
have fewer markers than their highest number. array() gives a list's items
in order. A value of nil is left out, as Lua leaves it.

The reader is one loop over one pattern and never calls itself, so the
depth of a file costs it nothing before MAX_DEPTH refuses it. Measured on
2026-12-28 (Python 3.13, best of 7): the maintainer's ElmsMarkers.lua,
246 KB and 6,812 lines, takes 7 ms; the Breadcrumbs.lua beside it, 158 KB,
4 ms; a made-up file of 4.3 MB in the same shape, with 84,676 values, 105 ms
in two runs' middle, and 16.9 MB of the same 0.42 s. The app reads the marker
addons' files on a thread of their own all the same
(gui.main_window.MainWindow._build_marker_reads). Both real files come out as
the same tables as from the reader the study of the addons used.

only names the one table wanted. The others are stepped over by their
braces and quotes without being read, which also means that little of what
is wrong in them is found: a function or a call inside one is passed over,
while a long string, something that does not end, or a name given neither a
plain value nor a table still refuses the file. The reading stops at the end
of the one named.
"""

from __future__ import annotations

import math
import os
import re

MAX_FILE = 16 * 1024 * 1024  # the longest file read
MAX_DEPTH = 32               # tables inside tables; the marker addons' go 8 deep
MAX_ITEMS = 500_000          # values in all; a 4 MB file in the game's shape has about 85,000


class LuaTableError(ValueError):
    """What is refused: a file that is not the tables the game writes, or
    is past a limit, or cannot be read. Its text names the line that is
    refused, where there is one, and never quotes the file, which holds
    people's names."""


class LuaFileError(LuaTableError):
    """A file the disk would not give: not there, or held by another
    program. It says nothing of what the file holds, and the next asking
    may be answered, so a caller that keeps what it read should not keep
    this."""


# One token, after the blank space before it. The first two are whole
# pieces of the game's own lines, so that a line is two or three matches:
# '["name"] =' and '[12] =', and 'name ='.
#
# A number's digits can be cut in one way only, '12', '12.' or '12.5': as
# '[0-9]+\.?[0-9]*' they could be shared out between the two runs in every
# way, and each was tried when a letter followed. Measured 2026-12-28 on
# 'A = ' and a run of nines with an x after it: 20,000 nines took 5.8 s
# and 60,000 gave no answer in 20 s; now 4,000,000 are refused in 0.2 s
_TOKEN = re.compile(r"""
    [ \t\r\n\f\v]*
    (?:
        \[ [ \t]* (?: "(?P<ks>[^"\\\r\n]*)" | (?P<ki>-?[0-9]{1,18}) ) [ \t]* \] [ \t\r\n]* = (?!=)
      | (?P<name>[A-Za-z_][A-Za-z0-9_]*) [ \t\r\n]* = (?!=)
      | (?P<open>\{)
      | (?P<close>\})
      | (?P<sep>[,;])
      | "(?P<s>[^"\\\r\n]*)"
      | (?P<x>-?0[xX][0-9A-Fa-f]{1,16}) (?![0-9A-Za-z_.])
      | (?P<i>-?[0-9]{1,18}) (?![0-9A-Za-z_.])
      | (?P<f>-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?) (?![0-9A-Za-z_.])
      | (?P<w>[A-Za-z_][A-Za-z0-9_]*)
      | (?P<q>["'])
      | (?P<c>--)
      | (?P<eq>=) (?!=)
      | (?P<lb>\[) (?![\[=])
      | (?P<rb>\])
      | (?P<end>\Z)
    )
""", re.VERBOSE)

# A string in quotes of either kind, with its escapes
_QUOTED = re.compile(r'''"([^"\\\r\n]*(?:\\(?:\r\n|[\s\S])[^"\\\r\n]*)*)"'''
                     r"""|'([^'\\\r\n]*(?:\\(?:\r\n|[\s\S])[^'\\\r\n]*)*)'""")
_ESCAPE = re.compile(rb"\\(?:([0-9]{1,3})|\r\n|([\s\S]))")
_ESCAPES = {b"a": b"\a", b"b": b"\b", b"f": b"\f", b"n": b"\n", b"r": b"\r", b"t": b"\t",
            b"v": b"\v", b"\r": b"\n"}
_LONG = re.compile(r"\[(=*)\[")
# To step over a table: on to its next brace, quote, comment or long string
_STEP = re.compile(r"""[^{}"'\-\[]*(?:(?P<open>\{)|(?P<close>\})|(?P<q>["'])|(?P<c>--)"""
                   r"""|(?P<long>\[=*\[)|(?P<other>[\-\[])|(?P<end>\Z))""")

_WORDS = {"true": True, "false": False, "nil": None}
_KEYWORDS = frozenset((
    "and", "break", "do", "else", "elseif", "end", "false", "for", "function", "if", "in",
    "local", "nil", "not", "or", "repeat", "return", "then", "true", "until", "while"))
_TOP, _VALUE, _FIELD, _AFTER, _EQ, _KEY, _RB = range(7)


def read(path, only: str | None = None, *, max_file: int = MAX_FILE,
         max_depth: int = MAX_DEPTH, max_items: int = MAX_ITEMS, errors: str = "replace") -> dict:
    """The tables of the file at *path* by their names (see parse). A file
    over *max_file* is refused by its size on the disk, unread, and one
    that cannot be read is refused like one that is no table, with a
    LuaFileError: the disk's refusal, which may not last. *errors* is what
    becomes of bytes that are no UTF-8: a mark that says so, or, with
    'surrogateescape', the bytes kept, for a caller that puts strings
    together again which the game cut in the middle of a letter."""
    try:
        size = os.stat(path).st_size
    except (OSError, ValueError) as error:
        raise LuaFileError(f"the file cannot be read ({type(error).__name__})") from None
    if size > max_file:
        raise LuaTableError(f"a file of {size} bytes, over the {max_file} read")
    try:
        with open(path, "rb") as handle:
            # No more than was asked about: a file that grew meanwhile is
            # cut short here, and refused below as half a table
            data = handle.read(size)
    except (OSError, ValueError) as error:
        raise LuaFileError(f"the file cannot be read ({type(error).__name__})") from None
    return parse(data.decode("utf-8", errors=errors), only,
                 max_depth=max_depth, max_items=max_items, errors=errors)


def parse(text: str, only: str | None = None, *, max_depth: int = MAX_DEPTH,
          max_items: int = MAX_ITEMS, errors: str = "replace") -> dict:
    """The values *text* gives names to, as {name: value}: a table is a
    dict, a string a str, a number an int or a float, and nil is left out.
    With *only*, that one name's value alone, {} when the text has no such
    name. Raises LuaTableError for anything the game does not write (see
    the module). *errors* as in read."""
    out: dict = {}
    stack: list = []  # the tables around the one being read, each with its list's length so far
    table = None      # the one being read; None between the named values
    key = None        # the key that waits for its value
    count = 0         # how long the list in this table is so far
    items = 0
    state = _TOP
    match = _TOKEN.match
    pos = 1 if text.startswith("\ufeff") else 0
    while True:
        found = match(text, pos)
        if found is None:
            raise _refused(text, pos, "what stands here is no part of a table")
        kind = found.lastgroup
        start, pos = pos, found.end()
        if kind == "c":
            pos = _after_comment(text, pos)
            continue
        if state == _FIELD:
            if kind == "ks":
                key, state = found.group("ks"), _VALUE
                continue
            if kind == "ki":
                key, state = int(found.group("ki")), _VALUE
                continue
            if kind == "close":
                table, count = stack.pop()
                if table is not None:
                    state = _AFTER
                elif only is None:
                    state = _TOP
                else:
                    return out
                continue
            if kind == "name":
                key, state = _name(text, start, found.group("name")), _VALUE
                continue
            if kind == "lb":
                state = _KEY
                continue
            if kind == "w" and found.group("w") not in _WORDS:
                key, state = _name(text, start, found.group("w")), _EQ
                continue
            count += 1  # no key: the list's next item
            key = count
        elif state == _AFTER:
            if kind == "sep":
                state = _FIELD
            elif kind != "close":
                raise _refused(text, start, "a comma or the table's end was expected")
            else:
                table, count = stack.pop()
                if table is not None:
                    state = _AFTER
                elif only is None:
                    state = _TOP
                else:
                    return out
            continue
        elif state == _TOP:
            if kind == "name":
                key = _name(text, start, found.group("name"))
                if only is None or key == only:
                    state = _VALUE
                else:
                    pos = _step_over(text, pos)
            elif kind == "w" and found.group("w") not in _WORDS:
                key, state = _name(text, start, found.group("w")), _EQ
            elif kind == "end":
                return out
            elif kind != "sep" or found.group("sep") != ";":
                raise _refused(text, start, "a name and its value were expected")
            continue
        elif state == _EQ:
            if kind != "eq":
                raise _refused(text, start, "a name stands where a value was expected")
            if table is None and only is not None and key != only:
                pos, state = _step_over(text, pos), _TOP
            else:
                state = _VALUE
            continue
        elif state == _RB:
            if kind != "rb":
                raise _refused(text, start, "a key's closing bracket was expected")
            state = _EQ
            continue

        # A value: a key's value (_VALUE), a list's item, or a key in brackets (_KEY)
        if kind == "s":
            value = found.group("s")
        elif kind == "i":
            value = int(found.group("i"))
        elif kind == "open":
            if len(stack) >= max_depth:
                raise _refused(text, start, f"tables more than {max_depth} deep")
            value = {}
        elif kind == "f":
            value = float(found.group("f"))
            if not math.isfinite(value):
                raise _refused(text, start, "a number that is not finite")
        elif kind == "w":
            word = found.group("w")
            if word not in _WORDS:
                raise _refused(text, start, "a word that is no value: a function, a call or a name")
            value = _WORDS[word]
        elif kind == "q":
            value, pos = _string(text, found.start("q"), errors)
        elif kind == "x":
            value = int(found.group("x"), 16)
        elif kind == "end":
            raise _refused(text, start, "the text ends inside a table or before a value")
        else:
            raise _refused(text, start, "a value was expected")

        if state == _KEY:
            if type(value) is float and value.is_integer():
                value = int(value)  # Lua has one kind of number: [2.0] is [2]
            if type(value) not in (str, int, float):
                raise _refused(text, start, "a key that is no string and no number")
            key, state = value, _RB
            continue
        items += 1
        if items > max_items:
            raise _refused(text, start, f"more than {max_items} values")
        if table is None:
            if value is not None:
                out[key] = value
            if only is not None and kind != "open":
                return out
            state = _TOP
        else:
            if value is not None:
                table[key] = value
            state = _AFTER
        if kind == "open":
            stack.append((table, count))
            table, count, state = value, 0, _FIELD


def array(table) -> list:
    """The items of a list the game wrote as a table: its values under
    whole numbers, in the numbers' order, whatever order they were written
    in and with the holes closed. [] for what is no table."""
    if not isinstance(table, dict):
        return []
    return [table[key] for key in sorted(key for key in table if type(key) is int)]


def _name(text: str, start: int, name: str) -> str:
    if name in _KEYWORDS:
        raise _refused(text, start, "a word of the language where a name was expected")
    return name


def _string(text: str, start: int, errors: str = "replace") -> tuple[str, int]:
    """(the string that opens at *start*, where it ends). A backslash and
    up to three digits is one byte, so that two or three of them make one
    letter of UTF-8, and a backslash before any other letter is Lua 5.1's:
    the letter itself where it names nothing."""
    found = _QUOTED.match(text, start)
    if found is None:
        raise _refused(text, start, "a string that does not close on its line")
    raw = found.group(1) if found.group(1) is not None else found.group(2)
    if "\\" not in raw:
        return raw, found.end()

    def byte(escape):
        if escape.group(1) is not None:
            number = int(escape.group(1))
            if number > 255:
                raise _refused(text, start, "an escape past one byte")
            return bytes((number,))
        letter = escape.group(2)
        return b"\n" if letter is None else _ESCAPES.get(letter, letter)

    data = _ESCAPE.sub(byte, raw.encode("utf-8", errors=errors))
    return data.decode("utf-8", errors=errors), found.end()


def _after_comment(text: str, pos: int) -> int:
    """Where the comment whose two dashes end at *pos* ends: at its line's
    end, or at the closing brackets of a long one."""
    long = _LONG.match(text, pos)
    if long is None:
        end = text.find("\n", pos)
        return len(text) if end < 0 else end
    closing = "]" + long.group(1) + "]"
    end = text.find(closing, long.end())
    if end < 0:
        raise _refused(text, pos, "a comment that does not close")
    return end + len(closing)


def _step_over(text: str, pos: int) -> int:
    """Where the value that starts at *pos* ends, found by its braces and
    quotes alone: a table that is not wanted is not read."""
    while True:
        found = _TOKEN.match(text, pos)
        if found is None:
            raise _refused(text, pos, "what stands here is no part of a table")
        kind, start, pos = found.lastgroup, pos, found.end()
        if kind != "c":
            break
        pos = _after_comment(text, pos)
    if kind == "q":
        return _closing_quote(text, found.start("q"))
    if kind in ("s", "i", "f", "x") or (kind == "w" and found.group("w") in _WORDS):
        return pos
    if kind != "open":
        raise _refused(text, start, "a value was expected")
    depth = 1
    while depth:
        found = _STEP.match(text, pos)
        kind, start, pos = found.lastgroup, pos, found.end()
        if kind == "open":
            depth += 1
        elif kind == "close":
            depth -= 1
        elif kind == "q":
            pos = _closing_quote(text, found.start("q"))
        elif kind == "c":
            pos = _after_comment(text, pos)
        elif kind == "long":
            raise _refused(text, start, "a long string")
        elif kind == "end":
            raise _refused(text, start, "the text ends inside a table")
    return pos


def _closing_quote(text: str, start: int) -> int:
    found = _QUOTED.match(text, start)
    if found is None:
        raise _refused(text, start, "a string that does not close on its line")
    return found.end()


def _refused(text: str, pos: int, why: str) -> LuaTableError:
    return LuaTableError(f"line {text.count(chr(10), 0, pos) + 1}: {why}")
