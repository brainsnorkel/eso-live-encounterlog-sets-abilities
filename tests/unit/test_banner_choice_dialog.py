"""The window in which a run's score banner is chosen from the grabs of a
capture that confirmed none (gui.banner_choice_dialog)."""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton

from banner_choices import PARTLY, READ, UNREAD, Choices, Fact, Picture

NEAR = (Fact("Title", "Hel Ra Citadel", "Hel Ra Citadel", READ), Fact("Score", "116058", "11605", PARTLY),
        Fact("Time", "13:37", "", UNREAD), Fact("Vitality bonus", "22000", "", UNREAD),
        Fact("Revives", "22/24", "22/24", READ))
FAR = (Fact("Title", "Hel Ra Citadel", "Hel Ra Citadel", READ), Fact("Score", "116058", "", UNREAD))
TITLE = "✓ Hel Ra Citadel vet · Vitality 22/24 · 116,058 · 13:37"


class BannerChoiceDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.dialog = None

    def tearDown(self):
        if self.dialog is not None:
            self.dialog.close()
            self.dialog.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def _picture(self, name, at_s, facts, size=(1100, 220)):
        path = self.folder / name
        if size is None:
            path.write_bytes(b"no picture")
        else:
            image = QImage(*size, QImage.Format.Format_RGB32)
            image.fill(QColor("#305060"))
            image.save(str(path), "PNG")
        return Picture(path, at_s, facts)

    def _open(self, *pictures, names_hidden=False):
        from gui.banner_choice_dialog import BannerChoiceDialog
        pictures = pictures or (self._picture("1.png", 7.5, NEAR), self._picture("2.png", 18.4, FAR))
        self.dialog = BannerChoiceDialog(TITLE, Choices(self.folder, pictures), names_hidden)
        self.dialog.show()
        self.app.processEvents()
        return self.dialog

    def _texts(self):
        return [label.text() for label in self.dialog.findChildren(QLabel) if label.text()]

    def _button(self, text, nth=0):
        return [each for each in self.dialog.findChildren(QPushButton) if each.text() == text][nth]

    def test_each_picture_has_its_button(self):
        self._open()
        names = [each.accessibleName() for each in self.dialog.findChildren(QPushButton)
                 if each.text() == "Use this one"]
        self.assertEqual(names, ["Use the picture from 7.5 s", "Use the picture from 18.4 s"])

    def test_choosing_one(self):
        self._open()
        self._button("Use this one", 1).click()
        self.assertEqual(self.dialog.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(self.dialog.picked, self.dialog.choices.pictures[1])
        self.assertFalse(self.dialog.none_of_these)

    def test_none_of_these(self):
        self._open()
        self._button("None of these").click()
        self.assertTrue(self.dialog.none_of_these)
        self.assertIsNone(self.dialog.picked)
        self.assertFalse(self.dialog.isVisible())

    def test_leaving_it_for_later(self):
        for leave in (lambda: self._button("Decide later").click(),
                      lambda: QTest.keyClick(self.dialog, Qt.Key.Key_Escape),
                      lambda: QTest.keyClick(self.app.focusWidget() or self.dialog, Qt.Key.Key_Return),
                      lambda: self.dialog.close()):
            self._open()
            leave()
            self.assertFalse(self.dialog.isVisible())
            self.assertIsNone(self.dialog.picked)
            self.assertFalse(self.dialog.none_of_these)

    def test_what_is_said_of_a_picture(self):
        self._open()
        texts = self._texts()
        for text in (TITLE, "7.5 s after the run ended", "18.4 s after the run ended",
                     "Not confirmed: the score was read as 11605, not 116058",
                     "Not confirmed: the score could not be read",
                     "read 11605, expected 116058", "not read, expected 13:37", "22/24"):
            self.assertIn(text, texts)
        self.assertEqual([text for text in texts if text in "✓✗"], ["✓", "✗", "✗", "✗", "✓", "✓", "✗"])
        self.assertTrue(any("7 days" in text for text in texts))

    def test_a_picture_is_made_smaller_to_fit_and_never_larger(self):
        self._open(self._picture("1.png", 1.0, NEAR, size=(1700, 320)), self._picture("2.png", 5.0, FAR, size=(200, 40)))
        from gui.banner_choice_dialog import PICTURE_WIDTH
        sizes = [label.pixmap().deviceIndependentSize().toSize() for label in self.dialog.findChildren(QLabel)
                 if not label.pixmap().isNull()]
        self.assertEqual([size.width() for size in sizes], [PICTURE_WIDTH, 200])
        self.assertAlmostEqual(sizes[0].height(), PICTURE_WIDTH * 320 / 1700, delta=1)

    def test_names_in_the_pictures_are_warned_of_while_names_are_hidden(self):
        warning = "Hide names does not cover names inside these pictures."
        self._open()
        self.assertNotIn(warning, self._texts())
        self._open(names_hidden=True)
        self.assertIn(warning, self._texts())

    def test_a_picture_that_cannot_be_read(self):
        self._open(self._picture("1.png", 7.5, NEAR, size=None), self._picture("2.png", 18.4, FAR))
        self.assertIn("The picture could not be read", self._texts())
        self.assertFalse(self._button("Use this one", 0).isEnabled())
        self.assertTrue(self._button("Use this one", 1).isEnabled())


if __name__ == "__main__":
    unittest.main()
