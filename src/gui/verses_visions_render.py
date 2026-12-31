"""
The Verses and Visions of an Infinite Archive fight, under its header on the
Fight tab and in Copy fight (issue #454; verses_visions has where they come
from).

A line for each player, the logging player's first, as the fight began:

    @me     Verse: Swift Gale · Visions: Focused Efforts ×2, Targeted Ire, +7 more
    @mate   Vision: Powerful Domain

The name is left out where the logging player's is the only line, as in a
solo run. A player with no Verse has no word about one, and a partner with
nothing at all has "none in the log": it can lack their Ice Avatar or
Werewolf Behemoth. (80 of 2,397 lines of a partner were empty outside the
side rooms.)

How many are named. In the 36 runs measured (2026-12-31) the logging player
held 5 Visions in the median fight, 13 at the 90th percentile and 25 at the
most, and the longest line would have had 535 characters. So the pane names
the SHOWN most picked, and "+7 more" stands for the rest, as it would have
in 38% of the 5,218 lines of either player; its hover names those, each with
what it does. The maintainer chose this over every name and over a count
alone (2026-12-31). Copy fight names them all, since a paste has no hover.

In a side room the game takes them away, and the one line says that rather
than "none" alone.
"""

import html

from gui.name_mask import NO_MASK
from verses_visions import VERSE, VISION

# + the player's place among the lines, a slash, and the pick's place among
# theirs, or MORE for the Visions the line leaves out
PICK_HREF = "esolog:pick/"
MORE = "more"

# How many Visions the pane names for a player
SHOWN = 6

NOTHING = "Verses and Visions: "


def _players(entry) -> list[dict]:
    return (getattr(entry, "verses_visions", None) or {}).get("players") or []


def _none(player: dict) -> str:
    """The word for a *player* who held nothing, as far as is known."""
    return "none" if player["is_local"] else "none in the log"


def _nothing_text(entry) -> str:
    """The one line of a fight in which nobody held any; '' where somebody
    did."""
    players = _players(entry)
    if any(player["picks"] for player in players):
        return ""
    if entry.verses_visions["side_room"]:
        return NOTHING + "none (side room)"
    return NOTHING + _none(min(players, key=lambda player: player["is_local"]))


def _named(players: list[dict]) -> bool:
    """Whether the lines need their players' names."""
    return len(players) > 1 or not players[0]["is_local"]


def _label(pick) -> str:
    """'Focused Efforts ×2'."""
    _kind, name, count, _text = pick
    return f"{name} ×{count}" if count > 1 else str(name)


def _line(player: dict, words) -> str:
    """'Verse: Swift Gale · Visions: Lasting Harm, Targeted Ire', the
    *player*'s picks as *words* writes those of a kind, [(place, pick), ...]."""
    picks = player["picks"]
    parts = []
    for kind, title in ((VERSE, "Verse"), (VISION, "Vision")):
        of_kind = [(place, pick) for place, pick in enumerate(picks) if pick[0] == kind]
        if of_kind:
            parts.append(f"{title}{'s' if len(of_kind) > 1 else ''}: {words(kind, of_kind)}")
    return " · ".join(parts) or _none(player)


def picks_text(entry, names=None) -> list[str]:
    """The lines of Copy fight, every pick named; [] outside the Archive, in
    a fight with no PLAYER_INFO line and on an entry built before them.
    *names*: the Hide names mask."""
    names = names or NO_MASK
    players = _players(entry)
    if not players:
        return []
    nothing = _nothing_text(entry)
    if nothing:
        return [nothing]
    named = _named(players)
    return [(f"{names.text(player['name'])}: " if named else "")
            + _line(player,
                    lambda _kind, picks: ", ".join(_label(pick) for _place, pick in picks))
            for player in players]


def picks_html(entry, color: str, base_pt: float, names=None) -> str:
    """The pane's lines, a paragraph each in *color*, the header's muted
    one; '' where picks_text has none. A pick with a text is an anchor for
    its hover in the look of plain text, as a Misfortune is."""
    names = names or NO_MASK
    players = _players(entry)
    if not players:
        return ""

    def paragraph(line: str) -> str:
        return f"<p style='margin:0;color:{color}'>{line}</p>"

    def anchor(href: str, label: str) -> str:
        return (f'<a href="{PICK_HREF}{href}" style="text-decoration:none;color:{color}">'
                f"{html.escape(label)}</a>")

    nothing = _nothing_text(entry)
    if nothing:
        return paragraph(nothing)
    named = _named(players)
    lines = []
    for at, player in enumerate(players):

        def words(kind: str, picks: list, at=at) -> str:
            shown = picks[:SHOWN] if kind == VISION else picks
            out = [anchor(f"{at}/{place}", _label(pick)) if pick[3] else html.escape(_label(pick))
                   for place, pick in shown]
            if len(picks) > len(shown):
                out.append(anchor(f"{at}/{MORE}", f"+{len(picks) - len(shown)} more"))
            return ", ".join(out)

        name = f"{names.html(player['name'], color, base_pt)}&nbsp; " if named else ""
        lines.append(paragraph(name + _line(player, words)))
    return "".join(lines)


def picks_tooltips(entry) -> dict:
    """Hover text by href: a pick's name and what it does, and for the
    "+7 more" of a line the Visions it leaves out, each with the same."""
    e = html.escape
    tips = {}
    for at, player in enumerate(_players(entry)):
        visions = 0
        rest = []
        for place, pick in enumerate(player["picks"]):
            visions += pick[0] == VISION
            text = str(pick[3])
            if visions > SHOWN:
                rest.append(f"<b>{e(_label(pick))}</b>" + (f": {e(text)}" if text else ""))
            elif text:
                tips[f"{PICK_HREF}{at}/{place}"] = f"<b>{e(_label(pick))}</b><br>{e(text)}"
        if rest:
            tips[f"{PICK_HREF}{at}/{MORE}"] = "<br>".join(rest)
    return tips
