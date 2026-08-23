import pytest
from kestrel.config import StrategyCfg
from kestrel.backtest import MIN_HISTORY, replay, _closed_4h_candles, _compound
from kestrel.signals import Candle

CFG = StrategyCfg("4h", 5, 10, "1h", 3, 6, 5, 75.0, 5, 1.5, 0.25)

def candles(closes, spread=0.02):
    return [Candle(ts=i * 3_600_000, open=c, high=c * (1 + spread),
                   low=c * (1 - spread), close=c, volume=1.0)
            for i, c in enumerate(closes)]

def test_replay_on_a_rally_after_warmup_takes_at_least_one_trade():
    # A real entry needs a reversal that happens *after* warm-up (decline,
    # then rally triggers the cross with headroom under the RSI ceiling), and
    # a trade only counts once closed, so the rally needs a pullback
    # afterward to close it out. See
    # test_replay_on_a_monotonic_uptrend_takes_zero_trades for why a plain
    # ramp can't produce this on its own.
    decline = [150 - i for i in range(65)]
    rally = [decline[-1] + i for i in range(1, 200)]
    pullback = [rally[-1] - i for i in range(1, 37)]
    one_h = candles(decline + rally + pullback)
    four_h = candles([100 + i for i in range(len(one_h))])
    r = replay(one_h, four_h, CFG)
    assert r.trades >= 1
    assert r.buy_and_hold_pct > 0

def test_replay_on_a_monotonic_uptrend_takes_zero_trades():
    # A perfectly monotonic ramp cannot exercise entries: the EMA cross-up
    # happens once, in the first handful of candles, long before MIN_HISTORY
    # lets decide() see it, and RSI pins near 100 with no pullback to relieve
    # it, which the entry ceiling then blocks forever.
    up = candles([100 + i for i in range(300)])
    r = replay(up, up, CFG)
    assert r.trades == 0
    assert r.buy_and_hold_pct > 0

def test_replay_on_a_downtrend_never_opens_a_position():
    down = candles([400 - i for i in range(300)])
    r = replay(down, down, CFG)
    assert r.trades == 0
    assert r.total_pct == 0.0
    assert r.buy_and_hold_pct < 0

def test_replay_reports_buy_and_hold_for_comparison():
    closes = [100 + i for i in range(300)]
    up = candles(closes)
    r = replay(up, up, CFG)
    # Buy-and-hold must be measured over the same window the strategy could
    # ever trade in (MIN_HISTORY onward), not the whole fetched history, or
    # the two figures describe two different periods and the comparison lies.
    expected = (closes[-1] - closes[MIN_HISTORY]) / closes[MIN_HISTORY] * 100
    assert r.buy_and_hold_pct == pytest.approx(expected, rel=0.01)

def test_closed_4h_candles_excludes_a_still_forming_candle():
    # interval derived from the data: 3_600_000 ms apart
    four_h = candles([100, 101, 102])
    # candle[0] opens at 0 and closes at 0 + interval == 3_600_000.
    # candle[1] opens at 3_600_000 (at or before this cutoff) but only closes
    # at 3_600_000 + 3_600_000 == 7_200_000 (after this cutoff).
    cutoff = four_h[1].ts
    window = _closed_4h_candles(four_h, cutoff)
    assert four_h[0] in window
    assert four_h[1] not in window

def test_closed_4h_candles_with_fewer_than_two_candles_is_empty():
    # No pair to derive an interval from, so nothing can be proven closed.
    assert _closed_4h_candles(candles([100]), cutoff=10_000_000) == []
    assert _closed_4h_candles([], cutoff=10_000_000) == []

def test_wins_and_losses_sum_to_trades():
    saw = [100 + 30 * ((i // 40) % 2) + (i % 40) for i in range(400)]
    r = replay(candles(saw), candles(saw), CFG)
    # Anchor the identity to a fixture that actually traded: 0 + 0 == 0 would
    # make this pass trivially for a replay that never opens a position.
    assert r.trades > 0
    assert r.wins + r.losses == r.trades

def test_drawdown_is_negative_when_a_trade_loses():
    # A monotonic ramp never trades, so it can only ever report a drawdown of
    # 0.0 regardless of what max_drawdown_pct actually computes - that passes
    # for an implementation that hardcodes 0.0 and ignores its input. Use a
    # fixture that genuinely opens and closes losing positions instead, so
    # the negative result can only come from real drawdown bookkeeping.
    saw = [100 + 30 * ((i // 40) % 2) + (i % 40) for i in range(400)]
    r = replay(candles(saw), candles(saw), CFG)
    assert r.trades > 0
    assert r.max_drawdown_pct < 0

def test_too_little_history_raises():
    with pytest.raises(ValueError):
        replay(candles([100, 101, 102]), candles([100, 101, 102]), CFG)

def test_compounding_is_not_the_arithmetic_sum_of_the_trade_returns():
    """buy_and_hold_pct is a single point-to-point move, which is compounded by
    definition. Summing per-trade percentages is a different measure that drifts
    further from it with every trade, so printing the two as a comparison would
    compare two different experiments."""
    total, drawdown = _compound([50.0, 50.0])
    assert total == pytest.approx(125.0)      # not 100.0
    assert drawdown == pytest.approx(0.0)

def test_a_round_trip_of_plus_fifty_then_minus_fifty_loses_a_quarter():
    total, drawdown = _compound([50.0, -50.0])
    assert total == pytest.approx(-25.0)      # not 0.0
    # Drawdown is measured off the equity peak, in the same compounded units.
    assert drawdown == pytest.approx(-50.0)

def test_a_position_still_open_at_the_end_is_marked_to_market(tmp_path):
    """Dropping it let a replay that bought the bottom and rode the whole rally
    report zero trades and zero return beside a buy and hold of +216%."""
    decline = [150 - i for i in range(65)]
    rally = [decline[-1] + i for i in range(1, 200)]      # never sells
    one_h = candles(decline + rally)
    four_h = candles([100 + i for i in range(len(one_h))])
    r = replay(one_h, four_h, CFG)
    assert r.open_at_end is True
    assert r.trades == 1
    assert r.total_pct > 0
    assert r.wins + r.losses == r.trades

def test_a_replay_that_ends_flat_is_not_marked_as_open(tmp_path):
    down = candles([400 - i for i in range(300)])
    assert replay(down, down, CFG).open_at_end is False

def test_the_header_reports_the_history_that_arrived_not_the_days_asked_for(
        tmp_path, monkeypatch):
    """Kraken caps a request at 720 hourly candles, so --days 90 replays about
    four weeks. Labelling four weeks as ninety days flatters the result."""
    import kestrel.market
    from kestrel.backtest import run_backtest
    from tests.test_config import GOOD, write

    write(tmp_path, GOOD)
    ten_days = candles([100 + (i % 20) for i in range(241)])   # 240 hours

    class CappedFeed:
        def __init__(self, cfg, exchange_factory=None):
            pass
        def fetch(self, symbol, timeframe, limit):
            return ten_days

    monkeypatch.setattr(kestrel.market, "MarketFeed", CappedFeed)
    out = run_backtest(tmp_path, days=90)

    assert out.startswith("Backtest over 10 days")
    assert "90 asked for" in out
    assert "compounded" in out
    assert "upper bound" in out
