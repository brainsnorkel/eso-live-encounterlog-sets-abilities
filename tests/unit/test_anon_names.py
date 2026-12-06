#!/usr/bin/env python3
"""Letters for the players the log gives no name (issue #308): the rules
(anon_names), the engine giving them from the log, and the pages that
follow a player from fight to fight.

The lines have the shape of the real ones: an anonymous player's
UNIT_ADDED has an empty name, an empty handle and character id 0, a
playerPerSessionId that stays theirs for the logging session, and a unit
id that is dealt again in each zone."""

import unittest

import anon_names
from anon_names import (
    ANON,
    AnonLetters,
    is_anon,
    letter_of,
    lettered,
    letters,
    row_identity,
)
from engine_events import RecordingListener
from esolog_tail import ESOLogAnalyzer, FightHistory

EPOCH = 1759600000000
BOSS_HEALTH = 10000000
ABILITY = 12345
ISOBEL = "106616"


def _state(unit_id, health=20000):
    return f"{unit_id},{health}/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _boss(health=9000000, unit_id=70):
    return f"{unit_id},{health}/{BOSS_HEALTH},0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _hit(ts, unit_id, damage=100000):
    return (f"{ts},COMBAT_EVENT,DAMAGE,PHYSICAL,1,{damage},0,900,{ABILITY},"
            f"{_state(unit_id)},{_boss()}")


def _died(ts, unit_id):
    return f"{ts},COMBAT_EVENT,DIED,GENERIC,0,0,0,901,{ABILITY},{_boss()},{_state(unit_id, 0)}"


def _anon(ts, unit_id, session, grouped="T", class_id=6):
    """An anonymous player's UNIT_ADDED: *session* is their
    playerPerSessionId."""
    return (f'{ts},UNIT_ADDED,{unit_id},PLAYER,F,{session},0,F,{class_id},3,"","",0,50,122,0,'
            f'PLAYER_ALLY,{grouped}')


def _changed(ts, unit_id, grouped="T", name="", handle="", character=0):
    return (f'{ts},UNIT_CHANGED,{unit_id},6,3,"{name}","{handle}",{character},50,122,0,'
            f'PLAYER_ALLY,{grouped}')


def _companion(ts, unit_id, owner, name="Isobel Veloise"):
    return f'{ts},UNIT_ADDED,{unit_id},MONSTER,F,0,{ISOBEL},F,0,0,"{name}","",0,20,0,{owner},FRIENDLY,F'


def _zone(ts, zone_id=1344, name="Dreadsail Reef"):
    """A zone with the logging player (unit 1) and a boss (unit 70)."""
    local = (f'{ts + 1},UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@brainsnorkel",1001,50,3225,'
             f'0,PLAYER_ALLY,T')
    boss = (f'{ts + 2},UNIT_ADDED,70,MONSTER,F,0,{BOSS_HEALTH},T,0,0,"Tideborn Taleria","",0,50,'
            f'160,0,HOSTILE,F')
    return [f'{ts},ZONE_CHANGED,{zone_id},"{name}",VETERAN', local, boss]


def _session(ts=5, epoch=EPOCH):
    ability = (f'{ts + 1},ABILITY_INFO,{ABILITY},"Damage Ability",'
               f'"/esoui/art/icons/ability_weapon_001.dds",F,F')
    return [f'{ts},BEGIN_LOG,{epoch},15,"NA Megaserver","en","eso.live.12.1"', ability]


def _fight(start, units, body=()):
    return ([f"{start},BEGIN_COMBAT"]
            + [f"{start + 1},PLAYER_INFO,{u},[45549],[1],[],[{ABILITY}],[{ABILITY}]" for u in units]
            + [_hit(start + 1000 + n, u) for n, u in enumerate(units)]
            + list(body) + [f"{start + 20000},END_COMBAT"])


BASE = _session() + _zone(1000)


def _run(lines):
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    analyzer.add_listener(RecordingListener())
    for line in BASE + lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer


def _names(fight):
    """unit id -> (name, letter kept) of the fight's rows."""
    return {p['unit_id']: (p['name'], p.get('anon_letter')) for p in fight.players}


# ------------------------------------------------------------- the rules --

class TestTheNames(unittest.TestCase):

    def test_the_letters_run_as_a_spreadsheets_columns(self):
        self.assertEqual([letters(n) for n in (0, 1, 25, 26, 27, 51, 52, 701, 702)],
                         ['a', 'b', 'z', 'aa', 'ab', 'az', 'ba', 'zz', 'aaa'])
        self.assertEqual(len({letters(n) for n in range(1000)}), 1000)

    def test_a_lettered_name_and_its_letter(self):
        self.assertEqual(lettered('a'), 'anon-a')
        self.assertEqual(lettered(letters(26)), 'anon-aa')
        self.assertEqual([letter_of(name) for name in ('anon-a', 'anon-zz', lettered('q'))],
                         ['a', 'zz', 'q'])
        for other in ('anon', 'anon-', 'anon-A', 'anon-1', 'anon-a ', ' anon-a', 'anon-a\n',
                      '@anon-a', "anon-a's Companion", 'Anon-a', 'anon_a', '', None, 3):
            self.assertEqual(letter_of(other), '', repr(other))
            self.assertFalse(anon_names.has_letter(other), repr(other))
        self.assertTrue(anon_names.has_letter('anon-b'))

    def test_which_names_are_anonymous(self):
        for name in ('anon', 'anon-a', 'anon-ab'):
            self.assertTrue(is_anon(name), name)
        for name in ('@anon', '@anon-a', "anon's Companion", "anon-a's Companion", 'Anon',
                     'anonymous', 'unknown', '', None):
            self.assertFalse(is_anon(name), repr(name))

    def test_who_a_row_is_from_fight_to_fight(self):
        self.assertEqual(row_identity('@tank', '', '261104200512', '3'), '@tank')
        # A handle is never keyed by a letter, whatever the row carries
        self.assertEqual(row_identity('@tank', 'a', '261104200512', '3'), '@tank')
        # An anonymous member: the same before and after their letter is
        # shown, on any unit id; another session's is someone else
        first = row_identity('anon', 'a', '261104200512', '3')
        self.assertEqual(first, (ANON, '261104200512', 'a'))
        self.assertEqual(row_identity('anon-a', 'a', '261104200512', '9'), first)
        self.assertNotEqual(row_identity('anon-a', 'a', '261105190000', '3'), first)
        self.assertNotEqual(row_identity('anon-b', 'b', '261104200512', '3'), first)
        # No letter kept: their unit id, as before #308
        self.assertEqual(row_identity('anon', '', '261104200512', 3), (ANON, '3'))
        self.assertEqual(row_identity('anon', None, None, '3'), (ANON, '3'))
        # A session of no stamp still tells its letters apart
        self.assertEqual(row_identity('anon-b', 'b', None, '3'), (ANON, '', 'b'))


class TestTheLettersOfASession(unittest.TestCase):

    def test_each_player_has_the_next_letter_and_keeps_it(self):
        book = AnonLetters()
        self.assertEqual([book.give(s) for s in ('7', '8', '7', '9', '8')],
                         ['a', 'b', 'a', 'c', 'b'])
        self.assertEqual((book.held('7'), book.held('9'), book.held('12')), ('a', 'c', ''))
        self.assertEqual(book.give(7), 'a')  # the id as a number is the same player

    def test_one_alone_is_not_shown(self):
        book = AnonLetters()
        self.assertFalse(book.shown)
        book.give('7')
        book.give('7')
        self.assertFalse(book.shown)
        book.give('8')
        self.assertTrue(book.shown)
        self.assertEqual(anon_names.SHOWN_FROM, 2)

    def test_another_session_starts_at_a(self):
        first, second = AnonLetters(), AnonLetters()
        first.give('7')
        first.give('8')
        self.assertEqual(second.give('8'), 'a')
        self.assertFalse(second.shown)


# ---------------------------------------------------------------- engine --

class TestLettersFromTheLog(unittest.TestCase):

    def test_one_anonymous_member_alone_is_plain_anon(self):
        fight = _run([_anon(3000, 3, 7)] + _fight(10000, (1, 3))).fight_history.fights[0]
        self.assertEqual(_names(fight), {'1': ('@brainsnorkel', ''), '3': ('anon', 'a')})

    def test_two_members_read_by_their_letters_in_the_order_they_came(self):
        fight = _run([_anon(3000, 3, 8), _anon(3001, 4, 7)]
                     + _fight(10000, (1, 3, 4))).fight_history.fights[0]
        self.assertEqual(_names(fight), {'1': ('@brainsnorkel', ''), '3': ('anon-a', 'a'),
                                         '4': ('anon-b', 'b')})

    def test_the_second_member_gives_the_first_their_letter_from_then_on(self):
        fights = _run([_anon(3000, 3, 7)] + _fight(10000, (1, 3))
                      + [_anon(40000, 4, 8)] + _fight(50000, (1, 3, 4))).fight_history.fights
        # The fight listed before keeps the name it had, and the letter kept
        self.assertEqual(_names(fights[0])['3'], ('anon', 'a'))
        self.assertEqual((_names(fights[1])['3'], _names(fights[1])['4']),
                         (('anon-a', 'a'), ('anon-b', 'b')))

    def test_a_stranger_has_no_letter_and_takes_none(self):
        analyzer = _run([_anon(3000, 5, 20, grouped="F"), _anon(3001, 6, 21, grouped="F"),
                         _anon(3002, 3, 7), _anon(3003, 4, 8),
                         _anon(3004, 9, 22, grouped="F")] + _fight(10000, (1, 3, 4)))
        players = analyzer.current_encounter.players
        for stranger in ('5', '6', '9'):
            self.assertEqual((players[stranger].get_display_name(), players[stranger].kept_letter()),
                             ('anon', ''), stranger)
        self.assertEqual(analyzer.anon_letters.held('20'), '')
        fight = analyzer.fight_history.fights[0]
        self.assertEqual((_names(fight)['3'], _names(fight)['4']),
                         (('anon-a', 'a'), ('anon-b', 'b')))

    def test_a_player_who_joins_the_group_has_a_letter_from_then(self):
        analyzer = _run([_anon(3000, 3, 7), _anon(3001, 4, 8, grouped="F")])
        players = analyzer.current_encounter.players
        self.assertEqual([players[u].get_display_name() for u in ('3', '4')], ['anon', 'anon'])
        analyzer = _run([_anon(3000, 3, 7), _anon(3001, 4, 8, grouped="F"),
                         _changed(4000, 4, grouped="T")] + _fight(10000, (1, 3, 4)))
        fight = analyzer.fight_history.fights[0]
        self.assertEqual((_names(fight)['3'], _names(fight)['4']),
                         (('anon-a', 'a'), ('anon-b', 'b')))

    def test_a_member_keeps_the_letter_after_leaving_the_group(self):
        # The letter says who they were in the fights before
        analyzer = _run([_anon(3000, 3, 7), _anon(3001, 4, 8), _changed(4000, 4, grouped="F")])
        player = analyzer.current_encounter.players['4']
        self.assertEqual((player.grouped, player.get_display_name()), (False, 'anon-b'))

    def test_a_player_with_no_session_id_has_no_letter(self):
        analyzer = _run([_anon(3000, 3, 0), _anon(3001, 4, 0)])
        players = analyzer.current_encounter.players
        self.assertEqual([players[u].get_display_name() for u in ('3', '4')], ['anon', 'anon'])
        self.assertEqual([players[u].kept_letter() for u in ('3', '4')], ['', ''])
        self.assertFalse(analyzer.anon_letters.shown)
        self.assertEqual(analyzer.anon_letters.held('0'), '')
        # They cannot be followed, so they are not one player under one
        # letter beside the members who can
        fight = _run([_anon(3000, 3, 0), _anon(3001, 4, 0), _anon(3002, 5, 7), _anon(3003, 6, 8)]
                     + _fight(10000, (1, 3, 4, 5, 6))).fight_history.fights[0]
        self.assertEqual(_names(fight), {'1': ('@brainsnorkel', ''), '3': ('anon', ''),
                                         '4': ('anon', ''), '5': ('anon-a', 'a'),
                                         '6': ('anon-b', 'b')})

    def test_the_letter_goes_with_the_player_to_the_next_zone(self):
        # The next zone deals the unit ids again, the other way round, and
        # shows the second of them not grouped yet
        fights = _run(
            [_anon(3000, 3, 7), _anon(3001, 4, 8)] + _fight(10000, (1, 3, 4))
            + _zone(40000, 1196, "Kyne's Aegis")
            + [_anon(41000, 3, 8), _anon(41001, 4, 7, grouped="F")]
            + _fight(50000, (1, 3, 4))).fight_history.fights
        self.assertEqual((_names(fights[0])['3'], _names(fights[0])['4']),
                         (('anon-a', 'a'), ('anon-b', 'b')))
        self.assertEqual((_names(fights[1])['3'], _names(fights[1])['4']),
                         (('anon-b', 'b'), ('anon-a', 'a')))
        self.assertEqual(fights[0].session_stamp, fights[1].session_stamp)

    def test_back_in_the_zone_on_a_new_unit_id_they_have_their_letter(self):
        fights = _run(
            [_anon(3000, 3, 7), _anon(3001, 4, 8)] + _fight(10000, (1, 3, 4))
            + ['31000,UNIT_REMOVED,3', _anon(32000, 9, 7)]
            + _fight(50000, (1, 4, 9))).fight_history.fights
        self.assertEqual(_names(fights[1])['9'], ('anon-a', 'a'))
        self.assertEqual(_names(fights[1])['4'], ('anon-b', 'b'))

    def test_back_during_a_fight_they_have_a_row_again_from_the_next_pull(self):
        # The game writes a member's build at the pull, and a row needs it:
        # the row they left stays, and a death on the new unit id has their
        # letter and no row
        back = ['14000,UNIT_REMOVED,3', _anon(15000, 9, 7), _hit(16000, 9), _died(17000, 9)]
        fights = _run([_anon(3000, 3, 7), _anon(3001, 4, 8)] + _fight(10000, (1, 3, 4), back)
                      + _fight(50000, (1, 4, 9))).fight_history.fights
        self.assertEqual(_names(fights[0]), {'1': ('@brainsnorkel', ''), '3': ('anon-a', 'a'),
                                             '4': ('anon-b', 'b')})
        self.assertTrue(next(p for p in fights[0].players if p['unit_id'] == '3')['left'])
        recap = fights[0].death_recaps[0]
        self.assertEqual((recap['unit_id'], recap['name'], recap['anon_letter']),
                         ('9', 'anon-a', 'a'))
        self.assertEqual(_names(fights[1])['9'], ('anon-a', 'a'))

    def test_a_new_logging_session_starts_again_at_a(self):
        fights = _run(
            [_anon(3000, 3, 7), _anon(3001, 4, 8)] + _fight(10000, (1, 3, 4))
            + _session(5, EPOCH + 3600000) + _zone(1000)
            # Session id 8 is another player now: the game numbers them anew
            + [_anon(3000, 3, 8)] + _fight(10000, (1, 3))
            + [_anon(40000, 4, 30)] + _fight(50000, (1, 3, 4))).fight_history.fights
        self.assertEqual(_names(fights[0])['4'], ('anon-b', 'b'))
        self.assertEqual(_names(fights[1])['3'], ('anon', 'a'))
        self.assertEqual((_names(fights[2])['3'], _names(fights[2])['4']),
                         (('anon-a', 'a'), ('anon-b', 'b')))
        self.assertNotEqual(fights[0].session_stamp, fights[1].session_stamp)

    def test_the_last_sessions_players_read_as_they_did(self):
        analyzer = _run([_anon(3000, 3, 7), _anon(3001, 4, 8)])
        before = analyzer.current_encounter.players['4']
        self.assertEqual(before.get_display_name(), 'anon-b')
        for line in _session(5, EPOCH + 3600000) + _zone(1000) + [_anon(3000, 3, 8)]:
            analyzer.process_log_entry(analyzer.log_parser.parse_line(line))
        self.assertEqual(before.get_display_name(), 'anon-b')
        self.assertEqual(analyzer.current_encounter.players['3'].get_display_name(), 'anon')

    def test_a_member_the_log_names_reads_by_the_handle_and_the_letter_is_not_handed_on(self):
        fight = _run([_anon(3000, 3, 7), _anon(3001, 4, 8),
                      _changed(4000, 3, name="Later Char", handle="@later", character=3003),
                      _anon(5000, 5, 9)] + _fight(10000, (1, 3, 4, 5))).fight_history.fights[0]
        self.assertEqual(_names(fight), {'1': ('@brainsnorkel', ''), '3': ('@later', ''),
                                         '4': ('anon-b', 'b'), '5': ('anon-c', 'c')})

    def test_a_named_player_never_takes_a_letter(self):
        named = ('3000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1002,50,2547,0,'
                 'PLAYER_ALLY,T')
        # A name and no handle is a name all the same
        name_only = '3001,UNIT_ADDED,5,PLAYER,F,5,0,F,6,1,"Only A Name","",0,50,2547,0,PLAYER_ALLY,T'
        analyzer = _run([named, name_only, _anon(3002, 3, 7)])
        players = analyzer.current_encounter.players
        self.assertEqual([players[u].get_display_name() for u in ('2', '5', '3')],
                         ['@templar', 'Only A Name', 'anon'])
        self.assertEqual([players[u].kept_letter() for u in ('2', '5', '3')], ['', '', 'a'])
        self.assertFalse(analyzer.anon_letters.shown)


class TestCompanionsAndDeaths(unittest.TestCase):

    def test_a_companion_is_named_after_its_owners_letter(self):
        analyzer = _run([_anon(3000, 3, 7), _companion(3500, 24, 3, "@quiet's Companion")])
        enemies = analyzer.current_encounter.enemies
        self.assertEqual(enemies['24'].name, "anon's Companion")
        # The second member gives the first their letter, the companion too
        for line in [_anon(4000, 4, 8), _companion(4500, 25, 4, "@shy's Companion")]:
            analyzer.process_log_entry(analyzer.log_parser.parse_line(line))
        self.assertEqual((enemies['24'].name, enemies['25'].name),
                         ("anon-a's Companion", "anon-b's Companion"))

    def test_a_companions_row_reads_as_its_owners(self):
        fight = _run([_anon(3000, 3, 7), _anon(3001, 4, 8), _companion(3500, 24, 3)]
                     + _fight(10000, (1, 3, 4), [_hit(12000, 24, 50000)])).fight_history.fights[0]
        rows = [(p['unit_id'], p['name']) for p in fight.players]
        at = rows.index(('3', 'anon-a'))
        self.assertEqual(rows[at + 1], (f'c3-{ISOBEL}', "anon-a's Companion"))
        # A companion is no anonymous player, and carries no letter
        self.assertFalse(fight.players[at + 1].get('anon_letter'))

    def test_a_death_carries_the_name_and_the_letter(self):
        fight = _run([_anon(3000, 3, 7), _anon(3001, 4, 8)]
                     + _fight(10000, (1, 3, 4), [_died(15000, 4)])).fight_history.fights[0]
        recap = fight.death_recaps[0]
        self.assertEqual((recap['unit_id'], recap['name'], recap['anon_letter']),
                         ('4', 'anon-b', 'b'))

    def test_a_death_while_alone_is_anons_with_the_letter_kept(self):
        fight = _run([_anon(3000, 3, 7)]
                     + _fight(10000, (1, 3), [_died(15000, 3)])).fight_history.fights[0]
        recap = fight.death_recaps[0]
        self.assertEqual((recap['name'], recap['anon_letter']), ('anon', 'a'))
        named = _run(_fight(10000, (1,), [_died(15000, 1)])).fight_history.fights[0]
        self.assertEqual((named.death_recaps[0]['name'], named.death_recaps[0]['anon_letter']),
                         ('@brainsnorkel', ''))

    def test_a_death_before_the_second_member_came_reads_as_the_fights_rows(self):
        # They died as 'anon'; the second member joined before the fight
        # was listed, whose rows say anon-a
        fight = _run([_anon(3000, 3, 7)]
                     + _fight(10000, (1, 3), [_died(15000, 3), _anon(16000, 4, 8)])
                     ).fight_history.fights[0]
        self.assertEqual(_names(fight)['3'], ('anon-a', 'a'))
        recap = fight.death_recaps[0]
        self.assertEqual((recap['name'], recap['anon_letter']), ('anon-a', 'a'))

    def test_a_death_just_after_the_fight_carries_the_letter_too(self):
        # It joins the fight after its entry was built, so nothing reads it
        # again with the fight's rows
        fight = _run([_anon(3000, 3, 7), _anon(3001, 4, 8)]
                     + _fight(10000, (1, 3, 4)) + [_died(30050, 4)]).fight_history.fights[0]
        recap = fight.death_recaps[0]
        self.assertEqual((recap['unit_id'], recap['name'], recap['anon_letter']),
                         ('4', 'anon-b', 'b'))

    def test_a_death_joining_a_listed_fight_reads_as_its_rows(self):
        # Listed while they were the only one; a second member is seen in
        # the moment before a death that still counts for that fight
        fight = _run([_anon(3000, 3, 7)] + _fight(10000, (1, 3))
                     + [_anon(30020, 4, 8), _died(30050, 3)]).fight_history.fights[0]
        self.assertEqual(_names(fight)['3'], ('anon', 'a'))
        recap = fight.death_recaps[0]
        self.assertEqual((recap['name'], recap['anon_letter']), ('anon', 'a'))

    def test_a_member_named_after_dying_has_the_death_under_the_name(self):
        named = _changed(16000, 3, name="Later Char", handle="@later", character=3003)
        fight = _run([_anon(3000, 3, 7), _anon(3001, 4, 8)]
                     + _fight(10000, (1, 3, 4), [_died(15000, 3), named])).fight_history.fights[0]
        self.assertEqual(_names(fight)['3'], ('@later', ''))
        recap = fight.death_recaps[0]
        self.assertEqual((recap['unit_id'], recap['name'], recap['anon_letter']),
                         ('3', '@later', ''))


# --------------------------------------------------------------- readers --

def _row(unit_id, name, letter="", role="D", class_abbr="Sorc", **more):
    return {"unit_id": unit_id, "name": name, "anon_letter": letter, "role": role,
            "class_abbr": class_abbr, **more}


def _recap(unit_id, name, letter="", ms=5000):
    return {"unit_id": unit_id, "name": name, "anon_letter": letter, "time_ms": ms,
            "ability": "Claw", "killer": "Lord Falgravn", "events": []}


def _entry(session, players, recaps=(), time_dead=None, start_s=1000.0):
    """A wiped pull of Lord Falgravn in the logging session *session*."""
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = "Lord Falgravn"
    entry.zone_name = "Kyne's Aegis"
    entry.zone_id, entry.difficulty, entry.is_vet = "1196", "VETERAN", True
    entry.timestamp, entry.duration_s = "2026-11-04 20:10:00", 120.0
    entry.session_stamp = session
    entry.players = list(players)
    entry.death_recaps = list(recaps)
    entry.time_dead = dict(time_dead or {})
    entry.pull = {"boss": "Lord Falgravn", "bosses": ["Lord Falgravn"], "outcome": "wipe",
                  "health_left": 40.0, "health_start": 100.0,
                  "health": {"Lord Falgravn": [100.0, 40.0]}, "boss_died": False,
                  "players": 12, "dead_at_end": [], "local_dead_at_end": False,
                  "start_s": start_s, "end_s": start_s + 120.0, "zone": "1196|VETERAN",
                  "continues": False, "cut": False, "went_on": False}
    return entry


class TestTimeDeadOverARun(unittest.TestCase):
    """pull_outcome.what_ended: one anonymous member's time dead is one
    figure through the change of name and of unit id."""

    def test_an_anonymous_member_is_one_player_through_the_run(self):
        from pull_outcome import what_ended
        night = "261104200512"
        pulls = [
            # Alone, and plain anon
            [_entry(night, [_row("3", "anon", "a")], [_recap("3", "anon", "a")], {"3": 30000})],
            # A second member came: anon-a, and in the next zone unit 8
            [_entry(night, [_row("3", "anon-a", "a"), _row("4", "anon-b", "b")],
                    [_recap("3", "anon-a", "a"), _recap("4", "anon-b", "b")],
                    {"3": 20000, "4": 5000})],
            [_entry(night, [_row("8", "anon-a", "a", class_abbr="DK")],
                    [_recap("8", "anon-a", "a")], {"8": 10000})],
        ]
        ended = what_ended(pulls)
        first, second = (ANON, night, "a"), (ANON, night, "b")
        self.assertEqual(dict(ended["dead"]), {first: 60000, second: 5000})
        # Named as their latest fight names them, with its row
        self.assertEqual(ended["who"][first][0], "anon-a")
        self.assertEqual(ended["who"][first][1]["class_abbr"], "DK")
        # ...the latest with a row of theirs, where they did not die again
        pulls.append([_entry(night, [_row("3", "anon-a", "a")])])
        only_first = what_ended([pulls[0], pulls[3]])
        self.assertEqual(only_first["who"][first][0], "anon-a")
        self.assertEqual(what_ended([pulls[0]])["who"][first][0], "anon")

    def test_the_same_letter_of_another_session_is_another_player(self):
        from pull_outcome import what_ended
        pulls = [[_entry("261104200512", [_row("3", "anon-a", "a")],
                         [_recap("3", "anon-a", "a")], {"3": 30000})],
                 [_entry("261105190000", [_row("3", "anon-a", "a")],
                         [_recap("3", "anon-a", "a")], {"3": 20000})]]
        self.assertEqual(sorted(what_ended(pulls)["dead"].values()), [20000, 30000])

    def test_an_anon_with_no_letter_is_told_by_unit_id_as_before(self):
        from pull_outcome import what_ended
        pulls = [[_entry("261104200512", [_row("3", "anon"), _row("4", "anon")],
                         [_recap("3", "anon"), _recap("4", "anon")], {"3": 30000, "4": 20000})]]
        self.assertEqual(dict(what_ended(pulls)["dead"]), {(ANON, "3"): 30000, (ANON, "4"): 20000})

    def test_the_run_names_a_lettered_member_with_role_and_class(self):
        from pull_outcome import run_details, runs
        fight = _entry("261104200512",
                       [_row("3", "anon-a", "a", role="T", class_abbr="DK"), _row("1", "@me")],
                       [_recap("3", "anon-a", "a"), _recap("1", "@me")], {"3": 90000, "1": 40000})
        lines = run_details(runs([fight])[0], longest_dead=True)
        self.assertEqual(lines[-1], "Most time dead: anon-a (T, DK) 1:30, @me 40s")


class TestTheRecapsPlayers(unittest.TestCase):

    def test_a_lettered_member_with_a_finding_is_counted_once(self):
        import session_recap
        night = "261104200512"
        issue = {"build_issues": [{"title": "No food"}]}
        fights = [_entry(night, [_row("3", "anon", "a", **issue)]),
                  _entry(night, [_row("3", "anon-a", "a", **issue),
                                 _row("4", "anon-b", "b", **issue)]),
                  _entry(night, [_row("9", "anon-a", "a", **issue)])]
        self.assertEqual(session_recap._flagged_players(fights), 2)
        # With no letter kept, each unit id is a player, as before
        for fight in fights:
            for row in fight.players:
                row["anon_letter"] = ""
        self.assertEqual(session_recap._flagged_players(fights), 3)


class TestTheDpsGraphsTicks(unittest.TestCase):

    def test_a_lettered_members_tick_is_kept_by_session_and_letter(self):
        from gui.dps_graph import ANON_KEY, entry_legend_key, legend_key
        night = "261104200512"
        first = legend_key(_row("3", "anon", "a"), "Kyne's Aegis", night)
        self.assertTrue(first.startswith(ANON_KEY))
        # The same through the change of name, the unit id and the zone
        self.assertEqual(legend_key(_row("9", "anon-a", "a"), "Sunspire", night), first)
        self.assertNotEqual(legend_key(_row("3", "anon-b", "b"), "Kyne's Aegis", night), first)
        self.assertNotEqual(legend_key(_row("3", "anon-a", "a"), "Kyne's Aegis", "261105190000"),
                            first)
        # No letter: the zone and the unit id, as before; a handle its own
        self.assertEqual(legend_key(_row("3", "anon"), "Kyne's Aegis", night), "Kyne's Aegis/3")
        self.assertEqual(legend_key(_row("3", "@tank", "a"), "Kyne's Aegis", night), "@tank")
        entry = _entry(night, [_row("3", "anon-a", "a")])
        self.assertEqual(entry_legend_key(entry.players[0], entry), first)


if __name__ == '__main__':
    unittest.main()
