import math

import numpy as np

from kestrel.research.backtest_ml import net_returns, simple_returns, trade_count

RT = 0.002  # 0.2% round trip -> 0.1% per side


def log_r(simple):
    return np.log1p(np.array(simple))


def test_flat_position_earns_and_pays_nothing():
    r = net_returns(np.array([0, 0, 0]), log_r([0.01, -0.02, 0.03]), RT)
    np.testing.assert_allclose(r, [0, 0, 0])


def test_entering_pays_one_side_cost_on_the_entry_bar():
    r = net_returns(np.array([1, 1]), log_r([0.01, 0.02]), RT)
    assert math.isclose(r[0], (1 - 0.001) * 1.01 - 1)
    assert math.isclose(r[1], 0.02)


def test_exiting_pays_one_side_cost_on_the_exit_bar():
    r = net_returns(np.array([1, 0]), log_r([0.0, 0.05]), RT)
    assert math.isclose(r[1], -0.001)


def test_full_round_trip_on_a_flat_price_costs_two_tenths_of_a_percent():
    r = net_returns(np.array([1, 0, 0]), log_r([0.0, 0.0, 0.0]), RT)
    assert math.isclose(np.prod(1 + r) - 1, (1 - 0.001) ** 2 - 1)


def test_zero_cost_is_just_position_times_return():
    r = net_returns(np.array([1, 0, 1]), log_r([0.01, 0.5, 0.02]), 0.0)
    np.testing.assert_allclose(r, [0.01, 0.0, 0.02])


def test_last_bar_without_a_forward_return_is_dropped_from_trading():
    r = net_returns(np.array([1, 1, 1]), np.array([np.log(1.01), np.log(1.02), np.nan]), 0.0)
    np.testing.assert_allclose(r, [0.01, 0.02, 0.0])


def test_trade_count_counts_entries():
    assert trade_count(np.array([0, 1, 1, 0, 1, 0])) == 2
    assert trade_count(np.array([1, 1, 1])) == 1
    assert trade_count(np.array([0, 0])) == 0


def test_simple_returns_converts_log_returns():
    np.testing.assert_allclose(simple_returns(log_r([0.1, -0.1])), [0.1, -0.1])
