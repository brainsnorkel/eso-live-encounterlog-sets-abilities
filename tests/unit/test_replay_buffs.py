"""replay_buffs (#678): which buffs a replayed fight offers, who has one at a
moment and from whom, who the givers are and how many have it over time."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

import replay_buffs
from ability_icons import icons_dir
from effect_rules import Interval
from replay_buffs import Buff, Held, choices, counts, givers, holders, known


def row(name, intervals, scope="group", shown=True, **more):
    return {"name": name, "scope": scope, "kind": "uptime", "shown": shown,
            "intervals": [Interval(*iv) for iv in intervals], **more}


def buff(held, name="Major Resolve"):
    return Buff(name, "", tuple(Held(*one) for one in held), False)


class TestTable(unittest.TestCase):

    def test_every_icon_named_is_bundled(self):
        for name, (_ids, icon) in replay_buffs.BUFFS.items():
            if icon:
                self.assertTrue((icons_dir() / f"{icon}.png").is_file(), name)

    def test_no_id_stands_for_two_buffs(self):
        seen = {}
        for name, (ids, _icon) in replay_buffs.BUFFS.items():
            for ability_id in ids:
                self.assertNotIn(ability_id, seen, name)
                seen[ability_id] = name

    def test_the_buffs_read_back_are_those_of_the_table_less_the_ones_a_read_mostly_misses(self):
        read = [name for name, _ids, _icon in replay_buffs.READ]
        self.assertEqual(read, [name for name in replay_buffs.BUFFS if name not in replay_buffs.NOT_READ])
        self.assertLessEqual(replay_buffs.NOT_READ, set(replay_buffs.BUFFS))
        self.assertIn("Major Resolve", read)
        self.assertNotIn("Minor Protection", read)
        self.assertEqual({name: ids for name, ids, _icon in replay_buffs.READ}["Minor Endurance"],
                         (61704, 227123, 217662))

    def test_known_finds_a_buff_whatever_the_case(self):
        self.assertEqual(known("major slayer"), ("Major Slayer", "ability_buff_major_slayer"))
        self.assertIsNone(known("My own rule"))


class TestChoices(unittest.TestCase):

    def test_a_group_row_is_offered_with_its_bars(self):
        tracked = [row("Major Slayer", [(1000, 5000, None, "@a", "@b")])]
        self.assertEqual(choices(tracked), [
            Buff("Major Slayer", "ability_buff_major_slayer", (Held("@a", "@b", 1000, 5000),), True)])

    def test_rows_on_the_boss_the_player_alone_and_with_no_bar_are_left_out(self):
        tracked = [row("Taunt", [(0, 9, None, "Boss", "@a")], scope="boss"),
                   row("Crux", [(0, 9, 2, "@a", "@a")], scope="self"),
                   row("Major Force", []),
                   row("Major Courage", [(0, 9, None, "@a", "@b")], shown=False)]
        self.assertEqual(choices(tracked), [])

    def test_a_boss_rule_measured_on_the_pack_is_no_group_row(self):
        tracked = [row("Alkosh", [(0, 9, None, "Mob", "@a")], scope="boss", units="mobs")]
        self.assertEqual(choices(tracked), [])

    def test_a_row_of_a_name_the_table_lacks_has_no_icon(self):
        tracked = [row("My rule", [(0, 9, None, "@a", "@b")])]
        self.assertEqual(choices(tracked)[0].icon, "")

    def test_a_row_whose_giver_the_engine_could_not_name_has_none(self):
        tracked = [row("Major Slayer", [(0, 9, None, "@a", "unknown")])]
        self.assertEqual(choices(tracked)[0].held, (Held("@a", "", 0, 9),))

    def test_a_buff_read_back_comes_after_the_rows(self):
        tracked = [row("Major Slayer", [(0, 9, None, "@a", "@b")])]
        read = (buff([("@a", "@b", 0, 9)]),)
        self.assertEqual([b.name for b in choices(tracked, read)], ["Major Slayer", "Major Resolve"])

    def test_a_buff_read_back_that_a_row_has_is_the_rows(self):
        tracked = [row("major resolve", [(0, 9, None, "@a", "@b")])]
        read = (buff([("@a", "@b", 0, 5)]),)
        offered = choices(tracked, read)
        self.assertEqual(len(offered), 1)
        self.assertTrue(offered[0].row)

    def test_a_row_of_a_buff_with_a_wearers_own_id_takes_the_copies_it_lacks_from_the_read(self):
        """The default rule for Powerful Assault has the id others get, not
        the wearer's own."""
        tracked = [row("Powerful Assault", [(1000, 9000, None, "@a", "@w"), (1000, 9000, None, "@b", "@w")])]
        read = (Buff("Powerful Assault", "ability_healer_019",
                     (Held("@a", "@w", 1000, 8000), Held("@w", "@w", 1000, 9000)), False),)
        (offered,) = choices(tracked, read)
        self.assertTrue(offered.row)
        self.assertEqual(offered.held, (Held("@a", "@w", 1000, 9000), Held("@b", "@w", 1000, 9000),
                                        Held("@w", "@w", 1000, 9000)))

    def test_a_row_named_in_another_case_takes_them_too(self):
        """A rule of the player's own may be written 'powerful assault'."""
        tracked = [row("powerful assault", [(1000, 9000, None, "@a", "@w")])]
        read = (Buff("Powerful Assault", "ability_healer_019", (Held("@w", "@w", 1000, 9000),), False),)
        (offered,) = choices(tracked, read)
        self.assertEqual(offered.held, (Held("@a", "@w", 1000, 9000), Held("@w", "@w", 1000, 9000)))

    def test_a_row_of_a_buff_of_one_id_takes_nothing_from_the_read(self):
        tracked = [row("Major Resolve", [(0, 9, None, "@a", "@b")])]
        read = (buff([("@a", "@b", 0, 5), ("@c", "@c", 0, 9)]),)
        self.assertEqual(choices(tracked, read)[0].held, (Held("@a", "@b", 0, 9),))

    def test_a_buff_read_back_that_nobody_gave_another_is_left_out(self):
        read = (buff([("@a", "@a", 0, 9), ("@b", "", 0, 9)]),)
        self.assertEqual(choices([], read), [])

    def test_the_first_of_two_rows_of_one_name_has_it(self):
        tracked = [row("Major Slayer", [(0, 9, None, "@a", "@b")]),
                   row("Major Slayer", [(0, 3, None, "@c", "@b")])]
        self.assertEqual([b.held[0].target for b in choices(tracked)], ["@a"])


class TestHolders(unittest.TestCase):

    def test_who_has_it_at_a_moment_and_from_whom(self):
        b = buff([("@a", "@w", 0, 5000), ("@b", "@b", 1000, 9000), ("@c", "@w", 6000, 8000)])
        self.assertEqual(holders(b, 2000), {"@a": (Held("@a", "@w", 0, 5000),),
                                            "@b": (Held("@b", "@b", 1000, 9000),)})

    def test_a_copy_is_held_from_its_start_to_just_before_its_end(self):
        b = buff([("@a", "@w", 1000, 5000)])
        self.assertEqual(list(holders(b, 1000)), ["@a"])
        self.assertEqual(holders(b, 5000), {})
        self.assertEqual(holders(b, 999), {})

    def test_of_two_copies_the_one_that_lasts_longest_is_first(self):
        b = buff([("@a", "@w", 0, 5000), ("@a", "@a", 1000, 9000)])
        self.assertEqual([h.source for h in holders(b, 2000)["@a"]], ["@a", "@w"])

    def test_of_two_copies_that_end_together_another_players_is_first(self):
        b = buff([("@a", "@a", 0, 5000), ("@a", "@w", 1000, 5000)])
        self.assertEqual([h.source for h in holders(b, 2000)["@a"]], ["@w", "@a"])


class TestGivers(unittest.TestCase):

    def test_those_who_gave_it_to_another_in_order_of_their_first(self):
        b = buff([("@a", "@a", 0, 9), ("@b", "@w", 5, 9), ("@c", "@v", 2, 9), ("@d", "@w", 1, 9)])
        self.assertEqual(givers(b), ["@w", "@v"])

    def test_a_giver_the_log_does_not_name_is_none(self):
        b = buff([("@a", "", 0, 9), ("@b", "@b", 0, 9)])
        self.assertEqual(givers(b), [])


class TestCounts(unittest.TestCase):

    def test_how_many_of_the_players_have_it_over_time(self):
        b = buff([("@a", "@w", 0, 5000), ("@b", "@w", 1000, 3000)])
        self.assertEqual(counts(b, {"@a", "@b", "@c"}), [[0, 1000, 1], [1000, 3000, 2], [3000, 5000, 1]])

    def test_two_copies_on_one_player_count_once(self):
        b = buff([("@a", "@w", 0, 5000), ("@a", "@a", 1000, 3000)])
        self.assertEqual(counts(b, {"@a"}), [[0, 5000, 1]])

    def test_a_holder_who_is_no_player_of_the_fight_is_not_counted(self):
        b = buff([("@a", "@w", 0, 5000), ("Bear", "@w", 0, 5000)])
        self.assertEqual(counts(b, {"@a"}), [[0, 5000, 1]])

    def test_the_time_nobody_has_it_is_left_out(self):
        b = buff([("@a", "@w", 0, 1000), ("@a", "@w", 4000, 5000)])
        self.assertEqual(counts(b, {"@a"}), [[0, 1000, 1], [4000, 5000, 1]])


if __name__ == "__main__":
    unittest.main()
