import pytest
from datetime import datetime
from zoneinfo import ZoneInfo
from kestrel.config import ScheduleCfg
from kestrel.scheduler import slot_key, due_slot, is_silent, local_now

NY = ZoneInfo("America/New_York")
CFG = ScheduleCfg(timezone="America/New_York", report_hours=[8, 14, 20, 2],
                  silent_hours=[2], tick_minutes=15)

def at(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=NY)

def test_naive_datetime_is_rejected():
    with pytest.raises(ValueError):
        due_slot(datetime(2026, 8, 22, 14, 0), CFG, None)

def test_slot_is_due_exactly_on_the_hour():
    assert due_slot(at(2026, 8, 22, 14, 0), CFG, None) == ("2026-08-22T14", False)

def test_slot_is_due_a_few_minutes_past():
    assert due_slot(at(2026, 8, 22, 14, 12), CFG, None) == ("2026-08-22T14", False)

def test_nothing_due_between_slots():
    assert due_slot(at(2026, 8, 22, 11, 30), CFG, "2026-08-22T08") is None

def test_slot_is_not_resent_once_recorded():
    assert due_slot(at(2026, 8, 22, 14, 5), CFG, "2026-08-22T14") is None

def test_late_slot_is_flagged_late():
    slot, late = due_slot(at(2026, 8, 22, 15, 22), CFG, "2026-08-22T08")
    assert slot == "2026-08-22T14"
    assert late is True

def test_only_the_most_recent_missed_slot_is_returned():
    # asleep from Friday evening to Monday morning
    slot, late = due_slot(at(2026, 8, 24, 9, 5), CFG, "2026-08-21T20")
    assert slot == "2026-08-24T08"
    assert late is True

def test_the_two_am_slot_belongs_to_its_own_day():
    assert due_slot(at(2026, 8, 22, 2, 3), CFG, "2026-08-21T20") == ("2026-08-22T02", False)

def test_silent_hours():
    assert is_silent("2026-08-22T02", CFG) is True
    assert is_silent("2026-08-22T14", CFG) is False

def test_spring_forward_does_not_skip_or_duplicate_a_slot():
    # US DST 2026 starts 8 March; 02:00 local does not exist that morning
    slot, _ = due_slot(at(2026, 3, 8, 8, 1), CFG, "2026-03-07T20")
    assert slot == "2026-03-08T08"

def test_fall_back_does_not_resend():
    # US DST 2026 ends 1 November; 01:00 local happens twice
    assert due_slot(at(2026, 11, 1, 8, 30), CFG, "2026-11-01T08") is None

def test_local_now_is_aware_and_in_the_configured_zone():
    now = local_now(CFG)
    assert now.tzinfo is not None
    assert now.tzinfo.key == "America/New_York"
