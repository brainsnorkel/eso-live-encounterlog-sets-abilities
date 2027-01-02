"""Which effects a player kept through their death, by what the log says later (version 0.8, issue #680).

The game writes a FADED at a player's death for some of what they had. What it writes no line for is of two kinds: effects
that ended there all the same, and effects that went on (a potion's buffs, a set's permanent Minor Slayer). No line at the
death tells them apart. The next line that names the copy (one unit, ability id and caster) does:

  FADED                 it still stood: it outlasted the death
  a PLAYER_INFO that lists the ability     the same
  GAINED or UPDATED     it had gone: the copy ended at the death
  none before the player's unit goes       nothing says it stood, so it is taken as ended

Until version 0.7 the scan ended everything at the death, so a buff that stood read as off until its next line, and that line
as the moment it came on: a false pair with a factor of 1.

UPDATED is the doubtful sign. The game writes it for a copy that a caster renews, but also as the first line of a new copy.
probe/signs.py asks the hits: of 165 pairs of hits between a death and an UPDATED, 34% behave as if the effect had gone (44%
where another copy came first), and chance gives 21%. So in a fifth to a third of those stretches it had gone, and for Minor
Force 61746 in half. For FADED and for a PLAYER_INFO the share is what chance gives. A sign that is wrong that often proves
nothing, so the copy is taken as ended there, as in version 0.7.

A copy that only a PLAYER_INFO names (listed()) goes by the same rule, except that any caster's line for that ability on that
unit speaks for it, since nobody says whose it is.

A death counts from the first line of a later millisecond, because the killing hit is written after the DIED line.
scan.py, instances_all.py and rule_cover.py ask outlasting() before their own pass over the same file.
"""
DEATHS = {b"DIED", b"DIED_XP", b"KILLING_BLOW"}
BARE = b"@?"                    # the caster of a copy that only a PLAYER_INFO names


def listed(raw, start):
    """The ability ids a PLAYER_INFO line lists as standing on the player; *start*: where its first bracket opens."""
    return [x for x in raw[start + 1:raw.find(b"]", start)].split(b",") if x]


def outlasting(path, follow):
    """{(session, unit id, ms of the death line): the copies (b"ability@caster") that stood on through it}.

    follow(ability id, name) says whether an ability is followed on players. Units, ids and times are as the log writes
    them (bytes, bytes, int); a session is counted by its BEGIN_LOG line, from 0."""
    import csv
    import io
    wanted = set()
    session = -1
    players = {}                # player unit id -> {copy that stands, or stood at the last death with no line since}
    present = set()             # every unit's id
    unsettled = {}              # (unit, copy) -> [the deaths it was open at, no line of it since]
    dying = {}                  # unit -> ms of its death line, until a later millisecond
    kept = {}

    def stood(uid, copy):
        for death in unsettled.pop((uid, copy), ()):
            kept.setdefault(death, set()).add(copy)

    def forget(uid):
        for copy in players.pop(uid, ()):
            unsettled.pop((uid, copy), None)
        dying.pop(uid, None)

    with open(path, "rb") as f:
        for raw in f:
            c1 = raw.find(b",")
            c2 = raw.find(b",", c1 + 1)
            typ = raw[c1 + 1:c2] if c2 > 0 else raw[c1 + 1:].rstrip()
            if dying:
                ms = int(raw[:c1])
                for uid, t in list(dying.items()):
                    if t < ms:
                        del dying[uid]
                        for copy in players.get(uid, ()):
                            unsettled.setdefault((uid, copy), []).append((session, uid, t))
            if typ == b"EFFECT_CHANGED":
                p = raw.split(b",", 17)
                if len(p) < 17 or p[5] not in wanted:
                    continue
                uid = p[16].rstrip()
                if uid == b"*":
                    uid = p[6]
                copies = players.get(uid)
                if copies is None:
                    continue
                copy = p[5] + b"@" + p[6]
                bare = p[5] + BARE
                if bare in copies:                # what only a build line named ends at any caster's line
                    if p[2] == b"FADED":
                        stood(uid, bare)
                    else:
                        unsettled.pop((uid, bare), None)
                    copies.discard(bare)
                if p[2] == b"FADED":
                    ended = [copy] if copy in copies else []
                    if not ended and p[6] == b"0":          # the caster's unit has gone: the line cannot name it
                        ended = [c for c in copies if c.startswith(p[5] + b"@") and c.split(b"@")[1] not in present]
                    for c in ended:
                        stood(uid, c)
                        copies.discard(c)
                else:
                    unsettled.pop((uid, copy), None)
                    copies.add(copy)
            elif typ == b"COMBAT_EVENT":
                if raw[c2 + 1:raw.find(b",", c2 + 1)] in DEATHS:
                    p = raw.rstrip().split(b",")
                    dead = p[19] if len(p) > 19 and p[19] != b"*" else p[9]
                    if dead in players and dead not in dying:
                        dying[dead] = int(p[0])
            elif typ == b"PLAYER_INFO":
                c3 = raw.find(b",", c2 + 1)
                uid = raw[c2 + 1:c3]
                copies = players.get(uid)
                if copies is None:
                    continue
                here = {x for x in listed(raw, c3 + 1) if x in wanted}
                for copy in list(copies):
                    aid, by = copy.split(b"@")
                    if aid in here:
                        # a copy a death has left unsettled still stood, and so did one no death has touched
                        stood(uid, copy)
                    elif by == b"?":
                        unsettled.pop((uid, copy), None)
                        copies.discard(copy)
                have = {c.split(b"@")[0] for c in copies}
                copies.update(x + BARE for x in here - have)
            elif typ == b"ABILITY_INFO":
                row = next(csv.reader(io.StringIO(raw.decode("utf-8", "replace"))))
                if follow(row[2].encode(), row[3]):
                    wanted.add(row[2].encode())
            elif typ == b"UNIT_ADDED":
                p = raw.split(b",", 4)
                forget(p[2])
                present.add(p[2])
                if p[3] == b"PLAYER":
                    players[p[2]] = set()
            elif typ == b"UNIT_REMOVED":
                uid = raw[c2 + 1:].strip()
                forget(uid)
                present.discard(uid)
            elif typ == b"ZONE_CHANGED":
                present.intersection_update(players)       # as scan.py: every unit but the players goes
            elif typ == b"BEGIN_LOG":
                session += 1
                players.clear()
                present.clear()
                unsettled.clear()
                dying.clear()
    return kept
