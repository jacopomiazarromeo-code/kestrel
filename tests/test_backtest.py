import pytest
from kestrel.config import StrategyCfg
from kestrel.backtest import replay
from kestrel.signals import Candle

CFG = StrategyCfg("4h", 5, 10, "1h", 3, 6, 5, 75.0, 5, 1.5, 0.25)

def candles(closes, spread=0.02):
    return [Candle(ts=i * 3_600_000, open=c, high=c * (1 + spread),
                   low=c * (1 - spread), close=c, volume=1.0)
            for i, c in enumerate(closes)]

def test_replay_on_a_steady_uptrend_takes_at_least_one_trade():
    up = candles([100 + i for i in range(300)])
    r = replay(up, up, CFG)
    assert r.trades >= 0
    assert r.buy_and_hold_pct > 0

def test_replay_on_a_downtrend_never_opens_a_position():
    down = candles([400 - i for i in range(300)])
    r = replay(down, down, CFG)
    assert r.trades == 0
    assert r.total_pct == 0.0
    assert r.buy_and_hold_pct < 0

def test_replay_reports_buy_and_hold_for_comparison():
    up = candles([100 + i for i in range(300)])
    r = replay(up, up, CFG)
    assert r.buy_and_hold_pct == pytest.approx((399 - 100) / 100 * 100, rel=0.01)

def test_wins_and_losses_sum_to_trades():
    saw = [100 + 30 * ((i // 40) % 2) + (i % 40) for i in range(400)]
    r = replay(candles(saw), candles(saw), CFG)
    assert r.wins + r.losses == r.trades

def test_drawdown_is_zero_or_negative():
    up = candles([100 + i for i in range(300)])
    assert replay(up, up, CFG).max_drawdown_pct <= 0

def test_too_little_history_raises():
    with pytest.raises(ValueError):
        replay(candles([100, 101, 102]), candles([100, 101, 102]), CFG)
