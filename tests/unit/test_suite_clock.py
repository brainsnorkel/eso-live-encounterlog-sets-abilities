"""What a run of the whole suite says of its time (tests/conftest.py,
issue #519)."""

from types import SimpleNamespace

import pytest

from tests.conftest import REPO_ROOT, SUITE_BUDGET_S, SuiteClock

PYTESTS_OWN = {"lf": False, "ignore": None, "ignore_glob": None}
NOT_GIVEN = object()


def _clock(*args, without=(), **options):
    """A clock for a run with *options*. As in pytest, asking for an option
    no plugin declares raises unless a default is given: "dist" without
    pytest-xdist, and those named in *without*."""
    declared = {name: value for name, value in {**PYTESTS_OWN, **options}.items() if name not in without}

    def getoption(name, default=NOT_GIVEN):
        if name not in declared and default is NOT_GIVEN:
            raise ValueError(f"no option named {name!r}")
        return declared.get(name, default)

    return SuiteClock(SimpleNamespace(args=[str(arg) for arg in args], getoption=getoption))


def _run(clock, *tests):
    """Tests as (file, seconds), each with pytest's three reports."""
    for name, seconds in tests:
        for when, took in (("setup", 0), ("call", seconds), ("teardown", 0)):
            clock.pytest_runtest_logreport(SimpleNamespace(nodeid=f"{name}::test", when=when, duration=took))
    return clock


@pytest.mark.parametrize("folder", [REPO_ROOT, REPO_ROOT / "tests"])
def test_a_whole_run_within_the_budget_is_one_line(folder):
    said = _run(_clock(folder), ("a.py", 1), ("b.py", 2)).lines(2, SUITE_BUDGET_S)
    line, = said
    assert line == (f"the whole suite took {SUITE_BUDGET_S} s; its budget is {SUITE_BUDGET_S} s "
                    "on the maintainer's machine")


def test_a_run_over_it_names_the_files_that_took_the_most():
    said = _run(_clock(REPO_ROOT), ("a.py", 1), ("b.py", 30), ("a.py", 2)).lines(3, SUITE_BUDGET_S + 25)
    assert "OVER by 25 s" in said[0]
    assert said[1:] == ["   30.0 s  b.py", "    3.0 s  a.py"]


def test_nothing_is_said_of_a_part_of_the_suite():
    ran = ("a.py", 500)
    assert _run(_clock(REPO_ROOT), ran).lines(1, 500)
    assert not _run(_clock(REPO_ROOT / "tests" / "unit"), ran).lines(1, 500)
    assert not _run(_clock(REPO_ROOT, REPO_ROOT / "tests" / "unit"), ran).lines(1, 500)
    assert not _run(_clock(REPO_ROOT, dist="loadfile"), ran).lines(1, 500)  # over several workers
    assert not _run(_clock(REPO_ROOT), ran).lines(2, 500)                   # stopped early
    assert not _clock(REPO_ROOT).lines(0, 500)
    picked = _run(_clock(REPO_ROOT), ran)
    picked.pytest_deselected([object()])                                    # -k, -m, --deselect
    assert not picked.lines(1, 500)
    unread = _run(_clock(REPO_ROOT), ran)
    unread.pytest_collectreport(SimpleNamespace(failed=False))
    assert unread.lines(1, 500)
    unread.pytest_collectreport(SimpleNamespace(failed=True))               # --continue-on-collection-errors
    assert not unread.lines(1, 500)


@pytest.mark.parametrize("option, value", [("lf", True), ("ignore", ["a.py"]), ("ignore_glob", ["a*"])])
def test_nor_when_pytest_passes_over_files_and_tells_no_hook(option, value):
    assert not _run(_clock(REPO_ROOT, **{option: value}), ("a.py", 500)).lines(1, 500)


def test_each_option_asked_for_is_pytests_own_name(request):
    """The clock takes a name pytest does not know as an option not given,
    so a wrong one would have it speak of a part of the suite."""
    for option in SuiteClock.LEAVE_FILES_OUT:
        if option == "lf" and not request.config.pluginmanager.hasplugin("cacheprovider"):
            continue                      # its plugin is off, and the option with it
        request.config.getoption(option)  # raises for a name pytest does not know


def test_a_whole_run_without_pytests_cache_has_its_time_said():
    """-p no:cacheprovider takes --lf away with the plugin, and asking for
    it stopped pytest before the first test."""
    assert _run(_clock(REPO_ROOT, without=("lf",)), ("a.py", 1)).lines(1, 1)


def test_the_run_has_a_clock(request):
    assert isinstance(request.config.pluginmanager.get_plugin("suite_clock"), SuiteClock)
