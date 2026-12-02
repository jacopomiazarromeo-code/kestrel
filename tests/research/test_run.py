import datetime as dt
import functools

import numpy as np

from kestrel.research.run import run_study, to_markdown

H = 3600 * 1000
TINY = {"logistic": [{"C": 1.0}]}


def ms(y, m, d):
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


def hourly_rows(seed, n_years=3):
    rng = np.random.default_rng(seed)
    ts = np.arange(ms(2018, 1, 1), ms(2018 + n_years, 1, 1), H)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, len(ts))))
    return [[int(t), c, c * 1.001, c * 0.999, c, 10.0] for t, c in zip(ts, close)]


@functools.cache
def small_run():
    return run_study(
        {"BTC/USD": hourly_rows(1), "ETH/USD": hourly_rows(2)},
        grids=TINY, seeds=[1], models=["logistic"],
        oos_start=ms(2020, 1, 1), oos_end=ms(2021, 1, 1), half_split=ms(2020, 7, 1),
        n_shifts=30, n_boot=30)


def test_every_asset_model_delta_combination_is_reported_once():
    res = small_run()
    keys = {(r["asset"], r["model"], r["delta"]) for r in res["strategies"]}
    assert keys == {(a, "logistic", d) for a in ("BTC/USD", "ETH/USD") for d in (0.0, 0.05)}
    assert res["n_trials"] == 4


def test_each_strategy_carries_the_pass_bar_cost_sensitivity_and_regimes():
    r = small_run()["strategies"][0]
    for k in ("passed", "dsr", "dsr_strict", "null_p", "margin_h1", "margin_h2",
              "break_even_cost", "cost_sensitivity", "regimes"):
        assert k in r
    assert set(r["cost_sensitivity"]) == {"0.001", "0.002", "0.004"}
    assert set(r["regimes"]) <= {"bull", "bear", "sideways"}


def test_baselines_buy_and_hold_cash_and_kestrel_are_reported_per_asset():
    res = small_run()
    assert set(res["baselines"]) == {"BTC/USD", "ETH/USD"}
    b = res["baselines"]["BTC/USD"]
    assert set(b) == {"buy_and_hold", "cash", "kestrel_rule"}
    assert b["cash"]["total_return"] == 0.0


def test_markdown_report_lists_every_strategy_and_says_how_many_passed():
    text = to_markdown(small_run())
    assert text.count("logistic") >= 4
    assert "passed" in text.lower()
