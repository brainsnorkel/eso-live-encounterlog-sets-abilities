# Formula checks (December 2026)

Checks behind `docs/reference/damage-and-mitigation.md`. The scripts and their printed reports are here. What they read or write with a row per player, per fight or per log is not: `inc_logs.txt` (the names of the guide's 409 logs), `inc_data/`, `inc_one.pkl`, `crit_hold.pkl` and `out_aab.json` stay on the machine that holds the logs, with `data/` ([the survey's README](../README.md#what-is-not-here)).

`ratio_ba.txt`, `dd_sum.txt` and `extra_checks.txt` are from the data of the paper's version 0.8 (31 December 2026), which the guide quotes; `ratio_ba.py` and `dd_sum.py` read the survey folder they are in. The other reports are from the runs the sections below name.

- `ratio_ba.py`: b/a of the base damage from horn and Major Courage pairs (reads the survey's data/). Output `ratio_ba.txt`.
- `dd_sum.py`: damage done as one sum, damage taken (Vulnerability) as another, within player-fights (reads the survey's pairs). Output `dd_sum.txt`.
- `incoming.py <out dir> [workers]`: scans the logs named in `inc_logs.txt`, in the folder that `BUFF_SURVEY_SPLITS` names, for monster hits on players, with the effects on both units. Output per log `<out>/<log>.npz` (no names). About 50 s with 16 workers.
- `inc_pairs.py <data dir>`: pairs of those hits; Protection, Evasion, Maim, Resolve, block, shields. Output `inc_pairs.txt`, `inc_one.pkl`.
- `resolve_fit.py`: the resistance constant for players, fitted over a grid from `inc_one.pkl`. Output `resolve_fit.txt`.

The Nightblade critical cap figures came from out/critmult.pkl grouped by class (inline, not saved as a script).

## Above and Beyond (the buff paper's version 0.4.1)

The class figures above pointed at Nightblades; these scripts tie the 155% cap to the class mastery Above and Beyond (263605) itself. Run in this order, from the survey folder:

- `aab_holders.py [workers]`: reads the paper's 406 logs (data/_scanned.json) from the folder that `BUFF_SURVEY_SPLITS` names and marks, per log, each player whose PLAYER_INFO long-term list holds 263605. Players are keyed exactly as scan.py keys them (salted hash; the anonymous key with its session). Output `out_aab.json`, no names. About a minute on 4 processes. `uplift.py` reads that file, and the two must be keyed under the same salt: after a scan under another salt run this again (`uplift.py` stops when the file names none of the scans' players).
- `crit_by_holder.py`: out/critmult.pkl split by holders, Nightblades without it, other classes and players with no PLAYER_INFO line; the two abilities the paper named (89147, 148801). Output `crit_by_holder.txt` and `crit_hold.pkl` (the holder flag per critical pair).
- `paper_v041_numbers.py`: every number the paper types about the holders. Output `paper_v041_numbers.txt`.
- `cap_model_aab.py`: uplift.py's critical damage cap model, the pool and Minor Savagery or Prophecy, as uplift.py has them and with each holder's cap at 155 and own critical damage measured under 152; over all fights and over the fights that had the effect, as brought.py counts them. Its first rows reproduce out/uplift.txt and out/brought.csv. Memory-maps the hit cache and keeps the boss hits only. Output `cap_model_aab.txt`.

`crit_holder_more.txt` is an inline look by version, tick and ability (not saved as a script); `paper_v041_numbers.txt` repeats every figure of it that the paper uses.

Version 0.5 builds the holder-specific cap and own critical damage into uplift.py. It gives a hit a cap of 155 where the attacker holds Above and Beyond and 125 otherwise, and measures a holder's own critical damage from pairs under 152 when at least 30 are available. `cap_model_aab.py` independently reproduces the corrected model; run it after the measurement chain to check the pool and each critical-damage estimate.

## Rerun for the paper's version 0.6 (13 December 2026)

- The guide's numbers were version 0.4's until now, although it named 0.5. `ratio_ba.py`, `dd_sum.py`, `crit_by_holder.py`, `paper_v041_numbers.py` and `extra_checks.py` were run again on version 0.6's `data/` and `out/`.
- `incoming.py` had error 13 of the paper (an end that names caster 0). It has the same fix as `scan.py`, and reads only the 409 logs named in `inc_logs.txt`, so logs added to the folder since do not change the figures. `inc_data/`, `inc_pairs.txt`, `inc_one.pkl` and `resolve_fit.txt` are the new run's.
- With the old `incoming.py` the same 409 logs gave the old outputs exactly, so the differences are the fix's alone.
- The earlier scripts, outputs and `inc_data/` are in the maintainer's working folder (`tools_paper_v05/formula/`).
