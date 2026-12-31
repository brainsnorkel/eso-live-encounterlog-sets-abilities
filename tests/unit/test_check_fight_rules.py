"""scripts/check_fight_rules.py (issue #390): the golden log's fights keep
every rule, and each rule breaks on a fight made wrong in its own way."""

import copy
import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
GOLDEN = REPO_ROOT / 'tests' / 'fixtures' / 'golden_fight.log'


def _load(name):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, REPO_ROOT / 'scripts' / f'{name}.py')
        sys.modules[name] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[name])
    return sys.modules[name]


rules = _load('check_fight_rules')


@pytest.fixture(scope='module')
def fights(tmp_path_factory):
    """The golden log's fights, as a replay keeps them."""
    compare = _load('replay_compare')
    out = tmp_path_factory.mktemp('rules') / 'golden.jsonl.gz'
    assert compare.replay_process(str(REPO_ROOT), str(GOLDEN), 'all', str(out)) == 0
    return [row['fields'] for row in compare.read_replay(out)[2]]


def test_the_golden_fights_keep_every_rule(fights):
    assert fights
    assert [rules.check(fight) for fight in fights] == [{} for _fight in fights]


def _longer(fight, by_ms=5000):
    return fight['duration_s'] * 1000 + by_ms


def _span(fight, **figures):
    return {'start_ms': 0, 'end_ms': 1000, 'stacks': 1, 'target': '', 'source': '', **figures}


def _item(fight, **figures):
    return {'name': 'An effect', 'kind': 'stacks', 'uptime_pct': 50.0, 'avg_stacks': 1.0, 'max_stacks': 1,
            'mobs': 0, 'mobs_reached': 0, 'intervals': [], **figures}


def _share(fight, **figures):
    """A buff on two of four players for half of the fight."""
    half = fight['duration_s'] * 500
    return _item(fight, **{'kind': 'each', 'uptime_pct': 25.0, 'players': 4, 'reached': 2,
                           'counts': [[0, half, 2]], **figures})


def _recap(fight, **figures):
    return {'unit_id': '1', 'name': 'x', 'time_ms': 10, **figures}


def _first_row(fight):
    return next(row for row in fight['players'] if row['damage']['total'] and not row.get('companion'))


def _set(path, value):
    """A change: the figure at *path* of the fight, or of its first row
    with damage when the path starts with 'row', becomes *value*, or what
    *value* makes of it."""
    def change(fight):
        here = _first_row(fight) if path[0] == 'row' else fight
        steps = path[1:] if path[0] == 'row' else path
        for step in steps[:-1]:
            here = here[step]
        here[steps[-1]] = value(here[steps[-1]]) if callable(value) else value
    return change


def _add(name, make):
    return lambda fight: fight[name].append(make(fight))


def _more(by=1):
    return lambda figure: figure + by


def _dead(fight, recap=None, down=None):
    recap = recap or _recap(fight)
    fight['death_recaps'] = [recap]
    fight['deaths'] = 1
    fight['time_dead'] = {} if down is None else {recap['unit_id']: down}


BROKEN = {
    "every figure is a finite number": [_set(['group_dps'], {'__float__': 'nan'})],
    "no damage, heal or count is negative": [_set(['row', 'casts', 'light'], -1), _set(['deaths'], -1)],
    "the dps time starts no sooner than 10 s before the fight": [
        _set(['row', 'damage', 'window'], {'first_ms': -10_001, 'last_ms': 0, 'span_ms': 10_001}),
        _set(['row', 'damage', 'window', 'span_ms'], _more())],
    "a dps is the damage over the dps time": [_set(['row', 'dps'], _more()), _set(['row', 'boss_dps'], _more())],
    "nobody is dead for longer than the fight": [lambda fight: _dead(fight, down=_longer(fight)),
                                                  lambda fight: _dead(fight, down=-1)],
    "a death is in the fight, or just after its end": [
        lambda fight: _dead(fight, _recap(fight, time_ms=_longer(fight)), down=0)],
    "a spell of an effect ends after it starts and is in the fight": [
        _add('tracked', lambda fight: _item(fight, intervals=[_span(fight, start_ms=1001)])),
        _add('tracked', lambda fight: _item(fight, intervals=[_span(fight, end_ms=_longer(fight))]))],
    "an uptime is the share of the fight its spells cover": [
        _add('tracked', lambda fight: _item(fight, kind='uptime', uptime_pct=99.0, intervals=[_span(fight)]))],
    "a share of the group is what its steps come to": [
        _add('tracked', lambda fight, wrong=wrong: _share(fight, **wrong))
        for wrong in ({'uptime_pct': 25.2}, {'reached': 1}, {'players': 1}, {'counts': [[0, 0, 2]]},
                      {'counts': [[0, 500, 1], [400, 900, 1]], 'uptime_pct': 0.0})]
        + [_add('tracked', lambda fight: _share(fight, counts=[[0, _longer(fight), 2]], uptime_pct=50.0))],
    "the boss windows are in order, apart and in the fight": [
        _set(['boss_hit_window'], [[0, 500], [400, 900]]),
        lambda fight: fight.update(boss_hit_window=[[0, _longer(fight)]])],
    "a percentage is from 0 to 100": [
        _add('tracked', lambda fight: _item(fight, uptime_pct=100.1)),
        _add('tracked', lambda fight: _item(fight, fight_pct=-0.1)),
        _set(['row', 'boss_pct'], 101),
        _set(['pull'], {'health': {'A boss': [100.0, 101.0]}, 'outcome': 'kill', 'start_s': None, 'end_s': None,
                        'dead_at_end': [], 'players': 1, 'health_left': 0})],
    "an effect reaches no more mobs than there are": [
        _add('tracked', lambda fight: _item(fight, mobs=6, mobs_reached=7)),
        _add('tracked', lambda fight: _item(fight, avg_stacks=1.5))],
    "the rows' shares of the damage add up to no more than 100%": [_set(['row', 'dmg_pct'], _more())],
    "the rows' shares of the damage add up to 100%": [_set(['row', 'dmg_pct'], _more(-1))],
    "a player's ability rows add up to their damage": [
        lambda fight: _first_row(fight)['damage']['abilities'].pop()],
    "a player's targets add up to their damage": [_set(['row', 'damage', 'targets', 0, 'damage'], _more()),
                                                   _set(['row', 'damage', 'targets', 0, 'boss'], lambda boss: not boss)],
    "the damage to the bosses is part of the damage": [_set(['row', 'damage', 'boss'], 10 ** 12)],
    "an ability's hits, crits and extremes fit together": [
        _set(['row', 'damage', 'abilities', 0, name], 10 ** 12)
        for name in ('crits', 'ticks', 'min', 'max', 'tick_damage', 'area_damage', 'shielded')]
        + [_set(['row', 'damage', 'abilities', 0, 'hits'], 0), _set(['row', 'damage', 'abilities', 0, 'types'], {})],
    "the kinds of a player's damage add up to it": [_set(['row', 'damage', 'kinds', name], _more())
                                                     for name in ('total', 'direct', 'area', 'magical', 'shielded')],
    "the rows of the damage a player took add up to it": [_set(['row', 'taken', name], _more())
                                                           for name in ('total', 'direct', 'healed')]
        + [_set(['row', 'taken', 'types'], {'fire': -1})],
    "a player's healing done adds up by ability, by target and by whom": [
        _set(['row', 'healing_done', name], _more()) for name in ('landed', 'overheal', 'hits')],
    "the group's healing is that of its sources": [_set(['healing', name], _more())
                                                    for name in ('landed', 'overheal', 'hits')],
    "every death has a player, and every player who died a time dead": [
        lambda fight: _dead(fight), lambda fight: _dead(fight, _recap(fight, unit_id=''), down=5),
        lambda fight: fight.update(deaths=fight['deaths'] + 1)],
    "no player has two rows": [lambda fight: fight['players'].append(copy.deepcopy(_first_row(fight)))],
    "no more than twelve players, and no more companions than players": [
        lambda fight: fight['players'].extend(copy.deepcopy(_first_row(fight)) for _row in range(12)),
        lambda fight: fight['players'].extend(dict(copy.deepcopy(_first_row(fight)), companion=True)
                                              for _row in range(len(fight['players']) + 1))],
    "a pull's outcome fits its boss": [
        _set(['pull'], dict({'health': {}, 'outcome': 'kill', 'start_s': 5.0, 'end_s': 9.0, 'dead_at_end': [],
                             'players': 1, 'health_left': 50.0}, **wrong))
        for wrong in ({'outcome': 'won'}, {'end_s': 4.0}, {'dead_at_end': ['1', '2']},
                      {'outcome': 'wipe', 'health_left': 0})],
    "an opener acts on the fight's clock": [lambda fight: fight.update(opener={'time_ms': _longer(fight)})],
}


def test_each_rule_has_its_broken_fights():
    assert set(BROKEN) == set(rules.RULES)


@pytest.mark.parametrize(('name', 'number'), [(name, number) for name, changes in BROKEN.items()
                                              for number in range(len(changes))])
def test_a_rule_breaks_on_a_fight_made_wrong(fights, name, number):
    fight = copy.deepcopy(next(fight for fight in fights if any(row['damage']['total'] for row in fight['players'])))
    BROKEN[name][number](fight)
    assert name in rules.check(fight)


def test_a_right_share_of_the_group_keeps_every_rule(fights):
    fight = copy.deepcopy(fights[0])
    fight['tracked'].append(_share(fight))
    assert rules.check(fight) == {}


def test_the_report_counts_fights_and_logs(fights):
    name = next(iter(rules.RULES))
    text = rules.report({name: [('a.log', 0, ['x', 'y']), ('a.log', 1, ['x'])]}, 3, 2)
    assert f"3 fights of 2 logs held to {len(rules.RULES)} rules; {len(rules.RULES) - 1} hold for every fight" in text
    assert " ".join(text.splitlines()[1].split()) == f"2 fights in 1 logs, 3 times: {name}"
    assert 'a.log' not in text


def test_a_run_over_the_golden_log(tmp_path, capsys):
    assert rules.main([str(GOLDEN), '--cache', str(tmp_path / 'cache')]) == 0
    assert f"{len(rules.RULES)} hold for every fight" in capsys.readouterr().out


def test_without_logs_it_says_so(capsys):
    assert rules.main([]) == 2
    assert 'name the logs' in capsys.readouterr().err
