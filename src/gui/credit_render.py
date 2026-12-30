"""
The Credited DPS tab (issue #576): what one tank's or healer's sets and
skills added to the others' hits on the bosses, from the player dict's
'credit' and the fight's (credit.fight_fields).

Design. A tank's own DPS shows none of what their Major Breach does for the
group. This page says it in one number and lists where it comes from:

- The headline is the credited DPS with its share of the group's boss damage,
  then its two parts: the player's own hits without what the others' buffs
  added to them, and the credit. Both are over the group's time on the
  bosses, first hit to last, and not over the player's own dps time as the
  DPS figures are, or the figures of a group would not add up. So the
  player's own DPS over that time stands under them, with how much of it the
  others added: the reader sees where the difference to the DPS column comes
  from. That part has no percent beside it: of the group's damage it would
  be read as one of the player's own DPS.
- The headline stands in a frame, and its figure is a step larger than the
  page's text (issue #651). Without them it was one of three bold figures in
  the page's first two lines, and nothing said which of the three the page
  is for. The frame is the one round the Pen and crit tab's conclusion
  (build_render.conclusion_frame), so that a page's answer looks alike on
  both tabs. It holds the headline alone: with the two parts in it, it
  marked three figures again. It is as wide as the table of the rows, since
  a frame fitted to its words would end at another place for every player.
  The figure is the largest text of the page as it is drawn, so a glance
  finds it first.
- The figure's size is Qt's 'large', which is relative to the page's own:
  by the width of a line, 1.18 times it at 9 pt and 1.21 times at 12 pt.
  A size in points does not follow Ctrl and the mouse wheel, which zoom a
  page by its view's font without drawing it again: three notches up, a
  figure of 11.7 pt stood beside words of 12 pt. Qt's rich text takes no
  percent and no em, and its next step, 'x-large', is 1.5 times the text.
  The small print under the table still has a size in points, as on every
  page. So on a page zoomed out it catches the figure up: by the width of
  a line the figure is as large as the small print at three notches out,
  and 0.82 times it at four.
- The frame moves the rows down by 19 px at the default text size and by
  22 px at 150%, measured in the player's window on Windows. The line's
  words are as they were, so the guide's example still holds. Text copied
  from the whole page has an empty line before the headline and one after
  it, as round any table.
- The shares are of the group's whole boss damage, as the fight pane's are,
  and not of the part that the credit is worked out from. That part leaves
  out a companion's hits, which are nobody's, and those of a player whose
  build never reached the log. In 2,740 boss fights a companion hit a boss in
  170, with 2% of the damage in the middle case and 19% at most, and 44 had a
  player without a row, with 16% in one trial. A line under the table says
  how much it is.
- One row for each set, skill, enchantment, passive, mastery and status
  effect that was up on somebody else or on a boss. Each figure is a DPS and
  a percent of the group's boss damage. Credit comes first and the loss right
  beside it: which of the two a reader needs depends on their question, and
  the notes under the table say which answers what.
- Covered is not how long a thing was up. A buff on six of twelve players
  covers the hits of those six, however well it is kept up. In the boss
  fights of 14 trial logs Powerful Assault stood on somebody for 100% of the
  group's boss damage in the middle case and covered 52% of it, Combat
  Prayer 76% and 41%. So the note under the table says whose hits count.
- Every row is listed. In 399 boss fights with nine players or more, from 150
  logs, a tank had 7 of them in the middle case and 14 at most, a healer 5
  and 11.
- The sets that have no row stand under them with the reason in words, so
  that nobody looks for a set in vain, and a set that a patch brought is seen
  to have no value yet. In the same fights a tank had 1 of them in the middle
  case and a healer 2.
- A damage dealer, and a fight in which no boss was hit, have one line that
  says why there is nothing. It has no frame: one round an absence would
  draw the eye to nothing.

The page names no player. Its notes say that the figure is not the DPS of
Combat Metrics, since the DPS figures of the other tabs are (issue #572), and
end in a link to the guide, docs/credited-dps.md, which has one hit worked
out step by step and refers to the buff paper that the values are from.
"""

import html
import re

from ability_icons import esohub_ability_url, esohub_set_url
from credit import LENGTHENS, NO_VALUE, NOT_SEEN, NOT_TOLD
from credit_table import (
    ARMOUR,
    CRIT,
    DAMAGE,
    EFFECTS,
    INDEX,
    MASTERY,
    SET,
    SKILL,
    STATUS,
    TAKEN,
)
from damage_stats import dps, dps_time_s
from gui.about import REPO_URL
from gui.build_render import conclusion_frame, player_for
from gui.death_render import _THEMES, ICON_PX, _icon_html
from gui.fight_render import (
    BAR_KEYS,
    _fmt_dps,
    _fmt_duration,
    _link_tip,
    _set_tip,
    _theme,
    set_hovers,
    set_href,
    share_text,
)
from gui.taken_render import _cells, _section_title, _table_open
from gui.text_size import scaled_px
from player_build import normal_set_name

GUIDE_URL = f"{REPO_URL}/blob/main/docs/credited-dps.md"
NO_PLAYER = "No player with this id was in the fight."
NOT_RECORDED = "Credited DPS was not worked out for this fight."
NO_BOSS = "No boss was hit in this fight. Credited DPS counts the damage to bosses only."
NOT_CREDITED = ("The app shows this player as a damage dealer. Only tanks and healers are "
                "credited so far.")
NOTHING_BROUGHT = "Nothing they brought was up on a boss, or on anybody else who hit one."
# The headline's figure: one of Qt's steps above the page's own size, whatever the wheel makes that
FIGURE_SIZE = "large"
TITLE = "What they added to the others' hits on the bosses"
COLUMNS = (("", "left"), ("Set or skill", "left"), ("Gives", "left"), ("Covered", "right"),
           ("Credit", "right"), ("Loss", "right"))
# What a name does not say by itself: an enchantment's and a passive's do
KIND_MARKS = {SET: "set", STATUS: "status effect", MASTERY: "class mastery",
              "": "source not in the log"}
# What an effect that players do not know by a name of its own changes
KNOWN = re.compile(r"(Major|Minor) |Exploitation$|Touch of Z'en$|Off Balance$|Heat Shock$")
PART_WORDS = {ARMOUR: "armour", CRIT: "critical damage", TAKEN: "more damage", DAMAGE: "more damage"}
GIVES = {"Aggressive Horn's larger pools": "more Magicka and Stamina",
         **dict.fromkeys(("Powerful Assault", "Pearlescent Ward", "Aura of Pride", "Resonating Glyphic"),
                         "weapon and spell damage")}
# The picture the game gives an ability that has none of its own
NO_ICON = "ability_mage_065"
WHY = {LENGTHENS: "counted in what it lengthens", NO_VALUE: "not counted",
       NOT_SEEN: "not up on a boss, or on anybody else who hit one",
       NOT_TOLD: "counted in the skill or effect it came with"}
# The small print under the table
FIGURE_NOTE = ("Credited DPS is worked out from the game's damage formula, over the group's time on "
               "the bosses. It is not the DPS that Combat Metrics shows.")
COVERED_NOTE = ("Covered: the share of the group's boss damage that had it: dealt to a boss with the "
                "debuff on it, or by a player with the buff.")
CREDIT_NOTE = ("Credit: what it added to the others' hits. Buffs that were on a hit together share "
               "what they added.")
LOSS_NOTE = ("Loss: how much less the others would have dealt without this one thing. It is far "
             "below the credit where something else gave the same, the boss had no armour left, or "
             "critical damage was at its cap. Losses do not add up.")
LEFT_OUT_NOTE = ("{} of the group's boss damage is by companions, or by players whose build the log does "
                 "not have. It is in the percentages, but nobody is credited for it, and Covered leaves it "
                 "out.")
LEFT_OUT_FROM = 0.5  # percent, below which it changes no figure to speak of
NOT_COUNTED_NOTE = ("Not counted: the app has no value for what the set gives, or it helps its "
                    "wearer alone.")
MISSING_NOTE = "Healing, shields, mitigation, resources and ultimate are not in any of these."
GUIDE_WORDS = "The guide to credited DPS"
GUIDE_TIP = "How it is worked out, with an example, and how to read it"


def _span_ms(entry) -> float:
    return 1000 * float(getattr(entry, "boss_dps_time_s", 0) or 0)


def _group_damage(entry, counted: int) -> float:
    """The group's damage to the bosses, everybody's, from its boss DPS in
    the fight's header. *counted*: the part the credit is worked out from."""
    return max(counted, float(getattr(entry, "group_boss_dps", 0) or 0) * dps_time_s(_span_ms(entry)))


def _figure(damage, entry, total) -> str:
    """Damage as '72.1k · 7.2%': a DPS over the group's time on the bosses,
    and the share of the group's damage to them."""
    damage = max(0, damage)
    return f"{_fmt_dps(dps(damage, _span_ms(entry)))} · {100.0 * damage / total:.1f}%"


def gives(effects, source: str = "") -> str:
    """The effects of the source named *source* in words, each once: a buff
    that every player knows by its name, else what it changes. A row that
    said Pearlescent Ward gives Pearlescent Ward would tell nobody anything,
    nor would one that is named Major Breach because the log has no source."""
    words = [name if KNOWN.match(name) and name != source
             else GIVES.get(name) or PART_WORDS[EFFECTS[INDEX[name]].part] for name in effects]
    return ", ".join(dict.fromkeys(words))


def _bar_icons(p) -> dict:
    """{skill: icon} of the player's bars. The id that stands for a source is
    often its effect's, which has the game's stand-in picture (Igneous
    Weapons, Combat Prayer) or another than the skill on the bar."""
    return {str(slot.get("name")): str(slot.get("icon") or "") for key in BAR_KEYS for slot in p.get(key) or ()}


def _links(p, sources) -> tuple[dict, dict]:
    """({name: address}, {address: hover text}) of the sources and sets that
    have a page on ESO-Hub. A set the player wears has the address, and so
    the hover, of its link on the Build tab."""
    e = html.escape
    hovers = set_hovers(p)
    worn = {normal_set_name(name): name for name in hovers}
    addresses, tips = {}, {}
    for name, kind in sources:
        if kind == SET:
            its = worn.get(name, name)
            href = set_href(its, esohub_set_url, hovers)
            tip = _set_tip(its, href, e, hovers.get(its) or {}) if href else ""
        else:
            href = esohub_ability_url(name) if kind in (SKILL, MASTERY) else None
            tip = _link_tip(name, href, e) if href else ""
        if href:
            addresses[name, kind] = href
            tips.setdefault(href, tip)
    return addresses, tips


def _named(credit: dict) -> list[tuple[str, str]]:
    return ([(source["name"], source["kind"]) for source in credit["sources"]]
            + [(row["name"], SET) for row in credit["sets"]])


def credit_tooltips(entry, unit_id) -> dict:
    """The hover text of the page's links."""
    p = player_for(entry, unit_id) or {}
    credit = p.get("credit")
    tips = _links(p, _named(credit))[1] if isinstance(credit, dict) else {}
    return {**tips, GUIDE_URL: f"<b>{GUIDE_WORDS}</b><br>{GUIDE_TIP}"}


def _headline(entry, p, credit: dict, total: float, theme) -> str:
    """The credited DPS in its frame, then its two parts and the DPS it is
    not. The frame is a table of one cell: Qt's rich text draws a line round
    a cell and round nothing else. It is as wide as the table of the rows."""
    own, added = credit["own"], credit["credit"]
    figure = f"<b style='font-size:{FIGURE_SIZE}'>{_figure(own + added, entry, total)}</b>"
    framed = (f"<table cellpadding='0' cellspacing='0' width='99%' style='margin-bottom:4px'><tr>"
              f"<td style='{conclusion_frame(theme)}'>Credited DPS {figure} of the group's boss damage</td>"
              f"</tr></table>")
    lines = [(f"<b>{_figure(own, entry, total)}</b> own hits without the others' buffs, plus "
              f"<b>{_figure(added, entry, total)}</b> credit")]
    damage = p.get("damage") if isinstance(p.get("damage"), dict) else {}
    dealt = int(damage.get("boss") or 0)
    line = f"Over the group's {_fmt_duration(dps_time_s(_span_ms(entry)))} on the bosses."
    if dealt > 0:
        line += f" The player's own DPS over that time is {_figure(dealt, entry, total)}"
        others = _fmt_dps(dps(dealt - own, _span_ms(entry))) if dealt > own else ""
        line += f", and {others} of it came from the others' buffs." if others else "."
    lines.append(f"<span style='color:{theme['muted']}'>{line}</span>")
    return framed + "".join(f"<p style='margin:2px 0 2px 0'>{line}</p>" for line in lines)


def _name_html(name: str, kind: str, addresses: dict, theme, e) -> str:
    href = addresses.get((name, kind))
    text = e(name)
    if href:
        text = (f"<a href='{e(href, quote=True)}' style='text-decoration:none;color:{theme['link']}'>"
                f"{text}</a>")
    mark = KIND_MARKS.get(kind)
    return f"{text} <span style='color:{theme['muted']}'>{mark}</span>" if mark else text


def _table_html(entry, p, credit: dict, total: float, theme, dark: bool, icons, e) -> str:
    muted = theme["muted"]
    addresses, _tips = _links(p, _named(credit))
    parts = [_section_title(TITLE, theme, dark, "sources"), _table_open(COLUMNS, theme)]
    on_bars = _bar_icons(p)
    for source in credit["sources"]:
        stem = on_bars.get(source["name"]) or source.get("icon")
        icon = _icon_html({"icon": stem}, icons) if stem != NO_ICON else ""
        parts.append(_cells((
            (f" width='{scaled_px(ICON_PX)}'", "", icon),
            ("", "", _name_html(source["name"], source["kind"], addresses, theme, e)),
            ("", "", f"<span style='color:{muted}'>{e(gives(source['effects'], source['name']))}</span>"),
            (" align='right'", "", e(share_text(100.0 * source["covered"]))),
            (" align='right'", "", f"<b>{_figure(source['credit'], entry, total)}</b>"),
            (" align='right'", "", _figure(source["loss"], entry, total)),
        ), pad="" if icon else "padding-top:4px;padding-bottom:4px;"))
    for row in credit["sets"]:
        parts.append(_cells((
            ("", "", ""),
            ("", "", _name_html(row["name"], SET, addresses, theme, e)),
            (" colspan='4'", "", f"<span style='color:{muted}'>{WHY[row['why']]}</span>"),
        ), pad="padding-top:4px;padding-bottom:4px;"))
    parts.append("</table>")
    return "".join(parts)


def _notes_html(credit: dict, left_out: float, theme, base_pt: float) -> str:
    """The small print. *left_out*: the percent of the group's boss damage
    that is nobody's here."""
    small = f"font-size:{base_pt * 0.85:.2f}pt"
    notes = [COVERED_NOTE, CREDIT_NOTE, LOSS_NOTE]
    if left_out >= LEFT_OUT_FROM:
        notes.append(LEFT_OUT_NOTE.format(share_text(left_out)))
    if any(row["why"] == NO_VALUE for row in credit["sets"]):
        notes.append(NOT_COUNTED_NOTE)
    notes += [MISSING_NOTE, FIGURE_NOTE]
    link = (f"<a href='{GUIDE_URL}' style='text-decoration:none;color:{theme['link']}'>{GUIDE_WORDS}</a> "
            f"works one hit out step by step.")
    return "".join(f"<p style='margin:{'8px' if i == 0 else '1px'} 0 1px 0;color:{theme['muted']};{small}'>"
                   f"{text}</p>" for i, text in enumerate([*(html.escape(note) for note in notes), link]))


def render_credit_html(entry, unit_id, dark: bool = False, icons=None, base_pt: float = 9.0,
                       text_color: str | None = None) -> str:
    """One player's credited DPS in a fight as HTML for the player window's
    tab. *icons*: object with has(stem) -> bool (the fight view's IconCache);
    None leaves the names alone. *base_pt*: the page's font size, which the
    small print is scaled from. *text_color*: the page's own text colour."""
    theme = dict(_THEMES[bool(dark)])
    if text_color:
        theme["text"] = text_color
    theme["link"], theme["frame_border"] = _theme(dark)["link"], _theme(dark)["frame_border"]
    fight = getattr(entry, "credit", None)
    p = player_for(entry, unit_id)
    credit = p.get("credit") if p is not None else None
    line = (NO_PLAYER if p is None else NOT_RECORDED if not isinstance(fight, dict) else
            NO_BOSS if not fight.get("damage") else NOT_CREDITED if not isinstance(credit, dict) else "")
    if line:
        return f"<p style='margin:0;color:{theme['muted']}'>{line}</p>"
    total = _group_damage(entry, fight["damage"])
    parts = [_headline(entry, p, credit, total, theme)]
    if not credit["sources"]:
        parts.append(f"<p style='margin:8px 0 2px 0;color:{theme['muted']}'>{NOTHING_BROUGHT}</p>")
    if credit["sources"] or credit["sets"]:
        parts.append(_table_html(entry, p, credit, total, theme, dark, icons, html.escape))
    parts.append(_notes_html(credit, 100.0 * (1 - fight["damage"] / total), theme, base_pt))
    return "".join(parts)
