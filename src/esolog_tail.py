#!/usr/bin/env python3
"""
ESO Encounter Log Analyzer engine.

Monitors ESO encounter logs and analyzes combat encounters. This module is
presentation-free: results are emitted through the AnalyzerListener interface
(see engine_events.py) for the GUI frontend and tests to consume.
"""


import contextlib
import os
import shutil
import sys
import time
import csv
import io
import json
import re
from pathlib import Path
from collections import Counter, defaultdict, deque
from typing import Callable, Dict, List, Optional, Tuple, Set
from gear_set_database import gear_set_db
from fight_history import FightHistory, FightHistoryEntry  # noqa: F401  FightHistory: the tests import it from here
from engine_events import ListenerMixin
from log_freshness import is_end_log, parse_relative_ms, status_from_tracking
from damage_kinds import (CAST_RESULTS, HEALTH_RESULTS, SHIELDED_RESULT, CastIndex, TakenTally,
                          area_of, healing_done)
from data_staleness import DataCheckTracker
from death_recap import (DEATH_RESULTS, HEALTH_CAUSE, KILLING_HIT_RESULTS, SUBZONE_DEATH,
                         DeathRecapRecorder, HEAL_RESULTS, RECAP_RESULTS)
from effect_rules import EffectTracker, Rule, boss_hit_window, extract_effect_fields
from boss_units import is_fight_boss
from build_issues import (
    GROUP_BUFF_EFFECT_IDS, GROUP_BUFF_SET_OF_EFFECT, STAR_PROC_IDS, BreachRow, BuildIssueTracker,
    CrusherRow,
    GroupBuffCredit, PROC_EFFECT_IDS, TANK_ARMOR, TANK_TOOLS,
    build_in_use, fired_proc_sets, food_findings, group_buff_sets_worn, group_buff_shares, only_bar, stars_slotted,
    structural_findings, tank_breach_findings, tank_crusher_findings,
    tank_sign as build_tank_sign, wears_oakensoul, worn_proc_sets,
)
from group_issues import (MAJOR_COURAGE, MAJOR_COURAGE_IDS, GroupFight, GroupMember,
                          group_findings, tank_says_crusher)
from scribing import ScribingTracker, slot_fields
from player_build import (build_fields, food_ids, has_restoration_staff, is_mythic_set,
                          is_two_handed, normal_set_name, race_name)
from misfortunes import run_misfortunes
from presence import line_replaces, present_share
import anon_names
import archive_run
import boss_encounters
import casts
import companions
import credit
import credit_table
import deluge
import fight_blocks
import fight_casts
import fight_events
import fight_locator
import fight_opener
import healing_sources
import pen_crit
import pools
import pull_outcome
import resources
import set_text
import split_retention
import trial_result
import verses_visions
import werewolf
from unread_lines import UnreadLines, place
from waiting_hits import FIGHT_ON_MS, GroupHit, WaitingHits, take_damage_figures


def _console(*args, **kwargs):
    """Best-effort console output, for the few error reports a run from a
    terminal still prints (the rest went with the terminal, issue #331).

    Safe in windowed (no-console) builds where stdout may be unusable.
    """
    try:
        print(*args, **kwargs)
    except Exception:
        pass

# Design: A death just after END_COMBAT. The blow that kills the last player
# standing ends combat, and that player's
# death event is written after END_COMBAT (about 85 ms later in live logs).
# A player death this soon after END_COMBAT belongs to the fight that just ended.
LATE_DEATH_GRACE_MS = 1000

# Design: Fights the game cuts in two. The game ends and restarts combat in
# the middle of a fight, most often when
# the logging player is resurrected: END_COMBAT, then BEGIN_COMBAT a moment
# later. 48 logs of April to October 2026 held 53 such pairs, 0 to 484 ms
# apart, 45 of them straight after the player accepted a resurrection. A
# BEGIN_COMBAT this soon after END_COMBAT continues that fight when an enemy
# the group hit in the fight's last seconds is still alive; none of the 51
# pairs between half a second and three seconds apart was the same pull.
# Later than that, it continues a boss fight when the group has fought on
# its enemies since and is still hitting one of them (waiting_hits.FIGHT_ON_MS,
# issue #162).
COMBAT_RESUME_MS = 1000
# Tideborn Taleria's Deluge as the lines name it (deluge)
DELUGE_MARKS = frozenset(map(str, deluge.MARKS))
DELUGE_EXPLOSIONS = frozenset(map(str, deluge.EXPLOSIONS))
# Units whose id was handed out again, kept for the fights' unit tables
# (fight_locator); past this many, those no fight could still need go
# (ESOLogAnalyzer._prune_replaced_units)
REPLACED_UNITS_KEPT = 256
# A fight shorter than this, BEGIN_COMBAT to END_COMBAT, is a blip: it takes
# none of the group's hits from before its line, which wait for the next
# line (see waiting_hits)
BLIP_MS = 1000
# Design: Taunts. The game puts one Taunt debuff on a taunted enemy whatever
# skill taunted, and writes a TAUNTED combat event that shares its cast
# tracking id with that skill's own cast and hits, which is how the skill is
# known: no list of taunt skills is needed, and a skill logged under another
# id (Destructive Clench with an ice staff is logged as Frost Clench) is
# matched to its bar slot by the icon the two share (mark_taunt_slots). The
# debuff's spans on each enemy give the uptime line's Taunt item through the
# default rule ``Taunt = 38254 on boss each`` (effect_rules): each boss's
# time under a taunt out of the time the group was hitting it, the pack's
# mobs out of their time in a fight without a boss. Checked on 1,361 taunts
# in twelve logs of October 2026.
TAUNTED = "TAUNTED"
CAST_MEMORY = 4096  # casts remembered by tracking id; a taunt follows its cast within ms
ENGAGED_ENEMY_MS = 10000
# The results that count as the group hitting an enemy
ENEMY_HIT_RESULTS = frozenset(
    ('DAMAGE', 'CRITICAL_DAMAGE', 'DOT_TICK', 'DOT_TICK_CRITICAL', 'BLOCKED_DAMAGE'))
# Design: What counts as damage. A hit on an enemy is written with one of
# several results, and the dps figures sum the hit value of these: DAMAGE
# and CRITICAL_DAMAGE (direct hits), DOT_TICK and DOT_TICK_CRITICAL (each
# tick of a damage-over-time effect), BLOCKED_DAMAGE (what got through a
# blocking enemy) and DAMAGE_SHIELDED (what an enemy's damage shield
# absorbed). That is the set Combat Metrics (LibCombat) sums for damage
# done, and matches ESO Logs, which counts absorbed damage as damage done.
# Not counted: IMMUNE (the log writes a hit value the target never took),
# REFLECTED, FALL_DAMAGE, and the overflow field (overkill past the target's
# remaining health; Combat Metrics drops it too). Until 0.9.2 only the two
# direct-hit results counted: measured on 29 of Chris's split logs (990
# dungeon and arena fights, 34 trial fights) the ticks were 26% of all
# damage dealt, and the top player's dps in a boss fight of a minute or
# more was understated by a median 35% in dungeons and 52% in trials,
# up to 79%. Shield absorbs were 2% and blocked hits 0.2%.
DAMAGE_RESULTS = frozenset(
    ('DAMAGE', 'CRITICAL_DAMAGE', 'DOT_TICK', 'DOT_TICK_CRITICAL',
     'BLOCKED_DAMAGE', 'DAMAGE_SHIELDED'))
# An enemy's results on the group that meet it (see _note_enemy_met): the
# opener's monster acts, less a shield absorb, which names the shield (the
# partner line after it names the attack), and a DoT tick, applied earlier
ENEMY_ACT_RESULTS = ((DAMAGE_RESULTS | fight_opener.MONSTER_EXTRA_RESULTS | {fight_opener.CAST})
                     - {fight_opener.SHIELDED} - fight_opener.DOT_RESULTS)
# Design: Dps time. Every dps figure divides by the span of the hits it
# sums, first hit to last, floored at one second, and not by the fight time
# (BEGIN_COMBAT to END_COMBAT), because that is Combat Metrics' definition
# (LibCombat's dpstime) and the number players compare against. A player's
# dps is their damage over the span of their own hits, a boss figure the
# boss damage over the span of the hits on the bosses, the group's over the
# span of the group's. The fight time is still what the history line and
# header show; the header adds the group's dps time when it differs. The
# long form, with what Combat Metrics does about overkill, shields, pets
# and the breakdown by ability, is damage_stats' module docstring.

# Import our ESO analysis modules
from damage_stats import FightDamage, dps as dps_over
from eso_sets import (MAX_MASTERIES, ESOSubclassAnalyzer, lines_from_passives, mastery_effect_table,
                      mastery_of_effect, skill_lines_of)

# A player's class as a fight's row writes it ('class_abbr'), by the classId
# of their UNIT_ADDED line. The game writes no other class id for a player
# but 0, which reads '?' (every raw log of the maintainer's, 2025-09 to
# 2026-12: 679 of 8,981 players' UNIT_ADDED lines, 4 of whose units ever
# had a PLAYER_INFO line and so a row; no unit's class changed on
# UNIT_CHANGED). gui.class_icons draws the game's icon for each word
CLASS_ABBR = {
    "1": "DK", "2": "Sorc", "3": "NB", "4": "Warden",
    "5": "Necro", "6": "Templar", "117": "Arcanist"
}

# Set types that typically only have 1-2 piece bonuses (no 5pc bonus)
NO_FIVE_PIECE_SET_TYPES = {
    "LIBSETS_SETTYPE_MYTHIC",      # 1 piece only
    "LIBSETS_SETTYPE_MONSTER",     # 2 pieces only
    "LIBSETS_SETTYPE_ARENA",       # Usually 2 pieces (weapon sets)
}

def has_five_piece_bonus(set_name: str) -> bool:
    """Check if a set has a 5-piece bonus using the gear set database."""
    from gear_set_data import SET_INFO

    # The set type from the pre-generated database, a perfected set looked
    # up as its normal version
    info = SET_INFO.get(normal_set_name(set_name)) or SET_INFO.get(set_name)
    if info:
        return info.get('set_type', '') not in NO_FIVE_PIECE_SET_TYPES

    # Default: assume it has 5pc bonus unless proven otherwise
    return True

class ESOLogEntry:
    """Represents a single log entry from the ESO encounter log."""

    def __init__(self, timestamp: int, event_type: str, fields: List[str], original_line: str = ""):
        self.timestamp = timestamp
        self.event_type = event_type
        self.fields = fields
        self.original_line = original_line

    @classmethod
    def parse(cls, line: str) -> Optional['ESOLogEntry']:
        """Parse a single log line into an ESOLogEntry."""
        try:
            # Split on comma, handle potential quoting
            reader = csv.reader(io.StringIO(line))
            fields = next(reader)

            if len(fields) < 2:
                return None

            event_type = fields[1]

            # Check if the third field is a timestamp (numeric)
            if len(fields) >= 3:
                try:
                    timestamp = int(fields[2])
                    # For certain events, the third field is not a timestamp
                    if event_type in ["UNIT_ADDED", "UNIT_CHANGED", "COMBAT_EVENT", "EFFECT_CHANGED", "BEGIN_CAST", "END_CAST", "ABILITY_INFO", "HEALTH_REGEN", "ENDLESS_DUNGEON_BEGIN", "ENDLESS_DUNGEON_STAGE_END", "ENDLESS_DUNGEON_BUFF_ADDED", "ENDLESS_DUNGEON_BUFF_REMOVED", "ENDLESS_DUNGEON_END", "ENDLESS_DUNGEON_INIT"]:
                        # These events don't have timestamps, use line number as timestamp
                        line_number = int(fields[0]) if fields[0].isdigit() else 0
                        return cls(line_number, event_type, fields[2:], line)
                    else:
                        # These events have timestamps
                        return cls(timestamp, event_type, fields[3:], line)
                except ValueError:
                    # Third field is not a timestamp, treat as data field
                    return cls(0, event_type, fields[2:], line)
            else:
                # No timestamp field, use line number as relative timestamp
                line_number = int(fields[0]) if fields[0].isdigit() else 0
                return cls(line_number, event_type, fields[2:], line)
        except (ValueError, IndexError, StopIteration):
            return None


# What the log has in place of a name, a handle or an id it does not give
_NOT_GIVEN = (None, '""', '', '0')


class PlayerInfo:
    """Stores information about a player character."""

    def __init__(self, unit_id: str, name: str, handle: str, class_id: str = None):
        self.unit_id = unit_id  # From UNIT_ADDED
        self.name = name
        self.handle = handle
        self.class_id = class_id
        self.equipped_abilities: Set[str] = set()
        self.front_bar_abilities: List[str] = []
        self.back_bar_abilities: List[str] = []
        # Per-slot detail for the GUI ({'id', 'name', 'icon'}, plus the
        # scribing.slot_fields of a scribed skill), aligned with the name
        # lists above
        self.front_bar_slots: List[Dict[str, str]] = []
        self.back_bar_slots: List[Dict[str, str]] = []
        self.gear: Dict[str, List[str]] = {}
        # Ability ids of the long-term effects PLAYER_INFO lists (mundus
        # boon, food, passives), for the build window
        self.long_term_effects: List[str] = []
        # Class Mastery names seen firing from this player this session: a
        # proc mastery is never in the list above (eso_sets)
        self.masteries_seen: List[str] = []
        self.race_id: str = ""  # from UNIT_ADDED
        # The game's isLocalPlayer flag on UNIT_ADDED: the player whose
        # client writes the log (the "self" scope of effect_rules)
        self.is_local: bool = False
        self.last_seen = 0
        # Who the player is and when they were here (presence.py): the
        # character id from UNIT_ADDED, the game's isGroupedWithLocalPlayer
        # flag, the log time of the UNIT_ADDED that brought them into the
        # zone, and of the UNIT_REMOVED that took them out (None while here)
        self.character_id: str = ""
        self.grouped: bool = False
        self.joined_at: int | None = None
        self.left_at: int | None = None
        # The game's playerPerSessionId from UNIT_ADDED, theirs for the
        # logging session; and for a player the log gives no name, the
        # letter kept for them from when the log shows them grouped, with
        # the session's letters it is one of, which say whether letters are
        # shown yet (anon_names)
        self.session_id: str = ""
        self.anon_letter: str = ""
        self.anon_book: anon_names.AnonLetters | None = None
        # The unit ids the player came back on in this fight (rule 3), the
        # latest of their unit ids, and whether a monster was given the
        # record's own unit id (rule 2); and the log time they last came back
        self.alias_ids: set[str] = set()
        self.returned_at: int | None = None
        self.latest_unit_id: str = unit_id
        self.id_released: bool = False
        # Back on another character of the same account: listed before its
        # PLAYER_INFO when grouped with the logging player (rule 4)
        self.switched_character: bool = False
        # The latest PLAYER_INFO gave no bars and the ones held are an
        # earlier line's: the game was not holding the member as that combat
        # started, and they are listed in the fights they take part in
        # (presence.py, "A member the game gives no bars for")
        self.bars_withheld: bool = False
        # The game wrote a werewolf bar in place of one of the bars held,
        # which is dropped: that bar is unknown, not empty (werewolf.py)
        self.bar_replaced: bool = False

        # Resource tracking: the highest values read in the fight, on the
        # player's casts made outside the ultimates that swell them
        # (pools.py)
        self.max_health: int = 0
        self.max_magicka: int = 0
        self.max_stamina: int = 0
        # Those ultimates' effects up on the player (effect id -> the log
        # time of its last line, and of the last fade under pools.FADED_AT),
        # and the pools of their last fight in the zone that read any
        self.forms: dict[str, int] = {}
        self.last_pools: tuple[int, int, int] = pools.NO_POOLS
        # Whether they were at this fight: a PLAYER_INFO came for them in it,
        # which the game writes for every member as combat starts, or they
        # came while it went on or took part (_players_there). A player with
        # none of these has left, though no line has said so yet (presence.py,
        # "A member the log has not let go of"). Asked anew at each
        # BEGIN_COMBAT (start_fight_roster)
        self.was_there: bool = False
        # Whether the game had them grouped with the logging player at any
        # moment of the fight. One who leaves the group in it (UNIT_CHANGED)
        # was of the fight's group all the same: 83 times in the 449 split
        # logs (December 2026). Asked anew with was_there
        self.grouped_in_fight: bool = False
        # The Verses and Visions the fight's first PLAYER_INFO of theirs
        # lists in the Infinite Archive (verses_visions.listed), None
        # before one came for them in it. Asked anew with was_there
        self.archive_picks: list[list] | None = None

        # Champion Points
        self.champion_points: int = 0

    def update_resources(self, health: int = None, magicka: int = None, stamina: int = None):
        """Update maximum resource values."""
        if health is not None and health > self.max_health:
            self.max_health = health
        if magicka is not None and magicka > self.max_magicka:
            self.max_magicka = magicka
        if stamina is not None and stamina > self.max_stamina:
            self.max_stamina = stamina

    def pools(self) -> tuple[int, int, int]:
        """The player's (health, magicka, stamina) for the fight: what its
        row shows and its role is read from (pools.settle)."""
        return pools.settle((self.max_health, self.max_magicka, self.max_stamina),
                            self.last_pools)

    def reset_resources(self):
        """Start a new fight's readings. What the last fight read, and the
        casts since, is kept for a fight that reads nothing (pools.py),
        through any number of them; the forms that are up stay up."""
        read = (self.max_health, self.max_magicka, self.max_stamina)
        if any(read):
            self.last_pools = read
        self.max_health = 0
        self.max_magicka = 0
        self.max_stamina = 0

    def get_class_name(self) -> str:
        class_mapping = {
            "1": "Dragonknight",
            "2": "Sorcerer", 
            "3": "Nightblade",
            "4": "Warden",
            "5": "Necromancer",
            "6": "Templar",
            "117": "Arcanist"
        }
        return class_mapping.get(self.class_id, "Unknown")
    
    def get_class_skill_lines(self) -> List[str]:
        class_skill_lines = {
            "1": ["Ardent Flame", "Draconic Power", "Earthen Heart"],  # Dragonknight
            "2": ["Dark Magic", "Daedric Summoning", "Storm Calling"],  # Sorcerer
            "3": ["Assassination", "Shadow", "Siphoning"],  # Nightblade
            "4": ["Animal Companions", "Green Balance", "Winter's Embrace"],  # Warden
            "5": ["Bone Tyrant", "Grave Lord", "Living Death"],  # Necromancer
            "6": ["Aedric Spear", "Dawn's Wrath", "Restoring Light"],  # Templar
            "117": ["Herald of the Tome", "Soldier of Apocrypha", "Curative Runeforms"]  # Arcanist
        }
        return class_skill_lines.get(self.class_id, [])


    def masteries(self) -> List[str]:
        """The player's Class Mastery passives: those in the PLAYER_INFO
        list, then those seen firing this session (eso_sets)."""
        names = list(lines_from_passives(self.long_term_effects)[1])
        names.extend(name for name in self.masteries_seen if name not in names)
        return names

    def set_equipped_abilities(self, ability_names: Set[str]):
        """Set the equipped abilities from PLAYER_INFO."""
        self.equipped_abilities = ability_names

    def set_front_back_bar_abilities(self, front_bar: List[str], back_bar: List[str],
                                     front_slots: Optional[List[Dict[str, str]]] = None,
                                     back_slots: Optional[List[Dict[str, str]]] = None):
        """Set the front and back bar abilities from PLAYER_INFO."""
        self.front_bar_abilities = front_bar
        self.back_bar_abilities = back_bar
        self.front_bar_slots = list(front_slots or [])
        self.back_bar_slots = list(back_slots or [])

    def set_gear(self, gear_data: List[List[str]]):
        """Set the gear data from PLAYER_INFO."""
        self.gear = {}
        for gear_item in gear_data:
            if len(gear_item) >= 2:
                slot = gear_item[0]
                self.gear[slot] = gear_item

    def is_anonymous(self) -> bool:
        """Whether the log gives this player neither a handle nor a name."""
        return self.handle in _NOT_GIVEN and self.name in _NOT_GIVEN

    def get_display_name(self) -> str:
        """Get the display name for this player: the handle, else the
        character's name, else 'anon', or an anonymous group member's
        lettered name once letters are shown (anon_names)."""
        if self.handle and self.handle not in ['""', '', '0']:
            return self.handle
        elif self.name and self.name not in ['""', '', '0']:
            return self.name
        else:
            return self.lettered_name() or anon_names.ANON

    def kept_letter(self) -> str:
        """The letter kept for this player while the log gives them no
        name, shown or not (anon_names); '' for anyone else."""
        return self.anon_letter if self.is_anonymous() else ""

    def lettered_name(self) -> str:
        """'anon-a' for an anonymous group member once their session shows
        letters (anon_names); '' before that and for anyone else. Read
        from the session's letters each time, so every reader has the name
        as it is now and none keeps one from before the second member
        came."""
        book = self.anon_book
        if book is None or not book.shown:
            return ""
        letter = self.kept_letter()
        return anon_names.lettered(letter) if letter else ""

def infer_player_role(player: PlayerInfo, player_damage: int = 0, player_healing: int = 0, skill_line_role: str = None,
                      restoration_staff: bool = False, tank_sign: str | None = None) -> str:
    """Infer player role (T/H/D) from resources, weapon and healing heuristics.

    The largest pool decides. Stamina is a damage dealer. A player whose
    largest pool is magicka is a healer when they have a restoration staff
    equipped, or when they healed other players for more than the damage
    they dealt (which still finds a healer whose staff the bundled list
    does not know yet). Health is a tank when the build shows something of
    a tank's (*tank_sign*, below). With all three pools within a tenth of
    the largest, or none read, the slotted skills decide.

    Design (issue #315, decided by the maintainer on 2026-12-06): health as
    the largest pool does not make a tank; a tank's tools do. The app read
    a tank from the health pool alone, and asked "Is this a tank?" of the
    rows that had none of the tools (build_issues, issue #295). The issue
    blamed the reading: a pool is the highest value a player's casts carry
    in the fight, so one short rise in max health would decide the role,
    and the usual reading should be taken in its place. Measured over the
    423 split logs of 12 January to 6 December 2026, that is not the cause:

    - Read from each pool's median reading, 222 of the 61,630 player-fights
      with a reading leave the tank role and 269 enter it (from the value
      each pool held for the longest time, 243 and 270). Health was the
      largest pool at every cast of the fight in 12,681 of the 13,329 rows
      that read as a tank, and for under a quarter of the fight in 99. The
      stamina necromancer the issue names stays a tank in all 8 fights.
    - What lifts a damage dealer's health over their stamina is up for the
      whole fight. Between two casts of a player at most 3 s apart, max
      health fell by 1.5% or more 36,381 times; Minor Toughness, a tenth
      more max health from a group member, was lost in 6,770 and 7,023 of
      those spans (its two ids, 88490 and 88509) and health fell with it in
      98% and 91%, while it was refreshed 1.3 million times. The other
      effects that move it are few and small (a scribed banner +1,374,
      Leashing Soul +1,462, the Necromancer mastery Nothing Wasted +670,
      Prismatic Resonance: Red +5,039), and 22% of the falls came with no
      effect lost at all. So there is no reading without the rise to fall
      back on, as there is for the two ultimates (pools.py), and no list
      of effects to leave out.
    - The tools separate the two groups. Of 13,096 player-fights with
      health the largest pool (a fight two splits hold counted once),
      10,779 had a taunt logged this session, a taunt or pull on a bar, or
      a shield or ice staff (9,909 all three), and their health led the
      next pool by a median 1.91 times. The 2,317 with none led by a median
      1.10: 1,904 without a restoration staff dealt a median 1.20 of an
      equal share of the group's damage with stamina next and 0.88 with
      magicka next, their slotted skills a damage dealer's in 1,862; the
      413 with a staff dealt a median 0.24 or less however they are split,
      their skills a healer's in 302.
    - No size of lead does the same: 210 of the rows with a tool led by
      under 1.10 (174 of them holding a shield or ice staff and dealing a
      median 0.18, tanks), and 200 of the rows with none led by 1.5 or
      more, damage dealers and healers whose three pools are all small.

    The rule, for health the largest pool (*tank_sign* is
    build_issues.tank_sign's reading of the build):

    1. A tool (TANK_TOOLS): a tank.
    2. A build that cannot say there is none (None, and every caller that
       passes no sign): a tank, as before. That is no gear or no bars in
       the log, or a main-hand weapon the bundled table does not know.
       Armor of unknown weight is not such a gate, and is not counted
       heavy (build_issues.tank_sign has the gates and the measure).
    3. Otherwise a restoration staff: a healer, whichever of magicka and
       stamina is the larger (the 83 rows with stamina the larger had a
       healer's skills in 55 and dealt a median 0.24 and 0.01 of a share).
       More healing than damage is no sign without the staff here: the 4
       such rows had dealt nothing.
    4. Otherwise five or more heavy pieces (TANK_ARMOR): a tank. The
       maintainer's second decision, so that the two findings on such a
       player stay as they were: "Tank with no taunt or pull" with a small
       share of the damage (128 rows) and "Is this a tank?" with a larger
       one. The staff comes first: a healer in heavy armor was asked the
       question and told they were more likely a healer (104 rows).
    5. Otherwise a damage dealer.

    The role is one field, so every reader of it follows: the rows and
    their order, and the rules that ask for a role. Replayed against the
    main branch (618d364) over the same logs, 9,753 fights and 63,066 rows
    with the 230 fights two splits hold counted once: 2,189 rows differ, in
    their role and findings and nothing else, and no fight differs outside
    its rows. 1,583 tank rows became a damage dealer and 413 a healer
    (13,257 tank rows to 11,261, 257 players of a log); "Is this a tank?"
    went from 2,165 rows to 178, whose text now names the armor. Of the
    new damage dealers, 165 gained "No Minor Slayer" and 108 a finding for
    two to four heavy pieces, which the tank role had kept from them. 15
    tanks' "No tank applied Major Breach" names the changed role of the
    player who did apply it. "Tank with no taunt or pull" kept its 272.

    Left as they are: the pools a row shows (health is still its largest,
    in bold); the role from the slotted skills when the pools are level or
    unread (177 tank rows, all of unread pools, 176 with a tool); and a
    player with no taunt on a bar and no tank's weapon who taunts all the
    same, through a set's proc say: a tank from that fight to the end of
    the session (37 rows), as the findings already took them.

    Under Oakensoul Ring, which forbids swapping weapons, the skills and
    weapons that make a tank or a healer are those of the bar in use (issue
    #584; build_issues, "Under Oakensoul Ring, only the bar in use", has how
    it is found): the tools, the staff and the slotted skills. What is on no
    bar counts as before: a taunt logged this session, heavy armor, more
    healing than damage. Over the 444 split logs of 12 January to 22
    December 2026, with 278 wearers (counted once a log) in 4,472 fights, 7
    players in 71 fights had read as a tank by an ice staff (53) or a pull
    (18) on the other bar and 3 in 20 fights as a healer by a restoration
    staff there; all read as a damage dealer now, and no other role changes.
    The slotted skills decide 47 of the fights, all a damage dealer's on
    either reading.

    Args:
        player: PlayerInfo with max_health, max_magicka, max_stamina
        player_damage: Total damage dealt by this player
        player_healing: Total healing done to OTHER players
        skill_line_role: Role from ability-based inference (fallback)
        restoration_staff: Whether a restoration staff is on either bar, or
            under Oakensoul Ring on the one in use
        tank_sign: What the build shows of a tank (build_issues.tank_sign)

    Returns:
        'T' for tank, 'H' for healer, 'D' for DPS
    """
    h, m, s = player.pools()
    max_val = max(h, m, s)

    if max_val == 0:
        return skill_line_role[0].upper() if skill_line_role else 'D'

    # Check if ALL three resources are within 10% of the max — only then fall back
    # to ability-based role. Two-way near-ties fall through to the dominant-resource
    # checks below (e.g. h=30k, m=29.5k, s=5k should still read as tank).
    sorted_resources = sorted([h, m, s], reverse=True)
    if (sorted_resources[0] > 0
            and sorted_resources[1] / sorted_resources[0] >= 0.9
            and sorted_resources[2] / sorted_resources[0] >= 0.9):
        if skill_line_role:
            role_map = {'tank': 'T', 'healer': 'H', 'dps': 'D'}
            return role_map.get(skill_line_role.lower(), 'D')
        return 'D'

    if h == max_val:
        # Health the largest pool is a tank's with something of a tank's in
        # the build, and as before where the build cannot say
        if tank_sign is None or tank_sign == TANK_TOOLS:
            return 'T'
        if restoration_staff:
            return 'H'
        return 'T' if tank_sign == TANK_ARMOR else 'D'
    if s == max_val:
        return 'D'
    if m == max_val:
        if restoration_staff:
            return 'H'
        if player_healing > player_damage and player_healing > 0:
            return 'H'
        return 'D'
    return 'D'


def mark_taunt_slots(slots: List[dict], taunts: List[dict]) -> None:
    """Put 'taunt': True on each bar slot the player taunted with: the slot
    whose ability id a taunt names, or, for a taunt logged under an id no
    slot has, the slot that shares its icon (Destructive Clench taunts as
    Frost Clench, a separate id with the same icon)."""
    slotted = {str(slot.get("id", "")) for slot in slots}
    ids = {t["id"] for t in taunts}
    icons = {t["icon"] for t in taunts if t["icon"] and t["id"] not in slotted}
    for slot in slots:
        if str(slot.get("id", "")) in ids or (slot.get("icon") and slot["icon"] in icons):
            slot["taunt"] = True


# A ZeroRun (ESOLogAnalyzer._note_zero_state, issue #221): a list of when
# the player's state first read 0, the unit id it was seen on, the player's
# record, the fields that name the death (a waiting run's), its state,
# whether those fields are the hit that first showed the 0, and whether the
# player is getting up by their own revive (OWN_REVIVE_ABILITY_IDS, issue
# #223)
(ZERO_T0, ZERO_UNIT, ZERO_PLAYER, ZERO_FIELDS, ZERO_STATE, ZERO_HIT,
 ZERO_OWN_REVIVE) = range(7)
# Its states: waiting to be counted, a corpse from before the fight, named
# by a death line, counted from the 0
ZERO_WAIT, ZERO_OFF, ZERO_LINED, ZERO_COUNTED = "wait", "off", "lined", "counted"
# Lines that show a corpse at 0 as it is raised or gets up, where no wait
# for a death starts: a resurrection's combat results (the target), and the
# effects and casts of Revive (Death Dialog), Recently Revived, Resurrect,
# Resurrect Trigger and both of the Night Market's Wayshrine Revival
REVIVE_RESULTS = frozenset({"SOUL_GEM_RESURRECTION_ACCEPTED", "RESURRECT"})
REVIVE_ABILITY_IDS = frozenset({"14644", "14646", "26770", "55406", "260059", "260073"})
# The player's own effects and casts of getting up by themselves, raised by
# no one (issue #223): Revive (Death Dialog) and Recently Revived, and the
# Wayshrine Revival pair of the newer zones (the Night Market's). Over 990
# returns from the dead in 25 split logs, each of these comes only before a
# return of the player's own, never before an accepted resurrection: those
# show another player's Resurrect (26770) and the Resurrect Trigger (55406)
# instead.
#
# Revive (Death Dialog) is a revive on the spot, not a release to a
# wayshrine. Over 401 split logs it is cast 9,600 times at 0 health: the
# player is first seen with health 3 to 5 s later in 7,115 (the cast takes
# 4 s), where they fell, and walks from there; a step of 0.05 of the map
# or more between two sightings at most 2 s apart, a teleport's, follows
# 158 (1.6%), against 306 of the 7,802 raised by another player (3.9%).
# Players use it once a fight is decided: 8,944 are cast with the logging
# player out of combat, and of the 412 inside a fight with a boss the
# players damaged, 392 fall in its last 5 s (242 wipes, 143 kills) and 5
# come more than 20 s before its end, all in dungeons. Wayshrine Revival
# does move the player: 75 of 94 end 0.05 of the map or more from the
# corpse
OWN_REVIVE_ABILITY_IDS = frozenset({"14644", "14646", "260059", "260073"})


def _corpse_pools(magicka: str, stamina: str) -> bool:
    """Whether a player state's magicka and stamina both read 0 of a pool:
    what a corpse's own healing ticks write beside health above 0 (issue
    #221, ESOLogAnalyzer._note_zero_state)."""
    return (magicka[:2] == "0/" and magicka[2:] not in ("", "0")
            and stamina[:2] == "0/" and stamina[2:] not in ("", "0"))


def _insert_by_time(recaps: List[dict], recap: dict) -> None:
    """Put a death's recap into *recaps* in time order ('time_ms'), after
    any of the same time, so the list stays in the order the deaths came
    (a death read from 0 health is counted after the hold, issue #221)."""
    at = len(recaps)
    when = int(recap.get('time_ms') or 0)
    while at and int(recaps[at - 1].get('time_ms') or 0) > when:
        at -= 1
    recaps.insert(at, recap)


class EnemyInfo:
    """Stores information about an enemy unit."""

    def __init__(self, unit_id: str, name: str, unit_type: str):
        self.unit_id = unit_id
        self.name = name
        self.unit_type = unit_type
        self.max_health: int = 0
        self.current_health: int = 0
        self.is_hostile: bool = False
        self.monster_id: str = ""  # the game's monster id on UNIT_ADDED
        self.boss_flag: bool = False  # the game's own boss flag on UNIT_ADDED
        # A boss of the fight: the flag less the units that carry it without
        # being one (boss_units.is_fight_boss, issue #67)
        self.is_boss: bool = False
        self.added_at: Optional[int] = None  # log time of its UNIT_ADDED
        self.died_at: Optional[int] = None  # log time of its DIED, when seen
        self.removed_at: Optional[int] = None  # log time of its UNIT_REMOVED
        # A player's companion (companions.is_companion) and its level
        self.is_companion: bool = False
        self.level: int = 0
        # It has had a player owner: a pet released at its end turns HOSTILE
        # with owner 0, and is never a monster (fight_opener)
        self.was_owned: bool = False
        # The player who owned it last (PlayerInfo), kept after the owner
        # field drops to 0 and after its UNIT_REMOVED, which the encounter's
        # pet_ownership forgets: a fight's unit table (fight_locator)
        self.owner_player = None


class CombatEncounter:
    """Represents a single combat encounter."""

    def __init__(self):
        self.start_time: int = 0
        self.end_time: int = 0
        self.players: Dict[str, PlayerInfo] = {}  # Keyed by unit id
        # The unit ids a player came back on in this fight, to the key of
        # their record in players (presence.py, rule 3)
        self.player_aliases: dict[str, str] = {}
        # Whether a PLAYER_INFO came for anyone in this fight: only then does
        # its lack say that a player has left (_players_there)
        self.described: bool = False
        # Whether those lines came in one of the Infinite Archive's side
        # rooms, where the game takes the picks away (verses_visions)
        self.side_room: bool = False
        # Whether who was at the fight is settled: as it is first built, and
        # for the fight built once more (_players_there)
        self.there_settled: bool = False
        self.enemies: Dict[str, EnemyInfo] = {}  # Track enemy units
        self.abilities_used: Dict[str, Set[str]] = defaultdict(set)
        self.total_damage: int = 0  # Track total damage dealt
        self.player_damage: Dict[str, int] = {}  # Track damage per player (including pets)
        # The part of that damage dealt to units the game flags as bosses
        # (UNIT_ADDED isBoss), so a player's boss dps can sit beside their
        # total: a trash fight has none
        self.boss_damage: int = 0
        self.player_boss_damage: Dict[str, int] = {}
        # When the hits happened (the spans the dps figures divide by) and
        # each player's breakdown by ability and target (damage_stats)
        self.damage = FightDamage()
        # The group's hits on a player's own hostile units, which are
        # nobody's damage (group_enemy), for the damage window to name:
        # row key -> the unit's name -> [damage, hits] (note_left_out_hit)
        self.left_out: Dict[str, Dict[str, List[int]]] = {}
        # The group's hits from the moments before the line (waiting_hits):
        # taken at BEGIN_COMBAT, counted at END_COMBAT unless the fight is a
        # blip (see BLIP_MS); and the enemy records the fight's counted hits
        # were on, by identity, which a later line leaves to it
        self.hits_before_line: list = []
        self.hit_enemies: set = set()
        # Each player's damage taken and healing received by kind, for the
        # death recap window's whole-fight block (damage_kinds.TakenTally)
        self.taken: Dict[str, TakenTally] = {}
        self.player_healing: Dict[str, int] = {}  # Track healing done to OTHER players
        self.enemy_damage: Dict[str, int] = {}  # Track damage dealt to each enemy
        self.total_health_damaged: int = 0  # Track total health of all damaged enemies
        self.player_deaths: int = 0  # Track player deaths
        self.in_combat = False
        self.finalized = False  # Track if encounter has been finalized (ended)
        
        # Pet ownership tracking
        self.pet_ownership: Dict[str, str] = {}
        # Companions (companions.py): each owner's companion by its row key,
        # and the row key of each companion unit while it has an owner.
        # Both carry over to the next fight like pet_ownership; the deaths
        # are this fight's
        self.companions: dict[str, companions.CompanionRecord] = {}
        self.companion_units: dict[str, str] = {}
        self.companion_deaths: dict[str, int] = defaultdict(int)

        # Track combat end time
        self.combat_ended_at: Optional[int] = None
        
        # Grace period logic removed - encounters are finalized immediately on END_COMBAT
        
        # Track highest health hostile monster in this fight
        self.highest_health_hostile: Optional[EnemyInfo] = None
        self.most_damaged_hostile: Optional[EnemyInfo] = None

        # The run's result when this fight completed a trial (trial_result)
        self.trial_result: Optional[Dict] = None
        
        # Who opened the fight and the monster's act before it, decided by
        # the analyzer's fight_opener.OpenerRecorder from BEGIN_COMBAT on;
        # None for a fight that had no BEGIN_COMBAT
        self.opening: fight_opener.FightOpening | None = None
        # Whether a line passed between the group and an enemy in the fight
        # or in the moments before it: combat without one is not listed
        # (ESOLogAnalyzer._note_enemy_met)
        self.met_enemy = False

        # The bosses' health on the fight's lines and each player's time
        # dead, for the pull's verdict (pull_outcome, issues #168, #169)
        self.boss_health = pull_outcome.BossHealth()
        self.time_dead = pull_outcome.TimeDead()

        # Where the fight's lines are (fight_locator): what was known as its
        # BEGIN_COMBAT line passed (a FightStart, None for combat that had
        # none and for the encounter a zone change made, which no line has
        # opened: a zone's first fight is a new one, waiting_hits), and
        # its END_COMBAT line's offset in the file read
        self.located: Optional[fight_locator.FightStart] = None
        self.end_offset: Optional[int] = None
        # The log stopped before an END_COMBAT came: the fight ended at the
        # log's last line, and how it went on is not known (issue #460,
        # ESOLogAnalyzer._close_open_fight)
        self.log_stopped = False

        # Taunts: per player the abilities they taunted with (ability id ->
        # times); the debuff's spans are the Taunt rule's (effect_rules)
        self.player_taunts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        # Proc-set effects by the unit that sourced them this fight, for the
        # build-issue rule on a set that never fires (build_issues)
        self.proc_effects: Dict[str, Set[str]] = defaultdict(set)
        # Champion Point star procs this fight: star name -> {holder's
        # record id: procs}, for the rule on a second holder (build_issues)
        self.star_procs: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        # Each player's food and drink effects through the fight, for the
        # build-issue rules on a meal (build_issues.food_findings): unit id
        # -> {'up': the food ids on them, 'seen': every food id on them at
        # any point of the fight, 'empty_since': the log ms the last faded
        # (None while one is up or none ever was), 'ate': the log ms one
        # was gained while none had been up since combat start}
        self.food: Dict[str, dict] = {}
        # Whose Deluge ended where, and whom one hit (deluge); None until
        # the fight has one
        self.deluge: Optional[deluge.Deluge] = None

    def add_player(self, unit_id: str, name: str, handle: str, class_id: str = None, champion_points: int = 0):
        """Add a player to this encounter."""
        # Skip offline players
        if name == "Offline":
            return
        player = PlayerInfo(unit_id, name, handle, class_id)
        player.champion_points = champion_points
        self.players[unit_id] = player

    def player_of(self, unit_id: str) -> PlayerInfo | None:
        """The player whose unit *unit_id* is: their record's own id, or one
        they came back on in this fight (presence.py).

        Asked about once a line, so the answer must not take longer in a
        larger group (test_player_lookup). Until issue #521 most callers
        went through the players one by one: 1 microsecond a call among 12
        players and 48 among 600, twice that for a unit that is no
        player's, against 0.1 here among any number. A hit on a boss took
        43 microseconds among 12 and 314 among 600; it takes 43 among
        both. A trial log replays 6% faster, and an overland one, with 27
        players listed on average, 15% faster (December 2026).

        That lookup also matched a "long unit id", which was the character
        id of UNIT_ADDED: 17 to 20 digits, where a unit id has at most 9,
        and never the unit of a line. Over the 442 split logs, 188 million
        lookups, the two gave the same answer every time. No unit id was
        held by two players there; if one ever is, it is the player's who
        got it last, no longer the one's who is listed first.
        """
        player = self.players.get(unit_id)
        if player is not None and not player.id_released:
            return player
        key = self.player_aliases.get(unit_id)
        player = self.players.get(key) if key is not None else None
        # The key may be a newcomer's by now, who never had this unit
        return player if player is not None and unit_id in player.alias_ids else None

    def record_id(self, unit_id: str) -> str:
        """The key a unit's figures are kept under: its player's record for
        a player unit, else the unit id itself."""
        player = self.player_of(unit_id)
        return player.unit_id if player is not None else unit_id

    def person_ids(self) -> Callable[[str], str]:
        """A function that gives one id for each person, whichever of their
        units it is asked of; a unit that is no player's is given back. A
        record is a character (presence.py, rule 3), so one who comes back
        on another character has two, and so has an unnamed player who comes
        back. The handle tells them, and for an unnamed player the game's
        id for the logging session, as with the letters (anon_names)."""
        def key(player: PlayerInfo) -> tuple:
            if player.handle not in _NOT_GIVEN:
                return ("handle", player.handle)
            if player.session_id not in _NOT_GIVEN:
                return ("session", player.session_id)
            return ("record", player.unit_id)

        first: dict[tuple, str] = {}
        for player in self.players.values():
            first.setdefault(key(player), player.unit_id)

        def person(unit_id: str) -> str:
            player = self.player_of(unit_id)
            return first.get(key(player), player.unit_id) if player is not None else unit_id
        return person

    def player_by_character(self, character_id: str) -> PlayerInfo | None:
        """The record of the character *character_id* in this zone."""
        if not character_id or character_id == "0":
            return None
        for player in self.players.values():
            if player.character_id == character_id:
                return player
        return None

    def alias_player(self, player: PlayerInfo, unit_id: str, timestamp_ms: int) -> None:
        """The same character back on a new unit id (presence.py, rule 3):
        the id resolves to the record, which is no longer gone. An id that
        was another player's is theirs no longer, as when a monster gets
        it (rule 2)."""
        if self.player_of(unit_id) is not player:
            self.release_player_id(unit_id, timestamp_ms)
        player.returned_at = timestamp_ms
        if unit_id != player.unit_id:
            player.alias_ids.add(unit_id)
            self.player_aliases[unit_id] = player.unit_id
        else:
            # Their own first id, which another may have had meanwhile
            player.id_released = False
        player.latest_unit_id = unit_id
        player.left_at = None

    def player_left(self, unit_id: str, timestamp_ms: int) -> None:
        """A player's UNIT_REMOVED (presence.py, rule 2). Only their latest
        unit counts: an older one going is no news."""
        player = self.player_of(unit_id)
        if player is not None and unit_id == player.latest_unit_id and player.left_at is None:
            player.left_at = timestamp_ms

    def release_player_id(self, unit_id: str, timestamp_ms: int) -> None:
        """A MONSTER added on a player's unit id (presence.py, rule 2), or
        another player back on it: the id is no longer theirs, and they are
        gone, unless they came back on another since."""
        player = self.player_of(unit_id)
        if player is None:
            return
        self.player_left(unit_id, timestamp_ms)
        if unit_id == player.unit_id:
            player.id_released = True
        else:
            player.alias_ids.discard(unit_id)
            self.player_aliases.pop(unit_id, None)

    def start_fight_roster(self) -> None:
        """At BEGIN_COMBAT (presence.py): players who are gone leave the
        list, with their companions and pets; one who came back on a new
        unit id takes it as the record's own, so the new fight's figures
        are keyed as for anyone else. The time dead follows both: it is
        kept for the players on the list alone, and moves with a record to
        its new key (pull_outcome.TimeDead.keep and rekey, issue #267), so
        the fight's line tells it the dead it carries (begin) before this.
        Who is at the fight, and of its group, is asked anew
        (PlayerInfo.was_there and grouped_in_fight): a combat
        that never ended leaves its encounter, with whom its lines
        described, in hand."""
        self.described = False
        for player in self.players.values():
            player.was_there = False
            player.archive_picks = None
            player.grouped_in_fight = player.grouped
        for key, player in list(self.players.items()):
            if player.left_at is not None:
                del self.players[key]
                self._drop_owner(key)
        self.time_dead.keep(self.players)
        for key, player in list(self.players.items()):
            if player.latest_unit_id != key and player.latest_unit_id not in self.players:
                self._rekey_player(player, player.latest_unit_id)
            player.alias_ids = set()
        self.player_aliases = {}

    def _drop_owner(self, owner_id: str) -> None:
        for pet, owner in list(self.pet_ownership.items()):
            if owner == owner_id:
                del self.pet_ownership[pet]
        for key, record in list(self.companions.items()):
            if record.owner_unit_id == owner_id:
                del self.companions[key]
        self.companion_units = {unit: key for unit, key in self.companion_units.items()
                                if key in self.companions}

    def _rekey_player(self, player: PlayerInfo, new_id: str) -> None:
        old_id = player.unit_id
        del self.players[old_id]
        player.unit_id = new_id
        player.alias_ids = set()
        player.id_released = False
        self.players[new_id] = player
        self.time_dead.rekey(old_id, new_id)
        for pet, owner in self.pet_ownership.items():
            if owner == old_id:
                self.pet_ownership[pet] = new_id
        renamed = {}
        for key, record in list(self.companions.items()):
            if record.owner_unit_id == old_id:
                del self.companions[key]
                record.owner_unit_id = new_id
                self.companions[record.key] = record
                renamed[key] = record.key
        if renamed:
            self.companion_units = {unit: renamed.get(key, key)
                                    for unit, key in self.companion_units.items()}

    def track_pet_ownership(self, pet_unit_id: str, owner_unit_id: str):
        """Record *pet_unit_id* as a pet of the player who owns it, so its
        damage and healing count as that player's; forget it when the owner
        is nobody ("0") or not a player (a boss's summons), which also
        covers a unit id handed out again.

        Design: the log names the owner of every summoned unit, as
        ownerUnitId in UNIT_ADDED (fields[13]) and UNIT_CHANGED (fields[8]).
        A survey of nine trial and dungeon logs (October 2026) found 1,142
        player-owned units, all MONSTER with reaction NPC_ALLY or FRIENDLY
        (Blighted Blastbones, Skeletal Archer, Wild Guardian, Gloom Wraith,
        atronachs, Clannfear, Glyphic of the Tides, companions), and 1,283
        boss-owned ones; 18 unit ids were handed out again with a different
        owner; and the owner field dropped to 0 on 106 pets, none of which
        dealt damage afterwards (0.3 to 11 s before its UNIT_REMOVED). So
        ownership follows the log exactly, and is carried into the next
        fight with the players and enemies, since pets are summoned before
        the pull. Pets were 0 to 8% of a group's damage per log. Earlier
        code guessed pets from EFFECT_CHANGED targets and never found one.
        """
        owner = self.player_of(owner_unit_id) if owner_unit_id != "0" else None
        if owner is not None:
            # Keyed by the owner's record, which an owner back on a new unit
            # id keeps (presence.py, rule 7)
            self.pet_ownership[pet_unit_id] = owner.unit_id
            self._link_companion(pet_unit_id, owner.unit_id)
            unit = self.enemies.get(pet_unit_id)
            if unit is not None:
                unit.was_owned = True
                unit.owner_player = owner
        else:
            self.pet_ownership.pop(pet_unit_id, None)
            self.companion_units.pop(pet_unit_id, None)

    def _link_companion(self, unit_id: str, owner_unit_id: str) -> None:
        """A companion unit that has an owner joins its owner's record for
        that companion (companions.py): one record, and one row, for every
        unit id the companion gets in the zone. Any other pet is left as it
        is."""
        unit = self.enemies.get(unit_id)
        if unit is None or not unit.is_companion:
            self.companion_units.pop(unit_id, None)
            return
        key = companions.row_key(owner_unit_id, unit.monster_id)
        record = self.companions.get(key)
        if record is None:
            record = self.companions[key] = companions.CompanionRecord(
                owner_unit_id, unit.monster_id, unit.name, unit.level)
        record.unit_ids.add(unit_id)
        if unit.level:
            record.level = unit.level
        self.companion_units[unit_id] = key
        self.name_companions(owner_unit_id)

    def name_companions(self, owner_unit_id: str) -> None:
        """Name every companion of the player *owner_unit_id* after them,
        "<handle>'s Companion", or "anon's Companion" or "anon-a's
        Companion" as an anonymous owner reads (companions.shown_name):
        when the owner is known, and again when an anonymous owner is
        named, by the log or by their letter (anon_names)."""
        owner = self.players.get(owner_unit_id)
        name = companions.shown_name(owner.handle if owner is not None else None,
                                     owner.lettered_name() if owner is not None else "")
        for record in self.companions.values():
            if record.owner_unit_id != owner_unit_id:
                continue
            record.name = name
            for unit_id in record.unit_ids:
                unit = self.enemies.get(unit_id)
                if unit is not None and unit.is_companion and unit.monster_id == record.monster_id:
                    unit.name = name

    def companion_fought(self, key: str) -> bool:
        """Whether the companion kept under *key* dealt damage, healed or
        died in this fight."""
        return bool(key in self.damage.players or self.player_healing.get(key)
                    or self.companion_deaths.get(key))

    def companion_key(self, unit_id: str) -> str | None:
        """The row key of the companion *unit_id* while it has an owner."""
        return self.companion_units.get(unit_id)

    def is_friendly_unit(self, unit_id: str) -> bool:
        """Check if a unit ID belongs to a friendly player or their pet."""
        # Check if it's a known player
        if self.player_of(unit_id):
            return True
        
        # Check if it's a known pet of a friendly player (by the key of the
        # owner's record: their first unit id may be another's by now)
        if unit_id in self.pet_ownership:
            return self.pet_ownership[unit_id] in self.players
        
        # Note: Removed overly broad 1-50 fallback as it was filtering out legitimate hostile enemies
            
        return False
    
    def update_highest_health_hostile(self, enemy: EnemyInfo):
        """Update the highest health hostile monster if this enemy has more health."""
        # Only consider HOSTILE monsters (not players or pets)
        if (not self.is_friendly_unit(enemy.unit_id) and 
            enemy.max_health > 0 and 
            hasattr(enemy, 'is_hostile') and enemy.is_hostile):
            if (self.highest_health_hostile is None or 
                enemy.max_health > self.highest_health_hostile.max_health or
                (enemy.max_health == self.highest_health_hostile.max_health and "Stormreeve" in enemy.name)):
                self.highest_health_hostile = enemy
    
    def update_most_damaged_hostile(self, unit_id: str):
        """Update the most damaged hostile monster based on player damage."""
        if unit_id in self.enemies:
            enemy = self.enemies[unit_id]
            if (hasattr(enemy, 'is_hostile') and enemy.is_hostile and 
                unit_id in self.enemy_damage):
                damage = self.enemy_damage[unit_id]
                if (self.most_damaged_hostile is None or 
                    damage > self.enemy_damage.get(self.most_damaged_hostile.unit_id, 0)):
                    self.most_damaged_hostile = enemy
    
    def update_enemy_health(self, unit_id: str, current_health: int, max_health: int):
        """Update an enemy's health values and check if it's now the highest health hostile."""
        if unit_id in self.enemies:
            enemy = self.enemies[unit_id]
            # Update health values
            enemy.current_health = current_health
            enemy.max_health = max_health
            
            # Update highest health hostile if this is a hostile monster
            self.update_highest_health_hostile(enemy)

    def add_ability_use(self, unit_id: str, ability_name: str):
        """Record an ability use by a player (for tracking purposes only)."""
        player = self.player_of(unit_id)
        if player:
            self.abilities_used[player.unit_id].add(ability_name)

    def taken_for(self, player_unit_id: str) -> TakenTally:
        """The player's tally of damage taken in this fight, started empty."""
        tally = self.taken.get(player_unit_id)
        if tally is None:
            tally = self.taken[player_unit_id] = TakenTally()
        return tally

    def add_damage_to_player(self, unit_id: str, damage: int, to_boss: bool = False,
                             timestamp: Optional[int] = None, result: str = 'DAMAGE',
                             ability_id: str = '', target_id: str = '',
                             accrue_companions: bool = False,
                             damage_type: str = '', cast_id: str = '', cast_index=None,
                             area: tuple[bool, str] | None = None,
                             link: tuple | None = None):
        """Credit damage dealt by *unit_id* to the player it belongs to:
        the player themself, or the owner of a pet (see
        track_pet_ownership). Damage from a unit that is neither is
        counted for nobody: a boss's summons, trial mechanics that hit
        other enemies, and the like. *to_boss* says the target is a unit
        the game flags as a boss, so the hit also counts as boss damage.
        With the hit's *timestamp*, *result*, *ability_id* and *target_id*
        the hit also goes into the fight's damage record (damage_stats):
        the spans the dps figures divide by, and the breakdowns. With its
        *damage_type*, *cast_id* and the analyzer's *cast_index* the record
        also keeps the kinds of the damage (damage_kinds): the area rule
        reads the cast, the session and the player-skill table, and a hit
        counted single is moved to area should its cast strike a second
        unit later. *area*, an (area?, rule) the cast index gave already,
        stands in for the index, with no watcher, and *link*, whose the hit
        is (player, companion or None, a pet's?) as this returned it, for
        the encounter's own reading: a hit from before the fight's line,
        counted at END_COMBAT (waiting_hits). Returns (the kinds' (area?,
        rule), that link) as the hit was credited, None for a hit credited
        to nobody. The link holds the records, not their keys: the line
        re-keys a player back on a new unit id, and their companion's row
        with them (start_fight_roster), and a hit read before the line is
        counted after it (issue #213).

        A companion's damage is its own row's (companions.py), keyed by
        the companion's row key, with its kinds like a player's; with
        *accrue_companions* (the setting companions.accrue_to_owner) it is
        its owner's as well."""
        if link is not None:
            player, record, as_pet = link
        else:
            player, record = self.hitter_of(unit_id)
            as_pet = None
        if player is None and record is None:
            return None
        companion = record.key if record is not None else None
        # The kinds of the hit (damage_kinds), the same for a player's own
        # hit, a pet's and a companion's
        watch = cast_key = None
        if timestamp is not None and area is None and cast_index is not None:
            is_area, rule, _targets = area_of(cast_index, unit_id, cast_id,
                                              str(ability_id), True)
            area = (is_area, rule)
            cast_key = (str(unit_id), str(cast_id))
            watch = lambda callback: cast_index.watch(unit_id, cast_id, callback)  # noqa: E731
        if companion is not None:
            owner = player.unit_id if (player is not None and accrue_companions) else None
            for record_id in (companion, owner):
                if record_id is not None:
                    self._credit_damage(record_id, damage, to_boss)
            if timestamp is not None:
                self.damage.note(companion, timestamp, damage, result, str(ability_id),
                                 False, target_id, to_boss, damage_type, area, cast_key,
                                 watch, also=owner)
            return area, (player, record, False)
        if as_pet is None:
            as_pet = self.player_of(unit_id) is not player
        self._credit_damage(player.unit_id, damage, to_boss)
        if timestamp is not None:
            self.damage.note(player.unit_id, timestamp, damage, result, str(ability_id),
                             as_pet, target_id, to_boss, damage_type, area, cast_key, watch)
        return area, (player, None, as_pet)

    def note_left_out_hit(self, unit_id: str, name: str, damage: int, result: str,
                          accrue_companions: bool = False) -> None:
        """A hit by *unit_id* on a player's own hostile unit named *name*,
        which is nobody's damage (group_enemy): kept on the rows that
        add_damage_to_player would have credited it to, so that the damage
        window can say what it left out.

        Design: The Damage done tab names the hits it does not count
        (issue #535). A player who watched their area damage land on a
        Resonating Glyphic would look for it in the tab, and the group's
        total is lower than another tool's that counts it. So the tab
        says, under its targets, how much of the player's damage went on a
        player's own unit, in how many hits and on what: one line, shown
        only when there was such a hit. It is a line and no row of the
        Targets table, because every figure in that table is a share of
        the damage counted.

        The tally is of every such hit from the fight's line on, and not
        only until END_COMBAT: when the group fights on, or the game cut
        the fight in two, the fight takes the group's hits since
        (waiting_hits) and its entry is built again, with these too. A
        pet's hit is on its owner's row, a companion's on its own row, and
        on its owner's too with the setting that counts its damage there;
        a shield's absorb is damage and no hit, as in the tables. A hit on
        an enemy from the moments before a fight's line waits and counts in
        that fight; a hit on a player's own unit from then does not go in
        that fight's tally, though it is in the last fight's when the group
        was still fighting on. No log has such a hit. The raw lines of the
        full set (442 logs) hold 5,413 hits on such units, 58,028,413
        damage, each on a Resonating Glyphic, and the tab's lines hold them
        all: 317 fights in 43 logs, 2,034 rows, two of them a companion's.
        Two of the hits came between the parts of a fight cut in two, 77
        and 99 ms after END_COMBAT, and none as the group fought on.

        A companion that turned hostile is not named, as its name holds its
        owner's handle, which the Hide names mask hides on the companion's
        row and not in this line (_note_own_unit_hit). The key is in a
        player's damage record only when they have such a hit, so a fight
        without one builds the entry it built before."""
        player, record = self.hitter_of(unit_id)
        if player is None and record is None:
            return
        if record is None:
            keys = [player.unit_id]
        else:
            keys = [record.key]
            if player is not None and accrue_companions:
                keys.append(player.unit_id)
        for key in keys:
            row = self.left_out.setdefault(key, {}).setdefault(name, [0, 0])
            row[0] += damage
            if result != fight_events.SHIELDED:
                row[1] += 1

    def damage_snapshot(self, key: str, record, name_of, icon_of, unit_name_of) -> dict:
        """The damage window's data for the row *key*: *record*'s snapshot
        (damage_stats.PlayerDamage.snapshot), and under 'left_out' the hits
        that were nobody's damage, largest first, [{'name', 'damage',
        'hits'}], when the row has any (note_left_out_hit)."""
        snapshot = record.snapshot(name_of, icon_of, unit_name_of, self.start_time)
        left_out = [{'name': name, 'damage': damage, 'hits': hits}
                    for name, (damage, hits) in self.left_out.get(key, {}).items()]
        if left_out:
            left_out.sort(key=lambda row: -row['damage'])
            snapshot['left_out'] = left_out
        return snapshot

    def read_hit(self, unit_id: str, cast_id: str, ability_id: str,
                 cast_index) -> tuple | None:
        """A hit by *unit_id* as add_damage_to_player would credit it, with
        nothing credited: (the kinds' (area?, rule) from *cast_index*, whose
        it is (player, companion or None, a pet's?)), None for a unit whose
        damage is nobody's. For a hit between fights that waits for the next
        fight's line (waiting_hits)."""
        player, record = self.hitter_of(unit_id)
        if player is None and record is None:
            return None
        is_area, rule, _targets = area_of(cast_index, unit_id, cast_id, str(ability_id), True)
        as_pet = record is None and self.player_of(unit_id) is not player
        return (is_area, rule), (player, record, as_pet)

    def hitter_of(self, unit_id: str
                  ) -> tuple[PlayerInfo | None, companions.CompanionRecord | None]:
        """Whose a unit's damage is: (the player, or a pet's or companion's
        owner; the companion's record, or None), (None, None) for a unit
        that is neither."""
        player = self.player_of(unit_id)
        if player is not None or unit_id not in self.pet_ownership:
            return player, None
        # A pet's damage is its owner's, by the key of their record
        return (self.players.get(self.pet_ownership[unit_id]),
                self.companions.get(self.companion_key(unit_id)))

    def _credit_damage(self, record_id: str, damage: int, to_boss: bool) -> None:
        self.player_damage[record_id] = self.player_damage.get(record_id, 0) + damage
        if to_boss:
            self.player_boss_damage[record_id] = (
                self.player_boss_damage.get(record_id, 0) + damage)

    def add_healing_to_player(self, source_unit_id: str, target_unit_id: str, heal_value: int,
                              accrue_companions: bool = False):
        """Track healing done by source player to a DIFFERENT player. A
        companion's heal on a player is its own row's, its owner included;
        with *accrue_companions* it is the owner's too, unless it healed
        the owner (a self-heal for the owner)."""
        source_player = self.player_of(source_unit_id)
        companion = None
        if not source_player:
            # Check pet ownership
            if source_unit_id in self.pet_ownership:
                owner_id = self.pet_ownership[source_unit_id]
                source_player = self.players.get(owner_id)
                companion = self.companion_key(source_unit_id)
        if not source_player:
            return
        target_player = self.player_of(target_unit_id)
        if not target_player:
            return
        if companion is not None:
            self.player_healing[companion] = self.player_healing.get(companion, 0) + heal_value
            if not accrue_companions:
                return
        # Only count healing to other players (not self-heals)
        if target_player.unit_id == source_player.unit_id:
            return
        if source_player.unit_id not in self.player_healing:
            self.player_healing[source_player.unit_id] = 0
        self.player_healing[source_player.unit_id] += heal_value

    def note_taunt(self, player_unit_id: str, ability_id: str):
        """A player taunted with an ability ('' when the log did not say which)."""
        self.player_taunts[player_unit_id][ability_id] += 1

    def note_proc(self, source_unit_id: str, ability_id: str):
        """A proc set's effect was sourced by a unit this fight (build_issues)."""
        self.proc_effects[source_unit_id].add(ability_id)

    def note_star_proc(self, star: str, source_unit_id: str):
        """A Champion Point star of *source_unit_id*'s procced on a player
        this fight: one GAINED of its effect per player it helped
        (build_issues.STARS)."""
        self.star_procs[star][source_unit_id] += 1

    def _food_record(self, unit_id: str) -> dict:
        return self.food.setdefault(
            unit_id, {"up": set(), "seen": set(), "empty_since": None, "ate": None})

    def seed_food(self, unit_id: str, ability_ids, kept: bool = False) -> None:
        """The food ids a PLAYER_INFO line lists on a player as combat
        starts. A fight the game cut in two writes the line again on the
        same encounter: the ids are added to the record, which keeps what
        it saw of the first half (build_issues).

        *kept* is a line with no bars, whose meal is the line's or the one
        the line before listed: a fade the first half saw was the game
        letting go of the member, not their meal running out, and is
        forgotten (presence.py, "A member the game gives no bars for")."""
        record = self._food_record(unit_id)
        ids = {str(a) for a in ability_ids}
        record["up"].update(ids)
        record["seen"].update(ids)
        if kept and ids:
            record["empty_since"] = None

    def note_food(self, unit_id: str, change: str, ability_id: str, timestamp_ms: int) -> None:
        """A food or drink effect gained or faded on a player during the
        fight. A consumable logged as several effects is out only when the
        last of them has faded; a meal gained while none had been up since
        combat start is the one the no-food finding notes (build_issues)."""
        record = self._food_record(unit_id)
        up = record["up"]
        if change == "GAINED":
            if not up and record["ate"] is None and record["empty_since"] is None:
                record["ate"] = timestamp_ms
            up.add(str(ability_id))
            record["seen"].add(str(ability_id))
            record["empty_since"] = None
        elif change == "FADED":
            up.discard(str(ability_id))
            if not up and record["empty_since"] is None:
                record["empty_since"] = timestamp_ms

    def group_enemy(self, unit_id: str) -> EnemyInfo | None:
        """The unit *unit_id* when it is an enemy of the group, else None:
        hostile, never a companion, and never a unit that had a player
        owner. Every reading of "the group hit or met an enemy" asks
        here: the damage figures, the fight's enemies (fight_units),
        whether a fight carries on (ESOLogAnalyzer._note_enemy_hit), the
        opener, and whether a combat met an enemy at all.

        Design: A player's own unit is never an enemy (issue #535). The
        log turns two kinds of the group's own units HOSTILE. A Resonating
        Glyphic is added as its caster's NPC_ALLY and is HOSTILE within
        60 ms, the same player still its owner, so that the group can hit
        it: of its 150,000 health the group's hits take 105,000, and in
        one log 17 of 18 were at 0 within 0.3 to 2.0 s. And a pet at its
        end turns HOSTILE as its owner drops to 0, before its
        UNIT_REMOVED. The opener had always left out a unit a player had
        owned. The damage figures, the fight's enemies and the memory of
        the enemies last hit asked only whether a unit was hostile, so
        hits on a Glyphic were damage done, with a row of that name in
        each hitter's targets. Measured over the 444 split logs of
        January to December 2026 (39.6 GB, 11,410 combats): of 154.8
        billion damage by the group on hostile units, 58.0 million was on
        units a player had owned, every hit of it on a Resonating Glyphic
        (5,413 hits in 332 combats of 43 logs, six trials and a dungeon).
        The replay check's full set (442 logs, 10,521 fights) finds the
        same 58,028,413 gone from 317 fights and no other damage changed:
        0.05 to 2.1% of the group's damage in the 313 fights of a trial
        group (median 0.3%), 0.8 to 3.1% in the 4 of a four-player group,
        and up to 11.3% of one damage dealer's own (above 3% for 61 of
        1,611). The amount is set by the skill and goes to whoever's area
        damage lands in that second, so it is counted for nobody, as a hit
        on a neutral unit is. It still tells the cast index that its cast
        struck a second unit (damage_kinds), so a hit on an enemy by the
        same cast stays area, across a fight's line too
        (ESOLogAnalyzer._keep_own_unit_cast).

        As one of a fight's enemies a Glyphic had also been one of the
        pack that the effects' uptime and the penetration are measured on
        (fight_units). Without it, in 134 of those fights every row on
        the pack counts a mob fewer ("Taunt:24% on 4 of 9 mobs", which was
        "22% on 4 of 10"): the Taunt row's uptime, a mean over the mobs,
        is 0.3 to 13.5 points higher (median 3.6), and no other row's
        uptime changed. The pack's weighted penetration is 4 to 427
        higher in 146 fights (median 70). No figure on a boss changed. In
        one fight the group's last hits were on a Glyphic, 3.5 s after
        its last on an enemy: the time its dps is over (dps_time_s) is
        that much shorter, and its dps 0.65% higher for it.

        The owner is any player the log added, on whichever side: an
        opponent's pet in a duel, Cyrodiil or a battleground is left out
        as a group member's is, where it was an enemy until now. Nothing
        measures that case. The app counts no hit on a hostile player
        either, a combat with players alone met no enemy and is listed
        only if a player dies in it, and of the 13,973 player units those
        logs add every one is PLAYER_ALLY: none is HOSTILE, and none
        turns HOSTILE.

        The pets were one log's: 12 Cold-Flame Atronachs that turned
        HOSTILE and died in the same millisecond, each then one of its
        fight's enemies. A monster's death still asks only whether the
        unit was hostile: what that leaves is the name of a fight in which
        the group damaged no enemy, which can be such a pet's."""
        enemy = self.enemies.get(unit_id)
        if enemy is None or not enemy.is_hostile or enemy.is_companion or enemy.was_owned:
            return None
        return enemy

    def fight_units(self) -> Dict[str, tuple]:
        """What effect_rules measures a fight's rules on, unit id -> (kind,
        since_ms, gone_ms): the players ('self' or 'group') who were at the
        fight (PlayerInfo.was_there, once ESOLogAnalyzer._players_there has
        noted it: their number is the group's size), and the
        enemies (group_enemy) the group hit in this fight ('boss' or 'enemy',
        by the game's flag less boss_units' exceptions) with the log time each
        was added and the time it died
        or was removed, None when it was there throughout. Enemies carry
        over from fight to fight within a zone, so a boss that only stands
        in the list, dead since the last pull, is not a boss of this fight:
        it has to have been hit."""
        units: Dict[str, tuple] = {}
        for unit_id, player in self.players.items():
            if player.was_there:
                units[unit_id] = ("self" if player.is_local else "group", None, None)
        for unit_id in self.enemy_damage:
            enemy = self.group_enemy(unit_id)
            if enemy is None:
                continue
            gone = [at for at in (enemy.died_at, enemy.removed_at) if at is not None]
            units[unit_id] = ("boss" if enemy.is_boss else "enemy", enemy.added_at,
                              min(gone) if gone else None)
        return units

    def get_combat_start_time_formatted(self, log_file_path: str = None, log_start_unix: int = None) -> str:
        """Get the combat start time formatted as local date/time."""
        if not self.start_time:
            return "Unknown Time"
        
        # Use the analyzer's absolute timestamp conversion method if available
        if hasattr(self, 'analyzer') and self.analyzer:
            return self.analyzer.get_absolute_timestamp_formatted(self.start_time)
        
        # Fallback: if we have log_start_unix, use it to convert relative timestamp to absolute
        if log_start_unix and self.start_time > 0:
            try:
                import datetime
                # log_start_unix is in seconds, self.start_time is relative milliseconds
                absolute_timestamp = log_start_unix + (self.start_time / 1000)
                dt = datetime.datetime.fromtimestamp(absolute_timestamp)
                return dt.strftime("%Y-%m-%d %H:%M:%S")
            except (OverflowError, ValueError, OSError):
                # A damaged BEGIN_LOG's date is none: raising here lost every
                # fight of its session (issue #490)
                return "Unknown Time"
        
        # Final fallback: treat as absolute timestamp (for backward compatibility)
        try:
            import datetime
            # Convert milliseconds to seconds and create datetime
            dt = datetime.datetime.fromtimestamp(self.start_time / 1000)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except (OverflowError, ValueError, OSError):
            return "Unknown Time"

class ESOLogAnalyzer(ListenerMixin):
    """Main analyzer class for processing ESO encounter logs."""

    def __init__(self):
        ListenerMixin.__init__(self)
        self.current_encounter: Optional[CombatEncounter] = None
        self.ability_cache: Dict[str, str] = {}  # ability_id -> ability_name
        self.ability_icons: Dict[str, str] = {}  # ability_id -> icon stem (data/icons/abilities/<stem>.png)
        self.scribing = ScribingTracker()  # each player's scripts for their scribed skills
        self.werewolf = werewolf.WerewolfTracker()  # each player's werewolf form, bar and morph
        # Each player's casts, for the counts and cpm, and with their
        # targets and ends for the Events tab's actions (fight_casts)
        self.casts = casts.CastRecorder()
        # The fight's notable events, for the Events tab (fight_events)
        self.events = fight_events.EventRecorder()
        # Each player's magicka, stamina and ultimate spent and gained
        self.resources = resources.ResourceRecorder()
        # Companions (companions.py): whether their damage and healing are
        # their owner's too (the setting companions.accrue_to_owner), and
        # the skills each one cast this session, by (owner's player key,
        # monster id), in first-cast order
        self.companion_accrual = False
        self.companion_casts: dict[tuple[str, str], list[str]] = {}
        self.scribing_keys: Dict[str, str] = {}  # unit_id -> the tracker's key for that player
        self._scribing_characters: Dict[str, str] = {}  # tracker key -> character id last seen
        self.gear_cache: Dict[str, str] = {}  # gear_item_id -> gear_set_name
        self.current_zone: Optional[str] = None  # Track current zone name
        # The zone's id from ZONE_CHANGED: a solo dungeon is known by it
        # alone, its name being the group dungeon's (pen_crit.zone_kind)
        self.current_zone_id: str = ""
        self.current_difficulty: Optional[str] = None  # Track current difficulty
        # The start of the trial's run in progress, Unix ms as the log
        # writes it, '' for none known (fight_blocks, A new instance)
        self.trial_run: str = ""
        self.zone_deaths: int = 0  # Track total deaths since entering current zone
        self.fight_deaths: int = 0  # Player deaths in the current fight (reset at BEGIN_COMBAT)
        self.subclass_analyzer = ESOSubclassAnalyzer()
        self.current_log_file: Optional[str] = None  # Track current log file path
        self.log_start_unix_timestamp: Optional[int] = None  # Unix timestamp from BEGIN_LOG event

        # Zone history tracking for rewind functionality
        # (timestamp, zone_name, zone_id, difficulty)
        self.zone_history: List[Tuple[int, str, str, str]] = []
        self.max_zone_history = 10  # Keep last 10 zone changes

        # A player's gear rows as fight entries share them, by content
        # (issue #110): the same gear pull after pull is one list, not a
        # copy per fight (455 copies of 40 gear sets in a Sunspire night).
        # The rows are only read once built
        self._shared_gear: Dict[str, list] = {}
        
        
        # Session tracking for players going offline/online
        self.player_sessions: Dict[str, Dict] = {}  # handle+name -> {unit_id, name, equipped_abilities, gear_data, last_seen}
        # Each player's rows of this BEGIN_LOG session's fights, [(entry,
        # row)] by _mastery_key, to fill in a mastery found later
        self._mastery_rows: Dict[object, List[Tuple[FightHistoryEntry, dict]]] = {}
        # The character each handle was last seen on in this zone, which
        # tells a member back on another character (presence.py, rule 4)
        self._zone_characters: dict[str, str] = {}
        # The letters of this logging session's anonymous group members
        # (anon_names)
        self.anon_letters = anon_names.AnonLetters()
        self.unit_id_to_handle: Dict[str, str] = {}  # unit_id -> handle
        
        # The user's tracked effects (effect_rules); build_analyzer sets the
        # rules from the config, an empty tracker records nothing
        self.effect_tracker = EffectTracker([])
        # The penetration and crit debuffs, buffs and status effects
        # (pen_crit): fixed rules of their own, so the user's rules text
        # cannot break the build window's figures. Fed wherever
        # effect_tracker is. It follows the group's Major Courage too, for
        # the possible group issues (group_issues), and every effect that
        # credited DPS knows, each id by itself (credit_table)
        self.pen_crit_tracker = pen_crit.new_tracker(
            [Rule(MAJOR_COURAGE, MAJOR_COURAGE_IDS, "group"), *credit_table.tracker_rules()])
        # A trial dummy's own debuffs were seen in this zone: a parse, so
        # the target has a trial boss's 18,200 resistance (pen_crit)
        self._dummy_seen = False
        # The build-issue rules judged over the session: the proc sets that
        # never fire, second copies of a group buff set or a star, and who
        # has taunted (build_issues)
        self.build_issues = BuildIssueTracker()
        # Whose copy of a group buff set's buff each player had, for the
        # rule on a second copy (build_issues.GroupBuffCredit)
        self.group_buff_credit = GroupBuffCredit()
        # Who had a set's own id of a Major or Minor buff up, and when:
        # the set behind a caster's share of the buff's row (set_text,
        # issue #79)
        self.set_buff_recorder = set_text.SetBuffRecorder()
        # What the log names that the bundled game data does not know, and
        # the session's game version against the data's (data_staleness,
        # issue #173): sent to the listeners as it changes
        self.data_check = DataCheckTracker()

        # Which ability each of the players' recent casts was, by cast
        # tracking id: a TAUNTED event names its skill through it
        self._cast_abilities: Dict[str, str] = {}
        # Who opened each fight, and with what: the line under the fight
        # pane's table (fight_opener, issue #159)
        # (the cache's own get, not a lambda over self, which would tie the
        # analyzer in a reference cycle that only the cyclic GC frees)
        self.opener = fight_opener.OpenerRecorder(self.ability_cache.get, DAMAGE_RESULTS)

        # Which units each cast struck, for the area rule of the kinds of
        # damage (damage_kinds): shared by the recap recorder, the damage
        # record and the per-player tally of damage taken
        self.cast_index = CastIndex()
        # Who last put each effect on each player, for whose shield
        # absorbed a hit (healing_sources); the group's are never trimmed
        self.effect_casters = healing_sources.EffectCasters(keep=self._in_own_group)
        # Death recaps: the last seconds before each player death
        # The lines the engine could not take (issue #490): the loop that
        # reads the log notes them, and shows them
        self.unread = UnreadLines()
        self.death_recap_recorder = DeathRecapRecorder(
            self._resolve_recap_unit, self._resolve_recap_ability, self.cast_index)
        self.fight_death_recaps: List[dict] = []  # this fight's (reset with fight_deaths)
        # Each of those recaps with its player, death time and the casts read
        # as it was counted, for the read again as the entry is built (_refresh_recap_casts)
        self._recap_deaths: list[tuple[dict, PlayerInfo, int, list]] = []
        # Deaths the log wrote no line for (issue #221, _note_zero_state).
        # Each group player at 0 health, keyed by their record (PlayerInfo):
        # a ZeroRun ([when the 0 came, unit id, record, the fields that name
        # the death, its state, whether those are the 0 line's own hit]);
        # the record each unit id was seen at 0 on; the runs still waiting
        # to be counted; the stale health a corpse's regeneration tick
        # wrote, by unit id; and whether a fight runs (BEGIN_COMBAT to
        # END_COMBAT)
        self._at_zero: Dict[PlayerInfo, list] = {}
        self._at_zero_units: Dict[str, PlayerInfo] = {}
        self._waiting: Dict[PlayerInfo, list] = {}
        self._corpse_health: Dict[str, str] = {}
        self._fighting = False
        # The fight entry just emitted and its start time, for a death that
        # is logged after END_COMBAT (see LATE_DEATH_GRACE_MS)
        self._last_fight_entry: Optional[FightHistoryEntry] = None
        self._last_fight_start: int = 0
        # The casts the last fight's entry kept, each player row's, with the
        # encounter's id and start they were taken for: the build again for
        # the group fighting on packs these, their ends read since (fight_casts)
        self._built_casts: tuple | None = None
        # A fight the game cut in two (see COMBAT_RESUME_MS): the entry
        # already emitted for its first part, brought up to date when the
        # fight really ends; when the group last hit each living enemy; and
        # the ones it was still hitting as END_COMBAT came, with their
        # records (a unit id can be handed out again)
        self._resumed_fight_entry: Optional[FightHistoryEntry] = None
        self._enemy_last_hit: Dict[str, int] = {}
        self._engaged_at_end: dict[str, EnemyInfo] = {}
        # When each ability last hit or healed a player (a death recap's
        # result), for the names a fight's entry carries (hit_abilities)
        self._hit_abilities: dict[str, int] = {}
        # The group's hits waiting for the next fight's line, and the
        # enemies of the last fight that took hits (waiting_hits, issue
        # #162): told of each fight boundary, as the opener is
        self.waiting_hits = WaitingHits()
        # The casts that struck a player's own hostile unit outside a
        # fight, of the last OPENER_WINDOW_MS, for the kinds index at the
        # next fight's line (_keep_own_unit_cast): (time, source, cast,
        # ability, target)
        self._own_unit_casts: deque = deque()
        # When a line last passed between the group and an enemy, and the
        # combat that ended without one, with its start: not listed unless
        # a player dies as it ends (see _note_enemy_met)
        self._enemy_met_at: int | None = None
        self._held_fight: tuple[CombatEncounter, int] | None = None
        # The last fight listed in the zone, which a new fight does not
        # clear: a trial ending in a held combat was won in it
        # (_trial_won_before_held)
        self._listed_fight_entry: FightHistoryEntry | None = None
        # The last fight's pull, which the next fight may carry on, and the
        # one before it, for a fight the game cut in two (pull_outcome)
        self._last_pull: Optional[dict] = None
        self._prior_pull: Optional[dict] = None
        # The game version on the session's BEGIN_LOG line, for each
        # fight's entry (fight_index)
        self.game_version: str = ""
        # The session's stamp, as the splitter names its file, for each
        # fight's entry (session_splits, issue #194): '' until a BEGIN_LOG
        self.session_stamp: str = ""
        # Where the lines are (fight_locator, issue #214): the first byte of
        # the line being processed in the file read, which the reader that
        # feeds it sets (None when it says nothing: a test, a script); the
        # session's BEGIN_LOG line's offset and Unix ms; the zone's
        # ZONE_CHANGED line's offset; the zone's MAP_CHANGED lines, (line
        # time, map); and the zone's units whose id was handed to a new
        # unit, (record, when), for the fights' unit tables
        self.line_offset: Optional[int] = None
        # The last line processed and its offset, whose time ends a fight
        # still open as a replay runs out of lines (finish), or as a new
        # session begins with no END_LOG before it (_close_crashed_fight)
        self._last_line: ESOLogEntry | None = None
        self._last_line_offset: int | None = None
        self.session_offset: Optional[int] = None
        self.session_epoch_ms: Optional[int] = None
        self._zone_offset: Optional[int] = None
        self._maps: List[Tuple[int, fight_locator.MapFrame]] = []
        self._replaced_units: List[Tuple[EnemyInfo, int]] = []
        # The Infinite Archive run the log is in, for its fights' arc, cycle
        # and stage (archive_run, issue #454)
        self.archive_runs = archive_run.ArchiveRuns()
        # The transformation Verses the logging player holds, which no
        # PLAYER_INFO lists (verses_visions)
        self.transformations = verses_visions.Transformations()

        # Initialize the robust log parser
        from eso_log_parser import ESOLogParser
        self.log_parser = ESOLogParser()
        
        # Initialize gear set mapping database
        self._initialize_gear_database()

    def _add_zone_to_history(self, timestamp: int, zone_name: str, zone_id: str = "",
                             difficulty: str = ""):
        """Add a zone change to the history for rewind functionality."""
        self.zone_history.append((timestamp, zone_name, str(zone_id or ""), str(difficulty or "")))
        # Keep only the most recent zone changes
        if len(self.zone_history) > self.max_zone_history:
            self.zone_history.pop(0)

    def _rewind_to_last_zone(self) -> bool:
        """Rewind to the last known zone when combat events are encountered without current zone."""
        if not self.zone_history:
            return False

        # Get the most recent zone, with its id and difficulty
        last_timestamp, last_zone, last_zone_id, last_difficulty = self.zone_history[-1]


        # Set the current zone to the last known zone
        self.current_zone = last_zone
        self.current_zone_id = last_zone_id
        self.current_difficulty = last_difficulty
        
        # Create a new encounter for this zone
        self.current_encounter = CombatEncounter()
        self.current_encounter.start_time = last_timestamp
        
        return True

    def _process_log_file_from_position(self, log_file: Path, start_position: int = 0, end_position: Optional[int] = None) -> List[ESOLogEntry]:
        """Process a portion of the log file to find zone changes and combat events."""
        entries = []
        
        try:
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                if start_position > 0:
                    f.seek(start_position)
                
                for line in f:
                    if end_position and f.tell() > end_position:
                        break
                        
                    line = line.strip()
                    if line:
                        try:
                            entry = self.log_parser.parse_line(line)
                        except MemoryError:
                            raise
                        except Exception:
                            # Not counted: the replay that follows meets the
                            # line again (unread_lines). Until issue #490 it
                            # stopped the monitor from being built at all
                            continue
                        if entry:
                            entries.append(entry)
        except (IOError, UnicodeDecodeError) as e:
            _console(f"Error reading log file for rewind: {e}")
        
        return entries

    def _initialize_gear_database(self):
        """Initialize gear item ID to gear set name mapping."""
        # Use the gear set database instead of hardcoded data
        self.gear_cache = gear_set_db.item_to_set
        self.gear_set_abilities = gear_set_db.ability_to_set

    def _is_two_handed_weapon(self, gear_item: List[str], player_gear: Dict[str, List[str]]) -> bool:
        """
        Check if a gear item is a 2-handed weapon (staff, bow, 2H axe, 2H mace, 2H sword).

        Args:
            gear_item: List containing gear item data [slot, item_id, ...]
            player_gear: Complete gear dictionary for the player

        Returns:
            True if the item is a 2-handed weapon, False otherwise
        """
        if len(gear_item) < 2:
            return False
        # One rule for the fight view's piece counts and the build window's
        return is_two_handed(gear_item[0], gear_item[1], player_gear)

    def process_log_entry(self, entry: ESOLogEntry):
        """Process a single log entry."""
        # Skip None entries (failed to parse)
        if entry is None:
            return
        # A new session with the last one's fight still open: the game
        # stopped without its END_LOG (issue #476)
        if self._fighting and entry.event_type == "BEGIN_LOG":
            self._close_crashed_fight()
        self._last_line, self._last_line_offset = entry, self.line_offset

        # The group fighting on the enemies of the fight that ended: once it
        # has stopped, that fight's entry takes their hits (waiting_hits).
        # The line's own time, which the parser does not give every event
        if self.waiting_hits.fighting_on and self.waiting_hits.due(
                casts.line_time(entry.original_line)):
            self._settle_fought_on()

        
        if entry.event_type == "UNIT_ADDED":
            self._handle_unit_added(entry)
        elif entry.event_type == "UNIT_CHANGED":
            self._handle_unit_changed(entry)
        elif entry.event_type == "UNIT_REMOVED":
            # Gone without a death line (a summoned add whose summoner died):
            # no longer an enemy the group is fighting, and the effects
            # still on it end here (the game writes no FADED for them)
            if entry.fields:
                self._enemy_last_hit.pop(entry.fields[0], None)
                self.effect_tracker.forget_unit(entry.fields[0], entry.timestamp)
                self.pen_crit_tracker.forget_unit(entry.fields[0], entry.timestamp)
                self.group_buff_credit.forget_unit(entry.fields[0], entry.timestamp)
                self.set_buff_recorder.forget_unit(entry.fields[0], entry.timestamp)
                # A player followed at 0 health who left (issue #221)
                if entry.fields[0] in self._at_zero_units and self.current_encounter:
                    self._zero_unit_left(entry.fields[0], entry.timestamp)
                if self.current_encounter:
                    # A player who left: off the list from the next fight
                    # (presence.py)
                    self.current_encounter.player_left(entry.fields[0], entry.timestamp)
                    self.current_encounter.pet_ownership.pop(entry.fields[0], None)
                    self.current_encounter.companion_units.pop(entry.fields[0], None)
                    enemy = self.current_encounter.enemies.get(entry.fields[0])
                    if enemy is not None and enemy.removed_at is None:
                        enemy.removed_at = entry.timestamp
        elif entry.event_type == "ABILITY_INFO":
            self._handle_ability_info(entry)
        elif entry.event_type == "PLAYER_INFO":
            self._handle_player_info(entry)
        elif entry.event_type == "ZONE_CHANGED":
            self._handle_zone_changed(entry)
        elif entry.event_type == "BEGIN_CAST":
            if self.current_encounter:
                self._handle_begin_cast(entry)
        elif entry.event_type == "END_CAST":
            # When a cast's track ended, which tells a synergy taken again
            # or a proc from a later line of the same cast (casts.py)
            if len(entry.fields) >= 2:
                self.casts.note_end(entry.fields[1], casts.line_time(entry.original_line),
                                    entry.fields[0])
                # A boss's cast someone stopped (fight_events)
                if self.events.holds_track(entry.fields[1]):
                    self._note_boss_cast_end(entry)
        elif entry.event_type == "EFFECT_CHANGED":
            self._handle_effect_changed(entry)
        elif entry.event_type == "COMBAT_EVENT":
            if self.current_encounter:
                self._handle_combat_event(entry)
        elif entry.event_type == "BEGIN_COMBAT":
            self._handle_begin_combat_event(entry)
        elif entry.event_type == "END_COMBAT":
            self._handle_end_combat_event(entry)
        elif entry.event_type == "BEGIN_LOG":
            self._handle_begin_log_event(entry)
        elif entry.event_type == "TRIAL_INIT":
            self._handle_trial_init(entry)
        elif entry.event_type == "BEGIN_TRIAL":
            self._handle_begin_trial(entry)
        elif entry.event_type == "END_TRIAL":
            self._handle_end_trial(entry)
        elif entry.event_type == "END_LOG":
            self._handle_end_log_event(entry)
        elif entry.event_type == "HEALTH_REGEN":
            self._handle_health_regen(entry)
        elif entry.event_type == "MAP_CHANGED":
            self._handle_map_changed(entry)
        elif entry.event_type == "ENDLESS_DUNGEON_BEGIN":
            self._handle_endless_dungeon_begin(entry)
        elif entry.event_type == "ENDLESS_DUNGEON_STAGE_END":
            self._handle_endless_dungeon_stage_end(entry)
        elif entry.event_type == "ENDLESS_DUNGEON_BUFF_ADDED":
            self._handle_endless_dungeon_buff_added(entry)
        elif entry.event_type == "ENDLESS_DUNGEON_BUFF_REMOVED":
            self._handle_endless_dungeon_buff_removed(entry)
        elif entry.event_type == "ENDLESS_DUNGEON_END":
            self._handle_endless_dungeon_end(entry)
        elif entry.event_type == "ENDLESS_DUNGEON_INIT":
            self._handle_endless_dungeon_init(entry)

    def _handle_unit_added(self, entry: ESOLogEntry):
        """Handle UNIT_ADDED events to track players and enemies."""
        # UNIT_ADDED format: timestamp,UNIT_ADDED,unit_id,unit_type,F/T,unknown,unknown,F/T,unknown,unknown,"name","@handle",...
        # After parsing, fields[0] = unit_id, fields[1] = unit_type, etc.
        
        
        if len(entry.fields) >= 10:
            # Correct field indexing after ESOLogEntry.parse() processing
            # fields[2:] was used in parsing, so indices are shifted
            unit_id = entry.fields[0]  # unit_id is in field 0
            unit_type = entry.fields[1]  # unit_type is in field 1
            
            
            # Handle player units
            if unit_type == "PLAYER":
                name = entry.fields[8]  # Name is in field 8
                handle = entry.fields[9]  # Handle is in field 9
                character_id = entry.fields[10] if len(entry.fields) > 10 else ""  # Character ID is in field 10
                class_id = entry.fields[6]  # Class ID is in field 6
                champion_points = int(entry.fields[12]) if len(entry.fields) > 12 and entry.fields[12].isdigit() else 0  # Champion Points is in field 12
                self._note_scribing_identity(unit_id, entry.fields[3], character_id)  # playerPerSessionId is in field 3
                race_id = entry.fields[7]  # Race ID is in field 7

                # Create encounter if it doesn't exist (UNIT_ADDED can happen before ZONE_CHANGED)
                if not self.current_encounter:
                    self.current_encounter = CombatEncounter()
                    self.current_encounter.start_time = entry.timestamp
                
                
                # Clean up name and handle (remove quotes if present)
                clean_name = name.strip('"') if name else ""
                clean_handle = handle.strip('"') if handle else ""
                # A loading placeholder: the real unit follows (presence.py)
                if self.current_encounter and clean_name != "Offline":
                    enc = self.current_encounter

                    # The same character back in the zone is the same row
                    # (presence.py, rule 3)
                    returning = enc.player_by_character(character_id)
                    if returning is not None:
                        enc.alias_player(returning, unit_id, entry.timestamp)
                        added_player = returning
                    else:
                        # Another character of a handle seen in this zone:
                        # the old character is gone (rule 4)
                        switched = False
                        if clean_handle and character_id and character_id != "0":
                            switched = self._zone_characters.get(clean_handle, character_id) != character_id
                            for other in enc.players.values():
                                if (other.handle == clean_handle and other.character_id
                                        and other.character_id != character_id):
                                    enc.player_left(other.latest_unit_id, entry.timestamp)
                        # Check if this is a returning player from session data
                        session_key = f"{clean_handle}+{clean_name}"
                        if session_key in self.player_sessions:
                            # Restore player from session data
                            self._restore_player_from_session(unit_id, clean_name, clean_handle)
                        else:
                            # New player - add normally with class ID and champion points
                            enc.add_player(unit_id, clean_name, clean_handle, class_id, champion_points)
                        added_player = enc.players.get(unit_id)
                        if added_player is not None:
                            added_player.joined_at = entry.timestamp
                            added_player.switched_character = switched
                            # A companion kept for this unit id is named
                            # after the player who has it now
                            enc.name_companions(unit_id)
                    if clean_handle and character_id and character_id != "0":
                        self._zone_characters[clean_handle] = character_id

                    # Update session data
                    self._update_player_session(unit_id, clean_name, clean_handle, class_id=class_id, champion_points=champion_points)
                    # The race is not kept in session data: every UNIT_ADDED carries it
                    if added_player is not None:
                        added_player.race_id = race_id
                        # A returning player is restored with the champion
                        # points stored when first seen; this line's are newer
                        if champion_points > 0:
                            added_player.champion_points = champion_points
                        added_player.is_local = len(entry.fields) > 2 and entry.fields[2] == "T"
                        added_player.grouped = len(entry.fields) > 15 and entry.fields[15] == "T"
                        added_player.grouped_in_fight |= added_player.grouped
                        if character_id and character_id != "0":
                            added_player.character_id = character_id
                        # Who they are for the logging session, and an
                        # anonymous group member's letter (anon_names)
                        added_player.session_id = entry.fields[3]
                        self._letter_anon(added_player)
                    if returning is not None:
                        # Held dead, they are followed on the new unit id as
                        # the corpse they left as (issue #267)
                        self._zero_unit_back(returning, unit_id, entry.timestamp)

            # Handle enemy units (MONSTER, NPC, etc.)
            elif unit_type in ["MONSTER", "NPC"]:
                name = entry.fields[8] if len(entry.fields) > 8 else ""
                health = 0
                is_hostile = False

                # Field [4] is the game's monster id (105634 in the
                # example), not a health figure; it has stood in for the
                # unit's max health until the first combat event on it
                # updates that, and the highest-health fallback name is
                # the only reader, so it is left as it was
                monster_id = entry.fields[4] if len(entry.fields) > 4 else ""
                if monster_id.isdigit():
                    health = int(monster_id)
                
                # Check if this is a HOSTILE monster (field [14] in the example)
                if len(entry.fields) > 14 and entry.fields[14] == "HOSTILE":
                    is_hostile = True
                
                # Add ALL monsters (including FRIENDLY) so they can be updated later via UNIT_CHANGED
                if self.current_encounter and name and name != '0':
                    clean_name = name.strip('"') if name else ""
                    
                    
                    enemy = EnemyInfo(unit_id, clean_name, unit_type)
                    enemy.max_health = health
                    enemy.current_health = health
                    # A unit id handed out again is a unit nobody has hit yet
                    self._enemy_last_hit.pop(unit_id, None)
                    enemy.is_hostile = is_hostile
                    enemy.monster_id = monster_id
                    enemy.boss_flag = len(entry.fields) > 5 and entry.fields[5] == "T"
                    # The game's flag, less the units that carry it without
                    # being the fight's boss (boss_units, issue #67)
                    enemy.is_boss = is_fight_boss(enemy.boss_flag, monster_id)
                    enemy.added_at = entry.timestamp
                    # A player's companion (companions.py): by its reaction,
                    # or by its monster id when it is another member's
                    enemy.is_companion = companions.is_companion(
                        monster_id, entry.fields[14] if len(entry.fields) > 14 else "")
                    if enemy.is_companion:
                        enemy.level = companions.level_of(
                            entry.fields[11] if len(entry.fields) > 11 else "")
                        # Never the log's name, which may carry a handle the
                        # log keeps from an anonymous owner: anon's until
                        # its owner is known (name_companions)
                        enemy.name = companions.shown_name(None)

                    # A unit id handed out again: the unit it named stays in
                    # the unit table of a fight whose range it was in
                    # (fight_locator)
                    replaced = self.current_encounter.enemies.get(unit_id)
                    if replaced is not None:
                        self._replaced_units.append((replaced, entry.timestamp))
                        if len(self._replaced_units) > REPLACED_UNITS_KEPT:
                            self._prune_replaced_units(entry.timestamp)
                    self.current_encounter.enemies[unit_id] = enemy
                    # A departed player's unit id handed to this unit: the
                    # player is gone, and the id is not theirs (presence.py)
                    self.current_encounter.release_player_id(unit_id, entry.timestamp)
                    # The game names the owner of a summoned unit
                    # (ownerUnitId): a player's pet, whose damage and healing
                    # are that player's
                    self.current_encounter.track_pet_ownership(
                        unit_id, entry.fields[13] if len(entry.fields) > 13 else "0")

                    # Update highest health hostile monster (only if currently hostile)
                    if is_hostile:
                        self.current_encounter.update_highest_health_hostile(enemy)
                        

    def _handle_unit_changed(self, entry: ESOLogEntry):
        """Handle UNIT_CHANGED events to track when monsters become hostile."""
        # UNIT_CHANGED format: timestamp,UNIT_CHANGED,unit_id,class_id,race_id,name,display_name,character_id,level,champion_points,owner_unit_id,reaction,is_grouped_with_local_player
        # After parsing: fields[0]=unit_id, fields[3]=name, fields[8]=owner_unit_id, fields[9]=reaction
        if self.current_encounter and len(entry.fields) >= 10:
            unit_id = entry.fields[0]
            name = entry.fields[3] if len(entry.fields) > 3 else ""
            new_state = entry.fields[9] if len(entry.fields) > 9 else ""

            # An anonymous member named on joining the group takes the name
            # and handle (presence.py, rule 6); a player is otherwise who
            # they were added as
            player = self.current_encounter.player_of(unit_id)
            if player is not None:
                clean_name = name.strip('"')
                clean_handle = entry.fields[4].strip('"')
                if not player.handle and clean_handle and clean_handle != "0":
                    player.handle = clean_handle
                    if clean_name and clean_name != "0":
                        player.name = clean_name
                    self._update_player_session(unit_id, player.name, player.handle,
                                                class_id=player.class_id)
                    # Their companion is named after them from now on
                    self.current_encounter.name_companions(player.unit_id)
                # A champion point earned mid-session (fields[7])
                cp = entry.fields[7]
                if cp.isdigit() and int(cp) > 0 and int(cp) != player.champion_points:
                    player.champion_points = int(cp)
                    if player.handle:
                        self._update_player_session(unit_id, player.name, player.handle,
                                                    champion_points=int(cp))
                if len(entry.fields) > 10:
                    player.grouped = entry.fields[10] == "T"
                    player.grouped_in_fight |= player.grouped
                # An anonymous player who joins the group has a letter from
                # here on (anon_names)
                self._letter_anon(player)
                return

            # The owner can change after the unit was added: a pet that has
            # expired loses its owner a moment before its UNIT_REMOVED
            if unit_id in self.current_encounter.enemies:
                self.current_encounter.track_pet_ownership(unit_id, entry.fields[8])
            
            # Only process if this is a known enemy and it's becoming HOSTILE
            if (unit_id in self.current_encounter.enemies and 
                new_state == "HOSTILE" and name and name != '0'):
                
                enemy = self.current_encounter.enemies[unit_id]
                enemy.is_hostile = True
                
                # Update the enemy name to the new name from UNIT_CHANGED;
                # never a companion's, whose log name can carry an anonymous
                # owner's handle (companions.shown_name)
                clean_name = name.strip('"') if name else ""
                if not enemy.is_companion:
                    enemy.name = clean_name
                
                # Update highest health hostile monster now that this enemy is hostile
                self.current_encounter.update_highest_health_hostile(enemy)
                

    def _bar_slots(self, ability_ids: List[str],
                   scribed: Optional[Dict[str, Dict]] = None,
                   player_key: Optional[str] = None) -> List[Dict[str, str]]:
        """[{'id', 'name', 'icon'}] for a bar's ability ids, in slot order.

        Ids without a cached name are skipped, so the bar's name list (built
        from these slots) lines up with them one-to-one. *scribed* holds this
        player's scribing.slot_fields per scribed ability id: the id alone
        gives neither the skill's name nor its scripts. A Rampage, which the
        game lists for the logging player caught at full Fury, is shown as
        the werewolf morph it stands in for, its 'stand_in' naming what the
        log listed (werewolf.py); *player_key* says whose morph.
        """
        slots = []
        for ability_id in ability_ids:
            morph = self.werewolf.stand_in_for(player_key, str(ability_id)) if player_key else None
            if morph:
                slot = self._ability_slot(morph)
                slot['stand_in'] = self.log_parser.get_ability_name(ability_id) or 'Rampage'
                slots.append(slot)
                continue
            name = self.log_parser.get_ability_name(ability_id)
            if name:
                slot = {'id': str(ability_id), 'name': name,
                        'icon': self.ability_icons.get(str(ability_id), '')}
                if scribed:
                    slot.update(scribed.get(str(ability_id), {}))
                slots.append(slot)
        return slots

    def _note_companion_cast(self, companion: str, ability_id: str) -> None:
        """A cast by a companion: a companion skill (by its icon) joins the
        companion's bar for the session, in first-cast order. Keyed by the
        owner's player key, which outlives the zone's unit ids."""
        if not companions.bar_ability(self.ability_icons.get(str(ability_id), "")):
            return
        record = self.current_encounter.companions.get(companion)
        if record is None:
            return
        key = (self._scribing_player_key(record.owner_unit_id), record.monster_id)
        casts = self.companion_casts.setdefault(key, [])
        if ability_id not in casts:
            casts.append(ability_id)

    def _ability_slot(self, ability_id: str) -> Dict[str, str]:
        """A bar slot for *ability_id*: the log's name and icon for it, else
        the bundled werewolf table's (werewolf.SKILLS)."""
        name, icon = werewolf.SKILLS.get(ability_id, ("", ""))
        return {'id': ability_id,
                'name': self.log_parser.get_ability_name(ability_id) or name,
                'icon': self.ability_icons.get(ability_id) or icon}

    def _skill_line_role(self, player: PlayerInfo, oakensoul_bar: str | None) -> str | None:
        """The role the slotted skills show, infer_player_role's fallback:
        'tank', 'healer', 'dps', 'unknown' for skills with no class skill
        among them, or None with no skills in the log.

        Under Oakensoul Ring only the skills of the bar in use make a tank
        or a healer (issue #584), and a player whose bar in use shows
        neither is a damage dealer. Leaving the other bar out takes a sign
        away and gives none, so a player who is neither by both bars keeps
        that reading; and one whose skills are known but not which bar each
        is on, from the session's record in a new zone (presence.py), keeps
        the role they show."""
        def role_of(names):
            return self.subclass_analyzer.analyze_subclass(names).get('role') if names else None

        role = role_of(player.equipped_abilities)
        if (role not in ('tank', 'healer') or not wears_oakensoul(player.gear)
                or not (player.front_bar_slots or player.back_bar_slots)):
            return role
        _gear, front, back = build_in_use(player.gear, player.front_bar_slots,
                                          player.back_bar_slots, oakensoul_bar)
        in_use = role_of({slot['name'] for slot in front + back})
        return in_use if in_use in ('tank', 'healer') else 'dps'

    def _werewolf_fields(self, player, enc) -> Dict[str, object]:
        """The fight entry's werewolf fields for *player*, {} for one never
        in form during the fight: 'werewolf_share', the share of the fight
        spent in form, and 'werewolf_bar_slots', the bar rebuilt from the
        skills cast in form this session with the morph as its ultimate.
        A werewolf bar the log wrote is never used; _handle_player_info
        drops it."""
        bar = self.werewolf.fight_bar(self._scribing_player_key(player.unit_id),
                                      enc.start_time, enc.end_time)
        if bar is None:
            return {}
        fields: Dict[str, object] = {'werewolf_share': bar.share}
        slots = [dict(self._ability_slot(skill), werewolf=True) for skill in bar.skills]
        if bar.ultimate:
            slots.append(dict(self._ability_slot(bar.ultimate), werewolf=True, ultimate=True))
        fields['werewolf_bar_slots'] = slots
        return fields

    def _letter_anon(self, player: PlayerInfo) -> None:
        """Keep a letter for *player* when the log gives them no name and
        shows them grouped with the logging player, and name them by it
        once the session has shown a second such member (anon_names): from
        then on every one of them in the zone reads with their letter, and
        their companions after them. A player who holds a letter has it
        again on every unit they are added as, grouped at that moment or
        not: the flag can lag behind the unit after a zone change."""
        if not player.is_anonymous():
            return
        letters = self.anon_letters
        session_id = player.session_id
        if not letters.held(session_id) and not (
                player.grouped and session_id and session_id != "0"):
            return
        was_shown = letters.shown
        before = player.lettered_name()
        player.anon_letter = letters.give(session_id)
        player.anon_book = letters
        enc = self.current_encounter
        if enc is None or not letters.shown:
            return
        # A companion's name is kept, not read from its owner each time:
        # the second member seen renames the first one's as well
        if not was_shown:
            renamed = [each for each in enc.players.values() if each.kept_letter()]
        else:
            renamed = [player] if player.lettered_name() != before else []
        for each in renamed:
            enc.name_companions(each.unit_id)

    def _note_scribing_identity(self, unit_id: str, session_id: str, character_id: str):
        """Remember who a player unit is for the scribing tracker.

        UNIT_ADDED's playerPerSessionId stays with a player for the whole
        BEGIN_LOG session, anonymous players included; unit ids are handed
        out afresh in each zone.
        """
        if not session_id or session_id == "0":
            return
        key = f"session:{session_id}"
        self.scribing_keys[unit_id] = key
        if character_id and character_id != "0":
            # Another character under the same session id has its own skills
            if self._scribing_characters.get(key, character_id) != character_id:
                self.scribing.forget_player(key)
            self._scribing_characters[key] = character_id

    def _scribing_player_key(self, unit_id: str) -> str:
        """Who a script combination is tied to: the player's per-session id,
        else the unit id (valid until the next zone change)."""
        return self.scribing_keys.get(unit_id) or f"unit:{unit_id}"

    def _handle_ability_info(self, entry: ESOLogEntry):
        """Handle ABILITY_INFO events to cache ability names and gear sets."""
        # Check if entry is already a AbilityInfoEntry
        if hasattr(entry, 'ability_id') and hasattr(entry, 'ability_name'):
            # Entry is already parsed as AbilityInfoEntry
            parsed = entry
        else:
            # Entry needs to be parsed
            parsed = self.log_parser.parse_ability_info(entry)
            
        if parsed:
            # Update both caches with the parsed ability info
            self.ability_cache[parsed.ability_id] = parsed.ability_name
            self.log_parser.ability_cache[parsed.ability_id] = parsed.ability_name
            # Icon stem for the GUI's bundled icon set (empty when the line
            # carries no .dds path)
            from ability_icons import icon_stem
            stem = icon_stem(getattr(parsed, 'icon_path', ''))
            if stem:
                self.ability_icons[parsed.ability_id] = stem
            # A scribed skill's line (with its scripts, or without when the
            # game has none) is tied to the player whose PLAYER_INFO follows
            self.scribing.note_ability(parsed.ability_id, parsed.ability_name, stem,
                                       getattr(parsed, 'scribing', None),
                                       getattr(parsed, 'timestamp', None))

            # Check if this ability is actually a gear set (some gear sets appear as abilities)
            ability_name_lower = parsed.ability_name.lower()
            if any(set_name in ability_name_lower for set_name in ['bahsei', 'mother', 'sorrow', 'relequen', 'spell power', 'false god', 'deadly strike']):
                # This is a gear set ability - we can use it for gear set identification
                # Debug output removed for clean operation
                pass

    def _handle_player_info(self, entry: ESOLogEntry):
        """Handle PLAYER_INFO events to get equipped abilities and gear."""
        
        # Use the shared robust parser to handle the complex PLAYER_INFO format
        # Ensure caches are synchronized (both directions)
        self.log_parser.ability_cache = self.ability_cache  # Sync analyzer -> parser
        self.ability_cache.update(self.log_parser.ability_cache)  # Sync parser -> analyzer
        
        
        # Always use the parser to ensure we get the legacy format
        # The structured parser returns structured objects, but we need legacy format for compatibility
        player_info = self.log_parser.parse_player_info(entry)
            
        if player_info:
            
            # This player's scribed skills: their name and scripts are the
            # player's own, not a property of the ability id
            scribed = {
                ability_id: slot_fields(resolution)
                for ability_id, resolution in self.scribing.resolve(
                    self._scribing_player_key(player_info.unit_id),
                    player_info.champion_points + player_info.additional_data,
                    player_info.timestamp).items()}
            # A transformation ultimate in the bars is the player's werewolf
            # morph, which a Rampage there stands in for (werewolf.py)
            player_key = self._scribing_player_key(player_info.unit_id)
            self.werewolf.note_bars(player_key,
                                    player_info.champion_points + player_info.additional_data)
            # Per-slot detail (id, name, icon stem) for the front and back
            # bar. A werewolf bar the game wrote in place of a human bar is
            # no human bar, and can be stale: it is dropped here, before any
            # reader of the bars sees it, and the werewolf bar is rebuilt
            # from casts as for every werewolf (werewolf.py, issue #49)
            logged_front = self._bar_slots(player_info.champion_points, scribed, player_key)
            logged_back = self._bar_slots(player_info.additional_data, scribed, player_key)
            front_bar_slots = [] if werewolf.is_werewolf_bar(player_info.champion_points) else logged_front
            back_bar_slots = [] if werewolf.is_werewolf_bar(player_info.additional_data) else logged_back
            # Sets, items and icons the bundled data does not know (issue #173)
            if self.data_check.note_player(player_info.gear_data, logged_front + logged_back):
                self._notify('on_data_check', self.data_check.check())
            # Ability names per bar, and all equipped names. The equipped
            # names keep every slot the log wrote, dropped bar included: a
            # player with none is one the log has not described, and is
            # left out of the fight entry
            front_bar_abilities = [slot['name'] for slot in front_bar_slots]
            back_bar_abilities = [slot['name'] for slot in back_bar_slots]
            equipped_ability_names = {slot['name'] for slot in logged_front + logged_back}

            # Find the player and set their equipped abilities and gear
            info_player = (self.current_encounter.player_of(player_info.unit_id)
                           if self.current_encounter else None)
            if info_player is not None:
                player = info_player
                player.was_there = True
                self.current_encounter.described = True
                # A line with no bars, or no gear, for a player an earlier
                # line described is the game not holding them as combat
                # starts: what the earlier line gave is kept, and until a
                # line gives bars again they are listed in the fights they
                # take part in (presence.py, "A member the game gives no
                # bars for", issue #279)
                player.bars_withheld = not line_replaces(equipped_ability_names,
                                                         player.equipped_abilities)
                if not player.bars_withheld:
                    player.set_equipped_abilities(equipped_ability_names)
                    player.set_front_back_bar_abilities(front_bar_abilities, back_bar_abilities,
                                                        front_bar_slots, back_bar_slots)
                    player.bar_replaced = any(map(werewolf.is_werewolf_bar, (
                        player_info.champion_points, player_info.additional_data)))
                if line_replaces(player_info.gear_data, player.gear):
                    player.set_gear(player_info.gear_data)
                # The ring is off, and may be so in a combat that is not
                # listed: the bar in use under it can change (issue #573)
                if player_info.gear_data and not wears_oakensoul(player.gear):
                    self.build_issues.forget_oakensoul_bar(player.character_id or player_key)
                # The food and drink effects on the player as combat starts,
                # for the rule on a meal that runs out (build_issues). The
                # game writes a meal's fade as it lets go of a member, and
                # the line then lists none: the meal the line before listed
                # is kept as their bars are
                effects = list(player_info.ability_ids)
                meal = [a for a in effects if str(a) in food_ids()]
                if player.bars_withheld and not meal:
                    meal = [a for a in player.long_term_effects if str(a) in food_ids()]
                    effects += meal
                player.long_term_effects = effects
                self._note_archive_picks(player, player_info)
                self.current_encounter.seed_food(player.unit_id, meal,
                                                 kept=player.bars_withheld)
                # Buffs on the player as combat starts, with no GAINED line
                # of their own (Lucent Echoes at the pull): the pen/crit
                # tracker opens their spans here (pen_crit)
                self.pen_crit_tracker.seed(player_info.ability_ids, player_info.unit_id,
                                           player_info.timestamp,
                                           self._unit_kind(player_info.unit_id))
                # Store equipped ability IDs for gear set detection (both bars)
                player._equipped_ability_ids = set(player_info.champion_points + player_info.additional_data)
            
            # Always update session data with new player info, regardless of encounter status
            # This ensures player data is available when they join encounters later
            # Get player name and handle from unit ID mapping or current encounter
            player_name = ""
            player_handle = ""
            player_class_id = None
            
            if info_player is not None:
                player = info_player
                player_name = player.name
                player_handle = player.handle
                player_class_id = player.class_id
            elif player_info.unit_id in self.unit_id_to_handle:
                player_handle = self.unit_id_to_handle[player_info.unit_id]
                # Try to find player name from existing sessions
                for session_key, session_data in self.player_sessions.items():
                    if session_data.get('unit_id') == player_info.unit_id:
                        player_name = session_data.get('name', '')
                        player_class_id = session_data.get('class_id')
                        break
            
            if player_handle:  # Only update if we have a handle
                # The record's effects, which hold the meal kept for a
                # member the line gives no bars for, so that it goes with
                # them into a new zone as their bars' names and gear do
                self._update_player_session(
                    player_info.unit_id,
                    player_name,
                    player_handle,
                    equipped_ability_names,
                    player_info.gear_data,
                    player_class_id,
                    long_term_effects=(list(info_player.long_term_effects)
                                       if info_player is not None
                                       else list(player_info.ability_ids))
                )
                

    def _note_archive_picks(self, player: PlayerInfo, player_info) -> None:
        """The Verses and Visions *player_info*, a PLAYER_INFO line, lists
        for *player* in the Infinite Archive (verses_visions). The fight's
        first line of theirs counts: a fight the game cut in two has a second
        one, a stage's end can lie between them, and the fight goes by what it
        began with."""
        if player.archive_picks is not None or not archive_run.is_archive(self.current_zone_id):
            return
        enc = self.current_encounter
        enc.side_room = verses_visions.in_side_room(self._maps[-1][1].texture if self._maps else "")
        player.archive_picks = verses_visions.listed(
            player_info.ability_ids, player_info.ability_levels,
            self.ability_icons, self.ability_cache,
            self.transformations.ids() if player.is_local and not enc.side_room else (),
            self.transformations.told)

    def _handle_zone_changed(self, entry: ESOLogEntry):
        """Handle ZONE_CHANGED events to reset all known players."""
        # ZONE_CHANGED format: zone_id, zone_name, difficulty
        
        if len(entry.fields) >= 3:
            zone_id = entry.fields[0].strip('"')
            zone_name = entry.fields[1].strip('"')
            difficulty = entry.fields[2].strip('"')
            

            # A player who waited at 0 health long enough died, in the fight
            # that runs or just ended (issue #221); the line's own time, the
            # parser stamping ZONE_CHANGED with the zone id
            if self._waiting and self.current_encounter:
                self._settle_zero_health(casts.line_time(entry.original_line))

            # The group fighting on stops here (waiting_hits)
            self._settle_fought_on()

            # If there's an active encounter when zone changes, display it if it ended but wasn't shown
            if (self.current_encounter and self.current_encounter.combat_ended_at and 
                not self.current_encounter.finalized and self.current_encounter.players):
                self.current_encounter.finalized = True
                self._publish_fight(self.current_zone)
            
            # Reset any existing encounter
            if self.current_encounter:
                self.current_encounter = None
            
            # Update current zone and difficulty after processing previous zone's combat
            self.current_zone = zone_name
            self.current_zone_id = zone_id
            self.current_difficulty = difficulty
            # Its run is told by the TRIAL_ lines that follow, if any
            self.trial_run = ""
            self._notify('on_zone_changed', zone_name, difficulty)

            # Add this zone change to history for rewind functionality
            self._add_zone_to_history(entry.timestamp, zone_name, zone_id, difficulty)
            
            # Clean up offline players
            self._cleanup_offline_players()
            self._zone_characters = {}

            # Reset death counters for new zone
            self.zone_deaths = 0
            self.fight_deaths = 0
            self.fight_death_recaps = []
            self._recap_deaths = []
            # Unit ids start over: no player is followed at 0 health (#221)
            self._clear_zero_runs()
            # A fight's lead-in never reaches back past this line, and the
            # zone's maps and units are its own (fight_locator)
            self._zone_offset = self.line_offset
            self._maps = []
            self._replaced_units = []
            self._last_fight_entry = None
            self._resumed_fight_entry = None
            self._enemy_met_at = None
            self._held_fight = None
            self._listed_fight_entry = None
            # An Infinite Archive run's count is not told to a fight begun
            # from this line on: stages can end out of the zone, and the
            # next fights can be another run's (archive_run). The line's
            # time is its first field (the entry's is the zone id)
            self.archive_runs.leave(casts.line_time(entry.original_line))
            self.transformations.clear()
            # Unit ids are handed out afresh in each zone: the tracked
            # effects on hostiles and pets end here
            self.effect_tracker.zone_changed(entry.timestamp)
            self.pen_crit_tracker.zone_changed(entry.timestamp)
            self.group_buff_credit.zone_changed(entry.timestamp)
            self.set_buff_recorder.zone_changed(entry.timestamp)
            self._dummy_seen = False
            self._enemy_last_hit.clear()
            self._engaged_at_end = {}
            self.waiting_hits.reset()
            self._own_unit_casts.clear()
            self.death_recap_recorder.reset()
            self.cast_index.reset()
            self.effect_casters.reset()
            self.scribing.forget_players("unit:")
            # The same for the build-issue records on a second copy, which
            # last the session (build_issues)
            self.build_issues.retire_players("unit:")
            # The opener's memory starts again (the entry's timestamp is the
            # zone id: the line's own time is its first field)
            self.opener.reset(casts.line_time(entry.original_line))

            # Reset all tracking - create new encounter for this zone
            self.current_encounter = CombatEncounter()
            self.current_encounter.start_time = entry.timestamp
            

    def _handle_begin_combat_event(self, entry: ESOLogEntry):
        """Handle BEGIN_COMBAT events to start combat tracking."""
        # BEGIN_COMBAT format: timestamp,BEGIN_COMBAT (no additional data)
        
        
        # Check if we need to rewind to a previous zone
        if not self.current_zone and self.zone_history:
            self._rewind_to_last_zone()

        # The fight that just ended, cut in two by the game, or the group
        # still fighting on it: carry on with it
        # A player whose state reads 0 from here on may have died in the
        # fight (issue #221, _note_zero_state)
        self._fighting = True
        if self._continues_last_fight(entry.timestamp):
            # The game ended combat and began it again: a phase of the fight
            # (fight_events)
            self.events.note_resumed(
                entry.timestamp, entry.timestamp - self.current_encounter.combat_ended_at)
            self._resume_last_fight()
            return
        # Players who waited at 0 health long enough with no death line died
        # in the fight that ended (issue #221)
        if self._waiting:
            self._settle_zero_health(entry.timestamp, closing=True)
        # Else the group fighting on has stopped, and that fight's entry
        # takes their hits before a new fight begins (waiting_hits)
        self._settle_fought_on()

        # A new encounter for this fight, the zone's first too: the one a
        # zone change made has counted what came since the zone began, the
        # group buffing up and topping up before the pull, which is no
        # fight's (issues #282, #281; waiting_hits). Only a combat whose
        # line came and that never ended keeps the one in hand. A new one
        # takes the waiting hits, read here, before the kinds index forgets
        # their casts below
        in_hand = self.current_encounter
        before_line = in_hand is not None and not in_hand.finalized and in_hand.located is None
        opened = (in_hand is None or in_hand.finalized or before_line
                  or bool(in_hand.combat_ended_at and in_hand.players))
        taken = (self.waiting_hits.take(entry.timestamp, self.cast_index.targets_of)
                 if opened else [])

        # Per-fight death counter starts fresh with each combat; so do the
        # fight's casts in the kinds index and the recorder's list of recaps
        self.fight_deaths = 0
        self.fight_death_recaps = []
        self._recap_deaths = []
        self.cast_index.new_fight()
        self.death_recap_recorder.new_fight()
        self._last_fight_entry = None
        self._resumed_fight_entry = None
        self._enemy_last_hit.clear()
        self._engaged_at_end = {}
        # A combat that met no enemy is gone for good (see _note_enemy_met)
        self._held_fight = None

        # Grace period logic removed - encounters are finalized immediately on END_COMBAT

        # If we have a previous encounter that ended but wasn't displayed, display it now
        if (self.current_encounter and self.current_encounter.combat_ended_at and
            not self.current_encounter.finalized and self.current_encounter.players):
            self.current_encounter.finalized = True
            self._publish_fight(self.current_zone)
            # Don't reset to None - we'll reuse the encounter and preserve players
        
        # The players still dead as the last fight ended, should this one
        # carry that pull on (pull_outcome.TimeDead.carried); not those seen
        # up again between the fights, but those up by their own revive and
        # seen in no fight since, for the verdict only (issue #223)
        carried = carried_out = ()
        if (self.current_encounter and self.current_encounter.finalized
                and self.current_encounter.end_time
                and entry.timestamp - self.current_encounter.end_time
                <= pull_outcome.CONTINUE_GAP_S * 1000):
            carried = self.current_encounter.time_dead.still_dead()
            carried_out = self.current_encounter.time_dead.still_out()

        # Create a new encounter if we don't have one, if the previous one
        # was finalized (just above, for one that ended unpublished), or if
        # the one in hand is the zone's, which no line has opened
        if opened:
            # Create new encounter but preserve players and enemies from previous encounter in same zone
            old_players = {}
            old_enemies = {}
            old_pets = {}
            old_companions = {}
            old_companion_units = {}
            if self.current_encounter:
                if self.current_encounter.players:
                    old_players = self.current_encounter.players.copy()
                if self.current_encounter.enemies:
                    old_enemies = self.current_encounter.enemies.copy()
                old_pets = self.current_encounter.pet_ownership.copy()
                old_companions = self.current_encounter.companions.copy()
                old_companion_units = self.current_encounter.companion_units.copy()

            self.current_encounter = CombatEncounter()

            # Restore players, enemies and pets from previous encounter (they persist across combats in same zone)
            self.current_encounter.players = old_players
            self.current_encounter.enemies = old_enemies
            self.current_encounter.pet_ownership = old_pets
            self.current_encounter.companions = old_companions
            self.current_encounter.companion_units = old_companion_units
            if before_line:
                # What the zone's encounter saw before its first line that
                # is no tally, with no fight ended to carry it: who fell
                # before the pull, dead from its start (pull_outcome.
                # TimeDead.begin); how the bosses stood, so one the group
                # killed in the moments before the line is a kill
                # (pull_outcome.BossHealth); and the pools a role is read
                # from, left as they are, since a short first fight may
                # show a player on no cast
                self.current_encounter.time_dead = in_hand.time_dead
                self.current_encounter.boss_health = in_hand.boss_health
            else:
                # Reset resource tracking for all players for the new encounter
                for player in self.current_encounter.players.values():
                    player.reset_resources()

        # Players who left are off the new fight's list; one who came back
        # on a new unit id is keyed by it from here (presence.py). The unit
        # ids they were known by before, for the fight's unit table, whose
        # lead-in comes before this line (fight_locator)
        roster = fight_locator.roster_ids(self.current_encounter.players.values())
        # The dead it carries first, under the keys the last fight knew
        # them by: the roster moves them with their records (issue #267)
        self.current_encounter.time_dead.begin(entry.timestamp, carried, carried_out)
        self.current_encounter.start_fight_roster()
        # A fight counts its own star procs: those of a combat that never
        # ended, the one encounter kept here with all it has counted, start
        # again at this line (a new encounter has none, and a fight the
        # game cut in two returned above and keeps its count)
        self.current_encounter.star_procs.clear()
        # Whether the group and an enemy met in the moments before the line,
        # since the last fight ended or the zone began (see _note_enemy_met)
        self.current_encounter.met_enemy = (
            self._enemy_met_at is not None
            and entry.timestamp - self._enemy_met_at <= ENGAGED_ENEMY_MS)

        # Mark combat as active and set start time to BEGIN_COMBAT timestamp
        self.current_encounter.in_combat = True
        self.current_encounter.start_time = entry.timestamp
        # Where the fight's lines begin, and the map as its lead-in begins
        # (fight_locator); a fight the game cut in two returned above and
        # keeps its first part's
        lead_ms = entry.timestamp - fight_locator.LEAD_MS
        if self._replaced_units:
            self._replaced_units = [(unit, when) for unit, when in self._replaced_units
                                    if when >= lead_ms]
        self.current_encounter.located = fight_locator.FightStart(
            self.line_offset, self.session_offset, self.session_epoch_ms, self.session_stamp,
            self._zone_offset, fight_locator.map_before(self._maps, lead_ms), roster)
        self.current_encounter.end_offset = None
        # The opener: the memory of the moments before the line becomes
        # the fight's candidates (fight_opener)
        self.current_encounter.opening = self.opener.begin_combat(entry.timestamp)
        # And the group's hits from those moments are the fight's, counted
        # at END_COMBAT unless it is a blip (see BLIP_MS)
        if opened:
            self._open_hits_before_line(taken)
            self._note_own_unit_casts(entry.timestamp)


    def _continues_last_fight(self, timestamp_ms: int) -> bool:
        """Whether a BEGIN_COMBAT at *timestamp_ms* carries on the fight that
        just ended instead of starting one: it follows the END_COMBAT
        closely and an enemy the group was hitting when the fight ended is
        still alive (see COMBAT_RESUME_MS), or, however long after, the
        fight had boss damage, the group has fought on since and is still
        hitting one, the same record, its last hit since END_COMBAT and
        within FIGHT_ON_MS (waiting_hits)."""
        enc = self.current_encounter
        if (self._last_fight_entry is None or enc is None or not enc.finalized
                or enc.combat_ended_at is None):
            return False
        gap = timestamp_ms - enc.combat_ended_at
        if gap < 0:
            return False
        # Not any enemy hit since: the group's damage often reaches the next
        # pack between the two lines, and that is a new fight
        if gap <= COMBAT_RESUME_MS:
            return any(unit_id in self._enemy_last_hit for unit_id in self._engaged_at_end)
        # A boss pull only: trash the group was still finishing as a boss's
        # combat began would otherwise head the boss fight
        if not self.waiting_hits.fighting_on or enc.boss_damage <= 0:
            return False
        for unit_id, record in self._engaged_at_end.items():
            hit_at = self._enemy_last_hit.get(unit_id)
            if (hit_at is not None and enc.combat_ended_at <= hit_at
                    and timestamp_ms - hit_at <= FIGHT_ON_MS
                    and enc.enemies.get(unit_id) is record):
                return True
        return False

    def _resume_last_fight(self):
        """Reopen the encounter END_COMBAT closed. Its damage, deaths and
        players are kept, and the entry frontends already have is brought up
        to date when the fight ends (see _publish_fight)."""
        enc = self.current_encounter
        # The group's hits between the two lines: on this encounter, the
        # group fighting on; the others waited, and are its own now. The
        # earlier ones a blip left wait on, and the ended fight stays
        # (waiting_hits)
        for hit in self.waiting_hits.carried_on(enc.combat_ended_at):
            self._credit_waiting_hit(enc, hit)
        enc.finalized = False
        enc.in_combat = True
        enc.combat_ended_at = None
        enc.end_time = 0
        # A combat event between the two lines moved the start
        # (see _handle_combat_event)
        enc.start_time = self._last_fight_start
        # Who was at it is asked again as it ends: those the first part had
        # stay, unless it had everyone for want of a PLAYER_INFO, since the
        # second part may have them (_players_there)
        enc.there_settled = False
        if not enc.described:
            for player in enc.players.values():
                player.was_there = False
        self._resumed_fight_entry = self._last_fight_entry
        # The opener stands; what came between the two lines is dropped
        self.opener.resume()
        # The dead stay dead, and the pull is judged again against the one
        # before it (pull_outcome)
        enc.time_dead.resume()
        self._last_pull = self._prior_pull

    def _count_enemy_hit(self, entry: ESOLogEntry, result: str, value: int, source_id: str,
                         target_id: str, enemy: EnemyInfo):
        """A hit of the group's (*source_id*, a player or a player's pet) on
        the hostile *enemy*, from the COMBAT_EVENT *entry*. In a fight the
        encounter counts it. After a listed fight's END_COMBAT its
        encounter counts the group fighting on its enemies, and every other
        hit waits for the next fight's line, not on that encounter, whose
        entry is built again with the hits fought on (waiting_hits). Before
        a zone's first line there is no fight yet: the hit waits for the
        line as between two fights, and the zone's encounter counts it too,
        since a session that opens mid-fight has no line and is listed from
        that encounter at its END_COMBAT. A combat held for want of an
        enemy has no entry: its encounter counts each hit, and a copy
        waits."""
        enc = self.current_encounter
        fields = entry.fields
        if not enc.finalized:
            read = self._credit_enemy_hit(enc, entry.timestamp, result, value, source_id,
                                          target_id, enemy, fields[6], fields[1], fields[5])
            if enc.located is not None:
                return  # in a fight
        elif self._last_fight_entry is None:
            read = self._credit_enemy_hit(enc, entry.timestamp, result, value, source_id,
                                          target_id, enemy, fields[6], fields[1], fields[5])
        elif self.waiting_hits.fought_on(enemy, entry.timestamp):
            self._credit_enemy_hit(enc, entry.timestamp, result, value, source_id, target_id,
                                   enemy, fields[6], fields[1], fields[5])
            return
        else:
            read = enc.read_hit(source_id, fields[5], fields[6], self.cast_index)
        if read is not None:
            self.waiting_hits.keep(GroupHit(entry.timestamp, result, value, source_id, target_id,
                                            enemy, fields[6], fields[1], fields[5], *read))

    def _credit_enemy_hit(self, enc: CombatEncounter, timestamp: int, result: str, value: int,
                          source_id: str, target_id: str, enemy: EnemyInfo, ability_id: str,
                          damage_type: str, cast_id: str,
                          area: tuple[bool, str] | None = None, link: tuple | None = None):
        """Count one hit of the group's on the hostile *enemy* in *enc*: the
        enemy's damage, the group's and the bosses' totals, and the
        hitter's record with the hit's time, result, ability, target and
        kinds (CombatEncounter.add_damage_to_player), the kinds read from
        the cast index, or *area* when the index was read earlier, and the
        hitter by the encounter, or by *link* when it was read earlier.
        Returns what add_damage_to_player read: (kinds, hitter), or None."""
        enc.hit_enemies.add(enemy)
        if target_id not in enc.enemy_damage:
            enc.enemy_damage[target_id] = 0
            # Add enemy's max health to total when first damaged
            if enemy.max_health > 0:
                enc.total_health_damaged += enemy.max_health
        enc.enemy_damage[target_id] += value
        # Update total group damage
        enc.total_damage += value
        if enemy.is_boss:
            enc.boss_damage += value
        # Track individual player damage, and the hit's time, result,
        # ability and target for the dps time and breakdown
        credited = enc.add_damage_to_player(
            source_id, value, to_boss=enemy.is_boss, timestamp=timestamp, result=result,
            ability_id=ability_id, target_id=target_id,
            accrue_companions=self.companion_accrual, damage_type=damage_type,
            cast_id=cast_id, cast_index=self.cast_index, area=area, link=link)
        # Update the most damaged hostile monster
        enc.update_most_damaged_hostile(target_id)
        return credited

    def _open_hits_before_line(self, taken: list[GroupHit]) -> None:
        """At the line, the hits the fight took (WaitingHits.take) whose
        hitter is on the new fight's list: a player who left before the
        line is off it, and so are their hits and their pets'; a player
        back on a new unit id is the same record, re-keyed, and so is
        their companion's, whose row key holds the owner's id (the hit
        keeps the records, and their keys are read when it is counted).
        They are the fight's, a meeting with an enemy that lists it, and
        count at its END_COMBAT unless it is a blip
        (_settle_hits_before_line). Their casts go back into the kinds
        index the line has just emptied, so a cast that strikes another
        unit after the line is area on both sides."""
        enc = self.current_encounter
        pending = []
        for hit in taken:
            player, companion, _as_pet = hit.hitter
            if player is None and companion is None:
                continue  # nobody's: in the group's total it would be on no row
            if player is not None and enc.players.get(player.unit_id) is not player:
                continue
            if companion is not None and enc.companions.get(companion.key) is not companion:
                continue
            pending.append(hit)
            if hit.result in CAST_RESULTS:
                self.cast_index.note_hit(hit.source_id, hit.cast_id, hit.ability_id,
                                         hit.target_id)
        enc.hits_before_line = pending
        if pending:
            enc.met_enemy = True

    def _note_own_unit_hit(self, entry: ESOLogEntry, result: str, value: int, source_id: str,
                           target_id: str, enemy: EnemyInfo) -> None:
        """A hit of the group's on a hostile unit that is no enemy of the
        group (CombatEncounter.group_enemy). It counts for nobody. Its cast
        is kept for the next fight's line (_keep_own_unit_cast), and the hit
        goes into the encounter's tally of what the damage window leaves out
        (CombatEncounter.note_left_out_hit). After END_COMBAT too: an ended
        encounter is read again only for a fight that takes the group's hits
        since, as the group fights on, combat begins again (waiting_hits) or
        a held combat is listed late (_list_held_fight). A unit with a handle
        in its name is not named there, since the Hide names mask would not
        hide it in that line: a companion that turned hostile
        (companions.shown_name), also one that COMPANION_MONSTER_IDS does
        not know yet, which keeps the log's name."""
        if result in CAST_RESULTS:
            self._keep_own_unit_cast(entry, source_id, target_id)
        if "@" not in enemy.name:
            self.current_encounter.note_left_out_hit(source_id, enemy.name, value, result,
                                                     self.companion_accrual)

    def _keep_own_unit_cast(self, entry: ESOLogEntry, source_id: str, target_id: str) -> None:
        """A cast's hit on a player's own hostile unit
        (CombatEncounter.group_enemy) outside a fight is kept for the next
        fight's line, as a hit on an enemy waits for it (waiting_hits). The
        line empties the kinds index and _note_own_unit_casts puts the cast
        back, so the same cast's hit on an enemy after the line is still
        area. In a fight the index has the hit already, and the next line
        forgets it, as it does the cast of a hit that the fight counted."""
        enc = self.current_encounter
        if not enc.finalized and enc.located is not None:
            return
        kept = self._own_unit_casts
        kept.append((entry.timestamp, source_id, entry.fields[5], entry.fields[6], target_id))
        horizon = entry.timestamp - fight_opener.OPENER_WINDOW_MS
        while kept[0][0] < horizon:
            kept.popleft()

    def _note_own_unit_casts(self, start_ms: int) -> None:
        """At the line of the fight that begins at *start_ms*, after the
        kinds index was emptied: the casts that struck a player's own
        hostile unit in the last OPENER_WINDOW_MS, the moments a line takes
        its waiting hits from, go back into it (_keep_own_unit_cast)."""
        horizon = start_ms - fight_opener.OPENER_WINDOW_MS
        for at, source_id, cast_id, ability_id, target_id in self._own_unit_casts:
            if at >= horizon:
                self.cast_index.note_hit(source_id, cast_id, ability_id, target_id)

    def _settle_hits_before_line(self, enc: CombatEncounter) -> None:
        """A listed fight of BLIP_MS or more, at its END_COMBAT or when a
        held combat is listed late, counts the hits it took at its line,
        before its entry is built, and the waiting starts again, a later
        line leaving the enemy records it hit to it, and the group may
        fight on them. A blip counts none and changes nothing
        (waiting_hits)."""
        if enc.end_time - enc.start_time < BLIP_MS:
            return
        hits, enc.hits_before_line = enc.hits_before_line, []
        for hit in hits:
            self._credit_waiting_hit(enc, hit)
        self.waiting_hits.settled(enc.hit_enemies, enc.combat_ended_at)

    def _credit_waiting_hit(self, enc: CombatEncounter, hit: GroupHit) -> None:
        """Count in *enc* a hit that waited between fights (waiting_hits),
        by the same code as a live hit, its kinds and hitter as read then.
        A hit read single whose cast struck a second unit since is area, as
        a cast's watcher makes it in a fight."""
        area = hit.area
        if area == (False, 'none') and self.cast_index.targets_of(hit.source_id,
                                                                   hit.cast_id) >= 2:
            area = (True, 'cast')
        self._credit_enemy_hit(enc, hit.timestamp, hit.result, hit.value, hit.source_id,
                               hit.target_id, hit.enemy, hit.ability_id, hit.damage_type,
                               hit.cast_id, area=area, link=hit.hitter)

    def _settle_fought_on(self):
        """The group fighting on the enemies of the fight that ended has
        stopped (waiting_hits.FIGHT_ON_MS without a hit on one), or combat
        began again as a new fight, or the zone, the session or the log
        ended. If the fight took hits since its END_COMBAT, it is built
        again, and the entry frontends hold takes the figures those hits
        decide (waiting_hits.take_damage_figures), everything else as
        END_COMBAT left it; the pull is read again against the one before
        it, and the frontends are told."""
        if not self.waiting_hits.stop():
            return
        try:
            self._take_fought_on()
        except Exception as problem:
            # The fight keeps what END_COMBAT gave it, and the line that
            # brought this on, often the next fight's first, is still read
            # (unread_lines)
            self.unread.note_end(problem)

    def _take_fought_on(self):
        """_settle_fought_on's work, once the group has stopped."""
        entry, enc = self._last_fight_entry, self.current_encounter
        if entry is None or enc is None:
            return
        # A combat event since END_COMBAT moved the start (see
        # _handle_combat_event), and the last pull is this fight's own
        start, enc.start_time = enc.start_time, self._last_fight_start
        last_pull, self._last_pull = self._last_pull, self._prior_pull
        try:
            rebuilt = self._build_fight_entry(entry.zone_name, again=True)
        finally:
            enc.start_time = start
            self._last_pull = last_pull
        if rebuilt is None:
            return
        take_damage_figures(entry, rebuilt)
        self._last_pull = entry.pull if entry.pull is not None else self._prior_pull
        changed = pull_outcome.mark_context(self._instance_fights())
        self._notify('on_fight_updated', entry)
        for earlier in changed:
            if earlier is not entry:
                self._notify('on_fight_updated', earlier)

    def finish(self):
        """The log has ended (a replay reached its last line): a fight the
        group was still fighting on takes their hits (waiting_hits), and
        one still in combat is listed as it stood at that line
        (_close_open_fight). Only a replay knows its last line is the last:
        the live tail never calls this, as the end of the file there means
        only that the game has not written the next lines yet."""
        self._settle_fought_on()
        if self._last_line is not None:
            self._close_open_fight(casts.line_time(self._last_line.original_line))

    def _close_crashed_fight(self):
        """A BEGIN_LOG has come with the last session's fight still in
        combat and no END_LOG: the game stopped without writing one, as in
        a crash, and the new session follows in the same log. The fight is
        listed as it stood at the last session's last line, as at END_LOG
        (_close_open_fight), before the new session's line resets times,
        units and offsets; at the new line's time it would end in another
        session's clock. A split log holds one session, so a replay of the
        crashed session's split lists it the same way, at its last line
        (finish).

        No log of the maintainer has one: the 253 sessions of the 17 raw
        logs of September 2025 to December 2026 each end in END_LOG. So it
        is not known whether a crash leaves its last line whole. One cut
        short would have the new BEGIN_LOG written onto it, and the parser
        would not see that line as a BEGIN_LOG: the fight is lost then, as
        before, and so is the new session's start.

        Live, this runs when the game next writes to the log, which may be
        days later; attached after that, the app replays only the newest
        session, so the fight is listed live only by a review of the log."""
        last = self._last_line
        if last is None:
            return
        offset, self.line_offset = self.line_offset, self._last_line_offset
        try:
            self._close_open_fight(casts.line_time(last.original_line))
        except Exception as problem:
            # The new session's BEGIN_LOG, which brought this on, is still
            # read: without it the session's fights would carry the crashed
            # one's stamp and times (unread_lines)
            self._fighting = False
            if self.current_encounter is not None:
                # Half ended, it is no fight of the new session either
                self.current_encounter.finalized = True
            self.unread.note_end(problem)
        finally:
            self.line_offset = offset

    def _close_open_fight(self, timestamp_ms: int):
        """The log stopped at *timestamp_ms* with the fight that began
        still in combat: END_LOG came, a replay's last line, or the last
        line before a new session's BEGIN_LOG (_close_crashed_fight), and
        no END_COMBAT will. The fight is listed as it stood then, by the code
        that lists any other (_end_fight); its pull says the log stopped
        (pull_outcome, Logging stopped). Until issue #460 only END_COMBAT
        listed a fight, so this one was lost without a word.

        Over the maintainer's 438 split logs of January to December 2026,
        11,101 combats have both lines and 15 never end, each the last of
        its log, with no zone change in it. Three stop at END_LOG: 736 s
        and 256 s in Opulent Ordeal, the second its log's only fight, and
        23 s in the Night Market, each among adds with no boss hit yet, so
        with no pull. The other 12 logs have no END_LOG and are copies, cut
        short, of longer splits of the same session (issue #85); 7 of them
        stop in a pull. Two of the 12 stop in the second part of a fight
        the game cut in two, whose entry is brought up to date.

        A fight is open from its BEGIN_COMBAT until it is finalized. Combat
        events and casts between fights set in_combat too, so that flag
        alone would list a fight that ended a second time, or the group
        buffing up before a pull.

        The two lines are the logging player's combat, and a fight of theirs
        already under way as logging begins has its BEGIN_COMBAT too: the
        game writes it among the session's first lines, after the roster's
        UNIT_ADDED and before PLAYER_INFO, 3 to 6 ms in (issue #475). The
        maintainer's logs hold 253 sessions in the 18 raw logs, 458 in the
        11 archived ones (September to December 2026) and 438 split logs,
        copies of sessions. None has an END_COMBAT before its first
        BEGIN_COMBAT, and 9 sessions begin in a fight that way. One of
        them, cut before its END_COMBAT, is listed with the figures it has
        at that line.

        A fight the group is in as logging begins, with the logging player
        out of combat, has no line, and is no fight of theirs: 2 of the 458
        archived sessions open with the group hitting enemies already hurt.
        In one the logging player joins at 3.2 s, and that fight takes the
        group's hits from the 10 s before its line (waiting_hits); in the
        other not until 43.7 s, after the two enemies died, and those hits
        are in no fight. So hits with no BEGIN_COMBAT behind them (located
        is None) are not listed here."""
        enc = self.current_encounter
        if not self._fighting or enc is None or enc.finalized or enc.located is None:
            return
        self._end_fight(timestamp_ms, log_stopped=True)

    def _note_enemy_hit(self, entry: ESOLogEntry):
        """Remember when the group last hit each living enemy, which tells a
        fight the game cut in two from a new one (see _continues_last_fight)."""
        enc = self.current_encounter
        target_unit_id = entry.fields[17]
        if enc.group_enemy(target_unit_id) is None:
            return
        source_unit_id = entry.fields[7]
        if not (enc.player_of(source_unit_id)
                or source_unit_id in enc.pet_ownership):
            return
        # The target's health after the hit: "current/max"
        health = entry.fields[18].split("/")[0] if len(entry.fields) > 18 else ""
        if health == "0":
            self._enemy_last_hit.pop(target_unit_id, None)
        else:
            self._enemy_last_hit[target_unit_id] = entry.timestamp

    def _note_enemy_met(self, timestamp_ms: int, result: str, hit_value: int,
                        ability_id: str, source_id: str, source_health: str,
                        target_id: str, target_health: str):
        """A combat event of *result* and *hit_value*, or a cast
        (fight_opener.CAST, value 0), at *timestamp_ms*, with each unit's
        'current/max' health on the line: the fight it falls in met an
        enemy when it passed between the group (a player, a player's pet or
        companion) and an enemy (a hostile unit, never a companion or a
        released pet, see CombatEncounter.group_enemy). The group's line on an enemy
        counts whatever its result or value, but on a dead one only the kill
        (a hit above 0, or DIED_XP); an enemy's line on the group counts as
        the opener counts a monster's act (ENEMY_ACT_RESULTS): not from a
        dead enemy, and not a mechanic (fight_opener.is_mechanic).

        Design: Combat with no enemy in it. The game enters combat for more
        than enemies: for the group's weapon enchants, area damage and heavy
        attacks on a neutral unit (Vateshran Hollows' Brimstone Orbs, broken
        to cross the lava, or a Tomeshell in the Infinite Archive), for the
        hits of a neutral trap (the Aetherian Archive's Shock and Frost
        Traps), a unit the log never added (Cradle of Shadows' Pull of
        Darkness), a hazard (the Infinite Archive's Molten Destruction), the
        Arcane Knot's Temporal Splinters or a dead boss's poison, or for
        nothing the log shows (two half-minute spells in Sunspire with no
        combat event at all). Each ends with END_COMBAT and was listed as a
        fight with nothing in it. Over the 395 split logs of January to
        November 2026 that hold fights (9,023 of them), 58 in 29 logs met no
        enemy from 10 s before BEGIN_COMBAT (since the last fight ended, as
        the opener reads it, see fight_opener) to END_COMBAT: none had a hit
        on an enemy or a player's death, 13 took damage, 15 lasted under a
        second. Such combat is held back at END_COMBAT and never listed,
        unless a player died in it or dies just after it ends (see
        LATE_DEATH_GRACE_MS): a death to a trap keeps its fight and recap.
        A trial's END_TRIAL in or after one goes to the last fight listed
        (_trial_won_before_held): in one Lucent Citadel run it came 9 s
        after Xoryn died, in an Arcane Knot combat, and now sits on Xoryn's
        fight. Replayed with this rule, that was the only change to the
        entries of the fights still listed. The 10 s before the line count
        because the group's first hits often land before it: a survey of
        combat events found 30 fights that met an enemy only there, none
        with damage of its own (the hits went to the fight before; since
        issue #162 a fight counts its hits from those 10 s, see
        waiting_hits). A cast counts as the opener's does: five
        of the survey's empty fights stay listed for a monster's cast at a
        player or a player's at a boss, acts the opener names."""
        if target_id == '*':
            return
        enc = self.current_encounter
        if enc.group_enemy(target_id) is not None:
            met = (self._opener_side(enc, source_id) is not None
                   and (not self._zero_health(target_health) or result == 'DIED_XP'
                        or (result in DAMAGE_RESULTS and hit_value > 0)))
        else:
            enemy = enc.group_enemy(source_id)
            met = (enemy is not None and result in ENEMY_ACT_RESULTS
                   and self._opener_side(enc, target_id) is not None
                   and not self._zero_health(source_health)
                   and not fight_opener.is_mechanic(enemy.monster_id, ability_id, enemy.name,
                                                    self.ability_cache.get(ability_id)))
        if met:
            self._enemy_met_at = timestamp_ms
            if not enc.finalized:
                enc.met_enemy = True

    def _publish_held_fight(self, timestamp_ms: int):
        """A player's death at *timestamp_ms*, just after a combat that met
        no enemy ended (see LATE_DEATH_GRACE_MS), makes it a fight after
        all: it is listed as it ended, and the death is then its late one
        (see _note_enemy_met)."""
        enc = self.current_encounter
        if self._held_fight is None or self._held_fight[0] is not enc:
            return
        if 0 <= timestamp_ms - enc.combat_ended_at <= LATE_DEATH_GRACE_MS:
            self._list_held_fight()

    def _list_held_fight(self):
        """List the combat held back for want of an enemy, as it ended."""
        enc = self.current_encounter
        # A combat event since END_COMBAT moved the start (see
        # _handle_combat_event)
        enc.start_time = self._held_fight[1]
        self._held_fight = None
        # Its entry is built from the encounter, which has every hit since
        # it ended: the next line counts none of them again. Listed, it is a
        # fight, and settles as one (waiting_hits)
        self.waiting_hits.listed_late(enc.combat_ended_at)
        self._settle_hits_before_line(enc)
        self._publish_fight(self.current_zone)

    def _trial_won_before_held(self, result: dict):
        """A trial's END_TRIAL in a combat held back for want of an enemy,
        or just after one (after an arena's last boss, or as a dead boss's
        poison still ticks): the run was won in the last fight listed,
        which takes the result, as the fight carrying END_TRIAL would. With
        no fight listed in the zone, the held combat is listed with it."""
        entry = self._listed_fight_entry
        if entry is None:
            self.current_encounter.trial_result = result
            self._list_held_fight()
            return
        entry.trial_result = result
        pull_outcome.note_trial_end(entry.pull)
        self._notify('on_fight_updated', entry)

    def _handle_end_combat_event(self, entry: ESOLogEntry):
        """Handle END_COMBAT events: the fight is over."""
        # END_COMBAT format: timestamp,END_COMBAT (no additional data)
        self._end_fight(entry.timestamp)

    def _end_fight(self, timestamp_ms: int, log_stopped: bool = False):
        """End the fight in hand at *timestamp_ms*, finalize its encounter
        and list it: at END_COMBAT, or, *log_stopped*, where the log stopped
        with the fight still in combat (_close_open_fight)."""
        # The opener's pending millisecond settles into the fight before it
        # is built, and a new memory starts (fight_opener)
        self.opener.end_combat(timestamp_ms)
        # A meeting from here on is the next fight's, as for the opener
        # (see _note_enemy_met)
        self._enemy_met_at = None

        # The living enemies the group hit in the fight's last seconds: if
        # combat starts again at once, or while the group still hits one,
        # they tell whether it is the same fight
        enemies = self.current_encounter.enemies if self.current_encounter else {}
        self._engaged_at_end = {
            unit_id: enemies.get(unit_id) for unit_id, hit in self._enemy_last_hit.items()
            if timestamp_ms - hit <= ENGAGED_ENEMY_MS}

        # Immediately finalize encounter if there are any players
        # A player at 0 health from here on is no death to wait for (issue
        # #221, _note_zero_state)
        self._fighting = False
        if self.current_encounter and self.current_encounter.players:
            # Players at 0 health long enough with no death line died in the
            # fight (issue #221); one still waiting can yet die in the
            # late-death grace (_count_zero_death)
            if self._waiting:
                self._settle_zero_health(timestamp_ms)
            self.current_encounter.log_stopped = log_stopped
            self.current_encounter.end_time = timestamp_ms
            self.current_encounter.end_offset = self.line_offset  # fight_locator
            self.current_encounter.combat_ended_at = timestamp_ms
            self.current_encounter.in_combat = False
            # Who was still dead as the fight ended (pull_outcome)
            self.current_encounter.time_dead.end(timestamp_ms)
            # Immediately display summary and finalize encounter
            self.current_encounter.finalized = True
            if self.current_encounter.located is None:
                # Combat with no BEGIN_COMBAT line (a session that opens
                # mid-fight) counted the group's hits as they came: the
                # copies kept for a line are no later fight's (waiting_hits)
                self.waiting_hits.counted()
            if self.current_encounter.met_enemy or self.fight_deaths:
                # The hits it took at its line count now, unless it was a
                # blip, and a hit from here on waits for the next line
                self._settle_hits_before_line(self.current_encounter)
                self._publish_fight(self.current_zone)
            else:
                # Combat with no enemy in it: held back, listed only should
                # a player die as it ends (see _note_enemy_met). It is no
                # fight to the waiting hits either: they wait on, the last
                # listed fight still the ended one (waiting_hits)
                self._held_fight = (self.current_encounter, self.current_encounter.start_time)
                if self.current_encounter.trial_result is not None:
                    self._trial_won_before_held(self.current_encounter.trial_result)

    # Grace period logic removed - encounters are finalized immediately on END_COMBAT


    def get_absolute_timestamp(self, relative_timestamp_ms: int) -> Optional[int]:
        """Convert a relative timestamp (milliseconds since logging began) to absolute Unix timestamp.
        None when the log's start is unknown, or a damaged line makes it no
        date (issue #490): a frontend that names a file or a key by it would
        raise there, or give every fight of the session one key."""
        if self.log_start_unix_timestamp and relative_timestamp_ms >= 0:
            import datetime
            try:
                # log_start_unix_timestamp is in seconds, relative_timestamp_ms is in milliseconds
                absolute = self.log_start_unix_timestamp + (relative_timestamp_ms / 1000)
                datetime.datetime.fromtimestamp(absolute)
            except (OverflowError, ValueError, OSError):
                return None
            return absolute
        return None

    def get_absolute_timestamp_formatted(self, relative_timestamp_ms: int) -> str:
        """Convert a relative timestamp to formatted absolute time string."""
        absolute_timestamp = self.get_absolute_timestamp(relative_timestamp_ms)
        if absolute_timestamp:
            try:
                import datetime
                dt = datetime.datetime.fromtimestamp(absolute_timestamp)
                return dt.strftime("%Y-%m-%d %H:%M:%S")
            except (OverflowError, ValueError, OSError):
                pass
        return "Unknown Time"

    def _handle_begin_log_event(self, entry: ESOLogEntry):
        """Handle BEGIN_LOG events to extract Unix timestamp."""
        # BEGIN_LOG format: timestamp,BEGIN_LOG,unix_timestamp,version,"server","language","build"
        # The Unix timestamp is in the entry.timestamp field (fields[2] from original line)
        # Note: The timestamp in the log is in milliseconds, convert to seconds for Unix timestamp
        # The group fighting on stops with the session, its fight read with
        # the session's times (waiting_hits)
        self._settle_fought_on()
        if entry.timestamp > 0:
            self.log_start_unix_timestamp = entry.timestamp // 1000  # Convert milliseconds to seconds
        # The game version that wrote this session, the line's last field
        # ("eso.live.12.1"), on each of its fights for the fight history
        # (fight_index, issue #170)
        self.game_version = entry.fields[4] if len(entry.fields) > 4 else ""
        # The stamp the splitter names this session's file with, from the
        # same milliseconds by the same function, on each of its fights so
        # the Instance tab can find their split (session_splits, issue #194)
        try:
            self.session_stamp = split_retention.session_stamp(entry.timestamp)
        except (OverflowError, OSError, ValueError):
            self.session_stamp = ""
        # Every offset of the session's fights counts from this line, which
        # its Unix ms name exactly; the zone and its maps come after it
        # (fight_locator)
        self.session_offset = self.line_offset
        self.session_epoch_ms = entry.timestamp if entry.timestamp > 0 else None
        self._zone_offset = None
        self._maps = []
        self._replaced_units = []
        # An Infinite Archive run that goes on through a new session has
        # no count in it: stages can have ended that no line was written
        # for (archive_run)
        self.archive_runs.new_session()
        self.transformations.clear()
        # Relative-ms offsets restart with each BEGIN_LOG session (the
        # entry's timestamp is the Unix time: the line's own is its first
        # field)
        self.opener.reset(casts.line_time(entry.original_line), new_session=True)
        self.set_buff_recorder.reset()
        self.effect_tracker.reset()
        self.pen_crit_tracker.reset()
        self.death_recap_recorder.reset()
        self.cast_index.reset()
        self.effect_casters.reset()
        # Times and unit ids start over: no player is followed at 0 health
        # (#221)
        self._clear_zero_runs()
        self._hit_abilities.clear()
        self._last_fight_entry = None
        self._resumed_fight_entry = None
        self._enemy_last_hit.clear()
        self._engaged_at_end = {}
        self.waiting_hits.reset()
        self._own_unit_casts.clear()
        self._enemy_met_at = None
        self._held_fight = None
        self._listed_fight_entry = None
        # A mastery found from here on is not filled into the last
        # session's fights: a character may have changed between sessions
        self._mastery_rows.clear()
        # The game lists every script combination again in a new session,
        # and numbers its players anew
        self.scribing.reset()
        self.scribing_keys.clear()
        self._scribing_characters.clear()
        # ... so the anonymous members' letters start again (anon_names),
        # in a set of their own: the last session's players read as they did
        self.anon_letters = anon_names.AnonLetters()
        self.werewolf.reset()
        self.casts.reset()
        self._built_casts = None
        self.events.reset()
        self.resources.reset()
        self.build_issues.reset()
        self.group_buff_credit.reset()
        # The game version that wrote this session, the line's last field
        # ("eso.live.12.1"), against the bundled data's (data_staleness)
        self.data_check.reset(entry.fields[4] if len(entry.fields) > 4 else "")
        self._notify('on_data_check', self.data_check.check())

    def _handle_trial_init(self, entry: ESOLogEntry):
        """TRIAL_INIT: the state of the instance's trial on entering it. A
        run in progress gives its start, by which its fights are known to
        be of the instance the group was in before (fight_blocks). A
        completed=T here is a run finished before this session or split,
        not one of its fights' (trial_result), and gives no start."""
        # TRIAL_INIT format: timestamp,TRIAL_INIT,id,inProgress,completed,startTimeMS,durationMS,success,finalScore
        # The parser hands the log's T on as 'True'
        in_progress = len(entry.fields) > 3 and entry.fields[1] in ("T", "True")
        self.trial_run = entry.fields[3] if in_progress and entry.fields[3] != "0" else ""

    def _handle_begin_trial(self, entry: ESOLogEntry):
        """BEGIN_TRIAL: the trial's timer started, and with it the run its
        fights are in from here on (fight_blocks)."""
        # BEGIN_TRIAL format: timestamp,BEGIN_TRIAL,id,startTimeMS
        if len(entry.fields) > 1:
            self.trial_run = entry.fields[1]

    def _handle_end_trial(self, entry: ESOLogEntry):
        """END_TRIAL: the run's result (trial_result), for the fight it
        ended. The line comes inside the final fight, which carries it from
        END_COMBAT on; when it comes after that fight was sent (an arena's,
        about 4 seconds later), the sent entry takes it and frontends are
        told. A run that did not succeed has no result."""
        # END_TRIAL format: timestamp,END_TRIAL,id,durationMS,success,finalScore,finalVitalityBonus
        result = trial_result.from_end_trial(entry.fields, self.current_zone,
                                             self.current_difficulty)
        if result is None:
            return
        # The line's own moment, for the frontends that act on the result
        # before the fight carrying it is delivered (the score banner,
        # issue #167): END_COMBAT trails a successful END_TRIAL by up to
        # 6 s on the real logs (median 0 s, p90 5.9 s over 148 runs), and
        # the banner is on screen for ten seconds from this line
        result['ended_epoch'] = self.get_absolute_timestamp(entry.timestamp)
        self._notify('on_trial_result', result)
        enc = self.current_encounter
        if enc is None:
            return
        # Finalized, not in_combat, tells a fight already sent: any combat
        # event after END_COMBAT sets in_combat again (Blackrose Prison's
        # END_TRIAL follows a few such events)
        if enc.finalized:
            if self._last_fight_entry is not None:
                # On the encounter too: should the fight carry on (see
                # COMBAT_RESUME_MS), its entry is built again from it
                enc.trial_result = result
                self._last_fight_entry.trial_result = result
                # The run was won in that fight: its boss died (pull_outcome)
                pull_outcome.note_trial_end(self._last_fight_entry.pull)
                self._notify('on_fight_updated', self._last_fight_entry)
            elif self._held_fight is not None and self._held_fight[0] is enc:
                self._trial_won_before_held(result)
        elif enc.in_combat:
            enc.trial_result = result

    def _handle_map_changed(self, entry: ESOLogEntry):
        """MAP_CHANGED: the map the log's coordinates are fractions of from
        this line on. The zone's are kept, so a fight's locator can name the
        map in force as its lead-in begins (fight_locator); the entry's
        timestamp is the map id, the line's own time its first field."""
        fields = entry.fields
        if len(fields) >= 3:
            self._maps.append((casts.line_time(entry.original_line),
                               fight_locator.MapFrame(fields[0], fields[1], fields[2])))
            # A phase of the fight (fight_events)
            self.events.note_map(casts.line_time(entry.original_line), fields[1])
            if len(self._maps) > fight_locator.MAPS_KEPT:
                del self._maps[0]

    def _prune_replaced_units(self, now_ms: int) -> None:
        """Keep of the units whose id was handed out again only those a
        fight still to be built could need: replaced since LEAD_MS before
        now (a fight to come), before the fight running, or before the
        last one while it may yet go on (cut in two, the group fighting
        on, a held combat listed late). Without it a zone with no fight,
        a city or a house for hours, would keep every one."""
        floor = now_ms - fight_locator.LEAD_MS
        enc = self.current_encounter
        if enc is not None and enc.in_combat:
            floor = min(floor, enc.start_time - fight_locator.LEAD_MS)
        if (self._last_fight_entry is not None and enc is not None
                and enc.combat_ended_at is not None
                and (self.waiting_hits.fighting_on
                     or now_ms - enc.combat_ended_at <= COMBAT_RESUME_MS)):
            floor = min(floor, self._last_fight_start - fight_locator.LEAD_MS)
        if self._held_fight is not None:
            floor = min(floor, self._held_fight[1] - fight_locator.LEAD_MS)
        self._replaced_units = [(unit, when) for unit, when in self._replaced_units
                                if when >= floor]

    def _fight_locator(self, enc: CombatEncounter) -> fight_locator.FightLocator:
        """Where the fight's lines are in the log and who its units are, for
        a view that re-reads the fight (fight_locator)."""
        start = enc.located
        if start is None:
            # Combat with no BEGIN_COMBAT line (a session that opens mid-fight)
            start = fight_locator.FightStart(
                None, self.session_offset, self.session_epoch_ms, self.session_stamp,
                self._zone_offset,
                fight_locator.map_before(self._maps, enc.start_time - fight_locator.LEAD_MS), ())
        # An END_COMBAT in a session begun since is not in the fight's session
        end_offset = enc.end_offset if start.session_epoch_ms == self.session_epoch_ms else None
        units = fight_locator.unit_table(enc, enc.start_time, enc.end_time, start.roster,
                                         self._replaced_units)
        return fight_locator.locate(start, end_offset, enc.start_time, enc.end_time, units)

    def _handle_end_log_event(self, entry: ESOLogEntry):
        """Handle END_LOG events. Until issue #225 the parser handed END_LOG
        over as ENDLOG, so this never ran: a wait at 0 health that had
        lasted the hold by a log's END_LOG, with no line after it to settle
        it, was lost, and a fight the group fought on took their hits only
        at the next session's BEGIN_LOG, or when the app closed. A wait
        still under the hold at END_LOG is not counted: every 0 a player
        survived lasted under the hold (#221), so it cannot be told from a
        blip, and the next BEGIN_LOG clears it. A fight still in combat is
        listed as it stood (issue #460, _close_open_fight)."""
        # A player who waited at 0 health long enough died (issue #221)
        if self._waiting and self.current_encounter:
            self._settle_zero_health(entry.timestamp)
        # The group fighting on stops with the log, as at BEGIN_LOG
        # (waiting_hits)
        self._settle_fought_on()
        self._close_open_fight(entry.timestamp)

    def _handle_begin_cast(self, entry: ESOLogEntry):
        """Handle BEGIN_CAST events."""
        if not self.current_encounter:
            self.current_encounter = CombatEncounter()

        # Only set combat start time if we're not already in combat and not finalized
        # This prevents BEGIN_CAST from overriding BEGIN_COMBAT timestamps or finalized encounters
        if not self.current_encounter.in_combat and not self.current_encounter.finalized:
            self.current_encounter.in_combat = True
            self.current_encounter.start_time = entry.timestamp

        # BEGIN_CAST format: durationMS, channeled, castTrackId, abilityId, <sourceUnitState>, <targetUnitState>
        # sourceUnitState: unitId, health/max, magicka/max, stamina/max, ultimate/max, werewolf/max, shield, x, y, heading
        # The states for the deaths the log writes no line for (issue #221),
        # laid out as an effect's: the cheap tests here, inlined as in
        # _handle_effect_changed, and the line's own time read only if
        # needed (the dispatcher calls this only with an encounter)
        states = entry.fields
        units = self._at_zero_units
        if (self._waiting
                or (len(states) > 5 and (states[5][:2] == "0/" or states[4] in units))
                or (len(states) > 15 and (states[15][:2] == "0/" or states[14] in units))):
            self._note_zero_states(entry, 4, None)
        if len(entry.fields) >= 7:
            ability_id = entry.fields[3]  # abilityId
            caster_unit_id = entry.fields[4]  # sourceUnitState.unitId

            # The opener (fight_opener): every cast names its cast id; a
            # player-side cast at a hostile, or a hostile's at a player-side
            # unit, is weighed
            self.opener.note_cast(entry.fields[2], ability_id)
            if self.opener.listening and len(entry.fields) > 15:
                self._feed_opener_cast(entry, ability_id, caster_unit_id)
            # A cast between the group and an enemy is a meeting too
            # (see _note_enemy_met); the parser stamps BEGIN_CAST with 0
            if len(entry.fields) > 15 and (self.current_encounter.finalized
                                           or not self.current_encounter.met_enemy
                                           or self.current_encounter.located is None):
                fields = entry.fields
                self._note_enemy_met(casts.line_time(entry.original_line), fight_opener.CAST, 0,
                                     ability_id, caster_unit_id, fields[5], fields[14], fields[15])

            # Remembered for the taunt the cast may land (see TAUNTED in
            # _handle_combat_event)
            caster = self.current_encounter.player_of(caster_unit_id)
            if caster is not None:
                self._remember_cast(entry.fields[2], ability_id)
                # Counted for the build window and the cpm (casts.py)
                cast_time = casts.line_time(entry.original_line)
                self.casts.note_cast(caster.unit_id, entry.fields[2], ability_id, cast_time,
                                     entry.fields[14] if len(entry.fields) > 14 else "",
                                     caster_unit_id, self._cast_target)
                # The cast's cost is in the state it carries (resources.py)
                self.resources.note_cast(caster.unit_id, cast_time, entry.fields[2], ability_id)
                if len(entry.fields) >= 9:
                    self.resources.observe(caster.unit_id, cast_time, entry.fields[6],
                                           entry.fields[7], entry.fields[8])
                # Werewolf form: the skills of the bar the log never writes,
                # and the morph (werewolf.py)
                if ability_id in werewolf.CAST_IDS:
                    self.werewolf.note_cast(self._scribing_player_key(caster_unit_id),
                                            ability_id, entry.timestamp)
            else:
                # A boss's cast, with its target and length (fight_events)
                enemy = self.current_encounter.enemies.get(caster_unit_id)
                if enemy is not None and enemy.is_boss:
                    self._note_boss_cast(entry, enemy)


            # A companion's skills, for the bar on its row, and its casts,
            # counted like a player's under its row key (companions.py)
            companion = self.current_encounter.companion_key(caster_unit_id)
            if companion is not None:
                self._note_companion_cast(companion, ability_id)
                self.casts.note_cast(companion, entry.fields[2], ability_id,
                                     casts.line_time(entry.original_line))

            if ability_id in self.ability_cache:
                ability_name = self.ability_cache[ability_id]
                self.current_encounter.add_ability_use(caster_unit_id, ability_name)

            # Parse resource information: health/max, magicka/max, stamina/max in fields 5, 6, 7
            if len(entry.fields) >= 8:
                self._parse_and_update_player_resources(caster_unit_id, entry.fields[5:8],
                                                        entry.original_line)
                # Also update enemy health if the caster is an enemy
                self._parse_and_update_enemy_health(caster_unit_id, entry.fields[5:8])


    def _note_mastery(self, source_unit_id: str, ability_id: str):
        """Note the Class Mastery a gained effect or a resource gain names on
        its source, when that is a player of the mastery's class, or a pet
        of one (eso_sets.mastery_of_effect; Cycle Unending is fired by the
        Necromancer's pets). Kept on the player and in their session for
        the rest of the session, a mastery not changing between fights, and
        filled into their earlier fights of the session
        (_backfill_mastery). Any other id returns at once: resource gains
        are among the commonest lines."""
        if str(ability_id) not in mastery_effect_table():
            return
        holder = self.current_encounter.player_of(source_unit_id)
        if holder is None:
            owner = self.current_encounter.pet_ownership.get(source_unit_id)
            holder = self.current_encounter.player_of(owner) if owner else None
        if holder is None:
            return
        holder_class = holder.get_class_name()
        mastery = mastery_of_effect(ability_id, None if holder_class == "Unknown" else holder_class)
        if mastery and mastery not in holder.masteries_seen:
            holder.masteries_seen.append(mastery)
            self._update_player_session(holder.unit_id, holder.name, holder.handle,
                                        masteries=holder.masteries_seen)
            self._backfill_mastery(holder, mastery)

    @staticmethod
    def _mastery_key(player: PlayerInfo):
        """Who a fight row's masteries belong to over the session: the
        handle+name key a named player's masteries are kept under
        (_update_player_session), else the player's own record, which an
        anonymous player keeps until the zone changes."""
        handle = (player.handle or "").strip('"')
        name = (player.name or "").strip('"')
        return f"{handle}+{name}" if handle and name else player

    def _index_mastery_rows(self, entry: FightHistoryEntry):
        """Keep each player's row of a fight just delivered under who they
        are (_mastery_key), for _backfill_mastery. A fight the game cut in
        two comes again with new rows, which replace its old ones."""
        enc = self.current_encounter
        for row in entry.players:
            player = None if row.get('companion') else enc.players.get(str(row.get('unit_id', '')))
            if player is None:
                continue
            rows = self._mastery_rows.setdefault(self._mastery_key(player), [])
            rows[:] = [(fight, old) for fight, old in rows if fight is not entry]
            rows.append((entry, row))

    def _backfill_mastery(self, holder: PlayerInfo, mastery: str):
        """Fill a mastery just found into the holder's rows of the earlier
        fights of this BEGIN_LOG session that show fewer than two, and
        announce each of those fights again (eso_sets: a proc mastery is
        known only once it fires, and a mastery does not change within a
        session). A row that already shows two keeps them: a third would
        be an id credited by mistake. The row gets a new list, as the
        frontends may be reading the old one."""
        changed = {}
        for entry, row in self._mastery_rows.get(self._mastery_key(holder), ()):
            shown = list(row.get('masteries') or [])
            if mastery in shown or len(shown) >= MAX_MASTERIES:
                continue
            row['masteries'] = shown + [mastery]
            changed[id(entry)] = entry
        for entry in changed.values():
            self._notify('on_fight_updated', entry)

    def _observe_resources(self, entry: ESOLogEntry):
        """A COMBAT_EVENT's source and target states for the players' pools
        (resources.py). Fields after the time and event type: [7] the
        source unit state's id, [9..11] its magicka, stamina and ultimate,
        [17] the target's id or "*" (the source itself), [19..21] its
        pools. A POWER_ENERGIZE's pool is the target's, given by the source
        when that is another player."""
        fields = entry.fields
        enc = self.current_encounter
        source = enc.player_of(fields[7])
        target = enc.player_of(fields[17]) if fields[17] != "*" else source
        energize = resources.energize_of(fields)
        # A channel tick that carries its skill's cost (Fatecarver)
        if source is not None and fields[6] in resources.CHANNEL_TICKS:
            self.resources.note_cast(source.unit_id, entry.timestamp, fields[5],
                                     resources.CHANNEL_TICKS[fields[6]], counted=False)
        # Players at 0 health long enough with no death line died (issue
        # #221): counted before this line's states are read, so one seen up
        # again now is revived
        if self._waiting:
            self._settle_zero_health(entry.timestamp)
        # A dead player whose state shows health again was revived
        # (pull_outcome's time dead); the stale health of a corpse's
        # regeneration tick is no revive (_note_zero_state). A combat
        # line also shows one up by their own revive back in the fight
        # (issue #223)
        dead = enc.time_dead
        if dead.watching():
            if (source is not None and dead.watches(source.unit_id)
                    and pull_outcome.has_health(fields[8])
                    and not self._corpse_state(fields[7], fields[8])
                    and not _corpse_pools(fields[9], fields[10])):
                dead.alive(source.unit_id, entry.timestamp, fighting=True)
            if (target is not None and target is not source and dead.watches(target.unit_id)
                    and len(fields) > 20 and pull_outcome.has_health(fields[18])
                    and not self._corpse_state(fields[17], fields[18])
                    and not _corpse_pools(fields[19], fields[20])):
                dead.alive(target.unit_id, entry.timestamp, fighting=True)
        # A player at 0 health, or one of those up again (_note_zero_state):
        # the cheap test on every state, the rest only for such a state. A
        # resurrection's line shows its target, the corpse, at 0: no wait
        units, at_zero = self._at_zero_units, self._at_zero
        if source is not None and (fields[8][:2] == "0/" or fields[7] in units
                                   or (at_zero and source in at_zero)):
            self._note_zero_state(fields, 7, entry, entry.timestamp, source)
        if (target is not None and target is not source and len(fields) > 18
                and (fields[18][:2] == "0/" or fields[17] in units
                     or (at_zero and target in at_zero))):
            self._note_zero_state(fields, 17, entry, entry.timestamp, target,
                                  may_wait=fields[0] not in REVIVE_RESULTS)
        # The same player twice is observed once, with the gain
        same = target is source
        if source is not None:
            self.resources.observe(
                source.unit_id, entry.timestamp, fields[9], fields[10], fields[11],
                energize + ("",) if energize is not None and same else None)
        if not same and target is not None and len(fields) > 21:
            giver = ""
            if energize is not None and source is not None and source is not target:
                giver = source.unit_id
            self.resources.observe(
                target.unit_id, entry.timestamp, fields[19], fields[20], fields[21],
                energize + (giver,) if energize is not None else None)

    def _note_boss_health(self, entry: ESOLogEntry):
        """A boss's health on a COMBAT_EVENT line: [17] the target's id
        ("*" when it is the source) and [18] its health, [7] the source's
        id and [8] its health (pull_outcome.BossHealth)."""
        enc = self.current_encounter
        fields = entry.fields
        enemy = enc.enemies.get(fields[17])
        if enemy is not None and enemy.is_boss:
            enc.boss_health.note(fields[17], fields[18])
            # Its marks and the stretches it lost no health (fight_events)
            self.events.note_boss_health(entry.timestamp, enemy.name, fields[17], fields[18])
        enemy = enc.enemies.get(fields[7])
        if enemy is not None and enemy.is_boss:
            enc.boss_health.note(fields[7], fields[8])
            self.events.note_boss_health(entry.timestamp, enemy.name, fields[7], fields[8])

    def _parse_and_update_enemy_health(self, unit_id: str, resource_fields: List[str]):
        """Parse health information and update the corresponding enemy's maximum health."""
        if not self.current_encounter:
            return

        # Check if this unit is an enemy
        enemy = self.current_encounter.enemies.get(unit_id)
        if not enemy:
            return

        # A companion's health pool, for its row: the unit's own max_health
        # starts at its monster id (see _handle_unit_added) and only grows
        companion = self.current_encounter.companion_key(unit_id)
        if companion is not None and resource_fields and "/" in resource_fields[0]:
            try:
                pool = int(resource_fields[0].split("/")[1])
            except (ValueError, IndexError):
                pool = 0
            record = self.current_encounter.companions.get(companion)
            if record is not None and pool > record.max_health:
                record.max_health = pool

        # Parse health field: "current/max" - we want the max (second number)
        try:
            if len(resource_fields) >= 1 and "/" in resource_fields[0]:
                current_health, max_health = resource_fields[0].split("/")
                max_health = int(max_health)
                if max_health > 0 and max_health > enemy.max_health:
                    enemy.max_health = max_health
                    enemy.current_health = int(current_health)
                    # Update highest health hostile if this enemy is hostile
                    if enemy.is_hostile:
                        self.current_encounter.update_highest_health_hostile(enemy)
        except (ValueError, IndexError):
            pass  # Skip invalid health data

    def _parse_and_update_player_resources(self, unit_id: str, resource_fields: List[str],
                                           line: str):
        """Parse resource information and update the corresponding player's
        maximum values. *line* is the BEGIN_CAST line the state is from: a
        reading made while an ultimate that swells the pools is up on the
        player is left out (pools.py), and the parser stamps a BEGIN_CAST
        with 0, so its time is read from the line, only when it is needed."""
        if not self.current_encounter:
            return

        # Find the player by unit ID
        player = self.current_encounter.player_of(unit_id)

        if not player:
            return

        if player.forms and pools.in_form(player.forms, casts.line_time(line)):
            return

        # Parse resource fields: [health_current/health_max, magicka_current/magicka_max, stamina_current/stamina_max]
        try:
            if len(resource_fields) >= 1 and "/" in resource_fields[0]:
                # Health format: "current/max" - we want the max (second number)
                current_health, max_health = resource_fields[0].split("/")
                max_health = int(max_health)
                player.update_resources(health=max_health)

            if len(resource_fields) >= 2 and "/" in resource_fields[1]:
                # Magicka format: "current/max" - we want the max (second number)
                current_magicka, max_magicka = resource_fields[1].split("/")
                max_magicka = int(max_magicka)
                # Only update if max is not 0 (0/0 means empty resource, not max=0)
                if max_magicka > 0:
                    player.update_resources(magicka=max_magicka)

            if len(resource_fields) >= 3 and "/" in resource_fields[2]:
                # Stamina format: "current/max" - we want the max (second number)
                current_stamina, max_stamina = resource_fields[2].split("/")
                max_stamina = int(max_stamina)
                # Only update if max is not 0 (0/0 means empty resource, not max=0)
                if max_stamina > 0:
                    player.update_resources(stamina=max_stamina)

        except (ValueError, IndexError):
            pass  # Skip invalid resource data

    def _handle_combat_event(self, entry: ESOLogEntry):
        """Handle COMBAT_EVENT events."""
        
        # Check if we need to rewind to a previous zone
        if not self.current_zone and self.zone_history:
            self._rewind_to_last_zone()
        
        if not self.current_encounter:
            self.current_encounter = CombatEncounter()
            self.current_encounter.start_time = entry.timestamp

        if not self.current_encounter.in_combat:
            self.current_encounter.in_combat = True
            self.current_encounter.start_time = entry.timestamp

        # The players' pools in the source and target states, and a gain the
        # row logs (resources.py)
        if len(entry.fields) > 17:
            self._observe_resources(entry)
        # The bosses' health in the source and target states, for the
        # pull's verdict (pull_outcome)
        if len(entry.fields) > 18:
            self._note_boss_health(entry)

        # A mastery that gives resources is logged only as the gain, the
        # source its holder (Conservation of Energy, Share the Spoils)
        if len(entry.fields) > 7 and entry.fields[0] == resources.ENERGIZE:
            self._note_mastery(entry.fields[7], entry.fields[6])

        # Track damage events for DPS calculation (only friendly damage)
        # COMBAT_EVENT format: timestamp,COMBAT_EVENT,event_type,damage_type,source_unit_id,damage_value,...
        if len(entry.fields) >= 4:
            combat_event_type = entry.fields[0]  # DAMAGE/CRITICAL_DAMAGE is at index 0

            # A damage-over-time tick tells the tracked effects that its
            # ability is a DoT, which a ``dots`` rule (Touch of Z'en) counts
            if (combat_event_type in ('DOT_TICK', 'DOT_TICK_CRITICAL')
                    and self.effect_tracker and len(entry.fields) > 6):
                self.effect_tracker.dot_tick(entry.fields[6])

            
            
            if combat_event_type in ENEMY_HIT_RESULTS and len(entry.fields) > 17:
                self._note_enemy_hit(entry)

            # The opener (fight_opener): any line between the group and a
            # hostile, whatever its result or value, since a shield absorb's
            # partner can carry 0
            if self.opener.listening and len(entry.fields) > 17:
                self._feed_opener_event(entry, combat_event_type)

            # Whether the group and an enemy met, looked for until they have
            # in a fight, and always between fights and before a zone's
            # first line, where the line asks when they last did (see
            # _note_enemy_met)
            if len(entry.fields) > 18 and (self.current_encounter.finalized
                                           or not self.current_encounter.met_enemy
                                           or self.current_encounter.located is None):
                fields = entry.fields
                self._note_enemy_met(entry.timestamp, combat_event_type,
                                     int(fields[3]) if fields[3].isdigit() else 0, fields[6],
                                     fields[7], fields[8], fields[17], fields[18])

            # Taunts: a TAUNTED result shares its cast tracking id with the
            # taunting skill's own cast and hits, which name the skill
            if (len(entry.fields) > 17
                    and self.current_encounter.player_of(entry.fields[7]) is not None):
                if combat_event_type == TAUNTED:
                    enc = self.current_encounter
                    taunter = enc.record_id(entry.fields[7])
                    enc.note_taunt(taunter, self._cast_abilities.get(entry.fields[5], ""))
                    if enc.located is None and not enc.finalized:
                        # Before a zone's first line the taunt is on no
                        # fight's row (issue #282), and its player is still
                        # a taunter for the session, as when that fight was
                        # built from this encounter: the rules that ask
                        # whether a tank ever taunts read it (build_issues).
                        # A taunt before a later fight's line marks no one,
                        # as before (issue #285)
                        self.build_issues.note_taunt(self._scribing_player_key(taunter))
                    self._note_taunt_event(entry)
                else:
                    self._remember_cast(entry.fields[5], entry.fields[6])

            # An explosion of Tideborn Taleria's Deluge (deluge)
            if len(entry.fields) > 25 and entry.fields[6] in DELUGE_EXPLOSIONS:
                self._note_deluge(entry, entry.fields[5], 17, combat_event_type)

            # A resurrection, and who gave it (fight_events)
            if combat_event_type in REVIVE_RESULTS and len(entry.fields) > 17:
                self._note_resurrect_event(entry)

            # Death recap: keep what each player receives (damage, heals,
            # shields, dodges) for the seconds before a death
            if combat_event_type in RECAP_RESULTS and len(entry.fields) > 17:
                recap_target = entry.fields[17] if entry.fields[17] != '*' else entry.fields[7]
                if self.current_encounter.player_of(recap_target) is not None:
                    self._note_hit_on_player(entry, combat_event_type, recap_target)

            # Track death events.
            # Player deaths arrive as DIED, or as KILLING_BLOW when the killer
            # is another player (friendly fire, PvP): the log then writes no
            # DIED for that death. DIED_XP is an enemy death that grants XP
            # (its dying unit is the monster, never a player). A player's fall
            # into lava or off the map is KILLED_BY_SUBZONE alone, the dying
            # unit in the target block (issue #184, see death_recap). The logs
            # hold none on an enemy, so an enemy's is not taken for its death:
            # a boss dropped through the floor is no kill of the group's.
            if combat_event_type in DEATH_RESULTS:
                # Dying unit is the target unit-state block (fields[17]);
                # a '*' target means self-inflicted: dying unit is the
                # source (fields[7]).
                if len(entry.fields) > 17 and entry.fields[-1] != '*':
                    dying_unit_id = str(entry.fields[17])
                elif len(entry.fields) > 7:
                    dying_unit_id = str(entry.fields[7])
                else:
                    dying_unit_id = ""
                dying_player = None
                if combat_event_type != 'DIED_XP' and self.current_encounter:
                    dying_player = self.current_encounter.player_of(dying_unit_id)
                if dying_player:
                    self._record_player_death(dying_player, dying_unit_id, entry.timestamp,
                                              entry.fields)

                # If it's a hostile enemy death, mark it as damaged by players
                elif (combat_event_type not in ('KILLING_BLOW', SUBZONE_DEATH)
                      and self.current_encounter
                      and dying_unit_id in self.current_encounter.enemies):
                    self._enemy_last_hit.pop(dying_unit_id, None)
                    enemy = self.current_encounter.enemies[dying_unit_id]
                    if enemy.died_at is None:
                        enemy.died_at = entry.timestamp
                    # A companion's death is shown on its row, and is not
                    # one of the fight's (player) deaths (companions.py)
                    companion = self.current_encounter.companion_key(dying_unit_id)
                    if companion is not None and self.current_encounter.in_combat:
                        self.current_encounter.companion_deaths[companion] += 1
                    # Its effects end with it: the game does not always
                    # write FADED for a corpse's (see effect_rules)
                    self.effect_tracker.forget_unit(dying_unit_id, entry.timestamp)
                    self.pen_crit_tracker.forget_unit(dying_unit_id, entry.timestamp)
                    self.set_buff_recorder.forget_unit(dying_unit_id, entry.timestamp)
                    # Only track deaths of hostile monsters, not friendly pets or NPCs
                    if enemy.is_hostile:
                        # Mark this enemy as damaged (even if we didn't track individual damage events)
                        if dying_unit_id not in self.current_encounter.enemy_damage:
                            self.current_encounter.enemy_damage[dying_unit_id] = 0
                            # Add enemy's max health to total when first damaged
                            if enemy.max_health > 0:
                                self.current_encounter.total_health_damaged += enemy.max_health
                        # Set a minimum damage amount to indicate it was killed
                        if self.current_encounter.enemy_damage[dying_unit_id] == 0:
                            self.current_encounter.enemy_damage[dying_unit_id] = 1
                        # Update the most damaged hostile monster
                        self.current_encounter.update_most_damaged_hostile(dying_unit_id)
            
            
            # Track damage events (see DAMAGE_RESULTS for what counts)
            elif combat_event_type in DAMAGE_RESULTS:
                try:
                    # COMBAT_EVENT format: timestamp,COMBAT_EVENT,actionResult,damageType,powerType,hitValue,overflow,castTrackId,abilityId,sourceUnitState,targetUnitState
                    # After parsing: fields[0]=actionResult, fields[1]=damageType, fields[3]=hitValue, fields[7]=sourceUnitId, fields[17]=targetUnitId
                    hit_value = int(entry.fields[3])  # hitValue is at index 3
                    source_unit_id = entry.fields[7] if len(entry.fields) > 7 else ""  # source unit ID
                    target_unit_id = entry.fields[17] if len(entry.fields) > 17 else ""  # target unit ID
                    
                    # Track damage dealt by players to hostile monsters
                    if hit_value > 0 and self.current_encounter:
                        if target_unit_id and target_unit_id in self.current_encounter.enemies:
                            enemy = self.current_encounter.enemies[target_unit_id]
                            if enemy.is_hostile:
                                # Check if source is a player or player's pet
                                if (self.current_encounter.player_of(source_unit_id) or
                                    source_unit_id in self.current_encounter.pet_ownership):
                                    # The cast index tells area from single
                                    # target for the kinds (damage_kinds),
                                    # by every hostile unit a cast struck: a
                                    # player's own too, which shows as well
                                    # as an enemy that the cast is area
                                    if combat_event_type in CAST_RESULTS:
                                        self.cast_index.note_hit(
                                            source_unit_id, entry.fields[5], entry.fields[6],
                                            target_unit_id)
                                    # The hit counts on an enemy of the
                                    # group; on a unit a player had owned it
                                    # is nobody's (CombatEncounter.group_enemy)
                                    if self.current_encounter.group_enemy(target_unit_id) is not None:
                                        self._count_enemy_hit(entry, combat_event_type, hit_value,
                                                              source_unit_id, target_unit_id, enemy)
                                    else:
                                        self._note_own_unit_hit(entry, combat_event_type,
                                                                hit_value, source_unit_id,
                                                                target_unit_id, enemy)
                except (ValueError, IndexError):
                    pass  # Skip invalid damage values

            # Track healing events for role heuristic (a plain heal is HEAL in
            # the log; this used to look for HEALED, which is never written)
            elif combat_event_type in HEAL_RESULTS:
                try:
                    hit_value = int(entry.fields[3])
                    source_unit_id = entry.fields[7] if len(entry.fields) > 7 else ""
                    target_unit_id = entry.fields[17] if len(entry.fields) > 17 else ""
                    if hit_value > 0 and self.current_encounter and source_unit_id and target_unit_id:
                        self.current_encounter.add_healing_to_player(
                            source_unit_id, target_unit_id, hit_value,
                            accrue_companions=self.companion_accrual)
                except (ValueError, IndexError):
                    pass

            # Parse health information from COMBAT_EVENT (similar to EFFECT_CHANGED)
            # COMBAT_EVENT format can include health info in various positions depending on event type
            if len(entry.fields) > 17:  # Check if we have enough fields for health info
                # Look for health info in the format "current_health/max_health"
                for i, field in enumerate(entry.fields):
                    if "/" in field and field.count("/") == 1:
                        try:
                            current_health, max_health = field.split("/")
                            current_health = int(current_health)
                            max_health = int(max_health)
                            
                            # If this looks like valid health data (reasonable values)
                            if 1000 <= max_health <= 100000000:  # Reasonable health range
                                # Try to find the target unit ID - it's usually a few fields before health
                                target_unit_id = None
                                for j in range(max(0, i-5), i):
                                    if entry.fields[j].isdigit() and len(entry.fields[j]) > 3:  # Unit IDs are usually longer
                                        target_unit_id = entry.fields[j]
                                        break
                                
                                # Update enemy health if this is a known enemy
                                if (target_unit_id and self.current_encounter and 
                                    target_unit_id in self.current_encounter.enemies):
                                    self.current_encounter.update_enemy_health(target_unit_id, current_health, max_health)
                                    
                        except (ValueError, IndexError):
                            pass  # Skip invalid health data

    def _note_hit_on_player(self, entry: ESOLogEntry, result: str, target_id: str):
        """A recap-result event on the player *target_id*: feed the cast
        index (the area rule), the player's tally of damage taken by kind,
        and the death recap recorder (damage_kinds, death_recap)."""
        enc = self.current_encounter
        fields = entry.fields
        source_id = fields[7]
        player_source = bool(enc.player_of(source_id)
                             or source_id in enc.pet_ownership)
        record = enc.record_id(target_id)
        tally = enc.taken_for(record)
        hit = int(fields[3]) if fields[3].isdigit() else 0
        overflow = int(fields[4]) if fields[4].isdigit() else 0
        if result in HEALTH_RESULTS:
            cast_id, ability_id = fields[5], fields[6]
            if result in CAST_RESULTS:
                self.cast_index.note_hit(source_id, cast_id, ability_id, target_id)
            area, rule, _targets = area_of(self.cast_index, source_id, cast_id,
                                           ability_id, player_source)
            if hit:
                enemy = enc.enemies.get(source_id)
                tally.note_damage(entry.timestamp, result, fields[1], hit, ability_id,
                                  source_id, area, rule, self.cast_index, cast_id,
                                  source_boss=bool(enemy is not None and enemy.is_boss))
            # The killing blow: the target's health after it is 0 and the
            # line carries the overkill
            health_at = 18 if fields[17] != '*' else 8
            if overflow and str(fields[health_at]).startswith('0/'):
                tally.note_overkill(overflow)
        else:
            # A heal is kept by healer for the damage taken window: a
            # player's heals under their record whatever unit id they are
            # on, a pet's under the pet with its owner for the name, and a
            # companion's marked so, its heals its own row's (healing_done)
            pet_owner = enc.pet_ownership.get(source_id, "")
            healer_id = source_id if pet_owner else enc.record_id(source_id)
            tally.note_other(result, hit, overflow, source_id=healer_id, ability_id=fields[6],
                             self_source=(healer_id == record), pet_owner=pet_owner,
                             companion=(enc.companion_key(source_id) or "") if pet_owner else "")
            if result == SHIELDED_RESULT and hit:
                self._note_shield(tally, record, target_id, fields[6], hit)
        self.death_recap_recorder.record(entry.timestamp, fields, target_id,
                                         player_source=player_source)
        self._note_hit_ability(fields[6], entry.timestamp)
        # A big hit, its shield's absorb counted in (fight_events); the
        # names are asked for only for a hit kept
        if result in fight_events.DAMAGE_RESULTS or result == fight_events.SHIELDED:
            self.events.note_on_player(
                entry.timestamp, result, fields, record,
                lambda: (self._resolve_recap_unit(target_id),
                         self._resolve_recap_unit(source_id), self._event_key(source_id)))

    def _ability_shown(self, ability_id: str) -> tuple[str, str]:
        """(name, icon stem) of an ability as a fight's entry gives it."""
        return (self.ability_cache.get(ability_id)
                or self.log_parser.get_ability_name(ability_id)
                or f"Ability {ability_id}", self.ability_icons.get(str(ability_id), ''))

    def _note_hit_ability(self, ability_id: str, at_ms: int) -> None:
        """An ability hit or healed a player at *at_ms*: kept for the next
        fight's hit_abilities, and added to the last fight's when the hit
        is in its tail (fight_locator.TAIL_MS), which the Fight replay
        window reads back too, and the fight's entry was built before it.
        That was 30 of the 13,419 abilities in 390 fights of 14 splits. The
        dict is replaced, not changed, as the window reads it unlocked."""
        self._hit_abilities[ability_id] = at_ms
        last = self._last_fight_entry
        locator = last.locator if last is not None else None
        if (locator is not None and ability_id not in last.hit_abilities
                and at_ms <= locator.end_ms + fight_locator.TAIL_MS):
            last.hit_abilities = {**last.hit_abilities,
                                  ability_id: self._ability_shown(ability_id)}

    def _note_shield(self, tally: TakenTally, record: str, target_id: str, ability_id: str,
                     hit: int) -> None:
        """A shield absorbed *hit* of a hit on the player *target_id*: credit
        it to whoever put the shield's effect on them (healing_sources),
        keyed as a heal is: a player's under their record, a pet's under
        the pet with its owner, a companion's marked so. A pet's owner is
        the one it had as it cast, kept with the caster: the pet may be
        gone by now, its shield still up."""
        enc = self.current_encounter
        caster, pet_owner, companion = self.effect_casters.caster_of(target_id, ability_id)
        if not caster:
            tally.note_shield(hit, healing_sources.UNKNOWN_CASTER, ability_id)
            return
        if not pet_owner:
            # A pet whose owner the log gave only after the effect's line
            pet_owner = enc.pet_ownership.get(caster, "")
            companion = (enc.companion_key(caster) or "") if pet_owner else ""
        shielder = caster if pet_owner else enc.record_id(caster)
        tally.note_shield(hit, shielder, ability_id, self_source=(shielder == record),
                          pet_owner=pet_owner, companion=companion)

    def _in_own_group(self, unit_id: str) -> bool:
        """Whether *unit_id* is the logging player or a player the log
        marks as grouped with them."""
        enc = self.current_encounter
        player = enc.player_of(unit_id) if enc is not None else None
        return player is not None and bool(player.grouped or player.is_local)

    def _note_zero_state(self, fields: List[str], at: int, entry: ESOLogEntry,
                         now_ms: Optional[int], player: Optional[PlayerInfo] = None,
                         may_wait: bool = True, as_zero: bool = False) -> None:
        """The unit state at fields[*at*] (unitId, health, magicka, stamina,
        ...) when it reads 0, or is the state of a player followed at 0
        (_at_zero_units), on any line that carries one, for the deaths the
        log writes no line for (issue #221). *now_ms* None: the line's own
        time (BEGIN_CAST, which the parser stamps 0); *player*: the unit's
        record when the caller has it; *may_wait* False: a resurrection's or
        a release's line, which shows the corpse at 0 and starts no wait;
        *as_zero*: read the state as 0 (a corpse's regeneration tick).

        Design: 7.6% of the deaths in fights in the maintainer's 391 split
        logs (1,366 of 17,976) have no DIED, KILLING_BLOW or
        KILLED_BY_SUBZONE. The player's state reads 0 and stays there until
        a resurrection or a release (see death_recap). So each group player
        whose state reads 0 is followed from that line (a ZeroRun) until a
        state shows them up again, on whatever line carries the state: the
        first 0 is on an effect's or a cast's line in nearly a third of
        those deaths (players out of the logging player's combat range or
        in another area: Cloudrest's portal, Sunspire's), and a combat event
        shows some only on the resurrection's own line. A run that begins
        while a fight runs is WAITING: a death line names the death
        (_record_player_death counts it as before, the run LINED), a state
        with health within pull_outcome.ZERO_HEALTH_HOLD_MS was no death
        (every 0 a player survived in those logs lasted under 1 s), and a
        run that lasts that long is a death at the first 0 (COUNTED,
        _settle_zero_health). A run that begins between fights is a corpse
        from before the pull (OFF) and never counts. Nor does the run of a
        player the fight holds dead who is back on a new unit id, which
        begins at their return (_zero_unit_back). A death line opens a
        LINED run of its own if no run is open, so a corpse is followed
        until it is up again whatever line shows that, not only until a
        combat event does. The run's end is also the end of the player's
        time dead (pull_outcome.TimeDead.alive, issue #223): a combat event
        alone, the rule before, showed half of all revives 10 s or more
        late, since an own revive or a resurrection shows first on an effect's,
        a cast's or a regeneration tick's line. In a LINED or COUNTED run a state
        with health in the death's first REVIVE_MIN_MS is the dying lines'
        own, as for time dead. Only the logging player and those grouped
        with them are followed (player_of names any player unit, strangers
        overland included), and not in a form with no stamina pool: the
        Infinite Archive's tome-hold polymorph is knocked to 0 and restored
        when its minigame ends, with no death. A log session that begins in
        the middle of a fight has no BEGIN_COMBAT for it, so nothing tells
        its deaths from corpses before the pull: those with no death line
        are not counted (death lines are).

        A state with no health pool, or the 1/1 placeholder the log writes
        for a unit it has no state for, says nothing. Nor does a corpse's
        state: health above 0 with magicka and stamina both at 0 (the dead
        player's own healing ticks, _corpse_pools), or the stale health a
        corpse's regeneration tick wrote, equal to its own regeneration and
        repeated by later lines for seconds until a resurrection writes 0
        again (_handle_health_regen keeps it in _corpse_health)."""
        unit_id = fields[at]
        current, _, maximum = fields[at + 1].partition("/")
        if maximum in ("", "0", "1"):
            return
        if as_zero:
            current = "0"
        key = self._at_zero_units.get(unit_id)
        if key is None and player is not None and player in self._at_zero:
            # The player followed at 0, on a unit id not yet seen: back on a
            # new unit id with no UNIT_REMOVED for the old one
            key = player
            self._at_zero_units[unit_id] = key
        if current != "0":
            if (key is None or self._corpse_health.get(unit_id) == current
                    or (len(fields) > at + 3 and _corpse_pools(fields[at + 2], fields[at + 3]))):
                return
            if player is None and (self.current_encounter is None
                                   or self.current_encounter.player_of(unit_id) is not key):
                # The unit id is no longer the player's (handed to another
                # unit): it says nothing of them
                del self._at_zero_units[unit_id]
                self._corpse_health.pop(unit_id, None)
                return
            run = self._at_zero[key]
            if now_ms is None:
                now_ms = casts.line_time(entry.original_line)
            since = now_ms - run[ZERO_T0]
            state = run[ZERO_STATE]
            if state == ZERO_WAIT:
                if since >= pull_outcome.ZERO_HEALTH_HOLD_MS:
                    self._count_zero_death(key, run)
            elif state != ZERO_OFF and since < pull_outcome.REVIVE_MIN_MS:
                return
            # Up again: the run ends (a wait shorter than the hold was no
            # death), and so does the player's time dead, whatever line
            # shows it; one up by their own revive stays dead for the verdict
            # (issue #223, pull_outcome.TimeDead.out)
            self._end_zero_run(key, run)
            enc = self.current_encounter
            if enc is not None and enc.time_dead.watching():
                enc.time_dead.alive(key.unit_id, now_ms, own_revive=run[ZERO_OWN_REVIVE])
            return
        if key is not None:
            return
        enc = self.current_encounter
        if enc is None:
            return
        if player is None:
            player = enc.player_of(unit_id)
            if player is None:
                return
        if not (player.grouped or player.is_local):
            return
        if len(fields) > at + 3 and fields[at + 3].partition("/")[2] in ("", "0"):
            return  # no stamina pool: the tome-hold polymorph
        # Runs are keyed by the record itself, which a player's return on a
        # new unit id (CombatEncounter._rekey_player) keeps
        key = player
        if key in self._at_zero:
            # The same player on another unit id: followed on this one too
            self._at_zero_units[unit_id] = key
            return
        if now_ms is None:
            now_ms = casts.line_time(entry.original_line)
        run = [now_ms, unit_id, player, None, ZERO_OFF, False, False]
        if may_wait and (self._fighting or self._ended_fight_takes(now_ms)):
            health = fields[at + 1]
            line = entry.fields
            if (entry.event_type == "COMBAT_EVENT" and line[0] in KILLING_HIT_RESULTS
                    and len(line) > 18 and line[17] == unit_id):
                run[ZERO_FIELDS], run[ZERO_HIT] = list(line), True
            else:
                run[ZERO_FIELDS] = self._killing_fields(unit_id, now_ms, health)
            run[ZERO_STATE] = ZERO_WAIT
            self._waiting[key] = run
        self._at_zero[key] = run
        self._at_zero_units[unit_id] = key

    def _ended_fight_takes(self, now_ms: int) -> bool:
        """Whether a death at *now_ms*, after the last fight's END_COMBAT,
        is still that fight's, as a death line then would be: inside
        LATE_DEATH_GRACE_MS of its END_COMBAT, or while the group fights on
        after it (waiting_hits), should the fight carry on (issue #221)."""
        enc = self.current_encounter
        if enc is None or not enc.finalized or enc.combat_ended_at is None:
            return False
        if self._last_fight_entry is None:
            return (self._held_fight is not None
                    and 0 <= now_ms - enc.combat_ended_at <= LATE_DEATH_GRACE_MS)
        return (0 <= now_ms - enc.combat_ended_at <= LATE_DEATH_GRACE_MS
                or self.waiting_hits.fighting_on)

    def _zero_unit_left(self, unit_id: str, now_ms: int) -> None:
        """UNIT_REMOVED for a unit a player at 0 health was followed on: a
        wait that lasted the hold was a death, and the run ends; a player
        who comes back is followed afresh (issue #221), as a corpse if the
        fight still holds them dead (_zero_unit_back)."""
        key = self._at_zero_units.get(unit_id)
        run = self._at_zero.get(key) if key is not None else None
        if run is None:
            self._at_zero_units.pop(unit_id, None)
            return
        if (run[ZERO_STATE] == ZERO_WAIT
                and now_ms - run[ZERO_T0] >= pull_outcome.ZERO_HEALTH_HOLD_MS):
            self._count_zero_death(key, run)
        self._end_zero_run(key, run)

    def _zero_unit_back(self, player: PlayerInfo, unit_id: str, now_ms: int) -> None:
        """UNIT_ADDED for a player back on a new unit id: one the fight
        holds dead (pull_outcome.TimeDead.dead: in it, carried into it, or
        as it ended) is followed on the new unit from here, as the corpse
        they left as (issue #267).

        Design: their old unit's removal ended the run (_zero_unit_left).
        With no run, only a combat line could show them up again, and the
        first line with the new unit at 0 began a wait: a second death for
        the one fall, which in a pull's later part also dropped the time
        dead carried from the earlier one. The run opened here is a corpse
        from before the pull's (OFF): it counts no death, a line of any
        kind with health ends it and their time dead with it
        (_note_zero_state), and a 0 after that waits as for anyone, so a
        player who got up and fell again has both deaths. A rule that read
        every 0 of a player held dead as their corpse lost that second
        death when only an effect's or a cast's line had shown them up
        between the two. Only the logging player and their group are
        followed, as in _note_zero_state, by the return's own grouped flag.
        Over 401 split logs five players came back on a new unit id while
        the time dead held them, none of them a group member held dead (two
        out by their own revive, two strangers, one who came back no longer
        grouped), so the rule follows no one there: replayed with and
        without it, the 9,348 fights are the same field for field."""
        enc = self.current_encounter
        if (player in self._at_zero or not (player.grouped or player.is_local)
                or not enc.time_dead.dead(player.unit_id)):
            return
        self._at_zero[player] = [now_ms, unit_id, player, None, ZERO_OFF, False, False]
        self._at_zero_units[unit_id] = player

    def _note_zero_states(self, entry: ESOLogEntry, at: int, now_ms: Optional[int]) -> None:
        """The source state at fields[*at*] and the target's ten fields on
        (or '*', the source itself) of an EFFECT_CHANGED or a BEGIN_CAST,
        for the deaths the log writes no line for (issue #221,
        _note_zero_state): the cheap test on each, the rest only for a
        state at 0 or a player followed at 0. *now_ms* None: the line's
        own time, read only if a wait is to be settled or a state noted."""
        fields = entry.fields
        if len(fields) <= at + 1:
            return
        if self._waiting:
            if now_ms is None:
                now_ms = casts.line_time(entry.original_line)
            self._settle_zero_health(now_ms)
        units = self._at_zero_units
        # The player's own revive: their return will be one (issue #223),
        # marked before the line's state is read, as the revive's own
        # effect can carry the health it comes back with. Its start alone
        # (a cast, an effect gained), not its fade: a fade is also written
        # as the effects of one who dies again come off
        if (fields[3] in OWN_REVIVE_ABILITY_IDS and fields[0] != "FADED"
                and fields[at] in units):
            run = self._at_zero.get(units[fields[at]])
            if run is not None:
                run[ZERO_OWN_REVIVE] = True
        # A resurrection's or an own revive's effect or cast shows the corpse
        # at 0: no wait starts there
        may_wait = fields[3] not in REVIVE_ABILITY_IDS
        if fields[at + 1][:2] == "0/" or fields[at] in units:
            self._note_zero_state(fields, at, entry, now_ms, may_wait=may_wait)
        target = at + 10
        if (len(fields) > target + 1 and fields[target] != "*"
                and (fields[target + 1][:2] == "0/" or fields[target] in units)):
            self._note_zero_state(fields, target, entry, now_ms, may_wait=may_wait)

    def _clear_zero_runs(self) -> None:
        """A new zone or log session: unit ids and times start over, so no
        player is followed at 0 health (issue #221)."""
        self._at_zero.clear()
        self._at_zero_units.clear()
        self._waiting.clear()
        self._corpse_health.clear()
        self._fighting = False

    def _end_zero_run(self, key: PlayerInfo, run: list) -> None:
        """A player followed at 0 health is up again, or left
        (_note_zero_state): the run ends on every unit id it was seen on."""
        self._at_zero.pop(key, None)
        self._waiting.pop(key, None)
        for unit_id in [u for u, player in self._at_zero_units.items() if player is key]:
            del self._at_zero_units[unit_id]
            self._corpse_health.pop(unit_id, None)

    def _corpse_state(self, unit_id: str, health: str) -> bool:
        """Whether *health* is the stale value a corpse's regeneration tick
        wrote for unit *unit_id* (see _note_zero_state)."""
        stale = self._corpse_health.get(unit_id)
        return stale is not None and health.partition("/")[0] == stale

    def _handle_health_regen(self, entry: ESOLogEntry):
        """A unit's regeneration tick (effectiveRegen, then the unit's
        state): its state for the deaths the log writes no line for (issue
        #221, _note_zero_state). A tick whose current health equals its own
        regeneration was written on a corpse, health 0 before it: that
        value is stale until the player is up again, and the tick reads as
        a 0."""
        fields = entry.fields
        if len(fields) < 3 or self.current_encounter is None:
            return
        if self._waiting:
            self._settle_zero_health(entry.timestamp)
        regen, unit_id, health = fields[0], fields[1], fields[2]
        if regen not in ("", "0") and health.startswith(regen + "/"):
            player = self.current_encounter.player_of(unit_id)
            if player is not None:
                self._note_zero_state(fields, 1, entry, entry.timestamp, player, as_zero=True)
                # The stale value only for a unit now followed at 0 (not a
                # stranger, a placeholder or the polymorph form), so the
                # follow's end clears it
                if unit_id in self._at_zero_units:
                    self._corpse_health[unit_id] = regen
            return
        if health[:2] == "0/" or unit_id in self._at_zero_units:
            self._note_zero_state(fields, 1, entry, entry.timestamp)

    def _killing_fields(self, unit_id: str, now_ms: int, health: str) -> List[str]:
        """The fields that name the death of the player on unit *unit_id*,
        whose state (*health*) first read 0 at *now_ms* on a line that is
        no hit on them, and whom no death line names (issue #221): the last
        hit on them within death_recap.KILLER_WINDOW_MS, else fields that
        name no killer but keep the player's maximum health (the recap then
        reads NO_HIT_DEATH). The killing blow can yet come just after
        (_count_zero_death)."""
        last = self.death_recap_recorder.last_hit_fields(unit_id, now_ms)
        if last is not None:
            return last
        empty = [""] * 19
        empty[7], empty[17], empty[18] = "0", unit_id, health
        return empty

    def _settle_zero_health(self, now_ms: int, closing: bool = False) -> None:
        """Count as deaths the players waiting at 0 health
        (_note_zero_state) for pull_outcome.ZERO_HEALTH_HOLD_MS by *now_ms*,
        each at their first 0. *closing*: a new fight begins, and every wait
        left began in, or just after, the fight that ended; each is counted
        there now, rather than moved into the new fight (the five such
        waits in the maintainer's logs were all deaths)."""
        hold = pull_outcome.ZERO_HEALTH_HOLD_MS
        for key, run in list(self._waiting.items()):
            if closing or now_ms - run[ZERO_T0] >= hold:
                self._count_zero_death(key, run)

    def _death_line_on_run(self, player: PlayerInfo, unit_id: str, died_ms: int) -> bool:
        """A death line for *player* (unit *unit_id*) at *died_ms*: whether
        it is a death to count. Not when it is the late line of a death
        already read from 0 health (pull_outcome.ZERO_LINE_SAME_MS, the
        player not seen up since); else the run that follows them at 0 is
        named by it, or one is opened for them (issue #221). The run's
        REVIVE_MIN_MS then counts from the line, as time dead's does."""
        run = self._at_zero.get(player)
        if run is None:
            # Only the logging player and their group are followed: a
            # stranger's death line counts as it did, with no run
            if player.grouped or player.is_local:
                self._at_zero[player] = [died_ms, unit_id, player, None, ZERO_LINED, False,
                                         False]
                self._at_zero_units[unit_id] = player
            return True
        if (run[ZERO_STATE] == ZERO_COUNTED
                and died_ms - run[ZERO_T0] <= pull_outcome.ZERO_LINE_SAME_MS):
            run[ZERO_T0] = max(run[ZERO_T0], died_ms)
            return False
        if run[ZERO_STATE] == ZERO_WAIT:
            run[ZERO_T0] = max(run[ZERO_T0], died_ms)
        else:
            # A corpse from before the pull, or a death line after the window:
            # this death starts here, and an own revive from the death
            # before it, after which no line showed the player up, is not
            # this one's
            run[ZERO_T0] = died_ms
            run[ZERO_OWN_REVIVE] = False
        run[ZERO_STATE] = ZERO_LINED
        self._waiting.pop(player, None)
        return True

    def _count_zero_death(self, key: PlayerInfo, run: list) -> None:
        """A player waited at 0 health for the hold with no death line: a
        death at the first 0 (issue #221). One whose fight ended meanwhile,
        or whose first 0 came after its END_COMBAT (_ended_fight_takes),
        joins it as a death line at that moment would: inside the
        late-death grace (LATE_DEATH_GRACE_MS, no shorter than the hold, so
        a wait from before END_COMBAT always ends inside it), or as a death
        between the lines while the group fights on."""
        run[ZERO_STATE] = ZERO_COUNTED
        self._waiting.pop(key, None)
        zero_ms = run[ZERO_T0]
        fields = run[ZERO_FIELDS]
        if not run[ZERO_HIT]:
            # The 0 first showed on an effect's or a cast's line: the hit
            # that left the player at 0, logged just after, names the death
            blow = self.death_recap_recorder.blow_fields(run[ZERO_UNIT], zero_ms)
            if blow is not None:
                fields = blow
        enc = self.current_encounter
        route_ms = zero_ms
        if enc.finalized and enc.combat_ended_at is not None:
            route_ms = max(zero_ms, enc.combat_ended_at)
        self._record_player_death(run[ZERO_PLAYER], run[ZERO_UNIT], zero_ms, fields,
                                  route_ms=route_ms, cause=HEALTH_CAUSE)

    def _record_player_death(self, player: PlayerInfo, dying_unit_id: str, died_ms: int,
                             fields: List[str], route_ms: Optional[int] = None,
                             cause: str = ""):
        """Count a player's death at *died_ms* and capture its recap (see
        death_recap.py); *fields* are the line that names it. A death the
        log wrote no line for (issue #221, _settle_zero_health) is counted
        later than it came: *cause* HEALTH_CAUSE, *fields* the hit that put
        the player at 0, and *route_ms* the moment that decides which fight
        it joins (inside the late-death grace when END_COMBAT came between)."""
        if cause != HEALTH_CAUSE and not self._death_line_on_run(player, dying_unit_id, died_ms):
            return
        # The effects on them run on until a FADED ends them, any caster's
        # (EffectTracker.player_died)
        self.effect_tracker.player_died(dying_unit_id)
        self.pen_crit_tracker.player_died(dying_unit_id)
        route_ms = died_ms if route_ms is None else route_ms
        # First the combat that met no enemy, should it have just ended:
        # the death makes it a fight (see _note_enemy_met)
        self._publish_held_fight(route_ms)
        self.zone_deaths += 1
        self.fight_deaths += 1

        late_entry = self._late_death_fight_entry(route_ms)
        # Later, while the group may still fight on: the fight's should
        # combat begin again and carry it on (waiting_hits), which keeps its
        # time dead; else the next fight's line drops it, as before
        between = (late_entry is None and self.current_encounter.finalized
                   and self._last_fight_entry is not None and self.waiting_hits.fighting_on)
        fight_start = (self._last_fight_start if late_entry is not None or between
                       else self.current_encounter.start_time)
        recap = self.death_recap_recorder.note_death(dying_unit_id, died_ms, fields, cause=cause)
        recap['unit_id'] = player.unit_id
        recap['name'] = player.get_display_name()
        recap['anon_letter'] = player.kept_letter()
        recap['time_ms'] = max(0, died_ms - fight_start)
        # The player's own casts, read again as the fight's entry is built
        # (_refresh_recap_casts)
        times = self._recap_cast_times(player, died_ms, recap['window_ms'])
        recap['casts'] = self._recap_casts(player, died_ms, times)
        self._recap_deaths.append((recap, player, died_ms, times))
        # In time order: a death read from 0 health is counted after deaths
        # that came while it waited
        _insert_by_time(self.fight_death_recaps, recap)

        if late_entry is not None:
            # The fight is listed, and nothing reads this death again with
            # its rows: an anonymous member has the name their row has
            # there, whatever a second member seen since would make it
            # (anon_names)
            if player.is_anonymous():
                recap['name'] = next(
                    (row['name'] for row in late_entry.players or ()
                     if row.get('unit_id') == player.unit_id), recap['name'])
            late_entry.deaths += 1
            recaps = list(late_entry.death_recaps)
            _insert_by_time(recaps, recap)
            late_entry.death_recaps = recaps
            # Dead as the fight ended, which can turn its verdict; and still
            # dead should the fight carry on (pull_outcome)
            # (not of one the pull does not count, _players_there)
            if player.was_there:
                pull_outcome.note_late_death(late_entry.pull, player.unit_id, bool(player.is_local))
            dead = self.current_encounter.time_dead
            ended = self.current_encounter.combat_ended_at
            if ended is not None and died_ms < ended:
                # A death read from 0 health before END_COMBAT, counted after
                # it (issue #221): dead from the first 0 to the fight's end
                span = ended - died_ms
                dead.ms[player.unit_id] = dead.ms.get(player.unit_id, 0) + span
                totals = dict(late_entry.time_dead or {})
                totals[player.unit_id] = totals.get(player.unit_id, 0) + span
                late_entry.time_dead = totals
            dead.late_death(player.unit_id, died_ms)
            self._notify('on_fight_updated', late_entry)
        elif between or not self.current_encounter.finalized:
            self.current_encounter.time_dead.died(player.unit_id, died_ms)

    def _late_death_fight_entry(self, timestamp_ms: int) -> Optional[FightHistoryEntry]:
        """The fight entry just emitted, when a death at *timestamp_ms* still
        belongs to it (see LATE_DEATH_GRACE_MS); else None."""
        enc = self.current_encounter
        if (self._last_fight_entry is None or enc is None or not enc.finalized
                or enc.combat_ended_at is None):
            return None
        if 0 <= timestamp_ms - enc.combat_ended_at <= LATE_DEATH_GRACE_MS:
            return self._last_fight_entry
        return None

    def _note_deluge(self, entry: ESOLogEntry, cast: str, at: int, result: str = "") -> None:
        """Keep a line of Taleria's Deluge for the fight's end (deluge): the
        end of a mark, or with *result* its beginning or a line of an
        explosion. The player's state starts at field *at*. One that comes
        just after END_COMBAT is still the fight's, as a death is
        (_late_death_fight_entry), and the listed fight's rows are read
        again."""
        enc = self.current_encounter
        player = enc.player_of(entry.fields[at]) if enc is not None else None
        if player is None:
            return
        try:
            x, y = float(entry.fields[at + 7]), float(entry.fields[at + 8])
        except ValueError:
            return
        if enc.deluge is None:
            enc.deluge = deluge.Deluge()
        enc.deluge.line(entry.timestamp, cast, player.unit_id, x, y, result)
        late = self._late_death_fight_entry(entry.timestamp)
        if late is not None and self._put_play_issues(late.players, enc.deluge, self._last_fight_start):
            self._notify('on_fight_updated', late)

    @staticmethod
    def _put_play_issues(rows: List[dict], of: Optional[deluge.Deluge], start_ms: int) -> bool:
        """Put who exploded with Taleria's Deluge among the others (deluge)
        on their *rows*; whether that changed any. After the fight's end
        this can add the key to a row the frontends have: none of them goes
        through a row's keys, and with an empty list on every row the replay
        check would count every fight as changed."""
        found = deluge.findings(of, start_ms) if of is not None else {}
        changed = False
        for row in rows:
            issues = [found[row['unit_id']]] if row['unit_id'] in found else []
            if issues != row.get('play_issues', []):
                row['play_issues'] = issues
                changed = True
        return changed

    def _handle_effect_changed(self, entry: ESOLogEntry):
        """A buff or debuff coming, going or refreshing: the tracked effects
        (every row of the timeline strip), and enemy health.

        Design: an EFFECT_CHANGED line is ``changeType, stackCount,
        castTrackId, abilityId, <sourceUnitState>, <targetUnitState>``. A
        unit state is ten fields (unitId, health, magicka, stamina,
        ultimate, werewolf, shield, x, y, heading), so the source's id is
        fields[4] and the target's fields[14]; the target state is a single
        "*" when the effect is on the source itself. Reading the target from
        the wrong offset (fields[10], the source's shield, nearly always
        "0") made every group buff look as if it were only ever on its
        caster, so the one reader, extract_effect_fields, serves every
        consumer here. Enemy health is read from the target state when the
        target is explicit and from the source state when it is "*"; the
        source state's health is never the target's.
        """
        # EFFECT_CHANGED format: changeType, stackCount, castTrackId, abilityId, <sourceUnitState>, <targetUnitState>, playerInitiatedRemoveCastTrackId:optional
        # Where <targetUnitState> is replaced with * if the target unit is the same as the source unit (self-cast)
        # Note: entry.fields starts after line_number and event_type, so indices are shifted
        if len(entry.fields) >= 4:
            effect_type = entry.fields[0]  # changeType (GAINED/FADED/UPDATED)
            stack_count = entry.fields[1]  # stackCount
            cast_track_id = entry.fields[2]  # castTrackId
            ability_id = entry.fields[3]  # abilityId
            
            # Source and target unit ids. A unit state is ten fields wide
            # (unitId, health, magicka, stamina, ultimate, werewolf, shield,
            # x, y, heading), so an explicit target id is fields[14], and "*"
            # there means the target is the source (see extract_effect_fields)
            extracted = extract_effect_fields(entry.fields)
            source_unit_id = extracted[2] if extracted else "0"
            target_unit_id = extracted[3] if extracted else source_unit_id
            self_target = target_unit_id == source_unit_id

            # The source's and the target's states for the deaths the log
            # writes no line for (issue #221): health is [5] and [15]; the
            # cheap tests here, the rest only when they say so. Inlined here
            # and in _handle_begin_cast rather than in one helper: a method
            # call on every effect line cost about 2% of replay time
            states = entry.fields
            units = self._at_zero_units
            if self.current_encounter is not None and (
                    self._waiting
                    or (len(states) > 5 and (states[5][:2] == "0/" or states[4] in units))
                    or (len(states) > 15 and (states[15][:2] == "0/" or states[14] in units))):
                self._note_zero_states(entry, 4, entry.timestamp)

            # The source's pools (resources.py): [6..8] of its unit state
            if extracted is not None and len(entry.fields) > 8 and self.current_encounter:
                source_player = self.current_encounter.player_of(source_unit_id)
                if source_player is not None:
                    self.resources.observe(source_player.unit_id, entry.timestamp,
                                           entry.fields[6], entry.fields[7], entry.fields[8])


            # What the target is, read once for the three that ask
            target_kind = self._unit_kind(target_unit_id) if extracted is not None else None
            # The tracked effects, every row of the timeline strip: any id,
            # judged by the target's kind
            if self.effect_tracker and extracted is not None:
                self.effect_tracker.record(
                    effect_type, ability_id, target_unit_id, stack_count,
                    entry.timestamp, target_kind,
                    source_id=source_unit_id, cast_id=cast_track_id)
            # The penetration and crit effects, for the build window's
            # sections (pen_crit); a trial dummy's own debuffs mark a parse
            if extracted is not None:
                self.pen_crit_tracker.record(
                    effect_type, ability_id, target_unit_id, stack_count,
                    entry.timestamp, target_kind,
                    source_id=source_unit_id, cast_id=cast_track_id)
                if ability_id in pen_crit.DUMMY_IDS:
                    self._dummy_seen = True
            # Who put the effect on a player: a damage shield's absorb
            # names the shield and not its caster (healing_sources). A
            # pet's owner is kept with it, for a shield that outlasts the pet
            if effect_type != "FADED" and (target_kind == "group" or target_kind == "self"):
                enc = self.current_encounter
                pet_owner = enc.pet_ownership.get(source_unit_id)
                if pet_owner is None:
                    self.effect_casters.note(target_unit_id, ability_id, source_unit_id)
                else:
                    self.effect_casters.note(
                        target_unit_id, ability_id, source_unit_id, pet_owner,
                        enc.companion_key(source_unit_id) or "")

            # Werewolf form begins and ends with these effects on the player
            # (werewolf.py)
            if (ability_id in werewolf.EFFECT_IDS and extracted is not None
                    and self._unit_kind(target_unit_id) in ("self", "group")):
                self.werewolf.note_effect(self._scribing_player_key(target_unit_id),
                                          effect_type, ability_id, entry.timestamp)

            # Bone Goliath and Blood Scion raise the pools of the player they
            # are on while they last: their casts' readings are left out
            # (pools.py)
            if (ability_id in pools.FORM_EFFECTS and extracted is not None
                    and self.current_encounter):
                swollen = self.current_encounter.player_of(target_unit_id)
                if swollen is not None:
                    pools.note_effect(swollen.forms, effect_type, ability_id, entry.timestamp)

            # A skill the log writes no BEGIN_CAST for (Fatecarver): its
            # channel effect on the caster is the cast (casts.py)
            if (effect_type == "GAINED" and ability_id in casts.CHANNEL_EFFECTS
                    and extracted is not None and self.current_encounter):
                caster = self.current_encounter.player_of(source_unit_id)
                if caster is not None:
                    self.casts.note_cast(caster.unit_id, cast_track_id,
                                         casts.CHANNEL_EFFECTS[ability_id], entry.timestamp)
                    self.resources.note_cast(caster.unit_id, entry.timestamp, cast_track_id,
                                             casts.CHANNEL_EFFECTS[ability_id])

            # A proc set's effect, sourced by its wearer: the build-issue
            # rule for a set that never fires (build_issues)
            if (effect_type == "GAINED" and ability_id in PROC_EFFECT_IDS
                    and extracted is not None and self.current_encounter):
                self.current_encounter.note_proc(
                    self.current_encounter.record_id(source_unit_id), ability_id)

            # A set's own id of a Major or Minor buff, with its caster: the
            # set behind their share of the buff's row (set_text)
            if extracted is not None:
                self.set_buff_recorder.record(effect_type, ability_id, source_unit_id,
                                              target_unit_id, entry.timestamp)

            # A group buff set's buff, credited to one wearer per player at
            # a time, and a Champion Point star's proc: the build-issue
            # rules on a second copy (build_issues, issue #172)
            if ability_id in GROUP_BUFF_EFFECT_IDS and extracted is not None:
                self.group_buff_credit.record(effect_type, ability_id, source_unit_id,
                                              target_unit_id, entry.timestamp)
            if (effect_type == "GAINED" and ability_id in STAR_PROC_IDS
                    and extracted is not None and self.current_encounter):
                self.current_encounter.note_star_proc(
                    STAR_PROC_IDS[ability_id], self.current_encounter.record_id(source_unit_id))

            # A Deluge on a player, and its end, where they stood (deluge)
            if ability_id in DELUGE_MARKS and effect_type in ("GAINED", "FADED") and len(entry.fields) > 22:
                self._note_deluge(entry, cast_track_id, 14, "" if effect_type == "FADED" else effect_type)

            # A food or drink effect coming or going on a player: the
            # build-issue rules on a meal (build_issues.food_findings)
            if (effect_type in ("GAINED", "FADED") and ability_id in food_ids()
                    and extracted is not None and self.current_encounter
                    and self._unit_kind(target_unit_id) in ("self", "group")):
                self.current_encounter.note_food(self.current_encounter.record_id(target_unit_id),
                                                 effect_type, ability_id,
                                                entry.timestamp)

            # A Class Mastery effect names its holder, the source: a proc
            # mastery is never in the PLAYER_INFO passive list (eso_sets)
            if effect_type == "GAINED" and self.current_encounter:
                self._note_mastery(source_unit_id, ability_id)

            # Enemy health from the unit states: the target's own ten fields
            # when the target is explicit, the source's when it is "*"
            
            # Only process health parsing if we have an active encounter
            if self.current_encounter:
                # Look for the second target_unit_id (field 15) and its corresponding health (field 16)
                if len(entry.fields) >= 16:
                    second_target_unit_id = str(entry.fields[14])  # Field 15 (0-indexed)
                    target_health_info = str(entry.fields[15])     # Field 16 (0-indexed)
                    
                    if "/" in target_health_info and second_target_unit_id in self.current_encounter.enemies:
                        try:
                            current_health, max_health = target_health_info.split("/")
                            current_health = int(current_health)
                            max_health = int(max_health)
                            
                            if max_health > 0 and max_health > 100:  # Filter out small health values
                                self.current_encounter.update_enemy_health(second_target_unit_id, current_health, max_health)
                                
                        except (ValueError, IndexError):
                            pass  # Skip invalid health data
            
            # A self-targeted effect on an enemy: the source state is the
            # enemy's, so its health is fields[5]
            if self_target and self.current_encounter and len(entry.fields) >= 6:
                first_target_health_info = str(entry.fields[5])  # Field 6 (0-indexed)
                if "/" in first_target_health_info and target_unit_id in self.current_encounter.enemies:
                    try:
                        current_health, max_health = first_target_health_info.split("/")
                        current_health = int(current_health)
                        max_health = int(max_health)

                        if max_health > 0 and max_health > 100:  # Filter out small health values
                            self.current_encounter.update_enemy_health(target_unit_id, current_health, max_health)

                    except (ValueError, IndexError):
                        pass  # Skip invalid health data

            # Only track GAINED effects to avoid spam, and only from valid source units
            if (self.current_encounter and effect_type == "GAINED" and source_unit_id != "0" and
                ability_id in self.ability_cache):
                ability_name = self.ability_cache[ability_id]
                self.current_encounter.add_ability_use(source_unit_id, ability_name)

            # Check if this is a health-related effect (field [7] contains health info)
            if self.current_encounter and len(entry.fields) >= 8:
                health_info = entry.fields[7] if len(entry.fields) > 7 else ""

                # Look for health information in format "current/max"
                if '/' in health_info and target_unit_id:
                    try:
                        current_health, max_health = health_info.split('/')
                        current_health = int(current_health)
                        max_health = int(max_health)

                        # Update enemy health if this is an enemy unit
                        enemy = self.current_encounter.enemies.get(target_unit_id)
                        if enemy and max_health > 0:
                            # Update with the highest max health we've seen
                            if max_health > enemy.max_health:
                                enemy.max_health = max_health
                                enemy.current_health = current_health
                    except (ValueError, IndexError):
                        pass  # Skip invalid health data

            # Only mark combat activity if we're already in combat (after BEGIN_COMBAT)
            # Don't start combat from EFFECT_CHANGED events alone

    def _publish_fight(self, zone_name: str = None):
        """Hand the encounter that just ended to the frontends: a new entry in
        the fight history, or, for a fight the game cut in two, the entry it
        already has brought up to date (see COMBAT_RESUME_MS)."""
        if not self.current_encounter:
            return

        if hasattr(self, 'fight_history') and self.fight_history is not None:
            fight_entry = self._build_fight_entry(zone_name)
            if fight_entry:
                resumed, self._resumed_fight_entry = self._resumed_fight_entry, None
                if resumed is not None:
                    # The fight the game cut in two (see COMBAT_RESUME_MS):
                    # frontends hold its entry already, so that one is brought
                    # up to date instead of a second fight being added
                    for field in FightHistoryEntry.__slots__:
                        setattr(resumed, field, getattr(fight_entry, field))
                    fight_entry = resumed
                else:
                    self.fight_history.append(fight_entry)
                    # The pull before this fight's, should the game turn out
                    # to have cut this fight in two (pull_outcome)
                    self._prior_pull = self._last_pull
                if fight_entry.pull is not None:
                    self._last_pull = fight_entry.pull
                self._last_fight_entry = self._listed_fight_entry = fight_entry
                self._last_fight_start = self.current_encounter.start_time
                self._index_mastery_rows(fight_entry)
                # 'Cut' and 'group went on' on the instance's earlier pulls,
                # which only this fight can tell (pull_outcome)
                changed = pull_outcome.mark_context(self._instance_fights())
                self._notify('on_fight_updated' if resumed is not None
                             else 'on_fight_completed', fight_entry)
                for earlier in changed:
                    if earlier is not fight_entry:
                        self._notify('on_fight_updated', earlier)

    def _instance_fights(self) -> List[FightHistoryEntry]:
        """The fights of the instance the newest fight is in, in order: the
        fight list's newest block (fight_blocks)."""
        return fight_blocks.last_block(self.fight_history.fights)

    def _unit_kind(self, unit_id: str) -> Optional[str]:
        """What the encounter knows a unit to be, for effect_rules scopes:
        'self' (the player writing the log), 'group' (another player),
        'pet' (a group member's pet), 'boss' (a hostile the game flags as a
        boss, less boss_units' exceptions), 'enemy' (any other hostile), or
        None."""
        enc = self.current_encounter
        if enc is None:
            return None
        player = enc.player_of(unit_id)
        if player is not None:
            return "self" if player.is_local else "group"
        if unit_id in enc.pet_ownership:
            return "pet"
        enemy = enc.enemies.get(unit_id)
        if enemy is not None and enemy.is_hostile:
            return "boss" if enemy.is_boss else "enemy"
        return None

    def _resolve_timeline_name(self, unit_id: str) -> str:
        """Display name for a timeline unit: player handle, enemy name, or id."""
        if unit_id == "0":
            # Environment/untracked source (e.g. set procs logged without a unit)
            return "unknown"
        enc = self.current_encounter
        if enc is not None:
            player = enc.player_of(unit_id)
            if player is not None:
                return player.get_display_name()
            enemy = enc.enemies.get(unit_id)
            if enemy is not None and getattr(enemy, 'name', None):
                return enemy.name
        return f"unit {unit_id}"

    def _resolve_recap_unit(self, unit_id: str) -> str:
        """Display name for a death-recap source: player handle or monster
        name; '' when the log names no unit (environment, fall damage)."""
        enc = self.current_encounter
        if enc is None or unit_id == "0":
            return ""
        player = enc.player_of(unit_id)
        if player is not None:
            return player.get_display_name()
        enemy = enc.enemies.get(unit_id)
        if enemy is not None and enemy.name:
            return enemy.name
        return ""

    def _cast_target(self, unit_id: str) -> tuple[str, str] | None:
        """(name, key) of the unit a player's cast was aimed at
        (casts.CastRecorder, fight_casts), as fight_events names a unit;
        None for one the engine does not know by name."""
        name = self._resolve_recap_unit(unit_id)
        return (name, self._event_key(unit_id)) if name else None

    def _event_key(self, unit_id: str) -> str:
        """A unit's key in the fight's events (fight_events): a player's
        record id, which a return on another unit id keeps; any other
        unit's id."""
        enc = self.current_encounter
        return enc.record_id(unit_id) if enc is not None else str(unit_id)

    def _note_boss_cast(self, entry: ESOLogEntry, enemy) -> None:
        """A BEGIN_CAST by the boss *enemy*: its target, '*' the boss
        itself, and its length (fight_events)."""
        fields = entry.fields
        caster_id = fields[4]
        target_id = fields[14] if len(fields) > 14 else ""
        at_player = False
        if target_id in ("", "*", "0"):
            target, target_key = "", ""
        else:
            target, target_key = self._resolve_recap_unit(target_id), self._event_key(target_id)
            at_player = self.current_encounter.player_of(target_id) is not None
        duration = int(fields[0]) if fields[0].isdigit() else 0
        self.events.note_boss_cast(casts.line_time(entry.original_line), enemy.name, caster_id,
                                   fields[2], fields[3], target, target_key, duration, at_player)

    def _note_boss_cast_end(self, entry: ESOLogEntry) -> None:
        """An END_CAST of a boss's cast (fight_events): the parser keeps its
        reason, track and ability; who interrupted it is the line's last
        field."""
        parts = entry.original_line.rstrip().split(",")
        by_id = parts[6] if len(parts) > 6 else ""
        enc = self.current_encounter
        by_enemy = enc.enemies.get(by_id) if enc is not None else None
        self.events.note_cast_end(casts.line_time(entry.original_line), entry.fields[1],
                                  entry.fields[0], self._resolve_recap_unit(by_id),
                                  self._event_key(by_id),
                                  bool(by_enemy is not None and by_enemy.is_boss))

    def _note_taunt_event(self, entry: ESOLogEntry) -> None:
        """A TAUNTED line by a player (fight_events): the taunted unit, and
        the skill its cast id names."""
        fields = entry.fields
        enc = self.current_encounter
        target_id = fields[17] if fields[17] != "*" else fields[7]
        enemy = enc.enemies.get(target_id)
        self.events.note_taunt(entry.timestamp, self._resolve_recap_unit(fields[7]),
                               enc.record_id(fields[7]),
                               self._cast_abilities.get(fields[5], "") or fields[6],
                               self._resolve_recap_unit(target_id), str(target_id),
                               bool(enemy is not None and enemy.is_boss))

    def _note_resurrect_event(self, entry: ESOLogEntry) -> None:
        """A resurrection line (fight_events): who was raised, a player, and
        by whom."""
        fields = entry.fields
        enc = self.current_encounter
        target_id = fields[17] if fields[17] != "*" else fields[7]
        if enc is None or enc.player_of(target_id) is None:
            return
        self.events.note_resurrect(entry.timestamp, self._resolve_recap_unit(target_id),
                                   enc.record_id(target_id), self._resolve_recap_unit(fields[7]),
                                   self._event_key(fields[7]), fields[6])

    def _fight_events(self, enc: CombatEncounter) -> fight_events.FightEvents:
        """The fight's notable events, packed (fight_events), with the
        players' returns from the dead (pull_outcome.TimeDead) and the
        bosses' deaths."""
        names = {player.unit_id: player.get_display_name() for player in enc.players.values()}
        revived = [(back, names.get(key, ""), key, back - died, carried)
                   for key, died, back, carried in enc.time_dead.revived]
        boss_deaths = [(enemy.died_at, enemy.name, unit_id)
                       for unit_id, enemy in enc.enemies.items()
                       if enemy.is_boss and enemy.died_at is not None]
        return self.events.fight_events(enc.start_time, enc.end_time, revived, boss_deaths,
                                        self._resolve_recap_ability)

    def _resolve_recap_ability(self, ability_id: str) -> Tuple[str, str]:
        """(name, icon stem) for a death-recap ability id."""
        ability_id = str(ability_id)
        return (self.ability_cache.get(ability_id) or f"Ability {ability_id}",
                self.ability_icons.get(ability_id, ''))

    def _recap_cast_times(self, player: PlayerInfo, died_ms: int,
                          window_ms: int) -> list[tuple[int, str]]:
        """(time, ability id) of the player's own casts in the *window_ms*
        before *died_ms*, the death recap's window, procs included (issue
        #214, _recap_casts leaves them out)."""
        key = player.unit_id
        return self.casts.casts_between(key, died_ms - window_ms, died_ms,
                                        self.casts.procs_of(key))

    def _recap_casts(self, player: PlayerInfo, died_ms: int, times,
                     werewolf_bar=None) -> list[dict]:
        """The recap's casts from *times* (_recap_cast_times), oldest first
        (issue #214): offset_ms (to the death, 0 or less), ability_id,
        ability, icon and extra (the kind of an extra, casts.kind_of:
        'light', 'heavy' and the like; '' for a skill). Procs are left out
        as in the fight's counts, but for those of a skill on the front or
        back bar or on *werewolf_bar*, the rebuilt werewolf bar's slots
        (casts.on_bars)."""
        resolved = {}

        def resolve(ability_id):
            if ability_id not in resolved:
                resolved[ability_id] = self._resolve_recap_ability(ability_id)
            return resolved[ability_id]

        procs = self.casts.procs_of(player.unit_id)
        procs -= casts.on_bars(procs, (player.front_bar_slots, player.back_bar_slots,
                                       werewolf_bar), lambda ability_id: resolve(ability_id)[0])
        rows = []
        for at, ability_id in times:
            if ability_id in procs:
                continue
            name, icon = resolve(ability_id)
            rows.append({'offset_ms': at - died_ms, 'ability_id': ability_id, 'ability': name,
                         'icon': icon, 'extra': casts.kind_of(ability_id) or ''})
        return rows

    def _refresh_recap_casts(self, enc: CombatEncounter) -> None:
        """Read the fight's recaps' casts again as its entry is built (issue
        #214): every line of a death's millisecond is in by now (a cast the
        log writes just after the death line included), a proc found since
        a death is known, and the procs kept are the fight's counts' own,
        the rebuilt werewolf bar's included. The casts read as the death
        was counted stay: those begun before the pull, in the window of a
        death soon after it, can be pruned by then. A death that joins the
        entry after it is built keeps the casts read as it was counted."""
        for recap, player, died_ms, times in self._recap_deaths:
            # A death under an anonymous name reads as the fight's rows
            # have the player: a second member seen since gave the first
            # their letter, or the log has named them (anon_names)
            if player.is_anonymous() or anon_names.is_anon(recap['name']):
                recap['name'] = player.get_display_name()
                recap['anon_letter'] = player.kept_letter()
            werewolf_bar = self._werewolf_fields(player, enc).get('werewolf_bar_slots')
            # The casts read now that the first read lacks, in the log's
            # order; then all by time, the log's order kept within a
            # millisecond (a stable sort)
            now = self._recap_cast_times(player, died_ms, recap['window_ms'])
            missing = Counter(now)
            missing.subtract(times)
            added = []
            for cast in now:
                if missing[cast] > 0:
                    added.append(cast)
                    missing[cast] -= 1
            recap['casts'] = self._recap_casts(
                player, died_ms, sorted(times + added, key=lambda cast: cast[0]), werewolf_bar)

    def _remember_cast(self, cast_id: str, ability_id: str):
        """Keep which ability a cast tracking id belongs to (see TAUNTED in
        _handle_combat_event). The first word stands: a BEGIN_CAST precedes
        its hits. Bounded: the oldest half goes when the memory is full."""
        casts = self._cast_abilities
        if cast_id in casts:
            return
        if len(casts) >= CAST_MEMORY:
            for key in list(casts)[:CAST_MEMORY // 2]:
                del casts[key]
        casts[cast_id] = ability_id

    def _opener_side(self, enc: CombatEncounter, unit_id: str) -> fight_opener.Side | None:
        """A unit as the opener sees it: a player, a player's pet or a
        companion (fight_opener.Side), else None."""
        player = enc.player_of(unit_id)
        if player is not None:
            return fight_opener.Side(unit_id, 'player', player.unit_id, player.unit_id,
                                     player.get_display_name())
        # A pet's or companion's owner is kept by its record id
        # (track_pet_ownership), so the lookup is direct
        companion = enc.companion_key(unit_id)
        if companion is not None:
            record = enc.companions.get(companion)
            owner = enc.players.get(record.owner_unit_id) if record else None
            if owner is None:
                return None
            return fight_opener.Side(unit_id, 'companion', companion, owner.unit_id,
                                     owner.get_display_name())
        owner_id = enc.pet_ownership.get(unit_id)
        owner = enc.players.get(owner_id) if owner_id is not None else None
        if owner is None:
            return None
        pet = enc.enemies.get(unit_id)
        return fight_opener.Side(unit_id, 'pet', owner.unit_id, owner.unit_id,
                                 owner.get_display_name(), pet.name if pet is not None else "")

    @staticmethod
    def _zero_health(health: str) -> bool:
        """A unit state's 'current/max' health reads 0 of more than 0."""
        current, _, maximum = health.partition("/")
        return current == "0" and maximum not in ("", "0")

    def _feed_opener_cast(self, entry: ESOLogEntry, ability_id: str, caster_unit_id: str):
        """A BEGIN_CAST for the opener: a player-side cast at a hostile, or
        a hostile's cast at a player-side unit (fields: castTrackId 2,
        caster 4 and its health 5, target 14 and its health 15)."""
        enc = self.current_encounter
        target_id = entry.fields[14]
        if target_id == '*':
            return
        cast_time = casts.line_time(entry.original_line)
        target = enc.group_enemy(target_id)
        if target is not None:
            caster = self._opener_side(enc, caster_unit_id)
            if caster is not None:
                self.opener.note_player_cast(cast_time, entry.fields[2], ability_id, caster,
                                             target_id, target.name, target,
                                             target_dead=self._zero_health(entry.fields[15]))
            return
        monster = enc.group_enemy(caster_unit_id)
        if monster is not None:
            side = self._opener_side(enc, target_id)
            if side is not None:
                self.opener.note_monster_event(
                    cast_time, fight_opener.CAST, entry.fields[2], ability_id, caster_unit_id,
                    monster.name, monster.monster_id, monster, side,
                    source_dead=self._zero_health(entry.fields[5]))

    def _feed_opener_event(self, entry: ESOLogEntry, result: str):
        """A COMBAT_EVENT for the opener: a player-side unit's on a hostile,
        or a hostile's on a player-side unit, of any result (fields:
        hitValue 3, castTrackId 5, abilityId 6, source 7 and its health 8,
        target 17)."""
        enc = self.current_encounter
        fields = entry.fields
        source_id, target_id = fields[7], fields[17]
        if target_id == '*':
            return
        target = enc.group_enemy(target_id)
        if target is not None:
            actor = self._opener_side(enc, source_id)
            if actor is not None:
                try:
                    hit_value = int(fields[3])
                except ValueError:
                    hit_value = 0
                self.opener.note_player_event(entry.timestamp, result, hit_value, fields[5],
                                              fields[6], actor, target_id, target.name, target)
            return
        monster = enc.group_enemy(source_id)
        if monster is not None:
            side = self._opener_side(enc, target_id)
            if side is not None:
                self.opener.note_monster_event(
                    entry.timestamp, result, fields[5], fields[6], source_id, monster.name,
                    monster.monster_id, monster, side, source_dead=self._zero_health(fields[8]))

    def _opener_player_name(self, record_id: str, fallback: str) -> str:
        """A player's display name for the opener line, as the fight ends:
        an anonymous member may have been named since the act."""
        enc = self.current_encounter
        player = enc.player_of(record_id) if enc else None
        return player.get_display_name() if player is not None else fallback

    def _taunts_of(self, enc: CombatEncounter, unit_id: str) -> List[dict]:
        """The abilities a player taunted with in this fight, most used
        first: {'id', 'name', 'icon', 'count'} each. A taunt the log did not
        tie to a cast is left out."""
        taunts = []
        for ability_id, count in (enc.player_taunts.get(unit_id) or {}).items():
            if not ability_id:
                continue
            name = self.log_parser.get_ability_name(ability_id) or f"Ability {ability_id}"
            taunts.append({'id': str(ability_id), 'name': name,
                           'icon': self.ability_icons.get(str(ability_id), ''),
                           'count': count})
        taunts.sort(key=lambda t: (-t['count'], t['name']))
        return taunts

    def _took_part_in(self, enc: CombatEncounter, player: PlayerInfo) -> bool:
        """Whether the fight shows the player in it: damage, theirs or
        their pets', a heal on another player, a cast, damage they took,
        their death, which a fall or a blow that kills outright gives with
        no damage, or a companion of theirs that fought (presence.py, "A
        member the game gives no bars for")."""
        taken = enc.taken.get(player.unit_id)
        return bool(enc.player_damage.get(player.unit_id)
                    or enc.player_healing.get(player.unit_id)
                    or (taken is not None and taken.total)
                    or self.casts.cast_records(player.unit_id, enc.start_time, enc.end_time)
                    or any(dead is player for _recap, dead, *_when in self._recap_deaths)
                    or any(record.owner_unit_id == player.unit_id and enc.companion_fought(key)
                           for key, record in enc.companions.items()))

    def _players_there(self, enc: CombatEncounter) -> list[PlayerInfo]:
        """The players of *enc* who were at its fight, noting it on each
        (PlayerInfo.was_there): those a PLAYER_INFO came for in it, those who
        came or came back while it went on, and those who took part in it. A
        member who is none of these has left, and is on the encounter's list
        until a line removes them (presence.py, "A member the log has not
        let go of"). In a fight with no PLAYER_INFO for anyone, the lack of
        one says nothing, and everyone on the list was there. Settled as the
        fight is first built: what the log writes after its end, while the
        group fights on, puts nobody in it (waiting_hits)."""
        if not enc.there_settled:
            enc.there_settled = True
            for player in enc.players.values():
                if not player.was_there:
                    player.was_there = (
                        not enc.described
                        or any(came is not None and enc.start_time <= came <= enc.end_time
                               for came in (player.joined_at, player.returned_at))
                        or self._took_part_in(enc, player))
        return [player for player in enc.players.values() if player.was_there]

    def _build_fight_entry(self, zone_name: str = None, again: bool = False):
        """Build a FightHistoryEntry from the current encounter. *again*: the
        fight built once more for the group fighting on after it, of which
        only the damage figures are kept (waiting_hits): nothing is pruned
        from the trackers, whose casts and spans the fight on now goes on
        with (a prune also forgets the casts under way), nothing is noted
        for the session's build findings, and the recaps are left as
        sent."""
        if not self.current_encounter:
            return None

        entry = FightHistoryEntry()
        enc = self.current_encounter

        entry.ended_at = time.time()
        entry.timestamp = enc.get_combat_start_time_formatted(self.current_log_file, self.log_start_unix_timestamp)
        entry.zone_name = zone_name or self.current_zone or "Unknown"
        entry.zone_id = self.current_zone_id
        entry.difficulty = (self.current_difficulty or "").upper()
        entry.is_vet = entry.difficulty == "VETERAN"
        entry.trial_run = self.trial_run
        # Its arc, cycle and stage in an Infinite Archive run, the run's as
        # the fight began (archive_run, issue #454)
        if archive_run.is_archive(entry.zone_id):
            entry.archive = self.archive_runs.place_at(enc.start_time)

        duration = (enc.end_time - enc.start_time) / 1000.0
        entry.duration_s = duration
        # Dps divides by dps time, the span of the hits, not the fight time
        # (see "Dps time" by DAMAGE_RESULTS): the group's by the span of the
        # group's hits, the boss figure by the span of the hits on the bosses
        damage = enc.damage
        entry.dps_time_s = damage.window.span_ms / 1000.0
        entry.boss_dps_time_s = damage.boss_window.span_ms / 1000.0
        entry.group_dps = dps_over(enc.total_damage, damage.window.span_ms)
        entry.group_boss_dps = dps_over(enc.boss_damage, damage.boss_window.span_ms)
        # The group's damage per second, for the DPS graph
        entry.damage_series = damage.series(enc.start_time)
        entry.deaths = self.fight_deaths  # this fight's player deaths
        # The recaps' rows are classed once more with every cast of the
        # fight known (an area cast's hit on a second target may come late)
        if not again:
            self.death_recap_recorder.refresh_fight()
        self._refresh_recap_casts(enc)
        entry.death_recaps = list(self.fight_death_recaps)
        # The notable events, for the Events tab (fight_events)
        entry.events = self._fight_events(enc)
        # Who opened the fight and with what, and the monster's act before
        # it, names resolved now (fight_opener)
        entry.opener, entry.monster_first = fight_opener.opener_records(
            enc.opening, lambda ability_id: (self.ability_cache.get(ability_id)
                                             or self.log_parser.get_ability_name(ability_id)
                                             or ""),
            self._opener_player_name)

        # The sets' own buff ids each player had up on anyone in the fight,
        # under the player's record (set_text); pruned as the timeline is,
        # and not on the pass that rebuilds a fight the group fought on
        # after (_settle_fought_on), which takes only its damage figures
        set_buffs_given: dict[str, set[str]] = defaultdict(set)
        for unit_id, ids in self.set_buff_recorder.given_in(enc.start_time, enc.end_time).items():
            set_buffs_given[enc.record_id(unit_id)] |= ids
        if not again:
            self.set_buff_recorder.prune_before(enc.start_time)

        # Boss name: prefer most damaged hostile, fall back to highest health
        if enc.most_damaged_hostile and enc.most_damaged_hostile.name:
            entry.boss_name = enc.most_damaged_hostile.name
        elif enc.highest_health_hostile and enc.highest_health_hostile.name:
            entry.boss_name = enc.highest_health_hostile.name

        # Who was at the fight: the rows, and the buff timeline's group.
        # The group is the logging player's: the grouped players and the
        # local one, not every player the zone added; one who left the group
        # in the fight is in it
        there = self._players_there(enc)
        group_there = [player for player in there if player.grouped_in_fight or player.is_local]
        # Every player unit, rows or not (a player with no PLAYER_INFO gets
        # no row below but still appears in the timeline, the recaps and
        # the casters): the roster the Hide names mask reads. 'group': one
        # of group_there, whom the buff timeline measures a group buff
        # against before it hatches its row (timeline_strip.players_in_fight,
        # issue #499); a companion is no player unit, and not in it
        entry.player_names = [{'name': p.get_display_name(), 'character': p.name,
                               'is_local': bool(p.is_local), 'group': p in group_there}
                              for p in enc.players.values()]

        players_with_damage = []
        for player in there:
            # A player the log has not described is left out, unless they
            # came back on another character grouped with the logging
            # player during this fight (presence.py, rule 4)
            if not player.equipped_abilities and not (
                    player.switched_character and player.grouped
                    and (player.joined_at is None or player.joined_at <= enc.end_time)):
                continue
            # A member the game was not holding as combat started, of whom
            # the fight shows nothing, was not in it (presence.py, issue #279)
            if player.bars_withheld and not self._took_part_in(enc, player):
                continue
            player_damage = enc.player_damage.get(player.unit_id, 0)
            players_with_damage.append((player, player_damage))

        # Ranked by damage to the bosses first, then by all damage: in a
        # fight without a boss every boss figure is 0 and all damage decides
        players_with_damage.sort(
            key=lambda x: (enc.player_boss_damage.get(x[0].unit_id, 0), x[1]), reverse=True)

        def ability_name(ability_id):
            return (self.ability_cache.get(ability_id)
                    or self.log_parser.get_ability_name(ability_id)
                    or f"Ability {ability_id}")

        def ability_icon(ability_id):
            return self.ability_icons.get(str(ability_id), '')

        # The logging player's group in this fight, for the build issue
        # that asks whether a player is a tank: the grouped players and the
        # local one who were there for part of it, not every player the
        # zone added (a city, a world boss, a member replaced before the pull).
        # As it stood at the fight's end, which is how the findings about the
        # group read its buffs too (_group_fight): one who left the group in
        # the fight is in group_there and not in this
        group_members = sum(
            1 for member in group_there if member.grouped or member.is_local
            if (enc.end_time if member.left_at is None else min(enc.end_time, member.left_at))
            > max(enc.start_time, member.joined_at or enc.start_time))

        fight_cast_lists = []
        shown_roles = ({row['unit_id']: row.get('role') for row in self._last_fight_entry.players}
                       if again else {})
        for player, player_damage in players_with_damage:
            # Each player's dps over the span of their own hits, the boss
            # figure over the span of their hits on the bosses
            record = damage.player(player.unit_id)
            player_dps = record.dps()
            boss_damage = enc.player_boss_damage.get(player.unit_id, 0)
            player_boss_dps = record.boss_dps()
            dmg_pct = (player_damage / enc.total_damage * 100) if enc.total_damage > 0 else 0
            boss_pct = (boss_damage / enc.boss_damage * 100) if enc.boss_damage > 0 else 0
            player_healing = enc.player_healing.get(player.unit_id, 0)

            player_key = self._scribing_player_key(player.unit_id)
            # The werewolf bar the log never writes, rebuilt from casts, and
            # the share of the fight spent in form (werewolf.py)
            werewolf_fields = self._werewolf_fields(player, enc)
            # The fight's casts (casts.py), the player's procs left out
            # unless of a skill on their bars
            slotted = casts.on_bars(self.casts.procs_of(player.unit_id),
                                    (player.front_bar_slots, player.back_bar_slots,
                                     werewolf_fields.get('werewolf_bar_slots')), ability_name)
            cast_counts = self.casts.fight_counts(player.unit_id, enc.start_time, enc.end_time,
                                                  slotted)
            # The bar an Oakensoul Ring wearer casts from, which the role
            # (issue #584) and the rules on one bar (issue #573) judge
            # alone. With one of the bars unknown, a cast on the other may
            # be from either; and a werewolf skill, which a human bar can
            # hold too, is cast from the werewolf bar
            oakensoul_key = player.character_id or player_key
            if not again and wears_oakensoul(player.gear) and not player.bar_replaced:
                human = [a for a in cast_counts if a not in werewolf.SLOT_SKILLS]
                self.build_issues.note_oakensoul_bar(oakensoul_key, casts.bar_cast_from(
                    human, player.front_bar_slots, player.back_bar_slots, ability_name))
            oakensoul_bar = self.build_issues.oakensoul_bar(oakensoul_key)

            # The ability-based role, for the role fallback
            skill_line_role = self._skill_line_role(player, oakensoul_bar)
            # The class skill lines: from the passives PLAYER_INFO lists,
            # the slotted abilities filling in (eso_sets)
            skill_lines = skill_lines_of(player.long_term_effects, player.equipped_abilities)

            # What the build shows of a tank, which health as the largest
            # pool needs to read as one (build_issues.tank_sign): a taunt
            # of theirs this session or in this fight counts as a tool
            # Built again, the entry keeps the role its row shows: the
            # credit goes by it (credit.fight_fields)
            role = shown_roles.get(player.unit_id) or infer_player_role(
                player, player_damage=player_damage,
                player_healing=player_healing,
                skill_line_role=skill_line_role,
                restoration_staff=has_restoration_staff(build_in_use(
                    player.gear, player.front_bar_slots,
                    player.back_bar_slots, oakensoul_bar)[0]),
                tank_sign=build_tank_sign(
                    player.gear, player.front_bar_slots,
                    player.back_bar_slots,
                    taunted=(self.build_issues.has_taunted(player_key)
                             or bool(enc.player_taunts.get(player.unit_id))),
                    oakensoul_bar=oakensoul_bar))
            # The pools the role was read from, for the row and the tank
            # rule: without the ultimates that swell them (pools.py)
            pool_health, pool_magicka, pool_stamina = player.pools()

            # Extract gear sets: mythic and 5-piece sets for compact display
            player_sets = []  # list of (count, name, is_mythic)
            all_sets = []     # list of (count, name) for detail view
            if player.gear:
                set_counts = {}
                for slot, gear_item in player.gear.items():
                    if len(gear_item) > 6:
                        set_id = str(gear_item[6])
                        if set_id in ("0", "", "nan"):
                            continue
                        set_name = gear_set_db.get_set_name_by_set_id(set_id)
                        if not set_name:
                            set_name = f"Set#{set_id}"
                        pc = 1
                        if slot in ('MAIN_HAND', 'BACKUP_MAIN') and self._is_two_handed_weapon(gear_item, player.gear):
                            pc = 2
                        set_counts[set_name] = set_counts.get(set_name, 0) + pc
                for sn, cnt in sorted(set_counts.items(), key=lambda x: -x[1]):
                    is_mythic = is_mythic_set(sn)
                    all_sets.append((cnt, sn))
                    if is_mythic or (has_five_piece_bonus(sn) and cnt >= 5):
                        player_sets.append((cnt, sn, is_mythic))

            entry.players.append({
                'role': role,
                'name': player.get_display_name(),
                'class_abbr': CLASS_ABBR.get(player.class_id, '?'),
                'dps': player_dps,
                'boss_dps': player_boss_dps,
                'dmg_pct': dmg_pct,
                'boss_pct': boss_pct,
                # The damage window's data: totals, the spans, and the
                # breakdowns by ability and by target (damage_stats)
                'damage': enc.damage_snapshot(player.unit_id, record, ability_name,
                                              ability_icon, self._resolve_timeline_name),
                'h': pool_health,
                'm': pool_magicka,
                's': pool_stamina,
                'healing': player_healing,
                # The damage the player took and the healing they received,
                # by kind, for the death recap window (damage_kinds)
                'taken': enc.taken_for(player.unit_id).snapshot(
                    ability_name, ability_icon, self._resolve_timeline_name),
                # The same heals from the healer's side: what this player's
                # heals did, for the others and for themselves, by ability
                # and by player healed (damage_kinds.healing_done, issues
                # #242 and #275)
                'healing_done': healing_done(
                    enc.taken, player.unit_id, enc.record_id, ability_name, ability_icon,
                    self._resolve_timeline_name, companions=self.companion_accrual),
                'skill_line_role': skill_line_role or '',
                'unit_id': player.unit_id,
                # The letter kept for an anonymous group member, shown in
                # the name or not yet (anon_names); '' for anyone else
                'anon_letter': player.kept_letter(),
                'sets': player_sets,
                'all_sets': all_sets,
                'skill_lines': skill_lines,
                'class_lines': player.get_class_skill_lines(),
                # The Class Mastery passives: listed, or seen firing
                'masteries': player.masteries(),
                # The sets' own buff ids the player had up on anyone in the
                # fight, for the 'from <set>' beside a caster in a strip
                # row's summary (set_text.sets_behind); [] for most players
                'set_buffs': sorted(set_buffs_given.get(player.unit_id, ()), key=int),
                'front_bar': list(player.front_bar_abilities) if player.front_bar_abilities else [],
                'back_bar': list(player.back_bar_abilities) if player.back_bar_abilities else [],
                'front_bar_slots': [dict(s) for s in player.front_bar_slots],
                'back_bar_slots': [dict(s) for s in player.back_bar_slots],
                'class_name': player.get_class_name(),
                'cp': player.champion_points,
                'character': player.name,
                'race': race_name(player.race_id),
                # The player whose client writes the log (the game's
                # isLocalPlayer flag): the one the Hide names switch keeps
                'is_local': bool(player.is_local),
            })
            # A player who left during the fight: their row stays, greyed,
            # with the share of the fight they were there for (presence.py)
            if player.left_at is not None and player.left_at <= enc.end_time:
                entry.players[-1]['left'] = True
                entry.players[-1]['present_pct'] = present_share(
                    enc.start_time, enc.end_time, player.joined_at, player.left_at)
            # The fight's casts: the total, cpm and extras (casts.py)
            entry.players[-1]['casts'] = casts.cast_summary(
                cast_counts, duration, entry.players[-1].get('present_pct'))
            # The same casts one by one, for the Events tab's actions
            # (fight_casts): the counts' own, so the two agree
            fight_cast_lists.append((player.unit_id, self.casts.cast_records(
                player.unit_id, enc.start_time, enc.end_time, slotted)))
            # Magicka, stamina and ultimate spent and gained (resources.py)
            entry.players[-1]['resources'] = self.resources.fight_summary(
                player.unit_id, enc.start_time, enc.end_time, duration,
                entry.players[-1].get('present_pct'), ability_name,
                self._resolve_timeline_name)
            if not player.equipped_abilities:
                # Back on another character whose build is not in the log
                # yet: the class and the figures, nothing to judge
                entry.players[-1]['no_build'] = True
                entry.players[-1]['build_issues'] = []
                continue
            # Per-slot gear, mundus and food for the build window
            entry.players[-1].update(build_fields(
                player.gear, player.long_term_effects,
                self.ability_cache.get, self.ability_icons.get))
            gear_rows = entry.players[-1].get('gear')
            if gear_rows:
                key = json.dumps(gear_rows, sort_keys=True, default=str)
                entry.players[-1]['gear'] = self._shared_gear.setdefault(key, gear_rows)
            entry.players[-1].update(werewolf_fields)
            # Each slot's casts in the fight, under its icon in the build
            # window (casts.py)
            casts.mark_slot_casts(cast_counts, (entry.players[-1]['front_bar_slots'],
                                                entry.players[-1]['back_bar_slots'],
                                                entry.players[-1].get('werewolf_bar_slots')),
                                  ability_name)
            # The abilities this player taunted with, marked on their bars
            taunts = self._taunts_of(enc, player.unit_id)
            entry.players[-1]['taunts'] = taunts
            if taunts:
                mark_taunt_slots(entry.players[-1]['front_bar_slots']
                                 + entry.players[-1]['back_bar_slots']
                                 + entry.players[-1].get('werewolf_bar_slots', []), taunts)
            # Possible build issues (build_issues): the per-fight rules on
            # this build, then the proc sets judged over the session. Any
            # taunt this fight, named or not, marks the player a taunter
            # for the session first (one before a zone's first line did
            # as it landed, see TAUNTED in _handle_combat_event)
            worn = worn_proc_sets(player.gear)
            if not again:
                if enc.player_taunts.get(player.unit_id):
                    self.build_issues.note_taunt(player_key)
                self.build_issues.note_fight(
                    player_key, enc.start_time, duration, worn,
                    fired_proc_sets(worn, enc.proc_effects.get(player.unit_id, ())))
            # The tank rule reads the player's damage against an equal share
            # of the group's, and whether they healed others for more than
            # they dealt (a healer whose largest pool is health)
            damage_ratio = ((player_damage / enc.total_damage) * len(players_with_damage)
                            if enc.total_damage > 0 and players_with_damage else None)
            entry.players[-1]['build_issues'] = (
                structural_findings(player.gear, player.front_bar_slots, player.back_bar_slots,
                                    role, taunted=self.build_issues.has_taunted(player_key),
                                    set_name_of=gear_set_db.get_set_name_by_set_id,
                                    damage_ratio=damage_ratio,
                                    out_heals=player_healing > player_damage,
                                    players=len(there), veteran=entry.is_vet,
                                    group=(group_members
                                           if player.grouped or player.is_local else 0),
                                    health_largest=(
                                        pool_health > 0 and pool_health >= max(
                                            pool_magicka, pool_stamina)),
                                    oakensoul_bar=oakensoul_bar)
                + self.build_issues.findings(player_key, worn))
            # The rules on a meal: none at combat start, or one that ran out
            # (build_issues); not judged when the food table could not load
            if 'food' in entry.players[-1]:
                entry.players[-1]['build_issues'] += food_findings(
                    entry.players[-1]['food'], enc.food.get(player.unit_id), enc.start_time,
                    name_of=ability_name)

        # No tank applied Major Breach (build_issues.tank_breach_findings,
        # issue #243): a rule on the group's tanks together, so judged once
        # every row has its role and this fight's taunts are noted, from
        # the pen/crit tracker's casters of the debuff (pruned further down).
        # A tank is the role and a taunt this session or this fight (a row
        # with no build in the log skips the session's record); the Trial
        # dummy keeps Major Breach on itself, so a fight against it has
        # nothing to judge
        breach_by = {str(enc.record_id(source)) for source in pen_crit.debuff_sources(
            self.pen_crit_tracker, "Major Breach", enc.start_time, enc.end_time)}
        is_tank = {str(row['unit_id']): row.get('role') == 'T' and (
            self.build_issues.has_taunted(self._scribing_player_key(row['unit_id']))
            or bool(enc.player_taunts.get(row['unit_id']))) for row in entry.players}
        dummy = bool(self._trial_dummies(enc, enc.fight_units()))
        tank_findings = tank_breach_findings(
            [BreachRow(str(row['unit_id']), str(row.get('role') or ''),
                       is_tank[str(row['unit_id'])],
                       str(row['unit_id']) in breach_by, not row.get('no_build'))
             for row in entry.players],
            duration, len(there), kept_by_target=dummy)
        # An ice-staff tank of a large group with no Infused Crusher, when
        # no other tank or healer brings it (build_issues.tank_crusher_findings,
        # issue #317): the same tanks, which rows are of the logging
        # player's group (their number is the group's size), each player's
        # gear, under Oakensoul Ring less the bar they never use (issue
        # #585), and the pen/crit tracker's casters of Crusher
        crusher_by = {str(enc.record_id(source)) for source in pen_crit.debuff_sources(
            self.pen_crit_tracker, "Crusher", enc.start_time, enc.end_time)}
        players_by_unit = {str(player.unit_id): player for player in enc.players.values()}

        def crusher_row(row):
            unit = str(row['unit_id'])
            player = players_by_unit.get(unit)
            return CrusherRow(unit, str(row.get('role') or ''), is_tank[unit],
                              player is not None and bool(player.grouped or player.is_local),
                              (self._gear_behind_effects(player) if player is not None else None) or {},
                              unit in crusher_by, not row.get('no_build'))

        crusher_findings = tank_crusher_findings(
            [crusher_row(row) for row in entry.players], duration, kept_by_target=dummy)
        for row in entry.players:
            for findings in (tank_findings, crusher_findings):
                finding = findings.get(str(row['unit_id']))
                if finding is not None:
                    row['build_issues'] = list(row.get('build_issues') or []) + [finding]

        # Who exploded with Taleria's Deluge among the others (deluge)
        self._put_play_issues(entry.players, enc.deluge, enc.start_time)

        # What a large group's fight went without or doubled (group_issues),
        # behind the (i) after the fight's title: judged on the same tanks,
        # once the tank rules' findings are on the rows
        entry.group_issues = group_findings(self._group_fight(
            entry, enc, duration, players_with_damage, group_members, is_tank, dummy))

        # Every player row's casts, packed (fight_casts, issue #214). Built
        # again for the group fighting on, the fight keeps the casts its
        # first build took, as its rows keep their counts (waiting_hits),
        # an END_CAST read since giving one its end
        built = self._built_casts
        if again:
            if built is not None and built[0] == id(enc) and built[1] == enc.start_time:
                fight_cast_lists = built[2]
        else:
            self._built_casts = (id(enc), enc.start_time, fight_cast_lists)
        entry.casts = fight_casts.pack(fight_cast_lists, enc.start_time,
                                       self._resolve_recap_ability)

        # A second copy of a group buff set, or a second holder of a
        # Champion Point star, that added next to nothing this session
        # (build_issues, issue #172): judged across the fight's players, so
        # once every row is built
        if not again:
            self._second_source_findings(entry, enc, duration, players_with_damage)

        # Each companion that was out during the fight, on a row of its own
        # straight under its owner's (companions.py); one whose owner has
        # no row is left out, like a player whose build never reached the log
        by_owner = self._companion_rows(enc, ability_name, ability_icon, duration)
        if by_owner:
            ordered = []
            for row in entry.players:
                ordered.append(row)
                ordered.extend(by_owner.get(row['unit_id'], []))
            entry.players = ordered
        # The group's healing and shields by who gave them, for the
        # Healing tab: once the rows are known, companions' included
        # (healing_sources)
        entry.healing = healing_sources.summary(
            enc.taken, [row['unit_id'] for row in entry.players], enc.record_id,
            ability_name, ability_icon, companions=self.companion_accrual,
            group=[player.unit_id for player in enc.players.values()
                   if player.grouped or player.is_local])
        # Not before the end: this fight's casts are needed once more if it
        # turns out to carry on (see COMBAT_RESUME_MS)
        if not again:
            self.casts.prune_before(enc.start_time)
            self.resources.prune_before(enc.start_time)
            self.events.prune_before(enc.start_time)

        # The Trial dummy's own Major Breach, which a session begun after
        # its spawn never sees applied: a span from the fight's start, as
        # pen_crit credits it, so the expected Major Breach rule (issue
        # #243) does not read a red 0% at a group parse. A span already
        # open, the spawn's own, is kept (EffectTracker.seed)
        units = enc.fight_units()
        if self.effect_tracker:
            for uid in self._trial_dummies(enc, units):
                self.effect_tracker.seed((pen_crit.TRIAL_DUMMY_BREACH_ID,), uid, enc.start_time,
                                         units[uid][0])

        # The uptime line: every item is a rule (effect_rules), measured on
        # the fight's players and the hostiles the group hit, whatever the
        # group size (a rule can be about the logging player alone), a boss
        # rule over the time the group was hitting a boss (issue #422)
        hits = enc.damage.target_buckets
        # One that the group fought on after its end keeps the time it had:
        # a hit just after it can fall in its last log second, and the Pen
        # and crit figures alone are taken from this build (waiting_hits)
        entry.boss_hit_window = (self._last_fight_entry.boss_hit_window if again else
                                 boss_hit_window(units, hits, enc.start_time, enc.end_time))
        entry.tracked = (self.effect_tracker.snapshot(
            enc.start_time, enc.end_time, self._resolve_timeline_name, units, hits,
            group={player.unit_id for player in group_there}, player_of=enc.person_ids())
            if self.effect_tracker else [])
        # The copied line: the items shown, seen or expected (issue #13)
        entry.buff_summary = " ".join(item["text"] for item in entry.tracked
                                      if item.get("shown", True))
        if entry.tracked and not again:
            # Not before the end: this fight's spans are needed once more
            # if it turns out to carry on (see COMBAT_RESUME_MS)
            self.effect_tracker.prune_before(enc.start_time)
        if not again:
            self.group_buff_credit.prune_before(enc.start_time)

        # Penetration and critical damage (pen_crit): each player's own
        # sources from their build, and the fight's debuffs and buffs
        # weighed by the damage dealt while they were up
        self._pen_crit_fields(entry, enc)
        if not again:
            # The fight's first hits can be from before its line
            # (waiting_hits), and what was up for them may have ended before
            # it: kept for a build again (issue #528)
            self.pen_crit_tracker.prune_before(enc.start_time - fight_opener.OPENER_WINDOW_MS)

        # A solo dungeon run's Misfortunes, from the logging player's
        # long-term effects (misfortunes.py, issue #70)
        if pen_crit.zone_kind(self.current_zone_id, self.current_difficulty) == "solo_dungeon":
            local = next((p for p in enc.players.values() if p.is_local), None)
            entry.misfortunes = [list(item) for item in run_misfortunes(
                local.long_term_effects if local is not None else [],
                lambda ability_id: self.ability_icons.get(ability_id, ""),
                lambda ability_id: self.ability_cache.get(ability_id, ""))]

        # The Verses and Visions each player held in the Infinite Archive,
        # for those with a row (verses_visions, issue #454)
        if archive_run.is_archive(entry.zone_id):
            entry.verses_visions = verses_visions.fight_field(
                [player for player, _damage in players_with_damage], enc.side_room)

        entry.trial_result = enc.trial_result
        entry.game_version = self.game_version
        entry.session_stamp = self.session_stamp
        # The log stopped in it (_close_open_fight), pull or not (issue #474)
        entry.log_stopped = bool(enc.log_stopped)

        # Kill or wipe, the boss's health as it ended, and each player's
        # time dead (pull_outcome, issues #168 and #169). Players carried
        # down from the last fight count only when this one carries its
        # pull on
        entry.pull = self._pull_record(enc, entry)
        encounter = boss_encounters.from_pull(entry.pull)
        if encounter is not None:
            entry.boss_name = encounter.name
        carries = bool(entry.pull and entry.pull["continues"])
        if carries:
            present = {p.unit_id for p in there}
            pull_outcome.carry_dead(entry.pull, [key for key in enc.time_dead.carried_at_end
                                                 if key in present])
        entry.time_dead = enc.time_dead.totals(enc.end_time, carried=carries)

        # Where the fight's lines are and who its units are, with the
        # fight's own times, which every path that builds an entry has
        # restored by now (fight_locator); the pass for the group fighting
        # on keeps only its damage figures
        if not again:
            entry.locator = self._fight_locator(enc)
            # The names of the abilities that hit or healed a player from
            # the lead-in on, for the Fight replay window, which reads the
            # hits back from the log (fight_reread, issue #446): the log
            # names an ability once a session, on an ABILITY_INFO line
            # that reading back never reaches
            since = enc.start_time - fight_locator.LEAD_MS
            entry.hit_abilities = {ability_id: self._ability_shown(ability_id)
                                   for ability_id, at in self._hit_abilities.items()
                                   if at >= since}

        return entry

    def _pull_record(self, enc: 'CombatEncounter', entry: FightHistoryEntry) -> Optional[dict]:
        """The fight's pull (pull_outcome.pull_record): its boss units with
        the players' damage on them, the group still present as it ended,
        who was dead then, and whether it carries on the last pull. A boss
        unit the players did not damage is given too when a line of the
        fight carried it, with when each such unit was added and when it
        ended, by its death line or its UNIT_REMOVED: a boss can be several
        units of one name, and one of them can leave for the next
        (pull_outcome, A boss in several units). A fight the group fought
        on is built again with what the log wrote since its END_COMBAT
        (waiting_hits): a unit added since is not its own, and a death or
        a removal since is."""
        bosses, seen, late = [], [], set()
        for unit_id, enemy in enc.enemies.items():
            if not enemy.is_boss:
                continue
            damage = enc.enemy_damage.get(unit_id, 0)
            # A unit added after the fight is the next pull's: a wipe's
            # bosses come back as new units, moments after END_COMBAT
            if enemy.added_at is not None and enemy.added_at > enc.end_time:
                late.add(unit_id)
            carried = unit_id in enc.boss_health.last and unit_id not in late
            if damage <= 0 and not carried:
                continue
            died = enemy.died_at is not None and enemy.died_at >= enc.start_time
            bosses.append((unit_id, enemy.name, damage, died))
            if carried:
                seen.append((unit_id, enemy.name, died, enemy.added_at,
                             enemy.died_at if died else enemy.removed_at))
        encounter = boss_encounters.from_monsters(
            entry.zone_id, (enc.enemies[unit_id].monster_id
                            for unit_id, name, damage, _died in bosses if name and damage > 0))
        members = ({monster_id for monster_id, _name in encounter.members}
                   if encounter is not None else set())
        twins = [unit_id for unit_id, _name, _damage, _died in bosses
                 if enc.enemies[unit_id].monster_id in members]
        present = [p for p in self._players_there(enc)
                   if (p.grouped or p.is_local)
                   and (p.left_at is None or p.left_at > enc.end_time)]
        at_end = enc.time_dead.dead_at_end()
        present_ids = {p.unit_id for p in present}
        local = next((p for p in present if p.is_local), None)
        pull = pull_outcome.pull_record(
            bosses, enc.boss_health, enc.trial_result is not None,
            players=len(present), dead_at_end=[key for key in at_end if key in present_ids],
            out_at_end=[key for key in enc.time_dead.out_at_end() if key in present_ids],
            local_dead_at_end=local is not None and local.unit_id in at_end,
            start_s=self.get_absolute_timestamp(enc.start_time),
            end_s=self.get_absolute_timestamp(enc.end_time),
            zone=f"{self.current_zone_id}|{entry.difficulty}", encounter=encounter,
            left=pull_outcome.units_left(seen, enc.end_time) | late,
            log_stopped=enc.log_stopped, twins=twins)
        if pull_outcome.continues(self._last_pull, pull):
            pull_outcome.carry_on(self._last_pull, pull)
        return pull


    def _companion_out(self, enc: 'CombatEncounter', record: companions.CompanionRecord) -> bool:
        """Whether one of the companion's units was out during the fight:
        added before its end and not removed before its start."""
        for unit_id in record.unit_ids:
            unit = enc.enemies.get(unit_id)
            if (unit is None or not unit.is_companion or unit.monster_id != record.monster_id
                    or unit.added_at is None):
                continue  # the unit id was handed to another unit since
            if unit.added_at <= enc.end_time and (unit.removed_at is None
                                                  or unit.removed_at >= enc.start_time):
                return True
        return False

    def _group_fight(self, entry, enc: 'CombatEncounter', duration: float, players_with_damage,
                     members: int, tank_of: dict, kept_by_target: bool) -> GroupFight:
        """What the group rules read of the fight (group_issues): the
        logging player's group, whether Major Courage was on any of it,
        whether Major Breach and Crusher were on any hostile, and for each
        row of the group whether they tank, the Champion Point stars they
        slot with this fight's procs of each, and the Crushing glyph behind
        their Crusher. The effects are the pen/crit tracker's, fixed rules
        the reader's own cannot edit away."""
        start, end = enc.start_time, enc.end_time
        tracker = self.pen_crit_tracker

        def in_group(unit_id) -> bool:
            player = enc.player_of(unit_id)
            return player is not None and bool(player.grouped or player.is_local)

        courage = any(in_group(span[3]) for span in pen_crit.rule_spans(
            tracker, MAJOR_COURAGE, start, end) if span[1] > span[0])
        breach = any(span[1] > span[0] for span in pen_crit.rule_spans(
            tracker, "Major Breach", start, end))
        crusher_spans = [span for span in pen_crit.rule_spans(tracker, "Crusher", start, end)
                         if span[1] > span[0]]
        crushers = {str(enc.record_id(span[5])) for span in crusher_spans if span[5]}
        rows = []
        built = {row.get('unit_id'): row for row in entry.players}
        for player, _damage in players_with_damage:
            row = built.get(player.unit_id)
            if row is None or not (player.grouped or player.is_local):
                continue
            key = str(player.unit_id)
            stars = ({star.name: enc.star_procs.get(star.name, {}).get(player.unit_id, 0)
                      for star in stars_slotted(player.long_term_effects)}
                     if not row.get('no_build') else {})
            applied = key in crushers
            glyphs = pen_crit.crusher_weapons(self._gear_behind_effects(player)) if applied else []
            rows.append(GroupMember(
                key, bool(tank_of.get(key)), stars,
                # strongest first: an Infused glyph, or Torug's Pact on a
                # glyph of another trait, clears the player
                crusher_value=glyphs[0]["value"] if glyphs else None,
                crusher_applied=applied,
                # 'Precise Ice Staff, front bar': the label, its bar
                # not in brackets, since the finding puts it in some
                crusher_from=(glyphs[0]["label"].replace(" (", ", ").replace(")", "")
                              if glyphs else ""),
                # A tank's own Crusher finding, already on their row (the
                # tank rules run first), says it for the group when the
                # group's would name only such tanks (the maintainer's decision)
                crusher_said=tank_says_crusher(row)))
        # Crusher from no named source, or from a unit no row of the group
        # stands for, whose glyph is not read: the Infused question stays open
        judged = {row.key for row in rows}
        crusher_unread = any(not span[5] or str(enc.record_id(span[5])) not in judged
                             for span in crusher_spans)
        return GroupFight(members, duration, str(entry.zone_id or ""), bool(entry.is_vet),
                          enc.boss_damage > 0, kept_by_target, courage, breach,
                          bool(crusher_spans), tuple(rows), crusher_unread)

    def _second_source_findings(self, entry, enc: 'CombatEncounter', duration: float,
                                players_with_damage) -> None:
        """The rules on a second copy (build_issues, issue #172): the
        fight's full wearers of each group buff set, with each one's
        credited share of the other players' time, and the holders of each
        Champion Point star, with their procs, are noted for the session;
        then each wearer's or holder's findings join their row. A row
        without a build (no_build) is neither counted nor judged."""
        rows = {row.get('unit_id'): row for row in entry.players}
        wearers: dict[str, list[tuple[str, str]]] = defaultdict(list)
        holders: dict[str, list[tuple[str, str]]] = defaultdict(list)
        judged = []
        for player, _damage in players_with_damage:
            row = rows.get(player.unit_id)
            if row is None or row.get('no_build'):
                continue
            key = self._scribing_player_key(player.unit_id)
            worn = group_buff_sets_worn(player.gear)
            slotted = stars_slotted(player.long_term_effects)
            for group_set in worn:
                wearers[group_set.name].append((player.unit_id, key))
            for star in slotted:
                holders[star.name].append((player.unit_id, key))
            if worn or slotted:
                judged.append((row, key))
        group_buffs = {}
        if any(len(worn_by) >= 2 for worn_by in wearers.values()):
            def player_id(unit_id):
                player = enc.player_of(unit_id)
                return player.unit_id if player is not None else None
            credited = self.group_buff_credit.credited(
                enc.start_time, enc.end_time, player_id, group_of=GROUP_BUFF_SET_OF_EFFECT.get)
            # The receivers are the group, not every player the zone added
            # (a city, Cyrodiil, a world boss), each for the part of the
            # fight they were there (presence.py)
            present = {}
            for player in self._players_there(enc):
                if not (player.grouped or player.is_local):
                    continue
                joined = max(enc.start_time, player.joined_at or enc.start_time)
                left = enc.end_time if player.left_at is None else min(enc.end_time, player.left_at)
                present[player.unit_id] = max(0, left - joined)
            group_buffs = group_buff_shares(wearers, credited, present)
        stars = {name: {key: enc.star_procs.get(name, {}).get(unit_id, 0)
                        for unit_id, key in held_by}
                 for name, held_by in holders.items() if len(held_by) >= 2}
        self.build_issues.note_second_sources(enc.start_time, duration, group_buffs, stars)
        for row, key in judged:
            findings = self.build_issues.second_source_findings(enc.start_time, key)
            if findings:
                row['build_issues'] = list(row.get('build_issues') or []) + findings

    def _companion_rows(self, enc: 'CombatEncounter', ability_name, ability_icon,
                        duration: float) -> dict[str, list[dict]]:
        """The fight's companion rows by owner unit id (companions.py): every
        companion that was out during the fight or dealt damage, healed or
        died in it. A row has the keys a player's row has that make sense
        for a companion (the dps figures and shares, the damage window's
        data, health, healing, the bar of skills it cast this session with
        this fight's casts of each, the casts and cpm over the fight) and
        'companion': True, 'owner_unit_id', 'level' and 'ultimates', its
        ultimate's casts this fight: {'id', 'name', 'at'} with 'at' the
        seconds into the fight of each, [] when it cast none (issue #130)."""
        damage = enc.damage
        rows: dict[str, list[dict]] = {}
        total = enc.total_damage
        for key, record in enc.companions.items():
            if not enc.companion_fought(key) and not self._companion_out(enc, record):
                continue
            dealt = enc.player_damage.get(key, 0)
            boss = enc.player_boss_damage.get(key, 0)
            figures = damage.player(key)
            skills = self.companion_casts.get(
                (self._scribing_player_key(record.owner_unit_id), record.monster_id), [])
            slots = [self._ability_slot(ability_id) for ability_id in companions.bar_order(skills)]
            for slot in slots:
                if slot['id'] in companions.ULTIMATES:
                    slot['ultimate'] = True
            # This fight's casts, under each skill of the bar, and the
            # ultimate's with their times (casts.py); a proc stays counted
            # when it is of a skill on the bar
            slotted = casts.on_bars(self.casts.procs_of(key), (slots,), ability_name)
            cast_counts = self.casts.fight_counts(key, enc.start_time, enc.end_time, slotted)
            casts.mark_slot_casts(cast_counts, (slots,), ability_name)
            ultimates: dict[str, dict] = {}
            for at, ability_id in self.casts.fight_times(key, enc.start_time, enc.end_time,
                                                         companions.ULTIMATES, slotted):
                ultimate = ultimates.setdefault(ability_id, {
                    'id': ability_id, 'name': ability_name(ability_id), 'at': []})
                ultimate['at'].append(round((at - enc.start_time) / 1000.0, 1))
            rows.setdefault(record.owner_unit_id, []).append({
                'companion': True,
                'owner_unit_id': record.owner_unit_id,
                'role': companions.ROLE,
                'name': record.name,
                'character': '',
                'level': record.level,
                'class_abbr': f"lvl {record.level}" if record.level else '',
                'class_name': f"level {record.level}" if record.level else '',
                'dps': figures.dps(),
                'boss_dps': figures.boss_dps(),
                'dmg_pct': (dealt / total * 100) if total > 0 else 0,
                'boss_pct': (boss / enc.boss_damage * 100) if enc.boss_damage > 0 else 0,
                'damage': enc.damage_snapshot(key, figures, ability_name, ability_icon,
                                              self._resolve_timeline_name),
                'h': record.max_health, 'm': 0, 's': 0,
                'healing': enc.player_healing.get(key, 0),
                'deaths': enc.companion_deaths.get(key, 0),
                'unit_id': key,
                'front_bar_slots': slots,
                'front_bar': [slot['name'] for slot in slots],
                'back_bar_slots': [], 'back_bar': [],
                'sets': [], 'all_sets': [], 'skill_lines': [], 'class_lines': [],
                'masteries': [], 'taunts': [], 'build_issues': [],
                'casts': casts.cast_summary(cast_counts, duration,
                                            kinds=casts.COMPANION_EXTRA_KINDS),
                'ultimates': list(ultimates.values()),
            })
        return rows

    @staticmethod
    def _trial_dummies(enc: 'CombatEncounter', units: dict) -> list[str]:
        """The fight's units that are the Trial dummy, by name
        (pen_crit.TRIAL_DUMMY_NAME): it keeps a trial group's debuffs on
        itself, Major Breach among them, from its spawn."""
        return [uid for uid in units
                if uid in enc.enemies and enc.enemies[uid].name == pen_crit.TRIAL_DUMMY_NAME]

    def _told_bar(self, player: PlayerInfo) -> str | None:
        """The bar an Oakensoul Ring wearer uses, None until a cast has told
        it (build_issues.BuildIssueTracker.oakensoul_bar)."""
        return self.build_issues.oakensoul_bar(
            player.character_id or self._scribing_player_key(player.unit_id))

    def _gear_behind_effects(self, player: PlayerInfo) -> dict:
        """The gear that what the player puts on an enemy can be from:
        under Oakensoul Ring not the weapons of the bar they never use
        (issue #585). Until a cast has told the bar it may be either one's.
        Their own penetration and critical damage have to be of one bar, and
        take the front one until then; to drop the back bar's glyph here
        too would lose the source of a Crusher the log has."""
        bar = self._told_bar(player)
        return build_in_use(player.gear, None, None, bar)[0] if bar else player.gear

    def _pen_crit_fields(self, entry: FightHistoryEntry, enc: 'CombatEncounter') -> None:
        """Set entry.pen_crit and each player's 'pen_crit' (pen_crit.py): the
        player's own rows from their PLAYER_INFO line, the fight's debuffs
        on the bosses with uptime and casters, each player's buffs, and the
        damage-weighted histograms the build window reads against the cap.
        The zone's kind (pen_crit.zone_kind) sets the target's armour: a
        solo dungeon by its zone id, instanced content when the difficulty
        is NORMAL or VETERAN, a trial dummy's own debuffs seen in this zone,
        or the fight against the Trial dummy by name, whose permanent
        debuffs are then credited in full (pen_crit.TRIAL_DUMMY_DEBUFFS)."""
        zone = pen_crit.zone_kind(self.current_zone_id, self.current_difficulty)
        damage = enc.damage
        # A companion's row has no build to read and no buffs of its own to
        # weigh (companions.py): its damage is in the group's buckets only
        player_buckets = {p['unit_id']: damage.player(p['unit_id']).target_buckets
                          for p in entry.players if not p.get('companion')}
        units = enc.fight_units()
        # The Trial dummy keeps a trial group's debuffs on itself from its
        # spawn; a session begun later never sees them applied (pen_crit)
        permanent = {uid: list(pen_crit.TRIAL_DUMMY_DEBUFFS) for uid in self._trial_dummies(enc, units)}

        def gear_of(unit_id: str):
            player = enc.player_of(unit_id)
            return self._gear_behind_effects(player) if player is not None else {}

        def build_of(player_id: str):
            player = enc.players.get(player_id)
            return self._gear_behind_effects(player) if player is not None else {}

        try:
            # Each player's own rows first: the buffs their sets give at all
            # times are credited for the whole fight by the group part
            own_rows = {}
            for row in entry.players:
                player = enc.players.get(row['unit_id'])
                if player is not None:
                    own_rows[row['unit_id']] = pen_crit.player_rows(
                        player.gear, player.long_term_effects,
                        player.front_bar_abilities, player.back_bar_abilities,
                        # Oakensoul Ring keeps its wearer on one (issue #585)
                        only_bar=only_bar(player.gear, self._told_bar(player)))
            group, per_player = pen_crit.fight_fields(
                self.pen_crit_tracker, enc.start_time, enc.end_time, units,
                damage.target_buckets, player_buckets, self._resolve_timeline_name,
                gear_of, zone, self._dummy_seen or bool(permanent),
                always_on={uid: own["gives"] for uid, own in own_rows.items() if own.get("gives")},
                permanent_debuffs=permanent, game_version=self.game_version,
                record_of=enc.record_id, hit_ms=entry.boss_hit_window, build_of=build_of)
        except Exception:  # a figure must never cost the fight entry
            return
        entry.pen_crit = group
        for row in entry.players:
            own = own_rows.get(row['unit_id'])
            if own is None:
                continue
            own.update(per_player.get(row['unit_id'], {}))
            row['pen_crit'] = own
        self._credit_fields(entry, enc, units, permanent)

    def _credit_fields(self, entry: FightHistoryEntry, enc: 'CombatEncounter', units: dict[str, tuple],
                       permanent: dict[str, list[str]]) -> None:
        """Set entry.credit and each player's 'credit' (credit.fight_fields),
        from their 'pen_crit' and what the same tracker followed. A pet's
        debuff is its owner's. A companion's is nobody's: its hits have a row
        of their own and no role. Each source gets its ability's 'icon', as
        the rows of damage and healing have: only the log names it."""

        def caster_of(unit_id: str) -> str | None:
            player = enc.player_of(unit_id)
            if player is not None:
                return player.unit_id
            unit = enc.enemies.get(unit_id)
            if enc.companion_key(unit_id) is not None or (unit is not None and unit.is_companion):
                return None
            owner = enc.pet_ownership.get(unit_id)
            if owner is not None:
                return enc.record_id(owner)
            # A pet that is gone, whose debuff may run on
            return unit.owner_player.unit_id if unit is not None and unit.owner_player is not None else None

        def cast_of(player_id: str, track_id: str) -> tuple[str, str] | None:
            ability_id = self.casts.ability_of(player_id, track_id)
            name = ability_id and (self.ability_cache.get(ability_id) or self.log_parser.get_ability_name(ability_id))
            return (ability_id, name) if name else None

        players = {}
        try:
            builds = {uid: self._gear_behind_effects(player) for uid, player in enc.players.items()}
            # What each player's own glyph makes of Crusher (issue #640)
            glyphs = {uid: pen_crit.crusher_weapons(gear) for uid, gear in builds.items()}
            # Who wears a set whose buff gives its wearer nothing, and whose
            # gear the log gives at all (issue #695)
            set_wearers = {name: [uid for uid, gear in builds.items() if pen_crit.wears_the_set(name, gear)]
                           for name in pen_crit.NOT_FOR_WEARERS}
            geared = {uid for uid, gear in builds.items() if gear}
            entry.credit, players = credit.fight_fields(
                self.pen_crit_tracker, entry.players,
                {unit: info[2] for unit, info in units.items() if info[0] == 'boss'},
                enc.damage, entry.pen_crit, enc.record_id, caster_of, cast_of, self.game_version, permanent,
                {uid: its[0]["value"] for uid, its in glyphs.items() if its}, set_wearers, geared)
            for figures in players.values():
                for source in figures['sources']:
                    source['icon'] = self.ability_icons.get(source['ability_id'], '')
        except Exception:  # a figure must never cost the fight entry
            entry.credit = None
        for row in entry.players:
            row['credit'] = players.get(row['unit_id'])

    def _update_player_session(self, unit_id: str, name: str, handle: str, equipped_abilities: List[str] = None, gear_data: List = None, class_id: str = None, champion_points: int = 0, long_term_effects: List[str] = None, masteries: List[str] = None):
        """Update or create a player session with their current data."""
        if not handle or handle == "" or not name or name == "":
            return
            
        # Clean up handle and name (remove quotes if present)
        clean_handle = handle.strip('"') if handle else ""
        clean_name = name.strip('"') if name else ""
        if not clean_handle or not clean_name:
            return
            
        # Create composite key for character-specific sessions
        session_key = f"{clean_handle}+{clean_name}"
        
        # Update unit ID mapping
        self.unit_id_to_handle[unit_id] = clean_handle
        
        # Update or create session data
        if session_key not in self.player_sessions:
            self.player_sessions[session_key] = {
                'unit_id': unit_id,
                'name': clean_name,
                'class_id': class_id,
                'champion_points': champion_points,
                'equipped_abilities': equipped_abilities or [],
                'gear_data': gear_data or [],
                'long_term_effects': long_term_effects or [],
                'masteries': list(masteries or []),
                'last_seen': 0
            }
        else:
            # Update existing session
            self.player_sessions[session_key]['unit_id'] = unit_id
            self.player_sessions[session_key]['name'] = clean_name
            if class_id:
                self.player_sessions[session_key]['class_id'] = class_id
            if champion_points > 0:
                self.player_sessions[session_key]['champion_points'] = champion_points
            if equipped_abilities:
                self.player_sessions[session_key]['equipped_abilities'] = equipped_abilities
            if gear_data:
                self.player_sessions[session_key]['gear_data'] = gear_data
            if long_term_effects:
                self.player_sessions[session_key]['long_term_effects'] = long_term_effects
            if masteries:
                known = self.player_sessions[session_key].setdefault('masteries', [])
                known.extend(name for name in masteries if name not in known)
            self.player_sessions[session_key]['last_seen'] = 0

    def _get_player_from_session(self, unit_id: str, name: str, handle: str) -> Optional[PlayerInfo]:
        """Get player info from session data if available."""
        if not handle or not name:
            return None
            
        # Clean up handle and name (remove quotes if present)
        clean_handle = handle.strip('"') if handle else ""
        clean_name = name.strip('"') if name else ""
        if not clean_handle or not clean_name:
            return None
            
        # Create composite key for character-specific sessions
        session_key = f"{clean_handle}+{clean_name}"
        
        if session_key not in self.player_sessions:
            return None
            
        session_data = self.player_sessions[session_key]
        
        # Create PlayerInfo from session data
        player = PlayerInfo(unit_id, clean_name, clean_handle, session_data.get('class_id'))
        player.champion_points = session_data.get('champion_points', 0)
        player.equipped_abilities = session_data['equipped_abilities']
        player.set_gear(session_data['gear_data'])
        player.long_term_effects = list(session_data.get('long_term_effects') or [])
        player.masteries_seen = list(session_data.get('masteries') or [])

        return player

    def _restore_player_from_session(self, unit_id: str, name: str, handle: str):
        """Restore a player from session data when they come back online."""
        if not self.current_encounter:
            return

        # Get session data
        player = self._get_player_from_session(unit_id, name, handle)
        if not player:
            return

        # Update session with current unit_id
        self._update_player_session(unit_id, name, handle, player.equipped_abilities,
                                    self.player_sessions[f"{handle}+{name}"]['gear_data'], player.class_id,
                                    long_term_effects=player.long_term_effects, masteries=player.masteries_seen)

        # Add player to current encounter with session data
        self.current_encounter.players[unit_id] = player

    def _cleanup_offline_players(self):
        """Clean up session data for players who are no longer in the current encounter."""
        if not self.current_encounter:
            return
            
        current_unit_ids = set(self.current_encounter.players.keys())
        
        # Find handles for players no longer in current encounter
        offline_handles = []
        for handle, session_data in self.player_sessions.items():
            if session_data['unit_id'] not in current_unit_ids:
                offline_handles.append(handle)
        
        # Remove offline players from unit_id mapping but keep session data
        for handle in offline_handles:
            if handle in self.player_sessions:
                old_unit_id = self.player_sessions[handle]['unit_id']
                if old_unit_id in self.unit_id_to_handle:
                    del self.unit_id_to_handle[old_unit_id]

    def _handle_endless_dungeon_begin(self, entry: ESOLogEntry):
        """ENDLESS_DUNGEON_BEGIN: an Infinite Archive run starts, keyed by
        its start time (archive_run)."""
        # ENDLESS_DUNGEON_BEGIN format: timestamp,ENDLESS_DUNGEON_BEGIN,id,startTimeMS,unknownBoolean
        if len(entry.fields) >= 2:
            # Whether the run starts at this line, by its start against the
            # session's clock: a session read twice begins its run twice
            now = archive_run.begins_now(entry.fields[1], self.session_epoch_ms, entry.timestamp)
            self.archive_runs.begin(entry.fields[1], entry.timestamp, now)
            self.transformations.clear()

    def _handle_endless_dungeon_stage_end(self, entry: ESOLogEntry):
        """ENDLESS_DUNGEON_STAGE_END: a stage of the run is done, which the
        arc, cycle and stage of its later fights count from (archive_run)."""
        # ENDLESS_DUNGEON_STAGE_END format: timestamp,ENDLESS_DUNGEON_STAGE_END,id,dungeonBeginStartTimeMS
        if len(entry.fields) >= 2:
            # The map it ended on, which says whether a boss's stage did
            texture = self._maps[-1][1].texture if self._maps else None
            followed = self.archive_runs.run
            self.archive_runs.stage_end(entry.fields[1], entry.timestamp,
                                        archive_run.boss_of_map(texture))
            self.transformations.run_named(followed, self.archive_runs.run)

    def _handle_endless_dungeon_end(self, entry: ESOLogEntry):
        """ENDLESS_DUNGEON_END: the run is over, and a fight after it is in
        none (archive_run). Its score and length are not kept yet (issue
        #454)."""
        # ENDLESS_DUNGEON_END format: timestamp,ENDLESS_DUNGEON_END,id,durationMS,finalScore,unknownBoolean
        self.archive_runs.end(entry.timestamp)
        self.transformations.clear()

    def _handle_endless_dungeon_init(self, entry: ESOLogEntry):
        """ENDLESS_DUNGEON_INIT: which run the Archive is in on entering
        it, none or the start of the one in progress, so that a run left
        does not give its place to another's fights (archive_run)."""
        # ENDLESS_DUNGEON_INIT format: timestamp,ENDLESS_DUNGEON_INIT,id,startTimeMS,unknownBoolean
        if len(entry.fields) >= 2:
            followed = self.archive_runs.run
            self.archive_runs.init(entry.fields[1])
            self.transformations.run_named(followed, self.archive_runs.run)

    def _handle_endless_dungeon_buff_added(self, entry: ESOLogEntry):
        """ENDLESS_DUNGEON_BUFF_ADDED: the logging player picked a Verse or
        a Vision. A fight takes them from its PLAYER_INFO lines, which have
        everybody's; a transformation is in this line alone
        (verses_visions)."""
        # ENDLESS_DUNGEON_BUFF_ADDED format: timestamp,ENDLESS_DUNGEON_BUFF_ADDED,id,abilityId
        if len(entry.fields) >= 2:
            self.transformations.added(entry.fields[1])

    def _handle_endless_dungeon_buff_removed(self, entry: ESOLogEntry):
        """ENDLESS_DUNGEON_BUFF_REMOVED: a Verse of the logging player's
        ended with its stage (verses_visions)."""
        # ENDLESS_DUNGEON_BUFF_REMOVED format: timestamp,ENDLESS_DUNGEON_BUFF_REMOVED,id,abilityId
        if len(entry.fields) >= 2:
            self.transformations.removed(entry.fields[1])


def find_session_start_offset(log_file: Path, end: int, lookback_bytes: int) -> Optional[int]:
    """Byte offset of the most recent BEGIN_LOG line before *end* in
    *log_file*, searching back at most *lookback_bytes*; None if none."""
    chunk_size = 1024 * 1024
    scanned = 0
    pos = end
    carry = b''
    with open(log_file, 'rb') as f:
        while pos > 0 and scanned < lookback_bytes:
            start = max(0, pos - chunk_size)
            f.seek(start)
            chunk = f.read(pos - start) + carry
            idx = chunk.rfind(b',BEGIN_LOG,')
            if idx != -1:
                newline = chunk.rfind(b'\n', 0, idx)
                if newline != -1 or start == 0:
                    return start + newline + 1
                # The line's time field is in the chunk before, which the
                # carry brings the marker into
            carry = chunk[:64]
            scanned += pos - start
            pos = start
    return None


class LogSplitter:
    """Handles automatic splitting of encounter logs into individual encounter files.

    Design: a file for each instance of a session. Logging left on from one
    place to the next makes one session of them all, and up to 0.86.0 it was
    one file: on 2026-12-30 a normal Oathsworn Pit and a veteran Moon Hunter
    Keep were in the ``...-Sunspire-vet.log`` of the trial after them. The
    session now gets its next file at the first fight in a dungeon, trial or
    arena (a zone with a difficulty, INSTANCES) when the file has fights and
    none of them was there, and that file begins with the first ZONE_CHANGED
    into it since the fight before (_begin_next_part). So:

    - leaving a trial and coming back stays in its file, a new instance of
      it after a reset as well, and so does the way there and back before
      its first fight (on 2026-12-30 the group waited in Sunspire for 20
      minutes and left it again before they began);
    - what follows a run, the way to the next one and any fights out there,
      stays with the run it follows;
    - an instance only looked into cuts nothing: its lines stay with the run
      before. Combat there does cut, also combat that meets no enemy, which
      the app does not list (_note_enemy_met): that is known only at its end.
      Each of the 55 files below lists a fight.

    Which of these it is shows only at that fight, so the lines from the way
    in up to it are written to the file at hand and moved when it comes: to
    the next file first, and only then out of this one, which gets back the
    time of its last line of its own (the recent splits and split retention
    go by it). The first version closed the file at the ZONE_CHANGED (the
    review of PR #621): a look into a dungeon in the middle of a trial made
    two files of the trial, and a next file that could not be made left the
    whole next instance in none.

    Of the 445 splits of 12 January to 30 December 2026 this cuts 25 into 55
    files; the other 420 are the files they were, and every line of all of
    them is in one. No session of them went back to an instance after another
    one, which makes a second file of it (``-1``).

    Each file is a log of its own. The game defines an ability once a
    session, before its first use (ABILITY_INFO, EFFECT_INFO), so the bare
    lines from the cut on would not say what they are about: in the Sunspire
    part of that session 834 abilities, in 586,685 uses, were defined before
    it. A later file therefore opens with the session's BEGIN_LOG line and
    every definition written so far, as they stand in the log and in its
    order, then the lines from the ZONE_CHANGED on; 13 ids of that session
    were defined twice with different text, so a definition is kept by its
    line and not by its id. The game adds every unit again after a
    ZONE_CHANGED and writes PLAYER_INFO anew, so nothing else is carried.
    All the times count from the one BEGIN_LOG, so no line is changed, and
    all the files of a session carry its stamp in their names. Which of them
    holds a fight is told by where each begins (session_splits).

    Read alone, the 55 files give the 1,060 fights of the 25 whole splits
    (2026-12-30), with the same damage, healing, deaths and times. What they
    can lack is what the engine learns over a session, in 306 of the fights,
    nearly all of it one thing: the game writes a scribed skill's scripts
    once a session, tied to a player only by the PLAYER_INFO right after
    them (scribing), so in a later file a player from an earlier one has the
    scripts written for the skill as options, not their own. Carrying the
    tie would take PLAYER_INFO lines of units that are not there. The rest
    follows from that or was seen in the earlier instance only: a Class
    Mastery (5 fights), a werewolf's skill (5), what a buff's giver is
    credited with (4), and a build issue (1), since some are judged over the
    session, as a set that never fired is (build_issues.BuildIssueTracker).
    Anonymous members are lettered from a again, as in a session of its own
    (anon_names). A live fight has the whole session behind it and lacks
    nothing.

    Whether to cut depends on the session's lines alone, so a session met
    again is cut in the same places. The exceptions leave that instance in
    the file at hand: one on disk that goes on past its first fight (an older
    version's, which had the session in one file) is still being caught up
    with; one that kept its temporary name has the next one's; and where the
    next one cannot be made, or this one not be written or cut just then, no
    line is lost by going on.

    Continued rather than copied (issue #85).
    A session's split is named at its first BEGIN_COMBAT from the BEGIN_LOG
    stamp and the zone, so a session split again meets its own file at the
    rename (the file of its stamp that begins with its lines, whatever zone
    it is named for by then, see below). Until 0.18.0 the two were compared
    by whole-file MD5, which can never match there (the temp file holds the
    lines up to that BEGIN_COMBAT, the file on disk the whole session), so
    the session was written out again under the next ``-N``: 513 of the 899 files in the maintainer's
    split folder were byte-identical copies, 512 of them written by the
    pre-GUI tool's ``--read-all-then-tail`` between January and April 2026,
    which re-split the whole log at every start. Now the file on disk is the
    same session when it begins with the temp file's bytes; the temp file is
    dropped and the existing file is continued: incoming lines are counted
    and skipped until the count reaches the file's size and the file's last
    line has gone past, then appended, so a split cut short by a restart,
    a crash or a Settings save (which rebuilds the monitor) is completed
    rather than left truncated, and a split already complete gains nothing.
    A file that ends mid-line (a crash) is trimmed to its last whole line
    first. Only a file whose head differs is a different session of the same
    second and gets the suffix. At the session's end a copy that still
    matches another file of the same stamp byte for byte is removed; a
    continued file never is. Two instances of the app on one split folder
    (the installed app beside a launch from the source tree, which wrote
    the one copy of 2026-10-25) would append to one file from two sides, so
    the splitter takes a lock file in the folder, ``.esolog-tail-split.lock``
    with its process id, and a second instance that finds it held by a live
    process writes no splits at all and says so. Every line of the session
    is written, the ones the parser rejects included (an END_CAST with a
    cancel reason, an OBJECT unit), so a split is the session's bytes; the
    older splits are a few hundred bytes to 57 KB short of that, which the
    continuation tolerates.

    The zone in the name is the one that holds most of the session's
    combat: the hits (COMBAT_EVENT lines) between BEGIN_COMBAT and
    END_COMBAT, a zone's visits added up and its difficulties kept apart,
    the first met on a tie. The name is judged as each fight ends and at the
    session's end, and the file renamed when another zone has taken the
    lead. Up to 0.55.0 the first fight's zone named it for good. Logging
    left on from one place to the next makes one session of them, so an
    Ossein Cage run of 2026-12-13, 98% of its file, sat in
    ``...-Alik'r-Desert.log``, after six open-world fights. Of the 436
    splits of 12 January to 13 December 2026, 24 hold combat in more than
    one zone, and 15 of those were named for one with less of it than
    another; by this rule each of the 15 is renamed once, the other 421
    never. The name follows as fights end, not at the session's end
    alone, because the result strip offers the split's path as a trial ends,
    with logging still on. Since the session is cut at each instance, the
    name can only change for open-world fights after a run, or among those
    of a file without one. While a file on disk is being caught up with, its name
    stands: the lines replayed so far are only the session's beginning, and
    would give the first fight's zone its name back. A name already taken,
    or a file another program holds open (Windows refuses the rename), also
    leaves the name as it is, to be tried again as the next fight ends. A
    name the splitter would not have given (the file renamed by hand) is
    never changed.

    A file has to be closed to be renamed, so a rename must lose no line.
    What is written so far goes to the disk before the close, and a disk
    that refuses it is reported with the file left open and its name as it
    was. Should the file not open again, there or when the session is met
    again and its file on disk is taken over, the lines to come are held
    (HELD_LINES at most) and written once it does, tried at each flush and
    each fight's end; past that the file ends whole at the rename, and the
    session's next replay adds the rest.
    """

    # ESO writes CRLF line endings; split files keep them on every OS
    # (text mode alone would give LF on Linux)
    NEWLINE = '\r\n'
    LOCK_NAME = '.esolog-tail-split.lock'
    # Catch-up tolerance for a split written by an older version, which left
    # out the lines the parser rejected: 0.2% of the file, 64 KB at least
    CATCH_UP_SLACK = 65536
    CATCH_UP_SLACK_SHARE = 0.002
    # Lines kept for a renamed split that does not open again: about 35 MB
    HELD_LINES = 200_000
    # How much of two files is compared to know one for a copy of the other
    # (_free_name): past the definitions a later file opens with, 384 KB of
    # them by the end of the longest session measured
    HEAD_BYTES = 4 << 20
    # The difficulties of an instance; everywhere else says NONE, a solo
    # dungeon included
    INSTANCES = frozenset({'NORMAL', 'VETERAN'})

    def __init__(self, log_file: Path, split_dir: Optional[Path] = None):
        self.log_file = log_file
        self.split_dir = split_dir or log_file.parent  # Use custom dir or same as log file
        self.current_split_file = None
        self.current_split_path = None
        self.current_encounter_info = None
        self.split_files = []  # Track all created split files
        self.file_handle = None  # File handle for current split file
        
        # Zone tracking for combat-based naming
        self.pending_begin_log = None  # Store BEGIN_LOG entry until combat starts
        self.current_zone = None  # Track current zone as we go through the log
        self.current_difficulty = None  # Track current difficulty
        self.combat_started = False  # Track if combat has started
        self.temp_file_path = None  # Temporary file path before rename
        self.final_file_path = None  # Final file path after rename
        # Why a session's split kept its -temp.log name, until a split is
        # named again (_keep_temp_name, issue #489)
        self.name_error: str | None = None
        self._conflict_error = None  # why _handle_rename_conflict failed

        # Combat tracking for auto-cleanup
        self.combat_event_count = 0  # Count of combat events in current encounter

        # The session's hits in combat by (zone, difficulty), in the order
        # first fought in, for the split's name (see the class docstring)
        self._zone_hits = {}
        self._in_combat = False
        # The lines held for a split that did not open again after a rename
        self._held = None
        # What the session's next file opens with: its BEGIN_LOG line and the
        # definitions since (note_session_line)
        self._session_lines = []
        # The instances entered since the last fight that have none of the
        # file's fights, by (zone, difficulty): the first ZONE_CHANGED line
        # into each, how many of _session_lines came before it, and when the
        # file was last written to until then
        self._entered: dict[tuple[str, str], tuple[str, int, int | None]] = {}

        # Deduplication: skip flag for encounters already on disk
        self.skip_current = False
        # Index of existing split files: prefix → set of file sizes (the
        # zipped ones are only known this way, see _scan_existing_splits)
        self.existing_splits = {}
        # The session's file on disk was continued rather than written
        # again (see the class docstring): never removed as a copy
        self.continued = False
        # While catching up to a continued file: bytes of it still to pass,
        # its last line, and the slack a split by an older version gets
        self._catch_up = None
        # Another instance of the app holds this folder's lock: write nothing
        self.disabled = False
        self._lock_path = None
        # The first failure to create or write the split file, until a line
        # is written again (issue #111): the monitor shows it in the window
        # (a full disk, a removed drive), where it was a diagnostic print
        self.write_error: Optional[str] = None
        # The lines of this session the splitter raised on, and the first's
        # exception and place (note_failure)
        self.lost = 0
        self.first_lost = ""
        self._batch_failed = False  # a write failed since the last flush

        # Ensure split directory exists
        self.split_dir.mkdir(parents=True, exist_ok=True)

        self._acquire_lock()

        # Scan existing splits for deduplication. Should that fail, no
        # splitter is left to give the lock up, and another copy of the app
        # would write no splits either, taking this one to do it
        try:
            self._scan_existing_splits()
        except Exception:
            self.release_lock()
            raise

    # ------------------------------------------------------------- lock --

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        """Whether a process with *pid* is running (a stale lock's is not)."""
        if pid <= 0:
            return False
        if os.name == 'nt':
            import ctypes
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return False
            try:
                code = ctypes.c_ulong()
                if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                    return False
                return code.value == 259  # STILL_ACTIVE
            finally:
                kernel32.CloseHandle(handle)
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def _acquire_lock(self) -> None:
        """Take the folder's lock, or stand down when a live process has it."""
        self._lock_path = self.split_dir / self.LOCK_NAME
        try:
            holder = int(self._lock_path.read_text(encoding='utf-8').strip() or 0)
        except (OSError, ValueError):
            holder = 0
        if holder and holder != os.getpid() and self._pid_alive(holder):
            self.disabled = True
            self.lock_holder = holder
            return
        self.lock_holder = os.getpid()
        try:
            self._lock_path.write_text(str(os.getpid()), encoding='utf-8')
        except OSError:
            pass  # a read-only folder: split anyway, as before

    def release_lock(self) -> None:
        """Give the folder's lock up (the app is closing or the monitor is
        being rebuilt); a lock another process holds is left alone."""
        if self.disabled or not self._lock_path:
            return
        try:
            if int(self._lock_path.read_text(encoding='utf-8').strip() or 0) == os.getpid():
                self._lock_path.unlink()
        except (OSError, ValueError):
            pass
        
    @staticmethod
    def _strip_numeric_suffix(stem: str) -> str:
        """Strip a trailing ``-N`` numeric suffix from a filename stem."""
        return re.sub(r'-\d+$', '', stem)

    def _scan_existing_splits(self):
        """Scan split directory for existing files and build dedup index.

        A split zipped by the retention job (``<stem>.log.zip``, issue #86)
        counts as the split it holds, indexed by the log's own size: the
        zip's size would never match a split written again."""
        try:
            with os.scandir(self.split_dir) as it:
                for entry in it:
                    filename = entry.name
                    zipped = filename.endswith(split_retention.ZIP_SUFFIX)
                    if zipped:
                        stem = filename[:-len(split_retention.ZIP_SUFFIX)]
                    elif filename.endswith('.log') and not filename.endswith('-temp.log'):
                        stem = filename[:-len('.log')]
                    else:
                        continue
                    if not entry.is_file():
                        continue
                    prefix = self._strip_numeric_suffix(stem)
                    try:
                        size = (split_retention.zipped_log_size(Path(entry.path)) if zipped
                                else entry.stat().st_size)
                    except OSError:
                        continue
                    if size is None:
                        continue
                    if prefix not in self.existing_splits:
                        self.existing_splits[prefix] = set()
                    self.existing_splits[prefix].add(size)
        except OSError:
            pass

    def start_encounter(self, begin_log_entry, zone_name: str = "", difficulty: str = ""):
        """Start a new encounter split file."""
        # Close any existing split file
        self.end_encounter()
        self.lost, self.first_lost = 0, ""
        self.skip_current = False
        if self.disabled:
            return  # another instance of the app splits this folder
        
        # Store BEGIN_LOG entry and initialize zone tracking
        self.pending_begin_log = begin_log_entry
        self.current_zone = zone_name if zone_name else ""
        self.current_difficulty = difficulty if difficulty else ""
        self.combat_started = False
        self.combat_event_count = 0  # Reset combat event counter
        self._zone_hits = {}
        self._in_combat = False
        
        # Create temporary file immediately
        self._create_temp_file()
        
        # If we already have zone info, rename immediately
        if zone_name:
            self._rename_to_final()
    
    def _temp_path(self) -> Path:
        """YYMMDDHHMMSS-temp.log, the session's stamp."""
        return self.split_dir / f"{split_retention.session_stamp(self.pending_begin_log.timestamp)}-temp.log"

    def _create_temp_file(self):
        """Create a temporary file immediately for writing."""
        if not self.pending_begin_log:
            return
        self.temp_file_path = self._temp_path()
        try:
            # Open file for writing (create new file)
            handle = open(self.temp_file_path, 'w', encoding='utf-8', newline=self.NEWLINE)
        except Exception as e:
            if self.write_error is None:
                self.write_error = f"could not create {self.temp_file_path}: {e}"
            self.current_split_file = None
            self.current_split_path = None
            self.current_encounter_info = None
            self.file_handle = None
            self.temp_file_path = None
        else:
            self._write_to_temp(handle)

    def _write_to_temp(self, handle) -> None:
        """Go on with *handle*, the session's file under its temporary name."""
        self.file_handle = handle
        self.current_split_file = self.current_split_path = self.temp_file_path
        self.current_encounter_info = {
            'path': self.temp_file_path,
            'start_time': self.pending_begin_log.timestamp,
            'zone_name': self.current_zone,
            'difficulty': self.current_difficulty
        }

    def _rename_to_final(self):
        """Rename the temporary file to the final name based on combat zone."""
        if not self.temp_file_path or not self.file_handle:
            return
            
        # Close the file handle before renaming
        try:
            self.file_handle.close()
            self.file_handle = None
        except Exception:
            pass
        
        # The file on disk that begins as this one, whatever zone it is
        # named for, else the name this zone gives. A file already under that
        # name is looked at no sooner: it can be another part of the session,
        # with this one beside it as -1
        self.final_file_path = (self._session_file()
                                or self._path_for(self.current_zone, self.current_difficulty))

        try:
            # Rename the file. Windows refuses a rename onto an existing
            # file; POSIX replaces it silently, which would clobber the
            # session's split, so the existing file is met the same way on
            # every platform
            if self.final_file_path.exists():
                raise FileExistsError(str(self.final_file_path))
            self.temp_file_path.rename(self.final_file_path)
        except Exception as error:
            # Try to handle rename conflict
            if not self._handle_rename_conflict(self.temp_file_path, self.final_file_path):
                # The conflict's own failure says more than the name taken
                self._keep_temp_name(self._conflict_error or error)
                return
            if self.skip_current:
                # Same content detected — don't reopen existing file
                self.name_error = None
                self.file_handle = None
                return
        self.name_error = None

        # Update tracking
        self.current_split_file = self.final_file_path
        self.current_split_path = self.final_file_path
        self.current_encounter_info['path'] = self.final_file_path
        self.split_files.append(self.final_file_path)

        # Reopen the file for continued writing; a file that will not open
        # is a write error, shown as one, not a failed rename, and its lines
        # are held until it does
        self._held = []
        self._open_again()

    def _keep_temp_name(self, error) -> None:
        """Go on writing the session to its ``-temp.log`` when it cannot be
        named (issue #489), and say why in name_error, which the monitor
        shows in the window as a split warning.

        Until 0.72.0 a failed rename left the file closed and nothing said:
        every later line of the session was dropped from the split, which
        ended at its first fight (#390's reliability review, finding B2, a
        zone with a colon). zone_part now gives every zone a name Windows
        takes, so this is for what is left: a name another program holds,
        a folder that refuses it. The file stays the session's whole log
        under its temp name, final_file_path points at it so the session's
        end keeps it (an orphaned temp file is deleted there), and the name
        is tried again as each fight ends (_name_for_most_combat)."""
        temp = self.temp_file_path
        if not temp.exists():
            # Never made again empty: lines after it would be a split with
            # no BEGIN_LOG. The split stops here, and says so
            self.file_handle = None
            if self.write_error is None:
                self.write_error = f"could not continue the split {self.final_file_path}: {error}"
            return
        self.name_error = (f"could not name {temp.name} as {self.final_file_path.name}, "
                           f"so it keeps its temporary name: {error}")
        self.final_file_path = self.current_split_file = self.current_split_path = temp
        if self.current_encounter_info:
            self.current_encounter_info['path'] = temp
        if temp not in self.split_files:
            self.split_files.append(temp)
        self.file_handle = None
        self._held = []
        self._open_again()

    def _path_for(self, zone: str, difficulty: str) -> Path:
        """The session's split as *zone* names it:
        ``YYMMDDHHMMSS-{Zone-Name with dashes}{-vet or blank}.log``, the
        session's stamp first; the zone as split_retention.zone_part writes
        it, safe on every system."""
        stamp = split_retention.session_stamp(self.pending_begin_log.timestamp)
        suffix = "-vet" if (difficulty or "").upper() == "VETERAN" else ""
        return self.split_dir / f"{stamp}-{split_retention.zone_part(zone)}{suffix}.log"

    def _session_file(self) -> Path | None:
        """The file in the folder that begins with the temp file's lines,
        under any zone's name, the largest if there are several: the session
        met again after its split was named for another zone than its first
        fight's. None when there is none. A file another program holds is
        tried again for half a second; one held longer is passed over, so
        the session is written again beside it, and the copy check at the
        session's end removes the copy. (Not beside a file of several
        instances an older version wrote: each part of the session is
        another file than the whole, and both stay.)"""
        stamp = split_retention.session_stamp(self.pending_begin_log.timestamp)
        try:
            temp_bytes = self.temp_file_path.read_bytes()
        except OSError:
            return None
        found = []
        for split in split_retention.scan_splits(self.split_dir, {stamp}):
            if split.zipped:
                continue
            for attempt in range(6):
                if attempt:
                    time.sleep(0.1)
                try:
                    with open(split.path, 'rb') as existing:
                        head = existing.read(len(temp_bytes) + 65536)
                except OSError:
                    continue
                if self._same_session(temp_bytes, head):
                    found.append((split.size, split.path))
                break
        return max(found)[1] if found else None

    def _name_for_most_combat(self) -> None:
        """Rename the session's split for the zone with the most of its
        combat, if that is no longer the one in its name (see the class
        docstring for the rule and when the name stands)."""
        if not self.final_file_path or not self._zone_hits or self.skip_current or self.disabled:
            return
        if self._catch_up is not None and not self._catch_up['passed_last']:
            return
        path = self._path_for(*max(self._zone_hits, key=self._zone_hits.get))
        kept_temp = self.final_file_path == self.temp_file_path  # _keep_temp_name
        if kept_temp:
            path = self._free_name(path)
        if path is None or path == self.final_file_path or path.exists():
            return
        if not kept_temp and self.final_file_path not in {self._path_for(*zone)
                                                          for zone in self._zone_hits}:
            return  # a name given by hand, or another session's -N
        was_open = self.file_handle is not None
        if not self._written_out():
            return  # a full disk: the file stays open, its lines with it
        try:
            if was_open:
                self.file_handle.close()   # Windows renames no open file
            self.final_file_path.rename(path)
        except OSError:
            pass                           # in use: the name it has
        else:
            if kept_temp:
                self.name_error = None
            self.split_files = [path if p == self.final_file_path else p for p in self.split_files]
            self.final_file_path = self.current_split_file = self.current_split_path = path
            if self.current_encounter_info:
                self.current_encounter_info['path'] = path
        if was_open:
            self.file_handle = None
            self._held = []
            self._open_again()

    def _free_name(self, path: Path) -> Path | None:
        """*path*, or its first -N that no file has: a second visit to an
        instance finds the plain name taken by the first's for good. None
        when a file on the way begins as this one does, the session's own,
        which this is a copy of (_session_file)."""
        plain, number = path, 0
        try:
            with open(self.final_file_path, 'rb') as f:
                head = f.read(self.HEAD_BYTES)
            while path.exists():
                with open(path, 'rb') as f:
                    other = f.read(self.HEAD_BYTES)
                if head.startswith(other) or other.startswith(head):
                    return None
                number += 1
                path = plain.with_name(f"{plain.stem}-{number}{plain.suffix}")
        except OSError:
            return None
        return path

    def _open_again(self) -> None:
        """Open the split a rename closed, and write the lines held since."""
        try:
            self.file_handle = open(self.final_file_path, 'a', encoding='utf-8',
                                    newline=self.NEWLINE)
        except OSError as e:
            if self.write_error is None:
                self.write_error = f"could not write to {self.final_file_path}: {e}"
            return
        held, self._held = self._held, None
        for line in held:
            self.write_log_line(line)

    def _handle_rename_conflict(self, temp_file_path, target_file_path):
        """Handle rename conflicts by comparing content and using suffixes if needed.
        
        Args:
            temp_file_path: Path to the temporary file
            target_file_path: Path to the target file
            
        Returns:
            bool: True if conflict was resolved successfully, False otherwise
            (the reason in _conflict_error)
        """
        self._conflict_error = None
        try:
            # Check if target file exists
            if not target_file_path.exists():
                # No conflict, just rename
                temp_file_path.rename(target_file_path)
                return True

            # The same session when the file on disk begins with what the
            # temp file holds (the lines up to this BEGIN_COMBAT); see the
            # class docstring for why a whole-file hash could never say so
            temp_bytes = temp_file_path.read_bytes()
            with open(target_file_path, 'rb') as existing:
                head = existing.read(len(temp_bytes) + 65536)
            passed = self._same_session(temp_bytes, head)
            if passed:
                # The file on disk is taken over first: one that cannot be
                # (held by a sync or a scanner) leaves the temp file whole,
                # for _keep_temp_name to go on writing (the review of PR
                # #517: removed first, it came back empty and headless)
                self._continue_existing(target_file_path, passed)
                try:
                    temp_file_path.unlink()
                except OSError:
                    pass  # a stray copy of the session's head, not a loss
                return True
            else:
                # Different content - find available suffix
                suffix = 1
                while True:
                    # Create suffixed filename
                    stem = target_file_path.stem
                    suffix_file_path = target_file_path.parent / f"{stem}-{suffix}{target_file_path.suffix}"
                    
                    if not suffix_file_path.exists():
                        # Found available name, rename temp file
                        temp_file_path.rename(suffix_file_path)
                        # Update final_file_path to the suffixed version
                        self.final_file_path = suffix_file_path
                        return True
                    
                    suffix += 1
                    
        except Exception as problem:
            self._conflict_error = problem
            return False
    
    @staticmethod
    def _same_session(temp_bytes: bytes, head: bytes) -> int:
        """Whether a file beginning with *head* holds the session the temp
        file holds: its BEGIN_LOG line is the temp file's, and every whole
        line of its head, taken in order, is a line of the temp file (a
        split by an older version lacks the lines its parser rejected, so
        the temp file may hold lines the head does not, never the other way
        round). Returns the bytes of the head the temp file stands for, 0
        when it is another session."""
        temp_lines = temp_bytes.split(b'\n')
        if temp_lines and temp_lines[-1] == b'':
            temp_lines.pop()
        head_lines = head.split(b'\n')
        head_lines.pop()  # the last piece is cut off, or empty after a newline
        if not temp_lines or not head_lines or head_lines[0] != temp_lines[0]:
            return 0
        passed = 0
        j = 0
        for line in head_lines:
            k = j
            while k < len(temp_lines) and temp_lines[k] != line:
                k += 1
            if k == len(temp_lines):
                # Not among the temp file's remaining lines: the session
                # goes on past its preamble here (the temp file ends before
                # the BEGIN_COMBAT that named it), or this is another session
                return passed if b',BEGIN_COMBAT' in line else 0
            j = k + 1
            passed += len(line) + 1
        # The head ended inside the preamble: a file cut short before combat
        return passed

    def _continue_existing(self, target_file_path, passed: int) -> None:
        """Take the session's file on disk over: trim it to its last whole
        line, and arrange for the lines still to come to be skipped until
        they have passed the file's end (see write_log_line). *passed* is
        how much of it the temp file already stood for."""
        size = target_file_path.stat().st_size
        with open(target_file_path, 'rb') as existing:
            tail = existing.read()[-262144:] if size <= 262144 else self._tail(existing, size)
        if tail and not tail.endswith(b'\n'):
            # A crash mid-line: drop the partial line
            cut = tail.rfind(b'\n') + 1
            dropped = len(tail) - cut
            with open(target_file_path, 'r+b') as existing:
                existing.truncate(size - dropped)
            size -= dropped
            tail = tail[:cut]
        lines = tail.splitlines()
        last_line = lines[-1].decode('utf-8', errors='ignore') if lines else ''
        # A file that ends where the temp file does (cut off before its first
        # fight's lines) has nothing to catch up with: the next line is new
        self._catch_up = None if size <= passed else {
            'remaining': size - passed,
            'slack': max(self.CATCH_UP_SLACK, int(size * self.CATCH_UP_SLACK_SHARE)),
            'last_line': last_line,
            'passed_last': False,
        }
        self.continued = True
        self.skip_current = False
        self.final_file_path = target_file_path

    @staticmethod
    def _tail(handle, size: int, length: int = 262144) -> bytes:
        handle.seek(size - length)
        return handle.read()

    def _catching_up(self, line: str) -> bool:
        """Whether *line* is one the continued file already holds. The
        count of bytes passes the file's end exactly for a split this
        version wrote; a split by an older version is short by the lines it
        left out, so within the slack the file's own last line marks the
        end, and past the slack the rest is appended regardless."""
        state = self._catch_up
        if state is None:
            return False
        if state['passed_last']:
            self._catch_up = None
            return False
        state['remaining'] -= len(line.encode('utf-8', errors='ignore')) + len(self.NEWLINE)
        if state['remaining'] > 0:
            return True  # still inside the file, whichever version wrote it
        # At or past the file's size: the file's last line is met here for a
        # split this version wrote (remaining 0), or a little further on for
        # an older one, whose count ran past because of the lines it lacks
        if line == state['last_line']:
            state['passed_last'] = True  # the next line is new
            return True
        if state['remaining'] <= -state['slack']:
            self._catch_up = None  # the last line never came: append from here
            return False
        return True

    def _is_copy_of_another(self, path) -> bool:
        """Whether *path* repeats another file of its stamp in the folder,
        whatever zone either is named for: the same size and the same bytes,
        a zipped split's by the checksum in the zip. The size alone will not
        do for one: a session's files share its stamp, and an instance's
        whose size is that of another's zipped file is no copy of it to
        remove (PR #621)."""
        stamp = path.name[:12]
        size = path.stat().st_size
        if any(size in sizes for prefix, sizes in self.existing_splits.items()
               if prefix[:12] == stamp):
            # A zipped split (its log size is only known from the index)
            for entry in os.scandir(self.split_dir):
                if (entry.name.endswith(split_retention.ZIP_SUFFIX)
                        and entry.name[:12] == stamp
                        and split_retention.same_log(Path(entry.path), path)):
                    return True
        for entry in os.scandir(self.split_dir):
            if not entry.name.endswith('.log') or entry.name.endswith('-temp.log'):
                continue
            other = Path(entry.path)
            if other == path or other.name[:12] != stamp:
                continue
            try:
                if entry.stat().st_size != size:
                    continue
                with open(path, 'rb') as a, open(other, 'rb') as b:
                    while True:
                        chunk_a, chunk_b = a.read(1 << 20), b.read(1 << 20)
                        if chunk_a != chunk_b:
                            break
                        if not chunk_a:
                            return True
            except OSError:
                continue
        return False

    def write_log_line(self, line: str):
        """Write a log line to the current split file. Not flushed here: a
        flush per line made one OS write per log line (3.3 M for a 573 MB
        session, issue #109); the monitor calls flush() once per batch."""
        if self.skip_current or self.disabled:
            return
        if self._catch_up is not None and self._catching_up(line):
            return  # the continued file holds this line already
        if self._held is not None:
            self._held.append(line)
            if len(self._held) > self.HELD_LINES:
                self._held = None  # no line after a gap: the file ends here
            return
        if self.file_handle:
            try:
                self.file_handle.write(line + '\n')
            except Exception as e:
                self._batch_failed = True
                if self.write_error is None:
                    self.write_error = f"could not write to {self.current_split_path}: {e}"

    def note_failure(self, problem: Exception):
        """A line the splitter could not take (issue #490). With the split
        still open the lines after it are written, and what is missing is
        missing for good, so the warning stays until the next session's
        split; with none open, writing has stopped. The exception's own text
        is not shown: it can hold a name (unread_lines)."""
        if self.file_handle is None:
            if self.write_error is None:
                self.write_error = place(problem)
            return
        self.lost += 1
        self.first_lost = self.first_lost or place(problem)

    def flush(self):
        """Push the lines written so far to the split file: the monitor's
        end of each batch of new lines, so a crash loses at most one poll's
        lines, which are still in the game's log for the split's catch-up
        (_continue_existing) to restore. A batch whose writes and flush all
        went through clears write_error (a full disk usually shows here,
        when the buffer reaches the disk)."""
        if self._held is not None:
            self._open_again()
        failed, self._batch_failed = self._batch_failed, False
        if self.file_handle:
            try:
                self.file_handle.flush()
                if not failed:
                    self.write_error = None
            except Exception as e:
                if self.write_error is None:
                    self.write_error = f"could not write to {self.current_split_path}: {e}"

    def start_combat(self):
        """Mark that combat has started - rename file to current zone, the
        session's next file if one begins with this fight."""
        entered = self._entered.get((self.current_zone, self.current_difficulty))
        if self.combat_started and entered is not None:
            self._begin_next_part(*entered)
        self._entered = {}
        if not self.combat_started:
            self.combat_started = True
            
            # Rename the file to reflect the current zone when combat started
            self._rename_to_final()
        self._in_combat = True
        self._zone_hits.setdefault((self.current_zone, self.current_difficulty), 0)

    def end_combat(self):
        """A fight is over: name the split for the zone with the most combat."""
        self._in_combat = False
        if self._held is not None:
            self._open_again()
        self._name_for_most_combat()

    def increment_combat_events(self):
        """Increment the combat event counter for the current encounter."""
        self.combat_event_count += 1
        if self._in_combat:
            self._zone_hits[(self.current_zone, self.current_difficulty)] += 1
    
    def note_session_line(self, line: str):
        """Keep *line*, the session's BEGIN_LOG or a definition, for the
        files after this one (see the class docstring)."""
        if self.pending_begin_log:
            self._session_lines.append(line)

    def _written_at(self) -> int | None:
        """When the session's file was last written to, in ns."""
        try:
            return self.final_file_path.stat().st_mtime_ns if self.final_file_path else None
        except OSError:
            return None

    def _written_out(self) -> bool:
        """Push the file's lines to the disk before it is closed; False,
        with write_error set, when the disk refuses them, and the file is
        then left open with its lines."""
        if self.file_handle is not None:
            try:
                self.file_handle.flush()
            except OSError as e:
                self._batch_failed = True
                if self.write_error is None:
                    self.write_error = f"could not write to {self.final_file_path}: {e}"
                return False
        return True

    def _begin_next_part(self, zone_line: str, known: int, written: int | None) -> None:
        """Begin the session's next file, at the first fight of an instance
        entered since the last one (*zone_line*, *known*, *written*: its
        _entered): the lines from the ZONE_CHANGED into it go from the end
        of this file to the start of that one, behind what a log needs to be
        read alone (see the class docstring). They are in the next file
        before they leave this one, so where that cannot be made, or this
        one cannot be cut, the session goes on here and no line is lost."""
        old = self.final_file_path
        if not self._session_lines or old is None or old == self.temp_file_path:
            return  # _keep_temp_name: the next file would be written over it
        if self._catch_up is not None and not self._catch_up['passed_last']:
            return  # the file on disk goes on past this fight
        if self._held is not None:
            self._open_again()
        if self.file_handle is None or not self._written_out():
            return
        begin_log, lines, temp = self.pending_begin_log, self._session_lines, self._temp_path()
        zone, difficulty = self.current_zone, self.current_difficulty
        new = None
        try:
            at = self._line_start(old, zone_line)
            if at is None:
                return
            new = open(temp, 'w', encoding='utf-8', newline=self.NEWLINE)
            new.writelines(line + '\n' for line in lines[:known])
            new.flush()
            with open(old, 'rb') as entered:
                entered.seek(at)
                shutil.copyfileobj(entered, new.buffer)
            new.flush()
            self.file_handle.truncate(at)
        except OSError:
            if new is not None:
                with contextlib.suppress(OSError):
                    new.close()
                with contextlib.suppress(OSError):
                    temp.unlink()
            return
        self.temp_file_path = None  # the next file has the name now
        self.end_encounter(written=written)
        self.pending_begin_log, self._session_lines = begin_log, lines
        self.current_zone, self.current_difficulty = zone, difficulty
        self.temp_file_path = temp
        self._write_to_temp(new)

    @classmethod
    def _line_start(cls, path: Path, line: str) -> int | None:
        """Where *line* begins in the file, its last one like it, looked for
        from the end; None when it is not there."""
        token = b'\n' + line.encode('utf-8') + cls.NEWLINE.encode('ascii')
        with open(path, 'rb') as f:
            pos, after = f.seek(0, os.SEEK_END), b''
            while pos > 0:
                size = min(pos, 1 << 20)
                pos -= size
                f.seek(pos)
                data = f.read(size) + after
                at = data.rfind(token)
                if at != -1:
                    return pos + at + 1
                after = data[:len(token) - 1]
        return None

    def handle_zone_change(self, zone_name: str, difficulty: str, line: str | None = None):
        """Handle a zone change - update current zone tracking, and note an
        instance that the session's next file may begin with, should the next
        fight be there (_begin_next_part). Called before *line*, the
        ZONE_CHANGED, is written; without it nothing is noted."""
        zone = (zone_name, difficulty)
        if (line is not None and (difficulty or "").upper() in self.INSTANCES
                and zone not in self._zone_hits and zone not in self._entered):
            self._entered[zone] = (line, len(self._session_lines), self._written_at())

        # Update current zone information
        self.current_zone = zone_name
        self.current_difficulty = difficulty
        # No fight of the 436 splits measured was still open at a zone
        # change; one that is counts for the zone it began in, up to here
        self._in_combat = False
        
        
        # Don't rename here - wait for combat to start
        # The file will be renamed when combat begins
    
    def end_encounter(self, written: int | None = None):
        """End the current encounter and close the split file. *written*: the
        time to leave on it (ns), of its last line of its own, where the
        lines of the next file have been in it since (_begin_next_part)."""
        if self._held is not None:
            self._open_again()
            self._held = None
        # Check if we should delete temp files with no combat or minimal combat
        should_delete_temp = False
        if self.temp_file_path and self.temp_file_path.exists():
            # Delete temp files with no combat or very few combat events (likely incomplete encounters)
            if self.combat_event_count == 0:
                should_delete_temp = True
            elif self.combat_event_count < 5 and not self.combat_started:
                # Delete temp files with very few combat events that never had proper combat start
                should_delete_temp = True
            elif self.temp_file_path.name.endswith('-temp.log') and not self.final_file_path:
                # Delete temp files that were never properly renamed (orphaned temp files)
                should_delete_temp = True
        
        if self.file_handle:
            try:
                self.file_handle.close()
            except Exception:
                pass
        
        # Delete temp file if it should be cleaned up
        if should_delete_temp:
            try:
                self.temp_file_path.unlink()
            except Exception:
                pass
        
        # A session cut off in mid-fight had no END_COMBAT to be named at
        self.file_handle = None
        if not should_delete_temp:
            self._name_for_most_combat()

        if written is not None and self.final_file_path is not None:
            with contextlib.suppress(OSError):
                os.utime(self.final_file_path, ns=(written, written))

        # Dedup check: now that the file is complete, compare against the
        # folder as it is now (another file of the same stamp with the same
        # size and bytes, or a zipped split of that size); a continued file
        # is the session's own and is never the copy
        if (self.final_file_path and not should_delete_temp and not self.skip_current
                and not self.continued):
            try:
                if self.final_file_path.exists() and self._is_copy_of_another(self.final_file_path):
                    self.skip_current = True
                    try:
                        self.final_file_path.unlink()
                    except OSError:
                        pass
            except OSError:
                pass

        # Add newly created file to dedup index
        if self.final_file_path and not self.skip_current:
            try:
                if self.final_file_path.exists():
                    stem = self.final_file_path.stem
                    prefix = self._strip_numeric_suffix(stem)
                    size = self.final_file_path.stat().st_size
                    if prefix not in self.existing_splits:
                        self.existing_splits[prefix] = set()
                    self.existing_splits[prefix].add(size)
            except OSError:
                pass

        # Always clear encounter state, regardless of file handle status
        self.skip_current = False
        self.continued = False
        self._catch_up = None
        self.file_handle = None
        self.current_split_file = None
        self.current_split_path = None
        self.current_encounter_info = None
        self.pending_begin_log = None
        self.current_zone = None
        self.current_difficulty = None
        self.combat_started = False
        self._in_combat = False
        self._zone_hits = {}
        self._session_lines = []
        self._entered = {}
        self.temp_file_path = None
        self.final_file_path = None
        self.combat_event_count = 0
    
    def close_for_waiting(self):
        """Close the current split file when waiting for new events to prevent data loss."""
        if self.file_handle:
            try:
                self.file_handle.close()
                self.file_handle = None
            except Exception:
                pass

    def cleanup(self):
        """Close the current split and give the folder's lock up."""
        self.end_encounter()
        self.release_lock()


class LogFileMonitor:
    """Simple file polling monitor for log file changes."""

    def __init__(self, analyzer: ESOLogAnalyzer, log_file: Path, read_all_then_tail: bool = False, tail_and_split: bool = False, split_dir: Optional[Path] = None):
        self.analyzer = analyzer
        self.log_file = log_file
        self.last_position = 0
        self.read_all_then_tail = read_all_then_tail
        self.tail_and_split = tail_and_split
        self.has_read_all = False
        self.running = False
        self.last_entry_offset_ms = None  # latest line's relative ms, for freshness
        self.log_ended = False  # whether the latest line is END_LOG (issue #635)
        # The log's first line and the last whole line read, as bytes
        # (same_log, back_as_it_was; issue #486)
        self._first_line = None
        self._last_line = None
        self._split_warning = None  # the split failure last reported
        self._unread_warning = None  # the unread lines last reported
        if analyzer.unread.count:
            # Another log read into the same analyzer: the count was the
            # last one's
            analyzer.unread.clear()
            analyzer._notify('on_warning', 'lines', None)
        # Offsets in another file mean nothing in this one (fight_locator),
        # nor does its session: both are this file's once its BEGIN_LOG is
        # read, and a fight of a file whose BEGIN_LOG never is names none
        analyzer.line_offset = None
        analyzer.session_offset = None
        analyzer.session_epoch_ms = None

        # Initialize log splitter if needed
        self.split_start_error: str | None = None  # why it could not start
        self.log_splitter = self._start_splitter(split_dir) if tail_and_split else None
        self._report_split_status()  # before the log has a line, too
        if self.log_splitter is not None and self.log_splitter.disabled:
            # Another instance of the app holds the folder's lock: two
            # splitters would append one session from two sides
            self.analyzer._notify(
                'on_diagnostic',
                f"Split files are being written by another ESO Log Tail (process "
                f"{self.log_splitter.lock_holder}); this one writes none")

        # Initialize position based on mode
        if self.log_file.exists():
            self._first_line = self._read_first_line()
            if read_all_then_tail:
                # Start from the beginning to read everything first
                self.last_position = 0
                self._process_entire_file()
            else:
                # Look back through recent log entries to find zone changes
                self._initialize_zone_history()
                self.last_position = self.log_file.stat().st_size
                # Attaching mid-file: replay the latest session so its
                # fights load into the UI, the roster is known, and a
                # missing split file for the session is created
                self._load_latest_session()
            # Initial freshness snapshot (content-derived; falls back to mtime)
            self._emit_initial_log_status()

    def _start_splitter(self, split_dir: Path | None) -> LogSplitter | None:
        """The splitter; None when it cannot start, and the window then says
        why for as long as this monitor reads (_report_split_status).

        It costs the split logs, never the fights. Up to 0.84.0 what the
        splitter's start raised ended the monitor's: a split folder that
        could not be made, on a drive that is not plugged in or a share that
        is not there (issue #488), or one damaged zip in it (issue #608).
        No fight was listed, and the window said "No log file". The next
        monitor tries again: at the app's next start, when Settings changes
        what the engine reads, and when the log goes away and another comes.
        A log replaced between two polls keeps its monitor (start_over), and
        so this. Of an exception that is not the system's own, only the type
        and place are shown: its text can hold a name (unread_lines)."""
        try:
            return LogSplitter(self.log_file, split_dir=split_dir)
        except OSError as problem:
            self.split_start_error = (f"could not use the folder {split_dir or self.log_file.parent}: "
                                       f"{problem.strerror or problem}")
        except Exception as problem:
            self.split_start_error = place(problem)
        return None

    # Roster/metadata events swept from the current session when attaching
    # mid-file. Combat events are deliberately excluded so no old fights
    # replay; markers include the delimiting commas so they only match the
    # event-type field (checked within the line's leading bytes).
    PREAMBLE_EVENT_MARKERS = (
        b',BEGIN_LOG,', b',ZONE_CHANGED,', b',MAP_CHANGED,', b',TRIAL_INIT,', b',BEGIN_TRIAL,',
        b',UNIT_ADDED,', b',UNIT_CHANGED,', b',PLAYER_INFO,',
        b',ABILITY_INFO,',
        b',ENDLESS_DUNGEON_',  # the start of each of an Archive run's lines
    )
    # Cap the backward search for the session's BEGIN_LOG
    PREAMBLE_LOOKBACK_BYTES = 2 * 1024 * 1024 * 1024

    # The most of a log's first line same_log reads
    FIRST_LINE_BYTES = 512

    def _read_first_line(self) -> bytes | None:
        """The log's first line as it is now, None when the file cannot be
        read or holds no whole line yet."""
        try:
            with open(self.log_file, 'rb') as f:
                line = f.readline(self.FIRST_LINE_BYTES)
        except OSError:
            return None
        return line if line.endswith(b'\n') else None

    def same_log(self) -> bool | None:
        """Whether the file is still the log this monitor has been reading:
        its first line, the BEGIN_LOG of its first session to the
        millisecond, is the one read when the monitor began (issue #486).
        None when that cannot be told now (the file cannot be read for a
        moment, or holds no whole line, as while a sync writes it), and the
        caller changes nothing; False for another log, or when the monitor
        never read a first line.

        Until 0.72.0 a log that went away for a moment (a network or synced
        folder that drops, a rename and back) was attached again with a new
        monitor, which replayed its latest session into the same analyzer,
        and a log cut short was read again from its start: either way every
        fight of the session was listed twice (#390's reliability review,
        finding A2). Now the engine worker goes on where it was when the
        same log is back as it was (back_as_it_was), and otherwise, the
        same log being cut or changed in any way, it restarts as a Settings
        save does: a fresh analyzer reads the log's latest session as it
        is now, and the window replaces its list with it, so no fight is
        listed twice and none written since is passed over, whatever the
        sync did to the file. An attempt to go on from the cut instead
        (the first form of PR #518) had to reason about each way a file
        can be cut and written on again, and its two reviews found seven
        that it got wrong. Another log is read as before."""
        if self._first_line is None:
            return False
        line = self._read_first_line()
        if line is None:
            return None
        return line == self._first_line

    def back_as_it_was(self) -> bool:
        """The same log, at least as long as the position read, with the
        last whole line read still just before that position: a log that
        went away and came back unchanged, to be read on from there."""
        line = self._last_line
        if line is None or self.same_log() is not True:
            return False
        try:
            with open(self.log_file, 'rb') as f:
                if f.seek(0, os.SEEK_END) < self.last_position:
                    return False
                f.seek(self.last_position - len(line))
                return f.read(len(line)) == line
        except OSError:
            return False

    def start_over(self) -> None:
        """Read the file from its start: another log took its place."""
        self.last_position = 0
        self.analyzer.unread.clear()  # the last log's
        self._report_unread()
        self._last_line = None
        self._first_line = None

    def _find_session_start_offset(self, end: int) -> Optional[int]:
        """Byte offset of the most recent BEGIN_LOG line before *end*."""
        return find_session_start_offset(self.log_file, end, self.PREAMBLE_LOOKBACK_BYTES)

    # A session replayed at attach above this size reports its progress
    REPLAY_PROGRESS_BYTES = 8 * 1024 * 1024

    def _session_split_exists(self, session_start: int) -> bool:
        """True when a split file for this session's stamp already exists."""
        if self.log_splitter is None:
            return False
        try:
            with open(self.log_file, 'rb') as f:
                f.seek(session_start)
                line = f.readline().decode('utf-8', errors='ignore')
            parts = line.split(',')
            if len(parts) < 3 or parts[1] != 'BEGIN_LOG':
                return False
            stamp = split_retention.session_stamp(int(parts[2]))
            # A zipped split (issue #86) is the session's split too: missing
            # it here would write the session out again at every start
            split_dir = Path(self.log_splitter.split_dir)
            return (any(split_dir.glob(f"{stamp}*.log"))
                    or any(split_dir.glob(f"{stamp}*{split_retention.ZIP_SUFFIX}")))
        except (OverflowError, OSError, ValueError):
            return False

    def _load_latest_session(self):
        """Replay the log's most recent session up to the attach point.

        Gives a mid-session attach the same state as having run since the
        session began: full roster, this session's fights in history, and
        the session's split file (created only if absent). Best-effort:
        failures leave plain tailing.

        Every session is replayed whole, however large. Until issue #107 one
        over 768 MB got only the roster-only preamble sweep, which is not
        enough: who owns which companion and pet is learned from the rest
        of the session, and fights rebuilt that way differed in every one
        of 18 measured on a Dreadsail Reef split. The sweep is left for a
        session whose BEGIN_LOG is beyond the 2 GB lookback, and for a
        replay that fails.
        """
        try:
            end = self.last_position
            if end <= 0:
                return
            start = self._find_session_start_offset(end)
            if start is None:
                self._backfill_session_preamble()
                return
            # The session's split file, when it exists, is continued by the
            # splitter itself (LogSplitter._handle_rename_conflict), so the
            # replay runs through it like any other lines: a complete split
            # gains nothing, a truncated one its missing tail
            self.analyzer._notify(
                'on_diagnostic',
                f"Loading last session ({(end - start) // (1024 * 1024)} MB)…")
            # The tail goes on after the last whole line read: one the game
            # was writing at the size taken above is read once, whole
            self.last_position = self._process_range(start, end)
            self._report_split_status()
            self._report_unread()
        except Exception as exc:
            _console(f"Latest-session load failed: {exc}")
            try:
                self._backfill_session_preamble()
            except Exception:
                pass

    def _process_range(self, start: int, end: int) -> int:
        """Stream the whole lines that begin in [start, end) through the
        normal processing path, each with its offset (fight_locator), and
        return the offset after the last one: a line without its newline,
        which the game is still writing, is left to the tail. A range over
        REPLAY_PROGRESS_BYTES reports its progress (the window's progress
        bar), about every 1%."""
        total = end - start
        report = total > self.REPLAY_PROGRESS_BYTES
        label = "Loading last session"
        step = max(1, total // 100)
        last = 0
        position = start
        if report:
            self.analyzer._notify('on_parse_progress', label, 0, total)
        try:
            with open(self.log_file, 'rb') as f:
                f.seek(start)
                while position < end:
                    raw = f.readline()
                    if not raw.endswith(b'\n'):
                        break
                    done = position + len(raw) - start
                    if report and done - last >= step:
                        last = done
                        self.analyzer._notify('on_parse_progress', label, min(done, total), total)
                    line = raw.decode('utf-8', errors='ignore').strip()
                    if line:
                        self._process_one_line(line, position)
                    position += len(raw)
                    self._last_line = raw
        finally:
            if self.log_splitter:
                self.log_splitter.flush()
            if report:
                self.analyzer._notify('on_parse_progress', label, total, total)
        return position

    def _backfill_session_preamble(self):
        """Process the current session's roster/metadata up to attach point.

        Best-effort: any failure leaves the monitor tailing normally, just
        without pre-attach roster knowledge (the pre-fix behavior). The
        tail goes on from the first line not whole before the attach point:
        one the game was writing as the log was opened is read once, whole,
        whatever it is (fight_locator).
        """
        try:
            end = self.last_position
            if end <= 0:
                return
            start = self._find_session_start_offset(end)
            aligned = start is not None  # found offsets are line starts
            if start is None:
                # Session began beyond the lookback cap: sweep what we can
                start = max(0, end - self.PREAMBLE_LOOKBACK_BYTES)
            with open(self.log_file, 'rb') as f:
                f.seek(start)
                position = start
                if start > 0 and not aligned:
                    position += len(f.readline())  # sync to a line boundary
                while position < end:
                    raw = f.readline()
                    if not raw.endswith(b'\n') or position + len(raw) > end:
                        break  # being written at the attach: the tail's
                    at, position = position, position + len(raw)
                    head = raw[:40]
                    if not any(marker in head
                               for marker in self.PREAMBLE_EVENT_MARKERS):
                        continue
                    line = raw.decode('utf-8', errors='ignore').strip()
                    try:
                        entry = self.analyzer.log_parser.parse_line(line)
                        if entry is not None:
                            # The session's BEGIN_LOG is among these lines
                            # (fight_locator)
                            self.analyzer.line_offset = at
                            self.analyzer.process_log_entry(entry)
                    except Exception as problem:
                        self.analyzer.unread.note(problem, line)
            self.analyzer.line_offset = None
            self.last_position = position
            self._last_line = None  # not the line before it: cannot tell
            self._report_unread()
        except Exception as exc:
            _console(f"Session preamble backfill failed: {exc}")

    def _emit_initial_log_status(self):
        """Emit a startup freshness snapshot derived from the file itself."""
        from log_freshness import derive_log_freshness, derive_session_epoch_ms
        try:
            status = derive_log_freshness(self.log_file)
        except Exception:
            return
        # The next batch may hold blank lines only, which say nothing of it
        self.log_ended = status.ended
        # Seed the session epoch when attaching mid-file (tail-only mode) so
        # per-batch freshness stays exact without re-scanning the file.
        if self.analyzer.log_start_unix_timestamp is None and status.source == 'exact':
            epoch_ms = derive_session_epoch_ms(self.log_file)
            if epoch_ms is not None:
                self.analyzer.log_start_unix_timestamp = epoch_ms // 1000
        self.analyzer._notify('on_log_status', status)

    def _initialize_zone_history(self):
        """Look back through recent log entries to find zone changes."""
        if not self.log_file.exists():
            return
            
        file_size = self.log_file.stat().st_size
        # Look back through the last 50KB of the file for zone changes
        lookback_size = min(50000, file_size)
        start_position = max(0, file_size - lookback_size)
        
        
        entries = self.analyzer._process_log_file_from_position(self.log_file, start_position)
        latest_zone = None

        # Process entries in chronological order to find the most recent zone change
        for entry in entries:
            if entry.event_type == "ZONE_CHANGED" and len(entry.fields) >= 3:
                zone_id = entry.fields[0].strip('"')
                zone_name = entry.fields[1].strip('"')
                difficulty = entry.fields[2].strip('"')
                self.analyzer._add_zone_to_history(entry.timestamp, zone_name, zone_id, difficulty)
                latest_zone = (zone_name, zone_id, difficulty)  # zone_history's order

        if latest_zone is not None:
            # Seed current zone from the lookback and tell frontends
            (self.analyzer.current_zone, self.analyzer.current_zone_id,
             self.analyzer.current_difficulty) = latest_zone
            self.analyzer._notify('on_zone_changed', latest_zone[0], latest_zone[2])

    def _find_catchup_start(self, file_size, max_fights=20):
        """Scan backward through the file for BEGIN_COMBAT markers.

        Returns a byte offset just before the *max_fights*-th BEGIN_COMBAT
        from the end so that catch-up only processes recent fights.
        Returns 0 if the file is small or doesn't contain enough fights.
        """
        CHUNK = 1_000_000  # 1 MB per read
        marker = b',BEGIN_COMBAT'
        found = 0
        offset = file_size

        with open(self.log_file, 'rb') as f:
            while offset > 0:
                read_start = max(0, offset - CHUNK)
                f.seek(read_start)
                data = f.read(offset - read_start)

                search_end = len(data)
                while True:
                    idx = data.rfind(marker, 0, search_end)
                    if idx == -1:
                        break
                    found += 1
                    if found >= max_fights:
                        # Back up to the start of this line
                        nl = data.rfind(b'\n', 0, idx)
                        if nl >= 0:
                            return read_start + nl + 1
                        return read_start
                    search_end = idx

                offset = read_start

        return 0  # not enough fights — read from beginning

    def _process_entire_file(self):
        """Process the log file, jumping ahead in large files.

        For files larger than 2 MB the method scans backward for
        BEGIN_COMBAT markers and only processes the last ~20 fights,
        which makes catch-up near-instant on multi-GB logs.
        """
        if not self.log_file.exists():
            return

        file_size = self.log_file.stat().st_size
        start_position = 0

        # For large files, jump ahead to only scan the last ~20 fights
        if file_size > 2_000_000:
            start_position = self._find_catchup_start(file_size, max_fights=20)


        line_count = 0
        # Read as text, so with no offsets for the fights' locators
        self.analyzer.line_offset = None
        with open(self.log_file, 'r', encoding='utf-8', errors='ignore') as f:
            if start_position > 0:
                f.seek(start_position)
                f.readline()  # skip partial line at boundary

            while True:
                line = f.readline()
                if not line:
                    break

                line = line.strip()
                if line:
                    self._take_line(line)
                    line_count += 1

            self.last_position = f.tell()
            self._last_line = None


        # Close any open split files after processing
        if self.log_splitter:
            self.log_splitter.end_encounter()

        self._report_unread()
        self.has_read_all = True

    def _process_new_lines(self, cancel_check=None):
        """Process new lines added to the log file.

        The lines are read as bytes, each handed over with its offset in the
        file (fight_locator), and a last line without its newline, which
        the game is still writing, is left for the next poll to read whole.
        The bytes are read first and cut into lines after. Up to 0.55.0 they
        came from readlines(), which goes on past the file's end when the
        game writes between two of its reads: the half line it had, then the
        rest as a line of its own, in the middle of the batch, where only
        the last was checked. The engine lost that line and the split held
        it in two: once in the 235 million lines of 436 splits (an
        EFFECT_CHANGED in the Ossein Cage run of 2026-12-13).

        Args:
            cancel_check: Optional callable returning True to abort the processing
                loop early (polled every 500 lines to keep 'q' responsive during
                catch-up on large backlogs).
        """
        if not self.log_file.exists():
            return

        current_size = self.log_file.stat().st_size
        if current_size <= self.last_position:
            return


        with open(self.log_file, 'rb') as f:
            f.seek(self.last_position)
            data = f.read()
        if self._first_line is None and self.last_position == 0:
            # A log first read from its start (same_log)
            end = data.find(b'\n')
            if 0 <= end < self.FIRST_LINE_BYTES:
                self._first_line = data[:end + 1]
        # Past the last newline is what is still being written: read whole
        # at the next poll
        new_lines = [raw + b'\n' for raw in data.split(b'\n')[:-1]]
        del data


        CANCEL_POLL_INTERVAL = 500
        position = self.last_position
        last_raw = None
        try:
            for idx, raw in enumerate(new_lines):
                # Periodic cancel check during large catch-up batches
                if cancel_check is not None and idx % CANCEL_POLL_INTERVAL == 0 and idx > 0:
                    if cancel_check():
                        return  # the next poll resumes at this line
                # Past the line before the engine takes it: a line the engine
                # raises on is passed once, and the lines before it are not
                # read again, which would list their fight again and write
                # them to the split twice
                at, position = position, position + len(raw)
                last_raw = raw
                line = raw.decode('utf-8', errors='ignore').strip()
                if line:
                    self._process_one_line(line, at)
        finally:
            if self.log_splitter:
                self.log_splitter.flush()
            self.last_position = position
            if last_raw is not None:
                self._last_line = last_raw
            self._report_unread()
        if new_lines:
            # Asked of the batch's last line and not of each one
            newest = next((raw for raw in reversed(new_lines) if raw.strip()), None)
            if newest is not None:
                self.log_ended = is_end_log(newest.decode('utf-8', errors='ignore'))
            self._emit_log_status(position)

    def _process_one_line(self, line: str, offset: Optional[int] = None):
        """Parse one log line and run it through splitter and analyzer.
        *offset*: the line's first byte in the file, for the fights'
        locators (fight_locator); None when the caller does not know it."""
        self.analyzer.line_offset = offset
        offset_ms = parse_relative_ms(line)
        if offset_ms is not None:
            self.last_entry_offset_ms = offset_ms
        if not self._take_line(line) and self.log_splitter:
            # A line the parser rejects (an END_CAST with a cancel reason,
            # an OBJECT unit) is still the session's: the split keeps it
            self.log_splitter.write_log_line(line)

    def _take_line(self, line: str) -> bool:
        """Give *line* to the splitter and the engine; False when the parser
        makes no entry of it, and so neither has had it. What a line raises
        ends here: it is counted once and the next is read (unread_lines).
        The splitter and the engine are guarded apart, so that a line one
        of them cannot take is not kept from the other: what the splitter
        raises costs the split, not the fights, and is the split's warning
        (LogSplitter.write_error)."""
        try:
            entry = self.analyzer.log_parser.parse_line(line)
        except Exception as problem:
            self.analyzer.unread.note(problem, line)
            return False
        if not entry:
            return False
        if self.log_splitter:
            try:
                self._handle_log_splitting(entry, line)
            except MemoryError:
                raise
            except Exception as problem:
                self.log_splitter.note_failure(problem)
        try:
            self.analyzer.process_log_entry(entry)
        except Exception as problem:
            self.analyzer.unread.note(problem, line)
        return True

    def _report_unread(self):
        """Tell listeners of the lines left out (issue #490), as an
        'on_warning' from source 'lines' that lasts, whenever there are
        more of them."""
        message = self.analyzer.unread.message()
        if message != self._unread_warning:
            self._unread_warning = message
            self.analyzer._notify('on_warning', 'lines', message)

    def _emit_log_status(self, size_bytes: int):
        """Notify listeners of the log's current freshness."""
        status = status_from_tracking(
            self.log_file, size_bytes,
            self.analyzer.log_start_unix_timestamp,
            self.last_entry_offset_ms,
            self.log_ended,
        )
        self.analyzer._notify('on_log_status', status)
        self._report_split_status()

    def _report_split_status(self):
        """Tell listeners when split writing fails or works again (issue
        #111), a session's split keeps its temp name (issue #489), or the
        splitter could not start (issues #488 and #608): once per change, as
        an 'on_warning' from source 'split'. A failed write is the worse and
        is shown first."""
        splitter = self.log_splitter
        message = None
        if self.split_start_error:
            message = f"No split logs are written: {self.split_start_error}"
        elif splitter is not None and splitter.write_error:
            message = f"Split file writing stopped: {splitter.write_error}"
        elif splitter is not None and splitter.name_error:
            message = f"Split file not named: {splitter.name_error}"  # issue #489
        elif splitter is not None and splitter.lost:
            lines = "1 line" if splitter.lost == 1 else f"{splitter.lost:,} lines"
            message = f"Split file may lack {lines} (first: {splitter.first_lost})"
        if message == self._split_warning:
            return
        self._split_warning = message
        self.analyzer._notify('on_warning', 'split', message)

    def _handle_log_splitting(self, entry, line: str):
        """Handle log splitting logic based on log entry type."""
        if not self.log_splitter:
            return
            
        # Handle BEGIN_LOG - start new encounter
        if entry.event_type == "BEGIN_LOG":
            # Start encounter without zone info - will wait for first zone
            self.log_splitter.start_encounter(entry)
            self.log_splitter.note_session_line(line)
            # Write the BEGIN_LOG line
            self.log_splitter.write_log_line(line)

        # Handle ZONE_CHANGED - track current zone
        elif entry.event_type == "ZONE_CHANGED":
            # Extract zone name and difficulty from ZONE_CHANGED
            # Format: ZONE_CHANGED,zone_id,"Zone Name",difficulty
            if len(entry.fields) >= 3:
                zone_name = entry.fields[1].strip('"') if len(entry.fields) > 1 else ""
                difficulty = entry.fields[2].strip('"') if len(entry.fields) > 2 else ""
                
                # Update current zone tracking
                self.log_splitter.handle_zone_change(zone_name, difficulty, line)
                
                # Write the ZONE_CHANGED line
                self.log_splitter.write_log_line(line)
        
        # Handle BEGIN_COMBAT - rename file to current zone
        elif entry.event_type == "BEGIN_COMBAT":
            self.log_splitter.start_combat()
            # Write the BEGIN_COMBAT line, on the disk before the fight is
            # listed: a file that ends before a fight is not offered as its
            # own (session_splits)
            self.log_splitter.write_log_line(line)
            self.log_splitter.flush()
        
        # Handle END_COMBAT - the split may take another zone's name
        elif entry.event_type == "END_COMBAT":
            self.log_splitter.write_log_line(line)
            self.log_splitter.end_combat()

        # Handle COMBAT_EVENT - increment combat counter
        elif entry.event_type == "COMBAT_EVENT":
            self.log_splitter.increment_combat_events()
            # Write the COMBAT_EVENT line
            self.log_splitter.write_log_line(line)
        
        # Handle END_LOG - end current encounter. Until issue #225 the parser
        # handed END_LOG over as ENDLOG, so the line went in by the last
        # branch and the split stayed open until the next BEGIN_LOG or the
        # app closed; the game writes nothing between an END_LOG and the
        # next BEGIN_LOG (all 252 in the maintainer's raw logs), so closing
        # here loses no line
        elif entry.event_type == "END_LOG":
            # Always write END_LOG to the split file, if there is one
            self.log_splitter.write_log_line(line)
            
            # End the encounter and close the split file
            if self.log_splitter.pending_begin_log or self.log_splitter.current_split_file:
                self.log_splitter.end_encounter()
        
        # A definition: the session's later files need it too
        elif entry.event_type in ("ABILITY_INFO", "EFFECT_INFO"):
            self.log_splitter.note_session_line(line)
            self.log_splitter.write_log_line(line)

        # Write all other lines to current split file
        else:
            self.log_splitter.write_log_line(line)

def log_places() -> list[Path]:
    """Where the log is looked for when Settings names no place: on Windows
    the folders, elsewhere the files. The page before the first fight names
    them when none is there (gui.activity_render, issue #635)."""
    if sys.platform == "win32":
        return [
            Path.home() / "Documents" / "Elder Scrolls Online" / "live" / "Logs",
            Path.home() / "OneDrive" / "Documents" / "Elder Scrolls Online" / "live" / "Logs",
        ]

    # Enhanced ESO log file locations with more comprehensive coverage for other platforms
    possible_paths = []
    
    if sys.platform == "darwin":
        # macOS - native and Wine installations
        possible_paths = [
            # Native macOS installations
            Path.home() / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            Path.home() / "Documents" / "Elder Scrolls Online" / "Logs" / "Encounter.log",
            # Wine installations
            Path.home() / ".wine" / "drive_c" / "users" / "Public" / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            Path.home() / ".wine" / "drive_c" / "users" / os.getenv("USER", "user") / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            # Alternative Wine paths
            Path.home() / ".wine" / "drive_c" / "Program Files" / "Zenimax Online" / "The Elder Scrolls Online" / "game" / "client" / "Logs" / "Encounter.log",
        ]
    else:
        # Linux - Wine and native installations
        possible_paths = [
            # Wine installations (most common on Linux)
            Path.home() / ".wine" / "drive_c" / "users" / "Public" / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            Path.home() / ".wine" / "drive_c" / "users" / os.getenv("USER", "user") / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            # Alternative Wine paths
            Path.home() / ".wine" / "drive_c" / "Program Files" / "Zenimax Online" / "The Elder Scrolls Online" / "game" / "client" / "Logs" / "Encounter.log",
            Path.home() / ".wine" / "drive_c" / "Program Files (x86)" / "Zenimax Online" / "The Elder Scrolls Online" / "game" / "client" / "Logs" / "Encounter.log",
            # Native Linux installations (if any)
            Path.home() / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            Path.home() / "Documents" / "Elder Scrolls Online" / "Logs" / "Encounter.log",
            # Steam (Proton) paths: Steam Deck/SteamOS, native Steam, Flatpak Steam
            Path.home() / ".steam" / "steam" / "steamapps" / "compatdata" / "306130" / "pfx" / "drive_c" / "users" / "steamuser" / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            Path.home() / ".local" / "share" / "Steam" / "steamapps" / "compatdata" / "306130" / "pfx" / "drive_c" / "users" / "steamuser" / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
            Path.home() / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam" / "steamapps" / "compatdata" / "306130" / "pfx" / "drive_c" / "users" / "steamuser" / "Documents" / "Elder Scrolls Online" / "live" / "Logs" / "Encounter.log",
        ]
    return possible_paths


def _find_eso_log_file_windows() -> Optional[Path]:
    """Enhanced Windows-specific ESO log file detection with comprehensive search."""
    
    search_locations = log_places()

    found_directories = []
    found_encounter_logs = []

    # Check each directory
    for directory in search_locations:
        if directory.exists():
            found_directories.append(directory)
            encounter_log = directory / "Encounter.log"

            # Check for Encounter.log in this directory
            if encounter_log.exists():
                try:
                    found_encounter_logs.append({
                        'path': encounter_log,
                        'mod_time': encounter_log.stat().st_mtime,
                    })
                except OSError:
                    pass

    # No log folder at all
    if not found_directories:
        return None

    # If Encounter.log files found, pick the most recent one
    if found_encounter_logs:
        # Sort by modification time (most recent first)
        found_encounter_logs.sort(key=lambda x: x['mod_time'], reverse=True)
        return found_encounter_logs[0]['path']
    
    # If directories found but no Encounter.log files, pick the directory with most recent activity
    if found_directories:
        best_directory = None
        best_time = 0
        
        for directory in found_directories:
            try:
                # Check directory modification time
                dir_time = directory.stat().st_mtime
                
                # Also check for most recent file in directory
                most_recent_file_time = 0
                for file_path in directory.iterdir():
                    if file_path.is_file():
                        try:
                            file_time = file_path.stat().st_mtime
                            most_recent_file_time = max(most_recent_file_time, file_time)
                        except OSError:
                            continue
                
                # Use the more recent of directory time or most recent file time
                effective_time = max(dir_time, most_recent_file_time)
                
                if effective_time > best_time:
                    best_time = effective_time
                    best_directory = directory
                    
            except OSError:
                continue
        
        if best_directory:
            return best_directory / "Encounter.log"
    
    return None

def _find_eso_log_file() -> Optional[Path]:
    """Try to find the ESO encounter log file in common locations with enhanced detection."""
    
    # Use Windows-specific detection for Windows
    if sys.platform == "win32":
        return _find_eso_log_file_windows()
    
    possible_paths = log_places()

    # Search for existing files
    found_paths = []
    for path in possible_paths:
        if path.exists():
            found_paths.append(path)
    
    # Return the first found path, or None if none found
    if found_paths:
        return found_paths[0]

    return None

def _handle_replay_log_splitting(log_splitter, entry, line: str):
    """Handle log splitting logic for replay mode."""
    # Handle BEGIN_LOG - start new encounter
    if entry.event_type == "BEGIN_LOG":
        # Start encounter without zone info - will wait for first zone
        log_splitter.start_encounter(entry)
        log_splitter.note_session_line(line)
        # Write the BEGIN_LOG line
        log_splitter.write_log_line(line)
    
    # Handle ZONE_CHANGED - track current zone
    elif entry.event_type == "ZONE_CHANGED":
        # Extract zone name and difficulty from ZONE_CHANGED
        # Format: ZONE_CHANGED,zone_id,"Zone Name",difficulty
        if len(entry.fields) >= 3:
            zone_name = entry.fields[1].strip('"') if len(entry.fields) > 1 else ""
            difficulty = entry.fields[2].strip('"') if len(entry.fields) > 2 else ""
            
            # Update current zone tracking
            log_splitter.handle_zone_change(zone_name, difficulty, line)
            
            # Write the ZONE_CHANGED line
            log_splitter.write_log_line(line)
    
    # Handle BEGIN_COMBAT - rename file to current zone
    elif entry.event_type == "BEGIN_COMBAT":
        log_splitter.start_combat()
        # Write the BEGIN_COMBAT line (as LogFileMonitor._handle_log_splitting)
        log_splitter.write_log_line(line)
        log_splitter.flush()
    
    # Handle END_COMBAT - the split may take another zone's name
    elif entry.event_type == "END_COMBAT":
        log_splitter.write_log_line(line)
        log_splitter.end_combat()

    # Handle COMBAT_EVENT - increment combat counter
    elif entry.event_type == "COMBAT_EVENT":
        log_splitter.increment_combat_events()
        # Write the COMBAT_EVENT line
        log_splitter.write_log_line(line)
    
    # Handle END_LOG - end current encounter (as LogFileMonitor.
    # _handle_log_splitting, which says why this first ran with issue #225)
    elif entry.event_type == "END_LOG":
        # Always write END_LOG to the split file, if there is one
        log_splitter.write_log_line(line)
        
        # End the encounter and close the split file
        if log_splitter.pending_begin_log or log_splitter.current_split_file:
            log_splitter.end_encounter()
    
    # A definition: the session's later files need it too
    elif entry.event_type in ("ABILITY_INFO", "EFFECT_INFO"):
        log_splitter.note_session_line(line)
        log_splitter.write_log_line(line)

    # Write all other lines to current split file
    else:
        log_splitter.write_log_line(line)

