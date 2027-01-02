# Damage and mitigation formulas

How the game turns a skill and a set of buffs into the number on a hit, and how a player's defences shrink the hits they take. Both formulas are the ones players usually quote, corrected where encounter logs say otherwise. They are written down here so the app can later assess and compare builds with them.

ZeniMax has never published either formula. What follows was checked against pairs of hits in real logs: two hits of one skill, by one attacker on one target, a moment apart, that differ in exactly one buff or debuff. The hit with it divided by the hit without it is that effect's factor on a hit. Damage in ESO is close to exact arithmetic, so two hits with nothing changed between them are often identical. A factor that comes back as a round number therefore says a lot about the formula's shape. Each claim below says how it was checked:

- **measured**: read from pairs of hits in the logs, or from the hits of the controlled test.
- **consistent**: the logs agree with it, but do not pin it down alone.
- **not checked**: someone else's figure (the community's, ZeniMax's, or an assumption the app makes) that the logs could not test.

The damage-dealt checks come from the buff paper ([*Which ESO PvE group buffs and debuffs add the most DPS?*](https://esologtail.com/research/group-buff-values/), version 0.8: 406 logs, about 5 million pairs of player hits on monsters), plus further cuts of its data made for this guide. The mitigation checks come from a scan made for this guide of monster hits on players in 409 logs, and for Aegis from a later one of 395 of them. All cover game versions 11.2 to 12.1 (January to December 2026). What resistance, Minor Aegis and a few other reductions are worth comes from a [controlled test in the game](#how-these-were-checked) on version 12.1: one world boss, two characters, the character sheet noted. [How these were checked](#how-these-were-checked) has the detail.

## Damage a player deals to a monster

```
Damage = (a × MaxResource + b × Power + c)                                  the skill's base
       × (1 + DamageDone)                                                    the attacker's damage-done sum
       × (1 + DamageTaken)                                                   the target's damage-taken sum
       × (1 + min(CritDamage, CritCap))                                      critical hits only
       × (1 − min(max(0, Resistance − Penetration), 25,000) / 50,000)        the target's armour
```

| Term | What goes in it | Check |
|---|---|---|
| **MaxResource** | The larger of maximum Magicka and maximum Stamina. Since Update 33 (2022), ZeniMax says almost every player skill scales off the higher of the two pools and the higher of the two powers. | **Measured** that hits scale with the pools: the war horn raises both by 10% and multiplies a hit by ×1.0229 over 5,488 pairs in large groups. That the larger pool is the one used is ZeniMax's statement, **not checked**. |
| **Power** | Weapon Damage or Spell Damage, whichever is higher. Since 12.1 the game has only Brutality and Savagery, each covering both kinds (Sorcery and Prophecy are gone). Before 12.1 a Brutality and a Sorcery of one rank were one buff: with one standing, the other added nothing. Major and Minor Courage, Powerful Assault, Pearlescent Ward, Aura of Pride and Resonating Glyphic add flat amounts. The glyphic's changes while it stands (paper section 4.10). | **Measured.** Before 12.1, Minor Brutality or Minor Sorcery reads ×1.0000 over 9,340 pairs when the other already stands. The Major pair reads the same: Major Sorcery over 1,437 pairs with Major Brutality standing, and the other way round over 188. Major Courage (+430) reads ×1.061 on normal hits. Whether the percentage buffs also multiply the flat ones is **not checked**. |
| **a, b, c** | Fixed for each skill. *b* is about 10.5 × *a* for most skills, so 10.5 points of the larger pool are worth one point of power. Some skills differ, and *c* is a constant that some skills have. | **Consistent.** Horn and Major Courage pairs from 95 players put *b*/*a* at 11.7 per player at the median (middle half 9.9 to 13.7). That assumes the percentage buffs multiply Courage by 1.2; between 1.0 and 1.4 the median runs from 14.0 to 10.0. The resource term was about a quarter of a hit's base: the horn's ×1.0229 for 10% more pool makes it 23%, and over the 4,144 horn pairs whose hit grew it was 28% at the median (middle half 21% to 44%), at a median larger pool of 30,700. Per-skill coefficients are in UESP's mined skill data. Some hits barely move with power: dual-wield light attacks (×1.0000 for Major Courage over 548 pairs), Bash, the status effects' own ticks and some procs. |
| **DamageDone** | One sum of the attacker's damage-done bonuses: Major and Minor Berserk, Major Slayer, and presumably Minor Slayer, the Champion Point stars, passives and set bonuses too. Each counts only on the hits it covers (direct, damage over time, area, single target). | **Measured** that Major Berserk, Minor Berserk and Major Slayer share one sum. Minor Slayer was not tested. Within one player in one fight, a standing damage-done buff makes another read smaller: Major Berserk by 0.49 points [0.22, 0.74] with Major Slayer, Major Slayer by 0.73 [0.59, 0.85] with Major Berserk, Minor Berserk by 0.37 [0.29, 0.44] with Major Slayer, Major Slayer by 0.36 [0.27, 0.48] with Minor Berserk, and Minor Berserk by 0.34 [0.16, 0.47] with Major Berserk. Separate multipliers predict 0. One sum predicts 0.3 to 0.6 points, computed from each buff's factor without the other. The sixth comparison, Major Berserk with Minor Berserk, reads 0.26 smaller, but its interval [−0.16, 0.54] takes in 0, so it cannot tell the two apart. That the player's other bonuses are in the sum is **consistent**: each buff reads about three quarters of its tooltip (Major Slayer's 10% reads ×1.071 to ×1.075), as it would if it joined a sum already holding 33 to 41 points. The sum itself was not measured. |
| **DamageTaken** | A second sum, on the target: Major Vulnerability (10%), Minor Vulnerability (5%) and Touch of Z'en (1% for each damage over time effect that its wearer has on the target, up to 5%; Burning, Poisoned and Hemorrhaging count). It multiplies the damage-done sum and does not join it. Other "damage taken" debuffs on a monster presumably go here too. | **Measured** for these three. Major Vulnerability reads ×1.1001 over 2,072 pairs with Minor Vulnerability absent, and ×1.0950 over 8,668 pairs with it standing, where one sum gives 115/105 = ×1.0952. Within one player in one fight, a standing Major Slayer moves Major Vulnerability by −0.03 points [−0.16, +0.01], and a standing Minor Berserk by +0.00 [−0.03, +0.03]. The other way round, a standing Major Vulnerability lowers Major Slayer by 0.03 [−0.02, 0.20] and Minor Berserk by 0.03 [0.00, 0.10]; one sum would give about 0.5 and 0.3. With both Vulnerabilities standing, one more damage over time effect under Touch of Z'en is worth 0.84% of a hit [0.83, 0.84] over 7,224 pairs. One sum gives 0.84%, and a multiplier of its own would give 0.97% (paper section 4.11). Other damage-taken debuffs are **not checked**. |
| **CritDamage** | 50% base, plus the player's own sources, plus the group's: Major and Minor Force, Lucent Echoes, and on the target Major and Minor Brittle and the Elemental Weaknesses or Catalyst. All of it is one pool. | **Measured.** Players reach 73% at the median on their own, base included (51 to 92 for the middle 80%), and the holders of Above and Beyond 97%. Group sources add points to that pool, not a multiplier each: Major Force reads ×1.115 with under 10 other points on the hit and ×1.027 with 40 to 55. **Near the cap the formula promises a little more than the hits show.** With 40 to 55 other points on the hit, the critical damage effects together read ×1.021 at the median over 15,467 pairs, where a fit of one pool with a hard cap said ×1.044 (paper section 5.4). By the mean over the pairs, each counted the same, the gap is about 1 point: ×1.025 to ×1.027 against ×1.034 to ×1.041, by how a player's own critical damage is estimated. With 10 points or more of room under the cap the formula holds, to within 0.3 points, for the holders of Above and Beyond too. `src/pen_crit.py` sums the sources. |
| **CritCap** | 125%. By the game's text, 155% for a player with the Nightblade Class Mastery Above and Beyond (ability 263605 in `PLAYER_INFO`). The mastery changes two terms: it also gives its holder 25 points of **CritDamage**. | **Measured** for 125%: in large groups, 44% of critical pairs with over 50 group points sit within 1.5 points of it. **Measured by holder** for 155%: 105 players held the mastery in the paper's logs, all in versions 12.0 and 12.1. Three quarters of their critical pairs read 130% or more, against about one in twenty-five for everyone else. 96% of the pairs within 1.5 points of 155% are theirs, but 16% of their pairs in large groups read above 156.5%, which remains unexplained (paper section 5.4). The paper's value model now uses the holders' 155% cap and holder-specific own critical damage (section 5.2). |
| **Resistance** | 18,200 for the bosses and mobs of dungeons, trials and arenas, which by itself takes 36.4% off a hit. The app also assumes 9,100 overland, and 27,300 for every solo dungeon boss (its labels note that the final boss has 36,400). | **Consistent** for 18,200: it is the community's figure, and the pairs fit it. What they measure is the resistance left after the player's own penetration, not 18,200 itself. The overland and solo-dungeon figures are **not checked** (`src/pen_crit.py`, user guide). |
| **Penetration** | The attacker's own penetration, plus the armour debuffs on the target (Major Breach 5,948, Minor Breach 2,974, Crusher 2,108 Infused, Roar of Alkosh up to 6,000, by its wearer's Weapon Damage, and the rest), plus Exploitation since 12.1: a Dark Magic skill, cast by a player who has the passive, gives the whole group 2,974 for 20 seconds (10 at the passive's first rank). Penetration past the target's resistance does nothing. | **Measured.** Each source loses value as the resistance runs out. In large groups, Major Breach reads ×1.164 where the other debuffs and Exploitation had taken under 2,000 and ×1.046 where they had taken 11,000 to 14,000. Exploitation reads ×1.073 where the target had 2,974 or more left (444 pairs) and ×1.001 where it had none (629 pairs). |
| **50,000** | 500 resistance per 1% of damage against monsters. | **Measured.** Of nine constants tried, the fit to the armour-debuff pairs prefers 50,000: mean misfit 0.0207, against 0.0209 at 48,000 and at 52,000, and 0.0262 at 66,000. At 66,000, Major Breach could be worth at most ×1.124 even with no other penetration on the hit, and it reads ×1.164. |
| **25,000** | The game caps an enemy's armour at 25,000, which is 50% at this constant. It matters only for armour above 25,000, which means the solo dungeon bosses. | **Not checked.** Hyperioxes' solo dungeon guide gives it as a 50% reduction. The app names it and draws it as a line across the Armour row, but cuts no figure at it. |

Two more rules decide which buffs a hit gets:

- **Buffs are read when the hit lands, not when it is cast.** A damage over time put down without a buff gains it as soon as the buff arrives: ticks that differ in Major Courage only at the hit read ×1.057 over 13,246 pairs, and ticks that differ only at the cast read ×1.0000. Two exceptions were found, Barbed Trap and Fulminating Rune, whose damage is fixed at the cast.
- **For an average hit, weigh critical hits by critical chance.** A hit's expected size is the normal hit × (1 + CritChance × min(CritDamage, CritCap)), with the critical damage as a fraction. Minor Savagery adds 1,314 critical rating, which is 6 points of chance. Before 12.1, Minor Prophecy was one buff with it.

### What differs from the formula usually quoted

The version quoted to us is: base × (1 + DamageDone%) × (1 + CritDamage%) × (1 − (Resistance − Penetration) / 66,000), with 660 resistance per 1% and a 50% cap. The logs disagree in three places:

1. **Against monsters it is 500 resistance per 1%, not 660.** A trial boss's 18,200 takes 36.4% off a hit, not 27.6%. So each 1,000 penetration gives back 2% of what the hit would be without armour, not 1.5%. Measured against the hit as it lands, that is about half as much again as the 660 rule says while all 18,200 are left (+3.1% against +2.1%), and about a third more when little is left. Hyperioxes' enemy armour cap of 25,000 at 50% implies the same 500 per 1%.
2. **Vulnerability needs a bracket of its own.** The quoted version has none. Major Vulnerability reads its full 10% on a hit (9.5% with Minor Vulnerability up), while a damage-done bonus of the same size reads about 7%.
3. **The critical cap is not always 125%.** It is 155% with Above and Beyond, which also gives its holder 25 points of critical damage.

The quoted version also leaves two points implicit. Penetration past the target's resistance does nothing, so the bracket has a floor at zero. The 50% cap is the 25,000 cap on an enemy's armour, which only solo dungeon bosses exceed.

## Damage a player takes from a monster

```
Damage taken = Incoming × (1 + the attacker's DamageDone)                 Maim counts negative here
             × (1 − min(max(0, Resistance − 100 − Penetration), 33,000) / 66,000)
             × (1 + 0.01 × light pieces)          Physical, Poison, Disease and Bleed damage
             × (1 − 0.01 × heavy pieces)          the same four
             × (1 − 0.10) if Major Protection     × (1 − 0.05) if Minor Protection
             × (1 − 0.20) if Major Evasion        × (1 − 0.10) if Minor Evasion    (area attacks)
             × (1 − 0.10) if Major Aegis          × (1 − 0.05) if Minor Aegis      (hits by monsters; the two together: not checked)
             × (1 + DamageTaken)                  increases such as Vulnerability: not checked on players
             × (1 − r) for each other reduction   Champion Points, passives, sets: see the table
             × (1 − Block%)                       while blocking
             × (1 − BattleSpirit%)                PvP only
then a damage shield absorbs from what is left.

Total mitigation = 1 − Damage taken / Incoming
```

In the open world, Incoming already holds the character's Challenge Difficulty (×1, ×2, ×4 or ×7, see the table).

Every bracket multiplies the others, except perhaps the armour pieces and Minor Aegis (see the table), so reductions give diminishing returns. Two separate 20% reductions leave 0.8 × 0.8 = 64% of the hit, which is 36% mitigation, not 40%.

The two sides do not mirror each other. On a monster, Major and Minor Vulnerability add up into one sum. On a player, Major and Minor Protection multiply, and so do Major and Minor Evasion. Both are measured. Nor is the resistance constant the same: 50,000 for a monster's armour, 66,000 for a player's.

| Term | What goes in it | Check |
|---|---|---|
| **The attacker's DamageDone** | The monster's damage-done sum. Major Maim (−10%) and Minor Maim (−5%) on the monster go into it, so together they make ×0.85. | **Measured.** Major Maim reads ×0.9000 and Minor Maim ×0.9501. With Minor Maim standing, Major Maim reads exactly ×0.8947 (= 0.85/0.95) in 143 pairs and ×0.9000 in 1. With Major Maim standing, Minor Maim reads exactly ×0.9444 (= 0.85/0.90) in 57 pairs and ×0.9500 in none. With Major Protection standing on the player, Major Maim still reads ×0.9002 (51 pairs) and Minor Maim ×0.9500 (148 pairs): Maim and Protection multiply. |
| **Resistance** | Physical Resistance against Physical, Bleed, Poison and Disease damage, and Spell Resistance against Magic, Fire, Cold and Shock, in each case after the attacker's penetration. Some attacks ignore it: Oblivion damage, and some boss mechanics. | **Measured** for Physical damage: a straight line from 0 up to the cap. In the controlled test one attack gives the same line at 0, 2,480, 13,077 and 19,025 resistance, to within 1 point of damage. **Consistent** in the logs: with the other Resolve absent, Major Resolve (+5,948) takes 0.123 off a hit at the median (818 pairs) and Minor Resolve (+2,974) takes 0.060 (638 pairs), about half as much. Cold, Bleed, Oblivion and untyped damage are left out, and these are medians over different players. **Measured** that some attacks ignore resistance: on cold-damage pairs Major Resolve reads exactly ×1.000 in 61% of 647 pairs, nearly all of them one trial mechanic, Frigid Cold (ability 116584). Which resistance meets which damage type, and Oblivion damage, are the community's, **not checked**. |
| **66,000** | 660 resistance for each 1%. The character sheet uses the same figure for its percentages. | **Measured.** By the controlled test against one world boss: with the constant and the penetration left free, every hit fits within 1 point of damage only for 65,990 to 66,055. The logs of dungeons and trials did not settle it, since they give neither the players' resistance nor the monsters' penetration: fitting each player's resistance to their Resolve pairs (1,296 pairs from 94 players) came out best at 55,000, but only slightly (misfit +1.1 for 66,000, on a total of 60.0). One thing there is left unexplained: of the 13 players with 10 or more Major Resolve pairs while Minor Resolve was absent, 2 read lower than 66,000 allows. Effects that the scan does not follow could account for it. |
| **The 50% cap** | Resistance takes at most half off a hit. That point is 33,100 on the character sheet, plus whatever penetration the attacker has beyond the 100 (the next row). Above it the sheet still counts on: it shows 52.2% for 34,452. | **Measured.** From 25,530 to 34,452 resistance, three attacks each read ×0.8134. The cap gives ×0.8134, and no cap would give ×0.7801. So 50.00% was taken off, to within 0.01. Only one amount above the cap was tested. |
| **The 100, and Penetration** | The first 100 points of resistance do nothing. Beyond that, a monster's own penetration. | **Measured** for the 100, against one world boss (90 to 104 in the same fit). That it holds for every attacker, and is not this boss's own penetration, is **not checked**. The SuperStar add-on takes the same 100 off in its formula. The game's own character sheet does not: it shows 52.2% for 34,452, which is 34,452 / 660. What penetration other monsters have, such as those of dungeons and trials, is **not checked**. |
| **Armour pieces** | By the game's text, each light piece adds 1% to the damage taken from Martial attacks (Physical, Poison, Disease and Bleed), and each heavy piece takes some off, 1% by the community's figure. Against Magical attacks it is the other way round. | **Measured** for one light piece: +1% (+0.96% to +1.02% with it left free in the fit). **Consistent** for seven heavy pieces at −7%. Whether they multiply Minor Aegis is open. One light piece with Minor Aegis read ×0.9600, their sum, and not ×0.9595 (14,647, where the product gives 14,638). Seven heavy pieces with it fit the product and not the sum, but only if the other character was on Seasoned (the next row). Each is one set of gear. The difference is under 1% of a hit, and the formula above uses the product for both. Magical attacks are **not checked**. |
| **Challenge Difficulty** | A setting of each character's own, part of Incoming: ×1 on Adventurer, and by the game's text +100% damage taken on Seasoned, +300% on Master and +600% on the highest. It applies to monsters in the open world, public dungeons, delves and story instances, and not in dungeons, trials, arenas, the Infinite Archive or PvP. | **Consistent.** A character on Master took 2.000 times what the other took from two attacks, once resistance, Minor Aegis, seven heavy pieces and the two Champion Point stars below are taken out. That fits Seasoned for the other, whose setting was not noted. If it was on Seasoned, the setting multiplies Minor Aegis, which reads exactly ×0.95 on that character. |
| **Protection** | Major Protection −10% and Minor Protection −5%, **each its own multiplier**. Together they make ×0.90 × ×0.95 = ×0.855, not ×0.85. | **Measured.** Major Protection reads ×0.9000 over 1,404 pairs and Minor Protection ×0.9499 over 1,994. With Minor Protection standing, Major Protection reads exactly ×0.9000 in 84 pairs and ×0.8947 in none. With Major standing, Minor reads exactly ×0.9500 in 84 pairs and ×0.9444 in 1. The commonest reading is the tooltip exactly: 207 of the 477 Major Protection pairs with Minor absent and no shield. The rest scatter around it (middle half ×0.872 to ×0.901). So for those players no other reduction they carry shares Protection's sum. |
| **Evasion** | Major Evasion −20% and Minor Evasion −10%, against area attacks, **each its own multiplier** like Protection. | **Measured** for the values and the multiplying. Major Evasion reads exactly ×0.8000 in 42 of the 340 pairs without a shield, and Minor Evasion exactly ×0.9000 in 56 of 695. With Minor Evasion standing, Major Evasion reads exactly ×0.8000 in 75 of 458 pairs, shielded hits included, and ×0.7778 (= 0.70/0.90) in none. With a Protection standing at both hits, Major Evasion still reads exactly ×0.8000 in 33 of 226 pairs, shielded hits included. **Consistent** for area attacks only: 93 of those 340 pairs read exactly ×1.000, which fits attacks that are not area attacks. That was not checked attack by attack. |
| **Aegis** | Minor Aegis −5% and Major Aegis −10%, against monsters only. Minor Aegis is **not in one sum with Protection or Maim**. It is common: 21 sets give it for three pieces, and Oakensoul Ring gives it too. | **Measured** for Minor Aegis's 5%: with three pieces of jewellery that give it and nothing else worn, a hit goes from 16,126 to 15,320, ×0.9500 (within 0.0001). **Measured** that Minor Aegis shares no sum with Protection or Maim. With it standing at both hits, Major Protection reads exactly ×0.9000 in 154 of 348 pairs and ×0.8947 (= 0.85/0.95, one sum) in none. Minor Protection reads exactly ×0.9500 in 255 of 635 and ×0.9474 (= 0.90/0.95) in 5, which is chance: with Minor Aegis not listed it does so in 7 of 775. Major Maim reads exactly ×0.9000 in 91 of 176 and ×0.8947 in none. In these pairs the other Protection, or the other Maim, and Major Aegis are absent; shielded hits are included. **Consistent** for Major Aegis's 10%: the median is ×0.901 over only 33 pairs (17 players at most, 4 logs), 5 of them exactly ×0.9000. **Not checked**, two points. Whether it multiplies Evasion: with it standing, Minor Evasion reads exactly ×0.9000 in only 2 of 237 pairs, against 58 of 406 with it not listed. The one-sum value ×0.8947 never comes up, and the reason is not known. And whether Major Aegis multiplies Minor Aegis, Protection or Maim. |
| **Other reductions** | Sets, Champion Points and passives, each its own multiplier. | **Measured** for Lucent Echoes, which takes 20% off damage from monsters at half health or less: on one bar all 18 such hits read ×0.800, and all 20 above half health ×1.000. Minor Aegis stood the whole time, so the two multiply (one sum would give ×0.789). **Consistent** for two Champion Point stars. Duelist's Rebuff takes 6% off single target attacks: against the character without it, the one with it takes ×0.940 as much from Slap as from Tremor, an area attack. Ironclad's 6% off direct damage fits only if the character without it was on Seasoned (the row above on Challenge Difficulty). The rest is **not checked**. |
| **Block** | Blocking stops about two thirds of a hit at the median, from under half to 90% depending on the build. | **Measured.** A blocked hit against an unblocked one of the same attack, nothing else changed (2,738 pairs): the blocked hit kept 31% at the median, so 69% was stopped. 136 of 137 players kept 10% to 55%, stopping 45% to 90%, and one kept nearly all. |
| **Shields** | A damage shield absorbs after everything above. | **Measured** for Protection, Maim and Evasion; for resistance too, in the controlled test: with the absorbed part added back, Slap is 12,590 with a shield and without. For Block it is presumed. With the absorbed part added back, a hit a shield touched gives the same factors: Major Protection ×0.900 with a shield and without (668 and 736 pairs). On hits a shield touched, Major Maim reads ×0.9000 (304 pairs), Minor Maim ×0.9500 (500), and Major Evasion exactly ×0.8000 in 44 of 266. |
| **Battle Spirit** | PvP only. | **Not checked.** The logs hold no PvP. |
| **Vulnerability on a player** | By the rule on monsters, a multiplier above 1. | **Not checked.** There were only 5 pairs to test. Whether it sums with Protection is unknown. |
| **Critical hits** | Monsters almost never crit players. | **Measured.** 11 critical hits among 1,105,157 monster hits on players. |

### What differs from the formula usually quoted

The usual version (the ESO forum thread [*Damage Mitigation: Explanation*](https://forums.elderscrollsonline.com/en/discussion/comment/3962897), updated 21 March 2021) says bonuses of the same kind add up first. Its example is Major and Minor Protection adding to 15% and applying as one ×0.85. The logs disagree in two places:

1. **Major and Minor Protection multiply**, and so do Major and Minor Evasion. Protection is ×0.855, not ×0.85. Summing of the same kind does happen on the attacker's side: Major and Minor Maim add to ×0.85.
2. **Maim belongs to the attacker.** It is a cut to the monster's damage done, in a bracket of its own that multiplies the player's Protection.

The rest is consistent with the logs or untested. One bracket per separate source and diminishing returns are consistent with them. The constant of 66,000 and the 50% cap hold, except that the cap is reached at 33,100 and not at 33,000, or later against a monster with penetration of its own. The penetration of dungeon and trial monsters and Battle Spirit were not tested.

## Using the formulas to compare builds

Every bracket already holds other sources, so each new one adds less than its tooltip says. What one more source is worth depends on what is already there:

| Adding | Multiplies the hit by |
|---|---|
| *x* points of damage done | (1 + *D* + *x*) / (1 + *D*), where *D* is the sum already there |
| *x* points of damage taken on the target | (1 + *V* + *x*) / (1 + *V*) |
| *x* penetration | (1 − min(max(0, *R* − *P* − *x*), 25,000) / 50,000) / (1 − min(max(0, *R* − *P*), 25,000) / 50,000) |
| *x* resistance of the player's own, on a hit they take | (1 − min(max(0, *R* − 100 − *P* + *x*), 33,000) / 66,000) / (1 − min(max(0, *R* − 100 − *P*), 33,000) / 66,000), where *P* is the monster's penetration, which is not known for dungeons and trials |
| *x* points of critical damage, averaged over all hits | (1 + CritChance × min(*C* + *x*, cap)) / (1 + CritChance × min(*C*, cap)), where *C* is the critical damage already there. Near the cap, hits gain a little less than this (see CritDamage above) |
| *x* flat weapon or spell damage | 1 + *b* × *k* × *x* / (*a* × *M* + *b* × *W* + *c*), with the skill's *a*, *b* and *c*, *M* the larger resource pool, *W* the power as the character sheet shows it (percentage buffs included), and *k* the percentage multiplier on power. It assumes the percentage buffs also multiply flat ones, which is not checked. Flat power is worth more to a player with less of their own |

A worked example: a hit with a base of 10,000 on a trial boss, from a player with 30 points of damage done, 6,000 penetration of their own, 110% critical damage and 60% critical chance. Minor Vulnerability and both Breaches are on the boss, leaving 18,200 − 6,000 − 8,922 = 3,278 resistance.

- A normal hit is 10,000 × 1.30 × 1.05 × (1 − 3,278 / 50,000) = 12,755. A critical one is 12,755 × 2.10 = 26,786, and the average hit is 12,755 × (1 + 0.6 × 1.10) = 21,173.
- Major Berserk would add 10 points of damage done: ×1.40/1.30, +7.7%.
- Major Vulnerability would add 10 points of damage taken: ×1.15/1.05, +9.5%.
- Crusher would add 2,108 penetration: +4.5%. Roar of Alkosh at its full 6,000 instead would be +7.0%, the most any penetration can add here, since only 3,278 resistance is left. The other 2,722 does nothing.
- Major Force would add 20 points of critical damage, but 110% + 20 passes the 125% cap, so only 15 count: +5.4% on the average hit. Had the hit already had 120%, only 5 would count: +1.7%. This close to the cap both figures are probably a little too high (see CritDamage above).

And one for a hit taken: a tank with 25,530 resistance, against a monster with no penetration beyond the 100, lets 61.5% of a hit through. Major Resolve would make that 52.5%, ×0.853. Minor Resolve on top reaches the cap at 50%, ×0.953, and the last 1,352 of its 2,974 do nothing.

What the log gives each term, and so what the app can and cannot compute for a player:

| Term | In the log? | Where the app has it |
|---|---|---|
| MaxResource | Yes: every line's unit state carries maximum Magicka and Stamina. | The engine's unit state. |
| Power | No. It could be fitted from a player's pairs of hits (the "what-if model" the buff paper proposes in its section 7, not built), or estimated from gear and buffs. | Not computed. |
| a, b, c per skill | No. UESP's mined skill data has the coefficients. | Not bundled. |
| DamageDone | In part: buffs as effects (Berserk, Slayer), and effect-type Champion Point stars in `PLAYER_INFO`. Stat-type stars never appear. | Tracked effects. The sum itself is not computed. |
| DamageTaken (the target's) | Yes: the Vulnerabilities and Touch of Z'en as effects on the target. Touch of Z'en's share needs a count of its wearer's damage over time effects there. | Tracked effects; Touch of Z'en's `dots` rule makes that count. |
| CritDamage, CritCap | The player's own sources by passive, set and mundus in `PLAYER_INFO`, the group's as effects. Stat-type stars are assumed. | `src/pen_crit.py`. |
| CritChance | Only the buffs (Savagery). A player's own chance can be measured from the share of their hits that crit. | The Damage done tab's *Crit %* is that share, for each ability over the fight. The chance itself, without the buffs, is not computed. |
| Penetration and Resistance | Own penetration from `PLAYER_INFO`, the debuffs as effects on the target, and Exploitation as an effect on the attacker. It takes the id and the game version to find that buff: 62319 or 62320, since 12.1. Before that those two ids are Minor Prophecy, which gives critical chance. The name does not do it: 31389 and 45181 are the passive of the same name, which is not the buff. The target's resistance is assumed by zone. | `src/pen_crit.py`, the Armour row. Exploitation counts in each player's penetration and not in the Armour row, which is the target's armour and the same for every attacker. The app tells the buff from Minor Prophecy by the game version on the log's first line. |
| A player's own resistance | No: armour pieces are in `PLAYER_INFO`, but their values and the Champion Points are not. | Not computed. |
| Challenge Difficulty | No line was found that gives it. So a hit in the open world cannot be compared between two characters. | Not computed. |
| Protection, Evasion, Maim, Block, shields | Yes: effects, `BLOCKED_DAMAGE` and `DAMAGE_SHIELDED` results. | Tracked effects, the Damage taken window. |
| Aegis | Yes, but not Minor Aegis from its effect lines: in about a third of the cases the log has no line for it at all, and after a death it does not write it again. `PLAYER_INFO` lists 147225 for whoever wears three pieces of a set that gives it. Oakensoul Ring gives it under another id, 76618, which is not in that list, so go by the worn ring. Major Aegis is an effect like any other. | Not computed. |

## What each buff and debuff counts for in credited DPS

At the end of a boss fight the engine works out what each tank's and healer's sets and skills added to the others' hits (`src/credit.py`, issue #576), and the Credited DPS tab of a player's window shows it ([the guide](../credited-dps.md)). It uses these values in a simpler form of the formula above:

- The **damage** rows all multiply each other. The formula adds the damage-done buffs into one sum, and the flat weapon and spell damage buffs into another. The difference is small: in groups of five and more, Major Slayer with Major Berserk is ×1.132 here, and ×1.120 to ×1.135 as one sum, on top of the points that make each of them read as it does alone. With all six flat buffs up, from Major Courage to Resonating Glyphic, the product is about 1% above the sum.
- The 25,000 cap on armour is left out. Only solo dungeon bosses have more, and there is nobody else to credit there.

A row's part of the formula says how to read its figures:

- **Armour** is in points of resistance or penetration. **Critical damage** and **damage taken** are in percentage points. Points of one part add up.
- **Damage** is what a hit is multiplied by. These figures are averages from the buff paper, over every hit that had the buff (the *mean factor while up* of its Appendix A), not tooltip values: 430 weapon and spell damage is worth more to a player who has less of it. The players of a small group have less of everything, so most of these buffs have a second figure for groups of two to four.
- **The game's number** is the one in the game's text, where the effect has one. When a patch changes it, the measured figure beside it no longer holds.

| Effect | On | Counts as | Groups of 5 and more | Groups of 2 to 4 | The game's number |
|---|---|---|---|---|---|
| Major Breach | the enemy | armour | 5,948 | 5,948 | 5,948 |
| Minor Breach | the enemy | armour | 2,974 | 2,974 | 2,974 |
| Crusher | the enemy | armour | 2,108 | 2,108 | 2,108 |
| Roar of Alkosh | the enemy | armour | 6,000 | 6,000 | 6,000 |
| Crimson Oath's Rive | the enemy | armour | 3,541 | 3,541 | 3,541 |
| Tremorscale | the enemy | armour | 2,640 | 2,640 | 2,640 |
| Runic Sunder | the enemy | armour | 2,200 | 2,200 | 2,200 |
| Crystal Weapon | the enemy | armour | 1,000 | 1,000 | 1,000 |
| Exploitation | the group | armour | 2,974 | 2,974 | 2,974 |
| Major Force | the group | critical damage | 20 | 20 | 20 |
| Minor Force | the group | critical damage | 10 | 10 | 10 |
| Lucent Echoes | the group | critical damage | 11 | 11 | 11 |
| Major Brittle | the enemy | critical damage | 20 | 20 | 20 |
| Minor Brittle | the enemy | critical damage | 10 | 10 | 10 |
| Flame Weakness | the enemy | critical damage | 5 | 5 | 5 |
| Frost Weakness | the enemy | critical damage | 5 | 5 | 5 |
| Shock Weakness | the enemy | critical damage | 5 | 5 | 5 |
| Elemental Catalyst | the enemy | critical damage | 15 | 15 | 5 |
| Major Vulnerability | the enemy | damage taken | 10 | 10 | 10 |
| Minor Vulnerability | the enemy | damage taken | 5 | 5 | 5 |
| Touch of Z'en | the enemy | damage taken | 4.3 | 2 | 5 |
| Major Courage | the group | damage | ×1.0512 | ×1.0642 | 430 |
| Minor Courage | the group | damage | ×1.0355 | ×1.0375 | 215 |
| Powerful Assault | the group | damage | ×1.0355 | ×1.0444 | 307 |
| Pearlescent Ward | the group | damage | ×1.0190 | ×1.0178 | 180 |
| Major Slayer | the group | damage | ×1.0675 | ×1.0793 | 10 |
| Major Berserk | the group | damage | ×1.0602 | ×1.0694 | 10 |
| Minor Berserk | the group | damage | ×1.0331 | ×1.0369 | 5 |
| Major Brutality or Sorcery | the group | damage | ×1.0888 | ×1.0882 | 20 |
| Minor Brutality or Sorcery | the group | damage | ×1.0477 | ×1.0457 | 10 |
| Minor Savagery or Prophecy | the group | damage | ×1.0435 | ×1.0396 | 1,314 |
| Aggressive Horn's larger pools | the group | damage | ×1.0229 | ×1.0229 | 10 |
| Aura of Pride | the group | damage | ×1.0265 | ×1.0265 | 260 |
| Resonating Glyphic | the group | damage | ×1.0178 | ×1.0178 | 200 |
| Magical Banner | the group | damage | ×1.0276 | ×1.0303 |  |
| Shattering Banner | the group | damage | ×1.0417 | ×1.0417 |  |
| Bright Harbinger | the group | damage | ×1.0406 | ×1.0566 |  |
| Calculated Defense | the group | damage | ×1.0265 | ×1.0301 |  |
| Standard of Might | the group | damage | ×1.0277 | ×1.0359 |  |
| Off Balance | the enemy | damage | ×1.0383 | ×1.0118 |  |
| Heat Shock | the enemy | damage | ×1.0164 | ×1.0354 |  |

- Major Brutality and Major Sorcery are one buff here, and so are the Minor ones, and Minor Savagery and Minor Prophecy. Before 12.1 gave the two one name, the second already added nothing to the first.
- Exploitation counts since version 12.1 and Heat Shock since 11.3. The game used their ids for something else before.
- Some of the game's numbers are the most the effect can give, or change with who brings it. Crusher is 2,108 from an Infused weapon, 1,622 from any other, and more with Torug's Pact. Roar of Alkosh takes off as much as its wearer's Weapon Damage, up to 6,000. Tremorscale grows with its wearer's resistance. Pearlescent Ward gives up to 180, by how many of the group are alive, and Resonating Glyphic up to 200, by the glyphic's health. The app counts Crusher by the glyph on its caster's weapons, the stronger one if they carry two, and 2,108 where the log does not have their build or shows no such glyph in it. It counts 6,000 and 2,640 for everybody who brings Alkosh or Tremorscale. For Alkosh that is what the logs show: in each of 29 logs of large veteran groups with eight pairs or more that could show it, the median pair took off at least 5,690.
- Elemental Catalyst's 15 is a Trial dummy's own debuff, the three weaknesses in one. In a fight each weakness has its row, 5 points each, and nothing comes on top of the three.
- Touch of Z'en gives 1 point for each damage over time effect of its wearer's, up to 5. The fight's record does not count them, so it is taken at what the paper counted on average: 4.3 in large groups and 2.0 in small ones. The second figure is from 45 fights, 42 of them with the same wearer.
- Off Balance and Heat Shock are on the enemy. The paper found no sum that they belong to, so they count as factors of their own.

The table is `EFFECTS` in `src/credit_table.py`, whose docstring says where each figure comes from, and a test keeps the two equal.

## How these were checked

**Damage dealt.** The buff paper's pairs:

- Two hits of one skill by one player on one target, of the same kind (direct or tick, critical or not), at most 4 seconds apart, with the player's maximum Magicka and Stamina unchanged.
- Both hits 30 ms or more from any change of a followed effect, and neither inside a refresh.

In 915,669 pairs nothing followed changed, counted before the 30 ms rule: 32% of those are identical and the median ratio is ×1.0009, which is the noise floor. The paper also carries 28 placebo effects that cannot change a hit (Major Resolve, Minor Maim, Major Heroism and others) through every step. In large groups, each of their 37 measurements with 1,000 pairs or more reads between ×0.9991 and ×1.0011. The paper's sections 3.2, 3.3, 4.1, 4.3, 4.4, 4.11, 5.1 and 5.2 give the method and the figures.

Three cuts of the same data were made for this guide:

- **Within-player comparison.** Each player's median factor in one fight with the other effect standing and without it, then the median difference over player-fights, with a resampled 95% interval. Comparing all hits instead misleads: there, Minor Berserk also reads smaller when Major Vulnerability stands, because the groups that run one run more of everything.
- **Critical cap by class and holder.** The paper's 679,416 critical-against-normal pairs, grouped by the player's class and whether `PLAYER_INFO` lists Above and Beyond (263605); 1,313 pairs had no `PLAYER_INFO`.
- ***b*/*a*.** Estimated from the horn and Major Courage pairs of the same players.

**Damage taken.** A new scan of 409 split logs (429 files, 20 duplicates dropped) found 1,105,157 monster hits on players.

- A shield's absorbed part, logged as `DAMAGE_SHIELDED` on the line before the hit, is added back. Killing blows are left out.
- The scan follows 12 effects on the player that could change the hit, and Maim and Cowardice on the monster.
- It also follows 22 placebos: the player's own offensive buffs, and the armour debuffs and other debuffs on the monster.
- Pairs are two hits of one monster's ability on one player, of the same kind and damage type, at most 4 seconds apart, with the player's maximum Health unchanged. Both hits must be 100 ms or more from any change of a followed effect on either unit.

That gives 236,019 pairs from 392 logs. In the 147,509 with nothing followed changed, 56% of hits are identical and the median is ×1.0000. All 22 placebos read a median of ×1.0000. Major and Minor Cowardice on the monster read ×0.953 and ×0.960 at the median, with a wide spread, and are left unexplained here. Where the tables say a pair reads a value *exactly*, the factor is within 0.0008 of it; for the share of cold-damage pairs at ×1.000, the two hits are equal.

**Aegis** was scanned later (issue #659), over the 395 of those 409 logs that were still there: 211,821 pairs from 377 logs. The rules for a pair are the same but for two: a player's hits count from their first `PLAYER_INFO` line on, and both hits of a pair have to come under the same state of Minor Aegis. That state is read from `PLAYER_INFO` and not from the effect lines. In these logs a `PLAYER_INFO` line showed three pieces of a set that gives it 12,984 times, and each time the line listed 147225. Of all 13,093 lines that listed it, the effect lines alone missed 4,309, and for 4,103 of those the log had written no line for Minor Aegis since the player appeared. A scan that also ends the buff at a death misses more than half. In the 17 logs whose effect lines show Minor Aegis ending in combat, the pairs were built from those lines as well, and none of the 10,279 differs in it. Oakensoul Ring's Minor Aegis is not in the list, so its wearers count as not listed. Major Aegis stood in few logs, so every split and raw log that names it was read. A split repeats part of a raw log, so a pair found in both counts once.

**The controlled test** (issue #659, 2 January 2027, version 12.1). Sharpfang, a world boss in Deshaan, repeats a few plain physical attacks, and its hits have no spread at all: in the same state each one is the same number. So a few hits for each state are enough. Two characters took its hits, in 19 fights, and no hit was blocked. A killing hit counts with its overkill, and what a shield absorbed is added back.

The first character, by one attack (Slap, ability 8925). The formula column takes 66,000, the 100, and the hit at 0 resistance as its starting point:

| State | Resistance | Other factors | Formula | Measured | Hits |
|---|---|---|---|---|---|
| Nothing worn | 0 | | 16,126 | 16,126 | 4 |
| Three jewels with Minor Aegis | 0 | ×0.95 | 15,319.7 | 15,320 | 4 |
| Nothing worn, other bar | 2,480 | | 15,544.5 | 15,544 | 6 |
| Minor Aegis, one of the pieces light | 3,659 | ×0.96 | 14,646.2 | 14,647 | 4 |
| Full gear, one piece light | 13,077 | ×1.01 | 13,084.8 | 13,085 | 3 |
| The same, Minor Maim on the boss | 13,077 | ×1.01 × 0.95 | 12,430.6 | 12,431 | 1 |
| Full gear and Major Resolve | 19,025 | ×1.01 | 11,617.0 | 11,618 | 2 |
| The same, Minor Maim on the boss | 19,025 | ×1.01 × 0.95 | 11,036.2 | 11,037 | 4 |

The second character, a tank, in the same gear and on the same bar, with no Resolve (25,530) and with both (34,452):

| Attack | No Resolve | Both | Ratio |
|---|---|---|---|
| Slap (8925) | 15,478 | 12,590 | ×0.8134 |
| Swinging Cleave (44737) | 14,490 | 11,786 | ×0.8134 |
| Tremor (9011) | 9,877 | 8,034 | ×0.8134 |

- The resistances are the character sheet's, but for the two rows at 2,480 and 3,659. The sheets for those were taken on the other bar and show 0 and 1,179. The bar of the fights has two Winter's Embrace skills, for which a Warden's Frozen Armor adds 2 × 1,240. The log tells the bar by a buff that a skill on the other one gives while it is slotted.
- One more hit on the tank is in no row, since it came on the other bar, which has no shield and whose resistance was not noted: a Slap of 10,166 below half health, with both Resolves. With Lucent Echoes' 20% taken out, the formula puts the resistance there at about 32,790, just under the cap and about 1,660 less than with the shield. That is what a shield of its quality should be worth, so the hit agrees with the formula, but it is no test of it.
- The fit of the constant and the penetration uses the first character's states without the 3,659 one. The hit at 0 resistance is free within its rounding (16,125.5 to 16,126.5), and each range is the widest one over all the combinations that fit, so its two ends need not go together. With that hit held at 16,126 the ranges are 65,995 to 66,055 and 92 to 102. It takes the light piece's 1% as given. With that left free as well, the range is 65,965 to 66,105.
- For the comparison of the two characters, the first also took Tremor three times, in one more fight: 8,859, with nothing worn, 2,480 resistance and Minor Maim on the boss.
- It is one boss and Physical damage only.

**Five corrected errors.** When the unit that cast a buff or debuff is removed from the fight before the effect ends, the game writes the effect's end without naming the caster. Both scans passed over those lines and left the effect standing. Version 0.6 of the paper fixed this in its scan. The scan of damage taken got the same fix and was run again on the same logs. Version 0.7 of the paper corrected two more, both about Exploitation (paper section 5.2). It had been followed by its name alone, so the passive that its caster carries all the time was read as the buff. And its penetration had been missing from what stood on a hit, so the fit took it for the player's own. Version 0.8 corrected another two (issue #680). A player's buffs were taken as ended at their death, although many stand on through it, and a buff that only the list in `PLAYER_INFO` names was missed. And seven effects shared their name with something that is not the effect, such as the passive of the set that gives it. The figures here come from the corrected scans and fit, and no conclusion changed. The scan of damage taken still ends a player's buffs at their death, so some of its pairs compare two hits that both had the buff. Such a pair reads ×1.000. So the medians above may be a little too close to 1, and the shares of pairs at exactly ×1.000 (cold damage, Evasion) a little too high. An exact reading of any other size cannot come from it.

**What would settle the open points:**

- One attack of a dungeon or trial boss, on a player whose resistance is known, would show whether such bosses have penetration. Major Resolve put on and taken off is enough, with the sheet noted, as long as the resistance stays under the cap.
- The same test with a monster's Magical attack would show Spell Resistance.
- Minor Aegis put on and taken off with several light pieces, and with several heavy ones, would show whether they add up or multiply.
- A PvP log would show Battle Spirit.
- A boss that puts Vulnerability on players would show whether it sums with Protection.

The analysis scripts live outside the repository, beside the buff paper's (see the paper's section 8). They read the split logs (two of them for the controlled test), and for Major Aegis some raw ones too, and their outputs hold counts and factors, never names.

## Sources

- The buff paper, *Which ESO PvE group buffs and debuffs add the most DPS?*, version 0.8: <https://esologtail.com/research/group-buff-values/>. It is the source of the 50,000 constant, the critical pool and caps, the damage-done and damage-taken sums, and the Brutality, Sorcery and Courage rules.
- *Damage Mitigation: Explanation*, ESO forums, updated 21 March 2021: <https://forums.elderscrollsonline.com/en/discussion/comment/3962897>. It is the usual stacking rule tested above. The forum refuses automated reading, so its text was taken as quoted to us, not read.
- Hyperioxes' solo dungeon guide, <https://hyperioxes.com/eso/solo-dungeon>, gives the enemy armour cap of 25,000 as a 50% reduction.
- ZeniMax's Update 33 combat preview (2022) describes skills scaling off a player's highest offensive stats: <https://forums.elderscrollsonline.com/en/discussion/comment/7505258>.
- Combat Metrics (Solinur) values the armour and critical debuffs the same way `src/pen_crit.py` does. The user guide's [Penetration and critical damage](../user-guide.md#penetration-and-critical-damage) section lists the credits.
