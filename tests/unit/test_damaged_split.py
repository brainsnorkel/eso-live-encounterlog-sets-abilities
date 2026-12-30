"""A damaged old split must not interrupt a session (#608)."""

import zipfile
from unittest.mock import patch

import pytest

from esolog_tail import LogSplitter
from session_splits import splits_for
from split_retention import zip_split
from tests.unit.test_gui import HAVE_QT, GuiTestCase
from tests.unit.test_log_comes_back import session

STAMP = "251101150312"


@pytest.fixture(params=["version", "filename"])
def damaged(tmp_path, request):
    return _damage_zip(tmp_path, request.param)


def _damage_zip(folder, damage):
    log = folder / f"{STAMP}-Grahtwood.log"
    archive = log.with_suffix(".log.zip")
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr(log.name, b"original")
    raw = bytearray(archive.read_bytes())
    directory = raw.rindex(b"PK\x01\x02")
    if damage == "version":
        raw[directory + 6] = 203  # unsupported extraction version
    else:
        raw[directory + 9] |= 8  # UTF-8 flag
        raw[directory + 46] = 0xff  # invalid first byte of the name
    archive.write_bytes(raw)
    return archive


def test_splitter_indexes_the_other_split(damaged, tmp_path):
    other = tmp_path / f"{STAMP}-Grahtwood-1.log"
    other.write_bytes(b"ok")
    splitter = LogSplitter(tmp_path / "Encounter.log", split_dir=tmp_path)
    try:
        assert splitter.existing_splits == {f"{STAMP}-Grahtwood": {2}}
    finally:
        splitter.cleanup()


def test_session_prefers_the_readable_copy(damaged, tmp_path):
    other = tmp_path / f"{STAMP}-Grahtwood-1.log"
    other.write_bytes(b"ok")
    assert splits_for([STAMP], tmp_path)[0].best.path == other


def test_tidy_preserves_both_files(damaged):
    log = damaged.with_suffix("")
    log.write_bytes(b"original")
    before = damaged.read_bytes()
    assert zip_split(log).kind == "skipped"
    assert log.read_bytes() == b"original"
    assert damaged.read_bytes() == before


@pytest.mark.skipif(not HAVE_QT, reason="PySide6 not installed")
class TestSplitterStartup(GuiTestCase):

    def _prepare(self):
        folder = self.dir / "splits"
        self.config.set("split.enabled", True)
        self.config.set("split.dir", str(folder))
        self.log.write_bytes(session())
        worker = self._worker()
        self.addCleanup(worker._teardown)
        fights, warnings = [], []
        worker.fight_completed.connect(fights.append)
        worker.warning.connect(lambda source, text: warnings.append((source, text)))
        return folder, worker, fights, warnings

    def test_damaged_archive_still_allows_a_new_split(self):
        folder, worker, fights, warnings = self._prepare()
        folder.mkdir(exist_ok=True)
        _damage_zip(folder, "version")
        worker.start()
        self.assertEqual(len(fights), 2)
        self.assertTrue(any(p.stat().st_size for p in folder.glob("*.log")))
        self.assertFalse(any(source == "split" and text for source, text in warnings))

    def test_failed_scan_warns_and_still_lists_fights(self):
        folder, worker, fights, warnings = self._prepare()
        with patch.object(LogSplitter, "_scan_existing_splits", side_effect=RuntimeError("scan failed")):
            worker.start()
        self.assertEqual(len(fights), 2)
        self.assertIsNone(worker.monitor.log_splitter)
        self.assertFalse((folder / LogSplitter.LOCK_NAME).exists())
        self.assertTrue(any(source == "split" and "scan failed" in text
                            for source, text in warnings))
