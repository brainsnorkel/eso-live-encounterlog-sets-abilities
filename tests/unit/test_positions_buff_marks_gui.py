#!/usr/bin/env python3
"""The picked buff on the fight replay's picture (issue #678), offscreen: what
the canvas is told of it and what it keeps."""

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_positions_isometric_gui import IsoTestCase


@unittest.skipUnless(HAVE_QT, "PySide6 is not installed")
class TestWhatTheCanvasIsTold(IsoTestCase):

    def _bare(self):
        from gui.positions_canvas import PositionsCanvas
        canvas = PositionsCanvas()
        self.addCleanup(canvas.deleteLater)
        return canvas

    def test_no_buff_is_picked_at_first(self):
        self.assertIsNone(self._bare().buff())

    def test_a_picked_buff_is_kept_with_who_has_it(self):
        from PySide6.QtGui import QColor, QImage

        from gui.positions_canvas import BuffMark
        canvas, image = self._bare(), QImage(32, 32, QImage.Format_ARGB32)
        marks = {"7": BuffMark(QColor("#e87ba4")), "9": BuffMark(None)}
        canvas.set_buff(image, marks)
        self.assertEqual(canvas.buff(), (image, marks))
        self.assertFalse(marks["7"].double)

    def test_a_buff_nobody_has_is_still_picked(self):
        from PySide6.QtGui import QImage
        canvas, image = self._bare(), QImage(32, 32, QImage.Format_ARGB32)
        canvas.set_buff(image, {})
        self.assertEqual(canvas.buff(), (image, {}))

    def test_none_takes_it_off(self):
        from PySide6.QtGui import QImage
        canvas = self._bare()
        canvas.set_buff(QImage(32, 32, QImage.Format_ARGB32), {})
        canvas.set_buff(None)
        self.assertIsNone(canvas.buff())


if __name__ == "__main__":
    unittest.main()
