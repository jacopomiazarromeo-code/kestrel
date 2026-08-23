"""Replay the strategy over history.

This exists so the question "does this actually work?" gets an answer before
weeks of live waiting. It reports buy-and-hold next to the strategy return,
because a signal system that loses to doing nothing should say so out loud.

The replay is optimistic by construction: closing prices, no fees, no slippage,
and the whole history is walked with the same parameters that were chosen after
looking at that history. Treat the number as an upper bound, not a forecast.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path

from kestrel.config import StrategyCfg
from kestrel.signals import Candle, Position, decide

MIN_HISTORY = 60


@dataclass(frozen=True)
class BacktestResult:
    trades: int
    wins: int
    losses: int
    total_pct: float
    best_pct: float
    worst_pct: float
    max_drawdown_pct: float
    buy_and_hold_pct: float


def _closed_4h_candles(candles_4h: list[Candle], cutoff: int) -> list[Candle]:
    """4h candles that have genuinely closed by `cutoff`.

    `ts` is a candle's OPEN time, so a candle that has merely opened by
    `cutoff` has not closed yet: its close/high/low reflect price action that,
    as of `cutoff`, has not happened yet. The interval between candles is
    derived from the data itself (the gap between the first two candles)
    rather than parsed from a timeframe string, since nothing else in this
    codebase parses timeframe strings into durations. A candle only counts
    once its open time plus that interval has passed, i.e. once it has
    actually closed. With fewer than two candles the interval cannot be
    derived, so nothing is included rather than risking a candle that has
    not closed.
    """
    if len(candles_4h) < 2:
        return []
    interval = candles_4h[1].ts - candles_4h[0].ts
    return [c for c in candles_4h if c.ts + interval <= cutoff]


def replay(candles_1h: list[Candle], candles_4h: list[Candle],
           cfg: StrategyCfg) -> BacktestResult:
    if len(candles_1h) < MIN_HISTORY:
        raise ValueError(f"need at least {MIN_HISTORY} hourly candles to replay")

    position = Position.flat()
    entry_price: float | None = None
    returns: list[float] = []
    equity = 0.0
    peak = 0.0
    drawdown = 0.0

    for i in range(MIN_HISTORY, len(candles_1h)):
        window_1h = candles_1h[:i + 1]
        cutoff = window_1h[-1].ts
        window_4h = _closed_4h_candles(candles_4h, cutoff) or candles_4h[:1]

        decision = decide(window_1h, window_4h, position, cfg)
        if decision.action == "BUY":
            entry_price = decision.price
        elif decision.action == "SELL" and entry_price:
            pct = (decision.price - entry_price) / entry_price * 100.0
            returns.append(pct)
            equity += pct
            peak = max(peak, equity)
            drawdown = min(drawdown, equity - peak)
            entry_price = None
        position = decision.position

    # Buy-and-hold is measured over the same window the strategy could ever
    # trade in: MIN_HISTORY onward. The first MIN_HISTORY candles exist only
    # to warm up indicators, and decide() is never called on them, so a
    # buy-and-hold figure starting at index 0 would describe a longer period
    # than the strategy return does, comparing two different experiments.
    first, last = candles_1h[MIN_HISTORY].close, candles_1h[-1].close
    return BacktestResult(
        trades=len(returns),
        wins=sum(1 for r in returns if r > 0),
        losses=sum(1 for r in returns if r <= 0),
        total_pct=round(sum(returns), 2),
        best_pct=round(max(returns), 2) if returns else 0.0,
        worst_pct=round(min(returns), 2) if returns else 0.0,
        max_drawdown_pct=round(drawdown, 2),
        buy_and_hold_pct=round((last - first) / first * 100.0, 2),
    )


def run_backtest(root: Path, days: int) -> str:
    from kestrel.config import load_config
    from kestrel.market import MarketFeed

    cfg = load_config(root)
    feed = MarketFeed(cfg.market)
    lines = [f"Backtest over roughly {days} days.", ""]

    for symbol in cfg.market.symbols:
        one_h = feed.fetch(symbol, cfg.strategy.entry_timeframe, min(days * 24, 1000))
        four_h = feed.fetch(symbol, cfg.strategy.regime_timeframe, min(days * 6, 1000))
        r = replay(one_h, four_h, cfg.strategy)
        lines += [
            f"{symbol}",
            f"  strategy      {r.total_pct:+.1f}% over {r.trades} trades "
            f"({r.wins} green, {r.losses} red)",
            f"  buy and hold  {r.buy_and_hold_pct:+.1f}%",
            f"  best trade    {r.best_pct:+.1f}%   worst {r.worst_pct:+.1f}%",
            f"  max drawdown  {r.max_drawdown_pct:.1f}%",
            "",
        ]

    lines.append("Closing prices, no fees, no slippage, parameters chosen with")
    lines.append("hindsight over this same history. Read it as an upper bound.")
    return "\n".join(lines)
