# Proposal

## Why

Two-boss fights are titled after whichever boss happened to receive the most damage, so the same encounter changes name between pulls and kills can display a different boss in the verdict, run summary, or historical comparison. Give the first encounter in Lucent Citadel and the second in Maw of Lorkhaj stable, recognizable names based on both bosses, without changing per-boss combat measurements.

## What Changes

- Identify these encounters by their known boss monster IDs, scoped to their zone, independently of whether both bosses meet the current damage-share threshold:
  - Lucent Citadel: **Count Ryelaz and Zilyesset**.
  - Maw of Lorkhaj: **Vashai and S'kinrai**.
- Use a stable encounter identity and member order for fight titles and pull/run summaries. Retain the existing fallback for encounters not explicitly listed.
- Keep the damaged boss as the pull's individual boss for health, damage, and verdict calculations; avoid redundant member names beside the combined title while retaining per-boss attribution where needed.
- Group pulls into the same run by known encounter identity, including when only one member appears in the threshold-filtered boss list.
- Merge matching legacy kill-history records for these encounters without double-counting or weakening zone, difficulty, time, or continued-fight filters.
- Add focused tests for identity resolution, stable titles, run grouping, verdict text, and historical comparisons.

## Capabilities

### New Capabilities

- `encounter-naming`: Stable display and history identity for explicitly configured multi-boss encounters.

### Modified Capabilities

None. The repository currently has no existing OpenSpec capability specs.

## Impact

- Affected Python modules: `src/esolog_tail.py`, `src/pull_outcome.py`, `src/fight_index.py`, and the GUI/session recap consumers of fight and run names.
- Affected tests: unit coverage for pull naming/runs, fight history comparisons, and any affected rendered summaries.
- No new dependencies or encounter-log format changes. New fight-history rows carry an optional encounter ID; older rows remain readable and are grouped through their stored boss names without rewriting the file.
