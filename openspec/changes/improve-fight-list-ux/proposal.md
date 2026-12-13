# Proposal

## Why

Review navigation and fight-list context are harder to see and understand than the information pane they control: the review banner has no return link, replay links are named after an older view, and fight selection and block context are visually weak. Improving these connected cues makes it easier to know which fight is being read, where it belongs, and how to return to live monitoring.

## What Changes

- Add an accessible **Back to live** link to the review banner while keeping the toolbar action.
- Rename user-facing Positions links to **Replay fight**, with context-specific wording and tooltips that explain where paused playback opens.
- Give fight rows a restrained text hierarchy and clearer kill/wipe distinction without changing their underlying text, search, copy, or screen-reader content.
- Make the current fight visibly distinct in light and dark themes, including when its list loses focus.
- Keep the instance header for the block currently being browsed visible while scrolling, without changing block grouping or existing header activation.

## Capabilities

### New Capabilities

- `fight-list-ux`: Review navigation and the fight list's selected-fight, row-hierarchy, and sticky-context behavior.

### Modified Capabilities

None.

## Impact

- `src/gui/main_window.py`, `src/gui/fight_list.py`, `src/gui/fight_render.py`, `src/gui/death_render.py`, `src/gui/positions_window.py`
- Fight-list, review-mode, positions-link, keyboard, accessibility, theme, and text-scale tests.
- User-guide wording and screenshots that show the review banner or Positions links.
- No engine data, fight-block identity, serialized log format, or dependency changes.
