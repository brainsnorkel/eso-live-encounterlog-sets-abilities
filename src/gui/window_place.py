"""
Where the app's second windows come up: on a screen that is there.

Design: the fight replay and the player window are made once and hidden,
not deleted, when closed, so the next link shows them at the place they had.
Windows moves the windows it shows off a monitor that goes away, but not a
hidden one, and Qt's restoreGeometry checks the place only once, when the
window is made. So a window closed on a second monitor, with the app left
running while the monitor went (unplugged, or a Remote Desktop session with
fewer screens), came up where that monitor had been: a click on Positions
seemed to do nothing. Seen on 2026-12-15 in v0.64.0: the fight replay was
shown at x 3926 to 5752 with one screen, 1800 wide.

Each link therefore has the window checked once it is shown (its frame is
known only then, and off every screen nothing is seen to jump). One whose
title bar can be taken hold of is left alone, partly off the edge or not:
that place is the reader's. Any other goes to the middle of the main
window's screen, no larger than that screen.
"""

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication

# The least of a title bar to take hold of: this much of its width, and
# half of its height, about 30 px in Windows' style
GRIP_WIDTH = 80
TITLE_HEIGHT = 30


def reachable(frame: QRect, areas) -> bool:
    """Whether enough of the title bar of a window with the frame *frame*
    lies in one of *areas* (the screens' available geometries) to take
    hold of it."""
    title = QRect(frame.x(), frame.y(), frame.width(), TITLE_HEIGHT)
    for area in areas:
        seen = title.intersected(area)
        if seen.width() >= GRIP_WIDTH and seen.height() >= TITLE_HEIGHT // 2:
            return True
    return False


def bring_into_reach(window) -> None:
    """Put *window*, just shown, on its parent's screen when its title bar
    is on none (see the module). A minimised window has no place to check."""
    if window.isMinimized():
        return
    frame = window.frameGeometry()
    if reachable(frame, [screen.availableGeometry() for screen in QGuiApplication.screens()]):
        return
    parent = window.parentWidget()
    screen = (parent.screen() if parent is not None else None) or QGuiApplication.primaryScreen()
    if screen is None:
        return
    if window.isMaximized():
        window.showNormal()
        frame = window.frameGeometry()
    area = screen.availableGeometry()
    inner = window.geometry()
    window.resize(min(inner.width(), area.width() - (frame.width() - inner.width())),
                  min(inner.height(), area.height() - (frame.height() - inner.height())))
    frame = window.frameGeometry()
    # A window whose least size is larger than the screen keeps its title
    # bar's start on it
    window.move(max(area.x(), area.x() + (area.width() - frame.width()) // 2),
                max(area.y(), area.y() + (area.height() - frame.height()) // 2))
