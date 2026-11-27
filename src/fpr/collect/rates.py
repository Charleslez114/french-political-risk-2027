"""Sovereign 10-year yields and the OAT-Bund spread.

Sources
-------
* France  - TEC 10, daily (Banque de France). Recent data from the Webstat
  API (free key, env var ``WEBSTAT_API_KEY``); history from DBnomics, which
  mirrors Webstat without a key but can lag the source.
* Germany - yield of the current 10-year Bund, daily (Bundesbank SDMX API).
* Italy / monthly fallback - ECB long-term interest rates (IRS dataset).

All functions return tidy frames: ``date, series, value`` (yields in %).
"""

from __future__ import annotations

import io
import os
import re

import pandas as pd
import requests

from fpr import config
from fpr.http import get, make_session


# --------------------------------------------------------------------- parsers
def parse_bundesbank_csv(text: str, series: str = "bund_10y") -> pd.DataFrame:
    """Parse a Bundesbank SDMX-CSV response. Missing days are coded '.'."""
    text = text.lstrip("﻿").removeprefix("ï»¿")  # BOM, decoded or not
    df = pd.read_csv(io.StringIO(text), dtype=str, sep=None, engine="python")
    df.columns = [c.strip() for c in df.columns]
    if "TIME_PERIOD" not in df.columns or "OBS_VALUE" not in df.columns:
        raise ValueError(f"Unexpected Bundesbank answer: {text[:300]!r}")
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df["TIME_PERIOD"]),
            "value": pd.to_numeric(df["OBS_VALUE"], errors="coerce"),
        }
    ).dropna(subset=["value"])
    out["series"] = series
    return out[["date", "series", "value"]].reset_index(drop=True)


def parse_dbnomics_json(payload: dict, series: str = "oat_10y") -> pd.DataFrame:
    """Parse a DBnomics ``/series`` response (values may be the string 'NA')."""
    doc = payload["series"]["docs"][0]
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(doc["period_start_day"]),
            "value": pd.to_numeric(pd.Series(doc["value"]), errors="coerce"),
        }
    ).dropna(subset=["value"])
    out["series"] = series
    return out[["date", "series", "value"]].reset_index(drop=True)


def parse_dbnomics_curve(payload: dict) -> pd.DataFrame:
    """Parse a DBnomics multi-series response of TEC maturities (long format)."""
    frames = []
    for doc in payload["series"]["docs"]:
        m = re.search(r"FRMOYTEC(\d+)", doc["series_code"])
        if not m:
            continue
        df = pd.DataFrame(
            {
                "date": pd.to_datetime(doc["period_start_day"]),
                "value": pd.to_numeric(pd.Series(doc["value"]), errors="coerce"),
            }
        ).dropna(subset=["value"])
        df["maturity"] = int(m.group(1))
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    return out[["date", "maturity", "value"]].sort_values(["date", "maturity"]).reset_index(drop=True)


def parse_webstat_json(records: list[dict], series: str = "oat_10y") -> pd.DataFrame:
    """Parse a Webstat Explore API export (list of observation records)."""
    df = pd.DataFrame(records)
    if df.empty:
        return pd.DataFrame(columns=["date", "series", "value"])
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df["time_period_start"]),
            "value": pd.to_numeric(df["obs_value"], errors="coerce"),
        }
    ).dropna(subset=["value"])
    out["series"] = series
    return out[["date", "series", "value"]].reset_index(drop=True)


def parse_ecb_csv(text: str) -> pd.DataFrame:
    """Parse an ECB Data Portal ``csvdata`` response for the IRS dataset."""
    df = pd.read_csv(io.StringIO(text), dtype=str)
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(df["TIME_PERIOD"]),  # 'YYYY-MM' -> first day of month
            "series": df["REF_AREA"].str.lower() + "_10y_monthly",
            "value": pd.to_numeric(df["OBS_VALUE"], errors="coerce"),
        }
    ).dropna(subset=["value"])
    return out.reset_index(drop=True)


# ------------------------------------------------------------------- fetchers
def _bundesbank_csv(session: requests.Session, url: str, start: str) -> str:
    """SDMX-CSV text from the Bundesbank API, decoded as UTF-8 with BOM."""
    resp = get(
        session, url,
        params={"format": "sdmx_csv", "startPeriod": start},
        headers={"Accept": "application/vnd.sdmx.data+csv, text/csv"},
    )
    return resp.content.decode("utf-8-sig", errors="replace")


def fetch_bund_10y(start: str = config.DEFAULT_START, session: requests.Session | None = None) -> pd.DataFrame:
    session = session or make_session()
    flow, key = config.BUND_10Y_SERIES
    url = config.BUNDESBANK_DATA_URL.format(flow=flow, key=key)
    return parse_bundesbank_csv(_bundesbank_csv(session, url, start))


def fetch_eurchf(start: str = config.DEFAULT_START, session: requests.Session | None = None) -> pd.DataFrame:
    """EUR/CHF ECB reference rate: a falling rate signals flight to safety."""
    session = session or make_session()
    flow, key = config.EURCHF_SERIES
    url = config.BUNDESBANK_DATA_URL.format(flow=flow, key=key)
    return parse_bundesbank_csv(_bundesbank_csv(session, url, start), series="eurchf")


def fetch_tec_curve(start: str = config.DEFAULT_START, session: requests.Session | None = None) -> pd.DataFrame:
    """French TEC curve, 1 to 30 years (DBnomics mirror of Banque de France)."""
    session = session or make_session()
    ids = ",".join(f"BDF/FM/{config.TEC_SERIES.format(m=m)}" for m in config.TEC_MATURITIES)
    resp = get(session, config.DBNOMICS_MULTI_URL, params={"series_ids": ids, "observations": 1, "format": "json"})
    curve = parse_dbnomics_curve(resp.json())
    return curve[curve["date"] >= start].reset_index(drop=True)


def fetch_oat_10y_dbnomics(session: requests.Session | None = None) -> pd.DataFrame:
    session = session or make_session()
    resp = get(session, config.DBNOMICS_SERIES_URL, params={"observations": 1, "format": "json"})
    return parse_dbnomics_json(resp.json())


def fetch_oat_10y_webstat(
    start: str = config.DEFAULT_START,
    api_key: str | None = None,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    """Daily TEC 10 from the official Webstat API (requires a free API key)."""
    api_key = api_key or os.environ.get("WEBSTAT_API_KEY")
    if not api_key:
        raise RuntimeError("WEBSTAT_API_KEY is not set")
    session = session or make_session()
    params = {
        "select": "time_period_start,obs_value",
        "where": f"series_key='{config.OAT_TEC10_SERIES}' and time_period_start>=date'{start}'",
        "order_by": "time_period_start",
    }
    headers = {"Authorization": f"Apikey {api_key}", "accept": "application/json"}
    resp = get(session, config.WEBSTAT_EXPORT_URL, params=params, headers=headers)
    return parse_webstat_json(resp.json())


def fetch_oat_10y(start: str = config.DEFAULT_START, session: requests.Session | None = None) -> pd.DataFrame:
    """Combine DBnomics history with Webstat recent data (Webstat wins on overlap)."""
    session = session or make_session()
    parts = []
    try:
        parts.append(fetch_oat_10y_dbnomics(session))
    except requests.RequestException as exc:  # history is nice to have
        print(f"[rates] DBnomics unavailable: {exc}")
    if os.environ.get("WEBSTAT_API_KEY"):
        parts.append(fetch_oat_10y_webstat(start, session=session))
    else:
        print("[rates] WEBSTAT_API_KEY not set: French yields stop where DBnomics stops.")
    if not parts:
        raise RuntimeError("No source available for the French 10y yield")
    df = pd.concat(parts).drop_duplicates(subset=["date"], keep="last")
    return df[df["date"] >= start].sort_values("date").reset_index(drop=True)


def fetch_ecb_long_term(
    countries: tuple[str, ...] = ("FR", "DE", "IT"),
    start: str = "2016-01",
    session: requests.Session | None = None,
) -> pd.DataFrame:
    session = session or make_session()
    url = config.ECB_IRS_URL.format(countries="+".join(countries))
    resp = get(session, url, params={"format": "csvdata", "startPeriod": start})
    return parse_ecb_csv(resp.text)


# -------------------------------------------------------------------- spread
def build_spread(yields: pd.DataFrame, fr: str = "oat_10y", de: str = "bund_10y") -> pd.DataFrame:
    """OAT-Bund spread in basis points, on days where both yields exist.

    Note: TEC 10 is fixed around 10:00 CET and the Bund yield is an end-of-day
    value, so day-to-day changes carry some timing noise. Weekly aggregation in
    the analysis reduces it.
    """
    wide = yields.pivot_table(index="date", columns="series", values="value")
    out = wide[[fr, de]].dropna()
    out["spread_bp"] = (out[fr] - out[de]) * 100
    return out.reset_index().rename_axis(columns=None)
