import math

import numpy as np

from kestrel.research.features import FEATURE_NAMES, build_features, forward_log_returns


def _walk(n, seed=1):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    volume = rng.uniform(50, 150, n)
    return close, volume


def col(name):
    return FEATURE_NAMES.index(name)


def test_one_bar_return_is_log_ratio_of_closes():
    close, volume = _walk(300)
    x = build_features(close, volume)
    t = 250
    assert math.isclose(x[t, col("ret_1")], math.log(close[t] / close[t - 1]))
    assert math.isclose(x[t, col("ret_24")], math.log(close[t] / close[t - 24]))


def test_features_at_t_ignore_prices_after_t():
    close, volume = _walk(400)
    t = 300
    base = build_features(close, volume)
    close2, volume2 = close.copy(), volume.copy()
    close2[t + 1:] *= 3.7
    volume2[t + 1:] *= 9.0
    changed = build_features(close2, volume2)
    np.testing.assert_array_equal(base[: t + 1], changed[: t + 1])


def test_rows_are_nan_until_the_200_bar_ema_exists():
    close, volume = _walk(400)
    x = build_features(close, volume)
    complete = ~np.isnan(x).any(axis=1)
    assert not complete[:199].any()
    assert complete[199:].all()


def test_flat_market_gives_neutral_features():
    close = np.full(300, 100.0)
    volume = np.full(300, 10.0)
    x = build_features(close, volume)[250]
    assert x[col("ret_1")] == 0.0
    assert x[col("vol_6")] == 0.0
    assert x[col("rsi_14")] == 50.0
    assert abs(x[col("ema20_dist")]) < 1e-12
    assert abs(x[col("ema50_over_200")]) < 1e-12
    assert x[col("volume_ratio_24")] == 0.0


def test_forward_return_is_next_bar_and_last_is_nan():
    close = np.array([100.0, 110.0, 99.0])
    fwd = forward_log_returns(close)
    assert math.isclose(fwd[0], math.log(1.1))
    assert math.isclose(fwd[1], math.log(99 / 110))
    assert math.isnan(fwd[2])
