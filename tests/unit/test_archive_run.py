#!/usr/bin/env python3
"""An Infinite Archive run followed from the log (issue #454): the arc, cycle
and stage counted from the stage ends, the count not told from where it
cannot be right any more, and the place on each fight's entry."""

import unittest

from archive_run import (
    ArchiveRuns,
    begins_now,
    boss_of_count,
    boss_of_map,
    cycle_of,
    cycle_text,
    is_archive,
    place,
    place_of,
    place_text,
    same_cycle,
)
from esolog_tail import ESOLogAnalyzer, FightHistory

RUN = "1792579003000"


def _where(tracker, at_ms):
    found = tracker.place_at(at_ms)
    return found and (found["arc"], found["cycle"], found["stage"])


class TestThePlace(unittest.TestCase):

    def test_three_stages_a_cycle_and_five_cycles_an_arc(self):
        for done, expected in ((0, (1, 1, 1)), (1, (1, 1, 2)), (2, (1, 1, 3)), (3, (1, 2, 1)),
                               (14, (1, 5, 3)), (15, (2, 1, 1)), (44, (3, 5, 3)),
                               # The longest run measured: 99 stages done
                               (99, (7, 4, 1))):
            found = place(RUN, done)
            self.assertEqual((found["arc"], found["cycle"], found["stage"]), expected, done)
            self.assertEqual(found["run"], RUN)

    def test_whose_stage_ended(self):
        self.assertEqual([boss_of_count(done) for done in (1, 2, 3, 6, 14, 15, 18, 30)],
                         ["", "", "cycle", "cycle", "", "arc", "cycle", "arc"])

    def test_the_bosses_maps(self):
        self.assertEqual(boss_of_map("Art/maps/apocrypha/u40_tomeHold_Boss1"), "cycle")
        self.assertEqual(boss_of_map("u40_tomeHold_Boss2"), "arc")
        self.assertEqual(boss_of_map("Art/maps/apocrypha/u40_tomeHold_Bundle6"), "")
        self.assertEqual(boss_of_map("Art/maps/apocrypha/u40_tomeHold_Secret2"), "")
        self.assertIsNone(boss_of_map(""))
        self.assertIsNone(boss_of_map(None))

    def test_the_words(self):
        found = place(RUN, 7)
        self.assertEqual(cycle_text(found), "Arc 1 · Cycle 3")
        self.assertEqual(place_text(found), "Arc 1 · Cycle 3 · Stage 2")

    def test_the_zone(self):
        self.assertTrue(is_archive("1436"))
        self.assertTrue(is_archive(1436))
        self.assertFalse(is_archive("1121"))
        self.assertFalse(is_archive(""))
        self.assertFalse(is_archive(None))

    def test_an_entry_without_a_place(self):
        from types import SimpleNamespace
        old = SimpleNamespace()  # an entry from before the place was kept
        self.assertIsNone(place_of(old))
        self.assertIsNone(cycle_of(old))
        placed = SimpleNamespace(archive=place(RUN, 7))
        self.assertEqual(cycle_of(placed), (RUN, 1, 3))

    def test_two_fights_of_one_cycle(self):
        from types import SimpleNamespace

        def at(done, run=RUN):
            return SimpleNamespace(archive=place(run, done) if done is not None else None)

        self.assertTrue(same_cycle(at(6), at(8)))
        self.assertFalse(same_cycle(at(8), at(9)))
        self.assertFalse(same_cycle(at(8), at(8, "1792579999000")))
        # A fight with no place says nothing, in the Archive or out of it
        self.assertTrue(same_cycle(at(8), at(None)))
        self.assertTrue(same_cycle(at(None), at(8)))
        self.assertTrue(same_cycle(at(None), SimpleNamespace()))


class TestTheRun(unittest.TestCase):

    def test_no_run_no_place(self):
        self.assertIsNone(ArchiveRuns().place_at(1000))

    def test_a_fight_has_the_place_the_count_gives_as_it_begins(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        # Before the run's first line: in no run
        self.assertIsNone(tracker.place_at(2999))
        self.assertEqual(_where(tracker, 3000), (1, 1, 1))
        tracker.stage_end(RUN, 20000)
        # The stage ended while its last fight was open: the fight is that
        # stage's, the next one the next stage's
        self.assertEqual(_where(tracker, 15000), (1, 1, 1))
        self.assertEqual(_where(tracker, 20000), (1, 1, 2))
        self.assertEqual(_where(tracker, 25000), (1, 1, 2))
        tracker.stage_end(RUN, 40000)
        tracker.stage_end(RUN, 60000)
        self.assertEqual(_where(tracker, 45000), (1, 1, 3))
        self.assertEqual(_where(tracker, 61000), (1, 2, 1))

    def test_the_same_begin_again_keeps_the_count(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        tracker.stage_end(RUN, 20000)
        tracker.begin(RUN, 21000)
        self.assertEqual(_where(tracker, 25000), (1, 1, 2))

    def test_a_new_run_starts_at_its_first_stage(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        for at in (20000, 40000, 60000, 80000):
            tracker.stage_end(RUN, at)
        tracker.begin("1792579999000", 100000)
        found = tracker.place_at(101000)
        self.assertEqual((found["run"], found["arc"], found["cycle"], found["stage"]),
                         ("1792579999000", 1, 1, 1))

    def test_a_new_session_ends_the_count(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        for at in (20000, 40000, 60000, 80000):
            tracker.stage_end(RUN, at)
        tracker.new_session()
        self.assertIsNone(tracker.place_at(500))
        # Not when the run is named again either, by a stage end, an INIT or
        # its BEGIN: stages can have ended that no line was written for
        tracker.stage_end(RUN, 9000)
        tracker.init(RUN)
        tracker.begin(RUN, 9500)
        self.assertIsNone(tracker.place_at(500))
        self.assertIsNone(tracker.place_at(10000))
        # The next run is read from its first line
        tracker.begin("1792579999000", 20000)
        self.assertEqual(_where(tracker, 21000), (1, 1, 1))

    def test_a_run_begun_before_the_session_is_not_at_its_first_stage(self):
        # Its BEGIN written again in the new session has the old start,
        # which is the run's key: the same run, some stages in
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        tracker.stage_end(RUN, 20000)
        tracker.new_session()
        tracker.begin(RUN, 500)
        self.assertIsNone(tracker.place_at(1000))

    def test_a_begin_written_as_its_run_starts_begins_the_count(self):
        # The session read again by the same engine: the run followed, and
        # its first line once more
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000, True)
        tracker.stage_end(RUN, 20000)
        tracker.new_session()
        tracker.begin(RUN, 3000, True)
        self.assertEqual(_where(tracker, 4000), (1, 1, 1))
        tracker.stage_end(RUN, 20000)
        self.assertEqual(_where(tracker, 25000), (1, 1, 2))
        # A line far from its run's start names a run with stages done: no
        # count for another run, and nothing changes for the one followed
        tracker.begin(RUN, 30000, False)
        self.assertEqual(_where(tracker, 31000), (1, 1, 2))
        tracker.begin("1792570000000", 40000, False)
        self.assertIsNone(tracker.place_at(41000))
        self.assertEqual(tracker.run, "1792570000000")

    def test_whether_a_begin_is_written_as_its_run_starts(self):
        epoch = int(RUN) - 3000
        self.assertTrue(begins_now(RUN, epoch, 3000))
        # The furthest measured, 2,061 ms after and 1,478 before
        self.assertTrue(begins_now(RUN, epoch, 3000 - 2061))
        self.assertTrue(begins_now(RUN, epoch, 3000 + 1478))
        self.assertTrue(begins_now(RUN, epoch, 13000))
        self.assertFalse(begins_now(RUN, epoch, 13001))
        # The shortest stage measured: a run one stage in
        self.assertFalse(begins_now(RUN, epoch, 3000 + 27470))
        self.assertFalse(begins_now(RUN, epoch + 600000, 1500))
        # No session's clock, or a key that is no time
        self.assertIsNone(begins_now(RUN, None, 3000))
        self.assertIsNone(begins_now("", epoch, 3000))
        self.assertIsNone(begins_now("a run", epoch, 3000))

    def test_stages_ended_between_two_sessions_give_no_wrong_place(self):
        # Four stages read, a cycle's three ended with the log off, and the
        # next six on their true maps: a count gone on from four would pass
        # the cycle boss's map and tell each fight a cycle too early
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        for done in range(1, 5):
            tracker.stage_end(RUN, 3000 + done * 1000, boss_of_count(done))
        tracker.new_session()
        tracker.init(RUN)
        for done in range(8, 14):
            tracker.stage_end(RUN, done * 1000, boss_of_count(done))
            self.assertIsNone(tracker.place_at(done * 1000 + 500), done)

    def test_a_zone_change_ends_the_count_from_there(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        tracker.stage_end(RUN, 20000)
        tracker.leave(30000)
        # A fight begun before the line keeps its place
        self.assertEqual(_where(tracker, 25000), (1, 1, 2))
        self.assertIsNone(tracker.place_at(30000))
        # Back in the run, named by a stage end of its own and by an INIT:
        # stages can have ended while the player was out of the zone
        tracker.stage_end(RUN, 40000)
        tracker.init(RUN)
        self.assertIsNone(tracker.place_at(41000))
        self.assertEqual(_where(tracker, 25000), (1, 1, 2))
        # A second zone change does not move where the count stopped
        tracker.leave(50000)
        self.assertIsNone(tracker.place_at(35000))

    def test_a_zone_change_with_no_run_is_nothing(self):
        tracker = ArchiveRuns()
        tracker.leave(500)
        tracker.begin(RUN, 3000)
        self.assertEqual(_where(tracker, 4000), (1, 1, 1))

    def test_another_run_after_the_one_left_has_no_place(self):
        # The run left was never ended; the next fights are a run's that was
        # under way, which no BEGIN is written for
        other = "1792570000000"
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        for at in (20000, 40000, 60000, 80000):
            tracker.stage_end(RUN, at)
        tracker.leave(85000)
        self.assertIsNone(tracker.place_at(90000))
        tracker.stage_end(other, 95000)
        self.assertIsNone(tracker.place_at(90000))
        self.assertIsNone(tracker.place_at(96000))
        self.assertEqual(tracker.run, other)

    def test_init_says_which_run_the_archive_is_in(self):
        other = "1792570000000"
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        tracker.stage_end(RUN, 20000)
        # The run followed, with no zone change before: nothing changes
        tracker.init(RUN)
        self.assertEqual(_where(tracker, 25000), (1, 1, 2))
        # Another run, without a zone change: its count is not known
        tracker.init(other)
        self.assertIsNone(tracker.place_at(25000))
        self.assertEqual(tracker.run, other)
        tracker.stage_end(other, 30000)
        self.assertIsNone(tracker.place_at(31000))
        # No run
        tracker.begin(RUN, 40000)
        self.assertEqual(_where(tracker, 41000), (1, 1, 1))
        tracker.init("0")
        self.assertIsNone(tracker.place_at(41000))
        self.assertIsNone(tracker.run)

    def test_a_run_whose_beginning_was_not_read_has_no_place(self):
        tracker = ArchiveRuns()
        tracker.stage_end(RUN, 20000)
        self.assertIsNone(tracker.place_at(25000))
        tracker.new_session()
        tracker.stage_end(RUN, 5000)
        self.assertIsNone(tracker.place_at(6000))
        # The next run is read from its first line
        tracker.begin("1792579999000", 7000)
        self.assertEqual(_where(tracker, 8000), (1, 1, 1))

    def test_a_stage_end_of_another_run_than_the_one_followed(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        tracker.stage_end("1792570000000", 20000)
        self.assertIsNone(tracker.place_at(25000))

    def test_no_place_after_the_runs_end(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        tracker.stage_end(RUN, 20000)
        tracker.end(30000)
        # The fight the run ended in keeps its place
        self.assertEqual(_where(tracker, 25000), (1, 1, 2))
        self.assertIsNone(tracker.place_at(30000))
        self.assertIsNone(tracker.place_at(31000))
        tracker.new_session()
        self.assertIsNone(tracker.place_at(100))

    def test_the_count_is_dropped_where_the_map_says_otherwise(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        tracker.stage_end(RUN, 20000, "")
        tracker.stage_end(RUN, 40000, "")
        tracker.stage_end(RUN, 60000, "cycle")
        self.assertEqual(_where(tracker, 61000), (1, 2, 1))
        tracker.stage_end(RUN, 80000, "")
        # A stage missed: the count says an ordinary stage ended, on the
        # cycle boss's map
        tracker.stage_end(RUN, 90000, "cycle")
        # A fight begun before that stage end keeps the place its
        # neighbours were listed with; one begun from it on has none
        self.assertEqual(_where(tracker, 85000), (1, 2, 2))
        self.assertIsNone(tracker.place_at(90000))
        self.assertIsNone(tracker.place_at(91000))
        # ... and none after a stage end that agrees again by chance:
        # nothing says how far the run is
        tracker.stage_end(RUN, 95000, "cycle")
        self.assertIsNone(tracker.place_at(96000))
        # ... nor in the next session, the run named again
        tracker.new_session()
        tracker.stage_end(RUN, 5000, "")
        self.assertIsNone(tracker.place_at(100))
        self.assertIsNone(tracker.place_at(6000))

    def test_an_ordinary_map_where_the_count_has_a_boss(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        for at in (20000, 40000):
            tracker.stage_end(RUN, at, "")
        tracker.stage_end(RUN, 60000, "")
        self.assertEqual(_where(tracker, 45000), (1, 1, 3))
        self.assertIsNone(tracker.place_at(61000))

    def test_a_stage_end_with_no_map_known_is_taken_as_counted(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        for at in (20000, 40000, 60000):
            tracker.stage_end(RUN, at, None)
        self.assertEqual(_where(tracker, 61000), (1, 2, 1))

    def test_an_arc_bosss_stage(self):
        tracker = ArchiveRuns()
        tracker.begin(RUN, 3000)
        for done in range(1, 16):
            tracker.stage_end(RUN, 3000 + done * 1000, boss_of_count(done))
        self.assertEqual(_where(tracker, 17500), (1, 5, 3))
        self.assertEqual(_where(tracker, 18000), (2, 1, 1))


EPOCH = 1792579000000


def _player(unit_id):
    return f"{unit_id},20000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _mob(health):
    return f"70,{health}/1000000,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"


def _fight(start, end=None, stage_end=None, run=RUN):
    """BEGIN_COMBAT at *start*, a hit, and END_COMBAT at *end*; a stage's
    end of *run* written at *stage_end*, inside the fight."""
    end = end or start + 4000
    lines = [f"{start},BEGIN_COMBAT", _hit(start + 1000)]
    if stage_end is not None:
        lines.append(f"{stage_end},ENDLESS_DUNGEON_STAGE_END,1,{run}")
    return lines + [f"{end},END_COMBAT"]


def _hit(at):
    return (f"{at},COMBAT_EVENT,DAMAGE,PHYSICAL,1,100000,0,900,12345,"
            f"{_player(1)},{_mob(900000)}")


def _zone(at, zone_id, name, difficulty="NORMAL"):
    return [f'{at},ZONE_CHANGED,{zone_id},"{name}",{difficulty}',
            f'{at + 10},UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@me",1001,50,3225,0,PLAYER_ALLY,T',
            f'{at + 20},UNIT_ADDED,70,MONSTER,F,0,1000000,F,0,0,"Dreadhorn Scrapper","",0,50,160,0,HOSTILE,F',
            f'{at + 30},ABILITY_INFO,12345,"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F']


def _map(at, texture):
    return f'{at},MAP_CHANGED,2407,"Infinite Archive","Art/maps/apocrypha/{texture}"'


BEGIN_LOG = f'5,BEGIN_LOG,{EPOCH},15,"NA Megaserver","en","eso.live.12.1"'
ARCHIVE = [BEGIN_LOG] + _zone(1000, 1436, "Infinite Archive")


def _fights(lines):
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    for line in lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer.fight_history.fights


def _places(fights):
    return [fight.archive and (fight.archive["arc"], fight.archive["cycle"], fight.archive["stage"])
            for fight in fights]


class TestTheFightsOfARun(unittest.TestCase):

    def test_each_fight_has_its_arc_cycle_and_stage(self):
        fights = _fights(
            ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F", _map(3500, "u40_tomeHold_Bundle6")]
            + _fight(10000)
            # The stage's end comes while its last fight is open
            + _fight(30000, 40000, stage_end=35000)
            + _fight(60000, stage_end=62000)
            + [_map(70000, "u40_tomeHold_Boss1")]
            + _fight(80000, stage_end=83000)
            + [_map(90000, "u40_tomeHold_Bundle3")]
            + _fight(100000))
        self.assertEqual(_places(fights),
                         [(1, 1, 1), (1, 1, 1), (1, 1, 2), (1, 1, 3), (1, 2, 1)])
        self.assertEqual({fight.archive["run"] for fight in fights}, {RUN})

    def test_no_place_outside_the_archive(self):
        fights = _fights(
            ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"] + _fight(10000)
            + _zone(50000, 1413, "Apocrypha", "NONE") + _fight(60000))
        self.assertEqual(_places(fights), [(1, 1, 1), None])

    def test_no_place_in_the_archive_outside_a_run(self):
        self.assertEqual(_places(_fights(ARCHIVE + _fight(10000))), [None])

    def test_no_place_in_a_run_that_began_before_the_log(self):
        fights = _fights(ARCHIVE + _fight(10000, stage_end=12000) + _fight(30000))
        self.assertEqual(_places(fights), [None, None])

    def test_no_place_after_the_runs_end(self):
        fights = _fights(
            ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"] + _fight(10000)
            + ["20000,ENDLESS_DUNGEON_END,1,17000,1000,F"] + _fight(30000))
        self.assertEqual(_places(fights), [(1, 1, 1), None])

    def test_no_place_in_the_next_session(self):
        session = [f'7,BEGIN_LOG,{EPOCH + 600000},15,"NA Megaserver","en","eso.live.12.1"']
        first = (ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]
                 + _fight(10000, stage_end=12000) + session + _zone(1000, 1436, "Infinite Archive"))
        # Back in the run with the log on again: stages can have ended that
        # no line was written for, and its own stage ends do not say
        fights = _fights(first + _fight(5000) + _fight(20000, stage_end=22000) + _fight(40000))
        self.assertEqual(_places(fights), [(1, 1, 1), None, None, None])
        # ... nor does the INIT a 12.1 game writes of the run
        fights = _fights(first + [f"1500,ENDLESS_DUNGEON_INIT,1,{RUN},F"] + _fight(5000))
        self.assertEqual(_places(fights), [(1, 1, 1), None])
        # The session's own line ends the count, with no zone's line after
        # it: its times start again, under those of the stage ends read
        fights = _fights(ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]
                         + _fight(10000, stage_end=12000) + session + _fight(5000))
        self.assertEqual(_places(fights), [(1, 1, 1), None])
        # A run begun in the new session is counted from its first line,
        # which is written as it starts
        new = str(EPOCH + 600000 + 1500)
        fights = _fights(first + [f"1500,ENDLESS_DUNGEON_BEGIN,1,{new},F"] + _fight(5000))
        self.assertEqual(_places(fights), [(1, 1, 1), (1, 1, 1)])
        self.assertEqual(fights[-1].archive["run"], new)
        # A BEGIN for a run that started minutes before the line, the old
        # run's or another's, is no beginning: stages are done
        for old in (RUN, "1792579100000"):
            fights = _fights(first + [f"1500,ENDLESS_DUNGEON_BEGIN,1,{old},F"] + _fight(5000))
            self.assertEqual(_places(fights), [(1, 1, 1), None], old)

    def test_a_session_read_twice_by_one_engine_has_its_places_both_times(self):
        # The log file gone at one look and back at the next: the app reads
        # the session again with the same engine
        session = (ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]
                   + _fight(10000, stage_end=12000) + _fight(30000))
        fights = _fights(session + session + _fight(50000, stage_end=52000) + _fight(70000))
        self.assertEqual(_places(fights), [(1, 1, 1), (1, 1, 2), (1, 1, 1), (1, 1, 2),
                                           (1, 1, 2), (1, 1, 3)])

    def test_a_stage_end_on_the_wrong_map_drops_the_count(self):
        fights = _fights(
            ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F", _map(3500, "u40_tomeHold_Boss1")]
            # The first stage of a run does not end on a boss's map: lines
            # of the run are missing. The fight open at that stage end
            # began before it
            + _fight(10000, stage_end=12000) + _fight(30000))
        self.assertEqual(_places(fights), [(1, 1, 1), None])

    def test_a_stage_end_before_any_map_is_taken_as_counted(self):
        # A zone's maps start over: the stage end has none to be held to
        fights = _fights(
            ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]
            + _fight(10000, stage_end=12000) + _fight(30000, stage_end=32000)
            + _fight(50000, stage_end=52000) + _fight(70000))
        self.assertEqual(_places(fights), [(1, 1, 1), (1, 1, 2), (1, 1, 3), (1, 2, 1)])

    def test_a_fight_the_game_cut_in_two_keeps_the_place_it_began_in(self):
        # END_COMBAT and BEGIN_COMBAT inside one fight, the stage's end
        # between its two parts: one fight, of the stage it began in
        fights = _fights(
            ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]
            + ["10000,BEGIN_COMBAT", _hit(11000), "13000,END_COMBAT",
               f"13050,ENDLESS_DUNGEON_STAGE_END,1,{RUN}", _hit(13100),
               "13200,BEGIN_COMBAT", _hit(13500), "15000,END_COMBAT"]
            + _fight(30000))
        self.assertEqual(_places(fights), [(1, 1, 1), (1, 1, 2)])

    def test_the_run_left_does_not_give_its_place_to_another_runs_fights(self):
        # Four stages of a run that is never ended, a walk out and back in,
        # and the fights are a run's that was under way, which the game
        # writes no BEGIN for
        other = "1792570000000"
        left = ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]
        for start in (10000, 30000, 50000, 70000):
            left += _fight(start, stage_end=start + 2000)
        left += (_zone(90000, 1413, "Apocrypha", "NONE")
                 + _zone(100000, 1436, "Infinite Archive"))
        again = (_fight(110000) + _fight(130000, stage_end=132000, run=other)
                 + _fight(150000))
        placed = [(1, 1, 1), (1, 1, 2), (1, 1, 3), (1, 2, 1)]
        # A game before 12.1 says nothing on entering
        self.assertEqual(_places(_fights(left + again)), placed + [None, None, None])
        # 12.1 names the run
        named = [f"101000,ENDLESS_DUNGEON_INIT,1,{other},F"]
        self.assertEqual(_places(_fights(left + named + again)), placed + [None, None, None])
        # ... or says there is none
        none = ["101000,ENDLESS_DUNGEON_INIT,1,0,T"]
        self.assertEqual(_places(_fights(left + none + _fight(110000))), placed + [None])

    def test_back_in_the_run_that_was_left(self):
        left = (ARCHIVE + [f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]
                + _fight(10000, stage_end=12000)
                + _zone(90000, 1413, "Apocrypha", "NONE")
                + _zone(100000, 1436, "Infinite Archive"))
        # No place from the zone change on: stages can have ended while the
        # player was out, and the run's own stage ends do not say
        fights = _fights(left + _fight(110000) + _fight(130000, stage_end=132000)
                         + _fight(150000))
        self.assertEqual(_places(fights), [(1, 1, 1), None, None, None])
        # ... nor does a 12.1 game's INIT
        fights = _fights(left + [f"101000,ENDLESS_DUNGEON_INIT,1,{RUN},F"] + _fight(110000))
        self.assertEqual(_places(fights), [(1, 1, 1), None])


class TestTheLines(unittest.TestCase):

    def test_the_end_line(self):
        from eso_log_structures import EndlessDungeonEndEntry
        parsed = EndlessDungeonEndEntry.parse("4989677,ENDLESS_DUNGEON_END,1,4926000,132000,F")
        self.assertEqual((parsed.line_number, parsed.dungeon_id, parsed.duration_ms, parsed.score),
                         (4989677, 1, 4926000, 132000))

    def test_the_init_line(self):
        from eso_log_structures import EndlessDungeonInitEntry
        none = EndlessDungeonInitEntry.parse("1630,ENDLESS_DUNGEON_INIT,1,0,T")
        self.assertEqual((none.line_number, none.start_time_ms, none.unknown_boolean),
                         (1630, 0, True))
        going = EndlessDungeonInitEntry.parse(f"3104552,ENDLESS_DUNGEON_INIT,1,{RUN},F")
        self.assertEqual((going.start_time_ms, going.unknown_boolean), (int(RUN), False))
        self.assertIsNone(EndlessDungeonInitEntry.parse("1630,ENDLESS_DUNGEON_INIT,1"))
        # The engine is handed the run as the stage ends write it
        entry = ESOLogAnalyzer().log_parser.parse_line(f"3104552,ENDLESS_DUNGEON_INIT,1,{RUN},F")
        self.assertEqual((entry.event_type, entry.timestamp, entry.fields[1]),
                         ("ENDLESS_DUNGEON_INIT", 3104552, RUN))

    def test_the_old_parser_reads_the_two_lines_as_the_new_one_does(self):
        # Their third field is the dungeon's id and no time: the entry has
        # the line's own, and the run or the length is its second field
        from esolog_tail import ESOLogEntry
        new = ESOLogAnalyzer().log_parser.parse_line
        for line in ("4989677,ENDLESS_DUNGEON_END,1,4926000,132000,F",
                     f"3104552,ENDLESS_DUNGEON_INIT,1,{RUN},F", "1630,ENDLESS_DUNGEON_INIT,1,0,T"):
            old = ESOLogEntry.parse(line)
            self.assertEqual((old.event_type, old.timestamp, old.fields),
                             (new(line).event_type, new(line).timestamp, new(line).fields), line)
        self.assertEqual(ESOLogEntry.parse(f"3104552,ENDLESS_DUNGEON_INIT,1,{RUN},F").fields[1], RUN)


def _boss_fight(boss, outcome, done=None, zone="1436|NORMAL"):
    from types import SimpleNamespace
    return SimpleNamespace(
        pull={"boss": boss, "bosses": [boss], "outcome": outcome, "zone": zone,
              "continues": False, "cut": False, "went_on": False},
        archive=place(RUN, done) if done is not None else None)


class TestABossMetAgainInALaterCycle(unittest.TestCase):
    """A block in the Archive is a whole run, and a boss's name comes again
    arcs later: another encounter (pull_outcome.runs and mark_context)."""

    def test_the_group_went_on_from_a_boss_it_lost_sight_of(self):
        from pull_outcome import mark_context
        lost = _boss_fight("Shadowrend", "unseen", 8)
        other = _boss_fight("Marauder Bittog", "kill", 11)
        self.assertEqual(mark_context([lost, other]), [lost])
        self.assertTrue(lost.pull["went_on"])
        # The boss's name again, fifteen stages on: the fight is not sent
        # again, and still says the group went on
        again = _boss_fight("Shadowrend", "kill", 23)
        self.assertEqual(mark_context([lost, other, again]), [])
        self.assertTrue(lost.pull["went_on"])
        # Back at the boss in the cycle it was lost in: the group did not go on
        back = _boss_fight("Shadowrend", "kill", 8)
        self.assertEqual(mark_context([lost, other, back]), [lost])
        self.assertFalse(lost.pull["went_on"])

    def test_a_fight_with_no_place_is_the_boss_as_before(self):
        from pull_outcome import mark_context
        # Outside the Archive, and in it where the count is not told
        for done in (None, 8):
            lost = _boss_fight("Shadowrend", "unseen", done)
            other = _boss_fight("Marauder Bittog", "kill")
            again = _boss_fight("Shadowrend", "kill")
            mark_context([lost, other])
            self.assertTrue(lost.pull["went_on"], done)
            self.assertEqual(mark_context([lost, other, again]), [lost], done)
            self.assertFalse(lost.pull["went_on"], done)

    def test_a_wipe_and_its_kill_are_one_run_when_one_has_no_place(self):
        from pull_outcome import runs
        wipe, kill = _boss_fight("Shadowrend", "wipe", 8), _boss_fight("Shadowrend", "kill")
        self.assertEqual([len(run) for run in runs([wipe, kill])], [2])
        first, second = _boss_fight("Shadowrend", "wipe"), _boss_fight("Shadowrend", "wipe", 8)
        self.assertEqual([len(run) for run in runs([first, second])], [2])
        # Two places that differ part them, as two bosses do
        later = _boss_fight("Shadowrend", "kill", 23)
        self.assertEqual([len(run) for run in runs([wipe, later])], [1, 1])


if __name__ == "__main__":
    unittest.main()
