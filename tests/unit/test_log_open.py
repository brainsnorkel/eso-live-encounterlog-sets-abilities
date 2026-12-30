"""Opening a log for review: plain, a zipped split, an archive (issue #86)."""

import zipfile
from pathlib import Path

import pytest

from log_open import (
    DamagedZip,
    NoLogInZip,
    is_zip,
    log_members,
    log_size,
    open_log_bytes,
    open_log_text,
)

FIXTURE_LOG = Path(__file__).parent.parent / "fixtures" / "golden_fight.log"


def _zip(path: Path, members: dict) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, text in members.items():
            zf.writestr(name, text)
    return path


def test_plain_log_reads_as_before():
    with open_log_text(FIXTURE_LOG) as (f, total, shown):
        text = f.read()
    assert total == FIXTURE_LOG.stat().st_size
    assert shown == str(FIXTURE_LOG)
    assert text == FIXTURE_LOG.read_text(encoding="utf-8", errors="ignore")


def test_zipped_split_streams_its_log_with_the_logs_size(tmp_path):
    raw = FIXTURE_LOG.read_bytes()
    path = _zip(tmp_path / "260902204127-Dreadsail-Reef-vet.log.zip",
                {"260902204127-Dreadsail-Reef-vet.log": raw})
    with open_log_text(path) as (f, total, shown):
        lines = list(f)
    assert total == len(raw)  # the member's size, not the zip's
    assert shown == str(path)
    assert "".join(lines) == raw.decode("utf-8", errors="ignore").replace("\r\n", "\n")


def test_archive_with_one_log_opens_by_content_not_name(tmp_path):
    path = _zip(tmp_path / "Encounter-260101120000.dat", {"Encounter.log": "a\nb\n"})
    assert is_zip(path)
    with open_log_text(path) as (f, total, _):
        assert f.read() == "a\nb\n" and total == 4


def test_several_logs_need_a_choice(tmp_path):
    path = _zip(tmp_path / "two.zip", {"a.log": "A\n", "notes.txt": "x", "b.log": "B\n"})
    assert log_members(path) == ["a.log", "b.log"]
    with pytest.raises(NoLogInZip), open_log_text(path):
        pass
    with open_log_text(path, "b.log") as (f, _, shown):
        assert f.read() == "B\n" and shown.endswith("› b.log")


def test_a_zip_without_a_log_says_so(tmp_path):
    path = _zip(tmp_path / "pictures.zip", {"a.png": b"png"})
    with pytest.raises(NoLogInZip, match="no encounter log"), open_log_text(path):
        pass


def _overwritten(path: Path, at: int, data: bytes) -> Path:
    """The zip at *path* with *data* over its list of files, *at* bytes in."""
    raw = bytearray(path.read_bytes())
    at += raw.rfind(b"PK\x01\x02")
    raw[at:at + len(data)] = data
    path.write_bytes(raw)
    return path


@pytest.mark.parametrize(("at", "data", "why"), [
    # zipfile.BadZipFile; Python 3.14 no longer knows it as a zip
    (0, b"XXXX", "damaged (.Bad magic number|or not complete)"),
    (6, b"\xcb", "damaged .*version 20.3"),       # NotImplementedError
    (46, b"\xff\xff", "damaged .*can't decode"),  # UnicodeDecodeError, the name being marked as UTF-8
])
def test_a_damaged_list_of_files_is_one_error(tmp_path, at, data, why):
    """zipfile has three for it, and only the last was caught where a log is
    opened for review (issue #578)."""
    path = _overwritten(_zip(tmp_path / "Türe.log.zip", {"Türe.log": "a\n"}), at, data)
    for read in (log_members, log_size):
        with pytest.raises(DamagedZip, match=f"the zip is {why}") as caught:
            read(path)
        assert isinstance(caught.value, ValueError) and isinstance(caught.value, zipfile.BadZipFile)


@pytest.mark.parametrize("read", [open_log_text, open_log_bytes])
def test_a_damaged_list_is_the_same_error_to_a_reader(tmp_path, read):
    """fight_reread goes on to the next place that holds the fight on a
    BadZipFile. It ended at the NotImplementedError."""
    path = _overwritten(_zip(tmp_path / "Encounter.log.zip", {"Encounter.log": "a\n"}), 6, b"\xcb")
    with pytest.raises(DamagedZip), read(path):
        pass


def test_a_zip_cut_short_is_no_plain_log(tmp_path):
    """Its list of files is at its end, so without that it is not known as a
    zip: it was read as a log of a few odd lines."""
    path = _zip(tmp_path / "Encounter.log.zip", {"Encounter.log": FIXTURE_LOG.read_bytes()})
    raw = path.read_bytes()
    for left in (len(raw) - 10, len(raw) // 2, 4):
        path.write_bytes(raw[:left])
        assert not is_zip(path)
        with pytest.raises(DamagedZip, match="the list of its files was not found"):
            log_size(path)


def test_the_size_of_a_plain_log_is_its_files(tmp_path):
    assert log_size(FIXTURE_LOG) == FIXTURE_LOG.stat().st_size
    empty = tmp_path / "Encounter.log"
    empty.write_bytes(b"")
    assert log_size(empty) == 0
    with pytest.raises(FileNotFoundError):
        log_size(tmp_path / "gone.log")
