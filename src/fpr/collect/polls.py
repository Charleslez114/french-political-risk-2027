"""Presidential voting-intention polls, scraped from Wikipedia.

The English Wikipedia "Opinion polling for the <year> French presidential
election" pages list every published poll with its fieldwork dates, sample
size and one row per hypothesis (scenario). The page also interleaves campaign
events (withdrawals, declarations) as full-width rows: they are kept as a
separate dataset for the event study.

Output (long format), one row per poll x scenario x candidate::

    round, matchup, firm, fieldwork_start, fieldwork_end, sample_size,
    scenario, candidate, share

Wikipedia content is CC BY-SA 4.0; cite the page when publishing results.
"""

from __future__ import annotations

import io
import re
from datetime import date

import pandas as pd
import requests
from bs4 import BeautifulSoup

from fpr import config
from fpr.http import get, make_session

MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}

NON_CANDIDATE_COLUMNS = {"abs.", "abs", "abstention", "lead", "others", "other", "undecided", "none", "blank", "show", "hide"}
FOOTNOTE = re.compile(r"\[[^\]]*\]")
PARTY_SUFFIX = re.compile(r"\s*\([^)]*\)\s*$|\s+[A-Z!]{1,4}!?$")


# ------------------------------------------------------------------ helpers
def _clean(text: object) -> str:
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return ""
    return FOOTNOTE.sub("", str(text)).replace("\xa0", " ").strip()


ARCHIVE_NOTE = re.compile(r"\s*Archived .*$")
FIRM_ALIASES = {
    "Ifop-Fiducial": "Ifop",
    "Ifop/Hexagone": "Ifop",
    "Ipsos-Sopra Steria": "Ipsos",
    "Harris-Interactive": "Harris Interactive",
    "OpinionWay-Kéa": "OpinionWay",
    "TNS Sofres": "Kantar",
    "Kantar Sofres": "Kantar",
}


def normalize_firm(name: object) -> str:
    """'BVA Archived 12 April 2017 at the Wayback Machine' -> 'BVA', 'Odoxa*' -> 'Odoxa'."""
    firm = ARCHIVE_NOTE.sub("", _clean(name)).rstrip("*").strip()
    return FIRM_ALIASES.get(firm, firm)


def parse_fieldwork(text: str) -> tuple[date, date] | None:
    """Parse Wikipedia fieldwork dates.

    Handles '27–29 Oct 2026', '30 Sep – 1 Oct 2025',
    '28 Dec 2026 – 3 Jan 2027' and single days '10 Apr 2022'.
    """
    text = _clean(text).replace("—", "–").replace("-", "–")
    parts = [p.strip() for p in text.split("–") if p.strip()]
    if not parts:
        return None
    end_tokens = parts[-1].split()
    if len(end_tokens) != 3 or end_tokens[1][:3] not in MONTHS:
        return None
    end = date(int(end_tokens[2]), MONTHS[end_tokens[1][:3]], int(end_tokens[0]))
    if len(parts) == 1:
        return end, end
    start_tokens = parts[0].split()
    day = int(start_tokens[0])
    month = MONTHS[start_tokens[1][:3]] if len(start_tokens) >= 2 else end.month
    year = int(start_tokens[2]) if len(start_tokens) == 3 else end.year
    if len(start_tokens) == 2 and month > end.month:  # 'Dec – Jan' without a year
        year -= 1
    return date(year, month, day), end


def parse_share(text: object) -> float | None:
    """'18%' -> 18.0, '<1%' -> 0.5, '–' / empty -> None."""
    s = _clean(text).replace(",", ".")
    if not s or s in {"–", "-", "—", "nan"}:
        return None
    m = re.fullmatch(r"<\s*(\d+(?:\.\d+)?)\s*%?", s)
    if m:
        return float(m.group(1)) / 2  # mid-point of [0, bound]
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*%?", s)
    return float(m.group(1)) if m else None


def parse_sample_size(text: object) -> int | None:
    """Sample sizes sometimes use a dot as thousands separator ('1.393')."""
    s = _clean(text)
    if not s or s in {"–", "-"}:
        return None
    s = s.replace(",", "").replace(" ", "")
    try:
        value = float(s)
    except ValueError:
        return None
    if value < 100 and "." in s:  # '1.393' read as 1.393 -> 1393
        value *= 1000
    return int(round(value))


def normalize_candidate(label: str) -> str:
    """Strip party tags ('Le Pen RN', 'Mélenchon (LFI)') and restore full names."""
    name = re.sub(r"-\s+", "-", re.sub(r"\s+", " ", _clean(label)))  # 'Dupont- Aignan'
    known = config.full_name_by_surname()
    tokens = name.split(" ")
    for k in range(len(tokens), 0, -1):  # 'Bayrou MoDem' -> 'Bayrou'
        prefix = " ".join(tokens[:k])
        if prefix in known:
            return known[prefix]
    stripped = PARTY_SUFFIX.sub("", name).strip()
    return known.get(stripped, stripped)


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Keep, for each column, the first header level that is a real label."""
    if isinstance(df.columns, pd.MultiIndex):
        labels = []
        for col in df.columns:
            real = [str(c) for c in col if not str(c).startswith("Unnamed")]
            labels.append(real[0] if real else str(col[-1]))
        df.columns = labels
    elif all(isinstance(c, int) for c in df.columns):
        # Header rows were parsed as data (no <thead>): promote the first row.
        df.columns = [str(v) for v in df.iloc[0]]
        df = df.iloc[1:]
    df = df.loc[:, ~pd.Index(df.columns).duplicated()]
    return df


# ------------------------------------------------------------------- parser
def parse_poll_page(html: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse a Wikipedia poll page into (polls, events) DataFrames."""
    soup = BeautifulSoup(html, "lxml")
    poll_rows: list[dict] = []
    event_rows: list[dict] = []
    # Scenario numbers are counted over the whole page: the same poll can be
    # split across several tables (e.g. one table per hypothesis in 2017).
    scenario_counter: dict[tuple, int] = {}

    for table in soup.find_all("table", class_="wikitable"):
        h2 = table.find_previous("h2")
        section = _clean(h2.get_text()) if h2 else ""
        if section.lower().startswith("first round"):
            rnd = 1
        elif section.lower().startswith("second round"):
            rnd = 2
        else:
            continue  # scenario polling, generic candidates, etc.

        df = _flatten_columns(pd.read_html(io.StringIO(str(table)))[0])
        cols = list(df.columns)
        if "Polling firm" not in cols or "Fieldwork date" not in cols:
            continue
        firm_col, date_col = "Polling firm", "Fieldwork date"
        size_col = "Sample size" if "Sample size" in cols else None
        cand_cols = [
            c for c in cols[cols.index(date_col) + 1:]
            if c != size_col and c.lower().rstrip(".") not in NON_CANDIDATE_COLUMNS
        ]
        candidates = {c: normalize_candidate(c) for c in cand_cols}
        matchup = " vs. ".join(candidates.values()) if rnd == 2 else None

        for _, row in df.iterrows():
            firm = normalize_firm(row[firm_col])
            dates = parse_fieldwork(row[date_col])
            if firm in {"", "Polling firm"}:
                # Full-width campaign event row: same text in every cell.
                text = _clean(row[size_col]) if size_col else _clean(row[cols[-1]])
                if dates and text:
                    event_rows.append({"date": dates[1], "event": text})
                continue
            if dates is None or "election" in firm.lower():
                continue  # actual results / malformed rows
            key = (rnd, firm, dates, matchup)
            scenario_counter[key] = scenario_counter.get(key, 0) + 1
            for col, cand in candidates.items():
                share = parse_share(row[col])
                if share is None:
                    continue
                poll_rows.append({
                    "round": rnd,
                    "matchup": matchup,
                    "firm": firm,
                    "fieldwork_start": dates[0],
                    "fieldwork_end": dates[1],
                    "sample_size": parse_sample_size(row[size_col]) if size_col else None,
                    "scenario": scenario_counter[key],
                    "candidate": cand,
                    "share": share,
                })

    polls = pd.DataFrame(poll_rows)
    if not polls.empty:
        polls = polls.drop_duplicates(
            subset=["round", "matchup", "firm", "fieldwork_start", "fieldwork_end", "scenario", "candidate"]
        )
    events = pd.DataFrame(event_rows, columns=["date", "event"]).drop_duplicates()
    return polls.reset_index(drop=True), events.reset_index(drop=True)


# ------------------------------------------------------------------ fetcher
def fetch_poll_page_html(page: str, session: requests.Session | None = None) -> str:
    """Rendered HTML of a Wikipedia page through the MediaWiki parse API."""
    session = session or make_session()
    params = {"action": "parse", "page": page, "prop": "text", "format": "json", "formatversion": 2}
    resp = get(session, config.WIKIPEDIA_API, params=params)
    return resp.json()["parse"]["text"]


def fetch_polls(year: int = 2027, session: requests.Session | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    html = fetch_poll_page_html(config.POLL_PAGES[year], session)
    polls, events = parse_poll_page(html)
    polls.insert(0, "election", year)
    events.insert(0, "election", year)
    return polls, events


def bloc_shares(polls: pd.DataFrame) -> pd.DataFrame:
    """First-round share of each political bloc, per poll and scenario.

    The 'anti_system' column (far right + radical left) is the main
    explanatory variable of the study.
    """
    blocs = config.bloc_of()
    fr = polls[polls["round"] == 1].copy()
    fr["bloc"] = fr["candidate"].map(blocs).fillna("other")
    keys = ["firm", "fieldwork_start", "fieldwork_end", "sample_size", "scenario"]
    wide = fr.pivot_table(index=keys, columns="bloc", values="share", aggfunc="sum", fill_value=0.0)
    wide["anti_system"] = wide[[b for b in config.ANTI_SYSTEM_BLOCS if b in wide.columns]].sum(axis=1)
    return wide.reset_index().rename_axis(columns=None)
