"""The list of known multi-boss encounters (boss_encounters, issues #354 and
#462): who is on it, by monster id, and who is left off on purpose."""

import unittest

import boss_encounters


class TestTheList(unittest.TestCase):

    def test_hel_ras_yokedas_are_left_off(self):
        """The group splits between them and the log rarely sees both die, so
        5 of 8 kills would read as Left (the module's docstring)."""
        self.assertIsNone(boss_encounters.from_monsters("636", {"54388", "57200"}))
        self.assertFalse(boss_encounters.in_zone("636"))

    def test_the_hunter_killers_have_a_title_of_their_own(self):
        """Their names joined are cut in the fight list as if Negatrix alone."""
        encounter = boss_encounters.from_monsters("975", {"76597", "76664"})
        self.assertEqual(encounter.name, "Hunter-Killers Negatrix and Positrox")
        self.assertIs(boss_encounters.from_names(
            "975", ["Hunter-Killer Negatrix", "Hunter-Killer Positrox"]), encounter)

    def test_other_pairs_are_their_names_joined(self):
        self.assertEqual(boss_encounters.from_monsters("1344", {"107011"}).name,
                         "Lylanar and Turlassil")


if __name__ == "__main__":
    unittest.main()
