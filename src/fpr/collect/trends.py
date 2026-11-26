"""Google Trends search interest per candidate (France).

Google Trends returns an index (0-100) normalised *within each request*, and a
request holds at most 5 terms. To compare more than 5 candidates we put the
same anchor term in every batch and rescale each batch so the anchor matches
its level in the first batch.

Caveats: ``pytrends`` is an unofficial client and Google rate-limits it, so
this collector is the most fragile one. Daily data is only available for
windows shorter than ~9 months; longer windows return weekly data.
"""

from __future__ import annotations

import time

import pandas as pd

from fpr import config

ANCHOR = "Marine Le Pen"


def rescale_batches(batches: list[pd.DataFrame], anchor: str = ANCHOR) -> pd.DataFrame:
    """Chain-link batches that all contain ``anchor`` onto the first batch's scale."""
    ref = batches[0][anchor]
    out = batches[0].copy()
    for b in batches[1:]:
        common = ref.index.intersection(b.index)
        denom = b.loc[common, anchor].mean()
        factor = ref.loc[common].mean() / denom if denom else float("nan")
        scaled = b.drop(columns=[anchor]) * factor
        out = out.join(scaled, how="outer")
    return out


def fetch_interest(
    terms: list[str] | None = None,
    timeframe: str = "today 3-m",
    geo: str = "FR",
    pause: float = 5.0,
) -> pd.DataFrame:
    try:
        from pytrends.request import TrendReq
    except ImportError as exc:  # optional dependency
        raise RuntimeError("Install the optional dependency: pip install '.[trends]'") from exc

    terms = terms or [c.trends_term for c in config.CANDIDATES if c.trends_term != ANCHOR]
    pytrends = TrendReq(hl="fr-FR", tz=-60)
    batches = []
    for i in range(0, len(terms), 4):
        batch = [ANCHOR] + terms[i:i + 4]
        pytrends.build_payload(batch, timeframe=timeframe, geo=geo)
        df = pytrends.interest_over_time()
        if df.empty:
            continue
        batches.append(df.drop(columns=["isPartial"], errors="ignore").astype(float))
        time.sleep(pause)
    wide = rescale_batches(batches)
    wide.index.name = "date"
    out = wide.reset_index().melt(id_vars="date", var_name="term", value_name="interest")
    out["timeframe"] = timeframe
    return out
