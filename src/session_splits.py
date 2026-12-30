"""
The split files behind an instance (issue #194): for each logging session
a block of the fight list holds (fight_blocks), the files in the split
folder that hold it, for the Instance tab's links and the result strip's,
so a run can be handed to a log tool without a search through a folder of
hundreds of splits. No Qt.

By the session's stamp. The engine keeps on each fight the stamp its
session's split is named by (FightHistoryEntry.session_stamp): the
session's BEGIN_LOG time to the second, ``YYMMDDHHMMSS`` in local time,
from the one function the splitter names its files with
(split_retention.session_stamp). It is set as the fight is built, before
the fight is sent, and carried onto a fight the game cut in two with its
other slots. So a fight finds its file by name. A guess from the fights'
own clock times could pick a neighbouring session, since a session starts
before its first fight and can run on into the next instance. The zone in
the file's name is never compared: a file can hold fights in several
zones and is named for one, the zone with the most of its combat
(esolog_tail.LogSplitter; up to 0.55.0 its first fight's), and of 633
fights replayed from 34 of Chris's splits (2026-11-09), 39 were in another zone than their file's name, all
in two files (Lucent Citadel fights in a ``…-Maw-of-Lorkhaj-vet`` split,
The Cauldron in a ``…-Volenfell-vet`` one).

Which of a session's files. The splitter writes a file for each instance of
a session (since 0.86.0; LogSplitter has the rule), all of them under the
session's stamp, so the stamp alone would offer a dungeon's fights the
trial's log. A fight's own file is the one that begins last before it
and goes on to it (splits_holding). The first ZONE_CHANGED line in a file
has the time its part of the session begins at (part_start), in the
milliseconds the fight's BEGIN_COMBAT line is timed in (fight_locator); it
is the second line of all 445 whole splits, so no fight comes before a
file's start and is in it. The time of the last line says whether the file
goes on to the fight (part_end). So a fight whose file was deleted, moved or
kept its temporary name has none, and is not offered the instance before
it. All this holds beside a file an older version wrote of the whole
session, or of all of it up to the update: such a file begins with the
session, so it holds what no later part does. A file is read as far as its
first zone, past the definitions a later part opens with (384 KB of them by
the end of the longest session measured), and its last 64 KB. The one thing
not known is where a zipped part ends, which only unzipping all of it would
tell: with a part deleted and the one before it zipped, that one is still
offered.

Per stamp, in order. A block can span several sessions (a new BEGIN_LOG
mid-run: a relog, a crash, the log turned off and on; by issue #196's
survey 36 of the 366 blocks in that folder span 2 to 5 splits), and one
session can hold several blocks (two dungeons in one sitting). So
splits_for takes the stamps of a block's fights, one per fight, and gives
one SessionSplits per stamp, in the order the fights first carry it, and
splits_holding does the same with the fights' times, one for each part.

Several files for one part of a session. There is one now: the ``-N``
files are copies the splitter wrote before 0.19.0 (issue #85), and since
then a file gets a suffix only when the file of its name begins with
other lines (a second session in the same second, or the same trial come
back to after another instance). In that
folder 10 sessions still have more than one file, 32 files of which 30
are suffixed, once the byte-identical copies went to the Recycle Bin, and
each of the 22 smaller ones is a byte prefix of its session's largest: a
copy cut short when an earlier run stopped mid-session. In 2 of the 10
the largest is a ``-N`` file, so the plain name would offer a cut copy.
The files therefore come largest first, a zipped split (issue #86) by the
size of the log inside it; at equal sizes the plain log before a zip, the
split folder before its keep folder, and the plain name before ``-1``
before ``-2``. SessionSplits.best is the first, and the rest stay listed.
The fight history's backfill reads such a session the same way round,
its longest log last (fight_index).

Where. The split folder's own files (split_retention.scan_splits: the
splitter's names only, plain or zipped, never ``-temp.log``) and those of
its keep folder, where split retention never zips or deletes, so a split
moved there to keep it is still found. No other subfolder is entered.

Missing or not known. A stamp no file carries is missing: splitting was
off for that session or wrote to another folder, or the file was moved,
deleted, or sent to the Recycle Bin by split retention. A fight with no
stamp ('') is from a session whose BEGIN_LOG the engine never saw (the app
attached to a session that began beyond its 2 GB lookback, or a reviewed
log opens mid-session): it is not known, and nothing is looked for.

The clock. The stamp is local wall-clock time, by this machine's time zone
with that zone's rules for the instant, so daylight saving shifts
nothing: in Chris's folder each of the 408 splits holds one session, its
BEGIN_LOG the first line, and the stamp worked out from that line is the
file's own in all 408, 250 at UTC+10 and 158 at UTC+11. A split written
under another time zone (the machine's was changed, or the folder came
from another machine) carries a name this machine would not give the same
BEGIN_LOG, so its session shows as missing. The hour repeated as daylight
saving ends gives two instants one stamp, so two sessions begun an hour
apart in it would each be offered both files; no session in that folder
began before 7 a.m. A session that runs past midnight keeps the day it
began; none in that folder did (the latest ended at 23:46).
"""

import os
import re
import zipfile
import zlib
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from log_open import open_zip
from split_retention import (
    KEEP_FOLDER,
    ZIP_SUFFIX,
    SplitFile,
    parse_split_name,
    scan_splits,
    zip_member,
    zipped_log_size,
    zone_part,
)

# The copy number the splitter added to a name already taken (issue #85)
_COPY = re.compile(r"-(\d+)\.log(?:\.zip)?$")
_STAMP = "%y%m%d%H%M%S"
# How long before a list's first session an earlier split of its instance
# is looked for: a relog's new session comes minutes later (a Sunspire
# run, 2026-08-30: 31 minutes), and a trial runs an hour or two
EARLIER_WITHIN_S = 3 * 3600
# A file's first ZONE_CHANGED line, and how far into the file it is looked
# for: many times the definitions of the longest session (see the module)
_ZONE_LINE = re.compile(rb"^(\d+),ZONE_CHANGED,", re.MULTILINE)
_HEAD_BYTES = 8 * 1024 * 1024
_CHUNK = 128 * 1024
# The time a whole line begins with, and how much of a file's end is read
# for its last line's
_LINE_TIME = re.compile(rb"\n(\d+),(?=[A-Z_]+[,\r\n])")
_TAIL_BYTES = 64 * 1024


@dataclass(frozen=True)
class SessionSplits:
    """The split files of one session of a block: *stamp* is '' when the
    fights' session is not known, and *files* is () when no file holds it,
    else every file that does, the whole session first. *at_ms* is the time
    of the first of the fights asked for (splits_holding), by which
    split_now finds the file again once it is renamed."""
    stamp: str
    files: tuple[SplitFile, ...] = ()
    at_ms: int | None = None

    @property
    def known(self) -> bool:
        """The fights carry their session's stamp."""
        return bool(self.stamp)

    @property
    def missing(self) -> bool:
        """The session is known, but no file in the folder holds it."""
        return bool(self.stamp) and not self.files

    @property
    def best(self) -> SplitFile | None:
        """The file to offer: the largest, the whole session."""
        return self.files[0] if self.files else None


def splits_for(stamps: Iterable[str], split_dir: Path | str | None) -> list[SessionSplits]:
    """One SessionSplits for each stamp of *stamps* (the session_stamp of a
    block's fights, in fight order), in the order first met, with the files
    in *split_dir* and its keep folder that hold that session; '' (no stamp)
    is an entry of its own in its place. With *split_dir* None every known
    session is missing."""
    order = list(dict.fromkeys(str(stamp or "") for stamp in stamps))
    wanted = {stamp for stamp in order if stamp}
    found: dict[str, list[tuple[int, SplitFile]]] = {}
    if split_dir is not None and wanted:
        folder = Path(split_dir)
        for place, where in enumerate((folder, folder / KEEP_FOLDER)):
            for split in scan_splits(where, wanted):
                found.setdefault(split.stamp, []).append((place, split))
    return [SessionSplits(stamp, _whole_first(found.get(stamp, []))) for stamp in order]


def splits_holding(moments: Iterable[tuple[str, int | None]],
                   split_dir: Path | str | None) -> list[SessionSplits]:
    """splits_for, for fights: *moments* are each fight's session_stamp and
    the time of its BEGIN_COMBAT line (FightLocator.start_ms). One
    SessionSplits for each part of a session that holds one of them, in the
    order first met, with that part's files alone (see the module). A fight
    with no time (None) gets all the files of its session, the largest
    first, as splits_for gives them."""
    moments = [(str(stamp or ""), at_ms) for stamp, at_ms in moments]
    sessions = {session.stamp: session.files
                for session in splits_for((stamp for stamp, _at in moments), split_dir)}
    spans: dict[Path, tuple[int | None, int | None]] = {}
    found: dict[tuple, SessionSplits] = {}
    for stamp, at_ms in moments:
        files = _part_files(sessions[stamp], at_ms, spans)
        found.setdefault((stamp, files[0].path if files else None),
                         SessionSplits(stamp, files, at_ms))
    return list(found.values())


def _part_files(files: tuple[SplitFile, ...], at_ms: int | None,
                spans: dict[Path, tuple[int | None, int | None]]) -> tuple[SplitFile, ...]:
    """Those of a session's *files* that begin last before *at_ms* and go on
    to it, then the ones that cannot be read; *spans* keeps where each
    begins and ends."""
    if at_ms is None:
        return files
    for split in files:
        if split.path not in spans:
            spans[split.path] = part_start(split), part_end(split)
    unread = tuple(split for split in files if spans[split.path][0] is None)
    holding = [(start, split) for split in files
               for start, end in (spans[split.path],)
               if start is not None and start <= at_ms and (end is None or at_ms <= end)]
    last = max((start for start, _split in holding), default=None)
    return tuple(split for start, split in holding if start == last) + unread


def part_start(split: SplitFile) -> int | None:
    """The log's time of the file's first ZONE_CHANGED line, where the part
    of the session it holds begins: 0 when it has none in _HEAD_BYTES, None
    when the file cannot be read."""
    try:
        if split.zipped:
            with open_zip(split.path) as zf, zf.open(zip_member(split.path)) as f:
                return _first_zone_ms(f)
        with open(split.path, "rb") as f:
            return _first_zone_ms(f)
    except (OSError, EOFError, KeyError, ValueError, RuntimeError, zipfile.BadZipFile, zlib.error):
        return None


def part_end(split: SplitFile) -> int | None:
    """The log's time of the file's last whole line; None when it is not
    known, as for a zip (see the module)."""
    if split.zipped:
        return None
    try:
        with open(split.path, "rb") as f:
            f.seek(max(0, f.seek(0, os.SEEK_END) - _TAIL_BYTES))
            tail = f.read()
    except OSError:
        return None
    times = _LINE_TIME.findall(tail[:tail.rfind(b"\n") + 1])
    return int(times[-1]) if times else None


def _first_zone_ms(f) -> int:
    read, line = 0, b""
    while read < _HEAD_BYTES and (chunk := f.read(_CHUNK)):
        read += len(chunk)
        data = line + chunk
        match = _ZONE_LINE.search(data)
        if match:
            return int(match.group(1))
        line = data[data.rfind(b"\n") + 1:]  # cut by the chunk's end
    return 0


def earlier_split(stamp: str, zone: str, vet: bool, split_dir: Path | str | None) -> SplitFile | None:
    """The whole split of the session just before *stamp* in *split_dir*
    and its keep folder, the file of it whose name gives the same zone and
    difficulty (the last such part of it), when it began within
    EARLIER_WITHIN_S before *stamp*; else None.

    For a fight list that begins inside a run. The app reads the log's
    latest logging session alone, at its start and at a Settings replay,
    so a run begun in an earlier session (a relog, a crash) lists only its
    later fights, and its split links only the later session's: of the 408
    splits in the maintainer's folder, 31 begin inside a trial already in
    progress (the fresh review of PR #210). The session before is the one
    to offer when its file's name says the same instance. The splitter
    names a file for the zone with the most of its session's combat, so an
    earlier session fought mostly elsewhere is not offered, nor one hours
    older."""
    if not stamp or split_dir is None:
        return None
    try:
        began = datetime.strptime(stamp, _STAMP)  # noqa: DTZ007
    except ValueError:
        return None
    folder = Path(split_dir)
    earlier = [(place, split) for place, where in enumerate((folder, folder / KEEP_FOLDER))
               for split in scan_splits(where) if split.stamp < stamp]
    if not earlier:
        return None
    last = max(split.stamp for _place, split in earlier)
    if (began - datetime.strptime(last, _STAMP)).total_seconds() > EARLIER_WITHIN_S:  # noqa: DTZ007
        return None
    same = _whole_first([(place, split) for place, split in earlier
                         if split.stamp == last and _of_instance(split, zone, vet)])
    if len(same) < 2:
        return same[0] if same else None
    return max(same, key=lambda split: part_start(split) or 0)  # the first of a tie: the whole one


def split_now(path: Path | str, at_ms: int | None = None) -> Path | None:
    """Where the split a page linked as *path* is now: *path*, or its zip
    once split retention has made one, or the file it is since the splitter
    renamed it, as another zone took the lead in its combat
    (esolog_tail.LogSplitter). None when it is gone.

    It is known by *at_ms*, the time of a fight in it (SessionSplits.at_ms):
    the zone in its name is what changes, two visits to a trial are two
    files of one zone, and the name it had can be another part's by now.
    With no time, or for a file the splitter did not name, only *path* and
    its zip are looked for."""
    path = Path(path)
    zipped = path.with_name(path.name + ZIP_SUFFIX[len(".log"):])
    parsed = parse_split_name(path.name)
    if parsed is None or at_ms is None:
        return next((there for there in (path, zipped) if there.is_file()), None)
    (session,) = splits_holding([(parsed[0], at_ms)], path.parent)
    files = [split.path for split in session.files]
    return next((there for there in (path, zipped) if there in files), files[0] if files else None)


def _of_instance(split: SplitFile, zone: str, vet: bool) -> bool:
    """Whether the file's name gives this zone and difficulty."""
    return split.vet == bool(vet) and _zone_key(split.zone) == _zone_key(zone)


def _zone_key(zone) -> str:
    # The splitter writes a zone as zone_part does (spaces as dashes, a
    # colon as a space), and parse_split_name reads every dash back as a
    # space; a zone from either side passes through zone_part to meet
    return zone_part(str(zone or "")).replace("-", " ").casefold()


def _whole_first(files: list[tuple[int, SplitFile]]) -> tuple[SplitFile, ...]:
    """A session's files, the one holding the most of it first (see the
    module); a lone file as it is, its zip not opened."""
    if len(files) < 2:
        return tuple(split for _place, split in files)

    def rank(item):
        place, split = item
        size = zipped_log_size(split.path) if split.zipped else split.size
        copy = _COPY.search(split.path.name)
        # A zip that does not open goes last
        return (-(size if size is not None else -1), split.zipped, place,
                int(copy.group(1)) if copy else 0, split.path.name)

    return tuple(split for _place, split in sorted(files, key=rank))
