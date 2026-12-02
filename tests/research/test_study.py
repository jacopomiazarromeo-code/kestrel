import datetime as dt

import numpy as np

from kestrel.research.models import SEEDS
from kestrel.research.study import (
    OOS_END_MS, OOS_START_MS, HALF_SPLIT_MS, evaluate_strategy, oos_probabilities, passes,
)

H4 = 4 * 3600 * 1000
TINY = {"logistic": [{"C": 1.0}]}


def ms(y, m, d):
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


def make_series(n_years=3, autocorr=0.0, seed=0):
    ts = np.arange(ms(2018, 1, 1), ms(2018 + n_years, 1, 1), H4)
    rng = np.random.default_rng(seed)
    r = np.zeros(len(ts))
    for t in range(1, len(ts)):
        r[t] = autocorr * r[t - 1] + rng.normal(0, 0.01)
    close = 100 * np.exp(np.cumsum(r))
    volume = rng.uniform(50, 150, len(ts))
    return ts, close, volume


def test_preregistered_period_constants():
    assert OOS_START_MS == ms(2020, 1, 1)
    assert HALF_SPLIT_MS == ms(2023, 7, 1)
    assert OOS_END_MS == ms(2026, 12, 1)


def test_probabilities_exist_only_in_the_out_of_sample_period():
    ts, close, vol = make_series()
    p = oos_probabilities(ts, close, vol, "logistic", TINY, SEEDS[:1], oos_start=ms(2020, 1, 1), oos_end=ms(2021, 1, 1))
    assert np.isnan(p[ts < ms(2020, 1, 1)]).all()
    assert not np.isnan(p[(ts >= ms(2020, 1, 1)) & (ts < ms(2021, 1, 1))]).any()
    assert np.isnan(p[ts >= ms(2021, 1, 1)]).all()


def test_first_quarter_predictions_ignore_everything_after_it():
    ts, close, vol = make_series(seed=1)
    a = oos_probabilities(ts, close, vol, "logistic", TINY, SEEDS[:1], ms(2020, 1, 1), ms(2021, 1, 1))
    close2, vol2 = close.copy(), vol.copy()
    later = ts >= ms(2020, 4, 1)
    close2[later] *= 5.0
    vol2[later] *= 7.0
    b = oos_probabilities(ts, close2, vol2, "logistic", TINY, SEEDS[:1], ms(2020, 1, 1), ms(2021, 1, 1))
    q1 = (ts >= ms(2020, 1, 1)) & (ts < ms(2020, 4, 1))
    np.testing.assert_array_equal(a[q1], b[q1])


def test_pure_noise_is_not_found_to_have_an_edge():
    ts, close, vol = make_series(autocorr=0.0, seed=2)
    p = oos_probabilities(ts, close, vol, "logistic", TINY, SEEDS[:1], ms(2020, 1, 1), ms(2021, 1, 1))
    res = evaluate_strategy(ts, close, p, delta=0.0, cost=0.002, oos_start=ms(2020, 1, 1),
                            oos_end=ms(2021, 1, 1), half_split=ms(2020, 7, 1), n_shifts=100, n_boot=100)
    assert 0.46 < res["hit_rate"] < 0.54
    assert res["null_p"] > 0.05


def test_a_planted_signal_is_detected():
    ts, close, vol = make_series(autocorr=0.5, seed=3)
    p = oos_probabilities(ts, close, vol, "logistic", TINY, SEEDS[:1], ms(2020, 1, 1), ms(2021, 1, 1))
    res = evaluate_strategy(ts, close, p, delta=0.0, cost=0.0, oos_start=ms(2020, 1, 1),
                            oos_end=ms(2021, 1, 1), half_split=ms(2020, 7, 1), n_shifts=100, n_boot=100)
    assert res["hit_rate"] > 0.58
    assert res["null_p"] < 0.05


def test_pass_bar_needs_every_criterion():
    ok = dict(margin_h1=0.2, margin_h2=0.15, null_p=0.01, dsr=0.97)
    assert passes(**ok)
    assert not passes(**{**ok, "margin_h1": 0.05})
    assert not passes(**{**ok, "margin_h2": 0.099})
    assert not passes(**{**ok, "null_p": 0.05})
    assert not passes(**{**ok, "dsr": 0.94})
    assert passes(**{**ok, "margin_h2": 0.10})


def _result(model, sr):
    return {"model": model, "sr_per_period": sr, "n_obs": 5000, "skew": 0.0, "kurt": 3.0}


def test_dsr_uses_every_reported_strategy_and_the_strict_version_is_stricter():
    from kestrel.research.study import add_dsr
    grids = {"logistic": [1, 2, 3], "gbt": [1, 2, 3, 4], "mlp": [1, 2, 3, 4]}
    rows = [_result("logistic", 0.002), _result("gbt", 0.001), _result("mlp", -0.001),
            _result("logistic", 0.004)]
    add_dsr(rows, grids)
    assert all(0.0 <= r["dsr"] <= 1.0 for r in rows)
    assert all(r["dsr_strict"] <= r["dsr"] for r in rows)
    assert rows[3]["dsr"] > rows[2]["dsr"]  # a higher Sharpe deflates to a higher probability
