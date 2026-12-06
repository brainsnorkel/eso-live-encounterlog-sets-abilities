"""The suite's rules for Python's garbage collector (tests/conftest.py):
it never runs by itself, so never on an engine thread (issue #18), and the
collections the suite does run leave out what was alive before the first
test (issue #330)."""

import gc

import pytest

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


def test_every_test_is_watched_for_it(request):
    assert '_collector_kept_off' in request.fixturenames


def test_what_was_alive_before_the_first_test_is_left_out_of_the_collections():
    """The app's and the tests' own modules, classes and functions and the
    collected tests, which every full collection would otherwise walk. A
    function of this file is one of them: it is not among the objects the
    collector looks at."""
    assert gc.get_freeze_count() > 0
    walked = gc.get_objects()
    assert not any(item is test_every_test_is_watched_for_it for item in walked)
