"""The three decision models and their pre-registered grids (sections 5, 6).

fit_predict sees training rows and the test features, never test labels.
Hyperparameters are chosen by log-loss on the last 20% (in time) of the training
rows, then the winner is refit on all training rows and probabilities are
averaged over the seeds.
"""
from __future__ import annotations
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler

from kestrel.research.walkforward import validation_split

SEEDS = [20261201 + i for i in range(5)]

GRIDS = {
    "logistic": [{"C": c} for c in (0.01, 0.1, 1.0)],
    "gbt": [{"max_depth": d, "n_estimators": n, "learning_rate": 0.05}
            for d in (2, 3) for n in (100, 300)],
    "mlp": [{"hidden": h, "alpha": a} for h in ((16,), (32, 16)) for a in (0.001, 0.01)],
}


def _make(name: str, params: dict, seed: int):
    if name == "logistic":
        return LogisticRegression(C=params["C"], l1_ratio=0, solver="lbfgs", max_iter=1000)
    if name == "gbt":
        return GradientBoostingClassifier(
            max_depth=params["max_depth"], n_estimators=params["n_estimators"],
            learning_rate=params.get("learning_rate", 0.05), subsample=0.8, random_state=seed)
    if name == "mlp":
        return MLPClassifier(hidden_layer_sizes=params["hidden"], alpha=params["alpha"],
                             max_iter=300, random_state=seed)
    raise ValueError(f"unknown model {name}")


def _fit(name, params, seed, X, y):
    scaler = StandardScaler().fit(X)
    model = _make(name, params, seed).fit(scaler.transform(X), y)
    return scaler, model


def _prob(scaler, model, X):
    return model.predict_proba(scaler.transform(X))[:, 1]


def select_params(name: str, X: np.ndarray, y: np.ndarray, grid, seed: int) -> dict:
    if len(grid) == 1:
        return grid[0]
    fit_idx, val_idx = validation_split(np.arange(len(X)), 0.2)
    best, best_loss = grid[0], np.inf
    for params in grid:
        scaler, model = _fit(name, params, seed, X[fit_idx], y[fit_idx])
        p = np.clip(_prob(scaler, model, X[val_idx]), 1e-6, 1 - 1e-6)
        loss = log_loss(y[val_idx], p, labels=[0, 1])
        if loss < best_loss:
            best, best_loss = params, loss
    return best


def fit_predict(name: str, X_train, y_train, X_test, grids=GRIDS, seeds=SEEDS) -> np.ndarray:
    X_train, y_train, X_test = np.asarray(X_train), np.asarray(y_train), np.asarray(X_test)
    params = select_params(name, X_train, y_train, grids[name], seeds[0])
    use = seeds[:1] if name == "logistic" else seeds
    probs = [_prob(*_fit(name, params, s, X_train, y_train), X_test) for s in use]
    return np.mean(probs, axis=0)
