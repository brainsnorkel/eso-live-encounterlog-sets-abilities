# #576, engine part: where it stands and how to go on

**Working notes, not for `main`. Remove this folder before the pull request.**

Written 2026-12-29, late evening. The maintainer asked for the engine part ("yes, start on #576 with the engine part") and, the
same evening through another session, for a stop at a sensible point, to be picked up another day.

"The survey" below is the main checkout's git-ignored `build/surveys/credited-dps-2026-12-29-v2`. A session in a worktree can read
it by its full path, but not write to it.

## State

- **No code is written.** Branch `credited-dps-576` started from 67b203bc. Main has moved since: merge it first.
- Done: all choices (in #572 and #576), the prototype, the design below, the reading of the engine.
- Allowed by the maintainer: the branch, the engine part, pushing it, a pull request, its on-open review. Not the merge, not the tab
  (second pull request), not a release.

## Targets (#576, "Done when")

- Small made-up fights test each of the four rules, the armour and critical damage caps, a replaced copy, a player back on a new unit id.
- A test credits damage dealers too: own hits + credit = the group's boss damage.
- Against the hit by hit figures: a tank's or healer's credit off by <= 6% of itself (median) and <= 17% (90th percentile).
  The trial in the engine had 6.2-6.4% and 17.3-17.4% (the survey's `verify4/engine/compare2.txt`); 4.3/16.5% with the survey's own
  penetration and critical damage; 6.8/24.7% without rule 4.
- `replay_compare.py --set quick`, then `--set full --speed`: only the new record differs, no loss of speed. The check reports a
  loss over 10%. Following a rule per id costs about 2.2%, the untuned sum 5.1% overall and 10.8% at worst.
- A fight without a boss, and a set without a value, say so.
- Label `no-changelog`; paste the replay block; on-open review `code-review high <PR> --comment`; answer every finding.

## Files

1. **`src/credit_table.py`** (hand-kept, Python like `pen_crit.DEBUFFS`, because each number carries its reason). This replaces the
   earlier idea of one big JSON table. `Effect(name, scope 'group'|'enemies', part, value, ids, game number, where the game says it)`;
   `SOURCES`: id -> (name, kind: set, skill, enchantment, passive, mastery, status); label-only markers; status casts.
   Take armour and critical damage points from `pen_crit.DEBUFFS`/`BUFFS`, so that no number is kept twice.
2. **`data/buffs/running_times.json`** by **`scripts/generate_effect_times.py`**: id -> seconds a copy runs after its last
   application. Port the survey's `durations.py` (281 logs in 30 s). Its three hand-picked exceptions can become a rule: when one whole
   second holds at least 25% of the copies and lies well below the 90th percentile, take it (42, 68 and 71% for 122389, 122397 and 263825;
   10% at most for any other id). The script should also list ids with a followed name that the table lacks, and the number of lines per id,
   to drop ids never seen. Register: `TABLES` in `scripts/stamp_data_version.py` and `src/self_check.py`, `tracked_groups()`, stamp
   `data/version.json`.
3. **`scripts/check_credit_values.py`** and a unit test that runs it: the numbers against `data/sets/bonuses_en.json`, which the refresh
   renews. The texts state: Major Courage 430, Minor Courage 215, Major Slayer 10%, Major/Minor Force 20/10%, Major/Minor Berserk 10/5%,
   Major/Minor Breach 5948/2974, Major/Minor Vulnerability 10/5%, Major Brittle 20%, Major Brutality 20%; sets: Alkosh (232) 6000,
   Crimson Oath (602) 3541, Lucent Echoes (768) 11%, Powerful Assault (180) 307, Pearlescent Ward (648) 180, Spaulder of Ruin (627) 260,
   Z'en (455) 1% up to 5%, Elemental Catalyst (516) 5% each. Not in any text (look up by hand, and say so): Minor Brittle (but set 579 names 2%
   of something else), Minor Brutality/Sorcery/Savagery/Prophecy, Off Balance, Crusher, Runic Sunder, Crystal Weapon, Tremorscale (UESP's
   text says 0), the Glyphic, the banners, the masteries.
4. **`src/effect_rules.py`**: the open copy also keeps the castTrackId of the line that last applied it (put it before the last two items,
   which `copy_change` and `SharedEnds` read as [-2] and [-1]); closed spans also keep last applied and cast; `_reopen` and `_window` unpack
   six items today; a merge in `_close` takes over the newer last applied and cast. New reader `copies_in(start, end)`: one pass over
   `_closed` and `_open`. `spans_in` goes on returning six items. The rules are added through `pen_crit.new_tracker(extra_rules)` where
   `esolog_tail.py` makes the tracker: `Rule("credit:<id>", {id}, scope)`, one per id. Existing rules stay as they are, so today's figures
   cannot move.
5. **`src/damage_stats.py`**: `PlayerDamage.boss_crit_damage` (a slot; add the hit when it is on a boss and its result is in `CRIT_RESULTS`).
6. **`src/credit.py`**: the sum (below). Called in `ESOLogAnalyzer._pen_crit_fields` after `row['pen_crit']` is set.
7. **`src/casts.py`**: a public reader for `_tracks[player][castTrackId]` -> ability id. Casts from before the fight are pruned by then;
   those copies fall back to the caster's known source.
8. **Record**: `FightHistoryEntry.credit` = {'on': 'boss' or '' (no boss), 'damage', 'ms' (sum of `boss_hit_window`)}; `row['credit']` for
   tanks and healers = {'own', 'credit', 'sources': [{'name', 'kind', 'ability_id', 'effects', 'covered', 'credit', 'loss'}], 'sets': worn sets
   not counted, with the reason}; None for a damage dealer. Both into `FOUGHT_ON_SLOTS` and `ROW_DAMAGE_KEYS` (`src/waiting_hits.py`).
   Jorvuld's Guidance and Serpent's Disdain: "counted in what it lengthens".
9. **Docs**: effects table in `docs/reference/damage-and-mitigation.md` (a test keeps it equal to the module); shared ids, markers and
   newest-copy debuffs in `docs/reference/encounterlog-format.md`; module table and refresh steps in `docs/development.md`; docstrings + `TOPICS`.

## The sum, made fast

The prototype loops over every effect for every row. Instead:

- A copy counts in the log seconds whose middle it covers: `range((s + 499) // 1000, (t - 501) // 1000 + 1)`, as in the survey's
  `verify4/engine/true_engine2.py`.
- Sweep each unit's copies in time order once and intern each distinct set of (effect, caster, source, replaced?) as a state. Walk only
  the seconds with boss damage. Group the damage by (attacker, attacker's state, boss's state).
- Per state work out once: points per part and class (attacker's own / tanks and healers / rest), and the sources that hold an effect
  alone. A boss state needs a version of its own only for an attacker who has a copy in it.
- Per row only the few logarithms of the parts, then add the price per point to the state. Hand the credit out to the sources once per
  state at the end.
- Loss: a source whose effects are only percentages, or only damage taken, needs just the damage dealt under the state; armour and critical
  damage need one more logarithm per row. A source alone on both sides (attacker and boss) is taken away jointly.
- The formula itself: `plain()` in `verify4/engine/engine_like_plain.py`. **It lacks one rule:** a replaced copy counts only where some real
  copy of the effect stands (`credit_src.py` has it: `others & has_sup`). Write that test first.

Inputs: penetration and critical damage as the Pen and crit tab shows them with the default stars (front bar + Piercing 700, + Fighting
Finesse 8 in small groups, + Fated Fortune's average, cap 125 or 155); target armour `pen_crit.target_armour(kind, True)`; Touch of Z'en 4.5
points (median of 145 of the survey's fights; mean 4.4); large group factors for five and more players, small ones for two to four
(`group_size_class`).

## Whose copy, and from what

- Caster: `player_of`, else `pet_ownership`, else `EnemyInfo.owner_player`. A companion's copy goes to nobody (its damage has a row of its
  own). Unknown casters fill up armour and the like but get no credit.
- Source: own id in the table; else the cast's ability; else a marker of the same caster; else the caster's known source of that effect;
  else unnamed.
- Buffs a set gives at all times (`player_rows`' `gives`, only Minor Force today) are the wearer's own for the whole fight. The prototype
  did not do this, so expect a small difference.
- Trial dummy: `TRIAL_DUMMY_DEBUFFS` stand for the whole fight from nobody.

## Found this evening (up to 100 of the 2026 split logs each; the scripts are in this folder)

- **263418 (Ink-Scribe's Verve) and 248789 (Stonehulk Domination) can be ordinary ids** of Major Force and Major Vulnerability: all 11,488
  GAINED lines of the first and all 67 of the second came with the shared id's, on the same target, within 50 ms, and so did all but 61 of the
  first's 11,453 FADED lines and all of the second's (`markers.py`).
- **227600 and 217522 can only name** a Minor Courage copy that stands: 15,110 of 227600's 22,396 GAINED lines come with none.
- **Class passives** (`passive_of.py`): every caster of 61898 and 61882 had Hemorrhage (Nightblade), of 62320 Exploitation (Sorcerer), of
  62800 Illuminate (Templar). All 62 casters of 259761 (Minor Brutality) had the Draconic Power line's passives, all 15 of 61799 the Earthen
  Heart line's. Which passive gives these two is not settled, so keep "Dragonknight passive".
- Ids missing from the survey's `speed/table.json` but seen in the logs: 227004 Shattering Banner, 217699 and 227082 Magical Banner, 183579
  Minor Courage, 186479 Minor Breach, 61882 Minor Savagery, 195242 Major Vulnerability, 186754 Minor Vulnerability, 85362 Major Breach. The
  three weaknesses 142610, 142652 and 142653 (Elemental Catalyst) are missing there too. The caster-less 120015, 120008, 177885, 120013 and
  177886 stay out.

`python handover-576/table_facts.py <the survey's folder>` prints the effects' values and the sources with their shares.

## Next step

Merge main, then test first: the tracker keeps last applied and cast (`tests/unit/test_effect_rules.py`), then the table and its checks,
then `src/credit.py` rule by rule.
