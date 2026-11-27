"""Dynamic Nelson-Siegel model of the French yield curve (Diebold & Li, 2006).

    y(tau) = b1 + b2 * (1 - e^{-l tau}) / (l tau) + b3 * ((1 - e^{-l tau}) / (l tau) - e^{-l tau})

* b1 = level, b2 = slope (short minus long), b3 = curvature.
* l is fixed (Diebold-Li value 0.0609 per month = 0.7308 per year), so the
  factors are cross-sectional OLS estimates at each date.
* Each factor follows an AR(1); forecasts of the factors give forecasts of
  the whole curve.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

LAMBDA_PER_YEAR = 0.0609 * 12


def loadings(maturities, lam: float = LAMBDA_PER_YEAR) -> np.ndarray:
    tau = np.asarray(maturities, float)
    x = lam * tau
    slope = (1 - np.exp(-x)) / x
    curv = slope - np.exp(-x)
    return np.column_stack([np.ones_like(tau), slope, curv])


def fit_factors(curve: pd.DataFrame, lam: float = LAMBDA_PER_YEAR) -> pd.DataFrame:
    """``curve``: wide frame (dates x maturities in years). Returns level, slope,
    curvature and the fit RMSE in basis points per date."""
    mats = np.asarray(curve.columns, float)
    L = loadings(mats, lam)
    pinv = np.linalg.pinv(L)
    Y = curve.to_numpy(float)
    ok = ~np.isnan(Y).any(axis=1)
    B = np.full((len(Y), 3), np.nan)
    B[ok] = (pinv @ Y[ok].T).T
    fitted = B @ L.T
    rmse = np.sqrt(np.nanmean((fitted - Y) ** 2, axis=1)) * 100
    return pd.DataFrame({"level": B[:, 0], "slope": B[:, 1], "curvature": B[:, 2], "rmse_bp": rmse},
                        index=curve.index).dropna()


class DynamicNelsonSiegel:
    name = "dynamic_nelson_siegel"

    def __init__(self, maturities, lam: float = LAMBDA_PER_YEAR, window: int = 260):
        self.maturities, self.lam, self.window = list(maturities), lam, window

    def fit(self, curve: pd.DataFrame):
        f = fit_factors(curve[self.maturities], self.lam).iloc[-self.window:]
        self.last = f[["level", "slope", "curvature"]].iloc[-1].to_numpy()
        self.ar = []
        for c in ("level", "slope", "curvature"):
            x = f[c].to_numpy()
            X = np.column_stack([np.ones(len(x) - 1), x[:-1]])
            beta, *_ = np.linalg.lstsq(X, x[1:], rcond=None)
            self.ar.append(beta)
        return self

    def forecast_factors(self, h: int) -> np.ndarray:
        out = self.last.copy()
        for _ in range(h):
            out = np.array([c + phi * v for (c, phi), v in zip(self.ar, out)])
        return out

    def forecast_curve(self, h: int, maturities=None) -> np.ndarray:
        mats = maturities or self.maturities
        return loadings(mats, self.lam) @ self.forecast_factors(h)


def evaluate_10y(curve: pd.DataFrame, horizons=(4, 13), start: str = "2019-01-04", step: int = 4) -> pd.DataFrame:
    """Walk-forward RMSE of DNS vs random walk for the 10-year yield (weekly)."""
    rows = []
    idx = curve.index[curve.index >= start][::step]
    for t in idx:
        hist = curve.loc[:t]
        try:
            m = DynamicNelsonSiegel(curve.columns).fit(hist)
        except Exception:
            continue
        for h in horizons:
            pos = curve.index.get_loc(t) + h
            if pos >= len(curve):
                continue
            real = curve[10].iloc[pos]
            dns = m.forecast_curve(h, [10])[0]
            rw = curve[10].loc[t]
            rows.append({"origin": t, "h": h, "realized": real, "dns": dns, "rw": rw})
    return pd.DataFrame(rows)
