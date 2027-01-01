"""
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
"""

import math
from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache

from data_staleness import parse_game_version
from effect_rules import (
    HIT_GAP_S,
    HOSTILE_KINDS,
    PLAYER_KINDS,
    EffectTracker,
    Rule,
    boss_hit_window,
    clip_spans,
    group_size_class,
    hit_window,
)
from player_build import (
    ARMOR_SLOTS,
    OFF_HAND_OF,
    _load_json,
    armor_weight,
    family_counts,
    is_two_handed,
    perfected_pairs,
    piece_counts,
    pieces_on_a_bar,
    trait_label,
    weapon_type,
    weapon_type_label,
)

PEN_CAP_INSTANCED = 18200
PEN_CAP_OVERLAND = 9100
# Solo dungeons (October 2026): the group dungeons' layouts and bosses at
# a zone id of their own, with the dungeon's name and difficulty NONE on
# the ZONE_CHANGED line, which is the log's only marker (the solo March of
# Sacrifices is 1592, the group dungeon 1055; the solo Moon Hunter Keep is
# 1593, the group dungeon 1052). The figures are the hyperioxes.com Moon
# Hunter Keep guide's (October 2026): trash 18,200 like any instance,
# bosses 27,300, the final boss 36,400 (Balorgh, Vykosa the Ascendant),
# and the game caps an enemy's armour at 25,000 (50% damage reduction),
# so against a boss the first 2,300 of penetration changes nothing until
# the debuffs bring the armour under the cap. Every boss is taken at
# 27,300 (the maintainer's choice, 2026-10-26): no per-boss table, the
# labels say the final boss has more. The run's Misfortunes change the
# enemies' health and damage, not their armour (the module docstring has
# their ids), so no figure here depends on them.
SOLO_DUNGEON_ZONES = {"1592": "March of Sacrifices", "1593": "Moon Hunter Keep"}
SOLO_BOSS_ARMOUR = 27300
SOLO_FINAL_BOSS_ARMOUR = 36400
ENEMY_ARMOUR_CAP = 25000
ZONE_KINDS = ("solo_dungeon", "instanced", "overland")
ARMOUR_ROW = "Armour"  # the buff timeline's row name
CRIT_BASE = 50
CRIT_CAP = 125
CRIT_ROW = "Crit damage"  # the buff timeline's row name (issue #427)
# A full bar of it: from what every character has to the cap
CRIT_ROW_FULL = CRIT_CAP - CRIT_BASE
DIVINES_PER_PIECE = 0.09085  # gold Divines, the spreadsheet's factor
GOLD_CRUSHER = 1622  # the gold CP 160 Glyph of Crushing
INFUSED_FACTOR = 1.3
# What a gold Glyph of Crushing takes off on an Infused weapon (2,108), the
# Crusher a large group expects: the group rules judge a caster by it, the
# tank rule another player's cover (group_issues, build_issues)
CRUSHER_INFUSED_VALUE = int(GOLD_CRUSHER * INFUSED_FACTOR)
TORUGS_PACT_SET_ID = "75"
TORUGS_FACTOR = 1.45
FORCE_OF_NATURE_PER_EFFECT = 660  # Combat Metrics' value per unique status effect
FRONT, BACK = 0, 1
BAR_NAMES = ("front", "back")
WEAPON_SLOT_BAR = {"MAIN_HAND": FRONT, "OFF_HAND": FRONT, "BACKUP_MAIN": BACK, "BACKUP_OFF": BACK}

# Champion Point stars the log cannot show (see the module docstring): the
# renderer adds them from the Settings. 'group_sizes' says in which group
# sizes a star is assumed (effect_rules.group_size_class): Fighting Finesse
# in solo and small-group fights, not in a trial's large group, where a
# damage dealer's Warfare slots usually go elsewhere (Chris's choice,
# 2026-10-24, after his own trial parse read without it).
ASSUMED_STARS = {
    "piercing": {"name": "Piercing", "source": "Champion Point passive", "pen": 700},
    "fighting_finesse": {"name": "Fighting Finesse", "source": "Champion Point slottable",
                         "crit": 8, "group_sizes": ("solo", "small")},
    "backstabber": {"name": "Backstabber", "source": "Champion Point slottable, while flanking",
                    "crit": 10},
}

# PLAYER_INFO passive ids (every rank the list can carry) and what each
# gives. 'per' says what the value is counted by: light or medium armor
# pieces worn; one-handed axes and maces on the bar (Twin Blade and Blunt),
# a two-handed battle axe or maul (Heavy Weapons); Herald of the Tome or
# Animal Companions abilities slotted on the bar. 'when' marks a bonus the
# game applies under a condition the log cannot follow; 'measured' names
# the effect id of a proc whose uptime the group part measures instead.
PASSIVES: dict[str, dict] = {
    "45562": {"name": "Concentration", "source": "Light Armor passive", "pen": 939, "per": "light"},
    "29667": {"name": "Concentration", "source": "Light Armor passive, rank 1", "pen": 469, "per": "light"},
    "45564": {"name": "Dexterity", "source": "Medium Armor passive", "crit": 2.0, "per": "medium"},
    "45563": {"name": "Dexterity", "source": "Medium Armor passive, rank 2", "crit": 1.0, "per": "medium"},
    "29743": {"name": "Dexterity", "source": "Medium Armor passive, rank 1", "crit": 0.5, "per": "medium"},
    "45060": {"name": "Hemorrhage", "source": "Assassination passive", "crit": 10},
    "36641": {"name": "Hemorrhage", "source": "Assassination passive, rank 1", "crit": 5},
    "44046": {"name": "Piercing Spear", "source": "Aedric Spear passive", "crit": 12},
    "31698": {"name": "Piercing Spear", "source": "Aedric Spear passive, rank 1", "crit": 6},
    "184847": {"name": "Fated Fortune", "source": "Herald of the Tome passive, 7 s after a Crux change",
               "crit": 12, "measured": "194875"},
    "184844": {"name": "Fated Fortune", "source": "Herald of the Tome passive, rank 1",
               "crit": 6, "measured": "194875"},
    "86069": {"name": "Advanced Species", "source": "Animal Companions passive", "crit": 5, "per": "animal"},
    "86068": {"name": "Advanced Species", "source": "Animal Companions passive, rank 1", "crit": 2, "per": "animal"},
    "116194": {"name": "Dismember", "source": "Grave Lord passive", "pen": 3271,
               "when": "while a Grave Lord ability is active"},
    "116192": {"name": "Dismember", "source": "Grave Lord passive, rank 1", "pen": 1635,
               "when": "while a Grave Lord ability is active"},
    "184887": {"name": "Splintered Secrets", "source": "Herald of the Tome passive", "pen": 1240, "per": "herald"},
    "184885": {"name": "Splintered Secrets", "source": "Herald of the Tome passive, rank 1", "pen": 620, "per": "herald"},
    "45301": {"name": "Feline Ambush", "source": "Khajiit passive", "crit": 12},
    "45299": {"name": "Feline Ambush", "source": "Khajiit passive, rank 2", "crit": 8},
    "36067": {"name": "Feline Ambush", "source": "Khajiit passive, rank 1", "crit": 4},
    "45296": {"name": "Hunter's Eye", "source": "Wood Elf passive", "pen": 950},
    "45295": {"name": "Hunter's Eye", "source": "Wood Elf passive, rank 2", "pen": 600},
    "45430": {"name": "Heavy Weapons", "source": "Two Handed passive", "crit": 12, "pen": 2974, "per": "two_handed"},
    "29375": {"name": "Heavy Weapons", "source": "Two Handed passive, rank 1", "crit": 6, "pen": 1487, "per": "two_handed"},
    "45482": {"name": "Twin Blade and Blunt", "source": "Dual Wield passive", "crit": 6, "pen": 1487, "per": "one_handed"},
    "30893": {"name": "Twin Blade and Blunt", "source": "Dual Wield passive, rank 1", "crit": 3, "pen": 743, "per": "one_handed"},
    "45001": {"name": "Blessing at the Peak", "source": "Earthen Heart passive", "crit": 10},
    "29473": {"name": "Blessing at the Peak", "source": "Earthen Heart passive, rank 1", "crit": 5},
    "263605": {"name": "Above and Beyond", "source": "Class Mastery", "crit": 25, "crit_cap": 30},
}
MUNDUS = {"13981": ("The Lover", "pen", 2744), "13984": ("The Shadow", "crit", 11)}
SHARPENED = {"one_handed": 819, "two_handed": 1638}  # the gold trait

# ---- what the fight put on the targets and on the players ----
# (name, ids, penetration, critical damage %): Combat Metrics' values. The
# ids are every one the logs carry under that name (a skill-specific id
# such as Elemental Susceptibility's 62775 beside the generic 61743), the
# trial dummy's own among them.
DEBUFFS: tuple[tuple[str, tuple[str, ...], int, int], ...] = (
    ("Major Breach", ("61743", "117818", "62775", "40254", "48946", "62485", "36980",
                      "53881", "62787", "120010"), 5948, 0),
    ("Minor Breach", ("61742", "190180", "148803", "185910", "230694", "146908", "120019"), 2974, 0),
    ("Crusher", ("17906", "120007"), 2108, 0),
    ("Roar of Alkosh", ("76667", "120018"), 6000, 0),
    ("Crimson Oath's Rive", ("159288", "159287"), 3541, 0),
    ("Runic Sunder", ("187742",), 2200, 0),
    ("Crystal Weapon", ("143808",), 1000, 0),
    ("Tremorscale", ("80866",), 2640, 0),
    ("Minor Brittle", ("145975", "146697", "184986", "148977"), 0, 10),
    ("Major Brittle", ("145977", "263825", "167681"), 0, 20),
    ("Flame Weakness", ("142610",), 0, 5),
    ("Frost Weakness", ("142652",), 0, 5),
    ("Shock Weakness", ("142653",), 0, 5),
    ("Elemental Catalyst", ("181606",), 0, 15),  # the trial dummy's own three weaknesses
)
BUFFS: tuple[tuple[str, tuple[str, ...], int, int], ...] = (
    # Not its sources' ids too (40225, Aggressive Horn's, and 154830): their
    # FADED goes missing far more often than the buff's own (issue #359,
    # effect_rules.SOURCE_IDS)
    ("Major Force", ("61747",), 0, 20),
    ("Minor Force", ("61746", "68632", "188427", "103712", "103521", "103708"), 0, 10),
    ("Lucent Echoes", ("220015",), 0, 11),
    ("Fated Fortune", ("194875",), 0, 12),
    # The buff on the group, not the passive of the same name (31389 and
    # 45181), which stands on the Sorcerer alone
    ("Exploitation", ("62319", "62320"), 2974, 0),
)
# The buffs whose critical damage the timeline's row counts as the group's:
# not Fated Fortune, which its Arcanist alone ever has
CRIT_GROUP_BUFFS = ("Major Force", "Minor Force", "Lucent Echoes")
# A set's buff that its wearer gets nothing from, whoever cast it: buff name ->
# (the set's ids, the pieces of the bonus that gives it), issue #695
NOT_FOR_WEARERS: dict[str, tuple[frozenset[str], int]] = {"Lucent Echoes": (frozenset(("768", "771")), 5)}


def wears_the_set(name: str, gear: dict[str, list[str]]) -> bool:
    """Whether *gear* has enough of the set of the buff *name*
    (NOT_FOR_WEARERS) on either bar for the buff to give its wearer nothing."""
    set_ids, bonus = NOT_FOR_WEARERS[name]
    return pieces_on_a_bar(piece_counts(gear or {}), set_ids) >= bonus


# The game version a buff's ids first meant that buff in: 62319 and 62320
# were Minor Prophecy, critical chance, up to 12.0 (issue #366)
BUFF_SINCE = {"Exploitation": (12, 1)}
# The eight status effects, for Force of Nature (Combat Metrics' StatusEffectIds)
STATUS_EFFECTS = {"178118": "Overcharged", "18084": "Burning", "95136": "Chilled",
                  "95134": "Concussion", "178123": "Sundered", "21929": "Poisoned",
                  "178127": "Diseased", "148801": "Hemorrhaging"}
# The debuffs a trial dummy puts on itself: a parse, against 18,200
DUMMY_IDS = frozenset({"120007", "120018", "120010", "120019", "120030", "120011"})
# The Trial dummy puts a trial group's debuffs on itself once, as it spawns,
# and keeps them (a Dreadsail Reef log's eight spawns each wrote Crusher
# 120007, Alkosh 120018, Major Breach 120010, Minor Breach 120019, Minor
# Brittle 145975 and 148977 and Elemental Catalyst 181606 once, and never a
# FADED). A session begun after the spawn has no line for them, so a fight
# against a unit of this name credits them for the whole fight, as Combat
# Metrics reads them from the game at the pull
TRIAL_DUMMY_NAME = "Target Iron Atronach, Trial"
TRIAL_DUMMY_DEBUFFS = ("Major Breach", "Minor Breach", "Crusher", "Roar of Alkosh",
                       "Minor Brittle", "Elemental Catalyst")
TRIAL_DUMMY_VIA = "the dummy's own"
# Its own Major Breach: the engine opens a span of it on the dummy for the
# tracked-effect rules too, whose default Major Breach rule is expected in
# a group (issue #243) and would otherwise read a red 0% there
TRIAL_DUMMY_BREACH_ID = "120010"
STATUS_PREFIX = "status:"

PEN_DEBUFFS = tuple(name for name, _ids, pen, _crit in DEBUFFS if pen)
CRIT_DEBUFFS = tuple(name for name, _ids, _pen, crit in DEBUFFS if crit)
# What each effect the timeline's Crit damage row counts gives while up
CRIT_ROW_VALUES = {name: crit for name, _ids, _pen, crit in BUFFS + DEBUFFS
                   if name in CRIT_GROUP_BUFFS + CRIT_DEBUFFS}


def tracker_rules() -> list[Rule]:
    """The fixed rules the engine's pen/crit tracker runs: every debuff on
    any hostile, every buff on any player, and the status effects."""
    rules = [Rule(name, frozenset(ids), "enemies") for name, ids, _pen, _crit in DEBUFFS]
    rules.extend(Rule(name, frozenset(ids), "group") for name, ids, _pen, _crit in BUFFS)
    rules.extend(Rule(STATUS_PREFIX + name, frozenset({ability_id}), "enemies")
                 for ability_id, name in STATUS_EFFECTS.items())
    return rules


def new_tracker(extra_rules: Iterable[Rule] = ()) -> EffectTracker:
    """The pen/crit tracker. *extra_rules*: fixed rules another reader
    needs followed the same way (the group's Major Courage for
    group_issues); this module's figures read only its own rules, by name."""
    return EffectTracker(tracker_rules() + list(extra_rules))


def rule_spans(tracker: EffectTracker, name: str, start_ms: int, end_ms: int) -> list[tuple]:
    """The spans of the tracker's rule *name* clipped to a window, as
    EffectTracker.spans_in gives them: (start, end, stacks, target, kind,
    source); [] when the tracker has no such rule."""
    for index, rule in enumerate(tracker.rules):
        if rule.name == name:
            return tracker.spans_in(index, start_ms, end_ms)
    return []


def debuff_sources(tracker: EffectTracker, name: str, start_ms: int, end_ms: int) -> set[str]:
    """The units that applied the DEBUFFS debuff *name* to any hostile
    between *start_ms* and *end_ms*: its spans' casters, an unknown caster
    left out (build_issues.tank_breach_findings reads Major Breach's)."""
    return {str(span[5]) for span in rule_spans(tracker, name, start_ms, end_ms) if span[5]}


def pen_cap(instanced: bool, setting=None) -> int:
    """The target's resistance: 18,200 in instanced content or at a trial
    dummy, 9,100 overland; a numeric *setting* overrides both."""
    if isinstance(setting, (int, float)) and not isinstance(setting, bool) and setting > 0:
        return int(setting)
    if isinstance(setting, str) and setting.strip().isdigit():
        return int(setting.strip())
    return PEN_CAP_INSTANCED if instanced else PEN_CAP_OVERLAND


def zone_kind(zone_id, difficulty, dummy: bool = False) -> str:
    """What the zone says of its enemies' armour: 'solo_dungeon' for a solo
    dungeon's zone id (SOLO_DUNGEON_ZONES), 'instanced' when the difficulty
    is NORMAL or VETERAN or a trial dummy's own debuffs were seen (*dummy*),
    else 'overland'."""
    if str(zone_id or "") in SOLO_DUNGEON_ZONES:
        return "solo_dungeon"
    if dummy or str(difficulty or "").upper() in ("NORMAL", "VETERAN"):
        return "instanced"
    return "overland"


def target_armour(kind: str, boss: bool) -> int:
    """The resistance a target is taken to have: a solo dungeon's boss
    27,300 and its trash 18,200, instanced 18,200, overland 9,100."""
    if kind == "solo_dungeon":
        return SOLO_BOSS_ARMOUR if boss else PEN_CAP_INSTANCED
    return PEN_CAP_INSTANCED if kind == "instanced" else PEN_CAP_OVERLAND


# ---- the player's own sources ----

@lru_cache(maxsize=1)
def _bundled_offense() -> dict[str, dict]:
    table = _load_json("sets", "offense.json").get("sets")
    return {str(k): v for k, v in table.items() if isinstance(v, dict)} if isinstance(table, dict) else {}


def set_offense_table() -> dict[str, dict]:
    """set id -> {'name', 'bonuses': [...]} (see scripts/generate_set_offense.py)."""
    return _bundled_offense()


def table_sets_worn(gear: dict[str, list[str]], table: dict[str, dict],
                    pairs: dict[str, str] | None = None):
    """[(set id, its table entry, [pieces on the front bar, on the back])]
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
    {perfected id: normal id}, the bundled set data's by default."""
    pairs = perfected_pairs() if pairs is None else pairs
    # family_counts over the pairs the table lists on both sides: a
    # perfected set listed alone is no pair here, and keeps its own count
    listed = {perfected: normal for perfected, normal in pairs.items()
              if perfected in table and normal in table}
    counts = family_counts(gear, listed)
    return [(set_id, table[set_id], pieces)
            for set_id, pieces in sorted(counts.items(),
                                         key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0)
            if table.get(set_id)]


def _divines(gear: dict[str, list[str]]) -> int:
    return sum(1 for slot in ARMOR_SLOTS
               if len(gear.get(slot) or []) > 4 and str(gear[slot][4]) == "ARMOR_DIVINES")


def _weights(gear: dict[str, list[str]], weight_of: Callable[[str], str]) -> dict[str, int]:
    counts = {"light": 0, "medium": 0, "heavy": 0}
    for slot in ARMOR_SLOTS:
        item = gear.get(slot) or []
        if len(item) > 1:
            weight = weight_of(str(item[1]))
            if weight in counts:
                counts[weight] += 1
    return counts


def _bar_weapons(gear: dict[str, list[str]], kind_of: Callable[[str], str]):
    """Per bar: [(slot, item, kind, two_handed), ...] for the weapons logged."""
    bars = {FRONT: [], BACK: []}
    for main, off in OFF_HAND_OF.items():
        bar = FRONT if main == "MAIN_HAND" else BACK
        for slot in (main, off):
            item = gear.get(slot) or []
            if len(item) > 1 and str(item[1]) not in ("0", ""):
                two = slot == main and is_two_handed(slot, str(item[1]), gear)
                bars[bar].append((slot, item, kind_of(str(item[1])), two))
    return bars


def _slotted(names: Iterable[str], line: str) -> int:
    """How many of the bar's ability *names* belong to the class skill *line*."""
    from eso_sets import ESOSubclassAnalyzer
    known = set(ESOSubclassAnalyzer.SKILL_LINE_ABILITIES.get(line, ()))
    return sum(1 for name in names or () if str(name) in known)


def _row(name: str, source: str, kind: str, pen=None, crit=None, note: str = "",
         when: str | None = None, measured: str | None = None) -> dict:
    """A source row. pen and crit are per-bar pairs [front, back], None when
    the row gives none of that stat."""
    return {"name": name, "source": source, "kind": kind,
            "pen": list(pen) if pen is not None else None,
            "crit": list(crit) if crit is not None else None,
            "note": note, "when": when, "measured": measured}


def _pair(value) -> list:
    return [value, value]


def player_rows(gear: dict[str, list[str]], effect_ids: Iterable[str],
                front_bar: Iterable[str], back_bar: Iterable[str],
                set_table: dict[str, dict] | None = None,
                weight_of: Callable[[str], str] | None = None,
                kind_of: Callable[[str], str] | None = None,
                only_bar: str | None = None) -> dict:
    """What the player's own build gives, from their PLAYER_INFO line.

    Returns {'rows': [...], 'static_pen': [front, back], 'static_crit':
    [front, back], 'crit_cap': cap, 'divines': n, 'weights': {...},
    'gives': {buff name: the set that gives it at all times}}. The static
    sums leave out rows with a condition ('when') and rows measured as a
    buff ('measured'). The lookups default to the bundled tables; tests
    pass their own.

    *only_bar* is the one bar ("front" or "back") a player can use who
    cannot swap weapons (Oakensoul Ring, issue #585; build_issues.only_bar).
    What the other bar holds is left out then, and each [front, back] pair
    has the one bar's value in both places: a reader that takes the front
    one is right for either bar, and one that shows both shows one figure.
    The result has it too, as 'only_bar', for the texts that name the bar."""
    one = BAR_NAMES.index(only_bar) if only_bar else None
    gear = {slot: item for slot, item in (gear or {}).items()
            if one is None or WEAPON_SLOT_BAR.get(slot, one) == one}
    on_bars = " on the bars" if one is None else f" on the {only_bar} bar"

    def in_use(values: Sequence) -> list:
        """A [front, back] pair, or the one bar's value in both places."""
        return list(values) if one is None else _pair(values[one])

    def counted(counts: Sequence, name: str, several: str) -> str:
        """'2/0 axes', or for the one bar '2 axes'."""
        if one is None:
            return f"{counts[FRONT]}/{counts[BACK]} {several}"
        return f"{counts[one]} {name if counts[one] == 1 else several}"

    effect_ids = {str(e) for e in effect_ids or ()}
    table = set_offense_table() if set_table is None else set_table
    weight_of = weight_of or armor_weight
    kind_of = kind_of or weapon_type
    rows: list[dict] = []
    gives: dict[str, str] = {}
    crit_cap = CRIT_CAP
    weights = _weights(gear, weight_of)
    divines = _divines(gear)
    bars = _bar_weapons(gear, kind_of)
    bar_names = (list(front_bar or ()), list(back_bar or ()))

    # Passives, one row per name (the highest rank listed wins)
    seen: dict[str, dict] = {}
    for ability_id in sorted(effect_ids, key=lambda i: int(i) if i.isdigit() else 0):
        passive = PASSIVES.get(ability_id)
        if passive is None:
            continue
        held = seen.get(passive["name"])
        if held is None or (passive.get("pen", 0), passive.get("crit", 0)) > (held.get("pen", 0), held.get("crit", 0)):
            seen[passive["name"]] = passive
    for passive in seen.values():
        per = passive.get("per")
        pen = passive.get("pen")
        crit = passive.get("crit")
        note = ""
        if per in ("light", "medium"):
            count = weights[per]
            if count == 0:
                continue
            note = f"{count} {per} piece{'s' if count != 1 else ''}"
            pen_pair = _pair(pen * count) if pen else None
            crit_pair = _pair(crit * count) if crit else None
        elif per in ("herald", "animal"):
            line = "Herald of the Tome" if per == "herald" else "Animal Companions"
            counts = in_use([_slotted(names, line) for names in bar_names])
            if not any(counts):
                continue
            note = counted(counts, f"{line} ability", f"{line} abilities") + on_bars
            pen_pair = [pen * c for c in counts] if pen else None
            crit_pair = [crit * c for c in counts] if crit else None
        elif per in ("one_handed", "two_handed"):
            axes, maces = [0, 0], [0, 0]
            for bar in (FRONT, BACK):
                for _slot, _item, kind, two in bars[bar]:
                    if per == "one_handed" and not two:
                        axes[bar] += kind == "axe"
                        maces[bar] += kind == "mace"
                    elif per == "two_handed" and two:
                        axes[bar] += kind == "battle_axe"
                        maces[bar] += kind == "maul"
            axes, maces = in_use(axes), in_use(maces)
            if not any(axes) and not any(maces):
                continue
            two_handed = per == "two_handed"
            parts = []
            if any(axes):
                parts.append(counted(axes, *(("battle axe", "battle axe") if two_handed else ("axe", "axes"))))
            if any(maces):
                parts.append(counted(maces, *(("maul", "maul") if two_handed else ("mace", "maces"))))
            note = ", ".join(parts) + on_bars
            pen_pair = [pen * m for m in maces] if any(maces) else None
            crit_pair = [crit * a for a in axes] if any(axes) else None
        else:
            pen_pair = _pair(pen) if pen else None
            crit_pair = _pair(crit) if crit else None
        if passive.get("crit_cap"):
            crit_cap = CRIT_CAP + int(passive["crit_cap"])
            note = f"raises the critical damage cap to {crit_cap}%"
        rows.append(_row(passive["name"], passive["source"], "passive", pen_pair, crit_pair, note,
                         passive.get("when"), passive.get("measured")))

    # The mundus boon, scaled by the Divines pieces as the spreadsheet does
    for ability_id, (name, stat, base) in MUNDUS.items():
        if ability_id not in effect_ids:
            continue
        value = base + math.floor(DIVINES_PER_PIECE * base * divines)
        note = f"{divines} Divines piece{'s' if divines != 1 else ''}" if divines else "no Divines"
        rows.append(_row(name, "Mundus boon", "mundus",
                         _pair(value) if stat == "pen" else None,
                         _pair(value) if stat == "crit" else None, note))

    # Sets at their worn piece counts, per bar
    for _set_id, entry, pieces in table_sets_worn(gear, table):
        front_n = pieces[FRONT] or 0
        back_n = pieces[BACK] if pieces[BACK] is not None else front_n
        front_n, back_n = in_use((front_n, back_n))
        for bonus in entry.get("bonuses") or []:
            need = int(bonus.get("pieces") or 0)
            active = [front_n >= need, back_n >= need]
            if not any(active):
                continue
            label = f"{entry['name']} {need} piece{'s' if need != 1 else ''}"
            if "pen" in bonus or "crit" in bonus:
                pen = bonus.get("pen")
                crit = bonus.get("crit")
                rows.append(_row(label, "Set bonus", "set",
                                 [pen if on else 0 for on in active] if pen else None,
                                 [crit if on else 0 for on in active] if crit else None,
                                 bonus.get("note", "")))
            if bonus.get("gives"):
                for buff in bonus["gives"]:
                    gives.setdefault(buff, entry["name"])
                rows.append(_row(label, "Set bonus", "set", None, [0, 0],
                                 "gives " + ", ".join(bonus["gives"]) + " at all times (counted below)"))
            if bonus.get("gives_when"):
                rows.append(_row(label, "Set bonus", "set", None, [0, 0],
                                 "may give " + ", ".join(bonus["gives_when"]) + " (measured below)",
                                 when=bonus.get("when") or "under a condition"))
            if "pen_up_to" in bonus or "crit_up_to" in bonus:
                rows.append(_row(label, "Set bonus", "set",
                                 _pair(bonus["pen_up_to"]) if "pen_up_to" in bonus else None,
                                 _pair(bonus["crit_up_to"]) if "crit_up_to" in bonus else None,
                                 "", when=bonus.get("when") or "under a condition"))

    # Sharpened weapons, per bar
    for bar in (FRONT, BACK):
        for slot, item, kind, two in bars[bar]:
            if len(item) > 4 and str(item[4]) == "WEAPON_SHARPENED":
                value = SHARPENED["two_handed" if two else "one_handed"]
                pen = [0, 0]
                pen[bar] = value
                rows.append(_row("Sharpened", f"Weapon trait, {weapon_type_label(kind) or 'weapon'} ({BAR_NAMES[bar]} bar)",
                                 "trait", in_use(pen), None, "gold trait value"))

    static_pen = [0, 0]
    static_crit = [0.0, 0.0]
    for row in rows:
        if row["when"] or row["measured"]:
            continue
        for bar in (FRONT, BACK):
            if row["pen"]:
                static_pen[bar] += row["pen"][bar]
            if row["crit"]:
                static_crit[bar] += row["crit"][bar]
    return {"rows": rows, "static_pen": static_pen,
            "static_crit": [round(c, 1) for c in static_crit],
            "crit_cap": crit_cap, "divines": divines, "weights": weights, "gives": gives,
            **({"only_bar": only_bar} if only_bar else {})}


def crusher_weapons(gear: dict[str, list[str]], kind_of: Callable[[str], str] | None = None) -> list[dict]:
    """The caster's Crushing glyphs: [{'bar', 'slot', 'kind', 'infused',
    'torugs', 'value', 'label'}], strongest first. The value is the gold
    glyph's 1,622, times 1.3 on an Infused weapon, times 1.45 with Torug's
    Pact's five pieces on that bar (every glyph in the survey was gold)."""
    gear = gear or {}
    kind_of = kind_of or weapon_type
    counts = piece_counts(gear).get(TORUGS_PACT_SET_ID) or [0, None]
    out = []
    for bar, weapons in _bar_weapons(gear, kind_of).items():
        for slot, item, kind, _two in weapons:
            if len(item) < 8 or str(item[7]) != "REDUCE_ARMOR":
                continue
            infused = str(item[4]) == "WEAPON_INFUSED"
            pieces = counts[bar] if counts[bar] is not None else (counts[FRONT] or 0)
            torugs = (pieces or 0) >= 5
            value = GOLD_CRUSHER
            if infused:
                value = int(value * INFUSED_FACTOR)
            if torugs:
                value = int(value * TORUGS_FACTOR)
            parts = ["Infused" if infused else trait_label(str(item[4])) or "", weapon_type_label(kind) or "weapon"]
            label = " ".join(p for p in parts if p) + f" ({BAR_NAMES[bar]} bar)"
            if torugs:
                label += ", Torug's Pact"
            out.append({"bar": bar, "slot": slot, "kind": kind, "infused": infused,
                        "torugs": torugs, "value": value, "label": label})
    out.sort(key=lambda w: -w["value"])
    return out


def caster_source(gear: dict[str, list[str]], debuff: str,
                  set_table: dict[str, dict] | None = None,
                  kind_of: Callable[[str], str] | None = None) -> tuple[str, int | None]:
    """How the caster's build applies *debuff*: ('Infused Inferno Staff (back
    bar)', 2108) for Crusher, ('Roar of Alkosh', None) for a set that
    provides it, ('', None) when the build does not say."""
    if debuff == "Crusher":
        glyphs = crusher_weapons(gear, kind_of)
        if glyphs:
            return glyphs[0]["label"], glyphs[0]["value"]
        return "", None
    table = set_offense_table() if set_table is None else set_table
    wanted = "Elemental Weakness" if debuff.endswith("Weakness") else debuff
    for _set_id, entry, pieces in table_sets_worn(gear or {}, table):
        worn = max(pieces[FRONT] or 0, pieces[BACK] or 0)
        for bonus in entry.get("bonuses") or []:
            if wanted in (bonus.get("provides") or []) and worn >= int(bonus.get("pieces") or 0):
                return entry["name"], None
    return "", None


# ---- the fight's effects, per second, weighted by damage ----

def _union(spans: Iterable[tuple[int, int]]) -> list[tuple[int, int]]:
    out: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if end <= start:
            continue
        if out and start <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], end))
        else:
            out.append((start, end))
    return out


def _coverage(spans: Iterable[tuple[int, int]], window: tuple[int, int]) -> dict[int, float]:
    """log second -> how much of it the union of *spans* covers inside
    *window* (start_ms, end_ms), as a share of the part of the second that
    lies in the window: an effect up for the whole of the window's last 300
    ms is fully up for the hits of that second (issue #528)."""
    cov: dict[int, float] = {}
    window_start, window_end = window
    for start, end in _union((max(s, window_start), min(e, window_end)) for s, e in spans):
        first, last = start // 1000, (end - 1) // 1000
        for second in range(first, last + 1):
            lo, hi = max(second * 1000, window_start), min(second * 1000 + 1000, window_end)
            cov[second] = min(1.0, cov.get(second, 0.0) + (min(end, hi) - max(start, lo)) / (hi - lo))
    return cov


def _hit_seconds(targets: Iterable[str], buckets: dict[str, dict[int, int]]) -> tuple[int, int] | None:
    """The first and the last log second with damage on any of *targets* in
    *buckets* (target -> log second -> damage), None without any."""
    seconds = [second for target in targets for second, damage in (buckets.get(target) or {}).items() if damage > 0]
    return (min(seconds), max(seconds)) if seconds else None


def _reach(start_ms: int, end_ms: int, hits: tuple[int, int] | None) -> tuple[int, int]:
    """The time an effect is read over to weigh the hits of the log seconds
    *hits* (_hit_seconds): the fight's, and on to those before its start and
    after its end (issue #528)."""
    if hits is None:
        return start_ms, end_ms
    first, last = hits
    return (first * 1000 if first < start_ms // 1000 else start_ms,
            last * 1000 + 1000 if last > (end_ms - 1) // 1000 else end_ms)


def _there(reach: tuple[int, int], hits: tuple[int, int] | None,
           since_ms: int | None, gone_ms: int | None) -> tuple[int, int]:
    """The part of *reach* a target was there for: from the moment it was
    added and to its death or removal, when no hit on it (*hits*) falls in a
    log second before the one or after the other. An enemy raised again has
    a death on its record and hits after it, and is read on past it."""
    start, end = reach
    if hits is not None:
        if since_ms is not None and start < since_ms < end and hits[0] >= since_ms // 1000:
            start = since_ms
        if gone_ms is not None and start < gone_ms < end and hits[1] <= (gone_ms - 1) // 1000:
            end = gone_ms
    return start, end


def _union_ms(spans: Iterable[tuple[int, int]]) -> int:
    return sum(end - start for start, end in _union(spans))


def _pct(ms: int, duration_ms: int) -> int:
    return round(100.0 * ms / duration_ms) if duration_ms > 0 else 0


def _histogram(keys_damage: dict[tuple, int]) -> list[list]:
    return [[*key, damage] for key, damage in sorted(keys_damage.items())]


def fight_fields(tracker: EffectTracker, start_ms: int, end_ms: int,
                 units: dict[str, tuple], group_target_buckets: dict[str, dict[int, int]],
                 player_target_buckets: dict[str, dict[str, dict[int, int]]],
                 name_of: Callable[[str], str], gear_of: Callable[[str], dict[str, list[str]]],
                 zone: str = "overland", dummy: bool = False,
                 set_table: dict[str, dict] | None = None,
                 kind_of: Callable[[str], str] | None = None,
                 always_on: dict[str, dict[str, str]] | None = None,
                 permanent_debuffs: dict[str, list[str]] | None = None,
                 game_version: str = "",
                 record_of: Callable[[str], str] | None = None,
                 hit_ms: list[list[int]] | None = None,
                 build_of: Callable[[str], dict[str, list[str]]] | None = None) -> tuple[dict, dict[str, dict]]:
    """The fight's group-provided penetration and critical damage.

    *units* is the engine's fight_units(); *group_target_buckets* the group's
    damage per log second per target unit, *player_target_buckets* the same
    per player; *gear_of* a caster's gear for the Crusher value and the set
    behind a debuff; *zone* the zone's kind (zone_kind: 'solo_dungeon',
    'instanced' or 'overland'), *dummy* whether a trial dummy's own debuffs
    were seen (an instance whatever the zone says); *always_on* the buffs a
    player's sets give at all times, player id -> {buff name: set name}
    (player_rows' 'gives'), credited for the whole fight;
    *permanent_debuffs* the debuffs a target keeps on itself for good,
    target unit id -> [debuff names] (the Trial dummy's,
    TRIAL_DUMMY_DEBUFFS), credited at 100% whether or not the session saw
    them applied; *game_version* the log's own ("eso.live.12.1"), for the
    buffs whose ids were another buff's before (BUFF_SINCE), '' reading as
    today's game; *record_of* the unit id a player's figures are kept
    under, for any they had in the fight (CombatEncounter.record_id): the
    tracker keeps a buff under the id on its line, and a player who came
    back on a new one has their damage from both (issue #374). Only a
    player's spans are resolved by it, and a caster's name and gear are
    looked up by the id they cast from last: the record's own may have gone
    to a monster. What was on an id they came back on is left out if that id
    goes to a monster in the same fight; none did in 438 logs, where
    players came back on a new one in combat 57 times. The effects are
    weighed over the hits' own time, which can begin before *start_ms* and
    end after *end_ms*, and the uptimes are of the fight's (issue #528, the
    module docstring). *hit_ms* is the time the group
    was hitting a boss, the entry's boss_hit_window, read from the buckets
    when it is not given. *build_of* the gear of a player's record by its own
    id, wherever that unit id has gone since, for who wears a set of
    NOT_FOR_WEARERS; *gear_of* when it is not given. Returns the entry's dict
    ('on': 'boss' or 'enemies', 'kind', 'cap' (the target's armour,
    target_armour), 'instanced',
    'dummy', 'debuffs' rows with uptime and casters, each share of the time
    the group was hitting a boss (effect_rules.boss_hit_window, issue #422)
    or of the fight in one without a boss, 'pen_hist'
    [[penetration, status effects, damage], ...], 'crit_hist' [[crit %,
    damage], ...], 'damage', and 'armour', the timeline row's series on the
    most-damaged target: {'estimate', 'kind', 'target', 'boss',
    'final_boss_armour', 'game_cap', 'spans': [[start_ms, end_ms, armour
    debuffs' sum, 'Major Breach, Crusher'], ...]} fight-relative, one span
    per run of seconds with the same sum and debuffs, 'window': [[start_ms,
    end_ms], ...] the time the group was hitting the target
    (hit_window), 'weighted_pen' the debuffs' sum weighed by the damage
    dealt over those hits, None without a target, and 'crit', the timeline
    row's series of the critical damage the group added (_crit_series), None
    in a solo fight) and one dict per player ('buffs' rows, each with
    the 'pen' or the 'crit' it gives, their own 'pen_hist' and 'crit_hist'
    with their buffs folded in, 'damage', and 'sources', what each buff and
    debuff gave on average over that damage (_source_average): the buffs
    ('on': 'player') then the debuffs ('target'), as their rows are
    ordered; [] for a player without damage on a target)."""
    duration = max(0, end_ms - start_ms)
    index_of = {rule.name: i for i, rule in enumerate(tracker.rules)}
    bosses = [u for u, info in units.items() if info[0] == "boss"]
    # Every hostile the group hit: the pack reading of the Armour row is
    # read on them second by second (issue #66, _pack_series)
    hostiles = [u for u, info in units.items() if info[0] in HOSTILE_KINDS]
    targets = bosses or [u for u in hostiles if u not in bosses]
    target_set = set(targets)
    hostile_set = set(hostiles)
    kind = "instanced" if dummy and zone != "solo_dungeon" else (zone or "overland")
    cap = target_armour(kind, bool(bosses))
    # What a debuff's uptime is a share of, as the timeline strip's boss rows
    if hit_ms is None:
        hit_ms = boss_hit_window(units, group_target_buckets, start_ms, end_ms)
    counted = [(start_ms + s, start_ms + e) for s, e in hit_ms] or [(start_ms, end_ms)]
    counted_ms = sum(e - s for s, e in counted)
    # What the effects are read over to weigh the hits, which is not the
    # fight's time: its hits can land before its start and after its end, and
    # a target may be there for a part of its first and last second (the
    # module docstring, issue #528). The uptimes stay shares of the fight's
    target_hits = {unit: _hit_seconds((unit,), group_target_buckets) for unit in hostiles}
    reaches = {unit: _reach(start_ms, end_ms, hits) for unit, hits in target_hits.items()}
    there = {unit: _there(reaches[unit], target_hits[unit], *units[unit][1:3]) for unit in hostiles}
    players_reach = _reach(start_ms, end_ms, _hit_seconds(targets, group_target_buckets))
    read_from = min([players_reach[0], *(s for s, _e in reaches.values())])
    read_to = max([players_reach[1], *(e for _s, e in reaches.values())])
    # The log seconds a debuff on a target or a buff on a player weighs in:
    # those of the group's damage on the one, of the other's own damage
    landed = {unit: {second for second, damage in (group_target_buckets.get(unit) or {}).items() if damage > 0}
              for unit in hostiles}
    landed.update((player_id, {second for target in targets for second, damage in (buckets.get(target) or {}).items()
                               if damage > 0}) for player_id, buckets in player_target_buckets.items())

    def counted_up(spans: Iterable[tuple]) -> int:
        """How many ms of that time *spans* cover between them."""
        return _union_ms(clip_spans([(s[0], s[1]) for s in spans], counted))

    def counted_pct(spans: Iterable[tuple]) -> int:
        return _pct(counted_up(spans), counted_ms)

    def target_of(span: tuple) -> str:
        """Whose span it is: a player's record, or an enemy's unit id."""
        return record_of(span[3]) if record_of is not None and span[4] in PLAYER_KINDS else span[3]

    def by_caster(spans: list[tuple]) -> dict[str, list[tuple]]:
        """*spans* by who cast them, a player's from all their unit ids together."""
        casters: dict[str, list[tuple]] = {}
        for span in spans:
            source = str(span[5] or "")
            casters.setdefault(record_of(source) if record_of is not None and source else source, []).append(span)
        return casters

    def cast_from(own: list[tuple], name: str) -> tuple[str, str, int | None]:
        """The unit id one caster's spans *own* of the debuff *name* came from
        last, what it is from in their gear, and its value (caster_source)."""
        source = str(max(own, key=lambda span: span[0])[5] or "")
        return source, *caster_source(gear_of(source) if source else {}, name, set_table, kind_of)

    def spans_of(name: str, want_targets: set) -> list[tuple]:
        """The spans of the effect *name* on those units, over the time any
        hit is weighed by. One that was up outside the fight's time alone is
        there for the damage that landed on its unit, or by its player, in
        its seconds, and left out without any."""
        index = index_of.get(name)
        if index is None:
            return []
        return [span for span in tracker.spans_in(index, read_from, read_to)
                if (unit := target_of(span)) in want_targets
                and ((span[0] < end_ms and span[1] > start_ms) or not landed.get(unit, set()).isdisjoint(
                    range(span[0] // 1000, (span[1] - 1) // 1000 + 1)))]

    # Each armour debuff's weighted value and its names per second on every
    # hostile hit (the Armour row reads any of them), the crit debuffs and
    # status effects on the targets alone (the histograms weigh those)
    pen_by_target: dict[str, dict[int, float]] = {t: {} for t in hostiles}
    names_by_target: dict[str, dict[int, set]] = {t: {} for t in hostiles}
    crit_by_target: dict[str, dict[int, float]] = {t: {} for t in targets}
    status_by_target: dict[str, dict[int, float]] = {t: {} for t in targets}
    debuff_rows: list[dict] = []
    # The same per debuff, for what each gave a player (_source_average):
    # name -> target -> (penetration, share covered), each per second
    given: dict[str, dict[str, tuple[dict, dict]]] = {}
    crusher_value: dict[str, int] = {}
    permanent_debuffs = permanent_debuffs or {}
    perm_pen: dict[str, float] = {}  # a target's permanent debuffs, summed
    perm_crit: dict[str, float] = {}
    for name, _ids, pen, crit in DEBUFFS:
        # A debuff a target keeps for good counts in full there, and what
        # the log shows of it on that target (another player's refresh of
        # the same debuff) adds nothing
        permanent_on = [t for t in targets if name in permanent_debuffs.get(t, ())]
        all_spans = [s for s in spans_of(name, hostile_set) if s[3] not in permanent_on]
        # The rows, the casters and the histograms are the targets' alone
        spans = [s for s in all_spans if s[3] in target_set]
        if not all_spans and not permanent_on:
            continue
        for target in permanent_on:
            perm_pen[target] = perm_pen.get(target, 0.0) + pen
            perm_crit[target] = perm_crit.get(target, 0.0) + crit
        casters = [{"name": name_of(t), "pct": 100, "via": TRIAL_DUMMY_VIA, "value": pen or None}
                   for t in permanent_on]
        # In the order of their figures, those with none by the whole fight
        for caster, own in sorted(by_caster(spans).items(), key=lambda kv: (
                -counted_up(kv[1]), -_union_ms((s[0], s[1]) for s in kv[1]))):
            source, via, value = cast_from(own, name)
            if name == "Crusher" and value:
                crusher_value[caster] = value
            casters.append({"name": name_of(source) if source else "unknown",
                            "pct": counted_pct(own),
                            "via": via, "value": value})
        row_value = max(crusher_value.values()) if name == "Crusher" and crusher_value else pen
        if name == "Crusher":
            # A caster who only ever hit the pack still has a glyph value
            for caster, own in by_caster(all_spans).items():
                if caster not in crusher_value:
                    _source, _via, value = cast_from(own, name)
                    if value:
                        crusher_value[caster] = value
        by_unit: dict[str, list] = {}
        for span in all_spans:
            by_unit.setdefault(span[3], []).append(span)
        for target, own in by_unit.items():
            if name == "Crusher" and crusher_value:
                # One caster's glyph at a time: the strongest covering the second
                weighted: dict[int, float] = {}
                for caster, caster_spans in by_caster(own).items():
                    value = crusher_value.get(caster, pen)
                    for second, frac in _coverage(((s[0], s[1]) for s in caster_spans), there[target]).items():
                        weighted[second] = max(weighted.get(second, 0.0), value * frac)
                        if frac >= 0.5:
                            names_by_target[target].setdefault(second, set()).add(name)
                for second, value in weighted.items():
                    pen_by_target[target][second] = pen_by_target[target].get(second, 0.0) + value
                if target in target_set:
                    given.setdefault(name, {})[target] = (
                        weighted, _coverage(((s[0], s[1]) for s in own), there[target]))
                continue
            coverage = _coverage(((s[0], s[1]) for s in own), there[target])
            if target in target_set:
                given.setdefault(name, {})[target] = (
                    {second: pen * frac for second, frac in coverage.items()} if pen else {}, coverage)
            for second, frac in coverage.items():
                if pen:
                    pen_by_target[target][second] = pen_by_target[target].get(second, 0.0) + pen * frac
                    if frac >= 0.5:
                        names_by_target[target].setdefault(second, set()).add(name)
                if crit and target in crit_by_target:
                    crit_by_target[target][second] = crit_by_target[target].get(second, 0.0) + crit * frac
        if spans or permanent_on:
            # A debuff seen on the pack alone has no row: the rows are the
            # targets' (the bosses', in a fight with one)
            debuff_rows.append({"name": name, "pen": row_value if pen else 0, "crit": crit,
                                "uptime_pct": 100 if permanent_on else counted_pct(spans),
                                "casters": casters})
    for status in STATUS_EFFECTS.values():
        for target in targets:
            own = [s for s in spans_of(STATUS_PREFIX + status, {target})]
            for second, frac in _coverage(((s[0], s[1]) for s in own), there[target]).items():
                status_by_target[target][second] = status_by_target[target].get(second, 0.0) + frac

    def histograms(buckets_by_target: dict[str, dict[int, int]],
                   player_pen: dict[int, float], player_crit: dict[int, float],
                   permanent_pen: float = 0.0, permanent_crit: float = 0.0) -> tuple[list[list], list[list], int]:
        pen_keys: dict[tuple, int] = {}
        crit_keys: dict[tuple, int] = {}
        total = 0
        for target in targets:
            for second, damage in (buckets_by_target.get(target) or {}).items():
                if damage <= 0:
                    continue
                total += damage
                g_pen = round(pen_by_target[target].get(second, 0.0) + perm_pen.get(target, 0.0)
                              + permanent_pen + player_pen.get(second, 0.0))
                status = round(status_by_target[target].get(second, 0.0), 1)
                g_crit = (crit_by_target[target].get(second, 0.0) + perm_crit.get(target, 0.0)
                          + permanent_crit + player_crit.get(second, 0.0))
                pen_keys[(g_pen, status)] = pen_keys.get((g_pen, status), 0) + damage
                key = (round(g_crit),)
                crit_keys[key] = crit_keys.get(key, 0) + damage
        return _histogram(pen_keys), _histogram(crit_keys), total

    pen_hist, crit_hist, total = histograms(group_target_buckets, {}, {})
    # The fight's group size, for the Champion Point rows assumed per size
    group_size = group_size_class(sum(1 for info in units.values() if info[0] in PLAYER_KINDS))
    # The timeline row's series: the armour debuffs on the target the group
    # damaged most, second by second, over the time the group was hitting
    # it (issues #55 and #64)
    armour = None
    if targets:
        main = _row_target(targets, group_target_buckets)
        # A boss in several unit ids (Nahviintaas lands as a new unit each
        # time) shares the row: every boss-flagged unit of the same name
        row_units = [main] + [t for t in targets if t != main and main in bosses
                              and name_of(t) == name_of(main)]
        spans, window, weighted = _armour_series(
            start_ms, end_ms, main, row_units, group_target_buckets, pen_by_target,
            names_by_target, perm_pen, permanent_debuffs)
        # The pack reading (issue #66): each second read on the hostile the
        # group hit hardest, outside the boss row's window in a boss fight
        # and over every hit in a fight without one
        pack = _pack_series(
            start_ms, end_ms, set(bosses), hostiles, window if main in bosses else [],
            group_target_buckets, pen_by_target, names_by_target, perm_pen, permanent_debuffs,
            name_of, lambda u: target_armour(kind, u in bosses))
        armour = {"estimate": cap, "kind": kind, "target": name_of(main), "boss": main in bosses,
                  "final_boss_armour": (SOLO_FINAL_BOSS_ARMOUR
                                        if kind == "solo_dungeon" and bosses else None),
                  "game_cap": ENEMY_ARMOUR_CAP, "spans": spans, "window": window,
                  "weighted_pen": weighted, "pack": pack}
    entry = {"on": ("boss" if bosses else "enemies") if targets else "", "targets": len(targets),
             "kind": kind, "cap": cap, "instanced": kind != "overland", "dummy": bool(dummy),
             "group_size": group_size,
             "debuffs": debuff_rows, "pen_hist": pen_hist, "crit_hist": crit_hist, "damage": total,
             "armour": armour, "crit": None}

    version = parse_game_version(game_version)
    listed = {row["name"] for row in debuff_rows}
    buffs = [buff for buff in BUFFS if version is None or version >= BUFF_SINCE.get(buff[0], version)]
    players: dict[str, dict] = {}
    # What the Crit damage row reads: buff -> player -> share of each second
    crit_buffs: dict[str, dict[str, dict[int, float]]] = {name: {} for name in CRIT_GROUP_BUFFS}
    for player_id, buckets in player_target_buckets.items():
        buff_rows = []
        sources = []
        hits = [(target, second, damage) for target in targets
                for second, damage in (buckets.get(target) or {}).items() if damage > 0]
        own_pen: dict[int, float] = {}
        own_crit: dict[int, float] = {}
        permanent = (always_on or {}).get(player_id) or {}
        permanent_pen = permanent_crit = 0.0
        for name, _ids, pen, crit in buffs:
            gives = {stat: value for stat, value in (("pen", pen), ("crit", crit)) if value}
            if name in permanent:
                # A set gives it at all times: the whole fight, whatever
                # the log shows of other sources of the same buff
                permanent_pen += pen
                permanent_crit += crit
                buff_rows.append({"name": name, **gives, "uptime_pct": 100,
                                  "via": f"{permanent[name]} at all times"})
                sources.append(_source_average(name, "player", pen, crit, hits, {}, set(targets)))
                continue
            spans = spans_of(name, {player_id})
            if name in NOT_FOR_WEARERS:
                # A wearer of the set: by their gear, or with none by a copy of their own
                gear = (build_of or gear_of)(player_id)
                if wears_the_set(name, gear) if gear else player_id in by_caster(spans):
                    continue
            if not spans:
                continue
            coverage = _coverage(((s[0], s[1]) for s in spans), players_reach)
            if name in crit_buffs:
                crit_buffs[name][player_id] = coverage
            for second, frac in coverage.items():
                own_pen[second] = own_pen.get(second, 0.0) + pen * frac
                own_crit[second] = own_crit.get(second, 0.0) + crit * frac
            by_second = ({second: pen * frac for second, frac in coverage.items()} if pen else {}, coverage)
            sources.append(_source_average(name, "player", pen, crit, hits,
                                           dict.fromkeys(targets, by_second)))
            buff_rows.append({"name": name, **gives,
                              "uptime_pct": _pct(_union_ms(clip_spans(
                                  [(s[0], s[1]) for s in spans], [(start_ms, end_ms)])), duration)})
        p_pen, p_crit, p_total = histograms(buckets, own_pen, own_crit, permanent_pen, permanent_crit)
        sources.extend(_source_average(name, "target", pen, crit, hits, given.get(name, {}),
                                       {t for t in targets if name in permanent_debuffs.get(t, ())})
                       for name, _ids, pen, crit in DEBUFFS if name in listed)
        players[player_id] = {"buffs": buff_rows, "pen_hist": p_pen, "crit_hist": p_crit, "damage": p_total,
                              "sources": sources if hits else []}
    if group_size != "solo":
        entry["crit"] = _crit_series(
            start_ms, end_ms, targets, bool(bosses), hit_ms, group_target_buckets, player_target_buckets,
            crit_buffs, {name: {t: cov for t, (_pen, cov) in given.get(name, {}).items()} for name in CRIT_DEBUFFS},
            always_on or {}, permanent_debuffs)
    return entry, players


def _source_average(name: str, on: str, pen: int, crit: int, hits: list[tuple[str, int, int]],
                    given: dict[str, tuple[dict, dict]], always: Iterable[str] = ()) -> dict:
    """What one buff or debuff gave a player on average over their damage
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
    it, so the tab says both."""
    total = pen_sum = crit_sum = covered = 0.0
    for target, second, damage in hits:
        total += damage
        if target in always:
            pen_sum += pen * damage
            crit_sum += crit * damage
            covered += damage
        elif target in given:
            pen_at, share_at = given[target]
            share = share_at.get(second)
            if share:
                pen_sum += pen_at.get(second, 0.0) * damage
                crit_sum += crit * share * damage
                covered += share * damage
    total = total or 1.0
    return {"name": name, "on": on, "pen": round(pen_sum / total, 1), "crit": round(crit_sum / total, 2),
            "damage_pct": round(100.0 * covered / total)}


def _armour_spans(start_ms: int, end_ms: int, pen_by_second: dict[int, float],
                  names_by_second: dict[int, set], permanent: float,
                  permanent_names: list[str]) -> list[list]:
    """The armour debuffs on one target through the fight as spans
    [start_ms, end_ms, sum, 'Major Breach, Crusher'] (fight-relative ms, the
    sum rounded, the names in DEBUFFS order), one per run of seconds with
    the same sum and the same debuffs; a second with none is a span with 0
    and ''. The fight's first and last seconds are clipped to its window."""
    spans: list[list] = []
    if end_ms <= start_ms:
        return spans
    first, last = start_ms // 1000, (end_ms - 1) // 1000
    for second in range(first, last + 1):
        value = round(pen_by_second.get(second, 0.0) + permanent)
        present = names_by_second.get(second, ())
        names = ", ".join(n for n in PEN_DEBUFFS if n in present or n in permanent_names)
        s = max(start_ms, second * 1000) - start_ms
        e = min(end_ms, second * 1000 + 1000) - start_ms
        if e <= s:
            continue
        if spans and spans[-1][1] == s and spans[-1][2] == value and spans[-1][3] == names:
            spans[-1][1] = e
        else:
            spans.append([s, e, value, names])
    return spans


def _row_target(targets: list[str], group_target_buckets: dict[str, dict[int, int]]) -> str:
    """The unit the Armour row follows: the most damaged of *targets*;
    among equals (a pack's mobs each take their health) the one hit over
    the longest window, then the one hit first. The largest unit id, the
    last spawned and the one alive for the least of the fight, was the
    tie-break before issue #64."""
    def key(unit: str) -> tuple:
        buckets = group_target_buckets.get(unit) or {}
        seconds = sorted(s for s, d in buckets.items() if d > 0)
        span = seconds[-1] - seconds[0] + 1 if seconds else 0
        first = -seconds[0] if seconds else 0
        return (sum(buckets.values()), span, first, unit)
    return max(targets, key=key)


def _armour_series(start_ms: int, end_ms: int, main: str, units: list[str],
                   group_target_buckets: dict[str, dict[int, int]],
                   pen_by_target: dict[str, dict[int, float]], names_by_target: dict[str, dict[int, set]],
                   perm_pen: dict[str, float],
                   permanent_debuffs: dict[str, list[str]]) -> tuple[list[list], list[list[int]], int | None]:
    """The Armour row's series over its *units* (the row's target *main* and
    any other unit sharing its row): the spans of _armour_spans, each
    second read on the unit the group hit hardest that second (the last
    one hit, or *main*, in a second without a hit); the window of
    hit_window over every hit on them; and the damage-weighted sum of
    the armour debuffs over those hits, the build window's way of weighing
    (None without damage)."""
    hit: dict[int, tuple[str, int]] = {}
    for unit in units:
        for second, damage in (group_target_buckets.get(unit) or {}).items():
            if damage <= 0:
                continue
            current = hit.get(second)
            if current is None or damage > current[1] or (damage == current[1] and unit == main):
                hit[second] = (unit, damage)
    permanent_names = {u: [n for n in PEN_DEBUFFS if n in permanent_debuffs.get(u, ())] for u in units}
    pen_by_second: dict[int, float] = {}
    names_by_second: dict[int, set] = {}
    current_unit = main
    for second in range(start_ms // 1000, max(start_ms // 1000, (end_ms - 1) // 1000) + 1):
        if second in hit:
            current_unit = hit[second][0]
        pen_by_second[second] = (pen_by_target[current_unit].get(second, 0.0)
                                 + perm_pen.get(current_unit, 0.0))
        names_by_second[second] = (set(names_by_target[current_unit].get(second, ()))
                                   | set(permanent_names[current_unit]))
    spans = _armour_spans(start_ms, end_ms, pen_by_second, names_by_second, 0.0, [])
    weighted_sum = 0.0
    weighted_damage = 0
    for unit in units:
        for second, damage in (group_target_buckets.get(unit) or {}).items():
            if damage <= 0:
                continue
            weighted_sum += damage * (pen_by_target[unit].get(second, 0.0) + perm_pen.get(unit, 0.0))
            weighted_damage += damage
    weighted = round(weighted_sum / weighted_damage) if weighted_damage else None
    return spans, hit_window(start_ms, end_ms, hit), weighted


def _crit_series(start_ms: int, end_ms: int, targets: list[str], boss: bool, hit_ms: list[list[int]],
                 group_target_buckets: dict[str, dict[int, int]],
                 player_target_buckets: dict[str, dict[str, dict[int, int]]],
                 buffs: dict[str, dict[str, dict[int, float]]],
                 debuffs: dict[str, dict[str, dict[int, float]]],
                 always_on: dict[str, dict[str, str]],
                 permanent_debuffs: dict[str, list[str]]) -> dict | None:
    """The critical damage the group added to the players' hits on *targets*,
    second by second (issue #427; the reasons are in the module docstring).

    Each second is weighed by the players' damage in it: *buffs* (name ->
    player -> the share of each log second covered) by what each player
    dealt, *debuffs* (the same per target) by what each target took. A
    second in which no player hit, in a bridged gap or while only a
    companion did, is read with the weights of the last one that has them,
    or of the first before there is one. *always_on* and *permanent_debuffs*
    are fight_fields'. *hit_ms* is the time the group was hitting a boss,
    which the series covers in a fight with one (*boss*); in another it is
    the time the group was hitting any of the targets.

    Returns {'boss', 'window': [[start_ms, end_ms], ...], 'spans':
    [[start_ms, end_ms, points, 'Major Force 15 of 20, Minor Brittle 10'],
    ...], 'average': the points over that time, 'highest': the most in one
    second}, all fight-relative, a span for each run of seconds that read
    the same; None when no player hit a target."""
    dealt: dict[int, dict[str, int]] = {}  # log second -> player -> damage
    taken: dict[int, dict[str, int]] = {}  # log second -> target -> damage
    for player_id, buckets in player_target_buckets.items():
        for target in targets:
            for second, damage in (buckets.get(target) or {}).items():
                if damage > 0:
                    by_player = dealt.setdefault(second, {})
                    by_player[player_id] = by_player.get(player_id, 0) + damage
                    by_target = taken.setdefault(second, {})
                    by_target[target] = by_target.get(target, 0) + damage
    window = hit_ms if boss else hit_window(start_ms, end_ms, (
        second for target in targets for second, damage in (group_target_buckets.get(target) or {}).items()
        if damage > 0))
    if not dealt or not window:
        return None

    def share(name: str, second: int, weights: dict[str, int], covered: dict[str, dict[int, float]],
              always: dict) -> float:
        """How much of the damage in *weights* (unit -> damage) *name* was on."""
        on = sum(damage * (1.0 if name in always.get(unit, ()) else covered.get(unit, {}).get(second, 0.0))
                 for unit, damage in weights.items())
        return on / sum(weights.values())

    spans: list[list] = []
    weighed = min(dealt)  # the second whose damage the reading is weighed by
    points_ms = 0.0
    for window_start, window_end in window:
        for second in range((start_ms + window_start) // 1000, (start_ms + window_end - 1) // 1000 + 1):
            if second in dealt:
                weighed = second
            points = {name: CRIT_ROW_VALUES[name] * share(name, second, dealt[weighed], buffs[name], always_on)
                      for name in CRIT_GROUP_BUFFS}
            points.update((name, CRIT_ROW_VALUES[name] * share(name, second, taken[weighed], debuffs[name],
                                                               permanent_debuffs))
                          for name in CRIT_DEBUFFS)
            total = sum(points.values())
            s = max(window_start, second * 1000 - start_ms)
            e = min(window_end, second * 1000 + 1000 - start_ms)
            points_ms += total * (e - s)
            parts = ", ".join(
                f"{name} {round(gave)}" + (f" of {CRIT_ROW_VALUES[name]}" if round(gave) < CRIT_ROW_VALUES[name] else "")
                for name, gave in points.items() if gave >= 0.5)
            if spans and spans[-1][1] == s and spans[-1][2] == round(total) and spans[-1][3] == parts:
                spans[-1][1] = e
            else:
                spans.append([s, e, round(total), parts])
    return {"boss": boss, "window": window, "spans": spans,
            "average": round(points_ms / sum(e - s for s, e in window), 1),
            "highest": max(span[2] for span in spans)}


def _in_ranges(ms: int, ranges: list[list[int]]) -> bool:
    """Whether the fight-relative millisecond *ms* falls in one of *ranges*."""
    return any(int(s) <= ms < int(e) for s, e in ranges)


def _subtract_ranges(ranges: list[list[int]], holes: list[list[int]]) -> list[list[int]]:
    """*ranges* less *holes*, both [start_ms, end_ms] lists in time order."""
    out = [list(r) for r in ranges]
    for hole_start, hole_end in holes:
        cut: list[list[int]] = []
        for s, e in out:
            if hole_end <= s or hole_start >= e:
                cut.append([s, e])
                continue
            if s < hole_start:
                cut.append([s, hole_start])
            if hole_end < e:
                cut.append([hole_end, e])
        out = cut
    return out


def _pack_series(start_ms: int, end_ms: int, bosses: set[str], hostiles: list[str],
                 row_window: list[list[int]], group_target_buckets: dict[str, dict[int, int]],
                 pen_by_target: dict[str, dict[int, float]], names_by_target: dict[str, dict[int, set]],
                 perm_pen: dict[str, float], permanent_debuffs: dict[str, list[str]],
                 name_of: Callable[[str], str], armour_of: Callable[[str], int],
                 gap_s: int = HIT_GAP_S) -> dict | None:
    """The Armour row's pack reading (issue #66): what armour the group's
    damage was going into, second by second, whatever it was hitting.

    Each second is read on the hostile the group hit hardest that second,
    ties going to a boss among them (*bosses*), then to the unit read the
    second before (so a pack of equals does not flicker), then to the
    lowest unit id; a second without a hit within *gap_s* of one reads on
    the unit of the second before, as _armour_series bridges a gap, and a
    longer gap is left out. Seconds inside *row_window* (the boss row's own
    ranges, fight-relative, empty in a fight without a boss) are left to
    the boss row. Returns {'spans': [[start_ms, end_ms, sum, 'Major Breach,
    Crusher', unit name, the unit's armour (armour_of)], ...]
    fight-relative, one per run of seconds with the same unit, sum and
    names; 'window': the ranges read (hit_window); 'units': how many
    hostiles were hit in them; 'weighted_pen': the debuffs' sum weighed by
    every hit in them (None without damage)}, or None when no second is
    read."""
    by_second: dict[int, list[tuple[str, int]]] = {}
    for unit in hostiles:
        for second, damage in (group_target_buckets.get(unit) or {}).items():
            if damage <= 0:
                continue
            rel = second * 1000 - start_ms
            if rel + 1000 <= 0 or rel >= end_ms - start_ms or _in_ranges(max(rel, 0), row_window):
                continue
            by_second.setdefault(second, []).append((unit, damage))
    if not by_second:
        return None
    hit: dict[int, tuple[str, int]] = {}
    previous = None
    for second in sorted(by_second):
        top = max(damage for _unit, damage in by_second[second])
        tied = [unit for unit, damage in by_second[second] if damage == top]
        if len(tied) > 1:
            boss_tied = [unit for unit in tied if unit in bosses]
            if boss_tied:
                tied = boss_tied
            elif previous in tied:
                tied = [previous]
        previous = min(tied, key=_unit_order)
        hit[second] = (previous, top)
    # A gap bridged between two pack seconds can cross the boss row's own
    # window (adds hit a second before and after a boss hit): the boss row
    # keeps that time
    window = _subtract_ranges(hit_window(start_ms, end_ms, hit, gap_s), row_window)
    if not window:
        return None
    permanent_names = {u: [n for n in PEN_DEBUFFS if n in permanent_debuffs.get(u, ())] for u in hostiles}
    spans: list[list] = []
    current_unit = None
    for second in range(start_ms // 1000, max(start_ms // 1000, (end_ms - 1) // 1000) + 1):
        s = max(start_ms, second * 1000) - start_ms
        e = min(end_ms, second * 1000 + 1000) - start_ms
        if second in hit:
            current_unit = hit[second][0]
        if e <= s or current_unit is None or not _in_ranges(s, window):
            continue
        value = round(pen_by_target[current_unit].get(second, 0.0) + perm_pen.get(current_unit, 0.0))
        present = names_by_target[current_unit].get(second, ())
        names = ", ".join(n for n in PEN_DEBUFFS if n in present or n in permanent_names[current_unit])
        unit_name = name_of(current_unit)
        if spans and spans[-1][1] == s and spans[-1][2] == value and spans[-1][3] == names \
                and spans[-1][4] == unit_name:
            spans[-1][1] = e
        else:
            spans.append([s, e, value, names, unit_name, armour_of(current_unit)])
    weighted_sum = 0.0
    weighted_damage = 0
    units_hit: set[str] = set()
    for unit in hostiles:
        for second, damage in (group_target_buckets.get(unit) or {}).items():
            if damage <= 0 or not _in_ranges(max(second * 1000 - start_ms, 0), window):
                continue
            units_hit.add(unit)
            weighted_sum += damage * (pen_by_target[unit].get(second, 0.0) + perm_pen.get(unit, 0.0))
            weighted_damage += damage
    return {"spans": spans, "window": window, "units": len(units_hit),
            "weighted_pen": round(weighted_sum / weighted_damage) if weighted_damage else None}


def _unit_order(unit: str) -> tuple:
    """Unit ids in the log's order, numeric before anything else."""
    return (0, int(unit)) if unit.isdigit() else (1, unit)


# ---- the timeline's Armour row ----

_ZONE_EXPLAIN = {
    "overland": "Overland enemies have 9,100 armour.",
    "instanced": "The bosses and mobs of dungeons, trials and arenas have 18,200 armour.",
    "dummy": "A trial dummy has a trial boss's 18,200 armour.",
    "solo_boss": ("A solo dungeon's bosses have 27,300 armour and its final boss 36,400, so "
                  "the estimate is low on the final boss; the game caps an enemy's armour at "
                  "25,000, and nothing above the line counts until the debuffs bring it under."),
    "solo_trash": "A solo dungeon's trash has 18,200 armour, like any instance's.",
}
_ROW_EXPLAIN = ("The bar is the armour left after the group's armour debuffs each second "
                "while the group was hitting the target, and the label's second figure is "
                "that armour left, averaged over time; the click summary and the Pen and "
                "crit tab's effective figures weigh each second by the damage dealt instead.")
_PACK_EXPLAIN = ("The paler stretches read each second on whatever the group hit hardest "
                 "then, the hover naming it.")


def armour_row(group: dict | None, options: dict | None = None) -> dict | None:
    """The buff timeline's Armour row for a fight entry's group part
    (fight_fields' 'armour'): the estimate (the fight's target armour, or
    the Settings' cap override when it is a number), a label 'Armour 18,200
    · 9,400' with the time-averaged remainder, the scope word
    ('boss' or 'mobs'), intervals shaped like a stacking rule's with
    'stacks' the armour left that second plus 'debuff_pen' and 'debuffs'
    for the hover, 'stacks_max' the estimate, 'game_cap' 25,000 when the
    estimate is above it (a line on the row), the summary figures
    ('average_left', 'lowest_left', 'no_debuff_pct') and 'explain', the
    reason for the estimate. The row covers the series' 'window', the time
    the group was hitting the target (issue #64): the intervals, the
    average, the lowest point and the no-debuff share are over the drawn
    time alone, 'window' is the ranges drawn, 'window_ms' their first start
    and last end, 'drawn_ms' their sum, 'fight_ms' the fight's length, and
    'weighted_left' the remainder weighed by the damage dealt (None when
    the series has no figure). A series from before the window (or one
    whose target was never hit) is drawn over the whole fight as before.
    The pack reading (issue #66, fight_fields' 'pack'): in a boss fight its
    intervals fill the row outside the boss's window, each with 'pack'
    True, 'target' the unit read that second and 'unit_armour' when that
    unit's armour is not the estimate, and its figures sit beside the
    boss's as 'pack_units', 'pack_window', 'pack_window_ms',
    'pack_drawn_ms', 'pack_average_left', 'pack_lowest_left',
    'pack_no_debuff_pct' and 'pack_weighted_left'; in a fight without a
    boss it is the row ('pack_only' True): the label, the intervals and the
    figures are its own. None for an entry without the series."""
    group = group or {}
    data = group.get("armour")
    if not data or not data.get("spans"):
        return None
    options = options or {}
    setting = options.get("cap", "auto")
    overridden = setting not in (None, "", "auto")
    estimate = pen_cap(True, setting) if overridden else int(data.get("estimate") or 0)
    if estimate <= 0:
        return None
    boss = bool(data.get("boss"))
    pack = data.get("pack") or {}
    pack_spans = pack.get("spans") or []
    # In a fight without a boss the pack reading is the row (issue #66); a
    # series from before it, or one whose pack was never read, draws the
    # one target as before
    pack_only = bool(pack_spans) and not boss
    fight_ms = max(int(span[1]) for span in data["spans"])
    target = str(data.get("target") or "")

    def figures(spans, window, weighted_pen, unit_name=None, flag=False):
        """Intervals clipped to *window* and the figures over the drawn time."""
        out = []
        drawn = 0
        left_ms = 0.0
        lowest = estimate
        no_debuff_ms = 0
        for span in spans:
            s, e, value, names = int(span[0]), int(span[1]), int(span[2]), str(span[3] or "")
            remaining = max(0, estimate - value)
            for window_start, window_end in window:
                a, b = max(s, window_start), min(e, window_end)
                if b <= a:
                    continue
                interval = {"start_ms": a, "end_ms": b, "stacks": remaining, "debuff_pen": value,
                            "debuffs": names, "target": unit_name if unit_name is not None else span[4],
                            "source": ""}
                if flag:
                    interval["pack"] = True
                    # A unit whose armour is not the row's estimate (a solo
                    # dungeon's trash under its boss's scale): the hover says
                    unit_armour = int(span[5] or 0) if len(span) > 5 else 0
                    if unit_armour and unit_armour != estimate and not overridden:
                        interval["unit_armour"] = unit_armour
                out.append(interval)
                drawn += b - a
                left_ms += remaining * (b - a)
                lowest = min(lowest, remaining)
                if not value:
                    no_debuff_ms += b - a
        return {
            "intervals": out, "drawn_ms": drawn,
            "average_left": round(left_ms / drawn) if drawn else estimate,
            "lowest_left": lowest,
            "no_debuff_pct": round(100.0 * no_debuff_ms / drawn) if drawn else 100,
            "window": window, "window_ms": [window[0][0], window[-1][1]] if window else [0, fight_ms],
            "weighted_left": (max(0, estimate - int(weighted_pen)) if weighted_pen is not None else None),
        }

    window = [[int(s), int(e)] for s, e in (data.get("window") or []) if int(e) > int(s)]
    if not window:
        window = [[0, fight_ms]]
    main = figures(data["spans"], window, data.get("weighted_pen"), unit_name=target)
    pack_window = [[int(s), int(e)] for s, e in (pack.get("window") or []) if int(e) > int(s)]
    read = figures(pack_spans, pack_window, pack.get("weighted_pen"), flag=True) if pack_spans else None
    if pack_only:
        shown, intervals = read, read["intervals"]
    else:
        shown = main
        intervals = main["intervals"] + (read["intervals"] if read else [])
        intervals.sort(key=lambda iv: iv["start_ms"])
    kind = str(data.get("kind") or ("instanced" if group.get("instanced") else "overland"))
    if overridden:
        reason = f"The estimate is the Settings' penetration cap, {estimate:,}."
    elif group.get("dummy"):
        reason = _ZONE_EXPLAIN["dummy"]
    elif kind == "solo_dungeon":
        reason = _ZONE_EXPLAIN["solo_boss" if boss else "solo_trash"]
    else:
        reason = _ZONE_EXPLAIN.get(kind, _ZONE_EXPLAIN["overland"])
    row = {"name": ARMOUR_ROW, "estimate": estimate,
           # Short enough for the strip's label column: the hover and the
           # click say the first figure is an estimate and why, and the
           # second the armour left on average (#137)
           "label": f"{ARMOUR_ROW} {estimate:,} · {shown['average_left']:,}",
           "scope": "boss" if boss else "mobs", "intervals": intervals, "stacks_max": estimate,
           "game_cap": ENEMY_ARMOUR_CAP if estimate > ENEMY_ARMOUR_CAP else None,
           "average_left": shown["average_left"], "lowest_left": shown["lowest_left"],
           "no_debuff_pct": shown["no_debuff_pct"],
           "window": shown["window"], "window_ms": shown["window_ms"],
           "drawn_ms": shown["drawn_ms"], "fight_ms": fight_ms, "weighted_left": shown["weighted_left"],
           "kind": kind, "target": target, "final_boss_armour": data.get("final_boss_armour"),
           "pack_only": pack_only,
           "explain": f"{reason} {_ROW_EXPLAIN}" + (f" {_PACK_EXPLAIN}" if read else "")}
    if read:
        # The pack reading's own figures: the whole row's in a fight without
        # a boss, the paler stretches' beside the boss's otherwise
        row.update({"pack_units": int(pack.get("units") or 0), "pack_window": read["window"],
                    "pack_window_ms": read["window_ms"], "pack_drawn_ms": read["drawn_ms"],
                    "pack_average_left": read["average_left"], "pack_lowest_left": read["lowest_left"],
                    "pack_no_debuff_pct": read["no_debuff_pct"],
                    "pack_weighted_left": read["weighted_left"]})
    return row


# ---- the timeline's Crit damage row ----

_CRIT_EXPLAIN = ("The bar is the critical damage the group added each second to the hits landing "
                 "then: Major Force, Minor Force and Lucent Echoes on the players who dealt them, "
                 "the Brittles and Elemental Catalyst on their target. "
                 f"A full bar is {CRIT_ROW_FULL} points, from the {CRIT_BASE}% everyone has to the "
                 f"{CRIT_CAP}% cap. What a player has of their own (passives, sets, the mundus "
                 "stone, Above and Beyond) is not in it.")


def crit_row(group: dict | None, players: Iterable[dict] | None, options: dict | None = None) -> dict | None:
    """The buff timeline's row for the critical damage the group added
    (issue #427), from a fight entry's group part (fight_fields' 'crit') and
    its player rows, whose 'pen_crit' says what each source gave them and
    how near their cap they were. *options* are the Settings', for the
    Champion Point stars a player is assumed to have.

    Shaped as armour_row's: a label 'Crit damage +55%' with the average over
    time, the scope word ('boss' or 'mobs'), intervals with 'stacks' the
    points and 'parts' what gave them, 'stacks_max' the points of a full
    bar, 'window', 'window_ms', 'drawn_ms' and 'explain'. For the click:
    'average' and 'highest'; 'weighted', the average weighed by the damage
    dealt, and 'sources', what each effect gave of it, the most first
    ({'name', 'average', 'full', 'damage_pct'}, the last the share of the
    damage it was up for); 'at_cap_pct', the share of the damage dealt with
    the player's critical damage at their own cap or over it, where another
    point adds nothing; and 'raised_cap', the players whose cap is above
    CRIT_CAP ({'cap', 'players', 'damage_pct'}, Above and Beyond's holders),
    None without one. 'weighted' and 'at_cap_pct' are None when no player's
    damage is known. None for an entry without the series: a solo fight, or
    one recorded before it."""
    data = (group or {}).get("crit")
    if not data or not data.get("spans"):
        return None
    window = [[int(s), int(e)] for s, e in data["window"]]
    total = at_cap = raised = raised_players = 0
    cap = CRIT_CAP
    gave: dict[str, float] = {}
    for player in players or ():
        own = player.get("pen_crit") or {}
        damage = own.get("damage") or 0
        if damage <= 0:
            continue
        totals = player_totals(own, group, options)
        static = CRIT_BASE + totals["static_crit"][FRONT]
        total += damage
        at_cap += sum(dealt for added, dealt in own.get("crit_hist") or () if static + added >= totals["crit_cap"])
        if totals["crit_cap"] > CRIT_CAP:
            cap = max(cap, totals["crit_cap"])
            raised += damage
            raised_players += 1
        for source in own.get("sources") or ():
            if source["name"] in CRIT_ROW_VALUES and source["crit"]:
                gave[source["name"]] = gave.get(source["name"], 0.0) + source["crit"] * damage
    average = float(data["average"])
    return {"name": CRIT_ROW, "label": f"{CRIT_ROW} +{round(average)}%",
            "scope": "boss" if data.get("boss") else "mobs",
            "intervals": [{"start_ms": s, "end_ms": e, "stacks": points, "parts": parts, "source": "", "target": ""}
                          for s, e, points, parts in data["spans"]],
            "stacks_max": CRIT_ROW_FULL, "window": window, "window_ms": [window[0][0], window[-1][1]],
            "drawn_ms": sum(e - s for s, e in window),
            "average": average, "highest": data["highest"],
            "weighted": round(sum(gave.values()) / total, 1) if total else None,
            "sources": [{"name": name, "average": round(points / total, 1), "full": CRIT_ROW_VALUES[name],
                         "damage_pct": round(100.0 * points / total / CRIT_ROW_VALUES[name])}
                        for name, points in sorted(gave.items(), key=lambda item: -item[1])],
            "at_cap_pct": round(100.0 * at_cap / total) if total else None,
            "raised_cap": ({"cap": cap, "players": raised_players, "damage_pct": round(100.0 * raised / total)}
                           if raised_players else None),
            "explain": _CRIT_EXPLAIN}


# ---- reading the histograms, with any static part and cap ----

def effective_pen(pen_hist: list[list], static: float, cap: int,
                  per_status: float = 0.0) -> dict:
    """Damage-weighted figures from a penetration histogram: 'effective'
    (each second capped), 'average' (uncapped), 'over_pct' (share of damage
    dealt over the cap), 'status' (mean status effects on the target),
    'damage'. Combat Metrics' row 5 and row 6."""
    total = capped = raw = over = status_sum = 0.0
    for g, status, damage in pen_hist:
        value = static + g + per_status * status
        total += damage
        capped += min(value, cap) * damage
        raw += value * damage
        status_sum += status * damage
        if value > cap:
            over += damage
    if total <= 0:
        return {"effective": None, "average": None, "over_pct": None, "status": 0.0, "damage": 0}
    return {"effective": capped / total, "average": raw / total,
            "over_pct": 100.0 * over / total, "status": status_sum / total, "damage": int(total)}


def effective_crit(crit_hist: list[list], static: float, cap: int) -> dict:
    """The same for critical damage, *static* being the base 50 plus the
    player's own rows."""
    total = capped = raw = over = 0.0
    for g, damage in crit_hist:
        value = static + g
        total += damage
        capped += min(value, cap) * damage
        raw += value * damage
        if value > cap:
            over += damage
    if total <= 0:
        return {"effective": None, "average": None, "over_pct": None, "damage": 0}
    return {"effective": capped / total, "average": raw / total,
            "over_pct": 100.0 * over / total, "damage": int(total)}


def player_totals(player_pc: dict | None, fight_pc: dict | None,
                  options: dict | None) -> dict | None:
    """A player's figures with the Settings applied, for any reader: the
    assumed Champion Point rows, the static sums per bar with them added,
    the caps, Force of Nature's per-effect value, and the effective figures
    over the player's damage ('pen' and 'crit', see effective_pen and
    effective_crit, computed on the front bar's static part, which under
    Oakensoul Ring is the bar in use's: player_rows). None when the entry
    carries no figures at all (one built before them)."""
    data = player_pc or {}
    group = fight_pc or {}
    if not data and not group:
        return None
    options = dict(options or {})
    instanced = bool(group.get("instanced"))
    cap_setting = options.get("cap", "auto")
    if cap_setting in (None, "", "auto"):
        # The fight's own figure (a solo dungeon's boss 27,300; every entry
        # carries it), the zone's when an entry predates it
        cap = int(group.get("cap") or pen_cap(instanced))
    else:
        cap = pen_cap(instanced, cap_setting)
    crit_cap = int(data.get("crit_cap") or CRIT_CAP)
    assumed = assumed_rows(options, instanced, group.get("group_size"))
    static_pen = [float(v) for v in (data.get("static_pen") or [0, 0])]
    static_crit = [float(v) for v in (data.get("static_crit") or [0, 0])]
    for row in assumed:
        for bar in (FRONT, BACK):
            static_pen[bar] += (row.get("pen") or [0, 0])[bar]
            static_crit[bar] += (row.get("crit") or [0, 0])[bar]
    per_status = (float(options.get("force_of_nature_per_effect") or FORCE_OF_NATURE_PER_EFFECT)
                  if options.get("force_of_nature") else 0.0)
    pen = effective_pen(data.get("pen_hist") or [], static_pen[FRONT], cap, per_status)
    crit = effective_crit(data.get("crit_hist") or [], CRIT_BASE + static_crit[FRONT], crit_cap)
    return {"assumed": assumed, "static_pen": static_pen, "static_crit": static_crit,
            "cap": cap, "crit_cap": crit_cap, "per_status": per_status, "instanced": instanced,
            "pen": pen, "crit": crit}


# A source that gave less than this on average would be drawn as nothing:
# half of the last digit the tab writes
CAP_BAR_LEAST = {"pen": 0.5, "crit": 0.05}


def cap_bar(player_pc: dict | None, fight_pc: dict | None, totals: dict | None, stat: str) -> dict | None:
    """The figures of one section's bar against its cap (issue #367),
    *stat* 'pen' or 'crit' and *totals* player_totals' of the same player:
    {'segments', 'cap', 'effective', 'average', 'bar'}, the last the bar of
    the player's own part ("front" or "back"); None without damage to weigh
    by or on an entry built before the sources were kept.

    The segments run from zero to the average: every character's base
    (critical damage alone), the buffs on the player, the target's debuffs,
    Force of Nature where Settings assumes it, then the player's own part on
    the front bar, which the effective figure is computed on (the bar in use
    under Oakensoul Ring: player_rows). Each is
    {'name', 'group' ('base', 'own', 'buff' or 'debuff'), 'value'}; a buff's
    or a debuff's has 'full' (what it gives while up), 'uptime_pct',
    'damage_pct', 'via' and 'casters' too, Force of Nature's 'each' and
    'effects' (its value for a status effect, and how many there were on
    average), and the own part 'parts', its rows as (name, value, whether
    it is assumed). Force of Nature is not in the own part, since the totals
    under the table leave it out of theirs.

    An own part below zero has no length to draw: Malacath's Band of
    Brutality takes 50% critical damage away. It is one piece with the base
    then, 'Base and own', as the totals under the table have the two, and no
    piece at all when nothing is left of them."""
    data, group = player_pc or {}, fight_pc or {}
    if not totals or not totals[stat].get("damage") or data.get("sources") is None:
        return None
    segments = []
    parts = [(row["name"], row[stat][FRONT], row.get("kind") == "assumed")
             for row in list(data.get("rows") or []) + totals["assumed"]
             if row.get(stat) and row[stat][FRONT] and not row.get("when") and not row.get("measured")]
    own = totals["static_" + stat][FRONT]
    if stat == "crit" and own < 0:
        if CRIT_BASE + own >= CAP_BAR_LEAST[stat]:
            segments.append({"name": "Base and own", "group": "base", "value": CRIT_BASE + own,
                             "parts": [("Base", CRIT_BASE, False), *parts]})
    elif stat == "crit":
        segments.append({"name": "Base", "group": "base", "value": CRIT_BASE})
    for on, kind, rows in (("player", "buff", data.get("buffs")), ("target", "debuff", group.get("debuffs"))):
        by_name = {row["name"]: row for row in rows or []}
        for source in data["sources"]:
            row = by_name.get(source["name"])
            if source["on"] != on or row is None or source[stat] < CAP_BAR_LEAST[stat]:
                continue
            segments.append({"name": source["name"], "group": kind, "value": source[stat],
                             "full": row.get(stat), "uptime_pct": row.get("uptime_pct") or 0,
                             "damage_pct": source["damage_pct"], "via": row.get("via") or "",
                             "casters": row.get("casters") or []})
    effects = totals["pen"].get("status") or 0.0
    if stat == "pen" and totals["per_status"] * effects >= CAP_BAR_LEAST[stat]:
        segments.append({"name": "Force of Nature", "group": "own", "value": totals["per_status"] * effects,
                         "each": totals["per_status"], "effects": effects})
    if own > 0:
        segments.append({"name": "Own", "group": "own", "value": own, "parts": parts})
    return {"segments": segments, "cap": totals["cap" if stat == "pen" else "crit_cap"],
            "effective": totals[stat]["effective"], "average": totals[stat]["average"],
            "bar": data.get("only_bar") or BAR_NAMES[FRONT]}


def cap_shares(player_pc: dict | None, fight_pc: dict | None, options: dict | None) -> dict | None:
    """The figures a player's row shows: how much of each cap their effective
    penetration and critical damage reached over this fight's damage, as
    whole percentages ('pen_pct', 'crit_pct', never above 100 since each
    second is capped), with the figures behind them ('pen', 'pen_cap',
    'pen_over_pct', 'crit', 'crit_cap', 'crit_over_pct'). None for a player
    with no damage to weigh, or an entry without the figures."""
    totals = player_totals(player_pc, fight_pc, options)
    if totals is None or not totals["pen"].get("damage"):
        return None
    pen, crit = totals["pen"], totals["crit"]
    return {"pen_pct": round(100.0 * pen["effective"] / totals["cap"]) if totals["cap"] else 0,
            "crit_pct": round(100.0 * crit["effective"] / totals["crit_cap"]),
            "pen": pen["effective"], "pen_cap": totals["cap"], "pen_over_pct": pen["over_pct"],
            "crit": crit["effective"], "crit_cap": totals["crit_cap"],
            "crit_over_pct": crit["over_pct"]}


def assumed_rows(options: dict | None, instanced: bool, group_size: str | None = None) -> list[dict]:
    """The Champion Point rows the Settings ask for, as source rows marked
    assumed; Force of Nature is handled by the reader from the histogram.
    *group_size* is the fight's ('solo', 'small', 'large' or None when
    unknown, which assumes): a star with 'group_sizes' is left out in the
    others. *instanced* is kept for a star that may one day need it."""
    options = options or {}
    rows = []
    for key, star in ASSUMED_STARS.items():
        if not options.get(key):
            continue
        sizes = star.get("group_sizes")
        if sizes and group_size is not None and group_size not in sizes:
            continue
        row = _row(star["name"], star["source"], "assumed",
                   _pair(star["pen"]) if star.get("pen") else None,
                   _pair(star["crit"]) if star.get("crit") else None, "assumed, not in the log")
        rows.append(row)
    return rows
