"""
The Healing done tab (issues #242 and #275): one player's heals over a
fight, on the rest of the group and on themselves, by ability and by the
player healed, from the player dict's 'healing_done'
(damage_kinds.healing_done).

Design. The fight pane's healing token says how much a player healed (see
fight_render); this page says with what and on whom, as Damage done does for
damage. The figures follow two surveys of the maintainer's split logs: 419
logs on 2026-11-21 (2,547 healer-fights, the H rows of boss fights of 30 s
or more), and 421 on 2026-12-05 (3,176 boss fights of 30 s or more) for the
heals on themselves:

- The headline is the row's healing done with its rate over the fight
  time and its share of the group's, the token's three figures. Under it
  are its two parts, what landed on other players and what landed on the
  player, the second with a link to Healing received, which lists a
  player's own heals by ability, marked own, and a pet's heals on its
  owner in the pet's row, marked pet (a pet is a healer of its own
  there), so the line names the pet mark too for a player with a pet's
  rows. Then the share of all their heals that overflowed.
- Heals on themselves count (issue #275; damage_kinds.healing_done says
  why, with the numbers). They are a median 12% of a trial healer's
  healing done, 82% of a tank's and all of a DPS's, so the page is no
  longer empty for most players who are not healers.
- Abilities are one row per name, a skill's ids added up, as on Healing
  received (taken_render.merged_abilities, which both pages use, says why
  with the numbers). A row is all the ability's heals, on others and on
  the player: no column splits them, since the two parts are under the
  headline and the player's own row is among the players healed. Kind
  gives the mix, 'HoT 70% · direct 30%'. A pet's abilities (a Twilight
  Matriarch's) are rows of their own, marked.
- A trial healer had a median 8 abilities that landed (at most 17), a tank
  4 and a DPS 1, so every one is listed. The abilities whose every heal
  overflowed are named on one line under the table, since a row of 0
  healed says nothing but that. A player none of whose heals landed has
  that line under the sentence that they healed nobody: with the heals on
  themselves counted that is a quarter of all player rows, trash fights
  included (16,046 of 63,016 in the replay of 2026-12-05, 9,308 before),
  mostly a Vigor or a passive ticking on a full bar, and the line says
  what it was.
- Overheal is a share of the row's heals, as on Healing received: about
  nine tenths of all healing in a trial overflows, on themselves as on
  others.
- The players healed follow, by what each received from this player: a
  median 11 others in a healer's trial fights, everyone else in the
  group. The player's own row is among them at its place by amount, marked
  own. A player without a row of the fight's (their build never reached
  the log) is listed too.

Names go through the Hide names mask (gui.name_mask), the players healed
included.
"""

import html

from gui.build_render import player_for
from gui.death_render import _THEMES, ICON_PX, _icon_html
from gui.fight_render import (
    _fmt_duration,
    _join,
    _theme,
    group_healing,
    healing_href,
    healing_total,
    only_player_row,
    share_text,
)
from gui.name_mask import NO_MASK
from gui.taken_render import (
    DASH,
    SELF_MARK,
    _cells,
    _header_html,
    _heal_kind_words,
    _n,
    _pct,
    _rate,
    _section_title,
    _table_open,
    merged_abilities,
)
from gui.taken_render import PET_MARK as RECEIVED_PET_MARK
from gui.text_size import scaled_px

NO_PLAYER = "No player with this id was in the fight."
NOT_RECORDED = "Healing done was not recorded for this fight."
NO_HEALING_DONE = "This player healed nobody in this fight."
ABILITIES_TITLE = "By ability"
TARGETS_TITLE = "Players healed"
OVERHEAL_ONLY = "All overheal"
PET_MARK = "(pet)"
COMPANION_MARK = "(companion)"
OWN_LINK_WORDS = "Healing received"
ABILITY_COLUMNS = (("", "left"), ("Ability", "left"), ("Healed", "right"), ("%", "right"),
                   ("Hits", "right"), ("Overheal", "right"), ("Kind", "left"))
TARGET_COLUMNS = (("Player", "left"), ("Healed", "right"), ("%", "right"), ("Hits", "right"),
                  ("Overheal", "right"))
# The small print under the tables
PER_SECOND_NOTE = ("Healing done is what the player's heals, and their pets', restored to "
                   "players, themselves included, over the fight time, pull to end: the heals "
                   "Combat Metrics sums as healing out, without the overheal.")
OWN_NOTE = ("A heal is a player's own when the log names them its source: a synergy they took, "
            "a potion and a lifesteal effect are theirs, whoever's skill offered it.")
SHIELD_NOTE = ("Damage shields are not in it: what a shield absorbs is counted on the hit it "
               "stopped, as the Damage taken tab's shields absorbed, never as a heal.")
SHARE_NOTE = ("Healers draw on one supply of missing health, so a share says who reached it "
              "first, not how well each healed; a pull with little damage to heal reads low.")
NOTES = (PER_SECOND_NOTE, OWN_NOTE, SHIELD_NOTE, SHARE_NOTE)


def healing_done_title(entry, unit_id, names=None) -> str:
    """Window title: 'Healing done – @name'; *names* is the Hide names mask."""
    player = player_for(entry, unit_id)
    name = (names or NO_MASK).text(_join(player.get("name", ""))) if player else ""
    return f"Healing done – {name}" if name else "Healing done"


def _paragraphs(lines) -> str:
    return "".join(f"<p style='margin:{'0' if i == 0 else '2px'} 0 2px 0'>{text}</p>"
                   for i, text in enumerate(lines))


def _figure_lines(entry, p, done: dict, theme, unit_id) -> list[str]:
    """The headline, the healing done with its rate and its share of the
    group's (the row's token; no share on a fight's only player row, which
    has all of it), then its two parts, then the overheal share."""
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    healed = healing_total(p)
    group = group_healing(entry)
    line = f"<span style='color:{theme['heal']}'><b>{_n(healed)}</b> healing done</span>"
    if fight_s > 0:
        line += f" · <b>{_rate(healed, fight_s)}</b> a second of the {_fmt_duration(fight_s)} fight"
    if group > 0 and not only_player_row(entry):
        # Escaped: under one percent the share is '<1%', which Qt would
        # read as the start of a tag
        line += (f" · <b>{html.escape(share_text(100.0 * healed / group))}</b> "
                 f"of the group's {_n(group)}")
    lines = [line, _parts_line(p, done, theme, unit_id)]
    landed, overheal = int(done.get("landed") or 0), int(done.get("overheal") or 0)
    if landed + overheal:
        lines.append(f"<span style='color:{theme['muted']}'>{_pct(overheal, landed + overheal)} "
                     f"of their healing was overheal</span>")
    return lines


def _via_mark(row) -> str:
    """The mark after an ability that was a pet's or a companion's."""
    via = row.get("via")
    return PET_MARK if via == "pet" else COMPANION_MARK if via else ""


def _received_marks(done: dict) -> str:
    """How Healing received marks a player's heals on themselves: their
    own row 'own', and a pet's heals on its owner in the pet's row, 'pet'.
    The pet mark is named only for a player with a pet's rows; a
    companion's heals (the owner's too only with Settings' accrual) are
    under the companion's own name there."""
    vias = {str(row.get("via") or "") for row in done.get("abilities") or []}
    return f"{SELF_MARK} or {RECEIVED_PET_MARK}" if "pet" in vias else SELF_MARK


def _parts_line(p, done: dict, theme, unit_id) -> str:
    """The healing done's two parts, to others and on themselves; the heals
    on themselves link to Healing received, where they are listed by
    ability."""
    healed = healing_total(p)
    others = min(int(p.get("healing") or 0), healed)
    own = healed - others
    link = (f"<a href='{html.escape(healing_href(unit_id), quote=True)}' "
            f"style='text-decoration:none;color:{theme['link']}'>{OWN_LINK_WORDS}</a>")
    listed = f", by ability on {link}, marked {_received_marks(done)}"
    if own <= 0:
        words = "All of it to others"
    elif others <= 0:
        words = f"All of it on themselves{listed}"
    else:
        words = f"<b>{_n(others)}</b> to others · <b>{_n(own)}</b> on themselves{listed}"
    return f"<span style='color:{theme['muted']}'>{words}</span>"


def _overheal_cell(row, muted: str) -> str:
    landed, over = int(row.get("landed") or 0), int(row.get("overheal") or 0)
    return f"<span style='color:{muted}'>{_pct(over, landed + over)}</span>" if landed + over else DASH


def _abilities_html(done: dict, theme, dark: bool, icons, e) -> str:
    """The abilities by healing done, on others and on the player, one row
    per name; the ones that only overflowed named on a line under the
    table."""
    muted = theme["muted"]
    parts = [_section_title(ABILITIES_TITLE, theme, dark, "abilities")]
    rows = merged_abilities(done.get("abilities"))
    total = int(done.get("landed") or 0)
    landed = [row for row in rows if row["landed"] > 0]
    if landed:
        parts.append(_table_open(ABILITY_COLUMNS, theme))
        for row in landed:
            icon = _icon_html(row, icons)
            pad = "" if icon else "padding-top:4px;padding-bottom:4px;"
            name = e(row["name"])
            mark = _via_mark(row)
            if mark:
                name += f" <span style='color:{muted}'>{mark}</span>"
            parts.append(_cells((
                (f" width='{scaled_px(ICON_PX)}'", "", icon),
                ("", "", name),
                (" align='right'", "", f"<span style='color:{theme['heal']}'>{_n(row['landed'])}</span>"),
                (" align='right'", "", _pct(row["landed"], total)),
                (" align='right'", "", _n(row["hits"])),
                (" align='right'", "", _overheal_cell(row, muted)),
                ("", "", f"<span style='color:{muted}'>{e(_heal_kind_words(row))}</span>"),
            ), pad=pad))
        parts.append("</table>")
    parts.append(_overheal_only_html(rows, muted, e))
    return "".join(parts)


def _overheal_only_html(rows, muted: str, e) -> str:
    """The abilities whose every heal overflowed, named on one line, a
    pet's and a companion's marked as their rows are; nothing without
    any."""
    only = [row for row in rows if row["landed"] <= 0 and row["overheal"] > 0]
    if not only:
        return ""
    names = ", ".join(e(row["name"]) + (f" {_via_mark(row)}" if _via_mark(row) else "")
                      for row in only)
    return f"<p style='margin:4px 0 0 0;color:{muted}'>{OVERHEAL_ONLY}: {names}</p>"


def _targets_html(done: dict, theme, dark: bool, e, names, base_pt: float) -> str:
    """The players healed, by what each received from this player, the
    player's own row among them, marked own."""
    muted = theme["muted"]
    parts = [_section_title(TARGETS_TITLE, theme, dark, "players")]
    total = int(done.get("landed") or 0)
    targets = [t for t in done.get("targets") or [] if int(t.get("landed") or 0) > 0]
    if not targets:
        return ""
    parts.append(_table_open(TARGET_COLUMNS, theme))
    for target in targets:
        landed = int(target.get("landed") or 0)
        name = names.html(str(target.get("name") or ""), theme["text"], base_pt)
        if target.get("own"):
            name += f" <span style='color:{muted}'>{SELF_MARK}</span>"
        parts.append(_cells((
            ("", "", name),
            (" align='right'", "", f"<span style='color:{theme['heal']}'>{_n(landed)}</span>"),
            (" align='right'", "", _pct(landed, total)),
            (" align='right'", "", _n(target.get("hits"))),
            (" align='right'", "", _overheal_cell(target, muted)),
        ), pad="padding-top:3px;padding-bottom:3px;"))
    parts.append("</table>")
    return "".join(parts)


def _notes_html(theme, base_pt: float) -> str:
    small = f"font-size:{base_pt * 0.85:.2f}pt"
    return "".join(f"<p style='margin:{'8px' if i == 0 else '1px'} 0 1px 0;"
                   f"color:{theme['muted']};{small}'>{html.escape(note)}</p>"
                   for i, note in enumerate(NOTES))


def render_healing_done_html(entry, unit_id, dark: bool = False, icons=None,
                             base_pt: float = 9.0, names=None, text_color: str | None = None,
                             header: bool = False) -> str:
    """One player's healing done in a fight as HTML for the Healing done
    tab.

    icons: object with has(stem) -> bool (the fight view's IconCache); None
    leaves the abilities as names. base_pt: the page's font size, which the
    small print is scaled from. names: the Hide names mask (gui.name_mask)
    for the players healed. text_color: the page's own text colour, which a
    hidden name is drawn in. header: the page's own header naming the
    player and the fight, for a page outside the player window (whose
    header names them)."""
    theme = dict(_THEMES[bool(dark)])
    if text_color:
        theme["text"] = text_color
    theme["link"] = _theme(dark)["link"]
    names = names or NO_MASK
    e = html.escape
    p = player_for(entry, unit_id)
    if p is None:
        return f"<p style='color:{theme['muted']}'>{NO_PLAYER}</p>"
    parts = [_header_html(entry, p, theme, _theme(dark)["vet"], base_pt, e, names)] if header else []
    done = p.get("healing_done")
    if not isinstance(done, dict):
        parts.append(f"<p style='margin:8px 0;color:{theme['muted']}'>{NOT_RECORDED}</p>")
        return "".join(parts)
    if healing_total(p) <= 0 and not int(done.get("landed") or 0):
        # Nothing landed. What they cast all the same (a Vigor ticking on a
        # full bar) is named, as under a table
        parts.append(_paragraphs([f"<span style='color:{theme['muted']}'>{NO_HEALING_DONE}</span>"]))
        parts.append(_overheal_only_html(merged_abilities(done.get("abilities")), theme["muted"], e))
        return "".join(parts)
    parts.append(_paragraphs(_figure_lines(entry, p, done, theme, unit_id)))
    parts.append(_abilities_html(done, theme, dark, icons, e))
    parts.append(_targets_html(done, theme, dark, e, names, base_pt))
    parts.append(_notes_html(theme, base_pt))
    return "".join(parts)
