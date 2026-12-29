#!/usr/bin/env python3
"""A boss's pulls over an evening of new instances (evening_pulls): what one
evening is, which pulls are of one boss, and the line that counts them. The
evenings are shaped as the maintainer's Sunspire nights of 2026-11-11 and
2026-12-22 were, a new instance after each death."""

import unittest
from datetime import datetime, timedelta

from evening_pulls import evening_of, evenings, instance_count, tallies, tally_text
from fight_history import FightHistoryEntry

NIGHT = datetime(2026, 12, 22, 21, 0)  # noqa: DTZ001  the log's local time


def _pull(boss, outcome, health, bosses=None, **facts):
    pull = {"boss": boss, "bosses": bosses or [boss], "outcome": outcome, "health_left": health,
            "health_start": 100.0, "health": {boss: [100.0, health]}, "players": 12,
            "dead_at_end": [], "zone": "1121|VETERAN", "continues": False, "cut": False,
            "went_on": False}
    pull.update(facts)
    return pull


def _fight(minute, run, pull=None, zone_id="1121", zone="Sunspire", difficulty="VETERAN"):
    """A fight of 60 s, *minute* minutes into the night, in the *run*-th
    instance; '' for one whose run the log did not give."""
    entry = FightHistoryEntry()
    entry.zone_id, entry.zone_name, entry.difficulty = zone_id, zone, difficulty
    entry.timestamp = (NIGHT + timedelta(minutes=minute)).strftime("%Y-%m-%d %H:%M:%S")
    entry.duration_s = 60.0
    entry.trial_run = str(1797936463843 + run) if run else ""
    entry.pull = pull
    entry.boss_name = pull["boss"] if pull else "Alkosh's Roar"
    return entry


def _night(*pulls):
    """Trash and one pull in each instance, ten minutes apart: (boss,
    outcome, health) per instance, None for one with no pull."""
    fights = []
    for run, pull in enumerate(pulls, 1):
        fights.append(_fight(run * 10, run))
        if pull is not None:
            fights.append(_fight(run * 10 + 3, run, _pull(*pull)))
    return fights


def _texts(fights):
    return [tally_text(tally) for evening in evenings(fights) for tally in tallies(evening)]


class TestTheLine(unittest.TestCase):

    def test_pulls_in_new_instances_are_counted_together(self):
        fights = _night(("Lokkestiiz", "wipe", 50.0), None, ("Lokkestiiz", "wipe", 15.0))
        self.assertEqual(_texts(fights), ["Lokkestiiz: 2 pulls in 2 instances, best 15%"])

    def test_a_kill_does_not_end_the_count(self):
        fights = _night(("Lokkestiiz", "kill", 0.0), ("Lokkestiiz", "wipe", 50.0),
                        ("Lokkestiiz", "wipe", 15.0))
        self.assertEqual(_texts(fights), [
            "Lokkestiiz: 3 pulls in 3 instances, 1 kill, best of the others 15%"])

    def test_one_pull_beside_the_kills_is_the_other(self):
        fights = _night(("Lokkestiiz", "kill", 0.0), ("Lokkestiiz", "wipe", 57.0),
                        ("Lokkestiiz", "kill", 0.0))
        self.assertEqual(_texts(fights), [
            "Lokkestiiz: 3 pulls in 3 instances, 2 kills, the other at 57%"])

    def test_kills_alone(self):
        fights = _night(("Yolnahkriin", "kill", 0.0), ("Yolnahkriin", "kill", 0.0))
        self.assertEqual(_texts(fights), ["Yolnahkriin: 2 pulls in 2 instances, 2 kills"])

    def test_wipes_that_keep_ending_in_one_band(self):
        fights = _night(*(("Lokkestiiz", "wipe", health) for health in (41.0, 44.0, 47.0, 49.0)))
        self.assertEqual(_texts(fights), [
            "Lokkestiiz: 4 pulls in 4 instances, best 41%, 4 wipes at 40 to 50%"])

    def test_a_pull_the_log_cut_in_two_is_one(self):
        fights = [_fight(0, 1, _pull("Lokkestiiz", "wipe", 60.0)),
                  _fight(2, 1, _pull("Lokkestiiz", "wipe", 40.0, continues=True)),
                  _fight(20, 2, _pull("Lokkestiiz", "wipe", 70.0))]
        self.assertEqual(_texts(fights), ["Lokkestiiz: 2 pulls in 2 instances, best 40%"])

    def test_known_twins_say_whose_health_is_the_best(self):
        def twins(boss, health):
            return _pull(boss, "wipe", health, ["Count Ryelaz", "Zilyesset"],
                         zone="1478|VETERAN", encounter_id="lucent-citadel-twins")
        fights = [_fight(0, 1, twins("Count Ryelaz", 40.0), "1478", "Lucent Citadel"),
                  _fight(20, 2, twins("Zilyesset", 54.0), "1478", "Lucent Citadel")]
        self.assertEqual(_texts(fights), [
            "Count Ryelaz and Zilyesset: 2 pulls in 2 instances, best Count Ryelaz 40%"])


class TestOneBoss(unittest.TestCase):

    def test_a_boss_pulled_in_one_instance_has_no_line(self):
        fights = [_fight(0, 1, _pull("Nahviintaas", "wipe", 69.0)),
                  _fight(5, 1, _pull("Nahviintaas", "wipe", 40.0)),
                  _fight(20, 2)]
        self.assertEqual(_texts(fights), [])

    def test_the_bosses_between_two_pulls_do_not_part_them(self):
        fights = []
        for run in (1, 2):
            fights += [_fight(run * 30, run, _pull("Lokkestiiz", "kill", 0.0)),
                       _fight(run * 30 + 5, run, _pull("Yolnahkriin", "kill", 0.0)),
                       _fight(run * 30 + 10, run, _pull("Nahviintaas", "wipe", 60.0 - run))]
        self.assertEqual(_texts(fights), [
            "Lokkestiiz: 2 pulls in 2 instances, 2 kills",
            "Yolnahkriin: 2 pulls in 2 instances, 2 kills",
            "Nahviintaas: 2 pulls in 2 instances, best 58%"])

    def test_bosses_that_take_turns_on_top_are_one(self):
        both = ["Reactor", "Reducer"]
        fights = [_fight(0, 1, _pull("Reactor", "wipe", 30.0, both)),
                  _fight(20, 2, _pull("Reducer", "wipe", 20.0, both))]
        self.assertEqual(_texts(fights), [
            "Reactor and Reducer: 2 pulls in 2 instances, best 20%"])

    def test_a_boss_beside_another_is_not_that_other(self):
        # Cloudrest: a shade that comes back in Z'Maja's fight is no pull of
        # that shade's own fight
        fights = [_fight(0, 1, _pull("Shade of Silaeda", "kill", 0.0)),
                  _fight(5, 1, _pull("Z'Maja", "wipe", 25.0, ["Z'Maja", "Shade of Silaeda"])),
                  _fight(20, 2, _pull("Shade of Silaeda", "kill", 0.0)),
                  _fight(25, 2, _pull("Z'Maja", "wipe", 41.0, ["Z'Maja", "Shade of Silaeda"]))]
        self.assertEqual(_texts(fights), [
            "Shade of Silaeda: 2 pulls in 2 instances, 2 kills",
            "Z'Maja: 2 pulls in 2 instances, best 25%"])

    def test_a_run_that_holds_two_bosses_does_not_join_them(self):
        # The shade's death was not seen, so its instance's run goes on into
        # Z'Maja's pull (pull_outcome.runs). Whichever instance that was in,
        # each boss keeps its own pulls
        both = ["Z'Maja", "Shade of Silaeda"]
        for odd in (1, 2, 3):
            fights = []
            for run in (1, 2, 3):
                shade = ("unseen", 2.0) if run == odd else ("kill", 0.0)
                fights += [_fight(run * 20, run, _pull("Shade of Silaeda", *shade)),
                           _fight(run * 20 + 5, run, _pull("Z'Maja", "wipe", 40.0 + run, both))]
            with self.subTest(odd=odd):
                self.assertEqual(_texts(fights), [
                    "Shade of Silaeda: 3 pulls in 3 instances, 2 kills, the other at 2.0%",
                    "Z'Maja: 3 pulls in 3 instances, best 41%"])

    def test_a_later_pull_shows_two_to_be_of_one_boss(self):
        # The first pull ended before the second boss was hit, and the next
        # had that one on top: neither names the other's boss as its own
        both = ["Reactor", "Reducer"]
        fights = [_fight(0, 1, _pull("Reactor", "wipe", 95.0)),
                  _fight(20, 2, _pull("Reducer", "wipe", 20.0, both)),
                  _fight(40, 3, _pull("Reactor", "wipe", 30.0, both))]
        self.assertEqual(_texts(fights), [
            "Reactor and Reducer: 3 pulls in 3 instances, best 20%"])
        # Joined, the pulls are in the order they were fought
        tally = tallies(evenings(fights)[0])[0]
        self.assertEqual([pull[-1] for pull in tally], fights)


class TestOneEvening(unittest.TestCase):

    def test_hours_apart_are_two_evenings(self):
        early = _fight(0, 1, _pull("Lokkestiiz", "wipe", 50.0))
        # Two and a half hours after the last fight's end, then three and a bit
        near = _fight(151, 2, _pull("Lokkestiiz", "wipe", 40.0))
        far = _fight(152 + 181, 3, _pull("Lokkestiiz", "wipe", 30.0))
        self.assertEqual([len(e) for e in evenings([early, near])], [2])
        self.assertEqual([len(e) for e in evenings([early, near, far])], [2, 1])

    def test_an_evening_goes_on_past_midnight(self):
        fights = [_fight(170, 1, _pull("Lokkestiiz", "wipe", 50.0)),
                  _fight(190, 2, _pull("Lokkestiiz", "wipe", 40.0))]
        self.assertNotEqual(fights[0].timestamp[:10], fights[1].timestamp[:10])
        self.assertEqual(len(evenings(fights)), 1)

    def test_another_trial_between_does_not_end_it(self):
        other = _fight(20, 9, _pull("Yandir the Butcher", "kill", 0.0), "1196", "Kyne's Aegis")
        fights = [_fight(0, 1, _pull("Lokkestiiz", "wipe", 50.0)), other,
                  _fight(40, 2, _pull("Lokkestiiz", "wipe", 40.0))]
        self.assertEqual([len(e) for e in evenings(fights)], [2, 1])
        self.assertEqual(_texts(fights), ["Lokkestiiz: 2 pulls in 2 instances, best 40%"])

    def test_the_other_difficulty_is_another_evening(self):
        fights = [_fight(0, 1, _pull("Lokkestiiz", "wipe", 50.0)),
                  _fight(20, 2, _pull("Lokkestiiz", "wipe", 40.0), difficulty="NORMAL")]
        self.assertEqual(_texts(fights), [])

    def test_fights_whose_run_the_log_did_not_give_are_not_counted(self):
        # A dungeon or a normal trial: two visits cannot be told from one
        fights = [_fight(0, 0, _pull("Varallion", "wipe", 50.0), "1301", "Coral Aerie"),
                  _fight(10, 0, None, "888", "Craglorn", "NONE"),
                  _fight(20, 0, _pull("Varallion", "wipe", 40.0), "1301", "Coral Aerie")]
        self.assertEqual(evenings(fights), [])

    def test_back_in_the_same_instance_is_one_instance(self):
        # Fights elsewhere part the list's group, not the instance
        fights = [_fight(0, 1, _pull("Lokkestiiz", "wipe", 50.0)),
                  _fight(10, 0, None, "888", "Craglorn", "NONE"),
                  _fight(20, 1, _pull("Lokkestiiz", "wipe", 40.0))]
        self.assertEqual(instance_count(evenings(fights)[0]), 1)
        self.assertEqual(_texts(fights), [])

    def test_a_fight_with_no_clock_ends_no_evening(self):
        fights = _night(("Lokkestiiz", "wipe", 50.0), ("Lokkestiiz", "wipe", 40.0))
        fights[1].timestamp = "Unknown Time"
        self.assertEqual(len(evenings(fights)), 1)

    def test_the_evening_of_an_instance(self):
        fights = [_fight(0, 1), _fight(20, 2), _fight(600, 3)]
        self.assertEqual(evening_of(fights, fights[1:2]), fights[:2])
        self.assertEqual(evening_of(fights, fights[2:]), fights[2:])
        self.assertEqual(evening_of(fights, [_fight(5, 0)]), [])

    def test_the_evening_of_an_instance_with_fights_of_no_known_run(self):
        # The way back into a finished trial, listed with the new instance
        fights = [_fight(0, 1), _fight(10, 0), _fight(20, 2), _fight(25, 0)]
        self.assertEqual(evening_of(fights, fights[1:]), [fights[0], fights[2]])


if __name__ == "__main__":
    unittest.main()
