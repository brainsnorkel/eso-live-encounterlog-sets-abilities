#!/usr/bin/env python3
"""Check the buffs the fight re-reader gives the Fight replay
(fight_reread.FightStates.buffs, issue #678) against the engine on real
split logs: a local tool, like check_replay_hits.py, run after a change to
the reader, to replay_buffs.BUFFS or to the engine's rules for an effect's
copies (effect_rules).

    python -X utf8 scripts/check_replay_buffs.py <log> [<log> ...] [--json OUT]

Each log is replayed as a review replays it (review_load.replay_log) with
one rule on the group for each buff of BUFFS, of the same ids, in place of
the player's own, and every fight with a locator is read back from the log
(read_fight). Then each giver's copies on each player are held against the
engine's bars, in player-seconds: both have it, the engine alone (missed)
and the reader alone (extra). The engine knows the whole log up to the
fight, so what it has is taken as right. A pet's or a companion's copy is
its owner's on both sides.

The time missed is told apart by why:

- "no line in the range": the engine's copy began before the range the
  reader reads, and the reader has none from that giver on that player up
  to there. The known limit;
- "another giver": the reader has the buff on the player then, from
  somebody else;
- "other".

It prints figures by buff and by log's zone only, never a player's name.
"""

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import fight_reread as fr
import review_load
from app_config import AppConfig
from app_startup import build_analyzer
from effect_rules import EffectTracker, parse_rules
from replay_buffs import READ

RULES = "\n".join(f"{name} = {' '.join(map(str, ids))} on group" for name, ids, _icon in READ)
HAVE, MISSED, EXTRA = "both", "missed", "extra"


class Watched(EffectTracker):
    """The engine's tracker, which also keeps, beside each snapshot, its
    bars with every unit told as the player it is or belongs to, and its
    copies with when each really began."""

    def __init__(self, analyzer):
        super().__init__(parse_rules(RULES)[0])
        self.analyzer, self.taken = analyzer, []

    def player(self, unit_id):
        enc = self.analyzer.current_encounter
        found = enc.player_of(unit_id)
        if found is None:
            owner = enc.pet_ownership.get(unit_id)
            enemy = enc.enemies.get(unit_id)
            found = (enc.player_of(owner) if owner else None) or (enemy.owner_player if enemy is not None else None)
        return found.get_display_name() if found is not None else ""

    def snapshot(self, start_ms, end_ms, name_of=None, *args, **kwargs):
        out = super().snapshot(start_ms, end_ms, name_of, *args, **kwargs)
        mine = super().snapshot(start_ms, end_ms, self.player, *args, **kwargs)
        began = [(copy.index, self.player(copy.target), self.player(copy.source), copy.start)
                 for copy in self.copies_in(range(len(self.rules)), start_ms, end_ms)]
        self.taken.append((out, mine, began))
        return out


def replay(path, scratch):
    cfg = scratch / "config.json"
    cfg.write_text(json.dumps({"log_path": "", "update": {"check_enabled": False},
                               "split": {"enabled": False}}), encoding="utf-8")
    analyzer = build_analyzer(AppConfig(path=cfg).snapshot(), [])
    analyzer.effect_tracker = tracker = Watched(analyzer)
    fights = review_load.replay_log(analyzer, Path(path))[1]
    return [(entry, next((taken for taken in tracker.taken if taken[0] is entry.tracked), None))
            for entry in fights]


def union(spans):
    out = []
    for start, end in sorted(spans):
        if out and start <= out[-1][1]:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return out


def less(spans, others):
    """What of *spans* is in none of *others*, both unions."""
    out = []
    for start, end in spans:
        for lo, hi in others:
            if hi <= start or lo >= end:
                continue
            if lo > start:
                out.append([start, lo])
            start = max(start, hi)
        if start < end:
            out.append([start, end])
    return out


def length(spans):
    return sum(end - start for start, end in spans)


def by_key(held, key):
    found = {}
    for one in held:
        found.setdefault(key(one), []).append((one.start_ms, one.end_ms))
    return {who: union(spans) for who, spans in found.items()}


def check_fight(entry, taken, states, tally, seconds):
    locator = entry.locator
    named, bars, began = taken
    read = {buff.name: buff.held for buff in states.buffs}
    for index, (theirs, item) in enumerate(zip(named, bars)):
        name, held = item["name"], read.get(item["name"], ())
        for shown, one in zip(theirs["intervals"], item["intervals"]):
            tally["the engine's names of the players who had one: "
                  + ("the unit table's" if shown.target == one.target else "another")] += 1
        everyone = [by_key(side, lambda one: one.target) for side in (item["intervals"], held)]
        for target in {*everyone[0], *everyone[1]}:
            a, b = (side.get(target, []) for side in everyone)
            missed = length(less(a, b))
            seconds["has it", HAVE, name] += length(a) - missed
            seconds["has it", MISSED, name] += missed
            seconds["has it", EXTRA, name] += length(less(b, a))
        givers = [by_key(side, lambda one: (one.target, one.source)) for side in (item["intervals"], held)]
        same = True
        for who in {*givers[0], *givers[1]}:
            a, b = (side.get(who, []) for side in givers)
            missed, extra = less(a, b), less(b, a)
            seconds["from whom", HAVE, name] += length(a) - length(missed)
            seconds["from whom", MISSED, name] += length(missed)
            seconds["from whom", EXTRA, name] += length(extra)
            same &= not missed and not extra
            starts = [start for at, target, source, start in began if (at, target, source) == (index, *who)]
            for stretch in missed:
                other = length([stretch]) - length(less([stretch], everyone[1].get(who[0], [])))
                before = any(start < states.range_start_ms for start in starts)
                why = ("no line in the range" if stretch[0] == 0 and before else "other")
                seconds["why missed", "another giver's is read then", name] += other
                seconds["why missed", why, name] += length([stretch]) - other
            for stretch in extra:
                other = length([stretch]) - length(less([stretch], everyone[0].get(who[0], [])))
                seconds["why extra", "another giver's is the engine's then", name] += other
                why = "from the fight's start" if stretch[0] == 0 else "later"
                seconds["why extra", why, name] += length([stretch]) - other
        if item["intervals"] or held:
            tally["a buff in a fight: " + ("the same to the ms" if same else "differs")] += 1
    tally["copies read"] += sum(map(len, read.values()))
    tally["player-seconds in the fights"] += (locator.end_ms - locator.start_ms) * len(entry.players) // 1000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--json")
    ap.add_argument("--scratch", default=str(Path.cwd() / "build" / "check-replay-buffs"))
    args = ap.parse_args()
    scratch = Path(args.scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    tally, total = Counter(), Counter()
    for log in args.logs:
        began, seconds, fights = time.perf_counter(), Counter(), 0
        for entry, taken in replay(log, scratch):
            if getattr(entry, "locator", None) is None or taken is None:
                tally["fight with no locator or no rows"] += 1
                continue
            try:
                states = fr.read_fight(entry.locator, [fr.Place(Path(log), "split", None, 0)])
            except fr.NotOnDisk:
                tally["fight not found"] += 1
                continue
            fights += 1
            check_fight(entry, taken, states, tally, seconds)
        tally["fights"] += fights
        total.update(seconds)
        have, missed, extra = (sum(ms for (of, what, _name), ms in seconds.items() if (of, what) == ("has it", key))
                               for key in (HAVE, MISSED, EXTRA))
        print(f"{Path(log).stem.split('-', 1)[1]}: {fights} fights, {(have + missed) / 1000:.0f} s held, "
              f"{100 * missed / max(1, have + missed):.2f}% missed, {100 * extra / max(1, have + missed):.2f}% extra, "
              f"{time.perf_counter() - began:.0f} s", flush=True)
    for key in sorted(tally):
        print(f"{key}: {tally[key]}")
    for of in ("has it", "from whom"):
        print(f"\n{of}: player-seconds the engine has, % missed, % extra")
        for name in [*(name for name, _ids, _icon in READ), None]:
            have, missed, extra = (sum(ms for (o, w, n), ms in total.items() if (o, w) == (of, what)
                                       and name in (None, n)) for what in (HAVE, MISSED, EXTRA))
            if have + missed + extra:
                whole = max(1, have + missed)
                print(f"  {name or 'all':20} {whole / 1000:10.0f} {100 * missed / whole:7.2f} {100 * extra / whole:7.2f}")
    for of in ("why missed", "why extra"):
        causes = Counter()
        for (o, why, _name), ms in total.items():
            causes[why] += ms * (o == of)
        print(f"\n{of}: " + ", ".join(f"{why} {ms / 1000:.0f} s" for why, ms in causes.most_common() if ms))
    if args.json:
        Path(args.json).write_text(json.dumps({"tally": tally, "ms": {" | ".join(key): ms for key, ms in
                                                                      sorted(total.items())}}, indent=1),
                                   encoding="utf-8")


if __name__ == "__main__":
    main()
