"""Manifold Markets probabilities (play-money prediction market).

Manifold is a second opinion on Polymarket: different traders, no real money,
but a full public history of bets. The daily probability is the
``probAfter`` of the last executed bet of each day, carried forward on days
without trades.
"""

from __future__ import annotations

import pandas as pd
import requests

from fpr import config
from fpr.http import get, make_session


def parse_bets(bets: list[dict]) -> pd.DataFrame:
    """Keep executed bets only (cancelled or unfilled limit orders carry no price)."""
    rows = [
        {"time": b["createdTime"], "prob": b["probAfter"]}
        for b in bets
        if not b.get("isCancelled") and b.get("amount", 0) != 0 and "probAfter" in b
    ]
    df = pd.DataFrame(rows, columns=["time", "prob"])
    df["time"] = pd.to_datetime(df["time"], unit="ms", utc=True)
    return df


def daily_probability(bets: pd.DataFrame) -> pd.DataFrame:
    if bets.empty:
        return pd.DataFrame(columns=["date", "prob"])
    df = bets.sort_values("time").copy()
    df["date"] = df["time"].dt.tz_localize(None).dt.normalize()
    daily = df.groupby("date")["prob"].last()
    full = daily.reindex(pd.date_range(daily.index.min(), daily.index.max(), freq="D")).ffill()
    return full.rename_axis("date").reset_index()


def fetch_bets(slug: str, session: requests.Session | None = None, page_size: int = 1000) -> pd.DataFrame:
    """All bets of a market, paginated backwards with ``before``."""
    session = session or make_session()
    frames, before = [], None
    while True:
        params = {"contractSlug": slug, "limit": page_size}
        if before:
            params["before"] = before
        page = get(session, f"{config.MANIFOLD_API}/bets", params=params).json()
        if not page:
            break
        frames.append(parse_bets(page))
        if len(page) < page_size:
            break
        before = page[-1]["id"]
    return pd.concat(frames, ignore_index=True) if frames else parse_bets([])


def fetch_all(session: requests.Session | None = None) -> pd.DataFrame:
    session = session or make_session()
    frames = []
    for slug, label in config.MANIFOLD_MARKETS.items():
        df = daily_probability(fetch_bets(slug, session))
        df["market"] = label
        frames.append(df)
    return pd.concat(frames, ignore_index=True)[["date", "market", "prob"]]
