"""
A boss's pulls over an evening of new instances, counted together: for the
fight list, the Instance tab and the session recap, with no Qt.

A group that starts again after a death does so in a new instance, which is
a block of its own in the list (fight_blocks). Its bosses' pulls in a row
(pull_outcome.runs) end with the instance, so seven tries at Lokkestiiz in
seven instances were seven lines that added up nowhere. Here they are one:

    Lokkestiiz: 7 pulls in 7 instances, 2 kills, best of the others 9.3%

- **An evening** is the listed fights of one trial or arena at one
  difficulty, each begun within EVENING_GAP_S of the end of the one before.
  Fights elsewhere in between do not end it, nor does midnight, nor a
  completed run: the maintainer's reset nights begin with one.
- **One boss** (pull_outcome.same_boss): not only pulls in a row, since a
  new instance's bosses all come again, and the pulls of Nahviintaas have a
  Lokkestiiz and a Yolnahkriin between them. Pulls are matched one by one,
  and all that a match links are one boss's: a pull of Reactor that ended
  before Reducer was hit and one with Reducer on top are, through a third
  with both and Reactor on top. An instance's run is not taken whole: it goes
  on at any boss the two pulls share, so a Cloudrest shade whose death the
  log did not show and Z'Maja after it are one run, and would be one boss
  here for the rest of the evening.
- **A kill** does not end the count, as it ends a run. The line gives the
  kills and the best of the pulls that were none, then a band the wipes keep
  ending in, as a run's does. It has no time between pulls: that would be the
  way back through the trial.
- **Two instances or more**: a boss pulled in one has its run row for that.
  Kills alone are counted too: a boss without the line was pulled in one
  instance, whatever became of it.

Instances are told by the start of the trial's run (FightHistoryEntry.
trial_run), which the log gives for veteran trials and arenas alone. Normal
trials and dungeons are left out: two visits in a row to one of them cannot
be told from one (fight_blocks), so "in 2 instances" would be a guess. In
the logs below, four runs of Coral Aerie, each boss killed in each, stand in
two blocks. The Infinite Archive writes no such start either, and a boss's
name comes again there arcs later.

Measured on the maintainer's logs (2026-12-29: 10,290 fights, 2,731 of them
pulls). The match was tried on every visit to a trial as if they were one
evening, which asks more of it than any night does: 1,367 pulls in 17 trials
and arenas. No two bosses came out as one, and one pull apart from its boss:
Archwizard Twelvane's, which does not name the Chimera of the same fight.
None of the 738 runs held two bosses. Between two visits to one trial at one
difficulty on one day there were up to 2.5 h, then 3.5 h and more: a second
sitting, an afternoon and its evening. EVENING_GAP_S lies between the two.
"""

from datetime import timedelta
from itertools import groupby

from fight_blocks import block_key, start
from pull_outcome import KILL, best_text, pulls, run_name, same_boss, wall_text

EVENING_GAP_S = 3 * 3600


def _run_of(fight) -> str:
    return getattr(fight, "trial_run", "") or ""


def evenings(entries) -> list:
    """The fights of *entries* whose run of a trial is known, by evening
    (see the module), each in order, the evenings by their first fight. A
    fight with no clock is of the evening before it."""
    out, latest = [], {}  # zone and difficulty -> (its last evening, its last fight's end)
    for entry in entries:
        if not _run_of(entry):
            continue
        key, began = block_key(entry), start(entry)
        evening, ended = latest.get(key, (None, None))
        if evening is None or (began is not None and ended is not None
                               and (began - ended).total_seconds() > EVENING_GAP_S):
            evening = []
            out.append(evening)
        evening.append(entry)
        if began is not None:
            ended = began + timedelta(seconds=float(getattr(entry, "duration_s", 0) or 0))
        latest[key] = evening, ended
    return out


def evening_of(entries, block) -> list:
    """The evening of *entries* that the instance *block* is of, the last
    one with a fight of it; [] for none. Not every fight of a block need
    have a known run: the way back into a finished trial has none, and is
    listed with the new instance that follows."""
    inside = {id(fight) for fight in block if _run_of(fight)}
    return next((evening for evening in reversed(evenings(entries) if inside else [])
                 if any(id(fight) in inside for fight in evening)), [])


def tallies(evening) -> list:
    """The pulls of each boss pulled in two instances of *evening* or more,
    in order: lists of pulls as pull_outcome.runs gives them, so its
    run_name and run_details read them, by the boss's first pull."""
    every = [pull for _run, fights in groupby(evening, _run_of) for pull in pulls(fights)]
    bosses = []  # the places in *every* of each boss's pulls
    for place, pull in enumerate(every):
        same = [boss for boss in bosses
                if any(same_boss(every[other][-1].pull, pull[-1].pull) for other in boss)]
        bosses = [boss for boss in bosses if boss not in same]
        bosses.append(sorted([place, *(other for boss in same for other in boss)]))
    found = [[every[place] for place in boss] for boss in sorted(bosses)]
    return [tally for tally in found if instance_count(pull[-1] for pull in tally) > 1]


def instance_count(fights) -> int:
    """How many instances *fights* were fought in."""
    return len({_run_of(fight) for fight in fights})


def tally_text(tally) -> str:
    """'Lokkestiiz: 7 pulls in 7 instances, 2 kills, best of the others
    9.3%'."""
    return f"{run_name(tally)}: {tally_counts(tally)}"


def tally_counts(tally) -> str:
    """tally_text without the boss's name, which the Instance tab's row has."""
    finals = [pull[-1].pull for pull in tally]
    others = [pull for pull in finals if pull.get("outcome") != KILL]
    kills = len(finals) - len(others)
    parts = [f"{len(tally)} pulls in {instance_count(pull[-1] for pull in tally)} instances"]
    if kills:
        parts.append(f"{kills} kill{'s' if kills != 1 else ''}")
    best = best_text(tally, others)
    if best:
        lead = "best" if not kills else "the other at" if len(others) == 1 else "best of the others"
        parts.append(f"{lead} {best}")
    wall = wall_text(finals)
    if wall:
        parts.append(wall)
    return ", ".join(parts)
