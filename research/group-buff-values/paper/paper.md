# Which ESO PvE group buffs and debuffs add the most DPS?

**A pilot measurement of player-provided buffs and debuffs in The Elder Scrolls Online, from 406 encounter logs of 2026: method, findings and limits**

The ESO Log Tail project  
Version 0.8 · 31 December 2026 · game versions 11.2 to 12.1  
*A pilot, not peer reviewed. The analysis and its reviews were done with an AI assistant; no human expert has checked the method yet.*  
Online: <https://esologtail.com/research/group-buff-values/> · questions and corrections: <https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/issues/335>

## Summary

Raid leaders in The Elder Scrolls Online pass on a rule of thumb: Major Breach, Major Courage and a critical damage buff are the best value a group can bring, in 12-player trials and in four-player groups alike. This paper tests the rule against 406 encounter logs recorded through 2026: 12.5 million damage hits across four versions of the game. It ends with what a group should prioritise, by each effect's real-world effect on its boss damage per second (DPS).

**What to prioritise.** For a 12-player veteran group, by the boss DPS each effect added in the fights that had it, at the uptime those groups actually kept:

1. **Major Breach**: +10.4 to 10.7%. Tanks make three fifths of its applications.
2. **The group's critical damage**: +9.0 to 10.9%, as one pool of several effects that tanks and healers carry. The effects share a cap, so each further one adds less.
3. **Major Brutality**: +8.2%. Every group here had it, nearly all the time, so it is one to keep and not one to add. Earlier versions of this paper gave it +6% (error 16 of section 5.2).
4. **Major Vulnerability, Roar of Alkosh and Minor Breach**: about +5% each.
5. **Minor Brutality, Minor Vulnerability, Major Courage and Minor Savagery**: about +4% each.
6. **Bright Harbinger**, where a Templar can bring it: +3.5% in the fights that had it, which were 28% of the fights. It is a Templar Class Mastery, which only a Templar who has kept all three Templar skill lines can take (section 6.2). Then **Touch of Z'en** (+3.3%) and **Major Slayer** (+3.3%), which cannot be told apart.
7. The remaining effects added no more than +2.5% each (section 6.1). Five of them are members of the critical damage pool, counted one at a time. One is Aura of Pride, the buff of the mythic shoulder Spaulder of Ruin: +1.4% in the fights that had it, which were 15% of the fights. One is Resonating Glyphic, an ultimate of the Arcanist line Curative Runeforms, cast mostly by healers: +0.8% to +1.0% in the fights that had it, 13% of the fights, 107 of those 153 with one of the same two people casting it (section 4.10). One is Exploitation, penetration for the whole group from a Sorcerer's Dark Magic skills: +1.9% in the fights that had it, a figure that could be off by nearly half. Only game version 12.1 has it, and there 144 of the 223 fights did (section 4.11).

The figures do not add up: effects that share a pool take from each other (section 4.3).

**The cost, in outline.** The logs show the gain and only an outline of the cost: who carries each effect, and how much damage that player deals. In these trials a tank dealt 0.8% of the boss damage and a healer 0.7%, against 11.8% for a damage dealer. So everything in the list that a tank or a healer carries added more than its carrier's whole damage. What it costs is the slot it takes, which is a skill, a set, a mythic item, an enchantment or an ultimate (Aura of Pride costs its wearer some recovery too), and what else that slot could hold is not measured. Of what tanks carry, Major Breach added most; of what healers carry, Major Courage.

The Minor effects in the list were each applied by two to ten players in a fight, some of them only to themselves, so no one player carries them. Whether anyone gave up a slot for them is not in the logs.

Some target effects are carried by one damage dealer, whose damage can be set against that of the fight's other damage dealers. The players who carried Alkosh dealt as much as the others, and Alkosh was in only 22% of the fights: it is the largest gain these groups mostly went without. The players who carried Z'en dealt less, by 2.2% of the group's damage. That is about two thirds of what Z'en added, and its interval, [0.3, 4.0], runs from a tenth of that gain to more than all of it. Section 6.2 puts all of this in the order a group would act on it.

In four-player veteran groups, where ten people dealt most of the damage in these logs, Major Breach leads too (+12.4 to 12.8%). Major Brutality follows (+7.2%), then Minor Breach (+5.8 to 6.1%) and Major Courage (+5.0%). Bright Harbinger (+4.3%) follows in the fights that had it, about level with the critical damage pool at +4.3 to 5.0%; but those were only 13% of the fights, from 10 logs. Major Brutality there was mostly each player's own buff: something to keep up more than something to bring.

**The status knife** is an effect of another kind: its debuff raises the chance of status effects on its target. It adds hits and enlarges none, so the pair method cannot see it, and it was measured from short lapses of the debuff inside a fight (section 4.8). In the trial fights that had it, it added about +1.0% to boss DPS [0.5, 1.5], all of it as more status-effect damage, and about +0.75% in game version 12.1, the latest in these logs. No cost shows in the damage of the damage dealers who threw it. That places it near the foot of the list, on the thinnest evidence in it.

**Method.** Fights cannot be compared with each other, because a group that keeps one buff up keeps everything up and deals more damage for many reasons. Hits can. Two hits of one skill by one player on one target, a moment apart, that differ in exactly one buff or debuff give that effect's factor on a hit. The logs hold 1.4 million such pairs. They recover numbers the game states (Major Vulnerability reads ×1.0952, which is 115/105), and the 28 placebo effects that the damage formula does not read stay within about a tenth of a percent of ×1 in large groups, wherever there are a thousand pairs. The fight-against-fight comparison ranks those same placebos among the best buffs in the game.

**Blind check.** A preregistered test of the effect list found 56 candidates in the name reading and 55 in the ID reading. It found eight and nine paper misses, respectively; the misses that could affect a hit are now measured in the value tables.

**Findings**, as the share of boss damage each effect added over every fight of a context, whether or not the group had it:

- **Major Breach is the largest single effect** in both group sizes: +10.6% in veteran trials at the uptime these groups kept, +12.6% in four-player veteran content.
- **Major Brutality is the second largest**, in both group sizes: +8.2% in trials and +7.2% in four-player groups. The rule does not name it. It stood on 93% and 84% of the boss damage, so little of it is left to win. Most of that comes from one skill, Tome-Bearer's Inspiration, which gives the buff for as long as it is on a bar (section 4.5).
- **Critical damage is one pool with a ceiling.** Together the group's critical damage effects add +9 to 11% in trials, level with Major Breach. No single one adds more than about 2%: they share one multiplier that stops at 125% (155% for a Nightblade with the class mastery Above and Beyond), and by the corrected model 31% of critical damage in these trial fights was already dealt at the cap. In four-player groups the pool adds about +4%.
- **Major Courage is real and mid-table**: +4.0% in trials, inside a cluster of five effects between +3.7% and +4.2% that this data cannot rank.
- **The rule leaves out several other effects worth about as much as Major Courage in trials**: Minor Breach (+5.4%), Major and Minor Vulnerability, and the Minor Brutality and Minor Savagery buffs. The blind pass also found Bright Harbinger (+1.1%, which is +3.5% in the 28% of the fights that had it) and Calculated Defense (+0.8%); the other measured candidates add less.
- **Five pools explain the ranking.** Armour has a floor, critical damage a ceiling, damage-done bonuses share one sum, damage-taken debuffs another, and the weapon and spell damage buffs come one per rank.

**Limits.** One player's logs, largely one circle of players, one megaserver. The gain is in damage only. What an effect costs to bring is not measured: the logs show who carries it and how much damage that player deals, not what else the slot could hold. Buffs that keep people alive are not valued at all. The real uncertainty is wider than the intervals shown: up to about a tenth of most of the larger figures and a tenth to a fifth of most of those near +2%. Four armour effects near +2% are less certain still: a quarter to two fifths for Runic Sunder, Tremorscale and Crusher, and nearly half for Exploitation. Section 5 lists what is not established.

## 1. The question

Every organised group in The Elder Scrolls Online (ESO) argues about the same thing: which buffs and debuffs must be there, and who brings them. The usual answer is lore, passed from raid lead to raid lead. The version that prompted this study:

> Major Breach, Major Courage and a critical damage buff are the best value, in large groups and in four-player groups.

The game writes a detailed log of every fight, so the claim can be checked. This paper is a pilot: a short analysis of one player's logs, built to find out whether the logs can answer the question at all, and what a full study would need. It was made for ESO Log Tail, an open-source reader of those logs that shows a group which effects it kept up and flags the ones it missed. Rules like that should rest on numbers.

"Worth" has a narrow meaning here. An effect's value is **how much more boss damage the group dealt because the effect stood, with everything else as it was**: the same players, the same skills, the same hits, minus one multiplier. The fight is as long on both sides of that comparison, so a share of boss damage is the same share of boss damage per second (DPS): "+5%" is 5% more of either. Three versions of it are reported:

- **added over all fights**: over every fight of a context, at the uptime these groups actually kept, whether or not a fight had the effect. The text also calls this "as kept up";
- **if always up**: what the effect would add if it never dropped and stood on every hit;
- **gained in the fights that had it**: what it added in the fights of the groups that ran it, at the uptime they kept. This is what the paper calls an effect's real-world effect, and section 6 orders the effects by it. "Real-world" says which fights and which uptime: those of real groups. The figure is still a calculated one, the same hits with and without one multiplier, and not a difference measured between groups.

Three things are outside that meaning. It is not net of cost: a healer who wears a set for Major Courage gives up something else. Section 6 goes as far toward the cost as this pilot went, which is who carries each effect and how much damage that player deals. It ignores behaviour: players given a buff may play differently. And it covers damage only, not survival, resources or ultimate gain.

## 2. Data

### 2.1 What an encounter log holds

With `/encounterlog` on, the game client writes a line of text for every combat event it sees. Three kinds of line matter here:

- a **hit** (`COMBAT_EVENT`): who hit what with which ability, for how much, whether it was critical, whether it was a direct hit or a tick of damage over time, and the health and resources of both sides at that instant;
- an **effect change** (`EFFECT_CHANGED`): a buff or debuff gained, refreshed or faded on a unit, with the ability's id and the unit that cast it;
- a **cast** (`BEGIN_CAST`), which a later hit can be traced back to.

The log also names every ability id it uses (`ABILITY_INFO`). So for every hit, the buffs standing on the attacker and the debuffs standing on the target at that millisecond can be rebuilt.

### 2.2 The corpus

Every log in one player's collection on 7 December 2026: 426 files (40 GB), of which 20 duplicates were left out and 406 read. Each is one play session. They run from 12 January to 6 December 2026 and span four game versions: 11.2 (to 3 March), 11.3 (11 March to 7 June), 12.0 (11 June to 27 September) and 12.1 (from 29 September). They hold 8,581 fights in which players hit monsters, and 12,492,447 such hits by players and their pets.

| Context | Fights | Boss fights used | Logs with a boss fight used | Boss damage | People |
|---|---:|---:|---:|---:|---:|
| 12-player veteran trials (13 trials) | 3,431 | 1,175 | 189 | 64.5 bn | 1,238 |
| 2 to 4 players, veteran dungeons and arenas (44 zones) | 2,206 | 441 | 86 | 2.7 bn | 105 |
| 2 to 4 players, normal dungeons (15 zones) | 1,986 | 102 | 36 | 0.4 bn | 61 |

A boss fight is used when it has 30 seconds or more of hits on a boss. People are counted by a salted hash of the character's name, never by the name. A player who has set the game to appear anonymous counts once per session, so the trial figure is too high: 551 of its 2,539 player-sessions are anonymous.

Three things about this corpus limit everything that follows.

- **One logger.** The logging player dealt 14% of the trial damage and 31% of the four-player damage. In the four-player fights ten people dealt 82% of it.
- **Uneven coverage.** The four-player figures rest on 24 times less damage than the trial figures, and 342 of the 441 four-player boss fights are from one game version (12.0).
- **One megaserver**, and only organised play. Nothing here describes random groups.

## 3. Method

### 3.1 The state at each hit

The survey follows 108 effects by the game's own names: 80 that the damage formula could read, and 28 that it should not (section 3.3). A name can cover many ability ids (six are in common use for Minor Breach), and the effect stands on a unit while any copy of any of those ids stands. Where a name also covers something that is not the effect, only the effect's own ids count: Aura of Pride is followed by the id of the buff that group members get (163401), not the one its wearer turns on, Resonating Glyphic by the id of the buff that the glyphic gives the group (194207), not its cast or its healing, and Exploitation by the two ids of the buff that a Dark Magic skill gives the group (62319 and 62320), not the passive of the same name that a Sorcerer carries (error 14 of section 5.2). Seven more are followed by id for the same reason, because a set's or a mastery's own passive, a cast or a summoned object has the name too: Powerful Assault (61771), Pearlescent Ward (172621), Lucent Echoes (220015), Calculated Defense (268274), Standard of Might (32948), Merciless Charge (99789) and Sul-Xan's Torment (157738) (error 17). Two buffs come in two sizes under one name, a smaller one for the group and a larger one for whoever cast it: Standard of Might (the caster's is 32956) and Bright Harbinger (263672 for the group, 266179 for its Templar). The survey follows both sizes, so that no hit under either passes for a hit without the buff. The factor is the group's: it comes only from players who had no copy of their own in that fight. The caster's hits count at the same factor, which is less than they gained.

Four details of the log decide whether that state is right, and each was got wrong at first (section 5.2).

- **One copy per caster.** Two players' copies of one ability can stand on a boss at once. Each has its own gained and faded line, and a faded line names the caster whose copy ended. If the caster was a summoned unit that has already gone, the line names nobody (error 13 of section 5.2).
- **Refreshes look like changes.** An effect that never leaves is often written as faded and then gained a millisecond or two later, sometimes with a hit in between. An effect gone for under 100 ms is treated as never gone. Hits that land inside such a gap are marked and kept out of every pair.
- **Deaths are untidy.** The death line is written before the killing hit of the same millisecond. And the game writes no faded line for many of a dead player's buffs. Some of those ended with the player. Others stood on through the death and the revival, a potion's buffs or a set's among them. No line at the death tells the two apart, but the next line that names the copy does. If it says that the copy faded, or lists it as standing, the copy had stood all along. If it says that the copy was gained or renewed, or if no line names it again, it is taken as ended at the death (error 16). A monster keeps nothing.
- **Some buffs are only ever listed.** At the start of each fight the log writes one line for each player's build, and that line lists the lasting buffs on the player by id, without saying whose they are. A buff that was up before the log first saw the player may have no other line. Such a copy counts from the line that lists it. It ends when a line says that it has gone, when a later list leaves it out, when the player's unit is removed, or at a death after which no line shows it (error 16).

For each hit the survey also records whether a buff on the attacker was their own cast or someone else's, where the log says so, and the attacker's buffs at the moment of the cast the hit came from.

### 3.2 Pairs of hits

Damage in ESO is close to exact arithmetic on the state at the instant of the hit. Two hits by the same player with the same skill on the same target, a moment apart, should differ only by what changed between them.

A **pair** is a hit and the next hit that shares its fight, player, skill, target and kind (direct hit or tick, critical or not), at most 4 seconds later, with the player's maximum magicka and stamina unchanged. The corpus holds 5,040,759 pairs.

![Figure 1](figures/fig1-pair-method.svg)

**Figure 1.** The pair method, on made-up numbers. Each hit is compared with the hit of the same skill before it. Where nothing the survey follows changed between the two, the ratio shows the noise. Where exactly one effect changed, the ratio is that effect's factor on a hit.

- In 915,669 **null pairs** nothing followed differs. The later hit equals the earlier one in 32% of them and lies within 1% in 75% of direct hits and 60% of ticks; the median ratio is ×1.0009. That is the noise floor: procs, stacks and resources the survey does not follow.
- In 1,395,062 **one-effect pairs** exactly one followed effect differs. 1,123,550 of them are clear of the instant of the change (both hits at least 30 ms from it, neither inside a refresh). The **factor on a hit** of an effect is the median, over its clear pairs, of the hit with the effect divided by the hit without.
- A second set of 679,416 pairs, a critical hit against a normal hit with the same effects standing, measures the critical multiplier directly.

A factor is a statement about a hit. It says what the effect did to the hits it touched, in the company of the other effects that stood at the time.

### 3.3 Placebos, and why fights cannot be compared

The obvious method is to compare fights: take every pull of one boss, and set the pulls where a buff was up more against the pulls where it was up less. It gives large, clean-looking numbers. Within a trial boss, the half of the fights with more Major Breach did 26% more damage per second than the half with less.

The same comparison says Minor Magickasteal is worth 37%, Major Heroism 32% and the tank's taunt 19%. None of those can change the size of a hit. A group that keeps its debuffs up also has better players, better gear and fewer deaths, and damage per second for one boss already varies from 0.59 to 1.54 times its median between the tenth and ninetieth percentile of pulls. Comparing fights measures the group.

So the survey carries 28 **placebos** through every step: effects that the damage formula should not read, such as Major Resolve (armour for the player), Minor Maim (the boss deals less damage) and Major Heroism (ultimate gain). They are followed, paired and filtered exactly like the real effects. If the pair method only picked up "things that change together", the placebos would show it.

![Figure 2](figures/fig2-two-methods.svg)

**Figure 2.** The same 39 effects asked two ways. Left: within each veteran trial boss, the fights with more of an effect against the fights with less (1,089 fights of 46 bosses). Right: the pair method (critical hits, groups of five or more). The eleven placebos, drawn as open circles, cannot change a hit. Fight against fight they look worth −2% to 37%; hit against hit they sit at zero.

By the pair method, the 37 placebo measurements in large groups that have 1,000 pairs or more all lie between ×0.9991 and ×1.0011.

### 3.4 From a factor to a value

A factor on a hit is turned into a value for the group in one step. For every boss hit that the effect stood on, with value *d* and factor *F* for that hit, the effect added *d* × (1 − 1/*F*). Summed over a context:

```
added over all fights  =  added / (total damage - added)
if always up           =  damage with the effect on every hit
                          / damage with it on none  -  1
```

Both hold everything else as it was. Three more terms are used throughout:

- **uptime**: the share of boss damage that was dealt while the effect stood. This is uptime weighted by damage, which is the uptime that matters. The text also says that an effect "stood on" that share of the damage;
- **large groups** have five or more players in the fight, **small groups** two to four. Factors are measured per group size; values are worked out for the three contexts of section 2.2;
- **pool**: a set of effects that feed one term of the damage formula, so that each one's worth depends on the others.

### 3.5 One factor per effect is not enough

If every effect multiplied damage by a fixed number, the method would end there. Most do not, and section 4.3 shows why. The factor *F* of a hit is therefore found in a way that suits the effect.

| Kind of effect | How the factor of a hit is found |
|---|---|
| Damage taken (Major and Minor Vulnerability, Touch of Z'en) | The game's arithmetic: (1 + points with) / (1 + points without), with 10 and 5 points and, for Touch of Z'en, 1 point for each damage over time effect that its wearer has on the target, up to 5. They are counted at every hit. The pairs return it (sections 4.1 and 4.11) |
| Effects on armour (the Breaches, Crusher, Alkosh and the other armour debuffs, and Exploitation, which is penetration on the attacker) | The factor measured among pairs with a like amount of resistance already taken by the others of these effects, in six bands. A fitted resistance model is the second estimate |
| Critical damage effects (Major Force, Lucent Echoes, the Brittles and others), on critical hits only | The factor measured among pairs with a like number of other critical damage points on the hit, in five bands. A cap model is the second estimate. For the pool as a whole: the cap model, and a chain that adds the group's effects one at a time using only measured factors |
| Buffs on the attacker (Major Courage, Major Slayer, the Berserks and others) | The player's own median factor when they have 15 or more pairs, otherwise their group size's, scaled by how the skill of the hit answers the effect (section 4.4) |
| Brutality or Sorcery of one rank | One buff that stands when either does. Its pairs are those in which one changed while the other was absent |
| Critical chance (Minor Savagery or Prophecy) | Not visible in the size of a hit. A hit's expected size is 1 + *c* × *b* for critical chance *c* and critical bonus *b*, so 6 points of chance multiply it by (1 + *c* *b*) / (1 + (*c* − 0.06) *b*) |
| The war horn's 10% larger resource pools | One factor from pairs measured apart, since the main pairs require unchanged pools |

The critical chance itself is measured from the share of hits that are critical, with the buff standing against without, inside strata of one player, one fight, one skill and one state of the other critical chance buffs, pooled with Mantel-Haenszel weights.

### 3.6 Uncertainty

The intervals in this paper are 95% intervals from resampling whole logs 400 times, with each effect's factor held fixed. They answer one question: how much would the figure move with a different set of play sessions from the same groups? They leave out the error in the factors themselves and every systematic error. Section 5.4 puts the real uncertainty at up to about a tenth of most of the larger figures and a tenth to a fifth of most of those near +2%. It is a quarter to two fifths for Runic Sunder, Tremorscale and Crusher, and nearly half for Exploitation.

### 3.7 The fights that had an effect, and what can be seen of its cost

The values of section 3.4 run over every fight of a context, so an effect that half the groups never ran shows half its worth. A group deciding what to prioritise needs the figure for the fights that had the effect, and some idea of what it costs. Four more measures serve that.

- **Gained in the fights that had it.** A fight had an effect if the effect stood on 5% or more of the fight's boss damage. The gain is the "added" of section 3.4 over those fights alone, with the same factors: what the effect added at the uptime the groups that ran it kept. A buff on the attacker counts whoever's copy stood, the player's own included. An effect on armour has two estimates again (section 5.1): the second is the first, scaled by the ratio of the two over the whole context. The critical damage pool's range is the value table's range, scaled to the fights that had the pool.
- **Who applies it.** An application is a line of the log, in a boss fight, that puts an effect on a unit or renews it there. Each is counted under the role of the player who cast it. So a buff that lands on twelve players is twelve applications, and one that a player puts on themselves counts under their own role. The players who applied the effect in a fight are counted too. Roles are guessed per fight: a tank taunted twice or more; a healer did a fifth or more of the fight's healing and under 4% of its damage; anyone else is a damage dealer.
- **A player's share.** What one player of each role dealt, as a share of the fight's boss damage. A slot changes a player's damage by part of it, so the carrier's own damage gives the scale of what carrying an effect can cost them. It is a scale and not a limit: what a healer would deal with a damage set in that slot is not in the logs.
- **The carrier's gap.** Where one damage dealer alone applied a debuff in a boss fight (three or more applications, on any enemy of the fight, and nobody else with that many), that player's boss damage is set against the median of the fight's other damage dealers.

None of these measures a cost. The first says where the gain is, the second who carries the effect, and the third gives the scale of a cost in the carrier's own damage. The fourth compares people, who differ in more than the set they wear. Section 5.4 says what that leaves open.

### 3.8 An effect that adds hits: the status knife

A pair measures what an effect does to the size of a hit. One effect that players bring for the group does nothing to that. Players call it the status knife: the scribed skill Traveling Knife with the Assassin's Misery script. The game's text for the script on that skill reads "Increases the chance to apply status effects on enemies" by an amount for a time, which [UESP](https://en.uesp.net/wiki/Online:Assassin%27s_Misery) and [ESO-Hub](https://eso-hub.com/en/scribing/scripts/assassins-misery) give as 100% for 10 seconds. A status effect is a short secondary effect that a hit has a chance to leave on its target, and each of the eight followed here deals damage of its own: Burning, Poisoned, Hemorrhaging, Sundered, Chilled, Concussion, Overcharged and Diseased. So the knife's worth, if it has one, is in more status-effect hits, and it took a measure of its own.

- **A second pass, by id.** The log writes the debuff under whatever name the thrower's knife has, which comes from another of its scripts, so it cannot be followed by name. A second pass over the 406 logs follows it by its ability id, 217353, and follows the Chilled status effect by id as well (section 5.2). Its rows line up with the main scan's 12,492,447 hits one for one, in time, ability and value.
- **Short gaps.** The debuff lasts 10 seconds, and a thrower who is a few seconds late leaves the boss without it for that long, with the group as it was. A gap is 1 to 6 seconds without the debuff on a boss, with the debuff standing before and after. The 4 seconds on each side of a gap are its edges. A gap counts when it and each of its edges hold 20 or more boss hits, and the hits of each edge span 2 seconds or more. Gaps in the first 15 seconds of a fight are left out.
- **Each kind of status effect by its own rule.** An ordinary hit is a boss hit that is not a status effect's own. Five of the eight status effects deal their damage in one hit, at the moment a hit applies them: Sundered, Chilled, Concussion, Overcharged and Diseased. They are counted per ordinary hit. The other three, Burning, Poisoned and Hemorrhaging, tick by the clock once they are applied, and are counted per second.
- **Each gap against its own edges.** Gaps differ in length and come from different fights, so all gaps together are not the same mix of moments as all edges together. Each gap is therefore set against its own two edges. The gap's rates say what its edges would have held without the debuff: the five effects' damage per ordinary hit in the gap, times the ordinary hits of its edges, and the three effects' damage per second in the gap, times the seconds of its edges. Summed over the gaps, that is the edges' status-effect damage without the debuff. What the debuff adds to boss damage while it stands is the edges' boss damage, over what that damage would be with this in place of the edges' own status-effect damage, less one. Times the debuff's uptime, that is its gain over a fight.
- **Controls.** The same players, seconds apart in the same fight, are on both sides. Whether a gap is otherwise like its edges is checked on things the knife cannot touch: how fast ordinary hits come, how large they are, who makes them, and the uptime of ten other effects. The whole test was also run on the gaps of every other debuff followed on a target that has gaps enough, 23 of them. There the answer is known: no more status effects with the debuff than without it, and a gain of nothing, or of the debuff's own measured factor on the status effects' damage (section 4.8).

The gap test's intervals are from resampling whole logs 500 times, in the manner of section 3.6. The knife's gain is given a second, wider interval, and that is the one quoted with it. The other debuffs' gaps do not all read what they should, and their readings lie further apart than their own intervals allow: noise of the method that resampling logs does not show. How far apart is estimated by the usual method for pooling studies that disagree (DerSimonian and Laird's), once for how often the five effects are applied and once for what the three deal per second. The wider interval is from resampling the logs 4,000 times, each time moving the status-effect damage that the edges would have held without the debuff by a random draw of each spread.

### 3.9 A blind test of the effect list

Before the run, issue #344 preregistered the method and pass rule. The blind fit used neither the paper's effect list nor game effect descriptions. It read the same frozen set of 366 held-out logs twice: once by the names written in the logs and once by ability ID. After the result was fixed, the paper's trial list was used to order findings by value, and names were looked up in the game's English text. Neither decided which findings passed. The new candidates were then measured on the paper's 406-log corpus.

The pass threshold was calibrated separately for effects changed by another unit ("others") and by the hitter ("own"). Three nulls tested false findings: decoy columns, a sign flip by log and a sign flip by player. For each category, the threshold was the smallest preregistered value at which every null averaged no more than one false finding per draw. The selected thresholds were 2.5% for "others" and 6.0% for "own"; the decoys' mean false findings per draw were 0.376 and 0.669. A finding needed a hit-size change under the pass rule. An effect that flipped but showed no such change was reported as "not judged", not as a finding.

Only after the ranked lists were fixed were their names looked up in the game's English text. Findings are reported in the preregistered order: own; from another player; put on the enemy by players; the enemy's own. The [full result](https://esologtail.com/research/group-buff-values/blind-pass/result_confirm.json), [pass output](https://esologtail.com/research/group-buff-values/blind-pass/pass_confirm.json), [comparison](https://esologtail.com/research/group-buff-values/blind-pass/compare_confirm.json), scripts and hashes are published alongside this paper.

## 4. Findings

### 4.1 The method recovers what the game states

Where the game's tooltip gives a number that the formula applies directly, the pairs return it.

| Effect | The game says | Measured on a hit, large groups | Reads as |
|---|---|---|---|
| Major Vulnerability | damage taken +10% | ×1.0948 on critical hits, ×1.0952 on normal ones (22,042 pairs) | exact: (100 + 5 + 10) / (100 + 5), since Minor Vulnerability is usually there too. In small groups, where it less often is, ×1.1000 on normal hits |
| Minor Vulnerability | damage taken +5% | ×1.0500 on critical hits and on normal ones (4,940 pairs) | the stated 5 points at the median, in three versions of four (section 4.6) |
| Major Breach | resistance −5,948 | ×1.147 [1.145, 1.148] | 500 resistance per 1% of damage, until none is left (section 4.3) |
| Minor Breach | resistance −2,974 | ×1.074 [1.073, 1.076] | the same rule |
| Crusher | resistance −2,108 | ×1.036 | the same rule |
| Exploitation | penetration +2,974 | ×1.073 [1.070, 1.078] while the target has that much resistance left, ×1.001 [1.000, 1.003] once it has none | the same rule, for as much resistance as Minor Breach (section 4.11) |
| Touch of Z'en | damage taken +1% for each damage over time effect of its wearer on the target, up to 5% | ×1.000, ×1.010, ×1.020, ×1.030, ×1.040 and ×1.051 with none to five of them | one sum with the Vulnerabilities; four and five read a little high (section 4.11) |
| Minor Brutality, Minor Sorcery | weapon damage +10%, spell damage +10% | ×1.051 and ×1.048 with the other absent (7,986 pairs); ×1.0000 with the other standing (9,340 pairs) | one buff: within the rank they do not stack |
| Major Brutality, Major Sorcery | +20% each | Major Brutality: ×1.099 [1.092, 1.103] with Major Sorcery absent (618 pairs), ×1.0000 with it standing (188 pairs). Major Sorcery: ×1.052 [1.048, 1.091] with Major Brutality absent, on only 55 pairs, ×1.0000 with it standing (1,437 pairs) | one buff again (section 5.4) |
| Major Courage | weapon and spell damage +430 | ×1.055 on critical hits, ×1.061 on normal ones (25,676 pairs in 208 logs) | a flat amount: worth more to a player with less of their own, and nothing to a skill that ignores weapon damage |
| Minor Courage, Powerful Assault, Pearlescent Ward, Aura of Pride | +215, +307, up to +180, +260 | ×1.028, ×1.037, ×1.021, ×1.030 | 0.52, 0.68, 0.38 and 0.55 of Major Courage's gain; the tooltips' ratios are 0.50, 0.71, at most 0.42 and 0.60 |
| Resonating Glyphic | up to +200, by the glyphic's health | ×1.017 to ×1.018 over all its pairs, about ×1.024 at full strength | its strength changes while it stands (section 4.10) |
| Major Slayer | damage done to dungeon, trial and arena monsters +10% | ×1.071 to ×1.075 | one sum with the player's other damage-done bonuses, so under 10% |
| Major Berserk, Minor Berserk | damage done +10%, +5% | ×1.066 to ×1.072, ×1.035 to ×1.040 | the same sum |
| Major Force | critical damage +20% | ×1.061 on critical hits, ×1.0000 on normal ones | 20 points on a multiplier that stops at 125 for most players and 155 for Above and Beyond holders (section 4.3) |
| Minor Brittle | critical damage taken +10% | ×1.0467 on critical hits, ×1.0000 on normal ones | 10 points on the same multiplier |
| Lucent Echoes | critical damage +11% | ×1.053 on critical hits, ×1.0000 on normal ones | 11 points |
| Minor Savagery, Minor Prophecy | critical rating +1,314, which is 6.0 points of chance | either one: +7.2 points pooled, 5.9 to 10.0 across cuts of the data | one buff again, measured loosely (section 5.4) |
| War horn (Aggressive Horn) | maximum magicka and stamina +10% | ×1.0229 (5,488 pairs) | on top of its Major Force |
| Status effects, Empower | | ×1.000 | nothing on the size of an ordinary hit, as expected. A status effect's own damage is another matter (section 4.8) |

Aura of Pride's figure is the tooltip of the mythic shoulder Spaulder of Ruin as [ESO-Hub](https://eso-hub.com/en/sets/spaulder-of-ruin) shows it. By the game's own text, crouching switches a 12-metre aura on and off, up to six group members in it gain the damage, and the wearer's Health, Magicka and Stamina Recovery fall for every player it reaches, by 70 each by ESO-Hub's figure. The text does not say whether the wearer is one of the six, and the logs say not: of the 21,227 times the buff was gained in combat in these logs, none was on its own caster. It reads under its tooltip's ratio in every game version, 0.54 to 0.60 of Major Courage's gain against 0.605, which is not explained.

Three of these rows are the method checking itself. Major Vulnerability comes back to four digits, in every game version. Critical damage effects read ×1.0000 on hits that did not crit. And a Minor Brutality or Minor Sorcery that changes while its twin stands reads ×1.0000 [1.0000, 1.0000] over 9,340 pairs.

**Exploratory follow-up: Xoryn's Masterpiece.** A later log, outside this 406-log corpus, is a second log with the same healer as the corpus's only one-bar wearer, not an independent wearer. Across 250 swaps, 2,146 recipient buff transitions aligned with the swaps; 2,122 moved in the expected direction, and a maximum-pool step was found for 2,136. This supports using swaps to locate the group-buff transition, but does not measure its damage contribution: only 215 normal direct-hit pairs straddled a transition, another maximum-pool step appeared in 1,428 of the 2,136 windows extending up to five seconds either side of a transition, and other effects including Minor Berserk and Major Resolve changed with the bars. With a stricter filter requiring both hits at least 300 ms from the transition, a pool step in both resources, no other pool step between hits and no other tracked effect from the wearer changing, only 11 normal direct-hit pairs remained across four fights and five recipients. The scan does not follow every effect from every source or every boss debuff, so those pairs still cannot identify Xoryn's damage factor. Time on the Xoryn bar is not damage-weighted uptime, so it cannot be used to extrapolate a group damage value. The effect table and ranking remain unchanged; a controlled analysis with broader effect tracking and more independent wearers or groups is still needed. See [issue #349](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/issues/349) for the feasibility details and limits.

### 4.2 What each effect added

Figures 3 and 4 and the table after them give each effect's value in the two veteran contexts. A buff a player gives only themselves is left out: Fated Fortune, their own Minor Force, a potion's critical chance. A blank cell is an effect that added under 0.05% there, as in Appendix A, or that too few fights had for a figure (under 20 fights or 5 logs, the rule of section 6.1). In four-player groups too few had Aura of Pride, Resonating Glyphic, Roar of Alkosh, Calculated Defense, Heat Shock and Exploitation. The rows do not add up either. Each is that effect's value with the others as they stood, and effects in one pool take from each other. The critical chance row and the critical damage rows overlap too: summed, they overstate the two together by about a point.

Read by what each effect **added over all fights**, the trial ranking is: the critical damage pool and Major Breach at about +10% each; Major Brutality or Sorcery at +8%; Minor Breach at +5%; then five effects between +3.7% and +4.2% (the two Vulnerabilities, Minor Brutality or Sorcery, Major Courage, Minor Savagery or Prophecy); then everything else under +3%.

Read by the gain **if always up**, the order changes. Major Vulnerability would add +9.5% if it never dropped, and its uptime was only 47% of trial boss damage. Roar of Alkosh (+6.9% if always up by this table and +5.3% by the resistance model, at an uptime of 21%), Major Slayer (+6.8%, at 41%) and Major Berserk (+6.2%, at 31%) are large effects that these groups mostly went without. Section 6.1 sets these ceilings beside what each effect added in the fights that had it.

Four-player groups differ in three ways. Armour matters more: Major Breach is worth +12.6% and Minor Breach +6.1%, because less other penetration is around. The critical damage pool is small, +3.8% to 4.4%, because these groups supplied a mean of 13 points of critical damage where the trial groups supplied 33. And the buffs that one player gives the others stand on far less of the damage: Major Courage on 49%, Major Slayer on 6%. Major Brutality or Sorcery, which these players mostly give themselves, stood on 84%.

![Figure 3](figures/fig3-value-trials.svg)

**Figure 3.** What each effect added to boss damage in 12-player veteran trials: 1,175 boss fights in 189 logs. Dark bar: at the uptime these groups kept, with the 95% interval from resampling logs. Light bar: how much more it would add if it were always up. Effects in one pool do not add up.

![Figure 4](figures/fig4-value-small-groups.svg)

**Figure 4.** The same for 2 to 4 players in veteran dungeons and arenas: 441 boss fights in 86 logs, most of the damage dealt by ten people. The scale is the same as in figure 3.

| Effect | Pool | Trials: uptime | added over all fights [95%] | if always up | 4 players: uptime | added over all fights [95%] | if always up |
|---|---|---:|---:|---:|---:|---:|---:|
| *The group's critical damage effects, together* | critical damage | 95% | **+9.0 to 10.9%** |  | 70% | **+3.8 to 4.4%** |  |
| Major Breach | armour | 93% | **+10.6%** [10.2, 11.1] | +11.7% | 87% | **+12.6%** [12.1, 13.0] | +14.7% |
| Major Brutality or Sorcery | weapon/spell damage | 93% | +8.2% [8.1, 8.3] | +8.8% | 84% | +7.2% [6.9, 7.6] | +8.7% |
| Minor Breach | armour | 97% | +5.4% [5.2, 5.6] | +5.5% | 90% | +6.1% [6.0, 6.3] | +6.9% |
| Major Vulnerability | damage taken | 47% | +4.2% [3.8, 4.6] | +9.5% | 27% | +2.5% [2.0, 2.9] | +9.7% |
| Minor Vulnerability | damage taken | 89% | +4.2% [4.0, 4.3] | +4.7% | 50% | +2.4% [2.0, 2.8] | +4.9% |
| Major Courage | weapon/spell damage | 79% | **+4.0%** [3.8, 4.1] | +5.1% | 49% | **+3.1%** [2.2, 3.8] | +6.3% |
| Minor Brutality or Sorcery | weapon/spell damage | 84% | +3.9% [3.6, 4.2] | +4.8% | 68% | +3.1% [2.4, 3.6] | +4.6% |
| Minor Savagery or Prophecy | critical chance | 93% | +3.7% [3.6, 3.9] | +4.1% | 80% | +2.9% [2.5, 3.4] | +3.8% |
| Major Slayer | damage done | 41% | +2.7% [2.4, 2.9] | +6.8% | 6% | +0.4% [0.2, 0.7] | +7.9% |
| Minor Berserk | damage done | 78% | +2.5% [2.5, 2.6] | +3.3% | 59% | +2.1% [1.9, 2.4] | +3.7% |
| Major Force | critical damage | 57% | +2.1% [1.9, 2.3] | +4.3% | 13% | +0.4% [0.3, 0.6] | +3.5% |
| Lucent Echoes | critical damage | 79% | +1.9% [1.7, 2.0] | +2.5% | 56% | +2.0% [1.5, 2.5] | +3.8% |
| Major Berserk | damage done | 31% | +1.8% [1.5, 2.1] | +6.2% | 7% | +0.4% [0.2, 0.7] | +6.9% |
| Minor Courage | weapon/spell damage | 51% | +1.8% [1.6, 2.0] | +3.5% | 21% | +0.8% [0.5, 1.1] | +3.7% |
| Crusher | armour | 68% | +1.8% [1.6, 1.9] | +2.8% | 57% | +2.3% [2.0, 2.5] | +4.3% |
| Pearlescent Ward | weapon/spell damage | 73% | +1.4% [1.3, 1.5] | +1.9% | 17% | +0.3% [0.2, 0.5] | +1.8% |
| Minor Brittle | critical damage | 65% | +1.3% [1.2, 1.4] | +2.4% | 32% | +1.0% [0.8, 1.3] | +3.5% |
| Powerful Assault | weapon/spell damage | 38% | +1.3% [1.1, 1.5] | +3.6% | 22% | +0.9% [0.5, 1.4] | +4.4% |
| Roar of Alkosh | armour | 21% | +1.2% [0.8, 1.6] | +6.9% |  |  |  |
| Bright Harbinger | not established | 28% | +1.1% [0.9, 1.4] | +4.0% | 11% | +0.6% [0.2, 1.1] | +5.5% |
| Touch of Z'en | damage taken | 23% | +0.9% [0.6, 1.1] | +4.0% | 8% | +0.1% [0.0, 0.3] | +1.9% |
| War horn's larger pools | maximum resources | 38% | +0.9% [0.7, 1.0] | +2.3% | 13% | +0.3% [0.2, 0.4] | +2.3% |
| Calculated Defense | not established | 33% | +0.8% [0.6, 1.1] | +2.7% |  |  |  |
| Heat Shock | not established | 21% | +0.3% [0.3, 0.4] | +1.6% |  |  |  |
| Standard of Might | not established | 12% | +0.3% [0.2, 0.4] | +3.0% | 2% | +0.1% [0.0, 0.1] | +3.7% |
| Traumatic Burns | not established | 60% | +0.3% [0.3, 0.4] | +0.4% | 16% | +0.2% [0.1, 0.3] | +0.7% |
| Exploitation | armour | 9% | +0.3% [0.1, 0.4] | +3.5% |  |  |  |
| Aura of Pride | weapon/spell damage | 10% | +0.3% [0.2, 0.3] | +2.8% |  |  |  |
| Resonating Glyphic | weapon/spell damage | 7% | +0.1% [0.1, 0.2] | +1.7% |  |  |  |
| Shattering Banner | not established | 2% | +0.1% [0.0, 0.1] | +4.2% |  |  |  |
| Shattering Knife | not established |  |  |  |  |  |  |
| Chilling Knife | not established |  |  |  |  |  |  |
| Behemoth's Vulnerability | not established |  |  |  |  |  |  |
| Bloody Knife | not established |  |  |  |  |  |  |
| Venomous Knife | not established |  |  |  |  |  |  |
| *Every armour debuff together (resistance model)* | armour | | +29.6% | | | +26.3% | |

### 4.3 Why: five pools

**Armour is one pool with a floor.** A dungeon, trial or arena monster has 18,200 resistance, and in these logs each 500 of it takes 1% off a hit: of nine values tried for the constant, the fit prefers 50,000 for 100%. So 18,200 is 36.4% of every hit. The player's own penetration (5,200 at the median here, fitted from their hits), Exploitation's 2,974 and every armour debuff from the group draw on that same 18,200, and nothing is gained below zero.

![Figure 5](figures/fig5-armour-floor.svg)

**Figure 5.** Armour debuffs lose their value as the target's resistance runs out. Each panel shows the factor on a hit when one debuff is added, by how much resistance the other armour debuffs, and since version 12.1 Exploitation, had already taken (large groups). Dots are medians over pairs; the line is the resistance model on the same pairs.

| Resistance the other effects on armour had taken | Major Breach | Roar of Alkosh | Minor Breach | Crusher |
|---|---:|---:|---:|---:|
| under 2,000 | ×1.164 (model ×1.163; 1,538) | ×1.173 (model ×1.164; 115) | ×1.083 (model ×1.081; 1,307) | ×1.056 (model ×1.057; 650) |
| 2,000 to 5,000 | ×1.151 (model ×1.150; 3,618) | ×1.159 (model ×1.152; 320) | ×1.076 (model ×1.075; 497) | ×1.052 (model ×1.053; 1,664) |
| 5,000 to 8,000 | ×1.139 (model ×1.140; 2,827) | ×1.145 (model ×1.142; 262) | ×1.071 (model ×1.070; 1,358) | ×1.049 (model ×1.050; 1,462) |
| 8,000 to 11,000 | ×1.103 (model ×1.097; 854) | ×1.098 (model ×1.098; 1,220) | ×1.064 (model ×1.065; 906) | ×1.043 (model ×1.046; 13,596) |
| 11,000 to 14,000 | ×1.046 (model ×1.049; 225) | ×1.049 (model ×1.050; 3,285) | ×1.037 (model ×1.032; 191) | ×1.024 (model ×1.034; 7,027) |
| 14,000 or more | ×1.006 (model ×1.000; 32) | ×1.020 (model ×1.002; 578) |  | ×1.001 (model ×1.000; 5,535) |

Each cell gives the measured factor and, in brackets, the model's factor and the number of pairs. On trial bosses 40% of the damage was dealt with no resistance left to remove, and the average hit had 2,083 left, worth 4.5%. That is why the two Breaches carry most of the value, and why Crusher, Alkosh, Tremorscale, Crimson Oath's Rive and Runic Sunder each added under 2% as kept up: as the first debuff on a target each reads ×1.06 to ×1.19 on average, but in these groups they arrive last. All armour debuffs together added +29.6% in trials. In four-player veteran fights 9% of the damage was at the floor and 8.7% was still being lost to resistance; in normal dungeons 4% and 15.1%.

**Critical damage is one pool with a ceiling.** Measured from pairs of a critical and a normal hit, a damage dealer's own critical damage is 72% at the median (50 to 90 for the middle 80% of players), and for all but the players of the next paragraph the multiplier stops at 125%. Figure 6 and the table under it show the climb.

One class mastery moves the ceiling. A Nightblade who holds Above and Beyond has 25 more points of their own and a multiplier that stops at 155%: the game's own text for it reads "Increases your Critical Damage and Healing by 25%" and "Increases your maximum Critical Damage and Healing by 30%". The log lists it among the passives it writes for a player's build, and it wrote one for the players behind all but 1,313 of the 679,416 critical pairs. 105 people held it in these logs, all of them in versions 12.0 and 12.1, and they dealt 11% of the trial boss damage. Their pairs read 130% or more three times in four, everyone else's about one time in twenty-five, and a Nightblade without it reads like everyone else. Measured the same way under their own cap, their own critical damage is 97% at the median. That leaves them 58 points of room under the cap where others have 53, so they reach their cap no sooner than others reach theirs. (The 72% above takes a holder's pairs under 122 only, as everyone's; with theirs taken under 152, all players read 73% at the median, 51 to 92.)

Critical hits are 74% of boss damage in trials. The first 20 points from the group are worth about ×1.11 on a critical hit and the last ones nothing, and which effect supplies them does not matter. Major Force reads ×1.115 with under 10 other points on the hit and ×1.027 with 40 to 55. The trial groups here supplied a mean of 33 points on a critical hit. By the corrected cap model, 31% of critical damage was dealt at the cap, using 155 for holders and their measured own critical damage where there are enough pairs. Counted directly, 21% of the critical pairs in large groups sit on 125% and another 13% read above it, nearly half of those a holder's.

That is why the pool is worth as much as Major Breach while no single member of it is worth more than +2.1%. Two estimates of the pool bracket its value: +10.9% from the corrected cap model (10.0% if players have 5 more points of their own than the model fits), and +9.0% to 9.2% from chaining the measured factors with no model at all. The model uses a cap of 125 for other players and 155 for holders of Above and Beyond, and measures a holder's own critical damage under 152 when at least 30 pairs are available (error 12 of section 5.2).

![Figure 6](figures/fig6-critical-ceiling.svg)

**Figure 6.** The critical multiplier climbs with the points the group supplies and stops at 125% (155% for the holders of Above and Beyond, who are among these pairs). Top: measured from 593,553 pairs of a critical and a normal hit in large groups (median and middle half). Bottom: the share of those pairs exactly at the cap.

| Points from the group on the hit | Pairs | Measured critical damage: median | Middle half | Pairs exactly at 125 |
|---|---:|---:|---:|---:|
| none | 16,217 | 74.0% | 62.1 to 87.8% | 0.2% |
| 1 to 10 | 13,907 | 84.0% | 75.6 to 94.8% | 0.6% |
| 11 to 20 | 64,013 | 92.0% | 75.0 to 102.0% | 0.9% |
| 21 to 30 | 108,405 | 104.2% | 94.0 to 113.0% | 3.9% |
| 31 to 40 | 100,568 | 112.0% | 102.5 to 119.2% | 10.6% |
| 41 to 50 | 91,529 | 118.0% | 108.9 to 125.0% | 24.7% |
| over 50 | 198,914 | 125.0% | 122.4 to 126.9% | 44.0% |

**Weapon and spell damage: one buff per rank.** Minor Brutality with Minor Sorcery already standing changes nothing, and the same holds for the Major pair and for Minor Savagery and Prophecy. So each pair is one buff, and since version 12.1 the game says so itself (section 4.6). Major and Minor Courage, Powerful Assault, Pearlescent Ward, Aura of Pride and Resonating Glyphic add flat amounts on top, worth more to a player with less weapon damage of their own.

**Damage done looks like one sum.** Major Slayer's 10% reads ×1.071 to ×1.075, and the Berserks fall short of their tooltips in the same proportion. That fits one sum shared with the damage-done bonuses a player already has (Champion Point stars, Minor Slayer, set bonuses): 33 to 41 points already in it would give those factors. The sum itself was not measured. Each such bonus read about three quarters of its tooltip here.

**Damage taken is another sum**, and little else is in it. The Vulnerabilities and Touch of Z'en share it (section 4.11), and they are the only effects here that are worth nearly the percentage their tooltips give.

### 4.4 Where a buff is read, and which skills do not answer

A hit names the cast it came from, so the attacker's buffs are known at the cast as well as at the hit (765,191 pairs with both known).

- **Buffs are read at the hit.** Ticks that differ in Major Courage only at the hit read ×1.057 (13,246 pairs). Ticks that differ only at the cast, with the buff alike at both hits, read ×1.0000. The same holds for the eleven other buffs tried. A damage over time put down without a buff gains it the moment the buff arrives.
- **A few skills are fixed at the cast.** Barbed Trap and Fulminating Rune: casts made with Major Courage hit ×1.13 and ×1.11 harder at the median than casts made without, the hits alike. Shatterspike Mantle may be a third (×1.08, on 57 ticks).
- **Some hits barely move with weapon and spell damage**: light attacks (dual wield reads ×1.0000 at the median over 548 pairs), Bash, the status effects' own ticks, some procs. Of 79 skills with 40 or more Major Courage pairs, 57 answer in full or more and 17 hardly at all. Skills that hardly answer hold 13% of the damage that skills with a measured answer dealt under Major Courage in trials.

So Major Courage and its kin are valued skill by skill. That gives +4.0% for Major Courage in trials, where one pooled factor would say +4.3%.

### 4.5 Who provides them

![Figure 7](figures/fig7-providers.svg)

**Figure 7.** Who a buff came from. Of the boss damage dealt under each buff, the share where another player's copy stood. In trials half of the damage under Major Brutality had another player's copy; in four-player groups it is mostly the player's own, and so is Minor Berserk.

The table splits each buff's uptime by whose copy stood. The four columns after the uptime are in its unit, shares of the boss damage, and add up to it: the damage dealt under the player's own copy only, under someone else's only, under both, and under a copy that only the line at the start of a fight lists, which does not say whose it is (section 3.1). (The table counts the players' own hits and leaves out their pets', so an uptime can differ by a point from the one in section 4.2.) "Share from someone else" is the part of the uptime where the log shows another player's copy standing, alone or beside the player's own.

The fourth column matters for one buff, Major Brutality or Sorcery: 8 points of its uptime in trials, and 30 in four-player groups. Those copies are the players' own, as far as the log can show. Nearly all of them are one ability id, 183049, which comes with a skill: a player with a morph of Tome-Bearer's Inspiration on a bar (Inspired Scholarship or Recuperative Treatise) has the buff for as long as the skill is there. The game writes one gained line for it, and after that only the lists at the fights' starts name it. The bars bear that out. Of the 26,433 lists of a player with the skill on a bar, 26,123 name the id, and of the 42,973 of a player without it, 153. This skill is the largest source of the buff: over all boss fights its copy stood on 54 points of the uptime in trials and on 70 in four-player groups, and on 19 and 42 of them it was the only one. Where a line does name a caster, for this id or for the other one (267554), it was the player who had the buff, every time in 11,398 lines.

| Buff | Trials: uptime | the player's own copy only | someone else's only | both | the log does not say | share from someone else | 4 players: uptime | share from someone else |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Aura of Pride | 10% | 0.0% | 9.8% | 0.0% | 0.0% | 100% | 1% | 100% |
| Pearlescent Ward | 73% | 0.7% | 72.6% | 0.0% | 0.0% | 99% | 17% | 96% |
| Lucent Echoes | 79% | 0.4% | 78.0% | 0.0% | 0.4% | 99% | 56% | 96% |
| Powerful Assault | 38% | 0.5% | 37.1% | 0.0% | 0.0% | 99% | 22% | 93% |
| Major Force | 57% | 0.9% | 56.3% | 0.0% | 0.0% | 98% | 13% | 94% |
| Major Slayer | 41% | 0.9% | 40.4% | 0.1% | 0.0% | 98% | 6% | 92% |
| Major Courage | 79% | 4.8% | 73.7% | 0.0% | 0.0% | 94% | 49% | 94% |
| Minor Brutality or Sorcery | 84% | 5.4% | 72.7% | 5.8% | 0.0% | 94% | 68% | 79% |
| Major Berserk | 31% | 4.1% | 23.8% | 3.0% | 0.0% | 87% | 7% | 83% |
| Minor Savagery or Prophecy | 93% | 13.7% | 74.4% | 4.8% | 0.0% | 85% | 80% | 56% |
| Minor Courage | 51% | 7.3% | 38.1% | 4.3% | 1.0% | 84% | 21% | 71% |
| Minor Berserk | 78% | 22.5% | 39.5% | 15.6% | 0.1% | 71% | 60% | 20% |
| Major Brutality or Sorcery | 94% | 36.6% | 24.9% | 23.8% | 8.3% | 52% | 84% | 16% |
| Minor Force | 51% | 46.2% | 3.8% | 1.1% | 0.0% | 10% | 27% | 16% |

In trials Major Brutality or Sorcery is as much the group's buff as the player's own: half of the damage under it had another player's copy standing. In four-player groups it is personal. Minor Berserk is the group's in trials and the player's own in small groups.

Who applies each effect in the boss fights, as shares of its applications, with roles guessed from taunts and healing (section 3.7), and how many players applied it in a fight: the median, with the middle half where that is wider. Where the shares add up to less than 100%, the log names no player for the rest. Counted over every fight instead, trash included, no share in the trial half of the table moves by more than 38 points, and none in the four-player half by more than 16.

| Effect | Trials: tanks | healers | damage dealers | players applying it per fight | 4 players: tanks | healers | damage dealers | players applying it per fight |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tremorscale | 100% | 0% | 0% | 1 | 100% | 0% | 0% | 1 |
| Runic Sunder | 100% | 0% | 0% | 1 | 100% | 0% | 0% | 1 |
| Lucent Echoes | 99% | 0% | 1% | 1 | 100% | 0% | 0% | 1 |
| Pearlescent Ward | 99% | 0% | 1% | 1 | 99% | 0% | 1% | 1 |
| Crimson Oath's Rive | 99% | 0% | 1% | 1 | 100% | 0% | 0% | 1 |
| War horn's larger pools | 44% | 54% | 2% | 1 (1 to 2) | 65% | 14% | 21% | 1 |
| Crusher | 87% | 12% | 2% | 2 (1 to 2) | 98% | 2% | 0% | 1 |
| Powerful Assault | 52% | 45% | 2% | 1 | 55% | 29% | 16% | 1 |
| Major Courage | 1% | 96% | 3% | 1 | 15% | 52% | 33% | 1 |
| Resonating Glyphic | 3% | 93% | 2% | 1 |  |  |  |  |
| Major Force | 18% | 79% | 3% | 2 (1 to 2) | 50% | 16% | 34% | 1 |
| Aura of Pride | 42% | 53% | 5% | 1 |  |  |  |  |
| Major Slayer | 6% | 88% | 7% | 1 | 32% | 14% | 55% | 1 |
| Major Brittle | 46% | 36% | 18% | 1 | 1% | 16% | 83% | 1 |
| Minor Force | 4% | 73% | 23% | 4 (3 to 7) | 3% | 0% | 97% | 1 (1 to 2) |
| Minor Brittle | 60% | 10% | 29% | 2 (2 to 3) | 80% | 3% | 17% | 1 |
| Major Vulnerability | 63% | 4% | 32% | 1 (1 to 2) | 97% | 1% | 3% | 1 |
| Minor Courage | 38% | 28% | 34% | 2 (1 to 2) | 71% | 6% | 22% | 1 |
| Calculated Defense | 61% | 4% | 35% | 1 |  |  |  |  |
| Major Breach | 59% | 5% | 36% | 3 (2 to 4) | 84% | 1% | 16% | 1 (1 to 2) |
| Minor Breach | 41% | 7% | 52% | 10 (8 to 11) | 57% | 2% | 41% | 3 (3 to 4) |
| Off Balance | 10% | 36% | 53% | 3 (2 to 4) | 18% | 16% | 65% | 1 |
| Minor Vulnerability | 37% | 9% | 53% | 5 (4 to 7) | 46% | 5% | 49% | 2 (1 to 3) |
| Bright Harbinger | 16% | 27% | 57% | 1 | 0% | 33% | 67% | 1 |
| Standard of Might | 39% | 1% | 60% | 1 | 24% | 0% | 76% | 1 |
| Shattering Knife | 23% | 15% | 62% | 1 | 0% | 0% | 100% | 1 |
| Behemoth's Vulnerability | 35% | 0% | 65% | 1 |  |  |  |  |
| Major Berserk | 28% | 4% | 69% | 1 (1 to 2) | 48% | 0% | 52% | 1 |
| Minor Berserk | 2% | 26% | 72% | 6 (5 to 7) | 0% | 3% | 97% | 2 (1 to 3) |
| Exploitation | 24% | 3% | 73% | 1 |  |  |  |  |
| Minor Brutality or Sorcery | 22% | 4% | 74% | 2 (2 to 3) | 26% | 2% | 71% | 1 (1 to 2) |
| Heat Shock | 23% | 1% | 76% | 1 |  |  |  |  |
| Major Brutality or Sorcery | 12% | 8% | 80% | 4 (3 to 5) | 7% | 7% | 86% | 1 |
| Traumatic Burns | 10% | 0% | 90% | 2 (1 to 3) | 18% | 0% | 82% | 1 |
| Crystal Weapon | 6% | 0% | 94% | 1 |  |  |  |  |
| Roar of Alkosh | 3% | 0% | 97% | 1 |  |  |  |  |
| Minor Savagery or Prophecy | 1% | 0% | 99% | 3.5 (2 to 6) | 1% | 0% | 98% | 1 (1 to 2) |
| Magical Banner | 0% | 1% | 99% | 1 (1 to 2) | 26% | 0% | 74% | 1 |
| Chilling Knife | 1% | 0% | 99% | 1 (1 to 2) |  |  |  |  |
| Touch of Z'en | 0% | 1% | 99% | 1 | 0% | 10% | 90% | 1 |
| Shattering Banner | 0% | 0% | 100% | 1 (1 to 2) |  |  |  |  |
| Bloody Knife | 0% | 0% | 100% | 1 |  |  |  |  |
| Venomous Knife | 0% | 0% | 100% | 1 |  |  |  |  |

In a group of four the healer rule seldom fires: it found a healer in about a quarter of those boss fights. In the rest, either the group had no healer, or its healer dealt more than 4% of the damage and reads as a damage dealer. This pilot did not tell the two apart. So the damage dealers' columns in the right half of the table probably hold some healers.

This matters for what an effect costs. In these trial fights a tank dealt 0.8% of the boss damage at the median, a healer 0.7% and a damage dealer 11.8%. So a tank or a healer has little damage of their own for a buff to cost them, and a damage dealer has far more. That is the scale of such a cost and not a limit on it (section 5.4). Section 6 builds on this.

### 4.6 Game versions

For the effects with enough pairs in every version, the arithmetic did not move. What moved is the factors of the pool effects, which depend on what else is standing.

| Effect | 11.2 | 11.3 | 12.0 | 12.1 |
|---|---:|---:|---:|---:|
| Major Breach | ×1.1465 (1,404) | ×1.1461 (3,264) | ×1.1505 (2,531) | ×1.1415 (1,895) |
| Minor Breach | ×1.0699 (755) | ×1.0718 (1,350) | ×1.0774 (1,446) | ×1.0742 (730) |
| Crusher | ×1.0416 (4,534) | ×1.0360 (10,039) | ×1.0386 (9,047) | ×1.0180 (6,314) |
| Major Vulnerability | ×1.0951 (2,904) | ×1.0951 (6,359) | ×1.0951 (9,025) | ×1.0952 (3,648) |
| Minor Vulnerability | ×1.0498 (602) | ×1.0498 (1,692) | ×1.0500 (1,546) | ×1.0515 (1,020) |
| Major Courage | ×1.0566 (5,921) | ×1.0592 (10,253) | ×1.0557 (5,946) | ×1.0512 (3,176) |
| Powerful Assault | ×1.0403 (2,931) | ×1.0407 (4,577) | ×1.0378 (7,134) | ×1.0338 (4,558) |
| Major Slayer | ×1.0774 (4,158) | ×1.0767 (6,514) | ×1.0649 (7,569) | ×1.0677 (2,440) |
| Major Berserk | ×1.0732 (992) | ×1.0726 (2,981) | ×1.0672 (4,060) | ×1.0596 (2,374) |
| Minor Berserk | ×1.0408 (3,176) | ×1.0387 (6,612) | ×1.0361 (6,746) | ×1.0333 (4,547) |
| Major Force | ×1.0656 (1,090) | ×1.0828 (2,637) | ×1.0742 (1,339) | ×1.0282 (1,768) |
| Lucent Echoes | ×1.0522 (542) | ×1.0550 (809) | ×1.0524 (1,089) | ×1.0538 (246) |
| Minor Brittle | ×1.0462 (3,903) | ×1.0467 (9,247) | ×1.0468 (7,092) | ×1.0469 (2,768) |
| Pearlescent Ward | ×1.0225 (904) | ×1.0222 (2,798) | ×1.0211 (1,175) | ×1.0201 (1,164) |
| Aura of Pride | ×1.0322 (1,348) | ×1.0331 (1,565) | ×1.0301 (1,409) | ×1.0308 (1,570) |

Factors on a hit in large groups, with the number of pairs. Major Vulnerability and Minor Brittle hold within 0.001. Lucent Echoes stays within ×1.052 to ×1.055, Major Breach within ×1.141 to ×1.151 and Major Courage within ×1.051 to ×1.059. Crusher fell from ×1.042 in 11.2 to ×1.018 in 12.1, because its pool filled up: on its pairs the other effects on armour had taken 8,900 to 9,900 resistance on average in the three earlier versions and 13,100 in 12.1, about 1,000 of it Exploitation's. Major Force fell from between ×1.066 and ×1.083 to ×1.028, probably for the same reason in its own pool; the survey has no measure of that one by version. Minor Vulnerability reads ×1.0498 to ×1.0500 in three versions and ×1.0515 in 12.1, where two thirds of its pairs come from one trial and read ×1.053; it has a quarter of Major Vulnerability's pairs.

Two things the game itself changed, both in version 12.1. Exploitation became 2,974 penetration for the group (section 4.11). And Sorcery and Prophecy were taken out:

| Share of players' hits with the effect standing, large groups | 11.2 | 11.3 | 12.0 | 12.1 |
|---|---:|---:|---:|---:|
| Major Brutality | 84.9% | 90.0% | 84.1% | 89.9% |
| Major Sorcery | 43.3% | 72.5% | 72.0% | 0.2% |
| Minor Brutality | 64.2% | 53.5% | 62.4% | 75.0% |
| Minor Sorcery | 57.1% | 77.4% | 52.8% | 0.0% |
| Major Savagery | 52.6% | 43.6% | 54.8% | 71.4% |
| Major Prophecy | 73.0% | 62.6% | 55.6% | 0.4% |
| Minor Savagery | 98.9% | 98.5% | 75.6% | 71.8% |
| Minor Prophecy | 0.2% | 15.3% | 55.3% | 0.0% |

Minor Sorcery and Minor Prophecy are last seen on 27 September 2026, the last day of 12.0. A community guide to Update 51 ([Hack The Minotaur](https://hacktheminotaur.com/eso-guides/eso-update-51-ultimate-guide/), dated that day) says the update removes Major and Minor Sorcery and Prophecy and has Brutality and Savagery cover both weapon and spell values. The Minor Brutality or Sorcery row reads alike on both sides of that change: ×1.048 to ×1.053 in all four versions. The Major pair has few such pairs before 12.0, but counted more loosely it reads alike in all four too (section 5.4). Critical chance measures +6.2 points in 12.0 against +7.3 in 12.1.

So a patch can change a buff's value in two ways, and only one is in the patch notes. The first is the constants: tooltip numbers, the 500 per 1%, the caps of 125 and 155, which buffs exist. Those can be watched: re-measuring one needs a few thousand pairs, which for Major Breach took this logger the ten weeks of 12.1. More loggers would shorten that. The second is what groups choose to run. That means any ranking is "of these groups, in these versions".

### 4.7 The claim, tested

**Major Breach: backed, in both sizes.** It is the largest single effect by a wide margin in both group sizes, and larger in four-player veteran groups than in trials. In trials it stayed first when a reviewer re-ranked the effects by game version, without the logger, and without the ten players with the most damage (on an earlier form of the table, with one factor per effect).

**A critical damage buff: backed in trials for the pool, not for any one buff, and not backed as kept up in four-player groups.** In trials the group's critical damage effects together added about as much as Major Breach. But they share one cap, and no single effect added more than +2.1%. In the four-player fights the pool added +3.8% to 4.4%, a third of Major Breach's value there. The room exists: with so few points supplied, Major Force, Lucent Echoes and the two Brittles would each be worth +3.5% to +5.0% in a four-player group if always up. So the claim may be good advice that these groups did not follow. The logs do not show it as the second most valuable thing they had.

**Major Courage: real, but mid-table.** In trials it is the sixth largest single effect as kept up, inside a cluster this data cannot rank. By what it would add if always up, it is behind Major Breach, Major Vulnerability, Major Brutality or Sorcery, Major Slayer and Major Berserk. Minor Breach and Alkosh are ahead of it by one armour estimate and level with it by the other (section 5.1); Minor Brutality or Sorcery and Minor Vulnerability are level with it. It is the largest effect that healers kept on the group: they made 96% of its applications in these trials, and 94% of it came from someone other than the player hitting. That is probably what "best value" meant: a mid-sized buff from a player with little damage of their own to lose. Read by who carries what, the rule holds up better than it does by size. Major Breach added most of what tanks carry, Major Courage most of what healers carry, and tanks and healers between them carry the critical damage pool (section 6.1).

**What the claim leaves out.**

- Minor Breach: +5.4% in trials and +6.1% in four-player groups. It is almost always there, so nobody notices it.
- Major Brutality: +8.2% in trials and +7.2% in four-player groups, at least twice Major Courage in both, and second only to Major Breach among single effects. It is nearly always there too, on 93% and 84% of the boss damage, much of it from a skill on the player's own bar (section 4.5).
- Major Vulnerability: a wide gap between what it added and what it would add if always up, +4.2% against +9.5% in trials. Only Roar of Alkosh's is wider, as measured from pairs (+1.2% against +6.9%); by the resistance model Alkosh would add +5.3%, and Major Vulnerability's gap is the widest.
- The two Minor buffs, Brutality and Savagery (with Sorcery and Prophecy, before 12.1): each worth about as much as Major Courage, and each mostly given by another player.

### 4.8 The status knife

The status knife's debuff (section 3.8) has nothing to do with the size of a hit, and neither has a status effect on the target: a hit with one more status effect on its target than the hit before reads ×1.0000 over 146,665 pairs in the trial boss fights, for players without the passive described at the end of this section. So the knife has no row in the tables above. What follows is from 12-player veteran trials.

**It spread through the year.** By the line of section 3.7, the debuff standing on 5% or more of a fight's boss damage, 268 of the 1,175 boss fights had it (23%), in 61 of the 189 logs, thrown by 54 people. That was 6% of the fights of version 11.2, 9% of 11.3, 24% of 12.0 and 58% of 12.1. One player threw it in 238 of those fights and two in 30. By the role guess of section 3.7 the thrower was a damage dealer in 59% of the cases, a healer in 22% and a tank in 19%. In the fights that had it, its uptime was 73%. The knife's own hits are small, 0.3% of a fight's boss damage at the median. Over half of the knives that carried the debuff also set Off Balance, which has a row in the table of section 6.1: 51 of 90, counted by player and session.

**It adds status-effect hits.** The table sets the 4 seconds on each side of a gap, with the debuff standing, against the gap itself: 239 gaps, 2.9 seconds long at the median, in 128 fights of 47 logs, with 36,377 boss hits inside them and 92,800 beside them. Each gap is set against its own edges, so the gaps' column holds the gaps' rates on their edges' hits or seconds. The rows marked as controls are things the knife cannot change.

| On a trial boss | With the debuff | In the gaps | Ratio or difference [95%] |
|---|---:|---:|---:|
| Sundered, Chilled, Concussion, Overcharged or Diseased applied, per ordinary hit | 0.136 | 0.111 | ×1.22 [1.17, 1.28] |
| The same, by the players who did not throw the knife | 0.127 | 0.105 | ×1.21 [1.16, 1.26] |
| Those five effects' damage, per ordinary hit | 1,160 | 964 | ×1.20 [1.13, 1.28] |
| Damage of Burning, Poisoned and Hemorrhaging, per second | 61,133 | 58,997 | ×1.04 [1.00, 1.07] |
| All eight status effects' damage, of boss damage | 14.8% | 13.7% | ×1.08 [1.04, 1.12] |
| Status effects standing on the boss, of eight | 7.53 | 7.49 | +0.04 [−0.02, +0.10] |
| *Control:* ordinary hits per second | 36.6 | 37.7 | ×0.97 [0.96, 0.99] |
| *Control:* the size of an ordinary hit | 16,248 | 16,230 | ×1.00 [0.98, 1.02] |
| *Control:* the same, by the players who did not throw | 16,911 | 17,090 | ×0.99 [0.97, 1.01] |
| *Control:* share of the ordinary hits made by the throwers | 9.9% | 11.5% | ×0.86 [0.83, 0.90] |
| *Control:* ordinary hits that are direct | 45.9% | 47.4% | −1.5 points [−2.2, −0.8] |
| *Control:* ordinary hits that are critical | 50.9% | 50.7% | +0.2 points [−0.4, +0.9] |

With the debuff standing, the five status effects that deal their damage in one hit when they are applied were applied 1.22 times as often per ordinary hit, and 1.21 times as often by the players who did not throw the knife. Burning, Poisoned and Hemorrhaging dealt 1.04 times as much damage per second. They tick for seconds after they are applied and go on ticking through a gap of 3 seconds, so a gap shows only part of what the debuff does for them. The count of status effects standing on the boss did not move, for the same reason and because nearly all eight stood either way.

A doubled chance did not double the status effects: by the gap test the five were applied 1.22 times as often, not twice. A looser look agrees. Over whole fights, a player who did not throw the knife put 1.15 times as many status effects on the boss per hit while the debuff stood as while it did not [1.09, 1.24], and a thrower 1.29 times as many [1.11, 1.50]. That is the whole-fight comparison that section 5.4 sets aside for the gain, because the time with the debuff differs from the time without it in other effects too, so it is a second look and no more. Why the figure is not higher is not established. One candidate: much of what applies a status effect may do so every time, and a larger chance does nothing for that.

**What that is worth.** While the debuff stood it added +1.35% to boss damage [0.91, 1.87]: +1.04% [0.71, 1.43] from the five effects that are dealt in one hit, and +0.31% [0.04, 0.57] from the three that tick. At its uptime of 73% that is **+1.0% of a fight's boss damage**, and [0.7, 1.4] by the same resampling of logs. With the spread between other debuffs' gaps added (below), the interval is **[0.5, 1.5]**, and that is the one this paper quotes. All of it is status-effect damage, which is 11.6% of all trial boss damage. The five's part is the secure one: with that spread added, the ×1.22 it rests on reads [1.13, 1.32]. The three's part is not: their ×1.04 per second reads [0.98, 1.09], which takes in ×1.00.

The knife gained nothing through the Minor debuffs that status effects bring with them. In these logs five of them stood on 98% or more of the boss damage under their status effect: Minor Breach under Sundered, Minor Vulnerability under Concussion, Minor Maim under Chilled, Minor Magickasteal under Overcharged and Minor Defile under Diseased. Minor Brittle stood on 76% of the damage under Chilled and on 15% of the rest. Three of the six raise the damage a boss takes. Minor Breach was up for 99.9% of the damage with the knife's debuff and 99.9% in the gaps, Minor Vulnerability for 96.6% and 96.7%, and Minor Brittle for 82.7% and 85.9%.

**Is a gap like its edges?** Nearly. By the table's control rows an ordinary hit was as large in the gaps as beside them, ×1.00 [0.98, 1.02], and as often critical. But ordinary hits came about 3% faster in the gaps, the throwers made more of them (11.5% against 9.9%), and a slightly larger share of them were direct hits. Of ten effects the knife cannot touch, nine stood alike on both sides within their intervals, and Major Force stood 5 points more beside the gaps than in them. So a gap is a slightly busier moment than the seconds around it. That is why the ticking effects are counted per second: counted per ordinary hit, the faster hits of a gap would pass for the knife's doing.

**How far the figure depends on the method.** No further than its interval reaches. With all eight effects counted per ordinary hit the gain over a fight reads +1.15%, with all eight per second +0.84%, and with the status effects' damage taken as a share of the other damage +0.89%. With all gaps summed before they are compared, in place of each gap against its own edges, those three rules give +1.04%, +0.66% and +1.35%, and the rule of this section +0.80%. So every reading lies between +0.66% and +1.35%, inside the interval above. The summed readings are the less sound ones: by them an ordinary hit looks about 3% larger in the gaps, which comes from the mix of gaps and not from the gaps themselves (section 5.2). With any one of the 47 logs left out, the figure of this section stays between +0.9% and +1.1%.

**By game version.** The figure reads lower in the latest version. In 12.1, where 58% of the fights had the knife, it reads +0.75% [0.22, 1.29] over 112 gaps in 23 logs, against +1.4% [0.4, 2.7] in 12.0 and +1.3% [0.8, 2.2] in 11.3, each interval with the spread between other debuffs added. Version 11.2 has too few gaps to say. The intervals overlap, so a change between versions is not shown. Of the four versions, 12.1 is the nearest to the game as it is now.

**The same test on other debuffs.** A lapse of some other debuff should not come with fewer status effects. So the gap test was run on every other debuff the survey follows on a target that has 40 or more such gaps: 23 debuffs, with 44 to 1,404 gaps each. Left out are the eight status effects themselves and the six Minor debuffs named above, which come and go with a status effect. Beside those gaps the five status effects were applied ×0.90 to ×1.20 as often per ordinary hit as inside them. Of the 23, 15 read ×1.00 within their intervals and 8 did not, where chance would put one outside. So the test does not always read nothing where there is nothing. Its readings average ×1.02, and beyond what their intervals allow they differ from one another by about 3.2%. For the three ticking effects' damage per second that figure is 2.0%, over the 15 debuffs for which the right answer is known. The picture is the same in the fights the knife's debuff never stood in: ×0.89 to ×1.19, and a spread of 3.1%. Both spreads are in the knife's interval above. The knife's ×1.22 is larger than all 23. The nearest to it is Abyssal Ink's ×1.20, which shows how the test can be misled: beside Abyssal Ink's gaps an ordinary hit was ×1.19 the size it was inside them, so those were moments of another kind. Beside the knife's gaps an ordinary hit was the same size (×1.00), and its ratio holds among the players who did not throw it (×1.21).

**The gain on other debuffs.** The gain, which is what this paper quotes, can be checked the same way, and it fares better. Of the 23, 6 change nothing in the damage a boss takes: Major and Minor Cowardice, Major Maim, Major Defile, Minor Lifesteal and Taunt. Their gaps "added" −0.4% to +0.3% while the debuff stood, each within its interval of zero. Another 9 raise that damage by a factor measured from pairs (sections 4.1 and 4.2), and the test should read that factor on the status effects' share of the damage. All of them did, within their intervals: Major Vulnerability should read +1.12% and read +1.22% [0.79, 1.59], Major Breach should read +1.07% and read +1.20% [0.69, 1.68] and Roar of Alkosh should read +0.83% and read +0.85% [0.28, 1.52]. The furthest off was Major Brittle, which should read +0.52% and read +1.03% [0.46, 1.66]. The other eight raise some damage, or may, and have no factor to be held against. Over the 15 with an answer the test was off by −0.01 points on average, and its intervals are 0.5 points either way at the median. That is what it can resolve: about half a point of boss damage while a debuff stands.

**The knife's gaps, cut other ways.** By the rule of this section, each gap against its own edges, the gaps under 3 seconds read ×1.24 and the longer ones ×1.20, and the players who did not throw the knife ×1.21. By the seventh reviewer's count the edge before a gap alone reads ×1.195 and the edge after it alone ×1.245, and with 20, 30 or 40 ordinary hits asked of a gap the ratio is ×1.22 each time. The sixth reviewer's cuts were made earlier, on sums over all gaps (the rule of error 10 in section 5.2), and by them the ratio stayed between ×1.18 and ×1.24: with the first second or two beside each gap left out, with the throwers' own hits left out, with either edge alone, and without the log that has the most gaps.

**What it costs.** Where one damage dealer alone threw it (124 fights, 39 people), that player dealt 1.10 times the boss damage of the median other damage dealer of the fight (middle half 0.80 to 1.47), and the knife's own hits were 7% of the thrower's boss damage. No shortfall shows. The difference comes to 1.3% of the group's boss damage in the throwers' favour, with an interval from 2.9% in their favour to 0.4% against. So a cost of up to 0.4% of the group's damage is not ruled out, which would be 40% of the gain. This covers damage dealers only. Healers and tanks threw two fifths of the knives, and what the cast or the slot costs them is not in the logs. As with Alkosh and Z'en in section 6.1, this compares people.

**The Warden's passive is already full on a trial boss.** One more route to value would be Wild Adaptation, a Warden Class Mastery that 36 people in these logs held, all of them in versions 12.0 and 12.1. The game's text for it: "Gain [an amount of] Weapon and Spell Damage for each status effect on your target, up to a maximum". Its holders' pairs show the steps. The first status effect on a target is worth ×1.073 on a hit [1.063, 1.082], the second ×1.061 [1.055, 1.070], the third ×1.036 [1.030, 1.040] and a fourth nothing (×1.000), from 12,489 pairs by 34 of the holders. Together the three are worth ×1.180, taken from the steps before they are rounded, and for everyone else every step reads ×1.000. Those pairs are on every enemy of every fight, and most of them are not on a boss, where fewer than three status effects are rare. On a trial boss three status effects stood anyway: in the fights where the knife's debuff never stood, 3% of the boss damage was dealt with fewer than three. So the knife adds nothing by this route in trials. In four-player veteran fights 23% of the boss damage was dealt with fewer than three, so there it might. But only 27 of those 441 fights had the debuff, thrown by 3 people, which is too few to measure anything.

### 4.9 The blind pass and its comparison

The two readings found effects in three of the four preregistered kinds. The name reading found 12 own, 18 from another player, and 26 put on the enemy by players; the ID reading found 21, 11 and 23. Neither found an effect put on by the enemy itself.

| Kind | Name reading | ID reading |
|---|---:|---:|
| Own | 12 | 21 |
| From another player | 18 | 11 |
| Put on the enemy by players | 26 | 23 |
| The enemy's own | 0 | 0 |

The comparison against the paper's frozen list gave these verdicts:

| Reading | Same | Inconclusive | Not comparable | Not judged | Different | In doubt | Paper misses |
|---|---:|---:|---:|---:|---:|---:|---:|
| Name | 26 | 11 | 7 | 6 | 1 | 1 | 8 |
| ID | 9 | 4 | 36 | 2 | 0 | 0 | 9 |

"Not judged" means the effect flipped but did not show a hit-size change under the pass rule. The name reading also found one clean placebo, and neither reading found a tied placebo. These are findings of the test, not proof that every candidate is a useful group effect.

The name reading's misses from another player were Bright Harbinger, Calculated Defense, Exploitation and Shattering Banner. The ID reading also found a bundled Major Defile and Standard of Might unit. On the enemy, the misses were a four-name Knife bundle (Bloody, Chilling, Shattering and Venomous Knife), Heat Shock, Traumatic Burns and Behemoth's Vulnerability. The scanner tracks ID 32949 as attacker-side Major Defile, separately from the target-side placebo. That alias has fewer than 40 eligible pairs, so it has no value estimate. Each damage candidate was added to the paper's pair-factor method and value tables; Appendix A carries the values by context. Exploitation has since been moved to the effects on armour (section 4.11). The name reading had errors 14 and 17 of section 5.2 as well, both readings had error 16, and neither was run again.

Resonating Glyphic (ability ID 194207) was not a ranked finding. Its first failure in both readings was the size condition: a normal tick on the attacker side in the "others" category. It had 3,073 pairs in the name reading and 3,292 in the ID reading, and read ×1.015 and ×1.016 there, where the test asks for a change of at least 2.5% from an effect that another unit gives. That scanner had error 13 of section 5.2, which hit this effect hardest, but in the paper's own scan the factor was the same before the fix and after it (×1.018). Section 4.10 measures it with the paper's own method.

### 4.10 Resonating Glyphic, a buff whose strength changes

Resonating Glyphic is an ultimate of Curative Runeforms, an Arcanist skill line that other classes can take by subclassing, and costs 200 Ultimate. It puts a glyphic on the ground for about 15 seconds, which heals the players around it and gives them "up to 200 Weapon and Spell Damage". By the game's text both follow the glyphic's health, which starts at 70% and "grows stronger the more you damage it".

So the buff has no one size. The log writes the glyphic's health about once a second, but its number runs the other way from the game's text: it starts full and falls as players damage the glyphic. The glyphic's own heals follow what has been taken off, almost one for one. They are 1% of its largest heal while the logged health is full, about half with half of it gone and three quarters with three quarters gone. A hit's **strength** is therefore taken as one minus the last logged health. By that reading the glyphic starts near nothing in these logs, not at the 70% of the game's text. Groups filled it fast: 92% of the 9,174 pulses were at 95% strength or more, and 5% were under 5%, all of them in a glyphic's first 1.1 seconds.

| What changed between the two hits (large groups) | Pairs | Factor on a hit |
|---|---:|---:|
| The buff came or went, at under 5% strength | 648 | ×1.004 [1.002, 1.008] |
| The buff came or went, at 95% strength or more | 2,316 | ×1.021 [1.019, 1.022] |
| of those, it was gained | 319 | ×1.029 [1.024, 1.033] |
| of those, it faded | 1,997 | ×1.020 [1.018, 1.021] |
| The buff stood at both hits; its strength went from under 5% to 95% or more | 734 | ×1.030 [1.028, 1.031] |
| The buff stood at both hits, at 95% strength or more | 33,204 | ×1.001 [1.001, 1.001] |

The first row is a check: a buff with almost no strength should change almost nothing. All but one of its pairs are gained ones, which read a little high. The fifth row is the best evidence that the glyphic does what it says, because the player had the buff at both hits and only its strength had changed. As it stands it reads high too: 27% of its pairs are of skills that climb from hit to hit by themselves. Without those it is ×1.026 [1.025, 1.027] on 529 pairs, and set against the same player's other pairs of the same skill it is ×1.024 [1.022, 1.026] on 320.

Gained pairs read higher than faded ones for nearly every buff (section 5.4). Most other buffs of weapon and spell damage have about as many of each, so their median sits between the two. At full strength 86% of this buff's pairs are faded ones, so its factor there is taken as the mean of the two. That uses the 270 gained and 1,679 faded pairs of skills that answer weapon and spell damage or have too few pairs to tell, each scaled by how its skill answers Major Courage where that is measured (section 4.4): ×1.024 [1.023, 1.026]. That agrees with the pairs above in which only the strength changed. It is 0.44 of Major Courage's gain measured the same way; the tooltips' ratio, 200 against 430, is 0.47.

That gives two estimates of its value in veteran trials:

| Estimate | Added over all fights | Gained in the fights that had it | If always up |
|---|---:|---:|---:|
| The tables' rule: one factor from all the pairs, whatever the strength | +0.1% | +0.8% [0.7, 0.9] | +1.7% |
| The full-strength factor, gained and faded pairs weighed alike, scaled by the strength at each hit | +0.2% | +1.0% [0.9, 1.2] | +2.3% |

Most of what lifts the second estimate is the even weighing, and not the strength. The same factor without the strength gives +1.1%. With all pairs pooled it is +0.9%, with the strength or without. The step from the tables' figure to that one comes from simpler rules: this estimate gives every player the same factor and a skill with few pairs the full effect, where the tables use a player's own factor when there are pairs enough, and a typical skill's answer. Following the strength changes little because the glyphic stood at 95% strength on average over the damage dealt under its buff. The tables and the order of section 6.1 use the first estimate, which is the lower and is made as every other effect's is.

- **Few groups had it.** It was in 153 of the 1,175 trial boss fights, from 33 logs. That is why it adds so little over all fights: by the tables' rule, no more than the largest placebo does by the same arithmetic (section 5.1). Its factor on a hit is well outside the placebos' range. Four-player groups had it in three boss fights, all from one log, so there is no figure for them.
- **Two people cast most of it.** One was the main caster in 69 of those fights and kept it up for 63% of the boss damage, for +1.4% by the second estimate. Another was in 38, all in one log: 42%, for +1.0%. The 10 others share 46 fights: 26%, for +0.5%. The estimate gives all of them the same factor, so the difference is how long they kept it up.
- **Filling it costs almost nothing.** The damage dealt to glyphics came to 0.8% of the group's damage over their lives. 87% of it came from hits that also struck an enemy at the same moment, so by this count about 0.1% was taken from the enemies.
- **Its healing is not counted.** It is a healing ultimate first, and this paper measures damage only.

### 4.11 Touch of Z'en and Exploitation, two effects that one factor does not fit

Version 0.6 gave each of these two effects one factor, and noted that it did not know why both read so little in the pairs where they faded: Touch of Z'en ×1.039 when gained and ×1.009 when it faded, Exploitation ×1.044 and ×1.000. Neither has one strength. It changes from hit to hit, and it can be read off the fight. That explains the two readings, though not in the same way for both.

**Touch of Z'en is worth what its wearer keeps on the target.** By the game's text it makes a target take 1% more damage for each damage over time effect that its wearer has on it, up to 5%. Those effects are in the log. A second pass over the 406 logs counts them at every hit: an effect of the wearer's counts when its ability also deals ticks of damage.

| The wearer's damage over time effects on the target (large groups) | Pairs in which Touch of Z'en came or went | Factor on a hit | By the rule |
|---|---:|---:|---:|
| none | 139 | ×1.000 [1.000, 1.000] | ×1.000 |
| 1 | 221 | ×1.010 [1.009, 1.012] | ×1.010 |
| 2 | 351 | ×1.020 [1.019, 1.022] | ×1.019 |
| 3 | 297 | ×1.030 [1.029, 1.032] | ×1.029 |
| 4 | 190 | ×1.040 [1.038, 1.043] | ×1.035 |
| 5 | 267 | ×1.051 [1.047, 1.057] | ×1.043 |
| 6 or more | 140 | ×1.048 [1.046, 1.056] | ×1.043 |

"By the rule" is one sum with whatever Vulnerabilities stood on the same hits: players call that additive. When the debuff was gained its wearer had 3.4 such effects on the target on average, and when it faded 1.3. That accounts for about two thirds of the difference between the two readings: by the rule they would be ×1.029 and ×1.010. The rest is the gap that other effects show too (below).

The table alone does not show that it is one sum. From two effects up it reads above the rule, and as near to a full 1% for each effect. The test is the pairs in which Touch of Z'en stood at both hits, which do not depend on it coming or going (groups of every size, nearly all of them large). Where the number rose by one the hit rose to ×1.0096 (6,048 pairs), and where it fell by one the hit fell to ×0.9921 (5,638 pairs). Where the number changed and stayed at five or more, the hits read ×1.0008 (19,064 pairs), as they do where the number did not change (×1.0007). With both Vulnerabilities standing a further point is worth 0.84% of a hit [0.83, 0.84], over 7,224 pairs in 56 logs. One sum with them says 0.84%. If the debuff multiplied with them instead, it would be 0.97%.

**Burning, Poisoned and Hemorrhaging count.** These three status effects tick, and each is a damage over time effect like any skill's. Where one of them alone came or went under Touch of Z'en, the hit moved by 0.9% (2,720, 2,555 and 724 pairs), and it did the same for the wearers' 27 other effects. In trials they were 1.8 of the 5.3 effects that stood on average. Without them five or more would have stood on 29% of the damage under the debuff, and not on 66%.

So each hit is now given the points its wearer's effects made at that moment. Weighted by damage, the number was 4.3 in trials, and five or more on 66% of the damage. In four-player groups it was 2.0, and five or more on 9%. That gives +3.3% in the trial fights that had it, where version 0.6 had +3.1%, and +1.4% in the four-player ones, where it had +0.8%. With five at all times the same fights would have had +3.9% and +3.7%. All 45 of those four-player fights had one wearer, and in 42 it was the same player, who did most of the group's healing in 39 of them and kept about two such effects up. (The tables of sections 4.5 and 6.1 count this player as a damage dealer, because the role guess asks a healer to deal under 4% of the damage.) So what the debuff is worth depends on who wears it.

**Exploitation is penetration, so its worth is what the armour leaves it.** It is a passive of the Sorcerer's Dark Magic line, which other classes can take too. Since game version 12.1 its text reads "Attempting to activate a Dark Magic skill grants you and your group 2974 Offensive Penetration for 20 seconds" (10 seconds at its first rank). That is as much as Minor Breach takes, but it sits on the attacker. The earlier versions of this paper gave it one factor, and also followed the wrong thing beside it: the passive itself, which has the same name and stands on the Sorcerer alone (error 14 of section 5.2).

The resistance model of section 4.3 says what a pair should read from the resistance left on the target. These pairs were kept out of its fit, so they test it:

| Resistance left for Exploitation to take (large groups) | Pairs | Factor on a hit | By the resistance model |
|---|---:|---:|---:|
| 2,974 or more | 444 | ×1.073 [1.070, 1.078] | ×1.070 |
| some, but less than that | 156 | ×1.031 [1.010, 1.044] | ×1.032 |
| none | 629 | ×1.001 [1.000, 1.003] | ×1.000 |

The table leaves out 155 of the 1,384 pairs: 46 by players with no fitted penetration, and 109 with a ratio outside the range that the model's fit takes (×0.97 to ×1.28). With those 109 left in, its rows read ×1.073, ×1.030 and ×1.000.

About half of the pairs had nothing left to take: 51% of those in which it was gained and 52% of those in which it faded. So the median of either set falls on the edge between two answers, and a small gap between the sets moves it a long way. There is such a gap: at like resistance left, the pairs in which it was gained read higher. That is how the two medians came to be ×1.044 and ×1.000. The mix of targets hardly differs, and with one mix for both sets the table's pairs still read ×1.040 and ×1.007.

It is now valued with the armour debuffs, band by band, with the resistance model as the second estimate, and it counts in their sum as they count in its own. That gives +1.9% [1.4, 2.4] in the trial fights that had it, where version 0.6 had +1.4%, and +1.9% by the model. 39% of the damage dealt under it met no resistance that it could take. The two estimates agree partly because their differences cancel. Where the others had taken 11,000 to 14,000, which is 42% of the damage under it, the bands read ×1.032 and the model ×1.042; everywhere else the bands read higher than the model.

**That figure could be off by nearly half.** Valued from the pairs in which it was gained alone, the same fights would have had +2.7%, and from those in which it faded alone +1.1%.

- **It is common in the latest version.** No fight before 12.1 had it, so it stands on few fights of the whole year. Of the 223 trial boss fights of 12.1, 144 had it (65%), and over all of those 223 it added +1.1%.
- **Four-player groups have no figure.** Only 8 boss fights in 2 logs had the buff. The 28 fights of version 0.6 were mostly a Sorcerer with the passive. In those 8 all of the damage under it met resistance that it could take, and both estimates put them at about +5%. That is what it can be worth to a group with few other armour debuffs, and not a measurement of one.

**What is left.** Here each pair is set against the rule for its own hits. With one effect or more up, the pairs in which Touch of Z'en was gained read 0.2 to 0.4 points of a hit above it, and those in which it faded up to 0.2 below it (at one to three effects; only 12 faded at four or more). At two effects, for example, they read ×1.022 and ×1.017, and the rule says ×1.019. That is the gap that other effects show (section 5.4). The table stands further above the rule, by 0.5 points at four effects and 0.7 at five, for two reasons. Nearly all of the pairs there are gained ones. And the table sets the middle factor against the middle rule, while the rule itself differs from pair to pair: at five effects it is ×1.043 with both Vulnerabilities standing and ×1.050 with neither. Pair by pair the excess is 0.2 and 0.4 points.

Exploitation's gap is larger for its size. The gained and the faded pairs read ×1.078 and ×1.067 where the target had room for all of it, ×1.042 and ×1.018 where it had room for some, and ×1.006 and ×1.000 where it had none. Most of the damage under it falls where little or nothing was left, so there the gap is a large part of what it gives. Why it is so wide is not established.

## 5. How far to trust it

### 5.1 Checks the method passes

- **Known answers.** Major Vulnerability to four digits in every version; critical damage effects ×1.0000 on normal hits; a buff whose twin already stands ×1.0000 on 9,340 pairs.
- **Placebos.** In large groups all 52 placebo measurements lie between ×0.9991 and ×1.0054, and the 37 with 1,000 or more pairs between ×0.9991 and ×1.0011. In small groups, 45 lie between ×0.9938 and ×1.0075. Pushed through the same arithmetic as the value table, the placebos "added" at most 0.14% in trials and 0.31% in four-player fights. A figure under that means nothing.
- **Two estimates of armour.** The factor measured in bands and the fitted resistance model give Major Breach +10.6% and +10.3%, Minor Breach +5.4% and +4.7%, as kept up in trials. For what an effect would add there if always up, the two give Major Breach +11.7% and +11.3%, Minor Breach +5.5% and +4.8%, and Roar of Alkosh +6.9% and +5.3%; for the five smaller debuffs they agree within 0.3 points, and for Exploitation they give +3.5% and +3.1%. The value table shows the first of each pair, and the table of section 6.1 both. For Alkosh, which stood on a fifth of the damage, the gap is wide and the model's figure is the safer one. A likely reason, not shown: the bands apply factors measured in the groups that ran Alkosh to the groups that did not, while the model knows each player's own penetration.
- **A second implementation.** A reviewer rewrote the log scanner from the format alone. It agreed hit for hit on 99.87% to 100% of two trial logs and built the same pairs.
- **Not one person's numbers.** The trial factors do not move when the logger is left out, nor when the ten people with the most damage are.
- **Stable across versions** for the effects with enough pairs in each, as section 4.6 shows.

### 5.2 Errors found in the instrument

Seventeen errors were found in the survey's own tools, each of which would have passed a casual look. The first two were found while building it, the next five by reviewers, the eighth while looking for the status knife, the next three in the status knife's own test (two by reviewers and one while acting on a review), the twelfth after version 0.4, while checking [a guide to the game's damage formulas](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/reference/damage-and-mitigation.md) against the pairs, the thirteenth while measuring Resonating Glyphic, the next two after version 0.6, while asking why two effects read so little when they fade (section 4.11), and the last two after version 0.7, when the same logs were read again for another purpose ([issue #680](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/issues/680)). Sixteen are fixed; the eighth is worked around by the id-specific second pass.

1. The first scanner kept one copy of an effect per ability id. The game keeps one per caster, so a second caster's copy was closed by the first one's faded line.
2. A refresh written as faded, hit, gained was counted as a change, which put thousands of false changes into the pairs.
3. Ability 120015 is named Major Courage and is not the +430 buff. It is one of five ids with no caster that come and go together in nine logs. It is now followed apart.
4. The game writes a unit's death line before the killing hit of the same millisecond, so the killing hit lost the target's debuffs.
5. The placebos were not held to the same distance-from-a-change filter as the real effects. Fixing that took the worst small-group placebo from +2.2% to +0.8%.
6. Hits inside a refresh were recorded as dealt with the effect. Tested: true for debuffs on the target (×1.0000 on 29,804 pairs), false for buffs on the attacker (×0.979 on 5,003 pairs). Such hits are now kept out of every pair.
7. The first value table counted Fated Fortune, the Arcanist's own passive, among the group's critical damage effects, and used a second cap of 155 for the hits that read over 125. That second cap is real, but it belongs to some players, not to some hits (error 12).
8. The scanner follows effects by name, and the game called the Chilled status effect Chill until version 12.1. So in the 301 logs of the three earlier versions Chilled was not followed at all. The second pass of section 3.8 follows it by id, and in version 12.1, where both see it, the two agree on 99.7% of boss hits. The main scan is left as it was: a status effect does nothing to the size of an ordinary hit (section 4.1), so no figure of the value tables depends on it.
9. The gap test of section 3.8 first counted the damage of Burning, Poisoned and Hemorrhaging per ordinary hit. Those three tick by the clock, and ordinary hits come about 3% faster in a gap, so the rule counted the faster hits as the knife's doing. They are now counted per second.
10. The same test first summed all gaps and all edges and compared the sums. Gaps differ in length and in the fights they come from, so the sums compared two different mixes of moments, and by them an ordinary hit looked about 3% larger in the gaps than beside them. Each gap is now set against its own edges, where an ordinary hit is the same size on both sides.
11. The gap test's own check, the same test on other debuffs' gaps, was first run on six debuffs. All six read ×1.00 within their intervals, and the text concluded that a lapse of a debuff does not by itself come with fewer status effects. Of the 23 debuffs that have gaps enough, 8 read otherwise. The check now takes all of them, for the five effects and for the three, and the spread it finds is part of the knife's interval.
12. The tools gave every player a critical damage cap of 125 and measured holders' own critical damage like everyone else's, from pairs under 122. The Above and Beyond holders' cap is 155 (section 4.3). The fix now gives a holder the 155 cap and measures their own critical damage from pairs under 152, requiring 30 or more pairs. Of the 104 holders with critical-pair records, 92 meet that threshold; their own critical damage has a median of 97.0. The others use the prior per-player estimate or its 72% default. The app's own sheet of penetration and critical damage already gave holders 155; the survey's tools did not.
13. When a buff's caster is a summoned unit, the game can remove that unit first and write the buff's faded line after it, with caster 0. The scanner keeps one copy per caster (error 1), found no copy to close, and left the buff standing until the player died or the log next added or removed the player's own unit. Resonating Glyphic's caster is always such a unit, and 1,294 endings of its buff were lost. Such a line now closes the copies whose caster has gone. Among the effects that raise boss damage it was rare: Minor Vulnerability was the most affected, on 0.13% of the boss hits that had carried it. The blind pass's scanner (section 3.9) keeps copies the same way and was not run again.
14. Exploitation was followed by its name. The passive that a Sorcerer carries all the time (31389 and 45181) has the same name as the buff that a Dark Magic skill gives the group (62319 and 62320), so a Sorcerer with the passive read as having the buff. Of the damage marked as dealt under it in version 0.6, 7% had the passive alone in trials and 65% in four-player fights, among them every fight before version 12.1, when the buff did not exist. It is now followed by the buff's own ids. The other effects that version 0.5 added were checked for the same fault. One was found to have it, Calculated Defense, on 0.01% of the boss damage, and was left as it was. That check missed Standard of Might, and it did not cover the effects that were in the survey before (error 17).
15. Touch of Z'en and Exploitation were each given one factor for every hit, though the strength of both changes from hit to hit (section 4.11). And Exploitation's penetration was missing from the sum that the armour debuffs draw on, so the resistance model took it for the players' own: their fitted penetration was 5,600 at the median and is now 5,200. Both effects are now valued by their strength at each hit, and that sum counts Exploitation.
16. Every effect on a player was closed at their death, and a buff was followed only from the first line that says it was gained. But many buffs stand on through a death, or were up before the log first saw the player, and then the game writes no gained line for them. They read as off until some later line named them. That made their uptime too low. It also made false pairs, two hits with the buff on both that were taken for one hit without it and one with it, and those read ×1. The survey now settles each copy by the next line that names it, and reads the list of lasting buffs in the line written for each player at the start of a fight (section 3.1). The error was largest for the buffs players give themselves. Major Brutality or Sorcery goes from 72% of the trial boss damage to 93%, and from 39% of the four-player boss damage to 84%. About three fifths of the rise in trials is from deaths and the rest from the lists; in four-player groups about 70% of it is from the lists. Minor Slayer, which has no value here, goes from 33% to 86% in trials. What a group gives moved little: Minor Courage from 48% to 51%, Major Berserk from 30% to 31%, Major Courage not at all.
17. Seven more effects were followed by a name that something else has too, as Exploitation was (error 14). In six of them the other thing is always the wearer's own, and nothing shows that it raises a hit: the passive of the set behind Powerful Assault, Pearlescent Ward, Lucent Echoes, Merciless Charge and Sul-Xan's Torment, and the class mastery behind Calculated Defense, which also gives its caster a short shield by that name. The seventh is Standard of Might, a name that covers three things. One comes from the standard itself (32950) and changes no hit. One is its caster's own buff (32956), which reads ×1.11 in trial groups and in version 11.2 was all that anybody gained. The third is the buff for the group (32948), which came with version 11.3 and reads ×1.03 to ×1.04. Version 0.7 took all three for the group's buff, and the first draft of this version took two of them for it, until its reviewer told them apart. The first six are now followed by the id of the buff that the group gets. For Standard of Might the caster's own is followed too, but its factor comes from the other players alone (section 3.1), and its fights before version 11.3 count as fights without it. The review of the finished version found an eighth case, a small one: Bright Harbinger's Templar has a larger buff of their own, which reads ×1.08 where the group's reads ×1.04. It is now handled in the same way, which takes 0.0002 off its factor in trials and 0.0013 in four-player groups.

Fixes 3 to 6 moved the main factors in large groups by 0.002 at most, and all but two of them by under 0.001. Fix 7 changed the critical damage pool from +16.1% to the +9 to 11% reported here. Fixes 9 to 11 were made before the status knife's figure was published: fix 9 took it from +1.0% to +0.8%, fix 10 to the +1.0% reported here, and fix 11 widened its interval from [0.7, 1.4] to [0.5, 1.5] (section 5.3).

Error 12 was fixed in the tools and the value tables in version 0.5. An independent check of the cap model reproduces the pool's boss-damage values: +10.92% in trials, +4.37% in veteran four-player fights and +2.03% in normal dungeons; with five more points of players' own critical damage, +10.04%, +4.13% and +1.98%. The corresponding shares of critical damage at the cap are 31.1%, 7.6% and 0.3%. What the fix moved in version 0.5 was small. In trials, the model's second estimate for Major Force went from +2.9% to +2.8%. The four-player pool went from +4.4% to +4.3%, and from +5.0% to +4.9% in the fights that had it. In normal dungeons the pool went from +2.1% to +2.0% (from +2.7% to +2.6% in the fights that had it); Minor Savagery or Prophecy from +1.6% to +1.7%, from +2.7% to +2.8% in the fights that had it, and from +2.3% to +2.5% at the measured points; and the model's estimate for a player's own Minor Force from +1.4% to +1.3%. The figures measured from pairs did not change.

Fix 13, with Resonating Glyphic followed as well, moved no other effect's gain in the fights that had it by more than 0.1 points in trials, or by more than 0.15 points in four-player groups.

Fixes 14 and 15 took Exploitation from +1.4% to +1.9% in the trial fights that had it, and Touch of Z'en from +3.1% to +3.3%, and from +0.8% to +1.4% in four-player groups. Exploitation lost its place in the four-player order (it read +4.2% there). Of the other effects, Crimson Oath's Rive moved most as measured from pairs, from +2.1% to +1.9%, and no other by more than 0.1 points in the fights that had it. (If always up, Crystal Weapon's went from +1.3% to +1.5%.) The resistance model's figures for four-player groups moved by up to 0.3 points (Major Breach, from +12.1% to +12.4%), and its figures there for an effect that is always up by up to 0.6. Its figure there for every armour debuff together went from +25.8% to +26.3%.

Fixes 16 and 17 took Major Brutality or Sorcery from +6.0% to +8.2% in the trial fights that had it, which are now all of them, and from +5.1% to +7.2% in four-player groups, where it passes Minor Breach. In trials Major Berserk goes from +2.3% to +2.5%, Minor Berserk from +2.4% to +2.5% and Standard of Might from +1.0% to +0.8%; in four-player groups Standard of Might goes from +1.3% to +0.9%. The first two have a higher factor now, because their false pairs are gone. No other effect in the order tables of section 6.1 moved by more than 0.1 points in trials or 0.2 in four-player groups, in the fights that had it. Of the two contexts' figures for an effect that is always up, these moved by more than 0.2 points: in trials Major Brutality or Sorcery's from +8.4% to +8.8%, Major Berserk's from +5.9% to +6.2%, Standard of Might's from +3.4% to +3.0% and Shock Weakness's from +1.9% to +1.7%; in four-player groups Standard of Might's from +4.2% to +3.7%, Runic Sunder's from +4.0% to +3.8%, Bright Harbinger's from +5.7% to +5.5%, and Exploitation's, which only 8 fights had, from +8.2% to +6.8%. More errors may remain.

### 5.3 The reviews

The survey tools and this text were written by an AI assistant (Claude) working on the logger's files at the maintainer's request, in one day, extended for version 0.4 three days later, and corrected for version 0.4.1 the day after. Versions 0.5 and 0.6 followed on 12 and 13 December, and 0.7 after them on the 13th. Version 0.8 followed on 31 December. Three review passes of the analysis followed, a fourth of this text, a fifth of the sections on what to bring that version 0.2 added, a sixth of what version 0.3 added, a seventh of the status knife's test as corrected after the sixth, an eighth of what version 0.4.1 changed, a ninth of what version 0.6 added, a tenth of what version 0.7 changed, and an eleventh and a twelfth of version 0.8, one of its analysis and one of its numbers. Two reviews of the finished version came last. Each reviewer but the last, which was GitHub Copilot, was a separate instance of the assistant with a fresh context, given the tools and the outputs but not the reasoning behind them, and told to find what was wrong.

- **The instrument.** The first reviewer rewrote the scanner from the log format alone and compared the two hit for hit on two trial logs: 99.87% to 100% agreement, and the same pairs.
- **The inference.** The second recomputed the value table and attacked its reasoning. Out of these two reviews came errors 3 to 7 above, the separation of the group's critical damage from the player's own, and the skill-by-skill valuation of Major Courage, which lowered it from +4.2% to +3.9%.
- **The late additions.** The third checked the three rows that entered the ranking last: the two "either" pairs and critical chance. It found no bug that moves a figure by more than 0.1 point and rebuilt the rows its own way: Major Brutality or Sorcery +6.0% to +6.5% against the table's +5.9%, the Minor pair +4.1% to +4.5% against +3.9%, Minor Savagery or Prophecy +3.8% against +3.7%. It also took three claims down a peg, as section 5.4 records, and noticed that 12.1 had removed Sorcery and Prophecy, which the tools had not.
- **This text.** A fourth pass checked every number in this paper against the survey's outputs. The generated tables and figures held. About forty typed numbers and sentences were corrected, most of them sentences that said more than the numbers under them.
- **The order of section 6.** Version 0.2 put the order as one of return on investment. A fifth pass checked those sections against the outputs. It found one count over the wrong fights: who applies each effect had been counted over every fight, trash included, beside gains measured on bosses. The count now runs over the boss fights. No role's share in that version's trial table moved by more than 5 points, and the median number of players applying an effect rose in nine cells of the tables, by two at most. The other generated columns held. It found two wrong statements and about twenty places that said more than the outputs or were unclear, and it took down the section's main claim: an order by what each effect added is an order by return on investment only among effects that cost alike, and the damage a carrier deals is the scale of a cost, not a limit on it. One guess it asked to have tested turned out wrong: the players who carried Z'en were not healers (section 6.1). A second look, at the corrections, found one new sentence that said too much, on what a tank carries in a group of four, and that was corrected too.
- **Version 0.3.** The maintainer asked for three changes. The order is no longer called a return on investment, because the investment is not measured: section 6 now says what a group should prioritise, by each effect's real-world effect on boss DPS. The tables' headings are in plainer words ("uptime" for "stood on", "fights that had it" for "brought in"). And the status knife was looked for and measured (sections 3.8 and 4.8), which turned up error 8 of section 5.2. No figure of version 0.2 changed. The list of section 6.2 is new advice, though: its order is new, and so are its words on Touch of Z'en and the status knife.
- **The status knife, and the sixth review.** The knife's figure was taken four times, and that history is part of how far to trust it. The first, +1.3%, set the status effects' share of the boss damage in all gaps against their share in all edges. A check then showed larger hits in the gaps, so the draft of version 0.3 took the status effects' damage per ordinary hit: +1.0%, with the part of the three ticking effects called a floor. The sixth reviewer rebuilt the gaps from the table of hits and matched every count. It then showed that "a floor" was wrong, which is error 9 of section 5.2: with the three counted per second the figure fell to +0.8%, or +0.9% by the reviewer's own count of the seconds. Asking why hits should be larger in a gap at all led to error 10, and with each gap set against its own edges the figure is the +1.0% of section 4.8. The reviewer also ran the test on six other debuffs' gaps as a placebo, which became part of the tool (section 4.8), and asked for the output behind a claim of section 5.4 that had none: that effects the knife cannot touch stand more while its debuff stands, in the two looser comparisons. They do. It found a rule of the gap test missing from section 3.8, places where the old names of the measures were left, table headings that were still unclear, and three faults in the list of section 6.2: a sentence on its order that the list did not follow, no word on Touch of Z'en, and no word on why the critical damage pool is second there and unranked in the table. All were corrected. Not checked by this review: the looser comparison inside 30-second slices, what UESP and ESO-Hub say of the script, and whether the game limits how often a status effect can be applied to one target.
- **The seventh review, and after it.** The sixth review left the knife's test changed twice (fixes 9 and 10) and its sections rewritten, so a seventh reviewer was given that test alone: the tool, its outputs and those sections. It recomputed the figure from the table of gaps with its own code and matched it (×1.22, +1.35% while the debuff stood, +0.99% over a fight). It found the gaps again with its own finder and matched their count and their sums. By simulation on the real gaps it put the method's own bias under 0.1% on the ratio and under 0.01 points on the gain. And it read the edge before a gap and the edge after it alike (×1.195 and ×1.245, which do not differ beyond their intervals). Its main finding is error 11 of section 5.2: the placebo test stood on six debuffs, all of which read ×1.00 within their intervals, and of the 13 others that have gaps enough, six do not. So the sentence that a lapse of some debuff does not come with fewer status effects went too far, and the knife's interval was too narrow. The reviewer's own widening gave [0.56, 1.47], and the tool, once changed, [0.57, 1.44]. It also found two sentences that put the range of the rules' readings beyond the interval, where it is not; that four of the six debuffs raise damage, so that the gain on their gaps should read their factor and not nothing; that Chilled brings Minor Maim, and Minor Brittle only in part; a rule of the tool that would go wrong on a gap with no ordinary hit, which no gap of these logs is; and four sentences that said more than their figures, or said it loosely. All were corrected. Acting on it, the author made the same check on the three ticking effects, which the reviewer had not asked for, and that widened the interval again, to [0.5, 1.5]. No reviewer has seen these corrections. They were checked against the tool's output, and the wider interval against a second calculation by another route, and no further. Not checked by this review: how the second pass reads the knife's debuff and finds its throwers, the role guesses and the cost of throwing, the method behind the Wild Adaptation figures, the four-player figures, whether the six debuffs that read outside ×1.00 have some tie of their own to status effects, and anything about the game's own rules.
- **Version 0.4.1.** One more instance of the assistant checked the new text against the outputs of its scripts and the scripts against the tools. Every number matched, and the scripts' unchanged rows gave back the tables. It found four sentences that said more than the outputs: that the mastery explains most of the pairs over the cap (it explains under half); that "over the cap" meant one thing in section 4.3 and another in 5.2; that the tools had put a holder's own critical damage near everyone else's (for a third of them it was a default); and that no other figure in trials moves, when the script had then rerun only the pool and critical chance. It now reruns every figure that rests on the cap model, and section 5.2 lists what moves. It also found three unclear sentences and six smaller points. All were acted on except one of the smaller points: a row of the table in section 4.1 still gives 125, the cap of everyone but the holders. A review of the pull request that published this version then found three more statements that went too far: two in the project's formula guide beside the paper, and the claim that the mastery explains the werewolf form's bleed hits over the cap, which needed its figure (section 5.4). It also found five smaller points: the count of reviews above, a limit of "under 0.2 points" that one rounded figure seemed to break, three sentences that still gave 125 for everyone, figures typed in the text that mixed version 0.4's model and the corrected one, and a share that could be read two ways. All were acted on. No reviewer has seen these last corrections; they were checked against the outputs and no further.
- **Version 0.6.** One more instance of the assistant was given section 4.10 and its scripts. It reproduced every row of the table of strengths, both estimates and the split by caster, and it replayed the fix of error 13 on all 406 logs: six copies closed too early, 69 seconds in all, none of them the glyphic's. Its main finding was that the draft credited the higher estimate to the glyphic's changing strength, when most of it comes from weighing gained and faded pairs evenly. It also found that the pairs whose strength alone changed read high, because some skills climb by themselves; that the draft named one of the two main casters and not the other; wrong pair counts; and numbers in other sections that were still version 0.4's. All were acted on. Two things were measured after it: that the glyphic's heals follow its logged health (section 4.10), and how the uncertainty grows for small effects (section 5.4). A review of the pull request that published this version then found that the first statement of that uncertainty did not hold for every effect, that section 4.9 had mixed two ways of counting the blind test's findings by kind, and about a dozen smaller points, several of them older than this version. They were acted on. No reviewer has seen these last corrections; they were checked against the outputs and no further.
- **Version 0.7.** One more instance of the assistant was given section 4.11, its scripts and the changed tools. It counted the effects of Touch of Z'en's wearers again from the raw logs with a scanner of its own, and the number agreed at every hit that both had under the debuff. It rebuilt both tables of section 4.11, the values and the two errors with its own code. They matched, but for one count: who wore the debuff in four-player groups, which the draft had read from a table of something else. Its main finding was that the draft said too much for Exploitation. The draft said that its gained and faded pairs differ only as other effects' do, when the gap is nearly half of its worth, and that a different mix of targets had set the two apart, when it hardly did. The reviewer also found that the table of Touch of Z'en does not by itself show one sum with the Vulnerabilities; that the ticking status effects count among the five, which the draft did not say; two sentences of section 4.6 that section 4.11 contradicts; and about ten smaller points. All were acted on, and the figures they needed were measured again with the survey's own loaders, except the test of one effect at a time (section 5.4), which is the reviewer's own. Not checked by this review: the critical damage part of the value tables, the normal dungeons and the figures as drawn. A review of the pull request that published this version then found five more things. Section 4.11 measured in two ways how far Touch of Z'en's pairs stand above the rule, and did not say so. The summary and sections 3.6 and 6.1 still gave a tenth to a fifth for three armour debuffs whose uncertainty section 5.4 puts at a quarter to two fifths. Section 4.7 gave Major Vulnerability the widest gap between what was added and what could be, where the table of section 4.2 gives it to Roar of Alkosh. And the account of what moved left out two figures and named a change that had not been made. All are corrected, and no headline figure changed. No reviewer saw those last corrections.
- **Version 0.8.** Two more instances of the assistant reviewed it. One was given the new rule for deaths and lists, its scripts and the text about it. It wrote its own reader of the raw logs, with its own account of when a buff stands, and got the uptimes of Major Brutality or Sorcery, before the fix and after it, to within 0.1 points in trials and exactly in four-player groups. On pairs of its own choosing, hits that version 0.7 took for the arrival of the buff read ×1.001, as the rule says they should. Its main findings were about what the draft said. It had not named the skill that most of the buff comes from, which changes the advice from keeping the buff up to keeping the skill on a bar. It had quoted the log's agreement with the rule without saying that this covers about half of the time in question; the limits in section 5.4 are this reviewer's. And Standard of Might still mixed its caster's own buff with the group's (error 17). All were acted on. It did not check the value model, the factors by skill, the critical damage pool, the normal dungeons or the figures as drawn. The other reviewer traced the numbers in the text to the outputs of the scripts. It found no wrong headline figure, and twelve passages to correct: among them a claim about what had not moved that held only for the fights that had an effect, one check whose output had not been saved, a sentence about the app that had been out of date since 13 December, and a sentence credited to the wrong version's reviewer. Then two reviewers read the finished version together with the changes it made to the app: another instance of the assistant, and GitHub Copilot. Neither found a wrong number. The first found Bright Harbinger's two sizes, that this text did not say how the caster's own Standard of Might was kept apart, a figure missing from section 5.2's list of moves, and a claim in the list of changes that went further than section 5.4. All are corrected. No reviewer has seen these last corrections.

These reviews are independent of the author's chain of reasoning. They are not independent of its blind spots: a model reviewing a model shares its training. No person with expert knowledge of ESO's combat formulas has checked this work, and that is the review it most needs.

### 5.4 What is not established

- **The real uncertainty is wider than the intervals.** Pairs in which an effect was gained read higher than pairs in which it faded: ×1.060 against ×1.050 for Major Courage, ×1.150 against ×1.138 for Major Breach. Something the survey does not follow moves with the buffs. Compared on like hits, the gap is about a third to half a point of a hit's damage either way for most effects, whatever their size. That is 4% of Major Breach's value, 5% of Major Slayer's and 6% of Major Courage's, but 10% of Powerful Assault's, 11% of Minor Courage's, 12% of Aura of Pride's, 15% of Pearlescent Ward's and 17% of Crusher's. Roar of Alkosh, a larger effect, is at 14% all the same, and Minor Force at a third. The placebos' drift does not explain it. Those shares compare medians. The tables take a mean of the armour pairs with the extremes drawn in, and from gained or faded pairs alone that moves further: by 11% either way for Major Breach, but by 26% for Tremorscale, 27% for Runic Sunder, 37% for Crusher and 56% for Crystal Weapon, which is worth only about +0.5%. Touch of Z'en, which stood apart in version 0.6, shows the usual gap once each pair is set against the rule for its own hits (section 4.11). Exploitation still stands apart: by medians its gap is 60% of its value, and its +1.9% in trials would be +1.1% from the faded pairs alone and +2.7% from the gained ones (section 4.11). The intervals also hold each factor fixed.
- **The cluster cannot be ranked.** Major Courage, the two Vulnerabilities, Minor Brutality or Sorcery and Minor Savagery or Prophecy sit within 0.5 points of each other in trials.
- **Why Brutality and Sorcery do not stack is not pinned down.** Within a rank the evidence is strong for the Minor pair: it holds inside versions 11.2, 11.3 and 12.0 separately, and inside single players (of 34 with pairs both ways, 97% show the gap). How a Major of one kind combines with a Minor of the other is not settled. The few hundred pairs that could tell do not agree with each other.
- **Major Brutality or Sorcery's uptime rests on a rule.** It rose by 21 points in trials and 44 in four-player groups with the rule of section 3.1 for what the log leaves out (error 16). The hits bear the rule out. In 861 pairs (97 logs, 229 players) version 0.7 had the buff come on between the two hits and this version has it on at both. If version 0.7 were right they would read about ×1.10, as the pairs do in which both see it come on (×1.103 [1.100, 1.106], 2,077 pairs in 218 logs). They read ×1.0009 [1.0005, 1.0016], which is the noise floor. (In both groups of pairs, Major Sorcery, a critical chance buff or Empower was allowed to change too, because none of them changes the size of these hits.) Only 18 of the 861 are from four-player groups, where 30 of the 84 points of uptime rest on copies known only from the list at a fight's start. For those the log itself is the check. In 3,536 cases it wrote of such a copy again before the player died or left, and in 3,518 what it wrote says that the copy had stood. That leaves about half of their time open, because the player died or left first. So this version's reviewer set limits to it, over all boss fights. In four-player groups the rule gives 85%. Counting those copies only up to the last line that shows them gives 79%, and counting the buff for as long as the skill of section 4.5 is on a bar gives 86%. In trials the three are 94%, 92% and 94%. If anything the rule reads low. A copy that no later line names is taken as ended at a death, but the lists show that this skill's buff outlasts one: in more than 5,000 cases it stood in the lists before and after a death with no line between that said it had gone. That costs about a point of uptime, and 2.4 points in the trials of version 11.2.
- **Its factor comes from few pairs, most of them from one version.** The factor comes from 673 stricter pairs, in which one of the two changed while the other was absent. Four fifths of them are from 12.1, where there is no Sorcery left to stand, and 11.2 and 11.3 have only 29. But by the looser rule of the test above, the pairs in which this version sees it gained read alike in every version: ×1.103, ×1.101, ×1.103 and ×1.105, on 224 to 1,053 pairs. (Those in which it faded read ×1.086 to ×1.102.) Version 0.7 had 64 pairs from 11.2 and 11.3 that showed no effect as a whole, and could not explain them. In 39 of them this version has one of the two buffs on at both hits, and those 39 read ×1.0000. The other 25 read ×1.091. 
- **Its value by skill is mostly borrowed.** Only 8 skills have 20 or more pairs of their own. The rest borrow Major Courage's skill-by-skill answers. The two agree where both exist (correlation 0.85 over 7 skills), and one factor for every skill would give +9.1%. If the skills without pairs of their own were given nothing, the row would read +0.6%.
- **Critical chance is measured loosely.** +7.2 points pooled, but 6.2 to 10.0 by game version, and 5.9 to 6.1 once the first 10 to 40 seconds after a fight starts or a player pauses are left out. A likely reason, not shown: at those moments the buff and other, unfollowed sources of critical chance are both still missing, which would push the figure up. Effects that cannot move critical chance read +0.4 points on average by the same arithmetic. The value table uses the game's own 6.0 points; over the measured range the row would read +3.7% to +6.4%.
- **The critical damage model is the weakest part.** Near the cap it reads high: with 40 to 55 other points on the hit, the critical damage effects together measured ×1.021 where a reviewer's fit of the model said ×1.044 (15,467 pairs). One critical pair in eleven reads 130% or more, with a second wall at 155%. Version 0.4 left both unexplained; version 0.4.1 identified the 155% wall as the cap of Above and Beyond holders (section 4.3), but not every pair over 125%. 96% of the pairs within 1.5 points of 155 are its holders'. Holders have three fifths of the pairs that read 130% or more, but only those up to 156.5% sit under their cap, and those are 48% of all the pairs that read 130% or more. Three quarters of the werewolf form's bleed hits read 130% or more, and nine in ten of those are a holder's under that cap. Not identified: the holders' pairs above 156.5% (16% of theirs in large groups, spread over their skills), and the other players' pairs at 130% or more (4.0% of theirs, rising by game version from 3.0% in 11.2 to 6.1% in 12.1). Of the other players' Hemorrhaging pairs, 16% read 130% or more.
- **Pairs speak for two thirds of the damage.** 32% of boss damage cannot pair: it has no hit of the same skill within 4 seconds, or it is a pet's (2.9 points of the 32). The value table treats those hits like the rest.
- **What the log never says cannot be followed.** A copy that stood on through a death counts only if a later line shows it, so one that no line names again is taken as ended. The game also writes an "updated" line, mostly when a caster renews a copy. After a death it proves nothing: by the hits, a fifth to a third of the copies that such a line names next had ended, so the rule takes them all as ended, and a little uptime is lost where they had not. In the other direction, about one in twelve of the copies that only a list names, and that nothing names again before the player's next death, seem to have gone before it (190 pairs in 32 logs). A buff that no line ever names is missing. Minor Slayer, which a set gives its wearer for good, is not in the table at all.
- **The cost is outlined, not measured.** Section 6 shows who carries each effect and how much damage that player deals. That gives the scale of a cost in the carrier's own damage and no limit on it: what the carrier would deal with something else in the slot is not in the logs. The slots are not alike either (a skill, a five-piece set, a monster set, a mythic item, an enchantment, an ultimate). Nothing here counts what else each could hold, what a tank or healer gives up in staying alive or keeping others alive, or the work of keeping an effect up. So the order of section 6.1 is an order of what each effect added, and an order of what is most worth bringing only among effects that cost alike. And nothing says what players would do without a buff they are used to being given.
- **The roles are guesses.** A tank who taunted once reads as a damage dealer, and so does a healer who deals over 4% of the damage. In the 9 trial fights where a "damage dealer" alone carried Crusher, that player dealt ×0.07 of a damage dealer's damage: a tank the rule missed. In a group of four the healer rule seldom fires at all. And a share of applications is a count of log lines, so a copy that is renewed more often, or lands on more units, weighs more in it.
- **The carrier's gap compares people.** Who is given an effect is not random, and the gap takes in everything else about the carrier's build and play. 16 people carried Alkosh in these logs and 18 carried Z'en; section 6.1 also shows the comparison for Crystal Weapon, Traumatic Burns and Chilling Knife. A carrier is found by a count of applications, on any enemy of the fight, and not by the set worn.
- **"Had it" is a line drawn at 5%.** Drawn at 1%, it moves no trial figure by more than 0.3 points. Drawn at 25%, it moves seven by more than 0.3, all of them effects with an uptime of two thirds or less in the fights that had them: Major Berserk most (+2.5% becomes +3.5%), then Major Vulnerability, Exploitation, Standard of Might, Major Slayer, Shattering Banner and Major Force. The first nine places change only within the groups of close neighbours that section 6.1 names, Major Slayer, twelfth, goes ahead of Bright Harbinger and Touch of Z'en, and Major Berserk, fourteenth, ahead of Touch of Z'en. The four-player figures move more: drawn at 1%, the critical damage pool reads +4.7% where the table has +5.0%, and drawn at 25%, eleven figures rise by 0.3 to 0.9 points, Major Vulnerability most (+3.6% becomes +4.6%). For a buff on the attacker, one player's own copy can cross the line: a trial damage dealer with a potion's Major Brutality for half the fight is about 6% of the boss damage.
- **The gain comes from the groups that chose the effect.** They may have had more room for it than a group that left it out.
- **Touch of Z'en's number is a count of log lines.** An effect of the wearer's counts when the log also shows its ability dealing ticks, on whatever target. An effect that ticks without a line of its own on the target, or one that the game counts and this rule does not, would be missed. The pairs follow the count step by step and stop at five. Version 0.7's reviewer also tried the wearers' effects one at a time. Each of the 15 that tick and had 30 pairs or more moved a hit by 0.8% to 1.0%, and each of the six that do not tick and had 100 pairs or more moved nothing. What a wearer's pet puts on the target is not counted, and whether the game counts it was not looked at.
- **Resonating Glyphic's figure rests on few casters, and on a reading of its strength.** Twelve people were the main caster in the 153 trial fights that had it, two of them in 107. That strength is one minus the logged health is inferred from the glyphic's own healing and from the hits, not from a statement of the game's. Only 139 pairs fall between 5% and 95% strength, too few to show that the buff grows in a straight line as the healing does. And its factor at full strength weighs 270 gained pairs as much as 1,679 faded ones (section 4.10).
- **The status knife's figure rests on little, and on another method.** It comes from 239 short gaps in 128 fights and not from pairs, and its test was corrected three times before this version, the last time with no review after it (section 5.3). Its interval, [0.5, 1.5], is as wide as the figure. Resampling the logs alone would give [0.7, 1.4]; the rest is the test's own noise, as the gaps of 23 other debuffs show it, and those debuffs are not the knife. Of the figure, 23% is from Burning, Poisoned and Hemorrhaging, and that part cannot be told from nothing on its own. Across the rules tried the figure runs from +0.66% to +1.35%, and in version 12.1 alone it reads +0.75% (section 4.8). A gap is a moment when a thrower was late, and such moments are a little busier than the seconds around them. Burning, Poisoned and Hemorrhaging outlast a short gap, so the gaps show only part of what the knife does for those three, and what a group loses over a whole fight with no knife at all is not measured. Two looser comparisons inside the same fights, the time with the debuff against the time without it over the whole fight and inside 30-second slices, read +2.6% and +2.1%. They were set aside, because effects the knife cannot touch moved with its debuff in both. Over whole fights all ten of them stood more while the debuff stood, by 5 to 20 points of uptime. Inside the slices all ten did again, by 1 to 5 points, three of them beyond their intervals. The cost was looked for only where one damage dealer alone threw the knife, and healers and tanks threw two fifths of the knives. It is not established why a doubled chance gave about 1.2 times the status effects, whether the game limits how often a status effect can be applied to one target, nor why the Warden's passive stops at three.
- **Small groups are mostly ten people.** They dealt 82% of the four-player damage. One logger, one circle, one megaserver.

## 6. What to prioritise

### 6.1 The order, by real-world effect on boss DPS

What a group should prioritise depends first on what each effect does in practice. This section orders the effects by that: **the boss DPS an effect added in the fights that had it, at the uptime the groups that ran it actually kept**. That is the "real-world effect" of this section's title: real fights, and the uptime real groups kept. The figure is still a calculated one, the same hits with and without the effect's multiplier (section 3.4), and not a difference measured between groups. The value over all fights marks an effect down for every group that never ran it. The value if always up is one no group gets: Major Vulnerability, Major Slayer and Major Berserk were up for about half of the damage even in the fights that had them.

It depends second on what an effect costs to bring, and the logs give only the outline of that (section 3.7). So this section also shows who carries each effect, and sets the gain against the damage that carrier deals, which is the scale of what carrying the effect can cost in the carrier's own damage.

To read the tables:

- **Each figure is that effect's with the rest of the group as it stood.** Effects in one pool take from each other (section 4.3), so the figures do not add up, and a group that already has a pool's large members gets less from the next one.
- **Close neighbours cannot be ordered.** The real uncertainty is up to about a tenth of most of the larger figures and a tenth to a fifth of most of those near +2%, but a quarter to two fifths for Runic Sunder, Tremorscale and Crusher, and nearly half for Exploitation (section 5.4). For an effect on armour the cell gives the two estimates of section 5.1 where they differ, and the rank goes by the lower. Otherwise it gives the 95% interval of section 3.6.
- **"Fights that had it"** is the share of the context's boss fights in which the effect stood on 5% or more of the boss damage, and **"uptime in those fights"** is the share of those fights' boss damage that was dealt while it stood.
- **"Gain if always up" is the ceiling**: what the effect would add over every fight of the context if it never dropped. Where it is far above the gain, uptime is what a group can still win. Two effects reach only six players each, so one carrier cannot bring them near their ceiling. Aura of Pride is a toggle that reaches six players and never its wearer, so with one wearer its uptime is mostly the share of the damage dealt by the players it reached: in three quarters of the trial fights that had it, it stood on 64% of the boss damage or less. Powerful Assault reaches its carrier and five more. For either, the rest of the ceiling would take a second carrier. For Behemoth's Vulnerability and Chilling Knife the ceiling comes out under the gain: figures that small are within the method's noise. For Touch of Z'en the ceiling keeps the number of effects its wearers had, 4.3 on average. Resonating Glyphic is an ultimate that lasts 15 seconds, and the healer who kept it up best had it on 63% of the boss damage.
- **"Who applied it"** lists the roles with a fifth or more of the effect's applications, each with its share of them: "tanks 59%" says that tanks made 59% of the applications, not that 59% of the tanks applied it. **"Players applying it per fight"** is the median number of players who applied it in a fight, with the middle half of the fights in brackets where that is wider than one number (section 4.5). Both count a player who put a buff only on themselves.

A buff that only its owner can have is left out (section 4.2). A buff that can come from the group or from the player is in, with whoever's copy stood. Major Brutality is the largest of those: 48% of the trial damage dealt under it had only the player's own copy, as far as the log shows, and 84% of the four-player damage (section 4.5).

#### 12-player veteran trials

| Rank | Effect | Boss DPS gained in fights that had it | Fights that had it | Uptime in those fights | Gain if always up | Who applied it (share of applications) | Players applying it per fight |
|---:|---|---:|---:|---:|---:|---|---:|
| 1 | Major Breach | +10.4 to 10.7% | 99% | 94% | +11.3 to 11.7% | tanks 59%, damage dealers 36% | 3 (2 to 4) |
| 2 | Major Brutality or Sorcery | +8.2% [8.1, 8.3] | 100% | 93% | +8.8% | damage dealers 80% | 4 (3 to 5) |
| 3 | Major Vulnerability | +5.0% [4.7, 5.4] | 78% | 56% | +9.5% | tanks 63%, damage dealers 32% | 1 (1 to 2) |
| 4 | Roar of Alkosh | +4.8 to 4.9% | 22% | 80% | +5.3 to 6.9% | damage dealers 97% | 1 |
| 5 | Minor Breach | +4.7 to 5.4% | 100% | 97% | +4.8 to 5.5% | damage dealers 52%, tanks 41% | 10 (8 to 11) |
| 6 | Minor Brutality or Sorcery | +4.3% [4.2, 4.4] | 91% | 91% | +4.8% | damage dealers 74%, tanks 22% | 2 (2 to 3) |
| 7 | Minor Vulnerability | +4.2% [4.1, 4.3] | 98% | 90% | +4.7% | damage dealers 53%, tanks 37% | 5 (4 to 7) |
| 8 | Major Courage | +4.2% [4.1, 4.3] | 92% | 83% | +5.1% | healers 96% | 1 |
| 9 | Minor Savagery or Prophecy | +3.9% [3.9, 4.0] | 96% | 97% | +4.1% | damage dealers 99% | 3.5 (2 to 6) |
| 10 | Bright Harbinger | +3.5% [3.3, 3.6] | 28% | 86% | +4.0% | damage dealers 57%, healers 27% | 1 |
| 11 | Touch of Z'en | +3.3% [3.0, 3.6] | 23% | 87% | +4.0% | damage dealers 99% | 1 |
| 12 | Major Slayer | +3.3% [3.1, 3.5] | 77% | 50% | +6.8% | healers 88% | 1 |
| 13 | Minor Berserk | +2.5% [2.5, 2.6] | 100% | 78% | +3.3% | damage dealers 72%, healers 26% | 6 (5 to 7) |
| 14 | Major Berserk | +2.5% [2.2, 2.8] | 66% | 43% | +6.2% | damage dealers 69%, tanks 28% | 1 (1 to 2) |
| 15 | Calculated Defense | +2.4% [2.3, 2.5] | 32% | 92% | +2.7% | tanks 61%, damage dealers 35% | 1 |
| 16 | Major Force | +2.3% [2.1, 2.5] | 90% | 61% | +4.3% | healers 79% | 2 (1 to 2) |
| 17 | Lucent Echoes | +2.2% [2.1, 2.4] | 84% | 94% | +2.5% | tanks 99% | 1 |
| 18 | Runic Sunder | +2.2 to 2.3% | 25% | 74% | +2.6% | tanks 100% | 1 |
| 19 | Powerful Assault | +2.0% [1.9, 2.2] | 65% | 58% | +3.6% | tanks 52%, healers 45% | 1 |
| 20 | Major Brittle | +2.0% [1.8, 2.2] | 38% | 73% | +3.9% | tanks 46%, healers 36% | 1 |
| 21 | Crusher | +1.9 to 2.1% | 88% | 75% | +2.8 to 3.0% | tanks 87% | 2 (1 to 2) |
| 22 | Minor Courage | +1.9% [1.7, 2.1] | 91% | 55% | +3.5% | tanks 38%, damage dealers 34%, healers 28% | 2 (1 to 2) |
| 23 | Exploitation | +1.9% [1.4, 2.4] | 12% | 64% | +3.1 to 3.5% | damage dealers 73%, tanks 24% | 1 |
| 24 | Tremorscale | +1.9 to 2.1% | 20% | 68% | +2.7 to 2.9% | tanks 100% | 1 |
| 25 | Crimson Oath's Rive | +1.8 to 1.9% | 11% | 57% | +3.2 to 3.4% | tanks 99% | 1 |
| 26 | Shattering Banner | +1.8% [1.1, 2.3] | 3% | 45% | +4.2% | damage dealers 100% | 1 (1 to 2) |
| 27 | Pearlescent Ward | +1.8% [1.7, 1.8] | 76% | 93% | +1.9% | tanks 99% | 1 |
| 28 | Magical Banner | +1.4% [1.3, 1.5] | 38% | 51% | +2.7% | damage dealers 99% | 1 (1 to 2) |
| 29 | Minor Brittle | +1.4% [1.3, 1.5] | 94% | 67% | +2.4% | tanks 60%, damage dealers 29% | 2 (2 to 3) |
| 30 | Aura of Pride | +1.4% [1.3, 1.5] | 15% | 52% | +2.8% | healers 53%, tanks 42% | 1 |
| 31 | War horn's larger pools | +1.2% [1.1, 1.3] | 62% | 54% | +2.3% | healers 54%, tanks 44% | 1 (1 to 2) |
| 32 | Off Balance | +1.1% [1.1, 1.2] | 96% | 31% | +3.8% | damage dealers 53%, healers 36% | 3 (2 to 4) |
| 33 | Heat Shock | +1.0% [0.9, 1.1] | 30% | 60% | +1.6% | damage dealers 76%, tanks 23% | 1 |
| 34 | Minor Force (from someone else) | +0.9% [0.7, 1.0] | 10% | 37% | +2.1% | healers 73%, damage dealers 23%† |  |
| 35 | Standard of Might | +0.8% [0.7, 0.9] | 34% | 31% | +3.0% | damage dealers 60%, tanks 39% | 1 |
| 36 | Resonating Glyphic | +0.8% [0.7, 0.9] | 13% | 48% | +1.7% | healers 93% | 1 |
| 37 | Crystal Weapon | +0.4 to 0.5% | 18% | 39% | +1.2 to 1.5% | damage dealers 94% | 1 |
| 38 | Traumatic Burns | +0.4% [0.4, 0.5] | 73% | 79% | +0.4% | damage dealers 90% | 2 (1 to 3) |
| 39 | Behemoth's Vulnerability | +0.3% [0.2, 0.4] | 2% | 44% | +0.2% | damage dealers 65%, tanks 35% | 1 |
| 40 | Chilling Knife | +0.1% [0.0, 0.2] | 5% | 64% | +0.0% | damage dealers 99% | 1 (1 to 2) |
| 41 | Shattering Knife | +0.1% [0.0, 0.1] | 19% | 71% | +0.1% | damage dealers 62%, tanks 23% | 1 |
| | *The group's critical damage effects, together (a pool of several rows: not ranked)* | +9.0 to 10.9% | 100% | 95% | | | |

† Of every application of Minor Force, the players' own included.

Left out, in too few fights or logs to give a figure: Bloody Knife (17 fights in 4 logs), Flame Weakness (8 fights in 2 logs), Frost Weakness (8 fights in 2 logs), Shock Weakness (8 fights in 2 logs), Venomous Knife (8 fights in 4 logs).

**The order.** Major Breach and the critical damage pool lead, at about +10% each. Major Brutality follows at +8.2%, more than any other single effect but Major Breach. Then come Major Vulnerability, Alkosh and Minor Breach at about +5% each, which cannot be ordered among themselves, and Minor Brutality, Minor Vulnerability, Major Courage and Minor Savagery at about +4% each. Bright Harbinger comes just below this cluster, at +3.5%: its interval, [3.3, 3.6], stops short of theirs. Touch of Z'en and Major Slayer follow at +3.3% and +3.3%, too close to order. Calculated Defense is +2.4%, and the remaining added candidates rank lower. Exploitation, at +1.9%, stands among the effects at about +2%, but that figure could be off by nearly half (section 5.4). Its 12% of the fights are all from version 12.1, where 65% of the fights had it. The full order table gives each value and interval. The status knife is not in the table, because it is measured another way (section 4.8). At about +1.0% in the fights that had it, it would stand near the foot.

**The cost.** In these fights a tank dealt 0.8% of the boss damage at the median, a healer 0.7% and a damage dealer 11.8%. The effects fall into three kinds by who carries them.

- **Carried by a tank or a healer: the gain is more than the carrier's whole damage.** A tank or a healer has little damage of their own to lose, so what such an effect costs the group is mostly the slot it takes. The least of the effects they carry, Resonating Glyphic at +0.8% and Minor Force from another player at +0.9%, added a little more than a healer's whole damage, and the war horn's larger pools at +1.2% more than a tank's. Major Courage added 6 times its healer's whole damage, and Major Breach 14 times a tank's. By what each added, the order for tanks is Major Breach, then Major Vulnerability, then Calculated Defense, Lucent Echoes, Runic Sunder, Crusher and the rest of what tanks mostly carry at +1.4% to +2.4% each. For healers it is Major Courage, then Major Slayer, then Major Force. Aura of Pride, at +1.4%, was worn by either: healers made 53% of its applications and tanks 42%. Those two orders would also be the orders of what is most worth a slot, if each took a like slot. They do not. Major Breach comes with a skill. Major Courage, Major Slayer and Lucent Echoes come with a five-piece set each, Tremorscale with a two-piece monster set, Aura of Pride with a mythic item, of which a player can wear only one, Crusher with a weapon enchantment, and the war horn and Resonating Glyphic with an ultimate each. Aura of Pride also costs its wearer some of each recovery for every player it reaches, 70 by ESO-Hub's figure (section 4.1). What else each slot could hold, and what it costs in survival or healing, is not in these logs.
- **Applied by several players: no one player carries it.** Minor Breach, Minor Berserk, Minor Vulnerability, Minor Savagery and Major Brutality were each applied by several players in a fight (a median of 3.5 to 10), and Minor Brutality by two. They were in 91% to 100% of the fights. Some of those players put the buff only on themselves, and the logs do not say whether anyone gave up a slot for it. What a group can do is check that these effects are there and stay up: Major Brutality's uptime was 93% in the fights that had it.
- **Carried by one damage dealer: the gain has to beat what that player loses.** A damage dealer's 11.8% of the group's damage sets the scale. The table shows target effects where one damage dealer was the sole frequent applier in at least 30 fights and damage dealers made at least 80% of applications. Its second column is the gain over that share: the part of a typical damage dealer's damage that the effect is worth.

| Effect | Boss DPS gained in fights that had it | Worth having unless it costs its carrier more than this share of a typical damage dealer's damage | Its carriers' boss damage, against the median other damage dealer of the fight | That shortfall, of the group's boss damage [95%] | Fights | Logs | Carriers |
|---|---:|---:|---:|---:|---:|---:|---:|
| Roar of Alkosh | +4.8 to 4.9% | 40 to 42% | ×1.01 (middle half 0.86 to 1.26) | 0.2% [−1.0, 1.0] | 235 | 48 | 16 |
| Touch of Z'en | +3.3% | 28% | ×0.87 (middle half 0.49 to 1.07) | 2.2% [0.3, 4.0] | 264 | 52 | 18 |
| Crystal Weapon | +0.4 to 0.5% | 4 to 5% | ×0.74 (middle half 0.55 to 0.98) | 3.0% [2.0, 4.6] | 203 | 31 | 26 |
| Traumatic Burns | +0.4% | 4% | ×0.97 (middle half 0.61 to 1.21) | 0.2% [−1.2, 1.7] | 230 | 60 | 42 |
| Chilling Knife | +0.1% | 1% | ×1.07 (middle half 0.87 to 1.31) | −1.1% [−3.9, 0.9] | 45 | 13 | 13 |

Roar of Alkosh added +4.8 to 4.9%, so it is worth having unless it costs its carrier more than two fifths of what a typical damage dealer deals. The 16 players who carried it dealt as much as the other damage dealers of their fights. On these numbers it is the largest gain that these groups mostly went without: it was in 22% of the fights.

Touch of Z'en added +3.3%, and its carriers' shortfall came to 2.2% of the group's damage [0.3, 4.0]. On those figures about a point of the gain is left, which would put Z'en near the foot of the table and not eleventh, and the interval runs from most of the gain to none of it. The carriers were not healers that the role guess missed: the carrier did a fifth or more of the fight's healing in 0 of the 264 fights. They were damage dealers who dealt less than the others, in a quarter of the fights under half as much. How much of that is the set, and how much the player it was given to, the logs do not say. The gain itself depends on the carrier's damage over time, as section 4.11 shows: with five effects kept on the boss it would have been +3.9% in these fights.

Crystal Weapon is a damage skill of the Sorcerer's Dark Magic line, which other classes can take too, and the debuff comes with it. Its row shows the limit of the comparison: the gap is between players who use that skill and players who do not.

The two other rows, Traumatic Burns and Chilling Knife, have gains below half a percent, and both intervals for the carrier gap include zero; these data do not establish a carrier shortfall for either. The carrier-gap comparison does not apply to buffs on the attacker. Major Berserk added +2.5%, which is 21% of a typical damage dealer's damage, and Magical Banner +1.4%, which is 12%.

The status knife was a damage dealer's in three fifths of the cases. Its +1.0% is 8% of a typical damage dealer's damage, and no shortfall shows in the damage of the damage dealers who threw it (section 4.8).

#### Four-player veteran groups

| Rank | Effect | Boss DPS gained in fights that had it | Fights that had it | Uptime in those fights | Gain if always up | Who applied it (share of applications) | Players applying it per fight |
|---:|---|---:|---:|---:|---:|---|---:|
| 1 | Major Breach | +12.4 to 12.8% | 98% | 89% | +14.2 to 14.7% | tanks 84% | 1 (1 to 2) |
| 2 | Major Brutality or Sorcery | +7.2% [6.9, 7.6] | 100% | 84% | +8.7% | damage dealers 86% | 1 |
| 3 | Minor Breach | +5.8 to 6.1% | 100% | 90% | +6.6 to 6.9% | tanks 57%, damage dealers 41% | 3 (3 to 4) |
| 4 | Major Courage | +5.0% [4.5, 5.4] | 60% | 80% | +6.3% | healers 52%, damage dealers 33% | 1 |
| 5 | Bright Harbinger | +4.3% [3.4, 5.0] | 13% | 78% | +5.5% | damage dealers 67%, healers 33% | 1 |
| 6 | Minor Brutality or Sorcery | +3.9% [3.6, 4.2] | 78% | 86% | +4.6% | damage dealers 71%, tanks 26% | 1 (1 to 2) |
| 7 | Major Slayer | +3.9% [3.6, 4.4] | 12% | 51% | +7.9% | damage dealers 55%, tanks 32% | 1 |
| 8 | Major Vulnerability | +3.6% [3.2, 4.1] | 63% | 40% | +9.7% | tanks 97% | 1 |
| 9 | Minor Savagery or Prophecy | +3.6% [3.4, 3.7] | 83% | 98% | +3.8% | damage dealers 98% | 1 (1 to 2) |
| 10 | Lucent Echoes | +3.6% [3.4, 3.7] | 58% | 98% | +3.8% | tanks 100% | 1 |
| 11 | Tremorscale | +3.1 to 3.5% | 8% | 83% | +3.9 to 4.8% | tanks 100% | 1 |
| 12 | Runic Sunder | +2.9 to 3.0% | 18% | 79% | +3.8 to 4.3% | tanks 100% | 1 |
| 13 | Minor Vulnerability | +2.8% [2.4, 3.1] | 87% | 58% | +4.9% | damage dealers 49%, tanks 46% | 2 (1 to 3) |
| 14 | Crusher | +2.6 to 2.8% | 84% | 66% | +4.3 to 4.4% | tanks 98% | 1 |
| 15 | Major Berserk | +2.5% [2.0, 3.0] | 19% | 38% | +6.9% | damage dealers 52%, tanks 48% | 1 |
| 16 | Powerful Assault | +2.5% [2.1, 3.0] | 35% | 58% | +4.4% | tanks 55%, healers 29% | 1 |
| 17 | Minor Berserk | +2.2% [2.0, 2.5] | 95% | 62% | +3.7% | damage dealers 97% | 2 (1 to 3) |
| 18 | Major Brittle | +1.8% [1.2, 2.8] | 8% | 38% | +5.0% | damage dealers 83% | 1 |
| 19 | Pearlescent Ward | +1.8% [1.7, 1.8] | 18% | 98% | +1.8% | tanks 99% | 1 |
| 20 | Minor Courage | +1.7% [1.4, 2.1] | 49% | 47% | +3.7% | tanks 71%, damage dealers 22% | 1 |
| 21 | Touch of Z'en | +1.4% [1.1, 2.1] | 10% | 78% | +1.9% | damage dealers 90% | 1 |
| 22 | Minor Brittle | +1.3% [1.1, 1.5] | 76% | 42% | +3.5% | tanks 80% | 1 |
| 23 | Major Force | +1.2% [1.0, 1.4] | 37% | 34% | +3.5% | tanks 50%, damage dealers 34% | 1 |
| 24 | War horn's larger pools | +1.1% [1.0, 1.3] | 26% | 50% | +2.3% | tanks 65%, damage dealers 21% | 1 |
| 25 | Standard of Might | +0.9% [0.8, 1.1] | 6% | 27% | +3.7% | damage dealers 76%, tanks 24% | 1 |
| 26 | Traumatic Burns | +0.5% [0.3, 0.9] | 30% | 50% | +0.7% | damage dealers 82% | 1 |
| 27 | Off Balance | +0.3% [0.1, 0.5] | 44% | 28% | +0.9% | damage dealers 65% | 1 |
| | *The group's critical damage effects, together (a pool of several rows: not ranked)* | +4.3 to 5.0% | 90% | 80% | | | |

Left out, in too few fights or logs to give a figure: Magical Banner (42 fights in 4 logs), Crimson Oath's Rive (35 fights in 3 logs), Minor Force (from someone else) (26 fights in 3 logs), Shattering Knife (21 fights in 2 logs), Calculated Defense (19 fights in 2 logs), Heat Shock (10 fights in 4 logs), Aura of Pride (9 fights in 6 logs), Exploitation (8 fights in 2 logs).

This table rests mostly on ten people (section 5.4). Major Breach leads as in trials: it added +12.4 to 12.8%, more than in a trial. Major Brutality is second at +7.2%, and Minor Breach third at +5.8 to 6.1%. Major Courage follows at +5.0%, and it was missing from two fifths of the fights. Major Brutality was in all of them. Here it is mostly the player's own: only 16% of the damage under it had another player's copy standing (section 4.5). The critical damage pool added +4.3 to 5.0%, less than in trials because these groups supplied 13 points where the trial groups supplied 33. With so few points there, Major Force, Lucent Echoes or one of the Brittles would be worth +3.5% to +5.0% if always up (section 4.7).

The cost looks different in a group of four. A tank dealt 3.2% of the boss damage at the median and a damage dealer 34.9%. Where the role guess found a healer, in about a quarter of these fights, the healer dealt 2.5%. So the tank, and a healer where there is one, are the carriers with little damage of their own to lose. Of the effects that one tank mostly applies, the largest added as much as the tank deals, or more: Major Breach 4 times a tank's whole damage, and Major Vulnerability, Lucent Echoes, Tremorscale and Runic Sunder each about as much as all of it. The rest added a third to four fifths of it, Crusher most and the war horn least. Anything carried by a damage dealer is set against a third of the group's damage: a +5% effect is worth having unless it costs its carrier more than a seventh of what a typical damage dealer deals.

### 6.2 The priorities, in practice

For a 12-player group, with the cautions above. The order follows what is at stake, with one exception: most of the Minor effects of item 7 added as much as the effects of items 4 to 6, and they stand after them, because nearly every group has them without anybody choosing them.

1. **Major Breach, on the boss for the whole fight.** No single effect added more in either group size. Nearly every group here had it, at an uptime of 94%, so the priority is not to let it lapse. It is the tanks' first job: they made three fifths of its applications.
2. **Critical damage, counted in points.** A typical damage dealer brings about 72 of the 125, and a Nightblade with Above and Beyond about 97 of 155. The group's first 20 points are worth about 11% on a critical hit; with 40 to 55 already there, another 20 are worth about 3%, and past the cap nothing. That is why the pool is second here while the table of section 6.1 ranks its members low: none of them added more than +2.3% in the fights that had it. If always up, Major Force, Lucent Echoes or one of the Brittles would be worth +2.4% to +4.3% in these trial groups, which supplied 33 points.
3. **Major Brutality, on every damage dealer.** It added about twice what Major Courage did. Like Major Breach it is there already, in every one of these fights and at an uptime of 93%, so the priority is not to lose it: a damage dealer without it loses about a tenth of every hit that answers weapon and spell damage. A player with a morph of Tome-Bearer's Inspiration on a bar has it for as long as the skill stays there, and pays with the slot. Anyone else keeps it up with a skill or a potion, or gets it from the group. About half of the damage under it had only the player's own copy, so this is each player's job as much as the group's.
4. **Major Vulnerability, for its uptime.** This is where uptime counts most: it added +5.0% at an uptime of 56%, and would add +9.5% if always up. Tanks made 63% of its applications, so it is their second job.
5. **Alkosh, on one damage dealer.** Of the effects that one damage dealer carries, nothing added as much, and its carriers lost no damage that shows. A group that left it out may have less room for it: over all trial fights the resistance model puts it at +5.3% if always up, which is about +4% at the uptime its carriers kept. Touch of Z'en is the other large debuff that one damage dealer carries. It added +3.3%, and its carriers dealt less than the other damage dealers by about two thirds of that, so about a point of it is left on these figures (section 6.1). That puts it with the effects of item 8 or below them. Whoever wears it should keep five damage over time effects of their own on the boss, because each is a point of what it gives (section 4.11). Burning, Poisoned and Hemorrhaging count among the five when the wearer applies them: they were a third of the effects that stood in these trials.
6. **Major Courage and Major Slayer, and Bright Harbinger where a Templar can take it.** Major Slayer was up for half of the damage in the fights that had it and would be worth twice as much on all of it. Bright Harbinger is not a set or a skill that anyone can slot. It is a Templar Class Mastery: only a Templar who has kept all three Templar skill lines can take one, as one of the two masteries a character holds. It upgrades the Templar's passive Illuminate, so that, by the game's text, each Dawn's Wrath ability they cast gives the group 300 Weapon and Spell Damage for 20 seconds, and the Templar 600. One player applied it per fight. It added +3.5% in the 28% of trial fights that had it, at an uptime of 86%, and damage dealers made 57% of its applications, healers 27%. As kept up over every trial fight, that is +1.1%. (The Templar's own larger gain is not in these figures.) So where a group has such a Templar, it is a strong candidate for one of their two masteries, with a Dawn's Wrath ability cast at least every 20 seconds to keep it up. What the mastery it displaces would have added is not in these logs, and it is no reason to bring a Templar, or for a Templar to give up a skill line of another class to take it.
7. **The Minor effects: check that they are there.** Minor Breach, Minor Brutality, Minor Vulnerability, Minor Savagery and Minor Berserk added +2.5% to +5.4% each. Two or more players applied each of them in most fights, so no one player carries them.
8. **The effects at about +2%, for the slots that are left.** Each added more than a tank's or healer's whole damage. The armour debuffs among them share what resistance is left, though. After every debuff and the players' own penetration, the average trial hit met 2,083 resistance, which took 4.5% off the damage, and two fifths of the damage met none. So a group that runs several gets less from the next. That holds for Exploitation too, which is penetration: it added +1.9%, give or take nearly half, for a Dark Magic skill cast every 20 seconds by one player who has the passive. Aura of Pride comes after them, at +1.4%, for up to six of the group, as Powerful Assault among them is for its carrier and five more. It takes a healer's or a tank's one mythic item, so it replaces whatever mythic that player would wear, and it costs them recovery for every player it reaches. What the mythic it replaces is worth is not in these logs. Resonating Glyphic stands lower still, at +0.8% to +1.0%, and healers made 93% of its applications. It takes 200 Ultimate and the Curative Runeforms line. The war horn draws on the same Ultimate. Its larger pools alone added about as much (+1.2%), and it brings Major Force as well, so for damage a horn that nobody else in the group is keeping up looks the better use of it. The glyphic's other use is its healing, which is not measured here.
9. **The status knife, last.** It added about +1.0% in the fights that had it [0.5, 1.5], and about +0.75% in game version 12.1, the latest in these logs, all of it status-effect damage. No cost shows in the damage of the damage dealers who threw it (section 4.8). That is a small gain beside everything above, and the evidence for it is the thinnest in this list.

For a four-player group, on logs that are mostly ten people's: both Breaches first, since armour is worth more there than in a trial, and Major Brutality with them, which here each player mostly has from their own bar, skill or potion. It added more than Minor Breach here, and a sixth of the damage was dealt without it. Then Major Courage, which two fifths of these fights went without. Bright Harbinger (+4.3%) is notable when present, but appeared in only 13% of the fights, from 10 logs, so its figure rests on few groups. It is the Templar mastery of item 6, and the same holds: worth taking for a Templar who can, no reason to bring one. Exploitation has no figure here, with 8 fights in 2 logs. It gives as much penetration as Minor Breach takes resistance, and after everything else the average hit in these groups still met 4,069, so there should be room for it. That is reasoning from the resistance model, and not something these logs show. Its holder gives it to the group by casting the skills of the Sorcerer's Dark Magic line, which other classes can take too. Then critical damage, of which these groups had little.

The figures in this list do not add up, because effects in one pool take from each other. And none of it says what a slot's other use is worth. That is the cost side proper, and it is not measured (section 7).

### 6.3 For ESO Log Tail

The pilot suggests candidates and settles nothing. The app's present rules are sound where they can be checked: Major Breach as an expected effect in both group sizes, and Major Courage and Major Slayer in large groups. Minor Breach, Minor Vulnerability and the two Minor buffs are candidates for rows of their own. The group's critical damage would be better shown as one figure (points supplied, share of critical damage at the cap) than as a row per effect. The order of section 6.1 is also, roughly, an order of what a missing effect costs, which is what a flag should weigh. Roughly, because a group without an effect may have less room for it than the groups that ran it (section 5.4). Each of these is a separate piece of work with its own numbers.

## 7. What comes next

1. **Make the instrument trustworthy.** Keep the second implementation as a standing cross-check, and add to the tests on small written logs that version 0.8 began. The two gaps that earlier versions named here, effects that outlast a death and the state at the start of a log, are closed as far as the log allows (error 16).
2. **A what-if model per hit.** Fit each player's own state per fight (penetration, critical damage, weapon damage, damage-done sum) from their pairs, check it by predicting pairs it has not seen, then recompute any fight with an effect removed or kept up. That gives the pools' joint values properly, where this pilot has only margins, and reaches the third of the damage that has no pair.
3. **The cost side.** Section 6 only outlines it. The measure wanted is the same player with and without the set or skill, over enough players to mean something, and what a tank or healer gives up that is not damage: the slot, the casts, the margin of survival.
4. **What a multiplier on a hit cannot see.** Critical chance done properly, effects that add hits (the status knife of section 4.8 is a first, rough case), resource recovery and sustain, ultimate gain, survival. A maximum-pool change can show up in hit size, as the war horn's separate measurement shows; Xoryn's contribution remains unmeasured (section 4.1).
5. **Outside checks.** A controlled test on a target dummy with and without Major Breach, a critical damage buff and Major Brutality would confirm the 500 per 1%, the 125 and 155 caps and the one-per-rank rule independently of any group. Logs from other loggers would show how far these groups are typical. And someone who knows the combat formulas should read this.
6. **A game-version watch.** Re-measure the constants on the first weeks of logs after each patch, and list every followed effect that stopped or started appearing.

## 8. Reproducing this

The paper's tools are over 50 Python scripts (numpy and pandas only), with the reviewers' own scripts in folders beside them. They are kept with the project's working files and are not in its public repository yet: [issue #335](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/issues/335) tracks that, and is the place for questions and corrections. The scan of all 406 logs takes a few minutes, and the steps after it about twelve minutes more. The blind-pass scripts, safe result, pass and comparison files, and their hashes are published in the [blind-pass archive](https://esologtail.com/research/group-buff-values/blind-pass/README.md); the logs, manifest and private name maps are not.

- `watch.py` lists the followed effects by name, and by id where a name is not enough; `outlast.py` settles which copies stood on through a death; `standard.py` keeps the caster's own copy of a buff in two sizes apart from the group's; `scan.py` reads one log into a table of hits with the effects standing at each; `build_pairs.py` and `build_critpairs.py` make the pairs. `test_scan.py` tests the first three on small written logs, most of them with a death.
- `probe/signs.py` asks the hits which lines show that a copy stood on, `probe/brutality_test.py` makes the test of Major Brutality in section 5.4, `probe/bare_ends.py` counts what the log says next of a copy that only a list names, and `probe/reach_by_cause.py` splits the change in uptime into deaths and lists.
- `effects.py` measures factors, the noise floor and the placebos; `critmult.py` the critical multiplier; `statpairs.py` and `critrate.py` the "either" pairs and critical chance; `armour_model.py` and `armour_buckets.py` the resistance model and its check.
- `reach.py`, `provided.py` and `uplift.py` build the value tables; `checks.py` the comparisons by version, by person and by fight.
- `brought.py` works out what each effect added in the fights that had it; `roles_all.py` who applied it, each role's share of the damage and the carriers' gap.
- `glyphic_pulses.py` reads the glyphic's health from the logs, `glyphic_strength.py` makes the second estimate of section 4.10, and `glyphic_checks.py` the checks of it given there.
- `zen_scan.py` reads from the logs when each effect of a Touch of Z'en wearer stood on each target, `zen_count.py` counts them at every hit and reads the pairs by the number, and `zen_exploit_checks.py` and `zen_exploit_gaps.py` make the other checks of section 4.11.
- `knife_scan.py` is the second pass of section 3.8 and `knife_join.py` lines it up with the first; `knife_gaps.py` makes the short-gap comparison and repeats it on other debuffs' gaps, `knife_gaps_check.py` takes the knife's wider interval by a second route, `status_knife.py` counts who threw the knife and what it cost them, and `wild_adaptation.py` measures the steps of the Warden's passive.
- `formula/aab_holders.py` finds who holds Above and Beyond in each log, `formula/crit_by_holder.py` and `formula/paper_v041_numbers.py` split the critical pairs by them, and `formula/cap_model_aab.py` repeats the value table's cap model with their cap (error 12 of section 5.2).
- `paper/make_figures.py` and `paper/build_paper.py` draw the figures and fill this paper's tables from those outputs, so a re-run of the survey updates every generated figure and table. Numbers written in the prose are typed from the same outputs.

The logs themselves are not published and will not be: they name other players. The tools keep no name. A player is a salted hash, a companion's name is left out because the game writes its owner's handle into it, and only totals leave the machine.

## Appendix A. Every effect, by context

Boss hits only. "How valued" names the rule of section 3.5 by which the effect's factor on a hit was found; "by band" is the factor measured among pairs with a like amount of the same pool already standing. "Uptime" is the share of boss damage dealt with the effect standing. "Mean factor while up" is what the effect multiplied a hit by, averaged over the hits it stood on. "A second estimate" is the same value by another route, where there is one (sections 3.5 and 5.1).

### A.1 12-player veteran trials

| Effect | How valued | Uptime | Mean factor while up | Added over all fights [95%] | If always up | A second estimate |
|---|---|---:|---:|---:|---:|---|
| (the group's critical damage effects together) | critical damage, by band | 95.0% | ×1.1691 | 10.9% [10.1, 11.8] |  | cap model here; with 5 more own points 10.0%; chained from measured factors 9.0% to 9.2% |
| Major Breach | armour, by band | 93.3% | ×1.1160 | 10.6% [10.2, 11.1] | 11.7% | resistance model 10.3%, 11.3% if always up |
| Major Brutality or Sorcery | per player and skill | 93.4% | ×1.0888 | 8.2% [8.1, 8.3] | 8.8% | one pooled factor 9.1% |
| Minor Breach | armour, by band | 97.5% | ×1.0552 | 5.4% [5.2, 5.6] | 5.5% | resistance model 4.7%, 4.8% if always up |
| Major Vulnerability | damage taken, exact | 46.9% | ×1.0941 | 4.2% [3.8, 4.6] | 9.5% |  |
| Minor Vulnerability | damage taken, exact | 89.1% | ×1.0473 | 4.2% [4.0, 4.3] | 4.7% |  |
| Major Courage | per player and skill | 78.6% | ×1.0512 | 4.0% [3.8, 4.1] | 5.1% | one pooled factor 4.3% |
| Minor Brutality or Sorcery | per player and skill | 83.7% | ×1.0477 | 3.9% [3.6, 4.2] | 4.8% | one pooled factor 4.1% |
| Minor Savagery or Prophecy | critical chance, expected size | 92.7% | ×1.0435 | 3.7% [3.6, 3.9] | 4.1% | at the measured points 4.5% |
| Fated Fortune (the player's own) | critical damage, by band | 49.7% | ×1.0996 | 3.5% [3.2, 3.8] | 7.5% | cap model 1.5% |
| Major Slayer | per player and skill | 41.3% | ×1.0675 | 2.7% [2.4, 2.9] | 6.8% | one pooled factor 2.7% |
| Minor Berserk | per player and skill | 77.6% | ×1.0331 | 2.5% [2.5, 2.6] | 3.3% | one pooled factor 2.7% |
| Major Force | critical damage, by band | 57.3% | ×1.0526 | 2.1% [1.9, 2.3] | 4.3% | cap model 2.8% |
| Lucent Echoes | critical damage, by band | 78.7% | ×1.0330 | 1.9% [1.7, 2.0] | 2.5% | cap model 2.2% |
| Major Berserk | per player and skill | 31.0% | ×1.0602 | 1.8% [1.5, 2.1] | 6.2% | one pooled factor 1.9% |
| Minor Courage | per player and skill | 51.0% | ×1.0355 | 1.8% [1.6, 2.0] | 3.5% | one pooled factor 1.5% |
| Crusher | armour, by band | 68.1% | ×1.0262 | 1.8% [1.6, 1.9] | 2.8% | resistance model 1.9%, 3.0% if always up |
| Pearlescent Ward | per player and skill | 73.3% | ×1.0190 | 1.4% [1.3, 1.5] | 1.9% | one pooled factor 1.5% |
| Minor Brittle | critical damage, by band | 65.0% | ×1.0286 | 1.3% [1.2, 1.4] | 2.4% | cap model 1.5% |
| Powerful Assault | per player and skill | 37.6% | ×1.0355 | 1.3% [1.1, 1.5] | 3.6% | one pooled factor 1.3% |
| Roar of Alkosh | armour, by band | 20.7% | ×1.0628 | 1.2% [0.8, 1.6] | 6.9% | resistance model 1.2%, 5.3% if always up |
| Minor Force (the player's own) | critical damage, by band | 47.5% | ×1.0328 | 1.1% [1.0, 1.2] | 2.5% | cap model 1.1% |
| Bright Harbinger | per player and skill | 28.4% | ×1.0406 | 1.1% [0.9, 1.4] | 4.0% | one pooled factor 1.1% |
| Off Balance | per player and skill | 30.1% | ×1.0383 | 1.1% [1.0, 1.2] | 3.8% | one pooled factor 1.1% |
| Touch of Z'en | damage taken, counted at each hit | 23.4% | ×1.0386 | 0.9% [0.6, 1.1] | 4.0% |  |
| Aggressive Horn (the larger pools) | one measured factor | 38.1% | ×1.0229 | 0.9% [0.7, 1.0] | 2.3% |  |
| Calculated Defense | per player and skill | 32.6% | ×1.0265 | 0.8% [0.6, 1.1] | 2.7% | one pooled factor 0.8% |
| Major Brittle | critical damage, by band | 31.1% | ×1.0387 | 0.8% [0.6, 1.0] | 3.9% | cap model 1.2% |
| Runic Sunder | armour, by band | 18.9% | ×1.0301 | 0.6% [0.4, 0.7] | 2.6% | resistance model 0.6%, 2.6% if always up |
| Magical Banner | per player and skill | 19.4% | ×1.0276 | 0.5% [0.4, 0.7] | 2.7% | one pooled factor 0.6% |
| Tremorscale | armour, by band | 12.9% | ×1.0282 | 0.4% [0.3, 0.5] | 2.7% | resistance model 0.4%, 2.9% if always up |
| Heat Shock | per player and skill | 20.6% | ×1.0164 | 0.3% [0.3, 0.4] | 1.6% | one pooled factor 0.4% |
| Standard of Might | per player and skill | 11.9% | ×1.0277 | 0.3% [0.2, 0.4] | 3.0% | one pooled factor 0.4% |
| Traumatic Burns | per player and skill | 59.6% | ×1.0055 | 0.3% [0.3, 0.4] | 0.4% | one pooled factor 0.3% |
| Exploitation | armour, by band | 9.0% | ×1.0304 | 0.3% [0.1, 0.4] | 3.5% | resistance model 0.3%, 3.1% if always up |
| Aura of Pride | per player and skill | 9.7% | ×1.0265 | 0.3% [0.2, 0.3] | 2.8% | one pooled factor 0.3% |
| Crimson Oath's Rive | armour, by band | 6.0% | ×1.0337 | 0.2% [0.1, 0.3] | 3.2% | resistance model 0.2%, 3.4% if always up |
| Resonating Glyphic | per player and skill | 7.5% | ×1.0178 | 0.1% [0.1, 0.2] | 1.7% | one pooled factor 0.1% |
| Minor Force (from someone else) | critical damage, by band | 3.8% | ×1.0317 | 0.1% [0.1, 0.1] | 2.1% | cap model 0.1% |
| Crystal Weapon | armour, by band | 6.3% | ×1.0141 | 0.1% [0.0, 0.1] | 1.5% | resistance model 0.1%, 1.2% if always up |
| Shattering Banner | per player and skill | 1.6% | ×1.0417 | 0.1% [0.0, 0.1] | 4.2% | one pooled factor 0.1% |

The floor for this table: 26 placebos through the same arithmetic "added" up to 0.14% (Minor Endurance 0.14%, Minor Maim 0.12%, Minor Resolve 0.09%).

### A.2 2 to 4 players, veteran dungeons and arenas

| Effect | How valued | Uptime | Mean factor while up | Added over all fights [95%] | If always up | A second estimate |
|---|---|---:|---:|---:|---:|---|
| Major Breach | armour, by band | 87.4% | ×1.1463 | 12.6% [12.1, 13.0] | 14.7% | resistance model 12.2%, 14.2% if always up |
| Major Brutality or Sorcery | per player and skill | 83.7% | ×1.0882 | 7.2% [6.9, 7.6] | 8.7% | one pooled factor 8.6% |
| Minor Breach | armour, by band | 89.6% | ×1.0689 | 6.1% [6.0, 6.3] | 6.9% | resistance model 5.8%, 6.6% if always up |
| Fated Fortune (the player's own) | critical damage, by band | 61.6% | ×1.1256 | 5.3% [4.7, 5.8] | 8.6% | cap model 2.6% |
| (the group's critical damage effects together) | critical damage, by band | 70.4% | ×1.0953 | 4.4% [3.4, 5.4] |  | cap model here; with 5 more own points 4.1%; chained from measured factors 3.8% to 4.1% |
| Minor Brutality or Sorcery | per player and skill | 68.1% | ×1.0457 | 3.1% [2.4, 3.6] | 4.6% | one pooled factor 3.2% |
| Major Courage | per player and skill | 49.3% | ×1.0642 | 3.1% [2.2, 3.8] | 6.3% | one pooled factor 3.1% |
| Minor Savagery or Prophecy | critical chance, expected size | 80.2% | ×1.0396 | 2.9% [2.5, 3.4] | 3.8% | at the measured points 4.3% |
| Major Vulnerability | damage taken, exact | 27.4% | ×1.0974 | 2.5% [2.0, 2.9] | 9.7% |  |
| Minor Vulnerability | damage taken, exact | 50.5% | ×1.0486 | 2.4% [2.0, 2.8] | 4.9% |  |
| Crusher | armour, by band | 57.0% | ×1.0404 | 2.3% [2.0, 2.5] | 4.3% | resistance model 2.4%, 4.4% if always up |
| Minor Berserk | per player and skill | 59.0% | ×1.0369 | 2.1% [1.9, 2.4] | 3.7% | one pooled factor 2.3% |
| Lucent Echoes | critical damage, by band | 55.7% | ×1.0539 | 2.0% [1.5, 2.5] | 3.8% | cap model 2.0% |
| Minor Brittle | critical damage, by band | 32.0% | ×1.0460 | 1.0% [0.8, 1.3] | 3.5% | cap model 1.0% |
| Powerful Assault | per player and skill | 21.8% | ×1.0444 | 0.9% [0.5, 1.4] | 4.4% | one pooled factor 1.0% |
| Minor Courage | per player and skill | 21.4% | ×1.0375 | 0.8% [0.5, 1.1] | 3.7% | one pooled factor 0.8% |
| Minor Force (the player's own) | critical damage, by band | 23.3% | ×1.0470 | 0.8% [0.6, 1.0] | 3.3% | cap model 0.8% |
| Runic Sunder | armour, by band | 15.8% | ×1.0377 | 0.6% [0.3, 0.9] | 3.8% | resistance model 0.6%, 4.3% if always up |
| Bright Harbinger | per player and skill | 10.6% | ×1.0566 | 0.6% [0.2, 1.1] | 5.5% | one pooled factor 0.6% |
| Major Force | critical damage, by band | 13.1% | ×1.0502 | 0.4% [0.3, 0.6] | 3.5% | cap model 0.8% |
| Major Berserk | per player and skill | 6.9% | ×1.0694 | 0.4% [0.2, 0.7] | 6.9% | one pooled factor 0.5% |
| Major Slayer | per player and skill | 5.7% | ×1.0793 | 0.4% [0.2, 0.7] | 7.9% | one pooled factor 0.4% |
| Crimson Oath's Rive | armour, by band | 7.7% | ×1.0560 | 0.4% [0.0, 0.9] | 5.6% | resistance model 0.4%, 6.1% if always up |
| Pearlescent Ward | per player and skill | 17.5% | ×1.0178 | 0.3% [0.2, 0.5] | 1.8% | one pooled factor 0.3% |
| Aggressive Horn (the larger pools) | one measured factor | 13.1% | ×1.0229 | 0.3% [0.2, 0.4] | 2.3% |  |
| Tremorscale | armour, by band | 5.9% | ×1.0374 | 0.2% [0.1, 0.4] | 3.9% | resistance model 0.2%, 4.8% if always up |
| Magical Banner | per player and skill | 6.4% | ×1.0303 | 0.2% [0.0, 0.4] | 3.1% | one pooled factor 0.2% |
| Traumatic Burns | per player and skill | 16.0% | ×1.0115 | 0.2% [0.1, 0.3] | 0.7% | one pooled factor 0.2% |
| Major Brittle | critical damage, by band | 3.5% | ×1.0710 | 0.2% [0.0, 0.3] | 5.0% | cap model 0.2% |
| Touch of Z'en | damage taken, counted at each hit | 7.7% | ×1.0188 | 0.1% [0.0, 0.3] | 1.9% |  |
| Off Balance | per player and skill | 12.8% | ×1.0118 | 0.1% [0.1, 0.2] | 0.9% | one pooled factor 0.1% |
| Calculated Defense | per player and skill | 3.3% | ×1.0301 | 0.1% [0.0, 0.3] | 3.2% | one pooled factor 0.1% |
| Standard of Might | per player and skill | 2.2% | ×1.0359 | 0.1% [0.0, 0.1] | 3.7% | one pooled factor 0.1% |
| Minor Force (from someone else) | critical damage, by band | 3.5% | ×1.0301 | 0.1% [0.0, 0.2] | 2.3% | cap model 0.1% |
| Exploitation | armour, by band | 1.0% | ×1.0677 | 0.1% [0.0, 0.2] | 6.8% | resistance model 0.1%, 5.2% if always up |
| Heat Shock | per player and skill | 1.8% | ×1.0354 | 0.1% [0.0, 0.1] | 5.3% | one pooled factor 0.1% |

The floor for this table: 24 placebos through the same arithmetic "added" up to 0.31% (Minor Heroism 0.31%, Minor Maim 0.07%, Minor Resolve 0.05%).

### A.3 2 to 4 players, normal dungeons

Small: 102 boss fights, and the logger dealt over half of the damage.

| Effect | How valued | Uptime | Mean factor while up | Added over all fights [95%] | If always up | A second estimate |
|---|---|---:|---:|---:|---:|---|
| Major Breach | armour, by band | 64.8% | ×1.1524 | 9.4% [6.4, 11.7] | 15.5% | resistance model 9.2%, 15.2% if always up |
| Major Brutality or Sorcery | per player and skill | 86.8% | ×1.0803 | 6.8% [6.4, 7.3] | 7.9% | one pooled factor 9.0% |
| Minor Breach | armour, by band | 77.9% | ×1.0744 | 5.7% [5.4, 6.1] | 7.5% | resistance model 5.5%, 7.3% if always up |
| Minor Vulnerability | damage taken, exact | 55.4% | ×1.0498 | 2.7% [2.0, 3.2] | 5.0% |  |
| Fated Fortune (the player's own) | critical damage, by band | 33.0% | ×1.1318 | 2.6% [1.5, 3.7] | 8.0% | cap model 1.4% |
| (the group's critical damage effects together) | critical damage, by band | 58.9% | ×1.0642 | 2.0% [1.4, 2.6] |  | cap model here; with 5 more own points 2.0%; chained from measured factors 2.4% to 2.5% |
| Minor Brittle | critical damage, by band | 50.2% | ×1.0734 | 2.0% [1.3, 2.6] | 4.0% | cap model 1.5% |
| Minor Savagery or Prophecy | critical chance, expected size | 55.7% | ×1.0395 | 1.7% [1.1, 2.6] | 3.3% | at the measured points 2.5% |
| Minor Berserk | per player and skill | 43.2% | ×1.0360 | 1.5% [1.2, 1.9] | 3.5% | one pooled factor 1.8% |
| Minor Force (the player's own) | critical damage, by band | 38.2% | ×1.0513 | 1.3% [0.9, 1.9] | 3.2% | cap model 1.3% |
| Major Courage | per player and skill | 21.6% | ×1.0549 | 1.1% [0.5, 1.9] | 5.5% | one pooled factor 1.3% |
| Minor Brutality or Sorcery | per player and skill | 20.3% | ×1.0418 | 0.8% [0.3, 1.5] | 4.2% | one pooled factor 1.0% |
| Major Berserk | per player and skill | 9.9% | ×1.0713 | 0.7% [0.2, 1.3] | 7.0% | one pooled factor 0.7% |
| Crusher | armour, by band | 13.8% | ×1.0401 | 0.5% [0.1, 1.0] | 5.0% | resistance model 0.6%, 4.9% if always up |
| Major Vulnerability | damage taken, exact | 5.4% | ×1.0979 | 0.5% [0.0, 1.3] | 9.7% |  |
| Minor Courage | per player and skill | 15.4% | ×1.0314 | 0.5% [0.2, 0.7] | 3.3% | one pooled factor 0.5% |
| Heat Shock | per player and skill | 3.8% | ×1.0617 | 0.2% [0.0, 0.7] | 5.7% | one pooled factor 0.2% |
| Lucent Echoes | critical damage, by band | 6.3% | ×1.0636 | 0.2% [0.0, 0.7] | 3.3% | cap model 0.2% |
| Exploitation | armour, by band | 2.9% | ×1.0677 | 0.2% [0.0, 0.6] | 6.8% | resistance model 0.2%, 6.7% if always up |
| Crimson Oath's Rive | armour, by band | 3.3% | ×1.0521 | 0.2% [0.0, 0.5] | 5.5% | resistance model 0.2%, 8.0% if always up |
| Major Brittle | critical damage, by band | 3.4% | ×1.0746 | 0.1% [0.0, 0.4] | 4.7% | cap model 0.2% |
| Powerful Assault | per player and skill | 3.3% | ×1.0406 | 0.1% [0.0, 0.4] | 4.0% | one pooled factor 0.1% |
| Major Force | critical damage, by band | 3.2% | ×1.0492 | 0.1% [0.0, 0.2] | 3.0% | cap model 0.2% |
| Calculated Defense | per player and skill | 2.8% | ×1.0338 | 0.1% [0.0, 0.3] | 3.2% | one pooled factor 0.1% |
| Aggressive Horn (the larger pools) | one measured factor | 3.7% | ×1.0229 | 0.1% [0.0, 0.2] | 2.3% |  |
| Pearlescent Ward | per player and skill | 4.8% | ×1.0142 | 0.1% [0.0, 0.2] | 1.5% | one pooled factor 0.1% |

The floor for this table: 24 placebos through the same arithmetic "added" up to 0.16% (Minor Heroism 0.16%, Minor Cowardice 0.07%, Minor Maim 0.05%).

## Appendix B. Fight against fight, in full

The comparison of section 3.3 for all 39 effects: 1,089 veteran trial boss fights of 46 bosses with 8 or more fights each. "Fight against fight" is damage per second in the half of a boss's fights where the effect stood on more of the damage, against the half where it stood on less. "Hit against hit" is the pair method's factor on critical hits in large groups, as a change, with its number of pairs.

| Effect | Kind | Fight against fight | Hit against hit (pairs) |
|---|---|---:|---:|
| Touch of Z'en | read by the formula | +38.2% | +3.24% (852) |
| Minor Breach | read by the formula | +37.1% | +7.39% (2,226) |
| Minor Magickasteal | placebo | +36.9% | +0.00% (477) |
| Roar of Alkosh | read by the formula | +34.7% | +7.14% (3,215) |
| Major Heroism | placebo | +32.0% | +0.00% (8,354) |
| Minor Vulnerability | read by the formula | +31.3% | +5.00% (2,735) |
| Shattering Knife | read by the formula | +30.7% | +0.00% (5,358) |
| Minor Maim | placebo | +30.6% | +0.00% (4,705) |
| Minor Berserk | read by the formula | +29.2% | +3.50% (10,296) |
| Major Brittle | read by the formula | +28.9% | +4.84% (7,594) |
| Minor Brittle | read by the formula | +28.5% | +4.67% (23,063) |
| Minor Force | read by the formula | +28.5% | +3.08% (5,325) |
| Major Vulnerability | read by the formula | +27.6% | +9.48% (12,184) |
| Major Slayer | read by the formula | +26.1% | +7.05% (11,476) |
| Major Breach | read by the formula | +25.6% | +14.65% (5,067) |
| Crusher | read by the formula | +25.2% | +3.55% (17,178) |
| Major Berserk | read by the formula | +24.7% | +6.59% (5,571) |
| Lucent Echoes | read by the formula | +23.6% | +5.34% (2,701) |
| Major Force | read by the formula | +22.8% | +6.07% (6,856) |
| Aura of Pride | read by the formula | +22.4% | +3.02% (3,317) |
| Exploitation | read by the formula | +21.0% | +2.27% (727) |
| Major Resolve | placebo | +20.3% | +0.00% (4,901) |
| Major Courage | read by the formula | +20.3% | +5.51% (14,605) |
| Taunt | placebo | +18.9% | +0.00% (3,454) |
| Resonating Glyphic | read by the formula | +17.4% | +1.74% (1,625) |
| Pearlescent Ward | read by the formula | +16.6% | +2.09% (3,438) |
| Minor Lifesteal | placebo | +16.3% | +0.06% (4,269) |
| Minor Courage | read by the formula | +15.2% | +2.85% (9,465) |
| Minor Protection | placebo | +10.9% | +0.00% (2,598) |
| Minor Resolve | placebo | +10.7% | +0.00% (6,240) |
| Calculated Defense | read by the formula | +10.5% | +2.70% (1,800) |
| Powerful Assault | read by the formula | +10.3% | +3.73% (10,624) |
| Minor Heroism | placebo | +6.3% | +0.00% (3,263) |
| Heat Shock | read by the formula | +5.4% | +1.95% (6,529) |
| Major Evasion | placebo | +2.2% | −0.09% (2,042) |
| Bright Harbinger | read by the formula | +2.0% | +3.86% (943) |
| Traumatic Burns | read by the formula | +0.2% | +0.13% (12,218) |
| Major Defile (on attacker) | placebo | −2.1% |  |
| Standard of Might | read by the formula | −2.1% | +3.32% (3,641) |

## Changes

- **Version 0.8, 31 December 2026.** A correction. Until version 0.7 the survey closed every buff on a player at their death and never read the list of lasting buffs that the log writes for each player at the start of a fight. So buffs that stood on read as off (error 16 of section 5.2, [issue #680](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/issues/680)). Seven effects were also followed by a name that something else shares (error 17). Both are fixed, and the scan, the pairs, the value tables and the checks were run again on the same 406 logs; the blind pass was not. Major Brutality or Sorcery moves most. Its uptime goes from 72% to 93% of the boss damage in trials and from 39% to 84% in four-player groups. What it added in the fights that had it goes from +6.0% to +8.2% and from +5.1% to +7.2%. It was the second largest single effect in trials already, and is now the second largest in four-player groups too, ahead of Minor Breach. The earlier versions called its evidence thin, because its 64 oldest pairs showed no effect; 39 of them were products of the fault (section 5.4). In the trial order Minor Berserk and Major Berserk (+2.3% before) go from fourteenth and seventeenth to thirteenth and fourteenth, both at +2.5%, and close neighbours below them change places. Standard of Might, whose name covers a buff of the caster's own, goes from +1.0% to +0.8% in trials and from +1.3% to +0.9% in four-player groups. What any other effect added in the fights that had it moved by no more than 0.1 points in trials or 0.2 in four-player groups; section 5.2 lists the larger moves among the figures for an effect that is always up. The advice changed in one place: Major Brutality is something these groups already had and must keep, and not a gap to fill. Section 4.5 now names the skill that most of it comes from. Also changed: critical chance measures +7.2 points and not +6.9, and varies more between game versions than was said (section 5.4); the table of section 4.5 has a column for buffs whose caster the log does not name; and the address of this page.
- **Version 0.7, 13 December 2026.** Two figures corrected, with the reason they were wrong. Touch of Z'en and Exploitation read almost nothing in the pairs where they faded, which version 0.6 reported and could not explain. The strength of each changes while it stands: Touch of Z'en's with the number of damage over time effects its wearer has on the target, Exploitation's with the resistance that the armour debuffs leave. Both are now valued by their strength at each hit (section 4.11, new). Exploitation had also been followed by a name that the Sorcerer's own passive shares (error 14 of section 5.2). In trials Touch of Z'en goes from +3.1% to +3.3% in the fights that had it and stands eleventh, level with Major Slayer, and Exploitation from +1.4% to +1.9%, from 28th to 23rd. In four-player groups Touch of Z'en goes from +0.8% to +1.4%, and Exploitation's +4.2% is withdrawn: only 8 of its 28 fights had the buff. The scan, the pairs, the value tables and the checks were run again on the same 406 logs. The armour debuffs moved by up to 0.2 points as measured from pairs, because Exploitation now counts in their sum, and by up to 0.3 in four-player groups by the resistance model (0.6 for an effect that is always up, and 0.5 for every armour debuff together). Nothing else moved by more than 0.1. The advice changed in three places: a wearer of Touch of Z'en should keep five damage over time effects on the boss, and Burning, Poisoned and Hemorrhaging count among them; Exploitation is listed with the effects at about +2% in trials, though that figure could be off by nearly half; and it is no longer among the four-player priorities. Smaller corrections: the table of section 4.9 gave the name reading 11 own and 27 enemy findings where the published result has 12 and 26; the noise floor is ×1.0009 and not ×1.0010; section 4.8 said four where eight debuffs have no factor to be held against; and table cells that rested on fewer than 20 fights or 5 logs are now blank in section 4.2, as they were in section 6.1. The page and the PDF are now set in one typeface, with larger tables, and a marker of figure 2 no longer covers its own label.
- **Version 0.6, 13 December 2026.** New: Resonating Glyphic, an ultimate of the Arcanist line Curative Runeforms, which the maintainer asked about. In the trial fights that had it, 13% of them, it added +0.8% by the tables' rule and +1.0% with gained and faded pairs weighed alike and its changing strength followed. Section 4.10 is new; the summary, sections 3.1, 4.1 to 4.3, 4.9, 5.2 to 5.4, 6.1, 6.2 and 8, figure 2 and the appendices mention it. Measuring it turned up error 13 of section 5.2. With that fixed, the scan, the pairs, the value tables and most of the checks were run again on the same 406 logs. The blind pass and four small checks were not. In the order for trials, Heat Shock and Standard of Might, both at +1.0%, changed places. The advice did not change. The war horn's factor was also brought up to date (×1.0226 to ×1.0229). A correction: version 0.5 followed 12 more effects and one more placebo, and rebuilt the tables, but left numbers typed in the text as version 0.4's run gave them. It said that 94 effects were followed, where it followed 107 (108 now), and most of the pair counts in sections 3.2, 4.1, 4.3, 4.4 and 5.4 were version 0.4's. They are now as the outputs give them. No conclusion rested on the difference. A second correction: the real uncertainty was given as up to a tenth of each figure. That holds for most of the larger effects. For most of those near +2% it is a tenth to a fifth, and for Touch of Z'en and Exploitation it could be half or more (section 5.4). This version's review also corrected older text: the blind test's findings by kind (section 4.9), the range for critical chance and the second figure for Major Brutality (5.4), Z'en's place (6.1) and the low end of its carriers' shortfall (the summary).
- **Version 0.5.2, 12 December 2026.** Sections 4.1 and 7 add an exploratory follow-up on Xoryn's Masterpiece from a log outside the 406-log corpus. It documents the verified one-bar pool transitions and why a stricter same-recipient, same-skill pair filter still leaves too few fully controlled observations for a damage estimate. The text distinguishes resource recovery and sustain from maximum-pool changes that can affect hit size. No effect table or ranking changed.
- **Version 0.5.1, 12 December 2026.** The advice on Bright Harbinger, after issue #350 asked whether it belongs in section 6's priorities. It is a Templar Class Mastery, which only a Templar who has kept all three Templar skill lines can take, as one of two; the paper did not say so. Item 6 of section 6.2 now says who can bring it, what it does by the game's text and when it is worth taking, and that it is no reason to bring a Templar; the advice for four-player groups now says the same, says where Exploitation comes from, and notes that both figures there rest on 10 and 5 logs. The order of section 6.1 is as it was, but Bright Harbinger now stands just below the cluster at about +4%, not in it: its interval stops short of theirs. In the summary's findings, which are over every boss fight, three figures typed by hand were over every fight with trash included: Bright Harbinger, Calculated Defense and Standard of Might read +0.9%, +0.8% and +0.4%, and now read +1.1%, +0.8% and +0.5%, as Appendix A does. The summary no longer puts Bright Harbinger and Exploitation before the critical damage pool in four-player groups, since the three intervals overlap. No table changed. Changed: the summary, sections 6.1 and 6.2, and this list.
- **Version 0.5, 12 December 2026.** A preregistered blind test of the effect list (issue #344), run twice on 366 held-out logs of the 406: by ability name and by ID. It found 56 and 55 candidates, with eight and nine misses of the paper's list. The findings and comparison are reported in section 4.9; every miss that could affect hit size is measured in sections 4.1 and 4.2 and Appendix A. The Above and Beyond holder cap and holder-specific own critical damage are now built into the value tables, fixing error 12 of section 5.2. Changed: the summary, sections 3.9, 4.1, 4.2, 4.3, 4.9, 5.2, 5.3, 5.4, 6, 8, the appendices, and this list.
- **Version 0.4.1, 11 December 2026.** A correction. Nightblades who hold the class mastery Above and Beyond have a critical damage cap of 155, not 125 (section 4.3). That explains the second wall that version 0.4 saw near 150% and left unexplained, and most of the werewolf form's bleed hits that read 130% or more (nine in ten sit under the holders' cap); it does not explain every critical pair that reads over the cap (section 5.4). The tools gave everyone 125, which is error 12 of section 5.2. It is measured beside the tools, and the tables are as version 0.4 made them: each figure that rests on the cap model moves by under 0.2 points before rounding, and section 5.2 lists those that move at the precision printed. The pool in trials is as it was, and so is the order of section 6.1 but for one tie in four-player groups. The title now names the game, the kind of content and what was measured; it was *Which group buffs and debuffs are worth most?* Changed: the title, the summary, sections 4.3, 4.6, 5.2, 5.3, 5.4, 6.2, 7 and 8, and this list.
- **Version 0.4, 10 December 2026.** New: Aura of Pride, the buff of the mythic shoulder Spaulder of Ruin, which the maintainer asked about. In the trial fights that had it, 15% of them, it added +1.3%: 26th of 30 in section 6.1, after the effects at about +2%. Four-player groups had it in too few fights to give a figure. It appears in the summary, in sections 3, 4 and 6 (with a paragraph in 4.1, a note on its ceiling in 6.1 and a few sentences in item 8 of 6.2), in figures 2, 3 and 7 and in both appendices. Nothing else in the order or the advice changed: the four effects below it each move down one place. Following one more effect changes which pairs differ in one effect only, so every step was run again on the same 406 logs, and so were the reviewers' checks on the pairs that the text quotes. No other effect's value moved by more than 0.07 points of boss damage, and no interval by more than half a point. About fifty numbers typed in the text changed, nearly all of them counts of pairs or a last digit, such as Minor Breach as kept up in trials (+5.3% to +5.4%) and the war horn's factor (×1.0225 to ×1.0226). Two counts of version 0.3, in sections 4.4 and 5.4, had come from older outputs and are now as the outputs give them. The logs recorded since version 0.3 are not in this version. This list of changes is new.
- **Version 0.3, 7 December 2026.** Section 6 says what a group should prioritise, by each effect's real-world effect on boss DPS, and no longer calls its order a return on investment, since the cost of bringing an effect is not measured. The tables' headings are in plainer words. The status knife was measured (sections 3.8 and 4.8), which turned up error 8 of section 5.2. No figure of version 0.2 changed.
- **Version 0.2, 7 December 2026.** The first version published, on the project's site. It added section 6, the order of what to bring, to the first draft, which was not published.
