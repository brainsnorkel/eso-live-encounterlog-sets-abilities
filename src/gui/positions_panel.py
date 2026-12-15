"""
The panel under the Fight replay window's table (issue #446): what hit and
healed the selected player, in the window gui.positions_hits works out.

What it shows. A heading names the player and the window: 'the last 5 s',
or for a dead player 'the 3 s before their death at 1:50.6', the death
recap's own window (positions_hits has the rule), with what killed them on
the line under it. A line of sums follows: the damage taken, absorbs in,
the healing received, from how many units, and the overheal's share. Then
every hit and heal in the window, newest first, as a table: when (seconds
from the moment, or from the death), the ability and its icon, who used it
(through Hide names), the amount, what shields absorbed of it, and the
player's health after it. At a death the rows are the fight's death recap,
row for row (positions_hits). A pure overheal is no row, as in the recap;
it counts in the overheal's share.

A table and not a picture: the issue asks that a screen reader can read
the panel, and a QTableView over a model reads as rows and cells (the
window's own table is one for the same reason; see gui.positions_window).
Each cell has words for the reader where its text is a sign: '1.25 s
before' for '−1.25 s', 'healed 1,234' for '+1,234'. A long list scrolls:
the mock-up's panel showed 11 or 12 lines and left the older out. The list
starts at its top, the newest, at each new moment.

The rows follow the moment as the table does: at each step, and once a
second while the fight plays, never at every frame of it. Whether the list
can be read at that pace while playing is for the players to judge (the
issue's last open question).
"""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QEvent, QSize, Qt
from PySide6.QtGui import QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QLabel,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from gui.fight_columns import short_dps
from gui.icon_cache import IconCache
from gui.name_mask import NO_MASK
from gui.plain_text import plain_tip
from gui.positions_canvas import colors, is_dark, share_text
from gui.positions_hits import WINDOW_MS, totals_of

HIT_COLUMNS = ("When", "Ability", "From", "Amount", "Absorbed", "Health")
(WHEN_COL, ABILITY_COL, FROM_COL, AMOUNT_COL, ABSORBED_COL, HEALTH_COL) = range(len(HIT_COLUMNS))
_NUMERIC = (WHEN_COL, AMOUNT_COL, ABSORBED_COL, HEALTH_COL)
MINUS = "−"
# The words after an ability for a row that did no damage or healing
_KIND_WORDS = {"absorbed": "absorbed by a shield", "heal_absorbed": "healing absorbed"}
_RESULT_WORDS = {"DODGED": "dodged", "MISS": "missed", "BLOCKED_DAMAGE": "blocked"}
# The widest text each column is sized for
TEMPLATES = {WHEN_COL: f"{MINUS}10.00 s", ABILITY_COL: "Incandescent Destruction",
             FROM_COL: "Lord Falgravn", AMOUNT_COL: f"{MINUS}88,888", ABSORBED_COL: "88,888",
             HEALTH_COL: "100% 88,888"}
NO_PLAYER = "Select a player to see what hit and healed them."
NOTHING = "Nothing hit or healed them."


def seconds_words(offset_ms: int) -> str:
    """When a hit was, from the moment or the death: '−1.25 s', '0.00 s',
    '+0.05 s' (a killing blow logged just after the death)."""
    value = abs(int(offset_ms)) / 1000
    sign = MINUS if offset_ms < 0 else "+" if offset_ms > 0 else ""
    return f"{sign}{value:.2f} s"


def seconds_spoken(offset_ms: int) -> str:
    """seconds_words for a screen reader: '1.25 s before', 'at the moment'."""
    value = abs(int(offset_ms)) / 1000
    if not offset_ms:
        return "at the moment"
    return f"{value:.2f} s {'before' if offset_ms < 0 else 'after'}"


def ability_words(row: dict) -> str:
    """The Ability cell: the ability, and what happened where it did no
    damage or healing: 'Lava Whip (dodged)', 'Ward (absorbed by a shield)'."""
    extra = _KIND_WORDS.get(row["kind"]) or (
        _RESULT_WORDS.get(row["result"]) if row["kind"] == "avoided"
        or row["result"] == "BLOCKED_DAMAGE" else None)
    return f"{row['ability']} ({extra})" if extra else row["ability"]


def amount_words(row: dict) -> str:
    """The Amount cell: '+1,234' healed, '−5,678' taken, '' for neither."""
    amount = int(row["amount"] or 0)
    if row["kind"] == "heal" and amount:
        return f"+{amount:,}"
    if row["kind"] == "damage" and amount:
        return f"{MINUS}{amount:,}"
    return ""


def amount_spoken(row: dict) -> str:
    amount = int(row["amount"] or 0)
    if row["kind"] == "heal" and amount:
        return f"healed {amount:,}"
    if row["kind"] == "damage" and amount:
        return f"took {amount:,}"
    return ""


def absorbed_of(row: dict) -> int:
    """What shields absorbed of a row's hit, a lone absorb's whole."""
    return int(row["amount"] or 0) if row["kind"] == "absorbed" else int(row["absorbed"] or 0)


def health_words(row: dict) -> str:
    """'62% 21,034', the player's health after the row; '' unknown."""
    current, most = int(row["health"] or 0), int(row["max_health"] or 0)
    if most <= 0:
        return ""
    return f"{share_text(current, most)} {current:,}"


def heading_words(who: str, length_ms: int = WINDOW_MS, died_at: str | None = None) -> str:
    """'3  Kim: the last 5 s'; with *died_at*, the moment of their death
    into the fight, '3  Kim: the 3 s before their death at 1:50.6'."""
    seconds = f"{length_ms / 1000:g} s"
    if died_at is None:
        return f"{who}: the last {seconds}"
    return f"{who}: the {seconds} before their death at {died_at}"


def healed_words(totals) -> str:
    """'Healed 12.1k by 2, 34% overheal', 'Healed nothing'."""
    healed = f"Healed {short_dps(totals.healed)}" if totals.healed else "Healed nothing"
    if totals.healers:
        healed += f" by {totals.healers}"
    share = totals.overheal_share()
    if totals.overheal and share is not None:
        healed += f", {round(100 * share)}% overheal"
    return healed


def sums_words(totals) -> str:
    """'Taken 23.4k, 2.1k absorbed · Healed 12.1k by 2, 34% overheal';
    NOTHING when nothing hit or healed them."""
    if not totals.taken and not totals.healed and not totals.overheal:
        return NOTHING
    absorbed = sum(source.absorbed for source in totals.sources)
    taken = f"Taken {short_dps(totals.taken)}"
    if absorbed:
        taken += f", {short_dps(absorbed)} absorbed"
    return f"{taken} \u00b7 {healed_words(totals)}"


class HitsModel(QAbstractTableModel):
    """The rows of a window, newest first (see the module)."""

    def __init__(self, icons: IconCache | None = None, parent=None):
        super().__init__(parent)
        self._rows: list = []
        self._names = NO_MASK
        self._dark = False
        self._side = (12, 1.0)
        self._icons = icons if icons is not None else IconCache()
        self._pixmaps: dict = {}

    def set_rows(self, rows, names=None, dark: bool = False, side: int = 12,
                 dpr: float = 1.0) -> None:
        """Show *rows* (a recap's, oldest first) newest first."""
        if (side, dpr) != self._side:
            self._pixmaps.clear()
        self.beginResetModel()
        self._rows = list(reversed(list(rows or ())))
        self._names = names or NO_MASK
        self._dark, self._side = dark, (side, dpr)
        self.endResetModel()

    def rows(self) -> list:
        return list(self._rows)

    def rowCount(self, parent=None) -> int:
        return 0 if parent is not None and parent.isValid() else len(self._rows)

    def columnCount(self, parent=None) -> int:
        return 0 if parent is not None and parent.isValid() else len(HIT_COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole and 0 <= section < len(HIT_COLUMNS):
            return HIT_COLUMNS[section]
        return None

    def flags(self, index):
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable if index.isValid() else Qt.NoItemFlags

    def text(self, row: dict, column: int) -> str:
        """A cell's words, names through the Hide names mask."""
        if column == WHEN_COL:
            return seconds_words(row["offset_ms"])
        if column == ABILITY_COL:
            return ability_words(row)
        if column == FROM_COL:
            return self._names.text(row["source"]) if row["source"] else ""
        if column == AMOUNT_COL:
            return amount_words(row)
        if column == ABSORBED_COL:
            absorbed = absorbed_of(row)
            return f"{absorbed:,}" if absorbed else ""
        if column == HEALTH_COL:
            return health_words(row)
        return ""

    def icon(self, stem: str):
        side, dpr = self._side
        key = (stem, side, dpr)
        if key not in self._pixmaps:
            image = self._icons.image(stem) if stem else None
            if image is None:
                self._pixmaps[key] = None
            else:
                pixmap = QPixmap.fromImage(image.scaled(
                    QSize(round(side * dpr), round(side * dpr)), Qt.KeepAspectRatio,
                    Qt.SmoothTransformation))
                pixmap.setDevicePixelRatio(dpr)
                self._pixmaps[key] = QIcon(pixmap)
        return self._pixmaps[key]

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        row, column = self._rows[index.row()], index.column()
        if role == Qt.DisplayRole:
            return self.text(row, column)
        if role == Qt.AccessibleTextRole:
            if column == WHEN_COL:
                return seconds_spoken(row["offset_ms"])
            if column == AMOUNT_COL:
                return amount_spoken(row) or None
            if column == FROM_COL and row["source"] and self._names.hides(row["source"]):
                return "hidden name"
            return None
        if role == Qt.DecorationRole and column == ABILITY_COL:
            return self.icon(row["icon"])
        if role == Qt.TextAlignmentRole and column in _NUMERIC:
            return Qt.AlignRight | Qt.AlignVCenter
        if role == Qt.ForegroundRole and column == AMOUNT_COL and row["kind"] == "heal":
            return colors(self._dark)["health"][0]
        if role == Qt.ToolTipRole:
            if column == ABSORBED_COL and row["shields"]:
                return plain_tip("Absorbed by " + ", ".join(row["shields"]))
            if column in (ABILITY_COL, FROM_COL):
                return plain_tip(self.text(row, column)) or None
        return None


class HitsPanel(QWidget):
    """The panel: a heading, the sums and the hits (see the module)."""

    def __init__(self, parent=None, icons: IconCache | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.heading = QLabel()
        self.heading.setTextFormat(Qt.PlainText)
        font = QFont(self.heading.font())
        font.setBold(True)
        self.heading.setFont(font)
        self.killed = QLabel()
        self.killed.setTextFormat(Qt.PlainText)
        self.sums = QLabel()
        self.sums.setTextFormat(Qt.PlainText)
        for label in (self.heading, self.killed, self.sums):
            label.setWordWrap(False)
            label.setMinimumWidth(1)
        self.table = QTableView()
        self.model = HitsModel(icons, self)
        self.table.setModel(self.model)
        self.table.setAccessibleName("Hits and heals")
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setTabKeyNavigation(False)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.ElideRight)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.heading)
        layout.addWidget(self.killed)
        layout.addWidget(self.sums)
        layout.addWidget(self.table, 1)
        self._fitted = None
        self._widths: dict = {}
        self._shown = None   # (player, window's end) shown, None for no player
        self.show_nothing()

    def show_nothing(self, words: str = NO_PLAYER) -> None:
        """No player selected: the words alone."""
        self._shown = None
        self.heading.setText(words)
        self.killed.setVisible(False)
        self.sums.setText("")
        self.sums.setVisible(False)
        self.model.set_rows(())
        self.table.setVisible(False)
        self._describe()

    def show_window(self, heading: str, killed: str, window, names=None, who=None) -> None:
        """A player's *window* (positions_hits.Window) under *heading*,
        *killed* the line for a dead player's cause ('' for none). The
        list starts at the top for another player *who* or moment; for the
        same ones (a redraw: a unit ticked, the entry updated in a live
        fight's tail) it stays where the reader scrolled, its row kept."""
        shown = (who, window.end_ms) if who is not None else None
        same = shown is not None and shown == self._shown
        self._shown = shown
        scrolled = self.table.verticalScrollBar().value()
        current = self.table.currentIndex()
        current = (current.row(), current.column()) if current.isValid() else None
        dark = is_dark(self.table)
        totals = totals_of(window)
        self.heading.setText(heading)
        self.killed.setText(killed)
        self.killed.setVisible(bool(killed))
        if killed:
            self.killed.setStyleSheet(f"color: {colors(dark)['damage'].name()}")
        self.sums.setText(sums_words(totals))
        self.sums.setVisible(True)
        self._fit()
        self.model.set_rows(window.rows, names, dark, self.table.iconSize().width(),
                            self.devicePixelRatioF())
        self.table.setVisible(bool(window.rows))
        if same:
            if current is not None and current[0] < self.model.rowCount():
                self.table.setCurrentIndex(self.model.index(*current))
            self.table.verticalScrollBar().setValue(scrolled)
        elif window.rows:
            self.table.scrollToTop()
        self._describe()

    def _fit(self) -> None:
        """The columns as wide as their widest text or their header, once
        a text size: stepping the moment never moves them."""
        metrics = self.table.fontMetrics()
        key = (self.table.font().key(), self.table.style().objectName())
        if key == self._fitted:
            return
        self._fitted = key
        side = max(10, metrics.height() - 2)
        self.table.setIconSize(QSize(side, side))
        pad = metrics.horizontalAdvance("M") + 8
        self._widths = {}
        for column, template in TEMPLATES.items():
            extra = side + 4 if column == ABILITY_COL else 0
            self._widths[column] = max(metrics.horizontalAdvance(template) + extra,
                                       metrics.horizontalAdvance(HIT_COLUMNS[column])) + pad
            self.table.setColumnWidth(column, self._widths[column])
        self.table.verticalHeader().setDefaultSectionSize(max(metrics.height(), side) + 4)

    def columns_width(self) -> int:
        """The width the panel's columns need, every one seen whole: as
        fitted, the last one's too, which stretches."""
        self._fit()
        table = self.table
        return (sum(self._widths.values()) + 2 * table.frameWidth()
                + table.verticalScrollBar().sizeHint().width())

    def sizeHint(self) -> QSize:
        return QSize(self.columns_width(), 8 * (self.fontMetrics().height() + 4))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            self._fitted = None
            self._fit()

    def _describe(self) -> None:
        """The heading, the cause and the sums, to a screen reader."""
        words = ". ".join(label.text() for label in (self.heading, self.killed, self.sums)
                          if label.isVisibleTo(self) and label.text())
        self.setAccessibleName("Hits and heals on the selected player")
        self.setAccessibleDescription(words)
        self.table.setAccessibleDescription(words)

    def text(self) -> str:
        """The panel in words, as Ctrl+C copies it: the heading, the cause,
        the sums and the rows, tab-separated; '' with no player shown, so
        that a copy does not end in an instruction to the reader."""
        if self._shown is None:
            return ""
        lines = [label.text() for label in (self.heading, self.killed, self.sums)
                 if label.isVisibleTo(self) and label.text()]
        if self.model.rowCount():
            lines.append("\t".join(HIT_COLUMNS))
            for row in self.model.rows():
                lines.append("\t".join(self.model.text(row, column)
                                       for column in range(len(HIT_COLUMNS))))
        return "\n".join(lines)

    def minimumSizeHint(self) -> QSize:
        return QSize(0, 0)
