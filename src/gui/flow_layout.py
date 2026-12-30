"""
A layout for a row of controls that wraps: left to right, onto a new line
where the width runs out. The Events tab's filter bar and the DPS graph tab's
controls are in one, so that neither row sets its tab's least width: a tab is
at least as wide as its widest control alone (issues #214 and #599).

A widget that would like more than a whole line has the line, and no more:
a picker in it is squeezed, where it was cut off at the tab's edge.
"""

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout


class FlowLayout(QLayout):
    """Widgets left to right, onto a new line where the width runs out,
    each centred on its line (see the module notes)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._items: list = []
        self._gaps = (6, 4)  # between items on a line, between lines

    def set_gaps(self, across: int, down: int) -> None:
        self._gaps = (across, down)
        self.invalidate()

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index):
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index):
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._lay_out(QRect(0, 0, width, 0), place=False)

    def setGeometry(self, rect) -> None:
        super().setGeometry(rect)
        self._lay_out(rect, place=True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for item in self._items:
            if not item.isEmpty():
                size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        return size + QSize(margins.left() + margins.right(), margins.top() + margins.bottom())

    def _lay_out(self, rect, place: bool) -> int:
        """The lines' height in all; with *place*, the items placed."""
        margins = self.contentsMargins()
        area = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        across, down = self._gaps
        lines, line, width = [], [], 0
        for item in self._items:
            if item.isEmpty():
                continue
            hint = item.sizeHint()
            hint.setWidth(min(hint.width(), area.width()))
            if line and width + across + hint.width() > area.width():
                lines.append(line)
                line, width = [], 0
            width += (across if line else 0) + hint.width()
            line.append((item, hint))
        if line:
            lines.append(line)
        y = area.y()
        for number, items in enumerate(lines):
            tall = max(hint.height() for _item, hint in items)
            x = area.x()
            for item, hint in items:
                if place:
                    item.setGeometry(QRect(QPoint(x, y + (tall - hint.height()) // 2), hint))
                x += hint.width() + across
            y += tall + (down if number < len(lines) - 1 else 0)
        return y - rect.y() + margins.bottom()
