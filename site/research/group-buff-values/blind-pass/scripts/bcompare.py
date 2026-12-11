"""The comparison with the paper (issue #344, method v3): frozen with the other scripts before the confirm run,
run only after result_<set>.json's SHA-256 is posted, and given that hash.

Ledger. Its lines are bledger.py's, written by bledger.start and bledger.record: the fields bledger.py's module
text gives every line, with the stage "compare" and a run id of its own; the start line also
bledger.start_info's environment; and the arguments: "posted", the posted hash, and "deviation" when given.
After its start line it refuses, with an end line "refused: <why>" and exit status 1, when
  - result_<set>.json is missing, or the SHA-256 of its bytes is not the posted hash (the bytes hashed are the
    bytes read);
  - a key of the result's provenance "sha256" (bledger.hashes() when bresult.py ran: every script, b*.py and
    bpipe.sh, manifest.json, and the frozen copies of the paper's files, frozen/watch.py and frozen/effects.csv,
    null before the freeze) differs from bledger.hashes() now: every key of either side, a key on one side only
    included, and a file that either side could not read ("unreadable:<the error's type>") counted as differing;
  - a file this script reads from a reading's folder (bresult.COMPARE_READS) differs from the hash the result
    recorded (provenance "compare_inputs");
  - the paper's inputs fail their check (below).
A difference of the second or third kind is let through only with --deviation "<text>": the text goes into the
ledger lines ("args") and into compare_<set>.json (provenance "deviation"), with the names that differ
("differs"). Nothing lets the first or the last kind through. A refused end line carries "differs" too where
names differ. A run that stops on an error writes an end line "failed: <error>" (its type and message; a file
error names the file alone, not the folder on disk it is in). A finished run writes an end line "ok" with the
names that differ ("differs"), the SHA-256 of every input read ("inputs") and of compare_<set>.json ("output").
Every end line also carries result_<set>.json's SHA-256 as it is then ("result_sha256", null when missing).
It reads no pass, job or value json: what it compares comes from the result, the reading folders' files
(COMPARE_READS) and the paper's inputs. So the result's provenance "inputs" (those json's content hashes) is not
checked here; the posted hash commits to it.

The paper's inputs, watch.py (its lists of effects) and out/effects.csv (its factors), are read only from the
copies the freeze made beside the scripts (bledger.py freeze: frozen/watch.py and frozen/effects.csv). Each copy
is read once, and the SHA-256 of the bytes read must equal frozen.json's for it (its "sha256", keys
"frozen/watch.py" and "frozen/effects.csv") before they are used: watch.py is run from those bytes (no bytecode,
no other copy), the table parsed from them. The comparison refuses when frozen.json cannot be read or lacks
either hash, or a copy is missing, cannot be read or differs; on the confirm set also when there is no
frozen.json, or it was made for another set. Only on another set and before any freeze (no frozen.json) are the
paper's own files in the survey folder read instead. compare_<set>.json says which: "paper inputs" is "frozen"
or "live, not frozen"; its provenance holds the SHA-256 of the bytes read ("paper": keys "frozen/watch.py" and
"frozen/effects.csv", or "watch.py" and "effects.csv" when live) and of frozen.json (null when there is none),
and so does the end line ("inputs"). bledger.hashes() leaves the paper's own files out (nothing blind reads
them), so no result's provenance covers them: when they are read, before any freeze, these hashes are their only
record.

Entries: out/effects.csv's large-group rows (side, effect, hit kind) with |log f_P| >= log(1 + S), S the blind
pass's for "others" (brule.py's size rule: f_P is 1 + S or more, or 1/(1 + S) or less, the same distance from 1
on the log scale either way); f_P the paper's median, taken as fixed.

Matching: one unit per entry and reading, or none. A unit is bfit.py's: a bundle (bbundle.py) fitted as one
column under its head, or a single column. The entry's GAINED lines: the ids of the columns that carry its name
in the name reading (its own column and "#<id>" columns naming it; a renamed id only under the version that gave
it this name), less the paper's caster-less ids (watch.ALIASES); for an ONLY_IDS entry, its ids alone. A set of
columns covers the entry by (lines in both) / (lines in either), counted over their ids.
  name reading
    1. the column keyed by the entry's name on its side (not for an ONLY_IDS entry), when it covers COVER or
       more;
    2. else the unit whose "#<id>" columns that name the entry, and no other paper or placebo name of that side,
       together cover COVER or more;
    3. else not comparable: "line coverage" (some column carries the name), "ONLY_IDS entry", or "no column".
  id reading
    the column of the id carrying COVER or more of the entry's lines (an ONLY_IDS entry: its id), keyed "<id>"
    or "<id>|<name>" (a renamed id under this name); else not comparable ("line coverage", "no column").
  A matched unit is not comparable, why "mixed names", when its names (the logs' own names, bnames.py, of every
  column of its bundle) include a paper or placebo name of its side other than the entry's: its factor is not
  the entry's alone. One whose matched columns change in both directions against the head is not comparable,
  why "orientation". A unit bundled only with effects the paper does not follow is compared, marked bundled.
Rows: the matched unit's two class strata of the entry's hit kind (normal: normal direct and normal tick;
critical: critical direct and critical tick), its "others" column. In each, the large-fight factor: the median,
over the row's pairs from large fights (5 or more players), of the pooled fit's partial residuals
z = sign * residual + beta (bvalue.py's size factor). Its 90% and 95% intervals are calibrated as bvalue.py's
size factors are: bvalue.BOOT (2000) draws of the median of z over all the row's pairs (every size), then as
many of the large pairs' median, each resampling logs (bvalue.wmed_boot); k = the row's sandwich se
(bfit.py's real.csv, log scale: bipm.sandwich's times bipm.cluster_factor) / the sd of the first draws; the
large draws spread about their median by max(1, k) (bvalue.calibrate: widened where k > 1, never narrowed)
before their percentiles are taken. Where the first draws do not vary, k is null and the draws stay as drawn.
k matches the draws' sd to the se; the percentiles are the draws' own, not scaled to the t(df) quantile the pass
rule's intervals are built with. The log bootstrap holds every other coefficient and the drift where the pooled
fit put them, so the other columns' estimation error enters these intervals only through k: the share of the
error the bootstrap misses (the sandwich carries it) is taken to be the same on the large pairs as on all the
row's pairs. A row's draws come from its own stream, bvalue.row_rng("value <reading>", stratum, unit), <reading>
the reading's folder name, os.path.basename(os.path.normpath(folder)), as every stage names it: the stream
bvalue.py draws that row's size factors from (all its pairs first, then large). So a row's interval never
depends on which rows were drawn before it, and where bvalue.py publishes the row's large factor on all its
pairs (basis "all pairs") the two are the same. Each row records its k. A verdict whose interval ends within
Monte Carlo noise of the margin can turn on the stream: the seeds are fixed by the manifest, so a rerun gives
the same verdict.
A matched column of orientation -1 (bbundle.py: it always changes opposite to its head) is compared through its
head's factor turned over: the log factor, z's median and both intervals negated, lo and hi swapped (the pooled
factor inverted; k as it is). A row is judged when its pooled row is judged (brule.judged) and its large pairs
number N_MIN or more, from L_MIN or more effective logs and H_MIN or more effective players (pair counts); on
either side of the pooled row, a factor of exactly 1 included (bvalue.py's same-side rule is for valuation
only).
Verdict, one per entry and reading, by a fixed rule: of the two rows, the judged one with the most large pairs
decides (a tie: direct before tick); none judged: "not judged". With m = M on the log scale and d = the blind's
log factor - log f_P:
  same          the 90% interval of d inside (-m, m)
  different     the 90% interval of d wholly beyond m on one side
  inconclusive  otherwise
  in doubt      (besides) |log f_P| >= log(1 + S) + m and the 95% interval of the blind's log factor excludes
                log f_P by more than m
The deciding row's factor, its intervals and k are given with the verdict ("blind", "blind_lo90" and the
rest, "k"). Counted per reading over entries, each verdict and those in doubt: the paper's real effects
("entries") apart from its placebos ("placebo entries").
Per reading, also:
  paper missed it  a found "others" effect of kind "from another player" or "put on the enemy by players" whose
                   unit (every column of its bundle) carries no paper or placebo name of its side
  paper has it under S
                   every large-group row of the paper's real effects (not a placebo) whose factor is under S
                   (|log f_P| < log(1 + S): not an entry) and whose name a found unit carries on its side (a
                   find of either category and any kind; the names of every column of its bundle): the paper
                   put these at next to nothing in large groups, and the blind found them. Each with f_P
                   ("paper"), the finds carrying the name (category, unit, key, kind, rank, and "matched":
                   whether the matching rule picks that unit), and the name matched and judged as an entry is
                   (so the unit judged is the one the matching rule picks): the deciding row's factor and its
                   intervals beside f_P ("blind", "blind_lo90", "blind_hi90", "blind_lo95", "blind_hi95"), its
                   k, and the entries' verdict against f_P: same, different or inconclusive (in doubt cannot
                   apply: its gate needs |log f_P| >= log(1 + S) + m), or, where no row decides, "not judged"
                   (no judged row) or "not comparable" with its why (Matching, above), with no "blind" factor.
                   The margin is the entries' M, wider than dev's S (0.0075 on run1, the dev run made before the
                   fix rounds), so here "same" means only that the 90% interval of the blind's large factor lies
                   within the +-M equivalence margin of f_P (log scale): a blind factor several times further
                   from 1 than f_P can read same (round 2's check on run1, repeated in round 3: Burning critical,
                   name reading, blind 1.0074 [1.0050, 1.0105] against the paper's 1.0013, its log factor 5.9
                   times f_P's). Hence the factor and its intervals beside f_P. Counted per verdict
  paper has no large-group row
                   every find whose unit carries a real effect's name of the paper (its side) for which
                   out/effects.csv has no large-group row, with those names: no f_P to compare. Why: 10 of the
                   paper's real names have no large-group row (8 on the attacker side, Minor Slayer and
                   Aggressive Horn among them, and 2 on the target side; round 3's count on the paper's files of
                   2026-12-10), and a find whose only paper names are such names would be in no other list:
                   entries and under-S rows need a large-group row, and "paper missed it" takes only units that
                   carry no paper name. Counted
  placebo check    every found effect, both categories and every kind, whose unit carries a placebo name of its
                   side: "placebo" when all of its names are placebos, in two groups, "tied" (every one of its
                   placebo names in TIED, below) and "clean" (the rest: false finds); "mixed" (not comparable)
                   when it carries other names too. Each with its passing rows; a placebo find also with the
                   verdicts of the paper's large-group rows of its placebo names. Those rows ("paper placebo
                   rows": every one of the paper's large-group placebo rows, whatever the size of its factor)
                   are matched and judged as entries are, so the unit judged is the one the matching rule picks,
                   which need not be the find's (an ONLY_IDS placebo is judged by its id), and their verdicts are
                   counted. And per category: the placebo units (all names placebos) with a judged row in any
                   stratum, and those found, clean and tied
If "others" was not calibrated (S null) nothing is compared: every large-group row is an entry and "not
comparable" in both readings, why "others not calibrated", and so is every paper placebo row; "paper missed it"
and "paper has it under S" read "not comparable (others not calibrated)", in the counts too. A category not
calibrated has no finds (bpass.py): the placebo check's counts of placebo units found in it read "not
calibrated", never 0. compare_<set>.json records each category's calibration ("calibrated").
Names are the logs' own (bnames.py); the paper's lists are watch.py's, per side (SRC_* on the attacker, TGT_*
on the target).

TIED: {placebo name: the paper's real effect it is tied to}, frozen with this script.
Tied: dev-informed. The rule was written after Off Balance Immunity and Taunt passed on the development logs;
its first version counted starts and ends and tied five placebos; it was changed to count starts only (below),
and that version was measured once, on the development logs only, before the freeze. Of a placebo's starts on
a unit (it was not standing, then one copy is), 10% or more fall within 100 ms of a start
or end of any of the paper's real effects on that unit, and that share is at least 3 times the same share
counted 1 s after each start. Starts only: every effect on a unit ends in the same millisecond when the unit
dies. Dev: Off Balance Immunity 100.0% against 15.9% (6.3 times; 2,409 of its 2,411 starts fall within 100 ms
of a start or end of Off Balance); Minor Magickasteal 99.0% against 26.0% (3.8 times; with Overcharged). Not
tied: Taunt 55.3% against 25.0% (2.2 times), and the other 24. A tied placebo found is reported apart; any
other placebo found is a false find.

Usage: python -X utf8 -B bcompare.py <set> <posted sha256> [<dir>] [--deviation "<text>"]
       (after bresult.py and after its hash is posted; reads <dir>/result_<set>.json, <dir>/<set>_name and
       <dir>/<set>_id, frozen.json and the frozen copies of watch.py and out/effects.csv, or, on another set
       before any freeze, the survey's own files; dir: the scripts' own by default. -B as in bpipe.sh: no
       bytecode beside the scripts. --deviation=<text> is the same; a second or empty --deviation, another "--"
       option, or round 1's deviation=<text> prints this text, with no ledger line)
Writes <dir>/compare_<set>.json (sorted keys, rounded numbers, LF line ends); appends to ledger.jsonl beside
the scripts. Prints counts only.
"""
import hashlib
import io
import json
import math
import os
import re
import sys
import types

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import bfit  # noqa: E402
import bledger  # noqa: E402
import brule  # noqa: E402
from bpass import clean, label, table  # noqa: E402
from bresult import compare_inputs, sha  # noqa: E402
from bvalue import calibrate, eff_count, row_rng, wmed_boot  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
FROZEN_JSON = os.path.join(HERE, "frozen.json")
# The paper's files: (name, its path in the survey folder, frozen.json's key of its frozen copy, which is also
# the copy's path from the scripts' folder).
PAPER_FILES = (("watch.py", ("watch.py",), "frozen/watch.py"),
               ("effects.csv", ("out", "effects.csv"), "frozen/effects.csv"))
FROZEN = "frozen"
LIVE = "live, not frozen"

M = 0.01
COVER = 0.8
CATS = ("others", "own")
HITS = {"normal": ("normal direct", "normal tick"), "critical": ("critical direct", "critical tick")}
SIDE = {"attacker": 0, "target": 1}
MISSED_KINDS = ("from another player", "put on the enemy by players")
TIED = {"Off Balance Immunity": "Off Balance", "Minor Magickasteal": "Overcharged"}
NOT_CAL = "not comparable (others not calibrated)"
NOT_CALIBRATED = "not calibrated"


class Refused(Exception):
    """A refusal (the module text): its reason, and the names that differ where some do."""

    def __init__(self, why, differs=None):
        super().__init__(why)
        self.differs = differs


def error_text(ex):
    """An error as the ledger takes it: its type and message, a file error naming the file but not its folder."""
    if isinstance(ex, OSError) and ex.filename:
        return f"{type(ex).__name__}: {ex.strerror}: {os.path.basename(str(ex.filename))}"
    return f"{type(ex).__name__}: {ex}"


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def unreadable(v):
    """A value bledger.hashes() gives a file that exists and could not be read ("unreadable:<type>")."""
    return isinstance(v, str) and v.startswith("unreadable:")


def differing(then, now):
    """The keys of either side whose values differ, or that either side could not read (the module text)."""
    return sorted(k for k in set(then) | set(now)
                  if then.get(k) != now.get(k) or unreadable(then.get(k)) or unreadable(now.get(k)))


def paper_inputs(s):
    """The paper's files as bytes, read and checked as the module text says: ({name: bytes}, "frozen" or "live,
    not frozen", {the file's key: the SHA-256 of the bytes read}, frozen.json's SHA-256 or None). Raises
    Refused when the check fails."""
    if not os.path.exists(FROZEN_JSON):
        if s == "confirm":
            raise Refused("no frozen.json: the confirm comparison reads only the frozen copies of the paper's "
                          "files")
        raw = {name: read_bytes(os.path.join(SURVEY, *rel)) for name, rel, _ in PAPER_FILES}
        return raw, LIVE, {name: hashlib.sha256(b).hexdigest() for name, b in raw.items()}, None
    try:
        fj = read_bytes(FROZEN_JSON)
        fr = json.loads(fj.decode("utf-8"))
        want = {key: fr["sha256"].get(key) for _, _, key in PAPER_FILES}
        fset = fr.get("set")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as ex:
        raise Refused(f"frozen.json cannot be read ({type(ex).__name__})")
    if s == "confirm" and fset != "confirm":
        raise Refused(f"frozen.json was made for set {fset}, not confirm")
    raw, got = {}, {}
    for name, _, key in PAPER_FILES:
        if not want[key]:
            raise Refused(f"frozen.json lists no hash for {key}")
        p = os.path.join(HERE, *key.split("/"))
        if not os.path.isfile(p):
            raise Refused(f"{key} is missing")
        try:
            b = read_bytes(p)
        except OSError as ex:
            raise Refused(f"{key} cannot be read ({type(ex).__name__})")
        h = hashlib.sha256(b).hexdigest()
        if h != want[key]:
            raise Refused(f"{key} differs from frozen.json")
        raw[name], got[key] = b, h
    return raw, FROZEN, got, hashlib.sha256(fj).hexdigest()


class Paper:
    """The paper's lists (watch.py, run from the bytes paper_inputs read) and its table (effects.csv, parsed from
    them): per side (0 attacker, 1 target) its real effects and placebos; ONLY_IDS and the caster-less ids as
    strings; how they were read and the hashes of what was read."""

    def __init__(self, raw, how, files, frozen_json):
        w = types.ModuleType("watch")
        exec(compile(raw["watch.py"], "watch.py", "exec"), w.__dict__)
        self.real = {0: frozenset(w.SRC_REAL), 1: frozenset(w.TGT_REAL)}
        self.placebo = {0: frozenset(w.SRC_PLACEBO), 1: frozenset(w.TGT_PLACEBO)}
        self.names = {sd: self.real[sd] | self.placebo[sd] for sd in (0, 1)}
        self.only_ids = {k: {x.decode() for x in v} for k, v in w.ONLY_IDS.items()}
        self.aliases = {x.decode() for x in w.ALIASES}
        self.effects = pd.read_csv(io.BytesIO(raw["effects.csv"]))
        self.how, self.files, self.frozen_json = how, files, frozen_json


def oriented(f, o):
    """A large-factor record (in the head's direction) taken in a column's orientation o: for o = -1 the log
    factor, the median and both intervals negated, lo and hi swapped (k as it is)."""
    if f is None:
        return None
    g = dict(f, orientation=o, pooled_beta=o * f["pooled_beta"], pooled_factor=math.exp(o * f["pooled_beta"]))
    if o < 0 and "median" in f:
        g.update(median=-f["median"], lo90=-f["hi90"], hi90=-f["lo90"], lo95=-f["hi95"], hi95=-f["lo95"])
    return g


class Reading:
    def __init__(self, folder):
        self.folder = folder
        self.data = bfit.Data(folder)
        self.cols = [tuple(c) for c in self.data.meta["columns"]]
        self.col_of = {c: j for j, c in enumerate(self.cols)}
        self.ids = self.data.meta["ids"]                      # key -> {id: GAINED lines}
        with open(os.path.join(folder, "_all", "names.json"), encoding="utf-8") as fh:
            self.names = json.load(fh)                         # key -> {name: count}
        real = label(table(pd.read_csv(os.path.join(folder, "_fit", "real.csv"))), self.data.ncol)
        real["judged"] = brule.judged(real)
        self.real = real
        self.drop = np.load(os.path.join(folder, "_fit", "drop.npy"))
        self.members = {g["head"]: [x for x, _o in g["members"]] for g in self.data.bundles["groups"]}
        self.hash_keys = {0: [], 1: []}
        for side, key in self.cols:
            if key.startswith("#"):
                self.hash_keys[side].append(key)
        self.D = {}
        self.F = {}
        # bvalue.py's: a row's stream is the valuation's, under the reading's name as every stage takes it
        self.tag = f"value {os.path.basename(os.path.normpath(folder))}"
        bfit._DATA = self.data

    def names_of(self, key):
        if key in self.names and self.names[key]:
            return set(self.names[key])
        return {key} if not key.startswith("#") and not key[:1].isdigit() else set()

    def unit_cols(self, unit):
        return self.members.get(unit, [unit])

    def unit_names(self, unit):
        nm = set()
        for c in self.unit_cols(unit):
            nm |= self.names_of(self.cols[c][1])
        return nm

    def bundle_of(self, unit):
        """A bundle's columns as [key, orientation], or None for a single column."""
        cs = self.unit_cols(unit)
        return [[self.cols[c][1], int(self.data.ori[c])] for c in cs] if len(cs) > 1 else None

    def large_factor(self, stratum, unit, o=1):
        """The large-fight factor of a unit's row in a stratum, in orientation o (one calibrated bootstrap per
        row, from the row's own stream)."""
        if (stratum, unit) not in self.F:
            self.F[(stratum, unit)] = self._large(stratum, unit)
        return oriented(self.F[(stratum, unit)], o)

    def _large(self, stratum, unit):
        if stratum not in self.D:
            D = bfit.design(self.data, bfit.stratum_mask(self.data, stratum, self.drop))
            kind = "class" if bfit.STRATA[stratum][1] is None else "typed"
            r = np.load(os.path.join(self.data.fitdir, f"real_resid_{kind}.npy"), mmap_mode="r")
            fs = np.array([0 if f["size"] == "large" else 1 for f in self.data.meta["fights"]], dtype=np.int8)
            self.D[stratum] = (D, np.asarray(r[D["idx"]], dtype=np.float64), {u: j for j, u in enumerate(D["units"].tolist())},
                               fs[np.asarray(self.data.fight)[D["idx"]]])
        D, res, pos, sz = self.D[stratum]
        row = self.real[(self.real.stratum == stratum) & (self.real.unit == unit)]
        if unit not in pos or not len(row):
            return None
        j = pos[unit]
        a0, a1 = D["colptr"][j], D["colptr"][j + 1]
        rows, sg = D["rows"][a0:a1], D["sgn"][a0:a1]
        s = sz[rows] == 0
        n = int(s.sum())
        beta, se = float(row.beta.iloc[0]), float(row.se.iloc[0])
        out = {"pooled_judged": bool(row.judged.iloc[0]), "pooled_beta": beta, "n": n, "judged": False}
        if n >= brule.N_MIN:
            lg, pl = D["log"][rows][s], D["pl"][rows][s]
            el, ep = eff_count(lg), eff_count(pl)
            out.update({"eff_logs": el, "eff_players": ep})
            if el >= brule.L_MIN and ep >= brule.H_MIN:
                bfit._DATA = self.data                          # row_rng's seed: this reading's manifest
                rng = row_rng(self.tag, stratum, unit)
                z = sg * res[rows] + beta
                _, pooled = wmed_boot(z, D["log"][rows], rng)   # all the row's pairs, every size: k's draws
                med, draws = wmed_boot(z[s], lg, rng)
                draws, k = calibrate(draws, pooled, se)
                q = np.percentile(draws, [2.5, 5, 95, 97.5])
                out.update({"median": med, "lo95": q[0], "lo90": q[1], "hi90": q[2], "hi95": q[3], "k": k,
                            "judged": out["pooled_judged"]})
        return out


def entry_lines(P, rd_name, entry):
    """The entry's GAINED lines by id (reading by name's counts): for an ONLY_IDS entry, its ids under any key;
    else the ids of the keys that carry its name (its own column, "#<id>" columns naming it; a renamed id only
    under the version that gave it this name), less the paper's caster-less ids."""
    lines = {}
    if entry in P.only_ids:
        want = P.only_ids[entry]
        keys = list(rd_name.ids)
    else:
        want = None
        keys = [k for k in rd_name.ids if k == entry or entry in rd_name.names.get(k, {})]
    for key in keys:
        for aid, c in rd_name.ids.get(key, {}).items():
            if (aid in want) if want is not None else (aid not in P.aliases):
                lines[aid] = lines.get(aid, 0) + c
    return lines


def cover(kl, lines, tot):
    """(lines in both) / (lines in either) of a set of columns' lines by id (kl) and the entry's (lines)."""
    both = sum(c for a, c in kl.items() if a in lines)
    either = sum(kl.values()) + tot - both
    return both / either if either else 0.0


def match(P, R, rd, side, entry, lines):
    """The entry's matched columns in one reading (all of one unit) as (columns, how, cover, why not)."""
    tot = sum(lines.values())
    if rd == "name":
        best, named = None, (side, entry) in R.col_of
        if named and entry not in P.only_ids:
            best = cover(R.ids.get(entry, {}), lines, tot)
            if best >= COVER:
                return [R.col_of[(side, entry)]], "name", best, None
        others = P.names[side] - {entry}
        by_unit = {}
        for k in R.hash_keys[side]:
            nm = R.names_of(k)
            if entry in nm and not (nm & others):
                c = R.col_of[(side, k)]
                by_unit.setdefault(int(R.data.unit[c]), []).append(c)
        for u in sorted(by_unit):
            kl = {}
            for c in by_unit[u]:
                for a, n in R.ids.get(R.cols[c][1], {}).items():
                    kl[a] = kl.get(a, 0) + n
            cv = cover(kl, lines, tot)
            if cv >= COVER:
                return by_unit[u], "#<id>", cv, None
            best = cv if best is None else max(best, cv)
        if best is not None:
            return [], None, best, "line coverage"
        return [], None, None, "ONLY_IDS entry" if entry in P.only_ids else "no column"
    if not tot:
        return [], None, None, "no column"
    aid, c = max(lines.items(), key=lambda x: (x[1], x[0]))
    cv = c / tot
    if cv < COVER and entry not in P.only_ids:
        return [], None, cv, "line coverage"
    cols = sorted(R.col_of[(side, k)] for k in (aid, f"{aid}|{entry}") if (side, k) in R.col_of)
    if not cols:
        return [], None, cv, "no column"
    u = int(R.data.unit[cols[0]])
    return [x for x in cols if int(R.data.unit[x]) == u], "id", cv, None


def entry_rows(large, S):
    """The paper's large-group rows that are entries at S: |log f_P| >= log(1 + S); all of them when S is null."""
    return large if S is None else large[np.log(large["median"]).abs() >= math.log1p(S)]


def tost(f, fP, S):
    """The verdict of a judged row (large-factor record, log scale) against f_P."""
    lp = math.log(fP)
    lo, hi = f["lo90"] - lp, f["hi90"] - lp
    if -M < lo and hi < M:
        v = "same"
    elif lo > M or hi < -M:
        v = "different"
    else:
        v = "inconclusive"
    doubt = None if S is None else bool(abs(lp) >= math.log1p(S) + M and (f["lo95"] - lp > M or lp - f["hi95"] > M))
    return {"verdict": v, "in_doubt": doubt}


def row_out(st, f):
    r = {"stratum": st, "judged": False, "n": 0}
    if f is None:
        return r
    r.update({k: f[k] for k in ("judged", "n", "pooled_judged", "pooled_factor", "orientation")})
    r.update({k: f[k] for k in ("eff_logs", "eff_players", "k") if k in f})
    if "median" in f:
        r.update({"factor": math.exp(f["median"]), "lo90": math.exp(f["lo90"]), "hi90": math.exp(f["hi90"]),
                  "lo95": math.exp(f["lo95"]), "hi95": math.exp(f["hi95"])})
    return r


def judge_unit(R, unit, o, hits, fP, S):
    """The verdict through one unit's "others" column in orientation o: the judged row of the hit kind's two
    class strata with the most large pairs (a tie: direct first), or "not judged"."""
    fs = [(st, R.large_factor(st, unit, o)) for st in HITS[hits]]
    rows = [row_out(st, f) for st, f in fs]
    judged = [(f["n"], -i, st, f) for i, (st, f) in enumerate(fs) if f is not None and f["judged"]]
    if not judged:
        return {"verdict": "not judged", "in_doubt": None, "rows": rows}
    _n, _i, st, f = max(judged, key=lambda x: (x[0], x[1]))
    return {**tost(f, fP, S), "stratum": st, "blind": math.exp(f["median"]), "blind_lo90": math.exp(f["lo90"]),
            "blind_hi90": math.exp(f["hi90"]), "blind_lo95": math.exp(f["lo95"]), "blind_hi95": math.exp(f["hi95"]),
            "k": f.get("k"), "rows": rows}


def judge_entry(P, R, rd, side, entry, hits, fP, S, lines):
    """One entry's verdict in one reading."""
    cols, how, cv, why = match(P, R, rd, side, entry, lines)
    if not cols:
        return {"verdict": "not comparable", "why": why, "cover": cv}
    unit = int(R.data.unit[cols[0]])
    rec = {"match": [R.cols[c][1] for c in cols], "how": how, "cover": cv, "unit": R.cols[unit][1],
           "bundled": R.bundle_of(unit) is not None, "bundle": R.bundle_of(unit)}
    oris = sorted({int(R.data.ori[c]) for c in cols})
    if len(oris) > 1:
        return {**rec, "verdict": "not comparable", "why": "orientation"}
    rec["orientation"] = oris[0]
    nm = R.unit_names(unit)
    mixed = (nm & P.names[side]) - {entry}
    if mixed:
        return {**rec, "verdict": "not comparable", "why": "mixed names", "other_names": sorted(mixed)}
    return {**rec, **judge_unit(R, unit, oris[0], hits, fP, S)}


def paper_missed(P, R, found):
    out = []
    for e in found:
        if e["cat"] != "others" or e["kind"] not in MISSED_KINDS:
            continue
        side = e["side"]
        nm = R.unit_names(e["effect"])
        if not (nm & P.names[side]):
            out.append({"effect": e["effect"], "key": e["key"], "side": side, "kind": e["kind"], "rank": e["rank"],
                        "names": sorted(nm)})
    return out


def under_s(P, R, rd, found, large, S, lines_of, rd_name):
    """"Paper has it under S" (the module text; None when S is null) and "paper has no large-group row": the
    paper's large-group rows of real effects under S whose name a find carries, each with its finds and judged as
    an entry is; and the finds carrying a real effect's name that has no large-group row."""
    by = {}
    for p in large[~large.placebo.astype(bool)].itertuples():
        by.setdefault((SIDE[p.on], p.effect), []).append(p)
    rows, none = {}, []
    for e in found:
        side, u = e["side"], e["effect"]
        names = sorted(R.unit_names(u) & P.real[side])
        if not names:
            continue
        f = {"cat": e["cat"], "effect": u, "key": e["key"], "kind": e["kind"], "rank": e["rank"]}
        if any((side, x) not in by for x in names):
            none.append({**f, "side": side, "names": [x for x in names if (side, x) not in by]})
        if S is None:
            continue
        for x in names:
            for p in by.get((side, x), []):
                if abs(math.log(p.median)) >= math.log1p(S):
                    continue                    # an entry: compared there
                rec = rows.setdefault((side, x, p.hits), {"side": side, "effect": x, "hits": p.hits,
                                                          "paper": float(p.median), "finds": []})
                rec["finds"].append(dict(f))
    if S is None:
        return None, none
    out = []
    for key in sorted(rows):
        rec = rows[key]
        lines = lines_of.setdefault(rec["effect"], entry_lines(P, rd_name, rec["effect"]))
        v = judge_entry(P, R, rd, rec["side"], rec["effect"], rec["hits"], rec["paper"], S, lines)
        for f in rec["finds"]:
            f["matched"] = v.get("unit") == f["key"]
        out.append({**rec, **v})
    return out, none


def placebo_check(P, R, found, placebo_verdicts, calibrated):
    """The found effects carrying a placebo name ("clean", "tied", "mixed") and, per category, the placebo units
    judged and found (clean and tied; found "not calibrated" in a category with no S). placebo_verdicts: (side,
    name, hits) -> the verdict of the paper's large-group placebo row, matched and judged as an entry is."""
    groups = {"clean": [], "tied": [], "mixed": []}
    for e in found:
        side, u = e["side"], e["effect"]
        nm = R.unit_names(u)
        Pn = nm & P.placebo[side]
        if not Pn:
            continue
        rec = {"cat": e["cat"], "effect": u, "key": e["key"], "side": side, "kind": e["kind"], "rank": e["rank"],
               "names": sorted(nm), "placebo_names": sorted(Pn), "bundle": R.bundle_of(u), "rows": e["rows"],
               "tied_to": {x: TIED[x] for x in sorted(Pn) if x in TIED}}
        if nm != Pn:
            groups["mixed"].append(rec)
            continue
        rec["paper"] = [v for k, v in sorted(placebo_verdicts.items()) if k[0] == side and k[1] in Pn]
        groups["tied" if all(x in TIED for x in Pn) else "clean"].append(rec)
    found_set = {(e["cat"], e["effect"]) for e in found}
    jr = R.real[R.real.judged & ~R.real.decoy]
    judged = set(zip(jr.cat, jr.effect.astype(int)))
    units = {c: {g: {"judged": 0, "found": 0 if calibrated[c] else NOT_CALIBRATED} for g in ("clean", "tied")}
             for c in CATS}
    for u in range(R.data.ncol):
        if int(R.data.unit[u]) != u:
            continue                                     # a bundle's member: counted under its head
        nm = R.unit_names(u)
        if not nm or not nm <= P.placebo[R.cols[u][0]]:
            continue
        g = "tied" if all(x in TIED for x in nm) else "clean"
        for c in CATS:
            units[c][g]["judged"] += int((c, u) in judged)
            if calibrated[c]:
                units[c][g]["found"] += int((c, u) in found_set)
    return groups, units


def tally(rows):
    out = {}
    for v in rows:
        out[v["verdict"]] = out.get(v["verdict"], 0) + 1
    return out


def compare(s, posted, base, dev):
    """Check the result and the files against the posted hash and the result's provenance, read the paper's
    inputs, compare, write compare_<set>.json. Returns (its path, the inputs' hashes, the names that differ,
    the counts)."""
    rpath = os.path.join(base, f"result_{s}.json")
    if not os.path.exists(rpath):
        raise Refused(f"result_{s}.json is missing")
    raw = read_bytes(rpath)
    got = hashlib.sha256(raw).hexdigest()
    if got != posted:
        raise Refused(f"result_{s}.json's SHA-256 is not the posted hash")
    res = json.loads(raw.decode("utf-8"))
    prov = res["provenance"]
    now = bledger.hashes()
    differs = differing(prov.get("sha256") or {}, now)
    data_now = compare_inputs(base, s)
    differs += differing(prov.get("compare_inputs") or {}, data_now)
    if differs and dev is None:
        raise Refused("differs from the result's provenance: " + ", ".join(differs), differs)
    try:
        P = Paper(*paper_inputs(s))
    except Refused as r:
        raise Refused(str(r), differs or None)          # the end line names what --deviation let through too
    S = res["calibration"]["S"].get("others")
    calibrated = {c: res["calibration"]["S"].get(c) is not None for c in CATS}
    large = P.effects[P.effects.group == "large"].sort_values(["on", "effect", "hits"])
    rds = {rd: Reading(os.path.join(base, f"{s}_{rd}")) for rd in ("name", "id")}
    lines_of = {}
    entries = []
    for p in entry_rows(large, S).itertuples():
        side = SIDE[p.on]
        lines = lines_of.setdefault(p.effect, entry_lines(P, rds["name"], p.effect))
        rec = {"side": side, "effect": p.effect, "hits": p.hits, "paper": float(p.median), "placebo": bool(p.placebo),
               "lines": sum(lines.values())}
        for rd, R in rds.items():
            rec[rd] = ({"verdict": "not comparable", "why": "others not calibrated"} if S is None
                       else judge_entry(P, R, rd, side, p.effect, p.hits, float(p.median), S, lines))
        entries.append(rec)
    missed, checks, under, nolarge, counts = {}, {}, {}, {}, {}
    for rd, R in rds.items():
        found = res[f"found_{rd}"]
        missed[rd] = NOT_CAL if S is None else paper_missed(P, R, found)
        pv = {}
        for p in large[large.placebo.astype(bool)].itertuples():
            side = SIDE[p.on]
            rec = {"side": side, "effect": p.effect, "hits": p.hits, "paper": float(p.median)}
            if S is None:
                rec.update({"verdict": "not comparable", "why": "others not calibrated"})
            else:
                lines = lines_of.setdefault(p.effect, entry_lines(P, rds["name"], p.effect))
                rec.update(judge_entry(P, R, rd, side, p.effect, p.hits, float(p.median), S, lines))
            pv[(side, p.effect, p.hits)] = rec
        groups, units = placebo_check(P, R, found, pv, calibrated)
        checks[rd] = {**groups, "units": units, "paper placebo rows": list(pv.values())}
        u_rows, nolarge[rd] = under_s(P, R, rd, found, large, S, lines_of, rds["name"])
        under[rd] = NOT_CAL if u_rows is None else u_rows
        c = {"entries": {}, "placebo entries": {}, "in doubt": {"entries": 0, "placebo entries": 0},
             "paper missed it": NOT_CAL if S is None else len(missed[rd]),
             "placebo found": {g: len(groups[g]) for g in ("clean", "tied")},
             "mixed found": len(groups["mixed"]), "paper placebo rows": tally(pv.values()),
             "paper has it under S": NOT_CAL if u_rows is None else tally(u_rows),
             "paper has no large-group row": len(nolarge[rd])}
        for e in entries:
            v, g = e[rd], "placebo entries" if e["placebo"] else "entries"
            c[g][v["verdict"]] = c[g].get(v["verdict"], 0) + 1
            c["in doubt"][g] += int(bool(v.get("in_doubt")))
        counts[rd] = c
    doc = {"M": M, "COVER": COVER, "S": S, "others calibrated": S is not None, "calibrated": calibrated,
           "TIED": TIED, "paper inputs": P.how, "entries": entries, "paper_missed_it": missed,
           "paper has it under S": under, "paper has no large-group row": nolarge, "placebo_check": checks,
           "counts": counts, "result_sha256": got,
           "provenance": {"sha256": now, "compare_inputs": data_now, "deviation": dev, "differs": differs,
                          "paper": P.files, "frozen.json": P.frozen_json}}
    path = os.path.join(base, f"compare_{s}.json")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(clean(doc), fh, indent=1, sort_keys=True)
    inputs = {f"result_{s}.json": got, **P.files, "frozen.json": P.frozen_json, **data_now}
    return path, inputs, differs, counts


def arguments(argv):
    """(set, posted hash, dir or None, deviation text or None) from the command line (the module's Usage);
    anything else prints the module text and exits."""
    dev, pos, i = None, [], 0
    while i < len(argv):
        a = argv[i]
        if a == "--deviation" or a.startswith("--deviation="):
            if dev is not None:
                raise SystemExit(__doc__)
            if a == "--deviation":
                if i + 1 >= len(argv):
                    raise SystemExit(__doc__)
                dev, i = argv[i + 1].strip(), i + 2
            else:
                dev, i = a[len("--deviation="):].strip(), i + 1
            if not dev:
                raise SystemExit(__doc__)
            continue
        if a.startswith("--") or a.startswith("deviation="):        # the latter: round 1's form, now --deviation
            raise SystemExit(__doc__)
        pos.append(a)
        i += 1
    if len(pos) not in (2, 3) or not re.fullmatch(r"[0-9a-fA-F]{64}", pos[1]):
        raise SystemExit(__doc__)
    return pos[0], pos[1].lower(), (pos[2] if len(pos) > 2 else None), dev


def main():
    s, posted, d, dev = arguments(sys.argv[1:])
    base = os.path.abspath(d) if d else HERE
    args = {"posted": posted, **({"deviation": dev} if dev is not None else {})}
    rpath = os.path.join(base, f"result_{s}.json")
    bledger.start(s, "compare", args)
    try:
        path, inputs, differs, counts = compare(s, posted, base, dev)
    except Refused as r:
        bledger.record("end", s, "compare", f"refused: {r}"[:500], args, rpath,
                       {"differs": r.differs} if r.differs else None)
        raise SystemExit(f"bcompare: refused: {r}")
    except BaseException as ex:
        bledger.record("end", s, "compare", f"failed: {error_text(ex)}"[:500], args, rpath)
        raise
    bledger.record("end", s, "compare", "ok", args, rpath,
                   {"differs": differs, "inputs": inputs, "output": {os.path.basename(path): sha(path)}})
    print("counts:", json.dumps(counts, sort_keys=True))
    print("wrote", os.path.basename(path), "| ledger: compare ok" + (" (deviation)" if dev else ""))


if __name__ == "__main__":
    main()
