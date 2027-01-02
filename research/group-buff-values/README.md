# The buff paper's source and the survey behind it

*Which ESO PvE group buffs and debuffs add the most DPS?* is the project's first working paper. It is published at <https://esologtail.com/research/group-buff-values/>, with a PDF beside it. The published page and PDF are in [`site/research/group-buff-values/`](../../site/research/group-buff-values/). This folder holds what they are made from: the paper's text, the scripts that build it, the survey's tools and the survey's results. It is at version 0.8 (31 December 2026).

With this folder alone you can build the paper again and read how each figure was reached. You cannot run the survey again: that needs the encounter logs, which hold other players' names and are not published.

## What is here

| Folder or file | What it holds |
|---|---|
| [`paper/`](paper/) | The paper's text (`paper.src.md`), the scripts that fill in its tables and figures and build the page, and the built text (`paper.md`). [Its README](paper/README.md) says how to build, proofread and publish a revision. |
| [`out/`](out/) | The survey's results: tables and reports, all of them totals over many fights. The paper is built from these alone. |
| The scripts at the top level | The survey's tools. `scan.py` reads a log into hits with the effects that stood on each; `run_scan.py` runs it over the logs; `run_chain.py` runs most later steps. A script's first lines say what it does. |
| `test_scan.py` | Tests of the scanner on small logs written for the purpose. |
| [`formula/`](formula/) | Checks of the game's damage formula, behind [the project's formula guide](../../docs/reference/damage-and-mitigation.md), and the scripts for the class mastery Above and Beyond. It has [a README of its own](formula/README.md). |
| [`probe/`](probe/) | Smaller questions asked of the data while a version was written. The paper quotes some of their answers. Several compare two runs of the survey and take the other run's folder as an argument; those runs are not here. |
| [`review_b/`](review_b/), [`review_c/`](review_c/), [`review_d/`](review_d/) | Reviewers' scripts that the paper quotes, with their reports. `run_rest.sh` runs seven of them on the current data. For the other reports the run is not recorded, and two have no script: `review_b/r8_placebo_ci.txt` and `review_d/d3_uplift_unrounded.txt` were made without saving one. |
| [`review_h/`](review_h/) | The scripts of version 0.8's analysis reviewer, as they ran but for the salt, which two of them held. They were written beside the survey, not inside it, so they look for its folder as `../v08`, the logs as `../corpus` and two other runs as `../base` and `../deaths_only`. They are a record of what was checked and do not run from here as they are. |
| `local_inputs.py` | Where the logs are and what salt the players' keys have. Both come from the machine, never from the repository. |

The scripts are survey code: written fast, for one reader, and many are terse. They are here so that the paper's figures can be traced, not as a library.

## What is not here

- **The encounter logs.** They hold the names and account handles of everyone in each group.
- **`data/` and `data_knife/`**, the scans: one file of hits per log, about 3 GB. They hold a key per player and the logs' file names.
- **Tables with a row per player or per fight** (the `.pkl`, `.npy` and `.npz` files), for the same reason. `formula/out_aab.json` and `formula/inc_logs.txt` are left out with them.
- **Earlier versions' sources and runs.** The paper's own list of changes says what each version changed, and `paper/README.md` keeps the notes on how each was made. Their files are in the maintainer's working folder.
- **The blind pass** of version 0.5. Its scripts and results are published with the paper, in [`site/research/group-buff-values/blind-pass/`](../../site/research/group-buff-values/blind-pass/).

`.gitignore` keeps these out of a commit. `tests/unit/test_paper_source.py` fails on the forms such files and their contents have had. It cannot know a name that is typed into a script in plain words, so read what you add.

## Building the paper

```
cd paper
python -X utf8 make_figures.py
python -X utf8 build_paper.py
```

This needs Python 3 with numpy and pandas (the published page was built with Python 3.13, numpy 2.4.4 and pandas 3.0.2). It writes `paper.md`, `paper.html` and `paper.site.html`; the last is the page the site serves. Built from this folder as it is, `paper.site.html` is the published page byte for byte, which `tests/unit/test_paper_source.py` checks on a machine that has pandas. [`paper/README.md`](paper/README.md) has the rest: the PDF, proofreading, and publishing a revision.

## Running the survey

Only a machine that holds the logs can do this. Nobody has run the whole of it from this folder yet: version 0.8 was run in the maintainer's working folder, and since then the scripts that read the logs have changed in where they look for them.

### What the machine has to hold

- **The logs.** Set the environment variable `BUFF_SURVEY_SPLITS` to the folder of split logs.
- **The list of logs.** `data/_scanned.json` names the logs of the corpus, as `{"logs": ["<file name>", ...]}`. `run_scan.py` reads it before anything else, so it has to be there before a first scan. The paper's 406 logs are the ones in the maintainer's copy; to take in newer logs, add their names.
- **The scans**, unless every log is scanned again: put `data/`, `data_knife/` and `formula/out_aab.json` into this folder. Every script looks for them beside itself. A link works too, and `.gitignore` keeps a link named `data` or `data_knife` out of a commit.
- **The salt.** A player's key is a hash of their handle with a salt. The salt is the file `data/_salt`, so it travels with the scans it keyed. A scan into a `data/` that holds no scans yet draws a random one. `BUFF_SURVEY_SALT` overrides the file.

**The scans that exist were keyed with a salt that is not a secret.** Until January 2027 it was a constant in `scan.py`, a short string that a person could guess. The maintainer's `data/` has it as `_salt`, so that its keys stay the same. A key from those scans protects nobody: handle those scans, and every table made from them, as if they held the handles themselves. Scanning all logs again under a drawn salt ends that. After any scan under another salt, run `formula/aab_holders.py` again, because `uplift.py` joins its output to the scans by key (it stops when no key matches).

### The steps

```
python -X utf8 run_scan.py [workers]                  # every log of the list into data/
python -X utf8 knife_scan.py [workers]                # a second pass by effect id, into data_knife/
python -X utf8 glyphic_pulses.py [workers]            # Resonating Glyphic's strength at each pulse
python -X utf8 formula/aab_holders.py [workers]       # who holds Above and Beyond: formula/out_aab.json
python -X utf8 run_chain.py [jobs]                    # the steps after the scan, each as soon as what it reads is there
python -X utf8 zen_exploit_checks.py > out/zen_exploit_checks.txt   # section 4.11
python -X utf8 zen_exploit_gaps.py > out/zen_exploit_gaps.txt       # section 4.11
bash run_rest.sh                                      # the probes and formula scripts whose figures the paper types
python -X utf8 probe/gap_in_bands.py > out/gap_in_bands.txt         # section 5.4
```

- `knife_scan.py` and `glyphic_pulses.py` read only the logs, so their outputs change only when the logs do.
- `run_chain.py` writes its reports to `out/`, and what a step prints beside its report to `logs/`.
- `zen_exploit_checks.py` also reads version 0.6's scan, as `data_paper_v06/`, for one block of its output (`by_name`), which the paper's section 4.11 takes two figures from. Without that scan it keeps the block of the `out/zen_exploit_checks.json` that is here, and says so.
- `run_scan.py` writes the list again with the logs it scanned. After a scan of part of the list (its second argument, a limit), `data/` still holds the scans of the other logs, and the next step stops and says how many: the tables are made from every scan in the folder, so the folder and the list have to name the same logs. For a trial scan of a few logs, use a copy of this folder with an empty `data/`.
- `uplift.py` stops when `formula/out_aab.json` does not hold one of the scans' logs, or names none of a log's players: it is then of another list or another salt, and `formula/aab_holders.py` has to run again.
- A script with a pool of workers asks for the logs' folder and the salt before the pool starts, and stops with a message when one is missing.

### What the chain does not make

Twenty files in `out/` are not `run_chain.py`'s.

- **Five are made by the other steps above:** the four of section 4.11 and `gap_in_bands.txt`.
- **Fifteen come from scripts run by hand** when a version needed them. After a new run they are still the old run's.
  - Fourteen have the name of their script: `cast_between`, `la_probe`, `near_check`, `rule_cover` and `rule_test` at the top level, and `bare_ends`, `brutality_test`, `early_pairs`, `exploit_model_by_band`, `gap_by_effect`, `own_ids`, `reach_by_cause`, `signs` and `updated` in `probe/`.
  - `rule_test.py` and several of these probes compare version 0.8's run with earlier ones and take those runs' folders as arguments. `bare_ends.py` and `own_ids.py` take the logs' folder.
  - `signs_v08ids.txt` is a second report of `probe/signs.py`; the run that made it is not recorded.

### The paper after a run

Build it as above. The tables and figures follow the new `out/` by themselves. The numbers typed in the text do not: check each against `out/`. [`paper/README.md`](paper/README.md#what-is-generated-and-what-is-typed) says which are which.

Run `python -m pytest -q test_scan.py` after any change to `scan.py`, `outlast.py`, `instances_all.py` or `rule_cover.py`. The repository's own test run does not collect it.

## Keeping players out

Nothing in this folder may name a player, a handle, a log file or a folder on somebody's machine.

- The scanner keeps no name. A player is a number in their log, with a salted key, a class and the sets they wear.
- A companion's name holds its owner's handle, so the scanner writes `(a player's unit)` in its place.
- Before a file from `data/`, or any new kind of output, is added here, look for a key per player in it and for a log's name.
- The built page and PDF carry no at sign outside the page's style rules. `build_paper.py` says so when it ends, and `tests/unit/test_site_build.py` holds the published page to it.

## Standing

A pilot, reviewed by AI agents only; section 5.3 of the paper says how. Corrections are welcome as issues on this repository.
