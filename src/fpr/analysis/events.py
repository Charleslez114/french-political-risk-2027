"""Event study of political events on the spread and French banks.

Constant-mean model on daily changes: the abnormal change on day t is
``x_t - mean(x)`` over the estimation window [-60, -11] trading days. The
cumulative abnormal change (CAR) over the event window [-1, +3] is tested
with ``t = CAR / (sd * sqrt(L))``, where ``sd`` is the standard deviation in
the estimation window and ``L`` the window length.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

# Key political events outside the 2027 Wikipedia timeline.
# Weekend dates are mapped to the next trading day.
KEY_EVENTS = [
    ("2017-04-23", "2017 presidential, first round (Macron and Le Pen qualify)"),
    ("2017-05-07", "2017 presidential, second round (Macron elected)"),
    ("2022-04-10", "2022 presidential, first round"),
    ("2022-04-24", "2022 presidential, second round (Macron re-elected)"),
    ("2024-06-09", "Dissolution of the National Assembly announced"),
    ("2024-06-30", "2024 legislative election, first round"),
    ("2024-07-07", "2024 legislative election, second round"),
    ("2024-12-04", "Barnier government brought down by a censure motion"),
    ("2025-09-08", "Bayrou government loses a confidence vote"),
]


def event_study(
    series: pd.Series, events: pd.DataFrame, est: tuple[int, int] = (-60, -11),
    win: tuple[int, int] = (-1, 3), name: str = "x",
) -> pd.DataFrame:
    """``series``: daily changes indexed by trading date. ``events``: date, event."""
    x = series.dropna()
    idx = x.index
    rows = []
    for ev in events.itertuples():
        t0 = idx.searchsorted(pd.Timestamp(ev.date))  # first trading day on/after the event
        if t0 + win[1] >= len(idx) or t0 + est[0] < 0:
            continue
        est_x = x.iloc[t0 + est[0]: t0 + est[1] + 1]
        ev_x = x.iloc[t0 + win[0]: t0 + win[1] + 1]
        mu, sd = est_x.mean(), est_x.std(ddof=1)
        L = len(ev_x)
        car = float((ev_x - mu).sum())
        t = car / (sd * np.sqrt(L)) if sd > 0 else np.nan
        rows.append({
            "date": pd.Timestamp(ev.date).date().isoformat(), "event": ev.event, "series": name,
            "car": car, "t": t, "p": 2 * (1 - stats.norm.cdf(abs(t))) if np.isfinite(t) else np.nan,
        })
    return pd.DataFrame(rows)


def all_events(campaign_events: pd.DataFrame | None = None) -> pd.DataFrame:
    ev = pd.DataFrame(KEY_EVENTS, columns=["date", "event"])
    if campaign_events is not None and not campaign_events.empty:
        ev = pd.concat([ev, campaign_events[["date", "event"]]], ignore_index=True)
    ev["date"] = pd.to_datetime(ev["date"])
    return ev.drop_duplicates().sort_values("date").reset_index(drop=True)
