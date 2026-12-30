#!/usr/bin/env python3
"""Offscreen tests for the TimelineStrip widget."""

import os
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None


def _ensure_app():
    global _app
    if _app is None:
        _app = QApplication.instance() or QApplication([])
    return _app


MINUTE = 60_000


def _item(name, intervals, scope="group", **more):
    """A fight's tracked item (EffectTracker.snapshot) over a minute."""
    from gui.timeline_strip import uptime_pct
    pct = float(uptime_pct(intervals, MINUTE))
    return {"name": name, "kind": "uptime", "scope": scope, "units": scope, "uptime_pct": pct, "max_stacks": 1,
            "text": f"{name}:{pct:.0f}%", "seen": bool(intervals), "expected": False,
            "shown": bool(intervals), "intervals": intervals, **more}


def _sample():
    """Major Force from two casters on two receivers, and Major Vulnerability
    on the boss."""
    return [_item("Major Force", [
                {"start_ms": 10_000, "end_ms": 20_000, "source": "@caster", "target": "@receiver"},
                {"start_ms": 15_000, "end_ms": 30_000, "source": "@other", "target": "@receiver2"}]),
            _item("Major Vulnerability", [
                {"start_ms": 5_000, "end_ms": 60_000, "source": "@caster", "target": "Test Boss"}], "boss")]


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestTimelineStrip(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.timeline_strip import TimelineStrip
        self.strip = TimelineStrip()
        self.strip.resize(600, 100)

    def tearDown(self):
        self.strip.deleteLater()

    def test_a_casters_set_is_named_in_the_rows_summary(self):
        """Issue #79: 'from <set>' beside a caster who gave the row's buff
        from a set: the set's own id of that buff, which they were the
        source of in the fight (set_text.sets_behind)."""
        # Saxhleel Champion's Major Force 154830, Spell Power Cure's Major
        # Courage 66902: only the first is this row's buff
        self.strip.set_timeline(MINUTE, _sample(),
                                given={"@caster": ["154830", "66902"], "@nobody": ["154830"]})
        html = self.strip.summary_html("Major Force")
        self.assertIn("<td>@caster</td>", html)
        self.assertIn("· from Saxhleel Champion", html)
        self.assertEqual(html.count("· from"), 1)
        self.assertNotIn("Spell Power Cure", html)
        self.assertNotIn("<a ", html)  # the pop-up opens no links
        # A row that is no buff of the table, and a fight with nothing given
        self.assertNotIn("· from", self.strip.summary_html("Major Vulnerability"))
        self.strip.set_timeline(MINUTE, _sample())
        self.assertNotIn("· from", self.strip.summary_html("Major Force"))

    def test_rows_sharing_a_name_join_their_ids(self):
        """Review of #220: a member back on another character has two rows
        with one handle, and the log's unnamed players are all 'anon'; the
        strip joins their intervals by name, so their ids are joined too."""
        from gui.timeline_strip import given_by_caster
        players = [{"name": "@back", "set_buffs": ["66902"]},
                   {"name": "@back", "set_buffs": ["154830"]},
                   {"name": "anon", "set_buffs": []},
                   {"name": "anon", "set_buffs": ["135923"]},
                   {"name": "@none"}]
        self.assertEqual(given_by_caster(players),
                         {"@back": ["66902", "154830"], "anon": ["135923"]})
        self.assertEqual(given_by_caster(None), {})

    def test_hide_names_leaves_the_set_as_it_is(self):
        from gui.name_mask import NameMask
        mask = NameMask(active=True)
        self.strip.set_timeline(MINUTE, _sample(), names=mask, given={"@caster": ["154830"]})
        html = self.strip.summary_html("Major Force")
        self.assertNotIn("@caster", html)
        self.assertIn("· from Saxhleel Champion", html)

    def test_hidden_without_data(self):
        self.assertFalse(self.strip.isVisibleTo(self.strip.parentWidget()
                                                or self.strip))
        self.strip.set_timeline(None)
        self.assertEqual(self.strip._rows, [])
        self.strip.set_timeline(0, _sample())
        self.assertEqual(self.strip._rows, [])
        self.strip.set_timeline(MINUTE, [])
        self.assertEqual(self.strip._rows, [])

    def test_rows_only_for_active_effects(self):
        """Spec scenario: effect with no activity is omitted."""
        self.strip.set_timeline(MINUTE, [*_sample(), _item("Major Slayer", [])])
        self.assertEqual(self.strip._rows,
                         ["Major Force", "Major Vulnerability"])

    def test_compact_height_bound(self):
        """Spec: strip stays compact even with six effects active."""
        self.strip.set_timeline(MINUTE, _sample() + [
            _item(name, [{"start_ms": 0, "end_ms": 1_000, "source": "a", "target": "b"}])
            for name in ("Major Slayer", "Major Courage", "Major Berserk", "Powerful Assault")])
        self.assertEqual(len(self.strip._rows), 6)
        self.assertLessEqual(self.strip.sizeHint().height(), 100)

    def test_rows_follow_the_order_of_the_rules(self):
        """Issue #423: a rule's place in Settings is its row's, whatever its
        name, on its own side of the divider."""
        up = [{"start_ms": 0, "end_ms": 45_000, "source": "@a", "target": "x"}]
        tracked = [_item("Taunt", up, "boss"), _item("Powerful Assault", up), _item("Alkosh", up, "boss"),
                   _item("Echoes", up), _item("Major Slayer", up), _item("Major Vulnerability", up, "boss")]
        self.strip.set_timeline(MINUTE, tracked)
        self.assertEqual(self.strip._rows, ["Powerful Assault", "Echoes", "Major Slayer",
                                            "Taunt", "Alkosh", "Major Vulnerability"])
        self.strip.set_timeline(MINUTE, tracked[::-1])
        self.assertEqual(self.strip._rows, ["Major Slayer", "Echoes", "Powerful Assault",
                                            "Major Vulnerability", "Alkosh", "Taunt"])

    def test_the_first_of_two_rules_of_one_name_has_the_row(self):
        self.strip.set_timeline(MINUTE, [
            _item("X", [{"start_ms": 0, "end_ms": end, "source": "@a", "target": "x"}]) for end in (30_000, 60_000)])
        self.assertEqual((self.strip._rows, self.strip._row_info["X"]["uptime_pct"]), (["X"], 50))

    def test_uptime_percentages(self):
        from gui.timeline_strip import uptime_pct
        # Two overlapping intervals 10-20s and 15-30s = 20s union of 60s
        self.strip.set_timeline(MINUTE, _sample())
        self.assertEqual(self.strip._row_info["Major Force"]["uptime_pct"], 33)
        # Vulnerability covers 5-60s = 55/60
        self.assertEqual(
            self.strip._row_info["Major Vulnerability"]["uptime_pct"], 92)
        # Direct function checks
        self.assertEqual(uptime_pct([], 60_000), 0)
        self.assertEqual(uptime_pct(
            [{"start_ms": 0, "end_ms": 60_000}], 60_000), 100)

    def test_sparse_receivers_are_marked(self):
        def on(receivers, scope="group", **more):
            self.strip.set_timeline(MINUTE, [_item("X", [
                {"start_ms": 0, "end_ms": 10_000, "source": "@h", "target": f"@p{i}"} for i in range(receivers)],
                scope, shown=True, **more)])
            return self.strip._row_info["X"]["sparse"]

        # A group buff on one or two people is drawn hatched, on more solid,
        # whatever the rule is called (issue #423)
        self.assertEqual([on(n) for n in (1, 2, 3, 4)], [True, True, False, False])
        self.assertTrue(on(2, kind="each"))
        # One receiver is the normal case on the boss and on the player
        # themself, a stacking bar's height is its count, and an expected
        # buff that never came has nothing to hatch
        self.assertFalse(on(1, "boss") or on(1, "self") or on(1, "pets") or on(1, kind="stacks") or on(0))

    def test_a_group_buff_is_hatched_only_when_it_missed_a_player(self):
        """Issue #499: with the fight's players known, a group buff is
        hatched when it reached fewer of them than were in the fight, and
        no more than two; companions count in neither number."""
        def on(players, *receivers):
            self.strip.set_timeline(MINUTE, [_item("X", [
                {"start_ms": 0, "end_ms": 10_000, "source": "@h", "target": who} for who in receivers],
                "group", shown=True)], players=players)
            return self.strip._row_info["X"]["sparse"]

        solo, duo, trio = {"@a"}, {"@a", "@b"}, {"@a", "@b", "@c"}
        # On everyone in a solo or duo fight: solid
        self.assertFalse(on(solo, "@a"))
        self.assertFalse(on(duo, "@a", "@b"))
        # One or two short of the group: hatched
        self.assertTrue(on(duo, "@a"))
        self.assertTrue(on(trio, "@a", "@b"))
        # Three players reached is never hatched, however big the group
        self.assertFalse(on(trio | {"@d"}, "@a", "@b", "@c"))
        # A companion (a unit the strip knows by no player's name) is not
        # a player: it neither fills the count nor makes a solid row
        self.assertFalse(on(solo, "@a", "unit 77"))
        self.assertTrue(on(duo, "@a", "unit 77"))
        self.assertTrue(on(duo, "unit 77"))  # on a companion alone
        # Nothing up: nothing to hatch
        self.assertFalse(on(duo))
        # What the pop-up says of it
        on(trio, "@a", "unit 77")
        self.assertIn("Hatched: reached only 1 of the 3 players in the fight", self.strip.summary_html("X"))
        on(duo, "unit 77")
        self.assertIn("Hatched: reached none of the 2 players in the fight", self.strip.summary_html("X"))
        on(solo, "unit 77")
        self.assertIn("Hatched: did not reach the one player in the fight", self.strip.summary_html("X"))

    def test_players_in_fight_is_the_group_of_the_roster(self):
        """The roster's players marked 'group' (the engine's group_there),
        one name once; the zone's other players are not in it."""
        from gui.timeline_strip import players_in_fight
        roster = [{"name": "@a", "group": True}, {"name": "@a", "group": True}, {"name": "@b", "group": True},
                  {"name": "@stranger", "group": False}, {"name": "", "group": True}]
        self.assertEqual(players_in_fight(roster), {"@a", "@b"})
        self.assertIsNone(players_in_fight(None))
        # A roster saved before the mark: not known
        self.assertIsNone(players_in_fight([{"name": "@a"}, {"name": "@b"}]))
        # One unnamed player is one; several not lettered are a number not
        # known, and the strip hatches as it did without players
        anon = {"name": "anon", "group": True}
        self.assertEqual(players_in_fight(roster + [anon]), {"@a", "@b", "anon"})
        self.assertIsNone(players_in_fight(roster + [anon, anon]))
        # A stranger named anon as well: a buff on them would read as on
        # the member, so the number is not known (second review of #501)
        self.assertIsNone(players_in_fight(roster + [anon, {"name": "anon", "group": False}]))
        # Named strangers are not the group's and do not count
        self.assertEqual(players_in_fight(roster + [anon]), {"@a", "@b", "anon"})

    def test_merged_spans(self):
        from gui.timeline_strip import merged_spans
        self.assertEqual(merged_spans([]), [])
        self.assertEqual(merged_spans([{"start_ms": 20, "end_ms": 30}, {"start_ms": 0, "end_ms": 10}]),
                         [(0, 10), (20, 30)])
        # Abutting and overlapping spans are joined
        self.assertEqual(merged_spans([{"start_ms": 0, "end_ms": 10}, {"start_ms": 10, "end_ms": 20},
                                       {"start_ms": 15, "end_ms": 30}, {"start_ms": 40, "end_ms": 50}]),
                         [(0, 30), (40, 50)])

    def test_a_sparse_row_is_hatched_without_gaps(self):
        """Issue #45: a buff that reached one or two people is an unbroken,
        cross-hatched span, not the dotted line that read like a buff
        flickering at half uptime; a buff on the whole group is solid."""
        from PySide6.QtGui import QImage

        from gui.timeline_strip import ROW_HEIGHT
        self.strip.set_timeline(MINUTE, [*_sample(), _item("Major Courage", [
            {"start_ms": 10_000, "end_ms": 30_000, "source": "@h", "target": f"@p{i}"}
            for i in range(4)])])
        self.strip.resize(600, self.strip.sizeHint().height())
        self.strip.show()
        image = self.strip.grab().toImage().convertToFormat(QImage.Format_ARGB32)

        def coloured(effect, x):
            rect = self.strip._row_rect(self.strip._rows.index(effect))
            rgb = self.strip.row_color(effect).rgb()
            return sum(1 for y in range(int(rect.top()), int(rect.top()) + ROW_HEIGHT)
                       if image.pixel(x, y) == rgb)

        # Force (two receivers, up 10-30s as a union): every column of the
        # span carries the colour and none is solid; Courage (four
        # receivers, the same span) is solid; outside the span, nothing
        x_from = int(self.strip._x_for_ms(10_000)) + 1
        x_to = int(self.strip._x_for_ms(30_000)) - 1
        force = [coloured("Major Force", x) for x in range(x_from, x_to + 1)]
        self.assertTrue(all(1 <= n < ROW_HEIGHT for n in force), force)
        self.assertTrue(all(coloured("Major Courage", x) == ROW_HEIGHT
                            for x in range(x_from, x_to + 1)))
        self.assertEqual(coloured("Major Force", int(self.strip._x_for_ms(40_000))), 0)

    def test_abutting_and_overlapping_sparse_spans_hatch_as_one(self):
        """The union of a sparse row's intervals is painted, so two spans
        that meet or overlap look exactly like the one span they cover: no
        seam, and no darker patch where the translucent base would double."""
        from PySide6.QtGui import QImage

        def rendered(intervals):
            self.strip.set_timeline(MINUTE, [_item("Major Force", intervals)])
            self.strip.resize(600, self.strip.sizeHint().height())
            self.strip.show()
            return self.strip.grab().toImage().convertToFormat(QImage.Format_ARGB32)

        one = rendered([{"start_ms": 10_000, "end_ms": 30_000, "source": "@a", "target": "@r1"}])
        two = rendered([{"start_ms": 10_000, "end_ms": 20_000, "source": "@a", "target": "@r1"},
                        {"start_ms": 20_000, "end_ms": 30_000, "source": "@a", "target": "@r2"}])
        lapped = rendered([{"start_ms": 10_000, "end_ms": 25_000, "source": "@a", "target": "@r1"},
                           {"start_ms": 15_000, "end_ms": 30_000, "source": "@b", "target": "@r2"}])
        self.assertEqual(two, one)
        self.assertEqual(lapped, one)

    def test_paint_smoke(self):
        from PySide6.QtGui import QPixmap
        self.strip.set_timeline(MINUTE, _sample())
        self.strip.show()
        pixmap = QPixmap(self.strip.size())
        self.strip.render(pixmap)  # exercises paintEvent without a screen

    def test_hover_hit_testing_lists_overlapping_intervals(self):
        """Spec scenario: hovering a segment lists all overlapping intervals."""
        from PySide6.QtCore import QPoint
        self.strip.set_timeline(MINUTE, _sample())
        self.strip.show()
        row_rect = self.strip._row_rect(0)  # Major Force row
        # 18s into a 60s fight: both Force intervals are active
        x = self.strip._x_for_ms(18_000)
        pos = QPoint(int(x), int(row_rect.center().y()))
        found = self.strip._intervals_at(pos)
        self.assertIsNotNone(found)
        effect, ms, hits = found
        self.assertEqual(effect, "Major Force")
        self.assertEqual(len(hits), 2)
        sources = {h["source"] for h in hits}
        self.assertEqual(sources, {"@caster", "@other"})

    def test_hover_outside_intervals_finds_none(self):
        from PySide6.QtCore import QPoint
        self.strip.set_timeline(MINUTE, _sample())
        self.strip.show()
        row_rect = self.strip._row_rect(0)
        x = self.strip._x_for_ms(55_000)  # after both Force intervals
        found = self.strip._intervals_at(
            QPoint(int(x), int(row_rect.center().y())))
        effect, ms, hits = found
        self.assertEqual(hits, [])

    def test_the_armour_row_is_last_drawn_by_height_with_its_own_hover_and_summary(self):
        """Issue #55: the target's armour less the group's debuffs, by height."""
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QToolTip
        from gui.timeline_strip import LABEL_WIDTH
        armour = {"name": "Armour", "estimate": 27300, "label": "Armour 27,300 · 15,000",
                  "scope": "boss", "stacks_max": 27300, "game_cap": 25000, "average_left": 15000,
                  "lowest_left": 0, "no_debuff_pct": 33, "target": "Balorgh",
                  "explain": "A solo dungeon's bosses have 27,300 armour.", "intervals": [
                      {"start_ms": 0, "end_ms": 20_000, "stacks": 27300, "debuff_pen": 0,
                       "debuffs": "", "target": "Balorgh", "source": ""},
                      {"start_ms": 20_000, "end_ms": 40_000, "stacks": 18378, "debuff_pen": 8922,
                       "debuffs": "Major Breach, Minor Breach", "target": "Balorgh", "source": ""},
                      {"start_ms": 40_000, "end_ms": 60_000, "stacks": 0, "debuff_pen": 30000,
                       "debuffs": "Major Breach, Crusher", "target": "Balorgh", "source": ""}]}
        tracked = [{"name": "OB", "kind": "uptime", "scope": "boss", "text": "OB:17%",
                    "uptime_pct": 16.7, "max_stacks": 0, "intervals": [
                        {"start_ms": 30_000, "end_ms": 40_000, "stacks": 1, "target": "Test Boss"}]}]
        self.strip.set_timeline(MINUTE, _sample() + tracked, armour)
        # Last of all, under the debuff rows, with the row's own colour
        self.assertEqual(self.strip._rows, ["Major Force", "Major Vulnerability", "OB", "Armour"])
        info = self.strip._row_info["Armour"]
        self.assertEqual((info["scope"], info["stacks_max"], info["zero_level"]), ("boss", 27300, True))
        self.assertEqual(self.strip.row_color("Armour"), self.strip.armour_color())
        self.strip.show()
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(3)
        color = self.strip.row_color("Armour").rgb()

        def filled(ms):
            x = int(self.strip._x_for_ms(ms))
            return sum(1 for y in range(int(rect.top()), int(rect.bottom()) + 1)
                       if image.pixel(x, y) == color)

        full, part, none = filled(10_000), filled(30_000), filled(50_000)
        self.assertEqual(full, int(rect.height()))
        self.assertTrue(2 <= part < full, (part, full))
        self.assertLessEqual(none, 1)  # no armour left: a hairline at most
        # Hover on the bar: the armour left at that moment and the debuffs
        pos = QPoint(int(self.strip._x_for_ms(30_000)), int(rect.center().y()))
        self.assertTrue(self.strip.event(QHelpEvent(QEvent.ToolTip, pos, self.strip.mapToGlobal(pos))))
        text = QToolTip.text()
        self.assertIn("18,378 of 27,300 left", text)
        self.assertIn("Major Breach, Minor Breach", text)
        self.assertIn("8,922 off", text)
        # Hover on the label: the whole label and where the estimate comes from
        pos = QPoint(int(LABEL_WIDTH / 2), int(rect.center().y()))
        self.assertTrue(self.strip.event(QHelpEvent(QEvent.ToolTip, pos, self.strip.mapToGlobal(pos))))
        text = QToolTip.text()
        self.assertIn("Armour 27,300 · 15,000", text)
        self.assertIn("solo dungeon's bosses", text)
        # The click summary is the row's own
        html = self.strip.summary_html("Armour")
        self.assertIn("15,000 armour left on average", html)
        self.assertIn("0 at the lowest", html)
        self.assertIn("33% of the fight", html)
        self.assertIn("Balorgh", html)
        # Without the series there is no row
        self.strip.set_timeline(MINUTE, _sample() + tracked, None)
        self.assertNotIn("Armour", self.strip._rows)
        self.strip.set_timeline(MINUTE, _sample() + tracked, dict(armour, intervals=[]))
        self.assertNotIn("Armour", self.strip._rows)

    CRIT = {"name": "Crit damage", "label": "Crit damage +41%", "scope": "boss", "stacks_max": 75,
            "window": [[20_000, 30_000], [45_000, 55_000]], "window_ms": [20_000, 55_000], "drawn_ms": 20_000,
            "average": 41.4, "highest": 86, "weighted": 45.5,
            "sources": [{"name": "Major Force", "average": 12.5, "full": 20, "damage_pct": 62},
                        {"name": "Minor Brittle", "average": 10.0, "full": 10, "damage_pct": 100}],
            "at_cap_pct": 60, "raised_cap": {"cap": 155, "players": 1, "damage_pct": 25},
            "explain": "A full bar is 75 points.", "intervals": [
                {"start_ms": 20_000, "end_ms": 30_000, "stacks": 26, "parts": "Major Force 16 of 20, Minor Brittle 10",
                 "source": "", "target": ""},
                {"start_ms": 45_000, "end_ms": 50_000, "stacks": 0, "parts": "", "source": "", "target": ""},
                {"start_ms": 50_000, "end_ms": 55_000, "stacks": 86, "parts": "Major Force 20", "source": "",
                 "target": ""}]}

    def _tooltip_at(self, x, y):
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QToolTip
        pos = QPoint(int(x), int(y))
        self.assertTrue(self.strip.event(QHelpEvent(QEvent.ToolTip, pos, self.strip.mapToGlobal(pos))))
        return QToolTip.text()

    def test_the_crit_damage_row_is_drawn_by_height_above_the_armour_row(self):
        """Issue #427: the critical damage the group added, a full bar the
        way to the cap; blank where the group was not hitting the boss."""
        armour = {"name": "Armour", "label": "Armour 18,200 · 0", "scope": "boss", "stacks_max": 18200,
                  "intervals": [{"start_ms": 0, "end_ms": 60_000, "stacks": 0, "target": "Balorgh"}]}
        self.strip.set_timeline(MINUTE, _sample(), armour, crit=self.CRIT)
        self.assertEqual(self.strip._rows, ["Major Force", "Major Vulnerability", "Crit damage", "Armour"])
        self.assertIn("Crit damage +41% boss", self.strip.accessible_text())
        self.strip.show()
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(2)
        color = self.strip.row_color("Crit damage").rgb()

        def filled(ms):
            x = int(self.strip._x_for_ms(ms))
            return sum(1 for y in range(int(rect.top()), int(rect.bottom()) + 1) if image.pixel(x, y) == color)

        self.assertEqual((filled(10_000), filled(40_000), filled(58_000)), (0, 0, 0))
        self.assertTrue(2 <= filled(25_000) < rect.height(), filled(25_000))
        self.assertLessEqual(filled(47_000), 1)
        self.assertEqual(filled(52_000), int(rect.height()))  # 86 of 75 fills the bar and no more
        self.assertNotEqual(color, self.strip.row_color("Armour").rgb())
        # Without the series there is no row
        self.strip.set_timeline(MINUTE, _sample(), armour)
        self.assertNotIn("Crit damage", self.strip._rows)

    def test_the_crit_damage_and_armour_rows_are_half_as_high_again(self):
        """They sum the other rows up, and are to be seen first. The rows
        keep their gaps, and the strip and its clicks go by the heights."""
        from PySide6.QtCore import QPointF

        from gui.timeline_strip import MARGIN, ROW_GAP, ROW_HEIGHT
        armour = {"name": "Armour", "label": "Armour 18,200 · 0", "scope": "boss", "stacks_max": 18200,
                  "intervals": [{"start_ms": 0, "end_ms": 60_000, "stacks": 0, "target": "Balorgh"}]}
        self.strip.set_timeline(MINUTE, _sample(), armour, crit=self.CRIT)
        rects = [self.strip._row_rect(row) for row in range(4)]
        self.assertEqual([r.height() for r in rects], [ROW_HEIGHT, ROW_HEIGHT, 1.5 * ROW_HEIGHT, 1.5 * ROW_HEIGHT])
        self.assertEqual(rects[0].top(), MARGIN)
        self.assertEqual(rects[2].top() - rects[1].bottom(), ROW_GAP)
        self.assertEqual(rects[3].top() - rects[2].bottom(), ROW_GAP)
        self.assertEqual(self.strip._track_rect().bottom(), rects[3].bottom() + ROW_GAP)
        for y, effect in ((rects[2].top(), "Crit damage"), (rects[2].bottom(), "Crit damage"),
                          (rects[3].top(), "Armour"), (rects[3].bottom(), "Armour")):
            self.assertEqual(self.strip._row_at(QPointF(10, y)), effect)
            self.assertEqual(self.strip._label_at(QPointF(10, y))[0], self.strip._row_info[effect]["label"])
        taller = self.strip.sizeHint().height()
        # Without them the strip is as it was
        self.strip.set_timeline(MINUTE, _sample())
        self.assertEqual(taller - self.strip.sizeHint().height(), 2 * (1.5 * ROW_HEIGHT + ROW_GAP))

    def test_the_crit_damage_and_armour_labels_are_in_the_panes_own_text_colour(self):
        """The other rows' labels are fainter, and so are all scope words."""
        from PySide6.QtGui import QColor, QPalette

        from gui.timeline_strip import LABEL_WIDTH, SCOPE_WIDTH
        armour = {"name": "Armour", "label": "Armour 18,200 · 0", "scope": "boss", "stacks_max": 18200,
                  "intervals": [{"start_ms": 0, "end_ms": 60_000, "stacks": 0, "target": "Balorgh"}]}
        for text, pane in (("#000000", "#ffffff"), ("#ffffff", "#1e1e1e")):
            palette = QPalette()
            palette.setColor(QPalette.WindowText, QColor(text))
            palette.setColor(QPalette.Window, QColor(pane))
            self.strip.setPalette(palette)
            self.strip.setAutoFillBackground(True)
            self.strip.set_timeline(MINUTE, _sample(), armour, crit=self.CRIT)
            self.strip.show()
            image = self.strip.grab().toImage()

            def strongest(row, left, right):
                """How far from the pane the strongest pixel of the text is."""
                rect = self.strip._row_rect(row)
                return max(abs(image.pixelColor(x, y).lightness() - QColor(pane).lightness())
                           for x in range(left, right) for y in range(int(rect.top()), int(rect.bottom())))

            labels = [strongest(row, 0, LABEL_WIDTH - 2) for row in range(4)]
            scopes = [strongest(row, LABEL_WIDTH + 2, LABEL_WIDTH + SCOPE_WIDTH - 2) for row in range(4)]
            self.assertGreater(min(labels[2:]), 1.3 * max(labels[:2]), (pane, labels))
            self.assertGreater(min(labels[2:]), 1.3 * max(scopes), (pane, labels, scopes))

    def test_a_rule_named_as_one_of_the_two_rows_looks_like_any_other(self):
        from gui.timeline_strip import ROW_HEIGHT
        rules = [_item(name, [{"start_ms": 0, "end_ms": 1_000, "source": "a", "target": "b"}])
                 for name in ("Crit damage", "Armour")]
        self.strip.set_timeline(MINUTE, rules)
        self.assertEqual(self.strip._rows, ["Crit damage", "Armour"])
        self.assertEqual([self.strip._row_rect(row).height() for row in (0, 1)], [ROW_HEIGHT, ROW_HEIGHT])
        self.assertFalse(any(self.strip._is_sum_row(name) for name in self.strip._rows))

    def test_the_armour_rows_cap_line_goes_by_the_rows_own_height(self):
        """25,000 of 27,300: at 15 px 1.3 px under the row's top, and 5.8
        under it if it were worked out from an ordinary row's ten."""
        armour = {"name": "Armour", "label": "Armour 27,300 · 0", "scope": "boss", "stacks_max": 27300,
                  "game_cap": 25000, "intervals": [{"start_ms": 0, "end_ms": 1, "stacks": 0, "target": "Balorgh"}]}
        self.strip.set_timeline(MINUTE, _sample(), armour)
        self.strip.show()
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(self.strip._rows.index("Armour"))
        left, right = int(rect.left()) + 20, int(rect.right()) - 20

        def colours(y):
            return {image.pixel(x, y) for x in range(left, right)}

        dashed = [y - int(rect.top()) for y in range(int(rect.top()), int(rect.bottom())) if len(colours(y)) > 1]
        self.assertEqual(len(dashed), 1, dashed)
        self.assertLessEqual(dashed[0], 2)

    def test_placing_a_bar_does_not_add_up_the_rows(self):
        """Each paint places every interval twice. With the rows added up
        each time, a long trial fight took up to 4.6 times as long to draw."""
        from unittest.mock import patch
        self.strip.set_timeline(MINUTE, _sample(), crit=self.CRIT)
        with patch.object(self.strip, "_row_height", side_effect=AssertionError):
            self.assertEqual(self.strip._ms_for_x(self.strip._x_for_ms(30_000)), 30_000)

    def test_the_first_debuff_rows_height_does_not_move_the_divider(self):
        """With no debuff rule the Crit damage row is the first below it."""
        self.strip.set_timeline(MINUTE, _sample()[:1], crit=self.CRIT)
        self.assertEqual(self.strip._rows, ["Major Force", "Crit damage"])
        above, below = self.strip._row_rect(0), self.strip._row_rect(1)
        self.assertTrue(above.bottom() < self.strip._divider_y() < below.top())

    def test_the_crit_damage_rows_hover_says_what_gave_it(self):
        self.strip.set_timeline(MINUTE, _sample(), crit=self.CRIT)
        self.strip.show()
        y = self.strip._row_rect(2).center().y()

        def hover(ms):
            return self._tooltip_at(self.strip._x_for_ms(ms), y)

        self.assertIn("+26% critical damage", hover(25_000))
        self.assertIn("Major Force 16 of 20, Minor Brittle 10", hover(25_000))
        self.assertIn("nothing from the group", hover(47_000))
        self.assertIn("+86% critical damage", hover(52_000))
        self.assertIn("the group was not hitting the boss", hover(40_000))
        label = self._tooltip_at(20, y)
        self.assertIn("Crit damage +41%", label)
        self.assertIn("A full bar is 75 points", label)
        self.strip.set_timeline(MINUTE, _sample(), crit=dict(self.CRIT, scope="mobs"))
        self.assertIn("the group hit nothing", hover(40_000))

    def test_the_crit_damage_rows_summary(self):
        """The averages, what each source gave, and the share of the damage
        at the players' own caps, Above and Beyond's holders named by number."""
        self.strip.set_timeline(MINUTE, _sample(), crit=self.CRIT)
        html = self.strip.summary_html("Crit damage")
        self.assertIn("20s the group was hitting the boss", html)
        self.assertIn("+41.4% on average, +86% at the highest", html)
        self.assertIn("+45.5%", html)
        for cell in ("Major Force", "+12.5", "20", "62%", "Minor Brittle", "+10.0", "100%"):
            self.assertIn(cell, html)
        self.assertIn("60% of the damage was dealt at the player's own critical damage cap", html)
        self.assertIn("155% for the 1 player with Above and Beyond, who dealt 25% of it", html)
        self.assertNotIn("Applied by", html)
        # No Nightblade with it: the cap is everyone's. No damage known: neither line
        self.strip.set_timeline(MINUTE, _sample(), crit=dict(self.CRIT, raised_cap=None))
        self.assertNotIn("Above and Beyond", self.strip.summary_html("Crit damage"))
        self.strip.set_timeline(MINUTE, _sample(), crit=dict(
            self.CRIT, raised_cap=None, weighted=None, at_cap_pct=None, sources=[]))
        html = self.strip.summary_html("Crit damage")
        self.assertIn("+41.4% on average", html)
        self.assertNotIn("cap", html.replace("A full bar is 75 points", ""))

    def test_the_crit_damage_rows_summary_keeps_its_lines_apart_without_a_table(self):
        """The table of the sources parts the lines above it from those
        under it, and there is none when nothing gave the group any."""
        for changes, line, under in (
                ({"weighted": 0.0, "sources": []}, "does: +0.0%", "60% of the damage"),
                ({"weighted": None, "at_cap_pct": None, "sources": []}, "+86% at the highest", "<i>A full bar")):
            self.strip.set_timeline(MINUTE, _sample(), crit=dict(self.CRIT, **changes))
            self.assertIn(f"{line}<br>{under}", self.strip.summary_html("Crit damage"))

    def test_the_two_figures_pop_ups_wrap_their_explanation(self):
        """The Armour row's was one line 2,400 px long; a rule's tables keep
        their own width."""
        from PySide6.QtCore import QPoint

        from gui.text_size import scaled_px
        from gui.timeline_strip import SUMMARY_WIDTH
        long = "What the row counts and how it is weighed, said in full. " * 9
        armour = {"name": "Armour", "label": "Armour 18,200 · 0", "scope": "boss", "stacks_max": 18200, "explain": long,
                  "intervals": [{"start_ms": 0, "end_ms": 60_000, "stacks": 0, "target": "Balorgh"}]}
        self.strip.set_timeline(MINUTE, _sample(), armour, crit=dict(self.CRIT, explain=long))
        self.strip.show()
        for effect in ("Crit damage", "Armour"):
            popup = self.strip.show_summary(effect, QPoint(0, 0))
            self.assertLessEqual(popup.width(), scaled_px(SUMMARY_WIDTH) + 20, effect)
            self.assertGreaterEqual(popup.label.height(), popup.label.heightForWidth(popup.label.width()), effect)
            popup.close()
        popup = self.strip.show_summary("Major Force", QPoint(0, 0))
        self.assertFalse(popup.label.wordWrap())
        popup.close()

    def test_a_rule_named_as_the_crit_damage_row_keeps_its_row(self):
        mine = _item("Crit damage", [{"start_ms": 0, "end_ms": 60_000, "source": "@a", "target": "@b"}])
        self.strip.set_timeline(MINUTE, [mine], crit=self.CRIT)
        self.assertEqual(self.strip._rows, ["Crit damage"])
        self.assertIn("Applied by", self.strip.summary_html("Crit damage"))

    def test_the_armour_row_is_blank_outside_its_window(self):
        """Issue #64: nothing is drawn before the first hit on the target,
        the hover there says so, and the summary names the window."""
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QToolTip
        armour = {"name": "Armour", "estimate": 27300, "label": "Armour 27,300 · 9,189",
                  "scope": "boss", "stacks_max": 27300, "game_cap": 25000, "average_left": 9189,
                  "lowest_left": 0, "no_debuff_pct": 0, "target": "Balorgh",
                  "window": [[20_000, 30_000], [45_000, 55_000]], "window_ms": [20_000, 55_000],
                  "drawn_ms": 20_000, "fight_ms": 60_000, "weighted_left": 7300,
                  "explain": "A solo dungeon's bosses have 27,300 armour.", "intervals": [
                      {"start_ms": 20_000, "end_ms": 30_000, "stacks": 18378, "debuff_pen": 8922,
                       "debuffs": "Major Breach, Minor Breach", "target": "Balorgh", "source": ""},
                      {"start_ms": 45_000, "end_ms": 55_000, "stacks": 0, "debuff_pen": 30000,
                       "debuffs": "Major Breach, Crusher", "target": "Balorgh", "source": ""}]}
        self.strip.set_timeline(MINUTE, _sample(), armour)
        self.strip.show()
        info = self.strip._row_info["Armour"]
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(self.strip._rows.index("Armour"))
        color = self.strip.row_color("Armour").rgb()

        def filled(ms):
            x = int(self.strip._x_for_ms(ms))
            return sum(1 for y in range(int(rect.top()), int(rect.bottom()) + 1)
                       if image.pixel(x, y) == color)

        self.assertEqual((filled(10_000), filled(40_000), filled(58_000)), (0, 0, 0))
        self.assertGreater(filled(25_000), 1)

        # Hover on a blank: why there is nothing there
        def hover(ms):
            pos = QPoint(int(self.strip._x_for_ms(ms)), int(rect.center().y()))
            self.assertTrue(self.strip.event(QHelpEvent(QEvent.ToolTip, pos, self.strip.mapToGlobal(pos))))
            return QToolTip.text()

        self.assertIn("Balorgh not yet engaged", hover(10_000))
        self.assertIn("no hits on Balorgh for this stretch", hover(40_000))
        self.assertIn("after the last hit on Balorgh", hover(58_000))
        # The summary names the window and gives the damage-weighted figure
        html = self.strip.summary_html("Armour")
        self.assertIn("from 20s to 55s, 20s of the 1m fight", html)
        self.assertIn("0% of that time", html)
        self.assertIn("7,300 left", html)

    def test_the_pack_reading_is_paler_names_its_unit_and_has_its_own_figures(self):
        """Issue #66: the boss row's blank stretches carry the per-second
        reading on whatever the group hit, drawn paler; its hover names the
        unit and the summary gives the pack's figures beside the boss's."""
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QColor, QHelpEvent
        from PySide6.QtWidgets import QToolTip
        from gui.timeline_strip import FADED_OPACITY
        armour = {"name": "Armour", "estimate": 27300, "label": "Armour 27,300 · 9,189",
                  "scope": "boss", "stacks_max": 27300, "game_cap": 25000, "average_left": 9189,
                  "lowest_left": 0, "no_debuff_pct": 0, "target": "Balorgh",
                  "window": [[45_000, 55_000]], "window_ms": [45_000, 55_000],
                  "drawn_ms": 10_000, "fight_ms": 60_000, "weighted_left": 7300,
                  "pack_only": False, "pack_units": 3, "pack_window": [[5_000, 30_000]],
                  "pack_window_ms": [5_000, 30_000], "pack_drawn_ms": 25_000,
                  "pack_average_left": 20_000, "pack_lowest_left": 15_000, "pack_no_debuff_pct": 40,
                  "pack_weighted_left": 19_000,
                  "explain": "A solo dungeon's bosses have 27,300 armour.", "intervals": [
                      {"start_ms": 5_000, "end_ms": 20_000, "stacks": 27300, "debuff_pen": 0,
                       "debuffs": "", "target": "Wyress Strigidae", "source": "", "pack": True,
                       "unit_armour": 18200},
                      {"start_ms": 20_000, "end_ms": 30_000, "stacks": 15000, "debuff_pen": 12300,
                       "debuffs": "Major Breach, Crusher", "target": "Hagraven", "source": "", "pack": True,
                       "unit_armour": 18200},
                      {"start_ms": 45_000, "end_ms": 55_000, "stacks": 0, "debuff_pen": 30000,
                       "debuffs": "Major Breach, Crusher", "target": "Balorgh", "source": ""}]}
        self.strip.set_timeline(MINUTE, _sample(), armour)
        self.strip.show()
        info = self.strip._row_info["Armour"]
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(self.strip._rows.index("Armour"))

        def column(ms):
            x = int(self.strip._x_for_ms(ms))
            return [image.pixel(x, y) for y in range(int(rect.top()), int(rect.bottom()) + 1)]

        boss = self.strip.row_color("Armour").rgb()
        # The pack stretch is drawn, in a colour that is not the boss bar's
        pack_pixels = [p for p in column(10_000) if p != image.pixel(int(self.strip._x_for_ms(40_000)), int(rect.top()))]
        self.assertGreater(len(pack_pixels), 1)
        self.assertNotIn(boss, pack_pixels)
        self.assertEqual(sum(1 for p in column(40_000) if p == boss), 0)

        def strength(ms):
            """How far the bar at *ms* is from the track to the row's colour."""
            x, y = int(self.strip._x_for_ms(ms)), int(rect.bottom()) - 2
            bar, full = (QColor(image.pixel(x, y)), self.strip.row_color("Armour"))
            track = QColor(image.pixel(int(self.strip._x_for_ms(40_000)), y))
            return (track.red() - bar.red()) / (track.red() - full.red())

        # As pale as a boss row's time that does not count
        self.assertAlmostEqual(strength(10_000), FADED_OPACITY, delta=0.02)
        self.assertAlmostEqual(strength(25_000), FADED_OPACITY, delta=0.02)
        # But not while the group was on another boss than the row's, time
        # that the boss rows count
        self.strip.set_timeline(MINUTE, _sample(), armour, window=[[20_000, 30_000], [45_000, 55_000]])
        image = self.strip.grab().toImage()
        self.assertAlmostEqual(strength(10_000), FADED_OPACITY, delta=0.02)
        self.assertAlmostEqual(strength(25_000), 0.5, delta=0.02)
        # A bar that crosses into that time changes at its edge
        self.strip.set_timeline(MINUTE, _sample(), armour, window=[[12_000, 25_000], [45_000, 55_000]])
        image = self.strip.grab().toImage()
        for ms, expected in ((10_000, FADED_OPACITY), (15_000, 0.5), (22_000, 0.5), (28_000, FADED_OPACITY)):
            self.assertAlmostEqual(strength(ms), expected, delta=0.02, msg=ms)
        self.strip.set_timeline(MINUTE, _sample(), armour)

        def hover(ms):
            pos = QPoint(int(self.strip._x_for_ms(ms)), int(rect.center().y()))
            self.assertTrue(self.strip.event(QHelpEvent(QEvent.ToolTip, pos, self.strip.mapToGlobal(pos))))
            return QToolTip.text()

        text = hover(25_000)
        self.assertIn("15,000 of 27,300 left on Hagraven", text)
        self.assertIn("Major Breach, Crusher", text)
        self.assertIn("Read on the unit the group hit hardest that second", text)
        self.assertIn("its armour is 18,200, the row's scale the 27,300 of its target", text)
        # A blank stretch of a row with the pack reading: nothing was hit
        self.assertIn("the group hit nothing for this stretch", hover(40_000))
        html = self.strip.summary_html("Armour")
        self.assertIn("On Balorgh from 45s to 55s", html)
        self.assertIn("The paler 25s, read each second on whichever of 3 other units the group hit hardest: "
                      "20,000 left on average, 15,000 at the lowest; no armour debuff for 40% of that time. "
                      "Weighed by the damage dealt: 19,000 left", html)
        # A fight without a boss: the row is the pack reading
        trash = dict(armour, scope="mobs", pack_only=True, window=[[5_000, 30_000]],
                     window_ms=[5_000, 30_000], drawn_ms=25_000, average_left=20_000,
                     label="Armour 18,200 · 20,000", intervals=armour["intervals"][:2])
        self.strip.set_timeline(MINUTE, _sample(), trash)
        html = self.strip.summary_html("Armour")
        self.assertIn("Read each second on the unit the group hit hardest, 3 units in all, from 5s to 30s", html)
        self.assertNotIn("The paler", html)
        # With no boss reading to stand back from, it is not as pale
        image = self.strip.grab().toImage()
        self.assertAlmostEqual(strength(10_000), 0.5, delta=0.02)

    def test_pale_bars_narrower_than_a_pixel_do_not_add_up(self):
        """A second of a long pull is less than a pixel wide, and each bar at
        least one: overlapping, two at 30% would read as one at 50%."""
        from PySide6.QtGui import QColor
        from gui.timeline_strip import FADED_OPACITY
        length = 1_800_000
        intervals = [{"start_ms": ms, "end_ms": ms + 1000, "stacks": 18200 - ms // 1000 % 2, "target": "Add",
                      "pack": True} for ms in range(0, length // 2, 1000)]
        armour = {"name": "Armour", "label": "Armour 18,200", "scope": "boss", "stacks_max": 18200,
                  "pack_only": False, "intervals": intervals}
        self.strip.set_timeline(length, _sample(), armour)
        self.strip.show()
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(self.strip._rows.index("Armour"))
        self.assertLess(rect.width(), length / 1000)
        y = int(rect.center().y())
        track = QColor(image.pixel(int(self.strip._x_for_ms(length * 3 // 4)), y)).red()
        full = self.strip.row_color("Armour").red()
        reds = {QColor(image.pixel(x, y)).red() for x in range(int(rect.left()) + 2, int(rect.center().x()) - 2)}
        for red in reds:
            self.assertAlmostEqual((track - red) / (track - full), FADED_OPACITY, delta=0.02)

    def test_help_event_shows_tooltip(self):
        """QHelpEvent path end-to-end (task 2.2)."""
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QToolTip
        self.strip.set_timeline(MINUTE, _sample())
        self.strip.show()
        row_rect = self.strip._row_rect(1)  # Major Vulnerability row
        pos = QPoint(int(self.strip._x_for_ms(30_000)),
                     int(row_rect.center().y()))
        ev = QHelpEvent(QEvent.ToolTip, pos, self.strip.mapToGlobal(pos))
        handled = self.strip.event(ev)
        self.assertTrue(handled)
        text = QToolTip.text()
        self.assertIn("Major Vulnerability", text)
        self.assertIn("@caster", text)
        self.assertIn("Test Boss", text)
        self.assertIn("Click for who applied it", text)

    def test_a_click_on_a_row_opens_its_sources_and_targets(self):
        """Issue #19: a single click, label or bar, opens a transient popup."""
        from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
        from PySide6.QtTest import QTest
        from gui.timeline_strip import SummaryPopup
        self.strip.set_timeline(MINUTE, _sample())
        self.strip.show()
        y = int(self.strip._row_rect(0).center().y())  # Major Force
        self.assertEqual(self.strip._row_at(QPointF(10, y)), "Major Force")
        self.assertEqual(self.strip._row_at(QPointF(self.strip._x_for_ms(50_000), y)),
                         "Major Force")
        self.assertIsNone(self.strip._row_at(QPointF(10, self.strip.height() - 2)))
        QTest.mouseClick(self.strip, Qt.LeftButton, pos=QPoint(10, y))
        popups = self.strip.findChildren(SummaryPopup)
        self.assertEqual(len(popups), 1)
        popup = popups[0]
        self.assertTrue(popup.isVisible())
        self.assertTrue(popup.windowFlags() & Qt.Popup)
        text = popup.label.text()
        for name in ("Major Force", "@caster", "@other", "@receiver", "@receiver2"):
            self.assertIn(name, text)
        # Esc closes it, and it deletes itself
        QTest.keyClick(popup, Qt.Key_Escape)
        self.assertFalse(popup.isVisible())
        QApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertEqual(self.strip.findChildren(SummaryPopup), [])

    def test_the_popup_links_to_the_events_around_the_moment_clicked(self):
        """Issue #214: opened on a moment of a row, for a fight whose events
        were recorded, the pop-up ends in a link to that moment's events;
        the link closes it and asks for the moment. Opened on a label, or
        for a fight without events, it has no link."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtTest import QTest

        from gui.death_render import events_href
        from gui.timeline_strip import SummaryPopup
        self.strip.set_timeline(MINUTE, _sample())
        self.strip.show()
        y = int(self.strip._row_rect(0).center().y())
        x = int(self.strip._x_for_ms(50_000))
        QTest.mouseClick(self.strip, Qt.LeftButton, pos=QPoint(x, y))
        popup = self.strip.findChildren(SummaryPopup)[-1]
        self.assertNotIn("<a ", popup.label.text())   # no events recorded
        popup.close()
        self.strip.set_moment_links(True)
        QTest.mouseClick(self.strip, Qt.LeftButton, pos=QPoint(10, y))    # the label
        popup = self.strip.findChildren(SummaryPopup)[-1]
        self.assertNotIn("<a ", popup.label.text())
        popup.close()
        asked = []
        self.strip.moment_requested.connect(asked.append)
        QTest.mouseClick(self.strip, Qt.LeftButton, pos=QPoint(x, y))
        popup = self.strip.findChildren(SummaryPopup)[-1]
        ms = self.strip._ms_for_x(x)
        # The Events link every view uses (death_render), with no player
        self.assertIn(f"<a href='{events_href(ms)}'>Events around 49s</a>", popup.label.text())
        popup.label.linkActivated.emit(events_href(ms))
        self.assertEqual(asked, [ms])
        self.assertFalse(popup.isVisible())

    def test_summary_text_for_a_sparse_row_and_a_stacking_rule(self):
        tracked = [{"name": "Crux", "kind": "stacks", "scope": "self", "text": "Crux:2.0/3",
                    "uptime_pct": 66.7, "max_stacks": 3, "intervals": [
                        {"start_ms": 0, "end_ms": 20_000, "stacks": 1, "target": "@me", "source": "@me"},
                        {"start_ms": 20_000, "end_ms": 40_000, "stacks": 3, "target": "@me"}]}]
        self.strip.set_timeline(MINUTE, _sample() + tracked)
        force = self.strip.summary_html("Major Force")
        self.assertIn("Hatched: reached only 2 receivers", force)
        self.assertIn("Up 33%", force)
        # Two casters on two receivers: the grid is shown
        self.assertIn("On \\ by", force)
        crux = self.strip.summary_html("Crux")
        self.assertIn("×3", crux)
        self.assertIn("unknown source", crux)  # a span saved without a caster
        self.assertNotIn("Hatched", crux)


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestStripIsAlwaysOn(unittest.TestCase):
    """Issue #25: the strip is the only view of the rules, with no switch."""

    def test_the_old_switch_is_dropped_from_a_config_either_way(self):
        import json
        import tempfile
        from pathlib import Path
        _ensure_app()
        from app_config import AppConfig
        from gui.settings_dialog import SettingsDialog
        for old in (False, True):
            with tempfile.TemporaryDirectory() as td:
                path = Path(td) / 'config.json'
                path.write_text(json.dumps({"experimental": {"buff_timeline": old}}), encoding="utf-8")
                config = AppConfig(path=path)
                self.assertIsNone(config.get('experimental.buff_timeline'))
                dialog = SettingsDialog(config)
                self.assertFalse(hasattr(dialog, 'buff_timeline'))  # no checkbox
                dialog.apply_to_config()
                config.save()
                self.assertNotIn('experimental', json.loads(path.read_text(encoding="utf-8")))
                dialog.deleteLater()

    def test_the_strip_is_as_long_as_the_fight(self):
        from fight_history import FightHistoryEntry
        from gui.timeline_strip import fight_ms
        entry = FightHistoryEntry()
        self.assertEqual(fight_ms(entry), 0)
        # To the millisecond: 64.07 * 1000 is 64069.99...
        entry.duration_s = 64.07
        self.assertEqual(fight_ms(entry), 64_070)


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestTrackedRows(unittest.TestCase):
    """What a tracked effect's row says and how it is drawn (effect_rules)."""

    def setUp(self):
        _ensure_app()
        from gui.timeline_strip import TimelineStrip
        self.strip = TimelineStrip()
        self.strip.resize(600, 100)

    def tearDown(self):
        self.strip.deleteLater()

    def test_a_rule_that_occurred_has_a_row(self):
        tracked = [
            {"name": "Crux", "kind": "stacks", "scope": "self", "text": "Crux:2.0/3",
             "uptime_pct": 75.0, "max_stacks": 3, "intervals": [
                 {"start_ms": 0, "end_ms": 20_000, "stacks": 1, "target": "@me"},
                 {"start_ms": 20_000, "end_ms": 40_000, "stacks": 3, "target": "@me"}]},
            {"name": "Never", "kind": "uptime", "scope": "group", "text": "Never:0%", "uptime_pct": 0.0,
             "max_stacks": 0, "intervals": []},
            {"name": "OB", "kind": "uptime", "scope": "boss", "text": "OB:17%", "uptime_pct": 16.7,
             "max_stacks": 0, "intervals": [
                 {"start_ms": 30_000, "end_ms": 40_000, "stacks": 1, "target": "Test Boss"}]},
        ]
        self.strip.set_timeline(MINUTE, _sample() + tracked)
        # A rule that never occurred has no row
        self.assertEqual(self.strip._rows, ["Major Force", "Crux", "Major Vulnerability", "OB"])
        self.assertEqual(self.strip._row_info["Crux"]["label"], "Crux:2.0/3")
        self.assertEqual(self.strip._row_info["OB"]["uptime_pct"], 17)
        # Hover on a tracked row names the unit and the stacks
        found = self.strip._intervals_at(self.strip._row_rect(self.strip._rows.index("Crux")).center())
        self.assertEqual(found[0], "Crux")
        self.assertEqual([iv["stacks"] for iv in found[2]], [3])

    def test_buffs_above_debuffs_with_a_divider_between(self):
        """Issue #26: our side's effects first, the enemy's after, each in
        the order it came in, a divider only when both sides have rows."""
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from gui.timeline_strip import DIVIDER_GAP, SummaryPopup

        def rule(name, scope, units=None):
            item = {"name": name, "kind": "uptime", "scope": scope, "text": f"{name}:10%",
                    "uptime_pct": 10.0, "max_stacks": 0,
                    "intervals": [{"start_ms": 0, "end_ms": 6_000, "stacks": 1, "target": "x"}]}
            if units:
                item["units"] = units
            return item

        tracked = [*_sample(), rule("Taunt", "boss"), rule("Echoes", "group"), rule("OB", "boss"), rule("Crux", "self"),
                   rule("Alkosh", "boss", units="mobs"), rule("Pets", "pets"), rule("Hostile", "enemies")]
        self.strip.set_timeline(MINUTE, tracked)
        self.assertEqual(self.strip._rows, ["Major Force", "Echoes", "Crux", "Pets",
                                            "Major Vulnerability", "Taunt", "OB", "Alkosh", "Hostile"])
        self.assertEqual(self.strip._divider, 4)
        # The first debuff row sits a divider's height lower than a row would
        above, below = self.strip._row_rect(3), self.strip._row_rect(4)
        self.assertEqual(below.top() - above.top(), above.height() + 2 + DIVIDER_GAP)
        self.assertTrue(above.bottom() < self.strip._divider_y() < below.top())
        # A click on the first debuff row opens that row's summary
        self.strip.resize(600, self.strip.sizeHint().height())
        self.strip.show()
        QTest.mouseClick(self.strip, Qt.LeftButton, pos=below.center().toPoint())
        [popup] = self.strip.findChildren(SummaryPopup)
        self.assertIn("Major Vulnerability", popup.label.text())
        popup.close()
        self.strip.grab()  # paints the divider without error
        # One side alone: no divider, no gap
        self.strip.set_timeline(MINUTE, [rule("OB", "boss"), rule("Alkosh", "boss")])
        self.assertIsNone(self.strip._divider)
        self.assertIsNone(self.strip._divider_y())
        self.assertEqual(self.strip._row_rect(1).top() - self.strip._row_rect(0).top(),
                         self.strip._row_rect(0).height() + 2)

    def test_shown_items_get_rows_and_an_expected_absent_one_is_empty(self):
        """Issue #13: a shown item has a row, empty when its effect never
        came; an item not shown has none."""
        tracked = [
            {"name": "Lucent Echoes", "kind": "uptime", "scope": "group", "text": "Lucent Echoes:0%",
             "uptime_pct": 0.0, "max_stacks": 0, "seen": False, "expected": True, "shown": True,
             "intervals": []},
            {"name": "Alkosh", "kind": "uptime", "scope": "boss", "text": "Alkosh:0%",
             "uptime_pct": 0.0, "max_stacks": 0, "seen": False, "expected": False, "shown": False,
             "intervals": []},
        ]
        self.strip.set_timeline(MINUTE, tracked)
        self.assertEqual(self.strip._rows, ["Lucent Echoes"])
        self.assertEqual(self.strip._row_info["Lucent Echoes"]["label"], "Lucent Echoes:0%")
        self.assertIn("Not up in this fight", self.strip.summary_html("Lucent Echoes"))
        self.strip.show()
        self.strip.grab()  # an empty track paints

    def test_an_expected_row_at_zero_is_marked_missing_and_painted_red(self):
        """An expected rule whose effect never came is marked missing, so
        its label is painted red and bold; an expected rule that was up,
        and an unexpected one at 0% that is shown anyway, are not."""
        from PySide6.QtGui import QColor, QImage
        tracked = [
            {"name": "Lucent Echoes", "kind": "uptime", "scope": "group", "text": "Lucent Echoes:0%",
             "uptime_pct": 0.0, "max_stacks": 0, "seen": False, "expected": True, "shown": True,
             "intervals": []},
            {"name": "Major Courage", "kind": "uptime", "scope": "group", "text": "Major Courage:80%",
             "uptime_pct": 80.0, "max_stacks": 1, "seen": True, "expected": True, "shown": True,
             "intervals": [{"start_ms": 0, "end_ms": 48_000, "source": "@a", "target": "@b"}]},
            {"name": "Nearly", "kind": "uptime", "scope": "group", "text": "Nearly:0%",
             "uptime_pct": 0.4, "max_stacks": 1, "seen": True, "expected": True, "shown": True,
             "intervals": [{"start_ms": 0, "end_ms": 240, "source": "@a", "target": "@b"}]},
            {"name": "Alkosh", "kind": "uptime", "scope": "boss", "text": "Alkosh:0%",
             "uptime_pct": 0.0, "max_stacks": 0, "seen": False, "expected": False, "shown": True,
             "intervals": []},
        ]
        self.strip.set_timeline(MINUTE, tracked)
        self.assertTrue(self.strip._row_info["Lucent Echoes"]["missing"])
        self.assertTrue(self.strip._row_info["Nearly"]["missing"], "rounds to 0%")
        self.assertFalse(self.strip._row_info["Major Courage"]["missing"])
        self.assertFalse(self.strip._row_info["Alkosh"]["missing"], "not expected")
        # The label column of the missing row carries the red; the row that
        # was up does not
        self.strip.show()
        image = self.strip.grab().toImage().convertToFormat(QImage.Format_ARGB32)
        red = self.strip.missing_color()

        def has_red(row):
            rect = self.strip._row_rect(row)
            for y in range(int(rect.top()) - 1, int(rect.bottom()) + 2):
                for x in range(int(rect.left())):
                    if QColor(image.pixel(x, y)) == red:
                        return True
            return False

        rows = self.strip._rows
        self.assertTrue(has_red(rows.index("Lucent Echoes")))
        self.assertFalse(has_red(rows.index("Major Courage")))

    # A minute's fight with the boss away from 20 to 50 s (issue #422)
    WINDOW = [[0, 20_000], [50_000, 60_000]]
    BREACH = {"name": "Breach", "kind": "uptime", "scope": "boss", "units": "boss", "text": "Breach:83%",
              "uptime_pct": 83.3, "fight_pct": 58.3, "max_stacks": 1, "seen": True, "expected": True,
              "shown": True, "intervals": [
                  {"start_ms": 0, "end_ms": 25_000, "stacks": 1, "source": "@tank", "target": "Boss"},
                  {"start_ms": 40_000, "end_ms": 45_000, "stacks": 1, "source": "@dd", "target": "Boss"},
                  {"start_ms": 55_000, "end_ms": 60_000, "stacks": 1, "source": "@tank", "target": "Boss"}]}

    def _boss_strip(self, *tracked, window=WINDOW):
        force, vulnerability = _sample()
        # Up from 5 s to the end: 25 of the 30 s that count
        vulnerability.update(text="Major Vulnerability:83%", uptime_pct=83.3, fight_pct=91.7)
        self.strip.set_timeline(MINUTE, [force, vulnerability, *(tracked or [self.BREACH])], window=window)
        self.strip.show()

    def _hover(self, effect, ms):
        rect = self.strip._row_rect(self.strip._rows.index(effect))
        return self._hover_at(self.strip._x_for_ms(ms), rect.center().y())

    def _hover_at(self, x, y):
        from PySide6.QtCore import QEvent, QPoint
        from PySide6.QtGui import QHelpEvent
        from PySide6.QtWidgets import QToolTip
        QToolTip.hideText()
        self.strip.show()
        pos = QPoint(int(x), int(y))
        self.assertTrue(self.strip.event(QHelpEvent(QEvent.ToolTip, pos, self.strip.mapToGlobal(pos))))
        return QToolTip.text()

    def test_the_time_that_does_not_count_is_faded_on_the_boss_rows_alone(self):
        self._boss_strip()
        image = self.strip.grab().toImage()

        def pixel(effect, ms):
            rect = self.strip._row_rect(self.strip._rows.index(effect))
            return image.pixelColor(int(self.strip._x_for_ms(ms)), int(rect.center().y()))

        for effect in ("Breach", "Major Vulnerability"):
            color = self.strip.row_color(effect)
            self.assertEqual(pixel(effect, 15_000), color, effect)
            self.assertEqual(pixel(effect, 57_000), color, effect)
            # The bar is there while the boss was away, in a paler shade
            self.assertNotEqual(pixel(effect, 23_000), color, effect)
            self.assertNotEqual(pixel(effect, 23_000), pixel("Breach", 35_000), effect)
        # Where nothing was up, the empty track fades too, but not a group row's
        self.assertNotEqual(pixel("Breach", 35_000), pixel("Breach", 52_000))
        self.assertEqual(pixel("Major Force", 35_000), pixel("Major Force", 52_000))
        force = self.strip._row_rect(0).toRect()
        faded = image.copy(force)
        self._boss_strip(window=None)
        self.assertEqual(faded, self.strip.grab().toImage().copy(force))

    def test_overlapping_bars_fade_to_one_shade(self):
        """Two casters' copies at once are one bar, as in full colour: laid
        over each other at an opacity they would read as a second thing."""
        rows = []
        for name, kind, peak in (("Breach", "uptime", 1), ("Stacking", "stacks", 3)):
            rows.append(dict(self.BREACH, name=name, kind=kind, max_stacks=peak, intervals=[
                {"start_ms": 0, "end_ms": 40_000, "stacks": peak, "source": "@a", "target": "Boss"},
                {"start_ms": 30_000, "end_ms": 48_000, "stacks": peak, "source": "@b", "target": "Boss"}]))
        self._boss_strip(*rows)
        image = self.strip.grab().toImage()
        for name in ("Breach", "Stacking"):
            y = int(self.strip._row_rect(self.strip._rows.index(name)).center().y())
            shades = {image.pixel(int(self.strip._x_for_ms(ms)), y) for ms in (25_000, 35_000, 45_000)}
            self.assertEqual(len(shades), 1, name)

    def test_hovering_the_faded_time_says_why_it_does_not_count(self):
        self._boss_strip()
        why = "The group was not hitting the boss here, so this time does not count"
        up, nothing_up = self._hover("Breach", 23_000), self._hover("Breach", 35_000)
        self.assertIn("@tank → Boss", up)
        self.assertIn(why, up)
        self.assertIn("<b>Breach</b> (boss) @ 3", nothing_up)
        self.assertIn(why, nothing_up)
        self.assertNotIn(why, self._hover("Breach", 10_000))
        self.assertNotIn(why, self._hover("Major Force", 25_000))
        self.assertNotIn(why, self._hover("Breach", 52_000))  # counted, and not up
        # The track's right edge is the fight's last moment
        self.assertEqual([self.strip._faded(self.strip._row_info["Breach"], ms) for ms in (60_000, 50_000, 49_999)],
                         [False, False, True])

    def test_a_boss_rows_summary_gives_both_figures(self):
        self._boss_strip()
        html = self.strip.summary_html("Breach")
        self.assertIn("Up 83% of the 30s the group was hitting the boss", html)
        self.assertIn("58% of the whole 1m; the faded time does not count", html)
        # The casters' shares are of the same time, and everyone who cast it is there
        self.assertIn("<td>@tank</td><td align=right>&nbsp;83%</td>", html)
        self.assertIn("<td>@dd</td><td align=right>&nbsp;0%</td>", html)
        self.assertIn("Up 33% of 1m on any unit", self.strip.summary_html("Major Force"))
        # A boss hit from the pull to the end: the two are one
        self._boss_strip(dict(self.BREACH, fight_pct=83.3), window=[[0, 60_000]])
        self.assertIn("Up 58% of 1m on any unit", self.strip.summary_html("Breach"))
        # However little is left out, the row's label leaves it out too
        self._boss_strip(window=[[900, 60_000]])
        html = self.strip.summary_html("Breach")
        self.assertIn("the group was hitting the boss", html)
        self.assertIn("58% of the whole 1m; the faded time does not count", html)

    def test_a_stacking_bar_is_as_high_as_its_count_over_the_whole_fights_peak(self):
        """The item's own peak is that of the time that counts (issue #422):
        5 stacks while the boss was away stand higher than the 3 before."""
        from PySide6.QtCore import QRectF
        stacks = dict(self.BREACH, name="Stacking", kind="stacks", text="Stacking:3.0/3", max_stacks=3, intervals=[
            {"start_ms": 0, "end_ms": 20_000, "stacks": 3, "source": "@a", "target": "Boss"},
            {"start_ms": 20_000, "end_ms": 45_000, "stacks": 5, "source": "@a", "target": "Boss"}])
        away = dict(stacks, name="Away", text="Away:0", max_stacks=0, intervals=stacks["intervals"][1:])
        self._boss_strip(stacks, away)
        rect, info = QRectF(0, 0, 100, 10), self.strip._row_info
        self.assertEqual([bar.height() for bar, _pack in self.strip._bars(rect, "Stacking", info["Stacking"])], [6, 10])
        self.assertEqual([bar.height() for bar, _pack in self.strip._bars(rect, "Away", info["Away"])], [10])
        # Its summary still has the columns of a stacking rule
        self.assertIn("at peak", self.strip.summary_html("Away"))

    # The boss rule measured for each boss: one held all the time it was hit,
    # the other never
    TAUNT = {"name": "Taunt", "kind": "each", "scope": "boss", "units": "boss", "text": "Taunt:50%",
             "uptime_pct": 50.0, "fight_pct": 48.0, "max_stacks": 1, "seen": True, "expected": True,
             "shown": True, "intervals": [
                 {"start_ms": 0, "end_ms": 60_000, "stacks": 1, "source": "@tank", "target": "Boss"}]}

    def test_a_row_says_the_figure_of_its_rules_text(self):
        """Issue #422: the row and the copied text say the same. 87.46 is
        stored to the tenth, and the text was made before that."""
        for text in ("X:87%", "X:87% on 3 of 12 mobs", "X: 4%:87%"):
            for kind in ("each", "uptime"):
                self.strip.set_timeline(MINUTE, [dict(self.TAUNT, name="X", kind=kind, text=text, uptime_pct=87.5)],
                                        window=self.WINDOW)
                self.assertEqual(self.strip._row_info["X"]["uptime_pct"], 87, text)

    def test_the_summary_of_a_row_measured_for_each_boss_says_what_its_figure_is(self):
        renamed = dict(self.TAUNT, name="Held", text="Held:50%")
        self.strip.set_timeline(MINUTE, [self.TAUNT, renamed], window=self.WINDOW)
        for row in ("Taunt", "Held"):
            html = self.strip.summary_html(row)
            self.assertIn("Each boss over the time the group was hitting it, added up: 50%", html)
            self.assertIn("On any boss, as in the tables below: 100% of the 30s the group was hitting one", html)
            self.assertIn("100% of the whole 1m; the faded time does not count", html)
        # The bosses' times together are the whole fight
        self.strip.set_timeline(MINUTE, [self.TAUNT], window=[[0, 60_000]])
        html = self.strip.summary_html("Taunt")
        self.assertIn("added up: 50%", html)
        self.assertIn("On any boss, as in the tables below: 100% of 1m", html)
        # One boss: the figure is the same either way, and said once. The
        # second in which the boss dies can make a point between them
        for pct in (100.0, 99.0):
            self.strip.set_timeline(MINUTE, [dict(self.TAUNT, text=f"Taunt:{pct:.0f}%", uptime_pct=pct)],
                                    window=self.WINDOW)
            html = self.strip.summary_html("Taunt")
            self.assertIn(f"<b>Taunt:{pct:.0f}%</b> (boss)<br>Up {pct:.0f}% of the 30s the group was hitting the boss<br>",
                          html)
            self.assertNotIn("added up", html)

    def test_an_effect_up_only_while_the_boss_was_away_is_not_missing(self):
        away = dict(self.BREACH, text="Breach:0%", uptime_pct=0.0, fight_pct=8.3,
                    intervals=self.BREACH["intervals"][1:2])
        self._boss_strip(away)
        self.assertFalse(self.strip._row_info["Breach"]["missing"])
        self._boss_strip(dict(away, fight_pct=0.2))
        self.assertTrue(self.strip._row_info["Breach"]["missing"])

    def test_missing_color_follows_the_palette(self):
        """Dark red on a light pane, a lighter red on a dark one."""
        from PySide6.QtGui import QColor

        from gui.timeline_strip import MISSING_COLORS
        palette = self.strip.palette()
        palette.setColor(self.strip.backgroundRole(), QColor("#ffffff"))
        self.strip.setPalette(palette)
        self.assertEqual(self.strip.missing_color(), MISSING_COLORS[False])
        palette.setColor(self.strip.backgroundRole(), QColor("#202020"))
        self.strip.setPalette(palette)
        self.assertEqual(self.strip.missing_color(), MISSING_COLORS[True])

    def test_a_dots_rule_is_drawn_against_five_with_zero_a_level(self):
        tracked = [{"name": "Zen", "kind": "dots", "scope": "boss", "text": "Zen:2.5/5",
                    "uptime_pct": 100.0, "max_stacks": 5, "shown": True, "intervals": [
                        {"start_ms": 0, "end_ms": 30_000, "stacks": 0, "target": "Boss", "source": "@a"},
                        {"start_ms": 30_000, "end_ms": 60_000, "stacks": 5, "target": "Boss", "source": "@a"}]}]
        self.strip.set_timeline(MINUTE, tracked)
        self.assertEqual(self.strip._row_info["Zen"]["stacks_max"], 5)
        self.strip.show()
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(0)
        color = self.strip.row_color("Zen").rgb()

        def filled(ms):
            x = int(self.strip._x_for_ms(ms))
            return sum(1 for y in range(int(rect.top()), int(rect.bottom()) + 1)
                       if image.pixel(x, y) == color)

        self.assertEqual(filled(45_000), int(rect.height()))
        self.assertLessEqual(filled(15_000), 1)  # zero DoTs: a hairline at most
        from PySide6.QtCore import QPoint
        found = self.strip._intervals_at(QPoint(int(self.strip._x_for_ms(15_000)), int(rect.center().y())))
        self.assertEqual([iv["stacks"] for iv in found[2]], [0])

    def test_a_stacking_rule_is_drawn_by_height(self):
        tracked = [{"name": "Crux", "kind": "stacks", "text": "Crux:2.0/3", "uptime_pct": 100.0,
                    "max_stacks": 3, "intervals": [
                        {"start_ms": 0, "end_ms": 30_000, "stacks": 1, "target": "@me"},
                        {"start_ms": 30_000, "end_ms": 60_000, "stacks": 3, "target": "@me"}]}]
        self.strip.set_timeline(MINUTE, _sample() + tracked)
        self.strip.show()
        image = self.strip.grab().toImage()
        rect = self.strip._row_rect(self.strip._rows.index("Crux"))
        color = self.strip.row_color("Crux").rgb()

        def filled_height(ms):
            x = int(self.strip._x_for_ms(ms))
            return sum(1 for y in range(int(rect.top()), int(rect.bottom()) + 1)
                       if image.pixel(x, y) == color)

        one, three = filled_height(15_000), filled_height(45_000)
        self.assertEqual(three, int(rect.height()))
        self.assertTrue(2 <= one <= three // 2, (one, three))

    def _share_item(self, **more):
        """Powerful Assault in a group of four over a minute: on one of them
        from 10 s, on three from 20 s, on all four from 30 to 40 s."""
        up = [{"start_ms": start, "end_ms": 40_000, "source": "@tank", "target": who}
              for who, start in (("@a", 10_000), ("@b", 20_000), ("@c", 20_000), ("@d", 30_000))]
        item = _item("Powerful Assault", up, kind="each", text="Powerful Assault:33% of group", players=4,
                     reached=4, counts=[[10_000, 20_000, 1], [20_000, 30_000, 3], [30_000, 40_000, 4]])
        return {**item, "uptime_pct": 33.3, **more}

    def test_a_share_of_the_group_is_drawn_by_height(self):
        """Issue #652: the bar is as high as the part of the group that has
        the buff, a full one is everyone, and the row is never hatched."""
        self.strip.set_timeline(MINUTE, [self._share_item()], players={"@a", "@b", "@c", "@d"})
        info = self.strip._row_info["Powerful Assault"]
        self.assertFalse(info["sparse"])
        rect = self.strip._row_rect(0)
        bars = [bar for bar, _pack in self.strip._bars(rect, "Powerful Assault", info)]
        self.assertEqual([round(bar.height() / rect.height(), 2) for bar in bars], [0.25, 0.75, 1.0])
        self.assertEqual([round(self.strip._ms_for_x(bar.left()), -3) for bar in bars], [10_000, 20_000, 30_000])
        self.assertTrue(all(abs(bar.bottom() - rect.bottom()) < 0.01 for bar in bars))
        # On two of twelve: solid, where a rule on anyone is hatched
        two = self._share_item(players=12, counts=[[0, 40_000, 2]])
        two["intervals"] = two["intervals"][:2]
        self.strip.set_timeline(MINUTE, [two, _item("Major Courage", two["intervals"])])
        self.assertEqual([self.strip._row_info[name]["sparse"] for name in self.strip.rows], [False, True])
        # One player is still to be seen
        self.strip.set_timeline(MINUTE, [self._share_item(players=24, counts=[[0, 40_000, 1]])])
        [(bar, _pack)] = self.strip._bars(rect, "Powerful Assault", self.strip._row_info["Powerful Assault"])
        self.assertEqual(bar.height(), 2.0)

    def test_a_share_of_the_group_says_so_in_its_label(self):
        """'PA:33%' and beside it 'of group', where a rule on anyone has
        'group'; the whole of it for a hover and a screen reader."""
        from PySide6.QtGui import QFontMetrics
        self.strip.set_timeline(MINUTE, [self._share_item(), _item("Major Courage", _sample()[0]["intervals"])])
        info = self.strip._row_info["Powerful Assault"]
        self.assertEqual((info["uptime_pct"], info["scope"], info["word"]), (33, "group", "of group"))
        self.assertEqual(self.strip._row_info["Major Courage"]["word"], "group")
        metrics = QFontMetrics(self.strip._label_font())
        self.assertEqual(self.strip._painted_label("Powerful Assault", info, metrics), "PA:33%")
        # Under a narrow chart there is no column for the words: in the label
        with mock.patch.object(self.strip, "_columns", return_value=(400, 0)):
            self.assertEqual(self.strip._painted_label("Powerful Assault", info, metrics), "PA:33% of group")
        self.assertEqual(self.strip.accessible_text(),
                         "Powerful Assault:33% of group\nMajor Courage:33% group")
        label = self._hover_at(20, self.strip._row_rect(0).center().y())
        self.assertIn("<b>Powerful Assault:33% of group</b>", label)
        self.assertNotIn("(", label.split("<br>")[0])
        # What it is of, and what the row read before it was a share
        self.assertIn("On average over the fight; on anyone for 50% of it", label)

    def test_a_share_of_the_group_says_how_many_at_the_moment_hovered(self):
        self.strip.set_timeline(MINUTE, [self._share_item()])
        y = self.strip._row_rect(0).center().y()
        text = self._hover_at(self.strip._x_for_ms(25_000), y)
        self.assertIn("3 of 4 players", text)
        self.assertIn("33% on average", text)
        self.assertNotIn("uptime", text)
        self.assertEqual(text.count("@tank"), 3)
        self.assertIn("1 of 4 players", self._hover_at(self.strip._x_for_ms(15_000), y))

    def test_a_share_of_the_group_names_as_many_as_it_counts(self):
        """The buff goes from one player to another at the 30th second: at
        that moment one has it, and the hover names that one."""
        item = self._share_item(counts=[[10_000, 50_000, 1]], reached=2)
        item["intervals"] = [dict(item["intervals"][0], start_ms=start, end_ms=end, target=who)
                             for who, start, end in (("@a", 10_000, 30_000), ("@b", 30_000, 50_000))]
        self.strip.set_timeline(MINUTE, [item])
        with mock.patch.object(self.strip, "_ms_for_x", return_value=30_000):
            text = self._hover_at(self.strip._x_for_ms(30_000), self.strip._row_rect(0).center().y())
        self.assertIn("1 of 4 players", text)
        self.assertNotIn("@a", text)
        self.assertIn("@b", text)
        # One that lasts to the fight's end is there at its last moment
        item["counts"], item["intervals"] = [[10_000, MINUTE, 1]], [dict(item["intervals"][0], end_ms=MINUTE)]
        self.strip.set_timeline(MINUTE, [item])
        with mock.patch.object(self.strip, "_ms_for_x", return_value=MINUTE):
            text = self._hover_at(self.strip._x_for_ms(MINUTE) - 1, self.strip._row_rect(0).center().y())
        self.assertIn("1 of 4 players", text)
        self.assertIn("@a", text)

    def test_a_share_of_the_group_bridges_a_refresh_wherever_it_says_how_long(self):
        """Two casters' buffs a refresh apart are one bar, 100% of the
        group, so they are on anyone for 100% too: the row, its label and the
        pop-up go by the same steps."""
        item = self._share_item(counts=[[0, 5000, 2]], players=2, reached=2, uptime_pct=100.0,
                                text="Powerful Assault:100% of group")
        item["intervals"] = [{"start_ms": start, "end_ms": end, "source": by, "target": who}
                             for who in ("@a", "@b") for by, start, end in (("@one", 0, 2480), ("@two", 2520, 5000))]
        self.strip.set_timeline(5000, [item])
        self.assertIn("On anyone 100% of the time", self.strip.summary_html("Powerful Assault"))
        self.assertIn("on anyone for 100% of it", self._hover_at(20, self.strip._row_rect(0).center().y()))

    def test_the_summary_of_a_share_of_the_group_gives_both_figures(self):
        """The share it reads, how long anyone had it, and how many ever did."""
        self.strip.set_timeline(MINUTE, [self._share_item()])
        html = self.strip.summary_html("Powerful Assault")
        self.assertIn("On 33% of the 4 players on average over the 1m", html)
        self.assertIn("On anyone 50% of the time; it reached all 4", html)
        self.assertNotIn("Hatched", html)
        self.assertIn("<th align=right>&nbsp;uptime</th>", html)
        self.assertNotIn("peak", html)
        self.strip.set_timeline(MINUTE, [self._share_item(players=12, reached=7)])
        self.assertIn("it reached 7 of the 12", self.strip.summary_html("Powerful Assault"))

    def test_a_small_share_of_the_group_is_not_missing(self):
        """An expected row is red when nobody had the buff, not when the part
        of the group that did rounds to 0%."""
        small = self._share_item(players=12, uptime_pct=0.3, text="Major Slayer:0% of group", name="Major Slayer",
                                 expected=True, counts=[[10_000, 12_000, 1]])
        self.strip.set_timeline(MINUTE, [small])
        self.assertFalse(self.strip._row_info["Major Slayer"]["missing"])
        self.strip.set_timeline(MINUTE, [dict(small, intervals=[], counts=[], shown=True, seen=False)])
        self.assertTrue(self.strip._row_info["Major Slayer"]["missing"])
        self.assertIn("expected but not up", self.strip.accessible_text())
        self.assertIn("Not up in this fight", self.strip.summary_html("Major Slayer"))

    def test_no_fight_no_rows(self):
        tracked = [{"name": "OB", "kind": "uptime", "text": "OB:17%", "uptime_pct": 16.7,
                    "max_stacks": 0, "intervals": [{"start_ms": 0, "end_ms": 10, "stacks": 1, "target": "x"}]}]
        self.strip.set_timeline(None, tracked)
        self.assertEqual(self.strip._rows, [])
        self.strip.set_timeline(MINUTE, tracked)
        self.assertEqual(self.strip._rows, ["OB"])

    def test_every_row_names_whose_effect_it_is(self):
        from gui.timeline_strip import LABEL_WIDTH, SCOPE_WIDTH
        tracked = [{"name": "Crux", "kind": "stacks", "scope": "self", "text": "Crux:2.0/3",
                    "uptime_pct": 75.0, "max_stacks": 3,
                    "intervals": [{"start_ms": 0, "end_ms": 20_000, "stacks": 1, "target": "@me"}]},
                   # A boss rule measured on the pack of a fight without a boss
                   {"name": "Alkosh", "kind": "uptime", "scope": "boss", "units": "mobs",
                    "text": "Alkosh:17% on 3 of 7 mobs", "uptime_pct": 16.7, "max_stacks": 0,
                    "intervals": [{"start_ms": 0, "end_ms": 10_000, "stacks": 1, "target": "Deckhand"}]}]
        self.strip.set_timeline(MINUTE, _sample() + tracked)
        scopes = {row: self.strip._row_info[row]["scope"] for row in self.strip._rows}
        self.assertEqual(scopes, {"Major Force": "group", "Major Vulnerability": "boss",
                                  "Crux": "self", "Alkosh": "mobs"})
        # The scope column sits between the label and the track
        self.assertEqual(self.strip._track_rect().left(), LABEL_WIDTH + SCOPE_WIDTH)
        self.strip.show()
        self.strip.grab()  # paints the scope words without error

    def test_a_label_that_does_not_fit_is_cut_and_shown_whole_on_hover(self):
        from PySide6.QtCore import QPointF
        from PySide6.QtGui import QFontMetrics
        from gui.timeline_strip import LABEL_WIDTH, SCOPE_WIDTH
        text = "Off-Balance:11% on 2 of 11 mobs"
        tracked = [{"name": "Off-Balance", "kind": "uptime", "scope": "boss", "units": "mobs",
                    "text": text, "uptime_pct": 11.0, "max_stacks": 0,
                    "intervals": [{"start_ms": 0, "end_ms": 5_000, "stacks": 1, "target": "Reaver"}]}]
        self.strip.set_timeline(MINUTE, _sample() + tracked)
        row = self.strip._rows.index("Off-Balance")
        info = self.strip._row_info["Off-Balance"]
        metrics = QFontMetrics(self.strip._label_font())  # the font the labels are painted in
        painted = self.strip._painted_label("Off-Balance", info, metrics)
        self.assertTrue(painted.endswith("…") and len(painted) < len(text), painted)
        self.assertTrue(painted.startswith("Off-Bal"), painted)
        # Hovering the label, or the scope word beside it, gives the whole text
        y = self.strip._row_rect(row).center().y()
        self.assertEqual(self.strip._label_at(QPointF(LABEL_WIDTH / 2, y)), (text, "mobs"))
        self.assertEqual(self.strip._label_at(QPointF(LABEL_WIDTH + 5, y)), (text, "mobs"))
        self.assertIsNone(self.strip._label_at(QPointF(LABEL_WIDTH + SCOPE_WIDTH + 5, y)))
        # The effects everyone knows by a short name are drawn by it, and hover as the whole
        force = self.strip._row_info["Major Force"]
        self.assertEqual(self.strip._painted_label("Major Force", force, metrics), "M.Force:33%")
        self.assertEqual(self.strip._label_at(QPointF(LABEL_WIDTH / 2, self.strip._row_rect(0).center().y())),
                         ("Major Force:33%", "group"))


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestInTheMainWindow(unittest.TestCase):

    def test_a_groups_fight_has_the_crit_damage_row_with_the_settings_stars(self):
        """Issue #427: the fight's series, its players' figures and the stars
        Settings assumes all reach the row."""
        import tempfile
        from pathlib import Path

        from build_session import SESSION, fights

        from app_config import AppConfig
        from gui.main_window import MainWindow
        from pen_crit import crit_row
        _ensure_app()
        with tempfile.TemporaryDirectory() as tmp:
            config = AppConfig(path=Path(tmp) / "config.json")
            config.set("log_path", str(Path(tmp) / "Encounter.log"))
            config.set("update.check_enabled", False)
            config.set("pen_crit.backstabber", True)
            win = MainWindow(config)
            win.worker_thread.quit()
            win.worker_thread.wait(3000)
            try:
                entry = fights(list(SESSION))[0]
                # Players near enough to the cap that the star decides it
                for player in entry.players:
                    player["pen_crit"]["static_crit"] = [65.0, 65.0]
                win._on_fight_completed(entry)
                strip = win.timeline_strip
                self.assertEqual(strip._rows[-2:], ["Crit damage", "Armour"])
                shown = strip._row_info["Crit damage"]["crit"]
                self.assertEqual(shown, crit_row(entry.pen_crit, entry.players, config.get("pen_crit")))
                self.assertEqual(shown["at_cap_pct"], 100)
                self.assertEqual(crit_row(entry.pen_crit, entry.players, {})["at_cap_pct"], 0)
            finally:
                win.close()


if __name__ == '__main__':
    unittest.main()
