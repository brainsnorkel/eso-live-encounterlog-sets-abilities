# Design

## Context

See [proposal.md](proposal.md) for the motivation and supported encounters. The title is currently selected from the most-damaged hostile, while pull records and history queries separately use the most-damaged boss name. Run grouping uses threshold-filtered boss names. The engine's enemy records retain monster IDs, but persisted history records contain boss names and a stable per-fight key.

## Goals / Non-Goals

**Goals:**

- Resolve a configured encounter from a positively identified member before the damage-share filter is applied.
- Keep a stable encounter identifier, display name, and ordered member aliases separate from the individual pull boss.
- Use encounter identity consistently for fight/run display and historical kill comparisons.
- Preserve existing single-boss behavior, per-unit metrics, and history filters.

**Non-Goals:**

- Add Dreadsail Reef, Halls of Fabrication, Hel Ra Citadel, Ossein Cage, trios, dungeon pairs, or phase/shade normalization in this change.
- Change kill/wipe classification or infer the outcome of an unobserved encounter member.
- Require a history format-version change or reprocess historical files on disk.
- Redesign how multiple bosses' health is displayed.

## Decisions

### Use an explicit, zone-scoped encounter registry

Define the two supported encounters in a small shared registry keyed by zone identity and known monster IDs. Each definition carries a stable encounter key, canonical display name, ordered member IDs, and legacy member-name aliases. Resolve an encounter from the actual fight's identified boss entities before applying the ordinary damage-share threshold; use the result as metadata while leaving the pull's individual `boss`, health, and verdict inputs intact.

Monster IDs provide a stable identity despite spelling or display-name differences. Zone scoping prevents a matching ID from classifying an unrelated encounter. A list of names joined from `pull["bosses"]` is rejected because that list omits members below the threshold and cannot disambiguate chain-pulled bosses.

### Keep encounter identity alongside, not in place of, the pull boss

Carry the encounter key in the pull record and derive its canonical name from the shared registry. An empty key records that the engine could not identify an unambiguous configured encounter; a missing field is reserved for legacy records. Set the fight's display title to the canonical name when an encounter is resolved; otherwise retain the current most-damaged/highest-health fallback. Use encounter membership to suppress a redundant member suffix for kills. For non-kills, retain the pull boss in outcome text when needed to attribute its health percentage. Do not replace the per-unit pull boss with the combined label.

### Group runs by encounter identity, preserving existing boundaries

Teach run membership to compare canonical encounter identities when both pulls resolve to the same configured encounter, falling back to the existing shared-boss comparison otherwise. Apply this to grouping successive attempts, not to the existing cut-fight continuation test: time-gap and per-unit health-drift evidence still determine whether the log split one pull into two. Keep the existing kill boundary. Render a configured run with its canonical name rather than frequency-ranked member names.

### Canonicalize legacy history at query time

Do not rewrite the on-disk `fights.jsonl` rows. New rows of a zone in the registry preserve the engine's optional `encounter_id` field, including the empty value for a deliberate non-match. Rows of other zones omit it, so that a pair listed later still finds them by name. Without it, a chain pull whose extra boss fell below the threshold or a unit with an unknown monster ID could be incorrectly reclassified by its filtered names after a restart. Legacy rows lacking the field resolve by their zone and stored `boss` / `bosses` aliases. Both paths use one in-memory encounter key and the existing fight-key deduplication. Update both index construction/query lookup and comparison callers so current entries and legacy rows use the same encounter identity. Preserve zone ID, difficulty, strict `before_s`, roster/game-version narrowing, and continued-tail exclusions. Use the canonical encounter label in comparison and player-history text.

The registry therefore needs name aliases as well as IDs: the existing serialized records do not contain monster IDs. Unknown or ambiguous legacy records retain their existing boss key rather than being merged by name alone across zones.

### Limit the registry to the two requested encounters

Implement only Lucent Citadel's Count Ryelaz / Zilyesset and Maw of Lorkhaj's Vashai / S'kinrai. Validate the registry's zone identity and member IDs against engine-replayed logs. Other pairs listed as candidates in the issue are intentionally deferred; co-occurrence or equal health alone is not sufficient evidence that units form one encounter.

## Risks / Trade-offs

- [A monster ID is reused or zone identity is wrong] → Scope each mapping by zone and test against replayed logs for both encounters and non-matching zones.
- [A partner is absent from the log] → Resolve identity from the observed configured member only; do not fabricate partner health, damage, or death.
- [Legacy alias lookup merges unrelated kills] → Require matching zone and difficulty, use explicit aliases, and deduplicate by the existing fight key.
- [Combined names are longer] → At 200% text size a narrow sidebar can require the list's existing horizontal scroll, including for the title. Verify that names and row text are not elided and remain fully reachable by scrolling; a two-line row for large text is issue #378, outside this change.
- [Encounter identity leaks into per-unit metrics] → Keep the individual pull boss and health fields unchanged and add tests proving verdict/health attribution is preserved.

## Migration Plan

No persisted data migration is needed. Existing rows are interpreted through the registry without rewriting them; newly written rows carry the optional encounter ID. The current version-1 reader already tolerates unknown fields, so a rollback ignores the new field and still reads each row's unchanged individual boss and metrics.
