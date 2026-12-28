"""
The lines of a log the engine could not take (issue #490).

Design: one damaged line costs that line. The reliability review (#390, part
2) fed the engine 1,572,409 damaged lines and 311 of them raised. None of the
436 real logs held such a line, but a log cut by a full disk or a crash, or
edited by hand, can. Until then the exception left the loop that read the
lines: a review stopped with nothing listed, an app opened in mid-session
fell back to the roster alone and listed none of the session's fights, and a
live log lost the fight in hand, with a four-second status line to say so.

Two things were wrong, and each needs its own mend. In a run of 456,583
damaged lines, 35 of the 96 that raised were END_COMBAT lines with nothing
wrong in them: a figure too large for its field was kept as its own line came
and raised only as the fight was packed (fight_events, fight_casts,
damage_stats). Leaving out the line that raised would still have lost the
fight, so those places now take whatever a line can hold. Every loop that
reads a log also puts a guard round each line, for the faults not yet known:
the line is left out and counted here, and the rest of the log is read.

A guard can hide a real bug, so what it caught is always shown: the count,
and the first line's type with the exception and its place in the code. A
live log has it as a lasting warning, a review in its banner. The line itself
and the exception's text are not shown, as either can hold a player's name.

MemoryError is not a line's fault and goes on up, as before: the poll's own
warning tells of it.
"""

import traceback
from pathlib import PurePath

from eso_log_structures import EventType

_TYPES = frozenset(kind.value for kind in EventType)


def _place(problem: BaseException) -> str:
    """The exception's type and the innermost line of code it came from."""
    frames = traceback.extract_tb(problem.__traceback__)
    if not frames:
        return type(problem).__name__
    return f"{type(problem).__name__} at {PurePath(frames[-1].filename).name}:{frames[-1].lineno}"


def _kind(line: str) -> str:
    """What *line* is, never one of its fields that could be a name."""
    event = line.split(",", 2)[1] if "," in line else ""
    return f"line {event}" if event in _TYPES else "line of no known type"


class UnreadLines:
    """How many lines raised, and what the first of them raised."""

    def __init__(self):
        self.clear()

    def clear(self) -> None:
        self.count = 0
        self.first = ""

    def note(self, problem: Exception, line: str | None) -> None:
        """*line* raised *problem* and is left out; None for the work done
        at the log's end. Raises a MemoryError again."""
        if isinstance(problem, MemoryError):
            raise problem
        self.count += 1
        if not self.first:
            what = "the end of the log" if line is None else _kind(line)
            self.first = f"{what}, {_place(problem)}"

    def message(self) -> str | None:
        """What to show, None when every line was read."""
        if not self.count:
            return None
        lines = "1 line" if self.count == 1 else f"{self.count:,} lines"
        return (f"{lines} of the log could not be read, so the fights may lack something "
                f"(first: {self.first})")
