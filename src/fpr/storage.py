"""Incremental CSV storage for raw datasets.

Each source writes one tidy CSV in ``data/raw``. Re-running a collector
merges new rows with the existing file (new values win), so the daily job
builds a history even for sources that only expose recent data
(e.g. Google Trends daily windows).
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import pandas as pd

from fpr.config import DATA_RAW


def raw_path(name: str, base: Path = DATA_RAW) -> Path:
    return base / f"{name}.csv"


def _as_text(df: pd.DataFrame) -> pd.DataFrame:
    """Canonical text form so that old and new rows compare equal."""
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            out[col] = out[col].dt.strftime("%Y-%m-%d")
    return out.astype(object).where(out.notna(), "").astype(str)


def upsert_csv(
    df: pd.DataFrame,
    name: str,
    keys: Sequence[str],
    base: Path = DATA_RAW,
) -> Path:
    """Merge ``df`` into ``<base>/<name>.csv`` on ``keys`` and save.

    Rows of ``df`` replace existing rows with the same keys.
    """
    path = raw_path(name, base)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = _as_text(df)
    if path.exists():
        old = pd.read_csv(path, dtype=str, keep_default_na=False)
        new = pd.concat([old, new], ignore_index=True)
    merged = new.drop_duplicates(subset=list(keys), keep="last")
    merged = merged.sort_values(list(keys)).reset_index(drop=True)
    merged.to_csv(path, index=False)
    return path


def replace_csv(df: pd.DataFrame, name: str, sort_by: Sequence[str], base: Path = DATA_RAW) -> Path:
    """Overwrite ``<base>/<name>.csv`` (for sources re-downloaded in full)."""
    path = raw_path(name, base)
    path.parent.mkdir(parents=True, exist_ok=True)
    _as_text(df).sort_values(list(sort_by)).to_csv(path, index=False)
    return path


def load(name: str, base: Path = DATA_RAW, parse_dates: Sequence[str] = ("date",)) -> pd.DataFrame:
    df = pd.read_csv(raw_path(name, base))
    for col in parse_dates:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col])
    return df
