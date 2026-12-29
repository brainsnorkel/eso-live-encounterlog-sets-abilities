"""
The fight list: the session's fights in blocks, one per instance.

Design (issue #129): the fights fought one after another in the same
instance form a block. A header row above it names the zone and its
difficulty, so the fight rows leave the zone out; when the block ended a
trial or an arena, an inert row under its last fight gives the run's
result (trial_result: vitality, score, time); and the blocks lie on
alternate backgrounds, a faint band and none, so neighbours stand apart.

A new block starts at a fight in another zone or at another difficulty
than the fight before, at the first fight after a completed run, even in
the same zone, or at the first fight in a new instance of the same trial, as
a group that starts again after a death makes one (fight_blocks). A wipe
and a walk back in through the same door keep the block: the zone, the
difficulty and the run are the same and no run was completed. The zone is
told by its id (a solo dungeon shares its name with the group
dungeon, pen_crit.zone_kind) and by its name only when the entry has none.

Header and result rows are not enabled, so a click or a key never makes
one current: the arrow keys step from fight to fight over them, and Home,
End and the page keys go on to the nearest fight (moveCursor). Their text
takes the list's own text colour, which a disabled row would otherwise
grey out. The list therefore maps rows to fights itself (entry_at,
row_of) and offers the fight-index calls the window and tests use
(select_fight, fight_item, current_fight_index).

The band is the list's base colour moved BAND_MIX of the way towards its
text colour, so it follows the theme and keeps the text's contrast; it is
worked out again, with the header's bold font, whenever the palette or the
font changes (a theme switch, a new text size).

A fight row's hovers (issues #147 and #375): the (i) shows who in that fight
has a possible build issue and what (fight_render.fight_issues_tooltip),
so a session's flagged fights can be read without selecting each one and
looking for the marks on the pane's rows. The time, the dps, and a name or
a verdict cut short to its slot have a hover too (gui.fight_columns). A row
is drawn, with no anchors of its own: viewportEvent takes the ToolTip event
and looks for the slot under the pointer (cells). The slots start where the
style starts a row's text: the style's text rectangle and the margin every
style keeps inside it. The text rectangle matters: Windows 11's style starts
it 6 px in, leaving room for its selection bar, where Fusion and
windowsvista start at the row's edge (measured 2026-10-31 on all three and
offscreen). The pointer gets MARK_SLACK pixels either side of a slot, and
the tooltip closes once it leaves that band. The rest of a row shows no
tooltip. The (i)'s text is built at hover
time from the hovered row's own fight, usually not the one on screen,
with the window's Hide names switch (hide_names), so it follows the switch
without a rebuild. A screen reader hears the mark, and the number of deaths,
as the row's description (fight_columns.fight_description), which names
nobody.

Kill or wipe (issues #168 and #169, pull_outcome): a boss fight's row
carries its verdict after the boss ('Wipe 62%'), including what only the
fights after it can tell ('Cut', 'group went on'), which the engine puts
on the pull and sends the fight again for, so the row, the pane and the
copy always agree. A boss's pulls in a row get an inert run row under the
last of them ('Lord Falgravn: 13 pulls, best 48%, 9 wipes at 80 to
90%'), above the run's result row when it ended a trial; hovering it
adds the first death of each pull, the killers and the players longest
dead, names through the Hide names switch. Each new or updated fight
redoes its block's run rows (_refresh_runs) from the block's own rows,
so a run row moves down as the run grows and a refresh never walks the
whole list.

A boss's pulls over an evening of new instances (evening_pulls): a run ends
with its block, so on a night of resets, an instance a death, the pulls of
Lokkestiiz were added up nowhere. A boss pulled in two instances or more of
an evening has a second kind of run row, 'Lokkestiiz: 7 pulls in 7
instances, 2 kills, best of the others 9.3%', under its latest pull: where
the reader of a live list looks, and where a run row would be. It moves on
to the next instance as the boss is pulled there (_refresh_evenings), out of
a block above, and the fights in view keep their place as it does. Under a
pull that has a run row of its own it comes second. Its hover adds what
ended all those pulls, as a run row's does. A click opens the instance it
stands in, at that boss. It has no best earlier kill: the run row and the
fight's own page give that, and a night's first kill would be an earlier one
to the one row and not to the other.

The cycles of an Infinite Archive run (issue #454; archive_run has what the
log gives and how a fight's arc, cycle and stage are counted): a run is one
block of short fights, 69 at the median and 216 at most in the maintainer's
runs; of the 2,701 fights of his 34 logs 444 are boss pulls and 1,708 of
the other 2,257 last under 15 s, and no row said how far into the run it
was. So an inert row, 'Arc 1 · Cycle 3', goes above the
first fight listed of each cycle: quiet words and a line after them to the
list's edge (_paint_cycle), a row as the header is, which a key steps over
and a click opens the instance from. A row for each cycle and not for each
stage: a stage is about three fights, and its rows would be a quarter of
the list, where a cycle's are one in eight. The stage is in the fight's
title on the pane and in the hover of its time. A boss's run row stays
straight under its last pull, above the next cycle's row, and its pulls
are a run within one cycle only (pull_outcome.runs), so no run row sums up
pulls on both sides of a cycle's row. A fight with no place, as in a run
whose beginning the app did not read, gets no row, and a new run in the
same block starts at its own 'Arc 1 · Cycle 1'. Where a run's count stops
(archive_run), the fights with no place that follow would read as the last
cycle's, so one row, 'Arc and cycle not known', closes that cycle above the
first of them (cycle_row_text). A row is made as its fight is listed, from
the cycle of the fight above as that one was listed (the entry itself is
the engine's, which writes over it when the fight is sent again). A fight
sent again in another cycle than it was listed in has its block's cycle
rows made anew (_refresh_cycles), so that the rows are those of the same
fights listed at once whatever the engine sends. Today that can only be a
fight that lost its place, one the game cut in two with the run forgotten
between its two parts (an INIT or a stage end of another run): a place is
the count as the fight began, and no later line gives one to a fight that
began without. A click on a cycle row with a fight of another block on
screen makes the fight under that row current (instance_of): the header's
choice, the block's last fight, can be arcs away in a run of 216 fights.

The instance (issue #196): a click on a header, run or result row opens
the window's Instance tab on that row's block (instance_requested,
instance_of), a run row's at that boss. The rows stay inert, so the
current row is always a fight and every caller of current_entry() still
gets one. Qt 6.12 sends itemClicked for an inert row, but does not
promise to, so the list tells the click itself: the row the left button
went down on, and its release on that same row (mouseReleaseEvent); a
drag to another row, or another button, opens nothing, nor does the
double-click a click on an inert row begins: Qt makes it a second press,
which opened the instance again, or, the first click having selected a
fight and scrolled the list, selected whatever fight came under the
pointer. The rows show they can be clicked with the pointing hand, set
again as rows move under a pointer that does not (a scroll, a fight
coming in), once the rows have moved, and
the hover line INSTANCE_CUE, which a run row's hover text ends with; a
screen reader hears INSTANCE_DESCRIPTION as their description, after a
run row's own.

The art (issue #249, gui.instance_art has the design and why it is not a
backdrop behind the rows): the header of a block fought in a trial or an
arena carries a strip of the instance's art. The row's item is unchanged,
its text, its click and what a screen reader hears; only its drawing is
the list's own (HeaderDelegate): the block's ground, the title where the
style puts a row's text (the style's text rectangle and margin, as for the
(i) above, so a header with art and one without line up), and the art
from after the title to the viewport's right edge, whatever the rows'
own width: a list narrower than its text scrolls sideways, and the art
is cut to the room in view at each step of that scroll. Every other row, and a
header whose zone has no art, is drawn by the style as before, at the
height it always had. The header's zone id is kept on its item
(ZONE_ROLE), so the row needs no fight to know its art. The art is cut to
the room there is, so the viewport is painted again when its width
changes, and the rows are laid out again when the art is turned on or off
or the font changes (refresh_art).

The score banner (issue #357, gui.banner_thumb has the design and which
banners are not shown): the result row of a run whose banner was captured
shows it under its words. The row keeps the banner's path (BANNER_ROLE),
and the delegate makes it taller by the picture and draws the words as the
style does, in the height a row always had. The picture starts where the
row's text does and scrolls sideways with it. A click on it opens the saved
picture (banner_requested), one beside it or on the words the instance.
BANNER_CUE, which says there is one, is in the row's text, for a screen
reader, and drawn only when the picture is not.

The result row is under the fight it belongs to, so a list that follows
the newest fight, scrolled just far enough to show that one, ended above
the result: 30 px out of view at the end of a live run (measured), the
banner with it, half a minute later. So the list goes on to the last rows
under the newest fight (_show_foot) when it selects it (select_newest),
when End, Page Down or Down reaches it, since the keys stop at a fight and
never at its result, and when that fight's result or banner comes to a list
that is at its foot: the fight current, the scroll bar at its end. A reader
who has gone to another fight, or scrolled up at all, is left where they
are. Nor do the rows move under a pointer that is over the list, where a
click may be on its way: the list goes on once the pointer has left it. A
list at its foot stays there when it is resized, which would otherwise
leave its end out of view, and the next result after it.

A fight row's look (issues #253, #255 and #375): the style draws a row as
one line in one colour and weight, so the delegate draws a fight's itself
(_paint_fight), in columns that line up down the list (gui.fight_columns has
the design): a boss's name strongest, the verdict bold and a kill or a wipe
in a colour of its own beside its word, the time, the length and a trash
fight muted. The item's text is still the whole line, the name first and
the full date last, for typing a name's first letters and a screen reader.
The date is in the block's header, once, with the first and the last for a
block that runs past midnight; a row draws its time alone, and its hover has
the date.

A fight row asks for the least width its columns need, and a run or a result
row for none: the style cuts such a row with "…" and its hover has the whole
line. So the list scrolls sideways only when it is narrower than the columns
or than a header. A run row of 70 characters gave a list of any usual width
a sideways scroll bar before.

The selected fight has a bar at its left edge and an outline in the link
colour over a light tint, whether or not the list has the focus. Windows
11's style marks it with a fill of 1.09:1 against the background (1.19:1 in
the dark theme) and a 3 px bar, and the block's band is 1.17:1 (1.25:1), so
the eye came to the band first (measured 2026-11-21, issue #253). The
outline does not rely on the fill or on a hue.

The pinned header (issue #254): while a block's own header is cut off at
the top, the list draws it again at its top edge, over the rows
(paintEvent), and the next block's header pushes it off. It is the block of
whatever row is at the top edge, a run's result and score banner too: told
by the topmost fight, the header went the moment the last fight did, with
the result and the banner, 94 px, still to come. It is drawn, neither a row
nor a widget, so no key stops at it and a screen reader does not hear the
header twice; a click, the hand and the hover line are the header's own
(_inert_at). Qt, bringing a row into view, does not know the header covers
the list's top, and the Up key into the block above left the selected fight
wholly under it, so the list scrolls on by as much (scrollTo).
"""

from collections import Counter
from datetime import datetime

from PySide6.QtCore import QEvent, QModelIndex, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QPainter,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolTip,
)

from archive_run import NO_PLACE_TEXT, cycle_of, cycle_text, place_of
from evening_pulls import evenings, tallies, tally_text
from fight_blocks import block_key, header_text, starts_block
from fight_index import fmt_dps, run_best_kill
from gui import banner_thumb, instance_art
from gui.fight_columns import (
    MONTHS,
    RIGHT_ALIGNED,
    RIGHT_PAD,
    cell_font,
    cells_of,
    dps_hover,
    fight_datetime,
    fight_description,
    least_width,
    place,
    slot_widths,
    time_hover,
)
from gui.fight_render import fight_issues_tooltip, muted_color, summary_line
from gui.keys import key_text
from gui.name_mask import NameMask
from gui.plain_text import plain_tip
from gui.text_size import percent, scaled_px
from pull_outcome import fight_outcome_text, run_details, run_summary, runs
from trial_result import result_text

# Item data: the fight's FightHistoryEntry (None on a header or result
# row), the row's kind, the block's number, on a run row the run
# (pull_outcome.runs), on a header row its block's zone id, '' for none, on
# a fight row what it says in each column (fight_columns.Cells), its date
# and the cycle it is listed in (cycle_key), on a result row the path of
# the run's saved score banner, '' for none, and on a run row that counts a
# boss's pulls over the evening those pulls (evening_pulls.tallies), its run
# being the one of its own block
ENTRY_ROLE = Qt.UserRole
KIND_ROLE = Qt.UserRole + 1
BLOCK_ROLE = Qt.UserRole + 2
RUN_ROLE = Qt.UserRole + 3
ZONE_ROLE = Qt.UserRole + 4
CELLS_ROLE = Qt.UserRole + 5
DATE_ROLE = Qt.UserRole + 6
BANNER_ROLE = Qt.UserRole + 7
CYCLE_ROLE = Qt.UserRole + 8
TALLY_ROLE = Qt.UserRole + 9

HEADER, FIGHT, RESULT, RUN, CYCLE = "header", "fight", "result", "run", "cycle"

# The room between a cycle row's words and the line drawn after them, and
# how far that line is from the row's ground, towards the quiet colour
CYCLE_RULE_GAP = 8
CYCLE_RULE_MIX = 0.45


def cycle_key(entry) -> str:
    """The cycle a fight is in as one text, '' for a fight with no place:
    what a row keeps of it, Qt handing a tuple back as a list."""
    cycle = cycle_of(entry)
    return " ".join(str(part) for part in cycle) if cycle else ""


def cycle_row_text(before: str, entry) -> str:
    """The words of the cycle row above *entry*'s, '' for no row: its
    cycle's when the fight above it in its block is of another (*before*,
    that fight's cycle_key, '' for no fight above), and NO_PLACE_TEXT for a
    fight with no place under one that has a place."""
    key = cycle_key(entry)
    if not key:
        return NO_PLACE_TEXT if before else ""
    return cycle_text(place_of(entry)) if key != before else ""

# How far a band's background is from the list's base colour, towards its
# text colour
BAND_MIX = 0.07

# Pixels either side of a column that still count as over it
MARK_SLACK = 3

# How far the selected row's background is from its own, towards the
# theme's highlight colour
SELECTION_TINT = 0.08

# How far the row under the pointer is from its own, towards the text's
# colour, as Windows 11's style shades it (#2d2d2d to #393939 in its dark theme)
HOVER_TINT = 0.05

# A kill's and a wipe's word, and the figures and the time, by dark theme or
# not: each 4.5:1 or more on the list's base and on its band, selected or
# not. The fight pane's muted grey is too dark for the dark theme's band,
# 4.18:1, and 3.61:1 on the selected row there
OUTCOME_COLORS = {
    False: {"Kill": "#1b5e20", "Wipe": "#b71c1c"},
    True: {"Kill": "#81c784", "Wipe": "#f4adad"},
}
QUIET_COLORS = {False: muted_color(False), True: "#bdbdbd"}

# A header, run or result row's hover line, and what a screen reader hears
# for it: a click on one opens the Instance tab (issue #196)
INSTANCE_CUE = f"Click for the instance ({key_text('Alt+I')})"
INSTANCE_DESCRIPTION = f"{key_text('Alt+I')} opens the instance"

# What a result row's text ends with when the run's score banner was saved,
# and the hover line over its picture (issue #357)
BANNER_CUE = " · banner saved"
# or when there are pictures to choose it from (banner_choices): the link is
# on the fight pane's result and on the Instance tab, which the row opens
CHOICE_CUE = " · banner to choose"
BANNER_HOVER = "Click to open the score banner"


def run_text(run, index=None) -> str:
    """A run row's line: the run's summary, and the best earlier kill of
    the boss with this roster from the fight history when there is one
    (fight_index.run_best_kill, issue #170)."""
    text = run_summary(run)
    best = run_best_kill(index, run)
    if best:
        text += f", best kill with this roster {fmt_dps(best)}"
    return text


def run_tooltip(run, hide_names: bool = False, line: str = "") -> str:
    """A run row's hover text: its line, which the list can have cut short,
    or without one its summary, and the details under it."""
    entries = [fight for pull in run for fight in pull]
    names = NameMask.for_entries(entries, hide_names)
    return "\n".join([line or run_summary(run)] + run_details(run, names, longest_dead=True))


def run_description(run, line: str = "") -> str:
    """What a screen reader hears for a run row: its *line*, or without one
    the summary, the first deaths and the killers, naming no player."""
    entries = [fight for pull in run for fight in pull]
    return ". ".join([line or run_summary(run)]
                     + run_details(run, NameMask.for_entries(entries, True)))


def tally_of(item) -> list:
    """The pulls a run row's *item* sums up: the evening's on a row that
    counts those, else its block's run."""
    return item.data(TALLY_ROLE) or item.data(RUN_ROLE)


def result_row_text(entry) -> str:
    """The result row's text, with a cue when the run's score banner was
    captured from the screen (issue #167), or is still to be chosen."""
    text = result_text(entry.trial_result)
    if getattr(entry, "banner_path", None):
        return text + BANNER_CUE
    return text + CHOICE_CUE if getattr(entry, "banner_choices", None) else text


def banner_of(entry) -> str:
    """The path of the run's saved score banner, for its result row; ''
    for none."""
    return str(getattr(entry, "banner_path", None) or "")


def band_color(base: QColor, text: QColor) -> QColor:
    """*base* moved BAND_MIX of the way towards *text*."""
    def mix(a, b):
        return round(a + (b - a) * BAND_MIX)
    return QColor(mix(base.red(), text.red()), mix(base.green(), text.green()),
                  mix(base.blue(), text.blue()))


def _short_date(value: datetime, include_year=False) -> str:
    text = f"{value.day} {MONTHS[value.month - 1]}"
    return f"{text} {value.year}" if include_year else text


def _block_header_text(entry, dates) -> str:
    """The header of *entry*'s block with its date, 'Sunspire · Veteran ·
    21 Oct', or its first and last; *dates* those of its fights."""
    text = header_text(entry)
    if not dates:
        return text
    first, last = min(dates), max(dates)
    if first == last:
        date = _short_date(first)
    else:
        include_year = first.year != last.year
        date = f"{_short_date(first, include_year)}–{_short_date(last, include_year)}"
    return f"{text} · {date}"


def text_left(item, view) -> int:
    """Where the style starts the text of a row, *item* its option (see
    module). Measured on a row of a fixed size: asked for a row's
    height outside a layout, Qt gives an empty one (sizeHintForRow), for
    which Windows 11's style starts the text 6 px further left, and the
    score banner's height came out as another than the one laid out."""
    style = view.style()
    row = QStyleOptionViewItem(item)
    row.rect = QRect(0, 0, 300, 30)
    return (item.rect.left()
            + style.subElementRect(QStyle.SE_ItemViewItemText, row, view).left()
            + style.pixelMetric(QStyle.PM_FocusFrameHMargin, None, view) + 1)


class HeaderDelegate(QStyledItemDelegate):
    """Draws a header row with its instance's art (issue #249), a fight row
    (issues #253, #255 and #375), a run's score banner (issue #357) and an
    Infinite Archive cycle's row (issue #454), see the module, and leaves
    every other row to the style. It keeps no reference to the list: the
    option names the widget."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._measured = (None, {})  # the columns' widths, and what for

    def _widths(self, font) -> dict:
        """fight_columns.slot_widths, measured once for a font."""
        key = (font.key(), percent())
        if self._measured[0] != key:
            self._measured = (key, slot_widths(font))
        return self._measured[1]

    def _least_width(self, option) -> int:
        """The width a fight row needs, its columns and the room around
        them."""
        return (text_left(option, option.widget) - option.rect.left()
                + least_width(self._widths(option.font)) + scaled_px(RIGHT_PAD))

    @staticmethod
    def art_zone(index) -> str:
        """The zone whose art the row at *index* carries; '' for a row that
        is no header, a zone without art, or art turned off."""
        if index.data(KIND_ROLE) != HEADER:
            return ""
        return instance_art.zone_with_art(index.data(ZONE_ROLE))

    def sizeHint(self, option, index):
        size = super().sizeHint(option, index)
        if index.data(KIND_ROLE) == FIGHT:
            size.setWidth(self._least_width(option))
        elif index.data(KIND_ROLE) != HEADER:
            size.setWidth(1)  # cut short rather than widen the list (see the module)
        if self.art_zone(index):
            item = QStyleOptionViewItem(option)
            self.initStyleOption(item, index)
            size.setHeight(instance_art.header_height(size.height(), item.fontMetrics.height()))
        thumb = self.banner_rect(option, index)
        if thumb is not None:
            size.setHeight(thumb.bottom() + 1 - option.rect.top() + banner_thumb.THUMB_GAP)
        return size

    def text_layout(self, option, index) -> list:
        """(column, text, rect, font) for each column a fight row has
        something in, *option* filled in for it (initStyleOption): the text
        as it is drawn, a name cut to its rectangle. The rest is never cut:
        Segoe UI's widths have fractions, and a time in a slot a third of a
        pixel too narrow for it read '19:…'. A figure wider than its slot,
        such as deaths of three digits, is drawn on into the space before
        it."""
        cells = index.data(CELLS_ROLE)
        if cells is None:
            return []
        left = text_left(option, option.widget)
        # The room in view, not the row's: a row is as wide as the widest
        room = (max(option.widget.viewport().width(), self._least_width(option))
                - (left - option.rect.left()) - scaled_px(RIGHT_PAD))
        slots = place(self._widths(option.font), room)
        layout = []
        for column, (x, width) in slots.items():
            text = getattr(cells, column)
            if not text:
                continue
            font = cell_font(option.font, column, cells.boss)
            if column == "name":
                if not cells.result:
                    width = sum(slots["result"]) - x  # on through the empty slot
                text = QFontMetrics(font).elidedText(text, Qt.ElideRight, width)
            layout.append((column, text, QRect(left + x, option.rect.top(), width,
                                               option.rect.height()), font))
        return layout

    @staticmethod
    def _cell_color(palette, column, text, boss) -> QColor:
        """A column's colour (see gui.fight_columns): a kill's and a wipe's
        own, the deaths and a boss's name and dps the text's, the rest
        quiet."""
        dark = palette.color(QPalette.Base).lightness() < 128
        if column == "result":
            own = OUTCOME_COLORS[dark].get(text.split()[0])
            return QColor(own) if own else palette.color(QPalette.Text)
        if column == "dead" or (boss and column in ("name", "mark", "dps")):
            return palette.color(QPalette.Text)
        return QColor(QUIET_COLORS[dark])

    @staticmethod
    def ground(option, index):
        """What the row is drawn on: its block's band, or the list's base."""
        brush = index.data(Qt.BackgroundRole)
        if isinstance(brush, QBrush) and brush.style() != Qt.NoBrush:
            return brush.color()
        return option.palette.color(QPalette.Active, QPalette.Base)

    @staticmethod
    def _mix(base, color, amount):
        return QColor(*(round(a * (1 - amount) + b * amount) for a, b in zip(
            (base.red(), base.green(), base.blue()),
            (color.red(), color.green(), color.blue()))))

    def _paint_fight(self, painter, option, index):
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        view = item.widget
        palette = item.palette
        selected = bool(item.state & QStyle.State_Selected)
        row = QRect(item.rect)
        ground = self.ground(item, index)

        painter.save()
        painter.fillRect(row, ground)
        if item.state & QStyle.State_MouseOver and not selected:
            painter.fillRect(row, self._mix(ground, palette.color(QPalette.Text), HOVER_TINT))
        if selected:
            fill = self._mix(ground, palette.color(QPalette.Highlight), SELECTION_TINT)
            painter.fillRect(row, fill)
            visible_left = max(row.left(), view.viewport().rect().left())
            marker = QRect(visible_left, row.top(), scaled_px(3), row.height())
            painter.fillRect(marker, palette.color(QPalette.Link))
            painter.setPen(QPen(palette.color(QPalette.Link), 1))
            painter.drawRect(row.adjusted(0, 0, -1, -1))
        if item.state & QStyle.State_HasFocus:
            # Just inside the outline, on the marker at the left: further
            # in, it ran through the text in Fusion's rows, 16 px high with
            # their text 3 px in, and made '9:30' of '19:30'
            painter.setPen(QPen(palette.color(QPalette.Text), 1, Qt.DotLine))
            painter.drawRect(row.adjusted(1, 1, -2, -2))

        for column, text, rect, font in self.text_layout(item, index):
            painter.setFont(font)
            painter.setPen(self._cell_color(palette, column, text, index.data(CELLS_ROLE).boss))
            align = Qt.AlignRight if column in RIGHT_ALIGNED else Qt.AlignLeft
            painter.drawText(
                rect, Qt.AlignVCenter | align | Qt.TextSingleLine | Qt.TextDontClip, text)
        painter.restore()

    def banner_rect(self, option, index):
        """Where the score banner of the result row at *index* is drawn,
        under its words; None for any other row and for a banner that is not
        shown (gui.banner_thumb)."""
        path = index.data(BANNER_ROLE)
        view = option.widget
        if not path or not isinstance(view, QAbstractItemView):
            return None
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        left = text_left(item, view)
        # The room beside the vertical scroll bar, there or not: a picture
        # that grew when the bar went brought it back, which shrank the
        # picture, without end at some sizes (the review of PR #361)
        room = view.maximumViewportSize().width() - view.verticalScrollBar().sizeHint().width()
        size = banner_thumb.thumb_size(
            path, room - 2 * (left - option.rect.left()),
            item.fontMetrics.height(), view.devicePixelRatioF(),
            hide_names=getattr(view, "hide_names", False))
        if size is None:
            return None
        words = super().sizeHint(option, index).height()
        return QRect(QPoint(left, option.rect.top() + words), size)

    def _paint_result(self, painter, option, index):
        """A result row with a saved score banner: its words as the style
        draws them, without BANNER_CUE, and the picture under them; the row
        as any other when the picture is not shown."""
        thumb = self.banner_rect(option, index)
        if thumb is None:
            super().paint(painter, option, index)
            return
        words = QStyleOptionViewItem(option)
        self.initStyleOption(words, index)
        words.text = words.text.removesuffix(BANNER_CUE)
        words.rect = QRect(option.rect.topLeft(),
                           QSize(option.rect.width(), thumb.top() - option.rect.top()))
        if words.backgroundBrush.style() != Qt.NoBrush:
            # The block's band, under the picture too
            painter.fillRect(option.rect, words.backgroundBrush)
        view = option.widget
        view.style().drawControl(QStyle.CE_ItemViewItem, words, painter, view)
        if not banner_thumb.paint_thumb(painter, index.data(BANNER_ROLE), thumb):
            # Its file can be read no more: the row goes back to its words
            view.scheduleDelayedItemsLayout()

    def _paint_cycle(self, painter, option, index):
        """A cycle's row in an Infinite Archive block (see the module): its
        words where a row's text starts, in the quiet colour, and a line
        after them to the right edge of the room in view, as a header's art
        is cut to it."""
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        view = item.widget
        row = QRect(item.rect)
        if isinstance(view, QAbstractItemView):
            row.setRight(max(row.right(), view.viewport().width() - 1))
        ground = self.ground(item, index)
        quiet = QColor(QUIET_COLORS[item.palette.color(QPalette.Base).lightness() < 128])
        left = text_left(item, view)
        words = item.fontMetrics.horizontalAdvance(item.text)
        painter.save()
        painter.setClipRect(row, Qt.IntersectClip)
        painter.fillRect(row, ground)
        painter.setFont(item.font)
        painter.setPen(quiet)
        painter.drawText(QRect(left, row.top(), words + 2, row.height()),
                         Qt.AlignVCenter | Qt.AlignLeft | Qt.TextSingleLine, item.text)
        start = left + words + scaled_px(CYCLE_RULE_GAP)
        end = row.right() - scaled_px(RIGHT_PAD)
        if end > start:
            painter.fillRect(QRect(start, row.center().y(), end - start + 1, 1),
                             self._mix(ground, quiet, CYCLE_RULE_MIX))
        painter.restore()

    def paint(self, painter, option, index):
        if index.data(KIND_ROLE) == FIGHT:
            self._paint_fight(painter, option, index)
            return
        if index.data(KIND_ROLE) == CYCLE:
            self._paint_cycle(painter, option, index)
            return
        if index.data(BANNER_ROLE):
            self._paint_result(painter, option, index)
            return
        zone = self.art_zone(index)
        if not zone:
            super().paint(painter, option, index)
            return
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        view = item.widget
        style = view.style() if view is not None else None
        # The row, at least out to the viewport's right edge, which is
        # where the art ends. A list narrower than its text scrolls
        # sideways, and the row's rectangle is then as wide as the widest
        # row and moves with the scroll; art drawn to that edge was mostly
        # off screen, and what showed was the faint start of its fade
        # (the review of PR #258). So the art is cut to the room in view
        row = QRect(item.rect)
        edge = row.right()
        if isinstance(view, QAbstractItemView):
            edge = view.viewport().width() - 1
            row.setRight(max(row.right(), edge))
        # The block's ground: its band, or the list's base colour. Not the
        # option's own base: a header row is not enabled, and its palette
        # answers with the disabled group's, a grey beside the fight rows
        # (#f0f0f0 against #ffffff in the Windows 11 style's light theme)
        ground = (item.backgroundBrush.color() if item.backgroundBrush.style() != Qt.NoBrush
                  else (view.palette() if view is not None else item.palette).color(
                      QPalette.Active, QPalette.Base))
        left = row.left()
        if style is not None:
            left = text_left(item, view)
        title = item.fontMetrics.horizontalAdvance(item.text)
        painter.save()
        painter.setClipRect(row, Qt.IntersectClip)
        painter.fillRect(row, ground)
        # From after the title, or from the viewport's left edge once the
        # title has scrolled out of it, to the viewport's right edge
        in_view = QRect(row)
        in_view.setRight(edge)
        instance_art.paint_header_art(
            painter, zone, max(0, left + title + instance_art.ART_GAP), in_view, ground)
        painter.setFont(item.font)
        painter.setPen(item.palette.brush(QPalette.Text).color())
        painter.drawText(QRect(left, row.top(), title + 2, row.height()),
                         Qt.AlignVCenter | Qt.AlignLeft | Qt.TextSingleLine, item.text)
        painter.restore()


class FightList(QListWidget):
    """The history list: header, fight and result rows (see the module)."""

    # A click on a header, run or result row: its row, whose instance the
    # window shows (instance_of, issue #196)
    instance_requested = Signal(int)
    # A click on the score banner under a run's result: its row (issue #357)
    banner_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName("Fights")
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        # A header row's art (issue #249); the delegate is the list's child
        # and holds nothing of it. The art is cut to the room in view, so a
        # sideways scroll, which Qt does by moving the pixels it has, paints
        # the viewport again
        self.setItemDelegate(HeaderDelegate(self))
        self.horizontalScrollBar().valueChanged.connect(self._repaint_art)
        self._pinned_header = None
        self._pinned_rect = QRect()
        # Whether a button went down on the pinned header, and the header it
        # was then, for the left button's release
        self._pinned_press_active = False
        self._pinned_pressed = None
        self._pinned_check = QTimer(self)
        self._pinned_check.setSingleShot(True)
        self._pinned_check.setInterval(0)
        self._pinned_check.timeout.connect(self._refresh_pinned_header)
        # The inert row a button last went down on, for the left button's
        # release; and whether the pointer shows the hand over one (see the
        # module), for which the viewport follows the pointer with no button
        # down
        self._pressed = None
        self._pressed_banner = False  # on its score banner
        self._hand = False
        # Whether the last click opened an instance or a banner: a
        # double-click it begins is the same gesture (mouseDoubleClickEvent)
        self._opened = False
        self.viewport().setMouseTracking(True)
        # The hand is set again once rows have moved under a pointer that did
        # not, after the batch, on a timer the list owns: once per row added,
        # the look-up laid the whole list out again, and filling the list
        # took the square of its length, 15.7 s for a 915-fight review
        # against 0.14 (the fresh review of PR #208)
        self._hand_check = QTimer(self)
        self._hand_check.setSingleShot(True)
        self._hand_check.setInterval(0)
        self._hand_check.timeout.connect(self._recheck_hand)
        self.verticalScrollBar().valueChanged.connect(self._check_hand_later)
        self.verticalScrollBar().valueChanged.connect(self._check_pinned_later)
        self.model().rowsInserted.connect(self._check_hand_later)
        self.model().rowsRemoved.connect(self._check_hand_later)
        self.model().rowsInserted.connect(self._check_pinned_later)
        self.model().rowsRemoved.connect(self._check_pinned_later)
        self.model().modelReset.connect(self._check_pinned_later)
        self._last_entry = None  # the newest fight, for the next one's block
        self._last_cycle = ""    # its cycle as it is listed (cycle_key)
        self._block = -1
        # Each block's fight rows and run rows, so a block's run rows are
        # redone without a pass over the whole list
        self._block_items: dict[int, list] = {}
        self._block_runs: dict[int, list] = {}
        self._evening_rows: dict[tuple, list] = {}  # by the blocks' block_key
        self._block_cycles: dict[int, list] = {}
        self._block_headers: dict[int, QListWidgetItem] = {}
        self._block_dates: dict[int, dict] = {}
        self._batch = False  # set_fights: one refresh per block at the end
        # The fight history (fight_index.FightIndex, issue #170) the run
        # rows read their best earlier kill from: plain Python, no Qt, and
        # no reference back to the window; None without one
        self.history_index = None
        # The window's Hide names switch, for the (i)'s hover text. A flag,
        # not the window's _names_for: a bound method kept here would tie
        # the window and the list in a reference cycle
        self._hide_names = False
        self._banner_heights = []  # of the rows with a score banner, as laid out
        # Where the list was scrolled to when rows came to its foot under the
        # pointer, to go on to them once it has left (leaveEvent); or None
        self._foot_due = None
        self.current_tooltip = ""  # the hover text last shown, for tests

    @property
    def hide_names(self) -> bool:
        return self._hide_names

    @hide_names.setter
    def hide_names(self, on):
        if bool(on) != self._hide_names:
            self._hide_names = bool(on)
            if self._banner_rows():
                self.refresh_art()  # no score banner is shown with names hidden

    # ---- building ----

    def clear(self):
        super().clear()
        banner_thumb.cache().recheck()
        self._foot_due = None
        self._last_entry = None
        self._last_cycle = ""
        self._block = -1
        self._block_items = {}
        self._block_runs = {}
        self._evening_rows = {}
        self._block_cycles = {}
        self._block_headers = {}
        self._block_dates = {}
        self._pinned_header = None
        self._pinned_rect = QRect()
        self._pinned_pressed = None

    def _track_date(self, entry, block, item):
        """The date of *entry*, on *item*, in its block's count of them, so
        a block's header follows without a pass over the block for each
        fight added."""
        stamp = fight_datetime(getattr(entry, "timestamp", None))
        date = stamp.date() if stamp is not None else None
        before = item.data(DATE_ROLE)
        if date == before:
            # To Qt a date is another value each time, and it laid the whole
            # list out again at every update, 146 ms for 915 fights
            return
        counts = self._block_dates.setdefault(block, {})
        item.setData(DATE_ROLE, date)
        if date is not None:
            counts[date] = counts.get(date, 0) + 1
        if before is not None:
            counts[before] -= 1
            if not counts[before]:
                del counts[before]
        self._block_headers[block].setText(
            _block_header_text(self._block_items[block][0].data(ENTRY_ROLE), counts))

    def set_fights(self, fights):
        """Every row anew for *fights*; none is made current."""
        self.clear()
        self._batch = True
        try:
            for entry in fights:
                self.add_fight(entry)
        finally:
            self._batch = False
        for block in self._block_items:
            self._refresh_runs(block)
        self._refresh_evenings()

    def add_fight(self, entry) -> int:
        """Add *entry* under the last fight, with a header when it opens a
        block, a cycle row when the fight above it is of another cycle of an
        Infinite Archive run (cycle_row_text), and its result row when it
        completed a run; its row."""
        if starts_block(self._last_entry, entry):
            self._block += 1
            self._block_headers[self._block] = self._add_row(
                HEADER, header_text(entry), zone=str(getattr(entry, "zone_id", "") or ""))
            self._last_cycle = ""
        words = cycle_row_text(self._last_cycle, entry)
        if words:
            self._block_cycles.setdefault(self._block, []).append(self._add_row(CYCLE, words))
        self._last_entry, self._last_cycle = entry, cycle_key(entry)
        item = self._add_row(FIGHT, summary_line(entry, death_cue=True, issue_cue=True,
                                                 zone=False), entry)
        if getattr(entry, "trial_result", None):
            self._add_row(RESULT, result_row_text(entry), banner=banner_of(entry))
        self._block_items.setdefault(self._block, []).append(item)
        self._track_date(entry, self._block, item)
        if not self._batch:
            # A run row above it can move down under it, and an evening's
            # out of an earlier block
            self._refresh_runs(self._block)
            if getattr(entry, "pull", None):
                self._refresh_evenings(block_key(entry))
        return self.row(item)

    def update_fight(self, entry):
        """Rewrite *entry*'s row (a late death, a fight the game cut in
        two) and add its result row when the run's result came after it
        was listed; its row, or None when the list does not hold it. The
        engine updates only its newest fight, so a result row never lands
        between two fights of a block."""
        row = self.row_of(entry)
        if row is None:
            return None
        block = self.item(row).data(BLOCK_ROLE)
        if cycle_key(entry) != self.item(row).data(CYCLE_ROLE):
            self._refresh_cycles(block)
            row = self.row_of(entry)
        self.item(row).setText(summary_line(entry, death_cue=True, issue_cue=True, zone=False))
        self.item(row).setData(Qt.AccessibleDescriptionRole, fight_description(entry))
        cells = cells_of(entry)
        if cells != self.item(row).data(CELLS_ROLE):  # another value to Qt, as a date is
            self.item(row).setData(CELLS_ROLE, cells)
        self._track_date(entry, block, self.item(row))
        result = getattr(entry, "trial_result", None)
        at_foot = self._at_foot()  # a run's banner can come after the next fight
        if result:
            # Under the fight, past a run row that may sit there
            below = row + 1
            while self.item(below) is not None and self.item(below).data(KIND_ROLE) == RUN:
                below += 1
            item = self.item(below)
            if item is not None and item.data(KIND_ROLE) == RESULT:
                item.setText(result_row_text(entry))
                item.setData(BANNER_ROLE, banner_of(entry))
            else:
                self._add_row(RESULT, result_row_text(entry), at=below, block=block,
                              banner=banner_of(entry))
        self._refresh_runs(block)
        self._refresh_evenings(block_key(entry))
        if at_foot and self.viewport().underMouse():
            self._foot_due = self.verticalScrollBar().value()
        elif at_foot:
            self._show_foot()
        return self.row_of(entry)

    def _add_row(self, kind, text, entry=None, at=None, block=None, zone="", banner=""):
        item = QListWidgetItem(text)
        item.setData(ENTRY_ROLE, entry)
        item.setData(KIND_ROLE, kind)
        item.setData(BLOCK_ROLE, self._block if block is None else block)
        if kind == HEADER:
            item.setData(ZONE_ROLE, zone)
        if banner:
            item.setData(BANNER_ROLE, banner)
        if kind == FIGHT:
            item.setData(Qt.AccessibleDescriptionRole, fight_description(entry))
            item.setData(CELLS_ROLE, cells_of(entry))
            item.setData(DATE_ROLE, None)
            item.setData(CYCLE_ROLE, cycle_key(entry))
        else:
            item.setFlags(Qt.NoItemFlags)
            item.setData(Qt.AccessibleDescriptionRole, INSTANCE_DESCRIPTION)
        self._style(item)
        if at is None:
            self.addItem(item)
        else:
            self.insertItem(at, item)
        return item

    def refresh_all_runs(self):
        """Every block's run rows anew (after the fight history grew)."""
        for block in list(self._block_items):
            self._refresh_runs(block)

    def _refresh_runs(self, block):
        """The block's run rows anew, each straight under its run's last
        fight (pull_outcome.runs). The words a fight row owes to later
        fights ('Cut', 'group went on') are on its pull, set by the engine,
        which sends the fight again when they change."""
        items = self._block_items.get(block) or []
        for item in self._block_runs.pop(block, []):
            row = self.row(item)
            if row >= 0:
                self.takeItem(row)
        by_entry = {id(item.data(ENTRY_ROLE)): item for item in items}
        made = []
        for run in runs([item.data(ENTRY_ROLE) for item in items]):
            if len(run) < 2:
                continue
            last = by_entry.get(id(run[-1][-1]))
            if last is None:
                continue
            item = self._add_row(RUN, run_text(run, self.history_index), at=self.row(last) + 1,
                                 block=block)
            item.setData(RUN_ROLE, run)
            item.setData(Qt.AccessibleDescriptionRole,
                         f"{run_description(run)}. {INSTANCE_DESCRIPTION}")
            made.append(item)
        if made:
            self._block_runs[block] = made

    def _refresh_evenings(self, trial=None):
        """The rows that count a boss's pulls over an evening's instances
        anew (evening_pulls), each under the boss's latest pull and its
        block's own run row: those of the blocks of *trial* (their
        block_key), or with None every one."""
        gone = [item for key in ([trial] if trial else list(self._evening_rows))
                for item in self._evening_rows.pop(key, [])]
        # A row can leave a block above the fights in view, which stay put.
        # Asked of a list on screen alone: asking lays the rows out, too
        # early for one still being filled
        top = self.itemAt(0, 0) if gone and self.isVisible() else None
        while top is not None and top in gone:
            top = self.item(self.row(top) + 1)
        was = self.visualItemRect(top).top() if top is not None else 0
        for item in gone:
            self.takeItem(self.row(item))
        items = {id(item.data(ENTRY_ROLE)): item for block in self._block_items.values()
                 if trial in (None, block_key(block[0].data(ENTRY_ROLE))) for item in block}
        for evening in evenings([item.data(ENTRY_ROLE) for item in items.values()]):
            for tally in tallies(evening):
                last = tally[-1][-1]
                block = items[id(last)].data(BLOCK_ROLE)
                run = next(run for run in runs([item.data(ENTRY_ROLE)
                                                for item in self._block_items[block]])
                           if any(fight is last for pull in run for fight in pull))
                at = self.row(items[id(last)]) + 1
                if self.item(at) is not None and self.item(at).data(KIND_ROLE) == RUN:
                    at += 1
                line = tally_text(tally)
                item = self._add_row(RUN, line, at=at, block=block)
                item.setData(RUN_ROLE, run)
                item.setData(TALLY_ROLE, tally)
                item.setData(Qt.AccessibleDescriptionRole,
                             f"{run_description(tally, line)}. {INSTANCE_DESCRIPTION}")
                self._evening_rows.setdefault(block_key(last), []).append(item)
        moved = self.visualItemRect(top).top() - was if top is not None else 0
        if moved:
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() + moved)

    def _refresh_cycles(self, block):
        """The block's cycle rows anew, each above the first fight of its
        cycle, after a fight was sent again in another cycle than it is
        listed in (see the module)."""
        for item in self._block_cycles.pop(block, []):
            row = self.row(item)
            if row >= 0:
                self.takeItem(row)
        made, before = [], ""
        for item in self._block_items.get(block) or []:
            entry = item.data(ENTRY_ROLE)
            words = cycle_row_text(before, entry)
            if words:
                made.append(self._add_row(CYCLE, words, at=self.row(item), block=block))
            before = cycle_key(entry)
            if item.data(CYCLE_ROLE) != before:
                item.setData(CYCLE_ROLE, before)
        if made:
            self._block_cycles[block] = made
        if block == self._block:
            self._last_cycle = before

    # ---- looking up ----

    def entry_at(self, row):
        """The fight on *row*; None for a header or result row, or none."""
        item = self.item(row) if row is not None and row >= 0 else None
        return item.data(ENTRY_ROLE) if item is not None else None

    def current_entry(self):
        return self.entry_at(self.currentRow())

    def row_of(self, entry):
        """*entry*'s row, looked for from the end; None when not listed."""
        for row in range(self.count() - 1, -1, -1):
            if self.item(row).data(ENTRY_ROLE) is entry:
                return row
        return None

    def _fight_rows(self) -> list:
        return [row for row in range(self.count())
                if self.item(row).data(KIND_ROLE) == FIGHT]

    def fight_count(self) -> int:
        return len(self._fight_rows())

    def fight_entries(self) -> list:
        """The listed fights, in the list's order."""
        return [self.item(row).data(ENTRY_ROLE) for row in self._fight_rows()]

    def fight_groups(self) -> list:
        """The listed fights by block, in the list's order: (its title,
        [its fights]) each, as the positions window's picker lists them
        (#452). The title is the words of the block's header. The picker
        shows no fight beside it, so where several blocks have the same
        words, an evening's new instances of one trial, each has the time
        its first fight began as well."""
        groups = [(self._block_headers[block].text(), [item.data(ENTRY_ROLE) for item in items])
                  for block, items in self._block_items.items() if items]
        shared = Counter(title for title, _fights in groups)
        out = []
        for title, fights in groups:
            start = fight_datetime(fights[0].timestamp) if shared[title] > 1 else None
            out.append((f"{title} · from {start:%H:%M}" if start else title, fights))
        return out

    def fight_item(self, index):
        """The row item of the *index*-th fight (0 first), or None."""
        rows = self._fight_rows()
        return self.item(rows[index]) if -len(rows) <= index < len(rows) else None

    def select_fight(self, index):
        """Make the *index*-th fight (0 first, -1 last) current."""
        rows = self._fight_rows()
        if -len(rows) <= index < len(rows):
            self.setCurrentRow(rows[index])

    def select_newest(self):
        """Make the newest fight current and show what is under it, the
        run's result and its score banner (see the module)."""
        self.select_fight(-1)
        self._show_foot()

    def _at_foot(self) -> bool:
        """Whether the reader is at the list's foot: the newest fight is
        current, and the list is scrolled to its end. The scroll bar tells,
        not the last row's place: a new text size or the Hide names switch
        has changed that row's height by the time this asks."""
        bar = self.verticalScrollBar()
        return (self._last_entry is not None and self.current_entry() is self._last_entry
                and bar.value() == bar.maximum())

    def _show_foot(self):
        """Scroll on to the last row, as far as keeps the current fight in
        view."""
        self._foot_due = None
        if self.currentItem() is not None:
            self.scrollToItem(self.item(self.count() - 1))
            self.scrollToItem(self.currentItem())

    def _banner_rows(self) -> list:
        return [row for row in range(self.count()) if self.item(row).data(BANNER_ROLE)]

    def select_entry(self, entry):
        row = self.row_of(entry)
        if row is not None:
            self.setCurrentRow(row)

    def current_fight_index(self) -> int:
        """The current fight's place among the fights, -1 for none."""
        rows = self._fight_rows()
        row = self.currentRow()
        return rows.index(row) if row in rows else -1

    def block_of(self, entry) -> list:
        """The fights of *entry*'s block, in order; [] when it is not
        listed."""
        row = self.row_of(entry)
        if row is None:
            return []
        items = self._block_items.get(self.item(row).data(BLOCK_ROLE)) or []
        return [item.data(ENTRY_ROLE) for item in items]

    def instance_of(self, row, shown=None):
        """What a click on the header, cycle, run or result row *row* opens on the
        Instance tab (issue #196), as (the fight to select, the run to open
        the page at); the run is None for the page's top, and the whole is
        None for a fight row or no row. The fight on screen, *shown*, stays
        when it is in the row's block, or for a run row in its run; else it
        is the block's last fight, which a result row's fight is (a block
        ends at a completed run), the run's last pull, or for a cycle row
        the fight under it, its cycle's first (see the module)."""
        item = self.item(row) if row is not None and row >= 0 else None
        if item is None or item.data(KIND_ROLE) == FIGHT:
            return None
        if item.data(KIND_ROLE) == RUN:
            run = item.data(RUN_ROLE)
            fights = [fight for pull in run for fight in pull]
            return (shown if any(fight is shown for fight in fights) else fights[-1]), run
        fights = [each.data(ENTRY_ROLE)
                  for each in self._block_items.get(item.data(BLOCK_ROLE)) or []]
        if not fights:
            return None
        if any(fight is shown for fight in fights):
            return shown, None
        under = self.entry_at(row + 1) if item.data(KIND_ROLE) == CYCLE else None
        return (under or fights[-1]), None

    # ---- keys ----

    def moveCursor(self, action, modifiers):
        """Qt's own move, then on to the nearest fight when it lands on a
        header or result row: the arrows skip them already, Home, End and
        the page keys do not. A key that moves up looks up first.

        With no fight current, as through a Settings replay until its
        fights are in (MainWindow._on_monitoring_restarting), Qt starts
        every key at the first fight, and End took a reader following the
        live log to the oldest. End, the page keys and the keys that move
        up go to the newest instead; Home, Down and Next keep the first."""
        if not self.currentIndex().isValid() and action in (
                QAbstractItemView.MoveEnd, QAbstractItemView.MovePageDown,
                QAbstractItemView.MoveUp, QAbstractItemView.MovePrevious,
                QAbstractItemView.MovePageUp):
            rows = self._fight_rows()
            if rows:
                return self.model().index(rows[-1], 0)
        index = super().moveCursor(action, modifiers)
        if index == self.currentIndex() and action in (
                QAbstractItemView.MovePageDown, QAbstractItemView.MovePageUp):
            # A page with no other fight on it, in a list little higher than
            # a score banner and the next header: the next fight
            index = super().moveCursor(
                QAbstractItemView.MoveDown if action == QAbstractItemView.MovePageDown
                else QAbstractItemView.MoveUp, modifiers)
        if not index.isValid() or index.flags() & Qt.ItemIsEnabled:
            return index
        up = action in (QAbstractItemView.MoveUp, QAbstractItemView.MovePrevious,
                        QAbstractItemView.MovePageUp, QAbstractItemView.MoveHome)
        row = index.row()
        for step in ((-1, 1) if up else (1, -1)):
            near = row + step
            while 0 <= near < self.count():
                if self.item(near).data(KIND_ROLE) == FIGHT:
                    return self.model().index(near, 0)
                near += step
        return self.currentIndex()

    def keyPressEvent(self, event):
        """Qt's own, and the newest fight's result with it when a key that
        goes down reaches that fight or is pressed on it: no key lands on
        the rows under it (see the module)."""
        super().keyPressEvent(event)
        if (event.key() in (Qt.Key_Down, Qt.Key_PageDown, Qt.Key_End)
                and self.current_entry() is self._last_entry):
            self._show_foot()

    # ---- the instance (issue #196) and the score banner (issue #357) ----

    def _inert_at(self, pos):
        """The header, cycle, run or result row at *pos* in the viewport, or
        None."""
        if self._pinned_rect.contains(pos):
            return self._pinned_header
        item = self.itemAt(pos)
        return item if item is not None and item.data(KIND_ROLE) != FIGHT else None

    def banner_rect(self, item):
        """Where *item*'s score banner is drawn, in viewport coordinates;
        None on a row that shows none."""
        if item is None or not item.data(BANNER_ROLE):
            return None
        option = QStyleOptionViewItem()
        self.initViewItemOption(option)
        option.rect = self.visualItemRect(item)
        return self.itemDelegate().banner_rect(option, self.indexFromItem(item))

    def _on_banner(self, item, pos) -> bool:
        rect = self.banner_rect(item)
        return rect is not None and rect.contains(pos)

    def mousePressEvent(self, event):
        pos = event.position().toPoint()
        self._pinned_press_active = self._pinned_rect.contains(pos)
        if self._pinned_press_active:
            self._pinned_pressed = (
                self._pinned_header if event.button() == Qt.LeftButton else None
            )
            self._pressed = None
            self._opened = False
            event.accept()
            return
        self._pinned_pressed = None
        # The inert row the button went down on, for its release: a click of
        # its own, which no double-click follows yet
        self._pressed = self._inert_at(pos)
        self._pressed_banner = self._on_banner(self._pressed, pos)
        self._opened = False
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """The left button let go over the inert row it went down on: that
        row's instance, or its score banner when both were on the picture
        (see the module); neither when one was."""
        pos = event.position().toPoint()
        if self._pinned_press_active:
            # Qt never heard of the press (mousePressEvent)
            pressed, self._pinned_pressed = self._pinned_pressed, None
            self._pinned_press_active = False
            self._opened = (pressed is not None and event.button() == Qt.LeftButton
                            and pressed is self._pinned_header and self._pinned_rect.contains(pos))
            event.accept()
            if self._opened:
                self.instance_requested.emit(self.row(pressed))
            return
        pressed, self._pressed = self._pressed, None
        super().mouseReleaseEvent(event)
        if (pressed is not None and event.button() == Qt.LeftButton
                and self._inert_at(pos) is pressed
                and self._on_banner(pressed, pos) == self._pressed_banner):
            self._opened = True
            wanted = self.banner_requested if self._pressed_banner else self.instance_requested
            wanted.emit(self.row(pressed))

    def mouseDoubleClickEvent(self, event):
        # The double-click a click on an inert row began is that click's
        # (see the module): it opens nothing more and selects nothing
        if (self._opened or self._pinned_rect.contains(event.position().toPoint())
                or self._inert_at(event.position().toPoint()) is not None):
            self._pressed = None
            self._opened = False
            self._pinned_pressed = None
            self._pinned_press_active = False
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _set_hand(self, pos):
        """The pointing hand while the pointer, at *pos* in the viewport, is
        over an inert row, which a click opens."""
        hand = self._inert_at(pos) is not None
        if hand != self._hand:
            self._hand = hand
            if hand:
                self.viewport().setCursor(Qt.PointingHandCursor)
            else:
                self.viewport().unsetCursor()

    def mouseMoveEvent(self, event):
        self._set_hand(event.position().toPoint())
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        if (self._foot_due is not None and self.current_entry() is self._last_entry
                and self.verticalScrollBar().value() == self._foot_due):
            self._show_foot()
        self._foot_due = None

    def _check_hand_later(self, *_):
        self._hand_check.start()

    def _recheck_hand(self):
        # The rows moved under a pointer that did not
        self._set_hand(self.viewport().mapFromGlobal(QCursor.pos()))

    def _check_pinned_later(self, *_):
        self._pinned_check.start()

    def _refresh_pinned_header(self):
        """Which header is drawn at the list's top edge, and where: that of
        the block of the row there, while its own is cut off or out of view
        (see the module)."""
        width = self.viewport().width()
        top = self.itemAt(QPoint(min(2, max(0, width - 1)), 0))
        header = self._block_headers.get(top.data(BLOCK_ROLE)) if top is not None else None
        rect = QRect()
        if header is not None:
            own = self.visualItemRect(header)
            if own.top() < 0:
                rect = QRect(0, 0, width, own.height())
                following = self._block_headers.get(top.data(BLOCK_ROLE) + 1)
                if following is not None:
                    rect.moveTop(min(0, self.visualItemRect(following).top() - own.height()))
            else:
                header = None
        changed = header is not self._pinned_header or rect != self._pinned_rect
        self._pinned_header = header
        self._pinned_rect = rect
        if changed:
            self._check_hand_later()  # it came or went under a pointer that did not move
            self.viewport().update()

    def scrollContentsBy(self, dx, dy):
        """Qt scrolls by moving the pixels it has, the pinned header's with
        them, so what the header was on and is on is painted again: not the
        whole list, which took six times as long as a scroll without it."""
        super().scrollContentsBy(dx, dy)
        if self._pinned_rect.isValid():
            self.viewport().update(0, 0, self.viewport().width(),
                                   self._pinned_rect.bottom() + 1 + abs(dy))

    def scrollTo(self, index, hint=QAbstractItemView.EnsureVisible):
        """Qt's own, and a fight clear of the pinned header with it (see
        the module), as far as the list has the height for both."""
        super().scrollTo(index, hint)
        item = self.itemFromIndex(index)
        header = (self._block_headers.get(item.data(BLOCK_ROLE))
                  if item is not None and item.data(KIND_ROLE) == FIGHT else None)
        if header is None:
            return
        rect = self.visualItemRect(item)
        room = min(self.visualItemRect(header).height(), self.viewport().height() - rect.height())
        if rect.top() < room:
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() + rect.top() - room)

    def paintEvent(self, event):
        """The rows, then the pinned header over them."""
        super().paintEvent(event)
        self._refresh_pinned_header()
        if self._pinned_header is None or not self._pinned_rect.isValid():
            return
        option = QStyleOptionViewItem()
        self.initViewItemOption(option)
        index = self.indexFromItem(self._pinned_header)
        option.rect = self._pinned_rect
        delegate = self.itemDelegate()
        delegate.initStyleOption(option, index)
        painter = QPainter(self.viewport())
        # The style draws nothing behind a row without a band, and the fight
        # under the pinned header showed through it
        painter.fillRect(self._pinned_rect, delegate.ground(option, index))
        delegate.paint(painter, option, index)
        painter.end()

    def focusInEvent(self, event):
        """Taking the focus never makes a fight current. Qt makes the first
        row current when a list with none takes the focus, unless a current
        index was set since its model was last reset (the view's private
        currentIndexSet, probed on PySide6 6.12), so none is set first,
        whatever emptied or reset the list. Otherwise an Alt+Tab back
        during a Settings replay would pick the oldest fight for the reader
        (MainWindow._on_monitoring_restarting, issue #196)."""
        if not self.currentIndex().isValid():
            self.setCurrentIndex(QModelIndex())
        super().focusInEvent(event)

    # ---- the hover texts ----

    def _option_of(self, item):
        """*item*'s row as the view draws it, its rectangle in viewport
        coordinates: the sideways scroll is in it."""
        option = QStyleOptionViewItem()
        self.initViewItemOption(option)
        option.rect = self.visualItemRect(item)
        self.itemDelegate().initStyleOption(option, self.indexFromItem(item))
        return option

    def cells(self, row) -> list:
        """(column, text, rect, font) for what fight row *row* draws, in
        viewport coordinates (HeaderDelegate.text_layout); [] for another
        row."""
        item = self.item(row) if row is not None and row >= 0 else None
        if item is None or item.data(KIND_ROLE) != FIGHT:
            return []
        return self.itemDelegate().text_layout(self._option_of(item), self.indexFromItem(item))

    def issues_mark_rect(self, row):
        """Where *row*'s (i) is drawn, in viewport coordinates; None on a
        row without one."""
        return next((rect for column, _text, rect, _font in self.cells(row)
                     if column == "mark"), None)

    def _fight_hover(self, row, pos):
        """(hover text, the band it belongs to) at *pos* on fight row *row*;
        ('', None) where it has none."""
        entry = self.entry_at(row)
        for column, text, rect, _font in self.cells(row):
            band = rect.adjusted(-MARK_SLACK, 0, MARK_SLACK, 0)
            if not band.contains(pos):
                continue
            if column == "mark":
                return fight_issues_tooltip(entry, NameMask.for_entry(entry, self.hide_names)), band
            if column == "time":
                return time_hover(entry), band
            if column == "dps":
                return dps_hover(entry), band
            whole = {"name": entry.boss_name,
                     "result": fight_outcome_text(entry)}.get(column, text)
            return (plain_tip(whole) if whole != text else ""), band
        return "", None

    def _cut_short(self, item) -> bool:
        """Whether a run or result row's line is not all in view: the style
        ends it in '…', or the list's edge cuts it where a wide header has
        made every row as wide as itself."""
        option = self._option_of(item)
        text = option.text
        if self.banner_rect(item) is not None:
            text = text.removesuffix(BANNER_CUE)
        style = self.style()
        margin = style.pixelMetric(QStyle.PM_FocusFrameHMargin, None, self) + 1
        rect = style.subElementRect(QStyle.SE_ItemViewItemText, option, self).adjusted(
            margin, 0, -margin, 0)
        end = rect.left() + option.fontMetrics.horizontalAdvance(text)
        return rect.left() < 0 or end > min(rect.right() + 1, self.viewport().width())

    def viewportEvent(self, event):
        """The hover text of the column under the pointer on a fight row
        (_fight_hover), a run row's over the row, BANNER_HOVER over a score
        banner, and INSTANCE_CUE over the rest of a header or result row,
        under the line of one cut short; nothing anywhere else: the rows
        carry no tooltip of their own (see the module)."""
        if event.type() != QEvent.ToolTip:
            return super().viewportEvent(event)
        pos = event.pos()
        if self._pinned_rect.contains(pos):
            self.current_tooltip = INSTANCE_CUE
            QToolTip.showText(event.globalPos(), INSTANCE_CUE,
                              self.viewport(), self._pinned_rect)
            return True
        item = self.itemAt(pos)
        text, band = "", None
        if item is None:
            pass
        elif item.data(KIND_ROLE) == FIGHT:
            text, band = self._fight_hover(self.row(item), pos)
        elif item.data(KIND_ROLE) == RUN:
            # A run row: its line, the first deaths, the killers and
            # who spent longest dead (pull_outcome), and what a click opens
            band = self.visualItemRect(item)
            text = plain_tip(
                f"{run_tooltip(tally_of(item), self.hide_names, item.text())}\n"
                f"{INSTANCE_CUE}")
        elif self._on_banner(item, pos):
            band = self.banner_rect(item)
            text = BANNER_HOVER
        else:
            band = self.visualItemRect(item)  # a header or result row
            text = INSTANCE_CUE
            if item.data(KIND_ROLE) == RESULT and self._cut_short(item):
                text = plain_tip(f"{item.text()}\n{INSTANCE_CUE}")
            banner = self.banner_rect(item)
            if banner is not None and pos.y() < banner.top():
                band.setBottom(banner.top() - 1)  # another line over the picture
        self.current_tooltip = text
        if text:
            QToolTip.showText(event.globalPos(), text, self.viewport(), band)
        else:
            QToolTip.hideText()
        return True

    # ---- look ----

    def _style(self, item):
        palette = self.palette()
        if item.data(BLOCK_ROLE) % 2:
            item.setBackground(QBrush(band_color(palette.color(QPalette.Base),
                                                 palette.color(QPalette.Text))))
        else:
            item.setBackground(QBrush())
        if item.data(KIND_ROLE) != FIGHT:
            # Not greyed out as a disabled row would be
            item.setForeground(QBrush(palette.color(QPalette.Text)))
        if item.data(KIND_ROLE) == HEADER:
            font = QFont(self.font())
            font.setBold(True)
            item.setFont(font)
        elif item.data(KIND_ROLE) == RUN:
            font = QFont(self.font())
            font.setItalic(True)
            item.setFont(font)

    def restyle(self):
        for row in range(self.count()):
            self._style(self.item(row))

    def refresh_art(self):
        """The rows laid out and drawn again: the headers' art was turned on
        or off, or their height follows a new font (issue #249)."""
        at_foot = self._at_foot()
        banner_thumb.cache().recheck()
        self.scheduleDelayedItemsLayout()
        self._check_pinned_later()
        self.viewport().update()
        if at_foot:
            self._show_foot()

    def _repaint_art(self, *_):
        self.viewport().update()

    def _banner_row_heights(self) -> list:
        return [self.sizeHintForRow(row) for row in self._banner_rows()]

    def doItemsLayout(self):
        super().doItemsLayout()
        self._banner_heights = self._banner_row_heights()

    def resizeEvent(self, event):
        # Asked before Qt moves the scroll bar's end; not with rows waiting
        # for the pointer to leave
        at_foot = self._foot_due is None and self._at_foot()
        super().resizeEvent(event)
        self._check_pinned_later()
        # A header's art is cut to the room after its title, and a score
        # banner gets less high in a list narrower than it. Laying out a
        # 900-fight review at each step of a dragged splitter took 53 ms
        # against 13, so only when a banner's row did change height
        self._repaint_art()
        if self._banner_row_heights() != self._banner_heights:
            self.scheduleDelayedItemsLayout()
        if at_foot:
            self._show_foot()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.PaletteChange, QEvent.FontChange):
            self.restyle()
            self.refresh_art()
