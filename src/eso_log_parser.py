#!/usr/bin/env python3
"""
ESO Log Parser
A robust parser for ESO encounter log files with comprehensive support for all log entry types.

Phase 3 Migration: Complete replacement with structured parser while maintaining
backward compatibility with existing functionality.
"""

import csv
import io
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field

# Import structured parser for Phase 3 complete replacement
try:
    from eso_log_structures import _line_fields, plain_line
    from eso_log_structures import (
        ESOLogStructureParser,
        PlayerInfoEntry as StructuredPlayerInfoEntry,
        AbilityInfoEntry as StructuredAbilityInfoEntry,
        TrialInitEntry as StructuredTrialInitEntry,
        BeginTrialEntry as StructuredBeginTrialEntry,
        EndTrialEntry as StructuredEndTrialEntry,
    )
    STRUCTURED_PARSER_AVAILABLE = True
except ImportError:
    STRUCTURED_PARSER_AVAILABLE = False


@dataclass
class ESOLogEntry:
    """Represents a single log entry from the ESO encounter log."""
    timestamp: int
    event_type: str
    fields: List[str]
    original_line: str

    @classmethod
    def parse(cls, line: str) -> Optional['ESOLogEntry']:
        """Parse a single log line into an ESOLogEntry."""
        if not line or not line.strip():
            return None
            
        try:
            # Split on comma, handle potential quoting
            reader = csv.reader(io.StringIO(line))
            fields = next(reader)

            if len(fields) < 3:
                return None

            # Format: line_number,event_type,timestamp,...
            # But some events don't have timestamps (like ABILITY_INFO)
            event_type = fields[1]
            
            # Check if the third field is a timestamp (numeric)
            if len(fields) >= 3:
                try:
                    timestamp = int(fields[2])
                    # For certain events, the third field is not a timestamp
                    if event_type in ["UNIT_ADDED", "UNIT_CHANGED", "COMBAT_EVENT", "BEGIN_CAST", "END_CAST", "ABILITY_INFO", "PLAYER_INFO"]:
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


@dataclass
class AbilityInfoEntry:
    """Parsed ABILITY_INFO entry."""
    timestamp: int
    event_type: str = "ABILITY_INFO"
    ability_id: str = ""
    ability_name: str = ""
    icon_path: str = ""
    flags: List[str] = field(default_factory=list)
    scribing: Optional[Tuple[str, str, str]] = None  # (focus, signature, affix) of a scribed skill


@dataclass
class PlayerInfoEntry:
    """Parsed PLAYER_INFO entry."""
    timestamp: int
    event_type: str = "PLAYER_INFO"
    unit_id: str = ""
    ability_ids: List[str] = field(default_factory=list)
    ability_levels: List[str] = field(default_factory=list)
    gear_data: List[List[str]] = field(default_factory=list)
    champion_points: List[str] = field(default_factory=list)
    additional_data: List[str] = field(default_factory=list)



# The legacy event type of each structured entry class, by class name: the
# line's own event name, which every handler compares against. A class not
# listed takes its name less "Entry", upper-cased, which is right only for
# a one-word event: until issue #225 END_LOG, EFFECT_INFO and
# ENDLESS_DUNGEON_END reached the engine as ENDLOG, EFFECTINFO and
# ENDLESSDUNGEONEND, so the analyzer's and the splitter's END_LOG branches
# had never run (test_every_entry_class_keeps_its_event_name holds every
# class of ESOLogStructureParser.PARSERS to its name)
_LEGACY_EVENT_TYPES = {
    'BeginLogEntry': 'BEGIN_LOG', 'EndLogEntry': 'END_LOG',
    'ZoneChangedEntry': 'ZONE_CHANGED',
    'MapChangedEntry': 'MAP_CHANGED', 'UnitAddedEntry': 'UNIT_ADDED',
    'UnitChangedEntry': 'UNIT_CHANGED', 'UnitRemovedEntry': 'UNIT_REMOVED',
    'AbilityInfoEntry': 'ABILITY_INFO', 'PlayerInfoEntry': 'PLAYER_INFO',
    'BeginCastEntry': 'BEGIN_CAST', 'EndCastEntry': 'END_CAST',
    'EffectInfoEntry': 'EFFECT_INFO',
    'EffectChangedEntry': 'EFFECT_CHANGED', 'CombatEventEntry': 'COMBAT_EVENT',
    'BeginCombatEntry': 'BEGIN_COMBAT', 'EndCombatEntry': 'END_COMBAT',
    'TrialInitEntry': 'TRIAL_INIT', 'BeginTrialEntry': 'BEGIN_TRIAL',
    'EndTrialEntry': 'END_TRIAL', 'HealthRegenEntry': 'HEALTH_REGEN',
    'EndlessDungeonBeginEntry': 'ENDLESS_DUNGEON_BEGIN',
    'EndlessDungeonStageEndEntry': 'ENDLESS_DUNGEON_STAGE_END',
    'EndlessDungeonBuffAddedEntry': 'ENDLESS_DUNGEON_BUFF_ADDED',
    'EndlessDungeonBuffRemovedEntry': 'ENDLESS_DUNGEON_BUFF_REMOVED',
    'EndlessDungeonEndEntry': 'ENDLESS_DUNGEON_END',
    'EndlessDungeonInitEntry': 'ENDLESS_DUNGEON_INIT',
}
# Where a legacy entry's timestamp comes from, by class name: these few are
# not the line number (None is 0, as the log gives them none); every other
# class takes its line_number
_LEGACY_TIMESTAMPS = {
    'BeginLogEntry': 'unix_timestamp', 'ZoneChangedEntry': 'zone_id',
    'MapChangedEntry': 'map_id', 'AbilityInfoEntry': None,
    'BeginCastEntry': None, 'EndCastEntry': None,
}
_legacy_kinds: Dict[type, Tuple[str, Optional[str]]] = {}

# A whole EFFECT_CHANGED or COMBAT_EVENT line, up to its first unit state
# (ESOLogParser.parse_line). Every part is one the structured parser takes
# for certain: plain digits for its int(), a plain decimal for its float(),
# and no quote, line end or very long field for the CSV reader to read its
# own way
_ID = "[0-9]{1,18}"
_POOL = f"{_ID}/{_ID}"
_DECIMAL = "-?[0-9]{1,18}(?:[.][0-9]{1,18})?"
_WORD = '[^,"\r\n\0]{0,64}'
_REST = '(?:,[^"\r\n\0]{0,1000})?'
_STATE_LINE = re.compile(
    f"({_ID}),(?:"
    f"(EFFECT_CHANGED),(?:GAINED|FADED|UPDATED),{_ID},{_ID},{_ID},{_ID}"
    f"|COMBAT_EVENT,{_WORD},{_WORD},{_ID},{_ID},{_ID},{_ID},{_ID},{_ID})"
    # The state: health, magicka, stamina, ultimate, werewolf, shield, x, y, heading
    f",{_POOL},{_POOL},{_POOL},{_POOL},{_POOL},{_WORD},{_DECIMAL},{_DECIMAL},{_DECIMAL}"
    # An effect's target is a unit id or '*'
    f"(?(2)(?:,(?:[*]|{_ID}){_REST})?|{_REST})\\Z")


def _legacy_kind(cls: type) -> Tuple[str, Optional[str]]:
    """(legacy event type, timestamp attribute or None) for an entry class."""
    kind = _legacy_kinds.get(cls)
    if kind is None:
        name = cls.__name__
        kind = (_LEGACY_EVENT_TYPES.get(name) or name.replace('Entry', '').upper(),
                _LEGACY_TIMESTAMPS.get(name, 'line_number'))
        _legacy_kinds[cls] = kind
    return kind


class ESOLogParser:
    """Robust parser for ESO encounter log files with Phase 3 structured parser replacement."""
    
    def __init__(self):
        self.ability_cache: Dict[str, str] = {}
        
        # Initialize structured parser for Phase 3 complete replacement
        if STRUCTURED_PARSER_AVAILABLE:
            self.structured_parser = ESOLogStructureParser()
        else:
            raise ImportError("Structured parser not available. Please ensure eso_log_structures.py is present.")
        
    def parse_line(self, line: str) -> Optional[ESOLogEntry]:
        """
        Parse a single log line with Phase 3 structured parser replacement.
        
        This method maintains backward compatibility by always returning
        legacy ESOLogEntry objects, while using structured parsing internally
        for all event types but two.

        A whole EFFECT_CHANGED or COMBAT_EVENT line (_STATE_LINE), nine of
        ten lines of a log, is checked by one pattern and split once (issue
        #520). The structured entry made of it, with its thirteen or more
        numbers, was read by no one: it only showed that the line was whole.
        The pattern takes no line that the structured parser would refuse or
        split otherwise, and a line it does not know goes on to that parser,
        so what is read, and what is left out, is as before
        (test_parser_state_lines holds the two together over damaged lines).
        Measured on a 39 MB trial log (158,260 effect and 59,050 combat
        lines): 5.6 to 1.7 microseconds an effect line and 5.6 to 1.9 a
        combat line, and the pattern knew every one of them. Any other line
        pays for the failed match first, some 0.2 microseconds on 4.6.
        """
        # The line without its angle brackets, here and in the entry made
        # of it (eso_log_structures.plain_line)
        line = plain_line(line) if line else line
        whole = _STATE_LINE.match(line) if line else None
        if whole is not None:
            return ESOLogEntry(int(whole[1]), "EFFECT_CHANGED" if whole[2] else "COMBAT_EVENT",
                               line.split(",")[2:], line)
        # Use structured parser for all parsing
        structured_result = self.structured_parser.parse_plain_line(line)
        if not structured_result:
            return None
            
        # Convert structured result to legacy ESOLogEntry for backward compatibility
        return self._convert_structured_to_legacy_entry(structured_result, line)
    
    def _convert_structured_to_legacy_entry(self, structured_result: Any, original_line: str) -> ESOLogEntry:
        """Convert structured parser result to legacy ESOLogEntry format.

        The event type and the timestamp's source come from a table by the
        entry's class (_legacy_kind), and the fields from the split that
        parse_line already made of the line (eso_log_structures.
        _line_fields): until issue #108 this ran the CSV reader over every
        line a third time and compared the class name against two chains
        of some twenty names each."""
        event_type, stamp_attr = _legacy_kind(type(structured_result))
        timestamp = getattr(structured_result, stamp_attr, 0) if stamp_attr else 0

        # Use specific conversion methods for trial events
        if event_type == 'TRIAL_INIT':
            return self._convert_structured_to_legacy_trial_init(structured_result)
        elif event_type == 'BEGIN_TRIAL':
            return self._convert_structured_to_legacy_begin_trial(structured_result)
        elif event_type == 'END_TRIAL':
            return self._convert_structured_to_legacy_end_trial(structured_result)

        # The fields for backward compatibility, without the line number and
        # event type (a copy: the split is the structured parser's)
        try:
            fields = _line_fields(original_line)
            fields = fields[2:] if len(fields) >= 2 else list(fields)
        except Exception:
            fields = []

        # Create ESOLogEntry with proper fields
        return ESOLogEntry(
            timestamp=timestamp,
            event_type=event_type,
            fields=fields,
            original_line=original_line
        )
    
    def parse_ability_info(self, entry: ESOLogEntry) -> Optional[AbilityInfoEntry]:
        """Parse ABILITY_INFO entry with Phase 3 structured parser replacement."""
        if entry.event_type != "ABILITY_INFO":
            return None
        
        # Use structured parser for all parsing
        try:
            structured_result = self.structured_parser.parse_line(entry.original_line)
            if isinstance(structured_result, StructuredAbilityInfoEntry):
                # Cache the ability for later use
                self.ability_cache[str(structured_result.ability_id)] = structured_result.ability_name
                
                # Convert structured result to legacy format for backward compatibility
                return self._convert_structured_to_legacy_ability_info(structured_result)
        except Exception as e:
            print(f"Structured ABILITY_INFO parsing failed: {e}")
            return None
        
        return None
    
    def _convert_structured_to_legacy_ability_info(self, structured: StructuredAbilityInfoEntry) -> Optional[AbilityInfoEntry]:
        """Convert structured AbilityInfoEntry to legacy format for backward compatibility"""
        try:
            return AbilityInfoEntry(
                timestamp=structured.line_number,
                ability_id=str(structured.ability_id),
                ability_name=structured.ability_name,
                icon_path=structured.icon_path,
                flags=["T" if structured.is_passive else "F", "T" if structured.is_ultimate else "F"],
                scribing=structured.scribing
            )
        except Exception as e:
            print(f"Failed to convert structured AbilityInfoEntry: {e}")
            return None
    
    def parse_player_info(self, entry: ESOLogEntry) -> Optional[PlayerInfoEntry]:
        """
        Parse PLAYER_INFO entry with Phase 3 structured parser replacement.
        
        This method now uses the structured parser exclusively for better error handling
        and robust parsing of complex nested bracket structures.
        """
        if entry.event_type != "PLAYER_INFO":
            return None
        
        # Use structured parser for all parsing
        try:
            structured_result = self.structured_parser.parse_line(entry.original_line)
            if isinstance(structured_result, StructuredPlayerInfoEntry):
                # Convert structured result to legacy format for backward compatibility
                return self._convert_structured_to_legacy_player_info(structured_result, entry.timestamp)
        except Exception as e:
            print(f"Structured PLAYER_INFO parsing failed: {e}")
            return None
        
        return None
    
    def _convert_structured_to_legacy_player_info(self, structured: StructuredPlayerInfoEntry, timestamp: int) -> Optional[PlayerInfoEntry]:
        """Convert structured PlayerInfoEntry to legacy format for backward compatibility"""
        try:
            # Convert gear items to legacy format
            gear_data = []
            for gear_item in structured.gear_items:
                gear_data.append([
                    gear_item.slot,
                    str(gear_item.item_id),
                    gear_item.bind_type,
                    str(gear_item.level),
                    gear_item.trait,
                    gear_item.quality,
                    str(gear_item.set_id),
                    gear_item.enchant,
                    gear_item.enchant_bind_type,
                    str(gear_item.enchant_level),
                    gear_item.enchant_quality
                ])
            
            return PlayerInfoEntry(
                timestamp=structured.line_number,  # Use line_number from structured parser, not entry.timestamp
                unit_id=str(structured.unit_id),  # Convert to string to match legacy format
                ability_ids=[str(aid) for aid in structured.ability_ids],  # Convert to strings
                ability_levels=[str(al) for al in structured.ability_levels],  # Convert to strings
                gear_data=gear_data,
                champion_points=[str(cp) for cp in structured.front_bar_abilities],  # Convert to strings
                additional_data=[str(ad) for ad in structured.back_bar_abilities]  # Convert to strings
            )
        except Exception as e:
            print(f"Failed to convert structured PlayerInfoEntry: {e}")
            return None
    
    def get_ability_name(self, ability_id: str) -> Optional[str]:
        """Get ability name from ID using the cache."""
        return self.ability_cache.get(ability_id)

    def _convert_structured_to_legacy_trial_init(self, structured: StructuredTrialInitEntry) -> ESOLogEntry:
        """Convert TrialInitEntry to legacy ESOLogEntry format."""
        # TRIAL_INIT format: timestamp,TRIAL_INIT,id,inProgress,completed,startTimeMS,durationMS,success,finalScore
        fields = [
            str(structured.trial_id),
            str(structured.in_progress),
            str(structured.completed),
            str(structured.start_time_ms),
            str(structured.duration_ms),
            str(structured.success),
            str(structured.final_score)
        ]
        return ESOLogEntry(structured.line_number, "TRIAL_INIT", fields, "")

    def _convert_structured_to_legacy_begin_trial(self, structured: StructuredBeginTrialEntry) -> ESOLogEntry:
        """Convert BeginTrialEntry to legacy ESOLogEntry format."""
        # BEGIN_TRIAL format: timestamp,BEGIN_TRIAL,id,startTimeMS
        fields = [
            str(structured.trial_id),
            str(structured.start_time_ms)
        ]
        return ESOLogEntry(structured.line_number, "BEGIN_TRIAL", fields, "")

    def _convert_structured_to_legacy_end_trial(self, structured: StructuredEndTrialEntry) -> ESOLogEntry:
        """Convert EndTrialEntry to legacy ESOLogEntry format."""
        # END_TRIAL format: timestamp,END_TRIAL,id,durationMS,success,finalScore,finalVitalityBonus
        fields = [
            str(structured.trial_id),
            str(structured.duration_ms),
            str(structured.success),
            str(structured.final_score),
            str(structured.vitality_bonus)
        ]
        return ESOLogEntry(structured.line_number, "END_TRIAL", fields, "")
