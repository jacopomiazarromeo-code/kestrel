import pytest
from kestrel.ledger import append_entry, read_entries, summarise

def entry(ts, symbol, action, price):
    return {"ts": ts, "symbol": symbol, "action": action, "price": price,
            "confidence": 70, "regime": "BULL"}

def test_append_and_read_round_trip(tmp_path):
    p = tmp_path / "ledger.jsonl"
    append_entry(p, entry(1, "BTC/USD", "BUY", 100.0))
    append_entry(p, entry(2, "BTC/USD", "SELL", 110.0))
    rows = read_entries(p)
    assert len(rows) == 2
    assert rows[0]["action"] == "BUY"

def test_read_missing_file_is_empty(tmp_path):
    assert read_entries(tmp_path / "nope.jsonl") == []

def test_read_skips_a_corrupt_line_without_losing_the_rest(tmp_path):
    p = tmp_path / "ledger.jsonl"
    append_entry(p, entry(1, "BTC/USD", "BUY", 100.0))
    with open(p, "a") as h:
        h.write("{ this line is broken\n")
    append_entry(p, entry(3, "BTC/USD", "SELL", 120.0))
    rows = read_entries(p)
    assert len(rows) == 2

def test_summary_of_nothing_is_zero(tmp_path):
    s = summarise([])
    assert s.trades == 0 and s.total_pct == 0.0 and s.wins == 0 and s.losses == 0

def test_summary_scores_a_winning_round_trip():
    rows = [entry(1, "BTC/USD", "BUY", 100.0), entry(2, "BTC/USD", "SELL", 110.0)]
    s = summarise(rows)
    assert s.trades == 1
    assert s.wins == 1 and s.losses == 0
    assert s.total_pct == pytest.approx(10.0)

def test_summary_scores_a_losing_round_trip():
    rows = [entry(1, "ETH/USD", "BUY", 200.0), entry(2, "ETH/USD", "SELL", 190.0)]
    s = summarise(rows)
    assert s.losses == 1
    assert s.total_pct == pytest.approx(-5.0)

def test_open_position_is_not_counted_as_a_trade():
    rows = [entry(1, "BTC/USD", "BUY", 100.0)]
    s = summarise(rows)
    assert s.trades == 0
    assert s.open_symbols == ["BTC/USD"]

def test_symbols_are_tracked_independently():
    rows = [
        entry(1, "BTC/USD", "BUY", 100.0),
        entry(2, "ETH/USD", "BUY", 200.0),
        entry(3, "BTC/USD", "SELL", 120.0),   # +20%
        entry(4, "ETH/USD", "SELL", 180.0),   # -10%
    ]
    s = summarise(rows)
    assert s.trades == 2
    assert s.wins == 1 and s.losses == 1
    assert s.total_pct == pytest.approx(10.0)

def test_hold_and_stay_out_entries_are_ignored_by_the_summary():
    rows = [
        entry(1, "BTC/USD", "STAY_OUT", 90.0),
        entry(2, "BTC/USD", "BUY", 100.0),
        entry(3, "BTC/USD", "HOLD", 105.0),
        entry(4, "BTC/USD", "SELL", 110.0),
    ]
    s = summarise(rows)
    assert s.trades == 1
    assert s.total_pct == pytest.approx(10.0)
