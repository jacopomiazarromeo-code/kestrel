import numpy as np

from kestrel.research.models import GRIDS, SEEDS, fit_predict

TINY = {
    "logistic": [{"C": 1.0}],
    "gbt": [{"max_depth": 2, "n_estimators": 20}],
    "mlp": [{"hidden": (4,), "alpha": 0.01}],
}


def planted(n, seed):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, 3))
    y = (X[:, 0] + 0.3 * rng.normal(size=n) > 0).astype(int)
    return X, y


def test_default_grids_match_the_preregistration():
    assert GRIDS["logistic"] == [{"C": 0.01}, {"C": 0.1}, {"C": 1.0}]
    assert {(g["max_depth"], g["n_estimators"]) for g in GRIDS["gbt"]} == {(2, 100), (2, 300), (3, 100), (3, 300)}
    assert all(g["learning_rate"] == 0.05 for g in GRIDS["gbt"])
    assert {(g["hidden"], g["alpha"]) for g in GRIDS["mlp"]} == {
        ((16,), 0.001), ((16,), 0.01), ((32, 16), 0.001), ((32, 16), 0.01)}
    assert SEEDS == [20261201, 20261202, 20261203, 20261204, 20261205]


def test_every_model_learns_a_planted_signal():
    X, y = planted(1500, 1)
    Xt, yt = planted(500, 2)
    for name in TINY:
        p = fit_predict(name, X, y, Xt, TINY, seeds=SEEDS[:2])
        assert p.shape == (500,) and ((p > 0) & (p < 1)).all()
        assert ((p > 0.5) == yt).mean() > 0.8, name


def test_fit_is_deterministic_for_fixed_seeds():
    X, y = planted(600, 3)
    Xt, _ = planted(100, 4)
    for name in TINY:
        a = fit_predict(name, X, y, Xt, TINY, seeds=SEEDS[:2])
        b = fit_predict(name, X, y, Xt, TINY, seeds=SEEDS[:2])
        np.testing.assert_array_equal(a, b)


def test_standardisation_uses_training_rows_only():
    X, y = planted(600, 5)
    Xt, _ = planted(50, 6)
    a = fit_predict("logistic", X, y, Xt, TINY)
    far = Xt.copy(); far[0] = 1e6  # a wild test row must not move the others
    b = fit_predict("logistic", X, y, far, TINY)
    np.testing.assert_array_equal(a[1:], b[1:])
