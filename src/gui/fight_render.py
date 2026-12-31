"""
Rendering of FightHistoryEntry data for the GUI: HTML for the detail pane,
plain text for clipboard copy, and one-line summaries for the history list.

Colors are theme-aware: the window passes dark=True/False from its palette,
and each theme gets colors with adequate contrast on its background.

Ability bars: with an icon cache the detail view draws each slot as the
game's icon (``<img src="icon:<stem>">``, served by the fight view) inside an
anchor, so hovering shows the name and clicking opens the skill's ESO-Hub
page when one is known. Without a cache, or for slots whose icon is not
bundled, the name is shown as text. The plain-text copy always uses names.

Scribed skills: a grimoire's icon and name say nothing about the signature
and affix scripts written into it, so the build card lists each scribed skill
under the bars as "Shocking Banner (Class Flourish / Heroism)", the hover on
its icon names all four parts, and the plain-text copy uses the same label
(see scribing.py for where the scripts come from and when they are unknown).

Werewolf form: the log never writes a werewolf's own bar, so the engine
rebuilds it from the skills the player cast in form (see werewolf.py). The
build card shows it on a line of its own after the human bars, "Werewolf",
with the share of the fight spent in form, and the plain-text copy adds the
same line. A Rampage the log listed in a human bar is drawn as the morph it
stands in for. The hover on either kind of slot says so, which is why such
a slot's anchor carries a fragment of its own, as a scribed skill's does.

In a solo dungeon a line under the header names the Misfortunes the run
was started with, each name's hover saying what it does, or reads
"Misfortunes: none" (see misfortunes.py); the plain-text copy adds the same
line. Nothing shows in any other zone. In the Infinite Archive the same place
names the Verses and Visions each player held (see verses_visions_render).

A player who died in the fight gets a death-recap button beside their name
(see death_render); the fight view opens the recap window when it is clicked.

A player whose build has a possible issue (see build_issues) gets a circled
i right after their name, drawn bold with a
faint halo in the link color (a glyph, see gui.glyphs; issue #140);
hovering it lists the findings and clicking it opens a popup with each
finding and the rule behind it (issues_html, which the build window shows
too). A player without findings keeps a plain row.

A large group's fight with a possible group issue (see group_issues: no
Major Courage, Major Breach or Crusher, a doubled Champion Point star, more
tanks than the trial takes) gets the same drawn (i) right after its title,
a link to a popup of those findings (group_issues_html), each with the rule
behind it and the players it names, under the Hide names mask; hovering it
lists their titles. The fight list's mark and its hover count them too.

A row begins with the player's role and class, an icon each in a column of
their own (gui.role_icons, issue #556; gui.class_icons, issue #509), the
role's in its colour. A companion has a 'C' there, and a role the app does
not know its letter. The plain-text copy has the letter and the class's word.

A player's name is a link to their build window (see build_render): it looks
like the plain bold name it replaces, and the fight view underlines it in the
theme's link color while the pointer is over it. Their dps figure is the same
kind of link to their damage window (see damage_render), and its hover text
gives the dps time the figure divides by (see damage_stats). The dps figures,
a player's and the header's group figure, also carry a small glyph inside
their anchor that says they can be clicked (see gui.glyphs); the names do not.

Dps and share cells read 'boss / total' in a fight with a boss: the dps
against the units the game flags as bosses and against everything, and the
player's share of the group's boss damage and of all its damage.

After the shares, 'p:18199 cd:121%': the player's effective penetration and
critical damage over this fight's damage (pen_crit.cap_shares, the same
sums the build window's sections show, the Settings' assumed Champion Point
rows included; each second capped, so a figure at the cap reads as the
cap). It is muted and looks like text, as the dps figure does, and is a
link to the build window opened at those sections; its hover text gives
the caps, the shares of them and the share of damage dealt over them. A
player with no damage to weigh has none, and so does an entry built before
the figures existed. The plain-text copy adds the same token to the
player's line.

Under the shares, on a healer's row, 'heal 4.1k · 46%' (issues #242 and
#275): the player's healing done a second of the fight, their heals on
themselves counted, and their share of the group's, a link to the player
window's Healing done tab whose hover gives the total, the clock, the parts
to others and on themselves, and what is counted (see healing_token_parts
for which rows show it). The plain-text copy adds 'heal 4.1k (46%)' after
the shares.

A companion's row (companions.py) hangs under its owner's. Its last cell
is its health pool, its casts per minute and, when it cast its ultimate
in the fight, 'Ult ×2' (issue #130); the hover on its name names the
ultimate with the time of each cast. That hover gives the healing it did
to others when there was some: the heals that landed on a player (its
owner counts), not the overheal; its heals on itself are in no tally. A
player's hover gives their healing done, with the part to others (see
healing_text). The plain-text copy adds the casts per minute and the Ult
mark.

A pure-class player's Class Masteries follow the class after a colon. A
character can take two, and when the row shows one a muted '?' takes the
second's place ('NB: An Eye for Exploitation, ?'), since the log often
shows a mastery late or never (eso_sets). Its hover says so and lists the
class's other masteries, the likeliest first for the player's role
(eso_sets.likely_masteries), marking one the log never names; a click
opens the build window, whose mastery part and the plain-text copy say the
same in words (issue #149).

Under the table, a muted line says who opened the fight and with what:
'@tank taunted Reef Guardian first: Inner Rage' (fight_opener.opener_parts,
issue #159; it replaced the '*' after the player who dealt the first
damage). When a monster acted before anyone hit or taunted an enemy, a
first line says whom it went for and a second who hit first. The line
follows the pane's text size, as 'Also died' does, and comes before it.
Every player's name in it goes through the Hide names mask, and a name
that does not say who of the group it is ('anon', a lettered 'anon-a', or
a hidden name) is followed by the row's role and class; the plain-text
copy ends with the same lines.
"""

import html
import zlib
from pathlib import PurePath
from typing import List, Optional, Tuple

import set_text
from ability_icons import slugify
from anon_names import is_anon
from archive_run import place_of, place_text
from eso_sets import likely_masteries, masteries_never_logged
from fight_opener import PlayerName, opener_parts
from gear_set_database import gear_set_db
from group_issues import GROUP_ISSUES_TITLE, GROUP_KEY
from gui import player_icons, role_icons
from gui.class_icons import icon_html as class_icon_html
from gui.death_render import (
    FIGHT_DEATHS_HREF,
    FIGHT_POSITIONS_HREF,
    FIGHT_REPLAY_LABEL,
    death_chip_html,
    deaths_by_unit,
    positions_known,
)
from gui.name_mask import NO_MASK
from gui.text_size import scaled_px
from gui.verses_visions_render import picks_html, picks_text
from pen_crit import cap_shares
from player_build import gear_of_rows, normal_set_name, piece_counts
from pull_outcome import (
    clock,
    dead_row_text,
    dps_text,
    fight_outcome_text,
    first_death_parts,
    first_death_text,
    mmss,
)
from scribing import scribed_label, slot_label
from trial_result import result_text

ROLE_NAMES = {**role_icons.NAMES, "C": "Companion"}
COMPANION_INDENT = "↳ "  # before a companion's name, under its owner's row (companions.py)
NBSP = "\u00a0"  # between the words of a borrowed skill line's name, so a wrap falls between lines
# Beside a player who left during the fight, whose row is greyed, and one
# back on another character whose build the log has not written yet
# (presence.py)
LEFT_NOTE = "left · here for {pct:.0f}% of the fight"
NO_BUILD_NOTE = "build not in the log yet"
# A companion's ultimate cast in the fight, in its row's last cell ('Ult ×2')
# and the plain-text copy (issue #130)
ULT_LABEL = "Ult"
# In the name's hover: a companion's healing, which landed on players (its
# owner one of them), and a player's, their heals on themselves counted
HEALING_LABEL = "healing to others"
HEALING_DONE_LABEL = "healing done"

ICON_PX = 22  # rendered edge of an ability icon in the detail pane
SCRIBED_ICON_PX = 14  # grimoire icon beside a scribed skill's scripts
BAR_DIVIDER = "│"  # between bar 1 and bar 2 when both are icon rows
DEATH_CUE = "☠"  # history-list mark on a fight in which a player died: skull and crossbones
ISSUES_LIST_CUE = "ⓘ"  # history-list mark on a fight with a player whose build has a finding: circled i
SCRIPT_KINDS = ("Focus", "Signature", "Affix")  # order of a slot's 'scripts'
SCRIPTS_UNKNOWN = "scripts not in log"
# A set worn in both versions, on the gear line and in its hover (#215)
SET_PERFECTED_PART = "{perfected} perfected"
SET_SPLIT = "{count} pieces: {perfected} perfected, {normal} normal"
# The two lines under a player's bars, the scribed skills and the gear, as
# a share of the pane's text size (#215: the gear line was 0.75, the
# smallest text in the app)
UNDER_BARS_SCALE = 0.85
BUILD_HREF = "esolog:build/"  # + the player's unit id
DAMAGE_HREF = "esolog:damage/"  # + the player's unit id
GRAPH_HREF = "esolog:graph/"  # the header's group dps figure: the dps over time graph
# + open, save or copy: the run's score banner (issue #167); + choose: the
# pictures to choose it from (banner_choices)
BANNER_HREF = "esolog:banner/"
# + <n>/open or <n>/copy: the n-th split log listed beside a run's result,
# its folder opened at the file or its full path copied (issue #194); the
# place in the list the page was drawn with, never the path (#191)
SPLIT_HREF = "esolog:split/"
SPLIT_ACTIONS = ("open", "copy")
SPLIT_LABEL = "Split log"
# The split of a run's session before the list's first (session_splits.earlier_split)
EARLIER_LABEL = "Earlier split log"
REVIEWED_LABEL = "Reviewed log"
# Why a run has no split log to link (MainWindow._split_files)
SPLITS_OFF_NOTE = "split logs are off: Settings → Files and splits"
SPLIT_MISSING_NOTE = "the session begun {time} is not in the split folder"
SPLIT_FOLDER_NOTE = "the split folder cannot be read: Settings → Files and splits"
SPLIT_UNKNOWN_NOTE = "not known: the session began before the app read the log"
SPLIT_OPEN_TIP = "Open the split log's folder, the file selected"
SPLIT_COPY_TIP = ("Copy the split log's full path, for a log tool's upload dialog: the whole "
                  "path even with Hide names on")
SPLIT_EARLIER_TIP = ("The run may have begun in this earlier session, which the list does not "
                     "hold: the app reads only the log's latest session")
ISSUES_HREF = "esolog:issues/"  # + the player's unit id: the cue of possible build issues
# + the player's unit id: the row's 'p:18199 cd:121%' token, their effective
# penetration and critical damage over the fight (pen_crit); a click opens
# the build window at its Penetration and Critical damage sections
PEN_CRIT_HREF = "esolog:pencrit/"
# + the Misfortune's place on the line: a solo dungeon run's Misfortune
# under the header, whose hover gives what it does (misfortunes.py)
MISFORTUNE_HREF = "esolog:misfortune/"
# + the player's unit id: the '?' after a lone Class Mastery, whose hover
# gives the likely second; a click opens the build window (issue #149)
MASTERY_HREF = "esolog:mastery/"


def _banner_links(entry, theme) -> str:
    """The result strip's links to the run's saved score banner (issue
    #167): open it, save it elsewhere, copy it. Without one, the link to
    choose it from the pictures a capture could not confirm
    (banner_choices); nothing when there are none either."""
    link = theme["link"]
    if not getattr(entry, "banner_path", None):
        if not getattr(entry, "banner_choices", None):
            return ""
        return f" &nbsp;·&nbsp; <a href='{BANNER_HREF}choose' style='color:{link}'>Choose a score banner…</a>"
    return (f" &nbsp;·&nbsp; <a href='{BANNER_HREF}open' style='color:{link}'>Score banner</a>"
            f" <a href='{BANNER_HREF}save' style='color:{link};text-decoration:none'>(save as…)</a>"
            f" <a href='{BANNER_HREF}copy' style='color:{link};text-decoration:none'>(copy)</a>")
def split_from_href(href: str):
    """(place in the list, 'open' or 'copy') when *href* is a split log's
    link, else None."""
    if not href or not href.startswith(SPLIT_HREF):
        return None
    place, _slash, action = href[len(SPLIT_HREF):].partition("/")
    if not (place.isascii() and place.isdigit()) or action not in SPLIT_ACTIONS:
        return None
    return int(place), action


def split_lines_html(files, theme, hide_paths: bool = False) -> list:
    """Design: the split logs beside a run (issue #194). The result strip
    of the fight that completed a run, and the Instance tab under its
    result, list the split logs that hold the run's logging sessions
    (session_splits), so a run can be handed to a log tool: a line each
    from *files*, a list of (label, path or None, note). A file shows with
    two links, open folder, which opens its folder with the file selected,
    and copy path, which puts its full path on the clipboard; they carry its
    place in *files*, never the path (#191), and the window keeps the list
    it drew the page with. A note says why there is no file: split logs
    off (the default), the session's file missing, the session not known.
    Under Hide names (*hide_paths*) a file shows by its name alone, since
    its folder names the Windows user; the copy is still the full path, as
    it goes to a file dialog, not a post. A review lists the reviewed file
    instead. The lines name whole logging sessions, the safe unit to join
    logs by (#195)."""
    link, muted = theme["link"], theme["muted"]
    lines = []
    for place, (label, path, note, *_at_ms) in enumerate(files or []):
        if path is None:
            lines.append(f"{html.escape(label)}: <span style='color:{muted}'>{html.escape(note)}</span>")
            continue
        shown = PurePath(path).name if hide_paths else str(path)
        lines.append(
            f"{html.escape(label)} {html.escape(shown)}"
            f" <a href='{SPLIT_HREF}{place}/open' style='color:{link};text-decoration:none'>"
            f"(open folder)</a>"
            f" <a href='{SPLIT_HREF}{place}/copy' style='color:{link};text-decoration:none'>"
            f"(copy path)</a>")
    return lines


def split_tooltips(files) -> dict:
    """Hover text for the split logs' links of *files* (split_lines_html)."""
    tips = {}
    for place, (label, path, _note, *_at_ms) in enumerate(files or []):
        if path is not None:
            why = f"<br>{SPLIT_EARLIER_TIP}" if label == EARLIER_LABEL else ""
            tips[f"{SPLIT_HREF}{place}/open"] = SPLIT_OPEN_TIP + why
            tips[f"{SPLIT_HREF}{place}/copy"] = SPLIT_COPY_TIP + why
    return tips


SECOND_MASTERY_CUE = "?"
SECOND_MASTERY_TITLE = "Second Class Mastery not seen"
NEVER_LOGGED_NOTE = "never shows in the log"
PEN_CRIT_TITLE = "Penetration and critical damage"
# The circled i beside each finding in the popup and the build window, the
# same as the fight list's mark (ISSUES_LIST_CUE); on the fight pane's rows
# the cue is the drawn ISSUES_GLYPH, bold and glowing (issue #140)
ISSUES_CUE = "ⓘ"
ISSUES_TITLE = "Possible build issues"
# The heading of what a player did in the fight that hurt others (deluge),
# behind the same (i)
PLAY_ISSUES_TITLE = "Mechanics that hit others"
# The glyph after a dps figure that says it can be clicked (see gui.glyphs):
# glyph:<kind>?color=rrggbb&px=<n>, drawn by the fight view
GLYPH_SCHEME = "glyph"
GRAPH_GLYPH = "graph"  # after the header's group dps figure
BREAKDOWN_GLYPH = "breakdown"  # after a player's dps figure
# + the player's unit id: the shield after a player's name, which opens
# their damage taken window (taken_render, issue #98); on every player
# since any player takes damage, in the link colour like the (i)
TAKEN_HREF = "esolog:taken/"
TAKEN_GLYPH = "taken"
# After the header's Deaths N, which opens the fight's Deaths tab: the
# skull, drawn as an image so a screen reader is given its words (#206)
DEATHS_GLYPH = "deaths"
# After the header's Replay fight: a play button (#591)
PLAY_GLYPH = "play"
# + the player's unit id: the healing received line of their damage taken
# page, which opens its own page, the table by healer (issue #196)
HEALING_HREF = "esolog:healing/"
# + the player's unit id: the healing token on a row, which opens their
# Healing done tab (issues #242, #275); its words, and the share of the
# group's healing to others from which a row not marked H shows it
HEALING_DONE_HREF = "esolog:healingdone/"
HEAL_TOKEN_LABEL = "heal"
HEAL_TOKEN_SHARE = 10.0
# The (i) of possible build issues after a player's name, drawn bold with a
# faint halo (gui.glyphs, issue #140) on an image as tall as the text line,
# so the halo has room around a ring the size of the font's ⓘ. The main
# window gives render_html the pane's line height; without it the line is
# estimated as 1.3 em, Segoe UI's
ISSUES_GLYPH = "issues"
ISSUES_GLYPH_LINE = 1.3
# The same (i) after a fight's title, for the group's findings (group_issues)
GROUP_ISSUES_ALT = "possible group issues"
TITLE_SCALE = 1.3  # the fight's title against the pane's font
# What a screen reader says for each glyph (its alt text; FightView reads
# alt text out in place of the image, issue #77). The play button has none:
# the words beside it, Replay fight, say all of it
GLYPH_ALT = {GRAPH_GLYPH: "DPS graph", BREAKDOWN_GLYPH: "damage breakdown",
             TAKEN_GLYPH: "damage taken", ISSUES_GLYPH: "possible build issues",
             DEATHS_GLYPH: "Deaths tab"}
# A player's bars as the entry holds them: the two the log writes, then the
# werewolf bar rebuilt from casts (werewolf.py)
BAR_KEYS = ("front_bar_slots", "back_bar_slots", "werewolf_bar_slots")
WEREWOLF_LABEL = "Werewolf"
WEREWOLF_NOTE = ("Werewolf bar: the log does not record it, so it is rebuilt from the "
                 "skills this player cast in werewolf form, in the skill line's order")
STAND_IN_NOTE = "Listed as {stand_in} at the start of the fight, as the slot reads at full Fury"

_THEMES = {
    # dark background: lighter accents
    True: {
        "text": "#e8eaed",
        "muted": "#9aa0a6",
        "detail": "#b8bcc0",
        "vet": "#ffb74d",
        "link": "#8ab4f8",
        "roles": {"T": "#4fc3f7", "H": "#81c784", "D": "#e57373"},
        # build card (skill lines + bars): faint lift off the dark pane
        "frame_border": "#45494f",
        "frame_bg": "#2a2e33",
        # the ring on, or the name of, an ability the player taunted with
        "taunt": "#ce93d8",
    },
    # light background: darker, saturated accents
    False: {
        "text": "#202124",
        "muted": "#5f6368",
        "detail": "#3c4043",
        # 4.5:1 or more on the light window as well as the white page (#77)
        "vet": "#aa5600",
        "link": "#166ad8",
        "roles": {"T": "#1565c0", "H": "#2e7d32", "D": "#c62828"},
        "frame_border": "#d6d9dc",
        "frame_bg": "#f6f7f8",
        "taunt": "#7b1fa2",
    },
}


def _theme(dark: bool) -> dict:
    return _THEMES[bool(dark)]


def muted_color(dark: bool) -> str:
    """Secondary-text color with adequate contrast for the theme."""
    return _theme(dark)["muted"]


def link_color(dark: bool) -> str:
    """Color a player's name takes while the pointer is over it."""
    return _theme(dark)["link"]


def build_href(unit_id) -> str:
    return f"{BUILD_HREF}{unit_id}"


def build_unit_from_href(href: str) -> Optional[str]:
    """The player's unit id when *href* is a build link, else None."""
    if href and href.startswith(BUILD_HREF):
        return href[len(BUILD_HREF):]
    return None


def build_tooltips(entry, names=None, histories=None) -> dict:
    """Hover text per player-name link: the handle, the character name
    under it when the log gave both (issue #71), a companion's ultimates
    with their times and anyone's healing (issue #130, healing_text), the
    player's boss dps in their last kills of the boss from the fight
    history (*histories*: unit id -> fight_index.player_history_text,
    names already masked; issue #170), and that a click opens the build
    window. *names*: the Hide names mask (gui.name_mask), which hides
    another player's handle and character name alike."""
    histories = histories or {}
    names = names or NO_MASK
    e = html.escape
    tips = {}
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    for p in entry.players:
        unit_id = str(p.get("unit_id", ""))
        if not unit_id:
            continue
        name = _join(p.get("name", ""))
        character = str(p.get("character") or "")
        lines = [f"<b>{e(names.text(name))}</b>"]
        if character and character != name:
            lines.append(e(names.text(character)))
        lines.extend(e(line) for line in ultimate_lines(p))
        healing = healing_text(p, fight_s)
        if healing:
            lines.append(e(healing))
        if histories.get(unit_id):
            lines.append(e(histories[unit_id]))
        if p.get("companion"):
            lines.append("<span style='font-size:85%'>Companion. Click for the skills it "
                         "was seen casting, with this fight's casts</span>")
        else:
            lines.append("<span style='font-size:85%'>Click for the full build: bars, gear, "
                         "mundus and food</span>")
        tips[build_href(unit_id)] = "<br>".join(lines)
    return tips


def glyph_px(base_pt: float) -> int:
    """Edge of a link glyph in a pane whose font is *base_pt* points: a
    little taller than the x-height (13 px at 9 pt)."""
    return max(8, round(float(base_pt) * 96 / 72 * 1.1))


def glyph_html(kind: str, color: str, px: int, align: str = "middle",
               alt: Optional[str] = None) -> str:
    """The <img> of a link glyph (see gui.glyphs) in *color* ('#rrggbb'),
    *px* pixels square, aligned on its line by *align* (a CSS
    vertical-align Qt knows); *alt* says what it is when GLYPH_ALT's word
    for the kind does not (the group's (i))."""
    alt = GLYPH_ALT.get(kind, "") if alt is None else alt
    return (f'<img src="{GLYPH_SCHEME}:{kind}?color={color.lstrip("#")}&amp;px={px}" '
            f'alt="{html.escape(alt, quote=True)}" style="vertical-align:{align}">')


def issues_glyph_px(base_pt: float, line_px: int = 0) -> int:
    """Edge of the build-issues glyph: the pane's line height *line_px*
    when the caller knows it (the main window gives its fight view's),
    else an estimate from the font's *base_pt* points; 16 px at 9 pt
    either way in Segoe UI, so the ring inside is about the font's ⓘ
    (11 px) and the halo fits around it. Never under 10 px."""
    if line_px and int(line_px) > 0:
        return max(10, int(line_px))
    return max(10, round(float(base_pt) * 96 / 72 * ISSUES_GLYPH_LINE))


def issues_cue_html(unit_id, color: str, base_pt: float, line_px: int = 0, alt: str | None = None) -> str:
    """The build-issues mark after a player's name: the bold, faintly
    glowing (i) glyph in *color*, a link to the player's findings.

    Aligned to the line's top, not its middle: Qt centres a middle-aligned
    image on half the x-height above the baseline, which pushes an image as
    tall as the line 2 px below it and makes every marked row taller. A
    top-aligned image no taller than the line leaves the line alone, and
    its ring then sits centred on the capitals of the name beside it.

    With *unit_id* GROUP_KEY it is the group's mark after the fight's
    title, a link to the group's findings (group_issues). *alt*: what a
    screen reader says for it, when it is not only the build's findings."""
    alt = GROUP_ISSUES_ALT if str(unit_id) == GROUP_KEY else alt
    return (f'<a href="{html.escape(issues_href(unit_id), quote=True)}" '
            f'style="text-decoration:none">'
            f'{glyph_html(ISSUES_GLYPH, color, issues_glyph_px(base_pt, line_px), "top", alt)}'
            f'</a>')


def damage_href(unit_id) -> str:
    return f"{DAMAGE_HREF}{unit_id}"


def damage_unit_from_href(href: str) -> Optional[str]:
    """The player's unit id when *href* is a dps-figure link, else None."""
    if href and href.startswith(DAMAGE_HREF):
        return href[len(DAMAGE_HREF):]
    return None


def taken_href(unit_id) -> str:
    return f"{TAKEN_HREF}{unit_id}"


def taken_unit_from_href(href: str) -> str | None:
    """The player's unit id when *href* is a damage-taken shield, else None."""
    if href and href.startswith(TAKEN_HREF):
        return href[len(TAKEN_HREF):]
    return None


def healing_href(unit_id) -> str:
    return f"{HEALING_HREF}{unit_id}"


def healing_unit_from_href(href: str) -> str | None:
    """The player's unit id when *href* is a healing received line, else None."""
    if href and href.startswith(HEALING_HREF):
        return href[len(HEALING_HREF):]
    return None


def taken_tooltips(entry, names=None) -> dict:
    """Hover text per damage-taken shield: what the player took and was
    healed for over the fight, the rates over the fight time, and that a
    click opens the window. *names*: the Hide names mask (gui.name_mask)."""
    names = names or NO_MASK
    e = html.escape
    tips = {}
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    for p in entry.players:
        unit_id = str(p.get("unit_id", ""))
        if not unit_id or p.get("companion"):
            continue
        lines = [f"<b>{e(names.text(_join(p.get('name', ''))))}</b>"]
        taken = p.get("taken") if isinstance(p.get("taken"), dict) else None
        if taken and "total" in taken:
            total = int(taken.get("total") or 0)
            healed = int(taken.get("healed") or 0)
            rate = f", {total / fight_s:,.0f} a second of the fight" if fight_s > 0 and total else ""
            lines.append(f"{total:,} damage taken{rate}")
            heal_rate = f", {healed / fight_s:,.0f} a second" if fight_s > 0 and healed else ""
            lines.append(f"{healed:,} healing received{heal_rate}")
            absorbed = int(taken.get("absorbed") or 0)
            if absorbed:
                lines.append(f"{absorbed:,} absorbed by shields")
        lines.append("<span style='font-size:85%'>Click for the whole fight's damage taken "
                     "and healing received, by source and by healer</span>")
        tips[taken_href(unit_id)] = "<br>".join(lines)
    return tips


def issues_href(unit_id) -> str:
    return f"{ISSUES_HREF}{unit_id}"


def issues_unit_from_href(href: str) -> Optional[str]:
    """The player's unit id when *href* is a build-issues (i), else None."""
    if href and href.startswith(ISSUES_HREF):
        return href[len(ISSUES_HREF):]
    return None


def group_issues_of(entry) -> list:
    """The fight's possible group issues (group_issues); [] for none, and
    for an entry built before them."""
    return list(getattr(entry, "group_issues", None) or [])


def player_issues(p) -> list:
    """What is behind the (i) of a player's row: [(heading, findings), ...],
    those there are of the possible build issues (build_issues) and of what
    they did in the fight (deluge)."""
    both = ((ISSUES_TITLE, p.get("build_issues")), (PLAY_ISSUES_TITLE, p.get("play_issues")))
    return [(heading, findings) for heading, findings in both if findings]


def has_issues(entry) -> bool:
    """Whether the fight list marks *entry* with its (i): a player has a
    possible issue (player_issues), or the group has (group_issues)."""
    return bool(group_issues_of(entry) or any(map(player_issues, entry.players)))


def issues_tooltips(entry) -> dict:
    """Hover text per (i): the findings' titles, and that a click gives the
    rules behind them (see build_issues); the group's (i) after the title
    the same for the group's findings (group_issues)."""
    e = html.escape
    tips = {}
    targets = [(str(p.get("unit_id", "")), player_issues(p)) for p in entry.players]
    group = group_issues_of(entry)
    targets.append((GROUP_KEY, [(GROUP_ISSUES_TITLE, group)] if group else []))
    for key, parts in targets:
        if key and parts:
            titles = "".join(
                f"<b>{heading}</b><br>" + "".join(f"• {e(str(f.get('title', '')))}<br>" for f in findings)
                for heading, findings in parts)
            tips[issues_href(key)] = (
                f"{titles}<span style='font-size:85%'>Click for the rules behind them</span>")
    return tips


def mastery_href(unit_id) -> str:
    return f"{MASTERY_HREF}{unit_id}"


def mastery_unit_from_href(href: str) -> Optional[str]:
    """The player's unit id when *href* is the '?' after a lone mastery,
    else None."""
    if href and href.startswith(MASTERY_HREF):
        return href[len(MASTERY_HREF):]
    return None


def second_mastery_likely(p) -> Optional[List[str]]:
    """For a pure-class player whose row shows one Class Mastery, the
    class's others, the likeliest second first for their role
    (eso_sets.likely_masteries); None for any other row, which gets no cue:
    two shown, none, a borrowed line, an unknown class or a companion."""
    shown = [str(name) for name in (p.get("masteries") or []) if name]
    if len(shown) != 1 or p.get("companion") or not p.get("class_lines"):
        return None
    if _borrowed_lines(p)[0]:
        return None
    return likely_masteries(str(p.get("class_name") or ""), str(p.get("role") or ""), shown)


def _mastery_names(names) -> List[str]:
    """Each mastery name, with a note on one the log never names."""
    never = masteries_never_logged()
    return [f"{name} ({NEVER_LOGGED_NOTE})" if name in never else name for name in names]


def second_mastery_phrase(likely) -> str:
    """'second not seen, most likely Bright Harbinger, Judgment's Brand or
    Bastion of Light (never shows in the log)': the words of the build
    window and the plain-text copy for second_mastery_likely's list."""
    names = _mastery_names(likely or [])
    if not names:
        return "second not seen"
    joined = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"
    return f"second not seen, most likely {joined}"


def mastery_tooltips(entry) -> dict:
    """Hover text per '?' after a lone Class Mastery: that a second is
    likely, and the class's others, the likeliest first for the player's
    role (second_mastery_likely)."""
    e = html.escape
    tips = {}
    for p in entry.players:
        unit_id = str(p.get("unit_id", ""))
        likely = second_mastery_likely(p)
        if not unit_id or likely is None:
            continue
        lines = [f"<b>{SECOND_MASTERY_TITLE}</b>",
                 "A character can take two. Some never show in the log,",
                 "and some show only once they have fired."]
        if likely:
            role = ROLE_NAMES.get(str(p.get("role") or ""), "DPS")
            role = role if role == "DPS" else role.lower()
            class_name = str(p.get("class_name") or "")
            article = "an" if class_name[:1] in "AEIOU" else "a"
            lines.append(e(f"Likeliest for {article} {class_name} {role}:"))
            lines.extend(f"&nbsp;&nbsp;{e(name)}" for name in _mastery_names(likely))
        lines.append("<span style='font-size:85%'>Click for the full build</span>")
        tips[mastery_href(unit_id)] = "<br>".join(lines)
    return tips


def fight_issues_tooltip(entry, names=None) -> str:
    """Hover text for the fight list's (i) (issue #147): each player of the
    fight with a possible issue, those of the builds before those of play
    (player_issues), in the fight pane's row order, by
    name and the class text their row shows ('NB +Herald of the Tome'),
    with the findings' titles under it; then where the rules are. '' for a
    fight without one. *names*: the Hide names mask (gui.name_mask), whose
    text form is all a tooltip can show. The group's findings, when it has
    any (group_issues), come first under their own heading."""
    names = names or NO_MASK
    e = html.escape
    group = group_issues_of(entry)
    head = ""
    if group:
        titles = "".join(f"<br>&nbsp;&nbsp;• {e(str(f.get('title', '')))}" for f in group)
        head = f"<b>{GROUP_ISSUES_TITLE}</b>{titles}"
    blocks: dict = {ISSUES_TITLE: [], PLAY_ISSUES_TITLE: []}
    for p, heading, findings in [(each, *part) for each in entry.players for part in player_issues(each)]:
        label = e(names.text(_join(p.get("name", ""))))
        build = " ".join(part for part in (_join(p.get("class_abbr", "")), _subclass_text(p))
                         if part)
        if build:
            label += f" · {e(build)}"
        titles = "".join(f"<br>&nbsp;&nbsp;• {e(str(f.get('title', '')))}" for f in findings)
        blocks[heading].append(f"<br><b>{label}</b>{titles}")
    players = "<br>".join(f"<b>{heading}</b>{''.join(some)}" for heading, some in blocks.items() if some)
    if not players and not head:
        return ""
    if not players:
        where = f"the {ISSUES_CUE} after its title"
    elif not head:
        where = f"a player's {ISSUES_CUE}"
    else:
        where = f"the {ISSUES_CUE} after its title or a player's"
    return (f"{head}{'<br>' if head and players else ''}{players}<br>"
            f"<span style='font-size:85%'>Select the fight and click {where} "
            f"for the rules behind them</span>")


def issues_description(entry) -> str:
    """'Possible build issues: 2 players' for a fight with flagged players,
    '' for one without: what a screen reader hears for the fight list's
    (i), which it would otherwise read as a letter. A fight with possible
    group issues says so first ('Possible group issues: 2; possible build
    issues: 1 player'), and players' mechanics come last. No names, so Hide names has nothing in it to hide."""
    parts = []
    group = len(group_issues_of(entry))
    if group:
        parts.append(f"{GROUP_ISSUES_TITLE}: {group}")
    for heading, key in ((ISSUES_TITLE, "build_issues"), (PLAY_ISSUES_TITLE, "play_issues")):
        count = sum(1 for p in entry.players if p.get(key))
        if count:
            title = heading if not parts else heading.lower()
            parts.append(f"{title}: {count} player{'' if count == 1 else 's'}")
    return "; ".join(parts)


def misfortunes_text(entry) -> str:
    """'Misfortunes: Warm Welcome · Revoke of Respite' for a solo dungeon
    run, 'Misfortunes: none' for one without any, '' anywhere else and on
    an entry built before the line existed (issue #70)."""
    items = getattr(entry, "misfortunes", None)
    if items is None:
        return ""
    return "Misfortunes: " + (" · ".join(str(name) for name, _text in items) or "none")


def misfortunes_tooltips(entry) -> dict:
    """Hover text per Misfortune on the line: its name and what it does; one
    named only by the log (no text) has none."""
    e = html.escape
    return {f"{MISFORTUNE_HREF}{i}": f"<b>{e(str(name))}</b><br>{e(str(text))}"
            for i, (name, text) in enumerate(getattr(entry, "misfortunes", None) or [])
            if text}


def pen_crit_href(unit_id) -> str:
    return f"{PEN_CRIT_HREF}{unit_id}"


def pen_crit_unit_from_href(href: str) -> Optional[str]:
    """The player's unit id when *href* is a row's pen/crit token, else None."""
    if href and href.startswith(PEN_CRIT_HREF):
        return href[len(PEN_CRIT_HREF):]
    return None


def pen_crit_shares(entry, p, options) -> Optional[dict]:
    """The row's cap shares for a player (pen_crit.cap_shares), None when
    the entry has no figures or the player dealt no damage."""
    return cap_shares(p.get("pen_crit"), getattr(entry, "pen_crit", None), options)


def pen_crit_text(shares: Optional[dict]) -> str:
    """'p:18199 cd:121%': the player's effective penetration and critical
    damage over this fight (Chris's format, 2026-10-24: the raw figures,
    nothing spelled out); '' without figures."""
    if not shares:
        return ""
    return f"p:{shares['pen']:.0f} cd:{shares['crit']:.0f}%"


def pen_crit_tooltips(entry, options=None) -> dict:
    """Hover text per row token: the effective figures against the caps and
    the share of damage dealt over each, that they are estimates, and that
    a click opens the build window's sections."""
    tips = {}
    for p in entry.players:
        unit_id = str(p.get("unit_id", ""))
        shares = pen_crit_shares(entry, p, options) if unit_id else None
        if not shares:
            continue
        tips[pen_crit_href(unit_id)] = (
            f"<b>{PEN_CRIT_TITLE}</b><br>"
            f"Effective penetration {shares['pen']:,.0f} of {shares['pen_cap']:,} "
            f"({shares['pen_pct']}% of the cap), {shares['pen_over_pct']:.0f}% of the damage "
            f"dealt over it<br>"
            f"Effective critical damage {shares['crit']:.1f}% of {shares['crit_cap']}% "
            f"({shares['crit_pct']}% of the cap), {shares['crit_over_pct']:.0f}% of the damage "
            f"dealt over it<br>"
            f"<span style='font-size:85%'>Estimated from the build, the fight's effects and "
            f"the Champion Point rows Settings assumes. Click for every source</span>")
    return tips


def issues_html(p, dark: bool = False, set_links=None, links=None,
                base_pt: float | None = None, picture: bool = False) -> str:
    """A player's possible build issues as HTML: the heading, then each
    finding's title in bold over the rule behind it, with an ESO-Hub link
    for the set or skill it names when the maps know the page, and for a
    Champion Point star the page the finding carries ('star_url'). '' for a
    player without findings. Shown in the (i) popup and the build window,
    which gives the size of its text, *base_pt* (_finding_row), and in a
    *picture* of its page (gui.page_picture) without that link too: nobody
    can follow one there."""
    findings = (p or {}).get("build_issues") or []
    if not findings:
        return ""
    theme = _theme(dark)
    e = html.escape
    hovers = set_hovers(p) if set_links else {}
    rows = []
    for finding in findings:
        extras = []
        for key, lookup in (("set", set_links), ("skill", links)):
            name = str(finding.get(key) or "")
            if key == "set":
                # The set's link as the player's gear line has it, so its
                # hover has the lines they have (set_hovers, issue #79)
                url = set_href(name, set_links, hovers) if name else None
            else:
                url = lookup(name) if lookup and name else None
            if url:
                extras.append(f'<a href="{e(url, quote=True)}" style="color:{theme["link"]}">'
                              f'{e(name)} on ESO-Hub</a>')
        rows.append(_finding_row(finding, theme, extras, base_pt, star_link=not picture))
    return _findings_html(ISSUES_TITLE, rows)


def _findings_html(heading: str, rows: list) -> str:
    return (f"<p style='margin:6px 0 2px 0'><b>{heading}</b></p>"
            f"<table cellpadding='2' cellspacing='0'>{''.join(rows)}</table>")


def play_issues_html(p, dark: bool = False) -> str:
    """What a player did in the fight that hurt others (deluge), for the
    pop-up of their (i), under a heading of its own; '' for nothing. The
    build page, which can be copied as a picture, has none of it."""
    findings = (p or {}).get("play_issues") or []
    theme = _theme(dark)
    return _findings_html(PLAY_ISSUES_TITLE, [_finding_row(each, theme, []) for each in findings]) if findings else ""


def _finding_row(finding: dict, theme: dict, extras: list, base_pt: float | None = None,
                 who: str = "", star_link: bool = True) -> str:
    """One finding of a player's or the group's as a table row: the (i),
    the title in bold over the rule behind it, then *who* (HTML: the
    players it names) and the links in *extras*, with *star_link* the
    Champion Point star's ESO-Hub page the finding carries ('star_url').

    Those last two are small print: 0.85 of *base_pt* on a page, which is
    drawn anew at each text size. A pop-up is not, and has no size to give.
    Its small print had 0.85 of 9 points at every text size, 10 px under a
    rule of 24 at 200% (issue #581). So there it is <small>, which Qt draws
    at 0.8 of the pop-up's own font. With a system font of 9 points at 96
    dpi that is 10 px at 100% as before, and 8, 14 and 19 at 80, 150 and
    200%. With another it differs at 100% too, since it had 7.65 points
    whatever that font was: at 10 points it is 11 px where it was 10, at 11
    it is 12. Nor could the size be written into the words of a pop-up: they
    would change with it, and one whose words have changed is closed
    (MainWindow._close_fight_popups)."""
    e = html.escape
    extras = list(extras)
    star, star_url = str(finding.get("star") or ""), str(finding.get("star_url") or "")
    if star_link and star and star_url:
        extras.append(f'<a href="{e(star_url, quote=True)}" style="color:{theme["link"]}">'
                      f'{e(star)} on ESO-Hub</a>')
    small, end = (("<small>", "</small>") if base_pt is None
                  else (f"<span style='font-size:{base_pt * 0.85:.2f}pt'>", "</span>"))
    who_html = f"<br>{small}{who}{end}" if who else ""
    extra = f"<br>{small}{' · '.join(extras)}{end}" if extras else ""
    return (f"<tr><td valign='top' style='color:{theme['link']}'>{ISSUES_CUE}</td>"
            f"<td style='padding-bottom:6px'><b>{e(str(finding.get('title', '')))}</b><br>"
            f"<span style='color:{theme['detail']}'>{e(str(finding.get('detail', '')))}</span>"
            f"{who_html}{extra}</td></tr>")


def group_who_text(entry, finding: dict, names=None) -> str:
    """'Slotted by @Ayla (4 procs), @Brin (0 procs)': the players a group
    finding names (group_issues), each by the name their row shows under
    the Hide names mask *names* in its text form (a popup or a copy cannot
    show the pixelated stand-in), with the finding's note on them; '' when
    it names nobody."""
    names = names or NO_MASK
    rows = {str(p.get("unit_id", "")): p for p in entry.players}
    parts = []
    for key, note in finding.get("who") or []:
        row = rows.get(str(key))
        name = names.text(_join(row.get("name", ""))) if row else "a player with no row"
        parts.append(f"{name} ({note})" if note else name)
    if not parts:
        return ""
    label = str(finding.get("who_label") or "")
    return f"{label} {', '.join(parts)}" if label else ", ".join(parts)


def group_issues_html(entry, dark: bool = False, names=None) -> str:
    """The fight's possible group issues as HTML (group_issues): the
    heading, then each finding's title in bold over the rule behind it and
    the players it names (group_who_text). '' for a fight without any.
    Shown in the popup of the (i) after the fight's title."""
    findings = group_issues_of(entry)
    if not findings:
        return ""
    theme = _theme(dark)
    rows = [_finding_row(finding, theme, [], who=html.escape(group_who_text(entry, finding, names)))
            for finding in findings]
    return _findings_html(GROUP_ISSUES_TITLE, rows)


def _deaths_link(entry, theme: dict, px: int) -> str:
    """The header's Deaths N. With a death, a link to the fight's Deaths
    tab (issue #196), keeping the look of plain text as the group dps
    figure does, the skull glyph (*px* square) in the link colour inside
    it saying it is one, which a screen reader reads as the Deaths tab
    (#206); the &nbsp; keeps the glyph on its line when the header wraps."""
    deaths = int(getattr(entry, "deaths", 0) or 0)
    if not deaths:
        return f"Deaths {deaths}"
    return (f'<a href="{FIGHT_DEATHS_HREF}" style="text-decoration:none;color:{theme["muted"]}">'
            f'Deaths {deaths}&nbsp;{glyph_html(DEATHS_GLYPH, theme["link"], px)}</a>')


def _positions_link(entry, theme: dict, px: int) -> str:
    """The header's Replay fight, after Deaths N (issue #214): the
    positions window as the fight began, nobody selected, paused. Only for
    a fight whose lines can be read again (positions_known).

    It opened at the fight's first death until #591. A replay is watched
    from its start, and the first death is one press of Death ▶ away; a
    death's own Replay here still opens at that death.

    Words in the link colour, since nothing else in the muted line is a
    link in plain words, then a play button of *px* pixels in the same
    colour (#591), so they read as something to play. The button is in the
    link, so it is clicked and hovered with the words, and the no-break
    spaces keep all of it on one line when the header wraps. It stands
    after the words, as the graph and the skull stand after theirs: Qt
    breaks a line after an image whatever follows it, and a button before
    the words was left alone at a line's end."""
    if not positions_known(entry):
        return ""
    label = FIGHT_REPLAY_LABEL.replace(" ", "&nbsp;")
    return (f' · <a href="{FIGHT_POSITIONS_HREF}" style="text-decoration:none;'
            f'color:{theme["link"]}">{label}&nbsp;{glyph_html(PLAY_GLYPH, theme["link"], px)}</a>')


def _dps_time_text(seconds: float) -> str:
    """A dps time for the fight pane: never under its one-second floor."""
    return _fmt_duration(max(float(seconds or 0), 1.0))


def damage_tooltips(entry, names=None) -> dict:
    """Hover text per dps-figure link: the dps time each figure divides by
    (see damage_stats), the figures over the whole fight for comparison,
    and that a click opens the damage window; for the header's group
    figure, that a click opens the dps over time graph. *names*: the Hide
    names mask (gui.name_mask)."""
    names = names or NO_MASK
    e = html.escape
    tips = {}
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    boss_fight = _is_boss_fight(entry)
    if float(getattr(entry, "group_dps", 0) or 0) > 0:
        dps_time = float(getattr(entry, "dps_time_s", 0) or 0)
        lines = [f"Group damage over {_dps_time_text(dps_time)} dps time (first hit to last) "
                 f"of a {_fmt_duration(fight_s)} fight"]
        if boss_fight:
            boss_time = float(getattr(entry, "boss_dps_time_s", 0) or 0)
            lines.append(f"Boss damage over {_dps_time_text(boss_time)} of hits on the bosses")
        lines.append("Click for the dps over time graph")
        tips[GRAPH_HREF] = (f"<b>Group dps</b><br><span style='font-size:85%'>"
                            f"{'<br>'.join(e(line) for line in lines)}</span>")
    for p in entry.players:
        unit_id = str(p.get("unit_id", ""))
        if not unit_id:
            continue
        lines = []
        damage = p.get("damage") if isinstance(p.get("damage"), dict) else None
        if damage:
            total = int(damage.get("total") or 0)
            span_s = (damage.get("window") or {}).get("span_ms", 0) / 1000.0
            lines.append(f"{total:,} damage in {_dps_time_text(span_s)} dps time "
                         f"(first hit to last) of a {_fmt_duration(fight_s)} fight")
            boss = int(damage.get("boss") or 0)
            if boss_fight and boss:
                boss_span_s = (damage.get("boss_window") or {}).get("span_ms", 0) / 1000.0
                lines.append(f"{boss:,} to the bosses in {_dps_time_text(boss_span_s)}")
            if fight_s > 0 and total:
                whole = _fmt_dps(total / fight_s)
                if boss_fight:
                    whole = f"{_fmt_dps(boss / fight_s)} / {whole}"
                lines.append(f"Over the whole fight: {whole}")
        lines.append("Click for the damage breakdown by ability and target")
        tips[damage_href(unit_id)] = (
            f"<b>{e(names.text(_join(p.get('name', ''))))}</b><br>"
            f"<span style='font-size:85%'>{'<br>'.join(e(line) for line in lines)}</span>")
    return tips


def _join(value, sep=", ") -> str:
    """Lists/tuples joined for display; other values stringified."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return sep.join(str(v) for v in value)
    return str(value)


def _fmt_dps(dps: float) -> str:
    """'1.50M', '61.8k', '950': one formatter with the session recap
    (pull_outcome.dps_text)."""
    return dps_text(dps)


def _fmt_duration(seconds: float) -> str:
    """'48s', '3:12': one formatter with the pull's spans (pull_outcome)."""
    return clock(seconds)


def age_text(seconds: float) -> str:
    """How long ago, in the largest units: '40s', '3m', '2h 5m', '3d'."""
    seconds = max(0, int(seconds))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h {(seconds % 3600) // 60}m"
    return f"{seconds // 86400}d"


def _fmt_resource(value) -> str:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "-"
    return f"{v / 1000:.1f}k" if v else "-"


def _dps_text(p, boss_fight: bool) -> str:
    """A player's dps cell: 'boss / total' in a fight with a boss, the
    total alone in one without (there, boss dps would read 0 for all)."""
    total = _fmt_dps(float(p.get("dps") or 0))
    if not boss_fight:
        return total
    return f"{_fmt_dps(float(p.get('boss_dps') or 0))} / {total}"


def _pct_text(p, boss_fight: bool) -> str:
    """A player's share cell: 'boss % / total %' in a fight with a boss (their
    share of the group's boss damage, then of all its damage), the total
    share alone in one without."""
    total = f"{float(p.get('dmg_pct') or 0):.1f}%"
    if not boss_fight:
        return total
    return f"{float(p.get('boss_pct') or 0):.1f}% / {total}"


def _is_boss_fight(entry) -> bool:
    """Whether the group dealt any damage to a unit the game flags as a boss."""
    return float(getattr(entry, "group_boss_dps", 0) or 0) > 0


def cpm_text(p) -> str:
    """'CPM 105': the player's or companion's casts per minute in the fight
    (casts.py), '' on an entry built before the counts."""
    summary = p.get("casts")
    if not isinstance(summary, dict):
        return ""
    return f"CPM {float(summary.get('cpm') or 0):.0f}"


def ultimate_text(p) -> str:
    """'Ult ×2': the ultimates a companion cast in the fight (issue #130);
    '' when it cast none, for a player, and on an entry built before."""
    count = sum(len(ultimate.get("at") or []) for ultimate in p.get("ultimates") or [])
    return f"{ULT_LABEL} ×{count}" if count else ""


def _clock_s(seconds) -> str:
    """'1:38': seconds into the fight, as the death recap writes them."""
    return mmss(seconds)


def ultimate_lines(p) -> list[str]:
    """'Raging Storm cast at 0:07 and 1:38 into the fight': each ultimate
    a companion cast in the fight, with the time of each cast."""
    lines = []
    for ultimate in p.get("ultimates") or []:
        times = [_clock_s(at) for at in ultimate.get("at") or []]
        if times:
            joined = times[0] if len(times) == 1 else f"{', '.join(times[:-1])} and {times[-1]}"
            lines.append(f"{ultimate.get('name', '')} cast at {joined} into the fight")
    return lines


def own_healing(p) -> int:
    """The player's heals on themselves (the 'own' of the row's
    healing_done, damage_kinds), 0 on an entry built without the view."""
    done = p.get("healing_done")
    own = done.get("own") if isinstance(done, dict) else None
    return int(own.get("landed") or 0) if isinstance(own, dict) else 0


def healing_total(p) -> int:
    """The row's healing done: what the player's heals, and their pets',
    restored to other players (the engine's 'healing', which the role
    guess reads) and to themselves (own_healing). A companion's is its
    healing to others alone: its heals on itself are in no tally."""
    return int(p.get("healing") or 0) + (0 if p.get("companion") else own_healing(p))


def healing_text(p, fight_s: float) -> str:
    """A player's '12,345 healing done (9,100 to others), 205 a second of
    the fight': '(on themselves)' when none of it reached another player,
    and no brackets when all of it did. A companion's '12,345 healing to
    others, 205 a second of the fight', its heals that landed on a player.
    '' with none."""
    healed = healing_total(p)
    if healed <= 0:
        return ""
    rate = f", {healed / fight_s:,.0f} a second of the fight" if fight_s > 0 else ""
    if p.get("companion"):
        return f"{healed:,} {HEALING_LABEL}{rate}"
    others = int(p.get("healing") or 0)
    part = ("" if others >= healed else f" ({others:,} to others)" if others > 0
            else " (on themselves)")
    return f"{healed:,} {HEALING_DONE_LABEL}{part}{rate}"


def _player_rows(entry) -> list:
    return [p for p in getattr(entry, "players", None) or [] if not p.get("companion")]


def only_player_row(entry) -> bool:
    """Whether the fight has one player row: it has all of the group's
    healing done, so its share is not shown."""
    return len(_player_rows(entry)) == 1


def group_healing(entry) -> int:
    """The group's healing done: the players' rows summed, their heals on
    themselves counted (a companion's healing is its owner's figure only
    when accrued to it, see the module notes)."""
    return sum(healing_total(p) for p in _player_rows(entry))


def group_healing_to_others(entry) -> int:
    """The part of the group's healing done that landed on another player
    than the healer: the test for the token reads it."""
    return sum(int(p.get("healing") or 0) for p in _player_rows(entry))


def healing_share(entry, p) -> float | None:
    """The player's share of the group's healing done, in percent; None
    for a player who healed nobody."""
    healed = healing_total(p)
    group = group_healing(entry)
    return 100.0 * healed / group if healed > 0 and group > 0 else None


def healing_to_others_share(entry, p) -> float | None:
    """The player's share of the group's healing to others, in percent;
    None for a player who healed nobody else."""
    healed = int(p.get("healing") or 0)
    group = group_healing_to_others(entry)
    return 100.0 * healed / group if healed > 0 and group > 0 else None


def share_text(share: float) -> str:
    """'46%', '<1%' for a share under one percent."""
    return f"{share:.0f}%" if share >= 1 else "<1%"


def healing_token_parts(entry, p) -> tuple[str, str] | None:
    """('4.1k', '46%'), the healing done a second of the fight and the
    share of the group's, for a row that shows the healing token: a player
    (not a companion) who healed anyone, themselves included, and is marked
    H, or has HEAL_TOKEN_SHARE or more of the group's healing to others, or
    is the fight's only player row, whose share is '' (it has all of it);
    None for any other row.

    Design. The healing token is muted, like the pen/crit token beside it,
    and never ranks or colours a row: the table stays ranked by damage.

    What it counts (issue #275). The figure is the player's healing done:
    what their heals, and their pets', restored to other players and to
    themselves, the heals Combat Metrics sums as healing out (see
    damage_kinds.healing_done for why the heals on themselves count and
    what makes a heal a player's own). Over the maintainer's 421 split
    logs (2026-12-05; 3,176 boss fights of 30 s or more, 2,080 of them
    with eight or more player rows), counting them raised a trial H row's
    figure by a median 13% (p10 3%, p90 36%), from 2,957 to 3,427 a
    second, and an H row's in a group of 2 to 7 by 37%. The group's figure
    counts them too, so a share is a part of one whole: the heals on
    themselves were a median 29% of a trial group's healing done (p10 18%,
    p90 45%), an H row's share went from 44.5% to 35.7% and the H rows'
    together from 89% to 71%. The order of the H rows changed in 91 of
    1,730 trial fights with two or more. A row not marked H tops the
    healing in 5.9% of trial fights (4.7% on healing to others; 110 of the
    121 are tanks) and in 17.1% of the fights of 2 to 7 players with a
    healer (4.3%).

    Which rows show it. Every row the role guess marks H, and any other
    with a tenth of the group's healing to others, so an off-healer and a
    healer the guess reads as a tank (largest pool health) show it too.
    That test stays on healing to others, though the figure shown counts
    more: on the figure shown, a tenth would put a token on 1,536 trial
    tank rows where 617 have one, in 46% of trial fights, 880 of them rows
    that mostly healed themselves, and a higher bar drops the off-healers
    first (at a fifth, 297 of the 617 are kept and 135 of the self-healers
    remain). So counting the heals on themselves gave or took no row's
    token but for two kinds: an H row that healed only themselves (10 of
    3,890 trial H rows), and a fight's only player row, which shows the
    figure without a share. Alone, a player healed themselves at a median
    629 a second, and the token is the row's way to the tab that says
    with what.

    Over the maintainer's 419 split logs (2026-11-21; boss fights of 30 s
    or more), an H row's share of a trial group's healing to others was a
    median 44% (p10 26%), the H rows' together 88%; a T row's 1.2% and a D
    row's 0.0% at the median, both reaching 80% or more. Rows not marked H
    reached 10% in 4.0% of trial player-fights, a third of the fights, and
    in 71% of the fights of 3 to 7 players, where the H rows held none of
    the healing in the median fight; 144 rows at 10% or more that the
    guess called tanks had a healer's skill lines. Between two pulls of
    one boss 3.4% of rows gained or lost the token at 10% (1.6% at 20%,
    5.7% at 5%); the hover gives the part to others the test reads.

    The rate divides by the fight time, as Damage taken's figures do: the
    dps time was 0.993 of it at the median, so the choice moves the figure
    0.7% there. The group's figure sums the players' rows: a companion's
    healing is its own row's, and is in its owner's figure only under
    companions.accrue_to_owner, so summing companion rows too would count it
    twice."""
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    healed = healing_total(p)
    if p.get("companion") or healed <= 0 or fight_s <= 0:
        return None
    rate = _fmt_dps(healed / fight_s)
    if only_player_row(entry):
        return rate, ""
    if p.get("role") != "H":
        to_others = healing_to_others_share(entry, p)
        if to_others is None or to_others < HEAL_TOKEN_SHARE:
            return None
    share = healing_share(entry, p)
    return rate, share_text(share if share is not None else 0.0)


def healing_token(entry, p) -> str:
    """'heal 4.1k · 46%' on the row (see healing_token_parts), 'heal 4.1k'
    on a fight's only player row, '' for none."""
    parts = healing_token_parts(entry, p)
    if not parts:
        return ""
    return f"{HEAL_TOKEN_LABEL} {parts[0]}" + (f" · {parts[1]}" if parts[1] else "")


def healing_token_plain(entry, p) -> str:
    """The token as Copy fight has it: 'heal 4.1k (46%)', 'heal 4.1k' on a
    fight's only player row, '' for none."""
    parts = healing_token_parts(entry, p)
    if not parts:
        return ""
    return f"{HEAL_TOKEN_LABEL} {parts[0]}" + (f" ({parts[1]})" if parts[1] else "")


def healing_done_href(unit_id) -> str:
    return f"{HEALING_DONE_HREF}{unit_id}"


def healing_done_unit_from_href(href: str) -> str | None:
    """The player's unit id when *href* is a row's healing token, else None."""
    if href and href.startswith(HEALING_DONE_HREF):
        return href[len(HEALING_DONE_HREF):]
    return None


def healing_tooltips(entry) -> dict:
    """Hover text per healing token: the total, the rate and the clock it
    divides by, the share with the group's total (none on a fight's only
    player row), the parts to others and on themselves, and what is
    counted."""
    e = html.escape
    fight_s = float(getattr(entry, "duration_s", 0) or 0)
    group = group_healing(entry)
    tips = {}
    for p in getattr(entry, "players", None) or []:
        unit_id = str(p.get("unit_id", ""))
        parts = healing_token_parts(entry, p)
        if not unit_id or parts is None:
            continue
        healed = healing_total(p)
        others = int(p.get("healing") or 0)
        share = f"{e(parts[1])} of the group's {group:,}<br>" if parts[1] else ""
        tips[healing_done_href(unit_id)] = (
            f"<b>Healing done</b><br>"
            f"{healed:,} over the {e(_fmt_duration(fight_s))} fight, "
            f"{healed / fight_s:,.0f} a second<br>"
            f"{share}"
            f"{others:,} to others, {healed - others:,} on themselves<br>"
            f"<span style='font-size:85%'>What the player's heals, and their pets', restored "
            f"to players, themselves included, as Combat Metrics sums healing out: not "
            f"overheal, not damage shields. Click for Healing done: by ability and by player "
            f"healed</span>")
    return tips


def _resources_html(p) -> str:
    """'H 23.3k · M 14.9k · S 27.6k · CPM 105' with the largest pool in
    bold; a companion has a health pool only, its casts per minute and its
    ultimates ('H 33k · CPM 38 · Ult ×2')."""
    if p.get("companion"):
        parts = [f"H {_fmt_resource(p.get('h'))}"] if p.get("h") else []
        parts.extend(text for text in (cpm_text(p), ultimate_text(p)) if text)
        return " · ".join(parts)
    pools = [("H", p.get("h")), ("M", p.get("m")), ("S", p.get("s"))]
    values = []
    for _label, raw in pools:
        try:
            values.append(float(raw or 0))
        except (TypeError, ValueError):
            values.append(0.0)
    top = values.index(max(values)) if any(values) else -1
    parts = []
    for index, (label, raw) in enumerate(pools):
        text = f"{label} {_fmt_resource(raw)}"
        parts.append(f"<b>{text}</b>" if index == top else text)
    cpm = cpm_text(p)
    if cpm:
        parts.append(cpm)
    return " · ".join(parts)


def _borrowed_lines(p) -> Tuple[List[str], bool]:
    """(the skill lines to show, whether they are borrowed): the lines
    outside the player's own class, or every line when the class is unknown.
    Nothing for a stock build, where the class abbreviation says it all."""
    lines = p.get("skill_lines") or []
    if isinstance(lines, str):
        lines = [lines]
    class_lines = set(p.get("class_lines") or [])
    if not class_lines:
        return list(lines), False
    return [line for line in lines if line not in class_lines], True


def _subclass_text(p, space: str = NBSP) -> str:
    """'+Herald of the Tome +Animal Companions' for a build that borrows
    those lines from other classes; "Dawn's Wrath / Bone Tyrant" for a
    player whose class is unknown; '' for a stock build. Each line keeps its
    full name: a first word alone ('Dark', 'Green', 'Living') did not say
    which line it was. *space* joins the words inside a name: NBSP for the
    rich-text views, so a wrap falls between two lines and never splits
    '+Herald of the' from 'Tome' (Qt's find still matches a plain space
    there); ' ' for the plain copy."""
    lines, borrowed = _borrowed_lines(p)
    names = [str(line).replace(" ", space) for line in lines]
    if borrowed:
        return " ".join(f"+{name}" for name in names)
    return " / ".join(names)


def _mastery_text(p) -> str:
    """'An Eye for Exploitation, Above and Beyond' for a pure-class build
    with Class Mastery passives; '' without."""
    return ", ".join(str(name) for name in (p.get("masteries") or []) if name)


def summary_line(entry, death_cue: bool = False, issue_cue: bool = False,
                 zone: bool = True) -> str:
    """Fight line: boss · outcome · duration · gdps · zone · timestamp.

    death_cue: mark a fight in which a player died with DEATH_CUE after the
    boss or mob name; issue_cue: mark a fight with a possible issue
    (has_issues) with ISSUES_LIST_CUE after that. The
    history list asks for both; the clipboard copy, which is read without
    the app's legend, does not. zone=False leaves the zone out, for the
    history list, whose block header names it (gui.fight_list, which draws
    the line as columns: gui.fight_columns). The
    outcome is the pull's verdict ('Kill', 'Wipe 62%'; pull_outcome).
    """
    parts = []
    if entry.boss_name:
        parts.append(entry.boss_name)
    outcome = fight_outcome_text(entry)
    if outcome:
        parts.append(outcome)
    parts.append(_fmt_duration(entry.duration_s))
    parts.append(f"{_fmt_dps(entry.group_dps)} gdps")
    if zone:
        vet = " vet" if entry.is_vet else ""
        parts.append(f"{entry.zone_name or 'Unknown'}{vet}")
        # Its arc, cycle and stage in an Infinite Archive run (archive_run)
        if place_of(entry):
            parts.append(place_text(place_of(entry)))
    parts.append(str(entry.timestamp))
    if death_cue and entry.deaths:
        parts[0] = f"{parts[0]} {DEATH_CUE}"
    if issue_cue and has_issues(entry):
        parts[0] = f"{parts[0]} {ISSUES_LIST_CUE}"
    return " · ".join(parts)


def _is_scribed(slot: dict) -> bool:
    return bool(slot.get("scribed"))


def _scribed_variant(slot: dict) -> str:
    """URL fragment naming a scribed slot's script combination, '' for any
    other slot. Hover text is looked up by anchor target, so two players'
    Shocking Banners with different scripts need different targets."""
    if not _is_scribed(slot):
        return ""
    scripts = slot.get("scripts")
    if scripts:
        return ".".join(slugify(str(script)) for script in scripts[1:3])
    options = slot.get("script_options")
    if options:
        return f"options-{zlib.crc32(repr(options).encode('utf-8')):08x}"
    return "scripts-unknown"


def _slot_note(slot: dict) -> str:
    """The hover's note on a slot the log did not list as drawn: a morph the
    log listed as Rampage, or a skill of the rebuilt werewolf bar; '' for
    any other slot."""
    if slot.get("stand_in"):
        return STAND_IN_NOTE.format(stand_in=slot["stand_in"])
    if slot.get("werewolf"):
        return WEREWOLF_NOTE
    return ""


def _note_variant(slot: dict) -> str:
    """URL fragment for a slot whose hover carries a note (_slot_note), ''
    for any other: hover text is looked up by anchor target."""
    if slot.get("stand_in"):
        return f"shown-as-{slugify(str(slot['stand_in']))}"
    if slot.get("werewolf"):
        return "werewolf-bar"
    return ""


def _ability_href(slot: dict, links) -> str:
    """Anchor target for a bar slot: the ESO-Hub skill page when *links*
    knows one, else an internal esolog: URL that only carries the hover."""
    url = links(str(slot.get("name", ""))) if links else None
    href = url or f"esolog:ability/{slot.get('id', '')}"
    variant = _scribed_variant(slot) or _note_variant(slot)
    return f"{href}#{variant}" if variant else href


def _taunt_mark(slot: dict, taunt_color: Optional[str]) -> str:
    """The color an ability the player taunted with is marked in, '' for
    any other slot or when no color is given."""
    return taunt_color if taunt_color and slot.get("taunt") else ""


def ultimate_gap(slot: dict, index: int, marked: bool) -> bool:
    """Whether a bar sets *slot* apart as its ultimate: on a bar that
    marks one 'ultimate' (a rebuilt werewolf bar, a companion's, whose
    session bar can hold more than five skills) the marked slot, else the
    sixth."""
    if not index:
        return False
    return bool(slot.get("ultimate")) if marked else index == 5


def _bar_html(slots, names, icons, links, e, px: Optional[int] = None,
              taunt_color: Optional[str] = None) -> str:
    """One ability bar. Slots render as icons where the cache has them and as
    names otherwise, each inside an anchor; the ultimate sits apart: the
    sixth slot, or the one marked 'ultimate' (ultimate_gap). With no icon
    cache the bar is the plain joined name list.
    px: the icons' edge (the build window draws them larger; None, the
    pane's ICON_PX at the text size in force). taunt_color:
    an ability the player taunted with gets a ring of it on its icon (see
    the view's loadResource) or its name in it."""
    px = px or scaled_px(ICON_PX)
    if icons is None or not slots:
        if slots and any(_taunt_mark(slot, taunt_color) for slot in slots):
            return _join([
                f"<span style='color:{taunt_color};font-weight:bold'>{e(str(slot.get('name', '')))}</span>"
                if _taunt_mark(slot, taunt_color) else e(str(slot.get("name", "")))
                for slot in slots])
        return e(_join(names))
    parts = []
    marked = any(slot.get("ultimate") for slot in slots)
    for index, slot in enumerate(slots):
        stem = str(slot.get("icon") or "")
        mark = _taunt_mark(slot, taunt_color)
        if icons.has(stem):
            ring = f"?ring={mark.lstrip('#')}" if mark else ""
            # The ability's name as its alt text: the icon stands alone
            body = (f'<img src="icon:{stem}{ring}" width="{px}" height="{px}" '
                    f'alt="{e(str(slot.get("name", "")), quote=True)}" style="vertical-align:middle">')
        elif mark:
            body = f"<span style='color:{mark};font-weight:bold'>{e(str(slot.get('name', '')))}</span>"
        else:
            body = e(str(slot.get("name", "")))
        href = e(_ability_href(slot, links), quote=True)
        chunk = f'<a href="{href}" style="text-decoration:none">{body}</a>'
        if ultimate_gap(slot, index, marked):
            chunk = "&nbsp;&nbsp;&nbsp;" + chunk
        parts.append(chunk)
    return "&nbsp;".join(parts)


def anchor_names(entry, links=None) -> dict:
    """Plain ability name per anchor href in the detail view, so the in-fight
    search can match icons by the name they stand for."""
    names = {}
    for p in entry.players:
        for key in BAR_KEYS:
            for slot in p.get(key) or []:
                names.setdefault(_ability_href(slot, links), str(slot.get("name", "")))
    return names


def form_share_text(share) -> str:
    """'in form 100%': the share of a fight spent in werewolf form. Any
    share under 1% reads '<1%', never '0%' (format rounds 0.5 to 0)."""
    pct = float(share or 0) * 100
    return "in form <1%" if 0 < pct < 1 else f"in form {pct:.0f}%"


def werewolf_bar_html(p, icons, links, e, theme, px: Optional[int] = None) -> str:
    """The rebuilt werewolf bar and 'in form 100%' for a player who spent
    some of the fight in werewolf form, '' for any other."""
    share = p.get("werewolf_share")
    if not share:
        return ""
    muted = theme["muted"]
    slots = p.get("werewolf_bar_slots") or []
    bar = (_bar_html(slots, [str(slot.get("name", "")) for slot in slots], icons, links, e,
                     px, taunt_color=theme["taunt"]) if slots else "")
    note = f"<span style='color:{muted}'>{e(form_share_text(share))}</span>"
    return f"{bar}&nbsp;&nbsp;&nbsp;{note}" if bar else note


def _werewolf_text(p) -> str:
    """'Werewolf (in form 100%): Feral Pounce, ..., Werewolf Berserker' for
    the plain copy, '' for a player never in form."""
    share = p.get("werewolf_share")
    if not share:
        return ""
    head = f"{WEREWOLF_LABEL} ({form_share_text(share)})"
    names = _join([str(slot.get("name", "")) for slot in p.get("werewolf_bar_slots") or []])
    return f"{head}: {names}" if names else head


def _link_note(href: str, e) -> str:
    """Where an ESO-Hub anchor leads (without the fragment that only tells
    script combinations apart)."""
    return (f"<br><span style='font-size:85%'>"
            f"Click to open on ESO-Hub<br>{e(href.split('#', 1)[0])}</span>")


def _link_tip(name: str, href: str, e, note: str = "") -> str:
    """Hover text of a link to an ESO-Hub page: the name, a *note* under it
    when there is one, and where the link leads."""
    extra = f"<br>{e(note)}" if note else ""
    return f"<b>{e(name)}</b>{extra}{_link_note(href, e)}"


def _scribed_tip(slot: dict, href: str, e) -> str:
    """Hover text for a scribed skill: its grimoire and three scripts, or
    why the scripts are missing (the log gave none for this player, or never
    tied one of several combinations to them)."""
    rows = [f"<b>{e(str(slot.get('name', '')))}</b>"]
    scripts, options = slot.get("scripts"), slot.get("script_options")
    if slot.get("grimoire") and not options:
        rows.append(f"Grimoire: {e(str(slot['grimoire']))}")
    if scripts:
        rows.extend(f"{kind}: {e(str(script))}"
                    for kind, script in zip(SCRIPT_KINDS, scripts) if script)
    elif options:
        rows.append("The log lists each script combination once, for the first "
                    "player seen with it. This player's is one of:")
        for option in options:
            rows.append(f"• {e(scribed_label(option[0], option[1:]))}" if any(option[1:])
                        else "• or one the log has without its scripts")
    else:
        rows.append("The log has this skill without its scripts.")
    tip = "<br>".join(rows)
    return tip + _link_note(href, e) if href.startswith("http") else tip


def _scribed_slots(p) -> list:
    """A player's scribed skills, front bar first; a skill slotted on both
    bars is listed once."""
    slots, seen = [], set()
    for key in ("front_bar_slots", "back_bar_slots"):
        for slot in p.get(key) or []:
            mark = _ability_href(slot, None)
            if _is_scribed(slot) and mark not in seen:
                seen.add(mark)
                slots.append(slot)
    return slots


def _scribed_html(p, icons, links, script_links, e, color: str) -> str:
    """'Shocking Banner (Class Flourish / Heroism) · Leashing Soul (...)': a
    player's scribed skills with their signature and affix scripts, linked to
    the skill's and the scripts' ESO-Hub pages where known."""
    def anchor(label, href):
        return (f'<a href="{e(href, quote=True)}" '
                f'style="text-decoration:none;color:{color}">{label}</a>')

    chunks = []
    for slot in _scribed_slots(p):
        stem = str(slot.get("icon") or "")
        icon = (f'<img src="icon:{stem}" width="{scaled_px(SCRIBED_ICON_PX)}" '
                f'height="{scaled_px(SCRIBED_ICON_PX)}" alt="" style="vertical-align:middle">&nbsp;'
                if icons is not None and icons.has(stem) else "")
        name = anchor(e(str(slot.get("name", ""))), _ability_href(slot, links))
        scripts = []
        for script in (slot.get("scripts") or [])[1:3]:
            url = script_links(str(script)) if script_links and script else None
            scripts.append(anchor(e(str(script)), url) if url else e(str(script)))
        detail = " / ".join(s for s in scripts if s) or SCRIPTS_UNKNOWN
        chunks.append(f"{icon}{name} ({detail})")
    return "&nbsp; · &nbsp;".join(chunks)


def _set_items(p):
    """(count, name, mythic) tuples from a player's gear list, or []: the
    engine's all_sets pairs, or its compact sets triples, whose third field
    says the set is a mythic."""
    items = p.get("all_sets") or p.get("sets")
    if not items or isinstance(items, str):
        return []
    out = []
    try:
        for item in items:
            out.append((item[0], str(item[1]), bool(len(item) > 2 and item[2])))
    except (TypeError, IndexError):
        return []
    return out


def set_entries(p) -> List[dict]:
    """Design: Perfected and normal pieces on the gear line. The log gives
    a perfected set and its normal version two set ids and two names, but
    the game counts their pieces together towards the set's bonuses (only
    the perfected version's own extra line needs five perfected pieces).
    So the gear line shows the pair as one entry, placed by the total:
    {'count', 'name'} for a set worn in one version, with 'perfected' (the
    perfected pieces among them) and 'perfected_name' added when both are
    worn, 'name' then being the normal version's. Entries keep the engine's
    order, most pieces first, a pair standing where its total puts it and
    ties staying as they came (issue #215).

    The entry reads '5x Slivers of the Null Arca (2 perfected)': the total
    first, since the first thing asked of a gear line is how much of the
    set is there, and it is the shortest of the forms tried, the one that
    kept a four-set line on one line of a 560 px pane. The name opens the
    normal version's ESO-Hub page and '2 perfected' the perfected one's.

    The counts are the engine's, as the line has always had them: every
    piece worn, the weapons of both bars among them. So a set with a
    weapon on each bar reads one or two above what either bar has active,
    which the Build tab's Pcs column gives per bar. Over 411 split logs
    that is 88 of the 242 builds wearing a set in both versions and 747 of
    the 19,952 wearing one; the line reads five or more where neither bar
    has five in 1 and 12 of them (issue #219 asks which count the line
    should show)."""
    merged, order = {}, []
    for count, name, _flag in _set_items(p):
        key = normal_set_name(name)
        entry = merged.get(key)
        if entry is None:
            merged[key] = entry = {"count": 0, "name": name, "versions": {}}
            order.append(key)
        try:
            pieces = int(count)
        except (TypeError, ValueError):
            pieces = 0
        entry["count"] += pieces
        entry["versions"][name] = entry["versions"].get(name, 0) + pieces
    out = []
    for key in order:
        entry = merged[key]
        versions = entry.pop("versions")
        if len(versions) > 1:
            perfected_name = next(name for name in versions if name != key)
            entry.update(name=key, perfected=versions[perfected_name],
                         perfected_name=perfected_name)
        out.append(entry)
    if not any("perfected" in entry for entry in out):
        return out  # nothing joined: the engine's order as it came
    # Stable: Python's sort keeps the engine's order among equal totals
    return sorted(out, key=lambda entry: -entry["count"])


def set_entry_text(entry: dict) -> str:
    """One gear-line entry as plain text: '5x Name', or for a set worn in
    both versions '5x Name (2 perfected)'."""
    text = f"{entry['count']}x {entry['name']}"
    if "perfected" not in entry:
        return text
    return f"{text} ({SET_PERFECTED_PART.format(perfected=entry['perfected'])})"


def set_split_text(entry: dict) -> str:
    """'5 pieces: 2 perfected, 3 normal' for a set worn in both versions."""
    return SET_SPLIT.format(count=entry["count"], perfected=entry["perfected"],
                            normal=entry["count"] - entry["perfected"])


def anchor_tooltips(entry, links=None, set_links=None, script_links=None) -> dict:
    """Hover text per anchor href used by render_html's detail view: the
    ability, script or set name, plus where the anchor leads when it is an
    ESO-Hub page. A scribed skill's text names its grimoire and scripts."""
    e = html.escape
    tips = {}
    for p in entry.players:
        for key in BAR_KEYS:
            for slot in p.get(key) or []:
                href = _ability_href(slot, links)
                if href in tips:
                    continue
                name = str(slot.get("name", ""))
                if _is_scribed(slot):
                    tips[href] = _scribed_tip(slot, href, e)
                else:
                    note = _slot_note(slot)
                    tip = f"<b>{e(name)}</b>" + (f"<br>{e(note)}" if note else "")
                    tips[href] = tip + _link_note(href, e) if href.startswith("http") else tip
                for kind, script in zip(SCRIPT_KINDS, slot.get("scripts") or []):
                    url = script_links(str(script)) if script_links and script else None
                    if url and url not in tips:
                        tips[url] = (f"<b>{e(str(script))}</b><br>{kind} script"
                                     f"{_link_note(url, e)}")
        for href, tip in set_tooltips(p, set_links).items():
            tips.setdefault(href, tip)
    return tips


def set_hovers(p) -> dict:
    """Design: A set link's hover. What each set link of one player
    carries, by the set's name as the link shows it (a set worn in both
    versions has two names, and two links): {'fragment', 'split', 'lines'}.

    'lines' are the set's bonus lines the player has (set_text.active_lines):
    those at or below the pieces active on their better bar, which the
    entry's gear rows carry as the Pcs column shows them (a set worn in both
    versions at the two counts added, player_build.family_counts), and its
    perfected line at the perfected pieces of that bar, counted from the
    rows (piece_counts). With the two bars level, the better bar is the one
    with more perfected pieces. An entry without gear rows falls back to
    the gear line's own counts. 'split' is '5
    pieces: 2 perfected, 3 normal' for a set worn in both versions.

    'fragment' goes on the link's address: the pane keeps one hover per
    address for the whole fight, and two players can wear one set at
    different counts, so the address says which hover is meant, as a
    scribed skill's does for its scripts. ESO-Hub ignores it, and the same
    address is built for the gear line, the Build tab's gear rows and a
    finding's set link, so all three show the same hover (issue #79)."""
    rows = p.get("gear") or []
    active = {str(row.get("set")): row["pieces"] for row in rows if row.get("pieces")}
    own = None  # each version's own pieces, counted only for a set worn in both
    out = {}
    for item in set_entries(p):
        mixed = "perfected" in item
        names = [item["name"]] + ([item["perfected_name"]] if mixed else [])
        ids = [str(gear_set_db.get_set_id_by_name(name) or "") for name in names]
        bars = next((active[name] for name in names if name in active), None)
        if bars:
            front, back = bars[0] or 0, bars[1] or 0
            pieces, perfected = max(front, back), None
            if mixed:
                own = piece_counts(gear_of_rows(rows)) if own is None else own
                theirs = own.get(ids[1]) or [0, None]
                bar = 0 if (front, theirs[0] or 0) >= (back, theirs[1] or 0) else 1
                perfected = theirs[bar] or 0
        else:
            pieces = item["count"]
            perfected = item["perfected"] if mixed else None
        # The perfected version's text has every line of the pair
        text_id = ids[-1]
        lines = set_text.active_lines(text_id, pieces, perfected) if text_id else []
        fragment = ""
        if mixed:
            fragment = f"pieces-{item['perfected']}-{item['count'] - item['perfected']}"
        if text_id and set_text.has_text(text_id):
            fragment = f"{fragment or 'pieces'}-on-{pieces}" + (f"-{perfected}" if mixed else "")
        for name in names:
            out[name] = {"fragment": fragment, "lines": lines,
                         "split": set_split_text(item) if mixed else ""}
    return out


def set_href(name: str, set_links, hovers: dict) -> Optional[str]:
    """The address of a set link for one player: the set's ESO-Hub page,
    with the fragment that picks the player's hover (set_hovers); the plain
    page for a set the player does not wear, None for a set without a page."""
    url = set_links(name) if set_links and name else None
    fragment = (hovers.get(name) or {}).get("fragment")
    return f"{url}#{fragment}" if url and fragment else url


def _set_tip(name: str, href: str, e, hover: dict) -> str:
    """Hover text of a set link: the name, the split of a set worn in both
    versions, the bonus lines the player has, and where the click leads
    with whose text it is. A set with no line to show reads as any link."""
    if not hover.get("lines"):
        return _link_tip(name, href, e, hover.get("split") or "")
    rows = [f"<b>{e(name)}</b>"]
    if hover.get("split"):
        rows.append(e(hover["split"]))
    rows.extend(f"({pieces}) {e(text)}" for pieces, text in hover["lines"])
    rows.append(f"<span style='font-size:85%'>Click to open on ESO-Hub"
                f" · {e(set_text.CREDIT)}</span>")
    return "<br>".join(rows)


def set_tooltips(p, set_links) -> dict:
    """{address: hover text} of one player's set links: each set at the
    address their gear line, their Build tab's gear rows and their findings
    use (set_href), and its plain address with the name and the target,
    for a link drawn without the player (a finding on a set they do not
    wear links the plain page too)."""
    if not set_links:
        return {}
    e = html.escape
    tips = {}
    hovers = set_hovers(p)
    for name, hover in hovers.items():
        href = set_href(name, set_links, hovers)
        if href:
            tips.setdefault(href, _set_tip(name, href, e, hover))
            plain = href.split("#", 1)[0]
            tips.setdefault(plain, _link_tip(name, plain, e))
    for finding in p.get("build_issues") or []:
        name = str(finding.get("set") or "")
        plain = set_links(name) if name else None
        if plain:
            tips.setdefault(plain, _link_tip(name, plain, e))
    return tips


def _sets_html(p, set_links, e, color: str) -> str:
    """Gear list "5pc Name, 2pc Other"; each set name is an ESO-Hub link
    when the bundled map knows the set's page."""
    items = set_entries(p)
    if not items:
        raw = p.get("all_sets") or p.get("sets")
        return e(raw) if isinstance(raw, str) else ""

    def linked(label: str, url) -> str:
        if not url:
            return label
        return (f'<a href="{e(url, quote=True)}" '
                f'style="text-decoration:none;color:{color}">{label}</a>')

    hovers = set_hovers(p) if set_links else {}
    chunks = []
    for item in items:
        name_href = set_href(item["name"], set_links, hovers)
        if "perfected" not in item:
            chunks.append(f"{item['count']}x {linked(e(item['name']), name_href)}")
            continue
        # '5x Name (2 perfected)': the name opens the normal version's
        # page, the bracket the perfected one's. The name may wrap between
        # its words; the bracket never parts from it, nor breaks inside
        part = SET_PERFECTED_PART.format(perfected=item["perfected"]).replace(" ", "&nbsp;")
        chunks.append(f"{item['count']}x {linked(e(item['name']), name_href)}&nbsp;"
                      f"({linked(part, set_href(item['perfected_name'], set_links, hovers))})")
    return ", ".join(chunks)


def render_html(entry, detailed: bool, dark: bool = False,
                icons=None, links=None, set_links=None,
                base_pt: float = 9.0, script_links=None,
                text_color: Optional[str] = None, pen_crit_options=None,
                names=None, line_px: int = 0, history: str = "",
                split_files=None, hide_paths: bool = False) -> str:
    """Render one fight as HTML for a QTextBrowser.

    split_files: the split logs of the run a fight completed, listed on its
    result strip (split_lines_html, issue #194); hide_paths: Hide names is
    on, so they show by their names alone.

    history: the line that sets the pull against the earlier kills of its
    boss from the fight history (fight_index.comparison_text, issue #170),
    muted under the header; '' for none.

    icons: object with has(stem) -> bool (the fight view's IconCache); None
    keeps the bars as text. links / set_links / script_links: callables
    name -> ESO-Hub URL or None for abilities / gear sets / the scripts of
    scribed skills. base_pt: the pane's font size, which the scripts and gear
    lines are scaled from (Qt rich text ignores percentage sizes).
    pen_crit_options: the config's pen_crit section, for the row's cap
    shares (pen_crit.cap_shares); None assumes no Champion Point rows.
    text_color: the pane's own text color, which a player's name keeps
    although it is a link; the theme's default when not given.
    names: the Hide names mask (gui.name_mask): with it on, every player
    name but the logging player's is drawn as a pixelated stand-in.
    line_px: the pane's line height in pixels (its font's), which sizes
    the build-issues mark; estimated from base_pt when not given.
    """
    theme = _theme(dark)
    names = names or NO_MASK
    name_color = text_color or theme["text"]
    e = html.escape
    zone = e(entry.zone_name or "Unknown")
    vet = (f" <span style='color:{theme['vet']};font-weight:bold'>[VET]</span>"
           if entry.is_vet else "")
    # Its arc, cycle and stage in an Infinite Archive run, after the zone
    # (archive_run, issue #454)
    where = f" · {e(place_text(place_of(entry)))}" if place_of(entry) else ""
    # Order: boss name (title), then the fight stats beside it
    muted = theme["muted"]
    detail_color = theme["detail"]
    if entry.boss_name:
        title = e(entry.boss_name)
        subline_zone = f" · {zone}{vet}{where}"
    else:
        title = f"{zone}{vet}{where}"
        subline_zone = ""
    # Fight stats sit to the right of the boss name on the same line, in the
    # pane's normal size and weight: duration · gdps · zone · timestamp · deaths.
    # Dps figures read 'boss / total' in a fight with a boss, like the rows
    boss_fight = _is_boss_fight(entry)
    gdps = _fmt_dps(entry.group_dps)
    if boss_fight:
        gdps = f"{_fmt_dps(entry.group_boss_dps)} / {gdps}"
    # The fight time, and beside it the dps time the group figure divides
    # by (first hit to last, see damage_stats) when the two read differently
    duration = _fmt_duration(entry.duration_s)
    dps_time = float(getattr(entry, "dps_time_s", 0) or 0)
    if entry.group_dps > 0 and dps_time > 0 and _dps_time_text(dps_time) != duration:
        duration = f"{duration} (dps time {_dps_time_text(dps_time)})"
    # The group figure opens the dps over time graph. It keeps the look of
    # plain text, but a glyph of the graph's line in the link colour, inside
    # the anchor, says it is one (see gui.glyphs); 'gdps' is in the anchor
    # too, so the whole token is the hover and click target. The &nbsp;
    # keeps the glyph on the figure's line when the header wraps
    px = glyph_px(base_pt)
    if entry.group_dps > 0:
        gdps = (f'<a href="{GRAPH_HREF}" style="text-decoration:none;color:{muted}">'
                f'{gdps} gdps&nbsp;{glyph_html(GRAPH_GLYPH, theme["link"], px)}</a>')
    else:
        gdps = f"{gdps} gdps"
    # The pull's verdict first, as in the fight list ('Wipe 62%';
    # pull_outcome)
    outcome = fight_outcome_text(entry)
    stats = ((f"{e(outcome)} · " if outcome else "")
             + f"{duration}"
             f" · {gdps}"
             f"{subline_zone}"
             f" · {e(str(entry.timestamp))}"
             f" · {_deaths_link(entry, theme, px)}{_positions_link(entry, theme, px)}")
    # The fight that completed a trial: the run's result in a strip across
    # the top, framed like a build card (trial_result)
    result = getattr(entry, "trial_result", None)
    parts = []
    if result:
        parts.append(
            f"<table cellpadding='5' cellspacing='0' width='99%' "
            f"style='border-style:solid;border-width:1px;"
            f"border-color:{theme['frame_border']};border-collapse:collapse;"
            f"background-color:{theme['frame_bg']};margin-bottom:6px'>"
            f"<tr><td><b>{e(result_text(result))}</b>{_banner_links(entry, theme)}"
            f"{''.join('<br>' + line for line in split_lines_html(split_files, theme, hide_paths))}"
            f"</td></tr></table>")
    # A large group's possible group issues (group_issues): the players'
    # (i) after the title, as tall as the title's line, which is 1.3 times
    # the pane's
    group_cue = ""
    if group_issues_of(entry):
        group_cue = "&nbsp;" + issues_cue_html(
            GROUP_KEY, theme["link"], base_pt * TITLE_SCALE,
            round(line_px * TITLE_SCALE) if line_px else 0)
    # Not an <h3>: Qt would scale the nested stats by the heading's size
    # adjustment on top of their point size
    parts += [
        f"<p style='margin:0'>"
        f"<span style='font-size:{base_pt * TITLE_SCALE:.2f}pt;font-weight:bold'>{title}</span>"
        f"{group_cue}&nbsp;&nbsp; <span style='color:{muted}'>{stats}</span></p>",
    ]
    # The pull against the earlier kills of its boss (fight_index)
    if history:
        parts.append(f"<p style='margin:0;color:{muted}'>{e(history)}</p>")
    # A solo dungeon run's Misfortunes, muted like the stats; each name with
    # a text carries an anchor for its hover, in the look of plain text
    misfortunes = getattr(entry, "misfortunes", None)
    if misfortunes is not None:
        names_html = " · ".join(
            (f'<a href="{MISFORTUNE_HREF}{i}" style="text-decoration:none;color:{muted}">'
             f'{e(str(name))}</a>') if text else e(str(name))
            for i, (name, text) in enumerate(misfortunes)) or "none"
        parts.append(f"<p style='margin:0;color:{muted}'>Misfortunes: {names_html}</p>")
    # The Verses and Visions of an Infinite Archive fight, a line a player
    # (gui.verses_visions_render, issue #454)
    parts.append(picks_html(entry, muted, base_pt, names))
    # No text uptime line: the timeline strip above the pane shows every
    # tracked rule, its label the rule's text (issue #25). The plain copy
    # keeps the line, since text is all a paste can carry

    # Not 100% wide: Qt rounds percentage columns up to a pixel past the
    # pane, which shows a horizontal scroll bar
    parts.append("<table cellpadding='3' cellspacing='0' width='99%'>")
    deaths = deaths_by_unit(entry)
    # The players' own icons, in a column of their own before the names
    # (gui.player_icons, issue #384); no column when nobody has one to show
    faces = player_icons.cells(entry.players, names, issues_glyph_px(base_pt, line_px), dark)
    # The game's class icons, in a column of their own after the role
    # (gui.class_icons, issue #509), each in place of the class word; no
    # column when none can be drawn. The role's icon is as large
    icon_px = player_icons.side_for(issues_glyph_px(base_pt, line_px))
    classes = [class_icon_html(_join(p.get("class_abbr", "")), icons, icon_px, dark)
               for p in entry.players]
    if not any(classes):
        classes = None
    for place, p in enumerate(entry.players):
        role = p.get("role") or "D"
        # A player who left during the fight: the row in the muted color
        # (presence.py)
        left = bool(p.get("left"))
        color = muted if left else theme["roles"].get(role, muted)
        row_color = muted if left else name_color
        # The name; with Hide names on, another player's pixelated
        # stand-in (gui.name_mask), bold like the row's text
        name = names.html(_join(p.get("name", "")), row_color, base_pt, bold=True)
        unit_id = str(p.get("unit_id", ""))
        # The name opens the player's build window. It keeps the look of
        # plain text; the fight view restyles it while it is hovered
        if unit_id:
            name = (f'<a href="{e(build_href(unit_id), quote=True)}" '
                    f'style="text-decoration:none;color:{row_color}">{name}</a>')
        # The (i) of possible issues (player_issues): only on a player
        # with at least one. It sits right after the name,
        # where the eye lands, not after the class text, where it drifted
        # with the text's length among muted words; drawn bold with a faint
        # halo in the link colour, since Qt rich text has no text-shadow
        # (gui.glyphs, issue #140). After the name's anchor, so a hidden
        # name's stand-in never takes it in
        issues = player_issues(p)
        if unit_id and issues:
            what = " and ".join(heading.lower() for heading, _findings in issues)
            name = f"{name}&nbsp;{issues_cue_html(unit_id, theme['link'], base_pt, line_px, what)}"
        # Death-recap button for a player who died in this fight, and their
        # time dead when it was a tenth of the fight or more (pull_outcome)
        recap_html = (f"&nbsp;&nbsp;{death_chip_html(unit_id, deaths[unit_id], dark)}"
                      if unit_id in deaths else "")
        dead_text = dead_row_text(entry, unit_id) if unit_id in deaths else ""
        if dead_text:
            recap_html += f"&nbsp;<span style='color:{muted}'>{e(dead_text)}</span>"
        # A companion's row (companions.py) hangs under its owner's, and its
        # deaths are a muted mark: the log keeps no recap of them
        if p.get("companion"):
            name = f"<span style='color:{muted}'>{COMPANION_INDENT}</span>{name}"
            died = int(p.get("deaths") or 0)
            if died:
                recap_html = (f"&nbsp;&nbsp;<span style='color:{muted}'>{DEATH_CUE}"
                              f"{f' ×{died}' if died > 1 else ''}</span>")
        # The class word, shown unless its icon stands in the class column
        class_icon = classes[place] if classes else ""
        class_abbr = e(_join(p.get("class_abbr", "")))
        # Beside the class: the lines a build borrows from another class
        # ("NB +Herald of the Tome"), or a pure-class build's Class Mastery
        # passives ("NB: An Eye for Exploitation, Above and Beyond");
        # nothing for a stock build without them. One mastery alone is
        # followed by a muted '?' whose hover gives the likely second (issue
        # #149)
        beside = _subclass_text(p)
        second = ""
        if not beside and _mastery_text(p):
            class_abbr += ":"
            beside = _mastery_text(p)
            if unit_id and second_mastery_likely(p) is not None:
                second = (f', <a href="{e(mastery_href(unit_id), quote=True)}" '
                          f'style="text-decoration:none;color:{muted}">{SECOND_MASTERY_CUE}</a>')
        subclass_html = f" <span style='color:{muted}'>{e(beside)}{second}</span>" if beside else ""
        note = presence_note(p)
        if note:
            subclass_html += f" <span style='color:{muted}'>· {e(note)}</span>"
        # The shield that opens the player's damage taken window (issue
        # #98): on every player, since any player takes damage, last in the
        # cell, after the class text and any death chip; a glyph
        # (gui.glyphs) in the link colour
        taken_cue = ""
        if unit_id and not p.get("companion"):
            taken_cue = (f' <a href="{e(taken_href(unit_id), quote=True)}" '
                         f'style="text-decoration:none">{glyph_html(TAKEN_GLYPH, theme["link"], px)}</a>')
        dps = _dps_text(p, boss_fight)
        # The dps figure opens the player's damage window. Like the name it
        # keeps the look of plain text; unlike the name it carries a glyph
        # (three bars, muted, as there may be twelve of them) that says it
        # can be clicked, since the window has no other way in
        if unit_id:
            dps = (f'<a href="{e(damage_href(unit_id), quote=True)}" '
                   f'style="text-decoration:none;color:{row_color}">{dps}&nbsp;'
                   f'{glyph_html(BREAKDOWN_GLYPH, muted, px)}</a>')
        # The player's effective penetration and crit damage over the fight
        # (pen_crit): muted, as plain-looking as the dps figure, and a link
        # to the build window's sections; the hover tooltip carries the
        # caps and shares. Empty for a player with no damage to weigh, and
        # on an entry built before the figures
        caps = pen_crit_text(pen_crit_shares(entry, p, pen_crit_options))
        if caps and unit_id:
            caps = (f'<a href="{e(pen_crit_href(unit_id), quote=True)}" '
                    f'style="text-decoration:none;color:{muted}">{caps}</a>')
        # A healer's healing done a second and their share of the group's
        # (issues #242, #275): muted, a link to their Healing done tab, the
        # hover giving the total and what is counted. On a line of its own
        # under the shares: a column of its own kept its width empty on
        # every other row (170 px at 200% text), and the &nbsp; keeps it
        # whole
        heal = healing_token(entry, p)
        if heal and unit_id:
            heal = (f'<br><a href="{e(healing_done_href(unit_id), quote=True)}" '
                    f'style="text-decoration:none;color:{muted}">'
                    f'{e(heal).replace(" ", "&nbsp;")}</a>')
        pct_style = f" style='color:{muted}'" if left else ""
        # The role: its icon in its colour (gui.role_icons, issue #556), or
        # the letter where it has none, in the middle of the icons' column.
        # No padding above or below this icon and the class's: each is a
        # little over the line, and the padding it gives back keeps the row
        # no taller. Nor at this one's sides, which goes to the names: with
        # it a name line more wrapped in the window as it first opens, and
        # the detailed page of 13 real group fights was mostly 27 px longer
        # than with the letter, where it is 11 px (0 to 37) now
        role_icon = role_icons.icon_html(role, icons, icon_px, color)
        centred = " align='center'" if icons is not None else ""
        role_cell = (f"<td valign='top' width='{icon_px}' style='padding:0'>{role_icon}</td>"
                     if role_icon
                     else f"<td{centred} style='color:{color};font-weight:bold'>{role}</td>")
        class_cell = (f"<td valign='top' width='{icon_px}' "
                      f"style='padding-left:0;padding-top:0;padding-bottom:0'>"
                      f"{class_icon}</td>" if classes else "")
        class_span = "" if class_icon else f" <span style='color:{muted}'>{class_abbr}</span>"
        row = (f"<tr>{role_cell}{class_cell}{faces[place] if faces else ''}"
               f"<td><b>{name}</b>{class_span}"
               f"{subclass_html}{recap_html}{taken_cue}</td>"
               f"<td align='right'>{dps}</td>"
               f"<td align='right'{pct_style}>{_pct_text(p, boss_fight)}{heal}</td>"
               f"<td align='right' style='color:{muted}'>{caps}</td>"
               f"<td align='right' style='color:{muted}'>{_resources_html(p)}</td></tr>")
        parts.append(row)
        if detailed:
            front = _bar_html(p.get("front_bar_slots"), p.get("front_bar"), icons, links, e,
                              taunt_color=theme["taunt"])
            back = _bar_html(p.get("back_bar_slots"), p.get("back_bar"), icons, links, e,
                             taunt_color=theme["taunt"])
            # Icon bars are compact, so bar 1 sits left of bar 2 on one line;
            # text bars are long and stay stacked
            icon_bars = icons is not None and bool(
                p.get("front_bar_slots") or p.get("back_bar_slots"))
            lines = []
            if icon_bars and front and back:
                lines.append(f"{front}&nbsp;&nbsp;&nbsp;"
                             f"<span style='color:{muted}'>{BAR_DIVIDER}</span>"
                             f"&nbsp;&nbsp;&nbsp;{back}")
            else:
                lines.extend(bar for bar in (front, back) if bar)
            # A werewolf's own bar, which the log never writes (werewolf.py)
            werewolf = werewolf_bar_html(p, icons, links, e, theme)
            if werewolf:
                lines.append(f"<span style='color:{muted}'>{WEREWOLF_LABEL}</span>"
                             f"&nbsp;&nbsp;&nbsp;{werewolf}")
            # Under the bars: what each scribed skill was scribed with
            scribed = _scribed_html(p, icons, links, script_links, e, detail_color)
            if scribed:
                lines.append(f"<span style='font-size:{base_pt * UNDER_BARS_SCALE:.2f}pt'>"
                             f"{scribed}</span>")
            # The bars sit in a framed build card; the gear list follows it in
            # a smaller font (UNDER_BARS_SCALE). padding-top:0 pulls the card up under the
            # player's name row
            card = ""
            if lines:
                card = (f"<table cellpadding='4' cellspacing='0' width='100%' "
                        f"style='border-style:solid;border-width:1px;"
                        f"border-color:{theme['frame_border']};"
                        f"border-collapse:collapse;"
                        f"background-color:{theme['frame_bg']}'>"
                        f"<tr><td>{'<br>'.join(lines)}</td></tr></table>")
            # Full equipment: every set with piece counts, misc pieces
            # (monster sets, arena weapons, mythics) included — not just
            # the 5pc/mythic summary used elsewhere. Set names link to their
            # ESO-Hub pages
            sets = _sets_html(p, set_links, e, detail_color)
            gear = (f"<span style='font-size:{base_pt * UNDER_BARS_SCALE:.2f}pt'>"
                    f"{sets}</span>"
                    if sets else "")
            # The card spans every column after the role's, the class and
            # custom icon columns included when the table has them
            detail = (f"<tr><td></td><td colspan='{5 + bool(faces) + bool(classes)}' "
                      f"style='color:{detail_color};padding-top:0'>"
                      f"{card}"
                      f"{gear}"
                      f"</td></tr>")
            parts.append(detail)
    parts.append("</table>")
    # Who opened the fight and with what (fight_opener, issue #159): muted
    # like 'Also died', at the pane's text size (Qt ignores percentage
    # sizes), with no links
    opener = opener_html(opener_parts(entry), names, muted, base_pt)
    if opener:
        parts.append(f"<p style='margin:4px 0;color:{muted}'>{opener}</p>")
    # Who died first and to what, how many died, and how long a wipe went
    # on after it (pull_outcome, issue #169); names through the mask, as
    # in the opener's line
    first_death = "".join(names.html(part[1], muted, base_pt) if isinstance(part, tuple)
                          else e(part) for part in first_death_parts(entry))
    if first_death:
        parts.append(f"<p style='margin:4px 0;color:{muted}'>{first_death}</p>")
    # Deaths of players the table does not list (their build never reached
    # the log) still get their recap button
    listed = {str(p.get("unit_id", "")) for p in entry.players}
    others = [death_chip_html(unit_id, recaps, dark,
                              label=names.text(str(recaps[0].get("name") or "unknown")))
              for unit_id, recaps in deaths.items() if unit_id not in listed]
    if others:
        parts.append(f"<p style='margin:4px 0;color:{muted}'>"
                     f"Also died: {' '.join(others)}</p>")
    return "".join(parts)


def _opener_name_shows_row(part: PlayerName, names) -> bool:
    """Whether a name in the opener line needs its row's role and class:
    an anonymous player's, lettered or not (anon_names), or a name the
    mask hides."""
    return bool(part.role_class) and (is_anon(part.name) or names.hides(part.name))


def opener_html(parts, names, color: str, base_pt: float) -> str:
    """The opener line's parts (fight_opener.opener_parts) as rich text:
    the lines joined by <br>, every player's name through the Hide names
    mask in *color* at *base_pt* points."""
    lines = []
    for line in parts:
        out = []
        for part in line:
            if isinstance(part, PlayerName):
                out.append(names.html(part.name, color, base_pt))
                if _opener_name_shows_row(part, names):
                    out.append(f" ({html.escape(part.role_class)})")
            else:
                out.append(html.escape(str(part)))
        lines.append("".join(out))
    return "<br>".join(lines)


def opener_text(parts, names) -> list[str]:
    """The opener line's parts as plain-text lines, names masked as in
    opener_html."""
    lines = []
    for line in parts:
        out = []
        for part in line:
            if isinstance(part, PlayerName):
                out.append(names.text(part.name))
                if _opener_name_shows_row(part, names):
                    out.append(f" ({part.role_class})")
            else:
                out.append(str(part))
        lines.append("".join(out))
    return lines


def presence_note(p) -> str:
    """The note beside a player who left during the fight, or one whose
    build the log has not written yet (presence.py); '' for anyone else."""
    if p.get("left"):
        return LEFT_NOTE.format(pct=float(p.get("present_pct") or 0))
    if p.get("no_build"):
        return NO_BUILD_NOTE
    return ""


def _sets_text(p) -> str:
    """A player's gear sets as text ("5x Name, 5x Other (2 perfected)"),
    the entries the pane's gear line shows (set_entries); a preformatted
    string in the sets field is given as it is."""
    sets_value = p.get("all_sets") or p.get("sets")
    if not sets_value:
        return ""
    if isinstance(sets_value, str):
        return sets_value
    return ", ".join(set_entry_text(item) for item in set_entries(p)) or str(sets_value)


def render_plain_text(entry, pen_crit_options=None, names=None) -> str:
    """Plain-text rendering for clipboard copy. *pen_crit_options* is the
    config's pen_crit section, so the cap shares on each line match the
    pane's; *names* the Hide names mask, so a pasted fight hides what the
    pane hides."""
    names = names or NO_MASK
    lines = [summary_line(entry)]
    result = getattr(entry, "trial_result", None)
    if result:
        lines.append(result_text(result))
    misfortunes = misfortunes_text(entry)
    if misfortunes:
        lines.append(misfortunes)
    lines += picks_text(entry, names)
    if entry.buff_summary:
        lines.append(_join(entry.buff_summary))
    boss_fight = _is_boss_fight(entry)
    for p in entry.players:
        role = p.get("role") or "D"
        dps = _dps_text(p, boss_fight)
        caps = pen_crit_text(pen_crit_shares(entry, p, pen_crit_options))
        cpm = cpm_text(p)
        ult = ultimate_text(p)
        indent = COMPANION_INDENT if p.get("companion") else ""
        note = presence_note(p)
        dead = "" if p.get("companion") else dead_row_text(entry, p.get("unit_id", ""))
        # The pane's healing token, 'heal 4.1k (46%)' as the dps and its
        # share read here (issue #242)
        heal = healing_token_plain(entry, p)
        lines.append(f"{indent}[{role}] {names.text(_join(p.get('name', '')))} "
                     f"{_join(p.get('class_abbr', ''))} — {dps} ({_pct_text(p, boss_fight)})"
                     + (f" · {heal}" if heal else "")
                     + (f" · {caps}" if caps else "") + (f" · {cpm}" if cpm else "")
                     + (f" · {ult}" if ult else "") + (f" · {dead}" if dead else "")
                     + (f" · {note}" if note else ""))
        skill_lines = _subclass_text(p, space=" ")
        if skill_lines:
            lines.append(f"      {skill_lines}")
        masteries = _mastery_text(p)
        if masteries:
            likely = second_mastery_likely(p)
            if likely is not None:
                masteries += f", {SECOND_MASTERY_CUE} · {second_mastery_phrase(likely)}"
            lines.append(f"      {masteries}")
        for bar, slots in ((p.get("front_bar"), p.get("front_bar_slots")),
                           (p.get("back_bar"), p.get("back_bar_slots"))):
            # Slot labels carry a scribed skill's scripts; names alone do not
            bar_text = _join([slot_label(slot) for slot in slots] if slots else bar)
            if bar_text:
                lines.append(f"      {bar_text}")
        werewolf = _werewolf_text(p)
        if werewolf:
            lines.append(f"      {werewolf}")
        taunts = p.get("taunts") or []
        if taunts:
            lines.append("      taunted with " + ", ".join(
                f"{t.get('name', '')} ×{t.get('count', 0)}" for t in taunts))
        sets = _sets_text(p)
        if sets:
            lines.append(f"      {sets}")
    # Who opened the fight, as the pane's line under the table (issue #159)
    lines.extend(opener_text(opener_parts(entry), names))
    # And who died first, as the pane's next line (issue #169)
    first_death = first_death_text(entry, names)
    if first_death:
        lines.append(first_death)
    return "\n".join(lines)
