#!/usr/bin/env python3
"""Hold every fight of a set of logs to rules that are true whatever the
right answer is (issue #390, part 2).

The replay check (replay_compare.py) says that a change alters no result. It
cannot say that a result is right. This asks for less, and of every fight: an
uptime is never over 100%, the players' damage adds up to the group's, nobody
is dead for longer than the fight. A rule that a fight breaks is a wrong
figure, or a rule that was thought to hold and does not: either is worth
knowing, and each break is read in the code before it is called a fault.

    python scripts/check_fight_rules.py --set quick --logs D:/esologs/splits
    python scripts/check_fight_rules.py --set full --logs D:/esologs/splits --where

The fights are the ones replay_compare.py keeps in its cache, so a run after
a replay check of the same tree replays nothing. Logs are only read.

The report holds counts and the rules' names, and no name of a player. With
--where it names the log and the number of the fight of each break, and the
figures that broke the rule, for a look on the maintainer's own machine: that
part is not for a pull request or an issue.

Exit status: 0 when every rule holds, 1 when one is broken or a replay
failed, 2 when the check could not be made.
"""
import argparse
import collections
import importlib.util
import math
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
# The whole group's shares are sums of rounded figures
PERCENT_SLACK = 0.5
# A death logged this soon after END_COMBAT is the fight's
# (esolog_tail.LATE_DEATH_GRACE_MS)
LATE_DEATH_MS = 1000


def _replay_compare():
    if "replay_compare" in sys.modules:
        return sys.modules["replay_compare"]
    spec = importlib.util.spec_from_file_location("replay_compare", HERE / "replay_compare.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["replay_compare"] = module
    spec.loader.exec_module(module)
    return module


RULES = {}


def rule(name):
    """Register a check: a generator over one fight's fields (as
    replay_compare.entry_fields writes them) that yields the figures of
    each break, with no player's name in them."""
    def keep(check):
        RULES[name] = check
        return check
    return keep


def _rows(fight):
    """The players' rows, without the companions."""
    return [row for row in fight["players"] if not row.get("companion")]


def _fight_ms(fight):
    return fight["duration_s"] * 1000


def _numbers(value, path=""):
    """Every number below *value* with the path to it."""
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        yield path, value
    elif isinstance(value, dict):
        if "__float__" in value:
            yield path, float(value["__float__"])
            return
        for key, item in value.items():
            # A key can be a name (a boss's, an effect's): the path says only where it is
            yield from _numbers(item, f"{path}.{key if key.isidentifier() and key.islower() else '*'}")
    elif isinstance(value, list):
        for item in value:
            yield from _numbers(item, path + "[]")


# ------------------------------------------------------------- any number --

@rule("every figure is a finite number")
def finite(fight):
    for path, number in _numbers({key: value for key, value in fight.items() if key != "locator"}):
        if not math.isfinite(number):
            yield f"{path} is {number}"


NEVER_NEGATIVE = ("damage", "healing", "healing_done", "taken", "casts", "dps", "boss_dps", "dmg_pct", "boss_pct")


@rule("no damage, heal or count is negative")
def not_negative(fight):
    for name in ("duration_s", "dps_time_s", "boss_dps_time_s", "group_dps", "group_boss_dps", "deaths"):
        if fight[name] < 0:
            yield f"{name} is {fight[name]}"
    for row in fight["players"]:
        for name in NEVER_NEGATIVE:
            for path, number in _numbers(row.get(name), name):
                # Offsets into the fight: an effect's tail can be dated before its start
                if number < 0 and not path.endswith(("first_ms", "last_ms", "first_s", "last_s")):
                    yield f"{path} is {number}"


# ----------------------------------------------------------------- times --

@rule("the dps time starts no sooner than 10 s before the fight")
def dps_window(fight):
    # The group's hits of the 10 s before BEGIN_COMBAT count (waiting_hits), and
    # those after the end while the group fights on, so it can outlast the fight
    windows = [fight["damage_series"]["window"], fight["damage_series"]["boss_window"]] if fight["damage_series"] else []
    for window in [*windows, *(row["damage"]["window"] for row in fight["players"])]:
        if window["first_ms"] is None:
            continue
        if window["first_ms"] < -10_000 or window["last_ms"] - window["first_ms"] != window["span_ms"]:
            yield f"from {window['first_ms']} to {window['last_ms']} ms, a span of {window['span_ms']} ms"


@rule("a dps is the damage over the dps time")
def dps_quotient(fight):
    for row in fight["players"]:
        damage = row["damage"]
        for figure, total, window in (("dps", "total", "window"), ("boss_dps", "boss", "boss_window")):
            # A window is a second at the least, so that a lone hit has a dps
            wanted = damage[total] / max(damage[window]["span_ms"] / 1000, 1.0)
            if abs(row[figure] - wanted) > 0.01:
                yield f"{figure} {row[figure]:.1f}, by the damage and the span {wanted:.1f}"


@rule("nobody is dead for longer than the fight")
def time_dead(fight):
    for down in fight["time_dead"].values():
        if not 0 <= down <= _fight_ms(fight) + 1:
            yield f"{down} ms dead in a fight of {_fight_ms(fight):.0f} ms"


@rule("a death is in the fight, or just after its end")
def death_time(fight):
    for recap in fight["death_recaps"]:
        if not 0 <= recap["time_ms"] <= _fight_ms(fight) + LATE_DEATH_MS + 1:
            yield f"a death at {recap['time_ms']} ms of {_fight_ms(fight):.0f} ms"


@rule("a spell of an effect ends after it starts and is in the fight")
def intervals(fight):
    """The timeline's rows are the tracked effects' (issue #423), so their
    spans are the only ones to check."""
    for item in fight["tracked"]:
        for span in item["intervals"]:
            if not 0 <= span["start_ms"] <= span["end_ms"] <= _fight_ms(fight) + 1:
                yield f"tracked: {span['start_ms']} to {span['end_ms']} ms of {_fight_ms(fight):.0f} ms"


@rule("an uptime is the share of the fight its spells cover")
def uptime(fight):
    for item in fight["tracked"]:
        if item["kind"] != "uptime" or not fight["duration_s"]:
            continue
        covered, reached = 0, 0
        for start, end in sorted((span["start_ms"], span["end_ms"]) for span in item["intervals"]):
            covered += max(0, end - max(start, reached))
            reached = max(reached, end)
        wanted = 100 * covered / _fight_ms(fight)
        shown = item.get("fight_pct", item["uptime_pct"])
        if abs(shown - wanted) > 0.1:
            yield f"{item['name']} {shown}, by its spells {wanted:.1f}"


@rule("a share of the group is what its steps come to")
def share_of_group(fight):
    """An ``each`` rule on the group (effect_rules, issue #652): the steps of
    how many had the buff are in order, apart and in the fight, nobody is
    counted who is not of the group, and the row's figure is their average."""
    for item in fight["tracked"]:
        if item.get("counts") is None or not fight["duration_s"]:
            continue
        last, had = 0, 0
        for start, end, count in item["counts"]:
            if not last <= start < end <= _fight_ms(fight) + 1:
                yield f"{item['name']} {start} to {end} ms after {last} ms, of {_fight_ms(fight):.0f} ms"
            if not 1 <= count <= item["reached"] <= item["players"]:
                yield f"{item['name']} on {count}, reached {item['reached']} of {item['players']}"
            last, had = end, had + (end - start) * count
        wanted = 100 * had / (item["players"] * _fight_ms(fight))
        if abs(item["uptime_pct"] - wanted) > 0.1:
            yield f"{item['name']} {item['uptime_pct']}, by its steps {wanted:.1f}"


@rule("the boss windows are in order, apart and in the fight")
def boss_windows(fight):
    last = 0
    for start, end in fight["boss_hit_window"]:
        if not last <= start <= end <= _fight_ms(fight) + 1:
            yield f"{start} to {end} ms after {last} ms, of {_fight_ms(fight):.0f} ms"
        last = end


# --------------------------------------------------------------- percents --

@rule("a percentage is from 0 to 100")
def percents(fight):
    for item in fight["tracked"]:
        for name in ("uptime_pct", "fight_pct"):
            if not 0 <= item.get(name, 0) <= 100.0001:
                yield f"tracked {item['name']} {name} {item[name]}"
    for debuff in (fight["pen_crit"] or {}).get("debuffs", ()):
        for what, pct in [("uptime", debuff["uptime_pct"]), *(("caster", caster["pct"]) for caster in debuff["casters"])]:
            if not 0 <= pct <= 100:
                yield f"debuff {debuff['name']} {what} {pct}"
    for row in fight["players"]:
        for name in ("dmg_pct", "boss_pct", "present_pct"):
            if not 0 <= row.get(name, 0) <= 100.0001:
                yield f"{name} {row[name]}"
        for buff in (row.get("pen_crit") or {}).get("buffs", ()):
            if not 0 <= buff["uptime_pct"] <= 100:
                yield f"buff {buff['name']} {buff['uptime_pct']}"
        if not 0 <= (row.get("resources") or {}).get("full_pct", 0) <= 100.0001:
            yield f"full_pct {row['resources']['full_pct']}"
    for start, left in ((fight["pull"] or {}).get("health") or {}).values():
        for health in (start, left):
            if health is not None and not 0 <= health <= 100.0001:
                yield f"boss health {health}"


@rule("an effect reaches no more mobs than there are")
def mobs(fight):
    for item in fight["tracked"]:
        if item["mobs_reached"] > item["mobs"] or item["avg_stacks"] > item["max_stacks"] + 0.0001:
            yield (f"{item['name']}: {item['mobs_reached']} of {item['mobs']} mobs, "
                   f"{item['avg_stacks']} stacks on average and {item['max_stacks']} at most")


# ---------------------------------------------------------------- the sums --

@rule("the rows' shares of the damage add up to no more than 100%")
def shares(fight):
    for name in ("dmg_pct", "boss_pct"):
        total = sum(row[name] for row in fight["players"])
        if total > 100 + PERCENT_SLACK:
            yield f"{name} adds up to {total:.2f}"


@rule("the rows' shares of the damage add up to 100%")
def shares_whole(fight):
    for name, figure in (("dmg_pct", "group_dps"), ("boss_pct", "group_boss_dps")):
        total = sum(row[name] for row in fight["players"])
        if fight[figure] > 0 and total < 100 - PERCENT_SLACK:
            yield f"{name} adds up to {total:.2f}"


@rule("a player's ability rows add up to their damage")
def ability_rows(fight):
    for row in fight["players"]:
        damage = row["damage"]
        for rows, total in (("abilities", "total"), ("boss_abilities", "boss")):
            added = sum(item["damage"] for item in damage[rows])
            if added != damage[total]:
                yield f"{rows} {added}, {total} {damage[total]}"


@rule("a player's targets add up to their damage")
def target_rows(fight):
    for row in fight["players"]:
        damage = row["damage"]
        added = sum(item["damage"] for item in damage["targets"])
        on_bosses = sum(item["damage"] for item in damage["targets"] if item["boss"])
        if added != damage["total"] or on_bosses != damage["boss"]:
            yield f"targets {added} and bosses {on_bosses}, damage {damage['total']} and {damage['boss']}"


@rule("the damage to the bosses is part of the damage")
def boss_part(fight):
    for row in fight["players"]:
        if row["damage"]["boss"] > row["damage"]["total"]:
            yield f"bosses {row['damage']['boss']}, total {row['damage']['total']}"


@rule("an ability's hits, crits and extremes fit together")
def ability_hits(fight):
    for row in fight["players"]:
        for item in row["damage"]["abilities"]:
            landed = item["damage"] - item["shielded"]
            good = ((item["hits"] > 0) == (landed > 0) and item["crits"] <= item["hits"] and item["ticks"] <= item["hits"]
                    and item["min"] <= item["max"] <= landed <= item["hits"] * item["max"]
                    and item["tick_damage"] <= item["damage"] and item["area_damage"] <= item["damage"]
                    and item["shielded"] <= item["damage"]
                    # What a shield took is written on lines of its own, with no type and no hit
                    and sum(item["types"].values()) + item["shielded"] == item["damage"])
            if not good:
                yield f"ability {item['id']}: " + ", ".join(
                    f"{name} {item[name]}" for name in ("hits", "crits", "ticks", "min", "max", "damage", "tick_damage",
                                                        "area_damage", "shielded")) + f", types {sum(item['types'].values())}"


@rule("the kinds of a player's damage add up to it")
def kinds(fight):
    for row in fight["players"]:
        kind = row["damage"]["kinds"]
        if kind["total"] + kind["shielded"] != row["damage"]["total"]:
            yield f"kinds' total {kind['total']} and {kind['shielded']} shielded, damage {row['damage']['total']}"
        for names in (("direct", "dot"), ("single", "area"), ("magical", "martial", "oblivion", "other")):
            if sum(kind[name] for name in names) != kind["total"]:
                yield f"{'+'.join(names)} {sum(kind[name] for name in names)}, total {kind['total']}"


@rule("the rows of the damage a player took add up to it")
def taken(fight):
    for row in _rows(fight):
        took = row.get("taken")
        if not took:
            continue
        if sum(source["damage"] for source in took["sources"]) != took["total"]:
            yield f"sources {sum(source['damage'] for source in took['sources'])}, total {took['total']}"
        if took["direct"] + took["dot"] + took["fall"] != took["total"]:
            yield f"direct, dot and fall {took['direct'] + took['dot'] + took['fall']}, total {took['total']}"
        if sum(took["types"].values()) != took["total"]:
            yield f"types {sum(took['types'].values())}, total {took['total']}"
        if sum(healer["landed"] for healer in took["healers"]) != took["healed"]:
            yield f"healers {sum(healer['landed'] for healer in took['healers'])}, healed {took['healed']}"


@rule("a player's healing done adds up by ability, by target and by whom")
def healing_rows(fight):
    for row in _rows(fight):
        done = row.get("healing_done")
        if not done:
            continue
        for name in ("landed", "overheal", "hits"):
            for what, added in (("abilities", sum(item[name] for item in done["abilities"])),
                                ("targets", sum(item[name] for item in done["targets"])),
                                ("own and others", done["own"][name] + done["others"][name])):
                if added != done[name]:
                    yield f"{what} {name} {added}, done {done[name]}"


@rule("the group's healing is that of its sources")
def healing_sources(fight):
    healing = fight["healing"]
    if not healing:
        return
    for name in ("landed", "overheal", "hits"):
        added = sum(part["heal"][name] + part["own_heal"][name] for part in (*healing["sources"], healing["outside"]))
        if added != healing[name]:
            yield f"sources {name} {added}, healing {healing[name]}"
        added = sum(item[name] for item in healing["abilities"])
        if added != healing[name]:
            yield f"abilities {name} {added}, healing {healing[name]}"


# ----------------------------------------------------------- who and where --

@rule("every death has a player, and every player who died a time dead")
def deaths(fight):
    if fight["deaths"] != len(fight["death_recaps"]):
        yield f"{fight['deaths']} deaths, {len(fight['death_recaps'])} recaps"
    for recap in fight["death_recaps"]:
        if not recap["unit_id"] or not recap["name"]:
            yield "a recap without a player"
        elif recap["unit_id"] not in fight["time_dead"] and recap["time_ms"] < _fight_ms(fight):
            yield f"a death at {recap['time_ms']} ms of {_fight_ms(fight):.0f} ms with no time dead"


@rule("no player has two rows")
def one_row(fight):
    for what in ("unit_id", "name"):
        seen = collections.Counter(row[what] for row in _rows(fight) if row[what] and not row.get("anon_letter"))
        for count in seen.values():
            if count > 1:
                yield f"{count} rows of one {what}"


@rule("no more than twelve players, and no more companions than players")
def group_size(fight):
    rows, companions = _rows(fight), [row for row in fight["players"] if row.get("companion")]
    here = [row for row in rows if not row.get("left")]
    if len(here) > 12 or len(companions) > max(1, len(rows)):
        yield f"{len(here)} players and {len(companions)} companions"


@rule("a pull's outcome fits its boss")
def outcome(fight):
    pull = fight["pull"]
    if not pull:
        return
    if pull["outcome"] not in ("kill", "wipe", "left", "unseen"):
        yield f"outcome {pull['outcome']!r}"
    if pull["start_s"] is not None and pull["end_s"] is not None and pull["end_s"] < pull["start_s"]:
        yield f"the pull ends {pull['start_s'] - pull['end_s']:.1f} s before it starts"
    if len(pull["dead_at_end"]) > pull["players"]:
        yield f"{len(pull['dead_at_end'])} dead of {pull['players']} players"
    if pull["outcome"] == "wipe" and pull["health_left"] == 0:
        yield "a wipe with the boss at 0%"


@rule("an opener acts on the fight's clock")
def opener(fight):
    if fight["opener"] and fight["opener"]["time_ms"] > _fight_ms(fight) + 1:
        yield f"opened at {fight['opener']['time_ms']} ms of {_fight_ms(fight):.0f} ms"


def check(fight: dict) -> dict[str, list[str]]:
    """The rules one fight breaks, each with the figures that break it. A
    fight with a figure that is no number is held to no other rule."""
    broken = {}
    for name, test in RULES.items():
        found = list(test(fight))
        if found and test is finite:
            return {name: found}
        if found:
            broken[name] = found
    return broken


def report(broken: dict, fights: int, logs: int) -> str:
    """Each rule with the fights and the logs that break it; counts only."""
    held = sum(1 for name in RULES if not broken.get(name))
    lines = [f"{fights:,} fights of {logs} logs held to {len(RULES)} rules; {held} hold for every fight"]
    for name in sorted(RULES, key=lambda name: -len(broken.get(name, ()))):
        found = broken.get(name, [])
        if found:
            lines.append(f"  {len(found):6,} fights in {len({log for log, *_ in found}):3} logs, "
                         f"{sum(len(figures) for *_, figures in found):6,} times: {name}")
        else:
            lines.append(f"       holds: {name}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    compare = _replay_compare()
    parser = argparse.ArgumentParser(description="Hold every fight of a set of logs to rules that are always true.")
    parser.add_argument("logs_named", nargs="*", metavar="LOG", help="logs to check, in place of a set")
    parser.add_argument("--set", choices=("quick", "full"), default=None)
    parser.add_argument("--logs", type=pathlib.Path, help="the folder of logs")
    parser.add_argument("--tree", type=pathlib.Path, default=compare.ROOT, help="a folder with src/ and data/ (default: this tree)")
    parser.add_argument("--cache", type=pathlib.Path, help="where replays are kept, as for replay_compare.py")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--where", type=int, nargs="?", const=5, default=0, metavar="N",
                        help="name the log and fight of N breaks of each rule (not for posting)")
    args = parser.parse_args(argv)
    started = time.monotonic()
    try:
        if args.logs_named:
            parts = [compare.LogPart(pathlib.Path(name)) for name in args.logs_named]
            missing = [str(part.path) for part in parts if not part.path.is_file()]
            if missing:
                raise compare.CannotCompare("no such log: " + ", ".join(missing))
        elif args.set:
            folder = compare.logs_folder(args.logs)
            parts = compare.folder_logs(folder) if args.set == "full" else compare.read_manifest(compare.MANIFEST, folder)
        else:
            raise compare.CannotCompare("name the logs, or a set of them (--set quick or --set full)")
        if not parts:
            raise compare.CannotCompare("no logs")
        cache = args.cache or compare.default_cache()
        compare.refuse_cache_by(parts, cache)
        side = compare.Side("this tree", args.tree.resolve())
        side.key = compare.tree_key(side.tree)
        files, errors, counts = compare.run_replays([side], parts, cache, args.jobs,
                                                    say=lambda text: print(text, file=sys.stderr, flush=True))
        compare.unchanged_or_raise([side], counts)
    except compare.CannotCompare as problem:
        print(f"check_fight_rules: {problem}", file=sys.stderr)
        return 2
    broken, fights, read = collections.defaultdict(list), 0, 0
    for part in parts:
        if (side.label, part) in errors:
            print(f"a replay failed: {part.path.name}: {errors[side.label, part]}", file=sys.stderr)
            continue
        read += 1
        for row in compare.read_replay(files[side.label, part])[2]:
            fights += 1
            for name, figures in check(row["fields"]).items():
                broken[name].append((part.path.name, row["fight"], figures))
    print(report(broken, fights, read))
    print(f"{counts.replayed} replays run, {counts.from_cache} from the cache, {time.monotonic() - started:.0f} s")
    if args.where:
        print("\nNot for posting:")
        for name, found in broken.items():
            print(f"{name}")
            for log, number, figures in found[:args.where]:
                print(f"  {log} fight {number}: {'; '.join(figures[:3])}{' …' if len(figures) > 3 else ''}")
    return 1 if broken or errors else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    sys.exit(main())
