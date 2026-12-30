"""The rooms: every place in a trial where the maintainer's logs hold a boss
fight, with the way of a fight that goes through several, and where each is in
the game's world.

What a row has to say, because no file does: the square of the room, by where
the boss was fought, and the height of its floor. Some rooms lie right above
one another, and the log gives no height. How each was settled:

- by the markers of raid addons, which keep the height (addon_markers.py), for
  the rooms that have some;
- by the only surface under the fight's places, for most of the others;
- where two would do, by the group's way in before the first pull and out
  after the last: Nahviintaas is fought on the upper of two round floors that
  lie 25 m apart, and the fight's places alone fit both. The Mantikora's floor
  has the gate and the passage the group used, and the one 170 m over it has
  neither. The places outside Rakkhat's pulls all fit the walled court and not
  the roof 23 m up;
- by what stands on the floor, which players go round: the Serpent's places
  keep clear of it on this floor and 8.5% are in it on the next, and the
  Archcustodian's keep to its corridors;
- the other surface is a ceiling, seen from its lower side: the Warrior, Ozara
  and one of Kazpian's.

With these heights 97 to 100% of the places lie on the floor of every room.

A square holds the whole room, not only where players stood: the Reef
Guardian's group keeps to a quarter of a ring 180 m across, and a picture of
that quarter looked like a mistake (Chris, 2026-12-29). The game's own map
shows how far a room goes. It shows six islands round the Shaper of Flesh, and
in seven pulls players stood on five. The floor is found from where players
stood, so the sixth is given by hand (*also*).

Xoryn's hard mode is one fight from the stairs after Orphic's room to Xoryn's
chamber and out into the court behind it, and all of it is drawn: 1.3 km from
the middle of one square to the next. One picture of that would be coarser
than the grey map's walls, so it is sixteen squares, the Count's room and
Xoryn's among them. Each overlaps the next by 8 m or more and none ends in the
middle of a room. The heights were followed along the floor from those two
rooms: up 15 m to the caves on one side, and up 17 m to the passage before the
last halls on the other.

The first and the last of them were missing until #653, and players stood on
bare canvas there. No boss is hit in either: of the places at the boss 14 lie
in the two, in 44 logs. In 44 of the 45 runs in those the game moves the group
from Orphic's room to a landing after 5 to 8 seconds, and it goes down 80 m of
stairs to the terrace before the first hit on a boss. At all 34 kills the south
gate of the chamber opens and the group walks out into the court where the
trial begins. So these two rows have the places of the whole combat (*whole*):
4,892 of 45 combats on the stairs and 3,083 of 32 in the court. The others keep
those at the boss, with which their floors were found.

Both were drawn from a places file of their own: the 44 Lucent Citadel logs,
read again after #653. The file the other 72 rooms were drawn from is older and
has the places at the boss only. With it these two fail, as a room without a
place must (extract_boss_rooms.on_maps), and a run of every room ends with the
two failed. Reading all logs again mends that and changes where the players of
every other room stood, so it is a step of its own, with those rooms' pictures
looked at again.

The stairs go down 31 m, and the square has the height of their middle: the
search looks at 30 m over and under it, and from the landing would not see the
terrace. But from the middle, with the players' places alone, it goes into the
hollow under the stairs, and the floor was wrong by more than 20 cm over
590 m2, by up to 9.4 m. With three points of the stairs given by hand
(*also*), 99% of the places lie on it. The closed gate at their top is right:
nobody walks through it.

The court is level and needs no point for its height. Its five are there
because a path's floor is kept in sight within 25 m of a place
(picture.PASSED), and the players of a kill keep to a part of it: 97% of the
court is that near to one of the five. In the west it goes on up some slopes,
where no player was in 752 fights here, and the square ends before those. The
gate between the chamber and the court is closed in the game's files too, and
ground.py's rule for what players walk through does not take it out: 19 places
of 15 combats lie inside it, where the rule asks for 20, and they are 0.03 of
the mean density, where it asks for 0.25.

At the court's western edge the floor found is 81 to 86 cm too high on 283 of
its 5,373 m2: four sheets of ground fog lie there, which the picture leaves out
and the search takes for floor. No player was there in 44 logs. Looking only in
what the game shows (*seen*) finds the ground, but goes over the fence in the
south too: 945 m2 more floor, cut off in a line at the square's edge. So it
stays as found.

A square with a ramp in it can be given the height of either end, and one of
the two is wrong. From the top of way-06's the search for the floor does not
come down (63% of the places against 93%), and then takes the tunnel's walls
for something players walk through. From the foot of way-07's it goes on into
the hollow under the ramp's end, and the gate the group fights in was drawn as
stone. That hollow counts as floor too, so the report has the places that lie
on the floor of the finished picture as well: 99.7% and 83.5% there.

Opulent Ordeal is drawn the same way, as four squares: its arena and the
grounds and platforms round it are 260 m across, and one picture had cut two
platforms off that players go to in 9 of 20 pulls. North of the arena they
jump from disc to disc to two platforms, all in the air, the lowest 23 m under
the highest. A square has one height, so each of the 17 is given by hand too.

Taleria's room is a ring of sand in the sea with a pool in its middle, and the
client's surface of the water was not found (skins.py). Without it the picture
was sand all over. How high the water stands is told from her Deluge, which
does not explode on who swims: of the players it ended on more than 24 m from
the middle, 55 of 65 surely exploded where the ground is no lower than 20 cm
under the floor, 8 of 25 where it is 20 to 60 cm lower, and none of 12 below
that (100 rounds). So it is drawn from 30 cm under the floor on. No place in
the logs is in the pool, whose ground lies a metre under the floor; that there
is one Chris knows from the game (2026-12-30).
"""

from typing import NamedTuple


class Room(NamedTuple):
    key: str                # of data/maps/rooms.json, and of the pictures' files
    zone: int               # as the log has it
    world: int              # as the client's files have it
    bosses: tuple           # whose fights were here, as the log names them
    middle: tuple           # x, y, z in the zone's world, centimetres; y is the floor's height
    half: int               # of its side
    maps: tuple = ()        # the log's maps that show it, where the zone's others show another floor
    next: str = ""          # the floor the group goes on to
    way: tuple = ()         # x and z of the stairs to it
    path: str = ""          # the squares with the same word here are one long way that a fight goes
    open: bool = False      # its floor is kept in sight far from the fight too (picture.PASSED)
    also: tuple = ()        # x, y, z of floor to be found from there: at another height, or no fight came to it
    tone: tuple = ()        # the brightness its pictures count from, from above and tilted (picture.coded): one for a path
    seen: bool = False      # its floor is looked for only in what the game shows (ground.py)
    land: bool = True       # with the ground outside: a white rim round a house whose walls hide it from those inside
    water: int | None = None    # how high its water stands over the floor, in cm (picture.under_water)
    whole: bool = False     # its places are the whole combat's, before the boss and after too (places.of_room)


_OPULENT = ("Opulent Arid Varlet", "Opulent Knightshade", "Opulent Web Eater")
# The middle of what the squares of Xoryn's path have by themselves (medians of
# the floor and of all else): their floors are 35 to 44, a step at each seam. The two
# ends came later and take the same: by themselves the stairs have 29, the court's sand 56
_XORYN = ((37, 39), (38, 24))
# ... and of Opulent Ordeal's: 63 to 69, and 37 in the south-east
_ARENA = ((57, 49), (59, 27))
_DISCS = ((40308, 36277, 38079), (42908, 35117, 40459), (46190, 34678, 42819), (46742, 35117, 41374),
          (46903, 35453, 36242), (48241, 35929, 38509), (49941, 36510, 34598), (49959, 36415, 35751),
          (50070, 34700, 41038), (51097, 34986, 35984), (51205, 34827, 37161), (52107, 34781, 37052),
          (53177, 34813, 35915), (53699, 35184, 41233), (53974, 34234, 42814), (58231, 34845, 41298),
          (60176, 36277, 38443))

ROOMS = (
    # Aetherian Archive
    Room("aetherian-archive-mage", 638, 529, ("The Mage",), (128000, 39225, 182450), 3300),
    Room("aetherian-archive-stone-atronach", 638, 529, ("Foundation Stone Atronach",), (99200, 12160, 93350), 5300),
    Room("aetherian-archive-storm-atronach", 638, 529, ("Lightning Storm Atronach",), (89400, 13708, 82350), 5300),
    Room("aetherian-archive-varlariel", 638, 529, ("Varlariel",), (93300, 13730, 137700), 5300, open=True, seen=True),
    # Asylum Sanctorium
    Room("asylum-sanctorium-olms", 1000, 888,
         ("Saint Olms the Just", "Saint Llothis the Pious", "Saint Felms the Bold"),
         (98800, 61450, 100300), 5000),
    # Cloudrest
    Room("cloudrest-galenwe", 1051, 939, ("Shade of Galenwe", "Shade of Falarielle"), (166200, 32026, 87600), 3600),
    Room("cloudrest-relequen", 1051, 939, ("Shade of Relequen", "Shade of Belanaril"), (152800, 32801, 103400), 3600),
    Room("cloudrest-siroria", 1051, 939, ("Shade of Siroria", "Shade of Silaeda"), (152400, 30940, 90200), 3600),
    Room("cloudrest-zmaja", 1051, 939, ("Z'Maja",), (159900, 31450, 95400), 4000),
    # Dreadsail Reef
    Room("dreadsail-reef-bow-breaker", 1344, 1233, ("Bow Breaker",), (61900, 36137, 46800), 5400),
    Room("dreadsail-reef-lylanar-turlassil", 1344, 1233, ("Lylanar", "Turlassil"), (69600, 36098, 85200), 3600),
    Room("dreadsail-reef-reef-guardian", 1344, 1233, ("Reef Guardian",), (172700, 39803, 82400), 10000, (2183, 2184)),
    Room("dreadsail-reef-sail-ripper", 1344, 1233, ("Sail Ripper",), (169300, 40725, 160000), 5000),
    Room("dreadsail-reef-taleria", 1344, 1233, ("Tideborn Taleria",), (169200, 36125, 30100), 4500, water=-30),
    # Halls of Fabrication
    Room("halls-of-fabrication-archcustodian", 975, 864, ("Archcustodian",), (83200, 52492, 17500), 7500),
    Room("halls-of-fabrication-assembly-general", 975, 864, ("Assembly General",), (75000, 54939, 70000), 5000),
    Room("halls-of-fabrication-hunter-killers", 975, 864,
         ("Hunter-Killer Negatrix", "Hunter-Killer Positrox", "Pinnacle Factotum"),
         (42400, 49938, 26400), 3400),
    Room("halls-of-fabrication-triplets", 975, 864, ("Reactor", "Reclaimer", "Reducer"), (29700, 52950, 73100), 3200),
    # Hel Ra Citadel
    Room("hel-ra-citadel-ra-kotu", 636, 527, ("Ra Kotu",), (89800, 24601, 76000), 3000),
    Room("hel-ra-citadel-warrior", 636, 527, ("The Warrior",), (98700, 36992, 93100), 8500),
    Room("hel-ra-citadel-yokeda-east", 636, 527, ("Yokeda Kai", "Yokeda Rok'dun"), (86400, 28191, 93300), 3500),
    Room("hel-ra-citadel-yokeda-west", 636, 527, ("Yokeda Kai", "Yokeda Rok'dun"), (80400, 24681, 84600), 3500),
    # Kyne's Aegis
    Room("kynes-aegis-falgravn-1", 1196, 1084, ("Lord Falgravn",), (25100, 21668, 9700), 3600, (1806,)),
    Room("kynes-aegis-falgravn-2", 1196, 1084, ("Lord Falgravn",), (25100, 14567, 9700), 3600, (1807,)),
    Room("kynes-aegis-falgravn-3", 1196, 1084, ("Lord Falgravn",), (25100, 7069, 9700), 3600, (1808,)),
    Room("kynes-aegis-vrol", 1196, 1084, ("Captain Vrol",), (114100, 25775, 72400), 3000),
    Room("kynes-aegis-yandir", 1196, 1084, ("Yandir the Butcher",), (66000, 25282, 95100), 3500),
    # Lucent Citadel
    Room("lucent-citadel-cavot-agnan", 1478, 1367, ("Cavot Agnan",), (99800, 14160, 114900), 5000),
    Room("lucent-citadel-orphic", 1478, 1367, ("Orphic Shattered Shard",), (149300, 22867, 87950), 4500),
    Room("lucent-citadel-ryelaz-zilyesset", 1478, 1367, ("Count Ryelaz", "Zilyesset", "Defense Prism"),
         (125200, 33548, 130000), 4500, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-xoryn", 1478, 1367, ("Xoryn", "Defense Prism"), (138500, 34975, 164900), 3600, path="xoryn", tone=_XORYN),
    # ... and its hard mode: one fight from the first of these through the two above to the last
    Room("lucent-citadel-way-00", 1478, 1367, ("Defense Prism",), (149300, 37000, 97200), 5000, path="xoryn", tone=_XORYN,
         whole=True, also=((149600, 38564, 95000), (149600, 37390, 98000), (149600, 36190, 101000))),
    Room("lucent-citadel-way-01", 1478, 1367, ("Defense Prism",), (149500, 35450, 105700), 4300, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-02", 1478, 1367, ("Defense Prism",), (148300, 35450, 112800), 4300, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-03", 1478, 1367, ("Defense Prism",), (138300, 35250, 115700), 7300, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-04", 1478, 1367, ("Defense Prism",), (128500, 33548, 122800), 4800, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-05", 1478, 1367, ("Defense Prism",), (131700, 33498, 134300), 4500, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-06", 1478, 1367, ("Defense Prism",), (136700, 33600, 142800), 5500, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-07", 1478, 1367, ("Defense Prism",), (147100, 36050, 141400), 6300, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-08", 1478, 1367, ("Defense Prism",), (155600, 35300, 138900), 5000, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-09", 1478, 1367, ("Defense Prism",), (154900, 34880, 147300), 4300, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-10", 1478, 1367, ("Defense Prism",), (153300, 34900, 155100), 4300, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-11", 1478, 1367, ("Defense Prism",), (145700, 34995, 158100), 4500, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-12", 1478, 1367, ("Defense Prism",), (138500, 34995, 158100), 4300, path="xoryn", tone=_XORYN),
    Room("lucent-citadel-way-13", 1478, 1367, ("Xoryn", "Defense Prism"), (139500, 34995, 172600), 5000, path="xoryn", tone=_XORYN,
         whole=True, also=((138400, 34995, 171500), (141600, 34995, 173600), (136500, 34995, 174300),
                           (140300, 34995, 175400), (142200, 35025, 170900))),
    # Maw of Lorkhaj
    Room("maw-of-lorkhaj-rakkhat", 725, 616, ("Rakkhat",), (50300, 61550, 188900), 4300),
    Room("maw-of-lorkhaj-vashai-skinrai", 725, 616, ("Vashai", "S'kinrai"), (79300, 45761, 146900), 3600),
    Room("maw-of-lorkhaj-zhajhassa", 725, 616, ("Zhaj'hassa the Forgotten",), (102500, 45942, 128200), 3200),
    # Opulent Ordeal
    Room("opulent-ordeal-north-east", 1565, 1454, _OPULENT, (55900, 35000, 40300), 7200, path="opulent", tone=_ARENA,
         also=_DISCS),
    Room("opulent-ordeal-north-west", 1565, 1454, _OPULENT, (43500, 35000, 40300), 7200, path="opulent", tone=_ARENA,
         also=_DISCS),
    Room("opulent-ordeal-south-east", 1565, 1454, _OPULENT, (55900, 34950, 53400), 7200, path="opulent", tone=_ARENA),
    Room("opulent-ordeal-south-west", 1565, 1454, _OPULENT, (43500, 34950, 53400), 7200, path="opulent", tone=_ARENA),
    # Ossein Cage
    Room("ossein-cage-jynorah-skorkhif", 1548, 1437, ("Jynorah", "Skorkhif"), (105700, 26153, 129800), 5500),
    Room("ossein-cage-kazpian", 1548, 1437, ("Overfiend Kazpian",), (53700, 35550, 199500), 11500),
    Room("ossein-cage-shaper", 1548, 1437, ("Shaper of Flesh",), (215000, 32920, 74900), 9200,
         open=True, also=((220000, 32920, 80700),)),
    # Rockgrove
    Room("rockgrove-ash-titan", 1263, 1151, ("Ash Titan",), (167800, 30500, 146800), 3600),
    Room("rockgrove-bahsei", 1263, 1151, ("Flame-Herald Bahsei",), (99900, 42750, 99600), 4000),
    Room("rockgrove-oaxiltso", 1263, 1151, ("Oaxiltso",), (90400, 35848, 81000), 3600),
    Room("rockgrove-xalvakka-1", 1263, 1151, ("Xalvakka",),
         (161100, 30545, 162000), 6500, (2005,), next="rockgrove-xalvakka-2", way=(166000, 163800)),
    Room("rockgrove-xalvakka-2", 1263, 1151, ("Xalvakka",),
         (161100, 34500, 162000), 6500, (2005,), next="rockgrove-xalvakka-3", way=(156000, 166000)),
    Room("rockgrove-xalvakka-3", 1263, 1151, ("Xalvakka",), (161100, 38500, 162000), 6500, (2005,)),
    # Sanctum Ophidia
    Room("sanctum-ophidia-mantikora", 639, 530, ("Possessed Mantikora",), (93100, 19393, 158200), 4800),
    Room("sanctum-ophidia-ozara", 639, 530, ("Ozara",), (125000, 23801, 97400), 3000),
    Room("sanctum-ophidia-serpent", 639, 530, ("The Serpent",), (107500, 28750, 81600), 6600),
    Room("sanctum-ophidia-stonebreaker", 639, 530, ("Stonebreaker",), (107200, 19523, 133400), 3500),
    # Sanity's Edge
    Room("sanitys-edge-ansuul", 1427, 1316, ("Ansuul the Tormentor",), (199900, 30199, 39400), 5000),
    Room("sanitys-edge-chimera", 1427, 1316, ("Archwizard Twelvane",), (184700, 40325, 224800), 5000),
    Room("sanitys-edge-chimera-east", 1427, 1316, ("Archwizard Twelvane",), (189900, 40349, 240000), 3000, land=False),
    Room("sanitys-edge-chimera-middle", 1427, 1316, ("Archwizard Twelvane",), (180000, 40349, 240100), 3000, land=False),
    Room("sanitys-edge-chimera-west", 1427, 1316, ("Archwizard Twelvane",), (170100, 40349, 240000), 3000, land=False),
    Room("sanitys-edge-yaseyla", 1427, 1316, ("Exarchanic Yaseyla",), (84500, 15222, 34400), 3600),
    # Sunspire
    Room("sunspire-lokkestiiz", 1121, 1009, ("Lokkestiiz",), (114700, 56100, 106100), 4500),
    Room("sunspire-nahviintaas", 1121, 1009, ("Nahviintaas",), (105600, 63937, 93100), 3800),
    Room("sunspire-yolnahkriin", 1121, 1009, ("Yolnahkriin",), (96700, 49697, 110000), 4000),
)
