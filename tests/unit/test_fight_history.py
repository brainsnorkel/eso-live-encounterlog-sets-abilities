"""Tests for FightHistory, the list of fight summaries."""

from esolog_tail import FightHistory, FightHistoryEntry


def _make_entry(zone="Test Zone"):
    e = FightHistoryEntry()
    e.zone_name = zone
    return e


def test_append():
    h = FightHistory()
    h.append(_make_entry("Zone1"))
    assert [fight.zone_name for fight in h.fights] == ["Zone1"]


def test_unbounded_growth():
    h = FightHistory()
    for i in range(200):
        h.append(_make_entry(f"Zone{i}"))
    assert len(h.fights) == 200
    assert h.fights[0].zone_name == "Zone0"
    assert h.fights[-1].zone_name == "Zone199"


def test_empty_history():
    assert FightHistory().fights == []


def test_the_opener_records_start_empty():
    """Who opened the fight replaced the first-damage dealer (issue #159);
    a resumed fight copies every slot, so both must be set from the start."""
    e = FightHistoryEntry()
    assert e.opener is None and e.monster_first is None
    assert 'first_damage_dealer' not in FightHistoryEntry.__slots__
