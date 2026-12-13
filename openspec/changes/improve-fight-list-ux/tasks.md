# Tasks

## 1. Review and replay navigation

- [x] 1.1 Add a keyboard-accessible **Back to live** link to the review banner, safely escape the displayed path, keep it through Hide names refreshes, and restore focus to the fight list; verify mouse, Tab/Enter, Hide names, review exit, Settings replay, and link contrast tests.
- [x] 1.2 Rename fight-header and death-specific Positions links to **Replay fight** and **Replay here**, update paused-moment tooltips/accessibility text and the positions window title, and preserve existing hrefs; verify fight/death links and paused playback tests.
- [x] 1.3 Update guide wording and review/replay screenshots; verify the documented labels match native Windows captures.

## 2. Fight-row hierarchy and selection

- [x] 2.1 Extend the fight-list delegate with shared single-line segment geometry for boss, outcome, figures, date/time, and issue-mark hit testing while preserving item text; verify long names, narrow/horizontally scrolled lists, `(i)` hover, search, copy, and accessibility tests.
- [x] 2.2 Show the date in single-day block headers and a date range plus per-row dates for multi-day blocks; verify same-day, midnight, multi-day, and malformed timestamp cases without changing block grouping.
- [x] 2.3 Paint a persistent, non-color selected-row indicator and separate keyboard focus cue for light/dark palettes; verify drawn contrast against base and banded backgrounds and selected/unselected rows at 100%, 150%, and 200% text.
- [x] 2.4 Update guide examples and capture native Windows light/dark fight-list screenshots; verify the screenshot runner uses the installed Windows style and the changes do not restyle unrelated lists.

## 3. Sticky block context

- [x] 3.1 Pin the current topmost fight's instance header in the viewport, with push-off by the next header and bounded batched refresh; verify scroll, resize, row insert/remove, art changes, and long-review loading tests.
- [x] 3.2 Route pinned-header clicks through existing Instance behavior and prevent covered rows from receiving pointer events/tooltips; verify click, drag, double-click, hover, `(i)` shielding, and horizontal-scroll tests.
- [x] 3.3 Keep the visual header from adding keyboard/accessibility duplicates and ensure keyboard-selected fights remain visible; verify screen-reader descriptions, Tab order, arrow navigation, and enlarged-text tests.
- [x] 3.4 Update the guide's sticky-context example and native screenshot; verify the pinned header, selected fight, and the next block's push-off are visible.

## 4. Integration verification

- [x] 4.1 Run the focused review, fight-list, positions, accessibility, palette, text-size, and screenshot tests together; resolve regressions while preserving existing live-follow, block, and replay semantics.
- [x] 4.2 Run the full applicable test suite and inspect the final diff to confirm only this change's source, tests, documentation, screenshots, and OpenSpec artifacts are included.
