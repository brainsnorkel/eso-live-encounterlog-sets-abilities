"""
The fight's Healing tab: the group's healing, overheal and damage shields
on one page, with who gave them, from the entry's 'healing'
(healing_sources.summary).

Design: The fight's Healing tab. The fight pane ranks the group by damage
and gives a healer one token; a player's Healing done tab says what that
player's heals did. This page is the group's side of both: who healed, how
much of it overflowed, what the shields absorbed and whose they were.

- The headline is everything that landed on the fight's players, with its
  rate over the fight time and the share of all healing that overflowed,
  then what damage shields absorbed, with how that compares to the
  healing. Over 101 of the maintainer's split logs (2026-12-05) shields
  absorbed 316M on players against 601M of healing that landed, so a page
  of healing alone leaves out a third of what kept the group up.
- The table ranks every player and companion that healed or shielded
  anyone, by healing done a second of the fight: their heals on other
  players and on themselves together, the figure Combat Metrics calls
  healing out and the maintainer chose for the fight pane's token (issue
  #275), over the fight time, pull to end. The share is of the players'
  healing done; the part that went to other players has a column of its
  own, since that is what tells a healer from a tank keeping themselves
  up. The role's icon stands before the name (gui.role_icons, #556), in a
  column of its own as on the fight pane. Overheal is a share of the row's
  heals, never an amount: nine tenths of all healing in a trial overflows,
  and the amounts would bury the rest.
- Shields are never added to the healing. A shield's absorb is credited to
  whoever cast the shield (healing_sources says how the log gives that),
  in a column of its own with the part absorbed for other players beside
  it: just under half of all absorbing is a player's own ward on
  themselves.
- A companion is a row of its own, as on the fight pane, with no share
  (the group's figure is the players'); under Settings' accrue to owner
  its heals are its owner's and it has no row here.
- What came from a unit with no row of the fight's (the unit the log
  leaves unnamed, a player whose build never reached the log, a shield no
  effect line named the caster of) is one line, Other sources, so the
  table's last line, the group's, is the headline's figures.
- Under the table, the healing and the shields by ability, one row per
  name as on Healing done (taken_render.merged_abilities says why), each
  with who cast it: the largest givers by name with their share of the
  row, the rest counted. A pet's abilities are marked.
- An ability with under one percent of its table's amount is not a row:
  those are named on one line under the table, each with its amount. A
  trial's fight has some forty healing abilities, half of them a damage
  dealer's own small heals (Lokkestiiz, veteran Sunspire, 2026-12-04: 37
  names, 14 of them under one percent and 5.5% of the healing together),
  and as rows they put the shields a screen further down. Fewer than
  FOLD_LEAST of them stay rows: a line for one or two saves nothing.
- A name opens that player's Healing done tab in the player window, on
  the fight the page was drawn for.

Names go through the Hide names mask (gui.name_mask).
"""

import html

from anon_names import is_anon
from gui import player_icons, role_icons
from gui.death_render import _THEMES, ICON_PX, _icon_html
from gui.fight_render import (
    _fmt_dps,
    _fmt_duration,
    _join,
    _theme,
    healing_done_href,
    share_text,
)
from gui.name_mask import NO_MASK
from gui.taken_render import (
    DASH,
    _heal_kind_words,
    _n,
    _pct,
    _rate,
    _section_title,
)
from gui.text_size import scaled_px

NOT_RECORDED = "Healing by source was not recorded for this fight."
NOTHING = "Nobody was healed or shielded in this fight."
PLAYERS_TITLE = "Healing and shields by player"
ABILITIES_TITLE = "Healing by ability"
SHIELDS_TITLE = "Shields by ability"
OTHER_SOURCES = "Other sources"
GROUP_ROW = "Group"
PET_MARK = "(pet)"
COMPANION_MARK = "(companion)"
OVERHEAL_ONLY = "All overheal"
# The givers named in an ability's By cell; the rest are counted
BY_NAMED = 3
# The abilities under one percent of their table go on one line when there
# are at least this many of them
FOLD_LEAST = 3
PLAYER_COLUMNS = (("#", "right"), ("", "left"), ("Player", "left"), ("HPS", "right"), ("Healed", "right"),
                  ("%", "right"), ("Overheal", "right"), ("To others", "right"),
                  ("Absorbed", "right"), ("To others", "right"))
ABILITY_COLUMNS = (("", "left"), ("Ability", "left"), ("Healed", "right"), ("%", "right"),
                   ("Hits", "right"), ("Overheal", "right"), ("Kind", "left"), ("By", "left"))
SHIELD_COLUMNS = (("", "left"), ("Shield", "left"), ("Absorbed", "right"), ("%", "right"),
                  ("Hits", "right"), ("By", "left"))
# The room before the By column, which follows a column of figures
BY_GAP = "padding-left:14px;"
# The small print under the tables
HPS_NOTE = ("HPS is the healing a player's heals, and their pets', restored a second of the "
            "fight, pull to end, on other players and on themselves; the overheal is not in it.")
SHIELD_NOTE = ("A damage shield's absorb is credited to whoever cast the shield, read from the "
               "effect that put it on the player, and is never added to the healing.")
SHARE_NOTE = ("Healers draw on one supply of missing health, so a share says who reached it "
              "first, not how well each healed; a pull with little damage to heal reads low.")
OTHER_NOTE = ("Other sources: heals and shields from anyone with no row in the fight's table (a "
              "group member whose skill bars the log did not give, a monster), and shields whose "
              "caster the log did not show.")


def _sum(*parts: dict) -> dict:
    """The fields of several heal or shield sums added up."""
    out: dict = {}
    for part in parts:
        for field, value in (part or {}).items():
            out[field] = out.get(field, 0) + int(value or 0)
    return out


def source_rows(entry) -> list[dict]:
    """The page's rows, ranked: one for each source of the entry's
    'healing' that has a row of the fight's, with 'p' (that row), 'healed'
    and 'overheal' (their heals on anyone), 'others' (the part of 'healed'
    on other players), 'hits', 'absorbed' and 'absorbed_others' (their
    shields); by healing done, then by what their shields absorbed."""
    healing = getattr(entry, "healing", None) or {}
    players = {str(p.get("unit_id", "")): p for p in getattr(entry, "players", None) or []}
    rows = []
    for source in healing.get("sources") or []:
        p = players.get(str(source.get("id", "")))
        if p is None:
            continue
        heals = _sum(source.get("heal"), source.get("own_heal"))
        shields = _sum(source.get("shield"), source.get("own_shield"))
        rows.append({
            "id": str(source.get("id", "")), "p": p, "companion": bool(p.get("companion")),
            "healed": heals.get("landed", 0), "overheal": heals.get("overheal", 0),
            "hits": heals.get("hits", 0),
            "others": int((source.get("heal") or {}).get("landed") or 0),
            "absorbed": shields.get("absorbed", 0),
            "absorbed_others": int((source.get("shield") or {}).get("absorbed") or 0),
        })
    rows.sort(key=lambda r: (-r["healed"], -r["absorbed"], -r["overheal"],
                             _join(r["p"].get("name", "")), r["id"]))
    return rows


def players_healed(rows) -> int:
    """The players' healing done, the base of a row's share: the companions'
    rows are not in it, as the group's figure on the fight pane has it."""
    return sum(row["healed"] for row in rows if not row["companion"])


def _outside_row(healing: dict) -> dict | None:
    """Other sources as a row, None when nothing came from any."""
    outside = healing.get("outside") or {}
    heals = _sum(outside.get("heal"), outside.get("own_heal"))
    shields = _sum(outside.get("shield"), outside.get("own_shield"))
    if not (heals.get("landed") or heals.get("overheal") or shields.get("absorbed")):
        return None
    return {"healed": heals.get("landed", 0), "overheal": heals.get("overheal", 0),
            "others": int((outside.get("heal") or {}).get("landed") or 0),
            "absorbed": shields.get("absorbed", 0),
            "absorbed_others": int((outside.get("shield") or {}).get("absorbed") or 0)}


def _muted(text: str, theme) -> str:
    return f"<span style='color:{theme['muted']}'>{text}</span>"


def _amount(value, theme, color: str = "") -> str:
    """A figure, a muted dash for none."""
    if not value:
        return _muted(DASH, theme)
    return f"<span style='color:{color}'>{_n(value)}</span>" if color else _n(value)


def _paragraphs(lines) -> str:
    return "".join(f"<p style='margin:{'0' if i == 0 else '2px'} 0 2px 0'>{text}</p>"
                   for i, text in enumerate(lines))


def _figure_lines(entry, healing: dict, theme) -> list[str]:
    """The headline: the healing on the group with its rate and the
    overheal share, then what the shields absorbed."""
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    landed, overheal = int(healing.get("landed") or 0), int(healing.get("overheal") or 0)
    absorbed = int(healing.get("absorbed") or 0)
    lines = []
    line = f"<span style='color:{theme['heal']}'><b>{_n(landed)}</b> healing on the group</span>"
    if fight_s > 0 and landed:
        line += f" · <b>{_rate(landed, fight_s)}</b> a second of the {_fmt_duration(fight_s)} fight"
    if landed + overheal:
        line += " " + _muted(f"· {_pct(overheal, landed + overheal)} of all healing on the group "
                             f"was overheal", theme)
    lines.append(line)
    if absorbed:
        line = (f"<span style='color:{theme['shield']}'><b>{_n(absorbed)}</b> absorbed by damage "
                f"shields</span>")
        if fight_s > 0:
            line += f" · <b>{_rate(absorbed, fight_s)}</b> a second"
        if landed:
            line += " " + _muted(f"· {_pct(absorbed, landed)} as much as the healing", theme)
        lines.append(line)
    else:
        lines.append(_muted("No damage shield absorbed a hit.", theme))
    return lines


def _head_cell(title: str, align: str, theme, extra: str = "") -> str:
    gap = BY_GAP if title == "By" else ""
    return (f"<td align='{align}'{extra} style='color:{theme['muted']};white-space:nowrap;{gap}"
            f"border-bottom-style:solid;border-bottom-width:1px;"
            f"border-bottom-color:{theme['rule']}'>{title}</td>")


def _row_html(cells, style: str = "") -> str:
    """One row: (attrs, style, content) per cell, *style* on every cell."""
    return "<tr>" + "".join(
        f"<td{attrs} valign='middle' style='{style}{cell_style}'>{content}</td>"
        for attrs, cell_style, content in cells) + "</tr>"


def _role_cell(row: dict, theme, roles: dict, icons, side: int, e) -> tuple:
    """The row's role: its icon in its colour, *side* px square, in a cell
    without the padding above and below it gives back, or the letter where
    it has no icon (gui.role_icons), in the middle of the icons' column; a
    companion has neither."""
    role = "" if row["companion"] else str(row["p"].get("role") or "")
    color = roles.get(role, theme["muted"])
    icon = role_icons.icon_html(role, icons, side, color)
    if icon:
        return (f" width='{side}'", "padding-top:0;padding-bottom:0;", icon)
    return (" align='center'" if icons is not None else "", "white-space:nowrap;",
            f"<span style='color:{color}'>{e(role)}</span>" if role else "")


def _name_html(row: dict, theme, names, base_pt: float, e) -> str:
    """The row's name: a player's a link to their Healing done tab that
    reads as plain text, an anon's class after it, a companion's mark; a
    companion has no such tab, so no link."""
    p = row["p"]
    name = _join(p.get("name", ""))
    shown = names.html(name, theme["text"], base_pt)
    if row["companion"]:
        return f"{shown} {_muted(COMPANION_MARK, theme)}"
    link = (f'<a href="{e(healing_done_href(row["id"]), quote=True)}" '
            f'style="text-decoration:none;color:{theme["text"]}">{shown}</a>')
    anon = _muted(f"({e(str(p.get('class_abbr') or '?'))})", theme) if is_anon(name) else ""
    return f"{link}{' ' + anon if anon else ''}"


def _figure_cells(row: dict, fight_s: float, share: str, theme) -> tuple:
    """The seven figures of a row of the players' table."""
    whole = row["healed"] + row["overheal"]
    right = " align='right'"
    nowrap = "white-space:nowrap;"
    hps = (f"<span style='color:{theme['heal']}'>{_fmt_dps(row['healed'] / fight_s)}</span>"
           if fight_s > 0 and row["healed"] else _muted(DASH, theme))
    return (
        (right, nowrap, hps),
        (right, nowrap, _amount(row["healed"], theme)),
        (right, nowrap, share),
        (right, nowrap, _muted(_pct(row["overheal"], whole) if whole else DASH, theme)),
        (right, nowrap, _amount(row["others"], theme)),
        (right, nowrap, _amount(row["absorbed"], theme, theme["shield"])),
        (right, nowrap, _amount(row["absorbed_others"], theme)),
    )


def _players_html(entry, healing: dict, rows, theme, dark: bool, icons, names, base_pt: float, e,
                  line_px: int) -> str:
    """The ranking: every row that healed or shielded, Other sources, and
    the group's line."""
    roles = _theme(dark)["roles"]
    side = player_icons.side_for(line_px)
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    base = players_healed(rows)
    parts = [_section_title(PLAYERS_TITLE, theme, dark, "players")]
    # Two head rows: what each pair of To others belongs to, then the columns
    parts.append("<table cellpadding='3' cellspacing='0' width='99%'><tr>"
                 f"<td colspan='3'></td>"
                 f"<td colspan='5' align='center' style='color:{theme['muted']}'>Healing</td>"
                 f"<td colspan='2' align='center' style='color:{theme['muted']}'>Shields</td></tr>")
    parts.append("<tr>" + "".join(_head_cell(title, align, theme)
                                  for title, align in PLAYER_COLUMNS) + "</tr>")
    pad = "padding-top:3px;padding-bottom:3px;"
    for rank, row in enumerate(rows, 1):
        if row["companion"] or not base or not row["healed"]:
            share = _muted(DASH, theme)
        else:
            # Escaped: under one percent the share is '<1%', which Qt would
            # read as the start of a tag
            share = e(share_text(100.0 * row["healed"] / base))
        parts.append(_row_html((
            (" align='right'", f"white-space:nowrap;color:{theme['muted']};", str(rank)),
            _role_cell(row, theme, roles, icons, side, e),
            ("", "white-space:nowrap;", _name_html(row, theme, names, base_pt, e)),
            *_figure_cells(row, fight_s, share, theme)), pad))
    outside = _outside_row(healing)
    if outside is not None:
        parts.append(_row_html((
            ("", "", ""),
            ("", "", ""),
            ("", "white-space:nowrap;", _muted(OTHER_SOURCES, theme)),
            *_figure_cells(outside, fight_s, _muted(DASH, theme), theme)), pad))
    # The group's line: everything above, the headline's figures
    whole = {"healed": int(healing.get("landed") or 0), "overheal": int(healing.get("overheal") or 0),
             "others": sum(r["others"] for r in rows) + (outside["others"] if outside else 0),
             "absorbed": int(healing.get("absorbed") or 0),
             "absorbed_others": (sum(r["absorbed_others"] for r in rows)
                                 + (outside["absorbed_others"] if outside else 0))}
    rule = (f"border-top-style:solid;border-top-width:1px;border-top-color:{theme['rule']};"
            f"font-weight:bold;")
    parts.append(_row_html((
        ("", "", ""),
        ("", "", ""),
        ("", "white-space:nowrap;", GROUP_ROW),
        *_figure_cells(whole, fight_s, "", theme)), pad + rule))
    parts.append("</table>")
    return "".join(parts)


def merged_rows(rows, fields) -> list[dict]:
    """The ability rows one per (name, via), their *fields* and who gave
    them ('by': {source id: amount}) added up, the icon and id of the part
    with the most of *fields*' first; largest first. The page's merge of
    the engine's rows, which stay one per id, as taken_render.merged_abilities
    is Healing done's."""
    amount = fields[0]
    merged: dict[tuple[str, str], dict] = {}
    for row in rows or []:
        key = (str(row.get("name") or row.get("id") or ""), str(row.get("via") or ""))
        kept = merged.get(key)
        if kept is None:
            merged[key] = kept = {"name": key[0], "via": key[1], "id": row.get("id"),
                                  "icon": row.get("icon"), "best": -1, "by": {},
                                  **dict.fromkeys(fields, 0)}
        given = int(row.get(amount) or 0)
        if given > kept["best"]:
            kept["best"], kept["id"], kept["icon"] = given, row.get("id"), row.get("icon")
        for field in fields:
            kept[field] += int(row.get(field) or 0)
        for source, part in row.get("by") or []:
            kept["by"][str(source)] = kept["by"].get(str(source), 0) + int(part or 0)
    out = sorted(merged.values(), key=lambda r: (-r[amount], r["name"], r["via"]))
    for row in out:
        del row["best"]
    return out


def folded(rows, amount: str, total: int) -> tuple[list, list]:
    """(the rows shown, the rows named on one line): the rows with under
    one percent of *total* in *amount* are folded when there are FOLD_LEAST
    of them or more."""
    small = [row for row in rows if row[amount] * 100 < total]
    if len(small) < FOLD_LEAST:
        return list(rows), []
    return [row for row in rows if row[amount] * 100 >= total], small


def _folded_html(rows, amount: str, noun: str, theme, e) -> str:
    """The line under a table for the abilities folded out of it."""
    if not rows:
        return ""
    listed = " · ".join(f"{_ability_name(row, theme, e)} {_n(row[amount])}" for row in rows)
    return (f"<p style='margin:4px 0 0 0;color:{theme['muted']}'>{len(rows)} more under 1% each, "
            f"{_n(sum(row[amount] for row in rows))} {noun} together: {listed}</p>")


def _by_html(by: dict, players: dict, theme, names, base_pt: float, e) -> str:
    """Who gave an ability's amount: the largest BY_NAMED by name, each
    with its share of the row when there are several, the rest counted."""
    whole = sum(by.values())
    given = sorted(by.items(), key=lambda pair: (-pair[1], pair[0]))
    items = []
    for source, amount in given[:BY_NAMED]:
        p = players.get(source)
        if p is None:
            name = _muted(OTHER_SOURCES.lower(), theme)
        else:
            raw = _join(p.get("name", ""))
            name = names.html(raw, theme["text"], base_pt)
            if is_anon(raw):
                name += " " + _muted(f"({e(str(p.get('class_abbr') or '?'))})", theme)
        if len(given) > 1 and whole:
            name += " " + _muted(e(share_text(100.0 * amount / whole)), theme)
        items.append(name)
    if len(given) > BY_NAMED:
        items.append(_muted(f"+{len(given) - BY_NAMED} more", theme))
    return " · ".join(items)


def _ability_name(row: dict, theme, e) -> str:
    name = e(str(row.get("name") or ""))
    mark = PET_MARK if row.get("via") == "pet" else COMPANION_MARK if row.get("via") else ""
    return f"{name} {_muted(mark, theme)}" if mark else name


def _table_head(columns, theme) -> str:
    cells = []
    for title, align in columns:
        width = f" width='{scaled_px(ICON_PX)}'" if not title else ""
        cells.append(_head_cell(title, align, theme, width))
    return f"<table cellpadding='3' cellspacing='0' width='99%'><tr>{''.join(cells)}</tr>"


def _abilities_html(entry, healing: dict, theme, dark: bool, icons, names, base_pt: float,
                    e) -> str:
    """The healing by ability, one row per name; the abilities whose every
    heal overflowed named on a line under the table."""
    rows = merged_rows(healing.get("abilities"), ("landed", "overheal", "hits", "hot", "direct"))
    landed = [row for row in rows if row["landed"] > 0]
    only = [row for row in rows if row["landed"] <= 0 and row["overheal"] > 0]
    if not landed and not only:
        return ""
    players = {str(p.get("unit_id", "")): p for p in getattr(entry, "players", None) or []}
    total = int(healing.get("landed") or 0)
    landed, small = folded(landed, "landed", total)
    parts = [_section_title(ABILITIES_TITLE, theme, dark, "abilities")]
    if landed:
        parts.append(_table_head(ABILITY_COLUMNS, theme))
        for row in landed:
            icon = _icon_html(row, icons)
            pad = "" if icon else "padding-top:4px;padding-bottom:4px;"
            whole = row["landed"] + row["overheal"]
            nowrap = "white-space:nowrap;"
            parts.append(_row_html((
                (f" width='{scaled_px(ICON_PX)}'", "", icon),
                ("", nowrap, _ability_name(row, theme, e)),
                (" align='right'", nowrap,
                 f"<span style='color:{theme['heal']}'>{_n(row['landed'])}</span>"),
                (" align='right'", nowrap, e(share_text(100.0 * row["landed"] / total)) if total else DASH),
                (" align='right'", nowrap, _n(row["hits"])),
                (" align='right'", nowrap, _muted(_pct(row["overheal"], whole), theme)),
                ("", "", _muted(e(_heal_kind_words(row)), theme)),
                ("", BY_GAP, _by_html(row["by"], players, theme, names, base_pt, e)),
            ), pad))
        parts.append("</table>")
    parts.append(_folded_html(small, "landed", "healed", theme, e))
    if only:
        listed = ", ".join(_ability_name(row, theme, e) for row in only)
        parts.append(f"<p style='margin:4px 0 0 0;color:{theme['muted']}'>{OVERHEAL_ONLY}: "
                     f"{listed}</p>")
    return "".join(parts)


def _shields_html(entry, healing: dict, theme, dark: bool, icons, names, base_pt: float,
                  e) -> str:
    """What the shields absorbed by ability, one row per name."""
    rows = [row for row in merged_rows(healing.get("shields"), ("absorbed", "hits"))
            if row["absorbed"] > 0]
    if not rows:
        return ""
    players = {str(p.get("unit_id", "")): p for p in getattr(entry, "players", None) or []}
    total = int(healing.get("absorbed") or 0)
    rows, small = folded(rows, "absorbed", total)
    parts = [_section_title(SHIELDS_TITLE, theme, dark, "shields"), _table_head(SHIELD_COLUMNS, theme)]
    for row in rows:
        icon = _icon_html(row, icons)
        pad = "" if icon else "padding-top:4px;padding-bottom:4px;"
        nowrap = "white-space:nowrap;"
        parts.append(_row_html((
            (f" width='{scaled_px(ICON_PX)}'", "", icon),
            ("", nowrap, _ability_name(row, theme, e)),
            (" align='right'", nowrap,
             f"<span style='color:{theme['shield']}'>{_n(row['absorbed'])}</span>"),
            (" align='right'", nowrap, e(share_text(100.0 * row["absorbed"] / total)) if total else DASH),
            (" align='right'", nowrap, _n(row["hits"])),
            ("", BY_GAP, _by_html(row["by"], players, theme, names, base_pt, e)),
        ), pad))
    parts.append("</table>")
    parts.append(_folded_html(small, "absorbed", "absorbed", theme, e))
    return "".join(parts)


def _notes_html(healing: dict, theme, base_pt: float) -> str:
    notes = [HPS_NOTE, SHIELD_NOTE, SHARE_NOTE]
    if _outside_row(healing) is not None:
        notes.append(OTHER_NOTE)
    small = f"font-size:{base_pt * 0.85:.2f}pt"
    return "".join(f"<p style='margin:{'8px' if i == 0 else '1px'} 0 1px 0;"
                   f"color:{theme['muted']};{small}'>{html.escape(note)}</p>"
                   for i, note in enumerate(notes))


def render_group_healing_html(entry, dark: bool = False, icons=None, base_pt: float = 9.0,
                              names=None, text_color: str | None = None, line_px: int = 0) -> str:
    """The group's healing and shields in the fight *entry* as HTML for the
    Healing tab, with no header of its own (the tab is the fight's).

    icons: object with has(stem) -> bool (the fight view's IconCache); None
    leaves the abilities as names and the roles as letters. base_pt: the
    page's font size, which the small print is scaled from. names: the Hide
    names mask (gui.name_mask). text_color: the page's own text colour,
    which a hidden name is drawn in. line_px: the height of a line, which
    the role icons' size follows (0: worked out from base_pt). The hover
    text for the names is group_healing_tooltips(), for the role icons
    role_icons.tooltips()."""
    theme = dict(_THEMES[bool(dark)])
    if text_color:
        theme["text"] = text_color
    names = names or NO_MASK
    e = html.escape
    healing = getattr(entry, "healing", None)
    if not isinstance(healing, dict):
        return f"<p style='margin:0;color:{theme['muted']}'>{NOT_RECORDED}</p>"
    if not (int(healing.get("landed") or 0) or int(healing.get("overheal") or 0)
            or int(healing.get("absorbed") or 0)):
        return f"<p style='margin:0;color:{theme['muted']}'>{NOTHING}</p>"
    rows = source_rows(entry)
    return "".join((
        _paragraphs(_figure_lines(entry, healing, theme)),
        _players_html(entry, healing, rows, theme, dark, icons, names, base_pt, e,
                      line_px or round(base_pt * 16 / 9)),
        _abilities_html(entry, healing, theme, dark, icons, names, base_pt, e),
        _shields_html(entry, healing, theme, dark, icons, names, base_pt, e),
        _notes_html(healing, theme, base_pt),
    ))


def group_healing_tooltips(entry, names=None) -> dict[str, str]:
    """Hover text per name on the page: the player's healing done with its
    rate and the part to others, what their shields absorbed, and where the
    link goes. *names* is the Hide names mask."""
    names = names or NO_MASK
    e = html.escape
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    tips = {}
    for row in source_rows(entry):
        if row["companion"]:
            continue
        p = row["p"]
        name = _join(p.get("name", ""))
        if is_anon(name):
            name += f" ({p.get('role') or '?'}, {p.get('class_abbr') or '?'})"
        rate = f", {_rate(row['healed'], fight_s)} a second" if fight_s > 0 and row["healed"] else ""
        lines = [f"<b>{e(names.text(name))}</b>: {_n(row['healed'])} healing done{rate}",
                 f"{_n(row['others'])} of it on other players"]
        if row["absorbed"]:
            lines.append(f"Their shields absorbed {_n(row['absorbed'])}, "
                         f"{_n(row['absorbed_others'])} of it for other players")
        lines.append("<span style='font-size:85%'>Click for Healing done: by ability and by "
                     "player healed</span>")
        tips[healing_done_href(row["id"])] = "<br>".join(lines)
    return tips
