"""
Pytest configuration and shared fixtures for ESO analyzer tests.
"""

import contextlib
import gc
import importlib
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


# What the whole suite may take in one process on the maintainer's machine
# (SuiteClock). Raise it only with a reason to give in the commit
SUITE_BUDGET_S = 120


def _under(path, folders) -> bool:
    where = Path(path).resolve()
    return any(where.is_relative_to(folder) for folder in folders)


class RealLogGuard:
    """What keeps the tests off the developer's own Encounter.log (see
    no_real_log): whether the app's search for the log runs, the folders a
    log may be read in, the ones it may be archived in, and the reads and
    archives refused so far."""

    def __init__(self, read_in, archive_in):
        self.read_in = read_in
        self.archive_in = archive_in
        self.search = False
        self.refused = []

    def may_read(self, path) -> bool:
        return _under(path, self.read_in)

    def may_archive(self, path) -> bool:
        return _under(path, self.archive_in)

    def refuse(self, what: str, path, rule: str) -> None:
        self.refused.append(f"{what} {path}")
        raise AssertionError(f"{what} {path}: {rule} (tests/conftest.py, no_real_log)")

    def fail_if_refused(self) -> None:
        if self.refused:
            refused = "; ".join(self.refused)
            self.refused.clear()
            pytest.fail("outside the test's folders: " + refused)

    @contextlib.contextmanager
    def for_a_test(self, search: bool):
        """One test's use of the guard: the search runs only if the test
        asked for it, and anything refused meanwhile fails the test when
        this closes. The engine builds its monitor on a thread of its own,
        where a raised error reaches nothing that fails a test."""
        before, self.search = self.search, search
        try:
            yield self
        finally:
            self.search = before
        self.fail_if_refused()


def _importable(name: str):
    """The app module *name*, or None on a machine that cannot import it (a
    bare Python running the scripts' tests): no test there can reach a log
    through it either, so there is nothing of it to guard."""
    try:
        return importlib.import_module(name)
    except ImportError:
        return None


@contextlib.contextmanager
def guarded_logs(read_in, archive_in):
    """Stand a RealLogGuard between the app and the logs while this is
    open; the guard.

    The search finds nothing unless the guard's ``search`` is on. It is
    replaced under both names it is reached by: esolog_tail's, which
    split_retention asks at each call, and the one app_startup took when it
    was imported. A LogFileMonitor on a path outside *read_in*, or a
    LogArchiver.archive on one outside *archive_in*, raises before it
    touches the file."""
    guard = RealLogGuard(read_in, archive_in)
    with pytest.MonkeyPatch.context() as patch:
        esolog_tail = _importable("esolog_tail")
        if esolog_tail is not None:
            search = esolog_tail._find_eso_log_file

            def guarded_search(*args, **kwargs):
                return search(*args, **kwargs) if guard.search else None

            monitor_init = esolog_tail.LogFileMonitor.__init__

            def guarded_init(self, analyzer, log_file, *args, **kwargs):
                if not guard.may_read(log_file):
                    guard.refuse("LogFileMonitor on", log_file,
                                 "a test reads logs only under the temporary folders or the repository")
                monitor_init(self, analyzer, log_file, *args, **kwargs)

            patch.setattr(esolog_tail, "_find_eso_log_file", guarded_search)
            patch.setattr(esolog_tail.LogFileMonitor, "__init__", guarded_init)
            app_startup = _importable("app_startup")
            if app_startup is not None:
                patch.setattr(app_startup, "_find_eso_log_file", guarded_search)
        log_archiver = _importable("log_archiver")
        if log_archiver is not None:
            archive = log_archiver.LogArchiver.archive

            def guarded_archive(self, log_path, *args, **kwargs):
                if not guard.may_archive(log_path):
                    guard.refuse("LogArchiver.archive of", log_path,
                                 "a test archives logs only under the temporary folders")
                return archive(self, log_path, *args, **kwargs)

            patch.setattr(log_archiver.LogArchiver, "archive", guarded_archive)
        yield guard
    guard.fail_if_refused()


@pytest.fixture(scope="session", autouse=True)
def _no_real_addons(tmp_path_factory):
    """No test finds the addons of the game installed on this machine: the
    Documents folder the players' icons are looked for under is none (issue
    #384). A test of the icons names a folder of its own. With the real one,
    a page in a test would show icons on one machine and none on another.

    Nor the markers the raid addons saved: the AddOns folder they are read
    beside (addon_markers.addons_folder) is found only under the tests'
    temporary folders, whatever folder, log or Documents a test names."""
    player_icons = _importable("gui.player_icons")
    addon_markers = _importable("addon_markers")
    with pytest.MonkeyPatch.context() as patch:
        if player_icons is not None:
            patch.setattr(player_icons, "documents", lambda: "")
        if addon_markers is not None:
            find = addon_markers.addons_folder

            def guarded_folder(*args, **kwargs):
                found = find(*args, **kwargs)
                inside = found is not None and _under(found, temporary_folders(tmp_path_factory))
                return found if inside else None

            guarded_folder.__wrapped__ = find
            patch.setattr(addon_markers, "addons_folder", guarded_folder)
        yield


def temporary_folders(tmp_path_factory) -> list:
    """Where the tests keep files of their own: the system's temporary
    folder (tempfile) and pytest's (tmp_path), which --basetemp or
    PYTEST_DEBUG_TEMPROOT can put somewhere else."""
    return [Path(tempfile.gettempdir()).resolve(), tmp_path_factory.getbasetemp().resolve()]


@pytest.fixture(scope="session", autouse=True)
def _real_log_guard(tmp_path_factory):
    """The guard of no_real_log, in place for the whole run and not test by
    test, so it is there for a class's or a module's own set-up too, which
    pytest runs before any test's fixtures."""
    temporary = temporary_folders(tmp_path_factory)
    with guarded_logs(read_in=[*temporary, REPO_ROOT], archive_in=temporary) as guard:
        yield guard


@pytest.fixture(autouse=True)
def no_real_log(request, _real_log_guard):
    """A test never finds the developer's own Encounter.log, and the app's
    start-up cannot replay or archive it (issue #330).

    With no log path in its config the app looks for the game's log under
    the home folder, and on a machine with the game installed it finds the
    real one. Two tests of the pane before the first fight set no path: the
    engine each started replayed the whole live log, 37 s between them on
    the maintainer's machine, and its start-up archive check ran on that
    log too, which by default zips a log that has grown by 1 GB. A CI
    runner has no log, so nothing showed there.

    So in a test the search finds nothing, as it does on a machine without
    the game. A test of the search itself asks for it with
    ``@pytest.mark.log_search`` and points it at a folder of its own.

    The search is not the only way to a log (a path in a config, one passed
    in), so the two things the start-up does to a log are checked as well:
    a LogFileMonitor, which replays the log's last session, is refused
    outside the temporary folders and the repository, and
    LogArchiver.archive, which writes a zip and can delete the log, outside
    the temporary folders. Either raises, and the test fails when it ends
    even if an engine thread swallowed the error. Nothing else is checked:
    a test that hands a real log to the splitter, say, would read it.

    The guard is what this fixture yields, for the tests of it."""
    asks = request.node.get_closest_marker("log_search") is not None
    with _real_log_guard.for_a_test(search=asks) as guard:
        yield guard


def pytest_configure(config):
    """The garbage collector runs only on the main thread, after each test
    (see _free_test_widgets_on_the_ui_thread). Left automatic, it runs on
    whichever thread is allocating, and the engine threads the GUI tests
    start run Python: on Python 3.14 a run of the suite saw one or two
    collections on an engine thread. One that found GUI objects would free
    them off the UI thread.

    The '&' mnemonics are turned on, as the app turns them on at start-up
    on macOS (gui.keys.use_alt_letters), so the tabs' Alt letters are
    tested there as the app has them. They are already on elsewhere."""
    gc.disable()
    config.pluginmanager.register(SuiteClock(config), "suite_clock")
    try:
        from PySide6.QtGui import qt_set_sequence_auto_mnemonic
    except ImportError:
        return
    qt_set_sequence_auto_mnemonic(True)


class SuiteClock:
    """Says at the end of a run of the whole suite what it took against its
    budget, and which files took the most when it is over it (issue #519).

    The suite went from 58 s to 191 in the three weeks after issue #330
    made it fast, and nothing said so. 50 s of that was in no one test: each
    test added made the later ones' collections slower
    (pytest_runtest_protocol), which a list of the slowest tests, all that
    CI prints, cannot show.

    It is said and never fails the run: the time is the machine's as much
    as the suite's, and the budget is for the maintainer's. A CI runner
    takes longer, and so does a machine that is doing something else.

    Nothing is said of a run that is not the whole suite in one process: of
    files or tests picked, one stopped early, one a file of which could not
    be read, or one spread over workers. pytest does not name every test it
    leaves out: --lf passes over whole files, as the --ignore options do,
    and says so to no hook, so those options are asked for by name. --lf is
    the cache plugin's, and is no option at all under -p no:cacheprovider."""

    LEAVE_FILES_OUT = ("lf", "ignore", "ignore_glob")

    def __init__(self, config):
        self.began = time.perf_counter()
        folders = (REPO_ROOT, REPO_ROOT / "tests")
        self.whole = (all(Path(arg).resolve() in folders for arg in config.args)
                      and config.getoption("dist", "no") == "no"
                      and not any(config.getoption(name, None) for name in self.LEAVE_FILES_OUT))
        self.ended = 0
        self.files = Counter()

    def pytest_deselected(self, items):
        self.whole = self.whole and not items

    def pytest_collectreport(self, report):
        self.whole = self.whole and not report.failed

    def pytest_runtest_logreport(self, report):
        self.files[report.nodeid.partition("::")[0]] += report.duration
        self.ended += report.when == "teardown"

    def lines(self, tests: int, seconds: float) -> list:
        """What to say of a run that collected *tests* tests and took *seconds*."""
        if not self.whole or not tests or self.ended < tests:
            return []
        said = f"the whole suite took {seconds:.0f} s; its budget is {SUITE_BUDGET_S} s on the maintainer's machine"
        if seconds <= SUITE_BUDGET_S:
            return [said]
        return [f"{said}: OVER by {seconds - SUITE_BUDGET_S:.0f} s. The files that took the most:",
                *(f"  {took:5.1f} s  {name}" for name, took in self.files.most_common(10))]

    def pytest_terminal_summary(self, terminalreporter):
        session = terminalreporter._session
        for line in self.lines(session.testscollected, time.perf_counter() - self.began):
            terminalreporter.write_line(line)


def pytest_collection_finish(session):
    """Leave what is alive once the tests are collected out of every later
    collection (issue #330).

    The full collection after each GUI test (see
    _free_test_widgets_on_the_ui_thread) walks every object Python tracks.
    About 160,000 of them are alive by now and stay so to the end of the
    run: the modules, classes and functions of the test files and of what
    those import at the top (most of the engine, with the game data
    tables), and the collected tests themselves. The suite's 700 full
    collections walked them every time: 68 ms a collection, 47 s of a
    110 s run. gc.freeze() puts them where the collector does not look, and
    a full collection then walks only what the tests have made since. That
    takes in a module first imported inside a test, as most of the gui's
    are: it comes after the freeze and is still walked, until its file's
    last test is over (pytest_runtest_protocol).

    What is freed, when and on which thread is as before: the collections
    are as many, and a frozen object is still freed when its last reference
    goes. The exception is a frozen object in a reference cycle: one that
    is garbage already is collected first, but one that becomes garbage
    later stays to the end of the run, with whatever it holds. Two things
    follow.

    - A unittest test's TestCase object is not frozen
      (_made_again_for_its_run). It is the one frozen thing that was
      dropped in a cycle all through the run.
    - A test does not drop a module or class that was imported before its
      own file's tests began (by reloading the module, say).

    A frozen object is also left out of gc.get_objects() and
    gc.get_referrers(). A probe that asks who holds a leaked window calls
    gc.unfreeze() first: without it the test class or module that holds
    the window is missing from the answer."""
    for item in session.items:
        _made_again_for_its_run(item)
    gc.collect()
    gc.freeze()


def pytest_sessionfinish():
    """Clear the offscreen clipboard while Python is up. Offscreen, Qt frees
    what was copied last only as the process ends, after Python has shut
    down, and the data of a picture of a page is an object made in Python
    (gui.page_picture.put_on_clipboard, issue #553): a run whose last copy
    was one passed every test and then crashed. On the platforms people use
    Qt frees it with the QApplication."""
    gui = sys.modules.get("PySide6.QtGui")
    app = gui and gui.QGuiApplication.instance()
    if app is not None and app.platformName() == "offscreen":
        app.clipboard().clear()


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item, nextitem):
    """After a test file's last test, once its class's and module's teardowns
    are done, leave what is still alive out of the later collections, as
    pytest_collection_finish does before the first test (issue #519).

    What outlives a file is there to the end of the run: four objects for
    each of the three reports pytest keeps of a test, the modules the file
    was the first to import, the tables they read. A run of 5,200 tests
    ended with 189,000 such objects, and each full collection walked those
    made so far: 2 ms at the start of the run, 110 at its end, 50 s of a
    run of 191, so every test added made all the later ones slower.

    The rule of pytest_collection_finish holds here too: an object frozen
    in a reference cycle that becomes garbage later stays to the end of the
    run. The full collection first means none is garbage already."""
    result = yield
    if nextitem is None or nextitem.path != item.path:
        gc.collect()
        gc.freeze()
    return result


def _made_again_for_its_run(item) -> None:
    """Drop the TestCase object pytest made for a unittest test when it
    collected the test; pytest makes another when the test is set up.

    pytest drops the object once the test has run, and a set-up often
    leaves it in a reference cycle (self.find = lambda: self.game), which
    the next full collection frees. Frozen, it never would be: with every
    TestCase object frozen, a run of the suite ended with 64 of them
    uncollected and 3,000 objects they held (issue #330).

    The two attributes are pytest's own (_pytest.python.Function), set
    here as its teardown of a unittest test leaves them. Should pytest
    rename them this does nothing, and the test of it in
    tests/unit/test_collector_rules.py fails."""
    if isinstance(getattr(item, "_instance", None), unittest.TestCase):
        item._obj = None
        del item._instance


@contextlib.contextmanager
def collector_kept_off():
    """Around one test's run: fail the test if Python's automatic collector
    is on when it starts or when it ends, and turn the collector off again
    either way.

    pytest_configure turns it off for the whole run, so a test that turns
    it on (a gc.enable() to put back what it took to be there) turns it on
    for every test after it. One did from October to December 2026: the
    tests after it in the run, the window-layout test of issue #18 among
    them, had collections on whichever thread was allocating, and a
    measured run saw one off the main thread (issue #330).

    On at the start, it was turned on by what ran since the test before: a
    class's or module's set-up or teardown, or a fixture's. The test that
    finds it so does not run, and its failure says where to look. A test
    that fails for a reason of its own keeps that failure, and the
    collector is turned off without a word.

    A test marked as an expected failure is not covered: pytest takes
    this failure for the one it expects and reports XFAIL. The collector
    is turned off all the same. No test in the suite is marked so."""
    if gc.isenabled():
        gc.disable()
        pytest.fail("Python's automatic garbage collector was on when the test began: a set-up or teardown that "
                    "ran before it (a setUpClass, a tearDownClass, a fixture) turned it on; the suite keeps it "
                    "off, so put back what gc.isenabled() said before (tests/conftest.py, issue #18)")
    try:
        yield
    finally:
        left_on = gc.isenabled()
        gc.disable()
    if left_on:
        pytest.fail("the test left Python's automatic garbage collector on; the suite keeps it off, "
                    "so put back what gc.isenabled() said before (tests/conftest.py, issue #18)")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    """Every test's run is watched for the collector (collector_kept_off).

    A hook around the run and not a fixture, for two reasons. The failure
    is the test's own, where a fixture's would be an error at the teardown
    of a test reported as passed. And the collector is off again before
    any fixture is undone: _free_test_widgets_on_the_ui_thread closes
    windows and stops engine threads, which is when a collection on
    another thread would do the harm of issue #18."""
    with collector_kept_off():
        return (yield)


@pytest.fixture(autouse=True)
def _free_test_widgets_on_the_ui_thread(no_real_log):
    """Free the windows and widgets a test leaves behind before the next test
    starts, on the UI thread (issue #18).

    It takes no_real_log so that fixture is set up first and undone last: a
    window this one closes has an engine thread, and what that thread was
    refused must be counted against this test, after the thread has stopped.

    GUI tests close their windows but do not delete them, and several of the
    app's objects sat in reference cycles, so by the end of the suite about
    40 main windows and 50 fight views were still alive, waiting for Python's
    garbage collector, which frees things on whichever thread is allocating.
    Had a collection on an engine thread found GUI objects, it would have
    freed them off the UI thread, the kind of fault the whole suite gave
    GitHub's Windows runner on 2026-10-15. So after each test this closes any
    window left open, which also stops its engine thread, deletes the app's
    top-level widgets, runs the queued deletions and collects the garbage
    here, where pytest_configure leaves the collector's only runs. Qt's own
    top-level widgets (tooltips, popups) are left alone.

    Before the test, a modifier key that what ran before it left held is
    let go (modifiers_let_go): a test before it, or a class's or module's
    set-up, which runs before this fixture is set up."""
    modifiers_let_go()
    yield
    try:
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
    except ImportError:
        QApplication = None
    app = QApplication.instance() if QApplication is not None else None
    ours = ([w for w in app.topLevelWidgets() if not type(w).__module__.startswith("PySide6")]
            if app is not None else [])
    for widget in ours:
        thread = getattr(widget, "worker_thread", None)
        if widget.isVisible() or (thread is not None and thread.isRunning()):
            widget.close()
        widget.deleteLater()
    if ours:
        # Queued calls first (a finished engine thread hands its worker
        # over), then the deletions they and the loop above posted
        for _ in range(3):
            app.processEvents()
            app.sendPostedEvents(None, QEvent.DeferredDelete)
    # A full collection after a GUI test; the young generations otherwise,
    # which keeps the suite's time (a full one after every test tripled it)
    gc.collect() if ours else gc.collect(1)


def modifiers_let_go() -> None:
    """Put Qt's record of the modifier keys held down back to none.

    Qt keeps the modifiers named by the last key or mouse event, for the
    whole app (QGuiApplication.keyboardModifiers()). A test's
    QTest.keyClick(widget, key, Qt.ShiftModifier) sends the release with
    Shift still named, so Shift stayed held for the tests after it, until
    one sent an event that named none. The positions window's step buttons
    read that record: after such a test they stepped a tenth of a second
    where test_the_buttons_step_a_second expects a second, and it failed
    in some orders of the suite (issue #330).

    A key release that names no modifier clears it. Qt takes the record
    only from an event marked as the system's own, which QTest can send
    and plain Python cannot, and QTest sends to a widget: one made for
    this and deleted again, and only when a modifier is held.

    Every test begins with none held: _free_test_widgets_on_the_ui_thread
    calls this as the test is set up. The mouse buttons Qt records in the
    same way (a press with no release) are left as they are: nothing in
    the app reads them."""
    try:
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QApplication, QWidget
    except ImportError:
        return
    app = QApplication.instance()
    if not isinstance(app, QApplication) or QGuiApplication.keyboardModifiers() == Qt.NoModifier:
        return
    from PySide6.QtTest import QTest
    widget = QWidget()
    QTest.keyRelease(widget, Qt.Key_Shift)
    widget.deleteLater()
    app.sendPostedEvents(widget, QEvent.DeferredDelete)


@pytest.fixture
def sample_analyzer():
    """Create a sample ESOLogAnalyzer for testing."""
    from esolog_tail import ESOLogAnalyzer
    return ESOLogAnalyzer()


@pytest.fixture
def sample_encounter():
    """Create a sample CombatEncounter for testing."""
    from esolog_tail import CombatEncounter
    encounter = CombatEncounter()
    
    # Add sample players
    encounter.add_player("1", "Player1", "@player1", "117")
    encounter.add_player("2", "Player2", "@player2", "6")
    
    return encounter


@pytest.fixture
def sample_log_lines():
    """Provide sample log lines for testing."""
    return {
        'unit_added': '5,UNIT_ADDED,1,PLAYER,T,1,0,F,117,7,"Beam Hal","@brainsnorkel",17085246191555785013,50,3084,0,PLAYER_ALLY,T',
        'ability_info': '2928,ABILITY_INFO,84734,"Test Ability","/esoui/art/icons/ability_mage_065.dds",T,T',
        'begin_cast': '2928,BEGIN_CAST,0,F,4021667,84734,1,22762/22762,26657/26657,13021/13021,500/500,1000/1000,0,0.2696,0.5942,5.5492,0,0/0,0/0,0/0,0/0,0/0,0,0.0000,0.0000,0.0000',
        'effect_changed': '526,EFFECT_CHANGED,GAINED,1,1857418,28012,6,32417/32417,0/0,0/0,0/0,0/0,0,0.3851,0.7801,2.6373,16,52831/52831,0/0,0/0,0/0,0/0,0,0.3705,0.8056,6.0084'
    }


@pytest.fixture
def sample_abilities():
    """Provide sample ability sets for testing."""
    return {
        'templar_healer': {
            "Breath of Life", "Honor the Dead", "Healing Ritual",
            "Puncturing Sweeps", "Radiant Destruction"
        },
        'sorcerer_dps': {
            "Crystal Fragments", "Streak", "Lightning Form",
            "Hardened Ward", "Daedric Curse"
        }
    }


