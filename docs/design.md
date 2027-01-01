# Design notes

How ESO Log Tail solves the problems that are not obvious from the code's
shape: what the encounter log really carries, which game data is trusted
for what, and the rules chosen after measuring real logs. Every note here
is the docstring or a tagged comment of the code it describes, collected by
`scripts/build_design_doc.py`; edit the code, then rerun the script. The
link under each note is where it lives.

## The encounter log: unit states and effects

### ESOLogAnalyzer._handle_effect_changed

*[src/esolog_tail.py:4678](../src/esolog_tail.py#L4678)*

A buff or debuff coming, going or refreshing: the tracked effects
(every row of the timeline strip), and enemy health.

Design: an EFFECT_CHANGED line is ``changeType, stackCount,
castTrackId, abilityId, <sourceUnitState>, <targetUnitState>``. A
unit state is ten fields (unitId, health, magicka, stamina,
ultimate, werewolf, shield, x, y, heading), so the source's id is
fields[4] and the target's fields[14]; the target state is a single
"*" when the effect is on the source itself. Reading the target from
the wrong offset (fields[10], the source's shield, nearly always
"0") made every group buff look as if it were only ever on its
caster, so the one reader, extract_effect_fields, serves every
consumer here. Enemy health is read from the target state when the
target is explicit and from the source state when it is "*"; the
source state's health is never the target's.

## Fight boundaries: fights the game cuts in two

### Fights the game cuts in two

*[src/esolog_tail.py:93](../src/esolog_tail.py#L93)*

The game ends and restarts combat in the middle of a fight, most often when the logging player is resurrected: END_COMBAT, then BEGIN_COMBAT a moment later. 48 logs of April to October 2026 held 53 such pairs, 0 to 484 ms apart, 45 of them straight after the player accepted a resurrection. A BEGIN_COMBAT this soon after END_COMBAT continues that fight when an enemy the group hit in the fight's last seconds is still alive; none of the 51 pairs between half a second and three seconds apart was the same pull. Later than that, it continues a boss fight when the group has fought on its enemies since and is still hitting one of them (waiting_hits.FIGHT_ON_MS, issue #162).

### ESOLogAnalyzer._continues_last_fight

*[src/esolog_tail.py:2737](../src/esolog_tail.py#L2737)*

Whether a BEGIN_COMBAT at *timestamp_ms* carries on the fight that
just ended instead of starting one: it follows the END_COMBAT
closely and an enemy the group was hitting when the fight ended is
still alive (see COMBAT_RESUME_MS), or, however long after, the
fight had boss damage, the group has fought on since and is still
hitting one, the same record, its last hit since END_COMBAT and
within FIGHT_ON_MS (waiting_hits).

### ESOLogAnalyzer._resume_last_fight

*[src/esolog_tail.py:2768](../src/esolog_tail.py#L2768)*

Reopen the encounter END_COMBAT closed. Its damage, deaths and
players are kept, and the entry frontends already have is brought up
to date when the fight ends (see _publish_fight).

### A death just after END_COMBAT

*[src/esolog_tail.py:87](../src/esolog_tail.py#L87)*

The blow that kills the last player standing ends combat, and that player's death event is written after END_COMBAT (about 85 ms later in live logs). A player death this soon after END_COMBAT belongs to the fight that just ended.

## Fight boundaries: combat with no enemy

### ESOLogAnalyzer._note_enemy_met

*[src/esolog_tail.py:3131](../src/esolog_tail.py#L3131)*

A combat event of *result* and *hit_value*, or a cast
(fight_opener.CAST, value 0), at *timestamp_ms*, with each unit's
'current/max' health on the line: the fight it falls in met an
enemy when it passed between the group (a player, a player's pet or
companion) and an enemy (a hostile unit, never a companion or a
released pet, see CombatEncounter.group_enemy). The group's line on an enemy
counts whatever its result or value, but on a dead one only the kill
(a hit above 0, or DIED_XP); an enemy's line on the group counts as
the opener counts a monster's act (ENEMY_ACT_RESULTS): not from a
dead enemy, and not a mechanic (fight_opener.is_mechanic).

Design: Combat with no enemy in it. The game enters combat for more
than enemies: for the group's weapon enchants, area damage and heavy
attacks on a neutral unit (Vateshran Hollows' Brimstone Orbs, broken
to cross the lava, or a Tomeshell in the Infinite Archive), for the
hits of a neutral trap (the Aetherian Archive's Shock and Frost
Traps), a unit the log never added (Cradle of Shadows' Pull of
Darkness), a hazard (the Infinite Archive's Molten Destruction), the
Arcane Knot's Temporal Splinters or a dead boss's poison, or for
nothing the log shows (two half-minute spells in Sunspire with no
combat event at all). Each ends with END_COMBAT and was listed as a
fight with nothing in it. Over the 395 split logs of January to
November 2026 that hold fights (9,023 of them), 58 in 29 logs met no
enemy from 10 s before BEGIN_COMBAT (since the last fight ended, as
the opener reads it, see fight_opener) to END_COMBAT: none had a hit
on an enemy or a player's death, 13 took damage, 15 lasted under a
second. Such combat is held back at END_COMBAT and never listed,
unless a player died in it or dies just after it ends (see
LATE_DEATH_GRACE_MS): a death to a trap keeps its fight and recap.
A trial's END_TRIAL in or after one goes to the last fight listed
(_trial_won_before_held): in one Lucent Citadel run it came 9 s
after Xoryn died, in an Arcane Knot combat, and now sits on Xoryn's
fight. Replayed with this rule, that was the only change to the
entries of the fights still listed. The 10 s before the line count
because the group's first hits often land before it: a survey of
combat events found 30 fights that met an enemy only there, none
with damage of its own (the hits went to the fight before; since
issue #162 a fight counts its hits from those 10 s, see
waiting_hits). A cast counts as the opener's does: five
of the survey's empty fights stay listed for a monster's cast at a
player or a player's at a boss, acts the opener names.

## Fight boundaries: the hits before the line and the group fighting on

### src/waiting_hits.py

*[src/waiting_hits.py:1](../src/waiting_hits.py#L1)*

The group's hits between fights: waiting for the next fight's line, or the
group fighting on after the fight that ended (engine side, no Qt). Issue
#162, parts 1 and 2.

Design: The hits before the line. A fight runs from the logging player's
BEGIN_COMBAT to their END_COMBAT, and the group's first hits often land
before the line (see fight_opener). Before this rule such a hit fell on the
encounter END_COMBAT had closed and published, which nothing builds again
unless the fight carries on (the engine's COMBAT_RESUME_MS), and
BEGIN_COMBAT opened a new encounter without it: it was counted in no
fight. Two fights had them: a zone's first, which then kept the encounter
the zone change made and with it every hit from the zone's start (until
issue #282, "A zone's first fight" below), and a fight the game cut in
two, which reopens its encounter with the hits between the two lines.
Replayed through 0.38.0 and through this rule, 395 split logs (8,765
fights, January to October 2026) count such hits in 3,831 fights (43.7%),
a median 0.04% of the fight's damage (p90 1.3%): the group's dps time
grows by a median 0.5 s (p90 1.5 s) and its dps falls by a median 1.1%
(p10 9.1%, beyond 5% in 915 fights), since the time grows more than the
damage; 4,399 player rows move, a median 2.2% either way (p90 12.9%), the
logging player's in 686 fights, and 22 rows had damage only before the
line. Combat Metrics counts the logging player's direct hits before the
line too.

At the line the engine cannot know which enemies the fight will hit. It
counts every hit from the opener's moments, the last OPENER_WINDOW_MS,
unless the fight that ended had hit the same enemy (those hits are the
group fighting on, issue #162's part 2) or the enemy died or left before
the line (fight_opener.gone_before, as the opener drops it, so the line and
the figures agree). A DoT tick counts like every other damage result. The
hits keep their own times: the dps time, the damage window ("first hit 0.4
s before the pull"), boss dps, the kinds, the breakdowns, the penetration
figures' weighting and every row take them, and a player whose only damage
came before the line has a row's dps; the fight's clock (duration_s) stays
BEGIN_COMBAT to END_COMBAT. The DPS graph puts a second before the fight's
start in its second 0 (damage_stats.per_second), and its running figure
runs from the first hit, so it ends on the fight's dps. A fight that takes
hits has met an enemy, and is listed. An enemy hit only before the line is
one of the fight's: in the replay the name
shown (the most damaged enemy) changed in 37 fights, 32 of them without a
boss, a pull's bosses in 20 (3 fights gained a pull, all "Left"), the
uptime line's per-enemy items in 23, and a tank's damage-share finding on
12 rows; no fight was added, lost or published at another time. Fight by
fight, the replay took what a survey of the hits between fights predicts:
in 3,758 fights the hits on the new fight's enemies exactly, in 83 those
and the hits on enemies of neither fight still alive at the line, and in
13 the hits on a new pack after a combat that met no enemy, which the
survey did not follow; the other 12 are blips and the fights after them
(80.6 M in all, 0.06% of the damage).

Blips. A fight shorter than the engine's BLIP_MS (1 s) from BEGIN_COMBAT
to END_COMBAT is a blip: the game puts the logging player in combat for
some milliseconds, often as a boss appears (Volenfell's Guardian, four
times in four seconds; Halls of Fabrication's Committee), and the fight is
listed when it met an enemy. A blip takes none of the hits from before its
line. They wait for the next line, where only its last OPENER_WINDOW_MS
count, and the ended fight is still the last one that took hits, whose
enemies they leave out: a blip's own few hits are no reason to leave one
out. Of 48 blips in the 29 logs with one listed, 19 had hits of their own,
on some of the next fight's enemies in 5 and of the fight before's in 4,
never on the fight before's alone. Taking the hits, 30 of the 46 listed
blips had damage they did not deal, 17 a boss's, 18 read as a pull of a
boss the group left ("Left"), and the fight after a blip lost its first
hits; now none does, the 18 blips with damage of their own keeping it.
The next line takes back little of their 3.0 M: most of it came more than
10 s before the next fight (a Dreadsail Keelcutter's 649 k, 28 s before),
and counts in no fight, as before.

A combat with no enemy in it (held back, the engine's _note_enemy_met) is
no fight either: it takes no hits and leaves the waiting ones as they
are, the last listed fight still the ended one, so the group finishing
that fight's enemies after a broken Brimstone Orb is not the next fight's
opening. Should it be listed after all, it settles then, as any fight.
In the replay no such hit came up: the 13 fights that open after a combat
with no enemy took hits on new enemies only (in Sanity's Edge the next
pack's Wamasus, units 602 to 626, where the fight before had fought unit
333).

A zone's first fight (issues #282, #281). A zone change makes an
encounter, which counts what comes from then on, and until this rule the
zone's first BEGIN_COMBAT kept it: that fight read every heal, overheal,
absorb, hit taken, hit dealt, taunt and proc since the zone began over its
own length, a group buffing up and topping itself up at full health on the
way to the pull, and a player back on a new unit id before the line left
their figures under the old one, in the group's totals and on no row. Now
that line opens a new encounter like any other. Until it the zone's
encounter credits the group's hits as they come and a copy waits here, and
the line takes the copies of its last OPENER_WINDOW_MS by the rules above.
The heals, absorbs, hits on players, taunts and procs before a line are no
fight's, as they never were before a later fight's (whether a fight should
take more than the group's hits from those moments is issue #285). Three
things the zone's encounter saw are no tally and go with the new one,
there being no fight ended to carry them: the time dead (a player who fell
before the pull is dead from its start), the bosses' health (one the group
killed in the moments before the line is a kill, and a pull starts at the
health the zone first showed), and the players' pools, which that line
does not reset, since a role is read from them and a short first fight may
show a player on no cast (a later line starts them anew, and a fight with
no cast then has the last fight's, pools.py, issue #287).
Two more things are asked of the time before that line. A taunt there is
on no fight's row, and still marks its player a taunter for the session as
it lands, as when that fight was built from the zone's encounter, so the
rules that ask whether a tank ever taunts lose nothing; a taunt before a
later fight's line marks no one, as before (#285). And the group's last
meeting with an enemy is remembered up to the line, as between two fights:
the zone's encounter kept only its first, so a combat an enemy opened on
the group, with nothing between them in it, went unlisted when the group
had met any enemy earlier in the zone (older than this rule; neither
changes an entry in the replay below). A zone's first combat of under a
second is a blip like any other and takes none of the hits before its
line; the replay has 2, neither with a boss. A combat with no BEGIN_COMBAT
line (a session that opens mid-fight) is still listed from the zone's
encounter at its END_COMBAT, with all it counted, and the copies go
(counted); two lines with no END_COMBAT between keep the encounter in
hand.

Replayed through 0.47.1 and through this rule (401 split logs, 9,348
fights): the same fights at the same times and lengths, and neither of
those last two cases comes up. 463 lines found the zone's encounter in
hand, for 459 listed fights, a median 134 s after the zone's first combat
line (p90 1,299 s). It held something in 412 of them, and what it held is
what each fight's encounter lost, to the unit, in all 459: 7.1 M of
healing, 439.7 M of overheal, 114 k absorbed, 913 k of damage taken and 98
taunts. On the rows of the 401 entries that changed, healing received
falls by 4.3% and overheal by 22.8% (0.2% and 1.1% of all fights'); the
share of a zone's first fight's healing and overheal that came before its
line was a median 21.6% (p90 68.9%), over a tenth in 294 and over half in
111. Of the 6.3 M of damage dealt before those lines the fights still take
5.6 M (87.8%, 1,315 hits in 255 fights): a fight's damage moved in 4, by
815 k in all, its dps in 4 and its dps time in 3. No pull's verdict moved.
One role did, a healer by the healing before the line who is a damage
dealer in the zone's 12 later fights. The rest follows from the rule. In
115 fights only the kinds of damage moved, a cast that strikes on both
sides of the line being area on both; the name shown moved in 8, two
enemies tied for the most damage and the order of the hits deciding; a
taunt before the line left the row in 89 fights and its mark on the bar in
8; and the rules on a meal moved on 17 rows, a meal that ran out before
the fight no longer "ran out" in it (15, 7 of them "no food" now) and one
eaten before the line no longer hiding that it ran out (2). 16 later
fights changed: 5 by the kinds of an ability whose session reading such a
cast changed, and the 11 later fights of one Halls of Fabrication run,
where a set's only proc came before the first pull and the rule on a set
that never fires now says so. The 7 lines of #281 (22 players back on a
new unit id with figures under the old one) had the Healing tab's group
figure above the sum of its sources, 121,476 against 111,914 in a Sanity's
Edge fight: both read 110,858 now.

The group fighting on (part 2). END_COMBAT is the logging player's line as
well: when they die, or step out of combat while the rest of the group
fights on, the group's hits after it went on the closed encounter, which
nothing built again, and counted in no fight. In the survey's 395 split
logs, 235 fights had such hits on their own enemies before the next line,
119.5 M of damage: a fifth or more of the fight's in 25, and in a Hel Ra
Citadel boss fight 16.4 M of its 48.2 M, the group fighting on for 64.7 s
and three of them dying as they did. From a listed fight's END_COMBAT (a
blip settles nothing, so none of its), a hit of the group's on an enemy
record the fight hit is the group fighting on while it comes within
FIGHT_ON_MS of END_COMBAT or of the last such hit: the fight's encounter
counts it as a hit in it, at its own time, DoT ticks too. The 3 s are the
survey's knee: a pause between two such hits was under 0.7 s in 99% of
them, and 3 s takes 99.4% of their damage where 15 s would add 0.3%.

Once the group has stopped, at the first log line past the wait (read at
the line's own time, which the parser does not give every event), at the
next fight's line, at a zone change or a new session, or at the log's end
(ESOLogAnalyzer.finish, which a replay calls), the fight is built again,
and the entry frontends hold takes what those hits decide
(take_damage_figures): the dps and its time, the graph's series, each
row's damage figures and the rows' order, the name shown (its most
damaged enemy), the penetration figures and the pull, read again against
the pull before it and with the boss as the group left it. The rest stays
as END_COMBAT left it, though the encounter has gone on gathering: the
deaths after LATE_DEATH_GRACE_MS, healing, damage taken, a player who came
after, the build findings (a tank's share of the damage among them) and
the group's (group_issues), the recaps, and the fight's time, which is the log's (the maintainer's
decision 6). That build has no side effect (the builder's *again*): a
tracker pruned then would forget the casts under way, and in a replay the
next fight counted a cast written over its line twice, in 12 rows.

Replayed through 0.39.0 and through this rule (411 split logs, 9,309
fights), 186 fights take hits fought on without being carried on: 80.6 M,
a median 0.81% of the fight's damage (p90 13.0%, over a fifth in 18).
Their group dps moves a median +0.12%, lower in 61 and higher in 124,
since a long mop-up after a kill lowers it: in a Hel Ra Citadel Yokeda
Rok'dun kill the group fought the adds on for 104 s after the 118 s fight,
and its dps reads 321k, not 500k, the boss dps unchanged, since it divides
by the hits on the bosses. No pull's verdict changes in them, and nothing
but the damage figures moves.

A boss fight carried on (decision 5's b). Combat beginning again later
than COMBAT_RESUME_MS after END_COMBAT carries the fight on, however long
after, when the fight had boss damage, the group has fought on since
without a pause of FIGHT_ON_MS, and an enemy it was hitting as the fight
ended (the engine's _engaged_at_end, the same record, alive) took one of
its hits since END_COMBAT within FIGHT_ON_MS of the line: one fight from
its first line to its last, the deaths, healing and other hits between
the lines its own, as a fight the game cut in two. Without the boss rule
the replay carried 51 fights on, trash among them: in four Hel Ra Citadel
runs the gargoyles the group was still finishing headed the Yokeda kill
(a 107 s kill read as a 205 s fight), and the maintainer chose boss pulls
only (2026-11-11). With it, 39 fights are 15 boss pulls again, 8 of them
Lord Falgravn's in Kyne's Aegis, which the logging player's deaths had cut
into as many as six parts (Lieutenant Njordal, added friendly, fights on
its floors), the others the Yokeda twins, Ansuul, Z'Maja and an overland
Dread Harvester; their pulls, Left or Lost sight on each cut part, now
read 10 kills and 5 wipes.

Where the hits wait: here, one ledger for the analyzer (WaitingHits), told
of each fight boundary as the opener's memory is. After a listed fight's
END_COMBAT a hit that is not the group fighting on waits here alone, never
on the closed encounter, whose entry is built again with the hits fought
on: read as that encounter would have credited it (CombatEncounter.
read_hit, the kinds once): the engine's record of its enemy, so a unit id
handed out again is not the ended fight's enemy; whose it is
(CombatEncounter.hitter_of), so a player back on a new unit id, re-keyed
at the line, keeps their hits and a pet removed before the line (a
Blastbones blows up and goes) is its owner's; and its kinds. Whose it is
is kept as the records, the player's and a companion's, and not as their
keys: a companion's row key holds its owner's id, which that line changes,
and a hit kept under the old key was in the group's total and on no row
(issue #213: one hit of 798 in 401 split logs). The ledger
keeps the last 10 s of them, and every one since END_COMBAT while the
group may still fight on: a fight carried on takes those back
(carried_on) and counts them by the same code as any hit, its earlier
copies (a blip's) waiting on. The line takes the copies, the hitters
still on the new fight's list, and puts their casts back in the kinds
index it has just emptied, so a cast that strikes another unit after the
line is area on both sides (in the part 1 replay 1.0 M of 75 G moved from
single to area, in 59 fights, and 7.9 M of area damage was read by its
cast rather than by the ability's session). END_COMBAT counts them by the
same code as any hit, before the entry is built, once the fight's length
shows it is no blip: nothing reads a fight's damage before then. Then the
waiting starts again, the ended fight's enemies are the records it hit,
and the group may fight on them. A combat held for want of an enemy has
no entry: its encounter takes each hit as it comes and a copy waits, and
listed late it drops the copies since its END_COMBAT, its entry having
them.

## The fight's opener

### src/fight_opener.py

*[src/fight_opener.py:1](../src/fight_opener.py#L1)*

Who opened the fight, and with what (engine side, no Qt). Issue #159.

Design: the fight's opener is the first hit or taunt by a player, a
player's pet or a companion on a hostile enemy, named by the ability or
effect that damaged or taunted. Until 0.29 the fight pane put a `*` after
the player who dealt the fight's first damage after BEGIN_COMBAT. A survey
of 393 split logs (8,816 fights, January to October 2026) showed why that
mark was often wrong, and what a line could say instead.

BEGIN_COMBAT is the logging player's line, not the group's. The game writes
it when the logging player's client enters combat, and a group member's hit
usually lands a moment earlier: a player hit or taunt came before the line
in 4,243 fights (48.1%), a median 14 ms early, and the opener itself landed
before the line in 4,080 of 7,204 player-first fights. Such a hit fell on
the previous, finalized encounter, and the new one never saw it except in a
zone's first fight, so the star marked someone other than the opener in
1,385 of 7,176 player-first fights (19.3%; 32.6% in trials). The recorder
therefore reads a bounded memory of the moments before the line: the
settled acts of the last OPENER_WINDOW_MS (10 s) after the previous
END_COMBAT, ZONE_CHANGED or BEGIN_LOG. The fight's clock does not move: the
fight time stays BEGIN_COMBAT to END_COMBAT. Since issue #162 the figures
read the same moments: the group's hits in them count in the fight at their
own times, unless the fight before had hit the same enemy, or the enemy
died or left before the line (waiting_hits).

A millisecond is judged whole. Acts are buffered until the log moves past
their millisecond, since fan-out casts, shield-absorb pairs and taunt ties
need all of it; within it, line order decides. BEGIN_COMBAT adopts the
pending millisecond (1,294 openers sit in the line's own millisecond,
written before it), and END_COMBAT settles it into the fight before the
fight is built.

A quarter of openers taunt (1,822 of 7,204; 43.3% in trials). The game
writes a TAUNTED that shares its cast id with the taunting skill's cast and
hits; it can trail the hit by a millisecond (173 of 5,382 hit openers had
the same player's TAUNTED 1 to 5 ms later). So the opener is a taunt when
the same unit's TAUNTED lands in its millisecond, or carries its cast id
within TAUNT_TIE_MS; a TAUNTED before any counted hit opens by itself, and
another player's never counts.

Naming. A hit is named by its own ability. The pressed skill comes from the
cast's BEGIN_CAST, kept by cast id, and is added only when its name
differs: compared by id, 2,695 of 7,122 opening hits would print "Razor
Caltrops, from Razor Caltrops" (a DoT tick carries another id than its cast
under the same name), while 189 are real renames ("Concussion, from
Elemental Susceptibility"). A DAMAGE_SHIELDED line names the absorbing
shield, not the attack; the attack is the line after it with the same cast
id, source, target and millisecond, carrying the rest of the damage or 0.
An absorb is named by that partner, else by its cast's BEGIN_CAST, never by
the shield. A hit counts only above 0, as in the dps rules.

A monster acted first in 1,545 fights (17.5%, a lower bound). The log has
no threat or aggro line, and the addon API has none either, so a fight
started by walking into a monster's range cannot be told from a ranged mob
opening on sight. What the log does show is that a monster acted before
anyone hit or taunted, and whom it went for: a hostile's BEGIN_CAST names
its target, and so does its COMBAT_EVENT. The line says exactly that and
never "pulled". The monster's act is kept only when the opener comes
OPENER_MONSTER_MARGIN_MS (100 ms) or more later: inside it sit same-moment
races and Tideborn Taleria's Slaughterfish pulls (186 fights). When a
player had already begun a cast at a living enemy before the monster acted
(507 fights by a recount over the logs, 191 of them only before the line),
"first" would be false, so the line names the cast instead.

Noise is never the monster's opening. A naive rule would be wrong in 1,009
fights (11.4%): a dead monster's lingering area or DoT still "hits" players
after its DIED_XP (its health on the line is 0, 859 fights first); a hazard
is a unit named as its ability (Scorching Barrier, 119); a scripted cast
reaches three or more players in one millisecond (Nahviintaas' Look At, 23);
a DOT_TICK is an effect applied earlier (8). A few scripted mechanics pass
every filter and are listed by monster id (the Arcane Knot of Lucent
Citadel, whose Temporal Splinters opened 40 fights while the first player
hit came a median 13 s later; the second Tideborn Taleria unit that throws
the Slaughterfish Attack) or by ability id (Look At, Music Musicer). A unit
that ever had a player owner is not a monster: a released pet turns
HOSTILE with owner 0.

The memory's edge. A candidate whose enemy died or left before the line is
dropped (a hit's or cast's target, a monster act's source): it belonged to
the last pack, and the fight's figures leave its hits out too. An opener
within EDGE_AFTER_START_MS of the line that started the memory, or in the
window's oldest second, may not be the first act at all, so the line drops
"first" and the time there: "@tank was already fighting Yokeda Kai
(Goading Throw) when the fight began".

Times. The line's first act gets ", 2.0 s into the fight" or ", 4.4 s
before the fight's start" only from TIME_SHOWN_MS away from the line, so a
median lead of 14 ms reads as no time at all and nothing prints "1.0 s";
an arena's first seconds are its spawn, so an arena line never says "into
the fight". A monster-first opening's player line gets ", 5.8 s later".

## Starting mid-session

### LogFileMonitor._load_latest_session

*[src/esolog_tail.py:7700](../src/esolog_tail.py#L7700)*

Replay the log's most recent session up to the attach point.

Gives a mid-session attach the same state as having run since the
session began: full roster, this session's fights in history, and
the session's split file (created only if absent). Best-effort:
failures leave plain tailing.

Every session is replayed whole, however large. Until issue #107 one
over 768 MB got only the roster-only preamble sweep, which is not
enough: who owns which companion and pet is learned from the rest
of the session, and fights rebuilt that way differed in every one
of 18 measured on a Dreadsail Reef split. The sweep is left for a
session whose BEGIN_LOG is beyond the 2 GB lookback, and for a
replay that fails.

## Log freshness

### src/log_freshness.py

*[src/log_freshness.py:1](../src/log_freshness.py#L1)*

Log freshness derivation: when was the newest entry written to an encounter log?

Every ESO encounter log line starts with a relative millisecond offset from the
session's BEGIN_LOG event, and each BEGIN_LOG carries a Unix epoch (ms):

```
    5,BEGIN_LOG,1755729685851,15,"NA Megaserver","en","eso.live.11.1"
    43016,COMBAT_EVENT,DAMAGE,...
```

latest entry time = most recent BEGIN_LOG epoch + last line's relative offset.

Derivation is exact when a BEGIN_LOG is reachable, and falls back to the file's
mtime (marked "approximate") otherwise. Logs can reach tens of GB, so the
backward BEGIN_LOG search is capped rather than unbounded.

### src/gui/log_state.py

*[src/gui/log_state.py:1](../src/gui/log_state.py#L1)*

Whether the game is writing its log, in words (issue #635).

A raid lead whose encounter logging is off loses the evening: no fights, no
split log, nothing to upload. The game's last line says it, END_LOG, and up
to 0.87.0 the window did not pass it on: the status bar stayed green for two
minutes and then gave an age to judge, and the page before the first fight
said it was monitoring the log.

After an END_LOG the game writes nothing until the next BEGIN_LOG, so while
END_LOG is the log's newest line, logging is off: switched off, or the game
closed or is between two sessions. That is certain, and said as a fact.

It is said once the END_LOG is OFF_SECONDS old. In the maintainer's raw logs
(335 sessions, September 2025 to December 2026) every session ended in an
END_LOG, and of the 229 that another followed in the same file, 4 were
followed within 4 seconds, the next after 14, and half after more than 19
minutes. So 10 seconds keeps the bar still through a quick off and on, and
what it says of a longer pause is true: a player at the character list is
not logging. Whether an addon turns logging off and on at a loading screen is
not known: these logs show none that took longer than those 4.

The other way round nothing is certain: a game that crashed wrote no
END_LOG, and a player who stands about with logging on leaves the log as
still as one that is off. In 245 of those sessions a log fell silent for
more than 5 minutes 7 times and for 15.1 at the longest. So after
QUIET_SECONDS, twice that, a log that just stopped is told as what is seen,
"Nothing new for 34m", and the page before the first fight asks whether
logging is on. It does not say to type /encounterlog there without a word
of warning: the same command turns logging off when it is on.

The bar and the page before the first fight are all that say it. An addon
that logs only chosen content (Easy Stalking) turns logging off many times
an evening, on purpose, and a strip or a notification would then have to be
closed each time.

## Roles

### infer_player_role

*[src/esolog_tail.py:457](../src/esolog_tail.py#L457)*

Infer player role (T/H/D) from resources, weapon and healing heuristics.

The largest pool decides. Stamina is a damage dealer. A player whose
largest pool is magicka is a healer when they have a restoration staff
equipped, or when they healed other players for more than the damage
they dealt (which still finds a healer whose staff the bundled list
does not know yet). Health is a tank when the build shows something of
a tank's (*tank_sign*, below). With all three pools within a tenth of
the largest, or none read, the slotted skills decide.

Design (issue #315, decided by the maintainer on 2026-12-06): health as
the largest pool does not make a tank; a tank's tools do. The app read
a tank from the health pool alone, and asked "Is this a tank?" of the
rows that had none of the tools (build_issues, issue #295). The issue
blamed the reading: a pool is the highest value a player's casts carry
in the fight, so one short rise in max health would decide the role,
and the usual reading should be taken in its place. Measured over the
423 split logs of 12 January to 6 December 2026, that is not the cause:

- Read from each pool's median reading, 222 of the 61,630 player-fights
  with a reading leave the tank role and 269 enter it (from the value
  each pool held for the longest time, 243 and 270). Health was the
  largest pool at every cast of the fight in 12,681 of the 13,329 rows
  that read as a tank, and for under a quarter of the fight in 99. The
  stamina necromancer the issue names stays a tank in all 8 fights.
- What lifts a damage dealer's health over their stamina is up for the
  whole fight. Between two casts of a player at most 3 s apart, max
  health fell by 1.5% or more 36,381 times; Minor Toughness, a tenth
  more max health from a group member, was lost in 6,770 and 7,023 of
  those spans (its two ids, 88490 and 88509) and health fell with it in
  98% and 91%, while it was refreshed 1.3 million times. The other
  effects that move it are few and small (a scribed banner +1,374,
  Leashing Soul +1,462, the Necromancer mastery Nothing Wasted +670,
  Prismatic Resonance: Red +5,039), and 22% of the falls came with no
  effect lost at all. So there is no reading without the rise to fall
  back on, as there is for the two ultimates (pools.py), and no list
  of effects to leave out.
- The tools separate the two groups. Of 13,096 player-fights with
  health the largest pool (a fight two splits hold counted once),
  10,779 had a taunt logged this session, a taunt or pull on a bar, or
  a shield or ice staff (9,909 all three), and their health led the
  next pool by a median 1.91 times. The 2,317 with none led by a median
  1.10: 1,904 without a restoration staff dealt a median 1.20 of an
  equal share of the group's damage with stamina next and 0.88 with
  magicka next, their slotted skills a damage dealer's in 1,862; the
  413 with a staff dealt a median 0.24 or less however they are split,
  their skills a healer's in 302.
- No size of lead does the same: 210 of the rows with a tool led by
  under 1.10 (174 of them holding a shield or ice staff and dealing a
  median 0.18, tanks), and 200 of the rows with none led by 1.5 or
  more, damage dealers and healers whose three pools are all small.

The rule, for health the largest pool (*tank_sign* is
build_issues.tank_sign's reading of the build):

1. A tool (TANK_TOOLS): a tank.
2. A build that cannot say there is none (None, and every caller that
   passes no sign): a tank, as before. That is no gear or no bars in
   the log, or a main-hand weapon the bundled table does not know.
   Armor of unknown weight is not such a gate, and is not counted
   heavy (build_issues.tank_sign has the gates and the measure).
3. Otherwise a restoration staff: a healer, whichever of magicka and
   stamina is the larger (the 83 rows with stamina the larger had a
   healer's skills in 55 and dealt a median 0.24 and 0.01 of a share).
   More healing than damage is no sign without the staff here: the 4
   such rows had dealt nothing.
4. Otherwise five or more heavy pieces (TANK_ARMOR): a tank. The
   maintainer's second decision, so that the two findings on such a
   player stay as they were: "Tank with no taunt or pull" with a small
   share of the damage (128 rows) and "Is this a tank?" with a larger
   one. The staff comes first: a healer in heavy armor was asked the
   question and told they were more likely a healer (104 rows).
5. Otherwise a damage dealer.

The role is one field, so every reader of it follows: the rows and
their order, and the rules that ask for a role. Replayed against the
main branch (618d364) over the same logs, 9,753 fights and 63,066 rows
with the 230 fights two splits hold counted once: 2,189 rows differ, in
their role and findings and nothing else, and no fight differs outside
its rows. 1,583 tank rows became a damage dealer and 413 a healer
(13,257 tank rows to 11,261, 257 players of a log); "Is this a tank?"
went from 2,165 rows to 178, whose text now names the armor. Of the
new damage dealers, 165 gained "No Minor Slayer" and 108 a finding for
two to four heavy pieces, which the tank role had kept from them. 15
tanks' "No tank applied Major Breach" names the changed role of the
player who did apply it. "Tank with no taunt or pull" kept its 272.

Left as they are: the pools a row shows (health is still its largest,
in bold); the role from the slotted skills when the pools are level or
unread (177 tank rows, all of unread pools, 176 with a tool); and a
player with no taunt on a bar and no tank's weapon who taunts all the
same, through a set's proc say: a tank from that fight to the end of
the session (37 rows), as the findings already took them.

Under Oakensoul Ring, which forbids swapping weapons, the skills and
weapons that make a tank or a healer are those of the bar in use (issue
#584; build_issues, "Under Oakensoul Ring, only the bar in use", has how
it is found): the tools, the staff and the slotted skills. What is on no
bar counts as before: a taunt logged this session, heavy armor, more
healing than damage. Over the 444 split logs of 12 January to 22
December 2026, with 278 wearers (counted once a log) in 4,472 fights, 7
players in 71 fights had read as a tank by an ice staff (53) or a pull
(18) on the other bar and 3 in 20 fights as a healer by a restoration
staff there; all read as a damage dealer now, and no other role changes.
The slotted skills decide 47 of the fights, all a damage dealer's on
either reading.

Args:
    player: PlayerInfo with max_health, max_magicka, max_stamina
    player_damage: Total damage dealt by this player
    player_healing: Total healing done to OTHER players
    skill_line_role: Role from ability-based inference (fallback)
    restoration_staff: Whether a restoration staff is on either bar, or
        under Oakensoul Ring on the one in use
    tank_sign: What the build shows of a tank (build_issues.tank_sign)

Returns:
    'T' for tank, 'H' for healer, 'D' for DPS

### tank_sign

*[src/build_issues.py:1236](../src/build_issues.py#L1236)*

What a build shows of a tank, for the role (esolog_tail.
infer_player_role, issue #315): TANK_TOOLS when the player has something
that holds a boss, which is a taunt of theirs logged this session
(*taunted*), a taunt or pull on a bar, a shield or an ice staff;
TANK_ARMOR when all it shows is TANK_HEAVY_PIECES heavy pieces or more;
NO_TANK_SIGN when it shows neither.

None when the log does not hold enough of the build to say there is no
sign: no gear (the empty-gear trap of issue #49, where no shield would
be read from nothing), no bars (a member the game was not holding, a
character whose build is not in the log yet), or a main-hand weapon the
bundled table does not know, which could be an ice staff. A tool that
is there counts whatever else is missing, so the three gates are asked
only once no tool was found. They are the gates of the question whether
a player is a tank (structural_findings), which is put to the builds
this reads as TANK_ARMOR.

The armor has no such gate: a piece whose weight the bundled table does
not know is not counted heavy, and does not make the build one that
cannot say. The review of pull request #318 asked for the gate (None
where the unknown pieces could bring the heavy ones to
TANK_HEAVY_PIECES), and it was built and replayed over the 423 split
logs of 12 January to 6 December 2026. The table lacked an armor piece
in 58 of 72,659 PLAYER_INFO lines, two item ids on three players of two
logs: the Soul-Shriven Shirt and Sandals, the clothes a new character
starts in. In 24 lines the piece could have been the fifth: one player
in four heavy pieces and the sandals, whom the gate made a tank again
in all 23 fights of the log and asked "Is this a tank?", as before
issue #315. Sandals are not heavy, so the gate's one catch was wrong,
and without it that player reads as a damage dealer in four heavy
pieces. The odds point the same way for a set newer than the table: of
the 2,317 player-fights with health the largest pool and no tool,
1,906 had under five heavy pieces. What is given up is a tank in five
heavy pieces of such a set with none of the tools, who reads as a
damage dealer until the table knows the set. The weapon's gate stays:
an ice staff is a tool by itself, and no line in the logs held a main
hand the table lacks.

Under Oakensoul Ring the skills and weapons are those of the bar in use
(*oakensoul_bar*, as in structural_findings; issue #584), the unknown
weapon's gate too. The gates of no gear and no bars are asked of the
whole build, since they ask whether the log holds it: an empty bar in
use beside a filled one is a bar without a tool. So is one the game
wrote as the werewolf bar, as it is without the ring; whether such a
build should be one that cannot say is issue #324.

### src/pools.py

*[src/pools.py:1](../src/pools.py#L1)*

A player's pools without the ultimates that swell them, and in a fight whose
casts show none (engine side, no Qt).

Design: a player's max health, magicka and stamina are the highest values
their own BEGIN_CAST lines carry in the fight, and the role is read from the
largest (``esolog_tail.infer_player_role``): health a tank, at the time of
this note on the pool alone and since issue #315 only with a tank's tool or
armor in the build, so the roles and questions counted below are of the
rule as it was. The pools a row shows are still read this way. Two ultimates
turn the caster into something else for about twenty seconds and raise the
pools while they last. Bone Goliath (Necromancer) adds 30,000 max health by
its tooltip, and Blood Scion (Vampire) 10,000 to each of the three. One cast
made in the form was the fight's highest reading, so a necromancer damage
dealer who used their ultimate read as a tank, and was asked "Is this a
tank?" (``build_issues``, rule tank-in-doubt).

What the logs show (422 split logs of January to December 2026; 24 hold a
cast made in one of the forms, by 86 players-in-a-combat):

- By every cast of the fight, health was the largest pool of 82 of the 86.
  By the casts made outside the form it was the largest of 19: the tanks,
  with 44,000 to 49,000 health outside the form, and a few whose health is
  narrowly over their stamina. The other 63 are led by stamina (60) or
  magicka (3).
- The form is a set of effects on the caster, gained and faded together
  (``GOLIATH_EFFECTS``, ``SCION_EFFECTS``). Each skill's own id is one of
  them, for the whole 22.0 s of a Goliath and 20.1 s of a Scion; a Goliath
  has a 1.2 s "Bone Goliath Transform" beside it and one or two more that
  begin when that ends. Blood Scion itself and Perfect Scion were on no
  player in these logs; their skill ids are listed by the rule the other
  five follow.
- The rise is not the tooltip's. A Goliath's health read 27,000 to 47,500
  over the same player's readings outside it (median 39,600; 37,800, which
  is 30,000 x 1.26, for several tanks), magicka and stamina unmoved. A
  Swarming Scion's three pools read about 10,500 to 13,000 higher each.
  The tooltip's figure is scaled by the player's own percentage bonuses,
  which no line gives.
- The effects bracket the rise. The skill's own id is gained 0 to 1.3 s
  before the first line that shows the higher health, and the last of the
  effects fades at or before the first line that shows it gone. Of 2,799
  casts made within 3 s of one of these effect lines, none carried the
  higher health while no effect was up. The last FADED line itself still
  carries it, in 111 of the 115 form ends a cast follows; the nearest such
  cast is 17 ms on and carries the player's own. No cast shares a last
  FADED's millisecond in the logs.

The rules:

1. A reading on a cast made while one of the effects is up on the caster is
   left out (``in_form``): the pools are the highest values of the other
   casts. A real tank's health still leads, since theirs leads without the
   form too. The millisecond of an effect's FADED is in the form, since
   that line's own state is.
2. A fight with no reading takes the pools of the player's last fight in
   the zone that read any (``settle``), the casts made since it ended
   included, whether they cast nothing (issue #287, below) or cast only in
   the form, which no row of the 422 logs did.
   With no such fight there are no pools: the role then comes from the
   slotted abilities, and nobody is asked whether they are a tank.

Taking the tooltip's figure off the readings made in the form was the other
way to settle rule 2, and the logs are against it: less 30,000 (and 10,000
a pool for a Scion), the readings in the form name the same largest pool as
the readings outside it in 32 of the 86, against 23 for the readings as
they are.

Replayed over the 422 logs against the code before (9,730 fights, 64,254
rows), 73 rows differ, in 69 fights of 23 logs, and nothing else does. Each
is a row of a player who cast in a form in that log, and only its pools,
role and findings differ. 56 rows read as a tank are damage dealers again,
and 54 of them are no longer asked whether they are a tank. (230 of the
fights are in two splits, none of them one of the 69; with those counted
once, 2,217 rows were asked and 2,163 are.) 15 keep the role: 6 tanks, who
show their own health (44,924 where 82,724 stood), and 9 whose health is
narrowly their largest pool without the form too. 2 rows under a Swarming
Scion were damage dealers before and after. A Goliath's row shows 24,000
to 47,500 less health (median 40,200), a Scion's about 10,000 less in each
pool. The 86 players-in-a-combat make 73 rows: the app joins the combats of
a fight the game cut in two (8 fewer), three players of an overland zone
have no row in any fight (4), and one tank's row is missing for another
reason (issue #279).

A fight with no cast (issue #287). A tank who blocks through a short pull
casts nothing the log writes. Until rule 2 covered them, such a row had no
pools, and its role came from the slotted abilities. Measured over 436 split
logs of January to December 2026 (9,972 fights and 64,554 players' rows,
with the 230 fights two splits hold counted once):

- 1,984 rows had no pools. 352 are of players who had left, and have no
  row since issue #430 (below). The other 1,632, in fights of a median 10 s,
  are of players who were there. Against the role the player has in the
  zone's fights that do show their pools, 195 of these read another: 157
  were a tank's, 134 of those read as a damage dealer's.
- With the last fight's pools 1,434 of the 1,632 have some, and nothing but
  those rows and what is read from them differs. 171 roles change, 162 of
  them to the player's usual one. 33 rows lose a heavy armor finding and 10
  a Minor Slayer one; 23 tanks are told they have no taunt or pull slotted,
  most of them as in their other fights, and 7 that no tank applied Major
  Breach, which none did. One fight gains the group finding on three tanks,
  rightly: the group had the same three in every other fight of the log.
- Of the 9 that change to another role than the usual, 4 are a healer read
  as a damage dealer: magicka leads, no restoration staff is known, and
  there is no healing in the fight to tell them by. Asking the slotted
  abilities there would put those right and 9 damage dealers wrong.
- A change of build between two fights shows when the player next casts.
  3 rows, of two players, stood on the pools of another build, and the
  slotted abilities had 2 of them right. They are no rule for the others:
  14 rows have six or more skills on the bars that the fight their pools
  come from did not have, and 12 of those read the player's usual role.
- The casts between the two fights count with the last fight's, the higher
  reading of each pool. Of 50,906 times a player cast between two fights
  that both read pools, that named the later fight's largest pool 50,260
  times, the last fight alone 50,193 and the casts since alone 50,153; those
  lack the buffs of a fight. Where the largest pool changed, and was no
  narrow one before or after (66 times), the casts since were right 34 times
  and the two together 30.

A player who has left. The log can be late to say so, and until it does the
player is on the roster with nothing done: 352 of the 64,554 rows. They have
no row since issue #430 (presence.py, "A member the log has not let go of"),
so every row can take its last fight's pools. Giving them theirs while they
were still listed was tried first. In one Dreadsail Reef log a tank left and
another took their place, and 37 fights said "Three tanks in the group"
where two were tanking. One who leaves by a UNIT_REMOVED, misses a fight and
comes back starts with none: their record went with them. No row of the logs
is of such a player.

The fight's other lines were the other source: the state on a hit or an
effect has the same pools. 1,263 of the 1,632 rows have such a line, and
where a player has both a cast and such a line, the largest pool is the same
one in 9,249 rows of 9,264. Alone it reaches fewer rows than the last fight
does (1,263 against 1,430 by the same count) and fewer of the 195 roles (158
against 164); both together would reach 1,566 and 183. It is not read: every
state of every player would have to be looked at, on nearly every line of a
fight, for 19 roles in 10,000 fights.

A form is taken to have ended ``FORM_CAP_MS`` after the last line of its
effect, whether it faded or not, and at once when the log's clock runs
backwards (a new BEGIN_LOG). Every one of the 384 times a player gained one
of these effects in the logs has its FADED, the longest 30.0 s after. The
cap is for the member the game lets go of in the middle of a fight, whose
effects it does not always write the end of (issue #279): without it
everything they cast afterwards in the zone would be left out.

Not covered: a form already up when the log begins. The game writes no
GAINED for it, so the casts made under it are read as any other. Seen once,
a FADED 9 s into a log from a player who had cast nothing. Nor anything
else that raises a pool for a while (Aggressive Horn, werewolf form, a set
or a synergy): these two ultimates are the ones that turned damage dealers
into tanks.

## Class skill lines and subclassing

### src/eso_sets.py

*[src/eso_sets.py:1](../src/eso_sets.py#L1)*

Which class skill lines a player has (subclassing).

Design: since Update 46 a character can swap any of its three class skill
lines for another class's, so the class id in UNIT_ADDED no longer says
what a build is. Two things in the log do.

The passives. The first list on a player's PLAYER_INFO line is their
long-term effects, and among the mundus boon, food and set auras it carries
every class-line passive the character has learned, by ability id. A
character with Assassination, Herald of the Tome and Animal Companions
lists Hemorrhage, Executioner, Splintered Secrets, Advanced Species and so
on. Each passive belongs to one line, so the lines are read off the ids
with no guessing: skill_lines_of looks each id up in
data/skills/class_passives.json (UESP's player skill table cut down to the
203 class passives by scripts/generate_class_passives.py, masteries
included) and names a line for every passive found. The lookup is by id,
never by name or icon: the group's Combustion resource return, the Reusable
Parts ally effect and the Resolute Defense proc share a passive's name and
land in the same list, and a passive's icon does not tell it from an active
(Blessing at the Peak uses an ability_* icon). Both rank ids of a passive
are in the table; a character lists the rank they have.

The slotted abilities, as a filler. ESOSubclassAnalyzer matches the names
of the bar abilities (ABILITY_INFO) against SKILL_LINE_ABILITIES, every
class line's ultimate, actives and morphs as the game names them, exactly
(never by substring: "Carve" is Two Handed, not Fatecarver; "Swarming
Scion" is Vampire, not a Warden Swarm), and the lines with the most matches
win. It cannot see a line the player slotted nothing from, which is routine
for healers, tanks and Arcanist DPS, and the passives can miss a line whose
passives a mid-level character has not learned yet. So skill_lines_of takes
the passives' lines first and fills up to three from the slotted guess.
In 73 split logs of September and October 2026 (7,019 distinct builds) the
passives named exactly three lines for 98.5% of builds and never
contradicted the slotted guess, which had missed one or more lines in 56%
of them; 489 builds borrowed a line, and for 133 of those the lines shown
change, 18 of them borrowed purely for the passives (nothing slotted). A
character has at most three lines, since subclassing swaps lines and never
adds a fourth; a fourth line of passives, seen three times in the survey,
loses to the lines whose actives are slotted.

The fight view and build window show only the borrowed lines, each by its
full name after a plus sign ("NB +Herald of the Tome" for a Nightblade who
swapped a line for Herald of the Tome), so a stock build shows just its
class. A player whose class is unknown shows every line found. The lines
were once cut to their first word ("+Herald"); the maintainer asked for the
full names on 2026-11-11, since 'Dark', 'Green' or 'Living' alone did not
say which line was meant.

Class Mastery passives (five per class; only a character with all three of
its own lines can take them) take the same place beside the class, after a
colon ("NB: An Eye for Exploitation, Above and Beyond"), and are named on
the build window's mundus and food line too. The PLAYER_INFO list names
only some of them, because it holds only the passives whose effect is always
on: a mastery that works by a proc (Unbound Potential, Abyssal Emergence,
Wildfire Embers, Bright Harbinger...) is never in it. Such a mastery shows
in the log as an EFFECT_CHANGED the player is the source of, under one of
a few effect ids that carry its name; the table lists those 60 ids as
mastery_effects, and mastery_of_effect names the mastery of one. The
engine notes a mastery on its holder when such an effect fires, and keeps
it for the rest of the session, since a mastery does not change between
fights. In the 73 survey logs, 11,697 pure-class player rows: the list
alone named a mastery for 42% of them, the list plus the fight's own
effects for 79%, the list plus the session's effects for 90% (191 of 209
characters). Nine of the 35 masteries fire no effect of their own name;
for four of them the effect is named after the buff it grants and has an
id in the same block, sourced by one class alone in those logs: Lead from
the Front's Major Berserk and Major Protection (Dragonknights), Tundra's
Maw's Major Brittle and Bountiful Harvest's Major Heroism (Wardens), and
Cutthroat's Focus's Cutthroat's Mockery (Nightblades). The table carries
those as signature effects (scripts/generate_class_passives.py says how
each was pinned down), and mastery_of_effect checks the source's class for
them.

Three of the other five give resources and fire no effect at all, only the
gain: a COMBAT_EVENT POWER_ENERGIZE whose source is the holder, under an id
carrying the mastery's name (Conservation of Energy's Magicka and Stamina
to the Sorcerer, Nocturnal Inspiration's Ultimate to the Nightblade, Share
the Spoils' Magicka, Stamina and Ultimate to the Nightblade's group). The
engine reads a mastery from those as well. In 103 split logs of September
and October 2026, every POWER_ENERGIZE under a mastery id, about 244,000
lines over twelve ids, came from a player of that mastery's class.
Devout Guardian's shield is an effect called Hold the Line, kept as a
signature effect. Bastion of Light alone stays invisible: it heals through
Sacred Ground and gives Ultimate, and nothing in the logs names it.

The game lets a character take two masteries ("selecting two passives",
its own text). A third shown beside the class means an id fired for
someone who does not hold its mastery. Font of Power's 263878 has: three
or four gains late in a session from Sorcerers whose Calculated Defense
and Conservation of Energy fire from the first minutes to the last; most
sessions that show Font of Power show dozens to hundreds of gains.

Cycle Unending's effect (263532) is the one a pet fires: its source is the
Necromancer's Blighted Blastbones, Skeletal Archer or Grave Lord's
Sacrifice, and it lands on their owner (220 of 239 gains in twelve logs).
So the engine credits a mastery effect whose source is a player's pet to
that player (the encounter's pet_ownership). Before, 84% of Necromancer
rows showed one mastery, and no Necromancer damage dealer ever showed two;
in a replay of the 103 split logs of September and October 2026 the
change added Cycle Unending to 792 rows, all Necromancers, none of them
gaining a third, and nothing else in any fight changed (issue #149).

A character can take two masteries (MAX_MASTERIES), and a row often shows
one. After that change, 1,581 of 13,818 pure-class rows (11%) in those
logs did: 915 were fights before the second showed later in the same log,
since a proc mastery is known only once it fires (Booming Voice was never
on a session's first fight, Erudite's Rigor on 16% of them, Abyssal
Emergence 39%, Bright Harbinger and Lead from the Front 43%); the rest
came from 59 characters' logs in which it never showed, Templars the most
(Bastion of Light is never logged). Two things follow. The engine fills a
mastery it finds into the player's earlier fights of the same BEGIN_LOG
session, on rows that show fewer than two, and announces each of those
fights again: a mastery does not change within a session, which is why it
is kept for the rest of it. That leaves 674 rows (5%) showing one, none of
them before a second that shows later; Templars 23% of theirs, Sorcerers
18%, every other class 6% or less. And where one still shows, the fight
pane and build window say a second is likely, listing the class's others
the likeliest first for the player's role (likely_masteries, from the
file's mastery_order; the generator says how the order was counted); a
mastery the log never names is listed last and marked
(masteries_never_logged).

## Ability icons and ESO-Hub links

### src/ability_icons.py

*[src/ability_icons.py:1](../src/ability_icons.py#L1)*

Ability icons and ESO-Hub skill links: engine-side helpers (no Qt).

The encounter log names every ability's icon in its ABILITY_INFO line
("/esoui/art/icons/ability_arcanist_002_b.dds"). The app ships one PNG per
ability icon under data/icons/abilities (built by
scripts/extract_ability_icons.py from the installed game), so an icon is
resolved purely by that filename's stem; nothing is downloaded at runtime.

ESO-Hub page links come from data/esohub/ (built by
scripts/generate_esohub_links.py from ESO-Hub's sitemaps): a logged ability
name is slugified the way ESO-Hub slugs its pages and looked up in
skills_en.json; a LibSets set name is looked up as-is in sets_en.json. A
scribed skill ("Shocking Banner") and its scripts ("Lingering Torment") are
looked up by slug in scribing_en.json. Unknown names get no link.

### src/gui/icon_cache.py

*[src/gui/icon_cache.py:1](../src/gui/icon_cache.py#L1)*

In-memory cache of bundled ability icons for the fight view.

Icons are PNG files under data/icons/abilities, one per game icon stem
(see scripts/extract_ability_icons.py). Each image is read from disk once
and kept as a QImage; a miss is remembered too, so an ability with no bundled
icon costs a single stat() per session and then renders as text. An icon can
also be had with a colored ring drawn inside its edge (the fight view marks
the abilities a player taunted with that way); each ring color is drawn once
per icon.

### scripts/extract_ability_icons.py

*[scripts/extract_ability_icons.py:1](../scripts/extract_ability_icons.py#L1)*

Extract ESO ability icons from the installed game and convert them to PNG.

Why: the encounter log names every ability's icon
(ABILITY_INFO ... "/esoui/art/icons/ability_arcanist_002_b.dds"), so the app
can show icons offline if it ships one PNG per icon found in the game files.
Three families are extracted: ability_*.dds (player skills, for the ability
bars), death_recap_*.dds (what monster attacks use, for death recaps), and
the skill icons an update named after itself, u<NN>_ability_*.dds: Update 50
gave five werewolf skills u50_ability_werewolf_* icons, and Crypt Transfer
has had u38_ability_armor_ultimatetransfer since Update 38. A slotted skill
whose icon belongs to no such family is named in DEFAULT_STEMS: Rampage, what
the werewolf ultimate becomes at full Fury, uses an achievement icon. Run
this after each ESO update to refresh that set. The class icons come along
(class\class_*.dds and class\gamepad\gp_class_*.dds, seven each, the
families in folders of icons\), for the icon beside each player's name
(issue #509).

Requirements (Windows):
  * EsoExtractData v0.53+ by UESP: https://en.uesp.net/wiki/ESO_Mod:EsoExtractData
    Pass --extractor, set ESO_EXTRACT_DATA, or keep it at D:\extract-eso\.
  * Pillow for the DDS -> PNG conversion (pip install -r requirements-build.txt).
  * An installed, patched ESO client (its depot\eso.mnf). Pass --eso-dir, set
    ESO_INSTALL_DIR, or let the script probe the usual Steam/Zenimax paths.

Pipeline:
  1. Dump eso.mnf's file table without extracting anything (-k -m, ~4 s).
  2. Find every \esoui\art\icons\<prefix>*.dds row and merge their table
     indexes into a few dozen -s/-e ranges (a small gap of unrelated files is
     cheaper than another ~3 s MNF reload; -n only matches exact names).
     The extractor's -s/-e counter is offset from the table's Index column
     (2,337 on the Update 49 client), so two one-file probes calibrate it.
  3. Extract those ranges to a temp folder. Extracted files are numbered by
     table Index (<archive>\<Index>.dds), which the table maps back to names.
     Convert the matching .dds files to PNG at --size px, write
     <out>/manifest.json and report what changed against the previous
     manifest. Optionally (--check-log) verify that every icon slotted on a
     bar in an Encounter.log exists in the output.

The game folder is only read. Temp output is deleted unless --keep-temp.

## Scribed skills and their scripts

### src/scribing.py

*[src/scribing.py:1](../src/scribing.py#L1)*

Scribed skills: which scripts each player wrote into their grimoire skills
(engine side, no Qt).

A scribed skill is a grimoire (Banner Bearer, Wield Soul, ...) with a focus,
a signature and an affix script. The grimoire and the focus script give the
skill its name ("Shocking Banner" is Banner Bearer with Shock Damage); the
signature and affix scripts add effects that the name does not show. The
encounter log lists all three scripts after the two flags of the skill's
ABILITY_INFO line:

```
    ABILITY_INFO,217699,"Shocking Banner","/esoui/art/icons/ability_grimoire_support.dds",F,T,"Shock Damage","Class Flourish","Heroism"
```

The grimoire is not named, but every grimoire has its own icon (GRIMOIRES).

What the log does, as far as four logs from September 2025 to October 2026
show (225 ABILITY_INFO lines with scripts):

- An ability id does not identify the skill. One id covers several focus
  scripts of a grimoire (217699 is Fiery, Fortifying, Magical, Restorative,
  Shocking and Sundering Banner), so the name and the scripts of a bar slot
  belong to the player, not to the id.
- The game writes each (ability id, scripts) combination once per BEGIN_LOG
  session, directly before the PLAYER_INFO of the first player seen with it
  (0-1 ms earlier, with only other ABILITY_INFO lines in between). That
  PLAYER_INFO is how a combination is tied to a player.
- The game also writes the skill without scripts, as an ordinary
  seven-field line, once per session and id. Most of these lines come at
  another moment (46 of 60 in the October 2026 log, presumably when the
  skill is first used). The rest sit directly before a PLAYER_INFO, for a
  player whose scripts the game does not have; for 10 of those 11 players
  the scripts followed before a later PLAYER_INFO, 0 to 206 s on.
- A later player whose line was already written, with or without scripts,
  gets no line of their own. Their skill is then one of the lines written
  for that id: certain when there is one, otherwise a short list of options.
  The same holds for a player who re-scribes to a combination already
  written in the session; the log gives no sign of that change.

The approach follows the ESO Log Tool (github.com/sheumais/logs), which
renames scribed skills to "Name (Signature / Affix)" before uploading logs.

## Werewolf form: the bar the log never writes

### src/werewolf.py

*[src/werewolf.py:1](../src/werewolf.py#L1)*

Werewolf form: the bar the log never writes, and the ultimate it renames
(engine side, no Qt). Issue #17.

Design: since Update 50 a werewolf's skills sit on a bar of their own, which
the game switches to on transforming. PLAYER_INFO writes only the two human
bars, so a player who spends a fight in form shows bars they never used. Of
1,068 PLAYER_INFO rows written while a player was in form (55 split logs of
July to October 2026, client versions 12.0 and 12.1, about 25 characters),
1,053 carry the human bars. The other 15, from two anonymous players on
12.0, carry the werewolf bar in place of the front bar, in the slots' real
order and agreeing with their casts. A Rockgrove log of 2026-10-24 (client
12.1, issue #49) showed a third shape: all 11 rows of one player list a
single bar as both the front and the back bar, three werewolf skills beside
Razor Caltrops and Inner Fire, while the player, in form the whole log,
cast Hircine's Rage and Ferocious Roar in every fight and never those two.
The form is one bar of five skills with no swap, so that bar was stale. A
logged bar holding three or more werewolf skills (``is_werewolf_bar``) is
therefore no human bar and no trusted werewolf bar: the engine drops it
before anything reads it, and the werewolf bar is rebuilt from casts for
every werewolf alike. A human bar can hold one werewolf skill for its
while-slotted bonus (Hircine's Fortitude on one player's front bar, 18
rows), which the threshold spares. Werewolf players spent 1,234 of their
1,524 fights of 5 s or more wholly in form, 110 partly, and 180 not at all.

The bar is rebuilt from casts. Each werewolf skill is cast under the id of
the skill its slot holds, one id for all four ranks, with one exception:
within close range a Pounce morph becomes its Carnage version, cast from
the same slot, so SLOT_SKILLS maps Carnage, Brutal Carnage and Feral
Carnage to their Pounce. Feeding Frenzy is not a slot: it is Roar's
synergy, which every group member activates. The light and heavy werewolf
attacks and Devour are not slots either, though they prove the form. Of 58
player sessions with werewolf casts, 55 cast exactly five distinct bar
skills, three cast fewer, and none ever cast a sixth or two morphs of one
skill, so the casts of a whole session can be pooled. A fight's own casts
show the whole bar in only 58% of fights; the session's casts up to the
fight's end show it in 94%, which is the rule here. In the two 12.0 cases
where the game logged the werewolf bar, the rebuilt bar agreed with it; in
the 12.1 case the casts were right and the log was not. Casts
say nothing of the slots' order, so the bar follows the skill line's order
(LINE_POSITION): Pounce, Hircine's Bounty, Roar, Gnash, Rending Claws. A
skill slotted but never cast stays unknown.

The form itself is a hidden effect, 39038 "Werewolf Transformation", plus
the morph's own effect (47083 Werewolf Berserker, 47069 Pack Leader, 47028
for the unmorphed transformation in older logs). On client 12.1, 39038 is
on for 99.9% of in-form casts and for none of the casts of human-bar
skills. A log that starts mid-form has no GAINED: the werewolf casts are
the only sign, and the form is taken to have begun with the session. Death
does not end the form: after 241 of 251 deaths in form the player's next
skill was a werewolf skill, with no new transformation logged.

The ultimate: the unit state's werewolf field is Fury, from 0 to 1000. At
full Fury the transformation ultimate becomes Rampage, or Enduring Rampage
for Pack Leader, and PLAYER_INFO then lists that in the slot, but only for
the player who writes the log. For that player, 170 of 171 fight starts in
form with full Fury listed Rampage, and 1 of 181 other starts did. For
group members, 0 of 424 such starts did. So Rampage in a bar is the morph
caught at full Fury, and the bar shows the morph instead (``stand_in_for``):
the player's active morph effect names it, else the morph slotted in their
earlier rows, else STAND_INS. The client names more Rampage ids than the
two seen in a slot; the unseen ones are left unmapped.

Icons: five of the werewolf skills (Pounce, Brutal Pounce, Feral Pounce,
Rending Claws, Claw Fury) carry Update 50 icons named u50_ability_*, and
Rampage an achievement icon, all outside the ability_* family the app used
to bundle (see scripts/extract_ability_icons.py).

## Cast counts and casts per minute

### src/casts.py

*[src/casts.py:1](../src/casts.py#L1)*

Cast counts and casts per minute (engine side, no Qt). Issue #94.

Design: every player's BEGIN_CAST lines are in the log, the group's as well
as the logging player's. One cast can write two of them under one
castTrackId: a channelled heavy attack writes one at the press and one for
the channel (11 of 11 for a Lightning staff in the Tideborn Taleria fight
of 2026-10-27), and a synergy can write two ability ids (Healing
Combustion, 63507 then 95042, on the same timestamp). A cast is therefore
one castTrackId per caster, whatever the lines under it.

Design: a track id written again after its END_CAST (issue #226). Over the
391 split logs of 2026 (5.3 million BEGIN_CAST lines), 388,764 lines reuse
a track id their caster had already used. Most are the same cast. A
channelled heavy attack's or a channel's later lines come with no END_CAST
between (145,778, 99.99% within 200 ms), and a synergy's or a multi-hit
skill's second line comes in the same millisecond. But 92,309 players'
lines, which the engine merged, came at a later millisecond after the
track's END_CAST, in two kinds:
- A synergy taken again under its first take's track id: Healing
  Combustion 477 times, Combustion 42. A new cast.
- A proc the game writes as an instant cast, never on anyone's bar, under
  the track id of its first tick, every tick: 91,230 lines. Meridia's
  Favor about every second (43,625), Highland Sentinel and Peace and
  Serenity every second, Blood Magic, the scribed banner's tick every five
  seconds, Grundwulf, Obsidian Stance.
A cast is a press (Chris's choice), so an ability its caster writes again
on its own track after END_CAST, at a later millisecond, is a proc for the
rest of the session: it leaves that caster's counts, the extras and casts
per minute, unless it is a cast of a skill on their bar, matched as the
slot counts are (on_bars): Chakram of Destiny, slotted as 186207, is
pressed as 194237 and pressed again on the same track. An extra (a light
or heavy attack, a dodge, a potion) is never a proc. Over the 391 logs the
rule finds 14 procs, all players' (none a companion's, an extra or a
werewolf skill). A proc is known from its second tick, so a fight whose
entry was built between its first two ticks keeps that first one: at most
one cast, once a session. Before, each proc counted once a fight, and a
synergy taken again not at all. A track still
written when a fight's entry is built carries over to the next fight:
the banner pressed in one fight ticks on in the next, and before, its
first tick there counted as a press (638 players' fights over the 391
logs, every one a Shocking, Magical or Fiery Banner). A cancelled cast's
END_CAST (PLAYER_CANCELLED) never reaches the engine, as the parser
rejects it, so a track id reused after one stays the same cast; a slotted
skill's own effect written later on its track (the banner's first tick, a
werewolf ultimate's form) stays with the press.

A fight's casts are those begun from its start to its end, the engine's
fight window (BEGIN_COMBAT to END_COMBAT). Combat Metrics counts the same
way: for the logging player in that fight it showed Force Pulse 37,
Subterranean Assault 12, light attacks (Lightning) 52 and every other skill
alike, and left out the pre-buffs cast in the ten seconds before the pull
(Blockade of Frost 7 in both). Its light attacks (Ice) read 15 against the
log's 14. Over 12 trial and arena splits (193 fights, 66,244 casts), 3% of
casts began in the 3 s before BEGIN_COMBAT; those are not counted.

A count sits under a bar slot when the cast's id is the slot's, or its name
is (Venom Skull is slotted as 117624 and cast as 123704, Incapacitating
Strike as 36508 and 113105, Crystal Fragments' instant proc is 114716), or
both are in one of the families of SKILL_FAMILIES. The Destruction Staff
families are there because the bar lists those skills under a base id
(Elemental Blockade 39011) or the element of the staff equipped when
PLAYER_INFO was written, while the cast
carries the element of the staff in hand: over the October splits,
Elemental Blockade was cast as Blockade of Fire 2,651 times, Frost 2,391,
Storms 1,257, and a bar listing Blockade of Storms was cast as Blockade of
Frost 253 times. A skill slotted on both bars shows its total under each
(Chris's choice: totals per skill, not per active bar).

One skill writes no BEGIN_CAST at all: the Arcanist's Fatecarver, matched
in 0 of 1,514 player-fights with Pragmatic Fatecarver slotted and 0 of 68
with Exhausting Fatecarver (no other slotted skill is systematically
unmatched; those that are never cast are slotted for their passives,
banners cast before the pull, or rarely used ultimates). Each use instead
gains its channel effects on the caster under one castTrackId: Pragmatic
writes 186369, 189533, 201265 and 201273 (6,867 casts in the October
splits; 201265 also comes alone, a shield), Exhausting 186780, sometimes
with 184291. CHANNEL_EFFECTS turns such a GAINED into a cast of the morph,
one per castTrackId like any cast. No log had the unmorphed Fatecarver.

Casts per minute counts every cast (Chris's choice), extras included,
over the fight's duration; a player who left during the fight over the
share of it they were there for.

The extras are the casts no slot holds, by kind (EXTRA_KINDS): light and
heavy attacks (every id the client's own name table, en.lang table
198758357 of Update 51, names "Light Attack (…)" or "Heavy Attack (…)"),
bashes, weapon swaps, dodges, synergies, potions and Break Free. The log
marks neither a synergy nor a potion: a synergy writes only its own
effects, and a potion is cast under its first trait's effect (Restore
Health, Major Brutality) with the generic icon Recall and Mount Up also
carry. Both come from the ids seen in the October splits: SYNERGIES holds
the skill-line synergies (class, guild, Undaunted, werewolf), not the
trials' mechanics; POTIONS the alchemy block 45221 to 45241, the vendor,
Alliance War and Crown potions. Werewolf light and heavy attacks count as
light and heavy attacks.

A companion's casts are counted the same way, under its row key
(companions.py) and over the whole fight (issue #130). Its light attacks,
block, dodge, bash and break free have ids of their own, none of them in
the player's sets (its light attacks are plain "Light Attack", one id per
weapon look), and it never heavy attacks, swaps weapons, takes a synergy
or drinks a potion: over 214 split logs with a companion its casts that
are not skills were those ids and Mount Up. So its extras line has kinds
of its own (COMPANION_EXTRA_KINDS), Block among them, which a player's
never needs (a player's block writes no cast), and a player's 'casts'
stays as it was.

Each cast the recorder keeps also holds the unit it was aimed at, named
as it is noted, and the time of the END_CAST its track wrote next, with
whether that said INTERRUPTED (issue #214): the Events tab's actions show
them, from the fight entry's packed copy (fight_casts). Nothing here
counts them, so the counts are as they were; cast_records gives the
counts' casts one by one.

## Magicka, stamina and ultimate spent and gained

### src/resources.py

*[src/resources.py:1](../src/resources.py#L1)*

Magicka, stamina and ultimate spent and gained in a fight (engine side, no
Qt). Issue #125.

Design: every unit state in the log is ``unitId, health, magicka, stamina,
ultimate, werewolf, shield, x, y, heading`` with each pool as
``current/max``, and every group member's pools are real values, not only
the logging player's (each of 12 players in an Aetherian Archive split of
2026-10-24 had 1,100 to 2,600 distinct states, sampled in combat at a p95
gap of about 100 ms). Nothing logs a cost: a skill's cost is a drop in the
caster's state, nearly always already in the state its BEGIN_CAST line
carries (Stampede -3,443 stamina 141 of 141 times), and sometimes on a line
written at the same millisecond just before it. So the figures are read
from the states:

- Spent is the sum of the drops between a player's consecutive states, and
  a drop at the millisecond of one of the player's casts is that cast's
  cost; light and heavy attacks and weapon swaps cost nothing and are never
  charged. Over the AA and Sunspire splits that put 70 to 91% of magicka
  and 60 to 78% of stamina spending on casts; the rest (blocking,
  sprinting, a cost written later, like Killer's Blade's on the next line)
  leaves no line of its own and is shown as other spending, not guessed.
- A gain the game logs is a COMBAT_EVENT POWER_ENERGIZE, whose powerType
  is a flag (1 magicka, 2 werewolf, 4 stamina, 8 ultimate) and whose unit
  state is the one after the gain (8,455 of 9,262 rows moved the pool by
  the logged amount). Its ``overflow`` is always 0, so the gain booked to
  the row's ability is the pool's own rise there, and a row arriving at a
  full pool is waste (logged amount less the rise). The giver is the row's
  source when that is another player (Pillager's Profit, Bountiful
  Harvest); a source that is not a player, like the enemy carrying Minor
  Magickasteal, names nobody.
- Every other rise is "regeneration and unlogged": base regeneration, base
  ultimate generation and ultimate on hit have no line (only 38 to 55% of
  magicka and stamina rises, and a quarter of ultimate rises, were on an
  energize row). It is a residual, not a measurement of regeneration.
- Logged ultimate never arrived at a full pool (0 of 5,728 points), so lost
  ultimate cannot be counted; the time at full ultimate is the figure (0 to
  46% of combat across the AA group). A state's current can exceed its max
  (19,062 magicka states in AA: the max lags), so "full" is current >= max.

The figures are net per observation: a cost and a gain inside one gap
cancel. On trial logs that is a few percent; reading the effect lines'
source states too, as the engine does, keeps it there (a solo March of
Sacrifices split read stamina spent 29k without them, 41k with).

The engine can resume a fight the game cut in two (COMBAT_RESUME_MS), so
the figures are kept in one-second buckets per player and summed over the
fight's window, then pruned at fight end as casts.py prunes its casts. A
step between two states is capped at MAX_STEP_MS for the time at full, so
the first state of a fight does not carry the idle time before it.

## Companions: a row of their own under their owner

### src/companions.py

*[src/companions.py:1](../src/companions.py#L1)*

Companions: a line of their own under the player they belong to (engine
side, no Qt). Issue #74.

Design: a companion (Mirri, Bastian, Ember, Isobel, Sharp-as-Night,
Azandar, Tanlorin, Zerith-var) used to be one more pet: its damage and
healing were folded into its owner's figures. It is a character with its
own skills, health and deaths, so each companion that is out during a fight
now gets a row of its own on the group list, straight under its owner, with
the name and dps links a player's row has. A setting
(``companions.accrue_to_owner``, off by default, Chris 2026-10-27) also
counts its damage and healing as the owner's, as before; the group total
counts every hit once either way. Combat Metrics (LibCombat 89) counts the
player and their pets, COMBAT_UNIT_TYPE_PLAYER_PET, and never the game's
COMBAT_UNIT_TYPE_PLAYER_COMPANION, so the default also matches what a
player's own Combat Metrics shows them.

What the log writes, from a survey of the split logs (386 unique sessions,
October 2026):

- A companion is a MONSTER unit with a fixed monsterId per companion
  (COMPANION_MONSTER_IDS), no handle or character id, its companion level
  in the level field and a health pool only.
- The logging player's own companion is added with reaction COMPANION and
  ownerUnitId set to the logging player. Another member's is added as
  FRIENDLY with owner 0; a later UNIT_CHANGED names the owner, which
  track_pet_ownership reads for every pet. A companion is known by its
  reaction or its monster id.
- Another member's companion is nearly always added under the name
  "<handle>'s Companion" (141 of 150 such UNIT_ADDED lines in the October
  2026 splits; the logging player's own is always added under its own
  name). That handle can be one the log keeps from the owner: a player
  added with neither name nor handle (the engine's ``anon``) is named only
  by their companion in 217 file and handle pairs over 117 split logs,
  199 handles. Replayed, 65 companion rows read "@handle's Companion"
  straight under an ``anon`` row, and the name reached the buff timeline,
  the penetration casters and the death recaps.
- So the log's name for a companion is never used. Every companion, the
  logging player's own included, is "<owner>'s Companion" (shown_name;
  Chris, 2026-10-29): the owner's handle; for an owner the log gave no
  handle, the name they read by, ``anon`` or their lettered ``anon-a``
  (anon_names, issue #308); and ``anon`` for a companion whose owner is
  not known yet. The name follows the owner: it is set when the owner is
  (CombatEncounter.name_companions), and again when an anonymous owner is
  named on joining the group (presence.py, rule 6) or first reads with
  their letter. The Hide names mask hides the owner part as it hides the
  owner's own name (gui.name_mask).
- A companion gets a new unit id every time it is summoned again (after a
  death, a zone change, a dismissal): four unit ids for one Isobel in a
  solo Moon Hunter Keep run of 2026-10-26, where she died five times, so
  its row is keyed by owner and monster id (row_key), not by unit id: the
  re-summons of one companion within a zone are one row.
- PLAYER_INFO never names a companion, so the log has no bar or gear for
  it. Its casts carry its own ability ids, whose icons are the game's
  ability_companion_* family (124 of them bundled): the row's bar is the
  skills it was seen casting this session, in first-cast order
  (bar_ability), the way werewolf.py rebuilds a werewolf's bar, with its
  ultimate set apart at the end (bar_order). Light attacks, block, bash,
  dodge roll and break free have other icons and are left out.
- A companion's death is a DIED line naming it as the dying unit; it is
  shown on its row, not counted in the fight's Deaths, which stay player
  deaths.
- Only 15 companion lines in 386 sessions fall inside a fight (trials while
  members leave, arena stage transitions, a solo summon at the pull); the
  rest come and go between fights.

The effect rules still see a companion as a pet (ESOLogAnalyzer._unit_kind),
so ``pets`` rules, the group size an expectation reads and the pen/crit
figures do not move with the companion rows.

Casts, ultimates and healing (issue #130), from a second survey of 214
split logs with a companion, January to October 2026, that forgets a
companion's unit id at its UNIT_REMOVED (the game hands those ids to
players later, and the first survey counted those players' casts as the
companion's):

- Every cast of a companion is a BEGIN_CAST under its unit id, as a
  player's is, so the cast counter (casts.py) counts a companion's casts
  under its row key: the re-summons of one companion are one row's casts.
  Besides its skills it casts light attacks, Block, Roll Dodge, Bash and
  CPN Break Free under ids of its own; it never heavy attacks, swaps
  weapons, takes a synergy or drinks a potion (casts.COMPANION_EXTRA_KINDS).
- Each companion has one ultimate (ULTIMATES). Each id was cast by its own
  companion's monster id only: 213 casts, Raging Storm 76, Impeccable
  Shot 63, Baneslayer 23, Blade of the Crossing 18, Gore 11, Vigorous
  Tentacular Eruption 10, Unleashed Rage 7, Ruinous Outburst 5.
- Every line a companion is the source of carries an ultimate pool out of
  500, and an ultimate costs about 200 of it; but the cost is not always
  written after the cast (a Baneslayer's own BEGIN_CAST often reads 0 or 1
  already), so the ultimates are counted by their cast ids, not from the
  pool. The other way round, every fall of 150 or more in a companion's
  pool is one of these casts: one in 214 logs is not within 4 s of one, a
  Raging Storm cost written 5.5 s late. So no ultimate goes unlogged.
- An ultimate is counted as any cast is, on its BEGIN_CAST. Of the 213,
  206 ended COMPLETED, one INTERRUPTED, one PLAYER_CANCELLED and five
  have no END_CAST (two with no effect, damage or cost: the fight ended
  under them), so the count can be about 2% over the ultimates that went
  off. The parser drops an END_CAST with a cancel reason, which a rule on
  the outcome would need.
- Its healing is the engine's healing to others
  (CombatEncounter.add_healing_to_player): the heals that landed on a
  player, its owner included; not its heals on itself or on pets, and not
  the overheal.
- Two skills carry the game's generic icon (Storm Barricade 157226 and
  Fire Barricade 157145, 42 casts in combat in the 214 logs), so
  bar_ability leaves them off the bar: they count in the casts and the
  cpm only. Sepulchral Chill writes a second id (213284, the generic
  icon) under its own cast's castTrackId, which the counter counts once.
- A UNIT_CHANGED that sets a companion's owner to 0 is it leaving: 189 of
  them, after which came 3 casts and 0.04% of companion damage. None cast
  in combat before its owner was known.

## Members who leave, come back, or come back on another character

### src/presence.py

*[src/presence.py:1](../src/presence.py#L1)*

Group members who leave, come back, or come back on another character
(engine side, no Qt). Issue #78.

Design: a group list should name the people who were in the fight, once
each. Before this, a member who left stayed on the list at 0 dps in every
later fight of the zone (656 of 9,435 fights in the split logs, 1,256 stale
rows), a member who came back on a new unit id got a second row, and a
member back on another character had no row in the fight they came back to
while their damage was in the group total. The rules below were chosen so
that a player with no UNIT_REMOVED and no second UNIT_ADDED in the zone
keeps every figure they had.

What the log writes, from 386 unique sessions (October 2026):

- ``Offline`` is a loading placeholder: a UNIT_ADDED named ``Offline`` with
  the handle and character id intact, replaced by the real unit (a new unit
  id) within 0 to 29 s. It is skipped.
- Leaving is UNIT_REMOVED. Coming back is always a fresh UNIT_ADDED: the
  same character keeps its character id, and its unit id only on an
  instance reload (a ZONE_CHANGED between, which starts the zone afresh
  anyway). Without a zone change the id is always new.
- Another character of the same account is the same handle with a new
  character id (and a new per-session id); its PLAYER_INFO comes at the
  next pull, or never. In 14 of 17 cases the old character's unit was never
  removed.
- A player's UNIT_CHANGED never changes who they are, except an anonymous
  member (empty name and handle) becoming named on joining the group.
- A departed player's unit id can be handed to a monster.

The rules (Chris, 2026-10-27):

1. A player is their character: handle and character id, the character id
   alone being unique. Rows stay per character.
2. UNIT_REMOVED marks the player gone (``left_at``). The fight in progress
   keeps their row, greyed, with the share of the fight they were there for
   (present_share); from the next BEGIN_COMBAT they are off the list. A
   MONSTER added on their unit id marks them gone too, and that id is no
   longer theirs. The line can come late: "A member the log has not let go
   of", below.
3. The same character back in the zone is the same row: the new unit id is
   an alias of the record, so the damage before and after the drop goes to
   one row and its dps time spans both, the gap included (as Combat Metrics
   counts it). At the next BEGIN_COMBAT the record takes the new id as its
   own, its companion and pets following, so later fights are keyed as for
   anyone else.
4. Another character is a new row, and the old character is gone. Until its
   PLAYER_INFO arrives it has no build; it is listed anyway, with the class
   from UNIT_ADDED and empty bars, when the log says it is grouped with the
   logging player, so the fight's rows add up to its group total. Anyone
   else without a build stays off the list, as before (passers-by in the
   Infinite Archive and overland).
5. Offline stays skipped.
6. An anonymous member named by a UNIT_CHANGED takes that name and handle.
7. A companion follows its owner: its row is keyed by the owner's record,
   so a re-summon, or a summon on the owner's new unit id, is the same row,
   and it leaves the list with its owner.

What is per unit id and not merged in the fight a member comes back to:
the timeline strip and the uptime spans, which the trackers keep by the
unit id the log names. From the next pull they are keyed as for anyone
else. The pen/crit buffs were kept so too until issue #374, and the damage
after the return was weighed without them: pen_crit.fight_fields reads
them, and a debuff's casters, by the record. Over 10,202 fights of 436
logs (2026-12-14) that changed one player's figures in one fight: Minor
Force for 19% of it, where they had read no buff. The other players back
on a new id had no row in their fight, or the same figures as before.

A member the game gives no bars for (issue #279)

PLAYER_INFO is written for every member as combat starts (all 72,201 lines
of 399 split logs come within 6 ms of a BEGIN_COMBAT). For a member the
game does not hold at that moment it writes both bars empty, and often no
gear: 430 lines in 99 of the logs, none of them the logging player's own.
The member's unit is still in the log (none had a UNIT_REMOVED), and the
long-term effects are always there. Of the 142 whose bars an earlier line
had given, 74 had been named on no line for a minute or more (0.3% of the
members whose line has bars); in the two cases read line by line, the
member was announced with all their effects, GAINED over again, one and
three seconds after the line, as they came into the game's sight.

The fight's table leaves out a player with no bars, as one the log has not
described. So a member the log had described lost their row in any fight
that began while the game did not hold them, with their damage in the
group's total and their heals under "Other sources": 142 lines, and in 18
of those combats the member cast or hit. A fight the game cut in two took
the row of a member who had fought from its start, when the line of its
second BEGIN_COMBAT came empty. Three rules:

- What a line gives none of, bars or gear, is kept from the line before
  (line_replaces). Only two lines with bars and no gear follow a line with
  gear, so nearly every use is a line with no bars. The effects are taken
  from the new line as before, but for the meal.
- A line with no bars that lists no food keeps the food the line before
  listed. The game writes a meal's fade as it lets go of a member: of the
  134 such lines whose line before listed a food, 62 list none (179 of the
  66,058 lines with bars, 0.3%), each with the food's FADED line since the
  line before. In the 17 where the food was gained again before the
  member's next line, it came with 20 or more of their other effects within
  a second and a half, the game announcing them again, and never alone as a
  meal eaten does. The rest of the list is as any line's: the effects most
  often lacking against the line before are the same timed ones on both
  kinds of line. A fade the first part of a fight cut in two saw is
  forgotten at such a line for the same reason
  (CombatEncounter.seed_food), and the rules on a meal (build_issues) are
  judged on the meal kept. The same fade on a member whose line has bars
  is read as before, which is issue #309.
- Until a line gives bars again, the member is listed in the fights they
  take part in: damage, a heal on another player, a cast, or damage they
  took (PlayerInfo.bars_withheld, ESOLogAnalyzer._took_part_in). In the
  other 124 combats the member neither cast nor hit. One of them was hit
  there, and died; in 92 no line names them at all: the game was not
  holding them because they were not there. What an ally does to a member,
  a heal or a buff, does not put them in the fight. A death does, with no
  damage before it (a fall, a blow that kills outright), and so does a
  companion of theirs that fought, whose row is under its owner's: no
  fight of the logs turns on either (issue #430).

Replayed over the 423 split logs (9,729 fights), the rules give 22 rows in
22 fights: 20 of a member who cast, hit or healed (79.9 million damage and
2.0 million healing that had no row), and 2 of a member who did none of
that and was hit and killed in the fight, one of them in the first part of
a fight the game cut in two. Without the rule on the meal eleven of the
rows carried a finding on it, six "no food" and five "ran out"; with it
one does, of a member none of whose lines lists a food. Two more rows gain
the gear a line with bars did not give, and 9,705 fights are the same to
the last field.

Listing them whatever they did was tried first, since a member whose line
has bars is listed when they do nothing (1,054 lines of the logs are of a
member named on no line of their combat). Over the 9,729 fights of the 423
logs it gave 165 rows, 145 of them at 0 with nothing done, 104 of those
with a possible build issue to their name (86 of them "no food", read
from a list of effects the game was not keeping up), and rows in later
fights for members the game no longer wrote a line for.

A member no line has described yet stays off the list (288 lines); 27 of
them cast or hit in the combat, which is issue #307.

The session's own record of a player (ESOLogAnalyzer._update_player_session)
already kept the names of the skills this way, and not the bars' slots: a
member brought back from it, in a new zone or after leaving, has a row
whose bars are empty until a line gives them. It takes the record's
effects, so the meal kept goes with them. It does not keep that the last
line gave no bars, so until their next line such a member is listed like
anyone; that, the row of one whose first hit comes after END_COMBAT while
the group fights on, and the rates of one the game picks up part-way
through a fight are issue #311.

A member the log has not let go of (issue #430)

The UNIT_REMOVED of rule 2 can come fights later, or only as the log ends,
and until it did the player was listed in every fight, with nothing done.
What says so in time is the PLAYER_INFO of the section above: a member who
has left has no line at all as the next combat starts, not even one with
empty bars. Over 436 split logs of January to December 2026 (9,972 fights,
those two splits hold counted once), 352 of 64,554 players' rows were of 30
such players, in 295 fights of 25 logs. No line ever described one of them
again, and 351 of the rows are named on no line of their fight. The
UNIT_REMOVED came fights later for 25 of them, at the log's end for 4 and
never for 1.

So a player was at a fight (PlayerInfo.was_there, set by
ESOLogAnalyzer._players_there) when one of these holds:

- a PLAYER_INFO came for them in it, with bars or without;
- they were added while it went on, for the first time or back;
- they took part in it, as for a member with no bars. In the logs 6 rows
  with no line at their fight's start are of players who came later and
  cast;
- no PLAYER_INFO came for anyone, so that its lack says nothing.

Each BEGIN_COMBAT asks anew (CombatEncounter.start_fight_roster), that after
a combat which never ended included, whose encounter goes on with whom its
own lines described. The answer is settled as the fight is first built. A
fight the group fights on after its END_COMBAT is built once more
(waiting_hits), and a member who comes back in those seconds, or whatever
they do there, would turn one of two dead, a wipe, into one of three. For
the same reason a death logged just after the end (LATE_DEATH_GRACE_MS) of
one who is not counted is the fight's, and none of the pull's dead.

A member with no bars who does nothing has no row (the section above), and
is one of the group all the same. Leaving them out of its size was tried: 14
of the 9,972 fights had one player fewer, none another verdict, and members
who lie dead since the last part of a pull, whom the game is as likely not
to hold, would have been lost to the count that makes it a wipe.

Anyone else is left out of the fight: no row, no companion's row, and no
part in the group's size, by which the build rules, the group's notes, the
uptime line's expected items and kill or wipe (pull_outcome) go. They stay
on the roster, so a member the game was only late to hold has their row and
their build back at the next line that describes them. A fight the game cut
in two keeps who was there as it began, since its second BEGIN_COMBAT is not
a new fight's.

The group's size was wrong more often than the rows show. A member who was
added to the zone and never described has no row (rule 4), and was counted
all the same: 934 times in 11,116 combats, 51 players, none of them on any
line of the combat.

Replayed over the 436 logs against the code before, 431 of the 9,972 fights
differ. The 352 rows are gone, with the row of one companion, and no row is
new. None of them had damage, healing, a cast or a death; 123 had a finding
on the build, and 230 of the fights listed more than twelve players. No
fight changes between kill, wipe and left. What else moves is what counts
the group:

- The players a pull is judged on (pull_outcome) are fewer in 231 fights.
- 13 fights no longer say "Three tanks in the group", 21 name one player
  fewer on the note of the second set's star, and one loses that note.
- 15 fights in four-player dungeons read as a large group's, for a fifth
  who was not there: they had the trial buffs expected, at 0% where nobody
  brings them, and not the star assumed for a small group. 3 solo fights
  read as a small group's and 2 overland ones of a small group as a large
  one's.
- 5 rows of a player who reads as a tank are told that they have no taunt,
  where they were asked whether they are a tank: that question goes by
  their damage against an equal share of the group's, which is a larger one
  with nobody absent in the count.
- One fight, begun after a trial group of twelve broke up to four, loses the
  note that nobody brings Major Courage.

Taking them off the roster at once was the other way. It would lose the
build of a member the game was only late to describe, and gains nothing: the
next fight asks again. (None of the 30 came back.) What still reads the
whole roster does so on purpose, or shows nothing of a player with no row:
the names the Hide names mask covers (which the fight history counts a
roster by), the unit table of a fight's positions, the group whose heals and
shields the Healing tab adds up (healing_sources.summary: one who was not
there has none), and the time dead, read only for a row or a recap.

## Anonymous members told apart by a letter

### src/anon_names.py

*[src/anon_names.py:1](../src/anon_names.py#L1)*

Letters for the players the log gives no name (issue #308): anon-a, anon-b.

Design: a player the log adds with neither a name nor a handle is ``anon``
in every part of the app, and a group often has several, who all read the
same. An anonymous member of the logging player's group is told from the
others by a letter, ``anon-a``, ``anon-b``, that stays theirs for the
logging session, so one of them can be followed from the fight table to a
death, the DPS graph, the positions window and a copied fight.

What the log gives (surveyed 2026-12-06 over the 405 distinct split logs
and two full logs of 59 logging sessions):

- 4,718 UNIT_ADDED lines of a PLAYER with no name and no handle, in 308 of
  the logs. Every one has character id 0, and none a playerPerSessionId of
  0. 989 of them are grouped with the logging player
  (isGroupedWithLocalPlayer); the rest are strangers nearby, up to 86 in
  one visit to a zone.
- The playerPerSessionId is the player's for the whole BEGIN_LOG session,
  in every zone, while unit ids are handed out afresh in each. In the full
  logs no handle was added under two of them and none of them had two
  handles (640 named players); no anonymous one changed its class or race
  (408 in the full logs, every one in the splits); and 35 of the 99
  anonymous group members were seen grouped in a second zone. So the id
  says who an anonymous player is from zone to zone, which their unit id
  cannot. A new BEGIN_LOG numbers the players anew, and nothing ties an
  anonymous player to who they were before it.
- Replayed, the 303 of those logs with a fight hold 6,051 fights: 4,084
  with an anonymous row, 2,629 with two or more, and 666 with two of one
  role and class, which no page could tell apart. Each of the 11,221
  anonymous rows is of a player the log showed grouped. A session never
  had more than 11 anonymous players with a row, a fight never more than
  10.
- No UNIT_CHANGED named an anonymous player (588 of them on one); the
  engine still takes the name when one does (presence.py, rule 6), and the
  player then reads as their handle.
- 34 of 1,014 anonymous group members (counted per visit to a zone) came
  back on a new unit id in the zone, one of them while a combat ran. They
  have their letter again, and a row of their own from their next pull,
  when the game writes their build under the new unit id; in a fight they
  come back during, the row they left stays greyed and a death of theirs
  has their letter and no row. A named player's rows are joined by the
  character id (presence.py, rule 3), which an anonymous player has none
  of. Joining theirs by the per-session id is left for later.

The rules (the maintainer's answers of 2026-12-06 to the six questions of
the issue, and two choices made here):

- Who. A player with no name and no handle whom the log shows grouped with
  the logging player, on their UNIT_ADDED or a later UNIT_CHANGED. A
  stranger stays ``anon``: letters in the order of every anonymous player
  seen would have made a group's own members anon-bk after a city.
- Which letter. The next one free when the log first shows them grouped:
  a to z, then aa, ab and on, as a spreadsheet names its columns. It is
  kept by the playerPerSessionId, so a member who leaves and comes back,
  or goes on to the next zone, has the same one; and it is never given to
  another player in the session, the member it was for having left or been
  named (a choice made here: a letter that moved would say two players
  were one).
- For how long. The logging session: a BEGIN_LOG starts the letters again
  at a. So does a reading that does not begin where the session does. A
  split log opened for review gives the letters the night gave when it holds
  the session from its start; one of a later instance (since 0.87.0,
  esolog_tail.LogSplitter) has only the members seen in it, and with a member
  gone since the first instance its anon-a can be the night's anon-b. The app
  started in the middle of a session reads from the zone it finds, with the
  same effect.
- One alone. While a session has shown one anonymous group member only,
  they are plain ``anon``; from the second on, every one of them reads
  with their letter, the first as anon-a, for the rest of the session.
  Fights listed before that keep the name they had. So the letter is kept
  from the start and shown from the second (AnonLetters.shown), and each
  row and death carries the letter kept (``anon_letter``) whether it is
  shown or not: the pages that follow a player from fight to fight, the
  Instance tab's table, a run's time dead, the DPS graph's ticks, key an
  anonymous member by the session and that letter (row_identity), through
  the change of name and through the zones.
- Companions. ``anon-a's Companion`` once the owner reads anon-a
  (companions.shown_name): the rule of #145, the owner's shown name and
  never the handle the log leaks, with the name the owner now has.
- The role and class that follow ``anon`` where the name alone picks out
  no one stay after a lettered name too: in a recap pasted elsewhere the
  class tells a reader which of the group anon-a is.
- Ticks in the positions window. A lettered member can be ticked; the tick
  is kept for the logging session and never written to the settings, where
  it would tick whoever is anon-a next time (gui.positions_ticks).
- The Hide names mask leaves ``anon`` and a lettered name as they are:
  neither names anyone.

A name is tested with is_anon, never by equality with ANON.

The name is read from the session's letters each time it is asked for
(PlayerInfo.lettered_name), never kept on the player, so a row, a death
and the positions window's units have it as it is when the fight is
listed. A name written into a record as the lines pass, an event's or a
cast's target, is the name at that moment: in the one fight of a session
where the second member is first seen grouped part-way through, the first
one's earlier events say ``anon``.

What it changed (the same logs replayed through the engine before and
after, 2026-12-06: 6,051 fights each, every one in both). With the
lettered names read as ``anon`` each fight's entry is the same, but for
two things a name decides:

- A player's damage taken lists its sources by name, so two to six
  anonymous players who each hit them were one source ``anon`` with their
  hits added up (470 rows in 113 fights; Lightning Conduit in Kyne's
  Aegis, which the log writes as one player's hit on another). Each is now
  a source of their own, and added up again they are the old figure.
- A list ordered by name where two entries tie puts them in another order
  (59 more fights: the targets of a player's healing, the healers of
  their damage taken).

9,870 of the 11,221 anonymous rows read with a letter and 1,351 are their
session's only anonymous member so far, plain ``anon`` with the letter
kept. No row is without a letter, no fight has two rows of one letter or
two of plain ``anon``, every death is named as its row, and of the 666
fights with two anonymous rows of one role and class none has two alike
any more. A session had at most 11 letters. One fight's events and casts
name a member both ways, as said above.

## Builds: gear, weapon types, armor weights, mundus and food

### src/player_build.py

*[src/player_build.py:1](../src/player_build.py#L1)*

Player builds: the gear, mundus stone and food a player started a fight with
(engine side, no Qt).

The encounter log writes one PLAYER_INFO line per group member as combat
starts. Besides the two ability bars it lists the player's long-term effects
(passives, set auras, the mundus boon, food) and one entry per equipped item:

```
    slot, id, isCP, level, trait, displayQuality, setId,
    enchantType, isEnchantCP, enchantLevel, enchantQuality
```

```
    [MAIN_HAND,133257,T,16,WEAPON_CHARGED,LEGENDARY,361,POISONED_WEAPON,T,16,LEGENDARY]
```

What 4,279 such lines from 32 logs of October 2026 show:

- Seventeen slot names occur. An empty slot is left out of the list, so a
  two-handed weapon is a main hand with no off hand beside it. COSTUME is
  cosmetic and skipped here.
- A slotted poison (POISON, BACKUP_POISON) is an item id and a quality. Its
  name comes from data/items/poisons_en.json, built by
  scripts/generate_poison_names.py.
- A mythic item is logged as LEGENDARY; only its set's LibSets type says it
  is mythic.
- The line is written once per fight, so a build is the one the player
  pulled with. Item names, weapon types and armor weights are not logged.

build_fields turns a player's line into the 'gear', 'mundus' and 'food' keys
of their fight-entry dict. The label functions name the log's values for
display; a value they do not know is shown in a readable form of itself.

Two things the log leaves out are looked up by item id in tables built from
UESP's item database. armor_weight says whether an armor piece is light,
medium or heavy (data/items/armor_weights.json, built by
scripts/generate_armor_weights.py). weapon_type says what a weapon or shield
is, an inferno staff or a dagger (data/items/weapon_types.json, built by
scripts/generate_weapon_types.py); has_restoration_staff puts the role
heuristic's question to it.

### scripts/generate_weapon_types.py

*[scripts/generate_weapon_types.py:1](../scripts/generate_weapon_types.py#L1)*

Generate data/items/weapon_types.json: the item ids of every weapon and
shield, one sorted list per type, for the Type column of the build window's
gear grid and for the healer role's restoration staff check.

The encounter log gives a weapon as an item id and never names its type
([MAIN_HAND,133257,T,16,WEAPON_CHARGED,LEGENDARY,361,...]). UESP's item
database lists every weapon and shield with its type in one request (about
63,000 items, 2.5 MB). Each type's ids are kept here under the name the game
uses for the type (an inferno staff, a battle axe, a shield).

Checked against 20 logs of October 2026: all 174 weapon ids in them were in
UESP's list. A weapon from a set added to the game after this file was built
shows a dash in the build window until it is regenerated.

Run after an ESO update that adds gear (needs network access):
    python scripts/generate_weapon_types.py
A reply from UESP already saved to disk can be used instead of fetching it
again (UESP asks for sparing use of its export):
    python scripts/generate_weapon_types.py --from <saved reply>.json

### scripts/generate_armor_weights.py

*[scripts/generate_armor_weights.py:1](../scripts/generate_armor_weights.py#L1)*

Generate data/items/armor_weights.json: the item ids of every light, medium
and heavy armor piece, for the Weight column of the build window's gear grid.

The encounter log gives an armor piece as an item id and never says how heavy
it is ([HEAD,95044,T,16,ARMOR_DIVINES,LEGENDARY,270,...]). UESP's item
database lists every armor item with its armor type in one request (about
60,000 items, 5 MB). The ones of armor type 1, 2 and 3 (light, medium and
heavy) are kept here as three sorted lists of ids. The rest of that export,
jewelry among it, has no weight.

Checked against 48 logs of April to October 2026: all 905 item ids in their
armor slots had a weight in UESP's list. A piece from a set added to
the game after this file was built shows no weight until it is regenerated.

Run after an ESO update that adds gear (needs network access):
    python scripts/generate_armor_weights.py

## Perfected and normal pieces of one set

### family_counts

*[src/player_build.py:481](../src/player_build.py#L481)*

Design: Perfected and normal pieces count together. A trial or
arena set comes in two versions with two set ids, and the game counts
their pieces together towards the set's bonuses: two perfected and
three normal pieces of Slivers of the Null Arca are five pieces of it.
Only the perfected version's own extra line needs its count in
perfected pieces alone.

Measured on 411 split logs (issue #215), over the 15 sets someone wore
in both versions, by whether the wearer was the source of an effect of
the set's in that session:
- five pieces only with both versions counted: 158 of 162 sessions;
- five pieces of one version: 3,537 of 3,594;
- below five with both counted: 1 of 62.
The four without the effect wore Mora Scribe's Thesis (3 of its 6;
one version alone shows it in 19 of 29) and Claw of Yolnahkriin (its
one session; the buff needs a taunt). Minor Slayer, the three-piece
line, was on all 28 PLAYER_INFO lines of the one session that reached
three only together, and on none of the 209 lines below three.

So: set id -> [pieces active on the front bar, on the back bar], as
piece_counts gives them, but a set worn in both versions is one entry,
under the normal version's id, with the two counts added per bar. A set
worn in one version keeps that version's id, so a caller's table has to
list both ids, as SLAYER_SETS and GROUP_SETS do. What needs perfected
pieces alone reads piece_counts. *pairs* is {perfected id: normal id},
the bundled set data's by default (perfected_pairs).

### table_sets_worn

*[src/pen_crit.py:625](../src/pen_crit.py#L625)*

[(set id, its table entry, [pieces on the front bar, on the back])]
for the worn sets the offense table lists, in set id order.

A set's perfected and normal pieces count together towards the lines
the two versions share (player_build.family_counts has the measure). So
when both versions are worn and the table lists both, the lines are
read once, from the normal version's entry, at the two counts added per
bar: two perfected and two normal pieces of Ansuul's Torment give its
four-piece penetration. A perfected version the table lists alone has
only its own extra line there (an arena weapon's two-piece penetration),
which needs its count in perfected pieces, so it keeps them
(tests/unit/test_pen_crit.py holds the table to that shape). *pairs* is
{perfected id: normal id}, the bundled set data's by default.

### set_entries

*[src/gui/fight_render.py:1651](../src/gui/fight_render.py#L1651)*

Design: Perfected and normal pieces on the gear line. The log gives
a perfected set and its normal version two set ids and two names, but
the game counts their pieces together towards the set's bonuses (only
the perfected version's own extra line needs five perfected pieces).
So the gear line shows the pair as one entry, placed by the total:
{'count', 'name'} for a set worn in one version, with 'perfected' (the
perfected pieces among them) and 'perfected_name' added when both are
worn, 'name' then being the normal version's. Entries keep the engine's
order, most pieces first, a pair standing where its total puts it and
ties staying as they came (issue #215).

The entry reads '5x Slivers of the Null Arca (2 perfected)': the total
first, since the first thing asked of a gear line is how much of the
set is there, and it is the shortest of the forms tried, the one that
kept a four-set line on one line of a 560 px pane. The name opens the
normal version's ESO-Hub page and '2 perfected' the perfected one's.

The counts are the engine's, as the line has always had them: every
piece worn, the weapons of both bars among them. So a set with a
weapon on each bar reads one or two above what either bar has active,
which the Build tab's Pcs column gives per bar. Over 411 split logs
that is 88 of the 242 builds wearing a set in both versions and 747 of
the 19,952 wearing one; the line reads five or more where neither bar
has five in 1 and 12 of them (issue #219 asks which count the line
should show).

## Set names

### src/gear_set_database.py

*[src/gear_set_database.py:1](../src/gear_set_database.py#L1)*

Gear set database: set lookups over the generated LibSets data.

The data lives in gear_set_data.py, which scripts/generate_gear_data.py writes
from data/gear_sets/LibSets_SetData.xlsm. Nothing is parsed at runtime.

### scripts/generate_gear_data.py

*[scripts/generate_gear_data.py:1](../scripts/generate_gear_data.py#L1)*

Generate src/gear_set_data.py, the set table the app ships, from the LibSets
addon's workbook (data/gear_sets/LibSets_SetData.xlsm).

Design: the encounter log names a gear piece's set only by its set id
(PLAYER_INFO ... setId). LibSets, the addon the ESO community keeps for
exactly this mapping, publishes a workbook with every set's id, name, type
(crafted, trial, mythic, ...) and item ids; this script reads it at build
time with openpyxl and writes a Python module, so nothing is parsed at run
time and the workbook is not bundled. The CI build runs the script, so a
change here is what ships. Set names are the game's own (issue #79): the
installed client's English string table, committed as
data/client/set_names_en.json by scripts/check_client_names.py, names every
set, and the workbook's spelling differed for 26 of them on Update 51
("Perfect" for "Perfected", "Blood Spawn", three Cyrodiil sets one id out of
place). The workbook gives the set type, the one field the app reads from it
(the five-piece reading in esolog_tail.has_five_piece_bonus, the mythic one
in player_build.is_mythic_set), and the names of the template and "(OLD)"
rows the client lacks. A set the client has and the workbook does not yet is
included under its client name with no type, so it reads as a five-piece,
non-mythic set until the workbook catches up. ESO-Hub links for sets are
looked up by name (see src/ability_icons.py).

### scripts/check_client_names.py

*[scripts/check_client_names.py:1](../scripts/check_client_names.py#L1)*

Compare every name the app bundles by game id with the installed client's own
English text, and keep the committed snapshot of the client's set names.

Design (issue #79): the client's language file, gamedata\lang\en.lang in
depot\eso.mnf, holds the game's name for every set, ability and item, keyed
by id, and it is right on patch day. It holds no structure: not which items
are poisons, not a set's type or bonuses, not an ability's skill line. So the
external sources (the LibSets workbook, UESP, LibFoodDrinkBuff) stay for
structure, and this script checks their names against the client:

  table      Index      what is checked against it
  38727365   set id     src/gear_set_data.py, the set ids named in
                        src/build_issues.py, data/sets/offense.json, and the
                        names data/esohub/sets_en.json is keyed by
  198758357  ability    data/skills/class_passives.json (a mastery's effect
                        by the buff it grants, which is the effect's own
                        name), data/skills/weapon_skill_lines.json, and the
                        skill id lists in src/build_issues.py against their
                        name lists
  242841733  item id    data/items/poisons_en.json (the client writes a tiered
                        poison without its numeral, as the table does)

Item names carry grammar markers ("battle axe^n"); they are cut at the caret
before comparing. The code lists are read with ast, so nothing in src/ is
imported. Food and drink buffs are not checked: data/buffs/food_drink.json
holds ids and kinds only, no names.

Two kinds of finding. A name that differs from the client's, or a name the
client does not have at all, is a difference and makes the run exit 1. An id
the client has no name for is counted, not failed: UESP's tables keep the
rank II to IV ids that skills had before Update 34, which the client no
longer names (432 in weapon_skill_lines.json and 39 in build_issues.py's
skill lists on Update 51), and the LibSets workbook keeps template and
"(OLD)" rows (11). They are harmless in a lookup table, and failing on them
would make the check fail for good. The set lists are stricter: a set id in
build_issues.py or offense.json that the client does not name is a
difference, since every set there was chosen by hand.

Set names are also written to data/client/set_names_en.json with --write-sets.
scripts/generate_gear_data.py takes its set names from that snapshot (CI has
no game client, so the client's names have to be committed) and only the set
type from the LibSets workbook. Refresh it after every ESO update:

```
    python scripts/check_client_names.py --write-sets
```

The run extracts en.lang into a temporary folder with UESP's EsoExtractData
(about 20 s, read-only on the game folder; see scripts/extract_ability_icons.py
for how the extractor and the client are found), or reads an extracted
en.lang.csv given with --lang-csv. Then rerun scripts/generate_gear_data.py,
which reports the sets the snapshot added.

## Set buffs: which set a Major or Minor buff came from

### scripts/generate_set_buffs.py

*[scripts/generate_set_buffs.py:1](../scripts/generate_set_buffs.py#L1)*

Generate data/sets/set_buffs.json: the Major and Minor buffs a set's bonus
grants, by the ability id the encounter log writes for them, so the uptime
line can name the set behind a "Major Slayer" or a "Major Courage" (issue
#79, decision 5).

The log names a buff and never the set it came from, and the game's files
hold no link between the two. UESP's mined skills were the first plan:
findSetBonusSkills.php writes a set's name into minedSkills.setName by
matching the bonus text against ability descriptions. Checked on 2026-10-31
against 395 split logs, that column ties each set to the effect named after
the set ("Pillager's Profit", 184 of 216 sets worn), which the uptime line
already shows under the set's name, and misses the generic buffs: of 58
Major or Minor buffs the logs tie to one set, one was in UESP's table
(Roaring Opportunist got 135920, while its Major Slayer is 93109 and
135923). A generic buff's description never matches a bonus's text.

So this script reads split logs instead. Most sources write a Major or
Minor buff under an id of their own: Roaring Opportunist's Major Slayer is
135923, War Machine's 93442, Master Architect's 93120. Some ids are shared:
the wearers of all three also write 93109 (in 96%, 91% and 91% of their
sessions). Only an id that one set writes can name it. Per log session and player it
takes the sets the player had active (``piece_counts``, a perfected set and
its base counted together, as the game counts them) and every effect id the
player was the source of (EFFECT_CHANGED). A buff id is tied to a set when
all of these hold:

1. Its name ("Major Courage") is in that set's bonus text
   (data/sets/bonuses_en.json), on a bonus whose pieces the player wears.
   This drops the buffs that only ride along with what is worn beside the
   set: Jorvuld's Guidance wearers source Roaring Opportunist's Major Slayer
   in 86% of sessions, because the two are worn together.
2. At least WEARER_SHARE of the sessions wearing the set source it.
3. At most OTHER_SHARE of the sessions wearing no set that names the buff
   source it, so an id that something else writes too is not taken:
   Mender's Ward wearers source Major Vitality 61713 in 95% of sessions, but
   so do 3.8% of everyone else; the set's own 113653 is sourced by no one
   else. Every link that reads right sat at 0.7% or below. Leaving out every
   set that names the buff lets two sets share a buff name with their own
   ids (Spell Power Cure's Major Courage 66902, Olorime's 109994).
4. At least MIN_SESSIONS sessions wear the set.

An id that passes for two sets names neither and is left out (printed, not
written).

It knows only sets someone in the logs wore MIN_SESSIONS times, and reads
the bonus text of the bundled snapshot. Byte-identical copies of one split
(issue #85) are read once. The output holds ids and the game's names only,
nothing about the players.

Run after a patch, or when the logs hold more sets, then review the printed
table before committing the file:
    python scripts/generate_set_buffs.py                    # the app's split folder
    python scripts/generate_set_buffs.py --dir D:/esologs/splits

### sets_behind

*[src/set_text.py:195](../src/set_text.py#L195)*

The sets whose own id of the buff *buff_name* is among *given*, the
set-buff ids a caster had up in a fight; in name order. [] for a row
that is not named after a buff of the table.

Design: The set behind a buff. A group buff from a set is written to the
log twice: once under the buff's own id, the one the uptime strip's row
follows (Major Courage 109966, Major Slayer 93109, Major Force 61747), and
once under an id of the set's own (Spell Power Cure's 66902, Roaring
Opportunist's 135923, Saxhleel Champion's 154830), from the same caster to
the same receivers. In a Dreadsail Reef log both ids of each pair were
gained the same number of times by the same casters on the same receivers
(288, 56 and 122 times). So a row's own intervals cannot say which set a
caster's share came from: they carry the buff's id whatever its source.
What can is the set's own id: the engine notes, per fight, which of the
ids in data/sets/set_buffs.json each player had up on anyone during it
(SetBuffRecorder; the entry's player 'set_buffs'), and a row named after a
buff reads its casters' sets from there (sets_behind). The label is per caster and fight:
a caster who gave the buff from a set and by another means too reads
"from <set>" for their whole share. The table (scripts/generate_set_buffs.py)
knows 34 ids of 24 sets, those someone in the surveyed logs wore, and no id
that several sets write.

### SetBuffRecorder

*[src/set_text.py:70](../src/set_text.py#L70)*

Who had a set's own buff id up on anyone, and when, in raw log
milliseconds: given_in() reads a fight's window out of it, as the buff
timeline's recorder does for the strip's rows.

A fight's casters are those with the id up during the fight, not those
whose GAINED line fell inside it: a buff gained just before the pull
and still up is the wearer's in that fight, as the row shows it, and a
refresh (UPDATED) of a buff this recorder never saw gained counts too.
An interval runs from the first GAINED or UPDATED of an id on a unit to
its FADED, and is credited to every caster seen on it while it was up
(two wearers refresh each other's buff, and FADED is not relied on to
name the caster). The game writes no FADED for a unit that is removed
or dies, and unit ids start afresh in a new zone, so forget_unit and
zone_changed end the open intervals, as effect_rules' tracker does.

## Set text in the hovers, and hover text from the keyboard

### src/set_text.py

*[src/set_text.py:1](../src/set_text.py#L1)*

A set's bonus text, and the set behind a Major or Minor buff (issue #79).

Design: Set text in the hovers. The game's client holds no set bonus text
the app can read (it comes from the server through the add-on API), so the
text is UESP's, bundled per set id in data/sets/bonuses_en.json by
scripts/generate_set_offense.py (CC-BY-SA 2.5, credited in the README and
the About box, and by a short line under each hover that shows it). A set
link's click target stays the set's ESO-Hub page.

What a hover shows is the lines the player has, not the set's whole text:
the lines at or below the pieces active on their better bar. A set's whole
text runs to 573 characters and one five-piece line to 496, and a player
wearing three pieces has no use for the five-piece line. A set worn in both
versions has the lines the two share at the two counts added, as the game
counts them (player_build.family_counts), and the perfected version's own
extra line only at its count in perfected pieces.

Figures are shown at their top value: UESP writes a figure that scales with
level as a range, "Adds 15-657 Critical Chance", low value first, and every
one of the 1,970 ranges in the bundled text reads that way (18 of them
percentages from 0, 12 plain figures from 0; none is a duration or a
distance; tests/unit/test_set_text.py holds the file to it). A player at
the level cap has the high value, so the text reads "Adds 657 Critical
Chance". The bundled file keeps UESP's text as it came.

### set_hovers

*[src/gui/fight_render.py:1749](../src/gui/fight_render.py#L1749)*

Design: A set link's hover. What each set link of one player
carries, by the set's name as the link shows it (a set worn in both
versions has two names, and two links): {'fragment', 'split', 'lines'}.

'lines' are the set's bonus lines the player has (set_text.active_lines):
those at or below the pieces active on their better bar, which the
entry's gear rows carry as the Pcs column shows them (a set worn in both
versions at the two counts added, player_build.family_counts), and its
perfected line at the perfected pieces of that bar, counted from the
rows (piece_counts). With the two bars level, the better bar is the one
with more perfected pieces. An entry without gear rows falls back to
the gear line's own counts. 'split' is '5
pieces: 2 perfected, 3 normal' for a set worn in both versions.

'fragment' goes on the link's address: the pane keeps one hover per
address for the whole fight, and two players can wear one set at
different counts, so the address says which hover is meant, as a
scribed skill's does for its scripts. ESO-Hub ignores it, and the same
address is built for the gear line, the Build tab's gear rows and a
finding's set link, so all three show the same hover (issue #79).

### FightView._show_key_tip

*[src/gui/fight_view.py:555](../src/gui/fight_view.py#L555)*

Design: Hover text from the keyboard. A link's hover text was the
mouse's alone: Qt reports a hovered link (highlighted) and nothing
for one Tab moves to, so a set's bonus lines, an ability's name
behind its icon or a death's cause could not be read without a
pointer. The reader's own Tab or Shift+Tab now shows the text of the
link it lands on, just under the link's line, where the pointer may
be anywhere; a link without text, or leaving the page, takes the
last one away. Not the step keeping_place takes to give a link its
focus back after a redraw: the page redraws on every live fight
update, and the text would come back each time (issue #79).

Qt takes a tooltip down on a mouse press, the wheel or a change of
focus, but not on a key, so text shown for a key would stay over a
page that scrolled or changed under it: it is taken down when the
page is drawn anew, when the reader scrolls and when the focus
leaves (_hide_key_tip).

## Game data against the game's version: the staleness check

### src/data_staleness.py

*[src/data_staleness.py:1](../src/data_staleness.py#L1)*

The bundled game data against the game the log was written by (engine
side, no Qt). Issue #173.

Design: the app ships tables built from the game and from sites that follow
it: set names (the client's language file and the LibSets workbook), set
bonus texts and set buffs, the ESO-Hub link maps, the ability icons, armor
weights, weapon types, poison names, food, class passives and masteries,
weapon skill lines and skill target kinds. After a game update some of it
lags, and until now the app showed the symptoms one at a time, each in its
own place: ``Set#<id>`` for a set the tables do not name, a dash in the
build window's Type column for an item they do not know, a skill's name as
text where its icon would be, a set name with no ESO-Hub link. Nothing said
that the data was behind, so the maintainer learned it from a user.

Two facts make the check cheap. Every logging session's first line names
the game version, ``BEGIN_LOG, time, 15, "NA Megaserver", "en",
"eso.live.12.1"``; and ``data/version.json`` names the version the bundle
was built against, written by ``scripts/stamp_data_version.py`` after a
refresh, with each table's own date. Only the two numbers after the branch
count (12.1): the client's build number never reaches the log, and a PTS
log (another branch) compares by the same numbers. A log written by a newer
version than the bundle's says the data is behind before any symptom shows.

The symptoms are counted where the log first names them, a player's
PLAYER_INFO line: the gear's set ids and item ids, and the abilities on the
two bars with the icons their ABILITY_INFO lines named. Counted, per logging
session (a new BEGIN_LOG starts again):

- a set id the bundled set data does not name;
- an armor or weapon item id the bundled weight or type table does not
  know, for an item at champion level or of a set. A new character's
  starting clothes, the Soul-Shriven Shirt (item 35029) and Sandals (35036),
  are in neither UESP table and were the only unknown items in a year of
  split logs (two logs, 2026-08 and -10): plain low-level items are left out
  so they never read as stale data;
- an ability on a bar whose icon the bundle lacks (icons are looked up by
  the stem of the path the log names);
- a set name with no ESO-Hub page in the link map.

Measured over the 378 distinct split logs of January to October 2026
(four game versions, 11.2 to 12.1), every counter was zero with the data of
1 November 2026, so the status line stays empty in normal play.

Two symptoms are not counted. Food, because no test from the log is
reliable: the 47 listed foods seen use 24 icons of their own
(``crafting_meat_001``, ``plate_of_sugarskulls``,
``disastrously_bloody_mara``), and the family test the food script uses as
a hint (icons starting crafting_, store_, event_ or plate_) flagged a quest
disguise, Q3854 Goblin Disguise, as a food on one of the 2,188 PLAYER_INFO
lines with no listed food, while a new food with an icon like the Bloody
Mara's would pass it unseen. The maintainer's script reports that hint
instead (``scripts/check_data_staleness.py``). And monsters' icons: the bundle
carries the player skills' icons and the ``death_recap_`` family, so 24 of
the 617 killing abilities logged on 12.1 read as text in a death recap by
design, not because the data is old.

The engine sends a check when a session begins and whenever a PLAYER_INFO
line names something new, so a session costs one message when nothing is
found. The check is an immutable value the GUI can keep.

### scripts/stamp_data_version.py

*[scripts/stamp_data_version.py:1](../scripts/stamp_data_version.py#L1)*

Write data/version.json: the game version the bundled data was built
against, the date, and each bundled table's own date (issue #173).

The app compares the version with the one every logging session's BEGIN_LOG
line names, and shows a status line when the log is newer
(src/data_staleness.py); the About dialog lists the dates. Run it as the
last step of a data refresh, once the tables are committed or ready to be:

```
    python scripts/stamp_data_version.py --game-version eso.live.12.1
    python scripts/stamp_data_version.py --log "<a log written by the game now>"
    python scripts/stamp_data_version.py            (the newest split log)
```

Without --game-version the version is read from a log's BEGIN_LOG line:
--log names the file (its last session counts), and with neither the newest
split log in the app's split folder (the setting, or --dir) is read. The
date of each table is its own "generated" stamp; the LibSets workbook,
which has none, gives the date it was last saved. --check exits 1 when a
table's date no longer matches data/version.json, so a refreshed table
whose stamp was forgotten is caught (the unit tests run it).

### scripts/check_data_staleness.py

*[scripts/check_data_staleness.py:1](../scripts/check_data_staleness.py#L1)*

Check the bundled game data against a folder of encounter logs, game
version by game version (issue #173). Run it after a game update, before
the data refresh, to see what the update broke; it changes nothing.

```
    python scripts/check_data_staleness.py                (the app's split folder)
    python scripts/check_data_staleness.py --dir D:/esologs/splits --workers 12
    python scripts/check_data_staleness.py --data-version eso.live.12.0   (what if)
```

Two reports, by the game version each logging session's BEGIN_LOG names:

1. **Coverage**: the set ids, armor and weapon item ids, abilities on
   players' bars, killing abilities and set names the logs name, and how
   many of them the bundle does not know (the app's own rules, from
   src/data_staleness.py: a plain low-level item such as a new character's
   Soul-Shriven clothes is left out, and its count shown apart). It also
   says in how many sessions the app's status line would have spoken, with
   the bundle's version or the one --data-version names, and lists the
   food hint: effects with a food-style icon (the prefixes
   scripts/generate_food_buffs.py uses) on a player with no listed food. The
   app does not count food, since that test is only a hint; monsters'
   icons are listed here for the same reason (the bundle carries the player
   skills' and the death_recap_ icons only).
2. **Fires**: every ability id the app depends on (the default tracked
   effects, the penetration and critical damage rules, the build-issue
   rules' ids and sets, class passives and mastery effects, werewolf,
   Bone Goliath and Blood Scion effects (pools.py), companion and
   Fatecarver ids, the cast kinds' ids) and the companions'
   and boss-flag adds' monster ids, with the sessions of each version it
   appeared in (an effect, a hit, a cast, a PLAYER_INFO line, a unit). An id
   that appeared on the previous version and in none of the newest
   version's sessions is flagged: the game may have renumbered it. A flag on
   an id the previous version saw in few sessions is weak; the share says so.

Logs are told apart by a hash of their first 256 KB, so the copies the old
splitter wrote count once: every file is hashed first and only the largest
copy of each is read, so a truncated split never stands in for its complete
copy. The files of a session's later instances open with the definitions
written before them (esolog_tail.LogSplitter), so the hash goes on to their
first ZONE_CHANGED line, which is their own. Zipped splits (``*.log.zip``) are read too. The bars are judged with
the slots the engine builds (a Rampage shown as its morph), so the coverage
is the app's own.

## Bundled data in a frozen build, and the check of every build

### bundle_root

*[src/ability_icons.py:29](../src/ability_icons.py#L29)*

Folder that holds data/: the PyInstaller bundle when frozen, else the repo.

Every bundled table is found through this, never from a module's own
``__file__``, which in a frozen build is the folder above the bundled
data: the skill target table was looked for there and went unread in
every release from 0.15.0 to 0.44.0 (issue #237). self_check reads each
table through the app's loaders in every build CI makes.

### src/self_check.py

*[src/self_check.py:1](../src/self_check.py#L1)*

The bundle's check of its own data (issue #237). With
``ESOLOG_TAIL_SELF_CHECK=1`` in its environment the app reads every table it
bundles, prints a line for each and exits: 0 when every one loaded, 1
naming those that did not. A build also says which picture formats its Qt
reads, and fails on any but its own. CI runs it on every build.

Why it is needed. The app reads its tables (the ability icons, the ESO-Hub
links, the item, food, skill and set tables, the data's game version) from
data/ under ability_icons.bundle_root(), and its changelog (change_history,
issue #290) beside data/: the bundle's own folder,
sys._MEIPASS, in a PyInstaller build, and the repository when run from
source. A loader that cannot read its file returns an empty table, so that
the app still starts and says nothing rather than something wrong, and a
lost table is silent. damage_kinds found the skill target table from its
own ``__file__``, which in a build is the folder above the bundled data
(dist/esolog-gui/data/ for dist/esolog-gui/_internal/data/), so no release
from 0.15.0, which brought the table, to 0.44.0 read it, and a player's
area skill counted as single target until a cast struck two units. The
tests read the repository's data/ and the start-up smoke tests see only
that the app stays up, so neither could notice.

How it works. The GUI entry (esolog_gui.main) reads the variable before
anything else, before the crash log, Qt or the config, and returns run()'s
status. run() reads each table through the function the app itself reads
it with, never a path of its own: a path rebuilt here would prove this
module's path, not the app's. It empties those functions' caches first, so
it reads the files as they are. It prints the folder it read from, one
line per table with what it found, and a verdict. A probe that raises is a
failure named with its error, and the entry prints any other error and
returns 1: a windowed build shows a raised exception in a dialog, which
would hold the CI step until its timeout. An environment variable rather
than an argument: the app takes none, and Qt reads its own from the
command line.

TABLES holds an entry for each JSON table the spec (esolog-tail.spec)
bundles, one for each folder of pictures, the icons and the trials' and
arenas' art, and one for the changelog; a unit test fails when the spec
bundles a table that has none, so a table added later is checked too. CI
runs the check on the Windows and Linux bundles right after PyInstaller,
and in the smoke-macos job on the downloaded app on each macOS
(.github/workflows/build-installers.yml), each time from a folder outside
the checkout, so a path relative to the working directory, which would
find the checkout's data/, cannot pass. The module does not import Qt, so
the tests drive it with sys._MEIPASS pointed at a scratch folder.

The picture formats (issue #390). After the tables, a build asks its Qt
which picture formats it reads and prints them in one more line. They must
be gui.picture_readers.FORMATS, what Qt reads with the three readers a build
keeps (that module says why): a format more is a reader the build should
not hold, a format less a reader it lost, and either fails the check. Qt
is asked first, and not the plugin folder: its answer is what the build
can in fact read, wherever a plugin came from. It answers without an
application object, so no window or display is needed. One plugin a build
leaves out adds no format, the reader of icons from SVG files, so the
folders Qt loads plugins from, the executable's own among them, are listed
as well (gui.picture_readers.plugins_left_in) and a file found there that
a build leaves out fails the check by its name. This module still does not import
Qt: both questions are gui.picture_readers', which imports Qt when asked,
and importing that module imports nothing of Qt. Run from source the line
says it was not checked: a developer's Qt holds every reader.

## What a build holds: its picture readers, and what an update leaves

### src/gui/picture_readers.py

*[src/gui/picture_readers.py:1](../src/gui/picture_readers.py#L1)*

Design: A build holds the picture readers the app uses, and no other.

Qt reads a picture through a reader. PNG, BMP and five older formats are
part of Qt itself; every other format is a plugin in the build's
``imageformats`` folder, and Qt loads whichever plugins it finds there, for
any picture it is given. The app reads four formats: PNG (the ability
icons, the banners it captures), JPEG (the trials' and arenas' art), WebP
(the game's maps in grey, issue #438) and ICO (the windows' icon). So a
build needs three plugins: ``qico``, ``qjpeg`` and ``qwebp``.

What a build held before (issue #390). PyInstaller copies every plugin of
the Qt on the machine that builds, and the ``excludes`` of the spec
(esolog-tail.spec) do not stop it: they name Python modules, and a plugin
is not one. Measured on 2026-12-14 with PySide6 6.12.1 and PyInstaller
6.22.3, on Windows:

- the release build, which CI makes with PySide6-Essentials, held nine
  readers: GIF, ICNS, ICO, JPEG, SVG, TGA, TIFF, WBMP and WebP, and with
  them the icon reader that draws an icon from an SVG file;
- a build on a machine with the whole PySide6 held a tenth, PDF, and with
  it Qt's PDF library (4.6 MB), although the spec excludes
  ``PySide6.QtPdf``.

So what a build could read was decided by the machine that made it, and
was six or seven readers more than the app has a use for. A reader is
code that parses a file; one the app never uses can only ever be given a
file the app did not mean to read.

The rule. ``left_out`` names the plugins a build leaves out: every plugin
of ``imageformats`` but READERS, and the SVG icon reader, by any of the
three systems' spellings of the file. The spec drops them from what
PyInstaller collected. Nothing else is dropped. The libraries the left-out
readers were built on stay where PyInstaller put them, as weight no part
of the build loads: Qt's SVG library (0.6 MB) and, on a machine with the
whole PySide6, its PDF library. A library is loaded only by a plugin or a
module that names it. On Windows no file of the changed bundle names
either (measured, by the names each file of the bundle imports); which
files name them on Linux and macOS was not measured.

The check. FORMATS is what Qt answers when it holds READERS alone: the
seven formats of its own and the plugins' six names (``cur`` and ``ico``;
``jfif``, ``jpeg`` and ``jpg``; ``webp``). A test builds that folder from the
developer's Qt and asks. The built app asks its own Qt the same question
(self_check.picture_formats, on every bundle CI makes, on each system) and
fails on a format more or a format less, so a reader that reaches a build
some other way, or one lost with a later PyInstaller, stops the build. The
formats cannot show the SVG icon reader, which adds none: with it put back
Qt's answer is the same thirteen names (measured on the built app). So the
check also lists the two plugin folders of each place Qt loads from
(``plugins_left_in``) and fails on any file ``left_out`` names. One such
place is the executable's own folder, which Qt adds when the app makes its
application object: the check makes none, so a reader put there would not
show in the formats either (measured: with ``qgif.dll`` in an
``imageformats`` folder beside the executable the formats were the thirteen),
and the folder is listed by its name. On Windows a second thing kept
old readers: the installer copied a new version over the old one and
removed nothing (scripts/check_installer_update.py).

The module is with the windows' code because it is about Qt, and no
window imports it. The spec imports it while it builds and self_check
before anything of Qt is loaded, so it imports nothing of Qt at the top,
as the gui package itself does not, and asks Qt inside the two functions
that need it.

### picture_formats

*[src/self_check.py:231](../src/self_check.py#L231)*

(passed, what was found): whether this build's Qt reads the picture
formats of a build's own readers and no other, and holds no plugin a
build leaves out (see the module). Passed and not asked when run from
source.

### scripts/check_installer_update.py

*[scripts/check_installer_update.py:1](../scripts/check_installer_update.py#L1)*

Install the built Windows installer over an older version, and fail when
an update leaves a file the new version does not ship (issue #390), or when
an update that fails leaves anything but the older version (issue #441).

usage: check_installer_update.py dist/esolog-tail-windows-setup-<version>.exe dist/esolog-gui [--signed]

--signed is for the installer of a release: the uninstaller the installs
leave must then be signed by the publisher, with a time stamp.

Design: An update is one version or the other, and nothing of both.

An installer made by Inno Setup copies its files over the ones in the app's
folder, one by one. That has two faults, and each was found in the app:

- It removes no file that is already there, so a file a later version stops
  shipping stays for good. Measured on 2026-12-14 on the maintainer's
  machine, which has had the app since October: 20 of the program folder's
  2,280 files (40.5 MB) were October's, among them eight Qt libraries and
  six Qt plugins. A leftover is not dead weight only: Qt loads the plugins
  it finds in its folders whichever version put them there.
- When a copy fails or the user cancels, it removes the files it created
  and brings back none that it replaced. The executable, which holds the
  app's Python code, is copied first, so the app was left as the new code
  with the new version of some tables and the old version of the others.
  The app's loaders read a table they cannot find as empty and say
  nothing, so nothing told the player.

What the installer does (installer/esolog-gui.iss, its [Code]). Before it
copies anything, an update moves the old program, whole, into
``{app}\update-before``: the program's folder ``_internal``, where
PyInstaller puts every file but the executable, and the executable. Setup
then copies into an empty place. When the copy is done, a file named
``finished`` is written into ``update-before``, which is renamed to
``update-done1`` and deleted, and every leftover goes with it. When the copy
failed or was cancelled, Setup's own roll-back runs first, and then the old
program is moved back. If Setup was ended before it could do either, the
next Setup moves it back before it starts, unless it is marked finished.

Why it is done this way:

- A rename, not a copy or a delete. Moving a folder takes no time and no
  disk space, and it can be undone. An ``[InstallDelete]`` entry, which was
  tried for issue #390, cannot: an update that then failed left 1 of 2,216
  files. The old and the new program are both on the disk until the copy is
  done, about 150 MB more than before.
- A mark decides, not a delete. While ``update-before`` is there, and not
  marked finished, it holds the program to go back to. The rename after the
  mark can fail, and without it the next Setup would take the finished
  update's old program for one to go back to. Whether the old files can be
  deleted decides nothing, because often they cannot: Windows lets the
  folder of a running program be renamed but not its files deleted. What is
  left then goes with the next update or the uninstall.
- Nothing is deleted before the program it belonged to is no longer wanted.
  Moving the old program back first moves what is in its place out of the
  way, and back again if the old one cannot follow.
- At Setup's step before the copy (ssInstall), the last at which a script
  can stop Setup with nothing changed: an error raised later, as the first
  file is copied, is written to the log and the copy goes on (measured).
  Setup looks for the programs that use the app's files before that step,
  on its Preparing to Install page, but closes them only after it
  (measured: the log's order). That does not matter to a running app: it has no file of its folder open
  (measured: 233 renames of the folder in the 13 seconds of its own check,
  none refused).
- A file of the program that another program does hold open stops the
  update there: after five seconds Setup says so and offers to try again.
  Before, Setup found that file half-way through the copy.
- Only in an update. A first install into a folder that holds something
  else (the wizard warns, and lets the user go on) moves and removes
  nothing. From the first update on, ``_internal`` is taken for the app's
  own, and what else is in it goes with the old version.

What it does not cover. The README beside the executable is Setup's own
last file and is replaced as before. Setup's message about a file it cannot
write offers to skip that file, "not recommended": the new version then
lacks it, where it used to keep the old one. And an update ended by a power
cut leaves an app that does not start until an installer is run again,
where it used to leave a mix that may have started.

This check is what keeps it true. It runs the built installer six times
into a new folder:

1. A first install, into a folder that already holds another program's
   file (FOREIGN). The folder must then be the bundle's files
   (dist/esolog-gui), path for path, and that file. The install is then
   made an older version (make_older): the executable and every table are
   changed by a byte that does not matter to them, so that each later
   comparison can tell which version a file is of. Before that,
2. An update that fails at the last file Setup copies, the README
   (HELD_LAST), after one that was done but could not rename the folder of
   the version before it (finished_but_kept). Setup must leave the
   bundle's version, and nothing of the one before.
3. An update with a file of the program held open (HELD). Setup must give
   up, and every file must be the older version's.
4. An update that fails at its last file, when it has written the whole
   new version. Again every file
   must be the older version's, and the app must pass its own check
   (src/self_check.py), which reads every table and asks Qt which picture
   formats it reads.
5. The same update, over one that was ended half-way (cut_off), with no
   chance to put anything back. Setup must find the older version, go on
   to its last file as in 4, with the same status, and leave the older
   version when it fails there.
6. An update over leftovers. Three files are put where an older version
   might have left them (PLANTED: one beside the program's DLLs, one among
   Qt's picture readers, one in a folder of its own) and one beside the
   executable (KEPT). After it every file must be the bundle's, and no
   other be in the program folder; nothing of the older version may be left
   beside it; the file beside the executable must still be there; and the
   app must pass its own check.

A step that goes wrong stops the check: the comparisons after it would then
say nothing. The leftovers are put there last, because the app's own check
fails while an old picture reader is in its folder, as it should.

With ``--signed`` it then looks at ``unins000.exe``, the uninstaller, with
scripts/check_signatures.ps1. The other files of a release are looked at
before anything is installed, but this one is packed inside the installer and
only an install brings it out. Up to 0.88.0 it had no signature, under an
installer and an app that both had one (measured 2027-01-01; how it gets one:
SignedUninstaller in installer/esolog-gui.iss). It is the last thing looked
at, since every install writes the uninstaller anew. The installers of pull
requests are signed by nobody, so CI gives ``--signed`` for a release's only.

The files held open are no programs or libraries, so Setup's Restart
Manager, which closes whatever holds those, does not look at the check's own
process. The installs are silent and with ``/NOCLOSEAPPLICATIONS`` for the
same reason. So the wizard's pages and the closing of a running app are not
what is tested here: the app closes itself before it starts a downloaded
installer (gui.main_window, _on_update_ready).

CI runs it on the installer of every build, where no version of the app is
installed. The install is a real one under the app's own AppId, and Setup
keeps one install per AppId for an account: on a machine that has the app,
the check would move that install into its scratch folder. Its uninstall
also removes the app's "start when I sign in" value, which a portable copy
may have written with no install on record. So it looks both up first and
refuses to run where it finds either. Afterwards it uninstalls and removes
its folder; when it fails it prints the end of Setup's own logs first. Its
waits for Setup and for the app add up to less than the CI step's, so a
Setup that hangs fails the check here, with its logs and the uninstall,
and not the job. It is stopped together with the process it starts for its
own work, which goes on when only Setup is stopped.

Measured on 2026-12-15 with Inno Setup 6.7.3, on installers compiled from
two versions of the script under another AppId, for two versions of a whole
bundle that differ in 2,042 of its files:

- An update that fails at the last file. With the script of v0.64.0 all
  2,042 files were the new version's and the installer said it had failed.
  With this script every file was the old version's, and the app passed its
  own check.
- An update cancelled at the 201st file left the old version, whole.
- An update whose Setup was killed at about that file left a program that
  does not start. The next Setup made it the new version, whole; one that
  failed as well left the old version, whole.
- This check stops at its second install with the script of v0.64.0 (the
  new executable beside the old program) and passes with this one.

And with a bundle of seven files, for what the folder can be: the folder
named with a slash at its end, with forward slashes, in another case, by its
short name or through ``..``; read-only files; a link in the program folder
to another folder, whose files are left alone; the program folder itself a
link, which becomes a real folder while what it pointed at stays; Setup
ended at each point between two renames; a program that runs from the
folder all the while, which neither stops the update nor the way back; an
update marked finished whose folder was not renamed, which the next Setup
moves out of the way and does not go back to; and a file of the program set
aside held open while Setup would move it back, which stops Setup with the
copy it had made back in its place and nothing deleted.

### scripts/check_installer_cases.py

*[scripts/check_installer_cases.py:1](../scripts/check_installer_cases.py#L1)*

Run the installer's script on the folders an update can meet, with a
small installer built from it under another AppId, and fail when one is
left as anything but one version, whole (issue #442).

usage: check_installer_cases.py [ISCC.exe] [-k WORDS]

-k runs only the cases whose names hold WORDS.

Design: The cases of an update that the check of the built installer does
not reach.

scripts/check_installer_update.py runs the installer CI builds, under the
app's own AppId and against the whole bundle, six times. That is the proof
that the installer CI ships does what it should, but six installs of a
bundle of 2,600 files take a few minutes, and some cases cannot be made
with it at all: a program left running from the folder, Setup killed or
cancelled half-way, the folder a link. Those were tried by hand when
issue #441 was fixed, and nothing ran them again when the script changed.

This check runs them. It compiles a variant of installer/esolog-gui.iss
(variant_script): its [Code] and its [Files] as they are, but under another
AppId and name, with no shortcuts, tasks, registry entries or launch, no
compression, and with two bundles it writes itself in place of the app's
(write_bundles). The two versions differ in every file but the
executable's size, each has a file the other lacks, and both carry a copy
of Windows' ping.exe, a program that can be left running from the folder.
A few hundred files of filler make a copy last long enough to be stopped
half-way. Each case installs into a new scratch folder and compares what
is there with each version (which_version); the uninstall and the folder
are removed afterwards whatever happened.

Because the AppId is not the app's, the check runs on a machine where the
app is installed, and leaves it as it was: it refuses to start when an
install under its own AppId is already there, which would be a run of it
that did not end.

The cases, each a function of this module whose name starts with case_:

- the folder named another way: with a slash at its end, with forward
  slashes, in another case, by its short name, and through ``..``;
- a link in the program's folder to a folder elsewhere, whose files must be
  left alone; and the program's folder itself a link;
- read-only files in the old program, in an update that works and in one
  that fails;
- a program running from the folder through an update, a second update,
  and a third once it has ended;
- a file of the program set aside held open while Setup would move it
  back, after an update that was cut off, and while Setup would move an
  update marked finished out of the way: Setup must stop with nothing
  deleted;
- a first install beside a folder named like the ones an update leaves;
- Setup killed in the copy, then run again so that it works, or so that it
  fails;
- Setup cancelled in the copy, by its window and its question, as a player
  would.

A Setup that does not end is stopped with the process it starts for its
work (check_installer_update.run_setup), which a timeout of its own would
leave running.

The whole run fits in its CI step. On this machine, under heavy load from
other work, the 17 cases took about 13 minutes. No case starts once
BUDGET_SECONDS have passed, and no Setup is given longer than what is left
of them, so a slow runner or a Setup that hangs ends the run with the
cases not run named, not with the step killed and nothing printed. What
can still run past the budget is TAIL_SECONDS at most: one Setup stopped,
a cancelled one waited on, the running program's end, a link made and the
uninstall.

Setup's command line is written by hand (Cases.install), not by
subprocess, which doubles a backslash before a closing quote: Inno reads
backslashes as they are, so a folder with a slash at its end would reach
Setup with two.

## Solo dungeons: the run's Misfortunes

### src/misfortunes.py

*[src/misfortunes.py:1](../src/misfortunes.py#L1)*

The Misfortunes a solo dungeon run was started with (engine side, no Qt).
Issue #70.

The solo dungeons of October 2026 (pen_crit.SOLO_DUNGEON_ZONES: March of
Sacrifices 1592, Moon Hunter Keep 1593) let the player pick Misfortunes at
the door, each one making the run harder. The log writes each picked
Misfortune as a DEBUFF on the player, gained at the door and never faded,
and every PLAYER_INFO line of the run lists its id among the player's
long-term effects (the 2026-10-26 solo Moon Hunter Keep run: six lines, six
hits for each of the three), so the logging player's long_term_effects at
BEGIN_COMBAT, the list the food rule and the passives already read, carry
them at every pull and no new parsing is needed.

Known ids: Warm Welcome 269749, Revoke of Respite 269803 and Alleviating
Assault 269792 from that run; Weary Submission 269799 and Pulled Punches
269804 from the 2026-10-25 solo March of Sacrifices run, which picked those
two and Warm Welcome (each of its PLAYER_INFO lines lists all three). The
texts are the game's own descriptions (the client's en.lang, table
132143172 by ability id), shortened; where the game leaves the figure to a
placeholder, the figure is the hyperioxes.com guide's (Revoke of Respite's
50%), the log's (Alleviating Assault's heals: 5,100 on trash, 8,160 on a
boss) or left out (Weary Submission's). Every ABILITY_INFO icon of these
effects starts with ``debuff_solodungeon_`` (``..._monster_warmwelcome``,
``..._player_pulledpunches``, ``..._player_wearywarriorssubmission``), so a
long-term effect whose icon stem starts with that is named by its logged
name, with no text, until its id goes in the table.

The engine stores them on the fight entry (entry.misfortunes, a list of
[name, text]), in the table's order whatever order the log lists them in
(it differed between pulls of one run): None outside a solo dungeon, so the
fight pane shows nothing there and an entry built before this renders as
before; [] in a solo dungeon run without Misfortunes, which the pane shows
as ``Misfortunes: none``.

## Penetration and critical damage: the spreadsheet from the log

### src/pen_crit.py

*[src/pen_crit.py:1](../src/pen_crit.py#L1)*

Penetration and critical damage: where each player's and the group's come
from, against the caps (issue #37). Engine side, no Qt.

Design. Two stats decide how much of a hit reaches a trial boss: Offensive
Penetration, which cancels the target's resistance (18,200 on the bosses
and mobs of dungeons, trials and arenas, 9,100 overland; a point past the
cap does nothing), and Critical Damage, 50% to begin with and capped at
125% (155% with the Nightblade mastery Above and Beyond). Raid leads check
both with a spreadsheet of checkboxes (LunaCairu's PenCrit Calc, and the
calculators at hyperioxes.com that skinnycheeks.gg recommends): every
source has a fixed value and they add up. This module does the sum from
the log, in two parts.

The player's own part is read from PLAYER_INFO: the passives in the
long-term list by id (Concentration 939 per light piece, Dexterity 2% per
medium piece, Hemorrhage 10%, Piercing Spear 12%, Fated Fortune 12%,
Advanced Species 5% per Animal Companions ability on the bar, Splintered
Secrets 1,240 per Herald of the Tome ability, Dismember 3,271, Feline
Ambush 12%, Hunter's Eye 950, Twin Blade and Blunt 6% per axe and 1,487
per mace, Heavy Weapons 12% for a battle axe and 2,974 for a maul, Blessing
at the Peak 10%, Above and Beyond 25%; every value is the game's own text
on UESP's skill tree, and a lower rank's id carries that rank's value), the
mundus boon with the Divines pieces that scale it (the Lover 2,744 and the
Shadow 11%, each piece of gold Divines adding 9.085%, rounded down as the
spreadsheet rounds), the sets at their worn piece counts
(data/sets/offense.json, generated from UESP's set texts by
scripts/generate_set_offense.py: "Adds 1487 Offensive Penetration",
Velothi's 1,650, Order's Wrath's 8%, Malacath's -50%), a Sharpened weapon,
and the weapon kinds and armor weights from the bundled item tables. A
value that depends on the bar (weapons, slotted abilities, set pieces with
a two-handed weapon) is kept per bar, so a total reads "14,095 / 11,121"
when the bars differ. Oakensoul Ring forbids swapping weapons, so its
wearer has the values of the one bar they use, in both places of each pair
(issue #585; build_issues has the bar, from the casts). In 444 split logs
of 2026, 12 of the 278 players with the ring, each counted once for each
log, played on the back bar; the front bar's values, which every reader
took before, made their effective penetration 584 to 1,638 too high in 32
fights and 335 to 3,720 too low in 17. The Crushing glyphs of ring wearers
bear the bar out: one on the bar in use put Crusher on an enemy in all 43
fights with such a glyph, one on the other bar in none of 23. So what a
wearer puts on an enemy is read from the bar in use too (the engine's
_gear_behind_effects), though none of them had a glyph on both. A
conditional bonus (Sul-Xan's 12% after a soul, Stuhn's 5,312 against Off
Balance, Dismember's 3,271 while a Grave Lord ability is active) is listed
with its condition and never added. A set that gives a buff at all times
(Medusa's or Velothi's Minor Force) is credited with that buff for the
whole fight: the game writes neither a GAINED line nor a PLAYER_INFO entry
for a mythic's permanent buff (four trial logs: Velothi's aura 193447 on
917 PLAYER_INFO rows, Minor Force 61746 on none), so measuring it would
read the other Minor Force sources alone. A set that gives a buff under a
condition (Tzogvin's at ten stacks) is named as a possible source, and the
buff measured like any other.

The group's part is what was on the target and on the player during the
fight, valued as Combat Metrics values the same debuffs (its StatDebuffs
table in CombatMetrics.lua): Major Breach 5,948, Minor Breach 2,974,
Crusher 2,108 (1,622 for the gold glyph, times 1.3 Infused, times 1.45
Torug's Pact, read from the caster's weapon), Roar of Alkosh 6,000, Crimson
Oath's Rive 3,541, Runic Sunder 2,200, Crystal Weapon 1,000, Tremorscale
2,640; Minor Brittle 10%, Major Brittle 20%, each Elemental Weakness 5%;
Major Force 20%, Minor Force 10%, Lucent Echoes 11%, Fated Fortune's 7 s
proc 12%; and Exploitation, 2,974 penetration on the player (below).
Combat Metrics adds those to the player's stat at every hit and
buckets the damage by the result, then shows the damage-weighted average
with each hit capped, the maximum, and the share of damage dealt over the
cap. The log has every hit with its time and target and every effect's
span on every unit, so the same is done here per second: for each second
and each target hit, the debuffs on that target (a fraction of the second
counts as that fraction) and the buffs on the player, times the damage
dealt that second, kept as a histogram of (penetration value, status
effects on the target, damage), so a reader can add any static part and
any cap and get the capped average (the effective figure) and the share
over the cap. In a fight with a boss only the bosses are measured; in a
trash fight every hostile hit.

A Lucent Echoes wearer has none of its 11%, though the log writes the buff on
them too, as their own copy (issue #695): the five pieces give it to group
members who do not wear the set. A hit's critical damage was compared with
its other hits', for each player, ability and target with both while the buff
was on the player and while it was not, over all fights of the split logs:
with the buff over without, players not wearing the set read 1.066 (95% 1.064
to 1.067, 44,539 pairs in 241 logs), about what 11 points give, and wearers
1.006 (0.997 to 1.020, 226 pairs in 31 logs). So a wearer has none of it,
whoever cast the copy. Who is one, the player's gear decides where the log
gives it (five pieces on either bar), and where it gives none, a copy of their
own on them. An own copy does not decide against the gear: of the 1,138 GAINED
lines of one with gear known, 1,096 were of a player who wears the set at some
time in that log, but the other 42 were of 24 players in 22 logs whose gear
lines never show a piece of it, 41 of them in a log where somebody else wears
it. Another's copy was on a player not wearing the set 91,123 times and on a
wearer 50. A wearer whose fifth piece is on one bar only counts as one on
both: on the other they could only have a second wearer's copy. The gear is
the player's record's (build_of), which they keep when their unit id goes to a
monster.

Not in the log, and the reason the renderer adds "assumed" rows from the
Settings rather than this module: the Champion Point stars that only change
a stat. Four trial logs (2,292 PLAYER_INFO rows) never list Piercing (700
penetration), Fighting Finesse (8%), Deadly Aim or Master-at-Arms, and show
Backstabber (10% while flanking) only as 35 self-applied GAINED lines;
stars that are effects (Exploiter, Bulwark, Reaving Blows) are listed, so
the game simply has no effect for a stat star. Force of Nature (660
penetration per unique status effect on the target in Combat Metrics'
table, the star it calls wrathCP) is the same, but the status effects on
the target are logged (9,522 GAINED lines in one Sunspire log), so when the
reader assumes the star its value is the measured count of effects times
660. The Settings toggles only change the rendering, so a change needs no
engine restart and a fight entry holds nothing but what the log said.

What else the survey showed: Divines is the trait on 13,620 armor pieces
and no weapon of 2,292 builds is Sharpened; every Crusher glyph (302
weapons) is gold at CP 160; Fated Fortune's proc fired 2,374 times, so its
real uptime is measured, not assumed; the trial dummy applies the trial's
own debuffs to itself (Crusher 120007, Alkosh 120018, Breach 120010 and
120019, Minor Brittle, Elemental Catalyst), which is how a parse at a
dummy is known to be against 18,200 resistance in a house zone whose
difficulty reads NONE. It applies them once, as it spawns, and keeps them,
so a session begun after the spawn has no line for them and the log alone
would read the player's own penetration against an overland cap; a fight
against a unit named "Target Iron Atronach, Trial" therefore credits them
for the whole fight (TRIAL_DUMMY_DEBUFFS), as Combat Metrics reads them
from the game at the pull. Checked against a Combat Metrics report of a
25 s parse (2026-10-24): own penetration 3,126 (one light piece, Aerie's
Cry's two pieces, Piercing) plus the dummy's 17,030 is its maximum of
20,156 exactly, damage and dps agreed within 0.5%, and the ability table
row for row.

Solo dungeons and the Armour row (issue #55). The solo dungeons of October
2026 are the group dungeons' layouts and bosses at a zone id of their own,
with the dungeon's name and difficulty NONE on the ZONE_CHANGED line (the
solo March of Sacrifices is zone 1592, the group dungeon 1055, logged on
2026-10-25 and 2026-09-22; the solo Moon Hunter Keep is 1593, the group
dungeon 1052, logged on 2026-10-26 and 2026-06-11); nothing else in the log
says solo. The Misfortunes picked at the door were absent from the March of
Sacrifices log and present in the Moon Hunter Keep one: each is a DEBUFF the
player carries from the door to the end (Warm Welcome 269749, Revoke of
Respite 269803, Alleviating Assault 269792), every enemy spawns with a
"Misfortune Level Three" BUFF (267457 and 267460 on trash, 272449 and 272450
on the boss), and Alleviating Assault works as a HEAL event from the player
to the enemy hit, 5,100 on trash and 8,160 on a boss at most every 3 s, so
the player's heal events include heals on hostile units. None of the three
touches armour (double enemy damage, half the healing received, the heal),
so the figures here hold under any Misfortune; the boss's logged health,
2,157,795 for Jailer Melitus, is the guide's figure for three Misfortunes,
which is why the guide's armour figures are trusted. The solo bosses have
monster ids of their own (Jailer Melitus 132991, where the group dungeon's
bosses are 83219 to 83223), so a per-boss table could not reuse the group
ids. Read by difficulty alone a solo dungeon is overland, 9,100, so
SOLO_DUNGEON_ZONES names the ids and zone_kind reads it first; the figures
are the hyperioxes.com Moon Hunter Keep guide's: trash 18,200 like any
instance, bosses 27,300, the final boss 36,400, and the game's cap of 25,000
on an enemy's armour, above which penetration changes nothing until the
debuffs bring the armour under. Every boss is taken at 27,300 (the
maintainer's choice, 2026-10-26); the labels say the final boss has more.
The buff timeline's Armour row (armour_row) draws the target's armour less
the group's armour debuffs on it, second by second, from a series
fight_fields keeps on the target the group damaged most: spans of equal
debuff sum and names, the sum rather than the remainder so the Settings' cap
override can restate the estimate. The remainder is averaged over time for
the label, where the build window's effective figures weigh each second by
the damage dealt; the two are different questions (how long the armour was
down, and how much of the damage met it down).

The row's window (issue #64). A fight runs from BEGIN_COMBAT to
END_COMBAT, and the target the row follows need not be there for all of
it: the combat that ends at Xoryn starts at the Defense Prisms and runs
through Baron Rize and the gauntlet, and over 33 Lucent Citadel logs
Xoryn was added a median 435 s into a median 549 s fight; Nahviintaas
lands as a new unit id each time and is hit for about 20 s per landing;
a trash pack's mob lives for a third of its fight. Drawn over the whole
fight the row stood full for the time before the boss, the label read
14,500 to 16,000 left on Xoryn pulls and the click said 77 to 83% without
a debuff, when over the time the group was hitting him it was 2,565 to
5,978 and 0 to 1%. So the row is measured over the seconds the group
damaged its target (the hits the engine buckets per target per second,
effect_rules.hit_window), a gap of up to HIT_GAP_S seconds between hits
bridged and a longer one left blank (a dragon in the air), and nothing is
drawn before the first hit or after the last; the label's average, the lowest
point and the no-debuff share are over the drawn time, the click summary
names the window, and the damage-weighted figure (weighted_pen) sits
beside it so the row and the build window can be seen to agree. A boss in
several unit ids shares the row: every boss-flagged unit of the row
target's name, each second read on the one hit hardest that second
(_armour_series). Among a pack's equal-damage mobs (each takes its
health) the row follows the one hit over the longest window, then the
first hit (_row_target), where the largest unit id, the last spawned, was
taken before. The boss rows above it, and the debuffs on the Pen and crit
tab, are measured the same way since issue #422 (effect_rules), but over the
hits on every boss of the fight, where this row follows one. The engine's
boss_window was no window for the row while the Prisms and the Baron carried
the game's boss flag into the fight's bosses; since issue #67 they are adds
(boss_units), so the row's target on a Xoryn pull is Xoryn alone either way.

The pack reading (issue #66). Windowed to its target, the row left the
first seven minutes of a Xoryn pull blank, where the group hit 245 to 279
units and the armour debuffs on them mattered as much, and on a trash
fight it followed one mob of a pack of twenty. The question the row could
not answer was what armour the group's damage was going into, second by
second, whatever it was hitting. So fight_fields now keeps the armour
debuffs' coverage on every hostile the group hit, not only the bosses (the
crit debuffs, the status effects, the debuff rows and the histograms stay
the targets'), and _pack_series reads each second on the hostile hit
hardest that second, ties to a boss among them, then to the unit read the
second before so a pack of equals does not flicker, then to the lowest
unit id; a gap of up to HIT_GAP_S seconds carries the last unit's
reading, as the boss row bridges its own, except across the boss row's
own time. In a boss fight the reading
fills the row outside the boss's window, drawn paler so the two are told
apart, the hover naming the unit of the moment and the label keeping the
boss's figure (the pack reading is lower, since adds carry fewer debuffs
for less time, and a second spent on an add while the boss stands
debuffed reads on the add: a different question, not a better answer to
the boss's); in a fight without a boss it is the row, and the label is its
average. The estimate is held at one value per row (a solo dungeon's boss
at 27,300 against its trash at 18,200 would otherwise change the bar's
scale mid-row), and an interval read on a unit whose armour differs
carries that figure for the hover. From the #64 replays: a Xoryn pull
read this way averages 3,200 to 6,200 left with 7 to 15% of the damaged
seconds undebuffed over 130 to 210 switches of unit, Xoryn himself the
hardest-hit unit in 19 to 25% of them; a trash fight 2,700 to 10,400 left
where the one-mob row read 10,317 to 16,800; a clean boss fight's pack
seconds are few and read lower than the boss (Count Ryelaz 1,053 against
6,348).

Exploitation (issue #366), the one buff on a player that gives penetration.
Since game version 12.1 a Dark Magic skill cast by a player with the
passive gives the whole group 2,974 Offensive Penetration, for 10 s at its
first rank (buff 62319) and 20 s at its second (62320); both ids, and two
casters' copies, are one buff here and count once. Two things can be taken for it. The passive has
the buff's name (31389 and 45181) and stands on the Sorcerer alone whether
or not a skill was cast, so the rule is by id. And up to 12.0 the same two
ids were Minor Prophecy, critical chance: in 435 logs of 11.2 to 12.1 the
log's ABILITY_INFO lines name them Minor Prophecy in every log up to 12.0
that has them (82) and Exploitation in every one of 12.1 (61), so
fight_fields asks the game version on the log's first line (BUFF_SINCE).
The version rather than the name, because the name's line comes when the
game first meets the ability and the version is known before any fight.

It counts in the player's own figures over the seconds they had it, under
the same cap as the rest, and not in the Armour row or the group's
histogram: those are the target's armour, the same for everyone who hits
it, and this stands on the attackers. One group's members differ in it: in
202 boss fights of groups of five or more that had it (42 logs) the best
and the worst covered member were a median 21 points of uptime apart. In
those fights counting it raised the effective penetration of a player who
dealt damage by a median of 576 and a mean of 1,086, and by nothing for
16%, whom the debuffs had already brought to the cap; in 28 boss fights of
smaller groups (7 logs), with fewer debuffs, by a median of 2,819.

The log writes the buff's end, so its time comes from the log and not from
its 20 s. A late or missing end line leaves it standing until the buff next
ends on that player or they leave (effect_rules), and its uptime reads
high. That is rare: against a count that never lets it outlast its
duration, 2 of 4,424 readings (a player in a fight, 53 veteran logs) were
off by more than a point, both high, the larger by 10.

The hits at a fight's edges (issue #528). A fight runs from the logging
player's BEGIN_COMBAT to their END_COMBAT, and its damage does not: the
group's first hits can land before the one and it can fight on after the
other (waiting_hits). The effects were read from the fight's start to its
end, so those hits read as having none but the permanent ones. Now they are
read from the first hit counted to the last (_reach). The uptimes are shares
of the fight's time as before, and an effect that was up beside such hits
alone has a row at 0% with its share of the damage.

The same cut was in the seconds the fight or a target was there for a part
of. Damage is kept per log second, and an effect up for all of a fight's
last 300 ms counted as up for 30% of the hits in that second. So a second
is measured over the part of it the fight has, and on a target over the
part the target was there for (_there): its debuffs end as it dies, and no
hit on it lands later. That matters most in a pack, where every mob has
such a second. A death is no end when hits on the unit follow it: Lucent
Citadel's skeletons are raised again under the same unit id, half and more
of the damage on them after the first death, and read to that death alone a
76 s pull had 7,459 penetration instead of 9,371.

Measured on 34 logs of 2026 (1,066 fights) against each hit with the
effects up at its own millisecond, by how far a fight's average was off,
before and now: 339 and 146 penetration, 1.03 and 0.54 critical damage; in
the 260 fights of 30 s or more 183 and 65, 0.38 and 0.16; in the 13 with
hits after the end 1,338 and 98, 3.03 and 0.26 (a 59 s Yokeda Kai fight
read 11,580 penetration, and reads 15,904 of 15,911). Without the targets'
own part seconds it would be 259 and 0.71 over them all. No uptime moved.
What is left is the log second itself: an effect that begins or ends inside
one counts for its share of it, not for the hits that landed under it, which
shows in fights of a few seconds. And a buff known only from the PLAYER_INFO
line at combat start (EffectTracker.seed) begins there, so a hit before the
line has none of it.

The Crit damage row (issue #427). Critical damage is one pool: in veteran
trials the buff study found that what a group adds to it gives a boss 9 to
11% more damage taken together, about what Major Breach gives, while no
single effect of it gives more than 2.3%, and every point past a player's
cap is lost. So the timeline has one row for the sum, as the Armour row is
one for the armour debuffs: the points the group added each second to the
hits landing in it (_crit_series), Major Force, Minor Force and Lucent
Echoes on the players who dealt them and the Brittles and Elemental
Catalyst on their target.

A buff can be on some players and not on others, and the rows of the single
buffs say how long it was on anyone. On one Yokeda Kai kill Major Force and
Lucent Echoes both read 100% there and gave 10.4 of their 20 points and 5.5
of their 11, by the damage they were on. So a second is weighed by the
damage dealt in it, each player's buffs by theirs and each target's debuffs
by what it took, which is how the Pen and crit tab weighs it, and what the
sources gave adds up to the row's own damage-weighted figure. A plain mean
over the players who dealt damage was measured beside it, and differs by a
median of 3.3 points and at most 9.2 (66 veteran trial boss fights of 30 s
or more, 16 of 34 logs of 2026). The label averages the seconds over time,
as the Armour row's does, which was a median of 1.9 points under the
damage-weighted figure and at most 14.4: groups hit hardest while their
buffs are up.

The row covers the time the group was hitting a boss, as the boss rows do
(issue #422), or in a fight without one whatever it hit; the rest is blank,
since the debuffs on the adds are not kept in a boss fight. A full bar is
75 points, the way from the 50% every character has to the 125% cap; the
fullest second of those fights had 71. All of it at once with Elemental
Catalyst's three weaknesses is 86, which fills the bar and is written out
in the hover. A solo fight has no row: in 118 of them the figure was a
median of 10 exactly, the player's own Minor Force, and there is no group
to ask about.

What is a player's own is not in the row: their passives, the mundus stone,
their sets, Fated Fortune's proc, and the Nightblade mastery Above and
Beyond, which gives 25% to its holder alone. (Hemorrhage gives a group Minor
Savagery, which is critical chance.) It is in the share of the damage dealt
at the cap, crit_row's 'at_cap_pct', where each player is held against
their own: Above and Beyond raises its holder's to 155%, 26 of the 37 of
those fights in game version 12.1 had a holder, and they dealt a median of
21% of the damage. That share was a median of 11%, and up to 81%.

### scripts/generate_set_offense.py

*[scripts/generate_set_offense.py:1](../scripts/generate_set_offense.py#L1)*

Generate data/sets/offense.json: what each gear set does for penetration and
critical damage, by the set id the encounter log writes, for the build
window's Penetration and Critical damage sections (pen_crit.py, issue #37).

The log gives an equipped item's set id and nothing about the set's bonuses.
UESP's set summary lists every set with its bonus texts, one request (714
sets, 0.8 MB); the texts are the game's own. This script keeps, per set and
per piece count, the lines that matter here:

- a flat Offensive Penetration line ("(2 items) Adds 34-1487 Offensive
  Penetration": the second figure is the value at CP 160), kept as 'pen';
- a flat Critical Damage line ("(5 items) Increases your Critical Damage and
  Critical Healing by 8%"), kept as 'crit' (Malacath's "decreases ... by 50%"
  as -50); a sentence after it that doubles or adds to the bonus under a
  condition is kept as 'note';
- a buff the wearer always has ("Gain Minor Force at all times", Oakensoul's
  list), kept under 'gives': the game writes no GAINED line and no PLAYER_INFO
  entry for such a buff (four trial logs: Velothi's aura 193447 is listed on
  917 rows, Minor Force 61746 on none), so the wearer is credited with it for
  the whole fight; a buff the wearer gets under a condition ("After dealing
  direct damage, you gain Minor Force", Tzogvin's at ten stacks) is kept
  under 'gives_when' with the text as 'when', named but measured from the
  log like any other buff;
- a conditional bonus to the wearer ("When you deal damage to an enemy who is
  Off Balance, your Offensive Penetration is increased by 123-5312 for 10
  seconds"), kept as 'pen_up_to' or 'crit_up_to' with the text as 'when',
  shown but never added to a total;
- a debuff or group buff the set puts on others (Roar of Alkosh, Crimson
  Oath's Rive and Tremorscale reducing Armor or Resistance, Night Mother's
  Gaze's Major Breach, Nunatak's Major Brittle, Elemental Catalyst's
  weaknesses, Lucent Echoes, Saxhleel Champion's Major Force), kept under
  'provides' so a group row can name the wearer's set as its source.

Of the 714 sets on the Update 51 export, 65 carry a flat 1487 line, seven
arena weapons 1190, Spriggan's Thorns and Spinner's Garments 3460; 72 sets
mention Offensive Penetration and 52 Critical Damage in some form. The
texts are classified by sentence: a first sentence that is nothing but
"Adds N Offensive Penetration" or "Increases your Critical Damage ... by N%"
is flat; a sentence that opens with a condition (When, While, After,
Whenever, Dealing, Touching, On, If, Each, Every) is conditional. A set the
export does not describe, or a bonus worded in a way this script does not
read, is simply absent: the section then shows nothing for it.

The same reply also gives data/sets/bonuses_en.json (issue #79): every set's
bonus lines as the game words them, by set id, for a set's description in the
app. The game's client files do not hold this text (the client assembles a
set's tooltip from server data at run time), so UESP's copy, which its
uespLog addon reads from the game, is the source; it is bundled so nothing
is asked of UESP at run time, and it carries UESP's CC-BY-SA 2.5 attribution
like this file. Each line keeps its piece count, whether it is a perfected
bonus ("(2 perfected items)"), and its text with runs of spaces closed up;
the figures stay as written ("Adds 15-657 Critical Chance": the second value
is the one at Champion Point 160). Set names in it are UESP's; the app names
a set from its own table by id.

Run after an ESO update that adds or changes sets (one request to UESP; UESP
asks heavy users to go lightly, so do not loop it):
    python scripts/generate_set_offense.py
or from a reply already on disk, such as the one the esobuild export keeps:
    python scripts/generate_set_offense.py --from build/esobuild-assets/sources/set_summary.json

### _pen_crit_html

*[src/gui/build_render.py:792](../src/gui/build_render.py#L792)*

The Penetration and Critical damage sections (pen_crit): the player's
own rows and the assumed Champion Point rows, the fight's debuffs on
the boss (uptime, value, casters) and the buffs on the player, then the
totals: own, with every buff and debuff at full uptime, and effective
(each second of the player's damage capped, as Combat Metrics caps
each hit), against the cap. The effective line is the conclusion, so it
sits in a framed row of its own with a 3 px bar at its left edge
(issue #143): a box rather than an underline, because the app's one
underline is the hover cue on a clickable name or figure; a table
cell rather than a <p>, because Qt rich text draws borders on cells
only; the frame is the build card's hairline, and the bar in the muted
colour gives the cue the contrast a hairline lacks (about 6:1 against
the page in either theme), so it is seen without colour vision. The
muted 'no damage measured' line stays in the plain row: a frame round
an absence would draw the eye to nothing.

*bars* has each section's bar against the cap (gui.cap_bar.cap_bars,
issue #367), drawn under the section's head. Each buff and debuff says
both how long it was up (a buff over the whole fight, a debuff on the
boss over the time the group was hitting it, issue #422) and how much of
this player's damage landed under it, since the bar is as long as the
second makes it and the two can be far apart (pen_crit._source_average).

## Credited DPS: what tanks and healers add to the others' hits

### src/credit.py

*[src/credit.py:1](../src/credit.py#L1)*

Credited DPS: what each tank's and healer's sets and skills added to the
others' hits on the bosses (issues #572 and #576). Engine side, no Qt.

Design. A tank with Major Breach, Crusher and Lucent Echoes up makes every
hit of the group larger, and their own DPS shows none of it. After a boss
fight this module splits the group's damage on the bosses into what each
player's hits would have been without the others' buffs (*own*) and what
each buff and debuff added to the hits of others (*credit*, given to who
brought it). A player's credited DPS is their own hits plus their credit.
Over the whole group the two add up to the damage dealt: nothing counts
twice and nothing is left over. For now only the players the app shows as
tanks and healers get a record (CREDITED_ROLES), but the sum works out
everybody's.

Two figures stand beside each other for each source, since they answer two
questions. Credit is the source's part of what all the buffs added
together. *Loss* is how much less the others would have dealt without this
one thing, all else as it was. Losses do not add up. Of two players with
Major Breach on the boss neither is a loss, since the other's is still
there, and a debuff that comes on top of armour already gone has some
credit and little loss.

The formula is the one in docs/reference/damage-and-mitigation.md: what is
left of the target's armour, the critical damage up to the player's cap,
the damage taken, and a factor for each buff to the damage done or to weapon
and spell damage. A hit's gain is shared by four rules:

1. What a player brings to their own hits is theirs, whoever else has it up.
2. The rest is split by the size of each effect: between the parts of the
   formula by the logarithm of their factors, so that two effects of the same
   factor get the same whatever the order they are thought of in, and inside
   armour, critical damage and damage taken by points.
3. Where armour or critical damage runs out, or damage taken adds up, the
   player's own points go first, then the tanks' and healers', then the
   damage dealers'. Where a tank or healer and a damage dealer have the same
   debuff up it is the tank's or healer's, since bringing it is their part
   of the group's work.
4. The game keeps one copy of many debuffs, the newest. So a damage dealer
   whose skill puts Major Breach on the boss again and again takes the place
   of the tank's. A tank's or healer's copy that somebody else's replaced
   keeps its credit for as long as it would have run (credit_table.
   running_ms from its last application), on the hits where some copy of the
   effect does stand. Two tanks or healers with one effect share it evenly.
   Crusher alone is worth more from one player than from another, by their
   glyph. Of two tanks' or healers' the stronger takes all (issue #640), but
   no log had two up: a Crusher keeps its place until its 5 seconds are over,
   whoever else has the glyph. In some 3,900 changes from one caster to
   another on 200 veteran logs, no copy ended early as the next one began,
   the stronger glyph's no more than the weaker's. So none counts as
   replaced: its id runs 5.1 seconds by the game's data, and the tenth over
   would give the old one a second of the next one's. Beside a stronger one
   that is not a tank's or healer's, such as a Trial dummy's own, theirs has
   what their glyph takes off, and the other the rest.

Whose a copy is and what it came from (standing): a pet's copy is its
owner's. A companion's is nobody's, because its damage has a row of its own,
and neither is one of a caster the log does not name; such copies still
fill up armour and the rest. The source is told by the copy's id where one
set or skill alone writes it, then by the cast that applied it, then by an
id beside it that only names, then by what its caster had the effect from
most in the fight. Only a copy with none of these goes by the effect's
name. Where a player has one buff from two things at once, as from Saxhleel
Champion and the Aggressive Horn that set it off, each has it for as long as
its own id runs, and they share the time both do.

Some of a player's own buffs have no line. What a set gives its wearer at all
times is in a table (AT_ALL_TIMES). What a player had before the log or the
fight began is in the PLAYER_INFO line, which names no caster: an id that
only its holder ever puts on is theirs (OWN_ONLY), and Lucent Echoes is of
who wears the set. Read as nobody's, a tank's Igneous Weapons had two to nine
times the credit in the four fights of one log, for hits of players with
Inspired Scholarship. A Trial dummy's own debuffs are nobody's. A wearer of
Lucent Echoes gets nothing from it, whoever cast the copy, so none stands on
them (pen_crit.NOT_FOR_WEARERS, issue #695).

What is taken as it comes on average, because the log or the finished fight
does not have it hit by hit:

- time goes by the log's seconds, as the damage on each target does. A copy
  counts in the seconds whose middle it covers, and one that ended with the
  boss's death to the end of that second, since every hit in it came before;
- a copy goes by its last application. Of a status effect that a skill and
  something else keep up in turn the whole goes to the last: 4% of the time
  of Concussed, 1% of Chilled. That moves credit between two rows of one
  player, and the player's own is right;
- a player's share of critical damage over the fight stands for each second;
- the factors are the study's (credit_table), one for all players, and Touch
  of Z'en is worth 4.3 points, or 2.0 in a group of two to four;
- a player's own penetration and critical damage are the Pen and crit tab's
  for the front bar, or under Oakensoul Ring the bar in use (issue #585),
  with the default stars. What a reader picks in Settings does not change
  the credit;
- a player's Crusher is the strongest glyph on their weapons, as in the Pen
  and crit tab (pen_crit.crusher_weapons), and an Infused one without Torug's
  Pact, 2,108, where the log does not have their build or shows no such
  glyph in it.

Measured against a study that did the same hit by hit, with factors that
follow each player's own buffs: 143 veteran boss fights of 22 split logs,
versions 11.2 to 12.1. In the 113 trial fights the credit of a tank or
healer who added over 1% (415 of them in all) is off by 3.5% of itself in the
middle case and by 13.0% in one of ten; in the 93 where both also saw the
same roles by 3.3% and 10.5%. With the table's values before issue #640 the
113 were off by 4.8% and 15.9%, and mostly too high. Without rule 4's running
times a trial version of this sum, with those values too, was off by 6.8% and
24.7%, because the tracker shows a replaced copy as ended.

That is a check of the sum, and only in part one of the values: the study's
factors come from the same pairs of hits as the table's.

The study is no truth in three things. Its factors are from before version 0.8
of the paper (issue #680), the table's are that version's: with the values of
version 0.7 the middle case was 3.4%. It counts every Crusher as 2,108, so the
13 of its 128 rows for one that is not Infused are now 0.79 of the study's in
the middle case, and were 1.01. And it did not read the PLAYER_INFO lines, so
it missed that an Arcanist with Inspired Scholarship on a bar has Major
Brutality and Sorcery at all times, and gave Igneous Weapons and Molten
Armaments credit for those hits. Without the sources of that buff the 113
fights are off by 3.3% and 10.2%, and 23 fights of two to four players with
the same roles by 2.5% and 7.3%; with them those are off by 3.0% and 33.4%.

Speed. A fight has thousands of copies and far fewer different moments. So
each effect's copies on a unit are swept once, in order of time, into a
number for how the effect stood (_form); a second is the set of those
numbers, the same sets come back again and again, and each is worked out
once (_State). A hit then only adds its damage and six prices to two
states, and the prices are paid out to the sources at the end.

### src/credit_table.py

*[src/credit_table.py:1](../src/credit_table.py#L1)*

What the group's buffs and debuffs are worth, and which set or skill a
line of the log stands for: the tables credited DPS reads (credit.py,
issue #576).

EFFECTS. Each effect counts in one part of the game's damage formula
(docs/reference/damage-and-mitigation.md):

- ARMOUR, CRIT and TAKEN are points: resistance taken off the target (or
  penetration given to the player), critical damage and damage taken in
  percent. Points of one part add up. The armour and critical damage ones
  are pen_crit's own figures, not a second copy of them.
- DAMAGE is a factor on the hit, measured and not read from the game: a
  buff to weapon and spell damage is worth more to a player who has less
  of it, so what a hit gains from 430 points is not in the log. The
  factors are the group buffs study's (version 0.8, 406 logs of 2026), the
  "mean factor while up" of its Appendix A: from pairs of hits by one player
  with one skill on one boss, the buff on one hit and not on the other, the
  average over every hit the buff stood on. (Minor Savagery or Prophecy is
  worked out from the formula there, since no single hit shows a critical
  chance.) The first figure is for groups
  of five and more (A.1), the second for two to four (A.2), whose players
  have less of everything; an effect too rare in small groups has one figure
  for both. They hold for the game versions 11.2 to 12.1, and a test
  compares them with the study's page in this repository.

  Until version 0.87 they were the middle one of the pairs, in groups of
  five and more up to a third higher for eleven of the twenty. The sum
  multiplies every hit by them, and some hits hardly answer to a buff (light
  attacks, a status effect's own ticks, some procs), which the middle pair
  does not show (issue #640). Such skills dealt 13% of what the skills with
  a measured answer dealt under Major Courage in trials.

*says* is the number the game's own text gives for the effect, and *where*
says where this repository holds that text, so that a refresh after a
patch notices a buff that kept its id and changed its value
(scripts/check_credit_values.py): NAMED, any set's bonus text that names
the buff; a set's id, that set's text; BY_HAND, no text here, so the
tooltip in the game has to be read.

Ids. The game writes most named buffs twice, under an id shared by
everybody who gives the buff and under one of its source's own (Major
Breach 61743 beside Pierce Armor's 62485). Both are followed: the shared
one is up while the buff is, the other one names what gave it. An id
listed here is one that a line put on a player (or, for a debuff, on a
hostile) in the maintainer's split logs, 443 of 2026 in the end
(generate_effect_times.py lists what is missing), less what is on its own
caster alone or rarer than a hundred lines, since the shared id has those
too, and less what only looks like the effect:

- the caster-less 120015, 120008, 177885, 120013 and 177886, which carry
  the names of Major Courage and others and another value (group_issues.py
  has them);
- an id on its own caster alone that says the set or skill is in use, not
  that the buff is up (Lucent Echoes' 220061: its wearer does not get the
  critical damage; Powerful Assault's 61763, Pearlescent Ward's 171900 and
  Calculated Defense's 263873). A start line lists the last three, and read
  as the buff they took the credit for that player's hits from whoever gave
  them the real one (issue #680);
- the caster's own buff where it is a larger one than the group gets:
  Standard of Might's 32956 and Bright Harbinger's 266179. The factors are
  the group's, from the hits of players who cast neither;
- another effect of the same name: the short shield that Calculated Defense
  gives its caster (264991), and an effect of the Dragonknight Standard that
  changes no hit (32950: ×1.000 on the study's 1,643 pairs of hits);
- ids of scribed skills whose name follows the script and not the effect:
  227069 is a "Magical Banner" in one log and a "Shocking Banner" in the
  next.

Four buffs whose own FADED line can go missing are followed by the shared
id alone (effect_rules.SOURCE_IDS, issue #359): their sources' ids lose it
far more often, so they name a copy and never stand for one (NAMING). The
werewolf form's own Major Berserk, 267420, is whole and is followed too, as
the app's rule for that buff does (issue #423).

An id can change its meaning with a game version. 62800, a Templar
passive's, was Minor Sorcery until 12.0 and has another name since; 62319
and 62320 were Minor Prophecy until 12.0 and are Exploitation since 12.1
(issue #366); 134340 is Heat Shock since 11.3. SPANS holds those, and
meanings() leaves an id out where it meant something else.

SOURCES. An id of one source has its name here. For the rest the log's
cast says it (credit.py). 38 sources bring 95% of what tanks and healers
add in the study's trials. The class passives are named by their class
where the log does not say which passive it was.

### src/gui/credit_render.py

*[src/gui/credit_render.py:1](../src/gui/credit_render.py#L1)*

The Credited DPS tab (issue #576): what one tank's or healer's sets and
skills added to the others' hits on the bosses, from the player dict's
'credit' and the fight's (credit.fight_fields).

Design. A tank's own DPS shows none of what their Major Breach does for the
group. This page says it in one number and lists where it comes from:

- The headline is the credited DPS with its share of the group's boss damage,
  then its two parts: the player's own hits without what the others' buffs
  added to them, and the credit. Both are over the group's time on the
  bosses, first hit to last, and not over the player's own dps time as the
  DPS figures are, or the figures of a group would not add up. So the
  player's own DPS over that time stands under them, with how much of it the
  others added: the reader sees where the difference to the DPS column comes
  from. That part has no percent beside it: of the group's damage it would
  be read as one of the player's own DPS.
- The headline stands in a frame, and its figure is a step larger than the
  page's text (issue #651). Without them it was one of three bold figures in
  the page's first two lines, and nothing said which of the three the page
  is for. The frame is the one round the Pen and crit tab's conclusion
  (build_render.conclusion_frame), so that a page's answer looks alike on
  both tabs. It holds the headline alone: with the two parts in it, it
  marked three figures again. It is as wide as the table of the rows, since
  a frame fitted to its words would end at another place for every player.
  The figure is the largest text of the page as it is drawn, so a glance
  finds it first.
- The figure's size is Qt's 'large', which is relative to the page's own:
  by the width of a line, 1.18 times it at 9 pt and 1.21 times at 12 pt.
  A size in points does not follow Ctrl and the mouse wheel, which zoom a
  page by its view's font without drawing it again: three notches up, a
  figure of 11.7 pt stood beside words of 12 pt. Qt's rich text takes no
  percent and no em, and its next step, 'x-large', is 1.5 times the text.
  The small print under the table still has a size in points, as on every
  page. So on a page zoomed out it catches the figure up: by the width of
  a line the figure is as large as the small print at three notches out,
  and 0.82 times it at four.
- The frame moves the rows down by 19 px at the default text size and by
  22 px at 150%, measured in the player's window on Windows. The line's
  words are as they were, so the guide's example still holds. Text copied
  from the whole page has an empty line before the headline and one after
  it, as round any table.
- The shares are of the group's whole boss damage, as the fight pane's are,
  and not of the part that the credit is worked out from. That part leaves
  out a companion's hits, which are nobody's, and those of a player whose
  build never reached the log. In 2,740 boss fights a companion hit a boss in
  170, with 2% of the damage in the middle case and 19% at most, and 44 had a
  player without a row, with 16% in one trial. A line under the table says
  how much it is.
- One row for each set, skill, enchantment, passive, mastery and status
  effect that was up on somebody else or on a boss. Each figure is a DPS and
  a percent of the group's boss damage. Credit comes first and the loss right
  beside it: which of the two a reader needs depends on their question, and
  the notes under the table say which answers what.
- Covered is not how long a thing was up. A buff on six of twelve players
  covers the hits of those six, however well it is kept up. In the boss
  fights of 14 trial logs Powerful Assault stood on somebody for 100% of the
  group's boss damage in the middle case and covered 52% of it, Combat
  Prayer 76% and 41%. So the note under the table says whose hits count.
- Every row is listed. In 399 boss fights with nine players or more, from 150
  logs, a tank had 7 of them in the middle case and 14 at most, a healer 5
  and 11.
- The sets that have no row stand under them with the reason in words, so
  that nobody looks for a set in vain, and a set that a patch brought is seen
  to have no value yet. In the same fights a tank had 1 of them in the middle
  case and a healer 2.
- A damage dealer, and a fight in which no boss was hit, have one line that
  says why there is nothing. It has no frame: one round an absence would
  draw the eye to nothing.

The page names no player. Its notes say that the figure is not the DPS of
Combat Metrics, since the DPS figures of the other tabs are (issue #572), and
end in a link to the guide, docs/credited-dps.md, which has one hit worked
out step by step and refers to the buff paper that the values are from.

### scripts/generate_effect_times.py

*[scripts/generate_effect_times.py:1](../scripts/generate_effect_times.py#L1)*

Write data/buffs/running_times.json: how long a copy of each buff and
debuff that credited DPS follows (src/credit_table.py) stands after its
last application when it runs out by itself, by ability id, measured on
your split logs (issue #576).

```
    python scripts/generate_effect_times.py                 (the app's split folder)
    python scripts/generate_effect_times.py --dir <folder> --workers 8
```

Why: of most debuffs the log keeps the newest copy alone, and writes the
end of the one it took the place of at once. Credited DPS lets a tank's or
healer's copy keep its credit for as long as it would still have run, and
that time is in no line of the log.

An end counts only if it can be the copy's own. Not one within 50 ms
before a line of anybody that puts the same effect on the same unit: that
is a copy replaced, a new cast, or the next tick of a skill on the ground
(Razor Caltrops writes a FADED and a GAINED line every second, and read as
an end each would make it run 1 s instead of 4). Not one within 50 ms
after somebody else's application, for the same reason, and not one around
the unit's death. The time is the 90th percentile of the runs left, since
more things cut a copy short than stretch it (a target out of reach, a
buff that ends with its area), and what does stretch it is worn often
enough to count: 74% of Combat Prayer's copies ran 10 s and 24% ran 14,
from healers in Jorvuld's Guidance. It is the commonest whole second
instead where at least four copies in ten end there and fewer than one in
ten near the 90th percentile, which is then no time the game gives: Glacial
Colossus (42% at 17 s), Pestilent Colossus (66% at 12) and Tundra's Maw (71%
at 2) lose the FADED line of some copies.

No time is written where it comes out over LONGEST_S. The longest the game
gives any of these is a minute; what reads as two to twenty stands while a
skill is on a bar, a set is worn or its wearer is near (Inspired
Scholarship's Major Brutality, Pearlescent Ward, the Trial dummy's own),
so a copy that ended has nothing left to run.

It also lists the ids that carry the name of an effect of the table and
that the table does not know, with how many of their lines were on a
player or a hostile. After a patch those are the first to look at: a new
set or skill that gives Major Courage, say. Add the ones that are the
effect to EFFECTS, and to SOURCES if they are of one source, or to LEFT_OUT
below. An id seen under two names is left out by itself: a scribed skill's
ids go by its script. Then run this again, and stamp the date with
stamp_data_version.py.

### scripts/check_credit_values.py

*[scripts/check_credit_values.py:1](../scripts/check_credit_values.py#L1)*

Hold the values of credited DPS (src/credit_table.py, issue #576) against
the game's own texts, after a patch has been taken in.

```
    python scripts/check_credit_values.py
```

A buff that kept its id and changed its value is the one change that
nothing else notices: check_data_staleness.py looks for ids, and once the
data is refreshed the app's amber line is gone. So run this after
generate_set_offense.py, which brings every set's bonus text of the new
version to data/sets/bonuses_en.json. No network, no logs, under a second.
The unit tests run it too.

It prints each effect with a number in those texts that is not the one the
table was made for, and exits 1 when there is one. Then change the number
in EFFECTS, and measure the factor again if the effect has one: a factor
belongs to the number it was measured under. A buff's number is the one
most of the sets that name it give, since a text can name two buffs.

The second list is what no text here gives: read those tooltips in the
game, or on ESO-Hub. The effects without a number of the game's are
listed there as well; only new logs can tell whether they changed.

## The bars against the cap on the Pen and crit tab

### src/gui/cap_bar.py

*[src/gui/cap_bar.py:1](../src/gui/cap_bar.py#L1)*

Design: The bars against the cap. The Pen and crit tab listed every source
of penetration and critical damage with its value and its uptime, and left
the adding up to the reader: how far each one went, what was still missing,
and how much of it all was past the cap when it landed (issue #367). So each
of the tab's two sections begins with one stacked bar, from zero to the
player's average (or to the cap, when the average is short of it), with the
cap drawn across it.

What the lengths are. A segment is as long as what that source gave on
average over this player's damage, so the segments end at the average
(pen_crit._source_average has the arithmetic, and why the share of damage is
not the uptime in the table). The player's own part is one segment: the
table under the bar lists what is in it, and split by passive, set and star
most of its pieces were too thin to name.

Short and over at once. Debuffs come and go, so a player can be past the cap
for most of their damage and short of it for the rest. In 165 of 262
readings of a player against a boss, in three veteran trial logs, the
penetration was both short of its cap and over it by half a percent of the
cap or more, and the critical damage in 80. One mark at the cap would tell
such a player that all is well. So the bar has a mark of its own at the
effective figure, each second capped, and the two differences in words
beside it: up to the cap is what was short, up to the average is what went
over when it landed. The second stretch is hatched. The hatching says how
much was over, not whose it was: the log does not say which source was the
one too many, so it covers whatever lies at the end of the bar.

Why the own part is at the end. It is what this player can trade for
something else, where the debuffs are there for everybody. Over 315 damage
dealers who were over the cap, in 64 veteran trial boss fights, it was 4,228
penetration (medians), and the effective figure would have been 1,242 less
without it. At the start of the bar all of it was drawn solid; at the end,
714 is. The price: a small own part can be hatched from end to end.

One picture, cut up. Qt's rich text draws neither a line across table cells
nor a hatch, so the bar is a picture. A picture has one link and one hover,
and each source needs its own. So it is drawn once and cut into upright
slices, one for each segment and one for the space after them, which the
page puts side by side: each slice is in a link of its own, so the pointer
and Tab reach a source as they reach an icon on a bar, and its alt text
gives a screen reader its name and its average. The rest of its hover is in
the row under the bar, where a listener would hear every caster again. The
cuts are on multiples of CUT_PX logical pixels, which is a whole number of
device pixels at every quarter step of display scaling, so the slices meet
without a seam; a segment too thin to point at has a slice of at least
LEAST_SLICE_PX, whose room comes from both sides of it (CapBar._cut).

Colours. One hue for each group of rows in the table under the bar, not one
for each source: there are up to eight sources, and the table's order and
headings already name them. The hues hold at least 10 (CIEDE2000) apart
under the three colour-vision deficiencies in either theme, and each
segment's name is on it where it fits, so colour is never the only cue
(issue #77). Every fill stands at 3:1 or more against both backgrounds of
its theme, the floor for the app's bars (tests/unit/test_palette.py).

The page asks for a slice by address, ``capbar:<key>/<n>?v=<token>``, and for
a legend's square by ``capbar:swatch/<group>?dark=<0|1>&px=<n>`` (the
hatched one is ``over-<group>``, in the colour the hatching lies on), which
FightView.loadResource answers from the bars the window gave it
(FightView.set_cap_bars). Qt keeps a page's pictures by address, so the
token is made from all that the picture shows.

### _source_average

*[src/pen_crit.py:1345](../src/pen_crit.py#L1345)*

What one buff or debuff gave a player on average over their damage
(issue #367): {'name', 'on', 'pen', 'crit', 'damage_pct'}, the last the
share of that damage which landed while it was up.

*pen* and *crit* are what it gives while it is up; *hits* the player's
damage, (target, log second, damage); *given* per target (the
penetration per second, which follows the casters' glyphs for Crusher,
and the share of each second it was up); *always* the targets it was on
for good.

Design: The bars' arithmetic. The tab's uncapped average is the own
part, the same all fight, plus a sum over the seconds of what each
source gave, weighed by the damage of that second. So it splits by
source with nothing left over, and the bar's segments, each source's
own weighted average, end where the average does: over the 262 readings
of a player against a boss in three veteran trial logs the two differed
by 0.48 penetration and 0.18 critical damage at most, the rounding of
the histograms' keys. The capped figure does not split (which source
was the one too many is not in the log), so the bar marks the effective
figure as one point on it.

The share of damage is not the uptime of the row beside it, which is
time: the whole fight's for a buff on the player, the time the group was
hitting a boss for a debuff on it. The two part where the damage comes
in bursts, and where a player hits one boss of two: Count Ryelaz had
Major Breach for 90% of a fight in which another player hit only
Zilyesset. They parted most where a boss could not be hit for much of
its fight, until issue #422 took that time out of the uptime: on a 521 s
Orphic Shattered Shard pull Major Brittle was up for 11% of the fight and
for all of one player's damage. The bar is as long as the share makes
it, so the tab says both.

## Section headings: the one element Qt rich text draws a rule on

### _heading_html

*[src/gui/build_render.py:606](../src/gui/build_render.py#L606)*

A section heading with its rule, as a one-cell table head: Qt rich
text draws borders on table cells and never on a <p>, so the Damage
dealt and Resources headings, <p> elements with a border-bottom until
issue #143, had no rule while the gear grid and the Penetration and
Critical damage heads (the same form inside their tables) had one; the
damage taken window's section titles (taken_render) take this form too.
*extra* follows the title (a link, a caption); the anchor, when there
is one, goes first, where scrollToAnchor finds it: Qt hangs an empty
named anchor on the next text it lays out, the heading cell.

## Possible build issues: what the log proves about a build

### src/build_issues.py

*[src/build_issues.py:1](../src/build_issues.py#L1)*

Possible build issues: what a player's logged build and their fights say
about likely mistakes, shown behind an (i) on their row of the fight pane
and repeated in the build window (engine side, no Qt). Issue #16.

Design: a finding is something the log proves about the build the player
pulled with, and every finding carries the rule it comes from in plain
words, so the reader learns the rule from the finding. The rules are the
maintainer's (decided 2026-10-24), checked against 83 split logs of
September and October 2026 (1,615 fights, 13,998 player-fights, 393
characters); with them, 17% of the characters seen would carry a note. Per
rule, player-fights / distinct characters in that survey:

- **Nirnhoned on an off-hand weapon** (429 / 17, every one a DPS; the
  classic form is a Precise main hand beside a Nirnhoned off hand). The
  trait raises the damage of the weapon it is on, and UESP's Dual Wield
  page gives Dual Wield Expert as Weapon and Spell Damage equal to 6% of
  the off-hand weapon's damage, so an off-hand Nirnhoned is worth about a
  sixteenth of a main-hand one. A shield's Nirnhoned (ARMOR_NIRNHONED, 4
  tank fights) is the armor trait and is not reported.
- **The same glyph on both weapons of a bar** (421 / 22: Absorb Stamina,
  Berserker, Poisoned, Weakening, Absorb Health), whatever the glyph.
  Identical glyphs share one cooldown: measured on every dual-wield front
  bar of those logs, the same glyph from one player never fired twice
  within 4.0 s whether the bar carried it once or twice, and the proc rate
  was the same (Absorb Stamina 6.0 against 6.5 per minute, Poisoned 6.2
  against 7.2, Berserker 9 s gaps either way), so the second glyph never
  fires. The same glyph on both bars (112 / 7: a tank's Hardening or
  Crusher on both bars, Berserker on both bars of a DPS) is not reported:
  with a cooldown twice the buff's duration, a copy on the other bar fills
  the gap after a swap.
- **Two or more heavy armor pieces on a damage dealer** (218 / 9; five or
  more 103 / 4). Heavy Armor's passives add nothing to damage. One heavy
  piece is the usual Undaunted Mettle split (618 of 8,766 DPS
  player-fights) and is not reported. The role is the app's heuristic
  (infer_player_role), which reads the dominant resource, so a
  health-stacked DPS reads as a tank and a stamina-heavy fake tank as a
  DPS: 363 "tank" player-fights wore no heavy at all. The rule therefore
  asks for the DPS role and that the player has not taunted this session.
  (Since issue #315 health as the largest pool is a tank's only with a
  tank's tool or five heavy pieces, tank_sign; these figures are of the
  role before that, and the rule now reaches the health-led damage dealers
  in two to four heavy pieces, 108 player-fights of 63,066 in the logs of
  that issue.)
- **A weapon skill on a bar holding another weapon** (235 / 14 with the
  bar in use; Stampede left on a staff back bar is the commonest). The
  skill's line comes from the bundled weapon_skill_lines.json (UESP's
  player skill table, scripts/generate_weapon_skill_lines.py), or from the
  grimoire a scribed skill's icon names; the bar's line from the weapon
  types of its two slots. A bar whose weapon the bundled table does not
  know is not judged, nor the one an Oakensoul Ring wearer never uses (55
  more player-fights, on the back bar; see below).
- **An arena weapon on a bar without its skill** (asked for by the
  maintainer on 2026-12-06; 831 of 42,938 bars in the 423 split logs of
  12 January to 6 December 2026, 9,753 fights counted once, 30 named
  characters and 191 bars of anonymous players). Each arena's six
  weapons (Dragonstar Arena, Maelstrom Arena, Blackrose Prison,
  Vateshran Hollows, Infinite Archive; ARENA_WEAPONS) have a two-piece
  bonus that works only through one skill of the weapon's line and its
  morphs, as the bundled set text names it: Crushing Wall through Wall of
  Elements, Void Bash through Power Bash. A set counts only while its bar
  is the one in use, so the skill has to be on the bar holding the
  weapon. The skill's morphs, elemental forms and ranks are one base
  skill in the bundled weapon_skill_lines.json, from UESP's baseAbilityId
  (Blockade of Fire and Unstable Wall of Storms are Wall of Elements); a
  rank id the table lacks is matched by name. A bar is judged when the
  set is at two pieces on it (a staff or two-hander is two, a set's
  perfected and normal one-handers count together; one arena dagger
  beside another set's is one piece and no bonus), the bar's skills were
  logged, and it is not the one an Oakensoul Ring wearer never uses (1,040
  back bars were left out; see below). A bar holding another weapon line's
  skill is left out (116 bars, mostly a Maelstrom greatsword or staff
  logged on a bar of the other weapon's skills, which reads as gear and
  bars that disagree); the wrong-weapon rule names that skill when it can
  read the bar's weapon. So is a bar
  whose weapons are of another line than the set's (a weapon-and-shield
  set's one-handers dual wielded), where the skill cannot be cast at all,
  and the rule is off when the bundled table holds no base skills, since
  every bar would then read as lacking its skill. Of the bars judged,
  41,991 held the skill (33,835 cast it in the fight). Most flagged:
  Void Bash 203 of 959 bars, Merciless Charge 128 of 15,733, Destructive
  Impact 105 of 185, Concentrated Force 89 of 2,034; 263 of the 831 are
  the logging player's own. The premise was checked where the set leaves
  a trace: Void Bash's Call of the Void (147747) never appeared in the 7
  logs whose only wearers had no Power Bash, and appeared in 37 of the 41
  with a wearer who slotted it. In 2 of the 831 the skill was on the
  other bar, which the finding names, saying whether that bar's own copy
  of the set gives it the bonus there. Judged per fight, no floor: the
  build at combat start is the fact. Blackrose Prison's weapons are typed
  as trial sets in the set data, so the list is by set id.
- **Elemental Drain** (124 / 5: tanks 69, healers 50, DPS 5, all in
  trials), per player, the maintainer's decision. The finding states both
  morphs: Drain (ids 39095, 41559, 41563, 41567) applies Major Breach and
  Minor Magickasteal; Elemental Susceptibility applies Major Breach and
  the Burning, Chilled and Concussion status effects every 7.5 seconds.
- **Under Oakensoul Ring, only the bar in use** (issue #573). The five
  rules above that name a bar (off-hand Nirnhoned, the same glyph twice, a
  weapon skill on another weapon's bar, an arena weapon without its skill,
  Elemental Drain) judge one bar of a player wearing the ring (set 658),
  since it forbids swapping weapons. The other bar is not always the back
  one: in the 444 split logs of 12 January to 22 December 2026, 257 of the
  278 wearers (counted once a log) cast from the front bar only and 12 from
  the back bar only; the casts of 9 told nothing, and no one cast from
  both. The bar in use is the one the fight's own casts tell
  (casts.bar_cast_from), which they do in 90% of the wearers' 4,472 fights;
  else the one an earlier fight of the session told, while the ring stayed
  on (7%; BuildIssueTracker.oakensoul_bar); else the front bar (132 fights,
  3%). The bar is kept per character, and forgotten when a PLAYER_INFO line
  gives gear without the ring, whether or not that combat is listed; a line
  with no gear is the game holding it back, and forgets nothing. A later fight told the bar of 71 of those 132, the front one in 69.
  Judged on the front bar they have findings in 15 fights, 13 right and 2
  wrong, so the rules do not keep silent until a cast has told. Before the
  issue, off-hand Nirnhoned, the glyphs and Elemental Drain were judged on
  both bars, and the other two rules on the front one, whichever was in
  use: 359 of the fights had a finding on the bar not in use, and 320 of
  them no other finding. The two rules on a tank's taunt and tools (below)
  read that one bar as well, and name it, as the role does (issue #584;
  build_in_use, tank_sign and esolog_tail.infer_player_role, which has the
  measures).
- **A proc set that never fires** (Roar of Alkosh 12 / 3 and Roaring
  Opportunist 19 / 8 at the 60 s floor). Judged per logging session, not
  per fight: in fights of 90 s or more Alkosh fired for 112 of 117
  wearer-fights, yet 30 of 219 wearer-fights under 30 s had no proc though
  the set worked. So the tracker counts, per player and set, the fights of
  a minute or more the set was worn in, and whether the set's effect was
  ever sourced by the player in any fight of the session; one fire clears
  the finding for the session. In those logs Alkosh wearers sourced Roar
  of Alkosh as 76667 and 75751, Roaring Opportunist wearers Major Slayer as
  93109 and 135923. Only 135923 counts: War Machine and Master Architect
  wearers write 93109 too (48 of 53 and 76 of 84 sessions without Roaring
  Opportunist, 395 split logs of 2026-10-31), so either would hide a
  Roaring Opportunist that never fires, while in Roaring Opportunist
  sessions the two ids came together (both in 152 of 159, neither in the
  other 7). The other Major Slayer ids, 93120, 93442 and 177886, come from
  other sets. The one wearer who never fired Alkosh never used a
  synergy through a whole Halls of Fabrication run, 240 s fight included.
- **Huntsman's Warmask that never fires** (issue #47, the same session
  rule, the mythic's one piece being the set): its Mark of Hircine
  (252048, GAINED with the wearer as source) is placed by a bash or a fully
  charged heavy attack, and a wearer who places none has a mythic doing
  nothing. The issue was filed the other way round, as a flag on a wearer
  who bashes (a bash can move the mark from the boss to an add, where it
  halves the wearer's damage to everything else for up to a minute), and
  the survey over the same 91 logs of September and October 2026 decided
  it: 29 of the 30 wearers bash, in 96% of their fights of a minute or
  more (393 of 515 wearer-fights had a damaging bash, a median 3 a fight),
  1,292 of the 1,401 marks followed a bash and 55 a heavy attack, and in
  132 of 396 boss wearer-fights (18 of 29 wearers) the mark sat on a unit
  that is not a boss for a median 11% of the fight. Half of those units
  were Sunspire's Eternal Servants and Kyne's Aegis's Lieutenant Njordal,
  which a group kills on purpose, so a flag on bashing would have been a
  permanent note on every wearer and a wrong verdict a third of the time;
  the maintainer chose the inverse on 2026-10-26, and the mark, which a
  heavy attack places too, is the fact the log carries (his own Aetherian
  Archive session marked by heavy attacks alone). In those logs no
  wearer-session with a fight of a minute or more was without a mark, so
  the rule is quiet until a wearer who never triggers the set turns up.
- **A group buff set complete on one bar only** (80 / 3), for Pearlescent
  Ward, Xoryn's Masterpiece and Lucent Echoes, whose five-piece bonus is a
  buff for the whole group that holds only while five pieces are active.
  The rule cannot be general: 38% of all five-piece wearings in the survey
  were one-bar, which is normal for proc sets and front-bar damage sets.
  Piece counts per bar come from player_build.family_counts (a two-hander
  counts as two, and a set's perfected and normal pieces count together,
  as they do in the Minor Slayer and proc-set checks). A build without a
  back-bar weapon, or wearing Oakensoul Ring, is not reported.
- **A tank with no taunt or pull** (95 / 3 with the gates below; added the
  same day at the maintainer's request). The health pool alone is not a
  tank: of 3,154 health-dominant player-fights in the same logs, 762 had
  neither a taunt nor a pull on their bars and never taunted, but 519 of
  those wore at most one heavy piece and were damage dealers or healers
  whose health happened to be their largest pool, and 40 more taunted
  through the Tormentor set's charges and chains. Real tanks (a taunt
  slotted and taunting) dealt a median 0.10 of an equal share of the
  group's damage, 0.22 at the 90th percentile and 0.27 at the 95th. So
  besides the role, the bars and the session's taunts the rule asks for
  tank gear (a shield, an ice staff or five heavy pieces), at most half an
  equal share of the damage, and no healer sign (a restoration staff on a
  bar, or more healing to others than damage dealt: a heavy-armor healer in
  Sunspire would otherwise be flagged). Taunt and pull ids are UESP's for
  every rank plus the ids the bars carried in the logs; names count too,
  since the game now calls the chains Chains of Flame, Dominance and
  Devastation and the Arcanist's rank ids differ from UESP's. A scribed
  skill taunts or pulls by its focus script, Taunt or Pull, which names it
  Goading or Leashing. Destructive Clench taunts only with an ice staff in
  hand, when it is cast as Frost Clench.
- **Is this a tank at all** (asked for by the maintainer on 2026-12-05;
  2,217 player-fights and 194 characters in the 422 split logs of 12
  January to 5 December 2026: 9,495 fights once 231 duplicates are
  dropped, 61,837 player-fights with a build, 1,865 characters). The rule
  above states a fault in a tank; this one questions the role. The app
  then read a tank from the health pool alone (infer_player_role), and of the
  13,259 player-fights that read as one, 9,981 had a taunt or pull on a
  bar, a shield or an ice staff, and a taunt logged, while 2,356 had none
  of the three: no taunt or pull on either bar, neither a shield nor an
  ice staff on either bar, no taunt this session. Those are who the rule
  asks about, as the maintainer worded it, less the 129 the rule above
  already calls a tank on five heavy pieces and a small share of the
  damage, and less 10 by the gates below. What the logs say of the 2,356
  is that almost none is a tank. Their health led their next pool by a
  median 1.10 times, at a median 31,686, where the tanks who taunt lead
  by 1.92 at 43,948. Of the 2,217 the question is put to, 411 carried a
  restoration staff; 1,572 dealt more than half an equal share of the
  group's damage (a median 1.22, where tanks sit near 0.10); and the 233
  left dealt a median 0.31 and wore at most one heavy piece in 201, so
  they read as damage dealers who did little, not as tanks without their
  tools. The finding is therefore a question, and its last sentence says
  which way the fight leans (_reads_as): a restoration staff first, else
  the share of the damage, a damage dealer's above TANK_DAMAGE_RATIO and
  undecided at or under it. More healing than damage is named beside the
  staff and is no sign alone: the three rows with it alone had dealt
  nothing and healed a group member for 1,550 to 9,525 in fights of 9 to
  22 s. Three gates came out of the review of the rule. The group: the
  player is of the logging player's group (grouped, or the logging player)
  and two or more of the group were in the fight (TANK_DOUBT_MIN_GROUP),
  since nobody tanks alone and a stranger at a world boss holds no role
  in the reader's group. The fight's player count would not do: it holds
  every player the zone added, and read 13 to 29 on 389 of the rows, more
  than a trial holds. This took 9 rows, 6 of players outside the group
  and 3 of a logging player alone among strangers in Alik'r Desert, and
  left 1,795 asked among five or more of the group and 422 among two to
  four. Health the largest pool, as the finding says: the role also comes
  from slotted abilities when the pools are level or were never read (1
  row, its pools unread). The pool is the player's own: a cast made in a
  Bone Goliath or a Blood Scion carries the ultimate's health and is left
  out (pools.py, issue #313). That came after this rule and took 54 of
  the 2,217 rows, damage dealers all, leaving 2,163; the other figures
  here are of the 2,217. And no main-hand weapon the bundled table does
  not know (_unread_weapon), since it could be an ice staff; no row here.
  A build the log wrote with no gear is not judged either (the empty-gear
  trap of issue #49: no shield would be read from nothing; 33 rows that
  read as a tank). In 2,128 of the 2,217 another player of the fight read
  as a tank with the skills or a taunt logged. The session's taunts clear
  it as they clear the rule above: 36 more player-fights (6 characters)
  had neither the weapons nor the skills and taunted all the same, mostly
  through the Tormentor set's charges, and no player was asked about in a
  fight before their first taunt of a log. The rule gives 93 characters
  their first finding and marks 351 more fights in the fight list (5,137
  of the 9,495 had a finding already). None of the 422 logs holds a PvP
  session (77 zones, no Cyrodiil, Imperial City or battleground), so what
  the rule does there is unmeasured; like the other rules that read a
  role, it is not kept out of them. The lasting answer was a role that
  reads these signs itself, which the maintainer decided on 2026-12-06
  (issue #315; tank_sign here and esolog_tail.infer_player_role, which
  holds the measures): a player with health the largest pool and none of
  the signs is a healer with a restoration staff and a damage dealer
  without, unless they wear five heavy pieces or more, which keeps them a
  tank. The question is now put to those players alone, and names the
  armor: 178 of the 2,165 rows it was put to then, the others reading as
  the damage dealers (1,583) and healers (413) the figures above say they
  were. The figures above are of the role as it was.
- **No food or drink at combat start** (issue #54; 535 player-fights, 3.6%,
  and 39 named characters in 91 split logs of September and October 2026
  with 1,681 fights and 14,895 player-fights, the maintainer's own character
  the most frequent case, in casual content). The long-term effects the
  PLAYER_INFO line lists are matched against the bundled LibFoodDrinkBuff
  table (player_build.food_buff, data/buffs/food_drink.json, 92 ids), the
  way the build window's Food line is; a player with no match fought
  without a consumable's maximum stats or recovery. The check is by id, not
  icon: the foods in those logs carried 18 different icon stems
  (crafting_cooking_, crafting_meat_, plate_of_sugarskulls, event_jester_,
  store_magickafood_, crafting_poisonmaking_reagent_troll_fat...), unlike
  mundus boons, so a consumable newer than the table reads as none, which
  the finding says. No player without a match carried an effect with a
  consumable-looking icon, so the gap was a missing meal every time. A meal
  eaten during the fight is noted with its time. A player whose food was
  listed at combat start and faded during the fight, with nothing eaten
  before the end, gets the second form, "{food} ran out 2m10 into the
  fight" (13 player-fights in those logs): the engine keeps each player's
  food ids as combat starts and follows their GAINED and FADED lines
  (CombatEncounter.note_food), and a drink logged as several effects
  (Witchmother's Potent Brew) is only out when all of them have faded.
  Judged per fight with no floor: the fact is about combat start, and the
  cue clears once the player eats. Not judged when the table cannot be
  loaded (the player dict then has no 'food' key). A member the game gives
  no bars for as combat starts is judged on the meal the line before
  listed, since the game writes a meal's fade as it lets go of a member
  (presence.py, "A member the game gives no bars for", issue #279).
- **No Minor Slayer in a veteran trial group** (issue #62; 787 of 10,572
  veteran DPS player-fights, 7%, and 29 of 225 characters, in the 84 newest
  trial split logs of May to October 2026 with 1,581 fights and 18,684
  player-fights). Minor Slayer is 5% more damage to dungeon, trial and
  arena monsters. Every trial's sets grant it at three pieces and Oakensoul
  Ring grants it outright: SLAYER_SETS holds the
  38 three-piece sets by game set id, from UESP's set summary (the
  esobuild asset export's set_summary.json, its gameId field), and the ring
  is OAKENSOUL_SET_ID. The maintainer's scope (2026-10-26): damage dealers
  only, since healers carried a source in 47% of their player-fights and
  tanks in 13%; large groups only (five or more players,
  effect_rules.group_size_class, the class the uptime line's "expected
  large" reads); veteran difficulty only, since in the 113 normal-difficulty
  fights 46% of the DPS lacked one; and a listed set at three pieces on
  one bar is enough (1% of DPS player-fights: a body piece of Relequen with
  a back-bar staff). With the heavy-armor rule's never-taunted guard, for
  the same reason. Judged from the gear, not the effect: the set bonus is
  ability 147226 in the PLAYER_INFO effects (listed for 10,935 of the
  10,936 wearers with three pieces on both bars), but the ring's is not
  (1,110 of 1,349 ring wearers listed no 147226; the 45596 "Slayer" they
  carry is the Fighters Guild passive). A PLAYER_INFO with an empty gear
  list (130 player-fights, 58 of them listing 147226: the empty-equipped-set
  trap of issue #49) is not judged. Per fight, no floor: the gear at combat
  start is the fact, and a changed build clears it next fight. The builds
  without were Deadly Strike with Tide-Born Wildstalker or Spattering
  Disjunction, Azureblight Reaper with Corpseburster, Savage Werewolf with
  Order's Wrath. The finding is one sentence (issue #127 trimmed it): it
  once named the complete sets worn instead, which read as noise.
- **A second copy of a group buff set that gave the group next to nothing**
  (issue #172; 21 copies, by player and set, in 17 of the 378 unique split
  logs of 12 January to 1 November 2026, on 80 fights; a count of 379 seen
  once took in a split the app was still writing). The issue proposed each wearer's
  loss: the group's uptime of the set's buff less the same without that
  wearer's spans. The log does not support the reading the issue gave it.
  The game writes one instance of a set's buff per receiver, credited to
  one wearer at a time: in five fights with two full wearers of Pearlescent
  Ward, Lucent Echoes, Spell Power Cure, Master Architect or Powerful
  Assault, no second wearer's GAINED arrived while the first wearer's
  instance was on that receiver (0 of 6,259 lines; over the corpus, 3,797
  of 3.78 million for the three whole-group sets, 0.1%, at handovers). Two
  wearers split the group between them (two Wards, six players each, in a
  Lucent Citadel fight), so what a wearer is credited with is not what the
  group would lose without them. Nor does one wearer of a whole-group set
  reach everyone: with one wearer, living players had Pearlescent Ward a
  median 89.6% of their living time in groups of 9 to 12 (698 fights),
  Lucent Echoes 88.7% (737), Xoryn's Masterpiece 87.3% (341), and within
  the same sessions a second Ward added 9 points (two sessions), a second
  Echoes a median 6 (four), when the group spread. What the crediting does
  prove is an upper bound: a receiver's buff is one wearer's at a time, so a
  wearer credited with almost none of the other players' time added almost
  nothing. The rule reads each full wearer's credited share of the other
  group members' time, each for the part of the fight they were there (for
  Lucent Echoes the members not wearing it, since its wearers never
  benefit); a player of the zone outside the group is no receiver, or a
  city or Cyrodiil would dilute the share to nothing. A set's buff ids are
  joined per receiver first, so two of its buffs on a player at once
  (Magma Incarnate's Minor Courage and Minor Resolve) count the time once.
  It flags a wearer whose share stayed under
  SECOND_SOURCE_SHARE (2%) in every fight of a minute or more of the
  session that another full wearer was in, provided another wearer's copy
  reached the group in at least one of them: two Master Architects in a
  fight with no ultimate cast both read 0.0, and neither is a second copy
  beside a working one. In those logs' fights of a minute or more with two
  or more full wearers, the lesser copy's share is a median 22% for Spell
  Power Cure, 21% for Lucent Echoes, 28% for Pearlescent Ward, 11% for
  Master Architect, 8% for Saxhleel Champion and 6% for Powerful Assault,
  Roaring Opportunist and Ozezan the Inferno. The rule finds Saxhleel
  Champion and Powerful Assault five times each, Spell Power Cure and Lucent
  Echoes three, Ozezan the Inferno twice, Master Architect, Roaring
  Opportunist and Xoryn's Masterpiece once, and Pearlescent Ward never; one
  is an Echoes and Powerful Assault wearer whose copies reached no one in
  17 Dreadsail Reef fights. A survey that read each player's last
  PLAYER_INFO line found more, among them members who had left or changed
  sets (a Ward "wearer" in four Cloudrest fights who no longer wore it); the
  engine judges each fight's own build. The sets judged are those
  whose value is the buff they give others (GROUP_BUFF_SETS); a set whose
  buff is its wearer's own (Kinras's Wrath, Huntsman's Warmask) or a
  debuff on enemies is never judged, though data/sets/set_buffs.json lists
  it, since a second copy of a damage set stacks. The buff's spans are kept
  per wearer and receiver (GroupBuffCredit), not taken from the uptime
  rules, which the reader can edit away.
- **A second Enlivening Overflow or From the Brink slotted** (issue #172).
  A player who slots either Champion Point star lists it in the PLAYER_INFO
  long-term effects (156008, 156017), and its procs name the holder as
  source: Enlivening Overflow writes 156012, the 6 s buff on the healed
  player, and 156011, a hidden effect of 12.0 s (231,505 of 250,241 lasted
  11 to 13 s, the rest ended with a death); From the Brink 156020, the
  shield (its value in the target's shield field), and 156019, hidden, 30.0
  s (2,707 of 4,573). The hidden effect is the per-target cooldown, and every
  holder shares it: of 282,366 Enlivening Overflow procs, 2 landed on a
  player while another holder's stood on them (105 while the same
  holder's did); of 4,572 From the Brink procs, none. Holders take turns.
  With one holder the 6 s buff covered a median 32% of a 12-player group's
  time (578 boss fights), with two 36% (295): a second adds about four
  points against a ceiling of 50%. So the rule counts each holder's procs
  over the session's fights of a minute or more that had two or more
  holders: an Enlivening Overflow holder whose procs stayed under
  STAR_EVEN_SHARE (30%) of an even share of them (15% of the procs with
  two holders, 10% with three; seven holders sharing evenly are never
  flagged, where a fixed 15% would flag all of them) is flagged, and a From
  the Brink holder who never procced while another did (the star needs a
  heal on a player under 25% health, which a damage dealer who slots it
  rarely gives). Either is judged only once the other holders have procced
  STAR_MIN_OTHER_PROCS (5) times in the fights counted: of the 10 From the
  Brink holders still at no proc when their session ended, five sat beside
  a holder with one or two procs, which two equal holders leave half the
  time. The procs are counted per fight (CombatEncounter.note_star_proc)
  from the fight's BEGIN_COMBAT: the zone's encounter is made before the
  pull, and the procs while the group buffed up are not the fight's,
  whose encounter is a new one (issue #282). A player key that names a
  unit only until the zone changes ('unit:<id>') is retired then
  (BuildIssueTracker.retire_players), so a new player on that unit id
  inherits none of these records.
- **No tank applied Major Breach** (issue #243, asked for by the
  maintainer beside the default Major Breach rule; 28 of 642 tank rows in
  20 of the fights judged, in the 54-log survey of effect_rules' Major
  Breach note). Major Breach takes 5,948 off the target's Physical and
  Spell Resistance, and in a group the tank usually brings it: in boss
  fights of 20 s or more the one tank of a small group applied it in 243
  of 249, and of the two tanks of a large group both did in 57 of 91
  fights and one in 29, so a second tank leaving it to the first is
  usual and is never flagged. Every tank who applied it had Pierce Armor,
  Ransack, Razor Caltrops, Elemental Susceptibility or Runic Sunder on a
  bar; 37 of the 50 who did not had Elemental Susceptibility on a bar all
  the same. So the rule is the group's tanks: a tank
  (the role 'T' and a taunt this session, the heavy-armor rule's guard the
  other way round, or in this fight, which is all a row with no build in
  the log has) is flagged in a group fight (two players or more) of
  TANK_BREACH_MIN_S or more when no tank of the fight applied Major Breach
  to any hostile, and every such tank is flagged. A tank with no build in
  the log counts as a tank who could have applied it, but is not flagged.
  A fight against the Trial dummy is not judged: the dummy keeps a trial
  group's debuffs on itself, Major Breach among them (pen_crit), so there
  is nothing for a tank to apply. Major Breach on any hostile counts, the
  adds of a boss fight included, as in the survey: the rule is about what
  the tanks did. A companion's or pet's Major Breach is not a tank's, and
  is not named among who covered it; in the survey a unit that was no
  player row applied it in 3 of the 1,484 fights, never alone.
  The floor is when tanks apply it: the group's tanks' first Major Breach
  of a boss fight came a median 2.5 s in for a small group (22 s at the
  95th percentile) and 3.0 s for a large one (33 s at the 90th), so a
  fight of 30 s has given them their chance; at 20 s the rule flagged 16
  small-group trash pulls, at 30 s 6. Who applied it is the pen/crit
  tracker's record (pen_crit.debuff_sources: every Major Breach span on a
  hostile, with its caster), not a tracked-effect rule the reader can
  edit away. Of the 20 fights, another player covered it in 14 (six are
  one Halls of Fabrication group's, whose two tanks never applied it and
  whose healer did in five); the finding says by role who did, not by
  name, since the (i) popup's text is not under the Hide names mask.
- **An ice-staff tank of a large group with no Infused Crusher** (issue
  #317, asked for by the maintainer on 2026-12-06: "usually a tank in a
  large group with an ice staff should have infused crusher trait/enchant
  unless it is handled by the other tank or a healer"). Crusher, the Glyph
  of Crushing's debuff, takes 1,622 off the target's Physical and Spell
  Resistance, 2,108 from an Infused weapon (pen_crit.crusher_weapons). In
  the 423 split logs of 12 January to 6 December 2026 (9,522 fights once
  duplicates are dropped), 3,876 of the 4,068 tank rows of large-group
  fights of 30 s or more held an ice staff, and 2,731 of those carried
  Infused Crusher on it. Infused does more than the 30%: where one tank's
  ice staff was a large boss fight's only Crusher, an Infused staff kept it
  on the boss a median 46% of the fight (413 fights), another trait 26%
  (30). So the rule asks, of a tank (the Major Breach rule's test) of the
  logging player's group with an ice staff on either bar, in a fight of
  TANK_CRUSHER_MIN_S or more with five or more of the group, that the ice
  staff carry Infused Crusher, unless another tank or a healer of the
  group brings Crusher: a Crushing glyph on any of their weapons, or
  Crusher they applied to a hostile this fight. Their gear counts as well
  as the debuff, since a target carries one Crusher at a time and the
  second tank's, though worn, often never shows (two Infused staves in a
  Sunspire group, one tank credited in most fights). A tank who has
  Crusher of their own, not Infused on the staff, is covered only by
  Crusher as strong as an Infused glyph's 2,108 (an Infused weapon, or
  five pieces of Torug's Pact behind a glyph of another trait, 2,351, as
  group_issues judges a caster: the maintainer's decision of 6 December
  2026; no log has it), or by Crusher applied from a weapon the gear line
  does not show, taken on trust: two
  tanks each with Crusher on a Decisive staff would otherwise clear each
  other while the group never had the 2,108 (the on-open review of PR
  #319), so both are flagged. A tank with no Crusher at all stays covered
  by anyone's, as the maintainer counts Crusher on a one-hand weapon as
  covering the group: requiring Infused there too flagged 125 more rows
  in the proof replay, each beside a tank or healer who brought Crusher
  that was not Infused. The finding has two forms: no Crusher on the
  staff (the glyph it carries named), or Crusher on a staff that is not
  Infused (its weapon and trait named). A tank whose Crusher is on
  another weapon, their one-hand weapon most often, brings it, which the
  maintainer counts as covered (2026-12-06), but is told it
  would do better on the staff, Infused, in a finding whose title begins
  "Suboptimal" (tank-crusher-weapon); findings have no levels, so that
  title is what sets it apart. In the survey Crusher from a one-hand
  weapon as a fight's only Crusher held a median 17% of the fight, in the
  10 fights there were. Beside a plain Crusher on the staff, an Infused
  one on another weapon gives the note, titled "Infused Crusher on the
  dagger", and a plain one the not-Infused finding, since it adds nothing
  to the staff's. The note is only for the tank whose Crusher is the
  group's: with another tank or a healer bringing Infused Crusher, where
  theirs sits does not matter. A damage dealer's Crusher is not counted,
  as the maintainer worded it; it was the only one in 6 of the rows the
  first survey flagged. Not judged against the Trial dummy, which keeps Crusher on
  itself, nor for a tank who applied Crusher though their gear line shows
  none (2 rows: weapons changed since it was written).

  Five or more of the group means five or more of the fight's player rows
  are of the logging player's group (grouped, or the logging player; a row
  is a player who took part). Neither the fight's player count nor the "Is
  this a tank" rule's count of members present will do: a member who drops
  out and comes back is written as a second unit, an "Offline" placeholder
  beside the returned one (issue #78), and either count made a group of
  five of four players in a veteran Depths of Malatar run (6 rows flagged).
  Replayed over the same logs against main, the engine changed nothing but
  the new findings: 383 in 249 fights, 21 characters, of which 295 say no
  Crusher is on the staff, 58 that the staff's Crusher is not Infused, and
  30 are the Suboptimal note (29 for a dagger, 1 for a lightning staff); all
  but 10 in veteran trials (Halls of Fabrication 154, Dreadsail Reef 70,
  Lucent Citadel 54, Sanity's Edge 34), and 9 fights gain the fight list's
  mark, the rest having had one. The staves without Crusher carried Absorb
  Magicka, Weakening with Hardening, Shock or Absorb Health.

The lists a later rules text could lift out (the maintainer's separate
issue) are module data: GROUP_SETS, GROUP_BUFF_SETS, PROC_SETS, SLAYER_SETS,
STARS, ARENA_WEAPONS, ELEMENTAL_DRAIN_IDS, OAKENSOUL_SET_ID, the taunt and
pull tables, the weapon lines table. The checks themselves are code.

### BuildIssueTracker

*[src/build_issues.py:1911](../src/build_issues.py#L1911)*

The rules judged over a logging session rather than a fight: the
proc sets that never fire, a second copy of a group buff set or a
second holder of a Champion Point star that added next to nothing
(issue #172), and who has taunted (the heavy-armor rule's guard). It
also keeps the bar each Oakensoul Ring wearer uses, for the fights
whose casts do not tell it (issue #573). Keyed by the engine's
per-session player key; a fight is keyed by its start, so a fight the
game cut in two and republished replaces its own record instead of
counting twice. reset() at BEGIN_LOG.

### GroupBuffCredit

*[src/build_issues.py:1410](../src/build_issues.py#L1410)*

Whose copy of a group buff set's buff each player had, over time
(issue #172): the spans of GROUP_BUFF_EFFECT_IDS per (effect, source,
target) unit, in raw log milliseconds.

The game writes one instance of such a buff per receiver, credited to
one wearer at a time (see the module notes), so a span is that wearer's
credit for that player. GAINED or UPDATED opens a span when none is
open (a refresh after a missed GAINED), FADED closes it, and a span
that resumes within MERGE_GAP_MS of its last close is the same span
(Pearlescent Ward is written as a FADED and a GAINED every second). A
zone change ends the open spans (zone_changed: unit ids are handed out
afresh), so does a unit's removal for its own (forget_unit), BEGIN_LOG
drops everything (reset), and spans that ended before a published fight
are pruned (prune_before), as the uptime rules' are.

### scripts/generate_weapon_skill_lines.py

*[scripts/generate_weapon_skill_lines.py:1](../scripts/generate_weapon_skill_lines.py#L1)*

Generate data/skills/weapon_skill_lines.json: every active skill of the six
weapon skill lines (Two Handed, One Hand and Shield, Dual Wield, Bow,
Destruction Staff, Restoration Staff) by game ability id, with its line,
name and base skill, for the build-issue rules that spot a weapon skill
slotted on a bar holding another weapon and an arena weapon on a bar
without the skill its bonus works through (build_issues.py).

The base skill is the name of the skill the row morphs from, by UESP's
baseAbilityId: Wall of Elements for Elemental Blockade, Blockade of Fire and
every other morph or elemental form, at every rank. An arena weapon's bonus
names the base skill and works through its morphs too.

The encounter log lists a bar's skills by ability id and never says which
skill line a skill belongs to. UESP's player skill table does: one request
(about 4,400 rows, 2 MB) lists every player skill with its line, rank and
whether it is a passive. The rows kept here are the non-passive rows of
the six lines with a rank of 1 or more: every rank of every morph (the log
writes the id of the rank the player has: Stampede is 38788, 39797, 39802
or 39807), the scribed grimoire skills of those lines included (Elemental
Explosion is logged as 217228 and a dozen other ids, one per focus script).
Left out: the passives (never in a bar), the rank -1 rows, which are
internal effects such as Bash and Follow Up, and UESP's own rank ids for
crafted skills (20217228 for rank 2 of 217228), which no log ever carries.
605 ids on the Update 51 client.

Run after an ESO update that adds a weapon skill or a grimoire (one request
to UESP, which asks heavy users to go lightly, so do not loop it):
    python scripts/generate_weapon_skill_lines.py
or from a reply already on disk, such as the one the esobuild export keeps:
    python scripts/generate_weapon_skill_lines.py --from build/esobuild-assets/sources/player_skills.json

## Possible group issues: what a large group went without or doubled

### src/group_issues.py

*[src/group_issues.py:1](../src/group_issues.py#L1)*

Possible group issues: what a large group's fight says the group went
without, or doubled, shown behind an (i) after the fight's title in the
fight pane and counted in the fight list's mark (engine side, no Qt).

Asked for by the maintainer on 2026-12-06: an (i) for large groups with
the things not present that would be expected, naming six: no Major
Courage, a From the Brink slotted twice and who holds it, Enlivening
Overflow slotted twice and who holds it, no Major Breach, no Infused
Crusher, and more than two tanks (three being the norm in veteran
Cloudrest). A player's (i) (build_issues) says what one build lacks; this
one says what the group as a whole lacked, which no player's row can say.

Measured by replaying the 423 split logs of 12 January to 6 December 2026
through the engine (9,522 fights once 231 duplicates are dropped). Of the
3,946 fights with five or more of the logging player's group in them,
3,755 were veteran trials, 128 normal trials and 63 other content: Night
Market and Opulent Ordeal, twelve-player content of no difficulty whose
usual group is not known (Opulent Ordeal had three tanks in all nine of
its fights), and four-player dungeons where a member was replaced
mid-run. In normal trials the group's kit was often simply not brought
(no Major Courage in 25 to 74% of the fights by length, no Crusher in 21
to 74%), so a finding there would be a permanent note on every pick-up
group, as the Minor Slayer rule found for normal difficulty (build_issues).
So the rules judge a large group (effect_rules.group_size_class) in a
veteran trial (TRIAL_ZONE_IDS) only.

What the group put up is judged in boss fights of GROUP_MIN_S or more and
not against the Trial dummy, which keeps a trial group's debuffs and
buffs on itself (pen_crit): a trash pull is often over before the kit is
up (no Major Breach in 21% of veteran trial trash fights under 10 s, 0.7%
of boss fights over a minute), and the floor is the tank Breach rule's.
That leaves 1,208 boss fights, in which:

- **No Major Courage on the group** (89 fights, 24 logs). Major Courage
  adds 430 Weapon and Spell Damage; Spell Power Cure and Vestment of
  Olorime give it in a trial. A span of the buff's own id on a member of
  the group clears it, the id the uptime strip's default row follows
  (MAJOR_COURAGE_IDS), so this finding and the strip's red 0% row agree.
  The game names six ids Major Courage. 109966 is the buff's own, written
  whatever gives it; a set's buff is written again under the set's own id
  (Spell Power Cure's 66902, and 109994, 137295 and 172867), which in the
  423 logs was never up without 109966 (set_text says the same of the
  sets). 120015, which the game's text gives a fixed 258, comes with no
  caster, refreshed each second on one or two players through whole trial
  fights, so it is no healer's buff to the group: counted on the strip it
  lifted 80 fights' rows to about 100% (a Dreadsail Reef fight's 18%
  among them) and cleared one red 0% row of 428, so neither the strip nor
  this rule counts it. The fights without it cluster by group, not by
  boss: one Hel Ra Citadel run had none in all 11 of its boss fights, a
  Sanity's Edge run in all 8.
- **No Major Breach on the enemies** (11 fights, 7 logs): any span on any
  hostile, whoever applied it, clears it. A tank's own rule
  (build_issues, no-tank-breach) asks the narrower question of the tanks.
- **No Crusher on the enemies** (125 fights, 16 logs; two Halls of
  Fabrication runs had none in all 39 and all 30 of their boss fights),
  and **Crusher, but not from an Infused weapon** (21 fights, 6 logs):
  Crusher was on the enemies, and every player who applied it carries
  their Crushing glyphs on weapons of another trait (pen_crit.
  crusher_weapons: Defending and Charged ice staves, a Defending dagger, a
  healer's Powered restoration staff), so the debuff took 1,622 off the
  target where an Infused glyph takes 2,108. Each caster is judged by
  their strongest glyph's value (CRUSHER_INFUSED_VALUE), not its trait
  alone: five pieces of Torug's Pact lift a glyph of another trait to
  2,351, past an Infused one (no caster in the logs wore it). Under
  Oakensoul Ring it is the strongest on the bar in use, once a cast has
  told which that is (issue #585). A caster
  whose gear shows no Crushing glyph (2 fights), or Crusher from no named
  source or from a unit outside the group's rows, whose glyph is not read
  (33 fights; none of them would otherwise have the finding), leaves the
  question open and
  nothing is said.
  Who applied it and with what is named. A tank's own Crusher, which
  weapon it sits on and whether another player covers it, is issue #317's
  rule on the tank; when every player who applied it is a tank of the
  group with one of its findings (TANK_CRUSHER_RULES), the not-Infused
  finding stays quiet, since each one's (i) already says to carry it
  Infused on the staff (the maintainer's decisions of 6 December 2026).
  He first had it quiet beside any tank's finding, then only when it
  names no one else, so that Crusher from another player is still named:
  that showed it again in 6 fights, a veteran Sunspire Lokkestiiz fight
  whose only caster was a damage dealer with a Precise maul, beside a
  tank with no Crusher on the staff, and 5 veteran Kyne's Aegis fights of
  one group, where a damage dealer's Defending lightning staff brought it
  as well as a flagged tank's. 30 more fights would have said it beside
  the tanks'. The tank rules run first and put their findings on the
  rows, which tank_says_crusher reads.

Who the group is and what it slots is judged in every fight, since it
does not change from pull to pull:

- **A Champion Point star slotted twice** (1,734 fights in 112 logs:
  Enlivening Overflow in 1,255, From the Brink in 803; three holders in 67
  of those findings). Both
  stars' per-player cooldown is shared by every holder (build_issues,
  issue #172: of 282,366 Enlivening Overflow procs, 2 landed while another
  holder's cooldown stood), so a second holder adds little. The holders
  are named with their procs in the fight. The player rule of issue #172
  stays: it flags the holder whose procs over the session fell well short
  of an even share, which is the copy to change.
- **More tanks than the trial takes** (49 fights, 6 logs): a tank is the
  role 'T' and a taunt this session or this fight, as in the tank Breach
  rule. Two is the usual, three in veteran Cloudrest, whose groups ran
  three in 38 of 82 fights and two in 40. The third tanks found taunted
  with Pierce Armor, Inner Rage, Runic Sunder or the Tormentor set, in
  Kyne's Aegis, Lucent Citadel, Sanity's Edge and Dreadsail Reef.

With these gates 1,876 of the 3,755 veteran trial fights carry a group
finding, 1,626 of them a doubled star alone; 1,647 of the 1,876 had a
player's finding already, so the fight list marks 229 fights it did not
(counted with issue #315's tank reading, which took many players' "Is
this a tank?" away).

When the group fights on after END_COMBAT (waiting_hits), the findings
stay as END_COMBAT judged them, as a player's build findings do (the
maintainer's decision 6 there), and the procs named are counted over the
fight's own time. Replaying 85 of the logs with the rebuild's findings
taken instead changed no finding in 2,224 fights, only the procs named in
5 (a Hel Ra Citadel Yokeda Kai kill's 53 to 85, over a long mop-up).
The (i) and its popup name players by unit id ('who'), and the fight pane
draws the names, so the Hide names mask covers them. What the group put
up comes from the pen/crit tracker's fixed rules (Major Courage added to
them for this), never from the uptime line's rules, which the reader can
edit away.

## Tracked effects: the uptime line as rules anyone can paste

### src/effect_rules.py

*[src/effect_rules.py:1](../src/effect_rules.py#L1)*

Tracked effects: rules anyone can paste, and the tracker they drive
(engine side, no Qt). Issue #10.

Design: every item on the uptime line is a rule. A rule names an effect by
its ability ids and asks for its uptime or its stack count on a chosen kind
of unit, in a plain text anyone can copy to others. One rule per line::

```
    # Name = ability ids... on <scope> [stacks | each | dots] [expected <sizes>]
    Major Courage = 109966 on group expected large
    Taunt         = 38254 on boss each expected small large
    Off-Balance   = 45902 62988 39077 34733 20806 130139 on boss
    Touch of Z'en = 126597 on boss dots
    Crux          = 184220 on self stacks
```

A rule matches any of its ids (an effect such as Off-Balance has one id
per skill that applies it). The scope says whose effects count: ``self``
is the player who writes the log, ``group`` any group member, ``pets`` a
group member's pet, ``boss`` an enemy the game flags as a boss, ``enemies``
any hostile. Three measurements: ``uptime`` (the default) is the share of
the fight the effect was on at least one unit in scope, the question "was
it up?"; ``stacks`` is the mean stack count while it was up, with the peak,
for effects that stack (Crux, Touch of Z'en, Arms of Relequen); ``each``
measures the effect on every unit of the scope separately, over the time
that unit was alive in the fight (a player: the whole fight), and shows the
mean of those shares, the question "was each boss taunted?". ``each`` is the
taunt's measure since
issue #9: a fight with two bosses averages them, and a boss killed before
the fight ends is measured to its death. The difference is not academic:
in 95 boss fights of twelve 2026 logs, the taunt's union to the fight's
end differed from its per-boss mean in 39, reading lower by up to 83
points where a boss died early and the fight ran on against its adds.
In a fight with a boss, a ``boss`` rule takes all three over the time the
group was hitting it ("The time that counts on a boss", below). On the
group, ``each`` says how much of the group had the effect ("How much of the
group had it", below).

The uptime line's six group buffs (Major Courage, Major Force, Major
Slayer, Powerful Assault, Lucent Echoes, Pearlescent Ward) and the taunt
were tracked in code until 0.8.0; they are among DEFAULT_RULES
now, so anyone can rename, edit or delete them, and the
example picker holds them for whoever wants one back. As rules they read
the same, with two differences: a group buff is measured whatever the
group size (the code needed three players), and one that never appeared
in a fight read 0% rather than being left off the line (until 0.12, when
``expected`` decided that per group size; see below). Replaying the
twelve logs (376 fights) through both: the six buffs agreed in 690 of 745
readings; in the other 55 (46 of them Major Courage, the buff refreshed
most) the rule read higher, never lower, because the code ignored an
UPDATED refresh when it had missed the GAINED before it, though the buff
was up: a 12 s fight that read 7% reads 100%. The taunt agreed in 52 of 79
boss fights and read higher in 27 (lower in one, by 5 points): the code
kept its taunt spans in the encounter, which BEGIN_COMBAT replaces, so a
taunt already on the boss at the pull was lost until the tank's next
refresh (twelve fights, a 7.7 s fight reading 0% that reads 100%), and it
measured every boss from the fight's start whether or not it had arrived,
where ``each`` measures a unit over the time it was there.

Fights without a boss: trash packs are most fights (281 of the 376, with
up to 71 mobs hit). A ``boss`` rule has nothing to measure there, so it
measures every hostile the group fought instead, and both it and an
``enemies`` rule then say how many of the pack's mobs the effect reached,
``Alkosh:45% on 7 of 12 mobs`` (the pack is the mobs the group hit, plus
any a tracked effect was applied to). In those fights Off-Balance reached up to
27 of 32 mobs with 7 at once, Major Vulnerability 7 of 18, Minor Brittle
18 of 32, the taunt 20 of 32. In a boss fight nothing changes: the boss
rule reads the boss alone (its effect was on the adds too in about half
the boss fights, almost never on the adds alone).

The time that counts on a boss (issue #422): a boss is away, shielded or out
of reach for part of many fights, and over the whole fight that time counted
against every debuff on it. So a ``boss`` rule is measured over the time the
group was hitting a boss (boss_hit_window): the log seconds with the group's
damage on any boss of the fight, pauses of up to HIT_GAP_S bridged, the time
before the first hit and after the last left out. An ``each`` rule takes each
boss over the time that boss was hit (_hit_ranges) and adds the bosses up, so
each weighs by that time and one nobody hit not at all. It is the window the
Armour row had already (pen_crit), so the two agree. The item says the share of
the whole fight beside it (``fight_pct``), and its intervals and ``seen`` are
still the whole fight's: the strip fades what does not count and hides nothing.
Group rules keep the whole fight, since their buffs also keep the group alive
and raise what it does to the adds, and so does a fight without a boss or
without a hit on one.

It was judged by the share of the group's damage to the boss that was dealt
with the debuff up, which is what the debuff was worth. The survey
(2026-12-14) took the veteran boss fights of 30 s or more in the split logs of
2026, 1,067 in trials and 448 of four players, Xoryn left out (the damage had
been counted on the Prisms too, which are adds here). For the trial fights in
which at least 5% of that damage was dealt under the debuff, the mean of each
figure and, in brackets, its mean distance from the share of damage::

```
    Veteran trials   damage   whole fight     time hit
    Major Breach       92.0   75.7 (18.5)   85.7  (9.0)
    Alkosh             77.9   43.5 (35.1)   64.5 (14.3)
    Minor Brittle      64.7   50.3 (18.6)   59.4 (10.5)
    Major Brittle      71.9   51.7 (23.8)   65.6 (10.4)
    Off-Balance        31.1   23.1 (10.7)   28.0  (7.0)
    Taunt              91.7   73.0 (19.2)   86.4  (6.0)
```

In the four-player fights Major Breach's distance falls from 23.0 to 10.1 and
the taunt's from 17.2 to 7.4. The time left out is 9% of a trial fight in the
median and 15% of a four-player one, and 10% or more in about half of either
(48% and 60%). In the trials the taunt was up for 25% of it on average and for
88% of the rest: mostly time in which the boss could not be reached. Major
Breach reads over 10 points higher in 305 of 1,051 trial fights and over 10
lower in 3. The length of the pause hardly matters: Major Breach's distance is
8.3 with none bridged and 8.6 to 9.5 at 1 to 10 s, so it is the Armour row's
5 s. Leaving out only the time before the first hit and after the last is not
enough (14.2). The share of damage itself was not taken for the row: it cannot
be seen on the strip, where a bar's length is time, and it stands on the Pen
and crit tab for each player.

The bosses of an ``each`` rule weighed alike until then. But Cloudrest puts up
a Z'Maja for the first 11 s who is hit for about one and cannot be taunted,
and her zero made the taunt read 48% where the tank held the Z'Maja of the
fight for 97%. Weighed alike, the taunt's row in the table is 85.3 (6.8), and
over the 48 fights of a minute or more with Z'Maja it reads 67%, not 89%.

A boss hit only briefly keeps its short time, and does not fall back on the
fight. Of 2,718 fights in which a boss was hit, 42 had 5 s or less of it, 39 of
them fights of under 22 s in which the boss came late or was soon gone. Over
the whole fight Major Breach would read lower in 24 of the 42 and higher in
none, the taunt lower in 8 and higher in 2, by 3 points.

Dead units: the game does not always write FADED for an effect on a unit
that dies or is removed. 124 of the 376 fights ended with a span still
open on a dead or removed mob, and such a span runs into every later fight
of the zone. The engine tells the tracker when a hostile dies or any unit
is removed (forget_unit) and when the zone changes (zone_changed), which
ends those spans there. A player's death ends nothing (player_died, below).

Casters (issue #336): one effect on one unit can be up from several
casters at once, each copy running out on its own, and the log writes a
GAINED and a FADED for each. In a veteran Sunspire log of October 2026
(211,513 effect lines), 2,111 GAINED lines came while another caster's
copy of that effect was on that unit. One span per unit and id, which
any caster's line moved or ended, let the first copy's FADED end the
effect while the other copy was still up: a debuff from two casters at
0-4 s and 2-10 s read 40% of the 10 s where it was up throughout. Each
caster's copy is a span of its own now, and every measurement takes the
union (_measure, _mean_share). The rules are copy_change's, each from
what the logs show:
- A FADED ends its caster's copy, which is what 76,663 of the log's
  77,715 did. 938 came with nothing open. 114 named a caster with no copy
  while another's stood, as caster 0 does (no caster): over three trial
  logs (Sunspire, Lucent Citadel, Dreadsail Reef) caster 0's FADED ended
  a copy of its own 717 times and came with only others' open 389 times,
  one copy standing in 315 of those. The copies standing then were seldom
  ended by their own caster soon after (10 within a second; the unit was
  removed first for 293, and 73 were open at the log's end), so such a
  FADED ends every copy, as any FADED did before.
- An UPDATED naming a caster with no copy came 117 times while another
  caster's copy stood. It is passed over: the effect is up already, and
  the line is no GAINED of a copy of the caster's own. With no copy
  standing (18 times) it opens one, as it always did for a missed GAINED.
- The taunt is the same either way: over five trial logs, 958 GAINED and
  957 FADED of 38254, never an UPDATED and never two tanks' at once, a
  swap being a FADED and then a GAINED.
- A player's death (player_died): over the same five logs, 154 deaths
  with 8,068 copies standing on the dying players. The caster's FADED
  ended 5,452 of them within 0.1 s and 1,051 later, 708 after 30 s or
  more (food, a mythic's buff, which outlast a death); 1,294 ended with
  the player's removal and 121 never. A death is no place to end them
  all, and a copy is not sure to end with its FADED either, so the
  copies standing turn loose: any caster's FADED of the effect on the
  player ends them, as before.
- A copy from an UPDATED with no GAINED seen, a seeded one (seed) and one
  whose caster is not known are loose from the start, and a FADED by any
  caster ends them too; the caster's GAINED makes a copy firm again.
- A copy whose FADED the log missed: in a Sunspire log of May 2026 one
  player's Major Force went out to twelve players at once and its FADED
  was written for eleven, the twelfth out of the logger's range. That
  copy stood through the next fight and into the one after, which read
  100% where one span per unit had read 26%. So a FADED also ends every
  copy its caster has not applied or refreshed for more than twice
  (STALE_FACTOR) the longest a copy of the id has lasted so far in the
  log. Over six trial logs of 2026 (two Sunspire, Lucent Citadel,
  Dreadsail Reef, Kyne's Aegis, Ossein Cage; 565,039 copies of the
  tracked ids) that ended 50 copies of the tracked ids, 49 of which had
  no FADED of their own coming: their caster's next line on the unit was
  a fresh GAINED (25), the unit was removed (15), a FADED ending every
  copy came first (8) or an UPDATED came in the same millisecond (1).
  That is 7,130 s of effect that was not up. The fiftieth had its own
  FADED half a second later. At once the longest it ended 78, 3 of them
  wrongly (12 s); twice leaves room for a copy outlasting any of its id
  seen so far, as early in a log. Over every id, twice ended 356 copies,
  6 of them wrongly (70 s). It acts only at a FADED, after which one span
  per unit had nothing up, so no effect reads less for it than with one
  span per unit. Rules without the learned length failed on the same
  logs: ending every copy applied before the fading one ended 4,905
  copies of all ids, and 4,142 of them had their own FADED later, which
  then named a caster with no copy and ended 2,269 more; ending a copy
  ten times older than the fading copy's life cut 711 copies of the
  tracked ids wrongly for 118 rightly, since one id lasts longer from one
  cast than from another (Saxhleel Champion's Major Force lasts 1 s per
  15 ultimate spent); and ending a caster's copies applied in the same
  millisecond together cut 6,116 wrongly (56,304 s) for 74 rightly, since
  copies from one cast end apart (a death, an aura left, a cleanse).
A ``dots`` rule keeps its own rules (below).

Two ids for one buff (issue #359): Major Courage, Major Force and Major
Slayer are each followed by the one id the game writes whoever gives the
buff, and the game writes a second line beside it under the source's own id
(SOURCE_IDS: Spell Power Cure's 66902, Aggressive Horn's 40225). Either of
the two FADED lines can be missing, and a copy without one read as up until
its caster's next cast, for minutes and through later fights. What 438 logs
of 2026 show, on players, the Trial dummy's own ids left out:
- The source fades and the shared id writes nothing within 50 ms, 5,424
  times. The shared id's next line was a GAINED 5,149 times, nothing more
  came 182 times, and it spoke of a copy still up 93 times (all but one
  beside Ink-Scribe's Verve, 263418). A GAINED says that the buff was down:
  without such a fade before it, 290 of 203,000 of Major Courage's and 616
  of 632,000 of Major Force's came on a copy that stood. So the source's
  FADED ends its caster's shared copy, until the shared id says otherwise:
  an UPDATED or a FADED of that caster's puts the copy back, up to 8 s later
  in those 93, though once 100 s later, out of combat (SharedEnds). 10
  UPDATEDs of Major Berserk's shared id were no such word. Another caster's
  copy was up, and the game writes a new cast so then: each came with its
  source's GAINED. None of Major Force's 79 had another's copy beside it.
- The source fades and the shared id is refreshed within 50 ms, 1,921
  times. Its next line was a GAINED 10 times: something else holds the
  buff, and the copy stays.
- The receivers' hits agree where they can tell. Major Force is critical
  damage, so their critical hits were set against their plain ones, 4 s on
  either side: 0.934 of before where both ids fade (3,451 moments), 0.909
  where the source fades alone (65; 95% 0.874 to 0.943), 1.009 where the
  shared id is refreshed (9). Major Courage moves hits by 2%, too little to
  tell its 378 moments from no change.
- The shared FADED came just after the source's some 6,600 times, 3 of them
  with another caster's copy up, and a refresh only after it 7,800 times, 54
  of them so. Read as the line of a caster with no copy, such a FADED would
  end the other's too, and the UPDATED open none.
- A cast taken again is written first, and the last one's FADED more than
  50 ms after it 58 times. The shared copy was up in 4 of them and stood on,
  so a source's FADED that names an earlier cast ends nothing.
- A source's own id is no measure of the time the buff was up: 40225 stood
  for up to 35 minutes where it lasts 14 s at most. On 34,785 readings of a
  player in a fight the sources of Major Force were up for 118,000 s with
  the shared id down, and 800 s of that was within the time they last.
  pen_crit followed 40225 and 154830 beside 61747 until then.
Of the copies whose caster's next GAINED found them still standing, 4,194 of
Major Courage's are 90 now and 1,320 of Major Force's 63. A FADED for a copy
already ended, the mistake the other way, went from 83 to 82 and stayed at
66. Major Slayer had this fault 3 times in all. Of 8,449 fights of 10 s or
more, the row's label falls by over 10 points in 227 for Major Courage, 159
for Major Force and 4 for Major Slayer, to 0 in 55 of them, and rises in none.
A rule on Major Berserk's shared id ran on in the same way. Beside the strip,
which followed that buff's sources too until issue #423, 554 of 19,000 readings of a player in
a fight were over 10 points too high, and 2 are now. Such a rule sees
werewolf form only if it names 267420: without it 360 readings are over 10
points too low (353 before).

A FADED of the shared id that names another cast than the copy's is still an
end. Major Slayer's alone does that, 8,581 times, and all of them are the
Trial dummy's (caster 0), which writes its new cast before the old one's
FADED. Passing those over kept the dummy's buff up through the trial that
followed, in 17 fights of two logs.

Seen or expected (issue #13): an item is shown, as a row of the timeline
strip and in the copied text, when its effect was on a unit in scope
during the fight, or when its rule is ``expected`` in the fight's group
size: ``solo`` (one player), ``small`` (two to four) or ``large`` (five or
more), counted from the players who were at the fight (presence.py);
``expected`` alone, or ``all``, is every size. An expected rule whose
effect never came reads 0% on an empty row, so a missing Major Courage in
a trial stands out; a rule that is neither seen nor expected is left off.
The survey behind the defaults (2026-10-10, every tenth split log by name
within 1.5 GB: 13 logs, 196 fights of 2026): of the fourteen default
items, the number reading 0 per fight averaged 13.0 in the three solo
fights, 10.0 in the 71 four-player fights and 5.9 in the 122 trial fights.
In the trial fights the six group buffs were there most of the time
(Major Courage 96%, Lucent Echoes 86%, Pearlescent Ward 82%, Major Slayer
71%, Major Force and Powerful Assault 52%), in the four-player fights
mostly not (Pearlescent Ward 54%, Major Courage 38%, Major Force 21%, the
other three never), and the taunt in 70 of 71 four-player fights and every
trial fight. So five of the six group buffs are ``expected large``, the
taunt ``expected small large``, and the boss debuffs and Crux nothing:
they depend on who is in the group, and show when they happened. Major
Breach is the exception among the debuffs (below).
Powerful Assault was expected too until issue #48: the set's buff is
usual in a trial group, but no role has to bring it, so a fight without
it is not a mistake worth a red 0% row, and its rule shows when the buff
was seen, like the debuffs (tracking version 4 takes the words off a
saved line again, see upgrade_rules_text). The tracker alone, without the
engine's units, knows no group size and shows every item.

How much of the group had it (issue #652): "was it up?" is a poor question
of a buff that reaches six players at a time, as Powerful Assault and the
sets that give Major Slayer do. In 57 trial boss fights of 30 s or more, from
seven logs of November and December 2026, Powerful Assault was up on somebody
for 79% of the fight in the middle case and on 41% of the group on average,
Major Slayer for 54% and on 31%; in one fight Powerful Assault was up 69% of
the time and on 17% of the group. Exactly six had it for 35% and 49% of the
time it was up. So these two default rules are ``each``, and an ``each`` rule
on the group keeps, beside its figure, how many had the buff moment by moment
(_counts), which the strip draws by height. The figure is the average of
that as a share of the group, so the row and its label cannot disagree, and
its text ends in OF_GROUP: 41% of a group is not up 41% of the time.
- The group is the one the strip hatches a row against (issue #499): the
  players at the fight who are grouped with the logging player, and that
  player. Not a companion, nor a stranger who fights beside them. A member
  who comes back on another unit id is one player still, on another
  character too. Their number is also the group size that says whether the
  row is ``expected``: a player alone among five strangers is no large
  group. A member who leaves the group in the fight was of it, buff and all.
- Everyone counts for the whole fight: the dead, who have lost the buff, and
  the tanks and healers too. It is the share of the group and not of its
  damage, for which there is the Credited DPS tab (credit).
- A player alone has an uptime and no share.
- The other group rules keep asking whether the buff was up on anyone (issue
  #425 is about them).

Elemental Catalyst (issue #53): the set's three weaknesses (Flame 142610,
Frost 142652, Shock 142653; critical damage taken up 5% each, as pen_crit
values them) are one default rule on the boss, shown when someone applied
them and not expected. The set is an alternative to Lucent Echoes for a
group's critical damage, run where Echoes is not, so a group running it
should see it; in these logs it is rare. Every split log of 2026 (891 log
files with a fight, 607 of them veteran trials): the weaknesses appear in
4 files, two Kyne's Aegis sessions (three files are the splitter's copies
of one), both also running Lucent Echoes, which 515 of the 607 trial logs
have; no dungeon or arena log has them, and none of the 92 trial logs
without Echoes has Catalyst instead. In the two sessions the wearer was a
DPS in January (22 of 24 fights, median uptime 53%, all three weaknesses
up together 7% of a fight) and a tank in May (one fight, 78% and 51%): the
rule's uptime, any weakness up, is well above the time the full 15% is in
effect, one weakness being the usual state. A measure counting the ids up
at once, and a way to say a group needs one of Echoes and Catalyst, are
left for when the logs show the set in use.

Major Breach (issue #243): 5,948 off the target's Physical and Spell
Resistance (pen_crit.DEBUFFS, Combat Metrics' value), more than any debuff
the app values but Roar of Alkosh's 6,000, and a group brings it about as
reliably as a taunt, so it is the one boss debuff that is ``expected``,
``small large`` like the taunt. The rule's ids are pen_crit's, the Trial
dummy's own 120010 among them (a test keeps the two lists equal). The
survey (2026-11-21): the newest split log of every veteran trial (13),
veteran dungeon (36) and arena (4) and an Infinite Archive run, 54 logs of
January to November 2026 and 1,484 fights, replayed with the rule. Major
Breach was on the boss in 115 of 117 large-group boss fights and 339 of
356 small-group ones, on the pack in 198 of 205 large-group trash fights
and 622 of 751 small-group ones, and almost never solo (3 of 8 boss
fights, 1 of 47 packs), which the rule leaves out. In boss fights of 20 s
or more it was missing in 2 of 114 large-group fights (two Halls of
Fabrication wipes) and 8 of 269 small-group ones; a tank applied most of
it in 192 of 313 large-group fights and 677 of 961 small-group ones. Being
expected, it adds a red 0% row to 155 of the 1,429 group fights: 129 of
them small-group trash, 73 under 10 s, where the taunt was already
missing in 90; 59 are the Infinite Archive run, two players and no tank.
The taunt gives 219 such rows over the same fights, the two together 269.
Minor Breach was on the target in 1,392 of the 1,429 and is an example,
not a default: nothing measured says a group misses it.

A rules text saved before a default was added keeps only what was saved,
so a new default reaches a fresh install alone unless an upgrade step
adds it: the maintainer's own text, saved at version 5, had no Elemental
Catalyst line two releases after #53 made it a default. Version 6 gives a
saved text the Major Breach and Elemental Catalyst lines (ADDED_IN_6) when
it has no rule of that name, a commented-out one or one that does not
parse included, since a line the user switched off or mistyped stays
theirs (upgrade_rules_text). A Catalyst line the user deleted since 0.13.3
comes back once: a saved text cannot tell a deleted line from one it never
had, and the next Save stores version 6, after which a deletion sticks.

Major Brittle (issue #421): the game writes it under an id of its own,
145977, whoever gives it, beside the id of what gave it: 263825, a
Warden's Tundra's Maw, or 167681, the Nunatak set's. The default rule
followed 263825 alone until tracking version 7, so a fight whose Major
Brittle came from the set had no row. The survey for issue #356 (2026-12-14) replayed
392 logs of 2026, 7,998 fights: 1,372 had Major Brittle under one of the
three, and 123 of those drew no row, 43 of the 463 veteran trial boss
fights of 30 s or more among them; 18 more read over 10 points too low.
The rule follows 145977 alone now, as Minor Brittle's follows 145975:
- It was up in all 1,372 fights, and the two sources beside it raised the
  figure by more than a point in one, by 1.1.
- Its lines are whole. Of its 43,860 GAINED in 436 split logs each named its
  caster, and all but one came with a source's within 50 ms. Two found the
  caster's last copy still open, so it does not run on as Major Courage's
  and Major Force's own ids did (issue #359).
- A source's id beside it would have drawn each cast twice, the hover naming
  it on two lines, until issue #423 made one bar of them (below).
A saved Major Brittle line that still names 263825 alone is given 145977 in
its place, whatever else the user wrote on it: the id was the default's
choice, and a line made ``expected`` would otherwise read a red 0% with the
debuff up. A commented-out one is changed too, since the saved version
would keep the step from running once the line is switched on again.

The only source of rows (issue #423): until tracking version 8 the strip drew
seven effects from a recorder of its own, first on their side and in a fixed
order: Major Courage, Force, Slayer and Berserk, Powerful Assault, Major
Vulnerability and the taunt. A rule of the same name had no row, so moving
it, changing its ids or deleting it did nothing there, and Major Berserk and
Major Vulnerability, rows without a rule, were missing from the copied text.
The recorder is gone, and the two are default rules. What had to hold was that
the rows read as they did. The survey (2026-12-15) ran both side by side over
392 logs of 2026, 7,501 fights of 10 s or more:
- Major Courage, Force and Slayer and Powerful Assault never differ by over 10
  points of the fight. Major Vulnerability is that much lower in 14 of 3,323
  fights and the taunt in 19 of 6,041, every one without a boss: the debuff
  landed before the log had said that its target was hostile, and the rule
  takes no line on such a unit. The copied text has always read so.
- Major Berserk needs two ids. 61745 is the one the game writes whoever gives
  the buff, and alone it reads over 10 points too low in 298 of 2,936 fights.
  Nearly all of that is werewolf form, Major Berserk for as long as it lasts:
  its copy of 61745 outlasts every other, so another caster's FADED ends it as
  a stale one, and a form taken while another's copy is up gets no GAINED. The
  form's own id, 267420, is whole. With the two, no fight is over 10 points
  too low and two, of one log, are that much too high: another player's cast
  ended on a werewolf, the shared id was refreshed for the form (issue #358),
  and the caster's copy of it then outlasted the form with no FADED. The
  recorder had a rule for that, which two fights do not justify here. The
  other sources' ids add nothing: each ends its caster's copy of 61745 already
  (issue #359, above).
- Major Vulnerability needs only 106754, written beside every source's own:
  with the sources named too its figures are the same in every fight.

A row's bar is one caster's effect on one unit, under whichever of the rule's
ids (_bars). The recorder joined its bars and the rules did not, so a cast the
game writes under two ids, as 48% of Major Breach's gains are, was drawn
twice, named twice by the hover and counted as two spans by the summary. Gaps
of up to MERGE_GAP_MS are joined too: some refreshes are written as a FADED
and a GAINED, and Major Force came in 676,482 spans that make 92,928 bars. It
is done after the measuring, so no percentage moves. Spans of a stacking rule
stay as they are, since their bars have a height each.

The default order is that of the buff paper (issues #335 and #356): what an
effect adds to a trial group's damage as kept up, the taunt above the debuffs
as nothing works without it, and last what the paper could not measure. It is
the order of the paper's version 0.7. In 0.8 Major Berserk stands above Major
Force and Lucent Echoes, three that are too close to rank. The
order of a saved text is the user's once they have edited it. One nobody
edited would keep the old order for good, so version 8 replaces it
(DEFAULTS_BEFORE_8): every default text since 0.9.0 ends as those rules after
the earlier steps.

The Trial dummy keeps Major Breach on itself from its spawn (its own
120010, pen_crit's TRIAL_DUMMY_DEBUFFS), and a session begun later never
sees it applied, so a group parse there would read a red 0% while the
Armour row credits it in full: the engine opens a span of 120010 on the
dummy from the fight's start before the snapshot (EffectTracker.seed).

Touch of Z'en (issue #27): the game never writes its stacks. Every
EFFECT_CHANGED line for 126597 carries a stack count of 1 (3,577 lines in
four 2026 trial logs), refreshed as a FADED and a GAINED in the same
millisecond each time the wearer applies a damage-over-time effect.
Combat Metrics derives the count instead (LibCombat's UpdateZenData):
while the player's own Z'en is on a unit, the number of that player's
effects on the unit whose ability type is damage, GAINED up and FADED
down, at most five, 0 being a reading (Z'en up, no bonus). The ``dots``
measure does the same for every wearer the log shows. The log has no
ability type, so an effect counts as damage over time when its ability id
also ticks as DOT_TICK or DOT_TICK_CRITICAL (EffectTracker.dot_tick): on
those four logs that picks out Burning, Poisoned, Hemorrhaging, Roar of
Alkosh and the class and weapon DoTs, and leaves out Off-Balance, Breach,
Brittle and the other debuffs that deal no damage. A ground area such as
Stampede ticks without an effect on the target and counts for neither.
Each wearer's Z'en is their own span (two wearers on one boss do not end
each other's), and the reading at a moment is the highest count among
them, as for ``stacks``.

A line that starts with ``$`` is a HyperTools export string, pasted as
is: HyperTools (the in-game tracker addon) serialises a tracker as nested
``$...&`` records, and its name, ability ids and target ("Yourself",
"Group", "Boss", "Current Target") become a rule here; ``stacks`` or
``on <scope>`` after the string override what it says, and ``expected
<sizes>`` after it applies to every rule it gives.

What the logs carry (nine trial and dungeon logs of 2026): the stack
count is EFFECT_CHANGED's second field and changes arrive as UPDATED
lines, so stacks are read on GAINED and UPDATED; Off-Balance on a boss
comes under several ids at once (45902 for most sources, 62988 for
Elemental Blockade, 39077, 34733, 20806, 130139), so a union is needed,
and its uptime on a trial boss was 4 to 28% per fight; Crux stacks to 3
on the Arcanist alone; a pet-applied buff (a Glyphic's heal, Major
Protection from a netch) is applied to players like any other and needs no
special case, since only the target's kind is looked at. Replaying the
bundled examples through two of those logs (Sunspire, Kyne's Aegis):
Off-Balance on the boss 12 to 28% per boss fight, to the decimal what an
independent scan of the lines gives; Crux on the logging Arcanist a mean
of 1.5 to 2.9 with a peak of 3 in every fight.

### EffectTracker

*[src/effect_rules.py:1372](../src/effect_rules.py#L1372)*

Open and closed spans of each rule's effect on each unit in scope,
with the stack count, the unit's kind and the caster, in raw log
milliseconds; snapshot() reads a fight's window out of them, as the
timeline recorder does.

Each id of a rule runs its own span on a unit, and so does each
caster's copy of it (copy_change), so neither overlapping ids nor
overlapping casters cut each other short, and the measurement merges
them. A span is closed by its caster's FADED, by a stack change (one
span ends, the next begins), by the unit's death or removal
(forget_unit: the game does not always write FADED for a corpse's
effects) or by a zone change for hostiles and pets (zone_changed: unit
ids are handed out afresh). Closed spans are pruned once the fight
they belong to has been published.

### EffectTracker.snapshot

*[src/effect_rules.py:1700](../src/effect_rules.py#L1700)*

One entry per rule for the fight window: name, scope, kind, what
it was measured on ('units': the scope, or 'mobs' for a hostile
rule in a fight without a boss), the uptime percentage, the mean
and peak stacks while up, how many of the pack's mobs it reached
and how many there were, the text the uptime line shows, and
fight-relative intervals for a timeline.

*units* is what the engine knows of the fight's units, unit id ->
(kind, since_ms, gone_ms): the players ('self' or 'group'), and the
hostiles the group hit ('boss' or 'enemy') with the log time each
was added and the time it died or was removed, None when not in
the fight. It says whether the fight had a boss, which mobs make
up the pack, and the window an ``each`` rule measures each unit
over. Without it (the tracker alone) the spans tell: a span on a
boss means a boss fight, and a unit is measured from the fight's
start to its death as forget_unit reported it, or the fight's end.

*hits* is the group's damage per log second on each unit, which the
engine keeps beside them: in a fight with a boss, a ``boss`` rule's
figures are over the time the group was hitting a boss alone
(boss_hit_window, issue #422), an ``each`` rule's over the time it
was hitting each, and 'fight_pct' is the uptime over the whole
fight. An item without that key was measured over the fight: any
other rule, and any in a fight in which no boss was hit. 'seen' and
the intervals are the whole fight's either way.

*group* is the players of *units* who are in the logging player's
group, and *player_of* gives the unit a player is known by for any
they had in the fight, on whichever character: what an ``each`` rule on the group counts
("How much of the group had it", above). Its item has 'players', how
many they are, 'reached', how many of them ever had it, and
'counts', [start ms, end ms, how many had it] in order of time, the
time nobody did left out; that of a player alone has none of the
three. Without *group* all the players of *units* count. With nobody
of it there, the rule reads as one on anyone does.

### CombatEncounter.fight_units

*[src/esolog_tail.py:1471](../src/esolog_tail.py#L1471)*

What effect_rules measures a fight's rules on, unit id -> (kind,
since_ms, gone_ms): the players ('self' or 'group') who were at the
fight (PlayerInfo.was_there, once ESOLogAnalyzer._players_there has
noted it: their number is the group's size), and the
enemies (group_enemy) the group hit in this fight ('boss' or 'enemy',
by the game's flag less boss_units' exceptions) with the log time each
was added and the time it died
or was removed, None when it was there throughout. Enemies carry
over from fight to fight within a zone, so a boss that only stands
in the list, dead since the last pull, is not a boss of this fight:
it has to have been hit.

### AppConfig.reload

*[src/app_config.py:504](../src/app_config.py#L504)*

Read the file over DEFAULTS. A rules text saved before the uptime
line's group buffs and taunt became rules (tracking.version absent,
0.8.0 and earlier) kept only the user's own additions, so the line
would lose those items on upgrade: the missing ones are put in
front of it, by name, so a rule the user had already written under
the same name stays theirs. A text saved before version 3 then has
the default rules that are expected given their ``expected`` words
and Touch of Z'en's ``stacks`` turned into ``dots``, by name (upgrade_rules_text:
a renamed or already-flagged line is left alone), so a trial fight
still shows a missing group buff at 0% after the upgrade. A text
saved before version 4 has the ``expected large`` that version 3
put on its Powerful Assault line taken off again (issue #48: the
one default no longer expected). A text saved before version 5 has
the default Crux line commented out (issue #80). A text saved
before version 6 is given the Major Breach (issue #243) and
Elemental Catalyst (issue #53) defaults it has no rule of, since a
new default otherwise reaches fresh installs alone. A text saved
before version 7 has a Major Brittle line that names 263825 alone
follow the debuff's own id, 145977, instead (issue #421). A text
saved before version 8 is given the Major Berserk and Major
Vulnerability rules, whose rows were built in, or the new defaults
whole if nobody had edited it (issue #423). A text saved before
version 9 has its Powerful Assault and Major Slayer lines measure
``each``, how much of the group had the buff (issue #652). Nothing is
written back; the version is saved with the next Save, and every
step is harmless to repeat.

The timeline strip's old switch (experimental.buff_timeline, until
issue #25 made the strip the only view of the rules) is dropped
here, so the next Save leaves it out of the file.

## The settings file: what was typed by hand, damage, two copies of the app

### src/app_config.py

*[src/app_config.py:1](../src/app_config.py#L1)*

Application configuration: a JSON file in the per-user config directory.

Human-readable and toolkit-independent (usable by the engine without Qt).
The installer's uninstall step leaves it in place.

A value of the wrong kind. The file can be edited by hand, and up to 0.85.1
whatever stood in it was taken over the default: a list for the log's path, a
word for a number. Every setting tried with 14 values of all kinds (issue
#491): ten kept Settings from opening, which is where a player would put them
right, three of those kept the engine from starting as well, and a list for
the log's path kept the window from opening at all. Two did harm without a
word: a switch is on for any text, so ``"delete_original": "false"`` deleted
the log once it was archived, and an age of -1 week is one that every split has
passed (of ten made-up ones, nine were to go to the Recycle Bin, all but the
newest session's). So each value is held against its default as the file is
read, in the one place all readers share, and not at each of the hundred places
that read one:

- A text or a path is text, a number is one from 0 to LARGEST (a spin box can
  hold no more), a switch is true or false, a section is a section. A number in
  quotes, 1 and 0 for a switch, and null or an empty text are read as they were:
  null is a setting left out for most, off for a switch and no rules for the
  rules. A switch may be one of SWITCH_WORDS, which now mean what they say.
  What only happened to work no longer does: 2 for a switch that is on, false
  for a folder left blank, an empty list for no rules.
- What is none of these gives way to the setting's default, and is kept in
  AppConfig.wrong for the window to name (MainWindow._tell_settings).
- No job that zips, deletes or archives runs on a default that stands in
  (AppConfig.usable). Its switch may be right and on beside an age or a size
  that is not: "5 GB" for the archive's size would have had the log archived at
  the default 1 GB and deleted, and "104 weeks" the splits of the second year
  put in the Recycle Bin. Up to 0.85.1 both raised, which left the job out as
  well (found by the review of PR #629). For the same reason what these jobs go
  by is a whole number (WHOLE_FROM), and an empty text is none: "1.5" weeks, read
  as a number and cut to 1, had a split of eight days deleted, and the default
  stood in for an age of 0. Nor is one with a dot, though it be whole: much of
  Europe writes five thousand as 5.000, which JSON takes for 5, and the log
  would be archived at 5 MB.
- The file keeps what was typed. The app saves as it closes, so without that a
  list of twenty rules would be gone with the first start that could not read
  it. The value goes when its setting is given another one, by a Save in
  Settings for all of them.
- What the app keeps for itself (OWN) falls back without a word: nobody typed
  it, and there is no place to put it right. But for the log's size at its last
  archive (MARKER), which a job goes by: at 0, all of the log is new since.

A file that is no settings file. One comma too many, or a file cut short, and
up to 0.85.1 every setting was at its default without a word, and the close
wrote the defaults over the file: the log's path, the rules and the folders
were gone. Now it is kept beside itself, as config.json.bad-<time>, before
anything is written, and the window says so (AppConfig.unread, or .noted when
it was damaged as the app ran). A file with the byte order mark that Notepad
can put in front is a settings file.

A file that another program holds (a sync, a virus scanner) is tried again for
a second. If that does not help, the app runs on the defaults, says so, and has
nothing to write over the file with: see the next point. So it does with a
damaged file that somebody has put right by the time Settings is opened
(look_again). In all of these every setting is a default that stands in, so no
job runs by itself (AppConfig.usable).

A save. The app used to write all it had read at its start, with its own
changes in it, over whatever the file had become since. So of two copies of the
app the last to close won, and a file corrected by hand while the app ran went
back to what it was. Now a save reads the file first. Each setting that is
another there than when this copy last read or wrote it, or is there no more,
is somebody else's choice, and stays so, unless this copy has changed the same
one since. The rules and their version are one choice: a text saved under
another version is given rules by the next start, or not given them.

This copy goes on with the values it has: its engine and its pages were made
with them, and the next start reads the others. So a value of the wrong kind
that is put right in the file while the app runs still has a default standing
in for it here (AppConfig.wrong), and its jobs wait until the next start or a
Save in Settings. Taken for right at once, "104 weeks" corrected to 104 had the
splits deleted at 52 (found by the review of PR #632).

What two have chosen can meet in a job that neither chose. One copy has deleting
switched on for the folder it shows, which Settings asks about, and the other,
which shows it off, is given another folder and asks nothing: the next start
would have deleted the splits there. A file held at the start does the same with
one copy. So a save leaves such a switch on only beside a log, a folder, an age
and a size that this copy, or the file, has it on for (SWITCHES). If not, it is
switched off in the file and here (found by the second review of PR #632).

Two saves in the same few milliseconds can still cross: of four copies made to
save every 30 ms, one lost its last choice. People at two windows do not get
there, so there is no lock over the copies.

What a save had to do to the file is said (AppConfig.noted), and by the next
start as well: most are found by the save that closes the app, with nobody left
to read it. It goes to the next start in the file itself (NOTE), where every
copy leaves it until a start has read it, or a Save in Settings has answered it.

A save that fails (a full disk, a file held or read-only) was silent. It is
now tried three times, from the reading on, since an editor that held the file
may have written it. It says so for as long as it lasts (AppConfig.unsaved), and
is tried again by the window every half minute (MainWindow._watch_settings).
The new text is on the disk before it takes the old file's place, so a crash or
a power cut leaves the one or the other, not a file cut short.

## Taunts

### Taunts

*[src/esolog_tail.py:116](../src/esolog_tail.py#L116)*

The game puts one Taunt debuff on a taunted enemy whatever skill taunted, and writes a TAUNTED combat event that shares its cast tracking id with that skill's own cast and hits, which is how the skill is known: no list of taunt skills is needed, and a skill logged under another id (Destructive Clench with an ice staff is logged as Frost Clench) is matched to its bar slot by the icon the two share (mark_taunt_slots). The debuff's spans on each enemy give the uptime line's Taunt item through the default rule ``Taunt = 38254 on boss each`` (effect_rules): each boss's time under a taunt out of the time the group was hitting it, the pack's mobs out of their time in a fight without a boss. Checked on 1,361 taunts in twelve logs of October 2026.

### mark_taunt_slots

*[src/esolog_tail.py:615](../src/esolog_tail.py#L615)*

Put 'taunt': True on each bar slot the player taunted with: the slot
whose ability id a taunt names, or, for a taunt logged under an id no
slot has, the slot that shares its icon (Destructive Clench taunts as
Frost Clench, a separate id with the same icon).

## What a boss is: the game's flag and its exceptions

### src/boss_units.py

*[src/boss_units.py:1](../src/boss_units.py#L1)*

What a boss is: the game's flag, and the units that carry it without being
the fight's boss (issue #67).

The encounter log flags a boss on its UNIT_ADDED line (isBoss, the sixth
field after the unit id), and the engine takes that flag as the word on
what a boss is: EnemyInfo.is_boss feeds the boss damage and boss dps time
(damage_stats), each player's boss share, the ``boss`` scope of the tracked
rules (effect_rules), the targets of the penetration figures and the
Armour row (pen_crit), and the damage window's boss-only switch. The flag
is the game's own boss health bar: it is reliable in dungeons and trials
(Z'Maja and her shade, the Lucent twins, Opulent Ordeal's three, every
dungeon boss), and the only boss definition that needs no list.

It is wrong for a few units. In Lucent Citadel the gauntlet before Xoryn
is one combat with him: the group hits five Defense Prisms (2,910,773
health, 10 to 20 s apiece) and Baron Rize (13,971,720, hit for 21 to 41 s
at about 110 s in) before Xoryn (69,858,576) is added a median 435 s into
a median 549 s fight, and all three carry the flag. Read as bosses, the
boss dps time of a Xoryn pull ran from the first hit on a Prism to the end
(a median 531 s of 561 s over 23 full pulls in 899 split logs) and divided
his damage, the Baron's and the Prisms' together; every player's boss
share counted Prism and Baron damage; a boss-scoped rule was measured on
every Prism (the taunt's ``each`` averaged over seven units); and the
penetration figures weighed the Prisms' seconds. In Kyne's Aegis the Sea
Adders of Yandir the Butcher's fight carry it too (4,657,240 health, 8%
of Yandir's, hit for about 22 s in every one of the 32 Yandir fights
logged), so the taunt was averaged over Yandir and his adders and 10% of
the "boss" damage was adder damage.

A survey over every split log on the maintainer's machine (899 logs,
9,177 fights, 2,943 that hit a flagged unit, 2026-01 to 2026-10;
scripts/survey_boss_flag.py) found no other flagged unit under a tenth of
its fight's largest flagged unit: after the Prisms (4%) and the adders
(8%) the next lowest is 20% (Baron Rize against Xoryn, and one Dreadsail
Reef pull of the Reef Guardians), then Spindleclutch's chain-pulled bosses
at 23% and Cloudrest's Shade of Z'Maja at 40%, all bosses in their own
right. The issue offered a rule instead of a list, a flagged unit under a
tenth of the largest flagged unit of its fight being an add. The survey
shows the threshold would hold, but the rule cannot be applied where the
flag is read: the largest unit, Xoryn, arrives seven minutes after the
Prisms, the tracked rules keep each span's unit kind from the moment the
effect was recorded, and the damage record keeps per-ability rows for the
bosses alone, so the fight would have to be re-kinded at its end. It would
also make the Prisms bosses on the 15 gauntlet wipes at the Baron (21% of
him) and on the wipes at the Prisms alone. A bundled list of monster ids
is read once, on the UNIT_ADDED line, so every consumer agrees.

Baron Rize is on the list, against the issue's first thought (he has a
name, a health bar and a phase of his own). The boss dps time runs from
the first hit on any boss to the last (Combat Metrics' GetBossTargetDamage,
see damage_stats), so with the Baron a boss a Xoryn pull's boss dps time
would still have been a median 446 s of 561 s, the Baron's half minute at
110 s stretching it over the gauntlet, against 129 s with him an add. The
other way out, a union of each boss's own hit window, would have changed
Nahviintaas, who lands as a new unit each time, in 27 of 136 Sunspire
fights, away from Combat Metrics' figure for a fight with one boss. A
wipe in the gauntlet before Xoryn is therefore a fight without a boss,
still named after the Baron when he took the most damage (the name follows
the most damaged hostile, flagged or not); removing his id from the list
reverses the choice.

Combat Metrics counts these units as bosses, since it reads the same boss
health bar, so its boss figures and this app's differ on Xoryn and Yandir
pulls, by design. A new trial can bring a new unit of this kind; the
survey script lists every flagged unit by zone with its health as a share
of the fight's largest, and a line here is all it takes.

## Names for known multi-boss encounters

### src/boss_encounters.py

*[src/boss_encounters.py:1](../src/boss_encounters.py#L1)*

Stable names for known multi-boss encounters (issue #354).

The engine resolves the named bosses damaged in this fight by monster id,
before the pull's damage-share filter. One member identifies its pair;
another named boss makes the fight ambiguous and keeps the old title.
Legacy history rows lack monster ids, so explicit, zone-scoped member names
identify their encounter without rewriting the stored individual boss.
No member's damage, health or death is inferred. The list names the fights,
and the kill or wipe verdict asks about every member of it (pull_outcome,
issue #382). That rule was made for twins that get up again while the other
lives: check a pair's verdicts against its logs before adding it here.

Why a name of their own: the title was the boss that took more damage,
which is close to a coin toss. Of the maintainer's fights with both twins
over the pull's 10% line, Lucent Citadel's 64 were titled Zilyesset 38
times and Count Ryelaz 26, and one night of 22 Maw of Lorkhaj pulls read
Vashai on 10 rows and S'kinrai on 12. Their veteran kills were filed 24 and
17, and 4 and 2.

Why a list and not a rule: joining whatever bosses a pull names would also
join chain pulls of separate bosses, a boss with its next phase and a boss
with its helpers. Over 430 split logs (10,468 fights), 435 fights in 49 sets
of names had two or more bosses over the 10% line. Equal maximum health
finds every pair of twins, and trios, arena waves and others with them.

The monster ids are the logs' own: each twin kept one id in every log read,
50 splits of the two trials, veteran only. With these two pairs the replay of
435 logs (9,986 fights) titled 98 fights after a pair, all of them fights
one twin had named before, and changed no other title.

Ossein Cage's Jynorah and Skorkhif came later, from five veteran pulls in
as many logs of March to December 2026, all kills: three were titled Jynorah
and two Skorkhif. Neither was seen to get up again: each has one death line,
2.7 to 10.4 s from its twin's. They are here because the verdict of one
boss is wrong for them too: with the twin that took more damage dead and
the group wiped by the other, the pull would read as a kill, as Ossein
Cage's Shapers of Flesh did. No log has such a wipe, and the five kills stay
kills, each twin last seen at 0. They are not their trial's last boss.
A twin of theirs that died out of the log's sight, last seen above 2% with
no death line, leaves the pull ``Left`` or ``Lost sight`` on purpose: the log
did not show that kill, and a group that walked away looks the same.

Dreadsail Reef's Lylanar and Turlassil (issue #462) are its first bosses, not
its last, and one encounter: 134 fights in 27 logs of January to November
2026, one of them normal, with the same two ids at both difficulties. The
maintainer's history had 107 of their fights, 56 filed under Lylanar and 51
under Turlassil, and their 19 veteran kills 13 and 6. Each of the 20 kills
has one death line per twin, 3.4 to 22.7 s apart, both last seen at 0.
Neither got up again after a death line. Part way through 63 of the fights
one of them heals to 65%, once, and in the normal kill it did so from 0 with
no death line before it. In one pull Lylanar died with Turlassil at 3.6%,
the twelve players died and the pair was pulled again 36 s later: a wipe
already, since Turlassil had taken more damage, but the other way round it
would have read as a kill. The replay of those logs named 109 fights after
the pair, copies of one log among them, and changed no verdict.

Halls of Fabrication's Hunter-Killer Negatrix and Hunter-Killer Positrox
(issue #462) are its first bosses: 7 logs of January to September 2026, two
of them normal. The maintainer's history filed their 7 veteran kills 6 under
Positrox and 1 under Negatrix, and 3 of the 7 were wipes: Positrox down (two
with a death line, one at 0 with none), Negatrix at 35 to 78%, and 11 or 12
of the 12 players dead. A twin left standing as the group wipes goes back to
full health. With the pair here those three read as wipes; the six kills in
the logs, four of them veteran, have both twins at 0, and a death line of
each 35 to 92 s apart in the veteran ones. Neither got up again after its
death line. The replay of those logs named 18 fights after the pair.
Their title is their own, Hunter-Killers Negatrix and Positrox: the members' names
joined are 49 characters, which the fight list cuts to 'Hunter-Killer
Negatri…' in its default width, as if it were Negatrix alone, and to
'Hunter-Killer …' at 200% text. The maintainer chose the short form.

Hel Ra Citadel's Yokeda Rok'dun (54388) and Yokeda Kai (57200) are not here,
on purpose. The game splits the group between the two, and the log sees
little of the half the writer is not in: of 8 runs in 9 logs, all kills, 5
saw one Yokeda's death line and last saw the other at 40 to 58% with none.
As a pair they would read as Left, since a twin last seen up with no death
line is no kill (pull_outcome, Known twins), and they are titled after the
writer's Yokeda as before.

## What counts as damage

### What counts as damage

*[src/esolog_tail.py:133](../src/esolog_tail.py#L133)*

A hit on an enemy is written with one of several results, and the dps figures sum the hit value of these: DAMAGE and CRITICAL_DAMAGE (direct hits), DOT_TICK and DOT_TICK_CRITICAL (each tick of a damage-over-time effect), BLOCKED_DAMAGE (what got through a blocking enemy) and DAMAGE_SHIELDED (what an enemy's damage shield absorbed). That is the set Combat Metrics (LibCombat) sums for damage done, and matches ESO Logs, which counts absorbed damage as damage done. Not counted: IMMUNE (the log writes a hit value the target never took), REFLECTED, FALL_DAMAGE, and the overflow field (overkill past the target's remaining health; Combat Metrics drops it too). Until 0.9.2 only the two direct-hit results counted: measured on 29 of Chris's split logs (990 dungeon and arena fights, 34 trial fights) the ticks were 26% of all damage dealt, and the top player's dps in a boss fight of a minute or more was understated by a median 35% in dungeons and 52% in trials, up to 79%. Shield absorbs were 2% and blocked hits 0.2%.

### CombatEncounter.group_enemy

*[src/esolog_tail.py:1404](../src/esolog_tail.py#L1404)*

The unit *unit_id* when it is an enemy of the group, else None:
hostile, never a companion, and never a unit that had a player
owner. Every reading of "the group hit or met an enemy" asks
here: the damage figures, the fight's enemies (fight_units),
whether a fight carries on (ESOLogAnalyzer._note_enemy_hit), the
opener, and whether a combat met an enemy at all.

Design: A player's own unit is never an enemy (issue #535). The
log turns two kinds of the group's own units HOSTILE. A Resonating
Glyphic is added as its caster's NPC_ALLY and is HOSTILE within
60 ms, the same player still its owner, so that the group can hit
it: of its 150,000 health the group's hits take 105,000, and in
one log 17 of 18 were at 0 within 0.3 to 2.0 s. And a pet at its
end turns HOSTILE as its owner drops to 0, before its
UNIT_REMOVED. The opener had always left out a unit a player had
owned. The damage figures, the fight's enemies and the memory of
the enemies last hit asked only whether a unit was hostile, so
hits on a Glyphic were damage done, with a row of that name in
each hitter's targets. Measured over the 444 split logs of
January to December 2026 (39.6 GB, 11,410 combats): of 154.8
billion damage by the group on hostile units, 58.0 million was on
units a player had owned, every hit of it on a Resonating Glyphic
(5,413 hits in 332 combats of 43 logs, six trials and a dungeon).
The replay check's full set (442 logs, 10,521 fights) finds the
same 58,028,413 gone from 317 fights and no other damage changed:
0.05 to 2.1% of the group's damage in the 313 fights of a trial
group (median 0.3%), 0.8 to 3.1% in the 4 of a four-player group,
and up to 11.3% of one damage dealer's own (above 3% for 61 of
1,611). The amount is set by the skill and goes to whoever's area
damage lands in that second, so it is counted for nobody, as a hit
on a neutral unit is. It still tells the cast index that its cast
struck a second unit (damage_kinds), so a hit on an enemy by the
same cast stays area, across a fight's line too
(ESOLogAnalyzer._keep_own_unit_cast).

As one of a fight's enemies a Glyphic had also been one of the
pack that the effects' uptime and the penetration are measured on
(fight_units). Without it, in 134 of those fights every row on
the pack counts a mob fewer ("Taunt:24% on 4 of 9 mobs", which was
"22% on 4 of 10"): the Taunt row's uptime, a mean over the mobs,
is 0.3 to 13.5 points higher (median 3.6), and no other row's
uptime changed. The pack's weighted penetration is 4 to 427
higher in 146 fights (median 70). No figure on a boss changed. In
one fight the group's last hits were on a Glyphic, 3.5 s after
its last on an enemy: the time its dps is over (dps_time_s) is
that much shorter, and its dps 0.65% higher for it.

The owner is any player the log added, on whichever side: an
opponent's pet in a duel, Cyrodiil or a battleground is left out
as a group member's is, where it was an enemy until now. Nothing
measures that case. The app counts no hit on a hostile player
either, a combat with players alone met no enemy and is listed
only if a player dies in it, and of the 13,973 player units those
logs add every one is PLAYER_ALLY: none is HOSTILE, and none
turns HOSTILE.

The pets were one log's: 12 Cold-Flame Atronachs that turned
HOSTILE and died in the same millisecond, each then one of its
fight's enemies. A monster's death still asks only whether the
unit was hostile: what that leaves is the name of a fight in which
the group damaged no enemy, which can be such a pet's.

### CombatEncounter.note_left_out_hit

*[src/esolog_tail.py:1222](../src/esolog_tail.py#L1222)*

A hit by *unit_id* on a player's own hostile unit named *name*,
which is nobody's damage (group_enemy): kept on the rows that
add_damage_to_player would have credited it to, so that the damage
window can say what it left out.

Design: The Damage done tab names the hits it does not count
(issue #535). A player who watched their area damage land on a
Resonating Glyphic would look for it in the tab, and the group's
total is lower than another tool's that counts it. So the tab
says, under its targets, how much of the player's damage went on a
player's own unit, in how many hits and on what: one line, shown
only when there was such a hit. It is a line and no row of the
Targets table, because every figure in that table is a share of
the damage counted.

The tally is of every such hit from the fight's line on, and not
only until END_COMBAT: when the group fights on, or the game cut
the fight in two, the fight takes the group's hits since
(waiting_hits) and its entry is built again, with these too. A
pet's hit is on its owner's row, a companion's on its own row, and
on its owner's too with the setting that counts its damage there;
a shield's absorb is damage and no hit, as in the tables. A hit on
an enemy from the moments before a fight's line waits and counts in
that fight; a hit on a player's own unit from then does not go in
that fight's tally, though it is in the last fight's when the group
was still fighting on. No log has such a hit. The raw lines of the
full set (442 logs) hold 5,413 hits on such units, 58,028,413
damage, each on a Resonating Glyphic, and the tab's lines hold them
all: 317 fights in 43 logs, 2,034 rows, two of them a companion's.
Two of the hits came between the parts of a fight cut in two, 77
and 99 ms after END_COMBAT, and none as the group fought on.

A companion that turned hostile is not named, as its name holds its
owner's handle, which the Hide names mask hides on the companion's
row and not in this line (_note_own_unit_hit). The key is in a
player's damage record only when they have such a hit, so a fight
without one builds the entry it built before.

## Dps time and the damage window: parity with Combat Metrics

### Dps time

*[src/esolog_tail.py:156](../src/esolog_tail.py#L156)*

Every dps figure divides by the span of the hits it sums, first hit to last, floored at one second, and not by the fight time (BEGIN_COMBAT to END_COMBAT), because that is Combat Metrics' definition (LibCombat's dpstime) and the number players compare against. A player's dps is their damage over the span of their own hits, a boss figure the boss damage over the span of the hits on the bosses, the group's over the span of the group's. The fight time is still what the history line and header show; the header adds the group's dps time when it differs. The long form, with what Combat Metrics does about overkill, shields, pets and the breakdown by ability, is damage_stats' module docstring.

### src/damage_stats.py

*[src/damage_stats.py:1](../src/damage_stats.py#L1)*

Damage accounting per fight, the way Combat Metrics does it.

Combat Metrics (the LibCombat library behind it) is the addon ESO players
quote dps from, so this app's figures follow its definitions. The parts
that matter, read from LibCombat.lua and CombatMetrics.lua (October 2026):

- **DPS time, not combat time.** A fight's ``dpstime`` is the time between
  the player's first and last damage event, floored at one second
  (``max((dpsend - dpsstart) / 1000, 1)``), and every dps figure divides by
  it: ``DPSOut = damageOutTotal / dpstime``. The combat time (combat state
  on to off) is kept beside it and shown, but divides nothing. The live
  number during a fight is the same quotient, so it does not sink while
  the player stands still: ``dpsend`` is the last hit, not now. Here the
  fight time stays what the history line and header show (BEGIN_COMBAT to
  END_COMBAT, with the game's cuts healed, see COMBAT_RESUME_MS), and each
  dps figure divides by a dps time of its own: a player's by the span of
  their own hits, the group's by the span of the group's, a boss figure by
  the span of the hits on the bosses. That is what each player's own
  Combat Metrics shows them, and what they post in chat.
- **Boss dps** divides the damage dealt to the boss units by the span of the
  hits on those units (``GetBossTargetDamage``: ``bossTime`` from the boss
  units' own first and last event), and falls back to the fight's dps time
  only when that span is empty.
- **What counts** is the six results in DAMAGE_RESULTS (esolog_tail), from
  the player and the player's pets, to any unit that is not a player pet.
  Overkill is dropped: LibCombat overwrites the game's overflow value with
  the shield amount it pairs to the hit. A damage shield's absorb is added
  to the hit it absorbed (``DAMAGE_SHIELDED`` events buffered and matched on
  source and target within 100 ms); the encounter log writes the absorb as
  its own line, so summing those lines is the same total.
- **Group dps** in Combat Metrics is the group's damage over the *logging
  player's* dps time (``UpdateGrpStats``: ``groupDamageOut / self.dpstime``),
  a limit of an addon that sees one client's combat state. The log sees
  every player's hits, so here the group's dps time is the span of the
  group's own hits, which is what that quotient means.
- **The breakdown by ability** (``ProcessLogDamage`` / ``AccumulateStats``)
  keys on the ability id and whether a pet cast it, and keeps per key the
  damage by result (normal, critical, blocked, shielded), the hit counts by
  result, and the largest and smallest hit; a row's dps is its damage over
  the fight's dps time, its crit rate is critical hits over hits, and its
  average is damage over hits. The window here keeps the same figures per
  player, for all targets and for the boss units alone, and the damage per
  target unit with its own first-to-last span ("the damage per second
  between your first and your last hit to that target").
- **The graph** (``CombatMetricsUI.lua``, ``Smoothed`` and ``Total``) works
  from the damage summed into one bucket per second of the fight
  (``calculated.graph``, filled by ``ProcessLogDamage``). Its dps curve is a
  centred moving average over ``SmoothWindow`` seconds (5 by default): a
  point at ``t + w/2`` with the mean of the buckets ``t .. t+w-1``, the
  first and last points carried to the fight's edges. Its total curve is
  the live figure as it stood: the damage so far over the dps time so far
  (``sum / (min(dpsend, t) - dpsstart)``), from half a window after the
  first hit on. The DPS graph draws both (smoothed_dps, running_dps),
  for the group and for each player, from the same per-second buckets
  (PlayerDamage.buckets, FightDamage.buckets).

Differences left in place, on purpose: a hit a shield absorbed in full is
written as a DAMAGE line of value 0 beside its DAMAGE_SHIELDED line (two
thirds of the shield lines in two logs of 2026; the rest sit beside a
partial hit or alone), and the engine drops every zero hit, so such a hit
counts as absorbed damage but not as a hit where Combat Metrics counts it
as one; and dps figures are kept as floats where Combat Metrics rounds to
the integer.

Measured on 113 split logs of 2026 (1,941 fights with damage, 564 with a
boss), dividing by the dps time instead of the fight time raises the group's
dps by a median 1.0% in boss fights of a minute or more (p90 5.9%), each
player's own dps by a median 5.8% (p90 41%) and their boss dps by a median
9.7% (p90 75%): the group's first hit comes a median 0.5 s after
BEGIN_COMBAT and END_COMBAT a median 0.5 s (p90 6 s) after its last, and a
player's own span is more than 10% shorter than the group's in 29% of
player-fights (died, arrived late, stopped hitting). What the engine did
not count was negligible in all: hits on units the log never added 0.07% of
all damage, on non-hostile units 0.00%, in the two seconds before
BEGIN_COMBAT 0.04%, in the 1.3 s after END_COMBAT 0.02%. It was not on
single fights, though (issue #162): a group member's hit on the new fight's
enemies came in the 10 s before BEGIN_COMBAT in 43.6% of 8,765 fights. So
the group's hits from those 10 s now count, on any enemy the fight before
never hit, at their own times, and a dps time can start before the fight
does (waiting_hits). A hit after END_COMBAT counts in the fight that ended
while the group fights on its enemies (issue #162, part 2), or waits for the
next fight's line, which takes it under the rule above; one that neither
rule takes still counts in no fight.

### dps_time_s

*[src/damage_stats.py:102](../src/damage_stats.py#L102)*

A dps time: the span in seconds, floored at a second like LibCombat.

A span of 0 (one hit, or none) is a second, so a single hit reads as
its own damage per second rather than infinity.

### src/gui/damage_render.py

*[src/gui/damage_render.py:1](../src/gui/damage_render.py#L1)*

The damage window's HTML: one player's damage in a fight, broken down by
ability and by target the way Combat Metrics' fight report breaks it down.

The data is the fight entry's player dict, key 'damage', as
damage_stats.PlayerDamage.snapshot built it: totals, the spans the dps
figures divide by, one row per ability (and per pet ability), the same rows
for the boss units alone, and the targets hit. The engine adds the hits that
were nobody's damage, on a player's own hostile unit
(CombatEncounter.damage_snapshot), which a line under the targets names. The
figures follow damage_stats: a row's dps is its damage over the player's dps
time (over their boss dps time in the boss view), crit % is critical hits
over hits, the average is damage over hits, and a target's dps divides by
the span of the player's hits on that target. Colors are theme-aware like
the rest of the fight pane.

### src/gui/dps_graph.py

*[src/gui/dps_graph.py:1](../src/gui/dps_graph.py#L1)*

DPS over time: a line chart of the group's and each player's dps across a
fight, drawn the way Combat Metrics' graph tab draws it (see damage_stats
for the two curves: the centred moving average over a window of seconds,
Combat Metrics' default 5 s, and the running figure, the live dps as it
stood at each second).

The data is the fight entry's group series (FightHistoryEntry.damage_series)
and each player's (the 'series' and 'boss_series' of their 'damage' dict),
damage summed per second of the fight. The tab offers the window length
(1, 5, 10 or 30 s) or the running figure, the boss units alone in a fight
with a boss, and a legend of checkboxes for the group and every player. The
first eight players (in the fight's ranking) are on to begin with and the
rest off, because eight is as many hues as can be told apart; a player past
the eighth reuses a hue with a dashed line. A player's hue is their rank in
the fight, so hiding others never repaints them.

Two panels, one scale each: the group's figure is as many times a player's
as there are players, so on one scale the players' lines lie flat along
the floor, and a second axis on the same plot is the classic way to mislead.
The group's line gets the upper panel and the players the lower, sharing
the time axis, the crosshair and the tooltip. Drawing otherwise: hairline
solid gridlines a step off the surface, 2 px lines with round joins, the
group's heavier in the pane's text colour, the categorical hues in a fixed
order (eight hues with a light and a dark step; Settings' colour-blind
option swaps in seven measured to stay apart for the dichromacies, with a
cycle of four strokes), text in the pane's own text colours and
never in a series colour, and the end value of each line labelled when a
panel shows four or fewer.

Design: The graph as a fight tab (issue #196). The graph is the main
window's DPS graph tab, beside Fight and Deaths, on the fight the list has
selected, where it was a window that kept the fight it was opened for. The
toolbar's DPS graph and the header's group dps figure open the tab. A tab
widget is as wide as its widest page: the chart's 360 px floor beside a
legend fixed at its 230 px (scaled with the text) widened the column to 729
px at 150% text and 844 px at 200%, cutting the fight list from 347 px to
231 px on every tab (probed). So the legend takes what the chart's floor
leaves, from its 230 px down to 100 px (scaled), each name elided there
and whole in its hover. The legend is named Lines drawn, and the Show
label is the mode's buddy, for a screen reader. The legend's ticks are
kept by the player's handle where there is one, a companion by its name,
which is its owner's handle and Companion (gui.fight_render), an
anonymous member of the group by their logging session and the letter
kept for them (anon_names, issue #308), which follow them from zone to
zone, and any other anonymous player by the zone and the unit id: the game
keeps a player's unit id through an instance's pulls and gives it to
another player in the next zone, so ticks kept by the id alone went to
whoever had it there, and dropped at every pull they followed the
anonymous players no further than the fight. The mode carries across
fights, and the boss switch between
boss fights; a fight without boss damage hides and clears it. The chart's
time axis takes a wider step than the timeline strip's for a long fight
when its labels would run together: the chart is narrower in the tab than
it was in the window.

The group fighting on after the fight's END_COMBAT counts in the fight
(waiting_hits, issue #162): the chart then runs to the group's last hit,
a dashed line where the fight ended, so that damage keeps its own seconds
instead of piling into the fight's last.

A moment can be marked on the chart (issue #214): an Events row asked for
with Ctrl+G is a line down both panels in the palette's highlight, with
its time and what happened at the plot's top, on the side that has room.
The chart and the Events tab count time alike, from the fight's start, so
the mark needs no conversion. It stays through the same fight drawn again
and goes with the fight. A double-click on the chart asks for the events
around the second under it (moment_requested); the keyboard's way to a
moment is the Events tab itself, whose rows the arrow keys walk. The mark
is in the chart's description for a screen reader, after its lines.

The buff timeline can stand over or under the chart (issue #599), to see
whether a burst landed in the windows that reward it. It is the Fight tab's
strip (gui.timeline_strip) with the chart's time axis for its own. Three
things follow from the two sharing one axis. The strip is in the chart's
column, beside the legend and not over it, so that both have one left edge
and one width. The chart's left margin widens to the strip's label column,
but to no more than a quarter of the chart: the strip's labels are cut short
in a narrow tab before the plot is. And when the rows need more height than
there is, they scroll (_Column): with every row they are as high as the
chart's floor.

Which rows is the reader's choice, kept in the settings. At first those that
are nearly always up are left out (STEADY_ROWS): they say who brought what,
which the Fight tab is for, and not when to burst. They were measured, in 82
boss fights of a minute or more with eight players or more, from 32 veteran
trial logs of 2026. Five of the default rules have a median uptime of 92% or
more: Major Breach 92, Taunt 92, Major Courage 93, Lucent Echoes and
Pearlescent Ward 100. The next is Powerful Assault with 75, in stretches of
23 s, and the rest come and go more than that, Off-Balance with 29% in
stretches of 7 s and Minor Brittle with 57% in stretches of 5. A row the app
has no opinion on, such as a rule of the reader's own, is drawn. What is
saved is where the reader's choice differs, by the rule's name, so a row that
this fight does not have keeps its tick for one that does.

The default curve, averaged over 5 s, starts to rise up to 2.5 s before the
hits that raise it, so a burst can look earlier than its window. The curve is
left as the reader chose it: it is Combat Metrics' own, and a chart that
changed its curve with the strip would show other peaks for the same fight.
The user guide says to use the 1 s average for it.

## Pets: whose damage and healing they are

### CombatEncounter.track_pet_ownership

*[src/esolog_tail.py:1009](../src/esolog_tail.py#L1009)*

Record *pet_unit_id* as a pet of the player who owns it, so its
damage and healing count as that player's; forget it when the owner
is nobody ("0") or not a player (a boss's summons), which also
covers a unit id handed out again.

Design: the log names the owner of every summoned unit, as
ownerUnitId in UNIT_ADDED (fields[13]) and UNIT_CHANGED (fields[8]).
A survey of nine trial and dungeon logs (October 2026) found 1,142
player-owned units, all MONSTER with reaction NPC_ALLY or FRIENDLY
(Blighted Blastbones, Skeletal Archer, Wild Guardian, Gloom Wraith,
atronachs, Clannfear, Glyphic of the Tides, companions), and 1,283
boss-owned ones; 18 unit ids were handed out again with a different
owner; and the owner field dropped to 0 on 106 pets, none of which
dealt damage afterwards (0.3 to 11 s before its UNIT_REMOVED). So
ownership follows the log exactly, and is carried into the next
fight with the players and enemies, since pets are summoned before
the pull. Pets were 0 to 8% of a group's damage per log. Earlier
code guessed pets from EFFECT_CHANGED targets and never found one.

### CombatEncounter.add_damage_to_player

*[src/esolog_tail.py:1152](../src/esolog_tail.py#L1152)*

Credit damage dealt by *unit_id* to the player it belongs to:
the player themself, or the owner of a pet (see
track_pet_ownership). Damage from a unit that is neither is
counted for nobody: a boss's summons, trial mechanics that hit
other enemies, and the like. *to_boss* says the target is a unit
the game flags as a boss, so the hit also counts as boss damage.
With the hit's *timestamp*, *result*, *ability_id* and *target_id*
the hit also goes into the fight's damage record (damage_stats):
the spans the dps figures divide by, and the breakdowns. With its
*damage_type*, *cast_id* and the analyzer's *cast_index* the record
also keeps the kinds of the damage (damage_kinds): the area rule
reads the cast, the session and the player-skill table, and a hit
counted single is moved to area should its cast strike a second
unit later. *area*, an (area?, rule) the cast index gave already,
stands in for the index, with no watcher, and *link*, whose the hit
is (player, companion or None, a pet's?) as this returned it, for
the encounter's own reading: a hit from before the fight's line,
counted at END_COMBAT (waiting_hits). Returns (the kinds' (area?,
rule), that link) as the hit was credited, None for a hit credited
to nobody. The link holds the records, not their keys: the line
re-keys a player back on a new unit id, and their companion's row
with them (start_fight_roster), and a hit read before the line is
counted after it (issue #213).

A companion's damage is its own row's (companions.py), keyed by
the companion's row key, with its kinds like a player's; with
*accrue_companions* (the setting companions.accrue_to_owner) it is
its owner's as well.

## Split files: one per session, continued rather than copied

### LogSplitter

*[src/esolog_tail.py:6435](../src/esolog_tail.py#L6435)*

Handles automatic splitting of encounter logs into individual encounter files.

Design: a file for each instance of a session. Logging left on from one
place to the next makes one session of them all, and up to 0.86.0 it was
one file: on 2026-12-30 a normal Oathsworn Pit and a veteran Moon Hunter
Keep were in the ``...-Sunspire-vet.log`` of the trial after them. The
session now gets its next file at the first fight in a dungeon, trial or
arena (a zone with a difficulty, INSTANCES) when the file has fights and
none of them was there, and that file begins with the first ZONE_CHANGED
into it since the fight before (_begin_next_part). So:

- leaving a trial and coming back stays in its file, a new instance of
  it after a reset as well, and so does the way there and back before
  its first fight (on 2026-12-30 the group waited in Sunspire for 20
  minutes and left it again before they began);
- what follows a run, the way to the next one and any fights out there,
  stays with the run it follows;
- an instance only looked into cuts nothing: its lines stay with the run
  before. Combat there does cut, also combat that meets no enemy, which
  the app does not list (_note_enemy_met): that is known only at its end.
  Each of the 55 files below lists a fight.

Which of these it is shows only at that fight, so the lines from the way
in up to it are written to the file at hand and moved when it comes: to
the next file first, and only then out of this one, which gets back the
time of its last line of its own (the recent splits and split retention
go by it). The first version closed the file at the ZONE_CHANGED (the
review of PR #621): a look into a dungeon in the middle of a trial made
two files of the trial, and a next file that could not be made left the
whole next instance in none.

Of the 445 splits of 12 January to 30 December 2026 this cuts 25 into 55
files; the other 420 are the files they were, and every line of all of
them is in one. No session of them went back to an instance after another
one, which makes a second file of it (``-1``).

Each file is a log of its own. The game defines an ability once a
session, before its first use (ABILITY_INFO, EFFECT_INFO), so the bare
lines from the cut on would not say what they are about: in the Sunspire
part of that session 834 abilities, in 586,685 uses, were defined before
it. A later file therefore opens with the session's BEGIN_LOG line and
every definition written so far, as they stand in the log and in its
order, then the lines from the ZONE_CHANGED on; 13 ids of that session
were defined twice with different text, so a definition is kept by its
line and not by its id. The game adds every unit again after a
ZONE_CHANGED and writes PLAYER_INFO anew, so nothing else is carried.
All the times count from the one BEGIN_LOG, so no line is changed, and
all the files of a session carry its stamp in their names. Which of them
holds a fight is told by where each begins (session_splits).

Read alone, the 55 files give the 1,060 fights of the 25 whole splits
(2026-12-30), with the same damage, healing, deaths and times. What they
can lack is what the engine learns over a session, in 306 of the fights,
nearly all of it one thing: the game writes a scribed skill's scripts
once a session, tied to a player only by the PLAYER_INFO right after
them (scribing), so in a later file a player from an earlier one has the
scripts written for the skill as options, not their own. Carrying the
tie would take PLAYER_INFO lines of units that are not there. The rest
follows from that or was seen in the earlier instance only: a Class
Mastery (5 fights), a werewolf's skill (5), what a buff's giver is
credited with (4), and a build issue (1), since some are judged over the
session, as a set that never fired is (build_issues.BuildIssueTracker).
Anonymous members are lettered from a again, as in a session of its own
(anon_names). A live fight has the whole session behind it and lacks
nothing.

Whether to cut depends on the session's lines alone, so a session met
again is cut in the same places. The exceptions leave that instance in
the file at hand: one on disk that goes on past its first fight (an older
version's, which had the session in one file) is still being caught up
with; one that kept its temporary name has the next one's; and where the
next one cannot be made, or this one not be written or cut just then, no
line is lost by going on.

Continued rather than copied (issue #85).
A session's split is named at its first BEGIN_COMBAT from the BEGIN_LOG
stamp and the zone, so a session split again meets its own file at the
rename (the file of its stamp that begins with its lines, whatever zone
it is named for by then, see below). Until 0.18.0 the two were compared
by whole-file MD5, which can never match there (the temp file holds the
lines up to that BEGIN_COMBAT, the file on disk the whole session), so
the session was written out again under the next ``-N``: 513 of the 899 files in the maintainer's
split folder were byte-identical copies, 512 of them written by the
pre-GUI tool's ``--read-all-then-tail`` between January and April 2026,
which re-split the whole log at every start. Now the file on disk is the
same session when it begins with the temp file's bytes; the temp file is
dropped and the existing file is continued: incoming lines are counted
and skipped until the count reaches the file's size and the file's last
line has gone past, then appended, so a split cut short by a restart,
a crash or a Settings save (which rebuilds the monitor) is completed
rather than left truncated, and a split already complete gains nothing.
A file that ends mid-line (a crash) is trimmed to its last whole line
first. Only a file whose head differs is a different session of the same
second and gets the suffix. At the session's end a copy that still
matches another file of the same stamp byte for byte is removed; a
continued file never is. Two instances of the app on one split folder
(the installed app beside a launch from the source tree, which wrote
the one copy of 2026-10-25) would append to one file from two sides, so
the splitter takes a lock file in the folder, ``.esolog-tail-split.lock``
with its process id, and a second instance that finds it held by a live
process writes no splits at all and says so. Every line of the session
is written, the ones the parser rejects included (an END_CAST with a
cancel reason, an OBJECT unit), so a split is the session's bytes; the
older splits are a few hundred bytes to 57 KB short of that, which the
continuation tolerates.

The zone in the name is the one that holds most of the session's
combat: the hits (COMBAT_EVENT lines) between BEGIN_COMBAT and
END_COMBAT, a zone's visits added up and its difficulties kept apart,
the first met on a tie. The name is judged as each fight ends and at the
session's end, and the file renamed when another zone has taken the
lead. Up to 0.55.0 the first fight's zone named it for good. Logging
left on from one place to the next makes one session of them, so an
Ossein Cage run of 2026-12-13, 98% of its file, sat in
``...-Alik'r-Desert.log``, after six open-world fights. Of the 436
splits of 12 January to 13 December 2026, 24 hold combat in more than
one zone, and 15 of those were named for one with less of it than
another; by this rule each of the 15 is renamed once, the other 421
never. The name follows as fights end, not at the session's end
alone, because the result strip offers the split's path as a trial ends,
with logging still on. Since the session is cut at each instance, the
name can only change for open-world fights after a run, or among those
of a file without one. While a file on disk is being caught up with, its name
stands: the lines replayed so far are only the session's beginning, and
would give the first fight's zone its name back. A name already taken,
or a file another program holds open (Windows refuses the rename), also
leaves the name as it is, to be tried again as the next fight ends. A
name the splitter would not have given (the file renamed by hand) is
never changed.

A file has to be closed to be renamed, so a rename must lose no line.
What is written so far goes to the disk before the close, and a disk
that refuses it is reported with the file left open and its name as it
was. Should the file not open again, there or when the session is met
again and its file on disk is taken over, the lines to come are held
(HELD_LINES at most) and written once it does, tried at each flush and
each fight's end; past that the file ends whole at the rename, and the
session's next replay adds the rest.

### scripts/dedupe_splits.py

*[scripts/dedupe_splits.py:1](../scripts/dedupe_splits.py#L1)*

Move the byte-identical copies of split logs to the Recycle Bin (issue #85).

Through 0.18.0 a session split again was written out again under the next
``-N`` suffix: the pre-GUI tool's ``--read-all-then-tail`` did that to every
session in the log at every start, and 513 of the 899 files in the
maintainer's split folder were copies of another file, several GB in all.
The splitter no longer makes them (see LogSplitter in src/esolog_tail.py);
this script clears the ones already on disk.

A copy is a file with the same session stamp as another, the same size and
the same bytes (whole-file SHA-256, not a head hash). Of each group the file
with the lowest suffix is kept, the plain name before ``-1`` before ``-2``,
and the rest go to the Recycle Bin, never deleted outright, so a mistake can
be undone. Zipped splits and the ``keep`` folder are left alone.

```
    python scripts/dedupe_splits.py                      # list what would move
    python scripts/dedupe_splits.py --recycle            # move the copies
    python scripts/dedupe_splits.py --dir D:/esologs/splits --recycle
```

Without --dir the split folder from the app's config is used.

## A trial's result, and the fight list in blocks by instance

### src/trial_result.py

*[src/trial_result.py:1](../src/trial_result.py#L1)*

A trial's result as the game writes it: vitality left, score and time.

Design: when a trial (or an arena) is completed the log writes one line,

```
    END_TRIAL,id,durationMS,success,finalScore,finalVitalityBonus
```

e.g. ``1415661,END_TRIAL,12,1351407,T,253117,35000``: Sunspire (id 12) in
22:31, score 253,117, 35 of 36 vitality left. What the line tells, measured
on every completed run in a year of split logs (146 runs, 2026-01 to -10):

- Vitality left is finalVitalityBonus / 1000. The bonus is always a
  multiple of 1,000, at most 36,000 (a deathless Maw of Lorkhaj) and at
  least 0 (87 runs with 36 deaths or more). The 35/36 Sunspire run of
  2026-10-21 wrote 35000 with one player death in the log.
- Only veteran runs write it, trials and arenas alike: all 267 BEGIN_TRIAL
  and 245 END_TRIAL lines in the raw logs and splits (2026-11-01) are in a
  VETERAN zone, normal Blackrose Prison splits carry no TRIAL_* line, and
  UESP's Leaderboards page says scores are set in veteran mode only.
- The maximum (VITALITY_MAX) is the game's starting pool, which UESP gives
  as "typically 15, 24 or 36", and the runs fit 15 for a solo arena, 24
  for a four-player one and for the three Craglorn trials, and 36 for every
  later trial. The Craglorn 24 is read off the game's own banner
  (2026-12-13): 22/24, 13/24 and 0/24 in three Hel Ra Citadel runs, 15/24
  in Aetherian Archive, 0/24 in Sanctum Ophidia. Twelve logged runs of the
  first two had 23 left at most. Measured for the arenas (issue #183):
  Maelstrom Arena 15 (11 left after the 4 deaths of a solo run, which logs
  every death), Vateshran Hollows 15 (14 left, 1 death), Dragonstar Arena
  24 (a published run's banner reads 24/24; ours kept 14 with 7 of its
  deaths logged). Blackrose Prison's 24 is from a veteran banner Chris
  saw with the Unchained achievement, 24/24: every logged run used it
  all. A run of an id not in the table shows the points alone.
- success is T in every END_TRIAL: a run that fails or is abandoned writes
  none, so there is never a failed result to show. An earlier veteran
  Vateshran attempt (December 2025) has BEGIN_TRIAL and no END_TRIAL.
- Vitality is the log's figure, never 36 less the deaths the engine counts.
  In 38 runs the log holds fewer player deaths than the game charged (3
  logged against 13 in an Aetherian Archive run, 8 against 23 in Hel Ra):
  the log carries the events around the player writing it, so after a wipe
  in which that player released, the others' deaths are not all there.
  Eight runs also began in an earlier split than the one with END_TRIAL.
- The name is the zone's at the time (ZONE_CHANGED), the id's from
  TRIAL_NAMES only when there is none. A split's file name can be another
  trial's: one named for Dreadsail Reef ends Kyne's Aegis (id 13).

The line comes inside the final fight in 144 of the 146 runs (33 ms after
the last hit of a Sunspire run) and so belongs to that fight. In the other
two, both Blackrose Prison, it comes about 4 seconds after END_COMBAT, and
the engine gives it to the fight it has just sent (ESOLogAnalyzer.
_handle_end_trial), which frontends then redraw. Maelstrom Arena's comes
2.9 s after END_COMBAT and takes the same path; Vateshran Hollows' and
Dragonstar Arena's come inside the final fight.

The timer is the game's, rounded to the nearest second, half up, as the
banner shows it (ZO_FormatTimeMilliseconds): 1,351,407 ms is 22:31 and
2,649,500 ms is 44:10.

### src/gui/fight_list.py

*[src/gui/fight_list.py:1](../src/gui/fight_list.py#L1)*

The fight list: the session's fights in blocks, one per instance.

Design (issue #129): the fights fought one after another in the same
instance form a block. A header row above it names the zone and its
difficulty, so the fight rows leave the zone out; when the block ended a
trial or an arena, an inert row under its last fight gives the run's
result (trial_result: vitality, score, time); and the blocks lie on
alternate backgrounds, a faint band and none, so neighbours stand apart.

A new block starts at a fight in another zone or at another difficulty
than the fight before, at the first fight after a completed run, even in
the same zone, or at the first fight in a new instance of the same trial, as
a group that starts again after a death makes one (fight_blocks). A wipe
and a walk back in through the same door keep the block: the zone, the
difficulty and the run are the same and no run was completed. The zone is
told by its id (a solo dungeon shares its name with the group
dungeon, pen_crit.zone_kind) and by its name only when the entry has none.

Header and result rows are not enabled, so a click or a key never makes
one current: the arrow keys step from fight to fight over them, and Home,
End and the page keys go on to the nearest fight (moveCursor). Their text
takes the list's own text colour, which a disabled row would otherwise
grey out. The list therefore maps rows to fights itself (entry_at,
row_of) and offers the fight-index calls the window and tests use
(select_fight, fight_item, current_fight_index).

The band is the list's base colour moved BAND_MIX of the way towards its
text colour, so it follows the theme and keeps the text's contrast; it is
worked out again, with the header's bold font, whenever the palette or the
font changes (a theme switch, a new text size).

A fight row's hovers (issues #147 and #375): the (i) shows who in that fight
has a possible build issue and what (fight_render.fight_issues_tooltip),
so a session's flagged fights can be read without selecting each one and
looking for the marks on the pane's rows. The time, the dps, and a name or
a verdict cut short to its slot have a hover too (gui.fight_columns). A row
is drawn, with no anchors of its own: viewportEvent takes the ToolTip event
and looks for the slot under the pointer (cells). The slots start where the
style starts a row's text: the style's text rectangle and the margin every
style keeps inside it. The text rectangle matters: Windows 11's style starts
it 6 px in, leaving room for its selection bar, where Fusion and
windowsvista start at the row's edge (measured 2026-10-31 on all three and
offscreen). The pointer gets MARK_SLACK pixels either side of a slot, and
the tooltip closes once it leaves that band. The rest of a row shows no
tooltip. The (i)'s text is built at hover
time from the hovered row's own fight, usually not the one on screen,
with the window's Hide names switch (hide_names), so it follows the switch
without a rebuild. A screen reader hears the mark, and the number of deaths,
as the row's description (fight_columns.fight_description), which names
nobody.

Kill or wipe (issues #168 and #169, pull_outcome): a boss fight's row
carries its verdict after the boss ('Wipe 62%'), including what only the
fights after it can tell ('Cut', 'group went on'), which the engine puts
on the pull and sends the fight again for, so the row, the pane and the
copy always agree. A boss's pulls in a row get an inert run row under the
last of them ('Lord Falgravn: 13 pulls, best 48%, 9 wipes at 80 to
90%'), above the run's result row when it ended a trial; hovering it
adds the first death of each pull, the killers and the players longest
dead, names through the Hide names switch. Each new or updated fight
redoes its block's run rows (_refresh_runs) from the block's own rows,
so a run row moves down as the run grows and a refresh never walks the
whole list.

A boss's pulls over an evening of new instances (evening_pulls): a run ends
with its block, so on a night of resets, an instance a death, the pulls of
Lokkestiiz were added up nowhere. A boss pulled in two instances or more of
an evening has a second kind of run row, 'Lokkestiiz: 7 pulls in 7
instances, 2 kills, best of the others 9.3%', under its latest pull: where
the reader of a live list looks, and where a run row would be. It moves on
to the next instance as the boss is pulled there (_refresh_evenings), out of
a block above, and the fights in view keep their place as it does. Under a
pull that has a run row of its own it comes second. Its hover adds what
ended all those pulls, as a run row's does. A click opens the instance it
stands in, at that boss. It has no best earlier kill: the run row and the
fight's own page give that, and a night's first kill would be an earlier one
to the one row and not to the other.

The cycles of an Infinite Archive run (issue #454; archive_run has what the
log gives and how a fight's arc, cycle and stage are counted): a run is one
block of short fights, 69 at the median and 216 at most in the maintainer's
runs; of the 2,701 fights of his 34 logs 444 are boss pulls and 1,708 of
the other 2,257 last under 15 s, and no row said how far into the run it
was. So an inert row, 'Arc 1 · Cycle 3', goes above the
first fight listed of each cycle: quiet words and a line after them to the
list's edge (_paint_cycle), a row as the header is, which a key steps over
and a click opens the instance from. A row for each cycle and not for each
stage: a stage is about three fights, and its rows would be a quarter of
the list, where a cycle's are one in eight. The stage is in the fight's
title on the pane and in the hover of its time. A boss's run row stays
straight under its last pull, above the next cycle's row, and its pulls
are a run within one cycle only (pull_outcome.runs), so no run row sums up
pulls on both sides of a cycle's row. A fight with no place, as in a run
whose beginning the app did not read, gets no row, and a new run in the
same block starts at its own 'Arc 1 · Cycle 1'. Where a run's count stops
(archive_run), the fights with no place that follow would read as the last
cycle's, so one row, 'Arc and cycle not known', closes that cycle above the
first of them (cycle_row_text). A row is made as its fight is listed, from
the cycle of the fight above as that one was listed (the entry itself is
the engine's, which writes over it when the fight is sent again). A fight
sent again in another cycle than it was listed in has its block's cycle
rows made anew (_refresh_cycles), so that the rows are those of the same
fights listed at once whatever the engine sends. Today that can only be a
fight that lost its place, one the game cut in two with the run forgotten
between its two parts (an INIT or a stage end of another run): a place is
the count as the fight began, and no later line gives one to a fight that
began without. A click on a cycle row with a fight of another block on
screen makes the fight under that row current (instance_of): the header's
choice, the block's last fight, can be arcs away in a run of 216 fights.

The instance (issue #196): a click on a header, run or result row opens
the window's Instance tab on that row's block (instance_requested,
instance_of), a run row's at that boss. The rows stay inert, so the
current row is always a fight and every caller of current_entry() still
gets one. Qt 6.12 sends itemClicked for an inert row, but does not
promise to, so the list tells the click itself: the row the left button
went down on, and its release on that same row (mouseReleaseEvent); a
drag to another row, or another button, opens nothing, nor does the
double-click a click on an inert row begins: Qt makes it a second press,
which opened the instance again, or, the first click having selected a
fight and scrolled the list, selected whatever fight came under the
pointer. The rows show they can be clicked with the pointing hand, set
again as rows move under a pointer that does not (a scroll, a fight
coming in), once the rows have moved, and
the hover line INSTANCE_CUE, which a run row's hover text ends with; a
screen reader hears INSTANCE_DESCRIPTION as their description, after a
run row's own.

The art (issue #249, gui.instance_art has the design and why it is not a
backdrop behind the rows): the header of a block fought in a trial or an
arena carries a strip of the instance's art. The row's item is unchanged,
its text, its click and what a screen reader hears; only its drawing is
the list's own (HeaderDelegate): the block's ground, the title where the
style puts a row's text (the style's text rectangle and margin, as for the
(i) above, so a header with art and one without line up), and the art
from after the title to the viewport's right edge, whatever the rows'
own width: a list narrower than its text scrolls sideways, and the art
is cut to the room in view at each step of that scroll. Every other row, and a
header whose zone has no art, is drawn by the style as before, at the
height it always had. The header's zone id is kept on its item
(ZONE_ROLE), so the row needs no fight to know its art. The art is cut to
the room there is, so the viewport is painted again when its width
changes, and the rows are laid out again when the art is turned on or off
or the font changes (refresh_art).

The score banner (issue #357, gui.banner_thumb has the design and which
banners are not shown): the result row of a run whose banner was captured
shows it under its words. The row keeps the banner's path (BANNER_ROLE),
and the delegate makes it taller by the picture and draws the words as the
style does, in the height a row always had. The picture starts where the
row's text does and scrolls sideways with it. A click on it opens the saved
picture (banner_requested), one beside it or on the words the instance.
BANNER_CUE, which says there is one, is in the row's text, for a screen
reader, and drawn only when the picture is not.

The result row is under the fight it belongs to, so a list that follows
the newest fight, scrolled just far enough to show that one, ended above
the result: 30 px out of view at the end of a live run (measured), the
banner with it, half a minute later. So the list goes on to the last rows
under the newest fight (_show_foot) when it selects it (select_newest),
when End, Page Down or Down reaches it, since the keys stop at a fight and
never at its result, and when that fight's result or banner comes to a list
that is at its foot: the fight current, the scroll bar at its end. A reader
who has gone to another fight, or scrolled up at all, is left where they
are. Nor do the rows move under a pointer that is over the list, where a
click may be on its way: the list goes on once the pointer has left it. A
list at its foot stays there when it is resized, which would otherwise
leave its end out of view, and the next result after it.

A fight row's look (issues #253, #255 and #375): the style draws a row as
one line in one colour and weight, so the delegate draws a fight's itself
(_paint_fight), in columns that line up down the list (gui.fight_columns has
the design): a boss's name strongest, the verdict bold and a kill or a wipe
in a colour of its own beside its word, the time, the length and a trash
fight muted. The item's text is still the whole line, the name first and
the full date last, for typing a name's first letters and a screen reader.
The date is in the block's header, once, with the first and the last for a
block that runs past midnight; a row draws its time alone, and its hover has
the date.

A fight row asks for the least width its columns need, and a run or a result
row for none: the style cuts such a row with "…" and its hover has the whole
line. So the list scrolls sideways only when it is narrower than the columns
or than a header. A run row of 70 characters gave a list of any usual width
a sideways scroll bar before.

The selected fight has a bar at its left edge and an outline in the link
colour over a light tint, whether or not the list has the focus. Windows
11's style marks it with a fill of 1.09:1 against the background (1.19:1 in
the dark theme) and a 3 px bar, and the block's band is 1.17:1 (1.25:1), so
the eye came to the band first (measured 2026-11-21, issue #253). The
outline does not rely on the fill or on a hue.

The pinned header (issue #254): while a block's own header is cut off at
the top, the list draws it again at its top edge, over the rows
(paintEvent), and the next block's header pushes it off. It is the block of
whatever row is at the top edge, a run's result and score banner too: told
by the topmost fight, the header went the moment the last fight did, with
the result and the banner, 94 px, still to come. It is drawn, neither a row
nor a widget, so no key stops at it and a screen reader does not hear the
header twice; a click, the hand and the hover line are the header's own
(_inert_at). Qt, bringing a row into view, does not know the header covers
the list's top, and the Up key into the block above left the selected fight
wholly under it, so the list scrolls on by as much (scrollTo).

### src/gui/fight_columns.py

*[src/gui/fight_columns.py:1](../src/gui/fight_columns.py#L1)*

The fight list's columns (issue #375): what a fight row says in each, how
wide each is, and what its hover adds.

A fight row was one sentence, 'Yandir the Butcher · Wipe 37% · 2:25 ·
546.8k gdps · 19:07:01', so nothing lined up from row to row and no figure
could be read down the list. It is now seven slots: the time, the name, the
verdict, the (i), the deaths, the length and the group dps. The rows stay
rows of the one list (gui.fight_list) and its delegate draws the slots: a
table would have brought labels and columns to drag, but also two strips
pinned at its top, spans for the header, run, result and banner rows, Left
and Right between cells, and a screen reader that reads cell by cell.

Each slot but the name's is as wide as its widest usual value in the list's
font (TEMPLATES), so no column moves when a 1.71M comes in, and the name has
the rest. The digits of Segoe UI are one width in its regular weight and
not in its semibold, so the figures are regular. Under NAME_FLOOR of room
for the name the length gives way, for the whole list at once so the rest
still lines up; it is in the time's hover. In the Windows 11 look at 100%
text a list has every column from 343 px. The name has 107 px in the default
window's 360 px list, where the boss's name is whole in four of five of
2,733 boss fights, and in all of them from 413 px. Narrower than the columns
without the length, 310 px, or at large text, the list scrolls sideways. Qt
then makes every row as wide as the widest, so the slots are placed from the
row's left edge and the viewport's width, never from the row's right edge.

What is wider than its slot is written shorter, with the whole in the
slot's hover: 'Lost sight 31%, group went on' is 168 px where 'Wipe 100%' is
63, so the slot has the word and the percentage, 'Lost 31%'; 'Stopped
100%' (issue #460) is 75 and 'Stop 100%' 55, at the 9 point Segoe UI that
gives 'Wipe 100%' 58, so a fight the log stopped in is 'Stop 45%' there and
'Logging stopped 45%' in the hover and the fight; 'Wipe 0.04%'
is 66 px, so a boss's last percent has one decimal there and is never
written as none; '100:00' is 33 px where '88:88' is 27 and ran into the
deaths, so a length from 100 minutes is '1h40'. Deaths of three digits take
the space before them: the most in one of 2,652 indexed boss fights is 93.
A name that is cut ends in '…' and has a hover then, and only then. The time
is the hour and the minute, also in a block that runs past midnight: its
header has the dates and the hover has the fight's, with its start and end to
the second. The end is the start and the length; the entry's ended_at is when
the app built it, which in a review is when the log was replayed.

Most rows are trash: 77 of 103 in five logs replayed for the issue, 36 of
42 in an Infinite Archive run. A row without a pull record (pull_outcome,
which takes a unit the game flags as a boss) is drawn quiet and in regular
weight, a boss's name semibold in the text's colour. Its result slot is
empty, unless the log stopped in it (issue #474): then it has 'Stop' with no
percentage, as there is no boss's health to give, bold in the text's colour
as a pull's 'Stop 45%' is, and its time's hover says when logging stopped
rather than when the fight ended. Of the 15 fights still in combat as the
maintainer's 438 split logs stop, 8 have no pull. The deaths are in the
text's colour on both, so that a trash fight that killed people is not
buried, and an empty slot says that nobody died. A screen reader hears the
count in the row's description (fight_description); the row's text has the
skull alone.

From 0.60.0 until issue #459 a boss pull had a bar right of its dps, against
its block's best pull. It was not worth its 44 px, which cost the default
window the length; #375 and #401 have its measurements.

## An Infinite Archive run: the arc, cycle and stage of each fight

### src/archive_run.py

*[src/archive_run.py:1](../src/archive_run.py#L1)*

An Infinite Archive run, followed from the log: the arc, the cycle and the
stage each of its fights was fought in (issue #454).

The game writes its own lines for the Archive, which /encounterlog format
does not list. Measured on the maintainer's logs, 34 runs on game versions
11.2 to 12.1, 7 of them solo and 27 with a second player (2026-12-15):

```
    ENDLESS_DUNGEON_BEGIN,1,<start, Unix ms>,F|T     33 lines
    ENDLESS_DUNGEON_STAGE_END,1,<the run's start>    1,151
    ENDLESS_DUNGEON_END,1,<duration ms>,<score>,F    10
    ENDLESS_DUNGEON_INIT,1,0,T                       5, all on 12.1
    ENDLESS_DUNGEON_INIT,1,<the run's start>,F       3, all on 12.1
```

and ENDLESS_DUNGEON_BUFF_ADDED and _REMOVED for the logging player's Verses
and Visions (verses_visions). These are the lines of the app's split logs, where the runs
are. The splits of versions before 12.1 hold no INIT line, and the game's
own logs do (see below). No line gives the arc, the cycle or the stage: they are
counted. A run is three stages a cycle, the third its cycle boss, and five
cycles an arc, the fifteenth stage the arc's boss, so with n stages ended a
fight is in arc n // 15 + 1, cycle n % 15 // 3 + 1, stage n % 3 + 1.

The count holds against the map the stage is fought on, which the log does
name (MAP_CHANGED's texture): of the 1,126 stage ends in the 33 runs whose
beginning is in the log, the 303 that the count makes a cycle boss's were
all on u40_tomeHold_Boss1, the 71 it makes an arc boss's all on
u40_tomeHold_Boss2, and the other 752 on neither. So a stage end the count
and its map disagree on means lines of the run were not read, and a fight
that begins from there on has no place (ArchiveRuns.stage_end): no place is
better than a wrong one. The fights listed before it keep theirs.

A fight has the place the count gives as it begins: the stage's end is
written while its last combat is still open in 223 of the 1,151, END_COMBAT
a median 5 s after it, so the count at the fight's end would put those
fights a stage late. Through the engine the 34 logs give 2,701 fights in
the Archive, and of the 2,644 with a place every one that began on Boss1
(309) has a cycle boss's and every one on Boss2 (79) an arc boss's; none
began in the millisecond of a stage end. An ordinary stage is about 3
fights (7 at most), a boss's stage 1 (4 at most, the pulls after a wipe). A
side room (u40_tomeHold_Secret*) ends no stage, and its fights, 26 of them,
have the place of the stage they came before.

Which run: every stage end repeats its run's start, which is the run's key,
and a run whose beginning was not read has no count. One log of the 34
starts in the middle of a run, and how far that run had come is in no line
of it: its 57 fights get no place.

A run stops without a word more often than not: its end is written for 10
of the 34, at its last wipe or when the players end it themselves, and a
fight begun after that line is in no run (none of the 2,701 was, nor did
one begin before its run's first line). The other 24 just stop, and the
next fights in the Archive can be another run's, one already in progress
that no BEGIN is written for: a group member's.

So a place is told only while every stage end since the run's beginning
can have been read, and a ZONE_CHANGED or a new logging session ends that
for the run followed (ArchiveRuns.leave, new_session):

- The fights after the line can be another run's, and the run left would
  give them its place until that run's first stage end names it.
- They can be the same run's with stages ended meanwhile that no line was
  written for, the log off or the player out of the zone while a second
  player went on. The count is then short, and the maps catch that only at
  the next boss: a count short by a cycle's three stages passes every
  cycle boss's map, one short by an arc's fifteen every map there is. A
  first version went on counting from the old total and would have told
  such a run a wrong cycle for up to an arc.

Neither line falls inside any of the 34 runs (each log enters the zone
once, and no run crosses a session), so no fight of them lost a place to
this. A run gone back into, after a crash or with logging turned off and
on, has its later fights listed without a place. Its cycle and stage,
though not its arc, could be found again at the bosses' maps, which is not
built, as it is not for the run that the log begins in the middle of.

ENDLESS_DUNGEON_INIT says which run the Archive is in: none (the run
followed is forgotten), the one followed (nothing changes), or another,
which has no count. In the splits it was read after a ZONE_CHANGED or
another INIT with no run, and after a BUFF_ADDED inside a run. The 159 logs
still in the game's own folder (2026-12-15, 8 runs) hold twelve, on game
versions 11.2 and 11.3 as well as 12.1 and in two shapes more: 1,0,T four
times, 1,<the run's start>,F four times, 1,<the run's start>,T twice and
1,<a number of seven digits>,F twice, both on entering the Archive with no
run followed. What the flag and the seven digits say is not known; any
value but the run followed's start is another run to the tracker. Fed
those logs' lines, it loses no told count to an INIT: the six written
inside a run all name that run. No run of those logs is in two sessions
either, or has a ZONE_CHANGED between two of its lines.

That leaves another's run joined without leaving the zone and with no INIT
written: its fights have the old run's place until its first stage ends.
What makes the game write the line is not known.

A run's BEGIN is written as the run starts. Its start, a Unix time, is
within 2.1 s of the line's own time on the session's clock (BEGIN_LOG's
Unix ms and the line's ms) on each of the splits' 34 BEGIN lines, -1,478 to
+2,061 ms with the median at 418, and within 0.8 s on the 9 of the game's
own logs. So a BEGIN that near its run's start begins the count, the run
followed's too (begins_now): the app reads a session again with the same
engine when the log file was gone at one look (gui.engine_worker), and by
the key alone the second reading had no count, the new session having
ended the first one's. A BEGIN far from its run's start would be a run
named again with stages done. None was read; it gets no count.

Still to come from the same lines (issue #454): the run's score and length,
and its wipes.

## An Infinite Archive fight: each player's Verses and Visions

### src/verses_visions.py

*[src/verses_visions.py:1](../src/verses_visions.py#L1)*

The Verses and Visions each player held in an Infinite Archive fight (engine
side, no Qt). Issue #454.

After each stage the Archive lets a player pick one of three: a Verse, which
lasts for the next stage, or a Vision, which lasts for the run and can be
picked again to stack. Which of them were up is what tells two fights of a
run apart, so the fight pane names them for every player of the fight
(gui.verses_visions_render).

Where they are read. The log has lines of its own for the picks,
ENDLESS_DUNGEON_BUFF_ADDED and _REMOVED, but they carry the logging player's
alone, and none of the picks from before the log began. The PLAYER_INFO line
the game writes for each group member as combat starts has everybody's: it
lists the picks among the member's long-term effects, by the same ability
ids, and how often each was picked in the list beside it. Measured on 36
runs of game versions 11.2 to 12.1, 2,805 fights (2026-12-31), by holding the
logging player's PLAYER_INFO against their own BUFF lines:

```
    2,732 lines list every pick held
       38 lack a transformation Verse and nothing else
       35 list none at all, every one in a side room
```

Nothing was listed that was not held, and the count was the number of picks
in all 18,344 comparisons. So a fight takes them from its first PLAYER_INFO
of each player, and a run joined on its way, or one whose log starts again,
is read as any other. (Issue #454 had it that a partner's could only be seen
in part, from the effects on them. It had not looked at PLAYER_INFO.)

What the line leaves out:

- The four transformations (TRANSFORMATIONS). They are Verses that wait to
  be used, and the line lists only what is up. An Undead Avatar and an Iron
  Atronach show all the same, by the effect of the form itself, in all 15
  lines written while the logging player held one, and for a partner too
  (AVATAR_EFFECTS). An Ice Avatar does so rarely, a Werewolf Behemoth never.
  The logging player's are therefore taken from the BUFF lines as well
  (Transformations); a partner's Ice Avatar or Werewolf Behemoth is not seen.
- Everything in a side room (in_side_room): the game takes the picks away in
  there. The pane says so, since "none" would read as nothing picked.

Which effects are picks. The client has 111 icons for them, and PICKS holds
110: the 104 ids seen in the logs, 97 picked by the logging player and 7 by
partners alone, and those of the six more that the client's texts match to
an icon by what they do. No text matches the last icon
(vision_utility_morasgift). A pick a later patch adds gets its
logged name and no text. Its icon does not tell it: a pick's effects carry
the icon too (an Apocryphal Emissary's Minor Protection, a Regenerating
Bastion's shield), on the other player as well, as the area an Energetic
Expiration leaves was on a partner who had not picked it. So an id the table
lacks is a pick in two cases:

- A pick line named it (Transformations.told): those name nothing else.
- Its icon is not in the table either, and no lower id has that icon. All 71
  effects with a pick's icon that the 36 runs describe have a higher id than
  the pick. The line's order does not tell: of 227 lines with both, 173 had
  the effect first.

Through the engine the same runs give 2,840 fights in the Archive. The
logging player's entry is exactly the picks held in all 2,754 of a run read
from its beginning and outside the side rooms, the counts too; it is empty in
the 29 in a side room; and 54 of the 57 of the one log that begins inside a
run have picks. Every pick of either player was in the table.

The texts are the client's descriptions (en.lang, table 132143172 by ability
id, read from the installed game on 2026-12-31), shortened. All of them
leave their figures to placeholders, which the log does not fill, so the
texts have none but the few the client writes out. "(stacks)" is a Vision
whose description gives its worth per stack.

### src/gui/verses_visions_render.py

*[src/gui/verses_visions_render.py:1](../src/gui/verses_visions_render.py#L1)*

The Verses and Visions of an Infinite Archive fight, under its header on the
Fight tab and in Copy fight (issue #454; verses_visions has where they come
from).

A line for each player, the logging player's first, as the fight began:

```
    @me     Verse: Swift Gale · Visions: Focused Efforts ×2, Targeted Ire, +7 more
    @mate   Vision: Powerful Domain
```

The name is left out where the logging player's is the only line, as in a
solo run. A player with no Verse has no word about one, and a partner with
nothing at all has "none in the log": it can lack their Ice Avatar or
Werewolf Behemoth. (80 of 2,397 lines of a partner were empty outside the
side rooms.)

How many are named. In the 36 runs measured (2026-12-31) the logging player
held 5 Visions in the median fight, 13 at the 90th percentile and 25 at the
most, and the longest line would have had 535 characters. So the pane names
the SHOWN most picked, and "+7 more" stands for the rest, as it would have
in 38% of the 5,218 lines of either player; its hover names those, each with
what it does. The maintainer chose this over every name and over a count
alone (2026-12-31). Copy fight names them all, since a paste has no hover.

In a side room the game takes them away, and the one line says that rather
than "none" alone.

## Instance art: a trial's or an arena's painting on its header and its tab

### src/gui/instance_art.py

*[src/gui/instance_art.py:1](../src/gui/instance_art.py#L1)*

Instance art: a strip of a trial's or an arena's loading-screen painting on
its block's header in the fight list and above the Instance tab's heading.

Design: instance art in the window (issue #249). The request was for a
very faint backdrop of the instance's art behind the fight list, to give
the window some of the game's look. That was drawn in the real window, in
both themes, over real sessions (2026-11-21) and not built, for what the
pictures and the measurements showed:

- The list's own cues are faint. The Windows 11 style marks the selected
  fight with a fill 3.5 L* from the list's background in the light theme
  and 5.5 L* in the dark, and a 3 px bar; the block band (gui.fight_list)
  is 6.3 and 6.8 L* from it. A painting needs about 12% opacity to read as
  a picture at all, and at 12% its own lightness varies by 6 to 8 L* across
  the list (the 5th to 95th percentile, median of twelve paintings): more
  than the selection's fill, which it drowned. At 6% it read as a dirty
  panel. The text was never the problem: its contrast stayed above 13:1
  in the light theme and 7:1 in the dark at 20%.
- The list is a portrait slot and the paintings are landscapes: at the
  default window size it showed 35% of a painting's width, and nobody
  could have named the instance from that.
- A session holds several instances, so one backdrop sat behind the rows
  of the others; and most paintings are dark, which faded towards a white
  background is grey haze.

So the art has a slot of its own, at full colour, where no fight's text
is:

- A block's header row in the fight list. The row is header_height tall
  (44 px at the usual text size, against a row's 30 in the Windows 11
  style), its title where it always was, on the block's own ground (the
  band's colour or the list's); the art runs from ART_GAP px after the
  title to the list's right edge and fades in from that ground over the
  first ART_FADE of its width. With less than MIN_ART_WIDTH px for it the
  row keeps its height and shows none. A header can be clicked (it opens
  the Instance tab), and a picture on it says so better than the pointer
  alone did.
- The Instance tab: STRIP_HEIGHT px of the same painting across the page,
  above its heading, where a landscape has room and the page is about
  nothing else. It is painted under the page (FightView.set_art) in the
  room the page leaves for it (STRIP_SPACE), not put in the page as an
  image: an image as wide as the page made the page scroll sideways when
  its scroll bar came, and had to be made again at every width.

Both are cut from one bundled picture per instance, a band across the
whole painting seven times as wide as it is high
(scripts/extract_instance_art.py, data/art/instances/<zone id>.jpg), by
covering the slot: scaled until it fills the slot and cut evenly at the
two sides or at top and bottom (cover_source). The art is found by the
zone id the log gives (ZONE_CHANGED) and by nothing else. A zone with no
file has no art, so a trial the game adds, a dungeon, a house or the open
world shows the header it always had and no strip, with nothing reserved
for one: only trials and arenas have a file (the maintainer's choice).

Settings → Display → Instance art and score banners turns both off, with the
picture of a run's score banner (gui.banner_thumb; display.instance_art,
on by default: an install with no such setting saved has the art, a new
one and one updated from a version before it alike), and so does a system
set to high contrast, where a picture behind a title's row is what the
setting asks to be spared; the window follows the system's setting while
it is open (MainWindow._follow_instance_art).

### scripts/extract_instance_art.py

*[scripts/extract_instance_art.py:1](../scripts/extract_instance_art.py#L1)*

Extract the art of the trials and arenas from the installed game: one wide
strip of each instance's loading-screen painting, as a JPEG named by the
instance's zone id.

Design: instance art (issue #249). The fight list draws a strip of the
instance's art on a block's header row, and the Instance tab draws it above
its heading (gui.instance_art). The art is the painting the game shows while
the instance loads, \esoui\art\loadingscreens\loadscreen_<name>_01.dds in
depot\eso.mnf, 1680 x 1052. The log names a zone by its id (ZONE_CHANGED),
and nothing the app can read ties a zone id to its painting, so INSTANCES
below is that table, kept by hand:

- The file names follow no rule. Sanctum Ophidia's is serpenttrial, the
  Infinite Archive's endless_archive, Dreadsail Reef's dreadsail_reef_trial,
  and Maw of Lorkhaj's is misspelt and has no number (maw_of_lorkaj). Of the
  74 zone names in a year of split logs, 57 found a file by their name with
  the punctuation taken out (measured 2026-11-21).
- The zone ids are the client's own (en.lang table 162658389, read
  2026-11-21 from the live client), and all but Maelstrom Arena's were also
  seen on ZONE_CHANGED lines in the split logs.
- The plain painting is used, not its _veteran copy, which has the veteran
  shield drawn into it as a watermark: the header beside the strip says
  Veteran in words.
- Trials and arenas only (the maintainer's choice, 2026-11-21): nineteen
  lines. The dungeons would be about sixty more, with new ones each year.

What is kept of a painting is one band across its whole width, WIDTH x
HEIGHT px, seven times as wide as it is high: the header strip and the
Instance tab's strip are both about that shape, and each is cut from the
band at the size it is drawn (gui.instance_art). Where the band lies is the
line's focus, from 0 (the painting's top) to 1 (its bottom); FOCUS suits
most paintings, whose subject sits a little above the middle, and a line
gives its own when the subject is elsewhere. --sheet writes one picture of
every strip, to check a focus by eye.

An instance with no line here, or whose file is missing, has no art: the
app then draws its header as it always did and nothing above the Instance
tab's heading. So a new trial needs nothing to work, and one line here (its
zone id, its name, its painting) to get its art, at the next run after a
game update. The run never removes the art of a line it could not extract;
it removes a picture only when its line has been taken out of the table,
and only one an earlier run's manifest lists (remove_stale).

Requirements and the way the files are found in eso.mnf are those of
extract_ability_icons.py, whose helpers this script uses. The game folder is
only read.

```
    python scripts/extract_instance_art.py --sheet build/instance-art.png
```

### src/gui/banner_thumb.py

*[src/gui/banner_thumb.py:1](../src/gui/banner_thumb.py#L1)*

The score banner in the fight list: a small picture of the banner captured
for a run, under the run's result.

Design: the score banner at the foot of a run (issue #357). A trial's or an
arena's block opens with the instance's art on its header (gui.instance_art,
#249) and ends at its result row; with the run's score banner captured
(banner_capture, #167) that row shows it, so the block closes as it opened.
It was drawn in the real window first, over an evening of four runs and the
ten banners saved by then (2026-12-13), in six ways:

- As wide as the list: three rows at 461 px, but 175 px at 930 px, which
  left 24 of 34 fights in view.
- In place of the result's words: the words are what a search of the eye, a
  screen reader and high contrast go by, and say vitality as left of 36.
- A strip on the right of the result, as the header has: at the default
  window's 342 px the words leave no room for it.
- 44 px high: the title reads, the score line only just.
- **60 px high, under the words: the score line reads at a pixel ratio of 1
  and 1.5, the picture is 320 px wide, which the default window's list just
  holds, and it stays that size in a wide one.** Two rows of the list, once
  a run. THUMB_LINES is what is left of it without its foot (below).
- On the Instance tab, which has the art across its top: a second large
  picture straight under the first, with the bosses pushed down the page.
  The tab keeps its links to the banner.

The picture is part of the result row, not a row of its own, so the list's
rows, its keys and what a screen reader hears are what they were. A click on
the picture opens the saved PNG, as the Score banner link does: someone who
clicks a small picture wants the large one, and the instance, which a click
on the words opens, is often on screen already (the UX review of #357).

The foot of the saved picture is cut (KEPT): the crop leaves 0.4 of the
banner's height under it (banner_capture.PAD_VERTICAL), 22% of the picture,
where the top half of a line of chat or of an addon's panel showed in three
of the six banners of the day. 14% off took all of them and no score line.

Not every banner is shown (usable, thumb_size). The row then has its words
alone, with fight_list.BANNER_CUE after them, and the links of the fight's
result strip are still there:

- With Hide names on, none: a picture's names cannot be masked, and a
  banner can hold the frame of a target, group frames or a line of chat.
- One whose shape is not a banner's (SHAPES): whole ones are 4.7 to 5.3
  times as wide as high. Those saved before the crop followed the banner
  (#289, v0.48.0) are 11 to 15 times, group frames and addons' panels
  beside the banner, and one was of another program on another monitor
  (#261); the files are found again by name, so they would all be back. One
  grabbed while it was still being drawn is 2.9 times, half its words gone.
- One whose file is in the cloud alone (CLOUD_ONLY): the folder is beside
  the log by default, in Documents, which OneDrive often keeps, and reading
  such a file waits for its download, on the thread that draws the window.
  It is asked again before each reading of the picture (fitted), since a
  file can be sent up while the app runs.

What was found for a file stands until the list is built or laid out anew
(recheck), not for one drawing: a row that grew between two layouts would be
drawn over the one under it.
- With Instance art and score banners off, or the system set to high
  contrast: one switch for the pictures in the list (instance_art.enabled).

## Players' own icons, from the LibCustomIcons addon

### src/gui/player_icons.py

*[src/gui/player_icons.py:1](../src/gui/player_icons.py#L1)*

The players' custom icons (player_icon_book) as the app draws them: whose
icon may be shown, and its picture at a size, on a theme, at a moment.

Design: Whose face it is (issue #384). The raid addons put a player's own
picture over their character's head in the game, and people know their group
by it. The app shows it where a reader looks for one player among many: the
fight table, the Instance tab's players, the positions window's canvas and
table, and the player window's header. Not in sentences, chips, hover texts
or copies, nor beside abilities, where a face reads as one more ability. (The
one hover with icons in it is there for them: a stack of them pointed at on
the canvas, positions_stacks.)

Every surface asks one gate, icon_for, and lays itself out by its answer
alone. A column, a gap or a timer that came from anything else would tell a
reader which of the hidden names have an icon, and an icon names its player
as surely as the name does: there is none for a name Hide names hides, and
the page of a hidden group is the page of a group without icons. No icon,
too, for an anonymous player or a companion (they have no handle), with the
setting off, in the system's high contrast, as for the instance art, or when
the file cannot be read.

The pictures are whatever their players made: photographs, white line
drawings, black ones. They are drawn smooth, with their own proportions, with
no frame, shadow or tint that could read as a status. One made for the
game's dark world can vanish on a white page, so a picture that is not
opaque, of which under a tenth of the square stands out from the page
(CONTRAST) and more would from the other theme's colour, gets a small square
of that colour behind it. At the 3:1 of a control's outline one icon in eight
had one, most of them plain to see without and the square louder than the
picture; at 1.6:1 it is 1.5% on the light page and 3.5% on the dark, the ones
that do vanish (1,500 of the icons, looked at both ways at 20 px). The muted
form, grey and at two thirds strength, is a player who has left the fight
and, on the canvas, one who is dead or lost; it never moves. (At half
strength a 16 px one could not be found on the dark canvas.)

A moving icon plays by the clock, not by a count of ticks, so one player's
icon is at the same frame everywhere and a slow machine skips frames instead
of slowing down. Where icons keep still it is at its resting frame: the first
of its first ten with a quarter of its pixels to be seen, since some fade in
from nothing.

A page asks for an icon by an address, picon:<n>, whose number is given out
once a run to each icon, size, theme and form. A page's own count would not
do: Qt keeps a picture a page was given (QTextDocument.addResource, which the
movement uses) when the next page is set, so picon:1 there would be the last
page's player, after Hide names was switched on too. The number says nothing
of the player.

### src/player_icon_book.py

*[src/player_icon_book.py:1](../src/player_icon_book.py#L1)*

The players' custom icons of the LibCustomIcons addon, read from the copy
the user has installed: whose icon is which file, and a file's frames.

Design: Players' own icons. LibCustomIcons, by m00nyONE and seadotarley
(Artistic License 2.0), is the library the raid addons take a player's
custom icon from: a table from @handle to a small picture. The pictures are
the players' own, so the app bundles none, copies none and fetches none. It
shows what is on the user's disk, and with no addon there are no icons.

The tables are Lua files the addon's manifest lists, and no Lua is run. In
the version of 2026-11-30 every one of their 5,810 entries is one line in
one of three shapes, matched as text:

```
    s["@handle"] = "LibCustomIcons/icons/<folder>/<file>.dds"
    a["@handle"] = {"LibCustomIcons/icons/<folder>/<file>.dds", 7, 7, 20}
    s["@handle"] = s["@other"]
```

s is the still icons, a the moving ones: the sheet's columns and rows of
frames, read left to right and top to bottom, and the frames a second. A
later line replaces an earlier one, as it does in the game. The addon's own
reader (api.lua) also takes an entry cut out of a shared picture, its left,
right, top and bottom and the picture's width and height after the rest;
this version has none and a note in it says they are coming, so those are
read too. A line of any other shape is skipped.

A handle is looked up exactly, as the addon does: 9 of the handles differ
from another's by case alone. 409 players have both kinds of icon
(IconBook.icon has the rule). An icon that is the game's own art (9
entries, /esoui/...) is none here: the app has no such files.

Every file is another person's, so a path must stay inside the addon's
folder, a file is at most MAX_FILE long, and what cannot be read is no icon
and never an error.

A name is read as text before the disk is asked about it (issue #390). To
ask the disk where a path really is, with its links followed, is a visit
of its own: for a name that starts with two slashes it goes to the machine
the name gives. So a name that by its text alone is no file of the folder
is refused unasked (``inside``):

- one that starts with a slash: a disk's root, or another machine's share;
- one with a part that holds a colon: a drive, or a stream of a file;
- one with a part that ends in a dot or a space. That is ``..``, also
  where the path would end up inside again, and it is a part Windows
  shortens before it looks, so that the file asked for would have another
  name than the one read here;
- one with a part that names a device of Windows (_DEVICES: CON, NUL,
  COM1 and the like), whatever follows its first dot. By Microsoft's rules
  for names such a name is the device in every folder, ``NUL.txt`` as much
  as ``NUL``. Measured on Windows 11 (build 26300): ``icons/nul`` in the
  addon's folder is the null device, and ``icons/NUL.dds`` is not there.

The rules are the same on every system, and so stricter than some of
them. Linux and macOS take a colon, a dot at the end or a device's name
for part of a file's name, and Windows 11 takes a device's name with an
ending for one, as measured above, where Windows 10 does not. One addon
is read on all of them, so a name that any of them would not read as a
file is no file here. No name of the addon as measured below breaks a
rule.

Then the disk is asked for what the text cannot show: a link in the
folder. It is asked for the entry of each part in turn, which it answers
without following a link, and a part that is a symbolic link or a junction
is where the name ends: it is no file, wherever the link leads, also to
another place in the folder. No link is followed, because to follow one is
to visit the place it leads to. The addon's folder itself is the user's
own, and may be a link or be reached through one.

Measured on the addon of 2026-11-30 as installed: the rules refuse none of
the 32 Lua files its manifest lists and none of the 5,668 different
picture paths its tables name, every answer is the file it was before, and
none of the 5,803 files and folders in it is a link. A name of three parts
takes about 0.3 ms, as it did (three runs: 0.29 to 0.35 ms, against 0.24
to 0.32 ms with the path resolved, in a folder OneDrive keeps). The app
asks for the 32 files at a start and for one picture per icon it draws.

### src/addon_folder.py

*[src/addon_folder.py:1](../src/addon_folder.py#L1)*

Where the game's addons are: the AddOns folder of the install the log in use
belongs to, and an addon in it. Read only: nothing here writes to it.

Design: Which AddOns folder is the current one. A machine can hold several.
The maintainer's had three on 2026-12-14: the real one under
OneDrive\Documents, one with a single addon left under Documents from
before Windows moved that folder to OneDrive, and an empty one of the test
server. The log says which is right, since the game writes Encounter.log to
<user folder>\live\Logs and loads addons from <user folder>\live\AddOns
beside it. So the folders are tried in this order (candidates):

1. the one chosen in Settings, and then no other: a choice that holds no
   addon is said to hold none, never quietly passed over;
2. the one beside the live log's folder, whether that log was configured or
   found. It holds under Wine and Proton too, with no list of paths. A log
   open for review says nothing: a split can be in any folder;
3. live\AddOns under the Documents folder the system reports (the caller's:
   gui.player_icons asks Qt), for a log kept somewhere else.

The first that holds the addon is taken, else the first there is, so that
Settings can say where it looked.

Which folder in it is the addon: the one of the addon's name that has a
manifest of that name in it, <Name>\<Name>.addon or .txt. The game loads
no other: since API version 100021 only a manifest named after its folder
is one. The name is the test and the version is not. That folder on the
maintainer's machine had four older copies beside it, LibCustomIcons-bak
and the like, each with a LibCustomIcons.addon inside, and one is stamped
AddOnVersion 99999999. A copy of a library inside another addon's folder is
not looked for; none was found there.

### src/dds_texture.py

*[src/dds_texture.py:1](../src/dds_texture.py#L1)*

A reader for the game's .dds textures: the few kinds an addon's icons use.

Design: Reading .dds textures. An addon ships its pictures as DirectDraw
surfaces, and nothing the app ships can open one: Qt as it is bundled
(6.12.1) has no dds among its image formats, and Pillow, which the icon
scripts convert the game's own art with, is a build-time package. Shipping Pillow for this would put a package that closed 41
advisories in one release (13.0.0, 2026-10-16) between the app and files
other people wrote, so the app reads them itself: four kinds cover all
5,668 pictures LibCustomIcons 2026-11-30 refers to (DXT5 88%, DXT1 11%,
DXT3 and 32-bit uncompressed the rest).

A DXT texture is a grid of 4x4 pixel blocks, each decodable alone, so
decode() takes a rectangle and reads the blocks under it and no others.
That is what makes plain Python fast enough. An icon is 64 blocks, under a
millisecond; an animation is one sheet of up to 222 such frames, 852 KB at
the largest, which took over a second whole, and is decoded a frame at a
time as it plays.

The files are other people's, so every size is checked before it is used:
the header's own sizes, a side of MAX_SIDE at most, and data enough for the
picture the header promises. Anything else is a DdsError, which the caller
draws as no picture.

### FightView._icons_step

*[src/gui/fight_view.py:1148](../src/gui/fight_view.py#L1148)*

Design: Players' icons move on a page. As the taunt marks do
(_pulse_step): each moving icon whose frame is not the one last
drawn is given to the document again and painted, with no layout.
The icons are one column, so that strip is all that is painted,
and nothing is while no frame changed or the window is
minimised. Three moving icons in a table of twelve cost about 1%
of a core while the page is on screen (0.3 to 0.9 ms a step).

## A player's role as an icon

### src/gui/role_icons.py

*[src/gui/role_icons.py:1](../src/gui/role_icons.py#L1)*

Design: The role as an icon (issue #556). A player's role was a letter in the
tables (T, H or D, in the role's colour) and, in the fight replay, the shape
round their number: a square, a diamond or a circle. The letters and the
shapes had to be learned. Three icons say it now: a shield for a tank, a cross
for a healer, a sword for a damage dealer.

Which surfaces: the lists where a reader looks for one player among many. The
fight table, the Healing tab's ranking, the Deaths tab's and the Instance
tab's tables have the icon where the letter stood, in the role's colour, as
large as the class icon (gui.class_icons); the replay has it in its badge and
its table, in the text's colour, and its marks take the shield's and the
cross's shape (gui.positions_canvas says why neither is coloured there). Not
in the pickers, in 'anon (T, DK)', in hover texts or in copies: a paste
carries text alone, and keeps the letter, a selection's too
(FightView.createMimeDataFromSelection).

The letter stays wherever there is no icon: a companion's C, a role the app
does not know (#323: a U), and a page drawn without the icon cache.

The drawings are the app's own, on a grid of 16 units, filled with one
colour. The game's role icons (esoui/art/tutorial/lfg_tank_up.dds and
gamepad/gp_lfg_tank.dds, the healer's and the damage dealer's beside them)
were looked at first. Measured at 16 px, the game's cut to their own edges
first, as the share of the square that reaches 3:1 against the page, from the
least of the three to the most (2026-12-29):

```
    ============================  ==================  ==================
    set                           light (#ffffff)     dark (#2d2d2d)
    ============================  ==================  ==================
    drawn, in the role's colour   22% to 45%          20% to 45%
    the game's, 32 px             34% to 56%          12% to 32%
    the game's, 64 px             14% to 25%          21% to 43%
    ============================  ==================  ==================
```

The game's lose their outline at 16 and 20 px, where the healer's is a blot;
the drawn ones keep it, need no file, and take any colour.

In a table the icon is a link that goes nowhere, as the class icon is: its
hover names the role (tooltips), the view's search finds it by that name
(find_names), which begins with the letter it took the place of, and its alt
text is the name, which is what a screen reader hears
(gui.fight_view.accessible_text). A page asks for it by an address, a tank's
is role:T?color=1565c0&px=20, which FightView.loadResource answers from here
(image): one picture per role, colour, size and ratio, kept for the session.

## Kill or wipe, time dead, and a boss's pulls in a row

### src/pull_outcome.py

*[src/pull_outcome.py:1](../src/pull_outcome.py#L1)*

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

### src/evening_pulls.py

*[src/evening_pulls.py:1](../src/evening_pulls.py#L1)*

A boss's pulls over an evening of new instances, counted together: for the
fight list, the Instance tab and the session recap, with no Qt.

A group that starts again after a death does so in a new instance, which is
a block of its own in the list (fight_blocks). Its bosses' pulls in a row
(pull_outcome.runs) end with the instance, so seven tries at Lokkestiiz in
seven instances were seven lines that added up nowhere. Here they are one:

```
    Lokkestiiz: 7 pulls in 7 instances, 2 kills, best of the others 9.3%
```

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

## The session recap: the fight list as text for Discord

### src/session_recap.py

*[src/session_recap.py:1](../src/session_recap.py#L1)*

The session recap (issue #171): the fight list as plain text for Discord,
for the raid lead who posts the night, not one fight.

Design: the recap is the list's own two groupings written out. Each
instance block (fight_blocks) gets a heading with its zone, the time it
spans and the group's size; under it, one line per boss's pulls in a row
(pull_outcome.runs), in the order they were fought; then the trash, as a
count and a time; then how many players had a possible build issue; then
the run's result when the block completed a trial. After the last instance of
an evening spent on one trial, the bosses pulled in two of its instances or
more, each with its pulls, kills and deaths over all of them
(evening_pulls): on a night of resets each instance's paragraph holds a pull
or two, and the count is what the night was. A boss killed on the
first pull is one line with the kill's time and boss dps. Two pulls or
more are the run row's summary, the kill's time and dps after it, then
the first two lines of its hover, the first deaths and the killers,
indented under it: what ended the pulls is the part of a progression
night nobody wants to retype. The hover's third line, the players
longest dead, is left out (see below).

The copy is plain lines: Discord keeps the breaks and wraps them on a
phone, where a code block would run off the side. A message is 2,000
characters at most; a long night is pasted in parts, and the status bar
says how long the copy is. Every name goes through the Hide names mask.
A recap posted to a channel is the wrong place to call players out, so
build issues are a count, never names, and the players longest dead,
the third line of the run row's hover, are left out (issue #301, the
maintainer's ask of 2026-12-05; the line was in the recap from #171
until then). The hover and the Instance tab, read in the app and not
posted, still name them. A recap still names a player where the log
gives them as a killer, on the first deaths and the killers lines: over
the 117 logs below, 5 handles in all, each a player the log credits with
a raid mechanic (Destructive Outbreak, Mirror Drain); issue #305 asks
whether to drop those too.

Each copy that names players, Copy fight, Copy session and Copy this
instance, comes in two forms: for Discord and as plain text. They differ
in the handles alone. Discord takes a pasted @name for a mention when it
is also the name of a member of the server, and pings them (the
maintainer's report of 2026-12-05: "unnecessary pings"); a fight's copy
names the whole group, a recap a player only as a killer. The form for
Discord writes each handle as inline code, `@name`, which Discord reads
for no mention; the plain form leaves them as they are, for a paste where
the backticks would only be noise. The handle is put in code where the name
is written, by the mask every name of a copy already goes through
(gui.name_mask.DiscordMask), and not found again in the finished text: a
handle holds full stops, apostrophes, hyphens and underscores, so where
one ends in a line of words is a guess. A name Hide names hides stays its
blocks, which name nobody. The buttons, Ctrl+C, Ctrl+Shift+C and the
Instance page's first link give the form for Discord, where the copies
are pasted; the plain form is under each button's arrow, on Ctrl+P and
Ctrl+Shift+P (P for plain), and the page's second link. The menu of the
two forms belongs to the button's action, not to the button, so a button
the toolbar has moved into its overflow menu still offers both, and the
plain form's key is the window's, so it works wherever the button is. The
positions window's Ctrl+C is left as it was, a table with tabs between
its cells, which is for a spreadsheet and not for a chat.

Measured over one split log per zone (2026-12-05: 117 logs, 2,295
fights): the fights' copies held 13,184 handles and the recaps 100 (5
once #301 took the players longest dead out of them, and 110 of the 113
recaps then the same in both forms), every one in code in the form for
Discord, which was the plain form to the letter once the backticks were
taken out. The 232 handles held 30
underscores, 12 full stops, 10 hyphens and an apostrophe, and no
backtick; one would still be written as an apostrophe, so that no handle
can end its code (gui.name_mask.inline_code), a log being a file anyone
can write. Nothing
else in the copies is Markdown to Discord, so nothing else is escaped:
the one find was an ability's name with underscores inside its words,
which Discord leaves alone.

The sums in the data the lines come from (2026-11-01, 378 split
sessions): a median session had 18 fights, 4 boss fights over 3 bosses
and 15 minutes in combat (p90 44 fights), so a typical recap is under 15
lines.

### src/fight_blocks.py

*[src/fight_blocks.py:1](../src/fight_blocks.py#L1)*

The fights of one instance, as the fight list groups them (issue #129),
in one place with no Qt: gui.fight_list draws them as blocks, the engine
reads the newest one for the pulls' 'Cut' and 'group went on'
(pull_outcome.mark_context), and the session recap writes one per block
(session_recap). gui.fight_list's docstring has the design.

A new block starts at a fight in another zone or at another difficulty
than the fight before, at the first fight after a completed run, even in
the same zone, or at a fight in another run of the trial. The zone is told
by its id (a solo dungeon shares its name with the group dungeon) and by
its name only when the entry has none.

A new instance of the same trial: a group that starts again after a death
leaves and comes back into a new instance, in the same zone, at the same
difficulty and with no run completed, and its evening was one block. The
log does tell the instances apart, by the run's start in Unix ms, which the
engine keeps on each fight (FightHistoryEntry.trial_run):

```
    TRIAL_INIT,12,F,F,0,0,F,0               entering an instance not begun
    BEGIN_TRIAL,12,1797936463843            its timer starts
    TRIAL_INIT,12,T,F,1797936463843,0,F,0   back into it, or a new session
```

Measured on the maintainer's splits (2026-12-29, 422 sessions with 245 runs
of 17 trials and arenas). All 5,127 veteran fights in them came after a line
that gave their run's start. Of the neighbouring fights in one trial with a
zone change or a new session between them and no completed run, 35 pairs had
two different starts, 25 of them in one session, on four Sunspire evenings:
new instances, which were one block. The other 10 pairs, a relog or the log
turned off and on, had the same start to the millisecond, their fights up to
949 s apart: they stay one block. No pair had a start on one side only, and
two such fights are not parted.

A normal trial and a dungeon write none of these lines, so two visits in a
row there are one block still, a new instance or not: 47 such pairs in the
same splits, all in dungeons, 20 of them in one session. What else their
lines show of a new instance has not been looked into.

## Fight history across sessions: the index of boss fights

### src/fight_index.py

*[src/fight_index.py:1](../src/fight_index.py#L1)*

Fight history across sessions (issue #170, no Qt): every boss fight's
figures in a JSON Lines file beside the config, read back so a pull is set
against the group's own earlier kills of the boss, and a player against
their own.

Design: the fight history (fight_history.FightHistory) lives for a
session, and the split logs the app writes are never read again, so a kill
had nothing to be read against. The index keeps one line per boss fight
(a fight with a pull, pull_outcome), kill or not, written by the GUI when
the engine sends the fight and again when it sends it updated. Nothing is
parsed for it: the line is the entry's own figures. Builds are not kept.

- **Where**: ``fights.jsonl`` beside the config (the AppConfig folder,
  ``%LOCALAPPDATA%\esolog-tail`` on Windows, ``~/.config/esolog-tail`` on
  Linux), never in the split folder, so split retention never deletes it.
  Plain JSON Lines, one object per line, handles in clear as in the logs.
- **Key**: the fight's start in Unix seconds (pull['start_s'], the
  session's BEGIN_LOG time plus the fight's own offset), so the live
  fight, its replay at the next start and a backfill of its split file all
  write the same key. A line is only appended when it differs from the one
  already held under its key, and readers take the last line per key: an
  update appends, a restart's replay of the session appends nothing.
- **A bad line**: a line that does not parse (a crash halfway through a
  write, a hand edit) is skipped and counted; the rest of the file reads.
  A file another program holds open (a sync client) keeps its lines
  queued and retries at the next write, never raising.
- **Backfill**: the split folder's logs (and the logs in its zips), newest
  first, through the engine itself (review_load.replay_log), on the
  review thread with its cancel and progress, so every figure is the
  app's own. Byte-identical copies, zipped or not, are skipped by a hash
  of their first 256 KB and their size. A session's re-splits that the
  old splitter cut short (issue #85) are read too, shortest first, so
  where two hold one fight the longest log's line is the one kept: in the
  maintainer's folder 20 such logs in 10 sessions. The live log's newest
  session is left out: the splitter may still be writing its split (the
  temp name lasts only until the zone is known), and the window indexes
  that session itself as it replays and follows it. Each log done is
  noted in ``fights-backfill.json`` beside the index, by its own name
  (which a zip of it keeps) and with its copy mark, once its lines are
  written, so a cancelled backfill carries on where it stopped. A first
  build of the maintainer's split folder (398 logs, 36.8 GB) took 44
  minutes on one thread, 13.8 MB/s, and wrote 2,414 lines, 3.0 MB.

Comparisons (the issue's measurements: 179 bosses killed, 23 in 10 or
more sessions; Lord Falgravn's kills 265k to 953k; a standing Sunspire
group shares 10 handles between sessions while Kyne's Aegis and Lucent
Citadel pugs share one, and 8 or more named players in three fights in
four):

- **The pull** in the fight pane: the group's boss dps (all damage in a
  fight with no boss figure) against the earlier kills of the same boss
  at the same difficulty in the same zone, always, and against a narrower
  set when one holds enough: kills with ROSTER_MIN or more of tonight's
  named players on the same game version when SET_MIN or more remain, else
  those kills on any version when SET_MIN or more remain. The line names
  the set it used. Only kills before this fight count, so a fight read
  later is set against its own past.
- **A player** in their name's hover: their boss dps in their last
  PLAYER_LAST kills of the boss in the index, with you (the logging
  player) or as you.
- **A boss's pulls in a row** (gui.fight_list's run row): the best earlier
  kill of the boss with ROSTER_MIN or more of the run's named players.

Anonymous players (no handle in the log) are kept without one and never
matched. The game version is the session's own (BEGIN_LOG), so a patch
narrows the set by itself.

Known twins (issue #354, boss_encounters) share an in-memory boss key and
comparison label. In a zone of the list, new lines also store the engine's
encounter_id (empty for another or an ambiguous fight); lines lacking it
use zone-scoped member-name aliases. Lines of other zones never hold it:
the engine looked for nothing there. An empty one would keep a fight out
of an encounter listed later, and every stored boss fight would be written
once more when its log is read again. A deliberate non-match must not be
reclassified by the filtered names alone. The individual boss and observed
bosses are unchanged, and the last line per fight key still counts once.

The aliases are English, and a log names its bosses in the language of the
game's client. So a twin pull also looks for older lines under the names
its own log gives the pair, and the names newer lines of the pair hold
(FightIndex.kills): without that, such a client's earlier twin kills were
all lost to the comparison.

Twin kills stored before issue #382 can be wipes (pull_outcome, Known
twins), and their lines do not say what the other twin was last seen at. A
twin pull's line now holds both, ``twins``, and the next backfill notes the
log of each twin kill without it as not read yet, so that it, or a later one
should it stop, reads it like any new log, other fights and all. A kill's
log is the last one begun by its start, by the start in the log's name,
which the line keeps as ``sought_in`` until the log's own line replaces it:
a kill whose log is gone stays as it is, and is not sought in the same log
twice. In the maintainer's index that was 47 kills in 38 logs of 438, 15
minutes, and all 47 were found: ten are no kills now, and Count Ryelaz and
Zilyesset's 41 veteran kills, median 411k, became 31, median 457k. A line's
deaths could have spared 27 of the logs, but not every false kill has many
(pull_outcome's other tests). A client in another language, whose older
lines name no twin of the list, keeps its older kills as they are.

A boss in several units (pull_outcome) was read by the unit that took the
most damage until format 2, so its stored kills can be wipes and its
stored wipes kills. A line now says ``units`` where the pull was read from
more than that unit, or from another: the boss as the fight ended. A
backfill takes every format 1 line of such a boss and reads its log again
as it does a doubtful twin kill's, once. It takes the lines that are no
kill as well, though only kills are read back (kills): one of them can be
a kill that was not seen. The index cannot tell such a boss from its older
lines, so it starts from the seven whose verdict the change turned in the
maintainer's 436 logs (SEVERAL_UNITS, by their English names) and learns
any other from the first pull the app reads of it after the update: the
session replayed at the next start, or a log a build reads, and that build
then goes on to the logs of the boss's older lines in a pass of their own
(backfill). Until then that boss's older lines stay as they are.

The list is there because learning alone left most of them. On a copy of
the maintainer's index (2,652 lines, all of format 1), with the session of
2026-12-13 replayed as the window does and one build over the logs of four
of the zones (9 logs read in 320 s, the last of them in a second pass),
the 18 stored kills of the Shapers of Flesh became 5 kills, 12 wipes and
one left, and a kill of Velidreth stored as left was found. The 33 stored
kills of the Reef Guardian and the lines of Symphony of Blades stayed as
they were: no log still to read showed either boss in several units.

## Death recaps

### src/death_recap.py

*[src/death_recap.py:1](../src/death_recap.py#L1)*

Death recap recording: what hit and healed a player in the seconds before
each death, for the GUI's per-player recap.

The analyzer passes every COMBAT_EVENT whose target is a player to record();
a short per-player history is kept, and note_death() turns that history into
the recap a frontend renders. Times are raw log-relative milliseconds.

How the log writes a death (checked against live trial, arena and dungeon
logs):

- The dying unit's event is DIED, or KILLING_BLOW when the killer is a player
  (friendly fire, PvP). Its source and ability name the killer.
- A fall into lava, off a ledge or out of the map is one KILLED_BY_SUBZONE
  line and nothing else (issue #184): no DIED within ten seconds either side,
  the source unit 0 with an empty state, ability and cast track 0, the dying
  player in the target block at 0 health. Until #184 the engine did not
  count it, so the death had no recap, no time dead and the pull read as if
  nobody died. The recap names no killer, gives FALL_DEATH as what killed
  and carries cause FALL_CAUSE. Only a player's counts: the logs hold none
  on an enemy, and one there would read as the group's kill. Every one of the 18 in the maintainer's logs (2025-10 to 2026-11)
  was the writer's own: 17 falls on Sunspire's Temple Grounds, all outside a
  fight, and one into Rahdgarak's lava in Vateshran Hollows, 26 ms before
  END_COMBAT. A FALLING line came before only that last one, and FALLING
  lines carry whatever ability the player had (Bash, a fire or shock id),
  so they make no recap row.
- Some player deaths have no death line at all (issue #221): 1,366 of the
  17,976 deaths in fights in the maintainer's 391 split logs (7.6%), from
  7.1% in dungeons to 8.0% in arenas. The player's state reads health 0,
  they stay down, and they come back by a resurrection or a release. The
  engine counts such a death when the player's state, on any line that
  carries it, reads 0 for pull_outcome.ZERO_HEALTH_HOLD_MS and no death
  line names the player meanwhile (esolog_tail's _note_zero_state); one up
  again sooner was no death. It is timed at the first 0. Its killer and
  ability are the hit that left the player at 0: the line that first
  showed the 0, or one logged up to KILLING_BLOW_GRACE_MS after it
  (blow_fields), else the last hit on the player at or before it,
  KILLER_WINDOW_MS back at most (last_hit_fields; often a hit of 0 with
  the overkill in the overflow), else NO_HIT_DEATH. The recap carries
  cause HEALTH_CAUSE so a frontend can say the death was read from health.
  A death line up to pull_outcome.ZERO_LINE_SAME_MS after it, the player
  not seen up between, is the same death written late, and keeps that
  recap. Each player's history is kept that hold longer than the window,
  so the corpse's hits and heals in the hold cut neither the recap's
  window nor the killer's.
- The killing blow's own damage line usually comes *after* that event, 0-2 ms
  later, carrying the overkill in the overflow field.
- hitValue is what actually reached (or restored) health; the target's unit
  state on the line is the state after the event.
- DAMAGE_SHIELDED lines come just before the hit they absorbed, with the
  attacker as source, the same castTrackId, and the shield as the ability.
  Several shields can soak one hit, and the death event can sit between the
  shields and the hit.

Each row also carries the kinds of the hit (damage_kinds, issue #73): its
damage type, and whether it was an area hit, read from the cast index the
analyzer shares with the recorder (a cast that struck two or more units),
with the rule that decided and the number of players the cast struck. Rows
are classed when the recap is built or refilled, and once more when the
fight ends (refresh_fight), so a ground effect that reached a second player
seconds after the death still reads as area. Pure overheals (a heal line
whose hit value is zero) are kept in the window for the recap's overheal
sum but never become rows.

The window is a setting (issue #95): 1 to 10 seconds, read from the config
when the engine is built (app_startup), so a Settings save, which rebuilds
the engine and replays the session, rebuilds the fights already listed with
the new window. Each recap records the window it was built with
('window_ms'), so a frontend names the right number of seconds for a fight
recorded under another setting, and a recap from before the key existed
reads as the old fixed five (LEGACY_WINDOW_MS).

The default is 3 (issue #133, 5 before). Replaying 24 split logs of
October 2026 (1,550 player deaths, mostly veteran trials) with a 10 second
window and measuring each narrower one against it: the drop from half
health to the death fits in 3 seconds for 71% of deaths (77% at 5, 41% at
1), in a table of 5 rows at the median (7 at 5). What 3 gives up is the
biggest hit of the last 10 seconds in 9% of deaths (6% at 5) and the last
heal in 13% (9% at 5). 1 second is a "what killed me" view: three rows at
the median, and in 28% of deaths nothing the Killed by line does not
already say. No window came out empty, since the killing blow is logged up
to KILLING_BLOW_GRACE_MS after the death. Only new installs get 3: the
main window saves the whole merged config on close, so everyone on 0.20.0
or later has a stored 5 that cannot be told from a chosen one, and it is
kept.

A recap also carries the dying player's own casts in its window ('casts',
issue #214), which the recap's table shows among the hits and heals, so a
reader sees what the player was pressing as the damage came in. They come
from the engine's cast recorder (casts.CastRecorder) when the death is
counted, by its rules: one cast per castTrackId, begun in the window up
to the death, a proc the game writes as a cast over and over left out
unless it is of a skill on the player's bars. They are kept apart from
'events', so the window's sums by kind never count them.

### ESOLogAnalyzer._note_zero_state

*[src/esolog_tail.py:4189](../src/esolog_tail.py#L4189)*

The unit state at fields[*at*] (unitId, health, magicka, stamina,
...) when it reads 0, or is the state of a player followed at 0
(_at_zero_units), on any line that carries one, for the deaths the
log writes no line for (issue #221). *now_ms* None: the line's own
time (BEGIN_CAST, which the parser stamps 0); *player*: the unit's
record when the caller has it; *may_wait* False: a resurrection's or
a release's line, which shows the corpse at 0 and starts no wait;
*as_zero*: read the state as 0 (a corpse's regeneration tick).

Design: 7.6% of the deaths in fights in the maintainer's 391 split
logs (1,366 of 17,976) have no DIED, KILLING_BLOW or
KILLED_BY_SUBZONE. The player's state reads 0 and stays there until
a resurrection or a release (see death_recap). So each group player
whose state reads 0 is followed from that line (a ZeroRun) until a
state shows them up again, on whatever line carries the state: the
first 0 is on an effect's or a cast's line in nearly a third of
those deaths (players out of the logging player's combat range or
in another area: Cloudrest's portal, Sunspire's), and a combat event
shows some only on the resurrection's own line. A run that begins
while a fight runs is WAITING: a death line names the death
(_record_player_death counts it as before, the run LINED), a state
with health within pull_outcome.ZERO_HEALTH_HOLD_MS was no death
(every 0 a player survived in those logs lasted under 1 s), and a
run that lasts that long is a death at the first 0 (COUNTED,
_settle_zero_health). A run that begins between fights is a corpse
from before the pull (OFF) and never counts. Nor does the run of a
player the fight holds dead who is back on a new unit id, which
begins at their return (_zero_unit_back). A death line opens a
LINED run of its own if no run is open, so a corpse is followed
until it is up again whatever line shows that, not only until a
combat event does. The run's end is also the end of the player's
time dead (pull_outcome.TimeDead.alive, issue #223): a combat event
alone, the rule before, showed half of all revives 10 s or more
late, since an own revive or a resurrection shows first on an effect's,
a cast's or a regeneration tick's line. In a LINED or COUNTED run a state
with health in the death's first REVIVE_MIN_MS is the dying lines'
own, as for time dead. Only the logging player and those grouped
with them are followed (player_of names any player unit, strangers
overland included), and not in a form with no stamina pool: the
Infinite Archive's tome-hold polymorph is knocked to 0 and restored
when its minigame ends, with no death. A log session that begins in
the middle of a fight has no BEGIN_COMBAT for it, so nothing tells
its deaths from corpses before the pull: those with no death line
are not counted (death lines are).

A state with no health pool, or the 1/1 placeholder the log writes
for a unit it has no state for, says nothing. Nor does a corpse's
state: health above 0 with magicka and stamina both at 0 (the dead
player's own healing ticks, _corpse_pools), or the stale health a
corpse's regeneration tick wrote, equal to its own regeneration and
repeated by later lines for seconds until a resurrection writes 0
again (_handle_health_regen keeps it in _corpse_health).

## Kinds of damage: direct or over time, area or single target, Martial or Magical

### src/damage_kinds.py

*[src/damage_kinds.py:1](../src/damage_kinds.py#L1)*

The kinds of damage: direct or over time, area or single target, Martial or
Magical, and what shields, blocks, heals and overheal did (issue #73).
Engine side, no Qt. The death recap and the build window draw the same
summary from the same rules, so a reader learns one vocabulary.

Design. The Warfare champion point stars act on four splits of a hit, and
the encounter log carries three of them on every COMBAT_EVENT line:

- **Direct or over time** is the result: DAMAGE, CRITICAL_DAMAGE and
  BLOCKED_DAMAGE are direct, DOT_TICK and DOT_TICK_CRITICAL are over time
  (Master-at-Arms and Thaumaturge for damage dealt, Ironclad and Enduring
  Resolve for damage taken). FALL_DAMAGE is neither and is named "fall".
- **Martial or Magical** is the damage type: PHYSICAL, BLEED, POISON and
  DISEASE are Martial (Mighty, Hardy), MAGIC, FIRE, COLD and SHOCK are
  Magical (War Mage, Elemental Aegis). OBLIVION belongs to neither and no
  star reduces it; DROWN, GENERIC, NONE, EARTH and any type a later patch
  adds are "untyped" and shown under the log's own word, never refused.
  Over 87 of Chris's split logs (11.6 million combat lines, 6,831 player
  deaths; 2026-10-27) the damage that reached players' health was 885M
  Magical, 411M Martial, 44M Oblivion and 20M fall, drowning or untyped,
  89% of it direct and 11% ticks; the death lines by type were MAGIC 1,434,
  PHYSICAL 1,391, SHOCK 1,257, FIRE 1,053, OBLIVION 770, COLD 587, POISON
  243, GENERIC 59, BLEED 17, DISEASE 17, DROWN 3. EARTH appeared on five
  hits, NONE on REFLECTED lines and on the zero-value DAMAGE line the game
  writes beside a DAMAGE_SHIELDED line when a shield took the whole hit.
- **Blocked, absorbed, avoided.** A BLOCKED_DAMAGE hit value is what got
  through the block and counts as direct damage; how much the block
  prevented is not in the log, so it is never stated. A DAMAGE_SHIELDED
  line is what a shield absorbed and is never added to the damage that
  reached health (shields absorbed 726M on players in the survey, more than
  any one damage type reached health). DODGED and MISS are counted, not
  summed. IMMUNE and REFLECTED are not counted.
- **Healing.** HEAL and CRITICAL_HEAL are direct heals, HOT_TICK and
  HOT_TICK_CRITICAL heals over time (Focused Mending, Swift Renewal); the hit
  value is healing received and the overflow is overheal (1.17B received against 12.4B
  overheal in the survey; 3.1M of 3.6M heal lines were pure overheal).
  HEAL_ABSORBED is healing a healing-absorb effect ate. The killing blow's
  overflow is overkill (written on 6,039 of 6,398 killing blows; a blow
  written as BLOCKED_DAMAGE or FALL_DAMAGE carries none).

**Area or single target is not in the log** (Biting Aura and Deadly Aim,
Unassailable and Duelist's Rebuff), and is read from the cast id. Every
hostile hit on a player in the survey carried a non-zero castTrackId, and
grouping hits by (source unit, cast id) separates the mechanics that kill
groups from the attacks that pick one player: Maelstrom's 147 casts struck
up to 12 players each, Grievous Pulse's 38 casts struck more than one player
every time, Oppressive Bolts' 266 casts 98% of the time; Piercing Hailstone,
Venom Injection, Temporal Splinters, Swipe, Claw and Clash struck one unit
per cast, always. So a hit is area when its cast struck two or more distinct
units in the fight, counting hits before and after it; a hit of a cast that
struck one unit is area when a cast of the same ability struck two or more
earlier in the zone session (a repeat pull of the same boss); for a player's
or pet's own ability with no such evidence the bundled table of player
skills' target kinds decides (data/skills/ability_targets.json, Area, Cone
and Ground against Enemy, from UESP's skill table); otherwise single target.
Monster abilities never consult the table: UESP's target field calls
Oppressive Bolts and other group-wide mechanics "Enemy", and knew only 74%
of the hostile damage in the survey, so for monsters the log is the better
judge. The rule that classed a hit is kept beside it, so a reader can be
told "this cast hit 8 players" or "no cast of this ability struck two
players this session". Melee against ranged is not attempted: the log has no
range, its unit positions are normalised map coordinates whose scale differs
by map, and no Warfare star reads it.

A session's cast index and a fight's damage-taken tallies cost a few
dictionaries: the (source, cast) map is cleared at each fight's end, the
per-ability memory with the zone session (unit ids start over), and a cast's
pending amounts are dropped the moment it hits a second target.

## The damage taken window: by source and by healer, over the whole fight

### src/gui/taken_render.py

*[src/gui/taken_render.py:1](../src/gui/taken_render.py#L1)*

Damage taken window: one player's damage taken and healing received over a
whole fight, by kind, by the unit that did it and by the unit that healed
(issue #98). The death recap keeps the last seconds before each death and
is only there for a player who died; this window has no event table, only
the fight's totals, so it opens for any player.

Design. What a tank wants to know after a pull is what hit them, who hit
them and whether the healing kept up, none of which the fight pane or the
build window says. The data is the player dict's 'taken' key, as
damage_kinds.TakenTally.snapshot writes it for every player in every fight.
The shape follows a survey of three veteran trial logs (Dreadsail Reef,
Sunspire, Halls of Fabrication; 48 boss fights of a minute or more, 561
player-fights with damage taken; 2026-10-27):

- Every ability is listed, no cap. A tank took damage from a median 11
  distinct abilities (at most 26) and 8 units (at most 29), a DPS from 7
  and 5 or 6; the ten largest abilities carried everything in the median
  fight, so the table is short enough to read whole.
- Damage is grouped by the unit that did it, bosses first. The largest
  source carried about half the damage and the second a fifth, so "the
  boss against the adds" is the first question; units of one name are one
  row with their count, since adds come in packs (four Alkosh's Will on
  Nahviintaas). Bosses carried a median 44% of the damage taken in every
  role. The unit the log leaves unnamed (id 0: the environment, fall
  damage, some set procs) is its own row.
- The per-second figure divides by the fight time, pull to end, not the
  span of hits as the dps figures do: it is for comparing pulls, a quiet
  stretch is part of the answer, and the hits spanned only 64-80% of the
  fight (tanks most). Tanks took a median 1,016 a second, DPS 545, healers
  512.
- Healing is grouped by healer, with the healer's abilities under them.
  Six to eight units healed each player in the median fight (every group
  HoT counts) with 15-19 abilities between them; the largest healer gave
  51-65%, a tank's own heals 23% of what they received, a healer's own
  61%. A pet's heals (a Twilight Matriarch's) are a row of their own named
  after the owner, since the log names no pet.
- Under a healer, a skill is one row however many ids the game writes it
  under, its parts added up, as on Healing done (merged_abilities says
  why; issue #242). An ability whose every heal on this player overflowed
  is still a row, 0 received at 100% overheal, where Healing done names
  such abilities on one line under its table.
- Overheal is a share per row, never an amount: 91-96% of all healing on a
  player overflowed, so the amounts would be ten to twenty times the received
  figures and bury them. Healing received is the headline; the share tells a
  healer which HoTs were wasted on this player.
- Shields absorbed 54-67% as much again as the damage that reached health
  (tanks most), so the header gives the absorbed amount with that ratio,
  and the blocked hits as a count of the direct hits that reached health
  (tanks blocked 1,818 of 5,729 in the survey). What a block, armour or
  resistances prevented is not in the log and is never stated.

The kinds bars are the death recap's block (death_render.kinds_block_html)
so the two windows read alike; the player names go through the Hide names
mask (gui.name_mask), the sources and healers included.

### merged_abilities

*[src/gui/taken_render.py:325](../src/gui/taken_render.py#L325)*

The ability rows one per (name, pet or companion), their figures
summed (landed, overheal, hits, hot, direct), the icon and id of the
part that landed most, largest first. Healing received lists each
healer's abilities through it, and Healing done (healing_render) a
player's.

Design. The game writes one skill's effects under several ids:
Radiating Regeneration under 40079 and 46266, Budding Seeds' heal and
its HoT under 129434 and 85841, Evolving Runemend under four, Breath of
Life and Healing Thicket under more than one. Over the maintainer's 419
split logs (2026-11-21, issue #242; 2,547 healer-fights, the H rows of
boss fights of 30 s or more), 93% of the healer-fights had two ability
rows of one name, and those rows carried a quarter of all healing:
Radiating Regeneration's in 2,048 healer-fights (at the median its
first id landed all of it, so the second was a row of 0), Budding
Seeds' in 1,248, Breath of Life's in 165, Healing Thicket's in 61,
Evolving Runemend's in 57. Kept apart, they read as two skills of one
name with nothing to tell them apart, as Healing received showed
Healing Burst and Radiating Regeneration twice. One row per name reads
as the skills the healer used, with Kind giving the mix ('HoT 70% ·
direct 30%').

A row's 'via' ('pet' or 'companion'; none for the player's own heals)
keeps a pet's abilities apart from its owner's on Healing done; on
Healing received a pet is a healer of its own, so its rows carry none.
A row with no name is kept apart by its id. The merge is the page's:
the engine's rows (damage_kinds) stay one per id.

## Healing done: a player's heals, their own included, by ability and by player

### healing_token_parts

*[src/gui/fight_render.py:1182](../src/gui/fight_render.py#L1182)*

('4.1k', '46%'), the healing done a second of the fight and the
share of the group's, for a row that shows the healing token: a player
(not a companion) who healed anyone, themselves included, and is marked
H, or has HEAL_TOKEN_SHARE or more of the group's healing to others, or
is the fight's only player row, whose share is '' (it has all of it);
None for any other row.

Design. The healing token is muted, like the pen/crit token beside it,
and never ranks or colours a row: the table stays ranked by damage.

What it counts (issue #275). The figure is the player's healing done:
what their heals, and their pets', restored to other players and to
themselves, the heals Combat Metrics sums as healing out (see
damage_kinds.healing_done for why the heals on themselves count and
what makes a heal a player's own). Over the maintainer's 421 split
logs (2026-12-05; 3,176 boss fights of 30 s or more, 2,080 of them
with eight or more player rows), counting them raised a trial H row's
figure by a median 13% (p10 3%, p90 36%), from 2,957 to 3,427 a
second, and an H row's in a group of 2 to 7 by 37%. The group's figure
counts them too, so a share is a part of one whole: the heals on
themselves were a median 29% of a trial group's healing done (p10 18%,
p90 45%), an H row's share went from 44.5% to 35.7% and the H rows'
together from 89% to 71%. The order of the H rows changed in 91 of
1,730 trial fights with two or more. A row not marked H tops the
healing in 5.9% of trial fights (4.7% on healing to others; 110 of the
121 are tanks) and in 17.1% of the fights of 2 to 7 players with a
healer (4.3%).

Which rows show it. Every row the role guess marks H, and any other
with a tenth of the group's healing to others, so an off-healer and a
healer the guess reads as a tank (largest pool health) show it too.
That test stays on healing to others, though the figure shown counts
more: on the figure shown, a tenth would put a token on 1,536 trial
tank rows where 617 have one, in 46% of trial fights, 880 of them rows
that mostly healed themselves, and a higher bar drops the off-healers
first (at a fifth, 297 of the 617 are kept and 135 of the self-healers
remain). So counting the heals on themselves gave or took no row's
token but for two kinds: an H row that healed only themselves (10 of
3,890 trial H rows), and a fight's only player row, which shows the
figure without a share. Alone, a player healed themselves at a median
629 a second, and the token is the row's way to the tab that says
with what.

Over the maintainer's 419 split logs (2026-11-21; boss fights of 30 s
or more), an H row's share of a trial group's healing to others was a
median 44% (p10 26%), the H rows' together 88%; a T row's 1.2% and a D
row's 0.0% at the median, both reaching 80% or more. Rows not marked H
reached 10% in 4.0% of trial player-fights, a third of the fights, and
in 71% of the fights of 3 to 7 players, where the H rows held none of
the healing in the median fight; 144 rows at 10% or more that the
guess called tanks had a healer's skill lines. Between two pulls of
one boss 3.4% of rows gained or lost the token at 10% (1.6% at 20%,
5.7% at 5%); the hover gives the part to others the test reads.

The rate divides by the fight time, as Damage taken's figures do: the
dps time was 0.993 of it at the median, so the choice moves the figure
0.7% there. The group's figure sums the players' rows: a companion's
healing is its own row's, and is in its owner's figure only under
companions.accrue_to_owner, so summing companion rows too would count it
twice.

### healing_done

*[src/damage_kinds.py:622](../src/damage_kinds.py#L622)*

What one player's heals did in a fight, from the healer's side (the
player window's Healing done tab, issues #242 and #275): the healing
that landed on players, the player themselves included, with its
overheal, hits and HoT or direct split, by ability ('abilities') and by
the player healed ('targets', the player's own row marked 'own'), and
the two parts of the total: on other players ('others') and on
themselves ('own').

Design. Every heal on a player is kept already from the receiver's
side, by healer and ability (TakenTally.healers, for Healing received),
for any player unit, with a row of the fight's or not (a player whose
build never reached the log is still healed). Turning those rows round
as the fight's entry is built gives each healer's view at no cost per
line. *tallies* is the fight's receiver record id -> TakenTally, and
*healer* the player's record id:

- a player's heals are kept under their record, whatever unit they are on;
- a pet's heals (a Twilight Matriarch's) are its owner's, *record_of*
  taking the owner's unit to the record, and the ability rows say 'pet';
- a companion's heals are its own row's (companions.py), and the
  owner's too only with *companions* (Settings' companions.accrue_to_owner),
  then marked 'companion';
- heals on the healer, by themselves or their pet, are 'own', and the
  rest 'others': 'others' counts as the row's healing to others does
  (CombatEncounter.add_healing_to_player), the figure the role guess
  and the tank rule read, which stays what reached the rest of the
  group.

Heals on themselves count (issue #275). Until 0.46 the view was the
heals on others alone, with the heals on themselves one total beside
it. Combat Metrics sums both as healing out (LibCombat adds its
HEAL_SELF events to healingOutTotal), and most of a healer's heals on
themselves are their group heals landing on the caster: over the
maintainer's 421 split logs (2026-12-05; 3,176 boss fights of 30 s or
more), Combat Prayer, Echoing Vigor, Illustrious Healing, Radiating
Regeneration and Energy Orb were 60% of a trial healer's, so each of
those abilities' rows left part of the skill out. The heals on
themselves were a median 12% of a trial healer's healing done (p10 3%,
p90 27%), 82% of a tank's and all of a DPS's; without them the view
was empty for 71% of trial DPS rows, 36% of tank rows and over nine
solo rows in ten, most of whom had healed themselves.

A heal is a player's own when the log names them its source. That
takes in a synergy they took (Blood Feast, Harvest, Healing
Combustion; Undaunted Command in 41% of trial tank rows), a potion and
a lifesteal effect, whoever's skill offered it, as Combat Metrics has
it. Not in the view: a companion's heals on itself and heals on pets,
which no tally keeps (the tallies are the players').

The pure overheal lines (hit 0) count too, so the overheal is a share of
every heal: in the survey of #73, 3.1M of 3.6M heal lines were all
overheal. On themselves it is about what it is on others (92% against
91% for a trial healer, 81% against 90% for a tank). Replayed over the
maintainer's 421 split logs before and after #275 (2026-12-05; 9,701
fights), 'others' equalled the row's figure and the view as it was for
all 63,016 player rows, 'own' was unchanged, and the whole equalled its
two parts, its abilities' sum and its targets' sum; 38,257 rows had
heals on themselves. No other field of any entry changed, the replay
took no longer, and the slot is about 4% of the entries' size (2%
before, the entries 1.8% larger).

### src/gui/healing_render.py

*[src/gui/healing_render.py:1](../src/gui/healing_render.py#L1)*

The Healing done tab (issues #242 and #275): one player's heals over a
fight, on the rest of the group and on themselves, by ability and by the
player healed, from the player dict's 'healing_done'
(damage_kinds.healing_done).

Design. The fight pane's healing token says how much a player healed (see
fight_render); this page says with what and on whom, as Damage done does for
damage. The figures follow two surveys of the maintainer's split logs: 419
logs on 2026-11-21 (2,547 healer-fights, the H rows of boss fights of 30 s
or more), and 421 on 2026-12-05 (3,176 boss fights of 30 s or more) for the
heals on themselves:

- The headline is the row's healing done with its rate over the fight
  time and its share of the group's, the token's three figures. Under it
  are its two parts, what landed on other players and what landed on the
  player, the second with a link to Healing received, which lists a
  player's own heals by ability, marked own, and a pet's heals on its
  owner in the pet's row, marked pet (a pet is a healer of its own
  there), so the line names the pet mark too for a player with a pet's
  rows. Then the share of all their heals that overflowed.
- Heals on themselves count (issue #275; damage_kinds.healing_done says
  why, with the numbers). They are a median 12% of a trial healer's
  healing done, 82% of a tank's and all of a DPS's, so the page is no
  longer empty for most players who are not healers.
- Abilities are one row per name, a skill's ids added up, as on Healing
  received (taken_render.merged_abilities, which both pages use, says why
  with the numbers). A row is all the ability's heals, on others and on
  the player: no column splits them, since the two parts are under the
  headline and the player's own row is among the players healed. Kind
  gives the mix, 'HoT 70% · direct 30%'. A pet's abilities (a Twilight
  Matriarch's) are rows of their own, marked.
- A trial healer had a median 8 abilities that landed (at most 17), a tank
  4 and a DPS 1, so every one is listed. The abilities whose every heal
  overflowed are named on one line under the table, since a row of 0
  healed says nothing but that. A player none of whose heals landed has
  that line under the sentence that they healed nobody: with the heals on
  themselves counted that is a quarter of all player rows, trash fights
  included (16,046 of 63,016 in the replay of 2026-12-05, 9,308 before),
  mostly a Vigor or a passive ticking on a full bar, and the line says
  what it was.
- Overheal is a share of the row's heals, as on Healing received: about
  nine tenths of all healing in a trial overflows, on themselves as on
  others.
- The players healed follow, by what each received from this player: a
  median 11 others in a healer's trial fights, everyone else in the
  group. The player's own row is among them at its place by amount, marked
  own. A player without a row of the fight's (their build never reached
  the log) is listed too.

Names go through the Hide names mask (gui.name_mask), the players healed
included.

## The Healing tab: the group's healing and shields, by who gave them

### src/healing_sources.py

*[src/healing_sources.py:1](../src/healing_sources.py#L1)*

The group's healing and damage shields by who gave them (the fight's
Healing tab): whose shield absorbed a hit, and a fight's heals and absorbs
on its players added up by the player, companion or other unit they came
from. Engine side, no Qt.

Design: Who cast a shield. A heal's line names its healer. A damage
shield's does not: DAMAGE_SHIELDED is written on the hit the shield
stopped, with the attacker as its source, the shielded unit as its target
and the *shield's* ability as its ability (death_recap). The caster is on
another line, the EFFECT_CHANGED that put the shield on the target: source
the caster, target the shielded unit, the same ability id. So the engine
keeps, for every player, who last put each effect on them (EffectCasters,
from every GAINED and UPDATED on a player unit), and an absorb is credited
to the caster kept for its target and its ability.

Measured on 101 of the maintainer's split logs, one or more for each zone
(2026-12-05; 91,404 absorb lines on players, 316M absorbed against 601M of
healing that landed and 6.19B of overheal): 99.97% of the amount absorbed
had exactly one caster's effect of that ability live on the target at the
absorb's line. Two casters' effects of one ability were live at once on 3
lines (the later cast is credited), the effect had faded up to 0.8 s
before the absorb on 6 (the caster kept is still theirs: nothing is
forgotten at FADED), and 7 lines (0.02% of the amount) named an ability no
effect line had put on the target. Those last are kept as absorbed by an
unknown caster, so the absorbed total is whole. By caster, 53% of the
amount was absorbed by another player's shield, 46% by the player's own,
1.2% by a pet's.

No table of shield abilities is needed: the absorb's own line says which
ability the shield is, and the caster is looked up then. The memory is the
players' effects of one zone session (unit ids start over in the next),
a few hundred abilities for each player seen; past MOST_TARGETS players
(a city, Cyrodiil) the longest-kept half is dropped, the logging player's
group left in: it is seen first in a zone, and its shields are the ones
the page is about.

A pet's owner is read as the effect is noted and kept with the caster, not
looked up at the absorb: UNIT_REMOVED takes a pet's owner with it, and a
ward can outlast the pet that cast it.

Design: The group's healing by source. Every heal and every absorb on a
player is kept from the receiver's side (damage_kinds.TakenTally: healers
and shielders, by unit and ability). summary() turns a fight's tallies
round once more, as damage_kinds.healing_done does for one player, into one
row for each source and one for each ability, each amount counted once:

- a player's heals and shields are their row's, whatever unit they are on;
- a pet's are its owner's ('via' pet);
- a companion's are its own row's, and its owner's instead under Settings'
  companions.accrue_to_owner, as the fight pane's healing figure has it;
- a source's amounts on themselves ('own') are kept apart from those on
  other players: the two together are a player's healing done, the figure
  the maintainer chose for the fight pane and the Healing done tab (issue
  #275, as Combat Metrics has healing out), and the part on other players
  alone is what tells a healer from a tank keeping themselves up;
- a source with no row of the fight's (the unit the log leaves unnamed, a
  monster, a player whose build never reached the log, a shield with no
  caster known) is added up under 'outside', so the rows and it together
  are the whole;
- a source with no row counts only for what it gave a member of the group
  (a player with a row, or one the log marks as grouped with the logging
  player). The tallies are kept for every player unit the log shows, and
  outside an instance those are mostly strangers: over the 77 fights of a
  split of the Alik'r Desert (2026-11-04), 2,442,492 of the 2,702,658
  healing logged was passers-by healing themselves and each other, and
  260,166 was on the group. A row's own heals and
  shields count whoever they are on, a stranger too, as its healing figure
  on the fight pane does.

### src/gui/group_healing_render.py

*[src/gui/group_healing_render.py:1](../src/gui/group_healing_render.py#L1)*

The fight's Healing tab: the group's healing, overheal and damage shields
on one page, with who gave them, from the entry's 'healing'
(healing_sources.summary).

Design: The fight's Healing tab. The fight pane ranks the group by damage
and gives a healer one token; a player's Healing done tab says what that
player's heals did. This page is the group's side of both: who healed, how
much of it overflowed, what the shields absorbed and whose they were.

- The headline is everything that landed on the fight's players, with its
  rate over the fight time and the share of all healing that overflowed,
  then what damage shields absorbed, with how that compares to the
  healing. Over 101 of the maintainer's split logs (2026-12-05) shields
  absorbed 316M on players against 601M of healing that landed, so a page
  of healing alone leaves out a third of what kept the group up.
- The table ranks every player and companion that healed or shielded
  anyone, by healing done a second of the fight: their heals on other
  players and on themselves together, the figure Combat Metrics calls
  healing out and the maintainer chose for the fight pane's token (issue
  #275), over the fight time, pull to end. The share is of the players'
  healing done; the part that went to other players has a column of its
  own, since that is what tells a healer from a tank keeping themselves
  up. The role's icon stands before the name (gui.role_icons, #556), in a
  column of its own as on the fight pane. Overheal is a share of the row's
  heals, never an amount: nine tenths of all healing in a trial overflows,
  and the amounts would bury the rest.
- Shields are never added to the healing. A shield's absorb is credited to
  whoever cast the shield (healing_sources says how the log gives that),
  in a column of its own with the part absorbed for other players beside
  it: just under half of all absorbing is a player's own ward on
  themselves.
- A companion is a row of its own, as on the fight pane, with no share
  (the group's figure is the players'); under Settings' accrue to owner
  its heals are its owner's and it has no row here.
- What came from a unit with no row of the fight's (the unit the log
  leaves unnamed, a player whose build never reached the log, a shield no
  effect line named the caster of) is one line, Other sources, so the
  table's last line, the group's, is the headline's figures.
- Under the table, the healing and the shields by ability, one row per
  name as on Healing done (taken_render.merged_abilities says why), each
  with who cast it: the largest givers by name with their share of the
  row, the rest counted. A pet's abilities are marked.
- An ability with under one percent of its table's amount is not a row:
  those are named on one line under the table, each with its amount. A
  trial's fight has some forty healing abilities, half of them a damage
  dealer's own small heals (Lokkestiiz, veteran Sunspire, 2026-12-04: 37
  names, 14 of them under one percent and 5.5% of the healing together),
  and as rows they put the shields a screen further down. Fewer than
  FOLD_LEAST of them stay rows: a line for one or two saves nothing.
- A name opens that player's Healing done tab in the player window, on
  the fight the page was drawn for.

Names go through the Hide names mask (gui.name_mask).

## The player window: one window, a tab for each link

### src/gui/player_window.py

*[src/gui/player_window.py:1](../src/gui/player_window.py#L1)*

The player window (issue #196): one player's fight on nine tabs, in place
of the build, damage, damage taken and death recap windows.

Design: One window for a player. Each player link on the fight pane opens
this one window at the tab for that link: the name and the lone mastery's
'?' at Build, the dps figure at Damage done, a healer's 'heal ...' token at
Healing done (issue #242), the 'p:... cd:...' token at Pen and crit, the
shield at Damage taken, the skull and the Also died chip at Deaths. Four windows to place became one, and the build page, which no
window fitted (2,352 px at the median), became pages that mostly do.

```
    Build · Damage done · Credited DPS · Healing done · Pen and crit ·
    Resources · Damage taken · Healing received · Deaths
```

Each tab is a FightView drawing one part of the six pages (build_render,
damage_render, credit_render, healing_render, taken_render and death_render,
each with header=False where it has one), under
two header rows the window draws itself: the previous player button, the
player picker, the next player button and at the right end Boss targets only
(shown on Damage done) or Copy as picture (on Build); then the fight line and
Show in list. The order is the build window's
(#143: gear, then what the player did with it, damage and then healing,
the cap sections and Resources), then the damage taken side. Credited DPS
(issue #576) stands after Damage done, since it is that figure seen from the
other side: what a tank or healer did for the others' hits. No link of the
fight pane opens it. Its Alt letter is the S of DPS: the C is Copy as
picture's, and the letters before the S are other tabs'. The kinds of damage dealt moved from
the build page to Damage done, beside the damage they sort, and the death
recap's closing block of the whole fight's damage taken became a link to
the Damage taken tab, which has all of it (decision 4, reversing that part
of #95). The damage taken page is two tabs, its healing received line a link
to the second (decision 1).

The window keeps the fight it was opened for, as the four windows did
(#143): a pane link binds the pane's fight and the player and names the tab,
and the tabs, the picker and the links in the pages work on that pair,
never on the list. The fight changing in place (entry_updated) redraws the
page on screen, each other page when it is next shown, each keeping its
scroll; a burst of updates (mark_context and the mastery backfill send one
per earlier fight) draws once, on the event loop's next turn. A Settings
replay builds new entries: MainWindow puts the window on the replayed copy
of its fight, found by its key and checked by the player's handle, and
leaves it on the old one, saying so, when there is none.

Tabs that do not apply stay enabled and say so in a line (Qt moves off a
disabled current tab). The Alt letters are the tab labels' mnemonics and
never shortcuts too: a key bound twice in one window works every other
press (probed on PySide6 6.12.0). Ctrl+PgDn and Ctrl+PgUp change the tab
from anywhere in the window, Ctrl+Down and Ctrl+Up the player, keeping the
tab. Opening puts the focus in the page; an Alt letter or Ctrl+PgDn from the
header rows moves it into the new page, since Qt leaves it in the picker,
where PgDn changes the player. A link reached with Tab has Tab's focus
again when its tab is shown again, as it kept it between the four windows:
Qt drops it as the tab widget hides the page (FightView.give_link_back).
The window has no Close or default button, so Enter never closes it; Esc
and the title bar's x hide it.

Copy as picture (issue #553) copies the Build page as gui.page_picture draws
it. It has the place of Boss targets only, since the two are never up
together: in the row below, a long fight line would break in two for it; in
the tab bar's corner the tabs would get scroll arrows. The page does not move
as a tab brings it, because the row's height is made without it: in the style
Qt has on Windows 10 it wants 24 px where the picker has 22, and on macOS one
more than the picker. From the page it is about 28 presses of Tab away, most
of them the page's links, so it has an Alt letter.

It holds no reference to MainWindow: it asks for its fight to be shown in
the list by a signal, and its pages' links are its own tab switches, but
for a death's Positions and Events links and the This player's actions
button beside Show in list (issue #214), the ways out of it, which it hands
on by signals too, with its fight: the positions window and the Events tab
are the main window's. The button is on for a player row whose casts the
fight kept while the fight is in the list. It stores no lambda on a child.

### src/gui/window_place.py

*[src/gui/window_place.py:1](../src/gui/window_place.py#L1)*

Where the app's second windows come up: on a screen that is there.

Design: the fight replay and the player window are made once and hidden,
not deleted, when closed, and a place put back from the settings is used
again at each later show. Qt's restoreGeometry checks that place against
the screens only once, when the window is made, and Windows moves the
windows it shows off a monitor that goes away, but not a hidden one. So a
window closed on a second monitor, with the app left running while the
monitor went (unplugged, or a Remote Desktop session with fewer screens),
came up where that monitor had been: a click on Positions seemed to do
nothing. Seen on 2026-12-15 in v0.64.0: the fight replay was shown at x 3926
to 5752 with one screen, 1800 wide.

Each link therefore has the window checked just after it is shown (its
frame is known by then on Windows, and off every screen nothing is seen to
jump). A window that was hidden is left alone when at least half of it is
on the screens there are and enough of its title bar to take hold of is on
one; a window that was already up, only for the title bar, since the
reader may have parked it mostly off an edge, beside the fight list. Any
other goes to the middle of the main window's screen, made smaller when it
is larger than that screen. Half, for a hidden window, not a corner: a
screen that got smaller while it was hidden (2560 x 1440 to 1800 x 1130)
can leave 100 px of its title bar in a corner, which is as good as nothing
to a reader who clicked a link to see it. A minimised window is put back
up, since show(),
raise_() and activateWindow() all leave it minimised (measured on Windows
and X11).

### src/gui/page_picture.py

*[src/gui/page_picture.py:1](../src/gui/page_picture.py#L1)*

A player's Build page as one picture, and the button that copies it: Copy as
picture on the player window's Build tab (issue #553).

Design: A build was shared as a screenshot of the window, which has only
the part of the page on screen and does not say who it is, in which fight,
or which app it came from. The picture is drawn for sharing: the whole page
however far it is scrolled, under the two lines that name the player and
the fight, which the window has in its picker and its fight line
(build_render's header); the skills' names, which on screen only a hover
gives, and what the marks on a bar mean, which only the user guide tells
(render_build_html's picture=True); and at its foot a strip with the app's
icon, its name and its home page's address, which can be typed from a
picture.

It is a page laid out for itself, since the one on screen has the window's
width, scroll and text size. WIDTH is where the rows of the gear grid stand
on one line in Segoe UI. As wide as the window's page, 868 px, with MARGIN on
each side, a jewelry enchant such as 'Increase Physical Harm' took a second
line in 225 of 336 builds; at 940 none did on 2,699 pages. Of all the names
the app knows, three still do there: the poison 'Cloudy Gradual Ravage Health
Poison IX' and two mythics that are not in the game yet. At 940 the same 225
builds broke in Microsoft YaHei UI, Noto Sans, DejaVu Sans and Verdana, whose
letters are wider, so there the page is wider too (_width).

The letters are LETTER_PX high whatever the app's text size, so that a build
gives one picture. The text size is set aside while the page is written
(text_size.at_default), since the icons are sized from it and the page's
margins are not: no scaling of a finished page gives the same picture. The
letters are not hinted. Hinting rounds their places to whole pixels, which
shows at SCALE and moves lines when the screen's own scale is another: one
page was 1,476 px high at 100% and 1,478 at 150 and 200%.

The page is a plain QTextDocument whose parent is the window's own Build
page while it is laid out and painted. Qt asks a document's parent for the
document's pictures, so the icons and the pixelated names are the page's
own, and an address that is not the app's own gets the same blank
(FightView.loadResource). A hidden name's blocks are then as the window's
screen has them: one picture was a pixel taller at 125% than at 100%, and
with its name shown the same. A second FightView would draw the same, but it
is a whole widget for each press, and took 20 ms where this took 13.

It is painted on a picture with an alpha channel, which is dropped last.
Painted without one, Windows colours the edges of the letters for the
stripes of a flat screen, and that is what would be posted: 96,024 of
121,905 letter pixels of one picture were coloured, and none this way.
Copied with one, the picture stands three pixels to the right in every
program that reads the older bitmap format.

The clipboard can refuse. While another program has it open, Qt tries three
times within a third of a second, or once over remote desktop, and then
only writes a warning. So the button looks whether the clipboard's data is
the object it gave it (put_on_clipboard), and never says Copied otherwise.
It also tries again for COPY_FOR_MS: before its first try Qt has dropped
whatever the app copied last, so after one refusal the player would have
neither copy. With the clipboard held for half a second, one try copied
nothing 5 of 5 times, and these copied the picture 5 of 5. They are made
from a timer because waiting in place could wait for itself: a program that
is reading the app's last picture gets it from the app's event loop. During
Qt's own three tries the app does stand still.

What the app has put on the clipboard while a picture waited is what the
player copied last, and ends the trying. A refusal leaves the app nothing
there, so when it owns the clipboard at the next try, that has happened; a
text that was refused as well goes unnoticed. The signal that the clipboard
has changed does not tell it: the program that holds the clipboard may be
writing a copy made before the press, and the player would get Could not copy
for it. So a copy made in another program after that one let go is replaced
by the picture when it comes before the next try, at most a fifth of a second
later.

A press does nothing while the button says Copied and the clipboard still
holds that picture. A second copy only stands in its own way: a test
program that read every form of the first picture kept the clipboard for up
to 0.8 s, and a second press was refused meanwhile. Alt+C held down for a
second made nine pictures, and makes one.

## The fight's tabs: Fight, Deaths, Events, DPS graph, Healing and Instance

### src/gui/fight_tabs.py

*[src/gui/fight_tabs.py:1](../src/gui/fight_tabs.py#L1)*

The fight's tabs (issue #196): the main window's right column, under the
review banner, as tabs on the fight selected in the list, with the search
in the tab bar's corner.

Design: The fight tabs. The list's fight is shown on tabs: Fight, the buff
timeline strip and the fight pane as they were; Deaths, every death of the
fight on one page (fight_deaths_render); Events, the fight's notable
events as a table (events_tab, issue #214); the DPS graph (dps_graph);
Healing, the group's healing and damage shields by who gave them
(group_healing_render); and Instance, the instance the fight belongs to,
its block of the list (instance_render). Healing stands beside the graph,
the group's damage and the group's healing side by side, and Instance, the
one tab that is about more than the fight, stays last. The tabs show the
fight the list has selected, so this
level cannot go stale, where the player window keeps the fight it was
opened for. The tab chosen stays when the fight
changes, new live fights included, and is not kept from one run of the app
to the next. The Alt letters are the labels' mnemonics; Ctrl+PgDn and
Ctrl+PgUp change the tab from anywhere in the window, the list included.

The search sits in the tab bar's corner, so the Fight page keeps its
height: a row of its own cost the pane 30 px. It searches the page on
screen, and its count follows that page. The count is drawn inside the
field, at its right end, before the clear button: beside the field, as it
was, it clipped the tab labels at 190-200% text (probed with the window's
own text). The field takes the width the bar leaves, at most about forty
characters (260 px at 100% in Segoe UI). When the bar leaves less than the
widest count ('999+ matches') and about six characters, at a large text
size in a narrow column or in a wide font (in Segoe UI the six tabs'
labels need 500 px at 150% and 623 at 200% of the 705 a 1080 px window
gives the column, leaving 205 and 82 where the field needs 210 and 267;
at 100% they need 381 and the field stays), the corner holds a Find button
instead (issue #214; the maintainer's decision: "the search field shrinks to a
button at large text, so no page loses 48 px"). The button, or Ctrl+F, shows the
field on a row of its own above the tabs while the search is in use; Esc
on the empty field, or leaving it empty, hides the row and gives the
button back, with the focus after Esc. A search with text keeps its row,
and its count, until it is cleared. When the field took that row whenever
the corner was short, every page lost the row's height for as long as the
window was narrow. The field is placed again as the column's width, the
text size or the tabs change, so the bar is never narrower than its labels
and the button together, and none hides behind Qt's scroll arrows; a
search in use, or the field with the focus, goes on on its row as the
corner shrinks.

With no fight to show (the page before the first fight, a Settings
replay), the Fight tab is on screen and the bar and the field (or the
button) are hidden together: hiding the bar alone left the field a control 0 px tall that took
the focus, and Ctrl+PgDn still switched the pages (probed on PySide6
6.12.0). The window's Ctrl+F, Ctrl+PgDn and Ctrl+PgUp do nothing then, and
the hidden bar's Alt letters do not fire, until a fight brings back the tab
chosen.

### MainWindow._show_fight

*[src/gui/main_window.py:2187](../src/gui/main_window.py#L2187)*

The current fight on the fight's tabs (the list's
currentRowChanged passes the row, which a header row never is).
*search_from*, for the page redrawn in place, is where the reader
had the text cursor among the search's matches on the tab on screen
(_search_place): the search goes on from there (_apply_search).
*others* False leaves the other tabs' pages as they are, for a
change to the Fight page alone (Detail view).

The Fight page, the strip and the pane, is always drawn, as the
issue's design has it: one path for the pane, which the list's
selection, Hide names, the theme, the text size, Detail view and
the pen/crit settings all draw through, and a fight changes in place
only a few times (a late death, its banner, a mastery found later).
Then the tab on screen, if it is another, in place when it shows
this fight already (the Instance page: this fight's instance, the
search going on from its place; the Events page: its row selected
and its scroll kept, gui.events_tab); the other tabs are marked, and
drawn when they are next shown, the search going on where it was on
a page drawn while hidden (_on_fight_tab_changed, gui.fight_tabs,
issue #196).

### src/gui/summary_render.py

*[src/gui/summary_render.py:1](../src/gui/summary_render.py#L1)*

Design: The summary under a solo or duo fight (issue #453). With one or two
players the Fight page ends after a row or two and the rest of the pane was
empty, while the questions a small fight leaves are on other pages: what
killed me, or, when nothing did, what did my damage, what hit me and what
kept me up? So under the page's last line a fight with one or two players
answers them for one player:

- A player who died: what killed them and the last hits before it, the
  death recap cut short.
- Anyone else: three lists side by side over the whole fight, the damage
  done, the damage taken and the healing and shields done, the largest
  abilities of each.

Which fights. Any with one or two player rows, wherever it was: a list of
zones would need upkeep, and an overland boss leaves the same empty space
(the maintainer's decision, 2026-12-15). A companion is no player here, and
its own row has its damage. The summary goes with Detail view, so there is
no setting for it, and a page with three or more players is not touched.

Over 186 of the maintainer's split logs (2026-12-15), 2,814 solo and duo
fights in the Infinite Archive, solo arenas and solo dungeons, 465 of them
with a boss:

- 6% of the solo boss fights in the Archive had a death, 11% of the duo's,
  25% in solo arenas and 44% in solo dungeons, so the lists are the usual
  case and not the recap.
- The five largest abilities carried 75 to 79% of a player's damage done
  (55% in solo dungeons) and nearly all of their damage taken (88%), so a
  list is five lines at most and the rest one line with its share.
- Shields absorbed between a third and nine tenths as much as was healed,
  so they are in one list with the heals, each marked, and the heading
  keeps the two amounts apart, as the Healing tab does. A line's share is
  of both together: what this player did to keep anyone up.

The figures are the ones the full pages show, so the lists agree with
them: Damage done's total over all targets, Damage taken's by ability with
who used it, Healing done's, and the Healing tab's absorbed for the player.
Healing and shields are by who cast them. The entry keeps which shield
absorbed a hit by its caster and not by who was hit, so a 'received' list
would need the engine; for a solo player it is nearly the same list.

One player at a time (the maintainer's decision): a duo's lists under each
other fitted none of 101 fights at the window's default size. The names
are links above the summary. It starts on the one who died, when one did,
else on the logging player, and keeps the player chosen from fight to
fight until the group is another (picked_player).

The length. The summary is there to use empty space, not to make a page
scroll that did not. So it comes in several lengths, the fullest first
(summary_pages), and the pane shows the first that fits
(FightView.set_html_to_fit): five to three lines a list, then three to one
without who hit the player, and last the totals alone on one line; after a
death eight to two lines of the recap, with the lists under it when there
is room, and last its heading alone. The shortest is shown when none fits.

Over 267 solo and duo fights of four real logs, in the real window, no page
got a scroll bar from it at 100% text in windows of 1080x720 (the default),
1357x907, 900x720 and 1080x650, nor at 110% in the default one. At 125%
there 95 duo pages did, by 5 to 53 pixels: the two rows leave less than the
names and the totals need. At 150% 6 did, and 1 at 1357x907. They are kept
there: a summary that went away with a larger text would look like a fault
(the maintainer's decision, 2026-12-15).

With larger text a third of the pane's width left names one word a line, so
under SIDE_BY_SIDE_CHARS the lists are under each other.

The short recap. Its last lines alone were not enough: in one real death
seven of the last eight were heals, most of them of 200 health, and two
hits before them were cut. So heals in a row with no hit between them are
one line with their sum and the health after the last; a hit is always a
line of its own. The lines left out are counted, the heading links to the
whole recap, and the line under the table sums the whole window, never the
lines shown. The player's own casts are on the whole recap alone.

The page's links are of a kind of their own (SUMMARY_HREF) and in the link
colour: the rows above lead to some of the same pages, and the hover cue
underlines the first link of an address on the page
(FightView._show_hover_cue), which would have been the row's.

Copy fight does not include the summary: it fills a space on the screen,
and a pasted fight has the rows and the first death already.

### src/gui/fight_deaths_render.py

*[src/gui/fight_deaths_render.py:1](../src/gui/fight_deaths_render.py#L1)*

The fight's Deaths tab (issue #196): every death of a fight on one page,
where the fight pane has a chip on each player who died and a line on the
first death.

Design: The deaths of a fight, together. The page opens with a summary line
('12 deaths of 12 players · first at 1:03 · the pull ended 27s after it ·
12 dead at the end'), then one table of the deaths in time order: when, the
player's role as its icon (gui.role_icons, #556), the player, what killed
them with its icon, from whom, and how long they stayed dead. Under it: what
killed the group, each ability with its source and counted, a fall or lava
among them (#184), and the share the pull's bosses dealt; each player's time
dead in all, longest first, with its share of the fight; and last the
companions' deaths, as a count, since the log keeps no recap of them. Each
name links to that death on the player window's Deaths tab
(death_render.recap_href), with a hover that says when and to what. A player
the fight's table does not list (the pane's Also died) is listed like any
other, with no role. A player the log gives no name, 'anon' or with a letter
'anon-a' (anon_names), has its row's class beside it, and in the time dead
line its role too, as the opener's line has (fight_render): several anons
would read as one, and a letter alone does not say who of the group it is.

How long one death kept the player down is known in two cases, and given
only in those. A player's only death in the fight lasted their time dead
(pull_outcome.TimeDead), unless the fight carries on the last pull, when
that time can hold a span carried from the fight before. A player's last
death, when they were dead at the end, lasted to the fight's end; not for
one on that list by their own revive alone (the pull's out_at_end, issue
#223), who was up again before the end and is dead at it for the verdict
only.
The engine keeps time dead by player, not by death (no revive is kept), so
a player's other deaths show a dash, which a note under the table explains,
and their total is in the time dead line. Who was dead at the end is kept
only with a pull (a fight with a named boss the players damaged): the page
of a fight without one says nothing of the end.

Where everyone stood (issue #214). In a fight whose lines the app can read
again (death_render.positions_known: the engine gave it a locator, with
its session known) each row's time is a link to the positions window at
that death's moment, the player who died selected; its hover says
'Replay here', paused at 0:54. The link carries the moment, never the death's
number, which a death the game writes late shifts. It is in the link
colour, as a time gives no other sign of being a link. It takes no room of
its own: a column of its own, after Dead for, took the room the 22% shares
of Player and From are laid out in, so at 150% and 200% text the killer's
name broke, at 200% in a 1600x900 window a letter a line ('Lieutenant
Njordal' in 13 lines, the page 415 px high going to 703), and Killed by
broke too; the table's least width, which the first test measured, never
showed it, text being free to break anywhere. With the time as the link,
From, Killed by and the page's height are as they are without it, at 150%
and 200% in a 1366x768 window (test_positions_wiring_gui). A fight without
a locator draws the time as plain muted text.

Nothing here changes the entry: the engine's thread updates an entry in
place while a page is drawn, so its lists are read with sorted() and
copies, never sorted in place.

### src/gui/instance_render.py

*[src/gui/instance_render.py:1](../src/gui/instance_render.py#L1)*

The Instance tab (issue #196): the trial, arena or dungeon run the fight
on screen belongs to, on one page, where the fight list spreads it over a
header row, run rows and their hover, a result row and Copy session.

Design: The instance page. An instance is a block of the fight list
(fight_blocks.blocks: the fights fought one after another in one zone at
one difficulty and in one run of a trial, closed by a completed run, #129),
taken anew at each drawing. The page reads, from the top:

- **Heading**: the zone and difficulty, the time from the first fight's
  start to the last one's end, the fights, the group's size and the game
  version, the span and the size as the session recap writes them
  (session_recap.span and players), then Copy this instance, which copies
  the block as Copy session writes each instance (session_recap.recap_text,
  #171), in two links: for Discord and as plain text, the copy's two forms
  (session_recap). The live list's first instance can have begun before
  the logging session the app read at its start, since a start reads the
  log's latest session only (LogFileMonitor._load_latest_session), so
  that page says it is listed from its first fight and that any earlier
  fights are in the previous session's log: "any", since mostly there are
  none.
- **Result**: a completed veteran trial's or arena's result, as the result
  row writes it (trial_result), with the fight pane's Score banner links,
  which act on the fight with the result whichever fight is on screen;
  under it the split logs of the instance's sessions, as the result strip
  lists them (gui.fight_render.split_lines_html, #194). A dungeon or a
  failed run has no result, only a veteran run that succeeds writes
  END_TRIAL, and its strip holds the split logs alone.
- **Bosses**: a row for each boss's pulls in a row (pull_outcome.runs),
  one pull included: the pulls, the result, the kill's time and boss dps,
  and the deaths over all its pulls. The result is the run row's words
  after its count ("killed on pull 3, 41s between pulls"), or one pull's
  verdict ("kill", "wipe 62%"), then the best earlier kill with this
  roster from the fight history (fight_index.run_best_kill, #170), as the
  run row adds it. The kill's figures are the session recap's
  (session_recap.kill_figures): its time over the pull's fights, and the
  boss damage of each fight over their boss dps times (the group's dps,
  said so, for a boss the game does not flag), so the page and its copy
  agree. Under two or more pulls a line
  reads "Pulls: pull 1 (wipe 62%) · pull 2 (kill)", each pull a link to
  its last fight, whose verdict it names (the log can cut a pull in two).
  A boss pulled in other instances of the evening too has a line "In all:
  7 pulls in 7 instances, 2 kills, best of the others 9.3%" under its last
  run here, the row the list has under the boss's latest pull
  (evening_pulls), on the page of each instance it was pulled in.
  Each row holds a named anchor (run_anchor), numbered over every run of
  the block in order, where a click on the list's run row opens the page.
  It sits on the count of pulls, plain text: Qt hangs an empty named
  anchor on the first letter of the text after it, and when that text
  was a link, only that letter stayed marked as an anchor, all
  FightView's hover cue and Tab key then took for the link (probed on
  PySide6 6.12.0).
- **What ended the pulls**: the run row's hover widened to every pull of
  the instance, counted once for both (pull_outcome.what_ended): the
  first death of each pull, the killers and the share the bosses dealt,
  and the longest dead, a second or more (a solo player's fight ends as
  they die, which would read "0s"), the TOP of each and an ellipsis when
  there are more. A killer is named after the ability when it is not one
  of the instance's bosses.
- **Trash**, in the copy's words (session_recap.trash_text), and a solo
  dungeon's Misfortunes once: the run's, the same at every pull
  (misfortunes.py).
- **Players**: everyone of the instance but the companions, each once,
  told by handle across its fights; a player the log gives no name by
  their logging session and the letter kept for them (anon_names), which
  follow an anonymous member of the group through the instance, the
  change from "anon" to "anon-a" included, under the name their latest
  fight gave; and one with no letter (a stranger, or a fight listed before
  letters were kept) by unit id and class, as the run row's hover tells
  them apart: the class keeps apart two that took one unit id in two
  logging sessions of the instance. Not by role, which the engine guesses
  fight by fight (a
  healer can read as a damage dealer on trash): role and class are the
  ones most of their fights read, the latest winning a tie. Pulls
  counts the pulls they were in; deaths and time dead count every fight,
  trash too, as each death in a trial costs vitality, so a player's time
  dead can exceed the longest dead line's, which counts the pulls. A
  player's possible build issues go on a line under their row, each
  finding once (by its rule, set, skill and star) in its latest words,
  with the number of their fights it was found in: as a column beside the
  names they were squeezed to a word a line at 200% text, a 12-player
  trial's table 1,522 px tall, 688 with the line (measured; the line
  costs 30-85 px at 100%). What they did in a fight that hurt others
  (deluge) has a line of its own under that. A player who died with no row of their own
  (the pane's Also died) is listed with no role. Each name is a link to
  that player's window on Build, on the fight on screen when they have a
  row in it, else their last fight of the instance with one; a player who
  never had a row (their build never reached the log) opens on Deaths, at
  their last death, as the pane's Also died does. The hover names that
  fight ("@x in Nahviintaas, pull 13").

The tables keep their words whole up to 200% text (measured over real
splits): no heading breaks; the figures' columns are as narrow as their
words (FIT) and set apart from the column before (FIGURE), so the boss
and the result keep the width; and every column of the players' table is
as narrow as its words, an empty one taking the rest, so role and class
stay by the name.

Links carry the fight's place in the list the page was drawn from
(index_of), never a path or an entry, as the Recent activity page's do
(gui.activity_render): a link whose fight has left the list does nothing,
and the window says so. A fight index_of does not place gets no link.
Pull links take the link colour; the players' names keep the look of
plain text, as the fight pane's do. Every player's name goes through the
Hide names mask, in its text form in the hover texts.

Nothing here changes an entry: the engine's thread updates delivered
fights in place while a page is drawn (MainWindow._fight_changed), so
their lists are read and counted into new lists and dicts, sorted with
sorted(), never in place.

## The Events tab: a fight's notable events, in order

### src/fight_events.py

*[src/fight_events.py:1](../src/fight_events.py#L1)*

A fight's notable events, kept as the engine reads the log, for the Events
tab (issue #214): the bosses' casts and health, the big hits on the group,
the taunts, the resurrections and the fight's phases. The deaths are the
entry's own (death_recaps); event_rows turns both into the tab's rows.

Design: the notable events of a fight, recorded in the engine's pass
(issue #214). The study of #214 weighed three ways to give a view a fight's
moments: record them as the engine reads the log, read the fight again from
disk when the view opens, or record where the lines are and read them then.
The maintainer chose to record: a re-read depends on the log still being on disk
(splits are off by default, and an archived and deleted log has nothing to
read), while a recording lives with the fight. What is kept is what the
tab's five default categories need, and no more:

- Boss: each cast of a unit the game flags as a boss (casts.py's track rule
  is not needed: a boss's cast is one line), with its target and length,
  and the END_CAST that stopped one (INTERRUPTED, with who did it); each
  boss's health as it first reaches 75, 50 and 25% in a fight; the
  stretches of 5 seconds or more in which a boss lost no health; a boss's
  death.
- Big hits: a hit on a player of 30% of their maximum health or more, the
  part a damage shield absorbed counted in (the log writes the shield's
  line just before the hit, with the attacker and the same castTrackId;
  41% of such hits are hidden otherwise), and the overkill.
- Taunts: who taunted what, and with which skill.
- Resurrections (RESURRECT and SOUL_GEM_RESURRECTION_ACCEPTED, with who
  raised whom) and each player's return from the dead, which the fight's
  time dead (pull_outcome.TimeDead) knows to the line.
- Phases: the map changing, and the game ending combat and beginning it
  again in one fight (COMBAT_RESUME_MS). A trial's end is the entry's own
  (trial_result): END_TRIAL can come seconds after the fight's last line.

Names are resolved as each event is noted, since unit ids are handed out
again in a later zone. The recorder keeps the session's events in lists,
like casts.CastRecorder, until a fight's entry is built: then the events of
its window are packed into a FightEvents, one bytes object of fixed-size
records and a table of the strings and abilities they name, immutable as
an entry must be once it crosses to the GUI's thread. The study measured
tuples at 9 to 12 times the packed size. The events before the fight's
start are then forgotten, but not when the build is of a fight the game
cut in two: the resumed entry is packed again from the same start.

### src/event_rows.py

*[src/event_rows.py:1](../src/event_rows.py#L1)*

The Events tab's rows (issue #214): a fight's deaths, the bosses' casts and
health, the big hits on the group, the taunt swaps and the fight's phases,
one row per happening, in time order. Qt-free: the tab draws what this
gives (gui.events_tab).

Design: the Events tab's rows. The rules are the #214 study's, written as
code and measured on six fights (build/surveys/timeline-214-2026-11-11,
design/lists): 5.5 to 16.3 rows a minute by default, never more than 9 in
any ten seconds, so a fight reads as a story rather than a log.

- Deaths are the entry's own recaps (death_recaps), with the death the log
  wrote no line for said so. Deaths to one ability within DEATH_CHAIN_MS
  are one row ("Died x3"). Each return from the dead is a "Back" row with
  how long the player was down and who raised them: a resurrection line
  for the player at most RAISED_BEFORE_MS before the return, else "no line
  says how" (a release and run back writes none). A player dead since an
  earlier pull has no death in this fight: their return says "dead since
  before the pull".
- A boss's casts of one ability, each within BURST_MS of the last, are one
  row ("Hemorrhage x12"), with whom they were aimed at and whether one was
  stopped: by a player ("interrupted by"), or by the boss's own script.
  Rows are keyed by names, not unit ids: a boss the game adds again as a
  new unit is the same boss to a reader.
- A boss's health marks (75, 50 and 25%), the stretches of UNTOUCHED_MS or
  more in which it lost no health, and its death.
- Big hits: BIG_HIT_SHARE of the player's maximum health or more, the part
  a damage shield absorbed and the overkill counted in. One source's hits
  with one ability, each within HIT_CHAIN_MS of the last and all within
  HIT_SPAN_MS, are one row. A lone hit on a player who died to it within
  KILLING_HIT_MS is left to the death's row.
- Taunt swaps: the first taunt on a boss, and a taunt by another player
  than the last one to taunt it. A player taunting again is no row.
- Phases: the map changing, the game ending combat and beginning it again
  in one fight, and a trial's end, at the fight's end.

### src/gui/events_tab.py

*[src/gui/events_tab.py:1](../src/gui/events_tab.py#L1)*

The Events tab (issue #214): the fight selected in the list told as a
table of its notable events, one row per happening in time order (the rows
are event_rows'), with a line that sums it up, the categories to show and
the search of the fight's tabs filtering the rows. The main window's fifth
fight tab, after Deaths.

Design: the Events tab. A table, not a page of rich text like Deaths: a
QTableView over a model reads to a screen reader as rows and cells, the
arrow keys go from row to row, and Enter or a double-click on a death's row
opens that death's recap in the player window (recap_requested, the
(unit id, number) the Deaths tab's names carry). A row of several deaths
(Died x3) opens nothing: it names no one death.

What is shown. The five categories the study chose are on at first
(event_rows.DEFAULT_CATEGORIES: deaths, the bosses, the big hits, the
taunt swaps, the phases), and More holds the three that are off
(event_rows.MORE: a boss's casts at the player holding its taunt, its
auto-attacks, the hits of 30 to 49% of a player's health), which on a
145-second Kyne's Aegis boss fight add 51 rows to its 78. Show picks the
whole fight or its last 60 seconds, where a wipe's story ends. The
choices carry from one fight to the next, as the DPS graph's do, and not
from one run of the app to the next.

The search. The tab bar's search filters the rows to those whose cells
hold its text, case-insensitive, over what the cells show (a hidden name
is its blocks, so a hidden player is not found by name); the field counts
the rows, and Enter goes to the next of them. A table has no text cursor
to move to a match, and a row that matches is shown whole. A search typed
selects its first row, as the text pages put the cursor on the first
match; cleared, the row selected stays and comes into view among the
others.

Around a moment. Show's ± choices keep the rows within 10 or 30 seconds
of a moment: the row selected when the choice is made, named in the count
beside it. The moment stays as the reader picks other rows, so the window
does not slide under them, and from ±10 s to ±30 s; it belongs to its
fight, and another fight goes back to the whole. It is how the other views
open the tab (show_around): a double-click on the DPS graph, the buff
strip's pop-up and a death's Events link in the player window each send
their moment, where the study had a double-click on the strip too: a click
there already opens the pop-up, so the pop-up carries the link. The other
way, Ctrl+G or the link that ends the line under the table marks the row's
moment on the DPS graph (graph_requested), with what happened and no name,
so the mark needs no mask.

Keeping the reader's place. A new fight selects its first death, the
moment a wipe turns on, else its first row. The same fight drawn again (it
changed: a death logged after combat ended, the fight the game had cut in
two going on, Hide names, the text size, the theme) is drawn in place: the
row selected is found again by what it says, its time, what and ability,
not by its place, since rows can come before it, and the scroll is kept.
A category or Show changed keeps the row selected while it is shown, else
takes the first row from its time on.

Hide names. Cells are plain text, so a hidden name is '@' and a block per
character, as in hover text and the DPS graph's legend
(NameMask.text_in): in Who, which can name two players or say '3
players', and in Detail, which names who raised, interrupted or was aimed
at. A screen reader hears 'hidden name' (Qt.AccessibleTextRole), as in the
positions window's table.

Sizes. The rows are as tall as a line of text or an ability icon at the
text size in force (death_render.ICON_PX scaled): a QTableView keeps its
30 px rows at any text size (the positions window measured it). The
filter bar wraps its controls onto more lines as the column narrows (a
flow layout), so at 200% text the tab never sets the column's least width:
its controls take 1,185 px on one line at 200% in Segoe UI (666 at 100%),
where a 1080 px window gives the tabs 705. The Time and What columns are
as wide as the fight's widest cell, Ability and Who too up to a share of
the table, and Detail takes the rest: at 200% text in that column, Detail
had a quarter of the table while Ability and Who took their whole cells. A
cut cell is whole in its hover, and the row selected is whole on the line
under the table, as the study's design has it.

Design: one player's actions on the Events tab (issue #214). Who, first on
the bar, picks Everyone (the rows above) or one of the fight's player
rows (action_rows.players: tanks, healers, then damage dealers, each in
the table's order; companions' casts are not kept), and the table lists
that player's casts with the events that touched them (action_rows has
the rules). It lives here rather than on an eighth tab of the player
window, the maintainer's choice: that window has no search and would need
more than its width at 200% text. The table takes the mode's columns
(ACTION_COLUMNS: Time, Bar, LA, Action, Target, Length, Gap, Detail) and
is named Player actions for a screen reader; a column no row of the
player's fills is hidden (HIDEABLE), judged on all their rows rather than
the ones the filters leave, so columns do not come and go as boxes are
ticked.

The controls keep their meaning for one player. The casts are always
shown; Deaths, Boss, Big hits and Taunt swaps show or hide the player's
events of that kind; Phases is greyed out, its rows (the map, combat begun
again, the trial's end) being context rows (action_rows._context_rows),
which More's Context switch shows with the bosses' health and deaths. More's three kinds are everyone's and greyed
out for one player, and the player's switches (ACTION_SWITCHES: light
attacks as rows, swaps as rows, context) are greyed out for everyone; the
count on More is of the items on that apply. Context rows are italic in
the palette's placeholder colour, the fight around the player rather than
the player's own. Show, the search, the line under the table, Ctrl+G and
Enter on a death's row work on the player's rows as on everyone's. The
marks are words to a screen reader and on the line under the table ('after
a weapon swap', 'after a light attack'), whose two seconds are labelled
('lasted 1.6 s', '1.1 s after the skill before'), as they would read
alike there.

Who changed keeps the reader's moment: the other mode's rows from the
selected row's time on. The player picked carries to the next fight as
the DPS graph's legend ticks do, by legend_key (the handle, an anonymous
group member's session and letter, or another anonymous player's zone and
unit id): a fight without them shows everyone,
and the next fight with them picks them again. A jump from another view
keeps the mode, but a death's Events link for another player than the one
picked goes back to everyone, whose rows hold that death. The player
window's This player's actions button selects its fight in the list and
opens the tab on the player (show_player), at their first death, else
their first row.

## The Events tab: one player's actions

### src/fight_casts.py

*[src/fight_casts.py:1](../src/fight_casts.py#L1)*

Every group player's casts in a fight, packed for the fight's entry, for the
Events tab's actions (issue #214, action_rows): when each cast began, the
ability, the unit it was aimed at and how long it lasted.

Design: one player's casts on the fight entry (issue #214). The casts are
casts.CastRecorder's, the ones the Build tab counts: one per castTrackId,
a synergy taken again counted, a proc left out unless it is of a skill on
the player's bars (#226), taken by the same call (cast_records) the
counts are, for each player row of the fight, so a player's casts here are
their row's casts['total'] (the replay below checks it). Companions' casts
are left out. Each cast keeps:

- its time, from the fight's start (the casts begun before the pull are
  not the fight's, as in the counts);
- its ability id; the names and icons are a table of the fight's abilities;
- the unit it was aimed at, named as the cast is noted, as fight_events
  names its units (an id is handed out again in a later zone): the target
  unit of the BEGIN_CAST line, unless the line names none ('0') or the
  caster ('*', or the caster's own unit or record);
- its length: the time from its BEGIN_CAST to its END_CAST, when the log
  wrote one, never the BEGIN_CAST's own duration field; and whether that
  END_CAST says INTERRUPTED. A cancelled cast's END_CAST (PLAYER_CANCELLED)
  never reaches the engine, as the parser rejects it, so that cast has no
  length.

The form: a fight's casts are packed when its entry is built, like the
events (fight_events), into one bytes object of fixed-size records for
each player, a table of the targets they name and a table of the
abilities, immutable as an entry must be once it crosses to the GUI's
thread. A record is 17 bytes (time, ability id, target, length, flags).
Kept apart from the events rather than in them: an event's record is 38
bytes, and a cast needs none of its strings but the target. The casts
live as the events do: built with the entry, gone from the recorder at the
fight's start but when the build is the one the group fighting on asks
for (again), and taken by that rebuild (waiting_hits.FOUGHT_ON_SLOTS)
with the deaths and the events, an END_CAST read after END_COMBAT then
giving the cast its length.

### src/action_rows.py

*[src/action_rows.py:1](../src/action_rows.py#L1)*

One player's actions on the Events tab (issue #214): their casts in the
order begun, with the events that touched them between, when the tab's Who
picks a player. Qt-free: the tab draws what this gives (gui.events_tab).

Design: one player's actions, the Events tab's second mode (issue #214).
The study's design (build/surveys/timeline-214-2026-11-11, design/lists,
section 2.2) as the maintainer trimmed it: no judgement marks (no idle
share, no amber gaps, no 'weave' or 'miss'), a gap a plain number, and the
rows below.

- A cast is a row: when it began, its bar slot, the ability, the unit it
  was aimed at, its length and the gap since the skill before. The casts
  are the fight entry's (fight_casts), the Build tab's own count of them.
- Bar: F1 to F5 and FU on the front bar, B1 to B5 and BU on the back, W
  on a werewolf bar the engine rebuilt, for the slot whose skill the cast
  is (casts.slot_holds, as the Build tab puts a count under a slot): a
  skill slotted on both bars reads 'F3/B3', since the log does not say
  which bar was up. Blank for a cast no slot holds.
- A light attack begun LA_FOLD_MS or less before a skill is that skill's
  mark in the LA column rather than a row of its own, and a weapon swap is
  a mark (SWAP_MARK) on the Bar of the next cast begun within
  SWAP_FOLD_MS. A light attack no skill follows so soon, or a swap no cast
  follows, stays a row. The tab's More holds both as rows instead.
- Length: from the cast's BEGIN_CAST to its END_CAST, shown only when the
  log wrote one and it is INSTANT_MS or longer. Over the Kyne's Aegis split
  of 2026-10-11, 15,026 of the 17,641 END_CASTs came in the cast's own
  millisecond and 234 one millisecond later (Swap Weapons, light attacks,
  Bash: casts whose BEGIN_CAST gives no duration), all instants; a
  channelled heavy attack, Claw Fury or Insatiable Hunger lasts 0.5 to 4.5
  s. The BEGIN_CAST's own duration field is never read: it is what the
  cast would take, not what it took.
- Gap: the seconds since the skill before began, for a skill (a cast that
  is none of casts.EXTRA_KINDS: no light or heavy attack, swap, potion
  and the like). A plain number.
- Between the casts, the events that touched the player, from the fight's
  events (fight_events) by their rules (event_rows): their deaths and
  returns; the hits they took of 30% of their maximum health or more,
  chained as the tab's Big hits are, the killing hit left to the death's
  row; the bosses' casts aimed at them, a burst of one ability one row;
  the taunt swaps they were in. Then context rows, drawn muted: the
  bosses' health marks, their stretches with no health lost, a boss's
  death, and the rows the tab's Phases box shows for everyone (the map
  changing, the game ending combat and beginning it again, the trial's
  end), whose box is greyed out for one player.
- No cast for N s: for the player who writes the log alone (the row the
  game flags isLocalPlayer), a stretch of IDLE_MS or more with no cast of
  theirs going on, from the end of a cast (its END_CAST, else its start)
  to the next one's start, the fight's start and end included, less the
  time they were dead (a death to their return, or to the end). The
  client writes every cast of its own player, so a gap there is the
  player's; another player's casts reach the log only while that player
  is near enough to the logging one, so a gap in theirs can be the log's,
  and none is drawn. The row names what the log can say of the stretch:
  big hits the player blocked (a block writes no cast), a boss that lost
  no health then, the map changing, the game ending combat and beginning
  it again; else nothing more.

## The buff timeline

### EffectTracker.record

*[src/effect_rules.py:1456](../src/effect_rules.py#L1456)*

An EFFECT_CHANGED line. *target_kind* is what the engine knows
the target to be: 'self', 'group', 'pet', 'boss', 'enemy' or None.

*source_id* is the caster ("" when unknown). Each caster's copy of
the effect is a span of its own, kept on the span so a row of the
uptime strip can say who applied it (issue #19). Copies from two
casters overlap, and every measurement takes their union. Which
line opens, refreshes or ends a copy is copy_change's (issue #336).
A rule on a buff's shared id follows its sources' FADED lines too,
whether or not it names them, but for the FADED of a cast before the
present one: *cast_id* is the line's castTrackId (SharedEnds, issue
#359).

A ``dots`` rule's copies keep simpler rules (each wearer's Touch of
Z'en is their own debuff): any GAINED or UPDATED of the caster's
opens or refreshes theirs, and only their FADED ends it. While one
is held, every effect a caster has on a hostile is followed too
(_record_effect).

### src/effect_summary.py

*[src/effect_summary.py:1](../src/effect_summary.py#L1)*

Who applied an effect and who had it, over a whole fight (issue #19).

A row of the uptime strip is a list of intervals, each naming its caster
('source') and receiver ('target'), from the effect tracker. Hovering the
strip shows the intervals at one instant; summarise() adds them up over
the fight for the pop-up a click on the row opens.

Every figure is a union of intervals as a share of the fight, the rule the
row's own uptime uses (timeline_strip.uptime_pct), so the receivers' lines
and the casters' lines each union back to the headline:

- a caster's *uptime* is the time any of their intervals was up, and their
  *sole* time the part of it no other caster's interval covered; two
  supports keeping Major Courage up between them show the overlap in the
  gap between the two;
- a receiver's *uptime* is the time the effect was on that unit;
- *spans* counts intervals, not casts: the tracker merges a recast that
  follows a fade within moments into the span before it (effect_rules._bars).

A boss row's figures are shares of the time the group was hitting a boss,
not of the fight (issue #422, effect_rules), and so are those of its
pop-up: summarise() and matrix() take that time as *window*. The spans are
counted over the fight still, and a caster or a receiver who had the effect
in none of the window is listed at 0%, so nobody who cast it goes missing.

An interval without a caster (an old saved fight, or a proc the log writes
without a unit) is counted under UNKNOWN_SOURCE rather than dropped.

### paint_sparse_span

*[src/gui/timeline_strip.py:366](../src/gui/timeline_strip.py#L366)*

Paint one span of a group buff that reached only one or two receivers,
and not the whole group (issues #45, #499): the effect's colour at SPARSE_BASE_ALPHA over the row's
full height, under a cross-hatch of the full colour, so the span is
unbroken along the time axis and textured across it.

Up to 0.13.1 such a span was a dotted line down the row's middle, and a
row of dots is exactly what a solid bar looks like when the effect
comes and goes every few seconds: at a glance, up the whole time on
one person read as up half the time on everyone, and the two call for
different fixes (whom the buff reaches against how long it lasts). A
fill with no gaps keeps up reading as up; the hatch says not the whole
group. The lines are drawn here rather than with one of Qt's pattern
brushes so that their spacing suits a ten-pixel row (a step no larger
than the row's height puts a line through every column) and so that
they fall on a grid anchored at the track's left edge, the same
wherever a span starts. The caller paints the union of the row's
intervals, one call per merged span, so overlapping receivers do not
double the translucent base and abutting spans show no seam.

## Split log retention: zipping old splits and moving older ones to the Recycle Bin

### src/split_retention.py

*[src/split_retention.py:1](../src/split_retention.py#L1)*

Split log retention: zip split logs older than N weeks (issue #86) and
move those older than M weeks to the Recycle Bin (issue #87).

Which files. Only the splitter's own names are touched:
``YYMMDDHHMMSS-<Zone-Name>[-vet][-N].log`` and the same with ``.zip``
added. The split folder defaults to the log's folder, which also holds
Encounter.log and the archiver's ``Encounter-*.zip``, and Chris's split
folder holds ``*-report.txt`` files another tool writes; none of those
match. ``-temp.log`` (a split still waiting for its zone) never matches,
subfolders are never entered, and symbolic links are skipped. That makes a
``keep`` folder inside the split folder a place where nothing is ever
zipped; the job creates it so it is there to use.

How old. A split's age runs from the later of the session stamp in its name
and its modification time. On the 899 splits in Chris's folder
(2026-10-27), 433 had a modification time more than two days off their
stamp, because the splitter wrote some sessions out again long after they
were played (issue #85). The later of the two never makes a file look older
than it is, and a session that stays open for days, with an old stamp and a
file still growing, stays young.

The latest session. The split of the live log's newest session (its last
BEGIN_LOG) is never touched: it may be the file the splitter has open, and
it is the one session the app replays at every start, so deleting its
split would only have it written out again. The newest session in the
folder is spared too: it is almost always the same one, and Settings can
find it without reading the log, so its preview counts what a run does.

Deleting (issue #87) moves files to the Recycle Bin (recycle_bin), never
deletes outright; a file the bin cannot take is left and reported. M must
be more than N while zipping is on, so a split is zipped before it can be
deleted; settings_from_config holds to that even for a hand-edited config.
A run deletes first and zips what is left, since zipping a file about to
be deleted is wasted work. Settings asks before saving a change that
deletes: turning it on, lowering M, or pointing it at another folder; the
daily run deletes only within what was confirmed and asks nothing.

Zipped splits are still splits. ``<stem>.log.zip`` holds one member,
``<stem>.log``, so the original name stays visible and a ``*.zip`` pattern
cannot mix it up with the archives. The splitter's checks for "this session
already has a split" (LogSplitter._scan_existing_splits and
LogFileMonitor._session_split_exists) accept the zipped form, indexed by
the member's size; without that, zipping the newest split of someone who
had not played for N weeks would have it written out again at the next
start, and zipped again under a ``-1`` name.

Writing safely, as the log archiver does: the zip is written to
``.partial``, read back in full (CRC and size), given its final name, and
only then is the log removed, so an interrupted run leaves the log or a
verified zip, never neither. A ``.partial`` left by an interrupted run is
removed at the start of the next. The zip and its member keep the log's
modification time. A zip of the same name that already exists is either
the same log (the log is then removed as a copy) or a different one (the
log is left and reported).

What it saves. Deflate at level 6 brings a split to about 6% of its size
(a 95 MB Hel Ra split to 6.0 MB in 1.0 s, a 573 MB Dreadsail split to
34.8 MB in 5.7 s, both read back in under 2 s). On a folder Windows
already compresses (Chris's: 105 GB stored in 32 GB) the saving is
smaller: about 26 GB there rather than 92.

When. At startup and once a day while the app is open, on a thread of its
own (RetentionRunner), one file at a time with a check for cancel between
chunks: the first run over a large folder takes minutes, and the engine
thread that polls the live log must not wait for it.

### src/recycle_bin.py

*[src/recycle_bin.py:1](../src/recycle_bin.py#L1)*

Moving a file to the Recycle Bin (the trash on Linux and macOS), never
deleting it outright (issue #87).

Why not send2trash on Windows. Both its Windows backends ask the shell to
delete with "allow undo" and "no confirmation". When the Recycle Bin cannot
take a file (a network or removable drive, the bin turned off for the
drive, a file larger than the bin's limit), Windows then deletes it
outright without a word; its pywin32 backend's progress sink returns
E_FAIL in that case, but its own comment says the delete goes ahead. So on
Windows this module:

1. Checks the bin can take the file: a fixed local drive, no
   NoRecycleFiles policy, the drive's bin not set to delete at once
   (NukeOnDelete), and the file no larger than the drive's bin limit
   (MaxCapacity in MB, under HKCU\...\Explorer\BitBucket\Volume\{guid};
   a RecycleBinSize policy, a percentage of the drive, wins; a drive with
   neither gets Windows' default of 5%). A file that fails the check is
   left where it is and reported.
2. Asks the shell (SHFileOperationW) with FOF_WANTNUKEWARNING as well, so
   should the check ever be wrong, Windows asks before deleting outright
   rather than doing it.

Elsewhere send2trash moves the file to the freedesktop trash (Linux) or the
Finder's (macOS); both fail rather than delete outright when there is no
trash for the file.

### src/log_open.py

*[src/log_open.py:1](../src/log_open.py#L1)*

Opening a log for review: a plain log, a split the retention job zipped
(``<stem>.log.zip``, issue #86) or an archive the log archiver wrote
(``Encounter-*.zip``).

A zip is read as a stream through its member, never extracted to disk or
read whole into memory: an archive can hold a log of more than a gigabyte.
The size reported for progress is the member's own, since the zip's is
about a sixteenth of it. A zip is recognised by its content, not its name.

A zip that cannot be read says so with one error, DamagedZip (issue #578).
The list of its files is at its end. Damaged there, it made zipfile raise one
of three errors: BadZipFile, NotImplementedError (a zip version there is none
of) or UnicodeDecodeError (a file's name). Over 100,000 small zips damaged at
random, read on Python 3.14, gave no fourth. The first two are no ValueError,
so they passed the window's box "Could not read ...", and opening the log did
nothing. Cut short, by a download or a copy that stopped, a zip has no list,
and zipfile does not know it as a zip. It was then read as a plain log, and
the box said that no fight was found and that lines of the log could not be
read. Python 3.14, which the released app runs on, says "no zip" of more of
them than 3.13 does: of one whose list starts with other bytes, too.

## Split files for an instance: from a fight to its session's split

### src/session_splits.py

*[src/session_splits.py:1](../src/session_splits.py#L1)*

The split files behind an instance (issue #194): for each logging session
a block of the fight list holds (fight_blocks), the files in the split
folder that hold it, for the Instance tab's links and the result strip's,
so a run can be handed to a log tool without a search through a folder of
hundreds of splits. No Qt.

By the session's stamp. The engine keeps on each fight the stamp its
session's split is named by (FightHistoryEntry.session_stamp): the
session's BEGIN_LOG time to the second, ``YYMMDDHHMMSS`` in local time,
from the one function the splitter names its files with
(split_retention.session_stamp). It is set as the fight is built, before
the fight is sent, and carried onto a fight the game cut in two with its
other slots. So a fight finds its file by name. A guess from the fights'
own clock times could pick a neighbouring session, since a session starts
before its first fight and can run on into the next instance. The zone in
the file's name is never compared: a file can hold fights in several
zones and is named for one, the zone with the most of its combat
(esolog_tail.LogSplitter; up to 0.55.0 its first fight's), and of 633
fights replayed from 34 of Chris's splits (2026-11-09), 39 were in another zone than their file's name, all
in two files (Lucent Citadel fights in a ``…-Maw-of-Lorkhaj-vet`` split,
The Cauldron in a ``…-Volenfell-vet`` one).

Which of a session's files. The splitter writes a file for each instance of
a session (since 0.87.0; LogSplitter has the rule), all of them under the
session's stamp, so the stamp alone would offer a dungeon's fights the
trial's log. A fight's own file is the one that begins last before it
and goes on to it (splits_holding). The first ZONE_CHANGED line in a file
has the time its part of the session begins at (part_start), in the
milliseconds the fight's BEGIN_COMBAT line is timed in (fight_locator); it
is the second line of all 445 whole splits, so no fight comes before a
file's start and is in it. The time of the last line says whether the file
goes on to the fight (part_end). So a fight whose file was deleted, moved or
kept its temporary name has none, and is not offered the instance before
it. All this holds beside a file an older version wrote of the whole
session, or of all of it up to the update: such a file begins with the
session, so it holds what no later part does. A file is read as far as its
first zone, past the definitions a later part opens with (384 KB of them by
the end of the longest session measured), and its last 64 KB. The one thing
not known is where a zipped part ends, which only unzipping all of it would
tell: with a part deleted and the one before it zipped, that one is still
offered.

Per stamp, in order. A block can span several sessions (a new BEGIN_LOG
mid-run: a relog, a crash, the log turned off and on; by issue #196's
survey 36 of the 366 blocks in that folder span 2 to 5 splits), and one
session can hold several blocks (two dungeons in one sitting). So
splits_for takes the stamps of a block's fights, one per fight, and gives
one SessionSplits per stamp, in the order the fights first carry it, and
splits_holding does the same with the fights' times, one for each part.

Several files for one part of a session. There is one now: the ``-N``
files are copies the splitter wrote before 0.19.0 (issue #85), and since
then a file gets a suffix only when the file of its name begins with
other lines (a second session in the same second, or the same trial come
back to after another instance). In that
folder 10 sessions still have more than one file, 32 files of which 30
are suffixed, once the byte-identical copies went to the Recycle Bin, and
each of the 22 smaller ones is a byte prefix of its session's largest: a
copy cut short when an earlier run stopped mid-session. In 2 of the 10
the largest is a ``-N`` file, so the plain name would offer a cut copy.
The files therefore come largest first, a zipped split (issue #86) by the
size of the log inside it; at equal sizes the plain log before a zip, the
split folder before its keep folder, and the plain name before ``-1``
before ``-2``. SessionSplits.best is the first, and the rest stay listed.
The fight history's backfill reads such a session the same way round,
its longest log last (fight_index).

Where. The split folder's own files (split_retention.scan_splits: the
splitter's names only, plain or zipped, never ``-temp.log``) and those of
its keep folder, where split retention never zips or deletes, so a split
moved there to keep it is still found. No other subfolder is entered.

Missing or not known. A stamp no file carries is missing: splitting was
off for that session or wrote to another folder, or the file was moved,
deleted, or sent to the Recycle Bin by split retention. A fight with no
stamp ('') is from a session whose BEGIN_LOG the engine never saw (the app
attached to a session that began beyond its 2 GB lookback, or a reviewed
log opens mid-session): it is not known, and nothing is looked for.

The clock. The stamp is local wall-clock time, by this machine's time zone
with that zone's rules for the instant, so daylight saving shifts
nothing: in Chris's folder each of the 408 splits holds one session, its
BEGIN_LOG the first line, and the stamp worked out from that line is the
file's own in all 408, 250 at UTC+10 and 158 at UTC+11. A split written
under another time zone (the machine's was changed, or the folder came
from another machine) carries a name this machine would not give the same
BEGIN_LOG, so its session shows as missing. The hour repeated as daylight
saving ends gives two instants one stamp, so two sessions begun an hour
apart in it would each be offered both files; no session in that folder
began before 7 a.m. A session that runs past midnight keeps the day it
began; none in that folder did (the latest ended at 23:46).

### split_lines_html

*[src/gui/fight_render.py:250](../src/gui/fight_render.py#L250)*

Design: the split logs beside a run (issue #194). The result strip
of the fight that completed a run, and the Instance tab under its
result, list the split logs that hold the run's logging sessions
(session_splits), so a run can be handed to a log tool: a line each
from *files*, a list of (label, path or None, note). A file shows with
two links, open folder, which opens its folder with the file selected,
and copy path, which puts its full path on the clipboard; they carry its
place in *files*, never the path (#191), and the window keeps the list
it drew the page with. A note says why there is no file: split logs
off (the default), the session's file missing, the session not known.
Under Hide names (*hide_paths*) a file shows by its name alone, since
its folder names the Windows user; the copy is still the full path, as
it goes to a file dialog, not a post. A review lists the reviewed file
instead. The lines name whole logging sessions, the safe unit to join
logs by (#195).

## The GUI and the engine thread

### src/gui/engine_worker.py

*[src/gui/engine_worker.py:1](../src/gui/engine_worker.py#L1)*

Engine worker: runs the analysis engine on a QThread and bridges
AnalyzerListener callbacks to Qt signals (queued to the UI thread).

Engine modules never import Qt; this adapter is the only crossing point.

Design: the worker is a Python-created QObject, so it is freed on the UI
thread and never by Python's garbage collector, which frees whatever is
garbage on whichever thread happens to be allocating. As the worker's thread
finishes, QThread.finished calls leave_thread on that thread (a direct
connection): the timers stop and the worker moves itself to the UI thread,
since only the thread an object lives in may move it. The window then
deletes it there (MainWindow._discard_worker). The listener holds the worker
weakly, so a worker nobody holds is freed at once.

Until issue #18 the window tried to pull the worker over from the UI thread
after the thread had ended. Qt refuses that ("Cannot move to target thread",
printed at every close), so the deletion went to a thread that would never
run it. The listener also held the worker in a reference cycle, so only the
garbage collector could free it. In the test suite, where every GUI test
leaves windows and workers behind, a collection was seen running on an
engine thread; one that found GUI objects there would free them off the UI
thread, which is how Settings crashed in 0.6.x.

What a slot raises. An exception that leaves a slot goes to crash.log and
nowhere else (esolog_gui._enable_crash_log), and what the slot had still to do
is not done. Up to 0.84.1 one in start(), or in the look for a log that was
away, left the timers off: the window said "Starting…" and "No log file" for
good, and no fight was listed (issue #488). So the three slots that begin the
reading tell the window (_failed), and an archive that raises is a failed
archive like any other (LogArchiver.failed). What was seen to get there is a
setting of the wrong kind in a config.json edited by hand (a word for the
archive's size, a list for the rules; scripts/fault_table.py), never yet a
fault that passes by itself. Since issue #491 app_config leaves such a value
out as it reads the file, so nothing is known to get there any more.

### MainWindow._on_monitoring_restarting

*[src/gui/main_window.py:1766](../src/gui/main_window.py#L1766)*

The engine has begun the restart Settings asked for. Everything
it sent before this belonged to the analyzer being replaced, so the
history is cleared now rather than when Save was pressed: a replay
still running at that moment went on filling a list cleared too
early, and its fights showed above the new analyzer's.

The replay comes back to the fight the reader was on (issue #196):
the clear used to leave a reader of an older fight with nothing
selected, under a page whose links all returned early for want of a
current fight. The new analyzer builds new entries, so the fight is
known again by its key (fight_blocks.fight_key), kept here, and the
pane says the session is being replayed in place of the stale page.
Following the live log is held off until monitoring_started, which
the engine sends after the replayed fights: the fight with that key
is selected as it arrives, unless the reader has picked one (the
emptied list picks none itself when it takes the focus,
FightList.focusInEvent, and End goes to the newest so far,
FightList.moveCursor), and no other fight is. Without the hold,
_show_fight would start following once the fight came back as the
newest so far, and every later fight of the replay would be
selected in turn. A restart that finds no log waits for it
(waiting_for_log), and the hold lasts until the monitoring_started
sent once the log appears and is read; the first fight read from it
puts the replay's line back in place of the waiting page. At
monitoring_started (_end_replay) the fight on screen stays, the one
that came back or the reader's pick; with none the newest is
selected, the list having followed the live log or the fight not
having come back. The replay reads only the log's latest logging
session (LogFileMonitor._load_latest_session), so a fight of an
earlier session the app tailed is gone, as is every fight when the
log is another or was replaced since. Following is then
_show_fight's rule again for the fight selected: the newest
follows, an older fight does not.

A review keeps its list and its selection, and the hold starts
under it all the same, with no fight to come back to: Back to live
during the replay lists the fights so far, none selected, under the
replay's line, and the newest is selected once the replay is in
(_exit_review). Without the hold, Back to live followed the live
log and selected each fight of the replay in turn. While the engine
waits for a log the restart did not find (_log_missing, cleared
here and set again by waiting_for_log), Back to live with no fight
listed draws the waiting page instead: nothing is replayed until
the log appears.

The windows' fights are known again by their keys too
(_rebind_windows puts each window on the replayed copy): the player
window's with the player's handle, which the copy must give again
under the same unit id; the positions window's by the key alone,
its units being the fight's (issue #214). A replay of the same log
gives the same locator, so that window keeps the states it read,
and the rows, numbers and roles it draws come from the new entry
(companion accrual, say, changes the rows). A window on a reviewed
fight, which no replay builds again, keeps it.

### Qt objects are freed on the UI thread

*[src/gui/main_window.py:4335](../src/gui/main_window.py#L4335)*

Delete the closed dialog here, on the UI thread, rather than leave it to Python's garbage collector, which frees whatever is garbage on whichever thread is allocating at the time. That was the engine thread replaying the log after the restart, and freeing the dialog's Qt objects there aborted the app (settings crash, 0.6.7)

### MainWindow._fight_changed

*[src/gui/main_window.py:1510](../src/gui/main_window.py#L1510)*

A delivered fight changed in place (a fight update from the
engine, a score banner attached): its history line is rewritten, the
pane redrawn if the fight is on screen, and every open window on that
fight redrawn, each keeping its place, the windows with the Hide
names mask made afresh from the fight, since a fight the game cut in
two can bring players its first part did not have (issue #196). A
hidden window, or one on another fight, is left alone: opening it
draws the fight anew.

A window tells its fight by identity (window.entry is entry), with
no key of time, zone or boss, because the engine never sends a
changed fight as a new object: it changes the one the frontends
already hold. A late death replaces that entry's deaths and recaps,
a fight the game cut in two has every slot of the finished entry
copied onto it, the run's result (trial_result, its pull marked won)
is written into it when END_TRIAL follows the fight, a mastery found
later in the session and a later pull's reading of its outcome are
written into it, and the banner is attached to it here. The engine
writes on its own thread and then sends fight_updated, and the
windows read the entry without a lock, as the pane and the run rows
do: safe while each write replaces a value, a slot or a key the
entry was built with. One key can be new, a player row's
play_issues (ESOLogAnalyzer._put_play_issues): safe while nothing
goes through a row's keys. So the GUI writes nothing into an entry, a
pull, a player row or a recap (banner_path and banner_choices
aside), and orders with
sorted() and new dicts, never .sort() or an added key: CPython
empties a list while it sorts it, so an engine write built from that
list meanwhile would lose its items.

The positions window (issue #214) draws the fight's states, read
again from disk by its locator, and is asked for a new read only
when the update brought a new locator: a fight the game cut in two
that went on is the one update that replaces it (the finished
entry's slots copied onto the delivered one, its end later). A late
death, a fought-on rebuild, a mastery found later, END_TRIAL and a
banner leave the same locator object, and the window redraws its
numbers, roles and death marks from the entry it holds: reading
again on every update would have read 158 times in 172 for nothing
(the replay design's engineering critique, R9). The window waits
for the read it asked for and drops the answers to earlier ones; a
hidden window is asked for nothing, and its next link reads what it
lacks.

### Steps after the page is laid out

*[src/gui/fight_view.py:254](../src/gui/fight_view.py#L254)*

restore_scroll and open_at_anchor put the page where it should be now, and again in a step on the next pass of the event loop. Qt lays a page out in parts, the first in setHtml and the rest on its timer ticks after that step, and until it is done the bar's range is an estimate from the part laid out, short of the page's or past it. A scroll put back stops at the estimate, so a build window redrawn at or near its end landed up to 92 px short of where it was (97 of 940 redraws of real build pages, issue #196). So the place is held for HOLD_MS: each change of the bar's range puts the page there again, until it gets there, and the reader moving the page, with the wheel, a key, the bar, Tab or the in-fight search, ends the hold at once, so the page is never taken back from under them (release_place). The step runs on a single-shot timer the view owns, connected to the view's own method: deleted with the view, the timer never fires at a dead one, and the connection keeps nothing alive. The forms used before, QTimer.singleShot(0, ...) with a bound method (restore_scroll) or with a lambda holding the window (the build window's anchor scroll), raised "Internal C++ object already deleted" when the view was deleted first, and kept the view's Python wrapper, and the lambda the window's too, alive until then; QTimer.singleShot(0, view, method) does not raise but keeps the method, and so the wrapper, alive (all probed on PySide6 6.12.0). A new page drops the step and the hold of the one it replaces. A redraw of the page while the step is to run or the place is held, a second fight update in the same pass say, puts the page where they were to put it, not where its bar is meanwhile (keeping_place).

### FightView.keeping_place

*[src/gui/fight_view.py:628](../src/gui/fight_view.py#L628)*

Redraw the page the reader is looking at inside the with block,
and put it back where it was: at the bar's position, or, while the
step after the last drawing is still to run or its place is held,
where they were to put it (its scroll or its anchor), since the bar
is not there yet (see __init__). The with block is given where the
text cursor was, for the in-fight search to find its place among its
matches before the page is drawn again (MainWindow._search_place).

A link the reader had reached with Tab has Tab's focus again, known
by its href and its place among the page's links with that href (an
ESO-Hub set link is on every player who wears the set, and a
player's own links move when the fight ranks them anew), or none
when the page no longer has it. Selecting it with setTextCursor
would paint it as selected text, in the palette's highlight, where
Tab draws a dotted frame round it; so Tab's own step is taken, which
frames it: from the link before it, selected as Tab selects it, or,
for the page's first link, from no selection, where Tab starts at
the page's start. Never from a selection of the character before
it: QTextCursor widens a selection that crosses into a table over
the whole table, and a bar's first ability begins a table's first
cell (the build card's in the pane, its bar's own in the build
window), so Tab's search went on from the table's end, to the next
link after it. The step is QTextBrowser.focusNextPrevChild, which
moves the focus on to the next widget when its search finds no
link, as it did then with none after the table. It cannot now: the
step is taken only for a link the page has, with the links reachable
from the keyboard, and from where that link is the next one the
search finds, since _links reads the page's links as the search does
(issue #196).

A link the reader could see stays where they saw it on the screen
(keep_link_at), and the page moves under it: a fight ranking its
player anew moves the link down the page, and Hide names moves it
too. Kept by the bar's position, the link was often scrolled out of
sight, its focus frame with it, and Enter opened a link the reader
could not see (issue #199). A new text size moves it before the page
is redrawn, so MainWindow.set_text_size notes it first. A link the
reader has scrolled out of view leaves the page at their scroll, as
does a page with no link reached.

## Reviews: a thread of their own, and where a large log is cut

### src/review_load.py

*[src/review_load.py:1](../src/review_load.py#L1)*

Replaying a log for review (issue #107): the engine side of "Open log for
review…", with no Qt in it, so it runs on a thread of its own while live
monitoring keeps its poll.

A large log is first outlined: one pass over the line heads that finds each
session's start (``BEGIN_LOG``) and counts its fights (``BEGIN_COMBAT``),
so the window can offer the whole log or only its most recent sessions.
The cut is always at a session start. Starting in the middle of a session
was measured and rejected: the roster lines alone do not carry what the
engine learns from the rest of the session (who owns which companion and
pet), and on a Dreadsail Reef split every one of the last 18 fights came
out different. A replay from a ``BEGIN_LOG`` matched a replay of the whole
file in 75 of 75 fights (once champion points followed the log).

Lines before the first session read are skipped unparsed, so a cut log
costs a pass over its head plus the engine's time for the rest. The engine
runs at about 10 MB/s on the maintainer's machine, which the time estimate
uses.

### src/gui/review_runner.py

*[src/gui/review_runner.py:1](../src/gui/review_runner.py#L1)*

A review on a thread of its own (issue #107). Until 0.21 a review ran on
the engine thread, whose poll timer then waited for it: a month-sized log
took 8.6 minutes with no live fights shown. Now the engine polls on while a
review replays through an analyzer of its own.

The thread holds no Qt object. It reports through *notify*, which the
window turns into a signal on an object living on the UI thread (as split
retention does), so nothing Qt is created or freed here; the analyzer and
its fights are plain Python. The settings are a snapshot taken when the
review starts, since Settings may change them meanwhile.

## Re-reading one fight: where its lines are in the log

### src/fight_locator.py

*[src/fight_locator.py:1](../src/fight_locator.py#L1)*

Where a fight's lines are in its log, and who its units are (issue #214):
the locator the engine keeps on each fight's entry, by which a view
re-reads that one fight from disk (fight_reread) instead of the engine
holding every unit's place for the whole session.

Design: Byte offsets from the session's BEGIN_LOG line. The locator holds
the offsets of the fight's BEGIN_COMBAT and END_COMBAT lines and of its
zone's ZONE_CHANGED line, each counted in bytes from the first byte of the
session's BEGIN_LOG line, with that line's own offset in the file the
engine read and its Unix milliseconds. Counted from the session, an offset
is the same number in the live log, in the session's split and in a zipped
split's member: a split written since 0.19.0 is its session's bytes (6 of 6
sessions of the live log byte-identical to their splits, 116 MB down to
11 MB), and a zip's member is a byte copy of the split. Every reader that
feeds the engine therefore reads bytes and says where each line starts
(``ESOLogAnalyzer.line_offset``): the live tail, the attach and Settings-save
replay, the review of a plain or zipped log, and the roster sweep.
Characters are not bytes: over the 411 split logs (35 GiB, 213.5 million
lines, every one ending CRLF) text mode falls 213,527,919 characters short
of the bytes, one per CRLF plus 1,257 for the multibyte letters of player
names. Reading bytes costs nothing: whole engine passes over a Rockgrove
and a Kyne's Aegis split ran 0.1% and 0.4% faster than in text, with the
same fights, and the counting itself is 0.03 µs a line. The live tail
holds back a last line the game has not finished writing, so every line
reaches the engine once, whole, with its offset; so do the attach replay
and the roster sweep at the point where they hand over to the tail. Read
in text, a poll that landed inside a line handed the parser two broken
lines, and in a test a fight was lost that way. In all 8,932 fights of the
391 split logs (35.8 GB), 448 of them fights the game cut in two or more,
the BEGIN_LOG, ZONE_CHANGED, BEGIN_COMBAT and END_COMBAT lines were at
their recorded offsets, and every other field of every entry was as
before. Ten splits zipped as retention zips them gave the same locators
(186 fights), and so did two logs of three sessions each, attached to and
tailed in about 1,180 polls each, nine in ten of them ending inside a line;
the splits that tail wrote were byte-identical to their sessions.

A split written before 0.19.0 lacks the lines the parser rejects (a
cancelled cast, an OBJECT unit): a median 7.7 KB before a fight's
BEGIN_COMBAT, so an offset taken from the live log lands late in it. So
the reader checks the lines before trusting the offsets: the line at the
session's base is a BEGIN_LOG with the session's Unix milliseconds, and the
line at the BEGIN_COMBAT offset is ``<start ms>,BEGIN_COMBAT``; when either
fails it finds the fight by its times within the session.

The fight's times are its BEGIN_COMBAT and END_COMBAT lines' (start_ms,
end_ms), taken as the entry is built, where every path that builds one has
restored the fight's own start. Read at any later moment the encounter's
start is not the fight's: a combat event after END_COMBAT sets the
encounter in combat again and moves it, which at the next BEGIN_COMBAT had
happened in 1,130 of 1,152 encounters, by a median of 16 s and up to 441 s.

The range a view reads is not stored: from LEAD_MS before BEGIN_COMBAT
(the moments the opener and the group's waiting hits read, fight_opener,
waiting_hits) to TAIL_MS after END_COMBAT (the late-death grace). The
reader finds its first line by time, reading back from the BEGIN_COMBAT
line, never past the zone's ZONE_CHANGED line (unit ids start over there)
or the session's BEGIN_LOG; over the 411 splits those 10 s held a median
128 KB and at most 2.0 MB. It reads on past END_COMBAT to the first line
after the tail, and stops at the next BEGIN_COMBAT, ZONE_CHANGED, BEGIN_LOG
or END_LOG: over the 391 splits the next fight's BEGIN_COMBAT came within
the tail in 801 of 8,932 fights, and 3,301 lead-ins reached back over the
fight before. The group fighting on after END_COMBAT (#162, waiting_hits)
is not in the range: that rebuild takes only the damage figures and keeps
the locator, so the seconds the DPS graph shows past the fight's end are
outside the view, as the fight's clock, deaths and recaps are.

The map. The log's coordinates are fractions of the map last named by a
MAP_CHANGED line, and a lead-in held one in 980 of 8,932 fights (11%), so
the locator carries the map in force at the lead-in's first line
(map_at_lead), and the reader switches maps at each MAP_CHANGED line in the
file's order. MAP_CHANGED lines are kept per zone (MAPS_KEPT).

The unit table is the engine's identity of the fight's units, frozen as the
entry is built, so a re-read never works out who a unit is. A player's row
holds every unit id they had in the fight: their record's, the ids they came
back on (presence.py, rule 3) and the ids they were known by as BEGIN_COMBAT
redid the roster. A companion's row holds every unit id the companion had,
under its row's key and the name the fight shows (companions.shown_name,
never the log's). A pet keeps its owner after its UNIT_REMOVED or its owner
field dropping to 0, which the engine's own map of pets forgets: a table
taken from that map at the fight's end gave the wrong owner on 1.52% of
the unit states in the fights' ranges, in 206 of 545 fights; keeping each
pet's last owner left 0.011%. Monsters, NPCs and pets are listed when they
were in the zone during the range; each row's window (since_ms, until_ms,
its UNIT_ADDED and UNIT_REMOVED, a player's arrival and departure) tells
apart a unit id handed to another unit, the latest arrival winning. Units the
log never announced in the zone (anchors, hazards) and objects, whose
UNIT_ADDED the parser rejects, are not in it: over one split of each of 21
zones, 99.04% of the 7.7 million unit states in the fights' ranges were of
a unit in the table, every state of a unit in it was, and the reader reads
the rest as unknown units. As tuples the locator is a median 29 KB for a
12-player boss fight (p90 74 KB), 1.4 to 1.6 MB for three hours of trials.

### src/fight_reread.py

*[src/fight_reread.py:1](../src/fight_reread.py#L1)*

Re-reading one fight's unit states from disk (issue #214), for a view that
shows the fight paused at a moment: where everyone stood, with their health
and pools. The engine keeps no unit's place for a whole session. It keeps a
locator on each fight's entry (fight_locator), and this module reads that
fight's lines back by it. No Qt, and the engine is never imported.

What it reads. Unit states, and the maps they are drawn on. A state is the
ten fields the log writes for a unit: its id, health, magicka, stamina,
ultimate, werewolf and shield, then its place and heading. They are read
where the engine reads them: the source and target of COMBAT_EVENT,
EFFECT_CHANGED and BEGIN_CAST, and HEALTH_REGEN's unit. Three are skipped.
A target of ``*`` is the source again. Unit id 0 is no unit. The 1/1
placeholder (health 1 of 1 at place 0, 0) is what the log writes for a unit
it knows nothing about. A member far off the map, in another zone or
instance, is kept as written; on_map tells such a place. Casts are not
read. The game hands a cast's track id on to later casts, so a second count
would disagree with the engine's, and the cast rule is the casts step's.

The range. It runs from LEAD_MS before BEGIN_COMBAT to TAIL_MS after
END_COMBAT: the opener's and the waiting hits' window before the fight and
the late-death grace after it (fight_locator). The group fighting on after
END_COMBAT (#162) is not in it, as the fight's clock, deaths and recaps
are not. The locator stores no range. The reader reads back from
the BEGIN_COMBAT line to the first line whose time is start - LEAD_MS or
later. It never reads past the zone's ZONE_CHANGED line, where unit ids
start over, or the session's BEGIN_LOG, and a ZONE_CHANGED met in the
lead-in drops what was read before it. It reads on past END_COMBAT to the
first line later than end + TAIL_MS. It stops early at the next
BEGIN_COMBAT, ZONE_CHANGED, BEGIN_LOG or END_LOG: the next fight's
BEGIN_COMBAT came within the tail in 801 of the 8,932 fights of the 391
split logs. A fight the game
cut in two is read whole, its first END_COMBAT and second BEGIN_COMBAT
included. When the bytes end first, as in a live log, the read ends there
with tail_seen False, and a last line still being written is not read.

Finding and checking the bytes. The places are tried in order: the
reviewed file and the session's splits by its stamp (session_splits),
plain before zipped (a zip's member streams from its start and cannot
seek); the live log among the plain files when the line at the engine's
hint, or its first line, is the session's BEGIN_LOG, else after them all,
since it would be searched back whole; then the archives. In each the
session's BEGIN_LOG is found: at offset 0 in
a split, at the engine's hint in the live log, else by a search back from
the end for its exact token ``,BEGIN_LOG,<unix ms>,``. The offsets are then
checked before they are trusted. That line must be the session's BEGIN_LOG,
the line at the BEGIN_COMBAT offset must be exactly ``<start>,BEGIN_COMBAT``,
and the line at the zone offset a ZONE_CHANGED. A split written before
0.19.0 lacks the lines the parser rejects, a median 7.7 KB before a fight,
so offsets from the live log land late in it, and the split of a session's
later instance (LogSplitter) lacks the ones before it. A place that holds
the session and does not pass is searched by time, before the next place is
tried: a bisection on line times in a plain file (times never go back within
a session), one pass over a zip's member. Up to 0.86.0 the offsets were
tried in every place first; a fight of a session's second instance would
then come out of an archive of the whole log, some GB of it read from the
start, with its own split at hand (the review of PR #621). A fight with no
BEGIN_COMBAT line, in a session that opens mid-fight, is always found by
time. found_by says which way it went.

Who is who. Identity is the engine's, frozen in the locator's unit table;
nothing here works it out again. A unit id at a time names the table row
that lists the id and whose window, since_ms to until_ms with both ends
in, holds the time. The latest arrival wins, so an id the game handed to a
new unit names each unit in turn. All of a row's ids make one track, so a
player back on a new unit id stays one track. An id that names no row at
that time gets an unknown track of its own: anchors, hazards, objects whose
UNIT_ADDED the parser rejects.

Frames. The log's coordinates are fractions of the map last named by a
MAP_CHANGED line. Frame 0 is the map the locator names for the lead-in's
start, and each MAP_CHANGED line in the range starts the next frame, in
file order: states written after the line, even in its millisecond, are of
the new map.

What it keeps. Each track keeps one state a millisecond, the last line of
the millisecond winning (a damage line shows the health after its own
hit), and drops a state equal to the one before, keeping instead when it
was last written (seen). A unit standing still at full pools is written
again and again unchanged, so the time of its state is not when the log
last said where it was: over seven boss fights of Kyne's Aegis and
Sanity's Edge, 25 to 88% of the player-seconds whose state was over a
second old had a line for that player within the second, and every one in
Sanity's Edge's lead-ins did. So a moment's age counts from seen, and a
unit is stale only when no line has written it. The states are packed in
columns: time, place, heading, health, magicka and stamina with their
maxima, ultimate, shield, frame and seen. Each column of all tracks is one
immutable bytes object read through read-only memoryviews, so a result is
cheap to hold and safe to hand from the reading thread to the UI.

The hits (issue #446). Beside the states, every COMBAT_EVENT whose
result the death recap keeps (death_recap.RECAP_RESULTS: damage, heals,
shields, dodges) and whose target is one of the engine's players is kept
(Hits): a target of ``*`` is the source, as for the engine, and a
companion or pet is no player, as the engine's player_of has none. Each
hit keeps its time, which part of the range its line is in (the lead-in,
the fight or the tail: a line in BEGIN_COMBAT's or END_COMBAT's
millisecond is told by its place in the file), the result, damage type,
amount and overflow, cast and ability ids, the source's unit id and row,
the player's row and their health after it. The Fight replay window
builds from them what was hitting and healing a player at any moment, by
the death recap's own rules (death_recap.recap_rows), and names the
abilities from the fight's entry (hit_abilities): the log names an
ability once a session, on a line the read never reaches, and the engine
adds a name met first in the tail to the entry's as the hit comes. A player
whose unit the game added again in the tail is no player here, as every
unit added then is unknown (see the unit table above): the hits on them in
the tail are not kept, though the engine keeps them; none of the 742
deaths below met it.
scripts/check_replay_hits.py checks them against the engine. On 14 splits
of every kind of content (390 fights, 2,549 player rows): every one of
the 742 deaths gave its recap's rows field for field (time, kind, result,
source, ability, amount, overflow, absorbed, health), and every player's
damage taken, absorbed and healing received over the fight equalled the
engine's, as did every player's healing done (the Healing tab's), heals
by their pets in; until the part was kept, heals in BEGIN_COMBAT's or
END_COMBAT's millisecond on the line's other side made 6 of them differ.
The entry named all 13,419 abilities met, the 30 first met in the tail,
after the entry was built, among them. The 784,125 hits took 40 MB beside
137 MB of states, 51 bytes a hit, about 100 KB a fight.

The portals (issue #568, portals). An EFFECT_CHANGED line of an effect
that puts a player in a boss's portal is kept as when each player's row was
inside (FightStates.inside). For the enemies the log has no such line. The
players' hits on each enemy are counted, those of a player who is inside
apart from the rest, and an enemy with more of the first is inside too, for as
long as it is there. An enemy no player in the log hits is not said to be
inside. Measured on nine Cloudrest logs and two of Sunspire:

- The enemies' hits on players say it worse. What an enemy outside left on a
  player ticks on for some seconds after they went in, and a Nocturnal
  Creeper no logged player hit was taken for one inside by that alone.
- The count starts with the fight and not with the first portal. With the
  logger inside the log has no hit from outside, and one late hit on
  Nahviintaas had three pulls take him for one of his own servants. The
  portals add 2 to 4% to a read, most of it this count: 16.3 s for the 70
  fights of three logs without them and 16.8 s with them, 44 ms at most for
  one fight.
- A player who leaves the game inside has no fade: their stay ends with their
  UNIT_REMOVED line, or they were inside still when they came back.
- A hit is counted with how many portal lines its player had by then, and is
  judged when all are read: a player whose first line is the fade was inside
  from the start.

The explosions of Tideborn Taleria's Deluge (issue #605, deluge) are worked out
from the same lines as the engine's finding, and so are the same
(FightStates.deluge).

Measured on the 21-split sample (846 MB, 545 fights;
scripts/check_fight_reread.py). The offsets held in all 545 fights, and
with every offset spoiled by 13 bytes all 545 were found by time with
identical states. Of 17,167 tracks built from the engine's own fields and
identity at each line, 17,154 were byte-identical. The other 13, in 8
fights, held 49 states of companions the engine had not yet linked to their
owner, which the table already names. Of 7.71 million state occurrences
the table named the engine's unit for all but those 49, and the owner for
all but 824 (0.011%): pets after their owner field dropped to 0, which the
table keeps and the engine forgets. A state costs 48 bytes, against 441 as
tuples; a 12-player boss fight's result was a median 609 KB, 2.2 MB at
most (46,368 states), and with the hits it is 823 KB and 3.3 MB. Every
fight of three splits zipped as split retention zips them read the same
from the zip, by offset and by time.

Read alone from its split, a 12-player boss fight took a median 95 ms by
offset (p90 229 ms, at most 402 ms for a 316 s Lord Falgravn kill) and 145
ms by time. Keeping the hits made those 115 ms (p90 280 ms, at most 490)
and 172 ms, measured on the 20 of the sample's splits still on disk: the
one gone, of Vateshran Hollows, is a solo arena, with no 12-player fight.
The figures that follow are from before the hits. That kill took 396 ms
from a two-session live log with the hint, 455 ms without it, and 643 ms from its zip, whose member streams from
its start to the fight 92 MB in. Reading in 4 MB chunks needs at most 19 MB
from a plain file and 27 MB from a zip. RereadRunner reads on a thread of
its own, not the review's, whose one job can run for minutes, and a cancel
is seen between chunks.

### src/portals.py

*[src/portals.py:1](../src/portals.py#L1)*

The effects that say a unit is in a boss's portal, by ability id (issue #568).

A portal here is a second world on the same ground. The log keeps those
inside on the same map, among the places of those outside, and gives no
height, so a view that shows places alone has the two groups stand among each
other, though neither can see or hit what the other fights. What tells them
apart is an effect each player inside has. A portal more is a line more here.

What is in the table, measured on the maintainer's logs (2026-12-30), with
the reader that uses it (fight_reread):

Z'Maja, Cloudrest, *Shadow World* twice. 108045 is on those who walk in, up to
five at a time, and some 40 s long. 104620 is on the player she takes down
herself, at times on a second, for 2 to 67 s. They are never on one player at
once. Over eight logs the players with either dealt 5,785 hits to what is
inside and 6 to anything else, 4 of them to her, while the others dealt some
287,000 outside and 7 to what is inside. They stood some 20 m from the others'
middle, on a platform of 40 m to each side.

Nahviintaas, Sunspire, *Time Breach* (121216): three players for some 80 s. In
one evening's 15 pulls 19,698 hits on what is inside and 12 on what is not, all
in the first quarter of a second. Some 10 m from the others' middle.

What was looked at and left out. Over 141 logs of all fifteen trials an
effect was sought whose holders hit other enemies than the rest did at the
time. The others of that kind have their players somewhere else on the map,
where a view shows them apart as it is: Carrion Portal (Ossein Cage, some
65 m), Infestation at the Reef Heart (Dreadsail Reef, some 60 m), the light and
the dark side of Count Ryelaz and Zilyesset (Lucent Citadel, some 43 m) and
Attuned (Ansuul, some 40 m). Lord Falgravn's lowest floor, where the fight
takes a player alone, has no effect that says so.

When a player is inside. From the effect's gain to its fade. Each of 430 stays
in Cloudrest had its fade, at the player's death too, and 453 of 458 in
Sunspire: the other five were of a group that left the trial after its kill.
None is written for a player who leaves, and the reader ends the stay there.
The log writes some gains twice in one millisecond (45 of 475 in Cloudrest),
which look like gains that never fade when they are counted and are not. A fade
with no gain before it is of a stay that began before the lines read, and one
with no fade lasts to their end.

What else is inside. The log does not say it of an enemy, and those of one name
can be in both worlds, as Z'Maja's Yaghra are. The hits tell them apart
(fight_reread).

### src/deluge.py

*[src/deluge.py:1](../src/deluge.py#L1)*

Who exploded with Rapid Deluge on Tideborn Taleria's platform, and whom it hit
(issue #605).

Taleria marks five players, on normal four. Some six seconds later the mark
ends. Whoever is swimming then is safe, and whoever is not explodes and hits
everybody near. The log gives every one of those hits to Taleria and never says
whose mark it was. This module works it out from two ids, for the engine (a
finding on the player) and for the fight replay (a circle where they exploded).

Measured on 2026-12-30 on 22 of the maintainer's logs of the veteran trial,
game versions 11.1 to 12.1: 195 rounds of five marks, 100 of them with an
explosion, 63 deaths.

What the lines say, with the ids of veteran. 174960 is the mark, on each player
from 0.6 s after the cast to 6.6 s after it, for all of a round within some 0.1
s. Its FADED line has the player's own place. 174966 is the explosion, cold
damage, a line for each unit hit with its place, and one more for a death. The
marks and the hits of a round have one cast id, and no two rounds of a fight
have the same. Every mark given has its FADED line, in all 195 rounds. An
explosion hits each player once, the one who explodes too (140 of 142), and its
hits are 0 or 1 ms older than the end of that player's mark (55 of 56 rounds
that leave no choice).

Its reach is 19 m, by the game's own data (a radius of 1900 for each of the
three explosions below, in UESP's table of the mined abilities), and the logs
say the same: for every reach from 12 to 30 m the marked players were looked for
whose circles say best who was hit how often. At 19.0 m most rounds come out
without a fault and 5 hits of some 800 stay unexplained, at 17 m 47. The damage
is the same close by and at the edge, 11,800 at the median.

Who it was: the choice with the fewest faults. For every choice among the
marked, count the players hit more or less often than that choice says, each hit
within TOGETHER_MS of the end of the mark of the one it is from. Several choices
can be as good, of players who stood close together. Then one with more players
off the platform than another goes, those in every choice left out of the count,
and only a player in all that stay is named. That names 134 who exploded, in 96
of the 100 rounds, with 61 of the 63 deaths.

- Naming nobody is a choice too, whose faults are all the hits. Unless another
  has fewer nobody is named: hits that no mark explains are no one's fault.
- While a mark of the round has not ended nobody is named, as its player may be
  the one: a fight can end in between.
- Hits on pets and companions are left out (21 of 1,023). The engine is the one
  that knows them.
- Only the lines above are used. With the places of the players who were not hit
  the answer is no better.
- By the circles alone somebody was certain in 80 rounds, and with the times in
  90.
- "Off the platform": the log has no height. The game's model of the room
  has the ground's: over ground more than 60 cm below the platform's, which is
  under water there, 12 marks of 703 ended with an explosion, and on the
  platform's level 93 of 117, the rest nearly all at its edge. The platform is
  round, so its middle and PLATFORM_M do. The water begins 28 to 32 m from the
  middle, and between the two nobody is said to be on it or off it. One edge at
  31 m named somebody in 99 rounds, but a step decided who.

Normal and hard mode. Each has ids of its own, by the game's names for them. The
logs have three fights on normal, with four rounds of four marks, three of them
with explosions, some 5,000 a hit. The rest is the same: hits at up to 18.1 m
from the mark they are of, none at 19.1 m or more. They have none on hard mode, by
her health. The third pair of ids is hard mode's by their order alone.

The finding. A player has one for the fight if an explosion of theirs hit
somebody else. Far from everybody is the other right place for it: 18 of the
134 hit nobody. It is about play and not about a build, so it is on the row
under a key of its own (play_issues), and the app shows it in its own window
and leaves it out of what it copies for others: it says of a player that others
died of what they did. Somebody whom two explosions hit is dead of both, some
milliseconds apart: the death is counted for each, and the text says so.

## Positions: a moment held still, and played back

### src/gui/positions_window.py

*[src/gui/positions_window.py:1](../src/gui/positions_window.py#L1)*

The positions window (issue #214): one fight at a moment, where everyone
stood, with their health, opened from a death (and later from an event) of
the fight, held still or played back (#232).

Design: One window, re-used, beside the main window, as the player window
is (a QDialog child of it, never deleted before it, hidden by Esc): it
keeps the fight it was opened for while the list moves on, and it has
room the main window's tabs do not. Its parts, top to bottom: the fight
and the moment ('Lord Falgravn · Kyne's Aegis VET · Kill · 1:50.0 of
5:16'), Show in list; each boss's health at the moment; the canvas
(positions_canvas) beside a table of the same units in a splitter, the
line under the canvas naming who is not drawn ('Not on this map: 6, 11');
the controls (previous death, a second back, the moment's clock, a second
on, next death, Show); and Play, the speed and the scrub bar, a row of
their own (the controls' row had no room left at 200% text). Decided for
#214: players, bosses and adds drawn, pets, companions, unannounced and
other units each one toggle away in Show, no casts yet; #232 added
playback (below).

Trails and the view (#246, #241). The trail's length (Off, 10 s, 30 s,
the whole fight so far) and whose (the selected unit, every player, or one
side alone: #465) are a part of Show, what the canvas draws, each item naming the trail (a menu
section's heading is not drawn in Windows' styles): a Trail button of its
own and the view's three buttons took 464 px the controls' row does not have at 200%
text (it was within 150 px of a 1280 px screen there, in the tests' wide
font). Zoom out, Zoom in and Fit sit in the canvas's bottom right corner, as
a map has them; the wheel and a drag do the same (positions_canvas). The
trail's choice is kept for the app run, as Show's are; the view is fitted
again for each fight read and whenever the picture's map frame changes,
a map change or a unit selected on another map. The view's buttons are
never turned off (Fit when fitted, + and − at their limits do nothing):
a focused button turned off hands the focus on, and the next Space
would press the button after it. The window holds a
positions_trails.TrailSet and FollowView for the states it holds, built
when they come. The canvas's description ends with the trail drawn and the
view ('Trail: 3's last 10 s. View follows the group. Zoomed in 2.0x'), and
says why there is none when no unit is selected.

Ticks (#302, positions_ticks has the rules). The first cell of a row is a
checkbox: a ticked unit has its trail in a colour of its own, at Show's
length (unless Show draws the other side's trails alone, #465), and its
name beside its mark, whoever is selected, held still or
played. The checkbox is in the number's cell, before the unit's picture,
and no column of its own: the table has no width to give at 200% text.
Ticked, the picture in that cell takes the trail's colour, so the table is
the picture's legend. On a selected row every picture is the highlighted
text's colour where the style fills the row with the highlight (Fusion),
and keeps its own where the style only washes it (windows11, the installed
look: a pale grey on which the highlighted text's white did not show);
selected_ink asks the style, by painting a selected cell and reading it.
That style also lays a cell with a checkbox out wider than the size it
hints, so the number's column is widened by what the text's room is short
(_fit_number). Players and bosses have rows already. An add has none,
a pull has a hundred of them, so the reader picks one on the picture: the
selected add has a row, after the bosses, while it is selected, and keeps
it once ticked. A tick is by name, so a ticked add's rows are the units
of its name there at the moment (add_rows, as boss_rows gives a boss's);
with none there, one row stays for the name, so it can always be
unticked, unless a boss has the name, whose row does. The rows therefore
change as adds come and go: only the rows that left go and only the ones
that came come, with no reset (set_units), so the view keeps its hold on
the others, and a frame of playback that describes selects the selected
row again when they did: a single-selection view selects the neighbour of
a current row that is removed, which is never taken for the reader's
choice, and scrolls to a new current row, so the table is put back where
the reader had it. Such a row fits no column again, which made the
columns jump at each click on an add and dropped the widths the reader
had dragged: only the name's column grows, once a name (_fit_adds). A
tick does not scroll the table either: the checkbox clicked is seldom the
selected row's. A press on a checkbox ticks and selects nothing: the
delegate takes the press and the release, and _MomentTable leaves out a
move between them, which the view would take for a drag across rows.
Space is play and pause in the table, so a tick takes the mouse or
Ctrl+T, which ticks the selected unit from anywhere in the window, a
modified key as the window's others are. Show's last item unticks every
unit of the fight shown; names ticked in other fights stay. The window
tells the main window of each change (ticks_changed), which saves it: the
window holds no settings. An anonymous group member with a letter (anon-a,
#308) has a checkbox too; their tick is kept with the fight's logging
session and is not among those saved. With the trail off a ticked unit keeps its name
and its mark of its own. The canvas's description lists whose trails are
drawn ('Trails: 1's, Lord Falgravn's and 3's last 10 s'), a player by
number, never by name.

The map under the marks. The canvas draws the game's map of the place in
flat grey (#438, positions_shade has the reasons) and its walls as lines on it
(#418, positions_walls has the rules), or, for a pull in a trial boss's room
that has one, the room from the game's 3D models (#562, positions_room). They
are settled once for each map of the fight, as the small map below is, and one
switch turns all of them off.

The small map (#417, positions_map has the rules). Under the table, in the
room its players' and bosses' rows leave, the walls of the whole place with
a rectangle where the canvas looks. The window works out one for each map of
the fight, when its states come to that map, and gives it the canvas's view
at every frame. Show's Map turns it off and on, and that choice is saved, by
the main window (outline_changed), since a reader who wants none wants none
the next day either. The kinds of unit that Show picks are not saved.

The players' icons' size (#465) is Show's second saved choice
(icon_size_changed), for the same reason: how well a reader sees them is the
same the next day. It is the picture's alone. It is a menu of its own within
Show, which is long enough, and is off while no icon is shown: with no
LibCustomIcons, with Settings' icons off or in high contrast.

The isometric view (positions_tilt has the design) is Show's third saved
choice (isometric_changed), an item straight after Map, off in a new install.
The view is the canvas's: the window turns it on there, gives the small map
the slanted area the canvas then shows (_mark_view), and puts 'Isometric
view, north to the upper right' before the view's other words in the
description: nothing else tells a reader who cannot see the picture where
north is. Off, the description is word for word what it was. The reader's
zoom is kept, and the place in the middle of the picture, zoomed or moved;
the fitted view becomes the other view's fitted one, and where the view
follows the group it keeps its way from the group's middle instead (the
canvas's set_isometric has the three cases). Playing plays on. The item has
no key (Show's other choices have none), and the picture changes at once,
with nothing gliding between the two views: only Play moves the picture (the
guide's Accessibility, under Motion).

The raid addons' markers (#532, positions_markers has the design) are Show's
fourth saved choice (markers_changed): a menu of its own straight after
Isometric view, a switch for each addon, all off in a new install. The
window knows the fight and does not open the files that hold the markers, so
it asks for the fight's markers (markers_wanted; _ask_markers has when, and
what a reading costs) and is told (markers_read): the main window has them
read on a thread of its own. What it is told it keeps for the fight shown,
and it hands the canvas the markers of the moment's map at every frame, which
is two look-ups: a map's are worked out once (positions_markers.Layer). An item is
greyed while its addon has no markers for the fight, and its hover says
why (marker_item); its tick is kept, so an addon ticked once is drawn in
every zone it has markers in. The keys do not land on a greyed item, so the
menu's own entry says the greyed ones' reasons too, as its hover and as the
menu's description (markers_menu_words), and Show asks about every addon as
it opens, so that the entry has them before Markers is opened. The canvas's
description names the markers in the picture
('Markers: 14 from Elms Markers, 6 from Crutch Alerts'), and only when there
are some: with none it is word for word what it was. It counts them by the
view, as it does the walls (positions_markers.Shown.in_view), and an item's
hover counts them by the zone and the map shown.

What it draws comes from two places. The fight entry gives the numbers,
the roles and the deaths: a player's number is the place of their row in
the fight table (companion rows skipped), worked out afresh each time the
fight changes in place, since the engine can re-rank the rows; a death's
moment is the locator's start plus the recap's time into the fight, in
the log's own clock (ms since BEGIN_LOG). The states come from re-reading
the fight from disk (fight_reread), which the main window runs on its own
thread and hands in through reread_done; the window never reads a log or
starts a thread. It holds the states while shown: a 12-player boss
fight's are a median 609 KB and 2.2 MB at most (fight_reread), dropped on
hide (Esc gives a dialog no close event, only a hide) and read again at
the next open, 95 ms at the median.

Which states it takes. It asks for its fight's locator (wanted_locator)
and drops any answer for another: a request the runner superseded still
reports, as 'cancelled', with its old locator. Only a fight the game cut
in two that then went on replaces its entry's locator (every other change
in place leaves the same object: test_fight_locator), and then the window
shows "Reading the fight's lines…" until the new states come. It follows
the new locator when its coalesced redraw runs, the event loop's next
turn, so the main window may compare entry.locator with wanted_locator
before or after it calls entry_updated; and an answer for the entry's new
locator that comes before that turn is taken too. After a Settings
replay rebuilt the entry it keeps the states when the new locator equals
theirs, as a replay of the same log makes it.

The bosses. The game removes some bosses and adds them again, each time
as a new unit with a track of its own: Z'Maja between her phases (three
units in one 5:10 Cloudrest pull), Cloudrest's shades, Halls of
Fabrication's Hunter-Killers at a reset. The canvas draws only the units
present, but the boss bars, the description and the line under the canvas
read every unit, and gave one boss three healths at once ('Z'Maja 56%.
Z'Maja 30%. Z'Maja not in the log yet.', the 56% of a unit that had left a
minute before). They take the bosses from boss_rows: by name, the units
present; else the one that left last, as 'left'; 'not in the log yet'
only while no unit of the name has come. The table keeps every unit, each
with its State.

The table is the reader's surface and the keyboard's. A painted canvas
is a blank to a screen reader (its accessible name, 'Positions', and a
one-line description of the moment in numbers are all it has), while a
QTableView over a model reads as a real table, rows and cells, and a
hidden name cell reads 'hidden name' through Qt.AccessibleTextRole rather
than '@' and shade blocks (measured: build/positions214/paint). Its rows
are the numbered players in number order, then players with no row (no
build in the log, not grouped), then the bosses; a click on a marker
selects its row and a row selects its marker, Enter or a double-click on a
player opens the player window (player_requested). Its rows grow with the
text size: a QTableView keeps 30 px rows at 100%, 150% and 200% text
while the line grows to 16, 24 and 32 px, but sized to their contents
with no word wrap they are 20, 28 and 36 px (probed). They are sized once
for each text size and each new set of rows, not at each step: sized to
contents, the header asked every cell for its size whenever the moment
changed, 936 calls a step and 12 ms of it (profiled over Lord Falgravn's
331 seconds); a step now costs 0.5 to 1.6 ms (positions_canvas has the
measures).

The table's columns (#446): #, Name, Health, State, DPS or HPS, Taken,
Most from and Role. The shield, the ultimate, magicka and stamina were a
third of its width and answered none of the questions brought to a replay:
what did this player die from, what is their dps now, what is hitting
them. A dead player's State is 'Dead:' and the cause the fight counts
(positions_canvas.build_scene finds it), the time and the killer in the
hover, the killer through Hide names as the canvas's notes have it. Their
DPS is empty. A living player's is their damage over the last 5 whole
seconds (positions_canvas.recent_dps), the DPS graph's own seconds; a
healer's is their hps instead, the healing that landed over the same
seconds (gui.positions_hits), and the cell says which. Taken is the damage
that hit them in the last 5 s, what shields absorbed counted in, and Most
from the ability that did most of it, with its icon and share, every
ability in the hover (gui.positions_hits has the window and the rules). A
dead player's Taken and Most from stay at their death, greyed: the death
recap's seconds, so the row and the recap agree. Most from is as wide as
FROM_MOST, a longer ability cut short. The role has a picture beside its
word (positions_canvas.role_icon). It comes last: the number's picture
shows the role's shape already, so the role is the column to give way.
Above COMPACT_ABOVE the health is a share and the role its picture alone,
its word in the hover and for a screen reader; Ctrl+C copies the words.
The State column is as wide as the fight's longest cause, up to
STATE_MOST (measured there). A living player in a boss's portal is 'in the
portal' in place of 'alive' (#568; positions_canvas has their mark).

Under the table, the panel (gui.positions_panel): the selected player's
hits and heals in the same window, newest first, with the small map
beside it where there is room (positions_map.TableSide).

The size. The eight columns need 852 px at 100% text in the installed
look (Segoe UI 9), on a veteran Saint Olms the Just wipe at its first
death; the six before them took 529. So the window opens at DEFAULT_SIZE,
1360 x 820 (nine tenths of a smaller screen at most), and the table's
first share is up to TABLE_SHARE, 0.6, of the width: there every column
but the Role shows whole, the panel's columns whole beside a 237 px small
map. A window kept at 1120 x 760 from before, or a 1280 x 648 one, shows
all to Taken. At 150% the table needs 1,252 px and shows to the DPS or
HPS at the default size; at 200%, 1,503 px, and the number, name and
health show whole, the State in part. What does not show scrolls, and the
panel says the selected player's Taken and cause of death at every size.
The splitter's first share is made once the first rows are fitted
(_first_split): made at the open, before the states came, it was 55 px
short at 100% and the DPS was out of sight.

Keys. A window shortcut on a bare key takes it from a focused table (all
21 keys probed), so the window binds modified keys only: Ctrl+Left and
Ctrl+Right step a second, with Shift a tenth; Ctrl+PgUp and Ctrl+PgDn go
to the previous and next death; Ctrl+Up and Ctrl+Down to the previous and
next unit, as they change the player in the player window; Ctrl+C copies
the moment in words, names through the mask. Ctrl+H and the text size
keys are the main window's, application-wide, and never bound here: a
second binding makes both ambiguous and neither fires (probed on Ctrl+0).
The bare keys belong to the focused scrub bar: Left and Right, Shift, Home
and End, PgUp and PgDn. Space alone is not a shortcut, which would take it
from a focused button too: the table and the scrub bar leave a plain Space
to the window (keyPressEvent), which plays or pauses, while a button and
the speed picker keep their own. Ctrl+, and Ctrl+. play slower and faster,
as the < and > of a video player (⌃, and ⌃. on macOS, where ⌘, and ⌘.
are Settings and Cancel: gui.keys). The buttons are QToolButtons: a
QPushButton in a dialog takes Enter even with the focus elsewhere
(probed); they and the speed picker take the focus by Tab only, so a click
leaves it in the table. Tab goes from the scrub bar to the table to Play,
the speed and the buttons.

Hide names. The main window hands the window the mask of its fight
(NameMask.for_entry, from the entry's player_names). The window extends it
with the players of the locator's unit table, keeping the logging
player's names and hiding every other player's name and character name:
a player who left during the 10 s lead-in is in that table, read before
the roster drops them, but not in player_names. Bosses, adds and pets are
never hidden. On the canvas a hidden name is drawn as '@' and its
pixelated stand-in, as the pages draw it.

Playback (#232). Play runs the moment on from where it is at the speed
picked, 1x to 5x, and only the reader starts it, by Play or Space: no
link, no states read, no speed and no redraw does (the guide's
Accessibility says so, under Motion). The moment is reckoned from the
wall clock, never counted in frames: the moment and the wall time at Play
or at a new speed, plus the wall time since times the speed, so a slow
frame shows a later moment and never slows the fight. Frames come from a
precise QTimer every FRAME_MS, about 30 a second (the measures below),
running only while playing. It pauses by itself at the fight's end
(END_COMBAT, not the tail after it, and never at a death), unless Play on
into the next fight goes on (below); Play there, or
in the tail, starts again from the fight's start. A step, a scrub or a
death pauses at the moment it goes to, as does a link: the reader asked
for that moment, held still. Selecting a unit, a speed and Show play on,
as they move no moment. A hide stops it, and a minimised window, whose
hide is spontaneous and which keeps its states, pauses: the moment does
not run on unseen. New states, states dropped and a Settings replay pause
too.

Gliding. While playing, a mark moves on a straight line between two
logged samples at most GLIDE_MS (1 s) apart (positions_canvas.glide_state):
from the last line that wrote its place, the reader's seen (a unit
standing still is written again and again, so the state's own time would
start the glide early), to the next state's first, in one map frame and
both on their map. Its facing, health and pools stay the last sample's.
Further apart it waits at its last place, as paused: a line over a longer
gap, which the canvas marks dashed after STALE_MS anyway, would draw a
path the log never gave. Paused, nothing glides: every mark stands where
its last state put it, and Pause redraws the whole moment as a step to it
does, so a paused window is the #214 window to the pixel
(test_positions_playback_gui compares the two).

What a reader reads, while playing. A frame moves the picture, the clock,
the boss bars' paint and the scrub bar's mark. The table, the header, the
line under the canvas, the descriptions (the canvas's, the table's, the
boss bars'), and the scrub bar's value and description follow once a
DESCRIBE_MS (1 s) of wall time, and in full at Pause: a screen reader is
not handed 30 changes a second. Those updates leave the table's scroll and
current row alone; the clock has a fixed size, so its new text asks
nothing of the layout (it asked for one every fifth frame), and the
canvas, which fills itself, is opaque, so the window, the splitter and the
pane under it are not painted again with it.

Measured (build/playback232/measure_paint.py): Lord Falgravn, a 284 s
Kyne's Aegis kill, 12 players with adds, 108 tracks, every frame of the
fight at 1x, offscreen, the machine busy with another job (an earlier,
quieter run of the paused code painted the canvas in 3.3 ms against
5.4). At 200% text and device pixel
ratio 2: the glided scene a median 0.66 ms (p99 1.3; paused, 0.59), the
canvas's paint 5.4 ms (p99 8.7, as paused), a whole frame, tick and
repaint, 7.7 ms (p90 10.4, p99 12.7, at most 16.8), 14 units drawn at the
median and 29 at most. At 100% text and ratio 1: the canvas 3.4 ms, a
frame 4.7 ms (p99 9.2). At 60 frames a second the UI thread would be half
busy at 200% with its p99 frame near the 16.7 ms interval; at 30 it is a
quarter busy with room, and a frame late only skips.

Other fights (#452). At the end of Play's row, after the scrub bar, a
pager, ◀ Fights ▶, as a player has its previous and next track: ◀ and ▶
open the fight before and after this one in the fight list, and Fights
picks any fight in it. The arrows are named 'Previous fight' and 'Next
fight' for a screen reader, and their hovers say the fight before or
after this one in the fight list. Worded, '◀ Fight' and
'Fight ▶' beside Show in list took the room of the fight's line, which
wrapped to four lines at 200% text (in the tests' wide font: the three
buttons 670 px, the line left 242); as arrows there, the line still took
a second line with four bosses, and the window's least height went from
633 px to 689, past a 1280x720 screen's 648. Play's row has a bar that
gives way, and costs no height. Alt+Left, Alt+Right and Alt+F do the same from the keyboard
(Ctrl and the arrows, PgUp and PgDn are this window's moments, deaths and
rows already; Alt+Down would take the speed picker's own). The window
knows nothing of the list: it asks the main window (fight_step_requested,
fight_picked), which opens the fight through show_moment where Replay
fight opens it, as it began, paused, as any link does (#591; at its first
death until then). The steps go through every fight of the
list, trash too, on into the next instance, and pass over a fight whose
lines cannot be looked for (death_render.positions_known); the main window
says when there is one before and after (set_steps), at each open and as
the list changes, and the buttons are off at the ends, as the death
buttons are. The picker's fights are asked for as it opens
(fight_choices_wanted, answered at once by set_fight_choices), so it is
never stale, and let go once it closes, so it keeps no fight in memory
that the list has let go: the fight's own instance at its top, its fight
checked, and the others each a submenu, in the list's order, one with no
replay greyed. Each fight has its line as the list words it, its death
and issue marks too. A menu, not a drop-down: a 915-fight review is 915
rows in a drop-down and fifty-odd instances in a menu. A level with more
items than half a screen's height holds is split into submenus of that
many ('Fights 1 to 12', 'Instances 13 to 24'; _menu_most): Windows'
styles do not scroll a menu, and Qt lays a tall one out in columns past
the screen's edge. What carries over is what
carries over at any link: the speed, Show, the trail and the ticks;
nobody is selected in the new fight. The fight list keeps its own
selection, as for any link; Show in list brings it along.

Play on into the next fight (#452, step 3), a switch at the top of Fights,
kept for the app run. Playing, at the fight's end, the window asks for the
next fight (carry_on_requested) instead of pausing there, and the main
window opens it at its start with the unit the reader had selected; the
open, made while _carrying is set, plays once the fight's states are in
(_play_when_ready), and raises nothing and takes no focus: the reader may
be in another window while it plays. While it waits, Play reads Pause,
and Pause, Space, a step or a link end the wait, as do a read that finds
nothing; with no fight after it, or the switch off, it pauses at the end
as before. The time between fights is skipped, the next one starting at
its BEGIN_COMBAT: the lead-in, the run to the next pull, is no fight.
READ_AHEAD_MS of fight time before the end, the window asks for the next
fight's lines to be read ahead (read_ahead_wanted): the main window reads
them on the runner's thread and holds them for that fight's open, one
fight's states at most, so playback goes on with no 'Reading…' between
fights. A read ahead never cancels a read the window waits for (the runner
runs one read at a time), and one still running when the fight opens
becomes the read waited for.

The instance strip (#452, step 4; gui.instance_strip has the design), a
thin row under the scrub bar: the fights of the window's fight's instance,
back to back, each as long as its share of their time, the fight shown
and the moment marked. A click opens that point of that fight, paused, the
unit selected kept (instance_moment_requested); in the window's own fight,
the moment alone. With Play on into the next fight, playback runs along
it. The main window gives it its fights (set_instance) when it says the
steps, and none while the window's fight is not listed; the window lets
them go when hidden. The whole instance as one scrub bar would have held
every fight's states at once, a trial's thirty at up to 2.2 MB each; the
strip and the read ahead hold two at most.

It holds no reference to the main window and stores no lambda on a child;
its timers are its own: the single-shot 0 ms redraw, which draws a burst
of updates to the fight once, playback's frames, and the picker's
clearing once it has closed.

### src/gui/positions_canvas.py

*[src/gui/positions_canvas.py:1](../src/gui/positions_canvas.py#L1)*

The positions canvas (issue #214): where everyone stood at one moment of a
fight, drawn on a plain 2D canvas, with the boss bars above it and the
scrub bar the moment is chosen on. The positions window (positions_window)
holds the fight and its re-read states (fight_reread) and hands these
widgets a Scene for each moment, held still or, while it plays (#232),
for each frame.

Design: A moment, drawn directly. Nothing moves by itself: the canvas is
repainted on a step, a selection, a resize, a theme or Hide names flip, a
new text size, or a frame of playback, which only the reader's Play
starts, and a full repaint is cheap. Measured offscreen for the study
(build/positions214/paint): 60 markers with rings, noses, bodies and
numbers in 2.2 to 3.4 ms at device pixel ratio 1 and 4.7 to 7.9 ms at
ratio 2; twelve players alone 1.3 to 2.0 ms. Over every second of six real
12-player boss fights (build/positions214/window/probe_piles_out.txt)
this canvas repainted in a median 1.9 to 4.2 ms, a step of the moment cost
0.5 to 1.6 ms and the whole window's repaint 5.7 to 11.3 ms. Played back
at 200% text and ratio 2, a frame of a 284 s Lord Falgravn kill painted
the canvas in a median 5.4 ms on a busy machine, as paused, and built its
glided scene in 0.66 ms (positions_window has the measures and the frame
rate). So there is no sprite or frame cache, no QGraphicsView and no timer
here; the canvas is opaque (it fills itself first), so a frame does not
paint the panes under it again.

Playback glides, a paused moment never does (glide_state, build_scene's
glide): while the window plays, a mark moves on a straight line between
two logged samples at most GLIDE_MS apart, from the last line that wrote
its place to the next state's first, in one map frame, both on their map;
only its place moves. Paused, every mark is where its last state put it.
The window's notes say why.

One box per map frame. The log's coordinates are fractions of the map the
last MAP_CHANGED line named, so places in two frames are never joined: each
frame gets its own box, fitted once to the 2nd to 98th percentile of the
players' and bosses' places in that frame over the fight's time (#241: from
each unit's state at BEGIN_COMBAT to its last before END_COMBAT, not the
lead-in or the tail; a unit that left in the lead-in has no place in it),
padded by 12% of its longer side, with one scale for x and y and y down.
The study found the min-max box 1.2 to 2.6 times larger, empty for most of
a fight; over 121 boss fights of nine trials the fight's time alone left
most boxes within 10% of the whole range's and cut short pulls, where the
10 s lead-in is a large share, to 19 to 80% of their area (Halls of
Fabrication's Reducer and Reactor, Spiral Descender). In a fight that
crosses its room the view follows the group instead (positions_trails,
FollowView). The moment's frame is the frame of the selected unit's state,
else the one most drawn players are in. A unit whose last state is of
another frame, or far off its map (fight_reread.on_map), is not drawn: the
line under the canvas and the table say "not on this map". A drawn unit
outside the view is pinned to the canvas's edge, with a small arrow
towards where it stands, and a unit that would be under the view's
buttons is pinned just above them the same way. There is no scale or height.
Under everything lies the game's map of the place in flat grey, where it has
one (#438, positions_shade), and on that the walls of the room (#418;
positions_walls has the rules for when). A trial boss's room has a picture
made from the game's 3D models in their place (#562, positions_room).

The reader's view (#241). The wheel zooms at the pointer, a drag on no
mark pans (a press that moves under DRAG_SLOP_PX is a click), a
double-click on no mark fits again, and the window's three buttons in the
canvas's bottom right corner (−, +, Fit) do the same from the keyboard:
not the top, where the notes of the deaths near the moment run. The
view is a zoom and a shift of the box's centre in map units (in the
isometric view, of the middle of the bounds it is fitted to), applied in
projection, the one place the map becomes pixels, so the marks, the piles,
the labels, the hit test, the grid and the trails all follow it. Marks
keep their size: zooming in spreads them and breaks the piles up. It is
kept while stepping, playing and selecting, and fitted again by Fit, by
another fight read and whenever the picture's map frame changes (a map
change, or a unit selected on another map: the picture shows the
selected unit's map). Under the follow, the shift
rides along with the group's box (in the isometric view with the bounds of
the moment, and a switch between the two views leaves it as it stands;
elsewhere a switch keeps the place in the canvas's middle, and the fitted
view fitted: set_isometric).

Show's Isometric view (set_isometric; positions_tilt has the design, the
measures and what it costs) tilts the ground. The grey map, the grid, the
walls and the trails are drawn through the tilt; the marks, the badges, the
names, the icons and the pins stay upright on the places it gives them, the
marks of a kind and the icons far to near. Five things are its own. It is
fitted to where the group stands along the tilted screen's two axes, not to
the box of the view from above (box_of's bounds, projection). The trails are
painted before the players' icons, which stand on the ground the trails lie
on (paintEvent). A pile's badge hangs under its own players' icons and steps off
the others' where that is near (layout). A moved badge's dashed line and dot
are painted before the marks and the badges, and lie on no number; where they
cross a badge's box they are painted once more on it, under its players, so the
box does not hide them (_paint_pile_line, _lines_across). And a name does not
take the side of its mark where the canvas's edge pushes it back onto that
mark (_place). No icon moves for any of it. Until the reader asks for this
view the canvas works out every figure as it did before there was one.

Trails (#246) are drawn over the grid and under the notes, the badges,
the labels and the marks (over the players' icons seen from above, under
them in the isometric view): the selected unit's last 10 s by default, from
positions_trails (whose notes have the rules and the measures), clipped to
where marks may stand. The badges and the selected unit's label keep off
the trail's newest TRAIL_HEAD_RADII radii where the canvas has room, as
they keep off the marks and the notes.

Ticked units (#302, positions_ticks). The window hands the canvas the
units the reader follows, each with a colour and a stroke (set_followed).
Such a unit has its trail whoever is selected (unless Show draws the other
side's trails alone, #465), in its colour, over Every
player's grey and under the selected unit's; its name beside its mark, as
the selected unit has, with a bar of the trail's colour down the label's
left edge (the name stays in the ink: six of the eight hues are under
4.5:1 on the light canvas as text, the amber 2.2:1); and, a player, a mark
of its own, never a place in a pile, since the reader asked to see that
one. Its mark is drawn over the others of its kind, and under the kinds
drawn over that kind: a ticked boss stays under the players who stand on
it, whose marks and clicks its hexagon would take. Selected as well, it
keeps its colour: a tick is a colour, whoever is
selected. The double stroke is the trail again down its middle, DOUBLE_GAP
of its width, in the canvas's colour, over all but its oldest, thinnest
stretch (the last quarter of a 10 s trail, what is over 22 s old of the
whole fight's), which is one line as any trail's is, and only where the
trail is a solid line: the second pass is solid, and would rub out what
lies between a gap's dashes. A ticked boss's name,
drawn beside it already, takes the bar. A ticked add is drawn though Show
leaves adds out (build_scene's *kept*): the tick is the narrower choice,
and with adds off the picture then shows the few the reader follows.

Piles. A group stands close, and a marker's radius grows with the text
size (it must hold '12') while the canvas does not, so numbered players
whose markers overlap by over a quarter (closer than PILE_SHARE radii)
are drawn as one badge that lists them, at their mean place, with a dashed
line to it when the badge had to move. The selected player is never piled,
nor a ticked one. Over six boss fights this gathered 2 to 61% of the
players' seconds at 100%
text (Chimera's split the most) and 32 to 90% at 200%, where unpiled
numbers covered each other (the study's critique counted 18 to 82% piled
at 200% with a tighter rule). Badges and labels keep off the players,
bosses, notes and other badges where the canvas has room (_avoid), and
cover least where it has none; a boss's name is never hidden. In the
isometric view, where a piled player has an icon, a badge hangs under its
own players' icons (_under) and, among the spots that cover no more of all
those, takes one off the players' icons where that is at most
BADGE_REACH_PX further (_avoid's *soft*).

A player in a badge (#556, draw_member) is their role's icon
(gui.role_icons), their number under it, a short bar of their health and,
right under the bar, a line in the shield's colour as long as their damage
shield is of their full health. Until then it was their mark's shape, the
number in it, and the bar, with no word of the shield, which a player in a
badge had 52% of the time. Six ways to show the icon were drawn over real
moments and measured over three whole boss fights, and the maintainer chose
the icon in the place of the shape. A raid's badge, twelve in two rows, is
128 x 72 px at 100% text, 1.29 times what it was. With the icon over the
shape it was 1.5 times as large and with the players set in groups by role
1.44 times, and a badge of that size leapt aside more often (positions_tilt
has what this one does);
with the icon beside the number a row of six was 182 px wide; and a number of
two digits set in the icon's corner took a tenth out of a tank's or a
healer's. The shield's line lies in the gap to the next row, so no badge is
taller for it. A member's whole cell is theirs to click, and a badge stands on
whole pixels of the screen (_put).

A player with an icon of their own (gui.player_icons, issue #384) has it
above their mark, as the raid addons draw it over a character's head: as
wide as the body, below the mark only where the top of the canvas would cut
it. The mark itself is untouched, since its number is the key to the table.
Seen from above the icon is under everything but the ground, the walls and
the addons' markers, and nothing keeps off it, so no label or badge moves for
it; in both views a click finds it after every mark. At 20 px
instead of 16 the faces competed with the marks, and one lying between two
players read as the wrong one's more easily. So 16 is the size until the
reader picks a bigger one in Show (ICON_SIZES, #465), which grows the icon
alone, away from its mark and kept whole at the canvas's sides. At the top it
goes below the mark, and in a picture too low for that, over the mark and
under it as drawn: at 200% text the canvas's least height (CANVAS_LEAST,
which does not grow with the text) had up to 7 px of an icon cut off at 3
times and 71 px at 4 (#492's review). Nine in ten of
the addon's pictures are 32 px square, so past twice the size at 100% text
they are drawn larger than they are and look soft. A big icon that moves is
therefore kept at ICON_KEPT_PX and stretched as it is painted: a frame at 3
times the size, 200% text and a pixel ratio of 2 is 147 KB, and twelve icons'
frames did not fit player_icons' cache and were drawn anew all the time (four
random twelves of the addon's moving icons, the icons' share of a frame: 99th
percentile 129 to 193 ms, and 1.2 to 5.1 ms kept small). 4 times was added
once the reader had tried 2 times in the game. A still icon at 4 times, 200%
text and a pixel ratio of 2 is 256 px square, 262 KB, so a group's twelve
fit the 16 MB cache; a moving one is kept small as at 3 times. At 3 times the size an icon is
nine times the area, and 16 times at 4, so a press on one is a drag's until
it is let go, and only then a click on its player. Seen from above a piled
player has none: a row of them in the badge made it half as tall again. In the
isometric view a piled player
has theirs over their own place, and the icons are see-through (ICON_OPACITY)
and painted over the trails. None moves for a badge (icon_boxes): the badge,
which is drawn over them, hangs under its own players' and steps off the
others' where that is near. No name keeps off an icon in either view. Icons
move only while the fight plays, on the frames that play it. In that view,
paused, the pointer at rest on a stack of icons brings each of them up whole
(#555, positions_stacks).

Meaning rides on shape, number, arc length and stroke, never on colour
alone, and every mark is in neutral ink. The role hexes are the very
hexes of health 'good', heal, health 'critical', damage and shield
(measured: light T #1565c0 is the recap's shield, D #c62828 its critical
health and damage), so a marker coloured by role would say 'DPS = critical
health'; a badge's role icons are in the ink for the same reason. A player
with a row in the fight table is a role shape filled with the pane's text
ink, holding the row's number in the Base colour (16.1:1 light, 11.4:1
dark): a tank's shield, their icon's own, a healer's cross, its arms broader
than their icon's, and a circle for damage, since a sword holds no number
(#556; the first two were a square and a diamond, which had to be learned).
The number font is the application
font at 0.78, bold, in a radius of scaled_px(8): '12' needs 5.9 to 6.5 px at 100% text
and 12.2 to 14.1 px at 200%, and the radius is 8 and 16 px there. Health
is the length of a ring arc clockwise from 12 o'clock, in the death
recap's four health steps, over a decorative 13% track: the steps' closest
pair under deuteranopia is CIEDE2000 2.2 (light), so the length carries the
value and the colour only repeats it. Shield is an outer arc in the
recap's shield colour, capped at a full turn of the maximum health, 3 px
wide and a pixel clear of the health's ring (shield_ring). At 2 px and
touching the ring, as it was until #556, it read as the ring's own edge; of
2, 2.5 and 3 px drawn side by side at their true size in both themes, 3 px is
the one seen as an arc of its own. The selection's ring runs a pixel clear of
it (select_ring): where it was, 9 px past the body, it took a third of the
arc at 100% text. The nose shows facing in text ink at 75%
(7.1:1), the heading taken modulo 2π with the facing vector (-sin h, -cos h), y down; it is facing, not travel
(the survey: players face their travel in under half their moving steps).
It ends where the arc does, and on the arc, as it is for 45% of the players on
their own who have a shield, it was a patch of 2.3:1 on the blue (dark 1.5:1);
so there it has a clear rim (NOSE_RIM_PX), and stands out a fifth more for it
(609 of them in four fights, the median of their strongest pixels' CIELAB
difference: 46 against 39, dark 36 against 29).

What is round the players on their own is painted first, for all of them, and
their bodies after that, each with a clear pixel round it that ends at the
player's own ring of health (paintEvent, draw_body). Painted one whole mark
after another, the arc of one lay on the number of the next.
How many of the players on their own had more than that share covered, over
four fights, a moment each second: 12,273 seen from above, and in brackets
10,744 in the isometric view (2026-12-29; 'one by one': whole marks, with the
wider arc):

```
    ================================  ===========  ===========  ===========
    covered                           before #556  one by one   rings first
    ================================  ===========  ===========  ===========
    over half of the number           112  (98)    151 (138)      6   (0)
    over a quarter of the health      206 (199)    280 (235)    658 (664)
    over a quarter of the shield      218 (149)    239 (165)    484 (375)
    ================================  ===========  ===========  ===========
```

The number is what says who a player is, and a ring with a quarter of it
hidden still has its colour and, most often, its end.

Gaps in the log are marked, never faded. With text ink at 45% a number
on the body reads 3.36:1 (light) and a 30% body 2.12:1, under the app's
4.5:1 and 3:1 floors, so: a unit whose last state is over STALE_MS old is
hollow with a dashed outline; over LOST_MS, hollow and dotted with its
number in muted ink (6.05:1 and 5.22:1); dead, it is hollow in muted ink
with a cross in the recap's damage red, a player's behind their shape
(DEAD_CROSS), and its number stays in full ink. A tank's shield and a
healer's cross have a thin whole outline in both steps, in the ink and then
in the muted ink: dashed or dotted, at this size, each fell apart into loose
strokes. In a badge an icon is hollow the same way, and a dead player's is
grey over the red cross. Dead is health 0 (the rule the engine counts deaths
by since #221), and for a player also a death the fight counts, from its
moment until their health next rises (still_dead): the log can write a dead
player's health above 0. A regeneration tick written in the death's own
millisecond after the DIED line kept one player at 631 health for the 17 s
they lay dead, and a mechanic's DIED line carries the health before the
kill; over 1,585 deaths in 9 trial splits, 7 were not at 0 at their own
moment, the moment a death's Positions link opens at. Gaps over
0.5 s are 0.5 to 15.9% of a fight, by log (the study), hence the two
steps. A unit's age counts from the last line that wrote it (the
reader's seen), not from when its state began: the log writes a unit
standing still again and again unchanged (state_age has the measures),
and the table says 'last seen 6 s ago'. Adds keep their own
clock: an add's last line is not its death
(62% of an add's life lies in gaps over 1 s), so a hostile unit is drawn
while its last state is under FORGET_MS old, as a cross for DEAD_ADD_MS
after a state at health 0, then not at all.

The portals (#568). Players in a boss's portal fight in a second world on the
same ground, and the log writes their places among the others' (portals has
which and how it is known). A unit inside stands in a violet pool with a rim,
under its whole mark (draw_pool); a badge of players inside has the rim for its
outline, and no badge holds players of both worlds, who cannot reach each
other. Where the marks of one inside and one outside would lie on each other,
the one inside has a badge alone, so that neither number is hidden: in 1 to 5%
of the time players were inside, over 38 pulls in Cloudrest and 15 in Sunspire,
up to 9% at 200% text. An enemy inside has the pool too. The pool adds to a
mark and takes nothing from it: dashed, dotted, hollow and crossed each mean
something here already and are as they were, on the pool. Three looks were
drawn over a real Z'Maja pull in both themes and both views. The mark in violet
instead of the ink said it by colour alone; the mark faded had its number under
the contrast the gaps in the log are not faded for, below. The pool is a shape
as well as a colour. On it the least contrast is that of the health's last step
in the dark theme, 3.1:1, and the muted ink of a dotted outline has 3.5:1; the
numbers of a mark are on its body. Those of a badge are on its ground, which
stays the surface's for that: on the pool's a greyed one had 3.5:1. The rim is
7.0:1 and 5.8:1 on the surface.

Taleria's Deluge (#605). Where a player exploded with it a circle lies on the
ground for BLAST_MS, as wide as the explosion reached (deluge), with who it was
and how many it hit and killed. The hits themselves are over in a millisecond,
which a replay at speed never stops at. The circle is under all that moves, in a
blue tint a little see-through, and goes out over its last BLAST_OUT_MS. An
addon's marker lies on the tint: under it a white one had about 3:1 left of
9:1 and more. The rim lies over the marker. None is
drawn when it is not certain who it was. Where circles lie on each other the
ground is tinted once. The tint is not the rim's blue: the floor of Taleria's
room is a mid tone that marks have 3.6:1 on (positions_room), and that blue, at
0.2 to 0.3, left the health's ring 2.5:1. Every mark has 3:1 on the tint's own
blue, so it has that on any mix of it with a floor it has 3:1 on, and the tint
can be twice as strong. The rim is 5.7:1 and 6.2:1 on the surface, and it and
the words tell the circle from the water in that room, which is blue too.

The colours. Ink and muted are the fight pane's (fight_render._theme);
health, shield and damage the death recap's (death_render._THEMES), all
pinned by test_palette. New here, keyed {False: light, True: dark} and
measured on the windows11 Base (#ffffff, #2d2d2d): the hostile red of the
adds, 6.65:1 and 4.70:1, the boss's, 10.30:1 and 6.03:1, and the portal's
violet, 7.04:1 and 5.82:1, nearer magenta than the trails' own violet. The
canvas reads light or dark from its palette's background at paint, as the
timeline strip does, so a theme switch needs only a repaint.

The scrub bar is a QSlider so a screen reader meets a slider with a value
(whole seconds into the fight); Qt gives a QAbstractSlider subclass no
value text at all, and a value text of '1:50.0' would need an accessible
interface made in Python, which crashed at exit in the GUI survey, so the
moment in words is its description. It takes the focus with a mark of its
own: Qt's focus frame (PE_FrameFocusRect) draws a 6,000 px tint over a
100x60 rect in the Fusion style.

### src/gui/positions_trails.py

*[src/gui/positions_trails.py:1](../src/gui/positions_trails.py#L1)*

Trails and the following view of the positions canvas (issues #246 and
#241): a line through the places a unit has been, and, in a fight that
moves across its map, a view that follows the group. No widget here: the
canvas (positions_canvas) draws what this module works out, and the window
(positions_window) holds one TrailSet and one FollowView per fight read.

Design: whose trail, and how it looks. Decided for #246 from prototype
pictures drawn on the real window over a veteran Lucent Citadel split, a
UX review of them that had not seen the prototype's intent, and measures.
One unit's trail at a time, the selected one's, reads clearly in every
picture: twelve tangle on a short fight and make a hairball over a whole
one. So the trail is the selected unit's by default, last 10 s, on when
the window opens (a Deaths link selects the player who died, and the line
answers where they came from); Every player adds a thinner one for each
numbered player. One side alone (#465): Friendly trails only is Every
player's with no enemy's, Enemy trails only every boss's and add's on the
picture with no friend's. Only is meant: a unit of the other side has no
trail though it is selected or ticked, and keeps its name and its tick's
colour. A boss's trail is as wide as the selected unit's and an add's as thin
as Every player's, both in the muted ink, so a pull's adds do not hide the
boss's way. Over 121 boss fights of nine trials a 10 s trail left the
marker's footprint (radius, ring and selection gap at the fitted scale) in
about 85% of player-seconds, 60 to 99% by fight, and a 30 s one in about
95%; 5 s drew next to nothing at four of five moments tried, so the
lengths are 10 s, 30 s and the whole fight so far.

Age is a taper, never a fade. Text ink reaches the canvas's 3:1 floor for
graphics only at 48% opacity on the light theme (39% on the dark), so a
trail fading from 55% to 5% left its oldest 86% under the floor, the "where
from" end among it, and trails crossing each other added up to black
bundles whatever their age. A trail is drawn opaque, in text ink for the
selected unit (16.1:1 light, 11.4:1 dark) and in the muted ink for Every
player's (6.05:1 and 5.22:1), widest at the mark and narrowing to its
oldest end in TAPER_BANDS steps of its length (the whole fight so far
tapers over its last TAPER_WHOLE_MS, older parts at the thinnest width).
Colour never says whose it is: the role hexes are the health, shield and
damage hexes (positions_canvas).

The log's stairs. The places are fractions of the map with four decimals,
but over six boss fights 61 to 70% of the logged moves changed one axis
only, in steps of 0.0005 of the map, for the logging player as much as
for anyone: drawn raw, a diagonal walk is a staircase (about 6.5 px a step
at Cavot Agnan's fit). A run of plain moves is drawn through the midpoints
of its consecutive places, its first and last places kept: the line strays
at most half a step from where the log put the unit, and the stairs become
the walk.

Gaps and jumps, never a break. A segment is solid when the unit's next
place came within GAP_DASHED_MS of the last line that wrote the one before
(the reader's seen: a unit standing still is written again and again);
dashed after that, dotted after GAP_DOTTED_MS, the canvas's own stale and
lost steps (STALE_MS, LOST_MS), so a trail and a mark say a gap the same
way, and both are straight lines, not the way they went. Over the 121
fights dashed stretches were under 2% of a trail's length in most, 16 to
24% in some Dreadsail Reef and Halls of Fabrication pulls, dotted up to
32% (a Spiral Descender pull). A jump is dotted too: a portal, a teleport
or a pull moved players 9 to 580 times the fight's 99th-percentile step
within a second (Lucent Citadel's portals, Shaper of Flesh, Kazpian,
Chimera, Z'Maja, Falgravn, Nahviintaas), while ordinary movement never
passed 7.4 times it, so a step over JUMP_FACTOR times the 99th percentile
of the players' steps in the fight is drawn dotted, straight from where
they were to where they appeared. A trail breaks only where the log gives
no line to draw: a new map frame (places of two maps are never joined) and
a place off the map (fight_reread.on_map). A dead unit lies still, so its
trail shrinks to its corpse as the moment moves on and grows again after a
revive; nothing is frozen. Playback's glide (positions_canvas.glide_state)
is left as #232 made it.

Drawing it fast enough to play. Drawn as one line per logged step, every
player's whole-fight trail took 490 to 870 ms to paint on Xoryn (712 s,
82,771 states), against playback's FRAME_MS of 33. So each unit's points
are worked out once per fight read (Trail, built on first use and kept),
cut into chunks of at most CHUNK_MS of one map frame, each with its paths
by style in map coordinates and its bounds; a paint takes the chunks that
overlap the trail's span and the view, adds each whole chunk's paths to
the path of its taper band, builds only the two part chunks at the ends
from their points, and strokes each band once with a cosmetic pen through
the view's transform. Measured as built, every frame of a fight at 5x
through the window's own draw and the canvas's paint, offscreen (the
frame's median, then its 99th percentile): on Xoryn (712 s, the view
following) at 100% text 6.1 ms (9.5) with no trail, 6.9 (10.1) with the
default, 9.9 (14.7) for every player's 30 s and 10.7 (16.3) for every
player's whole fight; at 200% text and device pixel ratio 2, 6.8 (11.4),
7.6 (12.5), 11.6 (24.1) and 15.7 (48.1); on Lord Falgravn (284 s, Kyne's
Aegis) there 5.2 (8.2), 5.6 (9.5), 10.1 (23.2) and 16.0 (37.7). So the
default costs under a millisecond, and only every player's whole fight at
200% on a ratio-2 screen passes playback's FRAME_MS of 33 in its slowest
frames, where a frame late only skips (positions_window). One side alone
(#465), on a 498 s Lord Falgravn pull with up to 15 adds drawn, at 200% text
and ratio 2 on a busy machine: every enemy's 10 s 12.0 (18.3) and whole fight
13.5 (20.7), every player's 13.7 (18.0) and 33.1 (65.1), and Friendly trails
only as every player's. A FollowView is
built in 12 to 32 ms when a fight's states come.

The view that follows (#241). Over the same 121 fights the box fitted to
the whole fight is already tight in most: a box fitted round the moment
(the living players' and bosses' places in the FOLLOW_WINDOW_MS either
side) would zoom 1.0 to 1.3 times at the median. A few fights cross their
room and are drawn in a corner: Xoryn 9.3 times (5 to 26), Overfiend
Kazpian 3.7, Archcustodian 3.5, Shaper of Flesh 2.2 to 2.5, Kagouti
Fabricant 1.9 to 2.2, Yolnahkriin 1.7. Decided: in a map frame where the
moment's box is at least FOLLOW_GAIN times tighter at the median, the view
follows the group, its box eased over EASE_MS either side so it glides
rather than jumps; elsewhere the box holds still as before. Moving the
view is not motion of its own: it moves only as the moment does, which
only the reader moves (the guide's Motion note holds), and the faint grid
moves with it, so a pan is seen as one. A box round the moment is fitted
as the whole fight's is (positions_canvas.box_of) to the places sampled
once a second, so a lone unit far off is pinned to the edge, not followed.
The isometric view follows alike: box_of gives the same places' bounds
along the tilted screen's two axes with the box (positions_tilt.Fit), and
those are eased and stepped between two seconds as the box is, edge by
edge. Whether a frame is followed is asked of the boxes alone, one answer
for both views, and the boxes are to the last digit what they were before
the bounds rode with them.

### src/gui/positions_ticks.py

*[src/gui/positions_ticks.py:1](../src/gui/positions_ticks.py#L1)*

The ticked units of the positions window (issue #302): the players, bosses
and adds the reader follows, each drawn with its trail in a colour of its
own and its name beside its mark, paused or played.

Design: A tick is kept by name, not by unit: a player's as the fight names
them, a boss's or an add's name. A unit's id is the fight's own, and the
ticks are saved in the settings and last from one start of the app to the
next (decided for #302), so the two tanks ticked on one pull are ticked on
the next, and a boss the game removes and adds again (Z'Maja between her
phases, three units in one pull) stays ticked through all of them. The
cost is that every add of a ticked name is ticked: tick one Reef Guardian
and each of them has a trail. A boss and an add share the one kind of
name, so a ticked boss's add of the same name is ticked with it (Lord
Falgravn is both in his fight). A player the log gives no name (the engine's
'anon') and a unit with no name cannot be ticked: the name would tick
others too.

An anonymous group member with a letter (anon_names, issue #308) can be:
anon-a is one player. The letter is theirs for the logging session only,
so the tick is kept with the session's stamp, follows them through its
zones and fights, and is never written to the settings, where it would
tick whoever is anon-a another night (decided for #308). It lasts the app
run. A fight listed while they were the session's only anonymous member
names them 'anon', and there they have no checkbox.

Which units. Players and bosses, the rows the table has; and any add the
reader picks on the picture, which has a row while it is selected and
keeps it once ticked. The log marks a boss and nothing between a boss and
an add, so no rule here guesses what a miniboss is (decided for #302).
Pets, companions and the units the log never announced are not ticked.

Colours. Each ticked name in a fight takes a slot, and a slot a hue of the
DPS graph's set (gui.dps_graph: eight hues, or Settings' colour-blind
seven), so the picture and the graph speak one palette. A name keeps its
slot for the app run where it can: unticking one leaves the others'
colours alone, and the next tick takes the lowest slot free among the
names in the fight shown. Two names that meet in a later fight with the
same slot are told apart again, the earlier tick keeping its own.

A second stroke, never dashes. The DPS graph tells lines of one hue apart
by their dashes. A trail's dashes and dots already say that the log said
nothing of the unit for a while (#246), so here the second stroke is a
double line, the trail drawn again down its middle in the canvas's own
colour: past the hues a slot repeats its hue doubled, and with the
colour-blind set every second slot is doubled, so two neighbours differ in
shape as well as hue (seven hues and two strokes: no two of the first 14
alike). Hue is never the only cue: each ticked unit's name stands beside
its mark, where its trail ends, with a bar of the trail's colour, and its
row's picture in the table has it. That matters for the default set: as
lines on the canvas three of its hues are under 3:1 in the light theme
(amber 2.2, pink 2.7, teal 2.8 on white) and one in the dark (green 2.8),
as they are on the graph; the colour-blind set's are all 3:1 or more. A
trail keeps that on a grey map, where it lies on an edge of the bare
surface (positions_canvas.EDGE_PX).

It holds no Qt object but the colours it hands out, and no reference to
the window.

### src/gui/positions_shade.py

*[src/gui/positions_shade.py:1](../src/gui/positions_shade.py#L1)*

The ground under the marks of the positions canvas, and under the small map's
walls: the game's map of the place in flat grey (issue #438).

Design: The room, barely there. The walls (positions_walls) say where the room
ends, and nothing of what is in it. Under them goes the game's own picture of
the map with its colours, its paper and its fine grain taken away
(scripts/map_tracer/shade.py): platforms, steps, paths, water, and the rock
round a floor, which says on which side of a wall the room is.

It is drawn in every fight on a map that has one, whatever the walls' rule
says, and stretched over the map's own square, so a place in the log is the
same place on it. A view closer than the picture's detail shows soft patches,
or one tone: a boss's room can be 30 pixels wide in the game's own map.

It must not be read for a mark, so it is grey and has little room. Every tone
lies between two ends (ENDS), shares of the theme's ink in its surface, with
bare paper near the surface itself. The ends are where the canvas's muted text
still has 4.5:1 on them and every mark and ring 3:1. In the light theme the
darkest tone is #e0e0e0, in the dark theme the lightest is #363636. The colours
of ticked trails, the DPS graph's, have less to spare: the colour-blind set is
just over 3:1 on the bare surface, and on the paper of the light theme it would
be at 2.7. So on a grey map those trails lie on a thin edge of the bare surface
(positions_canvas.EDGE_PX) and stand against what they were chosen for. The
canvas outside the map has the paper's tone, so the map has no frame.

Where the system asks for high contrast there is no grey map, as there is no
other picture of the app's (instance_art.high_contrast). The walls are then
drawn by the bare grid's rule.

The last few pictures read are kept, each coloured once for a theme, and only
the part in view is stretched. Reading one takes 1.3 ms and colouring it 0.5 ms.
A repaint of the canvas takes 0.3 ms longer with it, and 3 ms at 1407 x 1123 and
device pixel ratio 2.

In the isometric view (positions_tilt) the map's square is a diamond. The
coloured picture is turned into it once for a theme and kept, at TILT_SHARP of
its pixels to one of the map's, on the paper's tone; a paint stretches the part
in view of that upright picture, as the flat view does with its own. Turned at
every paint instead, the repaint took twice as long (positions_tilt has the
figures). Only the TILTED_KEPT maps drawn last keep a tilted picture.

### src/gui/positions_room.py

*[src/gui/positions_room.py:1](../src/gui/positions_room.py#L1)*

The ground of a boss's room as the game's 3D models have it (issue #562): under
the marks of the positions canvas in place of the grey map (positions_shade),
in a fight whose room has a picture (map_rooms).

Design: The room itself, quiet where the fight is. On the map of a whole trial
a boss's room is some 30 pixels wide, and the walls traced from it say little
more than that there is a room. The game's models have its true shape: the
edge of the floor, the rocks and pillars on it, and the cliffs, walls and
columns round it. scripts/extract_boss_rooms.py draws them once from above and
once in the isometric view's tilt, and says how.

The rooms have the game's textures. The first pictures had none, one grey for
all. Of four levels tried in Sunspire's rooms, from the textures' grain alone
to the game's own colours, Chris took the third (2026-12-30): most of the
colours, on a floor kept dark or pale. The game's own floors go from Lokkestiiz'
snow to the black stone of Lucent Citadel, and no mark could be read on all of
them. So a picture says how bright each point is in medians of its own room's
floor, or of the stone about it, and the median, the contrast and the ends are
the theme's (TONES). In the approved pictures the lightest of the dark theme's
floors went to 105: there an enemy's red had 2.2:1 on the snow. The ends are
set where every mark still has 3:1 (73 dark, 198 light), and what is brighter
bends towards them. Beside the approved pictures one sees it on the snow alone,
which has less white in it. No word lies on the ground itself: names have a
plate, and numbers their mark's body.

Those ends are greys, and the game's own colours go past them: a strong red
or orange of the same brightness has less light on the pale floor, where the
red is at its limit, and more on the dark one. The hardest mark had less than
2.85:1 on 18% of Bahsei's floor in the dark theme, on 8% of the Shaper's in the
light one, and on more than 1% of seven more rooms' (#630). So the floor's
green has a least value in the light theme, and its red and green a greatest
in the dark one (BOUNDS), and what is past it is mixed with white or black
until it is there. That keeps a point's hue: with its green alone raised, the
blood on the Shaper's floor was sand. No room has more than 1% of its floor
under 2.85:1 since. Over all the rooms it changes some 0.4% of the points, and
at most a fifth of a floor, Bahsei's in the dark theme.

The stone round the floor has more light and shade, because hardly anyone
stands there: on the lightest of it a mark has as little as 1.2:1.

A picture is four parts under each other, all of one size: how bright each
point is, its colour without the brightness, how much of it is toned as the
floor, and how solid it is, 0 where there is nothing (picture.coded). The
themes are put on here with tables and Qt's own compositing: the app has no
numpy. So one file serves both. The 72 rooms that had grey pictures are 1.3
times the size of those; baked for each theme they would be more than twice.

A fight in several rooms at once has them all, each where it lies on the map,
and nothing between them. A room of several floors on one map (map_rooms says
how the floor is told) is a picture a floor. Rooms.at gives the moment's, so
stepping back shows the floor the group was on then.

The way to Xoryn is sixteen pictures that overlap, all in view when the whole
of it is. At their full size they are 150 to 190 MB in colour, for a fitted
view that draws each 60 to 310 pixels wide. So a picture is kept at the size it
is drawn at, or up to twice that (_size), and what is kept has a limit (KEPT).
Only a zoom past the next size, or a part of the way not seen before, reads a
file again.

The lines of the walls (positions_walls) are left out where a room is drawn:
they come from the coarse map and would run beside the edges they stand for.
The small map keeps the grey map, since it shows the whole place.

### src/gui/positions_walls.py

*[src/gui/positions_walls.py:1](../src/gui/positions_walls.py#L1)*

The walls of the room under the marks of the positions canvas (issue #418;
the study is #386): the rule for when they are drawn, and how.

Design: Walls only where they help. The lines are the walls of the game's
own map (map_outlines), in shares of the map as the log's places are, so a
mark stands against them where the player stood. They are coarse: a boss's
room can be 30 pixels wide on the art they were traced from. The study's
first version drew every line it had, and two judges (AI agents) found
something misleading in about half of 21 new fights' pictures. So:

1. On the bare grid the walls are drawn only where they surround the fight
   (drawn): seen from the middle of the view they lie in at least WAYS_LEAST
   of WAYS directions, and they are not a tangle, all together at most TANGLE
   times the view's width. The view is the square on the fitted box's longer
   side, not the part of the map the canvas shows, which changes with the
   window. With this rule the judges found one misleading picture in the 21.
   Half the directions is also what one long wall close by the middle takes
   up: 36 of the 1,122 views with walls have seven or eight directions in a
   row without one. Seven of those were looked at. They show a fight beside
   the wall of a wide room, and none misleads.
   On a grey map (positions_shade, #438) only a tangle is left out. What
   misled was a line with nothing to say which side of it is the room, and
   there the ground says it. Of the 3,143 views of the boss fights of 20 s or
   more in the maintainer's logs 3,133 are on one. Walls are in view and
   drawn in 63% of them, where the first rule alone drew them in 36%.
2. They move no mark, label or badge. Nothing keeps off a wall.
3. They keep GAP_PX off every mark, from its outer edge, its ring, shield
   arc and nose with it (PositionsCanvas.wall_gaps). The gap grows with the
   text size as the marks do. Only the walls are left out there: the grid
   goes on.

Decided once. The rule is asked of a view, and the view moves: the reader
zooms, and in a fight that crosses its room it follows the group. Asked at
every view, walls would blink. So it is asked once for each fight and map, of
the fitted box of the whole fight, also where the view follows. There a moment
may then have part of a wall in view, or none. These figures are the first
rule's, from before the grey maps: in 69 of the logs the view followed in 90 of
1,159 views, the walls were drawn in 53 of those, and there the rule did not
hold for 39% of the seconds. The other way tried, two thirds of the fight's own
views, drew 21 of the 90. It left out the Assembly General's hall, and Xoryn's
had walls in one pull and none in the next. The canvas's
description says that walls are drawn only when one is in view (in_view).

How they are drawn. Right after the grid, under all the marks, in one
neutral line of LINE_PX, on a scaled display too: the ink blended into the
surface, more of it in the dark theme, where the judges asked for stronger
lines. The study's line, 1.5 pixels at 45%, looked the same as a trail in the
dark theme. This one is wider than most of a trail and fainter than it. It is blended and not see-through,
so two pieces of a wall that meet do not make a darker dot. The gaps are made
by painting the ground and the grid again over the marks' places. On the
study's heaviest fights all this adds 1.3 to 1.6 ms to a frame of playback of
4 to 9 ms, and 2 to 3.5 ms to a repaint at 1407 x 1123 and device pixel ratio 2.
In the isometric view (positions_tilt) the walls lie on the tilted ground, in a
line as wide as seen from above, and the gaps are made the other way: the
walls' own stroke is cut to the canvas less the gaps, since the grid's slanted
lines painted again under the gaps took 13 ms.

Zoomed in, the art's coarse steps turn angular. Once the map is drawn over
ROUNDED_FROM pixels wide, 3 times its art's 768, the corners are cut twice
(Chaikin) and turns of over SHARP kept as they are. Where the view follows the
group its scale goes up and down past that as the fight plays, and the lines
would jump by a pixel or two each time, so there they are always rounded. A
wall is cut into pieces of PIECE points, so that those out of sight are left
out, and each piece is made into a path once and kept for the fight, rounded or
not.

### src/gui/positions_map.py

*[src/gui/positions_map.py:1](../src/gui/positions_map.py#L1)*

The small map under the positions window's table (issue #417; the study is
#386): the walls of the whole place the fight was in, with a rectangle where
the picture beside it looks.

Design: Where in the dungeon it was. The canvas shows where everyone stood in
the room, and not where in the place that is. The lines are the walls
of the game's own map of it (map_outlines), by the texture path its
MAP_CHANGED line names and never by the map's name: every map of Sanity's
Edge and of Dreadsail Reef has the zone's. They are in shares of the map, as
the log's places are, so nothing is converted. The walls are drawn in
one thin neutral line, on the map's grey picture where it has one
(positions_shade, #438). Pieces smaller than CRUMB of the map are left out,
which at this size read as dirt.

What it shows is decided once for each fight and map (place_of), so that
nothing of it but the rectangle moves while the fight plays: the place's
walls and the fitted view together, with a little room round them. Where the
fitted view is over WORTH of that, there is no small map, which would only
repeat the picture. In a fight whose view follows the group
(positions_trails.FollowView) the group's usual view is compared, not the
whole fight's area: those are the fights it helps most. Of the 3,143 views of the
2,988 boss fights of 20 s or more in the maintainer's logs (a fight has one
for each map), 90% have a small map by this rule, with no view taken to
follow.

The rectangle is the part of the map the canvas shows, its margins with it:
zooming, panning and the view that follows the group move it. It is never
smaller than MARK_LEAST_PX, or it could not be found on a large map (the
study's had 10 px and one judge asked for 12), and is cut at the picture's
edge, where it stays when the reader drags past it. Its violet is no mark's
colour on the canvas: 5.7:1 on the light surface and 6.5:1 on the dark one.
With seven units ticked, the seventh's trail and name there have a violet near
it (CIEDE2000 6.4 in the light theme, 11.2 in the dark). Those are lines on the
canvas, and this is a filled rectangle on another picture.

The small map itself is always seen from above, north up. In the canvas's
isometric view (positions_tilt) the part of the map the canvas shows is a
rectangle turned half a right angle, and that slanted shape is the mark
(set_view's quad, shape): the upright rectangle round it holds places the
canvas does not show, half its area at the least. It keeps
the rectangle's rules: spread from its middle to MARK_LEAST_PX, and cut at the
picture's edge. Where the reader drags past the edge and the cut leaves less
than MARK_LEAST_PX either way, the mark is a square of MARK_LEAST_PX that
stays at the edge, at the point nearest to the slanted area. The upright
rectangle of the area's bounds was drawn there first, and marked much more
than the canvas showed: 959 px2 on a small map of 200 px where 84 px2 were in
view, one drag after the slanted shape had marked 157, and 584 px2 with
nothing in view.

Where it goes (TableSide). Under the table, not in a corner of the canvas:
on 8 of the study's 38 fights no corner stayed free of marks. Since the
panel of the selected player's hits came under the table (#446), the
table is as high as its players' and bosses' rows and the panel has the
rest, and the small map stands in the panel's bottom right corner, square,
up to MOST_PX, where the panel keeps the width of its columns: the panel
goes first, and there is no small map when the room left is under
LEAST_PX. At the default size and 100% text both fit (positions_window
has the measures); at 150% the panel takes the width. The table keeps
TABLE_LEAST_ROWS and the panel PANEL_LEAST_LINES before either scrolls,
the mock-up's six. An add has a row only while it is selected or ticked,
and a ticked add's comes and goes as the fight plays, so the table's
height is worked out from the other rows, with SPARE_ROWS kept for the
first such add and the height of the sideways scroll bar always: what does
not fit scrolls, and the small map stays where it is. The boss bars above
take a line for each boss unit there at the moment, so the room of the
lines this fight may still bring is kept too (keep): when a second Reef
Guardian comes, the panel gives way, and the small map, at the bottom,
does not move. The three are placed by hand and not by a layout, because
a layout would add the small map's height to the window's least height.
Before the panel, the small map was under the table, in the room its rows
left.

Playback repaints the canvas 30 times a second, and usually only the
rectangle moves, if anything. So the lines are drawn once, into an image
kept for the size, the screen and the colours, and the widget is repainted
only when the rectangle has moved by MOVED_PX. A frame then takes 0.04 ms
more, and 0.2 ms when it paints (1.6 ms at 791 x 320 px and device pixel
ratio 2), measured on Xoryn, whose view moves. The first moment on a map
reads its walls: 1 ms at the median, 2.4 at most over 190 maps.

To a screen reader it has a name and a description: the map's name from the
log, and that the rectangle marks the fight. It takes no focus and no click.

### src/gui/positions_tilt.py

*[src/gui/positions_tilt.py:1](../src/gui/positions_tilt.py#L1)*

The isometric view of the positions canvas: how a place on the map becomes a
place on the screen, flat or tilted. No Qt here: the canvas
(positions_canvas), the grey map (positions_shade), the walls
(positions_walls) and the small map (positions_map) draw with what this module
works out.

Design: The ground tilted, everything on it upright. A player's icon at 2 to 4
times its size (positions_canvas.ICON_SIZES) is up to 64 px wide at 100% text,
and a group stands close: seen from above, the icons cover each other and the
room. Show's Isometric view turns the ground and leaves what stands on it
upright, as the game's own camera does, so that an icon stands above the mark
at its player's feet and the icons of a group lie behind one another, not on
top of one another. It is off until the reader asks for it, and with it off
every figure here is the flat view's own, to the last digit (the tests hold the
flat arithmetic against the old lines).

The projection is the classic 2:1 isometric one: the map turned 45 degrees,
north to the upper right, and then half as high. A place p, in shares of the
map, is drawn at offset + LINEAR x (scale x p), with LINEAR = ((c, -c),
(c/2, c/2)) and c = cos 45 degrees: east goes down and right, south down and
left, north up and right, west up and left. It is one fixed matrix. The zoom,
a drag and the view that follows the group change the scale and the offset
alone, so a direction on the map is the same direction on the screen at every
moment, and the reader's north does not turn. The log has no height, so
nothing is raised: only the ground is tilted. A step along the map's axes is
0.79 as long on the screen as in the flat view at the same scale, and a square
of the map is a diamond twice as wide as it is high.

On the ground, through the projection: the grey map, the grid, the walls and
the trails. Upright, with only the place they stand on projected: the marks,
the piles' badges, the names, the icons and the arrow of a unit pinned to the
edge. A mark is as large and as round as in the flat view, since
its number is the key to the table. A heading (a mark's nose, an add's point,
the wall's gap for a nose) is turned with the ground and made one long again
(turned): a nose pointing north points up and right.

Far to near. With no height, what stands lower on the screen is nearer. The
kinds keep their order (positions_canvas._DRAW_ORDER: a ticked boss stays
under the players who stand on it), and within the canvas's own rules for a
kind the marks are drawn from the top of the screen down. The icons too, and a
click walks them from the nearest back, so the icon drawn on top is the one a
click finds.

Icons see-through, over the trails, and one for everyone. In this view every
drawn player with a number and an icon has the icon, the players inside a pile
as well, each above their own place: a pile's badge is where the group stands,
and its icons say who is in it. The icons are painted at positions_canvas.ICON_OPACITY of their
strength, so the icon behind another and the ground under both show through;
the selected player's is painted last, in full. Marks, numbers and names are
never faded (positions_canvas: a number on a body at 45% read 3.36:1). The
painter's opacity round each drawImage costs next to nothing: twelve icons of
64 px took 0.33 ms opaque and 0.38 ms see-through.

The trails lie on the ground and the icons stand on it, so here the trails are
painted first and the icons over them (seen from above the icons are painted
first, as they were before there was this view). The other way round the
trails took the icons away: with every player's trail drawn, a mean 31% of an
icon's square was under a trail at 2 times the size and 27% at 4 times for
the whole fight's trails, and up to 99% of one; 11% and 9% for the last 30 s,
and 5% and 4% for the last 10 s (three boss fights of a real Sunspire log, a
moment a second as played, 5,719 icons, the canvas 627 x 711). Under an icon a
trail shows at the 30% the icon lets through, and not at all under the
selected player's. It is the same paint in another order and costs nothing.

No icon moves for a badge: the badge moves. A badge is drawn over the icons,
and at its players' mean place it stood among them, so it covered the foot of
some of their icons, and most of each when twelve players stood on one spot.
Lifting every icon that a badge touched onto the top of that badge was tried
and taken out. Measured on three boss fights of a real Sunspire log (12
players, seven with icons, the canvas 545 x 631, a minute of each in 50 ms
steps, the icons at 1, 2 and 4 times): with the lift, the icon of a player
standing alone was on another group's badge, away from their own mark, in 28
to 55% of the moments, and an icon leapt over 20 px further than its mark moved
269 to 439 times a minute, as badges formed, broke up and changed side. It
also set a pile's icons at one height, on one another: from the highest to the
lowest of a pile's icons was a median 0 to 5 px. With every icon over its own
place there is no such leap, a lone icon was on another's badge in 0 to 4% of
the moments, and a pile's icons span a median 6 to 16 px. What that left to
the badge at its players' place: a mean 10 to 53% of a piled player's icon
under one, by the fight and the size, and 0 to 31% of those icons wholly under
one (none at 4 times). And to the crowd: 6 to 8%, 13 to 25% and 25 to 44% of
the icons at 1, 2 and 4 times over three quarters covered by nearer icons
(with the lift 9 to 13%, 18 to 29% and 33 to 51%); the crowd is as it was.

So the badge keeps off the icons, where that is near
(positions_canvas.layout). It hangs under its own players' icons: straight
down from their place until its top is a pixel under the foot of the lowest of
their icons (_under). An icon's foot is ICON_GAP_PX past the body over its
player's place, so a badge hung this far still holds its players' place, and
has no line to it, unless one of them stands a body's radius and that gap
lower on the screen than their middle (most badges have a line all the same,
in both views, for the marks they keep off: the figures are below). And where
a badge has to move aside, off a mark, a boss, another badge, a note or the
view's buttons, it is first sent where those alone send it, as it always was
and as strictly (_avoid). Then the players' icons are weighed (_avoid's
*soft*): among that spot and the spots beside a mark or an icon that lie at
most positions_canvas.BADGE_REACH_PX (40 px at 100% text) further from where
the badge hung, it takes the one that covers least of the marks, so never more
than that first spot, and of those the one with the least way to go and the
least icon under it, a whole icon under the badge counted as
BADGE_ICON_WAY_PX (85) pixels of way and a part of one by its share. So it
steps off an icon that is well into it where a short step does it, stays on
the corner of one, lies on an icon before it lies on a mark, and does not go
far for an icon: where clearing one is past its reach, it is drawn over it.
Seen from above, where a piled player has no icon, a badge is placed as it
always was, but for the whole pixels it stands on in both views (_put).

The reach is there for the leaps. The rule was first built without one, an
icon weighed by its square pixels (12 to a pixel of way), and a badge then
crossed the group to clear an icon, and back when the icons had moved a
little. Measured over the same three fights whole (16,314 moments 50 ms apart
as played, the canvas 627 x 711, the view fitted, the icons at 1, 2 and 4
times), a leap being a badge that went that much further in one step than its
players' place did. With the badge at its place and the view fitted by its
box's corners (both fits are below) a badge leapt over 100 px 13.3 times a
minute, over 150 px 1.2 times, and 225 px at the longest. With the view fitted
to the places and no rule for the icons: 14.3 times, 1.2 times and 210 px.
With that first rule, at the three sizes: over 100 px 14.8, 24.3 and 35.9
times a minute, over 150 px 1.0, 2.8 and 10.4 times, and 213, 296 and 296 px.
It grew with the icons because a larger icon weighed more; weighed by its
share an icon weighs the same at every size. So weighed, and with a reach of
16, 24, 32 and 40 px and with none, a badge leapt over 100 px 11.6, 12.5 and
10.8 times a minute at the three sizes (16 px); 13.2, 14.1 and 11.9 (24);
14.1, 16.0 and 14.1 (32); 15.7, 19.8 and 17.7 (40); 21.7, 23.9 and 24.6
(none). The reach is 40 px: set for the icons' sake, a choice with its price.
The price is the leaps, and a little more way and line (below). 24 px is the
furthest of the five at which a badge leaps over 100 px no more often than
with no rule for the icons at all, at each size; at 40 px it leaps so more
often at each, 15.7, 19.8 and 17.7 times a minute against 14.3, over 150 px
1.2, 1.0 and 1.9 times against 1.2, and 237, 197 and 189 px at the longest
against 210 (at 24 px 0.9, 0.6 and 1.2 times, and 186, 185 and 182 px). More
of them come in pairs, there and mostly back: of the leaps over 100 px in the
13.6 minutes 60, 82 and 81 followed another of the same badge within a second
(41, 43 and 39 at 24 px; 51 with no rule). What it buys is the icons: the squares of a
badge's own players under it, in squares a moment at the three sizes, were
0.24, 0.23 and 0.15 (16 px); 0.17, 0.17 and 0.12 (24); 0.14, 0.13 and 0.09
(32); 0.10, 0.08 and 0.06 (40); 0.03, 0.03 and 0.02 (none); and other players'
0.23, 0.31 and 0.29; 0.13, 0.24 and 0.25; 0.10, 0.16 and 0.20; 0.08, 0.10 and
0.17; 0.03, 0.05 and 0.09. The weight, 85 px, is what a whole icon at 2 times
weighed under the first rule (32 x 32 px at 12 to the pixel). It moves little
beside the reach: at 40, 85 and 170 px, with the reach of 40 px, a badge leapt
over 100 px 14.7, 17.1 and 15.4 times a minute at the three sizes; 15.7, 19.8
and 17.7; 16.0, 20.1 and 19.1; and other players' squares under badges were
0.09, 0.13 and 0.20; 0.08, 0.10 and 0.17; 0.08, 0.10 and 0.15.

What it gains, the same fights measured the same way, the icons at 2 and 4
times: the icons' squares under badges, counted in squares a moment. Of the
badge's own players: 0.68 and 0.55 with the badge at its place and the view
fitted by its box's corners, 0.48 and 0.33 with the badge there and the view
fitted to the places, and 0.08 and 0.06 now. Of other players: 0.61 and 0.55,
0.47 and 0.43, and 0.10 and 0.17 now (seen from above 0.21 and 0.18). In the
finished picture, pixel by pixel, with the fit and the badge's rule together:
a mean 0.23 and 0.19 of an icon's square was under a badge, a mark or a name,
and 0.071 and 0.065 is; the icon showed more strongly than any other on 0.61
and 0.51 of its square, and does on 0.755 and 0.619; and of the seven icons
4.0 and 3.0 a moment had 60% of their square to themselves, and 5.1 and 3.95
have. What is left is the crowd's own: 0.17 and 0.32 of an icon's square is
under another icon (0.16 and 0.30 before, and with a reach of 24 px: the icons
stand where they stood with that, and what a badge no longer covers of an icon
that lies under another is counted here).

What it costs is the badge's way from its players' place: a mean 36 px before
(32 seen from above, 33 with the fit and no rule for the icons), and 41 and 39
px now (38 and 37 with a reach of 24 px), at most 147 px before and 156 and
154 now; 73% of the badges did not hold their players' place before (70% seen
from above), and 73% and 71% now; the line of a moved badge crossed a mark in
5.1% of the badges before and does in 7.0% and 7.9% (5.8% and 6.3% with a
reach of 24 px). No badge is kept off the adds, as before: one lay on some of
an add's mark 6,206 and 6,422 times in the 16,314 moments (6,154 and 6,247
with a reach of 24 px). And the leaps over 20 px: a badge went that much further
than its players moved 104 times a minute before, 98 with the fit and no rule
for the icons, and 102 and 103 now (75 seen from above): the rule for the
icons is about 5 of them a minute. A number in a badge leapt so 877 times a
minute before, and 808 and 800 times now (530 seen from above). That fall is
the fit's, which leaves fewer players in a badge, and not the rule's: by
another count of the same leaps, with the fit in both, 802 times a minute with
no rule for the icons and 830 and 823 with it, and of those between a player's
own mark and a badge 249, and 261 and 254. A badge lay on a player's mark in
0.18% of the badges before, where the canvas had no room, and in 0.05% and
0.06% now (0.12% seen from above).

The three fights together hide what one of them does. A badge's leaps over 20
px a minute, before and now at 2 times: Lokkestiiz 104 and 97, Nahviintaas
104 and 93, and Yolnahkriin, where the group stands closest, 104 and 127. That
is the fit's doing and not the icons': with the fit and no rule for them 90,
88 and 128 (seen from above 85, 45 and 114). Over 100 px the rule for the
icons adds to each: Lokkestiiz 12.9 before and 21.1 now, Yolnahkriin 18.3 and
28.2, Nahviintaas 10.9 and 14.0 (with the fit and no rule 13.1, 22.3 and 10.7;
with a reach of 24 px 15.7, 21.7 and 8.5). And a number in a badge, over 20
px, before and now at 2 and 4 times: Lokkestiiz 970, and 831 and 837;
Yolnahkriin 994, and 1,110 and 1,088; Nahviintaas 737, and 621 and 610.

A moved badge's line and dot go under the marks. Seen from above each badge
paints its dashed line, and the dot at its players' place, with itself: over
the marks and over the badges before it. Here the groups stand closer on the
screen, and with the icons at 2 times one badge's dot lay where a number of
another badge is in 7.6% of Yolnahkriin's moments, and in 0.9% and 2.4% of
Lokkestiiz's and Nahviintaas's (seen from above 3.1%, 0.5% and 0.6%); its line
crossed one in 6.5%, 1.3% and 2.7% (3.1%, 1.1% and 0.4%), and the number of a
player drawn alone in 7.4%, 3.6% and 3.7% (5.3%, 4.1% and 1.7%). So in this
view every moved badge's line and dot are painted before the marks and the
badges (positions_canvas._paint_pile_line): they lie where they lay, and no
number is under one.

A badge's box is painted over them too, and painted there alone the tie was
lost under it. Pixel by pixel, a moment every 500 ms of the three fights,
1,715 moved badges at 2 times and 1,655 at 4: the line ran under another
badge's box in 13.5% and 14.0% of them, the dot was over half hidden in 13.1%
and 14.3%, and under 6 px of line and dot together could be seen in 89 and 93
of them, 5.2% and 5.6% (at 2 times 11 of Lokkestiiz's 550, 40 of Yolnahkriin's
519 and 38 of Nahviintaas's 646). A dot at the edge of another badge, its line
gone under that badge, read as that badge's own. So what reaches into a
badge's box is painted once more on the box, cut to it, before the box's own
players (positions_canvas._lines_across): the other badges' lines and
dots, and a badge's own dot where its players' place is a pixel or two outside
it. Now under 6 px of the tie is seen in 3 and 2 of the moved badges (0.17%
and 0.12%: at 2 times 1, 2 and none), the dot is over half hidden in 5.4% and
5.6%, and of the 1,416 lines of 6 px or more at 2 times under 6 px was seen of
119 and is of 13 (at 4 times of 9 of 1,323); 87% of such a line is seen at the
mean, 80% before. What stays hidden lies under a mark or the bar of its
health, which is the point. The second pass costs a mean 0.01 ms of a repaint:
0.04 ms in the fifth of the moments that have such a box (23 and 24 of 108, at
most 0.18 ms), and nothing in the others.

All of that is of the badge as it was until issue #556, 32 px high with one
row of players and 56 with two. With the role's icon over the number and the
line of the damage shield (positions_canvas has them) it is 40 and 72 px high,
and goes aside a little more. Over the same three fights, the old badge and
the new one counted in one way, the icons at 2 and 4 times: a badge leapt over
100 px 19.3 and 17.1 times a minute and does 22.4 and 21.3 times (seen from
above 9.3 and 12.5); its way from its players' place was a mean 40.7 and 39.3
px and is 45.4 and 44.7; badges covered 0.78% of the picture and cover 0.99%
(0.53% and 0.66%), and of a player's icon a mean 2.63 and 3.27% and now 2.59
and 3.49%. At 200% text, the icons at 4 times, 61.7 leaps a minute are 68.3.
Cells 18 px wide in the place of 20 leapt 19.1 and 19.5 times a minute; that
was not taken, for a shorter bar of health and icons nearer one another than
in the picture the maintainer chose.

The fit. Seen from above the view is fitted to a box: the middle 96% of the
players' and bosses' places over the fight along each of the map's two axes,
padded (positions_canvas.box_of). The box, the boxes of the view that follows
and the piles are worked out as before, in the map's own axes and in pixels,
and seen from above the view fitted to them is what it was, term for term
(fit). This
view was first fitted to the bounds of that box's four corners on the screen
(corner_bounds). That holds everything in the box and a good deal more: a box
upright on the map is a diamond on the screen, its far corners are places
nobody stands at, and a square box needs 1.41 times its side across. So the
group was drawn smaller here than seen from above, in the view whose icons
need the most room. Measured on three boss fights of a real Sunspire log (12
players, 16,314 moments 50 ms apart as played, the canvas 627 x 711, the view
fitted): the ground was drawn at 9,447 px to a map's side against 12,831 seen
from above, a player's nearest other player was a mean 22 px away against 42,
and 5.6 of the 12 players were in a pile's badge against 3.1.

It is now fitted to where the group stands along the screen's own two axes
(bounds_of): the same trimming, positions_canvas.FIT_LOW to FIT_HIGH, of the
places across the screen (x - y) and up and down it (x + y, drawn half as
high), padded by positions_canvas.TILT_PAD of the longer side as it lies on
the ground, half as much up and down as across, since a step up the screen is
drawn half as long as the same step across. fit_bounds holds those bounds
whole and in the middle of the canvas, at the largest scale that does. Nothing
is moved down to make room for the icons: their room over the group is the
pad's. The bounds go wherever the box goes, as a field beside it (Fit): the
fitted view's, and a moment's in the view that follows the group, eased and
stepped edge by edge with its box (positions_trails.FollowView). They are not
hung on the box's own tuple: a tuple made again from a box's four numbers, as
the view that follows makes one at every step, would have dropped them without
a word, and the view would have gone back to the corners. A box that comes
with no bounds (a scene made with a box alone) is fitted by its corners.

The pad is 0.2 and not the box's 0.12 by one measure: how often a player is
out of the fitted picture, pinned to its edge with an arrow. The trimming
leaves one place in fifty outside at each end of each axis and the pad brings
most of them back in. Seen from above a player was pinned in 1.35% of the moments of
the three fights (none on Lokkestiiz, 5.5% on Yolnahkriin, 0.1% on
Nahviintaas); fitted by the corners, in none. Fitted to the places with a pad
of 0.12, 0.16, 0.17, 0.18, 0.19 and 0.2: in 4.4%, 2.3%, 0.8%, 0.2%, 0.06% and
none, and on Nahviintaas alone in 9.6%, 5.4%, 1.9%, 0.4%, 0.14% and none
(Yolnahkriin none at any of them, Lokkestiiz 1.0% at 0.12 and none above). 0.2
is the least pad tried at which no fight has a player pinned more often than
seen from above. With it the ground is drawn at 12,327 px to a map's side
(9,447 by the corners, 12,831 seen from above), a player's nearest other
player is a mean 29 px away (22, 42) and 4.6 players are in a badge (5.6,
3.1). A boss is out of the picture in 39% of the moments (33% by the corners,
43% seen from above), and the fights differ: on Lokkestiiz in 49% (33% by the
corners, 58% seen from above), on Yolnahkriin in 2% (1%, 3%) and on
Nahviintaas in 53% (52%, 53%). The pad was chosen by the players, on this
canvas. On a wide canvas the view from above gains more than this one, and a
boss is out more often here than there: on Lokkestiiz in 58% of the moments
against 50% at 900 x 500 and against 45% at 1400 x 700 (a moment every 200 ms;
Yolnahkriin 2% against 2% and 1%, Nahviintaas 53% against 52% at both). A
player is pinned no more often here than seen from above on any of the three
fights at any of six sizes from 420 x 700 to 1407 x 1123: at most in 1.0% of
the moments, on Nahviintaas at the two wide ones, against 3.6%. The padded
bounds fill the canvas one way at least. A group in a line up the screen has
no width of its own, only the pad's, 0.57 of its padded height: on a canvas
narrower than that the pad is what fills the width (seen from above the same,
from 0.19).

Other fights do not all agree. The same pad on 27 more boss fights of four
other logs (Lucent Citadel, Sanity's Edge, Kyne's Aegis and Ossein Cage; a
moment every 250 ms, the same canvas): a player was pinned in fewer moments
here than seen from above in 22 of them, in as many in 2, and in more in 3,
one pull of Ruinach, 7.4% against 0.7%, and two of Exarchanic Yaseyla, 2.1%
against 1.0% and 3.2% against 1.3%. By the log, seen from above and here:
23.0% and 19.2%, 1.2% and 2.7%, 29.5% and 18.4%, 16.0% and 13.0%. And in a
fight the view follows, Jone's Gale-Claw of the Sunspire log: in 6.0% of the
moments seen from above, in 1.9% here, and in none by the corners.

Two things at the canvas's edges come with this fit, which brings the
outermost of the group nearer to them than the corners did. A big icon is kept
whole inside the canvas (positions_canvas._icon_of), so beside the canvas's
side it stands off the middle of its mark, and slides as its player walks
there: at 4 times an icon's middle was at most 52.6 px from its player's place
against 51.5 px by the corners (51 px is where it stands), and slid at most
2.1 px in a step of 50 ms; at 2 times not at all. It is a slide and no leap,
the same rule in both views, and is left as it is. And a boss's name: a name
takes the first side of its unit where it covers nothing
(positions_canvas._place), and the unit itself was never counted, since a box
beside it is clear of it. But a side the canvas's edge pushes back in lies on
the unit, and passed for free: fitted to the places, a boss's name lay on the
boss's own mark in 4.6% of the names of the three fights (10.2% on Lokkestiiz)
against 1.3% by the corners. In this view the unit is counted now and such a
side is passed over: no name lies on its own boss in the three fights. Seen
from above the names are placed as they were, this too: 6.5% of them lie on
their own boss there (15.9% on Lokkestiiz, none on Yolnahkriin, 2.6% on
Nahviintaas).

The zoom, the drag and the switch. The wheel and the drag go through the
inverse (map_of, offset): the place under the pointer stays under it. The
canvas keeps the reader's view as a zoom, the scale that many times the fitted
one, and a shift, the way on the map from the fit's own middle (the box's
centre seen from above, middle_of the bounds here) to the place in the middle
of the canvas. The two fits no longer share a middle (when both had the box's
centre for theirs, the shift was kept as it stood at a switch, and that held
the place in the canvas's middle), so a switch between the views does one of
three things with the shift (positions_canvas.set_isometric); the zoom's
factor is kept in each.

A view the reader has moved keeps the place in the middle of the canvas: the
shift moves by the way between the two middles. The fitted view becomes the
other view's fitted one. Fitted is a zoom of 1 and a shift under
positions_canvas.SHIFT_NONE, which the other view has as none at all: it was
at first a shift of exactly nothing, and that missed a view zoomed in and out
with the wheel at the pointer, which leaves about 1e-17 of the map in the
shift and was 36 px off the fitted picture after the switch on the Gale-Claw
fight.

A view only zoomed, with the buttons, stands on its fit's middle, and wants
two things of the switch: the place in the middle of the canvas, like any
view, and the fitted picture when it is zoomed out again, since the reader
never moved it. Three rules were built. As a moved view's, its shift changed
by the way between the middles and kept: the place stayed, and zoomed out
again the view was 33, 11 and 40 px off the fitted picture on the three
fights. Taken to the other fit's middle instead: zoomed out it was the fitted
picture, but at the switch the place in the canvas's middle went by those 33,
11 and 40 px times the zoom, 74, 24 and 89 px at two presses of + (2.25
times) and 251, 82 and 302 px at five (7.6 times; half the canvas is 313 px).
Now the place is kept, and the shift that keeps it is held as the switch's
own and no move of the reader's (positions_canvas.zoom_by): a zoom that lands
on 1 with that shift still in place drops it. On the three fights, a moment
every 3 s, at two to five presses of +: the place in the middle is 0.0 px off
after the switch at every zoom, and one, three and five presses of +, the
switch and as many of - end on the fitted picture, with no shift at all. A
drag, or a zoom at the pointer, after the switch makes the shift the
reader's; Fit forgets it. What is in the picture still changes with the
view, which shows other ground round the same place: of the players in the
picture before the switch 4%, none and 2% were out of it after at 2.25 times
and 30%, 35% and 11% at 7.6 times (taken to the other middle 5%, 1% and 3%,
and 22%, 40% and 19%).

And where the fit is the moment's own, in the view that follows the group
(positions_canvas.Scene.moving), the shift is left as it stands. There it is
the way from the group's middle as the view has it, and the way between the
two fits' middles is another at every moment: carried over at one moment it
stayed in the shift, and the group left the picture as the fight played. On
the Gale-Claw fight (the canvas 320 x 641, zoomed 2.25 times, Isometric view
ticked at one moment and unticked at a later one, 21 pairs of moments) the
view from above was over 20 px off the one never switched in 14 of the pairs,
by up to 256 px, with 11 of the 12 players out of the canvas; it is the same
picture now in all 21. What the switch itself does there is move the place in
the canvas's middle by the way between the two middles of that moment, once.
That is the price: on that fight (627 x 711, a moment every 3 s, the view
zoomed with the buttons) by up to 82 px at 2.25 times, 122 px at 3.4, 184 px
at 5.1 and 275 px at 7.6, and of the players in the picture before the switch
14%, 18%, 25% and 25% were out of it after (6%, 15%, 6% and 25% when the shift
was carried over, the rule that lost the group as the fight played).

Switched back with nothing moved in between and the same fit, the shift is the
very one it was, to the last digit, so the view from above is the picture it
was. The part of the map the
canvas shows is a slanted rectangle (quad). Its bounds in the map's axes
(map_bounds) are what the trails' chunks and the walls' pieces are left out
by. They hold more than is shown, so what the words say is in the picture, the
walls and the addons' markers, is asked along the screen's own axes instead
(positions_walls.Walls.in_view, positions_markers.Shown.in_view); the small
map marks the slanted shape itself. All of them read the projection, whatever
it was fitted to.

What it costs: up to about 3 ms a repaint, and at a pixel ratio of 2 often
nothing. Measured offscreen, the whole canvas painted flat and tilted in turn,
medians. A made-up moment (12 players with icons at 4 times, 10 adds) on the
grey map and walls of three rooms of two of the shipped maps, 60 rounds, four
times over: at 1000 x 760 and device pixel ratio 1, 2.8 to 5.3 ms flat and 0.8
to 2.6 ms more tilted; at 1407 x 1123 and ratio 2, 7.9 to 14.2 ms flat, and
tilted from 0.4 ms less to 3.0 ms more. The same with a boss on the map of
a Dreadsail Reef boss room (three rounds of 200 and of 80): 3.2 ms flat and
3.9 to 4.0 ms tilted at ratio 1, and 12.2 to 13.3 ms flat and 11.5 to 12.3 ms
tilted at ratio 2. With 70 more adds on it (93 marks), 5.7 and 7.8 ms at
ratio 1 and 17.3 and 16.9 ms at ratio 2: the path of the canvas less the
marks' gaps takes 2.3 to 2.6 ms to work out there, and the flat view's second
pass over the ground is saved. On three boss fights of a real Sunspire log
(12 players, seven icons at 4 times, 1000 x 760, four rounds of 50, twice):
2.3 to 2.8 ms flat and 2.7 to 4.1 ms tilted at ratio 1, and 4.4 to 5.6 ms flat
and 4.3 to 6.7 ms tilted at ratio 2. With every player's trail of the whole
fight drawn there at ratio 1, 5.1 to 12.3 ms flat and 5.4 to 10.0 ms tilted: a
trail costs the same on the tilted ground. The fit to the places and the badge
that keeps off the icons came later and cost about half a millisecond of the
tilted repaint: on the same three fights (627 x 711, ratio 1, seven icons at 2
and 4 times, 12 moments of each fight, the median of 15 repaints, both timed
side by side, in six runs) 3.1 to 3.9 ms against 2.6 to 3.3 ms before them,
1.12 to 1.24 times as long in a run. The last two of the six had the lines
painted once more on the badges' boxes and the lighter _avoid below, 1.17 to
1.20 times; timed in turn with the tree before those two, three rounds each,
a repaint took 3.04 to 3.16 ms with them and 3.05 to 3.13 ms without. The
layout is the smaller part of that. Timed as a repaint has it, once, and its
result handed on to the icons' squares (the median of 40 timings at each of
those moments at 2 times, three runs of the tree before the fit and six of
this one): 0.32 to 0.34 ms and 0.05 ms for the squares, against 0.19 to 0.20
ms and 0.07 ms before, so 0.11 to 0.13 ms more. The icons' squares
are worked out once more, for the badges to keep off, and each badge that has
to move tries the spots beside the icons it covers as well. (The layout took
0.36 to 0.38 ms until _avoid kept what each spot covers and its way for the
second choice, and intersected two boxes once and not twice: the same badge
in every one of the 20,184 of four fights' moments, seen from above and here
at three sizes of the icons, and 38 pictures of both views the same to the
byte.) The harness's own figure for the two, 0.73 to 0.83 ms against 0.47 to
0.49 ms, asks for the squares with no layout to go by, and so times the
layout twice. The rest is the picture's and not the rule's: fitted to the
places, 13.2 marks are painted on their own in a repaint of those moments
against 11.7; and it is the runs' own spread, which is as wide as the
difference. All of that was timed with a reach of 24 px. What 40 px adds is
too little to time: the two in turn at each of those moments (the median of 40
timings, three rounds at 2 times and three at 4), a repaint took 3.3 to 3.7 ms
with 40 px and 3.2 to 3.7 ms with 24, and a moment's layout a median 0.002 to
0.006 ms more.

Four things keep it there. The grey map is tilted once for a map and theme
and kept (positions_shade): turned at each paint it took 12.8 to 13.1 ms at
1407 x 1123 and ratio 2, kept 5.2 to 5.3 ms, as the flat view's own. The walls
keep off the marks by a clip on their own stroke (the canvas less the gaps),
1.6 to 2.5 ms at 1000 x 760 and ratio 1: painting the ground and the grid
again under the gaps, as the flat view does in 0.6 to 0.7 ms, took 14 to 17 ms
there, 13 of them the grid's slanted lines under the gaps' clip (at ratio 2
the two ways took the same, 3 to 4 ms). The grid's lines are not smoothed
(positions_canvas._paint_tilted_grid): smoothed they took 2.6 to 7.2 ms of a
repaint at 1407 x 1123 and ratio 2, plain 0.5 to 1.1 ms, and the whole tilted
repaint 2.2 to 7.7 ms more than the flat one. And the pens stay cosmetic, as
wide on the screen as they say, where a plain pen through the tilt is squeezed
with the ground, to half its width up the screen.

### src/gui/positions_stacks.py

*[src/gui/positions_stacks.py:1](../src/gui/positions_stacks.py#L1)*

The stacks of players' icons in the Fight replay's isometric view (issue
#555), and the hover window that shows every icon of one whole.

Design: A stack is read by pointing at it, not by moving it. In the isometric
view (positions_tilt) every icon stands over its own player and is see-through,
and players on one spot are a smudge of icons: no icon leaves its player for
the sake of another's, which is decided. The badge beside them lists their
numbers and not whose icon is whose. So while the replay is paused, resting the
pointer on a stack brings up its icons side by side, solid, in number order,
each over its player's number, and who of them has no icon. Nothing on the
picture moves, and with the pointer elsewhere it is what it was, so there is no
switch for it: over 368 moments of three boss fights of one Sunspire log, both
views, icons at 1 and 4 times, not a byte differs from the pictures before.

A stack (stacks_of) is the icons whose squares overlap, from one to the next,
with everyone in a badge with one of them. One icon alone is none, in a badge
or not: the hover text there names its player as it did. Seen from above there
is none either, as a player in a badge has no icon there; and while the fight
plays there is none, since a prototype that opened then changed sides 65 times
a minute with the icons at 2 times.

It is a hover text in when it comes and goes, and a window of its own in what
it is. Qt's rest of the pointer brings it up (0.7 s; 20 ms for one soon after
another), so a pointer on its way across the picture does not. Qt's own hover
text (QToolTip) can hold pictures, and a trial put the icons in it. But it goes
where it likes: 2 px right of and the height of the mouse's cursor under the
place it is given (measured on Windows, 6.12.1), a height the app cannot ask
for, and across to the other side at the edges of the screen, by rules of its
own. It lay on the badge the reader was on the way to. It also goes of itself
after a time, and stays through a step made from the keyboard, with the icons
of the moment before.

Where it goes (spot): on the screen, off every icon, badge and mark of the
stack, and its middle as near the pointer as that leaves: over the stack or
under it, most often. By its nearest edge it went to the stack's corner in one
of six, and lay on a player who is not in the stack in 47% and on a boss in 16%
of 2,827 places tried, where it now does in 34% and 8%. Being a window, it is
never cut by the picture's edge; the prototype, painted on the picture, was, in
9 to 47% of its panels on a picture of 400 x 300.

How long it stays: while the pointer is anywhere inside the shape drawn tight
round all that is the stack's (around), so the way straight from any icon to
any number in a badge never leaves it. There the prototype closed and opened
again in 73% of tries. A click, another window in front and everything that
changes the picture, a step or a zoom, put it away (PositionsCanvas.update), and
so does the pointer on the zoom buttons, which lie in the canvas and take the
pointer without a word to it (PositionsCanvas.eventFilter). A click selects what
it did before.

A unit that is not of the stack can stand inside that shape, a boss between the
icons and the badge: the 14,258 ways measured below have 5,371 steps on one. Qt
asks for a hover text again 20 ms after a move when one was up within 2 s, so
answering it there closed the window on the way. So the pointer crosses such a
unit with the icons up, and only a rest on it of its own, as long as a first
one's (0.7 s), brings up its hover text, or the icons of its stack, instead. So
does a rest on another stack's badge, on its numbers or between them.

The words. A hover text on one of these players says who they are and how they
are, and while the icons are up that would be lost. So they are the window's
last line, for whoever is under the pointer, of the stack or not, and change as
it goes from one to the next; off all of them the last one's stay. The window is
as wide as the longest of all who stand inside the shape, so it does not change
its size under the reader's eyes.

Whose icons: the canvas's own (icon_boxes, through player_icons' gate). So with
Hide names on no other player's icon is in a stack, and one's own alone makes
none; the switch closes the window as it closes every hover text. The icons are
drawn on the canvas's own colours, on which player_icons judges whether one
needs a plate, and keep still, as on a paused picture. The keyboard has the
same in the table beside the picture: each icon before its player's name, on
the row of its number.

Measured on those fights, the replay paused every 3 s (270 moments), the
canvas 627 x 711, the pointer on every icon of every stack:

```
    ==========================================  ======  ======  ======
    the icons' size                             1       2       4
    ==========================================  ======  ======  ======
    moments with a stack                        193     240     268
    stacks                                      233     307     321
    with a player who has no icon               60%     60%     57%
    windows opened                              623     1,041   1,486
    every icon whole, off the stack             all     all     all
    from the stack's nearest icon, 95 of 100    33 px   36 px   42 px
    and at most (under a badge)                 47 px   64 px   76 px
    ways from an icon to a number in a badge    2,965   4,724   6,569
    closed on the way, a hover asked for at
    every step                                  none    none    none
    ==========================================  ======  ======  ======
```

On pictures of 400 x 300 and 1300 x 600, on screens of 1920 x 1040 and 1366 x
728, at 100% and 200% text with the icons at 4 times (5,393 windows), each is
whole and on the screen. It lies on a part of the stack on the small screen at
200% text alone, where there is no other room: in 365 of 956 windows there.

To open it takes 2.3 to 3.5 ms at the median and up to 7.9 ms in one of a
hundred, a move of the pointer with it up 0.6 to 0.8 ms and 1.9 ms. Only then does the
canvas follow the pointer at all.

### MainWindow.show_moment

*[src/gui/main_window.py:3302](../src/gui/main_window.py#L3302)*

The positions window on the fight *entry* at the moment *t_ms*
(ms since its session's BEGIN_LOG, the locator's own clock), the
unit *unit_key* selected (a player's or companion's row 'unit_id',
which is its FightUnit.key; None for none). The one way in for
every link to it: a row of the Deaths tab, a death's heading in the
player window, the fight header's Positions, and the fight's events
to come. A fight with no locator, or one whose session is not known
(death_render.positions_known), has no such link and opens nothing.

Design: the positions window and the bytes. One window, made at
the first link and kept, like the player window, which draws what
it is given; this window finds where the fight's lines are and has
them read. The places are worked out here, on the UI thread, at a
link whose fight the window holds no states for (_reread_places): a
listing of the split and archive folders, 0.4 to 1.0 ms over a
428-file split folder. The read runs on 'fight-reread' (0.1 s for a
median boss fight, 0.4 s for a long one, 0.6 s from a zip) and its
answer comes back by the bridge (_build_reread). The window shows
words, not a busy bar, while it waits: nothing in the app moves by
itself under Reduce motion. A link to the fight being read asks for
nothing more, and a link to another fight supersedes the read,
whose answer the window then drops.

## The walls of the game's maps

### src/map_outlines.py

*[src/map_outlines.py:1](../src/map_outlines.py#L1)*

The walls of the game's maps as lines (issue #416; the study is #386) and the
ground between them in flat grey (#438), for drawing a fight on the ground it
was fought on.

walls(texture) gives the lines of one map by the texture path its
MAP_CHANGED line names (fight_locator.MapFrame.texture). The points are
shares of the map, 0 to 1 from its left and top edge, the unit the log's
places are in, so a line and a player's place need no conversion between
them. A map the table does not have, a map without walls and a missing
file all give no lines, and what is drawn is then the fight alone.

The table, data/maps/outlines.json, is made from the game's own map art by
scripts/extract_map_outlines.py: every map in the client, about 2,480. It
holds the walls only, no art. It is one JSON file with a line for each map,

```
    "systres/dsr_boss1_map":[[812,640,3,-2,...],...],
```

where each list is a wall: whole numbers from 0 to GRID across the map, its
first point and then the step to each next one. A patch so shows in a diff
as the maps it changed, and the app reads its one line, in about 4 ms, without
parsing the other five megabytes.

shade_file(texture) names the grey picture of a map, made by the same script
(scripts/map_tracer/shade.py): a file of 6 KB for each map where groups fight.
Those are the trials, arenas, the Infinite Archive, the Night Market and the
group dungeons, 346 maps and 2 MB. All 2,480 would be 12 MB, nearly all of it
overland maps and delves, where the maintainer's logs hold ten boss fights of
3,143. Its greys run from 0 to 255, with bare paper at SHADE_PAPER.

This module does not import Qt, so self_check can read the table with it.

### scripts/extract_map_outlines.py

*[scripts/extract_map_outlines.py:1](../scripts/extract_map_outlines.py#L1)*

Trace the walls of the game's maps from the installed client, for the lines
the app draws a fight on, and make the flat grey pictures it lays under them:
data/maps/outlines.json and data/maps/shades/ (src/map_outlines.py reads both)
and, for this script only, data/client/map_art.json.

```
    python scripts/extract_map_outlines.py          new and changed maps
    python scripts/extract_map_outlines.py --all    every map, after a change to the tracer
    python scripts/extract_map_outlines.py --shade  every grey picture again, after a change to shade.py
    python scripts/extract_map_outlines.py --shade dungeons/some_map    a grey picture for a map without one
```

Design: map outlines (issue #416, from the study in #386). Every map in the
client is traced, so there is no list of maps to keep. A map is a square of
tiles, \art\maps\<zone>\<map>_<n>.dds in depot\eso.mnf, and its name is the
texture path the log's MAP_CHANGED line gives. The client's file table has a
hash for every tile. map_art.json keeps them, one for a map, beside the kind
each map was traced as and a hash of the walls that came out, so a run after a
patch extracts and traces only what is new or changed, and a map whose walls
in outlines.json are not those map_art.json knows, after one of the two files
was put back alone, is traced again too. Measured on 2026-12-14: 6 s when
nothing is new, 90 s for a new trial of eight maps, 11 minutes for --all.

What was measured on the client of December 2026. It lists 2,484 maps. Five
lie past a gap of over 100,000 rows at the far end of the file table, where
the extractor cannot reach and crashes when asked to (FAR); two lack some of
their tiles. The other 2,477 have an outline, 31 of them without a wall.

An outline is never lost. It stays, and the map is named in the report, when
the map cannot be extracted, makes the tracer fail, comes back without a
wall, or has left the client. The next run asks for it again, and the script
exits 1, unless the map has left the client. If a map truly has no walls any
more, which its picture shows, or is not wanted any more, take its line out
of outlines.json and run again.

Which maps have a grey picture (map_tracer/shade.py, issue #438). Walls cost
next to nothing, so every map has them. The pictures are 6 KB each, so only
the maps where groups fight have one, 346 of them and 2 MB in all: the 318
such maps that the maintainer's logs had been on, and 28 those logs had not,
of Frostvault, The Cauldron and the side rooms of others. Those 28 were found
by reading all the names, so a room with an odd name may still lack one. Left
out on purpose are three whose picture in the client is its makers' working
copy: u40_tomehold_bundle6b of the Infinite Archive, in green and pink, and
coralcovemainmap001 and coralcovesecretmap001, with notes written on them;
Coral Aerie has maps of its own. The folder itself is the list. A map that is
there is made again when its tiles change, and every map that is new in the
client gets one: a patch adds a few dozen maps, most of them of its new
dungeons or its new trial. To drop one, delete its file.

Two lists are kept by hand:

- SORTED, below: the maps the tracer sorts wrongly. Floor plans and painted
  landscapes need different tracers, and about nine of the 2,477 get the
  wrong one (map_tracer.kind_of). Look through the sheets of pictures this
  script writes for a plan traced as a painted map or the other way round,
  give it a line, and run again: only the maps whose line was added, changed
  or taken out are traced.
- map_tracer/sheet_plans.txt: the 117 plans the bare parchment is made from
  (parchment.py), in a run that has a map to trace. The sorting needs the
  parchment, so it cannot choose them. They are the plans the study made its
  parchment from. The outlines are sensitive to it: with 48 of the 117
  instead, 28 of the 2,477 moved by a tenth of their length or more. So
  leave the list as it is. Should a patch change or take away some of its
  maps, --all may redraw a few maps that did not change.

Needs what extract_ability_icons.py needs, whose helpers this script uses,
and numpy, OpenCV and Pillow at the versions in requirements-maps.txt:

```
    pip install -r requirements-maps.txt
```

The same client and the same versions give the same file, byte for byte, so
the script stops at other versions when there is a map to trace. The tracer is
loaded only then. The tests run what is in
this module without it, without a client and without numpy. The game folder
is only read.

### scripts/map_tracer/__init__.py

*[scripts/map_tracer/__init__.py:1](../scripts/map_tracer/__init__.py#L1)*

The walls of a game map as lines, traced from its picture (issue #416).

```
    kind, lines = trace(img, sheet)
```

The client draws its maps in two ways, and each has a tracer of its own:
floor plans, inked on parchment (plan.py), and landscapes painted from above
(paint.py). kind_of() tells them apart.

What a line is. On a plan, the edge of the ground one can stand on. On a
painted map, walls, buildings and shores. Roads, steps and where one floor
meets another are left out (#386, decision 4).

How good it is (#386). Two AI judges compared methods side by side on maps
that had been kept away from all tuning. Of 40 plans they called 80 and 82%
good and would have corrected 20%; of 37 painted maps, 59 and 62% and 41 to
46%. They would rather have the outline than nothing on 89 to 95% of both.
They saw the steps, roads and inner edges too, which are no longer drawn.

The sorting rule was checked by eye on the 1,365 of the client's 2,477 maps
where it was in any doubt: about nine came out on the wrong side.
extract_map_outlines.SORTED has those known by name.

Needs numpy and OpenCV (requirements-maps.txt), which the app does not ship.
The same versions give the same lines, byte for byte; others may not.

### scripts/map_tracer/parchment.py

*[scripts/map_tracer/parchment.py:1](../scripts/map_tracer/parchment.py#L1)*

The sheet of parchment the game draws its floor plans on, and how to take it
off a picture.

Every floor plan of the game lies on the same sheet, with the same stains,
folds and dark frame, only brighter or redder from one map to the next. The
sheet is the middle value of many plans (sheet_of), made from the client when
maps are traced: it is the game's art, so it is not kept in the repository.
Divided by it a picture loses the stains: bare paper gets one tone wherever it
is, and what is left was drawn. Should the game ever draw its plans on another
sheet, level() finds too little bare paper and gives the picture back as it
is, and sheet_plans.txt wants plans of the new kind.

### scripts/map_tracer/shade.py

*[scripts/map_tracer/shade.py:1](../scripts/map_tracer/shade.py#L1)*

A map's picture as a flat grey one, which the app lays under the walls.

Design: flat grey maps (issue #438). The walls alone left out what a player
knows a room by: its platforms, steps, paths and water, and the rock round
it. So the maps where groups fight also have a picture, the game's own with
its colour, its paper and its fine detail taken away:

1. The paper gets one tone, PAPER, whatever its stains. On a floor plan the
   parchment is divided out (parchment.level) and the rock's hatching rubbed
   off (plan_ground.rub_out). A painted map's paper is the middle tone of its
   rim. What is within EVEN of the paper is paper.
2. The ground is smoothed within its edges (a bilateral filter), and what is
   darker or lighter than the paper is brought into the room left on that
   side of it: rock is dark grey, a floor is light.
3. What the smoothing took of the size of a step or a ring, 1 to 7 pixels of
   the art, is added back (DETAIL). Without it the stage of Opulent Ordeal
   had no ring and Exarchanic Yaseyla's room no steps. Grain finer than that
   stays out.
4. The rim fades into the paper, so that a view past the map's edge shows no
   frame.

It is kept at SIZE and as WebP at QUALITY, 6 KB a map. A boss's room can be 30
pixels wide in the art itself, so a larger picture shows little more there.
The app gives the greys their colours (gui/positions_shade.py), so one file
serves both themes.

## The trial bosses' rooms, from the game's 3D models

### src/map_rooms.py

*[src/map_rooms.py:1](../src/map_rooms.py#L1)*

Which boss rooms have a picture made from the game's 3D models (issue #562),
and where on its map each lies.

data/maps/rooms.json is written by scripts/extract_boss_rooms.py on the
maintainer's machine, with two pictures a room beside it in data/maps/rooms:
the room seen from above and in the isometric view's tilt. A row is

```
    "sunspire-lokkestiiz": {"maps": {"1649": [x0, x1, y0, y1]},
                            "tilted": [pad, high]}
```

*maps*: the room's square on each map the game shows for it, in shares of the
map, the unit of the log's places. *tilted*: where the square's diamond lies
on the tilted picture, both in shares of the picture's width: what is above
the diamond, for the walls and columns that stand behind the floor, and how
high the whole picture is. The diamond itself is as wide as the picture and
half as high.

A fight has the pictures of the rooms its players stood in, as a rule one. The
Chimera's group splits over up to four at a time, and both Yokedas are fought
at once in two courts. LEAST of the living players' places, one a second, have
to lie in them: a pull that ran through half the trial keeps the grey map,
because the pictures end where the rooms do. All 911 pulls of the maintainer's
logs that lasted and whose map has a room have it this way. The fitted view,
which one runner widens, gave a room to 114 fewer when 875 had one.

A room with floors one above another that the game shows on one map has a row
for each, and all but the last say how the group gets to the next one:

```
    "next": ["rockgrove-xalvakka-2", {"2005": [x0, x1, y0, y1]}]
```

the next floor's row, and the square of the stairs on the way to it. The log
gives no height, but the way there is a place: Xalvakka's group leaves her
first floor by one tower and her second by another. The next floor is drawn
from the moment half of the living players are at those stairs (HALF), and no
floor comes back. In the ten pulls of the maintainer's logs that is 7 to 10 s
after each of her two Escapes, and at no other time.

A way that one fight goes from room to room, 1.3 km long in Xoryn's hard mode,
is drawn as many squares, each overlapping the next, and so is the one place
too wide for a single sharp picture, Opulent Ordeal. Their rows share a word:

```
    "path": "xoryn"
```

A fight in two of them has them all (rooms_of), so the way ahead is there from
the start and a passage the group ran through in three seconds is no gap. One
that stays in a single square has that one: a pull in Xoryn's chamber alone
that the group loses, say. At a kill it walks out into the court behind, the
next square, and from A_ROOM of the places there on the fight has the whole
way.

No Qt here, so self_check can read the table.

### scripts/extract_boss_rooms.py

*[scripts/extract_boss_rooms.py:1](../scripts/extract_boss_rooms.py#L1)*

Draw the rooms of the trial bosses from the installed game's 3D models, for
the ground of a replayed fight: data/maps/rooms.json and the two pictures of
each room in data/maps/rooms/ (src/map_rooms.py reads them, and says what a
row is).

```
    python scripts/extract_boss_rooms.py --places D:/esologs/splits
                                                    where players stood, from these logs
    python scripts/extract_boss_rooms.py            every room
    python scripts/extract_boss_rooms.py sunspire-lokkestiiz kynes-aegis-vrol
                                                    these rooms
    python scripts/extract_boss_rooms.py --look build/look sunspire-lokkestiiz
                                                    try-outs beside the app's
```

Design: pictures made here, not models in the app (issue #562). A room is one
to four hundred thousand triangles, and reading them takes two libraries that
come with UESP's extractor and are not ours to pass on. So the maintainer's
machine draws each room once from above and once in the tilt of the isometric
view, as flat pictures of 40 to 270 KB, and the app only lays them under the
marks. Reading the player's own game files instead is a study of its own
(#563).

ZeniMax Media Inc. and its licensors own the models and what is drawn from
them. The README says so and links the game's terms, and none of the models
is in the app or in this repository.

How a room is made. The parts are in scripts/boss_rooms/, each with its
reasons:

- places.py reads where players stood in the boss fights of the logs, which
  is all that is known of what is floor. It keeps no name and no handle. The
  file it writes stays in build/.
- client.py reads the surfaces about the room from the game's files, granny.py
  the models among them, and skins.py what all of them look like.
- ground.py finds the floor from those places, and leaves out the models that
  players walk through.
- picture.py draws what is left, flattened to the plane of the marks and with
  nothing that would hide the fight.

A new room gets a line in boss_rooms/rooms.py: the square it is in, which holds
the whole room and not only where the fight was, and the height of its floor.
One on the way to a boss or out, where none is hit, also asks for the whole
combat's places (Room.whole). The places say which of the log's maps show a
room, so one in whose square no fight has enough fails, and is not drawn: the app would
never show it, and nothing would say why. A places file written before #653 has
no place from before the boss or after, so such a room fails with it too
(rooms.py says which were drawn from which).

After a patch, run the rooms it changed again and look at the pictures. The
report says for each room how many of the places lie on its floor, and how
many of those in the square lie on the floor of the picture. Under 95%
something is wrong: the height, or a second floor the group climbs to.

Needs what extract_ability_icons.py needs, whose helpers this script uses, and
numpy, OpenCV and Pillow at the versions in requirements-maps.txt. Most rooms
take one to four minutes and 3 to 5 GB of memory, the widest over ten minutes
and 10 GB, nearly all of it to find the floor. With more at a time than the
memory holds, all take many times as long. The game folder is only read.

### scripts/boss_rooms/rooms.py

*[scripts/boss_rooms/rooms.py:1](../scripts/boss_rooms/rooms.py#L1)*

The rooms: every place in a trial where the maintainer's logs hold a boss
fight, with the way of a fight that goes through several, and where each is in
the game's world.

What a row has to say, because no file does: the square of the room, by where
the boss was fought, and the height of its floor. Some rooms lie right above
one another, and the log gives no height. How each was settled:

- by the markers of raid addons, which keep the height (addon_markers.py), for
  the rooms that have some;
- by the only surface under the fight's places, for most of the others;
- where two would do, by the group's way in before the first pull and out
  after the last: Nahviintaas is fought on the upper of two round floors that
  lie 25 m apart, and the fight's places alone fit both. The Mantikora's floor
  has the gate and the passage the group used, and the one 170 m over it has
  neither. The places outside Rakkhat's pulls all fit the walled court and not
  the roof 23 m up;
- by what stands on the floor, which players go round: the Serpent's places
  keep clear of it on this floor and 8.5% are in it on the next, and the
  Archcustodian's keep to its corridors;
- the other surface is a ceiling, seen from its lower side: the Warrior, Ozara
  and one of Kazpian's.

With these heights 97 to 100% of the places lie on the floor of every room.

A square holds the whole room, not only where players stood: the Reef
Guardian's group keeps to a quarter of a ring 180 m across, and a picture of
that quarter looked like a mistake (Chris, 2026-12-29). The game's own map
shows how far a room goes. It shows six islands round the Shaper of Flesh, and
in seven pulls players stood on five. The floor is found from where players
stood, so the sixth is given by hand (*also*).

Xoryn's hard mode is one fight from the stairs after Orphic's room to Xoryn's
chamber and out into the court behind it, and all of it is drawn: 1.3 km from
the middle of one square to the next. One picture of that would be coarser
than the grey map's walls, so it is sixteen squares, the Count's room and
Xoryn's among them. Each overlaps the next by 8 m or more and none ends in the
middle of a room. The heights were followed along the floor from those two
rooms: up 15 m to the caves on one side, and up 17 m to the passage before the
last halls on the other.

The first and the last of them were missing until #653, and players stood on
bare canvas there. No boss is hit in either: of the places at the boss 14 lie
in the two, in 44 logs. In 44 of the 45 runs in those the game moves the group
from Orphic's room to a landing after 5 to 8 seconds, and it goes down 80 m of
stairs to the terrace before the first hit on a boss. At all 34 kills the south
gate of the chamber opens and the group walks out into the court where the
trial begins. So these two rows have the places of the whole combat (*whole*):
4,892 of 45 combats on the stairs and 3,083 of 32 in the court. The others keep
those at the boss, with which their floors were found.

Both were drawn from a places file of their own: the 44 Lucent Citadel logs,
read again after #653. The file the other 72 rooms were drawn from is older and
has the places at the boss only. With it these two fail, as a room without a
place must (extract_boss_rooms.on_maps), and a run of every room ends with the
two failed. Reading all logs again mends that and changes where the players of
every other room stood, so it is a step of its own, with those rooms' pictures
looked at again.

The stairs go down 31 m, and the square has the height of their middle: the
search looks at 30 m over and under it, and from the landing would not see the
terrace. But from the middle, with the players' places alone, it goes into the
hollow under the stairs, and the floor was wrong by more than 20 cm over
590 m2, by up to 9.4 m. With three points of the stairs given by hand
(*also*), 99% of the places lie on it. The closed gate at their top is right:
nobody walks through it.

The court is level and needs no point for its height. Its five are there
because a path's floor is kept in sight within 25 m of a place
(picture.PASSED), and the players of a kill keep to a part of it: 97% of the
court is that near to one of the five. In the west it goes on up some slopes,
where no player was in 752 fights here, and the square ends before those. The
gate between the chamber and the court is closed in the game's files too, and
ground.py's rule for what players walk through does not take it out: 19 places
of 15 combats lie inside it, where the rule asks for 20, and they are 0.03 of
the mean density, where it asks for 0.25.

At the court's western edge the floor found is 81 to 86 cm too high on 283 of
its 5,373 m2: four sheets of ground fog lie there, which the picture leaves out
and the search takes for floor. No player was there in 44 logs. Looking only in
what the game shows (*seen*) finds the ground, but goes over the fence in the
south too: 945 m2 more floor, cut off in a line at the square's edge. So it
stays as found.

A square with a ramp in it can be given the height of either end, and one of
the two is wrong. From the top of way-06's the search for the floor does not
come down (63% of the places against 93%), and then takes the tunnel's walls
for something players walk through. From the foot of way-07's it goes on into
the hollow under the ramp's end, and the gate the group fights in was drawn as
stone. That hollow counts as floor too, so the report has the places that lie
on the floor of the finished picture as well: 99.7% and 83.5% there.

Opulent Ordeal is drawn the same way, as four squares: its arena and the
grounds and platforms round it are 260 m across, and one picture had cut two
platforms off that players go to in 9 of 20 pulls. North of the arena they
jump from disc to disc to two platforms, all in the air, the lowest 23 m under
the highest. A square has one height, so each of the 17 is given by hand too.

Taleria's room is a ring of sand in the sea with a pool in its middle, and the
client's surface of the water was not found (skins.py). Without it the picture
was sand all over. How high the water stands is told from her Deluge, which
does not explode on who swims: of the players it ended on more than 24 m from
the middle, 55 of 65 surely exploded where the ground is no lower than 20 cm
under the floor, 8 of 25 where it is 20 to 60 cm lower, and none of 12 below
that (100 rounds). So it is drawn from 30 cm under the floor on. No place in
the logs is in the pool, whose ground lies a metre under the floor; that there
is one Chris knows from the game (2026-12-30).

### scripts/boss_rooms/client.py

*[scripts/boss_rooms/client.py:1](../scripts/boss_rooms/client.py#L1)*

The surfaces of a trial's rooms as triangles, read from the installed game.

What the client's files hold, found by reading them (#562). eso.mnf lists every
file with two numbers. Of a world's files the first is 0x40000000 with the
world's number and a layer in its low 28 bits, and the second the cell, x in
the high half: a world is cut into cells of 100 m. Layer 21 is a cell's list
of the models that stand in it, 96 bytes each, and layer 1 its ground, a grid
of 65 by 65 heights. A model's file has 0 for the first number and the model's
own for the second.

A model is a Granny file (granny.py), and nearly every file is packed with
Oodle. Both are read by the libraries that come with EsoExtractData, from its
folder. They are not ours to pass on, so nothing of them is in this repository.
A texture is a DDS file, listed as a model is. What the ground's textures are
is in one of the client's tables of definitions, the 41st (skins.py).

Everything here is in the game's own centimetres, x east, y up, z south.

### scripts/boss_rooms/granny.py

*[scripts/boss_rooms/granny.py:1](../scripts/boss_rooms/granny.py#L1)*

What a model's file holds, read with the library that comes with
EsoExtractData: its triangles, and what each of them looks like (#562).

The library gives a model as granny_file_info, a tree of records in memory
whose layout is that of the Granny version the client uses. Read at these
places, found by looking at the files:

- The info has its materials as a count at byte 36 and a list of addresses at
  40, and its meshes the same way at 84 and 88.
- A material has its name at 0 and its textures as a count at 8 and records of
  16 bytes at 12: what the texture is for, and a material that holds it at 20.
  The texture's own extra record, at 84, is the number of its file in the
  client. The material's extra record, a list of names and kinds at 28 and
  the values at 36, is ZeniMax's: `Diffuse` is the path the artists' picture
  had, `alpha` how the surface is laid on, `materialType` 4 a second texture.
- A mesh has its name at 0, its corners at 8, its groups of triangles at 28
  and the materials these name at 36. The corners' own layout is a list like
  that of the extra records. A place on a texture is two whole numbers of 16
  bits, 1/1024 of the texture each, though the layout says it is Granny's
  half-size real, and the library's own conversion makes nonsense of it. A
  corner's colour is blue, green, red and alpha: read the other way round, the
  lava was green, and red aloe blue.

How a surface is laid on (`alpha`): 1 whole; 3 with holes where the texture's
own alpha has them, leaves and railings; 2, 4 and 5 laid over what is behind
as far as the alpha says, dirt on a floor, webs and glass.

What the game never shows is told by its texture or its name (UNSEEN,
_kind). The rooms are full of it: the walls that stop the camera and the
players, 4,300 of them in 71 of the 72 rooms, all with one grey grid for a
texture and named CLN_INV_; yellow boxes that mark a spot; the boxes that
effects hang on. The grey pictures the app had before had them all, as walls
and pillars round Lokkestiiz that no player has seen. They stay in what
ground.py looks for the floor in: players do stand on some.

The dark behind a doorway is a black sheet or box: some are of one texture that
is all black, others have black for their corners' own colour (_BLACK). Nobody
sees such a box from behind in the game, but a room drawn from above and
without its near walls had black slabs along its front. They are left out.

What is only mist or light is left out too (_EFFECTS): it moves in the game,
and still it would be a grey sheet over the floor.

### scripts/boss_rooms/skins.py

*[scripts/boss_rooms/skins.py:1](../scripts/boss_rooms/skins.py#L1)*

What the surfaces of a room look like: the textures of its models, and the
ground of its cells (#562).

A texture is read at the size it is drawn at, from a copy halved as often as a
pixel of the picture covers more than one of its own. Without that a wall of
bricks 60 m off is noise.

Many rocks have a second texture (granny.py), a finer grain over the first,
which the first is multiplied by. Its brightness is not known to be a share of
anything: some are light brown all over, and with 255 as "no change" the rocks
of Sunspire came out bright orange. So it is divided by its own mean colour
and gives its grain only. One that is black all over keeps something else in
its alpha and is left out: multiplied by it, the ice in Yaseyla's room was
black.

The ground of a cell has up to sixteen textures, laid over each other. The
cell's file lists what each one's number is, and four grids of 128 by 128
points say how much of each there is; a fifth tints the whole. As far as those
are textures the client's table does not have, and where there is none at all,
the ground is grey and not black: neither is in any of the 74 rooms' pictures.
The numbers are those of the client's 41st table of definitions: byte 25 has
how many metres the texture spans, bytes 33 and 37 the files of its colours
and its bumps.

What is missing: the client has a surface for water and lava somewhere, and it
was not found. Round Yolnahkriin's terrace the ground under the lava is drawn,
grey rock. Taleria's room is given its water by hand (rooms.py).

### scripts/boss_rooms/places.py

*[scripts/boss_rooms/places.py:1](../scripts/boss_rooms/places.py#L1)*

Where players stood in the boss fights of the maintainer's logs.

The rooms are found with them: the floor is what can be reached from these
places on foot, and a model that many of them lie inside is one players walk
through (ground.py). What is kept is a place, its moment, the map and the
fight's number. No name, handle or unit id is, but for the bosses'. The file
stays on the maintainer's machine all the same (build/boss-rooms/).

A fight here is all between BEGIN_COMBAT and END_COMBAT, where the time from
the first hit on a boss to the last, and the places in it, are enough
(SHORTEST_MS, FEWEST). It is filed under the boss that was fought the longest.

A room has the places from that first hit to that last one: before and after
them the group is on its way, in other rooms as a rule. But the way is drawn as
well where one fight goes through several rooms, and at both ends of Xoryn's no
boss is hit (#653). So the whole combat's places are kept, with the times of the
two hits, and a room can ask for all of them (Room.whole). In 44 logs of Lucent
Citadel that is 2% more places, 2,276,130 of the same 361 fights.

### scripts/boss_rooms/ground.py

*[scripts/boss_rooms/ground.py:1](../scripts/boss_rooms/ground.py#L1)*

A room's floor: where a player can stand, found from where players stood.

The log has no heights, and the game's files do not say what is floor. So the
places of the fights are set on the surfaces near a height given for each room
(rooms.py), and the floor grows from there, cell by cell of 12.5 cm: to every
neighbour with a surface that faces up, at most 55 cm higher or lower, and
with nothing in the way between 60 cm and 1.7 m over it. In nearly every room
96 to 100% of the places lie on the floor that comes out.

Some models are not there for the game. Players run through banners, light and
the wreck of a gate that has long fallen, and the file has nothing that tells
those apart from a wall. The places do: a model that players were *seen
inside* is left out (WALKED_THROUGH). One rule for every room, and no list by
hand. A model that carries the floor itself goes back: when the places in it
are no more on the floor without it, or when more than 50 square metres of
floor go with it (MOST_GROUND). Players walk through a part of one model on
Kazpian's southern island, and the rest of it is 232 square metres of the
island. In the other rooms no model that is left out takes more than 27.

What the game never shows is in the search too: players do stand on unseen
floors. Round Varlariel it is sheets of mist instead, in layers up to 2.3 m over
the ground, and the floor came out on those. There it is looked for only in what
is seen (Room.seen).

### scripts/boss_rooms/picture.py

*[scripts/boss_rooms/picture.py:1](../scripts/boss_rooms/picture.py#L1)*

A room's two pictures from its triangles: from above, and in the tilt of the
app's isometric view.

Heights. The marks of a replay lie in one plane, because the log gives no
height, and the floor of a room does not: it has steps, and dips by a metre or
two. So every surface is lowered by the height the floor has below it. The
floor becomes flat, and what a player stands on is where the player's mark is.

The floor that counts is the ground one sees, which is not everywhere the one
that ground.py found (*seen_ground*). Vashai and S'kinrai's players walk on a
sheet nobody sees, some 60 cm over the ground, and in the tilted picture that
ground lay 1.7 times as far to the south-east of the marks.

What is in front is settled for each pixel by itself, with a depth buffer. The
first try drew whole triangles from back to front, and the walls had saw teeth
where two models meet (Chris, 2026-12-29).

What is left out, so that the fight can be seen: nothing stands higher than
STUB over the floor where the ground seen through that pixel is floor of the
room, within 9 m of a place where a player stood. A near wall ends as a level
stub along the floor's edge. What stands behind the floor is whole.

What fades: scenery, over the last 3 m of its reach from the floor, 11 m; its
foot, 9 to 15 m below the floor; its top; and all at the edge of the square.
The tilted picture ends some 8 m below the square's near corner, and over the
last 3 m of that the scenery fades too, or cliffs would end in a straight line.
What is fading would still hide what stands behind it. So in the tilted
picture the scenery within 5.5 m of the floor is drawn a second time beneath
the rest, and in both the whole a second time without its fading top: at 14.9
m over Count Ryelaz's room lies a slab that could not be seen and had left
black patches along the walls.

A path drawn as several squares (rooms.py) needs more than its squares: a wall
near the border of one would hide the floor of the next, which that square
knows nothing about. So the floor is found MARGIN further out than is drawn.
That is how far behind it the tallest wall hides the ground: TOP times 1.73.

Where a group only passed, or the fight kept to one part of a wide room, 9 m
about the places is too little: a group that cuts across the corner of a hall
was not near the rest of it, which left half the hall under its vault, and the
trees before Varlariel hid a terrace. So on a path, and in the rooms rooms.py
calls *open*, the floor is kept in sight within PASSED of the places.

The surfaces have the game's textures and the bumps of them, and what the
game never shows is not there (granny.py, skins.py). The pictures before these
were one grey for all, and had the walls that only stop the camera. Chris saw
four levels of texture in Sunspire's rooms and took the third, "Rich"
(2026-12-30): most of the game's colours, on a floor kept dark or pale enough
for the marks. How dark and how pale is the app's to say (gui/positions_room.py),
for each theme, so a picture says how bright each point is among the others of
its room and not how bright it is.

Of a picture there are four parts, one under the other: how bright, from the
median of the room's floor or of all else (*coded*); the colour without its
brightness; where it is toned as the floor; and how solid it is. The parts of
one file cost 1.3 times what the three greys did. The second has one
brightness all over, which WebP keeps apart from the colours and packs to next
to nothing.

What is toned as the floor is more than the floor. A pillar's foot or a rock on
the floor, toned as the stone beyond, lay in a pale oval of its own: the ground
round it is not the floor by a few centimetres. So the gaps in the floor up to
a twentieth of the picture's width are toned as the floor, whatever is there.
Of a gap a little larger a round spot is left, bright on a fallen block in
the Foundation Stone Atronach's room: that is toned as the floor too.

What is laid over other surfaces with an alpha of its own, as dirt, moss and
webs are, is drawn over what is behind it. Only the nearest such surface of
each pixel counts. With nothing behind it is a surface of its own, from the
alpha SOLID on: the floor of the grate at Orphic's.

Water is no surface of its own here, because the client's was not found. What
lies under the height rooms.py gives for it takes a blue, more of it down to
DEEP and no more from there on, and keeps its brightness: the marks are read
on it as on the floor. The blue is one for both themes: a stronger one was
right in the dark theme and glaring in the light one. The ground's triangles
are a metre wide, and the shore had teeth of that size, so it follows a
smoother ground.

## Markers that addons place in the world: what Elms Markers, M0R Markers and Breadcrumbs save

### src/addon_markers.py

*[src/addon_markers.py:1](../src/addon_markers.py#L1)*

Markers that addons place in the world, as the Fight replay draws them.

Raid groups mark where to stand with addons: Elms Markers and M0R Markers
put icons on the ground, Breadcrumbs draws lines, Crutch Alerts shows the
places a mechanic is taken to. Each keeps them in its own form. This module
holds the one form the replay draws, :class:`Marker`, whatever addon a
marker came from.

Every one of those addons stores a place as the game's raw world position
in centimetres: x grows east, z grows south and y is the height. All but
Crutch Alerts keep the zone's id with it; crutch_markers (SETS) says which
zone each of that addon's sets belongs to. The encounter log has only shares
of a map and no height, so a marker is turned into a place on the picture by
:mod:`map_world`, not here.

### addons_folder

*[src/addon_markers.py:176](../src/addon_markers.py#L176)*

The game's AddOns folder the markers are read from, None when there
is none.

Design: Which of the game's folders the markers come from. The same
folders are tried, in the same order, as for the players' icons
(addon_folder): the one chosen in Settings and then no other, the one
beside the live log, and live\AddOns under the system's Documents.
Of the last two the first that holds markers is taken, else the first
there is. A folder holds markers when one of the four addons is
installed in it or has saved a file beside it: what Elms Markers saved
outlives the addon, and the maintainer's machine has a second AddOns
folder with one old addon in it, left under Documents when Windows
moved that folder to OneDrive. A choice in Settings may be the AddOns
folder, the folder above it or an addon's own folder, as
addon_folder.find reads it.

The tests' guard is on this function (tests/conftest.py,
_no_real_addons): in a test, a folder outside the test's own is not
found.

### read

*[src/addon_markers.py:250](../src/addon_markers.py#L250)*

The markers *source* has for the zone *zone_id*, as the character
who logged the fight had them, or why there are none. It asks the disk
whether the files have changed each time, so it is for a fight being
shown and not for each frame of one. *veteran* and *hard_mode* are the
fight's difficulty, None for what the caller does not know. Only
Crutch Alerts' sets hang on them: crutch_markers.read says how, and
crutch_markers.hard_mode works the second out of the log.

Design: Whose markers the replay shows. Elms Markers and Breadcrumbs
save per character (ZO_SavedVars:NewCharacterIdSettings), and one
player's characters hold different sets for one zone. In the
maintainer's ElmsMarkers.lua of 2026-12-22, 7 of 26 characters have
markers in Kyne's Aegis, in 5 different sets. Merged they are 152
markers with 92 pairs less than 3 m apart, which no character ever saw.
The maintainer decided (2026-12-28) that the replay shows the logging
character's markers: what was on the screen during the fight.

The character's table is found by the character's name and account.
The game keeps a character's data under an id of its own, which is
not the id the log gives a character (Logger), and writes the name
beside it as '$LastCharacterName', in some languages with '^' and the
name's gender after it, which is not compared. So the tables with the
logger's name are looked for, and of them those under the logger's own
account are taken. One under another account is another character: a
name is one character's within a megaserver only, and a friend's log
may be by one with the name of the reader's own. The name decides by
itself only where the log gives no account, or no account is written
above the table. Measured 2026-12-28: 15 of the 16 characters that
logged the maintainer's 444 split logs are in the saved files by their
name, each under the account its log names.

A name is not always one character. Under one account that
ElmsMarkers.lua has one name twice, under two ids, both without
markers, which is what a character deleted and made again would
leave. Nothing in the log says which of two such tables logged. Where
they hold the same for the zone, that is shown. Where they differ, in
a marker, in a setting the markers are drawn by, or because one has
markers and the other none, nothing is shown and the reason is
SAME_NAME: which of the two logged is never guessed. Someone who plays
both megaservers under one name has two tables too, in the one file.
Of those the log does say which (BEGIN_LOG names the megaserver), but
the file does not: the ids may tell them apart, and every one in the
maintainer's files is of the one megaserver, so that could not be
checked, and a wrong guess draws the other character's markers. That
is SAME_NAME as well. A character with no table has NOTHING_HERE, as
has one with no markers in this zone, a Logger without a name, and a
character renamed since the log was made, whose table carries the new
name.

Elms Markers and Breadcrumbs each have a switch of their own, saved
for each character ('enabled'). It is not followed. The file has it as
it was at the last logout and not as it was in the fight, so someone
who turns the markers off after a raid would lose what was on the
screen in it, and whoever ticks the addon in the replay asks to see
its markers. All 26 and 22 characters of the maintainer's two files
have it on.

M0R Markers saves for the whole installation, so its markers are the
same for every character: the profile it has loaded for the zone.
Crutch Alerts' positions are in the addon's own files, which
crutch_markers reads, and that has the reason SWITCHED_OFF besides.

What is read is the file as the game last wrote it, at a logout or a
/reloadui: markers placed since then are not in it. Whatever is wrong
with a file, the answer is a Found and never an error: these are other
programs' files.

### _book

*[src/addon_markers.py:360](../src/addon_markers.py#L360)*

(what *source* has saved, ''), or (None, why there is nothing).

Design: A saved file is read once. The game writes a saved-variables
file whole, at logout and at /reloadui, and not while the game is
played. So what was made of a file is kept, and the file is read again
only when its size or its time of change is another. The disk is asked
for those two before the file is opened, so a file caught half written
is refused once and read again when the game has finished it. A zone's
markers are made from what is kept: for the 246 KB of the maintainer's
ElmsMarkers.lua the first reading takes 9 ms and each later asking
0.1 ms (2026-12-28, best of 7 and of 30).

The file must be in the SavedVariables folder itself and no link
(player_icon_book.inside), of at most MAX_SAVED bytes by the disk's
word before it is opened, and tables of the game's writing with at
most MAX_VALUES values (lua_tables). Anything else is UNREADABLE.

A file that is there and could not be opened is UNREADABLE for that
asking only and is not kept: another program had it, as a sync client
may (the maintainer's game folders are under OneDrive), and it is
asked for again the next time. Kept, it stayed unreadable until the
game wrote the file again, as the review of this module found with a
file locked for a moment.

### src/lua_tables.py

*[src/lua_tables.py:1](../src/lua_tables.py#L1)*

The tables an addon saves, read from the game's SavedVariables files as
data. No Lua is run.

Design: Reading a saved-variables file. The game keeps what an addon saves
in <user folder>\live\SavedVariables\<Addon>.lua, written again at each
logout and /reloadui. The file is Lua source, and the game loads it by
running it. This app does not: the file is another program's, any addon can
write to it, and a line of Lua can do anything. It is read as text instead,
and only the one shape the game writes is taken:

```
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
```

A name, an equals sign and a value, where a value is a string, a number,
true, false, nil or a table of values under string or number keys
('["name"] =', "[12] =", "name =", or no key for a list's next item).
Strings take Lua 5.1's escapes, the decimal ones too ("\195\169" is the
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

### decode_elms

*[src/addon_markers.py:544](../src/addon_markers.py#L544)*

The markers of an Elms Markers share string, of every zone it names.
*addons* is the game's AddOns folder, for the pictures; *size* the
character's "Icon size" setting.

Design: Elms Markers. Version 3.1.0 by bitrock keeps a marker as four
numbers, the raw world x, y and z in centimetres and an icon number:

```
    positions[<zone id>][<n>] = { [1] = x, [2] = y, [3] = z, [4] = icon }
```

in SavedVariables\ElmsMarkers.lua, per character. Its share string is
the same four after the zone, entry after entry with nothing between:

```
    /1196//50000,20000,60000,1//1196//51250,20010,61500,13/
```

The string is read with the addon's own pattern, so an entry with a
sign, a point or a space in it is no entry, and what stands between
entries is passed over. The addon keeps only the string of the zone
the player stands in, and it was empty in all 26 character tables
measured, so the saved markers are read from the positions.

What the maintainer's file of 2026-12-22 (878 markers, 10 characters
with some) showed, and the reader does about it:

- A marker's four items are written [4], [1], [2], [3] and a zone's
  markers out of order: the game writes tables in hash order. They are
  read by key.
- Two zone tables have holes (46 numbers for 45 markers, 11 for 4):
  removing a marker empties its slot. The numbers present are taken in
  their order.
- 166 markers repeat another of the same character exactly: the
  addon's import appends without looking. A repeat is dropped.
- Two markers have the icons 487 and 4267 in the zones 483 and 7373,
  which do not exist, with x and z near 1,104,700 and y a hundred
  times that. They look like the addon's group share decoding three
  nearly equal numbers; in the game an unknown icon has no picture, so
  such a marker is never seen and never tidied away. A marker whose
  icon the addon has no picture for is dropped.

The icons. The addon names a picture for each number in a table of its
Lua, ElmsMarkers.iconData, and 32 of the 71 are files of another addon,
OdySupportIcons. Neither addon states a licence, so the app ships no
picture and no copy of the table: the table is read from the installed
addon, line by line as text, the way the players' icons are
(player_icon_book), and a marker's picture is the path it names there.
The path keeps the addon's spelling, 'elmsmarkers/icons/1.dds' for a
folder named ElmsMarkers, so whoever opens it has to look without
regard to case, and through player_icon_book.inside. With the addon
not installed, or a path that leaves the AddOns folder, a marker has
no picture. Every marker also carries a shape, a colour and a text of
the app's own to draw then, from what each of the 71 pictures shows
(_ELMS_LOOKS): a white digit or small letter, an arrow, a green tag, a
coloured square or diamond, some with MT, OT or a digit on them. A
number past 71 that a later version's table names gets its picture and
a plain circle.

The size. A marker has none of its own. The addon draws every marker
of a character at that character's "Icon size" setting over 64, times
OdySupportIcons' own size (128 when untouched), as an upright picture
that always faces the camera with its bottom edge on the point, and
OdySupportIcons scales a picture by 1000 over its distance in
centimetres, which keeps its size in the world. At 10 m that is 128
of the screen's 1,920 units, and with the game's field of view near
80 degrees across the screen shows 16.6 m there: about 1.1 m
(ELMS_SIZE_CM). This is arithmetic, not a measurement in the game, and
OdySupportIcons' own size setting is not read: for whoever moved that
slider, 32 to 256, a marker is a quarter to twice as large in the game
as here. Its place is right either way.

### decode_m0r

*[src/addon_markers.py:724](../src/addon_markers.py#L724)*

The markers of an M0R Markers string, which is both what the addon
shares and what it saves a profile as. *addons* is the game's AddOns
folder, for the pictures; *scale* the addon's size multiplier for all
markers; *group* the profile's name.

Design: M0R Markers. Version 2.2.3 by M0R_Gaming writes all the
markers of a zone as one string (its main.lua, MM.compressLoaded and
MM.decompressString):

```
    <zone]time]minX:minY:minZ]sizes]pitches]yaws]colours]textures]positions>
```

The zone and the time are decimal. The three least values are the
smallest x, y and z of the set in hex, raw world centimetres, and
positions is 'dx:dy:dz:text' for each marker, in hex from those, with
commas between. A marker's number is its place in that list, from 1,
and each of the five lists before it is 'value:1,2,3;value:4', the
markers a value is for:

- sizes: metres across, 1 when a marker is in no list;
- pitches and yaws: whole degrees, for a marker fixed in the world. A
  marker in neither list stands and faces the camera;
- colours: rrggbb, or aarrggbb when the marker is see-through, as the
  game's ZO_ColorDef writes one. White when in no list;
- textures: a texture's path, or ^ and the number of one the addon has
  a list of. A marker in no list is its text alone.

In a text a new line is written as a backslash and an n, and the five
signs the string is cut at (: , ] ; >) as U+E000 to U+E004. A marker
whose three numbers are no hex keeps its place in the count and is not
shown, and a number past the end of the list is passed over, where the
addon would stop with an error.

Height. The addon draws a marker about its middle, so the y of one
that stands is half its size above the ground: its presets for Sanity's
Edge are 50 cm above Crutch Alerts' places for the same spots, at a
size of 1 m. A standing marker's y is lowered by half its size here,
and one that is pitched by that times the cosine of its pitch, which
is nothing for one lying flat (-90 or 90) and all of it for one fixed
upright (0). A marker pitched more than 45 degrees is flat. Of the
1,140 markers of the addon's 35 presets, 922 face the camera, 199 lie
flat (190 at -90, 9 at 90), 13 are fixed upright at 0 and 6 lean, at
29 or 45 degrees, and count as standing.

The turn. A marker that lies is turned by its yaw, against the clock as
seen from above and with its top to the north at 0. That is the
addon's own sum: it gives the pitch and the yaw to the game's
SetTransformRotation, and for a marker that faces the camera it works
them out as 0 for one who looks north, 90 for one who looks west and
a pitch of -90 for one who looks straight down (its util3d.lua). One
pitched up, at 90, shows its back, so its top is to the south: half a
turn more. (It is the other way round from left to right as well,
which is not drawn: none of the addon's shapes shows it.) The turn is
the whole meaning of a chevron on the ground. The presets have 39 in 5
layouts, 37 of them turned, and in 'vAS 8 Lanes' 24 point along their
eight lanes. Before the turn was read all 24 pointed down the map,
101 to 165 degrees off (the second review of #550). A text on a marker
that lies is not turned with it: it is drawn the way the viewer reads.
A marker that is turned and not pitched (11 of the presets') faces the
viewer like the rest.

Texts. The game's own marks in a text are taken out, a colour's start
and end (|cRRGGBB and |r) and a picture's (|t...|t): a Marker has one
colour, and the replay draws plain text. 15 of the presets' texts have
such marks. A text keeps its new lines and its blanks (73 have a new
line), which the presets use to shift a text off its marker.

Textures. The numbers 1 to 6 are a circle, a hexagon, a square, a
diamond, an octagon and a chevron, for which the app has shapes of its
own when the addon's pictures are not at hand, and 7 is blank, for a
text alone. 8 to 21 are pictures: a photograph and
the game's own icons for the alliances, the roles and the classes. The
path of each is read from the list in the installed addon's Lua
(MM.builtInTextureList), like Elms Markers' icons and for the same
reason: no licence is stated. Without the addon, such a marker is a
circle in its colour with its text.

Checked on 2026-12-28 against two other ports of the addon's decoder,
written for the study before this one: the 35 presets decode to the
same 1,140 markers, place for place, with the same sizes and colours,
43 of them see-through, and the same texts but for the marks taken out
of 15.

### _m0r_book

*[src/addon_markers.py:960](../src/addon_markers.py#L960)*

M0R Markers' profiles from the tables of its saved file.

Design: M0R Markers' saved profiles. The addon keeps, for the whole
installation and not per character,

```
    Profiles[<zone id>][<profile name>] = { [1] = "<1000]17...", [2] = "..." }
    loadedProfile[<zone id>] = <profile name>
```

where a profile is its string cut into pieces of 1,900 bytes, at
most ten, and the zone's markers in the game are those of the profile
loadedProfile names, 'Default' when it names none (its main.lua,
MM.saveIcons). The pieces are joined in the order of their numbers.
The cut can fall inside a letter of two bytes or more, an accented or
a Cyrillic one, or the stand-in for a ':' (decode_m0r). So the bytes
are kept as they are read and made letters once the pieces are one
(_mended). Made letters piece by piece, a label over a cut had two or
three marks for a letter: tried with made-up profiles cut at every
1,900 bytes, at 58 of 241 cuts for a Cyrillic label and at 13 of 210
for 'Étage'.
The addon can show several profiles at once, which it does not save:
the one it names is shown here. Its size multiplier for all markers,
globalMult, is saved beside the profiles and applied.

The addon was not installed on the maintainer's machine, so no real
file was read: by the addon's source the table is
M0RMarkersSavedMarkers in SavedVariables\M0RMarkers.lua, with the
profiles under 'Default', '$InstallationWide' and '$AccountWide' on a
computer and under the account's name on a console, and an older
table, Markers, that the addon moves them out of. So the table that
holds 'Profiles' is looked for (_holders) in M0RMarkersSavedMarkers
and then in the file's other tables, and of several the one under
'$InstallationWide' is taken, else the first.

### decode_breadcrumbs

*[src/addon_markers.py:1030](../src/addon_markers.py#L1030)*

The lines of a Breadcrumbs share string. *width* and *alpha* are
the character's "Line width" and "Line opacity" settings.

Design: Breadcrumbs. Version 1.11 by TheMrPancake keeps a line as its
two ends in raw world centimetres and a colour,

```
    savedLines[<zone id>][<n>] = { x1, y1, z1, x2, y2, z2,
                                   colour = { r, g, b }, texture = 1..4 }
```

under the names x1 to z2, in SavedVariables\Breadcrumbs.lua, per
character. The colour is three numbers from 0 to 1. A line without one
is drawn in the character's own, the colour beside savedLines, and
white where that is none either (its AddLineToPool). A circle, a
polygon and a recorded path are saved as their lines. The addon makes an empty table for every zone the character
walks into: the maintainer's file of 2026-12-22 has 22 characters,
801 zone tables and lines in 6 of them, 129 lines in all.

A line has no width and no see-through of its own. The addon draws
every line of a character "Line width" over 20 metres wide, 6 when
untouched and so 30 cm (its Draw.lua gives the same call the line's
length in metres), at the character's "Line opacity". The line's
style, texture, is plain, fading or dotted and has no place in a
Marker.

The share string is numbers in hex with a semicolon after each, the
last too (its Encoding.lua):

```
    zone;minX;minY;minZ; colours;RRGGBB;.. points;dx;dy;dz;.. lines;colour;point;point;..
```

a count before each list, a point as its distance from the three
least values, and a line as the number of its colour and of its two
points, from 1. The addon writes a line's colour number in decimal
and reads it in hex, so a string with ten colours or more does not
come back as it went: it is read here as the addon reads it. A string
that ends early, holds something that is no hex or names a point it
does not have is no lines at all, as in the game, where the import
stops with an error. What follows the last line is not read, there
or here.

A colour's share becomes a byte by rounding down, as the addon does it
for the string, so that a saved line and the same line shared are one
colour: orange, 0.5 of green, is 7F both ways.

## Markers that addons place in the world: Crutch Alerts

### src/crutch_markers.py

*[src/crutch_markers.py:1](../src/crutch_markers.py#L1)*

Crutch Alerts' position markers, read from the copy of the addon the user
has installed: where a raid stands for a mechanic, as the addon shows it.

Design: Crutch Alerts' markers. Crutch Alerts, by Kyzeragon, has no markers
of the user's. Every place it marks is a number in its own Lua, and its
saved variables hold switches and sizes only (checked: the one x and y keys
in them are places of its panels on the screen). So the places are read
from the installed addon each time, and nothing of it is in the app: no
licence is stated for it, several layouts are credited there to other
players, and a copy would go stale at the addon's next update. With no
addon installed there are no markers.

No Lua is run. The places are in two tables of icons/WorldIcons.lua, read
as text by a small reader of Lua's table form (read_table): comments,
keys written bare or in brackets, tables in tables, strings and numbers.
True, false and nil are read as such, and one number over another
(183/255) as the number it makes. A value that is anything else, a name
such as C.RED, a call or a function, is kept as the text it was written
with (Opaque) and never worked out. An icon's size is such a value: a
function that reads a setting.

```
    local data = {
        ["Name1"] = {x = 1, y = 2, z = 3, texture = "...dds", size = Getter},
    }
    local iconGroups = {
        ["Group"] = {size = Getter, icons = {
            {x = 1, y = 2, z = 3, texture = "...dds", color = C.RED, text = "N"},
        }},
    }
```

x, y and z are the game's raw world centimetres, with y the height of the
ground: the addon lifts an upright icon by half its size itself. Three
sets are outside the two tables, in the file of their zone, and are read
from there: the ground circle of the Halls of Fabrication's triplets (the
numbers a function falls back on), the two places of Dreadsail Reef's
brands (a table) and the word "Exit" in Ossein Cage (a call's numbers,
whose height is the word's middle and is lowered by half its size, since a
Marker's height is the ground's). The files are the
ones the addon's manifest loads, found by name: of the 106 Lua files in
the installed folder 8 are ones the manifest does not name
(zones/trials/Sunspire.lua beside zones/trials/sunspire/Sunspire.lua),
which the game never reads.

Measured on version 2.30.0 as installed: 60 names in the first table and
16 groups of 118 icons in the second, 182 places with the three sets
outside them, and every one the same to the centimetre as in the study
made of the addon by hand. The five files read have 92 KB together and
5,100 words in the largest; they take 15 to 30 ms the first time, and
after that a call asks the disk for their times and sizes alone, about
2 ms. forget() drops what is held.

The tables name no zone and no boss. Which set belongs where is in the
zone's own code, which switches a set on for one boss, and a setting
chooses between rival layouts of one place. That code is not read: it is
Lua that runs, not a table. So SETS here says it, by the addon's names of
its sets: the zone, the settings that must be on or off, the setting the
size comes from, and the difficulty where the addon looks at it. DEFAULTS
has what the addon takes for a setting nobody changed. SETS was written
from the zone files and icons/WorldIcons.lua of 2.30.0 and DEFAULTS from
its main/CrutchAlerts.lua, and both **must be looked at when the addon
adds a set or a setting**: a set SETS does not know is not shown, since
nothing says where it belongs. unknown_sets() lists those, missing_sets()
the sets known here that are read from the installed addon no more,
missing_healths() the boss healths of HARD_MODE_HEALTH it has no more, and
changed_defaults() the settings whose default the installed addon has
changed, for a look on patch day (scripts/check_addon_markers.py).

Only the places a raid stands by are in SETS. Left out: the eight "Sphere"
places no code shows (LEFT_OUT), the seasonal hidden presents, the points
that are only measured from and never drawn (the Maw of Lorkhaj's pads,
Taleria's platform) and the strips of Storm Breath, which are telegraphs
of a moment.

What is shown: every set of the fight's zone that the settings and the
fight's difficulty leave on. The boss and the phase are not applied. A set
sits in its own boss's room, so the map decides: map_world turns a place
into a share of a map and drops what is off the map or on another floor.

The difficulty does not part that way. The layouts of the Chimera's three
rooms for hard mode, veteran and normal lie over each other (the second
glyph of hard mode is the first of normal), four of the Orphic mirrors are
there on veteran only, and so are Xoryn's Tempest and, on hard mode alone,
Lokkestiiz's places. The addon shows one layout, and so does read(), by
its *veteran* and *hard_mode*. Given all together, which is what this
module did first, the Chimera's rooms hold 36 numbers, 21 of them within
3 m of another number (the installed 2.30.0, 2026-12-28).

Veteran is on the log's ZONE_CHANGED line. Hard mode is not, and the addon
does not ask the game for it either: it compares the first boss's greatest
health with a number, and the log has every unit's greatest health.
HARD_MODE_HEALTH has the two numbers and hard_mode() the answer for a
fight. Of the maintainer's split logs (2026-12-28), 21 of the 42 veteran
ones of Sunspire hold Lokkestiiz's hard-mode health. None of the 16 of
Sanity's Edge holds the Chimera's, and 14 hold half of it, which the addon
takes for veteran. A difficulty the caller does not know is taken for
veteran, as 169 of the 185 logs of the seven zones are, and for not hard
mode: so a set of hard mode alone is shown only to a caller that says hard
mode, and no two layouts of one spot are ever given together.

The settings are the account's, the one that logged the fight
(Logger.handle), from the Options in the addon's saved variables, which
lua_tables reads; an account that is not there has the defaults, as it
would in the game, and so has everyone when there is no file. The addon
can keep one table for every account instead (installationWide), which is
then the one read. A file that is there and does not read, held by
another program or half written, is UNREADABLE and no markers: at the
defaults, which it was at first, a set the account had switched off was
drawn and of two rival layouts the other one, with nothing to say so (the
second review of #550). It lasts until the game has written the file, or
the other program has let it go.

A zone with sets that the settings or the difficulty leave none of is
SWITCHED_OFF and not NOTHING_HERE. With nothing changed in the addon that
is Ossein Cage, whose 59 places are off until its user turns them on.

An icon is drawn as the addon does where the Marker can say it: standing
unless the account's "flat" is on (an icon with text that says faceCamera
stands always), as wide as the size setting times the getter's factor
divided by 1.5 (the default of 150 gives 90 cm), and as see-through as
placedPositioning.opacity (0.8). A text that has no picture is half as
wide as that: the addon writes an icon's text at half the icon's size, and
a Marker that is a text alone is as wide as its font is high. So the
Chimera's numbers, on icons of 180 cm that show nothing else, are 90 cm.
Drawn at 180 a 1 was 1.3 m high where the addon's is 0.64. In the
isometric view they stand on the ground as every upright marker does; in
the game such a text hangs in the middle of its icon, 45 cm higher. The
addon's pictures are not the app's to ship, so a marker has a shape, a
colour and a text of the app's own, worked out from the texture's name
(glyph): the addon's textures are diamonds in four colours with a digit,
a circle, a square and chevrons. The path is given too, for a window that
draws the user's own file.

Every file is someone else's: a path stays inside the AddOns folder by
player_icon_book's rules, the path of a picture that a marker carries too
(a texture named //server/share/x.dds or ../../x.dds is a marker without a
picture), a file is at most MAX_FILE long (asked for
before it is read), tables are at most MAX_DEPTH deep, a number that is
not finite is no number, and what cannot be read is no markers and never
an error.

## Markers that addons place in the world: from the world to the log's map

### src/map_world.py

*[src/map_world.py:1](../src/map_world.py#L1)*

Where a place in the game's world lies on a map of the log.

An addon keeps a marker as a zone's id and the game's raw world position in
centimetres: x grows east, z grows south and y is the height
(addon_markers.Marker). The encounter log gives a place as a share of the
map its MAP_CHANGED line names, 0 to 1 from the map's left and top edge,
and no height. This module turns the first into the second.

Design: a world position on the log's map. The game's client has the two
tables the sum needs, and scripts/extract_map_world.py copies them into
data/client/map_world.json after a patch (it says where they are and how
they are read), with a third, of the rooms the game moves, which is
further down. The two are in one unit, in which the map of Tamriel is
2,500,000 wide:

- a zone has two scales, the units in one centimetre east and in one
  centimetre south, and an origin, where its world's (0, 0) lies;
- a map has a width, a height and the place of its left top corner.

So, for a marker at x and z in a zone, on a map:

```
    share across = (zone origin east  + x * zone scale east  - map left) / map width
    share down   = (zone origin south + z * zone scale south - map top)  / map height
```

and a map is ``width / scale / 100`` metres across. Nothing is turned or
mirrored: east in the world is right on the map and south is down. The two
ways are kept apart, because 33 of the 1,103 zones have unlike scales and
12 of the 2,648 maps are not square.

The map is asked for by the id on the MAP_CHANGED line, never by its
texture: 130 textures belong to several maps, and in 55 of them the maps
differ in size or place. The zone is the marker's own. The tables do not
say which zone a map is of, so the caller asks only about markers of the
zone the fight is in.

What was measured, on the client of 12.1.7 and the maintainer's logs and
saved markers (2026-12-28), with this module:

- Places with a known answer. The middle of three boss rooms that Crutch
  Alerts has as a world position, against the middle of where that boss
  stood in a log: 0.11, 0.36 and 0.73 m apart, on maps 1,077, 263 and
  709 m across. Maw of Lorkhaj's six cleansing pads, against the six units
  the log has there: 0.04 to 0.22 m, on a map 523 m across.
- A change of map. A player the log places within 1.5 s before a change of
  map and again within 1.5 s after it should be at one place in the world
  by both maps. Over 23 kinds of change in four trials, with 6 to 131 such
  players each, the middle gap is 3 to 6 cm in 12 kinds, 0.2 to 1.0 m in 7
  and 2.6 to 5.9 m in 4, where a door carries the player: three of those
  four give 3 cm to 1.0 m the other way round.
- A whole zone's markers. Of the markers the maintainer saved with Elms
  Markers, those within 1.5 m of where a player stood in a log of the
  zone: 141 of 152 in Kyne's Aegis, 121 of 130 in Lucent Citadel, 50 of 54
  in Sanity's Edge, 13 of 13 in Maw of Lorkhaj and 36 of 55 in Dreadsail
  Reef, with all 8 ends of the lines saved there with Breadcrumbs. Of the
  places in M0R Markers' own layouts, read with addon_markers.decode_m0r:
  81 of 84 in Kyne's Aegis and 65 of 68 in Lucent Citadel (44 to 69 and 28
  to 52 when moved 10 m). This is a coarse test, which shows only that
  nothing is turned, mirrored or tens of metres off: moved 3 m in any of
  eight directions the first three counts of saved markers are still 130
  to 138, 111 to 117 and 45 to 51, and in Dreadsail Reef 125 of the 625
  moves of up to 12 m each way count more than no move. Counting the
  players' places within 1 m of a saved marker instead, no move is the
  best of the 625 in Kyne's Aegis alone (16th to 236th in the other four).

A log's place has four decimals, which is 3 to 12 cm on maps 263 to
1,180 m across: a marker cannot be placed closer than that.

Floors. Where maps of one zone lie over the same ground at different
heights, the table gives each the heights its ground lies between, and
on_map leaves out a marker that is not between them. Two rooms have them:
Lord Falgravn's three floors in Kyne's Aegis, and the Reef Guardian's room
and the cave under it in Dreadsail Reef. The generating script says on
what evidence, and which other places it knows of and has none for. A map
without them takes a marker of any height.

Rooms the game moves. The client has a third table: 447 records, each a
zone, a box in the zone's world, two heights, an offset, a scale and, in
196 of them, a map. The file has the 421 that are of a zone: 192 name a
map, in 81 zones, and 229 name none, in 40. A room in such a box is kept
apart from its zone's ground. An addon is given the place in the box, the
raw one, and keeps that. The log, and the zone's other maps, have it at

```
    offset + the box's lower corner + (raw - the box's lower corner) * scale
```

east and south each with its own offset and scale (77 of the 421 have
scales more than a hundredth apart). The map a room names is in the raw
frame: on it the sums at the top hold as they are. That is so where the
room's box lies on that map, as it does for 191 of the 192. The other
room names a map of the ground it is drawn on, and is read as a room that
names no map (further down). So place() gives, for a marker and a map:

- in a room, on the map that room names: the sums at the top;
- in a room that names another map: no place, for the room is not on that
  map;
- in a room that names no map: the marker moved as above, and then the
  sums, on whatever map is asked about;
- in no room: the sums, as before;
- and on a map that a room names, a marker that is not in that room is
  first brought into the room's frame, by the room's move the other way
  round. That goes for a marker in a room with no map as well, after its
  own move.

A marker is in a room when the box holds its x and z, edges included, and
its height is one of the room's.

What that rests on (2026-12-28, the client of 12.1.7 and 444 logs, with
391,319,143 places, of the units each log had introduced, on 322 maps of 96
zones):

- The move. A unit the log places within 1.5 s before a change of map and
  within 1.5 s after it should be at one place. By the two tables alone
  and then with the room's move, the median gap is: in Kyne's Aegis, from
  the main map to the top floor of Lord Falgravn's room, 711.5 m and
  0.37 m (443 units); in Falkreath Hold 110 m and 0.58 m into its room (28
  units) and 110 m and 0.06 m out of it (21); on Tempest Island 278 to
  517 m and 0.04 to 5.1 m (16 units over six kinds of change); in zone
  1261, from map 1887 to map 1940, 4,000 m and 0.11 m (1 unit), and 1.0 m
  with the move the other way (4).
- The corner. Turning the scale about the box's higher corner, its middle
  or the zone's (0, 0) instead gives 15.8, 7.7 and 19.7 m in Kyne's Aegis
  and 58 to 1,828 m on Tempest Island. In The Cauldron the logs' 549,113
  places on the map are all inside the ten rooms' moved boxes with the
  lower corner, 418,890, 536,296 and 72,389 of them with the other three,
  410,572 with the offset and no scale, and none with no move or with the
  move the other way round.
- A spot in both frames. Code's Combat Alerts notes one spot of Lord
  Falgravn's room as the raw position and as the game's own. The room is
  three records with one box, one for each floor's map, whose offsets are
  40 cm apart. The move of the first gives the game's position to the
  centimetre and the other two do not, though the spot is on the middle
  floor, the second record's: the game moves a place by the first on
  every floor. Here a place in a room is not moved on the room's own map,
  which is to move it by that map's record (see the floors' corners,
  further down).
- A room's own map. The log's places lie on a grid of whole units. On the
  eight own maps the logs have enough places on (596 to 598, 1322, 1806 to
  1808 and 2200) the grid has floor(the map's width * the room's scale)
  steps each way, 510 by 511 for a map 460 wide, and not the table's
  width: the unit is the moved frame's and the place is the raw one, in
  that unit. With the table's rows as they are, the units above land the
  0.06 to 0.58 m given there. Map 1773 has no change of map in the logs
  and maps 1773 and 1940 are too wide for the grid to show.
  scripts/check_map_world.py tests seven of the eight after a patch, and
  one side of the eighth, map 2200, whose other side has 99 different
  values of the 100 the check asks for.
- A map the room's box lies on. By the two tables, the part of the
  smaller of a room's box and the square of the map it names that lies on
  the other is 0.80 or more for 191 of the 192 rooms, 0.99 or more for
  167 of them, and nothing for one. Room 367 of Crimson Cove (zone 138)
  names map 2700, which has the picture and the row of the dungeon's map
  990: the box lies wholly off both, and the box moved lies wholly on
  both. So that map is in the moved frame, as the zone's ground is.
  HarvestMap, an addon the maintainer has, saves the raw position of
  each thing it finds with the picture of the map it was found on. It
  has 15 under that picture, none of them in the room: all 15 are on map
  2700 by the two tables as they are and none when brought into the
  room's frame. A map is therefore a room's own when a half or more of
  the smaller of the two lies on the other (OWN), and room 367 is moved
  onto both maps as a room with no map is. No log here has zone 138.
- Rooms with no map. Nine zones of the logs have such rooms and one has
  places in them, The Cauldron: ten rooms, 1.17 to 1.46 times as large on
  the map and 1,355 to 1,758 m from their boxes. Of its 549,238 places in
  three logs, 549,113 are on the map and every one of those is inside a
  moved box, which they fill to its edges. By the two tables alone the
  boxes lie 1.27 to 2.31 map widths across, off the map. The grid in a
  moved box is of the map's whole units, so the game rounds after the
  move, and the grid says nothing of the scale. None of the 1,711 places
  in the marker files looked at is in a room with no map.
- Raw positions with a known answer. HarvestMap's saved file has 15,385
  positions in 209 zones, and 3,226 of the older ones also have the place
  LibGPS gave on the map of Tamriel. 24 are in a room with no map, in ten
  rooms of four zones. Ten of them are The Cauldron's, saved under its
  map's picture: none is on that map by the two tables alone and all ten
  are by place(). Five have a place on the map of Tamriel, in rooms 1,
  12, 87, 88 and 96 of zones 584, 643 and 1161: place() puts them 0.3 to
  1.4 m from it and the two tables alone 1,138 to 2,184 m. Three of
  those rooms have a scale other than 1, and turning it about another
  corner gives 218 to 2,542 m.
- A room on a map that is not its own. 105 of those 1,711 places are in a
  room that has a map, all in Lord Falgravn's: 68 saved with Elms Markers,
  9 in Crutch Alerts' files (the eight it marks there and one of its
  seasonal presents, which the app leaves out) and 28 of M0R Markers'
  layouts. The two tables alone had them off the main map's left edge, so
  they were not drawn there before either. Moved, they would lie on ground
  that is in use for itself: the log has 395,942 of the main map's
  26,243,916 places there, 18,361 of them within 3 s of a change to or from
  a floor, 133,284 more than 30 s from any, and 68,427 not a player's.
- Ground on a room's own map. The log goes on naming a floor's map for a
  player outside the room. Of the 8,074 places it gives a player outside
  the room's box on the top floor's map, 5,612 are on the main map when
  brought back by the room's move, 4,512 of them within 1.5 m of where a
  player stood there. Read as they are, 804 are on the main map and none
  is that near a player's place. So a place outside the room is in the
  moved frame on that map too, which is the last line of the list.
- The ground a room is drawn on. On a floor's map the ground of the main
  map that Lord Falgravn's room is drawn on (the 395,942 places above)
  has the place the room's own position has: two positions, one place. A
  marker saved on that ground, where the square of the top floor's map
  holds it, is drawn on that map, whose floor takes every height from
  181 m. That is where the log has a player who stands there while the
  floor's map is named (the line above). None of the 1,711 places is
  such a marker: the nearest is 6.9 m off that square.

Nothing that was drawn moved. For those 1,711 places on every map of their
zone that the logs have, 7,746 pairs, on_map() gives what it gave before
the rooms were read, 1,794 places. place() differs in 567 pairs, all in
Kyne's Aegis, and on_map() gives none of them a place before or after: the
105 places in the room have none on the main map now, and the other 154
are moved 6.2 to 8.5 map widths on each of the three floors' maps. Two of
those, at a height of 250 m, now lie on the square of the bottom floor's
map, whose floor ends at 111 m.

What stays open:

- The floors' corners. The places' grid gives the three floors' corners in
  the moved frame to the unit, and they are not where the move puts the
  table's: the rows as they are put a place 0.33, 0.28 and 0.34 m off at
  the middle of the three maps. Units that change floor land a median 0.33
  to 0.65 m apart (six kinds of change, 15 to 804 units), and 0.01 to
  0.25 m with the corners read from the grid. Those are one room's
  figures with no rule for the next room, and are not applied.
- Heights. 71 of the 421 rooms have a height on one side or on both. They
  are read as a floor's are, from the lower up to the higher, with 0 for
  no end: two pairs of rooms with one box and one move name the maps of
  two floors, and their heights meet (0 to 2,180 and 2,180 to 3,265; 0 to
  13,200 and 13,200 to 18,000). Four rooms lie between heights 13 to
  214 cm apart. HarvestMap's positions test it in one place, zone 849,
  where the boxes of three and of four rooms at different heights hold
  one position: the position at 65.5 m was saved under the map of the
  room from 57 to 80.9 m, and the one at 24.3 m under the map of the
  room that ends at 30.5 m. The logs have places in one room with a
  height, Falkreath Hold's, which ends at 222 m, and a log gives no height
  to test it by. No marker looked at is in such a room.
- Maps that lie on the box of a room with no map. By the two tables, 47
  maps that no room names hold a half or more of such a room's box and
  less than half of the box moved: 163 pairs, of 81 rooms in 16 zones.
  Maps 1912 and 1913 are little more than the box of rooms 122 and 123
  of zone 1208 (0.95 and 0.97 of the box is on the map, and is 0.97 and
  all of it), and The Cauldron's nine older maps (1960 to 1968) each
  hold the box of one or more of its ten rooms. A marker in such a room
  is moved on these maps as on any other and so is off them, where the
  two tables alone had it on them: HarvestMap's six positions of 2021
  under three of The Cauldron's older maps were on those maps and are
  not now. Whether the game has such a map in the raw frame today is not
  known. The map table names no room for any of them, and no log of the
  444 has one of them in the zone of such a room (seven are maps of theirs
  in other zones); they have The Cauldron on map 2042 alone.
- Boxes that share ground: 101 pairs of rooms of one zone, in 27 zones. A
  marker in several is in the smallest box, and among rooms of one size in
  the one that names the map asked about. Ten groups of rooms have one
  box: seven are told apart by the maps they name, as Lord Falgravn's
  three, two by their heights, and one is the same row twice, with no
  map. In 21 of the 24 pairs of a room with no map and a room with one,
  the first is drawn wholly inside the second, a room within a room. Not
  tested on a log.
- A marker's size. A room with no map is drawn larger or smaller than it
  is. Its markers are put in the right place at the size the map's own
  scale gives them: metres_across() is the map's.

What it cannot do. A zone, a map or a room newer than the table has no
row. A zone or a map gives None until the script is run again, and a new
room's markers are placed as its zone's ground.

The file is the app's own, read once and kept. A file that is missing gives
None for every place and is asked for again the next time; one that is not
what the script writes gives None from then on, and a row that is not four
numbers is a zone or a map the app does not know. A room's row that is not
its twelve numbers is left out alone, and a file with no rooms moves none.
This module does not import Qt, so self_check can read the table with it.

### scripts/extract_map_world.py

*[scripts/extract_map_world.py:1](../scripts/extract_map_world.py#L1)*

Read from the installed game where its zones and its maps lie in its world,
so that the app can put on a map what an addon keeps as a place in the
world: data/client/map_world.json (src/map_world.py reads it and has the
sums).

```
    python scripts/extract_map_world.py           read the client, write the file
    python scripts/extract_map_world.py --pairs   and list every pair of maps that lie over one another
                                                  and have no floors
```

Design: places in the world, from the client's own tables. An addon keeps a
marker as a zone's id and the game's world position in centimetres. The
encounter log gives a place as a share of the map its MAP_CHANGED line
names. Three of the tables in archive 0 of depot\eso.mnf join the two:

- the zone table: for each zone, how many units one centimetre of its
  world is, east and south, and where its world's (0, 0) lies in those
  units;
- the map table: for each map, its width, its height and its left top
  corner in the same units. In them the map of Tamriel, map 27, is
  2,500,000 wide and starts at (0, -350,000). LibGPS, the library addons
  convert map places with, has the same width as its
  DEFAULT_TAMRIEL_SIZE;
- the table of rooms: for each room the game keeps apart from its zone's
  ground, the zone, the room's box in the zone's world, how far and at
  what scale the game moves what is in it and, for some, the map that is
  the room's own (further down).

Every zone and every map that the extractor reads goes into the file,
whatever it is a map of, and every room of a zone: on the client of
December 2026 (12.1.7) 1,103 zones, 2,648 maps and 421 rooms, in 164 KB,
where a list of the maps wanted would have to be kept by hand. That is not
all the client has: it holds a second, larger copy of each table, which
the extractor cannot read (the second trap below). Four of the maps have
no size (1853, 2630, 2650 and 2863) and the app takes them for maps it
does not know. The texture
names stay out: the app asks by the map's id, because 130 textures belong
to several maps and in 55 of them the maps differ in size or place.

Finding the tables. The archive holds 475 tables the extractor can read and
names none of them, so a table is known by what is in it and not by a
number: the map table is the one with a map of the texture tamriel/Tamriel,
the zone table the one where nine records in ten hold a zone's four
numbers (zone_row), and the table of rooms the one where nine in ten are a
room's (room_row): 81 bytes, with a box whose corners are in order and two
scales between a thousandth and a thousand. All 447 of its records are,
and 3 of the 2,110 records of the three other tables whose records are 81
bytes long. Each is looked for first where it was last seen, its FileIndex
in the client's file table (LAST_SEEN: 0x32, 0x48 and 0x12f on the client
of 12.1.7), which takes one extractor run of 3 s for each, and the whole
run 14 to 21 s. A table that is not there is looked for in the whole archive,
and the report then names the number to put in LAST_SEEN: such a run took
46 s and 3.2 GB of temporary files when there were two tables to find.
With three, and the rooms' number put wrong on purpose, it took 61 s in
one run and 148 s in another, on a machine busy with other work, named
0x12f and wrote the same file, byte for byte. Of the 474 tables of up to 16 MB exactly one
passes each of the three tests; the one longer table is not read (all
measured 2026-12-28).

Two traps in the file table:

- The extractor's -s and -e count the files of archive 0 in the order they
  lie in it (the Offset column), not by the Index column, and not by the
  Index plus a constant, which is what holds in the archives of pictures
  (extract_ability_icons.calibrate_offset). The file that comes out is
  named by its Index, and its content is checked in any case.
- Each number has two rows of records. The extractor writes one of them as
  a table and the other as a file it cannot read (.dat): Index 78 and
  1,295,766 for the zones. The later is asked for first, and the other
  only when that one does not give the table. The two are not one table
  twice. The row after each lists its records, in 30 bytes and 8 more for
  each: 8,854, 21,214 and 3,606 bytes for the three tables that are read,
  which is their 1,103 zones, 2,648 maps and 447
  rooms. By the same sum the copies that are not read have 1,372, 2,722
  and 479 records: 269 zones, 74 maps and 32 rooms more. What those are
  cannot be said, nor whether the rows that both have agree. No map of
  the maintainer's 444 logs is missing from the file
  (scripts/check_map_world.py), and a marker in a room that only the
  other copy has would be placed as ground. Every run prints the counts
  (tell_copies), so that a patch that moves them apart is seen.

The layout, found by looking at the bytes. A table as the extractor writes
it with --extractsubfile combined is sixteen bytes (fa fa eb eb, a version,
the count of records, the table's kind) and then, for each record, its
length twice, its packed length and that many bytes of zlib. Whole numbers
are big-endian. A map's record has the length of its texture name at byte
25, the name, a zero byte, four bytes, then width, height, left and top,
and its parent map's id 30 bytes after the name. A zone's record holds the
number 1, the two scales as little-endian floats, the two origins as signed
whole numbers and the numbers 5 and 50 (ZONE_MARK), at a place that moves
with the names before it, so the record is searched for them. Both layouts
had been worked out twice before, in two studies whose scripts did not see
each other's. This script agrees with both on every one of the 1,103 zones
and on every map each of them read, 2,648 and 2,643. A room's record is 81
bytes: its id, 21 bytes that are not read, then from byte 25 the zone's
id, the box's lower and higher x and its lower and higher z, two heights
and the offsets east, up and south, all signed whole numbers, three
scales as little-endian floats at byte 65 and the map's id at byte 77.
That layout was worked out once before, by a review of this script, and
room_row agrees with it on every field of the 447 records.

Rooms the game moves (the third table). Of its 447 records, 421 are of a
zone, 192 of them naming a map, and go into the file as twelve numbers
each. The other 26 are of zone 0, three of them with a box of no size, and
stay out. No record names a zone or a map that the other two
tables do not have: one that did would be left out and listed in the
report. The offset and the scale of the height are not kept, since the log
has no height: the offset is not nought in 23 of the 447 records (21 of
the 421 of a zone) and the scale is not 1 in 16, and 0 in eight of those,
which is why a record is not known by it. Nor are the 21 bytes after the id, the last four of which
look like the time the record was made. Two heights are kept: 71 of the
421 rooms have one or both, and two pairs of rooms with one box and one
move are told apart by them and by the map each names. src/map_world.py
has the sums, what they were measured on and what is not tested.

Floors that lie over one another (FLOORS). The log has no height. Where
maps of one zone lie over the same ground at different heights, a marker's
east and south alone put it on each of them, so the file gives such a map
the heights its ground lies between, and the app draws a marker there only
when it is between them. A row is added only on evidence, which is written
here. Two rooms have rows: Lord Falgravn's in Kyne's Aegis, and the Reef
Guardian's in Dreadsail Reef, further down. Lord Falgravn's room has three
floors (maps 1806, 1807 and 1808, which are 92, 102 and 115 m across and
lie on one another). Measured 2026-12-28 on the maintainer's saved markers
and logs:

- The 68 markers saved in that room lie at three heights: 216.7 to 217.2 m
  (44 of them), 145.7 m (10) and 70.7 to 77.1 m (14), with 71 and 69 m of
  nothing between them.
- The client calls the three maps' pictures Floor001, Floor002 and
  Floor003, and a fight goes through them in that order: in 34 logs the
  map changes inside a fight from 1806 to 1807 51 times and from 1807 to
  1808 45 times (from 1806 to 1808 16 times, from 1808 to 1806 25 times,
  from 1808 to 1807 once and from 1807 to 1806 never).
- The first is the top: map 1806. All 44 markers of that height lie within
  1 m of where a player stood on 1806, in three logs; 27 of them do on
  1807 and 26 on 1808. It is also the map a group arrives on: all 31
  changes from the trial's main map are to 1806.
- The second is the middle: map 1807. Crutch Alerts has eight places it
  calls the second floor, all at 145.7 m. On 1807 a tenth of the players'
  places in the log are within 1 m of a saved marker of that height
  (10.3%, against 5.7% on 1806 and 2.8% on 1808), and the middle of the
  boss's places there is 1.7 m from where Crutch Alerts has the main tank
  on the second floor (5.8 m on 1806 and 8.5 m on 1808).
- That leaves the lowest for the third, map 1808. The players' places in
  the three logs looked at do not show it by themselves: the six markers in
  the middle of that height have 6.2% of them within 1 m on 1808 and 12.4%
  on 1807, and the other eight stand in a ring 35 to 38 m out, where no
  player stood within 2 m on any of the three maps. All 444 logs together
  do: the six have 5.0% on 1808, 3.1% on 1807 and 2.4% on 1806, and a
  player stood within 2 m of five of the eight on 1808, of one on 1807 and
  of none on 1806.

The floors are cut half way between those heights, at 181 m and 111 m. The
top floor takes everything above and the bottom one everything below, so a
marker hung in the air over the top floor is still on it. With them each
of the 68 markers and of the eight places is on one map only.

The map table has a number of its own on those three maps, 103, 104 and
105, which looks like the floor and is not: it is the id of the map's
record in the table of rooms. 215 maps have a number there, 20 bytes from
the record's end. For 193 of them the room of that id names the map back,
19 have 1 or 256, which is something else, and 3 (maps 108, 2021 and 2082)
have a number that is no room's. The other way round, 196 rooms name a
map, no two the same one, and three of those maps (1344, 1747 and 2475) do
not name the room. The file takes a room's map from the room's record
alone.

The three maps' sizes are right, and are not to be mended by the places of
a log. Those lie on a grid of 510 by 511, 567 by 569 and 638 by 640 steps
where the table has the maps 460, 512 and 576 wide, as if it were a tenth
too small. The grid is in the frame the room is moved to, 1.1087 and 1.112
times as large: its steps are the whole part of the map's width times the
room's scale (460 * 1.1087 is 510.0 and 460 * 1.1120 is 511.5), as they
are on the five other maps of a room that the logs have enough places on.
A marker is kept in the frame before the move, where the table's sizes
hold. Tried on 443 units the log has on the main map and within 1.5 s on
the top floor, a median 25.1 m from its middle: with the table's rows they
are a median 0.37 m from where the log has them (a quarter of them within
0.34 m and three quarters within 0.42 m), and with rows fitted to the grid
2.71 m (1.92 and 4.30 m).

Dreadsail Reef's two. The Reef Guardian's room and the cave under it are
maps 2183 and 2184, whose pictures the client calls b2 and b2under: one
square 269 m across, their corners 0.4 m apart, and a fight goes from each
to the other (11 and 9 changes inside a fight in two logs). Measured
2026-12-28:

- The maintainer's 13 markers there are all at 398.0 m, and all are on the
  ground of 2183: each is within 2.3 m of one of the 119,600 places that
  four logs give a player on that map, 12 of them within 1.5 m. On 2184,
  with 15,371 places in two logs, six are within 0.7 m and the other seven
  are 7.5 to 39.8 m from any place a player stood.
- Another addon has to tell the two grounds apart in the game and does it
  by the player's height: Qcell's Dreadsail Reef Helper (2.0.3) draws its
  line at 370 m and notes the room at 390 to 400 m and the cave at 360 m.
  The six places it keeps for the room, at 401 m, are within 1.1 m of a
  player's place on 2183; on 2184 four of them are 6.8 to 41 m from any.
- Its six places in the cave, at 361 m, do not tell the maps apart by
  themselves: four are within 0.7 m of a player's place on 2183 and three
  within 0.6 m on 2184. That 2184 is the lower ground rests on its
  picture's name and on that addon's line.

So the room is cut from the cave at 370 m, 28 m under the markers and 9 m
over the cave's places. Before these rows every marker there was drawn on
both maps, seven of the 13 on 2184 where no player stood in the two logs
looked at.

What has no row for want of evidence: every other pair the report counts,
and pairs that overlap by less than it asks for, as Asylum Sanctorium's
atrium and its upper level do (1391 and 1392: 82% of the second is on the
first; found by the second review of #550). A marker on one of those shows
on both maps, until somebody finds at what height the one ground ends and
the other begins.

The report of pairs. So that the next such place is noticed, the script
finds the maps that lie over one another: two maps with one parent map, or
a map and its parent, not of the same texture, where nine tenths of the
smaller lie on the larger and the smaller has a quarter of its area or
more. That is how stacked floors look in the table, and so do rooms drawn
twice. A map with a small map of one of its rooms is not counted, nor are
neighbours whose squares only touch: of the 322 maps in the maintainer's
logs, 168 pairs of one zone share some ground. On the client of 12.1.7 the
rule finds 944 pairs, 940 of them without floors. Eight of those are
between two maps of the maintainer's logs: Aetherian Archive's middle and
bottom (645 and 646), two of Red Petal Bastion's inside maps (2046 and
2097), Dragonstar Arena's ninth round and its crypt (691 and 681), and five
among the maps of Elden Hollow and Elden Root, Fungal Grotto and Crypt of
Hearts. A run lists the pairs without floors that have a map that is new or
has moved since the file was written, and --pairs lists all 940.

The file is one line for a zone, a map, a floor or a room, sorted by id, so
that a patch shows as the rows it changed. Its date is that of the last
change to a row; the client's version is that of the client last read. A
second run on one client writes the same bytes. The game
folder is only read. Needs what extract_ability_icons.py needs, whose
helpers this script uses, and nothing else.

### scripts/check_map_world.py

*[scripts/check_map_world.py:1](../scripts/check_map_world.py#L1)*

Check the sizes of the maps in data/client/map_world.json against real
logs: a local tool, run after a game patch, once
scripts/extract_map_world.py has written the table again.

```
    python -X utf8 scripts/check_map_world.py [<folder | logs.tsv | log> ...]
        [--workers 12] [--table FILE] [--list]
```

With no log named, the app's split folder is read (its setting). A folder
gives every *.log in it; a .tsv lists logs (the path in the last column,
'#' lines skipped), as check_fight_reread.py reads one. The logs are read by
--workers processes, each log by one of them, the maps are judged by as
many, and zipped splits are not read. --table checks another file than the
bundled one, and --list prints a line for every map of the logs. Nothing is
written, and only counts, zone ids, map ids and game versions are printed,
never a name.

Design: the grid a map's places lie on. The log gives a unit's place as a
share of the map its MAP_CHANGED line names, with four decimals. The game
works that share out from a position in whole units of the map table, the
unit in which the map of Tamriel is 2,500,000 wide (src/map_world.py):

```
    share = (the position in whole units - the map's left edge) / the map's width
```

So the shares one map has in the logs lie on a grid with as many steps as
the map is wide, and a size is checked without a place whose answer is
known. For the shares x of one side and a size w, the mean of
exp(2 pi i x w) is 1 when the grid has w steps, and near 0 for another w.
The four decimals blur a true grid to sin(a) / a, with a = pi w / 10,000:
0.90 for a side of 2,500 steps and 0.64 for one of 5,000. A side's
strength here is the real part of that mean over what a true grid gives,
so about 1 for the table's size when it is right. The real part and not
the mean's size, because the map's edge is itself on a whole unit: a grid
of the right step that starts between two units is no pass. The mean says
how far off a size is and finds the size the logs suggest. What a side is
tested on is the grid's lines as four decimals write them
(written_share).

On a map that a room names (map_world, "Rooms the game moves") the grid is
in the frame the room is moved to. It has the whole part of the map's
width times the room's scale east steps across, and of its height times
the scale south down: 510 by 511 for map 1806, a floor of Lord Falgravn's
room, which the table has 460 wide. That is what is tested there, so a
room's scale is
checked with its map's size. A room that names no map leaves its zone's
maps as they are: its places are on the map's own grid.

The verdicts, for each map of a zone that the logs have places on:

- ok: both sides have the values their size needs, and neither is
  contradicted;
- fails: a side is contradicted. The lines say why, and give the size the
  logs suggest for that side (suggested() says how it is found), or say
  that they give none;
- not testable, too wide: a side has more than WIDEST (8,500) steps. A
  true grid's mean is 0.17 there and falls to 0 at 10,000 steps, where a
  step is one ten-thousandth and every place is on the grid;
- not testable, too few places: a side has fewer different values than
  its size needs. That is FEWEST (100) up to 5,800 steps: a hundred
  values next to one another tell a size 1% off
  (tests/unit/test_check_map_world.py), and fewer tell less. A wider
  side needs more, 600 at 7,500 steps (needed() says why);
- not in the table: the logs name a map the table has no size for.

A side with FEWEST values or more is contradicted in one of four ways
(asked):

- under EXACT (0.99) of its values are written lines of the table's
  grid. This and not the mean is the test: written_share() has a right
  size the mean fails and wrong sizes it passes;
- they are, and are all lines of a whole part of that grid as well, a
  half or a third: the table has a whole multiple of the size
  (whole_part);
- the grid has more than 5,000 steps and the values are lines of the
  grid of 10,000 less: four decimals give the two one mean
  (off_the_lesser);
- the side is too wide to test, and yet its values lie on a grid.

A map that cannot be tested is asked too, each side that has FEWEST
values: a wrong size in the table may be what made the map too wide, or
made it need more values than it has. It fails when a side is
contradicted, and is not testable when none is.

Only the different values of a side count, not how often each was
written, so a unit that stands still weighs as one place. A place more
than half a map off the map's edge is left out, and so is a unit the log
puts at 0, 0, which is how it writes a unit that has no place.

What the test cannot see:

- a size next to the true one, where the places are in the corner the
  map's edges start from: the lines of 5,000 and of 5,001 steps are
  written alike for the first quarter of the side;
- 10,000 less the true size where too few lines tell the two: next to
  5,000 steps (a grid of 5,015 has 30 lines that the one of 4,985 has
  not), and at 5,040, 5,200 and 6,000 (off_the_lesser);
- any wrong size on a side with fewer than FEWEST values, and a wrong
  size over WIDEST on a side that is truly that wide;
- where the map lies, beyond its edge being on a whole unit, and the
  zone's centimetres to a unit: map_world's docstring has the places
  those were measured on.

A strength has no upper bound here, and a right size is not always 1.
Where the steps divide 10,000 evenly every place is written exactly, so
the mean is 1 and the strength is 1 over what a true grid gives: 1.11
for a side of 2,500 steps, pi / 2 for one of 5,000. At a simple part of
10,000 the rounding is uneven all along the side: 4,000 steps give 0.86.
And next to a size that divides evenly it drifts slowly along the side,
so that a part of the side gives more or less than the whole: of 4,999
steps the first fifth gives 1.19, the middle three fifths 0.87 and all
of them 1.00. The weakest side measured, 0.92, has 4,985 steps.

Each client is judged by itself. A log's BEGIN_LOG line names the game's
version, and a map is judged by the logs of the newest version that have
enough of its places: a map the game changed is then not failed by the
logs from before. The report says how many maps were judged by which
version's logs. A map that fails on logs older than the table's client
may only have changed since: play it, or give it a line in KNOWN with
the reason.

Measured 2026-12-28 on the maintainer's 444 split logs (39.6 GB, clients
11.2 to 12.1) against the table of the client of 12.1.7, with this
script:

- The whole folder is read, with no cap on a log's lines or on a zone's
  logs: 393,150,266 places on 322 maps of 96 zones, in 35 to 82 s over
  ten runs with 12 workers on 24 processors, the slowest with other work
  on the machine, and judged in 13 to 26 s by as many. One
  worker read 12 of the logs, 1.0 GB, in 10 s, and one processor asks
  the sides that are too wide for a grid in 102 s.
- 200 maps could be tested and all 200 pass, 7 of them a room's own at
  the room's scale: 106 by the logs of 12.1, 72 by those of 12.0 and 22
  by those of 11.3. Of the 347,937 values of their 400 sides 8 are no
  written line of the table's grid, and the lowest share of a side is
  0.996. At a size a tenth or 1% larger or smaller no side has EXACT.
  The sides have a strength of 0.92 to 1.14, the 30 of more than 6,000
  steps, on 15 maps, 0.96 to 1.14, and all of them at a size a tenth
  larger or smaller -0.23 to 0.11.
- 122 could not be: 85 are too wide, 77 of them over 10,000 steps, and
  37 have too few places, one of them a room's own and 8 with a side
  over 6,000 steps. 141 of their sides have FEWEST values or more and
  were asked, 126 of them over WIDEST: nothing contradicts one. No log
  names a map the table lacks.
- The rooms' scales are tested with the sizes. Six of the seven own maps
  have a scale other than 1: at the table's own size 1.9% to 59.8% of a
  side's values are written lines, and at the size times the scale all
  are. And it is the whole part of that: with one step more, 10.3% at
  the most are, on the seven. An eighth own map, 2200, has 130 values on
  one side and 99 on the other, one too few: the one side is asked, and
  all its values are lines at the room's scale.
- It can fail. Against the table as it was before the rooms were read
  those six maps fail, and map 2200 by its one side, and the exit status
  is 1. The logs give the six 1,886 by 1,886, 1,983 by 2,027, 3,195 by
  3,153, 510 by 511, 567 by 569 and 638 by 640 steps, and that side of
  map 2200 1,274, which is what the rooms give now.
- A wrong size was given to one map at a time, both sides, for each of
  the 200 that pass. A tenth or 1% more or less, a half, twice and three
  times the size: all 200 fail. A thousandth more or less, one or two
  steps more: every map whose grid that changes fails, 185, 198 and
  199. 10,000 less the size: 199 fail, and the other has 4,985 steps.
  Each side that fails is given its right size but one: suggested()
  gives 5,369 for the 188 values of a side of 5,371 steps. It does on
  the right table too, where it gives the table's own size for the 399
  other sides that pass.
- main() exits 1 on a wrong size that makes a map too wide to test, with
  these places: map 1805 (5,901 steps) at twice its size, and map 685
  (8,252 steps) a tenth larger, each fail with the right size named.

The exit status is 1 when a map fails that is not in KNOWN, when a line
of KNOWN no longer fails, when no map could be tested at all, and when a
log could not be read, which may be the log with the map that fails;
else 0.

### needed

*[scripts/check_map_world.py:348](../scripts/check_map_world.py#L348)*

The different values a side of *steps* steps needs before it is
judged, *least* or more. The wider the side, the more the four
decimals move a place off its line, and the more the strength of a
right size is spread about 1: over n values by the square root of
v / n, where v is the mean of cos squared over the rounding,
1/2 + sin(2 a) / (4 a), over the true grid's mean squared, less 1. A
side needs values enough for PASS to lie SPREADS of that under 1:
FEWEST up to 5,800 steps, 117 at 6,000, 600 at 7,500 and 2,432 at
WIDEST. A wrong size needs fewer to stay under PASS: its mean is
spread 1 / sqrt(2 n) about 0.

Tried on made-up grids of 3,001, 5,901, 7,499 and 8,251 steps, 400
draws each of just the values needed, on lines taken at random: the
strength was spread by 0.014 at the first and 0.073 at the others,
the rule giving 0.014 and 0.075, and the lowest of the 1,600 was
0.71.

### written_share

*[scripts/check_map_world.py:248](../scripts/check_map_world.py#L248)*

The share of *values* that a grid of *steps* steps writes: a value
is written when the nearest line of the grid, as a share of the map
with four decimals, is that value. A line just half-way between two
values counts for both.

Design: the test of a side is its written lines, not its mean. A side
is on the table's grid when EXACT (0.99) of its values are written
lines of it, whatever its strength. The mean fails either way:

- A right size can be weak. The mean takes the rounding for even,
  and next to a size that divides 10,000 evenly it is not. Made-up
  grids of every size from 2,900 to 6,000 steps were tried, a hundred
  lines in a row begun at every fiftieth line: 34 sizes have such a
  run with a strength under PASS, 3,332 to 3,335 (0.62 at the least)
  and 4,985 to 5,015 but for 5,000 (0.05 at the least, for 4,999 and
  5,001). A group that fought in one corner of such a map would fail
  a right size by its mean.
- A wrong size can be strong. In the maintainer's logs map 1846
  (2,341 steps) has a strength of 0.76 to 0.80 at 2,339 and at 2,343
  steps, with 60.7% to 64.5% of its values on those grids. And the
  three maps of 5,254 and 5,371 steps have 0.86 to 0.91 at 10,000
  less their size, with 86.1% to 90.6% on it.

Measured 2026-12-28 on the 400 sides that pass in the maintainer's
logs: of their 347,937 values 8 are not written lines of the table's
grid, 392 sides have none such and the lowest share is 0.996. At a
size 1% or a tenth off, the same sides have the share chance gives,
the steps over 10,000, give or take 0.10: under EXACT for every size
up to WIDEST. The mean is still worked out: it says how far off a
wrong size is, and suggested() looks for a size with it.

### whole_part

*[scripts/check_map_world.py:286](../scripts/check_map_world.py#L286)*

The smallest whole part of *steps* (a half, a third and so on, of
LEAST steps or more) whose grid writes EXACT of *values* too; None
when no part does. Every line of a grid is a line of the grid with
twice or three times the steps, so a table that gave a side a whole
multiple of its true size has all its values on its grid. But then
they are all on every k-th line, and the places of a real fight are
not: a right side has about 1 / k of its values on such a part.

Measured 2026-12-28 on the maintainer's logs: none of the 400 sides
that pass has a whole part that writes them, nor has any of the 15
sides of the maps with too few places that are asked.

### off_the_lesser

*[scripts/check_map_world.py:304](../scripts/check_map_world.py#L304)*

(how many of *values* are no written line of the grid of 10,000
less *steps* steps, how many a grid of *steps* steps is due to have).

Design: telling a size from 10,000 less it. Every written line of a
grid of w steps, w under 5,000, is a written line of the grid of
10,000 - w steps too (tried for every w from 20 to 4,999, and it
follows from the sums: the line's rounding error is carried over
times w / (10,000 - w), which is under 1). So a table that gave a
side 10,000 less its true size would have every value on its grid,
and the mean is the same for both. What tells the two is the lines
the larger grid has more: about 2 - 10,000 / w of the lines of a
grid of more than 5,000 steps are no line of the lesser one, spread
evenly along the side (2 of 5,002 at 5,001 steps, 742 of 5,372 at
5,371, 7,000 of 8,501 at 8,500). They are counted here, line by
line, and the values are due their share. A side over 5,000 steps
that is due DUE (20) or more such values and has a tenth of that or
fewer is on the lesser grid, not on the table's. A tenth and not
none, because a side has a stray value now and then (written_share).
The other way round, a true size over 5,000 and a table that says
10,000 less, written_share() tells, but for a true size of up to 5,025
steps, under 1% of whose lines are no line of the lesser grid, and for
5,040, 5,200 and 6,000, which have none such.

Counted and not worked out, because a line just half-way between two
values counts for both, and the lesser grid then has more values
than lines. At 6,000 steps that is all the difference: the lines of
4,000 steps are 2.5 apart, and its values are just those of 6,000.
Nothing is due there, nor at 5,008, 5,040 and 5,200, and the two sizes
are not told apart.

Measured 2026-12-28 on the maintainer's logs: the 52 sides of more
than 5,000 steps that pass have 25 to 2,409 such values where 26.0 to
2,401.3 are due, 0.89 to 1.12 of what is due, and the 12 such sides
with FEWEST values or more on maps with too few places 112 to 1,793
where 117.4 to 1,807.1 are due, 0.95 to 1.01 of it.

### suggested

*[scripts/check_map_world.py:372](../scripts/check_map_world.py#L372)*

The size the logs suggest for a side: the smallest whole number of
steps from LEAST to WIDEST with a strength of LIKE or more, or the
strongest of the sizes just after it; None when there is none. The
smallest, because twice the true size is as strong. The sizes just
after it, because places that fill a small part of the map are nearly
as strong a few steps to either side of the true size: as many steps
are looked at as the map is times as wide as that part.

Four decimals cannot tell a grid of w steps from one of 10,000 - w:
the two give the same mean. What can is how close two places lie. A
grid of more than 5,000 steps has lines one ten-thousandth apart and a
smaller one never has, so sizes over 5,000 are looked through first
when two of the values are that close, and last when none are. The
size is looked for with SAMPLE of the values or more, evenly taken,
and no further than the size that many values are enough for
(needed).

## Markers that addons place in the world: on the Fight replay

### src/gui/positions_markers.py

*[src/gui/positions_markers.py:1](../src/gui/positions_markers.py#L1)*

The raid addons' markers on the positions canvas (issue #532): which of a
fight's markers lie on the map of the moment, how large each is there, and
how the canvas paints them, flat and in the isometric view (positions_tilt).

```
    layer = Layer({source: its markers}, the fight's zone, the AddOns folder)
    canvas.set_markers(layer.on_map(the moment's map id))
```

Design: An addon's markers, under the fight. Elms Markers, M0R Markers,
Breadcrumbs and Crutch Alerts put signs on the ground of a boss's room: where
each player stands, where the group stacks, a line not to cross. The replay
draws those the user has (addon_markers reads them) under the units, so that a
pull can be read against the plan. They are off until Show's Markers switches
a source on. With none on no Layer is made and the canvas is handed nothing:
it paints what it painted before, to the pixel, and no file of the game's
folders is opened until Show itself is, whose Markers then says which addons
have markers for the fight (PositionsWindow._ask_markers has when the files
are read). Nothing of an addon is shipped: the shapes are the app's own, and
a picture is read from the user's own AddOns folder.

Where. A marker is a place in the world, and a moment is on one map
(MapFrame.map_id). map_world turns the one into shares of the other: an icon
is drawn where map_world.on_map puts it, inside the map's edges and on its
floor, and not at all otherwise. A line is drawn when both its ends are on the
map's floor and some part of it is inside the edges; the rest of it is cut one
map side past them (REACH), so that a line ten rooms long is no ten-room line
on the screen. A map the log did not name, or one map_world has no row for,
has no markers. All of that is worked out once for a map (Layer.on_map keeps
the Shown) and is plain numbers after: a moment converts nothing.

How large. To the world's scale: map_world.metres_across says how many metres
the map is, so a marker of 2 m is as wide as 2 m of the room, and a line as
wide as it is in the game. What would be too small to read is not drawn
smaller: an icon that stands, or has a text or a picture, is LEAST_PX wide at
least, the width of a player's body, and its text TEXT_LEAST_PX at least (the
number on a body is 9.4); an icon that lies and says nothing is a dot of
DOT_PX; a line and a ring's stroke are HAIR_PX. A coloured picture with its
marker's sign in it, a blue diamond with a 2, is SIGNED_PX at least: the
sign is a part of the picture and is no text the app can keep at
TEXT_LEAST_PX (signed has how high it is). All of these grow with the app's
text size. A size that is no number is the least, and the widest is MOST_CM.

Flat and tilted. From above every marker has its middle on its place. In the
isometric view a marker that lies on the ground (Marker.flat, a ring, a line)
goes through the projection: a circle is an ellipse twice as wide as it is
high, a line is half as wide where it runs across the screen. One that stands
is upright, as large as from above, with its foot on its place, and they are
painted far to near, as the icons are. The arrow and the chevron point down,
at that place.

A marker that lies keeps the way its addon turned it (Marker.turn, which M0R
Markers alone gives), in both views, its picture with it. Its text stays
upright, to be read. In the isometric view the turn comes first and the ground
tilts it after. It says something where a shape has a direction: of the 35
sets of markers M0R Markers comes with, five have chevrons on the ground, 39 of
them, which show a lane or a way to go, and 37 of those are turned. The six
shapes of its own textures stand in them as the app's outlines do, so 0 is the
same way up in both (compared 2026-12-29). A turned circle is the same circle,
and one look of it is kept (_spot).

Under everything that moves. The canvas paints the ground, the walls, the blue
of a Deluge, then the markers, the rim of that Deluge, then the players' icons
and the trails (tilted, the trails and then the icons), the notes and the units. A marker is a part of the room: it
is never over a unit, a badge or a name, and it takes no part in the fit, the
click, the piles, the trails or the small map. Among themselves: the shapes
that lie and are wider than SPRITE_MOST of the screen's pixels, the lines, the
other icons that lie, those that stand.

The look. Each shape (addon_markers.SHAPES) in the marker's colour with its
own see-through, the text on it; for NONE the text alone, which is what Elms
Markers' digits are. A text on a shape is not see-through with it: a faint
shape's label is still read. A marker must be read on the paper, the grey map
and the floors of the bosses' rooms of both themes, whatever its colour, and
white digits are the commonest of them, so each has an edge outside its shape,
1 px wide, and 0.8 to 1.25 px round a letter by its size: DARK round a colour
whose luminance is the theme's EDGE_AT or more, LIGHT round a darker one. So
each colour reads 3:1 or better by itself or by its edge (the light grounds
are 0.564 and more, the dark ones 0.067 and less: positions_room.TONES' floors
are the nearest to the middle, with a Deluge's blue on them). The game's own
colours move points of a floor past that, so a colour close to a line has less
than 2.85:1 on up to 1% of a floor; pure red, mid blue and white have it on
stray points alone. The stone round a floor has no such bounds, for a marker
as for a player's mark (positions_room). A see-through marker's edge is as
see-through as it is, and none of it lies under the fill, where it would show
(_made, _rim, _round). Measured on what is painted, a digit of the least size: a
white one on the light map's lightest tone, which is the paper, #ffffff, has
its edge at 17.4:1 to the ground and 17.1:1 to its own ink; on the dark map's
lightest tone, #363636, its ink is 12.1:1 to the ground. The worst colour on
the bounds is a mid grey, 149, in the dark theme: 3.0:1 on the lightest floor, #494949.
The edge was chosen by the marker alone at first, at a luminance of 0.213, so
that a marker looked the same in both themes. That did for the grey maps. On
the rooms' textured floors, which come nearer the middle, a pure red had 2.3:1
in the light theme and a mid blue 2.4:1 in the dark one, and no one line does
for both. So the colours between the two lines, 0.15 to 0.3, pure red among
them, have the dark edge in the light theme and the light one in the dark.
Those are the app's own letters; an addon's picture has its edge by the
colour it is read by, which for a plain one is its ink (_stamp, with what
Elms Markers' own digits measure).

An addon's own picture. Where Marker.picture names a .dds file under the
user's AddOns folder it is drawn in place of the shape. The path is as the
addon writes it, which need not be as the disk spells it (picture_file), and
goes through player_icon_book.inside, which refuses one that leaves the folder
or passes a link. The file is read and decoded once and kept until the file
changes; never while the canvas paints. The thread that reads the addons'
saved files reads the pictures of what it found as well (fetch) and the UI
thread keeps them (keep); one that was not read there is read when its map is
first worked out. A file that is there and cannot be opened just now is not
kept as no picture: its marker has its shape, and the thread asks for the file
again at its next reading (picture). The
game's own art is not on the disk, and that, a file over PICTURE_MOST_BYTES, a
picture over PICTURE_MOST_SIDE a side, one that is no texture dds_texture
reads and one with nothing to see all leave the shape. On the maintainer's
installed addons, read and not kept: Elms Markers has 39 pictures, all DXT5,
of 64 to 128 px a side and 5 to 22 KB, decoded in 1.0 ms (64 px) to 4.2 ms
(128 px); Crutch Alerts has 33, thirty of them 64 px, one of 256 px (16.6 ms)
and one of 512 px (65.3 ms), which the cap leaves out with Breadcrumbs' four
of 512 px (65.8 ms each). M0R Markers was not installed. A picture with no
colour of its own (38 of Elms Markers' 39, white digits and letters; 6 of
Crutch Alerts' 32, plain shapes) is tinted with the marker's colour, as the
game tints a texture; one with colours is drawn as it is. Each has the edge.
A marker's text is written on a plain picture of a shape, and not on a
coloured one or on the picture of a marker that is a text alone: those show
their sign themselves (writes).

Hide names. A marker's text is the user's own label and is drawn as it is.
With Hide names on (gui/name_mask) a text that holds the name or the handle of
a player of the fight, or a longer word of one, is left out, and its shape
stays. It is the whole text that is asked about, not the part of it that is
drawn (names_a_player, with what it does not know).

The cost. A repaint may cost about 1 ms more with a hundred markers than with
none. Measured offscreen on a made-up room 70 m wide with twelve players, a
boss, six adds, the grey map and the walls, and a hundred markers (30 white
digits, 30 shapes with and without a text, 20 shapes of 2 m on the ground, two
rings of 8 m, 18 lines), the median of 80 to 200 repaints, six rounds:

```
    canvas               view    without          a hundred more, the view kept
    1000 x 760           flat    2.9 to 3.5 ms    0.19 to 0.32 ms
    1000 x 760           tilted  3.7 to 4.3 ms    0.15 to 0.26 ms
    1407 x 1123, ratio 2 flat    11.5 to 14.4 ms  0.79 to 1.26 ms
    1407 x 1123, ratio 2 tilted  10.8 to 12.3 ms  0.47 to 0.81 ms
```

It goes by how many of the screen's pixels the markers cover, so by the ratio
and by how near the view is, and a nearer view at ratio 2 is over the 1 ms.
The same hundred, 2026-12-28, in rooms of 70 and of 40 m with twelve players
and no map or walls, the canvas told its ratio, the median of 40 repaints,
the middle five of seven rounds and their median:

```
    canvas               room  view    px a metre  a hundred more, the view kept
    1000 x 760           70 m  flat    10.3        0.23 to 0.27 ms (0.27)
    1000 x 760           70 m  tilted   9.7        0.08 to 0.27 ms (0.14)
    1000 x 760           40 m  flat    18.0        0.09 to 1.00 ms (0.25)
    1000 x 760           40 m  tilted  17.0        0.21 to 0.43 ms (0.28)
    1407 x 1123, ratio 2 70 m  flat    15.5        0.67 to 1.32 ms (0.77)
    1407 x 1123, ratio 2 70 m  tilted  13.8        0.23 to 1.19 ms (0.39)
    1407 x 1123, ratio 2 40 m  flat    27.1        1.27 to 1.63 ms (1.57)
    1407 x 1123, ratio 2 40 m  tilted  24.2        0.50 to 1.88 ms (0.82)
```

A repaint without markers took 1.1 to 1.9 ms there at 1000 x 760 and 3.6 to
7.4 ms at ratio 2. Run three times more while the machine was busy with other
work, the last two rows were 1.4 to 1.9 and 0.8 to 1.1 ms over a repaint of
6.8 to 9.2 ms. Kinds of marker by themselves in the room of 40 m at ratio 2,
from above: eighteen lines 0.83 ms and sixty 2.0 ms, eighty digits 0.23 ms,
the two rings 0.33 ms, twenty shapes of 2 m on the ground 0.24 ms.

Three things keep it there. Each marker's look is drawn once and kept as a
small picture (sprite), by what it shows and how many of the screen's pixels
it is wide: 80 of them are painted in 0.05 ms, and in 0.10 to 0.14 ms at
ratio 2. A marker that is off the canvas has no picture made, and the
pictures a view shows are kept whatever they hold together (_trim). What is
painted for a view, and where, is a list kept until the view changes
(Shown.listed, made in 0.2 ms). And nothing that Qt paints slowly is painted
at each repaint, which were two things, both measured at 1407 x 1123 and
ratio 2. Lines with round ends: eighteen of them took 2.5 to 5.1 ms by every
way tried, a path, a pen on the ground or on the screen, and 0.17 ms as plain
lines with flat or square ends, so a line has square ends, and its edge is a
wider line under it, or four thin lines round one that is see-through. And
the path of a large shape: a ring 400 px wide took 1.0 ms with its edge, and
0.06 ms as a picture painted by itself. So a shape
that lies and is wider than SPRITE_MOST of the screen's pixels is a path only
at the first repaint of a view; when the same view is painted again each such
shape is a picture of what it covers (_flat, with what one picture round them
all cost; the hundred's two rings, 322 px wide in the first table's room: 0.8
ms as paths, and all the hundred 0.6 to 0.7 ms flat and 0.4 ms tilted with
them as pictures, which took 1.1 to 1.3 ms to make). A drag is another view at
each repaint and pays for the paths and the list: in the second table's rooms
0.5 to 0.7 ms more at 1000 x 760, and from above at ratio 2 1.2 ms in the
room of 70 m and 3.1 ms in the one of 40 m, where the rings are 433 px wide.
A zoom makes the markers' pictures anew as well, 0.5 to 0.8 ms and 4.4 to 7.5
ms in the first table's room.

The lines stay lines, and the layer is not kept as one picture. The lines
are half of the cost in the room of 40 m, about 0.04 ms each at ratio 2, and
they lie all over the room, so one kept picture of them is a picture of the
canvas nearly. A picture is not free: Qt goes over every pixel of it, the
empty ones too. One of the canvas at ratio 2 is 25 MB and took 0.9 to 1.2 ms
of the processor's time to paint when it was empty and 2.2 to 2.7 ms with
eighteen lines in it; with the smooth hint that paint() sets Qt spreads the
work over threads, 1.0 to 1.3 ms by the clock for more of the processor's.
Tried 2026-12-28 on the hundred in the room of 40 m at ratio 2, the three
ways in turn, by the processor's time over 200 repaints, seven rounds: 2.0 ms
more than no markers as it is built, 3.1 ms with the lines as one picture of
23 MB, 4.2 ms with the whole layer as one picture of the canvas; tilted 1.3,
1.8 and 3.5 ms. By the clock the whole layer as one picture was 2.0 and 2.3
ms against 1.7 and 1.9 ms as built in two runs, tilted 2.0 and 2.4 against
1.0 and 1.2, and 0.8 against 2.0 ms in a third while the machine was busy
with other work; at 1000 x 760 0.4 ms as one picture of 3 MB and 0.1 to 0.4
ms as built. That is no gain to count on, for 25 MB held.

Nothing in the paint path can raise. What a marker holds is checked when its
map is worked out (a size that is no number, a colour that is none, a text of
any length, a shape the app does not know), a view of numbers that are none
paints nothing, and paint() catches what is left, keeps it (Shown.fault) and
paints nothing: an error under an open painter ends the app. It is kept
without its traceback, which holds the painter: kept with it, the painter
outlived its repaint and the tests' run ended at the next collection.

### names_a_player

*[src/gui/positions_markers.py:462](../src/gui/positions_markers.py#L462)*

Whether a marker's text, *label* (one_line), holds a name that the Hide
names mask *names* hides: a handle, or the character's name of a player
of the fight other than the logging one.

Design: A marker's text under Hide names. A text is the user's own
label ('Stack', 'MT') and is drawn as it is. One that names a player of
the fight is left out whole when Hide names is on, with its shape left:
blocks in the place of the name would be longer than the shape, and a
picture taken to show a pull should name nobody. The mask is asked
about the whole text on one line, before it is cut for drawing
(said): asked about what is drawn, a name that the 24th letter or the
end of a line cut in two was no name to it and was drawn, 'Off tank:
Marisande of…' for a made-up player called Marisande of the Vale.
Then the text is looked through again the way a person types a label
and the log does not write a name, against the names and handles the
mask hides and without regard to capitals: for each of them whole, a
handle without its @, and for each word of theirs of NAME_LEAST letters
or more, all of it wherever it stands, inside another word too. So
'marisande of the vale', 'Madeuphandle MT', 'Marisande' alone,
'MTMarisande2' and, for a made-up Ayla, 'MTAyla' are left out.

What it does not know stays in the picture: a shorter part of a name
('Bram' for a made-up Bram of the Vale), a nickname, and a player who
is not in this fight. The guide says so, and that M0R Markers, the
one addon of the four with a text of the user's own, can be unticked
for such a picture.

The cost is a label that is a part of a player's name by chance: with
a player called Healer Jo in the fight, 'Healer 2' is left out while
Hide names is on. Measured 2026-12-29 with the 169 different texts of
the 35 sets M0R Markers comes with, against the players of 111 of the
maintainer's logs (2,097 names and handles): of the 18,759 pairs of a
text and a log the whole names left out none, wherever they stood,
words of five letters or more 18, in 10 logs, and words of four or
more 85, in 33. Shorter words as whole words besides left out 568, in
55 logs. A whole name was looked for as words of its own alone at
first, which kept the 193 of them that have no word of five letters
in the picture once a letter or a number touched them.

Those names and handles are the mask's own list of them
(NameMask.hidden), which is all this asks of a mask besides active and
text_in. A mask of another kind that has no such list is asked through
text_in alone.

### signed

*[src/gui/positions_markers.py:1153](../src/gui/positions_markers.py#L1153)*

Whether a marker's picture has the marker's sign as a part of it: a
coloured picture of a marker that has a text, as a blue diamond with a
2 on it. Such a one is SIGNED_PX wide at least.

Measured 2026-12-28 on the maintainer's installed addons: the sign is
0.34 to 0.36 of the height of Elms Markers' eighteen such pictures and
0.41 to 0.42 of Crutch Alerts' fourteen. At LEAST_PX, 16, that is a
digit 5.5 to 6.8 px high; at 20 it is 6.9 to 8.4 px.

### _stamp

*[src/gui/positions_markers.py:920](../src/gui/positions_markers.py#L920)*

The picture as large as fits *wide* by *high* of the screen's pixels,
tinted if it is plain, with an edge of *edge* pixels round what it
shows, in the middle of a picture that much larger on every side.

The edge is chosen by the colour the picture is read by (edge_of): a
coloured picture's mean, and a plain one's ink in its tint (Art.ink).
By its mean a plain picture was a coin's toss: Elms Markers' white
digits have a dark line of their own round them, the mean of all a digit
shows had a luminance of 0.203 to 0.275 across 1 to 12 and i, on both
sides of the one line there was then, 0.213, and so 2, 3, 7 and i had the light edge and their
neighbours the dark one. A white digit with a white edge is not read on
the light map, and on the dark map it had a white line round its own
dark one. By their ink, 0.55 to 0.97, all 39 plain signs have the dark
edge.

Measured 2026-12-28 on the addon's pictures as drawn 16 px wide, the
best contrast of any pixel to the ground and the pixels at 3:1 or
better. On the paper, #ffffff, the four were 2.0 to 7.3:1 with 0 to 15
px and are 18.3 to 19.4:1 with 53 to 99 px, as all 39 are (17.8 to
19.8:1, 47 to 156 px); on the light map's #f2f2f2 they were 1.8 to
6.6:1 and are 16.3 to 17.4:1. On the dark map's #363636 every sign is
12.0 to 12.1:1 either way; the four had 84 to 141 px at 3:1 with their
white line and have 22 to 45, as the others have (22 to 70).

### _trim

*[src/gui/positions_markers.py:1111](../src/gui/positions_markers.py#L1111)*

The kept pictures brought back under SPRITES_BYTES, the longest
unused first, and never one of *shown*, the keys of those a view shows.

Design: A view keeps the pictures it shows. Zoomed in, each marker's
picture is as large as SPRITE_MOST allows, a quarter of a megabyte, and
a map's different looks together hold more than SPRITES_BYTES: 52 looks
are 11.8 MB at two of the screen's pixels to one. With the cap alone a
picture was made for every marker of the map, on the canvas or off it,
and each one made let go of one that the same repaint or the next
needed. Measured 2026-12-28 with 120 made-up markers of 52 looks, two
of them on the canvas, at 1407 x 1123 and two of the screen's pixels to
one, zoomed in 11.6 times: every step of a drag made 104 pictures anew
and took 75 to 84 ms, where the canvas without markers took 12 to 13
(in the isometric view 66 pictures, and 47 to 49 ms against 9 to 10).

So a picture is made only for a marker that is on the canvas (extent
says where it would be, and draws nothing), and the cap takes nothing
that the view just worked out shows. What a view shows may so hold more
than the cap for as long as it is the view. The list a view keeps
(Shown.listed) holds those pictures in any case, so the cap never freed
them: it had them made again. The same steps now make none anew and
take 9.1 to 10.4 ms against 8.7 to 10.0 without markers (6.1 to 6.8
against 5.5 to 5.7 in the isometric view).

### _flat

*[src/gui/positions_markers.py:1369](../src/gui/positions_markers.py#L1369)*

*items* with their paths, which come first, as pictures of what
they cover of a canvas *width* by *height*; as they are when the
pictures would hold more than LAYER_BYTES.

A picture costs by what it covers, the part with no ink too, so the
paths are not one picture with one box round them all. Measured
2026-12-28 at 1407 x 1123 and two of the screen's pixels to one, in a
room of 40 m (27 px a metre), a repaint of a view kept, the median of
seven rounds: two rings of 8 m in opposite corners of the room were one
picture of 15.3 MB and cost 0.73 ms more than no markers; as a picture
each, of 0.8 MB, 0.33 ms (0.74 and 0.18 ms in the isometric view). Two
of 16 m: 1.03 ms as one picture of 15.3 MB, 0.87 ms as two of 3.1 MB.
A shape as wide as the room costs what it covers either way: one ring
of 40 m is 18.9 MB and 1.9 ms.

Paths that follow one another share a picture when the box round both
is no larger than their own two boxes together, as a shape's edge and
its fill are, and shapes that lie over one another: painted in their
order, as they were. Pictures that would hold more than LAYER_BYTES
together are one picture after all, which holds no more than the
canvas has pixels.

### logger_of

*[src/gui/positions_window.py:1287](../src/gui/positions_window.py#L1287)*

Who logged the fight *entry*: the logging player's character name
and the account's handle, None for a fight with no logging player.

Design: Who logged a fight, for its markers. The replay shows the
markers of the character who logged the fight (addon_markers.read has
why), and the readers find that character by its name and the
account's handle. Both are on the logging player's UNIT_ADDED line,
which the engine keeps with every fight it builds, a live one and one
of a reviewed log alike, in two places. One is the fight's locator: its
unit of kind SELF has the name the fight shows and the character's
name (fight_locator.unit_table). The other is the entry's player_names,
in the row with is_local. The locator's is taken, since its units are
the ones the replay draws, and player_names' for an entry with no
locator. The name a fight shows is the handle where the log has one
and the character's name where it has none, so it is the handle only
when it begins with '@'.

Measured 2026-12-28 on 20 of the maintainer's split logs, one of each
of 20 zones, 727 MB and 542 fights: every fight has one unit of kind
SELF, with a handle and a character's name, and its player_names row
says the same. A fight with none would be one whose log never wrote
the logging player's line. Whose markers to show is then not known:
nothing is read for it and none are drawn, and each item of Show's
Markers is greyed and says so (MARKERS_NO_LOGGER).

### PositionsWindow._ask_markers

*[src/gui/positions_window.py:3011](../src/gui/positions_window.py#L3011)*

Ask for the markers of the fight shown: the ticked addons', or
*every* addon's, for the menu. The addons of an asking not answered
yet are asked for again with them, since its answer will be
dropped. Then the menu's items and its entry are filled: what the
entry says of an addon depends on whether it is being asked about
(_fill_marker_items).

Design: When the addons' files are read, and on which thread. The
window asks at four moments and never at a frame: when a fight is
opened in it (and once more when its states say another difficulty,
which is hard mode, in the two zones where a set of Crutch Alerts
hangs on it), when the reader ticks an addon, when Settings is
saved, and when Show or its Markers is about to be shown. At an
open, at a tick and after Settings it asks for the ticked addons
alone, so with none ticked and Show never opened nothing of the
game's folders is opened. As Show opens, and as Markers does, it
asks for all four: an item is greyed by whether its addon has
markers for the fight, which only the files say, and what the game
wrote at a /reloadui since is picked up there.

Show asks, and not Markers alone, because the Markers entry says
why its greyed items are greyed (markers_menu_words), and a reader
meets that entry in Show. The answer comes through the event loop,
after the menu that asked is on the screen. Tried 2026-12-29 with
the asking left to Markers' own opening, a fight opened with no
addon ticked and an answer given from the event loop: the entry
said 'Looking for markers from ...' of all four addons from the
moment the fight was opened, with no asking made, and the
description the menu had at its Show event, which is what goes
out to a screen reader with the opening menu, was those four
sentences at the first open and the reasons only from the second.
With Show asking, the answer is in before a reader gets down to
Markers (a reading takes the milliseconds below, and Markers is
the eighth item of Show), so the entry and the opening menu have
the reasons the first time. A reader quicker than the first
reading finds the four looked for, which is then true. The cost
is that the four addons' files are read each time Show is opened,
for a reader who never looks at Markers too: off this thread, and
in a few milliseconds once the files are kept. Markers still asks
as it opens, a moment after Show did, so that its items are right
for a menu opened by itself: one more of the short readings
below.

The reading is not done here. Measured 2026-12-28 on the
maintainer's folders, under OneDrive, with Elms Markers,
Breadcrumbs and Crutch Alerts installed and M0R Markers not, for a
zone where the character has 57 markers of Elms Markers and 8 of
Crutch Alerts: the four addons take 37.5 to 47.7 ms the first time,
when nothing is kept of the files yet (seven rounds: Elms Markers
15 ms, Breadcrumbs 5 ms, Crutch Alerts 18.5 ms), and 3.5 ms at the
median after that (50 rounds, 4.4 ms at most), with 0.2 ms more to
find the folders. The first reading is over the 30 ms the UI thread
was given for it, and a file the game has written since is read in
full again. So the window asks (markers_wanted), the main window has
the files read on a thread of its own, as it has a fight's lines
read (MainWindow._build_marker_reads), and answers with
markers_read. The window stays one that starts no thread and opens
none of those files, but for a picture whose file has changed since
the thread read it (positions_markers.picture), and a test answers
it from a folder of its own (read_markers).

An answer is for the asking it carries. A newer asking, another
fight and a hide each make an older answer one that is dropped, so
no fight is drawn with another fight's markers. Until its own
answer comes a fight shows the markers kept for it, or none; the
menu's items say what is known as it opens and are filled again
when the answer comes, a few milliseconds later.

### fetch

*[src/gui/positions_markers.py:848](../src/gui/positions_markers.py#L848)*

The pictures that the paths *paths* name in the AddOns folder and
that are not kept yet, read from the disk: {the file: (its time and
size, a Raw, None for what is no picture, or UNOPENED for a file that
could not be opened just now)}. This is for the thread that reads the
addons' saved files: it opens and decodes, the slow part, and makes
nothing of Qt. keep() takes what it read on the UI thread. A file it
could not open is asked for again at the next call (picture has why
not before).

Measured 2026-12-28 on the maintainer's installed addons, nine rounds
with nothing kept: 20 of Elms Markers' pictures took 35 ms at the median
here and 52 at most, and keep() then 2.4 ms on the UI thread, where
picture() had taken 42 ms, and 53 at most, to read them itself. What is
left to the UI thread besides is picture() asking the disk for each
file's time and size as a map is worked out: 9.5 ms for the twenty,
under OneDrive.

### PositionsWindow._ready_markers

*[src/gui/positions_window.py:2978](../src/gui/positions_window.py#L2978)*

Every map of the fight worked out now: when the markers come and
when the fight's lines do, so that no frame of a fight played
across a map's change does it. Measured 2026-12-28 with the
maintainer's markers of 18 zones: a map shown for the first time
takes 12 ms at the median and 53 ms at most while its pictures are
not kept yet (the slowest has 20), and 2.5 ms at the median once
they are (positions_markers.Layer.on_map, which keeps a map's).

The 53 ms was the pictures opened and decoded here, on the UI
thread, which was given 30 ms, and the folder is under OneDrive,
where a file takes as long as the disk does. So the thread that
reads the addons' saved files reads the pictures of what it found
as well (read_markers), and markers_read keeps them before a map
is worked out. For twenty of Elms Markers' pictures that leaves
the UI thread 2.4 ms to keep them and 9.5 ms here, to ask the disk
for each file's time and size, where there were 42
(positions_markers.fetch has the figures). A picture whose file
could not be opened there is not tried here either: its marker has
its shape until a later reading has it (positions_markers.picture).

### MainWindow._build_marker_reads

*[src/gui/main_window.py:1143](../src/gui/main_window.py#L1143)*

The runner and the bridge the raid addons' markers are read by.

Design: A thread of their own for the addons' markers. The
positions window asks for them, and the files are read on
'marker-read' (_MarkerReads): not on the UI thread
(gui.positions_window.PositionsWindow._ask_markers has what a
reading costs), and not on 'fight-reread', since a fight's lines
are still being read when its markers are first asked for and a
request there cancels the read running. The thread is started at
the first asking, so not at all for a reader who shows no markers
and never opens the replay's Show. It is the one thread that calls
addon_markers.read, which keeps what it read of a file between
calls and is not made for two threads at once. As with a fight's
lines (_build_reread) the thread holds no Qt object and tells
through a QObject that lives here, so nothing of Qt is made or
freed off the UI thread.

### markers_menu_words

*[src/gui/positions_window.py:1398](../src/gui/positions_window.py#L1398)*

What Show's Markers says of itself, as its entry's hover and as the
menu's description: MARKERS_MENU_TIP alone while no greyed item has a
reason to give, else that sentence and then why each greyed item is
greyed. *greyed*: (the addon's name on screen, its item's hover) for
each greyed item whose reason is known, in the menu's order
(marker_item; PositionsWindow._fill_marker_items has which item is
passed over). With *lines* each reason has a line of its own and no
full stop, for the hover; without, they are sentences one after
another, for the description.

Design: A greyed addon's reason, without a mouse. An addon's item is
greyed while the addon has nothing to draw, and its hover says why.
That hover is the mouse's alone. Qt shows a menu's hover where the
pointer rests, and the keys do not land on a greyed item in the style
the app is installed with (windows11) or in the tests' (Fusion): both
answer 0 to SH_Menu_AllowActiveAndDisabled, where windowsvista and
Windows answer 1. Tried 2026-12-28 with PySide6 6.12.1 on a menu of
this shape: with one item on, Down pressed six times stayed on it, and
with none on it landed on nothing. A screen reader is no better off:
asked for a menu item's description, Qt's accessibility gives nothing,
whatever hover the item has. It gives the item's name.

So the reasons are said one step up, where the keys do go: Down
reaches Markers in Show and Right opens it, with every item greyed
too. They are on the entry's hover, and they are the description of
the menu itself, which is what Qt hands a screen reader for the
sub-menu: the entry's own child there. The items stay as they were
decided: named by the addon's name alone, greyed with the tick kept,
the reason in the hover.

What another program is handed was looked at with Windows UI
Automation, 2026-12-29, on this window in the windows11 style, the
keys sent to its menus as a reader presses them, and an asking
answered from the event loop. When Down lands on Markers the focus
goes to an item named 'Markers' whose help text and full description
are both empty. After Right, with every item greyed, no item takes
the focus and no focus event comes; the one event is that a menu
opened, and that menu's full description is the description given
here, the reasons at the first open too. So the reasons reach a
screen reader with the opening menu and not on the entry before it,
and what the menu has at that moment is what goes out: on a bare
menu of this shape no event was seen when the description changed
afterwards (nor when the name did, so that says little). This is why
Show asks about the addons as it opens, and not Markers alone
(PositionsWindow._ask_markers).

The words are the items' own, with one kind left out: an addon that
nothing was read for and that is not being asked about is not spoken
of, where its item says it is looked for
(PositionsWindow._fill_marker_items). A reason that names its addon
is said as it is. One that names none is the same for every addon it greys
(no fight, a fight that does not say who logged it, no AddOns folder)
and is said once, after their names, and not four times over: 'Elms
Markers, M0R Markers, Breadcrumbs, Crutch Alerts: No fight is shown'.
Every reason is a sentence of this module with an addon's name put
in, and no player's name or folder's path is in one, so Hide names
has no bearing on them.

The hover has a line for each reason, under the sentence. Qt wraps a
plain hover only once it is wider than the screen (tried the same day
on the offscreen platform, whose screen is 800 px wide: a hover of
2,496 px was wrapped, one of 780 px was not), and as one line the
words are long. Measured in the hover's font on Windows, Segoe UI
9 pt: 1,085 px with one addon installed of the four, 1,210 px while
the four are looked for, and 1,909 px for four long reasons at once
(two addons with two characters of one name, one not installed, one
whose files do not read). A line each, those three are 353, 353 and
511 px wide, and the widest hover there is has 713 px: the fight that
does not say who logged it, after the four names. The description
stays one run of sentences, which a voice reads as such.

What this does not give: a reader who uses the keys and no screen
reader still sees no hover, since Qt shows none for a key. The fight
pane shows a link's hover when Tab lands on the link
(gui.fight_view, 'Hover text from the keyboard'); nothing of the
kind is built for a menu's entry. And what a screen reader says of
the description as the sub-menu opens was not tried with one: it is
handed over, as above, and whether it is spoken is the screen
reader's doing.

## Before the first fight: the archive line and recent activity

### src/recent_activity.py

*[src/recent_activity.py:1](../src/recent_activity.py#L1)*

Recent activity: the newest archives of Encounter.log and the newest split
logs, for the window to show while the fight list is empty (issue #191).

Why. At a quiet start the fight list is empty, the pane said only
"Monitoring for encounters…" or "Waiting for Encounter.log…", and the status
bar "No log file" in red; meanwhile the app had just archived the log, and
with *Delete Encounter.log after a verified archive* on, removed it. A
reader could not tell "the app did its job and is waiting" from "something
went wrong and my logs are gone". So the pane names the newest archive and
when it was made, and offers the recent archives and splits, each of which
opens for review.

Which files. The archiver's own, ``Encounter-YYMMDDHHMMSS[-N].zip``
(log_archiver.LogArchiver._archive_target), in the archive folder: the one
set in Settings, else the log's folder, the archiver's rule. The splitter's
own, plain or zipped (split_retention.scan_splits: never a ``-temp.log``
still waiting for its zone, never another tool's files), in the split
folder, the one set in Settings, else the log's folder. Nothing is opened:
a scan is a directory listing, so it can run on the UI thread at every
redraw of the pane.

Which time. An archive shows when it was made, the file's own time, since
"archived at" is what the reader wants to know; the stamp in its name is
the log's newest entry (the archiver names it so), shown beside it as "its
last entry". Archives are ordered by the time they were made. A split shows
its session's start, the stamp in its name, and the splits are ordered by
that stamp, not by file time: the splitter writes some old sessions out
again long after they were played (issue #85; 433 of 899 files in the
maintainer's folder were more than two days off), and by file time an old
evening would head the list. The splits of one session's instances share its
stamp, and there the file time does tell which was played last.

The toolbar's Open log for review (issue #300) is a menu of the newest
splits, MENU_COUNT of them, with Open log file… under them for the file
dialog. The pane above goes as soon as a fight is listed, which is when a
second log is most often wanted, and the dialog alone meant finding last
night's run by file name in a folder of hundreds (439 on the maintainer's
machine, 2026-12-05). The menu is made again each time it opens: a scan is
a listing, as here, and a list made at start-up would miss the split
written five minutes ago. Splits only, as the maintainer asked: archives
are rare, months long, and reached through the dialog. Ten, a constant and
not a setting, is about a week of evenings. A row is the split's name as
the pane writes it (split_label), then when its session began; the zone
comes first so that the dates line up in the menu's second column.

### src/gui/activity_render.py

*[src/gui/activity_render.py:1](../src/gui/activity_render.py#L1)*

The pane before the first fight (issue #191): what the app is doing, when
Encounter.log was last archived, and Recent activity, the newest archives
and split logs, each a link that reviews it.

The pane is the right place: it is empty exactly then, where the fight
list's rows are a session's fights and a row that opened a file would look
like one, and a dialog would say something was wrong when nothing is. The
first line, in the pane's own text colour, says what is happening; the
archive's detail follows in the muted colour. Archives and splits are
listed apart, five of each: archives are rare (one per gigabyte of log) and
splits frequent, so one list of five would nearly always be five splits
and no archive. The lists start open, since they are the proof the reader
came for (a UX review of 2026-11-03: a page that is three lines and white
space, with the proof behind a link, reassures nobody); the Recent
activity link closes them, and the choice is kept for the session.

Each group's heading counts the files and their bytes on disk rather than
naming the folder: "how much" is what a worried reader wants, and the full
path is on each file's hover. Under Hide names (*hide_paths*) the hover has
the file's name alone, and where the log is looked for is said without the
folders that name the Windows user (gui.name_mask, issue #567). A link to
a file carries its place in activity_paths, never the path: a path put in
an href comes back through QUrl with its percent-encoding undone here and
there, and the window holds the list the page was drawn from anyway.
Clicking one runs Open log for review on it, the toolbar action's own path,
so a zipped split or an archive streams from its zip and a large log is
outlined and the reader asked first.

With no log and the app's own archive to explain it, the first line says
so in the words of the setting that did it (*Delete Encounter.log after a
verified archive*), and the advice on turning logging on goes last, under
the lists, since it is then a reminder and not a fix; with nothing to
explain the absence, the advice follows the first line as it always did.
The explanation comes from this session's archive event (the archive
whose completion deleted the log, ArchiveEvent.original_deleted), never
from the setting and an archive's mere presence: an old archive beside a
log missing for another reason (Settings pointing at a mistyped path, the
game writing elsewhere) must not turn that problem into a reassurance.

When the engine could not begin to read the log (reason 'stopped',
engine_worker._failed), the page says that, and where crash.log is, in place
of the "Starting…" it said for good up to 0.84.1 (issue #488). The fault
itself is in the status bar's ⚠ line. The advice begins with config.json,
since a setting put wrong there by hand was the one cause seen; since issue
#491 app_config leaves such a value out. It says to close the app first, whose
close wrote the settings it had read at its start over the file until then. It
says to look through crash.log before it goes on GitHub, where
anyone can read it: a traceback holds the exception's own text, which can be
a player's name or a folder's, from every session since the file was made.
Recent activity stays under it: a review needs no live log.

A log that is there and not being written had the same page as one that is,
"Monitoring Encounter.log", so whoever forgot to turn logging on read that
all was well (issue #635). Its first line is now what gui.log_state makes of
the log's newest line, with the advice of the missing log under it. The
advice's addresses are links, since a reader who needs them had to type
them; Settings is one because the log's place is set there.

## Updates: the schedule, the conditional request and the button

### src/update_check.py

*[src/update_check.py:1](../src/update_check.py#L1)*

Update check against GitHub releases (stdlib only, no extra dependencies).

Queries the repository's latest release and compares its tag against the
running version. Network problems are never fatal: every failure is a
result the caller can read, and the app carries on.

Design: the check repeats every 15 minutes while the app runs (issue #56,
2026-10-26; gui/update_poller.py has the schedule), so it is conditional.
GitHub returns an ``ETag`` with every reply; sent back as
``If-None-Match``, an unchanged release is answered ``304 Not Modified``
with no body. GitHub limits unsigned requests to 60 an hour per address
and does not count a 304 against that limit, so four checks an hour cost
nothing while nothing changes, and a household of several copies behind
one address stays far under the limit; a plain GET each time would spend
four of the 60 per copy for a few KB of unchanged JSON. A limit reply
(403 or 429) names a reset time in ``X-RateLimit-Reset`` (epoch seconds)
or ``Retry-After`` (seconds); the result carries it, capped at an hour
from now, and the poller makes no request before then. The ETag is kept
for the run only, so each start sends one full request.

The release body is GitHub's generated notes (one line per pull request
and a compare link), shown in the ⓘ popup beside the Update button; the
release date comes from ``published_at``.

Two channels (issue #134, 2026-10-29). Stable reads ``/releases/latest``,
which GitHub never points at a prerelease or a draft, so it follows a
release made Stable, or taken back, exactly. Beta reads the newest ten
releases (``/releases?per_page=10``, about 80 KB for a full reply, then
304s like the latest endpoint) and offers the highest version among them,
prerelease or not. Every release is published as a prerelease, a beta, and
a promotion makes one a full release (scripts/promote_release.py), so Beta
gets each release at once and Stable the ones made Stable; until the first
beta (0.26.0 and before) every release was a full one. A demoted release
is a draft again, which neither endpoint shows without a login. A release
counts only when its tag is exactly
``vX.Y.Z``: the list also carries data releases (``esobuild-assets-<update>-
<date>``), and a search for three dotted numbers anywhere in a tag would
read any such tag as a version. Neither channel offers a version lower
than the one running, so someone who leaves Beta keeps the version they
have until a Stable release passes it.

A version the user skips is never offered again, however many they skip.
Beta then offers the release below it, when that is newer than the running
one and not skipped too: a bad beta skipped does not hide a good one (the
maintainer's decision of 2026-12-14, issue #398). Stable has one release to
offer, so there a skip means nothing until the next. The setting holds the
versions as text, the last skipped first ("0.29.0 0.28.0"), and not as a
list: up to 0.59.0 it held one version and was read by a search for the
first, so an older app started on the same settings keeps to the last skip,
where a list would end each of its checks in an error. A check says which
release it passed over (``CheckResult.skipped``), so that About, where the
user asked, can tell a skipped release from none at all (issue #450).

A download is checked before anything runs it (issue #387). GitHub's reply
gives each file's ``size`` and a SHA-256 of it (``digest``; all 290 files of
the 99 releases up to 0.58.0 have both), so the check costs no request. It
is needed because a connection lost on the way raises nothing: ``read(n)``
on the reply returns what came and then an empty chunk, the same as at the
end of a whole file (tried on Python 3.13.17 and 3.14.10 with a server that
sent 500,000 of the 1,000,000 bytes it announced). Up to 0.58.0 the app
started that half file as the installer and closed. The checksum is taken
from the file on disk once it is closed, not from the chunks as they arrive:
it is the file that will be run, and reading 52 MB back took 30 ms.

The check finds a file damaged on its way here, not one tampered with at its
source: the checksum comes from the same release as the file, so whoever can
replace one can replace the other. Only a signed installer would show that,
and ours is not signed. So a reply without a checksum still lets the update
through when its size is right (the maintainer's decision of 2026-12-14).
Refusing would end one-click updates for every installed copy should GitHub
ever drop the field, and the checksum was no defence against a tampered
release to begin with.

### src/gui/update_poller.py

*[src/gui/update_poller.py:1](../src/gui/update_poller.py#L1)*

The update poller: when the app asks GitHub for a newer release, and on
which thread.

Design: the check runs 3 s after the window is built and then every
``update.check_interval_min`` minutes (default 15), for as long as the
Settings box is ticked, so an app that runs through a raid night learns of
a release published after it started. Issue #56 (2026-10-26) asked for
this in place of the one check at startup and the pop-up it opened.

Each check is a conditional request: the ETag GitHub returned with the last
full reply goes back as If-None-Match, and an unchanged release is answered
304 with no body, which GitHub does not count against its limit of 60
unsigned requests an hour per address (update_check has the figures). A
rate-limit reply names a reset time, and no check runs until then.

The network call and the installer download run on a daemon Python thread,
not on the engine thread as they did until 0.14.2: there a wedged network
stalled fight updates for the 10-second timeout, and a download for its
whole length; once per run that was bearable, every 15 minutes it is not.
The thread calls update_check functions only, creates no Qt object and
holds no widget, and hands its result back through a signal carrying plain
data, which Qt queues to this object's thread, the UI thread (see
engine_worker.py and the 0.6.x settings crash for why a Qt object must
never be freed off the UI thread). One check or download runs at a time, and
a tick during one is skipped; only while a download that was given up
(below) is ending do the checks go on beside it. A check's result that
arrives after stop() is dropped (the generation counter), so a closing
window never hears from a late thread.

A download takes the whole offer, not an address and a name, so it cannot
be started without the size and the checksum GitHub gave for the file.
update_ready is sent only for a file that matched them, since the window
runs what it names. For any other it sends update_failed, and the app stays
open on its old version (issue #387; update_check has the reasons).

A download has a record of its own (_Download), apart from the checks'
generation, and ends in one of two ways: its thread reports, or the user
takes back what it was for and give_up_download() marks it. Skipping the
version, turning the checks off and changing the channel take it back; a
Settings save that only restarts the checks does not. A download given up
hides its bar at once, stops at its next 256 KB and deletes its file, and
its report starts nothing. The record stays until that report, and no other
download starts before it, because both would write the same path. At 1 MB/s
that is a quarter of a second, at 4 KB/s a minute: the 10-second timeout is
for each read from the socket, not for the 256 KB. When the app itself
closes, the process can end before the thread does, and the part file then
stays in the temp folder, where the next download of that version writes
over it. Up to 0.58.0 start() and stop() forgot the thread instead, and
skipping told the poller nothing (issue #389): a version skipped while it
downloaded was installed all the same and the app closed, the bar stayed on
screen, and a second download could write over the first.

start() clears the ETag so its first request is a full one: Settings saved
with the check on also clears the skipped versions, and a 304 would otherwise
hide a release that was skipped and is wanted again. A skip needs the same,
and more (skips_changed(), issue #398). A check under way was asked before
the skip and can come back with the very version, so what it found is
dropped. It still counts as the one check running until it reports, and a
rate limit it was told of still holds. The next check must see the whole
list, or a 304 says that nothing has changed and the release below the
skipped one waits for a restart. That check comes a whole interval after the
skip, also when one was due the next second: the button just sent away does
not come back at once with another version.

Each check reads the channel from the config (``update.channel``, issue
#134). The two channels ask different endpoints, and the channel changes
only through a Settings save, which calls start(): that clears the ETag, so
no validator is ever sent to the other endpoint. start() also withdraws an
offer the previous channel made at once, rather than when (or if) the
first check on the new channel succeeds: someone who leaves Beta while
offline or rate limited must not be left one click from the beta they
opted out of.

state() says all this at any moment, for About (issue #450), and
state_changed that it is worth asking again. Up to 0.64.1 an update button
that was not there could mean that nothing was newer, that the checks
failed (said nowhere), that they were off, or that the version had been
skipped. What the last good check found and when it was are kept through a
failure and through stop(), and shown only for the channel they are about.
An unchanged reply (304) is a good check: it says that the last full one
still holds.

check_now() is About's button. It works with the automatic checks off,
since a press asks for one check, and starts no schedule. A check under way
answers it. When a skip has that check's result dropped, another follows at
once, whether the press came before the skip or after it: About waits for an
answer. It sends the ETag, as the schedule does, so pressing it
again and again costs GitHub's limit nothing while nothing has changed, and
it keeps to a limit's wait, which a request would only lengthen. (It did
neither before it had a button.) stop() drops the ETag: it withdraws the
offer, and an unchanged reply brings none back.

### src/gui/update_popup.py

*[src/gui/update_popup.py:1](../src/gui/update_popup.py#L1)*

The ⓘ popup beside the Update button: the release on offer, its date, its
notes as GitHub publishes them, links to the release page and the
changelog, and the way to skip the version, in the app's pop-up frame
(gui.popup).

The notes are GitHub's generated release notes (one line per pull request
with its link, and a compare link), rendered from markdown; the
maintainer chose them on 2026-10-26 over the CHANGELOG entries, which run
to a dozen lines each and are one click away through the Changelog link.
The notes are the offered release's own, so someone several releases
behind (a Stable user, issue #134, skips every beta in between) would see
only the last step; the "Changes since" link compares the running version
with the offered one on GitHub, however many releases lie between.

The skip link names the version the notes are of. The checks go on while
the popup is open and can put a newer release on offer, which the reader
has seen nothing of; up to 0.59.0 the link skipped whatever was on offer at
the click, and that release was never offered (issue #395).

### src/gui/about.py

*[src/gui/about.py:1](../src/gui/about.py#L1)*

The About dialog: the version, whether a newer one exists, where to get
help, and the credits the app owes.

Design (issues #450 and #451, 2026-12-15). Up to 0.64.1 About was one
message box whose text each feature had added to: 433 words and 12 links,
with eighteen table dates between the version and the credits. Measured in
the windows11 style at 100% text it was 500 x 900, which was also its
smallest size, so OK and Recent changes were off the bottom of a 1366 x 768
screen and of a 1080p one at 125%; at 150% text it was 1,855 tall. No link
in it could be reached from the keyboard. It is now a dialog that opens at
520 x 340 with three tabs, so that a credit or a table more lengthens a page
that scrolls and not the window. Above them, under the name, is the home
page's address, HOME_PAGE, written out so that it can be read to someone:

- **About**: the update line, the links for help, and ZeniMax's notice.
- **Credits**: the project's sponsor, then CREDITS, a line each. The README's
  Credits section names the same and says more of each; a test compares the
  links of the two.
- **Game data**: the bundle's version and the date of each table (#173).

The update line is the poller's state (UpdatePoller.state()) in words, and
**Check for updates** asks it for a check. The state is drawn again whenever
it changes, so a check the schedule makes shows too. It says "No newer
release on the Beta channel" and not "You are up to date", which would be
wrong for someone who went from Beta to Stable and runs a version newer than
the newest Stable one.

The button that installs is its own, under the line, and **Check for
updates** never turns into it. With one button for both, the second click of
a double-click on Check could land after the answer had come, and on Windows
that click closes the app for the installer, in the middle of a pull.

While Check is greyed the focus goes to the update line, where a screen
reader reads it, and comes back with the answer as the button's description;
left to Qt it would go to the next button along and stay there.

What ends About (an update started, Settings) is done by the window once the
dialog has closed, from ``after``: the download's progress is in the status
bar, and no dialog is open when the app closes for the installer. Recent
changes opens over About and comes back to it.

## Recent changes: the app's own change history

### src/change_history.py

*[src/change_history.py:1](../src/change_history.py#L1)*

The app's own change history (issue #290): what its newest releases
changed, read from the CHANGELOG.md bundled with the build, for the Recent
changes window opened from About (gui/changes_dialog.py).

Why the bundled file and not GitHub. The history asked for is that of the
version running: a copy of the changelog in the bundle is exactly that, is
there offline, and costs no request against GitHub's limit of 60 an hour
(update_check). The update popup already shows the notes of a release that
is newer than the one running. The file is found under
ability_icons.bundle_root() like every bundled table, and self_check reads
it through load() in every build CI makes: a bundle that lost it would
otherwise only show an empty window.

What is read. The release commit (scripts/release.py) writes each release
as ``## [X.Y.Z] - YYYY-MM-DD`` over Keep a Changelog's sections (``###
Added`` and so on), each entry a bullet written for the people who use the
app. Only a heading that names a version is a release, so an
``[Unreleased]`` section is left out, and the newest RECENT_RELEASES are
shown: the file holds every release since 0.1.0 (over a hundred, 200 KB),
the oldest written to other conventions, and the full file is one link
away on GitHub. The release commit copies a fragment's lines as written,
so an entry is read as markdown allows it to be written: under any of the
bullets ``-``, ``*``, ``+`` or a number, and wrapped over several lines,
which are joined (a headline is taken from the whole first paragraph, not
from where an editor broke it).

Headlines and details. An entry runs to a paragraph (500 characters on
average over the newest twenty releases at 0.47.2, 2,200 a release), which
buries the list of what changed. Since 0.29.0 every entry opens with its
headline in bold, followed by its issue number: ``- **A Healing tab for
the fight** (#278): a sixth tab ...``. The window opens on the headlines
alone, with the issue numbers, and shows the entries in full when asked.
An entry with no bold lead gives its first sentence, cut short when that
is long. The text is handed to Qt as markdown, which reads the entries'
code spans, emphasis and nested bullets as GitHub does; this module only
cuts the entries down and turns the issue numbers into links. It leaves
code spans alone, where ``#3`` is whatever the entry quoted, and links,
whose text may name an issue of its own.

No Qt here, so the tests and self_check read the file without it.

### src/gui/changes_dialog.py

*[src/gui/changes_dialog.py:1](../src/gui/changes_dialog.py#L1)*

The Recent changes window (issue #290), opened from About: what the newest
releases changed, newest first, read from the changelog bundled with the
build (change_history has the reading and the reasons).

It opens on each entry's headline, a line a change, and **Show details**
puts the entries in full in their place. The page keeps its place across
that switch: the release heading at or above the top of the view before it
is at the top after it, since the two forms differ several times over in
length and a scroll position would land in another release. Issue numbers
and the link under the page open in the browser. A build whose changelog
cannot be read says so and still offers the link. The window is modal and
freed when closed (show_changes), as About and Settings are.

The page is markdown given to QTextBrowser, as the update popup's notes
are, here with raw HTML off (_render has why). A release's heading is a
level 2 heading, which is how the page finds them again. Markdown gives no say over spacing, so two things are set on
the document afterwards: a gap over each release's heading but the first,
without which a release runs into the one above it, and half of Qt's 40 px
list indent, which pushed every entry a sixth of the page in.

## Releases: every tag a beta, and a beta made Stable

### scripts/release.py

*[scripts/release.py:1](../scripts/release.py#L1)*

Make a release's commit, or tag a release once its pull request is merged.

Design (issue #134, task 2.5; the maintainer's decisions 11 and 12 of
2026-10-29): every session cut releases its own way, and almost every pull
request edited the same lines of two shared files, the top of
CHANGELOG.md and docs/design.md, so each merge put every other open pull
request in conflict (24 merges of main into PR branches in five days).
Three changes together end that:

- A change adds its notes as a fragment, ``changelog.d/<issue>-<slug>.md``,
  written under the same ``### Added`` / ``### Changed`` / ``### Fixed``
  headings CHANGELOG.md uses. Two pull requests never edit the same file,
  and the CI check (scripts/changelog_check.py) asks every pull request for
  one.
- ``docs/design.md`` is rebuilt in the release commit only. Between
  releases the docstrings it is built from are the source; a tag whose
  design notes lag the code is refused, here before the tag is made and in
  the tag's workflow run before either build (build_design_doc --check).
- This script makes the release commit's edits the same way every time:
  the version in src/version.py, the fragments gathered under
  ``## [X.Y.Z] - YYYY-MM-DD`` at the top of CHANGELOG.md (an
  ``[Unreleased]`` section a branch from before fragments still carries at
  the top is folded in, not lost), the fragments removed, the design notes
  rebuilt, and one commit, ``chore: release X.Y.Z``. Sections come out in
  Keep a Changelog's order and, within a section, in fragment file name
  order, so the same fragments always give the same text. Everything that
  can refuse (an unreadable fragment, one git does not track yet, a design
  note that cannot be built) is checked before the first file is written,
  so a refusal never leaves a release half made.

The release commit goes inside the last pull request of the release, or one
of its own, since main takes pull requests only. The script refuses to
commit on main or over uncommitted changes, and the version must be higher
than the current one. ``minor`` or ``patch`` picks the next number; the
choice stays the releasing session's (a release with only Fixed entries is
a patch).

A fragment can reach the release branch after the release commit: the
branch must be up to date with main to merge, and a merge of main brings in
whatever merged meanwhile. Its change would ship in the build while its
note waited for the next release. The Changelog check refuses a release
pull request that still holds fragments, and ``--tag`` refuses such a merge
commit; the remedy is to drop the release commit (``git revert``) and run
the script again.

Once the pull request is merged, ``--tag X.Y.Z`` finds the commit on
origin/main that first carries the version (the merge commit, on main's
first-parent line), runs the release job's tag checks on it
(scripts/release_guard.py), checks its design notes and its changelog.d/,
and makes the annotated tag. Pushing the tag publishes a beta to every
install on the Beta channel, so it happens only with ``--push``, and
``--dry-run`` runs every check and makes nothing. ``--watch`` then follows
the tag's workflow run and checks what it published: a pre-release with
all three files, and ``/releases/latest`` (Stable) not moved. The run is
followed to its own end, not to its watcher's (follow, issue #502).
``--watch`` without ``--push`` makes no tag: it follows the run of a tag
that is already on origin and checks its release, for a build whose
terminal was closed or whose run could not be followed. Its checks are a
new beta's, so a release made Stable since is reported as not a
pre-release (and, while it is the newest Stable, as the latest release),
and the script ends with status 1. Making a beta Stable stays
scripts/promote_release.py's, on the maintainer's word.

Needs git; ``--watch`` needs the GitHub CLI, logged in.

```
    python scripts/release.py minor|patch|X.Y.Z [--date YYYY-MM-DD] [--trailer TEXT] [--dry-run]
    python scripts/release.py --tag X.Y.Z [--dry-run | --push [--watch] | --watch]
```

### follow

*[scripts/release.py:465](../scripts/release.py#L465)*

Follow the run to its end, and return once it has succeeded.

Design (issue #502): ``gh run watch --exit-status`` ends with a status
that is not 0 when the run failed, and also when one request of its own
does. It asks GitHub every 30 s, so a 15-minute build is 30 requests or
more, and one bad answer among them ends it. That happened on v0.69.0's
run (49466540172, 2026-12-15): an HTTP 502 on the jobs request while
the Windows build was still running. The script said the run had
failed and that nothing was published; the run ended in success a few
minutes later and published the beta. That is a false alarm at the
step where the next move is to ask about moving or deleting a tag, and
it skipped the checks of what was published.

So the watcher's status is not taken as the run's. After a status that
is not 0 the run itself is asked (run_state):

- completed in success: the watcher stopped at the end, and the checks
  go on;
- completed any other way: the run failed, and the error says how it
  ended;
- not completed: the watcher stopped early, and it is started again
  after WATCH_RETRY_S, as often as it takes. The watcher asks for the
  run's jobs, the request that failed on v0.69.0, and this look does
  not (gh 2.80.0 asks for the run and its workflow), so the one can
  fail for minutes while the other answers. A run that says it is
  going on is not given up;
- no answer: the watcher is started again as well, but WATCH_TRIES
  looks in a row with no answer end the following. A look that gets no
  answer is never taken as a failed run.

The error then says that the run could not be followed and may still
be running, with the two commands to go on with: nothing is said about
failure or about what was published, since neither is known. Five
looks half a minute apart outlast a bad answer or two and end within
three minutes when GitHub stays unreachable.

### scripts/changelog_check.py

*[scripts/changelog_check.py:1](../scripts/changelog_check.py#L1)*

Check a pull request's changelog fragment and its hands-off files.

Design (issue #134, task 2.5): changes write their notes as fragments in
changelog.d/ and the release commit (scripts/release.py) gathers them into
CHANGELOG.md and rebuilds docs/design.md. A pull request that is not a
release is refused when it:

- adds no fragment of its own (a new ``changelog.d/<name>.md``, directly in
  the folder, not the README), unless it carries the ``no-changelog``
  label: its change would reach the release notes only if someone
  remembered. Editing a fragment already there is not a note of its own,
  and a file in a subfolder is one the release script never reads;
- edits CHANGELOG.md: that edit is what put every open pull request in
  conflict with the others;
- edits docs/design.md: the same, for the design notes, which the release
  commit rebuilds from the docstrings.

The label waives the first rule only: the other two are the conflicts the
whole change exists to end.

A release is a pull request that changes ``__version__`` (read from the
merge base and the head, so an unrelated edit of src/version.py is not
one). It does all three by design and passes, unless changelog.d/ still
holds fragments at its head: they came in with a merge of main after the
release commit, their changes would ship in the release and their notes
in the next one. Reverting the release commit and running the release
script again gathers them.

The fragment's text is not checked here: scripts/release.py refuses one it
cannot read when the release is cut, and the unit tests run the same parser
over every fragment on the branch.

```
    python3 scripts/changelog_check.py <base sha> <head sha> [--labels a,b]
```

### scripts/release_guard.py

*[scripts/release_guard.py:1](../scripts/release_guard.py#L1)*

Check a version tag before the release job publishes it, and name the
tag its notes start from.

Design (issue #134, 2026-10-29): the release job publishes whatever tag
reaches it, and nothing checked the tag until now. Three refusals, each
before anything is published:

- the tag must be exactly ``vX.Y.Z``: the app's update check counts only
  such tags, and data releases (``esobuild-assets-<update>-<date>``) are
  created by hand, never by this job;
- it must equal ``v`` + ``__version__`` in the tagged commit's
  ``src/version.py`` (read from the commit, not the checkout): the assets
  are named from that file, and the app compares its own version with the
  tag, so a mismatch would offer an installer that reports the wrong
  version (a tag pushed on the wrong commit, or a release commit missing);
- its commit must be on ``main`` (``git merge-base --is-ancestor``): tags
  are outside the branch ruleset, so a tag on an unmerged branch would
  publish code no pull request merged.

The previous ``v*`` tag (``git describe`` from the tagged commit's first
parent, which for a merge commit is main as it was) goes to the job's
output as ``previous``: GitHub's generated notes then cover the changes
since the release before this one, whichever release GitHub would
otherwise have picked as the base. Every release is now born a beta, and
with a Stable release as the latest GitHub may compare against that.

Standard library and git only; the job runs it on the runner's own Python.

```
    python3 scripts/release_guard.py <tag> <commit> [--main-ref origin/main]
```

### scripts/promote_release.py

*[scripts/promote_release.py:1](../scripts/promote_release.py#L1)*

Make a beta the Stable release, take a Stable release back, list the
betas that could be promoted, or open a reminder when Stable falls behind.

Design (issue #134, the maintainer's decisions of 2026-10-29): every tag is
published as a GitHub pre-release, a beta. Promoting turns that same
release into a full one and marks it latest, so Stable users run exactly
the build beta users ran, and ``/releases/latest``, which the app's Stable
channel and the home page read, moves to it. Nothing is rebuilt or
retagged.

A beta may be promoted when:

- it is newer than the Stable release and carries all three files;
- it was published at least 48 hours ago;
- the maintainer used it live, in at least one session with fights; the
  script cannot see that, so ``--used-live`` says so;
- no issue labelled ``regression`` affects it. A regression issue names the
  version that brought the fault in as the first ``X.Y.Z`` in its title
  (never its body, where a pasted "Python 3.14.10" would read as a
  version). While open it affects that version and every later one; once
  closed, those published before it was closed, since the fix can only be
  in a later release. So a fixed regression still marks the versions that
  carried it, which is the rule "no later beta fixes a fault in it". A
  regression whose title names no version affects every release until its
  title does: a rule that cannot be read must stop a promotion, not let it
  through. An issue that turns out not to be a regression loses the label.

``--force "<reason>"`` overrides the last three rules and writes the reason
into the release notes (a crash fix that cannot wait two days); the first
is never overridden.

The release notes are rewritten as the changes since the previous Stable
release: every pull request line of the releases in between, oldest first,
without repeats, and the compare link. The app's update popup shows a
Stable user these notes, and a Stable user skips every beta in between.

``/releases/latest`` can lag a minute behind a change (seen on
2026-10-28), so the check of it retries once. The script then starts the
Pages workflow, which rebuilds the home page's buttons on main: a
``release`` event would run on the tag, and the github-pages environment
deploys from main only.

``--demote`` pulls a bad Stable release: it becomes a draft again and the
previous Stable release is marked latest. A draft is invisible to the app
(both channels read without a login, which never sees drafts), to the home
page and to ``--candidates``; left a pre-release it would still be the
newest beta, offered on Beta and on the home page. Installs that already
updated keep it. ``gh release edit <tag> --draft=false --prerelease``
publishes it again as a beta.

``--candidates`` lists the betas newer than Stable and what each still
lacks: a session uses it to propose a promotion, never to make one.
``--remind`` (the weekly workflow) opens an issue when the oldest beta that
meets the time and regression rules was published more than 14 days ago,
which is a beta that has waited two weeks for a decision, unless one is
open already.

Needs the GitHub CLI, logged in (``GH_TOKEN`` in a workflow).

```
    python scripts/promote_release.py vX.Y.Z --used-live [--dry-run]
    python scripts/promote_release.py vX.Y.Z --force "crash fix" [--dry-run]
    python scripts/promote_release.py --demote vX.Y.Z [--dry-run]
    python scripts/promote_release.py --candidates
    python scripts/promote_release.py --remind [--dry-run]
```

### scripts/build_site.py

*[scripts/build_site.py:1](../scripts/build_site.py#L1)*

Build the home page (site/) into _site/ for GitHub Pages.

The page is a hand-written index.html whose download buttons need the
current release: the release assets carry the version in their names
(esolog-tail-windows-setup-0.13.3.exe), so no fixed link can point at the
latest installer. This script reads the latest release from the GitHub API,
fills the page's placeholders, and copies the page, its favicon and social
card, and the screenshots it uses from docs/screencaps/ into _site/.
.github/workflows/pages.yml runs it and publishes _site/.

Placeholders in index.html are {{name}} for the names in release_values()
plus {{site_url}} and {{beta_line}}. A placeholder left unfilled, a missing
asset or an unreadable release fails the build: a page with holes must not
be published.

site/ may hold more pages in folders of their own (site/research/ has the
project's working papers). Every other .html file under site/ has the same
placeholders filled, which is how such a page gets its absolute address
({{site_url}}) for the canonical link and the link preview; every other
file is copied as it is, at the same path. Such a page brings what it needs
with it: only the home page's img/ files are fetched from docs/screencaps/,
and a file of site/img/ with the name of one of them stops the build, since
one would replace the other. Files and folders whose names start with a dot
are left out. A page that has to show two opening braces as text writes
them as ``&#123;&#123;``, which the build leaves alone.

Everything that can refuse a build (a placeholder without a value in any
page, a missing screenshot, a clash of names in img/) is checked before the
output folder is touched, so a refused build leaves the last one whole.

The buttons name the latest release, which is the Stable one: every release
is published as a pre-release, a beta, and only a promotion makes one the
latest (issue #134). {{beta_line}} is a smaller line under them naming the
newest beta when one is newer than Stable (the maintainer's choice of
2026-10-29), and nothing otherwise. It is a nicety: if the release list
cannot be read, the page is built without it rather than not at all. It
says to choose Beta in Settings, since the app starts on Stable whichever
installer it came from. The beta is picked by the app's own
``update_check.newest_release`` (src/, standard library only), so the page
and the app's Beta channel cannot disagree on which release is the beta.

Standard library only, so the Pages job installs nothing.

## Taunt marks that pulse in a text page

### ringed

*[src/gui/icon_cache.py:27](../src/gui/icon_cache.py#L27)*

A copy of *image* with a ring of *color* just inside its edge: about
an eighth of the icon wide (8 px on the bundled 64 px icons), a dark
hairline outside it so it reads on any icon art, and a light hairline
inside. *phase*, 0 to 1 around one glow cycle, brightens the ring from
the colour itself (0) to a paler, lighter tone (0.5) and back, which the
fight view steps through to make a taunt mark pulse (issue #12).

### FightView._pulse_step

*[src/gui/fight_view.py:1054](../src/gui/fight_view.py#L1054)*

Design: Taunt marks pulse. A QTextBrowser page cannot animate, but
the document asks for an image's resource each time it paints, and
one set with addResource is taken before loadResource is asked. So
every ringed icon of the page is redrawn at the next phase
of the glow (IconCache keeps PULSE_STEPS images per ring colour) and
painted: a few small images every PULSE_INTERVAL_MS, no layout, so
the page never moves. The timer runs only while the page holds a
ringed icon and the view is shown.

The document keeps an image set with addResource when its page is
replaced, and so does not ask loadResource for it again. The rings
are therefore read off each page's HTML (setHtml): noted as they were
loaded, they stopped pulsing at the first redraw of the page, and a
live fight is redrawn all the time.

## Hidden names: the stand-in behind the blur

### src/gui/name_mask.py

*[src/gui/name_mask.py:1](../src/gui/name_mask.py#L1)*

Design: Hidden names. A screenshot of a fight, or a fight pasted into a
chat, shows the handles and character names of everyone in the group. The
Hide names switch (issue #72) keeps the name of the player whose client
writes the log and hides everyone else's, in every place the app shows a
name: the fight pane's rows and hover texts, the build, damage and
death-recap windows, the dps graph's legend, the timeline strip's hover
and pop-ups, and the Copy fight text. Enemy, pet, set and ability names
are never hidden.

Who is kept is read from the log, not configured: the game writes
``isLocalPlayer`` on every player's UNIT_ADDED line, ``T`` for the one
client writing the log (checked over 899 split logs: exactly one per log,
the same handle on 14 characters, the flag in the same place since the
oldest log of 2025). The engine puts it on each fight entry's player as
``is_local``. A reviewed log written by a friend therefore keeps the
friend, which is what "the handle of the person logging" means.

Which names are player names: a name is hidden when it is not the local
player's handle or character name and either starts with ``@`` or is the
character name of another player of the fight. The ``@`` rule reaches
every nested place a handle appears (the source of a heal in a death recap,
a caster in the penetration section, a timeline interval's source and
target) without threading the player list into each; the character-name
set reaches a player the log gave no handle. That set is read from the
entry's ``player_names``, every player unit the engine saw, rows or not:
a player whose PLAYER_INFO never reached the log has no row in the table
but still casts, heals and dies in the fight's other data (the review of
2026-10-27 found the gap when the set was read from the rows alone).
``anon`` (the engine's word for a player with neither handle nor name),
an anonymous group member's lettered ``anon-a`` (anon_names) and enemy
names fall through: neither names anyone, and no enemy, pet, set or
ability name starts with ``@``. An entry with no local player at all hides every name,
the safe direction.

A companion is named after its owner, "<owner>'s Companion" (companions.py).
The owner part is hidden or kept as the owner's own name would be, and the
"'s Companion" after it always shows, so the logging player's companion
stays readable and another player's reads "@▒▒▒▒'s Companion".

How a hidden name looks: the maintainer asked for a blurred or pixelated
name, the look of a screenshot with the names smudged out. The pages
drawn as rich text (the fight pane and the three windows) get a pixelated
word of the hidden name's length, its ``@`` left readable as text so the
row still reads as a handle. That word is **not** the real name pixelated.
Pixelated or blurred text can be read back when the font, the size and
the rendering are known (they are all public here) and the words are
short, so a picture meant to hide a handle would carry it. Instead the
mask makes a stand-in word from a keyed hash of the name (``stand_in``:
the key is random per run, so the same name gives the same word in every
row, window and pop-up of a run, and nothing persists), draws it in the
page's font at the requested size and weight, downscales it smoothly by
the block size and scales it back with nearest-neighbour. The result has
the blocky texture of a pixelated word, the ascender and descender
pattern of a word nobody has ever seen. The length is kept so the row's
columns stay where they were; a handle's length identifies nobody.

Where text is all there is (a tooltip, the strip's pop-up, the graph's
legend, a window title, the clipboard) a hidden name is ``@`` followed by
one shade block per hidden character: a QLabel cannot ask a view for an
image. A copy made for Discord takes a DiscordMask, which also writes the
handles it keeps as inline code, so the paste mentions nobody
(session_recap has the design).

The page asks for the image by URL, ``mask:<word>?color=rrggbb&pt=<n>&b=<0|1>``
(``image_html``), answered by ``FightView.loadResource`` from
``mask_image`` with the view's font family and device pixel ratio, cached
for the run by its parameters, as the link glyphs are (see gui.glyphs).
The word is lower-case letters and underscores for spaces, so the URL
needs no escaping and a malformed one is refused.

A folder names somebody too: the log is in the Windows user's own
(``C:\Users\<name>\Documents\...``), and so are the splits and the archives
beside it. With the switch on the window shows a file by its name alone
(issue #194), in an error's words as well, since an OSError's end with the
file's whole path (file_names_only, issue #567). One place needs more than
the name: the page before the first fight tells a new player where the log
is looked for, and gets the path from the game's own folder on
(from_game_folder). Settings' folder fields, the system's file dialogs and
the split log's *copy path* keep the whole path, which is what they are for.

## Text from outside the app: never read as markup

### src/gui/plain_text.py

*[src/gui/plain_text.py:1](../src/gui/plain_text.py#L1)*

Design: Text from outside is never read as markup. A name in an encounter
log, an addon's version and a release's notes are written outside the app,
and whoever wrote them chose every letter. Qt decides for itself what a
text is: a label or a hover given a text that holds a tag reads it as rich
text (Qt.mightBeRichText looks at the text, not at who wrote it), and rich
text can name a picture or a style sheet, which Qt then reads from the
address it gives. So a text from outside is never given to Qt as markup.
Three guards, each of which holds without the others:

- The parser. eso_log_structures.plain_line reads the angle brackets of a
  log's line as the quotation marks that look like them, so no name of a
  log holds a tag when the engine has it.
- Each place that shows such a text. A label that only ever shows text is
  set to Qt.PlainText: the status bar's, the DPS tab's header, Settings'
  line about the addon. A page or a hover that the app builds as markup
  escapes each name it puts in (html.escape). A hover that is a text alone
  goes through plain_tip.
- The pages. A page of the app's (gui.fight_view.FightView) is served the
  pictures the app draws and nothing else: blank_resource answers every
  other address, and an address of the app's that finds nothing. An
  icon's name is a file of the icons' folder and cannot lead out of it
  (gui.icon_cache). The release notes are read by notes_document.

What was measured (Qt 6.12.1; tests/unit/test_outside_text_gui.py keeps
the first five):

- An answer of nothing does not refuse an address. When a view's
  loadResource returns nothing for a picture, Qt reads the file itself
  from the address as it was written, a plain path included. So
  blank_resource answers with a picture, one clear pixel, and with an
  empty text for anything else.
- That holds for an address of the app's own. 'icon:x' is a file's name
  to Qt as well, and with no such icon to serve it was read from disk
  (the review of pull request #433). So the view hands nothing on to Qt.
- The third guard is the weakest. On a screen scaled to 200% Qt looks
  beside the address for a picture named ...@2x before it asks the view:
  with only x@2x.png on disk, the view was asked for that one by name.
  The view can stop the read, not that look. A page must therefore not
  hold such an address at all: the first two guards are the ones that
  count, and this one is for the place that forgot.
- Qt reads a style sheet named by a <link> or by an @import, and a
  background picture, as it reads an <img>, and reads them while it parses
  the text, before anything is drawn. A document that belongs to no view
  reads them from disk without asking anyone, so notes_document's own
  document answers for itself (_Sealed).
- A Markdown link's title becomes its hover, and that hover is read as a
  label's text is.
- The game writes no angle bracket: 0 of 183,968 text fields of 60 logs
  (eso_log_structures.plain_line).

A new place that shows a name is built as markup with the name escaped, or
is made plain. The tests ask each place for a name that holds markup and
read what Qt would draw.

### plain_line

*[src/eso_log_structures.py:35](../src/eso_log_structures.py#L35)*

*line* with each angle bracket written as the single quotation mark
that looks like it (U+2039, U+203A); the line itself when it holds
none.

Every line whose text the engine keeps passes here before it is split
(parse_line, ESOLogParser.parse_line; in fight_reread the map's line,
the one text it keeps), so no name, handle, ability, zone or map name
in the engine holds an angle bracket. What reads a line for a time or
an id alone reads it as it is, and so does the splitter, which writes
the line it read.
That is the first guard against a name being read as markup;
gui.plain_text has the others and the reason. The game writes none: 0
of 183,968 text fields of 60 logs hold one (2026-12-14), so a log the
game wrote is read as before. An ampersand is left alone, as 114
ability names hold one, and without a tag an entity is only text. The
two tests cost 0.05 microseconds on a combat line of 193 characters,
against 1.9 for parsing it (ESOLogParser.parse_line).

### notes_document

*[src/gui/plain_text.py:111](../src/gui/plain_text.py#L111)*

A release's notes as a document for a text browser: headings, lists,
bold and web links as Markdown gives them, and nothing that reads a
file. HTML in the notes is text (NOTES_FEATURES), but a comment, which
is left out; a picture is written as its words, or NO_WORDS; a link
that is not a web address is left as its text; a link's title, its
hover, goes through plain_tip.

The pictures are taken out before the document has a view, so nothing
is ever asked for them. GitHub's own notes hold none: they are a list
of pull request titles.

## Links in the fight pane: the hover cue, the dps glyphs and what a screen reader hears

### src/gui/fight_view.py

*[src/gui/fight_view.py:1](../src/gui/fight_view.py#L1)*

Fight detail pane: a QTextBrowser that serves the bundled ability icons to the
rendered HTML (``icon:<stem>`` image URLs), shows an ability's name while an
icon is hovered, and opens ESO-Hub links in the system browser.

Links never navigate the document itself: every click is routed through
anchorClicked, and only http(s) targets are opened externally. A click on a
player's death-recap button is announced through death_recap_requested, a
click on a player's name, or on the '?' after a lone Class Mastery,
through build_requested, a click on their dps
figure through damage_requested, a click on the header's group dps figure
through graph_requested, a click on a player's build-issues (i) through
issues_requested, a click on a player's pen/crit token through
pen_crit_requested, a click on a healer's healing token through
healing_done_requested (issue #242), a click on a death's Positions link through
positions_requested (a moment of the fight, issue #214) and on the
header's through fight_positions_requested.

A player's name and dps figure look like plain text (the dps figures carry
a small glyph that says they can be clicked, see gui.glyphs; the names do
not), so the pane shows they can be clicked while the pointer is over them:
the text is underlined in the link color (see _show_hover_cue). The glyphs
are images the page asks for by URL, served by loadResource like the icons,
and so are the pixelated stand-ins the Hide names switch puts in place of
other players' names (``mask:`` URLs, see gui.name_mask) and the bars
against the cap (``capbar:`` URLs, see gui.cap_bar), which the window gives
the view before the page (set_cap_bars). The role icons are such images too
(``role:`` URLs, see gui.role_icons).

An image is no text, and other programs cannot load its address. So a
selection taken off the page (the context menu's Copy, Ctrl+Insert, a drag)
has the letter of each role icon and the word of each class icon in its place
(createMimeDataFromSelection): what the icon took the place of on the page
(issues #556 and #509).

Design: a screen reader reads a QTextBrowser's text, where every image is
U+FFFC; Qt keeps an image's alt attribute but never reads it out. So the
view gives its accessible description the page's text with each image
replaced by its alt text (an ability icon on a bar says the ability, a
glyph what it opens, a hidden name 'hidden name'; an icon beside its own
name has alt="" and says nothing), rebuilt whenever the page changes
(issue #77). The taunt ring's pulse stops, at its plain phase, while
Reduce motion is on (set_reduce_motion).

A page can have an instance's art across its top (set_art, issue #249;
gui.instance_art has the design): the view paints the strip on its viewport
before the page, at the page's own place, so it scrolls with the text, is
as wide as the viewport at any width, and is no part of the page: a
screen reader meets nothing of it. The page leaves the room
(instance_art.STRIP_SPACE, gui.instance_render), with a paragraph that
holds one no-break space, which is in the page's text. The art is asked for before each page that has it:
a page set without the asking has none, so no later page can be drawn over
a strip left behind.

### FightView._show_hover_cue

*[src/gui/fight_view.py:895](../src/gui/fight_view.py#L895)*

Design: the hover cue. Underline the hovered player name or dps
figure in the link color; any other target, or none, clears the cue.

A name or dps figure keeps the look of plain text in the page (the
figures carry a glyph beside them, see gui.glyphs; the names do not,
since twelve underlined or blue names would be clutter). Qt rich text
has no hover styling, and changing the document's own character
format on hover would enter the undo stack, relayout the page and
invalidate the cursors the in-fight search holds. So the cue is an
extra selection: a format painted over a text range without touching
the document. The search's highlights are extra selections too, and
setting one list replaces the other, so the view owns both lists and
applies their union. The selection covers the anchor's text and stops
at its glyph, which is an image fragment of the same anchor; the
glyph still triggers the cue and the tooltip, since the pointer on it
is the pointer on the anchor.

### src/gui/glyphs.py

*[src/gui/glyphs.py:1](../src/gui/glyphs.py#L1)*

Design: Link glyphs. The fight pane has three kinds of link that are not
ESO-Hub pages: a player's name opens their build window, their dps figure
their damage window, and the header's group dps figure the dps over time
graph. All three are drawn as plain text in the pane's own colours, by
choice: twelve underlined or blue names in a trial fight would be clutter,
and the name is the row's identity. The cost is that nothing says they can
be clicked until the pointer is on them (the hover cue, see
FightView._show_hover_cue), and the two dps figures suffered most: the
group figure sits in the muted stats line where nothing else is clickable,
and the damage window has no other way in at all (issue #34).

So the two figures carry a small glyph inside their anchor, drawn here with
QPainter rather than shipped as a file: after the group figure, a short
polyline in the graph's own line style (about 2 px, round joins) in the
theme's link colour, the one coloured mark in that grey line; after each
player's figure, three bars, longest on top, in the muted colour, since
there are up to twelve of them. Being inside the anchor, a glyph is part
of the click target and of the hover: the view underlines the text beside
it and shows the same tooltip. The glyph follows the pane's font size and
is drawn at the view's device pixel ratio, so it stays crisp on a scaled
display (Qt lays out an image that carries a device pixel ratio at its
logical size). Names stay plain, with their hover cue.

The (i) of possible build issues is drawn here too (issue #140). It was the
font's ⓘ in the link colour after the class text, where it drifted right
with the text's length, thin and among muted words, and was easy to miss;
the first-damage * after the name was the mark people saw. It now sits on
the name, right after it (where the * was until issue #159 moved who
opened the fight to a line under the table), bold with a faint halo of its
own colour. Qt rich
text has no text-shadow, filter or opacity, so the glow cannot come from
the page: the glyph is a ring about the size of the font's ⓘ (11.5 px of
11 at 9 pt), half again as heavy, over a radial gradient that is clear
inside the ring, about two fifths opaque at its outer edge and nothing at
the image's edge; the clear inside keeps the i at the link colour's full
contrast (issue #77). The image is as tall as the text line, so the halo
has 2 to 3 px around the ring, and aligned to the line's top: Qt centres
a middle-aligned image on half the x-height above the baseline, which
pushed a line-tall image 2 px under the line and made each marked row
taller. The main window passes the fight view's line height into the page
(render_html's line_px), so the image fits whatever font the system gives;
without it the page estimates the line as 1.3 em, Segoe UI's. A death
chip or a hidden name's stand-in on the same line adds only descent, so
the line's top, and the ring with it, stays level with the name. At 100%
scaling the ring's inside is 8 px tall, and a dot and stem placed freely
ran together into a bar touching the ring, so the i is laid out in whole
device pixels from the image's own width (issues_i_layout): a 2 px dot, a
clear pixel, a 3 px stem, and a clear pixel above and below. No
pulse: a still mark, so Reduce motion has nothing to stop. The fight
list's ⓘ is list text, which cannot be bold or glow without a delegate,
and the popup is a label that cannot serve these images; the build window
shows the popup's list, so all three keep the font's ⓘ.

Replay fight in the header has a play button after its words (issue
#591): a disc in the link colour with the triangle cut out of it, so the
pane shows through. A bare triangle would look like the ▶ that elsewhere in
the app steps to the next fight or death; the disc makes it a button. The
triangle is cut, not painted in the pane's colour, so the drawing needs to
know no theme but the link colour it is given.

The page asks for a glyph by URL, ``glyph:<kind>?color=rrggbb&px=<n>``
(fight_render.glyph_html), which FightView.loadResource answers from here:
one image per kind, colour, size and ratio, kept for the session.

## The text size

### src/gui/text_size.py

*[src/gui/text_size.py:1](../src/gui/text_size.py#L1)*

The app-wide text size (issue #77): one percentage of the system font,
saved as display.text_scale, set from Settings or with Ctrl+=, Ctrl+- and
Ctrl+0.

Design: the size is applied with QApplication.setFont, so every widget
that has not set a font of its own follows it, and every rendered page,
which sizes its text from its view's font (base_pt), follows it on the
next render. What is drawn in pixels rather than points (the timeline
strip's rows and label column, the dps graph's margins and legend, the
icons in rendered pages) asks scale() and grows with it, but never
shrinks below its size at 100%: icons and rows that small stay legible,
and at 100% everything is drawn exactly as before the setting existed.

The system font is read once, before the first change, and every
percentage is of that font, so stepping up and back down returns to the
same size rather than drifting with rounding. Qt is imported only where a
font is set, so the page renderers can ask scale() without it.

QApplication.setFont posts the change to each widget rather than sending
it, so straight after it every view still reports the old font, and a page
rendered then from its view's font comes out at the old size (the
Settings path did just that: Save, redraw, old size). apply() delivers the
posted font changes before it returns.

## Pop-ups

### src/gui/popup.py

*[src/gui/popup.py:1](../src/gui/popup.py#L1)*

The frame of the app's pop-ups: a row's of the buff timeline
(timeline_strip.SummaryPopup), a player's and the group's possible build
issues (build_issues_popup) and a release's notes (update_popup). A pop-up
lays its parts out in ``page``.

It is a Qt.Popup: it closes on a click elsewhere or Esc, and deletes itself
then. Nothing keeps a reference to one, Qt owning it through its parent, so
Python never frees it off the UI thread; main_window looks an open one up
among its children.

Until issue #569 each was sized once, as it opened, and had an Esc of its
own. Both went wrong with what the reader does while one is up.

Ctrl+= works then, and the words grew in a box that did not. Qt pushes a
window up to its layout's least size and no further, and wrapped text gives a
least height far below what it needs: at 110% the Armour row's had 150 of the
176 px it needed, and the first line to go was its last, the link to the
moment's events. So the frame is fitted again at a new text size, each time
from the point it was opened at, so that it goes back there as the text gets
smaller. It is sized by hand because QWidget.adjustSize makes no window
higher than two thirds of the screen: a player's two findings, opened at 200%
on a screen 800 px high, lost their last line.

The page is in a scroll area for the pop-up that is higher than the screen.
A row's in a fight with 12 players, three of them casting, is 626 px high at
100% and 1,154 at 200%, and a full HD screen scaled to 150% has 672 above the
taskbar. The page gets its size here and not from the scroll area
(widgetResizable), which would have it as wide as itself, a scroll bar wider
than the text asks for. Where the text then takes a line less, the area sees
no need for a bar: 7 of 321 pop-ups higher than a screen of 680 px were cut
off, with no way to their last lines.

Esc went to the search field when the cursor was there, where a click on the
timeline leaves it. The field clears itself by a shortcut (fight_tabs), and Qt
looks for a shortcut before it hands the key to a pop-up: the first Esc threw
the search away, and the pop-up stayed however often it was pressed. Before
that Qt asks the widget the key is for whether it wants it for itself
(ShortcutOverride). Saying yes is how its menus get theirs, and holds against
a shortcut added later as well.

### PopupText

*[src/gui/popup.py:56](../src/gui/popup.py#L56)*

A pop-up's text, where Tab goes from link to link. Qt tells nobody
which one it came to: link_reached does, with the text of the link, ''
when Tab left them. And a scroll area shows the widget that has the
focus, which is all of the text: in a pop-up higher than the screen the
first Tab went to the middle of it, and the links after that went by out
of sight. So the text says where the focus is within it.

### MainWindow._close_fight_popups

*[src/gui/main_window.py:2523](../src/gui/main_window.py#L2523)*

Close the pop-up of a timeline row or of build issues that was
opened on the fight before, now that *entry* is on the page, or none
(issue #569). A click elsewhere closes one, but the page changes with
no click: the next fight ends while the list follows the log, a
review has loaded, a Settings replay empties the list. The pop-up
stayed with the last fight's figures, and its link, which gives a
moment and no fight, opened the new one's events there.

The same fight can be written again as well, when the game had cut it
in two and it goes on, or the group fights on after its end
(waiting_hits, 186 of 9,309 fights). That moves the figures of the
Armour and Crit damage rows and not the fight's length, so what a
pop-up says is compared with what it would say now. It stays if that
is the same, as after a late death, or at another text size. When
Windows goes from light to dark, or back, all of them close: the text
has the colours of before, and its links could hardly be read.

Closed and not made again: the new fight may have no such row, no
such player and no such finding. A reader in the middle of one can
pick the earlier fight and open it again.

## The trial score banner

### src/banner_capture.py

*[src/banner_capture.py:1](../src/banner_capture.py#L1)*

The trial completion banner, captured from the screen after END_TRIAL (issue #167).

Design: The score banner. When a trial or a veteran arena completes, the game
shows "COMPLETED: SUNSPIRE (VETERAN)" with the final score, the time, the
vitality bonus and the revives used, for ten seconds (TRIAL_COMPLETE_LIFESPAN_MS
in the game's centerscreenannouncehandlers.lua; one handler,
EVENT_RAID_TRIAL_COMPLETE, serves trials and arenas alike). Keeping a picture
of it is the traditional record of a run. The log writes END_TRIAL at the same
moment (the engine's _handle_end_trial), so the app can take the picture
itself, on Windows: it grabs the game's monitor once a second, reads each grab
with Windows' own text recognition, and keeps a grab in which the run's score
appears, cropped to the banner, as a PNG. Two things together make the capture
*verified*: the digits of the log's finalScore must be read off the picture,
whatever the client language, and the line that holds them must lie where the
game's window is the one on top (verify_on_screen). The game's own timer text
(trial_result.duration_text) is the fallback for a score the recognition split
badly. No banner is saved when no grab verifies (the game in exclusive
fullscreen, alt-tabbed away, no recognition language installed, the banner
never shown, its score hidden or misread) or when the game has no window on
screen; the app's diagnostic line says so. Grabs that did show something of
the banner are then kept apart for the user to choose from (Chris,
2026-12-13; banner_choices has the design).

Whose window (issue #261): the score alone proved too little. ESO Log Tail
writes the run's score and time on its own result strip (trial_result.
result_text) within seconds of END_TRIAL, so a burst that read every monitor
verified the app's own window on the second monitor, at +3.1 to +8.5 s, and
kept a picture of that monitor, in three runs of 2026-11-20 and 2026-11-21;
the game's banner was first read cleanly at +21.8 and +26.9 s in the two runs
that kept it. No text rule tells the strip from the banner for good, since
both state the same facts. So the burst finds the game's window
(game_window.find_game_window), reads its monitor alone and of that only the
top-centre of the game's client area (game_region), and asks for each line
that would verify which window is on top at the line's middle
(game_window.window_at): a line in any other window, the app's own or another
program's, does not verify, and banner.log says where it was read. The answer
has to hold for the moment of the grab, which is a few tenths of a second
before the line's place is known, so what lies over the game is noted before
the grab and again after the read (game_window.stack_over) and a grab counts
only when nothing moved in between. With no game window the burst keeps
nothing and never reads another monitor instead (Chris, 2026-12-04). It looks
for the window again every second, since a minimised game can come back and
a game in a window can be moved.

When the banner comes (issue #183): it waits in the game's announcement queue
behind higher priorities (champion points, experience, objectives, quest
updates; 3.5 s each), so a trial's showed 0.5 to 4 s after END_TRIAL and
Maelstrom Arena's about 25 s after it, at the end of an arena that queues
several. The burst therefore runs until END_TRIAL's own time plus
BURST_UNTIL_S, and for at least BURST_MIN_SECONDS when the line is read late
(burst_seconds): Vateshran Hollows' line, read 1 s late, was given only 15 s
and its banner came after; Maelstrom's, read 21.5 s late, was caught as it
appeared.

Keeping a whole banner: the banner is drawn in left to right over 1,700 ms
(CenterScreenLargeTextWipe in centerscreenannounce.xml) and drawn out over
2,000 ms at the end, so the first grab that verifies can hold part of it (the
Maelstrom file of 2026-11-01 stops at "Vita"). After it, FOLLOW_UP_GRABS more
are taken of the same monitor, a second apart, and the most complete one is
kept (more_complete): the one that reads the vitality bonus's digits, then the
one whose stats row reaches furthest right, a later one on a tie.

Why text recognition rather than a fixed rectangle: the banner's position is
in the game's UI units (230 from the top, centred, in centerscreenannounce.xml),
which scale with the resolution and the UI scale setting, so the crop comes
from the boxes the recognition returns for the title and the stats row. The
banner is centred on the game's window, so the crop is made symmetric about
the window's centre line: the left edge the words give fixes the right edge
too, which keeps the vitality icon and the revives count the recognition never
reads, and the undrawn part of a banner caught mid-wipe. Only the top-centre
of the game's client area (REGION_WIDTH_FRACTION by REGION_HEIGHT_FRACTION,
centred; game_region) is read and only the banner band is kept, so the group
frames and the chat stay out of the picture and the Hide names switch needs
no change. For a borderless game the client area is the monitor; for a game
in a window it is where the window lies, cut to the monitor.

Text level with the banner (issue #289): the part read holds more of the
game's own picture than the banner. In the first three trial banners kept
from a 3840x2160 screen (2026-11-02, 2026-11-11, 2026-12-05) the group
frames lay at its left edge and an addon's panel at its right, 3 px from the
title's end, and once a line of chat ended where the stats row begins, a row
higher. Every line that ended above the stats line counted as the title, so
the band reached the frames and, mirrored, the far edge: all three pictures
are 2304 px wide, the whole part read, where the banner takes about 1,000,
and other players' names are in them. So a line counts as the banner's by
where it lies about the centre line (banner_lines). The title is centred, so
the lines in its place that cross the centre line say how far it reaches
(_across). The stats row reaches further than a short title does: 1.14 times
as far under "LUCENT CITADEL" and 1.35 times under "SUNSPIRE", the shortest
trial name. So the row's lines (_row) are the stats line, which verified,
what leads up to it from the left (_row_left), and those wholly within the
row's room of the centre line. What leads up to the score is its label,
which the recognition read apart from its number in two of the three: 9 px
before it and 4.9 to 6.3 stats-line heights long. A line is followed when it
ends within ROW_GAP heights of what was taken so far and is no longer than
ROW_PIECE heights. A line of chat one row lower than in November would end
where the row begins, but it comes from the chat's own left edge, 11.6
heights or more away. The row is followed whatever was read of the title: a
banner without its label is cut, which is worse than a picture too wide, and
a piece of a title read in parts says too little of how far the row lies.
The row's room is as far as those lines reach, a tenth more allowed
(REACH_SLACK), or ROW_OVER_TITLE times the title's reach, whichever is
further: it takes in the rest of a row that the frame of the player's target
split, and the row right of a score whose label was not read. The gaps
between the lines decide nothing there: the gap the target's frame left
inside the row (127 px) is as wide as the one before the addon's line on the
same row (144 px, the unread revives count within it). The furthest the
row's lines and the title reach is the banner's reach (_reach), and a line
in the title's place is the banner's when it lies wholly within it, a tenth
more allowed: a title read in pieces, a title still drawing in. The band is
as wide as those lines, mirrored about the centre line as before. The row is not
centred as a whole: where its label was read whole its words began 495 and
507 px left of the centre line, and they ended, the revives count included,
about 435 px right of it twice (0/36, not read, measured on the picture) and
502 px once (31/36), so the left edge mirrored and padded covers the right.
What the game draws within the banner's own width stays in the picture: the
target's frame over the stats row in all three, the panel's edge under the
revives count. What the rule does not tell apart: a line across the centre
line in the title's place counts as the title whatever it is (the target's
health did once, and widened nothing); text the recognition joins to the
stats line is trusted with it; and a short line of other text on the stats
row counts as the row's when it lies within the row's room, or a word's gap
before the row. The burst asks whose window each line around the stats line
lies in (lines_around) and applies the rule to the game's own lines, so
another window's text sets no reach. By this rule the three pictures are
1,020 to 1,088 px wide.

What each burst saw goes into banner.log beside crash.log (burst_log_text,
append_burst_log): the run, when END_TRIAL was written and read, the game's
window as found (its program, monitor and client area) or that none was, the
outcome line, and one line per grab with the monitor, frame, how many lines
were read and whether the score or the time matched, or was read in another
window. Of the recognised text only the
lines holding a digit are kept in full (the stats line, the timer); other
announcements pass through the region, so the rest is only counted (Chris,
2026-11-01), and no pictures: those a miss keeps to choose from are in a
folder of their own (banner_choices), and the log says which grabs they are.
The newest BANNER_LOG_BURSTS bursts are kept.

Whose text the log keeps (issue #268): the part read is the game's, but a
window lying over the game there is read with it, a browser or a chat program
the player went to after the run, and the user guide asks for banner.log on a
public issue. So a line's text is written only when the line was read where
the game's window is on top, or in ESO Log Tail's own window, whose result
strip is the run's own facts and whose appearance in the log is what proved
issue #261; a line with a digit read in another program's window, or in a
grab the windows changed under, is counted and not written (Chris,
2026-12-04). The recognition can join the text of one row across a window's
edge into a single line, so the line's middle is not enough: every window
above the game whose rectangle meets the line's box is asked about, as for
the picture below, and the line counts as the game's only when the game is
on top at each point asked (read_in). What a click-through overlay draws over
the game counts as the game's, here as in the picture: the question of which
window is on top looks through it. "ESO Log Tail's own" is any window of its
process, a file dialog it has open among them. A log from before that rule
may hold such text, so it is not carried over (Chris, 2026-12-04): each
block's header ends with BANNER_LOG_MARK and the file starts with
BANNER_LOG_HEADER, blocks without the mark are dropped when the app starts
(tidy_burst_log) and at each capture, and a GrabRecord cannot be made without
saying whose window each line was read in.

A banner partly under another window (issue #266): the score is asked about
at one point, the middle of the line that verified, so a window over another
part of the banner does not stop the capture, and its content used to go into
the picture with the band, names from the app's own fight list among it.
The grab is still kept, cut down to the part no other window covers (Chris,
2026-12-04: a picture is always kept, though it can be a fragment). The band
is made from the lines read in the game's window alone (banner_lines), so
another window's text neither widens nor raises it. Then each window above
the game whose rectangle meets the band (game_window.stack_over) is asked
about at five points of the part it meets (probe_points): where the game's
window is on top at all five, the window is see-through there (an overlay)
and is left alone; otherwise that part counts as covered, and the picture is
the largest rectangle of the band that holds the verified point and meets no
covered part (clear_part). A window over the title alone is not met by that
band, which then holds the stats row only; so when no title line was read in
the game's window, the windows are asked about over the place the title
would have (title_place) as well, and a banner with one there counts as cut.
A covered part that holds the verified point itself cannot be cut out (a
window see-through there and solid elsewhere): it stays in the picture, which
is said to have a window over it (COVER_LEFT, said before a cut made
elsewhere in the same picture). Of the first verified grab and its
follow-ups the one kept is chosen in this order (banner_burst._better): one
with no window left in it; one whose banner lost nothing to a window, or
only the band's padding (the band without it, crop_rect's *padded*, is
still whole), before one that lost more; one with its title before one
without; the more complete; and of two as complete, the uncut one. A cut
alone does not decide, because each grab's cover is judged over its own
band and a grab without its title has a smaller one: a window resting just
under the stats row trims every whole banner and misses a title-less one.
banner.log and the status bar say when a banner was cut or has a window left
in it. A click-through overlay is not among the windows asked
about (stack_over leaves those out, as the question of which window is on top
looks through them): what such a window draws over the banner cannot be told
from the windows and stays in the picture.

Why Windows PowerShell: Windows.Media.Ocr is a WinRT API that Windows
PowerShell 5.1 (on every Windows 10 and 11) can call, so no package is needed;
pwsh 7 cannot, lacking the WinRT projection. One process serves a whole
burst, fed file paths on its standard input, which saves the 1.3 s start per
grab. The paths must be long paths: the WinRT StorageFile refuses 8.3 short
names. The engine is the user's profile language, or the first installed
recognition language; none at all is the unverified case.

Why Desktop Duplication (desktop_duplication) rather than Qt's screen grab:
on an HDR desktop every 8-bit grab comes out washed-out, the desktop being
composed in linear scRGB. Duplication hands the FP16 desktop over as it is,
and gui.banner_burst.frame_to_image turns it into sRGB: divide by the display's SDR white level
(DisplayConfig's DISPLAYCONFIG_SDR_WHITE_LEVEL, in units of 80 nits), so the
brightness Windows shows SDR white at lands on white, then Qt's colour-space
conversion from linear to sRGB. Qt's grab (QScreen.grabWindow) is the fallback
when duplication is refused, as it is in a remote session.

### src/banner_choices.py

*[src/banner_choices.py:1](../src/banner_choices.py#L1)*

The grabs of a missed score banner, kept for the user to choose from.

Design: Choosing a banner. The capture (banner_capture, gui.banner_burst)
saves a picture as a run's banner only when the run's exact score or time is
read off it. In three of the ten runs its log held on 2026-12-13 the banner
was on screen and the score was never read whole: 116058 came out as "11605"
in three grabs, 104417 as "10441" in two, 73450 as "734!" once. Every grab was
deleted, so nobody could see what was in the way. Chris's answer, 2026-12-13:
keep the best candidates, let the user pick one, show why each was not good
enough, and keep what is not chosen for seven days. The app still never claims
that a picture it could not confirm is the banner; the user does.

What a grab read is set against what the log says of the run (read_banner):
the trial's name, the score, the time, the vitality bonus and the revives. A
sign is what hardly occurs on screen but in the banner, and one is enough for
the grab to be offered. With its points, by which the offers are ranked:

- the trial's name in capitals on a line across the game's centre line, 4;
- the score one digit out (a digit missing, extra or wrong), 4, or two digits
  short and the rest unbroken ("734" of 73450), 3;
- the time, exactly, 3;
- the revives, exactly ("22/24"), 2;
- the vitality bonus, exactly, when it is not 0, 2;
- "Final Score", "Total Time" or both of "Vitality" and "Bonus", which only an
  English client shows, 1.

The time, the revives or the bonus one digit out, and one of those two words
alone (an addon's "Set Bonus"), add a point beside a sign and are none
themselves. Tried on the text of those ten runs, the signs came while
the banner was showing and at no other time. Two looser rules did not pass: a
bonus two digits out took the "100" that stood on screen for a whole burst,
and the "+15000" of the points message. A score two digits out in any way is
as loose: a "100" that stands on screen is so of 21050, in every grab, and the
four pictures were then all of it. A bonus of 0 is shown as read and counts
for nothing, since a lone 0 is anywhere.

The trial's name is matched by its letters alone (title_share), since the
recognition reads a title badly: "COMPLÜED: I-14RA CITADEL" holds 9 of the 12
letters of Hel Ra Citadel in runs of three or more. At 70% the titles of six
real screenshots pass (the seventh's was not read at all). It must be in
capitals too, as the game writes it: an addon made for a trial has the trial's
name on its panel all the run long, and was read in one of the ten runs. The
titles came out with 12% small letters at most, and every other line that held
a trial's name, that panel and those of 386 more screenshots, with 75% or more.

pick takes the most points first, of equal ones the later, and none within
CHOICE_GAP_S of one taken, so the pictures come from different moments: most
runs show the banner twice, some 3 and 18 s after the end.

A picture is cut about one place, so only what was read there counts: the row
with the most points, its lines taken together, since the recognition splits a
row into pieces that each say less than the run's time on an addon's timer.
The title adds its points to the row it is over (banner_capture.title_lines).
Read anywhere else it stands against the row, and is taken when the row does
not show more: it says where the banner is, and an exact time alone does not.

The crop (choice_band) is a confirmed banner's where it can be. But part of
the row was not read, so the row's extent is not known from its text: the band
reaches at least HALF_WIDTH row heights to each side of the game's centre line
(the row ends 502 px from it in pictures whose row is 25 to 27 px high), up by
TITLE_ABOVE of them when no title was read, and down by ROW_BELOW of the
title's heights when the title alone was. The row's height is that of the
shortest line that showed something of the banner: a row read in one piece
comes out 35 to 39 px high, and a group frame's number on the same row is 15.
On seven real banners at 3840x2160 the band held the whole banner whether the
row and title, the left piece, the right piece or the title alone was read,
1,080 to 1,986 px wide, where a confirmed one's is 1,020 to 1,088.

Only lines read wholly in the game's window are judged (the burst's rule for
banner.log, issue #268), and the picture is cut clear of every other window.

On disk (store, find, expire) a run's pictures are a folder of their own in
banner-choices, beside banner.log: not in the banner folder, which can be a
synced or shared one, since nobody has said yet that these are to be kept. The
folder is named as the run's banner file would be, so a run is matched to its
pictures as it is to its banner, after a restart and in a reviewed log. The
list of its pictures (choices.json) is written last, and a folder without one
is not offered. Nothing is renamed: Windows refuses that to a folder while a
virus scanner or a backup has a new picture in it open, and every picture of
the run was lost with it.
They can show other players' names, so what is not chosen, and what is past
CHOICE_DAYS, is deleted outright, not moved to the Recycle Bin.

### src/game_window.py

*[src/game_window.py:1](../src/game_window.py#L1)*

The game's window on the desktop: which window it is, where it lies, and which
window is on top at a point of the screen (issue #261).

Design: The game's window. The score banner's capture (banner_capture) used to
read every monitor and keep the first grab on which the run's score could be
read. ESO Log Tail writes that score on its own result strip within seconds of
END_TRIAL, sooner and more legibly than the game draws its banner, so with the
app on a second monitor the burst verified a picture of the app and kept it
(the three captures of 2026-11-20 and 2026-11-21). No rule on the text can
tell the two apart for good: the app prints the same facts as the banner, and
the number rule that had kept the strip out until then did so by accident. So
the capture is tied to the game's window instead: only its monitor is read,
only the top-centre of its client area, and a line proves the banner only
where the game is the window on top.

Which window (find_game_window): a visible top-level window, not minimised
and not cloaked (on another virtual desktop), of class EsoClientWndClass,
whose program is eso64.exe (measured 2026-11-21 on the Steam install: a
borderless popup, style 0x94000000, its client area the whole monitor). The
class is looked at first, so the program's name is read for a handful of
windows at most; a name that cannot be read passes on the class alone. A game
in exclusive fullscreen that is alt-tabbed away is minimised, so it is not
found, which is right: it is not on screen. With two clients running (live
and the test server are both eso64.exe) the foreground one is taken, else the
first found, which is the topmost: EnumWindows goes down the Z order (Chris,
2026-12-04); a burst that has taken one keeps it while it is there (*prefer*).
With no window found the burst keeps nothing, and does not fall back to
reading every monitor, so nothing off another monitor can be saved or logged
(Chris, 2026-12-04).

Where it lies: the monitor is the one Windows gives for the window
(MonitorFromWindow, the nearest), named as GetMonitorInfo names it
(\\.\DISPLAY2), which is the name DXGI gives the same output
(desktop_duplication.OutputInfo.device_name), so the burst opens that output
alone. The client area's rectangle on the screen gives the part to read
(banner_capture.game_region): the banner is centred on the game's own middle,
not the screen's, when the game runs in a window. The burst asks again every
second, so a game that is moved, resized or put on the other monitor during
the 45 s is read where it is.

Which window is on top (window_at): WindowFromPoint, then that window's root.
It answers with the window a click at the point would reach, so it looks
through click-through overlays (layered, transparent windows drawn over a
game), which do not hide a banner either. A *disabled* top-level window is
still the answer, which matters because Qt disables a window for as long as a
modal dialog of its own is open (ESO Log Tail's, with Settings open): the
documentation's "does not retrieve a handle to a hidden or disabled window"
holds for child windows, whose point goes to their parent. Measured
2026-12-04 on Windows 11, for a plain popup and for a Qt main window under its
own modal dialog, and kept true by a test on a real window
(tests/unit/test_game_window.py).

When it is asked: the answer is wanted for the moment of the grab, and the
line's place is only known once the grab has been read, a few tenths of a
second later. A window that left the banner's place in between (the player
clicking back into the game with the app's strip in the grab) would not be
seen. So what lies over the game is listed (stack_over: down the Z order to
the game's window, the windows that are visible, not minimised, not cloaked
and not click-through, with their rectangles as drawn) before the grab and
again after the read, and a line counts only when the two are equal: the same
windows over the game, in the same order and places, and the game's client
area unmoved. Since the saved picture and banner.log are made from the same
answers (issues #266, #268), the burst asks for more than the two. What lies
over the game must have been the same for half a second before the grab
(banner_burst.SETTLE_S): the picture can be a screen refresh older than the
list taken just before it, and Windows changes a window's state at once and
goes on drawing the change for a moment (a restored game growing out of the
taskbar over the browser behind it), so for that moment the lists and the
screen disagree. And a last list, taken after every point has been asked
about, must equal the one after the read. Two gaps are left. A window that
came after the list before the grab and went before the one after the read,
a few tenths of a second, is in the picture and in no list. And the lists
are made with EnumWindows, which leaves out Windows' own surfaces (a
notification, a flyout, the Game Bar's windows), while the question of which
window is on top does answer with them: one of those over the banner's
place is not asked about and its coming and going is not seen (issue #272).

All rectangles and points are physical pixels, as DXGI's are: each call runs
with the thread set per-monitor DPI aware, whatever the process is. Everything
here is ctypes on user32 and kernel32 with plain handles, nothing of Qt's, so
it runs on the burst's thread (the rule of issue #18), and off Windows the
lookups answer None.

### src/desktop_duplication.py

*[src/desktop_duplication.py:1](../src/desktop_duplication.py#L1)*

One frame of a monitor through DXGI Desktop Duplication, in the desktop's own pixel
format: BGRA8 on an SDR desktop, RGBA16F (linear scRGB) when Windows HDR is on.

Design: Desktop Duplication through ctypes. The trial completion banner (issue #167)
must be captured on an HDR desktop, where every 8-bit grab (GDI, Qt's
QScreen.grabWindow, Windows Graphics Capture with an 8-bit format) comes out
washed-out: Windows composes an HDR desktop in linear scRGB floating point and the
8-bit paths clip it without the transfer curve. Desktop Duplication hands the
composed desktop over as it is, R16G16B16A16_FLOAT when HDR is on, so the
conversion to sRGB can be done properly (gui.banner_burst.frame_to_image). The
packages that wrap the API either need numpy and OpenCV (windows-capture, about
150 MB in the frozen app) or still need a Direct3D device made by hand (pywinrt), so
the API is driven directly through ctypes: a Direct3D 11 device per adapter, its
outputs enumerated through DXGI, IDXGIOutput5::DuplicateOutput1 asked for FP16 or
BGRA8 frames, each frame copied to a staging texture and mapped for reading. The
vtable positions below are the declaration order of d3d11.h and dxgi1_5.h; a wrong
one crashes the process, so run_self_test() exercises every call on a real desktop.

The first AcquireNextFrame after DuplicateOutput often returns an empty texture
(LastPresentTime 0: no desktop image presented since the duplication began), so
grab() keeps acquiring until a presented frame comes or the deadline passes.
Desktop Duplication is refused inside some remote sessions and on an output that
belongs to another adapter than the device, which is why every adapter gets its
own device.

### src/gui/banner_burst.py

*[src/gui/banner_burst.py:1](../src/gui/banner_burst.py#L1)*

The burst that captures the trial completion banner (issue #167): the GUI
side of banner_capture.

Design: The capture burst. A BannerBurst lives on the UI thread, owned by the
main window, one at a time, started the moment the engine reports END_TRIAL
(on_trial_result), before the fight that carries the result is finalized:
END_COMBAT trails a successful END_TRIAL by up to six seconds on the real logs,
and the banner is on screen for ten. All the work runs on the burst's thread:
once a second until END_TRIAL's own time plus 45 s
(banner_capture.burst_seconds) it finds the game's window
(game_window.find_game_window: every second, because the window can be
minimised and come back, be moved, or change monitor while the burst runs),
keeps a Desktop Duplication reader open for the game's monitor alone
(desktop_duplication; a lost desktop, a mode or HDR switch, is reopened once,
and a game on another monitor than a second ago gets that monitor's reader),
notes what lies over the part of the window it will read
(game_window.stack_over), grabs the monitor, converts the frame
(frame_to_image), cuts the top-centre of the game's client area
(banner_capture.game_region), writes it as a PNG in a temporary folder and
reads it with the Windows recognition (one PowerShell process for the whole
burst). It then verifies the grab: the run's score on a line that lies where
the game's window is on top (banner_capture.verify_on_screen,
game_window.window_at; the app's own result strip shows the same score, issue
#261), and only if what lies over the game is the same after the read as
before the grab, so the answer is about the picture that was read
(_Worker._judge: it must also have been the same for SETTLE_S before the
grab, since Windows goes on drawing a window's coming or going for a moment
after the lists show it, and still be the same once every point has been
asked about). The UI thread only takes part when the game's monitor cannot be
duplicated (a remote session), grabbing that screen through Qt's QScreen,
which must be used from the UI thread, and handing each picture to the thread
with the window, what lay over it at that moment and whether that had been so
for SETTLE_S. The first verified
grab is followed by banner_capture.FOLLOW_UP_GRABS more, a second apart, for a
banner still drawing in. For each verified grab the thread works out the part
to keep: of the lines around the stats line that were read in the game's
window (banner_capture.lines_around), those that are the banner's by where
they lie about the game window's centre line (banner_lines; issue #289),
their band symmetric about that line (crop_rect), and of that band the part
no other window lies over
(covered_parts, banner_capture.clear_part; issue #266). The grab kept
(_better) is one with no window left in its picture before one with, then one
whose banner lost nothing but padding to a window before one that lost more,
then one whose title was read before one without, then the most complete
(banner_capture.more_complete), and the UI thread saves that part of its PNG
under the run's name in the banner folder. A burst that runs out with nothing
verified, or with no game window found, or whose recognition dies, saves no
banner, and the reasons the thread noted (no duplication, a lost monitor, the score read
outside the game's window) go into the status-bar line. Its best grabs are
then kept for the user to choose from (banner_choices has the design): each
grab that did not verify is asked what it read of the run, of the lines read
wholly in the game's window alone (_Worker._offer, by the stricter rule of
banner.log, since what a line says is shown beside its picture), and one with
a sign of the banner is an offer, its picture cut clear of other windows as a
verified one's is, and no offer at all when a window lies over the line it is
cropped about. Every outcome, a
cancelled burst's too, is written to banner.log with the game's window as
last found and a line per grab (banner_capture.burst_log_text); a recognised
line's text goes in only when the line was read in the game's window or the
app's own, with no other window over any part of its box
(banner_capture.read_in; issue #268).
The thread holds frames, images, paths and text, never a widget, so nothing of
Qt's widgets is touched off the UI thread (the rule of issue #18); the burst
deletes itself after it reports.

### src/gui/banner_choice_dialog.py

*[src/gui/banner_choice_dialog.py:1](../src/gui/banner_choice_dialog.py#L1)*

The window in which a run's score banner is chosen from the grabs of a
capture that confirmed none (banner_choices has the design).

Each picture is shown with when it was taken, why it was not confirmed, and
what it read of the run against what the log says, so that the choice rests on
the picture and what keeps getting in the way can be seen. The window only
asks: picked and none_of_these say what was answered, and the main window
saves and deletes. Closing it any other way leaves the pictures for later.

Decide later is the button that Enter presses when the window opens, so that
a key meant for the game cannot choose a picture or delete them.
