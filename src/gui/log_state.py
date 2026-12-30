"""
Whether the game is writing its log, in words (issue #635).

A raid lead whose encounter logging is off loses the evening: no fights, no
split log, nothing to upload. The game's last line says it, END_LOG, and up
to 0.87.0 the window did not pass it on: the status bar stayed green for two
minutes and then gave an age to judge, and the page before the first fight
said it was monitoring the log.

After an END_LOG the game writes nothing until the next BEGIN_LOG, so while
END_LOG is the log's newest line, logging is off: switched off, or the game
closed or is between two sessions. That is certain, and said as a fact.

It is said once the END_LOG is OFF_SECONDS old. In the maintainer's raw logs
(335 sessions, September 2025 to December 2026) every session ended in an
END_LOG, and of the 229 that another followed in the same file, 4 were
followed within 4 seconds, the next after 14, and half after more than 19
minutes. So 10 seconds keeps the bar still through a quick off and on, and
what it says of a longer pause is true: a player at the character list is
not logging. Whether an addon turns logging off and on at a loading screen is
not known: these logs show none that took longer than those 4.

The other way round nothing is certain: a game that crashed wrote no
END_LOG, and a player who stands about with logging on leaves the log as
still as one that is off. In 245 of those sessions a log fell silent for
more than 5 minutes 7 times and for 15.1 at the longest. So after
QUIET_SECONDS, twice that, a log that just stopped is told as what is seen,
"Nothing new for 34m", and the page before the first fight asks whether
logging is on. It does not say to type /encounterlog there without a word
of warning: the same command turns logging off when it is on.

The bar and the page before the first fight are all that say it. An addon
that logs only chosen content (Easy Stalking) turns logging off many times
an evening, on purpose, and a strip or a notification would then have to be
closed each time.
"""

from dataclasses import dataclass
from datetime import datetime

from gui.fight_render import age_text
from recent_activity import format_when

# A log is live up to the first, and has gone quiet from the second on
LIVE_SECONDS = 2 * 60
QUIET_SECONDS = 30 * 60
# How long END_LOG has been the newest line before the bar says so (see the module)
OFF_SECONDS = 10

LIVE, IDLE, QUIET, OFF, EMPTY = "live", "idle", "quiet", "off", "empty"


@dataclass(frozen=True)
class LogState:
    """What is known of the log now: *kind* (LIVE, IDLE, QUIET, OFF or, for a
    log without a line in it, EMPTY), the time of its newest entry, whether that is the file's time and not the
    entry's own, and its age in seconds."""
    kind: str
    latest: datetime
    approximate: bool
    age: float


def _seconds_between(earlier: datetime, now: datetime) -> float:
    """Counted in UTC: by the clock on the wall, an hour is gone or there
    twice when summer time begins or ends, and the bar would call a log live
    that stopped 45 minutes ago. By the wall for a date the system cannot
    count, such as 1 January 1970 on Windows, which a damaged line can give."""
    try:
        return now.timestamp() - earlier.timestamp()
    except (OSError, OverflowError, ValueError):
        return (now - earlier).total_seconds()


def log_state(status, now: datetime) -> LogState | None:
    """The state of the log behind *status* (engine_events.LogStatus), None
    with no log or nothing known of it."""
    if status is None or status.latest_entry_time is None:
        return None
    age = _seconds_between(status.latest_entry_time, now)
    if status.source == "approximate" and status.size_bytes == 0:
        kind = EMPTY
    elif status.ended and age >= OFF_SECONDS:
        kind = OFF
    elif age < LIVE_SECONDS:
        # An END_LOG this young is not called live: it may be the end
        kind = IDLE if status.ended else LIVE
    else:
        kind = IDLE if age < QUIET_SECONDS else QUIET
    return LogState(kind, status.latest_entry_time, status.source == "approximate", age)


def _moment(state: LogState, now: datetime, seconds: bool) -> str:
    """'21:14:03', or '18 Dec 2026, 21:14' for another day; '~' before a
    time that is the file's."""
    if state.latest.date() == now.date():
        text = state.latest.strftime("%H:%M:%S" if seconds else "%H:%M")
    else:
        text = format_when(state.latest)
    return f"~{text}" if state.approximate else text


def bar_text(state: LogState, now: datetime) -> str:
    """The status bar's text. The states differ in their words, not by
    their colour alone: on the light theme the green and the amber are close
    for the two common kinds of colour blindness."""
    if state.kind == OFF:
        return f"Logging is off in the game since {_moment(state, now, seconds=False)}"
    if state.kind == EMPTY:
        return "Encounter.log is empty"
    last = f"last entry {_moment(state, now, seconds=True)}"
    if state.kind == QUIET:
        return f"Nothing new for {age_text(state.age)} · {last}"
    if state.kind == LIVE:
        return f"Logging · {last} ({age_text(state.age)} ago)"
    return f"L{last[1:]} ({age_text(state.age)} ago)"


def page_line(state: LogState | None) -> str:
    """The first line of the page before the first fight while the log is
    not being written; '' while it is, or may be."""
    if state is None:
        return ""
    if state.kind == OFF:
        return (f"Encounter logging is off in the game: the log ends at "
                f"{'~' if state.approximate else ''}{format_when(state.latest)}.")
    if state.kind == EMPTY and state.age >= QUIET_SECONDS:
        return "Encounter.log is empty. Is logging on in the game?"
    if state.kind == QUIET:
        # Since when, and not for how long: the page stays as it is while
        # it is read
        return (f"Nothing new in Encounter.log since "
                f"{'~' if state.approximate else ''}{format_when(state.latest)}. "
                f"Is logging on in the game?")
    return ""
