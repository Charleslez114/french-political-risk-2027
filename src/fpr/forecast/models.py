"""Forecasting models for the weekly OAT-Bund spread.

Every model follows the same interface::

    model.fit(panel)                     # weekly panel up to the forecast origin
    model.predict(h, quantiles) -> array # quantiles of the spread level at t+h

``panel`` is the weekly frame built by ``fpr.analysis.stage1.weekly_panel``
(columns ``spread_bp``, ``d_spread``, ``d_poll``, ``d_bund_bp``, ``d_it_de`` ...).
Models only ever see data up to the origin, so walk-forward evaluation has
no look-ahead.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from fpr.forecast import QUANTILES

RNG = np.random.default_rng(42)
N_SIM = 2000


def _clean(panel: pd.DataFrame) -> pd.Series:
    return panel["spread_bp"].dropna()


class RandomWalk:
    """Benchmark: tomorrow = today. Uncertainty from past h-week changes."""
    name = "random_walk"

    def __init__(self, window: int = 156):
        self.window = window

    def fit(self, panel):
        self.y = _clean(panel).iloc[-self.window - 13:]
        return self

    def predict(self, h, quantiles=QUANTILES):
        changes = (self.y.shift(-h) - self.y).dropna()
        return self.y.iloc[-1] + np.quantile(changes, quantiles)


class HistoricalMean:
    """Benchmark: the spread reverts to its recent average."""
    name = "historical_mean"

    def __init__(self, window: int = 156):
        self.window = window

    def fit(self, panel):
        self.y = _clean(panel).iloc[-self.window:]
        return self

    def predict(self, h, quantiles=QUANTILES):
        return np.quantile(self.y, quantiles)


class AR1:
    """Benchmark: AR(1) on the level, residual bootstrap."""
    name = "ar1"

    def __init__(self, window: int = 260):
        self.window = window

    def fit(self, panel):
        y = _clean(panel).iloc[-self.window:].to_numpy()
        X = np.column_stack([np.ones(len(y) - 1), y[:-1]])
        self.beta, *_ = np.linalg.lstsq(X, y[1:], rcond=None)
        self.resid = y[1:] - X @ self.beta
        self.last = y[-1]
        return self

    def predict(self, h, quantiles=QUANTILES):
        c, phi = self.beta
        x = np.full(N_SIM, self.last)
        for _ in range(h):
            x = c + phi * x + RNG.choice(self.resid, N_SIM)
        return np.quantile(x, quantiles)


class ArimaGarch:
    """AR(1) mean on weekly changes with GARCH(1,1) Student-t volatility."""
    name = "arima_garch"

    def __init__(self, window: int = 400):
        self.window = window

    def fit(self, panel):
        from arch import arch_model
        y = _clean(panel)
        self.last = y.iloc[-1]
        dy = y.diff().dropna().iloc[-self.window:]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.res = arch_model(dy, mean="AR", lags=1, vol="GARCH", p=1, q=1, dist="t",
                                  rescale=False).fit(disp="off")
        return self

    def predict(self, h, quantiles=QUANTILES):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            f = self.res.forecast(horizon=h, method="simulation", simulations=N_SIM, reindex=False)
        paths = f.simulations.values[-1]          # (sims, h) simulated weekly changes
        return self.last + np.quantile(paths.sum(axis=1), quantiles)


class BayesianVAR:
    """VAR(p) on weekly changes with a Minnesota prior (posterior mean),
    simulated with bootstrapped residual vectors.

    Prior: coefficients centred on 0 (changes are close to white noise),
    standard deviation lambda / l for own lag l and lambda * theta * s_i /
    (l * s_j) for cross lags.
    """
    name = "bvar"
    cols = ("d_spread", "d_poll", "d_bund_bp", "d_it_de")

    def __init__(self, p: int = 4, lam: float = 0.2, theta: float = 0.5, window: int = 400):
        self.p, self.lam, self.theta, self.window = p, lam, theta, window

    def fit(self, panel):
        d = panel[list(self.cols)].copy()
        d["d_poll"] = d["d_poll"].fillna(0.0)  # no poll news outside campaigns
        d = d.dropna().iloc[-self.window:]
        self.last = _clean(panel).iloc[-1]
        Y = d.to_numpy()
        T, k = Y.shape
        p = self.p
        X = np.column_stack([np.ones(T - p)] + [Y[p - l:T - l] for l in range(1, p + 1)])
        Yt = Y[p:]
        s = Y.std(axis=0, ddof=1)
        B = np.zeros((1 + k * p, k))
        for i in range(k):
            prior_var = np.empty(1 + k * p)
            prior_var[0] = 1e6
            for l in range(1, p + 1):
                for j in range(k):
                    sd = self.lam / l if i == j else self.lam * self.theta * s[i] / (l * s[j])
                    prior_var[1 + (l - 1) * k + j] = sd**2
            sig2 = np.var(Yt[:, i] - X @ np.linalg.lstsq(X, Yt[:, i], rcond=None)[0], ddof=1)
            A = X.T @ X / sig2 + np.diag(1 / prior_var)
            B[:, i] = np.linalg.solve(A, X.T @ Yt[:, i] / sig2)
        self.B, self.k = B, k
        self.resid = Yt - X @ B
        self.hist = Y[-p:]
        return self

    def predict(self, h, quantiles=QUANTILES):
        p = self.p
        hist = np.repeat(self.hist[None, :, :], N_SIM, axis=0)  # (sims, p, k)
        total = np.zeros(N_SIM)
        for _ in range(h):
            x = np.concatenate([np.ones((N_SIM, 1))] + [hist[:, -l, :] for l in range(1, p + 1)], axis=1)
            shock = self.resid[RNG.integers(0, len(self.resid), N_SIM)]
            new = x @ self.B + shock
            total += new[:, 0]
            hist = np.concatenate([hist[:, 1:, :], new[:, None, :]], axis=1)
        return self.last + np.quantile(total, quantiles)


class QuantileBoosting:
    """Direct h-step quantile forecasts with gradient boosting on political,
    attention and rates features."""
    name = "quantile_gbm"

    def __init__(self, n_estimators: int = 150, max_depth: int = 2):
        self.n_estimators, self.max_depth = n_estimators, max_depth

    @staticmethod
    def features(panel: pd.DataFrame) -> pd.DataFrame:
        f = pd.DataFrame(index=panel.index)
        y = panel["spread_bp"]
        f["d1"] = y.diff()
        f["d4"] = y.diff(4)
        f["dev52"] = y - y.rolling(52, min_periods=26).mean()
        f["vol13"] = y.diff().rolling(13, min_periods=8).std()
        f["d_poll4"] = panel["d_poll"].fillna(0).rolling(4).sum()
        f["d_bund4"] = panel["d_bund_bp"].rolling(4).sum()
        f["d_it4"] = panel["d_it_de"].rolling(4).sum()
        for c in ("d_log_views_fr_anti_system", "d_log_views_en_anti_system"):
            if c in panel:
                f[c] = panel[c].fillna(0)
        return f

    def fit(self, panel):
        self.panel = panel[panel["spread_bp"].notna()]
        self.models = {}
        return self

    def predict(self, h, quantiles=QUANTILES):
        from sklearn.ensemble import GradientBoostingRegressor
        f = self.features(self.panel)
        target = self.panel["spread_bp"].shift(-h) - self.panel["spread_bp"]
        train = f.assign(target=target).dropna()
        x_now = f.iloc[[-1]].fillna(0)
        preds = []
        for q in quantiles:
            m = GradientBoostingRegressor(loss="quantile", alpha=q, n_estimators=self.n_estimators,
                                          max_depth=self.max_depth, learning_rate=0.05, subsample=0.8,
                                          random_state=0)
            m.fit(train.drop(columns="target"), train["target"])
            preds.append(m.predict(x_now)[0])
        return self.panel["spread_bp"].iloc[-1] + np.sort(preds)  # sort: no quantile crossing


def all_models():
    return [RandomWalk(), HistoricalMean(), AR1(), ArimaGarch(), BayesianVAR(), QuantileBoosting()]
