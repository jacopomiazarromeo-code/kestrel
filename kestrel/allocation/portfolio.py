"""The Q3 simulation: contributions steered into the underweight asset.

Pure. No network, no clock, no files. It takes per-period returns rather than
prices so every test can be a handful of numbers whose answer is worked out by
hand, which is the same reason `indicators.py` and `signals.py` are pure.
"""
from __future__ import annotations
from dataclasses import dataclass


@dataclass(frozen=True)
class DriftResult:
    months: int
    months_in_band: int
    last_exit_month: int | None
    final_weights: tuple[float, ...]

    @property
    def fraction_in_band(self) -> float:
        return self.months_in_band / self.months if self.months else 0.0


def _weights(holdings: list[float]) -> list[float]:
    total = sum(holdings)
    return [h / total for h in holdings]


def _permanent_exit(flags: list[bool]) -> int | None:
    """Index of the month after which the band is never regained.

    None when the run ends inside the band, because a portfolio that came back
    has not permanently failed. The pre-registration asks for this separately
    from the in-band fraction precisely because one number would hide the
    difference between 'never worked' and 'worked for fifteen years then broke'.
    """
    if not flags or flags[-1]:
        return None
    index = len(flags) - 1
    while index > 0 and not flags[index - 1]:
        index -= 1
    return index


def simulate_contributions(
    returns: list[tuple[float, ...]],
    targets: tuple[float, ...],
    lump_sum: float,
    contribution: float,
    band: float,
    cost_per_side: float,
) -> DriftResult:
    """Buy-only rebalancing: every contribution goes to the furthest below target.

    Nothing is ever sold, which is the whole point of the question. The tax
    consequence of selling is what makes the buy-only rule worth measuring.
    """
    holdings = [lump_sum * t for t in targets]
    flags: list[bool] = []

    for period in returns:
        holdings = [h * (1.0 + r) for h, r in zip(holdings, period)]

        if contribution:
            gaps = [t - w for w, t in zip(_weights(holdings), targets)]
            holdings[gaps.index(max(gaps))] += contribution * (1.0 - cost_per_side)

        drift = max(abs(w - t) for w, t in zip(_weights(holdings), targets))
        flags.append(drift <= band)

    return DriftResult(
        months=len(returns),
        months_in_band=sum(flags),
        last_exit_month=_permanent_exit(flags),
        final_weights=tuple(_weights(holdings)),
    )


def simulate_forced_sales(
    returns: list[tuple[float, ...]],
    targets: tuple[float, ...],
    lump_sum: float,
    contribution: float,
    band: float,
    cost_per_side: float,
) -> int:
    """How many months would require selling, once contributions have been tried.

    The contribution is spent first, exactly as in `simulate_contributions`.
    Only if the band is still broken afterwards is the portfolio sold back to
    target. The returned count is the number of taxable events the bot would
    create, which under Italian self-declaration is the number that decides
    whether an execution engine is worth building at all.
    """
    holdings = [lump_sum * t for t in targets]
    sales = 0

    for period in returns:
        holdings = [h * (1.0 + r) for h, r in zip(holdings, period)]

        if contribution:
            gaps = [t - w for w, t in zip(_weights(holdings), targets)]
            holdings[gaps.index(max(gaps))] += contribution * (1.0 - cost_per_side)

        drift = max(abs(w - t) for w, t in zip(_weights(holdings), targets))
        if drift > band:
            sales += 1
            total = sum(holdings) * (1.0 - cost_per_side)
            holdings = [total * t for t in targets]

    return sales
