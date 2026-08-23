import pytest
from kestrel.config import StrategyCfg
from kestrel.backtest import MIN_HISTORY, replay, _closed_4h_candles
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
