"""
The update poller: when the app asks GitHub for a newer release, and on
which thread.

Design: the check runs 3 s after the window is built and then every
``update.check_interval_min`` minutes (default 15), for as long as the
Settings box is ticked, so an app that runs through a raid night learns of
a release published after it started. Issue #56 (2026-10-26) asked for
this in place of the one check at startup and the pop-up it opened.

Each check is a conditional request: the ETag GitHub returned with the last
full reply goes back as If-None-Match, and an unchanged release is answered
304 with no body, which GitHub does not count against its limit of 60
unsigned requests an hour per address (update_check has the figures). A
rate-limit reply names a reset time, and no check runs until then.

The network call and the installer download run on a daemon Python thread,
not on the engine thread as they did until 0.14.2: there a wedged network
stalled fight updates for the 10-second timeout, and a download for its
whole length; once per run that was bearable, every 15 minutes it is not.
The thread calls update_check functions only, creates no Qt object and
holds no widget, and hands its result back through a signal carrying plain
data, which Qt queues to this object's thread, the UI thread (see
engine_worker.py and the 0.6.x settings crash for why a Qt object must
never be freed off the UI thread). One check or download runs at a time, and
a tick during one is skipped; only while a download that was given up
(below) is ending do the checks go on beside it. A check's result that
arrives after stop() is dropped (the generation counter), so a closing
window never hears from a late thread.

A download takes the whole offer, not an address and a name, so it cannot
be started without the size and the checksum GitHub gave for the file.
update_ready is sent only for a file that matched them, since the window
runs what it names. For any other it sends update_failed, and the app stays
open on its old version (issue #387; update_check has the reasons).

A download has a record of its own (_Download), apart from the checks'
generation, and ends in one of two ways: its thread reports, or the user
takes back what it was for and give_up_download() marks it. Skipping the
version, turning the checks off and changing the channel take it back; a
Settings save that only restarts the checks does not. A download given up
hides its bar at once, stops at its next 256 KB and deletes its file, and
its report starts nothing. The record stays until that report, and no other
download starts before it, because both would write the same path. At 1 MB/s
that is a quarter of a second, at 4 KB/s a minute: the 10-second timeout is
for each read from the socket, not for the 256 KB. When the app itself
closes, the process can end before the thread does, and the part file then
stays in the temp folder, where the next download of that version writes
over it. Up to 0.58.0 start() and stop() forgot the thread instead, and
skipping told the poller nothing (issue #389): a version skipped while it
downloaded was installed all the same and the app closed, the bar stayed on
screen, and a second download could write over the first.

start() clears the ETag so its first request is a full one: Settings saved
with the check on also clears the skipped versions, and a 304 would otherwise
hide a release that was skipped and is wanted again. A skip needs the same,
and more (skips_changed(), issue #398). A check under way was asked before
the skip and can come back with the very version, so what it found is
dropped. It still counts as the one check running until it reports, and a
rate limit it was told of still holds. The next check must see the whole
list, or a 304 says that nothing has changed and the release below the
skipped one waits for a restart. That check comes a whole interval after the
skip, also when one was due the next second: the button just sent away does
not come back at once with another version.

Each check reads the channel from the config (``update.channel``, issue
#134). The two channels ask different endpoints, and the channel changes
only through a Settings save, which calls start(): that clears the ETag, so
no validator is ever sent to the other endpoint. start() also withdraws an
offer the previous channel made at once, rather than when (or if) the
first check on the new channel succeeds: someone who leaves Beta while
offline or rate limited must not be left one click from the beta they
opted out of.

state() says all this at any moment, for About (issue #450), and
state_changed that it is worth asking again. Up to 0.64.1 an update button
that was not there could mean that nothing was newer, that the checks
failed (said nowhere), that they were off, or that the version had been
skipped. What the last good check found and when it was are kept through a
failure and through stop(), and shown only for the channel they are about.
An unchanged reply (304) is a good check: it says that the last full one
still holds.

check_now() is About's button. It works with the automatic checks off,
since a press asks for one check, and starts no schedule. A check under way
answers it. When a skip has that check's result dropped, another follows at
once, whether the press came before the skip or after it: About waits for an
answer. It sends the ETag, as the schedule does, so pressing it
again and again costs GitHub's limit nothing while nothing has changed, and
it keeps to a limit's wait, which a request would only lengthen. (It did
neither before it had a button.) stop() drops the ETag: it withdraws the
offer, and an unchanged reply brings none back.
"""

import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QTimer, Signal, Slot

import update_check

FIRST_CHECK_MS = 3000
DEFAULT_INTERVAL_MIN = 15
# A QTimer's milliseconds are 32 bits, and more raises: 24 days and 20 hours
LONGEST_INTERVAL_MIN = (2 ** 31 - 1) // 60_000
MAX_WAIT_S = 3600


@dataclass(frozen=True)
class UpdateState:
    """What the app knows about updates at one moment."""
    channel: str                        # the one checks are made on
    automatic: bool                     # the schedule is running
    checking: bool = False
    failed: bool = False                # the last check gave no answer
    limited_until: float | None = None  # GitHub takes no request before this (epoch s)
    checked_at: float | None = None     # the last check that got an answer (epoch s)
    found: object = None                # the update_check.UpdateInfo it named, or None
    skipped: bool = False               # ... which the user asked not to be shown
    downloading: str | None = None      # the version being downloaded
    busy: bool = False                  # download() would refuse


class _Download:
    """One download, from the click until its thread has reported."""

    def __init__(self, info, channel):
        self.info = info
        self.channel = channel  # leaving it ends the download
        self.path = Path(tempfile.gettempdir()) / info.installer_name
        self.label = f"Downloading {info.installer_name}"
        self.given_up = threading.Event()   # set on the UI thread, read on both


class _GivenUp(Exception):
    """Raised between two chunks to end a download that was given up."""


class UpdatePoller(QObject):
    """Checks GitHub on a schedule and downloads the installer on request;
    lives on the UI thread, works on daemon threads."""

    update_available = Signal(object)   # update_check.UpdateInfo
    update_gone = Signal()              # the offer no longer stands
    download_progress = Signal(str, int, int)  # label, done, total (as parse_progress)
    update_ready = Signal(str)          # downloaded and checked installer path
    update_failed = Signal(str)         # reason, for the status bar
    checked = Signal(str)               # the outcome of each check, for diagnostics
    state_changed = Signal()            # state() has something new to say

    # Thread -> UI thread hand-offs: queued, the payload plain data
    _checked = Signal(object)
    _progressed = Signal(object)
    _downloaded = Signal(object)

    def __init__(self, config, current_version: str, parent=None):
        super().__init__(parent)
        self.config = config
        self.current_version = current_version
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._first = QTimer(self)
        self._first.setSingleShot(True)
        self._first.timeout.connect(self._tick)
        self._etag = None
        self._offered = None      # the version on offer, or None
        self._offered_channel = None  # the channel that made the offer
        self._checking = False    # a check's thread is running
        self._outdated = False    # ... and was asked before the last skip
        self._asked = False       # ... and the user waits for its answer
        self._failed_channel = None   # where the last check gave no answer, or None
        self._checked_at = None   # when the last good one did
        self._found = None        # the newer release it named, offered or skipped
        self._found_channel = None    # the channel both are about
        self._download = None     # the _Download whose thread has not reported, or None
        self._wait_until = 0.0    # no check before this time (rate limit)
        self._generation = 0      # bumped by start() and stop(); late checks are dropped
        self._running = False
        self.last_outcome = ""
        self._checked.connect(self._on_checked, Qt.QueuedConnection)
        self._progressed.connect(self._on_progressed, Qt.QueuedConnection)
        self._downloaded.connect(self._on_downloaded, Qt.QueuedConnection)

    # ---- the schedule ----

    def interval_ms(self) -> int:
        try:
            minutes = int(self.config.get("update.check_interval_min",
                                          DEFAULT_INTERVAL_MIN))
        except (TypeError, ValueError, OverflowError):
            minutes = DEFAULT_INTERVAL_MIN
        return min(max(1, minutes), LONGEST_INTERVAL_MIN) * 60 * 1000

    def start(self) -> None:
        """Begin, or begin again: a full check shortly, then one every interval."""
        self._generation += 1
        self._running = True
        self._checking = self._asked = False
        self._failed_channel = None
        self._etag = None
        self._wait_until = 0.0
        if self._download is not None and self._download.channel != self._channel():
            # Also one that was never on offer: started from About, with the
            # checks off or of a version skipped
            self.give_up_download()
        if (self._offered is not None
                and self._offered_channel != self._channel()):
            self._offered = None
            self.update_gone.emit()
        self._timer.start(self.interval_ms())
        self._first.start(FIRST_CHECK_MS)
        self.state_changed.emit()

    def _channel(self) -> str:
        return update_check.normalize_channel(self.config.get("update.channel"))

    def stop(self) -> None:
        """End the schedule, and any download; a check still running is
        ignored when it reports."""
        self._running = False
        self._generation += 1
        self._checking = self._asked = False
        self._etag = None
        self._first.stop()
        self._timer.stop()
        self._offered = None
        self.give_up_download()
        self.state_changed.emit()

    def is_running(self) -> bool:
        return self._running

    def skips_changed(self) -> None:
        """A version was skipped: drop what a check under way finds, chosen
        without that, and have the next one, a whole interval from now, ask
        for everything."""
        self._outdated = True
        self._etag = None
        if self._running:
            self._first.stop()
            self._timer.start(self.interval_ms())
        self.state_changed.emit()

    def state(self) -> UpdateState:
        """What is known now (see the module's docstring)."""
        channel = self._channel()
        known = self._found_channel == channel
        found = self._found if known else None
        skipped = found is not None and (
            update_check.parse_version(found.version)
            in update_check.parse_versions(self.config.get("update.skip_version")))
        return UpdateState(
            channel=channel, automatic=self._running, checking=self._checking,
            failed=self._failed_channel == channel,
            limited_until=self._wait_until if time.time() < self._wait_until else None,
            checked_at=self._checked_at if known else None, found=found, skipped=skipped,
            downloading=self._download.info.version if self._downloading() else None,
            busy=self._checking or self._download is not None)

    def check_now(self) -> None:
        """A check at once, for the user who asked, also with the automatic
        ones off; none while GitHub's limit holds or a download runs."""
        if not self._checking:
            self._check()
        self._asked = self._checking

    @Slot()
    def _tick(self):
        if self._running and not self._checking:
            self._check()

    def _check(self) -> None:
        """Start a check, unless a download or a rate limit forbids it."""
        if self._downloading() or time.time() < self._wait_until:
            return
        self._checking = True
        self._outdated = False
        args = (self._generation, self.current_version,
                self.config.get("update.skip_version"), self._etag, self._channel())
        threading.Thread(target=self._run_check, args=args,
                         name="esolog-update-check", daemon=True).start()
        self.state_changed.emit()

    def _run_check(self, generation, version, skip, etag, channel):
        # The worker thread: update_check only, plain data out
        try:
            result = update_check.check_for_update(version, skip, etag, channel=channel)
        except Exception as exc:  # a thread must never die noisily
            result = update_check.CheckResult(error=str(exc))
        try:
            self._checked.emit((generation, channel, result))
        except RuntimeError:
            pass  # the poller is gone

    @Slot(object)
    def _on_checked(self, payload):
        generation, channel, result = payload
        if generation != self._generation:
            return
        self._checking = False
        if result.retry_at:
            self._wait_until = min(result.retry_at, time.time() + MAX_WAIT_S)
        if self._outdated:
            if self._asked:
                self._check()
                self._asked = self._checking
            self.state_changed.emit()
            return
        self._asked = False
        self._failed_channel = channel if result.error else None
        if not result.error:
            self._checked_at = time.time()
            if not result.not_modified:
                self._found = result.info or result.skipped
                self._found_channel = channel
        self._announce(channel, result)
        self.state_changed.emit()

    def _announce(self, channel, result) -> None:
        """The outcome of a check to the toolbar's button and the log."""
        if result.error:
            self._report(f"update check failed: {result.error}")
            return
        if result.not_modified:
            self._report("update check: not modified")
            return
        if result.etag:
            self._etag = result.etag
        info = result.info
        if info is not None:
            self._offered = info.version
            self._offered_channel = channel
            self._report(f"update check: {info.version} available")
            self.update_available.emit(info)
            return
        self._report("update check: up to date")
        if self._offered is not None:
            self._offered = None
            self.update_gone.emit()

    def _report(self, outcome: str) -> None:
        self.last_outcome = outcome
        self.checked.emit(outcome)

    # ---- the download ----

    def _downloading(self) -> bool:
        """A download is running and still wanted."""
        return self._download is not None and not self._download.given_up.is_set()

    def download(self, info) -> bool:
        """Fetch the installer of *info* (the update_check.UpdateInfo on
        offer) to the temp folder on a thread, and check it there; False
        while a check or a download, one given up included, is still
        running."""
        if self._checking or self._download is not None:
            return False
        self._download = job = _Download(info, self._channel())
        self.download_progress.emit(job.label, 0, 0)
        threading.Thread(target=self._run_download, args=(job,),
                         name="esolog-update-download", daemon=True).start()
        self.state_changed.emit()
        return True

    def give_up_download(self) -> None:
        """The user took back the update being downloaded: hide the bar now,
        and have the thread stop and delete what it has. Nothing to do when
        no download is running, as when the window closes for an installer it
        has just started."""
        if self._downloading():
            self._download.given_up.set()
            self.download_progress.emit(self._download.label, 1, 1)  # hides the bar
            self.state_changed.emit()

    def _run_download(self, job):
        def progress(done, total):
            if job.given_up.is_set():
                # download_file deletes the part file and reports a failure,
                # as for any error on the way
                raise _GivenUp
            try:
                self._progressed.emit((job, done, total or 0))
            except RuntimeError:
                pass

        info = job.info
        try:
            error = update_check.download_file(
                info.installer_url, job.path, progress=progress,
                size=info.installer_size, sha256=info.installer_sha256)
        except Exception:
            error = update_check.DOWNLOAD_FAILED
        try:
            self._downloaded.emit((job, error))
        except RuntimeError:
            pass

    @Slot(object)
    def _on_progressed(self, payload):
        job, done, total = payload
        if not job.given_up.is_set():
            self.download_progress.emit(job.label, done, total)

    @Slot(object)
    def _on_downloaded(self, payload):
        job, error = payload
        # First: update_ready closes the window, which calls stop(), and
        # the file is the installer's from then on
        self._download = None
        self.state_changed.emit()
        if job.given_up.is_set():
            # Given up after the last chunk: the whole file is still there
            try:
                job.path.unlink(missing_ok=True)
            except OSError:
                pass
            return
        self.download_progress.emit(job.label, 1, 1)  # hides the bar
        if error is None:
            self.update_ready.emit(str(job.path))
        elif error == update_check.DOWNLOAD_DAMAGED:
            self.update_failed.emit("download was damaged and was not installed; "
                                    "try again or download from the releases page")
        else:
            self.update_failed.emit("download failed; try again later or "
                                    "download from the releases page")
