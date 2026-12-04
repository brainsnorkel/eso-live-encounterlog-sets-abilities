#!/usr/bin/env python3
"""The game's window (issue #261): which of several is taken, what the
lookups answer off Windows, and on Windows the real calls, made on windows
the test creates: found by its class and program, not found when minimised,
hidden, cloaked or when either differs, named as the window on top at a
point of its own, a disabled window too, and what lies over it listed."""

import ctypes
import os
import sys
import unittest
from unittest.mock import patch

import game_window as gw


class ChoiceTests(unittest.TestCase):
    def test_the_foreground_client_else_the_first_found(self):
        self.assertEqual(gw._choose([11, 22, 33], 22), 22)
        self.assertEqual(gw._choose([11, 22, 33], 99), 11)   # another program has the foreground
        self.assertEqual(gw._choose([11], 0), 11)

    def test_the_client_taken_before_is_taken_again(self):
        self.assertEqual(gw._choose([11, 22, 33], 22, prefer=33), 33)  # though another has the foreground
        self.assertEqual(gw._choose([11, 22, 33], 99, prefer=33), 33)
        self.assertEqual(gw._choose([11, 22, 33], 22, prefer=44), 22)  # it is gone: the rule as before
        self.assertEqual(gw._choose([11, 22, 33], 99, prefer=44), 11)

    def test_the_log_line(self):
        game = gw.GameWindow(0xE50, 4242, "eso64.exe", r"\\.\DISPLAY2", (0, 0, 3840, 2160), (0, 0, 3840, 2160))
        self.assertEqual(game.describe(), r"eso64.exe on \\.\DISPLAY2, client 3840x2160 at (0,0)")
        windowed = gw.GameWindow(0xE50, 4242, "", r"\\.\DISPLAY1", (0, 0, 1920, 1080), (200, 120, 1800, 1020))
        self.assertEqual(windowed.describe(), r"program unknown on \\.\DISPLAY1, client 1600x900 at (200,120)")

    def test_two_snapshots_are_equal_only_with_the_same_windows_in_the_same_places(self):
        above = gw.WindowAbove(0xA99, 7, (0, 0, 50, 50))
        self.assertEqual(gw.Stack((0, 0, 400, 200), (above,)), gw.Stack((0, 0, 400, 200), (above,)))
        self.assertNotEqual(gw.Stack((0, 0, 400, 200), (above,)), gw.Stack((0, 0, 400, 200), ()))
        self.assertNotEqual(gw.Stack((0, 0, 400, 200), ()), gw.Stack((10, 0, 410, 200), ()))
        moved = gw.WindowAbove(0xA99, 7, (5, 0, 55, 50))
        self.assertNotEqual(gw.Stack((0, 0, 400, 200), (above,)), gw.Stack((0, 0, 400, 200), (moved,)))


class OffWindowsTests(unittest.TestCase):
    def test_no_window_is_found_and_none_is_on_top(self):
        with patch.object(sys, "platform", "linux"):
            self.assertIsNone(gw.find_game_window())
            self.assertIsNone(gw.window_at(10, 10))
            self.assertIsNone(gw.stack_over(1, (0, 0, 10, 10)))


@unittest.skipUnless(sys.platform == "win32", "the Windows window calls")
class LiveWindowTests(unittest.TestCase):
    """The real user32, kernel32 and dwmapi calls, on small topmost windows
    of the test's own classes. Their window procedure is DefWindowProcW
    itself, so no Python callback is involved and no message loop is
    needed: every call here is made from the thread that owns the
    windows. The windows go to a place on the screen picked by the process
    id, and the tests are skipped when another program's window lies on top
    there, so two runs of the suite on one desktop do not fail each
    other."""

    WINDOW_CLASS = f"EsoLogTailTestWindow{os.getpid()}"
    COVER_CLASS = f"EsoLogTailTestCover{os.getpid()}"
    # WS_EX_TOPMOST, WS_EX_TOOLWINDOW (off the taskbar), WS_EX_NOACTIVATE
    TOPMOST, TOOL, NO_ACTIVATE = 0x00000008, 0x00000080, 0x08000000
    LAYERED, CLICK_THROUGH = 0x00080000, 0x00000020

    def setUp(self):
        from ctypes import wintypes
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetModuleHandleW.restype = wintypes.HANDLE
        kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", ctypes.c_void_p),
                        ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", wintypes.HANDLE), ("hIcon", wintypes.HANDLE),
                        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

        user32.RegisterClassW.restype = wintypes.ATOM
        user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE]
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.CreateWindowExW.argtypes = [
            wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HWND, wintypes.HANDLE, wintypes.HANDLE, wintypes.LPVOID]
        user32.DestroyWindow.argtypes = [wintypes.HWND]
        user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.EnableWindow.argtypes = [wintypes.HWND, wintypes.BOOL]
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        self.user32 = user32
        self.instance = kernel32.GetModuleHandleW(None)
        for name in (self.WINDOW_CLASS, self.COVER_CLASS):
            window_class = WNDCLASSW()
            window_class.lpfnWndProc = ctypes.cast(user32.DefWindowProcW, ctypes.c_void_p)
            window_class.hInstance = self.instance
            window_class.lpszClassName = name
            if not user32.RegisterClassW(ctypes.byref(window_class)):
                self.skipTest(f"no window class could be registered (error {ctypes.get_last_error()})")
            self.addCleanup(user32.UnregisterClassW, name, self.instance)
        # A cell of 360 x 200 on the primary screen for this process: its window at the cell's
        # corner, a second one beside it in the same cell
        columns = max(1, (user32.GetSystemMetrics(0) - 60) // 360)  # SM_CXSCREEN
        rows = max(1, (user32.GetSystemMetrics(1) - 60) // 200)     # SM_CYSCREEN
        self.x = 60 + os.getpid() % columns * 360
        self.y = 60 + os.getpid() // columns % rows * 200
        self.hwnd = self._window(self.WINDOW_CLASS, self.x, self.y, 160, 90)
        _user32, kernel32_, _enum_proc, _setter, _attribute = gw._windows()
        self.program = gw._program_name(kernel32_, os.getpid())
        found = gw.find_game_window(self.WINDOW_CLASS, self.program, prefer=self.hwnd)
        if found is not None and found.hwnd == self.hwnd:
            left, top, right, bottom = found.client
            on_top = gw.window_at((left + right) // 2, (top + bottom) // 2)
            if on_top is not None and on_top.pid != os.getpid():
                self.skipTest("another program's window lies on top at the test's place on the screen")

    def _window(self, window_class, x, y, w, h, ex_style=None, style=0x80000000 | 0x10000000):
        """A visible window of *window_class*, a popup unless *style* says
        otherwise (WS_POPUP | WS_VISIBLE), topmost unless *ex_style* does,
        never activated; destroyed with the test."""
        if ex_style is None:
            ex_style = self.TOPMOST | self.TOOL | self.NO_ACTIVATE
        hwnd = self.user32.CreateWindowExW(ex_style, window_class, "ESO Log Tail test", style,
                                           x, y, w, h, None, None, self.instance, None)
        if not hwnd:
            self.skipTest(f"no window could be created (error {ctypes.get_last_error()})")
        self.addCleanup(self.user32.DestroyWindow, hwnd)
        return hwnd

    def _found(self):
        found = gw.find_game_window(self.WINDOW_CLASS, self.program)
        self.assertIsNotNone(found)
        return found

    def test_this_process_has_a_program_name(self):
        self.assertTrue(self.program.lower().endswith(".exe"), self.program)

    def test_the_window_is_found_by_its_class_and_program(self):
        found = self._found()
        self.assertEqual((found.hwnd, found.pid, found.program), (self.hwnd, os.getpid(), self.program))
        self.assertTrue(found.monitor_name.startswith("\\\\.\\DISPLAY"), found.monitor_name)
        left, top, right, bottom = found.client
        self.assertGreater(right - left, 0)
        self.assertGreater(bottom - top, 0)
        m_left, m_top, m_right, m_bottom = found.monitor
        self.assertTrue(m_left <= left < right <= m_right and m_top <= top < bottom <= m_bottom,
                        (found.client, found.monitor))
        # the program's name is matched whatever its case
        self.assertIsNotNone(gw.find_game_window(self.WINDOW_CLASS, self.program.upper()))

    def test_another_class_or_program_is_not_the_window(self):
        self.assertIsNone(gw.find_game_window(self.WINDOW_CLASS + "x", self.program))
        self.assertIsNone(gw.find_game_window(self.WINDOW_CLASS, "not-" + self.program))

    def test_a_minimised_window_is_not_found(self):
        self.user32.ShowWindow(self.hwnd, 6)  # SW_MINIMIZE
        self.assertIsNone(gw.find_game_window(self.WINDOW_CLASS, self.program))
        self.user32.ShowWindow(self.hwnd, 4)  # SW_SHOWNOACTIVATE: restored
        self.assertIsNotNone(gw.find_game_window(self.WINDOW_CLASS, self.program))

    def test_a_hidden_window_is_not_found(self):
        self.user32.ShowWindow(self.hwnd, 0)  # SW_HIDE
        self.assertIsNone(gw.find_game_window(self.WINDOW_CLASS, self.program))

    def test_a_cloaked_window_is_not_found(self):
        """A window DWM draws nowhere (another virtual desktop's, a
        suspended app's) still counts as visible to IsWindowVisible."""
        from ctypes import wintypes
        dwmapi = ctypes.WinDLL("dwmapi")
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
        dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

        def cloak(on):
            value = wintypes.BOOL(on)
            return dwmapi.DwmSetWindowAttribute(self.hwnd, 13, ctypes.byref(value), ctypes.sizeof(value))  # DWMWA_CLOAK

        if cloak(True) != 0:
            self.skipTest("this desktop does not cloak windows")
        self.assertIsNone(gw.find_game_window(self.WINDOW_CLASS, self.program))
        self.assertEqual(cloak(False), 0)
        self.assertIsNotNone(gw.find_game_window(self.WINDOW_CLASS, self.program))

    def test_of_two_windows_the_one_taken_before_is_taken_again(self):
        other = self._window(self.WINDOW_CLASS, self.x + 170, self.y, 160, 90)
        first = self._found()  # neither has the foreground: the topmost of the two
        self.assertIn(first.hwnd, (self.hwnd, other))
        for hwnd in (self.hwnd, other):
            again = gw.find_game_window(self.WINDOW_CLASS, self.program, prefer=hwnd)
            self.assertEqual(again.hwnd, hwnd)
        gone = gw.find_game_window(self.WINDOW_CLASS, self.program, prefer=0x7FFFFFF0)
        self.assertEqual(gone.hwnd, first.hwnd)

    def test_the_window_is_the_one_on_top_at_its_middle(self):
        found = self._found()
        left, top, right, bottom = found.client
        on_top = gw.window_at((left + right) // 2, (top + bottom) // 2)
        self.assertEqual(on_top, gw.TopWindow(self.hwnd, os.getpid()))
        # and not at a point well outside it
        outside = gw.window_at(right + 400, bottom + 400)
        self.assertTrue(outside is None or outside.hwnd != self.hwnd)

    # ---- what lies over the window ----

    def _over(self, found):
        stack = gw.stack_over(found.hwnd, found.client)
        self.assertIsNotNone(stack)
        self.assertEqual(stack.client, found.client)
        return {window.hwnd: window for window in stack.above}

    def test_a_window_over_it_is_listed_and_is_the_one_on_top(self):
        found = self._found()
        left, top, right, bottom = found.client
        middle = (left + right) // 2, (top + bottom) // 2
        self.assertNotIn(self.hwnd, self._over(found))  # never itself
        before = gw.stack_over(found.hwnd, found.client)
        self.assertEqual(before, gw.stack_over(found.hwnd, found.client))  # two looks at a desktop at rest
        cover = self._window(self.COVER_CLASS, self.x, self.y, 160, 90)  # created after it: above it
        over = self._over(found)
        self.assertIn(cover, over)
        self.assertEqual(over[cover].pid, os.getpid())
        c_left, c_top, c_right, c_bottom = over[cover].rect
        self.assertTrue(c_left <= middle[0] < c_right and c_top <= middle[1] < c_bottom, over[cover].rect)
        self.assertNotEqual(before, gw.stack_over(found.hwnd, found.client))  # the arrival shows
        self.assertEqual(gw.window_at(*middle), gw.TopWindow(cover, os.getpid()))

    def test_a_window_beside_it_or_under_it_is_not_listed(self):
        found = self._found()
        beside = self._window(self.COVER_CLASS, self.x + 170, self.y, 160, 90)
        under = self._window(self.COVER_CLASS, self.x, self.y, 160, 90, self.TOOL | self.NO_ACTIVATE)  # not topmost
        over = self._over(found)
        self.assertNotIn(beside, over)
        self.assertNotIn(under, over)
        left, top, right, bottom = found.client
        self.assertEqual(gw.window_at((left + right) // 2, (top + bottom) // 2).hwnd, self.hwnd)

    def test_a_disabled_window_over_it_is_still_the_one_on_top(self):
        """What ESO Log Tail's main window is while a dialog of its own
        blocks it. WindowFromPoint's documentation says it does not retrieve
        a disabled window; for a top-level one it does, and the capture
        relies on it: were the disabled window passed over, the app's
        result strip would count as read in the game underneath."""
        found = self._found()
        left, top, right, bottom = found.client
        middle = (left + right) // 2, (top + bottom) // 2
        cover = self._window(self.COVER_CLASS, self.x, self.y, 160, 90)
        self.user32.EnableWindow(cover, False)
        self.assertIn(cover, self._over(found))
        self.assertEqual(gw.window_at(*middle), gw.TopWindow(cover, os.getpid()))
        self.user32.SetWindowPos(cover, None, self.x + 170, self.y, 0, 0, 0x0001 | 0x0004 | 0x0010)  # no size, Z, activate
        self.assertEqual(gw.window_at(*middle).hwnd, self.hwnd)  # moved off: the window itself again

    def test_a_sizeable_window_is_listed_by_the_frame_it_is_drawn_with(self):
        """A window that can be resized has a border nobody sees (7 px left,
        right and below on Windows 11): GetWindowRect counts it, and the
        window under it shows there. The list holds the rectangle DWM draws,
        so a window whose unseen border alone reaches over the game is not
        held to lie over it (issue #266)."""
        from ctypes import wintypes
        found = self._found()
        _left, top, right, _bottom = found.client
        user32, _kernel32, _enum_proc, setter, attribute = gw._windows()
        if attribute is None:
            self.skipTest("no DWM on this desktop")
        # WS_OVERLAPPEDWINDOW | WS_VISIBLE, beside the window for now
        cover = self._window(self.COVER_CLASS, self.x + 170, self.y, 180, 100, style=0x00CF0000 | 0x10000000)

        def rects():
            """GetWindowRect's rectangle and the drawn one, in physical pixels."""
            outer, drawn = wintypes.RECT(), wintypes.RECT()
            with gw._physical_pixels(setter):
                self.assertTrue(user32.GetWindowRect(cover, ctypes.byref(outer)))
                # DWMWA_EXTENDED_FRAME_BOUNDS
                self.assertEqual(attribute(cover, 9, ctypes.byref(drawn), ctypes.sizeof(drawn)), 0)
            return ((outer.left, outer.top, outer.right, outer.bottom),
                    (drawn.left, drawn.top, drawn.right, drawn.bottom))

        def move_to(x):
            with gw._physical_pixels(setter):
                self.user32.SetWindowPos(cover, None, x, top, 0, 0, 0x0001 | 0x0004 | 0x0010)  # no size, Z, activate

        outer, drawn = rects()
        border = drawn[0] - outer[0]
        if border <= 0:
            self.skipTest("this desktop draws a sizeable window to the whole of its rectangle")
        move_to(right - border)  # the unseen border over the window's right edge, the frame beside it
        outer, drawn = rects()
        self.assertLess(outer[0], right)
        self.assertEqual(drawn[0], right)
        self.assertNotIn(cover, self._over(found))
        move_to(right - border - 1)  # a pixel further: the frame itself is over it
        over = self._over(found)
        self.assertIn(cover, over)
        outer, drawn = rects()
        self.assertEqual(over[cover].rect, drawn)
        self.assertNotEqual(over[cover].rect, outer)

    def test_a_click_through_window_over_it_is_not_listed(self):
        """An overlay that passes clicks through (layered and transparent):
        Windows does not name it for the point, and it is not held against
        the game either."""
        found = self._found()
        left, top, right, bottom = found.client
        overlay = self._window(self.COVER_CLASS, self.x, self.y, 160, 90,
                               self.TOPMOST | self.TOOL | self.NO_ACTIVATE | self.LAYERED | self.CLICK_THROUGH)
        self.assertNotIn(overlay, self._over(found))
        self.assertEqual(gw.window_at((left + right) // 2, (top + bottom) // 2).hwnd, self.hwnd)

    def test_nothing_is_said_of_a_window_that_is_not_on_screen(self):
        found = self._found()
        self.user32.ShowWindow(self.hwnd, 6)  # SW_MINIMIZE
        self.assertIsNone(gw.stack_over(found.hwnd, found.client))
        self.user32.ShowWindow(self.hwnd, 4)  # SW_SHOWNOACTIVATE: restored
        self.assertIsNotNone(gw.stack_over(found.hwnd, found.client))
        self.user32.ShowWindow(self.hwnd, 0)  # SW_HIDE
        self.assertIsNone(gw.stack_over(found.hwnd, found.client))
        self.assertIsNone(gw.stack_over(0x7FFFFFF0, found.client))  # no such window


if __name__ == "__main__":
    unittest.main()
