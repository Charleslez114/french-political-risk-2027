"""News coverage volume and tone per candidate (GDELT DOC 2.0 API).

GDELT monitors online news worldwide and scores the tone of every article
(negative to positive). For each candidate we collect, restricted to
French-language sources:

* ``articles``: number of matching articles per day (``timelinevolraw``),
  together with ``norm``, the total number of French-language articles that
  day, so the share of coverage can be computed;
* ``tone``: average tone of the matching coverage (``timelinetone``).

The API only serves about the last 3 months, so the daily job accumulates
the history. It also asks for at most one request every 5 seconds.
"""

from __future__ import annotations

import time

import pandas as pd
import requests

from fpr import config
from fpr.http import get, make_session


def gdelt_query(name: str) -> str:
    return f'"{name}" sourcelang:french'


def parse_timeline(payload: dict, value_name: str) -> pd.DataFrame:
    """Parse a GDELT ``timeline*`` JSON response (first series)."""
    timeline = payload.get("timeline") or []
    if not timeline or not timeline[0].get("data"):
        return pd.DataFrame(columns=["date", value_name])
    df = pd.DataFrame(timeline[0]["data"])
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df["date"].str[:8], format="%Y%m%d"),
            value_name: pd.to_numeric(df["value"], errors="coerce"),
        }
    )
    if "norm" in df:
        out["norm"] = pd.to_numeric(df["norm"], errors="coerce")
    # Sub-daily steps (short windows) are summed / averaged to daily.
    agg = {value_name: "sum" if value_name == "articles" else "mean"}
    if "norm" in out:
        agg["norm"] = "sum"
    return out.groupby("date", as_index=False).agg(agg)


def fetch_timeline(
    name: str,
    mode: str,
    timespan: str = "3months",
    session: requests.Session | None = None,
) -> dict:
    session = session or make_session()
    params = {"query": gdelt_query(name), "mode": mode, "timespan": timespan, "format": "json"}
    resp = get(session, config.GDELT_DOC_API, params=params)
    if not resp.text.strip().startswith("{"):  # rate-limit notice is plain text
        raise requests.HTTPError(f"GDELT returned a non-JSON answer: {resp.text[:120]}")
    return resp.json()


def fetch_all(timespan: str = "3months", session: requests.Session | None = None) -> pd.DataFrame:
    session = session or make_session()
    frames = []
    for cand in config.CANDIDATES:
        vol = parse_timeline(fetch_timeline(cand.name, "timelinevolraw", timespan, session), "articles")
        time.sleep(config.GDELT_PAUSE_SECONDS)
        tone = parse_timeline(fetch_timeline(cand.name, "timelinetone", timespan, session), "tone")
        time.sleep(config.GDELT_PAUSE_SECONDS)
        df = vol.merge(tone, on="date", how="outer")
        df["candidate"] = cand.name
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    return out[["date", "candidate", "articles", "norm", "tone"]]
