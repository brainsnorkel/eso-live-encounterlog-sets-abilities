# Design

## Context

#401 (merge 0d1ce57d) added the bar in one go: a column, a scale for each block, the painting, a hover line, tests, docs and pictures. Of the four text files it changed for the bar, three still take its patch in reverse without a conflict on c195cfa8: `fight_columns.py`, `test_fight_columns_gui.py` and `user-guide.md`. `fight_list.py` conflicts in one place, the end of the row's hover, where d55d10a6 (#390) has since made names from a log show as written.

## Goals / Non-Goals

**Goals:**

- Leave no code behind that only the bar used.
- Leave the rest of the list as it is on `main`.

**Non-Goals:**

- A setting to show the bar.
- Another mark for strong and weak pulls.
- Any change to the other columns, or to the bars in other windows.

## Decisions

**Remove it, with no setting.** A hidden option would keep the scale, its floor, the tests and the slot's width rules alive for something nobody has asked to keep. The code stays in git at 0d1ce57d.

**Take out #401's patch file by file, not with `git revert`.** Reverse it on the four files above and settle the one conflict by hand, keeping #390's line. A whole revert would also bring back the old pictures and undo the part of `capture_screenshots.py` that keeps the player icons of an addon on this PC out of the docs pictures.

**Drop `_refresh_block` altogether.** Without a scale it would only call `_refresh_runs`, so its callers go back to calling that.

**Keep the 90 px floor for the name.** 0.59.0 had the same floor without the bar. With it every column fits from 343 px: the 387 px of now, less the bar's 38 and its 6 px gap.

**Keep the record of the bar short.** The design note in `fight_columns.py` gets two sentences: which releases had a bar, and that it was removed because it took the length's room in the default window. The measurements behind its scale go with it, and stay in #375 and #401.

**Keep the made-up DPS figures in the capture script.** They were spread out for the bars but do no harm, so only the comment that mentions bars changes.

## Risks / Trade-offs

- [#390's fix to names in hovers is lost in the conflict] → Its own tests run before and after, and the line is checked in the diff.
- [A test that #401 improved along the way goes with the bar's] → Each removed test is read; one that covers something that stays is kept, without the bar.
- [The retaken pictures show players' names] → The recipe hides names, and each picture is looked at before it is committed.
- [Someone liked the bar] → The changelog entry says that it is gone and why.
