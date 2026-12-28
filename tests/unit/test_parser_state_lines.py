"""EFFECT_CHANGED and COMBAT_EVENT, nine of ten lines of a log, are read by one
pattern and one split (issue #520). What the pattern does not know is read by
the structured parser as before, so the two must agree on every line that
either could be given."""

import csv
import re
import unittest
from pathlib import Path
from unittest import mock

import eso_log_parser
from eso_log_parser import ESOLogParser

GOLDEN = Path(__file__).resolve().parent.parent / 'fixtures' / 'golden_fight.log'

# Real lines from a March of Sacrifices split and a Lucent Citadel one
EFFECT_ON_ANOTHER = ('884,EFFECT_CHANGED,GAINED,1,11877109,220015,1,40231/40231,16370/16370,'
                     '18084/19121,500/500,1000/1000,0,0.2113,0.6907,5.6623,20,18678/18678,'
                     '13872/15007,25205/26564,182/500,1000/1000,0,0.2115,0.6907,5.6488')
EFFECT_ON_SELF = ('2928,EFFECT_CHANGED,UPDATED,1,4021667,84734,1,22762/22762,26657/26657,'
                  '13021/13021,500/500,1000/1000,0,0.2696,0.5942,5.5492,*')
EFFECT_REMOVED_BY_A_CAST = ('9001,EFFECT_CHANGED,FADED,1,22280832,87933,1,17335/26625,17361/32402,'
                            '8100/13021,500/500,1000/1000,0,0.5570,0.4993,0.4568,*,22280832')
HIT = ('2968,COMBAT_EVENT,HOT_TICK_CRITICAL,GENERIC,4,0,1799,11878062,61506,1,'
       '40231/40231,16370/16370,16197/19121,500/500,1000/1000,0,0.2164,0.6848,'
       '5.5294,20,18678/18678,15007/15007,26564/26564,182/500,1000/1000,0,0.2120,'
       '0.6884,6.0994')
HIT_ON_SELF = ('20147,COMBAT_EVENT,POWER_ENERGIZE,GENERIC,4,625,0,4021356,118117,1,21896/21896,'
               '27034/29628,11388/13021,500/500,1000/1000,0,0.3121,0.5651,5.1608,*')
LINES = (EFFECT_ON_ANOTHER, EFFECT_ON_SELF, EFFECT_REMOVED_BY_A_CAST, HIT, HIT_ON_SELF)

# What a field of a damaged or a hand-edited line could hold. int() and
# float() take more than digits ("1_0", " 7", a full-width digit, "nan") but
# not everything that looks like them ("_1", "1.2.3", "--1"), and the CSV
# reader reads a quote, a line end and a very long field its own way
ODD = ('', ' ', '*', '0', '-5', '+5', '1_0', '_1', ' 7', '7 ', '\uff17', '007', '9' * 25, '9' * 4400, '1.5',
       '1e3', 'nan', 'inf', '-0.25', '--1', '1.2.3', '.5', '5.', 'x', 'GAINED', 'DAMAGE', '1/2', '1/2/3', '1/', '/2',
       '/', '-1/5', ' 1/2', '1 /2', '"7"', '"1/2"', '"a,b"', '"', 'a"b', '\r', '7\r', '\n', '7\n', 'a\nb',
       '\x00', '<b>', 'x' * 140000)


def outcome(parser: ESOLogParser, line: str):
    """The entry *line* gives, or the CSV reader's error."""
    try:
        entry = parser.parse_line(line)
    except csv.Error as problem:
        return str(problem)
    return entry and (entry.timestamp, entry.event_type, entry.fields, entry.original_line)


def variants(line: str):
    """*line*, cut short at every character, and with each field replaced,
    left out or doubled."""
    yield line
    for end in range(len(line)):
        yield line[:end]
    fields = line.split(',')
    for i in range(len(fields)):
        yield ','.join(fields[:i] + fields[i + 1:])
        yield ','.join(fields[:i] + [fields[i]] + fields[i:])
        for odd in ODD:
            yield ','.join([*fields[:i], odd, *fields[i + 1:]])
    for tail in (',', ',*', ',5', ',"x"', '\r', '\n', ',5\n6', ',' + 'y' * 140000):
        yield line + tail


class TestStateLines(unittest.TestCase):

    def setUp(self):
        self.parser = ESOLogParser()

    def test_a_whole_line_makes_no_structured_entry(self):
        # The entries were made of every line and read by no one
        with mock.patch.object(self.parser, 'structured_parser', None):
            for line in LINES:
                with self.subTest(line=line[:40]):
                    entry = self.parser.parse_line(line)
                    self.assertEqual(entry.fields, line.split(',')[2:])
                    self.assertEqual(entry.event_type, line.split(',')[1])
                    self.assertEqual(entry.timestamp, int(line.split(',')[0]))
                    self.assertEqual(entry.original_line, line)

    def test_a_damaged_line_reads_as_the_structured_parser_reads_it(self):
        never = re.compile(r'(?!)')
        cases = [variant for line in LINES for variant in variants(line)]
        read = [outcome(self.parser, line) for line in cases]
        with mock.patch.object(eso_log_parser, '_STATE_LINE', never):
            expected = [outcome(self.parser, line) for line in cases]
        for line, got, want in zip(cases, read, expected, strict=True):
            if got != want:
                self.fail(f'{line[:300]!r}\n got {got!r:.300}\nwant {want!r:.300}')
        # Every kind is in the cases, or they show nothing
        self.assertGreater(sum(want is None for want in expected), 1000)
        self.assertGreater(sum(isinstance(want, tuple) for want in expected), 1000)
        self.assertGreater(sum(isinstance(want, str) for want in expected), 100)

    def test_the_golden_log_reads_the_same_by_either_way(self):
        lines = GOLDEN.read_text(encoding='utf-8').splitlines()
        read = [outcome(self.parser, line) for line in lines]
        with mock.patch.object(eso_log_parser, '_STATE_LINE', re.compile(r'(?!)')):
            self.assertEqual(read, [outcome(self.parser, line) for line in lines])


if __name__ == '__main__':
    unittest.main()
