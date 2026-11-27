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
    attempts: int = 4,
    backoff: float = 30.0,
) -> dict:
    """One GDELT request. GDELT answers 429 (or a plain-text notice) when
    called too often; fast automatic retries make it worse, so this waits
    30 s, 60 s, 90 s between attempts instead."""
    session = session or requests.Session()
    session.headers.setdefault("User-Agent", config.USER_AGENT)
    params = {"query": gdelt_query(name), "mode": mode, "timespan": timespan, "format": "json"}
    last = ""
    for i in range(attempts):
        resp = session.get(config.GDELT_DOC_API, params=params, timeout=60)
        if resp.status_code == 200 and resp.text.strip().startswith("{"):
            return resp.json()
        last = f"HTTP {resp.status_code}: {resp.text[:100]}"
        time.sleep(backoff * (i + 1))
    raise requests.HTTPError(f"GDELT unavailable for {name!r} ({mode}): {last}")


def fetch_all(timespan: str = "3months", session: requests.Session | None = None) -> pd.DataFrame:
    """All candidates; a candidate that keeps failing is skipped, the run fails
    only if no candidate could be collected."""
    session = requests.Session()  # no urllib3 retries: they hammer GDELT on 429
    frames, failed = [], []
    for cand in config.CANDIDATES:
        try:
            vol = parse_timeline(fetch_timeline(cand.name, "timelinevolraw", timespan, session), "articles")
            time.sleep(config.GDELT_PAUSE_SECONDS)
            tone = parse_timeline(fetch_timeline(cand.name, "timelinetone", timespan, session), "tone")
            time.sleep(config.GDELT_PAUSE_SECONDS)
        except requests.RequestException as exc:
            failed.append(cand.name)
            print(f"[news] {exc}")
            continue
        df = vol.merge(tone, on="date", how="outer")
        df["candidate"] = cand.name
        frames.append(df)
    if not frames:
        raise RuntimeError(f"GDELT unavailable for every candidate ({len(failed)} failed)")
    if failed:
        print(f"[news] skipped: {', '.join(failed)}")
    out = pd.concat(frames, ignore_index=True)
    return out[["date", "candidate", "articles", "norm", "tone"]]
