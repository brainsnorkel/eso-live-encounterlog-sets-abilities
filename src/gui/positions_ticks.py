"""
The ticked units of the positions window (issue #302): the players, bosses
and adds the reader follows, each drawn with its trail in a colour of its
own and its name beside its mark, paused or played.

Design: A tick is kept by name, not by unit: a player's as the fight names
them, a boss's or an add's name. A unit's id is the fight's own, and the
ticks are saved in the settings and last from one start of the app to the
next (decided for #302), so the two tanks ticked on one pull are ticked on
the next, and a boss the game removes and adds again (Z'Maja between her
phases, three units in one pull) stays ticked through all of them. The
cost is that every add of a ticked name is ticked: tick one Reef Guardian
and each of them has a trail. A boss and an add share the one kind of
name, so a ticked boss's add of the same name is ticked with it (Lord
Falgravn is both in his fight). A player the log gives no name (the engine's
'anon') and a unit with no name cannot be ticked: the name would tick
others too.

An anonymous group member with a letter (anon_names, issue #308) can be:
anon-a is one player. The letter is theirs for the logging session only,
so the tick is kept with the session's stamp, follows them through its
zones and fights, and is never written to the settings, where it would
tick whoever is anon-a another night (decided for #308). It lasts the app
run. A fight listed while they were the session's only anonymous member
names them 'anon', and there they have no checkbox.

Which units. Players and bosses, the rows the table has; and any add the
reader picks on the picture, which has a row while it is selected and
keeps it once ticked. The log marks a boss and nothing between a boss and
an add, so no rule here guesses what a miniboss is (decided for #302).
Pets, companions and the units the log never announced are not ticked.

Colours. Each ticked name in a fight takes a slot, and a slot a hue of the
DPS graph's set (gui.dps_graph: eight hues, or Settings' colour-blind
seven), so the picture and the graph speak one palette. A name keeps its
slot for the app run where it can: unticking one leaves the others'
colours alone, and the next tick takes the lowest slot free among the
names in the fight shown. Two names that meet in a later fight with the
same slot are told apart again, the earlier tick keeping its own.

A second stroke, never dashes. The DPS graph tells lines of one hue apart
by their dashes. A trail's dashes and dots already say that the log said
nothing of the unit for a while (#246), so here the second stroke is a
double line, the trail drawn again down its middle in the canvas's own
colour: past the hues a slot repeats its hue doubled, and with the
colour-blind set every second slot is doubled, so two neighbours differ in
shape as well as hue (seven hues and two strokes: no two of the first 14
alike). Hue is never the only cue: each ticked unit's name stands beside
its mark, where its trail ends, with a bar of the trail's colour, and its
row's picture in the table has it. That matters for the default set: as
lines on the canvas three of its hues are under 3:1 in the light theme
(amber 2.2, pink 2.7, teal 2.8 on white) and one in the dark (green 2.8),
as they are on the graph; the colour-blind set's are all 3:1 or more. A
trail keeps that on a grey map, where it lies on an edge of the bare
surface (positions_canvas.EDGE_PX).

It holds no Qt object but the colours it hands out, and no reference to
the window.
"""

from __future__ import annotations

from itertools import count
from typing import NamedTuple

from PySide6.QtGui import QColor

from anon_names import has_letter, is_anon
from gui.dps_graph import COLORBLIND_SERIES_COLORS, SERIES_COLORS, series_color
from gui.positions_canvas import MARK_ADD, MARK_BOSS, MARK_LOOSE, MARK_PLAYER

# The two kinds of name a tick is kept by, and the settings' key they are
# saved under ({"players": [...], "enemies": [...]}, each in tick order)
PLAYERS, ENEMIES = "players", "enemies"
CONFIG_KEY = "positions.ticked"
# Names kept of each kind; past it the oldest tick is dropped: the file
# holds them for good, and a reader who ticks someone new each week would
# otherwise grow it without end
KEPT = 200

_KINDS = {MARK_PLAYER: PLAYERS, MARK_LOOSE: PLAYERS, MARK_BOSS: ENEMIES, MARK_ADD: ENEMIES}


class Follow(NamedTuple):
    """How a ticked unit is drawn: its trail's and its label bar's
    *colour*, whether the trail is the *double* stroke, and its *slot*."""
    colour: QColor
    double: bool
    slot: int


def identity(unit, session: str = "") -> tuple | None:
    """What a tick of *unit* (a positions_canvas.UnitAt) is kept by: (kind,
    name), and for an anonymous member with a letter (kind, name,
    *session*), the stamp of the fight's logging session; None for a unit
    that cannot be ticked (see the module)."""
    kind = _KINDS.get(unit.mark)
    name = str(unit.name or "").strip()
    if kind is None or not name:
        return None
    if kind == PLAYERS and is_anon(name):
        return (kind, name, str(session or "")) if has_letter(name) else None
    return kind, name


def saved(ident: tuple) -> bool:
    """Whether a tick kept by *ident* goes to the settings: every one but
    an anonymous member's, which is the logging session's."""
    return len(ident) == 2


def hues(dark: bool, colorblind: bool) -> int:
    """How many hues the set in force has."""
    return len((COLORBLIND_SERIES_COLORS if colorblind else SERIES_COLORS)[bool(dark)])


def follow_of(slot: int, dark: bool, colorblind: bool = False) -> Follow:
    """The colour and stroke of *slot* (see the module): the set's hues in
    turn; doubled past them, or at every second slot of the colour-blind
    set."""
    if colorblind:
        double = slot % 2 == 1
    else:
        double = (slot // hues(dark, False)) % 2 == 1
    return Follow(series_color(slot, dark, colorblind), double, slot)


def assign_slots(present, slots: dict) -> dict:
    """Each of *present* (the ticked identities of a fight, in tick order)
    with a slot none of the others has: its own of *slots* when that is
    free, the earlier tick winning a clash, else the lowest free. *slots*
    is brought up to date with what was given. A name given twice (two
    adds of it) is one."""
    taken: set = set()
    out: dict = {}
    for ident in present:
        slot = slots.get(ident)
        if slot is not None and slot not in taken:
            out[ident] = slot
            taken.add(slot)
    for ident in present:
        if ident in out:
            continue
        slot = next(n for n in count() if n not in taken)
        out[ident] = slots[ident] = slot
        taken.add(slot)
    return out


def _names(value) -> list:
    """A stored list of names as one: strings only, no blanks, each once."""
    if not isinstance(value, (list, tuple)):
        return []
    return list(dict.fromkeys(name.strip() for name in value
                              if isinstance(name, str) and name.strip()))


class Ticks:
    """The ticked names, in the order they were ticked, and the slots they
    hold for the app run. *session* is the stamp of the logging session of
    the fight shown, which the window sets: an anonymous member's tick is
    kept with it."""

    def __init__(self, players=(), enemies=()):
        self._order = ([(PLAYERS, name) for name in _names(players)]
                       + [(ENEMIES, name) for name in _names(enemies)])
        self._set = set(self._order)
        self._slots: dict = {}
        self.session = ""

    @classmethod
    def from_config(cls, stored) -> Ticks:
        """From the settings' value; anything else than its shape is no
        ticks, and a damaged list keeps the names it can read."""
        stored = stored if isinstance(stored, dict) else {}
        return cls(stored.get(PLAYERS), stored.get(ENEMIES))

    def to_config(self) -> dict:
        """The settings' value: each kind's names in tick order, the
        newest KEPT of them; never an anonymous member's (saved)."""
        return {kind: [ident[1] for ident in self._order
                       if ident[0] == kind and saved(ident)][-KEPT:]
                for kind in (PLAYERS, ENEMIES)}

    def __len__(self) -> int:
        return len(self._order)

    def has(self, unit) -> bool:
        """Whether *unit* is ticked."""
        return identity(unit, self.session) in self._set

    def set(self, unit, on: bool) -> bool:
        """Tick or untick *unit*; whether anything changed. A unit that
        cannot be ticked changes nothing."""
        ident = identity(unit, self.session)
        if ident is None or (ident in self._set) == bool(on):
            return False
        if on:
            self._order.append(ident)
            self._set.add(ident)
            self._trim()
        else:
            self._order.remove(ident)
            self._set.discard(ident)
            self._slots.pop(ident, None)
        return True

    def clear(self, units) -> bool:
        """Untick every one of *units*; whether anything changed."""
        changed = False
        for unit in units:
            changed = self.set(unit, False) or changed
        return changed

    def _trim(self) -> None:
        """No more than KEPT saved names of a kind: the oldest go."""
        for kind in (PLAYERS, ENEMIES):
            kept = [ident for ident in self._order if ident[0] == kind and saved(ident)]
            over = len(kept) - KEPT
            while over > 0:
                gone = kept.pop(0)
                self._order.remove(gone)
                self._set.discard(gone)
                self._slots.pop(gone, None)
                over -= 1

    def enemy_names(self) -> frozenset:
        """The ticked bosses' and adds' names."""
        return frozenset(ident[1] for ident in self._order if ident[0] == ENEMIES)

    def followed(self, units, dark: bool, colorblind: bool = False) -> dict:
        """Selection key -> Follow for each ticked one of *units* (every
        unit of the fight at the moment, so a name's slot does not move
        while its units come and go): one colour a name, the names' slots
        told apart (assign_slots)."""
        idents = {}
        for unit in units:
            ident = identity(unit, self.session)
            if ident in self._set:
                idents[unit.key] = ident
        if not idents:
            return {}
        present = set(idents.values())
        slots = assign_slots([ident for ident in self._order if ident in present], self._slots)
        styles = {ident: follow_of(slot, dark, colorblind) for ident, slot in slots.items()}
        return {key: styles[ident] for key, ident in idents.items()}
