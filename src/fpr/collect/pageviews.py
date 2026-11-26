"""Wikipedia attention and activity per candidate.

* Page views (Wikimedia REST API), daily, human traffic only.
  - French Wikipedia: domestic attention.
  - English Wikipedia: international attention, a rough proxy for what
    foreign investors read.
* Edit activity (MediaWiki API): daily edits, distinct editors and reverts.
  Edit spikes and revert wars mark controversies, a signal that page views
  alone miss.
"""

from __future__ import annotations

import re
from datetime import date
from urllib.parse import quote

import pandas as pd
import requests

from fpr import config
from fpr.http import get, make_session

REVERT = re.compile(r"révocation|annulation|revert|undid|rv\b|rollback|vandalism|vandalisme", re.I)


# ------------------------------------------------------------------ page views
def parse_pageviews(payload: dict) -> pd.DataFrame:
    items = payload.get("items", [])
    if not items:
        return pd.DataFrame(columns=["date", "project", "article", "views"])
    df = pd.DataFrame(items)
    return pd.DataFrame(
        {
            "date": pd.to_datetime(df["timestamp"].str[:8], format="%Y%m%d"),
            "project": df["project"],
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
    start_ts = max(pd.Timestamp(start), pd.Timestamp(config.PAGEVIEWS_FIRST_DAY))
    end_ts = pd.Timestamp(end) if end else pd.Timestamp(date.today())
    url = config.PAGEVIEWS_URL.format(
        project=project,
        article=quote(article, safe=""),
        start=start_ts.strftime("%Y%m%d"),
        end=end_ts.strftime("%Y%m%d"),
    )
    try:
        resp = get(session, url)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 404:
            return parse_pageviews({})  # page missing in this edition or no views
        raise
    return parse_pageviews(resp.json())


def fetch_all(
    start: str = config.DEFAULT_START,
    projects: tuple[str, ...] = config.WIKI_PROJECTS,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    session = session or make_session()
    frames = []
    for project in projects:
        for cand in config.CANDIDATES:
            df = fetch_article(cand.wiki_fr, start=start, project=project, session=session)
            df["candidate"] = cand.name
            frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    return out[["date", "project", "candidate", "article", "views"]]


# --------------------------------------------------------------- edit activity
def parse_revisions(payload: dict) -> pd.DataFrame:
    """Flatten one page of a MediaWiki ``prop=revisions`` response."""
    pages = payload.get("query", {}).get("pages", [])
    revs = [r for p in pages for r in p.get("revisions", [])]
    if not revs:
        return pd.DataFrame(columns=["timestamp", "user", "size", "comment"])
    df = pd.DataFrame(revs)
    for col in ("user", "comment"):
        if col not in df:
            df[col] = ""
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df[["timestamp", "user", "size", "comment"]]


def daily_edit_activity(revs: pd.DataFrame) -> pd.DataFrame:
    """Daily edits, distinct editors, reverts and net size change."""
    if revs.empty:
        return pd.DataFrame(columns=["date", "edits", "editors", "reverts", "bytes_change"])
    df = revs.sort_values("timestamp").copy()
    df["date"] = df["timestamp"].dt.tz_localize(None).dt.normalize()
    df["delta"] = df["size"].diff()
    df["revert"] = df["comment"].fillna("").str.contains(REVERT)
    out = df.groupby("date").agg(
        edits=("user", "size"),
        editors=("user", "nunique"),
        reverts=("revert", "sum"),
        bytes_change=("delta", "sum"),
    )
    return out.reset_index()


def fetch_edit_activity(
    article: str,
    start: str = config.DEFAULT_START,
    lang: str = "fr",
    session: requests.Session | None = None,
) -> pd.DataFrame:
    session = session or make_session()
    url = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        "action": "query", "prop": "revisions", "titles": article,
        "rvprop": "timestamp|user|size|comment", "rvlimit": "max",
        "rvend": f"{start}T00:00:00Z", "format": "json", "formatversion": 2,
    }
    frames = []
    while True:
        payload = get(session, url, params=params).json()
        frames.append(parse_revisions(payload))
        cont = payload.get("continue")
        if not cont:
            break
        params.update(cont)
    return daily_edit_activity(pd.concat(frames, ignore_index=True))


def fetch_all_edits(start: str = config.DEFAULT_START, session: requests.Session | None = None) -> pd.DataFrame:
    session = session or make_session()
    frames = []
    for cand in config.CANDIDATES:
        df = fetch_edit_activity(cand.wiki_fr, start=start, session=session)
        df.insert(1, "candidate", cand.name)
        frames.append(df)
    return pd.concat(frames, ignore_index=True)
