"""Load the raw CSVs and build analysis-ready series.

All functions read ``data/raw`` through :mod:`fpr.storage` and return tidy
pandas objects indexed by date. Weekly series are sampled on Fridays.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from fpr import config
from fpr.collect.polls import bloc_shares, normalize_firm
from fpr.storage import raw_path

WEEK = "W-FRI"
POLL_PUBLICATION_LAG_DAYS = 1  # polls are usually published the day after fieldwork ends
BANKS = ("BNP.PA", "GLE.PA", "ACA.PA")
BANKS_CONTROL = "EXV1.DE"

TPI_START = "2022-07-21"  # ECB Transmission Protection Instrument announced


def exists(name: str, base: Path = config.DATA_RAW) -> bool:
    return raw_path(name, base).exists()


@lru_cache(maxsize=None)
def _read(name: str, base: Path = config.DATA_RAW) -> pd.DataFrame:
    df = pd.read_csv(raw_path(name, base))
    for col in ("date", "fieldwork_start", "fieldwork_end"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col])
    return df


def read(name: str, base: Path = config.DATA_RAW) -> pd.DataFrame:
    return _read(name, base).copy()


# --------------------------------------------------------------------- markets
def remove_reversed_spikes(x: pd.Series, jump: float = 15.0, tol: float = 5.0) -> pd.Series:
    """Blank one-day spikes that fully reverse the next day (source errors).

    Example: TEC 10 on 2022-06-28 is 1.83% between 2.02% and 2.14%, which
    makes the spread fall by 31 bp and rise by 32 bp the next day. Genuine
    shocks (2017 first round, March 2020) do not reverse and are kept."""
    v = x.dropna()
    d1, d2 = v.diff(), v.diff().shift(-1)
    spike = (d1.abs() > jump) & (d2.abs() > jump) & (np.sign(d1) != np.sign(d2)) & \
            ((v.shift(-1) - v.shift(1)).abs() < tol)
    out = x.copy()
    out[spike[spike].index] = np.nan
    return out


def market_daily(base: Path = config.DATA_RAW) -> pd.DataFrame:
    """Daily spread, yields, EUR/CHF and French bank excess returns."""
    spread = read("spread_oat_bund", base).set_index("date")[["oat_10y", "bund_10y", "spread_bp"]]
    clean = remove_reversed_spikes(spread["spread_bp"])
    spread.loc[clean.isna() & spread["spread_bp"].notna(), ["oat_10y", "spread_bp"]] = np.nan
    yields = read("yields_daily", base).pivot_table(index="date", columns="series", values="value")
    out = spread.join(yields[["bund_10y"]].rename(columns={"bund_10y": "bund_full"}), how="outer")
    out["bund_10y"] = out["bund_10y"].fillna(out.pop("bund_full"))
    if exists("fx_eurchf", base):
        fx = read("fx_eurchf", base).set_index("date")["value"].rename("eurchf")
        out = out.join(fx, how="left")
    if exists("equities", base):
        eq = read("equities", base).pivot_table(index="date", columns="ticker", values="close")
        rets = np.log(eq).diff()
        banks = [b for b in BANKS if b in rets]
        if banks and BANKS_CONTROL in rets:
            out = out.join((rets[banks].mean(axis=1) - rets[BANKS_CONTROL]).rename("bank_excess_ret"), how="left")
        if "^FCHI" in eq:
            out = out.join(eq["^FCHI"].rename("cac40"), how="left")
    return out.sort_index()


def italy_spread_monthly(base: Path = config.DATA_RAW) -> pd.Series:
    m = read("yields_monthly_ecb", base).pivot_table(index="date", columns="series", values="value")
    return ((m["it_10y_monthly"] - m["de_10y_monthly"]) * 100).rename("it_de_spread_bp")


def france_spread_monthly(base: Path = config.DATA_RAW) -> pd.Series:
    m = read("yields_monthly_ecb", base).pivot_table(index="date", columns="series", values="value")
    return ((m["fr_10y_monthly"] - m["de_10y_monthly"]) * 100).rename("fr_de_spread_bp")


def weekly_market(base: Path = config.DATA_RAW) -> pd.DataFrame:
    d = market_daily(base)
    agg = {c: "last" for c in d.columns if c != "bank_excess_ret"}
    if "bank_excess_ret" in d:
        agg["bank_excess_ret"] = "sum"
    w = d.resample(WEEK).agg(agg)
    w = w[w["bund_10y"].notna()]
    it = italy_spread_monthly(base)
    w["it_de_spread_bp"] = it.reindex(w.index, method="ffill")  # monthly control, carried forward
    return w


# ----------------------------------------------------------------------- polls
def poll_blocs(election: int | None = None, base: Path = config.DATA_RAW) -> pd.DataFrame:
    """First-round bloc shares, one row per poll (scenarios averaged)."""
    polls = read("polls", base)
    polls["firm"] = polls["firm"].map(normalize_firm)
    if election is not None:
        polls = polls[polls["election"] == election]
    frames = []
    for elec, grp in polls.groupby("election"):
        b = bloc_shares(grp)
        keys = ["firm", "fieldwork_start", "fieldwork_end", "sample_size"]
        b["sample_size"] = b["sample_size"].fillna(-1)
        per_poll = b.drop(columns="scenario").groupby(keys, as_index=False).mean(numeric_only=True)
        per_poll["sample_size"] = per_poll["sample_size"].replace(-1, np.nan)
        per_poll["election"] = elec
        frames.append(per_poll)
    out = pd.concat(frames, ignore_index=True)
    out["fieldwork_start"] = pd.to_datetime(out["fieldwork_start"])
    out["fieldwork_end"] = pd.to_datetime(out["fieldwork_end"])
    out["date"] = out["fieldwork_start"] + (out["fieldwork_end"] - out["fieldwork_start"]) / 2
    out["date"] = out["date"].dt.normalize()
    out["published"] = out["fieldwork_end"] + pd.Timedelta(days=POLL_PUBLICATION_LAG_DAYS)
    return out.sort_values("date").reset_index(drop=True)


# ----------------------------------------------------------- prediction markets
def polymarket_daily(base: Path = config.DATA_RAW) -> pd.DataFrame:
    """Winner-market probabilities by candidate and by bloc (columns)."""
    pm = read("polymarket", base)
    win = pm[pm["event_slug"] == config.POLYMARKET_EVENTS[0]]
    wide = win.pivot_table(index="date", columns="candidate", values="prob")
    blocs = config.bloc_of()
    out = pd.DataFrame(index=wide.index)
    for bloc in config.BLOCS:
        cols = [c for c in wide.columns if blocs.get(c, "other") == bloc]
        if cols:
            out[f"pm_{bloc}"] = wide[cols].sum(axis=1, min_count=1)
    out["pm_anti_system"] = out[[f"pm_{b}" for b in config.ANTI_SYSTEM_BLOCS if f"pm_{b}" in out]].sum(axis=1)
    if "Marine Le Pen" in wide:
        out["pm_le_pen"] = wide["Marine Le Pen"]
    return out.sort_index()


def manifold_daily(base: Path = config.DATA_RAW) -> pd.Series:
    m = read("manifold", base)
    return m[m["market"] == "Marine Le Pen wins"].set_index("date")["prob"].rename("manifold_le_pen")


# ------------------------------------------------------------------- attention
def pageviews_by_bloc(base: Path = config.DATA_RAW) -> pd.DataFrame:
    """Daily page views summed by bloc, French and English Wikipedia."""
    pv = read("wikipedia_pageviews", base)
    pv["bloc"] = pv["candidate"].map(config.bloc_of()).fillna("other")
    pv["lang"] = pv["project"].str[:2]
    wide = pv.pivot_table(index="date", columns=["lang", "bloc"], values="views", aggfunc="sum")
    wide.columns = [f"views_{lang}_{bloc}" for lang, bloc in wide.columns]
    for lang in ("fr", "en"):
        cols = [f"views_{lang}_{b}" for b in config.ANTI_SYSTEM_BLOCS if f"views_{lang}_{b}" in wide]
        allc = [c for c in wide.columns if c.startswith(f"views_{lang}_")]
        if cols:
            wide[f"views_{lang}_anti_system"] = wide[cols].sum(axis=1)
            wide[f"views_{lang}_total"] = wide[allc].sum(axis=1)
    return wide.sort_index()


def edits_by_bloc(base: Path = config.DATA_RAW) -> pd.DataFrame:
    ed = read("wikipedia_edits", base)
    ed["bloc"] = ed["candidate"].map(config.bloc_of()).fillna("other")
    anti = ed[ed["bloc"].isin(config.ANTI_SYSTEM_BLOCS)]
    out = pd.DataFrame({
        "edits_total": ed.groupby("date")["edits"].sum(),
        "reverts_total": ed.groupby("date")["reverts"].sum(),
        "edits_anti_system": anti.groupby("date")["edits"].sum(),
        "reverts_anti_system": anti.groupby("date")["reverts"].sum(),
    })
    full = pd.date_range(out.index.min(), out.index.max(), freq="D")
    return out.reindex(full).fillna(0).rename_axis("date")
