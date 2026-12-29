"""
The fights of one instance, as the fight list groups them (issue #129),
in one place with no Qt: gui.fight_list draws them as blocks, the engine
reads the newest one for the pulls' 'Cut' and 'group went on'
(pull_outcome.mark_context), and the session recap writes one per block
(session_recap). gui.fight_list's docstring has the design.

A new block starts at a fight in another zone or at another difficulty
than the fight before, at the first fight after a completed run, even in
the same zone, or at a fight in another run of the trial. The zone is told
by its id (a solo dungeon shares its name with the group dungeon) and by
its name only when the entry has none.

A new instance of the same trial: a group that starts again after a death
leaves and comes back into a new instance, in the same zone, at the same
difficulty and with no run completed, and its evening was one block. The
log does tell the instances apart, by the run's start in Unix ms, which the
engine keeps on each fight (FightHistoryEntry.trial_run):

    TRIAL_INIT,12,F,F,0,0,F,0               entering an instance not begun
    BEGIN_TRIAL,12,1797936463843            its timer starts
    TRIAL_INIT,12,T,F,1797936463843,0,F,0   back into it, or a new session

Measured on the maintainer's splits (2026-12-29, 422 sessions with 245 runs
of 17 trials and arenas). All 5,127 veteran fights in them came after a line
that gave their run's start. Of the neighbouring fights in one trial with a
zone change or a new session between them and no completed run, 35 pairs had
two different starts, 25 of them in one session, on four Sunspire evenings:
new instances, which were one block. The other 10 pairs, a relog or the log
turned off and on, had the same start to the millisecond, their fights up to
949 s apart: they stay one block. No pair had a start on one side only, and
two such fights are not parted.

A normal trial and a dungeon write none of these lines, so two visits in a
row there are one block still, a new instance or not: 47 such pairs in the
same splits, all in dungeons, 20 of them in one session. What else their
lines show of a new instance has not been looked into.
"""

from datetime import datetime

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DIFFICULTY_NAMES = {"VETERAN": "Veteran", "NORMAL": "Normal"}


def start(entry) -> datetime | None:
    """The fight's start as the list shows it: local wall-clock time, with
    no zone to name; None for a fight fought before the log gave the time.
    The session recap, the Instance tab and the evening's count of pulls
    (evening_pulls) read it."""
    try:
        return datetime.strptime(str(entry.timestamp), TIME_FORMAT)  # noqa: DTZ007
    except (TypeError, ValueError):
        return None


def difficulty_of(entry) -> str:
    """'VETERAN', 'NORMAL' or '' (an entry from before the difficulty was
    kept reads its old is_vet)."""
    difficulty = str(getattr(entry, "difficulty", "") or "").upper()
    if not difficulty and getattr(entry, "is_vet", False):
        difficulty = "VETERAN"
    return difficulty


def block_key(entry) -> tuple:
    """What fights of one block share: the zone and its difficulty."""
    zone = str(getattr(entry, "zone_id", "") or "") or str(entry.zone_name or "")
    return zone, difficulty_of(entry)


def other_run(previous, entry) -> bool:
    """Whether the two fights are known to be in different runs of a trial,
    and so in different instances of it (see the module)."""
    before, now = (getattr(fight, "trial_run", "") for fight in (previous, entry))
    return bool(before and now and before != now)


def starts_block(previous, entry) -> bool:
    """Whether *entry* opens a block after *previous* (None: the first)."""
    return (previous is None or block_key(previous) != block_key(entry)
            or bool(getattr(previous, "trial_result", None))
            or other_run(previous, entry))


def header_text(entry) -> str:
    """'Sunspire · Veteran'; the name alone for a zone without one."""
    zone = entry.zone_name or "Unknown"
    difficulty = DIFFICULTY_NAMES.get(difficulty_of(entry))
    return f"{zone} · {difficulty}" if difficulty else zone


def blocks(entries) -> list:
    """*entries* in their blocks, in order."""
    out, previous = [], None
    for entry in entries:
        if starts_block(previous, entry):
            out.append([])
        out[-1].append(entry)
        previous = entry
    return out


def last_block(entries) -> list:
    """The newest block of *entries*, read back from the end."""
    out = []
    for entry in reversed(entries):
        if out and starts_block(entry, out[-1]):
            break
        out.append(entry)
    out.reverse()
    return out


def fight_key(entry, earlier=()) -> tuple:
    """What makes two entries one fight when the same log is read again,
    as a Settings replay reads it (issue #196): the log's time of the
    fight's start, to the second, the zone's id, and how many of the
    fights listed before it (*earlier*) share those two, since a fight
    over in under a second shares them with the next one. A replay reads
    the log's latest logging session again, in its order
    (LogFileMonitor._load_latest_session), and builds new entries for
    its fights, so the key finds a fight of that session again; a fight
    of an earlier session the app tailed is not read again. Of the
    settings that replay the session only the log path changes which
    fights those are: the split files, the tracked effects, the companion
    accrual and the death recap window change what a fight holds, never
    when and where it began. Nor does an update in place: a fight the game
    cut in two keeps its first part's start, while its boss, the most
    damaged hostile, can change, and with it whether it has a pull; so
    neither the boss nor the pull's start (fight_index.line_key) is in
    the key, which then matches as the fight arrives. The zone id is ''
    on an entry from before it was kept."""
    def began(fight):
        return (str(getattr(fight, "timestamp", "") or ""),
                str(getattr(fight, "zone_id", "") or ""))
    first = began(entry)
    return first + (sum(1 for fight in earlier if began(fight) == first),)
