# Documentation

The [README](../README.md) covers installing the app and turning on logging. This folder holds everything else.

| Document | For |
|---|---|
| [user-guide.md](user-guide.md) | Using the app: every screen and setting, tracked effects, what the numbers are based on, and what to do when something looks wrong. |
| [credited-dps.md](credited-dps.md) | Players: what the Credited DPS tab says about a tank or healer, with one hit worked through step by step, how to read the list, and what the figure cannot tell you. |
| [design.md](design.md) | How the hard problems are solved, collected from the code's docstrings by `scripts/build_design_doc.py`. Do not edit it by hand. |
| [development.md](development.md) | Working on the code: repository layout and what each module does, running from source, tests, building the installer, refreshing game data after a patch, exporting game data for esobuild.com, the documentation and the home page, other scripts, releasing. |
| [security.md](security.md) | What is worth protecting and from whom: players' machines, other players' names, the release path and the maintainer's machine; what the app takes in and can do; the guards there are today. The yardstick the security review (issue #390) ranks its findings against. |
| [reference/encounterlog-format.md](reference/encounterlog-format.md) | The encounter log's line types and fields. |
| [reference/gear-slots.md](reference/gear-slots.md) | The gear part of a `PLAYER_INFO` line: slot names, item fields, and what the log leaves out. |
| [reference/damage-and-mitigation.md](reference/damage-and-mitigation.md) | The damage and mitigation formulas, each term checked against pairs of hits in real logs, and what a log gives each term, for assessing and comparing builds. |
| [The research papers](https://esologtail.com/#research) | Not in this folder. The published pages are under [`site/research/`](../site/research/), and the buff paper's source, with its survey's tools and results, under [`research/group-buff-values/`](../research/group-buff-values/README.md). |
| [research/esohub-icons-and-tooltips.md](research/esohub-icons-and-tooltips.md) | Research notes (October 2026) on ESO-Hub's tooltip API and page links, and on extracting ability icons from the game files. |
| [archive/](archive/README.md) | Documents from the terminal version, kept for their history. |

`screencaps/` holds the screenshots the README, the user guide and the home page show; `scripts/capture_screenshots.py` regenerates all of them but `before-first-fight.png` (see [Documentation](development.md#documentation)).
