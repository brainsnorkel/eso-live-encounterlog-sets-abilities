# Design

## Context

See `proposal.md` for motivation and `specs/fight-list-ux/spec.md` for user-visible requirements.

The fight list is a `QListWidget` of inert block headers and result rows plus selectable fight rows. `HeaderDelegate` currently paints art-bearing headers; fight rows are painted by the native style, and `issues_mark_rect` computes the `(i)` tooltip target from the style's text rectangle. On installed Windows, the native Windows 11 style gives selected rows a pale fill and a narrow accent bar, both weaker than the block band. The offscreen screenshot runner uses Fusion, whose row density and selection appearance differ materially from the installed application.

Review mode currently adds a non-interactive `QLabel` banner and a toolbar action. Positions links share their hrefs across several rendered views, and the positions window title is **Positions**. Text in `QListWidgetItem` is also consumed by copy, search, tooltips, and accessibility; visual presentation must not rewrite this model string.

## Goals / Non-Goals

**Goals:**

- Implement the five connected review-navigation and fight-list UX issues with consistent, testable behavior.
- Keep existing block identity, live-follow semantics, replay moments, item text, and instance-opening behavior.
- Validate the result against the native Windows style, both themes, keyboard/accessibility behavior, and scaled text.

**Non-Goals:**

- Change engine parsing, encounter grouping, stored data, or fight summary/copy formats.
- Change which fight is selected when entering or leaving review mode, or begin replay automatically.
- Restyle unrelated lists or make the default fight rows multi-line.
- Add instance art or change the Instance page's content.

## Decisions

### Keep the fight-row layout compact and draw visual segments in one delegate

Extend the existing list delegate to paint fight rows as single-line segments, using the style's text rectangle and row state. Keep each item's original summary text unchanged. A shared layout function will determine the start and width of each visible segment and the `(i)` mark; painting and tooltip hit-testing will use the same geometry. The boss name is emphasized, supporting figures are muted, and explicit outcome words remain readable. Preserve the existing style for rows without a custom presentation.

Alternatives considered:

- Rich-text item strings would change search/copy/accessibility behavior and risk markup injection.
- Two-line rows would reduce horizontal scrolling but materially reduce the number of visible fights and are not the chosen default.
- Parsing the summary back into fields would make presentation fragile as the summary evolves.

Keep the date in the block header for same-day blocks and show `HH:MM:SS` in each fight row. For blocks spanning dates, use a start-to-end date range in the header and include a short date plus time on each row. This avoids duplicate dates in normal sessions while making cross-midnight blocks unambiguous without splitting blocks.

### Paint selection independently from the native style

The delegate will paint a theme-aware selected-row tint plus an accent marker and outline, with the selected state retained when the list is not focused. Ensure normal-contrast text remains on the selection surface and the marker/outline contrasts with both base and banded block backgrounds. Keep a separate native or custom keyboard-focus cue. Use palette-derived colors where possible, and pin the effective colors/contrast with tests for both themes.

Alternatives considered:

- The Windows 11 default fill and 3 px bar are too weak against the alternating band.
- A solid accent fill creates a larger color surface and can disrupt the row's text hierarchy.
- Bold text alone is ambiguous with the boss-name hierarchy and gives no reliable row boundary.

### Keep the sticky header as a single visual representation of an existing row

Use an overlay painted within the list viewport rather than adding a second model row or inserting widgets per fight. Derive the active header from the block owning the topmost visible row, since a run's result and score banner are rows of the block too; hide the overlay while that ordinary header is wholly visible, and let the next header push it away. Reuse existing header text, block identity, art rendering, and click-to-Instance behavior. The overlay intercepts pointer input over its extent so covered rows cannot receive clicks or tooltips.

The overlay must not create another accessible object or tab stop. Continue to let normal fight rows own keyboard selection; if scrolling a keyboard-selected row behind the overlay would obscure it, adjust the viewport/scroll position so that row remains visible. Recompute after scroll, viewport resize, font or palette changes, row insertion/removal, and art changes. Batch updates so loading a long review does not recompute the pinned header for each inserted row.

Alternatives considered:

- A second pinned model row duplicates accessibility and row selection semantics.
- A child header widget is easier to click but introduces extra focus/accessibility and lifecycle behavior.
- Leaving the header to scroll preserves the current implementation but fails the context requirement.

### Make review-banner navigation a real keyboard-accessible link

Render the banner as rich text containing the escaped displayed path and an internal **Back to live** link. Enable keyboard link interaction, connect only that internal URL to the existing review-exit path, and place the banner in the focus order between the fight list and the tab bar. Keep the toolbar action as an equivalent route. When the link is used, restore focus to the fight list. Rebuild the link whenever Hide names refreshes the banner.

The banner currently has a dark background even in the light theme, where the normal blue link color is too low-contrast. Select a link color that meets the text contrast requirement on the banner background in both themes; do not assume the fight-pane link palette is suitable.

### Rename user-facing replay text without changing link identity or playback

Keep the existing internal hrefs and routes. Use **Replay fight** for the fight-header link, **Replay here** for death-specific links, and **Fight replay** for the window title. Update hover/accessibility descriptions to say that playback opens paused and identify its target moment. Preserve the Positions section's existing documentation anchor when updating the displayed heading.

### Update user documentation and native screenshots

Update the guide's wording and screenshots for the banner, fight rows, selection, and replay names. Capture the fight list's own pictures with the real Windows 11 Qt style while suppressing display via `Qt.WA_DontShowOnScreen`; offscreen Fusion captures are not representative of it, and the Windows 11 style forced on the offscreen platform draws blank tabs and washed-out text. The whole-window pictures stay in the offscreen style of the rest of the guide until issue #252 is decided. Include light and dark examples and at least one multi-date block. Do not overwrite or incorporate unrelated screenshot changes.

## Risks / Trade-offs

- [Custom drawing can diverge from platform-native row behavior] → Keep geometry tied to Qt style metrics; test native Windows light/dark, focus, selection, scaled text, horizontal scrolling, and the `(i)` hover target.
- [A sticky overlay can mask selected rows or tooltips] → Intercept pointer events, keep keyboard selection visible, and test push-off, resize, scrolling, clicks, double-clicks, and hover.
- [Selection contrast may vary by platform palette] → Derive colors from the active palette and test actual drawn colors against base and band backgrounds, not only configured color constants.
- [Replay link renaming can break externalized help, tests, or accessibility text] → Preserve hrefs, search every user-visible reference, and update the guide and focused tests together.
- [A multi-date block may have a long date range] → Use a compact range in the header and short dates only on rows when the block actually spans calendar dates.

## Migration Plan

No persisted data or migration is required. Roll back by reverting the UI, test, and guide changes; encounter data and internal replay hrefs remain compatible.

## Open Questions

None. The compact single-line layout, accent-plus-outline selection, contextual replay wording, and sticky-header inclusion follow the user-approved recommendation to implement.
