"""
The game's window on the desktop: which window it is, where it lies, and which
window is on top at a point of the screen (issue #261).

Design: The game's window. The score banner's capture (banner_capture) used to
read every monitor and keep the first grab on which the run's score could be
read. ESO Log Tail writes that score on its own result strip within seconds of
END_TRIAL, sooner and more legibly than the game draws its banner, so with the
app on a second monitor the burst verified a picture of the app and kept it
(the three captures of 2026-11-20 and 2026-11-21). No rule on the text can
tell the two apart for good: the app prints the same facts as the banner, and
the number rule that had kept the strip out until then did so by accident. So
the capture is tied to the game's window instead: only its monitor is read,
only the top-centre of its client area, and a line proves the banner only
where the game is the window on top.

Which window (find_game_window): a visible top-level window, not minimised,
of class EsoClientWndClass, whose program is eso64.exe (measured 2026-11-21 on
the Steam install: a borderless popup, style 0x94000000, its client area the
whole monitor). The class is looked at first, so the program's name is read
for a handful of windows at most; a name that cannot be read passes on the
class alone. A game in exclusive fullscreen that is alt-tabbed away is
minimised, so it is not found, which is right: it is not on screen. With two
clients running (live and the test server are both eso64.exe) the foreground
one is taken, else the first found, which is the topmost: EnumWindows goes
down the Z order (Chris, 2026-12-04). With no window found the burst keeps
nothing, and does not fall back to reading every monitor, so nothing off
another monitor can be saved or logged (Chris, 2026-12-04).

Where it lies: the monitor is the one Windows gives for the window
(MonitorFromWindow, the nearest), named as GetMonitorInfo names it
(\\\\.\\DISPLAY2), which is the name DXGI gives the same output
(desktop_duplication.OutputInfo.device_name), so the burst opens that output
alone. The client area's rectangle on the screen gives the part to read
(banner_capture.game_region): the banner is centred on the game's own middle,
not the screen's, when the game runs in a window.

Which window is on top (window_at): WindowFromPoint, then that window's root.
It answers with the window a click at the point would reach, so it looks
through click-through overlays (layered, transparent windows drawn over a
game), which do not hide a banner either. It is asked after the grab has been
read, a few tenths of a second after the grab was taken, so a window that
left the banner's place within that time is not seen; one that is still
there is, which is the case of the app brought to the front over the game on
a single monitor, a stream's preview or a browser.

All rectangles and points are physical pixels, as DXGI's are: each call runs
with the thread set per-monitor DPI aware, whatever the process is. Everything
here is ctypes on user32 and kernel32 with plain handles, nothing of Qt's, so
it runs on the burst's thread (the rule of issue #18), and off Windows the
lookups answer None.
"""
from __future__ import annotations

import contextlib
import ctypes
import ntpath
import sys
from ctypes import wintypes
from dataclasses import dataclass

__all__ = ["GAME_PROGRAM", "GAME_WINDOW_CLASS", "GameWindow", "TopWindow", "find_game_window", "window_at"]

GAME_WINDOW_CLASS = "EsoClientWndClass"
GAME_PROGRAM = "eso64.exe"

_MONITOR_DEFAULTTONEAREST = 2
_GA_ROOT = 2
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_DPI_PER_MONITOR_AWARE_V2 = -4

Rect = tuple[int, int, int, int]  # left, top, right, bottom


@dataclass(frozen=True)
class GameWindow:
    """The game's window: its handle and process, its program's file name
    ('' when it could not be read), its monitor's GDI name and rectangle, and
    its client area's rectangle, both (left, top, right, bottom) in the
    desktop's physical pixels."""
    hwnd: int
    pid: int
    program: str
    monitor_name: str
    monitor: Rect
    client: Rect

    def describe(self) -> str:
        """For banner.log: 'eso64.exe on \\\\.\\DISPLAY2, client 3840x2160 at (0,0)'."""
        left, top, right, bottom = self.client
        return (f"{self.program or 'program unknown'} on {self.monitor_name},"
                f" client {right - left}x{bottom - top} at ({left},{top})")


@dataclass(frozen=True)
class TopWindow:
    """The top-level window on top at a point of the screen, and its process."""
    hwnd: int
    pid: int


class _MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD), ("szDevice", wintypes.WCHAR * 32)]


_api = None


def _windows():
    """user32 and kernel32 with the prototypes of the calls made here (a
    handle is 64 bits wide, which ctypes' default int return would cut), as
    libraries of this module's own, so no other caller's prototypes change."""
    global _api
    if _api is None:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle, dword, bool_ = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
        enum_proc = ctypes.WINFUNCTYPE(bool_, wintypes.HWND, wintypes.LPARAM)
        prototypes = {
            user32: {
                "EnumWindows": (bool_, [enum_proc, wintypes.LPARAM]),
                "IsWindowVisible": (bool_, [wintypes.HWND]),
                "IsIconic": (bool_, [wintypes.HWND]),
                "GetClassNameW": (ctypes.c_int, [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]),
                "GetWindowThreadProcessId": (dword, [wintypes.HWND, ctypes.POINTER(dword)]),
                "GetForegroundWindow": (wintypes.HWND, []),
                "GetClientRect": (bool_, [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]),
                "ClientToScreen": (bool_, [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]),
                "MonitorFromWindow": (handle, [wintypes.HWND, dword]),
                "GetMonitorInfoW": (bool_, [handle, ctypes.POINTER(_MONITORINFOEXW)]),
                "WindowFromPoint": (wintypes.HWND, [wintypes.POINT]),
                "GetAncestor": (wintypes.HWND, [wintypes.HWND, wintypes.UINT]),
            },
            kernel32: {
                "OpenProcess": (handle, [dword, bool_, dword]),
                "QueryFullProcessImageNameW": (bool_, [handle, dword, wintypes.LPWSTR, ctypes.POINTER(dword)]),
                "CloseHandle": (bool_, [handle]),
            },
        }
        for library, functions in prototypes.items():
            for name, (restype, argtypes) in functions.items():
                function = getattr(library, name)
                function.restype, function.argtypes = restype, argtypes
        # Windows 10 1607 on; without it the process's own awareness stands
        setter = getattr(user32, "SetThreadDpiAwarenessContext", None)
        if setter is not None:
            setter.restype, setter.argtypes = handle, [handle]
        _api = (user32, kernel32, enum_proc, setter)
    return _api


@contextlib.contextmanager
def _physical_pixels(setter):
    """The calling thread per-monitor DPI aware while the block runs, so the
    rectangles and points are physical pixels in any process."""
    previous = setter(_DPI_PER_MONITOR_AWARE_V2) if setter is not None else None
    try:
        yield
    finally:
        if previous:
            setter(previous)


def _process_id(user32, hwnd: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _program_name(kernel32, pid: int) -> str:
    """The file name of the process's program ('eso64.exe'), '' when the
    process cannot be opened for the question."""
    process = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not process:
        return ""
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        if not kernel32.QueryFullProcessImageNameW(process, 0, buffer, ctypes.byref(size)):
            return ""
        return ntpath.basename(buffer.value)
    finally:
        kernel32.CloseHandle(process)


def _class_name(user32, hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    return buffer.value if user32.GetClassNameW(hwnd, buffer, len(buffer)) else ""


def _client_rect(user32, hwnd: int) -> Rect | None:
    """The window's client area on the screen, None when it has none."""
    rect = wintypes.RECT()
    origin = wintypes.POINT(0, 0)
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)) or not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        return None
    if rect.right <= 0 or rect.bottom <= 0:
        return None
    return origin.x, origin.y, origin.x + rect.right, origin.y + rect.bottom


def _monitor(user32, hwnd: int) -> tuple[str, Rect] | None:
    """The GDI name and rectangle of the window's monitor."""
    info = _MONITORINFOEXW()
    info.cbSize = ctypes.sizeof(_MONITORINFOEXW)
    monitor = user32.MonitorFromWindow(hwnd, _MONITOR_DEFAULTTONEAREST)
    if not monitor or not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    r = info.rcMonitor
    return info.szDevice, (r.left, r.top, r.right, r.bottom)


def _choose(candidates: list[int], foreground: int) -> int:
    """Of several game windows, in the order found (top of the Z order
    first): the foreground one, else the first."""
    return foreground if foreground in candidates else candidates[0]


def find_game_window(window_class: str = GAME_WINDOW_CLASS, program: str = GAME_PROGRAM) -> GameWindow | None:
    """The game's window (see the module), None when there is none on
    screen or off Windows. *window_class* and *program* are the game's; the
    tests pass a window of their own."""
    if sys.platform != "win32":
        return None
    user32, kernel32, enum_proc, setter = _windows()
    with _physical_pixels(setter):
        handles: list[int] = []

        @enum_proc
        def collect(hwnd, _lparam):
            handles.append(hwnd or 0)
            return True

        user32.EnumWindows(collect, 0)
        found: dict[int, tuple[int, str, Rect, str, Rect]] = {}
        for hwnd in handles:
            if not hwnd or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                continue
            if _class_name(user32, hwnd) != window_class:
                continue
            pid = _process_id(user32, hwnd)
            name = _program_name(kernel32, pid)
            if name and name.lower() != program.lower():
                continue
            client = _client_rect(user32, hwnd)
            monitor = _monitor(user32, hwnd)
            if client is None or monitor is None:
                continue
            found[hwnd] = (pid, name, client, *monitor)
        if not found:
            return None
        hwnd = _choose(list(found), user32.GetForegroundWindow() or 0)
        pid, name, client, monitor_name, monitor_rect = found[hwnd]
        return GameWindow(hwnd, pid, name, monitor_name, monitor_rect, client)


def window_at(x: int, y: int) -> TopWindow | None:
    """The top-level window on top at the screen point (*x*, *y*), in
    physical pixels: the root of the window a click there would reach (see
    the module). None when there is none, or off Windows."""
    if sys.platform != "win32":
        return None
    user32, _kernel32, _enum_proc, setter = _windows()
    with _physical_pixels(setter):
        hwnd = user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
        if not hwnd:
            return None
        root = user32.GetAncestor(hwnd, _GA_ROOT) or hwnd
        return TopWindow(root, _process_id(user32, root))


def run_self_test() -> int:
    """Print the game's window as found, and the window on top at the middle
    of its client area. Exit code 0 when a game window was found."""
    game = find_game_window()
    if game is None:
        print(f"no visible {GAME_WINDOW_CLASS} window of {GAME_PROGRAM}")
        return 1
    print(f"game window 0x{game.hwnd:X} (process {game.pid}): {game.describe()}")
    print(f"monitor {game.monitor_name} {game.monitor}")
    left, top, right, bottom = game.client
    top_window = window_at((left + right) // 2, (top + bottom) // 2)
    if top_window is None:
        print("no window at the middle of its client area")
    else:
        _user32, kernel32, _enum_proc, _setter = _windows()
        whose = "the game's" if top_window.hwnd == game.hwnd else _program_name(kernel32, top_window.pid) or "unknown"
        print(f"on top at its middle: 0x{top_window.hwnd:X}, {whose}")
    return 0


if __name__ == "__main__":
    sys.exit(run_self_test())
