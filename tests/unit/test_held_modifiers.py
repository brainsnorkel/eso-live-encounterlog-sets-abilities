"""A modifier key one test leaves held is not held in the next (issue
#330): modifiers_let_go of tests/conftest.py, which runs before every test.

Qt keeps the modifiers named by the last key or mouse event for the whole
app, so a test that ends on a Shift+click left Shift held for the tests
after it. The first test here is that fact; were Qt ever to stop keeping
them, it fails and the reset can go."""

import os
from unittest import mock

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QWidget
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

from tests.conftest import modifiers_let_go

pytestmark = pytest.mark.skipif(not HAVE_QT, reason="PySide6 not installed")


@pytest.fixture
def app():
    return QApplication.instance() or QApplication([])


def _held():
    return QGuiApplication.keyboardModifiers()


def _key_click(modifiers):
    QTest.keyClick(QWidget(), Qt.Key_Left, modifiers)


def _mouse_click(modifiers):
    QTest.mouseClick(QWidget(), Qt.LeftButton, modifiers)


CLICKS = [
    pytest.param(_key_click, "ShiftModifier", id="Shift+key"),
    pytest.param(_key_click, "ControlModifier", id="Ctrl+key"),
    pytest.param(_key_click, "AltModifier", id="Alt+key"),
    pytest.param(_key_click, "MetaModifier", id="Meta+key"),
    pytest.param(_mouse_click, "ShiftModifier", id="Shift+click"),
    pytest.param(_mouse_click, "ControlModifier", id="Ctrl+click"),
]


@pytest.mark.parametrize("click, name", CLICKS)
def test_a_click_with_a_modifier_leaves_it_held_until_it_is_let_go(app, click, name):
    modifier = getattr(Qt, name)
    click(modifier)
    assert _held() == modifier
    modifiers_let_go()
    assert _held() == Qt.NoModifier


def test_two_modifiers_held_are_both_let_go(app):
    # A press with no release: a click's releases let go of all but one
    QTest.keyPress(QWidget(), Qt.Key_Left, Qt.ControlModifier | Qt.ShiftModifier)
    assert _held() == Qt.ControlModifier | Qt.ShiftModifier
    modifiers_let_go()
    assert _held() == Qt.NoModifier


def test_letting_go_leaves_no_widget_behind(app):
    before = len(app.allWidgets())
    _key_click(Qt.ShiftModifier)
    modifiers_let_go()
    assert len(app.allWidgets()) == before


def test_with_none_held_no_key_is_sent(app):
    """What every test that held none pays is one question to Qt."""
    assert _held() == Qt.NoModifier
    with mock.patch.object(QTest, "keyRelease") as release:
        modifiers_let_go()
    release.assert_not_called()


class TestAfterWhatRanBeforeLeftShiftHeld:
    """The class's set-up stands for whatever ran before a test: it runs
    first in any order of the suite, alone or on a parallel worker, and
    only the conftest comes between it and the test."""

    @classmethod
    def setup_class(cls):
        QApplication.instance() or QApplication([])
        _key_click(Qt.ShiftModifier)
        cls.held_after_the_set_up = _held()

    def test_the_test_begins_with_none_held(self):
        assert self.held_after_the_set_up == Qt.ShiftModifier
        assert _held() == Qt.NoModifier
