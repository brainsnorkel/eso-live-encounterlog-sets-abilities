# Tasks

## 1. Encounter Identity

- [x] 1.1 Add a zone-scoped registry for Lucent Citadel's Count Ryelaz / Zilyesset and Maw of Lorkhaj's Vashai / S'kinrai using verified monster IDs, fixed display order, and legacy name aliases; verify each mapping against engine-replayed logs and add unit tests for wrong-zone and unknown-ID fallback.
- [x] 1.2 Resolve encounter identity from identified boss entities before damage-share filtering and carry the encounter key alongside the unchanged per-unit pull boss; verify a single observed member, an under-threshold partner, and unchanged per-unit health/death inputs with focused tests.

## 2. Fight and Run Naming

- [x] 2.1 Use the canonical encounter name for configured fight titles and update outcome text so kills do not repeat a member name while wipes keep health attributed to the actual pull boss; verify both member orderings, equal-damage ties, kill text, and wipe attribution in unit tests.
- [x] 2.2 Group successive pulls by configured encounter identity and use its canonical name in run summaries and Copy session recaps without changing kill boundaries or cut-fight continuation rules; verify alternating single-member lists form one run, kills end runs, and continuation behavior remains covered by tests.
- [x] 2.3 Verify all fight-title consumers use the stable display name and configured run labels remain fully readable through the existing horizontal scroll at 200% text size; add or update targeted GUI/rendering tests for the affected titles and summaries.

## 3. Historical Comparisons

- [x] 3.1 Preserve new pulls' explicit encounter identity (including non-matches) in an optional history field, query legacy rows by zone-scoped member aliases, deduplicate by existing fight key, and use the canonical label in comparison and player-history text; verify reloads, combined history, before-time, zone, difficulty, roster/game-version, and continued-tail filters.
- [x] 3.2 Verify a synthetic later-dated Lucent veteran pull sees all 41 eligible legacy kills once, while older pulls exclude themselves and future kills; run the focused fight-index and comparison tests.

## 4. Integration Verification

- [x] 4.1 Run the focused pull-outcome, fight-index, recap, and affected GUI tests, then run `openspec validate two-boss-encounter-names --strict`; resolve any regressions and confirm existing single-boss titles and metrics remain unchanged.
