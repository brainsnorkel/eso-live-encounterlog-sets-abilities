#!/usr/bin/env python3
"""
A folder of split logs as Parquet tables, to ask surveys' questions in SQL.

A survey that informs a decision (how often does a rule fire, what stood on
the boss at each hit) used to be a script of its own that read every line of
every log. This reads the lines once. It is for surveys only: the app neither
ships nor needs it, and what the *app* shows of a fight still takes a replay
through the engine (scripts/replay_compare.py and the like).

    pip install -r requirements-survey.txt
    python scripts/survey_lake.py add --logs D:/esologs/splits --lake D:/esologs/lake
    python scripts/survey_lake.py query --lake D:/esologs/lake "SELECT zone, count(*) FROM fights GROUP BY 1"

and from a script, ``survey_lake.connect(lake)`` is a DuckDB connection with
the tables as views. ``add`` converts the logs that are new or have grown. A log
that has gone from the folder stays, and one that has a new name replaces the
one it was.

**The files hold players' names and handles**, as the logs do: the lake may
not lie in a checkout of this project, and what a query prints may name people.

The tables. Each has ``log_id``, the number of its log in ``logs``.
``line_no`` counts a log's lines from 1; order by it, since many lines share
a millisecond.

- ``logs``: a row a log: file, bytes, lines, session_ms (the session's start,
  so ``session_ms + ms`` is a line's time), game_version, bad_lines,
  unplaced_effects (below).
- ``combat_event``, ``effect_changed``, ``begin_cast``, ``end_cast``,
  ``health_regen``: these lines, a column a field. What a unit does to itself
  has ``target_is_source`` and no target fields, as in the log: join on
  ``on_unit_id``, which is the target in every line.
- ``other_lines``: every other line as text. ``bad_lines``: the lines that do
  not have their type's fields. Each line of a log is in exactly one of these
  seven tables, or the log is refused.
- ``units``: a row for each stay of a unit, from its UNIT_ADDED until it goes;
  a monster's id is used again later. ``unit_changes``: the UNIT_CHANGED lines.
- ``abilities``: a row an ability id. ``names`` has all its names in that log:
  a scribed skill's id goes by several.
- ``player_info``, ``gear``: the PLAYER_INFO lines, and a row for each item.
- ``fights``: the game's own BEGIN_COMBAT to END_COMBAT, joined when the next
  begins within a second (RESUME_MS). **Not the app's fight list**, whose
  rules are the engine's.
- ``standings``: when each effect stood on a unit, a row for each caster's copy,
  and what ended it.
- ``uptimes``: the same with the casters' copies joined, so that a unit's rows
  of one ability never overlap.

A row of the last five spans the lines ``from_line <= line_no < to_line``.
To ask what stood at a hit, join each hit to the last row that began before it
(AT_A_HIT); that is right for ``uptimes`` only, where no older row can still
be standing. An effect of a name has several ids, so ask for each id and join
the answers.

When an effect stands: the rule the buff paper's scanner came to (issue #335),
and the engine's for players (src/effect_rules.py). The game writes an effect
for each unit, ability and caster. GAINED or UPDATED opens the copy and FADED
closes it. So does the unit's end, and for all but players a change of zone. A
FADED that names caster 0 comes when the caster's own unit has gone, and closes
the copies of that ability whose caster is no longer there. A refresh is written
as FADED and GAINED a millisecond or two apart and gives two rows.

- **A death** closes all that stands on a monster, at the first line of a later
  millisecond, since the killing hit is written after the DIED line. A player
  keeps food, passives and more through a death, and the game writes the end of
  most of the rest. So a player's copy ends there only if nothing later shows
  it: no FADED or UPDATED of its own before its next GAINED, and no PLAYER_INFO
  that lists it. The paper's scanner has left UPDATED out since (its version
  0.8, issue #680): by the hits, a fifth to a third of the copies that such a
  line names next after a death had ended with it. Here they still count.
- **An effect that only a PLAYER_INFO names** stands from that line, with no
  caster, until a line that names the effect, a PLAYER_INFO without it, or the
  above. It was there earlier too, but no line says since when.
- **An effect on a unit that is not there** (no UNIT_ADDED, or after its end) is
  in no row. ``unplaced_effects`` counts those lines: 644,898 of 177 million.

A PLAYER_INFO's silence ends no caster's copy, since it does not list all that
stands: of the effects that stood by this rule, and that some PLAYER_INFO
names, 15.0% were not on the list before the player's first death. After it
they were 14.0%, so the rule for deaths does not leave more standing than that.

Three things in the maintainer's folders would have made wrong counts in silence:

- 22 of 454 logs were the start of another log of the same session. They are
  left out, or their fights count twice.
- In an older copy of the folder one session lay as a single log and as a log
  for each instance. The first of those is the single log's start, the next is
  not: 23 fights twice. ``add`` keeps both, warns of it, and exits with 1.
- One line stood in two pieces (see ``_process_new_lines`` in
  src/esolog_tail.py). A plain conversion made a row of empty fields of it.

Measured on 31 December 2026 on a Mac mini (M4), 43 GB of logs: converted in
6 min by four workers, to 7.0 GB. Damage by ability took 0.2 s, where a scan of
the lines in Python took 22 s with eight processes; every monster hit on a
player with the 38 effects followed on both units, 9 s against 78. Each log has
as many lines in the tables as in the file. For the effects on the monster the
two agreed on every field of all 1,234,910 hits. For those on the player they
differ in 157,425, since that scan, the paper's until its version 0.8, ended all
at a player's death.
A second reading in Python of the rule above gave the same 64,059,792 rows of
``standings`` and 62,709,529 of ``uptimes``.
"""

import argparse
import glob
import hashlib
import os
import shutil
import sys
import tempfile
from collections import defaultdict
from concurrent import futures
from dataclasses import dataclass, field
from pathlib import Path

import duckdb

# Raise it when a table changes: every log is then converted again
FORMAT = 2
LOG_VERSION = "15"
RESUME_MS = 1000
GAME_LOG = "encounter.log"
# src/death_recap.py's DEATH_RESULTS: the last is the one line of a fall
DEATH_RESULTS = ("DIED", "DIED_XP", "KILLING_BLOW", "KILLED_BY_SUBZONE")

_UNIT = """
  f[{i}]::INTEGER AS {p}_unit_id,
  split_part(f[{i}+1], '/', 1)::BIGINT AS {p}_health, split_part(f[{i}+1], '/', 2)::BIGINT AS {p}_health_max,
  split_part(f[{i}+2], '/', 1)::INTEGER AS {p}_magicka, split_part(f[{i}+2], '/', 2)::INTEGER AS {p}_magicka_max,
  split_part(f[{i}+3], '/', 1)::INTEGER AS {p}_stamina, split_part(f[{i}+3], '/', 2)::INTEGER AS {p}_stamina_max,
  split_part(f[{i}+4], '/', 1)::INTEGER AS {p}_ultimate, split_part(f[{i}+4], '/', 2)::INTEGER AS {p}_ultimate_max,
  split_part(f[{i}+5], '/', 1)::INTEGER AS {p}_werewolf, split_part(f[{i}+5], '/', 2)::INTEGER AS {p}_werewolf_max,
  f[{i}+6]::INTEGER AS {p}_shield,
  f[{i}+7]::DOUBLE AS {p}_x, f[{i}+8]::DOUBLE AS {p}_y, f[{i}+9]::DOUBLE AS {p}_heading"""


def _unit(i, prefix):
    return _UNIT.format(i=i, p=prefix)


def _target(i):
    """The target's fields, all empty where the line has '*' for them. A line
    can go on after the '*', so no field may be read past it."""
    sql = _unit(i, "target")
    for k in range(9, 0, -1):
        sql = sql.replace(f"f[{i}+{k}]", f"(CASE WHEN f[{i}] = '*' THEN NULL ELSE f[{i}+{k}] END)")
    return f"\n  f[{i}] = '*' AS target_is_source," + sql.replace(
        f"f[{i}]::INTEGER", f"(CASE WHEN f[{i}] = '*' THEN NULL ELSE f[{i}] END)::INTEGER") + (
        f",\n  (CASE WHEN f[{i}] = '*' THEN f[{i} - 10] ELSE f[{i}] END)::INTEGER AS on_unit_id")


def _whole(i, extra=0):
    """The line has its target's ten fields or a '*', and up to *extra* more."""
    return (f"((f[{i}] = '*' AND len(f) BETWEEN {i} AND {i + extra}) OR "
            f"(f[{i}] <> '*' AND len(f) BETWEEN {i + 9} AND {i + 9 + extra}))")


# table -> (line type, what a whole line looks like, its columns); f is the
# line cut at its commas, from 1. None of these lines holds a quoted string
EVENTS = {
    "combat_event": ("COMBAT_EVENT", _whole(20), f"""
  f[3] AS action_result, f[4] AS damage_type, f[5]::INTEGER AS power_type,
  f[6]::INTEGER AS hit_value, f[7]::INTEGER AS overflow,
  f[8]::UINTEGER AS cast_track_id, f[9]::INTEGER AS ability_id,{_unit(10, 'source')},{_target(20)}"""),
    "effect_changed": ("EFFECT_CHANGED", _whole(17, 1), f"""
  f[3] AS change_type, f[4]::INTEGER AS stack_count,
  f[5]::UINTEGER AS cast_track_id, f[6]::INTEGER AS ability_id,{_unit(7, 'source')},{_target(17)},
  (CASE WHEN f[17] = '*' THEN f[18] ELSE f[27] END)::UINTEGER AS removed_by_cast_track_id"""),
    "begin_cast": ("BEGIN_CAST", _whole(17), f"""
  f[3]::INTEGER AS duration_ms, f[4] = 'T' AS channeled,
  f[5]::UINTEGER AS cast_track_id, f[6]::INTEGER AS ability_id,{_unit(7, 'source')},{_target(17)}"""),
    "end_cast": ("END_CAST", "len(f) BETWEEN 5 AND 7", """
  f[3] AS end_reason, f[4]::UINTEGER AS cast_track_id, f[5]::INTEGER AS ability_id,
  f[6]::INTEGER AS interrupting_ability_id, f[7]::INTEGER AS interrupting_unit_id"""),
    "health_regen": ("HEALTH_REGEN", "len(f) = 13", f"""
  f[3]::INTEGER AS effective_regen,{_unit(4, 'unit')}"""),
}

# The other lines that a table is made of, read from both ends: a name can
# hold a comma and a quote that nothing escapes ("Ice "Door" Teleport")
_WHO = r'(\d+),(\d+),"(.*)","(.*)",(\d+),(\d+),(\d+),(\d+),([A-Z_]+),([TF])'
_WHO_FIELDS = ["class_id", "race_id", "name", "handle", "character_id", "level", "champion_points",
               "owner_unit_id", "reaction", "grouped"]
SHAPES = {
    "BEGIN_LOG": (r'^\d+,BEGIN_LOG,(\d+),(\d+),"(.*)","(.*)","(.*)"$',
                  ["session_ms", "log_version", "realm", "language", "game_version"]),
    "ZONE_CHANGED": (r'^\d+,ZONE_CHANGED,(\d+),"(.*)",([A-Z_]+)$', ["zone_id", "zone", "difficulty"]),
    "UNIT_ADDED": (r"^\d+,UNIT_ADDED,(\d+),([A-Z_]+),([TF]),(\d+),(\d+),([TF])," + _WHO + "$",
                   ["unit_id", "unit_type", "is_local", "per_session_id", "monster_id", "is_boss"] + _WHO_FIELDS),
    "UNIT_CHANGED": (r"^\d+,UNIT_CHANGED,(\d+)," + _WHO + "$", ["unit_id"] + _WHO_FIELDS),
    "UNIT_REMOVED": (r"^\d+,UNIT_REMOVED,(\d+)$", ["unit_id"]),
    "ABILITY_INFO": (r'^\d+,ABILITY_INFO,(\d+),"(.*?)","([^"]*)",([TF]),([TF])(?:,"([^"]*)","([^"]*)","([^"]*)")?$',
                     ["ability_id", "name", "icon", "interruptible", "blockable", "focus", "signature", "affix"]),
    "EFFECT_INFO": (r"^\d+,EFFECT_INFO,(\d+),([A-Z_]+),([A-Z_]+),([A-Z_]+)(?:,\d+)?$",
                    ["ability_id", "effect_type", "status_effect_type", "bar"]),
    "PLAYER_INFO": (r"^\d+,PLAYER_INFO,(\d+),\[([\d,]*)\],\[([\d,]*)\],\[(.*)\],\[([\d,]*)\],\[([\d,]*)\]$",
                    ["unit_id", "effects", "stacks", "gear", "front", "back"]),
}
KNOWN = {t for t, _, _ in EVENTS.values()} | set(SHAPES) | {
    "END_LOG", "BEGIN_COMBAT", "END_COMBAT", "MAP_CHANGED", "TRIAL_INIT", "BEGIN_TRIAL", "END_TRIAL",
    "ENDLESS_DUNGEON_INIT", "ENDLESS_DUNGEON_BEGIN", "ENDLESS_DUNGEON_END", "ENDLESS_DUNGEON_STAGE_END",
    "ENDLESS_DUNGEON_BUFF_ADDED", "ENDLESS_DUNGEON_BUFF_REMOVED"}

LINE_TABLES = [*EVENTS, "other_lines", "bad_lines"]
TABLES = ["logs", *LINE_TABLES, "units", "unit_changes", "abilities", "player_info", "gear", "fights",
          "standings", "uptimes"]

# Whether {ability}, an effect's id, stood on the unit each combat line is about
AT_A_HIT = """
    SELECT h.ms, coalesce(h.line_no < u.to_line, false) AS up
    FROM combat_event h
    ASOF LEFT JOIN (SELECT * FROM uptimes WHERE ability_id = {ability}) u
      ON u.log_id = h.log_id AND u.unit_id = h.on_unit_id AND h.line_no >= u.from_line
    ORDER BY h.log_id, h.line_no"""


class Refused(Exception):
    """A log this cannot make tables of."""


def _quoted(value) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _pattern(folder, name: str) -> str:
    """The files *name* under *folder* for DuckDB, which reads every path as a
    pattern: only *name* may hold one."""
    return _quoted(f"{glob.escape(Path(folder).as_posix())}/{name}")


def fields_of(line_type: str) -> str:
    """SQL for the fields of ``line``, a line of that type, as text."""
    pattern, fields = SHAPES[line_type]
    names = ", ".join(_quoted(f) for f in fields)
    return f"regexp_extract(line, {_quoted(pattern)}, [{names}])"


def _shape(line_type: str) -> str:
    """The rows of a line type with ``g``, its fields as text."""
    return f"(SELECT line_no, ms, {fields_of(line_type)} AS g FROM other WHERE line_type = '{line_type}')"


def _numbers(text: str) -> str:
    return f"(CASE WHEN {text} = '' THEN [] ELSE string_split({text}, ',') END)::INTEGER[]"


_WHO_COLUMNS = """g.class_id::INTEGER AS class_id, g.race_id::INTEGER AS race_id, g.name AS name, g.handle AS handle,
    g.character_id::UBIGINT AS character_id, g.level::INTEGER AS level, g.champion_points::INTEGER AS champion_points,
    g.owner_unit_id::INTEGER AS owner_unit_id, g.reaction AS reaction, g.grouped = 'T' AS grouped"""


def _read_lines(con, log: Path):
    """``raw``: the log's lines, numbered. Refuses a log that is not one whole
    session of the version this knows."""
    con.execute("""
        CREATE TABLE raw AS
        SELECT row_number() OVER () AS line_no,
               -- The second piece of a torn line can begin with any number
               CASE WHEN regexp_full_match(split_part(line, ',', 2), '[A-Z_]+')
                    THEN TRY_CAST(split_part(line, ',', 1) AS BIGINT) END AS ms,
               split_part(line, ',', 2) AS line_type, line
        FROM read_csv(?, columns = {'line': 'VARCHAR'}, delim = chr(31), quote = '', escape = '', header = false,
                      auto_detect = false, strict_mode = false, max_line_size = 16777216)""", [glob.escape(str(log))])
    begins = con.execute("SELECT line_no, split_part(line, ',', 4) FROM raw WHERE line_type = 'BEGIN_LOG' "
                         "ORDER BY 1").fetchall()
    if not begins or begins[0][0] != 1:
        raise Refused("its first line is not a BEGIN_LOG")
    if not con.execute("SELECT regexp_matches(line, ?) FROM raw WHERE line_no = 1", [SHAPES["BEGIN_LOG"][0]]).fetchone()[0]:
        raise Refused("its BEGIN_LOG lacks fields")
    if len(begins) > 1:
        raise Refused(f"it holds {len(begins)} sessions: take the splits, not the game's own log")
    if begins[0][1] != LOG_VERSION:
        raise Refused(f"it is of log version {begins[0][1]}, and this reads {LOG_VERSION}")
    back = con.execute("""SELECT min(line_no) FROM (SELECT line_no, ms, lag(ms) OVER (ORDER BY line_no) AS before
                          FROM raw WHERE ms IS NOT NULL) WHERE ms < before""").fetchone()[0]
    if back:
        raise Refused(f"its time runs backwards at line {back}")


def _write_lines(con, save):
    """The seven tables that share out the lines, and ``other``."""
    con.execute("CREATE TABLE bad (line_no BIGINT, line_type VARCHAR, line VARCHAR)")
    written = 0
    for table, (line_type, whole, columns) in EVENTS.items():
        cut = f"(SELECT *, string_split(line, ',') AS f FROM raw WHERE line_type = '{line_type}')"
        whole = f"(ms IS NOT NULL AND {whole})"
        rows = save(table, f"SELECT line_no::INTEGER AS line_no, ms::INTEGER AS ms,{columns} FROM {cut} "
                           f"WHERE {whole} ORDER BY line_no")
        written += rows
        if rows != con.execute("SELECT count(*) FROM raw WHERE line_type = ?", [line_type]).fetchone()[0]:
            con.execute(f"INSERT INTO bad SELECT line_no, line_type, line FROM {cut} WHERE NOT coalesce({whole}, false)")
    shapes = " ".join(f"WHEN '{t}' THEN regexp_matches(line, {_quoted(p)})" for t, (p, _) in SHAPES.items())
    events = ", ".join(f"'{t}'" for t, _, _ in EVENTS.values())
    con.execute(f"""
        CREATE TABLE rest AS SELECT line_no, ms, line_type, line, ms IS NOT NULL
          AND CASE line_type {shapes} ELSE true END AS whole FROM raw WHERE line_type NOT IN ({events});
        CREATE TABLE other AS SELECT * EXCLUDE (whole) FROM rest WHERE whole;
        INSERT INTO bad SELECT line_no, line_type, line FROM rest WHERE NOT whole;
        DROP TABLE rest""")
    written += save("other_lines", "SELECT line_no::INTEGER AS line_no, ms::INTEGER AS ms, line_type, line "
                                   "FROM other ORDER BY line_no")
    written += save("bad_lines", "SELECT line_no::INTEGER AS line_no, line_type, line FROM bad ORDER BY line_no")
    lines = con.execute("SELECT count(*) FROM raw").fetchone()[0]
    if written != lines:
        raise Refused(f"{written} rows came of its {lines} lines")


def _write_shared(con, save, lines: int, last_ms: int):
    """Units, abilities, gear and fights, from ``other``."""
    con.execute(f"""
        CREATE TABLE zones AS SELECT line_no, ms, g.zone_id::INTEGER AS zone_id, g.zone AS zone,
            g.difficulty AS difficulty FROM {_shape('ZONE_CHANGED')};
        CREATE TABLE units AS
        WITH added AS (
            SELECT line_no, ms, g.unit_id::INTEGER AS unit_id, g.unit_type AS unit_type, g.is_local = 'T' AS is_local,
                g.per_session_id::BIGINT AS per_session_id, g.monster_id::INTEGER AS monster_id,
                g.is_boss = 'T' AS is_boss, {_WHO_COLUMNS} FROM {_shape('UNIT_ADDED')}),
        removed AS (SELECT line_no, ms, g.unit_id::INTEGER AS unit_id FROM {_shape('UNIT_REMOVED')}),
        ends AS (
            SELECT a.*, r.line_no AS r_line, r.ms AS r_ms, z.line_no AS z_line, z.ms AS z_ms,
                lead(a.line_no) OVER again AS n_line, lead(a.ms) OVER again AS n_ms
            FROM added a ASOF LEFT JOIN removed r ON r.unit_id = a.unit_id AND a.line_no < r.line_no
            ASOF LEFT JOIN zones z ON a.line_no < z.line_no
            WINDOW again AS (PARTITION BY a.unit_id ORDER BY a.line_no)),
        ended AS (
            SELECT *, least(r_line, n_line, CASE WHEN unit_type <> 'PLAYER' THEN z_line END, {lines + 1}) AS to_line
            FROM ends)
        SELECT unit_id, line_no::INTEGER AS from_line, to_line::INTEGER AS to_line, ms::INTEGER AS from_ms,
            (CASE to_line WHEN r_line THEN r_ms WHEN n_line THEN n_ms WHEN z_line THEN z_ms ELSE {last_ms} END)::INTEGER
              AS to_ms,
            CASE to_line WHEN r_line THEN 'removed' WHEN n_line THEN 'added again' WHEN z_line THEN 'zone'
              ELSE 'log end' END AS ended_by,
            * EXCLUDE (unit_id, line_no, ms, to_line, r_line, r_ms, n_line, n_ms, z_line, z_ms)
        FROM ended""")
    save("units", "SELECT * FROM units ORDER BY from_line")
    save("unit_changes", f"SELECT line_no::INTEGER AS line_no, ms::INTEGER AS ms, g.unit_id::INTEGER AS unit_id, "
                         f"{_WHO_COLUMNS} FROM {_shape('UNIT_CHANGED')} ORDER BY line_no")
    save("abilities", f"""
        WITH named AS (
            SELECT g.ability_id::INTEGER AS ability_id, g.name AS name, min(line_no) AS first, arg_min(g, line_no) AS g
            FROM {_shape('ABILITY_INFO')} GROUP BY 1, 2),
        kinds AS (
            SELECT g.ability_id::INTEGER AS ability_id, arg_min(g.effect_type, line_no) AS effect_type,
                arg_min(g.status_effect_type, line_no) AS status_effect_type FROM {_shape('EFFECT_INFO')} GROUP BY 1)
        SELECT ability_id, arg_min(name, first) AS name, list(name ORDER BY first) AS names,
            arg_min(g.icon, first) AS icon, arg_min(g.interruptible, first) = 'T' AS interruptible,
            arg_min(g.blockable, first) = 'T' AS blockable, any_value(effect_type) AS effect_type,
            any_value(status_effect_type) AS status_effect_type
        FROM named LEFT JOIN kinds USING (ability_id) GROUP BY 1 ORDER BY 1""")
    info = f"(SELECT line_no::INTEGER AS line_no, ms::INTEGER AS ms, g FROM {_shape('PLAYER_INFO')})"
    save("player_info", f"""
        SELECT line_no, ms, g.unit_id::INTEGER AS unit_id, {_numbers('g.effects')} AS long_term_effects,
            {_numbers('g.stacks')} AS long_term_stacks, {_numbers('g.front')} AS front_bar,
            {_numbers('g.back')} AS back_bar FROM {info} ORDER BY line_no""")
    save("gear", f"""
        SELECT line_no, ms, unit_id, i[1] AS slot, i[2]::INTEGER AS item_id, i[3] = 'T' AS is_champion,
            i[4]::INTEGER AS level, i[5] AS trait, i[6] AS quality, i[7]::INTEGER AS set_id, i[8] AS enchant,
            i[9] = 'T' AS enchant_is_champion, i[10]::INTEGER AS enchant_level, i[11] AS enchant_quality
        FROM (SELECT line_no, ms, g.unit_id::INTEGER AS unit_id,
                string_split(unnest(regexp_extract_all(g.gear, '\\[([^\\[\\]]*)\\]', 1)), ',') AS i FROM {info})
        ORDER BY line_no""")
    save("fights", f"""
        WITH marks AS (
            SELECT line_no, ms, line_type, lead(line_no) OVER w AS next_line, lead(ms) OVER w AS next_ms,
                coalesce(lead(line_type) OVER w = 'END_COMBAT', false) AS ended
            FROM other WHERE line_type IN ('BEGIN_COMBAT', 'END_COMBAT') WINDOW w AS (ORDER BY line_no)),
        spans AS (
            SELECT line_no AS from_line, coalesce(next_line, {lines + 1}) AS to_line, ms AS from_ms,
                coalesce(next_ms, {last_ms}) AS to_ms, ended FROM marks WHERE line_type = 'BEGIN_COMBAT'),
        counted AS (
            SELECT *, sum(fresh::INTEGER) OVER (ORDER BY from_line) AS fight
            FROM (SELECT *, coalesce(from_ms - lag(to_ms) OVER (ORDER BY from_line) > {RESUME_MS}, true) AS fresh
                  FROM spans)),
        fights AS (
            SELECT fight::INTEGER AS fight, min(from_line)::INTEGER AS from_line, max(to_line)::INTEGER AS to_line,
                min(from_ms)::INTEGER AS from_ms, max(to_ms)::INTEGER AS to_ms, count(*)::INTEGER AS spans,
                arg_max(ended, from_line) AS ended FROM counted GROUP BY ALL)
        SELECT f.*, z.zone_id, z.zone, z.difficulty
        FROM fights f ASOF LEFT JOIN zones z ON f.from_line >= z.line_no ORDER BY fight""")


def _ended_by_death(con, changes: str):
    """Add to *changes* the ends that a player's deaths give and no line does.

    The game writes most of a dying player's ends itself, keeps some effects
    through the death, and leaves out the end of others. What comes later
    tells them apart: a FADED or an UPDATED of the copy, or a PLAYER_INFO that
    lists the effect, says that it still stood; a GAINED says that it did not,
    and nothing at all is taken for the same."""
    con.execute(f"""
        INSERT INTO {changes}
        WITH turns AS (
            SELECT *, coalesce(lead(line_no) OVER copy, life) AS until, lead(change) OVER copy AS next_change
            FROM {changes} WHERE player
            WINDOW copy AS (PARTITION BY unit_id, ability_id, caster, life ORDER BY line_no)),
        untold AS (
            SELECT t.*, greatest(t.line_no, l.line_no) AS seen
            FROM (SELECT * FROM turns WHERE up AND coalesce(next_change NOT IN ('FADED', 'UPDATED', 'LISTED'), true)) t
            ASOF LEFT JOIN listed l ON l.unit_id = t.unit_id AND l.ability_id = t.ability_id AND t.until > l.line_no)
        SELECT d.close_line, d.ms, t.unit_id, t.ability_id, t.caster, 'DEATH', false, t.player, t.life, t.life_ms,
            t.life_ends
        FROM untold t ASOF JOIN deaths d ON d.unit_id = t.unit_id AND t.seen < d.close_line
        WHERE d.close_line <= t.until""")


def _spans(changes: str) -> str:
    """The query for each time a copy stood, from its first line that says it
    is up to the next that says it is not."""
    return f"""
        WITH turns AS (
            SELECT * FROM (SELECT *, lag(up, 1, false) OVER copy AS stood FROM {changes}
                           WINDOW copy AS (PARTITION BY unit_id, ability_id, caster, life ORDER BY line_no, ms, up))
            WHERE up <> stood),
        spans AS (
            SELECT *, lead(line_no) OVER copy AS off_line, lead(ms) OVER copy AS off_ms, lead(change) OVER copy AS off
            FROM turns WINDOW copy AS (PARTITION BY unit_id, ability_id, caster, life ORDER BY line_no, ms, up))
        SELECT unit_id, ability_id, nullif(caster, -1) AS caster_unit_id, line_no::INTEGER AS from_line,
            coalesce(off_line, life)::INTEGER AS to_line, ms::INTEGER AS from_ms,
            coalesce(off_ms, life_ms)::INTEGER AS to_ms,
            CASE off WHEN 'FADED' THEN 'faded' WHEN 'DEATH' THEN 'death' WHEN 'NOT LISTED' THEN 'not listed'
              WHEN 'GAINED' THEN 'named' WHEN 'UPDATED' THEN 'named' ELSE life_ends END AS ended_by
        FROM spans WHERE up"""


def _write_standings(con, save, lines: int, effects: str, hits: str) -> int:
    """When each effect stood on whom (the rule is in the module's docstring).
    Returns how many EFFECT_CHANGED lines are on a unit that is not there.

    A unit's *life* runs from its adding to its end, and for all but players a
    death ends one too. It is known by the line it ends at. No copy outlasts a
    life, so within one a copy is the lines of its unit, ability and caster in
    turn. Caster -1 stands for what only a PLAYER_INFO names."""
    died = ", ".join(f"'{result}'" for result in DEATH_RESULTS)
    con.execute(f"""
        CREATE TABLE deaths AS
        WITH died AS (SELECT DISTINCT on_unit_id AS unit_id, ms FROM {hits} WHERE action_result IN ({died})),
        times AS (SELECT ms, min(line_no) AS line_no FROM raw WHERE ms IS NOT NULL GROUP BY 1)
        SELECT d.unit_id, d.ms, coalesce(t.line_no, {lines + 1}) AS close_line
        FROM died d ASOF LEFT JOIN times t ON d.ms < t.ms;

        CREATE TABLE infos AS SELECT line_no, ms, g.unit_id::INTEGER AS unit_id, {_numbers('g.effects')} AS effects
        FROM {_shape('PLAYER_INFO')};
        CREATE TABLE listed AS SELECT DISTINCT line_no, ms, unit_id, unnest(effects) AS ability_id FROM infos;

        CREATE TABLE changes AS
        SELECT e.line_no, e.ms, e.unit_id, e.ability_id, e.caster, e.change, e.change <> 'FADED' AS up,
            u.unit_type = 'PLAYER' AS player,
            CASE WHEN NOT player AND d.close_line <= u.to_line THEN d.close_line ELSE u.to_line END AS life,
            CASE WHEN NOT player AND d.close_line <= u.to_line THEN d.ms ELSE u.to_ms END AS life_ms,
            CASE WHEN NOT player AND d.close_line <= u.to_line THEN 'death' ELSE u.ended_by END AS life_ends
        FROM (SELECT line_no, ms, on_unit_id AS unit_id, ability_id, source_unit_id AS caster, change_type AS change
              FROM {effects}) e
        ASOF JOIN units u ON u.unit_id = e.unit_id AND e.line_no >= u.from_line
        ASOF LEFT JOIN deaths d ON d.unit_id = e.unit_id AND e.line_no < d.close_line
        WHERE e.line_no < u.to_line""")
    lost = con.execute(f"SELECT (SELECT count(*) FROM {effects}) - (SELECT count(*) FROM changes)").fetchone()[0]
    con.execute("""
        -- A FADED of caster 0 that ends no copy of caster 0's own
        CREATE TABLE unnamed AS
        SELECT * EXCLUDE (stood) FROM (
            SELECT *, lag(up, 1, false) OVER (PARTITION BY unit_id, ability_id, life ORDER BY line_no) AS stood
            FROM changes WHERE caster = 0) WHERE NOT up AND NOT stood;

        -- The caster is the one that was there when the copy was last written,
        -- or came next: its number may be another unit's by now
        INSERT INTO changes
        WITH opened AS (SELECT * FROM changes WHERE up AND caster <> 0),
        ends AS (SELECT n.*, c.caster AS of_caster FROM unnamed n
                 JOIN (SELECT DISTINCT unit_id, ability_id, life, caster FROM opened) c USING (unit_id, ability_id, life))
        SELECT n.* EXCLUDE (of_caster) REPLACE (n.of_caster AS caster)
        FROM ends n ASOF JOIN opened o ON o.unit_id = n.unit_id AND o.ability_id = n.ability_id AND o.life = n.life
          AND o.caster = n.of_caster AND n.line_no > o.line_no
        ASOF LEFT JOIN units u ON u.unit_id = n.of_caster AND o.line_no < u.to_line
        WHERE u.to_line IS NULL OR n.line_no >= u.to_line OR n.line_no < u.from_line""")
    _ended_by_death(con, "changes")
    con.execute(f"""
        CREATE TABLE standings AS {_spans('changes')};

        -- What a PLAYER_INFO lists and no caster's copy accounts for
        CREATE TABLE bare AS
        WITH held AS ({_joined('standings')})
        SELECT l.line_no, l.ms, l.unit_id, l.ability_id, u.to_line AS life, u.to_ms AS life_ms, u.ended_by AS life_ends
        FROM listed l ASOF JOIN units u ON u.unit_id = l.unit_id AND l.line_no >= u.from_line
        ASOF LEFT JOIN held h ON h.unit_id = l.unit_id AND h.ability_id = l.ability_id AND l.line_no >= h.from_line
        WHERE l.line_no < u.to_line AND (h.to_line IS NULL OR l.line_no >= h.to_line);

        CREATE TABLE nameless AS
        WITH kinds AS (SELECT DISTINCT unit_id, ability_id, life, life_ms, life_ends FROM bare)
        SELECT line_no, ms, unit_id, ability_id, -1 AS caster, 'LISTED' AS change, true AS up, true AS player,
            life, life_ms, life_ends FROM bare
        UNION ALL
        SELECT DISTINCT c.line_no, c.ms, c.unit_id, c.ability_id, -1, c.change, false, true, c.life, c.life_ms, c.life_ends
        FROM changes c SEMI JOIN kinds USING (unit_id, ability_id, life) WHERE c.change <> 'DEATH'
        UNION ALL
        SELECT i.line_no, i.ms, k.unit_id, k.ability_id, -1, 'NOT LISTED', false, true, k.life, k.life_ms, k.life_ends
        FROM infos i JOIN kinds k ON k.unit_id = i.unit_id AND i.line_no < k.life
        WHERE NOT list_contains(i.effects, k.ability_id)""")
    _ended_by_death(con, "nameless")
    con.execute(f"INSERT INTO standings {_spans('nameless')}")
    save("standings", "SELECT * FROM standings ORDER BY from_line")
    save("uptimes", f"{_joined('standings')} ORDER BY from_line")
    return lost


def _joined(standings: str) -> str:
    """The query for *standings* with the casters' copies joined. A death's end
    is a line of a later millisecond, and the next copy can open at that line."""
    return f"""
        SELECT unit_id, ability_id, min(from_line) AS from_line, max(to_line) AS to_line, min(from_ms) AS from_ms,
            max(to_ms) AS to_ms, count(DISTINCT caster_unit_id)::INTEGER AS casters
        FROM (SELECT *, sum((reach IS NULL OR from_line > reach OR from_ms > reach_ms)::INTEGER) OVER (
                  PARTITION BY unit_id, ability_id ORDER BY from_line ROWS UNBOUNDED PRECEDING) AS span
              FROM (SELECT *, max(to_line) OVER before AS reach, max(to_ms) OVER before AS reach_ms FROM {standings}
                    WINDOW before AS (PARTITION BY unit_id, ability_id ORDER BY from_line
                        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)))
        GROUP BY unit_id, ability_id, span"""


def convert(log: Path, out: Path, memory: str = "2GB", threads: int = 2) -> dict:
    """Write *log*'s tables into the folder *out*, and return its ``logs`` row."""
    out.mkdir(parents=True)
    with duckdb.connect() as con:
        con.execute(f"SET threads = {int(threads)}; SET memory_limit = {_quoted(memory)}; "
                    f"SET temp_directory = {_quoted(out / 'spill')}; SET preserve_insertion_order = true; "
                    "SET enable_progress_bar = false")

        def path(table):
            return _pattern(out, f"{table}.parquet")

        def save(table, sql):
            file = _quoted((out / f"{table}.parquet").as_posix())
            return con.execute(f"COPY ({sql}) TO {file} (FORMAT parquet, COMPRESSION zstd)").fetchone()[0]

        size = log.stat().st_size
        digest = sha256(log, size)
        _read_lines(con, log)
        lines, last_ms = con.execute("SELECT count(*), max(ms) FROM raw").fetchone()
        _write_lines(con, save)
        _write_shared(con, save, lines, last_ms)
        lost = _write_standings(con, save, lines, f"read_parquet({path('effect_changed')})",
                                f"read_parquet({path('combat_event')})")
        save("logs", f"""
            SELECT {_quoted(log.name)} AS file, {size}::BIGINT AS bytes, '{digest}' AS sha256, {lines}::INTEGER AS lines,
                g.session_ms::BIGINT AS session_ms, {last_ms}::INTEGER AS last_ms, g.realm AS realm,
                g.language AS language, g.game_version AS game_version,
                (SELECT count(*) FROM bad)::INTEGER AS bad_lines,
                (SELECT coalesce(list(DISTINCT line_type ORDER BY line_type), []) FROM other
                 WHERE line_type NOT IN ({', '.join(_quoted(t) for t in sorted(KNOWN))})) AS unknown_types,
                {lost}::INTEGER AS unplaced_effects, {FORMAT} AS format FROM {_shape('BEGIN_LOG')}""")
        row = con.execute(f"SELECT lines, bad_lines, unknown_types FROM read_parquet({path('logs')})").fetchone()
    shutil.rmtree(out / "spill", ignore_errors=True)
    return dict(zip(("lines", "bad_lines", "unknown_types"), row))


def sha256(log: Path, size: int) -> str:
    """Of the first *size* bytes."""
    digest, left = hashlib.sha256(), size
    with open(log, "rb") as handle:
        while left > 0 and (block := handle.read(min(left, 1 << 20))):
            digest.update(block)
            left -= len(block)
    return digest.hexdigest()


def _open(lake: Path, memory: str = "2GB", threads: int = 4, mixed: bool = False):
    con = duckdb.connect()
    # DuckDB makes the folder a large query spills to, but none above it
    con.execute(f"SET threads = {int(threads)}; SET memory_limit = {_quoted(memory)}; "
                f"SET temp_directory = {_quoted(lake / f'spill-{os.getpid()}')}; "
                "SET enable_progress_bar = false")
    for table in TABLES:
        files = _pattern(lake, f"log_id=*/{table}.parquet")
        con.execute(f"CREATE VIEW {table} AS SELECT * FROM read_parquet({files}, hive_partitioning = true, "
                    f"hive_types = {{'log_id': INTEGER}}, union_by_name = {mixed})")
    return con


def connect(lake, memory: str = "2GB", threads: int = 4):
    """A DuckDB connection with each table of *lake* as a view."""
    lake = Path(lake)
    if not any(lake.glob("log_id=*")):
        raise SystemExit(f"{lake} holds no logs: run `add` first")
    con = _open(lake, memory, threads)
    formats = [value for value, in con.execute("SELECT DISTINCT format FROM logs ORDER BY 1").fetchall()]
    if formats != [FORMAT]:
        con.close()
        raise SystemExit(f"{lake} holds tables of format {formats}, and this reads {FORMAT}: run `add` first")
    return con


@dataclass
class Report:
    converted: list = field(default_factory=list)
    parts: dict = field(default_factory=dict)       # a log left out -> the log it is the start of
    failed: dict = field(default_factory=dict)      # a log -> why
    twice: list = field(default_factory=list)       # (a log, another, how many fights are in both)


def is_start_of(part: Path, whole: Path) -> bool:
    """Whether every byte of *part* is how *whole* begins."""
    if part.stat().st_size > whole.stat().st_size:
        return False
    with open(part, "rb") as a, open(whole, "rb") as b:
        while block := a.read(1 << 20):
            if block != b.read(len(block)):
                return False
    return True


def choose(folder: Path):
    """(the logs to have, {a log left out: the log it is the start of}).

    Not the game's own log, which lies beside its splits unless the app is told
    otherwise: a split of a session's second dungeon is no start of it."""
    sessions = defaultdict(list)
    for log in folder.glob("*.log"):
        # -temp is the split the app is writing now
        if not log.name.endswith("-temp.log") and log.name.lower() != GAME_LOG and log.stat().st_size:
            with open(log, "rb") as handle:
                sessions[handle.readline(4096)].append(log)
    logs, parts = [], {}
    for same in sessions.values():
        same.sort(key=lambda p: (-p.stat().st_size, len(p.name), p.name))
        kept = []
        for log in same:
            whole = next((k for k in kept if is_start_of(log, k)), None)
            if whole:
                parts[log.name] = whole.name
            else:
                kept.append(log)
        logs += kept
    return sorted(logs), parts


def _put_aside(home: Path, work: Path, new: Path | None = None):
    """Take a log's tables out of the lake and put *new* in their place, all of
    it or nothing: a rename fails whole where Windows holds a file open for a
    query, and a delete does not."""
    old = work / f"old-{home.name}"
    if home.exists():
        home.rename(old)
    if new:
        try:
            new.rename(home)
        except OSError:
            if old.exists():
                old.rename(home)
            raise
    shutil.rmtree(old, ignore_errors=True)


def _convert_one(job):
    log, work, home, memory, threads = job
    try:
        row = convert(log, work, memory, threads)
        _put_aside(home, work.parent, work)
        return log.name, row, None
    except (Refused, duckdb.Error, OSError) as problem:
        shutil.rmtree(work, ignore_errors=True)
        return log.name, None, str(problem).strip().splitlines()[0]


def _former(log: Path, gone: dict):
    """The name in *gone*, the lake's logs whose files are no more, that *log*
    had before: the same bytes, and perhaps more after them. The app names a
    split after its zone, and names it again when it knows better."""
    with open(log, "rb") as handle:
        session = handle.readline(4096).split(b",")[2:3]
    same = [name for name, row in gone.items()
            if [str(row["session_ms"]).encode()] == session and row["bytes"] <= log.stat().st_size
            and sha256(log, row["bytes"]) == row["sha256"]]
    return max(same, key=lambda name: gone[name]["bytes"], default=None)


def _run(jobs, workers: int):
    """What _convert_one gives for each job, as they are done."""
    if workers <= 1 or len(jobs) <= 1:
        yield from map(_convert_one, jobs)
        return
    # Not multiprocessing's Pool: it waits for ever for a worker that is killed
    with futures.ProcessPoolExecutor(min(workers, len(jobs))) as pool:
        names = {pool.submit(_convert_one, job): job[0].name for job in jobs}
        for done in futures.as_completed(names):
            try:
                yield done.result()
            except futures.process.BrokenProcessPool as problem:
                yield names[done], None, str(problem)


def _add(folder: Path, lake: Path, work: Path, workers: int, memory: str, threads: int, say) -> Report:
    report = Report()
    logs, report.parts = choose(folder)
    for log in folder.glob("*.log"):
        if log.name.lower() == GAME_LOG:
            say(f"left out: {log.name} is the game's own log, and this takes its splits")
    have = {}
    if any(lake.glob("log_id=*")):
        with _open(lake, mixed=True) as con:
            found = con.execute("SELECT * FROM logs")
            columns = [column[0] for column in found.description]
            have = {row["file"]: row for row in (dict(zip(columns, values)) for values in found.fetchall())}
    here = {log.name for log in logs} | set(report.parts)
    gone = {name: row for name, row in have.items() if name not in here and row.get("sha256")}
    number = max((row["log_id"] for row in have.values()), default=0)
    jobs = []
    for log in logs:
        row = have.get(log.name)
        if row and (row["bytes"], row["format"]) == (log.stat().st_size, FORMAT):
            continue
        if row is None:
            before = _former(log, gone)
            if before:
                say(f"{log.name} was {before} before")
                row = gone.pop(before)
        if row is None:
            number += 1
        n = row["log_id"] if row else number
        jobs.append((log, work / f"log-{n}", lake / f"log_id={n}", memory, threads))
    jobs.sort(key=lambda job: -job[0].stat().st_size)
    for name, row, problem in sorted(_run(jobs, workers), key=lambda result: result[0]):
        if problem is not None:
            report.failed[name] = problem
            continue
        report.converted.append(name)
        if row["bad_lines"]:
            say(f"{name}: {row['bad_lines']} lines without their type's fields, in bad_lines")
        if row["unknown_types"]:
            say(f"{name}: line types this does not know: {', '.join(row['unknown_types'])}")
    for name, whole in sorted(report.parts.items()):
        say(f"left out: {name} is the start of {whole}")
        # Only once the whole is in
        if name in have and whole not in report.failed:
            try:
                _put_aside(lake / f"log_id={have[name]['log_id']}", work)
            except OSError as problem:
                report.failed[name] = str(problem)
    # Tables of two formats are no lake: a column, or a rule, is not in both
    done = {home for log, _, home, *_ in jobs if log.name in report.converted}
    for name, row in have.items():
        home = lake / f"log_id={row['log_id']}"
        if row["format"] == FORMAT or home in done or not home.exists():
            continue
        try:
            if name in here:
                _put_aside(home, work)
                continue
            old = lake / f"format-{row['format']}"
            old.mkdir(exist_ok=True)
            home.rename(old / home.name)
            say(f"{name} has gone, and its tables are of an older format: they are now in {old.name}/{home.name}")
        except OSError as problem:
            report.failed[name] = str(problem)
    for name, problem in sorted(report.failed.items()):
        say(f"FAILED: {name}: {problem}")
    if any(lake.glob("log_id=*")):
        with _open(lake, mixed=True) as con:
            report.twice = con.execute("""
                WITH f AS (SELECT file, session_ms, from_ms FROM fights JOIN logs USING (log_id))
                SELECT a.file, b.file, count(*) FROM f a JOIN f b USING (session_ms, from_ms) WHERE a.file < b.file
                GROUP BY ALL ORDER BY ALL""").fetchall()
    for one, other, count in report.twice:
        say(f"WARNING: {count} fights are in the lake twice, from {one} and from {other}")
    say(f"{len(report.converted)} logs converted, {len(logs) - len(jobs)} already there, "
        f"{len(report.parts)} left out, {len(report.failed)} failed")
    return report


def not_in_a_checkout(path: Path):
    if any((parent / "src" / "esolog_tail.py").exists() for parent in (path, *path.parents)):
        raise SystemExit(f"{path} lies in a checkout of this public project, and it would hold players' names")


def add(folder, lake, workers: int = 1, memory: str = "2GB", threads: int = 2, say=print) -> Report:
    """Convert the logs of *folder* that *lake* does not have, by their size: a
    log only grows. One that has gone from the folder stays in the lake."""
    folder, lake = Path(folder), Path(lake).resolve()
    not_in_a_checkout(lake)
    lake.mkdir(parents=True, exist_ok=True)
    others = [path.name for path in lake.iterdir()
              if not path.name.startswith((".", "add.lock", "log_id=", "format-", "work-", "spill-"))]
    if others and not any(lake.glob("log_id=*")):
        raise SystemExit(f"{lake} holds other things ({', '.join(sorted(others)[:3])}): name a new or an empty folder")
    if os.name == "posix":
        lake.chmod(0o700)
    lock = lake / "add.lock"
    try:
        with open(lock, "x", encoding="ascii") as handle:
            handle.write(str(os.getpid()))
    except FileExistsError:
        raise SystemExit(f"another run is at work, or one was cut off: if none is, delete {lock} and any work-* "
                         "folder beside it") from None
    work = Path(tempfile.mkdtemp(prefix="work-", dir=lake))
    try:
        return _add(folder, lake, work, workers, memory, threads, say)
    finally:
        shutil.rmtree(work, ignore_errors=True)
        lock.unlink(missing_ok=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Split logs as Parquet tables, to ask in SQL. "
                                                 "The tables are described at the top of this file.")
    commands = parser.add_subparsers(dest="command", required=True)
    adding = commands.add_parser("add", help="convert the logs that are new or have grown")
    adding.add_argument("--logs", required=True, type=Path)
    adding.add_argument("--workers", type=int, default=1, help="logs at a time, --memory each")
    asking = commands.add_parser("query", help="print what a query gives, tab-separated")
    asking.add_argument("sql")
    for command in (adding, asking):
        command.add_argument("--lake", required=True, type=Path)
        command.add_argument("--memory", default="2GB")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if args.command == "add":
        report = add(args.logs, args.lake, args.workers, args.memory)
        return 1 if report.failed or report.twice else 0
    with connect(args.lake, args.memory) as con:
        result = con.execute(args.sql)
        print("\t".join(column[0] for column in result.description))
        while block := result.fetchmany(1000):
            for row in block:
                print("\t".join("" if value is None else str(value) for value in row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
