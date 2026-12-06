"""A test never reads or archives the developer's own Encounter.log (issue
#330): the no_real_log fixture of tests/conftest.py, which every test gets.

Each test here plants a log where the game would keep one, under a home
folder of its own, so it shows the fixture at work on a CI runner too,
where there is no game and the search would find nothing anyway."""

import ast
import threading
from pathlib import Path
from unittest import mock

import pytest

import app_startup
import esolog_tail
import split_retention
from app_config import AppConfig
from log_archiver import LogArchiver

_LOGS = Path('Documents') / 'Elder Scrolls Online' / 'live' / 'Logs'
# Outside every test folder, and no log: were the guard ever to let these
# tests through, they would still read and archive nothing
OUTSIDE = Path.home() / 'esolog-tail-tests-no-such-folder' / 'Encounter.log'


@pytest.fixture
def home_with_a_log(tmp_path):
    """A home folder with an Encounter.log where the search looks on
    every platform; the log's path."""
    log = tmp_path / _LOGS / 'Encounter.log'
    log.parent.mkdir(parents=True)
    log.write_text('', encoding='utf-8')
    with mock.patch.object(esolog_tail.Path, 'home', return_value=tmp_path):
        yield log


def _config(tmp_path) -> AppConfig:
    return AppConfig(path=tmp_path / 'config.json')


def test_the_search_finds_nothing_by_either_way_to_it(home_with_a_log, tmp_path):
    """The engine's start-up and the window ask through different
    functions; neither finds the log that is there."""
    config = _config(tmp_path)
    assert config.get('log_path') is None
    assert app_startup.resolve_log_path(config) is None
    assert split_retention.resolve_log('') is None
    assert split_retention.resolve_log(None) is None


def test_a_start_up_with_no_log_path_reads_nothing(home_with_a_log, tmp_path):
    """What the two tests of issue #330 did: an engine started on a config
    with no log path. It waits for a log instead of replaying the one the
    search would have found."""
    result = app_startup.run_startup_sequence(_config(tmp_path), [])
    assert result.log_path is None
    assert result.monitor is None
    assert result.archive_path is None


@pytest.mark.log_search
def test_a_test_that_asks_for_the_search_gets_it(home_with_a_log, tmp_path):
    assert app_startup.resolve_log_path(_config(tmp_path)) == home_with_a_log
    assert split_retention.resolve_log('') == home_with_a_log


def test_a_configured_path_is_not_a_search(tmp_path):
    config = _config(tmp_path)
    config.set('log_path', str(tmp_path / 'Encounter.log'))
    assert app_startup.resolve_log_path(config) == tmp_path / 'Encounter.log'
    assert split_retention.resolve_log(str(tmp_path / 'Encounter.log')) == tmp_path / 'Encounter.log'


def test_a_monitor_on_a_log_outside_the_test_folders_is_refused(no_real_log):
    with pytest.raises(AssertionError, match='LogFileMonitor on'):
        esolog_tail.LogFileMonitor(esolog_tail.ESOLogAnalyzer(), OUTSIDE)
    assert no_real_log.refused == [f'LogFileMonitor on {OUTSIDE}']
    no_real_log.refused.clear()  # or the fixture fails this test, as it should any other


def test_a_monitor_given_its_log_by_name_is_refused_too(no_real_log):
    with pytest.raises(AssertionError, match='LogFileMonitor on'):
        esolog_tail.LogFileMonitor(analyzer=esolog_tail.ESOLogAnalyzer(), log_file=OUTSIDE)
    assert len(no_real_log.refused) == 1
    no_real_log.refused.clear()


def test_an_archive_of_a_log_outside_the_test_folders_is_refused(no_real_log, tmp_path):
    archiver = LogArchiver(_config(tmp_path))
    with pytest.raises(AssertionError, match='LogArchiver.archive of'):
        archiver.archive(OUTSIDE)
    assert no_real_log.refused == [f'LogArchiver.archive of {OUTSIDE}']
    no_real_log.refused.clear()


def test_a_refusal_an_engine_thread_swallowed_still_fails_the_test(no_real_log):
    """The engine builds its monitor on a thread of its own, where a raised
    error reaches nothing that fails a test; the guard fails it when it
    closes, which for a test is when the test ends."""
    from tests.conftest import guarded_logs
    seen = []

    def engine():
        try:
            esolog_tail.LogFileMonitor(esolog_tail.ESOLogAnalyzer(), OUTSIDE)
        except AssertionError:
            seen.append('swallowed')

    with (pytest.raises(pytest.fail.Exception, match="outside the test's folders: LogFileMonitor on"),
          pytest.MonkeyPatch.context() as patch,
          guarded_logs(patch, no_real_log.grounds)):
        thread = threading.Thread(target=engine)
        thread.start()
        thread.join()
        assert seen == ['swallowed']
    # The inner guard refused it; this test's own never saw it
    assert no_real_log.refused == []


def test_a_guard_that_refused_nothing_closes_quietly(no_real_log, tmp_path):
    from tests.conftest import guarded_logs
    log = tmp_path / 'Encounter.log'
    log.write_text('', encoding='utf-8')
    with pytest.MonkeyPatch.context() as patch, guarded_logs(patch, no_real_log.grounds) as inner:
        esolog_tail.LogFileMonitor(esolog_tail.ESOLogAnalyzer(), log)
    assert inner.refused == []


def test_the_windows_are_closed_before_the_search_comes_back():
    """A window a test leaves open has an engine thread that looks for the
    log every two seconds. The fixture that closes those windows takes
    no_real_log as an argument, which is what makes pytest undo it first
    and this one last; the argument is otherwise unused, so it is held
    here."""
    conftest = Path(__file__).parent.parent / 'conftest.py'
    tree = ast.parse(conftest.read_text(encoding='utf-8'))
    arguments = {node.name: [arg.arg for arg in node.args.args]
                 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    assert 'no_real_log' in arguments['_free_test_widgets_on_the_ui_thread']


def test_a_log_in_the_tests_own_folder_is_read_and_archived(no_real_log, tmp_path):
    log = tmp_path / 'Encounter.log'
    log.write_text('', encoding='utf-8')
    monitor = esolog_tail.LogFileMonitor(esolog_tail.ESOLogAnalyzer(), log)
    assert monitor.log_file == log
    LogArchiver(_config(tmp_path)).archive(log)
    assert no_real_log.refused == []


def test_the_fixture_log_in_the_repository_is_allowed(no_real_log):
    fixture = Path(__file__).parent.parent / 'fixtures' / 'golden_fight.log'
    assert no_real_log.allows(fixture)
    assert no_real_log.allows(str(fixture))
    assert not no_real_log.allows(OUTSIDE)
