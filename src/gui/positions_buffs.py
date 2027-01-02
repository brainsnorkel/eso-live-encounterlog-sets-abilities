"""
The picked buff of the Fight replay window (issue #678): whose row has it,
the colour of each player who gave it, the words of the table's cells, the
tile of a buff that has no icon, and the strip under the scrub bar. Which
buffs a fight offers, who has one at a moment and why it is worth asking are
in replay_buffs; the icons above the heads are drawn by positions_canvas,
and the window (positions_window) puts the parts together.

One buff at a time. Two icons above each of twelve heads would hide the
fight, and the question is always about one buff: who was without it, and
whose cast was it. None is picked to begin with, and then the window is what
it was before there was a pick.

Kept by name, for the app's run. The window is one object, used again for
every fight, and it keeps the pick as it keeps the trail's length: by the
buff's name, since the next fight has bars of its own. A fight that does not
offer the buff shows none and leaves the pick, so the next fight that has it
shows it again. It is not saved in the settings: a window that opens with an
icon over every head the next evening would look broken to a reader who has
forgotten the pick.

Whose row it is (FightBuff). The bars name their players, and the window's
rows have unit ids, so the two are joined by the name of the row. A name
that two rows share (two players the log does not name, or a player who came
back on another character) cannot be told apart that way. While such a name
has the buff, neither row gets an icon, and both cells read 'not known': an
icon on the wrong player answers the question wrongly, and a blank cell
would say that they are without it. As a giver, such a name has no number
and no colour of its own. The strip counts the name once, so its figure is
never too high.

The colours of the givers (giver_styles). The icon's outline is its giver's
colour, and the table's picture of the giver is in the same one, so the
table is the key to the picture, as it is for the trails. So the colours are
the ticks' own (positions_ticks): a ticked giver keeps the colour of their
tick, or the trail and the outline of one player would disagree, and the
others take the hues that no tick has, in the order they first gave the
buff. The set's first hue is passed over: it is blue, and blue is a damage
shield in this window. Past the hues the outline is the double stroke, as a
trail is. The colours belong to the fight, the buff and the ticks, never to
the moment: a giver whose first cast comes in the third minute has their
colour from the start, so no outline changes its meaning while the fight
plays. A player who gave the buff to others has their own colour round their
own copy too, which makes them the key on the picture itself. A copy from a
player who gives it to nobody else has no outline: there is nothing to tell
apart. A giver with no row (they left, or the log names none) has the muted
ink.

Seconds left. A bar joins a giver's recasts on one player, so its end is the
moment the player is next without that giver's buff, not the end of the
skill's own duration: 'own · 100 s left' is somebody who keeps it up, and
at the end of the fight every bar ends. Rounded up, so a copy that is still
there never reads 0 s.

The cell says the giver's number first and then their name: the number is on
the picture and the name is not.

The strip (BuffStrip). How many of the players have the buff over the fight,
as the height of a bar on the scrub bar's own time axis, so a gap in it
stands right under the moment to go to. It is the group's answer where the
icons are the moment's. It covers the fight alone: the bars are measured
from the fight's start to its end, and an empty lead-in says so. It is in
the muted ink and no hue, since the hues are the givers'. A click or a drag
goes to the moment, and gives the scrub bar the focus, as a click on that
bar does, so the arrow keys go on from there. It takes no focus itself: the
scrub bar is the keyboard's. Its height gives way when the window has no
room (STRIP_LEAST_PX): with four bosses at 200% text the window's least
height is a few pixels under what a 1280x720 screen holds (positions_window),
and a strip that insisted would push the controls off the screen.

Whom the strip counts. The Fight tab's row of a buff is measured against the
logging player's group: the grouped players who were at the fight, rows or
not (timeline_strip.players_in_fight). A grouped player the log never
described has no row and no number here, and is drawn as a small hollow
circle. The strip counts the rows and those of the group with no row, so
its figure is the Fight tab's wherever every row is of the group and has a
name, which was so in every fight measured; counted over the rows alone, a
group of twelve with one such player read '11 of 11' where that tab has 11
of 12. Two rows of one name are one of the group, a player back on another
character, as that tab counts them; a row outside the group, or one with no
name, is counted too, and the total is then one over the tab's. Its words
say how many of those it counts have no number, and whether they have the
buff ('11 of 12 players have Major Slayer at 0:07, counting 1 with no
number, who is without it'), and so does the description, since no icon
and no cell stands for them: without that, a strip short of full over a
picture where everyone has an icon would be a riddle. Where the entry does
not say who is in the group, the rows are counted, two of one name as two:
they may be two players the log does not name. Measured on twelve
logs of 2026, one to a zone (327 fights): a grouped player had no row in 6
fights, of three logs; of the 110 rows that are a share of the group
(Major Slayer, Powerful Assault), 3 counted more players than the fight has
rows, and in 2 of them such a player had the buff; no row was outside the
group in any fight.

A tile for a buff with no icon (tile): its two initials on a square of the
text's colour, so it is as strong as an icon in either theme.
"""

from __future__ import annotations

from bisect import bisect_right
from itertools import count
from typing import NamedTuple

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QIcon,
    QImage,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QSizePolicy, QToolButton, QToolTip, QWidget

import replay_buffs
from gui import positions_ticks as ticks
from gui.name_mask import NO_MASK
from gui.plain_text import plain_tip
from gui.positions_canvas import BuffMark, colors, is_dark
from gui.text_size import scaled_px

OWN = "own"
NOT_KNOWN = "not known"
NO_GIVER = "giver not known"       # the log names none
HIDDEN_GIVER = "hidden name"       # what a screen reader hears for a hidden one
# After the strip's count, of those of the group with no row: one, several
UNROWED_ONE = (", counting 1 with no number, who is without it", ", counting 1 with no number, who has it")
UNROWED_MORE = ", counting {} with no number, {} of them with it"
SHARED_TIP = ("Two players of this fight have this name, so the app cannot tell which of them "
              "has {buff}")
STRIP_PX = 14       # the strip's height at 100% text, the gap under it counted
STRIP_LEAST_PX = 2  # and the least it shrinks to, at every text size
STRIP_GAP_PX = 2
TILE_PX = 64        # the side of a tile for the picture, as the bundled icons
TILE_GROUNDS = {False: "#37474f", True: "#cfd8dc"}
TILE_INKS = {False: "#ffffff", True: "#1c1c1c"}


# ------------------------------------------------------------- one fight --

def moment_of(into: int, length: int) -> int | None:
    """The moment of the bars to read at *into* ms of a fight of *length*:
    None before the fight and after its end. At the very end, where Play
    stops, it is the fight's last ms, since every bar ends just before the
    end and the group would lose the buff there."""
    if not 0 <= into <= length or length <= 0:
        return None
    return min(into, length - 1)


def unrowed_words(loose: int, have: int) -> str:
    """What the strip says after its count of the *loose* players of the
    group with no row, *have* of whom have the buff: "" with none. Said
    whether they have it or not: a strip at 11 of 12 over a picture where
    every player has an icon would be a riddle."""
    if not loose:
        return ""
    return UNROWED_ONE[bool(have)] if loose == 1 else UNROWED_MORE.format(loose, have)


class Cell(NamedTuple):
    """A player's cell of the table while a buff is picked: its *text*, its
    hover (*tip*), what a screen reader hears where that is another text
    (*spoken*, else None), and whether the player *has* the buff: an icon
    stands in the cell."""
    text: str
    tip: str
    spoken: str | None
    has: bool


class FightBuff:
    """One buff in one fight, with what is the same at every moment worked
    out once (see the module): *buff* a replay_buffs.Buff, *roster* the
    fight's positions_canvas.Roster, *group* the names of the timeline's
    group (timeline_strip.players_in_fight), None where the entry does not
    say. A player's unit id is their row's key on the canvas and in the
    table."""

    def __init__(self, buff, roster, group=None):
        self.buff = buff
        self.numbers = dict(roster.numbers)
        rows: dict = {}
        for unit_id in self.numbers:
            rows.setdefault(roster.names.get(unit_id) or "", []).append(unit_id)
        self._units = {name: ids[0] for name, ids in rows.items() if name and len(ids) == 1}
        self._shared = {name: tuple(ids) for name, ids in rows.items()
                        if name and len(ids) > 1}
        # Those of the group with no row (see the module, 'Whom the strip
        # counts'), and a name of two rows once where the group is known
        self._loose = frozenset(group or ()) - rows.keys()
        self.loose = len(self._loose)
        twice = sum(len(ids) - 1 for ids in self._shared.values()) if group else 0
        self.of = len(self.numbers) - twice + self.loose
        self.counts = replay_buffs.counts(buff, [*(name for name in rows if name), *self._loose])
        self._starts = [span[0] for span in self.counts]
        self.givers = tuple(self._units[name] for name in replay_buffs.givers(buff)
                            if name in self._units)
        self._edges = sorted({t for held in buff.held for t in (held.start_ms, held.end_ms)})
        self._stretch = None       # the stretch between two edges _now is of
        self._now: tuple = ({}, (), 0)
        self._marked = (None, None, None)   # what _marks were made from
        self._marks: dict = {}

    def unit_of(self, name: str) -> str | None:
        """The unit id of the one row of *name*; None for a name with no
        row, or with two."""
        return self._units.get(name)

    def _at(self, into: int | None) -> tuple:
        """({unit id: their copies, the one to show first}, the unit ids not
        known: see the module, how many of the group with no row have it)
        at *into*. Nobody gains or loses the buff between two edges, so a
        frame of playback seldom works it out."""
        stretch = None if into is None else bisect_right(self._edges, into)
        if stretch != self._stretch:
            self._stretch = stretch
            have = {} if into is None else replay_buffs.holders(self.buff, into)
            self._now = ({self._units[name]: copies for name, copies in have.items()
                          if name in self._units},
                         tuple(unit_id for name in have for unit_id in self._shared.get(name, ())),
                         len(self._loose & have.keys()))
        return self._now

    def held(self, into: int | None) -> dict:
        """{unit id: their copies} at *into*, the one to show first."""
        return self._at(into)[0]

    def unsure(self, into: int | None) -> tuple:
        """The unit ids whose shared name has the buff at *into*."""
        return self._at(into)[1]

    def unrowed(self, into: int | None) -> int:
        """How many of the group with no row have it at *into*: counted by
        how_many, and no icon stands for them."""
        return self._at(into)[2]

    def how_many(self, into: int | None) -> int:
        """How many of the players have it at *into*."""
        if into is None:
            return 0
        at = bisect_right(self._starts, into) - 1
        return self.counts[at][2] if at >= 0 and into < self.counts[at][1] else 0

    def marks(self, into: int | None, styles: dict, muted) -> dict:
        """{unit id: BuffMark} for the canvas: *styles* as giver_styles
        gives them, *muted* the colour of a giver with no row. The same
        dict while nothing changed."""
        held = self.held(into)
        was = self._marked
        if was[0] is not held or was[1] is not styles or was[2] != muted:
            self._marked = (held, styles, muted)
            self._marks = {unit_id: self._mark(unit_id, copies[0], styles, muted)
                           for unit_id, copies in held.items()}
        return self._marks

    def _mark(self, unit_id, shown, styles, muted) -> BuffMark:
        own = shown.source == shown.target
        style = styles.get(unit_id if own else self._units.get(shown.source))
        if style is not None:
            return BuffMark(style.colour, style.double)
        return BuffMark(None if own else muted)

    # ---- the table ----

    def giver_words(self, source: str, names=NO_MASK, hidden: str | None = None) -> str:
        """'10 @name', the name through the Hide names mask, or as *hidden*
        when the mask hides it; the name alone for a giver with no number."""
        name = hidden if hidden is not None and names.hides(source) else names.text(source)
        number = self.numbers.get(self._units.get(source))
        return (f"{number} {name}" if number is not None else name) or NO_GIVER

    def _copy_words(self, copy, into, names, hidden=None) -> str:
        who = OWN if copy.source == copy.target else self.giver_words(copy.source, names, hidden)
        return f"{who} · {seconds_left(copy.end_ms - into)} s left"

    def cells(self, into: int | None, names=NO_MASK) -> dict:
        """{unit id: Cell} of those with something to say at *into*."""
        held, unsure, _unrowed = self._at(into)
        out = {}
        for unit_id, copies in held.items():
            text = self._copy_words(copies[0], into, names)
            spoken = self._copy_words(copies[0], into, names, HIDDEN_GIVER)
            tip = "\n".join([self.buff.name, *(self._copy_words(copy, into, names)
                                               for copy in copies)])
            out[unit_id] = Cell(text, tip, spoken if spoken != text else None, True)
        for unit_id in unsure:
            out[unit_id] = Cell(NOT_KNOWN, SHARED_TIP.format(buff=self.buff.name), None, False)
        return out

    def widest(self, names=NO_MASK) -> list:
        """A text for each giver of the fight, as wide as their cells get, so
        that the column is fitted once and no moment moves it."""
        givers, longest = {}, 0
        for held in self.buff.held:
            if held.target in self._units:
                givers[OWN if held.source == held.target
                       else self.giver_words(held.source, names)] = None
                longest = max(longest, held.end_ms - held.start_ms)
        digits = "8" * len(str(seconds_left(longest)))
        return [f"{who} · {digits} s left" for who in givers] + [NOT_KNOWN] * bool(self._shared)


def seconds_left(ms: int) -> int:
    """*ms* in whole seconds, rounded up."""
    return max(0, -(-int(ms) // 1000))


def giver_styles(givers, followed: dict, dark: bool, colorblind: bool = False) -> dict:
    """{unit id: positions_ticks.Follow} for *givers* (unit ids, in the
    order they first gave the buff); *followed*: the ticked units as the
    canvas draws them (see the module)."""
    taken = {follow.slot for follow in followed.values()}
    hues = ticks.hues(dark, colorblind)
    free = (slot for slot in count(1) if slot % hues and slot not in taken)
    return {unit_id: followed[unit_id] if unit_id in followed
            else ticks.follow_of(next(free), dark, colorblind) for unit_id in givers}


# ------------------------------------------------------------- the icon --

def initials(name: str) -> str:
    """Two letters for *name*: its first and its last word's, 'LE' for
    Lucent Echoes and 'AP' for Aura of Pride; a single word's first two."""
    words = ["".join(c for c in word if c.isalnum()) for word in str(name).split()]
    words = [word for word in words if word]
    if not words:
        return "?"
    if len(words) == 1:
        return words[0][:2].capitalize()
    return (words[0][0] + words[-1][0]).upper()


_tiles: dict = {}


def tile(name: str, dark: bool, side: int = TILE_PX) -> QImage:
    """The square that stands for a buff with no icon (see the module),
    *side* device pixels wide. An image, made once for the run: a QPixmap
    kept in a module would outlive the application."""
    key = (name, bool(dark), side)
    if key not in _tiles:
        image = QImage(side, side, QImage.Format_ARGB32_Premultiplied)
        image.fill(QColor(TILE_GROUNDS[bool(dark)]))
        text = initials(name)
        font = QFont()
        font.setBold(True)
        font.setPixelSize(max(1, round(side * 0.62)))
        wide = QFontMetricsF(font).horizontalAdvance(text)
        if wide > side * 0.88:
            font.setPixelSize(max(1, int(font.pixelSize() * side * 0.88 / wide)))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setFont(font)
        painter.setPen(QColor(TILE_INKS[bool(dark)]))
        painter.drawText(QRectF(0, 0, side, side), Qt.AlignCenter, text)
        painter.end()
        _tiles[key] = image
    return _tiles[key]


def icon_at(name: str, image: QImage | None, side: int, dark: bool, dpr: float = 1.0) -> QIcon:
    """A buff's icon *side* px square for the table, the menu and the
    button: *image* (the bundled one), or its tile; the same on a selected
    row, given outright so that the style tints none of its own."""
    device = max(1, round(side * dpr))
    if image is None:
        picture = tile(name, dark, device)
    else:
        picture = image.scaled(QSize(device, device), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    pixmap = QPixmap.fromImage(picture)
    pixmap.setDevicePixelRatio(dpr)
    icon = QIcon(pixmap)
    icon.addPixmap(pixmap, QIcon.Selected)
    return icon


class BuffButton(QToolButton):
    """The picked buff's icon and name left of the strip, which opens the
    menu to pick another. It is as wide as Play and the speed above it, so
    that the scrub bar does not move for a long name: a name that does not
    fit is cut short, whole in the hover and for a screen reader."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._name = ""
        self.setAutoRaise(True)
        self.setPopupMode(QToolButton.InstantPopup)
        self.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.setFocusPolicy(Qt.TabFocus)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def set_buff(self, name: str, icon: QIcon) -> None:
        self._name = name
        side = max(10, scaled_px(14))
        self.setIconSize(QSize(side, side))
        self.setIcon(icon)
        self.setAccessibleName(f"Buff: {name}")
        self.setToolTip(plain_tip(f"{name}: pick another buff, or none"))
        self._fit()

    def _fit(self) -> None:
        """The name, cut to the room the style leaves it."""
        whole = self._name.replace("&", "&&")
        metrics = self.fontMetrics()
        self.setText(whole)
        over = self.sizeHint().width() - metrics.horizontalAdvance(self._name)
        room = self.width() - over
        if metrics.horizontalAdvance(self._name) > room:
            self.setText(metrics.elidedText(self._name, Qt.ElideRight, max(0, room))
                         .replace("&", "&&"))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()


# ------------------------------------------------------------ the strip --

class BuffStrip(QWidget):
    """How many players have the picked buff, over the fight (see the
    module). *scrub*: the ScrubBar whose time axis it stands under, in one
    column with it and so as wide."""

    moment_requested = Signal(int)   # ms since BEGIN_LOG, as the scrub bar's

    def __init__(self, scrub, parent=None):
        super().__init__(parent)
        self._scrub = scrub
        self._fight = None     # the FightBuff shown
        self._t = 0
        self._dragging = False
        self._bars = (None, QPainterPath())   # (what it was made for, the bars)
        self.setFocusPolicy(Qt.NoFocus)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        self.setVisible(False)

    # ---- what it shows ----

    def set_buff(self, fight: FightBuff | None) -> None:
        """Show *fight*'s buff; None hides the strip."""
        self._fight = fight
        self.setVisible(fight is not None)
        self.setAccessibleName(f"How many players have {fight.buff.name}" if fight else "")
        self._describe()
        self.update()

    def set_moment(self, t: int, describe: bool = True) -> None:
        """The line at the moment *t* (ms since BEGIN_LOG); a frame of
        playback that does not *describe* leaves the words, as the scrub
        bar's move_to does."""
        self._t = int(t)
        if self._fight is not None:
            if describe:
                self._describe()
            self.update()

    def _into(self, t: int) -> int | None:
        """*t* as the moment of the fight to read the bars at; None outside
        the fight."""
        span = self._scrub.span()
        return None if span is None else moment_of(t - span[1], span[2] - span[1])

    def words_at(self, t: int) -> str:
        """'9 of 12 players have Major Slayer at 0:07', and what
        unrowed_words says of those of the group with no number."""
        into = self._into(t)
        if self._fight is None:
            return ""
        if into is None:
            return f"{self._fight.buff.name} is shown for the fight only"
        return (f"{self._fight.how_many(into)} of {self._fight.of} players have "
                f"{self._fight.buff.name} at {into // 60_000}:{into // 1000 % 60:02d}"
                + unrowed_words(self._fight.loose, self._fight.unrowed(into)))

    def _describe(self) -> None:
        words = self.words_at(self._t)
        if words != self.accessibleDescription():
            self.setAccessibleDescription(words)

    # ---- geometry ----

    def sizeHint(self) -> QSize:
        return QSize(scaled_px(400), scaled_px(STRIP_PX))

    def minimumSizeHint(self) -> QSize:
        return QSize(scaled_px(160), STRIP_LEAST_PX)

    def track(self) -> QRectF:
        """The fight's stretch of the time axis, a full bar high."""
        span = self._scrub.span()
        if span is None:
            return QRectF()
        left, right = self._scrub.x_of(span[1]), self._scrub.x_of(span[2])
        gap = min(scaled_px(STRIP_GAP_PX), self.height() // 4)
        return QRectF(left, 0, max(0.0, right - left), self.height() - gap)

    def bars(self) -> list:
        """The bars as rectangles, one for each stretch somebody has it."""
        span, track = self._scrub.span(), self.track()
        if span is None or self._fight is None or not self._fight.of or track.isEmpty():
            return []
        out = []
        for start, end, have in self._fight.counts:
            left = self._scrub.x_of(span[1] + start)
            right = min(track.right(), self._scrub.x_of(span[1] + end))
            high = track.height() * have / self._fight.of
            out.append(QRectF(left, track.bottom() - high, right - left, high))
        return out

    def _path(self) -> QPainterPath:
        """The bars as one shape, made once for a size and a fight: a buff
        that comes and goes has thousands, and the strip is painted at every
        frame of playback."""
        key = (self._fight, self._scrub.span(), self.width(), self.height())
        if self._bars[0] != key:
            path = QPainterPath()
            for rect in self.bars():
                path.addRect(rect)
            self._bars = (key, path)
        return self._bars[1]

    # ---- events ----

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._scrub.span() is not None:
            self._scrub.setFocus(Qt.MouseFocusReason)
            self._dragging = True
            self.moment_requested.emit(self._scrub.t_of(event.position().x()))
            event.accept()
            return
        event.ignore()

    def mouseMoveEvent(self, event) -> None:
        if self._dragging and event.buttons() & Qt.LeftButton:
            self.moment_requested.emit(self._scrub.t_of(event.position().x()))
            event.accept()
            return
        event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        self._dragging = False
        event.accept()

    def event(self, event) -> bool:
        if event.type() == event.Type.ToolTip:
            words = self.words_at(self._scrub.t_of(event.pos().x()))
            QToolTip.showText(event.globalPos(), plain_tip(words), self)
            return True
        return super().event(event)

    # ---- painting ----

    def paintEvent(self, event) -> None:
        track = self.track()
        if self._fight is None or track.isEmpty():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        colours = colors(is_dark(self), self.palette().color(QPalette.Base))
        painter.fillRect(track, colours["base"])
        painter.fillPath(self._path(), colours["muted"])
        x = self._scrub.x_of(self._t)
        # A rim of the surface, so the line stands on a full bar too
        for colour, width in ((colours["base"], 5.0), (colours["ink"], 2.0)):
            pen = QPen(colour, width)
            pen.setCapStyle(Qt.FlatCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(x, track.top()), QPointF(x, track.bottom()))
