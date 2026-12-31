"""Tracked effects: rules anyone can paste, and the tracker they drive
(engine side, no Qt). Issue #10.

Design: every item on the uptime line is a rule. A rule names an effect by
its ability ids and asks for its uptime or its stack count on a chosen kind
of unit, in a plain text anyone can copy to others. One rule per line::

    # Name = ability ids... on <scope> [stacks | each | dots] [expected <sizes>]
    Major Courage = 109966 on group expected large
    Taunt         = 38254 on boss each expected small large
    Off-Balance   = 45902 62988 39077 34733 20806 130139 on boss
    Touch of Z'en = 126597 on boss dots
    Crux          = 184220 on self stacks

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

    Veteran trials   damage   whole fight     time hit
    Major Breach       92.0   75.7 (18.5)   85.7  (9.0)
    Alkosh             77.9   43.5 (35.1)   64.5 (14.3)
    Minor Brittle      64.7   50.3 (18.6)   59.4 (10.5)
    Major Brittle      71.9   51.7 (23.8)   65.6 (10.4)
    Off-Balance        31.1   23.1 (10.7)   28.0  (7.0)
    Taunt              91.7   73.0 (19.2)   86.4  (6.0)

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
"""

import re
from dataclasses import dataclass
from typing import (
    Callable,
    Dict,
    FrozenSet,
    Iterable,
    List,
    NamedTuple,
    Optional,
    Tuple,
)


class Interval:
    """One span of an effect in a fight entry, read as the dict it was
    ({'start_ms', 'end_ms', 'stacks', 'target', 'source'}: iv["start_ms"],
    iv.get("stacks"), compared equal to that dict), held in slots (issue
    #110). A trial night's entries hold tens of thousands of these (62,927
    over 38 Sunspire fights), and as dicts they were a quarter of the
    fight history. *stacks* None is a span without that key."""
    __slots__ = ("start_ms", "end_ms", "stacks", "target", "source")
    __hash__ = None

    def __init__(self, start_ms, end_ms, stacks=None, target="", source=""):
        self.start_ms = start_ms
        self.end_ms = end_ms
        self.stacks = stacks
        self.target = target
        self.source = source

    def keys(self):
        return [k for k in self.__slots__ if k != "stacks" or self.stacks is not None]

    def __iter__(self):
        return iter(self.keys())

    def __len__(self):
        return len(self.keys())

    def __contains__(self, key):
        return key in _INTERVAL_KEYS and (key != "stacks" or self.stacks is not None)

    def __getitem__(self, key):
        # The strip reads these for every span it paints: no key list here
        if key in _INTERVAL_KEYS and (key != "stacks" or self.stacks is not None):
            return getattr(self, key)
        raise KeyError(key)

    def get(self, key, default=None):
        if key in _INTERVAL_KEYS and (key != "stacks" or self.stacks is not None):
            return getattr(self, key)
        return default

    def items(self):
        return [(k, getattr(self, k)) for k in self.keys()]

    def as_dict(self) -> dict:
        return dict(self.items())

    def __eq__(self, other):
        if isinstance(other, Interval):
            return self.items() == other.items()
        if isinstance(other, dict):
            return self.as_dict() == other
        return NotImplemented

    def __repr__(self):
        return repr(self.as_dict())


_INTERVAL_KEYS = frozenset(Interval.__slots__)

SCOPES =("self", "group", "pets", "boss", "enemies")
KINDS = ("uptime", "stacks", "each", "dots")
# After the percentage of an ``each`` rule on the group, which is of its
# players and not of the fight (issue #652)
OF_GROUP = " of group"
# Group sizes a rule can be expected in (issue #13): one player, two to
# four, five or more; ``all`` is the three
SIZES = ("solo", "small", "large")
DOTS_CAP = 5  # Touch of Z'en's bonus stops at five damage-over-time effects
# Seconds between two hits of the group on a boss that still count as hitting
# it (hit_window)
HIT_GAP_S = 5

# Unit kinds the engine reports for an effect's target, per scope. A boss
# rule keeps its spans on the other hostiles too: they are what it measures
# in a fight without a boss
_SCOPE_KINDS = {
    "self": {"self"},
    "group": {"self", "group"},
    "pets": {"pet"},
    "boss": {"boss", "enemy"},
    "enemies": {"boss", "enemy"},
}
HOSTILE_KINDS = frozenset({"boss", "enemy"})
PLAYER_KINDS = frozenset({"self", "group"})

# The uptime line's own items, tracked in code until 0.8.0 (ids from the
# BuffTheGroup addon; the taunt debuff's from the logs)
UPTIME_LINE_RULES = """\
Major Courage    = 109966 on group expected large
Major Force      = 61747 on group expected large
Major Slayer     = 93109 on group each expected large
Powerful Assault = 61771 on group each
Lucent Echoes    = 220015 on group expected large
Pearlescent Ward = 172621 on group expected large
Taunt            = 38254 on boss each expected small large
"""

# What had a row of its own on the strip and no default rule until tracking
# version 8 (issue #423), each under the one id that is up whenever the buff
# is (the module's docstring)
MAJOR_BERSERK_RULE = "Major Berserk    = 61745 267420 on group"
MAJOR_VULNERABILITY_RULE = "Major Vulnerability = 106754 on boss"

# The words a saved rules text from before ``expected`` gets on these
# six, by name (app_config's upgrade to tracking version 3); Powerful
# Assault gets none since issue #48
DEFAULT_EXPECTED = {
    "major courage": "large", "major force": "large", "major slayer": "large",
    "lucent echoes": "large", "pearlescent ward": "large",
    "taunt": "small large",
}

# Two default lines a saved rules text is given at tracking version 6
# when it has no rule of the name (upgrade_rules_text): Major Breach
# (issue #243; pen_crit.DEBUFFS's ids, a test keeps them equal) and
# Elemental Catalyst (issue #53, which reached fresh installs alone)
MAJOR_BREACH_RULE = ("Major Breach  = 61743 117818 62775 40254 48946 62485 36980 53881 62787 120010"
                     " on boss expected small large")
CATALYST_RULE = "Elemental Catalyst = 142610 142652 142653 on boss"
ADDED_IN_6 = (MAJOR_BREACH_RULE, CATALYST_RULE)

# Major Brittle's id, the game's own for the debuff whoever gives it (issue
# #421), and the one source's id the default rule had before tracking version 7
MAJOR_BRITTLE_ID = "145977"
MAJOR_BRITTLE_ID_BEFORE_7 = "263825"

# The two default rules that measure how much of the group had the buff since
# tracking version 9 (issue #652), by name with the default's id
SHARE_OF_GROUP = {"major slayer": "93109", "powerful assault": "61771"}
BOSS_DEBUFFS_COMMENT = "# Boss debuffs; in a fight without a boss they measure the pack instead"

# The rules a fresh install starts with, in the order of their rows on the
# timeline (issue #423): the group buffs, then the taunt and the boss debuffs
# (the Off-Balance ids beyond the first six are the maintainer's list), each
# side in the order of what they add in trials by the buff paper's version 0.7
# (issues #335, #356), those it could not measure last. Crux is a commented-out
# example (issue #80: a row only an Arcanist logging the fight ever gets)
DEFAULT_RULES = (
    "# Tracked effects, one per line: Name = ability ids on <scope> [stacks | each | dots]\n"
    "# scope: self | group | pets | boss | enemies. Share these lines as text.\n"
    "# expected solo | small | large | all: shown in those group sizes even when absent.\n"
    "# A line that starts with $ is a HyperTools tracker export, pasted as is.\n"
    "# Each line is a row of the buff timeline, in this order. Delete what you do not want (Examples has them)\n"
    "Major Courage    = 109966 on group expected large\n"
    "Major Slayer     = 93109 on group each expected large\n"
    "Lucent Echoes    = 220015 on group expected large\n"
    "Major Force      = 61747 on group expected large\n"
    + MAJOR_BERSERK_RULE + "\n"
    "Powerful Assault = 61771 on group each\n"
    "Pearlescent Ward = 172621 on group expected large\n"
    + BOSS_DEBUFFS_COMMENT + "\n"
    "Taunt         = 38254 on boss each expected small large\n"
    + MAJOR_BREACH_RULE + "\n"
    + MAJOR_VULNERABILITY_RULE + "\n"
    "Alkosh        = 76667 on boss\n"
    "Touch of Z'en = 126597 on boss dots\n"
    "Major Brittle = " + MAJOR_BRITTLE_ID + " on boss\n"
    "Minor Brittle = 145975 on boss\n"
    "Off-Balance   = 45902 62988 39077 34733 20806 130139 130145 130129 125750 62968 25256 34737 23808 137257 45834 137312 131562 on boss\n"
    + CATALYST_RULE + "\n"
    "Morag Tong    = 34384 on boss\n"
    "# Your own Crux, for an Arcanist: take the # off to track it\n"
    "# Crux          = 184220 on self stacks\n"
)

# The default rules of the versions before 8 as the steps before that leave
# them, Elemental Catalyst aside: it was shipped last but one, and the step to
# version 6 put it after Major Breach. A saved text with these rules in this
# order and no comment but a shipped one was never edited, and is replaced by
# DEFAULT_RULES (_with_a_rule_for_every_row). Not to be kept up with the
# defaults: it is what was saved
DEFAULTS_BEFORE_8 = (
    "Major Courage = 109966 on group expected large",
    "Major Force = 61747 on group expected large",
    "Major Slayer = 93109 on group expected large",
    "Powerful Assault = 61771 on group",
    "Lucent Echoes = 220015 on group expected large",
    "Pearlescent Ward = 172621 on group expected large",
    "Taunt            = 38254 on boss each expected small large",
    "Major Breach  = 61743 117818 62775 40254 48946 62485 36980 53881 62787 120010 on boss expected small large",
    "Off-Balance   = 45902 62988 39077 34733 20806 130139 130145 130129 125750 62968 25256 34737 23808 137257 45834 137312 131562 on boss",
    "Touch of Z'en = 126597 on boss dots",
    "Morag Tong    = 34384 on boss",
    "Minor Brittle = 145975 on boss",
    "Major Brittle = 145977 on boss",
    "Alkosh        = 76667 on boss",
)
COMMENTS_BEFORE_8 = frozenset({
    BOSS_DEBUFFS_COMMENT,
    "# Tracked effects, one per line: Name = ability ids on <scope> [stacks]",
    "# Tracked effects, one per line: Name = ability ids on <scope> [stacks | each]",
    "# Tracked effects, one per line: Name = ability ids on <scope> [stacks | each | dots]",
    "# scope: self | group | pets | boss | enemies. Share these lines as text.",
    "# expected solo | small | large | all: shown in those group sizes even when absent.",
    "# A line that starts with $ is a HyperTools tracker export, pasted as is.",
    "# The uptime line's own items; delete what you do not want (Examples has them)",
    "# The group buffs and the taunt; delete what you do not want (Examples has them)",
    "# Your own Crux, for an Arcanist: take the # off to track it",
    "# Crux          = 184220 on self stacks",
})

# The example library Settings offers to paste from: (title, what it tells
# you, the rule line). The first eighteen are DEFAULT_RULES, in their order
# (Crux commented out there); the other ids were seen in the 2026 logs.
EXAMPLE_RULES = [
    ("Major Courage on the group",
     "Share of the fight Major Courage was on anyone in the group",
     "Major Courage = 109966 on group expected large"),
    ("Major Slayer on the group",
     "How much of the group had Major Slayer, moment by moment and on average over the fight",
     "Major Slayer = 93109 on group each expected large"),
    ("Lucent Echoes on the group",
     "Uptime of the Lucent Echoes set's buff on anyone in the group",
     "Lucent Echoes = 220015 on group expected large"),
    ("Major Force on the group",
     "Share of the fight Major Force was on anyone in the group",
     "Major Force = 61747 on group expected large"),
    ("Major Berserk on the group",
     "Share of the fight Major Berserk was on anyone in the group, werewolf form's own included",
     " ".join(MAJOR_BERSERK_RULE.split())),
    ("Powerful Assault on the group",
     ("How much of the group had the Powerful Assault set's buff, moment by moment and on average "
      "over the fight"),
     "Powerful Assault = 61771 on group each"),
    ("Pearlescent Ward on the group",
     "Uptime of the Pearlescent Ward set's buff on anyone in the group",
     "Pearlescent Ward = 172621 on group expected large"),
    ("Taunt on the boss",
     "How much of the time the group was hitting each boss it had a taunt on it, "
     "the longer-hit bosses counting for more; the pack's mobs when there is no boss",
     "Taunt = 38254 on boss each expected small large"),
    ("Major Breach on the boss",
     ("How much of the time the group was hitting the boss it had Major Breach, from any skill "
      "or set that applies it; in a group of two or more, a 0% row in red when nobody applied it"),
     " ".join(MAJOR_BREACH_RULE.split())),
    ("Major Vulnerability on the boss",
     ("How much of the time the group was hitting the boss it had Major Vulnerability, from any "
      "skill or set that applies it"),
     MAJOR_VULNERABILITY_RULE),
    ("Roar of Alkosh on the boss",
     "Uptime of the Roar of Alkosh set's debuff",
     "Alkosh = 76667 on boss"),
    ("Touch of Z'en stacks on the boss",
     "Mean and peak stacks of Z'en's Redress's debuff while it was up: the wearer's "
     "damage-over-time effects on the boss, at most five, counted as Combat Metrics does",
     "Touch of Z'en = 126597 on boss dots"),
    ("Major Brittle on the boss",
     "Uptime of Major Brittle (critical damage taken up), from any skill or set that applies it",
     "Major Brittle = " + MAJOR_BRITTLE_ID + " on boss"),
    ("Minor Brittle on the boss",
     "Uptime of Minor Brittle (critical damage taken up)",
     "Minor Brittle = 145975 on boss"),
    ("Off-Balance on the boss",
     "How much of the time the group was hitting the boss it was off balance, under any of the "
     "skills that cause it",
     "Off-Balance = 45902 62988 39077 34733 20806 130139 130145 130129 125750 62968 25256 34737 23808 137257 45834 137312 131562 on boss"),
    ("Elemental Catalyst on the boss",
     ("Uptime of any of the set's three weaknesses, Flame, Frost and Shock "
      "(critical damage taken up 5% each)"),
     "Elemental Catalyst = 142610 142652 142653 on boss"),
    ("The Morag Tong on the boss",
     "Uptime of the Morag Tong set's debuff",
     "Morag Tong = 34384 on boss"),
    ("Crux on yourself",
     "Mean and peak Crux an Arcanist held (the player writing the log)",
     "Crux = 184220 on self stacks"),
    ("Minor Breach on the boss",
     "How much of the time the group was hitting the boss it had Minor Breach, from any skill or "
     "set that applies it",
     "Minor Breach = 61742 190180 148803 185910 230694 146908 120019 on boss"),
    ("Off-Balance immunity on the boss",
     "How much of the time the group was hitting the boss it could not be put off balance",
     "OB immunity = 134599 on boss"),
    ("Minor Vulnerability on the boss",
     "Uptime under the ids the game uses for it",
     "Minor Vulnerability = 79717 68359 228115 228118 183271 on boss"),
    ("Arms of Relequen stacks on the boss",
     "Mean and peak stacks of the set's debuff",
     "Relequen = 107203 on boss stacks"),
    ("Hemorrhaging stacks on enemies",
     "Mean and peak stacks of the bleed status effect on any hostile",
     "Hemorrhaging = 148801 on enemies stacks"),
    ("Major Berserk on yourself",
     "Uptime of your own Major Berserk, from any source",
     "My Major Berserk = 61745 267420 on self"),
    ("Minor Berserk on the group",
     "Uptime on any group member",
     "Minor Berserk = 61744 on group"),
    ("Minor Courage on the group",
     "Uptime on any group member",
     "Minor Courage = 147417 on group"),
    ("Major Protection on the group",
     "Uptime on any group member, a Bull Netch's included",
     "Major Protection = 61722 on group"),
    ("Major Courage on each player",
     "How much of the group had Major Courage, moment by moment and on average over the fight",
     "Courage each = 109966 on group each"),
]

MERGE_GAP_MS = 50  # an effect refreshed within this is one span


@dataclass(frozen=True)
class Rule:
    name: str
    ids: FrozenSet[str]
    scope: str = "group"
    kind: str = "uptime"
    expected: FrozenSet[str] = frozenset()  # group sizes it shows in when absent


def group_size_class(players: int) -> Optional[str]:
    """'solo' for one player, 'small' for two to four, 'large' for five or
    more; None when no player is known (every item is then shown)."""
    if players <= 0:
        return None
    if players == 1:
        return "solo"
    return "small" if players <= 4 else "large"


def parse_rules(text: str) -> Tuple[List[Rule], List[str]]:
    """The rules in *text* and the lines it could not read, each error
    naming its line number. A bad line never stops the others."""
    rules: List[Rule] = []
    errors: List[str] = []
    for number, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("$"):
            try:
                rules.extend(hypertools_rules(line))
            except ValueError as exc:
                errors.append(f"line {number}: {exc}")
            continue
        rule, error = _parse_line(line)
        if rule is not None:
            rules.append(rule)
        else:
            errors.append(f"line {number}: {error}")
    return rules, errors


def _parse_options(tokens: List[str], scope: str, kind: str):
    """(ids, scope, kind, expected sizes) from the tokens after a rule's
    name, or raise. ``expected`` takes the size words after it and stops at
    the first other word; ``expected`` alone, or ``all``, is every size."""
    ids: List[str] = []
    expected: set = set()
    kind_given = None
    i = 0
    while i < len(tokens):
        token = tokens[i]
        low = token.lower()
        if low.isdigit():
            ids.append(low)
        elif low == "on":
            if i + 1 >= len(tokens) or tokens[i + 1].lower() not in SCOPES:
                raise ValueError("'on' needs one of " + ", ".join(SCOPES))
            scope = tokens[i + 1].lower()
            i += 1
        elif low in SCOPES:
            scope = low
        elif low in KINDS:
            if kind_given is not None and kind_given != low:
                raise ValueError(f"'{kind_given}' and '{low}' are two measurements; a rule takes one")
            kind = kind_given = low
        elif low == "expected":
            sizes = []
            while i + 1 < len(tokens) and tokens[i + 1].lower() in SIZES + ("all",):
                sizes.append(tokens[i + 1].lower())
                i += 1
            expected |= set(SIZES) if not sizes or "all" in sizes else set(sizes)
        elif low in SIZES + ("all",):
            raise ValueError(f"'{token}' belongs after 'expected': write 'expected {low}'")
        else:
            raise ValueError(f"'{token}' is not an ability id, 'on <scope>', 'stacks', "
                             "'each', 'dots', 'uptime' or 'expected <sizes>'")
        i += 1
    return ids, scope, kind, frozenset(expected)


def rule_name(line: str) -> str:
    """The name a rule line gives, lower-cased, for telling rules apart."""
    return line.split("=", 1)[0].strip().lower()


def lines_to_add(lines: List[str], text: str) -> List[str]:
    """Of the rule *lines*, those whose name *text* does not already have:
    what the example picker adds, and what an older config is given of
    the uptime line's items (see app_config)."""
    have = {rule.name.lower() for rule in parse_rules(text)[0]}
    return [line for line in lines if rule_name(line) not in have]


def _parse_line(line: str):
    name, sep, rest = line.partition("=")
    name = name.strip()
    if not sep or not name:
        return None, "expected: Name = ability ids on <scope> [stacks | each | dots]"
    tokens = rest.replace(",", " ").split()
    try:
        ids, scope, kind, expected = _parse_options(tokens, "group", "uptime")
    except ValueError as exc:
        return None, str(exc)
    if not ids:
        return None, "no ability id (a number) after '='"
    return Rule(name, frozenset(ids), scope, kind, expected), None


def upgrade_rules_text(text: str, version: int) -> str:
    """A rules text saved at tracking *version* (0 when the file has none),
    brought up to date once (app_config). Before version 3: each line
    naming one of the default group-buff and taunt rules that has no
    ``expected`` of its own gets the default's words appended, and a
    ``Touch of Z'en = 126597 ... stacks`` line, whose stack count the log
    never carries (issue #27), measures ``dots`` instead. Before version 4:
    a Powerful Assault line reading ``expected large``, the words version 3
    put on every such line, loses them again (issue #48); a line with other
    sizes, ``expected all`` say, is the user's own and is kept. Before
    version 5: the default Crux line, ``Crux = 184220 on self stacks``
    exactly as shipped (any spacing), is commented out as the default text
    now has it (issue #80); a Crux line with other ids, a scope, measure or
    ``expected`` of its own is the user's and is kept. Before version 6: a
    text with at least one rule is given each line of ADDED_IN_6 (Major
    Breach, issue #243, and Elemental Catalyst, issue #53) whose name no
    line of it gives, a commented-out line or one that does not parse
    included, right after the default
    text's boss-debuff comment when it has that line and at its end
    otherwise; a text with no rule tracks nothing on purpose and gets none.
    Before version 7: a Major Brittle line whose one id is 263825, the
    default's until then, follows the debuff's own id instead
    (MAJOR_BRITTLE_ID, issue #421), its scope, measure and ``expected``
    kept, a commented-out one included; one with any other id is the
    user's own. Before version 8 (issue #423): a text nobody edited is
    replaced by DEFAULT_RULES, for its rows would keep the old order for
    good; any other keeps its order and is given MAJOR_BERSERK_RULE and
    MAJOR_VULNERABILITY_RULE, the rows that were built in until then, by the
    rules version 6's lines are added by (_with_a_rule_for_every_row), once
    the examples' old Major Berserk on yourself, as shipped, has been named
    My Major Berserk as today's example is (_old_berserk_example_renamed).
    Before version 9 (issue #652): a line of SHARE_OF_GROUP, on the default's
    id and the group and with no measure named, is given ``each``
    (_by_share_of_group), a commented-out one included.
    The line's own spelling, ids and spacing are kept; any other line is
    left exactly as written, so the upgrade is safe to repeat."""
    out = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if line and not line.startswith(("#", "$")):
            rule, _error = _parse_line(line)
            if rule is not None:
                name = rule.name.lower()
                if version < 3:
                    if name in DEFAULT_EXPECTED and not rule.expected:
                        raw = raw.rstrip() + " expected " + DEFAULT_EXPECTED[name]
                    elif name == "touch of z'en" and rule.kind == "stacks" and rule.ids == {"126597"}:
                        raw = re.sub(r"\bstacks\b", "dots", raw, flags=re.IGNORECASE)
                if version < 4 and name == "powerful assault" and rule.expected == {"large"}:
                    raw = re.sub(r"\s+expected\s+large\b", "", raw, count=1, flags=re.IGNORECASE)
                if version < 5 and rule == Rule("Crux", frozenset({"184220"}), "self", "stacks"):
                    raw = "# " + raw
        if version < 7:
            raw = _major_brittle_by_its_own_id(raw)
        out.append(raw)
    if version < 6:
        out = _with_defaults_added_in_6(out)
    if version < 8:
        out = _with_a_rule_for_every_row([_old_berserk_example_renamed(raw) for raw in out])
    if version < 9:
        out = [_by_share_of_group(raw) for raw in out]
    return "\n".join(out) + ("\n" if (text or "").endswith("\n") else "")


# The examples' "Major Berserk on yourself" before version 8, in the two
# spellings it shipped in, under the name the group's rule now has
OLD_BERSERK_EXAMPLES = (
    Rule("Major Berserk", frozenset({"61745", "263306", "36973", "62195"}), "self", "uptime"),
    Rule("Major Berserk", frozenset({"61745", "263306", "36973", "62195", "267420"}), "self", "uptime"))


def _old_berserk_example_renamed(raw: str) -> str:
    """A rules text's line *raw*, switched off with a # or not, named "My
    Major Berserk", as today's example is, where it is one of
    OLD_BERSERK_EXAMPLES exactly as shipped (any spacing). Under its old name
    it would keep MAJOR_BERSERK_RULE out, and with it the group's row the
    strip drew until version 8, and the example picker would not offer that
    rule either, for it goes by name (review of PR #485)."""
    rule, _error = _parse_line(raw.strip().lstrip("#").strip())
    if rule not in OLD_BERSERK_EXAMPLES:
        return raw
    return re.sub(r"\bMajor Berserk\b", "My Major Berserk", raw, count=1, flags=re.IGNORECASE)


def _major_brittle_by_its_own_id(raw: str) -> str:
    """A rules text's line *raw*, switched off with a # or not, with
    MAJOR_BRITTLE_ID in place of the default's former id where it is a Major
    Brittle rule on that id alone (upgrade_rules_text)."""
    rule, _error = _parse_line(raw.strip().lstrip("#").strip())
    if rule is None or rule.name.lower() != "major brittle" or rule.ids != {MAJOR_BRITTLE_ID_BEFORE_7}:
        return raw
    return re.sub(rf"\b{MAJOR_BRITTLE_ID_BEFORE_7}\b", MAJOR_BRITTLE_ID, raw)


def _names_a_measure(line: str) -> bool:
    """Whether the rule *line* says its measure, ``uptime`` too, which is
    what one without a word for it has."""
    return bool(set(line.split("=", 1)[1].replace(",", " ").lower().split()) & set(KINDS))


def _by_share_of_group(raw: str) -> str:
    """A rules text's line *raw*, switched off with a # or not, measuring
    ``each`` where it is one of SHARE_OF_GROUP on the default's id and the
    group, whatever it is expected in. One that names a measure, ``uptime``
    too, has the one its owner chose."""
    line = raw.strip().lstrip("#").strip()
    rule, _error = _parse_line(line)
    if (rule is None or rule.scope != "group" or rule.ids != {SHARE_OF_GROUP.get(rule.name.lower())}
            or _names_a_measure(line)):
        return raw
    with_each, found = re.subn(r"(=.*?\bgroup\b)", r"\1 each", raw, count=1, flags=re.IGNORECASE)
    return with_each if found else raw.rstrip() + " each"


def _names_given(lines: List[str]) -> Optional[set]:
    """The names the rules of *lines* have, lower-cased, or None when no line
    is a rule. A rule the user switched off, or wrote in a way that does not
    parse, is still theirs: it counts by the name before its '='."""
    live = parse_rules("\n".join(lines))[0]
    if not live:
        return None
    have = {rule.name.lower() for rule in live}
    for raw in lines:
        line = raw.strip().lstrip("#").strip()
        if "=" in line and not line.startswith("$"):
            have.add(rule_name(line))
    return have


def _with_defaults_added_in_6(lines: List[str]) -> List[str]:
    """*lines* with the ADDED_IN_6 rules they lack (upgrade_rules_text)."""
    have = _names_given(lines)
    missing = [line for line in ADDED_IN_6 if have is not None and rule_name(line) not in have]
    if not missing:
        return lines
    at = next((index + 1 for index, raw in enumerate(lines)
               if raw.strip() == BOSS_DEBUFFS_COMMENT), len(lines))
    return lines[:at] + missing + lines[at:]


def _with_a_rule_for_every_row(lines: List[str]) -> List[str]:
    """*lines* brought to version 8 (upgrade_rules_text): DEFAULT_RULES for a
    text nobody edited (a measure named on a line of SHARE_OF_GROUP is an
    edit, for version 9 goes by it), and otherwise the two rules it may lack, Major
    Berserk's after the last rule on the group and Major Vulnerability's
    after Major Breach's, or at the end."""
    have = _names_given(lines)
    if have is None:
        return lines
    rules = parse_rules("\n".join(lines))[0]
    catalyst = _parse_line(CATALYST_RULE)[0]
    if (catalyst in rules and [rule for rule in rules if rule != catalyst]
            == [_parse_line(line)[0] for line in DEFAULTS_BEFORE_8]
            and not any(rule.name.lower() in SHARE_OF_GROUP and _names_a_measure(raw)
                        for raw in lines for rule in parse_rules(raw)[0])
            and all(raw.strip() in COMMENTS_BEFORE_8 for raw in lines if raw.strip().startswith("#"))):
        return DEFAULT_RULES.splitlines()
    out = list(lines)
    for line, after in ((MAJOR_BERSERK_RULE, lambda rule: rule.scope == "group"),
                        (MAJOR_VULNERABILITY_RULE, lambda rule: rule.name.lower() == "major breach")):
        if rule_name(line) not in have:
            at = [index + 1 for index, raw in enumerate(out)
                  for rule in parse_rules(raw)[0] if after(rule)] or [len(out)]
            out.insert(at[-1], line)
    return out


# ---- HyperTools export strings ----

_HT_TARGETS = {"yourself": "self", "group": "group", "group member": "group",
               "boss": "boss", "current target": "boss"}


def decode_hypertools(text: str):
    """The table a HyperTools export string encodes. The addon writes a
    scalar as ``$N12&``, ``$Btrue&`` or ``$Stext&`` and a table as
    ``$<key><value>...&`` with keys and values written the same way."""
    value, end = _ht_value(text, 0)
    if end < len(text) and text[end:].strip():
        raise ValueError("text after the end of the HyperTools string")
    return value


def _ht_value(s: str, i: int):
    if i >= len(s) or s[i] != "$":
        raise ValueError("not a HyperTools export string")
    j = i + 1
    if j >= len(s):
        raise ValueError("unfinished HyperTools string")
    if s[j] in "NBS" and (j + 1 >= len(s) or s[j + 1] not in "$&"):
        end = s.find("&", j)
        if end < 0:
            raise ValueError("unfinished HyperTools string")
        kind, body = s[j], s[j + 1:end]
        if kind == "N":
            number = float(body)
            return (int(number) if number.is_integer() else number), end + 1
        if kind == "B":
            return body == "true", end + 1
        return body, end + 1
    items = []
    while j < len(s) and s[j] != "&":
        item, j = _ht_value(s, j)
        items.append(item)
    if j >= len(s):
        raise ValueError("unfinished HyperTools string")
    if len(items) % 2:
        raise ValueError("a HyperTools table with a key and no value")
    return dict(zip(items[0::2], items[1::2])), j + 1


def _ht_ids(tracker: dict) -> List[str]:
    ids: List[str] = []
    for value in (tracker.get("IDs") or {}).values():
        if isinstance(value, (int, float)):
            ids.append(str(int(value)))
    for event in (tracker.get("events") or {}).values():
        if isinstance(event, dict):
            for value in ((event.get("arguments") or {}).get("Ids") or {}).values():
                if isinstance(value, (int, float)):
                    ids.append(str(int(value)))
    return ids


def hypertools_rules(line: str) -> List[Rule]:
    """The rules a HyperTools export line gives: one per tracker that names
    ability ids, groups walked into. Words after the string (``stacks``,
    ``on boss``) apply to all of them."""
    end = line.rfind("&") + 1
    if end <= 0:
        raise ValueError("not a HyperTools export string")
    table = decode_hypertools(line[:end])
    tokens = line[end:].replace(",", " ").split()
    _ids, scope_override, kind_override, expected = _parse_options(tokens, "", "")
    if _ids:
        raise ValueError("ability ids belong in a rule of their own, not after a HyperTools string")
    rules: List[Rule] = []

    def walk(tracker, inherited_scope):
        if not isinstance(tracker, dict):
            return
        target = str(tracker.get("target") or "").lower()
        scope = _HT_TARGETS.get(target, inherited_scope)
        ids = _ht_ids(tracker)
        if ids:
            name = str(tracker.get("name") or "HyperTools tracker")
            kind = "stacks" if _ht_shows_stacks(tracker) else "uptime"
            rules.append(Rule(name, frozenset(ids), scope_override or scope,
                              kind_override or kind, expected))
        for child in (tracker.get("children") or {}).values():
            walk(child, scope)

    walk(table, "group")
    if not rules:
        raise ValueError("the HyperTools string names no ability ids")
    return rules


def _ht_shows_stacks(tracker: dict) -> bool:
    stacks = tracker.get("stacks")
    return isinstance(stacks, dict) and bool(stacks.get("show"))


# ---- a buff's shared id and its sources' ----

# The id the game writes a named buff under whoever gives it -> the ids its
# sources (a set's proc, a skill) write beside it, as seen in the logs.
# Only these end a shared copy (SharedEnds). 263418 is Ink-Scribe's Verve,
# an Arcanist's Class Mastery; 267420 werewolf form; 120013, 120015 and
# 177886 are the Trial dummy's own
SOURCE_IDS: Dict[str, FrozenSet[str]] = {
    "109966": frozenset({"66902", "109994", "120015", "137295", "172867"}),  # Major Courage
    "61747": frozenset({"40225", "85154", "120013", "154830", "176849",  # Major Force
                        "260689", "263418"}),
    "93109": frozenset({"93120", "93442", "121871", "135923", "177886"}),  # Major Slayer
    "61745": frozenset({"36973", "62195", "150757", "172866", "188408",  # Major Berserk
                        "219674", "263306", "267420"}),
}
SHARED_ID: Dict[str, str] = {source: shared for shared, sources in SOURCE_IDS.items()
                             for source in sources}

# The lines of one cast's start, or of its end, come within this
SAME_MOMENT_MS = 50


class SharedEnds:
    """The ends a source's FADED gives to its caster's copy under the
    buff's shared id, whose own FADED can be missing (the module's
    docstring, issue #359). The trackers keep their copies in their own
    ways; each is a list that begins with the copy's start and ends with
    when it was last refreshed and whether it is firm, as for copy_change,
    under a key whose second part is the unit.

    Such an end stands until the shared id next speaks for that caster. A
    GAINED says that the buff was down. An UPDATED or a FADED says that it
    was up all along: the copy is put back, and the line does to it, and to
    other casters' copies, what it always does. But a new cast is written
    UPDATED too while another caster's copy is up, so a late one there says
    no more than that the buff is up from that line on."""

    def __init__(self):
        # unit -> {(key of the copies, caster): (end ms, the copy that ended)}
        self._given: Dict[str, Dict[tuple, tuple]] = {}
        # unit -> {(source's id, caster): the cast their last line of it named}
        self._casts: Dict[str, Dict[tuple, int]] = {}

    def clear(self) -> None:
        self._given.clear()
        self._casts.clear()

    def of_earlier_cast(self, effect_type: str, ability_id: str, caster: str,
                        unit_id: str, cast_id: Optional[str]) -> bool:
        """A line under a source's id: whether it is the FADED of a cast
        before its caster's present one, which ends nothing. *cast_id* is
        the line's castTrackId, the same on every line of a cast."""
        try:
            cast = int(cast_id or 0)
        except ValueError:
            cast = 0
        casts = self._casts.setdefault(unit_id, {})
        if effect_type != "FADED":
            casts[ability_id, caster] = cast
            return False
        return 0 < cast < casts.get((ability_id, caster), 0)

    def source_faded(self, key: tuple, copies: Dict[str, list], caster: str,
                     timestamp_ms: int) -> Optional[list]:
        """A source of *caster*'s faded: their copy, taken out of *copies*
        because it ends here, or None when there is none, or when the shared
        id was refreshed at this moment: something else holds the buff."""
        copy = copies.get(caster)
        if copy is None or timestamp_ms - copy[-2] <= SAME_MOMENT_MS:
            return None
        self._given.setdefault(key[1], {})[key, caster] = (timestamp_ms, copy)
        return copies.pop(caster)

    def goes_on(self, key: tuple, copies: Dict[str, list], effect_type: str,
                caster: str, timestamp_ms: int) -> bool:
        """A line of the shared id, before it is read: whether it says that
        the copy source_faded ended was still up. That copy is then back in
        *copies*, open from where it ended, or from this line if it may be
        another cast's."""
        given = self._given.get(key[1], {}).pop((key, caster), None)
        if given is None or effect_type == "GAINED":
            return False
        end_ms, copy = given
        recast = (copies and effect_type == "UPDATED"
                  and timestamp_ms - end_ms > SAME_MOMENT_MS)
        copy[0] = timestamp_ms if recast else end_ms
        copies[caster] = copy
        return not recast

    def player_died(self, unit_id: str) -> None:
        """A copy put back after a death is loose, as one that stood through
        it is (EffectTracker.player_died)."""
        for _end_ms, copy in self._given.get(unit_id, {}).values():
            copy[-1] = False

    def forget_unit(self, unit_id: str) -> None:
        self._given.pop(unit_id, None)
        self._casts.pop(unit_id, None)

    def zone_changed(self, is_player: Callable[[list], bool]) -> None:
        """Unit ids are handed out afresh to all but players: the ends of
        copies that *is_player* says were on one are kept."""
        self._casts.clear()
        for unit_id, given in list(self._given.items()):
            if not all(is_player(copy) for _end_ms, copy in given.values()):
                del self._given[unit_id]


# ---- the tracker ----

def extract_effect_fields(fields: List[str]) -> Optional[tuple]:
    """(effect_type, ability_id, source_id, target_id) from EFFECT_CHANGED
    entry fields, or None if the shape is unexpected.

    Layout (after line offset + event type): [0] changeType, [3] abilityId,
    [4] first field of the 10-field source unit state, [14] '*' (self-target)
    or the first field of the target unit state.
    """
    if len(fields) < 5:
        return None
    effect_type = fields[0]
    ability_id = str(fields[3])
    source_id = str(fields[4])
    target_id = source_id
    if len(fields) > 14 and fields[14] != "*":
        target_id = str(fields[14])
    return effect_type, ability_id, source_id, target_id


# A copy unrefreshed for this many times the longest its id has lasted has
# run out, its FADED missed (copy_change)
STALE_FACTOR = 2


def copy_change(copies: Dict[str, list], effect_type: str, source_id: str,
                timestamp_ms: int = 0, longest: Optional[Dict[str, int]] = None,
                ability_id: str = "") -> Tuple[List[str], Optional[str]]:
    """What an EFFECT_CHANGED line does to the copies of one effect on one
    unit (issue #336). *copies* maps each caster to the open span of their
    copy, whose last two items are when its caster last applied or
    refreshed it and whether it is firm; "" is a caster not known. Returns
    the casters whose copies end at this line, and what the line's own
    caster gets: None, "refresh" (their copy stands), or a new copy,
    "firm" or "loose".

    A copy is firm when its caster's GAINED opened or refreshed it, and
    loose when the log is less sure of it: an UPDATED opened it with no
    GAINED seen, it was seeded, its caster is not known, or it stood on a
    player through their death (player_died).

    - GAINED: the caster's copy is refreshed, or a firm one opens for
      them; a copy whose caster is not known gives way to it.
    - UPDATED: the caster's copy is refreshed; with none, a loose one
      opens for them only if no other caster's copy stands. Otherwise the
      line is passed over.
    - FADED: the caster's copy ends, and with it every loose copy and
      every copy its caster has not applied or refreshed for more than
      STALE_FACTOR times the longest a copy of the id has lasted, from its
      caster's last GAINED or UPDATED to its own FADED (this one's
      included). *longest* keeps that per *ability_id*, and this line adds
      to it. Such a copy has run out, its FADED missed (the module's
      docstring has the measurements). A FADED naming a caster with no
      copy (caster 0, or a copy from before the log) ends every copy, as
      any FADED did before the copies were kept apart."""
    own = copies.get(source_id)
    if effect_type == "FADED":
        if own is None:
            return list(copies), None
        stale_ms = 0
        if longest is not None:
            lasted = max(longest.get(ability_id, 0), timestamp_ms - own[-2])
            longest[ability_id] = lasted
            stale_ms = STALE_FACTOR * lasted
        return [caster for caster, span in copies.items()
                if caster == source_id or not span[-1]
                or (stale_ms and timestamp_ms - span[-2] > stale_ms)], None
    if effect_type not in ("GAINED", "UPDATED"):
        return [], None
    if own is not None:
        return [], "refresh"
    unknown = [caster for caster in copies if caster == ""]
    if effect_type == "GAINED":
        return unknown, ("firm" if source_id else "loose")
    if len(unknown) == len(copies):
        return unknown, "loose"
    return [], None


class Copy(NamedTuple):
    """One caster's copy of an effect on one unit (EffectTracker.copies_in),
    in log milliseconds."""
    index: int  # the rule's
    start: int
    end: Optional[int]  # None while it is up
    target: str
    kind: str
    source: str  # the caster, "" when not known
    applied: int  # when its caster last applied or refreshed it
    cast: str  # the castTrackId of the line that did


class EffectTracker:
    """Open and closed spans of each rule's effect on each unit in scope,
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
    they belong to has been published."""

    def __init__(self, rules: List[Rule]):
        self.rules = list(rules)
        self._by_id: Dict[str, List[int]] = {}
        for index, rule in enumerate(self.rules):
            for ability_id in rule.ids:
                self._by_id.setdefault(ability_id, []).append(index)
        # (rule index, target id, ability id) -> {source_id: [start_ms,
        # stacks, kind, cast, seen_ms, firm]}, a copy per caster
        # (copy_change); cast is the castTrackId of the line that last
        # applied it, at seen_ms
        self._open: Dict[tuple, Dict[str, list]] = {}
        self._shared_ends = SharedEnds()
        # ability id -> the longest a copy of it has lasted (copy_change)
        self._longest: Dict[str, int] = {}
        # rule index -> [[start_ms, end_ms, stacks, target_id, kind,
        # source_id, seen_ms, cast], ...]
        self._closed: Dict[int, List[list]] = {}
        # unit id -> log ms it died or was removed (forget_unit)
        self._gone: Dict[str, int] = {}
        # For a ``dots`` rule (Touch of Z'en): every effect a caster has on
        # a hostile, (source, target, ability id) -> start ms while open and
        # (source, target) -> [[start, end, ability id], ...] once closed,
        # and the ability ids seen ticking as damage over time (dot_tick)
        self._counts_dots = any(rule.kind == "dots" for rule in self.rules)
        self._effects_open: Dict[tuple, int] = {}
        self._effects: Dict[tuple, List[list]] = {}
        self._dot_ids: set = set()

    def __bool__(self):
        return bool(self.rules)

    def reset(self) -> None:
        self._open.clear()
        self._shared_ends.clear()
        self._longest.clear()
        self._closed.clear()
        self._gone.clear()
        self._effects_open.clear()
        self._effects.clear()
        self._dot_ids.clear()

    def dot_tick(self, ability_id: str) -> None:
        """A DOT_TICK or DOT_TICK_CRITICAL hit under *ability_id*: that
        effect is damage over time. The log has no ability type, which is
        what Combat Metrics counts Z'en's stacks by (ABILITY_TYPE_DAMAGE);
        an effect that ticks as damage is the closest the log comes."""
        if self._counts_dots:
            self._dot_ids.add(str(ability_id))

    def _record_effect(self, effect_type: str, ability_id: str, source_id: str,
                       target_id: str, timestamp_ms: int) -> None:
        """Any effect a caster has on a hostile, for a ``dots`` rule."""
        key = (source_id, target_id, ability_id)
        if effect_type == "GAINED":
            self._effects_open.setdefault(key, timestamp_ms)
        elif effect_type == "FADED" and key in self._effects_open:
            start = self._effects_open.pop(key)
            if timestamp_ms > start:
                self._effects.setdefault((source_id, target_id), []).append(
                    [start, timestamp_ms, ability_id])

    def _close_effects(self, timestamp_ms: int, unit_id: Optional[str] = None) -> None:
        """End the open caster effects on *unit_id* (every hostile when None)."""
        for key in [k for k in self._effects_open if unit_id is None or k[1] == unit_id]:
            start = self._effects_open.pop(key)
            if timestamp_ms > start:
                self._effects.setdefault((key[0], key[1]), []).append([start, timestamp_ms, key[2]])

    def record(self, effect_type: str, ability_id: str, target_id: str,
               stack_count, timestamp_ms: int, target_kind: Optional[str],
               source_id: str = "", cast_id: Optional[str] = None) -> None:
        """An EFFECT_CHANGED line. *target_kind* is what the engine knows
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
        (_record_effect)."""
        target_id = str(target_id)
        ability_id = str(ability_id)
        source_id = str(source_id or "")
        if self._counts_dots and source_id and target_kind in HOSTILE_KINDS:
            self._record_effect(effect_type, ability_id, source_id, target_id, timestamp_ms)
        if ability_id in SHARED_ID and target_kind is not None:
            if self._shared_ends.of_earlier_cast(effect_type, ability_id, source_id, target_id,
                                                 cast_id):
                return
            if effect_type == "FADED":
                self._source_faded(SHARED_ID[ability_id], source_id, target_id, timestamp_ms)
        indexes = self._by_id.get(ability_id)
        if not indexes or target_kind is None:
            return
        shared = ability_id in SOURCE_IDS
        try:
            stacks = max(1, int(stack_count))
        except (TypeError, ValueError):
            stacks = 1
        for index in indexes:
            rule = self.rules[index]
            if target_kind not in _SCOPE_KINDS[rule.scope]:
                continue
            key = (index, target_id, ability_id)
            copies = self._open.get(key, {})
            if shared and self._shared_ends.goes_on(key, copies, effect_type, source_id,
                                                    timestamp_ms):
                self._reopen(index, copies[source_id], target_id, source_id)
            if effect_type == "FADED" and not copies:
                continue
            if rule.kind == "dots":
                ending = ([source_id] if effect_type == "FADED" and source_id in copies
                          else [])
                opening = (None if effect_type not in ("GAINED", "UPDATED")
                           else "refresh" if source_id in copies else "firm")
            else:
                ending, opening = copy_change(copies, effect_type, source_id, timestamp_ms,
                                              self._longest, ability_id)
            for caster in ending:
                start, held, kind, cast, seen, _firm = copies.pop(caster)
                self._close(index, start, timestamp_ms, held, target_id, kind, caster, seen, cast)
            if opening == "refresh":
                copy = copies[source_id]
                if copy[1] != stacks:
                    # A stack change ends one span and starts the next
                    self._close(index, copy[0], timestamp_ms, copy[1], target_id,
                                copy[2], source_id, copy[4], copy[3])
                    copy[0], copy[1], copy[2] = timestamp_ms, stacks, target_kind
                copy[3], copy[4] = cast_id or "", timestamp_ms
                if effect_type == "GAINED" and source_id:
                    copy[5] = True
            elif opening is not None:
                copies[source_id] = [timestamp_ms, stacks, target_kind, cast_id or "",
                                     timestamp_ms, opening == "firm"]
            if copies:
                self._open[key] = copies
            else:
                self._open.pop(key, None)

    def _source_faded(self, shared_id: str, source_id: str, target_id: str,
                      timestamp_ms: int) -> None:
        """A source of the buff *shared_id* faded: its caster's copy under
        that id ends with it, in every rule that has the id (SharedEnds)."""
        for index in self._by_id.get(shared_id, ()):
            key = (index, target_id, shared_id)
            copies = self._open.get(key, {})
            copy = self._shared_ends.source_faded(key, copies, source_id, timestamp_ms)
            if copy is not None:
                start, stacks, kind, cast, seen, _firm = copy
                self._close(index, start, timestamp_ms, stacks, target_id, kind, source_id, seen, cast)
                if not copies:
                    del self._open[key]

    def _reopen(self, index: int, copy: list, target_id: str, source_id: str) -> None:
        """A copy its source had ended is back (SharedEnds.goes_on): the
        span closed then is open again from its own start, so one cast
        stays one span."""
        spans = self._closed.get(index, [])
        for at in range(len(spans) - 1, -1, -1):
            start, end, _stacks, target, _kind, source, _seen, _cast = spans[at]
            if (end, target, source) == (copy[0], target_id, source_id):
                copy[0] = start
                del spans[at]
                return
            if end < copy[0]:
                return

    def forget_unit(self, unit_id: str, timestamp_ms: int) -> None:
        """The unit died or was removed at *timestamp_ms*: its open spans
        end here, every caster's, and an ``each`` rule measures it to this
        moment. The engine calls it for a hostile's death and any unit's
        removal; a player's death is player_died."""
        unit_id = str(unit_id)
        for key in [key for key in self._open if key[1] == unit_id]:
            for caster, (start, stacks, kind, cast, seen, _firm) in self._open.pop(key).items():
                self._close(key[0], start, timestamp_ms, stacks, unit_id, kind, caster, seen, cast)
        self._close_effects(timestamp_ms, unit_id)
        self._shared_ends.forget_unit(unit_id)
        self._gone.setdefault(unit_id, timestamp_ms)

    def player_died(self, unit_id: str) -> None:
        """A player died. The copies on them stay open but turn loose, so
        any caster's FADED of the effect on them ends it, as before the
        copies were kept apart: the game writes most of a dying player's
        FADED lines at the death, and keeps some effects through it (food,
        a mythic's buff), so a death is no place to end them all."""
        unit_id = str(unit_id)
        for key, copies in self._open.items():
            if key[1] == unit_id:
                for copy in copies.values():
                    copy[-1] = False
        self._shared_ends.player_died(unit_id)

    def zone_changed(self, timestamp_ms: int) -> None:
        """A new zone hands unit ids out afresh: open spans on hostiles and
        pets end here. A player's buffs carry over, and so do their spans."""
        for key in list(self._open):
            copies = self._open[key]
            for caster in [caster for caster, copy in copies.items()
                           if copy[2] not in PLAYER_KINDS]:
                start, stacks, kind, cast, seen, _firm = copies.pop(caster)
                self._close(key[0], start, timestamp_ms, stacks, key[1], kind, caster, seen, cast)
            if not copies:
                del self._open[key]
        self._close_effects(timestamp_ms)
        self._shared_ends.zone_changed(lambda copy: copy[2] in PLAYER_KINDS)
        self._gone.clear()

    def _close(self, index: int, start: int, end: int, stacks: int,
               target_id: str, kind: str, source_id: str, seen: int, cast: str) -> None:
        if end <= start:
            return
        spans = self._closed.setdefault(index, [])
        if spans:
            last = spans[-1]
            if (last[3] == target_id and last[2] == stacks
                    and 0 <= start - last[1] <= MERGE_GAP_MS):
                if last[5] == source_id:
                    last[1] = max(last[1], end)
                    last[6], last[7] = seen, cast
                    return
                # Another caster's recast within the gap: the gap is bridged
                # as for one caster, and the new span is theirs
                last[1] = start
        spans.append([start, end, stacks, target_id, kind, source_id, seen, cast])

    def spans_in(self, index: int, fight_start_ms: int, fight_end_ms: int) -> List[tuple]:
        """The spans of the rule at *index* clipped to a fight window:
        (start, end, stacks, target, kind, source), for a reader that does
        its own measuring (pen_crit)."""
        return self._window(index, fight_start_ms, fight_end_ms)

    def copies_in(self, indexes: Iterable[int], start_ms: int, end_ms: int) -> List[Copy]:
        """Every caster's copy under the rules at *indexes* that was up at
        some moment between *start_ms* and *end_ms*, not clipped, in the
        order of the rules and of their starts. For a reader that asks what
        a copy came from and how long it would still have run (credit.py):
        the cast that last applied it, and when. All the rules in one call,
        since a call each would go through every open copy once per rule.

        A stack change ends a span and not the copy, and a span begun within
        MERGE_GAP_MS of the last one's end goes on with it: _close joins
        those only where no other unit's came between, as another member's
        does for a set that has a copy on everybody."""
        wanted = set(indexes)
        spans = [(index, start, end, target, kind, source, seen, cast) for index in wanted
                 for start, end, _stacks, target, kind, source, seen, cast in self._closed.get(index, ())
                 if end > start_ms and start < end_ms]
        spans.extend((index, start, None, target, kind, source, seen, cast)
                     for (index, target, _aid), copies in self._open.items() if index in wanted
                     for source, (start, _stacks, kind, cast, seen, _firm) in copies.items()
                     if start < end_ms)
        spans.sort(key=lambda span: span[:2])
        out: List[tuple] = []
        latest: Dict[tuple, int] = {}
        for span in spans:
            key = span[0], span[3], span[5]
            at = latest.get(key)
            if at is not None:
                index, start, end = out[at][:3]
                if end is not None and 0 <= span[1] - end <= MERGE_GAP_MS:
                    out[at] = (index, start, *span[2:])
                    continue
            latest[key] = len(out)
            out.append(span)
        return [Copy(*span) for span in out]

    def seed(self, ability_ids, target_id: str, timestamp_ms: int,
             target_kind: Optional[str], source_id: str = "") -> None:
        """Effects already on *target_id* at *timestamp_ms* that had no GAINED
        line of their own: the long-term list of a PLAYER_INFO line names the
        buffs a player has as combat starts (Lucent Echoes at the pull, a
        mythic's permanent buff). A loose copy opens here for each id a rule
        tracks, unless some caster's copy is open; a later GAINED by a named
        caster takes over (copy_change), and any FADED closes it (pen_crit)."""
        if target_kind is None:
            return
        target_id = str(target_id)
        for ability_id in ability_ids or ():
            ability_id = str(ability_id)
            for index in self._by_id.get(ability_id, ()):
                rule = self.rules[index]
                if rule.kind == "dots" or target_kind not in _SCOPE_KINDS[rule.scope]:
                    continue
                key = (index, target_id, ability_id)
                if key not in self._open:
                    self._open[key] = {str(source_id or ""): [timestamp_ms, 1, target_kind, "",
                                                              timestamp_ms, False]}

    def _window(self, index: int, fight_start_ms: int, fight_end_ms: int) -> List[tuple]:
        """A rule's spans clipped to the fight: (start, end, stacks, target,
        kind, source), open spans running to the fight's end."""
        spans = list(self._closed.get(index, []))
        for (ri, target, _aid), copies in self._open.items():
            if ri == index:
                spans.extend([start, fight_end_ms, stacks, target, kind, source, seen, cast]
                             for source, (start, stacks, kind, cast, seen, _firm) in copies.items())
        clipped = [(max(s, fight_start_ms), min(e, fight_end_ms), stacks, target, kind, source)
                   for s, e, stacks, target, kind, source, _seen, _cast in spans
                   if e > fight_start_ms and s < fight_end_ms]
        clipped.sort()
        return clipped

    def snapshot(self, fight_start_ms: int, fight_end_ms: int,
                 name_of: Optional[Callable[[str], str]] = None,
                 units: Optional[Dict[str, tuple]] = None,
                 hits: Optional[Dict[str, Dict[int, int]]] = None,
                 group: Optional[Iterable[str]] = None,
                 player_of: Optional[Callable[[str], str]] = None) -> List[dict]:
        """One entry per rule for the fight window: name, scope, kind, what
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
        """
        out: List[dict] = []
        if fight_end_ms <= fight_start_ms:
            return out
        duration = fight_end_ms - fight_start_ms
        windows = [self._window(index, fight_start_ms, fight_end_ms)
                   for index in range(len(self.rules))]
        hostiles_seen = {(span[3], span[4]) for spans in windows for span in spans
                         if span[4] in HOSTILE_KINDS}
        if units is not None:
            boss_fought = any(info[0] == "boss" for info in units.values())
            pack = {uid for uid, info in units.items() if info[0] == "enemy"}
            size = group_size_class(sum(1 for info in units.values() if info[0] in PLAYER_KINDS))
        else:
            boss_fought = any(kind == "boss" for _uid, kind in hostiles_seen)
            pack = set()
            size = None
        pack |= {uid for uid, kind in hostiles_seen if kind == "enemy"}
        # The time that counts for a boss rule, in log ms; none without hits
        hits = hits or {}
        counted = [(fight_start_ms + s, fight_start_ms + e)
                   for s, e in boss_hit_window(units or {}, hits, fight_start_ms, fight_end_ms)]
        counted_ms = sum(e - s for s, e in counted)
        members = (None if units is None else
                   {uid for uid, info in units.items() if info[0] in PLAYER_KINDS})
        if members is not None and group is not None:
            members &= set(group)
        if members is not None and player_of is not None:
            members = {player_of(uid) for uid in members}
        for index, rule in enumerate(self.rules):
            spans = windows[index]
            measured = rule.scope
            if rule.scope == "boss":
                if boss_fought:
                    spans = [span for span in spans if span[4] == "boss"]
                else:
                    measured = "mobs"
            elif rule.scope == "enemies" and not boss_fought:
                measured = "mobs"
            if rule.kind == "dots":
                spans = self._dot_counts(rule, spans, fight_end_ms)
            each = rule.kind == "each"
            of_group = each and rule.scope == "group"
            if of_group and members is not None and not members:
                # No group to have a share of: up on anyone
                each = of_group = False
            if of_group:
                if player_of is not None:
                    spans = [(*span[:3], player_of(span[3]), *span[4:]) for span in spans]
                there = {span[3] for span in spans} if members is None else members
                spans = [span for span in spans if span[3] in there]
                counts = _counts(spans)
            up_ms, mean_stacks, peak = _measure(spans)
            alive = (self._unit_windows(rule.scope, measured, spans, units, fight_start_ms, fight_end_ms)
                     if each and not of_group else {})
            uptime_pct = (_share_of_group(counts, len(there), duration) if of_group
                          else _mean_share(spans, {uid: [window] for uid, window in alive.items()})
                          if each else 100.0 * up_ms / duration)
            fight_pct = None
            if measured == "boss" and counted:
                fight_pct = uptime_pct
                up_ms, mean_stacks, peak = _measure(clip_spans(spans, counted))
                uptime_pct = (_counted_share(spans, {uid: _hit_ranges(window, hits.get(uid))
                                                     for uid, window in alive.items()})
                              if rule.kind == "each" else 100.0 * up_ms / counted_ms)
            if rule.kind in ("stacks", "dots"):
                text = f"{rule.name}:{mean_stacks:.1f}/{peak}" if up_ms else f"{rule.name}:0"
            else:
                text = f"{rule.name}:{uptime_pct:.0f}%" + (OF_GROUP if of_group and len(there) > 1 else "")
            reached = len({span[3] for span in spans}) if measured == "mobs" else 0
            mobs = len(pack) if measured == "mobs" else 0
            if reached:
                # An effect that reached nothing reads 0 on its own; "on 0
                # of 7 mobs" after every such item made a pack's line noise
                text += f" on {reached} of {mobs} mobs"
            # Seen or expected (issue #13): an item is shown when its effect
            # was on a unit in scope, or when the rule is expected in this
            # fight's group size; an unknown size shows everything
            seen = bool(spans)
            # (a share's is its own number: a stranger beside the group makes
            # no large group of it)
            sized = group_size_class(len(there)) if of_group and size is not None else size
            expected = sized is not None and sized in rule.expected
            if rule.kind in ("uptime", "each"):
                spans = _bars(spans)
            out.append({
                "name": rule.name, "scope": rule.scope, "kind": rule.kind,
                "seen": seen, "expected": expected,
                "shown": seen or expected or size is None,
                "units": measured,
                "uptime_pct": round(uptime_pct, 1), "avg_stacks": round(mean_stacks, 2),
                "max_stacks": peak, "mobs_reached": reached, "mobs": mobs, "text": text,
                "intervals": [Interval(s - fight_start_ms, e - fight_start_ms, stacks,
                                       name_of(target) if name_of else target,
                                       (name_of(source) if name_of else source) if source else "")
                              for s, e, stacks, target, _kind, source in spans],
            })
            if fight_pct is not None:
                out[-1]["fight_pct"] = round(fight_pct, 1)
            if of_group and len(there) > 1:
                out[-1].update(players=len(there), reached=len({span[3] for span in spans}), counts=[
                    [s - fight_start_ms, e - fight_start_ms, count] for s, e, count in counts])
        return out

    def _unit_windows(self, scope: str, measured: str, spans, units,
                      fight_start_ms: int, fight_end_ms: int) -> Dict[str, Tuple[int, int]]:
        """For an ``each`` rule, the units it is measured on and the part
        of the fight each was there for: the engine's units of the measured
        kind, and every unit the effect was on."""
        if measured == "mobs":
            kinds = {"enemy"}
        elif measured == "boss":
            kinds = {"boss"}
        else:
            kinds = _SCOPE_KINDS[scope]
        candidates = {span[3] for span in spans}
        if units is not None:
            candidates |= {uid for uid, info in units.items() if info[0] in kinds}
        windows = {}
        for unit_id in candidates:
            since, gone = None, self._gone.get(unit_id)
            if units is not None and unit_id in units:
                since, gone = units[unit_id][1], units[unit_id][2]
            start = max(fight_start_ms, since or fight_start_ms)
            end = min(fight_end_ms, gone) if gone is not None else fight_end_ms
            if end > start:
                windows[unit_id] = (start, end)
        return windows

    def prune_before(self, timestamp_ms: int) -> None:
        """Free closed spans that ended before *timestamp_ms*, and the
        deaths and removals from before it."""
        for index in list(self._closed):
            kept = [span for span in self._closed[index] if span[1] > timestamp_ms]
            if kept:
                self._closed[index] = kept
            else:
                del self._closed[index]
        for unit_id in [uid for uid, gone in self._gone.items() if gone < timestamp_ms]:
            del self._gone[unit_id]
        for pair in list(self._effects):
            kept = [span for span in self._effects[pair] if span[1] > timestamp_ms]
            if kept:
                self._effects[pair] = kept
            else:
                del self._effects[pair]

    def _dot_counts(self, rule: Rule, spans, fight_end_ms: int) -> List[tuple]:
        """A ``dots`` rule's spans split where the count changes: while a
        caster's effect is on a unit, how many of that caster's damage-over-
        time effects (dot_tick) are on it too, at most DOTS_CAP, which is
        how Combat Metrics reads Touch of Z'en (LibCombat counts the
        player's ABILITY_TYPE_DAMAGE effects on the unit, GAINED up, FADED
        down, capped at five, and 0 is a reading). Each DoT's id counts
        once however many of it run; the rule's own ids never count."""
        out = []
        for start, end, _stacks, target, kind, source in spans:
            dots = [(max(s, start), min(e, end))
                    for s, e, aid in self._effects.get((source, target), [])
                    if aid in self._dot_ids and aid not in rule.ids and e > start and s < end]
            dots += [(max(s, start), end) for (src, tgt, aid), s in self._effects_open.items()
                     if src == source and tgt == target and aid in self._dot_ids
                     and aid not in rule.ids and s < end]
            cuts = sorted({start, end} | {t for pair in dots for t in pair})
            for a, b in zip(cuts, cuts[1:]):
                count = sum(1 for s, e in dots if s <= a and e >= b)
                level = min(count, DOTS_CAP)
                if out and out[-1][1] == a and out[-1][2] == level and out[-1][3] == target \
                        and out[-1][5] == source:
                    out[-1] = (out[-1][0], b) + out[-1][2:]
                else:
                    out.append((a, b, level, target, kind, source))
        out.sort()
        return out


def _bars(spans) -> List[tuple]:
    """*spans*, in order of time, as a row draws them (issue #423): the time
    each caster's effect was on each unit, under whichever of the rule's ids,
    with a gap of up to MERGE_GAP_MS in it bridged."""
    bars: Dict[tuple, list] = {}
    out: List[list] = []
    for span in spans:
        on_by = span[3], span[5]
        bar = bars.get(on_by)
        if bar is not None and span[0] - bar[1] <= MERGE_GAP_MS:
            bar[1], bar[2] = max(bar[1], span[1]), max(bar[2], span[2])
        else:
            bars[on_by] = bar = list(span)
            out.append(bar)
    return [tuple(bar) for bar in out]


def _counts(spans) -> List[list]:
    """How many units the effect was on, moment by moment: [start, end, how
    many] in order of time, the time it was on none left out. One with two
    casters' copies, or two of the rule's ids, is one, and a refresh written
    as a FADED and a GAINED is no gap, as in _bars: 45 of 2,350 gaps in four
    trial logs' Powerful Assault and Major Slayer were such."""
    pairs: Dict[str, list] = {}
    for start, end, _stacks, target, *_rest in spans:
        pairs.setdefault(target, []).append((start, end))
    changes: Dict[int, int] = {}
    for own in pairs.values():
        for start, end in _union(own, MERGE_GAP_MS):
            changes[start] = changes.get(start, 0) + 1
            changes[end] = changes.get(end, 0) - 1
    out: List[list] = []
    level = 0
    for at in sorted(at for at, change in changes.items() if change):
        if level:
            out[-1][1] = at
        level += changes[at]
        if level:
            out.append([at, at, level])
    return out


def _share_of_group(counts, players: int, duration_ms: int) -> float:
    """The percentage of the group that had it, averaged over the fight."""
    had_ms = sum((end - start) * count for start, end, count in counts)
    return 100.0 * had_ms / (players * duration_ms) if players else 0.0


def _measure(spans) -> Tuple[int, float, int]:
    """(ms the effect was up on any unit, mean stacks over that time taking
    the highest stack count among the units it was on, peak stacks)."""
    if not spans:
        return 0, 0.0, 0
    events = []
    for start, end, stacks, *_rest in spans:
        events.append((start, 1, stacks))
        events.append((end, -1, stacks))
    events.sort(key=lambda event: (event[0], event[1]))
    active: Dict[int, int] = {}  # stack level -> spans at it
    up_ms = 0
    weighted = 0.0
    peak = 0
    previous = None
    for at, delta, stacks in events:
        if previous is not None and at > previous and active:
            level = max(active)
            up_ms += at - previous
            weighted += level * (at - previous)
            peak = max(peak, level)
        previous = at
        if delta > 0:
            active[stacks] = active.get(stacks, 0) + 1
        else:
            active[stacks] -= 1
            if not active[stacks]:
                del active[stacks]
    return up_ms, (weighted / up_ms if up_ms else 0.0), peak


def _union(pairs, gap_ms: int = 0) -> List[list]:
    """The time the (start, end) pairs cover, as pairs apart and in order,
    those up to *gap_ms* apart joined."""
    out: List[list] = []
    for start, end in sorted(pairs):
        if out and start <= out[-1][1] + gap_ms:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return out


def _union_ms(pairs) -> int:
    """How many ms the (start, end) pairs cover between them."""
    return sum(end - start for start, end in _union(pairs))


def _unit_times(spans, windows: Dict[str, list]) -> List[Tuple[int, int]]:
    """For an ``each`` rule: per unit, how many ms the effect was on it in
    the (start, end) ranges it has in *windows*, and how long those are."""
    return [(_union_ms(clip_spans([(s, e) for s, e, _n, target, _k, _src in spans if target == unit_id], ranges)),
             sum(end - start for start, end in ranges)) for unit_id, ranges in windows.items()]


def _mean_share(spans, windows: Dict[str, list]) -> float:
    """The mean over the units of the percentage of its own time that the
    effect was on it, every unit alike."""
    shares = [up_ms / total_ms for up_ms, total_ms in _unit_times(spans, windows)]
    return 100.0 * sum(shares) / len(shares) if shares else 0.0


def _counted_share(spans, windows: Dict[str, list]) -> float:
    """The units' times added up, so each weighs by how long its own is:
    the bosses', over the time the group was hitting each."""
    times = _unit_times(spans, windows)
    total_ms = sum(total for _up, total in times)
    return 100.0 * sum(up for up, _total in times) / total_ms if total_ms else 0.0


def _hit_ranges(window: Tuple[int, int], hits: Optional[Dict[int, int]]) -> list:
    """The part of a boss's time in the fight, *window* in log ms, that
    the group was hitting it (hit_window)."""
    start, end = window
    seconds = [second for second, damage in (hits or {}).items() if damage > 0]
    return [(start + s, start + e) for s, e in hit_window(start, end, seconds)]


def hit_window(start_ms: int, end_ms: int, hit_seconds: Iterable[int],
               gap_s: int = HIT_GAP_S) -> List[List[int]]:
    """The time the group was hitting something, as ranges [start_ms,
    end_ms] counted from *start_ms*: the log seconds with a hit, a gap of at
    most *gap_s* seconds between two bridged, a longer one and the time
    before the first hit and after the last left out; clipped to *start_ms*
    and *end_ms*. A boss rule's uptime and the Armour row (pen_crit) are
    measured over it."""
    ranges: List[List[int]] = []
    for second in sorted(set(hit_seconds)):
        s = max(start_ms, second * 1000) - start_ms
        e = min(end_ms, second * 1000 + 1000) - start_ms
        if e <= s:
            continue
        if ranges and s - ranges[-1][1] <= gap_s * 1000:
            ranges[-1][1] = e
        else:
            ranges.append([s, e])
    return ranges


def boss_hit_window(units: Dict[str, tuple], hits: Dict[str, Dict[int, int]],
                    start_ms: int, end_ms: int) -> List[List[int]]:
    """The time the group was hitting any boss of the fight (hit_window):
    *units* the engine's fight units, unit id -> (kind, ...), and *hits* the
    group's damage per log second on each. [] in a fight without a boss, or
    in which none was hit."""
    return hit_window(start_ms, end_ms, (
        second for unit_id, info in units.items() if info[0] == "boss"
        for second, damage in (hits.get(unit_id) or {}).items() if damage > 0))


def clip_spans(spans, window) -> List[tuple]:
    """The parts of *spans*, (start, end, ...) each, that lie in the ranges
    of *window*, with whatever else a span carries."""
    return [(max(span[0], start), min(span[1], end), *span[2:]) for span in spans
            for start, end in window if span[1] > start and span[0] < end]
