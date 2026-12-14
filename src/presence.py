"""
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
"""


def line_replaces(given, held) -> bool:
    """Whether what a PLAYER_INFO line gives of a player's build (their
    bars, or their gear) takes the place of what the record holds: always,
    unless the line gives none and the record holds some ("A member the
    game gives no bars for", above)."""
    return bool(given) or not held


def present_share(start_ms: int, end_ms: int, joined_ms: int | None,
                  left_ms: int | None) -> float:
    """The percentage of the fight from *start_ms* to *end_ms* that a player
    who joined at *joined_ms* (None: before the fight) and left at *left_ms*
    (None: still there) was present for."""
    span = end_ms - start_ms
    if span <= 0:
        return 0.0
    since = max(start_ms, joined_ms if joined_ms is not None else start_ms)
    until = min(end_ms, left_ms if left_ms is not None else end_ms)
    return max(0, until - since) / span * 100
