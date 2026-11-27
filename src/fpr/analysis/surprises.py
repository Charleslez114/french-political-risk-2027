"""High-frequency identification of the political effect on the spread.

A poll *surprise* is the gap between a new poll (corrected for its pollster's
house effect) and the Kalman-filter expectation on the morning of its
fieldwork end. If markets are efficient, the expected part of a poll is
already priced and only the surprise can move the spread.

We measure the spread change in a narrow window around the publication date
and regress it on the surprise:

    d_spread[pub-1, pub+1] = a + b * surprise + c' controls + e

The publication time of a poll is not in the data (often the evening of
fieldwork end or the next morning), hence a two-day window. A placebo test
shifts surprises to dates without polls: the coefficient should vanish.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from fpr.analysis.timeseries import coef_table, ols_hac


def window_changes(market: pd.DataFrame, dates: pd.Series, before: int = 1, after: int = 1) -> pd.DataFrame:
    """Change of each market column between the trading day before ``date - before``
    and the trading day at or after ``date + after``."""
    m = market.dropna(subset=["spread_bp"])
    idx = m.index
    rows = []
    for d in pd.to_datetime(dates):
        i0 = idx.searchsorted(d - pd.Timedelta(days=before), side="left") - 1  # last close before window
        i1 = idx.searchsorted(d + pd.Timedelta(days=after), side="right") - 1  # last close inside window
        if i0 < 0 or i1 >= len(idx) or i1 <= i0:
            rows.append({"date": d})
            continue
        a, b = m.iloc[i0], m.iloc[i1]
        row = {"date": d, "d_spread": b["spread_bp"] - a["spread_bp"], "d_bund": (b["bund_10y"] - a["bund_10y"]) * 100}
        if "eurchf" in m:
            row["d_eurchf_pct"] = (b["eurchf"] / a["eurchf"] - 1) * 100
        if "bank_excess_ret" in m:
            row["bank_excess"] = m["bank_excess_ret"].iloc[i0 + 1:i1 + 1].sum() * 100
        rows.append(row)
    return pd.DataFrame(rows)


def daily_surprises(polls: pd.DataFrame, lag_days: int = 1) -> pd.DataFrame:
    """Aggregate poll surprises by publication day (precision-weighted mean)."""
    p = polls.copy()
    p["published"] = pd.to_datetime(p["date"]) + pd.Timedelta(days=lag_days)
    p["w"] = 1 / p["prior_sd"] ** 2
    g = p.groupby("published")
    out = pd.DataFrame({
        "surprise": g.apply(lambda x: np.average(x["surprise"], weights=x["w"]), include_groups=False),
        "n_polls": g.size(),
    })
    return out.rename_axis("date").reset_index()


def surprise_regression(
    surprises: pd.DataFrame, market: pd.DataFrame, controls: tuple[str, ...] = ("d_bund", "d_eurchf_pct"),
    dep: str = "d_spread",
) -> dict:
    w = window_changes(market, surprises["date"])
    d = surprises.merge(w, on="date").dropna(subset=[dep, "surprise"])
    xs = ["surprise", *[c for c in controls if c in d]]
    res = ols_hac(d, dep, xs)
    return {"table": coef_table(res, xs), "n": int(res.nobs), "r2": float(res.rsquared), "data": d}


def placebo(surprises: pd.DataFrame, market: pd.DataFrame, shifts=(-20, -10, 10, 20), **kw) -> pd.DataFrame:
    """Re-run the regression with surprises moved to other dates."""
    rows = []
    for s in shifts:
        moved = surprises.assign(date=surprises["date"] + pd.Timedelta(days=s))
        r = surprise_regression(moved, market, **kw)
        t = r["table"].loc["surprise"]
        rows.append({"shift_days": s, "coef": t["coef"], "p": t["p"], "n": r["n"]})
    return pd.DataFrame(rows)
