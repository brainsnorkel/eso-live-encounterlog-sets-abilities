"""
The fight list: the session's fights in blocks, one per instance.

Design (issue #129): the fights fought one after another in the same
instance form a block. A header row above it names the zone and its
difficulty, so the fight rows leave the zone out; when the block ended a
trial or an arena, an inert row under its last fight gives the run's
result (trial_result: vitality, score, time); and the blocks lie on
alternate backgrounds, a faint band and none, so neighbours stand apart.

A new block starts at a fight in another zone or at another difficulty
than the fight before, or at the first fight after a completed run, even
in the same zone. A wipe and a walk back in through the same door keep the
block: the zone and difficulty are the same and no run was completed. The
zone is told by its id (a solo dungeon shares its name with the group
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

The (i) on a fight row (issue #147): hovering it shows who in that fight
has a possible build issue and what (fight_render.fight_issues_tooltip),
so a session's flagged fights can be read without selecting each one and
looking for the marks on the pane's rows. The row is plain text, so the
mark has no anchor of its own: viewportEvent takes the ToolTip event and
works out where the mark is drawn (issues_mark_rect), the way the style
lays the row out: the style's text rectangle, the margin every style keeps
inside it, then the width of the text before the mark. The text rectangle
matters: Windows 11's style starts it 6 px in, leaving room for its
selection bar, where Fusion and windowsvista start at the row's edge
(measured 2026-10-31 on all three and offscreen, the mark's first painted
column within a pixel of the computed one). The pointer gets MARK_SLACK
pixels either side, and the tooltip closes once it leaves that band. The
rest of a row shows no tooltip, as before. The text is built at hover
time from the hovered row's own fight, usually not the one on screen,
with the window's Hide names switch (hide_names), so it follows the switch
without a rebuild. A screen reader hears the mark as the
row's description (fight_render.issues_description), which names nobody.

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
"""

from datetime import datetime

from PySide6.QtCore import QEvent, QModelIndex, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QCursor, QFont, QFontMetrics, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QListWidget,
    QListWidgetItem,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolTip,
)

from fight_blocks import header_text, starts_block
from fight_index import fmt_dps, run_best_kill
from gui import instance_art
from gui.fight_render import (
    ISSUES_LIST_CUE,
    fight_issues_tooltip,
    issues_description,
    muted_color,
    summary_line,
    summary_line_parts,
)
from gui.keys import key_text
from gui.name_mask import NameMask
from pull_outcome import run_details, run_summary, runs
from gui.text_size import scaled_px
from trial_result import result_text

# Item data: the fight's FightHistoryEntry (None on a header or result
# row), the row's kind, the block's number, on a run row the run
# (pull_outcome.runs), and on a header row its block's zone id, '' for none
ENTRY_ROLE = Qt.UserRole
KIND_ROLE = Qt.UserRole + 1
BLOCK_ROLE = Qt.UserRole + 2
RUN_ROLE = Qt.UserRole + 3
ZONE_ROLE = Qt.UserRole + 4
MULTI_DATE_ROLE = Qt.UserRole + 5
DATE_ROLE = Qt.UserRole + 6

HEADER, FIGHT, RESULT, RUN = "header", "fight", "result", "run"

# How far a band's background is from the list's base colour, towards its
# text colour
BAND_MIX = 0.07

# Pixels either side of the (i) that still count as over it
MARK_SLACK = 3
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SELECTION_TINT = 0.08
OUTCOME_COLORS = {
    False: {"Kill": "#1b5e20", "Wipe": "#b71c1c"},
    True: {"Kill": "#81c784", "Wipe": "#ef9a9a"},
}

# A header, run or result row's hover line, and what a screen reader hears
# for it: a click on one opens the Instance tab (issue #196)
INSTANCE_CUE = f"Click for the instance ({key_text('Alt+I')})"
INSTANCE_DESCRIPTION = f"{key_text('Alt+I')} opens the instance"

def run_text(run, index=None) -> str:
    """A run row's line: the run's summary, and the best earlier kill of
    the boss with this roster from the fight history when there is one
    (fight_index.run_best_kill, issue #170)."""
    text = run_summary(run)
    best = run_best_kill(index, run)
    if best:
        text += f", best kill with this roster {fmt_dps(best)}"
    return text


def run_tooltip(run, hide_names: bool = False) -> str:
    """A run row's hover text: its summary and the details under it."""
    entries = [fight for pull in run for fight in pull]
    names = NameMask.for_entries(entries, hide_names)
    return "\n".join([run_summary(run)] + run_details(run, names, longest_dead=True))


def run_description(run) -> str:
    """What a screen reader hears for a run row: the summary, the first
    deaths and the killers, naming no player."""
    entries = [fight for pull in run for fight in pull]
    return ". ".join([run_summary(run)] + run_details(run, NameMask.for_entries(entries, True)))


def result_row_text(entry) -> str:
    """The result row's text, with a cue when the run's score banner was
    captured from the screen (issue #167)."""
    text = result_text(entry.trial_result)
    return f"{text} · banner" if getattr(entry, "banner_path", None) else text


def band_color(base: QColor, text: QColor) -> QColor:
    """*base* moved BAND_MIX of the way towards *text*."""
    def mix(a, b):
        return round(a + (b - a) * BAND_MIX)
    return QColor(mix(base.red(), text.red()), mix(base.green(), text.green()),
                  mix(base.blue(), text.blue()))


def fight_datetime(value) -> datetime | None:
    """Parse the fight list's local timestamp, or None for a legacy value."""
    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return None


def _short_date(value: datetime, include_year=False) -> str:
    text = f"{value.day} {MONTHS[value.month - 1]}"
    return f"{text} {value.year}" if include_year else text


def _block_header_text(entry, dates) -> str:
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


class HeaderDelegate(QStyledItemDelegate):
    """Draws instance headers and fight rows while leaving other rows to
    the style. It keeps no reference to the list: the option names it."""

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
            item = QStyleOptionViewItem(option)
            self.initStyleOption(item, index)
            item.rect = QRect(0, 0, max(size.width(), 1), size.height())
            layout = self.text_layout(item, index)
            right = max((rect.right() for _, _, rect, _ in layout), default=0)
            size.setWidth(max(size.width(), right + 8))
        if self.art_zone(index):
            item = QStyleOptionViewItem(option)
            self.initStyleOption(item, index)
            size.setHeight(instance_art.header_height(size.height(), item.fontMetrics.height()))
        return size

    @staticmethod
    def _fight_parts(index):
        entry = index.data(ENTRY_ROLE)
        if entry is None:
            return [("plain", str(index.data(Qt.DisplayRole) or ""))]
        multi_date = bool(index.data(MULTI_DATE_ROLE))
        parts = summary_line_parts(entry, death_cue=True, issue_cue=True, zone=False)
        if " · ".join(text for _, text in parts) != index.data(Qt.DisplayRole):
            return [("plain", str(index.data(Qt.DisplayRole) or ""))]
        shown = []
        for kind, text in parts:
            if kind == "timestamp":
                stamp = fight_datetime(text)
                if stamp is not None:
                    time = stamp.strftime("%H:%M:%S")
                    text = f"{_short_date(stamp)} {time}" if multi_date else time
            shown.append((kind, text))
        return shown

    @staticmethod
    def _part_font(font, kind):
        part = QFont(font)
        if kind == "boss":
            part.setWeight(QFont.DemiBold)
        elif kind == "outcome":
            part.setBold(True)
        return part

    def text_layout(self, option, index):
        """(kind, text, rect, font) for the visible row, including separators."""
        view = option.widget
        style = view.style()
        text_rect = style.subElementRect(QStyle.SE_ItemViewItemText, option, view)
        x = text_rect.left() + style.pixelMetric(QStyle.PM_FocusFrameHMargin, None, view) + 1
        parts = self._fight_parts(index)
        layout = []
        for i, (kind, text) in enumerate(parts):
            font = self._part_font(option.font, kind)
            width = QFontMetrics(font).horizontalAdvance(text)
            layout.append((kind, text, QRect(x, option.rect.top(), width, option.rect.height()), font))
            x += width
            if i + 1 < len(parts):
                separator = " · "
                sep_width = option.fontMetrics.horizontalAdvance(separator)
                layout.append(("separator", separator,
                               QRect(x, option.rect.top(), sep_width, option.rect.height()),
                               option.font))
                x += sep_width
        return layout

    @staticmethod
    def _ground(option, index):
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
        dark = palette.color(QPalette.Base).lightness() < 128
        selected = bool(item.state & QStyle.State_Selected)
        row = QRect(item.rect)
        ground = self._ground(item, index)

        painter.save()
        painter.fillRect(row, ground)
        if selected:
            fill = self._mix(ground, palette.color(QPalette.Highlight), SELECTION_TINT)
            painter.fillRect(row, fill)
            visible_left = max(row.left(), view.viewport().rect().left())
            marker = QRect(visible_left, row.top(), scaled_px(3), row.height())
            painter.fillRect(marker, palette.color(QPalette.Link))
            painter.setPen(QPen(palette.color(QPalette.Link), 1))
            painter.drawRect(row.adjusted(0, 0, -1, -1))
        if item.state & QStyle.State_HasFocus:
            painter.setPen(QPen(palette.color(QPalette.Text), 1, Qt.DotLine))
            painter.drawRect(row.adjusted(scaled_px(5), 2, -scaled_px(2), -3))

        for kind, text, rect, font in self.text_layout(item, index):
            if kind in ("detail", "timestamp", "separator"):
                color = QColor(muted_color(dark))
            elif kind == "outcome" and text.startswith(("Kill", "Wipe")):
                status = "Kill" if text.startswith("Kill") else "Wipe"
                color = QColor(OUTCOME_COLORS[dark][status])
            else:
                color = palette.color(QPalette.Text)
            painter.setFont(font)
            painter.setPen(color)
            painter.drawText(rect, Qt.AlignVCenter | Qt.AlignLeft | Qt.TextSingleLine, text)
        painter.restore()

    def paint(self, painter, option, index):
        if index.data(KIND_ROLE) == FIGHT:
            self._paint_fight(painter, option, index)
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
            # Where the style starts a row's text (see issues_mark_rect)
            left = (style.subElementRect(QStyle.SE_ItemViewItemText, item, view).left()
                    + style.pixelMetric(QStyle.PM_FocusFrameHMargin, None, view) + 1)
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
        self._hand = False
        # Whether the last click opened an instance: a double-click it
        # begins is the same gesture (mouseDoubleClickEvent)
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
        self.currentRowChanged.connect(self._ensure_current_visible)
        self._last_entry = None  # the newest fight, for the next one's block
        self._block = -1
        # Each block's fight rows and run rows, so a block's run rows are
        # redone without a pass over the whole list
        self._block_items: dict[int, list] = {}
        self._block_runs: dict[int, list] = {}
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
        self.hide_names = False
        self.current_tooltip = ""  # the hover text last shown, for tests

    # ---- building ----

    def clear(self):
        super().clear()
        self._last_entry = None
        self._block = -1
        self._block_items = {}
        self._block_runs = {}
        self._block_headers = {}
        self._block_dates = {}
        self._pinned_header = None
        self._pinned_rect = QRect()

    def _refresh_block_header(self, block):
        header = self._block_headers.get(block)
        items = self._block_items.get(block) or []
        if header is not None and items:
            dates = self._block_dates.get(block) or {}
            header.setText(_block_header_text(items[0].data(ENTRY_ROLE), dates))

    def _track_date(self, entry, block, item):
        """Track date counts incrementally so appending a long block stays O(1)."""
        previous = item.data(DATE_ROLE)
        counts = self._block_dates.setdefault(block, {})
        was_multi = len(counts) > 1
        if previous is not None:
            counts[previous] -= 1
            if not counts[previous]:
                del counts[previous]
        stamp = fight_datetime(getattr(entry, "timestamp", None))
        current = stamp.date() if stamp is not None else None
        item.setData(DATE_ROLE, current)
        if current is not None:
            counts[current] = counts.get(current, 0) + 1
        multi_date = len(counts) > 1
        if multi_date != was_multi:
            for item in self._block_items.get(block) or ():
                item.setData(MULTI_DATE_ROLE, multi_date)
        self._refresh_block_header(block)
        self.viewport().update()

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

    def add_fight(self, entry) -> int:
        """Add *entry* under the last fight, with a header when it opens a
        block and its result row when it completed a run; its row."""
        if starts_block(self._last_entry, entry):
            self._block += 1
            self._block_headers[self._block] = self._add_row(
                HEADER, header_text(entry), zone=str(getattr(entry, "zone_id", "") or ""))
        self._last_entry = entry
        item = self._add_row(FIGHT, summary_line(entry, death_cue=True, issue_cue=True,
                                                 zone=False), entry)
        if getattr(entry, "trial_result", None):
            self._add_row(RESULT, result_row_text(entry))
        self._block_items.setdefault(self._block, []).append(item)
        self._track_date(entry, self._block, item)
        if not self._batch:
            # A run row above it can move down under it
            self._refresh_runs(self._block)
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
        self.item(row).setText(summary_line(entry, death_cue=True, issue_cue=True, zone=False))
        self.item(row).setData(Qt.AccessibleDescriptionRole, issues_description(entry))
        self._track_date(entry, block, self.item(row))
        result = getattr(entry, "trial_result", None)
        if result:
            # Under the fight, past a run row that may sit there
            below = row + 1
            while self.item(below) is not None and self.item(below).data(KIND_ROLE) == RUN:
                below += 1
            item = self.item(below)
            if item is not None and item.data(KIND_ROLE) == RESULT:
                item.setText(result_row_text(entry))
            else:
                self._add_row(RESULT, result_row_text(entry), at=below, block=block)
        self._refresh_runs(block)
        return self.row_of(entry)

    def _add_row(self, kind, text, entry=None, at=None, block=None, zone=""):
        item = QListWidgetItem(text)
        item.setData(ENTRY_ROLE, entry)
        item.setData(KIND_ROLE, kind)
        item.setData(BLOCK_ROLE, self._block if block is None else block)
        if kind == HEADER:
            item.setData(ZONE_ROLE, zone)
        if kind == FIGHT:
            item.setData(Qt.AccessibleDescriptionRole, issues_description(entry))
            item.setData(MULTI_DATE_ROLE, False)
            item.setData(DATE_ROLE, None)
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

    def fight_item(self, index):
        """The row item of the *index*-th fight (0 first), or None."""
        rows = self._fight_rows()
        return self.item(rows[index]) if -len(rows) <= index < len(rows) else None

    def select_fight(self, index):
        """Make the *index*-th fight (0 first, -1 last) current."""
        rows = self._fight_rows()
        if -len(rows) <= index < len(rows):
            self.setCurrentRow(rows[index])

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
        """What a click on the header, run or result row *row* opens on the
        Instance tab (issue #196), as (the fight to select, the run to open
        the page at); the run is None for the page's top, and the whole is
        None for a fight row or no row. The fight on screen, *shown*, stays
        when it is in the row's block, or for a run row in its run; else it
        is the block's last fight, which a result row's fight is (a block
        ends at a completed run), or the run's last pull."""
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
        return (shown if any(fight is shown for fight in fights) else fights[-1]), None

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

    # ---- the instance (issue #196) ----

    def _inert_at(self, pos):
        """The header, run or result row at *pos* in the viewport, or None."""
        if self._pinned_rect.contains(pos):
            return self._pinned_header
        item = self.itemAt(pos)
        return item if item is not None and item.data(KIND_ROLE) != FIGHT else None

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
        self._opened = False
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        """The left button let go over the inert row it went down on: that
        row's instance (see the module)."""
        pos = event.position().toPoint()
        if self._pinned_press_active or self._pinned_rect.contains(pos):
            pressed, self._pinned_pressed = self._pinned_pressed, None
            self._pinned_press_active = False
            self._pressed = None
            self._opened = bool(
                pressed is not None and event.button() == Qt.LeftButton
                and self._pinned_rect.contains(pos)
            )
            event.accept()
            if self._opened:
                self.instance_requested.emit(self.row(pressed))
            return
        self._pinned_pressed = None
        self._pinned_press_active = False
        pressed, self._pressed = self._pressed, None
        super().mouseReleaseEvent(event)
        if (pressed is not None and event.button() == Qt.LeftButton
                and self._inert_at(pos) is pressed):
            self._opened = True
            self.instance_requested.emit(self.row(pressed))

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

    def _check_hand_later(self, *_):
        self._hand_check.start()

    def _recheck_hand(self):
        # The rows moved under a pointer that did not
        self._set_hand(self.viewport().mapFromGlobal(QCursor.pos()))

    def _check_pinned_later(self, *_):
        self._pinned_check.start()

    def _refresh_pinned_header(self):
        """Pin the header for the first visible fight, and push it off by
        the following block's header."""
        viewport = self.viewport().rect()
        point = QPoint(min(2, max(0, viewport.width() - 1)), 0)
        first = self.indexAt(point)
        header = None
        rect = QRect()
        if first.isValid():
            row = first.row()
            while row < self.count():
                item = self.item(row)
                item_rect = self.visualItemRect(item)
                if item_rect.top() >= viewport.bottom():
                    break
                if item_rect.bottom() >= viewport.top() and item.data(KIND_ROLE) == FIGHT:
                    block = item.data(BLOCK_ROLE)
                    header = self._block_headers.get(block)
                    if header is not None:
                        header_rect = self.visualItemRect(header)
                        if header_rect.intersects(viewport):
                            header = None
                        else:
                            height = header_rect.height()
                            if height > 0:
                                y = 0
                                next_header = self._block_headers.get(block + 1)
                                if next_header is not None:
                                    next_rect = self.visualItemRect(next_header)
                                    if next_rect.top() < height:
                                        y = min(0, next_rect.top() - height)
                                rect = QRect(0, y, viewport.width(), height)
                    break
                row += 1
        changed = header is not self._pinned_header or rect != self._pinned_rect
        self._pinned_header = header
        self._pinned_rect = rect
        if changed:
            self.viewport().update()

    def _ensure_current_visible(self, row):
        """Keep keyboard-selected fights clear of the sticky header."""
        if not self._pinned_rect.isValid() or row < 0:
            return
        item = self.item(row)
        if item.data(KIND_ROLE) != FIGHT:
            return
        item_rect = self.visualItemRect(item)
        if self._pinned_rect.intersects(item_rect):
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value()
                + item_rect.top() - self._pinned_rect.bottom() - 1
            )

    def paintEvent(self, event):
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

    # ---- the (i)'s hover text ----

    def issues_mark_rect(self, row):
        """Where *row*'s (i) is drawn, in viewport coordinates; None on a
        row without one (see the module). A list narrower than its text
        scrolls sideways rather than cutting rows short, and the item's
        rectangle carries the scroll."""
        item = self.item(row) if row is not None and row >= 0 else None
        if item is None or item.data(KIND_ROLE) != FIGHT:
            return None
        text = item.text()
        at = text.find(ISSUES_LIST_CUE)
        if at < 0:
            return None
        option = QStyleOptionViewItem()
        self.initViewItemOption(option)
        option.rect = self.visualItemRect(item)
        index = self.indexFromItem(item)
        delegate = self.itemDelegate()
        delegate.initStyleOption(option, index)
        for kind, part, rect, font in delegate.text_layout(option, index):
            if kind == "boss" and ISSUES_LIST_CUE in part:
                metrics = QFontMetrics(font)
                left = rect.left() + metrics.horizontalAdvance(part[:part.index(ISSUES_LIST_CUE)])
                return QRect(left, option.rect.top(), metrics.horizontalAdvance(ISSUES_LIST_CUE),
                             option.rect.height())
        return None

    def viewportEvent(self, event):
        """The (i)'s hover text over a fight row's mark, a run row's over
        the row, and INSTANCE_CUE over a header or result row; nothing
        anywhere else: the rows carry no tooltip of their own (see the
        module)."""
        if event.type() != QEvent.ToolTip:
            return super().viewportEvent(event)
        pos = event.pos()
        if self._pinned_rect.contains(pos):
            self.current_tooltip = INSTANCE_CUE
            QToolTip.showText(event.globalPos(), INSTANCE_CUE,
                              self.viewport(), self._pinned_rect)
            return True
        item = self.itemAt(pos)
        row = self.row(item) if item is not None else -1
        mark = self.issues_mark_rect(row)
        band = mark.adjusted(-MARK_SLACK, 0, MARK_SLACK, 0) if mark is not None else None
        text = ""
        if band is not None and band.contains(pos):
            entry = self.entry_at(row)
            text = fight_issues_tooltip(entry, NameMask.for_entry(entry, self.hide_names))
        elif item is not None and item.data(KIND_ROLE) == RUN:
            # A run row: its summary, the first deaths, the killers and
            # who spent longest dead (pull_outcome), and what a click opens
            band = self.visualItemRect(item)
            text = f"{run_tooltip(item.data(RUN_ROLE), self.hide_names)}\n{INSTANCE_CUE}"
        elif item is not None and item.data(KIND_ROLE) != FIGHT:
            band = self.visualItemRect(item)  # a header or result row
            text = INSTANCE_CUE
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
        self.scheduleDelayedItemsLayout()
        self._check_pinned_later()
        self.viewport().update()

    def _repaint_art(self, *_):
        self.viewport().update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # A header's art is cut to the room after its title
        self._check_pinned_later()
        self._repaint_art()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.PaletteChange, QEvent.FontChange):
            self.restyle()
            self.refresh_art()
