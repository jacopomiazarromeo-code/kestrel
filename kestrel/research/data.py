"""Hourly OHLCV rows to frozen 4h bars (pre-registration section 2).

Missing hours are filled by carrying the previous close with zero volume, and
nothing else is cleaned. Bars align to UTC multiples of four hours; incomplete
leading or trailing bars are dropped.
"""
from __future__ import annotations
import hashlib
from pathlib import Path

import numpy as np

HOUR_MS = 3600 * 1000
BAR_MS = 4 * HOUR_MS


def aggregate_4h(rows: list[list[float]]):
    """rows: [ts_ms, open, high, low, close, volume] hourly. Returns ts,o,h,l,c,v arrays."""
    by_ts = {int(r[0]): r for r in rows}
    first, last = min(by_ts), max(by_ts)
    grid = list(range(first, last + HOUR_MS, HOUR_MS))
    filled, prev_close = [], None
    for t in grid:
        if t in by_ts:
            r = by_ts[t]
            filled.append([t, r[1], r[2], r[3], r[4], r[5]])
            prev_close = r[4]
        else:
            filled.append([t, prev_close, prev_close, prev_close, prev_close, 0.0])
    arr = np.array(filled, dtype=float)
    keep = [i for i, t in enumerate(grid) if t % BAR_MS == 0 and i + 3 < len(grid)]
    ts = np.array([grid[i] for i in keep], dtype=np.int64)
    o = np.array([arr[i, 1] for i in keep])
    c = np.array([arr[i + 3, 4] for i in keep])
    h = np.array([arr[i:i + 4, 2].max() for i in keep])
    l = np.array([arr[i:i + 4, 3].min() for i in keep])
    v = np.array([arr[i:i + 4, 5].sum() for i in keep])
    return ts, o, h, l, c, v


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(Path(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
