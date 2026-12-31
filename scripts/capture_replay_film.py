#!/usr/bin/env python3
"""Film a fight's replay for the home page (issue #677): the real positions
window, played by its own Play over a log's fight, frame by frame.

    python scripts/capture_replay_film.py --log path/to/split.log

writes site/replay-film.mp4 and site/replay-film.webp, the still the page
shows until the film plays. The log is read, never written.

Which fight. Xoryn, the last boss of Lucent Citadel, in the dark theme: the
maintainer's choice of 2026-12-31, for the way the group runs from room to
room before it reaches the boss. One stretch of the fight shows either the run
or the boss, so the film has two shots (SHOTS), of the kill of 2026-11-21 in
261121184814-Lucent-Citadel-vet.log: the corridors, then the group's arrival
in the chamber and Xoryn's health falling, its blend over before the fight's
one death at 6:21. The clock and the bar under the picture say what was left
out.
Another log needs its own --shot. The kill filmed is the log's longest of
--boss.

Nobody's name. Hide names keeps the handle of the player who wrote the log,
in the app and in the guide's pictures. This film is the first thing a
visitor sees, so it hides that one too (FilmWindow in film_window), and every
frame is checked: a name or a handle of anyone in the fight among the words
of the window stops the run (names_shown).

The installed app's look. The window is drawn on the real platform, kept off
the desktop by Qt.WA_DontShowOnScreen, since the offscreen platform has not
the Windows 11 style (capture_screenshots.py has the finding, issue #252). So
this runs on Windows only. The scale is set here (SCALE) and not by the
machine's screen, so that the film has the same size wherever it is made.

Playing. The window reckons the moment from a wall clock (its module has the
design). It is given one that stands still while a frame is drawn, so each
frame is the one the app would draw at that time, however long the drawing
takes, and none is dropped.

The loop. A shot's last FADE_S blend into the start of the next one, and the
last shot's into the start of the first, so the film starts again without a
jump.

The file. H.264 in an MP4, which every browser plays, and small beside a GIF:
a GIF has 256 colours and stores no movement. A film above MAX_BYTES is
refused, since visitors on a phone pay for it; raise --quality's number, or
make it shorter.

Needs PySide6 and, only here, the program ffmpeg: on the PATH, or named by
--ffmpeg. The app does not use it. `pip install imageio-ffmpeg` in an
environment of its own brings one without installing it on the machine.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILM, STILL = "replay-film.mp4", "replay-film.webp"

SIZE = (1120, 700)      # the window, in the app's own pixels: the page shows it 1066 wide
SCALE = 1.5             # the film's pixels for each of those, for sharp screens
CANVAS_SHARE = 0.62     # of the width, for the picture beside the table
FPS = 30                # as the app plays (positions_window.FRAME_MS)
SHOTS = ("1:58-2:36", "5:36-6:17")
FADE_S = 0.5
MAX_BYTES = 2_000_000


def clock_ms(text: str) -> int:
    """'1:23.5' or '83.5' as ms."""
    match = re.fullmatch(r"(?:(\d+):)?(\d+(?:\.\d+)?)", text)
    if not match:
        raise argparse.ArgumentTypeError(f"{text!r} is no time like 1:23")
    return round((int(match.group(1) or 0) * 60 + float(match.group(2))) * 1000)


def shot_ms(text: str) -> tuple:
    """'1:58-2:36' as (from, to) in ms into the fight."""
    start, _, end = text.partition("-")
    shot = (clock_ms(start), clock_ms(end))
    if shot[0] >= shot[1]:
        raise argparse.ArgumentTypeError(f"{text!r} ends before it starts")
    return shot


def find_ffmpeg(named: str = "") -> str:
    """The ffmpeg to use: the one *named*, else the PATH's."""
    found = shutil.which(named or "ffmpeg")
    if not found:
        sys.exit(f"no ffmpeg {'at ' + named if named else 'on the PATH'}: see this script's head")
    return found


def names_of(entry) -> frozenset:
    """Every name of a player in the fight, handles and characters."""
    names = set()
    for player in (*(entry.player_names or ()), *(entry.players or ())):
        names |= {player.get("name"), player.get("character")}
    for unit in entry.locator.units:
        if unit.kind in ("self", "group", "player"):
            names |= {unit.name, unit.character}
    from anon_names import is_anon
    return frozenset(str(name) for name in names if name and not is_anon(str(name)))


def names_shown(names, words: str) -> list:
    """Which of *names* stand in *words*, whole, whatever their capitals, a
    handle without its @ too. A player called @healer is found in the table's
    own words: that stops the film for nothing, and another log is to be had."""
    return sorted(name for name in names
                  if re.search(rf"(?<!\w){re.escape(name.lstrip('@'))}(?!\w)", words, re.IGNORECASE))


def words_of(window) -> str:
    """Every word the window shows or says of the moment."""
    from PySide6.QtWidgets import QLabel, QWidget
    words = [window.moment_text(), window.windowTitle(), str(window.canvas.note_lines())]
    words += [label.text() for label in window.findChildren(QLabel)]
    for widget in window.findChildren(QWidget):
        words += [widget.accessibleName(), widget.accessibleDescription(), widget.toolTip()]
    return "\n".join(words)


def load_fight(log: Path, boss: str):
    """(the longest kill of *boss* in *log*, its states read again)."""
    import fight_reread
    import review_load
    from app_config import AppConfig
    from app_startup import build_analyzer
    with tempfile.TemporaryDirectory() as scratch:
        config = Path(scratch) / "config.json"
        config.write_text(json.dumps({"update": {"check_enabled": False}}), encoding="utf-8")
        analyzer = build_analyzer(AppConfig(path=config).snapshot(), [])
        _shown, fights = review_load.replay_log(analyzer, log)
    kills = [fight for fight in fights if (fight.pull or {}).get("outcome") == "kill"
             and boss.lower() in (fight.boss_name or "").lower() and fight.locator is not None]
    if not kills:
        sys.exit(f"no kill of {boss} in that log")
    entry = max(kills, key=lambda fight: fight.duration_s)
    return entry, fight_reread.read_fight(
        entry.locator, fight_reread.places_for(entry.locator, reviewed=log))


def film_window(app, entry, states, size=SIZE):
    """The positions window on the fight, dressed for the film: the
    isometric view, the tanks and the bosses ticked, the tank with the most
    health selected, whose hits fill the lower table, and every name hidden."""
    from PySide6.QtCore import Qt

    from fight_reread import RereadEvent
    from gui.name_mask import NameMask
    from gui.positions_canvas import MARK_BOSS, MARK_PLAYER
    from gui.positions_window import PositionsWindow

    everyone = names_of(entry)

    class FilmWindow(PositionsWindow):
        def _bind(self):
            super()._bind()
            self._names = NameMask(True, (), everyone)

    window = FilmWindow()
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.set_isometric(True)
    tanks = [player for player in entry.players if player.get("role") == "T"]
    tank = max(tanks, key=lambda player: player.get("h") or 0, default=None)
    window.open(entry, entry.locator.start_ms, str(tank["unit_id"]) if tank else None, True)
    window.reread_done(RereadEvent("loaded", entry.locator, states))
    window.resize(*size)
    app.processEvents()
    window.splitter.setSizes([int(size[0] * CANVAS_SHARE), int(size[0] * (1 - CANVAS_SHARE))])
    for unit in window.model.units():
        if unit.mark == MARK_BOSS or (unit.mark == MARK_PLAYER and unit.role == "T"):
            window.set_ticked(unit.key, True)
    app.processEvents()
    return window


def frames(app, window, start_ms: int, count: int, speed: int, fade: int = 0, fps: int = FPS):
    """*count* pictures of the window playing at *speed* from *start_ms* into
    the fight, each checked for names.

    While playing, the window writes its header and its tables once a second
    (positions_window.DESCRIBE_MS), so they are up to 5 s of the fight behind
    the marks and the clock. That second is set to fall on picture *fade*, the
    first one the film shows unblended, which is also the page's still."""
    from gui.positions_window import DESCRIBE_MS
    names = names_of(window.entry)
    locator = window.entry.locator
    # Asked here: at the fight's end the window pauses, and past it Play
    # starts again from the fight's start
    if start_ms + (count - 1) * 1000 / fps * speed >= locator.end_ms - locator.start_ms:
        sys.exit("the fight ends within that shot and its blend: end it earlier")
    now = [0.0]
    window._wall_ms = lambda: now[0]
    window._go_to(locator.start_ms + start_ms)
    window.set_speed(speed)
    window.play()
    window._play_timer.stop()   # the frames are asked for here
    window._described_at = fade * 1000 / fps - DESCRIBE_MS
    for n in range(count):
        now[0] = n * 1000 / fps
        window._tick()
        app.processEvents()
        shown = names_shown(names, words_of(window))
        if shown:
            sys.exit(f"frame {n} shows {len(shown)} of the players' names: no film")
        yield window.grab().toImage()


def joined(shots, fade: int):
    """The pictures of all *shots* as one film that loops: each shot's last
    *fade* pictures blend into the first ones of the next shot, the last
    shot's into those of the first, which the film therefore starts after."""
    opening, tail = [], []
    for number, shot in enumerate(shots):
        held = []
        for n, picture in enumerate(shot):
            if n < fade:
                if number:
                    yield blended(tail[n], picture, (n + 1) / (fade + 1))
                else:
                    opening.append(picture)
                continue
            held.append(picture)
            if len(held) > fade:
                yield held.pop(0)
        tail = held
    for n, picture in enumerate(opening):
        yield blended(tail[n], picture, (n + 1) / (fade + 1))


def blended(under, over, share: float):
    """*under* with *share* of *over* on it."""
    from PySide6.QtGui import QPainter
    painter = QPainter(under)
    painter.setOpacity(share)
    painter.drawImage(0, 0, over)
    painter.end()
    return under


def encode(ffmpeg: str, pictures, film: Path, still: Path, quality: int, fps: int = FPS) -> tuple:
    """Write the film and, from its first picture, the still; (width,
    height, pictures)."""
    from PySide6.QtGui import QImage
    # The colours' kind, used and written down: a browser guesses it otherwise
    colours = ("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
               "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709")
    program, count, size = None, 0, (0, 0)
    try:
        for picture in pictures:
            # An odd edge is cut: H.264's colours are stored for two pixels at a time
            size = (picture.width() // 2 * 2, picture.height() // 2 * 2)
            picture = picture.copy(0, 0, *size).convertToFormat(QImage.Format_RGBA8888)
            if program is None:
                if not picture.save(str(still), "WEBP", 80):
                    sys.exit("the still could not be written: no film")
                program = subprocess.Popen(
                    [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
                     "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "{}x{}".format(*size),
                     "-r", str(fps), "-i", "-", "-an",
                     "-vf", colours,
                     # Each thread holds pictures of its own: 0.7 GB with four, more with one a core
                     "-c:v", "libx264", "-preset", "veryslow", "-crf", str(quality),
                     "-threads", "4",
                     "-movflags", "+faststart", str(film)], stdin=subprocess.PIPE)
            program.stdin.write(bytes(picture.constBits()))
            count += 1
    finally:
        if program is not None:
            program.stdin.close()
            program.wait()
    if program is None or program.returncode:
        sys.exit("ffmpeg made no film")
    return (*size, count)


def start_app():
    """The app on the machine's own platform, dark, at SCALE whatever the
    screen's."""
    os.environ.pop("QT_QPA_PLATFORM", None)
    os.environ.update(QT_ENABLE_HIGHDPI_SCALING="0", QT_FONT_DPI="96", QT_SCALE_FACTOR=str(SCALE))
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    app.setFont(QFont("Segoe UI", 9))
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    return app


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--log", type=Path, required=True, help="encounter log or split file (read only)")
    parser.add_argument("--out", type=Path, default=ROOT / "site", help="folder for the two files")
    parser.add_argument("--boss", default="Xoryn", help="the longest kill of the boss with this in its name")
    parser.add_argument("--shot", type=shot_ms, action="append", metavar="1:58-2:36",
                        help=f"a stretch of the fight; give several for several shots ({', '.join(SHOTS)})")
    parser.add_argument("--speed", type=int, default=5, choices=range(1, 6), help="the app's speed, 1 to 5")
    parser.add_argument("--quality", type=int, default=31, help="x264's crf: a higher number, a smaller file")
    parser.add_argument("--ffmpeg", default="", help="the program, when it is not on the PATH")
    args = parser.parse_args(argv)
    if sys.platform != "win32":
        sys.exit("this films the look of the app on Windows, on Windows")
    if not args.log.is_file():
        sys.exit(f"no such log: {args.log}")
    # A shot is drawn FADE_S of film longer than asked for, and the next one's start lies
    # over that; its own start lies under the one before, so it cannot be shorter than that
    fade = round(FADE_S * FPS)
    stretches = [(start, round((end - start) / 1000 / args.speed * FPS))
                 for start, end in args.shot or map(shot_ms, SHOTS)]
    if min(count for _start, count in stretches) < fade:
        sys.exit(f"a shot is too short to blend: at {args.speed}x it takes "
                 f"{FADE_S * args.speed:g} s of the fight or more")
    ffmpeg = find_ffmpeg(args.ffmpeg)
    sys.path.insert(0, str(ROOT / "src"))
    app = start_app()
    entry, states = load_fight(args.log, args.boss)
    window = film_window(app, entry, states)
    shots = [frames(app, window, start, count + fade, args.speed, fade)
             for start, count in stretches]
    args.out.mkdir(parents=True, exist_ok=True)
    # Made beside the old one and put in its place only when it is good
    with tempfile.TemporaryDirectory() as scratch:
        film, still = Path(scratch) / FILM, Path(scratch) / STILL
        width, height, count = encode(ffmpeg, joined(shots, fade), film, still, args.quality)
        window.close()
        if film.stat().st_size > MAX_BYTES:
            sys.exit(f"the film has {film.stat().st_size:,} bytes, more than {MAX_BYTES:,}: "
                     "raise --quality's number or make it shorter")
        for made in (film, still):
            shutil.copyfile(made, args.out / made.name)
            print(f"  {args.out / made.name}: {made.stat().st_size:,} bytes")
    print(f"{entry.boss_name}, {width}x{height}, {count} pictures, {count / FPS:.1f} s, no name in any")


if __name__ == "__main__":
    main()
