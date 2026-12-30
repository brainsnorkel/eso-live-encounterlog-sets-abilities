"""
Fight detail pane: a QTextBrowser that serves the bundled ability icons to the
rendered HTML (``icon:<stem>`` image URLs), shows an ability's name while an
icon is hovered, and opens ESO-Hub links in the system browser.

Links never navigate the document itself: every click is routed through
anchorClicked, and only http(s) targets are opened externally. A click on a
player's death-recap button is announced through death_recap_requested, a
click on a player's name, or on the '?' after a lone Class Mastery,
through build_requested, a click on their dps
figure through damage_requested, a click on the header's group dps figure
through graph_requested, a click on a player's build-issues (i) through
issues_requested, a click on a player's pen/crit token through
pen_crit_requested, a click on a healer's healing token through
healing_done_requested (issue #242), a click on a death's Positions link through
positions_requested (a moment of the fight, issue #214) and on the
header's through fight_positions_requested.

A player's name and dps figure look like plain text (the dps figures carry
a small glyph that says they can be clicked, see gui.glyphs; the names do
not), so the pane shows they can be clicked while the pointer is over them:
the text is underlined in the link color (see _show_hover_cue). The glyphs
are images the page asks for by URL, served by loadResource like the icons,
and so are the pixelated stand-ins the Hide names switch puts in place of
other players' names (``mask:`` URLs, see gui.name_mask) and the bars
against the cap (``capbar:`` URLs, see gui.cap_bar), which the window gives
the view before the page (set_cap_bars). The role icons are such images too
(``role:`` URLs, see gui.role_icons).

An image is no text, and other programs cannot load its address. So a
selection taken off the page (the context menu's Copy, Ctrl+Insert, a drag)
has the letter of each role icon and the word of each class icon in its place
(createMimeDataFromSelection): what the icon took the place of on the page
(issues #556 and #509).

Design: a screen reader reads a QTextBrowser's text, where every image is
U+FFFC; Qt keeps an image's alt attribute but never reads it out. So the
view gives its accessible description the page's text with each image
replaced by its alt text (an ability icon on a bar says the ability, a
glyph what it opens, a hidden name 'hidden name'; an icon beside its own
name has alt="" and says nothing), rebuilt whenever the page changes
(issue #77). The taunt ring's pulse stops, at its plain phase, while
Reduce motion is on (set_reduce_motion).

A page can have an instance's art across its top (set_art, issue #249;
gui.instance_art has the design): the view paints the strip on its viewport
before the page, at the page's own place, so it scrolls with the text, is
as wide as the viewport at any width, and is no part of the page: a
screen reader meets nothing of it. The page leaves the room
(instance_art.STRIP_SPACE, gui.instance_render), with a paragraph that
holds one no-break space, which is in the page's text. The art is asked for before each page that has it:
a page set without the asking has none, so no later page can be drawn over
a strip left behind.
"""

import re
import weakref

from contextlib import contextmanager
from typing import Callable, Dict, List, Optional

from PySide6.QtCore import QEvent, QMimeData, QRect, Qt, QTimer, QUrl, QUrlQuery, Signal
from PySide6.QtGui import (
    QColor, QCursor, QDesktopServices, QPainter, QPalette, QTextCharFormat, QTextCursor,
    QTextDocument, QTextFormat,
)
from PySide6.QtWidgets import QTextBrowser, QTextEdit, QToolTip
from shiboken6 import isValid

from gui import class_icons, instance_art, player_icons, role_icons
from gui.activity_render import SETTINGS_HREF, activity_action_from_href, review_index_from_href
from gui.cap_bar import BAR_SCHEME, CapBar, bar_image
from gui.death_render import (
    FIGHT_DEATHS_HREF, FIGHT_POSITIONS_HREF, RECAP_HREF, events_from_href, positions_from_href,
    recap_from_href,
    unit_from_href,
)
from gui.fight_render import (
    BANNER_HREF, BUILD_HREF, DAMAGE_HREF, GLYPH_SCHEME, GRAPH_HREF, MASTERY_HREF, build_unit_from_href,
    damage_unit_from_href, healing_done_unit_from_href, healing_unit_from_href,
    issues_unit_from_href, mastery_unit_from_href,
    pen_crit_unit_from_href, split_from_href, taken_unit_from_href,
)
from gui.glyphs import glyph_image
from gui.icon_cache import PULSE_STEPS, IconCache
from gui.instance_render import (
    INSTANCE_COPY_HREF,
    INSTANCE_COPY_PLAIN_HREF,
    PLAYER_HREF,
    fight_from_href,
    player_from_href,
)
from gui.name_mask import MASK_SCHEME, mask_image, mask_request
from gui.plain_text import blank_resource
from gui.summary_render import summary_from_href

ICON_SCHEME = "icon"
_RING_QUERY = "ring"  # icon:<stem>?ring=<rrggbb> asks for the icon ringed in that color
_RINGED = re.compile(rf'{ICON_SCHEME}:[^"?]+\?{_RING_QUERY}=[0-9A-Fa-f]{{6}}')
PULSE_INTERVAL_MS = 150  # a glow cycle is PULSE_STEPS of these: about a breath
HOLD_MS = 500  # how long a place put back is held while Qt lays the page out (see __init__)
_ALT_PROPERTY = getattr(QTextFormat.Property, "ImageAltText", 0x5002)  # an <img>'s alt
# The links whose picture took the place of what follows in the address: 'T', 'DK'
_WORD_HREFS = (role_icons.ROLE_HREF, class_icons.CLASS_HREF)
_reduce_motion = False  # Settings → Display → Reduce motion
# Every view, for set_reduce_motion: some may be a closed window's, deleted by
# Qt and not yet collected by Python
_views = weakref.WeakSet()


def set_reduce_motion(on: bool) -> None:
    """Reduce motion on or off for every view: on, a pulsing taunt ring
    stops at its plain phase and no new pulse starts; off, the rings on
    show pulse again."""
    global _reduce_motion
    _reduce_motion = bool(on)
    player_icons.set_still(on)
    for view in filter(isValid, list(_views)):
        if _reduce_motion:
            view._still()
        else:
            view._run_pulse()


def reduce_motion() -> bool:
    return _reduce_motion


def _query_color(url: QUrl, key: str) -> str | None:
    """'#rrggbb' when the URL's query gives *key* as six hex digits, else None."""
    value = QUrlQuery(url).queryItemValue(key)
    if len(value) == 6 and all(c in "0123456789abcdefABCDEF" for c in value):
        return f"#{value}"
    return None


def _ring_color(url: QUrl) -> Optional[str]:
    """'#rrggbb' when an icon URL asks for a ring (the fight render marks
    the abilities a player taunted with that way), else None."""
    return _query_color(url, _RING_QUERY)


def _glyph(url: QUrl, dpr: float):
    """The link glyph a glyph:<kind>?color=rrggbb&px=<n> URL asks for (see
    gui.glyphs), or the role icon a role:<letter> one does (gui.role_icons),
    drawn at device pixel ratio *dpr*; None for a bad URL."""
    color = _query_color(url, "color")
    try:
        px = int(QUrlQuery(url).queryItemValue("px") or 0)
    except ValueError:
        return None
    if color is None or px <= 0:
        return None
    if url.scheme() == role_icons.SCHEME:
        return role_icons.image(url.path(), color, px, dpr, _query_color(url, "on"))
    return glyph_image(url.path(), color, px, dpr)


def _found(selection: QTextEdit.ExtraSelection) -> QTextEdit.ExtraSelection:
    """A search's highlight, a role icon's drawn anew in its two colours.
    Qt lays a highlight over a picture, half see-through, and under the
    search's amber an icon in its role's colour came to 1.8:1 to 2.1:1 (dark
    1.2:1 to 1.5:1)."""
    look = selection.cursor.charFormat()
    url = QUrl(look.toImageFormat().name()) if look.isImageFormat() else QUrl()
    if url.scheme() == role_icons.SCHEME:
        ink, ground = selection.format.foreground().color(), selection.format.background().color()
        drawn = QTextCharFormat()   # with no background, which Qt would lay over it
        drawn.setForeground(ink)
        drawn.setProperty(QTextFormat.Property.ImageName, role_icons.address(
            url.path(), ink.name(), int(QUrlQuery(url).queryItemValue("px")), ground.name()))
        selection.format = drawn
    return selection


class FightView(QTextBrowser):

    death_recap_requested = Signal(str)  # unit id of the player who died
    build_requested = Signal(str)  # unit id of the player whose name was clicked
    damage_requested = Signal(str)  # unit id of the player whose dps figure was clicked
    graph_requested = Signal()  # the header's group dps figure was clicked
    fight_deaths_requested = Signal()  # the header's Deaths N: the fight's Deaths tab (issue #196)
    issues_requested = Signal(str)  # unit id of the player whose (i) was clicked
    pen_crit_requested = Signal(str)  # unit id of the player whose pen/crit token was clicked
    taken_requested = Signal(str)  # unit id of the player whose damage-taken shield was clicked
    # unit id of the player whose healing received line was clicked, on their
    # damage taken page (issue #196)
    healing_requested = Signal(str)
    # unit id of the player whose healing token was clicked: their Healing
    # done tab (issue #242)
    healing_done_requested = Signal(str)
    # unit id and number from 1 of one death, in a list of a fight's deaths
    # (issue #196)
    recap_requested = Signal(str, int)
    # A moment of the fight in the positions window (issue #214): the key of
    # the unit to select ('' for none) and ms into the fight; and the fight
    # header's Positions, which opens at the fight's own moment
    positions_requested = Signal(str, int)
    # A death's Events link: the player's unit id and the moment, in ms
    # into the fight (issue #214)
    events_requested = Signal(str, int)
    fight_positions_requested = Signal()
    # A link of the summary under a solo or duo fight (gui.summary_render):
    # what to open, and the player's unit id
    summary_requested = Signal(str, str)
    # 'open', 'save' or 'copy': the run's score banner (issue #167); 'choose':
    # the pictures to choose it from (banner_choices)
    banner_requested = Signal(str)
    # A split log listed beside a run's result: its place in the list the
    # page was drawn with, and 'open' or 'copy' (issue #194)
    split_requested = Signal(int, str)
    # The empty pane's links (gui.activity_render, issue #191): 'show' or
    # 'hide' the recent activity; a file's place in it to open for review;
    # and Settings, where the log's place is set (issue #635)
    activity_requested = Signal(str)
    review_requested = Signal(int)
    settings_requested = Signal()
    # The Instance page's links (gui.instance_render, issue #196): a pull,
    # by its place in the list the page was drawn from; a player, by the
    # place of the fight to open them on and their unit id there; Copy this
    # instance, True for its plain text form (session_recap)
    fight_requested = Signal(int)
    player_requested = Signal(int, str)
    instance_copy_requested = Signal(bool)
    # The page is another width than it was (page_width) or its text another
    # size, for a window whose page has pictures drawn to them
    page_fit_changed = Signal()
    # The page's room changed, its height too, or its text's size: a page cut
    # to fit (fits) may have another length now
    room_changed = Signal()

    def __init__(self, parent=None, icons: Optional[IconCache] = None,
                 open_external: Optional[Callable[[QUrl], bool]] = None):
        super().__init__(parent)
        self.icons = icons if icons is not None else IconCache()
        self._open_external = open_external or QDesktopServices.openUrl
        self._tooltips: Dict[str, str] = {}
        self._anchor_names: Dict[str, str] = {}
        self._cap_bars: dict[str, CapBar] = {}
        self.current_tooltip = ""  # text shown for the hovered anchor, "" when none
        self._key_tip = False  # the text on show is a link's that Tab reached
        self.hovered_build_link = ""  # href of the name carrying the hover cue
        self._search_selections: List[QTextEdit.ExtraSelection] = []
        self._hover_selections: List[QTextEdit.ExtraSelection] = []
        self._link_hover_color: Optional[QColor] = None
        # Taunt marks pulse: the ringed icons on the page are redrawn at the
        # next glow phase on a timer (see _pulse_step)
        self._ring_urls: Dict[str, QUrl] = {}
        self._rings_at: list[tuple[int, int]] | None = None  # see _ring_rects
        self._pulse_phase = 0
        self._pulse = QTimer(self)
        self._pulse.setInterval(PULSE_INTERVAL_MS)
        self._pulse.timeout.connect(self._pulse_step)
        # Design: Steps after the page is laid out. restore_scroll and
        # open_at_anchor put the page where it should be now, and again in a
        # step on the next pass of the event loop. Qt lays a page out in
        # parts, the first in setHtml and the rest on its timer ticks after
        # that step, and until it is done the bar's range is an estimate
        # from the part laid out, short of the page's or past it. A scroll
        # put back stops at the estimate, so a build window redrawn at or
        # near its end landed up to 92 px short of where it was (97 of 940
        # redraws of real build pages, issue #196). So the place is held for
        # HOLD_MS: each change of the bar's range puts the page there again,
        # until it gets there, and the reader moving the page, with the
        # wheel, a key, the bar, Tab or the in-fight search, ends the hold at
        # once, so the page is never taken back from under them
        # (release_place). The step runs on a single-shot timer the
        # view owns, connected to the view's own method: deleted with the
        # view, the timer never fires at a dead one, and the connection
        # keeps nothing alive. The forms used before,
        # QTimer.singleShot(0, ...) with a bound method (restore_scroll) or
        # with a lambda holding the window (the build window's anchor
        # scroll), raised "Internal C++ object already deleted" when the
        # view was deleted first, and kept the view's Python wrapper, and the
        # lambda the window's too, alive until then;
        # QTimer.singleShot(0, view, method) does not raise but keeps the
        # method, and so the wrapper, alive (all probed on PySide6 6.12.0). A
        # new page drops the step and the hold of the one it replaces. A
        # redraw of the page while the step is to run or the place is held,
        # a second fight update in the same pass say, puts the page where
        # they were to put it, not where its bar is meanwhile (keeping_place).
        self._kept_scroll = 0
        self._kept_anchor = ""
        self._kept_link_top: int | None = None  # where keep_link_at put the Tab link
        self._own_step = False  # keeping_place's Tab step, not the reader's (_focus_link)
        self._key_link: tuple[int, int] | None = None  # what Tab's step selected (_tab_link)
        self._after_layout = QTimer(self)
        self._after_layout.setSingleShot(True)
        self._after_layout.setInterval(0)
        self._after_layout.timeout.connect(self._apply_after_layout)
        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.setInterval(HOLD_MS)
        self.verticalScrollBar().rangeChanged.connect(self._on_range_changed)
        self.verticalScrollBar().actionTriggered.connect(self._on_reader_scrolled)
        # The link Enter is activating, on the screen, while its signal is
        # handled (see keyPressEvent)
        self._key_link_rect: QRect | None = None
        # The link Tab had the focus on when the focus last left the page,
        # which Qt drops (see focusOutEvent)
        self._left_link = None
        # The zone whose art is across the top of the page on show, and the
        # one asked for the next page (set_art; see the module)
        self._art_zone = ""
        self._next_art = ""
        _views.add(self)
        # The players' icons on the page, by their addresses, and the frame
        # each moving one was last drawn at (_icons_step)
        self._faces: dict[str, player_icons.Face] = {}
        self._frames: dict[str, int] = {}
        self._icons_at: int | None = None  # where in the text the first one is
        self._icons_clock = QTimer(self)
        self._icons_clock.setInterval(player_icons.PERIOD_MS)
        self._icons_clock.timeout.connect(self._icons_step)
        # What a screen reader is given in place of the images (see above),
        # after a lead line of the window's (set_accessible_lead)
        self._accessible_lead = ""
        self.textChanged.connect(self._update_accessible_text)
        # Never load a clicked link into the pane; anchorClicked still fires
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.highlighted.connect(self._on_highlighted)
        self.anchorClicked.connect(self._on_anchor_clicked)

    def set_tooltips(self, tooltips: Dict[str, str]) -> None:
        """Hover text per anchor href (as rendered by fight_render)."""
        self._tooltips = dict(tooltips or {})

    def set_anchor_names(self, names: Dict[str, str]) -> None:
        """Plain ability name per anchor href, so searches can match icons."""
        self._anchor_names = dict(names or {})

    def set_cap_bars(self, bars: dict[str, CapBar]) -> None:
        """The bars against the cap of the page about to be set, by the key
        its addresses name them with (gui.cap_bar)."""
        self._cap_bars = dict(bars or {})

    def cap_bars(self) -> dict[str, CapBar]:
        return dict(self._cap_bars)

    def page_width(self) -> int:
        """The width the page's text has, in logical pixels."""
        return self.viewport().width() - 2 * round(self.document().documentMargin())

    def set_link_hover_color(self, color) -> None:
        """Color of a hovered player name (the theme's link color); the
        palette's link color when never set."""
        self._link_hover_color = QColor(color) if color else None

    def set_search_selections(self, selections) -> None:
        """The in-fight search's highlights. They are applied together with
        the hover cue: use this rather than setExtraSelections."""
        self._search_selections = [_found(selection) for selection in selections or []]
        self._apply_selections()

    def createMimeDataFromSelection(self) -> QMimeData:
        """The selection as another program gets it, each role or class
        icon as the letter or word it took the place of (see the module)."""
        page = QTextDocument()
        QTextCursor(page).insertFragment(self.textCursor().selection())
        picture, changed = page.find("\ufffc"), False
        while not picture.isNull():
            href = picture.charFormat().anchorHref()
            word = next((href[len(h):] for h in _WORD_HREFS if href.startswith(h)), "")
            if word:
                picture.insertText(word, QTextCharFormat())
                changed = True
            picture = page.find("\ufffc", picture)
        if not changed:
            return super().createMimeDataFromSelection()
        everything = QTextCursor(page)
        everything.select(QTextCursor.Document)
        data = QMimeData()
        data.setText(everything.selection().toPlainText())
        data.setHtml(everything.selection().toHtml())
        return data

    def setHtml(self, text: str) -> None:
        self._hide_key_tip()  # its link is going with the page
        # Selections point into the document being replaced
        self._search_selections = []
        self._hover_selections = []
        self.hovered_build_link = ""
        self.setExtraSelections([])
        # Read off the page, as the players' icons are below; a page with
        # rings again goes on at the phase the last one was at
        self._ring_urls = {address: QUrl(address) for address in _RINGED.findall(text)
                           if self.icons.has(QUrl(address).path())}
        self._rings_at = None
        if _reduce_motion or not self._ring_urls:
            self._pulse_phase = 0
        self._draw_rings()
        # A scroll still to be put back belongs to the page being replaced,
        # and so do the link Tab reached (keeping_place gives it back) and
        # a link to give back (give_link_back)
        self._after_layout.stop()
        self._hold.stop()
        self._key_link = None
        self._left_link = None
        # The art asked for this page, or none (see the module)
        self._art_zone, self._next_art = self._next_art, ""
        # Read off the page: a picture _icons_step gave the last page is
        # kept by Qt, so loadResource is not asked for it again
        self._faces = player_icons.faces_in(text)
        self._frames = {}
        self._icons_at = None
        super().setHtml(text)
        self._run_pulse()
        self._run_icons()

    def clear(self) -> None:
        self._art_zone = self._next_art = ""  # an empty page has no art
        self._ring_urls = {}
        self._pulse_phase = 0
        self._run_pulse()
        self._faces = {}
        self._run_icons()
        super().clear()

    def set_art(self, zone) -> None:
        """The instance whose art goes across the top of the NEXT page set
        (instance_art.zone_with_art gives *zone*; '' for none). The page
        must leave instance_art.STRIP_SPACE px above its first line."""
        self._next_art = str(zone or "")

    def art_rect(self) -> QRect:
        """Where the page's art is painted, in the viewport: at the page's
        top, inside its margin, as wide as the viewport, moving with the
        scroll bars. Empty when the page has none."""
        if not self._art_zone:
            return QRect()
        margin = round(self.document().documentMargin())
        return QRect(margin - self.horizontalScrollBar().value(),
                     margin - self.verticalScrollBar().value(),
                     self.viewport().width() - 2 * margin, instance_art.STRIP_HEIGHT)

    def paintEvent(self, event) -> None:
        rect = self.art_rect()
        if rect.width() > 0 and rect.intersects(event.rect()):
            painter = QPainter(self.viewport())
            instance_art.paint_strip(painter, self._art_zone, rect)
            painter.end()
        super().paintEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._art_zone:
            # The strip is cut to the page's width
            self.viewport().update()
        if event.size().width() != event.oldSize().width():
            self.page_fit_changed.emit()
        if event.size() != event.oldSize():
            self.room_changed.emit()

    def fits(self) -> bool:
        """Whether the whole page shows without a scroll bar."""
        return self._page_height() <= self.maximumViewportSize().height()

    def _page_height(self) -> float:
        """The page's height at the width it has without a scroll bar: with
        the last page's bar still there the text is narrower, and the
        answer would depend on the fight shown before."""
        document = self.document()
        width = document.textWidth()
        document.setTextWidth(self.maximumViewportSize().width())
        height = document.size().height()
        document.setTextWidth(width)
        return height

    def set_html_to_fit(self, page: str, endings: list[str]) -> None:
        """Show *page* followed by the first of *endings* with which it
        fits the pane, the last when none does.

        Each ending is measured alone first, in a document of its own:
        putting all six of a page's endings on the pane took 290 ms, the
        page laid out three times for each. The one chosen is then checked
        with the page, as the margin where the two meet can differ. A page
        with art (set_art) is not for here: the art is for one setHtml."""
        self.setHtml(page)
        if not endings:
            return
        own = self.document()
        left = self.maximumViewportSize().height() - self._page_height()
        alone = QTextDocument()
        alone.setDefaultFont(own.defaultFont())
        alone.setDocumentMargin(0)
        alone.setTextWidth(self.maximumViewportSize().width() - 2 * own.documentMargin())
        for ending in endings[:-1]:
            alone.setHtml(ending)
            if alone.size().height() <= left:
                self.setHtml(page + ending)
                if self.fits():
                    return
        self.setHtml(page + endings[-1])

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.FontChange:
            self.page_fit_changed.emit()  # Ctrl and the mouse wheel zoom the view this way
            self.room_changed.emit()

    def _apply_selections(self) -> None:
        self.setExtraSelections(self._search_selections + self._hover_selections)

    def restore_scroll(self, value: int) -> None:
        """Put the vertical scroll back at *value* after a setHtml that
        redrew the page the reader was looking at (a flip of the Hide names
        switch, a theme change, its fight changing in place): now, in the
        step after layout, and at each change of the bar's range while the
        place is held (see __init__)."""
        self._kept_anchor = ""
        self._kept_link_top = None
        self._kept_scroll = int(value)
        self.verticalScrollBar().setValue(self._kept_scroll)
        self._after_layout.start()
        self._hold.start()

    def open_at_anchor(self, name: str) -> None:
        """Scroll the page just set to the anchor *name* (an <a name> before
        a heading, build_render.PEN_CRIT_ANCHOR say): now, in the step after
        layout, and at each change of the bar's range while the place is
        held (see __init__)."""
        self._kept_anchor = str(name)
        self._kept_link_top = None
        self.scrollToAnchor(self._kept_anchor)
        self._after_layout.start()
        self._hold.start()

    def release_place(self) -> None:
        """The reader has moved the page: the scroll or anchor kept for the
        last redraw is put back no more (see __init__). The wheel, a key or
        the bar end it here on their own (_on_reader_scrolled); Tab
        (focusNextPrevChild) and the in-fight search (MainWindow) move the
        page in ways the bar does not report, so they call this too (issue
        #199). Their move otherwise lasted only until a second redraw
        within HOLD_MS, which took the page back to the place still held."""
        self._after_layout.stop()
        self._hold.stop()

    def focusNextPrevChild(self, forward: bool) -> bool:
        # The reader's Tab or Shift+Tab, to the next link: their place from
        # now on. keeping_place's own step to the link it gives the focus
        # back to is not the reader's (_focus_link)
        if not self._own_step:
            self.release_place()
        moved = super().focusNextPrevChild(forward)
        # The link the step reached, or none when it left the page
        cursor = self.textCursor()
        self._key_link = ((cursor.selectionStart(), cursor.selectionEnd())
                          if cursor.hasSelection() else None)
        if not self._own_step:
            self._show_key_tip()
        return moved

    def _show_key_tip(self) -> None:
        """Design: Hover text from the keyboard. A link's hover text was the
        mouse's alone: Qt reports a hovered link (highlighted) and nothing
        for one Tab moves to, so a set's bonus lines, an ability's name
        behind its icon or a death's cause could not be read without a
        pointer. The reader's own Tab or Shift+Tab now shows the text of the
        link it lands on, just under the link's line, where the pointer may
        be anywhere; a link without text, or leaving the page, takes the
        last one away. Not the step keeping_place takes to give a link its
        focus back after a redraw: the page redraws on every live fight
        update, and the text would come back each time (issue #79).

        Qt takes a tooltip down on a mouse press, the wheel or a change of
        focus, but not on a key, so text shown for a key would stay over a
        page that scrolled or changed under it: it is taken down when the
        page is drawn anew, when the reader scrolls and when the focus
        leaves (_hide_key_tip)."""
        link = self._tab_link()
        text = self._tooltips.get(link[0]) if link else None
        self.current_tooltip = text or ""
        self._key_tip = bool(text)
        if text:
            rect = self.cursorRect(self._selection_start())
            QToolTip.showText(self.viewport().mapToGlobal(rect.bottomLeft()), text, self)
        else:
            QToolTip.hideText()

    def _hide_key_tip(self) -> None:
        """Take down the hover text Tab brought up, if it is still up."""
        if self._key_tip:
            self._key_tip = False
            self.current_tooltip = ""
            QToolTip.hideText()

    def mousePressEvent(self, event) -> None:
        # A click is not Tab: the link it selects is no link Tab reached
        # (_tab_link)
        self._key_link = None
        self._hide_key_tip()
        super().mousePressEvent(event)

    def link_top(self) -> int | None:
        """Where the link the reader reached with Tab is on the screen: the
        top of its line, in the viewport's coordinates. None when no link
        has Tab's focus, or the reader has it out of view."""
        if self._tab_link() is None:
            return None
        rect = self.cursorRect(self._selection_start())
        if rect.bottom() < 0 or rect.top() >= self.viewport().height():
            return None
        return rect.top()

    def keep_link_at(self, top: int) -> None:
        """Scroll the page so the link that has Tab's focus is at *top* on
        the screen (a viewport y), the whole of its line in view, and hold
        it there while Qt lays the page out (restore_scroll); nothing when
        no link has Tab's focus. See keeping_place."""
        if self._tab_link() is None:
            return
        rect = self.cursorRect(self._selection_start())
        top = max(0, min(int(top), self.viewport().height() - rect.height()))
        # The cursor rectangle is in the viewport, the bar's value the
        # viewport's offset into the page
        self.restore_scroll(max(0, rect.top() + self.verticalScrollBar().value() - top))
        self._kept_link_top = top

    def _selection_start(self) -> QTextCursor:
        """A cursor at the start of the text cursor's selection."""
        start = QTextCursor(self.textCursor())
        start.setPosition(start.selectionStart())
        return start

    @contextmanager
    def keeping_place(self):
        """Redraw the page the reader is looking at inside the with block,
        and put it back where it was: at the bar's position, or, while the
        step after the last drawing is still to run or its place is held,
        where they were to put it (its scroll or its anchor), since the bar
        is not there yet (see __init__). The with block is given where the
        text cursor was, for the in-fight search to find its place among its
        matches before the page is drawn again (MainWindow._search_place).

        A link the reader had reached with Tab has Tab's focus again, known
        by its href and its place among the page's links with that href (an
        ESO-Hub set link is on every player who wears the set, and a
        player's own links move when the fight ranks them anew), or none
        when the page no longer has it. Selecting it with setTextCursor
        would paint it as selected text, in the palette's highlight, where
        Tab draws a dotted frame round it; so Tab's own step is taken, which
        frames it: from the link before it, selected as Tab selects it, or,
        for the page's first link, from no selection, where Tab starts at
        the page's start. Never from a selection of the character before
        it: QTextCursor widens a selection that crosses into a table over
        the whole table, and a bar's first ability begins a table's first
        cell (the build card's in the pane, its bar's own in the build
        window), so Tab's search went on from the table's end, to the next
        link after it. The step is QTextBrowser.focusNextPrevChild, which
        moves the focus on to the next widget when its search finds no
        link, as it did then with none after the table. It cannot now: the
        step is taken only for a link the page has, with the links reachable
        from the keyboard, and from where that link is the next one the
        search finds, since _links reads the page's links as the search does
        (issue #196).

        A link the reader could see stays where they saw it on the screen
        (keep_link_at), and the page moves under it: a fight ranking its
        player anew moves the link down the page, and Hide names moves it
        too. Kept by the bar's position, the link was often scrolled out of
        sight, its focus frame with it, and Enter opened a link the reader
        could not see (issue #199). A new text size moves it before the page
        is redrawn, so MainWindow.set_text_size notes it first. A link the
        reader has scrolled out of view leaves the page at their scroll, as
        does a page with no link reached."""
        held = self._after_layout.isActive() or self._hold.isActive()
        if held:
            anchor, scroll = self._kept_anchor, self._kept_scroll
        else:
            anchor, scroll = "", self.verticalScrollBar().value()
        link = self._tab_link()
        if link is None:
            top = None
        elif held and self._kept_link_top is not None:
            top = self._kept_link_top  # the bar is not there yet
        else:
            top = self.link_top()
        yield self.textCursor().position()
        if link is not None:
            self._focus_link(*link)
        # After the link, which Tab's step scrolls into view
        if top is not None and self._tab_link() is not None:
            self.keep_link_at(top)
        elif anchor:
            self.open_at_anchor(anchor)
        else:
            self.restore_scroll(scroll)

    def _apply_after_layout(self) -> None:
        """Put the page at its kept scroll or anchor; once it is there, the
        bar's range having grown to let it, the hold ends (see __init__)."""
        bar = self.verticalScrollBar()
        if self._kept_anchor:
            self.scrollToAnchor(self._kept_anchor)
            # Hidden, the view only notes the anchor for its showEvent
            there = self.isVisible() and bar.value() < bar.maximum()
        else:
            bar.setValue(self._kept_scroll)
            there = bar.value() == self._kept_scroll
        if there:
            self._hold.stop()

    def _on_range_changed(self, _minimum, _maximum) -> None:
        # Qt has laid more of the page out (see __init__)
        if self._hold.isActive():
            self._apply_after_layout()

    def _on_reader_scrolled(self, _action) -> None:
        # The wheel, a key or the bar itself: the reader's place from now on
        self.release_place()
        self._hide_key_tip()  # its link has moved from under it

    def _links(self):
        """(href, start, end) of each link on the page, in document order,
        read as Tab's search reads them (QWidgetTextControl's
        findNextPrevAnchor), so the two agree on the links Tab reaches: a
        link starts at a fragment, text or image, that is an anchor with an
        href, and runs on, within its paragraph, over the fragments that are
        anchors to that href."""
        block = self.document().begin()
        while block.isValid():
            run = None  # [href, start, end] of the link being read
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                fmt = fragment.charFormat()
                end = fragment.position() + fragment.length()
                if run is not None and fmt.isAnchor() and fmt.anchorHref() == run[0]:
                    run[2] = end
                else:
                    if run is not None:
                        yield tuple(run)
                    # Tab's search starts a link at an anchor that has an
                    # href, even an empty one; an <a name> alone has none
                    run = ([fmt.anchorHref(), fragment.position(), end]
                           if fmt.isAnchor() and fmt.hasProperty(QTextFormat.AnchorHref) else None)
                it += 1
            if run is not None:
                yield tuple(run)
            block = block.next()

    def selection(self) -> tuple[int, int] | None:
        """The text the reader has selected, as its two ends, the one it was
        begun at first; None without any. Not a link Tab reached, which Qt
        selects too: keeping_place gives that back."""
        cursor = self.textCursor()
        if not cursor.hasSelection() or self._tab_link() is not None:
            return None
        return cursor.anchor(), cursor.position()

    def select(self, ends: tuple[int, int]) -> None:
        """Select the text between *ends* (selection), the page's place kept."""
        scroll = self.verticalScrollBar().value()
        cursor = self.textCursor()
        cursor.setPosition(ends[0])
        cursor.setPosition(ends[1], QTextCursor.KeepAnchor)
        self.setTextCursor(cursor)
        self.verticalScrollBar().setValue(scroll)

    def _tab_link(self):
        """The link Tab has the focus on, as (href, its place among the
        page's links with that href); None when no link is selected, or a
        click selected it.

        Qt selects a link clicked with the mouse as Tab selects one, framed
        the same way, and the selection stays when the window the click
        opens takes the focus. Taken for a link the reader reached with Tab,
        a clicked name was kept where it was on the screen when the fight
        ranked its players anew, and the pane scrolled down the page after
        it, 815 px in the review's probe, where v0.34.1 stayed at the top
        (issue #202). So only the selection Tab's own step made counts
        (focusNextPrevChild), the reader's Tab and Shift+Tab or
        keeping_place's, until a click or a new page."""
        cursor = self.textCursor()
        if not (cursor.hasSelection()
                and self.textInteractionFlags() & Qt.LinksAccessibleByKeyboard):
            return None
        place = (cursor.selectionStart(), cursor.selectionEnd())
        if place != self._key_link:
            return None
        seen = {}  # the links so far to each href
        for href, start, end in self._links():
            if (start, end) == place:
                return href, seen.get(href, 0)
            seen[href] = seen.get(href, 0) + 1
        return None

    def _focus_link(self, href: str, n: int) -> None:
        """Give Tab's focus to the page's link *n* (from 0) of those to
        *href*, as Tab gives it: Tab's step taken from the link before it,
        selected over its run as Tab selects it, or, for the page's first
        link, from no selection, where Tab starts at the page's start (see
        keeping_place); nothing when the page has fewer."""
        links = list(self._links())
        places = [i for i, (link, _start, _end) in enumerate(links) if link == href]
        if n >= len(places):
            return
        before = QTextCursor(self.document())
        if places[n]:
            _link, start, end = links[places[n] - 1]
            before.setPosition(start)
            before.setPosition(end, QTextCursor.KeepAnchor)
        self.setTextCursor(before)
        self._own_step = True
        try:
            self.focusNextPrevChild(True)
        finally:
            self._own_step = False

    def focusOutEvent(self, event) -> None:
        """Qt drops the link Tab has the focus on when the focus leaves the
        page, unless it leaves for another window or a popup; so it does as
        a tab widget hides the page. The link is kept here first, for the
        page's window to give back when the tab is shown again
        (give_link_back, issue #196)."""
        if event.reason() not in (Qt.ActiveWindowFocusReason, Qt.PopupFocusReason):
            self._left_link = self._tab_link()
        self._hide_key_tip()
        super().focusOutEvent(event)

    def give_link_back(self) -> None:
        """Give Tab's focus back to the link it had when the focus last left
        the page, the page staying where it is, which Tab's step would
        scroll to the link; nothing when there was none, when the page has
        a selection again, or when it was drawn anew since (setHtml). A
        redraw that keeps the page's place (keeping_place) keeps the link."""
        link, self._left_link = self._left_link, None
        if link is None or self.textCursor().hasSelection():
            return
        bar = self.verticalScrollBar()
        scroll = bar.value()
        self._focus_link(*link)
        bar.setValue(scroll)

    def keyPressEvent(self, event) -> None:
        """Enter on a link the reader moved to with Tab activates it inside
        this call: Qt emits anchorClicked from the key press. While that is
        handled, keyboard_link_rect says where the link is, so what it opens
        can open beside it rather than at the pointer, which may be anywhere
        (issue #196)."""
        cursor = self.textCursor()
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and cursor.hasSelection():
            # The cursor at the link's start: its left edge, its line. The
            # one at its end is on the next line when the link ends a
            # wrapped line
            start = QTextCursor(cursor)
            start.setPosition(cursor.selectionStart())
            rect = self.cursorRect(start)
            self._key_link_rect = QRect(self.viewport().mapToGlobal(rect.topLeft()), rect.size())
        try:
            super().keyPressEvent(event)
        finally:
            self._key_link_rect = None

    def keyboard_link_rect(self) -> QRect | None:
        """Where the link Enter is activating starts, as a rectangle on the
        screen (the text cursor's there: the link's left edge, the height of
        its line), while the link's signal is handled; None when a click
        activated it."""
        return self._key_link_rect

    def _text_anchor_cursor(self, href: str) -> Optional[QTextCursor]:
        """A cursor selecting the text of the anchor that leads to *href*
        (its first run in the document), None when there is none."""
        document = self.document()
        start = end = None
        block = document.begin()
        while block.isValid() and start is None:
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                fmt = fragment.charFormat()
                if (fmt.isAnchor() and not fmt.isImageFormat()
                        and fmt.anchorHref() == href):
                    if start is None:
                        start = fragment.position()
                    end = fragment.position() + fragment.length()
                elif start is not None:
                    break  # past the anchor's text
                it += 1
            block = block.next()
        if start is None:
            return None
        # Not the space that joins a dps figure to its glyph (fight_render
        # puts an &nbsp; between them so they wrap together)
        while end > start + 1 and document.characterAt(end - 1).isspace():
            end -= 1
        cursor = QTextCursor(document)
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.KeepAnchor)
        return cursor

    def _show_hover_cue(self, href: str) -> None:
        """Design: the hover cue. Underline the hovered player name or dps
        figure in the link color; any other target, or none, clears the cue.

        A name or dps figure keeps the look of plain text in the page (the
        figures carry a glyph beside them, see gui.glyphs; the names do not,
        since twelve underlined or blue names would be clutter). Qt rich text
        has no hover styling, and changing the document's own character
        format on hover would enter the undo stack, relayout the page and
        invalidate the cursors the in-fight search holds. So the cue is an
        extra selection: a format painted over a text range without touching
        the document. The search's highlights are extra selections too, and
        setting one list replaces the other, so the view owns both lists and
        applies their union. The selection covers the anchor's text and stops
        at its glyph, which is an image fragment of the same anchor; the
        glyph still triggers the cue and the tooltip, since the pointer on it
        is the pointer on the anchor.
        """
        selections = []
        if href.startswith((BUILD_HREF, DAMAGE_HREF, GRAPH_HREF, MASTERY_HREF, RECAP_HREF,
                            FIGHT_DEATHS_HREF, PLAYER_HREF)):
            cursor = self._text_anchor_cursor(href)
            if cursor is not None:
                cue = QTextCharFormat()
                cue.setFontUnderline(True)
                cue.setForeground(self._link_hover_color
                                  or self.palette().color(QPalette.Link))
                selection = QTextEdit.ExtraSelection()
                selection.cursor = cursor
                selection.format = cue
                selections.append(selection)
        self.hovered_build_link = href if selections else ""
        if selections or self._hover_selections:
            self._hover_selections = selections
            self._apply_selections()

    def anchor_matches(self, text: str) -> List[QTextCursor]:
        """A cursor selecting each icon whose ability name contains *text*
        (case-insensitive), in document order.

        Only image anchors are considered: a slot rendered as text is found
        by QTextDocument.find like any other text, so it is not duplicated.
        """
        needle = (text or "").casefold()
        matches: List[QTextCursor] = []
        if not needle or not self._anchor_names:
            return matches
        document = self.document()
        block = document.begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                fmt = fragment.charFormat()
                if fmt.isImageFormat() and fmt.isAnchor():
                    name = self._anchor_names.get(fmt.anchorHref(), "")
                    if needle in name.casefold():
                        cursor = QTextCursor(document)
                        cursor.setPosition(fragment.position())
                        cursor.setPosition(fragment.position() + fragment.length(),
                                           QTextCursor.KeepAnchor)
                        matches.append(cursor)
                it += 1
            block = block.next()
        return matches

    def loadResource(self, resource_type, name: QUrl):
        if resource_type == QTextDocument.ImageResource and name.scheme() == ICON_SCHEME:
            image = self.icons.image(name.path(), ring=_ring_color(name))
            if image is not None:
                return image
        if (resource_type == QTextDocument.ImageResource
                and name.scheme() in (GLYPH_SCHEME, role_icons.SCHEME)):
            image = _glyph(name, self.devicePixelRatioF())
            if image is not None:
                return image
        if resource_type == QTextDocument.ImageResource and name.scheme() == player_icons.SCHEME:
            face = player_icons.face_at(name.toString())
            if face is not None:
                return player_icons.image(face, self.devicePixelRatioF())
        if resource_type == QTextDocument.ImageResource and name.scheme() == MASK_SCHEME:
            # A hidden player name: the pixelated stand-in (gui.name_mask)
            # in this view's font family and at its device pixel ratio
            request = mask_request(name)
            if request is not None:
                image = mask_image(*request, self.font(), self.devicePixelRatioF())
                if image is not None:
                    return image
        if resource_type == QTextDocument.ImageResource and name.scheme() == BAR_SCHEME:
            image = bar_image(name, self._cap_bars, self.font(), self.devicePixelRatioF())
            if image is not None:
                return image
        # Not a picture the app draws, or one of its addresses that found
        # nothing: no file is read for it, and the answer is a blank, not
        # nothing, which would leave Qt to read the address as a file's
        # name, 'icon:x' too (gui.plain_text has the measurements)
        return blank_resource(resource_type)

    def set_accessible_lead(self, text: str) -> None:
        """A line a screen reader hears before the page (accessible_text):
        the fight, on the player window's pages, whose header names it
        outside the page (issue #196)."""
        self._accessible_lead = str(text or "")
        self._update_accessible_text()

    def accessible_text(self) -> str:
        """The page as a screen reader should hear it: its text, each
        image replaced by its alt text, one line per paragraph or cell,
        after the lead line when there is one (set_accessible_lead)."""
        lines = [self._accessible_lead] if self._accessible_lead else []
        block = self.document().begin()
        while block.isValid():
            pieces = []
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                fmt = fragment.charFormat()
                if fmt.isImageFormat():
                    alt = fmt.property(_ALT_PROPERTY)
                    if alt:
                        pieces.append(f" {alt} ")
                else:
                    pieces.append(fragment.text().replace("\ufffc", ""))
                it += 1
            line = " ".join("".join(pieces).split())
            if line:
                lines.append(line)
            block = block.next()
        return "\n".join(lines)

    def _update_accessible_text(self) -> None:
        self.setAccessibleDescription(self.accessible_text())

    def _still(self) -> None:
        """Stop the pulse with every ringed icon at its plain phase."""
        self._pulse_phase = 0
        self._run_pulse()
        self._draw_rings()
        self.viewport().update()

    def _run_pulse(self) -> None:
        """The pulse runs while the view is shown, its page has a ringed
        icon and Reduce motion is off."""
        if self.isVisible() and self._ring_urls and not _reduce_motion:
            if not self._pulse.isActive():
                self._pulse.start()
        else:
            self._pulse.stop()

    def _draw_rings(self) -> None:
        """Every ringed icon of the page given to the document at the phase
        the glow is at."""
        document = self.document()
        for url in self._ring_urls.values():
            image = self.icons.image(url.path(), ring=_ring_color(url),
                                     phase=self._pulse_phase / PULSE_STEPS)
            if image is not None:
                document.addResource(QTextDocument.ImageResource, url, image)

    def _pulse_step(self) -> None:
        """Design: Taunt marks pulse. A QTextBrowser page cannot animate, but
        the document asks for an image's resource each time it paints, and
        one set with addResource is taken before loadResource is asked. So
        every ringed icon of the page is redrawn at the next phase
        of the glow (IconCache keeps PULSE_STEPS images per ring colour) and
        painted: a few small images every PULSE_INTERVAL_MS, no layout, so
        the page never moves. The timer runs only while the page holds a
        ringed icon and the view is shown.

        The document keeps an image set with addResource when its page is
        replaced, and so does not ask loadResource for it again. The rings
        are therefore read off each page's HTML (setHtml): noted as they were
        loaded, they stopped pulsing at the first redraw of the page, and a
        live fight is redrawn all the time.
        """
        if not self._ring_urls or not self.isVisible() or self.window().isMinimized():
            return
        self._pulse_phase = (self._pulse_phase + 1) % PULSE_STEPS
        self._draw_rings()
        for rect in self._ring_rects():
            self.viewport().update(rect)

    def _ring_rects(self) -> list[QRect]:
        """Where the ringed icons are in the viewport, each as tall as its
        line. These alone are painted at a step: over a trial fight of
        twelve in Detail view a step took 1.0 to 1.6 ms with the four rings
        on screen and 0.3 to 0.5 ms with them scrolled away, where painting
        the whole page took 3.7 to 8.7 ms."""
        if self._rings_at is None:
            self._rings_at = [
                (position, round(fmt.width())) for position, fmt in self._images()
                if fmt.name() in self._ring_urls]
        cursor = QTextCursor(self.document())
        rects = []
        for position, width in self._rings_at:
            cursor.setPosition(position)
            line = self.cursorRect(cursor)
            rects.append(QRect(line.left() - 1, line.top(), width + 3, line.height()))
        return rects

    def _images(self):
        """Each image of the page: its place in the text and its format."""
        block = self.document().begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                fragment = it.fragment()
                if fragment.charFormat().isImageFormat():
                    # Images alike side by side are one fragment
                    for position in range(fragment.position(),
                                          fragment.position() + fragment.length()):
                        yield position, fragment.charFormat().toImageFormat()
                it += 1
            block = block.next()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._run_pulse()
        self._run_icons()

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self._run_pulse()
        self._run_icons()

    def _run_icons(self) -> None:
        """The icons' clock runs while the view is shown and its page has
        one that moves."""
        if self.isVisible() and any(face.moves for face in self._faces.values()):
            if not self._icons_clock.isActive():
                self._icons_clock.start()
        else:
            self._icons_clock.stop()

    def icons_strip(self) -> QRect:
        """The column of the players' icons, in the viewport, from its top
        to its bottom; empty without one."""
        if self._icons_at is None:
            self._icons_at = self._first_icon()
        if self._icons_at < 0:
            return QRect()
        cursor = QTextCursor(self.document())
        cursor.setPosition(self._icons_at)
        side = max(face.side for face in self._faces.values())
        return QRect(self.cursorRect(cursor).left() - 1, 0, side + 3, self.viewport().height())

    def _first_icon(self) -> int:
        """The place in the text of the page's first player's icon, -1
        without one."""
        if not self._faces:
            return -1
        return next((position for position, fmt in self._images() if fmt.name() in self._faces), -1)

    def _icons_step(self) -> None:
        """Design: Players' icons move on a page. As the taunt marks do
        (_pulse_step): each moving icon whose frame is not the one last
        drawn is given to the document again and painted, with no layout.
        The icons are one column, so that strip is all that is painted,
        and nothing is while no frame changed or the window is
        minimised. Three moving icons in a table of twelve cost about 1%
        of a core while the page is on screen (0.3 to 0.9 ms a step)."""
        if self.window().isMinimized():
            return
        changed = False
        for address, face in self._faces.items():
            if not face.moves:
                continue
            frame = player_icons.frame_now(face)
            if frame != self._frames.get(address):
                self._frames[address] = frame
                self.document().addResource(
                    QTextDocument.ImageResource, QUrl(address),
                    player_icons.image(face, self.devicePixelRatioF(), frame))
                changed = True
        if changed:
            self.viewport().update(self.icons_strip())

    def _on_highlighted(self, url) -> None:
        key = url.toString() if isinstance(url, QUrl) else str(url)
        text = self._tooltips.get(key) if key else None
        self.current_tooltip = text or ""
        if text:
            QToolTip.showText(QCursor.pos(), text, self)
        else:
            QToolTip.hideText()
        self._show_hover_cue(key)

    def _on_anchor_clicked(self, url: QUrl) -> None:
        if url.scheme() in ("http", "https"):
            self._open_external(url)
            return
        if url.toString().startswith(BANNER_HREF):
            self.banner_requested.emit(url.toString()[len(BANNER_HREF):])
            return
        split = split_from_href(url.toString())
        if split is not None:
            self.split_requested.emit(*split)
            return
        action = activity_action_from_href(url.toString())
        if action is not None:
            self.activity_requested.emit(action)
            return
        if url.toString() == SETTINGS_HREF:
            self.settings_requested.emit()
            return
        index = review_index_from_href(url.toString())
        if index is not None:
            self.review_requested.emit(index)
            return
        index = fight_from_href(url.toString())
        if index is not None:
            self.fight_requested.emit(index)
            return
        player = player_from_href(url.toString())
        if player is not None:
            self.player_requested.emit(*player)
            return
        if url.toString() in (INSTANCE_COPY_HREF, INSTANCE_COPY_PLAIN_HREF):
            self.instance_copy_requested.emit(url.toString() == INSTANCE_COPY_PLAIN_HREF)
            return
        asked = summary_from_href(url.toString())
        if asked is not None:
            self.summary_requested.emit(*asked)
            return
        unit_id = build_unit_from_href(url.toString())
        if unit_id is None:
            unit_id = mastery_unit_from_href(url.toString())
        if unit_id is not None:
            self.build_requested.emit(unit_id)
            return
        unit_id = damage_unit_from_href(url.toString())
        if unit_id is not None:
            self.damage_requested.emit(unit_id)
            return
        if url.toString() == GRAPH_HREF:
            self.graph_requested.emit()
            return
        if url.toString() == FIGHT_DEATHS_HREF:
            self.fight_deaths_requested.emit()
            return
        unit_id = issues_unit_from_href(url.toString())
        if unit_id is not None:
            self.issues_requested.emit(unit_id)
            return
        unit_id = pen_crit_unit_from_href(url.toString())
        if unit_id is not None:
            self.pen_crit_requested.emit(unit_id)
            return
        unit_id = taken_unit_from_href(url.toString())
        if unit_id is not None:
            self.taken_requested.emit(unit_id)
            return
        unit_id = healing_unit_from_href(url.toString())
        if unit_id is not None:
            self.healing_requested.emit(unit_id)
            return
        unit_id = healing_done_unit_from_href(url.toString())
        if unit_id is not None:
            self.healing_done_requested.emit(unit_id)
            return
        if url.toString() == FIGHT_POSITIONS_HREF:
            self.fight_positions_requested.emit()
            return
        moment = positions_from_href(url.toString())
        if moment is not None:
            self.positions_requested.emit(*moment)
            return
        moment = events_from_href(url.toString())
        if moment is not None:
            self.events_requested.emit(*moment)
            return
        death = recap_from_href(url.toString())
        if death is not None:
            self.recap_requested.emit(*death)
            return
        unit_id = unit_from_href(url.toString())
        if unit_id is not None:
            self.death_recap_requested.emit(unit_id)
