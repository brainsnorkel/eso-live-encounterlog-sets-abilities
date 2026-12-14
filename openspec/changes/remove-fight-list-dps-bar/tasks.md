# Tasks

## 1. The bar out of the list

- [x] 1.1 In `tests/unit/test_fight_columns_gui.py`, write the tests for the spec first: the DPS is the last column on boss and trash rows, the length shows as soon as there is room for it alone, only the length gives way, and the DPS hover has no `Bar:` line. Verify that each fails on the code as it is, for that reason.
- [x] 1.2 Take the bar out of `src/gui/fight_columns.py`: `bar` in `COLUMNS`, `GIVES_WAY`, `BAR_PX`, `BAR_HEIGHT`, `BAR_FLOOR_S`, `Cells.pull_dps`, `Scale`, `_sets_scale`, `bar_scale`, `dps_share` and the `scale` of `dps_hover`. Verify that 1.1's tests of the widths and the hover pass.
- [x] 1.3 Take it out of `src/gui/fight_list.py`: `bar_layout`, its painting, `_block_scales`, `_refresh_block`, `bar_scale`, `bar` and the bar's part of the hover, keeping #390's change to names in hovers. Verify that `git diff 0d1ce57d^1 -- src/gui/fight_list.py` shows #390's change and nothing else.
- [x] 1.4 Remove the bar's tests, after reading each for something worth keeping. Verify that the tests of the fight list, the columns and #390 pass, that `python -m ruff check` is clean on the touched files, and that a search of `src` finds none of the names in 1.2 and 1.3.
- [x] 1.5 Correct the design notes in both modules: seven columns, the widths, and two sentences on the bar that was there. Verify the widths by measuring them in the Windows 11 look, not from older notes.

## 2. Docs

- [x] 2.1 Take the bar out of "Fight history" in `docs/user-guide.md`: the columns, the hover, the bar's paragraph, the caption and the narrow list. Verify that a search of the guide, `README.md` and `site/` finds no mention of it.
- [x] 2.2 Retake the 14 pictures that #401 retook, with `scripts/capture_screenshots.py`, and correct its comment that mentions bars. Verify by looking at each one: no bar, no player's name or icon.
- [x] 2.3 Add `changelog.d/459-fight-list-no-bar.md` under "### Removed". Verify with the changelog tests.

## 3. Whole-change checks

- [x] 3.1 Run the whole suite once in one process, `python -m pytest`. Verify that nothing fails.
- [x] 3.2 Open the app on a scratch copy of the settings with a log played in live. Verify in pictures of the window, and for a review and the dark theme in the guide's, that no row has a bar, that the length shows in the default window, and that a new best pull changes no other fight's row.
