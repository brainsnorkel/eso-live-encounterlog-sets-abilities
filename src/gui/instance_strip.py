"""
The instance strip of the Fight replay window (issue #452, step 4): every
fight of the shown fight's instance, back to back, under the scrub bar.

Design. The issue asked for one bar over the whole instance. A scrub bar
whose range is the whole instance would hold every fight's states at once:
a trial's thirty fights at up to 2.2 MB each, read for a few seconds before
the first frame. The strip gives the same view at the cost of one fight's
states: each fight is a segment as long as its share of the instance's
fight time, the time between fights left out (the fights back to back, as
the issue's 'back to back' has it), the shown fight's segment marked, and a
line where the moment is. A click on a segment asks for that point of that
fight (picked: the fight's index and how far into it, 0 to 1), which the
window opens, paused, as a click on the scrub bar is; with Play on into the
next fight, playback runs along the strip one fight after another, each
read as it comes (gui.positions_window has that part).

A boss fight is drawn in the boss's colour, trash in the muted ink, and a
fight with no replay is hatched; the hover names the fight under the
pointer, as the fight list words it. Every segment is at least SEGMENT_LEAST
wide, so a three-second trash pull in a two-hour run can still be clicked;
the gaps between them are a pixel. It is hidden while the instance has one
fight, and it takes no focus: the keyboard has ◀, ▶ and Fights for the same
moves, and a screen reader hears its description ('Fight 3 of 12: …').

Its height is the room a 1280x720 screen leaves at 200% text: with four
bosses the window's least height was 633 px against 648 (positions_window),
so the strip is STRIP_PX high, 12 px at 200%, with no spacing above it.
"""

from __future__ import annotations

from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from gui.plain_text import plain_tip
from gui.positions_canvas import colors, is_dark
from gui.text_size import scaled_px

STRIP_PX = 6        # the strip's height at 100% text
SEGMENT_LEAST = 3   # a segment's least width at 100% text
GAP_PX = 1


class StripFight(NamedTuple):
    """One fight of the strip: its line as the fight list words it, its
    length in ms, whether it has a replay, whether it is a boss fight."""
    line: str
    duration_ms: int
    known: bool
    boss: bool


def segments(durations, width: float, least: float, gap: float) -> list:
    """The segments' (left, right) for fights of *durations* (ms) across
    *width*: each at least *least* wide, the rest of the width shared by
    length, *gap* between neighbours, never past *width*: with more fights
than their least widths fit, those and the gaps are shrunk alike. [] for
no fights."""
    count = len(durations)
    if not count:
        return []
    needed = least * count + gap * (count - 1)
    if needed > width > 0:
        # More fights than their least widths fit (an Infinite Archive run
        # of hundreds): least and gap shrunk alike, so the last fight still
        # ends at the strip's right edge
        least, gap = least * width / needed, gap * width / needed
    room = max(0.0, width - gap * (count - 1))
    spare = max(0.0, room - least * count)
    total = sum(max(0, int(d)) for d in durations)
    out, left = [], 0.0
    for duration in durations:
        share = (max(0, int(duration)) / total) if total else 1 / count
        right = left + least + spare * share
        out.append((left, right))
        left = right + gap
    return out


class InstanceStrip(QWidget):
    """See the module."""

    picked = Signal(int, float)  # the fight's index, how far into it (0 to 1)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fights: tuple = ()
        self._current = -1
        self._share = None  # where the moment is in the current fight, 0 to 1
        self.setFocusPolicy(Qt.NoFocus)
        self.setAccessibleName("Instance")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self.setVisible(False)

    # ---- what it shows ----

    def set_fights(self, fights, current: int) -> None:
        """The instance's fights (StripFight each), in order, and the index
        of the one shown (-1 for none); hidden with fewer than two."""
        self._fights = tuple(fights)
        self._current = int(current)
        self.setVisible(len(self._fights) > 1)
        self._describe()
        self.update()

    def set_moment(self, share) -> None:
        """Where the moment is in the shown fight, 0 to 1; None for none."""
        share = None if share is None else max(0.0, min(1.0, float(share)))
        if share != self._share:
            self._share = share
            self.update()

    def fights(self) -> tuple:
        return self._fights

    def current(self) -> int:
        return self._current

    def _describe(self) -> None:
        if 0 <= self._current < len(self._fights):
            self.setAccessibleDescription(
                f"Fight {self._current + 1} of {len(self._fights)}: "
                f"{self._fights[self._current].line}")
        else:
            self.setAccessibleDescription(f"{len(self._fights)} fights")

    # ---- geometry ----

    def rects(self) -> list:
        """Each fight's segment as a QRectF, in order."""
        side = scaled_px(10)  # the scrub bar's band starts as far in
        spans = segments([fight.duration_ms for fight in self._fights],
                         max(1.0, self.width() - 2 * side), scaled_px(SEGMENT_LEAST), GAP_PX)
        return [QRectF(side + left, 0, max(1.0, right - left), self.height())
                for left, right in spans]

    def index_at(self, x: float):
        """The fight under *x* and how far into it, or None between them."""
        for index, rect in enumerate(self.rects()):
            if rect.left() <= x <= rect.right():
                return index, (x - rect.left()) / rect.width() if rect.width() else 0.0
        return None

    def sizeHint(self) -> QSize:
        return QSize(scaled_px(400), scaled_px(STRIP_PX))

    def minimumSizeHint(self) -> QSize:
        return QSize(scaled_px(160), scaled_px(STRIP_PX))

    # ---- events ----

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            hit = self.index_at(event.position().x())
            if hit is not None and self._fights[hit[0]].known:
                self.picked.emit(hit[0], float(hit[1]))
            event.accept()
            return
        event.ignore()

    def event(self, event) -> bool:
        if event.type() == event.Type.ToolTip:
            hit = self.index_at(event.pos().x())
            if hit is None:
                QToolTip.hideText()
            else:
                fight = self._fights[hit[0]]
                words = fight.line if fight.known else f"{fight.line} · no replay"
                QToolTip.showText(event.globalPos(), plain_tip(words), self)
            return True
        return super().event(event)

    # ---- painting ----

    def paintEvent(self, event) -> None:
        if not self._fights:
            return
        painter = QPainter(self)
        colours = colors(is_dark(self), self.palette().color(QPalette.Base))
        highlight = self.palette().color(QPalette.Highlight)
        for index, (fight, rect) in enumerate(zip(self._fights, self.rects())):
            if index == self._current:
                fill = QColor(highlight)
            elif fight.boss:
                fill = QColor(colours["boss"])
            else:
                fill = QColor(colours["muted"])
                fill.setAlphaF(0.55)
            if fight.known:
                painter.fillRect(rect, fill)
            else:
                painter.fillRect(rect, QBrush(colours["muted"], Qt.BDiagPattern))
        if 0 <= self._current < len(self._fights) and self._share is not None:
            rect = self.rects()[self._current]
            x = rect.left() + rect.width() * self._share
            painter.setPen(QPen(colours["ink"], 2.0))
            painter.drawLine(QPointF(x, 0), QPointF(x, self.height()))
