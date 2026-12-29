---
name: refresh-ability-icons
description: Re-extract ESO ability icons from the installed game files and convert them to PNG for the app's ability bars and death recaps. Use after an ESO patch, when a new skill shows as text instead of an icon, or when asked to refresh/update/regenerate the ability icons.
license: MIT
compatibility: Windows only. Needs an installed ESO client, UESP's EsoExtractData v0.53+, and Pillow (requirements-build.txt).
metadata:
  author: eso-log-tail
  version: "1.0"
---

Refresh the bundled ability icons from the live game data.

The encounter log names each ability's icon (`ABILITY_INFO ... "/esoui/art/icons/ability_arcanist_002_b.dds"`), and the app resolves that basename to `data/icons/abilities/<basename>.png`. Three icon families are bundled: `ability_*` (player skills, shown on the ability bars), `death_recap_*` (what monster attacks use, shown in death recaps) and the skill icons an update named after itself, `u<NN>_ability_*` (Update 50's werewolf skills, Crypt Transfer). Single icons from other families that a slotted skill uses are listed in the script's `DEFAULT_STEMS` (Rampage's achievement icon). The fourteen class icons drawn beside the players' names come along: the keyboard interface's `class\class_*.dds` for the light theme and the gamepad interface's `class\gamepad\gp_class_*.dds` for the dark one (issue #509). The PNGs come from the game's `depot\eso.mnf` via `scripts/extract_ability_icons.py`; nothing is downloaded from any website.

**Prerequisites** (check before running)

1. ESO is installed and patched to the current live version (Steam/Zenimax launcher has finished updating). The script reads `depot\eso.mnf`; it never writes to the game folder.
2. `EsoExtractData.exe` (UESP, v0.53+) is available: default `D:\extract-eso\EsoExtractData.exe`, or set `ESO_EXTRACT_DATA`, or pass `--extractor`. Download: https://en.uesp.net/wiki/ESO_Mod:EsoExtractData
3. Pillow is installed: `pip install -r requirements-build.txt`.
4. Quote every path that contains a space (the user's home folder does).

**Steps**

1. Preview what will be extracted (no extraction, ~5 s):

   ```cmd
   python scripts\extract_ability_icons.py --dry-run
   ```

   Expect roughly 2,020 icons (about 1,800 `ability_*.dds`, 160 `death_recap_*.dds`, 66 `u<NN>_ability_*.dds`, the `DEFAULT_STEMS` and 14 class icons; the dry run counts the client's: 2,023 on the client of 2026-10-20 before the class icons, 2,048 with them on the client of 2026-11-10, against 2,037 in the bundle of 2026-10-20 with the class icons added) grouped into a few dozen `-s/-e` ranges. If the count is zero or the eso.mnf path is wrong, fix `--eso-dir` / `ESO_INSTALL_DIR` before continuing.

2. Extract and convert (2-3 minutes; icons land in `data/icons/abilities/`, 64 px by default, the game's own size):

   ```cmd
   python scripts\extract_ability_icons.py --check-log "%USERPROFILE%\OneDrive\Documents\Elder Scrolls Online\live\Logs\Encounter.log"
   ```

   `--check-log` is optional: it scans a log and reports any icon slotted on a player bar that has no PNG (exit code 2). The app has shipped 64 px icons since issue #77 (a text size up to 200% draws them up to 72 px); do not pass a smaller `--size`.

3. Read the summary the script prints:
   - `manifest: N icons; vs previous: +added -removed ~changed` — added icons are the new skills from the patch; removed ones are abilities the game dropped. A large "removed" count usually means the wrong `eso.mnf` was read.
   - `converted N icons ... FAILED` — a failed conversion means Pillow could not decode a DDS; report the filename rather than retrying.
   - `check-log: ... 0 without a PNG` — bars in that log are fully covered.

4. Spot-check one added icon visually (open the PNG) and make sure `data/icons/abilities/manifest.json` records the new eso.mnf modification date.

5. Refresh the trials' and arenas' art in the same sitting (under a minute, same extractor and game files), before the stamp of step 8, which dates it:

   ```cmd
   python scripts\extract_instance_art.py --sheet build\instance-art.png
   ```

   - It rewrites `data/art/instances/<zone id>.jpg` and `manifest.json`, and exits 1 when a line of its `INSTANCES` table found no painting. It never removes the art of a line it could not extract.
   - **A new trial or arena** needs one line in `INSTANCES` first: its zone id (the `ZONE_CHANGED` line of a log from inside it, or the client's en.lang table 162658389), its name, and its loading screen's file name without `.dds`. The file names follow no rule (Sanctum Ophidia is `loadscreen_serpenttrial_01`), so find it in the file table: `EsoExtractData.exe <eso.mnf> <scratch>\ -k -m <scratch>\mnf.txt`, then search `mnf.txt` for `loadingscreens`. Use the plain painting, not its `_veteran` copy.
   - Open the sheet and look at the new strip. When its subject is cut off, give the line a fourth value, the focus, from 0 (the painting's top) to 1 (its bottom), and run again with `--only <zone id>`.
   - Until its line exists the app draws that instance's header plain, so nothing breaks in the meantime. The unit test `test_every_trial_and_arena_the_app_names_has_a_line` fails when `trial_result.TRIAL_NAMES` gains a raid the table lacks.

6. Refresh the outlines and the grey pictures of the game's maps, also before the stamp. It needs numpy, OpenCV and Pillow at pinned versions, from a requirements file of their own, and stops at other versions:

   ```cmd
   pip install -r requirements-maps.txt
   python scripts\extract_map_outlines.py
   ```

   - It traces only the maps whose tiles are new or changed, so it takes seconds when there are none, and a minute or two for a new zone. It rewrites `data/maps/outlines.json`, which the app bundles, and `data/client/map_art.json`, the tiles' hashes, which it does not.
   - It also makes a flat grey picture, about 6 KB in `data/maps/shades/<zone>/`, for every map that is new in the client and again for each map there whose tiles changed. The pictures are for the maps where groups fight. If a patch brings a whole overland zone with dozens of delves, delete the files of those maps. A map without one gets it with `--shade <zone>/<map>`, and `--shade` alone makes them all again after a change to `scripts/map_tracer/shade.py`.
   - Look through the pictures it names, `build\map-outlines\<date and time>\changes-*.jpg`: each map's art, its outline before and its outline now (on its grey picture when it has one), with the kind it was traced as. Look for a floor plan on parchment traced as `painted`, a landscape traced as `plan`, and an outline with nothing in it. For either of the first two, give the map a line in the script's `SORTED` table with the kind it is and run again: only that map is traced. Leave other flaws as they are; no outline is corrected by hand.
   - Read its report. On every run five maps "could not be extracted and have none" (the extractor cannot reach them) and two "lack some of their tiles". A map that "kept its old outline" because it could not be extracted, failed or came back without a wall is asked again at the next run, and makes the script exit 1. One that came back without a wall is in the pictures, marked NO WALLS FOUND: if its art truly has none, take its line out of `data/maps/outlines.json` and run again.

7. Read again where the game's zones, maps and rooms lie in its world, also before the stamp, and hold the result against real logs. The table puts the raid addons' markers on the Fight replay's map (same extractor and game files; about 15 to 20 seconds, or one to two and a half minutes with 3 GB of temporary files when the client has moved a table):

   ```cmd
   python scripts\extract_map_world.py
   python -X utf8 scripts\check_map_world.py
   python -X utf8 scripts\check_addon_markers.py
   ```

   - The first rewrites `data/client/map_world.json`. Read its report: when a table was not where it was last seen, it names the number to put in the script's `LAST_SEEN`.
   - The second needs no client. It reads the app's split folder (or the folder, list or log named; one to two minutes for 40 GB with 12 workers), counts the maps whose size in the table agrees with the logs and those that cannot be tested (too wide, too few places), and lists each that fails, with the size the logs give; `--list` gives a line for every map. It exits 1 when a map fails. A map is judged by the logs of the newest game version that has enough of its places, so play a map the patch changed before trusting an "ok" from older logs, and do not give a failing map a line in `KNOWN` without the reason and the evidence.
   - The third needs neither. It reads the installed marker addons (Elms Markers, M0R Markers, Breadcrumbs, Crutch Alerts) and exits 1 when one has a version another than its reader in `src/addon_markers.py` or `src/crutch_markers.py` was written for, an icon or texture number past the app's, a set with no rule, one the app knows that is read no more, a boss health for hard mode that is another, or a default that changed. Each line it marks names what to look at; it is worth running after an addon's update too, patch or not.

8. Stamp the bundle, so `data/version.json` carries the new manifests', the outlines' and the map table's dates and the game version the icons came from (the unit tests fail until it does; any later run of an extraction script that changed something needs the stamp again):

   ```cmd
   python scripts\stamp_data_version.py --log "%USERPROFILE%\OneDrive\Documents\Elder Scrolls Online\live\Logs\Encounter.log"
   ```

   `--log` reads the version from the log's last `BEGIN_LOG` line, so use a log written by the patched client; `--game-version eso.live.12.2` names it directly.

9. Commit `data/icons/abilities/` (PNGs + manifest.json), `data/art/instances/`, `data/maps/outlines.json`, `data/maps/shades/`, `data/client/map_art.json`, `data/client/map_world.json` and `data/version.json` together with a `changelog.d/` fragment naming the ESO update, and the PyInstaller spec must keep bundling `data/icons/abilities`, `data/art/instances`, `data/maps` and `data/client/map_world.json` (see `datas` in `esolog-tail.spec`).

**Notes**

- Scribed (Grimoire) skills log a normal icon (`ability_grimoire_<weapon>.dds`) but append three extra quoted fields after the two flags (focus/signature/affix script names, e.g. `...,F,T,"Magic Damage","Assassin's Misery","Berserk"`). Parsers must read the icon from field 4, never from the end of the line.
- `EsoExtractData -n <name>` only matches exact filenames and reloads the MNF per run (~3 s), which is why the script extracts index ranges instead. Its `-c` (convert DDS) option does not exist in the v0.53 command-line build; Pillow does the conversion.
- Everything else under `esoui/art/icons` (gear, achievements, ~34,600 files) is deliberately not extracted. `--prefix` names a family to pull and can be repeated; naming any replaces the default families, and PNGs outside the named families are removed from the output folder, so pass `--out` when trying another family. `--stem` adds single icons by name.
- A few abilities use icons from other families (`quest_spirit_001` for Illustrious Healing, some `passive_*` and `achievement_*`); those show as text in a death recap. When `--check-log` reports one slotted on a bar, add its name to `DEFAULT_STEMS` in the script, as was done for Rampage.
