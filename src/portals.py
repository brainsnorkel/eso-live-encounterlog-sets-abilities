"""
The effects that say a unit is in a boss's portal, by ability id (issue #568).

A portal here is a second world on the same ground. The log keeps those
inside on the same map, among the places of those outside, and gives no
height, so a view that shows places alone has the two groups stand among each
other, though neither can see or hit what the other fights. What tells them
apart is an effect each player inside has. A portal more is a line more here.

What is in the table, measured on the maintainer's logs (2026-12-30), with
the reader that uses it (fight_reread):

Z'Maja, Cloudrest, *Shadow World* twice. 108045 is on those who walk in, up to
five at a time, and some 40 s long. 104620 is on the player she takes down
herself, at times on a second, for 2 to 67 s. They are never on one player at
once. Over eight logs the players with either dealt 5,785 hits to what is
inside and 6 to anything else, 4 of them to her, while the others dealt some
287,000 outside and 7 to what is inside. They stood some 20 m from the others'
middle, on a platform of 40 m to each side.

Nahviintaas, Sunspire, *Time Breach* (121216): three players for some 80 s. In
one evening's 15 pulls 19,698 hits on what is inside and 12 on what is not, all
in the first quarter of a second. Some 10 m from the others' middle.

What was looked at and left out. Over 141 logs of all fifteen trials an
effect was sought whose holders hit other enemies than the rest did at the
time. The others of that kind have their players somewhere else on the map,
where a view shows them apart as it is: Carrion Portal (Ossein Cage, some
65 m), Infestation at the Reef Heart (Dreadsail Reef, some 60 m), the light and
the dark side of Count Ryelaz and Zilyesset (Lucent Citadel, some 43 m) and
Attuned (Ansuul, some 40 m). Lord Falgravn's lowest floor, where the fight
takes a player alone, has no effect that says so.

When a player is inside. From the effect's gain to its fade. Each of 430 stays
in Cloudrest had its fade, at the player's death too, and 453 of 458 in
Sunspire: the other five were of a group that left the trial after its kill.
None is written for a player who leaves, and the reader ends the stay there.
The log writes some gains twice in one millisecond (45 of 475 in Cloudrest),
which look like gains that never fade when they are counted and are not. A fade
with no gain before it is of a stay that began before the lines read, and one
with no fade lasts to their end.

What else is inside. The log does not say it of an enemy, and those of one name
can be in both worlds, as Z'Maja's Yaghra are. The hits tell them apart
(fight_reread).
"""

# ability id: whose portal
PORTALS = {
    108045: "Z'Maja",       # Shadow World, walked in
    104620: "Z'Maja",       # Shadow World, taken down by her
    121216: "Nahviintaas",  # Time Breach
}


def stays(events: list, first_ms: int, last_ms: int) -> tuple:
    """((from, to), ...), when a unit was inside, from the first ms to the
    one it was out again, by its *events*: (time, whether the effect is on it)
    in file order, a gain or an update being on. *first_ms* and *last_ms*: the
    range the lines are of."""
    out, since = [], None
    for at, (t, on) in enumerate(events):
        if on:
            since = t if since is None else since
        elif since is not None or at == 0:
            out.append((first_ms if since is None else since, t))
            since = None
    if since is not None:
        out.append((since, last_ms))
    return tuple(out)


def on_after(events, count: int) -> bool:
    """Whether a unit with these *events* (as in stays) was inside once
    *count* of them were read: before the first, if that is a fade."""
    if count:
        return events[count - 1][1]
    return bool(events) and not events[0][1]
