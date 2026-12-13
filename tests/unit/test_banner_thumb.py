#!/usr/bin/env python3
"""The score banner under a run's result in the fight list (issue #357,
gui.banner_thumb), offscreen: which saved banners are shown and how large,
the result row that holds one, the list going on to it when it follows the
newest fight, and staying put for a reader who is elsewhere."""

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_fight_list_gui import HAVE_QT, RESULT, _ensure_app, _entry

BANNER = (1056, 198)     # a saved banner's size on a 3840 x 2160 game
OLD_CROP = (2304, 208)   # one saved before v0.48.0, the whole strip read
COLOUR = (200, 30, 90)   # nothing the list draws


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class ThumbTestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = _ensure_app()

    def setUp(self):
        from gui import banner_thumb, instance_art
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        fresh = patch.object(banner_thumb, "_cache", None)
        fresh.start()
        self.addCleanup(fresh.stop)
        self.addCleanup(instance_art.set_enabled, True)
        instance_art.set_enabled(True)
        contrast = patch.object(instance_art, "high_contrast", return_value=False)
        contrast.start()
        self.addCleanup(contrast.stop)
        self._pointer_over_the_list(False)

    def _pointer_over_the_list(self, over):
        """Offscreen, a window can open under the pointer."""
        from PySide6.QtWidgets import QWidget
        under = patch.object(QWidget, "underMouse", return_value=over)
        under.start()
        self.addCleanup(under.stop)

    def _pump(self):
        for _ in range(5):
            self.app.processEvents()

    def _png(self, size=BANNER, name="banner.png"):
        from PySide6.QtGui import QColor, QImage
        image = QImage(*size, QImage.Format_RGB32)
        image.fill(QColor(*COLOUR))
        path = self.root / name
        self.assertTrue(image.save(str(path)))
        return path

    def _run(self, fights=3, banner=None, zone="Sunspire", zone_id="1121"):
        """A run's fights, the last with its result and *banner*."""
        run = [_entry(f"Boss {n}", zone, zone_id) for n in range(fights)]
        run[-1].trial_result = dict(RESULT, name=zone)
        run[-1].banner_path = banner
        return run

    def _list(self, fights, size=(900, 400)):
        from gui.fight_list import FightList
        lst = FightList()
        self.addCleanup(lst.close)
        lst.resize(*size)
        lst.set_fights(fights)
        lst.show()
        self._pump()
        return lst

    def _result_items(self, lst):
        from gui.fight_list import KIND_ROLE
        from gui.fight_list import RESULT as RESULT_ROW
        return [lst.item(row) for row in range(lst.count())
                if lst.item(row).data(KIND_ROLE) == RESULT_ROW]

    def _height(self, lst, n=-1):
        return lst.visualItemRect(self._result_items(lst)[n]).height()

    def _plain_height(self, lst):
        """A row's height with no picture: a fight's, in the same font."""
        return lst.visualItemRect(lst.fight_item(0)).height()

    def _in_view(self, lst, item):
        """The whole height of the row; it can be wider than the list."""
        rect, view = lst.visualItemRect(item), lst.viewport().rect()
        return rect.top() >= view.top() and rect.bottom() <= view.bottom()


class TestWhichBannersAreShown(ThumbTestCase):

    def _size(self, path, room=900, line=16, dpr=1.0, **kwargs):
        from gui import banner_thumb
        size = banner_thumb.thumb_size(path, room, line, dpr, **kwargs)
        return size.toTuple() if size is not None else None

    def test_the_size_follows_the_text_the_room_and_the_picture(self):
        path = self._png()
        # Its shape is that of what is shown of it: 1056 x 198 without its foot
        self.assertEqual(self._size(path), (322, 52))          # THUMB_LINES lines of text
        self.assertEqual(self._size(path, room=2000), (322, 52))  # a wide list adds nothing
        self.assertEqual(self._size(path, room=200), (200, 32))   # its shape kept
        self.assertEqual(self._size(path, line=32), (645, 104))   # text at 200%
        self.assertEqual(self._size(path, line=32, dpr=2.0), (528, 85))  # never enlarged
        self.assertIsNone(self._size(path, room=110))             # too small to say anything

    def test_hide_names_the_setting_and_high_contrast_show_none(self):
        from gui import instance_art
        path = self._png()
        self.assertIsNone(self._size(path, hide_names=True))
        instance_art.set_enabled(False)
        self.assertIsNone(self._size(path))
        instance_art.set_enabled(True)
        with patch.object(instance_art, "high_contrast", return_value=True):
            self.assertIsNone(self._size(path))
        self.assertIsNotNone(self._size(path))

    def test_a_picture_of_another_shape_is_not_shown(self):
        self.assertIsNone(self._size(self._png(OLD_CROP, "old.png")))
        self.assertIsNone(self._size(self._png((300, 200), "tall.png")))
        # One grabbed while the game was still drawing it
        self.assertIsNone(self._size(self._png((669, 227), "half.png")))
        # Whole ones, the least and the most wide of those saved so far
        self.assertIsNotNone(self._size(self._png((1056, 227), "squat.png")))
        self.assertIsNotNone(self._size(self._png((1056, 198), "long.png")))

    def test_no_file_or_no_picture_is_none(self):
        self.assertIsNone(self._size(None))
        self.assertIsNone(self._size(""))
        self.assertIsNone(self._size(self.root / "gone.png"))
        broken = self.root / "broken.png"
        broken.write_bytes(b"not a picture")
        self.assertIsNone(self._size(broken))

    def test_a_file_in_the_cloud_alone_is_not_read(self):
        """Reading it would wait for the download on the window's thread."""
        from gui import banner_thumb
        path = self._png()
        for mark in (0x1000, 0x40000, 0x400000):
            with patch.object(banner_thumb, "_cache", None), \
                    patch.object(banner_thumb.os, "stat",
                                 return_value=SimpleNamespace(st_file_attributes=0x20 | mark)), \
                    patch.object(banner_thumb, "QImageReader",
                                 side_effect=AssertionError("the file was read")):
                self.assertIsNone(self._size(path))

    def test_a_file_sent_to_the_cloud_since_is_not_read_for_a_new_size(self):
        """OneDrive can free up a file's space while the app runs."""
        from PySide6.QtCore import QSize

        from gui import banner_thumb
        path, cache = self._png(), banner_thumb.ThumbCache()
        self.assertIsNotNone(cache.usable(path))
        self.assertIsNotNone(cache.fitted(path, QSize(300, 48)))
        with patch.object(banner_thumb.os, "stat",
                          return_value=SimpleNamespace(st_file_attributes=0x400000)):
            self.assertIsNone(cache.fitted(path, QSize(200, 32)))
            self.assertIsNone(cache.usable(path))
            cache.recheck()
            self.assertIsNone(cache.usable(path))
        cache.recheck()
        self.assertIsNotNone(cache.usable(path))

    def test_a_deleted_file_is_not_shown_after_the_next_layout(self):
        path = self._png()
        lst = self._list(self._run(banner=path))
        lst.viewport().grab()
        path.unlink()
        lst.refresh_art()
        self._pump()
        self.assertEqual(self._height(lst), self._plain_height(lst))

    def test_a_file_that_comes_back_is_shown_at_the_next_layout(self):
        """Down from the cloud, or back in its folder."""
        lst = self._list(self._run(banner=self.root / "banner.png"))
        self.assertEqual(self._height(lst), self._plain_height(lst))
        self._png()
        self.assertEqual(self._height(lst), self._plain_height(lst))  # not between two layouts
        lst.refresh_art()
        self._pump()
        self.assertGreater(self._height(lst), self._plain_height(lst))

    def test_the_foot_of_the_picture_is_left_out(self):
        """Where the top of a line of chat can show."""
        from PySide6.QtCore import QSize
        from PySide6.QtGui import QColor, QImage

        from gui import banner_thumb
        image = QImage(1000, 200, QImage.Format_RGB32)
        image.fill(QColor(*COLOUR))
        for y in range(174, 200):
            for x in range(1000):
                image.setPixelColor(x, y, QColor("white"))
        path = self.root / "chat.png"
        self.assertTrue(image.save(str(path)))
        fitted = banner_thumb.ThumbCache().fitted(path, QSize(300, 52), 1.0)
        self.assertEqual(fitted.size().toTuple(), (300, 52))
        for y in (0, 26, 51):
            self.assertEqual(QColor(fitted.pixel(150, y)).getRgb()[:3], COLOUR)

    def test_the_fitted_pictures_kept_are_bounded(self):
        from PySide6.QtCore import QSize

        from gui import banner_thumb
        path, cache = self._png(), banner_thumb.ThumbCache()
        for width in range(200, 200 + 3 * banner_thumb.FITTED_KEPT):
            image = cache.fitted(path, QSize(width, 40), 1.5)
            self.assertEqual((image.width(), image.devicePixelRatio()), (round(width * 1.5), 1.5))
        self.assertEqual(len(cache._fitted), banner_thumb.FITTED_KEPT)


class TestTheResultRow(ThumbTestCase):

    def test_it_holds_the_banner_under_its_words(self):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QColor

        from gui.fight_list import INSTANCE_DESCRIPTION
        lst = self._list(self._run(banner=self._png()))
        item = self._result_items(lst)[0]
        plain, rect = self._plain_height(lst), lst.visualItemRect(item)
        self.assertGreater(rect.height(), 2 * plain)
        image = lst.viewport().grab().toImage()
        ratio = image.devicePixelRatio()

        def is_picture(x, y):
            found = QColor(image.pixel(round(x * ratio), round(y * ratio)))
            return all(abs(a - b) < 12 for a, b in zip(found.getRgb()[:3], COLOUR))

        self.assertTrue(is_picture(60, rect.top() + plain + 10))
        self.assertFalse(any(is_picture(x, rect.top() + plain // 2) for x in range(0, 300, 7)))
        self.assertFalse(is_picture(rect.left() + 1, rect.top() + plain + 10))  # in from the edge
        # The row is what it was: one row, inert, its words, what is read out
        self.assertEqual(item.text(),
                         "✓ Sunspire vet · Vitality 35/36 · 253,117 · 22:31 · banner saved")
        self.assertEqual(item.flags(), Qt.NoItemFlags)
        self.assertEqual(item.data(Qt.AccessibleDescriptionRole), INSTANCE_DESCRIPTION)
        self.assertEqual(lst.count(), 1 + 3 + 1)

    def test_a_run_without_one_and_one_not_shown_have_the_plain_row(self):
        without = self._list(self._run())
        self.assertEqual(self._height(without), self._plain_height(without))
        self.assertFalse(self._result_items(without)[0].text().endswith("banner saved"))
        old = self._list(self._run(banner=self._png(OLD_CROP)))
        self.assertEqual(self._height(old), self._plain_height(old))
        self.assertTrue(self._result_items(old)[0].text().endswith(" · banner saved"))

    def test_the_cue_is_drawn_only_when_the_picture_is_not(self):
        """Beside the picture it says nothing new."""
        from PySide6.QtGui import QColor

        from gui.fight_list import BANNER_CUE
        lst = self._list(self._run(banner=self._png()))
        item = self._result_items(lst)[0]
        metrics = lst.fontMetrics()
        left = lst.visualItemRect(item).left() + metrics.horizontalAdvance(
            item.text().removesuffix(BANNER_CUE)) + 12

        def ink_after_the_words():
            image = lst.viewport().grab().toImage()
            ratio, row = image.devicePixelRatio(), lst.visualItemRect(item)
            ground = QColor(image.pixel(round(800 * ratio), round((row.top() + 4) * ratio)))
            return any(QColor(image.pixel(round(x * ratio), round(y * ratio))) != ground
                       for x in range(left, left + metrics.horizontalAdvance("banner saved"))
                       for y in range(row.top() + 2, row.top() + self._plain_height(lst) - 2))

        self.assertFalse(ink_after_the_words())
        lst.hide_names = True
        self._pump()
        self.assertTrue(ink_after_the_words())

    def test_a_banded_block_keeps_its_band_beside_the_picture(self):
        from PySide6.QtGui import QColor, QPalette

        from gui.fight_list import band_color
        lst = self._list(self._run() + self._run(banner=self._png(), zone="Kyne's Aegis",
                                                 zone_id="1196"))
        item = self._result_items(lst)[-1]
        lst.scrollToItem(item)
        self._pump()
        rect = lst.visualItemRect(item)
        image = lst.viewport().grab().toImage()
        ratio = image.devicePixelRatio()
        palette = lst.palette()
        band = band_color(palette.color(QPalette.Base), palette.color(QPalette.Text))
        found = QColor(image.pixel(round(800 * ratio), round((rect.bottom() - 12) * ratio)))
        self.assertEqual(found.getRgb()[:3], band.getRgb()[:3])

    def test_hide_names_takes_it_away_and_gives_it_back(self):
        lst = self._list(self._run(banner=self._png()))
        tall = self._height(lst)
        lst.hide_names = True
        self._pump()
        self.assertEqual(self._height(lst), self._plain_height(lst))
        self.assertTrue(self._result_items(lst)[0].text().endswith(" · banner saved"))
        lst.hide_names = False
        self._pump()
        self.assertEqual(self._height(lst), tall)

    def test_a_narrower_list_makes_it_smaller(self):
        """And the rows under it close up: Qt asks a row's height anew at
        any time, but places the next row at a layout only."""
        lst = self._list(self._run(banner=self._png((1584, 198)))
                         + self._run(zone="Kyne's Aegis", zone_id="1196"))
        item = self._result_items(lst)[0]

        def height():
            rect = lst.visualItemRect(item)
            under = lst.visualItemRect(lst.item(lst.row(item) + 1))
            self.assertEqual(under.top(), rect.bottom() + 1)
            return rect.height()

        tall = height()
        lst.resize(200, 400)
        self._pump()
        self.assertLess(height(), tall)
        self.assertGreater(height(), self._plain_height(lst))
        lst.resize(900, 400)
        self._pump()
        self.assertEqual(height(), tall)

    def test_the_scroll_bar_does_not_change_its_size(self):
        """A picture that grew as the bar went brought the bar back, and the
        list was laid out without end (the review of PR #361)."""
        lst = self._list(self._run(banner=self._png()), size=(250, 400))
        bar, heights, widths = lst.verticalScrollBar(), [], []
        for size, shown in (((250, 400), False), ((250, 90), True)):
            lst.resize(*size)
            self._pump()
            self.assertEqual(bar.isVisible(), shown)
            heights.append(self._height(lst))
            widths.append(lst.viewport().width())
            picture = lst.banner_rect(self._result_items(lst)[0])
            self.assertLess(picture.right(), lst.viewport().width())
        self.assertGreater(widths[0], widths[1])
        self.assertEqual(heights[0], heights[1])

    def test_its_height_is_the_same_asked_outside_a_layout(self):
        """Windows 11's style starts the text elsewhere in the empty row Qt
        asks with then, so a resize compared with heights never laid out."""
        from PySide6.QtWidgets import QProxyStyle, QStyle

        class Windows11(QProxyStyle):
            def subElementRect(self, element, option, widget=None):
                rect = super().subElementRect(element, option, widget)
                if element == QStyle.SE_ItemViewItemText and not option.rect.isEmpty():
                    rect.translate(6, 0)
                return rect

        lst = self._list(self._run(banner=self._png()), size=(250, 400))
        style = Windows11("Fusion")
        self.addCleanup(lst.setStyle, None)
        lst.setStyle(style)
        self._pump()
        item = self._result_items(lst)[0]
        self.assertEqual(lst.sizeHintForRow(lst.row(item)), lst.visualItemRect(item).height())

    def test_the_cue_that_is_not_drawn_takes_no_room(self):
        """A list with the room for the words but not for BANNER_CUE after
        them: nothing is cut with the picture there, and the hover does not
        repeat the line."""
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent

        from gui.fight_list import BANNER_CUE, INSTANCE_CUE

        def hover(pos):
            lst.viewportEvent(QHelpEvent(QEvent.ToolTip, pos, lst.viewport().mapToGlobal(pos)))
            return lst.current_tooltip

        lst = self._list(self._run(banner=self._png()))
        item = self._result_items(lst)[0]
        words = lst.fontMetrics().horizontalAdvance(item.text().removesuffix(BANNER_CUE))
        lst.resize(words + 60, 400)
        self._pump()
        line = lst.visualItemRect(item).topLeft() + QPoint(20, 5)
        self.assertEqual(hover(line), INSTANCE_CUE)
        lst.hide_names = True  # no picture, and the cue in its place
        self._pump()
        self.assertEqual(hover(line), f"{item.text()}\n{INSTANCE_CUE}")

    def test_a_resize_that_leaves_its_size_lays_nothing_out(self):
        """A layout at each step of a dragged splitter is slow in a long list."""
        lst = self._list(self._run(banner=self._png()))
        with patch.object(lst, "scheduleDelayedItemsLayout") as asked:
            lst.resize(880, 400)
            self._pump()
            asked.assert_not_called()
            lst.resize(200, 400)
            self._pump()
            asked.assert_called()

    def test_a_height_laid_out_between_two_resizes_is_the_one_compared(self):
        """Names shown again between them made the row taller: the list then
        resized to no room for the picture left a gap under the words."""
        lst = self._list(self._run(banner=self._png())
                         + self._run(zone="Kyne's Aegis", zone_id="1196"), size=(400, 400))
        item = self._result_items(lst)[0]
        lst.hide_names = True
        self._pump()
        lst.resize(398, 400)
        self._pump()
        lst.hide_names = False
        self._pump()
        self.assertGreater(lst.visualItemRect(item).height(), self._plain_height(lst))
        lst.resize(110, 400)
        self._pump()
        self.assertEqual(lst.visualItemRect(item).height(), self._plain_height(lst))
        under = lst.visualItemRect(lst.item(lst.row(item) + 1))
        self.assertEqual(under.top(), lst.visualItemRect(item).bottom() + 1)

    def test_a_file_that_can_be_read_no_more_gives_the_words_back(self):
        path = self._png()
        lst = self._list(self._run(banner=path), size=(900, 60))  # the result below the view
        self.assertGreater(self._height(lst), self._plain_height(lst))
        path.unlink()
        lst.resize(900, 400)
        self._pump()
        lst.viewport().grab()
        self._pump()
        self.assertEqual(self._height(lst), self._plain_height(lst))



class TestAClickOnIt(ThumbTestCase):

    def setUp(self):
        super().setUp()
        self.lst = self._list(self._run(banner=self._png()))
        self.opened = []
        self.lst.instance_requested.connect(lambda row: self.opened.append(("instance", row)))
        self.lst.banner_requested.connect(lambda row: self.opened.append(("banner", row)))
        self.item = self._result_items(self.lst)[0]
        self.row = self.lst.row(self.item)
        picture = self.lst.banner_rect(self.item)
        self.on_picture = picture.center()
        self.on_words = self.lst.visualItemRect(self.item).topLeft() + (
            picture.topLeft() - self.lst.visualItemRect(self.item).topLeft()) / 2
        self.beside = picture.center()
        self.beside.setX(picture.right() + 40)

    def _mouse(self, what, pos):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        getattr(QTest, what)(self.lst.viewport(), Qt.LeftButton, Qt.NoModifier, pos)

    def test_it_opens_the_banner_and_the_rest_of_the_row_the_instance(self):
        for pos, what in ((self.on_picture, "banner"), (self.on_words, "instance"),
                          (self.beside, "instance")):
            self.opened.clear()
            self._mouse("mouseClick", pos)
            self.assertEqual(self.opened, [(what, self.row)])

    def test_a_button_let_go_on_the_other_half_opens_neither(self):
        for down, up in ((self.on_picture, self.on_words), (self.on_words, self.on_picture)):
            self._mouse("mousePress", down)
            self._mouse("mouseRelease", up)
            self.assertEqual(self.opened, [])

    def test_a_double_click_opens_it_once(self):
        self._mouse("mouseClick", self.on_picture)
        self._mouse("mouseDClick", self.on_picture)
        self._mouse("mouseRelease", self.on_picture)
        self.assertEqual(self.opened, [("banner", self.row)])

    def test_the_hover_line_says_which(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QHelpEvent

        from gui.fight_list import BANNER_HOVER, INSTANCE_CUE
        for pos, text in ((self.on_picture, BANNER_HOVER), (self.on_words, INSTANCE_CUE),
                          (self.beside, INSTANCE_CUE)):
            self.lst.viewportEvent(
                QHelpEvent(QEvent.ToolTip, pos, self.lst.viewport().mapToGlobal(pos)))
            self.assertEqual(self.lst.current_tooltip, text)

    def test_with_the_picture_away_the_whole_row_is_the_instance(self):
        self.lst.hide_names = True
        self._pump()
        self.assertIsNone(self.lst.banner_rect(self.item))
        self._mouse("mouseClick", self.lst.visualItemRect(self.item).center())
        self.assertEqual(self.opened, [("instance", self.row)])


class TestTheListGoesOnToIt(ThumbTestCase):

    SIZE = (900, 240)  # room for a few rows only

    def test_the_newest_fight_is_chosen_with_its_result_in_view(self):
        lst = self._list(self._run(30, banner=self._png()), self.SIZE)
        lst.select_fight(-1)           # any other choice: the fight alone
        self._pump()
        self.assertFalse(self._in_view(lst, self._result_items(lst)[0]))
        lst.select_newest()
        self._pump()
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))
        self.assertTrue(self._in_view(lst, lst.currentItem()))

    def test_a_banner_that_comes_later_comes_into_view(self):
        run = self._run(30)
        lst = self._list(run, self.SIZE)
        lst.select_newest()
        self._pump()
        run[-1].banner_path = self._png()
        lst.update_fight(run[-1])
        self._pump()
        self.assertGreater(self._height(lst), self._plain_height(lst))
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))
        self.assertTrue(self._in_view(lst, lst.currentItem()))
        self.assertIs(lst.current_entry(), run[-1])

    def test_a_banner_for_the_run_before_keeps_the_newest_fight_in_view(self):
        """The next fight can end before the capture does."""
        run = self._run(30)
        lst = self._list([*run, _entry("Later", "Kyne's Aegis", "1196")], self.SIZE)
        lst.select_newest()
        self._pump()
        run[-1].banner_path = self._png()
        lst.update_fight(run[-1])
        self._pump()
        self.assertGreater(self._height(lst), self._plain_height(lst))
        self.assertTrue(self._in_view(lst, lst.currentItem()))

    def test_a_reader_elsewhere_is_not_moved(self):
        run = self._run(30)
        lst = self._list(run, self.SIZE)
        bar = lst.verticalScrollBar()
        # On an older fight
        lst.select_fight(2)
        self._pump()
        place = bar.value()
        run[-1].banner_path = self._png()
        lst.update_fight(run[-1])
        self._pump()
        self.assertEqual(bar.value(), place)
        # On the newest, but scrolled up from the list's end: by the whole of
        # it, or by a few rows, with that fight still in view
        for steps_up in (1000, 2):
            run[-1].banner_path = None
            lst.update_fight(run[-1])
            lst.select_newest()
            self._pump()
            bar.setValue(bar.maximum() - steps_up)
            self._pump()
            place = bar.value()
            run[-1].banner_path = self._png(name=f"again {steps_up}.png")
            lst.update_fight(run[-1])
            self._pump()
            self.assertEqual(bar.value(), place)

    def test_the_page_keys_pass_it_in_a_very_short_list(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        lst = self._list(self._run(4, banner=self._png())
                         + self._run(4, zone="Kyne's Aegis", zone_id="1196"), (900, 60))
        for key, start, end in ((Qt.Key_PageDown, 0, 7), (Qt.Key_PageUp, -1, 0)):
            lst.select_fight(start)
            self._pump()
            for _ in range(8):
                QTest.keyClick(lst, key)
            self.assertEqual(lst.current_fight_index(), end)

    def test_a_list_at_its_foot_stays_there_when_resized(self):
        run = self._run(30)
        lst = self._list(run, (900, 340))
        lst.select_newest()
        self._pump()
        lst.resize(900, 240)
        self._pump()
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))
        run[-1].banner_path = self._png()  # and what comes next is followed still
        lst.update_fight(run[-1])
        self._pump()
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))
        lst.resize(200, 240)
        self._pump()
        small = self._height(lst)
        lst.resize(340, 240)  # a wider list, a larger picture
        self._pump()
        self.assertGreater(self._height(lst), small)
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))

    def test_a_resize_moves_no_reader_who_is_elsewhere(self):
        run = self._run(30, banner=self._png())
        lst = self._list(run, (900, 340))
        bar = lst.verticalScrollBar()
        lst.select_newest()
        self._pump()
        bar.setValue(bar.maximum() - 2)
        place = bar.value()
        lst.resize(900, 300)
        self._pump()
        self.assertEqual(bar.value(), place)
        lst.select_fight(5)
        bar.setValue(4)
        lst.resize(900, 240)
        self._pump()
        self.assertEqual(bar.value(), 4)

    def test_the_rows_do_not_move_under_the_pointer(self):
        """A click may be on its way: the list goes on once it has left."""
        from PySide6.QtCore import QEvent
        run = self._run(30)
        lst = self._list(run, self.SIZE)
        lst.select_newest()
        self._pump()
        self._pointer_over_the_list(True)
        bar, banners = lst.verticalScrollBar(), iter(("one.png", "two.png"))

        def banner_comes():
            place = bar.value()
            run[-1].banner_path = self._png(name=next(banners))
            lst.update_fight(run[-1])
            self._pump()
            self.assertEqual(bar.value(), place)
            self.assertFalse(self._in_view(lst, self._result_items(lst)[0]))

        banner_comes()
        self.app.sendEvent(lst, QEvent(QEvent.Leave))
        self._pump()
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))
        # Not for a reader who scrolled meanwhile
        run[-1].banner_path = None
        lst.update_fight(run[-1])
        self._pump()
        banner_comes()
        bar.setValue(3)
        self.app.sendEvent(lst, QEvent(QEvent.Leave))
        self._pump()
        self.assertEqual(bar.value(), 3)

    def test_the_keys_that_go_down_reach_it(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        lst = self._list(self._run(30, banner=self._png()), self.SIZE)
        for key, start in ((Qt.Key_End, 0), (Qt.Key_Down, -2), (Qt.Key_Down, -1),
                           (Qt.Key_PageDown, -1)):
            lst.select_fight(start)
            self._pump()
            self.assertFalse(self._in_view(lst, self._result_items(lst)[0]))
            QTest.keyClick(lst, key)
            self._pump()
            self.assertIs(lst.current_entry(), lst.entry_at(lst.row(lst.fight_item(-1))))
            self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))
            lst.select_fight(0)
            self._pump()

    def test_an_empty_list_has_no_newest(self):
        lst = self._list([])
        lst.select_newest()
        self.assertIsNone(lst.current_entry())

    def test_names_shown_again_at_the_foot_bring_the_banner_into_view(self):
        lst = self._list(self._run(30, banner=self._png()), self.SIZE)
        lst.hide_names = True
        lst.select_newest()
        self._pump()
        lst.hide_names = False
        self._pump()
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))


class TestTheWindow(ThumbTestCase):

    def _window(self, **config_values):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=self.root / "config.json")
        config.set("log_path", str(self.root / "Encounter.log"))
        config.set("update.check_enabled", False)
        for key, value in config_values.items():
            config.set(key.replace("__", "."), value)
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        self.addCleanup(win.close)
        win.resize(1080, 420)
        win.show()
        self._pump()
        return win

    def test_a_capture_that_reports_after_the_fight_shows_in_the_list(self):
        win = self._window()
        run = self._run(30)
        for entry in run:
            win._on_fight_completed(entry)
        self._pump()
        lst = win.history_list
        self.assertIs(lst.current_entry(), run[-1])
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))
        plain = self._height(lst)
        win._banner_burst = SimpleNamespace(target=SimpleNamespace(key="run"), entry=run[-1])
        win._on_banner_finished(self._png(), "Score banner saved")
        self._pump()
        self.assertGreater(self._height(lst), plain)
        self.assertTrue(self._in_view(lst, self._result_items(lst)[0]))

    def test_a_click_on_it_opens_the_saved_picture(self):
        """On the result's own banner, whatever fight is on screen, which
        stays on screen."""
        win = self._window()
        first, second = self._png(name="first.png"), self._png(name="second.png")
        runs = self._run(banner=first) + self._run(banner=second, zone="Kyne's Aegis",
                                                   zone_id="1196")
        for entry in runs:
            win._on_fight_completed(entry)
        self._pump()
        lst = win.history_list
        with patch("gui.main_window.QDesktopServices.openUrl") as opened:
            for item in self._result_items(lst):
                lst.banner_requested.emit(lst.row(item))
        self.assertEqual([Path(call.args[0].toLocalFile()).name for call in opened.call_args_list],
                         ["first.png", "second.png"])
        self.assertIs(lst.current_entry(), runs[-1])

    def test_the_hide_names_button_takes_it_away(self):
        win = self._window()
        for entry in self._run(banner=self._png()):
            win._on_fight_completed(entry)
        self._pump()
        lst = win.history_list
        self.assertGreater(self._height(lst), self._plain_height(lst))
        win.hide_names_action.setChecked(True)
        self._pump()
        self.assertEqual(self._height(lst), self._plain_height(lst))

    def test_a_window_opened_with_names_hidden_shows_none(self):
        win = self._window(privacy__hide_names=True)
        for entry in self._run(banner=self._png()):
            win._on_fight_completed(entry)
        self._pump()
        self.assertEqual(self._height(win.history_list), self._plain_height(win.history_list))


if __name__ == "__main__":
    unittest.main()
