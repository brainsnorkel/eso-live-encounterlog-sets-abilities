# Credited DPS: what tanks and healers add to a boss fight

A tank deals about 1% of a trial boss's damage. But the boss takes more damage from everybody else because of that tank: Major Breach thins its armour, Lucent Echoes makes critical hits larger, Major Vulnerability makes every hit larger. No DPS figure shows any of that.

**Credited DPS** does. It takes the damage that a tank's or healer's sets and skills added to the hits of others, and counts it for the player who brought them. The **Credited DPS** tab of [a player's window](user-guide.md#a-players-window) shows it for every boss fight, with a list of what each set and skill added.

![The Credited DPS tab of a tank](screencaps/credited-dps.png)

In a hurry? Read [the three columns](#reading-the-list) and [what the figure cannot tell you](#what-it-cannot-tell-you).

- [Where to find it](#where-to-find-it)
- [One hit, step by step](#one-hit-step-by-step)
- [The four rules](#the-four-rules)
- [Reading the list](#reading-the-list)
- [What to do with it](#what-to-do-with-it)
- [What it cannot tell you](#what-it-cannot-tell-you)
- [Where the numbers come from](#where-the-numbers-come-from)
- [Questions](#questions)

## Where to find it

Click a player's name in a boss fight and open the **Credited DPS** tab (Alt+S). The top of the page reads like this:

```text
Credited DPS 85.9k · 18.5% of the group's boss damage
3.1k · 0.7% own hits without the others' buffs, plus 82.8k · 17.9% credit
Over the group's 4:44 on the bosses. The player's own DPS over that time is 5.3k · 1.1%, and 2.2k of it came from the others' buffs.
```

The first line stands in a frame, with its figure in larger type: it is the one that the rest of the page explains.

- **Own hits** are the player's damage to the bosses as it would have been without the others' buffs and debuffs.
- **Credit** is what their sets and skills added to the hits of others.
- **Credited DPS** is the two together.

Each figure comes twice: as damage per second, and as a share of the group's damage to the bosses. The time is the group's time on the bosses, from its first hit on one to its last, the same for every player. Each figure is rounded by itself, so two parts can differ from their sum in the last digit.

For now only tanks and healers have the list. A damage dealer's tab says so in one line. Who counts as a tank or healer is the role the app shows beside the name.

## One hit, step by step

A damage dealer hits the boss for **10,000**. Three things made that hit larger:

- the first tank's Major Breach, from Pierce Armor;
- the second tank's Major Vulnerability, from Turning Tide;
- the healer's Major Courage, from Spell Power Cure.

**Step 1: how much did each of them do to the hit?** The app knows the game's damage formula. The boss has 18,200 armour, and this damage dealer has 6,000 penetration of their own, so 12,200 armour was left for the hit to go through. Major Breach takes 5,948 off that.

| | Makes the hit larger by |
|---|---:|
| Major Breach, with 12,200 armour left | 15.7% |
| Major Vulnerability | 10% |
| Major Courage | 5.1% |

**Step 2: what would the hit have been without all three?** The three multiply each other: 1.157 × 1.10 × 1.051 is 1.3383, worked out with all their digits. So without them the hit would have been 10,000 ÷ 1.3383 = **7,472**. That part is the damage dealer's own. The other **2,528** is what the group added.

**Step 3: who gets the 2,528?** All three, each by the size of what it did. This is their **credit**.

**Step 4: what if one of them had not been there?** Without Major Breach alone the hit would have been 8,640, so 1,360 less. This is its **loss**.

| | Credit | Loss |
|---|---:|---:|
| Pierce Armor (Major Breach) | 1,268 | 1,360 |
| Turning Tide (Major Vulnerability) | 827 | 909 |
| Spell Power Cure (Major Courage) | 433 | 487 |
| Together | 2,528 | |

The losses are larger than the credits here, and they do not add up to 2,528. That is no mistake. A part of the 2,528 is there only because the three were on the hit together. Take any one of them away and that part goes too, so each loss counts it in full. The credits share it.

The app does this for every hit on a boss and adds it up.

## The four rules

A real hit has ten or more buffs behind it, and some come from two players at once. Four rules settle who gets what.

**1. What players bring to their own hits is theirs.** A damage dealer with Major Brutality from their own skill does not need the tank's Igneous Weapons. On that player's hits, Igneous Weapons earns nothing.

**2. The rest is shared by size.** That is step 3 above: a buff that makes a hit 10% larger gets about twice as much as one that makes it 5% larger.

**3. Where there is only so much to gain, tanks and healers come first.** A boss's armour can only go down to nothing, and critical damage stops at 125% (155% for a Nightblade with the class mastery Above and Beyond). The attacker's own penetration or critical damage counts first, then what tanks and healers brought, then what other damage dealers brought. Bringing these debuffs is a tank's or healer's part of the group's work, so they get the credit where both did.

**4. A tank's or healer's debuff keeps its credit when somebody else's takes its place.** The boss can have only one Major Breach. When a damage dealer casts theirs over the tank's, the game drops the tank's, although it would have run on. The tank keeps the credit for as long as it would have. Two tanks, or a tank and a healer, with the same debuff share its credit evenly, so casting over each other gains nothing.

Crusher is different. The boss keeps the first one until its 5 seconds are over, whoever else has the glyph, so each second of it is one player's. It counts for what that player's glyph takes off: 2,108 armour from an Infused weapon, 1,622 from any other, and more with Torug's Pact, whose part is in the Crusher's row. If they carry two, the stronger one counts.

The own hits and credit of the whole group, damage dealers included, add up to exactly the damage they dealt to the bosses. Nothing counts twice. A companion's hits, and those of a player whose build is not in the log, are left out of this: they are part of the group's boss damage, and so of the percentages, but nobody gets credit for them. The page says how much that is when it is half a percent or more. What a companion's debuffs add to the group's hits is nobody's credit either, nor is what a debuff adds when the log does not say who cast it.

## Reading the list

The list has a row for each set, skill, enchantment, passive, class mastery and status effect that did something for the others.

**Covered** is the share of the group's boss damage that had it. For a debuff, that is the damage dealt to a boss with the debuff on it. For a buff, it is the damage dealt by the players who had the buff. (The buff paper calls this uptime.)

It is not the share of the time:

- A debuff that is up for half of the fight, but for all of the burst, covers more than half.
- A buff that reaches six players at a time, such as Powerful Assault, Roaring Opportunist or Master Architect, covers only what those six deal. In a group of twelve that is often around half, however well it is kept up.

**Credit** answers: *what part of the group's damage did this bring?*

**Loss** answers: *how much less would the others have dealt without this one thing?*

The two are often close. Where they are not, that is the interesting part:

| You see | It means |
|---|---|
| Loss a little above credit | The usual case for a buff that nobody else had up. The step by step example shows why |
| Loss far below credit | Without it, something else would have done most of the work. Either another set or skill, of anybody's, gave the same buff or debuff at the same time. Or it lowers armour, and the boss had little or none left. Or it raises critical damage, and the attackers were at their cap: 125%, or 155% with Above and Beyond |
| High credit, low covered | A strong effect that only a small part of the damage had. If it is a debuff on the boss, more uptime would pay. A buff may already be on as many players as it can reach |
| A set that reads **not counted** | The app has no value for what the set gives, or it helps its wearer alone. It is not a judgement on the set |
| **Counted in what it lengthens** | Jorvuld's Guidance and sets like it make other effects last longer. The extra time is in those effects' rows |

Here is the armour case with the same hit of 10,000, now from a damage dealer with 12,000 penetration. Only 6,200 armour is left for the tank's Major Breach (5,948) and Crusher (2,108), and together they take away more than there is:

| | Credit | Loss |
|---|---:|---:|
| Pierce Armor (Major Breach) | 916 | 818 |
| Crusher enchantment | 324 | 50 |

Crusher gets its share of the credit, as it did its share of the work. But without it Major Breach would have taken nearly all of the armour anyway, so the hit would have been only 50 smaller.

## What to do with it

- **To see what your sets and skills were worth in a fight, read the credit.**
- **To decide what the group can do without, read the loss.** Something with a loss near 0.0% was hardly needed *in that group*. Change one thing at a time: two rows that stand in for each other can both show 0.0%, although one of them is needed.
- **To find what to keep up better, look for a debuff on the boss with a low Covered beside a high credit.** With a buff, first think of how many players it can reach at a time.
- **To choose between two sets, compare their losses in fights where you wore them**, more than one of each. Where armour is involved, never go by the credit.

What are usual figures? In 1,126 veteran trial boss fights of 2026, the tanks of a group added about 26% of its boss damage together, and the healers about 11%. The table has single things. In the 217 of these fights that are on game version 12.1, a loss was mostly smaller, so compare yours with the last column:

| | Brought by | Covered | Credit | Loss | Loss on 12.1 |
|---|---|---:|---:|---:|---:|
| Elemental Susceptibility (Major Breach, Minor Vulnerability, Minor Brittle) | tank | 80% | 8.4% | 5.9% | 4.9% |
| Spell Power Cure (Major Courage) | healer | 77% | 2.8% | 3.6% | 3.0% |
| Lucent Echoes (critical damage) | tank | 93% | 2.4% | 2.6% | 1.9% |
| Turning Tide (Major Vulnerability) | tank | 37% | 2.4% | 2.9% | 2.2% |
| Crusher enchantment (armour) | tank | 69% | 2.3% | 1.8% | 1.0% |
| Roaring Opportunist (Major Slayer) | healer | 46% | 2.1% | 2.9% | 2.4% |
| Blockade of Frost (Minor Breach) | tank | 49% | 1.9% | 0.2% | 0.1% |
| Combat Prayer (Minor Berserk) | healer | 61% | 0.9% | 1.0% | 0.6% |

Each figure is an average over the fights in which the thing covered at least 10% of the boss damage, and fights with more damage count for more. They come from one player's logs, so read them as a rough guide and not as a target.

## What it cannot tell you

- **How well somebody tanked or healed.** Healing, shields, mitigation, resources and ultimate are not in it. A healer who kept everybody alive in Pillager's Profit can have a small credit and have done their work.
- **Which of two tanks is better.** Often one of them has the job of Major Breach, and that alone makes a large part of the gap.
- **Who deserves to be at the top.** One debuff on the boss makes every hit of the group larger, so a tank's credited DPS is often higher than any damage dealer's DPS. That says how much a debuff is worth in a group of twelve, not who played best.
- **What a set cost.** The log does not say what a tank gave up by not wearing something else.
- **What was missing.** The list has what was brought. A buff that nobody brought has no row.
- **Anything about the fight apart from bosses.** Damage to adds is left out.

## Where the numbers come from

The values of the buffs and debuffs come from two places:

- **The game's own numbers**, for everything that lowers armour, raises critical damage or makes the boss take more damage: 5,948 armour for Major Breach, 10% for Major Vulnerability. The game's damage formula says what they do to a hit.
- **The project's own paper**, for the rest, such as Major Courage and Major Slayer: [*Which ESO PvE group buffs and debuffs add the most DPS?*](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/) (version 0.7).

The paper took about 5 million pairs of hits from 406 encounter logs: the same skill of the same player on the same target, a few seconds apart. In about 1.4 million of them exactly one buff or debuff had come or gone in between, and the difference between the two hits is what it does ([section 3.2](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#3-2-pairs-of-hits)). The pairs also agree with the game's own numbers. What the guide above uses from the paper:

| In this guide | In the paper |
|---|---|
| How much larger each buff makes a hit, on average | The column *Mean factor while up* in [Appendix A.1](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#a-1-12-player-veteran-trials), and for groups of two to four in [A.2](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#a-2-2-to-4-players-veteran-dungeons-and-arenas) |
| That the game's own numbers hold | [Section 4.1](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#4-1-the-method-recovers-what-the-game-states) |
| What each buff added over all the fights | [Section 4.2](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#4-2-what-each-effect-added) |
| Why armour runs out and critical damage stops at a cap | [Section 4.3](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#4-3-why-five-pools) |
| Which buffs and debuffs to bring first | [Section 6.1](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#6-1-the-order-by-real-world-effect-on-boss-dps) |
| What is not certain | [Section 5.4](https://xop.co/eso-live-encounterlog-sets-abilities/research/group-buff-values/#5-4-what-is-not-established) |

**The paper and the tab answer different questions.** The paper says what a buff adds in groups like yours, whoever brings it. The tab says what one player's set or skill did in one fight. So the paper is the place to plan a group, and the tab the place to look at how the plan went. If you compare the two, compare the paper's gain with the **loss**, and only where nobody else brought the same buff. The paper's gain is a share of the damage without the buff, so it reads a little higher.

**How exact is it?** A calculation, not a measurement. The value of a buff such as Major Courage is an average over many hits, and the app takes it for everybody. Touch of Z'en is taken as a fixed number of points too, because the finished fight does not have the damage over time effects behind it. The app goes second by second, not hit by hit. Checked against a hit by hit calculation of 113 trial fights, the credit of a tank or healer was off by about 3% of itself in the middle case, and by more than 13% in one case out of ten. That calculation uses the paper's measurements too, so it checks the app's shortcuts and not the values. A row of 0.3% may as well be 0.2% or 0.4%.

**After a game update** a value can be out of date until the app's data is refreshed. The amber line in the status bar says when the game is newer than the data.

The full table of values is in [Damage and mitigation](reference/damage-and-mitigation.md#what-each-buff-and-debuff-counts-for-in-credited-dps).

## Questions

**Why does Combat Metrics show another number?** It shows DPS: the damage that a player's own hits did. The app shows that too, in the fight and on the Damage done tab, and those figures should agree with Combat Metrics. Credited DPS moves damage from the player who hit to the players who made the hit larger. The idea is not new: for Final Fantasy XIV, FF Logs has a figure of this kind and calls it rDPS.

**Do the credited figures of the group add up to its DPS?** Not yet. The damage dealers' DPS still has everything in it that the tanks and healers get credit for, so adding both counts that part twice.

**A set of mine was up all the time and has a loss of 0.0%. Is it useless?** In that group, for the others' damage, nearly. Look for what else gave the same thing, or whether armour or critical damage had run out ([Reading the list](#reading-the-list)). In another group it may be worth a lot.

**Why is my set not in the list?** It is under the rows, with the reason: *not counted*, *counted in what it lengthens*, *counted in the skill or effect it came with*, or *not up on a boss, or on anybody else who hit one*.

**I tanked or healed. Why does the tab say that I am a damage dealer?** The app has to work out each player's role from their health, magicka and stamina, their gear and their skills, and sometimes it is wrong. A tank without a taunt, a shield or an ice staff is one example. You then have no credited DPS in that fight. The rules are under *Roles* in [what the numbers are based on](user-guide.md#what-the-numbers-are-based-on).

**Why does a row say *source not in the log*?** The log had the buff and who gave it, but neither the set nor the skill behind it. The credit is right, and only the name is missing.

**Do the Champion Point stars and the penetration cap in Settings change it?** No. Those are for the Pen and crit tab. Credited DPS uses the app's defaults, so the same fight always shows the same credit.

**Is my own buff on my own hits in my credit?** No, it is in your own hits. Credit is only what you did for others.
