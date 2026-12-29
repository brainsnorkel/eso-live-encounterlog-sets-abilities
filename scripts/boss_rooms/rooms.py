"""The rooms: every place in a trial where the maintainer's logs hold a boss
fight, and where it is in the game's world.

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


ROOMS = (
    # Aetherian Archive
    Room("aetherian-archive-mage", 638, 529, ("The Mage",), (127800, 39225, 182600), 2600),
    Room("aetherian-archive-stone-atronach", 638, 529, ("Foundation Stone Atronach",), (98600, 12160, 94100), 3000),
    Room("aetherian-archive-storm-atronach", 638, 529, ("Lightning Storm Atronach",), (90200, 13708, 82700), 3000),
    Room("aetherian-archive-varlariel", 638, 529, ("Varlariel",), (92200, 13964, 136900), 2600),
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
    Room("dreadsail-reef-bow-breaker", 1344, 1233, ("Bow Breaker",), (62100, 36137, 46000), 4000),
    Room("dreadsail-reef-lylanar-turlassil", 1344, 1233, ("Lylanar", "Turlassil"), (69600, 36098, 85200), 3600),
    Room("dreadsail-reef-reef-guardian", 1344, 1233, ("Reef Guardian",), (170600, 39803, 85400), 6000, (2183, 2184)),
    Room("dreadsail-reef-sail-ripper", 1344, 1233, ("Sail Ripper",), (169300, 40725, 160000), 5000),
    Room("dreadsail-reef-taleria", 1344, 1233, ("Tideborn Taleria",), (169200, 36125, 30100), 4500),
    # Halls of Fabrication
    Room("halls-of-fabrication-archcustodian", 975, 864, ("Archcustodian",), (83200, 52492, 17500), 7500),
    Room("halls-of-fabrication-assembly-general", 975, 864, ("Assembly General",), (75000, 54939, 70000), 5000),
    Room("halls-of-fabrication-hunter-killers", 975, 864,
         ("Hunter-Killer Negatrix", "Hunter-Killer Positrox", "Pinnacle Factotum"),
         (42400, 49938, 26400), 3400),
    Room("halls-of-fabrication-triplets", 975, 864, ("Reactor", "Reclaimer", "Reducer"), (29700, 52950, 73100), 3200),
    # Hel Ra Citadel
    Room("hel-ra-citadel-ra-kotu", 636, 527, ("Ra Kotu",), (89800, 24601, 76000), 3000),
    Room("hel-ra-citadel-warrior", 636, 527, ("The Warrior",), (96800, 36992, 92200), 4000),
    Room("hel-ra-citadel-yokeda-east", 636, 527, ("Yokeda Kai", "Yokeda Rok'dun"), (86400, 28191, 93300), 3500),
    Room("hel-ra-citadel-yokeda-west", 636, 527, ("Yokeda Kai", "Yokeda Rok'dun"), (80400, 24681, 84600), 3500),
    # Kyne's Aegis
    Room("kynes-aegis-falgravn-1", 1196, 1084, ("Lord Falgravn",), (25100, 21668, 9700), 3600, (1806,)),
    Room("kynes-aegis-falgravn-2", 1196, 1084, ("Lord Falgravn",), (25100, 14567, 9700), 3600, (1807,)),
    Room("kynes-aegis-falgravn-3", 1196, 1084, ("Lord Falgravn",), (25100, 7069, 9700), 3600, (1808,)),
    Room("kynes-aegis-vrol", 1196, 1084, ("Captain Vrol",), (114100, 25775, 72400), 3000),
    Room("kynes-aegis-yandir", 1196, 1084, ("Yandir the Butcher",), (66000, 25282, 95100), 3500),
    # Lucent Citadel
    Room("lucent-citadel-cavot-agnan", 1478, 1367, ("Cavot Agnan",), (99800, 14160, 114900), 3200),
    Room("lucent-citadel-orphic", 1478, 1367, ("Orphic Shattered Shard",), (149300, 22867, 87950), 4500),
    Room("lucent-citadel-ryelaz-zilyesset", 1478, 1367, ("Count Ryelaz", "Zilyesset"), (125200, 33548, 130000), 4500),
    Room("lucent-citadel-xoryn", 1478, 1367, ("Xoryn", "Defense Prism"), (138500, 34975, 164900), 3600),
    # Maw of Lorkhaj
    Room("maw-of-lorkhaj-rakkhat", 725, 616, ("Rakkhat",), (49300, 61550, 188900), 3500),
    Room("maw-of-lorkhaj-vashai-skinrai", 725, 616, ("Vashai", "S'kinrai"), (79300, 45761, 146900), 3600),
    Room("maw-of-lorkhaj-zhajhassa", 725, 616, ("Zhaj'hassa the Forgotten",), (102500, 45942, 128200), 3200),
    # Opulent Ordeal
    Room("opulent-ordeal-arena", 1565, 1454, ("Opulent Arid Varlet", "Opulent Knightshade", "Opulent Web Eater"),
         (49500, 34950, 49800), 5500),
    # Ossein Cage
    Room("ossein-cage-jynorah-skorkhif", 1548, 1437, ("Jynorah", "Skorkhif"), (105700, 26153, 129800), 5500),
    Room("ossein-cage-kazpian", 1548, 1437, ("Overfiend Kazpian",), (50200, 35550, 199500), 9500),
    Room("ossein-cage-shaper", 1548, 1437, ("Shaper of Flesh",), (215000, 32920, 74000), 5000),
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
    Room("sanctum-ophidia-mantikora", 639, 530, ("Possessed Mantikora",), (91900, 19393, 158500), 3000),
    Room("sanctum-ophidia-ozara", 639, 530, ("Ozara",), (125000, 23801, 97400), 3000),
    Room("sanctum-ophidia-serpent", 639, 530, ("The Serpent",), (107600, 28750, 80700), 2600),
    Room("sanctum-ophidia-stonebreaker", 639, 530, ("Stonebreaker",), (107200, 19523, 133400), 3500),
    # Sanity's Edge
    Room("sanitys-edge-ansuul", 1427, 1316, ("Ansuul the Tormentor",), (199900, 30199, 39400), 5000),
    Room("sanitys-edge-chimera", 1427, 1316, ("Archwizard Twelvane",), (184700, 40325, 224800), 5000),
    Room("sanitys-edge-chimera-east", 1427, 1316, ("Archwizard Twelvane",), (189900, 40349, 240000), 3000),
    Room("sanitys-edge-chimera-middle", 1427, 1316, ("Archwizard Twelvane",), (180000, 40349, 240100), 3000),
    Room("sanitys-edge-chimera-west", 1427, 1316, ("Archwizard Twelvane",), (170100, 40349, 240000), 3000),
    Room("sanitys-edge-yaseyla", 1427, 1316, ("Exarchanic Yaseyla",), (84500, 15222, 34400), 3600),
    # Sunspire
    Room("sunspire-lokkestiiz", 1121, 1009, ("Lokkestiiz",), (114700, 56100, 106100), 4500),
    Room("sunspire-nahviintaas", 1121, 1009, ("Nahviintaas",), (105600, 63937, 93100), 3800),
    Room("sunspire-yolnahkriin", 1121, 1009, ("Yolnahkriin",), (96700, 49697, 110000), 4000),
)
