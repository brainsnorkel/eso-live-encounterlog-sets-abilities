"""
The (i) popup: one player's possible build issues, each with the rule
behind it, in a transient popup beside the pointer, or under the (i) when
Enter opened it from the keyboard (issue #196). The rules and the texts
are the engine's (build_issues); fight_render.issues_html lays them out,
and the build window shows the same HTML under its header.

It is in the app's pop-up frame (gui.popup), and closes as well when the
page has other findings to show, another fight's or this one's
(MainWindow._close_fight_popups). The ESO-Hub links in it open in the
system browser, and a set's link shows on hover the lines of the set the
player has (fight_render.set_tooltips, issue #79).
"""

import html as html_text
import re

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QLabel, QToolTip, QVBoxLayout

from gui.popup import Popup

POPUP_WIDTH = 460  # wide enough for a rule's sentence or two per line


_LINK_RE = re.compile(r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>', re.DOTALL)


class _LinkLabel(QLabel):
    """A label that says which link Tab moved to: Qt reports a link the
    pointer is over (linkHovered) and nothing for one the keyboard reaches,
    so the popup's hover text would be the mouse's alone. link_reached
    carries the link's text as the label selects it, '' when Tab left the
    links."""

    link_reached = Signal(str)

    def focusNextPrevChild(self, forward: bool) -> bool:
        moved = super().focusNextPrevChild(forward)
        self.link_reached.emit(self.selectedText() if self.hasSelectedText() else "")
        return moved


class BuildIssuesPopup(Popup):

    def __init__(self, html: str, parent=None, tooltips=None, unit_id=""):
        """*html*: the findings of *unit_id*, a player or GROUP_KEY.
        *tooltips*: hover text per link address, as the fight pane's."""
        super().__init__(parent)
        self.unit_id, self.words = unit_id, html
        self._tooltips = dict(tooltips or {})
        self.current_tooltip = ""  # the hover text last shown, for tests
        layout = QVBoxLayout(self.page)
        layout.setContentsMargins(10, 8, 10, 8)
        # A link's address by its text, to find the hover text of a link
        # the keyboard reached (_LinkLabel gives the text, not the address)
        self._href_of = {html_text.unescape(re.sub(r"<[^>]+>", "", text)): html_text.unescape(href)
                         for href, text in _LINK_RE.findall(html)}
        self.label = _LinkLabel(html)
        self.label.setTextFormat(Qt.RichText)
        self.label.setWordWrap(True)
        self.label.setFixedWidth(POPUP_WIDTH)
        self.label.setOpenExternalLinks(True)
        self.label.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.label.linkHovered.connect(self._on_link_hovered)
        self.label.link_reached.connect(self._on_link_reached)
        layout.addWidget(self.label)

    def _on_link_reached(self, text: str) -> None:
        """Tab moved to the link reading *text*: its hover text, shown just
        under the popup, where the pointer may be anywhere."""
        tip = self._tooltips.get(self._href_of.get(text, "")) if text else None
        self.current_tooltip = tip or ""
        if tip:
            QToolTip.showText(self.mapToGlobal(self.rect().bottomLeft()), tip, self.label)
        else:
            QToolTip.hideText()

    def _on_link_hovered(self, link: str) -> None:
        text = self._tooltips.get(link) if link else None
        self.current_tooltip = text or ""
        if text:
            QToolTip.showText(QCursor.pos(), text, self.label)
        else:
            QToolTip.hideText()

    def show_under(self, rect: QRect) -> None:
        """Show just under *rect* (a link, in screen coordinates), the left
        edges lined up, kept on the screen."""
        self.show_at(QPoint(rect.left(), rect.bottom() + 1))
