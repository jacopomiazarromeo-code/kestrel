import pytest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from kestrel.config import (AlertsCfg, Config, MarketCfg, ScheduleCfg, StrategyCfg)
from kestrel.market import MarketError
from kestrel.runner import Runner
from kestrel.server import DashboardData
from kestrel.signals import Candle, Position
from kestrel.state import load_state

NY = ZoneInfo("America/New_York")

def make_cfg(tmp_path):
    return Config(
        market=MarketCfg("kraken", "bitstamp", ["BTC/USD"]),
        schedule=ScheduleCfg("America/New_York", [8, 14, 20, 2], [2], 15),
        strategy=StrategyCfg("4h", 5, 10, "1h", 3, 6, 5, 75.0, 5, 1.5, 0.25),
        alerts=AlertsCfg(60, 2, 8765),
        telegram_token="t", telegram_chat_id="1", root=tmp_path,
    )

def candles(closes, spread=0.02, step=3_600_000):
    return [Candle(ts=i * step, open=c, high=c * (1 + spread),
                   low=c * (1 - spread), close=c, volume=1.0)
            for i, c in enumerate(closes)]

RISING = [100 + i * 2 for i in range(60)]
# entry_fast=3/entry_slow=6 means the EMA cross lands 2 candles into the rally
# leg, so the leg must be exactly 3 candles long for the cross to sit on the
# last closed candle (see test_signals.py::test_buy_when_bull_and_crossing_up).
# A 30-candle rally leg crosses on candle 2 and then runs RSI(5) up near 100,
# past rsi_max_entry, so it would never buy.
DIP_THEN_RALLY = [100 - i for i in range(30)] + [70 + i * 3 for i in range(3)]

class FakeFeed:
    def __init__(self, one_h, four_h, price=None, error=False):
        self.one_h, self.four_h, self.price, self.error = one_h, four_h, price, error
    def fetch(self, symbol, timeframe, limit):
        if self.error:
            raise MarketError("down")
        return self.four_h if timeframe == "4h" else self.one_h
    def last_price(self, symbol):
        if self.error:
            raise MarketError("down")
        return self.price if self.price is not None else self.one_h[-1].close

class FakeNotifier:
    def __init__(self):
        self.texts, self.photos = [], []
    def send_text(self, text, silent=False):
        self.texts.append((text, silent)); return True
    def send_photo(self, path, caption, silent=False):
        self.photos.append((Path(path).name, caption, silent)); return True
    def flush_queue(self):
        return 0

def build(tmp_path, feed, now):
    cfg = make_cfg(tmp_path)
    notifier = FakeNotifier()
    data = DashboardData(state_path=tmp_path / "state.json",
                         ledger_path=tmp_path / "ledger.jsonl")
    runner = Runner(cfg, feed, notifier, data, now_fn=lambda: now)
    return runner, notifier, cfg

def test_first_buy_sends_a_change_alert_and_writes_the_ledger(tmp_path):
    feed = FakeFeed(candles(DIP_THEN_RALLY), candles(RISING))
    runner, notifier, cfg = build(tmp_path, feed, datetime(2026, 8, 22, 11, 0, tzinfo=NY))
    runner.tick()
    assert any("BTC/USD" in t for t, _ in notifier.texts)
    assert (tmp_path / "ledger.jsonl").exists()
    assert load_state(tmp_path / "state.json").positions["BTC/USD"].state == "LONG"

def test_no_alert_when_the_action_has_not_changed(tmp_path):
    feed = FakeFeed(candles(DIP_THEN_RALLY), candles(RISING))
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 11, 0, tzinfo=NY))
    runner.tick()
    before = len(notifier.texts)
    runner.tick()
    assert len(notifier.texts) == before

def test_buy_then_hold_never_alerts_even_after_the_cooldown(tmp_path):
    """HOLD is the same position as the BUY before it. Alerting on that would
    page the user for standing still, and the cooldown must not be what hides it."""
    feed = FakeFeed(candles(DIP_THEN_RALLY), candles(RISING))
    cfg = make_cfg(tmp_path)
    notifier = FakeNotifier()
    data = DashboardData(state_path=tmp_path / "state.json",
                         ledger_path=tmp_path / "ledger.jsonl")
    clock = [datetime(2026, 8, 22, 11, 0, tzinfo=NY)]
    runner = Runner(cfg, feed, notifier, data, now_fn=lambda: clock[0])
    runner.tick()
    assert len(notifier.texts) == 1                      # the BUY
    clock[0] = datetime(2026, 8, 22, 20, 0, tzinfo=NY)   # far past the cooldown
    runner.tick()
    buy_or_sell = [t for t, _ in notifier.texts if "⚡" in t]
    assert len(buy_or_sell) == 1                          # still just the BUY

def test_live_stop_breach_sells_without_waiting_for_a_candle_close(tmp_path):
    feed = FakeFeed(candles(DIP_THEN_RALLY), candles(RISING))
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 11, 0, tzinfo=NY))
    runner.tick()
    feed.price = 1.0                      # collapse well below the stop
    runner.tick()
    assert load_state(tmp_path / "state.json").positions["BTC/USD"].state == "FLAT"
    assert any("SELL" in t or "sell" in t.lower() for t, _ in notifier.texts)

def test_report_slot_sends_a_photo(tmp_path):
    feed = FakeFeed(candles(RISING), candles(RISING))
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 14, 2, tzinfo=NY))
    runner.tick()
    assert len(notifier.photos) == 1

def test_the_two_am_report_is_silent(tmp_path):
    feed = FakeFeed(candles(RISING), candles(RISING))
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 2, 5, tzinfo=NY))
    runner.tick()
    assert notifier.photos[0][2] is True

def test_a_late_report_says_it_is_late(tmp_path):
    feed = FakeFeed(candles(RISING), candles(RISING))
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 15, 40, tzinfo=NY))
    runner.tick()
    assert "late" in notifier.photos[0][1].lower()

def test_report_is_not_repeated_in_the_same_slot(tmp_path):
    feed = FakeFeed(candles(RISING), candles(RISING))
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 14, 2, tzinfo=NY))
    runner.tick()
    runner.tick()
    assert len(notifier.photos) == 1

def test_market_failure_does_not_crash_the_tick(tmp_path):
    runner, notifier, _ = build(tmp_path, FakeFeed(None, None, error=True),
                                datetime(2026, 8, 22, 11, 0, tzinfo=NY))
    runner.tick()  # must not raise
    assert load_state(tmp_path / "state.json").positions == {}

def test_blind_for_two_hours_sends_one_health_alert(tmp_path):
    feed = FakeFeed(None, None, error=True)
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 11, 0, tzinfo=NY))
    runner.state.last_fetch_ok_ts = int(datetime(2026, 8, 22, 8, 0,
                                                 tzinfo=NY).timestamp())
    runner.tick()
    blind = [t for t, _ in notifier.texts if "blind" in t.lower()]
    assert len(blind) == 1
    runner.tick()
    blind_again = [t for t, _ in notifier.texts if "blind" in t.lower()]
    assert len(blind_again) == 1        # not repeated within the cooldown

def test_startup_message_is_sent_once_and_silently(tmp_path):
    feed = FakeFeed(candles(RISING), candles(RISING))
    runner, notifier, _ = build(tmp_path, feed, datetime(2026, 8, 22, 11, 0, tzinfo=NY))
    runner.startup()
    assert notifier.texts[0][1] is True
    assert "watching" in notifier.texts[0][0].lower()

def test_past_signals_become_chart_markers(tmp_path):
    from kestrel.runner import _markers_for
    cs = candles(RISING)
    entries = [
        {"ts": cs[10].ts + 60_000, "symbol": "BTC/USD", "action": "BUY", "price": 1.0},
        {"ts": cs[30].ts + 60_000, "symbol": "BTC/USD", "action": "SELL", "price": 2.0},
        {"ts": cs[20].ts, "symbol": "ETH/USD", "action": "BUY", "price": 3.0},
        {"ts": cs[25].ts, "symbol": "BTC/USD", "action": "HOLD", "price": 4.0},
    ]
    marks = _markers_for("BTC/USD", cs, entries)
    assert marks == [(10, "BUY"), (30, "SELL")]

def test_dashboard_data_is_updated_for_the_web_view(tmp_path):
    feed = FakeFeed(candles(RISING), candles(RISING))
    runner, _, _ = build(tmp_path, feed, datetime(2026, 8, 22, 11, 0, tzinfo=NY))
    runner.tick()
    assert runner.data.candles["BTC/USD"]
    assert runner.data.meta["symbols"]["BTC/USD"]["regime"] in ("BULL", "BEAR", "NEUTRAL")

# The 4h leg that flips the regime to BEAR on the next tick, which produces a
# candle-close SELL. A candle-close SELL does not bypass the change cooldown
# the way a live stop breach does, so it is the way to exercise suppression.
FALLING_4H = [200 - i * 2 for i in range(60)]

def test_a_cooldown_suppressed_flip_is_still_written_to_the_ledger(tmp_path):
    """The ledger records what the bot did. The cooldown only decides whether
    the user is paged about it. Gating the ledger write on the alert cooldown
    dropped whole round trips out of the only P&L the user ever sees."""
    feed = FakeFeed(candles(DIP_THEN_RALLY), candles(RISING))
    cfg = make_cfg(tmp_path)
    notifier = FakeNotifier()
    data = DashboardData(state_path=tmp_path / "state.json",
                         ledger_path=tmp_path / "ledger.jsonl")
    clock = [datetime(2026, 8, 22, 11, 0, tzinfo=NY)]
    runner = Runner(cfg, feed, notifier, data, now_fn=lambda: clock[0])
    runner.tick()                                        # BUY at 76

    feed.four_h = candles(FALLING_4H)                    # regime turns BEAR
    clock[0] = datetime(2026, 8, 22, 11, 15, tzinfo=NY)  # inside the 60 min cooldown
    runner.tick()                                        # SELL, alert suppressed

    from kestrel.ledger import read_entries, summarise
    actions = [e["action"] for e in read_entries(tmp_path / "ledger.jsonl")]
    assert actions == ["BUY", "SELL"], "the suppressed SELL never reached the ledger"
    assert summarise(read_entries(tmp_path / "ledger.jsonl")).trades == 1
    # The cooldown still did its job: only the BUY was announced.
    assert len([t for t, _ in notifier.texts if "⚡" in t]) == 1

def test_a_cooldown_suppressed_flip_leaves_the_ledger_in_step_with_the_position(tmp_path):
    """A suppressed SELL that never reached the ledger left the symbol open
    forever, so the next BUY overwrote the entry price and erased the trade."""
    feed = FakeFeed(candles(DIP_THEN_RALLY), candles(RISING))
    cfg = make_cfg(tmp_path)
    notifier = FakeNotifier()
    data = DashboardData(state_path=tmp_path / "state.json",
                         ledger_path=tmp_path / "ledger.jsonl")
    clock = [datetime(2026, 8, 22, 11, 0, tzinfo=NY)]
    runner = Runner(cfg, feed, notifier, data, now_fn=lambda: clock[0])
    runner.tick()

    feed.four_h = candles(FALLING_4H)
    clock[0] = datetime(2026, 8, 22, 11, 15, tzinfo=NY)
    runner.tick()

    from kestrel.ledger import read_entries, summarise
    summary = summarise(read_entries(tmp_path / "ledger.jsonl"))
    position = load_state(tmp_path / "state.json").positions["BTC/USD"]
    assert position.state == "FLAT"
    assert summary.open_symbols == [], "the ledger still thinks the position is open"

def test_a_tick_that_changed_nothing_does_not_start_the_cooldown(tmp_path):
    """Stamping last_action_ts on every tick started a 60 minute silence from
    an event that never happened, so on a fresh state file the first genuine
    signal was swallowed: no alert and an empty ledger."""
    feed = FakeFeed(candles(RISING), candles(RISING))     # STAY_OUT, nothing flips
    cfg = make_cfg(tmp_path)
    notifier = FakeNotifier()
    data = DashboardData(state_path=tmp_path / "state.json",
                         ledger_path=tmp_path / "ledger.jsonl")
    clock = [datetime(2026, 8, 22, 11, 0, tzinfo=NY)]
    runner = Runner(cfg, feed, notifier, data, now_fn=lambda: clock[0])
    runner.tick()
    assert not [t for t, _ in notifier.texts if "⚡" in t]

    feed.one_h = candles(DIP_THEN_RALLY)
    clock[0] = datetime(2026, 8, 22, 11, 15, tzinfo=NY)   # 15 min later
    runner.tick()

    from kestrel.ledger import read_entries
    assert [e["action"] for e in read_entries(tmp_path / "ledger.jsonl")] == ["BUY"]
    assert len([t for t, _ in notifier.texts if "⚡" in t]) == 1

def test_a_flip_after_the_cooldown_elapses_is_announced_again(tmp_path):
    """The other direction of the cooldown guard: once the window has passed a
    real position change must page the user, or the cooldown is a mute button."""
    feed = FakeFeed(candles(DIP_THEN_RALLY), candles(RISING))
    cfg = make_cfg(tmp_path)
    notifier = FakeNotifier()
    data = DashboardData(state_path=tmp_path / "state.json",
                         ledger_path=tmp_path / "ledger.jsonl")
    clock = [datetime(2026, 8, 22, 11, 0, tzinfo=NY)]
    runner = Runner(cfg, feed, notifier, data, now_fn=lambda: clock[0])
    runner.tick()                                         # BUY

    feed.four_h = candles(FALLING_4H)
    clock[0] = datetime(2026, 8, 22, 13, 0, tzinfo=NY)    # well past the cooldown
    runner.tick()                                         # SELL, announced

    alerts = [t for t, _ in notifier.texts if "⚡" in t]
    assert len(alerts) == 2
    assert "SELL" in alerts[1]

def test_a_bug_on_one_symbol_does_not_cost_the_other_symbol_its_tick(tmp_path, caplog):
    """Only MarketError was caught per symbol, so anything else took the whole
    tick down and the healthy symbol was never evaluated."""
    import logging
    from dataclasses import replace as replace_field

    class HalfBrokenFeed(FakeFeed):
        def fetch(self, symbol, timeframe, limit):
            if symbol == "BOOM/USD":
                raise ZeroDivisionError("secret-looking detail from a library")
            return super().fetch(symbol, timeframe, limit)
        def last_price(self, symbol):
            if symbol == "BOOM/USD":
                raise ZeroDivisionError("secret-looking detail from a library")
            return super().last_price(symbol)

    cfg = replace_field(make_cfg(tmp_path),
                        market=MarketCfg("kraken", "bitstamp", ["BOOM/USD", "BTC/USD"]))
    feed = HalfBrokenFeed(candles(DIP_THEN_RALLY), candles(RISING))
    data = DashboardData(state_path=tmp_path / "state.json",
                         ledger_path=tmp_path / "ledger.jsonl")
    runner = Runner(cfg, feed, FakeNotifier(), data,
                    now_fn=lambda: datetime(2026, 8, 22, 11, 0, tzinfo=NY))

    with caplog.at_level(logging.WARNING):
        runner.tick()

    positions = load_state(tmp_path / "state.json").positions
    assert positions["BTC/USD"].state == "LONG"
    assert "BOOM/USD" not in positions
    assert "ZeroDivisionError" in caplog.text
    # The type only: an exception message from a network library can carry a URL.
    assert "secret-looking detail" not in caplog.text
