"""
Where the app's second windows come up: on a screen that is there.

Design: the fight replay and the player window are made once and hidden,
not deleted, when closed, and a place put back from the settings is used
again at each later show. Qt's restoreGeometry checks that place against
the screens only once, when the window is made, and Windows moves the
windows it shows off a monitor that goes away, but not a hidden one. So a
window closed on a second monitor, with the app left running while the
monitor went (unplugged, or a Remote Desktop session with fewer screens),
came up where that monitor had been: a click on Positions seemed to do
nothing. Seen on 2026-12-15 in v0.64.0: the fight replay was shown at x 3926
to 5752 with one screen, 1800 wide.

Each link therefore has the window checked just after it is shown (its
frame is known by then on Windows, and off every screen nothing is seen to
jump). One with at least half of it on the screens there are, and enough of
its title bar to take hold of, is left alone, a second monitor's or partly
off an edge. Any other goes to the middle of the main window's screen, made
smaller when it is larger than that screen. Half, not a corner: a screen
that got smaller (2560 x 1440 to 1800 x 1130) can leave 100 px of a title
bar in its corner, which is as good as nothing to a reader who clicked a
link to see the window. A minimised window is put back up, since show(),
raise_() and activateWindow() all leave it minimised (measured on Windows
and X11).
"""

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QGuiApplication

# The least of a title bar to take hold of: this much of its width, and
# half of its height, about 30 px in Windows' style
GRIP_WIDTH = 80
TITLE_HEIGHT = 30


def in_reach(frame: QRect, areas) -> bool:
    """Whether a window with the frame *frame* can be seen and taken hold
    of on the screens with the available geometries *areas*: at least half
    of it is on them, two screens' parts counted together, and one of them
    has enough of its title bar."""
    title = QRect(frame.x(), frame.y(), frame.width(), TITLE_HEIGHT)
    grip = False
    shown = 0
    for area in areas:
        seen = title.intersected(area)
        grip = grip or (seen.width() >= GRIP_WIDTH and seen.height() >= TITLE_HEIGHT // 2)
        part = frame.intersected(area)
        shown += part.width() * part.height()
    return grip and shown * 2 >= frame.width() * frame.height()


def bring_into_reach(window) -> None:
    """Put *window*, just shown, up from minimised, and on its parent's
    screen when it is not in reach on any (see the module)."""
    if window.isMinimized():
        window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
    frame = window.frameGeometry()
    if in_reach(frame, [screen.availableGeometry() for screen in QGuiApplication.screens()]):
        return
    parent = window.parentWidget()
    screen = (parent.screen() if parent is not None else None) or QGuiApplication.primaryScreen()
    if screen is None:
        return
    inner = window.geometry()
    extra_width = frame.width() - inner.width()
    extra_height = frame.height() - inner.height()
    size = inner.size()
    if window.isMaximized():
        # Its own size, read first: geometry() still gives the maximised
        # one until the event loop's next turn
        size = window.normalGeometry().size()
        window.showNormal()
    area = screen.availableGeometry()
    window.resize(min(size.width(), area.width() - extra_width),
                  min(size.height(), area.height() - extra_height))
    # A window whose least size is larger than the screen keeps its title
    # bar's start on it
    window.move(
        area.x() + max(0, (area.width() - window.width() - extra_width) // 2),
        area.y() + max(0, (area.height() - window.height() - extra_height) // 2))
