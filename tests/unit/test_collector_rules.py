"""The suite's rules for Python's garbage collector (tests/conftest.py):
it never runs by itself, so never on an engine thread (issue #18), and the
collections the suite does run leave out what was alive before the first
test (issue #330) and what each test file left (issue #519)."""

import gc
import unittest
from pathlib import Path
from types import SimpleNamespace

import pytest

from tests import conftest
from tests.conftest import collector_kept_off


def test_the_collector_does_not_run_by_itself_in_a_test():
    assert not gc.isenabled()


def test_a_test_that_leaves_the_collector_on_fails_and_it_is_turned_off_again():
    with pytest.raises(pytest.fail.Exception, match="left Python's automatic garbage collector on"), \
            collector_kept_off():
        gc.enable()
    assert not gc.isenabled()


def test_a_test_that_leaves_the_collector_off_passes():
    with collector_kept_off():
        gc.enable()
        gc.disable()


def test_a_test_that_fails_with_the_collector_on_keeps_its_own_failure_and_it_is_turned_off():
    try:
        with pytest.raises(KeyError, match="its own failure"), collector_kept_off():
            gc.enable()
            raise KeyError("its own failure")
        off_again = not gc.isenabled()
    finally:
        gc.disable()
    assert off_again


def test_a_collector_found_on_fails_the_test_that_finds_it_and_the_test_does_not_run():
    """What a tearDownClass or a fixture's teardown before the test did: the
    failure says so, where the test's own run is not to blame."""
    ran = []
    gc.enable()
    try:
        with pytest.raises(pytest.fail.Exception, match="was on when the test began: a set-up or teardown"), \
                collector_kept_off():
            ran.append(True)
        off_again = not gc.isenabled()
    finally:
        gc.disable()
    assert off_again and not ran


def test_every_test_is_watched_for_it(request):
    """The watch is a wrapper around every test's run, so the failure is the
    test's own and comes before any fixture is undone."""
    ours = [(impl.function, impl.wrapper)
            for impl in request.config.hook.pytest_runtest_call.get_hookimpls() if impl.plugin is conftest]
    assert ours == [(conftest.pytest_runtest_call, True)]


def test_the_watch_fails_a_run_that_leaves_the_collector_on():
    watch = conftest.pytest_runtest_call(item=None)
    next(watch)
    try:
        # The test's run, between the wrapper's two halves
        gc.enable()
        with pytest.raises(pytest.fail.Exception, match="left Python's automatic garbage collector on"):
            watch.send(None)
        off_again = not gc.isenabled()
    finally:
        gc.disable()
    assert off_again


def test_what_was_alive_before_the_first_test_is_left_out_of_the_collections():
    """The app's and the tests' own modules, classes and functions and the
    collected tests, which every full collection would otherwise walk. A
    function of this file is one of them: it is not among the objects the
    collector looks at."""
    assert gc.get_freeze_count() > 0
    walked = gc.get_objects()
    assert not any(item is test_every_test_is_watched_for_it for item in walked)


@pytest.mark.parametrize("after, done", [
    ("test_one.py", []),                       # the same file goes on
    ("test_two.py", ["collect", "freeze"]),    # garbage first, or it would be kept to the end
    (None, ["collect", "freeze"]),
])
def test_what_a_file_leaves_is_left_out_once_its_last_test_is_over(monkeypatch, after, done):
    did = []
    around = conftest.pytest_runtest_protocol(SimpleNamespace(path=Path("test_one.py")),
                                              after and SimpleNamespace(path=Path(after)))
    next(around)
    assert did == []  # the test and the teardowns are still to come
    with monkeypatch.context() as patch, pytest.raises(StopIteration) as ended:
        patch.setattr(gc, "collect", lambda: did.append("collect"))
        patch.setattr(gc, "freeze", lambda: did.append("freeze"))
        around.send(True)
    assert ended.value.value is True and did == done


def test_every_test_is_followed_by_that(request):
    ours = [(impl.function, impl.wrapper)
            for impl in request.config.hook.pytest_runtest_protocol.get_hookimpls() if impl.plugin is conftest]
    assert ours == [(conftest.pytest_runtest_protocol, True)]


class TestCaseObjects(unittest.TestCase):

    def test_a_unittest_tests_own_object_is_not_frozen(self):
        """pytest makes it when it collects the test and drops it after the
        run. A set-up often leaves it in a reference cycle, as here; frozen,
        the cycle would never be collected, nor anything it holds."""
        self.find = lambda: self
        self.assertTrue(any(item is self for item in gc.get_objects()))
