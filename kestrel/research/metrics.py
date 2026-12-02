"""Performance metrics and the pre-registered significance checks (sections 8, 9)."""
from __future__ import annotations
import math

import numpy as np
from scipy.stats import norm

from kestrel.research.backtest_ml import net_returns

EULER_GAMMA = 0.5772156649015329


def sharpe(returns: np.ndarray, periods_per_year: float) -> float:
    r = np.asarray(returns, dtype=float)
    sd = r.std(ddof=1)
    if len(r) < 2 or sd == 0.0:
        return 0.0
    return float(r.mean() / sd * math.sqrt(periods_per_year))


def total_return(returns: np.ndarray) -> float:
    return float(np.prod(1.0 + np.asarray(returns, dtype=float)) - 1.0)


def max_drawdown(returns: np.ndarray) -> float:
    equity = np.cumprod(1.0 + np.asarray(returns, dtype=float))
    peak = np.maximum.accumulate(equity)
    return float(np.min(equity / peak - 1.0))


def expected_max_sharpe(n_trials: int, sr_var: float) -> float:
    """Expected best Sharpe among n_trials true-zero strategies (Bailey, Lopez de Prado 2014)."""
    if n_trials <= 1:
        return 0.0
    return math.sqrt(sr_var) * (
        (1 - EULER_GAMMA) * norm.ppf(1 - 1 / n_trials)
        + EULER_GAMMA * norm.ppf(1 - 1 / (n_trials * math.e))
    )


def deflated_sharpe_prob(sr: float, n_trials: int, sr_var: float, n_obs: int,
                         skew: float, kurt: float) -> float:
    """Probability the true Sharpe exceeds the selection-bias benchmark.

    sr, sr_var are per-period (not annualised); kurt is non-excess (3 for normal).
    """
    sr0 = expected_max_sharpe(n_trials, sr_var)
    denom = math.sqrt(max(1e-12, 1 - skew * sr + (kurt - 1) / 4 * sr * sr))
    return float(norm.cdf((sr - sr0) * math.sqrt(n_obs - 1) / denom))


def circular_shift_pvalue(pos: np.ndarray, fwd_log: np.ndarray, round_trip_cost: float,
                          n_shifts: int, seed: int, periods_per_year: float) -> float:
    """Share of randomly time-shifted copies of the position series that do as well.

    A shift keeps exactly the same time in market and, up to one boundary
    crossing, the same number of trades.
    """
    pos = np.asarray(pos)
    rng = np.random.default_rng(seed)
    observed = sharpe(net_returns(pos, fwd_log, round_trip_cost), periods_per_year)
    at_least = 0
    for k in rng.integers(1, len(pos), size=n_shifts):
        shifted = np.roll(pos, int(k))
        if sharpe(net_returns(shifted, fwd_log, round_trip_cost), periods_per_year) >= observed:
            at_least += 1
    return (at_least + 1) / (n_shifts + 1)


def block_bootstrap_sharpe_diff(model: np.ndarray, baseline: np.ndarray, block: int,
                                n_resamples: int, seed: int, periods_per_year: float):
    """95% interval for Sharpe(model) - Sharpe(baseline), paired circular block bootstrap."""
    model, baseline = np.asarray(model, dtype=float), np.asarray(baseline, dtype=float)
    n = len(model)
    rng = np.random.default_rng(seed)
    n_blocks = math.ceil(n / block)
    offsets = np.arange(block)
    diffs = np.empty(n_resamples)
    for i in range(n_resamples):
        starts = rng.integers(0, n, size=n_blocks)
        idx = ((starts[:, None] + offsets[None, :]) % n).ravel()[:n]
        diffs[i] = sharpe(model[idx], periods_per_year) - sharpe(baseline[idx], periods_per_year)
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return float(lo), float(hi)


def break_even_cost(pos: np.ndarray, fwd_log: np.ndarray, periods_per_year: float,
                    max_cost: float = 0.05):
    """Round-trip cost at which net Sharpe falls to zero; None if it never does below max_cost."""
    if sharpe(net_returns(pos, fwd_log, 0.0), periods_per_year) <= 0.0:
        return 0.0
    if sharpe(net_returns(pos, fwd_log, max_cost), periods_per_year) > 0.0:
        return None
    lo, hi = 0.0, max_cost
    for _ in range(60):
        mid = (lo + hi) / 2
        if sharpe(net_returns(pos, fwd_log, mid), periods_per_year) > 0.0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
