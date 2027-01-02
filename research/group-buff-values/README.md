# The buff paper's source and the survey behind it

*Which ESO PvE group buffs and debuffs add the most DPS?* is the project's first working paper. It is published at <https://esologtail.com/research/group-buff-values/>, with a PDF beside it. The published page and PDF are in [`site/research/group-buff-values/`](../../site/research/group-buff-values/). This folder holds what they are made from: the paper's text, the scripts that build it, the survey's tools and the survey's results. It is at version 0.8 (31 December 2026).

With this folder alone you can build the paper again and read how each figure was reached. You cannot run the survey again: that needs the encounter logs, which hold other players' names and are not published.

## What is here

| Folder or file | What it holds |
|---|---|
| [`paper/`](paper/) | The paper's text (`paper.src.md`), the scripts that fill in its tables and figures and build the page, and the built text (`paper.md`). [Its README](paper/README.md) says how to build, proofread and publish a revision. |
| [`out/`](out/) | The survey's results: tables and reports, all of them totals over many fights. The paper is built from these alone. |
| The scripts at the top level | The survey's tools. `scan.py` reads a log into hits with the effects that stood on each; `run_scan.py` runs it over the logs; `run_chain.py` runs every later step. A script's first lines say what it does. |
| `test_scan.py` | Tests of the scanner on small logs written for the purpose. |
| [`formula/`](formula/) | Checks of the game's damage formula, behind [the project's formula guide](../../docs/reference/damage-and-mitigation.md), and the scripts for the class mastery Above and Beyond. It has [a README of its own](formula/README.md). |
| [`probe/`](probe/) | Smaller questions asked of the data while a version was written. The paper quotes some of their answers. |
| [`review_b/`](review_b/), [`review_c/`](review_c/), [`review_d/`](review_d/) | Reviewers' scripts that the paper quotes, with their outputs from the current data. |
| [`review_h/`](review_h/) | The scripts of version 0.8's analysis reviewer, as they ran. They were written beside the survey, not inside it, so they look for its folder as `../v08`, the logs as `../corpus` and two other runs as `../base` and `../deaths_only`. They are a record of what was checked and do not run from here as they are. |
| `local_inputs.py` | Where the logs are and what salt the players' keys have. Both come from the machine, never from the repository. |

The scripts are survey code: written fast, for one reader, and many are terse. They are here so that the paper's figures can be traced, not as a library.

## What is not here

- **The encounter logs.** They hold the names and account handles of everyone in each group.
- **`data/` and `data_knife/`**, the scans: one file of hits per log, about 3 GB. They hold a key per player and the logs' file names.
- **Tables with a row per player or per fight** (the `.pkl`, `.npy` and `.npz` files), for the same reason. `formula/out_aab.json` and `formula/inc_logs.txt` are left out with them.
- **Earlier versions' sources and runs.** The paper's own list of changes says what each version changed, and `paper/README.md` keeps the notes on how each was made. Their files are in the maintainer's working folder.
- **The blind pass** of version 0.5. Its scripts and results are published with the paper, in [`site/research/group-buff-values/blind-pass/`](../../site/research/group-buff-values/blind-pass/).

`.gitignore` keeps these out of a commit, and `tests/unit/test_paper_source.py` fails if one gets in.

## Building the paper

```
cd paper
python -X utf8 make_figures.py
python -X utf8 build_paper.py
```

This needs Python 3 with numpy and pandas (the published page was built with Python 3.13, numpy 2.4.4 and pandas 3.0.2). It writes `paper.md`, `paper.html` and `paper.site.html`; the last is the page the site serves. Built from this folder as it is, `paper.site.html` is the published page byte for byte, which `tests/unit/test_paper_source.py` checks on a machine that has pandas. [`paper/README.md`](paper/README.md) has the rest: the PDF, proofreading, and publishing a revision.

## Running the survey

Only a machine that holds the logs can do this.

1. **The logs.** Set the environment variable `BUFF_SURVEY_SPLITS` to the folder of split logs. The paper's 406 logs are the ones named in `data/_scanned.json`; to take in newer logs, add their names to that list.
2. **The scans.** Put `data/` and `data_knife/` into this folder, or link them here. Every script looks for them beside itself.
3. **The salt.** A player's key is a hash of their handle with a salt. The salt is the file `data/_salt`, so it travels with the scans it keyed. A first scan into an empty `data/` draws a random one. `BUFF_SURVEY_SALT` overrides the file. The scans made before January 2027 were keyed with a salt that was written into `scan.py`; the maintainer's `data/` has it as `_salt`.
4. **The steps.**

   ```
   python -X utf8 run_scan.py [workers]     # every log into data/
   python -X utf8 knife_scan.py             # a second pass by effect id, into data_knife/
   python -X utf8 glyphic_pulses.py         # Resonating Glyphic's strength at each pulse
   python -X utf8 run_chain.py [jobs]       # every later step, each as soon as what it reads is there
   bash run_rest.sh                         # the probes whose figures the paper types
   python -X utf8 probe/gap_in_bands.py     # section 5.4
   ```

   `knife_scan.py` and `glyphic_pulses.py` read only the logs, so their outputs change only when the logs do. Reports go to `out/`, and what a step prints beside its report to `logs/`.
5. **The paper.** Build it as above, then check the numbers typed in its text against `out/`: the tables and figures follow a new run by themselves, the typed numbers do not.

Run `python -m pytest -q test_scan.py` after any change to `scan.py`, `outlast.py`, `instances_all.py` or `rule_cover.py`. The repository's own test run does not collect it.

## Keeping players out

Nothing in this folder may name a player, a handle, a log file or a folder on somebody's machine.

- The scanner keeps no name. A player is a number in their log, with a salted key, a class and the sets they wear.
- A companion's name holds its owner's handle, so the scanner writes `(a player's unit)` in its place.
- Before a file from `data/`, or any new kind of output, is added here, look for a key per player in it and for a log's name.
- The built page and PDF carry no at sign outside the page's style rules. `build_paper.py` says so when it ends, and `tests/unit/test_site_build.py` holds the published page to it.

## Standing

A pilot, reviewed by AI agents only; section 5.3 of the paper says how. Corrections are welcome as issues on this repository.
