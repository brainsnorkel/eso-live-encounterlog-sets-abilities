"""
Letters for the players the log gives no name (issue #308): anon-a, anon-b.

Design: a player the log adds with neither a name nor a handle is ``anon``
in every part of the app, and a group often has several, who all read the
same. An anonymous member of the logging player's group is told from the
others by a letter, ``anon-a``, ``anon-b``, that stays theirs for the
logging session, so one of them can be followed from the fight table to a
death, the DPS graph, the positions window and a copied fight.

What the log gives (surveyed 2026-12-06 over the 405 distinct split logs
and two full logs of 59 logging sessions):

- 4,718 UNIT_ADDED lines of a PLAYER with no name and no handle, in 308 of
  the logs. Every one has character id 0, and none a playerPerSessionId of
  0. 989 of them are grouped with the logging player
  (isGroupedWithLocalPlayer); the rest are strangers nearby, up to 86 in
  one visit to a zone.
- The playerPerSessionId is the player's for the whole BEGIN_LOG session,
  in every zone, while unit ids are handed out afresh in each. In the full
  logs no handle was added under two of them and none of them had two
  handles (640 named players); no anonymous one changed its class or race
  (408 in the full logs, every one in the splits); and 35 of the 99
  anonymous group members were seen grouped in a second zone. So the id
  says who an anonymous player is from zone to zone, which their unit id
  cannot. A new BEGIN_LOG numbers the players anew, and nothing ties an
  anonymous player to who they were before it.
- Replayed, the 303 of those logs with a fight hold 6,051 fights: 4,084
  with an anonymous row, 2,629 with two or more, and 666 with two of one
  role and class, which no page could tell apart. Each of the 11,221
  anonymous rows is of a player the log showed grouped. A session never
  had more than 11 anonymous players with a row, a fight never more than
  10.
- No UNIT_CHANGED named an anonymous player (588 of them on one); the
  engine still takes the name when one does (presence.py, rule 6), and the
  player then reads as their handle.
- 34 of 1,014 anonymous group members (counted per visit to a zone) came
  back on a new unit id in the zone, one of them while a combat ran. They
  have their letter again, and a row of their own from their next pull,
  when the game writes their build under the new unit id; in a fight they
  come back during, the row they left stays greyed and a death of theirs
  has their letter and no row. A named player's rows are joined by the
  character id (presence.py, rule 3), which an anonymous player has none
  of. Joining theirs by the per-session id is left for later.

The rules (the maintainer's answers of 2026-12-06 to the six questions of
the issue, and two choices made here):

- Who. A player with no name and no handle whom the log shows grouped with
  the logging player, on their UNIT_ADDED or a later UNIT_CHANGED. A
  stranger stays ``anon``: letters in the order of every anonymous player
  seen would have made a group's own members anon-bk after a city.
- Which letter. The next one free when the log first shows them grouped:
  a to z, then aa, ab and on, as a spreadsheet names its columns. It is
  kept by the playerPerSessionId, so a member who leaves and comes back,
  or goes on to the next zone, has the same one; and it is never given to
  another player in the session, the member it was for having left or been
  named (a choice made here: a letter that moved would say two players
  were one).
- For how long. The logging session: a BEGIN_LOG starts the letters again
  at a. So does a reading that does not begin where the session does. A
  split log opened for review gives the letters the night gave when it holds
  the session from its start; one of a later instance (since 0.87.0,
  esolog_tail.LogSplitter) has only the members seen in it, and with a member
  gone since the first instance its anon-a can be the night's anon-b. The app
  started in the middle of a session reads from the zone it finds, with the
  same effect.
- One alone. While a session has shown one anonymous group member only,
  they are plain ``anon``; from the second on, every one of them reads
  with their letter, the first as anon-a, for the rest of the session.
  Fights listed before that keep the name they had. So the letter is kept
  from the start and shown from the second (AnonLetters.shown), and each
  row and death carries the letter kept (``anon_letter``) whether it is
  shown or not: the pages that follow a player from fight to fight, the
  Instance tab's table, a run's time dead, the DPS graph's ticks, key an
  anonymous member by the session and that letter (row_identity), through
  the change of name and through the zones.
- Companions. ``anon-a's Companion`` once the owner reads anon-a
  (companions.shown_name): the rule of #145, the owner's shown name and
  never the handle the log leaks, with the name the owner now has.
- The role and class that follow ``anon`` where the name alone picks out
  no one stay after a lettered name too: in a recap pasted elsewhere the
  class tells a reader which of the group anon-a is.
- Ticks in the positions window. A lettered member can be ticked; the tick
  is kept for the logging session and never written to the settings, where
  it would tick whoever is anon-a next time (gui.positions_ticks).
- The Hide names mask leaves ``anon`` and a lettered name as they are:
  neither names anyone.

A name is tested with is_anon, never by equality with ANON.

The name is read from the session's letters each time it is asked for
(PlayerInfo.lettered_name), never kept on the player, so a row, a death
and the positions window's units have it as it is when the fight is
listed. A name written into a record as the lines pass, an event's or a
cast's target, is the name at that moment: in the one fight of a session
where the second member is first seen grouped part-way through, the first
one's earlier events say ``anon``.

What it changed (the same logs replayed through the engine before and
after, 2026-12-06: 6,051 fights each, every one in both). With the
lettered names read as ``anon`` each fight's entry is the same, but for
two things a name decides:

- A player's damage taken lists its sources by name, so two to six
  anonymous players who each hit them were one source ``anon`` with their
  hits added up (470 rows in 113 fights; Lightning Conduit in Kyne's
  Aegis, which the log writes as one player's hit on another). Each is now
  a source of their own, and added up again they are the old figure.
- A list ordered by name where two entries tie puts them in another order
  (59 more fights: the targets of a player's healing, the healers of
  their damage taken).

9,870 of the 11,221 anonymous rows read with a letter and 1,351 are their
session's only anonymous member so far, plain ``anon`` with the letter
kept. No row is without a letter, no fight has two rows of one letter or
two of plain ``anon``, every death is named as its row, and of the 666
fights with two anonymous rows of one role and class none has two alike
any more. A session had at most 11 letters. One fight's events and casts
name a member both ways, as said above.
"""

from __future__ import annotations

import re

ANON = "anon"  # the engine's name for a player with neither handle nor name
SEPARATOR = "-"
SHOWN_FROM = 2  # anonymous group members in a session before letters are shown

_LETTERED = re.compile(re.escape(ANON + SEPARATOR) + r"([a-z]+)\Z")


def letters(index: int) -> str:
    """The letters of the *index*-th anonymous member, from 0: a to z, then
    aa, ab and on, as a spreadsheet names its columns."""
    out = ""
    number = int(index) + 1
    while number > 0:
        number, rest = divmod(number - 1, 26)
        out = chr(ord("a") + rest) + out
    return out


def lettered(letter: str) -> str:
    """The name of the anonymous member holding *letter*: 'anon-a'."""
    return f"{ANON}{SEPARATOR}{letter}"


def letter_of(name) -> str:
    """The letter in a lettered name, 'a' of 'anon-a'; '' for any other."""
    found = _LETTERED.match(name) if isinstance(name, str) else None
    return found.group(1) if found else ""


def has_letter(name) -> bool:
    """Whether *name* is an anonymous member's lettered name."""
    return bool(letter_of(name))


def is_anon(name) -> bool:
    """Whether *name* is the engine's for a player the log gives no name:
    'anon', or a lettered one."""
    return name == ANON or has_letter(name)


def row_identity(name, letter, session, unit_id):
    """Who a row or a death is from fight to fight: a named player's name;
    an anonymous member's logging session and letter kept, which follow
    them through the zones and through the change from 'anon' to their
    lettered name; and for an anonymous player with no letter (a stranger,
    or a fight listed before letters were kept) their unit id, which is
    theirs within a zone."""
    if not is_anon(name):
        return name
    if letter:
        return (ANON, str(session or ""), str(letter))
    return (ANON, str(unit_id))


class AnonLetters:
    """The letters of one logging session's anonymous group members, by
    the game's playerPerSessionId (see the module). A new logging session,
    where the game numbers its players anew, takes a new one."""

    def __init__(self):
        self._held: dict[str, str] = {}

    def held(self, session_id: str) -> str:
        """The letter kept for the player *session_id*; '' for none."""
        return self._held.get(str(session_id), "")

    def give(self, session_id: str) -> str:
        """The letter kept for the player *session_id*, the next free one
        when they had none."""
        key = str(session_id)
        letter = self._held.get(key)
        if letter is None:
            letter = self._held[key] = letters(len(self._held))
        return letter

    @property
    def shown(self) -> bool:
        """Whether the session has shown enough anonymous members for
        their letters to be read: one alone is plain 'anon'."""
        return len(self._held) >= SHOWN_FROM
