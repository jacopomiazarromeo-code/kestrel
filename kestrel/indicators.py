"""Indicator math. Pure functions over lists of floats.

Every function returns a list the same length as its input, with None during
warm-up, so an index into the result always lines up with the same candle.
"""
from __future__ import annotations


def ema(values: list[float], period: int) -> list[float | None]:
    """Exponential moving average, seeded with the SMA of the first `period` values.

    TWIN: web/kestrel.js carries a second implementation of this function,
    because the dashboard draws its EMA lines in the browser and this project
    ships no build step and no JavaScript runtime for tests. Those lines are the
    same numbers the strategy trades on, so drift between the two copies would
    be a silent, money-adjacent defect. Any change here must be mirrored there
    and vice versa, keeping the seeding rule (the SMA of the first `period`
    values, placed at index period-1), the smoothing constant 2/(period+1), and
    the warm-up convention of one None per unfilled leading slot so index i
    always means candle i. The one deliberate difference: too little data raises
    here, where the JS returns an all-null series, because a lane with a short
    history must still draw.
    """
    if period < 1:
        raise ValueError("period must be at least 1")
    if len(values) < period:
        raise ValueError(f"need at least {period} values, got {len(values)}")
    k = 2 / (period + 1)
    out: list[float | None] = [None] * (period - 1)
    current = sum(values[:period]) / period
    out.append(current)
    for value in values[period:]:
        current = value * k + current * (1 - k)
        out.append(current)
    return out


def rsi(closes: list[float], period: int) -> list[float | None]:
    """Relative strength index with Wilder smoothing."""
    if period < 1:
        raise ValueError("period must be at least 1")
    if len(closes) < period + 1:
        raise ValueError(f"need at least {period + 1} closes, got {len(closes)}")

    gains: list[float] = []
    losses: list[float] = []
    for previous, current in zip(closes, closes[1:]):
        change = current - previous
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    out: list[float | None] = [None] * period
    out.append(_rsi_value(avg_gain, avg_loss))

    for gain, loss in zip(gains[period:], losses[period:]):
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
        out.append(_rsi_value(avg_gain, avg_loss))
    return out


def _rsi_value(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    if avg_gain == 0:
        return 0.0
    return 100.0 - (100.0 / (1 + avg_gain / avg_loss))


def atr(
    highs: list[float], lows: list[float], closes: list[float], period: int
) -> list[float | None]:
    """Average true range with Wilder smoothing.

    True range accounts for gaps: it is the widest of the current bar's range and
    the distance from the previous close to either extreme.
    """
    if period < 1:
        raise ValueError("period must be at least 1")
    if not len(highs) == len(lows) == len(closes):
        raise ValueError("highs, lows and closes must be the same length")
    if len(closes) < period + 1:
        raise ValueError(f"need at least {period + 1} candles, got {len(closes)}")

    true_ranges: list[float] = []
    for i in range(1, len(closes)):
        previous_close = closes[i - 1]
        true_ranges.append(
            max(
                highs[i] - lows[i],
                abs(highs[i] - previous_close),
                abs(lows[i] - previous_close),
            )
        )

    current = sum(true_ranges[:period]) / period
    out: list[float | None] = [None] * period
    out.append(current)
    for true_range in true_ranges[period:]:
        current = (current * (period - 1) + true_range) / period
        out.append(current)
    return out
