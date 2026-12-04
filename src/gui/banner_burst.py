"""
The burst that captures the trial completion banner (issue #167): the GUI
side of banner_capture.

Design: The capture burst. A BannerBurst lives on the UI thread, owned by the
main window, one at a time, started the moment the engine reports END_TRIAL
(on_trial_result), before the fight that carries the result is finalized:
END_COMBAT trails a successful END_TRIAL by up to six seconds on the real logs,
and the banner is on screen for ten. All the work runs on the burst's thread:
once a second until END_TRIAL's own time plus 45 s
(banner_capture.burst_seconds) it finds the game's window
(game_window.find_game_window: every second, because the window can be
minimised and come back, be moved, or change monitor while the burst runs),
keeps a Desktop Duplication reader open for the game's monitor alone
(desktop_duplication; a lost desktop, a mode or HDR switch, is reopened once,
and a game on another monitor than a second ago gets that monitor's reader),
notes what lies over the part of the window it will read
(game_window.stack_over), grabs the monitor, converts the frame
(frame_to_image), cuts the top-centre of the game's client area
(banner_capture.game_region), writes it as a PNG in a temporary folder and
reads it with the Windows recognition (one PowerShell process for the whole
burst). It then verifies the grab: the run's score on a line that lies where
the game's window is on top (banner_capture.verify_on_screen,
game_window.window_at; the app's own result strip shows the same score, issue
#261), and only if what lies over the game is the same after the read as
before the grab, so the answer is about the picture that was read. The UI
thread only takes part when the game's monitor cannot be duplicated (a remote
session), grabbing that screen through Qt's QScreen, which must be used from
the UI thread, and handing each picture to the thread with the window and
what lay over it at that moment. The first verified grab is
followed by banner_capture.FOLLOW_UP_GRABS more, a second apart, for a banner
still drawing in. For each verified grab the thread works out the part to
keep: the band of the banner's lines that were read in the game's window
(banner_capture.banner_lines, crop_rect), symmetric about the game window's
centre line, and of that band the part no other window lies over
(covered_parts, banner_capture.clear_part; issue #266). The grab kept is one
with nothing over its banner before one that was cut, else the most complete
(banner_capture.more_complete), and the UI thread saves that part of its PNG
under the run's name in the banner folder. A burst that runs out with nothing
verified, or with no game window found, ends with nothing kept, and the
reasons the thread noted (no duplication, a lost monitor, the score read
outside the game's window) go into the status-bar line. Every outcome, a
cancelled burst's too, is written to banner.log with the game's window as
last found and a line per grab (banner_capture.burst_log_text); a recognised
line's text goes in only when the line was read in the game's window or the
app's own, asked at its middle and both its ends (banner_capture.read_in;
issue #268).
The thread holds frames, images, paths and text, never a widget, so nothing of
Qt's widgets is touched off the UI thread (the rule of issue #18); the burst
deletes itself after it reports.
"""
from __future__ import annotations

import os
import queue
import shutil
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QColorSpace, QGuiApplication, QImage, QPainter

import banner_capture as bc
import desktop_duplication as dd
import game_window as gw

__all__ = ["BannerBurst", "frame_to_image", "screen_showing"]

# How long a grab of the game's monitor waits for a presented frame: the game
# presents sixty times a second; a monitor showing nothing new times out
GRAB_DEADLINE_S = 0.1


def frame_to_image(frame, sdr_white_nits: float = bc.SDR_REFERENCE_NITS) -> QImage:
    """A desktop_duplication.Frame as an 8-bit sRGB QImage. An FP16 frame
    (an HDR desktop, linear scRGB with 1.0 at 80 nits) is divided by the
    display's SDR white level over 80 nits, so what Windows shows as SDR
    white is white, then converted from linear to sRGB by Qt (see the
    design note in banner_capture). Here, on the GUI side, because the
    engine's modules never import Qt."""
    fmt = frame.format
    if fmt == dd.FORMAT_B8G8R8A8_UNORM:
        image = QImage(frame.data, frame.width, frame.height, frame.stride, QImage.Format.Format_ARGB32).copy()
        return image.convertToFormat(QImage.Format.Format_RGB32)
    if fmt == dd.FORMAT_R8G8B8A8_UNORM:
        image = QImage(frame.data, frame.width, frame.height, frame.stride, QImage.Format.Format_RGBA8888).copy()
        return image.convertToFormat(QImage.Format.Format_RGB32)
    if fmt == dd.FORMAT_R10G10B10A2_UNORM:
        image = QImage(frame.data, frame.width, frame.height, frame.stride,
                       QImage.Format.Format_A2BGR30_Premultiplied).copy()
        return image.convertToFormat(QImage.Format.Format_RGB32)
    if fmt == dd.FORMAT_R16G16B16A16_FLOAT:
        image = QImage(frame.data, frame.width, frame.height, frame.stride, QImage.Format.Format_RGBA16FPx4).copy()
        scale = bc.SDR_REFERENCE_NITS / float(sdr_white_nits or bc.SDR_REFERENCE_NITS)
        if 0 < scale < 1:
            painter = QPainter(image)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Multiply)
            painter.fillRect(image.rect(), QColor.fromRgbF(scale, scale, scale, 1.0))
            painter.end()
        image.setColorSpace(QColorSpace(QColorSpace.Primaries.SRgb, QColorSpace.TransferFunction.Linear))
        srgb = image.convertedToColorSpace(QColorSpace(QColorSpace.NamedColorSpace.SRgb))
        return srgb.convertToFormat(QImage.Format.Format_RGB32)
    raise ValueError(f"unhandled desktop format {fmt}")


class _Source:
    """One monitor read through Desktop Duplication on the burst's thread.
    A lost desktop (DXGI_ERROR_ACCESS_LOST: a mode or HDR switch, another
    app taking the output) is reopened once; a monitor that cannot be
    opened again is dead and noted."""

    def __init__(self, info: dd.OutputInfo, notes: list[str]):
        self.info = info
        self.name = info.device_name
        self._notes = notes
        self._dup: dd.DesktopDuplicator | None = None
        self.sdr_white = bc.SDR_REFERENCE_NITS
        self.dead = False
        self.last_format = ""  # the last frame's, for banner.log
        self._open()

    def _note(self, text: str) -> None:
        # Once: a game that comes back to this monitor gets a new reader
        if text not in self._notes:
            self._notes.append(text)

    def _open(self) -> None:
        try:
            self._dup = dd.DesktopDuplicator(self.info)
        except dd.DuplicationError as exc:
            self._note(f"{self.name}: {exc}")
            self._dup = None
            self.dead = True
            return
        # Read with the desktop: an HDR switch changes the white level too
        _hdr, self.sdr_white = bc.display_sdr_white(self.name)

    def grab(self) -> QImage | None:
        if self.dead or self._dup is None:
            return None
        try:
            frame = self._dup.grab(deadline_s=GRAB_DEADLINE_S)
        except dd.DuplicationError:
            self.close()
            self._open()
            if self.dead:
                return None
            try:
                frame = self._dup.grab(deadline_s=GRAB_DEADLINE_S)
            except dd.DuplicationError as exc:
                self._note(f"{self.name}: {exc}")
                self.close()
                self.dead = True
                return None
        if frame is None:
            return None
        self.last_format = frame.format_name
        return frame_to_image(frame, self.sdr_white)

    def close(self) -> None:
        if self._dup is not None:
            self._dup.close()
            self._dup = None


def screen_showing(monitor: tuple[int, int, int, int]):
    """The QScreen that shows *monitor*, a (left, top, right, bottom) in the
    desktop's physical pixels: the one whose rectangle holds its middle,
    None when none does. Qt keeps a screen's corner in physical pixels and
    divides only its size by the screen's scale, and names a screen after
    the monitor's model where it knows one, not always by its GDI name, so
    the rectangle is what there is to match on."""
    x, y = (monitor[0] + monitor[2]) // 2, (monitor[1] + monitor[3]) // 2
    for screen in QGuiApplication.screens():
        geometry, ratio = screen.geometry(), screen.devicePixelRatio()
        if (geometry.x() <= x < geometry.x() + geometry.width() * ratio
                and geometry.y() <= y < geometry.y() + geometry.height() * ratio):
            return screen
    return None


def _grabs(count: int) -> str:
    return f"{count} grab" if count == 1 else f"{count} grabs"


def read_area(game: gw.GameWindow) -> tuple[int, int, int, int] | None:
    """The rectangle on the screen that is read of *game*'s window
    (banner_capture.game_region, for a picture of its whole monitor), None
    when the top of the window is off its monitor."""
    left, top, right, bottom = game.monitor
    part = bc.game_region(game.client, game.monitor, right - left, bottom - top)
    if part is None:
        return None
    x, y, w, h, _centre = part
    return left + x, top + y, left + x + w, top + y + h


def stack_before(game: gw.GameWindow) -> gw.Stack | None:
    """What lies over the part of *game*'s window that is read, taken just
    before a grab (game_window.stack_over); None when nothing is read or
    the window is not on screen."""
    area = read_area(game)
    return gw.stack_over(game.hwnd, area) if area is not None else None


@dataclass
class _Grab:
    """One picture of the game's monitor to read: where it came from, its
    frame for banner.log, the picture, the game's window as it lay when the
    picture was taken, and what lay over it just before (stack_before)."""
    source: str
    frame: str
    image: QImage
    game: gw.GameWindow
    before: gw.Stack | None


def whose(x: int, y: int, game: gw.GameWindow) -> str:
    """Whose window is on top at the screen point (*x*, *y*): the game's
    (banner_capture.IN_GAME), ESO Log Tail's own (IN_OWN) or another
    program's (IN_OTHER)."""
    on_top = gw.window_at(x, y)
    if on_top is not None and on_top.hwnd == game.hwnd:
        return bc.IN_GAME
    return bc.IN_OWN if on_top is not None and on_top.pid == os.getpid() else bc.IN_OTHER


def covered_parts(stack: gw.Stack | None, band: tuple[int, int, int, int],
                  game: gw.GameWindow) -> list[tuple[int, int, int, int]]:
    """The parts of *band* (left, top, right, bottom on the screen) that lie
    under another window (issue #266): for each window above the game whose
    rectangle meets the band, the part the two share, unless the game's
    window is on top at every one of banner_capture.probe_points of that
    part, as under a see-through overlay."""
    parts = []
    for window in stack.above if stack is not None else ():
        part = (max(window.rect[0], band[0]), max(window.rect[1], band[1]),
                min(window.rect[2], band[2]), min(window.rect[3], band[3]))
        if part[0] >= part[2] or part[1] >= part[3]:
            continue
        if any(whose(x, y, game) != bc.IN_GAME for x, y in bc.probe_points(part)):
            parts.append(part)
    return parts


@dataclass
class _Candidate:
    """A verified grab: how complete (banner_capture.completeness), its
    region's PNG, the part of it to keep (x, y, w, h in the PNG's pixels),
    whether another window lay over part of the banner, and its record in
    _Worker.records."""
    rank: tuple[bool, int, int]
    path: str
    rect: tuple[int, int, int, int]
    cut: bool
    record: int


def _better(new: _Candidate, old: _Candidate) -> bool:
    """Whether a later verified grab is kept over an earlier one: a banner
    with nothing over it before one that was cut, else the more complete
    (banner_capture.more_complete)."""
    if new.cut != old.cut:
        return not new.cut
    return bc.more_complete(new.rank, old.rank)


class _Worker(QThread):
    """The burst's thread: see the module."""

    verified = Signal(str, object, bool)      # the grab kept: path, the part of it to save, whether it was cut
    rejected = Signal(str)                    # path: nothing of the run on it, or not in the game's window
    failed = Signal(str)                      # the recognition is unavailable or died
    exhausted = Signal()                      # the time ran out, nothing verified
    fallback_needed = Signal()                # the game's monitor does not duplicate: grab it through Qt

    def __init__(self, target: bc.BannerTarget, temp: Path, seconds: float, parent=None):
        super().__init__(parent)
        self._target = target
        self._temp = temp
        self._seconds = seconds
        self.notes: list[str] = []
        self.records: list[bc.GrabRecord] = []  # every grab read, for banner.log
        self.kept: int | None = None            # the record of the grab kept
        self.grabs = 0
        # The game's window as this second's look found it, None while it is
        # not on screen, and whether its monitor is grabbed through Qt: the
        # UI thread reads both for the Qt grabs
        self.game: gw.GameWindow | None = None
        self.through_qt = False
        self.seen: gw.GameWindow | None = None  # the window as last found, for banner.log
        self._taken = 0                         # the window the first look took, asked for again all burst long
        self.looks = 0                          # the rounds that looked for it
        self.found_at_s = 0.0                   # when it was first found, after END_TRIAL's own time
        self.elsewhere = 0                      # grabs whose matching line was read in another window
        self.unsteady = 0                       # grabs whose matching line was read while the windows changed
        self._grabs: queue.Queue[_Grab] = queue.Queue()
        self._stop = threading.Event()
        self._session: bc.OcrSession | None = None

    def submit_grab(self, grab: _Grab) -> None:
        """A picture of the game's screen grabbed on the UI thread (the Qt
        fallback)."""
        self._grabs.put(grab)

    def note(self, text: str) -> None:
        """A reason for the status-bar line, once however often it recurs."""
        if text not in self.notes:
            self.notes.append(text)

    def stop(self) -> None:
        self._stop.set()

    def kill(self) -> None:
        """For a recognition read that hangs: end its process, so run()
        returns; then wait() the thread again."""
        self._stop.set()
        session = self._session
        if session is not None:
            session.kill()

    def run(self) -> None:
        try:
            self._session = bc.OcrSession()
        except bc.OcrError as exc:
            self.failed.emit(str(exc))
            return
        source: _Source | None = None  # the reader of the game's monitor
        monitor = ""                   # the monitor the reader, or the Qt grab, was chosen for
        deadline = time.monotonic() + self._seconds
        best: _Candidate | None = None
        follow_ups = 0
        try:
            n = 0
            while not self._stop.is_set():
                started = time.monotonic()
                at_s = time.time() - self._target.ended_epoch
                game = self._look(at_s)
                grabs: list[_Grab] = []
                if game is not None:
                    if game.monitor_name != monitor:
                        # First found, or moved to another monitor since
                        if source is not None:
                            source.close()
                        monitor = game.monitor_name
                        source = self._open_source(game)
                        self._grab_through_qt(source is None)
                    if source is not None:
                        before = stack_before(game)
                        image = source.grab()
                        if image is not None:
                            grabs.append(_Grab(source.name, f"{source.last_format} {image.width()}x{image.height()}",
                                               image, game, before))
                        if source.dead:
                            source = None
                            self._grab_through_qt(True)
                while True:
                    try:
                        grab = self._grabs.get_nowait()
                    except queue.Empty:
                        break
                    if self.through_qt:
                        grabs.append(grab)
                for i, grab in enumerate(grabs):
                    if self._stop.is_set():
                        return
                    over, found = self._read(n, i, at_s, grab)
                    if over:
                        return
                    if found is not None and (best is None or _better(found, best)):
                        best = found
                n += 1
                self.grabs = n
                if best is not None:
                    if follow_ups >= bc.FOLLOW_UP_GRABS:
                        break
                    follow_ups += 1
                elif time.monotonic() >= deadline:
                    break
                remaining = started + bc.BURST_INTERVAL_MS / 1000 - time.monotonic()
                if remaining > 0 and self._stop.wait(remaining):
                    return
            if self._stop.is_set():
                return
            if best is not None:
                self.kept = best.record
                self.verified.emit(best.path, best.rect, best.cut)
            else:
                if self.elsewhere:
                    self.note(f"the run's score or time was read in another window in {_grabs(self.elsewhere)}")
                if self.unsteady:
                    self.note("the run's score or time was read while the windows over the game were changing in"
                              f" {_grabs(self.unsteady)}")
                self.exhausted.emit()
        finally:
            if source is not None:
                source.close()
            if self._session is not None:
                self._session.close()
                self._session = None

    def _look(self, at_s: float) -> gw.GameWindow | None:
        """Look for the game's window, every round: it can be minimised and
        come back, be moved or resized, or change monitor during the burst.
        The window the first look took is asked for every time, so with two
        clients running the burst reads the other one only while the first
        is not on screen, and goes back to the first when it is."""
        self.looks += 1
        try:
            game = gw.find_game_window(prefer=self._taken)
        except (OSError, AttributeError) as exc:  # a user32 or kernel32 entry point missing, or failing
            self.note(f"the window lookup failed ({exc})")
            game = None
        if game is not None:
            if self.seen is None:
                self.found_at_s = at_s
                self._taken = game.hwnd
            self.seen = game
        self.game = game
        return game

    def window_line(self) -> str:
        """banner.log's line on the game's window, as it was last found; ''
        for a burst that never looked (no recognition)."""
        if self.seen is not None:
            return f"Game window: {self.seen.describe()}; found at {self.found_at_s:+.1f} s"
        return f"Game window: none found in {self.looks} looks" if self.looks else ""

    def _open_source(self, game: gw.GameWindow) -> _Source | None:
        """The Desktop Duplication reader of the game's monitor, None when
        it cannot be duplicated (the Qt grab then)."""
        try:
            outputs = dd.list_outputs()
        except (OSError, AttributeError, RuntimeError) as exc:  # the DXGI entry points missing, or failing
            self.note(f"desktop duplication unavailable ({exc})")
            return None
        for info in outputs:
            if info.device_name == game.monitor_name:
                source = _Source(info, self.notes)
                return None if source.dead else source
        self.note(f"{game.monitor_name} is not an output desktop duplication lists")
        return None

    def _grab_through_qt(self, wanted: bool) -> None:
        """Have the UI thread grab the game's screen through Qt, or stop."""
        self.through_qt = wanted
        if wanted:
            self.note("grabbing through Qt")
            self.fallback_needed.emit()

    def _read(self, n: int, i: int, at_s: float, grab: _Grab) -> tuple[bool, _Candidate | None]:
        """The game's part of one grab written, read, verified and recorded:
        (whether the burst is over, the recognition having died; the grab
        when it verified)."""
        game, image = grab.game, grab.image
        left, top, right, bottom = game.monitor
        if (image.width(), image.height()) != (right - left, bottom - top):
            self.note("a grab was not the size of the game's monitor")
            return False, None
        part = bc.game_region(game.client, game.monitor, image.width(), image.height())
        if part is None:
            self.note("the top of the game's window is off its monitor")
            return False, None
        x, y, w, h, centre = part
        path = self._temp / f"grab-{n:02d}-{i}.png"
        if not image.copy(x, y, w, h).save(str(path), "PNG"):
            return False, None
        try:
            lines = self._session.read(str(path))
        except bc.OcrError as exc:
            if not self._stop.is_set():
                self.failed.emit(str(exc))
            self._stop.set()
            return True, None
        area = (left + x, top + y, left + x + w, top + y + h)  # the part on the screen
        after: list[gw.Stack | None] = []  # what lies over the game now, asked for with the first line asked about
        wheres: dict[int, str] = {}        # whose window each line asked about was read in, by its index
        asked: list[str] = []              # the same for the matching lines, in the order asked

        def steady() -> gw.Stack | None:
            # What lies over the game now, if it is what lay over it before the grab: otherwise
            # the grab may show another arrangement than the one that can be asked about
            if not after:
                after.append(gw.stack_over(game.hwnd, area))
            stack = after[0]
            return stack if stack is not None and stack == grab.before and stack.client == game.client else None

        def middle(index: int) -> tuple[int, int]:
            line = lines[index]
            return area[0] + line.x + line.w // 2, area[1] + line.y + line.h // 2

        def where(index: int) -> str:
            if index not in wheres:
                wheres[index] = bc.IN_FLUX if steady() is None else whose(*middle(index), game)
            return wheres[index]

        def logged(index: int) -> str:
            # For banner.log, whose rule is stricter (issue #268): the line's two ends are asked
            # about too, since the recognition can join one row's text across a window's edge
            if steady() is None:
                return bc.IN_FLUX
            ends = [whose(area[0] + x, area[1] + y, game) for x, y in bc.line_ends(lines[index])]
            return bc.read_in([where(index), *ends])

        index_of = {id(line): index for index, line in enumerate(lines)}

        def owner(line: bc.OcrLine) -> str:
            asked.append(where(index_of[id(line)]))
            return asked[-1]

        found, elsewhere = bc.verify_on_screen(lines, self._target, owner)
        # banner.log keeps a line's text by whose window it was read in, so
        # every line with a digit is asked about
        record = bc.GrabRecord(at_s, grab.source, grab.frame, lines, found[1] if found else None, elsewhere,
                               [logged(index) if bc.has_digit(line.text) else "" for index, line in enumerate(lines)])
        self.records.append(record)
        if found is None:
            if elsewhere:  # as banner.log words it: by the first matching line
                if asked[0] == bc.IN_FLUX:
                    self.unsteady += 1
                else:
                    self.elsewhere += 1
            self.rejected.emit(str(path))
            return False, None
        # The banner: of the lines around the stats line, those read in the
        # game's window; then its band, cut clear of the windows over it (#266)
        stats_line = found[0]
        own = [index for index in bc.banner_lines(lines, stats_line)
               if index == stats_line or where(index) == bc.IN_GAME]
        banner, stats = [lines[index] for index in own], own.index(stats_line)
        band_x, band_y, band_w, band_h = bc.crop_rect(banner, stats, w, h, centre_x=centre)
        band = (area[0] + band_x, area[1] + band_y, area[0] + band_x + band_w, area[1] + band_y + band_h)
        covers = covered_parts(steady(), band, game)
        clear = bc.clear_part(band, covers, middle(stats_line))
        # A window over the title alone: the band, made without the title, does not reach it
        titles = bc.title_lines(lines, stats_line)
        record.cut = clear != band or (bool(titles) and not any(index in own for index in titles))
        rect = (clear[0] - area[0], clear[1] - area[1], clear[2] - clear[0], clear[3] - clear[1])
        return False, _Candidate(bc.completeness(banner, stats, self._target), str(path), rect, record.cut,
                                 len(self.records) - 1)


class BannerBurst(QObject):
    """See the module. finished carries the saved file (a Path) or None, and
    a line for the status bar. *entry* is the fight the banner belongs to,
    set by the window when the fight is delivered (it comes after the
    result). *log_path* is banner.log's, None for no log."""

    finished = Signal(object, str)

    def __init__(self, target: bc.BannerTarget, folder: Path, parent=None, log_path: Path | None = None):
        super().__init__(parent)
        self.target = target
        self.folder = Path(folder)
        self.entry = None
        self.rejected = 0
        self._log_path = Path(log_path) if log_path is not None else None
        self._logged = False
        self._temp: Path | None = None
        self._worker: _Worker | None = None
        self._acted = 0.0
        self._seconds = float(bc.BURST_MIN_SECONDS)
        self._done = False
        self._timer = QTimer(self)  # the Qt fallback's grabs, on the UI thread
        self._timer.setInterval(bc.BURST_INTERVAL_MS)
        self._timer.timeout.connect(self._qt_tick)

    @property
    def notes(self) -> list[str]:
        return list(self._worker.notes) if self._worker is not None else []

    def start(self) -> None:
        self._temp = Path(tempfile.mkdtemp(prefix="esolog-banner-"))
        self._acted = time.time()
        self._seconds = bc.burst_seconds(self.target.ended_epoch, self._acted)
        worker = _Worker(self.target, self._temp, self._seconds, self)
        worker.verified.connect(self._on_verified)
        worker.rejected.connect(self._on_rejected)
        worker.failed.connect(self._on_failed)
        worker.exhausted.connect(self._on_exhausted)
        worker.fallback_needed.connect(self._start_qt_fallback)
        self._worker = worker
        worker.start()

    def cancel(self) -> None:
        """Stop now (the window is closing); no report. A recognition read
        that hangs is ended by killing its process, so the thread is never
        destroyed running."""
        self._done = True
        self._timer.stop()
        worker = self._worker
        if worker is not None:
            worker.stop()
            if not worker.wait(3000):
                worker.kill()
                worker.wait(10000)
            self._write_log("Score banner: cancelled, the window closed")
            self._worker = None
        self._cleanup()

    @Slot()
    def _start_qt_fallback(self) -> None:
        """Grab the game's screen through Qt, once a second: the thread
        asked, its monitor does not duplicate."""
        if self._done:
            return
        self._timer.start()
        self._qt_tick()

    @Slot()
    def _qt_tick(self) -> None:
        # Until the thread reports, or reads the game's monitor itself
        # again: it keeps the burst's time and its follow-up grabs
        worker = self._worker
        if self._done or worker is None or not worker.through_qt:
            self._timer.stop()
            return
        game = worker.game  # as the thread's look of this second found it
        if game is None:
            return
        screen = screen_showing(game.monitor)
        if screen is None:
            worker.note(f"Qt shows no screen where the game's monitor is {game.monitor}")
            return
        before = stack_before(game)
        pixmap = screen.grabWindow(0)
        if not pixmap.isNull():
            image = pixmap.toImage()
            worker.submit_grab(_Grab(f"Qt {screen.name()}", f"qt {image.width()}x{image.height()}", image,
                                     game, before))

    @Slot(str, object, bool)
    def _on_verified(self, path: str, rect, cut: bool) -> None:
        if self._done:
            return
        image = QImage(path)
        if image.isNull():
            self._finish(None, "Score banner: the verified grab could not be read back")
            return
        banner = image.copy(*rect)
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._finish(None, f"Score banner: cannot make {self.folder} ({exc})")
            return
        out = self.folder / self.target.file_name
        if not banner.save(str(out), "PNG"):
            self._finish(None, f"Score banner: could not write {out.name}")
            return
        self._finish(out, f"Score banner saved: {out.name}"
                          + (" (cut: another window covered part of it)" if cut else ""))

    @Slot(str)
    def _on_rejected(self, path: str) -> None:
        self.rejected += 1

    @Slot()
    def _on_exhausted(self) -> None:
        worker = self._worker
        if worker is not None and worker.seen is None:
            self._finish(None, "Score banner: the game's window was not found on screen; nothing kept")
            return
        self._finish(None, f"Score banner: the score was not seen in the game's window in {self.rejected} grabs;"
                           " nothing kept")

    @Slot(str)
    def _on_failed(self, message: str) -> None:
        self._finish(None, f"Score banner: {message}")

    def _finish(self, path: Path | None, message: str) -> None:
        if self._done:
            return
        self._done = True
        self._timer.stop()
        notes = self.notes
        if path is None and notes:
            message = f"{message} ({'; '.join(notes)})"
        self._write_log(message, saved=path is not None)
        self.finished.emit(path, message)
        self._end_worker()

    def _write_log(self, outcome: str, saved: bool = False) -> None:
        """This burst's block in banner.log, once. The thread has stopped
        adding records: it reports, or is stopped, after its last read."""
        if self._log_path is None or self._logged:
            return
        self._logged = True
        worker = self._worker
        records = list(worker.records) if worker is not None else []
        kept = worker.kept if worker is not None and saved else None
        window = worker.window_line() if worker is not None else ""
        block = bc.burst_log_text(self.target, self._acted, self._seconds, outcome, records, kept, window)
        bc.append_burst_log(self._log_path, block)

    def _end_worker(self) -> None:
        """Let the thread end, then drop the temporary grabs and this
        object. The finished signal is connected before the running check,
        so a thread ending in between is not missed."""
        worker = self._worker
        if worker is None:
            self._on_worker_finished()
            return
        worker.stop()
        worker.finished.connect(self._on_worker_finished)
        if worker.isFinished():
            self._on_worker_finished()

    @Slot()
    def _on_worker_finished(self) -> None:
        if self._temp is None and self._worker is None:
            return  # already done
        self._worker = None
        self._cleanup()
        self.deleteLater()

    def _cleanup(self) -> None:
        if self._temp is not None:
            shutil.rmtree(self._temp, ignore_errors=True)
            self._temp = None
