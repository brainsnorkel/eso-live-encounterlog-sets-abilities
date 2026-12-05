#!/usr/bin/env python3
"""The two forms of a copy that names players (session_recap), offscreen:
the mask that writes a handle as inline code, Copy fight and the recap
made with it, and the toolbar buttons with their arrows and the status
bar's line. The Instance page's two links are in test_instance_tab_gui
and test_instance_render."""

import os
import re
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit.test_gui import HAVE_QT
from tests.unit.test_instance_tab_gui import InstanceTabTestCase, _session
from tests.unit.test_pull_outcome_gui import _entry, _pull, _recap

BLOCK = "▒"
# An @ that is not the first character of inline code: a handle Discord
# would still read
BARE_HANDLE = re.compile(r"(?<!`)@")
# Inline code as simple-markdown reads it, the parser Discord's client is
# built on: a run of backticks, the code, the same run again
DISCORD_CODE = re.compile(r"(`+)\s*([\s\S]*?[^`])\s*\1(?!`)")
# A code block, which Discord looks for before inline code: three
# backticks open one wherever they stand
DISCORD_BLOCK = "```"


def _progression():
    """Lord Falgravn wiped on twice and killed: on the first wipe @other
    died to another player, and was dead 40 s."""
    first = _entry("Lord Falgravn", _pull("wipe", 84.0, start_s=200.0, end_s=300.0),
                   recaps=[_recap("2", "@other", 30_000, ability="Snipe", killer="@ganker")],
                   time_dead={"2": 40_000})
    second = _entry("Lord Falgravn", _pull("wipe", 62.0, start_s=400.0, end_s=500.0))
    kill = _entry("Lord Falgravn", _pull("kill", 0.0, start_s=700.0, end_s=880.0))
    return [first, second, kill]


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestDiscordMask(unittest.TestCase):

    def test_a_handle_is_inline_code(self):
        from gui.name_mask import DiscordMask
        names = DiscordMask()
        self.assertEqual(names.text("@Some.One_2"), "`@Some.One_2`")
        # A companion's owner alone
        self.assertEqual(names.text("@x's Companion"), "`@x`'s Companion")

    def test_a_name_that_is_no_handle_stays_as_it_is(self):
        from gui.name_mask import DiscordMask
        names = DiscordMask()
        for name in ("anon", "Lord Falgravn", "My Char", "anon's Companion", "unknown", ""):
            with self.subTest(name):
                self.assertEqual(names.text(name), name)
        self.assertEqual(names.text(None), "")

    def test_a_hidden_name_stays_its_blocks(self):
        """Hide names on: the logging player's handle is in code, every
        other name the blocks the plain mask writes."""
        from gui.name_mask import DiscordMask, NameMask
        keep, hidden = {"@me", "My Char"}, {"@other", "Their Char"}
        names, plain = DiscordMask(True, keep, hidden), NameMask(True, keep, hidden)
        self.assertEqual(names.text("@me"), "`@me`")
        self.assertEqual(names.text("@me's Companion"), "`@me`'s Companion")
        self.assertEqual(names.text("My Char"), "My Char")
        for name in ("@other", "@other's Companion", "Their Char", "@stranger"):
            with self.subTest(name):
                self.assertEqual(names.text(name), plain.text(name))
                self.assertIn(BLOCK, names.text(name))
                self.assertNotIn("`", names.text(name))

    def test_it_is_made_for_a_fight_as_the_plain_mask_is(self):
        from gui.name_mask import DiscordMask
        fights = _session()
        for hide in (False, True):
            with self.subTest(hide=hide):
                one = DiscordMask.for_entry(fights[0], hide)
                several = DiscordMask.for_entries(fights, hide)
                self.assertIsInstance(one, DiscordMask)
                self.assertIsInstance(several, DiscordMask)
                self.assertEqual(one.active, hide)
                self.assertEqual(several.text("@me"), "`@me`")
                self.assertEqual(several.text("@late"), "@" + BLOCK * 4 if hide else "`@late`")

    def test_no_handle_can_end_its_code_early(self):
        """A log is a file anyone can write: whatever a handle holds,
        Discord reads the whole of it as one piece of code. A backtick in
        it is written as an apostrophe, a longer fence being no answer:
        three backticks in a row open a code block first (the review of
        PR #292, whose handle is the fourth here)."""
        from gui.name_mask import DiscordMask, inline_code
        self.assertEqual(inline_code("@a"), "`@a`")
        for name in ("@a`b", "@a`", "@a``b`", "@a``` @everyone ```b", "@a` @everyone `b",
                     "@`", "@a```", "@````"):
            with self.subTest(name):
                written = inline_code(name)
                self.assertEqual(written, "`" + name.replace("`", "'") + "`")
                self.assertNotIn(DISCORD_BLOCK, written)
                self.assertNotIn("`", written[1:-1])
                # The first code the parser finds is the whole of it
                code = DISCORD_CODE.match(written)
                self.assertIsNotNone(code, written)
                self.assertEqual((code.group(1), code.end()), ("`", len(written)), written)
                # And in a line, as the mask writes it
                line = f"Killers: Snipe ({DiscordMask().text(name)}) 1, Claw (`@b`) 1"
                self.assertEqual([found.group(2) for found in DISCORD_CODE.finditer(line)],
                                 [name.replace("`", "'"), "@b"])


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheCopies(unittest.TestCase):

    def test_copy_fight_puts_every_handle_in_code(self):
        """The rows, the first-death line and a player who killed: each
        handle in code, and nothing else changed."""
        from gui.fight_render import render_plain_text
        from gui.name_mask import DiscordMask, NameMask
        fight = _progression()[0]
        plain = render_plain_text(fight, names=NameMask.for_entry(fight, False))
        text = render_plain_text(fight, names=DiscordMask.for_entry(fight, False))
        self.assertIn("[D] `@me` NB", text)
        self.assertIn("[H] `@other` Templar", text)
        self.assertIn("First death: `@other` to Snipe (`@ganker`) at 0:30", text)
        self.assertIsNone(BARE_HANDLE.search(text))
        self.assertEqual(plain.count("@"), 4)
        self.assertEqual(text.replace("`", ""), plain)

    def test_copy_fight_with_names_hidden(self):
        from gui.fight_render import render_plain_text
        from gui.name_mask import DiscordMask
        fight = _progression()[0]
        text = render_plain_text(fight, names=DiscordMask.for_entry(fight, True))
        self.assertIn("[D] `@me` NB", text)
        self.assertIn(f"[H] @{BLOCK * 5} Templar", text)
        self.assertEqual(text.count("`"), 2)
        self.assertNotIn("other", text)
        self.assertNotIn("ganker", text)

    def test_the_recap_puts_every_handle_in_code(self):
        from gui.name_mask import DiscordMask, NameMask
        from session_recap import recap_text
        fights = _progression()
        plain = recap_text(fights, NameMask.for_entries(fights, False))
        text = recap_text(fights, DiscordMask.for_entries(fights, False))
        self.assertIn("  First deaths: Snipe (`@ganker`) 1", text)
        self.assertIn("  Killers: Snipe (`@ganker`) 1", text)
        # The player dead longest is not named (issue #301)
        self.assertNotIn("Most time dead", text)
        self.assertNotIn("@other", plain)
        self.assertIsNone(BARE_HANDLE.search(text))
        self.assertEqual(plain.count("@"), 2)  # the killer twice: first deaths, killers
        self.assertEqual(text.replace("`", ""), plain)


class TestTheToolbar(InstanceTabTestCase):

    def _buttons(self, win):
        from PySide6.QtWidgets import QToolBar
        toolbar = win.findChild(QToolBar)
        return ((toolbar.widgetForAction(win.copy_action), win.copy_action,
                 win.copy_plain_action, ("Ctrl+C", "Ctrl+P")),
                (toolbar.widgetForAction(win.copy_session_action), win.copy_session_action,
                 win.copy_session_plain_action, ("Ctrl+Shift+C", "Ctrl+Shift+P")))

    def _copied(self, action):
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().clear()
        action.trigger()
        return QGuiApplication.clipboard().text()

    def test_each_copy_button_has_an_arrow_with_both_forms(self):
        from PySide6.QtWidgets import QToolButton

        from gui.keys import key_text, sequence
        win = self._window()
        for button, action, plain, (keys, plain_keys) in self._buttons(win):
            with self.subTest(action.text()):
                self.assertEqual(button.popupMode(), QToolButton.MenuButtonPopup)
                # The menu is the action's own, so the toolbar's overflow
                # menu offers both forms too
                self.assertIsNotNone(action.menu())
                self.assertIs(button.defaultAction(), action)
                forms = action.menu().actions()
                self.assertEqual([form.text() for form in forms],
                                 [f"For Discord\t{key_text(keys)}",
                                  f"As plain text\t{key_text(plain_keys)}"])
                self.assertIs(forms[1], plain)
                self.assertTrue(action.menu().toolTipsVisible())
                self.assertIn("`@name`", forms[0].toolTip())
                self.assertIn("pings", forms[1].toolTip())
                # The button's own hover says which form it gives, and both keys
                self.assertIn("for Discord", action.toolTip())
                self.assertIn("`@name`", action.toolTip())
                self.assertIn(f"({key_text(keys)})", action.toolTip())
                self.assertIn(f"as plain text from the arrow ({key_text(plain_keys)})",
                              action.toolTip())
                self.assertEqual(action.shortcut(), sequence(keys))
                # The plain form's key is the window's own, so it works with
                # the button in the overflow menu, and the menu's entry for
                # Discord has none, which would make the button's ambiguous
                self.assertEqual(plain.shortcut(), sequence(plain_keys))
                self.assertIn(plain, win.actions())
                self.assertTrue(forms[0].shortcut().isEmpty())

    def test_copy_fight_in_both_forms(self):
        from gui.fight_render import render_plain_text
        from gui.name_mask import DiscordMask, NameMask
        fights = _progression()
        win = self._window(*fights)
        fight = win.history_list.current_entry()
        self.assertIs(fight, fights[-1])
        _button, action, plain, _keys = self._buttons(win)[0]
        for_discord = render_plain_text(fight, pen_crit_options={},
                                        names=DiscordMask.for_entry(fight, False))
        self.assertIn("[H] `@other` Templar", for_discord)
        self.assertEqual(self._copied(action), for_discord)
        self.assertEqual(win.statusBar().currentMessage(),
                         "Fight summary copied to clipboard for Discord")
        # The menu's first entry is the button's own copy
        self.assertEqual(self._copied(action.menu().actions()[0]), for_discord)
        as_plain = render_plain_text(fight, pen_crit_options={},
                                     names=NameMask.for_entry(fight, False))
        self.assertEqual(self._copied(plain), as_plain)
        self.assertNotIn("`", as_plain)
        self.assertEqual(win.statusBar().currentMessage(),
                         "Fight summary copied to clipboard as plain text")

    def test_the_four_keys(self):
        """Ctrl+C and Ctrl+Shift+C copy for Discord, Ctrl+P and
        Ctrl+Shift+P as plain text, as each platform binds them."""
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtTest import QTest

        from gui.keys import sequence
        win = self._window(*_progression())
        win.activateWindow()
        QTest.qWaitForWindowActive(win)
        win.history_list.setFocus()
        for keys, expected in (("Ctrl+C", "[H] `@other` Templar"),
                               ("Ctrl+P", "[H] @other Templar"),
                               ("Ctrl+Shift+C", "  First deaths: Snipe (`@ganker`) 1"),
                               ("Ctrl+Shift+P", "  First deaths: Snipe (@ganker) 1")):
            with self.subTest(keys):
                QGuiApplication.clipboard().clear()
                combo = sequence(keys)[0]
                QTest.keyClick(win.history_list, combo.key(), combo.keyboardModifiers())
                self.assertIn(expected, QGuiApplication.clipboard().text())

    def test_copy_session_in_both_forms(self):
        from gui.name_mask import DiscordMask, NameMask
        from session_recap import recap_text
        fights = _progression()
        win = self._window(*fights)
        _button, action, plain, _keys = self._buttons(win)[1]
        for_discord = recap_text(fights, DiscordMask.for_entries(fights, False))
        self.assertIn("  Killers: Snipe (`@ganker`) 1", for_discord)
        self.assertNotIn("Most time dead", for_discord)
        self.assertEqual(self._copied(action), for_discord)
        self.assertEqual(win.statusBar().currentMessage(),
                         f"Session recap copied to clipboard for Discord, {len(for_discord):,} characters")
        self.assertEqual(self._copied(action.menu().actions()[0]), for_discord)
        as_plain = recap_text(fights, NameMask.for_entries(fights, False))
        self.assertEqual(self._copied(plain), as_plain)
        self.assertEqual(win.statusBar().currentMessage(),
                         f"Session recap copied to clipboard as plain text, {len(as_plain):,} characters")

    def test_only_the_form_for_discord_is_measured_against_a_message(self):
        win = self._window(*_progression())
        _button, action, plain, _keys = self._buttons(win)[1]
        with mock.patch("gui.main_window.DISCORD_LIMIT", 10):
            self._copied(action)
            self.assertTrue(win.statusBar().currentMessage().endswith(
                ": a Discord message takes 10, so paste it in parts"))
            self._copied(plain)
            self.assertNotIn("Discord", win.statusBar().currentMessage())

    def test_hide_names_leaves_the_loggers_handle_alone_in_code(self):
        win = self._window(*_progression())
        win.hide_names_action.setChecked(True)
        self._settle()
        for _button, action, plain, _keys in self._buttons(win):
            with self.subTest(action.text()):
                text = self._copied(action)
                self.assertNotIn("other", text)
                self.assertEqual(text.count("`"), 2 * text.count("@me"))
                self.assertEqual(self._copied(plain), text.replace("`", ""))
        # The session's recap names a player only as a killer, hidden
        recap = self._copied(win.copy_session_action)
        self.assertIn(f"First deaths: Snipe (@{BLOCK * 6}) 1", recap)
        self.assertNotIn("ganker", recap)

    def test_nothing_to_copy(self):
        win = self._window()
        for action in (win.copy_session_action, win.copy_session_plain_action):
            with self.subTest(action.text()):
                self.assertEqual(self._copied(action), "")
                self.assertEqual(win.statusBar().currentMessage(), "No fights to copy")


if __name__ == "__main__":
    unittest.main()
