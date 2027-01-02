## Unofficial encounter log version 15 documentation:

All lines begin with the time in milliseconds since logging began, which is the session's BEGIN_LOG, and the line type. Fields are separated by commas. Names and other free text are in "surrounding" inverted commas; a word from a fixed list (DAMAGE, VETERAN, HOSTILE) is not. An iconPath is the game's path to a DirectDraw Surface file (`.dds`), which [EsoExtractData](https://en.uesp.net/wiki/ESO_Mod:EsoExtractData) extracts. A texturePath is a map's texture without the `.dds` (`reapersmarch/Maw_of_Lorkaj_Base`). The fields named timeSinceEpochMS and startTimeMS are Unix time in milliseconds; a durationMS is a length of time. Booleans are represented using T or F characters. "Reading the lines" below has what these rules and the field lists leave out.

`<unitState>` refers to the following fields for a unit: unitId, health/max, magicka/max, stamina/max, ultimate/max, werewolf/max, shield, mapNormalisedX, mapNormalisedY, headingRadians.

`<targetUnitState>` is replaced with an asterisk if the source and target are the same.

`<equipmentInfo>` refers to the following fields for a piece of equipment: slot, id, isCP, level, trait, displayQuality, setId, enchantType, isEnchantCP, enchantLevel, enchantQuality.

`<scribingInfo>` refers to the following fields for an ability: focusScript, signatureScript, affixScript. The game writes each (abilityId, scripts) combination once per BEGIN_LOG session, nearly always directly before the PLAYER_INFO of the first player seen with it, and one abilityId covers several focus scripts of a grimoire, so the scripts belong to that player rather than to the id. The same ability is most often also written once without `<scribingInfo>`. Neither is a rule without exceptions. `src/scribing.py` has the details and the first measurements, on four logs. Counted again on 441 split logs (January 2027; 2,509 lines with scripts in 382 of them): no combination is written twice in a log, 2,496 of the lines stand before a PLAYER_INFO with only ABILITY_INFO and EFFECT_INFO lines between and 13 do not, and the line without scripts is there once for 1,802 of the 1,894 abilities and missing for the other 92. An ability has one set of scripts in a log 1,396 times, and two to five sets 498 times.

## Line types

BEGIN_LOG, timeSinceEpochMS, logVersion, realmName, language, gameVersion

END_LOG

The last line of a logging session. The game writes nothing between it and the next BEGIN_LOG. In the maintainer's raw logs of September 2025 to January 2027 (340 sessions, counted in January 2027) every session ends in one, and no line stands between it and the next BEGIN_LOG. 235 sessions have another after them in the same file: it began within 4 seconds 4 times, the fifth soonest after 14 seconds, and half after more than 18 minutes. While logging is on, the log is seldom still: between two lines of a session more than 5 minutes passed 9 times, in 6 of the 340 sessions, and 24.2 minutes at the longest, in April 2026. The count of December 2026 that the app's rule was made on (issue #635, `src/gui/log_state.py`) had 335 sessions, 229 with another after them, and 15.1 minutes as the longest silence. Not looked at in the live game yet: whether `/reloadui` or a loading screen writes one, how soon the line reaches the file, and what a game that crashes leaves.

BEGIN_COMBAT

END_COMBAT

The game also writes END_COMBAT and then BEGIN_COMBAT, with every group member's PLAYER_INFO again, in the middle of a fight. It happens most often as the logging player accepts a resurrection: 48 logs of April to October 2026 held 53 such pairs, 0 to 484 ms apart, 45 of them straight after a `SOUL_GEM_RESURRECTION_ACCEPTED` on the logging player. The engine takes such a pair as one fight when the two lines are at most a second apart and an enemy the group hit in the fight's last seconds is still alive (`COMBAT_RESUME_MS` and `_continues_last_fight` in `src/esolog_tail.py`). The time alone does not tell: the group's damage often reaches the next pack between the two lines, and of the 51 other pairs that were half a second to three seconds apart none was the same pull. A boss fight is also carried on after a longer gap while the group is still hitting its enemies (`src/waiting_hits.py`).

BEGIN_COMBAT and END_COMBAT follow the logging player's combat state, not the group's: a group member's hit often lands first. In 393 split logs of January to October 2026 (8,816 fights), a player's hit or taunt came before the BEGIN_COMBAT line in 4,243 fights (48.1%), a median 14 ms early, often in the line's own millisecond and written before it. See "Who acted first" below and `src/fight_opener.py`.

PLAYER_INFO, unitId, [longTermEffectAbilityId,...], [longTermEffectStackCounts,...], [[`<equipmentInfo>`],...], [primaryAbilityId,...], [backupAbilityId,...]

BEGIN_CAST, durationMS, channeled, castTrackId, abilityId, `<sourceUnitState>`, `<targetUnitState>`

END_CAST, endReason, castTrackId, abilityId, interruptingAbilityId:optional, interruptingUnitId:optional

The abilityId is the ability of the cast that ended, whatever ended it. Other descriptions of the log call it interruptedAbilityId, and the game's own help leaves it out.

COMBAT_EVENT, actionResult, damageType, powerType, hitValue, overflow, castTrackId, abilityId, `<sourceUnitState>`, `<targetUnitState>`

HEALTH_REGEN, effectiveRegen, `<unitState>`

UNIT_ADDED, unitId, unitType, isLocalPlayer, playerPerSessionId, monsterId, isBoss, classId, raceId, name, displayName, characterId, level, championPoints, ownerUnitId, reaction, isGroupedWithLocalPlayer

UNIT_CHANGED, unitId, classId, raceId, name, displayName, characterId, level, championPoints, ownerUnitId, reaction, isGroupedWithLocalPlayer

UNIT_REMOVED, unitId

EFFECT_CHANGED, changeType, stackCount, castTrackId, abilityId, `<sourceUnitState>`, `<targetUnitState>`, playerInitiatedRemoveCastTrackId:optional

ABILITY_INFO, abilityId, name, iconPath, interruptible, blockable, `<scribingInfo>`:optional

EFFECT_INFO, abilityId, effectType, statusEffectType, effectBarDisplayBehaviour, grantsSynergyAbilityId:optional

MAP_CHANGED, id, name, texturePath

ZONE_CHANGED, id, name, dungeonDifficulty

TRIAL_INIT, id, inProgress, completed, startTimeMS, durationMS, success, finalScore

BEGIN_TRIAL, id, startTimeMS

END_TRIAL, id, durationMS, success, finalScore, finalVitalityBonus

ENDLESS_DUNGEON_BEGIN, id, startTimeMS, unknownBoolean

ENDLESS_DUNGEON_END, id, durationMS, finalScore, unknownBoolean

ENDLESS_DUNGEON_STAGE_END, id, dungeonBeginStartTimeMS

ENDLESS_DUNGEON_BUFF_ADDED, id, abilityId

ENDLESS_DUNGEON_BUFF_REMOVED, id, abilityId

ENDLESS_DUNGEON_INIT, id, startTimeMS, unknownBoolean

In ENDLESS_DUNGEON_INIT the startTimeMS is 0 when the Archive is in no run, and twice it was a number of seven digits that is no time (see below).

## Reading the lines, as live logs record them

What a parser needs and the field lists do not say. Counted in January 2027 on the app's 441 split logs of game versions 11.2 to 12.1 (246 million lines, all of log version 15) with `scripts/survey_lake.py`, whose docstring names the column it takes from each field:

- **The lists above are whole for these logs.** They hold no other line type, and every line has its type's number of fields, but for one line that a log holds in two pieces. The optional fields: ABILITY_INFO has its three scripts on 2,509 of 549,558 lines and EFFECT_INFO its grantsSynergyAbilityId on 4,647 of 399,864. EFFECT_CHANGED has its last field on 32,478 lines, every one a FADED. END_CAST has its last two on every INTERRUPTED line and on no other.
- **The game's own help differs in four places.** `/encounterlog format` lists MAP_INFO and ZONE_INFO where the log writes MAP_CHANGED and ZONE_CHANGED. It gives END_CAST without its abilityId and ABILITY_INFO without the scripts, and it has none of the ENDLESS_DUNGEON lines. The command has two more options, `verbose` for a format that names each field and `inline` for ability information inside the lines and not on lines of its own. This document describes neither, and none of these logs was written with one.
- **There are two clocks.** A line's first field counts from the session's BEGIN_LOG, whose own first field is 2 to 19 and never 0. BEGIN_LOG's timeSinceEpochMS plus that field is the line's Unix time. Many lines share a millisecond, and only their place in the file puts them in order. The startTimeMS of BEGIN_TRIAL, ENDLESS_DUNGEON_BEGIN and ENDLESS_DUNGEON_STAGE_END is Unix time. TRIAL_INIT's is Unix time on 45 of 437 lines and 0 on the others. A file can hold several sessions, and each BEGIN_LOG starts the clock again.
- **A name can hold a comma or a quotation mark.** 1,321 ABILITY_INFO names hold a comma (`"Food: HS, Meat"`), and so do 1,450 monsters' (`"Target Iron Atronach, Trial"`, a Trial dummy). A quotation mark inside a name is neither doubled nor escaped: `"Ice "Door" Teleport"` and `""Eyeballs""`, on two lines. A CSV reader gets those two names wrong; `scripts/survey_lake.py` reads such a line from both ends. No player's name or handle held either.
- **PLAYER_INFO's lists are in square brackets**, and each piece of equipment in brackets of its own inside the list: `[[HEAD,...],[NECK,...]]`. A list can be empty, `[]`. 451 of 79,067 lines have neither bar, which says that the game did not have the bars, not that the player had none (`src/presence.py`). One empty bar beside a filled one is another matter: 1,671 lines have a primary bar and no backup bar, 1,464 of them a wearer's of the Oakensoul Ring, which allows one bar, and all 22 lines with a backup bar alone are such a wearer's. The first two lists are as long as each other on every line. With isCP set, a level of 16 is champion rank 160 (981,345 of 982,827 such pieces), and the enchantment's level reads the same way. `gear-slots.md` has the seventeen slots.
- **A unit state is ten fields**, each pool as current/max in one of them. Two states are twenty fields, and a state and an asterisk eleven. The asterisk is written whenever source and target are one unit: no line writes the same unit twice. A line with no target has a target state of zeros, unit 0, and no asterisk: 232,365 COMBAT_EVENT lines and 711,200 BEGIN_CAST lines. The source is unit 0 on 27,896 COMBAT_EVENT lines and on 1,325,172 EFFECT_CHANGED lines: 485,413 UPDATED, 442,427 FADED and 397,332 GAINED. A FADED of caster 0 ends the copy that was GAINED with caster 0 when one stands. When none does, it ends the copy of a caster whose unit has gone (`scripts/survey_lake.py`, whose tests have both cases). Which effects are GAINED or UPDATED with no caster has not been looked into. A pool's current value can be above its maximum (magicka on 1.3 million COMBAT_EVENT sources: the maximum lags, `src/resources.py`), and a unit can have health 0/0 (54,543 sources). The heading runs from -π to 2π. 12,460 of 48 million source positions lie outside 0 to 1.
- **Ids are given out again.** Of the 310,968 unit ids of these logs, 7,142 named more than one unit in their log, and 2,258 of those units of two types. A monster's id is used again later, and the id of a player who left can go to a monster (`src/presence.py`). A castTrackId comes again too, which is another thing: by an earlier count on 391 logs, 388,764 of 5.3 million BEGIN_CAST lines reused one their caster had used, and most of those are the same cast written twice, a channelled heavy attack's second line or a synergy's second ability id in the same millisecond. 92,309 came at a later time, after the track's END_CAST: a synergy taken again, or a proc that the game writes as a cast at every tick (`src/casts.py`).
- **A player can have no name.** 6,047 of 15,584 player units have an empty name, an empty displayName and characterId 0, 1,178 of them grouped with the logging player. The displayName is the account's handle and begins with @. On 4,918 player units the characterId is above 2^63, so it needs an unsigned 64-bit number or text.
- **END_CAST's endReason** is COMPLETED (6,236,066 lines), PLAYER_CANCELLED (23,290) or INTERRUPTED (22,552). The abilityId is 0 on 321 lines, none of them COMPLETED, and the interruptingUnitId is 0 on 1,890.
- **finalVitalityBonus is in points**, 1,000 for each life left: a multiple of 1,000 on all 179 END_TRIAL lines, and 36,000 at most (`src/trial_result.py`).

## The fields' values, as live logs record them

The words and numbers a field takes in the same 441 logs, the most frequent first. They are what these logs hold, not all that the game can write, so a parser should keep a value it does not know.

- **actionResult**, 66 values: HOT_TICK, POWER_ENERGIZE, DAMAGE, DOT_TICK, DOT_TICK_CRITICAL, CRITICAL_DAMAGE, HEAL, HOT_TICK_CRITICAL, IMMUNE, ABILITY_ON_COOLDOWN, QUEUED, CRITICAL_HEAL, DAMAGE_SHIELDED, SNARED, STUNNED, BLOCKED_DAMAGE, TAUNTED, BAD_TARGET, CASTER_DEAD, KNOCKBACK, POWER_DRAIN, DIED, SPRINTING, ROOTED, DIED_XP, DODGED, HEAL_ABSORBED, OFFBALANCE, CANNOT_USE, STAGGERED, SILENCED, TARGET_OUT_OF_RANGE, TARGET_DEAD, CANT_SEE_TARGET, CHARMED, FAILED_REQUIREMENTS, SOUL_GEM_RESURRECTION_ACCEPTED, INTERRUPT, FEARED, FALL_DAMAGE, RESURRECT, INSUFFICIENT_RESOURCE, REFLECTED, INTERCEPTED, FAILED, NO_LOCATION_FOUND, TARGET_NOT_IN_VIEW, DIED_COMPANION_XP, BUSY, KILLING_BLOW, BLOCKED, REINCARNATING, IN_AIR, MISS, FALLING, TARGET_TOO_CLOSE, SWIMMING, MISSING_FILLED_SOUL_GEM, CANT_SWAP_HOTBAR_IS_OVERRIDDEN, BLADETURN, CAST_AT_PET_LIMIT, AT_PET_LIMIT, KILLED_BY_SUBZONE, IN_COMBAT, PACIFIED, INVALID_JUSTICE_TARGET.
- **hitValue** is damage or healing with some results only, and `src/damage_kinds.py` has which. An IMMUNE line carries a value above 0 on 2,048,473 of 2,408,652 lines and is no damage. On a heal the overflow is the overheal, and on a killing hit the overkill.
- **damageType**, 13 values: GENERIC, PHYSICAL, MAGIC, FIRE, COLD (the game's frost), SHOCK, BLEED, POISON, DISEASE, OBLIVION, NONE, DROWN, EARTH.
- **powerType** is a number: 1, 0, 4, 8, 2, 5, 33 and 32 occur. On POWER_ENERGIZE and POWER_DRAIN it is the pool that gained or lost, 1 for magicka, 2 for werewolf, 4 for stamina and 8 for ultimate (`src/resources.py`), and no other value occurs there. What it says on other results has not been looked into: 5 is on Molten Whip's lines alone, and 32 and 33 on a few skills' such as Blood for Blood and Funnel Health.
- **unitType**: MONSTER, PLAYER, OBJECT (6,775 units, a wall or a portal, and also what hits players: Dolorous Cista, Malicious Sphere, Ossein Cage) and SIEGE_WEAPON (one unit). A companion is a MONSTER.
- **reaction**: HOSTILE, NPC_ALLY, FRIENDLY, PLAYER_ALLY, NEUTRAL, COMPANION.
- **changeType**: GAINED, FADED, UPDATED.
- **dungeonDifficulty**: NONE, VETERAN, NORMAL.
- **effectType**: BUFF, DEBUFF. **statusEffectType**: NONE, MAGIC, BLEED, SNARE, ROOT, ENVIRONMENT, POISON, WEAKNESS, DISEASE, STUN. **effectBarDisplayBehaviour**: NEVER, DEFAULT, ALWAYS.

## The Infinite Archive's lines, as live logs record them

The game's own `/encounterlog format` lists none of the six ENDLESS_DUNGEON lines. Measured on 34 runs of game versions 11.2 to 12.1 (December 2026, issue #454; `src/archive_run.py` has the counts behind the app's use of them):

- The id is 1 on every line. The Archive is zone 1436, written `NORMAL`.
- `ENDLESS_DUNGEON_BEGIN,1,<startTimeMS>,F|T` is written once as a run starts. Its start time, in Unix milliseconds, is the run's key: every `ENDLESS_DUNGEON_STAGE_END,1,<startTimeMS>` of the run repeats it.
- No line names the arc, the cycle or the stage. A run is three stages a cycle and five cycles an arc, so they are counted from the stage ends: with n stages ended, arc n / 15 + 1, cycle (n mod 15) / 3 + 1, stage n mod 3 + 1, each division in whole numbers with the remainder dropped (after 44 stages: arc 3, cycle 5, stage 3). The count agrees with the map on every one of 1,126 stage ends: a cycle's third stage ends on the map whose texture is `u40_tomeHold_Boss1`, an arc's fifteenth on `u40_tomeHold_Boss2`, and no other stage on either. A side room (`u40_tomeHold_Secret*`) ends no stage.
- A stage's end is often written before the END_COMBAT of the fight that ended it: in 223 of 1,151, a median 5 s before.
- `ENDLESS_DUNGEON_END,1,<durationMS>,<finalScore>,F` is written when the run ends, at its last wipe or when the players end it themselves, and for 10 of the 34 runs only: a run the players walk away from has no end line. On those ten the score is 1,000 for an ordinary stage, 4,000 for a cycle boss's and 10,000 for an arc boss's, 36,000 an arc: 72,000 after 30 stages, 234,000 after 99. The duration is within 2 s of the time since the run's begin line.
- `ENDLESS_DUNGEON_INIT` says which run the Archive is in. The app's split logs hold eight, all on game version 12.1: `1,0,T` with no run, five times, after the ZONE_CHANGED into the Archive or after another such line; `1,<startTimeMS>,F` with that run in progress, three times, each inside the run and straight after an `ENDLESS_DUNGEON_BUFF_ADDED`. The splits of earlier versions do not hold the line. The game's own logs do, on 11.2 and 11.3 as well: twelve lines in the 159 logs kept on 2026-12-15, `1,0,T` four times, `1,<startTimeMS>,F` four times, `1,<startTimeMS>,T` twice and `1,<a number of seven digits>,F` twice. What the boolean and the seven digits say is not known. By January 2027 the splits hold thirteen of these lines, all on 12.1: `1,0,T` eight times, `1,<startTimeMS>,F` four times and once `1,0,F`, a shape not seen before.
- `ENDLESS_DUNGEON_BEGIN` is written as the run starts: its `startTimeMS` is near the line's own time, which is BEGIN_LOG's Unix time and the line's milliseconds. On the 37 BEGIN lines of the splits of January 2027 it is 1,478 ms before to 3,280 ms after, within 2.1 s on 36 of them, with the median 329 ms after. One of the 38 runs in those splits has stage ends and no BEGIN line. The count of December 2026 had 34 runs, 33 of them with their beginning in the log.
- No ZONE_CHANGED and no BEGIN_LOG falls between a run's first line and its last stage end in any of the 34.
- `ENDLESS_DUNGEON_BUFF_ADDED` and `_REMOVED` carry the logging player's own Verses and Visions, by ability id, and nobody else's. A Verse is removed as the next stage ends; a Vision taken again is added again.
- `PLAYER_INFO` has everybody's: the first list holds the ids of the Verses and Visions each player has as combat starts, and the second how often each was picked. On 36 runs (2,805 fights, December 2026) the logging player's lines never list one that the lines above do not say is held, with the same count every time. Two things are missing from them: the four transformations (Ice Avatar 202134, Werewolf Behemoth 191802, Undead Avatar 220189, Iron Atronach 196018), of which the last two show by the effect of the form (220811, 196020), an Ice Avatar seldom (212060 and 212061) and a Werewolf Behemoth never, and everything in a side room (`src/verses_visions.py` has the counts).
- Whether an id is a Verse or a Vision is in its icon's name in `ABILITY_INFO`, `verse_...` or `vision_...`. The effects a pick causes carry the same icon.
- The Threads, the run's lives, are in no line.

## Taunts, as live logs record them

Found while building the taunt uptime line and the marks on taunting abilities (October 2026, twelve logs, 1,361 taunts):

- A taunt that lands writes `COMBAT_EVENT,TAUNTED,GENERIC,0,0,0,<castTrackId>,38254,<source>,<target>`. Its abilityId is always 38254 (the generic "Taunt"), so the event alone does not say which skill taunted. Its `castTrackId` is the one the taunting skill's own `BEGIN_CAST` and `COMBAT_EVENT` hits carry, which names the skill in every one of the 1,361 cases (1,357 through the cast, 4 through a hit alone).
- The game keeps one debuff on the taunted enemy, ability 38254 "Taunt", written as `EFFECT_CHANGED` GAINED and FADED lines whose target unit state is the enemy's. Its spans are the taunt uptime. There is no UPDATED line for it: the 441 split logs of January 2027 hold 105,326 GAINED and 104,317 FADED and not one UPDATED. A fresh taunt while one is up is a FADED and then a GAINED: 52,023 of the GAINED lines came within 5 ms of a FADED on the same enemy, 44,191 of them the same tank's taunt again and 7,832 another tank's.
- The skill a player slots is not always the id that casts and hits. Destructive Clench (38984) with an ice staff is logged as Frost Clench (38989), a separate id with the same icon (`ability_destructionstaff_005_a`); 175 of the 1,361 taunts were of that kind. Inner Rage, Pierce Armor, Ransack, Inner Fire, Inner Beast, Leashing Soul, Goading Throw and Chains of Dominance are logged under their slotted ids.
- `UNIT_ADDED` flags bosses with `isBoss` (the sixth field after the line type: `UNIT_ADDED,125,MONSTER,F,0,89037,T,...` is Nahviintaas). Enemies stay in the engine's unit list from fight to fight within a zone, so a boss is only measured in a fight in which the group hit it (`fight_units` in `src/esolog_tail.py`).
- A TAUNTED can trail its skill's first hit by a millisecond, carrying the hit's `castTrackId`: 173 of 5,382 opening hits had the same player's TAUNTED 1 to 5 ms later. This count is from the 393 logs of the next section (`src/fight_opener.py`), not from the twelve.

## Who acted first, as live logs record it

Found while building the line under the fight pane that says who opened the fight (issue #159; 393 split logs, 8,816 fights):

- The log has no threat or aggro line. A hostile's `BEGIN_CAST` names its target in `<targetUnitState>`, and so does its `COMBAT_EVENT`, which is how the log shows whom a monster went for first. A monster acted before any player hit or taunt in 1,545 fights (17.5%).
- A `DAMAGE_SHIELDED` line names the absorbing shield's ability, not the attack. The attack follows on the next line with the same `castTrackId`, source, target and time, carrying the rest of the damage or 0: in one Halls of Fabrication log 10,077 of 10,111 partners were on the next line, and 520 absorb lines had none.
- A dead monster's leftover area or damage over time still writes hits on players after its `DIED_XP`, with the monster's health at 0 in the source unit state. A hazard is a unit named as its own ability (Scorching Barrier).
- A hostile monster's `UNIT_ADDED` is written lazily: in 30 logs, 96.6% came in the same millisecond as the monster's first logged line, and all within a second.
- `castTrackId` 0 occurs on real hits, Inspired Scholarship's procs among them, and names no cast.
- `mapNormalisedX` and `mapNormalisedY` are normalised to the map the last `MAP_CHANGED` named, usually from 0 to 1 but not always; the heading is in radians, from -π to 2π.

## Buffs and debuffs from several players, as live logs record them

Found while working out what each player's buffs and debuffs add to the group's damage (issue #576; December 2026, up to 443 split logs of versions 11.2 to 12.1):

- **Most named buffs are written twice**, under an id that everybody who gives the buff shares and under one of the source's own. Major Breach is 61743 whoever puts it on, and beside it 62485 from Pierce Armor or 62775 from Elemental Susceptibility. Both lines name the same caster and target, in the same moment. The second one says what the buff came from. Where its id belongs to no single skill, the `castTrackId` leads to the cast.
- **On an enemy the game keeps the newest copy of many debuffs, not of all.** When a second player put the same id on it, the first player's copy got its `FADED` within 50 ms in 98% of about 472,000 cases in 100 logs. A tank's Major Breach therefore reads as ended whenever a damage dealer's skill puts its own there. Crusher is one that does not: in some 3,900 changes from one caster to another on 200 veteran logs no copy ended early as the next began (`src/credit.py`). On players it depends on the buff: Exploitation and the class passives' Minor Savagery replace each other (98% and more), while Resonating Glyphic, Aura of Pride and Lucent Echoes stand side by side (under 10%).
- **No line says how long an effect runs.** `scripts/generate_effect_times.py` measures it from the copies that nobody replaced, and `data/buffs/running_times.json` holds the result.
- **Some effects have no running time.** A player with Inspired Scholarship on a bar gets one `GAINED` line for Major Brutality (183049) and keeps the buff through the fights that follow.
- **A skill on the ground writes a `FADED` and a `GAINED` line with every tick.** Razor Caltrops' Major Breach (40254) does so each second, though each copy would run about 4 seconds (4.2 in `data/buffs/running_times.json`).
- **An id can change its meaning.** 62800, from a Templar's passive, was Minor Sorcery up to and including 12.0 and is named Illuminate since 12.1. 62319 and 62320 were Minor Prophecy up to and including 12.0 and are Exploitation since 12.1. 134340 was Stone Giant in 11.2 and is Heat Shock since 11.3.
- **A scribed skill's ids can be named after its script.** 227069 is "Magical Banner" in one log and "Shocking Banner" in another, so neither its name nor its id says what it does.
- **An id can belong to a skill and not to the buff it sometimes gives.** 227600 comes with every scribed banner, and 15,110 of its 22,396 `GAINED` lines in 100 logs came without the Minor Courage that some banners give.

## Companion kills, as live logs record them

Found while checking whether the engine misses enemy deaths (December 2026, 441 split logs, 1,776 such lines in 16 of them):

- `DIED_COMPANION_XP` is not a death of its own. Every one follows a `DIED_XP` for the same enemy, on the next line in 1,775 cases (the line after that in one), in the same millisecond or 1 ms later. The two lines share the `castTrackId`, the `abilityId` and the target unit state (the enemy at 0 health).
- The source is not always the same on the two lines. On the `DIED_COMPANION_XP` it is always the companion. On the `DIED_XP` it is the unit that landed the killing blow: the logging player in 1,559 pairs, another group member in 91, the companion itself in 78, a pet in 46 and an unowned monster in 2.
- The `hitValue` differs on every pair (455 and 160 in one). It may be the experience each line awards; that has not been checked.
- The `DIED_XP` carries the death, boss deaths included (39 of the 1,776), so `src/esolog_tail.py` reads no death from `DIED_COMPANION_XP`; taking it as one would count each death twice.
- Counted again in January 2027 on 441 split logs: 1,917 such lines in 17 logs, every one after a `DIED_XP` for the same enemy with the same `castTrackId` and `abilityId`, on the next line in 1,916 cases and the line after that in one, and with another `hitValue` on every pair.
