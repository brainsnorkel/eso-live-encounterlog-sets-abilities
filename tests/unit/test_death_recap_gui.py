#!/usr/bin/env python3
"""Death recap in the GUI (offscreen Qt): the button on a dead player's row,
its hover summary, click routing, and the recap window."""

import os
import tempfile
import unittest
from pathlib import Path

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


def _row(offset_ms, kind, result, source, ability, amount, health, icon='',
         overflow=0, absorbed=0, shields=()):
    return {
        'offset_ms': offset_ms, 'kind': kind, 'result': result, 'source': source,
        'ability': ability, 'ability_id': '1', 'icon': icon, 'amount': amount,
        'overflow': overflow, 'absorbed': absorbed, 'shields': list(shields),
        'health': health, 'max_health': 18678,
    }


def _death(unit_id, name, time_ms, killer, ability, events, icon=''):
    return {'unit_id': unit_id, 'name': name, 'time_ms': time_ms, 'killer': killer,
            'ability': ability, 'ability_id': '9', 'icon': icon,
            'max_health': 18678, 'events': events}


def _player(unit_id, name):
    return {'role': 'D', 'name': name, 'class_abbr': 'NB', 'dps': 1000.0,
            'dmg_pct': 50.0, 'h': 20000, 'm': 30000, 's': 15000, 'unit_id': unit_id,
            'sets': [], 'all_sets': [], 'skill_lines': [], 'class_lines': [],
            'front_bar': [], 'back_bar': [], 'front_bar_slots': [], 'back_bar_slots': []}


def _entry_with_deaths():
    """@tester dies twice, @friend survives, and a player the table does not
    list (no build logged for them) dies once."""
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = 'Sharpfang'
    entry.zone_name = 'Moonlit Cove'
    entry.timestamp = '2026-10-03 16:54:04'
    entry.players = [_player('1', '@tester'), _player('2', '@friend')]
    first = _death('1', '@tester', 54000, 'Sharpfang', 'Slap', [
        _row(-3200, 'damage', 'BLOCKED_DAMAGE', 'Sharpfang', 'Swinging Cleave', 2102, 6413,
             icon='death_recap_test', absorbed=5603, shields=['Bone Shield']),
        _row(-1500, 'heal', 'HOT_TICK', '@friend', 'Radiating Regeneration', 2500, 8913),
        _row(-900, 'avoided', 'DODGED', 'Sharpfang', 'Tremor', 0, 8913),
        _row(-400, 'heal_absorbed', 'HEAL_ABSORBED', '@friend', 'Hindered', 1328, 8913),
        _row(1, 'damage', 'DAMAGE', 'Sharpfang', 'Slap', 8913, 0,
             icon='death_recap_test', overflow=4983),
    ], icon='death_recap_test')
    second = _death('1', '@tester', 95000, '', 'Fall Snare', [
        _row(0, 'damage', 'FALL_DAMAGE', '', 'Fall Snare', 9000, 0),
    ])
    stranger = _death('77', '@passerby', 61000, 'Sharpfang', 'Tremor', [])
    entry.death_recaps = [first, stranger, second]
    entry.deaths = 3
    return entry


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class DeathRecapGuiTestCase(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        self.icons_root = Path(self.tmp.name)
        from PySide6.QtGui import QColor, QImage
        image = QImage(40, 40, QImage.Format_ARGB32)
        image.fill(QColor('red'))
        self.assertTrue(image.save(str(self.icons_root / 'death_recap_test.png')))

    def tearDown(self):
        self.tmp.cleanup()

    def _cache(self):
        from gui.icon_cache import IconCache
        return IconCache(self.icons_root)


class TestDeathButtonInFightView(DeathRecapGuiTestCase):

    def test_dead_players_get_a_button_and_survivors_do_not(self):
        from gui.fight_render import render_html
        for detailed in (True, False):
            html = render_html(_entry_with_deaths(), detailed=detailed)
            tester_row = html[html.index('@tester'):html.index('@friend')]
            self.assertIn('href="esolog:deaths/1"', tester_row)
            self.assertIn('☠ ×2', tester_row)
            friend_row = html[html.index('@friend'):html.index('</table>')]
            self.assertNotIn('esolog:deaths', friend_row)
        self.assertNotIn('esolog:deaths', render_html(_entry_no_deaths(), detailed=True))

    def test_deaths_of_unlisted_players_are_still_reachable(self):
        from gui.fight_render import render_html
        html = render_html(_entry_with_deaths(), detailed=True)
        tail = html[html.index('</table>'):]
        self.assertIn('Also died:', tail)
        self.assertIn('href="esolog:deaths/77"', tail)
        self.assertIn('@passerby', tail)
        self.assertNotIn('Also died', render_html(_entry_no_deaths(), detailed=True))

    def test_hover_summarises_each_death(self):
        from gui.death_render import death_tooltips
        tips = death_tooltips(_entry_with_deaths())
        # Each player's chip, and the header's Deaths N (issue #196)
        self.assertEqual(set(tips), {'esolog:deaths/1', 'esolog:deaths/77', 'esolog:fightdeaths/'})
        self.assertIn('on the Deaths tab', tips['esolog:fightdeaths/'])
        tip = tips['esolog:deaths/1']
        self.assertIn('@tester: 2 deaths', tip)
        self.assertIn('0:54', tip)
        self.assertIn('Slap (Sharpfang)', tip)
        self.assertIn('1:35', tip)
        self.assertIn('Fall Snare', tip)       # no killer named: ability alone
        self.assertNotIn('Fall Snare (', tip)
        self.assertIn('@passerby: 1 death<', tips['esolog:deaths/77'])
        self.assertEqual(death_tooltips(_entry_no_deaths()), {})

    def test_click_is_announced_with_the_players_unit_id(self):
        from PySide6.QtCore import QUrl
        from gui.fight_view import FightView
        opened, requested = [], []
        view = FightView(icons=self._cache(),
                         open_external=lambda url: opened.append(url.toString()) or True)
        view.death_recap_requested.connect(requested.append)
        view.anchorClicked.emit(QUrl('esolog:deaths/77'))
        view.anchorClicked.emit(QUrl('esolog:ability/99'))
        view.anchorClicked.emit(QUrl('https://eso-hub.com/en/skills/x/y/z'))
        self.assertEqual(requested, ['77'])
        self.assertEqual(opened, ['https://eso-hub.com/en/skills/x/y/z'])


class TestDeathCueInHistoryList(DeathRecapGuiTestCase):
    """Fights in which a player died carry "☠" after their name."""

    def test_cue_follows_the_boss_name_only_when_someone_died(self):
        from gui.fight_render import summary_line
        died, clean = _entry_with_deaths(), _entry_no_deaths()
        self.assertTrue(summary_line(died, death_cue=True).startswith('Sharpfang ☠ · '))
        self.assertEqual(summary_line(died, death_cue=True).count('☠'), 1)
        self.assertNotIn('☠', summary_line(clean, death_cue=True))
        # A fight with no boss or mob name: the cue follows the duration
        died.boss_name = ''
        died.duration_s = 39.0
        self.assertTrue(summary_line(died, death_cue=True).startswith('39s ☠ · '))

    def test_clipboard_copy_carries_no_cue(self):
        from gui.fight_render import render_plain_text, summary_line
        died = _entry_with_deaths()
        self.assertNotIn('☠', summary_line(died))
        self.assertNotIn('☠', render_plain_text(died))

    def test_history_list_marks_fights_with_deaths(self):
        from app_config import AppConfig
        from gui.main_window import MainWindow
        config = AppConfig(path=self.icons_root / 'config.json')
        config.set('log_path', str(self.icons_root / 'Encounter.log'))
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        try:
            win._on_fight_completed(_entry_no_deaths())
            win._on_fight_completed(_entry_with_deaths())
            texts = [win.history_list.fight_item(i).text() for i in range(2)]
            self.assertNotIn('☠', texts[0])
            self.assertTrue(texts[1].startswith('Sharpfang ☠ · '))
            # Review mode builds its list the same way
            win._on_review_loaded('old.log', [_entry_with_deaths(), _entry_no_deaths()])
            texts = [win.history_list.fight_item(i).text() for i in range(2)]
            self.assertIn('☠', texts[0])
            self.assertNotIn('☠', texts[1])
        finally:
            win.close()


class TestRecapRendering(DeathRecapGuiTestCase):

    def _html(self, unit_id='1', **kwargs):
        from gui.death_render import render_death_recap_html
        return render_death_recap_html(_entry_with_deaths(), unit_id,
                                       icons=self._cache(), **kwargs)

    def test_a_death_with_no_death_line_says_so(self):
        """Issue #221: a death counted from the player's health reaching 0,
        its killer the last hit they took."""
        from death_recap import HEALTH_CAUSE
        from gui.death_render import NO_DEATH_LINE, render_death_recap_html
        entry = _entry_with_deaths()
        self.assertNotIn(NO_DEATH_LINE, render_death_recap_html(entry, '1'))
        entry.death_recaps[0]['cause'] = HEALTH_CAUSE
        self.assertIn(NO_DEATH_LINE, render_death_recap_html(entry, '1'))

    def test_each_death_has_its_chronology(self):
        html = self._html()
        self.assertIn('@tester', html)
        self.assertIn('Sharpfang · Moonlit Cove · 2026-10-03 16:54:04', html)
        first, second = html.index('Death 1 of 2'), html.index('Death 2 of 2')
        self.assertLess(first, second)
        one, two = html[first:second], html[second:]
        self.assertIn('0:54 into the fight', one)
        self.assertIn('18,678 max health', one)
        # Rows in log order: cleave, heal, dodge, absorbed heal, killing blow
        order = [one.index(text) for text in
                 ('>Swinging Cleave<', '>Radiating Regeneration<', '>Tremor<',
                  '>Hindered<', '>Slap</td>')]
        self.assertEqual(order, sorted(order))
        self.assertIn('-3.2s', one)
        self.assertIn('1:35 into the fight', two)
        self.assertNotIn('@passerby', html)   # another player's death

    def test_damage_rows_say_how_the_hit_was_taken(self):
        one = self._html()
        self.assertIn('Blocked', one)
        self.assertIn('5,603 absorbed by Bone Shield', one)
        self.assertIn('>2,102<', one)
        self.assertIn('Dodged', one)
        self.assertIn('4,983 overkill', one)
        self.assertIn('>8,913<', one)
        self.assertIn('Fall', one)

    def test_heals_show_their_source_and_what_was_absorbed(self):
        html = self._html()
        self.assertIn('+2,500', html)
        self.assertIn('HoT', html)
        self.assertIn('>@friend<', html)
        self.assertIn('Heal absorbed', html)
        self.assertIn('>1,328<', html)

    def test_killer_line_and_missing_source(self):
        html = self._html()
        one, two = html.split('Death 2 of 2')
        self.assertRegex(one, r'Killed by <b>.*Slap</b>.*from</span> Sharpfang')
        # The log named no unit for the fall: no "from", and a dash as source
        self.assertIn('Killed by <b>Fall Snare</b></p>', two)
        self.assertIn('>–<', two)

    def test_health_after_each_event_with_its_share_of_max(self):
        html = self._html()
        self.assertIn('>6,413</span>', html)
        self.assertIn('>34%</span>', html)
        self.assertIn('>0</span>', html)

    def test_bundled_icons_are_drawn_and_missing_ones_are_not(self):
        html = self._html()
        self.assertEqual(html.count('<img src="icon:death_recap_test"'), 3)  # 2 rows + killer line
        self.assertNotIn('<img src="icon:"', html)
        from gui.death_render import render_death_recap_html
        self.assertNotIn('<img', render_death_recap_html(_entry_with_deaths(), '1'))

    def test_death_with_nothing_logged_before_it(self):
        html = self._html(unit_id='77')
        self.assertIn('Death 1 of 1', html)
        self.assertIn('No damage or healing was logged in the 5 seconds', html)
        self.assertNotIn('<table', html)

    def test_the_players_own_casts_sit_among_the_rows(self):
        """Issue #214: the dying player's casts in the window, by time:
        'Cast', with an extra's kind, and no health, source or amount."""
        from gui.death_render import render_death_recap_html
        entry = _entry_with_deaths()
        self.assertIn('Damage and healing in the', render_death_recap_html(entry, '1'))
        entry.death_recaps[0]['casts'] = [
            {'offset_ms': -2000, 'ability_id': '2', 'ability': 'Crystal Fragments',
             'icon': 'death_recap_test', 'extra': ''},
            {'offset_ms': -600, 'ability_id': '3', 'ability': 'Light Attack (Lightning)',
             'icon': '', 'extra': 'light'},
        ]
        html = render_death_recap_html(entry, '1', icons=self._cache())
        self.assertIn("Damage, healing and the player's own casts in the", html)
        one = html[:html.index('Death 2 of 2')]
        order = [one.index(text) for text in
                 ('>Swinging Cleave<', '>Crystal Fragments<', '>Radiating Regeneration<',
                  '>Tremor<', '>Light Attack (Lightning)<', '>Hindered<')]
        self.assertEqual(order, sorted(order))
        self.assertIn('>Cast<', one)
        self.assertIn('>Cast · light attack<', one)
        self.assertIn('-2.0s', one)
        # The cast's icon beside the killer line's and the two rows'
        self.assertEqual(one.count('<img src="icon:death_recap_test"'), 4)

    def test_every_extra_kind_has_its_label(self):
        """A kind added to casts.EXTRA_KINDS needs its word in the recap's
        Result column too."""
        import casts
        from gui.death_render import CAST_KIND_LABELS
        self.assertEqual(set(CAST_KIND_LABELS), {kind for kind, _ids in casts.EXTRA_KINDS})

    def test_casts_with_no_hit_or_heal_still_make_a_table(self):
        from gui.death_render import render_death_recap_html
        entry = _entry_with_deaths()
        entry.death_recaps[1]['casts'] = [
            {'offset_ms': -1000, 'ability_id': '2', 'ability': 'Crystal Fragments',
             'icon': '', 'extra': ''}]
        html = render_death_recap_html(entry, '77')
        self.assertIn('>Crystal Fragments<', html)
        self.assertIn('<table', html)
        self.assertIn('No damage or healing was logged in the 5 seconds', html)

    def test_themes_use_different_colors(self):
        self.assertNotEqual(self._html(dark=True), self._html(dark=False))

    def test_names_are_escaped(self):
        from gui.death_render import death_tooltips, render_death_recap_html
        from gui.fight_render import render_html
        entry = _entry_with_deaths()
        entry.death_recaps[1]['name'] = '<b>@x</b>'
        entry.death_recaps[1]['ability'] = 'A<i>'
        self.assertNotIn('<b>@x</b>', render_html(entry, detailed=True))
        self.assertNotIn('<b>@x</b>:', death_tooltips(entry)['esolog:deaths/77'])
        self.assertIn('A&lt;i&gt;', render_death_recap_html(entry, '77'))


def _krow(offset_ms, kind, result, source, ability, amount, health, damage_type='PHYSICAL',
          area=False, rule='none', targets=0, **extra):
    """A recap row recorded with its kinds (damage_kinds)."""
    row = _row(offset_ms, kind, result, source, ability, amount, health, **extra)
    row.update({'damage_type': damage_type, 'area': area, 'area_rule': rule,
                'targets_hit': targets})
    return row


def _taken(total=310000):
    """A player's whole-fight 'taken' dict, as damage_kinds.TakenTally.snapshot writes it."""
    return {
        'total': total, 'direct': 250000, 'dot': 60000, 'fall': 0, 'area': 200000,
        'single': 110000, 'martial': 190000, 'magical': 120000, 'oblivion': 0, 'other': 0,
        'types': {'physical': 190000, 'frost': 70000, 'fire': 50000},
        'rules': {'cast': 200000, 'none': 110000}, 'blocked_through': 12000, 'absorbed': 44000,
        'avoided': 3, 'healed': 400000, 'heal_direct': 100000, 'heal_hot': 300000,
        'overheal': 900000, 'heal_absorbed': 0, 'overkill': 6100,
        'first_ms': 10000, 'last_ms': 100000,
        'abilities': [
            {'id': '166299', 'name': 'Maelstrom', 'icon': '', 'damage': 186000, 'hits': 40,
             'direct': 186000, 'dot': 0, 'fall': 0, 'area': 186000, 'single': 0,
             'types': {'physical': 186000}, 'source': 'Tideborn Taleria'},
            {'id': '175116', 'name': 'Soaked Wound', 'icon': '', 'damage': 62000, 'hits': 31,
             'direct': 0, 'dot': 62000, 'fall': 0, 'area': 0, 'single': 62000,
             'types': {'frost': 62000}, 'source': 'Tideborn Taleria'},
        ],
        'ability_count': 7,
    }


def _entry_with_kinds():
    """@tester dies twice in a fight whose rows and player dict carry the kinds."""
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = 'Tideborn Taleria'
    entry.zone_name = 'Dreadsail Reef'
    entry.timestamp = '2026-09-02 20:41:27'
    tester = _player('1', '@tester')
    tester['taken'] = _taken()
    entry.players = [tester, _player('2', '@friend')]
    first = _death('1', '@tester', 54000, 'Tideborn Taleria', 'Slap', [
        _krow(-3200, 'damage', 'BLOCKED_DAMAGE', 'Tideborn Taleria', 'Swinging Cleave', 2102, 6413,
              absorbed=5603, shields=['Bone Shield']),
        _krow(-1500, 'heal', 'HOT_TICK', '@friend', 'Radiating Regeneration', 2500, 8913,
              damage_type='GENERIC', rule='', overflow=700),
        _krow(-900, 'avoided', 'DODGED', 'Tideborn Taleria', 'Tremor', 0, 8913, rule=''),
        _krow(-400, 'heal_absorbed', 'HEAL_ABSORBED', '@friend', 'Hindered', 1328, 8913,
              damage_type='GENERIC', rule=''),
        _krow(1, 'damage', 'DAMAGE', 'Tideborn Taleria', 'Slap', 8913, 0, damage_type='FIRE',
              area=True, rule='cast', targets=8, overflow=4983),
    ])
    first['overheal'] = 700
    second = _death('1', '@tester', 95000, '', 'Soothing', [
        _krow(-2000, 'heal', 'HEAL', '@friend', 'Soothing', 900, 5000, damage_type='GENERIC',
              rule='', overflow=100),
    ])
    second['overheal'] = 100
    entry.death_recaps = [first, second]
    entry.deaths = 2
    return entry


class TestKindsInTheWindow(DeathRecapGuiTestCase):
    """The kinds summaries (damage_kinds): per death, for the whole fight,
    in the Result column, and the star links' hover text."""

    def _html(self, entry=None, unit_id='1', **kwargs):
        from gui.death_render import render_death_recap_html
        return render_death_recap_html(entry or _entry_with_kinds(), unit_id,
                                       icons=self._cache(), **kwargs)

    def test_each_death_sums_its_window(self):
        from gui.death_render import FIGHT_BLOCK_TITLE, NO_DAMAGE_IN_WINDOW
        html = self._html()
        one = html[html.index('Death 1 of 2'):html.index('Death 2 of 2')]
        self.assertIn('<b>11,015</b> damage in the last 5 seconds', one)   # 2,102 + 8,913
        # The table first, its summary under it (issue #95)
        self.assertLess(one.index('</table>'), one.index('in the last 5 seconds'))
        self.assertIn('4,983 overkill', one)
        # direct 100 / over time 0; area 81 / single 19; Martial 19 / Magical 81
        for text in ('100%', '81%', '19%'):
            self.assertIn(text, one)
        self.assertIn('fire 81% · physical 19%', one)
        self.assertIn('2,102 got through while blocking', one)
        self.assertIn('5,603 absorbed by shields', one)
        self.assertIn('1 hit avoided', one)
        self.assertIn('healed 2,500', one)
        self.assertIn('700 overheal', one)
        self.assertIn('1,328 healing absorbed', one)
        two = html[html.index('Death 2 of 2'):html.index(FIGHT_BLOCK_TITLE)]
        self.assertIn(NO_DAMAGE_IN_WINDOW, two)
        self.assertIn('healed 900', two)
        self.assertIn('100 overheal', two)
        self.assertEqual(html.count('in the last 5 seconds'), 1)   # the empty window has no bars

    def test_the_result_column_names_the_kind(self):
        html = self._html()
        self.assertIn('Hit · fire · area · hit 8 players', html)
        self.assertIn('Blocked · physical', html)
        self.assertNotIn('Dodged · ', html)

    def test_the_whole_fight_block_comes_last_and_once(self):
        from gui.death_render import FIGHT_BLOCK_TITLE
        html = self._html()
        self.assertEqual(html.count(FIGHT_BLOCK_TITLE), 1)
        # After the last death (issue #95): the deaths are what the window is for
        self.assertGreater(html.index(FIGHT_BLOCK_TITLE), html.index('Death 2 of 2'))
        block = html[html.index(FIGHT_BLOCK_TITLE):]
        self.assertIn('<b>310,000</b> damage over 1:30 of hits, first to last', block)
        self.assertIn('6,100 overkill', block)
        self.assertIn('physical 61% · frost 23% · fire 16%', block)
        self.assertIn('12,000 got through while blocking', block)
        self.assertIn('44,000 absorbed by shields', block)
        self.assertIn('3 hits avoided', block)
        self.assertIn('healed 400,000', block)
        self.assertIn('direct 100,000', block)
        self.assertIn('HoT 300,000', block)
        self.assertIn('900,000 overheal', block)
        # The abilities that hurt most, with their kinds and source
        maelstrom, soaked = block.index('Maelstrom'), block.index('Soaked Wound')
        self.assertLess(maelstrom, soaked)
        self.assertIn('>60%<', block)
        self.assertIn('direct · area · physical', block)
        self.assertIn('DoT · single target · frost', block)
        self.assertIn('Tideborn Taleria', block)
        self.assertIn('and 5 more abilities', block)

    def test_entries_from_before_the_kinds_say_so(self):
        from gui.death_render import NOT_RECORDED
        html = self._html(_entry_with_deaths())
        # One line for the fight block, one per death with rows
        self.assertEqual(html.count(NOT_RECORDED), 3)
        self.assertNotIn('in the last 5 seconds', html)

    def test_the_window_named_is_the_one_each_recap_was_built_with(self):
        # A fight recorded with Settings at 8 seconds (issue #95)
        entry = _entry_with_kinds()
        for recap in entry.death_recaps:
            recap['window_ms'] = 8000
        html = self._html(entry)
        self.assertIn('in the 8 seconds before each death', html)
        self.assertIn('damage in the last 8 seconds', html)
        self.assertNotIn('5 seconds', html)
        # A recap from before the setting existed reads as the fixed five
        self.assertIn('in the 5 seconds before each death', self._html())
        # An empty window names it too
        entry = _entry_with_deaths()
        entry.death_recaps[1]['window_ms'] = 10000   # @passerby, nothing logged
        self.assertIn('in the 10 seconds before this death', self._html(entry, unit_id='77'))

    def test_a_one_second_window_says_second(self):
        # The shortest window, from Settings at 1 (issue #133)
        entry = _entry_with_kinds()
        for recap in entry.death_recaps:
            recap['window_ms'] = 1000
        html = self._html(entry)
        self.assertIn('in the 1 second before each death', html)
        self.assertIn('damage in the last 1 second', html)
        self.assertNotIn('1 seconds', html)
        entry = _entry_with_deaths()
        entry.death_recaps[1]['window_ms'] = 1000   # @passerby, nothing logged
        self.assertIn('in the 1 second before this death', self._html(entry, unit_id='77'))

    def test_sides_link_to_their_stars_with_hover_text(self):
        from damage_kinds import stars_for
        from gui.death_render import kind_tooltips
        html = self._html()
        resolve = stars_for('taken', 'dot')[0]['url']
        self.assertIn(f'href="{resolve}"', html)
        tips = kind_tooltips()
        tip = tips[resolve]
        self.assertIn('Warfare stars for DoT damage taken', tip)
        self.assertIn('Enduring Resolve', tip)
        self.assertIn('Preparation', tip)
        self.assertIn('eso-hub.com', tip)
        self.assertNotIn('Thaumaturge', tip)
        dealt = stars_for('dealt', 'dot')[0]['url']
        self.assertIn('Thaumaturge', tips[dealt])
        self.assertNotIn('Preparation', tips[dealt])
        hot = tips[stars_for('heal', 'dot')[0]['url']]
        self.assertIn('Swift Renewal', hot)
        self.assertIn('Warfare stars for healing over time (HoT)', hot)

    def test_a_click_on_a_star_opens_its_page(self):
        from PySide6.QtCore import QUrl
        from damage_kinds import stars_for
        from gui.fight_view import FightView
        opened = []
        view = FightView(icons=self._cache(),
                         open_external=lambda url: opened.append(url.toString()) or True)
        url = stars_for('taken', 'area')[0]['url']
        view.anchorClicked.emit(QUrl(url))
        self.assertEqual(opened, [url])

    def test_themes_differ_and_names_are_escaped(self):
        self.assertNotEqual(self._html(dark=True), self._html(dark=False))
        entry = _entry_with_kinds()
        entry.players[0]['taken']['abilities'][0]['name'] = '<b>Mael</b>'
        self.assertIn('&lt;b&gt;Mael&lt;/b&gt;', self._html(entry))

    def test_the_window_serves_the_star_hover_text(self):
        """The player window's Deaths tab serves the star links' hover text,
        and ends with the line to the Damage taken tab, which holds the
        whole fight, where the recap window ended with a block of it
        (decision 4, issue #196)."""
        from PySide6.QtCore import QUrl

        from damage_kinds import stars_for
        from gui.death_render import FIGHT_BLOCK_TITLE, FIGHT_LINK_LEAD, FIGHT_LINK_TEXT
        from gui.player_window import DEATHS_TAB, TAKEN_TAB, PlayerWindow
        window = PlayerWindow(icons=self._cache())
        try:
            window.open(_entry_with_kinds(), '1', DEATHS_TAB, dark=False)
            view = window.view(DEATHS_TAB)
            url = stars_for('taken', 'dot')[0]['url']
            self.assertIn('Enduring Resolve', view._tooltips.get(url, ''))
            text = view.toPlainText()
            self.assertNotIn(FIGHT_BLOCK_TITLE, text)
            self.assertTrue(text.rstrip().endswith(f'{FIGHT_LINK_LEAD} {FIGHT_LINK_TEXT}'))
            view.anchorClicked.emit(QUrl('esolog:taken/1'))
            self.assertEqual(window.current_tab(), TAKEN_TAB)
            self.assertIn('310,000 damage taken', window.view(TAKEN_TAB).toPlainText())
        finally:
            window.close()
            window.deleteLater()


class TestRecapWindow(DeathRecapGuiTestCase):

    def _window(self):
        from app_config import AppConfig
        from gui.icon_cache import IconCache
        from gui.main_window import MainWindow
        config = AppConfig(path=self.icons_root / 'config.json')
        config.set('log_path', str(self.icons_root / 'Encounter.log'))
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        win.fight_view.icons = IconCache(self.icons_root)
        return win

    def test_button_click_opens_the_players_recap(self):
        """The skull opens the player window's Deaths tab, where the recap
        window was (issue #196)."""
        from PySide6.QtCore import QUrl

        from gui.player_window import DEATHS_TAB
        win = self._window()
        try:
            win._on_fight_completed(_entry_with_deaths())
            win.history_list.select_fight(0)
            self.assertIn('☠', win.fight_view.toPlainText())
            self.assertIsNone(win._player_window)

            win.fight_view.anchorClicked.emit(QUrl('esolog:deaths/1'))
            dialog = win._player_window
            self.assertTrue(dialog.isVisible())
            self.assertEqual(dialog.current_tab(), DEATHS_TAB)
            self.assertIn('@tester', dialog.windowTitle())
            page = dialog.view(DEATHS_TAB)
            text = page.toPlainText()
            for expected in ('Death 1 of 2', 'Death 2 of 2', 'Swinging Cleave',
                             'Sharpfang', 'Bone Shield', 'overkill'):
                self.assertIn(expected, text)

            # Another player's button reuses the window
            win.fight_view.anchorClicked.emit(QUrl('esolog:deaths/77'))
            self.assertIs(win._player_window, dialog)
            self.assertIn('@passerby', dialog.windowTitle())
            self.assertIn('Death 1 of 1', page.toPlainText())
        finally:
            win.close()

    def test_a_recap_redrawn_twice_before_the_step_keeps_its_place(self):
        """The recap window redrawn, its bar moved before the step after
        layout has run, and redrawn again, two fight updates in the same
        pass say: it comes back where the reader had it, the step's place,
        not where the bar was meanwhile (FightView.keeping_place, issue
        #196)."""
        from PySide6.QtCore import QUrl
        win = self._window()
        try:
            win._on_fight_completed(_entry_with_deaths())
            win.history_list.select_fight(0)
            win.fight_view.anchorClicked.emit(QUrl('esolog:deaths/1'))
            from gui.player_window import DEATHS_TAB
            dialog = win._player_window
            dialog.view(DEATHS_TAB).setMaximumHeight(120)
            _app.processEvents()
            bar = dialog.view(DEATHS_TAB).verticalScrollBar()
            self.assertGreater(bar.maximum(), 0)
            kept = bar.maximum() // 2
            bar.setValue(kept)
            dialog.refresh(False)
            bar.setValue(0)
            dialog.refresh(False)
            _app.processEvents()
            self.assertEqual(bar.value(), kept)
        finally:
            win.close()

    def test_real_mouse_click_on_the_button(self):
        """End to end: a click on the rendered button, not an emitted signal."""
        from PySide6.QtCore import QPoint, Qt
        from PySide6.QtGui import QTextCursor
        from PySide6.QtTest import QTest
        win = self._window()
        try:
            win.resize(1080, 720)
            win.show()
            # Flush the worker's queued startup signals (its "waiting for
            # log" placeholder would replace the fight drawn below)
            _app.processEvents()
            win._on_fight_completed(_entry_with_deaths())
            win.history_list.select_fight(0)
            view = win.fight_view
            # The player's chip, not the header's Deaths N, which has a
            # skull too (issue #196)
            found = view._text_anchor_cursor('esolog:deaths/1')
            self.assertIsNotNone(found)
            inside = QTextCursor(view.document())
            inside.setPosition(found.selectionStart() + 1)
            self.assertEqual(inside.charFormat().anchorHref(), 'esolog:deaths/1')
            point = view.cursorRect(inside).center() + QPoint(2, 0)
            QTest.mouseClick(view.viewport(), Qt.LeftButton, Qt.NoModifier, point)
            _app.processEvents()
            from gui.player_window import DEATHS_TAB
            self.assertIsNotNone(win._player_window)
            self.assertTrue(win._player_window.isVisible())
            self.assertIn('Death 1 of 2', win._player_window.view(DEATHS_TAB).toPlainText())
        finally:
            win.close()

    def test_button_hover_works_in_both_views(self):
        win = self._window()
        try:
            win._on_fight_completed(_entry_with_deaths())
            win.history_list.select_fight(0)
            self.assertIn('esolog:deaths/1', win.fight_view._tooltips)
            win.detail_action.setChecked(False)
            self.assertIn('☠', win.fight_view.toPlainText())
            self.assertIn('esolog:deaths/1', win.fight_view._tooltips)
        finally:
            win.close()

    def test_fight_on_screen_redraws_when_a_late_death_arrives(self):
        win = self._window()
        try:
            entry = _entry_no_deaths()
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            self.assertNotIn('☠', win.fight_view.toPlainText())
            self.assertIn('Deaths 0', win.fight_view.toPlainText())
            self.assertNotIn('☠', win.history_list.fight_item(0).text())

            entry.deaths = 1
            entry.death_recaps = [_death('1', '@tester', 20085, 'Sharpfang', 'Slap', [])]
            win._on_fight_updated(entry)
            self.assertIn('☠', win.fight_view.toPlainText())
            self.assertIn('Deaths 1', win.fight_view.toPlainText())
            self.assertTrue(win.history_list.fight_item(0).text().startswith('Sharpfang ☠ '))

            # An update for a fight that is not on screen leaves the pane
            # alone, but its history line still gets the cue
            other = _entry_no_deaths()
            win._on_fight_completed(other)
            win.history_list.select_fight(1)
            shown = win.fight_view.toHtml()
            win.history_list.fight_item(0).setText('stale')
            win._on_fight_updated(entry)
            self.assertEqual(win.fight_view.toHtml(), shown)
            self.assertTrue(win.history_list.fight_item(0).text().startswith('Sharpfang ☠ '))
            self.assertNotIn('☠', win.history_list.fight_item(1).text())

            # A fight the list does not hold (the live one, while reviewing
            # another log) is ignored
            win._on_fight_updated(_entry_with_deaths())
            self.assertNotIn('☠', win.history_list.fight_item(1).text())
        finally:
            win.close()

    def test_fight_the_game_cut_in_two_stays_one_history_line(self):
        """The engine reports the first part as a fight, then the same entry
        again once the fight has really ended."""
        win = self._window()
        try:
            entry = _entry_no_deaths()
            entry.duration_s, entry.group_dps = 66.8, 544635.0
            win._on_fight_completed(entry)
            win.history_list.select_fight(0)
            self.assertIn(' · 1:07 · 544.6k gdps · ', win.history_list.fight_item(0).text())

            entry.duration_s, entry.group_dps, entry.deaths = 129.5, 558974.0, 2
            win._on_fight_updated(entry)
            self.assertEqual(win.history_list.fight_count(), 1)
            self.assertEqual(win.history_list.current_fight_index(), 0)
            self.assertTrue(win.history_list.fight_item(0).text().startswith(
                'Sharpfang ☠ · 2:10 · 559.0k gdps · '))
            shown = win.fight_view.toPlainText()
            self.assertIn('2:10', shown)
            self.assertNotIn('1:07', shown)
        finally:
            win.close()

    def test_open_recap_follows_a_theme_switch(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QColor, QPalette
        from gui.death_render import _THEMES
        win = self._window()
        try:
            win._on_fight_completed(_entry_with_deaths())
            win.history_list.select_fight(0)
            win.fight_view.anchorClicked.emit(QUrl('esolog:deaths/1'))
            from gui.player_window import DEATHS_TAB
            page = win._player_window.view(DEATHS_TAB)
            self.assertIn(_THEMES[False]['damage'], page.toHtml())

            palette = QPalette()
            for group in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
                palette.setColor(group, QPalette.Window, QColor('#1e1e1e'))
                palette.setColor(group, QPalette.WindowText, QColor('#eeeeee'))
            win.setPalette(palette)
            win._on_theme_maybe_changed()
            self.assertIn(_THEMES[True]['damage'], page.toHtml())
            self.assertNotIn(_THEMES[False]['damage'], page.toHtml())
        finally:
            win.close()


EPOCH_MS = 1755729685851
_BOSS = "70,287485/287485,0/0,0/0,0/0,0/0,0,0.6,0.4,2.3"
_NO_UNIT = "0,0/0,0/0,0/0,0/0,0/0,0,0.0000,0.0000,0.0000"
_DEAD_PLAYER = "1,0/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"
_LIVE_PLAYER = "1,15000/20000,26657/26657,13021/13021,500/500,1000/1000,0,0.2,0.5,5.5"


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestLiveTail(DeathRecapGuiTestCase):
    """The engine worker tailing a growing log, as in a live session."""

    def _append(self, lines):
        with open(self.log, 'a', encoding='utf-8') as f:
            for line in lines:
                f.write(line + '\n')

    def test_death_written_after_end_combat_arrives_as_a_fight_update(self):
        from app_config import AppConfig
        from gui.engine_worker import EngineWorker
        self.log = self.icons_root / 'Encounter.log'
        config = AppConfig(path=self.icons_root / 'config.json')
        config.set('log_path', str(self.log))
        config.set('update.check_enabled', False)
        self._append([f'5,BEGIN_LOG,{EPOCH_MS},15,"NA Megaserver","en","eso.live.11.1"'])
        worker = EngineWorker(config)
        completed, updated = [], []
        worker.fight_completed.connect(completed.append)
        worker.fight_updated.connect(updated.append)
        worker.start()
        try:
            self._append([
                '1000,ZONE_CHANGED,1301,"Coral Aerie",VETERAN',
                '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,117,7,"Beam Hal","@brainsnorkel",17085246191555785013,50,3084,0,PLAYER_ALLY,T',
                '2500,UNIT_ADDED,70,MONSTER,F,0,105634,F,0,0,"Test Boss","",0,50,160,0,HOSTILE,F',
                '2600,ABILITY_INFO,12437,"Toppling Blow","/esoui/art/icons/death_recap_test.dds",F,T',
                '10000,BEGIN_COMBAT',
                f'19900,COMBAT_EVENT,DAMAGE,PHYSICAL,1,719,1224,900,12437,{_BOSS},{_DEAD_PLAYER}',
                '20000,END_COMBAT',
            ])
            worker._poll()
            _app.processEvents()
            self.assertEqual(len(completed), 1)
            self.assertEqual((completed[0].deaths, completed[0].death_recaps), (0, []))
            self.assertEqual(updated, [])

            # The DIED line lands in a later poll than the fight it belongs to
            self._append([f'20085,COMBAT_EVENT,DIED,PHYSICAL,0,0,0,901,12437,{_NO_UNIT},{_DEAD_PLAYER}'])
            worker._poll()
            _app.processEvents()
            self.assertEqual(len(updated), 1)
            self.assertIs(updated[0], completed[0])
            self.assertEqual(completed[0].deaths, 1)
            recap = completed[0].death_recaps[0]
            self.assertEqual((recap['name'], recap['killer'], recap['ability']),
                             ('@brainsnorkel', 'Test Boss', 'Toppling Blow'))
            self.assertEqual([(r['amount'], r['overflow']) for r in recap['events']],
                             [(719, 1224)])
        finally:
            worker.stop()

    def test_a_death_after_end_combat_redraws_an_open_recap_of_that_fight(self):
        """The player died in the fight, was raised, and died again as the
        wipe ended: the second DIED is written after END_COMBAT, in a later
        poll. The recap window already open on that fight redraws with it
        (issue #196); it went on showing one death."""
        from PySide6.QtCore import QUrl

        from app_config import AppConfig
        from gui.engine_worker import EngineWorker
        from gui.icon_cache import IconCache
        from gui.main_window import MainWindow
        self.log = self.icons_root / 'Encounter.log'
        config = AppConfig(path=self.icons_root / 'config.json')
        config.set('log_path', str(self.log))
        config.set('update.check_enabled', False)
        self._append([f'5,BEGIN_LOG,{EPOCH_MS},15,"NA Megaserver","en","eso.live.11.1"'])
        win = MainWindow(config)
        win.worker_thread.quit()
        win.worker_thread.wait(3000)
        win.fight_view.icons = IconCache(self.icons_root)
        _app.processEvents()  # the window's own worker's startup signals
        # The engine tailing the log, connected to the window as the
        # window's own worker is
        worker = EngineWorker(config)
        worker.fight_completed.connect(win._on_fight_completed)
        worker.fight_updated.connect(win._on_fight_updated)
        worker.start()
        try:
            self._append([
                '1000,ZONE_CHANGED,1301,"Coral Aerie",VETERAN',
                '2000,UNIT_ADDED,1,PLAYER,T,1,0,F,117,7,"Beam Hal","@brainsnorkel",17085246191555785013,50,3084,0,PLAYER_ALLY,T',
                '2500,UNIT_ADDED,70,MONSTER,F,0,105634,F,0,0,"Test Boss","",0,50,160,0,HOSTILE,F',
                '2600,ABILITY_INFO,12437,"Toppling Blow","/esoui/art/icons/death_recap_test.dds",F,T',
                '10000,BEGIN_COMBAT',
                f'14900,COMBAT_EVENT,DAMAGE,PHYSICAL,1,900,300,800,12437,{_BOSS},{_DEAD_PLAYER}',
                f'15000,COMBAT_EVENT,DIED,PHYSICAL,0,0,0,801,12437,{_NO_UNIT},{_DEAD_PLAYER}',
                f'17000,COMBAT_EVENT,DAMAGE,PHYSICAL,1,1000,0,850,12437,{_BOSS},{_LIVE_PLAYER}',
                f'19900,COMBAT_EVENT,DAMAGE,PHYSICAL,1,719,1224,900,12437,{_BOSS},{_DEAD_PLAYER}',
                '20000,END_COMBAT',
            ])
            worker._poll()
            _app.processEvents()
            entry = win.history_list.current_entry()
            self.assertIsNotNone(entry)
            self.assertEqual(entry.deaths, 1)
            win.fight_view.anchorClicked.emit(QUrl('esolog:deaths/1'))
            from gui.player_window import DEATHS_TAB
            recap = win._player_window
            self.assertIs(recap.entry, entry)
            self.assertIn('Death 1 of 1', recap.view(DEATHS_TAB).toPlainText())

            self._append([f'20085,COMBAT_EVENT,DIED,PHYSICAL,0,0,0,901,12437,{_NO_UNIT},{_DEAD_PLAYER}'])
            worker._poll()
            _app.processEvents()
            self.assertEqual(entry.deaths, 2)
            self.assertIs(win.history_list.current_entry(), entry)
            text = recap.view(DEATHS_TAB).toPlainText()
            self.assertIn('Death 2 of 2', text)
            self.assertNotIn('Death 1 of 1', text)
            self.assertIn('Death recap – @brainsnorkel', recap.windowTitle())
        finally:
            worker.stop()
            win.close()


def _located(entry):
    """*entry* with a locator whose session is known, as the engine gives
    a fight since issue #214 (fight_locator)."""
    from fight_locator import FightLocator
    entry.locator = FightLocator(
        session_stamp='', session_epoch_ms=1_790_000_000_000, session_offset=0, zone_offset=0,
        begin_offset=0, end_offset=0, start_ms=20_000, end_ms=120_000, map_at_lead=None,
        units=())
    return entry


class TestPositionsLinks(DeathRecapGuiTestCase):
    """Issue #214: each death's heading ends in a link to replay where everyone
    stood at that moment, for a fight whose lines can be read again."""

    def test_each_heading_ends_in_its_replay_here_link(self):
        """After the heading's facts, in the pane's link colour: the
        death's moment, the player; none for a fight without a locator or
        whose session is not known."""
        import re

        from gui.death_render import positions_href, render_death_recap_html
        from gui.fight_render import link_color
        for dark in (False, True):
            html = render_death_recap_html(_located(_entry_with_deaths()), '1', dark=dark)
            headings = re.findall(r"<p[^>]*><a name='death-\d+'></a>.*?</p>", html)
            self.assertEqual(len(headings), 2)
            for heading, ms in zip(headings, (54000, 95000)):
                self.assertIn(f'href="{positions_href("1", ms)}"', heading)
                self.assertTrue(heading.endswith(f'color:{link_color(dark)}">Replay here</a></p>'),
                                heading)
        unknown = _located(_entry_with_deaths())
        unknown.locator = unknown.locator._replace(session_epoch_ms=None)
        for entry in (_entry_with_deaths(), unknown):
            self.assertNotIn('esolog:positions', render_death_recap_html(entry, '1'))

    def test_the_hover_names_the_moment_and_no_one(self):
        from gui.death_render import death_positions_tooltips, positions_href
        tips = death_positions_tooltips(_located(_entry_with_deaths()))
        self.assertEqual(sorted(tips), sorted([positions_href('1', 54000),
                                               positions_href('77', 61000),
                                               positions_href('1', 95000)]))
        self.assertIn('Replay here', tips[positions_href('1', 54000)])
        self.assertIn('Paused at 0:54', tips[positions_href('1', 54000)])
        self.assertTrue(all('@' not in tip for tip in tips.values()))
        self.assertEqual(death_positions_tooltips(_entry_with_deaths()), {})

    def test_the_player_window_hands_the_link_on_with_its_fight(self):
        """The link leaves the player window: it is handed on, with the
        window's fight, for the main window's positions window; the player
        window stays on its tab."""
        from PySide6.QtCore import QUrl

        from gui.death_render import positions_href
        from gui.player_window import DEATHS_TAB, PlayerWindow
        entry = _located(_entry_with_deaths())
        window = PlayerWindow(icons=self._cache())
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        asked = []
        window.positions_requested.connect(lambda *args: asked.append(args))
        window.open(entry, '1', DEATHS_TAB, dark=False)
        page = window.view(DEATHS_TAB)
        self.assertIn('Replay here', page._tooltips[positions_href('1', 95000)])
        self.assertIn('Paused at 1:35', page._tooltips[positions_href('1', 95000)])
        page.anchorClicked.emit(QUrl(positions_href('1', 95000)))
        self.assertEqual(asked, [(entry, '1', 95000)])
        self.assertEqual((window.current_tab(), window.unit_id), (DEATHS_TAB, '1'))


def _with_events(entry):
    """*entry* with its events recorded (none in them: the link needs only
    that the fight has them)."""
    import fight_events
    entry.events = fight_events.EventRecorder().fight_events(0, 1)
    return entry


class TestEventsLinks(DeathRecapGuiTestCase):
    """Issue #214: each death's heading links to the Events tab around
    that death, for a fight whose events were recorded."""

    def test_each_heading_has_its_events_link_after_positions(self):
        import re

        from gui.death_render import events_href, render_death_recap_html
        from gui.fight_render import link_color
        html = render_death_recap_html(_with_events(_located(_entry_with_deaths())), '1')
        headings = re.findall(r"<p[^>]*><a name='death-\d+'></a>.*?</p>", html)
        self.assertEqual(len(headings), 2)
        for heading, ms in zip(headings, (54000, 95000)):
            self.assertIn(f'href="{events_href(ms, "1")}"', heading)
            self.assertTrue(heading.endswith(f'color:{link_color(False)}">Events</a></p>'),
                            heading)
            self.assertLess(heading.index(">Replay here<"), heading.index(">Events<"))
        # Without a locator the Events link stands alone; without events, none
        alone = render_death_recap_html(_with_events(_entry_with_deaths()), '1')
        self.assertIn(">Events</a>", alone)
        self.assertNotIn("esolog:positions", alone)
        self.assertNotIn("esolog:events", render_death_recap_html(_entry_with_deaths(), '1'))

    def test_the_link_and_its_hover(self):
        from gui.death_render import (
            death_events_tooltips,
            events_from_href,
            events_href,
        )
        # The player whose death it is, and the moment; no player for a
        # moment that is no death (the buff strip's)
        self.assertEqual(events_from_href(events_href(95000, "1")), ("1", 95000))
        self.assertEqual(events_from_href(events_href(95000)), ("", 95000))
        self.assertIsNone(events_from_href("esolog:positions/1/95000"))
        self.assertIsNone(events_from_href("esolog:events/1/x"))
        self.assertIsNone(events_from_href("esolog:events/95000"))
        tips = death_events_tooltips(_with_events(_entry_with_deaths()))
        self.assertEqual(sorted(tips), sorted(events_href(ms, unit) for unit, ms in
                                              (("1", 54000), ("77", 61000), ("1", 95000))))
        self.assertIn("Events around 1:35", tips[events_href(95000, "1")])
        self.assertEqual(death_events_tooltips(_entry_with_deaths()), {})

    def test_the_player_window_hands_the_link_on_with_its_fight(self):
        from PySide6.QtCore import QUrl

        from gui.death_render import events_href
        from gui.player_window import DEATHS_TAB, PlayerWindow
        entry = _with_events(_entry_with_deaths())
        window = PlayerWindow(icons=self._cache())
        self.addCleanup(window.deleteLater)
        self.addCleanup(window.close)
        asked = []
        window.events_requested.connect(lambda *args: asked.append(args))
        window.open(entry, '1', DEATHS_TAB, dark=False)
        page = window.view(DEATHS_TAB)
        self.assertIn('Events around 1:35', page._tooltips[events_href(95000, '1')])
        page.anchorClicked.emit(QUrl(events_href(95000, '1')))
        self.assertEqual(asked, [(entry, '1', 95000)])
        self.assertEqual((window.current_tab(), window.unit_id), (DEATHS_TAB, '1'))


def _entry_no_deaths():
    from fight_history import FightHistoryEntry
    entry = FightHistoryEntry()
    entry.boss_name = 'Sharpfang'
    entry.zone_name = 'Moonlit Cove'
    entry.timestamp = '2026-10-03 16:54:04'
    entry.players = [_player('1', '@tester'), _player('2', '@friend')]
    return entry


if __name__ == '__main__':
    unittest.main()
