"""
A player's Build page as one picture, and the button that copies it: Copy as
picture on the player window's Build tab (issue #553).

Design: A build was shared as a screenshot of the window, which has only
the part of the page on screen and does not say who it is, in which fight,
or which app it came from. The picture is drawn for sharing: the whole page
however far it is scrolled, under the two lines that name the player and
the fight, which the window has in its picker and its fight line
(build_render's header); the skills' names, which on screen only a hover
gives, and what the marks on a bar mean, which only the user guide tells
(render_build_html's picture=True); and at its foot a strip with the app's
icon, its name and its home page's short address, which can be typed from a
picture.

It is a page laid out for itself, since the one on screen has the window's
width, scroll and text size. WIDTH is where the rows of the gear grid stand
on one line in Segoe UI. As wide as the window's page, 868 px, with MARGIN on
each side, a jewelry enchant such as 'Increase Physical Harm' took a second
line in 225 of 336 builds; at 940 none did on 2,699 pages. Of all the names
the app knows, three still do there: the poison 'Cloudy Gradual Ravage Health
Poison IX' and two mythics that are not in the game yet. At 940 the same 225
builds broke in Microsoft YaHei UI, Noto Sans, DejaVu Sans and Verdana, whose
letters are wider, so there the page is wider too (_width).

The letters are LETTER_PX high whatever the app's text size, so that a build
gives one picture. The text size is set aside while the page is written
(text_size.at_default), since the icons are sized from it and the page's
margins are not: no scaling of a finished page gives the same picture. The
letters are not hinted. Hinting rounds their places to whole pixels, which
shows at SCALE and moves lines when the screen's own scale is another: one
page was 1,476 px high at 100% and 1,478 at 150 and 200%.

The page is a plain QTextDocument whose parent is the window's own Build
page while it is laid out and painted. Qt asks a document's parent for the
document's pictures, so the icons and the pixelated names are the page's
own, and an address that is not the app's own gets the same blank
(FightView.loadResource). A hidden name's blocks are then as the window's
screen has them: one picture was a pixel taller at 125% than at 100%, and
with its name shown the same. A second FightView would draw the same, but it
is a whole widget for each press, and took 20 ms where this took 13.

It is painted on a picture with an alpha channel, which is dropped last.
Painted without one, Windows colours the edges of the letters for the
stripes of a flat screen, and that is what would be posted: 96,024 of
121,905 letter pixels of one picture were coloured, and none this way.
Copied with one, the picture stands three pixels to the right in every
program that reads the older bitmap format.

The clipboard can refuse. While another program has it open, Qt tries three
times within a third of a second, or once over remote desktop, and then
only writes a warning. So the button looks whether the clipboard's data is
the object it gave it (put_on_clipboard), and never says Copied otherwise.
It also tries again for COPY_FOR_MS: before its first try Qt has dropped
whatever the app copied last, so after one refusal the player would have
neither copy. With the clipboard held for half a second, one try copied
nothing 5 of 5 times, and these copied the picture 5 of 5. They are made
from a timer because waiting in place could wait for itself: a program that
is reading the app's last picture gets it from the app's event loop. During
Qt's own three tries the app does stand still.

What the app has put on the clipboard while a picture waited is what the
player copied last, and ends the trying. A refusal leaves the app nothing
there, so when it owns the clipboard at the next try, that has happened; a
text that was refused as well goes unnoticed. The signal that the clipboard
has changed does not tell it: the program that holds the clipboard may be
writing a copy made before the press, and the player would get Could not copy
for it. So a copy made in another program after that one let go is replaced
by the picture when it comes before the next try, at most a fifth of a second
later.

A press does nothing while the button says Copied and the clipboard still
holds that picture. A second copy only stands in its own way: a test
program that read every form of the first picture kept the clipboard for up
to 0.8 s, and a second press was refused meanwhile. Alt+C held down for a
second made nine pictures, and makes one.
"""

import math
import time

from PySide6.QtCore import QMimeData, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import (
    QAbstractTextDocumentLayout,
    QAccessible,
    QAccessibleAnnouncementEvent,
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QIcon,
    QImage,
    QPainter,
    QPalette,
    QTextDocument,
)
from PySide6.QtWidgets import QPushButton

from ability_icons import bundle_root
from gui import text_size
from gui.about import HOME_PAGE
from gui.build_render import BUILD_PART, COLUMNS, NO_BUILD, render_build_html
from gui.fight_render import _theme
from gui.keys import key_text
from player_build import ENCHANT_LABELS

# In the page's own pixels; the picture has SCALE as many, for the places
# that enlarge it (Discord's zoom, a large screen)
WIDTH, SCALE = 940, 2
MARGIN, LETTER_PX = 16, 12
STRIP_PX, LOGO_PX, NAME_PX = 40, 24, 17
APP_NAME = "ESO Log Tail"

# The button's label and what it says in its place, all with one Alt letter
COPY_LABEL, COPIED_LABEL, NOT_COPIED_LABEL = "&Copy as picture", "&Copied", "&Could not copy"
COPY_TIP = ("Copy this whole page as one picture to paste into Discord, with the fight and, unless Hide names "
            f"hides it, the player's name at its top ({key_text('Alt+C')})")
HELD_TIP = "Another program was using the clipboard: copy it again"
NO_PICTURE_TIP = "The picture could not be made"
COPIED_MS = 2000  # how long it says Copied; Could not copy stays
AGAIN_MS, COPY_FOR_MS = 100, 1000  # between two tries at the clipboard, and for how long


def _width(font: QFont) -> int:
    """How wide a page in *font* is laid out: WIDTH, or in a wider font what
    the longest enchant takes to stand on one line, with 6 px of padding and
    4 for Qt's rounding of the columns."""
    share = next(width for title, width, _align in COLUMNS if title == "Enchant") / 100
    letters = QFontMetricsF(font)
    need = max(letters.horizontalAdvance(label) for label in ENCHANT_LABELS.values()) + 10
    return max(WIDTH, math.ceil(need / share) + 2 * MARGIN)


def lay_out(page: QTextDocument, view, entry, unit_id, dark: bool, names) -> None:
    """Fill *page* with the player's Build page for a picture, in the
    letters and colours of *view*, the window's own page."""
    font = QFont(view.font())
    # In points, from which the page sizes its title and small print, at the
    # dots per inch Qt lays text out and paints pictures with
    font.setPointSizeF(LETTER_PX * 72 / QImage(1, 1, QImage.Format_RGB32).logicalDpiY())
    font.setHintingPreference(QFont.PreferNoHinting)
    page.setDefaultFont(font)
    page.setDocumentMargin(MARGIN)
    with text_size.at_default():
        # No links: nobody can follow one in a picture, and with them a
        # build issue names their targets
        page.setHtml(render_build_html(
            entry, unit_id, dark=dark, icons=view.icons, base_pt=font.pointSizeF(),
            text_color=view.palette().color(QPalette.Text).name(), names=names, part=BUILD_PART, picture=True))
    page.setTextWidth(_width(font))


def build_picture(view, entry, unit_id, dark: bool, names) -> QImage | None:
    """The Build page of the player *unit_id* in the fight *entry* as a
    picture, under the Hide names mask *names*, from *view*, the window's
    own Build page; None when there is no memory for one.

    An error on the way, one from an icon while Qt paints too, is raised
    with the painter closed: left open on a picture that is freed, it ends
    the process."""
    page = QTextDocument(view)
    try:
        lay_out(page, view, entry, unit_id, dark, names)
        width, height = int(page.textWidth()), math.ceil(page.size().height())
        picture = QImage(QSize(width, height + STRIP_PX) * SCALE, QImage.Format_ARGB32)
        if picture.isNull():
            return None
        palette = view.palette()
        # A style's Base may be see-through: it lies over the window's colour
        ground = palette.color(QPalette.Window)
        ground.setAlpha(255)
        picture.fill(ground)
        with QPainter(picture) as painter:
            painter.scale(SCALE, SCALE)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.fillRect(QRectF(0, 0, width, height + STRIP_PX), palette.color(QPalette.Base))
            context = QAbstractTextDocumentLayout.PaintContext()
            context.palette = palette
            page.documentLayout().draw(painter, context)
            _draw_strip(painter, QRectF(0, height, width, STRIP_PX), page.defaultFont(), palette, _theme(dark))
    finally:
        # Not before it is painted, which is when Qt asks for the icons
        page.setParent(None)
    picture = picture.convertToFormat(QImage.Format_RGB32)
    return None if picture.isNull() else picture


def _draw_strip(painter: QPainter, strip: QRectF, font: QFont, palette: QPalette, theme: dict) -> None:
    """The strip under the page: a thin line, the app's icon and name, and
    its home page at the right. The icon file is not in a checkout of the
    source, where the name stands alone."""
    painter.fillRect(QRectF(strip.left(), strip.top(), strip.width(), 1), QColor(theme["frame_border"]))
    row = strip.adjusted(MARGIN, 1, -MARGIN, 0)
    painter.setFont(font)
    painter.setPen(QColor(theme["muted"]))
    painter.drawText(row, Qt.AlignVCenter | Qt.AlignRight, HOME_PAGE)
    # Through QIcon, which picks the file's picture of this size: read as an
    # image, an .ico gives its first, of 16 pixels
    logo = QIcon(str(bundle_root() / "icon.ico")).pixmap(QSize(LOGO_PX, LOGO_PX) * SCALE, 1.0)
    if not logo.isNull():
        painter.drawPixmap(QRectF(row.left(), row.center().y() - LOGO_PX / 2, LOGO_PX, LOGO_PX), logo,
                           QRectF(logo.rect()))
        row.setLeft(row.left() + LOGO_PX + 8)
    font = QFont(font)
    font.setBold(True)
    font.setPointSizeF(font.pointSizeF() * NAME_PX / LETTER_PX)
    painter.setFont(font)
    painter.setPen(palette.color(QPalette.Text))
    painter.drawText(row, Qt.AlignVCenter, APP_NAME)


def put_on_clipboard(picture: QImage) -> QMimeData | None:
    """Put *picture* on the clipboard: the data it holds now, or None when
    it did not take it.

    It is asked for its data and that compared with the object given, which
    reads nothing: reading it back waits for as long as another program has
    it. ownsClipboard() is always False on macOS and offscreen. On macOS and
    Wayland a refusal cannot be told, by Qt's source: the object comes back
    either way.

    Being made in Python, the object must go before Python does. Qt frees it
    with the QApplication, and the app ended normally after a copy on Windows
    and on X11; offscreen it is freed later, so tests/conftest.py clears the
    clipboard when a run ends."""
    given = QMimeData()
    given.setImageData(picture)
    clipboard = QGuiApplication.clipboard()
    clipboard.setMimeData(given)
    return given if clipboard.mimeData() is given else None


class CopyPictureButton(QPushButton):
    """Copy as picture: puts the picture it is given on the clipboard and
    says in place of its label how that went (see the module notes). The
    window makes the picture, and says when its page changes."""

    def __init__(self, parent=None):
        super().__init__(COPY_LABEL, parent)
        self.setAutoDefault(False)  # else Enter anywhere in the dialog presses it
        self._has_build = True
        self._picture = None  # the one the clipboard has not taken yet
        self._give_up = 0.0  # when to stop offering it
        self._given = None  # what the clipboard took last
        self._page = None  # the page on screen, as the window tells one from another
        self._same_page = True  # whether it is still as it was at the press
        self._again = QTimer(self)
        self._again.setSingleShot(True)
        self._again.setInterval(AGAIN_MS)
        self._again.timeout.connect(self._offer_again)
        self._copied = QTimer(self)
        self._copied.setSingleShot(True)
        self._copied.setInterval(COPIED_MS)
        self._copied.timeout.connect(self._ready)

    def page_changed(self, page, has_build: bool) -> None:
        """*page*, the fight and the player, is on screen: another page than
        before, or the same one drawn afresh. Copied was said of what was
        there before. Could not copy is about the clipboard, and stays while
        the page is the same player's, or a tab opened within the second it
        tries for would hide that it failed. A picture the clipboard has not
        taken yet is still offered. *has_build*: whether the log gave a
        build for the player; without one there is no page to copy."""
        failed = page == self._page and self.text() == NOT_COPIED_LABEL
        self._page = page
        self._same_page = False
        self._has_build = has_build
        self.setEnabled(has_build)
        if not failed:
            self._ready()

    def is_copied(self) -> bool:
        """Whether the page is on the clipboard already: the button says so
        and nothing else has been copied since, in any program."""
        return self.text() == COPIED_LABEL and QGuiApplication.clipboard().mimeData() is self._given

    def copy(self, picture: QImage | None) -> None:
        """Put *picture* on the clipboard and say how it went; None is one
        that could not be made, which leaves the clipboard as it is."""
        self._again.stop()
        self._ready()
        self._same_page = True
        self._picture = picture
        if picture is None:
            self._say(NOT_COPIED_LABEL, NO_PICTURE_TIP)
            return
        self._give_up = time.monotonic() + COPY_FOR_MS / 1000
        self._offer()

    def withdraw(self) -> None:
        """Offer a picture that still waits for the clipboard no more, and
        say so: the names in it have been hidden since the press
        (PlayerWindow.refresh)."""
        if self._again.isActive():
            self._again.stop()
            self._refused()

    def _offer_again(self) -> None:
        if QGuiApplication.clipboard().ownsClipboard():
            self._refused()  # something else was copied in the app since
        else:
            self._offer()

    def _offer(self) -> None:
        given = put_on_clipboard(self._picture)
        if given is None and time.monotonic() < self._give_up:
            self._again.start()
            return
        if given is None:
            self._refused()
            return
        self._picture = None
        self._given = given
        if self._same_page:
            self._say(COPIED_LABEL)
            self._copied.start()

    def _refused(self) -> None:
        """Whatever page is up now: what would be pasted is not the picture."""
        self._picture = None
        self._say(NOT_COPIED_LABEL, HELD_TIP)

    def _say(self, label: str, reason: str = "") -> None:
        """*label* in place of the button's own, at least as wide, and with
        the *reason* of a failure as its hover. A screen reader is told what
        Windows does not tell it: a button's new name while the focus is
        elsewhere, as after Alt+C from the page, and a new hover at all."""
        self.setMinimumWidth(self.width())
        self.setText(label)
        if reason:
            self.setToolTip(reason)
        word = label.replace("&", "")
        told = reason if self.hasFocus() else f"{word}. {reason}" if reason else word
        if told:
            QAccessible.updateAccessibility(QAccessibleAnnouncementEvent(self, told))

    def _ready(self) -> None:
        self._copied.stop()
        self.setMinimumWidth(0)
        self.setText(COPY_LABEL)
        self.setToolTip(COPY_TIP if self._has_build else NO_BUILD)
