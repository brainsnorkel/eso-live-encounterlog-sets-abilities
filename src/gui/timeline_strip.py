"""
Compact buff/debuff timeline strip (buff-timeline spec): the only view of
the tracked effects in the fight pane since issue #25, the text uptime line
surviving only in the plain-text copy.

One thin colored row per tracked effect across the fight duration, with the
effect's uptime % in its label, whose effect it is beside it (group, self,
pets, boss, enemies, or mobs for a boss rule measured on the pack of a
fight without a boss), time tick marks, and hover tooltips naming caster
and receiver. A label wider than its column is cut with an ellipsis, and
hovering any label shows it whole. A group buff that only ever reached one or two
receivers is drawn cross-hatched rather than solid (a rule on the boss, the
player or a pet is exempt: a single receiver is its normal case), and with
the fight's players known only when it reached fewer of them than were in
the fight, companions not counted (issue #499): in a solo or duo fight a
buff on everyone there is solid, as the hatch's meaning, not on the whole
group, has it. paint_sparse_span says why a hatch, and not the dotted line
it replaced.

A rule that measures how much of the group had a buff (``each`` on the
group, issue #652: Powerful Assault and Major Slayer by default) is drawn by
height, as Touch of Z'en is by its stacks: a full bar is everyone, half a bar
six of twelve. It is never hatched, for the height says how many the buff
missed. Its label is the average over the fight, with "of group" beside it
where another row has "group", and the hover says how many had it at that
moment.

A single click on a row, label or bar, opens a pop-up summing the row up
over the whole fight: who applied the effect and who had it (issue #19,
effect_summary). It is a transient popup (gui.popup), closed by a click
elsewhere, by Esc, and when another fight comes on the page or this one's
row would now read otherwise (MainWindow._close_fight_popups).

Buffs come first and debuffs after, with a divider between (issue #26),
each side in the order of the rules in Settings.

The rules are the only source of rows (issue #423). Until then seven effects
(the major group buffs, Powerful Assault, Major Vulnerability and the taunt)
had rows of their own from a recorder beside the rules, first on their side
in a fixed order, and a rule of the same name had none: deleting it, moving
it or changing its scope did nothing. What is left of the seven is how they
look, a colour and a short name each, for whichever rule has the name.

A row a rule expects in this group size whose effect never came (issue
#13) reads 0% with its label in dark red and bold, so the gap is seen at a
glance (Chris's request, 2026-10-24); the dark theme gets a lighter red,
since dark red vanishes on a dark pane. The hover text says why the row
is there.

The last row, "Armour" (issue #55, pen_crit.armour_row), is not an effect
but an estimate: the target's armour (18,200 in an instance, 9,100
overland, 27,300 on a solo dungeon's boss) less the group's armour debuffs
on it, second by second, drawn by height like Touch of Z'en's row so the
bar drops as Breach, Crusher and Alkosh are applied and climbs back as they fall
off; the label carries the estimate and the time-averaged remainder. The
row's intervals carry the debuffs' names and sum for the hover, and its
click summary is its own (the sources-and-receivers popup makes no sense
for it). When the estimate is above the game's 25,000 cap on an enemy's
armour (a solo dungeon's boss) a dashed line marks the cap: armour above
it changes nothing until the debuffs bring it under. The row covers the
time the group was hitting its target, not the whole fight (issue #64;
the reasons are with pen_crit's design note): nothing is drawn before the
first hit, after the last, or through a long gap between hits, so a
gauntlet reads as blank until the boss; the hover over a blank stretch
says so, and the label's average and the click summary's figures are over
the drawn time, the summary naming the window when it is not the whole
fight and giving the damage-weighted remainder beside the time average.
The pack reading (issue #66): the row's blank stretches in a boss fight
(the gauntlet before Xoryn, a dragon's flight while the group is on adds)
are filled with a paler bar read each second on whatever hostile the group
hit hardest then, the hover naming it, and in a fight without a boss that
reading is the whole row in place of the one mob it followed; the label
keeps the boss's figure in a boss fight and the click summary gives the
pack's beside it. In a boss fight those bars are at 30% where the group was
hitting no boss, the strength of a boss row's time that does not count
(Chris, 2026-12-29: paler, once the row was taller). At the 50% they had,
they were the larger part of the row in a fight spent mostly on adds, and
drew the eye before the boss's; at 20% their heights were hard to make out
against the track. They keep the 50% where the boss rows count the time, for
the row follows one boss and the group was on another: of 36 s read off Count
Ryelaz in one twins pull, 30 were on Zilyesset, while 20 fights with one boss
had no such second. So does the row of a fight without a boss, which has no
boss reading to stand back from. A unit whose armour is not the row's estimate
(a solo dungeon's trash under its boss's 27,300) is drawn on the row's scale
and the hover says so.

The row above it, "Crit damage" (issue #427, pen_crit.crit_row), is a sum
too: the critical damage the group's buffs and debuffs added each second to
the hits landing in it, drawn by height, a full bar the 75 points from what
every character has to the cap. It stands with the debuffs, though half of
it is buffs, because it is measured as they are, over the time the group was
hitting the boss, and is blank outside it. Its hover names what gave the
moment's points and how much of each reached the hits, and its click summary
gives what each source gave over the fight and the share of the damage dealt
at the players' own caps. A player's own critical damage is not in it.

These two rows are half as high again as the others (Chris, 2026-12-28):
they matter most, being what the group's critical damage buffs and armour
debuffs came to, and are to stand out. The height is also what they are read
by. At ten pixels (100% text) a pixel was 7.5 points of critical damage and
1,820 of an instance's armour, so Minor Brittle's 10 points moved the bar by
little more than one; at fifteen a pixel is 5 points and 1,213. The two cost
the Fight page under the strip ten pixels. Their labels are in the pane's own text colour, where the
others' are fainter. Height alone did not bring the rows forward: in nine
trial boss fights the bars filled 33 to 83% (critical damage) and 21 to 45%
(armour) of their rows on average, often less than an ordinary bar's ten
pixels.

A row on the boss counts the time the group was hitting a boss alone
(issue #422, effect_rules; set_timeline's *window*), and draws the rest of
the fight faded, the track and the bars both. The bars stay because they say
where the debuff was, and a row whose figure leaves time out has to show
which: changing the figure alone left long gaps beside a 96%, and leaving
the time blank, as the Armour row does where it has nothing to read, looked
like a debuff that had dropped. Hovering the faded time says why it does not
count, and the click summary gives both figures. The red of a missing row
goes by the whole fight, so a debuff that was up only while the boss was
away reads 0% without it.

On the DPS graph tab (issue #599) a second strip stands over or under the
chart, so that a burst can be read against the windows it was meant for. It
has no time axis of its own there (share_axis): it asks the chart where a
second is, each time it paints, instead of being told when that changes. The
chart's plot moves with the window's width, the text size, the fight and the
group fighting on after the fight's end, and a strip a few pixels out would
show a burst beside its window and not in it. For the same reason the chart's
ticks, its crosshair and the moment marked on it are drawn down the rows, and
a pointer over the rows moves the chart's crosshair. When the group fought on,
the chart is longer than the fight: the rows end where the fight did, and what
is after it is blank, for the effects were not followed there. The label
column is as wide as the chart leaves it: in a narrow tab the word for whose
effect it is goes, and the hover over the label still says it.

A chart's crosshair moves with the pointer, and each move paints the rows
again. So only the columns the line left and came to are painted, and the
bars outside them are passed over (_bars).

Deliberately tiny: it must never crowd the fight summary. Hidden entirely
when no rule has a row.
"""

import math
import re
from html import escape

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen, QRegion
from PySide6.QtWidgets import QToolTip, QVBoxLayout, QWidget

from anon_names import ANON
from effect_rules import DOTS_CAP, OF_GROUP
from gui.death_render import events_from_href, events_href
from effect_summary import matrix, summarise
from pen_crit import CRIT_CAP
from set_text import sets_behind
from gui.name_mask import NO_MASK
from gui.popup import Popup, PopupText
from gui.text_size import scale as text_scale, scaled_px

# The colours of the effects with one of their own, by the rule's name, on a
# dark pane; on a light one the same hue darkened until the bar stands 3:1 or more against the window (issue #77: the
# Material 300 tints measured 1.3 to 2.8 there). row_color picks by theme
EFFECT_COLORS = {
    "Major Slayer": QColor("#e57373"),
    "Major Force": QColor("#64b5f6"),
    "Major Courage": QColor("#ffd54f"),
    "Major Berserk": QColor("#ba68c8"),
    "Powerful Assault": QColor("#ff8a65"),
    "Major Vulnerability": QColor("#4db6ac"),
    "Taunt": QColor("#9575cd"),
}
EFFECT_COLORS_LIGHT = {
    "Major Slayer": QColor("#e15b5b"),
    "Major Force": QColor("#0e8aee"),
    "Major Courage": QColor("#a88000"),
    "Major Berserk": QColor("#ba68c8"),
    "Powerful Assault": QColor("#fe3d00"),
    "Major Vulnerability": QColor("#3d958d"),
    "Taunt": QColor("#9575cd"),
}

# The names the same effects are painted by, so the figure after them fits
EFFECT_SHORT = {
    "Major Slayer": "M.Slayer",
    "Major Force": "M.Force",
    "Major Courage": "M.Courage",
    "Major Berserk": "M.Berserk",
    "Powerful Assault": "PA",
    "Major Vulnerability": "M.Vuln",
    "Taunt": "Taunt",
}

# Every other rule is coloured in turn from this list; a stacking rule's bar is
# drawn with a height that follows the stack count over the fight's peak
TRACKED_COLORS = [QColor("#f06292"), QColor("#4dd0e1"), QColor("#aed581"),
                  QColor("#a1887f"), QColor("#90a4ae"), QColor("#ffb74d")]
TRACKED_COLORS_LIGHT = [QColor("#ee4880"), QColor("#1c95a5"), QColor("#669331"),
                        QColor("#9c8178"), QColor("#718b97"), QColor("#c27400")]
# The label of an expected row that never came: dark red on a light pane, a
# lighter red on a dark one (keyed by whether the pane is dark)
MISSING_COLORS = {False: QColor("#b71c1c"), True: QColor("#ef5350")}
# The Armour row's bar: a blue-grey of its own, so the rules keep theirs;
# its pack reading (issue #66) is the same colour at the first opacity in
# the time the group was hitting no boss, and at the second while it was on
# another boss than the row's and where the reading is the whole row
ARMOUR_COLORS = {False: QColor("#546e7a"), True: QColor("#b0bec5")}
ARMOUR_PACK_ALPHA = 0.3
ARMOUR_PACK_COUNTED_ALPHA = 0.5
# How wide the text of the Armour and Crit damage rows' pop-ups runs, in
# pixels at 100% text size
SUMMARY_WIDTH = 520
# The Crit damage row's bar (issue #427), keyed as ARMOUR_COLORS
CRIT_COLORS = {False: QColor("#d84315"), True: QColor("#ff8f00")}

# A boss row in the time the group was not hitting a boss, which its figures
# leave out (issue #422): the track and the bars at this opacity
FADED_OPACITY = 0.3
NOT_COUNTED = "The group was not hitting the boss here, so this time does not count"

# A group buff reaching at most this many distinct receivers, and fewer
# than the fight's group (players_in_fight), is drawn cross-hatched
# (paint_sparse_span)
SPARSE_RECEIVER_LIMIT = 2
# The hatched fill: the effect's colour at this opacity over the whole
# span, under diagonal lines of the full colour both ways, one every this
# many pixels along the row (never more than the row's height, so that no
# column of the span is without a line)
SPARSE_BASE_ALPHA = 0.35
SPARSE_HATCH_STEP = 8

# Pixel sizes at 100% text; each grows with a larger text size
# (gui.text_size.scaled_px), so the labels painted in the rows still fit
ROW_HEIGHT = 10
# The Crit damage and Armour rows are half as high again: see the module's
# docstring
SUM_ROW_HEIGHT = 15
ROW_GAP = 2
AXIS_HEIGHT = 14
LABEL_WIDTH = 120
# A column between the label and the track naming whose effect the row is:
# group, self, pets, boss or enemies (effect_rules scopes)
SCOPE_WIDTH = 46
MARGIN = 4

# Buffs above, debuffs below (issue #26): a row is a debuff when its scope
# word is one of these, the effects on hostile units; anything else, a row
# without a scope word included, is a buff. Each side keeps the order of the
# rules in Settings, and a divider this many pixels high parts the two when
# both have rows
DEBUFF_SCOPES = {"boss", "enemies", "mobs"}
DIVIDER_GAP = 5

# With a chart's time axis: the strength of its ticks behind the rows, the
# chart's own (gui.dps_graph), and the time painted when all of it is
CHART_GRID_ALPHA = 0.12
EVERYWHERE = (-math.inf, math.inf)

# After a caster's figures in the pop-up: the set their share came from
FROM_SETS = "· from {sets}"
# The pop-up lists at most this many casters or receivers, then "+N more"
# (a pack's mobs can run to dozens); a caster x receiver grid is added when
# both sides are this small
SUMMARY_LIST_LIMIT = 12
MATRIX_MAX_SOURCES = 4
MATRIX_MAX_TARGETS = 12
CLICK_HINT = "<br><i>Click for who applied it and who had it</i>"
# The pop-up's link to the events around the moment clicked (issue #214):
# death_render's Events link, with no player
MOMENT_LINK = "Events around"


def given_by_caster(players) -> dict:
    """caster -> the set-buff ids they had up in the fight, from a fight
    entry's players ('set_buffs'), by the name the strip's intervals know a
    caster by. Two rows can share a name (a member back on another
    character, players the log does not name), and the strip joins them as
    one caster, so their ids are joined too."""
    given = {}
    for p in players or ():
        if p.get("set_buffs"):
            given.setdefault(str(p.get("name")), set()).update(p["set_buffs"])
    return {caster: sorted(ids, key=int) for caster, ids in given.items()}


def players_in_fight(roster) -> "set | None":
    """The names the strip's intervals know the fight's group by (issue
    #499): of a fight entry's roster (player_names), those marked 'group',
    the players at the fight who are grouped with the logging player or are
    that player, rows or not, and not the zone's other players. A
    companion is no player unit, so not in it. This is what a group buff
    is measured against before its row is hatched.

    Two units of one name are one person, back on another character; but
    while the log's unnamed players are not lettered they are all ANON, and
    their number is not known: None then, as when a stranger is ANON beside
    one unnamed member, for a roster saved before the mark or with no one in
    the group, and the strip hatches as it did.

    Measured over the replay check's quick set (54 logs, 787 fights, of
    which 166 solo, 234 duo and 386 of four or more; the group was known in
    every one): of 1,652 rows of group rules, 120 hatched by the old rule
    are solid now, all on everyone in a solo or duo fight, 2 solid before
    are hatched now, where companions or strangers made up the count, and
    145 are hatched either way."""
    roster = list(roster or ())
    named = [str(p.get("name")) for p in roster if p.get("group") and p.get("name")]
    if not named or named.count(ANON) > 1:
        return None
    # One unnamed member beside an unnamed stranger: the strip's intervals
    # name both ANON, so a buff on the stranger would count as on the member
    if ANON in named and any(str(p.get("name")) == ANON and not p.get("group") for p in roster):
        return None
    return set(named)


def _tick_step_ms(duration_ms: int) -> int:
    if duration_ms <= 2 * 60_000:
        return 10_000
    if duration_ms <= 10 * 60_000:
        return 30_000
    return 60_000


def _fmt_tick(ms: int) -> str:
    total = ms // 1000
    if total % 60 == 0 and total >= 60:
        return f"{total // 60}m"
    if total >= 60:
        return f"{total // 60}m{total % 60:02d}"
    return f"{total}s"


def fight_ms(entry) -> int:
    """How long a fight entry is, which is how long its strip is."""
    return round((getattr(entry, "duration_s", 0) or 0) * 1000)


def item_pct(item) -> int:
    """The percentage of a tracked item as its text has it, so the row and the
    copied text say the same: the item's own is to the tenth, and rounding it
    again could be a point off."""
    said = re.search(rf":(\d+)%(?: on \d+ of \d+ mobs|{OF_GROUP})?$", str(item.get("text") or ""))
    return int(said[1]) if said else round(item.get("uptime_pct", 0))


def merged_spans(intervals):
    """The union of intervals: sorted (start_ms, end_ms) pairs that neither
    overlap nor touch, abutting and overlapping ones joined."""
    merged = []
    for start, end in sorted((iv["start_ms"], iv["end_ms"]) for iv in intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(start, end) for start, end in merged]


def uptime_pct(intervals, duration_ms: int) -> int:
    """Union coverage of intervals as a whole percentage of the fight."""
    if duration_ms <= 0 or not intervals:
        return 0
    covered = sum(end - start for start, end in merged_spans(intervals))
    return min(100, round(100 * covered / duration_ms))


def paint_sparse_span(painter, rect: QRectF, color: QColor, grid_left: float) -> None:
    """Paint one span of a group buff that reached only one or two receivers,
    and not the whole group (issues #45, #499): the effect's colour at SPARSE_BASE_ALPHA over the row's
    full height, under a cross-hatch of the full colour, so the span is
    unbroken along the time axis and textured across it.

    Up to 0.13.1 such a span was a dotted line down the row's middle, and a
    row of dots is exactly what a solid bar looks like when the effect
    comes and goes every few seconds: at a glance, up the whole time on
    one person read as up half the time on everyone, and the two call for
    different fixes (whom the buff reaches against how long it lasts). A
    fill with no gaps keeps up reading as up; the hatch says not the whole
    group. The lines are drawn here rather than with one of Qt's pattern
    brushes so that their spacing suits a ten-pixel row (a step no larger
    than the row's height puts a line through every column) and so that
    they fall on a grid anchored at the track's left edge, the same
    wherever a span starts. The caller paints the union of the row's
    intervals, one call per merged span, so overlapping receivers do not
    double the translucent base and abutting spans show no seam.
    """
    base = QColor(color)
    base.setAlphaF(SPARSE_BASE_ALPHA)
    painter.fillRect(rect, base)
    painter.save()
    painter.setClipRect(rect)
    painter.setPen(QPen(color, 1))
    height = rect.height()
    step = min(SPARSE_HATCH_STEP, height)
    x = grid_left + math.floor((rect.left() - height - grid_left) / step) * step
    while x < rect.right():
        painter.drawLine(QPointF(x, rect.bottom()), QPointF(x + height, rect.top()))
        painter.drawLine(QPointF(x, rect.top()), QPointF(x + height, rect.bottom()))
        x += step
    painter.restore()


class TimelineStrip(QWidget):
    """Paints the per-fight effect timeline; hover shows attribution."""

    # The pop-up's "Events around" link: the moment clicked, in ms into the
    # fight (issue #214)
    moment_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._duration = 0    # the fight's length in ms; 0 with nothing to draw
        # Whether the pop-up links to the moment's events: the fight has
        # them recorded (set_moment_links)
        self._moment_links = False
        self._rows = []       # the rows' names, in order
        self._row_info = {}   # effect -> {'uptime_pct': int, 'sparse': bool}
        self._tracked = {}    # row name -> its FightHistoryEntry.tracked item
        self._divider = None  # index of the first debuff row below buff rows, or None
        self._window = []     # the time the boss rows count, [[start_ms, end_ms], ...]
        self._names = NO_MASK  # the Hide names mask for the hover and the pop-ups
        self._given = {}       # caster -> the set-buff ids they gave (set_timeline)
        self._players = None   # the fight's players' names, or None: not known
        self._every_row = []   # the rows of the fight, those hidden too
        self._chart = None     # the chart whose time axis it has (share_axis)
        self._lines_drawn = []  # where the chart's lines are painted, x
        self._exposed = EVERYWHERE  # the time being painted, ms (paintEvent)
        self.setVisible(False)
        self.setCursor(Qt.PointingHandCursor)
        # A painted widget is an empty one to a screen reader: its rows are
        # given as text (issue #77, accessible_text)
        self.setAccessibleName("Buff timeline")

    def share_axis(self, chart) -> None:
        """Stand over or under *chart* (gui.dps_graph.DpsGraph) and have its
        time axis, ticks, crosshair and marked moment for good (the module's
        docstring). Both have their left edge at the same x."""
        self._chart = chart
        self.setMouseTracking(True)
        chart.lines_moved.connect(self._on_lines_moved)

    # ---- data ----

    def set_timeline(self, duration_ms, tracked=None, armour=None, names=None,
                     given=None, window=None, players=None, crit=None, hidden=()) -> None:
        """duration_ms: the fight's length (fight_ms); None or 0 to hide.
        tracked: the fight's tracked effects (FightHistoryEntry.tracked), a
        row for each that is shown, in their order; of two with one name the
        first has it.
        armour: the Armour row (pen_crit.armour_row), last of all, or None.
        names: the Hide names mask (gui.name_mask) for the casters and
        receivers the hover and the click pop-up name.
        given: caster -> the set-buff ids they were the source of in the
        fight (the entry's player 'set_buffs'), for the 'from <set>' beside
        a caster in a row's summary (set_text.sets_behind).
        window: the time the group was hitting a boss (the entry's
        boss_hit_window), which the rules on the boss are measured over;
        None or [] for a fight without a boss.
        players: the names of the fight's group, companions left out
        (players_in_fight). A group buff's row is hatched when it reached
        fewer of them than were in the fight, and no more than
        SPARSE_RECEIVER_LIMIT, so that a solo or duo fight's buffs on
        everyone there are solid (issue #499). Without it, one on one or
        two units is hatched whatever the group's size.
        crit: the Crit damage row (pen_crit.crit_row), above the Armour
        row, or None.
        hidden: the names of rows not to draw. every_row still has them, and
        the others keep the colours they have beside them."""
        self._players = set(players) if players else None
        self._names = names or NO_MASK
        self._window = [[int(start), int(end)] for start, end in window or ()]
        self._given = {str(caster): list(ids) for caster, ids in (given or {}).items() if ids}
        self._duration = int(duration_ms or 0)
        self._tracked = {}
        self._rows = []
        self._row_info = {}
        color_place = -1
        for item in (tracked or ()) if self._duration > 0 else ():
            name = item.get("name")
            # Counted over the rules that take a colour from the list, those
            # without a row in this fight too, so that a rule keeps its
            # colour from fight to fight
            color_place += name not in EFFECT_COLORS
            intervals = item.get("intervals") or ()
            # A shown item (seen, or expected in this group size, issue
            # #13) has a row, an empty one when nothing was up; an item
            # from before the flag has one when it has intervals
            shown = item.get("shown")
            if shown is None:
                shown = bool(intervals)
            if not name or not shown or name in self._row_info:
                continue
            self._tracked[name] = item
            self._rows.append(name)
            kind = item.get("kind")
            # What the rule measured this fight: its scope, or the pack's
            # mobs for a boss rule in a fight without a boss
            scope = item.get("units") or item.get("scope", "")
            pct = item_pct(item)
            # Over the whole fight: an effect that was up only while the
            # group was not hitting the boss is not missing
            fight_pct = round(item.get("fight_pct", pct))
            receivers = {iv.get("target") for iv in intervals}
            # The players it reached: a companion is no player and counts in
            # neither number (issue #499)
            reached = (len(receivers & self._players) if self._players is not None
                       else len(receivers))
            # An ``each`` rule on the group: how many of how many players had
            # it, moment by moment (issue #652)
            players = (item.get("players") or 0) if item.get("counts") is not None else 0
            info = self._row_info[name] = {
                "uptime_pct": pct,
                # Expected in this group size and never up: the label is
                # painted in red, bold. A share of the group can be under
                # half a percent with the buff up
                "missing": bool(item.get("expected")) and fight_pct == 0 and not (players and intervals),
                # Hatched: a group buff that reached one or two people, and
                # when the fight's players are known, fewer than were in it
                "sparse": (scope == "group" and kind not in ("stacks", "dots") and not players
                           and bool(receivers) and reached <= SPARSE_RECEIVER_LIMIT
                           and (self._players is None or reached < len(self._players))),
                "reached": reached,
                "label": item.get("text", name),
                "scope": scope,
                # The word beside the label: of a share of the group, what it
                # is a share of
                "word": OF_GROUP.strip() if players else scope,
                "players": players,
                "color_place": color_place,
                # A stacking rule's bar is as high as its count over the
                # whole fight's peak, where a boss rule's max_stacks is
                # that of the time that counts; a dots rule's over Z'en's
                # five, where 0 is a level
                "stacks_max": (DOTS_CAP if kind == "dots"
                               else max([item.get("max_stacks") or 0,
                                         *(int(iv.get("stacks") or 0) for iv in intervals)])
                               if kind == "stacks" else 0),
                "zero_level": kind == "dots",
            }
            if self._window and "fight_pct" in item:
                info.update(fight_pct=fight_pct, each=kind == "each")
        buffs = [r for r in self._rows if self._row_info[r].get("scope") not in DEBUFF_SCOPES]
        debuffs = [r for r in self._rows if self._row_info[r].get("scope") in DEBUFF_SCOPES]
        # The critical damage the group added, by height against the way from
        # what every character has to the cap (issue #427)
        if self._duration > 0 and crit and crit.get("intervals") and crit["name"] not in self._row_info:
            name = crit["name"]
            self._tracked[name] = crit
            self._row_info[name] = {"uptime_pct": 100, "sparse": False, "label": crit["label"],
                                    "scope": crit["scope"], "stacks_max": crit["stacks_max"],
                                    "zero_level": True, "crit": crit}
            debuffs.append(name)
        # The Armour row, last of all: the target's armour less the group's
        # debuffs, by height against the estimate (issue #55)
        if self._duration > 0 and armour and armour.get("intervals") and armour.get("stacks_max"):
            name = str(armour.get("name") or "Armour")
            if name not in self._row_info:
                self._tracked[name] = armour
                self._row_info[name] = {
                    "uptime_pct": 100,
                    "sparse": False,
                    "label": armour.get("label", name),
                    "scope": armour.get("scope", "boss"),
                    "stacks_max": int(armour["stacks_max"]),
                    "zero_level": True,
                    "armour": armour,
                }
                debuffs.append(name)
        self._every_row = buffs + debuffs
        buffs, debuffs = ([r for r in side if r not in hidden] for side in (buffs, debuffs))
        self._rows = buffs + debuffs
        self._divider = len(buffs) if buffs and debuffs else None
        self.setAccessibleDescription(self.accessible_text())
        self.setVisible(bool(self._rows))
        self.updateGeometry()
        self.update()

    @property
    def rows(self) -> list:
        """The names of the rows drawn, from the top."""
        return list(self._rows)

    @property
    def every_row(self) -> list:
        """The names of the fight's rows, from the top, hidden ones too."""
        return list(self._every_row)

    def accessible_text(self) -> str:
        """Each row as a screen reader should hear it, one per line: its
        whole label and whose effect it is, and 'not up' for an expected
        effect that never came (painted in red)."""
        lines = []
        for effect in self._rows:
            info = self._row_info.get(effect, {})
            line = " ".join(part for part in self._label_and_scope(effect, info) if part)
            lines.append(f"{line}, expected but not up" if info.get("missing") else line)
        return "\n".join(lines)

    def _intervals(self, effect):
        """The intervals of a row."""
        return self._tracked[effect]["intervals"]

    # ---- geometry ----

    def _strip_height(self) -> int:
        if not self._rows:
            return 0
        axis = 0 if self._chart is not None else scaled_px(AXIS_HEIGHT)
        return MARGIN + self._rows_height() + axis + MARGIN

    def _rows_height(self) -> int:
        """The rows' height, the divider between buffs and debuffs included."""
        return (sum(self._row_height(effect) + ROW_GAP for effect in self._rows)
                + (DIVIDER_GAP if self._divider is not None else 0))

    def _is_sum_row(self, effect: str) -> bool:
        """Whether a row is the Crit damage or the Armour row, and not a rule
        in Settings of the same name."""
        info = self._row_info[effect]
        return bool(info.get("crit") or info.get("armour"))

    def _row_height(self, effect: str) -> int:
        return scaled_px(SUM_ROW_HEIGHT if self._is_sum_row(effect) else ROW_HEIGHT)

    def sizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(400, self._strip_height())

    def minimumSizeHint(self):
        from PySide6.QtCore import QSize
        return QSize(200, self._strip_height())

    def _columns(self) -> tuple:
        """The widths of the label column and of the scope word's: under a
        chart that leaves them less than their own, the label has it all."""
        label, scope = scaled_px(LABEL_WIDTH), scaled_px(SCOPE_WIDTH)
        if self._chart is None:
            return label, scope
        left = int(self._chart.time_axis()[0])
        return (label, scope) if left >= label + scope else (left, 0)

    def _track_span(self) -> tuple:
        """The track's left edge and its width. Apart from _track_rect, whose
        height adds the rows up: every bar is placed by this at each paint.
        With a chart's axis it is the fight's part of the plot."""
        if self._chart is not None:
            left, width, seconds = self._chart.time_axis()
            part = min(1.0, self._duration / (seconds * 1000)) if seconds > 0 else 1.0
            return left, max(1, width * part)
        left = scaled_px(LABEL_WIDTH) + scaled_px(SCOPE_WIDTH)
        return left, max(1, self.width() - left - MARGIN)

    def _track_rect(self) -> QRectF:
        left, width = self._track_span()
        return QRectF(left, MARGIN, width, self._rows_height())

    def _row_rect(self, row: int) -> QRectF:
        left, width = self._track_span()
        below = DIVIDER_GAP if self._divider is not None and row >= self._divider else 0
        above = sum(self._row_height(effect) + ROW_GAP for effect in self._rows[:row])
        return QRectF(left, MARGIN + above + below, width, self._row_height(self._rows[row]))

    def _divider_y(self):
        """The y of the line between the buff and the debuff rows, or None."""
        if self._divider is None:
            return None
        above = self._row_rect(self._divider - 1).bottom()
        return (above + self._row_rect(self._divider).top()) / 2

    def _x_for_ms(self, ms: int) -> float:
        left, width = self._track_span()
        duration = self._duration
        return left + width * min(max(ms, 0), duration) / duration

    def _ms_for_x(self, x: float):
        left, width = self._track_span()
        if not self._duration:
            return None
        frac = (x - left) / width
        if frac < 0 or frac > 1:
            return None
        return int(frac * self._duration)

    # ---- painting ----

    def paintEvent(self, event):
        if not self._rows:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)
        palette = self.palette()
        text_color = palette.color(self.foregroundRole())
        dim = QColor(text_color)
        dim.setAlphaF(0.55)
        track_bg = QColor(text_color)
        track_bg.setAlphaF(0.08)

        label_font = self._label_font()
        painter.setFont(label_font)
        missing_font = QFont(label_font)
        missing_font.setBold(True)
        missing_color = self.missing_color()

        duration = self._duration
        label_width, scope_width = self._columns()
        # The time in what is to be painted, two pixels to spare on a side
        left, width = self._track_span()
        self._exposed = tuple((x - left) * duration / width
                              for x in (event.rect().left() - 2, event.rect().right() + 2))
        if self._chart is not None:
            self._paint_chart_ticks(painter, text_color)

        for row, effect in enumerate(self._rows):
            rect = self._row_rect(row)
            info = self._row_info.get(effect, {})
            # Label with uptime % (a tracked rule shows its uptime-line text),
            # cut with an ellipsis when it does not fit; hovering it shows
            # the whole label (see _label_at). An expected row that never
            # came is red and bold, so the gap is seen at a glance
            if info.get("missing"):
                painter.setPen(missing_color)
                painter.setFont(missing_font)
            else:
                painter.setPen(text_color if self._is_sum_row(effect) else dim)
                painter.setFont(label_font)
            painter.drawText(QRectF(MARGIN, rect.top() - 1,
                                    label_width - 2 * MARGIN, rect.height() + 2),
                             Qt.AlignRight | Qt.AlignVCenter,
                             self._painted_label(effect, info, painter.fontMetrics()))
            painter.setPen(dim)
            painter.setFont(label_font)
            # Whose effect this row is
            if scope_width:
                painter.drawText(QRectF(label_width + 2, rect.top() - 1,
                                        scope_width - 4, rect.height() + 2),
                                 Qt.AlignLeft | Qt.AlignVCenter, info.get("word", info.get("scope", "")))
            # The time that does not count for a boss row is drawn faded
            if "fight_pct" in info:
                counted = self._counted_region()
                painter.save()
                painter.setClipRegion(counted)
                self._paint_bars(painter, rect, effect, info, track_bg)
                painter.setClipRegion(QRegion(self.rect()) - counted)
                self._paint_faded(painter, rect, effect, info, track_bg)
                painter.restore()
            else:
                self._paint_bars(painter, rect, effect, info, track_bg)
            # The game's cap on an enemy's armour, when the estimate is
            # above it: a dashed line across the Armour row at that level
            stacks_max = info.get("stacks_max", 0)
            game_cap = (info.get("armour") or {}).get("game_cap")
            if game_cap and stacks_max and game_cap < stacks_max:
                y = rect.bottom() - rect.height() * game_cap / stacks_max
                painter.setPen(QPen(dim, 1, Qt.DashLine))
                painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
                painter.setPen(dim)

        # The line between the buffs above and the debuffs below
        divider_y = self._divider_y()
        if divider_y is not None:
            painter.setPen(QPen(dim, 1))
            painter.drawLine(int(MARGIN), int(divider_y),
                             int(self._track_rect().right()), int(divider_y))

        self._exposed = EVERYWHERE
        if self._chart is not None:
            self._paint_chart_lines(painter, dim)
        else:
            self._paint_axis(painter, dim)
        painter.end()

    def _paint_axis(self, painter, dim: QColor) -> None:
        """The strip's own time axis, with tick marks."""
        duration = self._duration
        track = self._track_rect()
        axis_y = track.bottom() + 2
        painter.setPen(dim)
        painter.drawLine(int(track.left()), int(axis_y),
                         int(track.right()), int(axis_y))
        step = _tick_step_ms(duration)
        ms = 0
        while ms <= duration:
            x = self._x_for_ms(ms)
            painter.drawLine(int(x), int(axis_y), int(x), int(axis_y + 3))
            painter.drawText(QRectF(x - scaled_px(24), axis_y + 2,
                                    scaled_px(48), scaled_px(AXIS_HEIGHT) - 2),
                             Qt.AlignHCenter | Qt.AlignTop, _fmt_tick(ms))
            ms += step

    # ---- a chart's time axis (share_axis) ----

    def _chart_x(self, second: float) -> float:
        """Where the chart has *second*; what is off it, at that edge."""
        left, width, seconds = self._chart.time_axis()
        return left + (width * min(max(second, 0.0), seconds) / seconds if seconds > 0 else 0.0)

    def _paint_chart_ticks(self, painter, text_color: QColor) -> None:
        """The chart's time ticks, hairlines behind the rows as they are
        behind its lines."""
        seconds = self._chart.time_axis()[2]
        step = self._chart.tick_step_ms()
        grid = QColor(text_color)
        grid.setAlphaF(CHART_GRID_ALPHA)
        painter.setPen(QPen(grid, 1))
        ms = 0
        while ms <= seconds * 1000:
            x = self._chart_x(ms / 1000)
            painter.drawLine(QPointF(x, 0), QPointF(x, self.height()))
            ms += step

    def _paint_chart_lines(self, painter, dim: QColor) -> None:
        """The moment marked on the chart and its crosshair, as it draws
        them, over the rows."""
        self._lines_drawn = []
        for second, color, wide in self._chart_lines(dim):
            x = self._chart_x(second)
            painter.setPen(QPen(color, wide))
            painter.drawLine(QPointF(x, 0), QPointF(x, self.height()))
            self._lines_drawn.append(x)

    def _chart_lines(self, dim: QColor) -> list:
        """(second, colour, width) of the lines the chart has now."""
        lines = []
        if self._chart.cursor is not None:
            lines.append((self._chart.cursor[0], self.palette().color(QPalette.Highlight), 2))
        if self._chart.hover_second is not None:
            lines.append((float(self._chart.hover_second), dim, 1))
        return lines

    def _on_lines_moved(self) -> None:
        """The chart's crosshair or marked moment moved: the columns the
        lines were in and those they are in now are painted again."""
        if not self._rows:
            return
        now = [self._chart_x(second) for second, _color, _wide in self._chart_lines(QColor())]
        for x in self._lines_drawn + now:
            self.update(int(x) - 2, 0, 5, self.height())

    def mouseMoveEvent(self, ev):
        """The chart's crosshair goes where the pointer is over the rows."""
        if self._chart is not None:
            self._chart.set_hover(self._chart.second_at(ev.position().x()))
        super().mouseMoveEvent(ev)

    def leaveEvent(self, ev):
        if self._chart is not None:
            self._chart.set_hover(None)
        super().leaveEvent(ev)

    # ---- the rows' bars ----

    def _counted_region(self) -> QRegion:
        """The part of the strip in the time the group was hitting a boss."""
        counted = QRegion()
        for start_ms, end_ms in self._window:
            x0, x1 = round(self._x_for_ms(start_ms)), round(self._x_for_ms(end_ms))
            counted += QRegion(x0, 0, max(1, x1 - x0), self.height())
        return counted

    def _paint_bars(self, painter, rect: QRectF, effect: str, info: dict, track_bg: QColor) -> None:
        """A row's track and, over it, the bars of its intervals: the union
        of the spans, cross-hatched, when the buff reached <=2 receivers and
        not the whole group (paint_sparse_span); otherwise each interval
        (_bars)."""
        painter.fillRect(rect, track_bg)
        color = self.row_color(effect)
        if info.get("sparse"):
            track_left = self._track_rect().left()
            for start_ms, end_ms in merged_spans(self._intervals(effect)):
                if end_ms < self._exposed[0] or start_ms > self._exposed[1]:
                    continue
                x0, x1 = self._x_for_ms(start_ms), self._x_for_ms(end_ms)
                paint_sparse_span(painter,
                                  QRectF(x0, rect.top(), max(1.0, x1 - x0), rect.height()),
                                  color, track_left)
            return
        bars = list(self._bars(rect, effect, info))
        pack_bars = [bar for bar, pack in bars if pack]
        if pack_bars:
            self._paint_pack(painter, pack_bars, bool(info["armour"].get("pack_only")))
        for bar, pack in bars:
            if not pack:
                painter.fillRect(bar, color)

    def _paint_pack(self, painter, bars: list, pack_only: bool) -> None:
        """The Armour row's pack reading, paler than its boss reading, and
        palest where the group was hitting no boss (the module's docstring).
        The bars are filled in one go, as _paint_faded does: in a fight with
        more seconds than the track has pixels they overlap, and two at 30%
        would be as dark as one at 50%."""
        path = QPainterPath()
        path.setFillRule(Qt.WindingFill)
        for bar in bars:
            path.addRect(bar)
        whole = QRegion(self.rect())
        counted = whole if pack_only else self._counted_region()
        painter.save()
        for region, counts in ((counted, True), (whole - counted, False)):
            if region.isEmpty():
                continue
            painter.setClipRegion(region)
            painter.fillPath(path, self.armour_pack_color(counts))
        painter.restore()

    def _paint_faded(self, painter, rect: QRectF, effect: str, info: dict, track_bg: QColor) -> None:
        """A boss row as the time that does not count shows it: the track
        and the bars at FADED_OPACITY, the bars filled in one go, for two
        that overlap would be darker than either."""
        painter.setOpacity(FADED_OPACITY)
        painter.fillRect(rect, track_bg)
        bars = QPainterPath()
        bars.setFillRule(Qt.WindingFill)
        for bar, _pack in self._bars(rect, effect, info):
            bars.addRect(bar)
        painter.fillPath(bars, self.row_color(effect))

    def _bars(self, rect: QRectF, effect: str, info: dict):
        """Each interval of a row as (its bar in *rect*, whether it is the
        Armour row's pack reading); a stacking rule's bar is as high as its
        count over the peak, and a share of the group has a bar for each
        step of how many had the buff, as high as their part of the group
        (issue #652). While painting, those in what is painted: the
        chart's crosshair has a few pixels of the rows painted at each move,
        and a boss fight's rows have thousands of intervals."""
        stacks_max = info.get("stacks_max", 0)
        first, last = self._exposed
        players = info.get("players", 0)
        for start_ms, end_ms, count in self._tracked[effect]["counts"] if players else ():
            if end_ms < first or start_ms > last:
                continue
            x0, x1 = self._x_for_ms(start_ms), self._x_for_ms(end_ms)
            height = max(2.0, rect.height() * min(1.0, count / players))
            yield QRectF(x0, rect.bottom() - height, max(1.0, x1 - x0), height), False
        for interval in () if players else self._intervals(effect):
            if interval["end_ms"] < first or interval["start_ms"] > last:
                continue
            x0 = self._x_for_ms(interval["start_ms"])
            x1 = self._x_for_ms(interval["end_ms"])
            height = rect.height()
            if stacks_max:
                if info.get("zero_level"):
                    level = max(0, min(stacks_max, int(interval.get("stacks") or 0)))
                else:
                    level = max(1, min(stacks_max, int(interval.get("stacks") or 1)))
                height = max(1.0 if level == 0 else 2.0, rect.height() * level / stacks_max)
            yield (QRectF(x0, rect.bottom() - height, max(1.0, x1 - x0), height),
                   bool(interval.get("pack")))

    # ---- labels ----

    def missing_color(self) -> QColor:
        """The red an expected-but-absent row's label is painted in: dark
        red, or a lighter red when the pane's background is dark."""
        dark = self.palette().color(self.backgroundRole()).lightness() < 128
        return MISSING_COLORS[dark]

    def _dark(self) -> bool:
        return self.palette().color(self.backgroundRole()).lightness() < 128

    def row_color(self, effect: str) -> QColor:
        """The bar colour of *effect*'s row in the pane's theme, read when
        painting so a theme switch repaints in the other set: the Armour
        row's own, that of an effect known by its name, else the next of the
        list for each rule in Settings that has none of its own: six in a row
        differ, where counting every rule gave Major Breach, Off-Balance and
        Lucent Echoes one green in the default order."""
        info = self._row_info.get(effect, {})
        dark = self._dark()
        if info.get("armour"):
            return self.armour_color()
        if info.get("crit"):
            return CRIT_COLORS[dark]
        own = (EFFECT_COLORS if dark else EFFECT_COLORS_LIGHT).get(effect)
        colors = TRACKED_COLORS if dark else TRACKED_COLORS_LIGHT
        return own or colors[info.get("color_place", 0) % len(colors)]

    def armour_color(self) -> QColor:
        """The Armour row's blue-grey, lighter on a dark pane."""
        dark = self.palette().color(self.backgroundRole()).lightness() < 128
        return ARMOUR_COLORS[dark]

    def armour_pack_color(self, counts: bool) -> QColor:
        """The pack reading's bar (issue #66): the row's colour, paler on
        either pane so the two readings are told apart, at
        ARMOUR_PACK_COUNTED_ALPHA in time that *counts* and at
        ARMOUR_PACK_ALPHA in the rest."""
        color = QColor(self.armour_color())
        color.setAlphaF(ARMOUR_PACK_COUNTED_ALPHA if counts else ARMOUR_PACK_ALPHA)
        return color

    def _label_font(self) -> QFont:
        """The small font the labels, scope words and ticks are painted in."""
        small = QFont(self.font())
        # Two points under the pane's text at 100%, in proportion above it,
        # so a label keeps fitting its row as both grow (gui.text_size)
        small.setPointSizeF(max(6.5, self.font().pointSizeF() - 2 * text_scale()))
        return small

    def _full_label(self, effect: str, info: dict) -> str:
        """A row's whole label: its rule's text."""
        return info.get("label") or effect

    def _label_and_scope(self, effect: str, info: dict) -> tuple:
        """A row's whole label and whose effect it is, which a share of the
        group has said already: '41% of group'."""
        return self._full_label(effect, info), "" if info.get("players") else info.get("scope", "")

    def _painted_label(self, effect: str, info: dict, metrics) -> str:
        """The label as drawn: an effect with a short name by that, a share
        of the group without the words that stand beside it, and anything
        wider than the label column cut with an ellipsis."""
        label = self._full_label(effect, info)
        if info.get("players") and self._columns()[1]:
            label = label.removesuffix(OF_GROUP)
        if effect in EFFECT_SHORT:
            label = EFFECT_SHORT[effect] + label.removeprefix(effect)
        return metrics.elidedText(label, Qt.ElideRight, int(self._columns()[0] - 2 * MARGIN))

    def _label_at(self, pos):
        """(whole label, scope word) of the row whose label or scope word
        is under *pos*, or None."""
        for row, effect in enumerate(self._rows):
            rect = self._row_rect(row)
            band = QRectF(0, rect.top() - 1, sum(self._columns()), rect.height() + 2)
            if band.contains(pos):
                return self._label_and_scope(effect, self._row_info.get(effect, {}))
        return None

    def _row_at(self, pos):
        """The effect of the row under *pos*, label, scope word or bar, or None."""
        for row, effect in enumerate(self._rows):
            rect = self._row_rect(row)
            if QRectF(0, rect.top() - 1, rect.right() + 1, rect.height() + 2).contains(pos):
                return effect
        return None

    # ---- click: the row's sources and targets ----

    def summary_html(self, effect: str) -> str:
        """The pop-up's text for a row: a header, the casters, the
        receivers, and a caster x receiver grid when both are few. '' for a
        row the fight does not have."""
        info = self._row_info.get(effect)
        if info is None:
            return ""
        if info.get("armour"):
            return self._armour_summary(effect, info)
        if info.get("crit"):
            return self._crit_summary(effect, info["crit"])
        intervals = self._intervals(effect)
        duration = self._duration
        stacks = bool(info.get("stacks_max"))
        # A boss row: over the time the group was hitting a boss, unless
        # that is the fight
        window = self._window if "fight_pct" in info else None
        counted_ms = sum(end - start for start, end in window or ())
        if counted_ms >= duration:
            window = None
        summary = summarise(intervals, duration, stacks=stacks, window=window)
        scope = info.get("scope", "")
        players = info.get("players")
        head = [f"<b>{escape(self._full_label(effect, info))}</b>"
                + (f" ({escape(scope)})" if scope and not players else "")]
        up = summary["uptime_pct"]
        if info.get("each") and abs(up - info["uptime_pct"]) <= 1:
            # One boss, or as good as one: the second in which it died can
            # make a point, and the label has said the rule's figure
            up = info["uptime_pct"]
        if info.get("each") and up != info["uptime_pct"]:
            # The row's figure adds up the bosses, each over its own time,
            # which the casters and receivers below are not read over
            head.append(f"Each boss over the time the group was hitting it, added up: {info['uptime_pct']}%")
            head.append(f"On any boss, as in the tables below: {up}% of "
                        + (f"the {_fmt_tick(counted_ms)} the group was hitting one" if window
                           else _fmt_tick(duration)))
        elif players and intervals:
            reached, up = self._tracked[effect]["reached"], self._on_anyone_pct(effect)
            head.append(f"On {info['uptime_pct']}% of the {players} players on average over the "
                        f"{_fmt_tick(duration)}")
            head.append(f"On anyone {up}% of the time; it reached "
                        + (f"all {players}" if reached == players else f"{reached} of the {players}"))
        elif window:
            head.append(f"Up {up}% of the {_fmt_tick(counted_ms)} the group was "
                        f"hitting the boss" + (", on any unit" if len(summary["targets"]) > 1 else ""))
        else:
            head.append(f"Up {up}% of {_fmt_tick(duration)} on any unit")
        if window:
            head.append(f"{uptime_pct(intervals, duration)}% of the whole {_fmt_tick(duration)}; "
                        f"the faded time does not count")
        if info.get("sparse") and self._players is not None:
            reached, of = info["reached"], len(self._players)
            said = (f"reached only {reached} of the {of} players in the fight" if reached and of > 1
                    else f"reached none of the {of} players in the fight" if of > 1
                    else "did not reach the one player in the fight")
            head.append(f"<i>Hatched: {said}</i>")
        elif info.get("sparse"):
            receivers = len(summary["targets"])
            head.append(f"<i>Hatched: reached only {receivers} "
                        f"receiver{'s' if receivers != 1 else ''}</i>")
        if not intervals:
            # An expected rule whose effect never came (issue #13)
            head.append("<i>Not up in this fight; shown because the rule is "
                        "expected in a group this size</i>")
            return "<br>".join(head)

        def table(title, columns, lines, cells):
            rows = [f"<tr><th align=left>{escape(title)}</th>"
                    + "".join(f"<th align=right>&nbsp;{c}</th>" for c in columns) + "</tr>"]
            for line in lines[:SUMMARY_LIST_LIMIT]:
                rows.append(f"<tr><td>{escape(self._names.text(line['name']))}</td>"
                            + "".join(f"<td align=right>&nbsp;{v}</td>" for v in cells(line))
                            + "</tr>")
            if len(lines) > SUMMARY_LIST_LIMIT:
                rows.append(f"<tr><td><i>+{len(lines) - SUMMARY_LIST_LIMIT} more</i></td></tr>")
            return "<table cellspacing=0 cellpadding=1>" + "".join(rows) + "</table>"

        # 'from <set>' after a caster's figures, for a row named after a
        # buff a set gives under an id of its own (set_text, issue #79):
        # plain text, for the pop-up opens no links, and the set is a link
        # on the caster's gear line
        behind = {line["name"]: sets_behind(effect, self._given.get(line["name"], ()))
                  for line in summary["sources"]}
        with_sets = any(behind.values())

        def applied(line):
            cells = [f"{line['uptime_pct']}%", f"{line['sole_pct']}%", line["spans"]]
            if with_sets:
                sets = behind.get(line["name"])
                cells.append(FROM_SETS.format(sets=escape(" / ".join(sets))) if sets else "")
            return cells

        sections = [table("Applied by", ["uptime", "alone", "spans"] + [""] * with_sets,
                          summary["sources"], applied)]
        if stacks:
            sections.append(table("On", ["uptime", "peak", "at peak", "spans"], summary["targets"],
                                  lambda l: [f"{l['uptime_pct']}%", f"×{l['max_stacks']}",
                                             f"{l['at_max_pct']}%", l["spans"]]))
        else:
            sections.append(table("On", ["uptime", "spans"], summary["targets"],
                                  lambda l: [f"{l['uptime_pct']}%", l["spans"]]))
        grid = matrix(intervals, duration, window=window)
        if (grid and len(grid) <= MATRIX_MAX_SOURCES
                and len(summary["targets"]) <= MATRIX_MAX_TARGETS):
            sources = [line["name"] for line in summary["sources"]]
            rows = ["<tr><th align=left>On \\ by</th>"
                    + "".join(f"<th align=right>&nbsp;{escape(self._names.text(s))}</th>"
                              for s in sources) + "</tr>"]
            for line in summary["targets"]:
                target = line["name"]
                rows.append(f"<tr><td>{escape(self._names.text(target))}</td>" + "".join(
                    f"<td align=right>&nbsp;{grid[s][target]}%</td>" if target in grid[s]
                    else "<td align=right>&nbsp;–</td>" for s in sources) + "</tr>")
            sections.append("<table cellspacing=0 cellpadding=1>" + "".join(rows) + "</table>")
        return "<br>".join(head) + "".join(
            f"<p style='margin-top:6px'>{section}</p>" for section in sections)

    def _armour_summary(self, effect: str, info: dict) -> str:
        """The Armour row's pop-up: the estimate and its reason, the window
        the row covers when it is not the whole fight (issue #64), the
        armour left on average and at the lowest, how much of that time had
        no armour debuff at all, and the damage-weighted remainder."""
        armour = info["armour"]
        duration = int(armour.get("fight_ms") or self._duration)
        scope = info.get("scope", "")
        head = (f"<b>{escape(self._full_label(effect, info), quote=False)}</b>"
                + (f" ({escape(scope)})" if scope else ""))
        target = escape(str(armour.get('target') or ''), quote=False)
        window = armour.get("window_ms") or [0, duration]
        drawn = int(armour.get("drawn_ms") or duration)
        pack_units = int(armour.get("pack_units") or 0)
        if armour.get("pack_only"):
            # A fight without a boss (issue #66): the row is the pack reading
            on = (f"Read each second on the unit the group hit hardest, "
                  f"{pack_units} unit{'s' if pack_units != 1 else ''} in all,")
        else:
            on = f"On {target}"
        if int(window[0]) <= 0 and int(window[1]) >= duration and drawn >= duration:
            when = f"{on} over {_fmt_tick(duration)}"
            of_what = "of the fight"
        else:
            when = (f"{on} from {_fmt_tick(int(window[0]))} to {_fmt_tick(int(window[1]))}, "
                    f"{_fmt_tick(drawn)} of the {_fmt_tick(duration)} fight")
            of_what = "of that time"
        figures = (f"{when}: {int(armour.get('average_left', 0)):,} armour left on average, "
                   f"{int(armour.get('lowest_left', 0)):,} at the lowest; no armour debuff on it "
                   f"for {int(armour.get('no_debuff_pct', 0))}% {of_what}")
        weighted = armour.get("weighted_left")
        if weighted is not None:
            figures += (f". Weighed by the damage dealt, as the Pen and crit tab does: "
                        f"{int(weighted):,} left")
        parts = [head, figures]
        if pack_units and not armour.get("pack_only"):
            # The paler stretches of a boss fight's row: the pack's figures
            pack_drawn = int(armour.get("pack_drawn_ms") or 0)
            pack = (f"The paler {_fmt_tick(pack_drawn)}, read each second on whichever of "
                    f"{pack_units} other unit{'s' if pack_units != 1 else ''} the group hit "
                    f"hardest: {int(armour.get('pack_average_left', 0)):,} left on average, "
                    f"{int(armour.get('pack_lowest_left', 0)):,} at the lowest; no armour debuff "
                    f"for {int(armour.get('pack_no_debuff_pct', 0))}% of that time")
            pack_weighted = armour.get("pack_weighted_left")
            if pack_weighted is not None:
                pack += f". Weighed by the damage dealt: {int(pack_weighted):,} left"
            parts.append(pack)
        parts.append(f"<i>{escape(str(armour.get('explain') or ''), quote=False)}</i>")
        return "<br>".join(parts)

    def _crit_summary(self, effect: str, crit: dict) -> str:
        """The Crit damage row's pop-up (issue #427): the points the group
        added over the time the row covers, by time and by damage, what each
        source gave of them, and how much of the damage was dealt at the
        cap already, each player held against their own."""
        hitting = "the boss" if crit["scope"] == "boss" else "anything"
        parts = [f"<b>{escape(crit['label'])}</b> ({escape(crit['scope'])})",
                 (f"Over the {_fmt_tick(crit['drawn_ms'])} the group was hitting {hitting}: "
                  f"+{crit['average']}% on average, +{crit['highest']}% at the highest")]
        if crit["weighted"] is not None:
            parts.append(f"Weighed by the damage dealt, as the Pen and crit tab does: +{crit['weighted']}%"
                         + (", from" if crit["sources"] else ""))
        rows = "".join(
            f"<tr><td>{escape(source['name'])}</td><td align=right>&nbsp;+{source['average']}</td>"
            f"<td align=right>&nbsp;of {source['full']}</td><td align=right>&nbsp;{source['damage_pct']}%</td></tr>"
            for source in crit["sources"])
        table = ("<table cellspacing=0 cellpadding=1><tr><th></th><th align=right>&nbsp;gave</th>"
                 f"<th></th><th align=right>&nbsp;of the damage had it</th></tr>{rows}</table>" if rows else "")
        end = []
        if crit["at_cap_pct"] is not None:
            raised = crit["raised_cap"]
            caps = f"{CRIT_CAP}%"
            if raised:
                caps += (f"; {raised['cap']}% for the {raised['players']} player"
                         f"{'s' if raised['players'] != 1 else ''} with Above and Beyond, who dealt "
                         f"{raised['damage_pct']}% of it")
            end.append(f"{crit['at_cap_pct']}% of the damage was dealt at the player's own critical damage "
                       f"cap, where more adds nothing ({caps})")
        end.append(f"<i>{escape(crit['explain'], quote=False)}</i>")
        return "<br>".join(parts) + (table or "<br>") + "<br>".join(end)

    def _crit_hover(self, effect: str, crit: dict, ms: int, hits: list) -> str:
        """The Crit damage row's hover at *ms*: the points of that moment and
        what gave them, or why the row is blank there."""
        head = f"<b>{escape(effect)}</b> ({escape(crit['scope'])}) @ {_fmt_tick(ms)} &nbsp;·&nbsp; "
        if not hits:
            return head + ("the group was not hitting the boss" if crit["scope"] == "boss"
                           else "the group hit nothing for this stretch")
        if not hits[-1]["parts"]:
            return head + "nothing from the group"
        return head + f"+{hits[-1]['stacks']}% critical damage<br>{escape(hits[-1]['parts'], quote=False)}"

    def set_moment_links(self, on: bool) -> None:
        """Whether a pop-up opened on a moment of a row ends in a link to
        that moment's events (the Events tab, issue #214): on for a fight
        whose events were recorded."""
        self._moment_links = bool(on)

    def show_summary(self, effect: str, global_pos, at_ms=None) -> "SummaryPopup":
        """Open the pop-up for *effect*'s row at *global_pos*. Opened on a
        moment of the row, *at_ms* into the fight, it ends in a link to the
        events around that moment (moment_requested), which a click on the
        strip already taken by the pop-up could not ask for itself."""
        QToolTip.hideText()
        words = html = self.summary_html(effect)
        if at_ms is not None and self._moment_links:
            html += (f"<p style='margin:6px 0 0 0'><a href='{events_href(at_ms)}'>"
                     f"{MOMENT_LINK} {_fmt_tick(at_ms)}</a></p>")
        info = self._row_info.get(effect, {})
        popup = SummaryPopup(html, self, wrap=bool(info.get("armour") or info.get("crit")))
        popup.effect, popup.words = effect, words
        popup.label.linkActivated.connect(self._on_popup_link)
        popup.show_at(global_pos)
        return popup

    def _on_popup_link(self, href: str) -> None:
        moment = events_from_href(href)
        if moment is not None:
            # The pop-up the link is in closes: it holds no reference here
            label = self.sender()
            popup = label.window() if label is not None else None
            if isinstance(popup, SummaryPopup):
                popup.close()
            self.moment_requested.emit(moment[1])

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.LeftButton and self._rows:
            effect = self._row_at(ev.position())
            if effect:
                # On the track, the moment under the click; on the label, none
                self.show_summary(effect, ev.globalPosition().toPoint(),
                                  at_ms=self._ms_for_x(ev.position().x()))
                return
        super().mouseReleaseEvent(ev)

    # ---- hover attribution ----

    def _faded(self, info: dict, ms: int) -> bool:
        """Whether *ms* is time that a boss row of *info* does not count."""
        return "fight_pct" in info and not any(start <= ms <= end for start, end in self._window)

    def _intervals_at(self, pos):
        """(effect, ms, [intervals active at pos's time]) or None."""
        for row, effect in enumerate(self._rows):
            if self._row_rect(row).adjusted(0, -1, 0, 1).contains(pos):
                ms = self._ms_for_x(pos.x())
                if ms is None:
                    return None
                hits = [iv for iv in self._intervals(effect)
                        if iv["start_ms"] <= ms <= iv["end_ms"]]
                if self._row_info.get(effect, {}).get("players"):
                    # As many as the row counts: where one ends, it is over
                    hits = [iv for iv in hits if self._on_at(iv["start_ms"], iv["end_ms"], ms)]
                return effect, ms, hits
        return None

    def _on_at(self, start: int, end: int, ms: int) -> bool:
        """Whether *ms* is in a step of a share of the group: its last
        moment is the next one's, but at the end of the fight."""
        return start <= ms < end or ms == end == self._duration

    def _on_anyone_pct(self, effect: str) -> int:
        """How long anyone had the buff of a share of the group, by the steps
        its row draws, in which a refresh is no gap."""
        return uptime_pct([{"start_ms": start, "end_ms": end}
                           for start, end, _count in self._tracked[effect]["counts"]], self._duration)

    def changeEvent(self, ev):
        # A new text size: the rows, the label column and the axis are
        # sized from it, so the strip asks its layout for a new height
        if ev.type() == QEvent.FontChange:
            self.updateGeometry()
            self.update()
        super().changeEvent(ev)

    def event(self, ev):
        if ev.type() == QEvent.ToolTip:
            pos = ev.position() if hasattr(ev, "position") else ev.pos()
            # A row's label, whole, with whose effect it is
            labelled = self._label_at(pos)
            if labelled:
                label, scope = labelled
                text = f"<b>{label}</b> ({scope})" if scope else f"<b>{label}</b>"
                # The Armour row's label says where its estimate comes from,
                # and the Crit damage row's what is counted in it
                info = self._row_info.get(self._row_at(pos) or "", {})
                if info.get("players"):
                    text += ("<br>On average over the fight; on anyone for "
                             f"{self._on_anyone_pct(self._row_at(pos))}% of it")
                figure = info.get("armour") or info.get("crit")
                if figure and figure.get("explain"):
                    text += f"<br>{escape(str(figure['explain']), quote=False)}"
                QToolTip.showText(ev.globalPos(), text + CLICK_HINT, self)
                return True
            found = self._intervals_at(pos)
            if found:
                effect, ms, hits = found
                info = self._row_info.get(effect, {})
                if info.get("crit"):
                    QToolTip.showText(ev.globalPos(), self._crit_hover(effect, info["crit"], ms, hits)
                                      + CLICK_HINT, self)
                    return True
                if hits and info.get("armour"):
                    # The armour left at that moment and the debuffs behind it
                    estimate = int(info["armour"].get("estimate") or info.get("stacks_max") or 0)
                    iv = hits[-1]
                    debuffs = str(iv.get("debuffs") or "") or "no armour debuff"
                    taken = int(iv.get("debuff_pen") or 0)
                    lines = [(f"<b>{effect}</b> ({info.get('scope', '')}) @ {_fmt_tick(ms)}"
                              f" &nbsp;·&nbsp; {int(iv.get('stacks') or 0):,} of {estimate:,} left"),
                             escape(debuffs, quote=False)
                             + (f" &nbsp;·&nbsp; {taken:,} off" if taken else "")]
                    if iv.get("pack"):
                        # The pack reading (issue #66): the unit of the moment,
                        # and its own armour when the row's scale is not it
                        unit = escape(str(iv.get("target") or "the unit"), quote=False)
                        lines[0] += f" on {unit}"
                        note = "Read on the unit the group hit hardest that second"
                        unit_armour = int(iv.get("unit_armour") or 0)
                        if unit_armour:
                            note += (f"; its armour is {unit_armour:,}, the row's scale "
                                     f"the {estimate:,} of its target")
                        lines.append(f"<i>{note}</i>")
                    QToolTip.showText(ev.globalPos(), "<br>".join(lines) + CLICK_HINT, self)
                    return True
                if hits:
                    figure = f"uptime {info.get('uptime_pct', 0)}%"
                    if info.get("players"):
                        count = max((n for start, end, n in self._tracked[effect]["counts"]
                                     if self._on_at(start, end, ms)), default=0)
                        figure = (f"{count} of {info['players']} players &nbsp;·&nbsp; "
                                  f"{info.get('uptime_pct', 0)}% on average")
                    lines = [f"<b>{effect}</b> ({info.get('scope', '')}) @ {_fmt_tick(ms)}"
                             f" &nbsp;·&nbsp; {figure}"]
                    names = self._names
                    for iv in hits:
                        who = escape(
                            f"{names.text(iv['source'])} → {names.text(iv['target'])}"
                            if iv.get("source")
                            else f"on {names.text(iv.get('target', ''))}", quote=False)
                        counted = iv.get("stacks") or (info.get("zero_level") and "stacks" in iv)
                        stacks = f" &nbsp; ×{iv['stacks']}" if counted and info.get("stacks_max") else ""
                        lines.append(
                            f"{_fmt_tick(iv['start_ms'])}–{_fmt_tick(iv['end_ms'])}"
                            f" &nbsp; {who}{stacks}")
                    if self._faded(info, ms):
                        lines.append(f"<i>{NOT_COUNTED}</i>")
                    QToolTip.showText(ev.globalPos(), "<br>".join(lines) + CLICK_HINT, self)
                    return True
                if self._faded(info, ms):
                    text = (f"<b>{effect}</b> ({info.get('scope', '')}) @ {_fmt_tick(ms)}"
                            f"<br><i>{NOT_COUNTED}</i>")
                    QToolTip.showText(ev.globalPos(), text + CLICK_HINT, self)
                    return True
                if info.get("armour"):
                    # A blank stretch of the Armour row: the group was not
                    # hitting the target then (issue #64), or, when the row
                    # carries the pack reading too (issue #66), anything
                    ranges = info["armour"].get("window") or []
                    target = str(info["armour"].get("target") or "the target")
                    if "pack_units" in info["armour"]:
                        why = "the group hit nothing for this stretch"
                    elif ranges and ms < int(ranges[0][0]):
                        why = f"{target} not yet engaged"
                    elif ranges and ms > int(ranges[-1][1]):
                        why = f"after the last hit on {target}"
                    else:
                        why = f"no hits on {target} for this stretch"
                    text = (f"<b>{effect}</b> ({info.get('scope', '')}) @ {_fmt_tick(ms)}"
                            f" &nbsp;·&nbsp; {escape(why, quote=False)}")
                    QToolTip.showText(ev.globalPos(), text + CLICK_HINT, self)
                    return True
            QToolTip.hideText()
            return True
        return super().event(ev)


class SummaryPopup(Popup):
    """A row's sources and targets. It keeps no reference to the strip."""

    effect = words = ""  # the row, and what summary_html said of it

    def __init__(self, html: str, parent=None, wrap: bool = False):
        """*wrap*: the text in lines of SUMMARY_WIDTH, for the Armour and
        Crit damage rows' explanations; a rule's tables keep their width."""
        super().__init__(parent)
        self._wrap = wrap
        layout = QVBoxLayout(self.page)
        layout.setContentsMargins(8, 6, 8, 6)
        self.label = PopupText(html)
        self.label.setTextFormat(Qt.RichText)
        # Its text can be selected, and its link to the moment's events
        # followed by mouse or by Tab and Enter
        self.label.setTextInteractionFlags(Qt.TextSelectableByMouse | Qt.LinksAccessibleByMouse
                                           | Qt.LinksAccessibleByKeyboard)
        if wrap:
            self.label.setWordWrap(True)
            self.label.setFixedWidth(scaled_px(SUMMARY_WIDTH))
        layout.addWidget(self.label)

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() == QEvent.FontChange and self._wrap:
            self.label.setFixedWidth(scaled_px(SUMMARY_WIDTH))
