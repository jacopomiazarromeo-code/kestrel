import logging
import os

import pytest

from kestrel.signals import Position
from kestrel.state import BotState, load_state, save_state

def test_missing_file_gives_empty_state(tmp_path):
    s = load_state(tmp_path / "nope.json")
    assert s.positions == {}
    assert s.last_report_slot is None

def test_round_trip(tmp_path):
    p = tmp_path / "state.json"
    s = BotState(
        positions={"BTC/USD": Position("LONG", 100.0, 95.0)},
        last_action={"BTC/USD": "BUY"},
        last_action_ts={"BTC/USD": 1234},
        last_report_slot="2026-08-22T14",
        last_fetch_ok_ts=999,
        last_blind_alert_ts=888,
    )
    save_state(p, s)
    back = load_state(p)
    assert back.positions["BTC/USD"] == Position("LONG", 100.0, 95.0)
    assert back.last_action == {"BTC/USD": "BUY"}
    assert back.last_action_ts == {"BTC/USD": 1234}
    assert back.last_report_slot == "2026-08-22T14"
    assert back.last_fetch_ok_ts == 999
    assert back.last_blind_alert_ts == 888

def test_corrupt_file_recovers_to_empty_rather_than_crashing(tmp_path):
    p = tmp_path / "state.json"
    p.write_text("{not json at all")
    s = load_state(p)
    assert s.positions == {}

def test_save_leaves_no_temp_file_behind(tmp_path):
    p = tmp_path / "state.json"
    save_state(p, BotState.empty())
    assert [f.name for f in tmp_path.iterdir()] == ["state.json"]

def test_repeated_saves_read_back_the_latest_value(tmp_path):
    """Named for what it proves. A plain open(path, "w").write() passes this
    identically, so it says nothing about atomicity: see the two tests below."""
    p = tmp_path / "state.json"
    for i in range(20):
        save_state(p, BotState(positions={}, last_action={}, last_action_ts={},
                               last_report_slot=f"slot{i}", last_fetch_ok_ts=i,
                               last_blind_alert_ts=None))
        assert load_state(p).last_report_slot == f"slot{i}"

def test_a_write_that_dies_before_the_rename_leaves_the_old_state_intact(
        tmp_path, monkeypatch):
    """The whole point of the temp file: a write that fails partway must not
    truncate the state file. Bot state is what tells the next tick whether it
    is holding a position."""
    p = tmp_path / "state.json"
    save_state(p, BotState({}, {}, {}, "first", 1, None))

    def boom(src, dst):
        raise OSError("no space left on device")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        save_state(p, BotState({}, {}, {}, "second", 2, None))

    assert load_state(p).last_report_slot == "first"
    assert load_state(p).last_fetch_ok_ts == 1

def test_the_temp_file_is_flushed_to_disk_before_the_rename(tmp_path, monkeypatch):
    """os.replace is only atomic with respect to bytes that actually reached
    the disk, so without the fsync a crash can leave the renamed file empty:
    exactly the corruption the temp file exists to prevent. A lost fsync cannot
    be observed from inside a test, so this asserts the call happens."""
    real_fsync = os.fsync
    synced = []

    def spy(fd):
        synced.append(fd)
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", spy)
    save_state(tmp_path / "state.json", BotState.empty())
    assert synced, "the temp file was renamed into place without being fsynced"

def test_byte_corrupt_file_recovers_rather_than_raising(tmp_path):
    p = tmp_path / "state.json"
    p.write_bytes(b'{"positions": {"BTC/USD": {"state": "\xff\xfe\x00LONG"}}}')
    s = load_state(p)
    assert s.positions == {}
    assert s == BotState.empty()

def test_corruption_is_logged(tmp_path, caplog):
    p = tmp_path / "state.json"
    p.write_text("{not json at all")
    with caplog.at_level(logging.ERROR):
        s = load_state(p)
    assert s.positions == {}
    assert len(caplog.records) == 1
    assert "unreadable" in caplog.text
    assert "Starting FLAT on every symbol" in caplog.text
