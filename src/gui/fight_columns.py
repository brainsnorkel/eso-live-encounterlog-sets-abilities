"""
The fight list's columns (issue #375): what a fight row says in each, how
wide each is, and what its hover adds.

A fight row was one sentence, 'Yandir the Butcher · Wipe 37% · 2:25 ·
546.8k gdps · 19:07:01', so nothing lined up from row to row and no figure
could be read down the list. It is now seven slots: the time, the name, the
verdict, the (i), the deaths, the length and the group dps. The rows stay
rows of the one list (gui.fight_list) and its delegate draws the slots: a
table would have brought labels and columns to drag, but also two strips
pinned at its top, spans for the header, run, result and banner rows, Left
and Right between cells, and a screen reader that reads cell by cell.

Each slot but the name's is as wide as its widest usual value in the list's
font (TEMPLATES), so no column moves when a 1.71M comes in, and the name has
the rest. The digits of Segoe UI are one width in its regular weight and
not in its semibold, so the figures are regular. Under NAME_FLOOR of room
for the name the length gives way, for the whole list at once so the rest
still lines up; it is in the time's hover. In the Windows 11 look at 100%
text a list has every column from 343 px. The name has 107 px in the default
window's 360 px list, where the boss's name is whole in four of five of
2,733 boss fights, and in all of them from 413 px. Narrower than the columns
without the length, 310 px, or at large text, the list scrolls sideways. Qt
then makes every row as wide as the widest, so the slots are placed from the
row's left edge and the viewport's width, never from the row's right edge.

What is wider than its slot is written shorter, with the whole in the
slot's hover: 'Lost sight 31%, group went on' is 168 px where 'Wipe 100%' is
63, so the slot has the word and the percentage, 'Lost 31%'; 'Stopped
100%' (issue #460) is 75 and 'Stop 100%' 55, at the 9 point Segoe UI that
gives 'Wipe 100%' 58, so a fight the log stopped in is 'Stop 45%' there and
'Logging stopped 45%' in the hover and the fight; 'Wipe 0.04%'
is 66 px, so a boss's last percent has one decimal there and is never
written as none; '100:00' is 33 px where '88:88' is 27 and ran into the
deaths, so a length from 100 minutes is '1h40'. Deaths of three digits take
the space before them: the most in one of 2,652 indexed boss fights is 93.
A name that is cut ends in '…' and has a hover then, and only then. The time
is the hour and the minute, also in a block that runs past midnight: its
header has the dates and the hover has the fight's, with its start and end to
the second. The end is the start and the length; the entry's ended_at is when
the app built it, which in a review is when the log was replayed.

Most rows are trash: 77 of 103 in five logs replayed for the issue, 36 of
42 in an Infinite Archive run. A row without a pull record (pull_outcome,
which takes a unit the game flags as a boss) is drawn quiet and in regular
weight, a boss's name semibold in the text's colour. Its result slot is
empty, unless the log stopped in it (issue #474): then it has 'Stop' with no
percentage, as there is no boss's health to give, bold in the text's colour
as a pull's 'Stop 45%' is, and its time's hover says when logging stopped
rather than when the fight ended. Of the 15 fights still in combat as the
maintainer's 438 split logs stop, 8 have no pull. The deaths are in the
text's colour on both, so that a trash fight that killed people is not
buried, and an empty slot says that nobody died. A screen reader hears the
count in the row's description (fight_description); the row's text has the
skull alone.

From 0.60.0 until issue #459 a boss pull had a bar right of its dps, against
its block's best pull. It was not worth its 44 px, which cost the default
window the length; #375 and #401 have its measurements.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from PySide6.QtGui import QFont, QFontMetrics

from archive_run import place_of, place_text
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
    STOPPED,
    UNSEEN,
    WORDS,
    clock,
    dps_text,
    health_text,
)

COLUMNS = ("time", "name", "result", "mark", "dead", "length", "dps")
RIGHT_ALIGNED = frozenset(("dead", "length", "dps"))

# The widest usual value of each column, which its slot is measured for; the
# name has no slot of its own
TEMPLATES = {"time": "88:88", "result": "Wipe 100%", "mark": ISSUES_LIST_CUE,
             "dead": f"{DEATH_CUE}88", "length": "88:88", "dps": "888.8k"}

# Pixels at 100% text: between two columns, after the last, and the least a
# name has before the length gives way
GAP = 6
RIGHT_PAD = 6
NAME_FLOOR = 90

# A date as the list writes it, whatever the system's language
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

NO_TIME = "–"

# The verdicts too long for the result's slot
SHORT_WORDS = {UNSEEN: "Lost", STOPPED: "Stop"}


@dataclass(frozen=True)
class Cells:
    """What a fight row says in each column, '' in an empty one, and
    whether it is a boss's."""

    time: str
    name: str
    result: str
    mark: str
    dead: str
    length: str
    dps: str
    boss: bool


def fight_datetime(value) -> datetime | None:
    """Parse the fight list's local timestamp, or None for a legacy value."""
    try:
        return datetime.strptime(str(value), "%Y-%m-%d %H:%M:%S")  # noqa: DTZ007  local, as the engine writes it
    except (TypeError, ValueError):
        return None


def short_verdict(pull: dict | None) -> str:
    """The word and the percentage of a pull's verdict (pull_outcome.
    outcome_text), 'Wipe 37%', 'Lost 31%', 'Stop 45%', 'Kill'; '' without
    a pull."""
    if not pull:
        return ""
    outcome = pull.get("outcome")
    word = (CUT_WORD if pull.get("cut")
            else SHORT_WORDS.get(outcome) or WORDS.get(outcome, ""))
    left = pull.get("health_left")
    if left is None or word == WORDS["kill"]:
        return word
    if 0 < left < 1:
        return f"{word} {max(0.1, left):.1f}%"
    return f"{word} {health_text(left) if left else '0%'}"


def short_result(entry) -> str:
    """The result slot of *entry*'s row: its pull's short_verdict, or
    'Stop' for a fight with no pull that the log stopped in
    (pull_outcome.fight_outcome_text, issue #474)."""
    text = short_verdict(getattr(entry, "pull", None))
    if not text and getattr(entry, "log_stopped", False):
        return SHORT_WORDS[STOPPED]
    return text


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
        result=short_result(entry),
        mark=ISSUES_LIST_CUE if has_issues(entry) else "",
        dead=f"{DEATH_CUE}{deaths}" if deaths else "",
        length=short_length(entry.duration_s),
        dps=short_dps(entry.group_dps),
        boss=bool(pull))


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
    return widths


def least_width(widths: dict) -> int:
    """The least the columns need, without the length."""
    gap = scaled_px(GAP)
    return sum(widths[column] + gap for column in COLUMNS if column != "length") - gap


def place(widths: dict, room: int) -> dict:
    """{column: (x, width)} in *room* pixels, x from the first column's
    left: without the length when the name would have less than its floor."""
    spare = room - least_width(widths)
    length = widths["length"] + scaled_px(GAP)
    shown = [column for column in COLUMNS if column != "length" or spare >= length]
    spare -= length if "length" in shown else 0
    out, x = {}, 0
    for column in shown:
        width = widths[column] + (max(0, spare) if column == "name" else 0)
        out[column] = (x, width)
        x += width + scaled_px(GAP)
    return out


# ------------------------------------------------------------- hovers --

def time_hover(entry, now: datetime | None = None) -> str:
    """'Sun 11 Oct 2026, 19:07:01 to 19:09:26', and under it the length and
    how long ago the fight ended, or logging stopped in it (issue #474); then, for a fight of an Infinite Archive
    run, 'Arc 1 · Cycle 3 · Stage 2' (archive_run, issue #454): the list
    has a row for each cycle and none for a stage."""
    length = round(float(entry.duration_s or 0))
    under = f"Length {clock(length)}"
    where = f"\n{place_text(place_of(entry))}" if place_of(entry) else ""
    start = fight_datetime(getattr(entry, "timestamp", None))
    if start is None:
        return f"Start not known\n{under}{where}"
    end = start + timedelta(seconds=length)
    ago = (now or datetime.now()).timestamp() - end.timestamp()  # noqa: DTZ005  local, as the start is
    if ago >= 0:
        ended = "logging stopped" if getattr(entry, "log_stopped", False) else "ended"
        under += f", {ended} {age_text(ago)} ago"
    return (f"{DAYS[start.weekday()]} {start.day} {MONTHS[start.month - 1]} {start.year}, "
            f"{start:%H:%M:%S} to {end:%H:%M:%S}\n{under}{where}")


def dps_hover(entry) -> str:
    """'Group dps 546.8k', with the group's dps on the bosses in a boss's
    fight."""
    text = f"Group dps {_whole_dps(entry.group_dps)}"
    if getattr(entry, "pull", None):
        text += f", boss dps {_whole_dps(getattr(entry, 'group_boss_dps', 0))}"
    return text


def fight_description(entry) -> str:
    """What a screen reader hears for a fight row besides its text: how many
    died, and the (i)'s count. It names nobody."""
    deaths = int(entry.deaths or 0)
    said = [f"{deaths} death{'' if deaths == 1 else 's'}"] if deaths else []
    issues = issues_description(entry)
    return ". ".join(said + ([issues] if issues else []))
