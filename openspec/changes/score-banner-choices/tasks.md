# Choose a Score Banner: Implementation Plan

> **Status:** built on 2026-12-13. Where the build departed from the plan, the code and its docstrings are right:
>
> - The pictures go straight into the run's folder and `choices.json` is written last. The plan's temporary folder and rename are gone: Windows refuses to rename a folder while another program has a file in it open (Task 3).
> - A title counts only in capitals, and a score two digits short only when the rest is unbroken (Task 2).
> - A recognition that dies during the burst keeps the pictures it had read (Task 4).
> - *Decide later* is the window's default button (Task 5).

**Goal:** After a capture that confirms no banner, keep up to four pictures for seven days and let the user choose one, with the reason each was not confirmed.

**Architecture:** A new Qt-free module, `src/banner_choices.py`, says what of the run a grab read, ranks and crops the grabs, and keeps them on disk. The burst (`gui/banner_burst.py`) feeds it each unconfirmed grab and stores its picks when time runs out. The main window finds a run's stored pictures as it finds its saved banner, shows a link, and opens a small dialog.

**Tech Stack:** Python 3.11+ (CI) / 3.13 (local), PySide6-Essentials >= 6.12.1, pytest with unittest classes.

**Spec:** [proposal.md](proposal.md)

## Global Constraints

- Work in `.claude/worktrees/banner-candidates`, branch `banner-candidates`, from main at bda3759.
- Nothing under `src/` outside `src/gui/` imports Qt.
- At most 4 pictures, at least 2.5 s apart, kept 7 days.
- Only text read wholly in the game's own window is used or shown (`read_in(...) == IN_GAME`).
- Never quote `banner.log` or use Chris's screenshots in tests, docs or a PR: they hold other players' names. Tests use made-up lines.
- Never write to his real config folder, logs, splits or banner folder. Run the app only with `WIN_PD_OVERRIDE_LOCAL_APPDATA` set to a scratch folder.
- The design explanation goes in docstrings. Do not touch `docs/design.md` or `CHANGELOG.md`.
- Files are CRLF on disk: use the Edit tool, not `sed -i`.

## Review Focus

1. **The banner folder cannot be written** (OneDrive paused, a drive gone): choosing says so, and the pictures stay. Task 6.
2. **A run with no vitality left**, whose bonus is `0` and revives `0/36`: a lone `0` somewhere on screen is no sign of a banner. Task 2.
3. **The pictures are gone when the link is clicked** (expired, or deleted by hand): a status-bar line, the link goes away, no crash. Task 6.
4. **The same run in the live list and in a review**: choosing in one gives both the banner. Task 6.
5. **A half-written or damaged folder** (the app killed while saving, a full disk): ignored, and cleared away in time. Task 3.

---

### Task 1: Twenty-four vitality in the Craglorn trials

**Files:**
- Modify: `src/trial_result.py` (`VITALITY_MAX` and the docstring's bullet on the maximum), `docs/user-guide.md:65`
- Create: `changelog.d/craglorn-vitality.md`
- Test: `tests/unit/test_trial_result.py`

**Interfaces:**
- Produces: `from_end_trial(...)['vitality_max'] == 24` for raid ids 1, 2 and 3.

- [x] **Step 1: Change the test.** In `test_the_maximum_by_id`: `expected = {1: 24, 2: 24, 3: 24, 4: 24, 5: 36, 6: 15, 11: 24, 14: 15, 12: 36, 19: 36}`. Add:

```python
    def test_a_craglorn_trial_is_out_of_24(self):
        result = from_end_trial(['1', '817000', 'T', '116058', '22000'], 'Hel Ra Citadel', 'VETERAN')
        self.assertEqual(result_text(result), '✓ Hel Ra Citadel vet · Vitality 22/24 · 116,058 · 13:37')
```

- [x] **Step 2: Run** `python -m pytest tests/unit/test_trial_result.py -q`. Expected: both fail, 36 against 24.
- [x] **Step 3: Set ids 1, 2 and 3 to 24.** The docstring says what it rests on: the game's banner reads 22/24, 13/24 and 0/24 in Hel Ra, 15/24 in Aetherian Archive, 0/24 in Sanctum Ophidia; twelve logged runs of the first two had 23 left at most. Correct its sentence on Sanctum Ophidia. The guide: "Vitality is out of 36 in a trial, 24 in Hel Ra Citadel, Aetherian Archive, Sanctum Ophidia, Dragonstar Arena and Blackrose Prison, and 15 in …".
- [x] **Step 4: Changelog fragment**, under `### Fixed`: the three trials' result lines now read out of 24, as the game's banner does.
- [x] **Step 5: Run** the same command. Expected: PASS.

### Task 2: What a grab read, which to offer, and the crop

**Files:**
- Create: `src/banner_choices.py`
- Modify: `src/banner_capture.py`: rename `_row_indices` to `row_indices` and `_number_tokens` to `number_tokens` and export both; add `vitality_max: int | None = None` to `BannerTarget`, filled by `from_result`
- Test: `tests/unit/test_banner_choices.py`

**Interfaces:**
- Consumes: `banner_capture.OcrLine`, `BannerTarget`, `row_indices`, `number_tokens`, `title_lines`, `crop_rect`, `ROW_OVER_TITLE`, `PAD_SIDE`, `PAD_VERTICAL`, `REACH_SLACK`.
- Produces:

```python
READ, PARTLY, UNREAD = "read", "partly", "unread"
CHOICES_MAX = 4
CHOICE_GAP_S = 2.5
TITLE_LIKE = 0.7      # share of the trial name's letters
HALF_WIDTH = 20.0     # row heights, each side of the centre line
TITLE_ABOVE = 3.6     # row heights, from the row's top up to the title's
ROW_BELOW = 3.5       # title heights, from the title's top to under the row

@dataclass(frozen=True)
class Fact:
    name: str         # "Title", "Score", "Time", "Vitality bonus", "Revives", in that order
    expected: str     # as the banner writes it: "116058", "13:37", "22000", "22/24"
    read: str         # what was read, "" when nothing was
    state: str        # READ, PARTLY or UNREAD

@dataclass(frozen=True)
class Reading:
    facts: tuple[Fact, ...]   # bonus left out when the vitality is unknown, revives when it or its maximum is
    anchor: int               # index in the lines given: the strongest stats-row line, else the title
    on_row: bool              # False when the title alone was read
    row_height: float         # the shortest row line with a sign; two thirds of the title's height without one
    weight: int               # the points of the proposal's table

def title_share(text: str, name: str) -> float
def read_banner(lines: Sequence[OcrLine], target: BannerTarget, centre_x: int) -> Reading | None
def pick(offers: Sequence, limit: int = CHOICES_MAX, gap_s: float = CHOICE_GAP_S) -> list  # each has .at_s and .reading
def choice_band(lines: Sequence[OcrLine], reading: Reading, width: int, height: int, centre_x: int) -> tuple[int, int, int, int]
def verdict(facts: Sequence[Fact]) -> str
def fact_text(fact: Fact) -> str
```

How `read_banner` goes about it, where the signatures leave a choice:
- A row line counts only when it lies within `HALF_WIDTH` of its own heights, and `REACH_SLACK` more, of the centre line. A title line must cross the centre line.
- Take the timers (`\d{1,2}:\d{2}(:\d{2})?`) and the `a/b` counts out of a line before looking for the score and the bonus in it, so `0/36` gives no `0` and no `36`.
- A score is near when the edit distance is 1 or 2 and the token has at least 3 digits and at least the score's length less 2.
- A bonus is near only at the same length with one digit wrong. Revives are near when `a/b` is one edit from the expected text, time when the token is.
- The facts come from the lines on the anchor's row; the title fact from a line across the centre above the row, or from the title itself.
- `title_share` compares letters only (`str.isalpha`, casefolded) and sums `difflib` matching blocks of three or more over the name's length, so clients in other languages work.

- [x] **Step 1: Write the failing tests** on a 2304x972 region, centre 1152. Boxes measured on real banners, texts made up:

```python
TITLE = OcrLine("COMPLÜED: I-14RA CITADEL", 833, 533, 626, 47)
LEFT = OcrLine("Final Score 11605", 664, 624, 258, 26)
RIGHT = OcrLine("22/24", 1575, 621, 79, 26)
FRAME = OcrLine("769", 1655, 636, 28, 15)      # a group frame's number on the same row
```

  with the target Hel Ra Citadel, veteran, score 116058, 13:37, vitality 22 of 24.
  - `test_a_score_one_digit_short`: `read_banner([TITLE, LEFT, RIGHT], …)` has states Title READ, Score PARTLY with read `"11605"`, Time UNREAD, Vitality bonus UNREAD, Revives READ; `weight == 9` (2 + 4 + 2 + 1); `on_row`; `row_height == 26`.
  - `test_no_sign_of_the_banner_gives_none`: `None` for `[FRAME]`, for `"100"`, for `"+15000 POINTS REWARDED"`, for `"1/10"`, for `"The Warrior: 22"`, each on a centred line.
  - `test_a_bonus_of_nothing_is_no_sign` (Review Focus 2): target vitality 0 of 36. A centred `"0"` alone gives `None`. `"Vitality Bonus 0 0/35"` gives Vitality bonus READ, Revives PARTLY `"0/35"`, and `weight == 2` (the words 1, the near revives 1).
  - `test_near_misses_show_but_do_not_count_alone`: `"0/35"` alone and `"3:37"` alone give `None`.
  - `test_a_time_with_its_first_digit_lost`: target time 32:59, line `"2:59 Vitality Bonus 0"`: Time PARTLY, read `"2:59"`.
  - `test_the_title_alone`: `not on_row`, `weight == 2`, `row_height` = 47 * 2 / 3.
  - `test_title_share`: at least 0.7 for `"COMPLETED: HEL RKCITÄDEL"` and for TITLE's text against `"Hel Ra Citadel"`; under 0.7 for `"The Warrior"`; 1.0 for `"ЗАВЕРШЕНО: СОЛНЕЧНЫЙ ШПИЛЬ"` against `"Солнечный Шпиль"`.
  - `test_a_row_line_far_from_the_centre_is_not_the_banners`: LEFT moved to x 20 gives `None`.
  - `test_pick_takes_the_best_from_different_moments`: offers at 4.5 (6), 5.5 (2), 6.5 (9), 7.5 (6), 22.0 (2) give 6.5, 22.0; with 3.4 (1) added, 6.5, 22.0, 3.4; ten equal offers 3 s apart give the last four.
  - `test_the_band_holds_the_whole_banner`, one subtest each for `[TITLE, LEFT, RIGHT]`, `[LEFT]`, `[RIGHT]`, `[RIGHT, FRAME]` and `[TITLE]`: the band holds x 664 to 1654 and y 539 to 650, is at most 1,400 wide, and lies in the region.
  - `test_the_verdict`: `"Not confirmed: the score was read as 11605, not 116058"` and `"Not confirmed: the score could not be read"`.
  - `test_fact_text`: `"read 11605, expected 116058"`, `"not read, expected 13:37"`, `"22/24"`.
- [x] **Step 2: Run** `python -m pytest tests/unit/test_banner_choices.py -q`. Expected: FAIL, no module `banner_choices`.
- [x] **Step 3: Write the module**, its docstring opening with `Design: Choosing a banner.` and giving the rules, the points and the measurements of the proposal. `choice_band` starts from `crop_rect(…, padded=False)`, widens each side to `HALF_WIDTH * row_height`, goes up by `TITLE_ABOVE * row_height` when no title line was read, and pads as `crop_rect` does. For a title alone the half width is the larger of `ROW_OVER_TITLE` times the title's reach and `HALF_WIDTH * row_height`, and the bottom is `ROW_BELOW` title heights under its top.
- [x] **Step 4: Run** `python -m pytest tests/unit/test_banner_choices.py tests/unit/test_banner_capture.py -q`. Expected: PASS.

### Task 3: Keeping the pictures for seven days

**Files:**
- Modify: `src/banner_choices.py`
- Test: `tests/unit/test_banner_choices.py`

**Interfaces:**
- Consumes: `Fact`; `BannerTarget.file_name`, whose stem names the run's folder, as `existing_banner` finds a banner by its name.
- Produces:

```python
CHOICE_DAYS = 7

@dataclass(frozen=True)
class Picture:
    path: Path
    at_s: float
    facts: tuple[Fact, ...]

@dataclass(frozen=True)
class Choices:
    folder: Path
    pictures: tuple[Picture, ...]   # best first

def store(root: Path, target: BannerTarget,
          pictures: Sequence[tuple[float, tuple[Fact, ...], Callable[[Path], bool]]],
          now: float | None = None) -> Choices | None   # the callable writes the PNG at the path it is given
def find(root: Path, target: BannerTarget, now: float | None = None) -> Choices | None
def discard(choices: Choices) -> bool
def expire(root: Path, now: float | None = None) -> int   # folders removed
```

`choices.json` holds `version` 1, `kept_at` (epoch) and `pictures`: `file`, `at_s`, `facts`. `store` fills a folder named `.<stem>.tmp` and renames it into place, replacing an older one, so a folder without the dot is complete.

- [x] **Step 1: Write the failing tests** in a temporary folder:
  - `test_stored_pictures_are_found_again`: two pictures stored; `find` gives the same facts and times in the same order; the folder is named `Hel Ra Citadel Veteran 116058 …`.
  - `test_another_runs_pictures_are_not_found`: a target with another score gives `None`.
  - `test_seven_days`: found at 6.9 days, `None` at 7.1; `expire` returns 0, then 1, and the folder is gone.
  - `test_a_damaged_folder_is_ignored_and_cleared` (Review Focus 5): no `choices.json`, half a JSON file, a JSON naming `..\\..\\x.png`, every PNG gone: `find` gives `None` without raising, and `expire` removes the folder once its own modification time is over seven days old. A `.x.tmp` folder goes at the next `expire`, whatever its age.
  - `test_a_picture_that_cannot_be_written`: one callable of two returns False: the other is kept. All return False, or raise `OSError`: `None`, and no folder is left.
  - `test_a_root_that_does_not_exist`: `find` gives `None`, `expire` 0.
- [x] **Step 2: Run** `python -m pytest tests/unit/test_banner_choices.py -q`. Expected: the new tests fail.
- [x] **Step 3: Implement.** A picture's `file` is accepted only when it is a bare name. Age is the absolute difference from `kept_at`, so a clock set back does not keep a folder for ever.
- [x] **Step 4: Run** the same command. Expected: PASS.

### Task 4: The burst offers its best grabs

**Files:**
- Modify: `src/gui/banner_burst.py`, `src/banner_capture.py` (`burst_log_text`)
- Test: `tests/unit/test_banner_capture.py` (`BurstDryRunTests`, `BannerLogTests`)

**Interfaces:**
- Consumes: Tasks 2 and 3.
- Produces: `BannerBurst(target, folder, parent=None, log_path=None, choices_root: Path | None = None)`; `BannerBurst.choices: Choices | None`, set before `finished` is sent; `burst_log_text(…, offered: Sequence[int] = ())`. `finished` keeps its signature, with path `None` after a miss.

In `_Worker._ask`, when nothing verified: take the lines whose `logged(index)` is `IN_GAME`, call `read_banner`, and for a reading work out the band on the screen, `covered_parts` and `clear_part`, as the verified branch does. A cover that holds the anchor's middle means no offer. `_judge`'s second look at the windows must still hold, so an unsteady grab offers nothing. The worker keeps `_Offer(path, at_s, reading, rect, record)` objects and calls `pick` just before `exhausted`.

- [x] **Step 1: Write the failing tests** with the existing fake monitors and recognition:
  - `test_a_miss_keeps_the_best_grabs_to_choose_from`: rounds that read all but the score's last digit; path `None`; `burst.choices` has the pictures; the message is `Score banner: not confirmed in N grabs; 2 pictures to choose from under the run's result, for 7 days` (`1 picture` for one); the banner folder is not made; the log's offered grabs end `no match, offered to choose from`. The fake clock runs at 5 ms a round, so patch `banner_choices.CHOICE_GAP_S` to 0.001. A default argument is fixed when the function is made, so the worker passes `gap_s=banner_choices.CHOICE_GAP_S` itself.
  - `test_nothing_of_the_banner_offers_nothing`: today's message and `nothing kept`, `choices is None`, no folder.
  - `test_a_confirmed_banner_offers_nothing`: near misses, then a match: saved as today, `choices is None`.
  - `test_another_programs_text_is_never_offered`: the near score lies under another window: `choices is None`.
  - `test_a_window_over_part_of_the_banner_is_cut_out_of_the_offer`: the picture's size is the clear part's.
  - `test_an_unsteady_grab_is_not_offered`.
  - `test_without_a_folder_for_choices_a_miss_is_as_before`: `choices_root=None`.
  - In `BannerLogTests`: the block with `offered=(1,)`.
- [x] **Step 2: Run** `python -m pytest tests/unit/test_banner_capture.py -q`. Expected: the new tests fail, the old ones pass.
- [x] **Step 3: Implement.** `_on_exhausted` crops and stores on the UI thread, as `_on_verified` does. If storing fails the message is today's with `; the pictures could not be kept to choose from`. Put right the two docstrings that say nothing unconfirmed is ever kept. The old tests that count the points asked about may need their counts raised; none may be loosened.
- [x] **Step 4: Run** the same command. Expected: PASS.

### Task 5: The window to choose in

**Files:**
- Create: `src/gui/banner_choice_dialog.py`
- Test: `tests/unit/test_banner_choice_dialog.py`

**Interfaces:**
- Consumes: `Choices`, `Picture`, `fact_text`, `verdict`.
- Produces: `BannerChoiceDialog(title: str, choices: Choices, names_hidden: bool, parent=None)`; after `exec()`, `.picked: Picture | None` and `.none_of_these: bool`, both unset for Decide later, Escape or the close button. The dialog touches no files.

Each picture sits in a scroll area, scaled down to fit and never up, with `7.5 s after the run ended`, the verdict, and a row per fact: `✓` for READ, `✗` otherwise, the fact's name, `fact_text`. The mark is never the only sign, since the text says *not read* or *expected*. With `names_hidden` a line at the top says `Hide names does not cover names inside these pictures.`

- [x] **Step 1: Write the failing tests:** two pictures make two *Use this one* buttons with the accessible names `Use the picture from 7.5 s` and `Use the picture from 18.4 s`; clicking the second sets `picked` and accepts; *None of these* sets `none_of_these`; Escape sets neither; Enter on a dialog just opened deletes and picks nothing (no button is the default); every fact's text is in the window; the line on names shows only with `names_hidden`; a PNG that cannot be read says `The picture could not be read` with its button off.
- [x] **Step 2: Run** `python -m pytest tests/unit/test_banner_choice_dialog.py -q`. Expected: FAIL, no module.
- [x] **Step 3: Implement**, sizes through `gui.text_size` as the other dialogs do.
- [x] **Step 4: Run** the same command. Expected: PASS.
- [x] **Step 5: Look at it.** Render the dialog to PNG in the scratchpad, light and dark, at 100% and 200% text, with made-up pictures, and read the PNGs.

### Task 6: The link, the choice and reviewed logs

**Files:**
- Modify: `src/fight_history.py` (slot `banner_choices = None`), `src/gui/fight_render.py` (`_banner_links`), `src/gui/fight_list.py` (`result_row_text`), `src/gui/fight_view.py` (the signal's comment), `src/gui/main_window.py`
- Test: `tests/unit/test_banner_capture.py` (`BannerInTheGuiTests`), `tests/unit/test_instance_tab_gui.py`

**Interfaces:**
- Consumes: Tasks 3 to 5.
- Produces: `entry.banner_choices: Choices | None`; the link `BANNER_HREF + "choose"`, text `Choose a score banner…`, only when there is no `banner_path`; `CHOICE_CUE = " · banner to choose"` at the end of the result row; `MainWindow._attach_banner(entry, live=True)`.

Main window:
- The root is `Path(self.config.path).parent / "banner-choices"`, given to the burst. `expire` runs where `tidy_burst_log` does, and daily on `_retention_daily`; a listed fight whose folder went loses its link.
- `_attach_banner` looks for choices only when no banner is found. With `live=False` it never hands the fight to a running burst, so reviewing a split during a capture cannot take the banner from the live fight.
- `_on_review_loaded` calls it with `live=False` for each fight before `_reload_list`.
- `_banner_action(entry, "choose")` looks the pictures up again, runs the dialog, and calls `deleteLater()` on it after `exec()`. A pick is copied to `_banner_folder() / target.file_name`; then the choices are discarded, and every fight in `_fights` and `_review_fights` with the same `BannerTarget.key` gets `banner_path` and loses `banner_choices`, each through `_fight_changed`.

- [x] **Step 1: Write the failing tests:**
  - `test_a_miss_gives_the_result_its_link`: `_on_banner_finished(None, …)` with `choices` on the burst: the pane and the Instance page have the link, the list row ends `· banner to choose`.
  - `test_choosing_saves_the_picture_as_the_banner`: the dialog patched to pick the second: the file is in the banner folder under the target's name with that picture's bytes, the choices folder is gone, the pane has the *Score banner* links.
  - `test_none_of_these_deletes_them` and `test_decide_later_keeps_them`.
  - `test_a_banner_folder_that_cannot_be_written_keeps_the_choices` (Review Focus 1): the status bar says `Could not save the banner: …`, and the link and folder stay.
  - `test_pictures_gone_before_the_click` (Review Focus 3): the status bar says `The pictures to choose from are gone (they are kept for 7 days)`, the link goes, and no dialog is made.
  - `test_choosing_in_a_review_gives_the_live_fight_its_banner_too` (Review Focus 4).
  - `test_choices_are_found_again_after_a_restart`: a second window on the same config folder.
  - `test_a_reviewed_log_shows_its_saved_banner`, and `test_a_review_does_not_take_the_fight_from_a_running_burst`.
- [x] **Step 2: Run** `python -m pytest tests/unit/test_banner_capture.py tests/unit/test_instance_tab_gui.py -q`. Expected: the new tests fail.
- [x] **Step 3: Implement.** The docstring of `_fight_changed` names `banner_choices` beside `banner_path` as what the GUI may write into an entry.
- [x] **Step 4: Run** the same command, then `python -m pytest tests/unit -q -k "review or fight_list or banner or instance or restart"`. Expected: PASS.

### Task 7: The guide, the settings text and the whole check

**Files:**
- Modify: `docs/user-guide.md` (The score banner; Hide names, line 592), `docs/development.md` if it lists modules by name, `src/gui/settings_dialog.py` (the group's help text), `scripts/build_design_doc.py` (both new modules under *The trial score banner*)
- Create: `changelog.d/score-banner-choices.md` (renamed with the issue number if Chris wants an issue)

- [x] **Step 1: The guide.** A part, *When no banner is confirmed*: the link, the window, what the marks mean, the seven days, and that a run from an earlier session is reached with *Open log for review*. "Nothing is saved when the score is not seen" becomes what now happens. It says where the pictures are, that they can hold other players' names, and that `banner.log` is the file for a GitHub issue, not the pictures. The Settings help: "nothing is kept otherwise" becomes "otherwise up to four pictures are kept for 7 days for you to choose from".
- [x] **Step 2: The changelog fragment.** `### Added`: choosing a banner. `### Fixed`: a reviewed log shows its runs' saved banners.
- [x] **Step 3: Run** `python scripts/build_design_doc.py`, read the new part, then `git checkout -- docs/design.md`.
- [x] **Step 4: Run** `python -m ruff check` on the files touched, and `python -m pytest -q`. Expected: no new findings, no failures.
- [x] **Step 5: Check the rule against the real log, locally.** A scratch script runs `read_banner` over a copy of `banner.log`, with made-up boxes since the log holds none. Expected: all three misses offer pictures, and no offer falls outside a showing of the banner.
- [x] **Step 6: Run the real app** on a scratch config with a made-up choices folder for a run in a golden log. Click through choose, none and later. Report what was seen, and that a real miss in the game has not been tried.
