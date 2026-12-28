"""The replay check's speed guard, `replay_compare.py --speed` (issue #522):
which timings it calls a loss, which it refuses to judge, and what it writes
in the lines for the pull request.

The timings are given, never taken: a test that timed the engine would fail
on a busy machine, which is what the guard itself is careful about. One test
starts the real runs, and asks only that there is a finding."""

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / 'tests' / 'fixtures' / 'golden_fight.log'
QUICK = ROOT / 'tests' / 'replay' / 'quick.tsv'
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


def test_a_pairs_ratio_is_of_all_its_logs_together():
    """A short log's ratio moves most and matters least."""
    old, new = [[1.0, 2.0, 97.0], [1.0, 1.0, 8.0]], [[3.0, 6.0, 91.0], [1.0, 1.0, 18.0]]
    assert replay_speed.ratios(new, old) == [1.0, 2.0]


# --------------------------------------------------------------- the logs --

def _manifest_rows(path: Path) -> dict:
    lines = path.read_text(encoding='utf-8').splitlines()
    return {line.split('\t')[0]: line.split('\t')[1:3] for line in lines if line and not line.startswith('#')}


def test_the_timed_logs_are_whole_logs_of_the_quick_set():
    """Timing reads a log to its end, so a front part would not be what was picked."""
    timed, quick = _manifest_rows(SPEED), _manifest_rows(QUICK)
    assert len(timed) == 7
    for name, (size, head) in timed.items():
        assert size == 'all' and quick[name] == [size, head]


# ----------------------------------------------------- the whole command --

NAME = '250821084125-Golden.log'


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    """A logs folder with the golden log, which is also the one log to time;
    the version held against is a tree of the test's own, since the
    checkout CI makes has no old commits to export."""
    logs = tmp_path / 'logs'
    logs.mkdir()
    shutil.copy2(GOLDEN, logs / NAME)
    speed = tmp_path / 'speed.tsv'
    speed.write_text(f'# a set\n{NAME}\tall\t{rc.head_hash(logs / NAME)}\twhy\n', encoding='utf-8')
    monkeypatch.setattr(replay_speed, 'GUARD_LOGS', speed)
    kept = tmp_path / 'kept'
    (kept / 'src').mkdir(parents=True)
    (kept / 'data').mkdir()
    monkeypatch.setattr(rc, 'export_tree', lambda revision, cache: kept)
    return logs


def _command(capsys, folder, *args):
    status = rc.main(['--before', str(ROOT), '--after', str(ROOT), '--cache', str(folder.parent / 'cache'),
                      '--logs', str(folder), '--quiet', str(folder / NAME), *args])
    said = capsys.readouterr()
    return status, said.out, said.err


def _timed(monkeypatch, folder, before, after, kept):
    """Give the runs these seconds, by side and in turn. Before and after are
    one tree here, so a side is known by its place in the pair."""
    places = {'kept': iter(kept), 'before': iter(before), 'after': iter(after)}
    order = ['kept', 'before', 'after']
    turn = []

    def run(log, mode, tree, **_):
        if not turn:
            turn.extend(order)
            order.reverse()
        side = turn.pop(0)
        assert (tree == folder.parent / 'kept' / 'src') == (side == 'kept')
        return {'wall': next(places[side])}
    monkeypatch.setattr(replay_speed, 'run', run)


def _block(out: str) -> str:
    return out[out.index('For the pull request'):]


def test_without_the_option_nothing_is_timed(folder, capsys, monkeypatch):
    monkeypatch.setattr(replay_speed, 'run', lambda *a, **k: pytest.fail('timed'))
    status, out, _err = _command(capsys, folder)
    assert status == 0 and 'speed against' not in out and 'speed not' not in out


def test_steady_timings_put_both_figures_in_the_pull_requests_lines(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[10.1, 10.3, 9.9, 10.1], kept=[12, 12, 12, 12])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0
    block = _block(out)
    assert '0 fights differ' in block
    assert '  speed against before: no loss flagged, x1.010 the time (0.990 to 1.030, 4 pairs)\n' in block
    assert (f'  speed against {replay_speed.GUARD_SINCE}, the version held against: no loss flagged, '
            'x0.842 the time (0.825 to 0.858, 4 pairs)') in block


def test_a_loss_is_flagged_and_ends_with_status_1(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[12.5, 12.4, 12.6, 12.5], kept=[12, 12, 12, 12])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 1
    assert 'LOSS, over 10% in every pair, x1.250 the time (1.240 to 1.260, 4 pairs)\n' in _block(out)
    assert 'the version held against: no loss flagged' in out


def test_a_slow_drift_shows_against_the_version_held(folder, capsys, monkeypatch):
    """What the per-change figure cannot see: eight steps of 3%."""
    _timed(monkeypatch, folder, before=[12.2] * 4, after=[12.5] * 4, kept=[10] * 4)
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 1
    assert 'speed against before: no loss flagged' in out
    assert 'the version held against: LOSS' in out


def test_timings_that_disagree_give_no_figure(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[9, 10, 12, 10], kept=[10, 10, 10, 10])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0
    block = _block(out)
    assert 'speed against before not measured: the timings were not steady\n' in block
    assert ' the time (' not in block


def test_a_loss_every_pair_shows_is_flagged_without_a_figure_when_they_disagree(folder, capsys, monkeypatch):
    """December against the version held, with the machine busy for its last
    pair: every log took 1.3 to 1.5 times as long, and that is no "not measured"."""
    _timed(monkeypatch, folder, before=[10] * 4, after=[13.2, 13.5, 14.4, 15.8], kept=[13.2, 13.5, 14.4, 15.8])
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 1
    assert ('  speed against before: LOSS, over 10% in every pair; how much was not measured, '
            'since the timings were not steady\n') in _block(out)


def test_each_logs_own_ratio_is_above_the_pull_requests_lines(folder, capsys, monkeypatch):
    _timed(monkeypatch, folder, before=[10, 10, 10, 10], after=[12.5, 12.4, 12.6, 12.5], kept=[25, 25, 25, 25])
    _status, out, _err = _command(capsys, folder, '--speed')
    above = out[:out.index('For the pull request')]
    assert f'  x1.250  x0.500  {NAME}\n' in above and NAME not in _block(out)


def test_a_run_that_fails_leaves_the_comparison_standing(folder, capsys, monkeypatch):
    def run(log, mode, tree, **_):
        raise RuntimeError('the run of Golden.log ended with 1: no engine')
    monkeypatch.setattr(replay_speed, 'run', run)
    status, out, err = _command(capsys, folder, '--speed')
    assert status == 0 and '2 fights compared; 0 fights differ' in out
    assert 'speed not measured: a timed replay failed' in _block(out)
    assert 'no engine' in err and 'no engine' not in out


def test_a_tree_edited_while_it_was_timed_gives_no_figure(folder, capsys, monkeypatch):
    kept = folder.parent / 'kept'

    def run(log, mode, tree, **_):
        (kept / 'src' / 'engine.py').write_text('edited', encoding='utf-8')
        return {'wall': 1.0}
    monkeypatch.setattr(replay_speed, 'run', run)
    status, out, _err = _command(capsys, folder, '--speed')
    assert status == 0
    assert 'speed not measured: a tree changed while it was timed' in _block(out)


def test_the_logs_to_time_are_looked_for_before_any_replay(folder, capsys, monkeypatch):
    monkeypatch.setattr(rc, 'run_replays', lambda *a, **k: pytest.fail('replayed'))
    replay_speed.GUARD_LOGS.write_text('gone.log\tall\t0123456789abcdef\twhy\n', encoding='utf-8')
    status, _out, err = _command(capsys, folder, '--speed')
    assert status == 2 and 'gone.log: not in' in err


def test_a_zipped_log_cannot_be_timed_and_says_so(folder, capsys, monkeypatch):
    import zipfile
    monkeypatch.setattr(rc, 'run_replays', lambda *a, **k: pytest.fail('replayed'))
    with zipfile.ZipFile(folder / 'packed.log.zip', 'w') as archive:
        archive.write(GOLDEN, 'packed.log')
    head = rc.head_hash(folder / 'packed.log.zip')
    replay_speed.GUARD_LOGS.write_text(f'packed.log\tall\t{head}\twhy\n', encoding='utf-8')
    status, _out, err = _command(capsys, folder, '--speed')
    assert status == 2 and 'packed.log.zip is zipped: unpack it to time it' in err


def test_a_before_that_is_the_version_held_against_is_timed_once(folder, capsys, monkeypatch):
    """As on a branch cut from it: a third of the time saved, and both lines are there."""
    monkeypatch.setattr(rc, 'export_tree', lambda revision, cache: ROOT)
    trees = []

    def run(log, mode, tree, **_):
        trees.append(tree)
        return {'wall': 1.0}
    monkeypatch.setattr(replay_speed, 'run', run)
    _status, out, _err = _command(capsys, folder, '--speed')
    assert len(trees) == 2 * replay_speed.GUARD_PAIRS
    assert _block(out).count('no loss flagged, x1.000 the time') == 2


def test_the_real_runs_give_a_finding(folder, capsys, monkeypatch):
    """One pair, in processes of its own, of the engine as it is here."""
    monkeypatch.setattr(rc, 'export_tree', lambda revision, cache: ROOT)
    monkeypatch.setattr(replay_speed, 'GUARD_PAIRS', 1)
    _status, out, _err = _command(capsys, folder, '--speed')
    assert _block(out).count(' the time (') == 2
