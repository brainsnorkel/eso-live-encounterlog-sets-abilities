## Unofficial encounter log version 15 documentation:

All lines begin with the time in milliseconds since logging began and the line type. Every field is comma separated. All strings are annotated with "surrounding" inverted commas. All texturePaths and iconPaths are filepaths to BC3 DXT5 DirectDraw Surface files which can be extracted using [EsoExtractData](https://en.uesp.net/wiki/ESO_Mod:EsoExtractData). Timestamps are Unix time in milliseconds. Booleans are represented using T or F characters.

`<unitState>` refers to the following fields for a unit: unitId, health/max, magicka/max, stamina/max, ultimate/max, werewolf/max, shield, mapNormalisedX, mapNormalisedY, headingRadians.

`<targetUnitState>` is replaced with an asterisk if the source and target are the same.

`<equipmentInfo>` refers to the following fields for a piece of equipment: slot, id, isCP, level, trait, displayQuality, setId, enchantType, isEnchantCP, enchantLevel, enchantQuality.

`<scribingInfo>` refers to the following fields for an ability: focusScript, signatureScript, affixScript. The game writes each (abilityId, scripts) combination once per BEGIN_LOG session, directly before the PLAYER_INFO of the first player seen with it, and one abilityId covers several focus scripts of a grimoire, so the scripts belong to that player rather than to the id. The same ability is also written once without `<scribingInfo>`. `src/scribing.py` has the details and the measurements behind them.

## Line types

BEGIN_LOG, timeSinceEpochMS, logVersion, realmName, language, gameVersion

END_LOG

The last line of a logging session. The game writes nothing between it and the next BEGIN_LOG. In the maintainer's raw logs of September 2025 to December 2026 all 335 sessions end in one, and of the 229 that another session follows in the same file, that one began within 4 seconds 4 times, the next after 14 seconds, and half after more than 19 minutes (issue #635). While logging is on, the log is seldom still: in 245 of those sessions no line came for more than 5 minutes 7 times, and for 15.1 minutes at the longest. Not looked at in the live game yet: whether `/reloadui` or a loading screen writes one, how soon the line reaches the file, and what a game that crashes leaves.

BEGIN_COMBAT

END_COMBAT

The game also writes END_COMBAT and then BEGIN_COMBAT, with every group member's PLAYER_INFO again, in the middle of a fight. It happens most often as the logging player accepts a resurrection: 48 logs of April to October 2026 held 53 such pairs, 0 to 484 ms apart, 45 of them straight after a `SOUL_GEM_RESURRECTION_ACCEPTED` on the logging player. The engine treats such a pair as one fight (`COMBAT_RESUME_MS` in `src/esolog_tail.py`).

BEGIN_COMBAT and END_COMBAT follow the logging player's combat state, not the group's: a group member's hit often lands first. In 393 split logs of January to October 2026 (8,816 fights), a player's hit or taunt came before the BEGIN_COMBAT line in 4,243 fights (48.1%), a median 14 ms early, often in the line's own millisecond and written before it. See "Who acted first" below and `src/fight_opener.py`.

PLAYER_INFO, unitId, [longTermEffectAbilityId,...], [longTermEffectStackCounts,...], [`<equipmentInfo>`,...], [primaryAbilityId,...], [backupAbilityId,...]

BEGIN_CAST, durationMS, channeled, castTrackId, abilityId, `<sourceUnitState>`, `<targetUnitState>`

END_CAST, endReason, castTrackId, interruptedAbilityId, interruptingAbilityId:optional, interruptingUnitId:optional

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

## The Infinite Archive's lines, as live logs record them

The game's own `/encounterlog format` lists none of the six ENDLESS_DUNGEON lines. Measured on 34 runs of game versions 11.2 to 12.1 (December 2026, issue #454; `src/archive_run.py` has the counts behind the app's use of them):

- The id is 1 on every line. The Archive is zone 1436, written `NORMAL`.
- `ENDLESS_DUNGEON_BEGIN,1,<startTimeMS>,F|T` is written once as a run starts. Its start time, in Unix milliseconds, is the run's key: every `ENDLESS_DUNGEON_STAGE_END,1,<startTimeMS>` of the run repeats it.
- No line names the arc, the cycle or the stage. A run is three stages a cycle and five cycles an arc, so they are counted from the stage ends: with n stages ended, arc n / 15 + 1, cycle (n mod 15) / 3 + 1, stage n mod 3 + 1. The count agrees with the map on every one of 1,126 stage ends: a cycle's third stage ends on the map whose texture is `u40_tomeHold_Boss1`, an arc's fifteenth on `u40_tomeHold_Boss2`, and no other stage on either. A side room (`u40_tomeHold_Secret*`) ends no stage.
- A stage's end is often written before the END_COMBAT of the fight that ended it: in 223 of 1,151, a median 5 s before.
- `ENDLESS_DUNGEON_END,1,<durationMS>,<finalScore>,F` is written when the run ends, at its last wipe or when the players end it themselves, and for 10 of the 34 runs only: a run the players walk away from has no end line. On those ten the score is 1,000 for an ordinary stage, 4,000 for a cycle boss's and 10,000 for an arc boss's, 36,000 an arc: 72,000 after 30 stages, 234,000 after 99. The duration is within 2 s of the time since the run's begin line.
- `ENDLESS_DUNGEON_INIT` says which run the Archive is in. The app's split logs hold eight, all on game version 12.1: `1,0,T` with no run, five times, after the ZONE_CHANGED into the Archive or after another such line; `1,<startTimeMS>,F` with that run in progress, three times, each inside the run and straight after an `ENDLESS_DUNGEON_BUFF_ADDED`. The splits of earlier versions do not hold the line. The game's own logs do, on 11.2 and 11.3 as well: twelve lines in the 159 logs kept on 2026-12-15, `1,0,T` four times, `1,<startTimeMS>,F` four times, `1,<startTimeMS>,T` twice and `1,<a number of seven digits>,F` twice. What the boolean and the seven digits say is not known.
- `ENDLESS_DUNGEON_BEGIN` is written as the run starts: its `startTimeMS` is within 2.1 s of the line's own time, BEGIN_LOG's Unix time and the line's milliseconds, on each of the splits' 34 lines.
- No ZONE_CHANGED and no BEGIN_LOG falls between a run's first line and its last stage end in any of the 34.
- `ENDLESS_DUNGEON_BUFF_ADDED` and `_REMOVED` carry the logging player's own Verses and Visions, by ability id, and nobody else's. A Verse is removed as the next stage ends; a Vision taken again is added again.
- `PLAYER_INFO` has everybody's: the first list holds the ids of the Verses and Visions each player has as combat starts, and the second how often each was picked. On 36 runs (2,805 fights, December 2026) the logging player's lines never list one that the lines above do not say is held, with the same count every time. Two things are missing from them: the four transformations (Ice Avatar 202134, Werewolf Behemoth 191802, Undead Avatar 220189, Iron Atronach 196018), of which the last two show by the effect of the form (220811, 196020), and everything in a side room (`src/verses_visions.py` has the counts).
- Whether an id is a Verse or a Vision is in its icon's name in `ABILITY_INFO`, `verse_...` or `vision_...`. The effects a pick causes carry the same icon.
- The Threads, the run's lives, are in no line.

## Taunts, as live logs record them

Found while building the taunt uptime line and the marks on taunting abilities (October 2026, twelve logs, 1,361 taunts):

- A taunt that lands writes `COMBAT_EVENT,TAUNTED,GENERIC,0,0,0,<castTrackId>,38254,<source>,<target>`. Its abilityId is always 38254 (the generic "Taunt"), so the event alone does not say which skill taunted. Its `castTrackId` is the one the taunting skill's own `BEGIN_CAST` and `COMBAT_EVENT` hits carry, which names the skill in every one of the 1,361 cases (1,357 through the cast, 4 through a hit alone).
- The game keeps one debuff on the taunted enemy, ability 38254 "Taunt", written as `EFFECT_CHANGED` GAINED, UPDATED (a fresh taunt while one is up) and FADED lines whose target unit state is the enemy's. Its spans are the taunt uptime.
- The skill a player slots is not always the id that casts and hits. Destructive Clench (38984) with an ice staff is logged as Frost Clench (38989), a separate id with the same icon (`ability_destructionstaff_005_a`); 175 of the 1,361 taunts were of that kind. Inner Rage, Pierce Armor, Ransack, Inner Fire, Inner Beast, Leashing Soul, Goading Throw and Chains of Dominance are logged under their slotted ids.
- `UNIT_ADDED` flags bosses with `isBoss` (the seventh field after the line type: `UNIT_ADDED,125,MONSTER,F,0,89037,T,...` is Nahviintaas). Enemies stay in the engine's unit list from fight to fight within a zone, so a boss is only measured in a fight that hit or taunted it.
- A TAUNTED can trail its skill's first hit by a millisecond, carrying the hit's `castTrackId`: 173 of 5,382 opening hits had the same player's TAUNTED 1 to 5 ms later.

## Who acted first, as live logs record it

Found while building the line under the fight pane that says who opened the fight (issue #159; 393 split logs, 8,816 fights):

- The log has no threat or aggro line. A hostile's `BEGIN_CAST` names its target in `<targetUnitState>`, and so does its `COMBAT_EVENT`, which is how the log shows whom a monster went for first. A monster acted before any player hit or taunt in 1,545 fights (17.5%).
- A `DAMAGE_SHIELDED` line names the absorbing shield's ability, not the attack. The attack follows on the next line with the same `castTrackId`, source, target and time, carrying the rest of the damage or 0: in one Halls of Fabrication log 10,077 of 10,111 partners were on the next line, and 520 absorb lines had none.
- A dead monster's leftover area or damage over time still writes hits on players after its `DIED_XP`, with the monster's health at 0 in the source unit state. A hazard is a unit named as its own ability (Scorching Barrier).
- A hostile monster's `UNIT_ADDED` is written lazily: in 30 logs, 96.6% came in the same millisecond as the monster's first logged line, and all within a second.
- `castTrackId` 0 occurs on real hits, Inspired Scholarship's procs among them, and names no cast.
- `mapNormalisedX` and `mapNormalisedY` are normalised to the map the last `MAP_CHANGED` named, usually from 0 to 1 but not always; the heading is in radians.

## Buffs and debuffs from several players, as live logs record them

Found while working out what each player's buffs and debuffs add to the group's damage (issue #576; December 2026, up to 443 split logs of versions 11.2 to 12.1):

- **Most named buffs are written twice**, under an id that everybody who gives the buff shares and under one of the source's own. Major Breach is 61743 whoever puts it on, and beside it 62485 from Pierce Armor or 62775 from Elemental Susceptibility. Both lines name the same caster and target, in the same moment. The second one says what the buff came from. Where its id belongs to no single skill, the `castTrackId` leads to the cast.
- **On an enemy the game keeps the newest copy of a debuff.** When a second player put the same id on it, the first player's copy got its `FADED` within 50 ms in 98% of about 472,000 cases in 100 logs. A tank's Major Breach therefore reads as ended whenever a damage dealer's skill puts its own there. On players it depends on the buff: Exploitation and the class passives' Minor Savagery replace each other (98% and more), while Resonating Glyphic, Aura of Pride and Lucent Echoes stand side by side (under 10%).
- **No line says how long an effect runs.** `scripts/generate_effect_times.py` measures it from the copies that nobody replaced, and `data/buffs/running_times.json` holds the result.
- **Some effects have no running time.** A player with Inspired Scholarship on a bar gets one `GAINED` line for Major Brutality (183049) and keeps the buff through the fights that follow.
- **A skill on the ground writes a `FADED` and a `GAINED` line with every tick.** Razor Caltrops' Major Breach (40254) does so each second, though each copy would run 4 seconds.
- **An id can change its meaning.** 62800, from a Templar's passive, was Minor Sorcery until 12.0 and has another name since. 62319 and 62320 were Minor Prophecy until 12.0 and are Exploitation since 12.1. 134340 is Heat Shock since 11.3.
- **A scribed skill's ids can be named after its script.** 227069 is "Magical Banner" in one log and "Shocking Banner" in another, so neither its name nor its id says what it does.
- **An id can belong to a skill and not to the buff it sometimes gives.** 227600 comes with every scribed banner, and 15,110 of its 22,396 `GAINED` lines in 100 logs came without the Minor Courage that some banners give.

## Companion kills, as live logs record them

Found while checking whether the engine misses enemy deaths (December 2026, 441 split logs, 1,776 such lines in 16 of them):

- `DIED_COMPANION_XP` is not a death of its own. Every one follows a `DIED_XP` for the same enemy, on the next line in 1,775 cases (the line after that in one), in the same millisecond or 1 ms later. The two lines share the `castTrackId`, the `abilityId` and the target unit state (the enemy at 0 health).
- The source differs. On the `DIED_COMPANION_XP` it is always the companion. On the `DIED_XP` it is the unit that landed the killing blow: the logging player in 1,559 pairs, another group member in 91, the companion itself in 78, a pet in 46 and an unowned monster in 2.
- The `hitValue` differs on every pair (455 and 160 in one). It may be the experience each line awards; that has not been checked.
- The `DIED_XP` carries the death, boss deaths included (39 of the 1,776), so `src/esolog_tail.py` reads no death from `DIED_COMPANION_XP`; taking it as one would count each death twice.
