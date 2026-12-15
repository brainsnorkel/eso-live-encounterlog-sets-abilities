"""
Design: The summary under a solo or duo fight (issue #453). With one or two
players the Fight page ends after a row or two and the rest of the pane was
empty, while the questions a small fight leaves are on other pages: what
killed me, or, when nothing did, what did my damage, what hit me and what
kept me up? So under the page's last line a fight with one or two players
answers them for one player:

- A player who died: what killed them and the last hits before it, the
  death recap cut short.
- Anyone else: three lists side by side over the whole fight, the damage
  done, the damage taken and the healing and shields done, the largest
  abilities of each.

Which fights. Any with one or two player rows, wherever it was: a list of
zones would need upkeep, and an overland boss leaves the same empty space
(the maintainer's decision, 2026-12-15). A companion is no player here, and
its own row has its damage. The summary goes with Detail view, so there is
no setting for it, and a page with three or more players is not touched.

Over 186 of the maintainer's split logs (2026-12-15), 2,814 solo and duo
fights in the Infinite Archive, solo arenas and solo dungeons, 465 of them
with a boss:

- 6% of the solo boss fights in the Archive had a death, 11% of the duo's,
  25% in solo arenas and 44% in solo dungeons, so the lists are the usual
  case and not the recap.
- The five largest abilities carried 75 to 79% of a player's damage done
  (55% in solo dungeons) and nearly all of their damage taken (88%), so a
  list is five lines at most and the rest one line with its share.
- Shields absorbed between a third and nine tenths as much as was healed,
  so they are in one list with the heals, each marked, and the heading
  keeps the two amounts apart, as the Healing tab does. A line's share is
  of both together: what this player did to keep anyone up.

The figures are the ones the full pages show, so the lists agree with
them: Damage done's total over all targets, Damage taken's by ability with
who used it, Healing done's, and the Healing tab's absorbed for the player.
Healing and shields are by who cast them. The entry keeps which shield
absorbed a hit by its caster and not by who was hit, so a 'received' list
would need the engine; for a solo player it is nearly the same list.

One player at a time (the maintainer's decision): a duo's lists under each
other fitted none of 101 fights at the window's default size. The names
are links above the summary. It starts on the one who died, when one did,
else on the logging player, and keeps the player chosen from fight to
fight until the group is another (picked_player).

The length. The summary is there to use empty space, not to make a page
scroll that did not. So it comes in several lengths, the fullest first
(summary_pages), and the pane shows the first that fits
(FightView.set_html_to_fit): five to three lines a list, then three to one
without who hit the player, and last the totals alone on one line; after a
death eight to two lines of the recap, with the lists under it when there
is room, and last its heading alone. The shortest is shown when none fits.

Over 267 solo and duo fights of four real logs, in the real window, no page
got a scroll bar from it at 100% text in windows of 1080x720 (the default),
1357x907, 900x720 and 1080x650, nor at 110% in the default one. At 125%
there 95 duo pages did, by 5 to 53 pixels: the two rows leave less than the
names and the totals need. At 150% 6 did, and 1 at 1357x907. They are kept
there: a summary that went away with a larger text would look like a fault
(the maintainer's decision, 2026-12-15).

With larger text a third of the pane's width left names one word a line, so
under SIDE_BY_SIDE_CHARS the lists are under each other.

The short recap. Its last lines alone were not enough: in one real death
seven of the last eight were heals, most of them of 200 health, and two
hits before them were cut. So heals in a row with no hit between them are
one line with their sum and the health after the last; a hit is always a
line of its own. The lines left out are counted, the heading links to the
whole recap, and the line under the table sums the whole window, never the
lines shown. The player's own casts are on the whole recap alone.

The page's links are of a kind of their own (SUMMARY_HREF) and in the link
colour: the rows above lead to some of the same pages, and the hover cue
underlines the first link of an address on the page
(FightView._show_hover_cue), which would have been the row's.

Copy fight does not include the summary: it fills a space on the screen,
and a pasted fight has the rows and the first death already.
"""

import html
from collections.abc import Iterator

from damage_kinds import rows_have_kinds, summary_of_rows
from death_recap import HEALTH_CAUSE
from gui.death_render import (
    _THEMES,
    NO_DAMAGE_IN_WINDOW,
    NO_DEATH_LINE,
    _clock,
    _event_row_html,
    _health_html,
    _icon_html,
    _killed_by_html,
    _offset_text,
    _recap_table_open,
    _table_row_html,
    deaths_by_unit,
    window_text,
)
from gui.fight_render import _join, _theme, share_text
from gui.group_healing_render import COMPANION_MARK, PET_MARK, merged_rows
from gui.name_mask import NO_MASK
from gui.taken_render import merged_abilities

MOST_PLAYERS = 2
# + what to open, '/' and the player's unit id (see the module notes)
SUMMARY_HREF = "esolog:summary/"
PLAYER, DAMAGE, TAKEN, HEALING, DEATHS = "player", "damage", "taken", "healing", "deaths"
TARGETS = (PLAYER, DAMAGE, TAKEN, HEALING, DEATHS)
# (lines of the recap, lines of each list, whether Damage taken names who hit
# them), the fullest first. A name often wraps its line to two. No lines at
# all is the totals on one line, or after a death the recap's heading
LENGTHS = ((0, 5, True), (0, 4, True), (0, 3, True), (0, 3, False), (0, 2, False), (0, 1, False),
           (0, 0, False))
DEATH_LENGTHS = ((8, 5, True), (8, 3, True), (8, 0, False), (6, 0, False), (4, 0, False),
                 (3, 0, False), (2, 0, False), (0, 0, False))
# The pane's width, in average characters of its text, from which the lists
# are side by side: 116 at the default size and 87 there with text at 150%,
# where a third of it left an ability's name one word a line
SIDE_BY_SIDE_CHARS = 90
ICON_PX = 16  # a list's icon: as tall as the text, so the lines are no taller for it

DONE_TITLE = "Damage done"
TAKEN_TITLE = "Damage taken"
HEALING_TITLE = "Healing done"
WHOLE_RECAP = "Whole recap"
NOT_RECORDED = "Not recorded for this fight"
NO_DONE = "No damage done"
NO_TAKEN = "No damage reached them"
NO_HEALING = "No healing or shields"
NO_NAME = "unnamed source"  # unit 0, which the log leaves unnamed
SHIELD_MARK = "shield"
DIED_MARK = "died"
SHOWN_MARK = "shown"


def summary_href(target: str, unit_id) -> str:
    return f"{SUMMARY_HREF}{target}/{unit_id}"


def summary_from_href(href: str) -> tuple[str, str] | None:
    """(what to open, the player's unit id) when *href* is one of the
    summary's links, else None."""
    if not href or not href.startswith(SUMMARY_HREF):
        return None
    target, _slash, unit_id = href[len(SUMMARY_HREF):].partition("/")
    return (target, unit_id) if target in TARGETS and unit_id else None


# --------------------------------------------------------------- the player --

def _name(p) -> str:
    return _join(p.get("name", ""))


def summary_players(entry) -> list[dict]:
    """The fight's one or two player rows; [] for a fight that gets no
    summary."""
    players = [p for p in getattr(entry, "players", None) or [] if not p.get("companion")]
    return ([p for p in players if p.get("unit_id")] if len(players) <= MOST_PLAYERS else [])


def choice_of(entry, unit_id) -> tuple | None:
    """The player *unit_id* of *entry* as a choice to keep for the next
    fights (picked_player): the group's names, the player's, and the unit
    id, which tells two players the log names 'anon' apart."""
    players = summary_players(entry)
    p = next((p for p in players if str(p.get("unit_id")) == str(unit_id)), None)
    return (frozenset(map(_name, players)), _name(p), str(unit_id)) if p is not None else None


def picked_player(entry, choice: tuple | None = None) -> dict | None:
    """The player the summary is about: the one the reader chose while the
    group is the same (*choice*, from choice_of), else the one who died
    when one did, else the logging player, else the first row. None for a
    fight without a summary. A player who left and came back has another
    unit id, so a choice is found by name when no row has both."""
    players = summary_players(entry)
    if not players:
        return None
    if choice is not None and choice[0] == set(map(_name, players)):
        named = [p for p in players if _name(p) == choice[1]]
        return next((p for p in named if str(p.get("unit_id")) == choice[2]), named[0])
    deaths = deaths_by_unit(entry)
    died = [p for p in players if str(p.get("unit_id")) in deaths]
    if len(died) == 1:
        return died[0]
    return next((p for p in players if p.get("is_local")), players[0])


# ---------------------------------------------------------------- the lists --

def _row(name, icon, amount, note="") -> dict:
    return {"name": str(name or ""), "icon": icon, "amount": int(amount or 0), "note": note}


def _ranked(rows) -> list[dict]:
    return sorted((row for row in rows if row["amount"] > 0),
                  key=lambda row: (-row["amount"], row["name"], row["note"]))


def done_rows(p) -> list[dict] | None:
    """The player's damage by ability, one row per name, a pet's apart;
    None when the fight kept no record."""
    damage = p.get("damage")
    if not isinstance(damage, dict) or not damage:
        return None
    merged: dict[tuple, dict] = {}
    for row in damage.get("abilities") or []:  # largest first: the icon is the largest part's
        name, pet = str(row.get("name") or row.get("id") or ""), bool(row.get("pet"))
        kept = merged.setdefault((name, pet), _row(name, row.get("icon"), 0, PET_MARK if pet else ""))
        kept["amount"] += int(row.get("damage") or 0)
    return _ranked(merged.values())


def taken_rows(p) -> list[dict] | None:
    """The damage that reached the player by ability, one row per name,
    'who' the units that used it, the one that did most first, '' for the
    one the log does not name; None when the fight kept no record."""
    taken = p.get("taken")
    if not isinstance(taken, dict) or not isinstance(taken.get("sources"), list):
        return None
    merged: dict[str, dict] = {}
    for source in taken["sources"]:
        for row in source.get("abilities") or []:
            amount = int(row.get("damage") or 0)
            name = str(row.get("name") or row.get("id") or "")
            kept = merged.setdefault(name, {**_row(name, row.get("icon"), 0), "by": {}})
            kept["amount"] += amount
            unit = str(source.get("name") or "")
            if amount > 0:
                kept["by"][unit] = kept["by"].get(unit, 0) + amount
    rows = _ranked(merged.values())
    for row in rows:
        by = row.pop("by")
        row["who"] = sorted(by, key=lambda unit: (-by[unit], unit))
    return rows


def _via_mark(row) -> str:
    via = row.get("via")
    return PET_MARK if via == "pet" else COMPANION_MARK if via else ""


def healing_rows(entry, p) -> tuple[list[dict], int, int] | None:
    """(the rows, healed, absorbed): the player's heals that
    landed and what their shields absorbed, by ability, on anyone; None
    when the fight kept no record."""
    done, healing = p.get("healing_done"), getattr(entry, "healing", None)
    if not isinstance(done, dict) or not isinstance(healing, dict):
        return None
    unit_id = str(p.get("unit_id", ""))
    rows = [_row(row["name"], row["icon"], row["landed"], _via_mark(row))
            for row in merged_abilities(done.get("abilities"))]
    absorbed = 0
    for row in merged_rows(healing.get("shields"), ("absorbed", "hits")):
        own = row["by"].get(unit_id, 0)
        absorbed += own
        rows.append(_row(row["name"], row["icon"], own,
                         " ".join(filter(None, (SHIELD_MARK, _via_mark(row))))))
    return _ranked(rows), int(done.get("landed") or 0), absorbed


def _share(part: int, whole: int) -> str:
    """Escaped: under one percent it is '<1%', which Qt would read as the
    start of a tag."""
    return html.escape(share_text(100.0 * part / whole)) if whole > 0 else ""


def _link(target: str, unit_id, text: str, theme: dict) -> str:
    """A link of the summary's; *text* is markup already."""
    return (f"<a href='{html.escape(summary_href(target, unit_id), quote=True)}' "
            f"style='text-decoration:none;color:{theme['link']}'>{text}</a>")


def _list_html(title: str, figures: str, rows, none: str, color: str, lines: int, theme, icons,
               names, base_pt: float) -> str:
    """One list: its heading (*title*, markup, with *figures* under it),
    the *lines* largest of *rows* and a line for the rest. *none* says what
    an empty list means; None for *rows* is a fight with no record."""
    e, muted = html.escape, theme["muted"]
    parts = [f"<p style='margin:0 0 2px 0'><b>{title}</b>"
             + (f" <span style='color:{muted}'>{e(figures)}</span>" if figures else "") + "</p>"]
    if not rows:
        parts.append(f"<p style='margin:0;color:{muted}'>{NOT_RECORDED if rows is None else none}</p>")
        return "".join(parts)
    total = sum(row["amount"] for row in rows)
    # One row over is shown: the line that would count it is as tall
    shown = rows if len(rows) == lines + 1 else rows[:lines]
    parts.append("<table cellpadding='1' cellspacing='0' width='100%'>")
    for row in shown:
        note = f" <span style='color:{muted}'>{e(row['note'])}</span>" if row["note"] else ""
        who = row.get("who") or []
        if any(who):  # nothing to say when the log names no one
            more = f" +{len(who) - 1}" if len(who) > 1 else ""
            by = names.html(who[0], muted, base_pt) if who[0] else NO_NAME
            note = f" <span style='color:{muted}'>{by}{more}</span>"
        icon = _icon_html(row, icons, ICON_PX)
        parts.append(
            f"<tr><td valign='middle'>{icon}{'&nbsp;' if icon else ''}{e(row['name'])}{note}</td>"
            f"<td align='right' valign='middle' style='color:{color};white-space:nowrap'>"
            f"&nbsp;{row['amount']:,}</td>"
            f"<td align='right' valign='middle' style='white-space:nowrap'>"
            f"&nbsp;{_share(row['amount'], total)}</td></tr>")
    parts.append("</table>")
    rest = rows[len(shown):]
    if rest:
        parts.append(f"<p style='margin:0;color:{muted}'>and {len(rest)} more, "
                     f"{_share(sum(row['amount'] for row in rest), total)}</p>")
    return "".join(parts)


def _lists_html(entry, p, lines: int, who: bool, theme, icons, names, base_pt: float,
                stacked: bool) -> str:
    """The three lists side by side, or under each other (*stacked*), or for
    no *lines* their headings on one line. who: Damage taken's rows name the
    unit that did most of each."""
    unit_id = p.get("unit_id")
    healing, figures = healing_rows(entry, p), ""
    if healing is not None:
        _rows, healed, absorbed = healing
        figures = " · ".join(filter(None, (
            f"{healed:,}" if healed else "", f"shields {absorbed:,}" if absorbed else "")))

    def total(rows):
        return f"{sum(row['amount'] for row in rows):,}" if rows else ""

    done, taken = done_rows(p), taken_rows(p)
    if taken and not who:
        taken = [{**row, "who": []} for row in taken]
    absorbed = int((p.get("taken") or {}).get("absorbed") or 0)
    none_taken = f"{NO_TAKEN} · shields absorbed {absorbed:,}" if absorbed else NO_TAKEN
    each = ((DAMAGE, DONE_TITLE, total(done), done, NO_DONE, theme["text"]),
            (TAKEN, TAKEN_TITLE, total(taken), taken, none_taken, theme["damage"]),
            (HEALING, HEALING_TITLE, figures, None if healing is None else healing[0], NO_HEALING,
             theme["heal"]))
    if not lines:
        muted = theme["muted"]
        return (f"<p style='margin:6px 0 0 0;color:{muted}'>" + " · ".join(
            f"{_link(target, unit_id, title, theme)} "
            f"{heading or ('not recorded' if rows is None else '0')}"
            for target, title, heading, rows, _none, _color in each) + "</p>")
    lists = [
        _list_html(_link(target, unit_id, title, theme), heading, rows, none, color, lines,
                   theme, icons, names, base_pt)
        for target, title, heading, rows, none, color in each]
    if stacked:
        return ("<table cellpadding='0' cellspacing='0' width='99%' style='margin-top:6px'>"
                + "".join(f"<tr><td style='padding-bottom:6px'>{part}</td></tr>" for part in lists)
                + "</table>")
    # Not 100% wide: Qt rounds percentage columns up to a pixel past the
    # pane, which shows a horizontal scroll bar
    return ("<table cellpadding='0' cellspacing='0' width='99%' style='margin-top:6px'><tr>"
            + "<td width='3%'></td>".join(f"<td width='31%' valign='top'>{part}</td>" for part in lists)
            + "</tr></table>")


# ----------------------------------------------------------- the short recap --

def short_rows(events) -> list[dict]:
    """A recap's rows with every run of two or more heals as one: kind
    'heals', its count, its sum, the abilities in order of their sums, and
    the time and health of its last."""
    out: list[dict] = []
    run: list[dict] = []

    def close():
        if len(run) == 1:
            out.append(run[0])
        elif run:
            by: dict[str, int] = {}
            for row in run:
                name = str(row.get("ability") or "")
                by[name] = by.get(name, 0) + int(row.get("amount") or 0)
            last = run[-1]
            out.append({"kind": "heals", "count": len(run), "amount": sum(by.values()),
                        "abilities": sorted(by, key=lambda name: (-by[name], name)),
                        "offset_ms": last.get("offset_ms", 0), "health": last.get("health"),
                        "max_health": last.get("max_health")})
        run.clear()

    for row in events or []:
        if row.get("kind") == "heal":
            run.append(row)
        else:
            close()
            out.append(row)
    close()
    return out


def _heals_row_html(row: dict, theme: dict, e) -> str:
    """A run of heals as one row of the recap's table."""
    muted, heal = theme["muted"], theme["heal"]
    others = len(row["abilities"]) - 1
    return _table_row_html("<tr>", "", (
        (f"color:{muted};", _offset_text(row["offset_ms"])),
        ("", _health_html(row, theme)),
        ("", e(row["abilities"][0])
         + (f" <span style='color:{muted}'>+{others}</span>" if others else "")),
        (f"color:{muted};", "–"),
        ("", f"<span style='color:{heal}'>+{row['amount']:,}</span>"),
        ("", f"<span style='color:{heal}'>{row['count']} heals</span>"),
    ))


def _window_parts(recap: dict, theme: dict) -> list[str]:
    """The whole window summed, the figures the whole recap gives under its
    table; [] for a recap saved without the kinds."""
    rows = recap.get("events") or []
    if not rows_have_kinds(rows):
        return []
    summary = summary_of_rows(rows, recap.get("overheal"))
    if summary["total"] > 0:
        parts = [f"{summary['total']:,} damage in the last {window_text(recap)}"]
        if summary["overkill"]:
            parts.append(f"{summary['overkill']:,} overkill")
    else:
        parts = [NO_DAMAGE_IN_WINDOW.rstrip(".")]
    if summary["absorbed"]:
        parts.append(f"<span style='color:{theme['shield']}'>{summary['absorbed']:,} "
                     f"absorbed by shields</span>")
    parts.append(f"<span style='color:{theme['heal']}'>{summary['healed']:,} healed</span>"
                 if summary["healed"] else "nothing healed")
    return parts


def _recap_html(p, deaths: list[dict], lines: int, theme, icons, names, base_pt: float) -> str:
    """The player's first death, its last *lines* lines."""
    e, muted = html.escape, theme["muted"]
    recap, several = deaths[0], len(deaths) > 1
    link = _link(DEATHS, p.get("unit_id"), f"All {len(deaths)} deaths" if several else WHOLE_RECAP,
                 theme)
    heading = f"Death 1 of {len(deaths)}" if several else "Death"
    opening = (f"<p style='margin:6px 0 4px 0'><b>{heading}</b> "
               f"<span style='color:{muted}'>{_clock(recap.get('time_ms', 0))} into the fight ·</span> "
               f"{_killed_by_html(recap, theme, icons, e, names, base_pt)} "
               f"<span style='color:{muted}'>·</span> {link}</p>")
    parts = [opening]
    if not lines:
        return opening
    rows = short_rows(recap.get("events"))
    if not rows:
        parts.append(f"<p style='margin:0;color:{muted}'>No damage or healing was logged in the "
                     f"{window_text(recap)} before this death.</p>")
        return "".join(parts)
    parts.append(_recap_table_open(theme))
    for row in rows[-lines:]:
        parts.append(_heals_row_html(row, theme, e) if row.get("kind") == "heals"
                     else _event_row_html(row, theme, icons, e, names, base_pt))
    parts.append("</table>")
    under = _window_parts(recap, theme)
    if recap.get("cause") == HEALTH_CAUSE:
        under.insert(0, NO_DEATH_LINE)
    earlier = sum(row.get("count", 1) for row in rows[:-lines])
    if earlier:
        under.append(f"{earlier} earlier {'hit or heal' if earlier == 1 else 'hits and heals'} "
                     f"not shown")
    if under:
        parts.append(f"<p style='margin:2px 0 0 0;color:{muted}'>{' · '.join(under)}</p>")
    return "".join(parts)


# ----------------------------------------------------------------- the page --

def _names_html(entry, picked: dict, deaths, theme, names, base_pt: float) -> str:
    """A duo's two names, each a link to its summary, the one shown in
    bold and marked so in words too, for a screen reader; '' for a solo
    fight."""
    players = summary_players(entry)
    if len(players) < 2:
        return ""
    parts = []
    for p in players:
        shown = p is picked
        color = theme["text"] if shown else theme["link"]
        name = names.html(_name(p), color, base_pt, bold=shown)
        unit_id = str(p.get("unit_id", ""))
        # Both are links, so that Tab's focus stays on the one just chosen
        href = html.escape(summary_href(PLAYER, unit_id), quote=True)
        link = (f"<a href='{href}' style='text-decoration:none;color:{color}'>"
                f"{f'<b>{name}</b>' if shown else name}</a>")
        marks = ", ".join(filter(None, (DIED_MARK if unit_id in deaths else "",
                                        SHOWN_MARK if shown else "")))
        parts.append(link + (f" <span style='color:{theme['muted']}'>{marks}</span>" if marks else ""))
    between = f" <span style='color:{theme['muted']}'>·</span> "
    return f"<p style='margin:8px 0 0 0'>{between.join(parts)}</p>"


def summary_pages(entry, choice: tuple | None = None, dark: bool = False, icons=None,
                  base_pt: float = 9.0, names=None, text_color: str | None = None,
                  stacked: bool = False) -> Iterator[str]:
    """The summary as HTML to follow the Fight page's, in its lengths, the
    fullest first; nothing for a fight that gets none.

    choice: the player the reader chose (choice_of). stacked: the lists
    under each other, for a pane under SIDE_BY_SIDE_CHARS wide. icons, base_pt, names
    and text_color are render_html's (gui.fight_render)."""
    p = picked_player(entry, choice)
    if p is None:
        return
    theme = dict(_THEMES[bool(dark)])
    if text_color:
        theme["text"] = text_color
    theme["link"] = _theme(dark)["link"]
    names = names or NO_MASK
    by_unit = deaths_by_unit(entry)
    deaths = by_unit.get(str(p.get("unit_id", "")))
    head = _names_html(entry, p, by_unit, theme, names, base_pt)
    for recap_lines, list_lines, who in DEATH_LENGTHS if deaths else LENGTHS:
        yield (head
               + (_recap_html(p, deaths, recap_lines, theme, icons, names, base_pt) if deaths else "")
               + (_lists_html(entry, p, list_lines, who, theme, icons, names, base_pt, stacked)
                  if list_lines or not deaths else ""))


def summary_tooltips(entry, names=None) -> dict[str, str]:
    """Hover text for the summary's links."""
    names = names or NO_MASK
    tips = {}
    for p in summary_players(entry):
        unit_id = p.get("unit_id")
        tips[summary_href(PLAYER, unit_id)] = (
            f"Show the summary for {html.escape(names.text(_name(p)))}")
        tips[summary_href(DAMAGE, unit_id)] = "Every ability and target: the Damage done tab"
        tips[summary_href(TAKEN, unit_id)] = "Every ability, by who used it: the Damage taken tab"
        tips[summary_href(HEALING, unit_id)] = (
            "Every heal and who got it: the Healing done tab. The shields are on this window's "
            "own Healing tab")
        tips[summary_href(DEATHS, unit_id)] = "Every hit, heal and cast before it: the Deaths tab"
    return tips
