"""The Verses and Visions of an Infinite Archive fight (issue #454): the table,
what a PLAYER_INFO line's effects say, the transformations it leaves out, the
engine's field and the lines of the fight pane."""

import html
import os
import re
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from esolog_tail import ESOLogAnalyzer, FightHistory, LogFileMonitor
from fight_history import FightHistoryEntry
from gui.fight_render import render_html, render_plain_text
from gui.name_mask import NameMask
from gui.verses_visions_render import PICK_HREF, picks_text, picks_tooltips
from verses_visions import (
    AVATAR_EFFECTS,
    PICKS,
    TRANSFORMATIONS,
    Transformations,
    in_side_room,
    listed,
)

try:
    from PySide6.QtWidgets import QApplication
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

_app = None

# What ABILITY_INFO gave ids that are not in the table
ICONS = {
    "61744": "ability_buff_minor_berserk",
    "200707": "verse_defense_regeneratingbastion",  # Regenerating Bastion's own shield
    "221103": "vision_defense_apocryphalharbinger",  # the Emissary's Minor Protection
    "200340": "verse_utility_intensifystamina",  # Energetic Expiration's, on either player
    "300001": "vision_offense_somethingnew",
    "300002": "vision_offense_somethingnew",
    "300003": "verse_utility_anothernew",
}
NAMES = {"61744": "Minor Berserk", "200707": "Bastion", "221103": "Minor Protection",
         "200340": "Unstoppable Brute",
         "300001": "Something New", "300002": "Something's Effect", "300003": "Another New"}


def _listed(ids, levels=None, transformed=(), told=()):
    return [tuple(pick[:3]) for pick in listed(
        ids, ["1"] * len(ids) if levels is None else levels, ICONS, NAMES, transformed, told)]


class TestTheTable(unittest.TestCase):

    def test_every_pick_has_a_kind_a_name_and_a_text(self):
        for ability_id, (stem, name, text) in PICKS.items():
            self.assertTrue(ability_id.isdigit(), ability_id)
            self.assertRegex(stem, r"^(verse|vision)_(offense|defense|utility)_[a-z]+", name)
            self.assertTrue(name and text, ability_id)
            # The client's own texts leave their figures to placeholders
            self.assertNotIn("<<", text, name)
            self.assertFalse(text.endswith("."), name)

    def test_one_icon_is_one_pick(self):
        # Quickened Tinctures alone has two ids in the client's table
        names = {}
        for stem, name, _text in PICKS.values():
            self.assertEqual(names.setdefault(stem, name), name)
        self.assertEqual(len(names), 110)  # of the client's 111 icons

    def test_the_transformations(self):
        self.assertEqual({PICKS[i][1] for i in TRANSFORMATIONS},
                         {"Ice Avatar", "Werewolf Behemoth", "Undead Avatar", "Iron Atronach"})
        self.assertLessEqual(set(AVATAR_EFFECTS.values()), TRANSFORMATIONS)
        self.assertFalse(set(AVATAR_EFFECTS) & set(PICKS))

    def test_the_side_rooms_maps(self):
        self.assertTrue(in_side_room("Art/maps/apocrypha/u40_tomeHold_Secret2"))
        self.assertTrue(in_side_room("Art\\maps\\apocrypha\\u40_tomeHold_Secret5"))
        self.assertFalse(in_side_room("Art/maps/apocrypha/u40_tomeHold_Boss1"))
        self.assertFalse(in_side_room(""))
        self.assertFalse(in_side_room(None))


class TestWhatALineLists(unittest.TestCase):

    def test_the_verse_first_then_the_visions_by_count_and_name(self):
        self.assertEqual(
            _listed(["142210", "220765", "200904", "200798", "192667", "61744"],
                    ["1", "1", "2", "1", "1", "1"]),
            [("verse", "Swift Gale", 1), ("vision", "Focused Efforts", 2),
             ("vision", "Storm Projection", 1), ("vision", "Targeted Ire", 1)])

    def test_nothing_picked(self):
        self.assertEqual(_listed(["142210", "61744"]), [])
        self.assertEqual(_listed([]), [])

    def test_counts_that_are_missing_or_no_number(self):
        self.assertEqual(_listed(["200904", "200180"], ["3"]),
                         [("vision", "Focused Efforts", 3), ("vision", "Powerful Domain", 1)])
        self.assertEqual(_listed(["200904"], []), [("vision", "Focused Efforts", 1)])
        self.assertEqual(_listed(["200904"], ["x"]), [("vision", "Focused Efforts", 1)])
        self.assertEqual(_listed(["200904"], ["0"]), [("vision", "Focused Efforts", 1)])

    def test_an_active_transformation_is_its_verse_once(self):
        # The Undead Avatar's effect counts the enemies slain: no count of picks
        self.assertEqual(_listed(["220811"], ["7"]), [("verse", "Undead Avatar", 1)])
        self.assertEqual(_listed(["196020"], transformed=["196018"]),
                         [("verse", "Iron Atronach", 1)])
        self.assertEqual(_listed(["200904"], transformed=["191802"]),
                         [("verse", "Werewolf Behemoth", 1), ("vision", "Focused Efforts", 1)])

    def test_a_picks_own_effects_are_no_picks(self):
        # Each has its pick's icon, and is listed while the pick is
        self.assertEqual(_listed(["200707", "194030", "220775", "221103"]),
                         [("verse", "Regenerating Bastion", 1),
                          ("vision", "Apocryphal Emissary", 1)])

    def test_an_effect_of_the_other_players_pick_is_no_pick(self):
        # An area one player's Verse leaves is on the other as well, whose
        # line has the effect and no pick with its icon
        self.assertEqual(_listed(["200340", "200904"]), [("vision", "Focused Efforts", 1)])

    def test_a_pick_the_table_lacks_goes_by_its_icon_and_logged_name(self):
        found = listed(["61744", "300003", "300001", "300002"], ["1", "1", "2", "1"], ICONS, NAMES)
        self.assertEqual(found, [["verse", "Another New", 1, ""],
                                 ["vision", "Something New", 2, ""]])

    def test_a_new_picks_effect_is_no_pick(self):
        # The pick has the lowest id of its icon, wherever the line has it
        self.assertEqual(_listed(["300002", "300001"], ["1", "3"]),
                         [("vision", "Something New", 3)])
        # ... and on a player who has the effect alone
        self.assertEqual(_listed(["300002"]), [])

    def test_a_known_icon_under_a_new_id_goes_by_the_pick_lines(self):
        icons = ICONS | {"399999": "vision_offense_woundingprowess"}
        names = NAMES | {"399999": "Focused Efforts"}
        self.assertEqual(listed(["399999"], ["2"], icons, names), [])
        text = PICKS["200904"][2]
        self.assertEqual(PICKS["200904"][:2], ("vision_offense_woundingprowess", "Focused Efforts"))
        self.assertEqual(listed(["399999"], ["2"], icons, names, told={"399999"}),
                         [["vision", "Focused Efforts", 2, text]])
        # Another pick that was given the icon has a line of its own, and no text
        names["399999"] = "Something Else"
        self.assertEqual(
            listed(["399999", "200904"], ["2", "1"], icons, names, told={"399999"}),
            [["vision", "Something Else", 2, ""], ["vision", "Focused Efforts", 1, text]])

    def test_what_the_pick_lines_named_is_a_pick_even_with_a_lower_id_about(self):
        self.assertEqual(_listed(["300002"], told={"300002"}), [("vision", "Something's Effect", 1)])


class TestTheTransformationsHeld(unittest.TestCase):

    def test_only_the_four_are_kept(self):
        held = Transformations()
        held.added("192667")
        held.added("202134")
        self.assertEqual(held.ids(), ["202134"])
        held.removed("192667")
        self.assertEqual(held.ids(), ["202134"])
        held.removed("202134")
        held.removed("202134")
        self.assertEqual(held.ids(), [])
        held.added("196018")
        held.clear()
        self.assertEqual(held.ids(), [])


RUN = "1792579003000"
EPOCH = 1792579000000
GEAR = "[[HEAD,95044,T,16,ARMOR_DIVINES,LEGENDARY,270,MAGICKA,T,16,LEGENDARY]]"
BARS = "[12345,12345],[12345]"


def _session(at=5, epoch=EPOCH):
    return f'{at},BEGIN_LOG,{epoch},15,"NA Megaserver","en","eso.live.12.1"'


def _zone(at, zone_id, name, mate=True):
    lines = [
        f'{at},ZONE_CHANGED,{zone_id},"{name}",NORMAL',
        f'{at + 10},UNIT_ADDED,1,PLAYER,T,1,0,F,3,4,"Coworker","@me",1001,50,3225,0,PLAYER_ALLY,T',
        f'{at + 20},UNIT_ADDED,70,MONSTER,F,0,1000000,F,0,0,"Dreadhorn Scrapper","",0,50,160,0,HOSTILE,F',
        f'{at + 30},ABILITY_INFO,12345,"Damage Ability","/esoui/art/icons/ability_weapon_001.dds",F,F',
        f'{at + 31},ABILITY_INFO,300001,"Something New","/esoui/art/icons/visions/vision_offense_somethingnew.dds",F,F']
    if mate:
        lines.insert(2, f'{at + 11},UNIT_ADDED,2,PLAYER,F,2,0,F,3,4,"Helper","@mate",1002,50,3225,0,PLAYER_ALLY,T')
    return lines


ARCHIVE = [_session()] + _zone(1000, 1436, "Infinite Archive") + [
    f"3000,ENDLESS_DUNGEON_BEGIN,1,{RUN},F"]


def _info(at, unit_id, picks):
    """A PLAYER_INFO line listing *picks*, {id: count}, after a passive."""
    ids = ",".join(["142210", *picks])
    levels = ",".join(["1", *map(str, picks.values())])
    return f"{at},PLAYER_INFO,{unit_id},[{ids}],[{levels}],{GEAR},{BARS}"


def _hit(at, unit_id=1):
    return (f"{at},COMBAT_EVENT,DAMAGE,PHYSICAL,1,100000,0,900,12345,"
            f"{unit_id},20000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5,"
            f"70,900000/1000000,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3")


def _fight(start, mine=None, mates=None, inside=()):
    lines = [f"{start},BEGIN_COMBAT"]
    if mine is not None:
        lines.append(_info(start, 1, mine))
    if mates is not None:
        lines.append(_info(start, 2, mates))
    lines += [_hit(start + 1000), _hit(start + 1100, 2) if mates is not None else _hit(start + 1100)]
    return lines + list(inside) + [f"{start + 4000},END_COMBAT"]


def _added(at, ability_id):
    return f"{at},ENDLESS_DUNGEON_BUFF_ADDED,1,{ability_id}"


def _removed(at, ability_id):
    return f"{at},ENDLESS_DUNGEON_BUFF_REMOVED,1,{ability_id}"


def _map(at, texture):
    return f'{at},MAP_CHANGED,2407,"Infinite Archive","Art/maps/apocrypha/{texture}"'


def _fights(lines):
    analyzer = ESOLogAnalyzer()
    analyzer.fight_history = FightHistory()
    for line in lines:
        entry = analyzer.log_parser.parse_line(line)
        if entry is not None:
            analyzer.process_log_entry(entry)
    return analyzer.fight_history.fights


def _picks(fight):
    """{player: [name or 'name ×n', ...]} of a fight's entry."""
    return {player["name"]: [name + (f" ×{count}" if count > 1 else "")
                             for _kind, name, count, _text in player["picks"]]
            for player in fight.verses_visions["players"]}


class TestTheEnginesField(unittest.TestCase):

    def test_both_players_the_logging_player_first(self):
        fight, = _fights(ARCHIVE + _fight(
            10000, {"192667": 1, "200904": 2}, {"200020": 1, "200180": 2, "199960": 1}))
        self.assertEqual(_picks(fight), {
            "@me": ["Swift Gale", "Focused Efforts ×2"],
            "@mate": ["Magical Multitudes", "Powerful Domain ×2", "Sweeping Guard"]})
        self.assertEqual([player["is_local"] for player in fight.verses_visions["players"]],
                         [True, False])
        self.assertFalse(fight.verses_visions["side_room"])

    def test_the_mate_first_in_the_log(self):
        # Both the unit and the PLAYER_INFO line
        before = list(ARCHIVE)
        mate = next(at for at, line in enumerate(before) if "UNIT_ADDED,2,PLAYER" in line)
        before.insert(mate - 1, before.pop(mate))
        self.assertIn("UNIT_ADDED,1,PLAYER", before[mate])
        lines = _fight(10000, {"192667": 1}, {"200020": 1})
        lines[1], lines[2] = lines[2], lines[1]
        fight, = _fights(before + lines)
        self.assertEqual(list(_picks(fight)), ["@me", "@mate"])

    def test_no_field_outside_the_archive(self):
        fight, = _fights([_session()] + _zone(1000, 1413, "Apocrypha")
                         + _fight(10000, {"192667": 1}))
        self.assertIsNone(fight.verses_visions)

    def test_a_fight_with_no_line_for_anyone_says_nothing_of_them(self):
        fight, = _fights(ARCHIVE + _fight(10000))
        self.assertEqual(fight.verses_visions["players"], [])

    def test_the_last_fights_picks_are_not_kept_for_a_player_with_no_line(self):
        fights = _fights(ARCHIVE + _fight(10000, {"192667": 1}, {"200020": 1})
                         + _fight(30000, {"200904": 1}))
        self.assertEqual(_picks(fights[1]), {"@me": ["Focused Efforts"]})

    def test_a_run_joined_midway_and_a_new_session_are_read_as_any(self):
        # No BEGIN, and no line of any pick: the PLAYER_INFO has them
        fights = _fights([_session()] + _zone(1000, 1436, "Infinite Archive")
                         + _fight(10000, {"200904": 4})
                         + [_session(7, EPOCH + 600000)] + _zone(1000, 1436, "Infinite Archive")
                         + _fight(10000, {"200904": 4, "300001": 2}))
        self.assertEqual(_picks(fights[0]), {"@me": ["Focused Efforts ×4"]})
        self.assertEqual(_picks(fights[1]), {"@me": ["Focused Efforts ×4", "Something New ×2"]})

    def test_the_logging_players_transformation_comes_from_the_pick(self):
        fights = _fights(
            ARCHIVE + [_added(5000, "202134"), _added(5100, "200904")]
            + _fight(10000, {"200904": 1}, {"200180": 1}, inside=[_removed(12000, "202134")])
            + _fight(30000, {"200904": 1}, {"200180": 1}))
        # The Verse ends as the stage does, inside its last fight
        self.assertEqual(_picks(fights[0]), {"@me": ["Ice Avatar", "Focused Efforts"],
                                             "@mate": ["Powerful Domain"]})
        self.assertEqual(_picks(fights[1])["@me"], ["Focused Efforts"])

    def test_a_transformation_is_not_kept_past_its_run(self):
        begun = ARCHIVE + [_added(5000, "202134")]
        later = _fight(60000, {"200904": 1})
        for between in (
                ["20000,ENDLESS_DUNGEON_END,1,17000,1000,F"],
                ["20000,ENDLESS_DUNGEON_BEGIN,1,1792579020000,F"],
                ["20000,ENDLESS_DUNGEON_INIT,1,0,T"],
                ["20000,ENDLESS_DUNGEON_INIT,1,1792570000000,F"],
                ["20000,ENDLESS_DUNGEON_STAGE_END,1,1792570000000"],
                _zone(20000, 1413, "Apocrypha") + _zone(21000, 1436, "Infinite Archive"),
                [_session(20000)] + _zone(21000, 1436, "Infinite Archive"),
                # The session's line alone, with no zone line to clear them too
                [_session(20000)] + _zone(21000, 1436, "Infinite Archive")[1:]):
            fight = _fights(begun + between + later)[-1]
            self.assertEqual(_picks(fight), {"@me": ["Focused Efforts"]}, between[0])
        # ... and is through a line that names the run followed
        for same in (f"20000,ENDLESS_DUNGEON_INIT,1,{RUN},T", f"20000,ENDLESS_DUNGEON_STAGE_END,1,{RUN}"):
            fight = _fights(begun + [same] + later)[-1]
            self.assertEqual(_picks(fight), {"@me": ["Ice Avatar", "Focused Efforts"]}, same)

    def test_a_transformation_is_kept_where_the_run_gets_its_name(self):
        # A log that begins on the way in a run: the first line to name it
        begun = [_session()] + _zone(1000, 1436, "Infinite Archive") + [_added(5000, "202134")]
        for first in (f"20000,ENDLESS_DUNGEON_INIT,1,{RUN},T", f"20000,ENDLESS_DUNGEON_STAGE_END,1,{RUN}"):
            fight = _fights(begun + [first] + _fight(60000, {"200904": 1}))[-1]
            self.assertEqual(_picks(fight), {"@me": ["Ice Avatar", "Focused Efforts"]}, first)
        fight = _fights(begun + ["20000,ENDLESS_DUNGEON_INIT,1,0,T"] + _fight(60000, {"200904": 1}))[-1]
        self.assertEqual(_picks(fight), {"@me": ["Focused Efforts"]})

    def test_a_player_with_no_row_has_no_line(self):
        # The game held no bars for the partner, who did nothing in it
        away = _info(30000, 2, {"200180": 1}).replace(BARS, "[],[]")
        fights = _fights(ARCHIVE + _fight(10000, {"200904": 1}, {"200180": 1})
                         + _fight(30000, {"200904": 1}, inside=[])[:2] + [away]
                         + [_hit(31000), "34000,END_COMBAT"]
                         + _fight(50000, {"200904": 1})[:2]
                         + [away.replace("30000", "50000", 1), _hit(51000), _hit(51100, 2),
                            "54000,END_COMBAT"])
        self.assertEqual([[p["name"] for p in fight.players] for fight in fights],
                         [["@me", "@mate"], ["@me"], ["@me", "@mate"]])
        self.assertEqual([list(_picks(fight)) for fight in fights],
                         [["@me", "@mate"], ["@me"], ["@me", "@mate"]])

    def test_a_new_pick_of_the_logging_players_is_read_from_its_line(self):
        # An id of an icon that the table has under another
        lines = ARCHIVE + [
            ('4000,ABILITY_INFO,399999,"New Again",'
             '"/esoui/art/icons/visions/vision_offense_woundingprowess.dds",F,F')]
        fight = _fights(lines + _fight(10000, {"399999": 1}, {"399999": 1}))[0]
        self.assertEqual(_picks(fight), {"@me": [], "@mate": []})
        fight = _fights(lines + [_added(5000, "399999")]
                        + _fight(10000, {"399999": 1}, {"399999": 1}))[0]
        self.assertEqual(_picks(fight), {"@me": ["New Again"], "@mate": ["New Again"]})

    def test_the_sweep_of_a_session_too_long_to_replay_knows_them(self):
        # LogFileMonitor._load_latest_session reads no fight of it, and the
        # next one has the transformation picked before, and its place
        lines = ARCHIVE + [_added(5000, "202134")] + _fight(10000, {})
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "Encounter.log"
            log.write_text("\n".join(lines) + "\n", encoding="utf-8")
            analyzer = ESOLogAnalyzer()
            monitor = LogFileMonitor(analyzer, log)
            analyzer.transformations.clear()  # as if the attach had replayed nothing
            analyzer.archive_runs.init("0")
            monitor._backfill_session_preamble()
            self.assertEqual(analyzer.transformations.ids(), ["202134"])
            self.assertEqual(analyzer.archive_runs.run, RUN)
            self.assertIsNotNone(analyzer.archive_runs.place_at(20000))

    def test_a_side_room_takes_them_away(self):
        fights = _fights(
            ARCHIVE + [_added(5000, "202134"), _map(6000, "u40_tomeHold_Secret2")]
            + _fight(10000, {}, {}) + [_map(20000, "u40_tomeHold_Bundle3")]
            + _fight(30000, {"200904": 1}, {"200180": 1}))
        self.assertTrue(fights[0].verses_visions["side_room"])
        self.assertEqual(_picks(fights[0]), {"@me": [], "@mate": []})
        self.assertFalse(fights[1].verses_visions["side_room"])
        self.assertEqual(_picks(fights[1]), {"@me": ["Ice Avatar", "Focused Efforts"],
                                             "@mate": ["Powerful Domain"]})

    def test_a_fight_the_game_cut_in_two_has_what_it_began_with(self):
        fights = _fights(
            ARCHIVE + ["10000,BEGIN_COMBAT", _info(10000, 1, {"192667": 1}), _hit(11000),
                       "13000,END_COMBAT", f"13050,ENDLESS_DUNGEON_STAGE_END,1,{RUN}", _hit(13100),
                       "13200,BEGIN_COMBAT", _info(13200, 1, {}), _hit(13500), "15000,END_COMBAT"]
            + _fight(30000, {}))
        self.assertEqual([_picks(fight) for fight in fights], [{"@me": ["Swift Gale"]}, {"@me": []}])


VISIONS = [["vision", "Focused Efforts", 2, "More status effects"],
           ["vision", "Lasting Harm", 1, "Longer"], ["vision", "Lethal Sorcery", 1, "Sharper"],
           ["vision", "Mystical Ward", 1, "Safer"], ["vision", "Persistent Pain", 1, "Stronger"],
           ["vision", "Something New", 1, ""], ["vision", "Targeted Ire", 1, "More <boss> damage"],
           ["vision", "Thaumic Boom", 3, "Louder"]]
SWIFT_GALE = ["verse", "Swift Gale", 1, "Small ice storms"]


def _entry(*players, side_room=False):
    """An entry whose *players* are (name, picks), the first the logging
    player."""
    entry = FightHistoryEntry()
    entry.zone_name = "Infinite Archive"
    entry.boss_name = "Shadowrend"
    entry.player_names = [{"name": name, "character": "", "is_local": not at}
                          for at, (name, _picks) in enumerate(players)]
    entry.verses_visions = {"side_room": side_room, "players": [
        {"name": name, "is_local": not at, "picks": picks}
        for at, (name, picks) in enumerate(players)]}
    return entry


def _page(entry, names=None):
    page = render_html(entry, detailed=False, names=names)
    return page, html.unescape(re.sub(r"<[^>]+>", "", page)).replace("\xa0", " ")


class TestThePanesLines(unittest.TestCase):

    def test_a_line_for_each_player(self):
        entry = _entry(("@me", [SWIFT_GALE] + VISIONS[:3]), ("@mate", VISIONS[:1]))
        self.assertEqual(picks_text(entry), [
            "@me: Verse: Swift Gale · Visions: Focused Efforts ×2, Lasting Harm, Lethal Sorcery",
            "@mate: Vision: Focused Efforts ×2"])
        _html, text = _page(entry)
        self.assertIn("@me  Verse: Swift Gale · Visions: Focused Efforts ×2, Lasting Harm, "
                      "Lethal Sorcery", text)
        self.assertIn("@mate  Vision: Focused Efforts ×2", text)

    def test_alone_the_logging_player_needs_no_name(self):
        entry = _entry(("@me", [SWIFT_GALE]))
        self.assertEqual(picks_text(entry), ["Verse: Swift Gale"])
        self.assertNotIn("@me", _page(entry)[1])
        # The partner's alone, with no line for the logging player, does
        entry.verses_visions["players"][0].update(name="@mate", is_local=False)
        self.assertEqual(picks_text(entry), ["@mate: Verse: Swift Gale"])

    def test_two_verses(self):
        entry = _entry(("@me", [["verse", "Flame Aura", 1, ""], SWIFT_GALE]))
        self.assertEqual(picks_text(entry), ["Verses: Flame Aura, Swift Gale"])

    def test_the_pane_shows_six_visions_and_the_copy_all(self):
        entry = _entry(("@me", VISIONS))
        page, text = _page(entry)
        self.assertIn("Visions: Focused Efforts ×2, Lasting Harm, Lethal Sorcery, Mystical Ward, "
                      "Persistent Pain, Something New, +2 more", text)
        self.assertNotIn("Targeted Ire", text)
        self.assertIn(f'href="{PICK_HREF}0/more"', page)
        copied = render_plain_text(entry)
        self.assertIn("Something New, Targeted Ire, Thaumic Boom ×3", copied)
        self.assertNotIn("more", copied)
        # Six are six: nothing is left to say
        page, text = _page(_entry(("@me", VISIONS[:6])))
        self.assertNotIn(" more", text)

    def test_the_hovers(self):
        entry = _entry(("@me", [SWIFT_GALE]), ("@mate", VISIONS))
        tips = picks_tooltips(entry)
        page, _text = _page(entry)
        self.assertEqual(tips[f"{PICK_HREF}0/0"], "<b>Swift Gale</b><br>Small ice storms")
        self.assertEqual(tips[f"{PICK_HREF}1/0"], "<b>Focused Efforts ×2</b><br>More status effects")
        self.assertEqual(tips[f"{PICK_HREF}1/more"],
                         "<b>Targeted Ire</b>: More &lt;boss&gt; damage<br><b>Thaumic Boom ×3</b>: Louder")
        # Every link of the page has a hover and the other way round; a
        # pick with no text is no link
        self.assertEqual(set(re.findall(rf'href="({PICK_HREF}[^"]+)"', page)), set(tips))
        self.assertNotIn(f"{PICK_HREF}1/5", tips)

    def test_the_rest_with_no_text_is_named_all_the_same(self):
        tips = picks_tooltips(_entry(("@me", VISIONS[:5] + VISIONS[6:] + [VISIONS[5]])))
        self.assertEqual(tips[f"{PICK_HREF}0/more"], "<b>Thaumic Boom ×3</b>: Louder<br><b>Something New</b>")

    def test_nothing_held(self):
        self.assertEqual(picks_text(_entry(("@me", []))), ["Verses and Visions: none"])
        # Of a partner the log leaves out two Verses, so their "none" says
        # whose word it is
        self.assertEqual(picks_text(_entry(("@me", []), ("@mate", []))),
                         ["Verses and Visions: none in the log"])
        self.assertIn("Verses and Visions: none in the log",
                      _page(_entry(("@me", []), ("@mate", [])))[1])
        self.assertEqual(picks_text(_entry(("@me", []), ("@mate", []), side_room=True)),
                         ["Verses and Visions: none (side room)"])
        self.assertIn("Verses and Visions: none (side room)",
                      _page(_entry(("@me", []), side_room=True))[1])
        self.assertEqual(picks_text(_entry(("@me", [SWIFT_GALE]), ("@mate", []))),
                         ["@me: Verse: Swift Gale", "@mate: none in the log"])
        self.assertIn("@mate  none in the log",
                      _page(_entry(("@me", [SWIFT_GALE]), ("@mate", [])))[1])
        self.assertEqual(picks_text(_entry(("@me", []), ("@mate", VISIONS[:1]))),
                         ["@me: none", "@mate: Vision: Focused Efforts ×2"])

    def test_no_line_without_the_field_or_without_a_player(self):
        entry = _entry()
        self.assertEqual(picks_text(entry), [])
        self.assertNotIn("Vis", _page(entry)[1])
        entry.verses_visions = None
        self.assertEqual((picks_text(entry), picks_tooltips(entry)), ([], {}))
        self.assertNotIn("Vis", _page(entry)[1])
        self.assertNotIn("Vis", render_plain_text(entry))

        class Old:  # an entry from before the field
            pass
        self.assertEqual((picks_text(Old()), picks_tooltips(Old())), ([], {}))

    def test_hide_names_hides_the_partner(self):
        entry = _entry(("@me", [SWIFT_GALE]), ("@mate", VISIONS))
        names = NameMask.for_entry(entry, True)
        page, text = _page(entry, names)
        for shown in (page, text, render_plain_text(entry, names=names),
                      "".join(picks_tooltips(entry).values())):
            self.assertNotIn("mate", shown)
        self.assertIn("@me  Verse: Swift Gale", text)
        self.assertIn("@▒▒▒▒: Visions: Focused Efforts", render_plain_text(entry, names=names))


@unittest.skipUnless(HAVE_QT, "PySide6 not installed")
class TestTheWindow(unittest.TestCase):

    def test_the_fight_pane_gets_the_hovers(self):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        global _app  # kept: a freed QApplication would break the next test's windows
        _app = app = QApplication.instance() or QApplication([])
        fight, = _fights(ARCHIVE + _fight(10000, {"192667": 1, "200904": 2}, {"200020": 1}))
        with tempfile.TemporaryDirectory() as tmp:
            config = AppConfig(path=Path(tmp) / "config.json")
            config.set("log_path", str(Path(tmp) / "Encounter.log"))
            win = MainWindow(config)
            try:
                win.worker_thread.quit()
                win.worker_thread.wait(3000)
                app.processEvents()  # the worker's queued start-up signals
                win._on_fight_completed(fight)
                win.history_list.select_fight(0)
                shown = win.fight_view._tooltips
                for href, tip in picks_tooltips(fight).items():
                    self.assertEqual(shown.get(href), tip)
                self.assertIn(f"{PICK_HREF}0/0", shown)
            finally:
                win.close()


if __name__ == "__main__":
    unittest.main()
