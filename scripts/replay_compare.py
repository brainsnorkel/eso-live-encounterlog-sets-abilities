#!/usr/bin/env python3
"""Replay encounter logs through two trees of the engine and say what
differs (issue #329).

The proof that a change to the engine alters no result, or alters only what
it means to: every log is replayed through the code before the change and
the code after it, and every fight and every listener event is compared.

    python scripts/replay_compare.py --set quick
    python scripts/replay_compare.py --set full --logs D:/esologs/splits
    python scripts/replay_compare.py D:/esologs/splits/260902204127-Dreadsail-Reef-vet.log

The two sides
    "after" is the working tree this script is in. "before" is the branch's
    merge-base with origin/main (--base names another revision), its src/
    and data/ taken with git archive. Not main itself: when main has moved
    since the branch was cut, every fight differs for reasons that are not
    the change. --before and --after take a folder that holds src/ and
    data/ instead.

One replay
    A process of its own for each log and side. It puts that side's src/
    first on the import path, builds the analyzer as the app does with a
    config that was never saved, and feeds the log's lines through the
    parser and process_log_entry as a review does (review_load.replay_log),
    with no splitter. Logs are opened for reading only, and nothing is
    written in their folder.

What is compared
    Every field of every FightHistoryEntry except ended_at (the wall clock
    when the fight ended), as the entry stands at the end of the log, and
    every listener callback in order. A fight handed to a callback is
    recorded there as one hash for each field, so an entry that was
    different when it was delivered and is the same at the end still shows.

The stable form
    A replay is written as JSON lines: sets sorted, dict keys sorted,
    objects by their fields, bytes and arrays as a length and a SHA-256.
    Python's own hash() differs from process to process and is not used.
    Two replays of one tree over one log are the same bytes.

The cache
    A replay is kept under a key of everything it read: every file of the
    side's src/ and data/, the Python version, the machine's time zone,
    this script, and the log's name, size, time and the bytes read of it.
    A second run on a branch replays only the side that changed. A run
    during which a side's tree is edited keeps nothing for that side, and
    one during which this script is edited keeps nothing. The cache is
    under build/replay-cache of the main checkout and can be deleted at
    any time. A run removes the replays and exported trees that no run
    has used for 14 days.

The logs
    --set quick reads tests/replay/quick.tsv: the logs picked to stand for
    the whole collection, each with the bytes to read. --set full reads
    every log of the folder but the one the app's splitter is still
    writing (-temp.log). The folder is --logs or the environment variable
    ESOLOG_REPLAY_LOGS; the logs stay on the maintainer's disk. Of a log
    that is still growing, both sides read the bytes it had when the run
    began.

The speed (--speed, issue #522)
    Once the comparison is done, the seven logs of tests/replay/speed.tsv
    are timed, one replay at a time: by "before", by "after", and by the
    one version that speed is held against (replay_speed.GUARD_SINCE). A
    change is seldom slow enough to be told from noise by itself: replays
    took 25% longer on 28 December 2026 than on 28 October, in steps of 8%
    and less. The second figure is the one that adds such steps up.

Exit status: 0 when nothing differs, 1 when something does, a replay of
the comparison failed or --speed flagged a loss on either line, 2 when the
comparison could not be made. A speed that was asked for and not measured
does not change it: the line in the report says so.
"""
import argparse
import array
import collections
import contextlib
import dataclasses
import datetime
import enum
import functools
import gzip
import hashlib
import io
import json
import math
import os
import pathlib
import re
import shutil
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "tests" / "replay" / "quick.tsv"
LOGS_VARIABLE = "ESOLOG_REPLAY_LOGS"
# The one field of an entry that is not from the log
SKIPPED_FIELDS = ("ended_at",)
# What a replay is taken to need in memory: its own, and a share of the
# bytes it reads (the engine keeps each session's fights; issue #105
# measured about 160 MB for a gigabyte of log)
MEMORY_BASE = 300 << 20
MEMORY_PER_BYTE = 0.5
# The report's limits: the differing values under one field of one fight,
# the fights of one log given with their values, and the places counted
SHOWN_PER_FIELD = 4
SHOWN_FIGHTS = 3
SHOWN_PLACES = 25
# A place without its position in a list or its number as a dict key
# (a unit id), so one kind of difference is counted in one place
PLACE = re.compile(r"\[\d+\]|(?<=\.)#?-?\d+(?=[.\[ ]|$)")
SHOWN_WIDTH = 110
HEAD_BYTES = 1 << 20
# A replay or an exported tree that no run has used for this long is
# removed from the cache (the whole collection is about 400 MB a side)
KEPT_DAYS = 14
# How often an exported tree is moved into its place before giving up
EXPORT_TRIES = 3
# 15 January and 15 July 2025, 00:00 UTC: their local times name the zone
ZONE_PROBES = (1736899200, 1752537600)
# Their names in the cache, and the name each has while it is written
REPLAY_NAME = re.compile(r"[0-9a-f]{64}\.jsonl\.gz(\.\d+\.part)?")
TREE_NAME = re.compile(r"[0-9a-f]{16}-[0-9a-f]{16}(\.\d+\.part)?")


class CannotCompare(Exception):
    """The comparison could not be made: no logs, no base, a log that is
    not the one the manifest names."""


# ------------------------------------------------------- the stable form --

def _key(key) -> str:
    """A dict key as a JSON object key. A key that is not a string is
    marked, so 1 and '1' stay apart."""
    if isinstance(key, str):
        return key
    if isinstance(key, enum.Enum):
        return f"#{type(key).__name__}.{key.name}"
    if isinstance(key, (tuple, frozenset)):
        return "#" + _text(stable(key))
    return f"#{key!r}"


def _text(form) -> str:
    return json.dumps(form, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _fields(value) -> dict | None:
    """The fields of an object of the engine's own: its slots through the
    classes it is built from, and its __dict__."""
    names = []
    for cls in type(value).__mro__:
        slots = cls.__dict__.get("__slots__", ())
        names.extend([slots] if isinstance(slots, str) else slots)
    found = {name: getattr(value, name) for name in names
             if name not in ("__dict__", "__weakref__") and hasattr(value, name)}
    found.update(getattr(value, "__dict__", {}))
    return found if found or names else None


def stable(value, _inside=()):
    """*value* as JSON can carry it, the same from run to run."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else {"__float__": repr(value)}
    if id(value) in _inside:
        return {"__again__": type(value).__name__}
    inside = (*_inside, id(value))
    if isinstance(value, (list, tuple, collections.deque)):
        return [stable(item, inside) for item in value]
    if isinstance(value, dict):
        return {_key(key): stable(item, inside) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return {"__set__": sorted((stable(item, inside) for item in value), key=_text)}
    if isinstance(value, (bytes, bytearray, memoryview, array.array)):
        data = value.tobytes() if isinstance(value, (memoryview, array.array)) else bytes(value)
        form = {"__bytes__": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if isinstance(value, array.array):
            form["__array__"] = value.typecode
        return form
    if isinstance(value, enum.Enum):
        return {"__enum__": f"{type(value).__name__}.{value.name}"}
    if isinstance(value, pathlib.PurePath):
        return {"__path__": value.as_posix()}
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return {"__time__": value.isoformat()}
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        found = {field.name: getattr(value, field.name) for field in dataclasses.fields(value)}
    else:
        found = None if callable(value) else _fields(value)
    if found is None:
        # Nothing of it can be told the same way twice (a function, a lock)
        return {"__type__": type(value).__name__}
    # A fight entry's wall clock is left out wherever the entry is met
    skipped = SKIPPED_FIELDS if _is_fight(value) else ()
    form = {_key(name): stable(item, inside) for name, item in found.items() if name not in skipped}
    form["__type__"] = type(value).__name__
    return form


def _is_fight(value) -> bool:
    """Whether *value* is a fight entry (FightHistoryEntry), told by its
    shape: each side's engine has a class of its own."""
    return hasattr(type(value), "__slots__") and hasattr(value, "players") and hasattr(value, "zone_name")


def _digest(form) -> str:
    return hashlib.sha256(_text(form).encode("utf-8")).hexdigest()[:20]


def entry_fields(entry) -> dict:
    """An entry's fields in the stable form, without the wall clock."""
    names = getattr(type(entry), "__slots__", None) or sorted(vars(entry))
    return {name: stable(getattr(entry, name, None)) for name in names if name not in SKIPPED_FIELDS}


# ------------------------------------------------------------ one replay --

class Recorder:
    """A listener that takes every callback the engine has, by any name,
    so a callback added by the change is recorded too."""

    def __init__(self):
        self.events = []

    def __getattr__(self, name):
        if not name.startswith("on_"):
            raise AttributeError(name)

        def record(*args):
            # The engine drops whatever a listener raises (_notify), so a
            # callback this cannot write down is recorded as that
            try:
                seen = [self._seen(arg) for arg in args]
            except Exception as problem:  # noqa: BLE001 - recorded as what it is, never raised
                seen = [("value", {"__not_recorded__": type(problem).__name__})]
            self.events.append((name[3:], seen))
        return record

    @staticmethod
    def _seen(arg):
        if _is_fight(arg):
            # A fight entry, as it stands now. The entry itself is kept
            # too, to say at the end which fight of the history it is
            return ("fight", arg, {name: _digest(form) for name, form in entry_fields(arg).items()})
        return ("value", stable(arg))


@contextlib.contextmanager
def open_log(path: pathlib.Path):
    """The log's bytes: the file's, or those of the one log in a zip (a
    split the retention job zipped)."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            members = [info for info in archive.infolist()
                       if not info.is_dir() and info.filename.lower().endswith(".log")]
            if len(members) != 1:
                raise CannotCompare(f"{path.name} holds {len(members)} logs, not one")
            with archive.open(members[0]) as raw, io.BufferedReader(raw, 1 << 20) as stream:
                yield stream
        return
    with open(path, "rb") as stream:
        yield stream


def replay(tree: pathlib.Path, log: pathlib.Path, limit: int | None, scratch: pathlib.Path,
           at_fight=None) -> list[str]:
    """Replay *log* (its first *limit* bytes, whole lines only) through the
    engine of *tree*; the replay's lines in the stable form.

    The engine is imported from tree/src, which must be the first engine
    this process imports: run it in a process of its own (--replay).

    *at_fight*(bytes read, the history's fights) is called after each line
    that ended a fight: a replay limited to those bytes ends with that
    fight (replay_pick.py measures a log's front parts there)."""
    source = str(tree / "src")
    if source not in sys.path:
        sys.path.insert(0, source)
    from app_config import AppConfig
    from app_startup import build_analyzer

    recorder = Recorder()
    # A config that was never saved: the tree's own defaults
    analyzer = build_analyzer(AppConfig(path=scratch / "config.json"), [recorder])
    analyzer.current_log_file = str(log)
    parse = analyzer.log_parser.parse_line
    process = analyzer.process_log_entry
    history = analyzer.fight_history
    done = count = fought = 0
    with open_log(log) as stream:
        for raw in stream:
            at, done = done, done + len(raw)
            if limit is not None and done > limit:
                done = at
                break
            line = raw.decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            entry = parse(line)
            if entry is not None:
                analyzer.line_offset = at
                process(entry)
                count += 1
                if at_fight is not None and len(history.fights) != fought:
                    fought = len(history.fights)
                    at_fight(done, history.fights)
    # The log (or the part read) has ended: the group's hits after its last
    # fight go to that fight, and a fight still open is listed as it stood
    # at the last line, its offset still set (issue #460), as in a review
    finish = getattr(analyzer, "finish", None)
    if finish is not None:
        finish()
    analyzer.line_offset = None

    fights = list(history.fights)
    place = {id(entry): index for index, entry in enumerate(fights)}
    lines = [_text({"log": log.name, "bytes": done, "entries": count, "fights": len(fights),
                    "events": len(recorder.events)})]
    for kind, args in recorder.events:
        said = [{"fight": place.get(id(arg[1]), -1), "fields": arg[2]} if arg[0] == "fight" else {"value": arg[1]}
                for arg in args]
        lines.append(_text({"event": kind, "args": said}))
    for index, entry in enumerate(fights):
        lines.append(_text({"fight": index, "fields": entry_fields(entry)}))
    return lines


def write_replay(lines: list[str], out: pathlib.Path) -> None:
    """The lines gzipped with no name and no time in the header, so the
    file is the same bytes for the same lines; put in place in one move."""
    out.parent.mkdir(parents=True, exist_ok=True)
    partial = out.with_name(f"{out.name}.{os.getpid()}.part")
    with open(partial, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw,
                                                    compresslevel=3, mtime=0) as packed:
        packed.write(("\n".join(lines) + "\n").encode("utf-8"))
    os.replace(partial, out)


def read_replay(path: pathlib.Path) -> tuple[dict, list[dict], list[dict]]:
    """(the head, the events, the fights) of a replay file."""
    with gzip.open(path, "rt", encoding="utf-8") as packed:
        rows = [json.loads(line) for line in packed]
    return rows[0], [row for row in rows[1:] if "event" in row], [row for row in rows[1:] if "fight" in row]


def replay_process(tree: str, log: str, limit: str, out: str, run=replay) -> int:
    """--replay: one replay in this process, written to *out*. It runs in
    a folder of its own, removed afterwards, so anything the engine writes
    by a relative path goes there. *run* is what makes the lines (a script
    that measures a replay hands in its own)."""
    paths = [pathlib.Path(name).resolve() for name in (tree, log, out)]
    here = os.getcwd()
    scratch = pathlib.Path(tempfile.mkdtemp(prefix="replay-"))
    try:
        os.chdir(scratch)
        lines = run(paths[0], paths[1], int(limit) if limit != "all" else None, scratch)
    finally:
        os.chdir(here)
        shutil.rmtree(scratch, ignore_errors=True)
    write_replay(lines, paths[2])
    return 0


# ------------------------------------------------------------- the sides --

def _git(*args: str, cwd: pathlib.Path = ROOT) -> str:
    run = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=False)
    if run.returncode:
        raise CannotCompare(f"git {' '.join(args)}: {run.stderr.strip() or run.stdout.strip()}")
    return run.stdout.strip()


def default_cache(root: pathlib.Path = ROOT) -> pathlib.Path:
    """build/replay-cache of the main checkout, which every worktree of the
    repository shares; of this tree when it is not a git checkout."""
    try:
        common = pathlib.Path(_git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root))
        return common.parent / "build" / "replay-cache"
    except (CannotCompare, OSError):
        return root / "build" / "replay-cache"


def merge_base(root: pathlib.Path = ROOT) -> str:
    """The commit this branch left main at."""
    for main in ("origin/main", "main"):
        try:
            return _git("merge-base", "HEAD", main, cwd=root)
        except CannotCompare:
            continue
    raise CannotCompare("no merge-base with origin/main or main: name the revision to compare with (--base)")


def export_tree(revision: str, cache: pathlib.Path, root: pathlib.Path = ROOT) -> pathlib.Path:
    """src/ and data/ as *revision* has them, in a folder of the cache named
    by their two tree hashes; exported once."""
    names = [_git("rev-parse", f"{revision}:{part}", cwd=root) for part in ("src", "data")]
    tree = cache / "trees" / "-".join(name[:16] for name in names)
    if (tree / "src").is_dir() and (tree / "data").is_dir():
        _used(tree)
        return tree
    partial = tree.with_name(f"{tree.name}.{os.getpid()}.part")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    packed = subprocess.run(["git", "archive", "--format=tar", revision, "src", "data"], cwd=root,
                            capture_output=True, check=False)
    if packed.returncode:
        raise CannotCompare(f"git archive {revision}: {packed.stderr.decode('utf-8', 'replace').strip()}")
    with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as archive:
        archive.extractall(partial, filter="data")
    for attempt in range(EXPORT_TRIES):
        try:
            os.replace(partial, tree)
            break
        except OSError as problem:
            if (tree / "src").is_dir() and (tree / "data").is_dir():
                break  # another run put the same tree in place first
            if attempt == EXPORT_TRIES - 1:
                shutil.rmtree(partial, ignore_errors=True)
                raise CannotCompare(f"the tree of {revision} could not be put in the cache: {problem}") from problem
            # A virus scanner can hold a file of a folder just written
            time.sleep(0.5)
    shutil.rmtree(partial, ignore_errors=True)
    return tree


def _used(path: pathlib.Path) -> None:
    """Note that a run used this file or folder of the cache, now."""
    with contextlib.suppress(OSError):
        os.utime(path)


def prune(cache: pathlib.Path, now: float | None = None) -> int:
    """Remove from the cache what no run has used for KEPT_DAYS; how many
    replays and trees went. Only what has a replay's or an exported tree's
    own name is removed (a run that was stopped can leave one half
    written), whatever else the folder holds."""
    oldest = (time.time() if now is None else now) - KEPT_DAYS * 86400
    removed = 0
    for path in (cache / "replays").glob("*/*"):
        with contextlib.suppress(OSError):
            if REPLAY_NAME.fullmatch(path.name) and path.is_file() and path.stat().st_mtime < oldest:
                path.unlink()
                removed += 1
    for path in (cache / "trees").glob("*"):
        with contextlib.suppress(OSError):
            if TREE_NAME.fullmatch(path.name) and path.is_dir() and path.stat().st_mtime < oldest:
                shutil.rmtree(path)
                removed += 1
    return removed


def tree_key(tree: pathlib.Path) -> str:
    """A hash of every file of the tree's src/ and data/ that a replay can
    read: the names and the bytes, without the compiled files."""
    total = hashlib.sha256()
    for part in ("src", "data"):
        folder = tree / part
        if not folder.is_dir():
            raise CannotCompare(f"{tree} has no {part}/ folder")
        names = []
        for where, folders, files in os.walk(folder):
            folders[:] = [name for name in folders if name != "__pycache__"]
            names.extend(pathlib.Path(where, name).relative_to(tree).as_posix()
                         for name in files if not name.endswith(".pyc"))
        for name in sorted(names):
            total.update(name.encode("utf-8") + b"\0")
            total.update(hashlib.sha256((tree / name).read_bytes()).digest())
    return total.hexdigest()


@functools.cache
def harness_key() -> str:
    """This script's bytes, the Python that runs it and the machine's time
    zone: a change to any of them can change what a replay writes (a
    fight's timestamp is in local time)."""
    own = hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
    # The zone as the engine meets it: what local time two moments are, one
    # in January and one in July (time.tzname does not follow a TZ variable
    # on Windows; fromtimestamp does)
    zone = " ".join(datetime.datetime.fromtimestamp(moment).isoformat()  # noqa: DTZ006
                    for moment in ZONE_PROBES)
    return hashlib.sha256(f"{own} {sys.version} {zone}".encode()).hexdigest()


# -------------------------------------------------------------- the logs --

@dataclasses.dataclass(frozen=True)
class LogPart:
    """A log, or its front part: the first *limit* bytes (None: all), as
    the file is when the run first looks at it. A log the game or the
    app's splitter is still writing grows, and both sides are to read the
    same bytes of it: those it has then."""
    path: pathlib.Path
    limit: int | None = None
    reason: str = ""

    @functools.cached_property
    def _found(self) -> tuple[int, int, int]:
        """(the file's size, its time, the log's own size), looked at once."""
        found = self.path.stat()
        own = log_size(self.path) if zipfile.is_zipfile(self.path) else found.st_size
        return found.st_size, found.st_mtime_ns, own

    @property
    def read(self) -> int:
        """The bytes a replay reads of it."""
        return self._found[2] if self.limit is None else min(self._found[2], self.limit)

    def key(self) -> str:
        return f"{self.path.name} {self._found[0]} {self._found[1]} {self.limit}"


def log_size(path: pathlib.Path) -> int:
    """The log's own size: the file's, or in a zip its log's."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            return sum(info.file_size for info in archive.infolist() if info.filename.lower().endswith(".log"))
    return path.stat().st_size


def head_hash(path: pathlib.Path) -> str:
    with open_log(path) as stream:
        return hashlib.sha256(stream.read(HEAD_BYTES)).hexdigest()[:16]


def read_manifest(manifest: pathlib.Path, logs: pathlib.Path) -> list[LogPart]:
    """The logs a manifest names: tab-separated name, bytes to read ('all'
    for the whole log), hash of the first megabyte, and the reason it is in
    the set. A log that is missing, shorter than the part, or not the one
    the hash names stops the run: a comparison over other logs than the
    picked ones proves less than it says."""
    parts, wrong = [], []
    for number, line in enumerate(manifest.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) < 4:
            raise CannotCompare(f"{manifest.name} line {number}: name, bytes, hash and reason, tab-separated")
        name, size, head, reason = cells[0], cells[1], cells[2], cells[3]
        path = logs / name
        if not path.is_file() and (logs / f"{name}.zip").is_file():
            path = logs / f"{name}.zip"
        if size != "all" and not size.isdigit():
            raise CannotCompare(f"{manifest.name} line {number}: the bytes to read are a number or 'all', not {size!r}")
        limit = None if size == "all" else int(size)
        if not path.is_file():
            wrong.append(f"{name}: not in {logs}")
        elif limit is not None and log_size(path) < limit:
            wrong.append(f"{name}: shorter than the {limit} bytes to read")
        elif head_hash(path) != head:
            wrong.append(f"{name}: not the log the set was picked from (its first megabyte differs)")
        else:
            parts.append(LogPart(path, limit, reason))
    if wrong:
        raise CannotCompare("the picked set cannot be read:\n  " + "\n  ".join(wrong))
    return parts


def folder_logs(logs: pathlib.Path) -> list[LogPart]:
    """Every log of the folder, whole: *.log and the zipped *.log.zip. Not
    <stamp>-temp.log, the session the app's splitter is still writing,
    which the app's own scans of its split folder leave out too."""
    found = sorted(path for path in logs.iterdir()
                   if path.is_file() and (path.suffix == ".log" or path.name.endswith(".log.zip"))
                   and not path.name.endswith("-temp.log"))
    return [LogPart(path) for path in found]


# --------------------------------------------------------- the comparison --

def _cut(form) -> str:
    text = _text(form)
    return text if len(text) <= SHOWN_WIDTH else text[:SHOWN_WIDTH - 1] + "…"


def differences(before, after, path: str = ""):
    """(where, before, after) for each leaf where the two forms differ."""
    if type(before) is type(after) and isinstance(before, dict):
        for key in sorted(before.keys() | after.keys()):
            if key not in before:
                yield f"{path}.{key}", "(absent)", after[key]
            elif key not in after:
                yield f"{path}.{key}", before[key], "(absent)"
            else:
                yield from differences(before[key], after[key], f"{path}.{key}")
    elif type(before) is type(after) and isinstance(before, list):
        if len(before) != len(after):
            yield f"{path} (length)", len(before), len(after)
        for index, (one, other) in enumerate(zip(before, after)):
            yield from differences(one, other, f"{path}[{index}]")
    elif type(before) is not type(after) or before != after or (
            isinstance(before, float) and repr(before) != repr(after)):
        # As the replay files hold them: 1 is not True or 1.0 here, and 0.0
        # is not -0.0, though Python calls each pair equal
        yield path, before, after


def place(where: str) -> str:
    """Where a value differs, without its position in a list or its
    number as a key: players[3].dps and players[7].dps are one place."""
    return PLACE.sub(lambda match: "[]" if match[0][0] == "[" else "#", where)


@dataclasses.dataclass
class LogResult:
    name: str
    fights: int = 0
    # {fight index: {field: [(where, before, after), ...]}}: the first
    # SHOWN_PER_FIELD of a field's differences, and how many more it has
    differing: dict = dataclasses.field(default_factory=dict)
    left_out: dict = dataclasses.field(default_factory=dict)  # {(fight index, field): count}
    # Every difference of the log's fights, counted by its place (PLACE)
    places: collections.Counter = dataclasses.field(default_factory=collections.Counter)
    # Lines about the count of fights, the events and a failed replay
    notes: list = dataclasses.field(default_factory=list)
    # Each differing fight's label: zone, time and boss, no player in it
    labels: dict = dataclasses.field(default_factory=dict)
    event_kinds: collections.Counter = dataclasses.field(default_factory=collections.Counter)
    failed: bool = False

    @property
    def differs(self) -> bool:
        return bool(self.differing or self.notes or self.failed)


def _label(fields: dict) -> str:
    said = [str(fields.get(name) or "") for name in ("zone_name", "timestamp", "boss_name")]
    return ", ".join(part for part in said if part)


def compare(name: str, before: pathlib.Path, after: pathlib.Path) -> LogResult:
    """What differs between two replays of one log."""
    result = LogResult(name)
    if before.read_bytes() == after.read_bytes():
        with gzip.open(before, "rt", encoding="utf-8") as packed:
            result.fights = json.loads(packed.readline())["fights"]
        return result
    head_a, events_a, fights_a = read_replay(before)
    head_b, events_b, fights_b = read_replay(after)
    result.fights = max(len(fights_a), len(fights_b))
    for what in ("bytes", "entries"):
        if head_a[what] != head_b[what]:
            result.notes.append(f"{what} read: {head_a[what]} -> {head_b[what]}")
    if len(fights_a) != len(fights_b):
        result.notes.append(f"fights: {len(fights_a)} -> {len(fights_b)}")
    for one, other in zip(fights_a, fights_b):
        fields = {}
        for field in sorted(one["fields"].keys() | other["fields"].keys()):
            ours, theirs = one["fields"].get(field, "(absent)"), other["fields"].get(field, "(absent)")
            if _text(ours) == _text(theirs):
                continue  # most fields of most fights: no walk through them
            found = []
            for count, difference in enumerate(differences(ours, theirs, field), 1):
                result.places[place(difference[0])] += 1
                if count <= SHOWN_PER_FIELD:
                    found.append(difference)
                else:
                    result.left_out[one["fight"], field] = count - SHOWN_PER_FIELD
            if found:
                fields[field] = found
        if fields:
            result.differing[one["fight"]] = fields
            result.labels[one["fight"]] = _label(one["fields"])
    if len(events_a) != len(events_b):
        result.notes.append(f"listener events: {len(events_a)} -> {len(events_b)}")
    first = None
    for index, (one, other) in enumerate(zip(events_a, events_b)):
        if _text(one) != _text(other):
            kind = one["event"] if one["event"] == other["event"] else f"{one['event']} -> {other['event']}"
            result.event_kinds[kind] += 1
            first = index if first is None else first
    if first is not None:
        one, other = events_a[first], events_b[first]
        fields = sorted({field for a, b in zip(one["args"], other["args"])
                         for field in (a.get("fields", {}).keys() | b.get("fields", {}).keys())
                         if a.get("fields", {}).get(field) != b.get("fields", {}).get(field)})
        detail = f" in {', '.join(fields)}" if fields else ""
        result.notes.append(f"listener events that differ: {sum(result.event_kinds.values())} of "
                            f"{min(len(events_a), len(events_b))}; the first is event {first} "
                            f"({one['event']}){detail}")
    if not result.differs:
        # Never "nothing differs" for two files that are not the same
        result.notes.append("the two replays are not the same bytes, though no fight, event or count of them "
                            "was found to differ")
    return result


# ---------------------------------------------------------------- the run --

def free_memory() -> int | None:
    """The memory free for new processes, in bytes; None when unknown."""
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                            *((name, ctypes.c_ulonglong) for name in
                              ("total", "free", "page_total", "page_free", "virtual_total", "virtual_free",
                               "extended"))]
            status = Status()
            status.length = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return int(status.free)
        with open("/proc/meminfo", encoding="ascii") as info:
            for line in info:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except (OSError, AttributeError, ValueError):
        pass
    return None


class Budget:
    """Lets replays start while what they are taken to need fits in
    *total*; one always may, whatever it needs."""

    def __init__(self, total: int | None):
        self.total, self.used = total, 0
        self._free = threading.Condition()

    @contextlib.contextmanager
    def of(self, cost: int):
        with self._free:
            while self.total is not None and self.used and self.used + cost > self.total:
                self._free.wait()
            self.used += cost
        try:
            yield
        finally:
            with self._free:
                self.used -= cost
                self._free.notify_all()


@dataclasses.dataclass
class Side:
    label: str
    tree: pathlib.Path
    key: str = ""


@dataclasses.dataclass
class Counts:
    replayed: int = 0
    from_cache: int = 0
    # (the side's key, the file) of each replay this run wrote
    wrote: list = dataclasses.field(default_factory=list)


def replay_file(side: Side, part: LogPart, cache: pathlib.Path, kind: str = "") -> pathlib.Path:
    key = hashlib.sha256(f"{side.key} {harness_key()} {part.key()} {kind}".encode()).hexdigest()
    return cache / "replays" / key[:2] / f"{key}.jsonl.gz"


def run_replays(sides: list[Side], parts: list[LogPart], cache: pathlib.Path, jobs: int,
                use_cache: bool = True, say=lambda text: None,
                script: pathlib.Path | None = None, kind: str = "") -> tuple[dict, dict, Counts]:
    """Replay every part on every side that has no replay kept;
    ({(side label, part): file}, {(side label, part): the error of a replay
    that failed}, what was run).

    Another script that keeps something else of a replay (replay_pick.py:
    what the replay ran) names itself as *script*, whose --replay is then
    started in place of this one's, and gives a *kind* that is in the key
    of what it keeps."""
    files, errors, counts = {}, {}, Counts()
    todo = []
    seen = set()
    script = pathlib.Path(__file__).resolve() if script is None else script
    for side in sides:
        for part in parts:
            out = replay_file(side, part, cache, kind)
            files[side.label, part] = out
            if out in seen:
                continue  # the two sides are the same tree
            seen.add(out)
            if use_cache and out.is_file():
                counts.from_cache += 1
                _used(out)
            else:
                todo.append((side, part, out))
    # The longest first: they set the run's length, and the budget is
    # easiest to fill while everything is still to do
    todo.sort(key=lambda task: -task[1].read)
    available = free_memory()
    budget = Budget(None if available is None else int(available * 0.8))
    done = [0]
    lock = threading.Lock()

    def one(task):
        side, part, out = task
        with budget.of(MEMORY_BASE + int(part.read * MEMORY_PER_BYTE)):
            run = subprocess.run(
                [sys.executable, "-X", "utf8", str(script), "--replay",
                 # The bytes the log had when the run looked at it, for a
                 # whole log too: a log still being written grows meanwhile
                 str(side.tree), str(part.path), str(part.read), str(out)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
        with lock:
            done[0] += 1
            if run.returncode:
                tail = [line for line in run.stderr.splitlines() if line.strip()][-1:] or ["no output"]
                error = f"exit status {run.returncode}: {tail[0]}"
                for label, other in list(files):
                    if files[label, other] == out:
                        errors[label, other] = error
            say(f"  {done[0]}/{len(todo)} {side.label} {part.path.name}")

    if todo:
        # When the run is stopped (Ctrl+C), map() drops the replays that
        # have not started, and the pool waits for those that have
        with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
            list(pool.map(one, todo))
    counts.replayed = len(todo)
    counts.wrote = [(side.key, out) for side, _part, out in todo]
    return files, errors, counts


def unchanged_or_raise(sides: list[Side], counts: Counts) -> None:
    """Raise when a side's tree changed while its replays ran. A replay
    process reads src/ and data/ as it starts, up to minutes after the
    side's key was taken, so some replays ran other code than their key
    says. What this run wrote for that side is removed: left in the cache,
    it would be handed to a later run as the old tree's. The same goes for
    this script, which each replay process runs as it is on disk then."""
    if counts.wrote and harness_key.__wrapped__() != harness_key():
        for _key, out in counts.wrote:
            with contextlib.suppress(OSError):
                out.unlink()
        raise CannotCompare(f"{pathlib.Path(__file__).name} changed while its replays ran, so none of them is "
                            "kept: run it again")
    for side in {side.tree: side for side in sides}.values():
        wrote = [out for key, out in counts.wrote if key == side.key]
        if wrote and tree_key(side.tree) != side.key:
            for out in wrote:
                with contextlib.suppress(OSError):
                    out.unlink()
            raise CannotCompare(f"{side.tree} changed while its replays ran, so none of them is kept: run it again")


def results_of(sides: list[Side], parts: list[LogPart], files: dict, errors: dict) -> list[LogResult]:
    """Each part's comparison of the two sides' replays; a part with a
    replay that failed is a result that says so."""
    before, after = sides
    results = []
    for part in parts:
        failed = [f"{side.label}: the replay failed, {errors[side.label, part]}" for side in sides
                  if (side.label, part) in errors]
        if failed:
            results.append(LogResult(part.path.name, notes=failed, failed=True))
        else:
            results.append(compare(part.path.name, files[before.label, part], files[after.label, part]))
    return results


def logs_folder(named: pathlib.Path | None) -> pathlib.Path:
    """The folder of logs: the one named, or the environment's."""
    folder = named or (pathlib.Path(os.environ[LOGS_VARIABLE]) if os.environ.get(LOGS_VARIABLE) else None)
    if folder is None or not folder.is_dir():
        raise CannotCompare(f"where are the logs? Give their folder with --logs or in {LOGS_VARIABLE}"
                            + (f" ({folder} is not a folder)" if folder else ""))
    return folder


def refuse_cache_by(parts: list[LogPart], cache: pathlib.Path) -> None:
    """Raise when the cache is in or under the folder of a log to read."""
    beside = next((part for part in parts if cache.resolve().is_relative_to(part.path.resolve().parent)), None)
    if beside is not None:
        raise CannotCompare(f"the cache, {cache}, is under the folder of {beside.path.name}, and nothing is "
                            "written in a log's folder: name another folder with --cache")


def speed_logs(folder: pathlib.Path) -> list[LogPart]:
    """The logs --speed times, each looked for and checked as the quick
    set's are."""
    import replay_speed
    parts = read_manifest(replay_speed.GUARD_LOGS, folder)
    for part in parts:
        if zipfile.is_zipfile(part.path):
            raise CannotCompare(f"{part.path.name} is zipped: unpack it to time it")
    return parts


@dataclasses.dataclass
class Speed:
    """What --speed found: the lines for the pull request, a line for each
    log, whether one of the first is a loss, whether those of the logs are
    rough, and the replays timed with their seconds."""
    lines: list[str]
    by_log: list[str] = dataclasses.field(default_factory=list)
    loss: bool = False
    rough: bool = False
    timed: int = 0
    seconds: float = 0.0


def _changed(side: Side) -> bool:
    """Whether the side's tree is another than when its key was taken, or
    is not there to be read."""
    try:
        return tree_key(side.tree) != side.key
    except (CannotCompare, OSError):
        return True


def time_sides(sides: list[Side], held: Side, logs: list[pathlib.Path], say=lambda text: None) -> Speed:
    """Time *logs* on the two sides and on the version *held* against. What
    goes wrong here, and a timing stopped with Ctrl+C, is said in the line
    for the pull request and never raised: the comparison before it can
    have taken a quarter of an hour, and it stands."""
    import replay_speed
    before, after = sides
    # A branch cut from the version held against has it as its "before"
    timed = [before, after] if held.tree == before.tree else [held, before, after]
    started = time.monotonic()
    try:
        seconds = replay_speed.in_turn([side.tree / "src" for side in timed], logs, replay_speed.GUARD_PAIRS, say)
        changed = any(_changed(side) for side in timed)
    except KeyboardInterrupt:
        return Speed(["speed not measured: the timing was stopped"])
    except Exception as problem:  # noqa: BLE001 - whatever it is, the comparison stands
        print(f"replay_compare: {problem}", file=sys.stderr)
        return Speed(["speed not measured: a timed replay failed"])
    if changed:
        return Speed(["speed not measured: a tree changed while it was timed"])
    held_seconds, before_seconds, after_seconds = seconds[0], seconds[-2], seconds[-1]
    against = {"before": before_seconds, f"{held.label}, the version held against": held_seconds}
    found = {name: replay_speed.ratios(after_seconds, other) for name, other in against.items()}
    by_log = []
    for index, log in enumerate(logs):
        each = [statistics.median(ones[index] / others[index] for ones, others in zip(after_seconds, other, strict=True))
                for other in against.values()]
        by_log.append("  ".join(f"x{ratio:.3f}" for ratio in each) + f"  {log.name}")
    return Speed([replay_speed.finding_line(name, pairs) for name, pairs in found.items()], by_log,
                 loss=any(replay_speed.finding(pairs) == "loss" for pairs in found.values()),
                 rough=any(replay_speed.apart(pairs) for pairs in found.values()),
                 timed=len(timed) * len(logs) * replay_speed.GUARD_PAIRS, seconds=time.monotonic() - started)


def report(results: list[LogResult], sides: list[Side], counts: Counts, seconds: float,
           shown: int | None = SHOWN_FIGHTS, what: str = "", speed: Speed | None = None) -> str:
    """The run as text: each log that differs with its fights and fields,
    the places the values differ in, then the lines for a pull request.
    Values are given for the first *shown* differing fights of each log
    (None: for all). *what* names the logs compared, *speed* what --speed
    found."""
    fights = sum(result.fights for result in results)
    differing = [result for result in results if result.differs]
    fight_count = sum(len(result.differing) for result in differing)
    by_field = collections.Counter(field for result in differing for fields in result.differing.values()
                                   for field in fields)
    events = collections.Counter()
    for result in differing:
        events.update(result.event_kinds)
    out = []
    places = collections.Counter()
    for result in differing:
        places.update(result.places)
        out.append(f"{result.name}: {result.fights} fights, {len(result.differing)} differ")
        out.extend(f"  {note}" for note in result.notes)
        for position, (index, fields) in enumerate(result.differing.items()):
            out.append(f"  fight {index} ({result.labels.get(index, '')}): {', '.join(fields)}")
            if shown is None or position < shown:
                for field, found in fields.items():
                    for where, before, after in found:
                        out.append(f"    {where}: {_cut(before)} -> {_cut(after)}")
                    if (index, field) in result.left_out:
                        out.append(f"    ... and {result.left_out[index, field]} more in {field}")
        if shown and len(result.differing) > shown:
            out.append(f"  (values are shown for the log's first {shown} fights that differ; --all-values shows "
                       f"the other {len(result.differing) - shown})")
    if places:
        out.append("Where the values differ, over all the logs (a place in a list as [], a number as a key as #):")
        out.extend(f"  {count:>7}  {place}" for place, count in places.most_common(SHOWN_PLACES))
        if len(places) > SHOWN_PLACES:
            out.append(f"  ... and {len(places) - SHOWN_PLACES} more places")
    if speed is not None and speed.by_log:
        out.append("The time of after, as so many times that of before and of the version held against, by log"
                   + (" (rough: the timings were not steady):" if speed.rough else ":"))
        out.extend(f"  {line}" for line in speed.by_log)
    if out:
        out.append("")
    out.append("For the pull request (no name of a player is in these lines):")
    out.append(f"  replay_compare: before {sides[0].label} ({sides[0].key[:12]}), "
               f"after {sides[1].label} ({sides[1].key[:12]})")
    out.append(f"  {what + ': ' if what else ''}{len(results)} logs, {fights} fights compared; "
               f"{fight_count} fights differ in "
               f"{len([r for r in differing if r.differing])} logs"
               + (f"; {len([r for r in differing if r.failed])} logs with a replay that failed"
                  if any(r.failed for r in differing) else ""))
    if by_field:
        out.append("  fights that differ, by field: " + ", ".join(f"{field} {count}" for field, count in by_field.most_common()))
    if events:
        out.append("  listener events that differ, by kind: " + ", ".join(f"{kind} {count}" for kind, count in events.most_common()))
    other = [result for result in differing if not result.differing and not result.failed]
    if other:
        out.append(f"  {len(other)} logs differ in their events or counts only")
    if speed is not None:
        out.extend(f"  {line}" for line in speed.lines)
    out.append(f"  {counts.replayed} replays run, {counts.from_cache} from the cache, {seconds:.0f} s"
               + (f"; then {speed.timed} timed in {speed.seconds:.0f} s" if speed is not None and speed.timed else ""))
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--replay"]:
        return replay_process(*argv[1:5])
    parser = argparse.ArgumentParser(description="Replay logs through the engine before and after a change "
                                                 "and say what differs (issue #329).")
    parser.add_argument("logs_named", nargs="*", metavar="LOG", help="logs to compare, in place of a set")
    parser.add_argument("--set", choices=("quick", "full"), help="quick: the picked logs of "
                        "tests/replay/quick.tsv; full: every log of the folder")
    parser.add_argument("--logs", type=pathlib.Path, help=f"the folder of logs (or the environment variable {LOGS_VARIABLE})")
    parser.add_argument("--base", help="the revision to compare with (default: the merge-base with origin/main)")
    parser.add_argument("--before", type=pathlib.Path, help="a folder with src/ and data/, in place of a revision")
    parser.add_argument("--after", type=pathlib.Path, help="a folder with src/ and data/, in place of this tree")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="replays at once (default: one a core)")
    parser.add_argument("--cache", type=pathlib.Path, help="where replays are kept (default: build/replay-cache of the main checkout)")
    parser.add_argument("--no-cache", action="store_true", help="replay everything again, and keep nothing")
    parser.add_argument("--no-values", action="store_true", help="name the fields that differ without their values")
    parser.add_argument("--all-values", action="store_true", help="give the values for every fight that differs, "
                        f"not for the first {SHOWN_FIGHTS} of each log")
    parser.add_argument("--speed", action="store_true", help="time seven logs as well, before and after the change and "
                        "on the version speed is held against, and flag a loss (about 3 minutes, on a quiet machine)")
    parser.add_argument("--quiet", action="store_true", help="no progress lines")
    args = parser.parse_args(argv)
    started = time.monotonic()
    say = (lambda text: None) if args.quiet else (lambda text: print(text, file=sys.stderr, flush=True))
    kept = None
    try:
        if args.logs_named:
            parts = [LogPart(pathlib.Path(name)) for name in args.logs_named]
            missing = [str(part.path) for part in parts if not part.path.is_file()]
            if missing:
                raise CannotCompare("no such log: " + ", ".join(missing))
        elif args.set is None:
            raise CannotCompare("name the logs, or a set of them (--set quick or --set full)")
        else:
            folder = logs_folder(args.logs)
            if args.set == "full":
                parts = folder_logs(folder)
            elif MANIFEST.is_file():
                parts = read_manifest(MANIFEST, folder)
            else:
                raise CannotCompare(f"{MANIFEST.relative_to(ROOT).as_posix()} is not there: no set has been picked")
            if not parts:
                raise CannotCompare(f"no logs in {folder}")
        to_time = speed_logs(logs_folder(args.logs)) if args.speed else []

        if args.no_cache:
            kept = pathlib.Path(tempfile.mkdtemp(prefix="replay-compare-"))
        cache = kept or args.cache or default_cache()
        refuse_cache_by(parts + to_time, cache)
        if args.before:
            before = Side(str(args.before), args.before.resolve())
        else:
            revision = args.base or merge_base()
            before = Side(_git("rev-parse", "--short", revision), export_tree(revision, cache))
        after = Side("the working tree" if not args.after else str(args.after), (args.after or ROOT).resolve())
        sides = [before, after]
        before.key = tree_key(before.tree)
        after.key = before.key if after.tree == before.tree else tree_key(after.tree)
        if args.speed:
            import replay_speed
            held = Side(replay_speed.GUARD_SINCE, export_tree(replay_speed.GUARD_SINCE, cache))
            held.key = tree_key(held.tree)
        megabytes = sum(part.read for part in parts) / 2 ** 20
        what = f"{'--set ' + args.set if not args.logs_named else 'named'} ({megabytes:.0f} MB)"
        say(f"before: {before.label}, after: {after.label}; {len(parts)} logs, {megabytes:.0f} MB each side")
        files, errors, counts = run_replays(sides, parts, cache, args.jobs, say=say)
        unchanged_or_raise(sides, counts)

        results = results_of(sides, parts, files, errors)
        if kept is None:
            removed = prune(cache)
            if removed:
                say(f"{removed} replays and trees that no run had used for {KEPT_DAYS} days removed from the cache")
        seconds = time.monotonic() - started
        speed = time_sides(sides, held, [part.path for part in to_time], say) if args.speed else None
        shown = 0 if args.no_values else None if args.all_values else SHOWN_FIGHTS
        print(report(results, sides, counts, seconds, shown=shown, what=what, speed=speed))
        return 1 if any(result.differs for result in results) or (speed is not None and speed.loss) else 0
    except CannotCompare as problem:
        print(f"replay_compare: {problem}", file=sys.stderr)
        return 2
    finally:
        if kept is not None:
            shutil.rmtree(kept, ignore_errors=True)


if __name__ == "__main__":
    # A character the console's code page lacks (a log's name, a value
    # that differs) is written escaped, not raised at the end of a long run
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit("replay_compare: stopped")
