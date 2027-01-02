# The working paper

"Which ESO PvE group buffs and debuffs add the most DPS?" (until 0.4.1's last commit "Which group buffs and debuffs are worth most?"), version 0.8: the pilot survey of this folder's parent written up for readers outside the project (ESO players, raid leads, addon authors). It ends with one answer: what a group should prioritise among buffs and debuffs, by each one's real-world effect on its boss damage per second, with what the logs show of the cost of bringing it.

It is published on the project's site at https://esologtail.com/research/group-buff-values/, with its PDF beside it, and linked from the home page's Research section. The published copies are in the repository under `site/research/group-buff-values/`. This folder is where the paper is written and built. It came into the repository in January 2027, at version 0.8, with the survey's tools and results in its parent ([the parent's README](../README.md) says what is there and what is not). Until then it was a folder on the maintainer's machine.

## Files

| File | What it is |
|---|---|
| `paper.src.md` | The source. Edit this one. Its front matter holds the title, version, the page's address (`slug`, `online`), the PDF's name on the site (`pdf`), where to send corrections (`discuss`) and the description a pasted link shows. |
| `paper.md` | The built text for GitHub: tables filled in, figures as image links. It is committed, so that a revision's pull request shows what changed in the text a reader sees. |
| `paper.html` | The built page to read from this folder: one self-contained file, figures inline, light and dark themes, print styles. Built here, not committed. |
| `paper.site.html` | The same page as the site serves it: a bar back to the home page, a canonical address and link-preview tags, with `{{site_url}}` left for `scripts/build_site.py` to fill. Built here, not committed: its copy in the repository is `site/research/group-buff-values/index.html`. |
| `paper.pdf` | `paper.html` printed to A4 by a browser. Built here, not committed: its copy in the repository is `site/research/group-buff-values/group-buff-values.pdf`. |
| `figures/*.svg` | The seven figures, as `make_figures.py` draws them. |
| `make_figures.py` | Draws the figures from `../out/`. Plain Python that writes SVG; no plotting library. |
| `build_paper.py` | Fills the tables and figures into the text and writes `paper.md`, `paper.html` and `paper.site.html`. |
| `print_pdf.ps1` | Prints `paper.html` to `paper.pdf` with a headless Chrome or Edge. |
| `pdf_pages.py` | Renders the PDF's pages to PNG files with PySide6's PDF module, for proofreading the print. |
| `compare_versions.py` | Compares two built `paper.md` files, table row for table row and number for number: the proof that a rewording changed no figure. |
| `copy_to_site.py` | Copies `paper.site.html` and `paper.pdf` into `site/research/group-buff-values/` of a checkout of the repository, the page with LF line ends, and prints the two hashes. |

`tests/unit/test_paper_source.py` holds these together: the figures and `paper.md` here are what the scripts build from `../out/`, and the page they build is the published one.

## Building

```
python -X utf8 ../brought.py        # only after the survey was re-run: what each effect added in the fights that had it
python -X utf8 ../roles_all.py      # the same: who applies each effect, a player's share of the damage, the carriers
python -X utf8 make_figures.py
python -X utf8 build_paper.py
pwsh -File print_pdf.ps1
```

It needs Python 3 with numpy and pandas, the survey's outputs in `../out/`, and Chrome or Edge for the PDF (`-Browser <path>` picks another one). Neither page asks another server for anything: the fonts are the reader's own (Segoe UI or the system's own, one family for the text, the tables and the figures, as on the home page), and there is no script.

The status knife's figures (sections 3.8 and 4.8) come from tools of their own, to run again only after the survey was re-run, in this order:

```
python -X utf8 ../knife_scan.py        # a second pass over the raw logs, by effect id; writes ../data_knife/
python -X utf8 ../knife_join.py        # lines that pass up with the scan's hits and proves it, hit for hit
python -X utf8 ../status_knife.py      # who throws it, the loose comparisons, the thrower's cost
python -X utf8 ../knife_gaps.py        # the short-gap test the paper's figure rests on, the same test on every other debuff with gaps enough (19), and the knife's wider interval
python -X utf8 ../knife_gaps_check.py  # that wider interval again, by arithmetic in place of resampling
python -X utf8 ../wild_adaptation.py   # the Warden passive's curve, by status effects on the target
```

The knife's figure was corrected three times before it was published (errors 9 to 11 of the paper's section 5.2). The sixth review that found the first is in `review_e/REPORT.md`, and the seventh, of the corrected test, in `review_f/REPORT.md`, both in the maintainer's working folder: it found the third, that the placebo test stood on six debuffs where 19 have gaps enough. What was done after it (the wider placebo pass, the same check on the three ticking effects, the interval that carries both spreads) has had no review: it was checked against the tool's output and by `../knife_gaps_check.py`.

`build_paper.py` ends by printing two checks: whether the text holds an at sign (it must not: no player's handle belongs in it) and any placeholder it could not fill (there must be none).

To proofread the print, render its pages and look at them: `python -X utf8 pdf_pages.py paper.pdf <a folder outside this one> [width in pixels]` writes `page-01.png` onwards. Look for a table whose first column is squeezed to a word a line, a figure pushed to the next page with most of a page left blank before it, and a label drawn over a gridline.

On the screen, look at the page at three widths: a desktop's (1280 px), a tablet's or a half window's (about 800 px) and a phone's (390 px). From about 760 px up every table must fit the sheet without scrolling sideways, its last column in sight, and that includes the desktop, where the sheet is 802 px inside its margins and the type is larger: the widest table there, the carriers' table of section 6.1, has about 39 px to spare. A table of eight columns or more gets the class `wide` and less room between its columns, and the rules under `@media (max-width:920px)` in `build_paper.py` shrink the type at a tablet's width. A heading of four words or more that wraps keeps its last short word with the one before it ("had it", "always up"): the builder puts a no-break space there, in the page only. A shorter heading ("if always up") is left alone, because the space would only widen a narrow column of figures. After any change to a heading, measure every table again at 1280, 925, 800 and 760 px. On a phone a table scrolls inside its own box and the page itself must not. To check a table without a screenshot, measure its narrowest width in the browser: `t.style.minWidth='0'; t.style.width='1px'; t.offsetWidth`.

## The words for the measures

Version 0.3 renamed the measures after a reader found the table headings cryptic. Keep to these, in headings and in prose:

| The measure | Its name | Not |
|---|---|---|
| What an effect added to boss damage over every fight of a kind, at the uptime the groups kept | **added over all fights** ("as kept up" in prose) | "kept", "returned" |
| The same, had it stood on every hit | **if always up** | "on every hit", "at full uptime" |
| What it added in the fights that had it | **boss DPS gained in the fights that had it** | "return where brought", "return on investment" |
| The share of boss damage dealt while it stood | **uptime** | "reach", "stood on" as a heading |
| Who put it on | **who applied it (share of applications)**, **players applying it per fight** | "carriers" as a heading |
| The gain set against a damage dealer's damage | **of a typical damage dealer's damage** (the median damage dealer's share of the boss damage) | "of their own damage" |

A fight "had" an effect when the effect stood on 5% or more of the fight's boss damage. A share of boss damage is the same share of boss DPS, since the fight is as long on both sides; the paper says so once, in section 1. The last part is "What to prioritise", never "return on investment": the maintainer's words for it were "what should groups prioritise for real world effect on dps".

## Publishing a revision

1. Raise `version` in `paper.src.md`, build, print and proofread as above.
2. In the same branch, replace the pair together: `paper.site.html` becomes `site/research/group-buff-values/index.html` and `paper.pdf` becomes `site/research/group-buff-values/group-buff-values.pdf`. `python -X utf8 copy_to_site.py . ../../..` does both. Commit them with the source, `paper.md`, the figures and whatever changed in `../out/`.
3. Run `python -m pytest tests/unit/test_site_build.py tests/unit/test_paper_source.py`. The first builds the site, and holds the page to loading nothing from another server, to running no script, and to carrying no at sign outside its style rules. The second holds the published page to what this folder builds, and this folder to holding nothing private.
4. Include the paper's changelog fragment in the pull request. Pages publishes the site when it is merged to `main`.

If the home page's entry for the paper says something the revision changed (the number of logs, what the paper ends with), change `site/index.html` in the same pull request.

## For the next version

The paper's text says that its tools "are not in its public repository yet" and that issue #335 tracks that (section 8 of `paper.src.md`; search for "public repository"). Since January 2027 they are here and the issue is closed. The text can only change with the page and the PDF, so it waits for the next version: say there where the tools are, and what still is not published (the logs and the scans).

## Issue #335

The issue that tracked the analysis is closed (30 December 2026). Its text was rebuilt from `paper.md` after versions 0.3 and 0.4 by two scripts, `issue_update_v03.py` and `issue_update_v04.py`, which are in the maintainer's working folder. The paper still names the issue as the place for corrections (`discuss` in the front matter).

## What is generated and what is typed

In `paper.src.md`:

- `{{T|Major Breach|kept}}` is a figure from the survey's outputs, boss hits. `T` is 12-player veteran trials, `S` 2 to 4 players veteran, `N` normal dungeons. The fields are listed at the top of `build_paper.py`: those of `../out/uplift.csv` (`kept`, `lo`, `hi`, `full`, `reach` and more), of `../out/brought.csv` (`bret`, `brange`, `bci`, `bup`, `bfights`, the counts `bn` and `blogs` of those fights and their logs, and the break-evens `bdd`, `bxt`, `bxh`), of `../out/roles_all.csv` (`rtank`, `rheal`, `rdd`, `rwho`, `rn`) and of `../out/carriers.csv` (`cratio`, `cmid`, `cpool`, `ccost`, `cci`, `cfights`, `clogs`, `cpeople`). The field names are the old ones; only what the reader sees was renamed.
- `{{T|role:tank|share}}` is one player's share of a fight's boss damage by role, from `../out/role_damage.csv` (`share`, `p25`, `p75`, `mean`, `players`).
- `{{K|kg/T/gain_mixed/kept|p1}}` is a figure of the status knife: a path into `../out/knife_gaps.json` (`kg`), `../out/status_knife.json` (`sk`) or `../out/wild_adaptation.json` (`wa`), or a figure of Resonating Glyphic: `../out/glyphic_strength.json` (`rg`) or `../out/glyphic_checks.json` (`rc`), then a format (`n` a count, `p0` to `p2` a percentage with a minus sign where it is negative, `s1` the same with a plus sign too, `a1` a percentage without its sign, `i0` to `i2` a bare one for an interval, `x2` to `x4` a factor, `f1` to `f3` a number). `a:b` divides one figure by another, and `dd/T` is a damage dealer's share of a fight's boss damage. The knife's main figure is `gain_mixed` (each gap against its own edges, the five instant status effects per ordinary hit and the three ticking ones per second); the same rules on sums over all gaps are under `kg/T/pooled/`, and are in the paper only as the history of the figure.
- `[[table:name]]` is a table written from the outputs: `value`, `value-all-T`, `value-all-S`, `value-all-N`, `versions`, `crit`, `armour`, `providers`, `naive`, `roles`, `knife` (the gap test of section 4.8), and those of section 6.1: the order, `order-T` and `order-S`, and the carriers of the single-damage-dealer debuffs, `carriers-T`.
- `[[figure:name|caption]]` is a figure from `figures/`, numbered in order of appearance.

Everything else is typed, and that includes most numbers in the prose and three tables of numbers (the corpus in 2.2, the factors in 4.1, Sorcery and Prophecy by version in 4.6). After a re-run of the survey the generated parts follow by themselves. The typed numbers do not: check them against `../out/` again.

To prove that a revision of the wording changed no figure, take the built `paper.md` of the version before it from the repository's history (`git show <commit>:research/group-buff-values/paper/paper.md`, written to a file outside this folder) and run `python -X utf8 compare_versions.py <old paper.md> paper.md`: it compares every data row of every table cell for cell, and the numbers of every old sentence with those of its nearest sentence in the new text, and prints what differs. Every line it prints must be a change that was meant. Version 0.3 was checked that way against version 0.2, and version 0.4 against version 0.3 (`paper.v03.md` is version 0.3's built text and `compare_v03_v04.txt` the comparison; both are in the maintainer's working folder).

## What must stay out

The logs, anything under `../data/` and `../data_knife/`, and any character name or account handle ([the parent's README](../README.md#what-is-not-here) has the whole list for this folder and its parent). The survey's outputs hold salted hashes and totals only, and the paper is built from those outputs alone. A companion's name is a handle too: the game writes its owner's handle into it, so the scan leaves companions' names out. No local path and no name of a person belongs in the page or the PDF either: the PDF's document information carries its title and the browser that printed it, nothing else.

## Standing of the text

A pilot, reviewed by AI agents only (section 5.3 of the paper says how). No one with expert knowledge of the game's combat formulas has read it. The game's tooltips are quoted as mined by UESP (CC BY-SA 2.5), and the paper's footer carries that credit and the trademark notice; both must stay wherever it is published.

## How each version was made

The notes from here on were written as each version was made and are kept as they were. They name folders and files beside this one that did not come into the repository: the runs (`../aura_run/`, `../base_run/`, `../glyphic_run/`, `../fade_run/`, `../v07_run/`, `../v08_run/`), the kept copies of earlier versions (`../data_paper_v03/` and the like, `paper.src.v04.md` and the like), the earlier reviews (`../review_a/` to `../review_g/`), the scripts that wrote a version's text from the one before (`draft_v06.py` to `draft_v08.py`, `review_v07.py`, `review_v08.py`) and the lists of what moved (`compare_*.txt`). Those are in the maintainer's working folder. From version 0.8 on, `paper.src.md` is edited directly and the repository's history says what changed.

## Version 0.4: one more effect followed

The maintainer asked whether the paper had considered Aura of Pride (Spaulder of Ruin). It had not, so `../watch.py` follows it (id 163401 only, not the wearer's toggle 163359), and every step was run again on the same 406 logs. What that took:

- The run was made in `../aura_run/` and then became the survey's own: `../out/`, `../data/` and `../data_knife/` are version 0.4's. Version 0.3's are kept as `../out_paper_v03/`, `../data_paper_v03/` and `../data_knife_paper_v03/`, its changed scripts as `../tools_paper_v03/`, and its paper folder as `../paper_v03/`.
- `../base_run/` is version 0.3's own steps run again on the same logs. It gives back version 0.3's outputs, except `snapshot.txt` and `cast_between.txt`, which version 0.3 had made before a last change to the data. So every other difference between `../out_paper_v03/` and `../out/` is the new effect's.
- `../run_chain.sh` runs every step after the scan in order (about twelve minutes). The scan itself (`../run_scan.py`) reads only the logs listed in `../data/_scanned.json` since version 0.6: to take in newer logs, add their names to that list. It also deletes `../data/_all_hits.npy` and `_all_meta.json`, the merged table that `../load.py` keeps; before that, a new scan was followed by a chain on the old hits. `../instances_all.py` and `../rule_cover.py` now read only the logs in `_scanned.json`.
- `../uplift.py` holds the war horn's factor as a constant (`HORN`); after a re-run, set it to `../out/horn.txt`'s large-group figure (it is 1.0229 now).
- The reviewers' probes that the text quotes were run again on version 0.4's data in `../aura_run/review_b`, `review_c` and `review_d`. Two needed the old `crit_points` of `../uplift_v3_backup.py` (with Fated Fortune among the group's points), and the ranking probe leaves out the two rows `uplift.csv` no longer has. The checks of critical chance (`../review_c/b1`, `b2`) and of the knife's gaps (`../review_e`, `../review_f`) were not run again: their inputs did not change, or changed only past the fourth digit.
- The typed numbers were checked by eight fact-checkers against the new outputs (`factcheck_results.json`), and the version by three reviewers. "None was on its own caster" (section 4.1) is the exact count from the scan's `idstat` (0 of 21,227); `../out/id_census.txt` prints it only as a rounded share.
- The game's own text for Spaulder of Ruin (item 163357) gives the 12-metre toggle and up to six group members, with placeholders for the damage and the recovery cost; the 260 and the 70 are ESO-Hub's, and the paper says so.


## Version 0.4.1: the Above and Beyond cap

While the project's damage formula guide (`docs/reference/damage-and-mitigation.md`) was checked against the pairs, Nightblades' critical pairs read up to 155%. The cap is the class mastery Above and Beyond's (263605), not the class's: `../formula/README.md` has the scripts and their outputs. The paper's text changed (summary, 4.3, 5.2 with a twelfth error, 5.3, 5.4, 6.2, 7, 8, Changes); the tables did not, because the cap is measured beside the tools, not in them, and moves the value tables' figures by 0.2 points at most (section 5.2 lists each one). `compare_v04_v041.txt` proves that no table cell changed. Version 0.4's source, built text and PDF are kept as `paper.src.v04.md`, `paper.v04.md` and `paper.v04.pdf`.

## Version 0.5: blind pass and corrected cap

The preregistered blind pass of issue #344 ran by ability name and by ability ID on the frozen 406-log corpus. The confirmed result, comparison and pass files, the safe development ledger, and the blind scripts are published under `site/research/group-buff-values/blind-pass/`; the raw logs, confirm manifest and private name maps stay local. The twelve real effect candidates are now included in the pair-factor and value tables.

The measurement chain now applies the Above and Beyond cap and holder-specific own critical damage in `../uplift.py`. After the chain, `../formula/cap_model_aab.py` independently reproduces the pool and per-effect cap-model figures. Update the typed cap-model prose in `paper.src.md` against both outputs; do not describe the fix as still pending. Version 0.4.1's source, built text and PDF remain available as `paper.src.v041_before_title.md`, `paper.v041_before_title.md` and `paper.v041_before_title.pdf`.

## Version 0.5.1: Bright Harbinger's advice

Issue #350 asked whether Bright Harbinger belongs in section 6's priorities. It is a Templar Class Mastery, so section 6.2 now says who can bring it and when it is worth taking, for trials and four-player groups apart; section 6.1's order is unchanged. The summary's findings had three figures typed from `../out/uplift.txt`'s rows over every fight, trash included (Bright Harbinger +0.9%, Calculated Defense +0.8%, Standard of Might +0.4%), where the bullet and Appendix A are over boss fights: they are now placeholders. No survey step was run again, and `compare_versions.py paper.v05.md paper.md` shows no table cell changed. Version 0.5's source, built text and PDF are kept as `paper.src.v05.md`, `paper.v05.md` and `paper.v05.pdf`.

## Version 0.5.2: Xoryn's Masterpiece

An exploratory note in sections 4.1 and 7 (issue #349): the one-bar swaps show when the group's larger pools come and go, but leave too few clean pairs for a damage figure. It was never published by itself; version 0.6 carries it. Its source, built text and PDF are in `../paper_v05/`.

## Version 0.6: Resonating Glyphic, and the scanner's caster 0

The maintainer asked whether the paper had considered Resonating Glyphic. It had not, so `../watch.py` follows it (id 194207, the buff on the group). What that took:

- **The scanner's fault (error 13 of section 5.2).** When a buff's caster is a summoned unit, the game can remove the unit first and write the buff's FADED with caster 0. `../scan.py` keyed copies by caster and never closed such a copy. A FADED with caster 0 that matches no copy now closes the copies of that ability on that unit whose caster has gone. `../blind/bscan.py` has the same fault and was left alone: it is frozen and published with its hash (#344).
- **The run.** It was made in `../glyphic_run/` first, with its probes in `../glyphic_run/probe/`. The fixed tools were then put into the survey, which ran itself again on the same 406 logs. Version 0.5.2's files are kept as `../data_paper_v05/`, `../out_paper_v05/`, `../tools_paper_v05/` and `../paper_v05/`. `../data_knife/` did not change.
- **The glyphic's strength.** `../glyphic_pulses.py`, `../glyphic_strength.py` and `../glyphic_checks.py` (the last three steps before the tables in `../run_chain.sh`).
- **The text** was made from version 0.5.2's source by `../glyphic_run/paper/draft_v06.py`, which lists every addition and every refreshed number. `compare_v052_v06.txt` lists what moved.
- **Not run again:** `cast_between.py`, `near_check.py`, `rule_cover.py`, `la_probe.py` and the blind pass. The reviewers' probes that the text quotes were run again in `../glyphic_run/review_b`, `review_c` (with `b1` and `b2`, the checks of critical chance) and `review_d`.
- **The PDF's links.** Until this version the four links to the blind pass's files were printed as `file:///` addresses that named this folder. `print_pdf.ps1` now prints a copy with the site's address in them, and `copy_to_site.py` refuses a PDF that holds a `file:` link. A text search of the PDF does not show them.
- **The review of the pull request (#362)** is answered in the list `REVIEW` of `draft_v06.py`; its gap calculation is kept as `../glyphic_run/probe/gap_in_bands.py`.
- **Typed numbers.** Version 0.5 left about two dozen of version 0.4's in the text. After every re-run, check the typed numbers against `../out/`, as "What is generated and what is typed" says.

## Version 0.7: Touch of Z'en and Exploitation by their strength at each hit

Version 0.6 reported that these two read almost nothing in the pairs where they faded, and did not know why. `../fade_run/` found the causes, and a separate run in `../v07_run/` corrected them. That run's tools, `data/` and `out/` are now the survey's own; version 0.6's are beside them as `../tools_paper_v06/`, `../data_paper_v06/`, `../out_paper_v06/` and `../paper_v06/`.

- **Touch of Z'en.** `../zen_scan.py` (a second pass over the raw logs) and `../zen_count.py` count its wearer's damage over time effects on the target at every hit; `../uplift.py` gives each hit that many points in the Vulnerabilities' sum.
- **Exploitation.** `../watch.py` follows it by the buff's ids (62319, 62320), because the Sorcerer's passive has the same name (error 14). `../uplift.py`, `../armour_model.py` and `../armour_buckets.py` value it with the armour debuffs and count it in their sum (`armour_sum` now takes the attacker's mask too). Its own pairs are kept out of the model's fit, so they test it (`../out/exploitation_test.json`).
- **The checks of section 4.11:** `../zen_exploit_checks.py` (its last line needs version 0.6's `_all_hits.npy`) and, for what the review asked, `../zen_exploit_gaps.py` (`zg` in the text's placeholders).
- **The review's corrections** are the pairs of `review_v07.py`, which `draft_v07.py` reads. The reviewer's own scripts are in `../review_g/`; section 5.4's test of one effect at a time is `mem.py` there, with its output in `mem.txt`. The last pairs of `review_v07.py` are the corrections from the review of pull request 370, which published this version.
- **The look:** one typeface for text, tables and figures, and larger tables (`../font_review/`). In print an ordered list needs the wider indent it has (its first digit was cut off from 10 on), and the figures are 158 mm wide so that figure 3 fits under the text before it.
- **The run.** `../run_chain.sh`, then `../run_rest.sh` for the reviewers' probes that the text quotes, then `../v07_run/probe/gap_in_bands.py` for section 5.4. `glyphic_pulses.py` and `knife_scan.py` read only the raw logs, so version 0.6's outputs were copied.
- **The text** is made from `paper.src.v06.md` by `draft_v07.py`. It also freezes the older entries of the list of changes at the figures they were published with: until now they held live figures, so a new run rewrote them.
- **Typed numbers:** `../v07_run/probe/typed_moved.py` lists the numbers typed in the text whose output moved. `compare_v06_v07.txt` lists what moved in the built text.
- **Tables:** an effect that too few fights had (section 6.1's rule) has no cell in the table of section 4.2 either.
- **Elsewhere:** the project's formula guide, `docs/reference/damage-and-mitigation.md`, quotes this paper and needs its figures checked.

## Version 0.8: what a player keeps through their death, and names that two things share

Issue #680. The scanner closed every buff of a player at their death and never read the list in `PLAYER_INFO`, so buffs that stood on read as off. This run's tools, text and outputs are what came into the repository.

- **The rule** is `../outlast.py`; `../scan.py` calls it, `../test_scan.py` tests it on small written logs. `../rule_test.py` sets it against the hits, `../probe/signs.py` and `updated.py` ask the hits what each next line is worth (they need the scan `fixed/`, which marks the hits in doubt), and `../probe/bare_ends.py` says how the copies that only a list names end.
- **Seven names that two things share** (error 17): `ONLY_IDS` in `../watch.py`. Standard of Might's two buffs are told apart by `../standard.py`, which runs after `build_pairs.py`; `../probe/standard_own.py` measures both.
- **The run.** `../run_chain.py [jobs]` runs the steps of `run_chain.sh` in the order of what they read, a few at a time, then `run_rest.sh` and `../probe/gap_in_bands.py` (it came from `../v07_run/probe/`). `out/zen_exploit_checks.json` keeps version 0.7's `by_name` block, which needs version 0.6's scan.
- **The text** is made from `paper.src.v07.md` by `draft_v08.py`, and the corrections of the two reviews are the pairs of `review_v08.py`. The analysis reviewer's scripts are in `../review_h/`; `e4b_uptime.py` gives the limits of section 5.4 and `e4c_uptime.py` the skill's share in section 4.5 (run `e1_extract.py` first).
- **What moved** since version 0.7: `compare_v07_v08.txt`.
- **Elsewhere:** `src/credit_table.py` takes its factors from Appendix A (`tests/unit/test_credit_table.py` holds them to the published page), and `docs/reference/damage-and-mitigation.md` quotes the paper's figures.
