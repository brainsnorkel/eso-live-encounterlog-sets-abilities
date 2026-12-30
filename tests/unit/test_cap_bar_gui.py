#!/usr/bin/env python3
"""The stacked bar of the Pen and crit tab (gui.cap_bar, issue #367),
offscreen: the slices a page links, the pixels of the picture, its colours
by the measures of issue #77, and the words behind it."""

import copy
import os
import re
import unittest
from itertools import pairwise

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests.unit import colour_measure
from tests.unit.test_gui import HAVE_QT, _ensure_app

# Short and over in one fight: on average past the cap, and under it for a
# part of the damage (an Orphic Shattered Shard pull's figures)
PEN = {"cap": 18200, "effective": 17183.0, "average": 20099.0, "segments": [
    {"name": "Own", "group": "own", "value": 6426.0,
     "parts": [("The Lover", 4239, False), ("Tzogvin's Warband 4 pieces", 1487, False), ("Piercing", 700, True)]},
    {"name": "Exploitation", "group": "buff", "value": 2404.0, "full": 2974, "uptime_pct": 35,
     "damage_pct": 81, "via": "", "casters": []},
    {"name": "Major Breach", "group": "debuff", "value": 5136.0, "full": 5948, "uptime_pct": 88,
     "damage_pct": 86, "via": "", "casters": [{"name": "@tank", "pct": 79, "via": "", "value": None},
                                              {"name": "@me", "pct": 7, "via": "Tremorscale", "value": None}]},
    {"name": "Minor Breach", "group": "debuff", "value": 2900.0, "full": 2974, "uptime_pct": 82,
     "damage_pct": 97, "via": "", "casters": []},
    {"name": "Crusher", "group": "debuff", "value": 1500.0, "full": 2108, "uptime_pct": 54,
     "damage_pct": 71, "via": "", "casters": []},
    {"name": "Tremorscale", "group": "debuff", "value": 1733.0, "full": 2640, "uptime_pct": 63,
     "damage_pct": 66, "via": "", "casters": []}]}
# Short all fight
CRIT = {"cap": 125, "effective": 86.2, "average": 86.2, "segments": [
    {"name": "Base", "group": "base", "value": 50},
    {"name": "Major Force", "group": "buff", "value": 20.0, "full": 20, "uptime_pct": 68,
     "damage_pct": 100, "via": "", "casters": []},
    {"name": "Minor Force", "group": "buff", "value": 6.4, "full": 10, "uptime_pct": 100,
     "damage_pct": 64, "via": "Velothi Ur-Mage's Amulet at all times", "casters": []},
    {"name": "Minor Brittle", "group": "debuff", "value": 9.8, "full": 10, "uptime_pct": 44,
     "damage_pct": 98, "via": "", "casters": []}]}


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class CapBarTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from PySide6.QtGui import QFont
        self.font = QFont()
        self.font.setPointSizeF(9.0)

    def _bar(self, figures=None, key="pen", width=700, dark=False, names=None, base_pt=9.0, on="boss"):
        from gui.cap_bar import CapBar
        return CapBar(key, copy.deepcopy(figures or (PEN if key == "pen" else CRIT)), width, dark,
                      base_pt, on=on, names=names)

    def _whole(self, bar, dpr=1.0, font=None):
        """The picture as the page shows it: the slices side by side."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage, QPainter
        parts = [bar.image(i, font or self.font, dpr) for i in range(len(bar.slices))]
        whole = QImage(sum(p.width() for p in parts), parts[0].height(), QImage.Format_ARGB32_Premultiplied)
        whole.fill(Qt.transparent)
        painter = QPainter(whole)
        x = 0
        for part in parts:
            part.setDevicePixelRatio(1.0)
            painter.drawImage(x, 0, part)
            x += part.width()
        painter.end()
        return whole

    def _row(self, bar, dpr=1.0):
        """The colours along the bar, near its bottom edge, under the text."""
        whole = self._whole(bar, dpr)
        _top, bottom = bar.band(self.font)
        y = int((bottom - 2) * dpr)
        return [whole.pixelColor(x, y) for x in range(whole.width())]


class TestSlices(CapBarTestCase):

    def test_the_slices_cover_the_picture_and_each_source_has_one(self):
        for key in ("pen", "crit"):
            with self.subTest(key):
                bar = self._bar(key=key)
                self.assertEqual([s[2] for s in bar.slices],
                                 [*range(len(bar.segments)), None])  # the last is the space after them
                at = 0
                for x, width, _segment in bar.slices:
                    self.assertEqual(x, at)
                    self.assertEqual(width % 4, 0)  # whole device pixels at 125, 150 and 175%
                    at += width
                self.assertEqual(at, bar.width)
                self.assertLessEqual(bar.width, 700)

    def test_a_segment_too_thin_to_see_still_has_room_for_the_pointer(self):
        figures = copy.deepcopy(PEN)
        for segment in figures["segments"][1:]:
            segment["value"] = 20.0
        figures.update(average=6526.0, effective=6526.0)
        bar = self._bar(figures)
        self.assertTrue(all(width >= 8 for _x, width, segment in bar.slices if segment is not None))
        self.assertEqual(sum(width for _x, width, _segment in bar.slices), bar.width)
        # And at the far end, where the bar is past the cap
        figures["segments"][0]["value"] = 30000.0
        figures.update(average=30100.0, effective=18200.0)
        bar = self._bar(figures)
        self.assertTrue(all(width >= 8 for _x, width, segment in bar.slices if segment is not None))
        self.assertGreaterEqual(bar.slices[-1][1], 4)

    def test_thin_segments_take_their_room_from_both_neighbours(self):
        # Each is widened to be pointed at; all of it taken from the one
        # after them, the first 15 px of Own named a weakness
        thin = [{"name": name, "group": "debuff", "value": 0.5, "full": 5, "uptime_pct": 10,
                 "damage_pct": 10, "via": "", "casters": []} for name in ("Flame", "Frost", "Shock")]
        bar = self._bar({"cap": 125, "effective": 83.5, "average": 83.5, "segments": [
            *CRIT["segments"][:2], *thin, {"name": "Own", "group": "own", "value": 12.0, "parts": []}]}, key="crit")
        scale, at = (bar.width - 4) / 125, 0.0
        for (x, width, _index), segment in zip(bar.slices, bar.segments):
            self.assertGreaterEqual(width, 8)
            self.assertLessEqual(abs(x - at * scale), 10, segment["name"])
            at += segment["value"]
        x, width, _index = bar.slices[5]
        self.assertAlmostEqual(x + width, at * scale, delta=2)  # a wide one ends where it is drawn

    def test_the_slices_join_without_a_seam_at_every_scaling(self):
        for dpr in (1.0, 1.25, 1.5, 1.75, 2.0):
            with self.subTest(dpr):
                bar = self._bar()
                whole = self._whole(bar, dpr)
                self.assertEqual(whole.width(), round(bar.width * dpr))
                drawn = bar.picture(self.font, dpr).copy()
                drawn.setDevicePixelRatio(1.0)
                self.assertEqual(whole, drawn)


class TestPicture(CapBarTestCase):

    def test_the_triangle_is_whole_at_either_end_of_the_bar(self):
        from PySide6.QtGui import QFont
        font = QFont(self.font)
        font.setPointSizeF(18.0)
        for effective, from_the_end in ((0.0, False), (18190.0, True)):
            with self.subTest(effective):
                bar = self._bar({"cap": 18200, "effective": effective, "average": max(effective, 18195.0),
                                 "segments": PEN["segments"][:1]}, base_pt=18.0)
                image = bar.picture(font)
                _top, bottom = bar.band(font)
                widest = 0
                for y in range(bottom, image.height()):
                    xs = range(image.width() - 1, -1, -1) if from_the_end else range(image.width())
                    run = 0
                    for x in xs:
                        if image.pixelColor(x, y).alpha() < 128:
                            break
                        run += 1
                    widest = max(widest, run)
                self.assertGreaterEqual(widest, 2 * bar.pointer(font)[1] - 3)

    def test_each_segment_is_its_groups_colour_and_as_long_as_its_average(self):
        from gui.cap_bar import COLOURS
        for dark in (False, True):
            with self.subTest(dark=dark):
                row = [c.name() if c.alpha() == 255 else "" for c in self._row(self._bar(dark=dark, key="crit"))]
                scale = (self._bar(key="crit").width - 4) / 125
                for group, value in (("base", 50), ("buff", 26.4), ("debuff", 9.8)):
                    self.assertAlmostEqual(row.count(COLOURS[dark][group]), value * scale, delta=7, msg=group)
                self.assertNotIn(COLOURS[dark]["own"], row)

    def test_the_stretch_up_to_the_cap_is_empty_and_the_cap_is_a_line(self):
        from gui.cap_bar import COLOURS
        from gui.fight_render import _theme
        bar = self._bar(key="crit")
        row = self._row(bar)
        scale = (bar.width - 4) / 125
        self.assertEqual(row[int(105 * scale)].name(), COLOURS[False]["track"])
        self.assertIn(_theme(False)["text"], [c.name() for c in row[int(125 * scale) - 2:]])

    def test_what_went_over_the_cap_is_hatched_and_the_rest_is_not(self):
        bar = self._bar()
        scale = (bar.width - 4) / 20099
        row = self._row(bar)
        breach = row[int(15000 * scale):int(16500 * scale)]
        over = row[int(18500 * scale):int(20000 * scale)]
        self.assertTrue(all(c.alpha() == 255 for c in breach))
        self.assertTrue(any(c.alpha() < 60 for c in over))  # the page shows through
        self.assertTrue(any(c.alpha() == 255 for c in over))

    def test_the_mark_grows_with_the_text(self):
        from PySide6.QtGui import QFont

        from gui.fight_render import _theme
        widest = []
        for pt in (9.0, 18.0):
            font = QFont(self.font)
            font.setPointSizeF(pt)
            bar = self._bar(width=1160, base_pt=pt)
            whole, (_top, bottom) = self._whole(bar, font=font), bar.band(font)
            mark = int(PEN["effective"] * (bar.width - 4) / PEN["average"])
            text = _theme(False)["text"]
            widest.append(max(sum(whole.pixelColor(x, y).name() == text for x in range(mark - 8, mark + 9))
                              for y in range(bottom + 2, whole.height())))
        self.assertGreater(widest[1], 1.6 * widest[0])

    def test_no_text_leaves_the_picture(self):
        # At 200% the window is at least 1,203 px wide, at 100% 700
        from PySide6.QtGui import QFont
        for figures, key in ((PEN, "pen"), (CRIT, "crit")):
            for pt, width in ((9.0, 660), (13.5, 880), (18.0, 1160)):
                for effective in (0.02, 0.3, 0.5, 0.7, 0.95):
                    with self.subTest(key=key, pt=pt, effective=effective):
                        font = QFont(self.font)
                        font.setPointSizeF(pt)
                        one = dict(figures, effective=figures["cap"] * effective)
                        bar = self._bar(one, key, width, base_pt=pt)
                        placed = bar.texts(font)
                        self.assertTrue(all(0 <= x and x + w <= bar.width for x, w, _text in placed), placed)
                        said = " ".join(text for _x, _w, text in placed)
                        self.assertIn("Effective", said)
                        self.assertIn("short", said)
                        spans = sorted((x, x + w) for x, w, _text in placed)
                        self.assertTrue(all(a[1] <= b[0] for a, b in pairwise(spans)), placed)

    def test_the_words_by_the_mark(self):
        # Wide enough for whatever font the system gives a test
        def words(figures=None, key="pen"):
            return [text for _x, _w, text in self._bar(figures, key, width=2400).texts(self.font)]
        self.assertEqual(words(), ["Effective 17,183", "1,017 short · 2,916 over the cap when it landed"])
        self.assertEqual(words(key="crit"), ["Effective 86.2%", "38.8% short"])
        # A hair under the cap is no shortfall to read
        self.assertEqual(words(dict(PEN, effective=18198.0, average=25674.0))[1:],
                         ["7,476 over the cap when it landed"])
        self.assertEqual(words(dict(PEN, effective=18200.0, average=18200.0)), ["Effective 18,200"])


class TestColours(CapBarTestCase):
    """Issue #77: text on a segment reads at 4.5:1, and the three groups are
    told apart without colour vision."""

    def test_the_ink_on_each_segment(self):
        from gui.cap_bar import COLOURS, ink
        for dark in (False, True):
            for group in ("base", "own", "buff", "debuff"):
                fill = COLOURS[dark][group]
                self.assertGreaterEqual(colour_measure.contrast(ink(fill), fill), 4.5, (dark, group))

    def test_each_fill_stands_out_from_the_page(self):
        from gui.cap_bar import COLOURS
        for dark in (False, True):
            for group in ("base", "own", "buff", "debuff"):
                for background in colour_measure.BACKGROUNDS[dark]:
                    self.assertGreaterEqual(colour_measure.contrast(COLOURS[dark][group], background), 3.0,
                                            (dark, group, background))

    def test_the_groups_are_told_apart(self):
        from gui.cap_bar import COLOURS
        for dark in (False, True):
            fills = [COLOURS[dark][group] for group in ("base", "own", "buff", "debuff")]
            for deficiency in (None, *colour_measure.MACHADO):
                difference, pair = colour_measure.min_difference(fills, deficiency)
                self.assertGreater(difference, 10, (dark, deficiency, pair))


class TestWords(CapBarTestCase):

    def test_a_segments_hover(self):
        from html import unescape
        tips = {href: unescape(tip) for href, tip in self._bar().tooltips().items()}
        self.assertEqual(sorted(tips), [f"esolog:source/pen/{i}" for i in range(6)])
        self.assertEqual(tips["esolog:source/pen/1"],
                         "<b>Exploitation</b> · buff on this player<br>"
                         "2,404 on average over this player's damage<br>"
                         "2,974 while it was up: 35% of the fight, 81% of this player's damage")
        self.assertEqual(tips["esolog:source/pen/2"].split("<br>")[-1],
                         "From @tank 79%, @me via Tremorscale 7%")
        self.assertIn("debuff on the boss", tips["esolog:source/pen/2"])
        # A debuff on the boss: over the time the group was hitting it (issue
        # #422); on a pack, over the fight as a buff is
        self.assertIn("5,948 while it was up: 88% of the time the group was hitting the boss, ",
                      tips["esolog:source/pen/2"])
        self.assertIn("5,948 while it was up: 88% of the fight, ",
                      self._bar(on="enemies").tooltips()["esolog:source/pen/2"])
        self.assertEqual(tips["esolog:source/pen/0"],
                         "<b>Own</b> · the front bar's build<br>6,426 counted all fight<br>"
                         "The Lover 4,239, Tzogvin's Warband 4 pieces 1,487, Piercing (assumed) 700")
        # The bar an Oakensoul Ring wearer uses (issue #585)
        self.assertIn("<b>Own</b> · the back bar&#x27;s build<br>",
                      self._bar(dict(PEN, bar="back")).tooltips()["esolog:source/pen/0"])
        crit = self._bar(key="crit").tooltips()
        self.assertEqual(crit["esolog:source/crit/0"], "<b>Base</b> · every character<br>50% all fight")
        self.assertIn("Velothi Ur-Mage&#x27;s Amulet at all times", crit["esolog:source/crit/2"])

    def test_the_page_links_each_source_and_tells_a_screen_reader_the_same(self):
        html = self._bar().html()
        links = re.findall(r"<a href=\"(esolog:source/pen/\d)\"><img src=\"capbar:pen/(\d)\?v=\w+\" alt=\"([^\"]*)\"", html)
        self.assertEqual([href for href, _n, _alt in links], [f"esolog:source/pen/{i}" for i in range(6)])
        self.assertEqual(links[1][2],
                         "Exploitation, buff on this player, 2,404 on average over this player&#x27;s damage;")
        self.assertNotIn("@tank", html)  # who put it there is the table's to say
        self.assertIn('alt="Effective 17,183 of 18,200, 1,017 short · 2,916 over the cap when it landed"', html)
        self.assertNotRegex(html, r"</a>\s+<(a|img)")  # nothing between the slices

    def test_the_legend_names_what_the_bar_has(self):
        pen = self._bar().html().replace("&nbsp;", " ")
        for label in ("Own", "Buffs on this player", "Group on the boss", "Over the cap when it landed"):
            self.assertIn(f"> {label}<", pen)
        self.assertNotIn("> Base<", pen)
        crit = self._bar(key="crit").html().replace("&nbsp;", " ")
        self.assertIn("> Base<", crit)
        self.assertNotIn("> Own<", crit)
        self.assertNotIn("Over the cap", crit)

    def test_a_penalty_is_named_with_the_base(self):
        merged = {"name": "Base and own", "group": "base", "value": 42.0,
                  "parts": [("Base", 50, False), ("Malacath's Band of Brutality", -50, False),
                            ("Hemorrhage", 42, False)]}
        bar = self._bar(dict(CRIT, segments=[merged, *CRIT["segments"][1:]]), key="crit")
        self.assertEqual(bar.tooltips()["esolog:source/crit/0"],
                         "<b>Base and own</b> · every character and the front bar&#x27;s build<br>42% counted all fight<br>"
                         "Base 50%, Malacath&#x27;s Band of Brutality -50%, Hemorrhage 42%")
        self.assertIn("> Base and own<", bar.html().replace("&nbsp;", " "))

    def test_force_of_nature_says_it_is_assumed(self):
        star = {"name": "Force of Nature", "group": "own", "value": 1320.0, "each": 660.0, "effects": 2.0}
        bar = self._bar(dict(PEN, segments=[*PEN["segments"][1:], star, PEN["segments"][0]]))
        self.assertEqual(bar.tooltips()["esolog:source/pen/5"],
                         "<b>Force of Nature</b> · Champion Point passive (assumed)<br>"
                         "1,320 on average over this player&#x27;s damage<br>660 × 2.0 status effects on the target")

    def test_a_bar_with_no_piece_at_all_is_one_empty_slice(self):
        bar = self._bar({"cap": 125, "effective": 0.0, "average": 0.0, "segments": []}, key="crit")
        self.assertEqual(bar.slices, [(0, bar.width, None)])
        self.assertEqual(bar.tooltips(), {})
        self.assertIn("Effective 0% of 125%, 125% short", bar.html())
        self.assertFalse(bar.image(0, self.font, 1.0).isNull())

    def test_hidden_names_stay_hidden(self):
        from gui.name_mask import NameMask
        bar = self._bar(names=NameMask(True, keep=("@me",)))
        for text in (bar.html(), *bar.tooltips().values()):
            self.assertNotIn("@tank", text)
        self.assertIn("@▒▒▒▒ 79%, @me via Tremorscale 7%", bar.tooltips()["esolog:source/pen/2"])

    def test_the_hatched_square_has_the_colour_the_hatching_lies_on(self):
        own, *rest = PEN["segments"]
        self.assertIn("capbar:swatch/over-own?", self._bar(dict(PEN, segments=[*rest, own])).html())
        self.assertIn("capbar:swatch/over-debuff?", self._bar(dict(PEN, segments=rest)).html())

    def test_the_address_changes_with_the_picture(self):
        # Qt keeps an image by its address: another player's, width's,
        # theme's or text size's picture must not be taken for this one
        pages = {self._bar().html(), self._bar(width=800).html(), self._bar(dark=True).html(),
                 self._bar(base_pt=12.0).html(), self._bar(dict(PEN, effective=17000.0)).html()}
        tokens = [re.search(r"\?v=(\w+)", page).group(1) for page in pages]
        self.assertEqual(len(set(tokens)), 5)
        self.assertEqual(self._bar().html(), self._bar().html())


class TestServed(CapBarTestCase):

    def test_the_view_is_given_a_slice_or_a_swatch_and_nothing_else(self):
        from PySide6.QtCore import QUrl

        from gui.cap_bar import bar_image
        bar = self._bar()
        bars = {"pen": bar}
        image = bar_image(QUrl("capbar:pen/2?v=0"), bars, self.font, 2.0)
        self.assertEqual(image.width(), bar.slices[2][1] * 2)
        for group in ("base", "own", "buff", "debuff", "over-own", "over-debuff"):
            swatch = bar_image(QUrl(f"capbar:swatch/{group}?dark=1&px=10"), bars, self.font, 1.5)
            self.assertEqual((swatch.width(), swatch.height()), (15, 15))
        for bad in ("capbar:pen/99", "capbar:pen/x", "capbar:pen", "capbar:crit/0", "capbar:swatch/none?px=10",
                    "capbar:swatch/over-none?px=10",
                    "capbar:swatch/own?px=0", "capbar:swatch/own?px=x", "capbar:swatch/own?px=9000", "icon:pen/0"):
            self.assertIsNone(bar_image(QUrl(bad), bars, self.font, 1.0), bad)


if __name__ == "__main__":
    unittest.main()
