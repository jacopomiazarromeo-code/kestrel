"""Walk-forward folds (pre-registration section 6).

Expanding window from the first bar; each calendar quarter of the out-of-sample
range is one test block; the last `embargo_bars` before the block are dropped
from training. Pure index arithmetic on bar timestamps.
"""
from __future__ import annotations
import datetime as dt
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Fold:
    train_idx: np.ndarray
    test_idx: np.ndarray


def _ms(y: int, m: int) -> int:
    return int(dt.datetime(y, m, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)


def _quarter_starts(start_ms: int, end_ms: int) -> list[int]:
    start = dt.datetime.fromtimestamp(start_ms / 1000, dt.timezone.utc)
    y, m = start.year, 3 * ((start.month - 1) // 3) + 1
    out = []
    while _ms(y, m) < end_ms:
        out.append(_ms(y, m))
        m += 3
        if m > 12:
            y, m = y + 1, 1
    return out


def walk_forward_folds(ts, oos_start_ms: int, oos_end_ms: int, embargo_bars: int = 6) -> list[Fold]:
    ts = np.asarray(ts)
    bounds = _quarter_starts(oos_start_ms, oos_end_ms) + [oos_end_ms]
    folds = []
    for lo, hi in zip(bounds[:-1], bounds[1:]):
        lo, hi = max(lo, oos_start_ms), min(hi, oos_end_ms)
        test = np.flatnonzero((ts >= lo) & (ts < hi))
        if len(test) == 0:
            continue
        train = np.arange(0, max(test[0] - embargo_bars, 0))
        folds.append(Fold(train_idx=train, test_idx=test))
    return folds


def validation_split(train_idx, frac: float = 0.2):
    train_idx = np.asarray(train_idx)
    cut = int(round(len(train_idx) * (1 - frac)))
    return train_idx[:cut], train_idx[cut:]
