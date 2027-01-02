"""The effects the survey follows, by the game's own effect name (the log's
ABILITY_INFO lines give every id its name, so one name takes in every id the
game writes under it).

Two sides: effects on the attacking player (SRC) and on the monster hit (TGT).
Each side has "real" candidates (anything the damage formula could read) in
bits 0-39 and "placebos" (effects the formula does not read: they test the
method) in bits 40-63.
"""

# ---- on the attacking player ----
SRC_REAL = [
    "Major Courage", "Minor Courage",
    "Major Force", "Minor Force",
    "Major Slayer", "Minor Slayer",
    "Major Berserk", "Minor Berserk",
    "Major Brutality", "Minor Brutality",
    "Major Sorcery", "Minor Sorcery",
    "Major Savagery", "Minor Savagery",
    "Major Prophecy", "Minor Prophecy",
    "Empower",
    "Powerful Assault", "Pearlescent Ward", "Lucent Echoes", "Aggressive Horn",
    "Fated Fortune", "Merciless Charge", "Sul-Xan's Torment", "Exploiter",
    "Seething Fury", "Bound Armaments", "Molten Armaments", "Kinras's Wrath",
    "Burning Heart", "Harmony", "Magical Banner",
    "Caster-less buffs (120015 family)",
    "Aura of Pride",
    "Bright Harbinger", "Calculated Defense", "Exploitation",
    "Standard of Might", "Shattering Banner",
    "Resonating Glyphic",
]
SRC_PLACEBO = [
    "Major Resolve", "Minor Resolve",
    "Major Heroism", "Minor Heroism",
    "Minor Intellect", "Minor Endurance", "Minor Fortitude",
    "Major Expedition", "Minor Expedition",
    "Major Protection", "Minor Protection",
    "Minor Mending", "Minor Vitality",
    "Major Evasion", "Minor Evasion",
    "Minor Toughness",
    "Major Defile (on attacker)",
]

# ---- on the monster hit ----
TGT_REAL = [
    "Major Breach", "Minor Breach",
    "Major Vulnerability", "Minor Vulnerability",
    "Major Brittle", "Minor Brittle",
    "Crusher", "Roar of Alkosh", "Crimson Oath's Rive", "Tremorscale",
    "Runic Sunder", "Crystal Weapon",
    "Flame Weakness", "Frost Weakness", "Shock Weakness",
    "Touch of Z'en", "Off Balance", "Stagger", "Abyssal Ink",
    "Engulfing Flames", "Way of Martial Knowledge", "Incapacitating Strike",
    "Burning", "Chilled", "Concussion", "Sundered", "Diseased", "Poisoned",
    "Hemorrhaging", "Overcharged",
    "Elemental Catalyst", "Encratis's Behemoth", "Mark of Hircine",
    "Bloody Knife", "Chilling Knife", "Shattering Knife", "Venomous Knife",
    "Heat Shock", "Traumatic Burns", "Behemoth's Vulnerability",
]
TGT_PLACEBO = [
    "Minor Maim", "Major Maim",
    "Minor Cowardice", "Major Cowardice",
    "Minor Defile", "Major Defile",
    "Minor Magickasteal", "Minor Lifesteal",
    "Taunt", "Off Balance Immunity", "Minor Mangle",
]

# A name that also labels ids which are not the effect in question: only
# these ids count for it.
ONLY_IDS = {
    "Fated Fortune": {b"194875"},      # the 7 s proc, not the passive's ranks
    "Tremorscale": {b"80866"},         # the debuff, not the wearer's buff
    "Taunt": {b"38254"},
    "Resonating Glyphic": {b"194207"},   # the buff on the group, not the cast (193558) or the summon (193559, 194208)
    "Aura of Pride": {b"163401"},   # the buff in the aura, not the wearer's toggle (163359)
    "Major Defile (on attacker)": {b"32949"},
    "Exploitation": {b"62319", b"62320"},   # the buff (2,974 penetration since 12.1), not the Dark Magic passive of the same name (31389, 45181)
    # Since version 0.8 (issue #680): the wearer's own passive of the set, or the caster's of the class, has the name of the buff
    # it gives. It is always cast by its own holder, is never renewed, and comes and goes with the bar the set is worn on (it stands
    # for 4 s at the median). A PLAYER_INFO lists it, so with the rule of outlast.py it would have read as the buff.
    "Powerful Assault": {b"61771"},       # not 61763: of the pairs that rest on it, all behave as if the buff was absent (probe/signs.py)
    "Pearlescent Ward": {b"172621"},      # not 171900
    "Lucent Echoes": {b"220015"},         # not 220061: the wearer's; the critical damage is for those who do not wear the set
    "Merciless Charge": {b"99789"},       # not 99787 (x1.003 on 813 pairs)
    "Sul-Xan's Torment": {b"157738"},     # not 154716
    "Calculated Defense": {b"268274"},    # not 263873 (the class mastery), nor 264991 (the caster's half-second shield, x1.000)
    "Standard of Might": {b"32948", b"32956"},   # the group's buff and its caster's own, told apart by standard.py; not 32950, which comes from the standard and changes no hit (x1.000 on 1,643 pairs)
}

# Ids the game names like a followed effect but which are something else: they
# are followed under a name of their own. 120015 is called Major Courage,
# carries a fixed 258 in the game's text, has no caster and is refreshed each
# second on one or two players (src/group_issues.py's notes): not the 430
# buff. It comes with four more caster-less ids, gained line for line with it
# (120008 Minor Berserk, 177885 Minor Courage; 120013 Major Force and 177886
# Major Slayer two times in three): 6,040 applications in the 406 logs.
CASTERLESS = "Caster-less buffs (120015 family)"
ALIASES = {b"120015": CASTERLESS, b"120008": CASTERLESS, b"177885": CASTERLESS,
           b"120013": CASTERLESS, b"177886": CASTERLESS,
           b"32949": "Major Defile (on attacker)"}

PLACEBO_BASE = 40
assert len(SRC_REAL) <= PLACEBO_BASE and len(TGT_REAL) <= PLACEBO_BASE
assert len(SRC_PLACEBO) <= 24 and len(TGT_PLACEBO) <= 24

SRC_BITS = {n: i for i, n in enumerate(SRC_REAL)}
SRC_BITS.update({n: PLACEBO_BASE + i for i, n in enumerate(SRC_PLACEBO)})
TGT_BITS = {n: i for i, n in enumerate(TGT_REAL)}
TGT_BITS.update({n: PLACEBO_BASE + i for i, n in enumerate(TGT_PLACEBO)})
SRC_NAMES = {v: k for k, v in SRC_BITS.items()}
TGT_NAMES = {v: k for k, v in TGT_BITS.items()}
REAL_MASK = (1 << PLACEBO_BASE) - 1

# the eight status effects (target side): they flip all the time on a boss
STATUS = ["Burning", "Chilled", "Concussion", "Sundered", "Diseased", "Poisoned", "Hemorrhaging",
          "Overcharged"]
