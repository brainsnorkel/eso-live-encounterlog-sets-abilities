#!/usr/bin/env python3
"""Kill or wipe, time dead and a boss's pulls in a row (pull_outcome,
issues #168 and #169): the rules and the texts, without the engine."""

import unittest

import boss_encounters
import pull_outcome as po


class _Mask:
    """A stand-in for gui.name_mask.NameMask: hides every @handle but
    @me."""

    def text(self, name):
        name = str(name or "")
        return "@▒▒" if name.startswith("@") and name != "@me" else name


def _pull(outcome=None, health_left=50.0, boss="Lord Falgravn", bosses=None, start_s=0.0,
          end_s=100.0, continues=False, **facts):
    record = {"boss": boss, "bosses": bosses or [boss], "health_left": health_left,
              "health_start": 100.0, "health": {boss: [100.0, health_left]},
              "boss_died": False, "players": 12, "dead_at_end": [], "local_dead_at_end": False,
              "start_s": start_s, "end_s": end_s, "zone": "1196|VETERAN", "continues": continues}
    record.update(facts)
    record["outcome"] = outcome or po.verdict(record)
    return record


TWINS = "Count Ryelaz and Zilyesset"


def _twins(main, other, dead=0, players=12, boss="Zilyesset", died=True, **facts):
    """A Lucent Citadel pull: *boss* took the more damage and was last seen
    at *main* %, its twin at *other* %, *dead* of the group dead at the end.
    Both twins have a death line unless *twins_died* says otherwise."""
    twin = "Count Ryelaz" if boss == "Zilyesset" else "Zilyesset"
    facts = {"encounter_id": "lucent-citadel-twins", "zone": "1478|VETERAN",
             "twins_died": [boss, twin], **facts}
    return _pull(health_left=main, boss=boss, bosses=[boss, twin], boss_died=died, players=players,
                 health={boss: [100.0, main], twin: [99.0, other]},
                 dead_at_end=[f"p{n:02d}" for n in range(dead)], **facts)


class _Entry:
    def __init__(self, pull=None, recaps=(), time_dead=None, duration_s=100.0, deaths=None):
        self.pull = pull
        self.death_recaps = list(recaps)
        self.time_dead = time_dead or {}
        self.duration_s = duration_s
        self.deaths = len(self.death_recaps) if deaths is None else deaths


def _recap(unit_id, name, ms, ability, killer):
    return {"unit_id": unit_id, "name": name, "time_ms": ms, "ability": ability, "killer": killer}


class TestVerdict(unittest.TestCase):

    def test_the_boss_dying_is_a_kill_whoever_died(self):
        self.assertEqual(po.verdict(_pull(boss_died=True, dead_at_end=list("abcdefgh"))), po.KILL)

    def test_half_the_group_dead_at_the_end_is_a_wipe(self):
        self.assertEqual(po.verdict(_pull(dead_at_end=list("abcdef"))), po.WIPE)
        self.assertEqual(po.verdict(_pull(dead_at_end=list("abcde"))), po.LEFT)

    def test_a_solo_death_is_a_wipe(self):
        self.assertEqual(po.verdict(_pull(players=1, dead_at_end=["a"])), po.WIPE)

    def test_the_writer_down_at_the_end_is_lost_sight(self):
        self.assertEqual(po.verdict(_pull(dead_at_end=["me"], local_dead_at_end=True)), po.UNSEEN)

    def test_a_boss_under_two_percent_with_the_group_standing_died_out_of_sight(self):
        self.assertEqual(po.verdict(_pull(health_left=0.2)), po.KILL)
        # Not when half the group lay dead: that was a wipe at the line
        self.assertEqual(po.verdict(_pull(health_left=0.2, dead_at_end=list("abcdef"))), po.WIPE)
        self.assertEqual(po.verdict(_pull(health_left=2.5)), po.LEFT)

    def test_a_boss_left_all_but_dead_died_whoever_lay_dead(self):
        """Sanity's Edge's Archwizard Twelvane leaves his phase at 7 of 124
        million health with no death line (issue #221)."""
        dead = list("abcdef")
        self.assertEqual(po.verdict(_pull(health_left=0.000006, dead_at_end=dead)), po.KILL)
        self.assertEqual(po.verdict(_pull(health_left=po.NEAR_ZERO_KILL_PCT, dead_at_end=dead)),
                         po.WIPE)
        # Not with every player dead: a wipe however close
        self.assertEqual(po.verdict(_pull(health_left=0.000006, dead_at_end=list("abcdefghijkl"))),
                         po.WIPE)

    def test_a_late_death_can_turn_the_verdict(self):
        pull = _pull(dead_at_end=list("abcde"))
        self.assertEqual(pull["outcome"], po.LEFT)
        po.note_late_death(pull, "f", local=False)
        self.assertEqual(pull["outcome"], po.WIPE)
        self.assertEqual(pull["dead_at_end"], list("abcdef"))


class TestLogStopped(unittest.TestCase):
    """The log stopped with the fight still in combat (issue #460)."""

    def _stopped(self, **facts):
        return _pull(log_stopped=True, **facts)

    def test_neither_left_nor_lost_sight_is_said_of_it(self):
        for facts in ({}, {"dead_at_end": ["me"], "local_dead_at_end": True}):
            pull = self._stopped(health_left=45.0, **facts)
            self.assertEqual(pull["outcome"], po.STOPPED)
            self.assertEqual(po.outcome_text(pull), "Logging stopped 45%")

    def test_half_the_group_dead_is_a_wipe(self):
        self.assertEqual(self._stopped(dead_at_end=list("abcdef"))["outcome"], po.WIPE)
        self.assertEqual(self._stopped(dead_at_end=list("abcde"))["outcome"], po.STOPPED)

    def test_only_a_death_the_log_says_is_a_kill(self):
        self.assertEqual(self._stopped(boss_died=True, health_left=0.0)["outcome"], po.KILL)
        for left in (1.5, 0.005):
            self.assertEqual(_pull(health_left=left)["outcome"], po.KILL)
            self.assertEqual(self._stopped(health_left=left)["outcome"], po.STOPPED)

    def test_a_late_fact_judges_it_again_as_stopped(self):
        pull = self._stopped()
        po.note_late_death(pull, "me", local=True)
        self.assertEqual(pull["outcome"], po.STOPPED)

    def test_the_next_pull_can_carry_it_on(self):
        """Logging back on in the same fight: the pull goes on."""
        first, second = self._stopped(health_left=45.0), _pull(health_left=10.0, start_s=110.0)
        second["health_start"], second["health"] = 44.0, {"Lord Falgravn": [44.0, 10.0]}
        self.assertTrue(po.continues(first, second))
        second["continues"] = True
        po.mark_context([_Entry(first), _Entry(second)])
        self.assertEqual(po.outcome_text(first), "Cut 45%")

    def _two_bosses(self, second_left, **facts):
        health = po.BossHealth()
        for unit_id, last in (("1", "0/1000"), ("2", f"{second_left}/1000")):
            health.note(unit_id, "1000/1000")
            health.note(unit_id, last)
        return po.pull_record([("1", "Reactor", 900, True), ("2", "Reducer", 600, False)],
                              health, False, 12, [], False, **facts)

    def test_a_boss_still_up_beside_a_dead_one_is_the_pulls(self):
        pull = self._two_bosses(400, log_stopped=True)
        self.assertEqual((pull["outcome"], pull["boss"], pull["health_left"], pull["boss_died"]),
                         (po.STOPPED, "Reducer", 40.0, False))
        # Read again on a late fact, the dead one does not make it a kill
        self.assertEqual(po.judged(pull)["outcome"], po.STOPPED)
        self.assertEqual(self._two_bosses(0, log_stopped=True)["outcome"], po.KILL)
        # Combat over, the main boss dead is a kill as before
        ended = self._two_bosses(400)
        self.assertEqual((ended["outcome"], ended["boss"]), (po.KILL, "Reactor"))
        self.assertNotIn("log_stopped", ended)

    def test_a_second_boss_all_but_dead_is_still_up(self):
        pull = self._two_bosses(15, log_stopped=True)
        self.assertEqual(po.outcome_text(pull, "Reactor"), "Logging stopped, Reducer 1.5%")

    def test_a_second_boss_in_several_units_is_up_with_one_of_them(self):
        health = po.BossHealth()
        for unit_id, last in (("1", 0), ("2", 0), ("3", 500), ("4", 700)):
            health.note(unit_id, "1000/1000")
            health.note(unit_id, f"{last}/1000")
        bosses = [("1", "Reactor", 900, True), ("2", "Reducer", 600, True),
                  ("3", "Reducer", 300, False), ("4", "Reducer", 0, False)]
        pull = po.pull_record(bosses, health, False, 12, [], False, log_stopped=True)
        self.assertEqual((pull["outcome"], pull["boss"], pull["health_left"]),
                         (po.STOPPED, "Reducer", 50.0))
        # Those that left the fight are not up
        pull = po.pull_record(bosses, health, False, 12, [], False, log_stopped=True,
                              left={"3", "4"})
        self.assertEqual(pull["outcome"], po.KILL)

    def test_a_twin_up_again_is_no_kill_whichever_took_more(self):
        """Its death line stands, and combat was still on: no twin died
        out of sight. Over combat that ended, one had (TestTwins)."""
        for main, other, left in ((28.0, 0.0, 28), (0.0, 28.0, 28), (1.5, 0.0, 1.5)):
            with self.subTest(main=main, other=other):
                pull = po.judged(_twins(main, other, 1, 13, log_stopped=True))
                up = "Zilyesset" if main else "Count Ryelaz"
                self.assertEqual((pull["outcome"], pull["boss"], pull["health_left"]),
                                 (po.STOPPED, up, left))
        self.assertEqual(po.judged(_twins(0.0, 0.0, 1, 13, log_stopped=True))["outcome"], po.KILL)

    def test_a_twin_up_again_across_a_cut_pull_is_no_kill(self):
        first = po.judged(_twins(40.0, 0.0, 1, 13, local_dead_at_end=True))
        second = po.judged(_twins(28.0, 0.0, 1, 13, died=False, twins_died=[], log_stopped=True))
        po.carry_on(first, second)
        self.assertTrue(second["boss_died"])
        self.assertEqual(po.outcome_text(second), "Logging stopped, Zilyesset 28%")

    def test_a_twin_never_hit_is_up_unless_it_left(self):
        """Issue #462: Zilyesset never hit, carried at full health, is one
        of the pull's bosses: a wipe, or with the log stopped in combat no
        kill either. One that left the fight, or a unit not named a twin,
        is not."""
        health = po.BossHealth()
        health.note("1", "1000/1000")
        health.note("1", "0/1000")
        health.note("2", "1000/1000")
        bosses = [("1", "Count Ryelaz", 900, True), ("2", "Zilyesset", 0, False)]
        encounter = boss_encounters.from_monsters("1478", ["121166"])
        for dead, stopped, outcome in ((list("abcdefghijkl"), False, po.WIPE),
                                       ([], True, po.STOPPED)):
            with self.subTest(stopped=stopped):
                facts = {"encounter": encounter, "log_stopped": stopped, "zone": "1478|VETERAN"}
                pull = po.pull_record(bosses, health, False, 12, dead, False,
                                      twins=["1", "2"], **facts)
                self.assertEqual((pull["outcome"], pull["boss"], pull["health_left"],
                                  pull["bosses"]),
                                 (outcome, "Zilyesset", 100.0, ["Count Ryelaz", "Zilyesset"]))
                for other in ({"twins": ["1", "2"], "left": {"2"}}, {"twins": ["1"]}):
                    pull = po.pull_record(bosses, health, False, 12, dead, False,
                                          **other, **facts)
                    self.assertEqual((pull["outcome"], pull["bosses"]),
                                     (po.KILL, ["Count Ryelaz"]))

    def test_the_runs_end_in_it_is_a_kill(self):
        health = po.BossHealth()
        health.note("1", "400/1000")
        pull = po.pull_record([("1", "Reactor", 900, False)], health, True, 12, [], False,
                              log_stopped=True)
        self.assertEqual(pull["outcome"], po.KILL)


class TestTwins(unittest.TestCase):
    """Known twins (issue #382): one that goes down while the other lives
    gets up again, its death line standing. The figures are the maintainer's
    pulls'."""

    def test_a_twin_up_again_over_a_dead_group_is_a_wipe(self):
        for boss, main, other, dead, players, text in (
                ("Count Ryelaz", 26.7, 2.68, 12, 12, "Wipe, Count Ryelaz 27%"),
                ("Zilyesset", 7.04, 11.7, 12, 12, "Wipe, Zilyesset 7.0%"),
                ("Zilyesset", 27.2, 7.15, 12, 13, "Wipe, Zilyesset 27%"),
                ("Count Ryelaz", 14.0, 22.9, 12, 13, "Wipe, Count Ryelaz 14%"),
                ("Count Ryelaz", 11.0, 25.1, 12, 12, "Wipe, Count Ryelaz 11%"),
                ("Count Ryelaz", 27.0, 0.0, 12, 12, "Wipe, Count Ryelaz 27%"),
                ("Zilyesset", 24.6, 6.88, 12, 12, "Wipe, Zilyesset 25%"),
                # Down when last seen, its twin not: the one up is named
                ("Zilyesset", 0.0, 5.93, 12, 12, "Wipe, Count Ryelaz 5.9%"),
                ("Zilyesset", 0.22, 14.1, 12, 12, "Wipe, Count Ryelaz 14%")):
            with self.subTest(boss=boss, main=main, other=other):
                pull = po.judged(_twins(main, other, dead, players, boss=boss))
                self.assertEqual(pull["outcome"], po.WIPE)
                self.assertEqual(po.outcome_text(pull, TWINS), text)

    def test_the_twin_up_gives_the_pull_its_health(self):
        pull = po.judged(_twins(0.0, 5.93, 12))
        self.assertEqual((pull["boss"], pull["health_start"], pull["health_left"]),
                         ("Count Ryelaz", 99.0, 5.93))

    def test_neither_twin_last_seen_down_is_no_kill_whoever_stood(self):
        """2026-07-04 11:05: the log held no player of the group."""
        self.assertEqual(po.verdict(_twins(29.9, 9.58, players=0)), po.LEFT)
        self.assertEqual(po.verdict(_twins(29.9, 9.58, 1, local_dead_at_end=True)), po.UNSEEN)

    def test_a_twin_that_died_out_of_sight_is_still_a_kill(self):
        # 2026-07-19 19:37: Zilyesset up again and not seen to die, its twin at 0
        self.assertEqual(po.verdict(_twins(27.5, 0.0, 1, 13)), po.KILL)
        self.assertEqual(po.verdict(_twins(0.0, 27.5, 1, 13)), po.KILL)

    def test_a_twin_up_that_never_went_down_is_no_kill(self):
        pull = po.judged(_twins(0.0, 60.0, 1, twins_died=["Zilyesset"]))
        self.assertEqual(po.outcome_text(pull), "Left, Count Ryelaz 60%")

    def test_a_twin_up_as_the_writer_lay_dead_is_lost_sight(self):
        """Their death ends the log's fight, whatever the group does next."""
        for died in (["Zilyesset"], ["Zilyesset", "Count Ryelaz"]):
            pull = po.judged(_twins(0.0, 60.0, 1, local_dead_at_end=True, twins_died=died))
            self.assertEqual(po.outcome_text(pull), "Lost sight, Count Ryelaz 60%")
        self.assertEqual(po.verdict(_twins(0.0, 0.0, 6, local_dead_at_end=True)), po.KILL)

    def test_both_twins_down_is_a_kill_whoever_lay_dead(self):
        for main, other in ((0.0, 0.0), (0.0, po.LOW_HEALTH_KILL_PCT), (None, 0.0), (0.0, None)):
            with self.subTest(main=main, other=other):
                self.assertEqual(po.verdict(_twins(main, other, 6)), po.KILL)
                self.assertEqual(po.outcome_text(_twins(main, other, 6), TWINS), "Kill")

    def test_bosses_off_the_list_keep_their_verdict(self):
        """A rule for every boss turned 15 real kills into wipes (issue #168)."""
        for facts in ({"encounter_id": ""}, {"encounter_id": None}, {"zone": "1196|VETERAN"}):
            with self.subTest(facts=facts):
                pull = po.judged(_twins(0.0, 14.1, 12, **facts))
                self.assertEqual((pull["outcome"], pull["boss"]), (po.KILL, "Zilyesset"))

    def test_a_death_counted_later_turns_the_verdict_and_the_twin_named(self):
        for later in (lambda pull: po.note_late_death(pull, "q", False),
                      lambda pull: po.carry_dead(pull, ["q"])):
            pull = po.judged(_twins(0.0, 14.1, 5))
            self.assertEqual((pull["outcome"], pull["boss"]), (po.KILL, "Zilyesset"))
            later(pull)
            self.assertEqual((pull["outcome"], pull["boss"], pull["health_left"]),
                             (po.WIPE, "Count Ryelaz", 14.1))

    def test_the_end_of_the_trial_is_a_kill_whatever_was_last_seen(self):
        pull = po.judged(_twins(24.6, 6.88, 12))
        po.note_trial_end(pull)
        self.assertEqual(pull["outcome"], po.KILL)
        health = po.BossHealth()
        health.note("70", "30/100")
        encounter = boss_encounters.from_key("1478", "lucent-citadel-twins")
        for trial_done, outcome in ((True, po.KILL), (False, po.WIPE)):
            record = po.pull_record([("70", "Zilyesset", 900, True)], health, trial_done, 2, ["1", "2"],
                                    False, zone="1478|VETERAN", encounter=encounter)
            self.assertEqual(record["outcome"], outcome)

    def test_a_twin_the_group_hardly_touched_counts_as_up(self):
        """However small its share of the damage, it is one of the pull's
        bosses."""
        health = po.BossHealth()
        for unit_id, field in (("70", "0/100"), ("71", "95/100")):
            health.note(unit_id, field)
        units = [("70", "Zilyesset", 1300, True), ("71", "Count Ryelaz", 50, False)]
        facts = {"health": health, "trial_done": False, "players": 2, "dead_at_end": ["1", "2"],
                 "local_dead_at_end": True, "zone": "1478|VETERAN"}
        record = po.pull_record(units, encounter=boss_encounters.from_key(
            "1478", "lucent-citadel-twins"), **facts)
        self.assertEqual(record["bosses"], ["Zilyesset", "Count Ryelaz"])
        self.assertEqual(record["health"], {"Zilyesset": [0.0, 0.0], "Count Ryelaz": [95.0, 95.0]})
        self.assertEqual(record["twins_died"], ["Zilyesset"])
        self.assertEqual(po.outcome_text(record), "Wipe, Count Ryelaz 95%")
        plain = po.pull_record(units, **facts)
        self.assertEqual((plain["outcome"], plain["bosses"], set(plain["health"])),
                         (po.KILL, ["Zilyesset"], {"Zilyesset"}))
        self.assertNotIn("twins_died", plain)

    def test_the_wipes_join_the_run_the_kill_ends(self):
        """2026-11-20: two wipes read as kills, and cut one night's run in
        three."""
        fights = [_Entry(po.judged(_twins(*health, start_s=n * 300.0, end_s=n * 300.0 + 200)))
                  for n, health in enumerate(((27.0, 0.0, 12), (0.22, 14.1, 12), (0.0, 0.0, 0)))]
        run, = po.runs(fights)
        self.assertEqual(po.run_summary(run), f"{TWINS}: 3 pulls, killed on pull 3, 1:40 between pulls")
        run, = po.runs(fights[:2])
        self.assertIn("2 pulls, best Count Ryelaz 14%", po.run_summary(run))


SHAPER = 6706426


def _units(*units, left=(), dead=0, players=12, name="Shaper of Flesh", **facts):
    """A pull of a boss in units of one name: (damage, died, last health)
    each, or with its first health after it, the unit ids 70 upward; a
    last of None is a unit no line carried. *left*: the ids that left the
    fight before it ended."""
    health, bosses = po.BossHealth(), []
    for unit_id, (damage, died, last, *first) in enumerate(units, start=70):
        bosses.append((str(unit_id), name, damage, died))
        if last is not None:
            health.note(str(unit_id), first[0] if first else f"{SHAPER}/{SHAPER}")
            health.note(str(unit_id), last)
    facts = {"trial_done": False, "local_dead_at_end": False, **facts}
    return po.pull_record(bosses, health, players=players, left=left,
                          dead_at_end=[f"p{n:02d}" for n in range(dead)], **facts)


class TestSeveralUnits(unittest.TestCase):
    """A boss in several units of one name: the pull asks about each of
    them, not the one that took the most damage. The figures are the
    maintainer's pulls'."""

    DEAD = (SHAPER, True, f"0/{SHAPER}")
    FULL = (0, False, f"{SHAPER}/{SHAPER}")

    def test_a_unit_standing_over_a_dead_group_is_a_wipe(self):
        """Ossein Cage, 2026-12-13 12:32 and 12:42: three and five of the
        six Shapers of Flesh dead, 12 of 12 players dead, read as kills."""
        first = _units(self.DEAD, self.DEAD, self.DEAD, (81155, False, f"6625271/{SHAPER}"),
                       self.FULL, self.FULL, dead=12)
        self.assertEqual((first["outcome"], first["boss_died"]), (po.WIPE, False))
        self.assertEqual((first["units"], first["units_up"]), (6, 3))
        self.assertEqual(po.outcome_text(first, "Shaper of Flesh"), "Wipe 50%")
        self.assertEqual(first["health"], {"Shaper of Flesh": [100.0, first["health_left"]]})
        second = _units(*[self.DEAD] * 5, (3071847, False, f"3619642/{SHAPER}"), dead=12)
        self.assertEqual((second["outcome"], second["units_up"]), (po.WIPE, 1))
        self.assertEqual(po.outcome_text(second, "Shaper of Flesh"), "Wipe 9.0%")

    def test_every_unit_down_is_a_kill(self):
        pull = _units(*[self.DEAD] * 6, dead=1)
        self.assertEqual((pull["outcome"], pull["boss_died"], pull["health_left"]), (po.KILL, True, 0.0))
        self.assertEqual((pull["units"], pull["units_up"]), (6, 0))
        # The death line of one did not carry its 0
        pull = _units(*[self.DEAD] * 5, (SHAPER, True, f"40000/{SHAPER}"))
        self.assertEqual((pull["outcome"], pull["health_left"]), (po.KILL, 0.0))

    def test_a_unit_standing_is_no_kill_however_little_is_left_of_them_all(self):
        """Five dead and the sixth at a tenth of its own health is under
        LOW_HEALTH_KILL_PCT of the six together."""
        pull = _units(*[self.DEAD] * 5, (SHAPER, False, f"670642/{SHAPER}"))
        self.assertLess(pull["health_left"], po.LOW_HEALTH_KILL_PCT)
        self.assertEqual((pull["outcome"], pull["units_up"]), (po.LEFT, 1))
        self.assertEqual(po.verdict({**pull, "local_dead_at_end": True}), po.UNSEEN)

    def test_a_unit_all_but_dead_died_out_of_sight_with_the_group_standing(self):
        last = (SHAPER, False, f"100000/{SHAPER}")  # 1.5% of its own
        self.assertEqual(_units(*[self.DEAD] * 5, last)["outcome"], po.KILL)
        self.assertEqual(_units(*[self.DEAD] * 5, last, dead=6)["outcome"], po.WIPE)
        # At 0 with no death line is down
        self.assertEqual(_units(*[self.DEAD] * 5, (SHAPER, False, f"0/{SHAPER}"), dead=12)["outcome"],
                         po.KILL)

    def test_a_death_counted_later_keeps_it_no_kill_and_the_trial_end_makes_it_one(self):
        pull = _units(*[self.DEAD] * 5, (3071847, False, f"3619642/{SHAPER}"), dead=5)
        self.assertEqual(pull["outcome"], po.LEFT)
        po.note_late_death(pull, "q", False)
        self.assertEqual(pull["outcome"], po.WIPE)
        po.note_trial_end(pull)
        self.assertEqual(pull["outcome"], po.KILL)
        # Counted again, the END_TRIAL still stands
        po.carry_dead(pull, ["r"])
        self.assertEqual(pull["outcome"], po.KILL)
        done = _units(self.DEAD, self.FULL, dead=12, trial_done=True)
        self.assertEqual((done["outcome"], done["boss_died"]), (po.KILL, True))
        self.assertNotIn("units_up", done)

    def test_a_unit_that_left_is_not_asked_about(self):
        """Depths of Malatar's Symphony of Blades goes on in a second unit
        of its name from half its health, and the first, 7,082,154 of
        health, is removed with no death line. 2026-07-01 21:15: the first
        took the more damage and was last seen at 3.3%, the second died,
        and it read 'Left 3.3%'."""
        first = (6851625, False, "232819/7082154")
        killed = _units(first, (6595522, True, "0/13426582", "6713291/13426582"),
                        left=["70"], dead=1, players=4, name="Symphony of Blades")
        self.assertEqual((killed["outcome"], killed["boss_died"], killed["health_left"]),
                         (po.KILL, True, 0.0))
        self.assertEqual((killed["units"], killed["health_start"]), (1, 100.0))
        # 2026-07-01 21:13: the first last seen at 0, the second standing
        # over four dead of four, read as a kill
        wiped = _units((7086131, False, "0/7082154"),
                       (4504065, False, "2181042/13426582", "6713291/13426582"),
                       left=["70"], dead=4, players=4, name="Symphony of Blades")
        self.assertEqual((wiped["outcome"], wiped["units_up"]), (po.WIPE, 1))
        self.assertEqual(po.outcome_text(wiped, "Symphony of Blades"), "Wipe 16%")

    def test_the_unit_there_at_the_end_gives_the_health(self):
        """Sunspire, 2026-06-20: Nahviintaas, a new unit at each landing,
        had flown off at 84.7% and was back at 79.4% as the group died."""
        pull = _units((14283258, False, "78893625/93144776"),
                      (0, False, "73956952/93144776", "73956952/93144776"),
                      left=["70"], dead=12, name="Nahviintaas")
        self.assertEqual(pull["outcome"], po.WIPE)
        self.assertEqual(po.outcome_text(pull, "Nahviintaas"), "Wipe 79%")

    def test_one_unit_or_a_unit_no_line_carried_changes_nothing(self):
        for units, left in (((self.DEAD,), ()),
                            ((self.DEAD, (0, False, None)), ()),
                            # The only unit left the fight: as it was seen
                            (((81155, False, f"6625271/{SHAPER}"),), ["70"])):
            with self.subTest(units=units, left=left):
                pull = _units(*units, left=left, dead=12)
                self.assertNotIn("units", pull)
                self.assertNotIn("units_up", pull)
        self.assertEqual(_units(self.DEAD, (0, False, None), dead=12)["outcome"], po.KILL)
        self.assertAlmostEqual(_units((81155, False, f"6625271/{SHAPER}"), left=["70"])["health_left"],
                               98.79, places=2)

    def test_units_of_another_name_are_not_the_boss(self):
        health = po.BossHealth()
        for unit_id, field in (("70", "0/100"), ("71", "95/100")):
            health.note(unit_id, field)
        pull = po.pull_record([("70", "Lord Falgravn", 3000, True), ("71", "Lieutenant Njordal", 1000, False)],
                              health, False, players=12, dead_at_end=[], local_dead_at_end=False)
        self.assertEqual(pull["outcome"], po.KILL)
        self.assertNotIn("units", pull)

    def test_which_units_left(self):
        # (unit id, name, died, added, ended): ended is a death line's time,
        # a removal's, or None for a unit there as the fight ended
        name, end = "Symphony of Blades", 171000
        # 2026-07-01 21:15, from the fight's start: the second form added
        # 3.1 s before the first is removed, and dead 58.7 s after it
        first = ("70", name, False, -25400, 106700)
        self.assertEqual(po.units_left([first, ("71", name, True, 103600, 165400)], end), {"70"})
        # The next form still there as the fight ends, or added after
        self.assertEqual(po.units_left([first, ("71", name, False, 103600, None)], end), {"70"})
        self.assertEqual(po.units_left([first, ("71", name, False, 120000, None)], end), {"70"})
        for label, units in (
                # A reset takes the standing units away together, moments
                # before END_COMBAT, across it, or one of them seconds early
                ("together", [("70", name, True, 2500, 60000), ("71", name, False, 2500, 170998),
                              ("72", name, False, 2500, 170999)]),
                ("across the end", [("70", name, False, 2500, 170999), ("71", name, False, 2500, None)]),
                ("seconds early", [("70", name, False, 2500, 166000), ("71", name, False, 2500, None)]),
                # A unit brought to 0 with no death line stays as a corpse:
                # no next form of the one the reset removes
                ("a corpse", [("70", name, True, 2500, 60000), ("71", name, False, 2500, None),
                              ("72", name, False, 2500, 170995)]),
                ("another name", [first, ("71", "Another Boss", True, 103600, 165400)]),
                # One with a death line died, whatever followed it
                ("a death line", [("70", name, True, -25400, 106700), ("71", name, True, 103600, 165400)]),
                ("alone", [first]),
                # There longer than FORM_OVERLAP_MS before the removal: a
                # unit beside it, not its next form
                ("beside it", [first, ("71", name, True, 106700 - po.FORM_OVERLAP_MS - 1, 165400)]),
                ("no UNIT_ADDED", [first, ("71", name, True, None, 165400)]),
                # Under LEFT_GAP_MS after it is together
                ("together, the next dead", [first, ("71", name, True, 103600, 106700 + po.LEFT_GAP_MS - 1)]),
                ("at the end", [("70", name, False, -25400, end - po.LEFT_GAP_MS + 1),
                                ("71", name, False, 168000, None)])):
            with self.subTest(label):
                self.assertEqual(po.units_left(units, end), set())
        # The bounds themselves
        self.assertEqual(po.units_left(
            [first, ("71", name, True, 106700 - po.FORM_OVERLAP_MS, 106700 + po.LEFT_GAP_MS)], end), {"70"})
        # Each form in turn left (Nahviintaas, a new unit at each landing)
        landings = [("70", "N", False, 0, 30000), ("71", "N", False, 45000, 80000), ("72", "N", False, 95000, None)]
        self.assertEqual(po.units_left(landings, end), {"70", "71"})

    def test_each_standing_units_own_health_is_kept(self):
        pull = _units(self.DEAD, (81155, False, f"6625271/{SHAPER}"), self.FULL,
                      (SHAPER, False, f"0/{SHAPER}"), dead=12)
        self.assertEqual([round(health, 1) for health in pull["units_health"]], [0.0, 98.8, 100.0])
        self.assertEqual(_units(*[self.DEAD] * 2)["units_health"], [])
        self.assertNotIn("units_health", _units(self.DEAD))


class TestPullRecord(unittest.TestCase):

    def test_the_boss_is_the_named_unit_with_the_most_damage(self):
        health = po.BossHealth()
        health.note("70", "287485/287485")
        health.note("70", "143742/287485")
        health.note("71", "100/100")
        record = po.pull_record(
            [("70", "Lord Falgravn", 3000, False), ("71", "", 5000, False),
             ("72", "Lieutenant Njordal", 1000, False), ("73", "Sea Adder", 50, False)],
            health, False, players=12, dead_at_end=[], local_dead_at_end=False)
        self.assertEqual(record["boss"], "Lord Falgravn")
        # Njordal has 10% or more of the boss damage, the Sea Adder not
        self.assertEqual(record["bosses"], ["Lord Falgravn", "Lieutenant Njordal"])
        self.assertAlmostEqual(record["health_left"], 50.0, places=2)
        self.assertEqual(record["health_start"], 100.0)
        self.assertEqual(record["outcome"], po.LEFT)

    def test_those_dead_at_the_end_by_their_own_revive_alone_are_named(self):
        """out_at_end, until a death logged just after END_COMBAT makes one
        of them dead to the end after all."""
        record = po.pull_record([("70", "Lord Falgravn", 3000, False)], po.BossHealth(), False,
                                players=12, dead_at_end=["3", "1"], local_dead_at_end=False,
                                out_at_end=["3"])
        self.assertEqual((record["dead_at_end"], record["out_at_end"]), (["1", "3"], ["3"]))
        po.note_late_death(record, "3", False)
        self.assertEqual((record["dead_at_end"], record["out_at_end"]), (["1", "3"], []))
        plain = po.pull_record([("70", "Lord Falgravn", 3000, False)], po.BossHealth(), False,
                               players=12, dead_at_end=["1"], local_dead_at_end=False)
        self.assertEqual(plain["out_at_end"], [])

    def test_no_named_boss_no_pull(self):
        self.assertIsNone(po.pull_record([("71", "", 5000, False)], po.BossHealth(), False,
                                         players=4, dead_at_end=[], local_dead_at_end=False))

    def test_zero_health_or_the_trial_end_is_a_kill(self):
        health = po.BossHealth()
        health.note("70", "0/287485")
        record = po.pull_record([("70", "Lokkestiiz", 900, False)], health, False,
                                players=12, dead_at_end=[], local_dead_at_end=False)
        self.assertEqual(record["outcome"], po.KILL)
        record = po.pull_record([("70", "Lokkestiiz", 900, False)], po.BossHealth(), True,
                                players=12, dead_at_end=[], local_dead_at_end=False)
        self.assertEqual(record["outcome"], po.KILL)


class TestContinues(unittest.TestCase):

    def test_a_fight_starting_where_the_last_pull_stopped_carries_it_on(self):
        before = _pull(health_left=63.0, end_s=100.0, local_dead_at_end=True, dead_at_end=["me"])
        after = _pull(health_left=48.0, start_s=112.0)
        after["health"] = {"Lord Falgravn": [61.0, 48.0]}
        self.assertTrue(po.continues(before, after))

    def test_what_breaks_it(self):
        before = _pull(health_left=63.0, end_s=100.0)
        after = _pull(start_s=112.0)
        after["health"] = {"Lord Falgravn": [100.0, 40.0]}
        self.assertFalse(po.continues(before, after))  # the boss was reset
        after["health"] = {"Lord Falgravn": [50.0, 40.0]}
        self.assertFalse(po.continues(before, after))  # not where it stopped
        after["health"] = {"Lord Falgravn": [61.0, 40.0]}
        after["start_s"] = 200.0
        self.assertFalse(po.continues(before, after))  # too long after
        after["start_s"] = 112.0
        after["zone"] = "1196|NORMAL"
        self.assertFalse(po.continues(before, after))
        after["zone"] = before["zone"]
        self.assertFalse(po.continues(_pull(po.KILL, end_s=100.0), after))
        self.assertTrue(po.continues(before, after))

    def test_a_boss_in_several_units_carries_on_from_one_of_them(self):
        """A pull cut in two with one unit dead and one at 60%: the health
        left is 30% of the two together, and the second fight begins on the
        unit standing, at 58% of its own."""
        def part(units, start_s, end_s):
            return _units(*units, name="Reef Guardian", dead=3, local_dead_at_end=True,
                          start_s=start_s, end_s=end_s, zone="1344|VETERAN")
        standing = (400000, False, "600000/1000000", "1000000/1000000")
        first = part([standing, (300000, True, "0/1000000", "1000000/1000000")], 100.0, 200.0)
        self.assertEqual((first["outcome"], first["health_left"], first["units_health"]),
                         (po.UNSEEN, 30.0, [60.0]))
        second = part([(100000, False, "500000/1000000", "580000/1000000")], 205.0, 260.0)
        self.assertEqual(second["health_start"], 58.0)
        self.assertTrue(po.continues(first, second))
        # Not from the health of them together, nor far from any of them
        for start in ("300000/1000000", "500000/1000000", "700000/1000000"):
            with self.subTest(start=start):
                self.assertFalse(po.continues(first, part(
                    [(100000, False, "200000/1000000", start)], 205.0, 260.0)))
        # Two standing: from either
        both = part([standing, (300000, False, "200000/1000000", "1000000/1000000")], 100.0, 200.0)
        self.assertEqual(both["units_health"], [20.0, 60.0])
        for start, carries in (("580000/1000000", True), ("220000/1000000", True), ("400000/1000000", False)):
            with self.subTest(start=start):
                self.assertEqual(po.continues(both, part(
                    [(100000, False, "100000/1000000", start)], 205.0, 260.0)), carries)
        # A unit left untouched is not where a fight carries on: a new
        # pull's first reading can be within the drift of its full health
        untouched = part([(300000, True, "0/1000000", "1000000/1000000"),
                          (0, False, "1000000/1000000"), (0, False, "980000/1000000")], 100.0, 200.0)
        self.assertEqual(untouched["units_health"], [98.0, 100.0])
        self.assertFalse(po.continues(untouched, part(
            [(100000, False, "500000/1000000", "960000/1000000")], 230.0, 260.0)))
        # Another boss of the pull is asked about by its own health
        first["health"]["Another Boss"] = [100.0, 40.0]
        for start, carries in (("420000/1000000", True), ("600000/1000000", False)):
            with self.subTest(start=start):
                health = po.BossHealth()
                health.note("80", start)
                health.note("80", "300000/1000000")
                other = po.pull_record([("80", "Another Boss", 500, False)], health, False, players=12,
                                       dead_at_end=[], local_dead_at_end=False,
                                       start_s=205.0, end_s=260.0, zone="1344|VETERAN")
                self.assertEqual(po.continues(first, other), carries)


class TestTimeDead(unittest.TestCase):

    def test_a_revival_closes_the_span(self):
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.alive("1", 10_500)  # the dying line's own state
        self.assertIn("1", dead.since)
        dead.alive("1", 25_000)
        self.assertEqual(dead.totals(60_000), {"1": 15_000})

    def test_each_return_from_the_dead_is_listed(self):
        """For the fight's events (fight_events): a death and its return; a
        player dead as the fight ended, up before it carries on; and one
        dead since an earlier pull, marked so."""
        dead = po.TimeDead()
        dead.begin(10_000, carried=["3"])
        dead.died("1", 20_000)
        dead.alive("1", 35_000)
        dead.alive("3", 40_000)
        dead.died("2", 50_000)
        dead.end(60_000)
        dead.alive("2", 75_000)
        self.assertEqual(dead.revived, [("1", 20_000, 35_000, False), ("3", 10_000, 40_000, True),
                                        ("2", 50_000, 75_000, False)])

    def test_the_end_closes_what_is_open_and_says_who_was_dead(self):
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.died("2", 50_000)
        dead.alive("1", 20_000)
        dead.end(60_000)
        self.assertEqual(dead.dead_at_end(), frozenset({"2"}))
        self.assertEqual(dead.totals(60_000), {"1": 10_000, "2": 10_000})

    def test_a_fight_the_game_cut_in_two_reopens_the_dead(self):
        dead = po.TimeDead()
        dead.died("2", 50_000)
        dead.end(60_000)
        dead.resume()
        self.assertIsNone(dead.at_end)
        dead.alive("2", 70_000)
        self.assertEqual(dead.totals(90_000), {"2": 20_000})

    def test_a_death_before_the_pull_counts_from_the_pull(self):
        dead = po.TimeDead()
        dead.died("1", 5_000)  # fell before the pull
        dead.begin(10_000)
        dead.end(130_000)
        self.assertEqual(dead.totals(130_000), {"1": 120_000})

    def test_a_late_death_stays_dead_should_the_fight_carry_on(self):
        dead = po.TimeDead()
        dead.end(60_000)
        dead.late_death("3", 60_400)
        self.assertEqual(dead.dead_at_end(), frozenset({"3"}))
        dead.resume()
        dead.end(80_000)
        self.assertEqual(dead.dead_at_end(), frozenset({"3"}))

    def test_the_dead_carried_from_the_last_fight(self):
        dead = po.TimeDead()
        dead.begin(100_000, carried={"4", "5"})
        self.assertTrue(dead.watches("4"))
        dead.alive("4", 103_000)  # back up: no 1 s wait, the death was long ago
        dead.end(160_000)
        self.assertEqual(dead.carried_at_end, frozenset({"5"}))
        self.assertEqual(dead.totals(160_000), {})
        self.assertEqual(dead.totals(160_000, carried=True), {"4": 3_000, "5": 60_000})

    def test_a_carried_player_who_dies_again_is_dead_from_then(self):
        dead = po.TimeDead()
        dead.begin(100_000, carried={"4"})
        dead.died("4", 110_000)
        self.assertNotIn("4", dead.carried)
        dead.end(120_000)
        self.assertEqual(dead.dead_at_end(), frozenset({"4"}))

    def test_one_seen_up_between_the_fights_is_not_carried(self):
        """Dead at the end stands for the fight's verdict; the next fight
        carries only those not seen up since (issue #223)."""
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.died("2", 29_800)
        self.assertEqual(dead.still_dead(), frozenset({"1", "2"}))
        dead.end(30_000)
        dead.alive("1", 35_000)
        dead.alive("2", 30_500)  # the dying lines' own: not up
        self.assertEqual(dead.dead_at_end(), frozenset({"1", "2"}))
        self.assertEqual(dead.still_dead(), frozenset({"2"}))
        dead.late_death("3", 30_200)
        self.assertEqual(dead.still_dead(), frozenset({"2", "3"}))

    def test_an_own_revive_is_up_for_time_dead_and_out_for_the_verdict(self):
        """Issue #223: dead at the end until a combat line shows them back
        in the fight; carried into the next fight for its verdict alone."""
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.died("2", 10_000)
        dead.alive("1", 20_000, own_revive=True)
        dead.alive("2", 20_000, own_revive=True)
        dead.alive("2", 25_000, fighting=True)  # back in the fight
        dead.end(30_000)
        self.assertEqual(dead.dead_at_end(), frozenset({"1"}))
        self.assertEqual(dead.totals(30_000), {"1": 10_000, "2": 10_000})
        self.assertEqual((dead.still_dead(), dead.still_out()), (frozenset(), frozenset({"1"})))
        later = po.TimeDead()
        later.begin(40_000, carried=dead.still_dead(), carried_out=dead.still_out())
        self.assertTrue(later.watches("1"))
        later.end(60_000)
        self.assertEqual((later.dead_at_end(), later.carried_at_end), (frozenset(), frozenset({"1"})))
        self.assertEqual(later.totals(60_000, carried=True), {})

    def test_an_own_revive_closing_nothing_leaves_no_one_out(self):
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.alive("1", 10_500, own_revive=True)  # the dying lines' own second
        self.assertEqual(dead.out, set())
        dead.alive("3", 20_000, own_revive=True)  # never dead in this fight
        self.assertEqual(dead.dead_at_end(), frozenset({"1"}))

    def test_a_carried_player_up_by_their_own_revive_is_carried_out(self):
        dead = po.TimeDead()
        dead.begin(100_000, carried={"4"})
        dead.alive("4", 103_000, own_revive=True)
        self.assertEqual((dead.out, dead.carried_out), (set(), {"4"}))
        dead.died("4", 110_000)
        self.assertEqual(dead.carried_out, set())

    def test_out_at_end_names_those_dead_at_the_end_by_their_own_revive_alone(self):
        """Up again before the end, and on the dead list for the verdict
        only: their last death did not last to the end (the Deaths tab).
        Like the dead-at-end list, it stands once the fight has ended."""
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.died("2", 10_000)
        dead.alive("1", 20_000, own_revive=True)
        self.assertEqual(dead.out_at_end(), frozenset({"1"}))
        dead.end(30_000)
        self.assertEqual((dead.dead_at_end(), dead.out_at_end()),
                         (frozenset({"1", "2"}), frozenset({"1"})))
        dead.alive("1", 31_000, fighting=True)
        self.assertEqual((dead.out_at_end(), dead.still_out()), (frozenset({"1"}), frozenset()))
        dead.resume()
        self.assertEqual(dead.out_at_end(), frozenset())

    def test_a_late_death_ends_being_out(self):
        """Up by their own revive, then dead again just after END_COMBAT:
        dead to the end, and carried as the dead are, not as those out."""
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.alive("1", 20_000, own_revive=True)
        dead.end(30_000)
        dead.late_death("1", 30_200)
        self.assertEqual((dead.dead_at_end(), dead.out_at_end(), dead.still_out()),
                         (frozenset({"1"}), frozenset(), frozenset()))
        self.assertEqual(dead.still_dead(), frozenset({"1"}))

    def test_a_late_deaths_first_second_counts_from_the_death_itself(self):
        """A death read from 0 health 800 ms before END_COMBAT and counted
        after it: a line 1.4 s after the death shows the player up, though
        it is only 600 ms after END_COMBAT."""
        dead = po.TimeDead()
        dead.end(30_000)
        dead.late_death("1", 29_200)
        dead.alive("1", 30_100)  # the dying lines' own second
        self.assertEqual(dead.still_dead(), frozenset({"1"}))
        dead.alive("1", 30_600)
        self.assertEqual(dead.still_dead(), frozenset())

    def test_a_pull_in_three_parts_keeps_those_carried_through_the_second(self):
        """Dead, or out by their own revive, in the first part and seen on
        no line of the second: carried into the third too."""
        first = po.TimeDead()
        first.died("1", 10_000)
        first.died("2", 10_000)
        first.died("3", 10_000)
        first.alive("2", 15_000, own_revive=True)
        first.end(20_000)
        second = po.TimeDead()
        second.begin(30_000, carried=first.still_dead(), carried_out=first.still_out())
        second.alive("3", 35_000)  # seen up in the second part: carried no further
        second.end(40_000)
        self.assertEqual((second.still_dead(), second.still_out()),
                         (frozenset({"1"}), frozenset({"2"})))
        third = po.TimeDead()
        third.begin(50_000, carried=second.still_dead(), carried_out=second.still_out())
        third.end(60_000)
        self.assertEqual(third.carried_at_end, frozenset({"1", "2"}))
        self.assertEqual(third.totals(60_000, carried=True), {"1": 10_000})

    def test_a_record_back_on_a_new_key_takes_what_is_held_for_it(self):
        """Issue #267: carried dead, out by their own revive, or dead since
        before the pull under the key the last fight knew them by; the
        fight's lines name them by the new one."""
        dead = po.TimeDead()
        dead.died("3", 95_000)  # fell before the pull
        dead.died("4", 90_000)
        dead.alive("4", 96_000, own_revive=True)  # and one up by their own revive
        dead.begin(100_000, carried={"1"}, carried_out={"2"})
        for old, new in (("1", "11"), ("2", "12"), ("3", "13"), ("4", "14")):
            dead.rekey(old, new)
        dead.rekey("9", "19")  # nothing held: nothing moves
        self.assertEqual([dead.watches(key) for key in ("1", "2", "3", "4", "19")], [False] * 5)
        self.assertEqual([dead.watches(key) for key in ("11", "12", "13", "14")], [True] * 4)
        dead.alive("11", 103_000)
        dead.alive("13", 104_000)
        dead.end(160_000)
        self.assertEqual((dead.dead_at_end(), dead.carried_at_end),
                         (frozenset({"14"}), frozenset({"12"})))
        self.assertEqual(dead.totals(160_000, carried=True), {"11": 3_000, "13": 4_000})
        self.assertEqual(dead.revived, [("14", 90_000, 96_000, False),
                                        ("11", 100_000, 103_000, True),
                                        ("13", 95_000, 104_000, False)])

    def test_a_return_noted_before_the_new_key_moves_with_it(self):
        dead = po.TimeDead()
        dead.died("1", 10_000)
        dead.alive("1", 20_000)
        dead.rekey("1", "11")
        self.assertEqual(dead.revived, [("11", 10_000, 20_000, False)])

    def test_the_dead_of_an_ended_fight_move_and_are_dropped_too(self):
        """Dead, or carried, as the fight ended: held should it carry on."""
        dead = po.TimeDead()
        dead.begin(100_000, carried={"1", "2"})
        dead.died("3", 110_000)
        dead.died("4", 110_000)
        dead.end(160_000)
        dead.rekey("1", "11")
        dead.rekey("3", "13")
        self.assertEqual(dead.still_dead(), frozenset({"11", "2", "13", "4"}))
        dead.keep({"11", "13"})
        self.assertEqual(dead.still_dead(), frozenset({"11", "13"}))

    def test_only_the_players_on_the_list_are_kept(self):
        """Issue #267: a player who left while dead is on no later list,
        and nothing could show them up again."""
        dead = po.TimeDead()
        dead.died("3", 95_000)
        dead.died("4", 96_000)
        for key in ("8", "9"):  # up by their own revive before the pull
            dead.died(key, 90_000)
            dead.alive(key, 96_000, own_revive=True)
        dead.begin(100_000, carried={"1", "5"}, carried_out={"2", "6"})
        dead.keep({"3", "5", "6", "7", "9"})
        self.assertEqual([dead.watches(key) for key in ("1", "2", "3", "4", "5", "6", "8", "9")],
                         [False, False, True, False, True, True, False, True])
        dead.end(160_000)
        self.assertEqual((dead.dead_at_end(), dead.carried_at_end),
                         (frozenset({"3", "9"}), frozenset({"5", "6"})))
        self.assertEqual((dead.still_dead(), dead.still_out()),
                         (frozenset({"3", "5"}), frozenset({"6", "9"})))

    def test_who_is_held_dead(self):
        """In the fight, carried into it, and as it ended: a 0 on a new
        unit id of theirs is their corpse (the engine's _note_zero_state).
        One out by their own revive is watched, and up."""
        dead = po.TimeDead()
        dead.begin(100_000, carried={"1"}, carried_out={"2"})
        dead.died("3", 110_000)
        dead.died("4", 110_000)
        dead.alive("4", 120_000, own_revive=True)
        keys = ("1", "2", "3", "4", "5")
        self.assertEqual([dead.dead(key) for key in keys], [True, False, True, False, False])
        self.assertEqual([dead.watches(key) for key in keys], [True, True, True, True, False])
        dead.end(160_000)
        self.assertEqual([dead.dead(key) for key in keys], [True, False, True, False, False])
        self.assertEqual([dead.watches(key) for key in keys], [True, True, True, True, False])

    def test_with_no_one_left_to_watch_the_lines_are_not_read(self):
        dead = po.TimeDead()
        dead.begin(100_000, carried={"1"}, carried_out={"2"})
        self.assertTrue(dead.watching())
        dead.keep({"7"})
        self.assertFalse(dead.watching())


class TestTexts(unittest.TestCase):

    def test_health(self):
        self.assertEqual(po.health_text(62.4), "62%")
        self.assertEqual(po.health_text(8.14), "8.1%")
        self.assertEqual(po.health_text(0.04), "0.04%")
        self.assertEqual(po.health_text(None), "")

    def test_outcome_words(self):
        self.assertEqual(po.outcome_text(_pull(po.KILL)), "Kill")
        self.assertEqual(po.outcome_text(_pull(po.WIPE, 62.4)), "Wipe 62%")
        self.assertEqual(po.outcome_text(_pull(po.LEFT, 84.0)), "Left 84%")
        self.assertEqual(po.outcome_text(_pull(po.UNSEEN, 31.0, went_on=True)),
                         "Lost sight 31%, group went on")
        self.assertEqual(po.outcome_text(_pull(po.UNSEEN, 63.0, cut=True)), "Cut 63%")
        self.assertEqual(po.outcome_text(None), "")
        # Another unit took the most damage: the row is named after it
        self.assertEqual(po.outcome_text(_pull(po.WIPE, 62.4), title="Lieutenant Njordal"),
                         "Wipe, Lord Falgravn 62%")

    def test_clocks(self):
        # One format with the fight's duration in the list
        self.assertEqual(po.clock(48.2), "48s")
        self.assertEqual(po.clock(72), "1:12")
        self.assertEqual(po.mmss(98.9), "1:38")
        self.assertEqual(po.at_clock(102_500), "1:42")

    def test_twin_kills_name_the_encounter_but_wipe_health_names_the_member(self):
        for key, zone, names in (
                ("lucent-citadel-twins", "1478", ("Count Ryelaz", "Zilyesset")),
                ("maw-of-lorkhaj-twins", "725", ("Vashai", "S'kinrai"))):
            for boss in names:
                with self.subTest(boss=boss):
                    title = " and ".join(names)
                    pull = _pull(po.KILL, boss=boss, encounter_id=key, zone=f"{zone}|VETERAN")
                    self.assertEqual(po.outcome_text(pull, title), "Kill")
                    self.assertEqual(po.outcome_text(pull), "Kill")
                    self.assertEqual(po.outcome_text(pull, "Another title"), f"Kill ({boss})")
                    pull.update(outcome=po.WIPE, health_left=54.0)
                    self.assertEqual(po.outcome_text(pull, title), f"Wipe, {boss} 54%")
                    self.assertEqual(po.outcome_text(pull), f"Wipe, {boss} 54%")

    def test_a_late_end_trial_is_a_kill(self):
        pull = _pull(dead_at_end=list("abcdef"))
        self.assertEqual(pull["outcome"], po.WIPE)
        po.note_trial_end(pull)
        self.assertEqual(pull["outcome"], po.KILL)


class TestRuns(unittest.TestCase):

    def test_known_twins_share_a_run_without_sharing_filtered_names(self):
        facts = {"zone": "1478|VETERAN", "encounter_id": "lucent-citadel-twins"}
        a = _Entry(_pull(po.UNSEEN, 63.0, boss="Count Ryelaz", end_s=100.0, **facts))
        b = _Entry(_pull(po.WIPE, 40.0, boss="Zilyesset", start_s=112.0, end_s=200.0, **facts))
        c = _Entry(_pull(po.KILL, 0.0, boss="Zilyesset", start_s=300.0, **facts))
        d = _Entry(_pull(po.WIPE, 90.0, boss="Count Ryelaz", start_s=500.0, **facts))
        self.assertFalse(po.continues(a.pull, b.pull))
        self.assertEqual(po.pulls([a, b]), [[a], [b]])
        runs = po.runs([a, b, c, d])
        self.assertEqual(runs, [[[a], [b], [c]], [[d]]])
        for run in runs:
            self.assertEqual(po.run_name(run), "Count Ryelaz and Zilyesset")
        po.mark_context([a, b])
        self.assertFalse(a.pull["went_on"])
        self.assertFalse(a.pull["cut"])
        b.pull["zone"] = "1478|NORMAL"
        self.assertEqual(po.runs([a, b]), [[[a]], [[b]]])

    def test_one_mixed_pull_does_not_rename_a_run_of_twins(self):
        facts = {"zone": "1478|VETERAN"}
        twins = {**facts, "encounter_id": "lucent-citadel-twins"}
        wipes = [_Entry(_pull(po.WIPE, health, boss=boss, start_s=i * 200.0, **twins))
                 for i, (boss, health) in enumerate((("Zilyesset", 54.0), ("Count Ryelaz", 40.0)))]
        mixed = [_Entry(_pull(po.WIPE, 60.0, boss="Zilyesset", start_s=s, encounter_id="",
                              bosses=["Zilyesset", "Count Ryelaz", "Xoryn"], **facts))
                 for s in (600.0, 800.0, 1000.0)]
        for first in (wipes + mixed[:1], mixed[:1] + wipes, wipes + mixed[:2]):
            run, = po.runs(first)
            self.assertEqual(po.run_name(run), "Count Ryelaz and Zilyesset")
            self.assertIn("best Count Ryelaz 40%", po.run_summary(run))
        # Most of its pulls another fight's: named and written as before
        run, = po.runs(wipes[:1] + mixed)
        self.assertEqual(po.run_name(run), "Zilyesset")
        self.assertIn("best 54%", po.run_summary(run))

    def test_pulls_join_a_cut_fight_and_runs_end_at_a_kill(self):
        a = _Entry(_pull(po.UNSEEN, 63.0, end_s=100.0))
        b = _Entry(_pull(po.WIPE, 48.0, start_s=112.0, end_s=200.0, continues=True))
        trash = _Entry(None)
        c = _Entry(_pull(po.KILL, 0.0, start_s=250.0, end_s=400.0))
        d = _Entry(_pull(po.WIPE, 90.0, boss="Captain Vrol", start_s=500.0))
        self.assertEqual(po.pulls([a, b, trash, c, d]), [[a, b], [c], [d]])
        self.assertEqual(po.runs([a, b, trash, c, d]), [[[a, b], [c]], [[d]]])

    def test_encounters_whose_top_unit_alternates_stay_one_run(self):
        both = ["Reactor", "Reducer"]
        a = _Entry(_pull(po.WIPE, 40.0, boss="Reactor", bosses=both))
        b = _Entry(_pull(po.WIPE, 30.0, boss="Reducer", bosses=both[::-1]))
        c = _Entry(_pull(po.WIPE, 35.0, boss="Reducer", bosses=both[::-1]))
        self.assertEqual(len(po.runs([a, b, c])), 1)
        self.assertEqual(po.run_name(po.runs([a, b, c])[0]), "Reducer and Reactor")

    def test_an_add_on_top_once_does_not_name_the_run(self):
        both = ["Lord Falgravn", "Lieutenant Njordal"]
        fights = [_Entry(_pull(po.WIPE, 80.0, bosses=both)) for _ in range(11)]
        fights.insert(3, _Entry(_pull(po.WIPE, 85.0, boss="Lieutenant Njordal", bosses=both[::-1])))
        self.assertEqual(po.run_name(po.runs(fights)[0]), "Lord Falgravn")

    def test_mark_context(self):
        a = _Entry(_pull(po.UNSEEN, 63.0))
        b = _Entry(_pull(po.UNSEEN, 30.0, continues=True))
        c = _Entry(_pull(po.WIPE, 90.0, boss="Captain Vrol"))
        self.assertEqual(po.mark_context([a, b, c]), [a, b])
        self.assertEqual((a.pull["cut"], a.pull["went_on"]), (True, False))
        # Falgravn never came back and another boss was pulled after
        self.assertEqual((b.pull["cut"], b.pull["went_on"]), (False, True))
        self.assertEqual((c.pull["cut"], c.pull["went_on"]), (False, False))
        self.assertEqual(po.mark_context([a, b, c]), [])  # nothing changed
        # The boss came back: the group did not go on after all
        d = _Entry(_pull(po.WIPE, 70.0))
        self.assertEqual(po.mark_context([a, b, c, d]), [b])
        self.assertFalse(b.pull["went_on"])

    def test_went_on_is_said_of_lost_sight_only(self):
        wipe = _Entry(_pull(po.WIPE, 62.0))
        left = _Entry(_pull(po.LEFT, 84.0, boss="Captain Vrol"))
        po.mark_context([wipe, left, _Entry(_pull(po.KILL, 0.0, boss="Yandir the Butcher"))])
        self.assertFalse(wipe.pull["went_on"])
        self.assertFalse(left.pull["went_on"])

    def test_summary(self):
        pulls = [_Entry(_pull(po.WIPE, h, start_s=i * 100.0, end_s=i * 100.0 + 52.0))
                 for i, h in enumerate((84.0, 83.0, 86.0, 81.0, 62.0))]
        run = po.runs(pulls)[0]
        self.assertEqual(po.run_summary(run),
                         "Lord Falgravn: 5 pulls, best 62%, 4 wipes at 80 to 90%, 48s between pulls")
        pulls.append(_Entry(_pull(po.KILL, 0.0, start_s=548.0, end_s=700.0)))
        self.assertEqual(po.run_summary(po.runs(pulls)[0]),
                         "Lord Falgravn: 6 pulls, killed on pull 6, 4 wipes at 80 to 90%, "
                         "48s between pulls")

    def test_details(self):
        first = _Entry(_pull(po.WIPE, 80.0), [
            _recap("1", "@me", 5000, "Grievous Pulse", "Lord Falgravn"),
            _recap("2", "@other", 9000, "Sanguine Grasp", "Lieutenant Njordal")],
            time_dead={"1": 90_000, "2": 40_000})
        second = _Entry(_pull(po.WIPE, 70.0), [
            _recap("2", "@other", 3000, "Grievous Pulse", "Lord Falgravn")],
            time_dead={"2": 60_000})
        run = po.runs([first, second])[0]
        lines = po.run_details(run, _Mask(), longest_dead=True)
        self.assertEqual(lines[0], "First deaths: Grievous Pulse 2")
        self.assertEqual(lines[1], "Killers: Grievous Pulse 2, Sanguine Grasp (Lieutenant Njordal) 1;"
                                   " 67% by Lord Falgravn")
        self.assertEqual(lines[2], "Most time dead: @▒▒ 1:40, @me 1:30")
        # Only when asked: the hover asks, the recap does not (issue #301)
        self.assertEqual(po.run_details(run, _Mask()), lines[:2])

    def test_hide_names_hides_killers_without_merging_them(self):
        """Two players' kills with one ability stay two killers under Hide
        names, as without it: counted by the hidden names, which look alike,
        they made one count and pushed a killer off the line (found against
        main over 19 real blocks, the review of PR #208)."""
        fight = _Entry(_pull(po.WIPE, 80.0), [
            _recap("1", "@me", 1000, "Mirror Drain", "@duelist"),
            _recap("2", "@other", 2000, "Mirror Drain", "@rival"),
            _recap("3", "@third", 3000, "Flare", "Gloom Shaper"),
            _recap("4", "@fourth", 4000, "Flare", "Gloom Shaper")])
        run = [[fight]]
        self.assertEqual(po.run_details(run)[1], "Killers: Flare (Gloom Shaper) 2, "
                         "Mirror Drain (@duelist) 1, Mirror Drain (@rival) 1")
        self.assertEqual(po.run_details(run, _Mask())[1], "Killers: Flare (Gloom Shaper) 2, "
                         "Mirror Drain (@▒▒) 1, Mirror Drain (@▒▒) 1")

    def test_players_with_no_name_stay_apart(self):
        fight = _Entry(_pull(po.WIPE, 80.0), [
            _recap("5", "anon", 5000, "Claw", "Lord Falgravn"),
            _recap("6", "anon", 6000, "Claw", "Lord Falgravn")],
            time_dead={"5": 90_000, "6": 40_000})
        fight.players = [{"unit_id": "5", "role": "T", "class_abbr": "DK"}]
        lines = po.run_details([[fight]], _Mask(), longest_dead=True)
        self.assertEqual(lines[-1], "Most time dead: anon (T, DK) 1:30, anon 40s")


class TestFightTexts(unittest.TestCase):

    def test_first_death_line(self):
        entry = _Entry(_pull(po.WIPE, 62.0), [
            _recap("2", "@other", 102_000, "Grievous Pulse", "Lord Falgravn"),
            _recap("1", "@me", 150_000, "Claw", "Lord Falgravn")], duration_s=174.0, deaths=14)
        self.assertEqual(po.first_death_text(entry, _Mask()),
                         "First death: @▒▒ to Grievous Pulse (Lord Falgravn) at 1:42 · 14 deaths"
                         " · the pull ended 1:12 later")
        entry.pull = _pull(po.KILL, 0.0)
        self.assertEqual(po.first_death_text(entry),
                         "First death: @other to Grievous Pulse (Lord Falgravn) at 1:42 · 14 deaths")
        self.assertEqual(po.first_death_text(_Entry(_pull(po.KILL))), "")

    def test_time_dead_on_the_row_and_in_the_hover(self):
        entry = _Entry(time_dead={"1": 92_000, "2": 5_000}, duration_s=310.0)
        self.assertEqual(po.dead_row_text(entry, "1"), "dead 1:32")
        self.assertEqual(po.dead_row_text(entry, "2"), "")  # under a tenth of the fight
        self.assertEqual(po.dead_hover_text(entry, "1"), "Dead for 1:32 of 5:10 (30%)")
        self.assertEqual(po.dead_hover_text(entry, "3"), "")


if __name__ == "__main__":
    unittest.main()
