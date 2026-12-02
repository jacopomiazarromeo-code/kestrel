"""The study pipeline: walk-forward probabilities, evaluation, pass bar (sections 6-9)."""
from __future__ import annotations
import datetime as dt

import numpy as np
from scipy.stats import kurtosis, skew

from kestrel.research.backtest_ml import net_returns, simple_returns, trade_count
from kestrel.research.features import build_features, forward_log_returns
from kestrel.research.metrics import (
    block_bootstrap_sharpe_diff, circular_shift_pvalue, deflated_sharpe_prob,
    max_drawdown, sharpe, total_return,
)
from kestrel.research.models import GRIDS, SEEDS, fit_predict
from kestrel.research.walkforward import walk_forward_folds

PERIODS_PER_YEAR = 365 * 6
BAR_MS = 4 * 3600 * 1000


def _ms(y, m, d):
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


OOS_START_MS = _ms(2020, 1, 1)
HALF_SPLIT_MS = _ms(2023, 7, 1)
OOS_END_MS = _ms(2026, 12, 1)   # exclusive: last bar is 2026-11-30 20:00 UTC
MARGIN = 0.10
BOOT_BLOCK = 42
BOOT_RESAMPLES = 2000
NULL_SHIFTS = 1000


def oos_probabilities(ts, close, volume, model, grids=GRIDS, seeds=SEEDS,
                      oos_start=OOS_START_MS, oos_end=OOS_END_MS) -> np.ndarray:
    """P(next bar up) for each out-of-sample bar; NaN elsewhere."""
    ts = np.asarray(ts)
    X = build_features(close, volume)
    fwd = forward_log_returns(close)
    complete = ~np.isnan(X).any(axis=1)
    labelled = complete & ~np.isnan(fwd)
    y = (fwd > 0).astype(int)
    out = np.full(len(ts), np.nan)
    for fold in walk_forward_folds(ts, oos_start, oos_end):
        train = fold.train_idx[labelled[fold.train_idx]]
        test = fold.test_idx[complete[fold.test_idx]]
        if len(train) == 0 or len(test) == 0:
            continue
        out[test] = fit_predict(model, X[train], y[train], X[test], grids, seeds)
    return out


def evaluate_strategy(ts, close, prob, delta, cost, oos_start=OOS_START_MS, oos_end=OOS_END_MS,
                      half_split=HALF_SPLIT_MS, n_shifts=NULL_SHIFTS, n_boot=BOOT_RESAMPLES,
                      seed=SEEDS[0]) -> dict:
    ts = np.asarray(ts)
    fwd = forward_log_returns(close)
    mask = (ts >= oos_start) & (ts < oos_end) & ~np.isnan(prob) & ~np.isnan(fwd)
    pos = np.where(np.isnan(prob), 0, prob > 0.5 + delta).astype(int)
    net = net_returns(pos, fwd, cost)[mask]
    bh = simple_returns(fwd)[mask]
    first = ts[mask] < half_split
    ppy = PERIODS_PER_YEAR
    years = mask.sum() / ppy
    s_net, s_bh = sharpe(net, ppy), sharpe(bh, ppy)
    s1n, s1b = sharpe(net[first], ppy), sharpe(bh[first], ppy)
    s2n, s2b = sharpe(net[~first], ppy), sharpe(bh[~first], ppy)
    sd = net.std(ddof=1)
    return {
        "delta": delta, "cost": cost, "n_obs": int(mask.sum()),
        "sharpe": s_net, "sharpe_bh": s_bh,
        "sharpe_h1": s1n, "sharpe_h2": s2n, "sharpe_bh_h1": s1b, "sharpe_bh_h2": s2b,
        "margin_h1": s1n - s1b, "margin_h2": s2n - s2b,
        "total_return": total_return(net), "total_return_bh": total_return(bh),
        "max_drawdown": max_drawdown(net), "max_drawdown_bh": max_drawdown(bh),
        "trades_per_year": trade_count(pos[mask]) / years,
        "time_in_market": float(pos[mask].mean()),
        "hit_rate": float(np.mean((prob[mask] > 0.5) == (fwd[mask] > 0))),
        "null_p": circular_shift_pvalue(pos[mask], fwd[mask], cost, n_shifts, seed, ppy),
        "sharpe_diff_ci": block_bootstrap_sharpe_diff(net, bh, BOOT_BLOCK, n_boot, seed, ppy),
        "sr_per_period": float(net.mean() / sd) if sd > 0 else 0.0,
        "skew": float(skew(net)), "kurt": float(kurtosis(net, fisher=False)),
    }


def add_dsr(results: list[dict], grids=GRIDS) -> None:
    """Attach Deflated Sharpe probabilities. Each result carries a 'model' key.

    Primary: N = number of strategies reported. Strict: N inflated by the full
    hyperparameter grid behind every strategy.
    """
    srs = np.array([r["sr_per_period"] for r in results])
    var = float(srs.var(ddof=1)) if len(srs) > 1 else 0.0
    n = len(results)
    n_strict = sum(len(grids[r["model"]]) for r in results)
    for r in results:
        kw = dict(sr=r["sr_per_period"], sr_var=var, n_obs=r["n_obs"], skew=r["skew"], kurt=r["kurt"])
        r["dsr"] = deflated_sharpe_prob(n_trials=n, **kw)
        r["dsr_strict"] = deflated_sharpe_prob(n_trials=n_strict, **kw)


def passes(margin_h1, margin_h2, null_p, dsr) -> bool:
    return bool(margin_h1 >= MARGIN - 1e-12 and margin_h2 >= MARGIN - 1e-12
                and null_p < 0.05 and dsr >= 0.95)
