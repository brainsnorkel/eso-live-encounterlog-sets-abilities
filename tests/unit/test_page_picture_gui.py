#!/usr/bin/env python3
"""A player's Build page as one picture (issue #553), offscreen: the words
the page has for a picture alone, what is drawn (gui.page_picture), and the
button that puts it on the clipboard. The button's place in the player
window is in test_player_window_gui.

Two things need a process of their own (TestInAProcessOfItsOwn): an error
while Qt paints, which ends the process if a painter is left open on the
picture, and the letters, whose faults only Windows' own platform shows."""

import copy
import itertools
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
from tests.unit.test_gui import HAVE_QT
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
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
app = QApplication([])
app.setFont(QFont("Segoe UI", 9))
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
        entry.players[2].update(front_bar_slots=_named("Molten Blade", "Fiery Breath"),
                                damage={"total": 9000, "kinds": [["direct", 9000]]})
        picture = _text(self._page(entry, "3", picture=True))
        self.assertIn("Molten Blade · Fiery Breath", picture)
        self.assertNotIn("Molten Blade", _text(self._page(entry, "3")))
        # Damage dealt has a tab of its own
        self.assertIn("Damage dealt", _text(self._page(entry, "3", part=None)))
        self.assertNotIn("Damage dealt", picture)

    def test_what_the_marks_on_a_bar_mean(self):
        """The small print under the grid says what the figure under a
        skill is and, where a skill has one, the ring round it."""
        from gui.build_render import CASTS_NOTE, NO_GEAR, PIECES_NOTE, TAUNT_NOTE
        bars = ("front_bar_slots", "back_bar_slots", "werewolf_bar_slots")
        cases = [(self._with(front_bar_slots=_named("Fatecarver")), f"{PIECES_NOTE} {CASTS_NOTE}")]
        for counted, ringed in itertools.product((True, False), (None, *bars)):  # the one bar with a ring
            entry = self._with(werewolf_share=0.4, **{
                bar: _named("Pierce Armor", casts=counted, **({"taunt": True} if bar == ringed else {})) for bar in bars})
            cases.append((entry, " ".join([PIECES_NOTE] + [CASTS_NOTE] * counted + [TAUNT_NOTE] * bool(ringed))))
        for entry, expected in cases:
            self.assertTrue(_text(self._page(entry, picture=True)).rstrip().endswith(expected), expected)
            self.assertTrue(_text(self._page(entry)).rstrip().endswith(PIECES_NOTE))
            # A log can carry the skills without the gear, whose note is then
            # not there to add to
            _player(entry, "1")["gear"] = []
            marks = expected.removeprefix(PIECES_NOTE).strip()
            self.assertTrue(_text(self._page(entry, picture=True)).rstrip().endswith(f"{NO_GEAR}\n{marks}".strip()))
            self.assertTrue(_text(self._page(entry)).rstrip().endswith(NO_GEAR))

    def test_a_possible_build_issue_without_its_link(self):
        """Nobody can follow a link in a picture, nor read where it goes. A
        finding about a Champion Point star brings its page with it, and
        needs no map of links for one."""
        finding = {"rule": "second-star", "title": "Exploiter was no use", "detail": "Off Balance was never up.",
                   "set": "", "skill": "", "star": "Exploiter", "star_url": "https://eso-hub.com/en/exploiter"}
        entry = self._with(build_issues=[finding])
        self.assertIn("Exploiter on ESO-Hub", _text(self._page(entry)))
        picture = self._page(entry, picture=True)
        self.assertIn("Exploiter was no use", _text(picture))
        self.assertNotIn("ESO-Hub", _text(picture))
        self.assertNotIn("eso-hub.com", picture)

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

    def test_the_header_has_what_the_windows_fight_line_has(self):
        """In its order, whatever the fight lacks, and with names that look
        like markup as they are."""
        from gui.player_window import fight_line
        for gone in ((), ("zone_name",), ("pull",), ("zone_name", "pull", "timestamp")):
            entry = _entry()
            entry.boss_name, entry.zone_name = "<i>One</i> & Two", "<b>Here</b> & There"
            entry.pull = {"outcome": "wipe", "health_left": 62.0, "boss": "<u>Three</u>"}
            for field in gone:
                setattr(entry, field, "" if field != "pull" else None)
            line = fight_line(entry).replace(" VET", " [VET]")
            self.assertIn(f"\n{line} · Build as logged", _text(self._page(entry)), gone)


def _flat(side, color):
    from PySide6.QtGui import QColor, QImage
    image = QImage(side, side, QImage.Format_ARGB32)
    image.fill(QColor(color))
    return image


def _count(picture, color):
    """How many of the *picture*'s pixels have exactly this colour."""
    from PySide6.QtGui import QColor
    return memoryview(picture.constBits()).cast("I").tolist().count(QColor(color).rgb())


def _ink(picture):
    """(left, top, right, bottom) of what is drawn on the *picture*'s ground."""
    width, pixels = picture.width(), memoryview(picture.constBits()).cast("I").tolist()
    places = [divmod(at, width) for at, pixel in enumerate(pixels) if pixel != pixels[0]]
    rows, columns = zip(*places)
    return min(columns), min(rows), max(columns) + 1, max(rows) + 1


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
        """Twice the page's, with the strip under it, whose ends are at the
        page's margins; with an alpha channel, programs that read the older
        bitmap format get the picture moved by three pixels."""
        from PySide6.QtGui import QImage

        from gui.page_picture import MARGIN, STRIP_PX
        picture, page = self._picture(), self._page()
        self.assertEqual(page.documentMargin(), MARGIN)
        self.assertEqual(picture.width(), 2 * page.textWidth())
        self.assertGreaterEqual(picture.width(), 1880)
        self.assertEqual(picture.height(), 2 * (math.ceil(page.size().height()) + STRIP_PX))
        self.assertEqual(picture.format(), QImage.Format_RGB32)

    def test_a_piece_of_gear_on_one_line(self):
        """The longest enchant and a long set name too, in letters wider
        than those of Windows, as the ones here are: the page is as much
        wider. So is it for an enchant the app does not know yet."""
        from player_build import ENCHANT_LABELS
        entry = _entry()
        ring = next(row for row in _player(entry, "1")["gear"] if row["slot"] == "RING1")
        ring.update(set="Perfected Slivers of the Null Arca", mythic=False)
        for enchant, label in (("DECREASE_PHYSICAL_DAMAGE", "Decrease Physical Harm"),
                               ("REDUCE_FEAT_COST", "Reduce Magicka and Stamina Cost")):
            ring["enchant"] = enchant
            with mock.patch.dict(ENCHANT_LABELS, {enchant: label}):
                page = self._page(entry)
            page.size()  # laid out
            for text in (label, ring["set"]):
                found = page.find(text)
                self.assertFalse(found.isNull(), text)
                self.assertEqual(found.block().layout().lineCount(), 1, text)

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
        """Brought to their size smoothly: where an icon goes from red to
        blue it has colors between the two."""
        self.assertGreater(_count(self._picture(), "#ff0000"), 2 * 70 * 70)
        icon = _flat(40, "#ff0000")
        for x, y in itertools.product(range(20, 40), range(40)):
            icon.setPixelColor(x, y, "#0000ff")
        for file in self.icons_root.glob("*.png"):
            icon.save(str(file))
        self.view.icons = self._cache()
        picture = self._picture()  # named: its bytes go with it
        pixels = memoryview(picture.constBits()).cast("I").tolist()
        between = [p for p in pixels if not p & 0x00FF00 and p & 0xFF0000 and p & 0x0000FF]
        self.assertGreater(len(between), 2 * 72)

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
        own = QFont(self.view.font())
        own.setFamily("A Family Of Its Own")
        self.view.setFont(own)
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
        palette.setColor(QPalette.Window, QColor(255, 0, 0, 128))  # nothing is under a window
        palette.setColor(QPalette.Base, QColor(0, 0, 0, 102))
        self.view.setPalette(palette)
        self.assertEqual(self._picture().pixelColor(0, 0).name(), "#990000")

    def test_the_theme_of_the_window(self):
        from gui.fight_render import _theme
        for dark in (True, False):
            page = self._page(dark=dark).toHtml()
            self.assertIn(_theme(dark)["muted"], page)
            self.assertNotIn(_theme(not dark)["muted"], page)

    def test_the_strip_at_its_foot(self):
        """Under a line across the page: the app's icon, from the 48 pixel
        picture its file has, before the name, larger than the rest and in
        the page's own color, and the address, muted. The name alone, at the
        margin, when the file is missing, as in a checkout of the source."""
        from PySide6.QtGui import QPalette

        from gui import about
        from gui.fight_render import _theme
        from gui.page_picture import APP_NAME, HOME_PAGE, STRIP_PX
        striped = _flat(48, "#00ff00")
        for x, y in itertools.product(range(0, 48, 2), range(48)):
            striped.setPixelColor(x, y, "#ff00ff")
        text = self.view.palette().color(QPalette.Text).name()
        for dark in (False, True):
            (self.icons_root / "icon.ico").unlink(missing_ok=True)
            with mock.patch("gui.page_picture.bundle_root", return_value=self.icons_root):
                bare = self._picture(dark=dark)
                _write_ico(self.icons_root / "icon.ico", _flat(16, "#0000ff"), striped)
                picture = self._picture(dark=dark)
            self.assertEqual(picture.size(), bare.size())
            width, page = picture.width(), picture.height() - 2 * STRIP_PX
            self.assertEqual(picture.copy(0, 0, width, page), bare.copy(0, 0, width, page))
            half, foot = width // 2, 2 * STRIP_PX
            logo = picture.copy(0, page, half, foot)
            self.assertEqual([_count(logo, color) for color in ("#00ff00", "#ff00ff", "#0000ff")],
                             [24 * 48, 24 * 48, 0])
            for x, y in itertools.product((0, width - 1), (page, page + 1)):
                self.assertEqual(bare.pixelColor(x, y).name(), _theme(dark)["frame_border"])
            name, address = (bare.copy(x, page + 2, half, foot - 2) for x in (0, half))
            muted = _theme(dark)["muted"]
            self.assertEqual([_count(name, color) > 100 for color in (text, muted)], [True, False])
            self.assertEqual([_count(address, color) > 100 for color in (text, muted)], [False, True])
            (left, top, _right, bottom), (_left, high, right, low) = _ink(name), _ink(address)
            self.assertIn(left - 32, range(8))
            self.assertIn(half - 32 - right, range(8))
            self.assertGreater(bottom - top, 1.2 * (low - high))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertTrue(readme.startswith(f"# {APP_NAME}\n"))
        # The one About shows, which its test holds to the README's; the README
        # has the long address too, so it cannot tell the two apart
        self.assertEqual(HOME_PAGE, about.HOME_PAGE)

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


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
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
            self.assertEqual(picture[0][0], 1880)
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
        self.owned = False  # a refused copy leaves the app nothing there
        self._real = QGuiApplication.clipboard()

    def setMimeData(self, data):
        self.asked += 1
        if self.asked > self.times:
            self._real.setMimeData(data)

    def ownsClipboard(self):
        return self.owned

    def copied(self, text, in_the_app):
        """*text* is copied, once the other program has let go of it."""
        self._real.setText(text)
        self.owned = in_the_app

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
        self.button.page_changed("a player's page", True)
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

    def _again(self):
        """The timer's next try, without the wait for it."""
        self.assertTrue(self.button._again.isActive())
        self.button._again.stop()
        self.button._again.timeout.emit()

    def test_copied_for_a_moment_at_the_same_width(self):
        from gui.page_picture import COPY_TIP
        width, most = self.button.width(), self.button.maximumWidth()
        self.assertEqual(self.button._copied.interval(), 2000)
        self.button._copied.setInterval(5)
        self.assertEqual((self._says(), self.button.toolTip()), ("Copy as picture", COPY_TIP))
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual((self._says(), self.button.toolTip()), ("Copied", COPY_TIP))
        self.assertEqual(self._on_the_clipboard(), 7)
        self.assertEqual(self.button.minimumWidth(), width)
        self.assertIsNone(self.button._picture)  # 11 MB, for as long as the window lives
        self.assertTrue(_wait_for(lambda: self._says() == "Copy as picture"))
        self.assertEqual((self.button.minimumWidth(), self.button.maximumWidth()), (0, most))

    def test_every_label_has_the_same_alt_letter(self):
        from gui.page_picture import COPIED_LABEL, COPY_LABEL, NOT_COPIED_LABEL
        for label in (COPY_LABEL, COPIED_LABEL, NOT_COPIED_LABEL):
            self.button.setText(label)
            self.assertEqual(self.button.shortcut().toString(), "Alt+C", label)

    def test_it_tries_again_while_another_program_has_the_clipboard(self):
        held = self._held(2)
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual((held.asked, self._says(), self.told), (1, "Copy as picture", []))
        self._again()
        self.assertEqual((held.asked, self._says(), self.told), (2, "Copy as picture", []))
        self._again()
        self.assertEqual((self._says(), self.told, self._on_the_clipboard()), ("Copied", ["Copied"], 7))
        self.assertFalse(self.button._again.isActive())

    def test_for_how_long_it_tries(self):
        """Every tenth of a second, for a second."""
        self._held(100)
        self.assertEqual(self.button._again.interval(), 100)
        with mock.patch("gui.page_picture.time.monotonic", return_value=50.0) as now:
            self.button.copy(_flat(7, "#2e7d32"))
            now.return_value = 50.9
            self._again()
            self.assertEqual((self._says(), self.button._again.isActive()), ("Copy as picture", True))
            now.return_value = 51.1
            self._again()
        self.assertEqual((self._says(), self.button._again.isActive()), ("Could not copy", False))

    def test_could_not_copy_stays_until_the_next_press(self):
        """With another picture on the clipboard too, a screenshot say."""
        from PySide6.QtGui import QGuiApplication

        from gui.page_picture import COPY_TIP, HELD_TIP
        QGuiApplication.clipboard().setImage(_flat(5, "#c62828"))
        held = self._held(3)
        self.button.copy(_flat(7, "#2e7d32"))
        self.button._give_up = 0.0  # the second to try for is over
        self._again()
        self.assertEqual((self._says(), self.button.toolTip()), ("Could not copy", HELD_TIP))
        self.assertEqual(self.told, [f"Could not copy. {HELD_TIP}"])
        self.assertFalse(self.button._again.isActive() or self.button._copied.isActive())
        self.assertEqual((held.asked, self._on_the_clipboard(), self.button._picture), (2, 5, None))
        self.button.copy(_flat(9, "#2e7d32"))
        self.assertEqual((self._says(), self.button.toolTip()), ("Copy as picture", COPY_TIP))
        self._again()
        self.assertEqual((self._says(), self.button.toolTip(), self._on_the_clipboard()), ("Copied", COPY_TIP, 9))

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

    def test_something_else_is_copied_in_the_app_while_it_is_still_trying(self):
        """The player copied that last, so it stays, and the button says
        that the picture is not there."""
        from gui.page_picture import HELD_TIP
        held = self._held(1)
        self.button.copy(_flat(7, "#2e7d32"))
        held.copied("copied since", in_the_app=True)
        self._again()
        self.assertEqual((self._says(), self.button.toolTip()), ("Could not copy", HELD_TIP))
        self.assertEqual((held.asked, self._on_the_clipboard()), (1, "copied since"))
        self.assertFalse(self.button._again.isActive())
        self.assertIsNone(self.button._picture)

    def test_the_program_that_had_the_clipboard_wrote_to_it(self):
        """A copy made before the press, and only finished after it."""
        held = self._held(1)
        self.button.copy(_flat(7, "#2e7d32"))
        held.copied("the other program's", in_the_app=False)
        self._again()
        self.assertEqual((self._says(), self._on_the_clipboard()), ("Copied", 7))

    def test_a_press_replaces_what_the_app_copied_before(self):
        held = self._held(0)
        held.copied("before", in_the_app=True)
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual((self._says(), self._on_the_clipboard()), ("Copied", 7))

    def test_the_page_changes_while_it_is_still_trying(self):
        """The picture of the press is copied all the same, and Copied is
        not said of the new page."""
        for page in ("a player's page", "another's"):  # drawn afresh, or another
            self._held(1)
            self.button.copy(_flat(7, "#2e7d32"))
            self.button.page_changed(page, True)
            self._again()
            self.assertEqual((self._says(), self.told, self._on_the_clipboard()), ("Copy as picture", [], 7), page)

    def test_a_failure_is_said_on_the_next_page_too(self):
        """What would be pasted is not what was asked for."""
        self._held(2)
        self.button.copy(_flat(7, "#2e7d32"))
        self.button.page_changed("another's", True)
        self.button._give_up = 0.0
        self._again()
        self.assertEqual((self._says(), self._on_the_clipboard()), ("Could not copy", "what was there"))

    def test_another_page_takes_the_word_back(self):
        """Copied goes with the same page drawn afresh too: it may not look
        as it did. Could not copy stays with it, being about what is on the
        clipboard."""
        from gui.build_render import NO_BUILD
        from gui.page_picture import COPY_TIP, NO_PICTURE_TIP
        for page in ("a player's page", "another's"):
            self.button.copy(_flat(7, "#2e7d32"))
            self.button.page_changed(page, True)
            self.assertEqual((self._says(), self.button.toolTip()), ("Copy as picture", COPY_TIP), page)
            self.assertFalse(self.button._copied.isActive())
        self.button.copy(None)
        self.button.page_changed("another's", True)
        self.assertEqual((self._says(), self.button.toolTip()), ("Could not copy", NO_PICTURE_TIP))
        self.button.page_changed("a player's page", False)
        self.assertEqual((self._says(), self.button.toolTip()), ("Copy as picture", NO_BUILD))
        self.assertFalse(self.button.isEnabled())

    def test_whether_the_page_is_on_the_clipboard_already(self):
        """Only while the button says Copied, and only until something else
        is copied: another picture, and many texts, one of whose data may
        get the freed picture's place in memory."""
        from PySide6.QtGui import QGuiApplication
        self.assertFalse(self.button.is_copied())
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertTrue(self.button.is_copied())
        QGuiApplication.clipboard().setImage(_flat(5, "#c62828"))
        self.assertFalse(self.button.is_copied())
        self.button.copy(_flat(7, "#2e7d32"))
        for number in range(200):
            QGuiApplication.clipboard().setText(str(number))
            self.assertFalse(self.button.is_copied())
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertTrue(self.button.is_copied())
        self.button.page_changed("a player's page", True)
        self.assertFalse(self.button.is_copied())

    def test_what_a_screen_reader_is_told(self):
        """With the focus on the button it hears its new name from Windows,
        which has no word for a new hover text: it is told the reason of a
        failure."""
        from PySide6.QtGui import QAccessible

        from gui.page_picture import NO_PICTURE_TIP
        self.button.copy(_flat(7, "#2e7d32"))
        self.assertEqual(self.told, ["Copied"])
        read = QAccessible.queryAccessibleInterface(self.button)
        self.assertEqual((read.text(QAccessible.Name), read.text(QAccessible.Description)),
                         ("Copied", self.button.toolTip()))
        self.button.copy(None)
        self.assertEqual(self.told.pop(), f"Could not copy. {NO_PICTURE_TIP}")
        with mock.patch.object(type(self.button), "hasFocus", return_value=True):
            self.button.copy(_flat(7, "#2e7d32"))
            self.assertEqual(self.told, ["Copied"])
            self.button.copy(None)
        self.assertEqual(self.told, ["Copied", NO_PICTURE_TIP])


if __name__ == "__main__":
    unittest.main()
