"""Regime labels from BTC's trailing 90-day return, known at each bar (section 10)."""
from __future__ import annotations
import numpy as np

BULL, BEAR, SIDEWAYS = "bull", "bear", "sideways"
LOOKBACK_BARS = 90 * 6
BAND = 0.20


def regime_labels(btc_close: np.ndarray) -> np.ndarray:
    close = np.asarray(btc_close, dtype=float)
    out = np.full(len(close), SIDEWAYS, dtype=object)
    if len(close) > LOOKBACK_BARS:
        ret = close[LOOKBACK_BARS:] / close[:-LOOKBACK_BARS] - 1.0
        out[LOOKBACK_BARS:][ret > BAND] = BULL
        out[LOOKBACK_BARS:][ret < -BAND] = BEAR
    return out
