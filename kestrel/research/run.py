"""Orchestration: every asset x model x delta, baselines, sensitivity, regimes, report."""
from __future__ import annotations
import tomllib
from pathlib import Path

import numpy as np

from kestrel.config import StrategyCfg
from kestrel.research.backtest_ml import net_returns, simple_returns, trade_count
from kestrel.research.baseline import kestrel_positions
from kestrel.research.data import aggregate_4h
from kestrel.research.features import forward_log_returns
from kestrel.research.metrics import break_even_cost, max_drawdown, sharpe, total_return
from kestrel.research.models import GRIDS, SEEDS
from kestrel.research.regime import regime_labels
from kestrel.research.study import (
    HALF_SPLIT_MS, OOS_END_MS, OOS_START_MS, PERIODS_PER_YEAR, add_dsr, evaluate_strategy,
    oos_probabilities, passes,
)
from kestrel.signals import Candle

MODELS = ["logistic", "gbt", "mlp"]
DELTAS = [0.0, 0.05]
PRIMARY_COST = 0.002
SENSITIVITY_COSTS = [0.001, 0.002, 0.004]
HOURS_PER_YEAR = 365 * 24
KESTREL_LOOKBACK_HOURS = 1100


def _summary(net, bh_unused=None, ppy=PERIODS_PER_YEAR, pos=None, years=None):
    out = {"total_return": total_return(net) if len(net) else 0.0,
           "sharpe": sharpe(net, ppy), "max_drawdown": max_drawdown(net) if len(net) else 0.0}
    if pos is not None and years:
        out["trades_per_year"] = trade_count(pos) / years
    return out


def _regime_stats(net, labels):
    out = {}
    for name in ("bull", "bear", "sideways"):
        sel = labels == name
        if sel.sum() > 1:
            out[name] = {"bars": int(sel.sum()), "total_return": total_return(net[sel]),
                         "sharpe": sharpe(net[sel], PERIODS_PER_YEAR)}
    return out


def _kestrel_baseline(rows, oos_start, oos_end, cfg):
    hourly = [Candle(int(r[0]), r[1], r[2], r[3], r[4], r[5]) for r in rows]
    start = next((i for i, c in enumerate(hourly) if c.ts >= oos_start), len(hourly))
    hourly = hourly[max(0, start - KESTREL_LOOKBACK_HOURS):]
    ts4, o, h, l, c, v = aggregate_4h(rows)
    four = [Candle(int(t), o[i], h[i], l[i], c[i], v[i]) for i, t in enumerate(ts4)]
    pos = kestrel_positions(hourly, four, cfg)
    ts = np.array([x.ts for x in hourly])
    close = np.array([x.close for x in hourly])
    fwd = forward_log_returns(close)
    mask = (ts >= oos_start) & (ts < oos_end) & ~np.isnan(fwd)
    net = net_returns(pos, fwd, PRIMARY_COST)[mask]
    years = mask.sum() / HOURS_PER_YEAR
    return {**_summary(net, ppy=HOURS_PER_YEAR, pos=pos[mask], years=years),
            "note": "hourly cadence, bounded indicator windows, no re-tuning"}


def run_study(rows_by_asset: dict, grids=GRIDS, seeds=SEEDS, models=MODELS,
              oos_start=OOS_START_MS, oos_end=OOS_END_MS, half_split=HALF_SPLIT_MS,
              n_shifts=1000, n_boot=2000, strategy_cfg: StrategyCfg | None = None) -> dict:
    if strategy_cfg is None:
        cfg_path = Path(__file__).resolve().parents[2] / "config.toml"
        strategy_cfg = StrategyCfg(**tomllib.load(open(cfg_path, "rb"))["strategy"])

    bars = {a: aggregate_4h(rows) for a, rows in rows_by_asset.items()}
    btc = "BTC/USD" if "BTC/USD" in bars else next(iter(bars))
    strategies, baselines = [], {}

    for asset, (ts, o, h, l, close, vol) in bars.items():
        fwd = forward_log_returns(close)
        regimes = regime_labels(bars[btc][4])   # BTC close; same 4h grid when both start together
        reg = regimes if len(regimes) == len(ts) else np.full(len(ts), "sideways", dtype=object)
        mask = (ts >= oos_start) & (ts < oos_end) & ~np.isnan(fwd)
        bh = simple_returns(fwd)[mask]
        baselines[asset] = {
            "buy_and_hold": _summary(bh),
            "cash": {"total_return": 0.0, "sharpe": 0.0, "max_drawdown": 0.0},
            "kestrel_rule": _kestrel_baseline(rows_by_asset[asset], oos_start, oos_end, strategy_cfg),
        }
        for model in models:
            prob = oos_probabilities(ts, close, vol, model, grids, seeds, oos_start, oos_end)
            for delta in DELTAS:
                r = evaluate_strategy(ts, close, prob, delta, PRIMARY_COST, oos_start, oos_end,
                                      half_split, n_shifts, n_boot)
                pos = np.where(np.isnan(prob), 0, prob > 0.5 + delta).astype(int)
                sens = {}
                for c in SENSITIVITY_COSTS:
                    net_c = net_returns(pos, fwd, c)[mask]
                    sens[f"{c:g}"] = {"sharpe": sharpe(net_c, PERIODS_PER_YEAR),
                                      "total_return": total_return(net_c)}
                net = net_returns(pos, fwd, PRIMARY_COST)[mask]
                r.update({"asset": asset, "model": model,
                          "break_even_cost": break_even_cost(pos[mask], fwd[mask], PERIODS_PER_YEAR),
                          "cost_sensitivity": sens,
                          "regimes": _regime_stats(net, reg[mask])})
                strategies.append(r)

    add_dsr(strategies, grids)
    for r in strategies:
        r["passed"] = passes(r["margin_h1"], r["margin_h2"], r["null_p"], r["dsr"])
    return {"n_trials": len(strategies), "strategies": strategies, "baselines": baselines,
            "n_passed": sum(r["passed"] for r in strategies)}


def to_markdown(res: dict) -> str:
    lines = [f"# Results: {res['n_passed']} of {res['n_trials']} strategies passed the pre-registered bar", "",
             "| asset | model | delta | net Sharpe | B&H Sharpe | margin H1 | margin H2 | null p | DSR | DSR strict | trades/yr | in market | hit | passed |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["strategies"]:
        lines.append(
            f"| {r['asset']} | {r['model']} | {r['delta']} | {r['sharpe']:.2f} | {r['sharpe_bh']:.2f} "
            f"| {r['margin_h1']:+.2f} | {r['margin_h2']:+.2f} | {r['null_p']:.3f} | {r['dsr']:.2f} "
            f"| {r['dsr_strict']:.2f} | {r['trades_per_year']:.0f} | {r['time_in_market']:.0%} "
            f"| {r['hit_rate']:.3f} | {'yes' if r['passed'] else 'no'} |")
    lines += ["", "## Baselines (primary cost, out-of-sample)", "",
              "| asset | rule | total return | Sharpe | max drawdown |", "|---|---|---|---|---|"]
    for asset, b in res["baselines"].items():
        for name, s in b.items():
            lines.append(f"| {asset} | {name} | {s['total_return']:+.1%} | {s['sharpe']:.2f} | {s['max_drawdown']:.1%} |")
    return "\n".join(lines) + "\n"
