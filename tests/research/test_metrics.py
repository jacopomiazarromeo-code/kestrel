import math

import numpy as np

from kestrel.research.backtest_ml import net_returns
from kestrel.research.metrics import (
    block_bootstrap_sharpe_diff, circular_shift_pvalue, deflated_sharpe_prob,
    expected_max_sharpe, max_drawdown, sharpe, total_return,
)


def test_sharpe_matches_hand_calculation():
    # mean 0.01, sample std sqrt(4*0.0001/3)
    assert math.isclose(sharpe(np.array([0.02, 0.0, 0.02, 0.0]), 1), 0.01 / math.sqrt(4e-4 / 3))


def test_sharpe_annualises_with_sqrt_of_periods():
    r = np.array([0.02, 0.0, 0.02, 0.0])
    assert math.isclose(sharpe(r, 2190), sharpe(r, 1) * math.sqrt(2190))


def test_sharpe_of_constant_series_is_zero_not_a_division_error():
    assert sharpe(np.array([0.0, 0.0, 0.0]), 2190) == 0.0


def test_total_return_compounds():
    assert math.isclose(total_return(np.array([0.1, -0.1])), 1.1 * 0.9 - 1)


def test_max_drawdown_is_worst_peak_to_trough():
    assert math.isclose(max_drawdown(np.array([0.1, -0.2, 0.1])), 0.88 / 1.1 - 1)


def test_probabilistic_sharpe_with_no_selection_matches_closed_form():
    # N=1, normal returns: Phi(sr*sqrt(T-1)/sqrt(1+sr^2/2)) = Phi(0.9975) ~ 0.8407
    p = deflated_sharpe_prob(sr=0.1, n_trials=1, sr_var=0.0, n_obs=101, skew=0.0, kurt=3.0)
    assert math.isclose(p, 0.8407, abs_tol=1e-3)


def test_zero_sharpe_with_no_selection_is_a_coin_flip():
    assert math.isclose(
        deflated_sharpe_prob(sr=0.0, n_trials=1, sr_var=0.0, n_obs=500, skew=0, kurt=3), 0.5)


def test_expected_max_sharpe_for_twelve_trials_matches_hand_value():
    assert math.isclose(expected_max_sharpe(12, 0.0004), 0.03328, abs_tol=5e-4)


def test_more_trials_lower_the_deflated_probability():
    kw = dict(sr=0.05, sr_var=0.0004, n_obs=1000, skew=0.0, kurt=3.0)
    assert deflated_sharpe_prob(n_trials=100, **kw) < deflated_sharpe_prob(n_trials=2, **kw)


def test_shifted_null_keeps_exposure_and_the_perfect_foresight_series_is_extreme():
    rng = np.random.default_rng(3)
    fwd = rng.normal(0, 0.01, 400)
    pos = (fwd > 0).astype(int)  # sees the future: should beat nearly every shift
    p = circular_shift_pvalue(pos, fwd, 0.0, n_shifts=200, seed=1, periods_per_year=2190)
    assert p == 1 / 201


def test_a_position_series_with_no_edge_is_not_extreme():
    rng = np.random.default_rng(4)
    fwd = rng.normal(0, 0.01, 600)
    pos = (rng.random(600) > 0.5).astype(int)
    p = circular_shift_pvalue(pos, fwd, 0.0, n_shifts=200, seed=1, periods_per_year=2190)
    assert p > 0.05


def test_null_is_reproducible_for_a_fixed_seed():
    rng = np.random.default_rng(5)
    fwd = rng.normal(0, 0.01, 300)
    pos = (rng.random(300) > 0.5).astype(int)
    a = circular_shift_pvalue(pos, fwd, 0.002, 100, 7, 2190)
    b = circular_shift_pvalue(pos, fwd, 0.002, 100, 7, 2190)
    assert a == b


def test_bootstrap_of_identical_series_gives_a_zero_width_interval_at_zero():
    r = np.random.default_rng(6).normal(0, 0.01, 300)
    lo, hi = block_bootstrap_sharpe_diff(r, r.copy(), block=10, n_resamples=100, seed=1, periods_per_year=2190)
    assert lo == 0.0 and hi == 0.0


def test_bootstrap_interval_is_ordered_and_reproducible():
    rng = np.random.default_rng(7)
    a, b = rng.normal(0.001, 0.01, 400), rng.normal(0.0, 0.01, 400)
    one = block_bootstrap_sharpe_diff(a, b, 10, 200, 1, 2190)
    two = block_bootstrap_sharpe_diff(a, b, 10, 200, 1, 2190)
    assert one == two and one[0] <= one[1]


def test_break_even_cost_is_where_net_sharpe_hits_zero():
    from kestrel.research.metrics import break_even_cost
    rng = np.random.default_rng(8)
    fwd = rng.normal(0.0, 0.01, 2000)
    pos = (fwd + rng.normal(0, 0.01, 2000) > 0).astype(int)   # a noisy, genuinely informed signal
    c = break_even_cost(pos, fwd, 2190)
    assert c is not None and c > 0
    assert abs(sharpe(net_returns(pos, fwd, c), 2190)) < 0.01
    assert sharpe(net_returns(pos, fwd, c * 0.5), 2190) > 0


def test_break_even_cost_is_zero_when_there_is_no_gross_edge():
    from kestrel.research.metrics import break_even_cost
    fwd = np.array([0.01, -0.02] * 500)
    pos = np.array([0, 1] * 500)   # always long the down bars
    assert break_even_cost(pos, fwd, 2190) == 0.0
