"""A test never finds the developer's own Encounter.log, and the app's
start-up cannot replay or archive it (issue #330): the guard of
tests/conftest.py, which every test gets as the no_real_log fixture.

Each test of the search plants a log where the game would keep one, under
a home folder of its own, so it shows the guard at work on a CI runner
too, where there is no game and the search would find nothing anyway."""

import ast
import sys
import threading
from pathlib import Path
from unittest import mock

import pytest

import app_startup
import esolog_tail
import split_retention
from app_config import AppConfig
from log_archiver import LogArchiver
from tests.conftest import guarded_logs, temporary_folders

_LOGS = Path('Documents') / 'Elder Scrolls Online' / 'live' / 'Logs'
_FIXTURES = Path(__file__).parent.parent / 'fixtures'
# Outside every folder a test may use, wherever the home and temporary
# folders are, and no log: were the guard ever to let these tests through,
# they would still read and archive nothing
OUTSIDE = Path(Path(__file__).resolve().anchor) / 'esolog-tail-tests-no-such-folder' / 'Encounter.log'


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


def _monitor(log):
    return esolog_tail.LogFileMonitor(esolog_tail.ESOLogAnalyzer(), log)


# ---- the search ----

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


def test_the_search_is_off_again_after_a_test_that_asked(no_real_log, home_with_a_log):
    with no_real_log.for_a_test(search=True):
        assert split_retention.resolve_log('') == home_with_a_log
    assert split_retention.resolve_log('') is None


def test_a_configured_path_is_not_a_search(tmp_path):
    config = _config(tmp_path)
    config.set('log_path', str(tmp_path / 'Encounter.log'))
    assert app_startup.resolve_log_path(config) == tmp_path / 'Encounter.log'
    assert split_retention.resolve_log(str(tmp_path / 'Encounter.log')) == tmp_path / 'Encounter.log'


# ---- a monitor or an archive outside the test's folders ----

def test_a_monitor_on_a_log_outside_the_test_folders_is_refused(no_real_log):
    with pytest.raises(AssertionError, match='LogFileMonitor on'):
        _monitor(OUTSIDE)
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


def test_a_log_in_the_repository_is_read_but_not_archived(no_real_log, tmp_path):
    """An archive writes a zip, beside the log unless told where, and can
    delete the log: the fixture logs are for reading. The one named here is
    not there, so nothing would be written were the archive let through."""
    assert no_real_log.may_read(_FIXTURES / 'golden_fight.log')
    assert no_real_log.may_read(str(_FIXTURES / 'golden_fight.log'))
    assert not no_real_log.may_archive(_FIXTURES / 'golden_fight.log')
    assert not no_real_log.may_read(OUTSIDE)
    with pytest.raises(AssertionError, match='LogArchiver.archive of'):
        LogArchiver(_config(tmp_path)).archive(_FIXTURES / 'no-such-log' / 'Encounter.log')
    no_real_log.refused.clear()


def test_a_log_in_the_tests_own_folder_is_read_and_archived(no_real_log, tmp_path):
    log = tmp_path / 'Encounter.log'
    log.write_text('', encoding='utf-8')
    assert _monitor(log).log_file == log
    archive = LogArchiver(_config(tmp_path)).archive(log)
    assert archive is not None and archive.exists()
    assert no_real_log.refused == []


def test_pytests_own_temporary_folder_is_one_of_the_tests_folders(no_real_log, tmp_path):
    """--basetemp or PYTEST_DEBUG_TEMPROOT can put tmp_path outside the
    system's temporary folder; the folders are asked of pytest itself."""
    class Factory:
        def getbasetemp(self):
            return OUTSIDE.parent

    assert OUTSIDE.parent in temporary_folders(Factory())
    assert no_real_log.may_read(tmp_path / 'Encounter.log')
    assert no_real_log.may_archive(tmp_path / 'Encounter.log')


# ---- when a refusal fails the test ----

def test_a_refusal_an_engine_thread_swallowed_still_fails_the_test(no_real_log):
    """The engine builds its monitor on a thread of its own, where a raised
    error reaches nothing that fails a test; the guard fails the test when
    its use of it closes, which is when the test ends."""
    seen = []

    def engine():
        try:
            _monitor(OUTSIDE)
        except AssertionError:
            seen.append('swallowed')

    with (pytest.raises(pytest.fail.Exception, match="outside the test's folders: LogFileMonitor on"),
          no_real_log.for_a_test(search=False)):
        thread = threading.Thread(target=engine)
        thread.start()
        thread.join()
        assert seen == ['swallowed']
    # Counted against the use that closed, and not again at this test's end
    assert no_real_log.refused == []


def test_a_test_that_was_refused_nothing_ends_quietly(no_real_log, tmp_path):
    log = tmp_path / 'Encounter.log'
    log.write_text('', encoding='utf-8')
    with no_real_log.for_a_test(search=False):
        _monitor(log)
    assert no_real_log.refused == []


def test_the_windows_are_closed_before_the_refusals_are_counted():
    """A window a test leaves open has an engine thread. The fixture that
    closes those windows takes no_real_log as an argument, which is what
    makes pytest undo it first and this one last, so what such a thread
    was refused fails the test that started it; the argument is otherwise
    unused, so it is held here."""
    conftest = Path(__file__).parent.parent / 'conftest.py'
    tree = ast.parse(conftest.read_text(encoding='utf-8'))
    arguments = {node.name: [arg.arg for arg in node.args.args]
                 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    assert 'no_real_log' in arguments['_free_test_widgets_on_the_ui_thread']


# ---- when the guard is there ----

class TestAClassesOwnSetUp:
    """pytest runs a class's set-up before any test's fixtures; the guard
    is in place for the whole run, so it is there already."""

    @classmethod
    def setup_class(cls):
        try:
            _monitor(OUTSIDE)
        except AssertionError as refusal:
            cls.outcome = str(refusal)
        else:
            cls.outcome = 'let through'

    def test_a_monitor_outside_the_test_folders_is_refused_there(self, no_real_log):
        assert self.outcome.startswith('LogFileMonitor on')
        # What the class's set-up was refused is counted against its first test
        assert no_real_log.refused == [f'LogFileMonitor on {OUTSIDE}']
        no_real_log.refused.clear()


def test_without_the_app_there_is_nothing_to_guard():
    """On a machine that cannot import the app's modules (a bare Python
    running the scripts' tests) the guard opens and closes around nothing,
    and a test of something else still runs."""
    monitor_init = esolog_tail.LogFileMonitor.__init__
    absent = dict.fromkeys(('esolog_tail', 'app_startup', 'log_archiver'))
    with mock.patch.dict(sys.modules, absent), guarded_logs([], []) as guard:
        assert esolog_tail.LogFileMonitor.__init__ is monitor_init
    assert guard.refused == []
