"""YouTube attention per candidate (YouTube Data API v3, free key).

Two daily measures:

1. **Coverage**: videos published yesterday that mention the candidate
   (search restricted to France and French), and their total views. This
   covers news channels and creators, not just the candidate's own channel.
   YouTube matters here: Arcom extended its speaking-time rules to news
   creators for 2027.
2. **Official channels**: subscribers, total views and video count of the
   candidates' verified channels (daily snapshots, so changes can be computed).

Quota: one search costs 100 units and one videos.list call costs 1. With 20
candidates that is about 2,000 of the 10,000 free daily units.
Set the key in the ``YOUTUBE_API_KEY`` environment variable.
"""

from __future__ import annotations

import os
from datetime import date, datetime, time, timedelta, timezone

import pandas as pd
import requests

from fpr import config
from fpr.http import get, make_session


def _key(api_key: str | None) -> str:
    key = api_key or os.environ.get("YOUTUBE_API_KEY")
    if not key:
        raise RuntimeError("YOUTUBE_API_KEY is not set")
    return key


# --------------------------------------------------------------------- parsers
def parse_search_ids(payload: dict) -> list[str]:
    return [it["id"]["videoId"] for it in payload.get("items", []) if it.get("id", {}).get("videoId")]


def parse_video_stats(payload: dict) -> pd.DataFrame:
    rows = []
    for it in payload.get("items", []):
        stats = it.get("statistics", {})
        rows.append(
            {
                "video_id": it["id"],
                "title": it.get("snippet", {}).get("title", ""),
                "channel": it.get("snippet", {}).get("channelTitle", ""),
                "views": int(stats.get("viewCount", 0)),
                "likes": int(stats.get("likeCount", 0)),
                "comments": int(stats.get("commentCount", 0)),
            }
        )
    return pd.DataFrame(rows, columns=["video_id", "title", "channel", "views", "likes", "comments"])


def parse_channel_stats(payload: dict) -> pd.DataFrame:
    rows = []
    for it in payload.get("items", []):
        s = it.get("statistics", {})
        rows.append(
            {
                "channel_id": it["id"],
                "subscribers": int(s["subscriberCount"]) if "subscriberCount" in s else None,
                "total_views": int(s.get("viewCount", 0)),
                "videos": int(s.get("videoCount", 0)),
            }
        )
    return pd.DataFrame(rows, columns=["channel_id", "subscribers", "total_views", "videos"])


def summarize_coverage(videos: pd.DataFrame, day: date, candidate: str) -> dict:
    top = videos.sort_values("views", ascending=False).head(1)
    return {
        "date": pd.Timestamp(day),
        "candidate": candidate,
        "videos": len(videos),  # capped at 50 by the API page size
        "views": int(videos["views"].sum()) if not videos.empty else 0,
        "likes": int(videos["likes"].sum()) if not videos.empty else 0,
        "comments": int(videos["comments"].sum()) if not videos.empty else 0,
        "top_channel": top["channel"].iloc[0] if not top.empty else "",
        "top_title": top["title"].iloc[0] if not top.empty else "",
    }


# -------------------------------------------------------------------- fetchers
def fetch_coverage(
    candidate: str,
    day: date | None = None,
    api_key: str | None = None,
    session: requests.Session | None = None,
) -> dict:
    """Videos published on ``day`` (default: yesterday, UTC) mentioning the candidate."""
    key = _key(api_key)
    session = session or make_session()
    day = day or (datetime.now(timezone.utc).date() - timedelta(days=1))
    start = datetime.combine(day, time.min, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    search = get(session, f"{config.YOUTUBE_API}/search", params={
        "part": "id", "q": f'"{candidate}"', "type": "video", "maxResults": 50,
        "order": "viewCount", "regionCode": "FR", "relevanceLanguage": "fr",
        "publishedAfter": start.isoformat().replace("+00:00", "Z"),
        "publishedBefore": end.isoformat().replace("+00:00", "Z"), "key": key,
    }).json()
    ids = parse_search_ids(search)
    videos = parse_video_stats({"items": []})
    if ids:
        stats = get(session, f"{config.YOUTUBE_API}/videos", params={
            "part": "statistics,snippet", "id": ",".join(ids), "key": key,
        }).json()
        videos = parse_video_stats(stats)
    return summarize_coverage(videos, day, candidate)


def fetch_all_coverage(day: date | None = None, session: requests.Session | None = None) -> pd.DataFrame:
    session = session or make_session()
    rows = [fetch_coverage(c.name, day, session=session) for c in config.CANDIDATES]
    return pd.DataFrame(rows)


def fetch_channels(api_key: str | None = None, session: requests.Session | None = None) -> pd.DataFrame:
    key = _key(api_key)
    session = session or make_session()
    ids = ",".join(config.YOUTUBE_CHANNELS.values())
    payload = get(session, f"{config.YOUTUBE_API}/channels", params={"part": "statistics", "id": ids, "key": key}).json()
    df = parse_channel_stats(payload)
    by_id = {v: k for k, v in config.YOUTUBE_CHANNELS.items()}
    df.insert(0, "candidate", df["channel_id"].map(by_id))
    df.insert(0, "date", pd.Timestamp(date.today()))
    return df
