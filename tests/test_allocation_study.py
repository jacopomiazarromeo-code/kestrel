"""The sweep is pre-registered, so a test guards the grid.

`docs/allocation-q3-preregistration.md` promises 3 allocations x 7 contribution
ratios, all 21 reported and none dropped. This test is what stops a
combination quietly disappearing because it was inconvenient.
"""
from kestrel.allocation.study import ALLOCATIONS, CONTRIBUTION_RATIOS, sweep


def test_the_grid_is_the_one_that_was_pre_registered():
    assert ALLOCATIONS == (0.4, 0.6, 0.8)
    assert CONTRIBUTION_RATIOS == (0.0, 0.0025, 0.005, 0.01, 0.02, 0.03, 0.05)


def test_every_combination_is_reported():
    # Two months of flat returns is enough: this asserts the shape of the
    # report, not its numbers.
    rows = sweep(returns=[(0.0, 0.0), (0.0, 0.0)], months=["2020-02", "2020-03"])

    assert len(rows) == len(ALLOCATIONS) * len(CONTRIBUTION_RATIOS) == 21
    assert {(r.equity, r.ratio) for r in rows} == {
        (e, c) for e in ALLOCATIONS for c in CONTRIBUTION_RATIOS
    }
