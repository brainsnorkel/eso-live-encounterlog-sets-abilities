#!/usr/bin/env python3
"""Text that comes from outside the app is shown as it is written, in every
window (gui.plain_text): a name that holds markup is drawn letter for
letter in the status bar, the DPS tab, the player window, the Events and
Positions tables, the strip's hover and the fight list's; the release notes
and Settings' addon line read no markup either; and a page asks for no
picture that is not the app's own.

The names here are given to the windows after the parser, or with the
parser's own guard (eso_log_structures.plain_line) switched off: each
window holds without it."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None
# Markup a name could hold: a picture to fetch and a tag to draw
MARK = "<img src='no-such-picture.png'><u>u</u>"
NAMES = ("@me", "@friend", "Nameless One", "My Char", "Friend Char", "Sharpfang",
         "Moonlit Cove", "@passerby", "Slap", "Tremor", "Radiating Regeneration")
IN_MARK = "no-such-picture"  # a text that holds it holds a name


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


def shown(text, fmt=None) -> str:
    """What Qt draws for *text* given to a label of text format *fmt*, or
    to a hover (None: decided from the text, as a label's default is)."""
    from PySide6 import QtGui
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextDocument
    if fmt is None:
        fmt = Qt.AutoText
    if fmt == Qt.PlainText or (fmt == Qt.AutoText and not QtGui.Qt.mightBeRichText(text)):
        return text
    document = QTextDocument()
    document.setHtml(text)
    return document.toPlainText()


def on_label(label) -> str:
    return shown(label.text(), label.textFormat())


def marked(value):
    """*value* with MARK after every name of NAMES it holds, as a table's
    key too."""
    if isinstance(value, str):
        return value + MARK if value in NAMES else value
    if isinstance(value, dict):
        return {marked(key): marked(item) for key, item in value.items()}
    if isinstance(value, list):
        return [marked(item) for item in value]
    return value


def marked_entry():
    """test_hide_names_gui's fight, every name in it holding MARK."""
    from tests.unit.test_hide_names_gui import _entry
    entry = _entry()
    series = [[2.0, 1000], [3.0, 1000], [4.0, 1000]]
    window = {"first_ms": 12000, "last_ms": 14000, "span_ms": 2000, "first_s": 2.0, "last_s": 4.0}
    for p in entry.players:
        p["damage"] = {"total": 3000, "boss": 0, "window": window, "boss_window": window,
                       "abilities": [], "boss_abilities": [], "targets": [],
                       "series": series, "boss_series": []}
    entry.damage_series = {"all": series, "boss": [], "window": window, "boss_window": window}
    for field in ("boss_name", "zone_name", "players", "death_recaps", "tracked"):
        setattr(entry, field, marked(getattr(entry, field)))
    return entry


def unguarded():
    """The parser's own guard switched off, so that a window is tested on
    what it does with a name that holds markup."""
    import eso_log_parser
    import eso_log_structures
    import fight_reread
    patches = [mock.patch.object(module, "plain_line", lambda line: line)
               for module in (eso_log_parser, eso_log_structures, fight_reread)]

    class Off:
        def __enter__(self):
            for patch in patches:
                patch.start()

        def __exit__(self, *exc):
            for patch in reversed(patches):
                patch.stop()
    return Off()


def red_picture(folder: Path) -> Path:
    from PySide6.QtGui import QColor, QImage
    path = folder / "red.png"
    image = QImage(40, 40, QImage.Format_RGB32)
    image.fill(QColor(255, 0, 0))
    assert image.save(str(path))
    return path


def red_sheet(folder: Path) -> Path:
    path = folder / "sheet.css"
    path.write_text("p { color: #ff0000; background-color: #ff0000 }", encoding="utf-8")
    return path


def address(path: Path) -> str:
    """*path* as a file address, a space in it written %20."""
    from PySide6.QtCore import QUrl
    return QUrl.fromLocalFile(str(path)).toString(QUrl.FullyEncoded)


def red_pixels(widget) -> int:
    for _ in range(5):
        _app.processEvents()
    return red_in(widget.grab().toImage())


def red_in(image) -> int:
    from PySide6.QtGui import QColor
    count = 0
    for y in range(0, image.height(), 2):
        for x in range(0, image.width(), 2):
            color = QColor(image.pixel(x, y))
            if color.red() > 200 and color.green() < 60 and color.blue() < 60:
                count += 1
    return count


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class OutsideTextCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.addCleanup(self.tmp.cleanup)

    def _window(self):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=self.root / "config.json")
        config.set("log_path", str(self.root / "Encounter.log"))
        config.set("update.check_enabled", False)
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        self.addCleanup(win.close)
        return win

    def _window_on_the_fight(self):
        win = self._window()
        win._on_fight_completed(marked_entry())
        win.history_list.select_fight(0)
        return win

    def assertLetterForLetter(self, text, name="Sharpfang"):
        self.assertIn(name + MARK, text)


class TestPlainTip(OutsideTextCase):

    def test_text_qt_would_read_as_text_is_left_as_it_is(self):
        from gui.plain_text import plain_tip
        for text in ("", "Click to open", "two\nlines", "A & B", "1 < 2 but no tag"):
            self.assertIs(plain_tip(text), text)

    def test_text_qt_would_read_as_markup_is_drawn_letter_for_letter(self):
        from PySide6 import QtGui

        from gui.plain_text import plain_tip
        for text in ("Boss" + MARK, "<b>bold</b>", "a  b &lt; c\n  two  lines <u>u</u> & more",
                     "<qt>x", "x<br>y"):
            self.assertTrue(QtGui.Qt.mightBeRichText(text), text)
            self.assertEqual(shown(plain_tip(text)), text)


    def test_a_long_text_drawn_letter_for_letter_still_wraps(self):
        """As a plain hover does: one line 5,000 pixels wide is no hover."""
        from PySide6.QtGui import QTextDocument

        from gui.plain_text import plain_tip
        text = "<u>u</u> " + "a word and another " * 30
        document = QTextDocument()
        document.setHtml(plain_tip(text))
        document.setTextWidth(400)
        document.size()  # lays it out
        self.assertGreater(document.firstBlock().layout().lineCount(), 3)
        self.assertEqual(document.toPlainText(), text)


class TestTheMainWindow(OutsideTextCase):

    def test_the_zone_in_the_status_bar(self):
        win = self._window()
        win._on_zone_changed("Moonlit Cove" + MARK, "VETERAN")
        self.assertLetterForLetter(on_label(win.zone_label), "Moonlit Cove")

    def test_a_warning_and_the_data_line_in_the_status_bar(self):
        from PySide6.QtCore import Qt
        win = self._window()
        for label in (win.warning_label, win.data_label, win.freshness_label):
            self.assertEqual(label.textFormat(), Qt.PlainText)

    def test_the_status_bars_hovers(self):
        win = self._window()
        win._warnings["split"] = "Cannot write the split of Moonlit Cove" + MARK
        win._refresh_warning_label()
        self.assertLetterForLetter(shown(win.warning_label.toolTip()), "Moonlit Cove")
        with mock.patch("gui.main_window.status_tooltip",
                        return_value="Icons missing: Slap" + MARK), \
                mock.patch("gui.main_window.status_text", return_value="Game data is older"):
            win._refresh_data_label()
        self.assertLetterForLetter(shown(win.data_label.toolTip()), "Slap")

    def test_the_dps_tabs_header(self):
        win = self._window_on_the_fight()
        win.graph_action.trigger()
        header = on_label(win.dps_panel.header)
        self.assertLetterForLetter(header)
        self.assertLetterForLetter(header, "Moonlit Cove")

    def test_the_dps_graphs_hover(self):
        win = self._window_on_the_fight()
        win.graph_action.trigger()
        hover = win.dps_panel.graph.tooltip_html(3)
        self.assertLetterForLetter(shown(hover), "@friend")
        self.assertIn("<b>", hover)  # the hover's own markup is still markup

    def test_the_dps_legends_hover(self):
        win = self._window_on_the_fight()
        win.graph_action.trigger()
        legend = win.dps_panel.legend
        tips = [shown(legend.item(row).toolTip()) for row in range(legend.count())]
        self.assertTrue(any("@friend" + MARK in tip for tip in tips), tips)
        self.assertTrue(all(MARK in tip for tip in tips[1:]), tips)

    def test_the_line_for_a_player_who_did_not_die(self):
        from PySide6.QtCore import QUrl

        from gui.player_window import DEATHS_TAB, TAB_KEYS
        win = self._window_on_the_fight()
        win.fight_view.anchorClicked.emit(QUrl("esolog:build/2"))
        window = win._player_window
        window.tabs.setCurrentIndex(TAB_KEYS.index(DEATHS_TAB))
        _app.processEvents()
        text = window.view(DEATHS_TAB).toPlainText()
        self.assertIn("did not die", text)
        self.assertLetterForLetter(text, "@friend")

    def test_the_strips_hover(self):
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QToolTip
        win = self._window_on_the_fight()
        strip = win.timeline_strip
        strip.show()
        row = strip._row_rect(0)
        pos = QPoint(int(strip._x_for_ms(15_000)), int(row.center().y()))
        self.assertTrue(strip.event(QHelpEvent(QEvent.ToolTip, pos, strip.mapToGlobal(pos))))
        tip = QToolTip.text()
        self.assertIn(f"@friend{MARK} → @me{MARK}", shown(tip))
        self.assertIn("<b>Major Force</b>", tip)  # the hover's own markup is still markup

    def test_the_fight_lists_hover(self):
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        win = self._window_on_the_fight()
        win.resize(1200, 700)
        win.show()
        _app.processEvents()
        lst = win.history_list
        texts = set()
        for y in range(2, lst.viewport().height(), 5):
            for x in range(2, lst.viewport().width(), 9):
                pos = QPoint(x, y)
                lst.viewportEvent(QHelpEvent(QEvent.ToolTip, pos, lst.viewport().mapToGlobal(pos)))
                if lst.current_tooltip:
                    texts.add(lst.current_tooltip)
        named = [text for text in texts if IN_MARK in text]
        self.assertTrue(named, texts)
        for text in named:
            self.assertIn(MARK, shown(text), text)


    def test_the_fight_lists_hover_over_a_run_and_a_result(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtGui import QHelpEvent

        from tests.unit import test_instance_tab_gui as instance
        global NAMES
        entries = instance._session()
        kept, NAMES = NAMES, ("Lord Falgravn", "Kyne's Aegis")
        try:
            for entry in entries:
                for field in ("boss_name", "zone_name", "pull", "trial_result"):
                    setattr(entry, field, marked(getattr(entry, field, None)))
        finally:
            NAMES = kept
        win = self._window()
        for entry in entries:
            win._on_fight_completed(entry)
        win.resize(1200, 700)
        win.show()
        _app.processEvents()
        lst = win.history_list
        for row in (instance.RUN, instance.RESULT_ROW):
            pos = lst.visualItemRect(lst.item(row)).center()
            lst.viewportEvent(QHelpEvent(QEvent.ToolTip, pos, lst.viewport().mapToGlobal(pos)))
            text = lst.current_tooltip
            self.assertIn(IN_MARK, text, row)
            self.assertIn(MARK, shown(text), row)


class TestAWalkOfTheWindows(OutsideTextCase):
    """Every label, hover and page that the main window, the player
    window, Settings and the release notes hold after each step of a walk
    through them, and what a pointer resting on a grid of points over them
    is told: a place added later to one of them that shows a name is met
    here without a test of its own. The Positions window is not opened
    here: its table and markers have their tests above."""

    def setUp(self):
        from PySide6.QtWidgets import QToolTip
        super().setUp()
        self.seen = 0
        self.pointed = 0
        self.read_as_markup = []
        self.told = []  # the hovers asked for on the spot, in place of being shown
        patch = mock.patch.object(
            QToolTip, "showText",
            staticmethod(lambda _pos, text, *_rest: self.told.append(text)))
        patch.start()
        self.addCleanup(patch.stop)

    def _note(self, text, where, fmt=None):
        if not isinstance(text, str) or IN_MARK not in text:
            return
        self.seen += 1
        if MARK not in shown(text, fmt):
            self.read_as_markup.append((self.step, where))

    def _take(self, where):
        while self.told:
            self._note(self.told.pop(), where)

    def _point(self, step):
        """A pointer resting at each point of a grid over every widget of
        the app's own that is shown, and moved along the DPS graph, which
        answers a move."""
        from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
        from PySide6.QtGui import QHelpEvent, QMouseEvent
        from PySide6.QtWidgets import QAbstractScrollArea, QTextEdit
        self.step = step + ", pointed at"
        for widget in _app.allWidgets():
            if not widget.isVisible() or not type(widget).__module__.startswith("gui."):
                continue
            if isinstance(widget, QTextEdit):
                continue  # a page's link hovers are read where they are kept (_scan)
            where = f"{type(widget.window()).__name__}/{type(widget).__name__} pointer"
            targets = [widget]
            if isinstance(widget, QAbstractScrollArea):
                targets.append(widget.viewport())
            for target in targets:
                for y in range(3, min(target.height(), 1200), 9):
                    for x in range(4, min(target.width(), 1600), 24):
                        point = QPoint(x, y)
                        _app.sendEvent(target, QHelpEvent(QEvent.ToolTip, point,
                                                          target.mapToGlobal(point)))
                        self.pointed += 1
                        self._take(where)
            if hasattr(widget, "tooltip_html"):
                for x in range(2, widget.width(), 12):
                    point = QPointF(x, widget.height() / 2)
                    _app.sendEvent(widget, QMouseEvent(
                        QEvent.MouseMove, point, QPointF(widget.mapToGlobal(point.toPoint())),
                        Qt.NoButton, Qt.NoButton, Qt.NoModifier))
                    self.pointed += 1
                    self._take(where)

    def _scan(self, step):
        from PySide6.QtCore import QModelIndex, Qt
        from PySide6.QtWidgets import QAbstractItemView, QLabel, QTextEdit
        self.step = step
        for _ in range(3):
            _app.processEvents()
        self._take("shown at the step")
        for widget in _app.allWidgets():
            where = f"{type(widget.window()).__name__}/{type(widget).__name__}"
            self._note(widget.toolTip(), where + " hover")
            if isinstance(widget, QLabel):
                self._note(widget.text(), where, widget.textFormat())
            if isinstance(widget, QTextEdit):
                document = widget.document()
                block = document.begin()
                while block.isValid():
                    it = block.begin()
                    while not it.atEnd():
                        fmt = it.fragment().charFormat()
                        if fmt.isImageFormat() and IN_MARK in fmt.toImageFormat().name():
                            self.read_as_markup.append((step, where + " picture"))
                        it += 1
                    block = block.next()
                self.seen += document.toPlainText().count(MARK)
                for tip in (getattr(widget, "_tooltips", None) or {}).values():
                    self._note(tip, where + " link hover")
            if isinstance(widget, QAbstractItemView) and widget.model() is not None:
                model = widget.model()
                try:
                    columns = model.columnCount(QModelIndex())
                except TypeError:  # a list's model keeps its one column private
                    columns = 1
                for row in range(min(model.rowCount(QModelIndex()), 200)):
                    for column in range(min(columns, 12)):
                        self._note(model.index(row, column, QModelIndex()).data(Qt.ToolTipRole),
                                   where + " cell hover")

    def test_no_label_hover_or_page_reads_a_name_as_markup(self):
        from PySide6.QtCore import QUrl
        win = self._window()
        entry = marked_entry()
        win.resize(1300, 800)
        win.show()
        win._on_zone_changed("Moonlit Cove" + MARK, "VETERAN")
        win._on_fight_completed(entry)
        win.history_list.select_fight(0)
        self._scan("the fight")
        self._point("the fight")
        for tab in range(win.fight_tabs.count()):
            win.fight_tabs.setCurrentIndex(tab)
            self._scan(f"fight tab {tab}")
        win.graph_action.trigger()
        self._scan("the dps tab")
        self._point("the dps tab")
        for link in ("esolog:build/1", "esolog:build/2", "esolog:build/3", "esolog:deaths/1",
                     "esolog:deaths/77"):
            win.fight_view.anchorClicked.emit(QUrl(link))
            window = win._player_window
            self.addCleanup(window.close)
            for tab in range(window.tabs.count()):
                window.tabs.setCurrentIndex(tab)
                self._scan(f"{link} tab {tab}")
        for hide in (True, False):
            win.hide_names_action.setChecked(hide)
            self._scan(f"names hidden: {hide}")
        win._on_review_loaded(f"x.zip › a{MARK}.log", [entry])
        self._scan("a review")
        win._exit_review()
        self._scan("the review left")
        self._settings(win)
        self._release_notes(win)
        self.assertEqual(sorted(set(self.read_as_markup)), [])
        self.assertGreater(self.seen, 1000)  # 2,726 when this was written
        self.assertGreater(self.pointed, 10000)  # 27,764 points

    def _settings(self, win):
        from gui.settings_dialog import SettingsDialog
        addons = self.root / "AddOns"
        folder = addons / "LibCustomIcons"
        folder.mkdir(parents=True)
        (folder / "LibCustomIcons.txt").write_text(
            f"## Title: LibCustomIcons\n## Version: 1{MARK}\nt.lua\n", encoding="utf-8")
        (folder / "t.lua").write_text('s["@a"] = "LibCustomIcons/x.dds"\n', encoding="utf-8")
        win.config.set("addons.dir", str(addons))
        dialog = SettingsDialog(win.config, win)
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(dialog.close)
        dialog.show()
        before = self.seen
        self._scan("settings")
        self.assertGreater(self.seen, before)
        dialog.close()

    def _release_notes(self, win):
        from gui.update_popup import UpdateNotesPopup
        from update_check import UpdateInfo
        win._on_update_available(UpdateInfo(
            version="999.0.0", tag="v999.0.0", installer_url="",
            installer_name="esolog-tail-windows-setup-999.0.0.exe",
            notes=f"## What's Changed\n* a change{MARK} by someone\n",
            page_url="https://example.org/", published="2026-12-14T00:00:00Z"))
        win._show_update_notes()
        popups = [w for w in _app.topLevelWidgets() if isinstance(w, UpdateNotesPopup)]
        self.assertTrue(popups)
        before = self.seen
        self._scan("the release notes")
        self.assertGreater(self.seen, before)
        for popup in popups:
            popup.close()


class TestTheEventsTable(OutsideTextCase):

    def test_a_cells_hover(self):
        from PySide6.QtCore import Qt

        from gui.events_tab import EventsPage
        from gui.name_mask import NameMask
        from tests.unit import test_fight_events as events
        lines = [line.replace('"Lokkestiiz"', f'"Lokkestiiz{MARK}"')
                     .replace('"@second"', f'"@second{MARK}"')
                     .replace('"Storm Fury"', f'"Storm Fury{MARK}"')
                 for line in events.BASE + events.FIGHT]
        for name in ("Lokkestiiz", "@second", "Storm Fury"):
            self.assertTrue(any(name + MARK in line for line in lines), name)
        with unguarded(), mock.patch.object(events, "BASE", []):
            entry = events._run(lines).fight_history.fights[0]
        page = EventsPage()
        self.addCleanup(page.deleteLater)
        self.addCleanup(page.close)
        page.resize(900, 500)
        page.show()
        page.show_fight(entry, NameMask.for_entry(entry, False))
        _app.processEvents()
        model = page.table.model()
        tips = [model.index(row, column).data(Qt.ToolTipRole)
                for row in range(model.rowCount()) for column in range(model.columnCount())]
        named = [tip for tip in tips if isinstance(tip, str) and IN_MARK in tip]
        for name in ("Lokkestiiz", "@second", "Storm Fury"):
            self.assertTrue(any(name in tip for tip in named), (name, tips))
        for tip in named:
            self.assertIn(MARK, shown(tip), tip)


class TestThePositionsWindow(OutsideTextCase):

    def _positions(self):
        from fight_reread import RereadEvent
        from gui.name_mask import NameMask
        from gui.positions_window import PositionsWindow
        from tests.unit.test_positions_window_gui import (
            DEATH,
            DPS,
            session,
            split_and_states,
        )
        lines = [line.replace('"Test Boss"', f'"Test Boss{MARK}"')
                     .replace('"@dps"', f'"@dps{MARK}"') for line in session()]
        with unguarded():
            _log, _path, fights, states = split_and_states(self.root, lines)
        entry = fights[0]
        window = PositionsWindow(None)
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        window.open(entry, DEATH, DPS, dark=False, names=NameMask.for_entry(entry, False))
        window.reread_done(RereadEvent("loaded", entry.locator, states))
        return window

    def test_a_markers_hover(self):
        window = self._positions()
        tips = [window.canvas.tooltip_text(unit) for unit in window.scene().units]
        for name in ("Test Boss", "@dps"):
            named = [tip for tip in tips if name in tip]
            self.assertTrue(named, tips)
            for tip in named:
                self.assertIn(name + MARK, shown(tip), tip)

    def test_the_tables_hovers(self):
        from PySide6.QtCore import Qt
        model = self._positions().model
        tips = [model.index(row, column).data(Qt.ToolTipRole)
                for row in range(model.rowCount()) for column in range(model.columnCount())]
        named = [tip for tip in tips if isinstance(tip, str) and IN_MARK in tip]
        self.assertTrue(any("Test Boss" in tip for tip in named), tips)
        self.assertTrue(any("@dps" in tip for tip in named), tips)
        for tip in named:
            self.assertIn(MARK, shown(tip), tip)

    def test_the_small_maps_hover(self):
        from gui.positions_map import Place, SmallMap
        small = SmallMap()
        self.addCleanup(small.deleteLater)
        small.set_place(Place(walls=(), box=(0.0, 1.0, 0.0, 1.0)), "Arena" + MARK)
        self.assertIn("Arena" + MARK, shown(small.toolTip()), small.toolTip())


class TestSettingsAddonLine(OutsideTextCase):

    def test_the_addons_version_is_drawn_letter_for_letter(self):
        from gui.settings_dialog import SettingsDialog
        addons = self.root / "AddOns"
        folder = addons / "LibCustomIcons"
        folder.mkdir(parents=True)
        (folder / "LibCustomIcons.txt").write_text(
            f"## Title: LibCustomIcons\n## Version: 1{MARK}\nt.lua\n", encoding="utf-8")
        (folder / "t.lua").write_text('s["@a"] = "LibCustomIcons/x.dds"\n', encoding="utf-8")
        win = self._window()
        win.config.set("addons.dir", str(addons))
        dialog = SettingsDialog(win.config, win)
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(dialog.close)
        dialog.addons_dir.edit.setText(str(addons))
        dialog._look_for_addon()
        self.assertIn("1" + MARK, dialog.addons_status.text())
        self.assertIn("1" + MARK, on_label(dialog.addons_status))


class TestTheReleaseNotes(OutsideTextCase):

    def _popup(self, notes, page_url="https://github.com/x/y/releases/tag/v9.9.9"):
        from PySide6.QtCore import Qt

        from gui.update_popup import UpdateNotesPopup
        from update_check import UpdateInfo
        info = UpdateInfo(version="9.9.9", tag="v9.9.9", installer_url="",
                          installer_name="esolog-tail-windows-setup-9.9.9.exe", notes=notes,
                          page_url=page_url, published="2026-12-14T00:00:00Z")
        popup = UpdateNotesPopup(info, "9.9.8", False)
        popup.setAttribute(Qt.WA_DeleteOnClose, False)  # the test closes it
        self.addCleanup(popup.deleteLater)
        self.addCleanup(popup.close)
        return popup

    def _formats(self, document):
        """The format of each run of text of *document*."""
        found = []
        block = document.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                found.append(it.fragment().charFormat())
                it += 1
            block = block.next()
        return found

    def _hrefs(self, document):
        return [fmt.anchorHref() for fmt in self._formats(document) if fmt.isAnchor()]

    def test_a_picture_in_the_notes_is_not_drawn(self):
        picture = red_picture(self.root)
        for notes in (f"## What's Changed\n\na picture ![x]({address(picture)}) here\n",
                      f"## What's Changed\n\na picture ![x](<{picture.as_posix()}>) here\n",
                      f"## What's Changed\n\n![x][far]\n\n[far]: {address(picture)}\n"):
            popup = self._popup(notes)
            popup.show()
            self.assertEqual(red_pixels(popup.notes), 0, notes)
            self.assertIn("What's Changed", popup.notes.toPlainText())
            # Not there to be looked for, which a scaled screen does before
            # it asks (gui.plain_text)
            self.assertFalse(any(fmt.isImageFormat()
                                 for fmt in self._formats(popup.notes.document())), notes)
            popup.close()

    def test_the_notes_document_reads_nothing_it_is_asked_for(self):
        """Whatever the notes come to hold: the document answers every
        address itself, with a blank."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QImage, QTextDocument

        from gui.plain_text import notes_document
        picture, sheet = red_picture(self.root), red_sheet(self.root)
        document = notes_document("## What's Changed\n")
        served = document.resource(QTextDocument.ImageResource, QUrl(address(picture)))
        self.assertIsInstance(served, QImage)
        self.assertEqual((served.width(), served.height()), (1, 1))
        self.assertEqual(document.resource(QTextDocument.StyleSheetResource,
                                           QUrl(address(sheet))), "")

    def test_markup_in_the_notes_is_drawn_letter_for_letter(self):
        popup = self._popup(f"## What's Changed\n\n* a change{MARK} by someone\n")
        self.assertIn("a change" + MARK, popup.notes.toPlainText())

    def test_the_notes_keep_their_headings_lists_and_web_links(self):
        popup = self._popup("## What's Changed\n\n* **bold** change in "
                            "[the request](https://github.com/x/y/pull/1)\n"
                            "* a file [get it](file:///C:/Windows/x.exe)\n"
                            "* a share [here](//host/share/x)\n")
        text = popup.notes.toPlainText()
        self.assertIn("bold change in the request", text)
        self.assertIn("get it", text)
        self.assertNotIn("**", text)
        self.assertEqual(self._hrefs(popup.notes.document()), ["https://github.com/x/y/pull/1"])

    def test_a_links_title_is_a_hover_drawn_letter_for_letter(self):
        popup = self._popup("## What's Changed\n\n* a change in "
                            f'[the request](https://github.com/x/y/pull/1 "{MARK}")\n'
                            f'* a picture ![words](https://example.org/x.png "{MARK}")\n')
        tips = [fmt.toolTip() for fmt in self._formats(popup.notes.document())]
        named = [tip for tip in tips if IN_MARK in tip]
        self.assertTrue(named, tips)
        for tip in named:
            self.assertEqual(shown(tip), MARK)
        self.assertIn("a picture words", popup.notes.toPlainText())

    def test_a_comment_in_the_notes_is_not_drawn(self):
        """GitHub heads the notes it generates from a .github/release.yml
        with one."""
        popup = self._popup(
            "<!-- Release notes generated using configuration in .github/release.yml "
            "at main -->\n\n## What's Changed\n* a change <!-- two\nlines --> by someone\n")
        text = popup.notes.toPlainText()
        self.assertNotIn("Release notes generated", text)
        self.assertNotIn("lines", text)
        self.assertTrue(text.startswith("What's Changed"), text)
        self.assertIn("a change", text)

    def test_no_file_is_read_for_markup_in_the_notes(self):
        picture, sheet = red_picture(self.root), red_sheet(self.root)
        for notes in (f"<style>@import url('{address(sheet)}');</style><p>a paragraph</p>\n",
                      (f"<table><tr><td style=\"background-image:url('{address(picture)}')\" "
                       "width=80 height=80>cell</td></tr></table>\n")):
            popup = self._popup(notes)
            popup.show()
            self.assertEqual(red_pixels(popup.notes), 0, notes)
            popup.close()

    def test_the_links_row_opens_a_web_address_only(self):
        from gui import update_popup
        popup = self._popup("notes", page_url="file:///C:/Windows/x.exe")
        with mock.patch.object(update_popup.QDesktopServices, "openUrl") as opened:
            popup._on_link("file:///C:/Windows/x.exe")
            popup._on_link("//host/share/x")
            opened.assert_not_called()
            popup._on_link("https://github.com/x/y/releases/tag/v9.9.9")
            opened.assert_called_once()

    def test_an_address_in_the_links_row_cannot_close_its_quote(self):
        popup = self._popup("notes", page_url="https://example.org/'><u>u</u><a href='x")
        self.assertNotIn("<u>u</u>", popup.links.text())
        self.assertNotIn("u<", shown(popup.links.text(), popup.links.textFormat()))


class TestAPagesPictures(OutsideTextCase):
    """A page of the app's (gui.fight_view) draws the app's own pictures
    and reads no other."""

    def _view(self, html):
        from gui.fight_view import FightView
        view = FightView()
        self.addCleanup(view.deleteLater)
        self.addCleanup(view.close)
        view.resize(400, 300)
        view.setHtml(html)
        view.show()
        return view

    def test_a_picture_outside_the_app_is_not_read(self):
        picture = red_picture(self.root)
        for src in (address(picture), picture.as_posix(), str(picture)):
            view = self._view(f"<p>before <img src='{src}'> after</p>")
            self.assertEqual(red_pixels(view), 0, src)
            self.assertIn("before", view.toPlainText())

    def test_nor_is_a_background_or_a_style_sheet(self):
        picture, sheet = red_picture(self.root), red_sheet(self.root)
        for html in (
                (f"<html><head><link rel='stylesheet' type='text/css' href='{address(sheet)}'>"
                 "</head><body><p>a paragraph of the page</p></body></html>"),
                (f"<html><head><style>@import url('{address(sheet)}');</style></head>"
                 "<body><p>a paragraph of the page</p></body></html>"),
                f"<body background='{address(picture)}'><p>a paragraph</p></body>",
                (f"<table><tr><td style=\"background-image:url('{address(picture)}')\" "
                 "width=80 height=80>cell</td></tr></table>")):
            self.assertEqual(red_pixels(self._view(html)), 0, html)

    def test_nor_by_the_picture_of_a_page(self):
        """Copy as picture (gui.page_picture) lays the page out anew, in a
        document whose pictures the view is asked for."""
        from gui.name_mask import NO_MASK
        from gui.page_picture import build_picture
        from tests.unit.test_build_window_gui import _entry as build_entry
        picture = red_picture(self.root)
        view = self._view("<p>a page</p>")
        for src in (address(picture), picture.as_posix(), str(picture)):
            with mock.patch("gui.page_picture.render_build_html",
                            return_value=f"<p>before <img src='{src}'> after</p>"):
                drawn = build_picture(view, build_entry(), "1", False, NO_MASK)
            self.assertGreater(drawn.width(), 0)
            self.assertEqual(red_in(drawn), 0, src)

    def test_the_apps_own_pictures_are_still_served(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QImage, QTextDocument
        view = self._view("<p>a page</p>")
        served = view.loadResource(QTextDocument.ImageResource,
                                   QUrl("mask:abcdef?color=202124&pt=9.00&b=1"))
        self.assertIsInstance(served, QImage)
        self.assertGreater(served.width(), 10)

    def test_an_address_of_the_apps_that_finds_nothing_is_answered_with_a_blank(self):
        """Left to Qt, 'icon:zz' is a file's name too."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QImage, QTextDocument
        view = self._view("<p>a page</p>")
        for address in ("icon:no-such-stem", "mask:zzz", "picon:999999", "capbar:x/1",
                        "glyph:nope"):
            served = view.loadResource(QTextDocument.ImageResource, QUrl(address))
            self.assertIsInstance(served, QImage, address)
            self.assertEqual((served.width(), served.height()), (1, 1), address)

    def test_an_icon_is_a_picture_of_the_icons_folder_only(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QTextDocument

        from gui.fight_view import FightView
        from gui.icon_cache import IconCache
        icons = self.root / "icons"
        icons.mkdir()
        red_picture(icons)
        outside = red_picture(self.root).with_suffix("")
        self.assertIsNotNone(IconCache(icons).image("red"))
        for stem in (str(outside), outside.as_posix(), "../red", "..\\red", "icons/../../red",
                     f"//127.0.0.1/{outside.as_posix().replace(':', '$')}"):
            self.assertIsNone(IconCache(icons).image(stem), stem)
            view = FightView(icons=IconCache(icons))
            self.addCleanup(view.deleteLater)
            served = view.loadResource(QTextDocument.ImageResource, QUrl(f"icon:{stem}"))
            self.assertEqual((served.width(), served.height()), (1, 1), stem)

    def test_what_is_refused_is_answered_with_a_blank(self):
        """Not with nothing: Qt reads the file itself when the view
        answers nothing (gui.plain_text)."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QImage, QTextDocument
        view = self._view("<p>a page</p>")
        for address in ("file:///C:/no-such-folder/x.png", "//host/share/x.png",
                        "C:/no-such-folder/x.png", "x.png", "http://example.org/x.png",
                        "qrc:/x.png", "data:image/png;base64,AAAA"):
            served = view.loadResource(QTextDocument.ImageResource, QUrl(address))
            self.assertIsInstance(served, QImage, address)
            self.assertFalse(served.isNull(), address)
            self.assertEqual((served.width(), served.height()), (1, 1), address)
            self.assertEqual(served.pixelColor(0, 0).alpha(), 0, address)
            sheet = view.loadResource(QTextDocument.StyleSheetResource, QUrl(address))
            self.assertEqual(sheet, "", address)


SCALED = """
import json, sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QUrl
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
app = QApplication([])
from gui.fight_view import FightView

asked = []


class Watched(FightView):
    def loadResource(self, resource_type, name):
        asked.append(name.fileName())
        return super().loadResource(resource_type, name)


view = Watched()
view.resize(300, 200)
view.setHtml("<p>before <img src='%s'> after</p>" % sys.argv[2])
view.show()
for _ in range(5):
    app.processEvents()
image = view.grab().toImage()
red = 0
for y in range(0, image.height(), 2):
    for x in range(0, image.width(), 2):
        color = QColor(image.pixel(x, y))
        red += color.red() > 200 and color.green() < 60 and color.blue() < 60
print(json.dumps({"ratio": view.devicePixelRatioF(), "asked": asked, "red": red}))
"""


class TestAScaledScreen(OutsideTextCase):

    def test_qt_looks_beside_the_address_first_and_the_page_still_reads_nothing(self):
        """On a screen scaled to 200% Qt looks on disk for a picture named
        ...@2x beside the address before it asks the view: here only that
        one exists, and the view is asked for it by name. The view cannot
        stop that look (gui.plain_text), but it reads nothing: no pixel of
        the picture is drawn. A process has one scale, so this one runs in
        a process of its own."""
        import json
        import subprocess
        picture = red_picture(self.root)
        picture.rename(self.root / "only@2x.png")
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="2")
        run = subprocess.run(
            [sys.executable, "-c", SCALED, str(Path(__file__).resolve().parents[2] / "src"),
             address(self.root / "only.png")],
            env=env, capture_output=True, text=True, timeout=120, check=False)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        said = json.loads(run.stdout.strip().splitlines()[-1])
        if said["ratio"] != 2.0:
            self.skipTest(f"this platform's offscreen screen is not scaled: {said['ratio']}")
        self.assertIn("only@2x.png", said["asked"])
        self.assertEqual(said["red"], 0)


if __name__ == "__main__":
    unittest.main()
