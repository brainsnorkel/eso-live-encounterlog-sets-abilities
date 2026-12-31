"""
The Verses and Visions each player held in an Infinite Archive fight (engine
side, no Qt). Issue #454.

After each stage the Archive lets a player pick one of three: a Verse, which
lasts for the next stage, or a Vision, which lasts for the run and can be
picked again to stack. Which of them were up is what tells two fights of a
run apart, so the fight pane names them for every player of the fight
(gui.verses_visions_render).

Where they are read. The log has lines of its own for the picks,
ENDLESS_DUNGEON_BUFF_ADDED and _REMOVED, but they carry the logging player's
alone, and none of the picks from before the log began. The PLAYER_INFO line
the game writes for each group member as combat starts has everybody's: it
lists the picks among the member's long-term effects, by the same ability
ids, and how often each was picked in the list beside it. Measured on 36
runs of game versions 11.2 to 12.1, 2,805 fights (2026-12-31), by holding the
logging player's PLAYER_INFO against their own BUFF lines:

    2,732 lines list every pick held
       38 lack a transformation Verse and nothing else
       35 list none at all, every one in a side room

Nothing was listed that was not held, and the count was the number of picks
in all 18,344 comparisons. So a fight takes them from its first PLAYER_INFO
of each player, and a run joined on its way, or one whose log starts again,
is read as any other. (Issue #454 had it that a partner's could only be seen
in part, from the effects on them. It had not looked at PLAYER_INFO.)

What the line leaves out:

- The four transformations (TRANSFORMATIONS). They are Verses that wait to
  be used, and the line lists only what is up. An Undead Avatar and an Iron
  Atronach show all the same, by the effect of the form itself, in all 15
  lines written while the logging player held one, and for a partner too
  (AVATAR_EFFECTS). An Ice Avatar does so rarely, a Werewolf Behemoth never.
  The logging player's are therefore taken from the BUFF lines as well
  (Transformations); a partner's Ice Avatar or Werewolf Behemoth is not seen.
- Everything in a side room (in_side_room): the game takes the picks away in
  there. The pane says so, since "none" would read as nothing picked.

Which effects are picks. The client has 111 icons for them, and PICKS holds
110: the 104 ids seen in the logs, 97 picked by the logging player and 7 by
partners alone, and those of the six more that the client's texts match to
an icon by what they do. No text matches the last icon
(vision_utility_morasgift). A pick a later patch adds gets its
logged name and no text. Its icon does not tell it: a pick's effects carry
the icon too (an Apocryphal Emissary's Minor Protection, a Regenerating
Bastion's shield), on the other player as well, as the area an Energetic
Expiration leaves was on a partner who had not picked it. So an id the table
lacks is a pick in two cases:

- A pick line named it (Transformations.told): those name nothing else.
- Its icon is not in the table either, and no lower id has that icon. All 71
  effects with a pick's icon that the 36 runs describe have a higher id than
  the pick. The line's order does not tell: of 227 lines with both, 173 had
  the effect first.

Through the engine the same runs give 2,840 fights in the Archive. The
logging player's entry is exactly the picks held in all 2,754 of a run read
from its beginning and outside the side rooms, the counts too; it is empty in
the 29 in a side room; and 54 of the 57 of the one log that begins inside a
run have picks. Every pick of either player was in the table.

The texts are the client's descriptions (en.lang, table 132143172 by ability
id, read from the installed game on 2026-12-31), shortened. All of them
leave their figures to placeholders, which the log does not fill, so the
texts have none but the few the client writes out. "(stacks)" is a Vision
whose description gives its worth per stack.
"""

from collections.abc import Container, Iterable, Mapping

VERSE, VISION = "verse", "vision"
KINDS = (VERSE, VISION)

_CRYSTALLINE = "three Crystalline Visions open the Ice Avatar Verse"
_FEROCIOUS = "three Ferocious Visions open the Werewolf Behemoth Verse"
_NECROTIC = "three Necrotic Visions open the Undead Avatar Verse"
_SCORCHING = "three Scorching Visions open the Iron Atronach Verse"

# ability id -> (icon stem, name, what it does); the stem's first word is
# the kind
PICKS: dict[str, tuple[str, str, str]] = {
    # Verses, offensive
    "193597": ("verse_offense_armorshred", "Beatdown",
               "Heavy Attacks lower the enemy's Physical and Spell Resistance"),
    "200018": ("verse_offense_assaultmastery", "Archival Assault",
               "Your Assault skills deal more damage"),
    "193977": ("verse_offense_augmentedareas", "Augmented Areas",
               "Your area of effect abilities deal more damage"),
    "200017": ("verse_offense_classbrilliance", "Class Embodiment",
               "Your class skills deal more damage"),
    "193551": ("verse_offense_colddemise", "Cold Blast",
               "Every so often an enemy you defeat shatters and damages the enemies near it"),
    "200020": ("verse_offense_divergence", "Magical Multitudes",
               "A ground area effect of yours or an ally's sends out four paths of damaging energy"),
    "193984": ("verse_offense_exsanguinate", "Exsanguinate",
               "Your direct damage abilities make enemies bleed"),
    "221194": ("verse_offense_fireorbs", "Fire Orb",
               "Fire Orbs appear near you, each with a tether that damages the enemies it crosses"),
    "191849": ("verse_offense_flameaura", "Flame Aura",
               "You damage the enemies around you"),
    "200075": ("verse_offense_frenziedzeal", "Frenzied Zeal",
               "Light Attacks deal more damage, and more again for a time after ten of them"),
    "200093": ("verse_offense_guardianofdecay", "Guardian of Pestilence",
               ("A guardian fights with you until it perishes; you or an ally can detonate its "
                "corpse, which leaves a damaging plague")),
    "200016": ("verse_offense_guildsuperiority", "Guild Superiority",
               "Your guild skills deal more damage, more for each one slotted"),
    "200045": ("verse_offense_orbitingechoes", "Orbiting Echoes",
               "Up to three orbs circle you; an enemy they hit takes more damage from them each time"),
    "192848": ("verse_offense_plagueexpulsion", "Pustulent Globs",
               ("A defeated enemy can leave a pustule to throw: it damages the enemies it lands on, "
                "who take more damage for a time")),
    "192667": ("verse_offense_swiftgale", "Swift Gale",
               "Light Attacks send out small ice storms"),
    "220184": ("verse_offense_tempest", "Tempest",
               "Call a Tempest Caller, whose storm and lightning damage nearby enemies"),
    "220189": ("verse_offense_transformation_undeadavatar", "Undead Avatar",
               ("Become an undead avatar: more damage done, less taken, stronger with each enemy "
                "slain, and it calls the dead to fight")),
    "191802": ("verse_offense_transformation_werewolfbehemoth", "Werewolf Behemoth",
               "Become a Werewolf Behemoth: more health, damage and speed, less damage taken"),
    "192992": ("verse_offense_weaponsupremacy", "Archival Weaponry",
               "Your weapon skills deal more damage, more for each one slotted"),
    "200015": ("verse_offense_worldprowess", "Archival Worldliness",
               "Your world skills deal more damage"),
    # Verses, defensive
    "200202": ("verse_defense_defensivemaneuver", "Defensive Maneuver",
               "After a block, Roll Dodge costs nothing for a time"),
    "193749": ("verse_defense_enhancedremedy", "Enhanced Remedy",
               "You heal for more"),
    "201472": ("verse_defense_enticingpurveyor", "Eye Catching",
               ("Summon a Knower's Eye that draws enemies away from you; destroyed, it lowers the "
                "damage nearby enemies deal")),
    "200204": ("verse_defense_fortifieddexterity", "Fortified Dexterity",
               "After a dodge, blocking costs less for a time"),
    "194179": ("verse_defense_headondefense", "Head-On Defense",
               "You take less direct damage"),
    "220160": ("verse_defense_mirroredruin", "Reflected Ruin",
               "Blocking heals your party and stores the damage blocked; Bash releases it"),
    "220730": ("verse_defense_phalanx", "Phalanx",
               ("Call a wall of soldiers that staggers nearby enemies and shields you while you "
                "stand behind it")),
    "194166": ("verse_defense_proximitydilution", "Archival Evasion",
               "You take less damage from area effects"),
    "194153": ("verse_defense_reactivecurse", "Reactive Curse",
               ("Block an enemy's attack, then hit it with a full Heavy Attack, and it deals less "
                "damage for a time")),
    "194138": ("verse_defense_rebirth", "Rebirth",
               "Once, when you die, you come back, with a wave that damages and stuns enemies"),
    "191936": ("verse_defense_redoubt", "Sequential Shield",
               "You gain a damage shield every so often"),
    "194030": ("verse_defense_regeneratingbastion", "Regenerating Bastion",
               ("Up to three shields build up around you, each lowering the damage you take; remove "
                "one for an area of damage shields")),
    "194058": ("verse_defense_restorativeelixirs", "Restorative Elixirs",
               "Slain enemies leave an elixir that heals the players near it"),
    "200236": ("verse_defense_restorativeimmunity", "Restorative Enabling",
               "Your critical heals leave an area in which allies cannot be disabled"),
    "200175": ("verse_defense_reverberatingbonds", "Redirecting Bonds",
               "Break Free lowers the damage you take and slows nearby enemies for a time"),
    "195038": ("verse_defense_shackledresolve", "Shackled Resolve",
               ("Up to ten nearby enemies are linked to you, each lowering the damage you take; the "
                "link can be turned into a damage shield")),
    "193711": ("verse_defense_siphoningvigor", "Siphoning Vigor",
               "Slain enemies give you a Major buff"),
    "202134": ("verse_defense_transformation_iceavatar", "Ice Avatar",
               ("Become an Ice Avatar: more health, magicka, stamina and speed, and it freezes "
                "enemies")),
    "193692": ("verse_defense_transfusion", "Transfusion",
               "Your damage over time heals you"),
    # Verses, utility
    "200306": ("verse_utility_bountifulresources", "Bountiful Resources",
               "Full Heavy Attacks restore health, magicka and stamina and give ultimate"),
    "220195": ("verse_utility_extravagantelixirs", "Extravagant Elixirs",
               ("Drinking a potion showers elixirs on enemies, who shrink, deal less damage and take "
                "more for a time")),
    "200521": ("verse_utility_fortress", "Unwitting Fortress",
               "A nearby enemy gives you and your allies damage shields until it is slain"),
    "200941": ("verse_utility_gildedsleight", "Gilded Sleight",
               "Every so often an enemy is marked: charge it to damage it and scatter its gold"),
    "194192": ("verse_utility_glamorousscholar", "Glamorous Scholar",
               "Dodging an attack summons a book that charms nearby enemies"),
    "220193": ("verse_utility_graspinglimbs", "Grasping Limbs",
               ("Every so often skeletal hands hold nearby enemies in place, each restoring magicka "
                "and stamina")),
    "195928": ("verse_utility_intensifyhealth", "Vital Expiration",
               "Slain enemies leave an area that raises allies' maximum health"),
    "194181": ("verse_utility_intensifymagicka", "Magical Expiration",
               "Slain enemies leave an area that raises allies' maximum magicka"),
    "194183": ("verse_utility_intensifystamina", "Energetic Expiration",
               "Slain enemies leave an area that raises allies' maximum stamina"),
    "200311": ("verse_utility_mightybash", "Mighty Bash",
               "Bash stuns, and interrupting an enemy sets off an explosion"),
    "193758": ("verse_utility_surgeofmagicka", "Magicka Renewal",
               "Slain enemies leave an area that restores your magicka to full"),
    "194062": ("verse_utility_surgeofstamina", "Stamina Renewal",
               "Slain enemies leave an area that restores your stamina to full"),
    "220194": ("verse_utility_temporalspeed", "Temporal Speed",
               "You move faster and leave echoes that slow nearby enemies"),
    "200412": ("verse_utility_tomeshellpurveyor", "Tomefoolery",
               "A Tomeshell goes with you, gives nearby allies ultimate and mangles nearby enemies"),
    "196018": ("verse_utility_transformation_ironatronach", "Iron Atronach",
               "Become an Iron Atronach: less damage taken, and nearby enemies burn"),
    # Visions, offensive
    "222413": ("vision_offense_adaptiveconqueror", "Adaptive Conqueror",
               ("You deal more damage the more ultimate you have, 5% more again at 500, but "
                "ultimates cost more (stacks)")),
    "201012": ("vision_offense_adherentcarnage", "Well-Trained Command",
               "Your pets deal more damage to enemies within 50 meters (stacks)"),
    "200790": ("vision_offense_augmentedharm", "Lasting Harm",
               "Your single target damage over time lasts longer (stacks)"),
    "200359": ("vision_offense_brawlingadvantage", "Brawling Advantage",
               "More critical chance with physical, poison, disease and bleed attacks (stacks)"),
    "200399": ("vision_offense_brawlingblitz", "Brawling Blitz",
               "More critical damage with physical, poison, disease and bleed attacks (stacks)"),
    "200494": ("vision_offense_crystallinestrikes", "Crystalline Strikes",
               f"Your frost attacks deal more damage; {_CRYSTALLINE}"),
    "200421": ("vision_offense_ferociousstrikes", "Ferocious Strikes",
               f"Your physical and bleed attacks deal more damage; {_FEROCIOUS}"),
    "200742": ("vision_offense_hammeringblows", "Persistent Pain",
               "Your physical, poison, disease and bleed damage over time is increased (stacks)"),
    "200180": ("vision_offense_intensifiedsphere", "Powerful Domain",
               "Your area effects deal more damage (stacks)"),
    "200798": ("vision_offense_magnifieddestruction", "Targeted Ire",
               "You deal more damage to bosses (stacks)"),
    "220563": ("vision_offense_necroticstrikes", "Necrotic Strikes",
               f"Your magic attacks deal more damage; {_NECROTIC}"),
    "200686": ("vision_offense_piercingperfection", "Piercing Perfection",
               "More offensive penetration (stacks)"),
    "200679": ("vision_offense_scorchingstrikes", "Scorching Strikes",
               f"Your fire attacks deal more damage; {_SCORCHING}"),
    "220765": ("vision_offense_stormprojection", "Storm Projection",
               ("More shock damage (stacks), and your direct attacks arc a bolt of lightning to "
                "another enemy")),
    "200291": ("vision_offense_talismanicedge", "Lethal Sorcery",
               "More critical chance with magic, flame, frost and shock attacks (stacks)"),
    "200370": ("vision_offense_talismanicrush", "Thaumic Boom",
               "More critical damage with magic, flame, frost and shock attacks (stacks)"),
    "200728": ("vision_offense_thumpingthaumaturgy", "Thumping Thaumaturgy",
               "Your magic, flame, frost and shock damage over time is increased (stacks)"),
    "200714": ("vision_offense_unyieldingfocus", "Painful Proficient",
               "You deal more direct damage (stacks)"),
    "200904": ("vision_offense_woundingprowess", "Focused Efforts",
               "You apply status effects more often, and they deal more damage (stacks)"),
    # Visions, defensive
    "222405": ("vision_defense_adaptivedefense", "Adaptive Defender",
               "You take less damage the more health you are missing, up to a limit (stacks)"),
    "220775": ("vision_defense_apocryphalharbinger", "Apocryphal Emissary",
               ("An emissary from Apocrypha fights with you and gives you a lasting boon, and Bash "
                "costs less (stacks)")),
    "197694": ("vision_defense_armoredshell", "Armored Shell",
               "You take less damage over time (stacks)"),
    "200022": ("vision_defense_bolsteredmending", "Bolstered Mending",
               "More critical healing chance (stacks)"),
    "199997": ("vision_defense_crystallinefortification", "Crystalline Fortification",
               f"You take less frost damage; {_CRYSTALLINE}"),
    "197522": ("vision_defense_curativevigor", "Curative Vigor",
               "You heal for more (stacks)"),
    "200142": ("vision_defense_effortlessacrobatics", "Effortless Acrobatics",
               "Dodging costs less (stacks)"),
    "200051": ("vision_defense_energizedsalve", "Energized Salve",
               "Your critical heals heal for more (stacks)"),
    "199990": ("vision_defense_ferociousfortification", "Ferocious Fortification",
               f"You take less physical and bleed damage; {_FEROCIOUS}"),
    "193146": ("vision_defense_hardenedward", "Tempered Ward",
               "Your damage shields are stronger (stacks)"),
    "197652": ("vision_defense_heartyhaleness", "Hearty Vitality",
               "More maximum health (stacks)"),
    "220557": ("vision_defense_necroticfortification", "Necrotic Fortification",
               f"You take less magic damage; {_NECROTIC}"),
    "200127": ("vision_defense_preservingaegis", "Effortless Aegis",
               "Blocking costs less (stacks)"),
    "197684": ("vision_defense_refinedrestoration", "Refined Restoration",
               "More health recovery (stacks)"),
    "200135": ("vision_defense_retainingendurance", "Unrestrained Endurance",
               "Break Free costs less (stacks)"),
    "200004": ("vision_defense_scorchingfortification", "Scorching Fortification",
               f"You take less fire damage; {_SCORCHING}"),
    "200150": ("vision_defense_sorcerousbulwark", "Mystical Ward",
               "You take less magic, flame, frost and shock damage (stacks)"),
    "200164": ("vision_defense_sustainedprotection", "Restorative Protection",
               "Your healing over time and damage shields last longer (stacks)"),
    "199960": ("vision_defense_sweepingguard", "Sweeping Guard",
               "You take less damage from area effects (stacks)"),
    "220770": ("vision_defense_thorns", "Prickly Retort",
               "Enemies near you that hit you directly take damage (stacks)"),
    # Visions, utility
    "222418": ("vision_utility_adaptiveathlete", "Adaptive Athlete",
               "More magicka and stamina recovery the more you are missing, up to a limit (stacks)"),
    "220780": ("vision_utility_bottomlesstinctures", "Quickened Tinctures",
               "Potions are ready again sooner (stacks)"),
    "227170": ("vision_utility_bottomlesstinctures", "Quickened Tinctures",
               "Potions are ready again sooner (stacks)"),
    "202510": ("vision_utility_crystallinesupport", "Crystalline Support",
               f"Frost bursts out around you now and then and slows enemies; {_CRYSTALLINE}"),
    "201443": ("vision_utility_extendedfavor", "Extended Favor",
               "Your Major and Minor effects last longer (stacks)"),
    "202743": ("vision_utility_ferocioussupport", "Ferocious Support",
               f"Heavy Attacks make enemies bleed; {_FEROCIOUS}"),
    "201341": ("vision_utility_goldentouch", "Full Coffers",
               "You gain more gold (stacks)"),
    "201491": ("vision_utility_illustriousenchants", "Attuned Enchantments",
               "Your weapon enchantments are stronger (stacks)"),
    "201428": ("vision_utility_mightymagicka", "Magicka Reserves",
               "More maximum magicka (stacks)"),
    "201414": ("vision_utility_mightystamina", "Stamina Reserves",
               "More maximum stamina (stacks)"),
    "220568": ("vision_utility_necroticsupport", "Necrotic Support",
               f"Every enemy slain restores health, magicka and stamina; {_NECROTIC}"),
    "201400": ("vision_utility_revivifyingmagicka", "Archival Intelligence",
               "More magicka recovery (stacks)"),
    "201407": ("vision_utility_revivifyingstamina", "Archival Endurance",
               "More stamina recovery (stacks)"),
    "202804": ("vision_utility_scorchingsupport", "Scorching Support",
               ("In combat, lava pools can form at your feet that damage and slow enemies; "
                f"{_SCORCHING}")),
    "201474": ("vision_utility_swellingdaze", "Resolute Mind",
               ("Your crowd control immunity lasts longer (stacks), and Break Free restores health, "
                "magicka and stamina")),
    "201098": ("vision_utility_trainingexpertise", "Lessons Learned",
               "You gain more experience (stacks)"),
    "201435": ("vision_utility_untoldreadiness", "Boundless Potential",
               "Ultimates cost less (stacks)"),
    "201504": ("vision_utility_viciouspoisons", "Vicious Poisons",
               "Your weapon poisons are stronger (stacks)"),
}

# The Verses that wait to be used and turn the player into something: the
# PLAYER_INFO line does not list them (see the module)
TRANSFORMATIONS = frozenset({"202134", "191802", "220189", "196018"})

# What the line lists while a form is up -> the Verse it comes from
AVATAR_EFFECTS = {
    "196020": "196018",  # Iron Atronach
    "220811": "220189",  # Undead Avatar
    "212060": "202134",  # Avatar's Aegis, an Ice Avatar's
    "212061": "202134",
}

# The table's icons: an id it lacks that has one is a pick's effect
TEXTS = {(stem, name): text for stem, name, text in PICKS.values()}
KNOWN_ICONS = frozenset(stem for stem, _name in TEXTS)

# The side rooms' maps, by the start of the last part of the texture
# MAP_CHANGED names, in lower case
SIDE_ROOM_MAP = "u40_tomehold_secret"


def in_side_room(texture) -> bool:
    """Whether the map drawn from *texture* is one of the Archive's side
    rooms, where the game takes the Verses and Visions away."""
    name = str(texture or "").replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name.startswith(SIDE_ROOM_MAP)


def _count(levels: list, place: int) -> int:
    """How often the pick at *place* of the line was picked, by the list
    beside it; 1 where that says nothing."""
    try:
        return max(1, int(levels[place]))
    except (IndexError, TypeError, ValueError):
        return 1


def _outside_the_table(ability_id: str, icons: Mapping[str, str], told: Container[str]) -> bool:
    """Whether *ability_id*, which the table lacks, is a pick all the same
    (see the module): one the pick lines *told* of, or the lowest id with an
    icon the table lacks too."""
    stem = icons.get(ability_id) or ""
    if not stem.startswith(("verse_", "vision_")):
        return False
    if ability_id in told:
        return True
    return stem not in KNOWN_ICONS and not any(
        other_stem == stem and (len(other), other) < (len(ability_id), ability_id)  # as numbers
        for other, other_stem in icons.items())


def listed(effect_ids: Iterable[str], levels: Iterable[str],
           icons: Mapping[str, str], names: Mapping[str, str],
           transformed: Iterable[str] = (), told: Container[str] = ()) -> list[list]:
    """The Verses and Visions among a PLAYER_INFO line's *effect_ids*, with
    its *levels* beside them, as [kind, name, count, text]: the Verses, then
    the Visions, the most picked first, each by name. *icons* and *names*:
    the log's icon stem and name of each ability id. *transformed*: the
    transformation Verses held, which the line does not list. *told*: the
    ids that the pick lines read so far have named, which are picks whatever
    the table says. A pick the table lacks has its logged name, and a text
    only where the table has that name with its icon."""
    levels = list(levels)
    picks: dict[tuple, list] = {}  # (icon stem, name) -> the pick
    for place, ability_id in enumerate(map(str, effect_ids)):
        known = PICKS.get(AVATAR_EFFECTS.get(ability_id, ability_id))
        if known is not None:
            stem, name, text = known
        elif _outside_the_table(ability_id, icons, told):
            stem, name = icons[ability_id], names.get(ability_id) or ability_id
            text = TEXTS.get((stem, name), "")
        else:
            continue
        picks[stem, name] = [stem.split("_", 1)[0], name, _count(levels, place), text]
    for ability_id in transformed:
        stem, name, text = PICKS[ability_id]
        picks[stem, name] = [stem.split("_", 1)[0], name, 1, text]
    for pick in picks.values():
        if pick[0] == VERSE:
            # A Verse is up or it is not: what the line counts for one is
            # its effect's own stacks (the Undead Avatar's enemies slain)
            pick[2] = 1
    return sorted(picks.values(), key=lambda pick: (KINDS.index(pick[0]), -pick[2], pick[1]))


class Transformations:
    """The transformation Verses the logging player holds, from the
    ENDLESS_DUNGEON_BUFF_ADDED and _REMOVED lines. A Verse goes with its
    stage, and its _REMOVED line is not read once the run is left or its log
    ends, so the engine clears them there: none is better than a wrong one.

    Also every id those lines have named (*told*): a pick is a pick in the
    next run and for the partner too, so clear() leaves these."""

    def __init__(self):
        self._held: set[str] = set()
        self.told: set[str] = set()

    def added(self, ability_id) -> None:
        self.told.add(str(ability_id))
        if str(ability_id) in TRANSFORMATIONS:
            self._held.add(str(ability_id))

    def removed(self, ability_id) -> None:
        self._held.discard(str(ability_id))

    def clear(self) -> None:
        self._held.clear()

    def run_named(self, before, now) -> None:
        """A line named the run the log is in, *now*, where *before* was
        followed (None: none known). Another run, or none, has none of the
        Verses held; a run that only now gets its name, in a log that begins
        inside it, keeps them."""
        if now is None or before not in (None, now):
            self.clear()

    def ids(self) -> list[str]:
        return sorted(self._held)


def fight_field(players: Iterable, side_room: bool) -> dict:
    """A fight entry's verses_visions, from the records of the *players* who
    were there: the ones a PLAYER_INFO came for in it, the logging player
    first."""
    told = [player for player in players if player.archive_picks is not None]
    return {"side_room": bool(side_room),
            "players": [{"name": player.get_display_name(), "is_local": bool(player.is_local),
                         "picks": player.archive_picks}
                        for player in sorted(told, key=lambda player: not player.is_local)]}
