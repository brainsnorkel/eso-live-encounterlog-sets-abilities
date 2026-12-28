#!/usr/bin/env python3
"""The summary under a solo or duo fight (issue #453, gui.summary_render):
which fights get one and for which player, the three lists and the short
recap, the lengths, and the summary on the Fight page: cut to the pane,
switched between a duo's players, its links."""

import html as html_module
import os
import re
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from fight_history import FightHistoryEntry
from gui import summary_render
from gui.name_mask import NameMask

try:
    from PySide6.QtCore import QSize, Qt, QUrl
    from PySide6.QtGui import QTextDocument
    from PySide6.QtTest import QTest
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


def _damage_row(name, damage, pet=False):
    return {'id': name, 'name': name, 'icon': '', 'damage': damage, 'hits': 1, 'pet': pet}


def _source(name, *rows):
    return {'name': name, 'damage': sum(damage for _name, damage in rows),
            'abilities': [_damage_row(ability, damage) for ability, damage in rows]}


def _heal_row(name, landed, via=None):
    row = {'id': name, 'name': name, 'icon': '', 'landed': landed, 'overheal': 0, 'hits': 1,
           'hot': 0, 'direct': landed}
    return {**row, 'via': via} if via else row


def _player(unit_id, name, role='D', local=False, done=(), sources=(), heals=(), companion=False):
    p = {'role': role, 'name': name, 'class_abbr': 'NB', 'class_name': 'Nightblade',
         'is_local': local, 'dps': 1000.0, 'boss_dps': 900.0, 'dmg_pct': 50.0, 'boss_pct': 50.0,
         'h': 20000, 'm': 30000, 's': 15000, 'unit_id': unit_id,
         'sets': [], 'all_sets': [], 'skill_lines': [], 'class_lines': [],
         'front_bar': [], 'back_bar': [], 'front_bar_slots': [], 'back_bar_slots': [],
         'damage': {'abilities': [_damage_row(*row) for row in done], 'targets': []},
         'taken': {'sources': list(sources)},
         'healing_done': {'abilities': [_heal_row(*row) for row in heals],
                          'landed': sum(row[1] for row in heals), 'overheal': 0}}
    if companion:
        p.update({'companion': True, 'owner_unit_id': '1', 'role': 'C'})
    return p


def _me(**kwargs):
    return _player('1', '@me', local=True, **{
        'done': [('Flail', 600), ('Pulse', 300), ('Bear Swipe', 60, True), ('Pulse', 40)],
        'sources': [_source('Archer', ('Volley', 300), ('Shot', 50)),
                    _source('Wolf', ('Bite', 100), ('Volley', 350))],
        'heals': [('Vigor', 500), ('Vigor', 100), ('Matriarch', 80, 'pet')], **kwargs})


def _partner(**kwargs):
    return _player('2', '@partner', **{'done': [('Carnage', 5000)], **kwargs})


SHIELDS = [{'id': '5', 'name': 'Ward', 'icon': '', 'absorbed': 900, 'hits': 4,
            'by': [['1', 200], ['2', 700]]}]


def _entry(*players, deaths=(), shields=SHIELDS):
    entry = FightHistoryEntry()
    entry.boss_name = "Tho'at Replicanum"
    entry.zone_name = 'Infinite Archive'
    entry.timestamp = '2026-11-05 21:17:38'
    entry.duration_s = 100.0
    entry.players = list(players)
    entry.healing = {'players': [], 'abilities': [], 'shields': shields}
    entry.death_recaps = list(deaths)
    entry.deaths = len(entry.death_recaps)
    return entry


def _event(offset_ms, kind, ability, amount, health, source='Wolf'):
    return {'offset_ms': offset_ms, 'kind': kind, 'result': 'HEAL' if kind == 'heal' else 'DAMAGE',
            'source': source, 'ability': ability, 'ability_id': '1', 'icon': '', 'amount': amount,
            'overflow': 0, 'absorbed': 0, 'shields': [], 'health': health, 'max_health': 20000,
            'damage_type': 'PHYSICAL'}


def _death(unit_id='1', name='@me', events=None, time_ms=71000):
    return {'unit_id': unit_id, 'name': name, 'time_ms': time_ms, 'killer': 'Wolf',
            'ability': 'Bite', 'ability_id': '9', 'icon': '', 'max_health': 20000,
            'window_ms': 3000,
            'events': [_event(-2000, 'damage', 'Claw', 7000, 13000),
                       _event(0, 'damage', 'Bite', 13000, 0)] if events is None else events}


def _text(markup):
    """The words of *markup*, a cell's or a paragraph's on a line each."""
    text = re.sub(r'</(p|td|tr)>', '\n', markup)
    return html_module.unescape(re.sub('<[^>]+>', '', text)).replace('\xa0', ' ')


def _pages(entry, **kwargs):
    return list(summary_render.summary_pages(entry, **kwargs))


class TestWhichFightAndWhichPlayer(unittest.TestCase):

    def test_one_or_two_players_get_a_summary_and_three_do_not(self):
        self.assertTrue(_pages(_entry(_me())))
        self.assertTrue(_pages(_entry(_me(), _partner())))
        self.assertEqual(_pages(_entry(_me(), _partner(), _player('3', '@third'))), [])
        self.assertEqual(_pages(_entry()), [])

    def test_a_companion_is_not_a_player(self):
        companion = _player('9', "@me's Companion", companion=True)
        entry = _entry(_me(), companion, _partner(), {**companion, 'unit_id': '10'})
        self.assertEqual([p['unit_id'] for p in summary_render.summary_players(entry)], ['1', '2'])

    def test_a_third_player_without_a_unit_id_still_counts(self):
        entry = _entry(_me(), _partner(), _player('', '@third'))
        self.assertEqual(summary_render.summary_players(entry), [])

    def _picked(self, entry, choice=None):
        return summary_render.picked_player(entry, choice)['unit_id']

    def test_it_starts_on_the_logging_player_or_the_one_who_died(self):
        self.assertEqual(self._picked(_entry(_partner(), _me())), '1')
        mine, theirs = _death(), _death('2', '@partner')
        self.assertEqual(self._picked(_entry(_partner(), _me(), deaths=[theirs])), '2')
        self.assertEqual(self._picked(_entry(_partner(), _me(), deaths=[theirs, mine])), '1')
        self.assertEqual(self._picked(_entry(_partner(), _player('3', '@other'))), '2')

    def test_a_choice_holds_while_the_group_is_the_same(self):
        choice = summary_render.choice_of(_entry(_me(), _partner()), '2')
        self.assertEqual(self._picked(_entry(_me(), _partner()), choice), '2')
        # It wins over a death, and holds when the player has a new unit id
        self.assertEqual(self._picked(_entry(_me(), _partner(), deaths=[_death()]), choice), '2')
        back = {**_partner(), 'unit_id': '44'}
        self.assertEqual(self._picked(_entry(_me(), back), choice), '44')
        # Another group, or alone: forgotten
        self.assertEqual(self._picked(_entry(_me(), _player('2', '@other')), choice), '1')
        self.assertEqual(self._picked(_entry(_me()), choice), '1')

    def test_two_anonymous_players_are_told_apart_by_unit_id(self):
        entry = _entry(_player('1', 'anon'), _player('2', 'anon'))
        for unit_id in ('1', '2'):
            choice = summary_render.choice_of(entry, unit_id)
            self.assertEqual(self._picked(entry, choice), unit_id)

    def test_a_choice_of_someone_not_there_is_none(self):
        self.assertIsNone(summary_render.choice_of(_entry(_me()), '2'))


class TestTheLists(unittest.TestCase):

    def test_damage_done_is_one_row_a_name_with_a_pets_apart(self):
        rows = summary_render.done_rows(_me(done=[('Pulse', 300), ('Swipe', 200, True),
                                                  ('Swipe', 150), ('Pulse', 40), ('Miss', 0)]))
        self.assertEqual([(r['name'], r['amount'], r['note']) for r in rows],
                         [('Pulse', 340, ''), ('Swipe', 200, '(pet)'), ('Swipe', 150, '')])

    def test_damage_taken_is_by_ability_with_who_did_most_of_it_first(self):
        rows = summary_render.taken_rows(_me())
        self.assertEqual([(r['name'], r['amount'], r['who']) for r in rows],
                         [('Volley', 650, ['Wolf', 'Archer']), ('Bite', 100, ['Wolf']),
                          ('Shot', 50, ['Archer'])])

    def test_healing_has_the_players_own_part_of_each_shield(self):
        entry = _entry(_me(), _partner())
        rows, healed, absorbed = summary_render.healing_rows(entry, entry.players[0])
        self.assertEqual([(r['name'], r['amount'], r['note']) for r in rows],
                         [('Vigor', 600, ''), ('Ward', 200, 'shield'), ('Matriarch', 80, '(pet)')])
        self.assertEqual((healed, absorbed), (680, 200))
        rows, healed, absorbed = summary_render.healing_rows(entry, entry.players[1])
        self.assertEqual((len(rows), healed, absorbed), (1, 0, 700))

    def test_a_fight_kept_without_a_record_says_so(self):
        old = {**_me(), 'damage': {}, 'taken': None, 'healing_done': None}
        self.assertIsNone(summary_render.done_rows(old))
        self.assertIsNone(summary_render.taken_rows(old))
        self.assertIsNone(summary_render.healing_rows(_entry(old), old))
        self.assertEqual(_pages(_entry(old))[0].count(summary_render.NOT_RECORDED), 3)

    def test_an_empty_list_says_what_that_means(self):
        page = _pages(_entry(_me(done=[], sources=[], heals=[]), shields=[]))[0]
        for words in (summary_render.NO_DONE, summary_render.NO_TAKEN, summary_render.NO_HEALING):
            self.assertIn(words, page)
        self.assertNotIn(summary_render.NOT_RECORDED, page)

    def test_hits_that_only_reached_shields_are_not_called_none(self):
        shielded = _me(sources=[])
        shielded['taken']['absorbed'] = 12408
        text = _text(_pages(_entry(shielded))[0])
        self.assertIn('No damage reached them · shields absorbed 12,408', text)

    def test_the_source_the_log_does_not_name_is_not_anothers(self):
        burning = _me(sources=[_source('', ('Burning', 1000), ('Falling', 400)),
                               _source('Wolf', ('Burning', 10), ('Bite', 90)),
                               _source('Bear', ('Bite', 5))])
        self.assertEqual([r['who'] for r in summary_render.taken_rows(burning)],
                         [['', 'Wolf'], [''], ['Wolf', 'Bear']])
        text = _text(_pages(_entry(burning))[0])
        self.assertIn('Burning unnamed source +1', text)
        self.assertRegex(text, r'Falling\s+400')
        self.assertIn('Bite Wolf +1', text)

    def test_the_headings_and_shares(self):
        text = _text(_pages(_entry(_me(), _partner()))[0])
        self.assertIn('Damage done 1,000', text)
        self.assertIn('Damage taken 800', text)
        self.assertIn('Healing done 680 · shields 200', text)
        self.assertIn('Volley Wolf +1', text)
        self.assertRegex(text, r'Flail\s+600\s+60%')
        self.assertRegex(text, r'Ward shield\s+200\s+23%')

    def test_the_rest_is_one_line_and_never_stands_for_one_row(self):
        seven = [(f'Skill {n}', 100 - n) for n in range(7)]
        text = _text(_pages(_entry(_me(done=seven)))[0])
        self.assertIn('Skill 4', text)
        self.assertNotIn('Skill 5', text)
        self.assertIn('and 2 more, 28%', text)
        text = _text(_pages(_entry(_me(done=seven[:6])))[0])
        self.assertIn('Skill 5', text)
        self.assertNotIn('more,', text)

    def test_a_share_under_one_percent_is_escaped(self):
        page = _pages(_entry(_me(done=[('Big', 99999), ('Small', 5)])))[0]
        self.assertIn('&lt;1%', page)
        self.assertNotIn('<1%', page)

    def test_names_from_the_log_are_text_not_markup(self):
        bad = '<b>x</b>'
        entry = _entry(_me(done=[(bad, 5)], sources=[_source(bad, (bad, 5))], heals=[(bad, 5)]),
                       _player('2', bad),
                       deaths=[_death(events=[_event(-5, 'heal', bad, 5, 5, source=bad),
                                              _event(-4, 'heal', bad, 5, 5, source=bad),
                                              _event(0, 'damage', bad, 5, 0, source=bad)])])
        for page in _pages(entry) + _pages(_entry(*entry.players)):
            self.assertNotIn(bad, page)
            self.assertIn(html_module.escape(bad), page)


class TestTheShortRecap(unittest.TestCase):

    def test_a_run_of_heals_is_one_row_and_a_hit_is_always_its_own(self):
        rows = summary_render.short_rows([
            _event(-2500, 'heal', 'Vigor', 200, 9000),
            _event(-2400, 'damage', 'Claw', 500, 8500),
            _event(-2000, 'heal', 'Vigor', 200, 8700),
            _event(-1900, 'heal', 'Ritual', 900, 9600),
            _event(-1800, 'heal', 'Vigor', 300, 9900),
            _event(0, 'damage', 'Bite', 9900, 0)])
        self.assertEqual([r['kind'] for r in rows], ['heal', 'damage', 'heals', 'damage'])
        run = rows[2]
        self.assertEqual((run['count'], run['amount'], run['abilities']),
                         (3, 1400, ['Ritual', 'Vigor']))
        self.assertEqual((run['offset_ms'], run['health']), (-1800, 9900))

    def test_the_recap_says_what_killed_them_and_links_to_the_whole(self):
        page = _pages(_entry(_me(), deaths=[_death()]))[0]
        text = _text(page)
        self.assertIn('Death 1:11 into the fight · Killed by Bite from Wolf · Whole recap', text)
        self.assertIn("href='esolog:summary/deaths/1'", page)
        self.assertIn('20,000 damage in the last 3 seconds', text)
        self.assertIn('nothing healed', text)
        self.assertNotIn('not shown', text)

    def test_the_lines_left_out_are_counted_and_stay_in_the_sums(self):
        events = [_event(-900, 'heal', 'Vigor', 100, 5100), _event(-890, 'heal', 'Vigor', 100, 5200)]
        events += [_event(-800 + n, 'damage', f'Hit {n}', 100, 5000 - n) for n in range(9)]
        shown = _text(_pages(_entry(_me(), deaths=[_death(events=events)]))[0])
        self.assertIn('3 earlier hits and heals not shown', shown)  # two heals and Hit 0
        self.assertNotIn('Hit 0', shown)
        self.assertIn('900 damage in the last 3 seconds', shown)
        self.assertIn('200 healed', shown)

    def test_the_sums_have_overkill_and_shields_and_need_the_kinds(self):
        hit = {**_event(0, 'damage', 'Bite', 500, 0), 'overflow': 300, 'absorbed': 70,
               'shields': ['Ward']}
        text = _text(_pages(_entry(_me(), deaths=[_death(events=[hit])]))[0])
        self.assertIn('500 damage in the last 3 seconds · 300 overkill · 70 absorbed by shields · '
                      'nothing healed', text)
        old = {key: value for key, value in hit.items() if key != 'damage_type'}
        text = _text(_pages(_entry(_me(), deaths=[_death(events=[old])]))[0])
        self.assertNotIn('in the last 3 seconds', text)

    def test_a_row_of_heals_counts_the_other_abilities(self):
        events = [_event(-300, 'heal', name, amount, 9000)
                  for name, amount in (('Vigor', 1), ('Ritual', 9), ('Orb', 5), ('Vigor', 1))]
        text = _text(_pages(_entry(_me(), deaths=[_death(events=events)]))[0])
        self.assertIn('Ritual +2', text)
        self.assertIn('+16', text)
        self.assertIn('4 heals', text)

    def test_a_death_read_from_health_says_so(self):
        from gui.death_render import NO_DEATH_LINE
        self.assertNotIn(NO_DEATH_LINE, _pages(_entry(_me(), deaths=[_death()]))[0])
        page = _pages(_entry(_me(), deaths=[{**_death(), 'cause': 'health'}]))[0]
        self.assertIn(NO_DEATH_LINE, page)

    def test_several_deaths_show_the_first_and_link_to_all(self):
        text = _text(_pages(_entry(_me(), deaths=[_death(), _death(time_ms=90000)]))[0])
        self.assertIn('Death 1 of 2 1:11 into the fight', text)
        self.assertIn('All 2 deaths', text)

    def test_a_death_with_nothing_before_it_says_so(self):
        text = _text(_pages(_entry(_me(), deaths=[_death(events=[])]))[0])
        self.assertIn('No damage or healing was logged in the 3 seconds before this death', text)

    def test_the_partners_death_is_not_the_logging_players(self):
        entry = _entry(_me(), _partner(), deaths=[_death('2', '@partner')])
        text = _text(_pages(entry, choice=summary_render.choice_of(entry, '1'))[0])
        self.assertNotIn('Killed by', text)
        self.assertIn('@partner died', text)


class TestLengthsNamesAndLinks(unittest.TestCase):

    def test_the_lengths_get_shorter(self):
        seven = [(f'Skill {n}', 100 - n) for n in range(7)]
        hits = [_event(-800 + n, 'damage', f'Hit {n}', 100, 5000) for n in range(12)]
        alive = _entry(_me(done=seven))
        self.assertEqual([page.count('>Skill') for page in _pages(alive)],
                         [5, 4, 3, 3, 2, 1, 0])
        # From the fourth on it drops who hit them
        self.assertEqual([_text(page).count('Wolf') for page in _pages(alive)],
                         [2, 2, 2, 0, 0, 0, 0])
        dead = _pages(_entry(_me(done=seven), deaths=[_death(events=hits)]))
        self.assertEqual([len(re.findall(r'Hit \d', page)) for page in dead], [8, 8, 8, 6, 4, 3, 2, 0])
        self.assertEqual(['Damage done' in page for page in dead],
                         [True, True] + [False] * 6)

    def test_the_shortest_is_one_line_of_totals_or_of_what_killed_them(self):
        page = _pages(_entry(_me()))[-1]
        self.assertEqual(_text(page).strip(),
                         'Damage done 1,000 · Damage taken 800 · Healing done 680 · shields 200')
        for target in ('damage', 'taken', 'healing'):
            self.assertIn(f"href='esolog:summary/{target}/1'", page)
        dead = _text(_pages(_entry(_me(), deaths=[_death()]))[-1]).strip()
        self.assertEqual(dead, 'Death 1:11 into the fight · Killed by Bite from Wolf · Whole recap')
        none = _text(_pages(_entry({**_me(done=[]), 'taken': None}))[-1])
        self.assertIn('Damage done 0 · Damage taken not recorded', none)

    def test_the_name_on_screen_is_marked_in_words(self):
        entry = _entry(_me(), _partner(), deaths=[_death()])
        self.assertTrue(_text(_pages(entry)[0]).startswith('@me died, shown · @partner\n'))
        other = _pages(entry, choice=summary_render.choice_of(entry, '2'))[0]
        self.assertTrue(_text(other).startswith('@me died · @partner shown\n'))

    def test_a_duos_names_are_links_and_a_solo_fight_has_none(self):
        page = _pages(_entry(_me(), _partner()))[0]
        for unit_id in ('1', '2'):
            self.assertIn(f"href='esolog:summary/player/{unit_id}'", page)
        self.assertIn('<b>@me</b>', page)
        self.assertNotIn('summary/player', _pages(_entry(_me()))[0])

    def test_the_links_are_read_back_and_others_are_not(self):
        href = summary_render.summary_href(summary_render.TAKEN, 7)
        self.assertEqual(summary_render.summary_from_href(href), ('taken', '7'))
        for other in ('', None, 'esolog:taken/7', 'esolog:summary/', 'esolog:summary/taken/',
                      'esolog:summary/other/7'):
            self.assertIsNone(summary_render.summary_from_href(other))

    def test_hide_names_hides_the_partner_everywhere(self):
        entry = _entry(_me(), _partner(),
                       deaths=[_death(events=[_event(-5, 'heal', 'Vigor', 5, 5, source='@partner'),
                                              _event(0, 'damage', 'Bite', 5, 0)])])
        names = NameMask.for_entry(entry, True)
        for page in _pages(entry, names=names):
            self.assertNotIn('partner', page)
            self.assertIn('@me', page)
        tips = summary_render.summary_tooltips(entry, names)
        self.assertFalse([tip for tip in tips.values() if 'partner' in tip])

    def test_every_link_has_a_tooltip(self):
        entry = _entry(_me(), _partner(), deaths=[_death()])
        tips = summary_render.summary_tooltips(entry)
        hrefs = set(re.findall(r"href='([^']+)'", _pages(entry)[0]))
        self.assertEqual(len(hrefs), 6)
        self.assertLessEqual(hrefs, set(tips))

    def test_the_lists_stack_for_a_narrow_pane(self):
        wide, narrow = _pages(_entry(_me()))[0], _pages(_entry(_me()), stacked=True)[0]
        self.assertIn("width='31%'", wide)
        self.assertNotIn("width='31%'", narrow)
        self.assertEqual(_text(wide).split(), _text(narrow).split())


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestOnTheFightPage(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        self.tmp = tempfile.TemporaryDirectory()
        from app_config import AppConfig
        from gui.main_window import MainWindow
        root = Path(self.tmp.name)
        config = AppConfig(path=root / 'config.json')
        config.set('log_path', str(root / 'Encounter.log'))
        self.win = MainWindow(config)
        self.win.worker_thread.quit()
        self.win.worker_thread.wait(3000)
        self.win.resize(1080, 720)
        self.win.show()
        _app.processEvents()

    def tearDown(self):
        self.win.close()
        self.tmp.cleanup()

    def _show(self, entry):
        self.win._on_fight_completed(entry)
        self.win.history_list.setCurrentRow(self.win.history_list.row_of(entry))
        _app.processEvents()
        return self._page()

    def _page(self):
        return self.win.fight_view.toPlainText()

    def _long_duo(self):
        skills = [(f'Skill {n}', 100 - n) for n in range(9)]
        return _entry(_me(done=skills), _partner())

    def _refit(self, width, height):
        self.win.resize(width, height)
        self._settled()

    def _settled(self):
        """Return once the page has been cut to its room again: what has
        happened starts a timer of SUMMARY_REFIT_MS, and cutting the page
        can start it once more. Waited for and not slept through, which
        took 0.3 s each time (issue #519)."""
        _app.processEvents()
        late = time.monotonic() + 5
        while self.win._summary_timer.isActive():
            self.assertLess(time.monotonic(), late, "the page is still to be cut again after 5 s")
            QTest.qWait(5)

    def test_it_is_under_the_fight_in_detail_view_alone(self):
        self.assertIn('Damage done 1,000', self._show(_entry(_me(), _partner())))
        self.win.detail_action.setChecked(False)
        _app.processEvents()
        self.assertNotIn('Damage done', self._page())

    def test_three_players_get_the_page_they_had(self):
        page = self._show(_entry(_me(), _partner(), _player('3', '@third')))
        self.assertNotIn('Damage done', page)

    def test_copy_fight_leaves_it_out(self):
        self._show(_entry(_me(), _partner()))
        self.win.copy_action.trigger()
        copied = QApplication.clipboard().text()
        self.assertIn("Tho'at Replicanum", copied)
        self.assertNotIn('Damage done', copied)
        self.assertNotIn('Flail', copied)

    def test_the_other_name_shows_the_others_and_stays_for_the_next_fight(self):
        self.assertIn('Flail', self._show(_entry(_me(), _partner())))
        self.win.fight_view.anchorClicked.emit(QUrl('esolog:summary/player/2'))
        self.assertIn('Carnage', self._page())
        self.assertNotIn('Flail', self._page())
        self.assertIn('Carnage', self._show(_entry(_me(), _partner())))
        # Another partner: back to the logging player
        self.assertIn('Flail', self._show(_entry(_me(), _player('2', '@other'))))

    def test_tab_and_enter_switch_and_keep_the_focus_on_the_name(self):
        self._show(_entry(_me(), _partner()))
        view = self.win.fight_view
        view.setFocus()
        href = 'esolog:summary/player/2'
        for _ in range(200):
            if view.textCursor().charFormat().anchorHref() == href:
                break
            QTest.keyClick(view, Qt.Key_Tab)
        self.assertEqual(view.textCursor().charFormat().anchorHref(), href)
        QTest.keyClick(view, Qt.Key_Return)
        _app.processEvents()
        self.assertIn('Carnage', self._page())
        self.assertEqual(view.textCursor().charFormat().anchorHref(), href)

    def test_the_headings_open_the_players_tabs(self):
        from gui.player_window import (
            DAMAGE_TAB,
            DEATHS_TAB,
            HEALING_DONE_TAB,
            TAKEN_TAB,
        )
        self._show(_entry(_me(), _partner(), deaths=[_death()]))
        for target, tab in (('damage', DAMAGE_TAB), ('taken', TAKEN_TAB),
                            ('healing', HEALING_DONE_TAB), ('deaths', DEATHS_TAB)):
            self.win.fight_view.anchorClicked.emit(QUrl(f'esolog:summary/{target}/1'))
            self.assertEqual(self.win._player_window.current_tab(), tab)
            self.assertIn('@me', self.win._player_window.windowTitle())

    def test_it_is_cut_to_the_pane_and_again_when_the_window_changes(self):
        self._show(self._long_duo())
        view = self.win.fight_view
        self._refit(1080, 900)
        self.assertTrue(view.fits())
        tall = self._page().count('Skill ')
        self.assertEqual(tall, 5)
        # A little less than the window with five lines a list needs
        spare = view.maximumViewportSize().height() - view.document().size().height()
        self._refit(1080, int(900 - spare - 5))
        self.assertLess(self._page().count('Skill '), tall)
        self.assertTrue(view.fits())
        self._refit(1080, 900)
        self.assertEqual(self._page().count('Skill '), tall)

    def test_the_shortest_is_shown_when_none_fits(self):
        self._show(self._long_duo())
        view = self.win.fight_view
        # The least window is tall enough for a page in some systems' fonts
        view.maximumViewportSize = lambda: QSize(700, 40)
        self.win._redraw_fight_page()
        self.assertFalse(view.fits())
        self.assertNotIn('Skill ', self._page())
        self.assertIn('Damage taken 800', self._page())

    def test_zooming_the_page_cuts_it_again(self):
        self._show(self._long_duo())
        self._refit(1080, 900)
        before = self._page()
        self.assertEqual(before.count('Skill '), 5)
        view = self.win.fight_view
        view.zoomIn(9)  # what Ctrl and the mouse wheel do
        self._settled()
        zoomed = self._page()
        self.assertNotEqual(zoomed, before)
        self.win._redraw_fight_page()
        self.assertEqual(self._page(), zoomed)
        view.zoomOut(9)
        self._settled()
        self.assertEqual(self._page(), before)

    def test_the_window_gives_it_its_names_theme_and_width(self):
        given = {}
        pages = summary_render.summary_pages

        def spy(*args, **kwargs):
            given.update(kwargs)
            return pages(*args, **kwargs)
        with mock.patch.object(summary_render, 'summary_pages', spy):
            self._show(_entry(_me(), _partner()))
            self.assertEqual(given['dark'], self.win._dark)
            self.win.fight_view.maximumViewportSize = lambda: QSize(2000, 600)
            self.win._dark = not self.win._dark
            self.win._redraw_fight_page()
            self.assertEqual((given['stacked'], given['dark']), (False, self.win._dark))
            self.win.fight_view.maximumViewportSize = lambda: QSize(300, 600)
            self.win._redraw_fight_page()
            self.assertTrue(given['stacked'])

    def test_hide_names_and_the_hover_text_reach_it(self):
        self._show(_entry(_me(), _partner()))
        view, href = self.win.fight_view, 'esolog:summary/player/2'
        self.assertIn('@partner', view._tooltips[href])
        self.win.hide_names_action.setChecked(True)
        _app.processEvents()
        self.assertIn(href, view.toHtml())
        self.assertNotIn('partner', self._page())
        self.assertNotIn('partner', view.accessibleDescription())
        self.assertNotIn('partner', view._tooltips[href])

    def test_cutting_it_again_keeps_the_scroll_and_the_other_tabs(self):
        self._show(self._long_duo())
        self.win.resize(1080, 360)
        self._settled()
        view = self.win.fight_view
        view.zoomIn(9)  # the page is longer than the pane
        self._settled()
        bar = view.verticalScrollBar()
        self.assertGreater(bar.maximum(), 20)
        bar.setValue(20)
        self.win._deaths_dirty = self.win._instance_dirty = False
        self.win._redraw_fight_page()
        QTest.qWait(50)
        self.assertEqual(bar.value(), 20)
        self.assertFalse(self.win._deaths_dirty or self.win._instance_dirty)

    def test_a_fight_without_one_is_not_drawn_again_for_the_room(self):
        self._show(_entry(_me(), _partner(), _player('3', '@third')))
        drawn = []
        self.win._redraw_fight_page = lambda: drawn.append(1)
        self._refit(1080, 600)
        self.assertEqual(drawn, [])

    def test_the_page_before_the_first_fight_is_not_replaced_by_the_fight(self):
        self._show(_entry(_me(), _partner()))
        self.win._show_empty_state('waiting')
        page = self._page()
        self._refit(1080, 600)
        self.assertEqual(self._page(), page)


@unittest.skipUnless(HAVE_QT, 'PySide6 not installed')
class TestSetHtmlToFit(unittest.TestCase):

    def setUp(self):
        _ensure_app()
        from gui.fight_view import FightView
        self.view = FightView()
        self.view.resize(400, 200)
        self.view.show()
        _app.processEvents()

    def tearDown(self):
        self.view.close()

    @staticmethod
    def _lines(word, count):
        return f'<p>{"<br>".join([word] * count)}</p>'

    def test_the_first_that_fits_then_the_last(self):
        many = int(200 / self.view.fontMetrics().lineSpacing()) + 2
        endings = [self._lines('x', many), self._lines('y', 2), self._lines('z', 1)]
        self.view.set_html_to_fit(self._lines('top', 1), endings)
        self.assertEqual(self.view.toPlainText().split(), ['top', 'y', 'y'])
        self.view.set_html_to_fit(self._lines('top', many), endings)
        self.assertEqual(self.view.toPlainText().split(), ['top'] * many + ['z'])
        self.view.set_html_to_fit(self._lines('top', 1), [])
        self.assertEqual(self.view.toPlainText(), 'top')

    def test_the_last_pages_scroll_bar_does_not_count(self):
        # Measured at the pane's full width, though the page before needed a
        # bar and the text is laid out beside it
        self.view.setHtml(self._lines('x', 200))
        _app.processEvents()
        self.assertTrue(self.view.verticalScrollBar().maximum())
        page = '<p>' + 'word ' * 60 + '</p>'
        alone = QTextDocument()
        alone.setDefaultFont(self.view.document().defaultFont())
        alone.setHtml(page)
        alone.setTextWidth(self.view.maximumViewportSize().width())
        self.view.setHtml(page)
        self.assertEqual(self.view._page_height(), alone.size().height())


if __name__ == '__main__':
    unittest.main()
