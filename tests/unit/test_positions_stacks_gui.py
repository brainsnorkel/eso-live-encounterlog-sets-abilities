#!/usr/bin/env python3
"""The stacks of players' icons in the Fight replay's isometric view and the
hover window that shows every icon of one whole (gui.positions_stacks, issue
#555), offscreen: what a stack is, where the pointer has to rest for its icons
to come up and what puts them away, what the window holds at every number of
players and text size, where it goes, and that the picture and a click are
what they were."""

import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_player_icons_gui import Icons, moving, solid
from tests.unit.test_positions_isometric_gui import IsoTestCase, player, unit
from tests.unit.test_positions_view_gui import mouse, wheel

# A flat colour for each player's icon, none like another
HUES = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255),
        (128, 0, 0), (0, 128, 0), (0, 0, 128), (128, 128, 0), (128, 0, 128), (0, 128, 128)]


class StackTestCase(Icons, IsoTestCase):

    def setUp(self):
        super().setUp()
        from PySide6.QtWidgets import QToolTip
        self.addCleanup(QToolTip.hideText)

    def icons(self, *numbers):
        """Give the players '@p' and each of *numbers* an icon."""
        self.use(still={f"@p{n}": solid((*HUES[n - 1], 255)) for n in numbers})

    def shown(self, units, icon=200, **more):
        canvas = self._canvas(units, **more)
        canvas.set_icon_size(icon)
        canvas.show()
        self.addCleanup(canvas.hide)
        return canvas

    def rest(self, canvas, pos):
        """The pointer rests at *pos*: what Qt sends a widget then."""
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QApplication
        pos = QPointF(pos).toPoint()
        QApplication.sendEvent(canvas, QHelpEvent(QEvent.ToolTip, pos, canvas.mapToGlobal(pos)))

    def move(self, canvas, pos):
        """The pointer goes to *pos*, no button down. Qt gives a widget that
        does not track the mouse no such event."""
        from PySide6.QtCore import Qt
        if canvas.hasMouseTracking():
            mouse(canvas, "move", pos, Qt.NoButton, Qt.NoButton)

    def squares(self, canvas):
        return {item.unit.number: box for item, _face, box in canvas.icon_boxes()}

    def numbers(self, canvas):
        """The numbers of the stack whose icons are up, None for none."""
        stack = canvas.stack_shown()
        return None if stack is None else [unit.number for unit, _face in stack.members]

    def three(self, **more):
        """1, 2 and 3 in one badge, 1 and 3 with an icon; 4, on their own
        beside them, whose icon lies on theirs; 5, far off, with one."""
        self.icons(1, 3, 4, 5)
        return self.shown([player(1, 0.5, 0.5), player(2, 0.505, 0.5), player(3, 0.51, 0.505),
                           player(4, 0.55, 0.465), player(5, 0.2, 0.2)], **more)


# ----------------------------------------------------------- what a stack is --

@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestWhatAStackIs(StackTestCase):

    def stacks(self, canvas):
        return [([unit.number for unit, _face in stack.members],
                 [unit.number for unit, face in stack.members if face is None],
                 len(stack.badges)) for stack in canvas.stacks()]

    def test_icons_that_overlap_and_everyone_in_a_badge_with_one(self):
        canvas = self.three()
        self.assertEqual([[m.unit.number for m in pile.members] for pile in canvas.piles()], [[1, 2, 3]])
        self.assertEqual(self.stacks(canvas), [([1, 2, 3, 4], [2], 1)])
        stack, = canvas.stacks()
        squares = self.squares(canvas)
        self.assertEqual(set(squares), {1, 3, 4, 5})
        self.assertEqual(list(stack.boxes[:3]), [squares[1], squares[3], squares[4]])
        self.assertEqual(stack.boxes[3], canvas.piles()[0].rect)
        mark, = stack.boxes[4:]     # 4's, who is in no badge
        self.assertEqual(mark.center(), canvas.point_of("4"))

    def test_a_chain_of_icons_is_one_and_icons_side_by_side_are_none(self):
        self.icons(1, 2, 3, 4)
        canvas = self.shown([player(n, 0.4 + 0.07 * n, 0.6 - 0.07 * n) for n in (1, 2, 3)]
                            + [player(4, 0.8, 0.8)], icon=400)
        first, second, third = (self.squares(canvas)[n] for n in (1, 2, 3))
        self.assertTrue(first.intersects(second) and second.intersects(third))
        self.assertFalse(first.intersects(third))
        self.assertEqual(self.stacks(canvas), [([1, 2, 3], [], 0)])
        # Seen from above none is a stack, though they lie on one another there too
        canvas.set_isometric(False)
        first, second = (self.squares(canvas)[n] for n in (1, 2))
        self.assertTrue(first.intersects(second))
        self.assertEqual(self.stacks(canvas), [])
        canvas.set_isometric(True)
        # Apart by the last pixel: two squares that share an edge
        width = first.width()
        with mock.patch.object(canvas, "icon_boxes", lambda *_a: [
                (item, face, type(first)(width * item.unit.number, 100, width, width))
                for item, face, _box in type(canvas).icon_boxes(canvas)]):
            self.assertEqual(self.stacks(canvas), [])

    def test_a_badge_with_one_icon_or_none_is_no_stack(self):
        for numbers in ((), (2,)):
            self.icons(*numbers)
            canvas = self.shown([player(1, 0.5, 0.5), player(2, 0.505, 0.5), player(3, 0.51, 0.505)])
            self.assertEqual(len(canvas.piles()), 1)
            self.assertEqual(canvas.stacks(), [], numbers)

    def test_none_seen_from_above_and_none_of_hidden_names(self):
        from gui.name_mask import NameMask
        canvas = self.three(tilted=False)
        self.assertEqual(canvas.stacks(), [])
        canvas.set_isometric(True)
        self.assertEqual(len(canvas.stacks()), 1)
        canvas.set_scene(canvas.scene(), NameMask(True, keep=["@p1"]))
        self.assertEqual(canvas.stacks(), [])


# --------------------------------------------------------- when it comes up --

class TestWhenItComesUp(StackTestCase):

    def test_at_a_rest_on_any_part_of_the_stack(self):
        from PySide6.QtWidgets import QToolTip
        canvas = self.three()
        pile = canvas.piles()[0]
        squares = self.squares(canvas)
        places = {"icon of 1": squares[1].center(), "icon of 4": squares[4].topRight() + _at(-2, 3),
                  "number of 2": pile.boxes[1].center(), "the badge's edge": pile.rect.topLeft() + _at(1, 1),
                  "mark of 4": canvas.point_of("4")}
        for name, place in places.items():
            self.assertIsNone(self.numbers(canvas), name)
            self.rest(canvas, place)
            self.assertEqual(self.numbers(canvas), [1, 2, 3, 4], name)
            self.assertFalse(QToolTip.isVisible(), name)
            canvas.close_stack()
            self.assertFalse(canvas.hasMouseTracking(), name)

    def test_elsewhere_the_hover_text_is_what_it_was(self):
        from PySide6.QtWidgets import QToolTip
        canvas = self.three()
        for place, words in ((self.squares(canvas)[5].center(), "5 @p5 · DPS · 100% health"),
                             (canvas.point_of("5"), "5 @p5 · DPS · 100% health")):
            self.rest(canvas, place)
            self.assertIsNone(canvas.stack_shown())
            self.assertEqual(QToolTip.text(), words)
        for change in (lambda: canvas.set_moving(True), lambda: canvas.set_isometric(False)):
            change()
            self.rest(canvas, canvas.point_of("2"))
            self.assertIsNone(canvas.stack_shown())
            self.assertEqual(QToolTip.text(), "2 @p2 · DPS · 100% health")
            canvas.set_moving(False)

    def test_by_qts_own_clock_at_a_rest_and_not_on_the_way_across(self):
        """The pointer as the system reports it, to the window; Qt then says
        when it has rested, 0.7 s after its last move."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest
        canvas = self.three()
        # Qt keeps hover texts to the window in front, which none is here
        canvas.setAttribute(Qt.WA_AlwaysShowToolTips)
        at = self.squares(canvas)[1].center().toPoint()
        for x in range(0, canvas.width(), 6):
            QTest.mouseMove(canvas.windowHandle(), QPoint(x, at.y()))
            QTest.qWait(2)
            self.assertIsNone(canvas.stack_shown())
        QTest.mouseMove(canvas.windowHandle(), at)
        for _ in range(100):    # as long as a busy machine needs
            if canvas.stack_shown() is not None:
                break
            QTest.qWait(50)
        self.assertEqual(self.numbers(canvas), [1, 2, 3, 4])
        # It follows the pointer from there, and sees it leave
        QTest.mouseMove(canvas.windowHandle(), canvas.piles()[0].boxes[1].center().toPoint())
        self.assertEqual(canvas._stack_tip.words[1], "2 @p2 · DPS · 100% health")
        QTest.mouseMove(canvas.windowHandle(), QPoint(5, 5))
        self.assertIsNone(canvas.stack_shown())

    def test_the_hover_text_that_was_up_goes(self):
        canvas = self.three()
        with mock.patch("gui.positions_canvas.QToolTip") as tips:
            self.rest(canvas, canvas.point_of("5"))
            tips.showText.assert_called_once()
            tips.hideText.assert_not_called()
            self.rest(canvas, canvas.point_of("1"))
            tips.hideText.assert_called_once()
            tips.showText.assert_called_once()
        self.assertEqual(self.numbers(canvas), [1, 2, 3, 4])

    def test_another_unit_over_the_stack_keeps_its_own_hover_text(self):
        from PySide6.QtWidgets import QToolTip
        canvas = self.boss_on_icons()
        self.rest(canvas, canvas.point_of("Boss"))
        self.assertIsNone(canvas.stack_shown())
        self.assertEqual(QToolTip.text(), "Boss · 100% health")

    def test_with_the_icons_up_it_has_it_after_a_rest_of_its_own(self):
        """Not at the hover Qt asks for 20 ms after a move, when one was up
        a moment ago: that comes to a pointer on its way."""
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QToolTip
        canvas = self.boss_on_icons()
        self.rest(canvas, canvas.point_of("1"))
        self.assertEqual(self.numbers(canvas), [1, 2])
        self.move(canvas, canvas.point_of("Boss"))
        self.rest(canvas, canvas.point_of("Boss"))
        self.assertEqual(self.numbers(canvas), [1, 2])
        self.assertEqual(canvas._stack_tip.words[1], "Boss · 100% health")
        # On again before it was a rest: the icons stay for good
        self.move(canvas, canvas.point_of("1"))
        self.assertFalse(canvas._elsewhere.isActive())
        self.move(canvas, canvas.point_of("Boss"))
        self.assertEqual(canvas._elsewhere.interval(), 700)
        for _ in range(100):
            if canvas.stack_shown() is None:
                break
            QTest.qWait(50)
        self.assertIsNone(canvas.stack_shown())
        self.assertEqual(QToolTip.text(), "Boss · 100% health")

    def test_no_hover_text_comes_after_the_pointer_left_from_it(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication, QToolTip
        canvas = self.boss_on_icons()
        self.rest(canvas, canvas.point_of("1"))
        self.move(canvas, canvas.point_of("Boss"))
        self.assertTrue(canvas._elsewhere.isActive())
        canvas._elsewhere.start(50)
        QApplication.sendEvent(canvas, QEvent(QEvent.Leave))
        self.assertIsNone(canvas.stack_shown())
        QTest.qWait(200)
        self.assertFalse(QToolTip.isVisible())

    def test_the_window_has_room_for_its_words(self):
        """As for those of the stack's own: it does not grow on the way."""
        from PySide6.QtGui import QFontMetrics

        from gui.positions_canvas import MARK_BOSS
        self.icons(1, 2)
        name = "Boss of a long name"
        canvas = self.shown([player(1, 0.5, 0.5), player(2, 0.505, 0.5), unit(name, MARK_BOSS, 0.32, 0.32)],
                            icon=400)
        self.rest(canvas, canvas.point_of("1"))
        tip = canvas._stack_tip
        self.move(canvas, canvas.point_of(name))
        line = f"{name} · 100% health"
        self.assertEqual(tip.words[1], line)
        room = canvas.screen().availableGeometry().width() - 2 * tip.words[0].left()
        self.assertGreaterEqual(tip.words[0].width(), min(room, QFontMetrics(tip.font()).horizontalAdvance(line)))

    def test_a_stack_inside_another_ones_shape_comes_up_at_a_rest_too(self):
        self.icons(1, 2, 3, 4, 5)
        # 1, 2 and 3 a slanted chain of icons; 4 and 5 beside its middle
        canvas = self.shown([player(1, 0.4, 0.4), player(2, 0.5, 0.42), player(3, 0.6, 0.44),
                             player(4, 0.62, 0.62), player(5, 0.625, 0.62)])
        with mock.patch.object(canvas, "stacks", self.two_stacks(canvas)):
            self.rest(canvas, canvas.point_of("1"))
            self.assertEqual(self.numbers(canvas), [1, 2, 3])
            self.move(canvas, canvas.point_of("4"))
            self.rest(canvas, canvas.point_of("4"))
            self.assertEqual(self.numbers(canvas), [1, 2, 3])
            self.assertTrue(canvas._elsewhere.isActive())
            canvas._elsewhere.timeout.emit()
            self.assertEqual(self.numbers(canvas), [4, 5])
            self.assertEqual(canvas._stack_tip.words[1], "4 @p4 · DPS · 100% health")

    def test_so_does_one_whose_badge_is_rested_on_between_its_numbers(self):
        self.icons(1, 2, 3, 4, 5)
        canvas = self.shown([player(1, 0.4, 0.4), player(2, 0.5, 0.42), player(3, 0.6, 0.44),
                             player(4, 0.62, 0.62), player(5, 0.625, 0.62)])
        pile = next(pile for pile in canvas.piles() if pile.members[0].unit.number == 4)
        edge = pile.rect.topLeft() + _at(1, 1)
        self.assertIsNone(canvas.unit_at(edge))
        first, second = self.two_stacks(canvas)()
        second = second._replace(badges=(pile.rect,), boxes=(*second.boxes, pile.rect))
        with mock.patch.object(canvas, "stacks", lambda: [first, second]):
            self.rest(canvas, canvas.point_of("1"))
            self.move(canvas, edge)
            self.rest(canvas, edge)
            self.assertEqual(self.numbers(canvas), [1, 2, 3])
            self.assertTrue(canvas._elsewhere.isActive())
            # On again, to where nothing is: no rest there
            self.move(canvas, _at(3, 3))
            self.assertFalse(canvas._elsewhere.isActive())
            self.move(canvas, edge)
            canvas._elsewhere.timeout.emit()
            self.assertEqual(self.numbers(canvas), [4, 5])
            # Its own badge now: nothing is to come up in place of its icons
            self.move(canvas, edge + _at(1, 0))
            self.assertEqual(self.numbers(canvas), [4, 5])
            self.assertFalse(canvas._elsewhere.isActive())

    def two_stacks(self, canvas):
        """The canvas's stacks made two: 4 and 5, and the rest, whose shape
        holds the whole picture."""
        from PySide6.QtCore import QRectF

        from gui.positions_stacks import Stack
        faces = {item.unit.key: (item.unit, face) for item, face, _box in canvas.icon_boxes()}
        first = Stack(tuple(faces[key] for key in "123"), (), (QRectF(canvas.rect()),))
        second = Stack(tuple(faces[key] for key in "45"), (), (self.squares(canvas)[4],))
        return lambda: [first, second]

    def boss_on_icons(self):
        from gui.positions_canvas import MARK_BOSS
        self.icons(1, 2)
        canvas = self.shown([player(1, 0.5, 0.5), player(2, 0.505, 0.5), unit("Boss", MARK_BOSS, 0.32, 0.32)],
                            icon=400)
        self.assertTrue(self.squares(canvas)[1].contains(canvas.point_of("Boss")))
        return canvas

    def test_from_one_stack_to_the_next(self):
        self.icons(1, 2, 3, 4)
        canvas = self.shown([player(1, 0.3, 0.3), player(2, 0.305, 0.3), player(3, 0.7, 0.7), player(4, 0.705, 0.7)])
        self.rest(canvas, canvas.point_of("1"))
        self.assertEqual(self.numbers(canvas), [1, 2])
        was = canvas._stack_tip.pos()
        # Straight to the other: no move was seen on the way
        self.rest(canvas, canvas.point_of("4"))
        self.assertEqual(self.numbers(canvas), [3, 4])
        self.assertNotEqual(canvas._stack_tip.pos(), was)
        self.assertEqual([number for *_rest, number in canvas._stack_tip.cells], ["3", "4"])


# -------------------------------------------------------- how long it stays --

class TestHowLongItStays(StackTestCase):

    def up(self, **more):
        canvas = self.three(**more)
        self.rest(canvas, self.squares(canvas)[1].center())
        self.assertEqual(self.numbers(canvas), [1, 2, 3, 4])
        return canvas

    def test_all_the_way_from_each_icon_to_each_number(self):
        """A boss between them, on 4's icon and beside the badge: Qt asks
        for a hover at each place, as it does 20 ms after a move."""
        from gui.positions_canvas import MARK_BOSS
        canvas = self.three()
        canvas.set_scene(canvas.scene()._replace(units=(*canvas.scene().units,
                                                        unit("Boss", MARK_BOSS, 0.45, 0.4))))
        self.rest(canvas, canvas.point_of("1"))
        tip, calls = canvas._stack_tip, []
        ends = [canvas.point_of(key) for key in "1234"]
        starts = [box.center() for number, box in self.squares(canvas).items() if number != 5]
        bare, said = 0, set()
        with mock.patch.object(tip, "hide", lambda: calls.append("hide")), \
                mock.patch.object(tip, "show", lambda: calls.append("show")):
            for start in starts:
                for end in ends:
                    for k in range(41):
                        at = start + (end - start) * (k / 40)
                        self.move(canvas, at)
                        self.rest(canvas, at)
                        bare += not any(box.contains(at) for box in canvas.stack_shown().boxes)
                        said.add(tip.words[1].split(" ")[0])
        self.assertEqual(calls, [])
        self.assertEqual(said, {"1", "2", "3", "4", "Boss"})
        self.assertGreater(bare, 0)     # some of the way is over neither

    def test_off_the_stack_it_goes(self):
        from PySide6.QtCore import Qt
        canvas = self.up()
        hull = canvas._stack_ground
        self.move(canvas, hull.boundingRect().bottomRight() + _at(30, 30))
        self.assertIsNone(canvas.stack_shown())
        self.assertFalse(canvas._stack_tip.isVisible())
        self.assertFalse(canvas.hasMouseTracking())
        self.assertFalse(hull.containsPoint(canvas.point_of("5"), Qt.WindingFill))
        # A hover text elsewhere, with no move seen on the way there
        for far in (canvas.point_of("5"), _at(3, 3)):
            self.rest(canvas, canvas.point_of("1"))
            self.assertIsNotNone(canvas.stack_shown())
            self.rest(canvas, far)
            self.assertIsNone(canvas.stack_shown())
            self.assertFalse(canvas._stack_tip.isVisible())

    def test_onto_the_zoom_buttons_it_goes(self):
        """They lie in the canvas, which is sent neither a Leave nor a move
        for a pointer that goes straight onto one."""
        from PySide6.QtCore import QPoint
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget
        canvas = self.three()
        buttons = QWidget()
        QHBoxLayout(buttons).addWidget(QPushButton("Fit"))
        canvas.set_overlay(buttons)
        on = canvas.point_of("1").toPoint()
        QTest.mouseMove(canvas.windowHandle(), on)
        self.rest(canvas, on)
        self.assertEqual(self.numbers(canvas), [1, 2, 3, 4])
        QTest.mouseMove(canvas.windowHandle(), buttons.mapTo(canvas, QPoint(buttons.width() // 2, buttons.height() // 2)))
        self.assertIsNone(canvas.stack_shown())

    def test_what_changes_the_picture_or_takes_the_pointer_puts_it_away(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication

        def send(kind):
            return lambda canvas: QApplication.sendEvent(canvas, QEvent(kind))
        ways = {
            "a step": lambda canvas: canvas.set_scene(canvas.scene()),
            "words in its place": lambda canvas: canvas.set_message("Reading"),
            "a zoom": lambda canvas: canvas.zoom_by(1.5),
            "a drag from the keyboard": lambda canvas: canvas.pan_by(5, 0),
            "the wheel": lambda canvas: wheel(canvas, canvas.point_of("1")),
            "a press": lambda canvas: mouse(canvas, "press", canvas.point_of("1")),
            "the icons' size": lambda canvas: canvas.set_icon_size(300),
            "from above": lambda canvas: canvas.set_isometric(False),
            "a tick": lambda canvas: canvas.set_followed({"1": _follow()}),
            "the canvas's size": lambda canvas: canvas.resize(500, 380),
            "a new text size": lambda canvas: canvas.setFont(_font(20)),
            "the other theme": lambda canvas: canvas.setPalette(_palette()),
            "the pointer out of it": send(QEvent.Leave),
            "another window": send(QEvent.WindowDeactivate),
            "the window shut": lambda canvas: canvas.hide(),
            "Hide names": lambda canvas: canvas._stack_tip.close(),
        }
        for name, way in ways.items():
            canvas = self.up()
            way(canvas)
            self.assertIsNone(canvas.stack_shown(), name)
            self.assertFalse(canvas._stack_tip.isVisible(), name)
            # And no move brings it back
            self.move(canvas, canvas.rect().center())
            self.assertFalse(canvas._stack_tip.isVisible(), name)
            self.assertFalse(canvas.hasMouseTracking(), name)

    def test_the_words_are_the_players_under_the_pointer(self):
        canvas = self.up()
        said = lambda: canvas._stack_tip.words[1]
        size = canvas._stack_tip.size()
        pile = canvas.piles()[0]
        self.assertEqual(said()[1:], " @p" + said()[0] + " · DPS · 100% health")
        for number, box in zip((1, 2, 3), pile.boxes):
            self.move(canvas, box.center())
            self.assertEqual(said(), f"{number} @p{number} · DPS · 100% health")
        self.move(canvas, pile.rect.bottomRight() - _at(1, 1))      # on nobody: the last one's stay
        self.assertEqual(said(), "3 @p3 · DPS · 100% health")
        self.assertEqual(canvas._stack_tip.size(), size)

    def test_a_click_selects_what_it_did(self):
        from PySide6.QtCore import Qt
        for place, key in ((lambda c: c.piles()[0].boxes[1].center(), "2"),
                           (lambda c: self.squares(c)[4].topRight() + _at(-2, 3), "4")):
            found = []
            for up in (False, True):
                canvas = self.three()
                asked = []
                canvas.unit_clicked.connect(asked.append)
                if up:
                    self.rest(canvas, place(canvas))
                    self.assertIsNotNone(canvas.stack_shown())
                mouse(canvas, "press", place(canvas))
                mouse(canvas, "release", place(canvas), Qt.LeftButton, Qt.NoButton)
                found.append(asked)
            self.assertEqual(found, [[key], [key]])


# -------------------------------------------------------- what the window holds --

class TestTheWindow(StackTestCase):

    def opened(self, count, icons=None, **more):
        """The window of a stack of *count* players on one spot."""
        self.icons(*(icons if icons is not None else range(1, count + 1)))
        canvas = self.shown([player(n, 0.5 + 0.001 * n, 0.5, **more) for n in range(1, count + 1)])
        self.rest(canvas, canvas.point_of("1"))
        self.assertEqual(self.numbers(canvas), list(range(1, count + 1)))
        return canvas._stack_tip

    def test_every_icon_whole_over_its_number_at_every_text_size(self):
        from gui import text_size
        self.addCleanup(text_size.apply, 100)
        for percent in (100, 150, 200):
            text_size.apply(percent)
            for count in (2, 5, 6, 7, 12):
                case = (percent, count)
                tip = self.opened(count)
                image = tip.grab().toImage()
                self.assertEqual([number for *_rest, number in tip.cells], [str(n + 1) for n in range(count)], case)
                # Six a row, as a badge has them, or what the screen has room for
                gap = text_size.scaled_px(8)
                room = (tip.screen().availableGeometry().width() - gap) // (text_size.scaled_px(48) + gap)
                columns = min(count, 6, room)
                self.assertEqual([len({getattr(square, side)() for square, *_rest in tip.cells})
                                  for side in ("left", "top")], [columns, -(-count // columns)], case)
                boxes = [box for square, _face, under, _number in tip.cells for box in (square, under)]
                boxes += [tip.words[0]]
                for k, box in enumerate(boxes):
                    self.assertTrue(tip.rect().adjusted(2, 2, -2, -2).contains(box), case)
                    self.assertFalse(any(box.intersects(other) for other in boxes[k + 1:]), case)
                for (square, face, under, _number), hue in zip(tip.cells, HUES):
                    self.assertEqual(square.width(), text_size.scaled_px(48), case)
                    self.assertEqual((face.side, face.moves), (square.width(), False), case)
                    self.assertEqual(under.center().x(), square.center().x(), case)
                    # Solid from corner to corner, and no other icon on it
                    for corner in (square.topLeft() + _whole(1, 1), square.center(),
                                   square.bottomRight() - _whole(1, 1)):
                        self.assertEqual(_colour(image, corner.x(), corner.y()).getRgb()[:3], hue, case)
                    self.assertTrue(_inked(image, under), case)
                self.assertTrue(_inked(image, tip.words[0]), case)

    def test_who_has_none_is_said(self):
        tip = self.opened(12, icons=(1, 4, 6, 10))
        self.assertEqual([number for *_rest, number in tip.cells], ["1", "4", "6", "10"])
        self.assertEqual(tip.without[1], "No icon: 2, 3, 5, 7, 8, 9, 11, 12")
        self.assertTrue(tip.rect().contains(tip.without[0]))
        self.assertGreater(tip.without[0].top(), tip.cells[-1][2].bottom())
        self.assertGreater(tip.words[0].top(), tip.without[0].bottom())
        self.assertTrue(_inked(tip.grab().toImage(), tip.without[0]))
        self.assertEqual(self.opened(3).without[1], "")

    def test_the_words_have_room_whoever_is_pointed_at(self):
        from PySide6.QtGui import QFontMetrics

        from gui.positions_canvas import DEAD
        self.icons(1, 2)
        canvas = self.shown([player(1, 0.5, 0.5), player(2, 0.505, 0.5, role="H", look=DEAD, health=(0, 100))])
        self.rest(canvas, canvas.point_of("1"))
        tip = canvas._stack_tip
        self.assertEqual(tip.words[1], "1 @p1 · DPS · 100% health")
        line = "2 @p2 · Healer · 0% health · dead"
        room = canvas.screen().availableGeometry().width() - 2 * tip.words[0].left()
        self.assertGreaterEqual(tip.words[0].width(), min(room, QFontMetrics(tip.font()).horizontalAdvance(line)))

    def test_as_narrow_as_the_screen(self):
        """More rows and cut words, never a window wider than it may be."""
        from gui.positions_stacks import Stack, StackTip
        tip = self.opened(12, icons=range(1, 8))
        canvas_members = Stack(tuple((player(n, 0, 0), face) for n, face in enumerate(
            [face for _square, face, _under, _number in tip.cells] + [None] * 30, start=1)), (), ())
        narrow = StackTip()
        self.addCleanup(narrow.deleteLater)
        narrow.fill(canvas_members, "x" * 200, ["x" * 200], tip.font(), tip._colours, 200)
        self.assertEqual(narrow.width(), 200)
        self.assertEqual(len({square.left() for square, *_rest in narrow.cells}), 3)
        for box in [narrow.without[0], narrow.words[0]] + [cell[0] for cell in narrow.cells]:
            self.assertTrue(narrow.rect().contains(box))
        self.assertGreater(narrow.without[0].height(), narrow.words[0].height())    # on more than one line
        words, image = narrow.words[0], narrow.grab().toImage()
        self.assertTrue(_inked(image, words))
        margin = type(words)(words.right() + 2, words.top(), narrow.width() - words.right() - 4, words.height())
        self.assertFalse(_inked(image, margin))

    def test_a_name_is_drawn_letter_for_letter(self):
        self.use(still={"@<b>one</b>": solid((*HUES[0], 255)), "@p2": solid((*HUES[1], 255))})
        first = player(1, 0.5, 0.5)._replace(name="@<b>one</b>")
        canvas = self.shown([first, player(2, 0.505, 0.5)])
        self.rest(canvas, canvas.point_of("1"))
        self.assertEqual(canvas._stack_tip.words[1], "1 @<b>one</b> · DPS · 100% health")
        self.assertNotIn("<b>", canvas.tooltip_text(first))

    def test_an_icon_that_moves_is_still(self):
        self.use(moving={"@p1": moving((*HUES[0], 255), (*HUES[1], 255)), "@p2": moving((*HUES[2], 255), (*HUES[3], 255))})
        canvas = self.shown([player(1, 0.5, 0.5), player(2, 0.505, 0.5)])
        self.assertTrue(all(face.moves for _item, face, _box in canvas.icon_boxes()))
        self.rest(canvas, canvas.point_of("1"))
        self.assertEqual([face.moves for _square, face, _under, _number in canvas._stack_tip.cells], [False, False])

    def test_a_dead_players_is_grey_as_on_the_picture(self):
        from gui.positions_canvas import DEAD
        tip = self.opened(2, look=DEAD)
        self.assertTrue(all(face.muted for _square, face, _under, _number in tip.cells))

    def test_it_takes_no_click_and_no_focus(self):
        from PySide6.QtCore import Qt
        tip = self.opened(2)
        self.assertEqual(tip.windowType(), Qt.ToolTip)      # what Hide names closes
        self.assertTrue(tip.windowFlags() & Qt.WindowTransparentForInput)
        self.assertTrue(tip.testAttribute(Qt.WA_ShowWithoutActivating))
        self.assertEqual(tip.focusPolicy(), Qt.NoFocus)

    def test_the_picture_under_it_is_the_same_to_the_byte(self):
        canvas = self.three()
        before = canvas.grab().toImage()
        self.rest(canvas, canvas.point_of("1"))
        self.assertIsNotNone(canvas.stack_shown())
        self.assertEqual(canvas.grab().toImage(), before)
        canvas.close_stack()
        self.assertEqual(canvas.grab().toImage(), before)


# ------------------------------------------------------------ where it goes --

class TestWhereItGoes(StackTestCase):

    def spot(self, size, boxes, pointer, area=(0, 0, 1000, 800), away=6):
        from PySide6.QtCore import QPoint, QRect, QRectF, QSize

        from gui.positions_stacks import spot
        at = spot(QSize(*size), [QRectF(*box) for box in boxes], QPoint(*pointer), QRect(*area), away)
        self.assertTrue(QRect(*area).contains(QRect(at, QSize(*size))), at)
        return at.x(), at.y()

    def test_over_the_icon_pointed_at_or_under_the_badge(self):
        icon, badge = (480, 400, 40, 40), (440, 450, 120, 40)
        self.assertEqual(self.spot((200, 100), [icon, badge], (500, 410)), (400, 294))
        self.assertEqual(self.spot((200, 100), [icon, badge], (500, 485)), (400, 496))

    def test_beside_it_at_the_edges_of_the_screen(self):
        # At the top there is no room over the icon: under the badge
        self.assertEqual(self.spot((200, 100), [(480, 0, 40, 40), (440, 50, 120, 40)], (500, 10)), (400, 96))
        # A low screen: beside the stack, not on it
        x, _y = self.spot((200, 100), [(480, 60, 40, 40), (440, 110, 120, 40)], (500, 80), (0, 0, 1000, 200))
        self.assertIn(x, (440 - 6 - 200, 480 - 6 - 200, 560 + 6, 520 + 6))

    def test_on_the_pointers_screen(self):
        """A window can stand on two; its own screen is one of them."""
        from PySide6.QtCore import QRect

        from gui import positions_canvas as pc
        canvas = self.three()
        area = QRect(0, 0, 260, 700)
        self.assertFalse(area.contains(canvas.screen().availableGeometry()))
        with mock.patch.object(pc, "QGuiApplication") as application:
            application.screenAt.return_value.availableGeometry.return_value = area
            self.rest(canvas, canvas.point_of("1"))
            application.screenAt.assert_called_once_with(canvas.mapToGlobal(canvas.point_of("1").toPoint()))
        self.assertTrue(area.contains(canvas._stack_tip.geometry()))

    def test_a_screen_that_starts_elsewhere(self):
        self.assertEqual(self.spot((200, 100), [(-1000, 300, 40, 40)], (-980, 310), (-1920, 0, 1920, 1080)),
                         (-1080, 194))

    def test_with_no_room_it_covers_the_least(self):
        self.assertEqual(self.spot((300, 200), [(0, 0, 400, 180)], (200, 90), (0, 0, 400, 300)), (50, 100))

    def test_it_keeps_off_the_whole_stack(self):
        """In a window of the app's least size and at each icon size, with
        the stack anywhere in the picture."""
        from PySide6.QtCore import QRect, QRectF

        from gui.positions_canvas import CANVAS_LEAST
        self.icons(*range(1, 13))
        for icon in (100, 400):
            for x, y in ((0.02, 0.02), (0.5, 0.5), (0.98, 0.5), (0.5, 0.98)):
                canvas = self.shown([player(n, x + 0.001 * n, y) for n in range(1, 13)], icon=icon,
                                    size=CANVAS_LEAST)
                canvas.move(200, 300)
                stack, = canvas.stacks()
                self.rest(canvas, stack.boxes[0].center())
                window = QRectF(canvas._stack_tip.geometry())
                corner = canvas.mapToGlobal(canvas.rect().topLeft())
                self.assertFalse(any(window.intersects(box.translated(corner)) for box in stack.boxes), (icon, x, y))
                self.assertTrue(canvas.screen().availableGeometry().contains(QRect(canvas._stack_tip.geometry())))
                canvas.hide()


# --------------------------------------------------------------- small helpers --

def _at(x, y):
    from PySide6.QtCore import QPointF
    return QPointF(x, y)


def _whole(x, y):
    from PySide6.QtCore import QPoint
    return QPoint(x, y)


def _font(points):
    from PySide6.QtGui import QFont
    font = QFont()
    font.setPointSize(points)
    return font


def _palette():
    from PySide6.QtGui import QColor, QPalette
    return QPalette(QColor("#2d2d2d"))


def _follow():
    from gui.positions_ticks import follow_of
    return follow_of(0, False)


def _colour(image, x, y):
    """The picture's at a place of the window, whatever the screen's scale."""
    ratio = image.devicePixelRatio()
    return image.pixelColor(int((x + 0.5) * ratio), int((y + 0.5) * ratio))


def _inked(image, box):
    """Whether something is written in *box* of the window's picture."""
    return any(_colour(image, x, y).lightness() < 140
               for x in range(box.left(), box.right()) for y in range(box.top(), box.bottom()))


if __name__ == "__main__":
    unittest.main()
