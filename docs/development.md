# Development guide

How the repository is laid out, and how to run, test, build and release ESO Log Tail, and how to refresh its game data after an ESO patch. The [README](../README.md) covers installing the app, and the [user guide](user-guide.md) what it does.

## Repository layout

| Path | What it holds |
|---|---|
| `src/` | The app. Engine modules sit at the top level; the Qt frontend is the `gui/` package. |
| `data/` | Data bundled with the app: ability icons, ESO-Hub link maps, the item, buff, set, skill and client-name tables, the outlines of the game's maps and some of them in flat grey, `version.json` (the game version the tables match, and each table's date), and the LibSets workbook the gear set data is generated from. |
| `scripts/` | Scripts to build, refresh the game data, build the documentation and release, the replay check of an engine change (see [Replay check](#replay-check)), and local surveys and checks (see [Other scripts](#other-scripts)). None of them ships with the app. |
| `tests/` | The pytest suite: `unit/`, `integration/`, and `fixtures/` (a golden log and shared test data). |
| `installer/esolog-gui.iss` | The Inno Setup script for the Windows installer. |
| `esolog-tail.spec` | The PyInstaller spec, used for the Windows, Linux and macOS builds. |
| `.github/workflows/build-installers.yml` | CI: tests, builds, and the release on a version tag. |
| `.github/workflows/changelog.yml` | CI: each pull request adds a changelog fragment and leaves `CHANGELOG.md` and `docs/design.md` to the release commit. |
| `.github/workflows/pages.yml` | CI: builds and deploys the home page (see [Documentation](#documentation)). |
| `.github/workflows/stable-reminder.yml` | CI: every Monday, an issue when a beta has waited long enough to be made Stable (see [Releasing](#releasing)). |
| `changelog.d/` | The changelog fragments of the changes since the last release, one per change (see its [README](../changelog.d/README.md)). |
| `docs/` | The user guide and its pictures (`screencaps/`), this guide, the design notes built from the code (`design.md`), reference notes on the log format, research notes, and an archive. See [docs/README.md](README.md). |
| `site/` | The home page and the research papers under it, published by GitHub Pages (see [Documentation](#documentation)). |
| `research/` | What a research paper is made from: its text, the scripts that build its page, and its survey's tools and results. `research/group-buff-values/` is the buff paper's (see its [README](../research/group-buff-values/README.md)). None of it ships with the app, and the repository's test run does not collect the tests in it. |
| `.claude/skills/` | [Claude Code](https://claude.com/claude-code) skills for this repository: `release` (cutting a beta, below), `refresh-ability-icons` and `export-esobuild-assets`. |
| `.beads/` | The configuration of the Beads (`bd`) issue tracker. The project's issues are on GitHub. |
| `openspec/` | Change proposals written with [OpenSpec](https://github.com/Fission-AI/OpenSpec). Completed ones are under `changes/archive/`. |

`src/` is a folder of modules, not an installable package. The app runs with `src/` on the import path (`python src/esolog_gui.py`), PyInstaller freezes it from there, and pytest adds it through `pyproject.toml`. So modules import each other by bare name: `from fight_history import FightHistory`.

### How the code is divided

The engine knows nothing about Qt. It reads log lines, tracks the fight, and reports results through the listener interface in `engine_events.py`. The frontend subscribes to it.

| Module | Role |
|---|---|
| `esolog_gui.py` | Entry point: crash log, config, main window. |
| `self_check.py` | The built app's check of its own data: each bundled table read through the app's loaders, and the picture formats its Qt reads, for CI (`ESOLOG_TAIL_SELF_CHECK=1`). |
| `esolog_tail.py` | The engine. `ESOLogAnalyzer` turns log entries into fights, `LogSplitter` writes the per-encounter split files, `LogFileMonitor` tails the log. |
| `eso_log_parser.py`, `eso_log_structures.py` | Parsing of log lines into typed entries. |
| `engine_events.py` | `AnalyzerListener`: the contract between the engine and a frontend. |
| `fight_history.py` | `FightHistoryEntry`, the summary of one fight that the engine hands to the frontend. |
| `damage_stats.py` | Dps time and each player's damage by ability and by target, as Combat Metrics defines them. |
| `app_startup.py` | Startup order without Qt: config, log path, archive check, monitor. |
| `app_config.py` | The per-user `config.json`. |
| `player_build.py`, `scribing.py`, `death_recap.py` | Per-fight detail: gear, mundus and food; scribed skills; death recaps. |
| `werewolf.py` | Werewolf form: the bar the log never writes, rebuilt from the skills cast in form, the share of a fight spent in form, and the morph a Rampage in a bar stands in for. |
| `effect_rules.py` | Tracked effects: the rule text format (scopes, measures, `expected` group sizes), the HyperTools import, the default and example rules, the once-only upgrade of a saved rules text, and `EffectTracker`, which measures each rule per fight, Touch of Z'en's DoT count included. |
| `effect_summary.py` | Who applied an effect and who had it over a fight, for the timeline strip's click popup. |
| `eso_sets.py` | Skill line tables and the class passive data (`data/skills/class_passives.json`), for the skill lines and Class Mastery passives shown beside a class. |
| `gear_set_database.py`, `gear_set_data.py` | Gear set lookups. `gear_set_data.py` is generated; do not edit it. |
| `ability_icons.py` | Icon file names and ESO-Hub link lookups. |
| `map_outlines.py` | The walls of one of the game's maps as lines, by the map's texture path, from `data/maps/outlines.json`, and the file of its flat grey picture, from `data/maps/shades/`, for the positions window. |
| `portals.py` | The effects that say a player is in a boss's portal, by ability id: another portal is another line. |
| `deluge.py` | Who exploded with Tideborn Taleria's Deluge and whom it hit, worked out from the places and times in the log, for the engine's finding on the player and the replay's circle. |
| `map_rooms.py` | The trial bosses' rooms that have a picture made from the game's 3D models, and where each lies on its map, from `data/maps/rooms.json`; the pictures are in `data/maps/rooms/`. |
| `map_world.py`, `addon_markers.py`, `crutch_markers.py`, `lua_tables.py` | The raid addons' markers for the positions window: what Elms Markers, M0R Markers and Breadcrumbs saved, read from the game's SavedVariables files as data (`lua_tables.py`), and the places Crutch Alerts shows, read from the installed addon, with no Lua run; and where a place in the game's world lies on the log's map, from `data/client/map_world.json`. |
| `log_archiver.py`, `log_freshness.py` | Archiving an oversized log; when the log was last written, for the status bar (`gui/log_state.py` has its words). |
| `update_check.py`, `autostart.py` | The GitHub release check on the Stable or Beta channel; the start-at-login toggle. |
| `change_history.py`, `gui/changes_dialog.py` | The bundled `CHANGELOG.md` read into its newest releases, each entry as a headline or in full, and the Recent changes window that About opens on them. |
| `gui/about.py` | The About dialog: the update line, drawn from the poller's `state()`, and its Check for updates button; the help links; the credits, a line each (the README's Credits section says more, and a test keeps the two to the same links); the bundled game data's dates. |
| `version.py` | The version number. The only place it is defined. |
| `casts.py`, `resources.py`, `damage_kinds.py`, `healing_sources.py`, `pen_crit.py`, `build_issues.py`, `set_text.py` | Per player and fight: cast counts and casts per minute; magicka, stamina and ultimate spent and gained; the kinds of damage (direct or over time, area or single target, Martial or Magical); the group's healing and damage shields by who gave them, a shield's absorb credited to its caster; penetration and critical damage against the caps; possible build issues; a set's bonus text and the set behind a Major or Minor buff. |
| `credit.py`, `credit_table.py` | Credited DPS (issue #576): what each tank's and healer's sets and skills added to the others' hits on the bosses, worked out at the fight's end and kept on its entry; and the tables it reads, what each buff and debuff is worth and which id belongs to which set or skill. |
| `companions.py`, `presence.py`, `boss_units.py`, `misfortunes.py`, `verses_visions.py` | Who is in a fight: companions on rows of their own, group members who leave and come back (on another character too), what a boss is (the game's flag, less the adds that carry it), the Misfortunes a solo dungeon run was started with, and the Verses and Visions each player held in an Infinite Archive fight (`gui/verses_visions_render.py` has their lines). |
| `fight_opener.py`, `waiting_hits.py`, `pull_outcome.py`, `trial_result.py`, `fight_index.py` | Around a fight: who opened it; the group's hits between fights and fighting on after one ends; kill or wipe, time dead and a boss's pulls in a row; a trial's or arena's result; every boss fight's figures across sessions, so a pull is set against the group's own earlier kills. |
| `boss_encounters.py` | Zone-scoped identities and ordered names for known twin encounters: live fights resolve monster IDs, legacy history resolves member names. Each boss keeps its own health, and the kill or wipe verdict (`pull_outcome.py`) asks about every one of them, so adding a pair here changes its verdicts too. |
| `fight_events.py`, `event_rows.py`, `fight_casts.py`, `action_rows.py` | The Events tab's data, without Qt: a fight's notable events and every group player's casts, kept on the fight entry in packed form, and the rows the tab shows, everyone's or one player's actions. |
| `fight_locator.py`, `fight_reread.py` | Where a fight's lines are in its log, kept on its entry, and re-reading that one fight's unit states from disk for the positions window, since the engine keeps no unit's place for a whole session. |
| `fight_blocks.py`, `session_splits.py`, `session_recap.py` | The fight list's instance blocks, the split files behind an instance, and the session as text (Copy session), with the two forms of every copy that names players: for Discord and as plain text. |
| `review_load.py`, `log_open.py` | Opening a log for review (plain, a zipped split or an archive) and replaying it, without Qt, on a thread of its own. |
| `unread_lines.py` | The lines the engine could not take: left out, counted, and shown by the loop that reads the log. |
| `split_retention.py`, `recycle_bin.py`, `recent_activity.py`, `data_staleness.py` | Zipping old split logs and moving older ones to the Recycle Bin; the newest archives and splits for the pane before the first fight; the bundled game data against the game version the log names. |
| `banner_capture.py`, `banner_choices.py`, `desktop_duplication.py`, `game_window.py` | The trial's score banner, captured from the game's window after `END_TRIAL`, through DXGI Desktop Duplication on Windows; `banner_choices.py` ranks and keeps the pictures of a banner that was not confirmed, for the user to choose from; `game_window.py` finds the game's window and says which window is on top at a point. |
| `gui/engine_worker.py`, `gui/review_runner.py` | The engine on a `QThread`, its listener callbacks turned into Qt signals; a review on a thread of its own while live monitoring polls on. |
| `gui/update_poller.py`, `gui/update_popup.py` | The 15-minute release check, and the installer's download and the check of its size and checksum, on their own thread; the ⓘ popup with the release notes. |
| `gui/main_window.py`, `gui/fight_list.py`, `gui/fight_columns.py`, `gui/fight_tabs.py`, `gui/fight_view.py`, `gui/events_tab.py`, `gui/dps_graph.py`, `gui/flow_layout.py`, `gui/settings_dialog.py`, `gui/examples_dialog.py` | The main window: the fight list in instance blocks, its rows in columns, the fight's tabs (Fight, Deaths, Events, DPS graph, Healing, Instance) with the search in their corner, the page view the Fight, Deaths, Healing and Instance tabs share, and its dialogs, the example tracked-effect rules picker among them. |
| `gui/fight_render.py`, `gui/summary_render.py`, `gui/fight_deaths_render.py`, `gui/group_healing_render.py`, `gui/instance_render.py`, `gui/activity_render.py` | HTML and plain text for the main window's Fight, Deaths, Healing and Instance tabs, for the summary under a solo or duo fight, and for the pane before the first fight. They take fight data and return strings, so they are tested without a window. |
| `gui/player_window.py`, `gui/build_render.py`, `gui/damage_render.py`, `gui/credit_render.py`, `gui/healing_render.py`, `gui/taken_render.py`, `gui/death_render.py`, `gui/cap_bar.py`, `gui/build_issues_popup.py`, `gui/page_picture.py` | A player's window, a tab for each of their pages, and the HTML for a build, a player's damage, their credited DPS, their healing done, their damage taken and a death recap, tested the same way; the bars against the cap on the Pen and crit tab; the ⓘ popup of a player's possible build issues; the Build page as one picture for the clipboard, and the button that copies it. |
| `gui/positions_window.py`, `gui/positions_canvas.py`, `gui/positions_trails.py`, `gui/positions_ticks.py`, `gui/positions_shade.py`, `gui/positions_room.py`, `gui/positions_walls.py`, `gui/positions_map.py`, `gui/positions_tilt.py`, `gui/positions_markers.py` | The positions window: a fight from above at one moment, held still or played back, beside a table of the same units; the trails, the ticked units that keep a trail in a colour of their own, the game's map in flat grey and the walls of the room under the marks, or the boss's room from the game's 3D models, the small map under the table, the isometric view's projection, and the raid addons' markers drawn under the units. |
| `gui/window_place.py` | Puts the positions window and the player window back on a screen that is there when a link opens one whose monitor went away or got smaller |
| `gui/timeline_strip.py`, `gui/popup.py`, `gui/icon_cache.py`, `gui/instance_art.py`, `gui/glyphs.py`, `gui/name_mask.py`, `gui/text_size.py`, `gui/banner_burst.py`, `gui/banner_choice_dialog.py` | The buff timeline strip, the frame of the app's pop-ups, the icon cache, the trials' and arenas' art on the fight list's headers and the Instance tab, the small glyphs after the clickable figures, Hide names, the app-wide text size, the GUI side of the banner capture, and the window to choose a banner in. |
| `gui/picture_readers.py` | Which of Qt's picture readers a build keeps (ICO, JPEG and WebP beside Qt's own PNG) and the formats it may read. The spec and `self_check.py` read it; no window does. |

## Running from source

CI tests and builds with Python 3.14, so that is the version to develop on. The tests also passed on 3.11 and 3.13 when CI moved to 3.14 (October 2026); CI does not check those versions.

```cmd
pip install -r requirements.txt
python src/esolog_gui.py
```

The app reads and writes your real settings (`%LOCALAPPDATA%\esolog-tail\config.json`), including the archive options. To try a change without touching them, set `WIN_PD_OVERRIDE_LOCAL_APPDATA` to a scratch folder before starting the app; it then keeps its config there.

## Tests

```cmd
pip install pytest
python -m pytest
```

- `pyproject.toml` tells pytest where the tests are and puts `src/` and `tests/fixtures/` on the import path. Test files need no path setup of their own.
- Tests that create widgets set `QT_QPA_PLATFORM=offscreen` themselves, so no window opens; CI sets it for the whole run.
- `tests/conftest.py` turns Python's garbage collector off for the run and, after each test, closes any window the test left open (which stops its engine thread), deletes the app's top-level widgets and collects the garbage there, on the UI thread. Left to itself, a collection could run on an engine thread and free GUI objects off the UI thread, which can abort the process (issue #18). So a GUI test needs no teardown of its windows, and must not count on garbage being collected while it runs.
  - A test that leaves the automatic collector on fails. So does the first test after a class's or module's set-up or teardown that left it on, with a failure that says so. A test marked as an expected failure is the exception: pytest reports it XFAIL either way. If a test turns the collector off itself, it puts back what `gc.isenabled()` said before, and does not call `gc.enable()` outright: under pytest that would turn it on for every test after it.
  - What is alive once the tests are collected (the test files and what they import at the top, the data tables, the tests themselves) is left out of those collections with `gc.freeze()`. Without that, each full collection walked about 160,000 objects that are never freed, which was 47 s of a 110 s run (issue #330).
    - What each test file leaves alive is left out in the same way after its last test (issue #519): the modules it was the first to import, and pytest's own reports. Without that, a full collection took 2 ms at the start of a run of 5,200 tests and 110 at its end, 50 s of a run of 191.
    - A frozen object that ends in a reference cycle is not collected until the run ends, and neither is anything it holds. So a test does not drop a module or class that was imported before its own file's tests began (by reloading the module, say).
    - The `TestCase` object of a unittest test is not frozen. pytest makes it when it collects the test and drops it after the run, and a set-up often leaves it in a cycle (`self.find = lambda: self.game`). The conftest drops it before the freeze, and pytest makes another for the run.
    - A frozen object is left out of `gc.get_objects()` and `gc.get_referrers()` too. A probe that asks who holds a leaked window calls `gc.unfreeze()` first; without it, the test class or module that holds the window is missing from the answer.
- A test never finds your own `Encounter.log`, and the app's start-up cannot replay or archive it (the `no_real_log` fixture in `tests/conftest.py`, issue #330).
  - For the whole run the app's search for the game's log finds nothing, as on a machine without the game. So a config with no log path waits for a log instead of replaying yours.
  - A test of the search itself is marked `@pytest.mark.log_search` and points it at a home folder of its own.
  - The two things the start-up does to a log are refused as well. A `LogFileMonitor` raises on a path outside the temporary folders and the repository, and a `LogArchiver.archive` on one outside the temporary folders. Either fails the test. So keep a test's logs in `tmp_path` or a `tempfile` folder.
  - Nothing else is checked. A test that itself hands a real log to the splitter or to the split clean-up, say, would still read it.
- Every test begins with no modifier key held (`modifiers_let_go` in `tests/conftest.py`, issue #330). Qt keeps the modifiers named by the last key or mouse event for the whole app, so after `QTest.keyClick(widget, key, Qt.ShiftModifier)` Shift stays held, and the app reads that record (the positions window's step buttons do). The conftest lets go of what a test before, or a class's or module's set-up, left held. A test that needs a modifier held sends its own event.
- With `pip install pytest` alone, the tests of the scripts that read the LibSets workbook are skipped: they need `openpyxl`, from `requirements-build.txt`, which CI installs with `requirements.txt`.
- The tests of the map tracer itself (`tests/unit/test_extract_map_outlines.py`) are skipped without numpy and OpenCV, so CI skips them. After a change to `scripts/map_tracer/`, run that file where `requirements-maps.txt` is installed. So are most of those of the boss rooms (`tests/unit/test_extract_boss_rooms.py`): run that file there after a change to `scripts/boss_rooms/`.
- The tests of the survey tables and of the page made from them (`tests/unit/test_survey_lake.py`, `tests/unit/test_splits_dashboard.py`) are skipped without DuckDB, so CI skips them too. After a change to `scripts/survey_lake.py`, `scripts/splits_dashboard.py` or its page, run both files where `requirements-survey.txt` is installed. No test draws the page: open it and look, in light and dark.
- `tests/integration/test_engine_golden.py` replays `tests/fixtures/golden_fight.log` and compares the fights and split files with `golden_fight_expected.json`. After a change that is meant to alter results, regenerate the expected file with `UPDATE_GOLDENS=1 python -m pytest tests/integration/test_engine_golden.py` and review its diff.
- CI runs the suite, about 5,200 tests, on Python 3.14 on Windows, Linux and macOS, in one process.
- The suite has a budget of 120 s in one process on the maintainer's machine (`SUITE_BUDGET_S` in `tests/conftest.py`, issue #519). A run of all of it ends with a line that says what it took, and names the ten slowest files when it is over. That line never fails the run, since a slower or a busy machine takes longer. Two things that have cost the most: a fixed `QTest.qWait` where the test could wait for the timer it means, and copying or hashing the 2,400 pictures of `data/` for a test that needs only the tables.
- To spread the suite over several cores, which is optional:
  ```cmd
  pip install "pytest-xdist>=3.8"
  python -m pytest -n 4 --dist loadfile
  ```
  - Measured in December 2026 on a machine with 24 logical cores, with `pytest-xdist` 3.8.0: 114 to 117 s in one process, 36 s with four workers, on Python 3.13. When the suite took 58 s, more than four workers gained less than a second.
  - Do not use a `pytest-xdist` older than 3.6.1. Before it a worker could run tests off its main thread, which the GUI tests and the conftest's rules cannot take.
  - Keep `--dist loadfile`. It gives each test file to one worker, which runs the file's tests one after another in their usual order. Without it a class's tests are split between workers: its `setUpClass` runs in each, and tests of one file run at the same moment in different processes.
  - Each worker is a process of its own, with its own `QApplication` and its own folder under pytest's temporary root, so the rules above hold in each. What is outside the processes is shared between them: the system's temporary folder and, on Windows, the registry value the auto-start tests write.
  - A parallel pass does not show that the suite passes in CI's order. Before opening a pull request, run the whole suite once in one process, as CI does.
  - A test that passes one way and fails the other was helped or broken by a test that ran before it in one of the two orders. A failure that comes and goes between parallel runs may instead be a wait that ran out on a busy machine.
  - `pytest-xdist` is not in a requirements file, and CI does not use it.

## Replay check

`scripts/replay_compare.py` is the proof that a change to the engine alters no result, or only the results it means to (issue #329). It replays real encounter logs through the engine as it was before the change and as it is in the working tree, and compares every fight. Run it before opening a pull request that changes an engine module (`src/` outside `gui/`) or a table in `data/`, and paste the last lines of its report into the pull request: `--set quick` while working, and `--set full` as well for a change to fight boundaries, the roster or what a fight's entry holds, and before a release.

```cmd
python scripts/replay_compare.py --set quick --logs D:\esologs\splits
python scripts/replay_compare.py --set full --logs D:\esologs\splits
python scripts/replay_compare.py D:\esologs\splits\260902204127-Dreadsail-Reef-vet.log
```

- **The logs** are your own. None is in the repository, so CI runs none of this; the script's own tests replay the two-fight golden log. `--set full` reads every `*.log` and `*.log.zip` of one folder but a split the app is still writing (`*-temp.log`), and the app's split folder is such a folder. `--set quick` reads the logs of that folder that `tests/replay/quick.tsv` names (see [The quick set](#the-quick-set)). Name it with `--logs` or in the environment variable `ESOLOG_REPLAY_LOGS`. Logs named on the command line are compared in place of a set. A log that is still growing is read as far as it went when the run first looked at it, the same bytes on both sides. The script only reads the logs, and writes nothing in their folder.
- **Before and after.** "After" is the working tree as it is on disk, uncommitted edits included. "Before" is the commit the branch left `main` at (its merge-base with `origin/main`), not `main` as it is now: once `main` has moved on, a comparison with it shows other changes as yours. `--base <revision>` compares with another commit, and `--before` and `--after` take any folder that holds `src/` and `data/`.
- **What is compared.** Every field of every fight's `FightHistoryEntry` but `ended_at` (the wall clock), as the entry stands when the log ends, and every listener callback in order, so a fight that was sent differently and ends the same still shows. A replay hands the log's lines to the engine as a review does. So the comparison does not cover the splitter and its files, the archiver, the tailing of a live log, or anything in `gui/`.
- **The report** has three parts.
  - Each log that differs, with every fight of it that differs and that fight's fields. For the log's first three such fights the values follow, before and after, each cut to a line (`--all-values` gives them for every fight, `--no-values` for none).
  - *Where the values differ*: every difference of every log counted by its place in the entry, such as `players[].anon_letter` (whichever player of whichever fight), the commonest 25 places.
  - A block headed *For the pull request*: the two sides, the logs and fights compared, the fights that differ counted by field, and the replays run. Paste that block. The lines above it can hold players' names, so keep them out of a public pull request.
- **A change that is meant to alter results** ends with exit status 1, as it should. Say in the pull request which fields were meant to change, and check that the block counts no other field and that the places are the ones the change is about.
- **Exit status.** 0 when nothing differs, 1 when something differs, a replay of the comparison failed or `--speed` flagged a loss on either of its lines, 2 when the comparison could not be made (no logs, no merge-base, a tree edited while its replays ran). A speed that was asked for and not measured leaves the status as it is, so read the line.
- **The cache.** Each replay is kept in `build/replay-cache` of the main checkout, which every worktree shares and git ignores. Its key is everything the replay read: every file of the side's `src/` and `data/`, the Python version, the script itself, the machine's time zone (a fight's label is in local time), and the log's name, size, time and the bytes read of it. So a second run replays only the side that changed, and "before" is replayed once for every branch cut from the same commit. Leave `src/` and `data/` alone while a run replays the working tree: the tree is hashed again when its replays end, and if a file changed meanwhile the run keeps none of them and asks to be run again. A run removes the replays that no run has used for 14 days, and the folder can be deleted at any time. `--no-cache` replays everything and keeps nothing, and `--cache` names another folder.
- **How long it takes.** One process for each log and side, as many at once as the machine has logical cores (`--jobs`), fewer while free memory is short. Measured on the maintainer's machine (12 cores, 24 threads, 32 GB, the logs on an NVMe disk). The slower figures were taken with the game open on the same machine:

  | Run | `--set quick`: 54 logs or front parts, 1.5 GB | `--set full`: 424 logs, 38 GB, 9,774 fights |
  |---|---|---|
  | One side to replay (the usual run on a branch: "before" is in the cache) | 87 s and 90 s; 102 s since the log added for issue #358 | 320 s, 322 s and 330 s; 451 s with the game open |
  | Both sides to replay (the first run of a branch cut from a commit not replayed before) | 91 s; 108 s since the log added for issue #358 | 937 s with the game open |
  | Nothing to replay (both sides in the cache) | 2 s | 3 s |

  Each log's replay has a process of its own, so the quick set's time is that of its longest replay: the whole 572 MB log of the longest session (below), about 80 s. The 425 MB log kept for a bug (below) takes about 60 s beside it, and the other 51 parts of the set as picked are done in 10 s. The replays of one side of the full set are 384 MB in the cache. Two runs of one tree wrote the same bytes for every log.

### The speed

`--speed` times the engine once the comparison is done, and adds two lines to the block for the pull request (issue #522). It is not in the default run, since it needs about three minutes on a machine that does nothing else.

```cmd
python scripts/replay_compare.py --set quick --speed --logs D:\esologs\splits
```

**When to run it:**
- For a change to what the engine does with every line: the parser, `process_log_entry` and what it calls for hits, effects, casts and health.
- Before every release, with `--set full`.

**What it does.** The seven logs of `tests/replay/speed.tsv` (187 MB) are replayed one at a time, each by three versions before the next log, in four rounds (the lines call the two times of a round a pair). The order changes with each round, so that "before" and "after" each go first equally often. The figure is the time of "after" over all seven logs, as so many times that of the other version: the median of the four rounds, with the least and the most.

| Line | What it is held against | What it is for |
|---|---|---|
| `speed against before` | The change's own "before" | What this change costs |
| `speed against v0.75.0` | One version that stays the same, `GUARD_SINCE` in `scripts/replay_speed.py` | What the changes since then cost together |

The second line is there because the first misses a slow drift. Replays took 25% longer on 28 December 2026 than on 28 October, and no single step of that was over 8% (issue #520).

**What the lines say:**
- **LOSS**: "after" took over 10% longer in every round. When the rounds were also more than 10% apart, the line gives no figure, and the loss is there all the same. Find the cause (`scripts/replay_speed.py --by-type` and `--profile`), or say in the pull request why the loss is worth it.
  - When only the line against v0.75.0 says it, the changes since then add up to the loss, and this one is not its cause by itself. Say so in the pull request, and open an issue for the loss if there is none. Every run ends with exit status 1 until the loss is mended or the fixed version is moved.
- **no sure loss, over 10% in 3 of 4 pairs**: the median is over the limit, and not every round is. Run it again.
- **no loss flagged**: read the figure all the same. A median of 1.08 is probably a real loss, and is under the limit. A real loss of 12% is flagged in fewer than half the runs, and one of 16% in nearly all of them (reckoned with rounds that vary by 2 to 3%).
- **not measured**: the line gives the reason. *The timings were not steady* means that the rounds were more than 10% apart, and not all of them showed a loss: something else was using the machine. Run it again when it is quiet. The others are a timed replay that failed, a tree edited while it was timed, and a timing stopped with Ctrl+C. The comparison's own result stands in each case.

The same code on both sides gave 1.012 (0.994 to 1.023) on a quiet machine, and 1.039 (0.967 to 1.053) with every core busy. The version of 28 October against that of 28 December gave 1.245 (1.221 to 1.260), which it flags. A run took 191 s on the quiet machine and 344 s on the busy one.

Above the block, a line for each log gives its own two ratios, which says what kind of fight became slower. They vary more than the figure for all seven, and the heading says when they are rough. No busy overland log is among the seven, so time such a log by itself (`scripts/replay_speed.py --against`) for a change whose cost grows with the number of players around.

**Moving the fixed version.** Change `GUARD_SINCE` only on purpose, in a pull request that says why: when a loss since then has been looked at and accepted, or when the engine has become faster and that is to be kept. Moving it with each release would hide the drift it is there to show.

### The quick set

`tests/replay/quick.tsv` names the logs of `--set quick`, each with the bytes to read of it (`all`, or the front part up to the end of a fight), a hash of its first megabyte, and why it is in the set. The logs themselves stay on the maintainer's disk; a log that is missing, shorter than its part, or not the one the hash names stops the run.

`scripts/replay_pick.py` picks it, by what each log makes the engine do. It needs coverage.py (`pip install coverage`), which nothing else in the project uses, and runs best on Python 3.14, where coverage's cheap core measures branches. An older Python's core is slower and can count a few branches otherwise (an exception that leaves a function), so a measurement is kept under its core and never mixed with another's.

```cmd
py -3.14 scripts/replay_pick.py --logs D:\esologs\splits
py -3.14 scripts/replay_pick.py --logs D:\esologs\splits --write
```

1. Every log is replayed once under coverage, and what it reached in `src/` outside `gui/` is kept: for the whole log, and for its front parts as things stood at the first fight to end after 10, 20, 40 and 80 MB. It is counted as coverage's own reports count it with their default settings, in statements and branches (the ways out of a line that has more than one), leaving out what they exclude, such as `# pragma: no cover`. The measurements go in the replay cache, so a second pick on the same tree takes under a minute.
2. A greedy pick: at each step, the log or front part that adds the most statements and branches not yet reached for each megabyte it adds.
3. The set is the pick at the share of the collection's branches that `--reach` names, 99% unless told otherwise. The report gives the pick's size at each share; in the collection it was first picked from, 97% took 114 MB and 25 logs, 99% 393 MB and 50, and the last percent another 2.4 GB, since most of what it holds is in one log each.
4. By hand, what coverage cannot see: a log of each game version in the collection, the largest group, and the longest session, whole. (A file of several sessions was asked for too; the collection has none.) The rows added to the manifest by hand for a bug are kept, as below.
5. The picked parts are replayed once more, each to its own end, and what they reach together is set against the collection's. The branches they miss are listed by file and line.

`--write` writes the manifest. Pick again after a game update. When a bug turns up that the quick set did not show, add its log to the manifest by hand, with a reason that begins `bug: ` and names the bug. A new pick keeps such a row; where it picks the same log, the row reads the larger of the two parts and gives both reasons.

`scripts/replay_faults.py` checks the set the other way. Coverage says that a line ran, not that a wrong result from it would show. So the script puts small faults into a copy of the engine one at a time (a comparison turned, a number changed, an `if` that is never taken), on lines that some replay runs, and asks the replay check whether any result changes: over the quick set, and when that shows nothing, over the whole collection. The table it ends with says what caught each fault. A fault that only the whole collection catches names a log the quick set lacks: add it by hand, as above. One that nothing catches is an edit that cannot change a result, an edit to something a replay does not record (a path that only the tests or `gui/` take), or a rule that no log puts to the test. Thirty faults took 94 minutes: about a minute and a half for each fault the quick set caught, and six to seven minutes for each it missed, since the whole collection is then asked (twelve for the first, which also replayed the unfaulted engine over the whole collection).

```cmd
py -3.14 scripts/replay_faults.py --logs D:\esologs\splits --count 30
```

## Building

Build tools are in `requirements-build.txt`. The installer also needs [Inno Setup 6](https://jrsoftware.org/isinfo.php) (`winget install JRSoftware.InnoSetup`).

```cmd
pip install -r requirements.txt
pip install -r requirements-build.txt

:: Gear set data, whenever data/gear_sets/LibSets_SetData.xlsm changes
python scripts/generate_gear_data.py

:: App icon -> icon.ico, icon.png and icon.icns at the repository root (not tracked)
python scripts/create_icon.py

:: GUI executable (onedir, windowed) -> dist\esolog-gui\
python -m PyInstaller esolog-tail.spec --noconfirm

:: Installer -> dist\esolog-tail-windows-setup-<version>.exe
iscc /DAppVersion=<version> installer\esolog-gui.iss

:: Portable zip (optional)
powershell Compress-Archive -Path dist\esolog-gui\* -DestinationPath dist\esolog-tail-windows-portable-<version>.zip
```

`dist\esolog-gui\esolog-gui.exe` should open the main window. The installer is per-user (no administrator rights), registers in Apps & Features, and upgrades in place because its `AppId` never changes. Uninstalling leaves the user's config and archived logs. A build made here is not signed, so SmartScreen shows "unknown publisher"; CI signs what a release carries (see [Signing](#signing-the-windows-files)).

Started with `ESOLOG_TAIL_SELF_CHECK=1` in its environment, the built app opens no window: it reads each table it bundles through its own loaders, prints a line per table, and exits with 0 when every one loaded or 1 when one did not (`src/self_check.py`, issue #237). A loader that cannot find its table reads it as empty and says nothing, so this is the only sign of a table the build lost. CI runs it on every build. In Git Bash: `ESOLOG_TAIL_SELF_CHECK=1 dist/esolog-gui/esolog-gui.exe`.

The same check ends with the picture formats the build's Qt reads, and fails on any but those of the three readers a build keeps (`src/gui/picture_readers.py`, issue #390). It also fails on the file of a reader a build leaves out, wherever Qt would load it from: the reader of icons from SVG files adds no format, so the formats alone would not show it. PyInstaller collects every picture reader of the Qt on the machine that builds, so the spec drops the ones the app does not use: a build on a machine with the whole PySide6 would otherwise hold a PDF reader that CI's build does not. An app that starts to read another format needs its reader added to `READERS` and its formats to `FORMATS` there.

An update is one version or the other, never parts of both. Before it copies anything, the installer moves the old program (the `_internal` folder and the executable) into `update-before` in the app's folder (`[Code]` in `installer\esolog-gui.iss`). Once the copy is done it marks that folder finished, renames it to `update-done1` and deletes it, and every file the new version no longer ships goes with it. When the copy fails or is cancelled it moves the old program back, and when Setup was ended before it could, the next installer does so first. A first install moves and removes nothing, so a folder that held something else keeps it until the first update; from then on the installer takes `_internal` for the app's own. `scripts/check_installer_update.py <installer> dist\esolog-gui` proves this on a built installer: it installs six times into a scratch folder, first over another program's file, then four times so that the update fails (after an update that was done but kept the version before it, before the copy, at its last file, and after an update cut off half-way), then over planted leftovers, and compares the contents of the program with the older version or with the bundle. CI runs it on every build, and on the installer of a release with `--signed`, which also has it check the signature of the uninstaller the installs leave. It refuses to run on a machine where the app is installed or starts when you sign in, because the installer keeps one install per account and the check would move yours, and its uninstall removes that setting. `scripts/check_installer_cases.py` runs the cases that check cannot make (the folder named another way, links, read-only files, a program left running, files held open while the old program is put back, Setup killed or cancelled half-way) on a small installer it builds from the same script under another AppId, so it runs on any Windows machine with Inno Setup, the app installed or not; `-k WORDS` runs only the cases whose names hold them. CI runs it on every build too.

A module that PyInstaller cannot find by following imports must be listed under `hiddenimports` in `esolog-tail.spec`, and a new data folder under `datas`, with an entry for each of its tables in `TABLES` in `src/self_check.py` (a unit test asks for one).

On Linux the same PyInstaller command builds `dist/esolog-gui/`, which CI packs into the release tarball. Build on the oldest distribution you want to support, with Qt's X11 and Wayland libraries installed (the package list is in the workflow file): PyInstaller bundles the ones it finds.

### Signing the Windows files

CI signs the installer and `esolog-gui.exe` of every release, and the uninstaller the installer leaves (`unins000.exe`, from the first release after 0.88.0), as **FlatMap IT Pty Ltd**, with Azure Artifact Signing (the account `flatmapit` in East US, its certificate profile `esologtail`). The key stays with Azure. The `sign-windows` job of `.github/workflows/build-installers.yml` says why it is a job of its own, and `check-signed-windows` then checks the first two signatures, runs the update check on the signed installer and checks the signature of the uninstaller that leaves. The release job takes only the signed files.

Inno Setup makes the uninstaller while it compiles, so `sign-windows` compiles twice: the first compile writes the uninstaller to a folder and stops, that file is signed, and the second compile packs it. `/DSignedUninstallerDir=<folder>` asks for this, and `SignedUninstaller` in `installer/esolog-gui.iss` has the reasoning. A build without it, on your machine or for a pull request, compiles once, and its uninstaller is not signed.

GitHub and Azure are set up to trust each other, with no password stored on either side:

- The repository's `release-signing` environment takes jobs of `v*` tags and of `main` only. It holds two secrets, `AZURE_CLIENT_ID` and `AZURE_TENANT_ID`, which name the Entra app `esolog-github-signing`. They are identifiers, not keys.
- The app's federated credential accepts one subject: this repository, by name and by id, in that environment. The repository must therefore send the subject with the ids in it (`use_immutable_subject`): `gh api repos/{owner}/{repo}/actions/oidc/customization/sub` shows it.
- The app has one role, *Artifact Signing Certificate Profile Signer*, on the signing account.

To try the signing without a release, start the workflow on `main` by hand (`gh workflow run build-installers.yml --ref main`). It signs and checks as a release does and publishes nothing. Do so after a change to either job, since a pull request signs nothing.

The company's identity validation in Azure expires in early 2029 and has to be renewed before then, on the account's *Identity validations* page. A signature made before that stays good, because it has a time stamp.

### macOS

No release carries a macOS build yet (issue #32). CI builds the app for every pull request, ad-hoc signed, and starts it on each hosted macOS; signing and notarization, which a release needs, are not built.

On a Mac the same PyInstaller command also builds `dist/ESO Log Tail.app`, for Apple Silicon:

```sh
pip install -r requirements.txt -r requirements-build.txt
python scripts/generate_gear_data.py
python scripts/create_icon.py
python -m PyInstaller esolog-tail.spec --noconfirm

# The checks CI runs on the bundle
python scripts/check_macos_stamps.py "dist/ESO Log Tail.app"
ESOLOG_TAIL_SELF_CHECK=1 "dist/ESO Log Tail.app/Contents/MacOS/esolog-gui"
python scripts/smoke_macos.py "dist/ESO Log Tail.app/Contents/MacOS/esolog-gui"
```

- **A bundle built on your Mac is for your Mac.** It carries the Python that built it, and Homebrew's Python and OpenSSL are made for the macOS they were installed on. `check_macos_stamps.py` lists the oldest macOS each binary was built for and fails such a bundle; that failure is expected locally. CI builds with `setup-python`'s Python, which is made for old systems. PySide6's own binding libraries are stamped macOS 26 whatever builds them; the script prints them and does not fail on them, because the tests and the smoke test on the oldest runner are their check.
- **It is not for handing out.** Its signature is ad-hoc, so Gatekeeper refuses it on any Mac that downloads it.
- **The minimum macOS** is `LSMinimumSystemVersion` in the spec. It is the oldest macOS on which CI runs the suite and starts the app (the `build-macos` and `smoke-macos` jobs), and it moves only with them.
- **The data check** (`ESOLOG_TAIL_SELF_CHECK=1`, see [Building](#building)) runs on the downloaded app on each macOS, before the smoke test.
- **The smoke test** starts the app for 20 seconds with a scratch `HOME` whose config names the fixture log, so it reads nothing in your `~/Documents` and touches no real settings. It passes when the app is still up, has written its `crash.log`, and that names no crash.
- **The icon** is the same d12 on a rounded-square plate (`render_mac` in `scripts/create_icon.py`): macOS puts an icon that does not fill the rounded square on a grey plate of its own.
- **The zip** is made with `ditto -c -k --sequesterRsrc --keepParent`, which keeps the bundle's symlinks and signature; `zip` does not.

## Refreshing game data after an ESO patch

First see what the update broke. `scripts/check_data_staleness.py` reads a folder of logs (the app's split folder by default, `--dir` for another; about three minutes for 11 GB with `--workers 12`) and reports, game version by game version, the set ids, armor and weapon ids, bar icons and ESO-Hub set links the logs name and the bundle does not know, the sessions in which the app's status line would speak, and every id the app depends on (tracked effects, the build-issue rules, class passives and masteries, werewolf, Bone Goliath and Blood Scion, companion, Fatecarver and cast ids, and those credited DPS reads) that appeared on the previous game version and in no session of the newest: a candidate for an id the game renumbered. Food is only hinted at there (effects with a food-style icon on a player with no listed food), as in `generate_food_buffs.py --check-log`. It changes nothing.

```cmd
python scripts\check_data_staleness.py --workers 12
```

ZeniMax and its licensors own the game's files, maps and 3D models (meshes), and the source models and artwork behind them. The [MIT License](../LICENSE) covers none of these; the [README](../README.md#license) links the game's terms. Tables built from UESP, LibSets, LibFoodDrinkBuff and ESO-Hub are credited in the README.

The app bundles game data that goes stale when the game changes. Each table has a script in `scripts/` that rebuilds it:

```cmd
:: Ability and death-recap icons from your installed game (needs UESP's
:: EsoExtractData and Pillow; see the script's header for the paths it looks
:: for). About 2.5 minutes.
python scripts\extract_ability_icons.py --check-log "%USERPROFILE%\Documents\Elder Scrolls Online\live\Logs\Encounter.log"

:: The trials' and arenas' art, a strip of each one's loading-screen painting
:: (same needs; under a minute). A new trial or arena first gets a line in the
:: script's INSTANCES table: its zone id, its name and its painting's file
:: name. --sheet writes one picture of every strip, to check them by eye
python scripts\extract_instance_art.py --sheet build\instance-art.png

:: The walls of the game's maps as lines, traced from the map art, and flat
:: grey pictures of the maps where groups fight (same needs,
:: and numpy, OpenCV and Pillow at pinned versions from a file of their own,
:: which the app and CI do without). Only new and changed maps are traced: seconds when
:: there are none, a minute or two for a new zone. After a change to the tracer,
:: --all does every map in about a quarter of an hour. Look through the pictures it writes to build\map-outlines\ for a floor
:: plan traced as a painted map or the other way round, give that map a line in
:: the script's SORTED table and run again. A map that is new in the client
:: gets a grey picture; --shade <map> gives one to another map, --shade alone
:: makes them all again after a change to scripts\map_tracer\shade.py
pip install -r requirements-maps.txt
python scripts\extract_map_outlines.py

:: The trial bosses' rooms from the game's 3D models, for the ground of a
:: replayed fight (same needs as the maps; UESP's extractor also brings the two
:: libraries that read the models). First where players stood, from your split
:: logs, then the pictures: one to fifteen minutes a room and 3 to 10 GB of
:: memory, so two hours or so for all of them, two at a time. Name rooms to draw
:: only those. A new trial's rooms each get a line in
:: scripts\boss_rooms\rooms.py. The report says how many of the players' places
:: lie on each room's floor; look at the pictures
python scripts\extract_boss_rooms.py --places D:\esologs\splits
python scripts\extract_boss_rooms.py

:: Where the game's zones, maps and rooms lie in its world, which puts the raid
:: addons' markers on the positions window's map (needs UESP's EsoExtractData;
:: about 15 to 20 seconds, or one to two and a half minutes with 3 GB of temporary
:: files when the client has moved a table). Then hold the table's map sizes
:: against your split logs (no client; the app's split folder, or name one; one
:: to two minutes for 40 GB with 12 workers). It lists each map whose size the
:: logs contradict, with the size they give, and exits 1 when there is one or
:: when a log could not be read
python scripts\extract_map_world.py
python -X utf8 scripts\check_map_world.py

:: What the app's tables do not know of the raid marker addons installed here:
:: a version another than a reader was written for, an Elms Markers icon or M0R
:: Markers texture number past the app's, a Crutch Alerts set with no rule, one
:: the app knows that is read no more, a boss health for hard mode that is
:: another, or a default that has changed. No client and no logs, under a
:: second; exits 1 when there is something. Run it after an addon's update too
python -X utf8 scripts\check_addon_markers.py

:: ESO-Hub skill, set and scribing link maps, from ESO-Hub's sitemaps (network access)
python scripts\generate_esohub_links.py

:: Set names from your installed game, and a check of every bundled name
:: against it (needs UESP's EsoExtractData; about 20 seconds). It lists each
:: name that differs from the game's and exits 1 when there is one; run it
:: first, then the scripts below whose tables it names
python scripts\check_client_names.py --write-sets

:: Gear set data: names from the game (the step above), set types from
:: LibSets_SetData.xlsm in data/gear_sets/ (drop in a new one when LibSets
:: publishes it)
python scripts\generate_gear_data.py

:: Class skill line and Class Mastery passives by ability id, for the skill
:: lines and masteries beside a class, from UESP's player skill table (network
:: access; or --from a reply of theirs already saved)
python scripts\generate_class_passives.py

:: Every active skill of the six weapon skill lines by ability id, for the
:: build-issue rule that spots a weapon skill on a bar holding another weapon,
:: from UESP's player skill table (network access; or --from a reply of theirs
:: already saved)
python scripts\generate_weapon_skill_lines.py

:: Poison names for the build window, from UESP's item database (network access)
python scripts\generate_poison_names.py

:: Food and drink buff ids for the build window, from the LibFoodDrinkBuff addon
:: (your installed copy, else its ESOUI download)
python scripts\generate_food_buffs.py

:: Weapon types (inferno staff, dagger, shield, ...) for the build window and
:: the healer role, from UESP's item database (network access; or --from a
:: reply of theirs already saved)
python scripts\generate_weapon_types.py

:: Armor weights (light, medium, heavy) for the build window, from UESP's item
:: database (network access)
python scripts\generate_armor_weights.py

:: Player skills' target kinds (area or single target) for the kinds of damage
:: in the death recap and build windows, from the UESP skill table the esobuild
:: export caches under build\esobuild-assets\sources (no request; --fetch makes one)
python scripts\generate_ability_targets.py

:: What each set does for penetration and critical damage, for the build
:: window's two sections, and every set's bonus text, from UESP's set summary
:: (network access; or --from a reply of theirs already saved)
python scripts\generate_set_offense.py

:: The set behind a Major or Minor buff (Roaring Opportunist's Major Slayer),
:: by the buff's ability id, from your split logs and the bonus text above (no
:: network; the app's split folder, or --dir; about two minutes for 36 GB).
:: Review the table it prints before committing data/sets/set_buffs.json
python scripts\generate_set_buffs.py

:: The values credited DPS uses against the bonus texts above (no network, no
:: logs, under a second). A buff that kept its id and changed its number is
:: noticed only here; the second list it prints is for reading in the game
python scripts\check_credit_values.py

:: How long each of those buffs and debuffs runs, from your split logs (no
:: network; the app's split folder, or --dir; about a minute for 13 GB with
:: --workers 10). It also lists ids with the name of such a buff that
:: src\credit_table.py does not know: a new set or skill that gives one
python scripts\generate_effect_times.py
```

The scripts that ask UESP send one trimmed request each; please do not run them in a loop.

Last, stamp the bundle with the game version it now matches. `data/version.json` holds that version, the date and each table's own date; the app compares the version with the one every logging session's `BEGIN_LOG` line names and shows an amber line in the status bar when the log is newer, and About lists the dates. The unit tests run `--check`, so a refreshed table whose stamp was forgotten fails them.

```cmd
:: The version as the client's log writes it, or --log <a log written today>
:: to read it from that log's BEGIN_LOG line
python scripts\stamp_data_version.py --game-version eso.live.12.2
```

After a patch, `python scripts\generate_food_buffs.py --check-log <path to Encounter.log>` lists food-style effects in a recent log that the bundled table does not know yet, so a new food is noticed before it reads as "no food" in the build window.

The icon step is also packaged as the `refresh-ability-icons` skill for Claude Code users of this repository. The icon script reports which icons were added or removed and, with `--check-log`, verifies that every ability slotted in that log has an icon.

## Exporting game data for esobuild.com

[esobuild.com](https://esobuild.com) shows the game's ability icons and names each build by its class skill lines, so it needs the icons under the game's file names and tables keyed by the game's ids. `scripts/export_esobuild_assets.py` builds both into one zip after a patch: every `ability_*` icon at 64 px, an ability table (game ability id to name, icon, skill line and type), the skill lines, the mundus boons and the sets with their ESO-Hub pages.

```cmd
:: The ESO-Hub maps the bundle copies (network access)
python scripts\generate_esohub_links.py

:: Tables and checks only: no icons extracted, nothing written. About 15 seconds.
python scripts\export_esobuild_assets.py --update u51 --dry-run

:: The bundle, in build\esobuild-assets\. About 3 minutes. --previous lists what
:: the patch added, removed and changed.
python scripts\export_esobuild_assets.py --update u51 --previous <the last bundle.zip>
```

`--update` is the site's tag for the update the client is on; it is never guessed. The client version in the bundle's manifest comes from the game's own build stamp. Icons come from the installed game, as for the app's own icons. Abilities and sets come from [UESP's ESO log export](https://esolog.uesp.net) (CC-BY-SA 2.5): four requests per run, a few seconds apart, with the replies kept under `build\esobuild-assets\sources\` and reused for a day, so further runs ask UESP nothing; if UESP refuses a request the script stops and does not retry. `--check-fixtures <folder>` runs the site's hand-over checks against its fixture files, and `--check-log <Encounter.log>` compares the tables with what the client itself logged, which shows whether UESP has caught up with a new update.

The bundle is not committed. It is published as a release asset under a tag of its own, `esobuild-assets-<update>-<date>`, created with `gh release create ... --latest=false`: the app's Stable channel reads the repository's latest release, which must stay an app release, and its Beta channel reads the newest releases and counts only tags of exactly `vX.Y.Z`. The steps are packaged as the `export-esobuild-assets` skill.

## Documentation

Two documents are built from the app and the code rather than written by hand, so that they cannot drift:

- **User guide screenshots** (`docs/screencaps/`, shown in `docs/user-guide.md` and the README): `python scripts/capture_screenshots.py --log <a split log> --hide-names --out <a folder outside the repository>` draws the app offscreen over that log, under a scratch config, and writes the PNG files there. Look at every picture, then copy the ones a change touched into `docs/screencaps/`: `--hide-names` covers every player but the one who wrote the log, whose handle stays, and the script refuses to draw a real log's names into the repository without it. A run draws all of them (every one but `before-first-fight.png`, which is taken by hand, and the `fight-list-*.png`, which `python scripts/capture_screenshots.py --fight-list` draws on Windows in the installed app's look, over made-up fights, and `replay-isometric.png`). A veteran trial split log with a death and taunts gives the pictures the guide describes; `--boss` picks the fight. The README's first picture, `replay-isometric.png`, comes from a kill in the log, always with **Hide names** on: `python scripts/capture_screenshots.py --replay --log <a split log> --boss Nahviintaas --dark`. Rerun it when a screen changes. Three things to see to first. A split log ends in `END_LOG`, over which the status bar says that logging is off: draw from a copy without that line, made just before the run, of a split log of more than 64 MB (the app dates a smaller one by its own lines, and a larger one by the file's time). The offscreen screen is 800 px high, which cuts Settings short: give it a larger one with `QT_QPA_PLATFORM=offscreen:configfile=screen.json`, a file in the folder the command runs in, named without a path, that holds `{"screens": [{"name": "tall", "x": 0, "y": 0, "width": 1920, "height": 1080, "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}`. And `--split-dir <a folder outside the repository with a copy of the log>` gives the Instance tab its split log's line and the *Files and splits* page its folder. The pixelated names differ from run to run, so copy only the pictures that changed for another reason. The home page shows some of the same pictures, so rerun `build_social_card.py` (below) when `main-window.png` changes.
- **Home page** (`site/`, published by GitHub Pages at https://esologtail.com/): `site/index.html` is written by hand, with `{{version}}` and the download links as placeholders. `python scripts/build_site.py` fills them from the latest GitHub release (the Stable one), adds a smaller line naming the newest beta when one is newer, and copies the page, its favicon and social card, and the screenshots it uses from `docs/screencaps/` into `_site/` (not tracked); `--release-json <file>` (and `--releases-json <file>` for the beta line) builds from saved releases for work offline, and `--site-url` changes the absolute URLs if the site ever moves. `.github/workflows/pages.yml` runs it and deploys `_site/` after a change to the page's sources on `main`, after every *Build Installers* run of a tag (a new beta), when a beta is made Stable or pulled (`scripts/promote_release.py` starts it, since the `github-pages` environment deploys from `main` only and a release event would run on the tag), and on request (`gh workflow run pages.yml`). The repository's Pages source must be *GitHub Actions*. `python scripts/build_social_card.py` draws `site/social-card.png` (1280×640, the picture a pasted link unfurls with, and the file to upload as the repository's social preview under Settings → General) and `site/favicon.png` from the icon and `docs/screencaps/main-window.png`; rerun it when the main-window screenshot changes, and commit both files.
- **The home page's film** (`site/replay-film.mp4`, issue #677) is a fight's replay as the positions window plays it, in the dark theme and the installed app's look: `python scripts/capture_replay_film.py --log <the split log of a Xoryn kill>` writes it and the still shown before it plays, `site/replay-film.webp`, on Windows, in under two minutes. It needs [ffmpeg](https://ffmpeg.org/) on the PATH or named by `--ffmpeg`, which the app does not: `pip install imageio-ffmpeg` in an environment of its own brings one. The two shots are of the log the script's head names; another log needs its own `--shot`. Every player's name is hidden, the log's writer's too, and the script stops at a picture that shows one. Look at the film all the same before you commit it. Each new one adds up to 2 MB to the repository for good, so make it again only when the replay's look has changed.
- **The home page's address** (`esologtail.com`, issue #676) is decided by settings outside the repository, all in the maintainer's accounts:
  - *GitHub, the repository's Pages settings*: `esologtail.com` is the custom domain. A `CNAME` file would do nothing, since GitHub ignores one for a site that a workflow publishes.
  - *GitHub, the account's own Pages settings*: the domain is verified, so that no other account can publish on it. The TXT record `_github-pages-challenge-brainsnorkel.esologtail.com` proves it and has to stay.
  - *Cloudflare, `esologtail.com`*: the A and AAAA records are GitHub Pages' four IPv4 and four IPv6 addresses and `www` is a CNAME to the domain, all proxied. The encryption mode is **Full**. Visitors get Cloudflare's certificate; GitHub may have none for a domain behind the proxy, which Full (strict) would refuse, and Flexible goes round in a circle once GitHub enforces HTTPS. **Always Use HTTPS** is on.
  - *Cloudflare, `xop.co`*: a redirect rule sends the site's first address, `https://xop.co/eso-live-encounterlog-sets-abilities/<path>`, to `https://esologtail.com/<path>` with the query kept, and the address without its last slash, as pictures print it, to the home page. GitHub redirects it as well once the custom domain is set, always with a 301; the rule answers first, goes straight to HTTPS and lets the status be chosen. Pictures copied by versions up to 0.87.0, posted links and the four links inside the buff paper's PDF carry the old address, so it has to redirect for good.

  To move the site again, in this order: take any redirect off the new address, put a rule with a 302 on the old one, and only then set the custom domain. With a redirect still on the new address, each address sends visitors to the other. Without the rule on the old one, GitHub sends its own 301 from it as soon as the domain is set; a browser may keep that, and going back would then trap whoever has it. Make the rule a 301 once the move has settled.
- **Research papers** (`site/research/`, published under the home page's address): a paper is a folder holding its page, `index.html`, and its PDF, and is served at the same path, so `site/research/group-buff-values/` is https://esologtail.com/research/group-buff-values/. `scripts/build_site.py` fills the home page's placeholders in every other `.html` file under `site/` too (a paper's page uses `{{site_url}}` for its canonical link and its link preview, and an unknown placeholder in any page stops the build, naming the page) and copies every other file as it is; a file or folder whose name starts with a dot is left out. A page that has to show two opening braces as text writes them as `&#123;&#123;`, which the build leaves alone. Whatever can refuse a build is checked before `_site/` is touched, so a refused build leaves the last one whole. A paper's page brings what it needs with it: its styles and figures inline, the system's fonts, no script, and nothing fetched from another server, which `tests/unit/test_site_build.py` holds every page under `site/research/` to, along with carrying no at sign outside its style rules, since no player is named in anything published. `site/research/index.html` only leads to the home page's Research section, where each paper has its entry. The first paper, *Which ESO PvE group buffs and debuffs add the most DPS?*, is built from `research/group-buff-values/`: the paper's text and the scripts that build the page from it (`paper/`), the survey's tools, and the survey's results (`out/`). Its [README](../research/group-buff-values/README.md) says how to build the paper and how to run the survey again, and `paper/README.md` there how to publish a revision: the source, the page and the PDF change in one pull request. The encounter logs, the scans made from them and every table with a row per player, per fight or per log stay on the machine that holds the logs, and `.gitignore` names them; the logs' folder and the salt of the players' keys come from that machine too (`local_inputs.py`), never from a script. `tests/unit/test_paper_source.py` holds the folder to that, and to the page: it builds the paper from the folder and compares the result with the published page, byte for byte, where numpy and pandas are installed (CI has neither, so there it checks only that the source and the page name the same version). Its `blind-pass/` folder is the exception: the scripts, result files and hashes of version 0.5's preregistered blind pass (issue #344), with a README of their own. The logs and private name maps that pass read are not published, so its scripts cannot be run again from the repository alone. The second paper, *Good choices for ESO Trial Group composition* (`site/research/trial-support-builds/`), has a picture beside its page as well, `illustration.png`, which the page links to and its link preview uses. It was built from the working files of its study, which are not in the repository: its page, its PDF and its picture are replaced together when the paper is revised.
- **Boss flag survey** (`src/boss_units.py`): `python scripts/survey_boss_flag.py <logs dir>` scans a folder of encounter logs and lists every unit the game flags as a boss, by zone, with its health as a share of the largest flagged unit of its fight and the fights it was hit in. A unit well under a tenth of its fight's boss (the Defense Prisms of Xoryn's gauntlet, the Sea Adders of Yandir's fight) belongs in `BOSS_FLAG_ADDS`; rerun it after a new trial.
- **Design notes** (`docs/design.md`): `python scripts/build_design_doc.py` collects the design notes kept in the code. The rule is that the explanation of a hard problem (what the log carries, which data source is trusted, why a rule was chosen after measuring real logs) lives in the docstring of the function or module that solves it, or in a comment block that starts with `# Design: <Title>`, next to the code it has to keep honest. The script's `TOPICS` list names the sources; add an entry for a new problem. The document holds no text of its own, and only the release commit rebuilds it (issue #134): a pull request edits the docstrings and leaves `docs/design.md` alone, so two pull requests never conflict over it. Run the script to preview the result; `--check` says whether the document matches the code, which the Linux build job requires of every tag.

## Other scripts

Local tools, run by hand; each one's docstring has its usage.

| Script | What it does |
|---|---|
| `scripts/check_fight_reread.py` | Checks the fight re-reader (`fight_reread.py`) against the engine on real split logs. Run it after any change to the engine's identity rules, the fight locator or the log format. |
| `scripts/dedupe_splits.py` | Moves byte-identical copies of split logs, which versions before 0.19.0 wrote, to the Recycle Bin (issue #85). |
| `scripts/extract_map_world.py` | Reads from the installed game where its zones, maps and rooms lie in its world, and writes `data/client/map_world.json`, which `map_world.py` puts an addon's marker on the log's map with (issue #532). Run it after a patch; `--pairs` lists the maps that lie over one another and have no floors. |
| `scripts/check_map_world.py` | Holds the map sizes and the rooms' scales of that table against real split logs: a map's places in a log lie on a grid with as many steps as the map is wide, so a wrong size shows without a place whose answer is known. Each map is ok, fails with the size the logs give, or cannot be tested (too wide, too few places), and one that cannot be tested fails all the same when a side with 100 values or more contradicts its size; it exits 1 on a map that fails and on a log it could not read (issue #532). Run it after the extract. |
| `scripts/check_addon_markers.py` | Lists what the hand-written tables of `addon_markers.py` and `crutch_markers.py` do not know of the marker addons installed here: another version, icon or texture numbers past the app's, Crutch Alerts sets with no rule, sets the app knows that are read no more, boss healths for hard mode that are others and defaults that changed. It reads the AddOns folder, and the app's settings to find it when none is named, and exits 1 when there is something (issue #532). Run it after one of the four addons updates. |
| `scripts/survey_fight_opener.py`, `scripts/survey_masteries.py` | Replay a folder of logs through the engine and count who opens fights (issue #159), and which Class Masteries the fight pane shows (issue #149, for `generate_class_passives.MASTERIES_TAKEN`). |
| `scripts/survey_lake.py` | `add` turns a folder of split logs into Parquet tables: every line, the units, gear and fights, and when each effect stood on whom. `query` asks them in SQL, in a second or less for most questions, where a scan of the logs takes half a minute or more. For surveys of what the logs hold; what the app shows of a fight still takes a replay. Needs `pip install -r requirements-survey.txt`. The tables hold players' names: keep them out of the repository. |
| `scripts/splits_dashboard.py` | One web page about the logging player's year, from the same tables and the app's own record of boss fights: evenings and hours, each boss pull by pull, what killed the player, records. For the maintainers, each on their own logs. It names no other player, but it is still a record of one person's evenings: keep it out of the repository. Needs `pip install -r requirements-survey.txt`. |
| `scripts/check_fight_rules.py` | Holds every fight of a set of logs to 27 rules that are true whatever the right figures are: no uptime over 100%, the rows' damage adds up, nobody is dead longer than the fight (issue #390). It reads the replay check's cache, so after a replay check no log is read again. |
| `scripts/check_live_against_review.py` | Reads logs as the app does while the game writes them, from the start and joined half way, and compares every fight with a review of the same log, and the splits' bytes with the log's (issue #390). |
| `scripts/fault_table.py` | Puts the tailer, the splitter, the archiver, the settings, the review and the fight history through real faults in a scratch folder, and says what each did, what the player was told and what was lost (issue #390). |
| `scripts/fuzz_engine.py` | Feeds the engine logs with damaged lines in them and names each place that raised or did not end (issue #390). |
| `scripts/long_run.py` | Runs the window for hours on a growing log: memory, handles, threads, the longest stall of its thread, processor seconds a minute, what the app writes and its thread's time for each fight listed (issue #390, Windows). |
| `scripts/replay_speed.py` | Times the engine on logs as a review or as an attach at start, each run in its own process: MB a second, peak memory, what it keeps, each fight's entry, bytes read and written; `--by-type`, `--profile`, and `--against` another version's `src` for a ratio (issue #390). The replay check's `--speed` uses it (see [The speed](#the-speed)). |
| `scripts/window_speed.py` | Times the window's start on a log, its longest stall, and showing the largest fight, each player-window tab and the positions window (issue #390). |
| `scripts/list_speed.py` | Times one new fight on the fight list alone as it grows to thousands of fights, in blocks of a given size (issues #390, #496). |
| `scripts/worst_case.py` | `survey`: the logs' largest sessions and fights and their fights a day, by counts; `scale`: each fight's time against the units present (issue #390). |
| `scripts/banner_cost.py` | Times the score banner's text recognition on a picture: PowerShell's start, each read, and their processor time (issue #390, Windows). |
| `scripts/code_shape.py` | The shape of `src/`: code, docstring and comment lines, the longest functions and their branches and nesting, the largest classes, imports between the app's modules and their cycles, functions nothing or only tests refer to, and bodies repeated word for word. Its definitions are #328's, so its figures compare with that review's (issues #328 and #390). |
| `scripts/maintenance_facts.py` | The project's upkeep outside the code: the tracked folders nothing uses and who names each script (`unused`), the remote branches and worktrees (`branches`), the open issues (`issues`), the merged pull requests' time to merge, their lists of choices and the on-open review's findings with how each was answered (`pulls`, `--choices` to print the lists), and what the build pins that has an end date (`calendar`). `issues` and `pulls` need the GitHub CLI (issue #390). |
| `scripts/simulate_eso_logging.py` | Copies a log into another file a few lines at a time, as the game writes it, to try the tailing without playing. |
| `scripts/check_signatures.ps1` | Fails unless each file given is signed by FlatMap IT Pty Ltd, with a time stamp, and Windows finds the signature good. CI runs it on a release's Windows files (see [Signing](#signing-the-windows-files)). |
| `scripts/check_version_details.ps1` | Fails unless each file given names FlatMap IT Pty Ltd as its company, ESO Log Tail as its product, and the version given, in the details Windows shows in a file's properties. CI runs it on the app and the installer of every Windows build. |
| `scripts/changelog_check.py` | The *Changelog* check `.github/workflows/changelog.yml` runs on each pull request (see [Releasing](#releasing)). |
| `scripts/build_release_facts.py` | Prints what stands between a dependency and a release, read the same way each time: the actions each workflow job uses and whether each is pinned to a commit, the repository's rulesets and security settings, and a look back for what nobody asked for: a release file that arrived after its release was published, a tag built twice, a tag off `main`, an advisory for an action in use, recent commits that touch the build, and a download link on the home page that leaves this repository. With `--tag vX.Y.Z` it also prints what that tag's build installed and how old each package was on the day (issue #390; see [docs/security.md](security.md)). It changes nothing. Run it with the monthly dependency check and before a release. |

## Releasing

Every release is first a **beta**; a beta that has been used in real fights for a while with nothing found is made the **Stable** release (issue #134). The app offers Stable by default and every beta on its Beta channel; the home page's buttons name Stable, with a smaller line for a newer beta. `main` stays the only long-lived branch: no release or hotfix branches.

**Cutting a release (a beta)**

1. Each change adds its notes as a fragment, `changelog.d/<issue>-<slug>.md`, under the same `### Added` / `### Changed` / `### Fixed` headings `CHANGELOG.md` uses (or `Deprecated`, `Removed`, `Security`) ([changelog.d/README.md](../changelog.d/README.md)). The *Changelog* check on every pull request asks for one, or for the `no-changelog` label on a change that needs no entry, and refuses edits to `CHANGELOG.md` and `docs/design.md`.
2. On the branch of the last pull request of the release, or a pull request of its own (`main` takes pull requests only), `python scripts/release.py minor` (or `major`, `patch`, or `X.Y.Z`) makes the release commit: the version in `src/version.py`, the fragments gathered under `## [X.Y.Z] - YYYY-MM-DD` at the top of `CHANGELOG.md` and removed, `docs/design.md` rebuilt, committed as `chore: release X.Y.Z`. `--dry-run` shows the notes first; `--trailer "<line>"` (repeatable) ends the commit message with that line, a co-author for instance, and `--date` sets the release date (today by default). A release with only *Fixed* or *Security* entries is a patch.
3. Once that pull request is merged, `python scripts/release.py --tag X.Y.Z --push --watch` tags its merge commit after the release job's own tag checks (and its own: the design notes current, no fragment left in `changelog.d/`), pushes the tag, follows the run and checks that the beta came out as a pre-release with its three files while Stable stayed where it was. `--dry-run` runs the checks and makes nothing; without `--push` it makes the tag and prints the push command. The script follows the run with `gh run watch`, which also stops when one of its own requests to GitHub fails; the script then asks the run itself how it stands, and follows it again while it is still running. If it says that the run could not be followed, the run may still be building: `python scripts/release.py --tag X.Y.Z --watch`, without `--push`, follows the run of a tag that is already on origin and checks its release, and makes no tag. Its checks are those of a beta that has just come out, so a release that was made Stable since is reported as not a pre-release (and, while it is the newest Stable, as the latest release), and the script ends with status 1. If it says that the tag is here and not on origin, do not push that tag by hand: it was never pushed, or it was deleted on origin after a run that failed, and the two look the same. `git tag -d vX.Y.Z` and then `--tag X.Y.Z --push --watch` makes it again with every check.

A fragment that reaches the release branch after the release commit (with a merge of `main`, which the branch needs before it can merge) would ship its change in this release and its note in the next. The *Changelog* check and `--tag` both refuse that; revert the release commit and run step 2 again.

The tag runs `.github/workflows/build-installers.yml`: a Windows job (the tests, then the installer and the portable zip, once the built app has read all its bundled data) and a Linux job (the tests, then the tarball, after the same data check and a start-up smoke test under xvfb) side by side, then the two jobs that sign the Windows files and check them (see [Signing](#signing-the-windows-files)), then the release job, which needs them all. The macOS jobs do not run for a tag. A failure in any of them stops the release. A tag whose design notes lag the code fails at the start of the Linux build (`scripts/build_design_doc.py --check`). The release job first runs `scripts/release_guard.py`, which refuses a tag that is not `vX.Y.Z`, does not match the tagged commit's `src/version.py`, or is not on `main`; then it publishes the three files as a GitHub **pre-release**, with notes generated from the previous `v*` tag. A pre-release is never GitHub's latest release, so Stable users and the home page's buttons do not move.

To run the workflow without releasing, push a branch and start it by hand (`gh workflow run build-installers.yml --ref <branch>`); the release job only runs for tags. Pull requests to `main` run the builds too.

**Making a beta Stable**

`python scripts/promote_release.py --candidates` lists the betas newer than Stable and what each still lacks. A beta may be made Stable once it is newer than the Stable release and carries all three files, was published at least 48 hours ago, has been used live in at least one session with fights, and no issue labelled `regression` affects it. A regression issue names the version that brought the fault in, as the first `X.Y.Z` in its title (`Regression in v0.27.1: …`); it marks that version and every later one released before the issue was closed, and one whose title names no version blocks every beta until it does. Then:

```
python scripts/promote_release.py vX.Y.Z --used-live --dry-run   # the checks and the notes
python scripts/promote_release.py vX.Y.Z --used-live
```

The script rewrites the release notes as the changes since the previous Stable release, turns the pre-release into a full release, marks it latest, checks that `/releases/latest` names it, and starts the Pages workflow. `--force "<reason>"` makes a beta Stable before it meets the time, live-use and regression rules (a crash fix that cannot wait two days); the reason goes into the notes. Nothing overrides the first rule: a beta older than Stable, or one missing a file, is never made Stable.

A fix for Stable goes through `main` like any other change: merge it, cut a beta, run it once, then make it Stable with `--force`. If the Stable release itself is bad, `python scripts/promote_release.py --demote vX.Y.Z` pulls it: it becomes a draft again, which neither channel nor the home page shows, and the previous Stable release is latest again. Installs that already updated keep it; `gh release edit vX.Y.Z --draft=false --prerelease` publishes it again as a beta.

Sessions may point out a beta that qualifies; only the maintainer's word makes one Stable. `.github/workflows/stable-reminder.yml` runs `python scripts/promote_release.py --remind` every Monday, which opens an issue when a beta that meets the time and regression rules has waited more than 14 days.
