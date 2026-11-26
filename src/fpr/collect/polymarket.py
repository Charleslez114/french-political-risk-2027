"""Polymarket prediction-market prices for the 2027 French presidential election.

Each candidate is a binary YES/NO contract; the YES price (0-1) is read as the
market-implied probability. Two events are tracked: the winner, and
qualification for the second round.

APIs (public, no key):
* Gamma  - event and market metadata, including CLOB token ids.
* CLOB   - ``/prices-history`` time series per token.
"""

from __future__ import annotations

import json

import pandas as pd
import requests

from fpr import config
from fpr.http import get, make_session


def parse_event_markets(event: dict, min_volume: float = 0.0) -> pd.DataFrame:
    """One row per candidate market with its YES token id."""
    rows = []
    for m in event.get("markets", []):
        tokens = m.get("clobTokenIds")
        if isinstance(tokens, str):
            tokens = json.loads(tokens)
        if not tokens:
            continue
        volume = float(m.get("volumeNum") or m.get("volume") or 0)
        if volume < min_volume:
            continue
        prices = m.get("outcomePrices")
        if isinstance(prices, str):
            prices = json.loads(prices)
        rows.append(
            {
                "event_slug": event.get("slug"),
                "market_slug": m.get("slug"),
                "candidate": m.get("groupItemTitle") or m.get("question"),
                "yes_token": str(tokens[0]),
                "last_price": float(prices[0]) if prices else None,
                "volume_usd": volume,
                "closed": bool(m.get("closed")),
            }
        )
    return pd.DataFrame(rows)


def parse_price_history(payload: dict) -> pd.DataFrame:
    hist = payload.get("history", [])
    if not hist:
        return pd.DataFrame(columns=["date", "prob"])
    df = pd.DataFrame(hist)
    return pd.DataFrame(
        {
            "date": pd.to_datetime(df["t"], unit="s", utc=True).dt.tz_localize(None).dt.normalize(),
            "prob": df["p"].astype(float),
        }
    ).drop_duplicates(subset=["date"], keep="last")


def fetch_event(slug: str, session: requests.Session | None = None) -> dict:
    session = session or make_session()
    events = get(session, f"{config.POLYMARKET_GAMMA_URL}/events", params={"slug": slug}).json()
    if not events:
        raise ValueError(f"Polymarket event not found: {slug}")
    return events[0]


def fetch_price_history(token_id: str, session: requests.Session | None = None) -> pd.DataFrame:
    """Full daily history of one token (fidelity is in minutes)."""
    session = session or make_session()
    params = {"market": token_id, "interval": "max", "fidelity": 1440}
    return parse_price_history(get(session, f"{config.POLYMARKET_CLOB_URL}/prices-history", params=params).json())


def fetch_all(
    events: tuple[str, ...] = config.POLYMARKET_EVENTS,
    min_volume: float = config.POLYMARKET_MIN_VOLUME,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    session = session or make_session()
    frames = []
    for slug in events:
        markets = parse_event_markets(fetch_event(slug, session), min_volume=min_volume)
        for m in markets.itertuples():
            hist = fetch_price_history(m.yes_token, session)
            hist["event_slug"] = slug
            hist["candidate"] = m.candidate
            frames.append(hist)
    out = pd.concat(frames, ignore_index=True)
    return out[["date", "event_slug", "candidate", "prob"]]
