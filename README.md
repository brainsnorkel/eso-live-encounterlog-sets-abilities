# ESO Log Tail

Live fight summaries from Elder Scrolls Online encounter logs, in a desktop app for Windows, with an experimental Linux build. ESO Log Tail watches your `Encounter.log` and, the moment combat ends, shows who was in the group, how each player was built, and how they performed.

Share it as **[esologtail.com](https://esologtail.com/)**, the project's home page.

![The fight replay of a Nahviintaas kill in Sunspire: the mosaic floor of the boss's platform seen at an angle, with a numbered mark for each player and a hexagon for the boss, four of the players with their trails in colour, beside the table of everyone's health; the scrub bar and Play below](docs/screencaps/replay-isometric.png)

*Replay a fight in the boss's own room, drawn from the game's 3D models: here Nahviintaas in Sunspire, in the isometric view. Most trial bosses have their room.*

![Main window: fight history on the left; on the right the buff timeline strip, a fight header, and one row per player with ability-bar icons and gear sets](docs/screencaps/main-window.png)

The **[home page](https://esologtail.com/)** is the short version of this README, with the downloads. The **[user guide](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/user-guide.md)** walks through every screen and setting. The **[design notes](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/design.md)** explain what the log carries and how buffs, taunts, pets, roles, skill lines, icons and set names are worked out. **[Which ESO PvE group buffs and debuffs add the most DPS?](https://esologtail.com/research/group-buff-values/)** is a working paper from the project's own measurements: 406 encounter logs, hit against hit, and the order to bring buffs and debuffs in. The **[guide to credited DPS](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/credited-dps.md)** explains the figure on the app's Credited DPS tab, which credits tanks and healers with the damage their sets and skills add to the others' hits, using that paper's values and the game's own: how one hit is shared out, step by step, how to read the list, and what the figure cannot tell you. **[In ESO: Which tank, healer and support builds typically help a trial group the most?](https://esologtail.com/research/trial-support-builds/)** is a second working paper: what two tanks, two healers and a support damage dealer should wear and bring to a veteran trial, worked out from the hits in 43 encounter logs, mostly of pick-up groups.

## Features

- **Fight summaries as combat ends**: boss or mob name, duration, group DPS, zone, time and deaths, with every fight of the session kept in a history list, grouped by instance, and each completed trial's or arena's vitality, score and time under its last fight. A boss pull says Kill or Wipe, with the boss's health when it ended, and sets the fight against the group's own earlier kills of that boss.
- **Players ranked by boss damage, then all damage**, with role (Tank/Healer/DPS), class and borrowed skill lines or Class Mastery passives, boss DPS beside total DPS, damage share, and resource pools.
- **Builds at a glance**: both ability bars as the game's own icons, scribed skills with their scripts (`Chilling Contingency (Lingering Torment / Intellect and Endurance)`), and every equipped gear set with piece counts. An Infinite Archive fight names each player's Verses and Visions, as far as the log gives them.
- **One window per player**: a player's name, DPS, healing, pen/crit figures, shield and skull each open one window at a tab of its own: Build (gear slot by slot: set, type, quality, trait, enchant, slotted poison; both bars, mundus stone, food and Class Mastery passives), Damage done, Credited DPS (what a tank's or healer's sets and skills added to the others' hits), Healing done (a player's heals, on the others and on themselves, by ability and by player healed), Pen and crit, Resources, Damage taken, Healing received and Deaths. A picker steps through the fight's players on the same tab.
- **Companions on their own row**: a companion out in the fight (Mirri, Bastian, Ember, Isobel, Sharp-as-Night, Azandar, Tanlorin, Zerith-var) sits straight under its owner, marked `↳`, with its own DPS, share and health, its casts per minute, and `Ult ×2` when it cast its ultimate (hover its name for when). Click its name for the companion skills it was seen casting and how often, and its DPS for its damage by ability, target and kind. Its damage is its own, as in Combat Metrics; a setting counts it as the owner's too. See [Companions](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/user-guide.md#companions).
- **Penetration and critical damage against the caps**: a player's Pen and crit tab lists where their penetration and crit damage come from (passives, mundus and Divines, sets at their piece counts, weapon kinds and traits), which group debuffs were on the boss and who applied them with what, and the buffs on the player, then the totals: at full uptime, as the raid lead's spreadsheet would have it, and effective over the fight's damage, as Combat Metrics would show it. Champion Point stars the log cannot see are assumed rows you choose in Settings. Each player's row in the fight carries the result, `p:18199 cd:121%`, their effective penetration and critical damage.
- **DPS the way Combat Metrics counts it**: each figure over its dps time (first hit to last); click a player's DPS for their damage by ability and by target, or the group's for a graph of everyone's dps across the fight; a small mark after each figure says it opens something.
- **What tanks and healers add to the damage**: a tank deals about 1% of a trial boss's damage, but their Major Breach is in everybody's hits. The Credited DPS tab says how much of the group's boss damage a tank's or healer's sets and skills brought, set by set and skill by skill, and how much less the others would have dealt without each. The values are the game's own numbers and those measured for the project's paper on group buffs. See [the guide to credited DPS](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/credited-dps.md).
- **Death recaps**: a ☠ on the row of a player who died opens the last seconds before each death (3 by default, 1 to 10 in Settings): every hit and heal with its source, the health left after it, and whether it was blocked, dodged or absorbed by a shield, with the player's own casts in those seconds, and links to where everyone stood at that moment and to the fight's events around it. Each death, and the whole fight's damage taken, is summed by kind, the splits the Warfare champion point stars act on: direct against DoT, area against single target, Martial against Magical, with the damage types, the healing against the overheal and the overkill; the Damage done tab sums a player's damage dealt the same way.
- **Buff and debuff timeline**: a strip across each fight, buffs above and debuffs below, one row per effect with its uptime. A debuff on the boss is measured over the time the group was hitting it, the rest of its row faded. The Powerful Assault and Major Slayer rows rise and fall with how much of the group has the buff. Hover for who cast what on whom; click a row for each caster's and receiver's share of the fight.
- **Tracked effects you define**: the strip's rows are plain-text rules, `Off-Balance = 45902 62988 on boss`. They start with the group buffs, the taunt on the boss and nine boss debuffs, Major Breach and Touch of Z'en's stacks among them, counted as Combat Metrics counts them. A rule shows when its effect was up, or at `0%` in dark red bold in the group sizes you say it is expected in, so a missing buff stands out in a trial without a dungeon run filling with zeros. Edit them, reorder them, add any effect the log carries, share the rules as text, paste HyperTools trackers, or pick from the Examples list. In a trash pack, boss rules measure the pack.
- **Taunts**: how long each boss had a taunt on it, and the abilities each player taunted with ringed on their bars.
- **ESO-Hub links**: hover an ability icon for its name, click it for the skill's ESO-Hub page; set names open their set pages, and their hover lists the set's bonus lines at the pieces the player wore. Nothing is sent to ESO-Hub until you click.
- **The fight's events in order** on an Events tab: deaths, the bosses' casts and health, big hits, taunt swaps and phases, one row each, filtered by kind, by the search or to the seconds around a moment, with Ctrl+G to mark a row's moment on the DPS graph. **Who** narrows it to one player's actions: every cast they began, with its bar slot, a light attack just before it, its target, how long it lasted and the gap since the skill before, between the events that touched them.
- **Where everyone stood**: the fight replay draws a fight at any moment, held still or played back at 1x to 5x, with each player's health and the bosses and adds. Most trial bosses have a picture of their room under the marks, made from the game's 3D models, seen from above or, in the isometric view, at an angle. **Replay fight** in a fight's header opens it, and so does each death. See [Positions](docs/user-guide.md#positions).
- **Every death of a fight** on a tab beside it: who died when, to what and from whom, how long they stayed down, the killers with the bosses' share, and the companions' deaths.
- **Each instance on a tab of its own**: the trial, arena or dungeon run a fight belongs to, on one page: its result and score banner, each boss's pulls with the kill's time and boss dps, what ended the pulls, the trash, and everyone's pulls, deaths, time dead and build issues. Click a pull for that fight or a name for that player, copy the instance for Discord, or find its split log to upload to a log site (the log holds every name the game wrote, also of players outside your group); a click on an instance's lines in the fight list opens it. A trial or an arena carries a strip of the game's own art on its header in the list and across the top of its page.
- **Search within a fight** (Ctrl+F), including ability icons by name, on the tab on screen; **copy any fight** as text for Discord, or the whole session as a recap of the night, each handle written as `` `@name` `` so the paste pings nobody (or as plain text), and a player's whole build as one picture; **review any log file** without interrupting live monitoring.
- **Accessible**: works from the keyboard, text size from 80% to 200% (Ctrl+= and Ctrl+-), contrast checked in both themes, an optional colour-blind DPS graph, screen reader text for the pages and the painted strip and graph, and Reduce motion, which keeps the taunt rings and the players' icons still. See [Accessibility](docs/user-guide.md#accessibility).
- **Hide names** (Ctrl+H) for screenshots and sharing: every player but you is pixelated in the fight pane and the windows, and reads as `@▒▒▒▒▒▒` in hover text and the copied fight. The pictures here are taken that way.
- **Log housekeeping**: per-encounter split files, automatic archiving of the ever-growing log, and a freshness indicator so you can tell at a glance that logging is on.
- **Zero-friction startup**: finds the log (including OneDrive-relocated Documents folders), replays the current session so the group is complete when you start mid-raid, can start with Windows, and shows an **Update** button in the toolbar when a newer release is on GitHub (checked every 15 minutes, never a pop-up), on the Stable channel by default or on Beta for every release as it is published.

## Installation

### Option 1: Installer (recommended)

1. Download `esolog-tail-windows-setup-<version>.exe` from the [latest release](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/releases/latest).
2. Run it. No administrator rights are needed (per-user install). If Windows SmartScreen stops it, choose **More info → Run anyway**. Versions after 0.76.0 are signed, and Windows names their publisher as **FlatMap IT Pty Ltd**, the maintainer's company; earlier ones show "unknown publisher".
3. Launch **ESO Log Tail** from the Start Menu. Installing a newer version later upgrades in place and keeps your settings.

### Option 2: Portable zip

Download `esolog-tail-windows-portable-<version>.zip`, extract it anywhere, and run `esolog-gui.exe`. For a newer version, extract into a new folder or delete the old one first: extracting over the old folder leaves the old version's files beside the new ones.

### Option 3: Linux tarball (experimental)

The Linux build is built and start-tested automatically, but it has not been run against a live game, so treat it as a test build and please report what you find.

```bash
tar -xzf esolog-tail-linux-x86_64-<version>.tar.gz
./esolog-tail-<version>/esolog-gui
```

It needs a 64-bit x86 desktop (X11 or Wayland) with glibc 2.35 or newer: Ubuntu 22.04, Linux Mint 21, Debian 12, Fedora 36, or later. Nothing is installed, and the system libraries a run [from source](#option-4-from-source) needs are included; delete the folder to remove it. What differs from Windows:

- **Finding the log**: the app looks in ESO's Steam (Proton) prefix, including Flatpak Steam, and in the default `~/.wine` prefix. For anything else, set the path under Settings → Encounter log.
- **Updates**: the toolbar's **Get <version>** button opens the release page for you to download the new tarball.
- **Start at login** is not offered.
- Settings and `crash.log` live in `~/.config/esolog-tail/`.

### Option 4: From source

On Ubuntu, Debian and Linux Mint, first install the system libraries that Qt (the app's window toolkit) needs and `pip` cannot install:

```bash
sudo apt install libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxkbcommon-x11-0
```

Then, on any system:

```bash
git clone https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities.git
cd eso-live-encounterlog-sets-abilities
pip install -r requirements.txt
python src/esolog_gui.py
```

## Turn on encounter logging in ESO

ESO writes `Encounter.log` only while encounter logging is on, and it is off by default. There is nothing for the app to show until it is enabled.

- **Recommended: an addon that turns it on for you.** Install one of these two, not both: Easy Stalking turns logging off wherever it is not set to log, so with both installed they undo each other on every loading screen.
  - **[Always Logging](https://github.com/brainsnorkel/AlwaysLogging)**, by the author of this app, if you want every fight logged, everywhere. It turns logging on when you enter the game and back on after each loading screen if something switched it off, shows an on-screen indicator, and stops only when you say so (`/alog off`). It is not on ESOUI or in Minion: download the zip from its [releases](https://github.com/brainsnorkel/AlwaysLogging/releases) and extract it into `Documents\Elder Scrolls Online\live\AddOns` (under `OneDrive\Documents` if OneDrive has moved your Documents folder; on Linux, the same path inside the Wine or Proton prefix), so that `AddOns\AlwaysLogging\AlwaysLogging.txt` exists.
  - **[Easy Stalking - Encounterlog](https://www.esoui.com/downloads/info2332-EasyStalking-Encounterlog.html)** (ESOUI or Minion), if you want logging only in the content you choose. It turns logging on and off for you by content type, shows an on-screen indicator while logging, and adds the `/ezlog` chat command.
- **By hand**: type `/encounterlog` in chat, or enable it under Settings → Combat → Combat Logging, before each run.

Then start ESO Log Tail, before or during play. The time of the last entry in the status bar is green while the log is being written. The [user guide](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/user-guide.md#first-run) takes it from there.

## Troubleshooting

- **SmartScreen warning on the installer**: SmartScreen also warns about a signed program that few people have downloaded yet. For a version after 0.76.0, check that the publisher it names is *FlatMap IT Pty Ltd*, then choose *More info → Run anyway*. Earlier versions are not signed and show "unknown publisher".
- **No fights appear**: make sure encounter logging is on in-game (the time of the last entry in the status bar is green while the log is written). A fight appears once combat ends. Meanwhile the pane says what the app is doing and when the log was last archived, and **Recent activity** on it lists your newest archives and split logs, each a click from a review.
- **"Waiting for Encounter.log"**: logging has never been enabled, or your log lives somewhere unusual: point Settings → Encounter log at it. If the pane says the log was archived, verified and deleted, that is the app's own archiving at this start, as set in Settings.
- **DPS differs from Combat Metrics or ESO Logs**: a player's figure counts the same hits over the same dps time as Combat Metrics. In a boss fight the first figure is boss DPS, and the group's DPS uses the group's own span rather than yours. Credited DPS is a figure of the app's own and is in neither. See [when something looks wrong](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/user-guide.md#when-something-looks-wrong).
- **The app closed unexpectedly**: unhandled errors are written to `%LOCALAPPDATA%\esolog-tail\crash.log` (`~/.config/esolog-tail/crash.log` on Linux); please attach it to a [bug report](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/issues). Anyone can read a report, so take players' names and your own folders out of the file first.
- **Linux: the app does not start**: run `./esolog-gui` from a terminal to see Qt's message, and include it in a bug report with your distribution and whether the desktop is X11 or Wayland.
- **Linux, from source: "xcb-cursor0 or libxcb-cursor0 is needed"**: install the system libraries listed under [From source](#option-4-from-source). Qt names `libxcb-cursor0` even when it is another library that is missing. The "available platform plugins" it lists came with Qt, so there is none to add. If the app still does not start, `QT_DEBUG_PLUGINS=1 python src/esolog_gui.py 2>&1 | grep -i cannot` names the missing library.

More in the user guide under [When something looks wrong](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/user-guide.md#when-something-looks-wrong).

## Requirements

- Windows 10/11, or 64-bit Linux with glibc 2.35 or newer (experimental build)
- ESO encounter logging enabled in-game

## Contributing

The [development guide](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/development.md) covers the repository layout, the tests, building the installer, refreshing game data after an ESO patch, and releasing.

## License

Released under the [MIT License](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/LICENSE), which covers this project's own code and documents, not the data and art it takes from elsewhere.

The Elder Scrolls Online belongs to ZeniMax and its licensors: its data, maps, icons and other art, its 3D models (meshes), and the source models and artwork behind them. See the game's [End User License Agreement](https://account.elderscrollsonline.com/en-us/eula) and the [ZeniMax Media Terms of Service](https://account.elderscrollsonline.com/en-us/terms-of-service). Data from other projects, such as UESP's set bonus texts (CC-BY-SA 2.5), keeps its own terms: see [Credits](#credits).

## Credits

**[FlatMap IT](https://flatmapit.com)**, the maintainer's company, sponsors ESO Log Tail: its development, application signing and hosting services.

ESO Log Tail also builds on the work of others. The app lists the same credits, a line each, under **About… → Credits**.

- **[ESO-Hub.com](https://eso-hub.com)**: the skill and gear set links in the detail view open pages on ESO-Hub, and the hover (popup) text names those targets. Thanks to the ESO-Hub team for supporting community tools that link to their site. The app sends nothing to ESO-Hub until you click a link; the hover text is built from the app's own data and the link target.
- **[Combat Metrics](https://www.esoui.com/downloads/info1360-CombatMetrics.html)** by Solinur, and its [LibCombat](https://github.com/Solinur/LibCombat) library: the addon ESO players measure dps with, and the reference for this app's dps figures. The dps time (first hit to last, a second at least), the boss and per-target spans, what counts as damage, the breakdown by ability and the graph's curves follow its definitions, read from the [Combat Metrics source](https://github.com/Solinur/CombatMetrics), so the figures here agree with it. No code is shared.
- **Game icons and art**: the ability icons shown on the bars and in death recaps, and the strips of the trials' and arenas' loading-screen art shown on their headers in the fight list and on the Instance tab, are extracted from the game's files (see `scripts/extract_ability_icons.py` and `scripts/extract_instance_art.py`) and bundled for display only. The maps under a replayed fight come from its map art (`scripts/extract_map_outlines.py`): lines traced from it for nearly every map, and for the trials, arenas and group dungeons a small flat grey version of it. The pictures of the trial bosses' rooms are drawn from the game's 3D models (`scripts/extract_boss_rooms.py`): what comes with the app is a flat picture of each room from above and one from an angle, with the models' textures on it. The map art in its own colours is not included, and neither are any of the 3D models, their textures' files or their source models. The icons, the art, the maps and the pictures of the rooms are © ZeniMax Media Inc. and are not the property of this application. The Elder Scrolls Online and its artwork are © ZeniMax Media Inc.; ESO Log Tail is an unofficial fan tool, not affiliated with or endorsed by ZeniMax.
- **Player icons**: players' custom icons are read from your own copy of the [LibCustomIcons](https://github.com/m00nyONE/LibCustomIcons) addon by m00nyONE and seadotarley, when it is installed. The pictures belong to the players who use them; none come with this app.
- **[LibSets](https://github.com/Baertram/LibSets/tree/LibSets-reworked/LibSets)** by Baertram: the gear set database behind set identification.
- **[LibFoodDrinkBuff](https://www.esoui.com/downloads/info1902-LibFoodDrinkBuff.html)** by Scootworks and Baertram: the list of food and drink buffs behind the Build tab's food line.
- **[EsoExtractData](https://en.uesp.net/wiki/ESO_Mod:EsoExtractData)** by UESP: the tool that extracts the icons and the art from the game files.
- **[ESO Log Tool](https://github.com/sheumais/logs)** by sheumais: insights into ESO log format parsing, and the idea of showing a scribed skill with its scripts as `Name (Signature / Affix)`.
- **[UESP](https://en.uesp.net/wiki/Online:Online)**: authoritative skill line and ability information, and the item database behind the Build tab's poison names, armor weights and weapon types (the restoration staff that marks a healer among them), and the set bonus texts behind the Pen and crit tab's rows (CC-BY-SA 2.5).
- **[PenCrit Calc](https://docs.google.com/spreadsheets/d/1zMu5fFh-0ELdQUgShoG13TzMmSoPtRm-W25oAqNiZE0/)** by LunaCairu ([Night Harrow Gaming](https://nightharrowgaming.com/)), the [Crit Damage and Penetration](https://skinnycheeks.gg/crit-damage-and-penetration) page on skinnycheeks.gg and the [Penetration](https://hyperioxes.com/eso/tools/penetration-calculator) and [Crit](https://hyperioxes.com/eso/tools/crit-calculator) calculators by Hyperioxes it recommends (built on a spreadsheet by SparkRip): the model the Pen and crit tab follows, every source a value, summed against the cap. The group debuffs are valued as Combat Metrics values them.
- **ESO community**: encounter log format documentation and testing feedback.
