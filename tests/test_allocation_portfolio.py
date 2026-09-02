"""Q3: does steering contributions into the underweight asset hold the band?

Every fixture here is hand-worked: the expected numbers are computed in the
test's own comments from arithmetic, never copied out of a run.
"""
import pytest

from kestrel.allocation.portfolio import simulate_contributions


def flat(months: int, assets: int = 2) -> list[tuple[float, ...]]:
    """Returns of exactly zero, so nothing can drift."""
    return [tuple(0.0 for _ in range(assets)) for _ in range(months)]


def test_zero_returns_never_leave_the_band():
    # Both assets return 0% forever, so weights stay exactly on target and no
    # month can be out of band. 12 months in, 12 months inside.
    result = simulate_contributions(
        returns=flat(12),
        targets=(0.6, 0.4),
        lump_sum=10_000.0,
        contribution=0.0,
        band=0.05,
        cost_per_side=0.0,
    )

    assert result.months == 12
    assert result.months_in_band == 12
    assert result.last_exit_month is None


def test_contribution_buys_the_underweight_asset():
    # 500/500. A doubles -> 1000/500, so B is the underweight one.
    # A 500 contribution spent entirely on B gives 1000/1000, dead on target.
    result = simulate_contributions(
        returns=[(1.0, 0.0)],
        targets=(0.5, 0.5),
        lump_sum=1_000.0,
        contribution=500.0,
        band=0.05,
        cost_per_side=0.0,
    )

    assert result.months_in_band == 1
    assert result.final_weights == pytest.approx((0.5, 0.5))


def test_costs_reduce_what_the_contribution_buys():
    # Same as above but half the contribution is eaten by cost, so B gets 250
    # not 500: holdings 1000/750 of 1750, which is 4/7 and 3/7.
    result = simulate_contributions(
        returns=[(1.0, 0.0)],
        targets=(0.5, 0.5),
        lump_sum=1_000.0,
        contribution=500.0,
        band=0.05,
        cost_per_side=0.5,
    )

    assert result.final_weights == pytest.approx((4 / 7, 3 / 7))


def test_contribution_goes_to_the_most_underweight_of_three():
    # 1000 each. B falls 50% to 500, C falls 20% to 800. B is furthest below
    # target, so all 300 goes there: 1000/800/800 of 2600.
    result = simulate_contributions(
        returns=[(0.0, -0.5, -0.2)],
        targets=(1 / 3, 1 / 3, 1 / 3),
        lump_sum=3_000.0,
        contribution=300.0,
        band=0.05,
        cost_per_side=0.0,
    )

    assert result.final_weights == pytest.approx(
        (1000 / 2600, 800 / 2600, 800 / 2600)
    )


def test_permanent_exit_is_the_month_the_band_was_last_lost():
    # Month 0 flat and in band. Month 1 A doubles and the band is lost. Month 2
    # is flat, so it is never regained: the permanent exit is month 1, not 0.
    result = simulate_contributions(
        returns=[(0.0, 0.0), (1.0, 0.0), (0.0, 0.0)],
        targets=(0.5, 0.5),
        lump_sum=1_000.0,
        contribution=0.0,
        band=0.05,
        cost_per_side=0.0,
    )

    assert result.months_in_band == 1
    assert result.last_exit_month == 1


def test_returning_to_the_band_is_not_a_permanent_exit():
    # Out of band in month 0, back on target in month 1. Nothing permanent
    # happened, so there is no exit month to report.
    result = simulate_contributions(
        returns=[(1.0, 0.0), (0.0, 1.0)],
        targets=(0.5, 0.5),
        lump_sum=1_000.0,
        contribution=0.0,
        band=0.05,
        cost_per_side=0.0,
    )

    assert result.last_exit_month is None


def test_a_sale_is_forced_when_the_band_cannot_be_held():
    # No contributions. A doubles to 1000/500, which is out of band, so the
    # alternative policy sells down to 750/750. Month 2 is flat and needs
    # nothing. One forced sale, which is one taxable event.
    from kestrel.allocation.portfolio import simulate_forced_sales

    assert simulate_forced_sales(
        returns=[(1.0, 0.0), (0.0, 0.0)],
        targets=(0.5, 0.5),
        lump_sum=1_000.0,
        contribution=0.0,
        band=0.05,
        cost_per_side=0.0,
    ) == 1


def test_a_big_enough_contribution_averts_the_sale():
    # Identical drift, but a 500 contribution restores 1000/1000 on its own.
    # Nothing is sold, so nothing is taxed. This is the whole Q3 claim.
    from kestrel.allocation.portfolio import simulate_forced_sales

    assert simulate_forced_sales(
        returns=[(1.0, 0.0)],
        targets=(0.5, 0.5),
        lump_sum=1_000.0,
        contribution=500.0,
        band=0.05,
        cost_per_side=0.0,
    ) == 0
