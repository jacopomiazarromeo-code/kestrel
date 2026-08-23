import pytest
from kestrel.config import StrategyCfg
from kestrel.signals import Candle, Position, compute_regime, decide, stop_breached

CFG = StrategyCfg(
    regime_timeframe="4h", regime_fast=5, regime_slow=10,
    entry_timeframe="1h", entry_fast=3, entry_slow=6,
    rsi_period=5, rsi_max_entry=75.0,
    atr_period=5, atr_stop_mult=1.5, min_atr_pct=0.25,
)

def candles(closes, spread=0.02):
    """Build candles whose range is `spread` of price, so ATR is comfortably alive."""
    out = []
    for i, c in enumerate(closes):
        out.append(Candle(ts=i * 3_600_000, open=c, high=c * (1 + spread),
                          low=c * (1 - spread), close=c, volume=1.0))
    return out

RISING = candles([100 + i * 2 for i in range(60)])
FALLING = candles([220 - i * 2 for i in range(60)])
FLATLINE = candles([100.0] * 60, spread=0.0005)

def test_regime_is_bull_when_rising():
    assert compute_regime(RISING, CFG) == "BULL"

def test_regime_is_bear_when_falling():
    assert compute_regime(FALLING, CFG) == "BEAR"

def test_regime_is_neutral_when_flat():
    assert compute_regime(FLATLINE, CFG) == "NEUTRAL"

def test_no_buy_outside_bull_regime():
    d = decide(RISING, FALLING, Position.flat(), CFG)
    assert d.action == "STAY_OUT"
    assert d.position.state == "FLAT"
    assert "regime is BEAR" in " ".join(d.reasons)

def test_buy_when_bull_and_crossing_up():
    # 1h dips then rallies, so ema_fast crosses ema_slow from below on the last candle.
    # With entry_fast=3/entry_slow=6, the cross happens 2 candles into the rally, so
    # the rally leg must be exactly 3 candles long for the cross to land on the last
    # closed candle (a 30-candle rally, as originally drafted, crosses at candle 2 of
    # 30 and then runs RSI(5) up to ~100, well past rsi_max_entry, so it never buys).
    closes = [100 - i for i in range(30)] + [70 + i * 3 for i in range(3)]
    d = decide(candles(closes), RISING, Position.flat(), CFG)
    assert d.action == "BUY"
    assert d.position.state == "LONG"
    assert d.position.entry_price == pytest.approx(closes[-1])
    assert d.position.stop_price < closes[-1]

def test_buy_sets_stop_at_atr_multiple_below_entry():
    closes = [100 - i for i in range(30)] + [70 + i * 3 for i in range(3)]
    d = decide(candles(closes), RISING, Position.flat(), CFG)
    expected = d.price - CFG.atr_stop_mult * d.atr_value
    assert d.position.stop_price == pytest.approx(expected)

def test_no_buy_inside_dead_chop():
    closes = [100 - i * 0.001 for i in range(30)] + [99.97 + i * 0.002 for i in range(30)]
    d = decide(candles(closes, spread=0.0004), RISING, Position.flat(), CFG)
    assert d.action == "STAY_OUT"
    assert any("chop" in r for r in d.reasons)

def test_no_buy_when_rsi_is_above_the_ceiling():
    # A gentle decline (step 0.5 over 30 candles) followed by a sharp 2-candle rally
    # (step 3) still puts the fresh EMA cross on the last closed candle, same idea as
    # test_buy_when_bull_and_crossing_up, but the sharper rally this time pushes
    # RSI(5) to just above the 75 ceiling instead of comfortably under it. That isolates
    # the RSI guard: crossed_up is true and ATR is well clear of the chop floor, so RSI
    # is the only thing standing between this candle and a BUY.
    closes = [100 - i * 0.5 for i in range(30)]
    closes += [closes[-1] + 3 * (i + 1) for i in range(2)]
    d = decide(candles(closes), RISING, Position.flat(), CFG)
    assert d.action == "STAY_OUT"
    assert d.rsi_value > CFG.rsi_max_entry
    assert any("RSI" in r for r in d.reasons)

def test_no_buy_without_a_cross_up_on_the_last_candle():
    # A decline (step 1 over 20 candles) followed by a long, gentle 6-candle rally
    # (step 0.5). The rally is long enough that ema_fast(3) crossed above ema_slow(6)
    # several candles ago and has stayed there, so there is no fresh cross on the last
    # closed candle even though the trend is still up. RSI(5) stays around 58, well
    # under the ceiling, and ATR is well clear of the chop floor, so the missing cross
    # is the only thing standing between this candle and a BUY. This is the "already in
    # an uptrend, missed the entry" case.
    closes = [100 - i for i in range(20)]
    closes += [closes[-1] + 0.5 * (i + 1) for i in range(6)]
    d = decide(candles(closes), RISING, Position.flat(), CFG)
    assert d.action == "STAY_OUT"
    assert any("cross" in r for r in d.reasons)

def test_hold_ratchets_the_stop_upward_only():
    held = Position(state="LONG", entry_price=100.0, stop_price=95.0)
    d = decide(RISING, RISING, held, CFG)
    assert d.action == "HOLD"
    assert d.position.stop_price >= 95.0

def test_stop_never_lowers_when_price_falls_back():
    # The prior stop (210.0) sits above what a fresh ATR ratchet would compute from
    # here (~205.4 on RISING) but below the current close (218), so this exercises
    # the ratchet's max(prior, fresh) without also tripping the stop-breach SELL path
    # (that path is covered separately by test_sell_when_close_is_below_stop, where
    # the stop legitimately sits above price).
    high_stop = Position(state="LONG", entry_price=100.0, stop_price=210.0)
    d = decide(RISING, RISING, high_stop, CFG)
    assert d.action == "HOLD"
    assert d.position.stop_price == pytest.approx(210.0)

def test_sell_when_ema_crosses_down():
    # Rally then a short pullback, so ema_fast crosses below ema_slow on the last
    # candle while the 4h regime is still BULL and price is still well above the
    # stop. This is the only path that reaches decide()'s `crossed_down` branch;
    # the other SELL tests exercise the regime-turned-BEAR and stop-breach branches.
    closes = [100 + i for i in range(30)] + [129 - i * 3 for i in range(3)]
    held = Position(state="LONG", entry_price=100.0, stop_price=90.0)
    d = decide(candles(closes), RISING, held, CFG)
    assert d.action == "SELL"
    assert d.regime == "BULL"
    assert d.position.state == "FLAT"
    assert any("crossed below" in r for r in d.reasons)

def test_sell_when_regime_turns_bear():
    held = Position(state="LONG", entry_price=100.0, stop_price=1.0)
    d = decide(FALLING, FALLING, held, CFG)
    assert d.action == "SELL"
    assert d.position.state == "FLAT"
    assert d.position.entry_price is None

def test_sell_when_close_is_below_stop():
    held = Position(state="LONG", entry_price=100.0, stop_price=10_000.0)
    d = decide(RISING, RISING, held, CFG)
    assert d.action == "SELL"
    assert any("stop" in r for r in d.reasons)

def test_confidence_is_bounded_and_higher_in_a_strong_uptrend():
    strong = decide(RISING, RISING, Position.flat(), CFG)
    weak = decide(FALLING, FALLING, Position.flat(), CFG)
    assert 0 <= weak.confidence <= 100
    assert 0 <= strong.confidence <= 100
    assert strong.confidence > weak.confidence

def test_stop_breached_only_when_long():
    assert stop_breached(90.0, Position(state="LONG", entry_price=100.0, stop_price=95.0))
    assert not stop_breached(99.0, Position(state="LONG", entry_price=100.0, stop_price=95.0))
    assert not stop_breached(1.0, Position.flat())

def test_short_is_never_produced():
    for prior in (Position.flat(), Position(state="LONG", entry_price=1.0, stop_price=0.5)):
        for one_h, four_h in ((RISING, RISING), (FALLING, FALLING), (FLATLINE, FLATLINE)):
            d = decide(one_h, four_h, prior, CFG)
            assert d.position.state in ("FLAT", "LONG")
            assert d.action in ("BUY", "HOLD", "SELL", "STAY_OUT")

def test_a_genuine_rsi_of_zero_is_not_rewritten_to_neutral():
    """A strictly falling market pins RSI at 0.0. Coalescing that to 50.0 lands
    it inside _confidence's 45 to 70 band, which adds 15 points to the score at
    the exact moment the market is at its worst."""
    falling = candles([200 - i for i in range(80)])
    decision = decide(falling, falling, Position.flat(), CFG)
    assert decision.rsi_value == 0.0
    assert decision.confidence < 45
