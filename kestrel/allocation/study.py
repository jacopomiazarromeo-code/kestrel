"""The Q3 sweep, exactly as pre-registered in docs/allocation-q3-preregistration.md.

The grid is module-level constants rather than arguments because it was fixed in
advance and a test asserts it, so a combination cannot quietly disappear later
for being inconvenient.
"""
from __future__ import annotations
from dataclasses import dataclass

from kestrel.allocation.portfolio import simulate_contributions, simulate_forced_sales

ALLOCATIONS = (0.4, 0.6, 0.8)                                    # equity share
CONTRIBUTION_RATIOS = (0.0, 0.0025, 0.005, 0.01, 0.02, 0.03, 0.05)  # of lump sum, monthly
LUMP_SUM = 100_000.0
BAND = 0.05
COST_PER_SIDE = 0.0005   # 5 basis points, matching v3


@dataclass(frozen=True)
class Row:
    equity: float
    ratio: float
    months: int
    months_in_band: int
    fraction_in_band: float
    last_exit_month: str | None
    forced_sales: int
    final_equity_weight: float


def sweep(returns: list[tuple[float, ...]], months: list[str]) -> list[Row]:
    rows: list[Row] = []
    for equity in ALLOCATIONS:
        targets = (equity, 1.0 - equity)
        for ratio in CONTRIBUTION_RATIOS:
            contribution = LUMP_SUM * ratio
            drift = simulate_contributions(
                returns=returns, targets=targets, lump_sum=LUMP_SUM,
                contribution=contribution, band=BAND, cost_per_side=COST_PER_SIDE,
            )
            sales = simulate_forced_sales(
                returns=returns, targets=targets, lump_sum=LUMP_SUM,
                contribution=contribution, band=BAND, cost_per_side=COST_PER_SIDE,
            )
            exit_index = drift.last_exit_month
            rows.append(Row(
                equity=equity,
                ratio=ratio,
                months=drift.months,
                months_in_band=drift.months_in_band,
                fraction_in_band=drift.fraction_in_band,
                last_exit_month=months[exit_index] if exit_index is not None else None,
                forced_sales=sales,
                final_equity_weight=drift.final_weights[0],
            ))
    return rows
