"""
What was hitting and healing each player of a replayed fight (issue #446):
the Fight replay window's DPS or HPS, Taken and Most from columns, and the
panel of the selected player's hits and heals. No Qt.

Where it comes from. The window reads the fight's lines back from the log
(fight_reread), the hits and heals on players with them (fight_reread.Hits),
and every figure here is built from those by the death recap's own rules
(death_recap.recap_rows): a shield's absorb folded into the hit it soaked,
a pure overheal no row but summed. The abilities are named as the fight's
entry names them (its hit_abilities), a source as the fight's unit table
does. So at a death the panel is the fight's death recap, row for row:
scripts/check_replay_hits.py found the same rows at all 742 deaths of 14
split logs (390 fights), and the same damage taken, absorbed and healing
received over the fight for all 2,549 players.

The window. A living player's figures are over the last WINDOW_MS, ending
at the moment, both ends in. A dead player's stay at their death: the
recap's own window (its 'window_ms', the Settings value the fight was
recorded with), to the killing blow's grace after it (KILLING_BLOW_GRACE_MS),
as the death recap has them, so that the panel and the recap of one death
are the same rows. Taken is the damage that reached their health and what
shields absorbed of it, as the issue asks. Most from is the ability that
did most of it, the absorbs counted in; a shield's absorb whose hit was not
logged with it is SHIELDS. Healed is the healing that reached their health,
by how many units (told apart by unit id, not by name: two players
who both read 'anon' are two), and the overheal's share of all the healing, the pure
overheals counted in. All damage counts, a boss's and an add's alike.

HPS. A healer's healing done at a moment (recent_hps): the heals that
landed on players by them and their pets in the fight (BEGIN_COMBAT to
END_COMBAT), the Healing tab's own figure, over the same whole seconds as
the DPS beside it (positions_canvas.recent_dps): the last WINDOW_MS of
the fight's whole seconds over by the moment, fewer while the fight is
younger. The heals keep their own times, so a second is the fight's (from
BEGIN_COMBAT), where the DPS's is the log's. Over the whole fight the sums
are the Healing tab's to the point: scripts/check_replay_hits.py, 2,540
players of the 390 fights (companions have no Healing tab figure).
"""

from __future__ import annotations

from bisect import bisect_left
from typing import NamedTuple

from death_recap import (
    HEAL_RESULTS,
    KILLING_BLOW_GRACE_MS,
    LEGACY_WINDOW_MS,
    recap_rows,
)
from fight_locator import PET
from fight_reread import FIGHT, HIT_RESULTS, PLAYER_KINDS

# A living player's window: the DPS's five seconds (positions_canvas.RATE_WINDOW_S)
WINDOW_MS = 5_000
# Most from for an absorb whose hit was not logged beside it
SHIELDS = "Absorbed by shields"
_HEALS = frozenset(code for code, name in enumerate(HIT_RESULTS) if name in HEAL_RESULTS)


class Window(NamedTuple):
    """The hits and heals on one player in a window: *rows* as a death
    recap's (death_recap.recap_rows), oldest first, each timed from
    *end_ms* (ms since BEGIN_LOG); *overheal* the window's, the pure
    overheals in; *length_ms*; *death* the fight's recap when the window
    is a death's; *healers* how many units healed them in it, by unit id."""
    rows: list
    overheal: int
    end_ms: int
    length_ms: int
    death: dict | None = None
    healers: int = 0


class Source(NamedTuple):
    """One ability's part of what hit a player in a window."""
    ability: str
    icon: str
    reached: int     # what reached their health
    absorbed: int    # what shields absorbed of it
    hits: int

    @property
    def whole(self) -> int:
        return self.reached + self.absorbed


class Totals(NamedTuple):
    """A window's sums: *taken*, what hit the player, absorbs in; *sources*
    by ability, the most first; *healed* and the number of *healers*;
    *overheal*; the window's *length_ms*."""
    taken: int
    sources: tuple
    healed: int
    healers: int
    overheal: int
    length_ms: int = WINDOW_MS

    def most(self) -> Source | None:
        return self.sources[0] if self.sources else None

    def overheal_share(self) -> float | None:
        """The overheal's share of all the healing, None with none."""
        whole = self.healed + self.overheal
        return self.overheal / whole if whole else None


def totals_of(window: Window) -> Totals:
    """The sums of *window* (see the module)."""
    by: dict = {}
    healed = 0
    for row in window.rows:
        kind = row["kind"]
        if kind == "damage":
            key = (row["ability"], row["icon"])
            reached, absorbed = row["amount"], row["absorbed"]
        elif kind == "absorbed":
            key, reached, absorbed = (SHIELDS, ""), 0, row["amount"]
        elif kind == "heal":
            healed += row["amount"]
            continue
        else:
            continue
        if reached + absorbed <= 0:
            continue
        was = by.get(key, (0, 0, 0))
        by[key] = (was[0] + reached, was[1] + absorbed, was[2] + 1)
    sources = sorted((Source(name, icon, *sums) for (name, icon), sums in by.items()),
                     key=lambda s: (-s.whole, s.ability))
    return Totals(sum(s.whole for s in sources), tuple(sources), healed, window.healers,
                  window.overheal, window.length_ms)


class FightHits:
    """A fight's hits on players, read for any player and moment. Built when
    a fight's states come, on the UI thread: it indexes the heals by
    healer. Over 69 12-player boss fights of five trial splits, that took
    0.8 ms at the median and 12.5 ms at most (47,364 hits), and a moment's
    figures for every player 0.3 ms at the median, 1.7 at most."""

    def __init__(self, states, entry=None):
        self.states = states
        locator = states.locator
        self.start_ms = locator.start_ms
        self._hits = states.hits
        units = locator.units
        # A key names a player's row first: a non-player's key is its unit
        # id, which the game may have handed to a player's record id too
        self._row_of: dict = {}
        for players in (True, False):
            for index, unit in enumerate(units):
                if (unit.kind in PLAYER_KINDS) == players:
                    self._row_of.setdefault(unit.key, index)
        self._heals = self._heals_by_healer(units)
        self.bind(entry)

    def bind(self, entry) -> None:
        """The fight entry's names of the abilities and its death recaps,
        as it has them now (the engine may add names in the fight's tail)."""
        self._names = dict(getattr(entry, "hit_abilities", None) or {})
        self._recaps = {}
        for recap in getattr(entry, "death_recaps", None) or ():
            moment = self.start_ms + int(recap.get("time_ms") or 0)
            self._recaps[(str(recap.get("unit_id") or ""), moment)] = recap

    def _heals_by_healer(self, units) -> dict:
        """Each player row's heals on players in the fight, their pets' in:
        row -> (times, ms into the fight, sorted; running totals, one
        longer)."""
        hits = self._hits
        if hits is None or not len(hits):
            return {}
        owner = {index: self._row_of.get(unit.owner) for index, unit in enumerate(units)
                 if unit.kind == PET}
        t, part, result, hit, source = (hits.column(name)
                                        for name in ("t", "part", "result", "hit", "source_row"))
        found: dict = {}
        for k in range(len(hits)):
            if part[k] == FIGHT and result[k] in _HEALS and hit[k]:
                healer = owner.get(source[k])
                found.setdefault(source[k] if healer is None else healer, []).append(
                    (t[k] - self.start_ms, hit[k]))
        out = {}
        for row, heals in found.items():
            heals.sort(key=lambda pair: pair[0])
            before = [0]
            for _at, amount in heals:
                before.append(before[-1] + amount)
            out[row] = ([at for at, _amount in heals], before)
        return out

    def ability(self, ability_id: str) -> tuple[str, str]:
        """(name, icon stem) as the fight's entry names it."""
        return self._names.get(str(ability_id)) or (f"Ability {ability_id}", "")

    def unit_name(self, unit_id: str, at_ms: int) -> str:
        """A source's name as the unit table has it at *at_ms* (ms since
        BEGIN_LOG), as the death recap names its sources at the death: the
        game hands a unit id on, to an add that comes later; failing that,
        the last unit with the id. '' for no unit (the environment, a fall)
        or one it does not name. Unmasked."""
        unit_id = str(unit_id)
        if unit_id == "0":
            return ""
        track = self.states.track_of(unit_id, at_ms) or self.states.track_of(unit_id)
        unit = track.unit if track is not None else None
        return str(unit.name or "") if unit is not None else ""

    def recap_of(self, key: str, moment_ms: int) -> dict | None:
        """The fight's death recap of the player *key* at *moment_ms*."""
        return self._recaps.get((key, moment_ms))

    def window(self, key: str, t_ms: int, died_ms: int | None = None) -> Window | None:
        """The hits and heals on the player *key*: the WINDOW_MS ending at
        *t_ms*, or, for a death at *died_ms*, the death's own window (see
        the module); None for a unit with no row in the fight's table."""
        row = self._row_of.get(key)
        if row is None or self._hits is None:
            return None
        death = None
        if died_ms is not None:
            death = self.recap_of(key, died_ms)
            length = int((death or {}).get("window_ms") or LEGACY_WINDOW_MS)
            end, last = died_ms, died_ms + KILLING_BLOW_GRACE_MS
        else:
            length, end, last = WINDOW_MS, t_ms, t_ms
        events = self._hits.events(row, end - length, last)
        names: dict = {}

        def name_of(unit_id: str) -> str:
            if unit_id not in names:
                names[unit_id] = self.unit_name(unit_id, end)
            return names[unit_id]

        rows = recap_rows(events, end, name_of, self.ability)
        heals = [event for event in events if event[1] in HEAL_RESULTS]
        overheal = sum(int(event[3]) for event in heals)
        healers = {event[6] for event in heals if event[2] != "0" and event[6] != "0"}
        return Window(rows, overheal, end, length, death, len(healers))

    def recent_hps(self, key: str, into_ms: int) -> float | None:
        """The healing done by the player *key* and their pets at *into_ms*
        into the fight: over the last WINDOW_MS of the fight's whole
        seconds over by then, per second (see the module). None before the
        first whole second or for a unit with no row."""
        row = self._row_of.get(key)
        if row is None or into_ms < 1000:
            return None
        whole = int(into_ms) // 1000
        span = min(WINDOW_MS // 1000, whole)
        times, before = self._heals.get(row, ((), [0]))
        lo = bisect_left(times, (whole - span) * 1000)
        hi = bisect_left(times, whole * 1000)
        return (before[hi] - before[lo]) / span
