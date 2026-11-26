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
from fpr.collect import equities, pageviews, polls, polymarket, rates, trends
from fpr.http import make_session
from fpr.storage import upsert_csv


def collect_rates(start: str, session) -> None:
    bund = rates.fetch_bund_10y(start, session)
    oat = rates.fetch_oat_10y(start, session)
    yields = pd.concat([oat, bund], ignore_index=True)
    upsert_csv(yields, "yields_daily", keys=["date", "series"])
    upsert_csv(rates.build_spread(yields), "spread_oat_bund", keys=["date"])
    try:
        monthly = rates.fetch_ecb_long_term(start=start[:7], session=session)
        upsert_csv(monthly, "yields_monthly_ecb", keys=["date", "series"])
    except Exception as exc:  # monthly control series is optional
        print(f"[rates] ECB monthly yields skipped: {exc}")


def collect_polls(start: str, session) -> None:
    keys = ["election", "round", "matchup", "firm", "fieldwork_start", "fieldwork_end", "scenario", "candidate"]
    for year in config.POLL_PAGES:
        p, e = polls.fetch_polls(year, session)
        if p.empty:
            print(f"[polls] no poll parsed for {year}: the page layout may differ")
            continue
        print(f"[polls] {year}: {len(p)} rows, {len(e)} campaign events")
        upsert_csv(p, "polls", keys=keys)
        upsert_csv(e, "campaign_events", keys=["election", "date", "event"])


def collect_pageviews(start: str, session) -> None:
    upsert_csv(pageviews.fetch_all(start, session), "wikipedia_pageviews", keys=["date", "candidate"])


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
    "polymarket": collect_polymarket,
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
