"""Position and cost accounting (pre-registration section 8).

pos[t] in {0, 1} is decided at the close of bar t and held for bar t+1, so it
earns fwd[t], the next bar's log return. Each change of position pays half the
round-trip cost on the amount traded, on the bar where the change is decided.
"""
from __future__ import annotations
import numpy as np


def simple_returns(log_returns: np.ndarray) -> np.ndarray:
    return np.expm1(np.asarray(log_returns, dtype=float))


def net_returns(pos: np.ndarray, fwd_log: np.ndarray, round_trip_cost: float) -> np.ndarray:
    pos = np.asarray(pos, dtype=float)
    gross = np.nan_to_num(simple_returns(fwd_log), nan=0.0)
    changed = np.abs(np.diff(pos, prepend=0.0))
    side = round_trip_cost / 2.0
    return (1.0 - side * changed) * (1.0 + pos * gross) - 1.0


def trade_count(pos: np.ndarray) -> int:
    """Number of entries (flat to long). A round trip is one trade."""
    pos = np.asarray(pos)
    return int(np.sum(np.diff(pos, prepend=0) == 1))
