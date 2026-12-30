#!/usr/bin/env python3
"""The fight history across sessions (fight_index, issue #170): the line a
fight writes, the file, the comparison sets, a player's own history, the
run's best kill with this roster, and the backfill from split logs."""

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import boss_encounters
import fight_index as fi
from fight_history import FightHistoryEntry
from split_retention import session_stamp

ROSTER = [f"@p{i}" for i in range(12)]


class _Mask:
    def text(self, name):
        name = str(name or "")
        return "@▒▒" if name.startswith("@") and name != "@p0" else name


def _entry(start_s, outcome="kill", boss="Lord Falgravn", roster=ROSTER, version="eso.live.12.1",
           boss_dps=450_000.0, difficulty="VETERAN", rows=None):
    entry = FightHistoryEntry()
    entry.zone_id = "1196"
    entry.zone_name = "Kyne's Aegis"
    entry.difficulty = difficulty
    entry.game_version = version
    entry.duration_s = 180.0
    entry.dps_time_s = 178.0
    entry.group_dps = boss_dps * 1.2
    entry.group_boss_dps = boss_dps
    entry.deaths = 2
    entry.pull = {"boss": boss, "bosses": [boss], "outcome": outcome, "health_left": 0.0,
                  "players": len(roster), "start_s": start_s, "end_s": start_s + 180.0}
    entry.player_names = [{"name": h, "character": h[1:], "is_local": h == "@p0"} for h in roster]
    entry.players = rows if rows is not None else [
        {"name": h, "unit_id": str(i), "role": "D", "class_abbr": "NB",
         "boss_dps": boss_dps / len(roster) + i, "dps": boss_dps / len(roster)}
        for i, h in enumerate(roster)]
    entry.time_dead = {"3": 4_000}
    return entry


def _twin_entry(start_s, boss="Count Ryelaz", zone_id="1478", **kwargs):
    entry = _entry(start_s, boss=boss, **kwargs)
    entry.zone_id = zone_id
    entry.zone_name = "Lucent Citadel" if zone_id == "1478" else "Maw of Lorkhaj"
    return entry


class TestLine(unittest.TestCase):

    def test_the_line_holds_the_figures_not_the_build(self):
        entry = _entry(1_000_000.0)
        entry.players.append({"name": "anon", "unit_id": "99", "role": "H", "class_abbr": "Templar",
                              "boss_dps": 10.0, "dps": 12.0})
        entry.players.append({"name": "@p0's Companion", "unit_id": "c1", "companion": True})
        line = fi.fight_line(entry, "0.29.0")
        self.assertEqual(line["key"], "1000000.000")
        self.assertEqual((line["boss"], line["outcome"], line["game"], line["app"]),
                         ("Lord Falgravn", "kill", "eso.live.12.1", "0.29.0"))
        self.assertEqual(line["handles"], sorted(ROSTER))
        self.assertEqual(line["local"], "@p0")
        self.assertEqual(len(line["rows"]), 13)  # the companion is left out
        self.assertEqual(line["rows"][-1]["handle"], "")  # anonymous: never matched
        self.assertEqual(line["rows"][3]["dead_ms"], 4_000)
        self.assertNotIn("gear", json.dumps(line))

    def test_no_pull_or_no_start_no_line(self):
        entry = _entry(1_000_000.0)
        entry.pull = None
        self.assertIsNone(fi.fight_line(entry))
        entry = _entry(1_000_000.0)
        entry.pull["start_s"] = None
        self.assertIsNone(fi.fight_line(entry))


class TestFile(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / fi.INDEX_NAME

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_line_is_written_once_and_an_update_appends(self):
        index = fi.FightIndex(self.path)
        line = fi.fight_line(_entry(1_000_000.0))
        self.assertTrue(index.add(line))
        self.assertFalse(index.add(dict(line)))  # a restart's replay: nothing new
        changed = dict(line, deaths=5)
        self.assertTrue(index.add(changed))
        self.assertEqual(len(self.path.read_text(encoding="utf-8").splitlines()), 2)
        again = fi.FightIndex(self.path)
        self.assertEqual(again.load(), 1)
        self.assertEqual(again.lines[line["key"]]["deaths"], 5)  # the last per key

    def test_a_bad_or_half_written_line_is_skipped(self):
        good = fi.fight_line(_entry(1_000_000.0))
        self.path.write_text(json.dumps(good) + "\nnot json\n" + json.dumps(good)[:40],
                             encoding="utf-8")
        index = fi.FightIndex(self.path)
        self.assertEqual(index.load(), 1)
        self.assertEqual(index.skipped, 2)

    def test_a_missing_file_is_an_empty_index(self):
        self.assertEqual(fi.FightIndex(self.path).load(), 0)

    def test_a_file_held_elsewhere_keeps_the_lines_for_the_next_write(self):
        self.path.mkdir()  # cannot be opened for appending, like a locked file
        index = fi.FightIndex(self.path)
        self.assertTrue(index.add(fi.fight_line(_entry(1_000_000.0))))
        self.assertEqual(index.pending(), 1)
        self.path.rmdir()
        index.add(fi.fight_line(_entry(2_000_000.0)))
        self.assertEqual(index.pending(), 0)
        self.assertEqual(fi.FightIndex(self.path).load(), 2)


class TestComparison(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.index = fi.FightIndex(Path(self.tmp.name) / fi.INDEX_NAME)

    def tearDown(self):
        self.tmp.cleanup()

    def _add(self, *entries):
        for entry in entries:
            self.index.add(fi.fight_line(entry))

    def test_the_boss_wide_set_alone(self):
        strangers = [f"@s{i}" for i in range(12)]
        self._add(_entry(100.0, roster=strangers, boss_dps=400_000),
                  _entry(200.0, roster=strangers, boss_dps=500_000))
        found = fi.comparison(self.index, _entry(300.0, boss_dps=512_000))
        self.assertEqual(fi.comparison_text(found),
                         "Your Lord Falgravn kills: median 450.0k over 2, best 500.0k. This pull: 512.0k")

    def test_this_roster_on_this_version(self):
        strangers = [f"@s{i}" for i in range(12)]
        self._add(_entry(100.0, roster=strangers, boss_dps=300_000),
                  *[_entry(200.0 + i, boss_dps=470_000 + i) for i in range(3)])
        text = fi.comparison_text(fi.comparison(self.index, _entry(300.0, boss_dps=512_000)))
        self.assertIn("; with 8+ of this roster on 12.1: median 470.0k over 3", text)
        self.assertTrue(text.startswith("Your Lord Falgravn kills: median 470.0k over 4, best 470.0k"))

    def test_this_roster_on_any_version_when_the_version_leaves_too_few(self):
        strangers = [f"@s{i}" for i in range(12)]
        self._add(_entry(100.0, roster=strangers),
                  _entry(201.0, version="eso.live.11.3"), _entry(202.0, version="eso.live.12.0"),
                  _entry(203.0))
        text = fi.comparison_text(fi.comparison(self.index, _entry(300.0)))
        self.assertIn("; with 8+ of this roster: median", text)
        self.assertNotIn(" on 12.1", text)

    def test_only_earlier_kills_of_the_boss_at_the_difficulty(self):
        self._add(_entry(400.0),  # later
                  _entry(100.0, outcome="wipe"),
                  _entry(150.0, difficulty="NORMAL"),
                  _entry(160.0, boss="Captain Vrol"))
        self.assertIsNone(fi.comparison(self.index, _entry(300.0)))
        self.assertEqual(fi.comparison_text(None), "")

    def test_one_earlier_kill(self):
        self._add(_entry(100.0, roster=[f"@s{i}" for i in range(12)], boss_dps=441_000))
        # A fight with no boss figure is read by all its damage
        entry = _entry(300.0, boss_dps=0)
        entry.group_dps = 540_000.0
        self.assertEqual(fi.comparison_text(fi.comparison(self.index, entry)),
                         "Your earlier Lord Falgravn kill: 441.0k. This pull: 540.0k")

    def test_legacy_twin_history_merges_once_without_rewriting_the_file(self):
        for offset, zone, members, title in (
                (0, "1478", ("Count Ryelaz", "Zilyesset"), "Count Ryelaz and Zilyesset"),
                (1000, "725", ("Vashai", "S'Kinrai"), "Vashai and S'kinrai"),
                (2000, "1548", ("Jynorah", "Skorkhif"), "Jynorah and Skorkhif"),
                (3000, "1344", ("Lylanar", "Turlassil"), "Lylanar and Turlassil"),
                (4000, "975", ("Hunter-Killer Negatrix", "Hunter-Killer Positrox"),
                 "Hunter-Killers Negatrix and Positrox")):
            with self.subTest(zone=zone):
                first = _twin_entry(offset + 100, members[0], zone, boss_dps=400_000)
                second = _twin_entry(offset + 200, members[1], zone, boss_dps=500_000)
                second.pull["bosses"] = list(members)
                self._add(first, second)
                # A revised line changes which member led this same fight.
                first.pull.update(boss=members[1], bosses=[members[1]])
                updated = fi.fight_line(first)
                updated.pop("bosses")
                self.index.add(updated)
                written = self.index.path.read_bytes()
                self.index.load()
                self.assertEqual(self.index.path.read_bytes(), written)
                for name in members:
                    kills = self.index.kills(zone, "VETERAN", name, offset + 300)
                    self.assertEqual([line["start_s"] for line in kills],
                                     [offset + 100, offset + 200])
                current = _twin_entry(offset + 300, members[0], zone)
                found = fi.comparison(self.index, current)
                self.assertEqual(found["boss"], title)
                self.assertEqual(found["all"], [400_000, 500_000])
                self.assertIn(f"Your {title} kills", fi.comparison_text(found))
                values = fi.player_history(self.index, current, "@p0")
                self.assertEqual(len(values), 2)
                self.assertTrue(fi.player_history_text(current, "@p0", values).startswith(
                    f"@p0 on {title}: "))
                self.assertEqual(fi.run_best_kill(self.index, [[current]]), 500_000)

    def test_twin_history_filters_and_ambiguous_chain_pulls(self):
        normal = _twin_entry(250, difficulty="NORMAL")
        other_zone = _twin_entry(260, "Zilyesset", zone_id="725")
        wipe = _twin_entry(270, outcome="wipe")
        tail = _twin_entry(280, "Zilyesset")
        tail.pull["continues"] = True
        chain = _twin_entry(150)
        chain.pull["bosses"] = ["Count Ryelaz", "Xoryn"]
        current = _twin_entry(300)
        self._add(_twin_entry(100), _twin_entry(200, "Zilyesset"),
                  normal, other_zone, wipe, tail, chain, current, _twin_entry(400))
        self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)],
                         [100, 200])
        current.pull["bosses"] = ["Count Ryelaz", "Xoryn"]
        self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)],
                         [150])
        self.assertEqual(fi.comparison(self.index, current)["boss"], "Count Ryelaz")

    def test_new_identity_preserves_a_deliberate_nonmatch_and_matches_legacy_rows(self):
        legacy = _twin_entry(100)
        known = _twin_entry(200, "Zilyesset")
        known.pull["encounter_id"] = "lucent-citadel-twins"
        unknown = _twin_entry(250)
        unknown.pull["encounter_id"] = ""
        self._add(legacy, known, unknown)
        self.index.load()
        self.assertNotIn("encounter_id", self.index.lines["100.000"])
        self.assertEqual(self.index.lines["250.000"]["encounter_id"], "")
        current = _twin_entry(300)
        current.pull["encounter_id"] = "lucent-citadel-twins"
        self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)],
                         [100, 200])
        current.pull["encounter_id"] = ""
        self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)], [250])
        self.assertEqual(fi.comparison(self.index, current)["boss"], "Count Ryelaz")
        # Updating a legacy line to a deliberate nonmatch moves it out of the shared key.
        legacy.pull["encounter_id"] = ""
        self._add(legacy)
        current.pull["encounter_id"] = "lucent-citadel-twins"
        self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)], [200])

    def test_older_twin_kills_of_a_client_in_another_language_are_found(self):
        """A log names its bosses in the client's language, which the
        English aliases miss: 'Graf Ryelaz' stands in for such a name."""
        pair = ["Graf Ryelaz", "Zilyesset"]
        older = [_twin_entry(100 + i, boss) for i, boss in enumerate(pair * 2)]
        for entry in older:
            entry.pull["bosses"] = list(pair)
        chain = _twin_entry(150, "Zilyesset")
        chain.pull["bosses"] = ["Zilyesset", "Graf Ryelaz", "Xoryn"]
        unlisted = _twin_entry(160, "Zilyesset")
        unlisted.pull["encounter_id"] = ""
        normal = _twin_entry(170, "Zilyesset", difficulty="NORMAL")
        normal.pull["bosses"] = list(pair)
        elsewhere = _twin_entry(180, "Zilyesset", "725")
        elsewhere.pull["bosses"] = list(pair)
        self._add(*older, chain, unlisted, normal, elsewhere)
        current = _twin_entry(300, "Zilyesset")
        current.pull.update(bosses=list(pair), encounter_id="lucent-citadel-twins")
        starts = [100, 101, 102, 103]
        self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)], starts)
        # A pull that saw one twin learns the other's name from the pair's
        # own lines
        current.pull["bosses"] = ["Zilyesset"]
        self.assertEqual(fi.earlier_kills(self.index, current), [])
        named = _twin_entry(200, "Graf Ryelaz")
        named.pull.update(bosses=list(pair), encounter_id="lucent-citadel-twins")
        self._add(named)
        self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)],
                         [*starts, 200])

    def test_an_older_kill_of_a_listed_pair_is_read_again(self):
        """A stored kill of each listed pair from before the list knew it, one
        twin's name and no 'twins', is doubtful: the next build reads its log
        again (issue #462). Hel Ra's Yokedas are not listed, so theirs is not."""
        for start, zone, boss in ((100, "975", "Hunter-Killer Positrox"),
                                  (200, "975", "Hunter-Killer Negatrix"),
                                  (300, "1344", "Turlassil"),
                                  (400, "636", "Yokeda Kai")):
            entry = _twin_entry(start, boss, zone)
            line = fi.fight_line(entry)
            # Written before its zone was listed: neither key
            line.pop("encounter_id", None)
            line.pop("twins", None)
            self.index.add(line)
        self.assertEqual(sorted(line["start_s"] for line in self.index.doubtful_twin_kills()),
                         [100, 200, 300])

    def test_an_older_line_read_again_is_written_once_more_only_in_a_listed_zone(self):
        for zone, boss, encounter_id, written in (
                ("1478", "Zilyesset", "lucent-citadel-twins", True),
                ("1478", "Zilyesset", "", True), ("1196", "Captain Vrol", "", False)):
            with self.subTest(zone=zone, boss=boss, encounter_id=encounter_id):
                index = fi.FightIndex(self.index.path.with_name(f"{boss}-{encounter_id}.jsonl"))
                entry = _twin_entry(100, boss, zone)
                index.add(fi.fight_line(entry))
                entry.pull["encounter_id"] = encounter_id
                self.assertEqual(index.add(fi.fight_line(entry)), written)
                self.assertFalse(index.add(fi.fight_line(entry)))

    def test_a_pair_listed_later_finds_the_kills_stored_before(self):
        for start, boss in ((100, "Left Twin"), (200, "Right Twin")):
            entry = _twin_entry(start, boss, "9999")
            entry.pull["encounter_id"] = ""
            self._add(entry)
        pair = boss_encounters.BossEncounter(
            "later-twins", "9999", (("1", "Left Twin"), ("2", "Right Twin")))
        with mock.patch.object(boss_encounters, "ENCOUNTERS", (*boss_encounters.ENCOUNTERS, pair)):
            self.index.load()
            current = _twin_entry(300, "Left Twin", "9999")
            current.pull["encounter_id"] = pair.key
            self.assertEqual([line["start_s"] for line in fi.earlier_kills(self.index, current)],
                             [100, 200])

    def test_a_run_that_began_with_a_mixed_pull_keeps_its_best_kill(self):
        self._add(_twin_entry(100, "Zilyesset", boss_dps=500_000))
        twin = [_twin_entry(start, outcome="wipe") for start in (600, 800)]
        for entry in twin:
            entry.pull.update(encounter_id="lucent-citadel-twins", zone="1478|VETERAN")
        mixed = _twin_entry(400, outcome="wipe")
        mixed.pull.update(encounter_id="", zone="1478|VETERAN", bosses=["Count Ryelaz", "Xoryn"])
        for run in ([[mixed], [twin[0]], [twin[1]]], [[twin[0]], [twin[1]], [mixed]]):
            self.assertEqual(fi.run_best_kill(self.index, run), 500_000)

    def test_a_hand_edited_bosses_field_does_not_stop_the_load(self):
        line = fi.fight_line(_twin_entry(100))
        for i, bosses in enumerate(([1], 5, "Zilyesset", {"a": 1}, None, [None, "Count Ryelaz"])):
            with open(self.index.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({**line, "key": f"k{i}", "bosses": bosses}) + "\n")
        self.assertEqual(self.index.load(), 6)
        self.assertEqual(len(self.index.kills("1478", "VETERAN", "Zilyesset", None)), 5)

    def test_merged_twin_history_keeps_roster_and_version_narrowing(self):
        strangers = [f"@s{i}" for i in range(12)]
        self._add(_twin_entry(100, roster=strangers, boss_dps=300_000),
                  _twin_entry(200, "Zilyesset", boss_dps=400_000),
                  _twin_entry(210, boss_dps=500_000),
                  _twin_entry(220, "Zilyesset", boss_dps=600_000))
        current = _twin_entry(300)
        found = fi.comparison(self.index, current)
        self.assertEqual(found["all"], [300_000, 400_000, 500_000, 600_000])
        self.assertEqual(found["narrow"], [400_000, 500_000, 600_000])
        self.assertEqual(found["label"], "with 8+ of this roster on 12.1")
        self._add(_twin_entry(220, "Zilyesset", version="eso.live.11.3", boss_dps=600_000))
        found = fi.comparison(self.index, current)
        self.assertEqual(found["narrow"], [400_000, 500_000, 600_000])
        self.assertEqual(found["label"], "with 8+ of this roster")


class TestPlayer(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.index = fi.FightIndex(Path(self.tmp.name) / fi.INDEX_NAME)
        for start, dps in ((100.0, 300_000), (200.0, 360_000), (250.0, 420_000), (260.0, 480_000)):
            self.index.add(fi.fight_line(_entry(start, boss_dps=dps)))

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_last_three_kills_most_recent_first(self):
        entry = _entry(300.0)
        values = fi.player_history(self.index, entry, "@p2")
        self.assertEqual(len(values), 3)
        self.assertGreater(values[0], values[1])
        self.assertEqual(fi.player_history_text(entry, "@p2", values),
                         "@p2 on Lord Falgravn: 40.0k, 35.0k, 30.0k in their last three kills with you")
        self.assertTrue(fi.player_history_text(entry, "@p0", fi.player_history(
            self.index, entry, "@p0"), _Mask()).endswith("in your last three kills"))
        self.assertTrue(fi.player_history_text(entry, "@p2", values, _Mask()).startswith("@▒▒ on "))

    def test_an_anonymous_or_unknown_player_has_none(self):
        entry = _entry(300.0)
        self.assertEqual(fi.player_history(self.index, entry, "anon"), [])
        self.assertEqual(fi.player_history(self.index, entry, "@nobody"), [])
        self.assertEqual(fi.player_history_text(entry, "@nobody", []), "")

    def test_the_runs_best_kill_with_this_roster(self):
        run = [[_entry(300.0, outcome="wipe")], [_entry(400.0, outcome="wipe")]]
        self.assertEqual(fi.run_best_kill(self.index, run), 480_000)
        strangers = [[_entry(300.0, outcome="wipe", roster=[f"@s{i}" for i in range(12)])]]
        self.assertIsNone(fi.run_best_kill(self.index, strangers))


EPOCH = 1755729685851
_PLAYER = "22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


def _log(start_ms, boss_dies=True):
    boss = "287485/287485,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"
    lines = [
        f'5,BEGIN_LOG,{EPOCH + start_ms},15,"NA Megaserver","en","eso.live.12.1"',
        '1000,ZONE_CHANGED,1196,"Kyne\'s Aegis",VETERAN',
        '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,117,7,"Beam Hal","@me",17085246191555785013,50,3084,0,PLAYER_ALLY,T',
        '2000,UNIT_ADDED,2,PLAYER,F,2,0,F,6,1,"Templar Friend","@templar",1708524619155578000,50,787,0,PLAYER_ALLY,T',
        '2500,UNIT_ADDED,70,MONSTER,F,0,105634,T,0,0,"Lord Falgravn","",0,50,160,0,HOSTILE,F',
        '10000,BEGIN_COMBAT',
        f'11000,COMBAT_EVENT,DAMAGE,PHYSICAL,0,1000,0,1,12437,1,{_PLAYER},70,{boss}',
    ]
    if boss_dies:
        lines.append(f'15000,COMBAT_EVENT,DIED_XP,PHYSICAL,0,32,0,2,217348,1,{_PLAYER},70,'
                     '0/287485,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3')
    lines.append('16000,END_COMBAT')
    return "\n".join(lines) + "\n"


class TestBackfill(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.splits = root / "splits"
        self.splits.mkdir()
        (self.splits / "260101200000-Kyne's-Aegis-vet.log").write_text(_log(0), encoding="utf-8")
        (self.splits / "260102200000-Kyne's-Aegis-vet.log").write_text(_log(86_400_000),
                                                                        encoding="utf-8")
        # A byte-identical copy, as the old splitter made (issue #85)
        (self.splits / "260102200000-Kyne's-Aegis-vet-1.log").write_text(_log(86_400_000),
                                                                          encoding="utf-8")
        (self.splits / "260102200000-Kyne's-Aegis-vet-report.txt").write_text("x", encoding="utf-8")
        self.index = fi.FightIndex(root / fi.INDEX_NAME)

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def _analyzer():
        from esolog_tail import ESOLogAnalyzer, FightHistory
        analyzer = ESOLogAnalyzer()
        analyzer.fight_history = FightHistory()
        return analyzer

    def test_the_split_logs_through_the_engine_once(self):
        steps = []
        result = fi.backfill(self.splits, self.index, self._analyzer, "0.29.0",
                             progress=lambda label, done, total: steps.append((label, done, total)))
        self.assertEqual(result, {"logs": 2, "skipped": 1, "failed": 0, "partly": 0, "fights": 2, "left": 0})
        self.assertEqual(len(self.index), 2)
        line = next(iter(self.index.lines.values()))
        self.assertEqual((line["boss"], line["outcome"], line["game"]),
                         ("Lord Falgravn", "kill", "eso.live.12.1"))
        self.assertTrue(steps and steps[0][0].startswith("Fight history: log 1 of 3"))
        # Done is noted: the next build reads nothing
        again = fi.backfill(self.splits, fi.FightIndex(self.index.path), self._analyzer)
        self.assertEqual(again, {"logs": 0, "skipped": 0, "failed": 0, "partly": 0, "fights": 0, "left": 0})

    def test_only_the_splitters_files(self):
        self.assertTrue(fi.is_split_name("260113192924-Kyne's-Aegis-vet-14.log"))
        self.assertTrue(fi.is_split_name("260113192924-Kyne's-Aegis-vet.zip"))
        # A blank split folder is the log's own: never the live log or an archive
        self.assertFalse(fi.is_split_name("Encounter.log"))
        self.assertFalse(fi.is_split_name("20250929-Encounter.log"))
        self.assertFalse(fi.is_split_name("260102200000-Kyne's-Aegis-vet-report.txt"))

    def test_a_cancel_stops_and_the_next_build_carries_on(self):
        import review_load
        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(review_load.ReviewCancelled):
            fi.backfill(self.splits, self.index, self._analyzer, cancel=cancel)
        result = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual(result["logs"], 2)

    def test_a_log_that_will_not_read_does_not_stop_the_rest(self):
        (self.splits / "260102200000-Kyne's-Aegis-vet-1.log").unlink()
        calls = []

        def make():
            calls.append(1)
            if len(calls) == 1:  # the newest, read first
                raise RuntimeError("an engine error on one odd log")
            return self._analyzer()

        result = fi.backfill(self.splits, self.index, make)
        self.assertEqual((result["failed"], result["logs"], result["fights"]), (1, 1, 1))
        self.assertEqual(self.index.done_names(), {"260101200000-Kyne's-Aegis-vet.log"})
        # The failed log is tried again by the next build
        again = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual((again["failed"], again["logs"], again["fights"]), (0, 1, 1))

    def test_a_log_is_noted_done_only_once_its_lines_are_on_disk(self):
        self.index.path.mkdir()  # held: nothing can be written
        result = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual((result["logs"], result["skipped"]), (2, 1))
        # Neither the logs read nor the copy passed over
        self.assertEqual(self.index.done_names(), set())
        self.assertEqual(self.index.pending(), 2)
        self.index.path.rmdir()
        again = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual((again["logs"], again["skipped"]), (2, 1))
        self.assertEqual((len(self.index.done_names()), self.index.pending()), (3, 0))
        self.assertEqual(fi.FightIndex(self.index.path).load(), 2)  # on disk now

    def test_a_log_zipped_after_it_was_read_is_not_read_again(self):
        import zipfile
        fi.backfill(self.splits, self.index, self._analyzer)
        name = "260101200000-Kyne's-Aegis-vet.log"
        log = self.splits / name
        with zipfile.ZipFile(self.splits / (name + ".zip"), "w") as zf:
            zf.write(log, name)
        log.unlink()
        result = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual(result["logs"], 0)

    def test_a_damaged_zip_is_left_out_and_the_rest_is_read(self):
        """Its list of files gave an error that was not caught, and the
        build ended there (found with issue #578)."""
        import zipfile
        others = fi.split_logs(self.splits)
        self.assertTrue(others)
        name = "260103200000-Kyne's-Aegis-vet.log"
        zipped = self.splits / (name + ".zip")
        with zipfile.ZipFile(zipped, "w") as zf:
            zf.writestr(name, "")
        raw = bytearray(zipped.read_bytes())
        raw[raw.rfind(b"PK\x01\x02") + 6] = 203  # a zip version there is none of
        zipped.write_bytes(raw)
        self.assertEqual(fi.split_logs(self.splits), others)

    def test_copies_are_known_across_builds_and_a_cut_short_one_is_read(self):
        fi.backfill(self.splits, self.index, self._analyzer)
        full = (self.splits / "260102200000-Kyne's-Aegis-vet.log").read_text(encoding="utf-8")
        (self.splits / "260102200000-Kyne's-Aegis-vet-2.log").write_text(full, encoding="utf-8")
        (self.splits / "260102200000-Kyne's-Aegis-vet-3.log").write_text(full[:-20],
                                                                          encoding="utf-8")
        result = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual((result["skipped"], result["logs"]), (1, 1))

    def test_a_copy_zipped_under_its_own_name_is_known(self):
        import zipfile
        name = "260102200000-Kyne's-Aegis-vet-1.log"
        with zipfile.ZipFile(self.splits / (name + ".zip"), "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(self.splits / name, name)
        (self.splits / name).unlink()
        result = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual((result["logs"], result["skipped"], result["fights"]), (2, 1, 2))

    def test_two_instances_of_a_session_are_no_copies_whatever_they_share(self):
        """Both files open with the session's definitions, more of them than
        a copy's mark was read from, and are of one size (PR #621)."""
        import zipfile
        begin, rest = _log(172_800_000).split("\n", 1)
        known = "".join(f'5,ABILITY_INFO,{n},"{"x" * 90}","/a.dds",F,T\n' for n in range(3000))
        self.assertGreater(len(known), fi.HEAD_BYTES)
        first = f"{begin}\n{known}{rest}"
        later = first.replace("ZONE_CHANGED,1196", "ZONE_CHANGED,1197")
        self.assertNotEqual(later, first)
        plain = self.splits / "260103200000-Kyne's-Aegis-vet.log"
        plain.write_bytes(first.encode("utf-8"))
        name = "260103200000-Kyne's-Hall-vet.log"
        with zipfile.ZipFile(self.splits / (name + ".zip"), "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(name, later.encode("utf-8"))
        copy = plain.with_name(plain.name.replace(".log", "-1.log"))
        copy.write_bytes(plain.read_bytes())
        result = fi.backfill(self.splits, self.index, self._analyzer)
        # The copy of setUp's and this one are passed over, the instance is not
        self.assertEqual((result["logs"], result["skipped"], result["failed"]), (4, 2, 0))

    def test_a_whole_sessions_mark_is_the_one_stored_before(self):
        """Or every log of a history would be read again."""
        import hashlib
        path = self.splits / "260103200000-Kyne's-Aegis-vet.log"
        path.write_text(_log(172_800_000) + "x" * fi.HEAD_BYTES, encoding="utf-8")
        data = path.read_bytes()
        self.assertEqual(fi._copy_hash(path, None, len(data)),
                         f"{hashlib.sha1(data[:262144]).hexdigest()}:{len(data)}")

    def test_a_sessions_cut_short_split_is_read_before_the_full_one(self):
        # The full log, read last, keeps its lines where the two differ
        from unittest import mock

        import review_load
        full = (self.splits / "260102200000-Kyne's-Aegis-vet.log").read_text(encoding="utf-8")
        (self.splits / "260102200000-Kyne's-Aegis-vet-1.log").write_text(
            full[:len(full) // 2], encoding="utf-8")
        read = []

        def replay(_analyzer, path, *_args):
            read.append(path.name)
            return path.name, []

        with mock.patch.object(review_load, "replay_log", replay):
            fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual(read, ["260102200000-Kyne's-Aegis-vet-1.log",
                                "260102200000-Kyne's-Aegis-vet.log",
                                "260101200000-Kyne's-Aegis-vet.log"])

    def test_the_full_logs_line_stands_over_a_cut_copys_open_fight(self):
        # The copy breaks off in the fight, which it lists as it stood (#460)
        full = (self.splits / "260102200000-Kyne's-Aegis-vet.log").read_text(encoding="utf-8")
        cut = self.splits / "260102200000-Kyne's-Aegis-vet-1.log"
        cut.write_text(full[:full.index("15000,COMBAT_EVENT")], encoding="utf-8")
        splits = Path(self.tmp.name) / "alone"
        splits.mkdir()
        alone = fi.FightIndex(splits / fi.INDEX_NAME)  # with notes of its own
        (splits / cut.name).write_bytes(cut.read_bytes())
        fi.backfill(splits, alone, self._analyzer)
        self.assertEqual([line["outcome"] for line in alone.lines.values()], ["stopped"])
        result = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual((result["logs"], len(self.index)), (3, 2))
        self.assertEqual([line["outcome"] for line in self.index.lines.values()], ["kill", "kill"])

    def test_the_live_sessions_split_is_left_to_the_window(self):
        # The splitter may still be writing it under its final name
        result = fi.backfill(self.splits, self.index, self._analyzer, live_stamp="260102200000")
        self.assertEqual((result["logs"], result["skipped"]), (1, 0))
        self.assertEqual(self.index.done_names(), {"260101200000-Kyne's-Aegis-vet.log"})
        # Once it is no longer the live session, a build reads it
        again = fi.backfill(self.splits, self.index, self._analyzer)
        self.assertEqual((again["logs"], again["skipped"]), (1, 1))

    def test_the_splitters_temp_file_is_never_read(self):
        self.assertFalse(fi.is_split_name("261101203000-temp.log"))


_UP = "86245/287485,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"  # 30%


def _twin_wipe_log(start_ms):
    """Zilyesset goes down and gets up again, and both players die."""
    dead = _PLAYER.replace("22762/", "0/", 1)
    lines = [line for line in _log(start_ms).splitlines()
             if not line.endswith("END_COMBAT")]
    lines += [f'17000,COMBAT_EVENT,DAMAGE,PHYSICAL,0,1000,0,3,12437,1,{_PLAYER},70,{_UP}',
              f'18000,COMBAT_EVENT,DIED,PHYSICAL,0,0,0,4,12437,70,{_UP},1,{dead}',
              f'18500,COMBAT_EVENT,DIED,PHYSICAL,0,0,0,5,12437,70,{_UP},2,{dead}', '20000,END_COMBAT']
    return ("\n".join(lines) + "\n").replace('1196,"Kyne\'s Aegis"', '1478,"Lucent Citadel"').replace(
        '105634,T,0,0,"Lord Falgravn"', '121469,T,0,0,"Zilyesset"')


class TestTwinKillsReadAgain(unittest.TestCase):
    """A twin wipe the app stored as a kill (issue #382): its log is read
    again by the next build, once."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.splits = root / "splits"
        self.splits.mkdir()
        self.index = fi.FightIndex(root / fi.INDEX_NAME)
        self._split(_log(0), 0, "Kyne's-Aegis-vet")
        self.twins = self._split(_twin_wipe_log(86_400_000), 86_400_000, "Lucent-Citadel-vet")
        self._build()

    def _split(self, text, start_ms, zone):
        path = self.splits / f"{session_stamp(EPOCH + start_ms)}-{zone}.log"
        path.write_text(text, encoding="utf-8")
        return path

    def _build(self):
        """A build by the app started again: the index as its file has it."""
        self.index = fi.FightIndex(self.index.path)
        self.index.load()
        result = fi.backfill(self.splits, self.index, TestBackfill._analyzer)
        return result["logs"], result["skipped"], result["failed"], result["fights"]

    def _twin_line(self):
        return next(line for line in self.index.lines.values() if line["zone_id"] == "1478")

    def _as_stored_before(self, **facts):
        line = {**self._twin_line(), "outcome": "kill", "health_left": 0.0, "app": "0.57.0"}
        del line["twins"], line["encounter_id"]
        self.index.add({**line, **facts})

    def test_the_line_holds_what_the_twins_were_last_seen_at(self):
        line = self._twin_line()
        self.assertEqual((line["outcome"], line["twins"]), ("wipe", {"Zilyesset": 30.0}))
        other = next(line for line in self.index.lines.values() if line["zone_id"] == "1196")
        self.assertNotIn("twins", other)

    def test_only_its_log_is_read_again_and_once(self):
        self.assertEqual(self._build(), (0, 0, 0, 0))
        for facts in ({}, {"encounter_id": "lucent-citadel-twins"}, {"players": 0}):
            with self.subTest(facts=facts):
                self._as_stored_before(**facts)
                self.assertEqual(self._build(), (1, 0, 0, 1))
                self.assertEqual(self._twin_line()["outcome"], "wipe")
                self.assertEqual(self._build(), (0, 0, 0, 0))
        self._as_stored_before(outcome="wipe")
        self.assertEqual(self._build(), (0, 0, 0, 0))

    def test_a_kill_read_with_the_fix_is_not_read_again(self):
        text = self.twins.read_text(encoding="utf-8").splitlines()
        self.twins.write_text("\n".join([*text[:8], text[-1]]) + "\n", encoding="utf-8")
        self._as_stored_before()
        self.assertEqual(self._build(), (1, 0, 0, 1))
        line = self._twin_line()
        self.assertEqual((line["outcome"], line["twins"]), ("kill", {"Zilyesset": 0.0}))
        self.assertNotIn("sought_in", line)
        self.assertEqual(self._build(), (0, 0, 0, 0))

    def test_a_copy_of_the_log_is_still_passed_over(self):
        copy = self.twins.with_name(self.twins.name.replace(".log", "-1.log"))
        copy.write_bytes(self.twins.read_bytes())
        self.assertEqual(self._build(), (0, 1, 0, 0))
        self._as_stored_before()
        self.assertEqual(self._build(), (1, 1, 0, 1))

    def test_a_kill_with_few_deaths_is_read_again_too(self):
        """Neither twin last seen down, or the writer dead: no line says."""
        self._as_stored_before(deaths=1, players=12)
        self.assertEqual(self._build(), (1, 0, 0, 1))
        self.assertEqual(self._twin_line()["outcome"], "wipe")

    def test_a_kill_whose_log_is_gone_is_looked_for_once_until_it_is_back(self):
        """The log before it is read in its place; the kill is kept as it
        was."""
        self._as_stored_before()
        away = self.twins.rename(self.twins.with_name("away"))
        self.assertEqual(self._build(), (1, 0, 0, 0))
        self.assertEqual(self._twin_line()["outcome"], "kill")
        self.assertEqual(self._build(), (0, 0, 0, 0))
        away.rename(self.twins)
        self.assertEqual(self._build(), (1, 0, 0, 1))
        self.assertEqual(self._twin_line()["outcome"], "wipe")
        self.assertEqual(self._build(), (0, 0, 0, 0))

    def test_a_kill_older_than_every_log_reads_none(self):
        month_before = EPOCH / 1000 - 30 * 86_400
        self._as_stored_before(key=fi.line_key(month_before), start_s=month_before)
        self.assertEqual(self._build(), (0, 0, 0, 0))

    def _cut_short_split(self):
        short = self.twins.with_name(self.twins.name.replace("vet", "vet-1"))
        lines = self.twins.read_text(encoding="utf-8").splitlines()
        short.write_text("\n".join([*lines[:7], "12000,END_COMBAT"]) + "\n", encoding="utf-8")

    def test_a_session_with_a_split_that_fails_is_read_again(self):
        """Whichever of the two fails, the full log is read last (#85)."""
        self._cut_short_split()
        for fails, outcome in ((1, "wipe"), (2, "left")):
            with self.subTest(fails=fails):
                self._as_stored_before()
                made = [TestBackfill._analyzer(), TestBackfill._analyzer()]
                made[fails - 1] = RuntimeError("an engine error on one odd log")
                result = fi.backfill(self.splits, self.index, mock.Mock(side_effect=made))
                self.assertEqual((result["logs"], result["failed"]), (1, 1))
                self.assertEqual(self._twin_line()["outcome"], outcome)
                self._build()
                self.assertEqual(self._twin_line()["outcome"], "wipe")
                self.assertEqual(self._build(), (0, 0, 0, 0))

    def test_a_line_the_window_corrects_meanwhile_is_kept(self):
        """The window reads the live session as the build looks for logs."""
        corrected = self._twin_line()
        self._as_stored_before()
        real = fi._copy_hash

        def window_writes(*log):
            self.index.add(corrected)
            return real(*log)

        with mock.patch.object(fi, "_copy_hash", window_writes):
            fi._read_doubtful_again(self.index, fi.split_logs(self.splits))
        self.assertEqual(self._twin_line(), corrected)

    def test_a_build_stopped_between_a_sessions_splits_reads_them_again(self):
        """The old splitter's cut-short split of the session comes first
        (issue #85): it holds the fight up to an END_COMBAT the full log
        carries on from."""
        import review_load
        self._cut_short_split()
        self._as_stored_before()
        cancel = threading.Event()
        made = []

        def stops_at_the_second():
            made.append(1)
            if len(made) == 2:
                cancel.set()
                raise review_load.ReviewCancelled()
            return TestBackfill._analyzer()

        with self.assertRaises(review_load.ReviewCancelled):
            fi.backfill(self.splits, self.index, stops_at_the_second, cancel=cancel)
        self.assertEqual(self._twin_line()["outcome"], "left")
        self._build()
        self.assertEqual(self._twin_line()["outcome"], "wipe")

    def test_the_live_sessions_split_is_not_taken_as_read(self):
        self._as_stored_before()
        result = fi.backfill(self.splits, self.index, TestBackfill._analyzer,
                             live_stamp=self.twins.name[:12])
        self.assertEqual(result["logs"], 0)
        self.assertEqual(self._build(), (1, 0, 0, 1))

    def test_a_log_that_fails_is_tried_again(self):
        self._as_stored_before()

        def broken():
            raise RuntimeError("an engine error on one odd log")

        result = fi.backfill(self.splits, self.index, broken)
        self.assertEqual((result["failed"], self._twin_line()["outcome"]), (1, "kill"))
        self.assertEqual(self._build(), (1, 0, 0, 1))
        self.assertEqual(self._twin_line()["outcome"], "wipe")


class TestLinesCompared(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.index = fi.FightIndex(Path(self.tmp.name) / fi.INDEX_NAME)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_new_app_version_alone_writes_nothing(self):
        line = fi.fight_line(_entry(100.0), "0.29.0")
        self.assertTrue(self.index.add(line))
        self.assertFalse(self.index.add(fi.fight_line(_entry(100.0), "0.30.0")))

    def test_a_kill_that_carried_on_a_cut_pull_is_not_compared(self):
        tail = _entry(100.0, boss_dps=2_000_000)
        tail.pull["continues"] = True  # only the pull's last part, a short burst
        self.index.add(fi.fight_line(tail))
        self.index.add(fi.fight_line(_entry(200.0, boss_dps=450_000)))
        found = fi.comparison(self.index, _entry(300.0))
        self.assertEqual(found["all"], [450_000.0])


def _shaper_log(start_ms, last_dies=False, zone='1548,"Ossein Cage"', boss="Shaper of Flesh"):
    """One Shaper of Flesh dies; the second, at 30%, kills both players, or
    dies too. *zone*, *boss*: another boss in two units."""
    dead = _PLAYER.replace("22762/", "0/", 1)
    lines = [line for line in _log(start_ms).splitlines() if not line.endswith("END_COMBAT")]
    lines.insert(5, '2500,UNIT_ADDED,71,MONSTER,F,0,125661,T,0,0,"Lord Falgravn","",0,50,160,0,HOSTILE,F')
    lines.append(f'17000,COMBAT_EVENT,DAMAGE,PHYSICAL,0,500,0,3,12437,1,{_PLAYER},71,{_UP}')
    if last_dies:
        lines.append(f'18000,COMBAT_EVENT,DIED_XP,PHYSICAL,0,32,0,4,217348,1,{_PLAYER},71,'
                     '0/287485,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3')
    else:
        lines += [f'18000,COMBAT_EVENT,DIED,PHYSICAL,0,0,0,4,12437,71,{_UP},1,{dead}',
                  f'18500,COMBAT_EVENT,DIED,PHYSICAL,0,0,0,5,12437,71,{_UP},2,{dead}']
    lines.append('20000,END_COMBAT')
    return ("\n".join(lines) + "\n").replace('1196,"Kyne\'s Aegis"', zone).replace(
        '"Lord Falgravn"', f'"{boss}"')


class TestUnitPullsReadAgain(unittest.TestCase):
    """A wipe at a boss in several units that the app stored as a kill, the
    unit that took the most damage having died: once a line shows the boss
    so, the logs of its older lines are read again, once: by the build
    that read that line's log, or by the next one after the window did.
    The boss here is none of the list's (SEVERAL_UNITS)."""

    DAY = 86_400_000
    ZONE_ID, ZONE, BOSS, NAME = "1121", '1121,"Sunspire"', "Nahviintaas", "Sunspire-vet"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.splits = root / "splits"
        self.splits.mkdir()
        self.index = fi.FightIndex(root / fi.INDEX_NAME)
        self._split(_log(0), 0, "Kyne's-Aegis-vet")
        self.older = self._units_split(1)
        self._build()

    _split = TestTwinKillsReadAgain._split
    _build = TestTwinKillsReadAgain._build

    def _units_split(self, day, last_dies=False):
        """A split of that day with a pull of the boss in two units."""
        return self._split(_shaper_log(day * self.DAY, last_dies, self.ZONE, self.BOSS),
                           day * self.DAY, self.NAME)

    def _line(self, day=1, zone=None):
        zone = zone or self.ZONE_ID
        return next(line for line in self.index.lines.values() if line["zone_id"] == zone
                    and line["start_s"] > (EPOCH + day * self.DAY) / 1000
                    and line["start_s"] < (EPOCH + (day + 1) * self.DAY) / 1000)

    def _as_stored_before(self, day=1, zone=None, **facts):
        """The line as format 1 wrote it: a kill, by the unit that died."""
        line = {**self._line(day, zone), "outcome": "kill", "health_left": 0.0, "v": 1,
                "app": "0.60.0", **facts}
        line.pop("units", None)
        self.index.add(line)

    def test_the_line_says_how_many_units_the_boss_was(self):
        line = self._line()
        self.assertEqual((line["outcome"], line["units"], line["health_left"], line["v"]),
                         ("wipe", 2, 15.0, 2))
        self.assertNotIn("units", self._line(0, "1196"))

    def test_the_build_that_learns_the_boss_reads_its_older_log_again(self):
        self._as_stored_before()
        # No line shows the boss so yet: the index cannot tell
        self.assertEqual(self._build(), (0, 0, 0, 0))
        self.assertEqual(self._line()["outcome"], "kill")
        self._units_split(2, last_dies=True)
        # The new log shows them in two units, and the same build goes on
        # to the older log, its progress saying so
        steps = []
        self.index = fi.FightIndex(self.index.path)
        self.index.load()
        result = fi.backfill(self.splits, self.index, TestBackfill._analyzer,
                             progress=lambda label, _done, _total: steps.append(label.rpartition(",")[0]))
        self.assertEqual((result["logs"], result["fights"]), (2, 2))
        self.assertEqual(list(dict.fromkeys(steps)),
                         ["Fight history: log 1 of 1", "Fight history: reading again, log 1 of 1"])
        self.assertEqual((self._line(2)["outcome"], self._line(2)["units"]), ("kill", 2))
        self.assertEqual((self._line()["outcome"], self._line()["v"]), ("wipe", 2))
        self.assertEqual(self._build(), (0, 0, 0, 0))

    def test_a_log_that_will_not_read_is_tried_once_in_a_build(self):
        self._as_stored_before()
        self._units_split(2, last_dies=True)
        self._split(_log(3 * self.DAY), 3 * self.DAY, "Kyne's-Aegis-vet")
        calls = []

        def make():
            calls.append(1)
            if len(calls) == 1:  # the newest, read first
                raise RuntimeError("an engine error on one odd log")
            return TestBackfill._analyzer()

        self.index = fi.FightIndex(self.index.path)
        self.index.load()
        result = fi.backfill(self.splits, self.index, make)
        # The boss's new log, then its older one: the log that failed
        # is left to the next build, not tried again by the second pass
        self.assertEqual((result["failed"], result["logs"], result["fights"], len(calls)),
                         (1, 2, 2, 3))
        self.assertEqual(self._line()["outcome"], "wipe")
        self.assertEqual(self._build(), (1, 0, 0, 1))

    def test_a_kill_read_as_none_is_read_again_too(self):
        self.older.write_text(_shaper_log(self.DAY, True, self.ZONE, self.BOSS), encoding="utf-8")
        self._units_split(2)
        self._build()
        self._as_stored_before(outcome="left", health_left=30.0)
        self.assertEqual(self._build(), (1, 0, 0, 1))
        self.assertEqual(self._line()["outcome"], "kill")
        self.assertEqual(self._build(), (0, 0, 0, 0))

    def test_the_older_lines_of_other_bosses_are_left(self):
        self._units_split(2)
        self._build()
        self._as_stored_before(0, "1196")
        self.assertEqual(self._build(), (0, 0, 0, 0))
        self.assertEqual(self.index.doubtful_unit_pulls(), [])

    def test_a_line_whose_log_is_gone_is_looked_for_once(self):
        self._units_split(2)
        self._build()
        self._as_stored_before()
        self.older.unlink()
        # The log before it is read in its place, and the line kept
        self.assertEqual(self._build(), (1, 0, 0, 0))
        self.assertEqual(self._line()["outcome"], "kill")
        self.assertEqual(self._build(), (0, 0, 0, 0))


class TestListedBossReadAgain(unittest.TestCase):
    """A boss of the list (SEVERAL_UNITS) needs no line to show it in
    several units: the Shapers of Flesh, whose stored kills were wipes in
    the maintainer's logs."""

    DAY = TestUnitPullsReadAgain.DAY
    ZONE_ID, ZONE, BOSS, NAME = "1548", '1548,"Ossein Cage"', "Shaper of Flesh", "Ossein-Cage-vet"
    setUp = TestUnitPullsReadAgain.setUp
    _split = TestTwinKillsReadAgain._split
    _build = TestTwinKillsReadAgain._build
    _units_split = TestUnitPullsReadAgain._units_split
    _line = TestUnitPullsReadAgain._line
    _as_stored_before = TestUnitPullsReadAgain._as_stored_before

    def test_its_older_line_is_read_again_by_the_first_build(self):
        self._as_stored_before()
        self.assertEqual(self._build(), (1, 0, 0, 1))
        self.assertEqual((self._line()["outcome"], self._line()["v"]), ("wipe", 2))
        self.assertEqual(self._build(), (0, 0, 0, 0))

    def test_the_list_names_a_boss_in_its_zone(self):
        """A boss of that name in another zone is none of the list's."""
        self._split(_shaper_log(3 * self.DAY, zone='1196,"Kyne\'s Aegis"'), 3 * self.DAY,
                    "Kyne's-Aegis-vet")
        self._build()
        self._as_stored_before(3, "1196")
        self.assertEqual(self.index.doubtful_unit_pulls(), [])
        self.assertEqual(self._build(), (0, 0, 0, 0))


if __name__ == "__main__":
    unittest.main()
