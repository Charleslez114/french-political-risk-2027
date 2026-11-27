"""Poll aggregation with a Kalman filter and pollster house effects.

State-space model on a daily grid:

    x_t = x_{t-1} + eta_t,          eta_t ~ N(0, q)        (true voting intention)
    y_i = x_{t(i)} + h_{f(i)} + e_i, e_i ~ N(0, r_i)        (poll i by firm f)

* ``r_i = deff * p (100 - p) / n_i`` is the sampling variance of a share ``p``
  in percent with sample size ``n_i`` and a design effect ``deff`` (quota and
  online panels are less precise than simple random samples).
* ``h_f`` is the house effect of firm ``f``. Effects are estimated by
  alternating smoothing and shrunken residual means, and centred so that the
  average pollster is unbiased (the model cannot identify the industry-wide
  bias).
* ``tau2`` is a non-sampling variance added to every poll (question wording,
  weighting, scenario lists): sampling error alone understates poll noise.
* ``q`` (daily drift variance) and ``tau2`` are chosen by maximising the
  one-step-ahead predictive likelihood over a grid.

The filtered series uses only past polls (real time), which is what the
poll-surprise analysis needs. House effects are estimated on the full
sample, a small look-ahead that is documented in the README.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

DEFAULT_Q_GRID = (0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5)
DEFAULT_TAU2_GRID = (0.0, 0.5, 1.0, 2.0, 4.0, 8.0)


@dataclass
class KalmanResult:
    daily: pd.DataFrame          # date, filtered, filtered_sd, prior, prior_sd, smoothed, smoothed_sd
    polls: pd.DataFrame          # input polls + house effect, adjusted value, prior mean, surprise
    house_effects: pd.Series     # firm -> effect (percentage points)
    q: float
    tau2: float
    loglik: float


def _obs_variance(share: np.ndarray, n: np.ndarray, deff: float, min_n: int = 500) -> np.ndarray:
    p = np.clip(share, 0.5, 99.5)
    n = np.where(np.isnan(n) | (n < min_n), min_n, n)  # missing / tiny samples
    return deff * p * (100 - p) / n


def _filter(days: pd.DatetimeIndex, obs_day: np.ndarray, y: np.ndarray, r: np.ndarray,
            q: float, x0: float, p0: float):
    """Kalman filter on a daily grid; several observations per day are
    processed sequentially. Returns prior/filtered moments and log-likelihood."""
    T = len(days)
    prior_m, prior_v = np.empty(T), np.empty(T)
    filt_m, filt_v = np.empty(T), np.empty(T)
    order = np.argsort(obs_day, kind="stable")
    obs_day, y, r = obs_day[order], y[order], r[order]
    j, m, v, loglik = 0, x0, p0, 0.0
    for t in range(T):
        if t > 0:
            v = v + q
        prior_m[t], prior_v[t] = m, v
        while j < len(y) and obs_day[j] == t:
            s = v + r[j]
            k = v / s
            innov = y[j] - m
            loglik += -0.5 * (np.log(2 * np.pi * s) + innov**2 / s)
            m = m + k * innov
            v = (1 - k) * v
            j += 1
        filt_m[t], filt_v[t] = m, v
    return prior_m, prior_v, filt_m, filt_v, loglik


def _smooth(prior_m, prior_v, filt_m, filt_v):
    """Rauch-Tung-Striebel smoother for a random walk state."""
    T = len(filt_m)
    sm, sv = filt_m.copy(), filt_v.copy()
    for t in range(T - 2, -1, -1):
        g = filt_v[t] / prior_v[t + 1]
        sm[t] = filt_m[t] + g * (sm[t + 1] - prior_m[t + 1])
        sv[t] = filt_v[t] + g**2 * (sv[t + 1] - prior_v[t + 1])
    return sm, sv


def fit(
    polls: pd.DataFrame,
    value: str = "share",
    date: str = "date",
    firm: str = "firm",
    n: str = "sample_size",
    deff: float = 2.0,
    q_grid: tuple[float, ...] = DEFAULT_Q_GRID,
    tau2_grid: tuple[float, ...] = DEFAULT_TAU2_GRID,
    shrinkage: float = 3.0,
    n_iter: int = 15,
    end: str | pd.Timestamp | None = None,
) -> KalmanResult:
    """Fit the poll aggregation model.

    ``polls`` has one row per poll with columns ``date`` (fieldwork end or
    mid-point), ``firm``, ``sample_size`` and the share to aggregate.
    """
    df = polls[[date, firm, n, value]].dropna(subset=[date, value]).copy()
    df[date] = pd.to_datetime(df[date]).dt.normalize()
    df = df.sort_values(date).reset_index(drop=True)
    last = pd.Timestamp(end) if end is not None else df[date].max()
    days = pd.date_range(df[date].min(), last, freq="D")
    obs_day = (df[date] - days[0]).dt.days.to_numpy()
    y_raw = df[value].to_numpy(float)
    r_sampling = _obs_variance(y_raw, df[n].to_numpy(float), deff)
    firms = df[firm].to_numpy()
    x0, p0 = float(np.median(y_raw[: min(5, len(y_raw))])), 25.0

    best = None
    for tau2 in tau2_grid:
        r = r_sampling + tau2
        for q in q_grid:
            house = pd.Series(0.0, index=pd.unique(firms))
            for _ in range(n_iter):
                y = y_raw - house.reindex(firms).to_numpy()
                pm, pv, fm, fv, ll = _filter(days, obs_day, y, r, q, x0, p0)
                sm, _ = _smooth(pm, pv, fm, fv)
                resid = pd.Series(y_raw - sm[obs_day]).groupby(firms)
                new = resid.sum() / (resid.count() + shrinkage)   # shrink small pollsters to 0
                new = new - np.average(new, weights=resid.count())  # average pollster is unbiased
                done = np.max(np.abs(new - house.reindex(new.index))) < 1e-4
                house = new
                if done:
                    break
            y = y_raw - house.reindex(firms).to_numpy()
            pm, pv, fm, fv, ll = _filter(days, obs_day, y, r, q, x0, p0)
            if best is None or ll > best[1]:
                best = (q, ll, house, pm, pv, fm, fv, tau2)

    q, ll, house, pm, pv, fm, fv, tau2 = best
    r = r_sampling + tau2
    sm, sv = _smooth(pm, pv, fm, fv)
    daily = pd.DataFrame({
        "date": days, "prior": pm, "prior_sd": np.sqrt(pv), "filtered": fm,
        "filtered_sd": np.sqrt(fv), "smoothed": sm, "smoothed_sd": np.sqrt(sv),
    })
    out = df.copy()
    out["house_effect"] = house.reindex(firms).to_numpy()
    out["adjusted"] = out[value] - out["house_effect"]
    out["prior_mean"] = pm[obs_day]          # expectation on the morning of the poll day
    out["prior_sd"] = np.sqrt(pv[obs_day] + r)
    out["surprise"] = out["adjusted"] - out["prior_mean"]
    return KalmanResult(daily=daily, polls=out, house_effects=house.sort_values(), q=q, tau2=tau2, loglik=ll)
