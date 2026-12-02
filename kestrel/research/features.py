"""Features and labels for the 4h long/flat decision (pre-registration section 4).

Row t uses data up to and including bar t only. Rows are NaN until every feature
exists (first complete row is index 199, when the 200-bar EMA first exists).
"""
from __future__ import annotations
import numpy as np

from kestrel.indicators import ema, rsi

FEATURE_NAMES = [
    "ret_1", "ret_2", "ret_6", "ret_12", "ret_24",
    "vol_6", "vol_24",
    "rsi_14",
    "ema20_dist", "ema50_dist", "ema50_over_200",
    "volume_ratio_24",
]


def _to_array(series: list[float | None]) -> np.ndarray:
    return np.array([np.nan if v is None else v for v in series], dtype=float)


def build_features(close: np.ndarray, volume: np.ndarray) -> np.ndarray:
    close = np.asarray(close, dtype=float)
    volume = np.asarray(volume, dtype=float)
    n = len(close)
    x = np.full((n, len(FEATURE_NAMES)), np.nan)
    if n < 201:
        return x

    log_close = np.log(close)
    one_bar = np.full(n, np.nan)
    one_bar[1:] = np.diff(log_close)

    for name, k in (("ret_1", 1), ("ret_2", 2), ("ret_6", 6), ("ret_12", 12), ("ret_24", 24)):
        x[k:, FEATURE_NAMES.index(name)] = log_close[k:] - log_close[:-k]

    for name, w in (("vol_6", 6), ("vol_24", 24)):
        j = FEATURE_NAMES.index(name)
        for t in range(w, n):
            x[t, j] = np.std(one_bar[t - w + 1 : t + 1])

    values = close.tolist()
    x[:, FEATURE_NAMES.index("rsi_14")] = _to_array(rsi(values, 14))
    e20, e50, e200 = (_to_array(ema(values, p)) for p in (20, 50, 200))
    x[:, FEATURE_NAMES.index("ema20_dist")] = np.log(close / e20)
    x[:, FEATURE_NAMES.index("ema50_dist")] = np.log(close / e50)
    x[:, FEATURE_NAMES.index("ema50_over_200")] = np.log(e50 / e200)

    j = FEATURE_NAMES.index("volume_ratio_24")
    for t in range(23, n):
        mean = np.mean(volume[t - 23 : t + 1])
        x[t, j] = np.log(volume[t] / mean) if mean > 0 and volume[t] > 0 else np.nan
    return x


def forward_log_returns(close: np.ndarray) -> np.ndarray:
    """Return of the NEXT bar for each bar; the last bar has none (NaN)."""
    close = np.asarray(close, dtype=float)
    out = np.full(len(close), np.nan)
    out[:-1] = np.diff(np.log(close))
    return out
