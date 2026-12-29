#!/usr/bin/env python3
"""The role icons in the fight replay (issue #556), offscreen: a badge's
member (icon, number, bar of health, line of damage shield) at every text
size, in each state and under a click; the badge on whole pixels; the
marks on their own: a tank's shield, a healer's cross, the arc of a damage
shield clear of the ring of health and of the selection's, the role in the
hover; and what the canvas makes of it all: every shield is on it, and no
ring on a number.

Where a badge goes is in test_positions_isometric_gui, the pages' icons are
in test_role_icons. The pictures are read at the offscreen platform's pixel
ratio, 1. What hangs on the digits' own shape is measured in the app's font on
Windows, in a process that has the system's fonts: on a runner with none a
digit is drawn as a box."""

import json
import math
import os
import random
import subprocess
import sys
import unittest
from itertools import pairwise
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT, _ensure_app
from tests.unit.test_positions_isometric_gui import IsoTestCase, player, unit

ROOT = Path(__file__).resolve().parents[2]
SIZES = range(100, 201, 10)
ROLES = ("T", "H", "D")
# Eight players at one place, in two rows, a role each by turns, the numbers
# of two digits among them
EIGHT = tuple((n, ROLES[n % 3]) for n in range(5, 13))


class BadgeTestCase(IsoTestCase):

    def setUp(self):
        super().setUp()
        from gui import text_size
        self.addCleanup(text_size.apply, text_size.percent())

    def _eight(self, at=(0.5, 0.5), dark=False, size=(600, 400), **more):
        """A canvas with EIGHT in one badge."""
        canvas = self._canvas([player(n, *at, role=role, **more) for n, role in EIGHT], size=size, tilted=False)
        canvas.dark = lambda: dark
        return canvas

    def _member(self, role="T", number=10, look=None, health=1.0, shield=0.0, dark=False, crossed=False,
                under=None):
        """A member alone on a page of the canvas's colour (*under*: of
        another), their icon about the middle: (the picture, the colours,
        the middle, the radius)."""
        from PySide6.QtGui import QColor, QImage, QPainter
        from PySide6.QtWidgets import QApplication

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        colours, r = pc.colors(dark), float(scaled_px(pc.RADIUS_PX))
        image = QImage(120, 120, QImage.Format_RGB32)
        image.fill(QColor(under) if under else colours["base"])
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        pc.draw_member(painter, colours, 60.0, 50.0, r, role, number, look or pc.ALIVE, health, shield,
                       pc.number_font(QApplication.font()), crossed)
        painter.end()
        return image, colours, (60, 50), r


def rows_of_ink(image, left, right, top, bottom, page) -> list:
    """The runs of rows [first, past the last) of that part of *image* that
    have a pixel far from the *page*'s lightness."""
    runs = []
    for y in range(top, bottom):
        if max(abs(image.pixelColor(x, y).lightness() - page) for x in range(left, right)) > 90:
            if runs and runs[-1][1] == y:
                runs[-1][1] = y + 1
            else:
                runs.append([y, y + 1])
    return runs


def alike(shade, colour, by=6) -> bool:
    """Whether two colours are one but for the last of an edge's smoothing."""
    return max(abs(shade.red() - colour.red()), abs(shade.green() - colour.green()),
               abs(shade.blue() - colour.blue())) <= by


def pixels(image, colour, box=None) -> set:
    """The pixels of *image*, or of *box* (left, top, right, bottom) of it,
    that are of *colour* to the last digit."""
    left, top, right, bottom = box or (0, 0, image.width(), image.height())
    return {(x, y) for x in range(left, right) for y in range(top, bottom)
            if image.pixelColor(x, y) == colour}


def member_rows() -> dict:
    """For each text size, a badge of two rows whose members all have a full
    damage shield: for each member, the row of the badge, the role and the
    runs of rows (rows_of_ink) their icon, number and bar take, from the
    badge's top."""
    from gui import text_size
    case, seen = TestABadge(), {}
    for percent in SIZES:
        text_size.apply(percent)
        canvas = case._eight(size=(900, 700))
        canvas.set_scene(canvas.scene()._replace(units=tuple(
            item._replace(state=item.state._replace(shield=100)) for item in canvas.scene().units)))
        ((pile,),) = canvas.layout()[1:]
        image, page = canvas.grab().toImage(), canvas.colours()["base"].lightness()
        seen[str(percent)] = [
            [place // 6, member.unit.role,
             [[a - int(pile.rect.top()), b - int(pile.rect.top())] for a, b in rows_of_ink(
                 image, int(box.left()), int(box.right()), int(box.top()), int(box.bottom()), page)]]
            for place, (member, box) in enumerate(zip(pile.members, pile.boxes))]
    return seen


def digits_outside() -> list:
    """Each number on its own mark, at each text size: [text size, role,
    number, how many of its pixels it paints off the mark's body], where
    that is any; and first how many pixels of digits were looked at."""
    from PySide6.QtCore import QPointF

    from gui import text_size
    from gui.positions_canvas import role_path
    case, out, seen = TestAMark(), [], 0
    for percent in SIZES:
        text_size.apply(percent)
        for role in ROLES:
            bare, _colours, (cx, cy), r = case._drawn(role, None, health=None)
            body = role_path(cx, cy, r, role)
            for number in (*range(1, 13), 20, 24):
                image, _colours, _middle, _r = case._drawn(role, number, health=None)
                rows = [y for y in range(cy - 24, cy + 24) if image.copy(0, y, 120, 1) != bare.copy(0, y, 120, 1)]
                digits = [(x, y) for y in rows for x in range(cx - 24, cx + 24)
                          if abs(image.pixelColor(x, y).lightness() - bare.pixelColor(x, y).lightness()) > 60]
                seen += len(digits)
                off = sum(not body.contains(QPointF(x + 0.5, y + 0.5)) for x, y in digits)
                if off:
                    out.append([percent, role, number, off])
    return [seen, out]


# The two above in the app's own font, printed as JSON: at Windows' 9 pt and at
# 11 pt, a common size on Linux
_FONT_SCRIPT = r"""
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/src", sys.argv[1] + "/tests/fixtures"]
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
app = QApplication([])
app.setFont(QFont("Segoe UI", int(sys.argv[2])))
from tests.unit import test_positions_badge_gui as badge
print(json.dumps({"rows": badge.member_rows(), "digits": badge.digits_outside()}))
"""


@unittest.skipUnless(HAVE_QT and sys.platform == "win32" and Path("C:/Windows/Fonts/segoeui.ttf").exists(),
                     "the app's own font is measured on Windows")
class TestInTheAppsFont(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QPA_FONTDIR="C:/Windows/Fonts")
        runs = {points: subprocess.Popen(
            [sys.executable, "-X", "utf8", "-c", _FONT_SCRIPT, str(ROOT), str(points)], env=env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for points in (9, 11)}   # side by side
        said = {points: run.communicate(timeout=180) for points, run in runs.items()}
        for points, run in runs.items():
            if run.returncode != 0:
                raise AssertionError(said[points][1][-2000:])
        cls.seen = {points: json.loads(out.strip().splitlines()[-1]) for points, (out, _err) in said.items()}

    def test_icon_number_and_bar_never_touch_and_the_number_stands_midway(self):
        """At each text size every member is an icon, a number and a bar with
        the line of the shield, 2 px or more apart, and the number as far
        from the one as from the other, to a pixel; and the row below begins
        2 px or more under that line. (Set by the middle of its line of text
        the number stood 1 px over the bar at 110 to 150% text and 3 to 5 px
        under the icon.)"""
        for points, seen in self.seen.items():
            self.assertEqual(list(seen["rows"]), [str(percent) for percent in SIZES])
            for percent, members in seen["rows"].items():
                case, starts, ends = (points, percent), [], []
                for row, role, runs in members:
                    self.assertEqual(len(runs), 3, (case, role, runs))
                    icon, digits, bar = runs
                    over, under = digits[0] - icon[1], bar[0] - digits[1]
                    self.assertTrue(2 <= over and 2 <= under, (case, role, runs))
                    if role == "T":   # a shield's foot is the lowest of the three
                        self.assertLessEqual(abs(over - under), 1, (case, runs))
                    (ends if row == 0 else starts).append(bar[1] if row == 0 else icon[0])
                self.assertEqual((len(ends), len(starts)), (6, 2))
                self.assertGreaterEqual(min(starts) - max(ends), 2, case)

    def test_each_mark_holds_a_number_of_two_digits(self):
        """Every pixel a number paints lies on the mark's body. (In a wider
        font, DejaVu's, two digits at the middle of a tank's shield lost up
        to 3 pixels of a corner where its foot narrows, at 130 and 180 to
        200% text: the number stands an eighth of the radius higher in
        one. And in a system font of 11 pt, before the number had a largest
        size, 4 to 7% of two digits lay off a healer's cross.)"""
        for points, seen in self.seen.items():
            looked_at, outside = seen["digits"]
            self.assertGreater(looked_at, 10_000)
            self.assertEqual(outside, [], points)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestAMember(BadgeTestCase):

    def test_the_line_under_the_bar_is_the_damage_shield(self):
        """As long as its share of the full health, right under the bar, as
        wide as the bar at most, a pixel at least, in the shield's colour,
        which nothing else in a badge has."""
        from gui import positions_canvas as pc
        for dark in (False, True):
            for share, long in ((0.0, 0), (0.004, 1), (0.25, 4), (0.5, 8), (1.0, 16), (2.5, 16)):
                image, colours, (cx, cy), r = self._member(shield=share, dark=dark)
                line = pixels(image, colours["shield"])
                self.assertEqual(len(line), 2 * long, (dark, share))
                if long:
                    left, top = int(cx - r), int(cy + r + 10 + 3)
                    self.assertEqual(line, {(left + x, top + y) for x in range(long) for y in range(2)})
                    # The bar of the health ends where the line begins
                    health = pc.health_color(colours, 1.0)
                    self.assertEqual(image.pixelColor(left, top - 1), health)
            for look in (pc.DEAD, pc.LOST):   # what is not known, or gone, is not drawn
                image, colours, _middle, _r = self._member(look=look, shield=1.0, dark=dark)
                self.assertEqual(pixels(image, colours["shield"]), set(), look)
            image, colours, _middle, _r = self._member(look=pc.STALE, shield=1.0, dark=dark)
            self.assertEqual(len(pixels(image, colours["shield"])), 32)

    def test_a_shield_makes_no_badge_taller(self):
        canvas = self._eight()
        before = canvas.layout()[1][0].rect
        canvas.set_scene(canvas.scene()._replace(units=tuple(
            item._replace(state=item.state._replace(shield=70)) for item in canvas.scene().units)))
        self.assertEqual(canvas.layout()[1][0].rect, before)
        self.assertEqual((before.width(), before.height()), (128, 72))

    def test_the_bar_is_the_health(self):
        from gui import positions_canvas as pc
        for share, long in ((1.0, 16), (0.5, 8), (0.25, 4)):
            image, colours, (cx, cy), r = self._member(health=share)
            bar = (int(cx - r), int(cy + r + 10), int(cx + r), int(cy + r + 13))
            self.assertEqual(len(pixels(image, pc.health_color(colours, share), bar)), 3 * long, share)
        for look, health in ((pc.DEAD, 1.0), (pc.LOST, 1.0), (pc.ALIVE, None)):
            image, colours, _middle, _r = self._member(look=look, health=health)
            shown = {image.pixelColor(x, y).name() for x in range(bar[0], bar[2]) for y in range(bar[1], bar[3])}
            self.assertEqual(len(shown), 1, look)   # its track alone
            self.assertNotIn(pc.health_color(colours, 1.0).name(), shown)

    def test_the_icon_is_the_roles_in_the_texts_colour(self):
        """No role's colour: a tank's is the shield's blue, a healer's the
        green of full health and a damage dealer's the red of a death."""
        from PySide6.QtCore import QPointF

        from gui import role_icons
        for dark in (False, True):
            seen = {}
            for role in ROLES:
                image, colours, (cx, cy), r = self._member(role=role, dark=dark)
                drawing = role_icons.placed(role, cx - r, cy - r, 2 * r)
                self.assertTrue(drawing.contains(QPointF(cx + 0.5, cy + 0.5)), role)
                self.assertEqual(image.pixelColor(cx, cy), colours["ink"], (role, dark))
                seen[role] = set()
                for x in range(int(cx - r), int(cx + r)):
                    for y in range(int(cy - r), int(cy + r)):
                        shade = image.pixelColor(x, y)
                        parts = shade.red(), shade.green(), shade.blue()
                        self.assertLess(max(parts) - min(parts), 12, (role, dark, x, y))
                        if abs(shade.lightness() - colours["base"].lightness()) > 90:
                            seen[role].add((x, y))
            self.assertEqual(len({frozenset(shape) for shape in seen.values()}), 3)

    def test_a_role_with_no_icon_is_a_circle_as_its_mark_is(self):
        """A role the app does not know (#323)."""
        image, colours, (cx, cy), r = self._member(role="U")
        for x in range(int(cx - r), int(cx + r)):
            for y in range(int(cy - r), int(cy + r)):
                far = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
                if far < 0.8 * r - 1:
                    self.assertEqual(image.pixelColor(x, y), colours["ink"], (x, y))
                elif far > 0.8 * r + 1:
                    self.assertEqual(image.pixelColor(x, y), colours["base"], (x, y))

    def test_dead_not_seen_for_a_while_and_for_long(self):
        from gui import positions_canvas as pc
        for dark in (False, True):
            for role in (*ROLES, "U"):
                for number in (3, 12):
                    image, colours, (cx, cy), r = self._member(role, number, pc.DEAD, dark=dark)
                    square = (int(cx - r - 1), int(cy - r - 1), int(cx + r + 1), int(cy + r + 1))
                    # Their icon, grey, over the red cross
                    self.assertTrue(alike(image.pixelColor(cx, cy), colours["muted"]), (role, dark))
                    self.assertGreater(len(pixels(image, colours["damage"], square)), 8, (role, dark))
                    self.assertEqual(pixels(image, colours["damage"]), pixels(image, colours["damage"], square))
                    page = colours["base"].lightness()
                    ink, muted = (abs(colours[name].lightness() - page) for name in ("ink", "muted"))
                    for look in (pc.STALE, pc.LOST):
                        image, colours, _middle, _r = self._member(role, number, look, dark=dark)
                        self.assertEqual(pixels(image, colours["damage"]), set())
                        if role != "D":   # hollow; a sword's blade is too slim to be
                            self.assertEqual(image.pixelColor(cx, cy), colours["base"], (role, look))
                        # The number in the text's colour, or the muted one:
                        # by its furthest pixel from the page, as a thin
                        # digit has none of the full colour in some fonts
                        far = max(abs(image.pixelColor(x, y).lightness() - page)
                                  for x in range(int(cx - r), int(cx + r))
                                  for y in range(int(cy + r), int(cy + r + 10)))
                        if look == pc.STALE:
                            self.assertGreater(far, (ink + muted) / 2, (role, dark, number))
                        else:
                            self.assertTrue(muted / 2 < far <= muted + 2, (role, dark, number, far))

    def test_another_badges_line_comes_no_nearer_than_a_rim(self):
        """Crossed by one, the icon and the number stand 2 px clear of it:
        on a red page, every pixel beside one of theirs is the canvas's."""
        ink = 60
        for role in (*ROLES, "U"):
            for crossed in (False, True):
                image, _colours, (cx, cy), r = self._member(role, 12, crossed=crossed, under="#ff0000")
                red = pixels(image, image.pixelColor(0, 0))
                theirs = {(x, y) for x in range(int(cx - 2 * r), int(cx + 2 * r))
                          for y in range(int(cy - r), int(cy + r + 10))
                          if image.pixelColor(x, y).red() < ink}
                self.assertGreater(len(theirs), 30)
                near = {(x + dx, y + dy) for x, y in theirs for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
                self.assertEqual(bool(near & red), not crossed, (role, crossed))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestABadge(BadgeTestCase):

    def test_a_click_anywhere_in_a_members_cell_finds_them(self):
        """On their icon, their number and their bar, and between them; the
        badge's bare edge is nobody's. (Found by the way to the icon's middle
        alone, a click on a number was nobody's.)"""
        from PySide6.QtCore import QPointF, Qt
        from PySide6.QtTest import QTest

        from gui import text_size
        for percent in (100, 200):
            text_size.apply(percent)
            canvas = self._eight(size=(900, 700))
            ((pile,),) = canvas.layout()[1:]
            told = []
            canvas.unit_clicked.connect(told.append)
            for member, cell, box in zip(pile.members, pile.cells, pile.boxes):
                key = member.unit.key
                self.assertTrue(pile.rect.contains(box), key)
                self.assertTrue(box.contains(cell), key)
                self.assertEqual(canvas.point_of(key), cell)
                for at in (cell, box.center(), box.topLeft() + QPointF(1, 1), box.bottomRight() - QPointF(1, 1),
                           QPointF(cell.x(), box.bottom() - text_size.scaled_px(4))):
                    found, _by_icon = canvas._found_at(at)
                    self.assertEqual(found.unit.key, key, (percent, at))
                QTest.mouseClick(canvas, Qt.LeftButton, Qt.NoModifier, box.center().toPoint())
            self.assertEqual(told, [str(n) for n, _role in EIGHT])
            for a, b in pairwise(pile.boxes[:6]):
                self.assertEqual(a.right(), b.left())
            self.assertEqual(canvas._found_at(pile.rect.topLeft() + QPointF(1, 1)), (None, False))

    def test_its_picture_is_the_same_on_every_part_of_a_pixel(self):
        """Its players' middle a tenth of a pixel further each time: the
        badge is on whole pixels, and its picture to the last one the same.
        (Left at the part of a pixel, its bars and icons were smeared by
        turns and its numbers, which text puts on whole pixels, stood up to
        a pixel nearer their bar or their icon.)"""
        pictures = []
        for tenth in range(11):
            canvas = self._eight(at=(0.5 + tenth / 3600, 0.5 + tenth / 3600), size=(400, 400))
            self.assertEqual(canvas.transform()[0], 360)
            ((pile,),) = canvas.layout()[1:]
            rect = pile.rect
            self.assertEqual((rect.left() % 1, rect.top() % 1), (0, 0))
            self.assertLessEqual(max(abs(rect.center().x() - pile.centre.x()),
                                     abs(rect.center().y() - pile.centre.y())), 0.5 + 1e-9)
            # Inside its round corners, where the picture under it shows
            pictures.append(canvas.grab(rect.toRect().adjusted(4, 4, -4, -4)).toImage())
        self.assertEqual(len({(p.width(), p.height()) for p in pictures}), 1)
        for picture in pictures[1:]:
            self.assertEqual(picture, pictures[0])

    def test_it_is_on_the_screens_own_pixels_at_every_ratio(self):
        """And what it is told to keep off, it keeps off there: the place
        that is weighed is the one painted."""
        from PySide6.QtCore import QRectF
        rng = random.Random(556)
        canvas = self._canvas([], size=(320, 260), tilted=False)
        for ratio in (1.0, 1.25, 1.5, 2.0):
            with mock.patch.object(canvas, "devicePixelRatioF", lambda ratio=ratio: ratio):
                clear = 0
                for _ in range(200):
                    rect = QRectF(rng.uniform(0, 190), rng.uniform(0, 180), 128.0, 72.0)
                    marks = [QRectF(rng.uniform(0, 288), rng.uniform(0, 228), 32.0, 32.0) for _ in range(2)]
                    out = canvas._avoid(rect, marks)
                    for value in (out.left() * ratio, out.top() * ratio):
                        self.assertAlmostEqual(value, round(value), places=6)
                    self.assertEqual((out.width(), out.height()), (128, 72))
                    clear += not any(out.intersects(mark) for mark in marks)
                self.assertGreater(clear, 150, ratio)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestAMark(BadgeTestCase):

    def _drawn(self, role, number, look=None, health=1.0, shield=0.0, dark=False, heading=None,
               selected=False, under=None, times=1):
        """A mark on its own on a page of the canvas's colour (*under*: of
        another), drawn at *times* its size: (the picture, the colours, the
        middle, the radius)."""
        from PySide6.QtGui import QColor, QImage, QPainter
        from PySide6.QtWidgets import QApplication

        from gui import positions_canvas as pc
        from gui.text_size import scaled_px
        colours, r = pc.colors(dark), float(scaled_px(pc.RADIUS_PX))
        image = QImage(120 * times, 120 * times, QImage.Format_RGB32)
        image.fill(QColor(under) if under else colours["base"])
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(times, times)
        pc.draw_rings(painter, colours, 60.0, 60.0, r, look or pc.ALIVE, health, shield, heading, selected)
        pc.draw_body(painter, colours, 60.0, 60.0, r, role, number, look or pc.ALIVE,
                     pc.number_font(QApplication.font()))
        painter.end()
        return image, colours, (60, 60), r

    def test_a_tank_is_a_shield_a_healer_a_cross_and_anyone_else_a_circle(self):
        from PySide6.QtCore import QPointF

        from gui.positions_canvas import role_path
        r = 8.0
        shapes = {role: role_path(0, 0, r, role) for role in (*ROLES, "U")}
        self.assertEqual(shapes["D"], shapes["U"])
        for role, path in shapes.items():
            far = [math.hypot(path.pointAtPercent(k / 400).x(), path.pointAtPercent(k / 400).y())
                   for k in range(401)]
            self.assertLessEqual(max(far), 1.25 * r + 1e-6, role)   # inside the ring of health
            self.assertTrue(path.contains(QPointF(0, 0)), role)
        shield, cross = shapes["T"], shapes["H"]
        # A shield is broad at its shoulders and runs to a point
        self.assertTrue(shield.contains(QPointF(0.8 * r, -0.5 * r)) and shield.contains(QPointF(-0.8 * r, -0.5 * r)))
        self.assertTrue(shield.contains(QPointF(0, 0.95 * r)))
        self.assertFalse(shield.contains(QPointF(0.6 * r, 0.8 * r)))
        # A cross has its four arms and none of its corners
        for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            self.assertTrue(cross.contains(QPointF(x * r, y * r)), (x, y))
        for x, y in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            self.assertFalse(cross.contains(QPointF(0.7 * x * r, 0.7 * y * r)), (x, y))

    def test_the_arc_of_a_damage_shield_is_clear_of_the_ring_of_health(self):
        """A pixel or more between the two at every text size, and the arc
        3 px wide or more. (It was 2 px wide and touched the ring.)"""
        from gui import positions_canvas as pc
        from gui import text_size
        from gui.text_size import scaled_px
        for percent in SIZES:
            text_size.apply(percent)
            r = float(scaled_px(pc.RADIUS_PX))
            radius, width = pc.shield_ring(r)
            ring = r + scaled_px(pc.RING_GAP_PX) + scaled_px(pc.RING_WIDTH_PX) / 2
            self.assertGreaterEqual(radius - width / 2 - ring, 1, percent)
            self.assertGreaterEqual(width, 3, percent)
        text_size.apply(100)
        for dark in (False, True):
            image, colours, (cx, cy), _r = self._drawn("D", 3, health=1.0, shield=1.0, dark=dark)
            across = [image.pixelColor(cx + x, cy) for x in range(24)]
            health = pc.health_color(colours, 1.0)
            self.assertEqual([x for x, shade in enumerate(across) if alike(shade, colours["shield"], 12)],
                             [14, 15, 16])
            self.assertEqual([x for x, shade in enumerate(across) if alike(shade, health, 12)], [11, 12])
            self.assertTrue(alike(across[13], colours["base"], 12), dark)

    def test_a_full_ring_of_health_is_whole_round_every_mark(self):
        """At no text size and nowhere on the ring does the body hide over a
        fifth of its width: the clear rim round a body ends where the
        player's own ring begins. (Where it went on, a shield's corners and a
        cross's hid up to 74% of it, over a third for 84 of 360 degrees round
        a healer at 150% text, and a full ring looked broken.)"""
        from gui import positions_canvas as pc
        from gui import text_size
        from gui.text_size import scaled_px
        for percent in SIZES:
            text_size.apply(percent)
            for role in (*ROLES, "U"):
                image, colours, (cx, cy), r = self._drawn(role, None, times=4)
                health, inner = pc.health_color(colours, 1.0), pc.health_ring_edge(r)
                steps = range(1, 4 * scaled_px(pc.RING_WIDTH_PX))   # a quarter pixel each, inside its edges
                for degrees in range(0, 360, 3):
                    x, y = pc.facing(math.radians(degrees))
                    hidden = sum(not alike(image.pixelColor(int(4 * cx + (4 * inner + k) * x),
                                                            int(4 * cy + (4 * inner + k) * y)), health, 60)
                                 for k in steps)
                    self.assertLessEqual(hidden / len(steps), 0.2, (percent, role, degrees))

    def test_the_selected_players_arc_is_as_wide_as_anyones(self):
        """The selection's ring is a pixel clear of it at every text size,
        and the canvas keeps room for the ring at its edge. (Where the ring
        was, 9 px past the body, it left 134 of 210 blue pixels at 100%
        text: the arc of the selected player was no wider than before.)"""
        from gui import positions_canvas as pc
        from gui import text_size
        for percent in SIZES:
            text_size.apply(percent)
            arcs = []
            for selected in (False, True):
                image, colours, (cx, cy), r = self._drawn("D", 3, shield=1.0, selected=selected)
                arcs.append({(x, y) for x in range(120) for y in range(120)
                             if alike(image.pixelColor(x, y), colours["shield"], 30)})
            self.assertGreater(len(arcs[0]), 150)
            self.assertEqual(arcs[1], arcs[0], percent)
            radius, width = pc.shield_ring(r)
            inner, outer = pc.select_ring(r) - pc.SELECT_WIDTH_PX / 2, pc.select_ring(r) + pc.SELECT_WIDTH_PX / 2
            self.assertEqual(inner - (radius + width / 2), 1, percent)
            self.assertTrue(alike(image.pixelColor(cx + int(inner) + 1, cy), colours["ink"], 130), percent)
            self.assertLessEqual(outer, self._canvas([player(1, 0.5, 0.5)], tilted=False).margin(), percent)

    def test_the_facing_point_has_a_clear_rim_on_the_arc(self):
        """A pixel of the canvas on either side of it (2 at 200% text),
        and its own colour as beside the arc: on the blue it was a patch of
        2.3:1. The ring of health has no gap for it, and off the arc it has
        no rim."""
        from PySide6.QtGui import QColor

        from gui import positions_canvas as pc
        from gui import text_size
        up, left = 0.0, math.pi / 2     # what it faces: 12 and 9 o'clock
        for percent, row, beside in ((100, 16, (-2, 1)), (200, 31, (-4, 3))):
            text_size.apply(percent)
            for dark in (False, True):
                image, colours, (cx, cy), _r = self._drawn("D", 3, shield=1.0, dark=dark, heading=up)
                for x in beside:
                    self.assertTrue(alike(image.pixelColor(cx + x, cy - row), colours["base"], 40), (percent, dark, x))
                ink, page = colours["ink"], colours["base"]
                point = QColor(*(round(0.75 * a + 0.25 * b) for a, b in zip(ink.getRgb()[:3], page.getRgb()[:3])))
                self.assertTrue(alike(image.pixelColor(cx, cy - row + percent // 100), point, 40), (percent, dark))
                # Inside the arc the mark is the one of a player with no shield,
                # whose ring of health the point hides no wider than it is
                plain = self._drawn("D", 3, dark=dark, heading=up)[0]
                bare = self._drawn("D", 3, dark=dark)[0]
                hidden = [abs(x + 0.5 - cx) for x in range(120) for y in range(120)
                          if plain.pixelColor(x, y) != bare.pixelColor(x, y)]
                self.assertTrue(1 < max(hidden) < text_size.scaled_px(pc.NOSE_HALF_PX), (percent, dark))
                reach = 13 * percent // 100 - 1
                for x in range(cx - reach, cx + reach):
                    for y in range(cy - reach, cy + reach):
                        if math.hypot(x + 0.5 - cx, y + 0.5 - cy) < reach:
                            self.assertEqual(image.pixelColor(x, y), plain.pixelColor(x, y), (percent, dark, x, y))
            # A quarter's arc ends at 3 o'clock, far from a point to the left
            some, _colours, (cx, cy), _r = self._drawn("D", 3, shield=0.25, heading=left, under="#ff0000")
            none, *_rest = self._drawn("D", 3, shield=0.0, heading=left, under="#ff0000")
            for x in range(cx):
                for y in range(120):
                    self.assertEqual(some.pixelColor(x, y), none.pixelColor(x, y), (percent, x, y))

    def test_every_roles_mark_is_in_the_texts_colour(self):
        for dark in (False, True):
            for role in (*ROLES, "U"):
                image, colours, (cx, cy), _r = self._drawn(role, None, shield=1.0, dark=dark)
                self.assertEqual(image.pixelColor(cx, cy), colours["ink"], (role, dark))

    def test_a_number_in_a_tanks_shield_stands_a_little_higher(self):
        """An eighth of the radius, in any font (TestInTheAppsFont says
        what for)."""
        from gui import text_size
        for percent in (100, 200):
            text_size.apply(percent)
            for number in (1, 10):
                rows = {}
                for role in ("T", "D"):
                    bare = self._drawn(role, None, health=None)[0]
                    image, _colours, _middle, r = self._drawn(role, number, health=None)
                    rows[role] = [y for y in range(120) if any(
                        abs(image.pixelColor(x, y).lightness() - bare.pixelColor(x, y).lightness()) > 60
                        for x in range(120))]
                self.assertGreater(len(rows["D"]), 4)
                self.assertEqual([y + r / 8 for y in rows["T"]], rows["D"], (percent, number))

    def test_a_number_grows_with_the_text_size_and_not_with_the_systems_font(self):
        from PySide6.QtGui import QFont, QGuiApplication

        from gui import positions_canvas as pc
        from gui import text_size
        inch = QGuiApplication.primaryScreen().logicalDotsPerInchY()
        for percent in (100, 150, 200):
            text_size.apply(percent)
            most = 9.4 * percent / 100
            for points in (5, 9, 11, 14, 20):
                font = QFont()
                font.setPointSizeF(points * percent / 100)
                number = pc.number_font(font)
                asked = points * percent / 100 * inch / 72 * 0.78
                self.assertAlmostEqual(number.pointSizeF() * inch / 72, min(asked, most), places=2)
                self.assertTrue(number.bold())
            font.setPixelSize(40)
            self.assertEqual(pc.number_font(font).pixelSize(), round(most))

    def test_a_tank_or_healer_not_seen_for_a_while_has_a_whole_outline(self):
        """A shield or a cross of this size, dashed or dotted, was a few
        loose strokes; a circle's gaps still tell of a circle. A dead
        player's outline is whole, whatever their number."""
        from gui import positions_canvas as pc
        for look, line in ((pc.STALE, "ink"), (pc.LOST, "muted"), (pc.DEAD, "muted")):
            gaps = {}
            for role in ROLES:
                image, colours, (cx, cy), r = self._drawn(role, 12 if look == pc.DEAD else None, look, health=None)
                path, page = pc.role_path(cx, cy, r, role), colours["base"].lightness()
                far = abs(colours[line].lightness() - page)
                gaps[role] = 0
                for k in range(200):
                    at = path.pointAtPercent(k / 200)
                    x, y = int(at.x()), int(at.y())
                    ink = max(abs(image.pixelColor(x + dx, y + dy).lightness() - page)
                              for dx in (-1, 0, 1) for dy in (-1, 0, 1))
                    gaps[role] += ink < far / 3
                if look != pc.DEAD:
                    self.assertEqual(image.pixelColor(cx, cy), colours["base"], role)
            self.assertEqual((gaps["T"], gaps["H"]), (0, 0), look)
            if look == pc.DEAD:
                self.assertEqual(gaps["D"], 0)
            else:
                self.assertGreater(gaps["D"], 10, look)

    def test_a_dead_players_red_cross_is_behind_their_shape(self):
        """None of it on the shape or the number, and some in each of the
        four corners. Over the shape it made a healer's cross a crossed box,
        and the number's rim ate the outlines."""
        from PySide6.QtCore import QPointF

        from gui import positions_canvas as pc
        from gui import text_size
        for percent in (100, 200):
            text_size.apply(percent)
            for dark in (False, True):
                for role in (*ROLES, "U"):
                    image, _colours, (cx, cy), r = self._drawn(role, 12, pc.DEAD, health=None, dark=dark)
                    path, case = pc.role_path(cx, cy, r, role), (role, percent, dark)
                    red = {(x + 0.5, y + 0.5) for x in range(120) for y in range(120)
                           if image.pixelColor(x, y).red() - image.pixelColor(x, y).green() > 60}
                    self.assertFalse([at for at in red if path.contains(QPointF(*at))], case)
                    for right in (False, True):
                        for low in (False, True):
                            corner = [at for at in red if (at[0] > cx) == right and (at[1] > cy) == low]
                            self.assertGreaterEqual(len(corner), 3, case)

    def test_the_hover_names_the_role(self):
        from gui.positions_canvas import MARK_BOSS
        canvas = self._canvas([], tilted=False)
        for role, word in (("T", "Tank"), ("H", "Healer"), ("D", "DPS")):
            self.assertEqual(canvas.tooltip_text(player(3, 0.5, 0.5, role=role)).split("·")[:2],
                             ["3 @p3 ", f" {word} "])
        self.assertEqual(canvas.tooltip_text(player(3, 0.5, 0.5, role="U")), "3 @p3 · 100% health")
        self.assertEqual(canvas.tooltip_text(unit("Boss", MARK_BOSS, 0.5, 0.5, role="T")), "Boss · 100% health")

    def test_the_tables_picture_of_a_mark(self):
        """In the # column, with no number to hold: a tank's and a healer's
        icon as the Role column draws it, a damage dealer's circle."""
        from gui import positions_canvas as pc
        for dark in (False, True):
            for role in ("T", "H"):
                self.assertEqual(pc.marker_icon(pc.MARK_PLAYER, role, 16, dark), pc.role_icon(role, 16, dark))
            circle = pc.marker_icon(pc.MARK_PLAYER, "D", 16, dark)
            self.assertNotEqual(circle, pc.role_icon("D", 16, dark))
            self.assertEqual(circle, pc.marker_icon(pc.MARK_PLAYER, "U", 16, dark))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestOnTheCanvas(BadgeTestCase):

    def _with_shields(self, canvas, shields: dict):
        """The canvas, each player's damage shield set by their number, of a
        full health of 100."""
        canvas.set_scene(canvas.scene()._replace(units=tuple(
            item._replace(state=item.state._replace(shield=shields.get(item.number, 0)))
            for item in canvas.scene().units)))
        return canvas

    def test_every_damage_shield_is_on_it(self):
        """As a line in a badge and as an arc on a mark, as long as its
        share of the full health, in both views; and the colour is nowhere
        when nobody has one."""
        places = {1: (0.5, 0.5), 2: (0.5, 0.5), 3: (0.5, 0.5), 4: (0.2, 0.3), 5: (0.7, 0.8)}
        shields = {1: 25, 3: 50, 4: 50, 5: 100}
        for tilted in (False, True):
            for dark in (False, True):
                canvas = self._canvas([player(n, *at, role=ROLES[n % 3]) for n, at in places.items()], tilted=tilted)
                canvas.dark = lambda dark=dark: dark
                blue = canvas.colours()["shield"]
                self.assertEqual(pixels(canvas.grab().toImage(), blue), set(), (tilted, dark))
                singles, (pile,) = self._with_shields(canvas, shields).layout()
                image = canvas.grab().toImage()
                self.assertEqual(
                    {member.unit.number: len(pixels(image, blue, tuple(int(v) for v in (
                        box.left(), box.top(), box.right(), box.bottom() + 2))))
                     for member, box in zip(pile.members, pile.boxes)}, {1: 8, 2: 0, 3: 16}, (tilted, dark))
                for item in singles:
                    x, y = round(item.point.x()), round(item.point.y())
                    arc = sum(alike(image.pixelColor(x + dx, y + dy), blue, 30)
                              for dx in range(-20, 20) for dy in range(-20, 20))
                    # 3 px wide, 15.5 px from the middle
                    whole = 2 * math.pi * 15.5 * 3 * shields[item.unit.number] / 100
                    self.assertTrue(0.6 * whole < arc < 1.05 * whole, (tilted, dark, item.unit.number, arc, whole))

    def test_a_badge_no_line_crosses_is_painted_without_rims(self):
        """They would show nothing on its plain ground, at the price of a
        second stroke for each icon and number."""
        from gui import positions_canvas as pc
        real, crossed = pc.draw_member, []

        def recorded(*args):
            crossed.append(args[-1])
            real(*args)
        for tilted in (False, True):
            canvas = self._canvas([player(n, 0.5, 0.5, role=ROLES[n % 3]) for n in (1, 2, 3)], tilted=tilted)
            with mock.patch.object(pc, "draw_member", recorded):
                canvas.grab()
        self.assertEqual(crossed, [False] * 6)

    def _pair(self, apart, shields, numbers=(4, 7), role="D"):
        """A canvas seen from above with two players of one role side by
        side, *apart* pixels from one another, the first of them painted
        first, and their places on it."""
        middle = self._canvas([player(1, 0.5, 0.5)], tilted=False)
        step = apart / middle.transform()[0]
        canvas = self._canvas([player(n, 0.5 + k * step, 0.5, role=role) for k, n in enumerate(numbers)],
                              tilted=False)
        singles, piles = self._with_shields(canvas, shields).layout()
        self.assertEqual((len(singles), len(piles)), (2, 0))
        self.assertAlmostEqual(singles[1].point.x() - singles[0].point.x(), apart, places=3)
        return canvas, [item.point for item in singles]

    def test_no_ring_lies_on_a_number_beside_it(self):
        """Two players 13 to 19 px apart, each with a damage shield: what
        one's rings would cover of the other's body is as it is on a mark
        alone. (Painted one whole mark after another, the arc of the second
        ran through the first one's number.)"""
        for apart in (13, 16, 19):
            canvas, points = self._pair(apart, {4: 100, 7: 100})
            image = canvas.grab().toImage()
            for k, number in enumerate((4, 7)):
                units = [item for item in canvas.scene().units if item.number == number]
                one = self._canvas([], tilted=False)
                one.set_scene(canvas.scene()._replace(units=tuple(units)))
                alone = one.grab().toImage()
                at, other, seen = points[k], points[1 - k], 0
                for x in range(int(at.x()) - 7, int(at.x()) + 8):
                    for y in range(int(at.y()) - 7, int(at.y()) + 8):
                        mine = math.hypot(x + 0.5 - at.x(), y + 0.5 - at.y())
                        theirs = math.hypot(x + 0.5 - other.x(), y + 0.5 - other.y())
                        if mine < 7 and theirs > 8 + 2.5:     # past their body and its rim
                            seen += theirs < 17.5             # under their rings, painted the other way
                            self.assertEqual(image.pixelColor(x, y), alone.pixelColor(x, y), (apart, number, x, y))
                self.assertGreater(seen, 40, (apart, number))

    def test_two_bodies_that_touch_stay_two(self):
        """The one painted later has a clear pixel round it, at the end of a
        cross's arm too, which comes closest to the player's own ring."""
        for role in ROLES:
            canvas, (first, second) = self._pair(14, {}, role=role)
            image, page = canvas.grab().toImage(), canvas.colours()["base"].lightness()
            across = [abs(image.pixelColor(x, int(first.y())).lightness() - page)
                      for x in range(int(first.x()), int(second.x()))]
            clear = [k for k, far in enumerate(across) if far < 90]
            self.assertTrue([k for k in clear if 3 <= k <= 6], (role, across))


if __name__ == "__main__":
    _ensure_app()
    unittest.main()
