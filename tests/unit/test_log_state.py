"""What the status bar and the page before the first fight say of a log the
game is not writing (gui.log_state, issue #635)."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QUrl
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

from engine_events import LogStatus

NOW = datetime(2026, 12, 31, 21, 30, 0)


def _status(ago, ended=False, source="exact", now=NOW):
    return LogStatus(log_path=Path("x.log"), size_bytes=1, latest_entry_time=now - ago,
                     source=source, ended=ended)


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheWords(unittest.TestCase):

    def _bar(self, *args, **kwargs):
        from gui.log_state import bar_text, log_state
        return bar_text(log_state(_status(*args, **kwargs), NOW), NOW)

    def _page(self, *args, **kwargs):
        from gui.log_state import log_state, page_line
        return page_line(log_state(_status(*args, **kwargs), NOW))

    def test_each_state_has_words_of_its_own(self):
        self.assertEqual(self._bar(timedelta(seconds=2)), "Logging · last entry 21:29:58 (2s ago)")
        self.assertEqual(self._bar(timedelta(minutes=12)), "Last entry 21:18:00 (12m ago)")
        self.assertEqual(self._bar(timedelta(minutes=34)),
                         "Nothing new for 34m · last entry 20:56:00")
        self.assertEqual(self._bar(timedelta(minutes=16), ended=True),
                         "Logging is off in the game since 21:14")

    def test_another_day_is_named(self):
        self.assertEqual(self._bar(timedelta(days=13), ended=True),
                         "Logging is off in the game since 18 Dec 2026, 21:30")
        self.assertEqual(self._bar(timedelta(days=13)),
                         "Nothing new for 13d · last entry 18 Dec 2026, 21:30")

    def test_a_time_of_the_file_is_marked(self):
        self.assertEqual(self._bar(timedelta(minutes=16), ended=True, source="approximate"),
                         "Logging is off in the game since ~21:14")
        self.assertIn("last entry ~21:29:58", self._bar(timedelta(seconds=2), source="approximate"))

    def test_the_first_seconds_after_an_end_log_are_not_called_off_nor_live(self):
        from gui.log_state import OFF_SECONDS
        self.assertEqual(self._bar(timedelta(seconds=OFF_SECONDS - 1), ended=True),
                         "Last entry 21:29:51 (9s ago)")
        self.assertEqual(self._bar(timedelta(seconds=OFF_SECONDS), ended=True),
                         "Logging is off in the game since 21:29")

    def test_the_page_says_it_only_when_nothing_is_written(self):
        self.assertEqual(self._page(timedelta(seconds=2)), "")
        self.assertEqual(self._page(timedelta(minutes=29)), "")
        self.assertEqual(self._page(timedelta(minutes=16), ended=True),
                         "Encounter logging is off in the game: the log ends at 31 Dec 2026, 21:14.")
        self.assertEqual(self._page(timedelta(days=13)),
                         "Nothing new in Encounter.log since 18 Dec 2026, 21:30. "
                         "Is logging on in the game?")

    def test_no_log_has_no_state(self):
        from gui.log_state import log_state, page_line
        self.assertIsNone(log_state(None, NOW))
        self.assertIsNone(log_state(LogStatus(), NOW))
        self.assertEqual(page_line(None), "")


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheWindow(unittest.TestCase):

    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        folder = Path(self.tmp.name)
        self.log = folder / "Encounter.log"
        self.log.write_text("", encoding="utf-8")
        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=folder / "config.json")
        config.set("log_path", str(self.log))
        config.set("update.check_enabled", False)
        self.win = MainWindow(config)
        self.win.worker_thread.quit()
        self.win.worker_thread.wait(3000)
        self.addCleanup(self.win.close)

    def _say(self, ago, ended=False):
        self.win._on_log_status(_status(ago, ended, now=datetime.now()))

    MONITORING = "Monitoring Encounter.log. Fight summaries appear here as combat ends."

    def test_a_log_being_written_has_the_page_it_had(self):
        self._say(timedelta(seconds=1))
        self.win._on_monitoring_started(str(self.log))
        self.assertIn(self.MONITORING, self.win._last_placeholder)
        self.assertNotIn("/encounterlog", self.win._last_placeholder)

    def test_a_log_that_ended_says_so_and_how_to_turn_logging_on(self):
        self._say(timedelta(days=12), ended=True)
        self.win._on_monitoring_started(str(self.log))
        page = self.win._last_placeholder
        self.assertIn("Encounter logging is off in the game: the log ends at ", page)
        self.assertNotIn("Monitoring Encounter.log", page)
        self.assertIn("/encounterlog", page)
        self.assertIn("This page changes as soon as the game writes to the log again.", page)
        self.assertNotIn("when the file appears", page)
        self.assertTrue(self.win.freshness_label.text().startswith("Logging is off in the game since "))
        from gui.main_window import state_style
        self.assertEqual(self.win.freshness_label.styleSheet(), state_style("stale", self.win._dark))

    def test_the_page_follows_the_log_both_ways(self):
        self._say(timedelta(seconds=1))
        self.win._on_monitoring_started(str(self.log))
        self._say(timedelta(minutes=1), ended=True)
        self.assertIn("Encounter logging is off", self.win._last_placeholder)
        self._say(timedelta(seconds=0))
        self.assertIn(self.MONITORING, self.win._last_placeholder)
        self._say(timedelta(hours=2))
        self.assertIn("Is logging on in the game?", self.win._last_placeholder)

    def test_the_page_is_not_drawn_again_while_it_says_the_same(self):
        self._say(timedelta(hours=2), ended=True)
        self.win._on_monitoring_started(str(self.log))
        drawn = []
        self.win._show_empty_state = lambda *args, **kwargs: drawn.append(args)
        for _ in range(3):
            self.win._refresh_freshness_label()  # as the clock does every second
        self.assertEqual(drawn, [])

    def test_the_page_back_from_a_review_says_it_too(self):
        self._say(timedelta(hours=2), ended=True)
        self.win._show_empty_state("back")
        page = self.win._last_placeholder
        self.assertIn("Encounter logging is off in the game: the log ends at ", page)
        self.assertNotIn("Back to live monitoring", page)
        self.assertIn("/encounterlog", page)

    def test_a_fight_on_the_pane_stays(self):
        self.win._show_placeholder("a fight")
        self.win._empty_reason = None
        self._say(timedelta(hours=2), ended=True)
        self.assertEqual(self.win._last_placeholder, "a fight")

    def test_the_addresses_are_links_and_settings_opens(self):
        from gui.activity_render import (
            ALWAYS_LOGGING_URL, EASY_STALKING_URL, FIRST_RUN_URL, SETTINGS_HREF,
        )
        self._say(timedelta(days=12), ended=True)
        self.win._on_monitoring_started(str(self.log))
        for href in (ALWAYS_LOGGING_URL, EASY_STALKING_URL, FIRST_RUN_URL, SETTINGS_HREF):
            self.assertIn(f"href='{href}'", self.win._last_placeholder)
            self.assertTrue(self.win.fight_view._tooltips.get(href))
        asked = []
        self.win._open_settings = lambda *args, **kwargs: asked.append(kwargs)
        opened = []
        self.win.fight_view._open_external = opened.append
        self.win.fight_view._on_anchor_clicked(QUrl(SETTINGS_HREF))
        self.win.fight_view._on_anchor_clicked(QUrl(ALWAYS_LOGGING_URL))
        self.assertEqual(asked, [{"open_page": "General"}])
        self.assertEqual([url.toString() for url in opened], [ALWAYS_LOGGING_URL])

    def test_the_places_looked_in_name_nobody_under_hide_names(self):
        self.win._hide_names = True
        self.win._on_waiting_for_log("")
        page = self.win._last_placeholder
        self.assertIn("Looked for in:", page)
        self.assertIn(str(Path("Documents", "Elder Scrolls Online", "live", "Logs")), page)
        self.assertNotIn(str(Path.home()), page)


if __name__ == "__main__":
    unittest.main()
