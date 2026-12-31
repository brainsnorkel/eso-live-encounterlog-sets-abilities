#!/usr/bin/env python3
"""
One web page about the logging player's year, from a folder of split logs.

For the maintainers, each on their own logs. The app neither ships nor needs
it. It brings the survey tables up to date (scripts/survey_lake.py), asks them
its questions, and writes ``dashboard.html`` beside them: one file that needs
no server and no network, with filters for the period, the place and the role.

    pip install -r requirements-survey.txt
    python scripts/splits_dashboard.py --logs D:/esologs/splits --lake D:/esologs/lake

Where a figure comes from:

- **Kills, wipes, a boss's health left, dps and roles** are the app's own, from
  its record of boss fights (``fights.jsonl``, src/fight_index.py). The tables
  cannot tell a kill from a wipe, and the page must not contradict the app.
  Without that file the page says how to build it. Only fights inside a session
  of the tables are taken, so another player's folder gets no figures of ours.
- **All else** is from the tables. Their fights are the game's own, from
  BEGIN_COMBAT to END_COMBAT, and everything but the pulls is counted inside
  them. A fight's role is that of the nearest boss fight in its session.
- **What killed the player** is the ability that the log's own line of the death
  names. A fall has no name.
- **A pull that the game cut in two**, as when the player dies in it, is one
  pull, as in the app's own counts: with the end of its last part.
- **A fight that two logs hold** counts once, from the log that has more of it.
- **An ability's name** is the last that the log gave its id: the id of a
  scribed skill has another name for each script that somebody in the group had.
- **Casts** are presses, counted by the app's own recorder (src/casts.py): the
  game writes two lines for some casts, a line a second for some procs, and
  none for the Arcanist's Fatecarver.
- **The players met** are those who were there in the fights that the filters
  choose, not all of the session's.
- **A trial** is a zone of the app's list (group_issues.TRIAL_ZONE_IDS).

Whose year: the handle that logged the most sessions, or ``--me``. A log can add
that player many times (up to 28 times in the maintainer's), so each line is
held to one stay of the unit: joined by unit alone, casts counted 2.5 times.

**No other player is named in the page.** They are numbers in it, so that it
can count how many were met in a period. The own handle is left out unless
``--me-shown``. What the page holds is still a record of one person's evenings:
it is not written into a checkout of this project.
"""

import argparse
import json
import sys
import webbrowser
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import survey_lake

import casts as cast_rules
import fight_index
import gear_set_data
from group_issues import TRIAL_ZONE_IDS

TEMPLATE = Path(__file__).with_suffix(".html")
OUTCOMES = ("kill", "wipe", "left", "unseen")
ROLES = {"D": "Damage dealer", "T": "Tank", "H": "Healer"}
# The app and the tables put a fight's start within this of each other (2,715
# of 2,751 boss fights on 31 December 2026)
NEAR_S = 1.5
# An evening goes on until this hour, as on the page
EVENING_ENDS = 6
# Pieces on both bars from which a set counts as worn: monster sets and
# mythics have one or two
WORN_PIECES = 3
HITS_KEPT = 5
DAMAGE = "('DAMAGE', 'CRITICAL_DAMAGE', 'DOT_TICK', 'DOT_TICK_CRITICAL', 'BLOCKED_DAMAGE')"


class Names:
    """Names as numbers, in the order they came."""

    def __init__(self):
        self.list, self._at = [], {}

    def __call__(self, name) -> int:
        name = str(name)
        if name not in self._at:
            self._at[name] = len(self.list)
            self.list.append(name)
        return self._at[name]


def main_handle(con) -> str:
    found = con.execute("SELECT handle FROM units WHERE is_local AND handle <> '' GROUP BY 1 "
                        "ORDER BY count(DISTINCT log_id) DESC, 1 LIMIT 1").fetchone()
    if not found:
        raise SystemExit("no log names the player who made it")
    return found[0]


def _own_pulls(lines, me: str, sessions) -> list[dict]:
    """The app's boss fights that *me* logged inside one of *sessions*, in order."""
    spans = sorted((start, end) for start, end in sessions)
    starts = [start for start, _ in spans]
    kept = []
    for line in lines:
        at = bisect_right(starts, line["start_s"] + NEAR_S)
        if line.get("local") == me and any(line["start_s"] <= end + NEAR_S for _, end in spans[:at]):
            kept.append(line)
    return sorted(kept, key=lambda line: line["start_s"])


def _evening(at: float) -> str:
    """The day an evening began, in this computer's time zone, as the page has it."""
    return datetime.fromtimestamp(at - EVENING_ENDS * 3600, timezone.utc).astimezone().strftime("%Y-%m-%d")


def _presses(con, name_at):
    """(log, fight, skill) for each skill that the player of ``mine`` pressed in
    a fight of ``played``. Their attacks, dodges, synergies, potions and the
    like (casts.EXTRA_KINDS) are left out, and so are procs."""
    fights, bars = defaultdict(list), defaultdict(list)
    for log_id, *fight in con.execute("SELECT log_id, fight, from_ms, to_ms, to_line FROM played ORDER BY ALL").fetchall():
        fights[log_id].append(fight)
    for log_id, *info in con.execute("""
            SELECT p.log_id, p.line_no, p.front_bar, p.back_bar FROM player_info p
            ASOF JOIN mine m ON m.log_id = p.log_id AND m.unit_id = p.unit_id AND p.line_no >= m.from_line
            WHERE p.line_no < m.to_line AND len(p.front_bar) + len(p.back_bar) > 0 ORDER BY 1, 2""").fetchall():
        bars[log_id].append(info)
    lines = con.execute(f"""
        WITH own AS (
            SELECT c.log_id, c.line_no, c.ms, c.cast_track_id, c.ability_id FROM begin_cast c
            ASOF JOIN mine m ON m.log_id = c.log_id AND m.unit_id = c.source_unit_id AND c.line_no >= m.from_line
            WHERE c.line_no < m.to_line
            UNION ALL
            SELECT c.log_id, c.line_no, c.ms, c.cast_track_id, c.ability_id FROM effect_changed c
            ASOF JOIN mine m ON m.log_id = c.log_id AND m.unit_id = c.source_unit_id AND c.line_no >= m.from_line
            WHERE c.line_no < m.to_line AND c.change_type = 'GAINED' AND c.ability_id IN ({", ".join(cast_rules.CHANNEL_EFFECTS)}))
        SELECT * FROM (
            SELECT *, '' AS ended FROM own
            UNION ALL
            SELECT log_id, line_no, ms, cast_track_id, 0, end_reason FROM end_cast SEMI JOIN own USING (log_id, cast_track_id)
            WHERE end_reason <> 'PLAYER_CANCELLED')
        ORDER BY log_id, line_no""").fetchall()
    for log_id, some in groupby(lines, key=lambda line: line[0]):
        recorder = cast_rules.CastRecorder()
        for _, _, ms, track, ability_id, ended in some:
            if ended:
                recorder.note_end(str(track), ms, ended)
            else:
                ability_id = str(ability_id)
                recorder.note_cast("me", str(track), cast_rules.CHANNEL_EFFECTS.get(ability_id, ability_id), ms)
        for fight, from_ms, to_ms, to_line in fights[log_id]:
            at = bisect_right([info[0] for info in bars[log_id]], to_line) - 1
            slots = [[{"id": str(ability_id)} for ability_id in bar] for bar in bars[log_id][at][1:]] if at >= 0 else []
            slotted = cast_rules.on_bars(recorder.procs_of("me"), slots, lambda number, log=log_id, ms=to_ms: name_at(log, int(number), ms))
            for ms, ability_id, *_ in recorder.cast_records("me", from_ms, to_ms, slotted):
                if cast_rules.kind_of(ability_id) is None:
                    # A log can name Fatecarver's effects and not the skill
                    ids = [ability_id, *(effect for effect, skill in cast_rules.CHANNEL_EFFECTS.items() if skill == ability_id)]
                    yield log_id, fight, next(filter(None, (name_at(log_id, int(number), ms) for number in ids)), "Unknown")


def _own_row(line: dict, me: str) -> dict:
    return next((row for row in line["rows"] if row["handle"] == me), {})


def gather(con, lines, me: str) -> dict:
    """The page's data, from the tables and the *lines* of the app's record."""
    names, places, bosses, versions, trials = Names(), Names(), Names(), Names(), set()
    con.execute("""
        CREATE OR REPLACE TEMP TABLE mine AS SELECT log_id, unit_id, from_line, to_line FROM units
        WHERE is_local AND handle = ? ORDER BY log_id, from_line""", [me])
    con.execute("""
        CREATE OR REPLACE TEMP TABLE played AS SELECT f.* FROM fights f JOIN logs USING (log_id) SEMI JOIN mine USING (log_id)
        QUALIFY row_number() OVER (PARTITION BY session_ms, from_ms ORDER BY to_ms DESC, log_id) = 1
        ORDER BY log_id, from_line""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE renamed AS SELECT log_id, line_no, ms, g.ability_id::INTEGER AS ability_id, g.name AS name
        FROM (SELECT log_id, line_no, ms, {survey_lake.fields_of('ABILITY_INFO')} AS g FROM other_lines
              WHERE line_type = 'ABILITY_INFO')
        WHERE (log_id, g.ability_id::INTEGER) IN (SELECT (log_id, ability_id) FROM abilities WHERE len(names) > 1)""")
    logs = con.execute("""
        SELECT log_id, session_ms / 1000.0, (session_ms + last_ms) / 1000.0, game_version FROM logs
        SEMI JOIN mine USING (log_id) ORDER BY session_ms, log_id""").fetchall()
    pulls = _own_pulls(lines, me, [(start, end) for _, start, end, _ in logs])
    pull_starts = [line["start_s"] for line in pulls]

    called = {(log_id, number): name for log_id, number, name in con.execute(
        "SELECT log_id, ability_id, name FROM abilities SEMI JOIN mine USING (log_id)").fetchall()}
    renamed = defaultdict(list)
    for log_id, number, ms, name in con.execute("SELECT log_id, ability_id, ms, name FROM renamed ORDER BY log_id, line_no").fetchall():
        renamed[log_id, number].append((ms, name))

    def name_at(log_id: int, number: int, ms: int) -> str:
        """An ability's name at a moment of a log, '' when the log gives none."""
        given = renamed.get((log_id, number))
        before = bisect_right(given, ms, key=lambda pair: pair[0]) if given else 0
        return given[before - 1][1] if before else called.get((log_id, number)) or ""

    def pull_near(at: float, start: float, end: float):
        """The boss fight of the session nearest to a moment."""
        i = bisect_right(pull_starts, at)
        near = [line for line in pulls[max(i - 1, 0):i + 1] if start - NEAR_S <= line["start_s"] <= end + NEAR_S]
        return min(near, key=lambda line: abs(line["start_s"] - at), default=None)

    def boss_at(at: float) -> int:
        i = bisect_right(pull_starts, at + NEAR_S) - 1
        inside = i >= 0 and pulls[i]["end_s"] is not None and at <= pulls[i]["end_s"] + NEAR_S
        return bosses(_boss(pulls[i])) if inside else -1

    session = {log_id: (start, end, versions(fight_index.short_version(version))) for log_id, start, end, version in logs}
    # A visit: one place at one difficulty in one role on one evening, in one
    # log. Every fact but a pull belongs to one, and the page's filters choose
    # visits: a period begins with an evening, so none lies on both its sides
    visits, visit_at, visit_of, fights = [], {}, {}, []
    for log_id, fight, zone_id, zone, difficulty, from_ms, to_ms in con.execute("""
            SELECT log_id, fight, zone_id, coalesce(zone, ''), coalesce(difficulty, ''), from_ms, to_ms
            FROM played ORDER BY log_id, fight""").fetchall():
        start, end, version = session[log_id]
        at = start + from_ms / 1000
        near = pull_near(at, start, end)
        role = _own_row(near, me).get("role", "") if near else ""
        if str(zone_id) in TRIAL_ZONE_IDS:
            trials.add(zone)
        key = (log_id, _evening(at), places(zone or "Unknown"), difficulty.title() if difficulty != "NONE" else "", role)
        if key not in visit_at:
            visit_at[key] = len(visits)
            visits.append([round(at), *key[2:], version, set()])
        visit_of[log_id, fight] = visit_at[key]
        fights.append([visit_at[key], round(at), round((to_ms - from_ms) / 1000, 1)])

    def inside(table: str, unit: str, columns: str, where: str) -> str:
        """The lines of *table* about the player's own *unit*, with their fight."""
        return f"""
            SELECT c.log_id, c.line_no, c.ability_id, f.fight, {columns} FROM {table} c
            ASOF JOIN mine m ON m.log_id = c.log_id AND m.unit_id = c.{unit} AND c.line_no >= m.from_line
            ASOF JOIN played f ON f.log_id = c.log_id AND c.line_no >= f.from_line
            WHERE c.line_no < m.to_line AND c.line_no < f.to_line AND {where}"""

    name = "coalesce(r.name, a.name)"
    named = """c LEFT JOIN abilities a ON a.log_id = c.log_id AND a.ability_id = c.ability_id
            ASOF LEFT JOIN renamed r ON r.log_id = c.log_id AND r.ability_id = c.ability_id AND c.line_no >= r.line_no"""
    died = ", ".join(f"'{result}'" for result in survey_lake.DEATH_RESULTS)
    deaths = []
    for log_id, fight, ms, result, ability in con.execute(f"""
            SELECT c.log_id, fight, c.ms, action_result, {name} FROM (
                {inside('combat_event', 'on_unit_id', 'c.ms, c.action_result', f'c.action_result IN ({died})')}) {named}
            ORDER BY 1, 3""").fetchall():
        at = session[log_id][0] + ms / 1000
        what = "A fall or the like" if result == "KILLED_BY_SUBZONE" else ability or "Unknown"
        deaths.append([visit_of[log_id, fight], round(at), names(what), boss_at(at)])

    hits = Counter()
    when = {}
    for log_id, fight, ability, value, ms in con.execute(f"""
            SELECT c.log_id, fight, coalesce({name}, 'Unknown'), max(hit_value), arg_max(c.ms, hit_value) FROM (
                {inside('combat_event', 'source_unit_id', 'c.ms, c.hit_value',
                        f'NOT c.target_is_source AND c.action_result IN {DAMAGE}')}) {named}
            GROUP BY ALL ORDER BY ALL""").fetchall():
        key = (visit_of[log_id, fight], ability)
        if value > hits[key]:
            hits[key], when[key] = value, round(session[log_id][0] + ms / 1000)
    # The largest of a period are among the largest of its visits
    best = {}
    for (visit, ability), value in sorted(hits.items(), key=lambda item: -item[1]):
        best.setdefault(visit, []).append([visit, names(ability), value, when[visit, ability]])
    hits = [row for visit in sorted(best) for row in best[visit][:HITS_KEPT]]

    casts = Counter()
    for log_id, fight, ability in _presses(con, name_at):
        casts[visit_of[log_id, fight], names(ability)] += 1

    # A perfected set counts with the plain one, before the pieces are counted
    con.execute("CREATE OR REPLACE TEMP TABLE families (set_id INTEGER, title VARCHAR)")
    for number, in con.execute("SELECT DISTINCT set_id FROM gear WHERE set_id > 0").fetchall():
        title = gear_set_data.get_set_name_by_id(str(number)) or f"Set {number}"
        con.execute("INSERT INTO families VALUES (?, ?)", [number, title.removeprefix("Perfected ")])
    worn = Counter()
    for log_id, fight, seconds, sets in con.execute(f"""
            WITH pieces AS (
                SELECT g.log_id, g.line_no, s.title, count(DISTINCT g.slot) AS pieces FROM gear g
                ASOF JOIN mine m ON m.log_id = g.log_id AND m.unit_id = g.unit_id AND g.line_no >= m.from_line
                LEFT JOIN families s USING (set_id)
                WHERE g.line_no < m.to_line AND g.slot NOT IN ('COSTUME', 'POISON', 'BACKUP_POISON') GROUP BY ALL),
            -- One with no such set as well: it ends the outfit before it
            outfits AS (SELECT log_id, line_no, list(title) FILTER (title IS NOT NULL AND pieces >= {WORN_PIECES}) AS sets
                        FROM pieces GROUP BY ALL)
            SELECT f.log_id, f.fight, (f.to_ms - f.from_ms) / 1000.0, o.sets
            FROM played f ASOF JOIN outfits o ON o.log_id = f.log_id AND f.to_line > o.line_no ORDER BY 1, 2""").fetchall():
        for title in sorted(sets or ()):
            worn[visit_of[log_id, fight], names(title)] += seconds

    # Who was there, as the app has it (src/presence.py): the line that ends a
    # player's stay can come fights after they left. A PLAYER_INFO came for
    # them in the fight, or they came or cast in it; with no PLAYER_INFO for
    # anyone the lack of one says nothing
    people = Names()
    for log_id, fight, handle in con.execute("""
            WITH told AS (
                SELECT DISTINCT p.log_id, f.fight, p.unit_id FROM player_info p
                ASOF JOIN played f ON f.log_id = p.log_id AND p.line_no >= f.from_line WHERE p.line_no < f.to_line),
            cast_in AS (
                SELECT DISTINCT c.log_id, f.fight, c.source_unit_id AS unit_id FROM begin_cast c
                ASOF JOIN played f ON f.log_id = c.log_id AND c.line_no >= f.from_line WHERE c.line_no < f.to_line)
            SELECT DISTINCT f.log_id, f.fight, u.handle FROM played f JOIN units u
            ON u.log_id = f.log_id AND u.from_line < f.to_line AND u.to_line > f.from_line
            WHERE u.unit_type = 'PLAYER' AND NOT u.is_local AND u.handle NOT IN ('', ?) AND (
                u.from_line >= f.from_line OR (f.log_id, f.fight) NOT IN (SELECT (log_id, fight) FROM told)
                OR (f.log_id, f.fight, u.unit_id) IN (SELECT (log_id, fight, unit_id) FROM told)
                OR (f.log_id, f.fight, u.unit_id) IN (SELECT (log_id, fight, unit_id) FROM cast_in))
            ORDER BY 1, 2, 3""", [me]).fetchall():
        visits[visit_of[log_id, fight]][5].add(people(handle))

    trials.update(line["zone"] for line in pulls if str(line["zone_id"]) in TRIAL_ZONE_IDS)
    own = [_pull(parts, me, places, bosses, versions) for parts in _joined(pulls)]
    return {
        "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "logs": len(logs), "outcomes": OUTCOMES, "roles": ROLES,
        "names": names.list, "places": [[place, place in trials] for place in places.list],
        "versions": versions.list,
        "visits": [[*visit[:5], sorted(visit[5])] for visit in visits],
        "fights": fights, "deaths": deaths, "hits": hits,
        "casts": [[*key, count] for key, count in casts.items()],
        "worn": [[*key, round(seconds)] for key, seconds in worn.items()],
        "pulls": own, "bosses": bosses.list,
    }


def _boss(line: dict) -> str:
    encounter = fight_index._encounter(str(line.get("zone_id") or ""), line)
    return encounter.name if encounter else line["boss"]


def _names(line: dict) -> set[str]:
    return {_boss(line), *(line.get("bosses") or [line["boss"]])}


def _joined(lines) -> list[list[dict]]:
    """The pulls that the boss fights make, each a list of one or more: as
    pull_outcome.pulls joins those that the game cut in two. The app's record
    can hold a fight twice, as an older version of it cut it; the second then
    goes on from the first as well, and is no pull of its own."""
    pulls = []
    for line in lines:
        before = pulls[-1][-1] if pulls else None
        if line.get("continues") and before and _names(line) & _names(before):
            pulls[-1].append(line)
        else:
            pulls.append([line])
    return pulls


def _pull(parts: list[dict], me: str, places, bosses, versions) -> list:
    """The page's row of a pull: it began as its first part and ended as its last."""
    first, line = parts[0], parts[-1]
    row = _own_row(line, me)
    outcome = OUTCOMES.index(line["outcome"]) if line["outcome"] in OUTCOMES else OUTCOMES.index("unseen")
    return [round(first["start_s"]), places(line["zone"] or "Unknown"),
            line["difficulty"].title() if line["difficulty"] != "NONE" else "", row.get("role", ""),
            versions(fight_index.short_version(line["game"])), bosses(_boss(first)), outcome, line["health_left"],
            line["duration_s"] if line is first else round(line["end_s"] - first["start_s"], 1), row.get("boss_dps", 0), line["group_boss_dps"],
            # A cut pull's dps is that of its last part: not to be compared
            int(any(part.get("cut") or part.get("continues") for part in parts))]


def page(data: dict) -> str:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return TEMPLATE.read_text(encoding="utf-8").replace("/*DATA*/", text.replace("</", "<\\/"))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="One web page about the logging player's year, from split logs.")
    parser.add_argument("--lake", required=True, type=Path, help="the survey tables; made when missing")
    parser.add_argument("--logs", type=Path, help="the folder of splits; without it the tables are taken as they are")
    parser.add_argument("--out", type=Path, help="the page (default: dashboard.html in the lake's folder)")
    parser.add_argument("--fights", type=Path, help="the app's fights.jsonl (default: where the app keeps it)")
    parser.add_argument("--me", help="the player's handle (default: the one who logged most)")
    parser.add_argument("--me-shown", action="store_true", help="put that handle on the page")
    parser.add_argument("--workers", type=int, default=1, help="logs at a time")
    parser.add_argument("--no-open", action="store_true", help="only write the page")
    args = parser.parse_args(argv)
    out = (args.out or args.lake / "dashboard.html").resolve()
    survey_lake.not_in_a_checkout(out)
    failed = survey_lake.add(args.logs, args.lake, args.workers).failed if args.logs else {}
    if args.fights is None:
        import app_config
        args.fights = fight_index.index_path(app_config.default_config_path())
    index = fight_index.FightIndex(args.fights)
    index.load()
    with survey_lake.connect(args.lake) as con:
        me = args.me or main_handle(con)
        data = gather(con, index.lines.values(), me)
    data["unread"] = len(failed)
    if args.me_shown:
        data["me"] = me
    out.write_text(page(data), encoding="utf-8", newline="\n")
    print(f"{out}: {data['logs']} logs, {len(data['fights'])} fights, {len(data['pulls'])} boss pulls of the app's record")
    if not data["pulls"]:
        print(f"no boss fights of this player in {args.fights}: build the fight history in the app for kills, wipes and dps")
    if not args.no_open:
        webbrowser.open(out.as_uri())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
