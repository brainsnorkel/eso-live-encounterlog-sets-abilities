"""The replay check's speed guard, `replay_compare.py --speed` (issue #522):
which timings it calls a loss, which it refuses to judge, and what it writes
in the lines for the pull request.

The timings are given, never taken: a test that timed the engine would fail
on a busy machine, which is what the guard itself is careful about. The
comparison before them is given too, but for one test, which starts the real
runs and asks only that there is a finding."""

import importlib.util
import re
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / 'tests' / 'fixtures' / 'golden_fight.log'
SPEED = ROOT / 'tests' / 'replay' / 'speed.tsv'


def _script(name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


replay_speed = _script('replay_speed')
rc = _script('replay_compare')


# -------------------------------------------------------------- the rule --

@pytest.mark.parametrize('ratios, found', [
    ([0.99, 1.02, 0.98, 1.03], 'none'),
    ([1.11, 1.12, 1.14, 1.15], 'loss'),
    ([1.11, 1.11, 1.11, 1.11], 'loss'),
    ([1.10, 1.10, 1.10, 1.10], 'none'),      # at the limit, not past it
    ([1.09, 1.12, 1.14, 1.15], 'none'),      # one pair is not past it
    ([0.80, 0.81, 0.82, 0.80], 'none'),      # a gain
    ([0.95, 1.01, 1.02, 1.06], 'unsteady'),  # no loss that could be told
    ([1.09, 1.25, 1.30, 1.40], 'unsteady'),
    ([1.32, 1.35, 1.44, 1.58], 'loss'),      # apart, and past it all the same
    ([1.25], 'loss'),
])
def test_a_loss_is_one_that_every_pair_shows_and_the_pairs_must_agree(ratios, found):
    assert replay_speed.finding(ratios) == found


def test_the_runs_of_a_log_are_side_by_side_and_the_order_turns_with_each_pair(monkeypatch):
    calls = []

    def run(log, mode, tree, **_):
        calls.append((log, tree))
        return {'wall': float(len(calls))}
    monkeypatch.setattr(replay_speed, 'run', run)
    seconds = replay_speed.in_turn(['old', 'new'], ['x.log', 'y.log'], pairs=2)
    assert calls == [('x.log', 'old'), ('x.log', 'new'), ('y.log', 'old'), ('y.log', 'new'),
                     ('x.log', 'new'), ('x.log', 'old'), ('y.log', 'new'), ('y.log', 'old')]
    # By tree, pair and log, whichever ran first
    assert seconds == [[[1.0, 3.0], [6.0, 8.0]], [[2.0, 4.0], [5.0, 7.0]]]


def test_before_and_after_have_the_same_places_among_three():
    """If the first or the middle run of three were the faster, neither
    side would gain by it over the four pairs."""
    orders = [replay_speed.order_of(['held', 'before', 'after'], pair) for pair in range(4)]
    assert orders == [['held', 'before', 'after'], ['after', 'before', 'held'],
                      ['before', 'after', 'held'], ['held', 'after', 'before']]
    places = {side: sorted(order.index(side) for order in orders) for side in ('before', 'after')}
    assert places['before'] == places['after'] == [0, 1, 1, 2]


def test_a_pairs_ratio_is_of_all_its_logs_together():
    """A short log's ratio moves most and matters least."""
    old, new = [[1.0, 2.0, 97.0], [1.0, 1.0, 8.0]], [[3.0, 6.0, 91.0], [1.0, 1.0, 18.0]]
    assert replay_speed.ratios(new, old) == [1.0, 2.0]


# --------------------------------------------------------------- the logs --

def test_the_timed_logs_are_named_whole():
    """Timing reads a log to its end, so a front part would not be what was
    picked. The rows are not looked for in the quick set, which may be
    picked again without them."""
    rows = [line.split('\t') for line in SPEED.read_text(encoding='utf-8').splitlines()
            if line and not line.startswith('#')]
    assert len({name for name, *_ in rows}) == 7
    for name, size, head, reason in rows:
        assert name.endswith('.log') and size == 'all' and re.fullmatch('[0-9a-f]{16}', head) and reason


# ----------------------------------------------------- the whole command --

FIRST, SECOND = '250821084125-Golden.log', '250821084126-Golden.log'
HELD = 'the version held against'


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    """A folder of two logs to time, and beside it a tree for each version:
    before, after and held. The held one stands in for the export of the
    revision, since the checkout CI makes has no old commits. The comparison
    is given too: nothing of it differs."""
    logs = tmp_path / 'logs'
    logs.mkdir()
    rows = []
    for name in (FIRST, SECOND):
        shutil.copy2(GOLDEN, logs / name)
        rows.append(f'{name}\tall\t{rc.head_hash(logs / name)}\twhy\n')
    speed = tmp_path / 'speed.tsv'
    speed.write_text('# a set\n' + ''.join(rows), encoding='utf-8')
    monkeypatch.setattr(replay_speed, 'GUARD_LOGS', speed)
    for side in ('before', 'after', 'held'):
        (tmp_path / side / 'src').mkdir(parents=True)
        (tmp_path / side / 'data').mkdir()
        (tmp_path / side / 'src' / 'engine.py').write_text(side, encoding='utf-8')

    def export_tree(revision, cache):
        assert revision == replay_speed.GUARD_SINCE
        return tmp_path / 'held'
    monkeypatch.setattr(rc, 'export_tree', export_tree)
    _compared(monkeypatch, rc.LogResult(FIRST, fights=2))
    return logs


def _compared(monkeypatch, *results):
    """Give the comparison these results in place of replays."""
    monkeypatch.setattr(rc, 'run_replays', lambda *a, **k: ({}, {}, rc.Counts(replayed=2)))
    monkeypatch.setattr(rc, 'results_of', lambda *a: list(results))


def _command(capsys, folder, *args):
    beside = folder.parent
    status = rc.main(['--before', str(beside / 'before'), '--after', str(beside / 'after'),
                      '--cache', str(beside / 'cache'), '--logs', str(folder), '--quiet', str(folder / FIRST), *args])
    said = capsys.readouterr()
    return status, said.out, said.err


def _timed(monkeypatch, folder, before, after, held, second=(1e-9, 1e-9, 1e-9)):
    """Give the runs these seconds: for the first log one a pair for each
    side, for the second log the same in every pair (before, after, held)."""
    sides = {folder.parent / side / 'src': (side, iter(seconds), last) for side, seconds, last in
             zip(('before', 'after', 'held'), (before, after, held), second, strict=True)}

    def run(log, mode, tree, **_):
        assert mode == 'review'
        _side, seconds, last = sides[tree]
        return {'wall': float(next(seconds) if log.name == FIRST else last)}
    monkeypatch.setattr(replay_speed, 'run', run)


def _block(out: str) -> str:
    return out[out.index('For the pull request'):]


def test_without_the_option_nothing_is_timed(folder, capsys, monkeypatch):
    monkeypatch.setattr(replay_speed, 'run', lambda *a, **k: pytest.fail('timed'))
    status, out, _err = _command(capsys, folder)
    assert status == 0 and 'speed against' not in out and 'timed' not in out and 'by log' not in out


def test_steady_timings_put_both_figures_in_the_pull_requests_lines(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[10.1, 10.3, 9.9, 10.1], held=[12, 12, 12, 12])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0
    block = _block(out)
    assert '2 fights compared; 0 fights differ' in block
    assert '  speed against before: no loss flagged, x1.010 the time (0.990 to 1.030, 4 pairs)\n' in block
    assert (f'  speed against {replay_speed.GUARD_SINCE}, {HELD}: no loss flagged, '
            'x0.842 the time (0.825 to 0.858, 4 pairs)\n') in block


def test_the_timed_replays_and_their_seconds_are_told_apart(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[1] * 4, after=[1] * 4, held=[1] * 4)
    _status, out, _err = _command(capsys, folder, '--speed')
    # Two logs, three versions, four pairs
    assert re.search(r'\n  2 replays run, 0 from the cache, \d+ s; then 24 timed in \d+ s\n', _block(out))


def test_a_loss_is_flagged_and_ends_with_status_1(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[12.5, 12.4, 12.6, 12.5], held=[12, 12, 12, 12])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 1
    assert '  speed against before: LOSS, over 10% in every pair, x1.250 the time (1.240 to 1.260, 4 pairs)\n' in out
    assert f'{HELD}: no loss flagged' in out


def test_a_gain_is_no_loss(folder, capsys, monkeypatch):
    """Which is what a loss would read as, were the sides mixed up."""
    _timed(monkeypatch, folder, before=[12.5] * 4, after=[10] * 4, held=[12.5] * 4)
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0 and out.count('no loss flagged, x0.800 the time') == 2


def test_a_slow_drift_shows_against_the_version_held(folder, capsys, monkeypatch):
    """What the per-change figure cannot see: eight steps of 3%."""
    _timed(monkeypatch, folder, before=[12.2] * 4, after=[12.5] * 4, held=[10] * 4)
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 1
    assert 'speed against before: no loss flagged' in out
    assert f'{HELD}: LOSS' in out


def test_a_middle_over_the_limit_says_how_many_pairs_are(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10] * 4, after=[10.9, 11.9, 11.9, 11.9], held=[12] * 4)
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0
    assert ('  speed against before: no sure loss, over 10% in 3 of 4 pairs, '
            'x1.190 the time (1.090 to 1.190, 4 pairs)\n') in _block(out)


def test_fights_that_differ_end_with_status_1_whatever_the_speed(folder, capsys, monkeypatch):
    _compared(monkeypatch, rc.LogResult(FIRST, fights=2, differing={0: {'deaths': [('deaths', 0, 1)]}}))
    _timed(monkeypatch, folder, before=[1] * 4, after=[1] * 4, held=[1] * 4)
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 1 and '1 fights differ' in out and out.count('no loss flagged') == 2


def test_timings_that_disagree_give_no_figure(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[9, 10, 12, 10], held=[9, 10, 12, 10])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0
    block = _block(out)
    assert '  speed against before not measured: the timings were not steady\n' in block
    assert f'{HELD}: no loss flagged, x1.000 the time' in block
    # Each log's own ratios are given all the same, and said to be rough
    above = out[:out.index('For the pull request')]
    assert '(rough: the timings were not steady)' in above


def test_a_loss_every_pair_shows_is_flagged_without_a_figure_when_they_disagree(folder, capsys, monkeypatch):
    """December against the version held, with the machine busy for its last
    pair: every log took 1.3 to 1.5 times as long, and that is no "not measured"."""
    _timed(monkeypatch, folder, before=[10] * 4, after=[13.2, 13.5, 14.4, 15.8], held=[13.2, 13.5, 14.4, 15.8])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 1
    assert ('  speed against before: LOSS, over 10% in every pair; how much was not measured, '
            'since the timings were not steady\n') in _block(out)


def test_each_logs_own_ratio_is_above_the_pull_requests_lines(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[12.5, 12.4, 12.6, 12.5], held=[25, 25, 25, 25],
           second=(10, 11, 22))
    _status, out, _err = _command(capsys, folder, '--speed')
    above = out[:out.index('For the pull request')]
    assert f'  x1.250  x0.500  {FIRST}\n  x1.100  x0.500  {SECOND}\n' in above and 'rough' not in above
    assert '-Golden.log' not in _block(out)


@pytest.mark.parametrize('problem, said', [
    (RuntimeError('the run of Golden.log ended with 1: no engine'), 'a timed replay failed'),
    (OSError('the paging file is too small'), 'a timed replay failed'),
    (KeyboardInterrupt(), 'the timing was stopped'),
])
def test_a_timing_that_does_not_end_leaves_the_comparison_standing(problem, said, folder, capsys, monkeypatch):
    calls = []

    def run(log, mode, tree, **_):
        calls.append(log)
        if len(calls) == 5:
            raise problem
        return {'wall': 1.0}
    monkeypatch.setattr(replay_speed, 'run', run)
    status, out, err = _command(capsys, folder, '--speed')
    assert status == 0 and '2 fights compared; 0 fights differ' in out
    assert f'  speed not measured: {said}\n' in _block(out)
    # Its own words may name a folder of this machine, so not for the pull request
    assert str(problem) in err and (not str(problem) or str(problem) not in out)


@pytest.mark.parametrize('side', ['before', 'after', 'held'])
@pytest.mark.parametrize('change', ['edited', 'moved away'])
def test_a_tree_that_changed_while_it_was_timed_gives_no_figure(side, change, folder, capsys, monkeypatch):
    tree = folder.parent / side

    def run(log, mode, _tree, **_):
        if change == 'edited':
            (tree / 'src' / 'engine.py').write_text('edited', encoding='utf-8')
        elif (tree / 'data').is_dir():
            (tree / 'data').rename(tree / 'elsewhere')
        return {'wall': 1.0}
    monkeypatch.setattr(replay_speed, 'run', run)
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0
    assert '  speed not measured: a tree changed while it was timed\n' in _block(out)


def test_the_logs_to_time_are_looked_for_before_any_replay(folder, capsys, monkeypatch):
    monkeypatch.setattr(rc, 'run_replays', lambda *a, **k: pytest.fail('replayed'))
    replay_speed.GUARD_LOGS.write_text('gone.log\tall\t0123456789abcdef\twhy\n', encoding='utf-8')
    status, _out, err = _command(capsys, folder, '--speed')
    assert status == 2 and 'gone.log: not in' in err


def test_a_zipped_log_cannot_be_timed_and_says_so(folder, capsys, monkeypatch):
    monkeypatch.setattr(rc, 'run_replays', lambda *a, **k: pytest.fail('replayed'))
    with zipfile.ZipFile(folder / 'packed.log.zip', 'w') as archive:
        archive.write(GOLDEN, 'packed.log')
    head = rc.head_hash(folder / 'packed.log.zip')
    replay_speed.GUARD_LOGS.write_text(f'packed.log\tall\t{head}\twhy\n', encoding='utf-8')
    status, _out, err = _command(capsys, folder, '--speed')
    assert status == 2 and 'packed.log.zip is zipped: unpack it to time it' in err


def test_a_cache_among_the_timed_logs_is_refused(folder, capsys, tmp_path):
    """The log to compare is elsewhere, so only the timed ones are beside it."""
    other = tmp_path / 'elsewhere' / 'other.log'
    other.parent.mkdir()
    shutil.copy2(GOLDEN, other)
    status = rc.main(['--before', str(tmp_path / 'before'), '--after', str(tmp_path / 'after'), '--quiet', '--speed',
                      '--logs', str(folder), '--cache', str(folder / 'cache'), str(other)])
    assert status == 2 and 'is under the folder of' in capsys.readouterr().err
    assert not (folder / 'cache').exists()


def test_a_before_that_is_the_version_held_against_is_timed_once(folder, capsys, monkeypatch):
    """As on a branch cut from it: a third of the time saved, and both lines are there."""
    monkeypatch.setattr(rc, 'export_tree', lambda revision, cache: folder.parent / 'before')
    _timed(monkeypatch, folder, before=[10] * 4, after=[10] * 4, held=[])
    _status, out, _err = _command(capsys, folder, '--speed')
    assert out.count('no loss flagged, x1.000 the time') == 2 and '; then 16 timed in ' in out


def test_the_real_runs_give_a_finding(tmp_path, capsys, monkeypatch):
    """One log and one pair, in processes of their own, of the engine as it is here."""
    logs = tmp_path / 'logs'
    logs.mkdir()
    shutil.copy2(GOLDEN, logs / FIRST)
    speed = tmp_path / 'speed.tsv'
    speed.write_text(f'{FIRST}\tall\t{rc.head_hash(logs / FIRST)}\twhy\n', encoding='utf-8')
    monkeypatch.setattr(replay_speed, 'GUARD_LOGS', speed)
    monkeypatch.setattr(replay_speed, 'GUARD_PAIRS', 1)
    monkeypatch.setattr(rc, 'export_tree', lambda revision, cache: ROOT)
    rc.main(['--before', str(ROOT), '--after', str(ROOT), '--cache', str(tmp_path / 'cache'), '--logs', str(logs),
             '--quiet', str(logs / FIRST), '--speed'])
    block = _block(capsys.readouterr().out)
    assert '2 fights compared; 0 fights differ' in block and block.count('(') and block.count(' 1 pairs)') == 2
