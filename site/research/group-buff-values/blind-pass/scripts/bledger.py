"""An append-only record of every pipeline run (issue #344, method v3), ledger.jsonl beside the scripts; and the
freeze before the confirm run: frozen.json beside the scripts, and frozen copies of the paper's watch.py and
out/effects.csv in frozen/ beside the scripts (once frozen.json exists, bcompare.py reads the paper's files only
from these copies; before any freeze, a comparison on a set other than confirm reads the paper's own files).

The ledger: one JSON line per event (sorted keys), appended, never rewritten. Every line holds the UTC time, the
event, the set, the stage, the outcome, the run's id ("run": made at the run's start; bpipe.sh hands it to the
later lines as BLIND_RUN_ID), the SHA-256 of every file hashes() covers, "frozen" (frozen.json's SHA-256, the set
it was made for, and "differ": what now differs from it, [] when nothing does; null when there is no
frozen.json), "pycache" (whether a __pycache__ folder stands beside the scripts), and, when given, the run's
arguments ("args"). The events:
  start   a run's start (bpipe.sh's, stage "pipeline"; bcompare.py's, stage "compare"), with its arguments;
          also python's version, the platform, the CPU count, numpy's version with its BLAS (and the BLAS
          build's configuration) and LAPACK, pandas's version, the BLAS thread settings, the bytecode settings
          (python's -B flag, PYTHONDONTWRITEBYTECODE, and "pycache_prefix", sys.pycache_prefix: null when python
          reads bytecode only from the __pycache__ beside each source, as under bpipe.sh, which unsets
          PYTHONPYCACHEPREFIX), and "unfinished": the ids of the set's earlier runs that have a start line and
          no end line (killed with no chance to record it: kill -9, a power cut; or still running). "bledger.py
          start" prints the new run's id, and nothing else
  stage   a stage of the run that ended with exit code 0 (one line per stage)
  end     a bpipe.sh run's end: outcome "ok" (stage "pipeline") with "result_sha256", result_<set>.json's
          SHA-256 (null when it is missing, "unreadable:<the exception's type>" when it cannot be read);
          or the stage the run stopped in, with outcome "failed rc=<exit code>" (a command failed) or
          "aborted by SIG<name> rc=<exit code>" / "aborted by signal <n> rc=<exit code>" (Ctrl+C, a closed
          window, a kill). A bcompare.py run's end (stage "compare"): "ok", "refused: <why>" or "failed:
          <error>", with "result_sha256" the same way (bcompare.py's module text)
  freeze  frozen.json written; outcome its SHA-256; "replaced": the SHA-256 of the frozen.json it replaced
  write   a file written, outcome its SHA-256: manifest.json (bmanifest.py write: set "dev+confirm", stage
          "manifest"), or result_<set>.json (bresult.py: stage "result", with "result_sha256" and "replaced",
          the SHA-256 of the result_<set>.json it replaced, null when there was none)
A start line with no end line of its run id is a run that was killed with no chance to record it, or is still
running. unfinished() reads the ledger as bytes, line by line: a line that cannot be decoded (UTF-8) or parsed
(JSON) is skipped, and so is one that is not a JSON object or has no run id.

hashes() covers every b*.py here, bpipe.sh, manifest.json and the frozen copies (keys "frozen/watch.py" and
"frozen/effects.csv"). It does not cover the paper's own watch.py and out/effects.csv: nothing blind reads them,
and bcompare.py reads only the copies once frozen.json exists, so the paper may change after the freeze. A missing
manifest.json or frozen copy has a null hash (the copies' until the first freeze); a missing script has no key; a
file that exists but cannot be read (a folder of that name, a locked file) has "unreadable:<the exception's
type>" in place of a hash, never an exception.

The freeze ("freeze <set>"): first the paper's watch.py and out/effects.csv are copied byte for byte into
frozen/watch.py and frozen/effects.csv, replacing older copies, and frozen/__pycache__ is deleted (no bytecode of
an older copy can be run); then frozen.json is written: {"set", "sha256": hashes(), "env": the versions of
python, numpy and pandas}, sorted keys and nothing else, so the same files and versions give the same bytes; its
SHA-256 is printed (to be posted). The freeze stops (exit 1 with a message, no traceback), with nothing changed,
when manifest.json or a paper file is missing, a file hashes() covers (a frozen copy among them) or a paper file
cannot be read, or frozen.json is not a file or cannot be read. It stops before frozen.json is written, though
older copies may already be replaced (where they changed, a check names them until the next freeze), when a copy
cannot be written, frozen/__pycache__ cannot be deleted, a file hashes() covers is missing or cannot be read
after the copies, or a copy's hash is not its source's (the source changed while it was copied).
"check <set>" compares the files now with frozen.json: every key of either side (a file added or removed since
the freeze differs too, a frozen copy changed or removed since among them; so does a file that cannot be read
now, its hash being "unreadable:<type>"), each version, and on a confirm run the set frozen.json was made for (it
must be "confirm"; on any other set it is not compared). A frozen.json that cannot be read (an OS error: a
folder of that name, a locked file) or parsed is a difference, "frozen.json unreadable", never a crash. On the
confirm set a difference, or no frozen.json, stops with exit 1, naming what differs; on any other set it is
reported and the run goes on (exit 0). bpipe.sh checks once at the start of every run, and on a confirm run again
before every stage and before the end line.

"ks" prints bpass.py's KS, the number of sign-flip draws of each flip that bpipe.sh runs (bpass.py reads exactly
draws 0 to KS-1 of each flip). It parses bpass.py beside the scripts as text, with ast, and imports nothing from
here. It prints n only when bpass.py binds the name KS exactly once, anywhere at any depth, and that one binding
is a module-level statement "KS = <n>" with a single target, n an int literal (not a bool) of at least 1. Each of
these is a binding: the name KS stored or deleted (an assignment, a tuple or starred target, a for, with or
comprehension target, :=, an augmented or annotated assignment, del, a type alias); an import bound as KS, and
any star import (it may bind KS); a def or class named KS; "except ... as KS"; a match capture named KS; a
function argument named KS; a type parameter named KS; a global or nonlocal declaration of KS. A name bound only
at run time (through exec or globals()) is not seen. Anything else, or a bpass.py that cannot be read or parsed,
gives a plain message and exit status 2, and nothing on stdout.

From python: start(set, stage, args) writes a start line and returns the run's id (later lines of the process
carry it); record(event, set, stage, outcome, args, result, extra) appends any line.

Usage: bledger.py start <set> <stage> [<key>=<value> ...]
       bledger.py stage <set> <stage> [<key>=<value> ...]
       bledger.py end <set> <stage> <outcome> [result=<result json>] [<key>=<value> ...]
       bledger.py freeze <set>                 (copies the paper's files into frozen/, writes frozen.json)
       bledger.py check <set> [quiet]          (quiet: print nothing when everything matches)
       bledger.py ks                           (prints bpass.py's KS by the rule above, or exits with status 2)
"""
import ast
import datetime
import glob
import hashlib
import importlib.metadata
import json
import os
import platform
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SURVEY = os.path.dirname(HERE)
LEDGER = os.path.join(HERE, "ledger.jsonl")
FROZEN = os.path.join(HERE, "frozen.json")
FROZEN_DIR = os.path.join(HERE, "frozen")
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
UNREADABLE = "unreadable:"
# The paper's files the freeze copies (bcompare.py reads the copies): (the file's name in the survey folder, the
# file, hashes() key of its frozen copy, the copy). hashes() does not cover the paper's files themselves.
PAPER = (("watch.py", os.path.join(SURVEY, "watch.py"), "frozen/watch.py", os.path.join(FROZEN_DIR, "watch.py")),
         ("out/effects.csv", os.path.join(SURVEY, "out", "effects.csv"), "frozen/effects.csv",
          os.path.join(FROZEN_DIR, "effects.csv")))


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def file_hash(path):
    """path's SHA-256; None when there is no such file; "unreadable:<the exception's type>" when it exists but
    cannot be read (a folder of that name, a locked file, a file removed while it was read)."""
    if not os.path.exists(path):
        return None
    try:
        return sha(path)
    except OSError as ex:
        return UNREADABLE + type(ex).__name__


def unreadable(h):
    return isinstance(h, str) and h.startswith(UNREADABLE)


def hashes():
    """{name: SHA-256} of the files the freeze covers (the module text): every b*.py here and bpipe.sh (a missing
    one has no key), manifest.json and the frozen copies (null when missing); "unreadable:<type>" for a file that
    exists but cannot be read. Never raises for a file."""
    out = {}
    for p in sorted(glob.glob(os.path.join(HERE, "b*.py")) + [os.path.join(HERE, "bpipe.sh")]):
        h = file_hash(p)
        if h is not None:
            out[os.path.basename(p)] = h
    out["manifest.json"] = file_hash(os.path.join(HERE, "manifest.json"))
    for _, _, key, copy in PAPER:
        out[key] = file_hash(copy)
    return out


def versions():
    """The versions frozen with the code: python's, numpy's and pandas's (read without importing either)."""
    out = {"python": platform.python_version()}
    for name in ("numpy", "pandas"):
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = None
    return out


def frozen_state(which, cur):
    """frozen.json against the files now (cur: hashes()) and the versions now: {"sha256": frozen.json's (null
    when it cannot be read), "set": the set it was made for, "differ": the names that differ, a version as
    "env:<name>", and on the confirm set "set:<its set>" when it was made for another}; None when there is no
    frozen.json. A frozen.json that cannot be read (an OS error) or parsed gives "differ" ["frozen.json
    unreadable"] (a difference: the confirm set stops), never an exception. Its bytes are read once: the hash and
    the content are of the same bytes."""
    if not os.path.exists(FROZEN):
        return None
    out = {"sha256": None, "set": None, "differ": []}
    try:
        with open(FROZEN, "rb") as fh:
            raw = fh.read()
        out["sha256"] = hashlib.sha256(raw).hexdigest()
        fr = json.loads(raw.decode("utf-8"))
        out["set"] = fr["set"]
        env = versions()
        out["differ"] = sorted(k for k in set(fr["sha256"]) | set(cur) if fr["sha256"].get(k) != cur.get(k))
        out["differ"] += sorted(f"env:{k}" for k in set(fr["env"]) | set(env) if fr["env"].get(k) != env.get(k))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        out["differ"] = ["frozen.json unreadable"]
        return out
    if which == "confirm" and out["set"] != "confirm":
        out["differ"].append(f"set:{out['set']}")
    return out


def unfinished(which):
    """The ids of the set's runs in the ledger that have a start line and no end line. The ledger is read as
    bytes; a line that cannot be decoded (UTF-8) or parsed (JSON), or is not a JSON object with a run id, is
    skipped."""
    started, ended = [], set()
    if os.path.exists(LEDGER):
        with open(LEDGER, "rb") as fh:
            for raw in fh:
                try:
                    r = json.loads(raw.decode("utf-8"))
                except ValueError:                  # UnicodeDecodeError and JSONDecodeError among them
                    continue
                run = r.get("run") if isinstance(r, dict) else None
                if not isinstance(run, str) or not run or r.get("set") != which:
                    continue
                if r.get("event") == "start":
                    started.append(run)
                elif r.get("event") == "end":
                    ended.add(run)
    return [x for x in started if x not in ended]


def start_info(which):
    """What a start line holds beyond every line's fields (the module text), with the new run's id."""
    import numpy as np
    now = datetime.datetime.now(datetime.timezone.utc)
    cfg = np.show_config(mode="dicts") if "mode" in np.show_config.__code__.co_varnames else {}
    blas = cfg.get("Build Dependencies", {}).get("blas", {})
    return {"run": now.strftime("%Y%m%dT%H%M%SZ") + "-" + os.urandom(4).hex(),
            "python": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(),
            "numpy": {"version": np.__version__, "blas": blas.get("name"), "blas_version": blas.get("version"),
                      "blas_config": blas.get("openblas configuration"),
                      "lapack": cfg.get("Build Dependencies", {}).get("lapack", {}).get("name")},
            "pandas": versions()["pandas"],
            "threads": {k: os.environ.get(k) for k in THREADS},
            "bytecode": {"dont_write": bool(sys.flags.dont_write_bytecode),
                         "PYTHONDONTWRITEBYTECODE": os.environ.get("PYTHONDONTWRITEBYTECODE"),
                         "pycache_prefix": sys.pycache_prefix},
            "unfinished": unfinished(which)}


def record(event, which, stage, outcome=None, args=None, result=None, extra=None):
    """Append one line to the ledger (the module text) and return it. result: a file whose SHA-256 is recorded
    as "result_sha256" (null if it is missing, "unreadable:<type>" if it cannot be read); extra: more fields,
    written as given."""
    cur = hashes()
    rec = {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "event": event,
           "set": which, "stage": stage, "outcome": outcome, "run": os.environ.get("BLIND_RUN_ID"), "sha256": cur,
           "frozen": frozen_state(which, cur), "pycache": os.path.isdir(os.path.join(HERE, "__pycache__"))}
    if args:
        rec["args"] = args
    if result is not None:
        rec["result_sha256"] = file_hash(result)
    rec.update(extra or {})
    with open(LEDGER, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return rec


def start(which, stage, args=None):
    """Write a run's start line (start_info's fields too) and return the new run's id; this process's later
    lines carry it (BLIND_RUN_ID). For a script that records its own run (as bpipe.sh does through the CLI)."""
    extra = start_info(which)
    record("start", which, stage, None, args, None, extra)
    os.environ["BLIND_RUN_ID"] = extra["run"]
    return extra["run"]


def freeze(which):
    """Copy the paper's files into frozen/ (byte for byte, frozen/__pycache__ deleted), write frozen.json for the
    set (the module text), record it in the ledger, print its SHA-256. Stops (SystemExit with a message, no
    traceback) with nothing changed when manifest.json or a paper file is missing, a file hashes() covers (a
    frozen copy among them) or a paper file cannot be read, or frozen.json is not a file or cannot be read;
    before frozen.json is written (older copies may already be replaced) when a copy cannot be written,
    frozen/__pycache__ cannot be deleted, a file hashes() covers is missing or cannot be read after the copies,
    or a copy's hash is not its source's (the source changed while it was copied)."""
    copy_keys = {key for _, _, key, _ in PAPER}
    now = hashes()
    src = {f"the paper's {name}": file_hash(path) for name, path, _, _ in PAPER}
    missing = sorted(k for k, v in now.items() if v is None and k not in copy_keys)
    missing += [k for k, v in src.items() if v is None]
    if missing:
        raise SystemExit("cannot freeze, missing: " + ", ".join(missing))
    bad = sorted(k for k, v in now.items() if unreadable(v)) + [k for k, v in src.items() if unreadable(v)]
    if bad:
        raise SystemExit("cannot freeze, unreadable: " + ", ".join(bad))
    if os.path.exists(FROZEN) and not os.path.isfile(FROZEN):
        raise SystemExit("cannot freeze: frozen.json is not a file")
    try:
        old = sha(FROZEN) if os.path.exists(FROZEN) else None
    except OSError as ex:
        raise SystemExit(f"cannot freeze: {type(ex).__name__} reading the old frozen.json")
    try:
        os.makedirs(FROZEN_DIR, exist_ok=True)
        for _, path, _, copy in PAPER:
            with open(path, "rb") as fh:
                data = fh.read()
            with open(copy, "wb") as fh:
                fh.write(data)
    except OSError as ex:
        raise SystemExit(f"cannot freeze: {type(ex).__name__} while copying the paper's files into frozen/")
    try:
        if os.path.isdir(os.path.join(FROZEN_DIR, "__pycache__")):
            shutil.rmtree(os.path.join(FROZEN_DIR, "__pycache__"))
    except OSError as ex:
        raise SystemExit(f"cannot freeze: {type(ex).__name__} deleting frozen/__pycache__")
    cur = hashes()
    missing = sorted(k for k, v in cur.items() if v is None)
    if missing:
        raise SystemExit("cannot freeze, missing after the copies: " + ", ".join(missing))
    bad = sorted(k for k, v in cur.items() if unreadable(v))
    if bad:
        raise SystemExit("cannot freeze, unreadable after the copies: " + ", ".join(bad))
    moved = [f"the paper's {name}" for name, path, key, _ in PAPER if cur[key] != file_hash(path)]
    if moved:
        raise SystemExit("cannot freeze, changed while copied (freeze again): " + ", ".join(moved))
    with open(FROZEN, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({"set": which, "sha256": cur, "env": versions()}, indent=1, sort_keys=True) + "\n")
    new = sha(FROZEN)
    record("freeze", which, "freeze", new, extra={"replaced": old})
    print(f"frozen.json for set {which}: {len(cur)} files (the paper's watch.py and out/effects.csv copied into "
          f"frozen/), SHA-256 {new}" + (f" (replaced {old})" if old not in (None, new) else ""))
    return 0


def check(which, quiet=False):
    """Compare the files and versions now with frozen.json (the module text): the exit code."""
    st = frozen_state(which, hashes())
    if st is not None and not st["differ"]:
        if not quiet:
            print(f"frozen.json (set {st['set']}): every file and version matches")
        return 0
    msg = "no frozen.json" if st is None else f"{len(st['differ'])} differ from frozen.json: {', '.join(st['differ'])}"
    if which == "confirm":
        print(f"{msg}; the confirm run needs the frozen code (bledger.py freeze confirm)", file=sys.stderr)
        return 1
    print(f"{msg} (a {which} run goes on)", file=sys.stderr)
    return 0


# The nodes that bind a name given in their "name" field (those this python's ast has): a def, a class, an except
# clause, a match capture, a type parameter.
NAMED = tuple(getattr(ast, n) for n in ("FunctionDef", "AsyncFunctionDef", "ClassDef", "ExceptHandler", "MatchAs",
                                        "MatchStar", "TypeVar", "ParamSpec", "TypeVarTuple") if hasattr(ast, n))


def binds_ks(node):
    """Whether the ast node binds the name KS (the module text lists each form)."""
    if isinstance(node, ast.Name):
        return node.id == "KS" and isinstance(node.ctx, (ast.Store, ast.Del))
    if isinstance(node, ast.alias):                 # "import a.b" binds a; a star import may bind KS
        return (node.asname or node.name.split(".")[0]) in ("KS", "*")
    if isinstance(node, NAMED):
        return node.name == "KS"
    if isinstance(node, ast.arg):
        return node.arg == "KS"
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        return "KS" in node.names
    if type(node).__name__ == "MatchMapping":       # a mapping pattern's **rest
        return node.rest == "KS"
    return False


def ks_of(path):
    """The file's KS by the rule (the module text), parsed as text with nothing imported: (n, None), or (None,
    why it breaks the rule)."""
    try:
        with open(path, "rb") as fh:
            tree = ast.parse(fh.read())
    except OSError as ex:
        return None, f"cannot be read ({type(ex).__name__})"
    except (SyntaxError, ValueError, RecursionError, MemoryError) as ex:
        return None, f"does not parse ({type(ex).__name__})"
    lines = sorted(getattr(n, "lineno", 0) for n in ast.walk(tree) if binds_ks(n))
    if len(lines) != 1:
        return None, f"binds KS {len(lines)} times" + (f" (lines {', '.join(map(str, lines))})" if lines else "")
    for st in tree.body:
        if (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)
                and st.targets[0].id == "KS" and isinstance(st.value, ast.Constant)
                and type(st.value.value) is int and st.value.value >= 1):
            return st.value.value, None
    return None, f"has its one binding of KS (line {lines[0]}) in another form"


def ks():
    """bledger.py ks: print bpass.py's KS (the module text); or a plain message on stderr and exit status 2."""
    n, why = ks_of(os.path.join(HERE, "bpass.py"))
    if n is None:
        print(f"bpass.py {why}: bpipe.sh needs exactly one binding of KS, a module-level statement KS = <n>, n an "
              "int literal of at least 1 (bledger.py's module text gives the rule)", file=sys.stderr)
        return 2
    print(n)
    return 0


def main():
    a = sys.argv[1:]
    if a == ["ks"]:
        return ks()
    if len(a) < 2 or a[0] not in ("start", "stage", "end", "freeze", "check"):
        raise SystemExit(__doc__)
    event, which = a[0], a[1]
    if event == "freeze":
        return freeze(which)
    if event == "check":
        return check(which, quiet=a[2:] == ["quiet"])
    if len(a) < 3:
        raise SystemExit(__doc__)
    stage = a[2]
    if event == "end":
        outcome, rest = (a[3] if len(a) > 3 else None), a[4:]
    else:
        outcome, rest = ("ok" if event == "stage" else None), a[3:]
    if any("=" not in x for x in rest):
        raise SystemExit(__doc__)
    args = dict(x.split("=", 1) for x in rest)
    if event == "start":
        print(start(which, stage, args))
        return 0
    result = args.pop("result", None)
    record(event, which, stage, outcome, args, result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
