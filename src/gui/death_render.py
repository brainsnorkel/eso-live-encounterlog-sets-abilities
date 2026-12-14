"""
Death recap rendering: the button a player's row gets in the fight view when
they died, its hover summary, and the recap window's HTML (the last seconds
of damage and healing before each of that player's deaths, each followed by
a summary of the kinds of damage in it, and the whole fight's damage taken
at the bottom).

The data is FightHistoryEntry.death_recaps, built by the engine's
death_recap module, and the player dict's 'taken' key (damage_kinds).
Colors are theme-aware like the rest of the fight pane.

The kinds summary (issue #73). Each of the three splits (direct against over
time, area against single target, Martial against Magical) is a two-colour
bar: a one-row table of two cells with a bgcolor and percentage widths, which
Qt's rich text draws without images, between the two sides' labels with
their amounts and percentages. A side's label is a link to the ESO-Hub page
of the first Warfare star that acts on it, with hover text naming every such
star and its tooltip (damage_kinds.stars_for), the pattern the ability names
use: the hover tells, the click opens the page. Below the bars: the damage
types behind the sides, the amounts outside them (Oblivion, fall, drowning,
untyped), what got through while blocking, what shields absorbed, hits
avoided, the healing received against the overheal, and the killing
blow's overkill. The same block draws a death's last seconds and the whole
fight, so the two read alike.

The order (issue #95). The event table is what the window is opened for, so
each death's table sits right under its "Killed by" line, that death's
kinds summary under the table as its footing, and the whole fight's block
closes the window; the first version opened with the fight block and put
each death's bars above its table, a screen of figures before the hits.
Damage over time is written DoT and healing over time HoT, the game's words
and the ones the Result column already used. The window's length is a
setting (1 to 10 seconds); each recap carries the one it was built with,
and window_seconds reads it, five for a recap from before the setting.
"""

import html
from typing import Dict, List, Optional

from damage_kinds import (
    FALL_LABEL,
    SIDE_LABELS,
    SPLITS,
    rows_have_kinds,
    stars_for,
    summary_of_rows,
    summary_of_taken,
    type_label,
)
from death_recap import HEALTH_CAUSE, LEGACY_WINDOW_MS
from gui.keys import key_text
from gui.name_mask import NO_MASK
from pull_outcome import at_clock, dead_hover_text
from gui.text_size import scaled_px

DEATHS_HREF = "esolog:deaths/"  # + the player's unit id
# + the player's unit id, '/' and the death's number from 1: one death of a
# player, as a list of the fight's deaths links each to its recap (issue
# #196); apart from DEATHS_HREF, which is the player's chip
RECAP_HREF = "esolog:recap/"
# The fight header's Deaths N: every death of the fight, on the main
# window's Deaths tab (issue #196)
FIGHT_DEATHS_HREF = "esolog:fightdeaths/"
FIGHT_DEATHS_TIP = f"Click for every death of the fight, on the Deaths tab ({key_text('Alt+E')})"
# + the key of the unit to select ('' for none), '/' and a moment in ms into
# the fight: the positions window at that moment (issue #214). A moment,
# not a death's number as RECAP_HREF carries: a death the game writes late
# is put in time order and numbers the later ones afresh, and the rows of
# other kinds to come (the fight's events) link a moment too
POSITIONS_HREF = "esolog:positions/"
# The fight header's Positions: the window at the fight's first death, that
# player selected, else at its start (fight_moment)
FIGHT_POSITIONS_HREF = "esolog:positions/fight"
FIGHT_REPLAY_LABEL = "Replay fight"
DEATH_REPLAY_LABEL = "Replay here"
# A link to the Events tab around a moment (issue #214): + the unit key of
# the player whose death it is ('' for none), '/', and the ms into the fight
EVENTS_HREF = "esolog:events/"
EVENTS_LABEL = "Events"
# + the death's number from 1: the <a name> each death's recap begins with,
# where a link to that death scrolls to
DEATH_ANCHOR = "death-"
# In place of the fight block, the line to the player's whole fight's damage
# taken on a page of its own (issue #196)
FIGHT_LINK_LEAD = "Over the whole fight:"
FIGHT_LINK_TEXT = "Damage taken tab"
SKULL = "☠"
ICON_PX = 20  # ability icon edge in the recap table
# The dying player's own casts among the table's rows (issue #214): the
# Result column's word, and the kind of an extra after it (casts.kind_of,
# the cast's 'extra'; casts.EXTRA_KINDS's kinds, which a test holds it to)
CAST_LABEL = "Cast"
CAST_KIND_LABELS = {"light": "light attack", "heavy": "heavy attack", "bash": "bash",
                    "swap": "weapon swap", "dodge": "dodge", "synergy": "synergy",
                    "potion": "potion", "break_free": "Break Free"}
NOT_RECORDED = "Damage kinds were not recorded for this fight."
NO_DAMAGE_IN_WINDOW = "No damage other than the killing blow was logged in the window."
NO_DAMAGE_TAKEN = "This player took no damage in this fight."
# Beside the time of a death the log wrote no line for within a second
# (issue #221; a few come up to 3 s late): it is counted from the player's
# health reaching 0, its killer the hit that left them there
NO_DEATH_LINE = "read from health reaching 0: no death line within a second"
FIGHT_BLOCK_TITLE = "Damage taken this fight"
TOP_ABILITIES = 5  # the fight block lists this many abilities
# The link beside the fight block's title to the damage taken window
# (taken_render, issue #98), which has every ability, the sources and the
# healers; the recap keeps its top few
TAKEN_WINDOW_LINK = "every ability, by source and by healer, in its own window"
# A side narrower than this keeps its percentage off the bar (it would not fit)
MIN_BAR_TEXT_PCT = 8
# The words for the over-time sides: damage over time as the bars label it
# (damage_kinds.SIDE_LABELS), healing over time beside it
DOT_LABEL = SIDE_LABELS["dot"]
HOT_LABEL = "HoT"
# What a healing side's star hover is headed with
HEAL_SIDE_WORDS = {"direct": "direct healing", "dot": f"healing over time ({HOT_LABEL})",
                   "landed": "healing received", "overheal": "overheal"}

RESULT_LABELS = {
    "DAMAGE": "Hit",
    "CRITICAL_DAMAGE": "Critical hit",
    "DOT_TICK": "DoT",
    "DOT_TICK_CRITICAL": "DoT crit",
    "BLOCKED_DAMAGE": "Blocked",
    "FALL_DAMAGE": "Fall",
    "DODGED": "Dodged",
    "MISS": "Missed",
    "HEAL": "Heal",
    "CRITICAL_HEAL": "Critical heal",
    "HOT_TICK": "HoT",
    "HOT_TICK_CRITICAL": "HoT crit",
    "DAMAGE_SHIELDED": "Absorbed",
    "HEAL_ABSORBED": "Heal absorbed",
}

_THEMES = {
    # dark background: lighter accents
    True: {
        "text": "#e8eaed",
        "muted": "#9aa0a6",
        "damage": "#ef9a9a",
        "heal": "#81c784",
        "shield": "#4fc3f7",
        "health": ("#81c784", "#ffd54f", "#ffb74d", "#e57373"),
        "chip_fg": "#1b1b1b",
        "chip_bg": "#e57373",
        "rule": "#45494f",
        "final_bg": "#3a2a2a",
        # the two sides of a kinds bar, and the text drawn on them
        "bar_left": "#8e4b43",
        "bar_right": "#3f6482",
        "bar_text": "#f1f3f4",
        "bar_empty": "#2a2e33",
    },
    # light background: darker, saturated accents
    False: {
        "text": "#202124",
        "muted": "#5f6368",
        "damage": "#c62828",
        "heal": "#2e7d32",
        "shield": "#1565c0",
        "health": ("#2e7d32", "#856900", "#aa5600", "#c62828"),
        "chip_fg": "#ffffff",
        "chip_bg": "#c62828",
        "rule": "#d6d9dc",
        "final_bg": "#fdecea",
        "bar_left": "#e9a59c",
        "bar_right": "#a7c6e2",
        "bar_text": "#202124",
        "bar_empty": "#eceff1",
    },
}


def death_href(unit_id) -> str:
    return f"{DEATHS_HREF}{unit_id}"


def unit_from_href(href: str) -> Optional[str]:
    """The player's unit id when *href* is a death-recap button, else None."""
    if href and href.startswith(DEATHS_HREF):
        return href[len(DEATHS_HREF):]
    return None


def recap_href(unit_id, number: int) -> str:
    """The link to death *number* (from 1) of the player *unit_id*."""
    return f"{RECAP_HREF}{unit_id}/{int(number)}"


def recap_from_href(href: str) -> tuple[str, int] | None:
    """(unit id, death number) when *href* is a link to one death, else
    None."""
    if not (href and href.startswith(RECAP_HREF)):
        return None
    unit_id, _, number = href[len(RECAP_HREF):].rpartition("/")
    if not unit_id or not number.isdigit() or int(number) < 1:
        return None
    return unit_id, int(number)


def death_anchor(number: int) -> str:
    """The <a name> death *number*'s recap begins with."""
    return f"{DEATH_ANCHOR}{int(number)}"


def positions_known(entry) -> bool:
    """Whether the fight *entry*'s lines can be looked for on disk again
    (fight_locator, issue #214): it has a locator and the locator knows its
    session, whose BEGIN_LOG the reader finds the fight from. A fight with
    neither (one from before the locator, or from a log whose session start
    the engine never read) gets no Positions link anywhere: a link that
    could only say it found nothing is not drawn."""
    locator = getattr(entry, "locator", None)
    return locator is not None and getattr(locator, "session_epoch_ms", None) is not None


def events_known(entry) -> bool:
    """Whether the fight *entry* has its events recorded (fight_events,
    issue #214), so a death can link to the Events tab around it."""
    return getattr(entry, "events", None) is not None


def events_href(ms, unit_key="") -> str:
    """The link to the Events tab around the moment *ms* into the fight;
    with *unit_key*, a player's row 'unit_id', for that player's death
    then: the tab selects the row that tells it, which for players who
    died together is one row at the first death's time."""
    return f"{EVENTS_HREF}{unit_key or ''}/{int(ms)}"


def events_from_href(href: str) -> tuple[str, int] | None:
    """(unit key or '', ms into the fight) of an Events link, None for any
    other link."""
    if not (href and href.startswith(EVENTS_HREF)):
        return None
    unit_key, slash, ms = href[len(EVENTS_HREF):].rpartition("/")
    return (unit_key, int(ms)) if slash and ms.isdigit() else None


def death_events_tooltips(entry) -> dict[str, str]:
    """Hover text per death's Events link in the player window's recap
    headings; {} for a fight with no events recorded (events_known)."""
    if not events_known(entry):
        return {}
    tips = {}
    for recap in getattr(entry, "death_recaps", None) or []:
        ms = recap.get("time_ms") or 0
        tips[events_href(ms, recap.get("unit_id", ""))] = (
            f"<b>Events around {_clock(ms)}</b><br><span style='font-size:85%'>"
            f"Click for what happened in the fight in the seconds either side "
            f"of this death, on the Events tab</span>")
    return tips


def positions_href(unit_key, ms) -> str:
    """The link to the moment *ms* (ms into the fight, from its
    BEGIN_COMBAT) in the positions window, the unit *unit_key* selected (a
    player's or companion's row 'unit_id', which is its FightUnit.key;
    None or '' for none)."""
    return f"{POSITIONS_HREF}{unit_key or ''}/{int(ms)}"


def positions_from_href(href: str) -> tuple[str, int] | None:
    """(unit key, '' for none; ms into the fight, negative in the lead-in)
    when *href* is a link to a moment, else None, the header's
    FIGHT_POSITIONS_HREF too. The unit key is read up to the last '/': a
    player's key is digits and a companion's 'c<owner>-<monster>'."""
    if not (href and href.startswith(POSITIONS_HREF)):
        return None
    unit_key, slash, ms = href[len(POSITIONS_HREF):].rpartition("/")
    digits = ms.removeprefix("-")
    if not slash or not (digits.isascii() and digits.isdigit()):
        return None
    return unit_key, int(ms)


def fight_moment(entry) -> tuple[int, str | None]:
    """Where the fight header's Positions opens (issue #214): (ms into the
    fight, the unit to select). At the fight's first death, the player who
    died selected, as the decision on the replay design's U8 has it: the
    lead-in before the pull is an empty picture, and the first death is
    what a reader of a wipe looks for first. With no death, the fight's
    start, nobody selected. The first by time, the engine's order at the
    same moment, as the Deaths tab lists them."""
    recaps = getattr(entry, "death_recaps", None) or []
    if not recaps:
        return 0, None
    _ms, _index, first = min((int(recap.get("time_ms") or 0), index, recap)
                             for index, recap in enumerate(recaps))
    return int(first.get("time_ms") or 0), str(first.get("unit_id", "")) or None


def death_positions_tooltips(entry) -> dict[str, str]:
    """Hover text per death's Replay here link (the Deaths tab's rows and the
    player window's recap headings: one href per death, the same on both);
    {} for a fight with no Positions links (positions_known). It names no
    player, so Hide names has nothing in it to hide."""
    if not positions_known(entry):
        return {}
    tips = {}
    for recap in getattr(entry, "death_recaps", None) or []:
        ms = recap.get("time_ms") or 0
        tips[positions_href(recap.get("unit_id", ""), ms)] = (
            f"<b>{DEATH_REPLAY_LABEL}</b><br><span style='font-size:85%'>"
            f"Paused at {_clock(ms)} into the fight, as this player died</span>")
    return tips


def fight_positions_tooltips(entry) -> dict[str, str]:
    """The fight header's Replay fight hover: where it opens (fight_moment);
    {} for a fight with no link. No player is named."""
    if not positions_known(entry):
        return {}
    ms, unit_key = fight_moment(entry)
    where = (f"at the first death, {_clock(ms)} into the fight" if unit_key is not None
             else "as the fight began")
    return {FIGHT_POSITIONS_HREF: (f"<b>{FIGHT_REPLAY_LABEL}</b><br>"
                                   f"<span style='font-size:85%'>Paused {where}</span>")}


def deaths_by_unit(entry) -> Dict[str, List[dict]]:
    """Unit id -> that player's deaths in the fight, in order."""
    grouped: Dict[str, List[dict]] = {}
    for recap in getattr(entry, "death_recaps", None) or []:
        grouped.setdefault(str(recap.get("unit_id", "")), []).append(recap)
    return grouped


def _player_for(entry, unit_id) -> Optional[dict]:
    for p in getattr(entry, "players", None) or []:
        if str(p.get("unit_id", "")) == str(unit_id):
            return p
    return None


def _clock(ms) -> str:
    return at_clock(ms)


def window_seconds(recap: dict) -> int:
    """The seconds the recap's window covered: what the recorder wrote on
    it, or the fixed five of a recap from before the setting (issue #95)."""
    return int(recap.get("window_ms") or LEGACY_WINDOW_MS) // 1000


def window_text(recap: dict) -> str:
    """'3 seconds', or '1 second' for the shortest window (issue #133)."""
    seconds = window_seconds(recap)
    return f"{seconds} second" if seconds == 1 else f"{seconds} seconds"


def _killed_by(recap: dict, names=NO_MASK) -> str:
    """'Slap (Sharpfang)', or just the ability when the log names no killer.
    The killer goes through the Hide names mask: an enemy passes, a player
    (a PvP log, friendly fire) is hidden."""
    ability = str(recap.get("ability", ""))
    killer = names.text(str(recap.get("killer") or ""))
    return f"{ability} ({killer})" if killer else ability


def death_chip_html(unit_id, deaths: List[dict], dark: bool,
                    label: str = "") -> str:
    """The death-recap button for a player who died: a filled chip with the
    skull, and ×N when they died more than once, that the fight view routes
    to the recap window. The hover text says what it is; a label is only
    added when a caller asks for one."""
    theme = _THEMES[bool(dark)]
    count = f" ×{len(deaths)}" if len(deaths) > 1 else ""
    text = html.escape(f"{SKULL}{' ' + label if label else ''}{count}")
    return (f'<a href="{html.escape(death_href(unit_id), quote=True)}" '
            f'style="text-decoration:none;font-weight:bold;'
            f'color:{theme["chip_fg"]};background-color:{theme["chip_bg"]}">'
            f'&nbsp;{text}&nbsp;</a>')


def death_tooltips(entry, names=None) -> Dict[str, str]:
    """Hover text per death-recap button: when and to what the player
    died; and the header's Deaths N's. *names* is the Hide names mask
    (gui.name_mask)."""
    names = names or NO_MASK
    e = html.escape
    tips = {}
    for unit_id, deaths in deaths_by_unit(entry).items():
        name = e(names.text(str(deaths[0].get("name", ""))))
        noun = "death" if len(deaths) == 1 else "deaths"
        lines = [f"<b>{name}: {len(deaths)} {noun}</b>"]
        lines.extend(f"{_clock(d.get('time_ms', 0))} &nbsp;{e(_killed_by(d, names))}"
                     for d in deaths)
        # How long they stayed down in the fight (pull_outcome, issue #169)
        dead = dead_hover_text(entry, unit_id)
        if dead:
            lines.append(e(dead))
        lines.append("<span style='font-size:85%'>Click for the death recap</span>")
        tips[death_href(unit_id)] = "<br>".join(lines)
    if int(getattr(entry, "deaths", 0) or 0):
        tips[FIGHT_DEATHS_HREF] = (f"<b>Deaths</b><br><span style='font-size:85%'>"
                                   f"{e(FIGHT_DEATHS_TIP)}</span>")
    return tips


# ----------------------------------------------------------- the kinds --

def _star_href(scope: str, side: str) -> str:
    """The link a side's label carries: the first star's ESO-Hub page."""
    stars = stars_for(scope, side)
    return stars[0]["url"] if stars else ""


def kind_tooltips() -> Dict[str, str]:
    """Hover text per star link in the kinds summaries, for every scope
    (damage dealt, damage taken, healing) and side: the Warfare stars that
    act on that side, each with the game's tooltip text, and where the
    link leads. Static: the windows set it once per render."""
    e = html.escape
    tips: Dict[str, str] = {}
    scope_words = {"dealt": "damage dealt", "taken": "damage taken", "heal": "healing"}
    for scope, scope_word in scope_words.items():
        sides = ["direct", "dot", "area", "single", "martial", "magical"]
        if scope == "heal":
            sides = ["direct", "dot", "landed", "overheal"]
        for side in sides:
            stars = stars_for(scope, side)
            if not stars:
                continue
            what = (HEAL_SIDE_WORDS.get(side, side) if scope == "heal"
                    else f"{SIDE_LABELS.get(side, side)} {scope_word}")
            lines = [f"<b>Warfare stars for {e(what)}</b>"]
            for star in stars:
                lines.append(f"<b>{e(star['name'])}</b>: {e(star['text'])}")
            lines.append(f"<span style='font-size:85%'>Click to open {e(stars[0]['name'])} "
                         f"on eso-hub.com · the log does not say which stars a player has</span>")
            tips[stars[0]["url"]] = "<br>".join(lines)
    return tips


def _side_html(scope: str, side: str, amount: int, pct: int, theme: dict, e,
               align: str) -> str:
    """A side's label with its amount and percentage, linked to its star."""
    label = e(SIDE_LABELS.get(side, side))
    href = _star_href(scope, side)
    if href:
        label = (f'<a href="{e(href, quote=True)}" style="text-decoration:none;'
                 f'color:{theme["text"]}">{label}</a>')
    figures = f"<span style='color:{theme['muted']}'>{amount:,} · {pct}%</span>"
    return f"{label} {figures}" if align == "left" else f"{figures} {label}"


def _bar_cells(left_pct: int, right_pct: int, theme: dict) -> str:
    """The two coloured cells of a bar, the percentage on a side wide enough."""
    def cell(pct, color, text_align):
        text = f"{pct}%" if pct >= MIN_BAR_TEXT_PCT else "&nbsp;"
        return (f"<td width='{pct}%' bgcolor='{color}' align='{text_align}' "
                f"style='color:{theme['bar_text']};font-size:85%'>{text}</td>")
    if left_pct + right_pct == 0:
        return (f"<td width='100%' bgcolor='{theme['bar_empty']}' "
                f"style='color:{theme['muted']};font-size:85%'>&nbsp;</td>")
    cells = []
    if left_pct:
        cells.append(cell(left_pct, theme["bar_left"], "left"))
    if right_pct:
        cells.append(cell(right_pct, theme["bar_right"], "right"))
    return "".join(cells)


def _bars_html(summary: dict, scope: str, theme: dict, e) -> str:
    """The three splits as rows: left label and figures, the bar, right
    label and figures."""
    parts = ["<table cellpadding='2' cellspacing='0' width='99%'>"]
    for key, (left, right) in zip(("time", "target", "school"), SPLITS):
        left_amount, right_amount = summary["sides"][key]
        left_pct, right_pct = summary["pcts"][key]
        bar = (f"<table cellpadding='1' cellspacing='0' width='100%'><tr>"
               f"{_bar_cells(left_pct, right_pct, theme)}</tr></table>")
        parts.append(
            "<tr>"
            f"<td width='26%' align='right' valign='middle'>"
            f"{_side_html(scope, left, left_amount, left_pct, theme, e, 'right')}</td>"
            f"<td width='48%' valign='middle'>{bar}</td>"
            f"<td width='26%' valign='middle'>"
            f"{_side_html(scope, right, right_amount, right_pct, theme, e, 'left')}</td>"
            "</tr>")
    parts.append("</table>")
    return "".join(parts)


def _heal_link(side: str, text: str, theme: dict, e) -> str:
    href = _star_href("heal", side)
    if not href:
        return e(text)
    return (f'<a href="{e(href, quote=True)}" style="text-decoration:none;'
            f'color:{theme["heal"]}">{e(text)}</a>')


def kinds_block_html(summary: dict, scope: str, theme: dict, e, base_pt: float,
                     lead: str = "", empty_text: str = NO_DAMAGE_IN_WINDOW) -> str:
    """One kinds summary: the total (with *lead*, a clause after it such as
    'in the last 5 seconds'), the three bars, the types, the amounts outside
    the two schools, what blocks let through, shields and avoided hits, the
    healing against the overheal, the overkill. A summary with no damage
    is *empty_text* and the healing figures alone."""
    muted = theme["muted"]
    small = f"font-size:{base_pt * 0.9:.2f}pt"
    total = summary["total"]
    parts = []
    heal_bits = []
    healed = summary["healed"]
    if healed or summary["overheal"] or summary["heal_absorbed"]:
        if healed:
            shares = []
            if summary["heal_direct"]:
                shares.append(_heal_link("direct", f"direct {summary['heal_direct']:,}", theme, e))
            if summary["heal_hot"]:
                shares.append(_heal_link("dot", f"{HOT_LABEL} {summary['heal_hot']:,}", theme, e))
            heal_bits.append(_heal_link("landed", f"healed {healed:,}", theme, e)
                             + (f" <span style='color:{muted}'>({' · '.join(shares)})</span>"
                                if len(shares) > 1 else ""))
        else:
            heal_bits.append(_heal_link("landed", "nothing healed", theme, e))
        if summary["overheal"]:
            heal_bits.append(_heal_link("overheal", f"{summary['overheal']:,} overheal", theme, e))
        if summary["heal_absorbed"]:
            heal_bits.append(f"<span style='color:{theme['shield']}'>"
                             f"{summary['heal_absorbed']:,} healing absorbed</span>")
    if total <= 0:
        parts.append(f"<p style='margin:2px 0;color:{muted}'>{e(empty_text)}"
                     + (f" {' · '.join(heal_bits)}" if heal_bits else "") + "</p>")
        return "".join(parts)

    head = f"<b>{total:,}</b> damage"
    if lead:
        head += f" {e(lead)}"
    if summary["overkill"]:
        head += f" <span style='color:{muted}'>· {summary['overkill']:,} overkill</span>"
    parts.append(f"<p style='margin:4px 0 2px 0'>{head}</p>")
    parts.append(_bars_html(summary, scope, theme, e))
    lines = []
    types = [f"{e(label)} {round(100.0 * amount / total)}%"
             for label, amount in summary["types"] if amount]
    if types:
        lines.append(" · ".join(types))
    outside = summary.get("outside") or {}
    if outside:
        lines.append("outside both: " + " · ".join(
            f"{e(label)} {amount:,}" for label, amount in outside.items()))
    mitigation = []
    if summary["blocked_through"]:
        mitigation.append(f"{summary['blocked_through']:,} got through while blocking")
    if summary["absorbed"]:
        mitigation.append(f"<span style='color:{theme['shield']}'>"
                          f"{summary['absorbed']:,} absorbed by shields</span>")
    if summary["avoided"]:
        noun = "hit" if summary["avoided"] == 1 else "hits"
        mitigation.append(f"{summary['avoided']} {noun} avoided")
    if mitigation:
        lines.append(" · ".join(mitigation))
    if heal_bits:
        lines.append(" · ".join(heal_bits))
    for line in lines:
        parts.append(f"<p style='margin:1px 0;color:{muted};{small}'>{line}</p>")
    return "".join(parts)


def _kind_words(row: dict) -> str:
    """'direct · area · fire' for an ability row of the fight block: the
    larger side of each split, and the types largest first."""
    words = []
    direct, dot, fall = row.get("direct", 0), row.get("dot", 0), row.get("fall", 0)
    if fall and fall >= max(direct, dot):
        words.append("fall")
    elif direct and dot:
        words.append(f"direct and {DOT_LABEL}" if min(direct, dot) * 4 >= max(direct, dot)
                     else ("direct" if direct > dot else DOT_LABEL))
    elif dot:
        words.append(DOT_LABEL)
    elif direct:
        words.append("direct")
    if not fall or fall < max(direct, dot):
        words.append("area" if row.get("area", 0) > row.get("single", 0) else "single target")
    types = sorted((row.get("types") or {}).items(), key=lambda kv: -kv[1])
    if words and words[0] == "fall":
        # The fall type label is the word already written
        types = [kv for kv in types if kv[0] != FALL_LABEL]
    if types:
        total = sum(amount for _label, amount in types) or 1
        words.append(", ".join(label for label, amount in types if amount * 10 >= total))
    return " · ".join(words)


def fight_block_html(player: Optional[dict], theme: dict, icons, e, names,
                     base_pt: float) -> str:
    """The whole fight's damage taken for *player* (their dict's 'taken'
    key), with the abilities that did most of it, which closes the window;
    the not-recorded line for an entry from before the kinds were kept."""
    muted = theme["muted"]
    link = ""
    unit_id = str(player.get("unit_id") or "") if isinstance(player, dict) else ""
    if unit_id:
        # fight_render imports this module, so its href helper is taken here
        from gui.fight_render import taken_href
        link = (f" <span style='font-size:{base_pt * 0.85:.2f}pt;font-weight:normal'>"
                f"<a href='{e(taken_href(unit_id), quote=True)}' style='text-decoration:none;"
                f"color:{muted}'>{TAKEN_WINDOW_LINK}</a></span>")
    title = f"<p style='margin:14px 0 2px 0'><b>{FIGHT_BLOCK_TITLE}</b>{link}</p>"
    taken = player.get("taken") if isinstance(player, dict) else None
    if not isinstance(taken, dict) or "total" not in taken:
        return title + f"<p style='margin:0;color:{muted}'>{NOT_RECORDED}</p>"
    summary = summary_of_taken(taken)
    lead = ""
    if taken.get("first_ms") is not None and taken.get("last_ms") is not None:
        span_s = (int(taken["last_ms"]) - int(taken["first_ms"])) / 1000.0
        if span_s >= 1:
            lead = f"over {_clock(span_s * 1000)} of hits, first to last"
    parts = [title, kinds_block_html(summary, "taken", theme, e, base_pt, lead, NO_DAMAGE_TAKEN)]
    rows = (taken.get("abilities") or [])[:TOP_ABILITIES]
    if rows and summary["total"]:
        head = (f"style='color:{muted};border-bottom-style:solid;"
                f"border-bottom-width:1px;border-bottom-color:{theme['rule']}'")
        parts.append(
            "<table cellpadding='3' cellspacing='0' width='99%'>"
            f"<tr><td width='{scaled_px(ICON_PX)}' {head}></td><td width='24%' {head}>Ability</td>"
            f"<td width='10%' align='right' {head}>Damage</td>"
            f"<td width='6%' align='right' {head}>%</td>"
            f"<td {head}>Kind</td><td width='18%' {head}>Source</td></tr>")
        for row in rows:
            icon = _icon_html(row, icons)
            pad = "" if icon else "padding-top:5px;padding-bottom:5px;"
            source = str(row.get("source") or "")
            damage = int(row.get("damage") or 0)
            cells = (
                (f" width='{scaled_px(ICON_PX)}'", icon),
                ("", e(str(row.get("name", "")))),
                (" align='right'", f"<span style='color:{theme['damage']}'>{damage:,}</span>"),
                (" align='right'", f"{round(100.0 * damage / summary['total'])}%"),
                ("", f"<span style='color:{muted}'>{e(_kind_words(row))}</span>"),
                ("", names.html(source, theme["text"], base_pt) if source else "–"),
            )
            parts.append("<tr>" + "".join(
                f"<td{attrs} valign='middle' style='{pad}'>{content}</td>"
                for attrs, content in cells) + "</tr>")
        parts.append("</table>")
        more = int(taken.get("ability_count") or 0) - len(rows)
        if more > 0:
            parts.append(f"<p style='margin:0;color:{muted};font-size:{base_pt * 0.85:.2f}pt'>"
                         f"and {more} more {'ability' if more == 1 else 'abilities'}</p>")
    return "".join(parts)


def _death_kinds_html(recap: dict, rows: List[dict], theme: dict, e, base_pt: float) -> str:
    """The summary of one death's window, or the not-recorded line."""
    muted = theme["muted"]
    if not rows_have_kinds(rows):
        return f"<p style='margin:0 0 4px 0;color:{muted}'>{NOT_RECORDED}</p>"
    summary = summary_of_rows(rows, recap.get("overheal"))
    return kinds_block_html(summary, "taken", theme, e, base_pt,
                            f"in the last {window_text(recap)}")


# ------------------------------------------------------------- the table --

def _offset_text(offset_ms) -> str:
    seconds = round(offset_ms / 1000, 1)
    if seconds >= 0:
        return "0.0s"
    return f"{seconds:.1f}s"


def _health_html(row: dict, theme: dict) -> str:
    maximum = row.get("max_health") or 0
    current = row.get("health") or 0
    if not maximum:
        return ""
    fraction = current / maximum
    good, hurt, low, critical = theme["health"]
    color = (good if fraction > 0.75 else hurt if fraction > 0.5
             else low if fraction > 0.25 else critical)
    return (f"<span style='color:{color}'>{current:,}</span> "
            f"<span style='color:{theme['muted']}'>{round(fraction * 100)}%</span>")


def _amount_html(row: dict, theme: dict) -> str:
    kind = row.get("kind")
    amount = row.get("amount") or 0
    if kind == "damage":
        return f"<span style='color:{theme['damage']}'>{amount:,}</span>"
    if kind == "heal":
        return f"<span style='color:{theme['heal']}'>+{amount:,}</span>"
    if kind == "avoided":
        return f"<span style='color:{theme['muted']}'>–</span>"
    # absorbed by a shield with no hit behind it / a heal eaten by a debuff
    return f"<span style='color:{theme['shield']}'>{amount:,}</span>"


def _result_html(row: dict, theme: dict, e) -> str:
    """'Blocked · fire · area · hit 8 players · 5,603 absorbed by Bone
    Shield · 1,224 overkill'."""
    kind = row.get("kind")
    result = str(row.get("result", ""))
    label = RESULT_LABELS.get(result, result)
    color = {"heal": theme["heal"], "avoided": theme["muted"],
             "absorbed": theme["shield"], "heal_absorbed": theme["shield"]}.get(kind)
    parts = [f"<span style='color:{color}'>{e(label)}</span>" if color else e(label)]
    if kind == "damage" and "damage_type" in row and result != "FALL_DAMAGE":
        parts.append(e(type_label(str(row.get("damage_type") or ""), result)))
        if row.get("area"):
            targets = int(row.get("targets_hit") or 0)
            parts.append("area" + (f" · hit {targets} players" if targets >= 2 else ""))
    absorbed = row.get("absorbed") or 0
    if absorbed:
        shields = ", ".join(str(s) for s in row.get("shields") or [])
        by = f" by {e(shields)}" if shields else ""
        parts.append(f"<span style='color:{theme['shield']}'>{absorbed:,} absorbed{by}</span>")
    if kind == "damage" and row.get("overflow"):
        parts.append(f"{row['overflow']:,} overkill")
    return " · ".join(parts)


def _icon_html(row: dict, icons, px: int = ICON_PX) -> str:
    """The ability's icon, *px* wide, or '' when it is not bundled."""
    stem = str(row.get("icon") or "")
    if icons is None or not icons.has(stem):
        return ""
    return (f'<img src="icon:{stem}" width="{scaled_px(px)}" height="{scaled_px(px)}" '
            f'alt="" style="vertical-align:middle">')


def _death_html(recap: dict, index: int, total: int, theme: dict, icons, e,
                names, base_pt: float, positions: str | None = None,
                events: str | None = None) -> str:
    """One death: its heading, Killed by, its table and the kinds of its
    window. *positions*: the link colour when the heading ends in the
    death's Positions link (issue #214), None for no link; *events*: the
    same for its Events link."""
    muted = theme["muted"]
    max_health = recap.get("max_health") or 0
    facts = [f"{_clock(recap.get('time_ms', 0))} into the fight"]
    if max_health:
        facts.append(f"{max_health:,} max health")
    if recap.get("cause") == HEALTH_CAUSE:
        # Counted from the player's health reaching 0 (issue #221): the
        # killer is the last hit they took, which a reader should know
        facts.append(NO_DEATH_LINE)
    # Where everyone stood as the player died, after the facts: the window
    # at that moment, the player selected (issue #214). In the link colour,
    # where the facts are muted, since a plain word gives no other sign of
    # being a link
    link = ""
    if positions is not None:
        href = positions_href(recap.get("unit_id", ""), recap.get("time_ms") or 0)
        link = (f" <span style='color:{muted}'>·</span> <a href=\"{e(href, quote=True)}\" "
                f"style=\"text-decoration:none;color:{positions}\">{DEATH_REPLAY_LABEL}</a>")
    # And what happened around the death, on the Events tab
    if events is not None:
        href = events_href(recap.get("time_ms") or 0, recap.get("unit_id", ""))
        link += (f" <span style='color:{muted}'>·</span> <a href=\"{e(href, quote=True)}\" "
                 f"style=\"text-decoration:none;color:{events}\">{EVENTS_LABEL}</a>")
    parts = [
        # The anchor inside the paragraph, so it adds no line of its own
        f"<p style='margin:14px 0 2px 0'><a name='{death_anchor(index)}'></a>"
        f"<b>Death {index} of {total}</b>"
        f" <span style='color:{muted}'>· {' · '.join(facts)}</span>{link}</p>",
        f"<p style='margin:0 0 4px 0'>{_killed_by_html(recap, theme, icons, e, names, base_pt)}</p>",
    ]
    rows = recap.get("events") or []
    cast_rows = recap.get("casts") or []
    no_events = (f"<p style='margin:0;color:{muted}'>No damage or healing was logged "
                 f"in the {window_text(recap)} before this death.</p>")
    if not rows and not cast_rows:
        parts.append(no_events)
        return "".join(parts)

    parts.append(_recap_table_open(theme))
    # The player's own casts among the hits, by time (issue #214); a cast
    # before a hit of the same millisecond, as the hit may be its answer
    timeline = sorted([(c.get("offset_ms", 0), 0, i, c) for i, c in enumerate(cast_rows)]
                      + [(r.get("offset_ms", 0), 1, i, r) for i, r in enumerate(rows)],
                      key=lambda item: item[:3])
    for _offset, is_event, _index, row in timeline:
        if not is_event:
            parts.append(_cast_row_html(row, theme, icons, e))
            continue
        parts.append(_event_row_html(row, theme, icons, e, names, base_pt))
    parts.append("</table>")
    # The window's summary, under the table it sums (issue #95)
    parts.append(_death_kinds_html(recap, rows, theme, e, base_pt) if rows else no_events)
    return "".join(parts)


def _killed_by_html(recap: dict, theme: dict, icons, e, names, base_pt: float) -> str:
    """'Killed by <ability> from <killer>', the ability's icon before it."""
    # The killer, normally an enemy; a player in a PvP log, hidden like
    # any other player's name
    killer = names.html(str(recap.get("killer") or ""), theme["text"], base_pt)
    icon = _icon_html(recap, icons)
    ability = e(str(recap.get("ability", "")))
    killed_by = f"{icon}&nbsp;{ability}" if icon else ability
    return (f"Killed by <b>{killed_by}</b>"
            + (f" <span style='color:{theme['muted']}'>from</span> {killer}" if killer else ""))


def _recap_table_open(theme: dict) -> str:
    """The start of a recap's table, with its column titles. The short recap
    under the Fight page (gui.summary_render, issue #453) has the same table
    and the same rows (_event_row_html)."""
    head = (f"style='color:{theme['muted']};border-bottom-style:solid;"
            f"border-bottom-width:1px;border-bottom-color:{theme['rule']}'")
    # Fixed column shares, so every death's table lines up with the others;
    # Result takes what is left. The icon has a column of its own: inline, it
    # would drag its row's text off the line the other cells sit on. Not
    # 100% wide: Qt rounds percentage columns up to a pixel past the pane,
    # which is enough to summon a horizontal scrollbar
    return (
        "<table cellpadding='3' cellspacing='0' width='99%'>"
        f"<tr><td width='7%' align='right' {head}>Time</td>"
        f"<td width='14%' align='right' {head}>Health</td>"
        f"<td colspan='2' {head}>Ability</td><td width='17%' {head}>Source</td>"
        f"<td width='8%' align='right' {head}>Amount</td>"
        f"<td {head}>Result</td></tr>")


def _event_row_html(row: dict, theme: dict, icons, e, names, base_pt: float) -> str:
    """One hit or heal of a recap's window as a row of its table."""
    # The blow (or blows) that left the player on zero health stands out
    final = row.get("kind") == "damage" and not row.get("health")
    tr = f"<tr bgcolor='{theme['final_bg']}'>" if final else "<tr>"
    bold = "font-weight:bold;" if final else ""
    # The source, a player's handle for a heal, through the Hide names
    # mask (gui.name_mask); an enemy's name passes as it is
    source = str(row.get("source") or "")
    return _table_row_html(tr, _icon_html(row, icons), (
        (f"color:{theme['muted']};", _offset_text(row.get("offset_ms", 0))),
        ("", _health_html(row, theme)),
        (bold, e(str(row.get("ability", "")))),
        (bold, names.html(source, theme["text"], base_pt, bool(final)) if source else "–"),
        (bold, _amount_html(row, theme)),
        ("", _result_html(row, theme, e)),
    ))


def _cast_row_html(cast: dict, theme: dict, icons, e) -> str:
    """One of the dying player's own casts in the recap table (issue #214):
    its time, icon and ability, and 'Cast' with the kind of an extra in
    the Result column; no health, source or amount, which belong to what
    the player was dealt."""
    muted = theme["muted"]
    extra = CAST_KIND_LABELS.get(str(cast.get("extra") or ""))
    result = CAST_LABEL + (f" · {extra}" if extra else "")
    return _table_row_html("<tr>", _icon_html(cast, icons), (
        (f"color:{muted};", _offset_text(cast.get("offset_ms", 0))),
        ("", ""),
        ("", e(str(cast.get("ability", "")))),
        (f"color:{muted};", "–"),
        ("", ""),
        (f"color:{muted};", e(result)),
    ))


def _table_row_html(tr: str, icon: str, cells: tuple) -> str:
    """One row of the recap table, opened by *tr*: *cells* are (style,
    content) for Time, Health, Ability, Source, Amount and Result, and
    *icon* fills the icon column between Health and Ability. A row with no
    icon is padded out to the height of one with."""
    pad = "" if icon else "padding-top:5px;padding-bottom:5px;"
    time_cell, health, ability, source, amount, result = cells
    columns = ((" align='right'", time_cell), (" align='right'", health),
               (f" width='{scaled_px(ICON_PX)}'", ("", icon)), (" width='20%'", ability),
               ("", source), (" align='right'", amount), ("", result))
    return tr + "".join(f"<td{attrs} valign='middle' style='{pad}{style}'>{content}</td>"
                        for attrs, (style, content) in columns) + "</tr>"


def _fight_link_html(unit_id, theme: dict, e, base_pt: float) -> str:
    """The line that takes the place of the fight block on a page beside
    the player's damage taken (issue #196): a link to it."""
    # fight_render imports this module, so its href helper is taken here
    from gui.fight_render import taken_href
    return (f"<p style='margin:14px 0 2px 0;color:{theme['muted']}'>{FIGHT_LINK_LEAD} "
            f"<a href='{e(taken_href(unit_id), quote=True)}' style='text-decoration:none;"
            f"color:{theme['muted']}'><b>{FIGHT_LINK_TEXT}</b></a></p>")


def render_death_recap_html(entry, unit_id, dark: bool = False, icons=None,
                            base_pt: float = 9.0, names=None,
                            text_color: str | None = None, header: bool = True,
                            fight_block: bool = True) -> str:
    """One player's deaths in a fight as HTML for the recap window: each
    death, then the whole fight's damage taken.

    icons: object with has(stem) -> bool (the fight view's IconCache); None
    leaves the abilities as names. base_pt: the pane's font size, which the
    title is scaled from (Qt rich text ignores percentage sizes). names:
    the Hide names mask (gui.name_mask) for the title and the heal sources;
    text_color: the pane's own text colour, which a hidden name is drawn in.
    The hover text for the star links is kind_tooltips().

    For a page under a header of its own (issue #196): header=False leaves
    out the player's name and the fight; fight_block=False puts a line
    linking to the player's damage taken where the whole fight's block was,
    or nothing for a player the fight's table does not list.
    Each death's recap begins with an <a name>, death_anchor(n), and its
    heading ends in a Positions link for a fight whose lines can be read
    again (positions_known, issue #214); its hover text is
    death_positions_tooltips(). After it, an Events link for a fight whose
    events were recorded (events_known), to the Events tab around the
    death; its hover text is death_events_tooltips().
    """
    theme = dict(_THEMES[bool(dark)])
    if text_color:
        theme["text"] = text_color
    names = names or NO_MASK
    e = html.escape
    positions = events = None
    if positions_known(entry) or events_known(entry):
        # fight_render imports this module, so its link colour is taken here
        from gui.fight_render import link_color
        positions = link_color(dark) if positions_known(entry) else None
        events = link_color(dark) if events_known(entry) else None
    deaths = deaths_by_unit(entry).get(str(unit_id), [])
    muted = theme["muted"]
    where = " · ".join(e(str(part)) for part in (
        getattr(entry, "boss_name", ""), getattr(entry, "zone_name", ""),
        getattr(entry, "timestamp", "")) if part)
    name = (names.html(str(deaths[0].get("name", "")), theme["text"], base_pt * 1.3, bold=True)
            if deaths else "")
    parts = [
        f"<p style='margin:0'>"
        f"<span style='font-size:{base_pt * 1.3:.2f}pt;font-weight:bold'>{name}</span>"
        f"&nbsp;&nbsp; <span style='color:{muted}'>{where}</span></p>",
    ] if header else []
    if not deaths:
        parts.append(f"<p style='color:{muted}'>No deaths recorded for this player.</p>")
        return "".join(parts)
    # The player's own casts are named once any recap carries them: a fight
    # recorded before them has none (issue #214)
    what = ("Damage, healing and the player's own casts"
            if any("casts" in recap for recap in deaths) else "Damage and healing")
    parts.append(f"<p style='margin:{'8px' if header else '0'} 0 2px 0;color:{muted}'>{what} "
                 f"in the {window_text(deaths[0])} before each death, oldest "
                 f"first. Health is the value after each event.</p>")
    for index, recap in enumerate(deaths, 1):
        parts.append(_death_html(recap, index, len(deaths), theme, icons, e, names, base_pt,
                                 positions, events))
    # The whole fight closes the window: the deaths are what it is opened
    # for (issue #95)
    if fight_block:
        parts.append(fight_block_html(_player_for(entry, unit_id), theme, icons, e, names, base_pt))
    elif _player_for(entry, unit_id) is not None:
        # A player the table does not list has no damage taken to link to
        parts.append(_fight_link_html(unit_id, theme, e, base_pt))
    return "".join(parts)
