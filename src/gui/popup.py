"""
The frame of the app's pop-ups: a row's of the buff timeline
(timeline_strip.SummaryPopup), a player's and the group's possible build
issues (build_issues_popup) and a release's notes (update_popup). A pop-up
lays its parts out in ``page``.

It is a Qt.Popup: it closes on a click elsewhere or Esc, and deletes itself
then. Nothing keeps a reference to one, Qt owning it through its parent, so
Python never frees it off the UI thread; main_window looks an open one up
among its children.

Until issue #569 each was sized once, as it opened, and had an Esc of its
own. Both went wrong with what the reader does while one is up.

Ctrl+= works then, and the words grew in a box that did not. Qt pushes a
window up to its layout's least size and no further, and wrapped text gives a
least height far below what it needs: at 110% the Armour row's had 150 of the
176 px it needed, and the first line to go was its last, the link to the
moment's events. So the frame is fitted again at a new text size, each time
from the point it was opened at, so that it goes back there as the text gets
smaller. It is sized by hand because QWidget.adjustSize makes no window
higher than two thirds of the screen: a player's two findings, opened at 200%
on a screen 800 px high, lost their last line.

The page is in a scroll area for the pop-up that is higher than the screen.
A row's in a fight with 12 players, three of them casting, is 626 px high at
100% and 1,154 at 200%, and a full HD screen scaled to 150% has 672 above the
taskbar. The page gets its size here and not from the scroll area
(widgetResizable), which would have it as wide as itself, a scroll bar wider
than the text asks for. Where the text then takes a line less, the area sees
no need for a bar: 7 of 321 pop-ups higher than a screen of 680 px were cut
off, with no way to their last lines.

Esc went to the search field when the cursor was there, where a click on the
timeline leaves it. The field clears itself by a shortcut (fight_tabs), and Qt
looks for a shortcut before it hands the key to a pop-up: the first Esc threw
the search away, and the pop-up stayed however often it was pressed. Before
that Qt asks the widget the key is for whether it wants it for itself
(ShortcutOverride). Saying yes is how its menus get theirs, and holds against
a shortcut added later as well.
"""

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, QSizeF, Qt, Signal
from PySide6.QtGui import QKeySequence, QTextDocument
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QLayout,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class PopupText(QLabel):
    """A pop-up's text, where Tab goes from link to link. Qt tells nobody
    which one it came to: link_reached does, with the text of the link, ''
    when Tab left them. And a scroll area shows the widget that has the
    focus, which is all of the text: in a pop-up higher than the screen the
    first Tab went to the middle of it, and the links after that went by out
    of sight. So the text says where the focus is within it."""

    link_reached = Signal(str)

    def focusNextPrevChild(self, forward: bool) -> bool:
        moved = super().focusNextPrevChild(forward)
        self.window().show_focus()
        self.link_reached.emit(self.selectedText())
        return moved

    def inputMethodQuery(self, query):
        """The cursor's place is what QScrollArea.ensureWidgetVisible shows
        of a widget: the start of the link Tab came to, and with none what
        is in view as it is."""
        if query != Qt.ImCursorRectangle:
            return super().inputMethodQuery(query)
        start = self.selectionStart()
        page = self.findChild(QTextDocument)  # the label's own, as it is drawn
        if start < 0 or page is None:
            return self.visibleRegion().boundingRect()
        block = page.findBlock(start)
        # First, since it lays the text out: a line has no place before that,
        # and to ask for it ends the app
        corner = page.documentLayout().blockBoundingRect(block).topLeft()
        line = block.layout().lineForTextPosition(start - block.position())
        return QRectF(corner + line.position(), QSizeF(1, line.height())).toRect()


class Popup(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Popup)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setFrameShape(QFrame.StyledPanel)
        self._at = QPoint()  # where it was asked to open
        self.page = QWidget()
        self._scroll = QScrollArea()
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setFocusPolicy(Qt.NoFocus)
        self._scroll.setWidget(self.page)
        for part in (self._scroll.viewport(), self.page):
            part.setAutoFillBackground(False)  # the frame's own shows
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSizeConstraint(QLayout.SetNoConstraint)  # a scroll area wants 70 px or so at least
        layout.addWidget(self._scroll)

    def show_at(self, pos: QPoint) -> None:
        """Show with the top-left corner at *pos* (the pointer, or a point
        under a link), kept on the screen."""
        self._at = QPoint(pos)
        self._fit()
        self.show()

    def _fit(self) -> None:
        """As big as its page, or the screen where that is smaller, and
        pulled onto the screen from where it would overhang an edge."""
        self.page.adjustSize()
        screen = QApplication.screenAt(self._at) or QApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        edges = 2 * self.frameWidth()
        size = self.page.size() + QSize(edges, edges)
        higher, wider = size.height() > area.height(), size.width() > area.width()
        if higher:
            size.setWidth(size.width() + self._scroll.verticalScrollBar().sizeHint().width())
        if wider:
            size.setHeight(size.height() + self._scroll.horizontalScrollBar().sizeHint().height())
        if (higher or wider) and self.focusWidget() is None:
            self._scroll.setFocus(Qt.PopupFocusReason)  # the arrows and Page Down
        size = size.boundedTo(area.size())
        self.resize(size)
        self.move(max(area.left(), min(self._at.x(), area.right() - size.width() + 1)),
                  max(area.top(), min(self._at.y(), area.bottom() - size.height() + 1)))

    def show_focus(self) -> None:
        """Scroll to where the focus is, if that is out of sight, and have
        it in the middle: what a link belongs to is above it, and its hover
        text covers the foot of a pop-up that has no room under it."""
        self._scroll.ensureWidgetVisible(self.focusWidget(), 50, self._scroll.viewport().height() // 2)

    def event(self, ev) -> bool:
        if ev.type() == QEvent.ShortcutOverride and ev.matches(QKeySequence.Cancel):
            ev.accept()  # QWidget closes a Qt.Popup at the key itself
            return True
        handled = super().event(ev)
        if ev.type() == QEvent.LayoutRequest and self.isVisible():
            self._fit()  # a new font, posted once every part has its own
        return handled
