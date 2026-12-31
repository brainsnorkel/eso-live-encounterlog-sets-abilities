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
- **The players met** are those who were there in the fights that the filters
  choose, not all of the session's.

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
import re
import sys
import webbrowser
from bisect import bisect_right
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import survey_lake

import fight_index
import gear_set_data

TEMPLATE = Path(__file__).with_suffix(".html")
OUTCOMES = ("kill", "wipe", "left", "unseen")
ROLES = {"D": "Damage dealer", "T": "Tank", "H": "Healer"}
# The app and the tables put a fight's start within this of each other (2,715
# of 2,751 boss fights on 31 December 2026)
NEAR_S = 1.5
# A group of more than this, at normal or veteran difficulty, is in a trial
SMALL_GROUP = 4
# Pieces on both bars from which a set counts as worn: monster sets and
# mythics have one or two
WORN_PIECES = 3
# Casts that say nothing of a build
BASIC = re.compile(r"(Light|Heavy) Attack|Swap Weapons|Roll Dodge|Bash$|Break Free|Block$|Sprint$|Restore (Health|Magicka|Stamina)")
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


def _own_row(line: dict, me: str) -> dict:
    return next((row for row in line["rows"] if row["handle"] == me), {})


def gather(con, lines, me: str) -> dict:
    """The page's data, from the tables and the *lines* of the app's record."""
    names, places, bosses, versions = Names(), Names(), Names(), Names()
    con.execute("""
        CREATE OR REPLACE TEMP TABLE mine AS SELECT log_id, unit_id, from_line, to_line FROM units
        WHERE is_local AND handle = ? ORDER BY log_id, from_line""", [me])
    con.execute("""
        CREATE OR REPLACE TEMP TABLE played AS SELECT f.* FROM fights f JOIN logs USING (log_id) SEMI JOIN mine USING (log_id)
        QUALIFY row_number() OVER (PARTITION BY session_ms, from_ms ORDER BY to_ms DESC, log_id) = 1
        ORDER BY log_id, from_line""")
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE renamed AS SELECT log_id, line_no, g.ability_id::INTEGER AS ability_id, g.name AS name
        FROM (SELECT log_id, line_no, {survey_lake.fields_of('ABILITY_INFO')} AS g FROM other_lines
              WHERE line_type = 'ABILITY_INFO')
        WHERE (log_id, g.ability_id::INTEGER) IN (SELECT (log_id, ability_id) FROM abilities WHERE len(names) > 1)""")
    logs = con.execute("""
        SELECT log_id, session_ms / 1000.0, (session_ms + last_ms) / 1000.0, game_version FROM logs
        SEMI JOIN mine USING (log_id) ORDER BY session_ms, log_id""").fetchall()
    pulls = _own_pulls(lines, me, [(start, end) for _, start, end, _ in logs])
    pull_starts = [line["start_s"] for line in pulls]

    sizes = {}
    for line in pulls:
        if line["difficulty"] in ("NORMAL", "VETERAN"):
            sizes.setdefault(line["zone"], []).append(line["players"])
    trials = {zone for zone, some in sizes.items() if sorted(some)[len(some) // 2] > SMALL_GROUP}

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
    # A visit: one place at one difficulty in one role, in one log. Every fact
    # but a pull belongs to one, and the page's filters choose visits
    visits, visit_at, visit_of, fights = [], {}, {}, []
    for log_id, fight, zone, difficulty, from_ms, to_ms in con.execute("""
            SELECT log_id, fight, coalesce(zone, ''), coalesce(difficulty, ''), from_ms, to_ms
            FROM played ORDER BY log_id, fight""").fetchall():
        start, end, version = session[log_id]
        at = start + from_ms / 1000
        near = pull_near(at, start, end)
        role = _own_row(near, me).get("role", "") if near else ""
        key = (log_id, places(zone or "Unknown"), difficulty.title() if difficulty != "NONE" else "", role)
        if key not in visit_at:
            visit_at[key] = len(visits)
            visits.append([round(at), key[1], key[2], role, version, set()])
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
            SELECT c.log_id, fight, ms, action_result, {name} FROM (
                {inside('combat_event', 'on_unit_id', 'c.ms, c.action_result', f'c.action_result IN ({died})')}) {named}
            ORDER BY 1, ms""").fetchall():
        at = session[log_id][0] + ms / 1000
        what = "A fall or the like" if result == "KILLED_BY_SUBZONE" else ability or "Unknown"
        deaths.append([visit_of[log_id, fight], round(at), names(what), boss_at(at)])

    hits = Counter()
    when = {}
    for log_id, fight, ability, value, ms in con.execute(f"""
            SELECT c.log_id, fight, coalesce({name}, 'Unknown'), max(hit_value), arg_max(ms, hit_value) FROM (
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
    for log_id, fight, ability, count in con.execute(f"""
            SELECT c.log_id, fight, {name}, count(*) FROM (
                {inside('begin_cast', 'source_unit_id', 'c.ms', 'true')}) {named}
            GROUP BY ALL ORDER BY ALL""").fetchall():
        if ability and not BASIC.match(ability):
            casts[visit_of[log_id, fight], names(ability)] += count

    worn = Counter()
    for log_id, fight, seconds, sets in con.execute(f"""
            WITH pieces AS (
                SELECT g.log_id, g.line_no, g.set_id FROM gear g
                ASOF JOIN mine m ON m.log_id = g.log_id AND m.unit_id = g.unit_id AND g.line_no >= m.from_line
                WHERE g.line_no < m.to_line AND g.set_id > 0 AND g.slot NOT IN ('COSTUME', 'POISON', 'BACKUP_POISON')
                GROUP BY ALL HAVING count(DISTINCT g.slot) >= {WORN_PIECES}),
            outfits AS (SELECT log_id, line_no, list(set_id ORDER BY set_id) AS sets FROM pieces GROUP BY ALL)
            SELECT f.log_id, f.fight, (f.to_ms - f.from_ms) / 1000.0, o.sets
            FROM played f ASOF JOIN outfits o ON o.log_id = f.log_id AND f.to_line > o.line_no ORDER BY 1, 2""").fetchall():
        titles = {gear_set_data.get_set_name_by_id(str(number)) or f"Set {number}" for number in sets}
        for title in {title.removeprefix("Perfected ") for title in titles}:
            worn[visit_of[log_id, fight], names(title)] += seconds

    people = Names()
    for log_id, fight, handle in con.execute("""
            SELECT DISTINCT f.log_id, f.fight, u.handle FROM played f JOIN units u
            ON u.log_id = f.log_id AND u.from_line < f.to_line AND u.to_line > f.from_line
            WHERE u.unit_type = 'PLAYER' AND NOT u.is_local AND u.handle NOT IN ('', ?) ORDER BY 1, 2, 3""", [me]).fetchall():
        visits[visit_of[log_id, fight]][5].add(people(handle))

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
