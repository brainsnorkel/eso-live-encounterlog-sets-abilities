#!/usr/bin/env python3
"""Tracked effects (issue #10): the rule text anyone can paste, HyperTools
export strings, and the tracker's uptime and stack measurements."""

import unittest

from effect_rules import (
    BOSS_DEBUFFS_COMMENT,
    CATALYST_RULE,
    DEFAULT_RULES,
    DEFAULTS_BEFORE_8,
    EXAMPLE_RULES,
    MAJOR_BERSERK_RULE,
    MAJOR_BREACH_RULE,
    MAJOR_VULNERABILITY_RULE,
    UPTIME_LINE_RULES,
    EffectTracker,
    Rule,
    boss_hit_window,
    clip_spans,
    decode_hypertools,
    extract_effect_fields,
    hit_window,
    hypertools_rules,
    lines_to_add,
    parse_rules,
    upgrade_rules_text,
)

# What the version-6 step appends to a saved text that has neither line
# nor the default boss-debuff comment (issue #243)
ADDED_IN_6 = MAJOR_BREACH_RULE + "\n" + CATALYST_RULE + "\n"


class TestRuleText(unittest.TestCase):

    def test_a_rule_per_line_with_comments_and_defaults(self):
        rules, errors = parse_rules(
            "# comment\n"
            "\n"
            "Off-Balance = 45902 62988, 39077 on boss\n"
            "Crux = 184220 on self stacks\n"
            "Minor Courage = 147417\n")
        self.assertEqual(errors, [])
        self.assertEqual(rules, [
            Rule("Off-Balance", frozenset({"45902", "62988", "39077"}), "boss", "uptime"),
            Rule("Crux", frozenset({"184220"}), "self", "stacks"),
            Rule("Minor Courage", frozenset({"147417"}), "group", "uptime"),
        ])

    def test_scope_words_work_without_on_and_in_any_order(self):
        rules, errors = parse_rules("Z'en = stacks 126597 enemies\n")
        self.assertEqual(errors, [])
        self.assertEqual(rules[0], Rule("Z'en", frozenset({"126597"}), "enemies", "stacks"))

    def test_expected_takes_group_sizes(self):
        """Issue #13: 'expected' and the size words after it, anywhere
        after the '='; alone or with 'all' it is every size."""
        every = frozenset({"solo", "small", "large"})
        rules, errors = parse_rules(
            "Taunt = 38254 on boss each expected small large\n"
            "Crux = 184220 on self stacks expected\n"
            "Crux all = 184220 expected all on self stacks\n"
            "Comma = 1 expected small, large on boss\n")
        self.assertEqual(errors, [])
        self.assertEqual([r.expected for r in rules],
                         [frozenset({"small", "large"}), every, every, frozenset({"small", "large"})])
        self.assertEqual((rules[2].scope, rules[2].kind), ("self", "stacks"))
        rules, errors = parse_rules("Mine = 3 on boss large\n")
        self.assertEqual(rules, [])
        self.assertIn("line 1", errors[0])
        self.assertIn("belongs after 'expected'", errors[0])

    def test_expected_after_a_hypertools_string(self):
        [rule] = hypertools_rules(HT + " expected solo")
        self.assertEqual(rule.expected, frozenset({"solo"}))
        [rule] = parse_rules(HT + " on boss expected\n")[0]
        self.assertEqual((rule.scope, rule.expected), ("boss", frozenset({"solo", "small", "large"})))

    def test_bad_lines_are_reported_by_number_and_skipped(self):
        rules, errors = parse_rules(
            "Good = 1 on boss\n"
            "No equals sign\n"
            "= 2 on boss\n"
            "No ids = on boss\n"
            "Bad scope = 3 on mobs\n"
            "Stray word = 4 banana\n")
        self.assertEqual([r.name for r in rules], ["Good"])
        self.assertEqual([e.split(":")[0] for e in errors],
                         ["line 2", "line 3", "line 4", "line 5", "line 6"])
        self.assertIn("'banana'", errors[4])

    def test_the_bundled_examples_parse(self):
        rules, errors = parse_rules(DEFAULT_RULES)
        self.assertEqual(errors, [])
        # The rows of the timeline from the top (issue #423): the group's
        # buffs, then the taunt and the boss debuffs, each side in the buff
        # paper's order of what they add
        self.assertEqual([r.name for r in rules],
                         ["Major Courage", "Major Slayer", "Lucent Echoes", "Major Force", "Major Berserk",
                          "Powerful Assault", "Pearlescent Ward",
                          "Taunt", "Major Breach", "Major Vulnerability", "Alkosh", "Touch of Z'en",
                          "Major Brittle", "Minor Brittle", "Off-Balance", "Elemental Catalyst", "Morag Tong"])
        self.assertEqual([r.scope for r in rules], ["group"] * 7 + ["boss"] * 10)
        by_name = {r.name: r for r in rules}

        def rule(name, scope, kind="uptime", *expected):
            return Rule(name, by_name[name].ids, scope, kind, frozenset(expected))

        # Five group buffs are expected in a large group, Major Breach
        # (issue #243) and the taunt in any group; Powerful Assault (issue
        # #48) and the rest nowhere. It and Major Slayer say how much of the
        # group had them (issue #652)
        self.assertEqual(rules, [
            rule("Major Courage", "group", "uptime", "large"), rule("Major Slayer", "group", "each", "large"),
            rule("Lucent Echoes", "group", "uptime", "large"), rule("Major Force", "group", "uptime", "large"),
            rule("Major Berserk", "group"), rule("Powerful Assault", "group", "each"),
            rule("Pearlescent Ward", "group", "uptime", "large"),
            rule("Taunt", "boss", "each", "small", "large"), rule("Major Breach", "boss", "uptime", "small", "large"),
            rule("Major Vulnerability", "boss"), rule("Alkosh", "boss"), rule("Touch of Z'en", "boss", "dots"),
            *(rule(name, "boss") for name in ("Major Brittle", "Minor Brittle", "Off-Balance",
                                              "Elemental Catalyst", "Morag Tong"))])
        ids = {name: set(r.ids) for name, r in by_name.items()}
        self.assertEqual(ids["Major Courage"], {"109966"})
        self.assertEqual(ids["Taunt"], {"38254"})
        self.assertEqual(ids["Alkosh"], {"76667"})
        # Elemental Catalyst's three weaknesses, one rule
        self.assertEqual(ids["Elemental Catalyst"], {"142610", "142652", "142653"})
        self.assertIn("45902", ids["Off-Balance"])
        # Issue #423: the game's own id for each, and werewolf form's, which
        # gives Major Berserk for as long as it lasts
        self.assertEqual(ids["Major Berserk"], {"61745", "267420"})
        self.assertEqual(ids["Major Vulnerability"], {"106754"})
        # Crux is a commented-out example (issue #80), and parses once uncommented
        self.assertIn("\n# Crux          = 184220 on self stacks\n", DEFAULT_RULES)
        self.assertEqual(parse_rules(DEFAULT_RULES.replace("# Crux", "Crux"))[0][-1],
                         Rule("Crux", frozenset({"184220"}), "self", "stacks"))
        self.assertTrue(DEFAULT_RULES.startswith("#"))
        # The lines an install from before 0.9.0 is given are the defaults too
        self.assertLessEqual(set(parse_rules(UPTIME_LINE_RULES)[0]), set(rules))

    def test_each_is_a_measurement_of_its_own(self):
        rules, errors = parse_rules("Taunt = 38254 on boss each\n"
                                    "Both = 1 stacks each\n"
                                    "Twice = 1 each each\n")
        self.assertEqual([(r.name, r.kind) for r in rules], [("Taunt", "each"), ("Twice", "each")])
        self.assertEqual(len(errors), 1)
        self.assertIn("two measurements", errors[0])

    def test_lines_to_add_skips_names_the_text_has(self):
        self.assertEqual(lines_to_add(["Crux = 184220 on self stacks", "Mine = 1 on boss"],
                                      "crux = 1 on self\n"),
                         ["Mine = 1 on boss"])

    def _steps_to_7(self, text, version, expected):
        """*text* saved at *version* has *expected* made of it by the steps
        before the one to version 8 (issue #423), which has its own tests."""
        self.assertEqual(upgrade_rules_text(text, version), upgrade_rules_text(expected, 7))

    def test_upgrade_steps_apply_by_the_saved_version(self):
        """Issue #48: a text saved at version 3 only loses Powerful Assault's
        expected words; an older text has every step applied; a current
        text is left alone."""
        text = "Powerful Assault = 61771 on group expected large\nMajor Force = 61747 on group\n"
        self._steps_to_7(text, 3,
                         "Powerful Assault = 61771 on group\nMajor Force = 61747 on group\n" + ADDED_IN_6)
        self._steps_to_7(text, 0,
                         "Powerful Assault = 61771 on group\nMajor Force = 61747 on group expected large\n"
                         + ADDED_IN_6)
        self._steps_to_7(text, 4, text + ADDED_IN_6)
        self._steps_to_7(text, 6, text)

    def test_upgrade_to_5_comments_out_the_default_crux_line(self):
        """Issue #80: the shipped Crux line, in any spacing, is commented
        out; a Crux line of the user's own and a current text are kept."""
        text = ("Crux          = 184220 on self stacks\n"
                "Crux = 184220 on self stacks expected all\n"
                "Crux = 184220 on group stacks\n"
                "My Crux = 184220 on self stacks\n"
                "# Crux = 184220 on self stacks\n")
        self._steps_to_7(text, 4,
                         "# Crux          = 184220 on self stacks\n" + text.split("\n", 1)[1] + ADDED_IN_6)
        self.assertEqual(upgrade_rules_text(text, 0), upgrade_rules_text(text, 4))
        self._steps_to_7(text, 6, text)

    def test_the_breach_ids_are_pen_crits(self):
        """Issue #243: the default Major Breach rule and the Minor Breach
        example match every id pen_crit counts under those names, the
        Trial dummy's own included, so the strip and the Armour row agree."""
        import pen_crit
        ids = {name: set(debuff_ids) for name, debuff_ids, _pen, _crit in pen_crit.DEBUFFS}
        major = parse_rules(MAJOR_BREACH_RULE)[0][0]
        self.assertEqual(set(major.ids), ids["Major Breach"])
        examples = {line.split("=")[0].strip(): line for _title, _note, line in EXAMPLE_RULES}
        self.assertEqual(set(parse_rules(examples["Minor Breach"])[0][0].ids), ids["Minor Breach"])
        self.assertEqual(parse_rules(examples["Major Breach"])[0][0], major)
        # The examples start with the defaults, Crux commented out there
        defaults = [rule.name for rule in parse_rules(DEFAULT_RULES.replace("# Crux", "Crux"))[0]]
        self.assertEqual(sorted(defaults), sorted(list(examples)[:len(defaults)]))

    def test_major_brittle_follows_the_games_own_id(self):
        """Issue #421: the default Major Brittle rule and its example follow
        the id the game writes whoever gives the debuff, one of those
        pen_crit counts under the name, and no source's own beside it."""
        import pen_crit
        ids = {name: set(debuff_ids) for name, debuff_ids, _pen, _crit in pen_crit.DEBUFFS}
        default = {rule.name: rule for rule in parse_rules(DEFAULT_RULES)[0]}["Major Brittle"]
        self.assertEqual(default, Rule("Major Brittle", frozenset({"145977"}), "boss", "uptime"))
        self.assertLessEqual(set(default.ids), ids["Major Brittle"])
        examples = {line.split("=")[0].strip(): line for _title, _note, line in EXAMPLE_RULES}
        self.assertEqual(parse_rules(examples["Major Brittle"])[0][0], default)

    def test_upgrade_to_7_gives_major_brittle_the_games_own_id(self):
        """Issue #421: a saved Major Brittle line that still follows the one
        id the default had follows the debuff's own instead, and keeps its
        spacing and the user's own words. So does one that is commented
        out, which would otherwise come back with the old id. A line with
        other ids or another name, a note and a current text are left
        alone."""
        text = ("Minor Brittle = 145975 on boss\n"
                "Major Brittle = 263825 on boss\n"
                "  major brittle=263825 boss expected large\n"
                "Major Brittle = 263825 167681 on boss\n"
                "Major Brittle = 145977 on boss\n"
                "MBrittle = 263825 on boss\n"
                "# Major Brittle = 263825 on boss\n"
                "# Major Brittle was 263825 on boss\n")
        upgraded = ("Minor Brittle = 145975 on boss\n"
                    "Major Brittle = 145977 on boss\n"
                    "  major brittle=145977 boss expected large\n"
                    "Major Brittle = 263825 167681 on boss\n"
                    "Major Brittle = 145977 on boss\n"
                    "MBrittle = 263825 on boss\n"
                    "# Major Brittle = 145977 on boss\n"
                    "# Major Brittle was 263825 on boss\n")
        self._steps_to_7(text, 6, upgraded)
        self._steps_to_7(upgraded, 6, upgraded)
        self.assertEqual(upgrade_rules_text(text, 8), text)
        # An older text has this step with the others, and what it ends up
        # with is the default line
        self._steps_to_7(text, 5, upgraded + ADDED_IN_6)
        self.assertIn("\nMajor Brittle = 145977 on boss\n", DEFAULT_RULES)

    def test_upgrade_to_6_adds_major_breach_and_catalyst_by_name(self):
        """Issue #243: a saved text is given the defaults added since it
        was written, after the default boss-debuff comment when it has it,
        at its end otherwise; a line of that name stays the user's, a
        commented-out one too; a text with no rule gets nothing."""
        old_default = (BOSS_DEBUFFS_COMMENT + "\n"
                       "Off-Balance   = 45902 on boss\n"
                       "Alkosh        = 76667 on boss\n")
        self._steps_to_7(old_default, 5,
                         BOSS_DEBUFFS_COMMENT + "\n" + MAJOR_BREACH_RULE + "\n" + CATALYST_RULE + "\n"
                         "Off-Balance   = 45902 on boss\n"
                         "Alkosh        = 76667 on boss\n")
        self._steps_to_7("Mine = 1 on boss", 5,
                         "Mine = 1 on boss\n" + MAJOR_BREACH_RULE + "\n" + CATALYST_RULE)
        own = ("major breach = 61743 on boss\n"
               "# Elemental Catalyst = 142610 on boss\n")
        self._steps_to_7(own, 5, own)
        # A line of the name that does not parse is the user's too, and is
        # not given a second one beside it
        mistyped = ("Mine = 1 on boss\n"
                    "Major Breach = 61743 on mobs\n"
                    "#Elemental Catalyst =\n")
        self._steps_to_7(mistyped, 5, mistyped)
        self.assertEqual(upgrade_rules_text("# nothing tracked\n", 5), "# nothing tracked\n")
        self.assertEqual(upgrade_rules_text("", 5), "")
        # Safe to repeat, and a current text is left alone
        once = upgrade_rules_text(old_default, 5)
        self._steps_to_7(once, 5, once)
        self._steps_to_7(old_default, 6, old_default)
        # The default text has both, so nothing is added to it
        self.assertEqual(upgrade_rules_text(DEFAULT_RULES, 5), DEFAULT_RULES)

    # The rules a fresh install was given from 0.61.0 to 0.64.0
    SAVED_7 = ("# scope: self | group | pets | boss | enemies. Share these lines as text.\n"
               "# The group buffs and the taunt; delete what you do not want (Examples has them)\n"
               + "\n".join(DEFAULTS_BEFORE_8[:7]) + "\n" + BOSS_DEBUFFS_COMMENT + "\n"
               + "\n".join(DEFAULTS_BEFORE_8[7:-1]) + "\n" + CATALYST_RULE + "\n" + DEFAULTS_BEFORE_8[-1] + "\n"
               "# Your own Crux, for an Arcanist: take the # off to track it\n"
               "# Crux          = 184220 on self stacks\n")

    def test_upgrade_to_8_gives_rules_nobody_edited_the_new_defaults(self):
        """Issue #423: a row's place is its line's, so the default rules an
        older version saved would keep their old order for good. A text that
        is still that, and as another version's step left it, is replaced."""
        self.assertEqual([rule.name for rule in parse_rules(self.SAVED_7)[0]],
                         ["Major Courage", "Major Force", "Major Slayer", "Powerful Assault", "Lucent Echoes",
                          "Pearlescent Ward", "Taunt", "Major Breach", "Off-Balance", "Touch of Z'en", "Morag Tong",
                          "Minor Brittle", "Major Brittle", "Elemental Catalyst", "Alkosh"])
        self.assertEqual(upgrade_rules_text(self.SAVED_7, 7), DEFAULT_RULES)
        # As 0.9.0 wrote it, and the steps since: Catalyst beside Major
        # Breach, a header line of then, and Crux switched off in its place
        lines = [line for line in self.SAVED_7.splitlines() if "Crux" not in line and line != CATALYST_RULE]
        lines[0] = "# The uptime line's own items; delete what you do not want (Examples has them)"
        lines.insert(lines.index(MAJOR_BREACH_RULE) + 1, CATALYST_RULE)
        lines.insert(-3, "# Crux          = 184220 on self stacks")
        self.assertEqual(upgrade_rules_text("\n".join(lines) + "\n", 7), DEFAULT_RULES)
        self.assertEqual(upgrade_rules_text(self.SAVED_7.replace("145977", "263825"), 6), DEFAULT_RULES)

    def test_upgrade_to_8_leaves_an_edited_texts_order_alone(self):
        """A line added, taken out, moved, changed, switched off or noted is
        the user's text: it keeps its order and gains the two rows that were
        built in, Major Berserk after the last group rule and Major
        Vulnerability after Major Breach."""
        first, second = DEFAULTS_BEFORE_8[:2]
        tong = "Morag Tong    = 34384 on boss\n"
        for what, text in {
                "added": self.SAVED_7 + "Mine = 1 on boss\n",
                "taken out": self.SAVED_7.replace(tong, ""),
                "moved": self.SAVED_7.replace(f"{first}\n{second}", f"{second}\n{first}"),
                "changed": self.SAVED_7.replace("Taunt            = 38254 on boss each", "Taunt = 38254 on boss"),
                "switched off": self.SAVED_7.replace(tong, "# " + tong),
                "noted": "# do not touch\n" + self.SAVED_7,
                "Catalyst gone": self.SAVED_7.replace(CATALYST_RULE + "\n", "")}.items():
            with self.subTest(what):
                self.assertNotEqual(text, self.SAVED_7)
                expected = text.splitlines()
                expected.insert(expected.index(MAJOR_BREACH_RULE) + 1, MAJOR_VULNERABILITY_RULE)
                expected.insert(expected.index("Pearlescent Ward = 172621 on group expected large") + 1,
                                MAJOR_BERSERK_RULE)
                once = upgrade_rules_text(text, 7)
                self.assertEqual(once, upgrade_rules_text("\n".join(expected) + "\n", 8))
                self.assertEqual(upgrade_rules_text(once, 7), once)  # safe to repeat
                self.assertEqual(upgrade_rules_text(text, 9), text)

    def test_upgrade_to_9_leaves_a_measure_named_in_the_defaults_of_7(self):
        """Version 8 puts today's defaults in the place of a text that says
        what the old ones did. One that names a measure on a line of
        SHARE_OF_GROUP says the same and is its owner's all the same: the
        word stays, and version 9 leaves it."""
        [line] = [line for line in self.SAVED_7.splitlines() if line.startswith("Powerful Assault")]
        text = upgrade_rules_text(self.SAVED_7.replace(line, line + " uptime"), 7)
        kinds = {rule.name: rule.kind for rule in parse_rules(text)[0]}
        self.assertEqual((kinds["Powerful Assault"], kinds["Major Slayer"]), ("uptime", "each"))
        self.assertIn(line + " uptime", text)
        self.assertIn("Major Berserk", kinds)

    def test_upgrade_to_9_measures_the_two_by_the_share_of_the_group(self):
        """Issue #652: Powerful Assault and Major Slayer say how much of the
        group had them. A saved line on the default's id with no measure of
        its own gets ``each``; its place, spacing and ``expected`` stay, and
        so do a line with another id, scope or measure, or another name."""
        text = ("Major Slayer     = 93109 on group expected large\n"
                "Powerful Assault = 61771 on group\n"
                "Major Courage    = 109966 on group expected large\n")
        new = ("Major Slayer     = 93109 on group each expected large\n"
               "Powerful Assault = 61771 on group each\n"
               "Major Courage    = 109966 on group expected large\n")
        self.assertEqual(upgrade_rules_text(text, 8), new)
        self.assertEqual(upgrade_rules_text(new, 8), new)  # safe to repeat
        self.assertEqual(upgrade_rules_text(text, 9), text)  # taken off again since: theirs
        for old, new in {"powerful assault=61771": "powerful assault=61771 each",
                         "Powerful Assault = 61771 group": "Powerful Assault = 61771 group each",
                         "Major Slayer = 93109 expected all": "Major Slayer = 93109 expected all each",
                         "Major Slayer = 93109 ON GROUP expected small": "Major Slayer = 93109 ON GROUP each expected small",
                         "# Powerful Assault = 61771 on group": "# Powerful Assault = 61771 on group each"}.items():
            with self.subTest(old):
                self.assertEqual(upgrade_rules_text(old, 8), new)
                self.assertEqual(parse_rules(new.lstrip("# "))[1], [])
                self.assertEqual(parse_rules(new.lstrip("# "))[0][0].kind, "each")
        for own in ("Powerful Assault = 61771 on self", "Powerful Assault = 61771 61763 on group",
                    "Powerful Assault = 61771 on group uptime", "Powerful Assault = 61771 on group stacks",
                    "PA = 61771 on group", "Major Slayer = 135923 on group", "Powerful Assault = 61771 on mobs"):
            with self.subTest(own):
                self.assertEqual(upgrade_rules_text(own, 8), own)

    def test_upgrade_to_9_gives_rules_nobody_edited_the_new_defaults(self):
        """The defaults of 0.65.0 to 0.87.0 become today's, line for line."""
        saved = (DEFAULT_RULES.replace("93109 on group each expected", "93109 on group expected")
                 .replace("61771 on group each\n", "61771 on group\n"))
        self.assertNotEqual(saved, DEFAULT_RULES)
        self.assertEqual(upgrade_rules_text(saved, 8), DEFAULT_RULES)

    def test_upgrade_to_8_adds_the_two_by_name(self):
        """Without the lines they follow, at the end; one of the name, live,
        switched off or mistyped, stays the user's."""
        self.assertEqual(upgrade_rules_text("Mine = 1 on boss", 7),
                         f"Mine = 1 on boss\n{MAJOR_BERSERK_RULE}\n{MAJOR_VULNERABILITY_RULE}")
        self.assertEqual(upgrade_rules_text("major berserk = 61745 on self\n# Major Vulnerability = 106754 on mobs\n", 7),
                         "major berserk = 61745 on self\n# Major Vulnerability = 106754 on mobs\n")
        self.assertEqual(upgrade_rules_text("Major Vulnerability = 1 on mobs\nMine = 1\nOther = 2 on boss\n", 7),
                         f"Major Vulnerability = 1 on mobs\nMine = 1\n{MAJOR_BERSERK_RULE}\nOther = 2 on boss\n")
        # No rule at all is nothing tracked on purpose
        self.assertEqual(upgrade_rules_text("# Mine = 1 on boss\n", 7), "# Mine = 1 on boss\n")

    def test_upgrade_to_8_renames_the_old_major_berserk_example(self):
        """The examples' "Major Berserk on yourself" was named Major Berserk
        until version 8, in two spellings. Added as it was, live or switched
        off, it takes the name today's example has, and the group's rule is
        added beside it; a line of that name that differs in any way is the
        user's own (review of PR #485)."""
        for ids in ("61745 263306 36973 62195", "61745 263306 36973 62195 267420"):
            for prefix in ("", "# "):
                with self.subTest(ids=ids, prefix=prefix):
                    text = f"Mine = 1 on boss\n{prefix}Major Berserk  =  {ids} on self\n"
                    once = upgrade_rules_text(text, 7)
                    self.assertEqual(once, f"Mine = 1 on boss\n{prefix}My Major Berserk  =  {ids} on self\n"
                                           f"{MAJOR_BERSERK_RULE}\n{MAJOR_VULNERABILITY_RULE}\n")
                    self.assertEqual(upgrade_rules_text(once, 7), once)  # safe to repeat
        for own in ("Major Berserk = 61745 263306 36973 on self",
                    "Major Berserk = 61745 263306 36973 62195 on self stacks"):
            with self.subTest(own=own):
                self.assertEqual(upgrade_rules_text(own + "\n", 7), own + f"\n{MAJOR_VULNERABILITY_RULE}\n")


# A HyperTools export, as the addon's Transmission.lua writes it: a table of
# key/value records, scalars typed N, B or S
HT = ("$$Sname&$SMajor Resolve&$Starget&$SYourself&$Stype&$SIcon Tracker&"
      "$SIDs&$$N1&$N61694&$N2&$N61693&&"
      "$Sstacks&$$Sshow&$Bfalse&&"
      "$Sevents&$$N1&$$Stype&$SGet Effect Duration&$Sarguments&$$SIds&$$N1&$N61694&&&&&&")
HT_GROUP = ("$$Sname&$SBuffs on Groupmates&$Starget&$SGroup&$SIDs&$&"
            "$Schildren&$$SHealing Ward&$$Sname&$SHealing Ward&$SIDs&$$N1&$N86044&&&&&")


class TestHyperTools(unittest.TestCase):

    def test_decodes_the_addons_export_format(self):
        table = decode_hypertools(HT)
        self.assertEqual(table["name"], "Major Resolve")
        self.assertEqual(table["target"], "Yourself")
        self.assertEqual(table["IDs"], {1: 61694, 2: 61693})
        self.assertEqual(table["stacks"], {"show": False})
        self.assertEqual(table["events"][1]["arguments"]["Ids"], {1: 61694})

    def test_a_tracker_becomes_a_rule_with_its_ids_and_target(self):
        rules = hypertools_rules(HT)
        self.assertEqual(rules, [Rule("Major Resolve", frozenset({"61694", "61693"}), "self", "uptime")])

    def test_a_group_is_walked_and_children_inherit_its_target(self):
        rules = hypertools_rules(HT_GROUP)
        self.assertEqual(rules, [Rule("Healing Ward", frozenset({"86044"}), "group", "uptime")])

    def test_words_after_the_string_override_it(self):
        rules = hypertools_rules(HT + " on boss stacks")
        self.assertEqual((rules[0].scope, rules[0].kind), ("boss", "stacks"))

    def test_in_the_rule_text_and_its_errors(self):
        rules, errors = parse_rules("Crux = 184220 on self\n" + HT + "\n$garbage\n")
        self.assertEqual([r.name for r in rules], ["Crux", "Major Resolve"])
        self.assertEqual(len(errors), 1)
        self.assertTrue(errors[0].startswith("line 3:"))


def _tracker(text):
    rules, errors = parse_rules(text)
    assert not errors, errors
    return EffectTracker(rules)


class TestExtractEffectFields(unittest.TestCase):

    def test_self_target_star(self):
        fields = ['GAINED', '1', '4021667', '84734', '1',
                  '22762/22762', '26657/26657', '13021/13021', '500/500',
                  '1000/1000', '0', '0.2696', '0.5942', '5.5492', '*']
        self.assertEqual(extract_effect_fields(fields),
                         ('GAINED', '84734', '1', '1'))

    def test_explicit_target(self):
        fields = ['GAINED', '1', '1857418', '28012', '6',
                  '32417/32417', '0/0', '0/0', '0/0', '0/0', '0',
                  '0.3851', '0.7801', '2.6373',
                  '16', '52831/52831', '0/0', '0/0', '0/0', '0/0', '0',
                  '0.3705', '0.8056', '6.0084']
        self.assertEqual(extract_effect_fields(fields),
                         ('GAINED', '28012', '6', '16'))

    def test_short_fields_rejected(self):
        self.assertIsNone(extract_effect_fields(['GAINED', '1', '2']))


class TestTracker(unittest.TestCase):

    def test_uptime_is_the_union_over_units_in_scope(self):
        t = _tracker("OB = 45902 62988 on boss\n")
        # Boss 70: 45902 for 10-20 s, 62988 for 15-25 s (overlap merges);
        # a mob and a player get the same ids and do not count
        t.record("GAINED", "45902", "70", "1", 10000, "boss")
        t.record("GAINED", "62988", "70", "1", 15000, "boss")
        t.record("FADED", "45902", "70", "1", 20000, "boss")
        t.record("FADED", "62988", "70", "1", 25000, "boss")
        t.record("GAINED", "45902", "71", "1", 30000, "enemy")
        t.record("GAINED", "45902", "1", "1", 30000, "self")
        [ob] = t.snapshot(0, 60000)
        self.assertEqual((ob["uptime_pct"], ob["text"]), (25.0, "OB:25%"))
        self.assertEqual([(iv["start_ms"], iv["end_ms"]) for iv in ob["intervals"]],
                         [(10000, 25000)])

    def test_one_casters_effect_on_a_unit_is_one_bar(self):
        """Issue #423: under however many of the rule's ids it is written,
        so the hover names a cast once and the summary counts it once. A
        refresh written as a FADED and a GAINED is no gap either, whatever
        other units had in between."""
        def bars(rule, *lines):
            t = _tracker(f"X = {rule}\n")
            for ms, change, ability_id, unit, caster in lines:
                t.record(change, ability_id, unit, "1", ms, "enemy" if unit in ("70", "71") else "group", source_id=caster)
            [item] = t.snapshot(0, 60000)
            return [(iv["start_ms"], iv["end_ms"], iv["target"], iv["source"]) for iv in item["intervals"]]

        breach = [(ms + late, change, ability_id, "70", "5") for ms, change in ((10000, "GAINED"), (20000, "FADED"))
                  for late, ability_id in ((0, "62775"), (5, "61743"))]
        for measure in ("", " each"):
            self.assertEqual(bars("61743 62775 on enemies" + measure, *breach), [(10000, 20005, "70", "5")])
        # Another caster's, and another unit's, are bars of their own
        self.assertEqual(bars("61743 62775 on enemies", *breach, (15000, "GAINED", "61743", "70", "6"),
                              (15000, "GAINED", "61743", "71", "5")),
                         [(10000, 20005, "70", "5"), (15000, 60000, "70", "6"), (15000, 60000, "71", "5")])
        refreshed = [(second * 1000 + at, change, "61747", str(player), "1") for second in range(10)
                     for at, change in ((0, "GAINED"), (990, "FADED")) for player in range(2, 14)]
        self.assertEqual({bar[:2] for bar in bars("61747 on group", *refreshed)}, {(0, 9990)})
        self.assertEqual(len(bars("61747 on group", *refreshed)), 12)
        # Down for a moment, it is two
        self.assertEqual(len(bars("61747 on group", *refreshed[:24], (2041, "GAINED", "61747", "2", "1"))), 13)
        # A stacking rule's bars are as high as their count, and stay apart
        self.assertEqual(len(bars("61743 62775 on enemies stacks", *breach)), 2)

    def test_major_brittle_shows_whoever_gave_it(self):
        """Issue #421: the game writes the debuff under its own id, 145977,
        beside the id of what gave it. The default rule followed a Warden's
        Tundra's Maw (263825) alone, so a fight with Major Brittle from the
        Nunatak set (167681) had no row. The two lines of one cast are one bar, so
        the strip's summary counts the cast once."""
        rules = [rule for rule in parse_rules(DEFAULT_RULES)[0] if rule.name == "Major Brittle"]
        for source in ("263825", "167681"):
            with self.subTest(source=source):
                t = EffectTracker(rules)
                for change, ms in (("GAINED", 10000), ("FADED", 14000)):
                    for ability_id in ("145977", source):
                        t.record(change, ability_id, "70", "1", ms, "boss", source_id="5")
                [brittle] = t.snapshot(0, 20000)
                self.assertEqual((brittle["uptime_pct"], brittle["text"]), (20.0, "Major Brittle:20%"))
                self.assertEqual([(iv["start_ms"], iv["end_ms"]) for iv in brittle["intervals"]],
                                 [(10000, 14000)])

    def test_stacks_are_the_mean_level_while_up_and_the_peak(self):
        t = _tracker("Crux = 184220 on self stacks\n")
        t.record("GAINED", "184220", "1", "1", 0, "self")
        t.record("UPDATED", "184220", "1", "2", 10000, "self")
        t.record("UPDATED", "184220", "1", "3", 20000, "self")
        t.record("FADED", "184220", "1", "0", 30000, "self")
        [crux] = t.snapshot(0, 40000)
        # 1 for 10 s, 2 for 10 s, 3 for 10 s: mean 2, peak 3, up 75% of the fight
        self.assertEqual((crux["avg_stacks"], crux["max_stacks"], crux["uptime_pct"]), (2.0, 3, 75.0))
        self.assertEqual(crux["text"], "Crux:2.0/3")
        self.assertEqual([iv["stacks"] for iv in crux["intervals"]], [1, 2, 3])

    def test_stacks_on_several_bosses_take_the_highest(self):
        t = _tracker("Z'en = 126597 on boss stacks\n")
        t.record("GAINED", "126597", "70", "5", 0, "boss")
        t.record("GAINED", "126597", "71", "2", 0, "boss")
        t.record("FADED", "126597", "70", "0", 10000, "boss")
        t.record("FADED", "126597", "71", "0", 20000, "boss")
        [zen] = t.snapshot(0, 20000)
        self.assertEqual((zen["avg_stacks"], zen["max_stacks"]), (3.5, 5))

    def test_scope_self_needs_the_local_player_and_group_takes_anyone(self):
        t = _tracker("Mine = 1 on self\nOurs = 1 on group\nPets = 1 on pets\n")
        t.record("GAINED", "1", "2", "1", 0, "group")
        t.record("GAINED", "1", "90", "1", 0, "pet")
        mine, ours, pets = t.snapshot(0, 10000)
        self.assertEqual((mine["uptime_pct"], ours["uptime_pct"], pets["uptime_pct"]), (0.0, 100.0, 100.0))
        self.assertEqual(mine["text"], "Mine:0%")

    def test_an_effect_from_before_the_pull_runs_into_the_fight_and_is_pruned_after(self):
        t = _tracker("Courage = 109966 on group\n")
        t.record("GAINED", "109966", "2", "1", 1000, "group")
        [c] = t.snapshot(5000, 15000)
        self.assertEqual(c["uptime_pct"], 100.0)
        t.record("FADED", "109966", "2", "1", 20000, "group")
        t.prune_before(25000)
        [c] = t.snapshot(25000, 35000)
        self.assertEqual(c["uptime_pct"], 0.0)

    def test_a_refresh_within_the_gap_is_one_span(self):
        t = _tracker("X = 5 on boss\n")
        t.record("GAINED", "5", "70", "1", 0, "boss")
        t.record("FADED", "5", "70", "1", 1000, "boss")
        t.record("GAINED", "5", "70", "1", 1030, "boss")
        t.record("FADED", "5", "70", "1", 2000, "boss")
        [x] = t.snapshot(0, 2000)
        self.assertEqual(len(x["intervals"]), 1)

    def test_each_casters_copy_is_a_span_of_its_own(self):
        """Issue #336: two tanks' Alkosh on the boss overlap, and the first
        one's FADED does not end the other's; each span names its caster
        (issue #19), and the uptime is their union."""
        t = _tracker("Alkosh = 76667 on boss\n")
        t.record("GAINED", "76667", "70", "1", 0, "boss", source_id="11")
        t.record("GAINED", "76667", "70", "1", 2000, "boss", source_id="12")
        t.record("FADED", "76667", "70", "1", 4000, "boss", source_id="11")
        t.record("FADED", "76667", "70", "1", 10000, "boss", source_id="12")
        names = {"11": "@tankA", "12": "@tankB", "70": "Boss"}
        [alkosh] = t.snapshot(0, 10000, names.get)
        self.assertEqual(alkosh["uptime_pct"], 100.0)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["source"], iv["target"])
                          for iv in alkosh["intervals"]],
                         [(0, 4000, "@tankA", "Boss"), (2000, 10000, "@tankB", "Boss")])
        # Recorded without a caster: an empty source
        t = _tracker("X = 5 on boss\n")
        t.record("GAINED", "5", "70", "1", 0, "boss")
        [x] = t.snapshot(0, 1000)
        self.assertEqual(x["intervals"][0]["source"], "")

    def test_an_update_naming_a_caster_with_no_copy_is_passed_over(self):
        """While another caster's copy stands, an UPDATED from a caster with
        no GAINED of their own opens nothing; with none standing it opens a
        loose copy, which any caster's FADED ends."""
        t = _tracker("X = 5 on boss\n")
        t.record("GAINED", "5", "70", "1", 0, "boss", source_id="11")
        t.record("UPDATED", "5", "70", "1", 2000, "boss", source_id="12")
        t.record("FADED", "5", "70", "1", 4000, "boss", source_id="11")
        t.record("UPDATED", "5", "70", "1", 5000, "boss", source_id="12")
        t.record("GAINED", "5", "70", "1", 6000, "boss", source_id="13")
        t.record("FADED", "5", "70", "1", 8000, "boss", source_id="13")
        [x] = t.snapshot(0, 10000)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["source"]) for iv in x["intervals"]],
                         [(0, 4000, "11"), (5000, 8000, "12"), (6000, 8000, "13")])

    def test_a_copy_unrefreshed_past_twice_the_longest_its_id_lasted_ends(self):
        """The log can miss a copy's FADED (its unit out of the logger's
        range). Another caster's FADED ends a copy its caster has not
        applied or refreshed for more than twice the longest a copy of the
        id has lasted. One applied before the fading copy but within that
        stands: an id can last longer from one set than another."""
        t = _tracker("Force = 61747 on group\n")
        # 12's copy lasts 10 s and 11's, applied first, 15 s
        t.record("GAINED", "61747", "2", "1", 0, "group", source_id="11")
        t.record("GAINED", "61747", "2", "1", 2000, "group", source_id="12")
        t.record("FADED", "61747", "2", "1", 12000, "group", source_id="12")
        t.record("FADED", "61747", "2", "1", 15000, "group", source_id="11")
        # 11's next copy, 50 s unrefreshed at 12's FADED, is past twice 15 s
        t.record("GAINED", "61747", "2", "1", 20000, "group", source_id="11")
        t.record("GAINED", "61747", "2", "1", 60000, "group", source_id="12")
        t.record("FADED", "61747", "2", "1", 70000, "group", source_id="12")
        # Refreshed 10 s before 12's FADED, 11's copy stands
        t.record("GAINED", "61747", "2", "1", 80000, "group", source_id="11")
        t.record("UPDATED", "61747", "2", "1", 110000, "group", source_id="11")
        t.record("GAINED", "61747", "2", "1", 115000, "group", source_id="12")
        t.record("FADED", "61747", "2", "1", 120000, "group", source_id="12")
        t.record("FADED", "61747", "2", "1", 125000, "group", source_id="11")
        [force] = t.snapshot(0, 130000)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["source"]) for iv in force["intervals"]],
                         [(0, 15000, "11"), (2000, 12000, "12"), (20000, 70000, "11"),
                          (60000, 70000, "12"), (80000, 125000, "11"), (115000, 120000, "12")])

    def test_a_faded_naming_a_caster_with_no_copy_ends_every_copy(self):
        # Caster 0 is no caster; its FADED ends both tanks' copies
        t = _tracker("X = 5 on boss\n")
        t.record("GAINED", "5", "70", "1", 0, "boss", source_id="11")
        t.record("GAINED", "5", "70", "1", 1000, "boss", source_id="12")
        t.record("FADED", "5", "70", "1", 3000, "boss", source_id="0")
        t.record("FADED", "5", "70", "1", 9000, "boss", source_id="12")
        [x] = t.snapshot(0, 10000)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["source"]) for iv in x["intervals"]],
                         [(0, 3000, "11"), (1000, 3000, "12")])
        self.assertEqual(x["uptime_pct"], 30.0)

    def test_another_casters_recast_within_the_gap_is_bridged_and_theirs(self):
        t = _tracker("X = 5 on boss\n")
        t.record("GAINED", "5", "70", "1", 0, "boss", source_id="5")
        t.record("FADED", "5", "70", "1", 1000, "boss", source_id="5")
        t.record("GAINED", "5", "70", "1", 1030, "boss", source_id="6")
        t.record("FADED", "5", "70", "1", 2000, "boss", source_id="6")
        [x] = t.snapshot(0, 2000)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["source"]) for iv in x["intervals"]],
                         [(0, 1030, "5"), (1030, 2000, "6")])
        self.assertEqual(x["uptime_pct"], 100.0)

    def test_shown_is_seen_or_expected_for_the_group_size(self):
        """Issue #13: a rule expected large reads 0% in a twelve-player
        fight and is hidden in a four-player one; a seen rule always shows;
        without the engine's units every item shows."""
        t = _tracker("Slayer = 93109 on group expected large\nOB = 45902 on boss\n")
        t.record("GAINED", "45902", "70", "1", 0, "boss", source_id="1")

        def players(n):
            units = {str(i): ("self" if i == 1 else "group", None, None) for i in range(1, n + 1)}
            units["70"] = ("boss", None, None)
            return units

        slayer, ob = t.snapshot(0, 10000, units=players(12))
        self.assertEqual((slayer["seen"], slayer["expected"], slayer["shown"]), (False, True, True))
        self.assertEqual(slayer["text"], "Slayer:0%")
        self.assertEqual((ob["seen"], ob["shown"]), (True, True))
        slayer, ob = t.snapshot(0, 10000, units=players(4))
        self.assertEqual((slayer["shown"], ob["shown"]), (False, True))
        self.assertTrue(all(item["shown"] for item in t.snapshot(0, 10000)))

    def test_dots_counts_the_casters_damage_over_time_effects(self):
        """Issue #27, the way Combat Metrics reads Touch of Z'en: while a
        caster's Z'en is on the boss, how many of that caster's DoT effects
        are on it, at most five; a non-damage debuff and another caster's
        DoT do not count, and 0 is a reading."""
        t = _tracker("Zen = 126597 on boss dots\n")
        for dot in ("1", "2", "3", "4", "5", "6"):
            t.dot_tick(dot)
        # The wearer (5) puts Z'en on the boss for 0-10 s, refreshed at 4 s
        t.record("GAINED", "126597", "70", "1", 0, "boss", source_id="5")
        t.record("FADED", "126597", "70", "1", 4000, "boss", source_id="5")
        t.record("GAINED", "126597", "70", "1", 4000, "boss", source_id="5")
        t.record("FADED", "126597", "70", "1", 10000, "boss", source_id="5")
        # Their DoTs: one 2-10 s, two more 4-10 s, three more 6-8 s (six then, capped at five)
        for dot, start, end in (("1", 2000, 10000), ("2", 4000, 10000), ("3", 4000, 10000),
                                ("4", 6000, 8000), ("5", 6000, 8000), ("6", 6000, 8000)):
            t.record("GAINED", dot, "70", "1", start, "boss", source_id="5")
            t.record("FADED", dot, "70", "1", end, "boss", source_id="5")
        # A debuff that never ticks, and another player's DoT: not counted
        t.record("GAINED", "99", "70", "1", 0, "boss", source_id="5")
        t.record("GAINED", "1", "70", "1", 0, "boss", source_id="6")
        [zen] = t.snapshot(0, 20000)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["stacks"]) for iv in zen["intervals"]],
                         [(0, 2000, 0), (2000, 4000, 1), (4000, 6000, 3), (6000, 8000, 5), (8000, 10000, 3)])
        # Mean over the 10 s up: (0*2 + 1*2 + 3*2 + 5*2 + 3*2) / 10 = 2.4, peak 5
        self.assertEqual((zen["uptime_pct"], zen["avg_stacks"], zen["max_stacks"]), (50.0, 2.4, 5))
        self.assertEqual(zen["text"], "Zen:2.4/5")
        self.assertEqual(zen["intervals"][0]["source"], "5")

    def test_dots_follows_each_wearer_on_their_own(self):
        # Two wearers' Z'en on one boss: one fading does not end the other's
        t = _tracker("Zen = 126597 on boss dots\n")
        t.dot_tick("1")
        t.record("GAINED", "126597", "70", "1", 0, "boss", source_id="5")
        t.record("GAINED", "126597", "70", "1", 0, "boss", source_id="6")
        t.record("GAINED", "1", "70", "1", 0, "boss", source_id="6")
        t.record("FADED", "126597", "70", "1", 3000, "boss", source_id="5")
        t.record("FADED", "126597", "70", "1", 10000, "boss", source_id="6")
        [zen] = t.snapshot(0, 10000)
        self.assertEqual(zen["uptime_pct"], 100.0)
        self.assertEqual(sorted((iv["source"], iv["stacks"]) for iv in zen["intervals"]),
                         [("5", 0), ("6", 1)])
        self.assertEqual(zen["avg_stacks"], 1.0)  # the higher count while both are up

    def test_an_empty_tracker_is_false_and_records_nothing(self):
        t = EffectTracker([])
        self.assertFalse(t)
        t.record("GAINED", "5", "70", "1", 0, "boss")
        self.assertEqual(t.snapshot(0, 1000), [])


class TestFightsWithoutABoss(unittest.TestCase):
    """A boss rule in a trash pack measures the pack, and says how many of
    its mobs the effect reached."""

    def test_a_boss_rule_measures_the_pack_when_no_boss_was_fought(self):
        t = _tracker("OB = 45902 on boss\nAll = 45902 on enemies\n")
        t.record("GAINED", "45902", "71", "1", 0, "enemy")
        t.record("FADED", "45902", "71", "1", 10000, "enemy")
        t.record("GAINED", "45902", "72", "1", 5000, "enemy")
        t.record("FADED", "45902", "72", "1", 15000, "enemy")
        ob, every = t.snapshot(0, 60000)
        self.assertEqual((ob["text"], ob["units"], ob["mobs_reached"], ob["mobs"]),
                         ("OB:25% on 2 of 2 mobs", "mobs", 2, 2))
        self.assertEqual(every["text"], "All:25% on 2 of 2 mobs")
        # A span on a boss makes it a boss fight: the boss alone, no pack
        t.record("GAINED", "45902", "70", "1", 20000, "boss")
        t.record("FADED", "45902", "70", "1", 26000, "boss")
        ob, every = t.snapshot(0, 60000)
        self.assertEqual((ob["text"], ob["units"], ob["mobs"]), ("OB:10%", "boss", 0))
        self.assertEqual((every["text"], every["units"]), ("All:35%", "enemies"))

    def test_the_engines_units_decide_the_boss_and_the_pack(self):
        t = _tracker("OB = 45902 on boss\n")
        t.record("GAINED", "45902", "71", "1", 0, "enemy")
        t.record("FADED", "45902", "71", "1", 30000, "enemy")
        # A boss the group hit, though the effect never reached it: a boss fight
        [ob] = t.snapshot(0, 60000, units={"70": ("boss", None, None), "71": ("enemy", None, None)})
        self.assertEqual(ob["text"], "OB:0%")
        # No boss: the pack is the mobs the group hit, plus the one reached
        [ob] = t.snapshot(0, 60000, units={"72": ("enemy", None, None), "73": ("enemy", None, None)})
        self.assertEqual((ob["text"], ob["mobs_reached"], ob["mobs"]), ("OB:50% on 1 of 3 mobs", 1, 3))

    def test_a_stacks_rule_counts_the_mobs_too(self):
        t = _tracker("Z'en = 126597 on boss stacks\n")
        t.record("GAINED", "126597", "71", "4", 0, "enemy")
        t.record("FADED", "126597", "71", "0", 30000, "enemy")
        [zen] = t.snapshot(0, 60000, units={"71": ("enemy", None, None), "72": ("enemy", None, None)})
        self.assertEqual(zen["text"], "Z'en:4.0/4 on 1 of 2 mobs")


# Three players of the group, and one of the zone who is not in it
FOUR = {"1": ("self", None, None), "2": ("group", None, None), "3": ("group", None, None),
        "9": ("group", None, None)}


class TestEach(unittest.TestCase):
    """``each``: the mean over the units of each one's own share, measured
    over the time the unit was in the fight (the taunt's measure)."""

    def test_each_averages_the_units_and_measures_each_to_its_death(self):
        t = _tracker("Taunt = 38254 on boss each\nAny = 38254 on boss\n")
        t.record("GAINED", "38254", "70", "1", 0, "boss")
        t.record("FADED", "38254", "70", "1", 30000, "boss")
        t.record("GAINED", "38254", "71", "1", 0, "boss")
        t.record("FADED", "38254", "71", "1", 20000, "boss")
        t.forget_unit("70", 40000)  # boss 70 dies at 40 s
        each, any_ = t.snapshot(0, 60000)
        # 70: 30 of its 40 s; 71: 20 of 60 s; the mean 54%. The union: 30 of 60
        self.assertEqual((each["text"], each["uptime_pct"]), ("Taunt:54%", 54.2))
        self.assertEqual(any_["text"], "Any:50%")
        # The engine's units say the same, and bring in a boss the effect
        # never reached, which counts as 0
        each, _any = t.snapshot(0, 60000, units={"70": ("boss", None, 40000),
                                                 "71": ("boss", None, None),
                                                 "72": ("boss", None, None)})
        self.assertEqual(each["uptime_pct"], 36.1)

    def test_a_unit_added_during_the_fight_is_measured_from_then(self):
        t = _tracker("Taunt = 38254 on boss each\n")
        t.record("GAINED", "38254", "70", "1", 30000, "boss")
        [each] = t.snapshot(0, 60000, units={"70": ("boss", 30000, None)})
        self.assertEqual(each["uptime_pct"], 100.0)
        # Gone before the fight began: not a unit of this fight
        [each] = t.snapshot(0, 60000, units={"70": ("boss", 30000, None), "71": ("boss", None, 0)})
        self.assertEqual(each["uptime_pct"], 100.0)

    def test_each_on_the_group_is_the_mean_of_the_players_own_uptimes(self):
        t = _tracker("Courage = 109966 on group each\n")
        t.record("GAINED", "109966", "1", "1", 0, "self")
        t.record("GAINED", "109966", "2", "1", 0, "group")
        t.record("FADED", "109966", "2", "1", 30000, "group")
        [c] = t.snapshot(0, 60000, units={"1": ("self", None, None), "2": ("group", None, None),
                                          "3": ("group", None, None)})
        self.assertEqual((c["text"], c["uptime_pct"]), ("Courage:50% of group", 50.0))

    def test_a_group_each_rule_counts_who_had_it_moment_by_moment(self):
        """Issue #652: how many of the group had the buff, in steps, the time
        it was on nobody left out. The figure is their average over the fight
        as a share of the group, so the row's bar and its label agree. Two
        casters' copies on one player are one player."""
        t = _tracker("PA = 61771 on group each\nAny = 61771 on group\n")
        for unit, start, end, caster in (("1", 5000, 37000, "5"), ("2", 17000, 37000, "5"),
                                         ("2", 27000, 47000, "6"), ("1", 57000, 90000, "5")):
            t.record("GAINED", "61771", unit, "1", start, "group", source_id=caster)
            t.record("FADED", "61771", unit, "1", end, "group", source_id=caster)
        share, anyone = t.snapshot(7000, 67000, units=FOUR, group={"1", "2", "3"})
        self.assertEqual((share["players"], share["reached"]), (3, 2))
        self.assertEqual(share["counts"], [[0, 10000, 1], [10000, 30000, 2], [30000, 40000, 1], [50000, 60000, 1]])
        average = sum((end - start) * count for start, end, count in share["counts"]) / 60000
        self.assertEqual(share["uptime_pct"], round(100 * average / 3, 1))
        self.assertEqual((share["text"], share["uptime_pct"]), ("PA:39% of group", 38.9))
        self.assertEqual((anyone["text"], anyone["uptime_pct"]), ("Any:83%", 83.3))
        self.assertNotIn("counts", anyone)

    def test_a_group_each_rule_bridges_a_refresh(self):
        """A buff refreshed by a FADED and a GAINED moments apart never left:
        no step down and up again for it, as its bar has no gap
        (MERGE_GAP_MS), whoever cast the next one. A longer gap is one. The
        players' lines come mixed, as in a log."""
        t = _tracker("PA = 61771 on group each\n")
        for start, end, caster in ((0, 20000, "5"), (20020, 40000, "5"), (40050, 50000, "6"), (50051, 60000, "6")):
            for change, at in (("GAINED", start), ("FADED", end)):
                for unit in ("1", "2"):
                    t.record(change, "61771", unit, "1", at, "group", source_id=caster)
        [pa] = t.snapshot(0, 60000, units=FOUR, group={"1", "2", "3"})
        self.assertEqual(pa["counts"], [[0, 50000, 2], [50051, 60000, 2]])

    def test_a_group_each_rule_leaves_out_who_is_not_in_the_group(self):
        """A stranger in the zone, and a member who was not at the fight, are
        neither among those counted nor in the group's number."""
        t = _tracker("PA = 61771 on group each\n")
        for unit in ("1", "9", "8"):
            t.record("GAINED", "61771", unit, "1", 0, "group")
        [pa] = t.snapshot(0, 60000, units=FOUR, group={"1", "2", "3"})
        self.assertEqual((pa["players"], pa["counts"]), (3, [[0, 60000, 1]]))
        self.assertEqual(pa["text"], "PA:33% of group")
        # Without word of the group, everyone the engine calls a player
        [pa] = t.snapshot(0, 60000, units=FOUR, group=None)
        self.assertEqual((pa["players"], pa["counts"]), (4, [[0, 60000, 2]]))

    def test_a_group_each_rule_without_a_group_reads_as_on_anyone(self):
        """The engine knows of no group here: the strangers are not one, so
        there is no share, and the row says how long anyone had it."""
        t = _tracker("PA = 61771 on group each\nAny = 61771 on group\n")
        for unit, start, end in (("2", 0, 30000), ("3", 20000, 45000)):
            t.record("GAINED", "61771", unit, "1", start, "group")
            t.record("FADED", "61771", unit, "1", end, "group")
        pa, anyone = t.snapshot(0, 60000, units=FOUR, group=set())
        self.assertEqual((pa["text"], pa["uptime_pct"]), ("PA:75%", 75.0))
        self.assertEqual((pa["uptime_pct"], pa["intervals"]), (anyone["uptime_pct"], anyone["intervals"]))
        self.assertNotIn("counts", pa)

    def test_a_group_each_rule_knows_a_player_back_on_another_unit(self):
        """A member who left and came back in the fight has a second unit id
        and is one player still: never 13 in a group of 12."""
        t = _tracker("PA = 61771 on group each\n")
        t.record("GAINED", "61771", "2", "1", 0, "group")
        t.forget_unit("2", 20000)
        t.record("GAINED", "61771", "22", "1", 30000, "group")
        [pa] = t.snapshot(0, 60000, units=FOUR, group={"1", "2", "3"},
                          player_of=lambda unit: {"22": "2"}.get(unit, unit))
        self.assertEqual((pa["players"], pa["counts"]), (3, [[0, 20000, 1], [30000, 60000, 1]]))
        self.assertEqual(pa["uptime_pct"], 27.8)  # 50 of 60 s on one of three

    def test_a_player_alone_has_an_uptime_and_no_share(self):
        """Alone, or with companions only, the group is one player: the row
        reads and looks as a rule on anyone does."""
        t = _tracker("PA = 61771 on group each\n")
        t.record("GAINED", "61771", "1", "1", 0, "self")
        t.record("FADED", "61771", "1", "1", 15000, "self")
        [pa] = t.snapshot(0, 60000, units=FOUR, group={"1"})
        self.assertEqual((pa["text"], pa["uptime_pct"]), ("PA:25%", 25.0))
        self.assertNotIn("counts", pa)

    def test_a_group_each_rule_nobody_had_reads_zero(self):
        t = _tracker("Slayer = 93109 on group each expected small\n")
        [slayer] = t.snapshot(0, 60000, units=FOUR, group={"1", "2", "3"})
        self.assertEqual((slayer["text"], slayer["players"], slayer["counts"], slayer["shown"], slayer["seen"]),
                         ("Slayer:0% of group", 3, [], True, False))


class TestTheTimeTheGroupHitTheBoss(unittest.TestCase):
    """Issue #422: a boss rule in a fight with a boss is measured over the
    time the group was hitting a boss."""

    @staticmethod
    def _hits(*ranges):
        """A hit in every second of the (first, last) second *ranges*."""
        return {second: 100 for first, last in ranges for second in range(first, last + 1)}

    def test_the_window_is_the_seconds_hit_with_short_gaps_bridged(self):
        # From the end of one hit second to the start of the next: 4 s and
        # 5 s are bridged, 6 s is not
        self.assertEqual(hit_window(10_000, 60_000, [17, 12]), [[2_000, 8_000]])
        self.assertEqual(hit_window(10_000, 60_000, [12, 18]), [[2_000, 9_000]])
        self.assertEqual(hit_window(10_000, 60_000, [12, 19]), [[2_000, 3_000], [9_000, 10_000]])
        # Clipped to the fight, hits from before and after it left out
        self.assertEqual(hit_window(10_500, 20_400, [3, 10, 20, 31]), [[0, 500], [9_500, 9_900]])
        self.assertEqual(hit_window(10_000, 60_000, []), [])

    def test_the_fights_window_is_over_every_boss_and_no_add(self):
        units = {"1": ("self", None, None), "70": ("boss", None, None), "71": ("boss", None, None),
                 "80": ("enemy", None, None)}
        hits = {"70": {10: 5}, "71": {20: 5, 30: 0}, "80": {40: 5}}
        self.assertEqual(boss_hit_window(units, hits, 0, 60_000), [[10_000, 11_000], [20_000, 21_000]])
        self.assertEqual(boss_hit_window({"80": ("enemy", None, None)}, hits, 0, 60_000), [])
        self.assertEqual(boss_hit_window(units, {}, 0, 60_000), [])

    def test_clipping_keeps_what_a_span_carries(self):
        self.assertEqual(clip_spans([(0, 30, 2, "70"), (40, 45, 1, "71")], [[10, 20], [25, 42]]),
                         [(10, 20, 2, "70"), (25, 30, 2, "70"), (40, 42, 1, "71")])
        self.assertEqual(clip_spans([(0, 10)], [[10, 20]]), [])

    def test_a_boss_rule_counts_that_time_alone(self):
        t = _tracker("Breach = 61743 on boss\nOn the group = 61743 on group\nAll = 61743 on enemies\n")
        for unit, kind in (("70", "boss"), ("1", "self")):
            t.record("GAINED", "61743", unit, "1", 0, kind)
            t.record("FADED", "61743", unit, "1", 24000, kind)
        units = {"1": ("self", None, None), "70": ("boss", None, None)}
        # Hit for 0-20 s and 40-50 s of a minute; up for 24 s of it, 20 in the window
        breach, group, every = t.snapshot(0, 60000, units=units, hits={"70": self._hits((0, 19), (40, 49))})
        self.assertEqual((breach["text"], breach["uptime_pct"], breach["fight_pct"]), ("Breach:67%", 66.7, 40.0))
        # The bars are the whole fight's still
        self.assertEqual([(iv.start_ms, iv.end_ms) for iv in breach["intervals"]], [(0, 24000)])
        # A rule on anything else is measured over the fight, and says no more
        self.assertEqual((group["uptime_pct"], every["uptime_pct"]), (40.0, 40.0))
        self.assertNotIn("fight_pct", group)
        self.assertNotIn("fight_pct", every)

    def test_without_a_boss_or_a_hit_on_one_it_is_the_whole_fight(self):
        t = _tracker("Breach = 61743 on boss\n")
        t.record("GAINED", "61743", "80", "1", 0, "enemy")
        t.record("FADED", "61743", "80", "1", 30000, "enemy")
        [pack] = t.snapshot(0, 60000, units={"80": ("enemy", None, None)}, hits={"80": self._hits((0, 9))})
        self.assertEqual((pack["uptime_pct"], "fight_pct" in pack), (50.0, False))
        t.record("GAINED", "61743", "70", "1", 0, "boss")
        t.record("FADED", "61743", "70", "1", 15000, "boss")
        for hits in (None, {}, {"70": {}}, {"70": self._hits((90, 99))}):
            [boss] = t.snapshot(0, 60000, units={"70": ("boss", None, None)}, hits=hits)
            self.assertEqual((boss["uptime_pct"], "fight_pct" in boss), (25.0, False), hits)

    def test_an_effect_up_only_while_nobody_hit_the_boss_was_still_seen(self):
        t = _tracker("Breach = 61743 on boss expected large\n")
        t.record("GAINED", "61743", "70", "1", 30000, "boss")
        t.record("FADED", "61743", "70", "1", 36000, "boss")
        [breach] = t.snapshot(0, 60000, units={"70": ("boss", None, None)}, hits={"70": self._hits((0, 9))})
        self.assertEqual((breach["text"], breach["fight_pct"]), ("Breach:0%", 10.0))
        self.assertTrue(breach["seen"] and breach["shown"])

    def test_stacks_are_averaged_over_that_time_too(self):
        t = _tracker("Z'en = 126597 on boss stacks\n")
        t.record("GAINED", "126597", "70", "2", 0, "boss")
        t.record("UPDATED", "126597", "70", "4", 10000, "boss")
        t.record("UPDATED", "126597", "70", "5", 20000, "boss")
        t.record("FADED", "126597", "70", "0", 50000, "boss")
        [zen] = t.snapshot(0, 60000, units={"70": ("boss", None, None)}, hits={"70": self._hits((0, 19))})
        # 2 for 10 s and 4 for 10 s; the 5 came while nobody hit the boss
        self.assertEqual((zen["text"], zen["uptime_pct"], zen["fight_pct"]), ("Z'en:3.0/4", 100.0, 83.3))

    def test_each_boss_is_measured_over_its_own_hits(self):
        t = _tracker("Taunt = 38254 on boss each\n")
        t.record("GAINED", "38254", "70", "1", 0, "boss")
        t.record("FADED", "38254", "70", "1", 15000, "boss")
        t.record("GAINED", "38254", "71", "1", 40000, "boss")
        units = {"70": ("boss", None, 45000), "71": ("boss", 30000, None)}
        hits = {"70": self._hits((0, 19)), "71": self._hits((40, 59))}
        [taunt] = t.snapshot(0, 60000, units=units, hits=hits)
        # 70: 15 of the 20 s it was hit; 71: all 20. Over the fight, as before:
        # 15 of the 45 s to its death, and 20 of the 30 s since it came
        self.assertEqual((taunt["text"], taunt["uptime_pct"], taunt["fight_pct"]), ("Taunt:88%", 87.5, 50.0))

    def test_a_boss_hit_only_briefly_is_measured_over_that_time(self):
        """However short: a boss is mostly hit for two seconds because it
        was there for two, and the module's docstring has the count."""
        t = _tracker("Taunt = 38254 on boss each\nBreach = 61743 on boss\n")
        t.record("GAINED", "38254", "70", "1", 2000, "boss")
        t.record("GAINED", "61743", "70", "1", 0, "boss")
        t.record("FADED", "61743", "70", "1", 1500, "boss")
        [taunt, breach] = t.snapshot(0, 60000, units={"70": ("boss", None, None)}, hits={"70": self._hits((1, 2))})
        self.assertEqual((taunt["uptime_pct"], taunt["fight_pct"]), (50.0, 96.7))
        self.assertEqual((breach["uptime_pct"], breach["fight_pct"]), (25.0, 2.5))

    def test_each_boss_weighs_by_the_time_the_group_was_hitting_it(self):
        """Cloudrest: a Z'Maja who is there for 11 s, is hit once and cannot
        be taunted was half the figure of the one fought for minutes. A boss
        nobody hit has no time that counts."""
        t = _tracker("Taunt = 38254 on boss each\n")
        t.record("GAINED", "38254", "71", "1", 11000, "boss")
        t.record("GAINED", "38254", "72", "1", 45000, "boss")
        units = {"70": ("boss", None, 11000), "71": ("boss", 11000, None), "72": ("boss", None, None)}
        hits = {"70": self._hits((2, 2)), "71": self._hits((11, 59))}
        [taunt] = t.snapshot(0, 60000, units=units, hits=hits)
        self.assertEqual(taunt["uptime_pct"], 98.0)  # 49 s of the 49 and the 1
        self.assertEqual(taunt["fight_pct"], 41.7)  # over the fight each counts alike: 0, 100 and 25%
        # Nobody hit any of them: the whole fight, as ever
        [taunt] = t.snapshot(0, 60000, units=units)
        self.assertEqual((taunt["uptime_pct"], "fight_pct" in taunt), (41.7, False))


class TestUnitsThatGo(unittest.TestCase):
    """The game does not always write FADED for a unit that dies or is
    removed, and unit ids start over in a new zone."""

    def test_a_corpses_effect_ends_at_its_death_and_stays_out_of_the_next_fight(self):
        t = _tracker("X = 5 on enemies\n")
        t.record("GAINED", "5", "71", "1", 0, "enemy")
        t.forget_unit("71", 10000)  # no FADED was written
        [x] = t.snapshot(0, 20000)
        self.assertEqual(x["text"], "X:50% on 1 of 1 mobs")
        t.prune_before(20000)
        [x] = t.snapshot(30000, 40000)
        self.assertEqual(x["text"], "X:0%")

    def test_a_zone_change_ends_spans_on_hostiles_and_pets_not_on_players(self):
        t = _tracker("Boss = 5 on boss\nMine = 5 on self\nPet = 5 on pets\n")
        t.record("GAINED", "5", "70", "1", 0, "boss")
        t.record("GAINED", "5", "1", "1", 0, "self")
        t.record("GAINED", "5", "90", "1", 0, "pet")
        t.zone_changed(10000)
        boss, mine, pet = t.snapshot(0, 20000)
        self.assertEqual((boss["uptime_pct"], mine["uptime_pct"], pet["uptime_pct"]), (50.0, 100.0, 50.0))

    def test_a_players_death_lets_any_casters_faded_end_the_copies_on_them(self):
        """The game keeps some effects through a death and writes no FADED
        for others: a copy on the dead player ends at the next FADED of the
        effect on them, whoever's, until its caster's GAINED makes it sure."""
        t = _tracker("Courage = 109966 on group\n")
        t.record("GAINED", "109966", "2", "1", 0, "group", source_id="11")
        t.record("GAINED", "109966", "2", "1", 1000, "group", source_id="12")
        t.player_died("2")
        t.record("FADED", "109966", "2", "1", 3000, "group", source_id="12")
        t.record("GAINED", "109966", "2", "1", 5000, "group", source_id="11")
        t.player_died("2")
        t.record("GAINED", "109966", "2", "1", 6000, "group", source_id="11")
        t.record("GAINED", "109966", "2", "1", 6000, "group", source_id="12")
        t.record("FADED", "109966", "2", "1", 7000, "group", source_id="12")
        [c] = t.snapshot(0, 10000)
        self.assertEqual([(iv["start_ms"], iv["end_ms"], iv["source"]) for iv in c["intervals"]],
                         [(0, 3000, "11"), (1000, 3000, "12"), (5000, 10000, "11"),
                          (6000, 7000, "12")])


class TestCopies(unittest.TestCase):
    """copies_in: each caster's copy with the moment it was last applied and
    the cast that did it, for a reader that needs to know what a copy came
    from and how long it would still have run (credit.py, issue #576)."""

    def _copies(self, t, start=0, end=60000):
        return [(c.start, c.end, c.target, c.source, c.applied, c.cast)
                for c in t.copies_in((0,), start, end)]

    def test_a_finished_copy_keeps_when_it_was_last_applied_and_by_which_cast(self):
        t = _tracker("Breach = 62775 on enemies\n")
        t.record("GAINED", "62775", "70", "1", 1000, "boss", source_id="5", cast_id="81")
        t.record("UPDATED", "62775", "70", "1", 9000, "boss", source_id="5", cast_id="82")
        t.record("FADED", "62775", "70", "1", 12000, "boss", source_id="5", cast_id="82")
        self.assertEqual(self._copies(t), [(1000, 12000, "70", "5", 9000, "82")])

    def test_a_copy_still_up_has_no_end(self):
        t = _tracker("Breach = 62775 on enemies\n")
        t.record("GAINED", "62775", "70", "1", 1000, "boss", source_id="5", cast_id="81")
        self.assertEqual(self._copies(t), [(1000, None, "70", "5", 1000, "81")])

    def test_a_ground_skills_ticks_are_one_copy_last_applied_at_the_last(self):
        t = _tracker("Caltrops = 40254 on enemies\n")
        for tick in range(3):
            t.record("GAINED", "40254", "70", "1", 1000 + tick * 1000, "boss", source_id="5", cast_id="81")
            t.record("FADED", "40254", "70", "1", 2000 + tick * 1000, "boss", source_id="5", cast_id="81")
        self.assertEqual(self._copies(t), [(1000, 4000, "70", "5", 3000, "81")])

    def test_a_death_and_a_zone_end_a_copy_as_its_faded_line_does(self):
        def ended(end):
            t = _tracker("X = 62775 on enemies\n")
            t.record("GAINED", "62775", "70", "1", 1000, "boss", source_id="5", cast_id="81")
            t.record("UPDATED", "62775", "70", "1", 2000, "boss", source_id="5", cast_id="82")
            end(t)
            return self._copies(t)[0]
        self.assertEqual(ended(lambda t: t.forget_unit("70", 5000)), (1000, 5000, "70", "5", 2000, "82"))
        self.assertEqual(ended(lambda t: t.zone_changed(5000)), (1000, 5000, "70", "5", 2000, "82"))

    def test_a_stack_change_ends_a_span_and_not_the_copy(self):
        """Pearlescent Ward changes its count with every death and every
        return, on each member in turn: the spans of one member do not
        follow each other in the tracker's list, and are one copy here."""
        t = _tracker("Ward = 172621 on group\n")
        for ms, change, stacks in ((1000, "GAINED", "1"), (3000, "UPDATED", "2"), (6000, "UPDATED", "3"),
                                   (8000, "FADED", "3"), (8020, "GAINED", "3"), (9000, "FADED", "3"),
                                   (12000, "GAINED", "1")):
            for target in ("2", "3"):
                t.record(change, "172621", target, stacks, ms, "group", source_id="5", cast_id="81")
        self.assertEqual(self._copies(t), [
            (1000, 9000, "2", "5", 8020, "81"), (1000, 9000, "3", "5", 8020, "81"),
            (12000, None, "2", "5", 12000, "81"), (12000, None, "3", "5", 12000, "81")])
        self.assertEqual(len(t.spans_in(0, 0, 60000)), 10)

    def test_only_the_copies_of_the_rules_asked_for_that_reach_into_the_window(self):
        t = _tracker("A = 1 on enemies\nB = 2 on enemies\nC = 3 on enemies\n")
        for ability_id, start, end in (("1", 1000, 2000), ("1", 8000, 9000), ("2", 1000, 9000), ("3", 1000, 9000)):
            t.record("GAINED", ability_id, "70", "1", start, "boss", source_id="5", cast_id="81")
            t.record("FADED", ability_id, "70", "1", end, "boss", source_id="5", cast_id="81")
        self.assertEqual([(c.index, c.start) for c in t.copies_in((0, 2), 5000, 60000)], [(0, 8000), (2, 1000)])

    def test_a_copy_its_source_had_ended_and_that_went_on_is_one_copy(self):
        """SharedEnds puts such a copy back (issue #359)."""
        t = _tracker("Courage = 109966 on group\n")
        t.record("GAINED", "66902", "2", "1", 1000, "group", source_id="5", cast_id="81")
        t.record("GAINED", "109966", "2", "1", 1000, "group", source_id="5", cast_id="81")
        t.record("FADED", "66902", "2", "1", 4000, "group", source_id="5", cast_id="81")
        t.record("UPDATED", "109966", "2", "1", 6000, "group", source_id="5", cast_id="82")
        t.record("FADED", "109966", "2", "1", 9000, "group", source_id="5", cast_id="82")
        self.assertEqual(self._copies(t), [(1000, 9000, "2", "5", 6000, "82")])


if __name__ == '__main__':
    unittest.main()
