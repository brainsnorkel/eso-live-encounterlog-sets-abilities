"""
The About dialog: the version, whether a newer one exists, where to get
help, and the credits the app owes.

Design (issues #450 and #451, 2026-12-15). Up to 0.64.1 About was one
message box whose text each feature had added to: 433 words and 12 links,
with eighteen table dates between the version and the credits. Measured in
the windows11 style at 100% text it was 500 x 900, which was also its
smallest size, so OK and Recent changes were off the bottom of a 1366 x 768
screen and of a 1080p one at 125%; at 150% text it was 1,855 tall. No link
in it could be reached from the keyboard. It is now a dialog that opens at
520 x 340 with three tabs, so that a credit or a table more lengthens a page
that scrolls and not the window. Above them, under the name, is the project's
short address, HOME_PAGE, written out so that it can be read to someone:

- **About**: the update line, the links for help, and ZeniMax's notice.
- **Credits**: the project's sponsor, then CREDITS, a line each. The README's
  Credits section names the same and says more of each; a test compares the
  links of the two.
- **Game data**: the bundle's version and the date of each table (#173).

The update line is the poller's state (UpdatePoller.state()) in words, and
**Check for updates** asks it for a check. The state is drawn again whenever
it changes, so a check the schedule makes shows too. It says "No newer
release on the Beta channel" and not "You are up to date", which would be
wrong for someone who went from Beta to Stable and runs a version newer than
the newest Stable one.

The button that installs is its own, under the line, and **Check for
updates** never turns into it. With one button for both, the second click of
a double-click on Check could land after the answer had come, and on Windows
that click closes the app for the installer, in the middle of a pull.

While Check is greyed the focus goes to the update line, where a screen
reader reads it, and comes back with the answer as the button's description;
left to Qt it would go to the next button along and stay there.

What ends About (an update started, Settings) is done by the window once the
dialog has closed, from ``after``: the download's progress is in the status
bar, and no dialog is open when the app closes for the installer. Recent
changes opens over About and comes back to it.
"""

import html
import time

from PySide6.QtCore import QPoint, QSize, QSysInfo, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QTabWidget, QTextBrowser,
    QVBoxLayout, QWidget,
)

from data_staleness import data_stamps, short_version
from gui.text_size import scaled_px
from player_icon_book import AUTHORS as LIBCUSTOMICONS_AUTHORS
from player_icon_book import URL as LIBCUSTOMICONS_URL
from update_check import CHANNEL_CHOICES, format_release_date

# The project's short address. It redirects to the home page (site/), wherever
# that is served, and every path under it to the same path there. Pictures of
# builds carry it (gui.page_picture), and one that is posted cannot be
# corrected, so the domain has to be kept
HOME_PAGE = "esologtail.com"
REPO_URL = "https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities"
GUIDE_URL = f"{REPO_URL}/blob/main/docs/user-guide.md"
ISSUES_URL = f"{REPO_URL}/issues"
LICENSE_URL = f"{REPO_URL}/blob/main/LICENSE"

TAGLINE = "Live fight summaries from Elder Scrolls Online encounter logs."
NOTICE = ("An unofficial fan tool, not affiliated with or endorsed by ZeniMax. "
          "The Elder Scrolls Online and its artwork are &copy; ZeniMax Media Inc.")

SPONSOR = ("<a href='https://flatmapit.com'>FlatMap IT</a> sponsors ESO Log Tail: its "
           "development, application signing and hosting services.")
# A line each: HTML, every project linked. The README's Credits section has
# the same links (tests/unit/test_about.py)
CREDITS = (
    "<a href='https://eso-hub.com'>ESO-Hub</a>: the pages that skill and gear set links "
    "open. Thanks to the ESO-Hub team for supporting community tools that link to their site.",
    "<a href='https://www.esoui.com/downloads/info1360-CombatMetrics.html'>Combat Metrics</a> "
    "and its <a href='https://github.com/Solinur/LibCombat'>LibCombat</a> library by Solinur: "
    "how dps is counted, read from the "
    "<a href='https://github.com/Solinur/CombatMetrics'>Combat Metrics source</a>. "
    "No code is shared.",
    "<a href='https://github.com/Baertram/LibSets/tree/LibSets-reworked/LibSets'>LibSets</a> "
    "by Baertram: the gear sets.",
    "<a href='https://www.esoui.com/downloads/info1902-LibFoodDrinkBuff.html'>"
    "LibFoodDrinkBuff</a> by Scootworks and Baertram: food and drink buffs.",
    "<a href='https://en.uesp.net/wiki/Online:Online'>UESP</a>: skill lines, armor weights, "
    "weapon types, poison names and the set bonus texts (CC-BY-SA 2.5).",
    "<a href='https://en.uesp.net/wiki/ESO_Mod:EsoExtractData'>EsoExtractData</a> by UESP: "
    "reads the icons, the art and the maps out of the game's files.",
    f"<a href='{LIBCUSTOMICONS_URL}'>LibCustomIcons</a> by {LIBCUSTOMICONS_AUTHORS}: players' "
    "own icons, read from your copy of the addon when it is installed. The pictures belong "
    "to the players who use them; none come with this app.",
    "<a href='https://github.com/sheumais/logs'>ESO Log Tool</a> by sheumais: how the log "
    "format is read, and how a scribed skill is named.",
    "<a href='https://docs.google.com/spreadsheets/d/"
    "1zMu5fFh-0ELdQUgShoG13TzMmSoPtRm-W25oAqNiZE0/'>PenCrit Calc</a> by LunaCairu "
    "(<a href='https://nightharrowgaming.com/'>Night Harrow Gaming</a>), "
    "<a href='https://skinnycheeks.gg/crit-damage-and-penetration'>Crit Damage and "
    "Penetration</a> on skinnycheeks.gg, and the "
    "<a href='https://hyperioxes.com/eso/tools/penetration-calculator'>Penetration</a> and "
    "<a href='https://hyperioxes.com/eso/tools/crit-calculator'>Crit</a> calculators by "
    "Hyperioxes, built on a spreadsheet by SparkRip: the model behind the Pen and crit tab.",
    "The ESO community: documentation of the log format, and testing.",
)
GAME_ART = ("The ability icons, the trials' and arenas' art and the maps that come with this "
            "app are taken from the game's files, and the pictures of the trial bosses' rooms "
            "are drawn from its 3D models. They are &copy; ZeniMax Media Inc. and "
            "are not the property of this application.")

NO_DATA = "This build carries no dates for its game data."
COPIED_MS = 2000
ICON_PX = 64
WIDTH_PX, HEIGHT_PX = 520, 340   # at 100% text
SCREEN_SHARE = 0.9               # the most of the screen it opens at, as Settings

SETTINGS_HREF = "esolog:settings"
NOTES_HREF = "esolog:notes"
TO_SETTINGS = "settings"         # AboutDialog.after: open Settings


def credits_html() -> str:
    return (f"<p>{SPONSOR}</p><p>{GAME_ART}</p>"
            + "".join(f"<p>{line}</p>" for line in CREDITS))


def data_html(data) -> str:
    """The bundled game data's version and each table's date (issue #173),
    from data_staleness.data_stamps(): '' when the bundle carries none."""
    game_version, built, tables = data or ("", "", [])
    if not game_version and not tables:
        return ""
    page = ""
    if game_version:
        page = f"<p>Built for game version {html.escape(short_version(game_version))}"
        page += (f" on {html.escape(built)}" if built else "") + ".</p>"
    rows = "".join(f"<tr><td>{html.escape(name)}</td><td>{html.escape(date)}</td></tr>"
                   for name, date in tables)
    return page + (f"<table cellpadding='3'>{rows}</table>" if rows else "")


def channel_name(channel: str) -> str:
    return next(name for key, name, _offers in CHANNEL_CHOICES if key == channel)


def _clock(when: float, now: float) -> str:
    """'at 20:14', with the day when that is not today: the app can stay
    open for days, and offline for some of them."""
    then = time.localtime(when)
    at = f"at {then.tm_hour:02d}:{then.tm_min:02d}"
    if then[:3] == time.localtime(now)[:3]:
        return at
    day = format_release_date(f"{then.tm_year:04d}-{then.tm_mon:02d}-{then.tm_mday:02d}")
    return f"on {day} {at}"


def update_headline(state, now: float) -> str:
    """The update line's first sentence, plain text: the poller's state
    (gui.update_poller.UpdateState) at *now*."""
    if state.downloading:
        return f"Downloading {state.downloading}…"
    if state.checking:
        return "Checking…"
    if state.limited_until:
        # Up to the minute after, when a check is sure to be let through
        until = _clock(state.limited_until + 59, now).removeprefix("at ").removeprefix("on ")
        return f"GitHub takes no more checks from this address until {until}."
    if state.failed:
        return "Could not check with GitHub."
    if state.found is not None:
        released = format_release_date(state.found.published)
        text = f"{state.found.version} is available" + (f", released {released}." if released else ".")
        return text + (" You chose not to be shown it." if state.skipped else "")
    if state.checked_at is None:
        return "Not checked yet."
    return f"No newer release on the {channel_name(state.channel)} channel."


def update_detail(state, now: float) -> str:
    """The second line, HTML: when the last good check was, the channel,
    and the way to change it."""
    parts = []
    if state.checked_at is not None:
        stale = state.checking or state.failed or state.limited_until
        parts.append(f"{'Last checked' if stale else 'Checked'} {_clock(state.checked_at, now)}.")
    channel = channel_name(state.channel)
    parts.append(f"Channel: {channel}." if state.automatic
                 else f"Automatic checks are off (channel: {channel}).")
    parts.append(f"<a href='{SETTINGS_HREF}'>Change in Settings</a>")
    return " ".join(parts)


def details_text(version: str, state, data) -> str:
    """What a bug report needs, for the clipboard. The system comes from
    QSysInfo, which is asked for nothing that names the computer or its
    user, and no path is given."""
    lines = [f"ESO Log Tail {version}"]
    if state is not None:
        lines.append(f"Update channel: {channel_name(state.channel)}, automatic checks "
                     f"{'on' if state.automatic else 'off'}")
    lines.append(f"System: {QSysInfo.prettyProductName()} "
                 f"({QSysInfo.kernelVersion()}, {QSysInfo.currentCpuArchitecture()})")
    game_version, built, _tables = data
    if game_version:
        lines.append(f"Game data: {short_version(game_version)}" + (f", built {built}" if built else ""))
    return "\n".join(lines)


class LinkLabel(QLabel):
    """A label whose links Tab steps through and Enter opens. Qt's own gives
    the first Tab to the label with no link chosen, and passes Enter on from
    there to the dialog, whose default button closes it (PySide6 6.12.1).
    Here that Tab, or Shift+Tab, goes on to the first link, or the last, and
    Enter with no link chosen does nothing: the focus is also here while
    Check is greyed, when a second Enter must not close About.

    setText forgets the link Tab had chosen, so redraw() chooses it again:
    the update line is drawn anew by every check the schedule makes."""

    def __init__(self, text: str = "", external: bool = True):
        super().__init__(text)
        self.setTextFormat(Qt.RichText)
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.setOpenExternalLinks(external)

    def redraw(self, text: str) -> None:
        """New text for a label of one link, kept chosen if it was."""
        if text == self.text():
            return
        chosen = (self.hasFocus() and self.hasSelectedText()
                  and f">{self.selectedText()}</a>" in self.text())
        self.setText(text)
        if chosen:
            # From the start of the new text, which Qt takes over only when
            # asked about it: until then it would go on from the old link
            self.setSelection(0, 0)
            self.focusNextPrevChild(True)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        if event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason):
            self.focusNextPrevChild(event.reason() == Qt.TabFocusReason)

    def keyPressEvent(self, event) -> None:
        super().keyPressEvent(event)
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            event.accept()


class AboutDialog(QDialog):
    """*poller* is the window's UpdatePoller; without one there is no update
    line. *has_installer*: an update is installed from here (Windows), not
    fetched from its page. Once closed, ``after`` says what the window is to
    do: install an update_check.UpdateInfo, TO_SETTINGS, or None."""

    skip_requested = Signal(str)   # from the release notes: never show this version

    def __init__(self, version: str, poller=None, has_installer: bool = False,
                 dark: bool = False, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About ESO Log Tail")
        self.version = version
        self.after = None
        self._poller = poller
        self._focus_lent = False   # the update line has the greyed Check's focus
        self._has_installer = has_installer
        self._dark = dark
        self._data = data_stamps()
        layout = QVBoxLayout(self)

        head = QHBoxLayout()
        icon = self.windowIcon().pixmap(QSize(ICON_PX, ICON_PX), self.devicePixelRatio())
        if not icon.isNull():
            picture = QLabel()
            picture.setPixmap(icon)
            head.addWidget(picture, 0, Qt.AlignTop)
        self.title = QLabel(f"<h3 style='margin:0'>ESO Log Tail {version}</h3>{TAGLINE}")
        self.title.setTextFormat(Qt.RichText)
        self.title.setWordWrap(True)
        # To copy with the mouse; the keyboard has Copy details
        self.title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # A label of its own, whose link Tab reaches
        self.home_link = LinkLabel(f"<a href='https://{HOME_PAGE}/'>{HOME_PAGE}</a>")
        name = QVBoxLayout()
        name.setSpacing(0)
        name.addWidget(self.title)
        name.addWidget(self.home_link)
        name.addStretch(1)
        head.addLayout(name, 1)
        layout.addLayout(head)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._about_page(), "About")
        self.credits = self._browser(credits_html(), "Credits")
        self.tabs.addTab(self.credits, "Credits")
        self.game_data = self._browser(data_html(self._data) or NO_DATA, "Game data")
        self.tabs.addTab(self.game_data, "Game data")
        layout.addWidget(self.tabs, 1)

        foot = QHBoxLayout()
        self.changes_button = QPushButton("Recent changes…")
        self.changes_button.clicked.connect(self._show_changes)
        foot.addWidget(self.changes_button)
        self.copy_button = QPushButton("Copy details")
        self.copy_button.setToolTip("Version, update channel, system and game data version, "
                                    "for a bug report")
        self.copy_button.clicked.connect(self._copy_details)
        foot.addWidget(self.copy_button)
        self._copied = QTimer(self)
        self._copied.setSingleShot(True)
        self._copied.timeout.connect(self._copied_shown)
        foot.addStretch(1)
        self.close_button = QPushButton("Close")
        self.close_button.setDefault(True)
        self.close_button.clicked.connect(self.reject)
        foot.addWidget(self.close_button)
        layout.addLayout(foot)

        # A rate limit ends with no word from the poller
        self._limit = QTimer(self)
        self._limit.setSingleShot(True)
        self._limit.timeout.connect(self._refresh)
        if poller is not None:
            poller.state_changed.connect(self._refresh)
            # A download begun from the toolbar can end while About is open:
            # the app then closes for the installer, and About with it
            poller.update_ready.connect(self.reject)
            self._refresh()
        self._fit_to_screen()
        self.close_button.setFocus()

    # ---- the pages ----

    def _about_page(self) -> QScrollArea:
        body = QWidget()
        layout = QVBoxLayout(body)
        self.update_box = QWidget()
        box = QVBoxLayout(self.update_box)
        box.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.update_line = LinkLabel(external=False)
        self.update_line.linkActivated.connect(self._on_link)
        row.addWidget(self.update_line, 1)
        self.check_button = QPushButton("Check for updates")
        self.check_button.clicked.connect(self._check)
        row.addWidget(self.check_button, 0, Qt.AlignTop)
        box.addLayout(row)
        self.found_row = QWidget()
        found = QHBoxLayout(self.found_row)
        found.setContentsMargins(0, 0, 0, 0)
        self.update_button = QPushButton()
        self.update_button.clicked.connect(self._update)
        found.addWidget(self.update_button)
        self.notes_link = LinkLabel(f"<a href='{NOTES_HREF}'>Release notes</a>", external=False)
        self.notes_link.linkActivated.connect(self._on_link)
        found.addWidget(self.notes_link, 1)
        box.addWidget(self.found_row)
        self.update_box.setVisible(self._poller is not None)
        layout.addWidget(self.update_box)
        self.links = LinkLabel(
            f"<a href='{GUIDE_URL}'>User guide</a> · <a href='{ISSUES_URL}'>Report a problem</a> · "
            f"<a href='{REPO_URL}'>Project page</a> · <a href='{LICENSE_URL}'>License (MIT)</a>")
        layout.addWidget(self.links)
        layout.addStretch(1)
        notice = QLabel(NOTICE)
        notice.setTextFormat(Qt.RichText)
        notice.setWordWrap(True)
        layout.addWidget(notice)
        # As a page of Settings: the area takes no focus of its own
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.NoFrame)
        area.setFocusPolicy(Qt.NoFocus)
        area.setWidget(body)
        # The tab's own background, as on the other two pages: setWidget
        # turns the filling on
        body.setAutoFillBackground(False)
        area.viewport().setAutoFillBackground(False)
        return area

    @staticmethod
    def _browser(page: str, name: str) -> QTextBrowser:
        browser = QTextBrowser()
        browser.setFrameShape(QFrame.NoFrame)
        browser.setOpenExternalLinks(True)
        browser.setAccessibleName(name)
        browser.setHtml(page)
        return browser

    def _fit_to_screen(self) -> None:
        width, height = scaled_px(WIDTH_PX), scaled_px(HEIGHT_PX)
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            room = screen.availableGeometry()
            width = min(width, int(room.width() * SCREEN_SHARE))
            height = min(height, int(room.height() * SCREEN_SHARE))
        self.resize(width, height)

    # ---- updates ----

    @Slot()
    def _refresh(self) -> None:
        """Draw the poller's state."""
        state, now = self._poller.state(), time.time()
        headline = update_headline(state, now)
        self.update_line.redraw(f"<b>{html.escape(headline)}</b><br>{update_detail(state, now)}")
        self.check_button.setAccessibleDescription(headline)
        self._grey_check(bool(state.checking or state.downloading or state.limited_until))
        self._limit.stop()
        if state.limited_until:
            self._limit.start(max(1000, int((state.limited_until - now) * 1000) + 1000))
        self.found_row.setVisible(state.found is not None)
        if state.found is not None:
            version = state.found.version
            self.update_button.setText(f"Update to {version}" if self._has_installer
                                       else f"Get {version}")
            self.update_button.setToolTip(
                "Download and install it now: the app closes for the installer and comes "
                "back when it is done" if self._has_installer
                else "Open the release page, to download it")
            self.update_button.setEnabled(not state.busy)

    def _grey_check(self, grey: bool) -> None:
        """Grey Check, or light it again, and keep the focus near it (see
        the module's docstring)."""
        if grey == (not self.check_button.isEnabled()):
            return
        if grey:
            if self.check_button.hasFocus():
                self._focus_lent = True
                self.update_line.setFocus()
            self.check_button.setEnabled(False)
            return
        self.check_button.setEnabled(True)
        if self._focus_lent and self.update_line.hasFocus():
            self.check_button.setFocus()
        self._focus_lent = False

    @Slot()
    def _check(self) -> None:
        self._poller.check_now()

    @Slot()
    def _update(self) -> None:
        self.after = self._poller.state().found
        self.accept()

    @Slot(str)
    def _on_link(self, href: str) -> None:
        if href == SETTINGS_HREF:
            self.after = TO_SETTINGS
            self.accept()
        elif href == NOTES_HREF:
            info = self._poller.state().found
            if info is not None:
                from gui.update_popup import UpdateNotesPopup
                popup = UpdateNotesPopup(info, self.version, self._dark, self)
                popup.skip_requested.connect(self.skip_requested)
                # Under the link, not at the pointer, which the keyboard
                # leaves anywhere
                popup.show_at(self.notes_link.mapToGlobal(
                    QPoint(0, self.notes_link.height())))

    # ---- the buttons under the tabs ----

    @Slot()
    def _show_changes(self) -> None:
        from gui.changes_dialog import show_changes
        show_changes(self, self.version)

    @Slot()
    def _copy_details(self) -> None:
        state = self._poller.state() if self._poller is not None else None
        QGuiApplication.clipboard().setText(details_text(self.version, state, self._data))
        self.copy_button.setMinimumWidth(self.copy_button.width())
        self.copy_button.setText("Copied")
        self._copied.start(COPIED_MS)

    @Slot()
    def _copied_shown(self) -> None:
        self.copy_button.setText("Copy details")


def show_about(parent, version: str, poller, has_installer: bool, dark: bool, on_skip):
    """About, modal over *parent*; returns the dialog's ``after``. Freed once
    closed, on this thread (gui.changes_dialog.show_changes has why).
    *on_skip* takes a version the user asks not to be shown again."""
    dialog = AboutDialog(version, poller, has_installer, dark, parent)
    dialog.skip_requested.connect(on_skip)
    try:
        dialog.exec()
        return dialog.after
    finally:
        dialog.deleteLater()
