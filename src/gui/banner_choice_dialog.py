"""The window in which a run's score banner is chosen from the grabs of a
capture that confirmed none (banner_choices has the design).

Each picture is shown with when it was taken, why it was not confirmed, and
what it read of the run against what the log says, so that the choice rests on
the picture and what keeps getting in the way can be seen. The window only
asks: picked and none_of_these say what was answered, and the main window
saves and deletes. Closing it any other way leaves the pictures for later.

Decide later is the button that Enter presses when the window opens, so that
a key meant for the game cannot choose a picture or delete them.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from banner_choices import CHOICE_DAYS, READ, Choices, Picture, fact_text, verdict

# The widest a picture is drawn: the banner is 1,080 px and more across at
# 3840x2160, and its score line still reads at this
PICTURE_WIDTH = 720


def _plain(text: str, bold: bool = False) -> QLabel:
    """A label of text as it is: what the recognition read is no markup."""
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    if bold:
        font = label.font()
        font.setBold(True)
        label.setFont(font)
    return label


class BannerChoiceDialog(QDialog):
    """*title* is the run's result line, *choices* its pictures, the best
    first; *names_hidden* whether Hide names is on."""

    def __init__(self, title: str, choices: Choices, names_hidden: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Choose a score banner")
        self.choices = choices
        self.picked: Picture | None = None
        self.none_of_these = False
        layout = QVBoxLayout(self)
        heading = _plain(title, bold=True)
        heading.setWordWrap(True)
        layout.addWidget(heading)
        intro = _plain("The score could not be read whole, so no banner was saved. Choose the picture to save as "
                       f"this run's banner. Pictures not chosen from are deleted after {CHOICE_DAYS} days.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        if names_hidden:
            layout.addWidget(_plain("Hide names does not cover names inside these pictures."))

        page = QWidget()
        rows = QVBoxLayout(page)
        for picture in choices.pictures:
            rows.addWidget(self._row(picture))
        rows.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox()
        none = buttons.addButton("None of these", QDialogButtonBox.ButtonRole.DestructiveRole)
        none.setToolTip("Delete these pictures and save no banner for this run")
        none.clicked.connect(self._choose_none)
        later = buttons.addButton("Decide later", QDialogButtonBox.ButtonRole.RejectRole)
        later.setToolTip("Keep the pictures: the link stays on the run's result")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        later.setDefault(True)
        later.setFocus()
        self.resize(PICTURE_WIDTH + 80, 640)

    def _row(self, picture: Picture) -> QFrame:
        """One picture with its button and what it read."""
        frame = QFrame()
        frame.setFrameShape(QFrame.Shape.StyledPanel)
        column = QVBoxLayout(frame)
        when = f"{picture.at_s:.1f} s"
        pixmap = QPixmap(str(picture.path))
        shown = QLabel()
        if pixmap.isNull():
            shown.setText("The picture could not be read")
        else:
            ratio = self.devicePixelRatioF()
            widest = round(PICTURE_WIDTH * ratio)
            if pixmap.width() > widest:
                pixmap = pixmap.scaledToWidth(widest, Qt.TransformationMode.SmoothTransformation)
            pixmap.setDevicePixelRatio(ratio)
            shown.setPixmap(pixmap)
            shown.setAccessibleName(f"The picture from {when}")
        column.addWidget(shown)

        head = QHBoxLayout()
        head.addWidget(_plain(f"{when} after the run ended", bold=True), 1)
        use = QPushButton("Use this one")
        use.setAccessibleName(f"Use the picture from {when}")
        use.setEnabled(not pixmap.isNull())
        use.clicked.connect(lambda _checked=False, chosen=picture: self._choose(chosen))
        head.addWidget(use)
        column.addLayout(head)

        why = _plain(verdict(picture.facts))
        why.setWordWrap(True)
        column.addWidget(why)
        facts = QGridLayout()
        facts.setColumnStretch(2, 1)
        for row, fact in enumerate(picture.facts):
            facts.addWidget(_plain("✓" if fact.state == READ else "✗"), row, 0)
            facts.addWidget(_plain(fact.name), row, 1)
            facts.addWidget(_plain(fact_text(fact)), row, 2)
        column.addLayout(facts)
        return frame

    def _choose(self, picture: Picture) -> None:
        self.picked = picture
        self.accept()

    def _choose_none(self) -> None:
        self.none_of_these = True
        self.accept()
