"""
The fight list's columns (issue #375): what a fight row says in each, how
wide each is, and what its hover adds.

A fight row was one sentence, 'Yandir the Butcher · Wipe 37% · 2:25 ·
546.8k gdps · 19:07:01', so nothing lined up from row to row and no figure
could be read down the list. It is now eight slots: the time, the name, the
verdict, the (i), the deaths, the length, the group dps and, on a boss
pull, a bar of it. The rows stay rows of the one list (gui.fight_list) and its delegate draws the slots: a
table would have brought labels and columns to drag, but also two strips
pinned at its top, spans for the header, run, result and banner rows, Left
and Right between cells, and a screen reader that reads cell by cell.

Each slot but the name's is as wide as its widest usual value in the list's
font (TEMPLATES), so no column moves when a 1.71M comes in, and the name has
the rest. The digits of Segoe UI are one width in its regular weight and
not in its semibold, so the figures are regular. Under NAME_FLOOR of room
for the name the length gives way, then the bar (GIVES_WAY), each for the
whole list at once so the rest still lines up; the length is in the time's
hover. In the Windows 11 look at 100% text a list has every column from
387 px and the bar from 354. The default window's list is 360 px: the bar
has the length's place there and the name 96 px, where the boss's name is
whole in two of three of 2,733 boss fights (four of five with the length
and no bar). All of them are whole from 457 px. Narrower than the columns
without either, about 315 px, or at large text, the list scrolls sideways.
Qt then makes every row as wide as the widest, so the slots are placed from
the row's left edge and the viewport's width, never from the row's right
edge.

What is wider than its slot is written shorter, with the whole in the
slot's hover: 'Lost sight 31%, group went on' is 168 px where 'Wipe 100%' is
63, so the slot has the word and the percentage, 'Lost 31%'; 'Wipe 0.04%'
is 66 px, so a boss's last percent has one decimal there and is never
written as none; '100:00' is 33 px where '88:88' is 27 and ran into the
deaths, so a length from 100 minutes is '1h40'. Deaths of three digits take
the space before them: the most in one of 2,652 indexed boss fights is 93.
A kill of one twin with the other last seen alive (pull_outcome.
killed_alone), 'Kill (Zilyesset)' in full, was most likely a wipe, so it is
'Kill?' and not in a kill's colour: nothing on a plain 'Kill' would say that
its hover has a doubt. A name that is cut ends in '…' and has a hover then, and
only then. The time is the hour and the minute, also in a block that runs
past midnight: its header has the dates and the hover has the fight's, with
its start and end to the second. The end is the start and the length;
the entry's ended_at is when the app built it, which in a review is when
the log was replayed.

Most rows are trash: 77 of 103 in five logs replayed for the issue, 36 of
42 in an Infinite Archive run. A row without a pull record (pull_outcome,
which takes a unit the game flags as a boss) is drawn quiet and in regular
weight, a boss's name semibold in the text's colour. The deaths are in the
text's colour on both, so that a trash fight that killed people is not
buried, and an empty slot says that nobody died. A screen reader hears the
count in the row's description (fight_description); the row's text has the
skull alone.

The bar is a boss pull's group dps against its block's best pull's, linear
from zero, beside the figure and in the rows' one quiet grey, so that a
kill's and a wipe's colours stay the only ones in a row. A trash fight has
none: 34 of the 36 in that Infinite Archive run lasted under 15 seconds,
and without one the bar marks the boss rows too. Short pulls do not set the
scale (BAR_FLOOR_S), as they top their block: in 77 of 339 blocks of the
fight index (a day, zone and difficulty each) the best group dps came from
a pull under 20 seconds. The floor is on the dps time, the group's first hit
to its last, which the figure is divided by: on the fight's length, a fight
of 41 seconds with 12 of hits set the scale, and in 20 blocks such a pull
topped every one with 30 seconds of hits, by 1.4 times or more in 11 of them
and 4.36 at worst. With the floor, 754 of 2,733 bars are under half their
slot, and 1,076 without it. A shorter pull over the best has the whole slot
and no more, and a block with no pull that long takes its best one.
Other scales fail: against the whole list's best, as a solo block and a
trial differ about tenfold; against the same boss's, as 1,128 of 1,532
bosses in an evening had a single pull, whose bar would be full; and on a
log scale a length is no amount. The best is looked for again among the
block's own fights at each new or updated one (gui.fight_list), as a fight
the group fought on gets new figures and a best can fall. Between the two a
bar goes by the figures as the rows have them (Cells.pull_dps, Scale.dps):
the engine writes a fight's new ones on its own thread, before the list is
told, and a repaint in between drew a new bar beside an old figure.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from PySide6.QtGui import QFont, QFontMetrics

from gui.fight_render import (
    DEATH_CUE,
    ISSUES_LIST_CUE,
    age_text,
    has_issues,
    issues_description,
)
from gui.text_size import scaled_px
from pull_outcome import (
    CUT_WORD,
    UNSEEN,
    WORDS,
    clock,
    dps_text,
    health_text,
    killed_alone,
)

COLUMNS = ("time", "name", "result", "mark", "dead", "length", "dps", "bar")
RIGHT_ALIGNED = frozenset(("dead", "length", "dps"))

# What a narrow list does without, the first first
GIVES_WAY = ("length", "bar")

# The widest usual value of each column, which its slot is measured for; the
# name has no slot of its own, and the bar's is BAR_PX
TEMPLATES = {"time": "88:88", "result": "Wipe 100%", "mark": ISSUES_LIST_CUE,
             "dead": f"{DEATH_CUE}88", "length": "88:88", "dps": "888.8k"}

# Pixels at 100% text: between two columns, after the last, and the least a
# name has before another column gives way; the bar's slot and its height
GAP = 6
RIGHT_PAD = 6
NAME_FLOOR = 90
BAR_PX = 38
BAR_HEIGHT = 6

# The least dps time, in seconds, of a pull that sets a block's scale
BAR_FLOOR_S = 30

# A date as the list writes it, whatever the system's language
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

NO_TIME = "–"


@dataclass(frozen=True)
class Cells:
    """What a fight row says in each column, '' in an empty one, whether
    it is a boss's, and the group dps its bar shows, 0 for no bar."""

    time: str
    name: str
    result: str
    mark: str
    dead: str
    length: str
    dps: str
    boss: bool
    pull_dps: float


@dataclass(frozen=True)
class Scale:
    """What a block's bars are measured against: a pull, its group dps when
    it was chosen, and whether it is one of BAR_FLOOR_S or longer."""

    entry: object
    dps: float
    long: bool


def fight_datetime(value) -> datetime | None:
    """Parse the fight list's local timestamp, or None for a legacy value."""
    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")  # noqa: DTZ007  local, as the engine writes it
    except (TypeError, ValueError):
        return None


def short_verdict(pull: dict | None) -> str:
    """The word and the percentage of a pull's verdict (pull_outcome.
    outcome_text), 'Wipe 37%', 'Lost 31%', 'Kill', 'Kill?' for one twin's
    alone; '' without a pull."""
    if not pull:
        return ""
    if killed_alone(pull):
        return f"{WORDS['kill']}?"
    outcome = pull.get("outcome")
    word = (CUT_WORD if pull.get("cut") else "Lost" if outcome == UNSEEN
            else WORDS.get(outcome, ""))
    left = pull.get("health_left")
    if left is None or word == WORDS["kill"]:
        return word
    if 0 < left < 1:
        return f"{word} {max(0.1, left):.1f}%"
    return f"{word} {health_text(left) if left else '0%'}"


def short_length(seconds) -> str:
    """A length in the width of '88:88': as clock has it, '2:25', and from
    100 minutes in hours, '1h40'."""
    minutes = round(float(seconds or 0)) // 60
    return f"{minutes // 60}h{minutes % 60:02d}" if minutes >= 100 else clock(seconds)


def _whole_dps(dps) -> str:
    """dps_text, with 999,950 and up as '1.00M' and not '1000.0k'."""
    return "1.00M" if 999_950 <= float(dps or 0) < 1_000_000 else dps_text(dps)


def short_dps(dps) -> str:
    """A dps in the width of '888.8k': as dps_text has it, '1.71M', and from
    ten million in three figures, '12.3M'."""
    dps = float(dps or 0)
    return f"{dps / 1_000_000:.3g}M" if dps >= 9_995_000 else _whole_dps(dps)


def cells_of(entry) -> Cells:
    """What *entry*'s row says."""
    stamp = fight_datetime(getattr(entry, "timestamp", None))
    pull = getattr(entry, "pull", None)
    deaths = int(entry.deaths or 0)
    return Cells(
        time=stamp.strftime("%H:%M") if stamp is not None else NO_TIME,
        name=str(entry.boss_name or ""),
        result=short_verdict(pull),
        mark=ISSUES_LIST_CUE if has_issues(entry) else "",
        dead=f"{DEATH_CUE}{deaths}" if deaths else "",
        length=short_length(entry.duration_s),
        dps=short_dps(entry.group_dps),
        boss=bool(pull),
        pull_dps=float(entry.group_dps or 0) if pull else 0.0)


def _sets_scale(entry) -> bool:
    """Whether a pull's dps is over enough time for it, in whole seconds as
    the app writes them; by its length where an older entry has no dps
    time."""
    return round(float(getattr(entry, "dps_time_s", 0) or entry.duration_s or 0)) >= BAR_FLOOR_S


def bar_scale(entries) -> Scale | None:
    """What the bars of a block's *entries* are measured against: the boss
    pull of the best group dps of BAR_FLOOR_S or longer, else of the best;
    None without a boss pull that did damage."""
    pulls = [entry for entry in entries if getattr(entry, "pull", None) and entry.group_dps]
    long = [entry for entry in pulls if _sets_scale(entry)]
    best = max(long or pulls, key=lambda entry: entry.group_dps, default=None)
    return Scale(best, float(best.group_dps), bool(long)) if best is not None else None


def dps_share(pull_dps: float, scale: Scale | None) -> float:
    """How much of its slot the bar of a row with *pull_dps* (Cells) fills, 0
    to 1, *scale* its block's; 0 for no bar."""
    return min(1.0, pull_dps / scale.dps) if scale is not None else 0.0


def cell_font(font: QFont, column: str, boss: bool) -> QFont:
    """The font of a row's *column*, from the row's own. Always a copy: a
    style option's font goes with the option, and a cell outlives it."""
    font = QFont(font)
    if column == "result" or (column == "name" and boss):
        font.setWeight(QFont.Bold if column == "result" else QFont.DemiBold)
    return font


def slot_widths(font: QFont) -> dict:
    """Each column's width in *font*, in pixels; the name's is its floor."""
    widths = {column: QFontMetrics(cell_font(font, column, False)).horizontalAdvance(text)
              for column, text in TEMPLATES.items()}
    widths["name"] = scaled_px(NAME_FLOOR)
    widths["bar"] = scaled_px(BAR_PX)
    return widths


def _needed(widths: dict, columns) -> int:
    """The least *columns* need, the name at its floor."""
    gap = scaled_px(GAP)
    return sum(widths[column] + gap for column in columns) - gap


def least_width(widths: dict) -> int:
    """The least a row needs, without what gives way."""
    return _needed(widths, [column for column in COLUMNS if column not in GIVES_WAY])


def place(widths: dict, room: int) -> dict:
    """{column: (x, width)} in *room* pixels, x from the first column's
    left: without the length when the name would have less than its floor,
    and without the bar too when it still would. A length that has given way
    stays away where the bar's going leaves room for it."""
    shown = list(COLUMNS)
    for column in GIVES_WAY:
        if _needed(widths, shown) > room:
            shown.remove(column)
    spare = room - _needed(widths, shown)
    out, x = {}, 0
    for column in shown:
        width = widths[column] + (max(0, spare) if column == "name" else 0)
        out[column] = (x, width)
        x += width + scaled_px(GAP)
    return out


# ------------------------------------------------------------- hovers --

def time_hover(entry, now: datetime | None = None) -> str:
    """'Sun 11 Oct 2026, 19:07:01 to 19:09:26', and under it the length and
    how long ago the fight ended."""
    length = round(float(entry.duration_s or 0))
    under = f"Length {clock(length)}"
    start = fight_datetime(getattr(entry, "timestamp", None))
    if start is None:
        return f"Start not known\n{under}"
    end = start + timedelta(seconds=length)
    ago = (now or datetime.now()).timestamp() - end.timestamp()  # noqa: DTZ005  local, as the start is
    if ago >= 0:
        under += f", ended {age_text(ago)} ago"
    return (f"{DAYS[start.weekday()]} {start.day} {MONTHS[start.month - 1]} {start.year}, "
            f"{start:%H:%M:%S} to {end:%H:%M:%S}\n{under}")


def dps_hover(entry, scale: Scale | None = None) -> str:
    """'Group dps 546.8k', with the group's dps on the bosses in a boss's
    fight and, under it, what its bar is measured against, *scale* its
    block's; without the bar's line where no bar is drawn."""
    text = f"Group dps {_whole_dps(entry.group_dps)}"
    if getattr(entry, "pull", None):
        text += f", boss dps {_whole_dps(getattr(entry, 'group_boss_dps', 0))}"
    if scale is None or not getattr(entry, "pull", None) or not entry.group_dps:
        return text
    best = scale.entry
    against = "this block's best pull" + (
        f" with {BAR_FLOOR_S}s or more of dps time" if scale.long else "")
    if entry is best:
        return f"{text}\nBar: {against}"
    percent = 100 * entry.group_dps / scale.dps
    # 99.8% is not the whole of it, nor 0.2% none
    share = ("full, above" if percent > 100 else "level with" if percent == 100
             else f"{min(99, max(1, round(percent)))}% of")
    start = fight_datetime(getattr(best, "timestamp", None))
    at = f" at {start:%H:%M}" if start is not None else ""
    return f"{text}\nBar: {share} {against}: {best.boss_name}{at}, {_whole_dps(scale.dps)}"


def fight_description(entry) -> str:
    """What a screen reader hears for a fight row besides its text: how many
    died, and the (i)'s count. It names nobody."""
    deaths = int(entry.deaths or 0)
    said = [f"{deaths} death{'' if deaths == 1 else 's'}"] if deaths else []
    issues = issues_description(entry)
    return ". ".join(said + ([issues] if issues else []))
