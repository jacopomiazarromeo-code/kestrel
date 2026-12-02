import tomllib
from pathlib import Path

import numpy as np

from kestrel.config import StrategyCfg
from kestrel.research.baseline import kestrel_positions
from kestrel.signals import Candle

H = 3600 * 1000
CFG = StrategyCfg(**tomllib.load(open(Path(__file__).parents[2] / "config.toml", "rb"))["strategy"])


def candles(closes, step=H):
    return [Candle(i * step, c, c * 1.002, c * 0.998, c, 10.0) for i, c in enumerate(closes)]


def to_4h(c1):
    out = []
    for i in range(0, len(c1) - 3, 4):
        w = c1[i:i + 4]
        out.append(Candle(w[0].ts, w[0].open, max(x.high for x in w), min(x.low for x in w), w[-1].close, sum(x.volume for x in w)))
    return out


def series(n, seed=0, drift=0.0004):
    rng = np.random.default_rng(seed)
    return 100 * np.exp(np.cumsum(rng.normal(drift, 0.006, n)))


def test_positions_are_zero_or_one_and_aligned_to_hourly_candles():
    c1 = candles(series(1500))
    pos = kestrel_positions(c1, to_4h(c1), CFG)
    assert pos.shape == (1500,) and set(np.unique(pos)) <= {0, 1}
    assert pos[:60].sum() == 0  # warm-up: never trades before enough history


def test_a_noisy_uptrend_gets_the_rule_long_at_some_point():
    # A perfectly smooth climb never qualifies: the RSI cap forbids buying a vertical move.
    rng = np.random.default_rng(1)
    c1 = candles(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.006, 3000))))
    pos = kestrel_positions(c1, to_4h(c1), CFG)
    assert pos.sum() > 100


def test_decision_at_hour_i_ignores_candles_after_i():
    closes = series(1500, seed=2)
    c1 = candles(closes)
    a = kestrel_positions(c1, to_4h(c1), CFG)
    c2 = candles(np.concatenate([closes[:1000], closes[1000:] * 0.3]))
    b = kestrel_positions(c2, to_4h(c2), CFG)
    np.testing.assert_array_equal(a[:1000], b[:1000])
