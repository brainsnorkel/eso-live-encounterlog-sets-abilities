#!/usr/bin/env python3
"""A player's Build page as one picture (issue #553), offscreen: the words
the page has for a picture alone, what is drawn (gui.page_picture), and the
button that puts it on the clipboard. The button's place in the player
window is in test_player_window_gui.

Two things need a process of their own (TestInAProcessOfItsOwn): an error
while Qt paints, which ends the process if a painter is left open on the
picture, and the letters, whose faults only Windows' own platform shows."""

import copy
import json
import math
import os
import struct
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_build_window_gui import BuildGuiTestCase, _entry, _player, _slot
from tests.unit.test_player_window_gui import _wait_for
from tests.unit.test_taken_window_gui import _entry as _taken_entry

ROOT = Path(__file__).resolve().parents[2]

# A press of the button whose icons fail as Qt paints them, in a window at
# 150% text: what the button says, what is on the clipboard, the text size
# and what was logged
FAILING_ICONS = """
import json, sys
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication
app = QApplication([])
from build_session import fights
from gui import text_size
from gui.icon_cache import IconCache
from gui.player_window import BUILD_TAB, PlayerWindow


class Failing(IconCache):
    def has(self, stem):
        return True

    def image(self, stem, ring=None, phase=0.0):
        raise MemoryError


logged = []
sys.excepthook = lambda kind, value, trace: logged.append(kind.__name__)
text_size.apply(150)
clipboard = QGuiApplication.clipboard()
clipboard.setText("what was there")
window = PlayerWindow()
window.open(fights()[0], "1", BUILD_TAB, dark=False)
app.processEvents()
window.view(BUILD_TAB).icons = Failing()
window.copy_button.click()
print(json.dumps([window.copy_button.text(), clipboard.text(), text_size.percent(), logged]))
"""

# The picture of a build as the platform itself draws it, with no window
# shown: the screen's scale, the size, a digest of its pixels, and how many
# of those of the home page's grey letters have a colour
REAL_LETTERS = """
import hashlib, json
from PySide6.QtWidgets import QApplication
app = QApplication([])
from build_session import fights
from gui.fight_view import FightView
from gui.name_mask import NO_MASK
from gui.page_picture import STRIP_PX, build_picture
view = FightView()
picture = build_picture(view, fights()[0], "1", False, NO_MASK)
half, foot = picture.width() // 2, 2 * STRIP_PX - 4
address = picture.copy(half, picture.height() - foot, half, foot)
colors = [((p >> 16) & 255, (p >> 8) & 255, p & 255) for p in memoryview(address.constBits()).cast("I")]
print(json.dumps([app.devicePixelRatio(), [picture.width(), picture.height()],
                  hashlib.sha256(picture.constBits()).hexdigest(), len(set(colors)),
                  sum(max(color) - min(color) > 16 for color in colors)]))
"""


def _text(html):
    """*html* as Qt shows it, an icon as one character."""
    from PySide6.QtGui import QTextDocument
    document = QTextDocument()
    document.setHtml(html)
    return document.toPlainText().replace("\u00a0", " ")


def _named(*names, casts=True, **fields):
    """A bar of icons with these skills, each with its casts."""
    slots = [dict(_slot(n, name=name), **fields) for n, name in enumerate(names)]
    if casts:
        for n, slot in enumerate(slots):
            slot["casts"] = n
    return slots


class TestThePagesWords(BuildGuiTestCase):
    """What render_build_html adds for a picture, which nobody can hover
    over or read beside the window it came from."""

    def _page(self, entry, unit="1", **kwargs):
        from gui.build_render import BUILD_PART, render_build_html
        kwargs.setdefault("part", BUILD_PART)
        return render_build_html(entry, unit, icons=self._cache(), **kwargs)

    def _with(self, unit="1", **fields):
        entry = _entry()
        _player(entry, unit).update(copy.deepcopy(fields))
        return entry

    def test_the_skills_by_name_beside_their_icons(self):
        entry = self._with(front_bar_slots=_named("Fatecarver", "Quick Cloak"),
                           back_bar_slots=_named("Unstable Wall of Elements", "Barbed Trap", casts=False),
                           werewolf_share=0.4, werewolf_bar_slots=_named("Pounce", "Brutal Carnage"))
        picture = _text(self._page(entry, picture=True))
        for names in ("Fatecarver · Quick Cloak", "Unstable Wall of Elements · Barbed Trap",
                      "Pounce · Brutal Carnage"):
            self.assertIn(names, picture)
        # On the window's page the hover names an icon
        window = _text(self._page(entry))
        for name in ("Fatecarver", "Barbed Trap", "Pounce"):
            self.assertNotIn(name, window)

    def test_a_name_is_never_broken_over_two_lines(self):
        entry = self._with(back_bar_slots=_named("Unstable Wall of Elements", "Barbed Trap"))
        self.assertIn("Unstable&nbsp;Wall&nbsp;of&nbsp;Elements · Barbed&nbsp;Trap", self._page(entry, picture=True))

    def test_a_skills_name_is_escaped(self):
        entry = self._with(front_bar_slots=_named("<b>Bold</b> & Co"))
        self.assertIn("<b>Bold</b> & Co", _text(self._page(entry, picture=True)))

    def test_a_bar_of_names_does_not_name_them_twice(self):
        """Without an icon cache, or on an entry with no slots, the bar is
        its skills' names already."""
        from gui.build_render import BUILD_PART, render_build_html
        entry = self._with(front_bar_slots=[], front_bar=["Fatecarver"], back_bar_slots=_named("Barbed Trap"),
                           back_bar=["Barbed Trap"])
        self.assertEqual(_text(self._page(entry, picture=True)).count("Fatecarver"), 1)
        self.assertEqual(_text(render_build_html(entry, "1", part=BUILD_PART, picture=True)).count("Barbed Trap"), 1)

    def test_a_companions_skills_by_name(self):
        entry = _taken_entry()
        entry.players[2]["front_bar_slots"] = _named("Molten Blade", "Fiery Breath")
        self.assertIn("Molten Blade · Fiery Breath", _text(self._page(entry, "3", picture=True)))
        self.assertNotIn("Molten Blade", _text(self._page(entry, "3")))

    def test_what_the_marks_on_a_bar_mean(self):
        """The small print under the grid says what the figure under a
        skill is and, where a skill has one, the ring round it."""
        from gui.build_render import CASTS_NOTE, PIECES_NOTE, TAUNT_NOTE
        plain = self._with(front_bar_slots=_named("Fatecarver"))
        taunted = self._with(front_bar_slots=_named("Fatecarver"),
                             back_bar_slots=_named("Pierce Armor", taunt=True))
        uncounted = self._with(front_bar_slots=_named("Fatecarver", casts=False),
                               back_bar_slots=_named("Barbed Trap", casts=False))
        for entry, expected in ((plain, f"{PIECES_NOTE} {CASTS_NOTE}"),
                                (taunted, f"{PIECES_NOTE} {CASTS_NOTE} {TAUNT_NOTE}"),
                                (uncounted, PIECES_NOTE)):
            self.assertTrue(_text(self._page(entry, picture=True)).rstrip().endswith(expected), expected)
            self.assertTrue(_text(self._page(entry)).rstrip().endswith(PIECES_NOTE))

    def test_the_header_says_how_the_fight_ended_and_how_long_it_was(self):
        """As the window's own fight line does, on a player's page and a
        companion's."""
        entry = _entry()
        entry.pull = {"outcome": "wipe", "health_left": 62.0, "boss": entry.boss_name}
        player = _text(self._page(entry))
        self.assertIn(f"Scalecaller Peak [VET] · Wipe 62% · 1:00 · {entry.timestamp}", player)
        entry = _taken_entry()
        entry.pull = {"outcome": "kill", "boss": entry.boss_name}
        self.assertIn(f"· Kill · 1:40 · {entry.timestamp}", _text(self._page(entry, "3")))


def _flat(side, color):
    from PySide6.QtGui import QColor, QImage
    image = QImage(side, side, QImage.Format_ARGB32)
    image.fill(QColor(color))
    return image


def _count(picture, color):
    """How many of the *picture*'s pixels have exactly this colour."""
    from PySide6.QtGui import QColor
    return memoryview(picture.constBits()).cast("I").tolist().count(QColor(color).rgb())


def _write_ico(path, *images):
    """An .ico holding these pictures, each as a PNG, as the app's does."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    head, body, start = struct.pack("<3H", 0, 1, len(images)), b"", 6 + 16 * len(images)
    for image in images:
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.WriteOnly)
        image.save(buffer, "PNG")
        png = bytes(data)
        head += struct.pack("<4B2H2I", image.width(), image.height(), 0, 0, 1, 32, len(png), start + len(body))
        body += png
    path.write_bytes(head + body)


class TestThePicture(BuildGuiTestCase):
    """gui.page_picture.build_picture. The icons are plain red squares."""

    def setUp(self):
        super().setUp()
        from gui import text_size
        from gui.fight_view import FightView
        self.view = FightView(icons=self._cache())
        self.addCleanup(self.view.deleteLater)
        self.addCleanup(text_size.apply, text_size.DEFAULT_PCT)  # the application font is shared

    def _picture(self, entry=None, unit="1", dark=False, names=None):
        from gui.name_mask import NO_MASK
        from gui.page_picture import build_picture
        return build_picture(self.view, entry or _entry(), unit, dark, names or NO_MASK)

    def _page(self, entry=None, unit="1", dark=False, names=None):
        """The page the picture is painted from."""
        from PySide6.QtGui import QTextDocument

        from gui.name_mask import NO_MASK
        from gui.page_picture import lay_out
        page = QTextDocument(self.view)
        self.addCleanup(page.setParent, None)
        lay_out(page, self.view, entry or _entry(), unit, dark, names or NO_MASK)
        return page

    def test_its_size_and_that_nothing_in_it_is_see_through(self):
        """Twice the page's, with the strip under it; with an alpha
        channel, programs that read the older bitmap format get the picture
        moved by three pixels."""
        from PySide6.QtGui import QImage

        from gui.page_picture import STRIP_PX
        picture, page = self._picture(), self._page()
        self.assertEqual(picture.width(), 2 * page.textWidth())
        self.assertGreaterEqual(picture.width(), 1880)
        self.assertEqual(picture.height(), 2 * (math.ceil(page.size().height()) + STRIP_PX))
        self.assertEqual(picture.format(), QImage.Format_RGB32)

    def test_a_piece_of_gear_on_one_line(self):
        """The longest enchant of a ring too, in letters wider than those
        of Windows, as the ones here are: the page is as much wider."""
        entry = _entry()
        ring = next(row for row in _player(entry, "1")["gear"] if row["slot"] == "RING1")
        ring["enchant"] = "DECREASE_PHYSICAL_DAMAGE"
        page = self._page(entry)
        page.size()  # laid out
        found = page.find("Decrease Physical Harm")
        self.assertFalse(found.isNull())
        self.assertEqual(found.block().layout().lineCount(), 1)

    def test_the_page_it_is_painted_from(self):
        """The whole Build page under a header that names the player and the
        fight, with the words for a picture, and no link's address: nobody
        can follow one there."""
        page = self._page()
        text = page.toPlainText().replace("\u00a0", " ")
        for expected in ("@brainsnorkel · Pïque", "Scalecaller Peak [VET]", "Damage Ability", "Enchant quality",
                         "Under a skill: its casts in this fight."):
            self.assertIn(expected, text)
        self.assertNotIn("eso-hub.com", page.toHtml())

    def test_the_icons_are_in_it(self):
        self.assertGreater(_count(self._picture(), "#ff0000"), 2 * 70 * 70)

    def test_a_hidden_name_is_hidden_in_it(self):
        """Under the Hide names mask another player's picture has not their
        name; that of whoever logged the fight stays, as on the page."""
        from gui.name_mask import NameMask
        entry = _entry()
        hide = NameMask.for_entry(entry, True)
        self.assertNotEqual(self._picture(entry, "2", names=hide), self._picture(entry, "2"))
        self.assertEqual(self._picture(entry, "1", names=hide), self._picture(entry, "1"))
        shown, hidden = (self._page(entry, "2", names=names).toPlainText() for names in (None, hide))
        for name in ("@dualwield", "Stabby"):
            self.assertIn(name, shown)
            self.assertNotIn(name, hidden)

    def test_the_same_at_every_text_size(self):
        from gui import text_size
        pictures = []
        for pct in (100, 80, 150, 200):
            text_size.apply(pct)
            pictures.append(self._picture())
            self.assertEqual(text_size.percent(), pct)
        for pct, picture in zip((80, 150, 200), pictures[1:]):
            self.assertEqual(picture, pictures[0], pct)

    def test_its_letters(self):
        """12 pixels in the page's own font, without hinting, whose rounding
        to whole pixels shows at twice the size."""
        from PySide6.QtGui import QFont, QImage

        from gui import text_size
        for pct in (100, 150):
            text_size.apply(pct)
            font = self._page().defaultFont()
            pixels = font.pointSizeF() * QImage(1, 1, QImage.Format_RGB32).logicalDpiY() / 72
            self.assertAlmostEqual(pixels, 12, 3)
            self.assertEqual(font.hintingPreference(), QFont.PreferNoHinting)
            self.assertEqual(font.family(), self.view.font().family())

    def test_its_ground_and_letters_are_the_pages_own(self):
        """A high contrast theme's too, where no letter has a color of the
        app's own palette or theme, a hidden name's neither, and a ground
        that is partly see through as it looks over the window's."""
        from PySide6.QtGui import QColor, QGuiApplication, QPalette

        from gui.fight_render import _theme
        from gui.name_mask import NameMask
        others = [QGuiApplication.palette().color(QPalette.Text).name(), _theme(True)["text"]]
        palette = QPalette(self.view.palette())
        palette.setColor(QPalette.Base, QColor("#000040"))
        palette.setColor(QPalette.Text, QColor("#ffff00"))
        self.view.setPalette(palette)
        picture = self._picture(dark=True)
        for x, y in ((0, 0), (picture.width() - 1, picture.height() - 1)):
            self.assertEqual(picture.pixelColor(x, y).name(), "#000040")
        self.assertGreater(_count(picture, "#ffff00"), 1000)
        self.assertEqual([_count(picture, other) for other in others], [0, 0], others)
        self.assertIn("color=ffff00", self._page(unit="2", names=NameMask.for_entry(_entry(), True)).toHtml())
        palette.setColor(QPalette.Window, QColor("#ffffff"))
        palette.setColor(QPalette.Base, QColor(0, 0, 0, 102))
        self.view.setPalette(palette)
        self.assertEqual(self._picture().pixelColor(0, 0).name(), "#999999")

    def test_the_theme_of_the_window(self):
        from gui.fight_render import _theme
        for dark in (True, False):
            page = self._page(dark=dark).toHtml()
            self.assertIn(_theme(dark)["muted"], page)
            self.assertNotIn(_theme(not dark)["muted"], page)

    def test_the_strip_at_its_foot(self):
        """The app's icon, from the 48 pixel picture its file has, before
        the name; the name alone when the file is missing, as in a checkout
        of the source."""
        from gui.page_picture import STRIP_PX
        with mock.patch("gui.page_picture.bundle_root", return_value=self.icons_root):
            bare = self._picture()
            _write_ico(self.icons_root / "icon.ico", _flat(16, "#0000ff"), _flat(48, "#00ff00"))
            picture = self._picture()
        self.assertEqual((_count(picture, "#00ff00"), _count(picture, "#0000ff")), (48 * 48, 0))
        self.assertEqual(picture.size(), bare.size())
        width, page = picture.width(), picture.height() - 2 * STRIP_PX
        self.assertEqual(picture.copy(0, 0, width, page), bare.copy(0, 0, width, page))
        ground = bare.pixelColor(0, 0).name()
        for edge in (32, width - 32 - 200):  # the name at the left, the address at the right
            words = bare.copy(edge, page + 4, 200, 2 * STRIP_PX - 4)
            self.assertLess(_count(words, ground), words.width() * words.height() - 500, edge)

    def test_no_memory_for_it(self):
        with mock.patch("gui.page_picture.SCALE", 100_000), mock.patch("gui.page_picture.QPainter") as painter:
            self.assertIsNone(self._picture())
        painter.assert_not_called()

    def test_nothing_is_left_behind(self):
        """The page it is painted from is the view's child for as long as
        that takes, after an error too, and so is the text size."""
        from PySide6.QtGui import QTextDocument

        from gui import text_size
        text_size.apply(150)
        before = len(self.view.findChildren(QTextDocument))
        self._picture()
        with mock.patch("gui.page_picture.render_build_html", side_effect=ValueError):
            self.assertRaises(ValueError, self._picture)
        self.assertEqual(len(self.view.findChildren(QTextDocument)), before)
        self.assertEqual(text_size.percent(), 150)


class TestInAProcessOfItsOwn(unittest.TestCase):

    def _said_by(self, code, **env):
        run = subprocess.run(
            [sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, timeout=120, check=False,
            env=dict(os.environ, PYTHONPATH=os.pathsep.join((str(ROOT / "src"), str(ROOT / "tests" / "fixtures"))),
                     **env))
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        return json.loads(run.stdout.strip().splitlines()[-1])

    def test_an_error_while_qt_paints(self):
        """It is said on the button and logged, and the app runs on."""
        self.assertEqual(self._said_by(FAILING_ICONS, QT_QPA_PLATFORM="offscreen"),
                         ["&Could not copy", "what was there", 150, ["MemoryError"]])

    @unittest.skipUnless(sys.platform == "win32", "only Windows colours the edges of letters")
    def test_its_letters_as_windows_draws_them(self):
        """Without the coloured edges of a flat screen's stripes, and in the
        same places whatever the screen's scale."""
        ratios, pictures = [], []
        for scale in ("1", "2"):
            ratio, *picture, shades, coloured = self._said_by(REAL_LETTERS, QT_QPA_PLATFORM="windows",
                                                              QT_SCALE_FACTOR=scale)
            ratios.append(ratio)
            pictures.append(picture)
            self.assertEqual(picture[0][0], 1880)  # in Segoe UI
            self.assertGreater(shades, 10)
            self.assertEqual(coloured, 0)
        self.assertEqual(ratios[1], 2 * ratios[0])
        self.assertEqual(pictures[1], pictures[0])


class Held:
    """The clipboard while another program has it open: it takes nothing the
    first *times* it is asked to, and says nothing about it, as Qt's."""

    def __init__(self, times):
        from PySide6.QtGui import QGuiApplication
        self.times = times
        self.asked = 0
        self._real = QGuiApplication.clipboard()

    def setMimeData(self, data):
        self.asked += 1
        if self.asked > self.times:
            self._real.setMimeData(data)

    def mimeData(self):
        return self._real.mimeData()


class TestTheButton(BuildGuiTestCase):
    """What Copy as picture says, on its own: the window tells it when the
    page changes and gives it the pictures."""

    def setUp(self):
        super().setUp()
        from PySide6.QtGui import QGuiApplication

        from gui.page_picture import CopyPictureButton
        QGuiApplication.clipboard().setText("what was there")
        self.button = CopyPictureButton()
        self.addCleanup(self.button.deleteLater)
        self.button._again.setInterval(5)  # between two tries, 100 ms in the app
        self.button.page_changed(True)
        self.button.resize(self.button.sizeHint())
        self.told = []
        patcher = mock.patch("gui.page_picture.QAccessible.updateAccessibility",
                             side_effect=lambda event: self.told.append(event.message()))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _held(self, times):
        held = Held(times)
        patcher = mock.patch("gui.page_picture.QGuiApplication.clipboard", return_value=held)
        patcher.start()
        self.addCleanup(patcher.stop)
        return held

    def _says(self):
        return self.button.text().replace("&", "")

    def _on_the_clipboard(self):
        """The side of the picture on it, or its text."""
        from PySide6.QtGui import QGuiApplication
        there = QGuiApplication.clipboard().mimeData()
        return there.imageData().width() if there.hasImage() else there.text()

    def _tried(self, held, times):
        """The timer has had the button ask the clipboard *times* times."""
        self.assertTrue(_wait_for(lambda: held.asked >= times), held.asked)
        self.assertEqual(held.asked, times)

    def test_copied_for_a_moment_at_the_same_width(self):
        from gui.page_picture import COPY_TIP
        width = self.button.width()
        self.button._copied.setInterval(5)  # 2 s in the app
        self.assertEqual((self._says(), self.button.toolTip()), ("Copy as picture", COPY_TIP))
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual((self._says(), self.button.toolTip()), ("Copied", COPY_TIP))
        self.assertEqual(self._on_the_clipboard(), 7)
        self.assertEqual(self.button.minimumWidth(), width)
        self.assertTrue(_wait_for(lambda: self._says() == "Copy as picture"))
        self.assertEqual(self.button.minimumWidth(), 0)

    def test_every_label_has_the_same_alt_letter(self):
        from gui.page_picture import COPIED_LABEL, COPY_LABEL, NOT_COPIED_LABEL
        for label in (COPY_LABEL, COPIED_LABEL, NOT_COPIED_LABEL):
            self.button.setText(label)
            self.assertEqual(self.button.shortcut().toString(), "Alt+C", label)

    def test_it_tries_again_while_another_program_has_the_clipboard(self):
        held = self._held(2)
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual((held.asked, self._says(), self.told), (1, "Copy as picture", []))
        self._tried(held, 2)
        self.assertEqual((self._says(), self.told), ("Copy as picture", []))
        self._tried(held, 3)
        self.assertEqual((self._says(), self.told, self._on_the_clipboard()), ("Copied", ["Copied"], 7))
        self.assertFalse(self.button._again.isActive())

    def test_could_not_copy_stays_until_the_next_press(self):
        from gui.page_picture import HELD_TIP
        held = self._held(2)
        self.button.copy(_flat(7, "#2e7d32"))
        self.button._give_up = 0.0  # the second to try for is over
        self._tried(held, 2)
        self.assertEqual((self._says(), self.button.toolTip()), ("Could not copy", HELD_TIP))
        self.assertEqual(self.told, [f"Could not copy. {HELD_TIP}"])
        self.assertFalse(self.button._again.isActive() or self.button._copied.isActive())
        self.assertEqual((held.asked, self._on_the_clipboard()), (2, "what was there"))
        self.button.copy(_flat(9, "#2e7d32"))
        self.assertEqual((self._says(), self._on_the_clipboard()), ("Copied", 9))

    def test_a_picture_that_could_not_be_made(self):
        """It says so and leaves the clipboard alone, and an earlier one
        still waiting for it is not copied after all."""
        from gui.page_picture import NO_PICTURE_TIP
        held = self._held(1)
        self.button.copy(_flat(7, "#2e7d32"))
        self.button.copy(None)
        self.assertEqual((self._says(), self.button.toolTip()), ("Could not copy", NO_PICTURE_TIP))
        self.assertFalse(self.button._again.isActive())
        self.assertEqual((held.asked, self._on_the_clipboard()), (1, "what was there"))

    def test_the_page_changes_while_it_is_still_trying(self):
        """The picture of the press is copied all the same, and Copied is
        not said of the new page."""
        held = self._held(1)
        self.button.copy(_flat(7, "#2e7d32"))
        self.button.page_changed(True)
        self._tried(held, 2)
        self.assertEqual((self._says(), self.told, self._on_the_clipboard()), ("Copy as picture", [], 7))

    def test_a_failure_is_said_on_the_next_page_too(self):
        """What would be pasted is not what was asked for."""
        held = self._held(2)
        self.button.copy(_flat(7, "#2e7d32"))
        self.button.page_changed(True)
        self.button._give_up = 0.0
        self._tried(held, 2)
        self.assertEqual((self._says(), self._on_the_clipboard()), ("Could not copy", "what was there"))

    def test_another_page_takes_the_word_back(self):
        from gui.build_render import NO_BUILD
        from gui.page_picture import COPY_TIP
        self.button.copy(_flat(7, "#2e7d32"))
        self.button.page_changed(True)
        self.assertEqual((self._says(), self.button.toolTip()), ("Copy as picture", COPY_TIP))
        self.assertFalse(self.button._copied.isActive())
        self.button.copy(None)
        self.button.page_changed(False)
        self.assertEqual((self._says(), self.button.toolTip()), ("Copy as picture", NO_BUILD))
        self.assertFalse(self.button.isEnabled())

    def test_whether_the_page_is_on_the_clipboard_already(self):
        """Only while the button says Copied, and only until something else
        is copied: many texts, one of whose data may get the freed picture's
        place in memory."""
        from PySide6.QtGui import QGuiApplication
        self.assertFalse(self.button.is_copied())
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertTrue(self.button.is_copied())
        for number in range(200):
            QGuiApplication.clipboard().setText(str(number))
            self.assertFalse(self.button.is_copied())
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertTrue(self.button.is_copied())
        self.button.page_changed(True)
        self.assertFalse(self.button.is_copied())

    def test_a_screen_reader_is_told_when_the_button_has_not_the_focus(self):
        """With the focus on it, it hears the button's new name."""
        from PySide6.QtGui import QAccessible
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual(self.told, ["Copied"])
        read = QAccessible.queryAccessibleInterface(self.button)
        self.assertEqual((read.text(QAccessible.Name), read.text(QAccessible.Description)),
                         ("Copied", self.button.toolTip()))
        with mock.patch.object(type(self.button), "hasFocus", return_value=True):
            self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual(self.told, ["Copied"])


if __name__ == "__main__":
    unittest.main()
