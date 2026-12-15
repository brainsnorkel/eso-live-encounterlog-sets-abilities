"""
The positions window (issue #214): one fight at a moment, where everyone
stood, with their health, opened from a death (and later from an event) of
the fight, held still or played back (#232).

Design: One window, re-used, beside the main window, as the player window
is (a QDialog child of it, never deleted before it, hidden by Esc): it
keeps the fight it was opened for while the list moves on, and it has
room the main window's tabs do not. Its parts, top to bottom: the fight
and the moment ('Lord Falgravn · Kyne's Aegis VET · Kill · 1:50.0 of
5:16'), Show in list; each boss's health at the moment; the canvas
(positions_canvas) beside a table of the same units in a splitter, the
line under the canvas naming who is not drawn ('Not on this map: 6, 11');
the controls (previous death, a second back, the moment's clock, a second
on, next death, Show); and Play, the speed and the scrub bar, a row of
their own (the controls' row had no room left at 200% text). Decided for
#214: players, bosses and adds drawn, pets, companions, unannounced and
other units each one toggle away in Show, no casts yet; #232 added
playback (below).

Trails and the view (#246, #241). The trail's length (Off, 10 s, 30 s,
the whole fight so far) and whose (the selected unit, every player, or one
side alone: #465) are a part of Show, what the canvas draws, each item naming the trail (a menu
section's heading is not drawn in Windows' styles): a Trail button of its
own and the view's three buttons took 464 px the controls' row does not have at 200%
text (it was within 150 px of a 1280 px screen there, in the tests' wide
font). Zoom out, Zoom in and Fit sit in the canvas's bottom right corner, as
a map has them; the wheel and a drag do the same (positions_canvas). The
trail's choice is kept for the app run, as Show's are; the view is fitted
again for each fight read and whenever the picture's map frame changes,
a map change or a unit selected on another map. The view's buttons are
never turned off (Fit when fitted, + and − at their limits do nothing):
a focused button turned off hands the focus on, and the next Space
would press the button after it. The window holds a
positions_trails.TrailSet and FollowView for the states it holds, built
when they come. The canvas's description ends with the trail drawn and the
view ('Trail: 3's last 10 s. View follows the group. Zoomed in 2.0x'), and
says why there is none when no unit is selected.

Ticks (#302, positions_ticks has the rules). The first cell of a row is a
checkbox: a ticked unit has its trail in a colour of its own, at Show's
length (unless Show draws the other side's trails alone, #465), and its
name beside its mark, whoever is selected, held still or
played. The checkbox is in the number's cell, before the unit's picture,
and no column of its own: the table has no width to give at 200% text.
Ticked, the picture in that cell takes the trail's colour, so the table is
the picture's legend. On a selected row every picture is the highlighted
text's colour where the style fills the row with the highlight (Fusion),
and keeps its own where the style only washes it (windows11, the installed
look: a pale grey on which the highlighted text's white did not show);
selected_ink asks the style, by painting a selected cell and reading it.
That style also lays a cell with a checkbox out wider than the size it
hints, so the number's column is widened by what the text's room is short
(_fit_number). Players and bosses have rows already. An add has none,
a pull has a hundred of them, so the reader picks one on the picture: the
selected add has a row, after the bosses, while it is selected, and keeps
it once ticked. A tick is by name, so a ticked add's rows are the units
of its name there at the moment (add_rows, as boss_rows gives a boss's);
with none there, one row stays for the name, so it can always be
unticked, unless a boss has the name, whose row does. The rows therefore
change as adds come and go: only the rows that left go and only the ones
that came come, with no reset (set_units), so the view keeps its hold on
the others, and a frame of playback that describes selects the selected
row again when they did: a single-selection view selects the neighbour of
a current row that is removed, which is never taken for the reader's
choice, and scrolls to a new current row, so the table is put back where
the reader had it. Such a row fits no column again, which made the
columns jump at each click on an add and dropped the widths the reader
had dragged: only the name's column grows, once a name (_fit_adds). A
tick does not scroll the table either: the checkbox clicked is seldom the
selected row's. A press on a checkbox ticks and selects nothing: the
delegate takes the press and the release, and _MomentTable leaves out a
move between them, which the view would take for a drag across rows.
Space is play and pause in the table, so a tick takes the mouse or
Ctrl+T, which ticks the selected unit from anywhere in the window, a
modified key as the window's others are. Show's last item unticks every
unit of the fight shown; names ticked in other fights stay. The window
tells the main window of each change (ticks_changed), which saves it: the
window holds no settings. An anonymous group member with a letter (anon-a,
#308) has a checkbox too; their tick is kept with the fight's logging
session and is not among those saved. With the trail off a ticked unit keeps its name
and its mark of its own. The canvas's description lists whose trails are
drawn ('Trails: 1's, Lord Falgravn's and 3's last 10 s'), a player by
number, never by name.

The map under the marks. The canvas draws the game's map of the place in
flat grey (#438, positions_shade has the reasons) and its walls as lines on it
(#418, positions_walls has the rules). Both are settled once for each map of
the fight, as the small map below is, and one switch turns all three off.

The small map (#417, positions_map has the rules). Under the table, in the
room its players' and bosses' rows leave, the walls of the whole place with
a rectangle where the canvas looks. The window works out one for each map of
the fight, when its states come to that map, and gives it the canvas's view
at every frame. Show's Map turns it off and on; unlike Show's other
choices it is saved, by the main window (outline_changed), since a reader
who wants none wants none the next day either.

The players' icons' size (#465) is Show's other saved choice
(icon_size_changed), for the same reason: how well a reader sees them is the
same the next day. It is the picture's alone. It is a menu of its own within
Show, which is long enough, and is off while no icon is shown: with no
LibCustomIcons, with Settings' icons off or in high contrast.

What it draws comes from two places. The fight entry gives the numbers,
the roles and the deaths: a player's number is the place of their row in
the fight table (companion rows skipped), worked out afresh each time the
fight changes in place, since the engine can re-rank the rows; a death's
moment is the locator's start plus the recap's time into the fight, in
the log's own clock (ms since BEGIN_LOG). The states come from re-reading
the fight from disk (fight_reread), which the main window runs on its own
thread and hands in through reread_done; the window never reads a file or
starts a thread. It holds the states while shown: a 12-player boss
fight's are a median 609 KB and 2.2 MB at most (fight_reread), dropped on
hide (Esc gives a dialog no close event, only a hide) and read again at
the next open, 95 ms at the median.

Which states it takes. It asks for its fight's locator (wanted_locator)
and drops any answer for another: a request the runner superseded still
reports, as 'cancelled', with its old locator. Only a fight the game cut
in two that then went on replaces its entry's locator (every other change
in place leaves the same object: test_fight_locator), and then the window
shows "Reading the fight's lines…" until the new states come. It follows
the new locator when its coalesced redraw runs, the event loop's next
turn, so the main window may compare entry.locator with wanted_locator
before or after it calls entry_updated; and an answer for the entry's new
locator that comes before that turn is taken too. After a Settings
replay rebuilt the entry it keeps the states when the new locator equals
theirs, as a replay of the same log makes it.

The bosses. The game removes some bosses and adds them again, each time
as a new unit with a track of its own: Z'Maja between her phases (three
units in one 5:10 Cloudrest pull), Cloudrest's shades, Halls of
Fabrication's Hunter-Killers at a reset. The canvas draws only the units
present, but the boss bars, the description and the line under the canvas
read every unit, and gave one boss three healths at once ('Z'Maja 56%.
Z'Maja 30%. Z'Maja not in the log yet.', the 56% of a unit that had left a
minute before). They take the bosses from boss_rows: by name, the units
present; else the one that left last, as 'left'; 'not in the log yet'
only while no unit of the name has come. The table keeps every unit, each
with its State.

The table is the reader's surface and the keyboard's. A painted canvas
is a blank to a screen reader (its accessible name, 'Positions', and a
one-line description of the moment in numbers are all it has), while a
QTableView over a model reads as a real table, rows and cells, and a
hidden name cell reads 'hidden name' through Qt.AccessibleTextRole rather
than '@' and shade blocks (measured: build/positions214/paint). Its rows
are the numbered players in number order, then players with no row (no
build in the log, not grouped), then the bosses; a click on a marker
selects its row and a row selects its marker, Enter or a double-click on a
player opens the player window (player_requested). Its rows grow with the
text size: a QTableView keeps 30 px rows at 100%, 150% and 200% text
while the line grows to 16, 24 and 32 px, but sized to their contents
with no word wrap they are 20, 28 and 36 px (probed). They are sized once
for each text size and each new set of rows, not at each step: sized to
contents, the header asked every cell for its size whenever the moment
changed, 936 calls a step and 12 ms of it (profiled over Lord Falgravn's
331 seconds); a step now costs 0.5 to 1.6 ms (positions_canvas has the
measures).

The table's columns (#446): #, Name, Health, State, DPS or HPS, Taken,
Most from and Role. The shield, the ultimate, magicka and stamina were a
third of its width and answered none of the questions brought to a replay:
what did this player die from, what is their dps now, what is hitting
them. A dead player's State is 'Dead:' and the cause the fight counts
(positions_canvas.build_scene finds it), the time and the killer in the
hover, the killer through Hide names as the canvas's notes have it. Their
DPS is empty. A living player's is their damage over the last 5 whole
seconds (positions_canvas.recent_dps), the DPS graph's own seconds; a
healer's is their hps instead, the healing that landed over the same
seconds (gui.positions_hits), and the cell says which. Taken is the damage
that hit them in the last 5 s, what shields absorbed counted in, and Most
from the ability that did most of it, with its icon and share, every
ability in the hover (gui.positions_hits has the window and the rules). A
dead player's Taken and Most from stay at their death, greyed: the death
recap's seconds, so the row and the recap agree. Most from is as wide as
FROM_MOST, a longer ability cut short. The role has a picture beside its
word (positions_canvas.role_icon). It comes last: the number's picture
shows the role's shape already, so the role is the column to give way.
Above COMPACT_ABOVE the health is a share and the role its picture alone,
its word in the hover and for a screen reader; Ctrl+C copies the words.
The State column is as wide as the fight's longest cause, up to
STATE_MOST (measured there).

Under the table, the panel (gui.positions_panel): the selected player's
hits and heals in the same window, newest first, with the small map
beside it where there is room (positions_map.TableSide).

The size. The eight columns need 852 px at 100% text in the installed
look (Segoe UI 9), on a veteran Saint Olms the Just wipe at its first
death; the six before them took 529. So the window opens at DEFAULT_SIZE,
1360 x 820 (nine tenths of a smaller screen at most), and the table's
first share is up to TABLE_SHARE, 0.6, of the width: there every column
but the Role shows whole, the panel's columns whole beside a 237 px small
map. A window kept at 1120 x 760 from before, or a 1280 x 648 one, shows
all to Taken. At 150% the table needs 1,252 px and shows to the DPS or
HPS at the default size; at 200%, 1,503 px, and the number, name and
health show whole, the State in part. What does not show scrolls, and the
panel says the selected player's Taken and cause of death at every size.
The splitter's first share is made once the first rows are fitted
(_first_split): made at the open, before the states came, it was 55 px
short at 100% and the DPS was out of sight.

Keys. A window shortcut on a bare key takes it from a focused table (all
21 keys probed), so the window binds modified keys only: Ctrl+Left and
Ctrl+Right step a second, with Shift a tenth; Ctrl+PgUp and Ctrl+PgDn go
to the previous and next death; Ctrl+Up and Ctrl+Down to the previous and
next unit, as they change the player in the player window; Ctrl+C copies
the moment in words, names through the mask. Ctrl+H and the text size
keys are the main window's, application-wide, and never bound here: a
second binding makes both ambiguous and neither fires (probed on Ctrl+0).
The bare keys belong to the focused scrub bar: Left and Right, Shift, Home
and End, PgUp and PgDn. Space alone is not a shortcut, which would take it
from a focused button too: the table and the scrub bar leave a plain Space
to the window (keyPressEvent), which plays or pauses, while a button and
the speed picker keep their own. Ctrl+, and Ctrl+. play slower and faster,
as the < and > of a video player (⌃, and ⌃. on macOS, where ⌘, and ⌘.
are Settings and Cancel: gui.keys). The buttons are QToolButtons: a
QPushButton in a dialog takes Enter even with the focus elsewhere
(probed); they and the speed picker take the focus by Tab only, so a click
leaves it in the table. Tab goes from the scrub bar to the table to Play,
the speed and the buttons.

Hide names. The main window hands the window the mask of its fight
(NameMask.for_entry, from the entry's player_names). The window extends it
with the players of the locator's unit table, keeping the logging
player's names and hiding every other player's name and character name:
a player who left during the 10 s lead-in is in that table, read before
the roster drops them, but not in player_names. Bosses, adds and pets are
never hidden. On the canvas a hidden name is drawn as '@' and its
pixelated stand-in, as the pages draw it.

Playback (#232). Play runs the moment on from where it is at the speed
picked, 1x to 5x, and only the reader starts it, by Play or Space: no
link, no states read, no speed and no redraw does (the guide's
Accessibility says so, under Motion). The moment is reckoned from the
wall clock, never counted in frames: the moment and the wall time at Play
or at a new speed, plus the wall time since times the speed, so a slow
frame shows a later moment and never slows the fight. Frames come from a
precise QTimer every FRAME_MS, about 30 a second (the measures below),
running only while playing. It pauses by itself at the fight's end
(END_COMBAT, not the tail after it, and never at a death), unless Play on
into the next fight goes on (below); Play there, or
in the tail, starts again from the fight's start. A step, a scrub or a
death pauses at the moment it goes to, as does a link: the reader asked
for that moment, held still. Selecting a unit, a speed and Show play on,
as they move no moment. A hide stops it, and a minimised window, whose
hide is spontaneous and which keeps its states, pauses: the moment does
not run on unseen. New states, states dropped and a Settings replay pause
too.

Gliding. While playing, a mark moves on a straight line between two
logged samples at most GLIDE_MS (1 s) apart (positions_canvas.glide_state):
from the last line that wrote its place, the reader's seen (a unit
standing still is written again and again, so the state's own time would
start the glide early), to the next state's first, in one map frame and
both on their map. Its facing, health and pools stay the last sample's.
Further apart it waits at its last place, as paused: a line over a longer
gap, which the canvas marks dashed after STALE_MS anyway, would draw a
path the log never gave. Paused, nothing glides: every mark stands where
its last state put it, and Pause redraws the whole moment as a step to it
does, so a paused window is the #214 window to the pixel
(test_positions_playback_gui compares the two).

What a reader reads, while playing. A frame moves the picture, the clock,
the boss bars' paint and the scrub bar's mark. The table, the header, the
line under the canvas, the descriptions (the canvas's, the table's, the
boss bars'), and the scrub bar's value and description follow once a
DESCRIBE_MS (1 s) of wall time, and in full at Pause: a screen reader is
not handed 30 changes a second. Those updates leave the table's scroll and
current row alone; the clock has a fixed size, so its new text asks
nothing of the layout (it asked for one every fifth frame), and the
canvas, which fills itself, is opaque, so the window, the splitter and the
pane under it are not painted again with it.

Measured (build/playback232/measure_paint.py): Lord Falgravn, a 284 s
Kyne's Aegis kill, 12 players with adds, 108 tracks, every frame of the
fight at 1x, offscreen, the machine busy with another job (an earlier,
quieter run of the paused code painted the canvas in 3.3 ms against
5.4). At 200% text and device pixel
ratio 2: the glided scene a median 0.66 ms (p99 1.3; paused, 0.59), the
canvas's paint 5.4 ms (p99 8.7, as paused), a whole frame, tick and
repaint, 7.7 ms (p90 10.4, p99 12.7, at most 16.8), 14 units drawn at the
median and 29 at most. At 100% text and ratio 1: the canvas 3.4 ms, a
frame 4.7 ms (p99 9.2). At 60 frames a second the UI thread would be half
busy at 200% with its p99 frame near the 16.7 ms interval; at 30 it is a
quarter busy with room, and a frame late only skips.

Other fights (#452). At the end of Play's row, after the scrub bar, a
pager, ◀ Fights ▶, as a player has its previous and next track: ◀ and ▶
open the fight before and after this one in the fight list, and Fights
picks any fight in it. The arrows are named 'Previous fight' and 'Next
fight' for a screen reader, and their hovers say the fight before or
after this one in the fight list. Worded, '◀ Fight' and
'Fight ▶' beside Show in list took the room of the fight's line, which
wrapped to four lines at 200% text (in the tests' wide font: the three
buttons 670 px, the line left 242); as arrows there, the line still took
a second line with four bosses, and the window's least height went from
633 px to 689, past a 1280x720 screen's 648. Play's row has a bar that
gives way, and costs no height. Alt+Left, Alt+Right and Alt+F do the same from the keyboard
(Ctrl and the arrows, PgUp and PgDn are this window's moments, deaths and
rows already; Alt+Down would take the speed picker's own). The window
knows nothing of the list: it asks the main window (fight_step_requested,
fight_picked), which opens the fight through show_moment where Replay
fight opens it, at its first death with that player selected, else as it
began, paused, as any link does. The steps go through every fight of the
list, trash too, on into the next instance, and pass over a fight whose
lines cannot be looked for (death_render.positions_known); the main window
says when there is one before and after (set_steps), at each open and as
the list changes, and the buttons are off at the ends, as the death
buttons are. The picker's fights are asked for as it opens
(fight_choices_wanted, answered at once by set_fight_choices), so it is
never stale, and let go once it closes, so it keeps no fight in memory
that the list has let go: the fight's own instance at its top, its fight
checked, and the others each a submenu, in the list's order, one with no
replay greyed. Each fight has its line as the list words it, its death
and issue marks too. A menu, not a drop-down: a 915-fight review is 915
rows in a drop-down and fifty-odd instances in a menu. A level with more
items than half a screen's height holds is split into submenus of that
many ('Fights 1 to 12', 'Instances 13 to 24'; _menu_most): Windows'
styles do not scroll a menu, and Qt lays a tall one out in columns past
the screen's edge. What carries over is what
carries over at any link: the speed, Show, the trail and the ticks; the
selected unit is the new fight's first death's. The fight list keeps its
own selection, as for any link; Show in list brings it along.

Play on into the next fight (#452, step 3), a switch at the top of Fights,
kept for the app run. Playing, at the fight's end, the window asks for the
next fight (carry_on_requested) instead of pausing there, and the main
window opens it at its start with the unit the reader had selected; the
open, made while _carrying is set, plays once the fight's states are in
(_play_when_ready), and raises nothing and takes no focus: the reader may
be in another window while it plays. While it waits, Play reads Pause,
and Pause, Space, a step or a link end the wait, as do a read that finds
nothing; with no fight after it, or the switch off, it pauses at the end
as before. The time between fights is skipped, the next one starting at
its BEGIN_COMBAT: the lead-in, the run to the next pull, is no fight.
READ_AHEAD_MS of fight time before the end, the window asks for the next
fight's lines to be read ahead (read_ahead_wanted): the main window reads
them on the runner's thread and holds them for that fight's open, one
fight's states at most, so playback goes on with no 'Reading…' between
fights. A read ahead never cancels a read the window waits for (the runner
runs one read at a time), and one still running when the fight opens
becomes the read waited for.

The instance strip (#452, step 4; gui.instance_strip has the design), a
thin row under the scrub bar: the fights of the window's fight's instance,
back to back, each as long as its share of their time, the fight shown
and the moment marked. A click opens that point of that fight, paused, the
unit selected kept (instance_moment_requested); in the window's own fight,
the moment alone. With Play on into the next fight, playback runs along
it. The main window gives it its fights (set_instance) when it says the
steps, and none while the window's fight is not listed; the window lets
them go when hidden. The whole instance as one scrub bar would have held
every fight's states at once, a trial's thirty at up to 2.2 MB each; the
strip and the read ahead hold two at most.

It holds no reference to the main window and stores no lambda on a child;
its timers are its own: the single-shot 0 ms redraw, which draws a burst
of updates to the fight once, playback's frames, and the picker's
clearing once it has closed.
"""

from __future__ import annotations

import re
import time
from itertools import pairwise

from PySide6.QtCore import (
    QAbstractTableModel,
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    QRect,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QFontMetrics,
    QGuiApplication,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPalette,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMenu,
    QSizePolicy,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

import map_outlines
from anon_names import is_anon
from fight_locator import LEAD_MS, SELF, TAIL_MS
from gui import player_icons, positions_shade, text_size
from gui import positions_ticks as ticks
from gui import positions_trails as trails
from gui.fight_columns import short_dps
from gui.fight_render import ROLE_NAMES
from gui.icon_cache import IconCache
from gui.instance_strip import InstanceStrip, StripFight
from gui.keys import key_text, on_row_activated, sequence
from gui.name_mask import NO_MASK, NameMask
from gui.plain_text import plain_tip
from gui.positions_canvas import (
    BUTTON_ZOOM,
    DEAD,
    DRAWN,
    EMPTY_ROSTER,
    ENEMY_MARKS,
    FIT_KINDS,
    FRIENDLY_MARKS,
    HIDDEN,
    ICON_SIZES,
    LEFT,
    LOST,
    MARK_ADD,
    MARK_BOSS,
    MARK_COMPANION,
    MARK_LOOSE,
    MARK_OTHER,
    MARK_PET,
    MARK_PLAYER,
    MARK_UNKNOWN,
    NOT_YET,
    OFF_MAP,
    OTHER_MAP,
    PLAYER_KINDS,
    SHOWN_BY_DEFAULT,
    STALE,
    BossBars,
    PositionsCanvas,
    ScrubBar,
    age_words,
    box_of,
    build_scene,
    fit_boxes,
    is_dark,
    map_change_times,
    marker_icon,
    role_icon,
    roster_of,
    share_text,
    unit_key_of,
)
from gui.positions_hits import SHIELDS, FightHits, totals_of
from gui.positions_map import SmallMap, TableSide, place_of
from gui.positions_panel import NO_PLAYER, HitsPanel, heading_words, healed_words
from gui.positions_walls import Walls, drawn
from gui.text_size import scaled_px
from gui.window_place import bring_into_reach
from pull_outcome import clock, outcome_text

TITLE = "Fight replay"
READING = "Reading the fight's lines…"
MISSING = "This fight's lines are no longer on disk"
FAILED = "This fight's lines could not be read"
NO_LOCATOR = "Where this fight's lines are in its log is not known, so its positions cannot be shown."
REPLAYED_NOTE = ("From before Settings replayed the session: this fight is not in the "
                 "replay, so it is shown as it was.")
SHOW_IN_LIST_LABEL = "Show in list"
SHOW_IN_LIST_TIP = "Select this fight in the fight list"
NOT_LISTED_TIP = "This fight is not in the list now"
# Other fights (#452, see the module)
PREVIOUS_FIGHT_KEYS = "Alt+Left"
NEXT_FIGHT_KEYS = "Alt+Right"
FIGHTS_KEYS = "Alt+F"
# A pager, ◀ Fights ▶: worded buttons, '◀ Fight' and 'Fight ▶', wrapped
# the fight's line to four lines at 200% text (see the module)
PREVIOUS_FIGHT_LABEL = "◀"
NEXT_FIGHT_LABEL = "▶"
FIGHTS_LABEL = "Fights"
PREVIOUS_FIGHT_TIP = f"The fight before this one in the fight list ({key_text(PREVIOUS_FIGHT_KEYS)})"
NEXT_FIGHT_TIP = f"The fight after this one in the fight list ({key_text(NEXT_FIGHT_KEYS)})"
FIGHTS_TIP = f"Replay another fight of the fight list ({key_text(FIGHTS_KEYS)})"
NO_REPLAY = "no replay"           # after a fight whose lines cannot be looked for
OTHER_INSTANCES = "Other instances"
NO_FIGHTS = "No fights in the list"
# Play on into the next fight (#452, step 3; see the module)
CARRY_ON_ITEM = "Play on into the next fight"
CARRY_ON_TIP = ("At the end of a fight, open the next one in the fight list at its start "
                "and play on")
# How long before the end of a fight played on into the next one that
# fight's lines are asked for, in the fight's own time: 3 s of wall time
# at 5x, where a read takes 0.6 s at most (from a zip)
READ_AHEAD_MS = 15_000
# A level of the picker past this many items is split into submenus
# (_menu_most), named so
MENU_LEAST = 8
FIGHTS_SPAN = "Fights {first} to {last}"
INSTANCES_SPAN = "Instances {first} to {last}"
THIS_FIGHT = "this fight"
HIDDEN_NAME = "hidden name"  # what a reader hears for a name Hide names hides
DEFAULT_SIZE = (1360, 820)  # see the module (#446)
# The Show menu: the marks it turns on and off, in its order, with their
# words
SHOW_ITEMS = ((MARK_ADD, "Adds"), (MARK_PET, "Pets"), (MARK_COMPANION, "Companions"),
              (MARK_UNKNOWN, "Unannounced units"), (MARK_OTHER, "Other units"))
SHOW_TIPS = {MARK_ADD: "Hostile units other than the bosses",
             MARK_PET: "Players' pets",
             MARK_COMPANION: "Companions",
             MARK_UNKNOWN: "Units the log never announced: anchors, hazards, objects",
             MARK_OTHER: "Units neither hostile nor a player's: NPCs, invisible targets"}
# Show's trail items (#246): lengths, then whose. Each names the trail:
# a menu section's heading is drawn by the Fusion style only, not by
# Windows' (windows11, windowsvista, Windows: probed), where a bare 'Off'
# under Show would read as everything off
TRAIL_ITEMS = ((trails.TRAIL_OFF, "No trail"), (10_000, "Trail: last 10 s"),
               (30_000, "Trail: last 30 s"), (trails.TRAIL_WHOLE, "Trail: whole fight so far"))
WHOSE_ITEMS = ((trails.WHOSE_SELECTED, "Trail of the selected unit"),
               (trails.WHOSE_EVERY, "Trails of every player"),
               (trails.WHOSE_FRIENDLY, "Friendly trails only"),
               (trails.WHOSE_ENEMIES, "Enemy trails only"))
WHOSE_TIPS = {trails.WHOSE_FRIENDLY: "Every player's trail and no enemy's, not a ticked or selected one's either",
              trails.WHOSE_ENEMIES: "Every boss's and add's trail and no player's, not a ticked or "
                                    "selected one's either"}
# The players' own icons' sizes on the picture (#465)
ICON_MENU = "Player icon size"
ICON_MENU_TIP = "The size of players' custom icons on the picture"
ICON_MENU_OFF_TIP = "No player icons are shown: see Settings, Display, Player icons"
ICON_ITEMS = tuple((size, "Normal" if size == 100 else f"{size / 100:g} times") for size in ICON_SIZES)
# Show's grey map (#438) and walls (#418) under the marks and small map (#417)
OUTLINE_ITEM = "Map"
OUTLINE_TIP = ("The map of the place under the marks, in grey with its walls, and a small map of "
               "all of it under the table")
SHOW_TIP = "What the canvas draws: which units, and the trail ({})"
# Ticks (#302): the checkbox's hover, and Show's item that unticks the
# fight's units
TICK_TIP = (f"Follow this unit: its trail in a colour of its own and its name on the picture "
            f"({key_text('Ctrl+T')} ticks the selected unit)")
CLEAR_TICKS = "Untick everyone here"
CLEAR_TICKS_TIP = "Untick every unit of this fight; ticks made in other fights stay"
# Playback (#232, see the module): the speeds, the frame timer's interval,
# and how often the table and the descriptions follow while playing
SPEEDS = (1, 2, 3, 4, 5)
FRAME_MS = 33
DESCRIBE_MS = 1_000
PLAY_TEXT, PAUSE_TEXT = "▶ Play", "❚❚ Pause"
PLAY_TIP = "Play the fight from this moment (Space); it stops at the fight's end"
PAUSE_TIP = "Pause (Space)"
SPEED_TIP = f"Playback speed ({key_text('Ctrl+,')} slower, {key_text('Ctrl+.')} faster)"
CLOCK_TEMPLATE = "-00:00.0"  # the clock's widest text (fight_clock)

# The table's columns: who, their health, their state and their dps
# first, where a narrow table still shows them; the role last, since the
# number's picture shows its shape (#446: the shield, the ultimate, magicka
# and stamina went, the dps came; see the module)
COLUMNS = ("#", "Name", "Health", "State", "DPS or HPS", "Taken", "Most from", "Role")
(NUMBER_COL, NAME_COL, HEALTH_COL, STATE_COL, DPS_COL, TAKEN_COL, FROM_COL,
 ROLE_COL) = range(len(COLUMNS))
# Above this share of the system font the table goes compact: the health as
# a share alone, the role as its picture alone. See the module
COMPACT_ABOVE = 1.5
# The State column is as wide as the fight's longest cause of death, and
# never wider than this text, beyond which a cause is cut short, whole in
# the hover (#446). Over 2,682 player deaths in 40 split logs picked at
# random, 99.9% were to an ability of 24 characters or fewer, as this one
# is; the two longer were Lesser Incandescent Destruction
STATE_MOST = "Dead: Incandescent Destruction"
# Most from is as wide as this, its share and an ability of 24 characters,
# as long as 99.9% of the causes of death above; a longer one is cut short,
# whole in the hover (#446)
FROM_MOST = "100% Incandescent Destruction"
# The table's first share of the window, at most
TABLE_SHARE = 0.6
# The widest text each column is sized for, so stepping the moment never
# moves the columns
TEMPLATES = {NUMBER_COL: "99", ROLE_COL: "Healer", HEALTH_COL: "100% 99,999",
             DPS_COL: "888.8k hps", STATE_COL: "dead, not on this map", TAKEN_COL: "888.8k",
             FROM_COL: FROM_MOST}
COMPACT_HEALTH = "100%"  # the health column's widest text, compact
_NUMERIC = (NUMBER_COL, HEALTH_COL, DPS_COL, TAKEN_COL)
# The roles the model answers, as plain ints: a table asks for several of
# each cell at every paint, and comparing PySide6's enums cost 10 us a
# call (profiled: 3.1 of 4.3 s over a fight's 331 steps)
_DISPLAY, _ACCESSIBLE, _DECORATION, _ALIGNMENT, _TOOLTIP, _CHECK, _FOREGROUND = (
    int(role.value) for role in (Qt.DisplayRole, Qt.AccessibleTextRole, Qt.DecorationRole,
                                 Qt.TextAlignmentRole, Qt.ToolTipRole, Qt.CheckStateRole,
                                 Qt.ForegroundRole))
_RIGHT = int((Qt.AlignRight | Qt.AlignVCenter).value)
_CHECKED = int(Qt.Checked.value)
_TABLE_MARKS = (MARK_PLAYER, MARK_LOOSE, MARK_BOSS)
# Where a unit is while it is there at the moment, for an add's rows
_THERE = (DRAWN, OTHER_MAP, OFF_MAP)
# A selected row's fill this close to the table's base (WCAG contrast) is a
# wash, not a highlight (selected_fill): Qt's windows11 style, the
# installed look, paints #f5f5f5 on white (1.1) and #393939 on #2d2d2d
# (1.2); Fusion's highlight is 3.7 from its base
WASH_CONTRAST = 1.5


def contrast_of(a, b) -> float:
    """The WCAG contrast of two opaque QColors, 1 to 21."""
    def luminance(colour):
        parts = []
        for value in (colour.redF(), colour.greenF(), colour.blueF()):
            parts.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def selected_fill(table):
    """What *table*'s style paints under a selected row (a QColor), read
    from a cell it is asked to draw empty: the palette's highlight in most
    styles, and in Qt's windows11 style a pale wash of the base that no
    palette role tells (its highlighted text is white in both themes)."""
    side = 24
    image = QImage(2 * side, side, QImage.Format_ARGB32_Premultiplied)
    image.fill(table.palette().color(QPalette.Base))
    option = QStyleOptionViewItem()
    table.initViewItemOption(option)
    option.rect = QRect(0, 0, 2 * side, side)
    option.state |= QStyle.State_Selected | QStyle.State_Enabled | QStyle.State_Active
    option.showDecorationSelected = True
    option.viewItemPosition = QStyleOptionViewItem.Middle
    painter = QPainter(image)
    try:
        table.style().drawControl(QStyle.CE_ItemViewItem, option, painter, table)
    finally:
        painter.end()
    # Right of the middle: the windows11 style draws its accent bar at the left
    return image.pixelColor(side + side // 2, side // 2)


def selected_ink(table) -> str | None:
    """The colour a selected row's picture is drawn in, None for its own.
    On a highlight it is the table's highlighted text, whose contrast with
    the highlight the style keeps (the dark ink on Fusion's blue was
    1.3:1). On a wash the highlighted text is the wrong one: white, on the
    windows11 style's #f5f5f5 in the light theme, and the picture was not
    to be seen; there each picture keeps its own colour, the ink's or a
    ticked unit's hue (#302), which stand on the wash as on the base."""
    palette = table.palette()
    if contrast_of(selected_fill(table), palette.color(QPalette.Base)) < WASH_CONTRAST:
        return None
    return palette.color(QPalette.HighlightedText).name()


def wall_ms() -> float:
    """The wall clock playback runs by, in ms: monotonic, finer than a
    millisecond (see the module)."""
    return time.perf_counter() * 1000.0


# ------------------------------------------------------------- the words --

def fight_clock(ms_into: int) -> str:
    """A moment in the fight, to the tenth: '1:50.0', '-0:03.0' in the
    lead-in."""
    tenths = round(abs(int(ms_into)) / 100)
    minutes, rest = divmod(tenths, 600)
    return f"{'-' if ms_into < 0 and tenths else ''}{minutes}:{rest // 10:02d}.{rest % 10}"


def moment_words(t: int, start: int, end: int) -> str:
    """'1:50.0 into the fight', '3.0 s before the fight began', or '5:16.4
    into the fight, after its end'."""
    if t < start:
        return f"{(start - t) / 1000:.1f} s before the fight began"
    words = f"{fight_clock(t - start)} into the fight"
    return f"{words}, after its end" if t > end else words


def header_line(entry, t: int | None = None) -> str:
    """'Lord Falgravn · Kyne's Aegis VET · Kill · 1:50.0 of 5:16 ·
    2026-10-15 19:30:07': the fight, the moment *t* (ms into it) of its
    length, and its start, dated for a fight from an older log."""
    boss = str(getattr(entry, "boss_name", "") or "")
    zone = str(getattr(entry, "zone_name", "") or "")
    if zone and getattr(entry, "is_vet", False):
        zone += " VET"
    length = clock(getattr(entry, "duration_s", 0))
    moment = f"{fight_clock(t)} of {length}" if t is not None else length
    parts = (boss, zone, outcome_text(getattr(entry, "pull", None), boss), moment,
             str(getattr(entry, "timestamp", "") or ""))
    return " · ".join(part for part in parts if part)


# A path's folders: from a drive, a UNC share or a root, folder by folder
# (spaces and apostrophes allowed, as in 'Home PC' and "Kim O'Neil"),
# never past a ';', ':' or a double quote; a folder ends in a slash, so a
# quote closing a file name is never taken
_FOLDERS = re.compile(r"(?:[A-Za-z]:[\\/]+|\\\\|(?<![\w.])/)(?:[^\\/\r\n;:\"]*[\\/]+)*")


def _counted(names: list) -> list:
    """*names* in first-seen order, a repeated one once with its count
    ('Reef Guardian ×2'): a boss the game splits into copies would
    otherwise wrap the line under the canvas past the 200% budget."""
    counts: dict = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    return [name if n == 1 else f"{name} ×{n}" for name, n in counts.items()]


def file_names_only(text: str) -> str:
    """*text* with every path cut to its file name: folders name the
    Windows user, and the window shows no path."""
    return _FOLDERS.sub("", str(text or ""))


def window_mask(names, locator) -> NameMask:
    """The window's own Hide names mask (see the module): *names*, the
    main window's for the fight, with the locator's players added, the
    logging player's names kept and every other player's hidden."""
    names = names or NO_MASK
    if not names.active or locator is None:
        return names
    keep = set(getattr(names, "_keep", ()))
    hidden = set(getattr(names, "_hidden", ()))
    for unit in locator.units:
        if unit.kind not in PLAYER_KINDS:
            continue
        both = {name for name in (str(unit.name or ""), str(unit.character or ""))
                if name and not is_anon(name)}
        if unit.kind == SELF:
            keep |= both
        else:
            hidden |= both
    return NameMask(True, keep, hidden - keep)


def health_text(state, compact: bool = False) -> str:
    """'42% 8,664'; a boss's millions short, '80% 99.8M'; '42%' alone
    when *compact*; '' when not known."""
    if state is None or state.health_max <= 0:
        return ""
    share = share_text(state.health, state.health_max)
    if state.health <= 0 or compact:
        return share
    if state.health < 100_000:
        value = f"{state.health:,}"
    else:
        millions = state.health / 1_000_000
        value = f"{millions:.2f}M" if millions < 10 else f"{millions:.1f}M"
    return f"{share} {value}"


def state_text(unit) -> str:
    """The State cell: 'alive', 'dead', 'Dead: Meteor Strike' for a player
    whose death the fight counts (#446), 'last seen 12 s ago'
    (positions_canvas.age_words), 'not on this map' ('dead, not on this
    map'), 'left' or 'not in the log yet'. A cause of death wins over
    'not on this map', which the line under the canvas says too."""
    if unit.where == NOT_YET or unit.state is None:
        return "not in the log yet"
    if unit.where == LEFT:
        return "left"
    if unit.look == DEAD and unit.death is not None and unit.death[1]:
        return f"{DEAD_WORD}{unit.death[1]}"
    if unit.where in (OTHER_MAP, OFF_MAP):
        return "dead, not on this map" if unit.look == DEAD else "not on this map"
    if unit.look == DEAD:
        return "dead"
    if unit.look in (STALE, LOST):
        return age_words(unit)
    return "alive"


DEAD_WORD = "Dead: "
# The roles the Role column has a picture of (positions_canvas.role_icon)
ROLE_PICTURES = ("T", "H", "D")


def death_tip(unit, names=NO_MASK) -> str | None:
    """The State cell's hover for a player whose death the fight counts
    (#446): 'Died at 1:50.6 to Grievous Pulse (Lord Falgravn)', the killer
    through the Hide names mask, as the notes on the canvas have it, and
    'Not on this map.' after it when it is not drawn; None for anyone
    else."""
    if unit.look != DEAD or unit.death is None or unit.where in (NOT_YET, LEFT) \
            or unit.state is None:
        return None
    into, ability, killer = unit.death
    killer = names.text(killer)
    what = f"{ability} ({killer})" if ability and killer else ability or killer
    words = f"Died at {fight_clock(into)} to {what}" if what else f"Died at {fight_clock(into)}"
    if unit.where in (OTHER_MAP, OFF_MAP):
        words += ". Not on this map."
    return words


def dps_text(unit) -> str:
    """The DPS or HPS cell (#446): a healer's healing done at the moment
    (gui.positions_hits.FightHits.recent_hps), '4.1k hps', anyone else's
    dps (positions_canvas.recent_dps), '12.3k dps', as the fight list has
    a dps; nothing for a dead player, one who has left or is not in the
    log yet, before the fight's first second, or for a unit with no row."""
    healer = unit.role == "H"
    rate = unit.hps if healer else unit.dps
    if (unit.mark != MARK_PLAYER or rate is None or unit.look == DEAD
            or unit.where in (LEFT, NOT_YET) or unit.state is None):
        return ""
    return f"{short_dps(rate)} {'hps' if healer else 'dps'}"


# The table's rows of players, numbered or not, that have hits and heals
_HIT_MARKS = (MARK_PLAYER, MARK_LOOSE)


def _figures(unit):
    """A player row's Totals for Taken and Most from, None where those
    cells are empty: no row, not in the log yet, or left."""
    if unit.mark not in _HIT_MARKS or unit.taken is None or unit.where in (LEFT, NOT_YET) \
            or unit.state is None:
        return None
    return unit.taken


def taken_text(unit) -> str:
    """The Taken cell (#446): the damage that hit the player in the window
    (gui.positions_hits), what shields absorbed counted in, '23.4k';
    nothing when nothing hit them."""
    totals = _figures(unit)
    return short_dps(totals.taken) if totals is not None and totals.taken else ""


def from_text(unit) -> str:
    """The Most from cell (#446): the ability that did the most of it and
    its share, '62% Lava Whip'."""
    totals = _figures(unit)
    most = totals.most() if totals is not None else None
    if most is None:
        return ""
    return f"{share_text(most.whole, totals.taken)} {most.ability}"


def from_tip(unit) -> str | None:
    """The hover of Taken and Most from (#446): each ability that hit the
    player in the window, the most first, with its hits, its sum and
    share and what shields absorbed of it, and the healing they received."""
    totals = _figures(unit)
    if totals is None:
        return None
    seconds = f"{totals.length_ms / 1000:g} s"
    lines = [f"Taken in the {seconds} before their death" if unit.held
             else f"Taken in the last {seconds}"]
    if not totals.sources:
        lines[0] += ": nothing"
    for source in totals.sources:
        times = f" ×{source.hits}" if source.hits > 1 and source.ability != SHIELDS else ""
        line = (f"{source.ability}{times}: {short_dps(source.whole)}"
                f" ({share_text(source.whole, totals.taken)})")
        if source.absorbed and source.ability != SHIELDS:
            line += f", {short_dps(source.absorbed)} absorbed"
        lines.append(line)
    lines.append(healed_words(totals))
    return "\n".join(lines)


def cell_text(unit, column: int, names=NO_MASK, compact: bool = False) -> str:
    """A table cell's text (names through the Hide names mask; *compact*:
    the health as a share alone)."""
    state = unit.state
    if column == NUMBER_COL:
        return "" if unit.number is None else str(unit.number)
    if column == ROLE_COL:
        if unit.mark in (MARK_BOSS, MARK_ADD):
            return "Boss" if unit.mark == MARK_BOSS else "Add"
        word = ROLE_NAMES.get(unit.role, "")
        # Compact, a role with a picture (role_icon) is the picture alone;
        # the reader and the copy have the word (#446)
        return "" if compact and word and unit.role in ROLE_PICTURES else word
    if column == NAME_COL:
        return unit.name if unit.mark in (MARK_BOSS, MARK_ADD) else names.text(unit.name)
    if column == HEALTH_COL:
        return health_text(state, compact)
    if column == STATE_COL:
        return state_text(unit)
    if column == DPS_COL:
        return dps_text(unit)
    if column == TAKEN_COL:
        return taken_text(unit)
    if column == FROM_COL:
        return from_text(unit)
    return ""


def compact() -> bool:
    """Whether the table is compact at the text size in force
    (COMPACT_ABOVE)."""
    return text_size.scale() > COMPACT_ABOVE


def boss_rows(units) -> list:
    """The bosses of the moment as the boss bars, the description, Ctrl+C
    and the line under the canvas give them (see the module): by name, in
    the order the units come, every unit of a name with a state that has
    not left, so two of one name present together both stay; if none, the
    one that left last, which reads 'left'; a unit with no state, 'not in
    the log yet', only when no unit of its name has one."""
    groups: dict = {}
    for unit in units:
        if unit.mark == MARK_BOSS:
            groups.setdefault(unit.name, []).append(unit)
    rows = []
    for same in groups.values():
        here = [unit for unit in same if unit.state is not None and unit.where != LEFT]
        gone = [unit for unit in same if unit.state is not None]
        if here:
            rows += here
        else:
            rows.append(max(gone, key=lambda unit: unit.state.t) if gone else same[0])
    return rows


def add_rows(units, names, selected: str | None = None) -> list:
    """The adds with a row in the table (#302, see the module). Of each
    name of *names* (the ticked enemies'), in the order its units come:
    the adds of that name there at the moment (drawn, or on another map);
    with none there, the one with the latest state, else the first, so the
    name keeps a row to untick, unless a boss has the name, whose row
    unticks it (Lord Falgravn is a boss and, later in his fight, an add:
    ticking the boss gave the table a second row, 'not in the log yet').
    Then the *selected* add, when it has no row yet and Show does not
    leave it out."""
    groups: dict = {}
    bosses = set()
    for unit in units:
        # The name as a tick keeps it (identity trims it), so an add that
        # can be ticked always has the row to untick it by
        ident = ticks.identity(unit)
        name = ident[1] if ident is not None else None
        if unit.mark == MARK_ADD and name in names:
            groups.setdefault(name, []).append(unit)
        elif unit.mark == MARK_BOSS:
            bosses.add(name)
    rows = []
    for name, same in groups.items():
        there = [unit for unit in same if unit.where in _THERE]
        if there:
            rows += there
            continue
        if name in bosses:
            continue
        known = [unit for unit in same if unit.state is not None]
        rows.append(max(known, key=lambda unit: unit.state.t) if known else same[0])
    if selected is not None and all(unit.key != selected for unit in rows):
        rows += [unit for unit in units if unit.key == selected and unit.mark == MARK_ADD
                 and unit.where != HIDDEN]
    return rows


def who_of(unit) -> str | None:
    """A unit in the description's words, never a player's name: its
    number, '3'; a boss's or an add's name; None for any other."""
    if unit.mark == MARK_PLAYER:
        return str(unit.number)
    if unit.mark in (MARK_BOSS, MARK_ADD) and unit.name:
        return unit.name
    return None


# A ticked player the fight table has no row for, and so no number, in the
# description's words
UNNUMBERED = "an unnumbered player"


def ticked_who(unit) -> str | None:
    """who_of for a ticked unit (#302). A player with no number can be
    ticked, and has a trail and a name on the picture, so the description
    does not pass over them: 'an unnumbered player', never their name."""
    return who_of(unit) or (UNNUMBERED if unit.mark == MARK_LOOSE else None)


def listed(words) -> str:
    """'1', '1 and 3', '1, 3 and Lord Falgravn'."""
    words = list(words)
    if len(words) < 2:
        return "".join(words)
    return f"{', '.join(words[:-1])} and {words[-1]}"


def boss_bar(unit) -> tuple:
    """A boss of boss_rows as a row of the boss bars (BossBars)."""
    if unit.state is None:
        return (unit.name, 0, 0, False)
    if unit.where == LEFT:
        return (unit.name, 0, 0, LEFT)
    return (unit.name, unit.state.health, unit.state.health_max, True)


def length_words(length: int) -> str:
    """A trail's length in words: 'last 10 s', 'whole fight so far'."""
    if length == trails.TRAIL_WHOLE:
        return "whole fight so far"
    return f"last {length // 1000} s"


def trail_words(scene, length: int, whose: str, moved: bool = True, ticked=()) -> str:
    """Which trails the canvas draws, in words, never a player's name
    (#246): 'Trail: 3's last 10 s', 'Trails: every player's whole fight so
    far, 3's strongest', 'No trail: no unit selected', 'No trail: 3 has
    not moved in the last 10 s' (*moved* False: the selected unit's trail
    has no line); '' with trails off. *ticked* (#302): the ticked units
    drawn, other than the selected one, as who_of gives them. Their trails
    come first, 'Trails: 1's, Lord Falgravn's and 3's last 10 s'; under
    Every player they are the ones 'in colour'; when the selected unit
    has no trail, the reason follows theirs; one side alone (#465) says
    so, 'Enemy trails only: every enemy's last 10 s, Lord Falgravn's
    strongest', whatever else is selected; and with trails off they
    still have their names, 'Named on the picture: 1 and Lord Falgravn'."""
    ticked = list(dict.fromkeys(ticked))
    if length == trails.TRAIL_OFF:
        return f"Named on the picture: {listed(ticked)}" if ticked else ""
    plain = _trail_words(scene, length, whose, moved, bool(ticked))
    ticked = [f"{who}'s" for who in ticked]
    if not ticked:
        return plain
    if whose != trails.WHOSE_SELECTED:
        return f"{plain}, {listed(ticked)} in colour"
    words = length_words(length)
    if plain.startswith("Trail: "):
        mine = plain[len("Trail: "):-len(words)].strip()
        return f"Trails: {listed(ticked + [mine])} {words}"
    theirs = f"{'Trail' if len(ticked) == 1 else 'Trails'}: {listed(ticked)} {words}"
    return theirs if plain == NO_SELECTION else f"{theirs}. {plain}"


NO_SELECTION = "No trail: no unit selected"


# One side's trails alone (#465): the words before them, the side's marks (a
# selected or ticked unit of one has a trail), those of them drawn one and all,
# whose they are, and what is said with no trail to draw
_SIDES = {trails.WHOSE_FRIENDLY: ("Friendly trails only", FRIENDLY_MARKS, (MARK_PLAYER,),
                                  "every player's", "no player is on the picture"),
          trails.WHOSE_ENEMIES: ("Enemy trails only", ENEMY_MARKS, ENEMY_MARKS,
                                 "every enemy's", "no enemy is on the picture")}


def _whose(unit) -> str:
    """The selected unit's trail's owner, never a player's name."""
    if unit.mark == MARK_PLAYER:
        return f"{unit.number}'s"
    return f"{unit.name}'s" if unit.mark == MARK_BOSS and unit.name else "the selected unit's"


def _trail_words(scene, length: int, whose: str, moved: bool = True, others: bool = False) -> str:
    """trail_words less the ticked units, of which there are *others*."""
    if length == trails.TRAIL_OFF:
        return ""
    unit = next((u for u in scene.units if u.key == scene.selected), None) if scene.selected else None
    if whose in _SIDES:
        title, side, marks, every, none = _SIDES[whose]
        mine = moved and unit is not None and unit.mark in side and unit.where == DRAWN
        if not (mine or others or any(u.mark in marks and u.where == DRAWN for u in scene.units)):
            return f"{title}: {none}"
        return f"{title}: {every} {length_words(length)}" + (f", {_whose(unit)} strongest" if mine else "")
    if unit is not None and unit.where != DRAWN:
        # Selected but not on the picture (another map, gone, not yet, left
        # out by Show): no trail of it is drawn
        if whose == trails.WHOSE_EVERY:
            return f"Trails: every player's {length_words(length)}"
        return "No trail: the selected unit is not drawn"
    who = _whose(unit) if unit is not None else None
    if whose == trails.WHOSE_EVERY:
        return (f"Trails: every player's {length_words(length)}"
                + (f", {who} strongest" if who and moved else ""))
    if who is None:
        return NO_SELECTION
    if not moved:
        mover = who.removesuffix("'s")
        # A trail is of the picture's map only: over the whole fight the
        # unit may have moved on another
        span = "on this map" if length == trails.TRAIL_WHOLE else f"in the {length_words(length)}"
        return f"No trail: {mover} has not moved {span}"
    return f"Trail: {who} {length_words(length)}"


def trail_words_short(length: int, whose: str) -> str:
    """Show's trail choice in words, for its hover: 'the selected
    unit's last 10 s', 'every player's whole fight so far', 'enemies only,
    last 10 s', 'off'."""
    if length == trails.TRAIL_OFF:
        return "off"
    who = {trails.WHOSE_EVERY: "every player's", trails.WHOSE_FRIENDLY: "friendly only,",
           trails.WHOSE_ENEMIES: "enemies only,"}.get(whose, "the selected unit's")
    return f"{who} {length_words(length)}"


def view_words(follows: bool, zoom: float, fitted: bool) -> str:
    """The reader's view in words (#241): 'View follows the group',
    'Zoomed in 2.5x', 'View moved'; '' for the fitted box held still."""
    parts = []
    if follows:
        parts.append("View follows the group")
    # Within 5% of the fitted scale (a fine-step wheel's way back) it is
    # not called zoomed: '1.0x' would say nothing
    if zoom >= 1.05:
        parts.append(f"Zoomed in {zoom:.1f}x")
    elif zoom <= 1 / 1.05:
        parts.append(f"Zoomed out {1 / zoom:.1f}x")
    elif not fitted:
        parts.append("View moved")
    return ". ".join(parts)


def map_words(name: str, walls: bool) -> str:
    """The map the moment is on: 'Map: Lucent Citadel, its walls drawn' with
    *walls* in view; '' with no name."""
    return f"Map: {name}{', its walls drawn' if walls else ''}" if name else ""


def moment_summary(scene, start: int, end: int, trail: str = "", view: str = "",
                   ground: str = "") -> str:
    """The moment in one line, in numbers, never names: '1:50.0 into the
    fight. Lord Falgravn 80%. 12 players, 11 alive. Lowest: 8 at 42%.'; in
    the lead-in, '12 players, 3 alive, 9 not in the log yet'; then the
    trail drawn, the view and the map, when given (trail_words, view_words,
    map_words)."""
    parts = [moment_words(scene.t, start, end)]
    for unit in boss_rows(scene.units):
        state = unit.state
        if state is None:
            parts.append(f"{unit.name} not in the log yet")
        elif unit.where == LEFT:
            parts.append(f"{unit.name} left")
        elif state.health_max > 0:
            parts.append(f"{unit.name} dead" if unit.look == DEAD else
                         f"{unit.name} {share_text(state.health, state.health_max)}")
    players = [unit for unit in scene.units if unit.mark == MARK_PLAYER]
    if players:
        known = [unit for unit in players if unit.state is not None]
        alive = [unit for unit in known if unit.look != DEAD]
        words = f"{len(players)} players, {len(alive)} alive"
        if len(known) < len(players):
            words += f", {len(players) - len(known)} not in the log yet"
        parts.append(words)
        hurt = [unit for unit in alive if 0 < unit.state.health_max
                and unit.state.health < unit.state.health_max]
        if hurt:
            low = min(hurt, key=lambda u: (u.state.health / u.state.health_max, u.number))
            parts.append(f"Lowest: {low.number} at "
                         f"{share_text(low.state.health, low.state.health_max)}")
    parts += [words for words in (trail, view, ground) if words]
    return ". ".join(parts) + "."


# ------------------------------------------------------------- the table --

class PositionsTable(QAbstractTableModel):
    """The units of the moment as rows (see the module): the canvas's
    twin for the keyboard and the screen reader. The first cell of a unit
    that can be ticked is a checkbox (#302): the model keeps no tick, it
    shows the ones it is given and asks for a change (tick_requested).
    It holds no reference to the window."""

    # A unit's selection key and whether to tick it: the reader's click
    tick_requested = Signal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._units: list = []
        self._names = NO_MASK
        self._dark = False
        self._icon = (12, 1.0)  # side, device pixel ratio
        self._ink = None        # the selected row's ink: the table's highlighted text
        # The ticked units (#302): selection key -> its colour's name
        self._ticked: dict = {}
        self._face_side = 0     # the players' icons' side, 0 with none to show
        self._face_icons: dict = {}
        self._muted = None      # the ink of a dead player's figures (#446)
        self._abilities = IconCache()  # Most from's icons (#446)
        # The pictures, kept here and not in the module, so no pixmap
        # outlives the application
        self._icons: dict = {}

    def set_units(self, units, names=None, dark: bool = False, icon_side: int = 12,
                  dpr: float = 1.0, selected_ink: str | None = None, ticked=None,
                  muted=None) -> bool:
        """Show *units* (UnitAt); in place when the rows are the same units.
        When some of them stay, in the order they had, only the rows that
        left go and only the ones that came come (#302: the adds' rows
        change while the players' and the bosses' stay, as a played
        fight's ticked adds come and go; a reset would drop the reader's
        row and scroll the table to its top each time, and taking out
        every row after the first that changed dropped the view's hold on
        the rows after it, a row being pressed among them). With no row
        the same, or the same ones in another order, anew.
        *selected_ink*: the colour a selected row's picture is drawn in;
        *ticked*: the ticked units, selection key -> the name of the
        colour its trail has; *muted*: the colour a dead player's figures
        are greyed in (#446). Whether the rows changed."""
        units = list(units)
        names = names or NO_MASK
        self._muted = muted
        if (dark, (icon_side, dpr), selected_ink) != (self._dark, self._icon, self._ink):
            self._icons.clear()
        old, new = [u.key for u in self._units], [u.key for u in units]
        self._ticked = dict(ticked or {})
        self._names, self._dark = names, dark
        self._icon, self._ink = (icon_side, dpr), selected_ink
        was, now = set(old), set(new)
        stay = [key for key in old if key in now]
        if old != new and (not stay or stay != [key for key in new if key in was]):
            self.beginResetModel()
            self._units = units
            self.endResetModel()
            return True
        for row in range(len(old) - 1, -1, -1):
            if old[row] not in now:
                self.beginRemoveRows(QModelIndex(), row, row)
                del self._units[row]
                self.endRemoveRows()
        for row, unit in enumerate(units):
            if unit.key not in was:
                self.beginInsertRows(QModelIndex(), row, row)
                self._units.insert(row, unit)
                self.endInsertRows()
        self._units[:] = units
        if units:
            self.dataChanged.emit(self.index(0, 0), self.index(len(units) - 1, len(COLUMNS) - 1))
        return old != new

    def ticked(self) -> dict:
        return dict(self._ticked)

    def icon_of(self, unit) -> QIcon:
        """A unit's picture: in the ink, a ticked unit's in its trail's
        colour (#302). On a selected row it is in the selected ink the
        model was given (selected_ink: the highlighted text, on a
        highlight), and with none it is the same picture, given outright
        so that the style makes no tinted one of its own."""
        side, dpr = self._icon
        hue = self._ticked.get(unit.key)
        key = (unit.mark, unit.role, hue)
        icon = self._icons.get(key)
        if icon is None:
            icon = QIcon()
            normal = QPixmap.fromImage(marker_icon(unit.mark, unit.role, side, self._dark, dpr, hue))
            icon.addPixmap(normal, QIcon.Normal)
            icon.addPixmap(normal if self._ink is None else QPixmap.fromImage(
                marker_icon(unit.mark, unit.role, side, self._dark, dpr, self._ink)), QIcon.Selected)
            self._icons[key] = icon
        return icon

    def set_faces(self, side: int) -> bool:
        """The players' own icons (gui.player_icons) before their names,
        *side* px square, when any unit shown has one; whether the names
        have that room now and had not, or the other way round."""
        old, self._face_side = self._face_side, side if any(
            unit.mark == MARK_PLAYER and player_icons.has_icon(unit.name, self._names)
            for unit in self._units) else 0
        return old != self._face_side

    def face_side(self) -> int:
        return self._face_side

    def role_of(self, unit) -> QIcon | None:
        """A player row's role picture for the Role column (#446,
        positions_canvas.role_icon), in the ink, and in the selected ink on
        a selected row as the unit's picture is; None for any other row."""
        if unit.mark != MARK_PLAYER:
            return None
        side, dpr = self._icon
        key = ("role", unit.role)
        icon = self._icons.get(key)
        if icon is None:
            normal = role_icon(unit.role, side, self._dark, dpr)
            if normal is None:
                return None
            icon = QIcon()
            pixmap = QPixmap.fromImage(normal)
            icon.addPixmap(pixmap, QIcon.Normal)
            icon.addPixmap(pixmap if self._ink is None else QPixmap.fromImage(
                role_icon(unit.role, side, self._dark, dpr, self._ink)), QIcon.Selected)
            self._icons[key] = icon
        return icon

    def ability_of(self, unit) -> QIcon | None:
        """Most from's icon (#446): its ability's, a line high, None with
        none."""
        totals = _figures(unit)
        most = totals.most() if totals is not None else None
        if most is None or not most.icon:
            return None
        side, dpr = self._icon
        key = ("ability", most.icon)
        if key not in self._icons:
            image = self._abilities.image(most.icon)
            if image is None:
                self._icons[key] = None
            else:
                pixmap = QPixmap.fromImage(image.scaled(
                    QSize(round(side * dpr), round(side * dpr)), Qt.KeepAspectRatio,
                    Qt.SmoothTransformation))
                pixmap.setDevicePixelRatio(dpr)
                icon = QIcon(pixmap)
                icon.addPixmap(pixmap, QIcon.Selected)
                self._icons[key] = icon
        return self._icons[key]

    def face_of(self, unit) -> QIcon:
        """A player's own icon, still: the rows are read, and the canvas
        beside them moves. An empty picture for every other row, so the
        names stay in line. The selected row's is the same picture, given
        outright so that the style tints none of its own."""
        face = (player_icons.face(unit.name, self._names, self._face_side, self._dark)
                if unit.mark == MARK_PLAYER else None)
        face = face._replace(moves=False) if face is not None else None
        ratio = self._icon[1]
        key = (face, self._face_side, ratio)
        if key not in self._face_icons:
            pixmap = (QPixmap.fromImage(player_icons.image(face, ratio)) if face is not None
                      else QPixmap.fromImage(player_icons.blank(self._face_side, ratio)))
            icon = QIcon(pixmap)
            icon.addPixmap(pixmap, QIcon.Selected)
            self._face_icons[key] = icon
        return self._face_icons[key]

    def units(self) -> list:
        return list(self._units)

    def unit_at(self, row: int):
        return self._units[row] if 0 <= row < len(self._units) else None

    def row_of(self, key) -> int | None:
        for row, unit in enumerate(self._units):
            if unit.key == key:
                return row
        return None

    def rowCount(self, parent=None) -> int:
        return 0 if parent is not None and parent.isValid() else len(self._units)

    def columnCount(self, parent=None) -> int:
        return 0 if parent is not None and parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole and 0 <= section < len(COLUMNS):
            return COLUMNS[section]
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.NoItemFlags
        flags = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        if index.column() == NUMBER_COL and self.tickable(index.row()):
            flags |= Qt.ItemIsUserCheckable
        return flags

    def tickable(self, row: int) -> bool:
        """Whether *row*'s unit can be ticked: whether it has a checkbox."""
        return 0 <= row < len(self._units) and ticks.identity(self._units[row]) is not None

    def setData(self, index, value, role=Qt.EditRole) -> bool:
        """A click on a row's checkbox asks for the tick (tick_requested);
        the cell shows it when the window hands the ticks back."""
        role = int(role.value) if hasattr(role, "value") else int(role)
        if role != _CHECK or index.column() != NUMBER_COL or not self.tickable(index.row()):
            return False
        value = value.value if hasattr(value, "value") else value
        self.tick_requested.emit(self._units[index.row()].key, int(value) == _CHECKED)
        return True

    def data(self, index, role=_DISPLAY):
        role = int(role.value) if hasattr(role, "value") else int(role)
        if role not in (_DISPLAY, _ACCESSIBLE, _DECORATION, _ALIGNMENT, _TOOLTIP, _CHECK,
                        _FOREGROUND):
            return None
        row, column = index.row(), index.column()
        if not 0 <= row < len(self._units):
            return None
        unit = self._units[row]
        if role == _CHECK:
            if column != NUMBER_COL or ticks.identity(unit) is None:
                return None
            return Qt.Checked if unit.key in self._ticked else Qt.Unchecked
        if role == _TOOLTIP and column == NUMBER_COL:
            return TICK_TIP if ticks.identity(unit) is not None else None
        if role == _FOREGROUND:
            # A dead player's figures, kept at their death, greyed (#446)
            return (self._muted if unit.held and self._muted is not None
                    and column in (TAKEN_COL, FROM_COL) else None)
        if role == _TOOLTIP and column in (TAKEN_COL, FROM_COL):
            return plain_tip(from_tip(unit) or "") or None
        if role == _TOOLTIP and column == STATE_COL:
            # The cause of death whole, its time and its killer (#446); a
            # cell cut short, whole
            tip = death_tip(unit, self._names)
            return plain_tip(tip if tip is not None else cell_text(unit, column, self._names))
        if role == _DISPLAY:
            return cell_text(unit, column, self._names, compact())
        if role == _ACCESSIBLE:
            if column == NAME_COL and unit.mark != MARK_BOSS and self._names.hides(unit.name):
                return HIDDEN_NAME
            if column == ROLE_COL:
                return cell_text(unit, column, self._names) or None
            return None
        if role == _DECORATION:
            if column == NAME_COL and self._face_side:
                return self.face_of(unit)
            if column == ROLE_COL:
                return self.role_of(unit)
            if column == FROM_COL:
                return self.ability_of(unit)
            return self.icon_of(unit) if column == NUMBER_COL else None
        if role == _ALIGNMENT:
            return _RIGHT if column in _NUMERIC else None
        # The hover of a name cut short: the name whole; of a role shown
        # as its picture alone, its word
        if column in (NAME_COL, ROLE_COL):
            return plain_tip(cell_text(unit, column, self._names)) or None
        return None


class NameRows(QStyledItemDelegate):
    """The names' cells: their picture is a player's own icon, a line
    high, where the table's iconSize is the number's marker."""

    def initStyleOption(self, option, index) -> None:
        super().initStyleOption(option, index)
        side = index.model().face_side()
        if side:
            option.decorationSize = QSize(side, side)


# ------------------------------------------------------------ the window --

class _WrapLabel(QLabel):
    """A word-wrapped label whose least size is the height of its lines at
    its width, so the window's least size counts every line it shows: a
    QLabel's own least size is one line, and squeezed below the lines, the
    canvas, which keeps its floor, was drawn under the line beneath it (19
    px at the least size at 100% text, 115 px at 200%). Its least size
    hint, not a minimum height: QLabel's height for a width grows to the
    widget's minimum, so a minimum set once never lets the label shrink."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lines_height = 0

    def minimumSizeHint(self) -> QSize:
        hint = super().minimumSizeHint()
        if self.text():
            hint.setHeight(max(hint.height(), self.heightForWidth(self.width())))
        return hint

    def _fit(self) -> None:
        """Have the layout ask again when the lines' height changed."""
        height = self.heightForWidth(self.width()) if self.text() else 0
        if height != self._lines_height:
            self._lines_height = height
            self.updateGeometry()

    def setText(self, text: str) -> None:
        super().setText(text)
        self._fit()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._fit()

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            self._fit()


class _MomentTable(QTableView):
    """The table, leaving a plain Space to the window, which plays or
    pauses (see the module): a QTableView takes Space to select its current
    row, which the arrow keys already do in a table of single rows.

    A press on a row's checkbox is a tick and never a selection (#302).
    The delegate takes the press and the release; a move between them, a
    hand's one pixel, the view takes for a drag across rows, which selects
    the row under the pointer with no threshold. Such a move is left out
    until the button is up."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._on_checkbox = False

    def keyPressEvent(self, event) -> None:
        if _plain_space(event):
            event.ignore()  # on to the window
            return
        super().keyPressEvent(event)

    def in_checkbox(self, pos) -> bool:
        """Whether *pos* (in the viewport) is on a cell's checkbox."""
        index = self.indexAt(pos)
        if not index.isValid() or not index.flags() & Qt.ItemIsUserCheckable:
            return False
        option = QStyleOptionViewItem()
        self.initViewItemOption(option)
        option.rect = self.visualRect(index)
        self.itemDelegateForIndex(index).initStyleOption(option, index)
        return self.style().subElementRect(QStyle.SE_ItemViewItemCheckIndicator, option,
                                           self).contains(pos)

    def mousePressEvent(self, event) -> None:
        self._on_checkbox = (event.button() == Qt.LeftButton
                             and self.in_checkbox(event.position().toPoint()))
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._on_checkbox and event.buttons() & Qt.LeftButton:
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        super().mouseReleaseEvent(event)
        self._on_checkbox = False


def _plain_space(event) -> bool:
    return (event.key() == Qt.Key_Space
            and not event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier
                                         | Qt.ShiftModifier))


class PositionsWindow(QDialog):
    """See the module notes."""

    # The fight the window shows, which its Show in list button asks the
    # main window to select
    show_in_list_requested = Signal(object)
    # The fight and a player's key (their fight-table row's 'unit_id'):
    # open the player window on them
    player_requested = Signal(object, str)
    # The ticks as the settings keep them (positions_ticks.Ticks.to_config),
    # at each change of the reader's: the main window saves them (#302)
    ticks_changed = Signal(object)
    # Show's Map, at the reader's click: the main window saves it (#417)
    outline_changed = Signal(bool)
    # Show's Player icon size, at the reader's click, as the settings keep
    # it (one of ICON_SIZES): the main window saves it (#465)
    icon_size_changed = Signal(int)
    # Other fights (#452, see the module): a step to the fight before (-1)
    # or after (1) the window's in the fight list; the picker opening,
    # which the main window answers at once with set_fight_choices; and
    # the fight picked in it
    fight_step_requested = Signal(int)
    fight_choices_wanted = Signal()
    fight_picked = Signal(object)
    # Play on into the next fight (#452, step 3): the fight after the
    # window's, opened at its start, played on; and its lines read ahead,
    # before the end of the fight playing
    carry_on_requested = Signal()
    read_ahead_wanted = Signal()
    # A click on the instance strip (#452, step 4): that fight, so many ms
    # after its start
    instance_moment_requested = Signal(object, int)
    # Hidden by the reader (not minimised): nothing read ahead is wanted
    hidden = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        self._entry = None
        self._wanted = None        # the locator whose states the window shows or waits for
        self._states = None        # its FightStates, while shown
        self._hits = None          # their FightHits (#446)
        self._boxes: dict = {}
        self._maps: tuple = ()
        self._message = ""
        self._dark = False
        self._given = NO_MASK      # the main window's mask for the fight
        self._names = NO_MASK      # that mask with the locator's players (window_mask)
        self._roster = EMPTY_ROSTER
        self._t = 0
        self._selected = None
        self._shown = dict(SHOWN_BY_DEFAULT)
        self._scene = None
        self._syncing = False
        self._split_done = False
        # Playback (see the module): the moment runs from where it was at
        # the wall clock's time, times the speed
        self._playing = False
        self._speed = SPEEDS[0]
        self._play_from = (0, 0.0)   # (moment, wall ms) the moment is reckoned from
        self._described_at = 0.0     # wall ms of the last update of what a reader reads
        self._wall_ms = wall_ms
        # Trails (#246) and the view that follows the group (#241), of the
        # states held; the trail's choice is kept for the app run, as Show's
        self._trails = None
        self._follow = None
        self._trail_length = trails.TRAIL_DEFAULT
        self._trail_whose = trails.WHOSE_SELECTED
        self._view_frame = None      # the map frame the reader's view was set in
        # The ticked units (#302, see the module): the names ticked, the
        # colour-blind set or not, and the moment's ticked units as the
        # canvas draws them (selection key -> positions_ticks.Follow)
        self._ticks = ticks.Ticks()
        self._colorblind = False
        self._followed: dict = {}
        self._ink_for = (None, None)  # (palette and style, the selected rows' ink)
        # The players' and bosses' rows the columns were last fitted for,
        # and the widest name the name's column has been fitted for since
        # (_fill_table, _fit_adds)
        self._fitted_for = None
        self._adds_fitted = 0
        # map frame -> (positions_map.Place or None, positions_walls.Walls or
        # None) (#417, #418)
        self._places: dict = {}

        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        self.fight_label = _WrapLabel()
        self.fight_label.setWordWrap(True)
        self.fight_label.setTextFormat(Qt.PlainText)
        self.fight_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.show_in_list = QToolButton()
        self.show_in_list.setText(SHOW_IN_LIST_LABEL)
        self.show_in_list.setAutoRaise(True)
        self.show_in_list.setFocusPolicy(Qt.StrongFocus)
        self.show_in_list.clicked.connect(self._on_show_in_list)
        # Other fights (#452): off until the main window says there are
        # some (set_steps)
        self.previous_fight = self._button(PREVIOUS_FIGHT_LABEL, "Previous fight",
                                           PREVIOUS_FIGHT_TIP, self._previous_fight)
        self.next_fight = self._button(NEXT_FIGHT_LABEL, "Next fight", NEXT_FIGHT_TIP,
                                       self._next_fight)
        self.fights_button = QToolButton()
        self.fights_button.setText(FIGHTS_LABEL)
        self.fights_button.setAccessibleName("Fights")
        self.fights_button.setToolTip(FIGHTS_TIP)
        self.fights_button.setPopupMode(QToolButton.InstantPopup)
        self.fights_button.setFocusPolicy(Qt.TabFocus)
        self.fights_menu = QMenu(self)
        self.fights_menu.setAccessibleName("Fights")
        self.fights_menu.aboutToShow.connect(self.fight_choices_wanted)
        self.fights_menu.aboutToHide.connect(self._forget_choices_later)
        self.fights_menu.triggered.connect(self._on_fight_picked)
        self.fights_button.setMenu(self.fights_menu)
        self._choices: list = []       # the picker's fights, while it is open
        self._choice_menus: list = []  # its instances' submenus
        # Play on into the next fight (#452, step 3): the switch, kept for
        # the app run; whether an open is the carry-on's (open), whether to
        # play once the opened fight's states come, and the locator whose
        # next fight was last asked to be read ahead
        self.carry_on_action = QAction(CARRY_ON_ITEM, self)
        self.carry_on_action.setCheckable(True)
        self.carry_on_action.setToolTip(CARRY_ON_TIP)
        self.fights_menu.setToolTipsVisible(True)
        self._carrying = False
        self._play_when_ready = False
        self._ahead_asked = None
        # The instance strip's fights (#452, step 4), while the window's
        # fight is listed
        self._instance: list = []
        for button in (self.previous_fight, self.fights_button, self.next_fight):
            button.setAutoRaise(True)
        self.previous_fight.setEnabled(False)
        self.next_fight.setEnabled(False)
        header.addWidget(self.fight_label, 1)
        header.addWidget(self.show_in_list, 0, Qt.AlignTop)
        layout.addLayout(header)
        self.replayed_label = QLabel(REPLAYED_NOTE)
        self.replayed_label.setWordWrap(True)
        self.replayed_label.setVisible(False)
        layout.addWidget(self.replayed_label)
        self.boss_bars = BossBars()
        self.boss_bars.setVisible(False)
        layout.addWidget(self.boss_bars)

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.canvas = PositionsCanvas()
        self.canvas.unit_clicked.connect(self._on_canvas_clicked)
        self.canvas.view_changed.connect(self._on_view_changed)
        self.canvas.resized.connect(self._on_resized)
        self.elsewhere_label = _WrapLabel()
        self.elsewhere_label.setWordWrap(True)
        self.elsewhere_label.setTextFormat(Qt.PlainText)
        self.elsewhere_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        left_layout.addWidget(self.canvas, 1)
        left_layout.addWidget(self.elsewhere_label)
        self.table = _MomentTable()
        self.model = PositionsTable(self)
        self.table.setItemDelegateForColumn(NAME_COL, NameRows(self.table))
        self.table.setModel(self.model)
        self.table.setAccessibleName("Players and bosses")
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setTabKeyNavigation(False)  # Tab leaves the table for the buttons
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.ElideRight)
        self.table.verticalHeader().setVisible(False)
        # Rows sized to their contents once per new text size or new rows
        # (_fit_table), not at every step: sized to contents, the header
        # asked every cell for its size at each change of the moment
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        # The selection, not the current row: a table given the focus with
        # no current row makes its first row current, unselected, and the
        # window's return to the front picked player 1 by itself
        self.table.selectionModel().selectionChanged.connect(self._on_row_changed)
        self.model.tick_requested.connect(self.set_ticked)
        on_row_activated(self.table, self._on_activated)
        self.splitter.addWidget(left)
        self.small_map = SmallMap()
        # The selected player's hits and heals, under the table (#446)
        self.panel = HitsPanel(icons=self.model._abilities)
        self.table_side = TableSide(self.table, self.small_map, self.panel)
        self.splitter.addWidget(self.table_side)
        self.splitter.setStretchFactor(0, 3)
        self.splitter.setStretchFactor(1, 2)
        layout.addWidget(self.splitter, 1)

        controls = QHBoxLayout()
        self.play_button = self._button(PLAY_TEXT, "Play", PLAY_TIP, self.toggle_play)
        self.speed_box = QComboBox()
        self.speed_box.addItems([f"{speed}x" for speed in SPEEDS])
        self.speed_box.setAccessibleName("Speed")
        self.speed_box.setToolTip(SPEED_TIP)
        # As the buttons: a click leaves the focus where it was
        self.speed_box.setFocusPolicy(Qt.TabFocus)
        self.speed_box.currentIndexChanged.connect(self._on_speed_picked)
        self.previous_death = self._button("◀ Death", "Previous death",
                                           f"Previous death ({key_text('Ctrl+PgUp')})",
                                           self._previous_death)
        self.back = self._button("−1 s", "Back one second",
                                 f"Back a second ({key_text('Ctrl+Left')}); with Shift a tenth",
                                 self._back)
        self.clock = QLabel()
        self.clock.setAccessibleName("Moment")
        self.clock.setTextFormat(Qt.PlainText)
        self.clock.setAlignment(Qt.AlignCenter)
        self.forward = self._button("+1 s", "On one second",
                                    f"On a second ({key_text('Ctrl+Right')}); with Shift a tenth",
                                    self._forward)
        self.next_death = self._button("Death ▶", "Next death",
                                       f"Next death ({key_text('Ctrl+PgDown')})",
                                       self._next_death)
        self.show_button = QToolButton()
        self.show_button.setText("Show")
        self.show_button.setAccessibleName("Show")
        self.show_button.setPopupMode(QToolButton.InstantPopup)
        self.show_button.setFocusPolicy(Qt.TabFocus)
        self.show_menu = QMenu(self)
        self._show_actions = {}
        for mark, words in SHOW_ITEMS:
            action = self.show_menu.addAction(words)
            action.setCheckable(True)
            action.setChecked(SHOWN_BY_DEFAULT[mark])
            action.setToolTip(SHOW_TIPS[mark])
            action.toggled.connect(self._on_shown)
            self._show_actions[mark] = action
        self.show_menu.addSeparator()
        self.outline_action = self.show_menu.addAction(OUTLINE_ITEM)
        self.outline_action.setCheckable(True)
        self.outline_action.setChecked(True)
        self.outline_action.setToolTip(OUTLINE_TIP)
        self.outline_action.triggered.connect(self._on_outline)
        self.icon_menu = self.show_menu.addMenu(ICON_MENU)
        self.icon_menu.menuAction().setToolTip(ICON_MENU_TIP)
        self._icon_size = ICON_SIZES[0]
        self._icon_actions, self._icon_sizes = {}, QActionGroup(self)
        for size, words in ICON_ITEMS:
            action = self.icon_menu.addAction(words)
            action.setCheckable(True)
            action.setChecked(size == self._icon_size)
            action.setData(size)
            self._icon_sizes.addAction(action)
            self._icon_actions[size] = action
        self._icon_sizes.triggered.connect(self._on_icon_size)
        self.show_menu.aboutToShow.connect(self._fill_icon_menu)
        # The trail (#246), items of Show: what the canvas draws (each names
        # the trail: TRAIL_ITEMS). Each choice's value in its action's data,
        # read by one bound method per group: no lambda on a child (see the
        # module)
        self.show_menu.addSeparator()
        self._trail_actions, self._whose_actions = {}, {}
        self._lengths, self._owners = QActionGroup(self), QActionGroup(self)
        for length, words in TRAIL_ITEMS:
            action = self.show_menu.addAction(words)
            action.setCheckable(True)
            action.setChecked(length == self._trail_length)
            action.setData(length)
            self._lengths.addAction(action)
            self._trail_actions[length] = action
        self.show_menu.addSeparator()
        for whose, words in WHOSE_ITEMS:
            action = self.show_menu.addAction(words)
            action.setCheckable(True)
            action.setChecked(whose == self._trail_whose)
            action.setData(whose)
            if whose in WHOSE_TIPS:
                action.setToolTip(WHOSE_TIPS[whose])
            self._owners.addAction(action)
            self._whose_actions[whose] = action
        self._lengths.triggered.connect(self._on_length_picked)
        self._owners.triggered.connect(self._on_whose_picked)
        # Ticks (#302): the fight's units unticked at once
        self.show_menu.addSeparator()
        self.clear_ticks_action = self.show_menu.addAction(CLEAR_TICKS)
        self.clear_ticks_action.setToolTip(CLEAR_TICKS_TIP)
        self.clear_ticks_action.setEnabled(False)
        self.clear_ticks_action.triggered.connect(self.clear_ticks)
        self.show_menu.setToolTipsVisible(True)
        self.show_button.setMenu(self.show_menu)
        self._fill_show_tip()
        # The reader's view (#241): three buttons in the canvas's corner, as
        # a map has them; the controls' row has no room at 200% text
        self.view_tools = QFrame()
        self.view_tools.setFrameShape(QFrame.StyledPanel)
        self.view_tools.setAutoFillBackground(True)
        self.view_tools.setBackgroundRole(QPalette.Base)
        tools = QHBoxLayout(self.view_tools)
        tools.setContentsMargins(2, 2, 2, 2)
        tools.setSpacing(0)
        self.zoom_out_button = self._button("−", "Zoom out", "Zoom out (or the mouse wheel)",
                                            self.zoom_out)
        self.zoom_in_button = self._button("+", "Zoom in",
                                           "Zoom in (or the mouse wheel; drag the picture to move it)",
                                           self.zoom_in)
        self.fit_button = self._button("Fit", "Fit view",
                                       "Back to the fitted view (or double-click the picture)",
                                       self.fit_view)
        for button in (self.zoom_out_button, self.zoom_in_button, self.fit_button):
            button.setAutoRaise(True)
            tools.addWidget(button)
        self.canvas.set_overlay(self.view_tools)
        for widget in (self.previous_death, self.back):
            controls.addWidget(widget)
        controls.addWidget(self.clock)
        for widget in (self.forward, self.next_death):
            controls.addWidget(widget)
        controls.addStretch(1)
        controls.addWidget(self.show_button)
        layout.addLayout(controls)
        self.scrub = ScrubBar()
        self.scrub.moment_requested.connect(self._go_to)
        self.scrub.step_requested.connect(self._step)
        self.scrub.death_requested.connect(self._death_step)
        # Play and the speed beside the bar the moment runs along, not in
        # the row above, which has no room left at 200% text
        playback = QHBoxLayout()
        playback.addWidget(self.play_button, 0, Qt.AlignTop)
        playback.addWidget(self.speed_box, 0, Qt.AlignTop)
        # The instance strip (#452, step 4) under the bar, with no spacing:
        # the window's least height has 15 px to spare at 200% text
        self.instance_strip = InstanceStrip()
        self.instance_strip.picked.connect(self._on_instance_picked)
        bar = QVBoxLayout()
        bar.setSpacing(0)
        bar.addWidget(self.scrub)
        bar.addWidget(self.instance_strip)
        playback.addLayout(bar, 1)
        # The fights' pager (#452) at the row's end, as a player's previous
        # and next track: the bar gives way, where the header's line wrapped
        for button in (self.previous_fight, self.fights_button, self.next_fight):
            playback.addWidget(button, 0, Qt.AlignTop)
        layout.addLayout(playback)

        # Modified keys only (see the module); never Ctrl+H nor the text
        # size keys, which are the main window's, application-wide. The
        # speed keys are other keys on macOS (gui.keys)
        for keys, slot in (("Ctrl+Left", self._back_second), ("Ctrl+Right", self._forward_second),
                           ("Ctrl+Shift+Left", self._back_tenth),
                           ("Ctrl+Shift+Right", self._forward_tenth),
                           ("Ctrl+PgUp", self._previous_death), ("Ctrl+PgDown", self._next_death),
                           ("Ctrl+Up", self._previous_unit), ("Ctrl+Down", self._next_unit),
                           ("Ctrl+,", self.slower), ("Ctrl+.", self.faster),
                           ("Ctrl+T", self.toggle_tick),
                           (PREVIOUS_FIGHT_KEYS, self._previous_fight),
                           (NEXT_FIGHT_KEYS, self._next_fight),
                           (FIGHTS_KEYS, self.fights_button.showMenu)):
            QShortcut(sequence(keys), self, slot)
        QShortcut(QKeySequence(QKeySequence.Copy), self, self._copy_moment)

        # A burst of updates to the fight draws once, on the event loop's
        # next turn, on a timer the window owns
        self._redraw = QTimer(self)
        self._redraw.setSingleShot(True)
        self._redraw.setInterval(0)
        self._redraw.timeout.connect(self._redraw_now)
        # Playback's frames, only while playing (see the module)
        self._play_timer = QTimer(self)
        self._play_timer.setTimerType(Qt.PreciseTimer)
        self._play_timer.setInterval(FRAME_MS)
        self._play_timer.timeout.connect(self._tick)
        # The picker's fights let go once it has closed, on the event loop's
        # next turn: a menu hides before it triggers the action picked
        self._forget_choices = QTimer(self)
        self._forget_choices.setSingleShot(True)
        self._forget_choices.setInterval(0)
        self._forget_choices.timeout.connect(self._clear_choices)

        QWidget.setTabOrder(self.scrub, self.table)
        order = (self.table, self.play_button, self.speed_box, self.previous_death, self.back,
                 self.forward, self.next_death, self.zoom_out_button, self.zoom_in_button,
                 self.fit_button, self.show_button, self.previous_fight, self.fights_button,
                 self.next_fight, self.show_in_list)
        for first, second in pairwise(order):
            QWidget.setTabOrder(first, second)
        self._fit_table()
        self._fit_play_button()
        self._fit_clock()
        self._fill_play_button()
        self.resize(*self._default_size())

    def _button(self, text: str, name: str, tip: str, slot) -> QToolButton:
        button = QToolButton()
        button.setText(text)
        button.setAccessibleName(name)
        button.setToolTip(tip)
        button.setFocusPolicy(Qt.TabFocus)
        button.clicked.connect(slot)
        return button

    # ---- the contract with the main window ----

    @property
    def entry(self):
        """The fight the window shows, None before the first open."""
        return self._entry

    @property
    def wanted_locator(self):
        """The locator whose states the window shows or waits for; None
        while hidden."""
        return self._wanted

    def has_states_for(self, locator) -> bool:
        """Whether the window holds that locator's states already."""
        return locator is not None and self._states is not None and self._states.locator == locator

    def views(self) -> list:
        """The window's FightView pages, for a new text size: none."""
        return []

    def open(self, entry, t_ms: int, unit_key: str | None, dark: bool, names=None,
             listed: bool = True) -> None:
        """Show the fight *entry* at moment *t_ms* (ms since its session's
        BEGIN_LOG, the locator's clock) with *unit_key* selected (a
        player's fight-table 'unit_id'), and bring the window up with the
        focus in the table. Without the states of its locator it says it
        is reading them until reread_done brings them. A link while
        playing pauses: the window shows the link's moment, held still."""
        self._stop_playing()
        # Played on into from the fight before (#452): played once its
        # states are in (set below: dropping the states stops playback, and
        # the wait with it), and the window left where the reader has it
        carried = self._carrying
        self._dark = bool(dark)
        self._given = names or NO_MASK
        self._entry = entry
        locator = getattr(entry, "locator", None)
        self._wanted = locator
        if locator is None:
            self._drop_states(NO_LOCATOR)
        elif not self.has_states_for(locator):
            self._drop_states(READING)
        self._bind()
        self._t = int(t_ms)
        self._selected = str(unit_key) if unit_key else None
        self.replayed_label.setVisible(False)
        self.set_listed(listed)
        self._play_when_ready = carried
        self._draw()
        if carried and self.isVisible():
            # No raise, no focus: the reader may be in another window
            self._play_if_ready()
            return
        was_up = self.isVisible()
        self.show()
        bring_into_reach(self, was_up)
        self.raise_()
        self.activateWindow()
        self._first_split()
        self.table.setFocus()
        self._play_if_ready()

    def reread_done(self, event) -> None:
        """A read the main window ran (fight_reread.RereadEvent): taken
        when it is for the locator the window wants, else dropped; a read
        cancelled says nothing."""
        locator = event.locator
        # Besides the wanted locator, the entry's new one, answered before
        # the redraw that would want it (see the module)
        if locator is not self._wanted and not (
                self._wanted is not None and self._entry is not None and self.isVisible()
                and locator is getattr(self._entry, "locator", None)):
            return
        if event.kind == "cancelled":
            return
        self._wanted = locator
        # New states stop playback (_take_states), and with it the wait
        play = self._play_when_ready
        if event.kind == "loaded" and event.states is not None:
            self._take_states(event.states)
        elif event.kind == "missing":
            self._drop_states(_with_reason(MISSING, event.error))
        else:
            self._drop_states(_with_reason(FAILED, event.error))
        self._bind()
        self._draw()
        self._play_when_ready = play and self._states is not None
        self._play_if_ready()

    def refresh(self, dark: bool, names=None) -> None:
        """Draw again for a theme switch, a flip of Hide names (*names*,
        the new mask; None keeps the one shown) or a new text size."""
        self._dark = bool(dark)
        if names is not None:
            self._given = names
        self._bind()
        if self._entry is not None and self.isVisible():
            self._draw()
            self._fit_table()  # a hidden name's blocks are wider than its letters
            # Once more on the event loop's next turn: a theme switch calls
            # this in the middle of Qt's palette change, before the table
            # has the new palette its pictures' ink is read from
            self._redraw.start()

    def entry_updated(self, entry, dark: bool, names=None) -> None:
        """The fight *entry* changed in place: when it is the window's, it
        is drawn again on the event loop's next turn, once for a burst,
        at the same moment with the same unit selected; its numbers,
        roles and deaths may have changed, and its locator, when the game
        cut it in two and it went on."""
        if entry is not self._entry:
            return
        self._dark = bool(dark)
        if names is not None:
            self._given = names
        if self.isVisible():
            self._redraw.start()

    def rebind(self, entry, names=None) -> None:
        """A Settings replay rebuilt the window's fight as *entry*: the
        window shows it, keeping the states it holds when the new locator
        equals theirs; paused, as for any other fight it is given."""
        self._stop_playing()
        self._entry = entry
        if names is not None:
            self._given = names
        if self._wanted is not None:
            self._wanted = getattr(entry, "locator", None)
        self._bind()
        self.replayed_label.setVisible(False)
        if self.isVisible():
            self._draw()

    def mark_replayed(self) -> None:
        """A Settings replay did not bring the fight back: the window keeps
        it as it was, and says so."""
        self.replayed_label.setVisible(self._entry is not None)

    def set_listed(self, listed: bool) -> None:
        """Whether the window's fight is in the fight list, for Show in
        list."""
        self.show_in_list.setEnabled(bool(listed))
        self.show_in_list.setToolTip(SHOW_IN_LIST_TIP if listed else NOT_LISTED_TIP)

    def set_steps(self, previous: bool, following: bool) -> None:
        """Whether the fight list has a fight to replay before and after
        the window's (#452): the main window says, at each open and as the
        list changes. Off at an end, as the death buttons are."""
        self.previous_fight.setEnabled(bool(previous))
        self.next_fight.setEnabled(bool(following))

    def set_fight_choices(self, groups) -> None:
        """The picker's fights, as it opens (#452, see the module):
        *groups*, the fight list's instances in its order, each (its
        header's words, [(the fight, its line, whether it can be
        replayed), ...])."""
        self._clear_choices()
        menu = self.fights_menu
        # The switch first, the window's own: clear() leaves it be
        menu.addAction(self.carry_on_action)
        menu.addSeparator()
        most = self._menu_most()
        here = next((group for group in groups
                     if any(fight is self._entry for fight, _line, _known in group[1])), None)
        if here is not None:
            self._add_heading(menu, here[0])
            self._add_choices(menu, here[1], most)
        others = [group for group in groups if group is not here]
        if others and here is not None:
            menu.addSeparator()
            self._add_heading(menu, OTHER_INSTANCES)
        spans = _spans(len(others), most)
        for span in spans:
            target = menu
            if len(spans) > 1:
                target = self._submenu(menu, INSTANCES_SPAN.format(first=span.start + 1,
                                                                   last=span.stop))
            for index in span:
                title, fights = others[index]
                self._add_choices(self._submenu(target, title), fights, most)
        if not groups:
            self._add_heading(menu, NO_FIGHTS)

    def _menu_most(self) -> int:
        """How many fights, or instances, one level of the picker lists
        before it splits them into submenus of that many: half the items
        that fit nine tenths of the screen, less the headings, and never
        fewer than MENU_LEAST. Windows' styles do not scroll a menu taller
        than the screen: Qt lays it out in more columns, which run past the
        screen's edge with an instance of hundreds of fights, an overland
        session or an Infinite Archive run, at a large text size. An item's
        height is measured on a menu of the app's style and font."""
        probe = QMenu()
        probe.addAction("Fight")
        one = probe.sizeHint().height()
        probe.addAction("Fight")
        row = max(1, probe.sizeHint().height() - one)
        probe.deleteLater()
        screen = self.screen() or QGuiApplication.primaryScreen()
        height = screen.availableGeometry().height() if screen is not None else 720
        return max(MENU_LEAST, (int(height * 0.9) // row - 3) // 2)

    def fight_choices(self) -> list:
        """The picker's fights while it is filled, in its order, for the
        tests."""
        return list(self._choices)

    @staticmethod
    def _add_heading(menu, words: str) -> None:
        # An item turned off: a menu section's heading is not drawn in
        # Windows' styles (see the module's Trails)
        menu.addAction(_menu_text(words)).setEnabled(False)

    def _submenu(self, menu, words: str):
        sub = menu.addMenu(_menu_text(words))
        self._choice_menus.append(sub)
        return sub

    def _add_choices(self, menu, fights, most: int) -> None:
        """*fights* into *menu*; past *most* of them, in submenus of that
        many, the one holding the window's fight saying so."""
        spans = _spans(len(fights), most)
        for span in spans:
            target = menu
            if len(spans) > 1:
                words = FIGHTS_SPAN.format(first=span.start + 1, last=span.stop)
                if any(fights[index][0] is self._entry for index in span):
                    words = f"{words} · {THIS_FIGHT}"
                target = self._submenu(menu, words)
            for index in span:
                self._add_choice(target, *fights[index])

    def _add_choice(self, menu, fight, line: str, known: bool) -> None:
        action = menu.addAction(_menu_text(line if known else f"{line} · {NO_REPLAY}"))
        action.setEnabled(bool(known))
        if fight is self._entry:
            action.setCheckable(True)
            action.setChecked(True)
        action.setData(len(self._choices))
        self._choices.append(fight)

    def _forget_choices_later(self) -> None:
        self._forget_choices.start()

    def _clear_choices(self) -> None:
        self._forget_choices.stop()
        self.fights_menu.clear()
        for sub in self._choice_menus:
            sub.deleteLater()
        self._choice_menus = []
        self._choices = []

    def _on_fight_picked(self, action) -> None:
        index = action.data()
        if not isinstance(index, int) or not 0 <= index < len(self._choices):
            return
        fight = self._choices[index]
        if fight is not self._entry:
            self.fight_picked.emit(fight)

    def set_instance(self, fights) -> None:
        """The instance strip's fights (#452, step 4): the fights of the
        window's fight's instance in the list's order, each (the fight, its
        line, its length in ms, whether it has a replay, whether it is a
        boss fight); [] when the window's fight is not listed. The main
        window says, as it says the steps."""
        self._instance = [fight for fight, *_rest in fights]
        current = next((index for index, fight in enumerate(self._instance)
                        if fight is self._entry), -1)
        self.instance_strip.set_fights(
            [StripFight(str(line), int(duration), bool(known), bool(boss))
             for _fight, line, duration, known, boss in fights], current)
        self._fill_strip(self._span())

    def _fill_strip(self, span) -> None:
        """The moment's place in the fight on the instance strip: 0 in the
        lead-in, 1 in the tail."""
        if span is None or span[2] <= span[1]:
            self.instance_strip.set_moment(None)
        else:
            self.instance_strip.set_moment((self._t - span[1]) / (span[2] - span[1]))

    def _on_instance_picked(self, index: int, share: float) -> None:
        """A click on the instance strip: that point of that fight, paused,
        as a click on the scrub bar is; in the window's own fight, the
        moment alone."""
        if not 0 <= index < len(self._instance):
            return
        fight = self._instance[index]
        locator = getattr(fight, "locator", None)
        if locator is None:
            return
        offset = round(share * max(0, locator.end_ms - locator.start_ms))
        if fight is self._entry:
            self._go_to(locator.start_ms + offset)
        else:
            self.instance_moment_requested.emit(fight, offset)

    def _carry_on(self) -> None:
        """At the end of a fight played with Play on into the next fight
        (#452): the next fight asked for, which the main window opens at
        its start (open, with _carrying set, plays it once its states are
        in); paused at the end when none came."""
        entry = self._entry
        self._stop_playing()
        self._carrying = True
        try:
            self.carry_on_requested.emit()
        finally:
            self._carrying = False
        if self._entry is entry:
            self._draw()

    def _previous_fight(self) -> None:
        if self.previous_fight.isEnabled():
            self.fight_step_requested.emit(-1)

    def _next_fight(self) -> None:
        if self.next_fight.isEnabled():
            self.fight_step_requested.emit(1)

    # ---- what it holds, for the tests and the main window ----

    def states(self):
        return self._states

    def moment(self) -> int:
        return self._t

    def selected(self) -> str | None:
        return self._selected

    def scene(self):
        return self._scene

    def message(self) -> str:
        return self._message

    def names(self):
        return self._names

    def shown(self) -> dict:
        return dict(self._shown)

    def set_shown(self, mark: str, on: bool) -> None:
        """Turn a mark of the Show menu on or off."""
        self._show_actions[mark].setChecked(bool(on))

    # ---- the trail (#246) and the reader's view (#241) ----

    def trail(self) -> tuple:
        """(length, whose): Show's trail choice."""
        return self._trail_length, self._trail_whose

    def set_trail(self, length: int | None = None, whose: str | None = None) -> None:
        """The trail drawn: *length* one of positions_trails.TRAIL_LENGTHS,
        *whose* one of its WHOSE_ values; None keeps what is set.
        Playing plays on: no moment moves."""
        if length is not None and length in self._trail_actions:
            self._trail_length = length
            self._trail_actions[length].setChecked(True)
        if whose is not None and whose in self._whose_actions:
            self._trail_whose = whose
            self._whose_actions[whose].setChecked(True)
        self._fill_show_tip()
        if self._entry is not None:
            self._draw(sync_table=False, describe=not self._playing)

    def _on_length_picked(self, action) -> None:
        self.set_trail(length=action.data())

    def _on_whose_picked(self, action) -> None:
        self.set_trail(whose=action.data())

    def _fill_show_tip(self) -> None:
        """Show's hover and description say the trail chosen."""
        words = trail_words_short(self._trail_length, self._trail_whose)
        self.show_button.setToolTip(SHOW_TIP.format(words))
        self.show_button.setAccessibleDescription(f"Trail: {words}")

    # ---- the players' icons' size (#465) ----

    def icon_size(self) -> int:
        """The icons' size on the picture, one of ICON_SIZES."""
        return self._icon_size

    def set_icon_size(self, size) -> None:
        """The size as the settings have it (the main window's, at the
        window's making), the normal one for what is none of ICON_SIZES;
        nothing is told back."""
        known = type(size) is int and size in ICON_SIZES
        self._icon_size = size if known else ICON_SIZES[0]
        self._icon_actions[self._icon_size].setChecked(True)
        self.canvas.set_icon_size(self._icon_size)

    def _on_icon_size(self, action) -> None:
        self.set_icon_size(action.data())
        self.icon_size_changed.emit(self._icon_size)

    def _fill_icon_menu(self) -> None:
        on = player_icons.enabled()
        self.icon_menu.menuAction().setEnabled(on)
        self.icon_menu.menuAction().setToolTip(ICON_MENU_TIP if on else ICON_MENU_OFF_TIP)

    # ---- the grey map (#438), the walls (#418) and the small map (#417) ----

    def outline(self) -> bool:
        """Whether Show's Map is on."""
        return self.outline_action.isChecked()

    def set_outline(self, on: bool) -> None:
        """Map as the settings have it (the main window's, at the
        window's making); nothing is told back."""
        self.outline_action.setChecked(bool(on))
        self._fill_map()

    def _on_outline(self, on: bool) -> None:
        self._fill_map()
        if not self._playing:
            self._describe()
        self.outline_changed.emit(bool(on))

    def refresh_map(self) -> None:
        """The map looked for again: the system's contrast has changed."""
        self._places = {}
        self._fill_map()

    def _fill_map(self) -> None:
        """The grey map, the walls and the small map of the moment's map, worked
        out once a fight and map; none with Map off, when no file is read
        either."""
        scene = self._scene
        place = walls = shade = None
        before = self.small_map.place()
        if scene is not None and self._states is not None and self.outline():
            frame = scene.frame
            if frame not in self._places:
                frames = self._states.frames
                texture = frames[frame].texture if 0 <= frame < len(frames) else ""
                fitted, lines = self._boxes.get(frame), map_outlines.walls(texture)
                if positions_shade.enabled():
                    shade = positions_shade.read(map_outlines.shade_file(texture))
                place = place_of(texture, fitted, self._follow.usual_side(frame), shade)
                if drawn(lines, fitted, shade is not None):
                    walls = Walls(lines, self._follow.follows(frame))
                if lines:
                    self._places[frame] = (place, walls, shade)
                # else no walls, or the file could not be read just now: asked
                # again at the next moment, which costs a look-up
            else:
                place, walls, shade = self._places[frame]
        self.canvas.set_shade(shade)
        self.canvas.set_walls(walls)
        self.small_map.set_place(place, scene.frame_name if scene is not None else "")
        if place is not before:
            self.table_side.arrange()
        self._mark_view()

    def _mark_view(self) -> None:
        """The small map's rectangle where the canvas looks."""
        self.small_map.set_view(self.canvas.visible_box())

    # ---- ticks (#302, see the module) ----

    def set_ticks(self, stored) -> None:
        """The ticks as the settings hold them (the main window's, at the
        window's making); nothing is told back."""
        self._ticks = ticks.Ticks.from_config(stored)
        self._ticks.session = self._session()
        if self._entry is not None and self.isVisible():
            self._draw()

    def set_colorblind(self, on: bool) -> None:
        """Settings' colour-blind colours, for the ticked units' too."""
        if bool(on) == self._colorblind:
            return
        self._colorblind = bool(on)
        if self._entry is not None and self.isVisible():
            self._draw(sync_table=False, describe=not self._playing)

    def ticked(self) -> dict:
        """The moment's ticked units: selection key -> how each is drawn
        (positions_ticks.Follow)."""
        return dict(self._followed)

    def set_ticked(self, key: str, on: bool) -> None:
        """Tick or untick the unit of selection key *key*, one of the
        fight's at the moment; every unit of its name with it. Playing
        plays on: no moment moves."""
        scene = self._scene
        unit = next((u for u in scene.units if u.key == key), None) if scene is not None else None
        if unit is None or not self._ticks.set(unit, on):
            return
        self._ticks_changed()

    def toggle_tick(self) -> None:
        """Tick the selected unit, or untick it (Ctrl+T): a unit with a
        row, which a selected add has."""
        row = self.model.row_of(self._selected) if self._selected else None
        unit = self.model.unit_at(row) if row is not None else None
        if unit is not None:
            self.set_ticked(unit.key, unit.key not in self._followed)

    def clear_ticks(self) -> None:
        """Untick every unit of the fight shown (Show's last item)."""
        if self._scene is not None and self._ticks.clear(self._scene.units):
            self._ticks_changed()

    def _ticks_changed(self) -> None:
        """Drawn with the new ticks, the table too (a ticked add keeps its
        row, an unticked one loses it), and the main window told. The
        table stays where the reader scrolled it, held still as well: the
        checkbox clicked is seldom the selected row's, and scrolling to
        that one would take the row from under the pointer."""
        if self._entry is not None:
            self._draw(sync_table=False)
        self.ticks_changed.emit(self._ticks.to_config())

    def follows(self) -> bool:
        """Whether the view follows the group at the moment's map frame."""
        scene = self._scene
        return (self._follow is not None and scene is not None
                and self._follow.follows(scene.frame))

    def zoom_in(self) -> None:
        self.canvas.zoom_by(BUTTON_ZOOM)

    def zoom_out(self) -> None:
        self.canvas.zoom_by(1 / BUTTON_ZOOM)

    def fit_view(self) -> None:
        """Back to the fitted view: no zoom, no pan."""
        self.canvas.reset_view()

    def _on_view_changed(self) -> None:
        """The reader zoomed or moved the view: the buttons, and, held
        still, what a reader reads (while playing, the next describing
        frame says it)."""
        self._fill_view_buttons()
        self._mark_view()
        if not self._playing and self._scene is not None:
            self._describe()

    def _on_resized(self) -> None:
        """The canvas shows more of the map or less: the small map's
        rectangle, and whether the reader is told of walls."""
        self._mark_view()
        if not self._playing and self._scene is not None:
            self._describe()

    def _fill_view_buttons(self) -> None:
        """Off only with no picture; never turned off under the focus (see
        the module): at a limit, or fitted, a press does nothing."""
        have = self._scene is not None and self._scene.box is not None
        for button in (self.zoom_in_button, self.zoom_out_button, self.fit_button):
            if button.isEnabled() != have:
                button.setEnabled(have)

    # ---- playback (see the module) ----

    def is_playing(self) -> bool:
        return self._playing

    def speed(self) -> int:
        return self._speed

    def play(self) -> None:
        """Play the fight on from the moment shown, at the speed picked;
        from the fight's start when the moment is at or past its end.
        Nothing without the fight's states."""
        if self._playing or self._states is None or self._entry is None:
            return
        span = self._span()
        if span is None:
            return
        if self._t >= span[2]:
            self._t = span[1]
        # The next fight's read ahead asked for again as this play nears
        # the end: a link or a list change drops the one held (MainWindow)
        self._ahead_asked = None
        self._playing = True
        now = self._wall_ms()
        self._play_from = (self._t, now)
        self._described_at = now
        self._play_timer.start()
        self._draw(sync_table=False)

    def pause(self) -> None:
        """Hold the moment shown: every mark back at its last logged place,
        and the table, the descriptions and the bar complete. While the
        window waits to play a fight played on into (#452), the wait ends:
        a minimised window, which pauses, plays nothing unseen."""
        if not self._playing:
            if self._play_when_ready:
                self._play_when_ready = False
                self._fill_play_button()
            return
        self._stop_playing()
        self._draw()

    def toggle_play(self) -> None:
        """Play or pause; while the window waits for the states of a fight
        played on into (#452), a pause, which ends the wait."""
        if self._playing:
            self.pause()
        elif self._play_when_ready:
            self._play_when_ready = False
            self._fill_play_button()
        else:
            self.play()

    def _play_if_ready(self) -> None:
        """Play the fight played on into once its states are in (#452)."""
        if self._play_when_ready and self._states is not None:
            self._play_when_ready = False
            self.play()

    def set_speed(self, speed: int) -> None:
        """Play at *speed* (one of SPEEDS, the nearest when outside them):
        while playing, on from the moment reached at the old speed."""
        speed = max(SPEEDS[0], min(SPEEDS[-1], int(speed)))
        if speed != self._speed:
            if self._playing:
                now = self._wall_ms()
                self._play_from = (self._moment_at(now), now)
            self._speed = speed
        index = SPEEDS.index(speed)
        if self.speed_box.currentIndex() != index:
            self.speed_box.blockSignals(True)
            self.speed_box.setCurrentIndex(index)
            self.speed_box.blockSignals(False)

    def slower(self) -> None:
        self.set_speed(self._speed - 1)

    def faster(self) -> None:
        self.set_speed(self._speed + 1)

    def _on_speed_picked(self, index: int) -> None:
        if 0 <= index < len(SPEEDS):
            self.set_speed(SPEEDS[index])

    def _moment_at(self, now: float) -> int:
        """The moment playback has reached at the wall clock's *now*."""
        t0, wall0 = self._play_from
        return t0 + round((now - wall0) * self._speed)

    def _stop_playing(self) -> None:
        """Playback off, the timer stopped, and no wait to play a fight
        played on into (#452); nothing redrawn."""
        self._play_timer.stop()
        self._play_when_ready = False
        if self._playing:
            self._playing = False
            self._fill_play_button()

    def _tick(self) -> bool:
        """A frame of playback: the moment from the wall clock, the picture
        glided, and once a DESCRIBE_MS what a reader reads; at the fight's
        end, paused there. Whether it updated what a reader reads."""
        if not self._playing:
            return False
        span = self._span()
        if span is None or self._states is None or self._entry is None:
            self._stop_playing()
            return False
        now = self._wall_ms()
        t = self._moment_at(now)
        carry_on = self.carry_on_action.isChecked() and self.next_fight.isEnabled()
        if (carry_on and t >= span[2] - READ_AHEAD_MS
                and self._ahead_asked is not self._states.locator):
            # Once a fight: the next fight's lines read while this one ends
            self._ahead_asked = self._states.locator
            self.read_ahead_wanted.emit()
        if t >= span[2]:
            self._t = span[2]
            if carry_on:
                self._carry_on()
            else:
                self.pause()
            return True
        self._t = t
        describe = now - self._described_at >= DESCRIBE_MS
        if describe:
            self._described_at = now
        self._draw(sync_table=False, describe=describe)
        return describe

    def _fill_play_button(self) -> None:
        # Pause while the window waits to play a fight played on into
        # (#452): it ends the wait
        playing = self._playing or self._play_when_ready
        button = self.play_button
        name = "Pause" if playing else "Play"
        if button.accessibleName() != name:
            button.setText(PAUSE_TEXT if playing else PLAY_TEXT)
            button.setAccessibleName(name)
            button.setToolTip(PAUSE_TIP if playing else PLAY_TIP)
        button.setEnabled(playing or (self._states is not None and self._entry is not None))

    def _fit_play_button(self) -> None:
        """The play button as wide as its wider text at the font in force,
        so a press never moves the controls after it."""
        button = self.play_button
        shown = button.text()
        widths = []
        for text in (PLAY_TEXT, PAUSE_TEXT):
            button.setText(text)
            widths.append(button.sizeHint().width())
        button.setText(shown)
        button.setMinimumWidth(max(widths))

    def _fit_clock(self) -> None:
        """The clock as wide as its widest moment at the font in force,
        and fixed: its text changes at each tenth while playing, and a
        label free to change its size asks the whole window for a layout
        each time (measured: 60 in 300 frames)."""
        metrics = self.clock.fontMetrics()
        self.clock.setFixedSize(metrics.horizontalAdvance(CLOCK_TEMPLATE) + scaled_px(8),
                                metrics.height())

    # ---- binding and drawing ----

    def _take_states(self, states) -> None:
        self._stop_playing()  # new states are a new reading: paused
        self._scene = None  # the old reading's: the view's reset below describes nothing
        self._states = states
        self._hits = FightHits(states, self._entry) if states.hits is not None else None
        self._boxes = fit_boxes(states)
        self._maps = map_change_times(states)
        self._trails = trails.TrailSet(states)
        self._follow = trails.FollowView(states, self._boxes, box_of, FIT_KINDS)
        self._places = {}
        self._view_frame = None
        self.canvas.reset_view()  # another fight's view
        self._message = ""

    def _drop_states(self, message: str) -> None:
        self._stop_playing()
        self._states = None
        self._hits = None
        self._boxes = {}
        self._maps = ()
        self._trails = None
        self._follow = None
        self._places = {}
        self._view_frame = None
        self.canvas.set_trails(None, self._trail_length, self._trail_whose, 0)
        self._followed = {}
        self.canvas.set_followed({})
        self._message = message

    def _bind(self) -> None:
        """The roster and the mask from the entry as it is now."""
        entry = self._entry
        self._roster = roster_of(entry) if entry is not None else EMPTY_ROSTER
        locator = getattr(entry, "locator", None)
        if locator is None and self._states is not None:
            locator = self._states.locator
        self._names = window_mask(self._given, locator)
        self._ticks.session = self._session()
        if self._hits is not None and entry is not None:
            self._hits.bind(entry)

    def _session(self) -> str:
        """The stamp of the logging session of the fight shown, by which an
        anonymous member's tick is kept (positions_ticks, #308)."""
        return str(getattr(self._entry, "session_stamp", "") or "")

    def _redraw_now(self) -> None:
        if self._entry is None or not self.isVisible():
            return
        locator = getattr(self._entry, "locator", None)
        if locator is not self._wanted:
            self._wanted = locator
            if not self.has_states_for(locator):
                self._drop_states(READING if locator is not None else NO_LOCATOR)
        self._bind()
        self._draw()

    def _span(self):
        """(range start, fight start, fight end, range end), ms since
        BEGIN_LOG: the states' first line, else LEAD_MS before the
        fight, to TAIL_MS after it; None with no locator."""
        states = self._states
        locator = states.locator if states is not None else getattr(self._entry, "locator", None)
        if locator is None:
            return None
        first = locator.start_ms - LEAD_MS
        if states is not None and states.range_start_ms is not None:
            first = min(states.range_start_ms, locator.start_ms)
        return first, locator.start_ms, locator.end_ms, locator.end_ms + TAIL_MS

    def _draw(self, sync_table: bool = True, describe: bool = True) -> None:
        """Everything for the moment: the header, the canvas, the table,
        the boss bars, the line under the canvas, the scrub bar, the
        buttons. While playing, the places glide, and a frame that does
        not *describe* (see the module) moves only the picture, the clock,
        the boss bars' paint and the bar's mark: the rest waits for one
        that does."""
        entry = self._entry
        if entry is None:
            return
        self.canvas.set_moving(self._playing)
        span = self._span()
        if span is not None:
            self._t = max(span[0], min(span[3], self._t))
        start, end = (span[1], span[2]) if span is not None else (self._t, self._t)
        self.clock.setText(fight_clock(self._t - start) if span is not None else "")
        if self._states is not None:
            self.canvas.set_trails(self._trails, self._trail_length, self._trail_whose, start)
        if not describe:
            if self._states is not None:
                self._scene = self._build_scene()
                self._keep_view()
                self._follow_ticked()
                self.canvas.set_scene(self._scene, self._names)
                self._fill_map()
                self._fill_bosses(describe=False)
            if span is not None:
                self.scrub.move_to(self._t)
            self._fill_strip(span)
            return
        self.fight_label.setText(header_line(entry, self._t - start if span is not None else None))
        title = str(getattr(entry, "boss_name", "") or getattr(entry, "zone_name", "") or "")
        self.setWindowTitle(f"{TITLE} – {title}" if title else TITLE)
        rows_changed = False
        scrolled = self._table_scroll()
        if self._states is None:
            self._scene = None
            self._followed = {}
            self.canvas.set_followed({})
            self.canvas.set_message(self._message)
            self._fill_table([])
            self.panel.show_nothing(self._message or NO_PLAYER)
            self.boss_bars.set_bosses([])
            self.elsewhere_label.setText("")
            self._fill_map()
            summary = self._message
        else:
            self._scene = self._build_scene()
            self._keep_view()
            self._follow_ticked()
            self.canvas.set_scene(self._scene, self._names)
            rows_changed = self._fill_table(self._table_units())
            self._fill_panel(start)
            self._fill_bosses()
            self.elsewhere_label.setText(self._elsewhere_text())
            self._fill_map()
            summary = self._summary(start, end)
        self.canvas.setAccessibleDescription(summary)
        self.table.setAccessibleDescription(summary)
        self._fill_view_buttons()
        self.clear_ticks_action.setEnabled(bool(self._followed))
        # A frame of playback leaves the table where the reader scrolled it:
        # its rows are the same units unless a ticked add came or went
        # (#302). Then the selected row is selected again, if its row was
        # among those that went and came, and the table put back where it
        # was: a view scrolls to a new current row by itself, sideways to
        # its first column too
        if sync_table or rows_changed:
            self._sync_table(scroll=sync_table)
            if not sync_table:
                for bar, value in scrolled:
                    bar.setValue(value)
        self._fill_scrub(span)
        self._fill_strip(span)
        self._fill_buttons()
        self._fill_play_button()

    def _build_scene(self):
        """The moment's Scene, glided while playing (build_scene), its box
        the group's in a frame where the view follows it."""
        self._resolve_selected()
        return build_scene(self._states, self._roster, self._t, self._selected, self._shown,
                           self._boxes, glide=self._playing, follow=self._follow,
                           kept=self._ticks.enemy_names())

    def _follow_ticked(self) -> None:
        """The scene's ticked units, with their colours, to the canvas."""
        self._followed = (self._ticks.followed(self._scene.units, is_dark(self.canvas),
                                               self._colorblind) if len(self._ticks) else {})
        self.canvas.set_followed(self._followed)

    def _table_units(self) -> list:
        """The table's rows: the players and the bosses, then the adds
        with one (add_rows); a player's with their figures (_with_figures)."""
        units = self._scene.units
        return ([self._with_figures(unit) for unit in units if unit.mark in _TABLE_MARKS]
                + add_rows(units, self._ticks.enemy_names(), self._selected))

    def _died_at(self, unit) -> int | None:
        """The moment (ms since BEGIN_LOG) of a dead player's death the
        fight counts, at or before the moment: their figures stay there
        (#446). None for a living player, and for one whose health came to
        0 before the death is counted (DEATH_AHEAD_MS): their window would
        hold hits after the moment."""
        if unit.look != DEAD or unit.death is None or self._states is None:
            return None
        died = self._states.locator.start_ms + unit.death[0]
        return died if died <= self._t else None

    def _with_figures(self, unit):
        """A player row with their hps, a healer's, and the Totals of the
        hits and heals on them in the window (#446, gui.positions_hits)."""
        hits = self._hits
        if hits is None or unit.mark not in _HIT_MARKS:
            return unit
        died = self._died_at(unit)
        window = hits.window(unit.unit_key, self._t, died)
        start = self._states.locator.start_ms
        hps = hits.recent_hps(unit.unit_key, self._t - start) if unit.role == "H" else None
        return unit._replace(hps=hps, taken=totals_of(window) if window is not None else None,
                             held=died is not None)

    def _fill_panel(self, start: int) -> None:
        """The panel: the selected player's hits and heals (#446)."""
        unit = next((unit for unit in self.model.units() if unit.key == self._selected), None)
        hits = self._hits
        if unit is None or unit.mark not in _HIT_MARKS or hits is None:
            words = NO_PLAYER if hits is not None or self._states is None else \
                "This fight's hits were not read."
            self.panel.show_nothing(words)
            return
        died = self._died_at(unit)
        window = hits.window(unit.unit_key, self._t, died)
        if window is None:
            self.panel.show_nothing(NO_PLAYER)
            return
        name = self._names.text(unit.name)
        who = f"{unit.number}  {name}" if unit.number is not None else name
        killed = ""
        if died is not None:
            _into, ability, killer = unit.death
            killer = self._names.text(killer)
            what = f"{ability} ({killer})" if ability and killer else ability or killer
            killed = f"Killed by {what}" if what else ""
        self.panel.show_window(
            heading_words(who, window.length_ms,
                          fight_clock(died - start) if died is not None else None),
            killed, window, self._names, unit.key)

    def _keep_view(self) -> None:
        """The reader's view is kept from moment to moment, and fitted
        again when the moment's map frame is another (see the module)."""
        frame = self._scene.frame if self._scene is not None else None
        if self._view_frame is not None and frame != self._view_frame:
            self.canvas.reset_view()
        self._view_frame = frame

    def _summary(self, start: int, end: int) -> str:
        """moment_summary with the trails and the view in words; a selected
        unit's trail with no line (it stood throughout) said so, and a
        ticked unit's left out of the trails listed (#302: its row's
        checkbox says it is ticked). With trails off every ticked unit
        drawn is listed, as named on the picture."""
        selected = self._scene.selected
        lined = {unit.key for unit, stroke in self.canvas.trail_strokes() if stroke.paths}
        moved = selected in lined
        off = self._trail_length == trails.TRAIL_OFF
        ticked = [ticked_who(unit) for unit in self._scene.units
                  if unit.key in self._followed and unit.key != selected and unit.where == DRAWN
                  and (off or unit.key in lined)]
        return moment_summary(self._scene, start, end,
                              trail_words(self._scene, self._trail_length, self._trail_whose, moved,
                                          [who for who in ticked if who]),
                              view_words(self.follows(), self.canvas.zoom(),
                                         self.canvas.view_is_fitted()),
                              map_words(self._scene.frame_name, self._walls_in_view()))

    def _walls_in_view(self) -> bool:
        walls = self.canvas.walls()
        return walls is not None and walls.in_view(self.canvas.visible_box())

    def _describe(self) -> None:
        """What a reader reads of the canvas and the table, again."""
        span = self._span()
        if span is None or self._scene is None:
            return
        summary = self._summary(span[1], span[2])
        self.canvas.setAccessibleDescription(summary)
        self.table.setAccessibleDescription(summary)

    def _resolve_selected(self) -> None:
        """A key from open() that names no player: the unit of that key
        with a state at the moment, or the last to arrive."""
        key = self._selected
        if key is None or self._states is None:
            return
        tracks = self._states.tracks
        if key in self._roster.numbers or any(unit_key_of(track) == key for track in tracks):
            return
        matches = [track for track in tracks if track.unit is not None and track.unit.key == key]
        if matches:
            present = [track for track in matches if track.at(self._t) >= 0]
            self._selected = unit_key_of((present or matches)[-1])

    def _fill_bosses(self, describe: bool = True) -> None:
        """The boss bars, and the room of the lines the fight may still
        add to them, kept free beside the canvas (positions_map)."""
        units = self._scene.units
        self.boss_bars.set_bosses([boss_bar(unit) for unit in boss_rows(units)], describe=describe)
        self.table_side.keep(self.boss_bars.to_come(sum(unit.mark == MARK_BOSS for unit in units)))

    def _fill_table(self, units) -> bool:
        """The table's rows; whether they are other units than before."""
        side = max(10, scaled_px(12))
        # The icons' ink from the table's own palette, as the canvas reads
        # its colours; a selected row's as the style marks the row
        # (selected_ink), a ticked unit's in its trail's colour (#302)
        ticked = {key: follow.colour.name() for key, follow in self._followed.items()}
        # No selection the rows' own going makes is the reader's: when the
        # current row is among those removed, a single-selection view
        # selects its neighbour by itself, which read as a choice made the
        # boss the selected unit and drew again in the middle of this
        # (#302, found by a ticked add leaving while another add was
        # selected). The caller selects the selected unit's row again.
        syncing, self._syncing = self._syncing, True
        try:
            rows = self.model.set_units(units, self._names, is_dark(self.table), side,
                                        self.devicePixelRatioF(), self._selected_ink(), ticked,
                                        self.table.palette().color(QPalette.PlaceholderText))
        finally:
            self._syncing = syncing
        # Every column is fitted again for other players and bosses, as it
        # was before the adds had rows. An add's row comes and goes with a
        # click on the picture and, ticked, while a fight plays: fitting
        # then made the columns jump each time and dropped the widths the
        # reader had dragged, so it only widens the name's column, once a
        # name (_fit_adds)
        fixed = tuple(unit.key for unit in units if unit.mark != MARK_ADD)
        # The State column is as wide as the fight's causes of death
        # (_state_width): another fight of the same units fits it again
        # (the review of #482)
        causes = tuple(sorted({death[3] for death in self._roster.deaths}))
        faces = self.model.set_faces(QFontMetrics(self.table.font()).height())
        icons = self.table.iconSize() != QSize(side, side) or faces
        if icons:
            self.table.setIconSize(QSize(side, side))
        if icons or (fixed, causes) != self._fitted_for:
            self._fitted_for = (fixed, causes)
            self._fit_table()
            self._first_split()
        elif rows:
            self._fit_adds()
        self.table_side.set_rows(len(fixed))
        return rows

    def _fit_adds(self) -> None:
        """The name's column wide enough for an add's name longer than any
        it was fitted for, and no column narrower: a name that fitted
        before leaves the width where the reader has it."""
        grid = 1 if self.table.showGrid() else 0
        needed = max((self.table.sizeHintForIndex(self.model.index(row, NAME_COL)).width() + grid
                      for row, unit in enumerate(self.model.units()) if unit.mark == MARK_ADD),
                     default=0)
        if needed > self._adds_fitted:
            self._adds_fitted = needed
            if self.table.columnWidth(NAME_COL) < needed:
                self.table.setColumnWidth(NAME_COL, needed)

    def _selected_ink(self) -> str | None:
        """selected_ink of the table, asked of the style once a palette
        and style: the table is filled at every step and every second of
        playback."""
        key = (self.table.palette().cacheKey(), self.table.style().objectName())
        if self._ink_for[0] != key:
            self._ink_for = (key, selected_ink(self.table))
        return self._ink_for[1]

    def _table_scroll(self) -> list:
        """Where the reader has scrolled the table: (bar, value) of each."""
        return [(bar, bar.value())
                for bar in (self.table.horizontalScrollBar(), self.table.verticalScrollBar())]

    def _sync_table(self, scroll: bool = True) -> None:
        """Select the selected unit's row, or none, and *scroll* to it."""
        row = self.model.row_of(self._selected)
        selection = self.table.selectionModel()
        self._syncing = True
        try:
            if row is None:
                selection.clear()
            else:
                index = self.model.index(row, 0)
                if self.table.currentIndex().row() != row or not selection.isRowSelected(row):
                    selection.setCurrentIndex(index, QItemSelectionModel.ClearAndSelect
                                              | QItemSelectionModel.Rows)
                if scroll:
                    self.table.scrollTo(index)
        finally:
            self._syncing = False

    def _elsewhere_text(self) -> str:
        """'Map: Floor (2 of 3) · Not on this map: 6, 11 · Not in the log
        yet: 12': the map the canvas shows, then who it does not draw,
        players by number (the table names them), bosses by name, as
        boss_rows gives them: a boss that left is not named, and one is
        not in the log yet only while no unit of its name is. Under the
        canvas, where it covers no unit."""
        away, not_yet = [], []
        players = [(str(unit.number), unit) for unit in self._scene.units
                   if unit.mark == MARK_PLAYER]
        bosses = [(unit.name, unit) for unit in boss_rows(self._scene.units)]
        for who, unit in players + bosses:
            if unit.where in (OTHER_MAP, OFF_MAP):
                away.append(who)
            elif unit.where == NOT_YET:
                not_yet.append(who)
        parts = []
        frames = len(self._states.frames) if self._states is not None else 0
        if self._scene.frame_name:
            parts.append(f"Map: {self._scene.frame_name}"
                         + (f" ({self._scene.frame + 1} of {frames})" if frames > 1 else ""))
        if away:
            parts.append("Not on this map: " + ", ".join(_counted(away)))
        if not_yet:
            parts.append("Not in the log yet: " + ", ".join(_counted(not_yet)))
        return " · ".join(parts)

    def _fill_scrub(self, span) -> None:
        if span is None:
            self.scrub.set_fight(0, 0, 0, 1)
            self.scrub.set_moment(0, "")
            return
        deaths = [death[0] for death in self._roster.deaths]
        self.scrub.set_fight(*span, deaths=deaths, maps=self._maps)
        length = clock(getattr(self._entry, "duration_s", 0))
        self.scrub.set_moment(self._t, f"{moment_words(self._t, span[1], span[2])}, of {length}")

    def _fill_buttons(self) -> None:
        self.previous_death.setEnabled(self._death_index(-1) is not None)
        self.next_death.setEnabled(self._death_index(1) is not None)
        span = self._span()
        self.back.setEnabled(span is not None and self._t > span[0])
        self.forward.setEnabled(span is not None and self._t < span[3])

    def _first_split(self) -> None:
        """The splitter's first share: the table as wide as its columns,
        up to TABLE_SHARE of the window; the reader's share kept after.
        Made once the table has its first rows, fitted (#446): made at the
        open, before the fight's states came, it was the width of the
        headers and the templates, 55 px short at 100% text, which put the
        DPS column out of sight (see the module)."""
        if self._split_done or not self.model.rowCount() or not self.isVisible():
            return
        self._split_done = True
        self.layout().activate()
        # The panes' room: the splitter's width less its handle, which the
        # table was short by when it counted
        total = max(1, sum(self.splitter.sizes()) or self.splitter.width())
        table = min(self._table_width(), int(total * TABLE_SHARE))
        self.splitter.setSizes([total - table, table])

    def _table_width(self) -> int:
        header = self.table.horizontalHeader()
        width = sum(header.sectionSize(column) for column in range(len(COLUMNS))
                    if not self.table.isColumnHidden(column))
        return width + 2 * self.table.frameWidth() + self.table.verticalScrollBar().sizeHint().width()

    def _fit_table(self) -> None:
        """Every column as wide as its widest text at the text size in
        force, the moment's or its template's (TEMPLATES); the health as a
        share above COMPACT_ABOVE; the State column as wide as the fight's
        longest cause of death, up to STATE_MOST, and Most from as wide as
        FROM_MOST, whatever the moment's (#446)."""
        small = compact()
        self.table.resizeColumnsToContents()
        # The rows as high as their text and picture need (a QTableView
        # keeps 30 px rows at every text size: see the module)
        header = self.table.verticalHeader()
        style = self.table.style()
        row = max(self.table.sizeHintForRow(0) if self.model.rowCount() else 0,
                  self.table.fontMetrics().height() + 4, self.table.iconSize().height() + 4,
                  # The checkbox (#302), whose height no text size changes;
                  # row 0 may be a player with none
                  style.pixelMetric(QStyle.PM_IndicatorHeight, None, self.table) + 2)
        header.setMinimumSectionSize(min(header.minimumSectionSize(), row))
        header.setDefaultSectionSize(row)
        metrics = QFontMetrics(self.table.font())
        pad = metrics.horizontalAdvance("M") + scaled_px(4)
        for column, template in TEMPLATES.items():
            if column == HEALTH_COL and small:
                template = COMPACT_HEALTH
            if column == ROLE_COL and small:
                template = ""
            least = metrics.horizontalAdvance(template) + pad
            if column in (NUMBER_COL, ROLE_COL, FROM_COL):
                least += self.table.iconSize().width() + scaled_px(4)
            if self.table.columnWidth(column) < least or column == FROM_COL:
                self.table.setColumnWidth(column, least)
        self.table.setColumnWidth(STATE_COL, self._state_width(metrics, pad))
        self._fit_number(metrics, row)
        self._adds_fitted = self.table.columnWidth(NAME_COL)

    def _state_width(self, metrics, pad: int) -> int:
        """The State column's width (#446): its template's or the fight's
        longest cause of death's, whichever is wider, and never wider than
        STATE_MOST, so that stepping the moment never moves the columns
        and one long name does not take the canvas's room."""
        texts = [TEMPLATES[STATE_COL]] + [f"{DEAD_WORD}{death[3]}"
                                          for death in self._roster.deaths if death[3]]
        widest = max(metrics.horizontalAdvance(text) for text in texts)
        return min(widest, metrics.horizontalAdvance(STATE_MOST)) + pad

    def _fit_number(self, metrics, height: int) -> None:
        """The number column wide enough for its widest number beside the
        checkbox (#302), by the style's own layout of the cell, not the
        size it hints. Qt's windows11 style, the installed look, stands
        the checkbox 9 px in and hints a width without that: '10' and
        '12' were cut to nothing while '9' showed (6 px short at 100%
        text, 3 at 200%; Fusion, which the tests draw, is not short)."""
        row = next((row for row in range(self.model.rowCount()) if self.model.tickable(row)), None)
        if row is None:
            return
        width = self.table.columnWidth(NUMBER_COL) - (1 if self.table.showGrid() else 0)
        option = QStyleOptionViewItem()
        self.table.initViewItemOption(option)
        self.table.itemDelegate().initStyleOption(option, self.model.index(row, NUMBER_COL))
        option.rect = QRect(0, 0, width, height)
        style = self.table.style()
        text = style.subElementRect(QStyle.SE_ItemViewItemText, option, self.table)
        margin = style.pixelMetric(QStyle.PM_FocusFrameHMargin, option, self.table) + 1
        short = metrics.horizontalAdvance(TEMPLATES[NUMBER_COL]) + 2 * margin - text.width()
        if short > 0:
            self.table.setColumnWidth(NUMBER_COL, self.table.columnWidth(NUMBER_COL) + short)

    # ---- moving ----

    def _go_to(self, t: int) -> None:
        """The moment *t*, held still: a step, a scrub or a death while
        playing pauses there (see the module)."""
        self._stop_playing()
        self._t = int(t)
        self._draw()

    def _step(self, ms: int) -> None:
        self._go_to(self._t + int(ms))

    def _shift_held(self) -> bool:
        return bool(QGuiApplication.keyboardModifiers() & Qt.ShiftModifier)

    def _back(self) -> None:
        self._step(-100 if self._shift_held() else -1000)

    def _forward(self) -> None:
        self._step(100 if self._shift_held() else 1000)

    def _back_second(self) -> None:
        self._step(-1000)

    def _forward_second(self) -> None:
        self._step(1000)

    def _back_tenth(self) -> None:
        self._step(-100)

    def _forward_tenth(self) -> None:
        self._step(100)

    def _death_index(self, direction: int) -> int | None:
        """The death a step of *direction* goes to: from the death on
        screen (the moment's, its player selected) the one before or
        after it, deaths at one moment in turn; else the nearest before
        or after the moment. Each death is taken at the moment it is
        shown at: one counted past the range's end (a death read from
        health 0 settled at the next fight) is shown at the end, and is
        still on screen there, not a death to go to again."""
        span = self._span()
        moments = [death[0] if span is None else max(span[0], min(span[3], death[0]))
                   for death in self._roster.deaths]
        here = next((i for i, (at, death) in enumerate(zip(moments, self._roster.deaths))
                     if at == self._t and death[1] == self._selected), None)
        if here is not None:
            index = here + (1 if direction > 0 else -1)
            return index if 0 <= index < len(moments) else None
        if direction > 0:
            return next((i for i, at in enumerate(moments) if at > self._t), None)
        return next((i for i in range(len(moments) - 1, -1, -1) if moments[i] < self._t), None)

    def _death_step(self, direction: int) -> None:
        index = self._death_index(direction)
        if index is None:
            return
        t, unit_id = self._roster.deaths[index][:2]
        self._stop_playing()
        self._t = t
        self._selected = unit_id
        self._draw()

    def _previous_death(self) -> None:
        self._death_step(-1)

    def _next_death(self) -> None:
        self._death_step(1)

    # ---- selecting ----

    def _on_canvas_clicked(self, key: str) -> None:
        self._selected = key
        self._draw()

    def _on_row_changed(self, _selected, _deselected) -> None:
        """A row the reader selected: its unit. A row made current without
        being selected (the table's focus-in does that) is no choice."""
        if self._syncing:
            return
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        unit = self.model.unit_at(rows[0].row())
        if unit is None or unit.key == self._selected:
            return
        self._selected = unit.key
        self._draw(sync_table=False)

    def _step_unit(self, step: int) -> None:
        rows = self.model.rowCount()
        if not rows:
            return
        row = self.model.row_of(self._selected)
        row = 0 if row is None else max(0, min(rows - 1, row + step))
        self.table.setCurrentIndex(self.model.index(row, 0))

    def _previous_unit(self) -> None:
        self._step_unit(-1)

    def _next_unit(self) -> None:
        self._step_unit(1)

    def _on_activated(self, index) -> None:
        """Enter or a double-click on a player's row: their player window.
        A player with no fight-table row has one only when they died (the
        player window lists them as 'also died')."""
        unit = self.model.unit_at(index.row())
        if unit is None or self._entry is None:
            return
        died = {death[1] for death in self._roster.deaths}
        if unit.mark == MARK_PLAYER or (unit.mark == MARK_LOOSE and unit.unit_key in died):
            self.player_requested.emit(self._entry, unit.unit_key)

    def _on_shown(self, _checked: bool) -> None:
        self._shown = {mark: action.isChecked() for mark, action in self._show_actions.items()}
        if self._entry is not None:
            self._draw()

    def _on_show_in_list(self) -> None:
        if self._entry is not None:
            self.show_in_list_requested.emit(self._entry)

    # ---- copying ----

    def moment_text(self) -> str:
        """The moment in words, as Ctrl+C copies it: the fight line, the
        moment's summary and the table's rows, tab-separated, names
        through the Hide names mask."""
        if self._entry is None:
            return ""
        lines = [self.fight_label.text()]
        if self._scene is None:
            lines.append(self._message)
            return "\n".join(line for line in lines if line)
        lines.append(self.canvas.accessibleDescription())
        lines.append("\t".join(COLUMNS))
        for unit in self.model.units():
            lines.append("\t".join(cell_text(unit, column, self._names)
                                   for column in range(len(COLUMNS))))
        panel = self.panel.text()
        if panel:
            lines += ["", panel]
        return "\n".join(lines)

    def _copy_moment(self) -> None:
        text = self.moment_text()
        if text:
            QGuiApplication.clipboard().setText(text)

    # ---- size, fonts and hiding ----

    def _default_size(self):
        """DEFAULT_SIZE, no more than nine tenths of the screen."""
        width, height = DEFAULT_SIZE
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            width = min(width, int(area.width() * 0.9))
            height = min(height, int(area.height() * 0.9))
        return width, height

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            side = max(10, scaled_px(12))
            self.table.setIconSize(QSize(side, side))
            self._fit_table()
            self.table_side.arrange()
            self._fit_play_button()
            self._fit_clock()
            if self._entry is not None and self.isVisible():
                self._draw()

    def keyPressEvent(self, event) -> None:
        """A plain Space the focused part left (the table, the scrub bar,
        none) plays or pauses; a button or the speed picker keeps its own
        Space. Held down, it toggles once."""
        if _plain_space(event):
            if not event.isAutoRepeat():
                self.toggle_play()
            event.accept()
            return
        super().keyPressEvent(event)

    def hideEvent(self, event) -> None:
        """Hidden by Esc, the title bar's x or the main window (no close
        event comes): playback stops, the states and the locator wanted
        are dropped, the fight kept. A window the system minimised keeps
        them, paused: the moment does not run on unseen."""
        super().hideEvent(event)
        if event.spontaneous():
            self.pause()
            return
        self.hidden.emit()  # the main window lets a read ahead go (#452)
        self._redraw.stop()
        self._wanted = None
        self._drop_states("")
        self._scene = None
        self.canvas.set_message("")
        self._fill_map()
        self.model.set_units([])
        self.panel.show_nothing()
        self.boss_bars.set_bosses([])
        self._clear_choices()
        self.set_instance([])


def _spans(count: int, most: int) -> list:
    """*count* items in runs of at most *most*, in order, as ranges; one run
    when they fit."""
    return [range(start, min(count, start + most)) for start in range(0, count, max(1, most))]


def _menu_text(words: str) -> str:
    """*words* as a menu item's text: an '&' is a letter, not a key."""
    return words.replace("&", "&&")


def _with_reason(lead: str, error: str) -> str:
    """*lead*, then the reader's reasons with file names only."""
    reason = file_names_only(error).strip()
    return f"{lead}:\n{reason}" if reason else f"{lead}."
