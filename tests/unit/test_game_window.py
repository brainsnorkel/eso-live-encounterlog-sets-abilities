#!/usr/bin/env python3
"""The game's window (issue #261): which of several is taken, what the
lookups answer off Windows, and on Windows the real calls, made on a window
the test creates: found by its class and program, not found when minimised
or when either differs, and named as the window on top at a point of its
own."""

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

    def test_the_log_line(self):
        game = gw.GameWindow(0xE50, 4242, "eso64.exe", r"\\.\DISPLAY2", (0, 0, 3840, 2160), (0, 0, 3840, 2160))
        self.assertEqual(game.describe(), r"eso64.exe on \\.\DISPLAY2, client 3840x2160 at (0,0)")
        windowed = gw.GameWindow(0xE50, 4242, "", r"\\.\DISPLAY1", (0, 0, 1920, 1080), (200, 120, 1800, 1020))
        self.assertEqual(windowed.describe(), r"program unknown on \\.\DISPLAY1, client 1600x900 at (200,120)")


class OffWindowsTests(unittest.TestCase):
    def test_no_window_is_found_and_none_is_on_top(self):
        with patch.object(sys, "platform", "linux"):
            self.assertIsNone(gw.find_game_window())
            self.assertIsNone(gw.window_at(10, 10))


@unittest.skipUnless(sys.platform == "win32", "the Windows window calls")
class LiveWindowTests(unittest.TestCase):
    """The real user32 and kernel32 calls, on a small topmost window of the
    test's own class. Its window procedure is DefWindowProcW itself, so no
    Python callback is involved and no message loop is needed: every call
    here is made from the thread that owns the window."""

    WINDOW_CLASS = f"EsoLogTailTestWindow{os.getpid()}"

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
        self.user32 = user32
        instance = kernel32.GetModuleHandleW(None)
        window_class = WNDCLASSW()
        window_class.lpfnWndProc = ctypes.cast(user32.DefWindowProcW, ctypes.c_void_p)
        window_class.hInstance = instance
        window_class.lpszClassName = self.WINDOW_CLASS
        if not user32.RegisterClassW(ctypes.byref(window_class)):
            self.skipTest(f"no window class could be registered (error {ctypes.get_last_error()})")
        self.addCleanup(user32.UnregisterClassW, self.WINDOW_CLASS, instance)
        # WS_POPUP | WS_VISIBLE; topmost, off the taskbar, never activated
        self.hwnd = user32.CreateWindowExW(0x00000008 | 0x00000080 | 0x08000000, self.WINDOW_CLASS,
                                           "ESO Log Tail test", 0x80000000 | 0x10000000,
                                           60, 60, 160, 90, None, None, instance, None)
        if not self.hwnd:
            self.skipTest(f"no window could be created (error {ctypes.get_last_error()})")
        self.addCleanup(user32.DestroyWindow, self.hwnd)
        _user32, kernel32_, _enum_proc, _setter = gw._windows()
        self.program = gw._program_name(kernel32_, os.getpid())

    def test_this_process_has_a_program_name(self):
        self.assertTrue(self.program.lower().endswith(".exe"), self.program)

    def test_the_window_is_found_by_its_class_and_program(self):
        found = gw.find_game_window(self.WINDOW_CLASS, self.program)
        self.assertIsNotNone(found)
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

    def test_the_window_is_the_one_on_top_at_its_middle(self):
        found = gw.find_game_window(self.WINDOW_CLASS, self.program)
        self.assertIsNotNone(found)
        left, top, right, bottom = found.client
        on_top = gw.window_at((left + right) // 2, (top + bottom) // 2)
        self.assertEqual(on_top, gw.TopWindow(self.hwnd, os.getpid()))
        # and not at a point well outside it
        outside = gw.window_at(right + 400, bottom + 400)
        self.assertTrue(outside is None or outside.hwnd != self.hwnd)


if __name__ == "__main__":
    unittest.main()
