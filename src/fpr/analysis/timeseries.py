"""Time-series econometrics used in Stage 1.

Every function returns plain pandas / dict results so they can be stored in
``reports/results.json`` and shown on the dashboard.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.regression.quantile_regression import QuantReg
from statsmodels.tsa.api import VAR
from statsmodels.tsa.regime_switching.markov_regression import MarkovRegression
from statsmodels.tsa.stattools import adfuller, coint, kpss


def hac_lags(n: int) -> int:
    """Newey-West rule of thumb: floor(4 (n/100)^(2/9))."""
    return max(1, int(np.floor(4 * (n / 100) ** (2 / 9))))


def ols_hac(df: pd.DataFrame, y: str, xs: list[str], lags: int | None = None):
    d = df[[y, *xs]].dropna()
    X = sm.add_constant(d[xs])
    return sm.OLS(d[y], X).fit(cov_type="HAC", cov_kwds={"maxlags": lags or hac_lags(len(d))})


def coef_table(res, names: list[str] | None = None) -> pd.DataFrame:
    names = names or [n for n in res.params.index if n != "const"]
    ci = res.conf_int()
    return pd.DataFrame({
        "coef": res.params[names], "se": res.bse[names], "t": res.tvalues[names],
        "p": res.pvalues[names], "ci_low": ci.loc[names, 0], "ci_high": ci.loc[names, 1],
    })


# ------------------------------------------------------------------ unit roots
def unit_root_table(series: dict[str, pd.Series]) -> pd.DataFrame:
    """ADF (H0: unit root) and KPSS (H0: stationary) on levels and differences."""
    rows = []
    for name, s in series.items():
        s = s.dropna()
        for form, x in (("level", s), ("diff", s.diff().dropna())):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                adf_p = adfuller(x, autolag="AIC")[1]
                kpss_p = kpss(x, regression="c", nlags="auto")[1]
            verdict = "stationary" if adf_p < 0.05 and kpss_p > 0.05 else (
                "unit root" if adf_p > 0.05 and kpss_p < 0.05 else "ambiguous")
            rows.append({"series": name, "form": form, "n": len(x), "adf_p": adf_p, "kpss_p": kpss_p, "verdict": verdict})
    return pd.DataFrame(rows)


# --------------------------------------------------------------- cointegration
def engle_granger_ecm(df: pd.DataFrame, y: str, x: str, controls: tuple[str, ...] = ()) -> dict:
    """Engle-Granger cointegration test, long-run relation and error-correction model.

    Long run:  y_t = alpha + beta x_t + delta' controls_t + u_t   (controls in levels,
               e.g. the Italian spread for euro-area risk)
    ECM:       dy_t = a + b dx_t + c' dcontrols_t + gamma u_{t-1} + e_t
    A negative, significant gamma means deviations from the long-run relation
    are corrected (half-life = ln(0.5) / ln(1 + gamma) periods). Critical
    values of the test account for the number of regressors.
    """
    d = df[[y, x, *controls]].dropna()
    regs = [x, *controls]
    t_stat, p_value, _ = coint(d[y], d[regs])
    lr = sm.OLS(d[y], sm.add_constant(d[regs])).fit()
    lr_hac = sm.OLS(d[y], sm.add_constant(d[regs])).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags(len(d))})
    ec = (d[y] - lr.predict(sm.add_constant(d[regs]))).shift(1).rename("ec_lag")
    dd = d.diff().join(ec).dropna()
    xs = [*regs, "ec_lag"]
    res = ols_hac(dd, y, xs)
    gamma = res.params["ec_lag"]
    half_life = float(np.log(0.5) / np.log(1 + gamma)) if -1 < gamma < 0 else float("nan")
    return {
        "eg_stat": float(t_stat), "eg_p": float(p_value), "cointegrated": bool(p_value < 0.05),
        "long_run": coef_table(lr_hac, regs),
        "long_run_beta": float(lr.params[x]),
        "ecm": coef_table(res, xs), "half_life_periods": half_life, "n": int(res.nobs),
    }


# ---------------------------------------------------------------- rolling beta
def rolling_beta(df: pd.DataFrame, y: str, x: str, window: int = 26, min_x_std: float = 0.0) -> pd.DataFrame:
    """Rolling OLS slope. Windows where ``x`` barely moves (std below
    ``min_x_std``) are dropped: the slope is not identified there."""
    d = df[[y, x]].dropna()
    cov = d[y].rolling(window).cov(d[x])
    var = d[x].rolling(window).var()
    beta = (cov / var).rename("beta")
    resid_var = (d[y].rolling(window).var() - beta**2 * var).clip(lower=0)
    se = np.sqrt(resid_var / (var * (window - 2)))
    out = pd.DataFrame({"beta": beta, "low": beta - 1.96 * se, "high": beta + 1.96 * se})
    out = out[np.sqrt(var) >= min_x_std]
    return out.dropna()


# --------------------------------------------------------------------- Granger
def granger_matrix(df: pd.DataFrame, cols: list[str], maxlags: int = 8) -> tuple[pd.DataFrame, int]:
    """p-values of 'row Granger-causes column' in a VAR with lag order by AIC."""
    d = df[cols].dropna()
    model = VAR(d)
    lag = max(1, model.select_order(maxlags).aic)
    res = model.fit(lag)
    out = pd.DataFrame(np.nan, index=cols, columns=cols)
    for cause in cols:
        for effect in cols:
            if cause != effect:
                out.loc[cause, effect] = res.test_causality(effect, [cause], kind="f").pvalue
    return out, int(lag)


# ---------------------------------------------------------- local projections
def local_projections(
    df: pd.DataFrame, y: str, shock: str, horizons: int = 8,
    controls: tuple[str, ...] = (), lags: int = 2, cumulative: bool = True,
) -> pd.DataFrame:
    """Jorda (2005) local projections of ``y`` on a ``shock``.

    For each horizon h: y_{t+h} - y_{t-1} = a_h + b_h shock_t + lags + controls + e.
    ``y`` is a level (e.g. the spread), ``shock`` a change (e.g. the weekly
    change in the poll index). Returns b_h with HAC 95% intervals.
    """
    d = df[[y, shock, *controls]].copy()
    rows = []
    base = d[y].shift(1)
    for h in range(horizons + 1):
        dep = (d[y].shift(-h) - base) if cumulative else d[y].shift(-h).diff()
        X = pd.DataFrame({shock: d[shock]})
        for k in range(1, lags + 1):
            X[f"dy_lag{k}"] = d[y].diff().shift(k)
            X[f"shock_lag{k}"] = d[shock].shift(k)
        for c in controls:
            X[c] = d[c]
        data = X.assign(dep=dep).dropna()
        res = sm.OLS(data["dep"], sm.add_constant(data.drop(columns="dep"))).fit(
            cov_type="HAC", cov_kwds={"maxlags": h + 1})
        rows.append({"h": h, "coef": res.params[shock], "se": res.bse[shock],
                     "low": res.params[shock] - 1.96 * res.bse[shock],
                     "high": res.params[shock] + 1.96 * res.bse[shock],
                     "p": res.pvalues[shock], "n": int(res.nobs)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- quantiles
def quantile_regression(df: pd.DataFrame, y: str, xs: list[str],
                        quantiles=(0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)) -> pd.DataFrame:
    """Coefficient of each regressor across quantiles of ``y``."""
    d = df[[y, *xs]].dropna()
    X = sm.add_constant(d[xs])
    rows = []
    for q in quantiles:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = QuantReg(d[y], X).fit(q=q, max_iter=5000)
        ci = res.conf_int()
        for x in xs:
            rows.append({"q": q, "var": x, "coef": res.params[x], "low": ci.loc[x, 0],
                         "high": ci.loc[x, 1], "p": res.pvalues[x]})
    ols = ols_hac(d, y, xs)
    for x in xs:
        rows.append({"q": "ols", "var": x, "coef": ols.params[x], "low": ols.conf_int().loc[x, 0],
                     "high": ols.conf_int().loc[x, 1], "p": ols.pvalues[x]})
    return pd.DataFrame(rows)


# ------------------------------------------------------------ Markov switching
def markov_switching(df: pd.DataFrame, y: str, x: str, k_regimes: int = 2, seed: int = 0) -> dict:
    """Two-regime regression with switching slope and variance."""
    d = df[[y, x]].dropna()
    np.random.seed(seed)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mod = MarkovRegression(d[y], k_regimes=k_regimes, exog=d[[x]], switching_variance=True)
        res = mod.fit(search_reps=20, disp=False)
    params = res.params
    regimes = []
    for k in range(k_regimes):
        def pick(prefix):
            name = next((p for p in params.index if p.startswith(prefix) and p.endswith(f"[{k}]")), None)
            return name
        slope = pick(x) or pick("x1")  # statsmodels names the exog 'x1'

        sig = pick("sigma2")
        regimes.append({
            "regime": k,
            "slope": float(params[slope]) if slope else float("nan"),
            "slope_p": float(res.pvalues[slope]) if slope else float("nan"),
            "sigma": float(np.sqrt(params[sig])) if sig else float("nan"),
            "share_of_time": float((res.smoothed_marginal_probabilities[k] > 0.5).mean()),
        })
    regimes = sorted(regimes, key=lambda r: r["sigma"])
    for i, r in enumerate(regimes):
        r["label"] = "calm" if i == 0 else "stress"
    stress_k = regimes[-1]["regime"]
    prob = res.smoothed_marginal_probabilities[stress_k].rename("p_stress")
    return {"regimes": pd.DataFrame(regimes), "p_stress": prob, "loglik": float(res.llf), "n": int(res.nobs)}


# ------------------------------------------------------------ multiple tests
def benjamini_hochberg(pvalues: pd.Series, alpha: float = 0.05) -> pd.DataFrame:
    p = pvalues.dropna().sort_values()
    m = len(p)
    ranks = np.arange(1, m + 1)
    adj = np.minimum.accumulate((p.to_numpy() * m / ranks)[::-1])[::-1]
    adj = np.minimum(adj, 1.0)
    return pd.DataFrame({"p": p.to_numpy(), "p_bh": adj, "significant": adj < alpha}, index=p.index)
