"""Daily Wikipedia page views per candidate (Wikimedia REST API).

Page views are a free, daily, uncensored proxy for public attention. We use
the French Wikipedia, user traffic only (bots and crawlers excluded).
"""

from __future__ import annotations

from datetime import date
from urllib.parse import quote

import pandas as pd
import requests

from fpr import config
from fpr.http import get, make_session


def parse_pageviews(payload: dict) -> pd.DataFrame:
    items = payload.get("items", [])
    if not items:
        return pd.DataFrame(columns=["date", "article", "views"])
    df = pd.DataFrame(items)
    return pd.DataFrame(
        {
            "date": pd.to_datetime(df["timestamp"].str[:8], format="%Y%m%d"),
            "article": df["article"],
            "views": df["views"].astype(int),
        }
    )


def fetch_article(
    article: str,
    start: str = config.PAGEVIEWS_FIRST_DAY,
    end: str | None = None,
    project: str = "fr.wikipedia",
    session: requests.Session | None = None,
) -> pd.DataFrame:
    session = session or make_session()
    start = max(pd.Timestamp(start), pd.Timestamp(config.PAGEVIEWS_FIRST_DAY))
    end_ts = pd.Timestamp(end) if end else pd.Timestamp(date.today())
    url = config.PAGEVIEWS_URL.format(
        project=project,
        article=quote(article, safe=""),
        start=start.strftime("%Y%m%d"),
        end=end_ts.strftime("%Y%m%d"),
    )
    try:
        resp = get(session, url)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 404:
            return parse_pageviews({})  # no views in the window (e.g. page created later)
        raise
    return parse_pageviews(resp.json())


def fetch_all(start: str = config.DEFAULT_START, session: requests.Session | None = None) -> pd.DataFrame:
    session = session or make_session()
    frames = []
    for cand in config.CANDIDATES:
        df = fetch_article(cand.wiki_fr, start=start, session=session)
        df["candidate"] = cand.name
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    return out[["date", "candidate", "article", "views"]]
