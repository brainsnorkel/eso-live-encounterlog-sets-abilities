#!/usr/bin/env python3
"""Text from a log reaches the engine without angle brackets
(eso_log_structures.plain_line): a unit's name and handle, an ability's, a
zone's and a map's name, through each way a line is read."""

import tempfile
import unittest
from pathlib import Path

from eso_log_parser import ESOLogParser
from eso_log_structures import ESOLogStructureParser

MARK = "<img src='no-such-picture.png'><u>u</u>"
PLAIN = "‹img src='no-such-picture.png'›‹u›u‹/u›"

UNIT = f'2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Tank{MARK}","@second{MARK}",1002,50,787,0,PLAYER_ALLY,T'
CHANGED = f'2100,UNIT_CHANGED,2,6,1,"Tank{MARK}","@second{MARK}",1002,50,787,0,PLAYER_ALLY,T'
ZONE = f'1000,ZONE_CHANGED,1121,"Sunspire{MARK}",VETERAN'
ABILITY = f'9990,ABILITY_INFO,12345,"Volley{MARK}","/esoui/art/icons/ability_weapon_001.dds",F,F'
MAP = f'27000,MAP_CHANGED,1500,"The Upper Vault{MARK}","sunspire/upper{MARK}"'


class TestALineFromALog(unittest.TestCase):

    def setUp(self):
        self.parser = ESOLogStructureParser()

    def test_a_units_name_and_handle_lose_their_angle_brackets(self):
        for line in (UNIT, CHANGED):
            entry = self.parser.parse_line(line)
            self.assertEqual(entry.name, "Tank" + PLAIN)
            self.assertEqual(entry.display_name, "@second" + PLAIN)

    def test_so_do_a_zones_an_abilitys_and_a_maps_name(self):
        self.assertEqual(self.parser.parse_line(ZONE).zone_name, "Sunspire" + PLAIN)
        self.assertEqual(self.parser.parse_line(ABILITY).ability_name, "Volley" + PLAIN)
        entry = self.parser.parse_line(MAP)
        self.assertEqual(entry.map_name, "The Upper Vault" + PLAIN)
        self.assertEqual(entry.map_path, "sunspire/upper" + PLAIN)

    def test_the_engines_own_entry_holds_none_either(self):
        """The entry the engine works from keeps the line and its fields
        beside the parsed one: none of them holds an angle bracket."""
        entry = ESOLogParser().parse_line(UNIT)
        for text in [entry.original_line, *entry.fields]:
            self.assertNotIn("<", text)
            self.assertNotIn(">", text)

    def test_a_line_without_them_is_the_line_it_was(self):
        from eso_log_structures import plain_line
        line = '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Tank","@second",1002,50,787,0,PLAYER_ALLY,T'
        self.assertIs(plain_line(line), line)
        self.assertEqual(self.parser.parse_line(line).display_name, "@second")
        # An ampersand is a name's own (114 ability names in 60 logs hold one)
        self.assertEqual(plain_line('1,ABILITY_INFO,1,"Bash & Smash","",F,F'),
                         '1,ABILITY_INFO,1,"Bash & Smash","",F,F')


def _texts(value, seen=None):
    """Every text *value* holds, however deep: in its lists, tables and the
    fields of its objects."""
    seen = set() if seen is None else seen
    if isinstance(value, str):
        yield value
        return
    if isinstance(value, (int, float, bool, bytes, type(None))) or id(value) in seen:
        return
    seen.add(id(value))
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _texts(key, seen)
            yield from _texts(item, seen)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            yield from _texts(item, seen)
    else:
        names = list(getattr(value, "__dict__", ()))
        for cls in type(value).__mro__:
            names += getattr(cls, "__slots__", ())
        for name in names:
            yield from _texts(getattr(value, name, None), seen)


class TestAFightReplayed(unittest.TestCase):

    def test_the_fights_names_hold_no_angle_bracket(self):
        from build_session import SESSION, fights
        lines = [line.replace('"Scalecaller Peak"', f'"Scalecaller Peak{MARK}"')
                     .replace('"@dualwield"', f'"@dualwield{MARK}"')
                     .replace('"Test Boss"', f'"Test Boss{MARK}"')
                     .replace('"Damage Ability"', f'"Damage Ability{MARK}"')
                 for line in SESSION]
        entry = fights(lines)[0]
        self.assertEqual(entry.zone_name, "Scalecaller Peak" + PLAIN)
        self.assertEqual(entry.boss_name, "Test Boss" + PLAIN)
        names = [str(p.get("name")) for p in entry.players]
        self.assertTrue(any("@dualwield" + PLAIN in name for name in names), names)
        marked = [text for text in _texts(entry) if "<" in text or ">" in text]
        self.assertEqual(marked, [])
        self.assertTrue(any("Damage Ability" + PLAIN in text
                            for text in _texts(entry)))


class TestTheMapOfAFightReadAgain(unittest.TestCase):

    def test_a_maps_name_read_again_holds_no_angle_bracket(self):
        """The positions window reads the fight's lines again from the
        log itself (fight_reread), not through the engine's parser."""
        from tests.unit.test_positions_window_gui import session, split_and_states
        lines = [line.replace('"Arena","test/arena001"', f'"Arena{MARK}","test/arena001{MARK}"')
                     .replace('"Floor","test/floor001"', f'"Floor{MARK}","test/floor001{MARK}"')
                 for line in session()]
        with tempfile.TemporaryDirectory() as root:
            _log, _path, _fights, states = split_and_states(Path(root), lines)
        # The map the fight began on comes with its locator, from the
        # engine; the one it changed to is read by fight_reread itself
        self.assertEqual([(frame.name, frame.texture) for frame in states.frames],
                         [("Arena" + PLAIN, "test/arena001" + PLAIN),
                          ("Floor" + PLAIN, "test/floor001" + PLAIN)])


if __name__ == "__main__":
    unittest.main()
