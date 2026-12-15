# Proposal

## Why

Since 0.60.0 each boss pull in the fight list has had a grey bar to the right of its DPS (#401, step 2 of #375). The maintainer has used it and finds it a waste of screen space (#459). It takes 44 px of a list that is 360 px wide in the default window, and the length had to leave that window to make room for it.

## What Changes

- **Removed**: the bar beside a boss pull's DPS, its slot, and the `Bar:` line in the DPS hover.
- The DPS figure is the last column again, on boss and trash rows alike.
- The length is back in the default window's list, and a boss's name has about 107 px there instead of 96 px.
- In a narrow list only the length gives way, as in 0.59.0.
- The user guide and its pictures show the list without the bar.

The other columns from #375 stay: the time, the name, the result, the `ⓘ`, the deaths, the length and the DPS.

## Capabilities

### New Capabilities

- `fight-list-columns`: which columns a fight row has, what gives way in a narrow list, and what the DPS hover says. No main spec covers the columns yet.

### Modified Capabilities

None.

## Impact

- Code: `src/gui/fight_columns.py` and `src/gui/fight_list.py`.
- Tests: `tests/unit/test_fight_columns_gui.py`.
- Docs: "Fight history" in `docs/user-guide.md`, 14 pictures in `docs/screencaps/`, a comment in `scripts/capture_screenshots.py`, and a changelog fragment under "Removed".
- No engine module, data table, setting, stored file or dependency changes, so the replay check is not needed.
