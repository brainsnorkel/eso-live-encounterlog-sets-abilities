#!/usr/bin/env python3
"""Check the hits and heals the fight re-reader keeps on players
(fight_reread.Hits, issue #446) against the engine on real split logs: a
local tool, like check_fight_reread.py, run after a change to the reader,
the death recap's rules or the engine's rules for a hit on a player.

    python -X utf8 scripts/check_replay_hits.py <log> [<log> ...] [--json OUT]

Each log is replayed as a review replays it (review_load.replay_log, the
app's default settings), and every fight with a locator is read back from
the log (read_fight). Then, per fight:

- every death recap the engine built is built again from the re-read
  hits on that player over the same window (death_recap.recap_rows), and
  the rows compared field by field (time, kind, result, source, ability
  id, amount, overflow, absorbed, health); the area classing is left out,
  as the window does not show it;
- each player's damage taken, absorbed and healing received over the
  fight (BEGIN_COMBAT to END_COMBAT) against the entry's 'taken' tally;
- each player's healing done against the entry's 'healing_done', from the
  re-read heals by that player's unit and their pets';
- the share of the ability ids hit or healed with that the entry's own
  tables name (the window names abilities from them).

It prints counts and zones only, never a player's name.
"""

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import death_recap
import fight_reread as fr
import review_load
from app_config import AppConfig
from app_startup import build_analyzer
from fight_locator import COMPANION, PET

FIELDS = ("offset_ms", "kind", "result", "source", "ability_id", "amount", "overflow",
          "absorbed", "health", "max_health")
HEALS = frozenset(death_recap.HEAL_RESULTS)
DAMAGE = frozenset(death_recap.KILLING_HIT_RESULTS)


def replay(path, scratch):
    cfg = scratch / "config.json"
    cfg.write_text(json.dumps({"log_path": "", "update": {"check_enabled": False},
                               "split": {"enabled": False}}), encoding="utf-8")
    return review_load.replay_log(build_analyzer(AppConfig(path=cfg).snapshot(), []), Path(path))[1]


def names_in(entry):
    """Ability ids the entry's tables name: taken, healing received, healing done."""
    named = set()
    for player in entry.players:
        taken = player.get("taken") or {}
        for row in taken.get("abilities") or ():
            named.add(str(row.get("id")))
        for group in [*(taken.get("sources") or ()), *(taken.get("healers") or ())]:
            for row in group.get("abilities") or ():
                named.add(str(row.get("id")))
        done = player.get("healing_done") or {}
        for row in done.get("abilities") or ():
            named.add(str(row.get("id")))
    return named


def unit_namer(locator, states):
    """The recap's names for a source unit id, from the unit table: a
    player's or an enemy's name, '' for a pet, a companion or no unit."""
    def name_of(source_id):
        if source_id == "0":
            return ""
        track = states.track_of(source_id)
        unit = track.unit if track is not None else None
        if unit is None:
            row = states._table.rows.get(source_id.encode(), ())
            unit = locator.units[max(row)[2]] if row else None
        return unit.name if unit is not None else ""
    return name_of


def check_fight(entry, states, tally):
    loc, hits = entry.locator, states.hits
    rows_of = {unit.key: index for index, unit in enumerate(loc.units)}
    name_of = unit_namer(loc, states)
    ability = lambda ability_id: ("", "")
    # Deaths
    for recap in entry.death_recaps or ():
        row = rows_of.get(str(recap.get("unit_id")))
        if row is None:
            tally["death: no row"] += 1
            continue
        died = loc.start_ms + int(recap.get("time_ms", 0))
        window = int(recap.get("window_ms") or death_recap.LEGACY_WINDOW_MS)
        events = hits.events(row, died - window, died + death_recap.KILLING_BLOW_GRACE_MS)
        mine = death_recap.recap_rows(events, died, name_of, ability)
        theirs = recap.get("events") or []
        if [tuple(r[f] for f in FIELDS) for r in mine] == [tuple(r[f] for f in FIELDS) for r in theirs]:
            tally["death: same rows"] += 1
        else:
            tally["death: rows differ"] += 1
            a = [tuple(r[f] for f in FIELDS) for r in mine]
            b = [tuple(r[f] for f in FIELDS) for r in theirs]
            if len(a) != len(b):
                tally["death: row count differs"] += 1
            ids = death_recap.recap_rows(events, died, lambda uid: uid, ability)
            for one, two, raw in zip(a, b, ids):
                for f, x, y in zip(FIELDS, one, two):
                    if x != y:
                        tally[f"death field differs: {f}"] += 1
                        if f == "source":
                            track = states.track_of(raw["source"])
                            kind = track.unit.kind if track is not None and track.unit else "none"
                            tally[f"  source differs: unit kind {kind}, mine {'empty' if not x else 'named'}, "
                                  f"engine's {'empty' if not y else 'named'}"] += 1
    # Totals over the fight
    part, result, hit, target = (hits.column(n) for n in ("part", "result", "hit", "target"))
    source_row = hits.column("source_row")
    owner_row = {index: rows_of.get(unit.owner) for index, unit in enumerate(loc.units)
                 if unit.kind == PET}
    taken, healed, absorbed, done = Counter(), Counter(), Counter(), Counter()
    for k in range(len(hits)):
        if part[k] != fr.FIGHT:
            continue
        name = fr.HIT_RESULTS[result[k]]
        if name in DAMAGE:
            taken[target[k]] += hit[k]
        elif name in HEALS:
            healed[target[k]] += hit[k]
            healer = source_row[k]
            owner = owner_row.get(healer)
            done[healer if owner is None else owner] += hit[k]
        elif name == "DAMAGE_SHIELDED":
            absorbed[target[k]] += hit[k]
    for player in entry.players:
        row = rows_of.get(str(player.get("unit_id")))
        if row is None:
            continue
        theirs = player.get("taken") or {}
        for what, mine, key in (("taken", taken, "total"), ("healed", healed, "healed"),
                                ("absorbed", absorbed, "absorbed")):
            want = int(theirs.get(key) or 0)
            got = mine.get(row, 0)
            tally[f"{what}: {'same' if got == want else 'differs'}"] += 1
            if got != want:
                tally[f"{what}: off by (sum)"] += abs(got - want)
                tally[f"{what}: of (sum)"] += want
        if loc.units[row].kind == COMPANION:
            continue   # a companion's row has no Healing tab figure
        hd = player.get("healing_done") or {}
        want = int(hd.get("landed") or 0)
        got = done.get(row, 0)
        tally[f"healing done: {'same' if got == want else 'differs'}"] += 1
        if got != want:
            tally["healing done: off by (sum)"] += abs(got - want)
            tally["healing done: of (sum)"] += want
    # Names: the entry's hit_abilities, and its other tables for comparison
    named = names_in(entry)
    carried = {str(k) for k in (getattr(entry, "hit_abilities", None) or {})}
    ability_col = hits.column("ability")
    ids = {str(ability_col[k]) for k in range(len(hits))}
    tally["ability ids hit, healed or shielded with"] += len(ids)
    tally["... named by hit_abilities"] += len(ids & carried)
    tally["... named by the entry's other tables"] += len(ids & named)
    for k in range(len(hits)):
        if str(ability_col[k]) not in carried:
            where = ("lead-in", "fight", "tail")[part[k]]
            tally[f"hit with no name: {fr.HIT_RESULTS[result[k]]} in the {where}"] += 1
    tally["hits kept"] += len(hits)
    tally["hit bytes"] += hits.nbytes()
    tally["state bytes"] += states.nbytes() - hits.nbytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--json")
    ap.add_argument("--scratch", default=str(Path.cwd() / "build" / "check-replay-hits"))
    args = ap.parse_args()
    scratch = Path(args.scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    tally = Counter()
    for log in args.logs:
        began = time.perf_counter()
        fights = replay(log, scratch)
        for entry in fights:
            loc = getattr(entry, "locator", None)
            if loc is None:
                continue
            try:
                states = fr.read_fight(loc, [fr.Place(Path(log), "split", None, 0)])
            except fr.NotOnDisk:
                tally["fight not found"] += 1
                continue
            tally["fights"] += 1
            check_fight(entry, states, tally)
        print(f"{Path(log).name}: {len(fights)} fights, {time.perf_counter() - began:.0f} s",
              flush=True)
    for key in sorted(tally):
        print(f"{key}: {tally[key]}")
    if args.json:
        Path(args.json).write_text(json.dumps(tally, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
