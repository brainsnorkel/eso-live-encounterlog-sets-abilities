"""
What the group's buffs and debuffs are worth, and which set or skill a
line of the log stands for: the tables credited DPS reads (credit.py,
issue #576).

EFFECTS. Each effect counts in one part of the game's damage formula
(docs/reference/damage-and-mitigation.md):

- ARMOUR, CRIT and TAKEN are points: resistance taken off the target (or
  penetration given to the player), critical damage and damage taken in
  percent. Points of one part add up. The armour and critical damage ones
  are pen_crit's own figures, not a second copy of them.
- DAMAGE is a factor on the hit, measured and not read from the game: a
  buff to weapon and spell damage is worth more to a player who has less
  of it, so what a hit gains from 430 points is not in the log. The
  factors are the group buffs study's (version 0.8, 406 logs of 2026), the
  "mean factor while up" of its Appendix A: from pairs of hits by one player
  with one skill on one boss, the buff on one hit and not on the other, the
  average over every hit the buff stood on. (Minor Savagery or Prophecy is
  worked out from the formula there, since no single hit shows a critical
  chance.) The first figure is for groups
  of five and more (A.1), the second for two to four (A.2), whose players
  have less of everything; an effect too rare in small groups has one figure
  for both. They hold for the game versions 11.2 to 12.1, and a test
  compares them with the study's page in this repository.

  Until version 0.87 they were the middle one of the pairs, in groups of
  five and more up to a third higher for eleven of the twenty. The sum
  multiplies every hit by them, and some hits hardly answer to a buff (light
  attacks, a status effect's own ticks, some procs), which the middle pair
  does not show (issue #640). Such skills dealt 13% of what the skills with
  a measured answer dealt under Major Courage in trials.

*says* is the number the game's own text gives for the effect, and *where*
says where this repository holds that text, so that a refresh after a
patch notices a buff that kept its id and changed its value
(scripts/check_credit_values.py): NAMED, any set's bonus text that names
the buff; a set's id, that set's text; BY_HAND, no text here, so the
tooltip in the game has to be read.

Ids. The game writes most named buffs twice, under an id shared by
everybody who gives the buff and under one of its source's own (Major
Breach 61743 beside Pierce Armor's 62485). Both are followed: the shared
one is up while the buff is, the other one names what gave it. An id
listed here is one that a line put on a player (or, for a debuff, on a
hostile) in the maintainer's split logs, 443 of 2026 in the end
(generate_effect_times.py lists what is missing), less what is on its own
caster alone or rarer than a hundred lines, since the shared id has those
too, and less what only looks like the effect:

- the caster-less 120015, 120008, 177885, 120013 and 177886, which carry
  the names of Major Courage and others and another value (group_issues.py
  has them);
- an id on its own caster alone that says the set or skill is in use, not
  that the buff is up (Lucent Echoes' 220061: its wearer does not get the
  critical damage; Powerful Assault's 61763, Pearlescent Ward's 171900 and
  Calculated Defense's 263873). A start line lists the last three, and read
  as the buff they took the credit for that player's hits from whoever gave
  them the real one (issue #680);
- the caster's own buff where it is a larger one than the group gets:
  Standard of Might's 32956 and Bright Harbinger's 266179. The factors are
  the group's, from the hits of players who cast neither;
- another effect of the same name: the short shield that Calculated Defense
  gives its caster (264991), and an effect of the Dragonknight Standard that
  changes no hit (32950: ×1.000 on the study's 1,643 pairs of hits);
- ids of scribed skills whose name follows the script and not the effect:
  227069 is a "Magical Banner" in one log and a "Shocking Banner" in the
  next.

Four buffs whose own FADED line can go missing are followed by the shared
id alone (effect_rules.SOURCE_IDS, issue #359): their sources' ids lose it
far more often, so they name a copy and never stand for one (NAMING). The
werewolf form's own Major Berserk, 267420, is whole and is followed too, as
the app's rule for that buff does (issue #423).

An id can change its meaning with a game version. 62800, a Templar
passive's, was Minor Sorcery until 12.0 and has another name since; 62319
and 62320 were Minor Prophecy until 12.0 and are Exploitation since 12.1
(issue #366); 134340 is Heat Shock since 11.3. SPANS holds those, and
meanings() leaves an id out where it meant something else.

SOURCES. An id of one source has its name here. For the rest the log's
cast says it (credit.py). 38 sources bring 95% of what tanks and healers
add in the study's trials. The class passives are named by their class
where the log does not say which passive it was.
"""

from __future__ import annotations

from functools import lru_cache
from typing import NamedTuple

import pen_crit
from data_staleness import parse_game_version
from effect_rules import SHARED_ID, SOURCE_IDS, Rule
from player_build import _load_json

ARMOUR, CRIT, TAKEN, DAMAGE = range(4)
PARTS = ("armour", "critical damage", "damage taken", "damage")
NAMED, BY_HAND = "named", "by hand"


class Effect(NamedTuple):
    """One buff or debuff and what it is worth (the module's docstring)."""
    name: str
    scope: str  # 'group' or 'enemies', as an effect rule's
    part: int
    value: float  # points, or the factor in a group of five and more
    small: float  # the same in a group of two to four
    ids: tuple[str, ...]
    says: float | None  # the game's own number, None when not known
    where: str  # NAMED, a set's id or BY_HAND


_POINTS = {name: pen or crit for name, _ids, pen, crit in pen_crit.DEBUFFS + pen_crit.BUFFS}


def _points(name: str, scope: str, part: int, where: str, ids: str, value: float | None = None,
            says: float | None = None, small: float | None = None) -> Effect:
    value = _POINTS[name] if value is None else value
    return Effect(name, scope, part, value, value if small is None else small, tuple(ids.split()),
                  value if says is None else says, where)


def _factor(name: str, large: float, small: float, says: float | None, where: str, ids: str,
            scope: str = "group") -> Effect:
    return Effect(name, scope, DAMAGE, large, small, tuple(ids.split()), says, where)


EFFECTS: tuple[Effect, ...] = (
    _points("Major Breach", "enemies", ARMOUR, NAMED,
            "34386 36972 36980 40254 48946 53881 61743 62474 62485 62775 62787 85362 103628 108951 117818 120010"
            " 137321 163062 213286"),
    _points("Minor Breach", "enemies", ARMOUR, NAMED,
            "61742 108825 120019 146908 148803 175667 185910 186479 190180 230694"),
    # An Infused weapon's: whose glyph is known counts by it (credit.py)
    _points("Crusher", "enemies", ARMOUR, BY_HAND, "17906 120007"),
    _points("Roar of Alkosh", "enemies", ARMOUR, "232", "76667 120018"),
    _points("Crimson Oath's Rive", "enemies", ARMOUR, "602", "159288"),
    _points("Tremorscale", "enemies", ARMOUR, BY_HAND, "80866"),  # the set's text here reads 0
    _points("Runic Sunder", "enemies", ARMOUR, BY_HAND, "187742"),
    _points("Crystal Weapon", "enemies", ARMOUR, BY_HAND, "143808"),
    _points("Exploitation", "group", ARMOUR, BY_HAND, "62319 62320"),
    _points("Major Force", "group", CRIT, NAMED, "61747"),
    _points("Minor Force", "group", CRIT, NAMED,
            "61746 68628 68632 85611 103521 103708 103712 116775 176852 188427 214863"),
    _points("Lucent Echoes", "group", CRIT, "768", "220015"),
    _points("Major Brittle", "enemies", CRIT, NAMED, "145977 167681 263825"),
    _points("Minor Brittle", "enemies", CRIT, BY_HAND, "145975 146697 148977 184986 259326"),
    _points("Flame Weakness", "enemies", CRIT, "516", "142610"),
    _points("Frost Weakness", "enemies", CRIT, "516", "142652"),
    _points("Shock Weakness", "enemies", CRIT, "516", "142653"),
    # The Trial dummy's own three weaknesses in one
    _points("Elemental Catalyst", "enemies", CRIT, "516", "181606", says=5),
    _points("Major Vulnerability", "enemies", TAKEN, NAMED,
            "106754 122177 122389 122397 148976 163060 167061 176815 195242 226400 248789", value=10),
    _points("Minor Vulnerability", "enemies", TAKEN, NAMED,
            "42062 68359 79717 81519 120030 124804 124806 130155 130168 130173 183271 186754 191299 228104 228115"
            " 228118", value=5),
    # 1 point for each damage over time effect of the wearer's, up to 5: what
    # the study counted on average (its section 4.11). In small groups that is
    # 45 fights, 42 of them with one wearer. Counting them needs their ticks
    _points("Touch of Z'en", "enemies", TAKEN, "455", "126597", value=4.3, says=5, small=2.0),
    _factor("Major Courage", 1.0512, 1.0642, 430, NAMED, "109966"),
    _factor("Minor Courage", 1.0355, 1.0375, 215, NAMED,
            "121878 137348 147417 159310 159341 159352 159356 172721 175664 183579 186230 186235 187940 259634"),
    _factor("Powerful Assault", 1.0355, 1.0444, 307, "180", "61771"),
    _factor("Pearlescent Ward", 1.019, 1.0178, 180, "648", "172621"),
    _factor("Major Slayer", 1.0675, 1.0793, 10, NAMED, "93109"),
    _factor("Major Berserk", 1.0602, 1.0694, 10, NAMED, "61745 267420"),
    _factor("Minor Berserk", 1.0331, 1.0369, 5, NAMED,
            "61744 62636 80471 80481 114862 123323 150782 175655 196184 242718 243916 258640 267570"),
    # Two names each, and one buff: since 12.1 the game writes one name for
    # both, and before that the second changed nothing on top of the first
    _factor("Major Brutality or Sorcery", 1.0888, 1.0882, 20, "61",
            "36903 61665 61687 62147 62240 62387 62415 63227 64555 64558 72933 72936 76518 85623 86685 86695"
            " 89107 89110 92503 92512 95125 126670 131311 131341 131343 131344 131350 167853 168215 168273"
            " 168281 168282 168447 183049 228043 228044 228045 228046 261904 265932 267554 267555"),
    _factor("Minor Brutality or Sorcery", 1.0477, 1.0457, 10, BY_HAND,
            "61662 61685 61799 62800 120017 120023 259761"),
    # Critical chance: 6 points of it, worth the more the larger the player's
    # critical damage is and the fewer of their hits are critical without it
    _factor("Minor Savagery or Prophecy", 1.0435, 1.0396, 1314, BY_HAND,
            "61666 61691 61882 61898 62319 62320 79447 120028 120029"),
    _factor("Aggressive Horn's larger pools", 1.0229, 1.0229, 10, BY_HAND, "40224 94800 120021 120025"),
    _factor("Aura of Pride", 1.0265, 1.0265, 260, "627", "163401"),
    _factor("Resonating Glyphic", 1.0178, 1.0178, 200, BY_HAND, "194207"),
    _factor("Magical Banner", 1.0276, 1.0303, None, BY_HAND, "217705"),
    _factor("Shattering Banner", 1.0417, 1.0417, None, BY_HAND, "227004"),
    _factor("Bright Harbinger", 1.0406, 1.0566, None, BY_HAND, "263672"),
    _factor("Calculated Defense", 1.0265, 1.0301, None, BY_HAND, "268274"),
    _factor("Standard of Might", 1.0277, 1.0359, None, BY_HAND, "32948"),
    # On the target, but the study found no sum they belong to
    _factor("Off Balance", 1.0383, 1.0118, None, BY_HAND,
            "34733 34737 39077 45834 45902 62988 120014 125750 130139 130145 131562 137312", "enemies"),
    _factor("Heat Shock", 1.0164, 1.0354, None, BY_HAND, "134340", "enemies"),
)
INDEX = {effect.name: at for at, effect in enumerate(EFFECTS)}

# (effect, id) -> the first game version the id meant the effect in, and the
# first one it no longer did; None for no such version
SPANS: dict[tuple[str, str], tuple[tuple[int, int] | None, tuple[int, int] | None]] = {
    ("Exploitation", "62319"): ((12, 1), None), ("Exploitation", "62320"): ((12, 1), None),
    ("Minor Savagery or Prophecy", "62319"): (None, (12, 1)),
    ("Minor Savagery or Prophecy", "62320"): (None, (12, 1)),
    ("Minor Brutality or Sorcery", "62800"): (None, (12, 1)),
    ("Heat Shock", "134340"): ((11, 3), None),
}


class Source(NamedTuple):
    """What a copy came from."""
    name: str
    kind: str  # one of KINDS


SET, SKILL, ENCHANTMENT, PASSIVE, MASTERY, STATUS = KINDS = (
    "set", "skill", "enchantment", "class passive", "class mastery", "status effect")


def _named(kind: str, names: dict[str, str]) -> dict[str, Source]:
    return {ability_id: Source(name, kind) for name, ids in names.items() for ability_id in ids.split()}


# The ids of one source each. A set's name is the normal version's
SOURCES: dict[str, Source] = {
    **_named(SET, {
        "Spell Power Cure": "66902", "Vestment of Olorime": "109994", "Claw of Yolnahkriin": "121878",
        "Saxhleel Champion": "154830", "Roaring Opportunist": "135923", "Master Architect": "93120",
        "War Machine": "93442", "Tooth of Lokkestiiz": "121871", "Powerful Assault": "61771",
        "Pearlescent Ward": "172621", "Lucent Echoes": "220015", "Spaulder of Ruin": "163401",
        "The Blind": "214863", "Turning Tide": "167061", "Archdruid Devyric": "176815", "Nunatak": "167681",
        "Corpseburster": "230694", "Magma Incarnate": "159310 159341 159352 159356", "Tremorscale": "80866",
        "Crimson Oath's Rive": "159288", "Roar of Alkosh": "76667", "Z'en's Redress": "126597",
        "Elemental Catalyst": "142610 142652 142653", "Infallible Mage": "81519", "Kinras's Wrath": "150757 150782",
        "Stonehulk Domination": "248789", "Glittering Goad": "259326", "Grave Inevitability": "176852",
        "Night Mother's Gaze": "34386", "Kynmarcher's Cruelty": "163060 163062", "Umbral Edge": "226400",
        "Sunderflame": "108825"}),
    **_named(ENCHANTMENT, {"Crusher enchantment": "17906"}),
    **_named(SKILL, {
        "Aggressive Horn": "40224 40225 94800", "Combat Prayer": "62636", "Razor Caltrops": "40254",
        "Unnerving Boneyard": "117818 228115", "Avid Boneyard": "228118", "Elemental Susceptibility": "62775",
        "Pierce Armor": "62485 146908", "Puncture or Ransack": "62474", "Glacial Colossus": "122389",
        "Pestilent Colossus": "122397", "Runic Sunder": "187742", "Rune of the Colorless Pool": "184986",
        "Deep Fissure or Subterranean Assault": "108951 175667", "Cruxweaver Armor": "185910",
        "Resonating Glyphic": "194207", "Crystal Weapon": "143808", "Magma Fist": "134340",
        "Charged Lightning": "62195", "Igneous Weapons": "76518 92503", "Molten Armaments": "92512 131341",
        # Both scripts write 217522 or 227600 beside a Minor Courage of theirs
        "Soul Burst or Banner Bearer": "217522 227600"}),
    **_named(PASSIVE, {
        "Dragonknight passive": "61799 259761", "Templar passive": "62800",
        "Nightblade passive": "61882 61898", "Sorcerer passive": "62319 62320"}),
    **_named(MASTERY, {
        "Ink-Scribe's Verve": "263418", "Lead from the Front": "263306", "Bright Harbinger": "263672",
        "Calculated Defense": "268274", "Tundra's Maw": "263825"}),
}
# Status effects. Each is named by its kind of damage, but for the skill that
# puts three of them on at once: its cast says so
STATUSES: dict[str, Source] = _named(STATUS, {
    "Sundered": "148803", "Concussed": "68359", "Chilled, with a frost staff": "146697"})
STATUS_CASTS: dict[str, Source] = _named(SKILL, {
    "Weakness to Elements": "29173", "Elemental Susceptibility": "39089", "Elemental Drain": "39095"})
# The ids a buff has whoever gives it: they name nobody
SHARED: frozenset[str] = frozenset(SOURCE_IDS) | frozenset((
    "61742", "61743", "106754", "79717", "145977", "145975", "147417", "61746", "61744", "61665", "61687",
    "61662", "61685", "61666", "61691"))
# id -> the effect whose copy it names while both are up. It never stands for
# the copy: a source's own id of the four buffs in SOURCE_IDS outlives it,
# and 227600 is written for every scribed banner, with Minor Courage or
# without (15,110 of 22,396 lines had none in 100 logs)
NAMING: dict[str, str] = {
    **{source: next(e.name for e in EFFECTS if shared in e.ids) for source, shared in SHARED_ID.items()
       if source not in ("120013", "120015", "177886", "267420")},
    "217522": "Minor Courage", "227600": "Minor Courage"}

# The ids only their holder puts on: none of their 27,375 GAINED lines in 430
# split logs is on anybody but the caster. Where a PLAYER_INFO line alone
# tells of one it is the player's own. In the 444 logs of 2026 that was 14,888
# times, 10,640 of them Inspired Scholarship's Major Brutality, 183049 (and
# some of three ids that are not in the table since, see Ids above). Of the
# other ids such lines have, Lucent Echoes is of who wears the set (2,667
# times), and the caster of the rest is not known (672 times, 484 of them a
# banner's)
OWN_ONLY = frozenset((
    "183049", "172721", "80481", "258640", "85623", "267420", "72933", "85611", "86685", "114862", "242718", "103708",
    "116775", "64558", "267554", "267555", "267570", "261904"))
# What a set gives its wearer at all times, for which the game writes no line,
# or one for some of it: the Oakensoul Ring's Minor Courage (172721) is in
# the PLAYER_INFO lines of its wearers and its Minor Berserk is not. A test
# holds this to the sets' texts
AT_ALL_TIMES: dict[str, tuple[str, ...]] = {
    "Oakensoul Ring": ("Minor Berserk", "Minor Courage", "Major Brutality or Sorcery", "Minor Force"),
    "Dreugh King Slayer": ("Major Brutality or Sorcery",),
    "Rattlecage": ("Major Brutality or Sorcery",),
    "Slimecraw": ("Minor Berserk",),
    "Medusa": ("Minor Force",),
    "Velothi Ur-Mage's Amulet": ("Minor Force",)}

# Sets that add to the group's damage by making something else last longer:
# what they lengthen has their part in its row. Elf Bane does it to the
# Dragonknight Standard
LENGTHENING = ("Elf Bane", "Jorvuld's Guidance", "Nazaray", "Serpent's Disdain")
# Sets whose text gives others a buff or debuff of this table and that the
# 443 split logs show no id of. What they gave is counted, in the row of the
# skill that set them off or of the effect; a set moves from here to SOURCES
# once a log shows its id. A test goes through the texts
# (data/sets/bonuses_en.json) for sets that are in neither
NOT_TOLD_APART = (
    "Crusader", "Wise Mage", "Noble's Conquest", "Twilight Remedy", "Hand of Mephala", "Scavenging Demise",
    "Dragon's Defilement", "Grisly Gourmet", "Stone's Accord", "Pangrit Denmother", "Phoenix Moth Theurge",
    "The Saint and the Seducer", "Lucilla's Windshield", "Fledgling's Nest", "Coup De Gr\u00e2ce",
    # These put a status effect on (Sundered, Concussed or Chilled), and the
    # debuff has the status effect's id, whatever put it on
    "Concentrated Force", "Frozen Watcher", "Hrothgar's Chill", "Livewire", "Tarnished Nightmare",
    "Aetheric Lancer", "Tools of the Trapmaster")

RULE_PREFIX = "credit:"


def followed() -> dict[str, str]:
    """Every id this module reads -> the scope of the rule that follows it."""
    out = {ability_id: effect.scope for effect in EFFECTS for ability_id in effect.ids}
    out.update((ability_id, EFFECTS[INDEX[name]].scope) for ability_id, name in NAMING.items())
    return out


def tracker_rules() -> list[Rule]:
    """The rules the engine's pen/crit tracker runs for credited DPS
    (pen_crit.new_tracker): one of its own for each id, since a copy's id
    says what gave it and how long it runs. The tracker's cost is in the
    lines it looks at more than in the rules: a rule for each id took 2.2%
    of a replay and one for each effect 1.8%, over seven logs."""
    return [Rule(RULE_PREFIX + ability_id, frozenset({ability_id}), scope)
            for ability_id, scope in sorted(followed().items())]


def meanings(game_version: str = "") -> dict[str, int]:
    """id -> the place in EFFECTS of the effect it stands for, in a log of
    *game_version* ("eso.live.12.1"); '' reads as today's game."""
    version = parse_game_version(game_version)
    out: dict[str, int] = {}
    for at, effect in enumerate(EFFECTS):
        for ability_id in effect.ids:
            since, until = SPANS.get((effect.name, ability_id), (None, None))
            if (since is None or version is None or version >= since) and (
                    until is None or (version is not None and version < until)):
                out[ability_id] = at
    return out


@lru_cache(maxsize=1)
def _bundled_times() -> dict[str, float]:
    table = _load_json("buffs", "running_times.json").get("seconds")
    return {str(k): float(v) for k, v in table.items()} if isinstance(table, dict) else {}


# Seconds by the sets' texts, for ids the logs have too few of to measure:
# one copy of each ran that long, 18.0 and 10.2 s (Kynmarcher's Cruelty's
# Major Breach and Sunderflame's Minor Breach)
TEXT_TIMES = {"163062": 18.0, "108825": 10.0}


def running_ms(ability_id: str) -> int:
    """How long a copy under *ability_id* runs after its last application
    when nothing ends it (scripts/generate_effect_times.py, TEXT_TIMES), 0
    when not known, or when it stands for as long as something is worn: such
    a copy ends with its line."""
    return round(1000 * (_bundled_times().get(ability_id) or TEXT_TIMES.get(ability_id, 0.0)))


def set_names() -> frozenset[str]:
    """The sets with a row of their own in SOURCES."""
    return frozenset(source.name for source in SOURCES.values() if source.kind == SET)
