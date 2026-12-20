"""
The fights of one instance, as the fight list groups them (issue #129),
in one place with no Qt: gui.fight_list draws them as blocks, the engine
reads the newest one for the pulls' 'Cut' and 'group went on'
(pull_outcome.mark_context), and the session recap writes one per block
(session_recap). gui.fight_list's docstring has the design.

A new block starts at a fight in another zone or at another difficulty
than the fight before, or at the first fight after a completed run, even
in the same zone. The zone is told by its id (a solo dungeon shares its
name with the group dungeon) and by its name only when the entry has none.
"""

DIFFICULTY_NAMES = {"VETERAN": "Veteran", "NORMAL": "Normal"}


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


def starts_block(previous, entry) -> bool:
    """Whether *entry* opens a block after *previous* (None: the first)."""
    return (previous is None or block_key(previous) != block_key(entry)
            or bool(getattr(previous, "trial_result", None)))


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


def listed_key(entry) -> tuple | None:
    """What makes a fight delivered twice one fight (issue #486): its
    session's BEGIN_LOG time in Unix ms and its BEGIN_COMBAT's ms after
    that, from its locator; None for an entry without them (a test's, a
    session whose BEGIN_LOG was never read), which is never refused.

    The engine worker sends the window no fight it has sent under this key
    (gui.engine_worker.SignalListener). The engine no longer reads a log
    twice when the file goes away and comes back or is cut short
    (LogFileMonitor.holds_its_session), and this is the guard behind that,
    for any other way the same lines reach the engine again. It is the
    worker's, not the window's: the window also takes fights built by other
    means (the tests', made from one split again and again), and only the
    engine can send one twice. A Settings restart starts the set afresh, as
    the window's list. Unlike fight_key, which is to the second and counts
    the fights before it, this key is exact and needs no count. On the
    full replay set (2026-12-21: 439 logs, 10,252 fights) no two fights of
    a log share it, so it hides no real fight."""
    locator = getattr(entry, "locator", None)
    epoch = getattr(locator, "session_epoch_ms", None)
    if epoch is None:
        return None
    return epoch, getattr(locator, "start_ms", None)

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
    def start(fight):
        return (str(getattr(fight, "timestamp", "") or ""),
                str(getattr(fight, "zone_id", "") or ""))
    first = start(entry)
    return first + (sum(1 for fight in earlier if start(fight) == first),)
