#!/usr/bin/env python3
"""The session recap (issue #171): one block per instance, one line per
boss's pulls in a row with what ended them, the trash, the build issues
as a count, the trial result, and Hide names."""

import unittest

import session_recap as sr
from fight_history import FightHistoryEntry


class _Mask:
    def text(self, name):
        name = str(name or "")
        return "@▒▒" if name.startswith("@") and name != "@me" else name


def _pull(outcome, health_left, boss, start_s, end_s, players=12):
    return {"boss": boss, "bosses": [boss], "outcome": outcome, "health_left": health_left,
            "health_start": 100.0, "health": {boss: [100.0, health_left]},
            "boss_died": outcome == "kill", "players": players, "dead_at_end": [],
            "local_dead_at_end": False, "start_s": start_s, "end_s": end_s,
            "zone": "1196|VETERAN", "continues": False, "cut": False, "went_on": False}


def _fight(boss, start, duration, pull=None, recaps=(), time_dead=None, zone="Kyne's Aegis",
           zone_id="1196", issues=False, result=None, boss_dps=0.0):
    entry = FightHistoryEntry()
    entry.boss_name = boss
    entry.zone_name = zone
    entry.zone_id = zone_id
    entry.difficulty = "VETERAN"
    entry.is_vet = True
    entry.timestamp = start
    entry.duration_s = duration
    entry.group_dps = 500000.0
    entry.group_boss_dps = boss_dps
    entry.dps_time_s = duration
    entry.boss_dps_time_s = duration if boss_dps else 0.0
    entry.pull = pull
    entry.death_recaps = list(recaps)
    entry.deaths = len(entry.death_recaps)
    entry.time_dead = time_dead or {}
    entry.trial_result = result
    entry.players = [{"name": "@me", "unit_id": "1", "build_issues": []},
                     {"name": "@other", "unit_id": "2",
                      "build_issues": [{"title": "x"}] if issues else []}]
    return entry


def _recap(unit_id, name, ms, ability, killer="Lord Falgravn"):
    return {"unit_id": unit_id, "name": name, "time_ms": ms, "ability": ability, "killer": killer}


class TestRecap(unittest.TestCase):

    def _night(self):
        return [
            _fight("Half-Giant Raider", "2026-10-31 20:05:00", 30.0),
            _fight("Yandir the Butcher", "2026-10-31 20:10:00", 82.0,
                   _pull("kill", 0.0, "Yandir the Butcher", 1000.0, 1082.0), boss_dps=662000.0),
            _fight("Lord Falgravn", "2026-10-31 21:00:00", 100.0,
                   _pull("wipe", 84.0, "Lord Falgravn", 4000.0, 4100.0),
                   [_recap("2", "@other", 5000, "Grievous Pulse")], time_dead={"2": 90_000},
                   issues=True),
            _fight("Lord Falgravn", "2026-10-31 21:02:30", 120.0,
                   _pull("wipe", 62.0, "Lord Falgravn", 4150.0, 4270.0),
                   [_recap("1", "@me", 3000, "Claw")], time_dead={"1": 30_000}),
            _fight("Lord Falgravn", "2026-10-31 21:05:00", 180.0,
                   _pull("kill", 0.0, "Lord Falgravn", 4320.0, 4500.0), boss_dps=441000.0,
                   result={'trial_id': 13, 'name': "Kyne's Aegis", 'is_vet': True,
                           'duration_ms': 3600000, 'score': 153117, 'vitality': 34,
                           'vitality_max': 36}),
        ]

    def test_a_night(self):
        from trial_result import result_text
        night = self._night()
        text = sr.recap_text(night)
        self.assertEqual(text.splitlines(), [
            "Kyne's Aegis · Veteran · 2026-10-31 20:05 to 21:08 · 12 players",
            "Yandir the Butcher: kill in 1 pull, 1:22, 662.0k boss dps, no deaths",
            # The deaths are the run's, before the kill's own time and dps
            ("Lord Falgravn: 3 pulls, killed on pull 3, 50s between pulls, 2 deaths; "
             "the kill 3:00, 441.0k boss dps"),
            "  First deaths: Grievous Pulse 1, Claw 1",
            "  Killers: Grievous Pulse 1, Claw 1; 100% by Lord Falgravn",
            # No line naming the players longest dead (issue #301)
            "Trash: 1 fight, 30s",
            "ⓘ 1 player with possible build issues",
            result_text(night[-1].trial_result),
        ])

    def test_a_kill_the_log_cut_in_two_is_one_pull_with_one_dps(self):
        first = _fight("Lord Falgravn", "2026-10-31 21:00:00", 120.0,
                       _pull("unseen", 40.0, "Lord Falgravn", 0.0, 120.0), boss_dps=400000.0)
        second = _fight("Lord Falgravn", "2026-10-31 21:02:10", 60.0,
                        _pull("kill", 0.0, "Lord Falgravn", 130.0, 190.0), boss_dps=700000.0)
        second.pull["continues"] = True
        text = sr.recap_text([first, second])
        # 120 s at 400k and 60 s at 700k: 3:00 at 500k
        self.assertIn("Lord Falgravn: kill in 1 pull, 3:00, 500.0k boss dps, no deaths", text)

    def test_a_boss_with_no_boss_figure_says_dps(self):
        text = sr.recap_text([_fight("Tho'at Replicanum", "2026-10-31 21:00:00", 90.0,
                                     _pull("kill", 0.0, "Tho'at Replicanum", 0.0, 90.0))])
        self.assertIn("kill in 1 pull, 1:30, 500.0k dps, no deaths", text)

    def test_players_with_no_name_are_counted_apart(self):
        fight = _fight("Lord Falgravn", "2026-10-31 21:00:00", 100.0)
        fight.players = [{"name": "anon", "unit_id": str(i), "build_issues": [{"title": "x"}]}
                         for i in (5, 6, 7)]
        self.assertIn("ⓘ 3 players with possible build issues", sr.recap_text([fight]))

    def test_the_span_skips_a_fight_with_no_clock(self):
        night = self._night()
        night[0].timestamp = "Unknown Time"
        self.assertTrue(sr.recap_text(night).startswith(
            "Kyne's Aegis · Veteran · 2026-10-31 20:10 to 21:08 · 12 players"))

    def test_no_player_is_named_for_their_time_dead(self):
        """The run row's hover names the players longest dead; the recap,
        posted to a channel, leaves that line out and keeps the rest of
        the hover (issue #301)."""
        from pull_outcome import run_details, runs
        night = self._night()
        run = next(run for run in runs(night) if len(run) > 1)
        self.assertIn("Most time dead: @other 1:30, @me 30s", run_details(run, longest_dead=True))
        text = sr.recap_text(night)
        self.assertNotIn("Most time dead", text)
        self.assertNotIn("@other 1:30", text)
        self.assertEqual([line for line in text.splitlines() if line.startswith("  ")],
                         ["  " + line for line in run_details(run)])

    def test_hide_names(self):
        """A player is named in a recap only as a killer, through the mask."""
        night = self._night()
        night[3].death_recaps = [_recap("1", "@me", 3000, "Snipe", killer="@other")]
        text = sr.recap_text(night, _Mask())
        self.assertIn("  First deaths: Grievous Pulse 1, Snipe (@▒▒) 1", text)
        self.assertIn("  Killers: Grievous Pulse 1, Snipe (@▒▒) 1; 50% by Lord Falgravn", text)
        self.assertNotIn("@other", text)
        self.assertIn("Snipe (@other) 1", sr.recap_text(night))

    def test_one_pull_that_did_not_kill(self):
        text = sr.recap_text([_fight("Lord Falgravn", "2026-10-31 21:00:00", 100.0,
                                     _pull("wipe", 62.4, "Lord Falgravn", 0.0, 100.0))])
        self.assertIn("Lord Falgravn: 1 pull, wipe 62%, no deaths", text)

    def test_twin_names_match_for_a_single_kill_and_alternating_wipes(self):
        title = "Count Ryelaz and Zilyesset"
        fights = []
        for i, (boss, outcome, health) in enumerate((
                ("Count Ryelaz", "kill", 0), ("Zilyesset", "wipe", 54),
                ("Count Ryelaz", "wipe", 40))):
            pull = _pull(outcome, health, boss, i * 200, i * 200 + 100)
            pull.update(zone="1478|VETERAN", encounter_id="lucent-citadel-twins")
            fights.append(_fight(title, f"2026-10-31 21:0{i}:00", 100, pull,
                                 zone="Lucent Citadel", zone_id="1478"))
        self.assertIn(f"{title}: kill in 1 pull", sr.recap_text(fights[:1]))
        self.assertIn(f"{title}: 1 pull, wipe, Zilyesset 54%", sr.recap_text(fights[1:2]))
        self.assertIn(f"{title}: 2 pulls, best Count Ryelaz 40%", sr.recap_text(fights[1:]))

    def test_blocks_apart(self):
        night = self._night()
        night.append(_fight("Lokkestiiz", "2026-10-31 22:00:00", 200.0,
                            _pull("kill", 0.0, "Lokkestiiz", 9000.0, 9200.0), zone="Sunspire",
                            zone_id="1121", boss_dps=344000.0))
        blocks = sr.recap_text(night).split("\n\n")
        self.assertEqual(len(blocks), 2)
        self.assertTrue(blocks[1].startswith("Sunspire · Veteran · 2026-10-31 22:00 to 22:03"))

    def _resets(self):
        """Three instances of Sunspire, Lokkestiiz pulled in the first two
        and Yolnahkriin in the first; the third ends on trash."""
        def fight(boss, start, run, pull=None, recaps=()):
            entry = _fight(boss, start, 60.0, pull, recaps, zone="Sunspire", zone_id="1121")
            entry.trial_run = str(1797936463843 + run)
            return entry
        return [
            fight("Lokkestiiz", "2026-12-22 21:05:00", 1,
                  _pull("kill", 0.0, "Lokkestiiz", 1000.0, 1060.0)),
            fight("Yolnahkriin", "2026-12-22 21:15:00", 1,
                  _pull("wipe", 70.0, "Yolnahkriin", 1600.0, 1660.0)),
            fight("Lokkestiiz", "2026-12-22 21:30:00", 2,
                  _pull("wipe", 15.0, "Lokkestiiz", 2500.0, 2560.0),
                  [_recap("2", "@other", 5000, "Frost Breath", "Lokkestiiz")]),
            fight("Alkosh's Roar", "2026-12-22 21:40:00", 3)]

    def test_the_bosses_pulls_over_an_evening_of_new_instances(self):
        night = self._resets()
        blocks = sr.recap_text(night).split("\n\n")
        self.assertEqual(len(blocks), 4)
        self.assertEqual(blocks[3], (
            "Sunspire · Veteran, 3 instances · 2026-12-22 21:05 to 21:41\n"
            "Lokkestiiz: 2 pulls in 2 instances, 1 kill, the other at 15%, 1 death"))
        # One of them alone is an instance and no evening
        self.assertNotIn("instances", sr.recap_text(night[:2]))

    def test_the_evening_is_told_after_its_last_instance(self):
        night = self._resets()
        other = _fight("Yandir the Butcher", "2026-12-22 22:00:00", 82.0,
                       _pull("kill", 0.0, "Yandir the Butcher", 4000.0, 4082.0))
        zones = [block.split(" · ")[0] for block in sr.recap_text([*night, other]).split("\n\n")]
        self.assertEqual(zones, ["Sunspire"] * 4 + ["Kyne's Aegis"])

    def test_nothing_to_recap(self):
        self.assertEqual(sr.recap_text([]), "")


if __name__ == "__main__":
    unittest.main()
