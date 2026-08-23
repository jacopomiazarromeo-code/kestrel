"""The decision engine. Pure: no network, no clock, no disk.

Two layers. The 4h regime filter decides whether buying is allowed at all; the
1h entry engine decides the moment. Long or flat only.
"""
from __future__ import annotations
from dataclasses import dataclass, replace

from kestrel.config import StrategyCfg
from kestrel.indicators import atr, ema, rsi

BULL, BEAR, NEUTRAL = "BULL", "BEAR", "NEUTRAL"
BUY, HOLD, SELL, STAY_OUT = "BUY", "HOLD", "SELL", "STAY_OUT"
FLAT, LONG = "FLAT", "LONG"


@dataclass(frozen=True)
class Candle:
    ts: int          # milliseconds since epoch, candle OPEN time
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class Position:
    state: str
    entry_price: float | None
    stop_price: float | None

    @classmethod
    def flat(cls) -> "Position":
        return cls(state=FLAT, entry_price=None, stop_price=None)


@dataclass(frozen=True)
class Decision:
    action: str
    position: Position
    regime: str
    confidence: int
    price: float
    rsi_value: float
    atr_value: float
    reasons: list[str]


def _last(series: list[float | None]) -> float | None:
    for value in reversed(series):
        if value is not None:
            return value
    return None


def compute_regime(candles_4h: list[Candle], cfg: StrategyCfg) -> str:
    closes = [c.close for c in candles_4h]
    if len(closes) < cfg.regime_slow:
        return NEUTRAL
    fast = _last(ema(closes, cfg.regime_fast))
    slow = _last(ema(closes, cfg.regime_slow))
    close = closes[-1]
    if fast is None or slow is None:
        return NEUTRAL
    if fast > slow and close > slow:
        return BULL
    if fast < slow and close < slow:
        return BEAR
    return NEUTRAL


def stop_breached(live_price: float, position: Position) -> bool:
    """True when a live price has fallen through an open position's stop.

    Checked on every tick rather than only on candle close: a risk control that
    lags by up to an hour is not a risk control.
    """
    if position.state != LONG or position.stop_price is None:
        return False
    return live_price <= position.stop_price


def _confidence(regime: str, fast_1h, slow_1h, close_1h, slow_4h, rsi_value, atr_pct,
                rising: bool) -> int:
    score = 0
    score += {BULL: 30, NEUTRAL: 10, BEAR: 0}[regime]
    if fast_1h is not None and slow_1h is not None and fast_1h > slow_1h:
        score += 20
    if slow_4h is not None and close_1h > slow_4h:
        score += 15
    if 45.0 <= rsi_value <= 70.0:
        score += 15
    if 0.25 <= atr_pct <= 2.0:
        score += 10
    if rising:
        score += 10
    return max(0, min(100, score))


def decide(
    candles_1h: list[Candle],
    candles_4h: list[Candle],
    prior: Position,
    cfg: StrategyCfg,
) -> Decision:
    closes = [c.close for c in candles_1h]
    highs = [c.high for c in candles_1h]
    lows = [c.low for c in candles_1h]
    close = closes[-1]

    fast_series = ema(closes, cfg.entry_fast)
    slow_series = ema(closes, cfg.entry_slow)
    # `or 50.0` would rewrite a genuine RSI of 0.0, the most oversold reading
    # there is, into the middle of _confidence's 45 to 70 band and hand the
    # decision 15 points exactly when the market is at its worst. Only a missing
    # value gets the neutral default.
    last_rsi = _last(rsi(closes, cfg.rsi_period))
    rsi_value = 50.0 if last_rsi is None else last_rsi
    last_atr = _last(atr(highs, lows, closes, cfg.atr_period))
    atr_value = 0.0 if last_atr is None else last_atr
    atr_pct = (atr_value / close * 100.0) if close else 0.0

    fast_now, slow_now = fast_series[-1], slow_series[-1]
    fast_prev, slow_prev = fast_series[-2], slow_series[-2]
    crossed_up = (
        None not in (fast_now, slow_now, fast_prev, slow_prev)
        and fast_prev <= slow_prev
        and fast_now > slow_now
    )
    crossed_down = (
        None not in (fast_now, slow_now, fast_prev, slow_prev)
        and fast_prev >= slow_prev
        and fast_now < slow_now
    )

    regime = compute_regime(candles_4h, cfg)
    slow_4h = _last(ema([c.close for c in candles_4h], cfg.regime_slow)) if len(
        candles_4h) >= cfg.regime_slow else None
    rising = len(closes) > 1 and closes[-1] > closes[-2]
    confidence = _confidence(regime, fast_now, slow_now, close, slow_4h,
                             rsi_value, atr_pct, rising)

    reasons: list[str] = []

    if prior.state == LONG:
        if crossed_down:
            reasons.append("EMA fast crossed below EMA slow")
            action, position = SELL, Position.flat()
        elif regime == BEAR:
            reasons.append("regime turned BEAR")
            action, position = SELL, Position.flat()
        elif prior.stop_price is not None and close <= prior.stop_price:
            reasons.append(f"close {close:.2f} is at or below the stop {prior.stop_price:.2f}")
            action, position = SELL, Position.flat()
        else:
            ratchet = close - cfg.atr_stop_mult * atr_value
            new_stop = max(prior.stop_price or ratchet, ratchet)
            reasons.append(f"holding, stop trails at {new_stop:.2f}")
            action, position = HOLD, replace(prior, stop_price=new_stop)
        return Decision(action, position, regime, confidence, close,
                        rsi_value, atr_value, reasons)

    # prior.state == FLAT
    if regime != BULL:
        reasons.append(f"regime is {regime}, no long allowed")
    if not crossed_up:
        reasons.append("no EMA cross up on the last closed candle")
    if rsi_value > cfg.rsi_max_entry:
        reasons.append(f"RSI {rsi_value:.0f} is above the {cfg.rsi_max_entry:.0f} ceiling")
    if atr_pct < cfg.min_atr_pct:
        reasons.append(f"chop: ATR is {atr_pct:.2f}% of price")

    if not reasons:
        stop = close - cfg.atr_stop_mult * atr_value
        reasons.append(f"EMA cross up in a BULL regime, RSI {rsi_value:.0f}")
        return Decision(BUY, Position(LONG, close, stop), regime, confidence,
                        close, rsi_value, atr_value, reasons)

    return Decision(STAY_OUT, Position.flat(), regime, confidence, close,
                    rsi_value, atr_value, reasons)
