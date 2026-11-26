"""Daily closing prices of French equities and controls (Yahoo Finance).

French banks hold large amounts of French sovereign debt, so they are the
equity segment most exposed to a repricing of political risk. The Euro Stoxx
Banks ETF is a control for euro-area-wide bank moves.
"""

from __future__ import annotations

import pandas as pd

from fpr import config


def fetch_prices(
    tickers: dict[str, str] | None = None,
    start: str = config.DEFAULT_START,
) -> pd.DataFrame:
    try:
        import yfinance as yf
    except ImportError as exc:  # optional dependency
        raise RuntimeError("Install the optional dependency: pip install '.[markets]'") from exc

    tickers = tickers or config.EQUITY_TICKERS
    # threads=False avoids "database is locked" errors in yfinance's cache
    raw = yf.download(list(tickers), start=start, auto_adjust=True, progress=False, threads=False)
    close = raw["Close"] if isinstance(raw.columns, pd.MultiIndex) else raw[["Close"]]
    out = close.reset_index().melt(id_vars="Date", var_name="ticker", value_name="close")
    out = out.rename(columns={"Date": "date"}).dropna(subset=["close"])
    out["name"] = out["ticker"].map(tickers)
    return out[["date", "ticker", "name", "close"]]
