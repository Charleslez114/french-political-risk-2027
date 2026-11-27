"""Collect every raw dataset into data/raw/.

Usage:
    python scripts/collect.py                      # all sources
    python scripts/collect.py --sources rates polls
    python scripts/collect.py --start 2021-01-01

Each source is independent: a failure is reported and the others still run.
The exit code is 1 if any source failed.
"""

from __future__ import annotations

import argparse
import sys
import traceback

import pandas as pd

from fpr import config
from fpr.collect import equities, manifold, news, pageviews, polls, polymarket, rates, trends, youtube
from fpr.http import make_session
from fpr.storage import replace_csv, upsert_csv


def collect_rates(start: str, session) -> None:
    """Each series is collected independently; the source fails if any did."""
    errors = []
    parts = []
    for label, fetch in (("bund", rates.fetch_bund_10y), ("oat", rates.fetch_oat_10y)):
        try:
            parts.append(fetch(start, session))
        except Exception as exc:
            errors.append(f"{label}: {exc}")
    if parts:
        yields = pd.concat(parts, ignore_index=True)
        upsert_csv(yields, "yields_daily", keys=["date", "series"])
        if len(parts) == 2:
            upsert_csv(rates.build_spread(yields), "spread_oat_bund", keys=["date"])
    for name, fetch, keys in (
        ("fx_eurchf", lambda: rates.fetch_eurchf(start, session), ["date", "series"]),
        ("yields_monthly_ecb", lambda: rates.fetch_ecb_long_term(start=start[:7], session=session), ["date", "series"]),
        ("tec_curve", lambda: rates.fetch_tec_curve(start, session), ["date", "maturity"]),
    ):
        try:
            upsert_csv(fetch(), name, keys=keys)
        except Exception as exc:
            errors.append(f"{name}: {exc}")
    if errors:
        raise RuntimeError("; ".join(errors))


def collect_polls(start: str, session) -> None:
    """Poll pages are re-downloaded in full, so the files are replaced
    (corrections made on Wikipedia propagate)."""
    all_polls, all_events = [], []
    for year in config.POLL_PAGES:
        p, e = polls.fetch_polls(year, session)
        if p.empty:
            raise RuntimeError(f"no poll parsed for {year}: the page layout may have changed")
        print(f"[polls] {year}: {len(p)} rows, {len(e)} campaign events")
        all_polls.append(p)
        all_events.append(e)
    replace_csv(pd.concat(all_polls), "polls", sort_by=["election", "fieldwork_end", "firm", "round", "scenario", "candidate"])
    replace_csv(pd.concat(all_events), "campaign_events", sort_by=["election", "date"])


def collect_pageviews(start: str, session) -> None:
    upsert_csv(pageviews.fetch_all(start, session=session), "wikipedia_pageviews", keys=["date", "project", "candidate"])


def collect_wiki_edits(start: str, session) -> None:
    upsert_csv(pageviews.fetch_all_edits(start, session), "wikipedia_edits", keys=["date", "candidate"])


def collect_news(start: str, session) -> None:
    upsert_csv(news.fetch_all(session=session), "news_gdelt", keys=["date", "candidate"])


def collect_youtube(start: str, session) -> None:
    upsert_csv(youtube.fetch_all_coverage(session=session), "youtube_coverage", keys=["date", "candidate"])
    upsert_csv(youtube.fetch_channels(session=session), "youtube_channels", keys=["date", "channel_id"])


def collect_manifold(start: str, session) -> None:
    upsert_csv(manifold.fetch_all(session), "manifold", keys=["date", "market"])


def collect_polymarket(start: str, session) -> None:
    upsert_csv(polymarket.fetch_all(session=session), "polymarket", keys=["date", "event_slug", "candidate"])


def collect_trends(start: str, session) -> None:
    upsert_csv(trends.fetch_interest(), "google_trends", keys=["date", "term", "timeframe"])


def collect_equities(start: str, session) -> None:
    upsert_csv(equities.fetch_prices(start=start), "equities", keys=["date", "ticker"])


SOURCES = {
    "rates": collect_rates,
    "polls": collect_polls,
    "pageviews": collect_pageviews,
    "wiki_edits": collect_wiki_edits,
    "news": collect_news,
    "youtube": collect_youtube,
    "polymarket": collect_polymarket,
    "manifold": collect_manifold,
    "trends": collect_trends,
    "equities": collect_equities,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", nargs="+", choices=list(SOURCES), default=list(SOURCES))
    parser.add_argument("--start", default=config.DEFAULT_START)
    args = parser.parse_args(argv)

    session = make_session()
    failed = []
    for name in args.sources:
        print(f"==> {name}")
        try:
            SOURCES[name](args.start, session)
            print("    ok")
        except Exception:
            traceback.print_exc()
            failed.append(name)
    if failed:
        print(f"Failed sources: {', '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
