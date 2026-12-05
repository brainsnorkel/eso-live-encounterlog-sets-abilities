"""
The Recent changes window (issue #290), opened from About: what the newest
releases changed, newest first, read from the changelog bundled with the
build (change_history has the reading and the reasons).

It opens on each entry's headline, a line a change, and **Show details**
puts the entries in full in their place. The page keeps its place across
that switch: the release heading at or above the top of the view before it
is at the top after it, since the two forms differ several times over in
length and a scroll position would land in another release. Issue numbers
and the link under the page open in the browser. A build whose changelog
cannot be read says so and still offers the link. The window is modal and
freed when closed (show_changes), as About and Settings are.

The page is markdown given to QTextBrowser, as the update popup's notes
are, here with raw HTML off (_render has why). A release's heading is a
level 2 heading, which is how the page finds them again. Markdown gives no say over spacing, so two things are set on
the document afterwards: a gap over each release's heading but the first,
without which a release runs into the one above it, and half of Qt's 40 px
list indent, which pushed every entry a sixth of the page in.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextBlockFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QTextBrowser, QVBoxLayout,
)

import change_history
from gui.text_size import scaled_px

NO_HISTORY = "This build carries no change history."
RELEASE_LEVEL = 2   # the markdown heading level of a release
# GitHub's markdown, as the changelog is written for, with raw HTML off
MARKDOWN = (QTextDocument.MarkdownFeature.MarkdownDialectGitHub
            | QTextDocument.MarkdownFeature.MarkdownNoHTML)
RELEASE_GAP_PX = 16  # over a release's heading, at 100% text
LIST_INDENT_PX = 20


def intro_text(version: str, shown: int) -> str:
    """The line over the page."""
    if not shown:
        return f"You have ESO Log Tail {version}."
    releases = "release" if shown == 1 else f"{shown} releases"
    return (f"You have ESO Log Tail {version}. What the newest {releases} changed, "
            f"newest first.")


class ChangesDialog(QDialog):
    """*releases* are change_history's (the bundled changelog's newest by
    default); *version* is the one running."""

    def __init__(self, version: str, releases=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Recent changes")
        self.version = version
        self.releases = change_history.recent() if releases is None else tuple(releases)
        layout = QVBoxLayout(self)

        # The switch is over the page it changes, and before it in the Tab
        # order: after it, the keyboard would reach it only past every
        # issue link on the page (79 of them at 0.47.2)
        head = QHBoxLayout()
        self.intro = QLabel(intro_text(version, len(self.releases)))
        self.intro.setWordWrap(True)
        head.addWidget(self.intro, 1)
        self.details = QCheckBox("Show &details")
        self.details.setToolTip("Each change in full, as the changelog has it")
        self.details.setEnabled(bool(self.releases))
        self.details.toggled.connect(self._render)
        head.addWidget(self.details)
        layout.addLayout(head)

        self.page = QTextBrowser()
        # A link with a scheme opens in the browser. Any other (a relative
        # one, should an entry have it) is not followed: the page would be
        # replaced by whatever file the path named, with no way back
        self.page.setOpenExternalLinks(True)
        self.page.setOpenLinks(False)
        self.page.setAccessibleName("Recent changes")
        layout.addWidget(self.page, 1)
        self._shown = None   # (the release last scrolled to, the bar's value then)

        foot = QHBoxLayout()
        older = "Older releases: the" if self.releases else "The"
        self.full_link = QLabel(
            f"{older} <a href='{change_history.full_changelog_url(self.releases)}'>"
            f"full changelog on GitHub</a>")
        self.full_link.setTextFormat(Qt.RichText)
        self.full_link.setOpenExternalLinks(True)
        # Reached with Tab, like the page's links
        self.full_link.setTextInteractionFlags(Qt.TextBrowserInteraction)
        foot.addWidget(self.full_link)
        foot.addStretch(1)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.buttons.rejected.connect(self.reject)
        foot.addWidget(self.buttons)
        layout.addLayout(foot)

        self._render()
        self.resize(720, 620)
        # The keys scroll the page from the start
        self.page.setFocus()

    def _release_blocks(self):
        """The page's release headings, top to bottom."""
        block = self.page.document().begin()
        while block.isValid():
            if block.blockFormat().headingLevel() == RELEASE_LEVEL:
                yield block
            block = block.next()

    def top_release(self) -> int:
        """Which release (its place on the page, from 0) is at the top of
        the view: the last heading at or above it."""
        top = self.page.verticalScrollBar().value()
        layout = self.page.document().documentLayout()
        index = 0
        for number, block in enumerate(self._release_blocks()):
            if layout.blockBoundingRect(block).top() > top:
                break
            index = number
        return index

    def show_release(self, index: int) -> None:
        """Scroll the release at *index* to the top of the view, or as near
        it as the page goes: the last releases of a short page cannot reach
        the top. Which release was asked for is remembered with where the
        bar came to rest (see _render)."""
        layout = self.page.document().documentLayout()
        bar = self.page.verticalScrollBar()
        for number, block in enumerate(self._release_blocks()):
            if number == index:
                bar.setValue(int(layout.blockBoundingRect(block).top()))
                self._shown = (index, bar.value())
                return

    def _render(self, *_):
        """Draw the page as headlines or in full, at the release it was at:
        the one last scrolled to while the bar has not moved since, else
        the one at the top of the view. The first matters near the end of
        the list, where the headlines stop short of the top and the view's
        top is in an earlier release: without it, details, headlines and
        details again opened three releases above the one being read."""
        bar = self.page.verticalScrollBar()
        if self._shown is not None and self._shown[1] == bar.value():
            at = self._shown[0]
        else:
            at = self.top_release()
        self._shown = None
        text = change_history.to_markdown(self.releases, self.details.isChecked(),
                                          self.version)
        # Raw HTML off: Qt's reader otherwise takes a word in angle brackets
        # for a tag and drops the rest of the entry with it, nested bullets
        # included (Qt 6.12.0: `- raw <owner> gone, and this` showed `raw`)
        self.page.document().setMarkdown(text or NO_HISTORY, MARKDOWN)
        self._space_releases()
        # The document was set, not the widget, whose own cursor is then at
        # the end of the new text, and the view follows its cursor
        self.page.moveCursor(QTextCursor.MoveOperation.Start)
        bar.setValue(0)
        if at:
            self.show_release(at)

    def _space_releases(self) -> None:
        """The spacing markdown cannot ask for (see the module)."""
        document = self.page.document()
        document.setIndentWidth(scaled_px(LIST_INDENT_PX))
        gap = QTextBlockFormat()
        gap.setTopMargin(scaled_px(RELEASE_GAP_PX))
        cursor = QTextCursor(document)
        cursor.beginEditBlock()
        for block in list(self._release_blocks())[1:]:
            cursor.setPosition(block.position())
            cursor.mergeBlockFormat(gap)
        cursor.endEditBlock()


def show_changes(parent, version: str) -> None:
    """The window, modal over *parent*. Freed once closed, on this thread:
    a dialog left to the garbage collector can be freed on the engine's
    thread, which aborts the app."""
    dialog = ChangesDialog(version, parent=parent)
    try:
        dialog.exec()
    finally:
        dialog.deleteLater()
