#!/usr/bin/env python3
"""Put the app's parts through real faults in a scratch folder and say what
each did (issue #390, part 2): a log that goes, comes back, is cut short or
is held; a split folder that is gone, full or held by another copy; settings
that are damaged; a review of a file that is not whole.

    python -X utf8 scripts/fault_table.py            # every cell
    python -X utf8 scripts/fault_table.py split      # the cells of one part

A cell is a function under @cell(part, fault). It makes the fault for real
where it can (a file held with no sharing, a file where a folder should be, a
zip cut in half) and returns what came of it: the fights listed against those
the log holds, the split's lines against the log's, and what the player was
told, as the window is told it: "status" a status-bar message, "warning" one
that stays. A cell ends in "raised" when an exception left the app's own code
through the slot or call the window makes.

What the cells use is tests/fixtures/golden_fight.log, which is made up. No
real log, settings file or split folder is touched: each engine gets an
AppConfig of its own in the scratch folder, and every window is offscreen.
"""
import argparse
import collections
import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import traceback
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "src")]
GOLDEN = (ROOT / "tests" / "fixtures" / "golden_fight.log").read_text(encoding="utf-8").splitlines()
FIGHTS = 2
CELLS: list[tuple] = []


def cell(part: str, fault: str):
    def keep(function):
        CELLS.append((part, fault, function))
        return function
    return keep


def session(number: int = 0) -> bytes:
    """The golden log as the game writes it, its start *number* hours on."""
    first = GOLDEN[0].split(",")
    first[2] = str(int(first[2]) + number * 3_600_000)
    return ("\r\n".join([",".join(first), *GOLDEN[1:]]) + "\r\n").encode("utf-8")


class App:
    """The engine worker as the window runs it, on this thread."""

    def __init__(self, folder: pathlib.Path, split: pathlib.Path | None = None, config: dict | None = None):
        from app_config import AppConfig
        from gui.engine_worker import EngineWorker
        self.log = folder / "Encounter.log"
        path = folder / "settings" / "config.json"
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            settings = {"log_path": str(self.log), **(config or {})}
            if split is not None:
                settings["split"] = {"enabled": True, "dir": str(split)}
            path.write_text(json.dumps(settings), encoding="utf-8")
        self.worker = EngineWorker(AppConfig(path=path))
        self.told: list[str] = []
        self.fights = 0
        self.worker.diagnostic.connect(lambda text: self.told.append(f"status: {text}"))
        self.worker.warning.connect(lambda source, text: self.told.append(f"warning: {text or source + ' cleared'}"))
        self.worker.waiting_for_log.connect(lambda _path: self.told.append("status: waiting for the log"))
        self.worker.archive_event.connect(lambda event: self.told.append(f"status: archive {event.kind} {event.reason}".rstrip()))
        self.worker.fight_completed.connect(lambda _entry: setattr(self, "fights", self.fights + 1))
        # The window empties its list as a restart begins, and the restart
        # lists the log's latest session afresh (issue #486)
        self.worker.monitoring_restarting.connect(lambda: setattr(self, "fights", 0))

    def start(self) -> "App":
        self.worker.start()
        for timer in (self.worker._poll_timer, self.worker._wait_timer):
            timer.stop()  # the cells poll
        return self

    def poll(self, times: int = 1) -> None:
        for _time in range(times):
            self.worker._poll()

    def look(self) -> None:
        self.worker._check_log_appeared()

    def close(self) -> None:
        self.worker._teardown()

    def result(self, wanted: int) -> str:
        said = [text for text in dict.fromkeys(self.told) if not text.startswith("status: Loading last session")]
        return f"{self.fights} fights listed of {wanted}; told: {' | '.join(said) or 'nothing'}"


@contextlib.contextmanager
def held(path: pathlib.Path):
    """*path* open with no sharing, as a virus scanner or a sync may hold it."""
    from log_archiver import _ExclusiveFile
    file = _ExclusiveFile(path)
    try:
        yield
    finally:
        file.close()


def split_lines(folder: pathlib.Path) -> str:
    lines = [line for path in sorted(folder.glob("*.log")) for line in path.read_bytes().splitlines()]
    wanted = session().splitlines()
    missing = sum((collections.Counter(wanted) - collections.Counter(lines)).values())
    names = [path.name for path in folder.glob("*.log")]
    return f"split: {len(names)} file(s), {missing} of {len(wanted)} lines missing"


# ------------------------------------------------------------- the tailer --

@cell("tailer", "no log at the start, then one")
def _(folder):
    app = App(folder).start()
    app.log.write_bytes(session())
    app.look()
    return app.result(2)


@cell("tailer", "held by another program for three polls, then free")
def _(folder):
    (folder / "Encounter.log").write_bytes(b"")
    app = App(folder).start()
    app.log.write_bytes(session())
    with held(app.log):
        app.poll(3)
    app.poll()
    return app.result(2)


@cell("tailer", "held by another program as the app starts")
def _(folder):
    app = App(folder)
    app.log.write_bytes(session())
    with held(app.log):
        app.start()
    app.poll(2)
    app.log.write_bytes(session() + session(1))
    app.poll(2)
    return app.result(4)


@cell("tailer", "gone for a moment, then back as it was (a network or synced folder)")
def _(folder):
    app = App(folder)
    app.log.write_bytes(session())
    app.start()
    away = app.log.rename(folder / "away")
    app.poll()
    away.rename(app.log)
    app.look()
    return app.result(2)


@cell("tailer", "cut short, then written on")
def _(folder):
    app = App(folder)
    app.log.write_bytes(session())
    app.start()
    app.log.write_bytes(session()[:2000])
    app.poll()
    app.log.write_bytes(session())
    app.poll()
    return app.result(2)


@cell("tailer", "replaced by a shorter log")
def _(folder):
    app = App(folder)
    app.log.write_bytes(session() + session(1))
    app.start()
    app.log.write_bytes(session(2))
    app.poll()
    return app.result(4)


@cell("tailer", "replaced by a longer log between two polls")
def _(folder):
    app = App(folder)
    app.log.write_bytes(session())
    app.start()
    app.log.write_bytes(session(2) + session(3))
    app.poll()
    return app.result(6)


@cell("tailer", "the game ended in the middle of a line, then a new session")
def _(folder):
    app = App(folder, split=folder / "splits")
    app.log.write_bytes(b"")
    app.start()
    cut = session()[:-30]
    app.log.write_bytes(cut)
    app.poll()
    app.log.write_bytes(cut + session(1))
    app.poll()
    app.close()
    names = len(list((folder / "splits").glob("*.log")))
    return app.result(4) + f"; {names} split(s) of 2"


@cell("tailer", "one line the engine cannot take, in a session being joined")
def _(folder):
    app = App(folder)
    app.log.write_bytes(session().replace(b"\r\n10000,BEGIN_COMBAT", b'\r\n9000,"' + b"a" * 140_000 + b'"\r\n10000,BEGIN_COMBAT'))
    app.start()
    return app.result(2)


def _with_setting(folder, setting: dict) -> str:
    app = App(folder, config=setting)
    app.log.write_bytes(session())
    app.start()
    app.look()  # two seconds on
    app.look()
    return app.result(2)


@cell("tailer", "its rules are a list, by hand")
def _(folder):
    return _with_setting(folder, {"tracking": {"version": 8, "rules": [1]}})


@cell("tailer", "the same, and no log yet")
def _(folder):
    app = App(folder, config={"tracking": {"version": 8, "rules": [1]}}).start()
    app.look()
    app.look()
    return app.result(0)


@cell("tailer", "the archive's size is a word, by hand")
def _(folder):
    return _with_setting(folder, {"archive": {"size_threshold_mb": "1 GB"}})


# ----------------------------------------------------------- the splitter --

@cell("split", "the folder cannot be made (a file is there, or the drive is gone)")
def _(folder):
    (folder / "splits").write_text("a file")
    app = App(folder, split=folder / "splits" / "here")
    app.log.write_bytes(session())
    try:
        app.start()
    finally:
        print(app.result(2))
    return app.result(2)


@cell("split", "the folder goes while the app runs")
def _(folder):
    splits = folder / "splits"
    app = App(folder, split=splits)
    app.log.write_bytes(b"")
    app.start()
    for path in splits.iterdir():
        path.unlink()
    splits.rmdir()
    app.log.write_bytes(session())
    app.poll()
    return app.result(2)


@cell("split", "a name too long for Windows")
def _(folder):
    splits = folder / ("s" * 110) / ("t" * 110)
    app = App(folder, split=splits)
    app.log.write_bytes(session())
    app.start()
    app.poll()
    app.close()
    return app.result(2) + "; " + split_lines(splits)


@cell("split", "a folder and a zone with letters outside ASCII")
def _(folder):
    splits = folder / "Aufnahmen für später 記録"
    app = App(folder, split=splits)
    app.log.write_bytes(session().replace(b'"Coral Aerie"', '"Höhle"'.encode()))
    app.start()
    app.close()
    names = [f"{path.name} ({path.stat().st_size} bytes)" for path in splits.iterdir()]
    return app.result(2) + f"; files: {names}"


@cell("split", "a zone with a colon in its name, as Blackreach: Greymoor Caverns has")
def _(folder):
    splits = folder / "splits"
    app = App(folder, split=splits)
    app.log.write_bytes(session().replace(b"Coral Aerie", b"Blackreach: Greymoor Caverns"))
    app.start()
    app.close()
    files = [f"{path.name} ({path.stat().st_size:,} bytes)" for path in splits.iterdir()]
    return app.result(2) + f"; files: {files} of {app.log.stat().st_size:,}"


@cell("split", "the lock of a copy that crashed, its process id now another program's")
def _(folder):
    splits = folder / "splits"
    splits.mkdir()
    (splits / ".esolog-tail-split.lock").write_text(str(os.getppid()))
    app = App(folder, split=splits)
    app.log.write_bytes(session())
    app.start()
    app.close()
    return app.result(2) + "; " + split_lines(splits)


class _FullDisk(io.RawIOBase):
    """A file on a disk that has *left* bytes free, until told otherwise."""
    left = 0

    def __init__(self, path, mode):
        super().__init__()
        self._file = open(path, "ab" if mode == "a" else "wb", buffering=0)  # noqa: SIM115 - closed with this one

    def writable(self):
        return True

    def write(self, data):
        if len(data) > _FullDisk.left:
            raise OSError(28, "No space left on device")
        _FullDisk.left -= len(data)
        return self._file.write(data)

    def close(self):
        if not self.closed:
            try:
                super().close()
            finally:
                self._file.close()


@cell("split", "the disk fills, then has room again")
def _(folder):
    import esolog_tail
    splits = folder / "splits"

    def full_open(path, mode="r", *args, **named):
        if mode in ("a", "w") and str(splits) in str(path):
            return io.TextIOWrapper(io.BufferedWriter(_FullDisk(path, mode)), encoding="utf-8", newline=named.get("newline"))
        return open(path, mode, *args, **named)

    app = App(folder, split=splits)
    app.log.write_bytes(b"")
    app.start()
    esolog_tail.open = full_open
    _FullDisk.left = 12_000
    lines = session().splitlines(keepends=True)
    data = b"".join([*lines[:-1], *(b"%d,MAP_CHANGED,1301,\"Coral Aerie\",\"x/y\"\r\n" % (141_000 + n) for n in range(2000)), lines[-1]])
    try:
        step = len(data) // 8
        for piece in range(1, 10):
            app.log.write_bytes(data[:piece * step])
            if piece == 5:
                _FullDisk.left = 1 << 30
            app.poll()
        app.close()
    finally:
        del esolog_tail.open
    got = collections.Counter(line for path in splits.glob("*.log") for line in path.read_bytes().splitlines())
    wanted = collections.Counter(data.splitlines())
    return (app.result(2) + f"; split: {sum((wanted - got).values())} of {sum(wanted.values())} lines missing, "
            f"{sum((got - wanted).values())} lines in pieces")


# ----------------------------------------------------------- the archiver --

@cell("archive", "the archive folder cannot be made")
def _(folder):
    (folder / "taken").write_text("a file")
    app = App(folder, config={"archive": {"dir": str(folder / "taken" / "here")}})
    app.log.write_bytes(session())
    app.start()
    app.worker.archive_now()
    return app.result(2) + f"; the log is {'kept' if app.log.exists() else 'GONE'}"


@cell("archive", "the app was killed while it zipped")
def _(folder):
    (folder / "Encounter-250820224125.zip.partial").write_bytes(b"x" * 1000)
    app = App(folder)
    app.log.write_bytes(session())
    app.start()
    app.worker.archive_now()
    left = [path.name for path in folder.glob("*.partial")]
    return app.result(2) + f"; left behind: {left or 'nothing'}"


@cell("archive", "the log is held by the game")
def _(folder):
    app = App(folder, config={"archive": {"delete_original": True}})
    app.log.write_bytes(session())
    app.start()
    with open(app.log, "ab"):
        app.worker.archive_now()
    return app.result(2) + f"; the log is {'kept' if app.log.exists() else 'GONE'}"


# ----------------------------------------------------------- the settings --

def _told(config) -> str:
    """What the window says of the settings (MainWindow._tell_settings)."""
    said = [text for text in (config.unread, ". ".join(config.noted), f"wrong: {', '.join(config.wrong)}" if config.wrong else "",
                              f"not saved: {config.unsaved}" if config.unsaved else "") if text]
    return "told: " + ("; ".join(said) or "nothing")


def _saved_after(folder: pathlib.Path, text: bytes) -> str:
    from app_config import AppConfig
    path = folder / "config.json"
    path.write_bytes(text)
    config = AppConfig(path=path)
    kept = config.get("log_path")
    config.set("window.geometry", "x")  # what closing the window saves
    config.save()
    after = json.loads(path.read_text(encoding="utf-8")).get("log_path")
    others = [other.name for other in folder.iterdir() if other.name != "config.json"]
    return f"log_path read as {kept!r}, on disk after the next close {after!r}; a copy of the old file: {others or 'none'}; {_told(config)}"


_SETTINGS = json.dumps({"log_path": "D:/my.log", "tracking": {"version": 7, "rules": "mine"}}, indent=2).encode()


@cell("settings", "cut short (a crash or a full disk as it was written)")
def _(folder):
    return _saved_after(folder, _SETTINGS[:-10])


@cell("settings", "one comma too many, by hand")
def _(folder):
    return _saved_after(folder, _SETTINGS.replace(b'"D:/my.log"', b'"D:/my.log",'))


@cell("settings", "saved by Notepad with a byte order mark")
def _(folder):
    return _saved_after(folder, b"\xef\xbb\xbf" + _SETTINGS)


@cell("settings", "from a newer version (a key and a rules version this one does not know)")
def _(folder):
    from app_config import AppConfig
    path = folder / "config.json"
    path.write_text(json.dumps({"tracking": {"version": 99, "rules": "mine"}, "later": {"a": 1}}), encoding="utf-8")
    config = AppConfig(path=path)
    config.save()
    after = json.loads(path.read_text(encoding="utf-8"))
    return f"unknown key kept: {after.get('later') == {'a': 1}}; rules kept: {after['tracking']['rules'] == 'mine'}; rules version 99 written back as {after['tracking']['version']}"


@cell("settings", "the file cannot be written")
def _(folder):
    from app_config import AppConfig
    path = folder / "config.json"
    path.write_bytes(_SETTINGS)
    config = AppConfig(path=path)
    config.set("log_path", "D:/other.log")
    with held(path):
        config.save()
    told, before = _told(config), json.loads(path.read_text(encoding="utf-8"))["log_path"]
    config.save()
    return (f"on disk: {before!r} (set to 'D:/other.log'); {told}; let go and tried again: "
            f"{json.loads(path.read_text(encoding='utf-8'))['log_path']!r}; left: {[p.name for p in folder.iterdir()]}")


@cell("settings", "the file is held as the app starts")
def _(folder):
    from app_config import AppConfig
    path = folder / "config.json"
    path.write_bytes(_SETTINGS)
    with held(path):
        config = AppConfig(path=path)
    config.set("window.geometry", "x")
    config.save()
    after = json.loads(path.read_text(encoding="utf-8"))
    return f"log_path read as {config.get('log_path')!r}, on disk after the next close {after['log_path']!r}; {_told(config)}"


@cell("settings", "two copies of the app, each saving")
def _(folder):
    from app_config import AppConfig
    path = folder / "config.json"
    path.write_bytes(_SETTINGS)
    one, two = AppConfig(path=path), AppConfig(path=path)
    one.set("log_path", "D:/chosen in the first.log")
    one.save()
    two.set("window.geometry", "x")
    two.save()
    return f"the first copy's choice on disk: {json.loads(path.read_text(encoding='utf-8'))['log_path']!r}"


def _leaves(node: dict, name: str = ""):
    for key, value in node.items():
        if isinstance(value, dict) and value:
            yield from _leaves(value, f"{name}{key}.")
        else:
            yield f"{name}{key}"


@cell("settings", "a value of the wrong kind, for each setting in turn")
def _(folder):
    """The engine started on each, and the Settings dialog opened."""
    from app_config import DEFAULTS, AppConfig
    from app_startup import run_startup_sequence
    from gui.settings_dialog import SettingsDialog
    broken = collections.defaultdict(list)
    (folder / "Encounter.log").write_bytes(session())
    tried = 0
    for key in _leaves(DEFAULTS):
        for value in ("word", -1, [1], {"a": 1}, True):
            tried += 1
            path = folder / f"c{tried}" / "config.json"
            path.parent.mkdir()
            settings: dict = {"log_path": str(folder / "Encounter.log")}
            node = settings
            *above, last = key.split(".")
            for part in above:
                node = node.setdefault(part, {})
            node[last] = value
            path.write_text(json.dumps(settings), encoding="utf-8")
            config = AppConfig(path=path)
            for what, call in (("the engine", lambda config=config: run_startup_sequence(config, [])),
                               ("Settings", lambda config=config: SettingsDialog(config).deleteLater())):
                try:
                    call()
                except Exception as problem:  # noqa: BLE001 - the result
                    broken[f"{what} does not start ({type(problem).__name__})"].append(key)
    return f"{tried} tried; " + ("; ".join(f"{what}: {', '.join(dict.fromkeys(keys))}" for what, keys in broken.items()) or "all start")


# ------------------------------------------------------------- the review --

def _review(path: pathlib.Path) -> str:
    """What the window would be sent for a review of *path*."""
    import time

    from app_config import AppConfig
    from gui.review_runner import ReviewRunner
    events = []
    with tempfile.TemporaryDirectory() as folder:
        config = AppConfig(path=pathlib.Path(folder) / "c.json")
        for step in ("outline", "replay"):
            runner = ReviewRunner()
            if step == "outline":
                runner.outline(str(path), "", events.append)
            else:
                runner.replay(config, str(path), "", -1, events.append)
            runner.wait(60)
            time.sleep(0.01)
    last = [event for event in events if event.kind != "progress"]
    return "; ".join(f"{event.kind}" + (f" ({event.reason})" if event.reason else "")
                     + (f", {len(event.fights)} fights" if event.kind == "loaded" else "") for event in last)


@cell("review", "the file is gone")
def _(folder):
    return _review(folder / "none.log")


@cell("review", "the file is held by another program")
def _(folder):
    (folder / "a.log").write_bytes(session())
    with held(folder / "a.log"):
        return _review(folder / "a.log")


def _zip(folder: pathlib.Path, times: int = 200) -> pathlib.Path:
    path = folder / "a.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("a.log", b"".join(session(n) for n in range(times)))
    return path


@cell("review", "a zip cut in half")
def _(folder):
    path = _zip(folder)
    path.write_bytes(path.read_bytes()[:path.stat().st_size // 2])
    return _review(path)


@cell("review", "a zip with one damaged byte")
def _(folder):
    path = _zip(folder)
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(data)
    return _review(path) + " (the zip holds 400)"


@cell("review", "one line of 400 fights the engine cannot take")
def _(folder):
    lines = b"".join(session(n) for n in range(200))
    half = lines.index(b"\r\n", len(lines) // 2) + 2
    (folder / "a.log").write_bytes(lines[:half] + b'1,"' + b"a" * 140_000 + b'"\r\n' + lines[half:])
    return _review(folder / "a.log")


@cell("review", "a file that is no log")
def _(folder):
    (folder / "a.log").write_bytes(os.urandom(200_000))
    return _review(folder / "a.log")


# ------------------------------------------------------ the fight history --

@cell("history", "its last line cut short, and one damaged line inside")
def _(folder):
    import fight_index
    import review_load
    from app_config import AppConfig
    from app_startup import build_analyzer
    from fight_index import FightIndex
    # The golden log's monster has no boss flag, and a fight of trash has no line
    (folder / "a.log").write_bytes(b"".join(session(n) for n in range(3)).replace(b"MONSTER,F,0,105634,F", b"MONSTER,F,0,105634,T"))
    analyzer = build_analyzer(AppConfig(path=folder / "c.json"), [])
    _shown, fights = review_load.replay_log(analyzer, folder / "a.log")
    path = folder / "fights.jsonl"
    index = FightIndex(path)
    index.load()
    for entry in fights:
        index.add(fight_index.fight_line(entry))
    before = len(index)
    data = path.read_bytes()
    second = data.index(b"\n") + 1
    path.write_bytes(data[:second] + b"{" + data[second:-20])
    again = FightIndex(path)
    again.load()
    held_after = len(again)
    again.add(fight_index.fight_line(fights[-1]))
    third = FightIndex(path)
    third.load()
    return f"{before} written, {held_after} read back; the last added again: {len(third)} read"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Put the app's parts through faults and say what each did.")
    parser.add_argument("parts", nargs="*", choices=sorted({part for part, _fault, _run in CELLS}) or None, metavar="PART")
    args = parser.parse_args(argv)
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    raised = 0
    for part, fault, run in CELLS:
        if args.parts and part not in args.parts:
            continue
        with tempfile.TemporaryDirectory(prefix="fault-", ignore_cleanup_errors=True) as scratch:
            printed = io.StringIO()
            folder = pathlib.Path(scratch)
            try:
                with contextlib.redirect_stdout(printed):
                    result = run(folder)
            except Exception as problem:  # noqa: BLE001 - the result
                raised += 1
                frames = [f for f in traceback.extract_tb(problem.__traceback__) if "src" in pathlib.Path(f.filename).parts]
                where = f"{pathlib.Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else "this script"
                result = f"RAISED {type(problem).__name__} at {where}; {printed.getvalue().strip()}"
            print(f"{part:9} {fault}\n          {result.replace(scratch, '<scratch>').replace(scratch.replace(chr(92), chr(92) * 2), '<scratch>')}")
    app.processEvents()
    print(f"{raised} cells raised")
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="backslashreplace")
    sys.exit(main())
