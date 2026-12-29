"""
Pull outcome: whether a boss fight was a kill or a wipe, the boss's health
when it ended, each player's time dead, and a boss's pulls in a row
(issues #168 and #169; engine side and plain text, no Qt).

Design: the log writes no verdict, so a fight's ending is read from what
the log shows of the boss and the group. The log shows what happened
around the player writing it, and an ending that player did not see must
never be called a wipe: ESO Logs sometimes calls a kill a wipe (the
maintainer's warning, 2026-11-01), and so did the first versions of these
rules. Each rule below was checked against what the group did next, the
same boss again or the next boss, on the split logs of January to October
2026 (378 sessions once byte-identical copies are dropped). Replayed
through the engine they hold 2,362 fights with a pull: 1,548 kills, 708
wipes, 40 lost sight and 66 left. Of the non-kills, 736 were followed by
another pull of the same boss; 18 were never pulled again while another
boss came after, and none of those reads as a missed kill: Infinite
Archive runs that ended, a Turlassil wipe with all twelve dead, Cloudrest's
shades, and a few seconds-long scripted starts.

- **The boss** is the named unit the game flags as a boss (less the units
  boss_units demotes) that took the most of the players' damage. Unnamed
  boss-flagged units, a mechanic's helpers, took more in 143 fights and
  never decide. The pull's bosses are that unit and every other named
  boss unit with BOSS_SHARE or more of the boss damage, so encounters whose
  top unit alternates from pull to pull (Reactor and Reducer, and the
  pairs boss_encounters lists before it did) stay one encounter: grouped by the
  top unit alone, 50 wipes looked like a group moving on to another boss,
  grouped by shared bosses 25, every one of them a real wipe (arena and
  Infinite Archive runs that ended, gauntlet resets, nights that gave up).
  A boss that is several units of one name is asked about in each of them
  (see A boss in several units).
- **Kill**: the boss's death line (DIED, or DIED_XP, which in 13 fights
  carried the only 0 health a health-only rule would have missed), a line
  showing it at 0 health, the run's END_TRIAL inside the fight, or its
  health under LOW_HEALTH_KILL_PCT at its last line with fewer than half
  the group dead when the fight ended. That last test caught 5 fights
  whose death line never reached the log (Tremorscale at 0.2%, Eliam
  Merick at 0.1%): none was pulled again, and 4 were followed by the next
  boss. A kill with half the group dead is still a kill: 174 fights. A boss
  left under NEAR_ZERO_KILL_PCT with one of the group standing died: once
  the deaths the log writes no line for counted (issue #221), Sanity's
  Edge's Archwizard Twelvane, who leaves his phase at 7 of 124 million
  health and writes no death line, read as a wipe with exactly half the
  group dead, the Chimera kill beginning 0.6 s later. Over the 391 split
  logs no other pull ends that close to 0 without a kill. With every
  player dead it stays a wipe, however close.
- **Wipe**: not a kill, and at least half the fight's players were dead
  when it ended, not revived before END_COMBAT. "Half the group died at
  some point" is the wrong test: in a long fight with resurrections every
  player can die once while the group goes on to kill the boss.
- **Lost sight** (UNSEEN): neither, and the logging player was dead when
  the fight ended. BEGIN_COMBAT and END_COMBAT follow that player's own
  combat state, so their death ends the log's fight (a median 9 s later)
  whatever the group does next. "group went on" is added when a later
  pull in the instance is of another boss and this one never returns,
  which is the log's only trace of a kill it did not see. It is said of
  Lost sight only: a wipe or a reset followed by the next boss is a group
  that gave up on that boss, not one that killed it out of sight.
- **Left**: none of these; the group reset or walked away.
- **Logging stopped** (STOPPED, issue #460): the log stopped with the fight
  still in combat, at END_LOG, at the last line of a log cut short or of a
  session the game stopped without its END_LOG (issue #476), and
  neither a kill nor a wipe had come by then (see A log that stops
  mid-fight).
- **A late verdict**: a death logged just after END_COMBAT
  (LATE_DEATH_GRACE_MS) and an END_TRIAL logged after the fight was sent
  (an arena's, about 4 s later) change the sent pull, and the engine sends
  the fight again.

A first version also called a pull a wipe when another boss unit with 10%
of the damage was left standing with half the group dead (twin bosses):
of the 20 fights that turned into wipes, 15 were never pulled again and
the group went on to the next boss (the unit left was a helper or
Archwizard Twelvane at 0%), so the rule was dropped. Only the encounters
boss_encounters lists ask about both bosses (see Known twins).

Time dead: a player's DIED, KILLING_BLOW or KILLED_BY_SUBZONE (a fall,
issue #184) opens a span, and so does a death the log wrote no such line
for: the player's state reading health 0 for ZERO_HEALTH_HOLD_MS with no
death line (issue #221, see death_recap), the span from the first 0. The
next line that carries their state with health above 0 closes it, at
least REVIVE_MIN_MS after the death, since the lines of the killing blow
carry the corpse's 0: a combat event, or for the logging player and their
group an effect's, a cast's or a regeneration tick's line, which show a
player's own revive or a resurrection first, often by 10 s or more (issue #223,
esolog_tail's _note_zero_state, which follows those players at 0 on
every line). A corpse's own states close none: its healing ticks
write health with magicka and stamina at 0, and its regeneration tick
writes health equal to its own regeneration, which later lines repeat for
seconds (#221, esolog_tail's _note_zero_state). END_COMBAT closes any span still open, and those still
open are the players dead when the fight ended, with those who got up by
their own revive (the death dialog's, on the spot): up again for their
time dead, but out of the fight for its verdict until a hit or a heal
shows them back in it (TimeDead.out, issue #223; a resurrection by another
player brings them back for both). A fight the game cut in
two (COMBAT_RESUME_MS), or carried on while the group fought on
(waiting_hits), reopens them, but for a player up again between the
lines, dead until then; a death between the lines is the fight's too
should it carry on. A span starts at the fight's start
at the earliest: a player who fell before the pull is dead from it, not
from the fall. Deaths the log never saw (the others' after the logging
player released) are missing from the counts, so time dead, read from
each player's own states, is the fairer measure of who spent the fight
on the floor.

A log that stops mid-fight (issue #460): a fight with no END_COMBAT is
listed as it stood at the log's last line (the engine's _close_open_fight).
Nothing shows how it ended, so Left and Lost sight, which both say the
logging player's combat ended, are not said of it: it reads Logging stopped.
Two verdicts stand:

- Wipe, with half the group dead at that line, as for any fight. Here it is
  a likelihood and no proof, since a group can get up from it and win: in
  56 split logs (the review of pull request #467) 22 of 185 kills had half
  the group dead for 1 s or more, and of all the time spent so, a sixth
  was in kills and the rest in wipes.
- Kill, by the boss's death line, its 0 health or the run's END_TRIAL. The
  kills read without one, from health alone (LOW_HEALTH_KILL_PCT,
  NEAR_ZERO_KILL_PCT) or of a known twin that died out of sight
  (twin_alive), are not asked: they rest on combat having ended, and here
  it had not. Four real twin pulls cut with one twin dead and Zilyesset up
  again at 20 to 30% read as kills under that last one; all four were
  wipes. With the boss dead and another of the pull's bosses still up, at
  whatever health, the pull is that one's and no kill, since the combat
  that went on was with it (_boss_still_up).

In the maintainer's 438 split logs 15 fights stop so, 7 of them pulls, each
in a copy, cut short, of a longer log that holds the fight whole. One reads
Wipe, Z'Maja at 31% with 7 of 12 dead, and in the longer log all 12 died at
31%. The other six read Logging stopped, at 40 to 96%, and went on to two
kills, three wipes and a Left: an ending guessed for them would have been
wrong for some, whichever it was.

A log that begins again within CONTINUE_GAP_S, the boss where it was, carries
the pull on as below, and the first fight then reads Cut.

A pull the log cut in two: when the logging player dies the fight ends
for the log, and when they are revived a new one begins on a boss still
part way down. A fight that begins within CONTINUE_GAP_S of the last
pull's end, on a boss that pull shared, with that boss's health under
CONTINUE_MAX_PCT and within CONTINUE_DRIFT_PCT of where the last pull left
it, ``continues`` that pull: the fights stay two entries with their own
figures (the dps stays Combat Metrics' per fight), and the pull count
takes them as one. The earlier fight reads "Cut". The players dead when
the earlier fight ended, and not seen up again by the time the later one
begins (TimeDead.still_dead), stay dead into it until a line shows them up
(TimeDead.carried), so a wipe that spans the cut is still a wipe; a
fight that does not continue the last pull ignores them, since
after a wipe the dead release and run back unseen.

The fight's line also changes the list of players (the engine's
CombatEncounter.start_fight_roster): one who left is off it, and one back
on a new unit id is keyed by that id from there. What TimeDead holds
follows the list (TimeDead.keep and rekey, issue #267). Left under the old
key, a player carried dead was never seen up again and was on no
dead-at-the-end list, so they counted as alive; and the key of a player
who left went on into every fight that followed within CONTINUE_GAP_S,
each of whose lines was then read for health. Over 401 split logs (9,428
fight lines, 745 of them carrying someone, 45 re-keying someone) no line
re-keyed a player held here, and a key of nobody came into 29 fights in 10
logs; replayed with and without the rule, the 9,348 fights are the same
field for field. The follow at 0 health, which shows a dead player up on
whatever line carries their state, ended when their old unit left: it
begins again on the new unit id as they come back (the engine's
_zero_unit_back, for one TimeDead.dead holds), as their corpse and no new
death. In those logs five players came back on a new unit id while held
here, none of them a group member held dead: two were out by their own
revive, two were strangers, and one came back no longer grouped.

Pulls in a row: the pulls of one block (gui.fight_list: one instance)
that share a boss, with fights without a boss between them, form a run
until a kill. A run of two or more pulls gets a summary row: the pulls,
the kill or the best pull, the wipes that keep ending in one band of
WALL_BAND_PCT (WALL_MIN_WIPES or more, half of them in the band), and the
median time between pulls; its hover adds the first death of each pull,
the killers over the run and the players who spent longest dead. The pulls
of a boss over an evening of new instances, a block each, are counted
together by evening_pulls.

Known twins (issue #354, boss_encounters) carry an encounter_id resolved
from monster ids. Their titles and runs use the same ordered pair even when
the group damaged only one of them.
The pull's boss and health remain per-unit: non-kill text names the
measured unit beside its health under a combined title, and so does a run's
best.

Their verdict asks about both (issue #382). A twin that goes down while the
other lives gets up again at 30%, and its death line stands: of 48 twin
pulls that read as kills in the maintainer's 50 logs of the two trials (one
log a copy), 10 were wipes. So a pull with a twin last seen over
LOW_HEALTH_KILL_PCT (twins_up) is no kill (twin_alive), but for the one way
a real one ended like that: Zilyesset, up again after its death line, was
last seen at 27.5% and died out of sight, with Count Ryelaz at 0, 1 of 13
dead and the logging player standing. Any of these rules such a death out:

- half the group or more dead at the end: nine of the ten, each with 12 of
  12 or 12 of 13 dead and the twins pulled again 29 to 576 s later;
- neither twin last seen down: the tenth, whose log held no player of the
  group;
- the logging player dead at the end, which ends the log's fight whatever
  the group does next, or a twin up that has no death line at all. No pull
  of the 48 needed these two, and they turn none of the 38 real kills.

None of the 38 changed, and no other pull of those twins followed one in its
log. A pull that is no kill, its boss last seen down, takes the name and
health of the twin still up (judged), as 2 of the ten do. Both twins are the
pull's bosses whatever their share of the damage: one the group hardly
touched is up as well. A fight that took a third boss along is not known as
the pair's, so its verdict asks about its main boss alone; none of the 272
boss pulls in those logs did.

Ossein Cage's Jynorah and Skorkhif take the same rule, though neither was
seen to get up again: five pulls in five logs, all kills, with one death line
each, 2.7 to 10.4 s apart. The way out above needs a death line of the twin
still up, so it never opens for a pair that dies once: their second twin
last seen up with no death line is no kill, whoever is standing. None of the
five ended like that.

Dreadsail Reef's Lylanar and Turlassil die once each too, in all 20 of their
kills, and none of their pulls changed its verdict under the rule (issue
#462, boss_encounters). Two wipes changed the twin they name: Turlassil at
1.5% gave way to Lylanar at 65%, and Lylanar at 0.2% to Turlassil at 6.5%,
a twin under LOW_HEALTH_KILL_PCT being taken as down (judged).
A twin of theirs last seen at 0 with no death line also counts as down,
though one healed from 0 to 65% in their normal kill; that was part way
through the fight, and none of the 135 fights ended on one at 0 without
its death line.

Halls of Fabrication's Hunter-Killers die once each as well. Three of the
maintainer's seven veteran kills of them were wipes, each with Positrox down,
Negatrix at 35 to 78% and 11 or 12 of 12 dead, and the rule makes them
wipes (issue #462). Hel Ra Citadel's Yokedas are left off the list: the
group splits between them, and a kill would read as Left (boss_encounters).

A twin the group never damaged is among the pull's bosses when a line of
the fight carried it with health (issue #462): the verdict asks about it
as about the other, and one that took no damage is up. Before, a pull
whose one twin was hit and died while the other, never hit, killed the
group read as a kill. Such a twin has no death line, so the way out above
never opens for it. In the 436 logs of the maintainer's full replay set,
22 Dreadsail Reef wipes in 9 logs gained the twin the group never touched,
at 100%, and no verdict changed: no log holds a pull the rule turns from a
kill. Kills stored in the fight history are not read again for it, since
Build from split logs would read every stored kill of the pairs once more
to find none.

A boss in several units: the boss above is one unit, and some bosses are
several of one name. Ossein Cage's Shapers of Flesh are six boss units
killed one after another, Dreadsail Reef's Reef Guardian splits into more
of itself, and the Infinite Archive's Tho'at Shards are three. Symphony of
Blades, Velidreth, Nahviintaas, Z'Maja and Cloudrest's shades leave part
way down and come back as a new unit that carries the fight on. Read by
the unit that took the most damage, a wipe in which that unit had died
was a kill (the maintainer's report of 2026-12-13: two wipes on the
Shapers read as kills, three of the six dead and then five, all twelve
players dead each time), a kill finished on a later unit read as left,
and a wipe gave the health of a unit long gone.

So the boss, as the fight ends, is every boss unit of the main unit's name
that a line of the fight carried with its health, and that had a death
line in the fight or had not left it (_several_units). A unit left when it
was removed with no death line and a next form took its place: another
unit of its name, added no longer than FORM_OVERLAP_MS before that
removal, that went on LEFT_GAP_MS or more after it, one still there
counting to the fight's end (units_left). Of the 2,720 boss pulls in the
logs named below, 167 had the boss in two or more such units, and 135 of
those units were removed with no death line by the fight's end:

- 118 had a next form. It was added after the removal for Nahviintaas
  (62, up to 100 s after), Z'Maja (16), Velidreth (8), Cloudrest's shades
  (5), Hiath the Battlemaster (4), Pyroturge Encratis (2), The Fallen
  Foreman (2) and the Desert Lion (1), and 0.6 to 5.3 s before it for
  Symphony of Blades (15), whose two forms stand side by side that long.
  The other 3 are Reef Guardians at 0 health, which count the same either
  way.
- 17 had none, and stay the boss: its last form, gone 14 to 123 s before
  the fight ended (Z'Maja 4, Nahviintaas 3, Velidreth 2); 3 Reef Guardians
  a reset took away in the fight's last 5 s, two of them in one pull and
  1 ms apart; and 5 corpses, a unit brought to 0 whose death the log wrote
  no line for (Reef Guardian 4, Shaper of Flesh 1).

A first version asked only that another unit of the name went on after
the removal, and took one still there as going on for ever. With a corpse
lying there, every standing unit a reset removed before END_COMBAT had
left, and the wipe read as a kill (the review of pull request #415). No
pull of the logs has that: the two rules differ in the units counted in 5
of them, the corpses, and in no verdict. The rule does not ask that the
next form begin where the last one stopped: Symphony of Blades' second
form begins 15 to 50 points above the first's last reading, and one of The
Fallen Foreman's 38 above. So a lone boss that a reset removes and brings
back as a new unit before END_COMBAT, a line carrying the new one, would
read at the new unit's health, a wipe still. No pull of the logs has that
either: a next form first seen over 99% after a unit removed under 95% is
5 units in 4 pulls, all kills (three Reef Guardian corpses and The Fallen
Foreman).

A unit counts once a line of the fight carried it, damaged by the players
or not. Of the 585 units in those 167 pulls, 41 took no damage from them
(Shaper of Flesh 27, Nahviintaas 6, Z'Maja 3, Reef Guardian 3, Tho'at
Shard 2). Asking that such a unit be hostile and on a line with a player
or a pet would drop four of them, each one of the boss's, in four wipes:
two Tho'at Shards that read as not hostile as the fight was built, a Reef
Guardian the group had not reached, and Nahviintaas's returning form,
which only other units had hit (the second review of pull request #415).
So a boss-flagged unit of the name that stands near and never fights, a
line carrying it, would hold a kill back as Left. No pull of the logs has
one: every kill that turned was checked against what the group did next.

A unit added after the fight is the next pull's: a wipe's bosses come back
as new units moments after END_COMBAT, and a line can carry one before a
fight the group fought on is built again (waiting_hits). A removal after
END_COMBAT is read like one before it, as a death line is: the group
fighting on can see a form leave and kill the next, where the next was
there by END_COMBAT. A next form added after it is a unit added after the
fight, and the group's hits on it wait for the next fight, so such a kill
stays Lost sight, as it read before.

Where those units are more than the main unit, or another one:

- the boss died when each of them has a death line or was last seen at 0;
- its health is what is left of them together over their maximum together,
  a unit with a death line counting 0;
- one with no death line last seen over LOW_HEALTH_KILL_PCT ('units_up')
  is no kill, whatever the health together: five Shapers dead and the
  sixth at 9% are 1.5% together, under the low health a kill may end at.

A kill by the run's END_TRIAL stands. A boss that is one unit throughout
reads as before, and its pull holds none of the keys named here. The
start of the health stays the main unit's. So a fight that carries such a
pull on (``continues``) begins at one unit's own health, not at what was
left of them together: one unit dead and the other at 60% is 30% together,
and the fight after the cut begins on that unit at 58%. The pull keeps the
last health of each unit with no death line ('units_health'), and the next
fight carries it on when it begins within CONTINUE_DRIFT_PCT of any of
them that was under CONTINUE_MAX_PCT. A unit left untouched is not asked:
after a wipe with one standing at 100%, a new pull whose first reading is
96% would carry the wipe on (the second review of pull request #415). No
fight of the logs below is joined by this that was not before.

Replayed before and after over the 436 split logs of January to December
2026 (10,202 fights, re-splits of a session among them), 139 pulls
changed and no other field of any fight but one time dead, by 68 ms. 39
changed verdict:

- 30 kills were none: Shaper of Flesh 13, Reef Guardian 13 (one of them
  in two logs of one session), Tho'at Shard 2 and Symphony of Blades 2. 28
  were followed by the same boss again, each with all or all but one or
  two of the group dead; one was its log's last pull, twelve of twelve
  dead; and one is a kill the game cut in two, the second fight beginning
  0.1 s after the first, which now reads Left and then Kill. The last
  Shaper, untouched in the first fight, begins the second at 100%, so
  ``continues`` does not join the two.
- 9 kills were not seen: Symphony of Blades 5 (4 read as left, one as a
  wipe with 3 of 4 dead), Velidreth 1 and 3 of two of Cloudrest's shades
  (Shade of Belanaril 2, Shade of Falarielle 1), the later unit dying with
  a death line each time. None was pulled again in its log, and the shades
  were each followed by another boss.

63 pulls that were no kill, before or after, changed health to that of
the units there at the end: Reef Guardian 23, Nahviintaas 17, Z'Maja 13,
Velidreth 5, Symphony of Blades 3, Hiath the Battlemaster 1 and Tho'at
Shard 1. Two fights now continue the pull before them, whose health they
begin at (and one player carried dead into such a fight is the 68 ms).
35 pulls gained the new keys alone.
"""

from collections import Counter
from itertools import pairwise
from statistics import median

import boss_encounters
from anon_names import is_anon, row_identity
from archive_run import same_cycle

KILL, WIPE, LEFT, UNSEEN = "kill", "wipe", "left", "unseen"
STOPPED = "stopped"

# Another named boss unit with this share of the boss damage is one of
# the pull's bosses
BOSS_SHARE = 0.10
# A boss under this much health at its last line, the group standing, died
# out of the log's sight
LOW_HEALTH_KILL_PCT = 2.0
# A boss left under this much health died, however many of the group lay
# dead, so long as one stood (see the module: a phase boss that leaves all
# but dead)
NEAR_ZERO_KILL_PCT = 0.01
# A boss unit removed with no death line left the fight when a next form
# took its place: another unit of its name, added no longer than
# FORM_OVERLAP_MS before it was removed, that went on LEFT_GAP_MS or more
# after it (see the module, A boss in several units). Symphony of Blades'
# second form is added 0.6 to 5.3 s before the first is removed, every other
# boss's next form after it; the standing units a reset takes away go
# together, 1 ms apart
FORM_OVERLAP_MS = 8000
LEFT_GAP_MS = 1000
# A state with health this soon after a death is the dying line's own
REVIVE_MIN_MS = 1000
# A player at 0 health this long with no death line died (issue #221); one
# up again sooner did not. Every 0 a player survived in the maintainer's
# 391 split logs lasted under 1 s (the longest 964 ms); a longer hold only
# loses real deaths
ZERO_HEALTH_HOLD_MS = 1000
# A death line this soon after a death read from 0 health, the player not
# seen up between, is that death's own, written late (issue #221): death
# lines come up to 3,018 ms after the first 0, and a player's next death
# 13.7 s or more after one read from 0 health
ZERO_LINE_SAME_MS = 5000
# A fight that carries on the last pull (see the module)
CONTINUE_GAP_S = 60.0
CONTINUE_MAX_PCT = 97.0
CONTINUE_DRIFT_PCT = 5.0
# A player's time dead shows on their row from this share of the fight
DEAD_ROW_SHARE = 0.10
# Wipes that keep ending in one band of health
WALL_MIN_WIPES = 4
WALL_BAND_PCT = 10
# Lines in the run's hover lists
TOP = 3
# A second boss names the run with the first when it was the top unit in
# this share of the run's pulls
RUN_NAME_SHARE = 0.25

WORDS = {KILL: "Kill", WIPE: "Wipe", LEFT: "Left", UNSEEN: "Lost sight",
         STOPPED: "Logging stopped"}
CUT_WORD = "Cut"
WENT_ON = "group went on"


# ------------------------------------------------------------- engine --

def health_of(field) -> tuple[int, int] | None:
    """(current, max) from a unit state's 'current/max' health; None when
    the field is not one or the maximum is 0."""
    current, _, maximum = str(field).partition("/")
    try:
        current, maximum = int(current), int(maximum)
    except ValueError:
        return None
    return (current, maximum) if maximum > 0 else None


def pct(health) -> float | None:
    """A (current, max) pair as a percentage; None for none."""
    if not health:
        return None
    return 100.0 * health[0] / health[1]


def has_health(field) -> bool:
    """Whether a unit state's health field is above 0."""
    health = health_of(field)
    return health is not None and health[0] > 0


class BossHealth:
    """The bosses' health in one fight: per unit the first and the last
    'current/max' field a line carried, kept as written and read once
    when the pull is built (most of a boss fight's lines carry the boss,
    so the per-line work is two dict writes). A zone's first fight takes
    this object from the encounter the zone change made (the fight's own
    encounter is a new one, issue #282): it reads a boss from the zone's
    first sight of it, as it did before that issue, and one the group
    killed in the moments before the fight's line is still a kill."""

    __slots__ = ("first", "last")

    def __init__(self):
        self.first: dict[str, str] = {}
        self.last: dict[str, str] = {}

    def note(self, unit_id: str, field: str) -> None:
        if unit_id not in self.first:
            self.first[unit_id] = field
        self.last[unit_id] = field

    def first_of(self, unit_id: str) -> tuple[int, int] | None:
        return health_of(self.first[unit_id]) if unit_id in self.first else None

    def last_of(self, unit_id: str) -> tuple[int, int] | None:
        return health_of(self.last[unit_id]) if unit_id in self.last else None


class TimeDead:
    """Each player's time dead in one fight (see the module), keyed by the
    player's record id. A span is counted from the fight's start at the
    earliest: a player who fell before the pull is dead from its start.

    Players still dead when the last fight ended are carried into this
    one (carry): they stay down until a line shows them with health. Their
    time and their being dead at the end count only when this fight turns
    out to carry on the last pull (pull_outcome.continues); after a wipe
    the dead release and run back, and the log seldom shows them before
    the next pull.

    A player who got up by their own revive, raised by no one
    (esolog_tail.OWN_REVIVE_ABILITY_IDS: the death dialog's revive on the
    spot, a 4 s cast), is up again for their time dead but out of the
    fight: they stay dead for the kill or wipe verdict (out) until a combat
    line, a hit or a heal that carries their state with health, shows them
    back in it (alive's *fighting*). Players get up this way once a fight
    is decided, and the log's END_COMBAT can come seconds later: of the 412
    such revives inside a fight with a boss over 401 split logs, 392 are
    cast in its last 5 s, 242 of them in wipes. One pull, 12 of 12 dead,
    read Lost sight when the 7 who had stood up again by END_COMBAT counted
    as up (issue #223). One raised by another player is up for both."""

    __slots__ = ("_ended", "_out_at_end", "_paused", "_paused_carried", "at_end", "carried",
                 "carried_at_end", "carried_ms", "carried_out", "ms", "out", "revived", "since",
                 "start")

    def __init__(self):
        self.start = 0  # the fight's start, set at BEGIN_COMBAT
        self.since: dict[str, tuple[int, int]] = {}  # key -> (span start, death)
        self.ms: dict[str, int] = {}
        self.at_end: frozenset | None = None  # dead when the fight ended
        self.carried: dict[str, int] = {}  # key -> when the carried span began
        self.carried_ms: dict[str, int] = {}
        self.carried_at_end: frozenset = frozenset()
        self._ended = 0
        self._paused: dict[str, tuple[int, int]] = {}
        self._paused_carried: dict[str, int] = {}
        # Each return from the dead: (key, the death, the moment back, and
        # whether the player was dead since an earlier pull, the death then
        # this fight's start), for the fight's events (fight_events)
        self.revived: list[tuple[str, int, int, bool]] = []
        # Up again by their own revive and seen in no combat line since:
        # dead for the verdict (see the class), those of this fight and
        # those carried from the last, which count only as carried do
        self.out: set[str] = set()
        self.carried_out: set[str] = set()
        self._out_at_end: frozenset = frozenset()  # out when the fight ended

    def begin(self, start_ms: int, carried=(), carried_out=()) -> None:
        """BEGIN_COMBAT: the fight's start, the players still dead when
        the last fight ended, and those out of it then by their own revive (for
        the verdict alone, as carried). A zone's first fight takes this
        object from the encounter the zone change made (the fight's own
        encounter is a new one, issue #282), so a death before the pull is
        already here: its span starts at the fight's start, and time dead
        before the pull is dropped."""
        self.start = start_ms
        self.since = {key: (max(start, start_ms), death)
                      for key, (start, death) in self.since.items()}
        self.ms.clear()
        self.carried_ms.clear()
        for key in carried:
            if key not in self.since:
                self.carried.setdefault(key, start_ms)
        for key in carried_out:
            if key not in self.since and key not in self.carried and key not in self.out:
                self.carried_out.add(key)

    def keep(self, keys) -> None:
        """The new fight's list is *keys* (BEGIN_COMBAT, after begin): what
        is held for anyone else is dropped. A player who left while dead is
        off the list, and no line can show them up again under that key:
        left in, it kept every line of the fight read for health (watching)
        and went on into each fight that followed within CONTINUE_GAP_S
        (issue #267; over 401 split logs such a key came into 29 fights in
        10 logs, up to 8 in a row)."""
        for held in (self.since, self.carried, self._paused, self._paused_carried):
            for key in [key for key in held if key not in keys]:
                del held[key]
        self.out.intersection_update(keys)
        self.carried_out.intersection_update(keys)

    def rekey(self, old: str, new: str) -> None:
        """The player *old* came back on a new unit id, which their record
        takes as its key at BEGIN_COMBAT (CombatEncounter.start_fight_roster):
        what is held for them moves to it. The lines of the fight name them
        by the new key, so under the old one a player carried dead from the
        last fight was never seen up again, nor counted dead at the end
        (issue #267)."""
        for held in (self.since, self.carried, self._paused, self._paused_carried):
            if old in held:
                held[new] = held.pop(old)
        for held in (self.out, self.carried_out):
            if old in held:
                held.discard(old)
                held.add(new)
        self.revived = [(new if key == old else key, *rest) for key, *rest in self.revived]

    def died(self, key: str, timestamp_ms: int) -> None:
        self.carried.pop(key, None)
        self.out.discard(key)
        self.carried_out.discard(key)
        if key not in self.since:
            self.since[key] = (max(timestamp_ms, self.start), timestamp_ms)

    def alive(self, key: str, timestamp_ms: int, own_revive: bool = False,
              fighting: bool = False) -> None:
        """A line shows the player with health. *own_revive*: they got up
        by their own revive, so a span it closes leaves them out of the
        fight for the verdict; *fighting*: a combat line, which shows them
        in the fight (see the class)."""
        if fighting:
            self.out.discard(key)
            self.carried_out.discard(key)
        closed = carried = False
        began = self.carried.pop(key, None)
        if began is not None:
            carried = True
            self.carried_ms[key] = self.carried_ms.get(key, 0) + max(0, timestamp_ms - began)
            # Dead since an earlier pull (fight_events: no death of this fight's)
            self.revived.append((key, began, timestamp_ms, True))
        # Dead as the fight ended and up again before it carries on (the
        # group fighting on, waiting_hits): dead until now, not reopened
        # by resume
        paused_began = self._paused_carried.pop(key, None)
        if paused_began is not None:
            carried = True
            self.carried_ms[key] = (self.carried_ms.get(key, 0)
                                    + max(0, timestamp_ms - self._ended))
            self.revived.append((key, paused_began, timestamp_ms, True))
        paused = self._paused.get(key)
        if paused is not None and timestamp_ms - paused[1] >= REVIVE_MIN_MS:
            closed = True
            del self._paused[key]
            self.ms[key] = self.ms.get(key, 0) + max(0, timestamp_ms - self._ended)
            # Dead as the fight ended, up again as it carries on
            self.revived.append((key, paused[1], timestamp_ms, False))
        span = self.since.get(key)
        if span is not None and timestamp_ms - span[1] >= REVIVE_MIN_MS:
            closed = True
            del self.since[key]
            self.ms[key] = self.ms.get(key, 0) + max(0, timestamp_ms - span[0])
            self.revived.append((key, span[1], timestamp_ms, False))
        if own_revive:
            if closed:
                self.out.add(key)
            elif carried:
                self.carried_out.add(key)

    def watching(self) -> bool:
        """Whether any player is down (a line with their health matters),
        the fight's dead at its end included, should it carry on, or out of
        it by their own revive."""
        return bool(self.since or self.carried or self._paused or self._paused_carried
                    or self.out or self.carried_out)

    def watches(self, key: str) -> bool:
        return self.dead(key) or key in self.out or key in self.carried_out

    def dead(self, key: str) -> bool:
        """Whether the player is held dead: in the fight, carried into it,
        or as it ended. Not one out of it by their own revive, who is up and
        can die again."""
        return (key in self.since or key in self.carried or key in self._paused
                or key in self._paused_carried)

    def end(self, timestamp_ms: int) -> None:
        """END_COMBAT: close every span; those were dead at the end, and
        so were those out of the fight by their own revive."""
        self.at_end = frozenset(self.since) | frozenset(self.out)
        self._out_at_end = frozenset(self.out)
        for key, (start, _death) in self.since.items():
            self.ms[key] = self.ms.get(key, 0) + max(0, timestamp_ms - start)
        self.carried_at_end = frozenset(self.carried) | frozenset(self.carried_out)
        for key, began in self.carried.items():
            self.carried_ms[key] = self.carried_ms.get(key, 0) + max(0, timestamp_ms - began)
        self._ended = timestamp_ms
        self._paused = dict(self.since)
        self._paused_carried = dict(self.carried)
        self.since.clear()
        self.carried.clear()

    def late_death(self, key: str, timestamp_ms: int) -> None:
        """A death logged just after END_COMBAT (LATE_DEATH_GRACE_MS): dead
        at the end, and still dead should the fight carry on. *timestamp_ms*
        is the death's own time, which for one read from 0 health can lie
        before END_COMBAT (issue #221): alive's REVIVE_MIN_MS counts from
        it. Dead again, the player is no longer out by their own revive
        (died)."""
        self.at_end = (self.at_end or frozenset()) | {key}
        self.out.discard(key)
        self.carried_out.discard(key)
        self._out_at_end = self._out_at_end - {key}
        self._paused.setdefault(key, (timestamp_ms, timestamp_ms))

    def resume(self) -> None:
        """The fight carries on (COMBAT_RESUME_MS, or the group fighting
        on): reopen, from the end, the spans the end closed, but for the
        players up again since (alive). A death since is in since already
        (the engine's died, between the lines)."""
        for key, (_start, death) in self._paused.items():
            self.since[key] = (self._ended, death)
        for key, began in self._paused_carried.items():
            self.carried_ms[key] = self.carried_ms.get(key, 0) - max(0, self._ended - began)
            self.carried[key] = began
        self._paused = {}
        self._paused_carried = {}
        self.at_end = None
        self._out_at_end = frozenset()
        self.carried_at_end = frozenset()

    def dead_at_end(self) -> frozenset:
        if self.at_end is not None:
            return self.at_end
        return frozenset(self.since) | frozenset(self.out)

    def still_dead(self) -> frozenset:
        """Those dead as the fight ended and not seen up again since
        (alive), the players the next fight carries (begin): one seen up
        between the fights, on whatever line (issue #223), stood as the next
        pull began, though their being dead at this fight's end stands."""
        if self.at_end is None:
            return frozenset(self.since) | frozenset(self.carried)
        # With those carried into this fight and never seen up in it: a
        # pull cut into three parts keeps its dead from the first part
        # into the third
        return frozenset(self._paused) | frozenset(self._paused_carried)

    def still_out(self) -> frozenset:
        """Those out of the fight by their own revive and seen in no combat line
        since, the next fight's carried_out (begin): dead for its verdict,
        should it carry this pull on, though not for its time dead. With
        those carried out into this fight and seen in no combat line of it
        (a pull cut into three parts)."""
        return frozenset(self.out) | frozenset(self.carried_out)

    def out_at_end(self) -> frozenset:
        """Those on the dead-at-the-end list by their own revive alone (out): up
        again before the fight ended, so their last death did not last to
        its end (the pull's out_at_end, which the Deaths tab reads)."""
        if self.at_end is not None:
            return self._out_at_end
        return frozenset(self.out)

    def totals(self, end_ms: int, carried: bool = False) -> dict[str, int]:
        """Milliseconds dead per player, spans still open counted to
        *end_ms*; with *carried*, the carried players' time too."""
        out = dict(self.ms)
        for key, (start, _death) in self.since.items():
            out[key] = out.get(key, 0) + max(0, end_ms - start)
        if carried:
            for key, ms in self.carried_ms.items():
                out[key] = out.get(key, 0) + ms
            for key, began in self.carried.items():
                out[key] = out.get(key, 0) + max(0, end_ms - began)
        return {key: ms for key, ms in out.items() if ms > 0}


def twins_up(pull: dict) -> list:
    """The known twins last seen over LOW_HEALTH_KILL_PCT, or with any
    health where the log stopped in combat, the one that took more damage
    first; [] for a pull of any other boss."""
    if boss_encounters.from_pull(pull) is None:
        return []
    floor = 0 if pull.get("log_stopped") else LOW_HEALTH_KILL_PCT
    return [name for name, (_start, left) in pull["health"].items()
            if left is not None and left > floor]


def twin_alive(pull: dict, half_dead: bool) -> bool:
    """Whether one of the known twins lived as the pull ended: last seen
    up, unless it can only have died out of sight (see the module), up again
    after a death line with the other down, and the logging player and most
    of the group standing. With the log stopped in combat none died so."""
    up = twins_up(pull)
    if not up:
        return False
    return bool(half_dead or pull.get("log_stopped") or pull.get("local_dead_at_end")
                or len(up) == len(pull["health"])
                or set(up) - set(pull["twins_died"]))


def verdict(pull: dict) -> str:
    """KILL, WIPE, STOPPED, UNSEEN or LEFT from a pull record's facts (see
    the module)."""
    dead = len(pull.get("dead_at_end") or ())
    players = max(int(pull.get("players") or 0), 1)
    half = dead >= 1 and dead * 2 >= players
    left = pull.get("health_left")
    # With the log stopped in combat, only a death the log says
    stopped = bool(pull.get("log_stopped"))
    if (pull.get("boss_died") or (left is not None and not stopped and (
            (left < NEAR_ZERO_KILL_PCT and dead < players)
            or (left < LOW_HEALTH_KILL_PCT and not half)))) and not (
                twin_alive(pull, half) or pull.get("units_up")):
        return KILL
    if half:
        return WIPE
    if stopped:
        return STOPPED
    if pull.get("local_dead_at_end"):
        return UNSEEN
    return LEFT


def judged(pull: dict) -> dict:
    """*pull* with its outcome set (verdict). Known twins not killed, the
    boss last seen down, take the name and the health of the one still up,
    or a wipe would read 'Wipe, Zilyesset 0.00%'."""
    pull["outcome"] = verdict(pull)
    if pull["outcome"] != KILL:
        up = twins_up(pull)
        if up and pull["boss"] not in up:
            pull["boss"] = up[0]
            pull["health_start"], pull["health_left"] = pull["health"][up[0]]
    return pull


def units_left(units, end) -> set:
    """The ids of the boss units that left the fight (see the module, A
    boss in several units). *units*: (unit id, name, died, added, ended)
    per boss unit a line of the fight carried: *added* the time of its
    UNIT_ADDED, None when the log gave none, and *ended* the time of its
    death line, else that of its UNIT_REMOVED, else None for one still
    there, which is taken to have gone on to *end*, the fight's end. A
    unit left when it was removed with no death line and a next form took
    its place: another unit of its name, added no longer than
    FORM_OVERLAP_MS before that removal, that went on LEFT_GAP_MS or more
    after it."""
    left = set()
    for unit_id, name, died, _added, ended in units:
        if died or ended is None:
            continue
        for other_id, other_name, _died, added, other_ended in units:
            if other_id == unit_id or other_name != name or added is None:
                continue
            went_on = (end if other_ended is None else other_ended) - ended
            if added >= ended - FORM_OVERLAP_MS and went_on >= LEFT_GAP_MS:
                left.add(unit_id)
                break
    return left


def _several_units(record: dict, bosses, health: BossHealth, main_id, left) -> None:
    """Set on *record* what a boss in several units asks for (see the
    module): the boss, as the fight ended, is its units with a death line
    and those that had not left. When they are more than the unit that
    took the most damage, or another one, the boss died when each of them
    did, its health is what is left of them together, and 'units_up'
    counts those standing, which verdict takes as no kill. 'units_health'
    is the last health of each one with no death line, in percent of its
    own: where the next fight can begin, should it carry this one on
    (continues), since it begins on one unit and not on them together."""
    units = []
    for unit_id, name, _damage, died in bosses:
        state = health.last_of(unit_id)
        if name == record["boss"] and state is not None and unit_id not in left:
            units.append((unit_id, died, state))
    if not units or [unit_id for unit_id, _died, _state in units] == [main_id]:
        return
    record["units"] = len(units)
    record["units_up"] = sum(1 for _id, died, state in units
                             if not died and pct(state) > LOW_HEALTH_KILL_PCT)
    record["units_health"] = sorted(pct(state) for _id, died, state in units if not died)
    record["boss_died"] = all(died or state[0] == 0 for _id, died, state in units)
    # A unit with a death line is at 0, whatever its last line carried
    health_left = (100.0 * sum(0 if died else state[0] for _id, died, state in units)
                   / sum(state[1] for _id, _died, state in units))
    record["health_left"] = record["health"][record["boss"]][1] = health_left


def pull_record(bosses, health: BossHealth, trial_done: bool, players: int,
                dead_at_end, local_dead_at_end: bool, start_s=None, end_s=None,
                zone: str = "", out_at_end=(),
                encounter: boss_encounters.BossEncounter | None = None,
                left=(), log_stopped: bool = False, twins=()) -> dict | None:
    """The fight's pull, or None in a fight without a named boss the
    players damaged. *bosses*: (unit id, name, damage, died) per boss unit
    the players damaged, died meaning a death line in the fight, and per
    boss unit they did not damage that a line of the fight carried, which
    counts only as another unit of the boss (_several_units) or as a
    twin (*twins*). *left*: the
    ids of those that left the fight before it ended (units_left).
    *out_at_end*: those of *dead_at_end* there by their own revive alone
    (TimeDead.out_at_end). *encounter*: the known twins, resolved from the
    damaged bosses' monster ids: each of them damaged is one of the pull's
    bosses, whatever its share, since the verdict asks about both.
    *twins*: the ids of the units of *bosses* that are *encounter*'s
    members: one a line carried that the players did not damage is one
    of the pull's bosses too (Known twins, a twin never hit), unless it
    left the fight. *log_stopped*: the log stopped with the fight still
    in combat (see the module); only such a pull holds the key."""
    named = [b for b in bosses if b[1] and b[2] > 0]
    if not named:
        return None
    named.sort(key=lambda b: -b[2])
    total = sum(b[2] for b in bosses if b[2] > 0)
    main_id, main_name, _damage, main_died = named[0]
    pull_bosses, by_name = [], {}
    unhit = [b for b in bosses if encounter is not None and b[1] and b[2] <= 0
             and b[0] in set(twins) and b[0] not in set(left)]
    for unit_id, name, damage, _died in named + unhit:
        if unit_id != main_id and damage < BOSS_SHARE * total and encounter is None:
            continue
        if name not in by_name:
            pull_bosses.append(name)
            by_name[name] = [pct(health.first_of(unit_id)), pct(health.last_of(unit_id))]
    last = health.last_of(main_id)
    record = {
        "boss": main_name,
        "bosses": pull_bosses,
        # Empty means resolved but unlisted/ambiguous, not a legacy record.
        "encounter_id": encounter.key if encounter is not None else "",
        "health_start": pct(health.first_of(main_id)),
        "health_left": pct(last),
        "health": by_name,
        "boss_died": bool(main_died or trial_done or (last is not None and last[0] == 0)),
        "players": int(players),
        "dead_at_end": sorted(str(key) for key in dead_at_end),
        # Those of dead_at_end up again before the end, by their own revive: dead
        # for the verdict alone (issue #223)
        "out_at_end": sorted(str(key) for key in out_at_end),
        "local_dead_at_end": bool(local_dead_at_end),
        "start_s": start_s,
        "end_s": end_s,
        "zone": zone,
        "continues": False,
        # Set from the fights after it (mark_context): the next fight
        # carries this one on; a Lost sight pull whose boss never came back
        # while another was pulled
        "cut": False,
        "went_on": False,
    }
    if log_stopped:
        record["log_stopped"] = True
    if encounter is not None:
        record["twins_died"] = sorted({name for _id, name, _damage, died in named if died})
    if trial_done:
        record["outcome"] = KILL
        return record
    _several_units(record, bosses, health, main_id, set(left))
    if log_stopped:
        _boss_still_up(record, bosses, health, set(left))
    return judged(record)


def _boss_still_up(record: dict, bosses, health: BossHealth, left: set) -> None:
    """The log stopped in combat (see the module) with *record*'s boss dead
    and a unit of another of the pull's bosses up, with no death line and
    any health at its last line: the fight goes on with that unit, the
    most damaged such one, so it is the pull's boss, and the pull no kill.
    A known twin up again after its death line is twin_alive's."""
    if not record["boss_died"]:
        return
    for unit_id, name, _damage, died in sorted(bosses, key=lambda b: -b[2]):
        state = health.last_of(unit_id)
        if (name != record["boss"] and name in record["health"] and not died
                and unit_id not in left and state is not None and state[0] > 0):
            reading = [pct(health.first_of(unit_id)), pct(state)]
            record["health"][name] = reading
            record.update(boss=name, health_start=reading[0], health_left=reading[1],
                          boss_died=False)
            for key in ("units", "units_up", "units_health"):  # the dead boss's
                record.pop(key, None)
            return


def continues(previous: dict | None, pull: dict | None) -> bool:
    """Whether *pull* carries on *previous*, the last pull (see the
    module)."""
    if not previous or not pull or previous.get("outcome") == KILL:
        return False
    if previous.get("zone") != pull.get("zone"):
        return False
    gap = None
    if previous.get("end_s") is not None and pull.get("start_s") is not None:
        gap = pull["start_s"] - previous["end_s"]
    if gap is None or not 0 <= gap <= CONTINUE_GAP_S:
        return False
    for name, (start, _left) in (pull.get("health") or {}).items():
        before = (previous.get("health") or {}).get(name)
        if before is None or start is None or before[1] is None:
            continue
        # A boss in several units was left at the health of each one
        # standing, and this fight begins on one of them: one part way
        # down, since a new pull's first reading can be within the drift
        # of a unit left untouched
        lefts = [before[1]]
        if name == previous.get("boss") and previous.get("units_health"):
            lefts = [left for left in previous["units_health"] if left < CONTINUE_MAX_PCT]
        if start < CONTINUE_MAX_PCT and any(abs(start - left) <= CONTINUE_DRIFT_PCT
                                            for left in lefts):
            return True
    return False


def carry_on(previous: dict, pull: dict) -> None:
    """*pull* carries on *previous* (continues): a twin that died in the
    earlier part had died in this pull."""
    pull["continues"] = True
    if previous.get("twins_died") and "twins_died" in pull:
        pull["twins_died"] = sorted({*previous["twins_died"], *pull["twins_died"]})
        pull["boss_died"] = pull["boss_died"] or pull["boss"] in pull["twins_died"]
        judged(pull)


def note_late_death(pull: dict | None, key: str, local: bool) -> None:
    """A death logged just after END_COMBAT (LATE_DEATH_GRACE_MS): the
    player was dead at the end, which can turn the verdict."""
    if not pull:
        return
    if str(key) not in pull["dead_at_end"]:
        pull["dead_at_end"] = sorted(pull["dead_at_end"] + [str(key)])
    # Dead again, and to the end: no longer there by their own revive alone
    if str(key) in (pull.get("out_at_end") or ()):
        pull["out_at_end"] = [k for k in pull["out_at_end"] if k != str(key)]
    if local:
        pull["local_dead_at_end"] = True
    judged(pull)


def note_trial_end(pull: dict | None) -> None:
    """The run's END_TRIAL, logged after the fight that completed it was
    sent (an arena's, about 4 s later): that fight's boss died, in each of
    its units, so a death counted later (judged) leaves it a kill."""
    if not pull:
        return
    pull["boss_died"] = True
    if pull.get("units_up"):
        pull["units_up"] = 0
    pull["outcome"] = KILL


def carry_dead(pull: dict | None, keys) -> None:
    """The players carried into a fight that turned out to continue the
    last pull, still down when it ended (TimeDead.carried_at_end)."""
    if not pull or not keys:
        return
    pull["dead_at_end"] = sorted(set(pull["dead_at_end"]) | {str(key) for key in keys})
    judged(pull)


def mark_context(entries) -> list:
    """Set each pull's 'cut' and 'went_on' from the fights after it in
    one instance (*entries*, in order; see the module): cut for a fight
    the next fight of its pull carries on, went_on for the last fight of a
    Lost sight pull when a later pull is of another boss and none of this
    one. In the Infinite Archive a later pull of this boss is one of its
    cycle of the run only (archive_run.same_cycle, as in runs): a block
    there is a whole run, in which a boss's name comes again arcs later,
    and that pull took 'group went on' off the fight the group had gone on
    from. Returns the entries whose flags changed."""
    changed = []
    all_pulls = pulls(entries)
    for index, pull in enumerate(all_pulls):
        later = [p[0] for p in all_pulls[index + 1:]]
        for position, fight in enumerate(pull):
            record = _pull_of(fight)
            cut = position < len(pull) - 1
            went_on = (not cut and record.get("outcome") == UNSEEN and bool(later)
                       and not any(_shares_boss(record, _pull_of(other))
                                   and same_cycle(fight, other) for other in later))
            if bool(record.get("cut")) != cut or bool(record.get("went_on")) != went_on:
                changed.append(fight)
            record["cut"], record["went_on"] = cut, went_on
    return changed


# --------------------------------------------------------------- text --

def health_text(value) -> str:
    """'62%', '8.1%', '0.04%'; '' for none."""
    if value is None:
        return ""
    if value < 1:
        return f"{value:.2f}%"
    if value < 10:
        return f"{value:.1f}%"
    return f"{value:.0f}%"


def clock(seconds) -> str:
    """A span: '48s', '1:12' (rounded), as the fight list writes a fight's
    duration (fight_render's _fmt_duration is this)."""
    whole = max(0, round(float(seconds or 0)))
    return f"{whole}s" if whole < 60 else f"{whole // 60}:{whole % 60:02d}"


def dps_text(dps) -> str:
    """A dps figure: '1.50M', '61.8k', '950' (fight_render's _fmt_dps is
    this, so the pane, Copy fight and the session recap agree)."""
    dps = float(dps or 0)
    if dps >= 1_000_000:
        return f"{dps / 1_000_000:.2f}M"
    if dps >= 1_000:
        return f"{dps / 1_000:.1f}k"
    return f"{dps:.0f}"


def mmss(seconds) -> str:
    """A time into a fight: '1:38' (whole seconds, cut down), as the death
    recap writes it (fight_render's _clock_s and death_render's _clock are
    this)."""
    whole = max(0, int(seconds or 0))
    return f"{whole // 60}:{whole % 60:02d}"


def at_clock(ms) -> str:
    """mmss from milliseconds into the fight: '1:42'."""
    return mmss(max(0, int(ms or 0)) // 1000)


def outcome_text(pull: dict | None, title: str = "") -> str:
    """'Kill', 'Wipe 62%', 'Left 84%', 'Lost sight 31%, group went on',
    'Logging stopped 45%', 'Cut 63%' for a fight the next one carries on
    (the pull's 'cut' and 'went_on', mark_context); '' without a pull. The
    boss is named when it is not the row's *title* (another unit took more
    damage than it). Known twins omit a redundant member on kills and
    attribute non-kill health to the member, including callers without a
    title."""
    if not pull:
        return ""
    encounter = boss_encounters.from_pull(pull)
    if encounter is not None and not title:
        title = encounter.name
    outcome = pull.get("outcome")
    if outcome == KILL:
        word = WORDS[KILL]
        boss = pull.get("boss") or ""
        if encounter is not None and title == encounter.name:
            return word
        return f"{word} ({boss})" if title and boss and boss != title else word
    cut = bool(pull.get("cut"))
    word = CUT_WORD if cut else WORDS.get(outcome, "")
    health = health_text(pull.get("health_left"))
    boss = pull.get("boss") or ""
    if title and boss and boss != title:
        text = f"{word}, {boss} {health}".rstrip()
    else:
        text = f"{word} {health}".rstrip()
    if pull.get("went_on") and not cut:
        text += f", {WENT_ON}"
    return text


def fight_outcome_text(entry, title: str | None = None) -> str:
    """outcome_text of a fight *entry*'s pull, the row's *title* its
    boss_name unless given. A fight with no pull that the log stopped in
    says 'Logging stopped' (issue #474): trash, or a boss nobody had hit.
    It has no verdict, as no fight without a pull has, and no health.

    Of the 15 fights still in combat as the maintainer's 438 split logs
    stop (issue #460), 8 have no pull, the three at END_LOG among them: two
    Opulent Ordeal add waves, 736 s and 256 s, and 23 s in the Night
    Market. They read like fights that ended."""
    if title is None:
        title = getattr(entry, "boss_name", "") or ""
    text = outcome_text(getattr(entry, "pull", None), title)
    if not text and getattr(entry, "log_stopped", False):
        return WORDS[STOPPED]
    return text


def _pull_of(entry):
    return getattr(entry, "pull", None)


def _shares_boss(a: dict, b: dict) -> bool:
    first, second = boss_encounters.from_pull(a), boss_encounters.from_pull(b)
    if first is not None and second is not None:
        return first == second and a.get("zone") == b.get("zone")
    return bool(set(a.get("bosses") or [a.get("boss")]) & set(b.get("bosses") or [b.get("boss")]))


def same_boss(a: dict, b: dict) -> bool:
    """Whether two pulls are of one boss wherever they were fought
    (evening_pulls): the same known encounter, or each one's boss among the
    other's. Sharing any boss, which joins two pulls that follow one another
    (runs), asks too little of pulls an hour apart: a Cloudrest shade that
    comes back in Z'Maja's fight would make that fight one of the shade's."""
    if None not in (boss_encounters.from_pull(a), boss_encounters.from_pull(b)):
        return _shares_boss(a, b)
    return (a.get("boss") in (b.get("bosses") or [b.get("boss")])
            and b.get("boss") in (a.get("bosses") or [a.get("boss")]))


def pulls(entries) -> list:
    """The pulls among *entries*, in order: each the list of fights that
    make it (a pull the log cut in two is two fights)."""
    out = []
    for entry in entries:
        pull = _pull_of(entry)
        if not pull:
            continue
        if pull.get("continues") and out and _shares_boss(_pull_of(out[-1][-1]), pull):
            out[-1].append(entry)
        else:
            out.append([entry])
    return out


def runs(entries) -> list:
    """Pulls in a row on one encounter: lists of pulls (see pulls), a new
    run at a pull that shares no boss with the last, after a kill, and in
    the Infinite Archive at a pull of another cycle or another run
    (archive_run.same_cycle, issue #454): a cycle's boss is another
    encounter than the last cycle's, whatever its name, and a boss whose
    death the log did not show, a pull that reads 'Lost sight', would else
    take the next pull of that name into its run, across the list's cycle
    row. A fight with no place parts nothing: a boss's wipe and its kill
    are one run when the count was lost between the two."""
    out = []
    for pull in pulls(entries):
        first = _pull_of(pull[0])
        if out:
            before = out[-1][-1][-1]
            last = _pull_of(before)
            if (last.get("outcome") != KILL and _shares_boss(last, first)
                    and same_cycle(before, pull[0])):
                out[-1].append(pull)
                continue
        out.append([pull])
    return out


def run_encounter(run) -> boss_encounters.BossEncounter | None:
    """The known encounter half of the run's pulls or more are of."""
    known = Counter(found for pull in run
                    if (found := boss_encounters.from_pull(_pull_of(pull[-1]))) is not None)
    for encounter, count in known.most_common(1):
        if count * 2 >= len(run):
            return encounter
    return None


def run_name(run) -> str:
    """A known encounter's name, when half of the pulls or more are its
    own: one pull that took another boss along does not rename a night.
    Otherwise its pulls' top boss and the second most frequent joined to it
    ('Reactor and Reducer') only when it was the top in RUN_NAME_SHARE of
    the pulls or more: an add on top once in a long run does not name it."""
    encounter = run_encounter(run)
    if encounter is not None:
        return encounter.name
    counts = Counter(_pull_of(pull[-1]).get("boss") for pull in run)
    common = [(name, n) for name, n in counts.most_common(2) if name]
    if not common:
        return "Boss"
    names = [common[0][0]]
    if len(common) > 1 and common[1][1] >= RUN_NAME_SHARE * len(run):
        names.append(common[1][0])
    return " and ".join(names)


def _fight_entries(run) -> list:
    return [fight for pull in run for fight in pull]


def run_summary(run) -> str:
    """'Lord Falgravn: 13 pulls, best 48%, 9 wipes at 80 to 90%, 48s
    between pulls'; 'Captain Vrol: 2 pulls, killed on pull 2, ...'."""
    count = len(run)
    parts = [f"{count} pull{'s' if count != 1 else ''}"] + run_outcome_parts(run)
    return f"{run_name(run)}: " + ", ".join(parts)


def run_outcome_parts(run) -> list:
    """The run's summary after its count of pulls, in parts: 'killed on
    pull 13', or 'best 48%', of known twins 'best Zilyesset 48%', whose
    health it is (and 'lost sight on pull 2, group went on'),
    the wipes in one band of health, the time between pulls. The Instance
    tab's Result column writes them too (gui.instance_render)."""
    count = len(run)
    parts = []
    finals = [_pull_of(pull[-1]) for pull in run]
    last = finals[-1]
    if last.get("outcome") == KILL:
        parts.append(f"killed on pull {count}")
    else:
        best = best_text(run, finals)
        if best:
            parts.append(f"best {best}")
        if last.get("outcome") == UNSEEN and last.get("went_on"):
            parts.append(f"lost sight on pull {count}, {WENT_ON}")
    wall = wall_text(finals)
    if wall:
        parts.append(wall)
    gaps = []
    for before, after in pairwise(run):
        end, start = _pull_of(before[-1]).get("end_s"), _pull_of(after[0]).get("start_s")
        if end is not None and start is not None and 0 <= start - end <= 3600:
            gaps.append(start - end)
    if gaps:
        parts.append(f"{clock(median(gaps))} between pulls")
    return parts


def best_text(run, finals) -> str:
    """The lowest health one of the pull records *finals* left the boss
    at, '15%', of known twins with whose it is, 'Zilyesset 48%'; '' when
    none has a health. *run*: the pulls they are of (run_encounter)."""
    seen = [p for p in finals if p.get("health_left") is not None]
    if not seen:
        return ""
    best = min(seen, key=lambda p: p["health_left"])
    whose = f"{best.get('boss')} " if run_encounter(run) is not None else ""
    return f"{whose}{health_text(best['health_left'])}"


def wall_text(finals) -> str:
    """'9 wipes at 80 to 90%' when WALL_MIN_WIPES or more of the pull
    records *finals* are wipes and half of those or more ended in one band
    of WALL_BAND_PCT; '' otherwise."""
    wipes = [p.get("health_left") for p in finals
             if p.get("outcome") == WIPE and p.get("health_left") is not None]
    if len(wipes) < WALL_MIN_WIPES:
        return ""
    band, inside = Counter(min(int(h // WALL_BAND_PCT), 100 // WALL_BAND_PCT - 1)
                           for h in wipes).most_common(1)[0]
    if inside * 2 < len(wipes):
        return ""
    low = band * WALL_BAND_PCT
    return f"{inside} wipes at {low} to {low + WALL_BAND_PCT}%"


def what_ended(pulls) -> dict:
    """What ended *pulls* (lists of fights, as pulls() gives them: a run's,
    or every pull of an instance), counted once for the run row's hover
    (run_details) and the Instance tab (gui.instance_render), which each
    write it their own way:

    - bosses: the bosses the pulls name, in order;
    - firsts, killers: Counters of the first death of each pull (in its
      first fight with one, a pull the log cut in two being in order) and
      of every death, each as (ability, killer), the killer '' when it is
      one of those bosses; by_boss and total: the deaths the bosses dealt,
      of all;
    - dead: a Counter of each player's time dead in ms, by who they are
      (anon_names.row_identity): the handle or, for a player with no name
      in the log, their logging session and letter, or their unit id when
      they have none;
      who: each one's name and their row in the last fight that counted
      their time, None when it had none; an anonymous member's name is
      the one the latest of the fights gives them, 'anon-a' once a second
      member came, as the Instance tab's table names them."""
    bosses = []
    for pull in pulls:
        for fight in pull:
            for boss in _pull_of(fight).get("bosses") or []:
                if boss not in bosses:
                    bosses.append(boss)

    def death(recap):
        killer = str(recap.get("killer") or "")
        return (str(recap.get("ability") or "unknown"),
                "" if not killer or killer in bosses else killer)

    firsts, killers, dead, who = Counter(), Counter(), Counter(), {}
    latest = {}  # an anonymous member's name in the latest fight with a row of theirs
    by_boss = 0
    for pull in pulls:
        for fight in pull:
            recaps = getattr(fight, "death_recaps", None) or []
            if recaps:
                firsts[death(min(recaps, key=lambda r: int(r.get("time_ms") or 0)))] += 1
                break
    for fight in _fight_entries(pulls):
        recaps = getattr(fight, "death_recaps", None) or []
        for recap in recaps:
            killers[death(recap)] += 1
            if str(recap.get("killer") or "") in bosses:
                by_boss += 1
        names = {str(r.get("unit_id", "")): str(r.get("name") or "") for r in recaps}
        kept = {str(r.get("unit_id", "")): str(r.get("anon_letter") or "") for r in recaps}
        rows = {str(p.get("unit_id", "")): p for p in (getattr(fight, "players", None) or [])}
        session = getattr(fight, "session_stamp", "")
        for key, ms in (getattr(fight, "time_dead", None) or {}).items():
            name = names.get(str(key))
            if not name:
                continue
            ident = row_identity(name, kept.get(str(key)), session, key)
            dead[ident] += int(ms)
            who[ident] = (name, rows.get(str(key)))
        for unit_id, row in rows.items():
            name, letter = row.get("name"), row.get("anon_letter")
            if letter and is_anon(name):
                latest[row_identity(name, letter, session, unit_id)] = name
    who = {ident: (latest.get(ident, name), row) for ident, (name, row) in who.items()}
    return {"bosses": bosses, "firsts": firsts, "killers": killers, "by_boss": by_boss,
            "total": sum(killers.values()), "dead": dead, "who": who}


def run_details(run, names=None, longest_dead: bool = False) -> list:
    """The run's hover lines under its summary (what_ended): the first
    death of each pull, the killers over every death of the run and the
    share by its bosses, and, with *longest_dead*, the players who spent
    longest dead, a player with no name in the log by their row's role
    and class (*names*: the Hide names mask; None keeps every name). Only
    the hover asks for that last line (gui.fight_list.run_tooltip): the
    session recap, a text posted to a channel, names no player for their
    time dead (issue #301), and a screen reader hears no player named on a
    row of the list. Off unless asked, so a new copy built on these lines
    does not bring the names back by default."""
    ended = what_ended(run)

    def shown(name):
        return names.text(name) if names is not None else name

    def counted(counter):
        return ", ".join(f"{ability} ({shown(killer)}) {n}" if killer else f"{ability} {n}"
                         for (ability, killer), n in counter.most_common(TOP))

    def dead_label(ident):
        name, row = ended["who"][ident]
        if is_anon(name) and row:
            return f"{name} ({row.get('role') or '?'}, {row.get('class_abbr') or '?'})"
        return name

    lines = []
    if ended["firsts"]:
        lines.append(f"First deaths: {counted(ended['firsts'])}")
    if ended["killers"]:
        line = f"Killers: {counted(ended['killers'])}"
        if ended["by_boss"]:
            line += f"; {100 * ended['by_boss'] / ended['total']:.0f}% by {run_name(run)}"
        lines.append(line)
    if longest_dead and ended["dead"]:
        lines.append("Most time dead: " + ", ".join(
            f"{shown(dead_label(ident))} {clock(ms / 1000)}"
            for ident, ms in ended["dead"].most_common(TOP)))
    return lines


NAME = "name"  # a part of a line that is a name the Hide names mask may hide


def first_death_parts(entry) -> list:
    """The first-death line as parts: strings, and (NAME, name) for the
    player and the killer, which a frontend passes through its Hide names
    mask (a killer is an enemy, which the mask keeps, or a player). []
    for a fight without a death. See first_death_text."""
    recaps = getattr(entry, "death_recaps", None) or []
    if not recaps:
        return []
    first = min(recaps, key=lambda r: int(r.get("time_ms") or 0))
    parts = ["First death: ", (NAME, str(first.get("name") or "unknown")),
             f" to {first.get('ability') or 'unknown'}"]
    killer = str(first.get("killer") or "")
    if killer:
        parts += [" (", (NAME, killer), ")"]
    deaths = int(getattr(entry, "deaths", 0) or len(recaps))
    parts.append(f" at {at_clock(first.get('time_ms'))} · {deaths} death{'s' if deaths != 1 else ''}")
    pull = _pull_of(entry)
    if pull and pull.get("outcome") == WIPE:
        later = float(getattr(entry, "duration_s", 0) or 0) - int(first.get("time_ms") or 0) / 1000
        if later >= 1:
            parts.append(f" · the pull ended {clock(later)} later")
    return parts


def first_death_text(entry, names=None) -> str:
    """'First death: @x to Grievous Pulse (Lord Falgravn) at 1:42 · 14
    deaths · the pull ended 1:12 later'; the last part only on a wipe;
    '' for a fight without a death. *names*: the Hide names mask."""
    out = []
    for part in first_death_parts(entry):
        if isinstance(part, tuple):
            out.append(names.text(part[1]) if names is not None else part[1])
        else:
            out.append(part)
    return "".join(out)


def dead_ms_of(entry, unit_id) -> int:
    """The player's time dead in the fight, in milliseconds."""
    return int((getattr(entry, "time_dead", None) or {}).get(str(unit_id), 0) or 0)


def dead_row_text(entry, unit_id) -> str:
    """'dead 1:32' for a player dead DEAD_ROW_SHARE or more of the fight;
    '' otherwise."""
    ms = dead_ms_of(entry, unit_id)
    duration = float(getattr(entry, "duration_s", 0) or 0)
    if ms <= 0 or duration <= 0 or ms / 1000 < DEAD_ROW_SHARE * duration:
        return ""
    return f"dead {clock(ms / 1000)}"


def dead_hover_text(entry, unit_id) -> str:
    """'Dead for 1:32 of 5:10 (30%)'; '' for a player never down."""
    ms = dead_ms_of(entry, unit_id)
    duration = float(getattr(entry, "duration_s", 0) or 0)
    if ms <= 0 or duration <= 0:
        return ""
    share = min(100.0, 100.0 * ms / 1000 / duration)
    return f"Dead for {clock(ms / 1000)} of {clock(duration)} ({share:.0f}%)"
