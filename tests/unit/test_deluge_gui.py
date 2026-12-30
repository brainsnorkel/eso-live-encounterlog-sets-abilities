#!/usr/bin/env python3
"""Taleria's Deluge on the screen (issue #605), offscreen: the finding behind
the (i) of the fight page, of the fight list and of the page over several
fights, and in no copy and on no build page; and its circle in the fight replay,
where, how wide and how long, in both views, with whose it was."""

import math
import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import deluge
from tests.unit.test_deluge import AT, ROUND, pull
from tests.unit.test_gui import HAVE_QT
from tests.unit.test_positions_window_gui import PositionsTestCase, split_and_states

TITLE = "Exploded with Deluge near others: 1 hit, 1 death"
HEADING = "Mechanics that hit others"


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class DelugeCase(PositionsTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.log, cls.path, cls.fights, cls.states = split_and_states(
            cls.root, pull(*ROUND, end=AT + 20_000), "deluge.log")
        cls.entry = cls.fights[0]

    def row(self, unit="2"):
        return next(row for row in self.entry.players if str(row["unit_id"]) == unit)


class TestTheFinding(DelugeCase):

    def test_the_i_and_its_hover_are_on_the_row_of_who_exploded(self):
        from gui.fight_render import issues_href, issues_tooltips, render_html
        tips = issues_tooltips(self.entry)
        mine = {key: text for key, text in tips.items() if HEADING in text}
        self.assertEqual(list(mine), [issues_href("2")])
        self.assertIn(TITLE, mine[issues_href("2")])
        self.assertIn(f'href="{issues_href("2")}"', render_html(self.entry, detailed=False))

    def test_a_screen_reader_hears_which_of_the_two_it_is(self):
        from gui.fight_render import render_html
        row = self.row()
        for build, words in (([], "mechanics that hit others"),
                             (row["build_issues"] or [{"title": "x"}], "possible build issues and mechanics that hit others")):
            with mock.patch.dict(row, build_issues=build):
                self.assertIn(f'alt="{words}"', render_html(self.entry, detailed=False))

    def test_the_pop_up_has_it_under_a_heading_of_its_own(self):
        from gui.fight_render import ISSUES_TITLE, issues_html, play_issues_html
        words = play_issues_html(self.row())
        self.assertIn(HEADING, words)
        self.assertIn(TITLE, words)
        self.assertIn("be more than 19 m from everybody", words)
        self.assertEqual(play_issues_html(self.row("3")), "")
        self.assertEqual(play_issues_html(None), "")
        # Beside a fault of the build, each under its own heading
        both = dict(self.row(), build_issues=[{"rule": "x", "title": "A build fault", "detail": "Why"}])
        self.assertNotIn(TITLE, issues_html(both))
        self.assertIn(ISSUES_TITLE, issues_html(both))

    def test_the_main_window_says_both_in_the_pop_up(self):
        """_issues_words is what the pop-up is made of."""
        from types import SimpleNamespace

        from gui.main_window import MainWindow
        words = MainWindow._issues_words(SimpleNamespace(_dark=False), self.entry, "2")
        self.assertIn(TITLE, words)

    def test_the_fight_list_marks_the_fight_and_says_who(self):
        from gui.fight_render import (
            fight_issues_tooltip,
            has_issues,
            issues_description,
        )
        self.row()["build_issues"].clear()
        self.assertTrue(has_issues(self.entry))
        tip = fight_issues_tooltip(self.entry)
        self.assertLess(tip.index(HEADING), tip.index("@björk"))
        self.assertLess(tip.index("@björk"), tip.index(TITLE))
        self.assertIn("mechanics that hit others: 1 player", issues_description(self.entry).lower())

    def test_the_page_over_several_fights_counts_the_fights(self):
        import copy

        from gui.instance_render import render_instance_html
        for fights, words in (([self.entry], deluge.TITLE),
                              ([self.entry, copy.copy(self.entry)], f"{deluge.TITLE} ×2")):
            page = render_instance_html(fights, lambda fight: 0)
            self.assertIn(f"{HEADING}: {words}</td>", page)
            self.assertNotIn(TITLE, page)

    def test_no_copy_and_no_build_page_has_it(self):
        """It names a player for others' deaths: in the app's own window only."""
        import session_recap
        from gui.build_render import render_build_html
        from gui.fight_render import render_plain_text
        for text in (render_build_html(self.entry, "2"), render_plain_text(self.entry),
                     session_recap.recap_text([self.entry])):
            self.assertNotIn("Deluge", text)


class TestTheCircle(DelugeCase):

    def shown(self, t, isometric=False, **more):
        window = self._window(t=t, unit=None, **more)
        window.set_isometric(isometric)
        window._go_to(t)
        return window

    def test_when_it_is_there(self):
        window = self.shown(AT)
        for t, many in ((AT, 0), (AT + 1, 1), (AT + 9_999, 1), (AT + 10_001, 0)):
            window._go_to(t)
            self.assertEqual(len(window.canvas.scene().blasts), many, t)

    def test_it_goes_out_over_its_last_seconds(self):
        window, left = self.shown(AT + 1), []
        for since in (0, 7_000, 8_500, 9_900):
            window._go_to(AT + 1 + since)
            (blast,) = window.canvas.scene().blasts
            left.append(round(blast.left, 2))
        self.assertEqual(left, [1.0, 1.0, 0.5, 0.03])

    def test_it_is_19_metres_round_where_they_stood_in_both_views(self):
        """In metres, back through the view's own projection."""
        x, y = deluge.MIDDLE[0] + 10 / deluge.MAP_M, deluge.MIDDLE[1]
        for isometric in (False, True):
            canvas = self.shown(AT + 1, isometric).canvas
            ((_blast, outline),) = canvas.blast_outlines()
            view, box = canvas.projection(), outline.boundingRect()
            cx, cy = view.point(x, y)
            self.assertAlmostEqual(box.center().x(), cx, delta=1)
            self.assertAlmostEqual(box.center().y(), cy, delta=1)
            ex, ey = view.point(x + 19 / deluge.MAP_M, y)
            near = min(math.dist((ex, ey), (p.x(), p.y())) for p in outline)
            self.assertLess(near, 1.0, isometric)
            if not isometric:
                self.assertAlmostEqual(box.width(), box.height(), delta=0.01)
                self.assertAlmostEqual(box.width(), 2 * 19 / deluge.MAP_M * view.scale, delta=0.5)

    def test_the_ground_in_it_is_blue_and_outside_it_is_not(self):
        """On the sand: the pool and the sea of her room are blue already."""
        from PySide6.QtCore import QPoint
        canvas = self.shown(AT + 1).canvas
        ((_blast, outline),) = canvas.blast_outlines()
        box = outline.boundingRect()
        inside = QPoint(int(box.left() + box.width() * 0.95), int(box.center().y()))

        def blue():
            colour = canvas.grab().toImage().pixelColor(inside)
            return colour.blue() - colour.red()
        tinted = blue()
        canvas.set_scene(canvas.scene()._replace(blasts=()))
        self.assertLess(blue(), 10)
        self.assertGreater(tinted - blue(), 40)

    def test_an_addon_s_marker_lies_on_the_blue_and_under_the_rim(self):
        """Under the blue a white one had 3.0:1 left of 7.4:1."""
        from types import SimpleNamespace

        from PySide6.QtCore import QPointF, QRectF
        from PySide6.QtGui import QColor
        canvas = self.shown(AT + 1).canvas
        ((_blast, outline),) = canvas.blast_outlines()
        box = outline.boundingRect()
        # As large as a marker can be, over the circle's right edge
        over = QRectF(box.right() - box.width() * 0.1, box.center().y() - 15, box.width() * 0.2, 30)
        canvas._markers = SimpleNamespace(
            paint=lambda painter, *_more, **_named: painter.fillRect(over, QColor("#ff00ff")))
        image = canvas.grab().toImage()

        def at(x):
            return image.pixelColor(QPointF(x, box.center().y() + 8).toPoint()).name()
        self.assertEqual({at(over.left() + 4), at(over.right() - 4)}, {"#ff00ff"})
        across = {at(x) for x in range(int(box.right()) - 4, int(box.right()) + 3)}
        self.assertTrue(across - {"#ff00ff"}, "the rim is covered")

    def test_a_circle_out_of_the_picture_has_no_words_in_it(self):
        canvas = self.shown(AT + 1).canvas
        self.assertEqual(len(self.words_on(canvas)), 1)
        (blast,) = canvas.scene().blasts
        canvas.set_scene(canvas.scene()._replace(blasts=(blast._replace(x=blast.x + 3),)))
        self.assertEqual(self.words_on(canvas), [])

    def words_on(self, canvas):
        """The boxes with words that the canvas has painted for its circles."""
        found, paint = [], type(canvas)._paint_blast_words

        def seen(self, *args):
            found[:] = paint(self, *args)
            return list(found)
        with mock.patch.object(type(canvas), "_paint_blast_words", seen):
            canvas.grab()
        return found

    def test_a_player_with_no_row_has_the_name_of_their_mark(self):
        from gui.positions_canvas import EMPTY_ROSTER, blasts_at
        (blast,) = blasts_at(self.states, EMPTY_ROSTER, AT + 1)
        self.assertEqual((blast.number, blast.name), (None, "@björk"))

    def test_the_moment_copied_does_not_say_who_exploded(self):
        """It is for others, and the table under it has the names."""
        window = self.shown(AT + 1)
        self.assertIn("Deluge", window.canvas.accessibleDescription())
        copied = window.moment_text()
        self.assertNotIn("Deluge: ", copied)
        self.assertIn(window.canvas.accessibleDescription().split(". ")[0], copied)
        window._go_to(AT - 1000)
        self.assertIn(window.canvas.accessibleDescription(), window.moment_text())

    def test_what_is_copied_while_playing_is_all_of_one_moment(self):
        """The words and the table are written once a second or so, and the
        moment copied is theirs and not the frame's (moment_text)."""
        window = self.shown(AT + 1)
        still = window.moment_text()
        window._wall_ms = lambda: 0.0
        window.set_speed(1)
        window.play()
        self.addCleanup(window.pause)
        window._wall_ms = lambda: 400.0
        window._tick()
        self.assertEqual(window.moment(), AT + 401)
        self.assertEqual(window.moment_text(), still)

    def test_two_circles_tint_the_ground_once(self):
        """The marks are read on it: twice as strong they had no contrast."""
        from PySide6.QtCore import QPoint
        canvas = self.shown(AT + 1).canvas
        ((blast, outline),) = canvas.blast_outlines()
        box = outline.boundingRect()
        spot = QPoint(int(box.center().x() + box.width() * 0.2), int(box.top() + box.height() * 0.2))
        one = canvas.grab().toImage().pixelColor(spot)
        canvas.set_scene(canvas.scene()._replace(blasts=(blast, blast._replace(y=blast.y + 0.002))))
        self.assertGreater(one.blue() - one.red(), 40)
        self.assertEqual(canvas.grab().toImage().pixelColor(spot), one)

    def test_the_words_with_and_without_names(self):
        from gui.positions_canvas import blast_text
        for hide in (False, True):
            canvas = self.shown(AT + 1, hide=hide).canvas
            (blast,) = canvas.scene().blasts
            words = blast_text(blast, canvas._names)
            self.assertTrue(words.endswith(", 1 hit, 1 killed"), words)
            self.assertIn(f"Deluge: {blast.number} ", words)
            self.assertEqual("björk" in words, not hide, words)
        self.assertEqual(blast_text(blast._replace(number=None, name="", hit=0, killed=0)),
                         "Deluge: a player, nobody hit")

    def test_the_picture_in_words_has_it_by_number(self):
        window = self.shown(AT + 1)
        said = window.canvas.accessibleDescription()
        (blast,) = window.canvas.scene().blasts
        self.assertIn(f"Deluge: {blast.number}, 1 hit, 1 killed", said)
        self.assertNotIn("björk", said)

    def test_none_on_another_map(self):
        window = self.shown(AT + 1)
        frames = tuple(frame._replace(map_id="1806") for frame in self.states.frames)
        self.addCleanup(setattr, self.states, "frames", self.states.frames)
        self.states.frames = frames
        window._go_to(AT + 2)
        self.assertEqual(window.canvas.scene().blasts, ())


if __name__ == "__main__":
    unittest.main()
