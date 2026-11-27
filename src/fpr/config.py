"""Central configuration: candidates, series identifiers, endpoints.

Everything that is "a choice" of the study lives here, so that the collectors
stay generic and the choices are easy to review.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"

# Wikimedia asks API clients to identify themselves with a contact URL.
USER_AGENT = (
    "french-political-risk-2027/0.1 "
    "(https://github.com/Charleslez114/french-political-risk-2027; research project)"
)

DEFAULT_START = "2016-01-01"  # covers the 2017 and 2022 campaigns and the 2024 dissolution


@dataclass(frozen=True)
class Candidate:
    name: str            # display name, as used in the poll tables
    wiki_fr: str         # French Wikipedia article title
    bloc: str            # political bloc used to build aggregate indices
    trends_term: str     # Google Trends search term


# Political blocs. "anti_system" groups the parties markets have historically
# priced as a fiscal / euro-exit risk (2017, 2024): far right + radical left.
BLOCS = {
    "far_right": "Far right and Frexit sovereignists (RN, Reconquête, DLF, Patriotes, UPR)",
    "radical_left": "Radical left (LFI, LO, NPA)",
    "left": "Centre-left and left (PS, PP, EELV, PCF)",
    "centre": "Centre (Renaissance, Horizons, MoDem)",
    "right": "Right (LR and allies)",
    "other": "Other",
}
ANTI_SYSTEM_BLOCS = ("far_right", "radical_left")

CANDIDATES: tuple[Candidate, ...] = (
    Candidate("Marine Le Pen", "Marine_Le_Pen", "far_right", "Marine Le Pen"),
    Candidate("Jordan Bardella", "Jordan_Bardella", "far_right", "Jordan Bardella"),
    Candidate("Éric Zemmour", "Éric_Zemmour", "far_right", "Éric Zemmour"),
    Candidate("Sarah Knafo", "Sarah_Knafo", "far_right", "Sarah Knafo"),
    Candidate("Nicolas Dupont-Aignan", "Nicolas_Dupont-Aignan", "far_right", "Dupont-Aignan"),
    Candidate("Jean-Luc Mélenchon", "Jean-Luc_Mélenchon", "radical_left", "Mélenchon"),
    Candidate("Nathalie Arthaud", "Nathalie_Arthaud", "radical_left", "Nathalie Arthaud"),
    Candidate("Philippe Poutou", "Philippe_Poutou", "radical_left", "Philippe Poutou"),
    Candidate("Fabien Roussel", "Fabien_Roussel", "left", "Fabien Roussel"),
    Candidate("Raphaël Glucksmann", "Raphaël_Glucksmann", "left", "Glucksmann"),
    Candidate("François Hollande", "François_Hollande", "left", "François Hollande"),
    Candidate("Marine Tondelier", "Marine_Tondelier", "left", "Marine Tondelier"),
    Candidate("François Ruffin", "François_Ruffin", "left", "François Ruffin"),
    Candidate("Édouard Philippe", "Édouard_Philippe", "centre", "Édouard Philippe"),
    Candidate("Gabriel Attal", "Gabriel_Attal", "centre", "Gabriel Attal"),
    Candidate("Dominique de Villepin", "Dominique_de_Villepin", "centre", "Villepin"),
    Candidate("Bruno Retailleau", "Bruno_Retailleau", "right", "Bruno Retailleau"),
    Candidate("David Lisnard", "David_Lisnard", "right", "David Lisnard"),
    Candidate("Laurent Wauquiez", "Laurent_Wauquiez", "right", "Laurent Wauquiez"),
    Candidate("Christine Lagarde", "Christine_Lagarde", "other", "Christine Lagarde"),
)

# ---------------------------------------------------------------------------
# Rates
# ---------------------------------------------------------------------------
# France: TEC 10 (constant-maturity 10y yield, daily, Banque de France).
# Note: the daily *benchmark* series (FR10YT_RR) is only published monthly on
# Webstat, so TEC 10 is the daily French 10y reference.
OAT_TEC10_SERIES = "FM.D.FR.EUR.FR2.BB.FRMOYTEC10.HSTA"
WEBSTAT_EXPORT_URL = (
    "https://webstat.banque-france.fr/api/explore/v2.1/catalog/datasets/observations/exports/json"
)
# DBnomics mirrors Webstat without an API key (history; may lag the source).
DBNOMICS_SERIES_URL = "https://api.db.nomics.world/v22/series/BDF/FM/D.FR.EUR.FR2.BB.FRMOYTEC10.HSTA"

# French constant-maturity curve (TEC 1 to 30 years), for the Nelson-Siegel model.
TEC_MATURITIES = (1, 2, 3, 5, 7, 10, 15, 20, 30)
DBNOMICS_MULTI_URL = "https://api.db.nomics.world/v22/series"
TEC_SERIES = "D.FR.EUR.FR2.BB.FRMOYTEC{m}.HSTA"

# Germany: yield of the current 10-year Bund (daily, Bundesbank).
BUND_10Y_SERIES = ("BBSSY", "D.REN.EUR.A630.000000WT1010.A")
BUNDESBANK_DATA_URL = "https://api.statistiken.bundesbank.de/rest/data/{flow}/{key}"

# ECB long-term interest rates for convergence purposes (monthly, all EU countries).
# Used as a key-free monthly fallback and for the Italy control series.
ECB_IRS_URL = "https://data-api.ecb.europa.eu/service/data/IRS/M.{countries}.L.L40.CI.0000.EUR.N.Z"

# ---------------------------------------------------------------------------
# Equities (Yahoo Finance tickers)
# ---------------------------------------------------------------------------
EQUITY_TICKERS = {
    "^FCHI": "CAC 40",
    "^STOXX50E": "Euro Stoxx 50",
    "BNP.PA": "BNP Paribas",
    "GLE.PA": "Société Générale",
    "ACA.PA": "Crédit Agricole",
    "EXV1.DE": "iShares Euro Stoxx Banks (control)",
}

# ---------------------------------------------------------------------------
# Polls (Wikipedia)
# ---------------------------------------------------------------------------
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
POLL_PAGES = {
    2027: "Opinion_polling_for_the_2027_French_presidential_election",
    2022: "Opinion_polling_for_the_2022_French_presidential_election",
    2017: "Opinion_polling_for_the_2017_French_presidential_election",
}

# ---------------------------------------------------------------------------
# Wikipedia page views
# ---------------------------------------------------------------------------
PAGEVIEWS_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "{project}/all-access/user/{article}/daily/{start}/{end}"
)
PAGEVIEWS_FIRST_DAY = "2015-07-01"  # the API has no data before this date

# ---------------------------------------------------------------------------
# Polymarket
# ---------------------------------------------------------------------------
POLYMARKET_GAMMA_URL = "https://gamma-api.polymarket.com"
POLYMARKET_CLOB_URL = "https://clob.polymarket.com"
POLYMARKET_EVENTS = (
    "next-french-presidential-election",                                     # winner
    "next-french-presidential-election-who-will-advance-to-the-2nd-round",   # qualification
)
POLYMARKET_MIN_VOLUME = 50_000  # USD; ignore illiquid long-shot contracts

# ---------------------------------------------------------------------------
# EUR/CHF (flight-to-safety control), ECB reference rate via Bundesbank
# ---------------------------------------------------------------------------
EURCHF_SERIES = ("BBEX3", "D.CHF.EUR.BB.AC.000")

# ---------------------------------------------------------------------------
# Manifold (play-money prediction market, second opinion on Polymarket)
# ---------------------------------------------------------------------------
MANIFOLD_API = "https://api.manifold.markets/v0"
MANIFOLD_MARKETS = {
    # slug -> short label. Binary market, ~100 traders.
    "will-marine-le-pen-win-the-2027-fre": "Marine Le Pen wins",
}

# ---------------------------------------------------------------------------
# GDELT DOC 2.0 (news coverage volume and tone, ~3 months rolling window)
# ---------------------------------------------------------------------------
GDELT_DOC_API = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_PAUSE_SECONDS = 6  # GDELT asks for at most one request every 5 seconds

# ---------------------------------------------------------------------------
# YouTube Data API v3 (free key, 10,000 units/day)
# ---------------------------------------------------------------------------
YOUTUBE_API = "https://www.googleapis.com/youtube/v3"
# Official channels, identified by channel id (handles can be squatted: e.g.
# @ZemmourEric is a parody channel). Only ids checked by hand are listed.
YOUTUBE_CHANNELS = {
    "Jean-Luc Mélenchon": "UCk-_PEY3iC6DIGJKuoEe9bw",   # @jlmelenchon
    "Marine Le Pen": "UCU3z3px1_RCqYBwrs8LJVWg",        # @MarineLePenOfficiel
}

# Wikipedia editions for page views: French = domestic attention,
# English = international (investor) attention.
WIKI_PROJECTS = ("fr.wikipedia", "en.wikipedia")


# Bloc of candidates that appear in polls but are not tracked individually.
EXTRA_BLOCS = {
    "Florian Philippot": "far_right",      # Frexit platform
    "François Asselineau": "far_right",    # Frexit platform
    "Olivier Faure": "left",
    "Carole Delga": "left",
    "Bernard Cazeneuve": "left",
    "Emmanuel Maurel": "left",
    "Jérôme Guedj": "left",
    "Karim Bouamrane": "left",
    "Ségolène Royal": "left",
    "Yannick Jadot": "left",
    "Sandrine Rousseau": "left",
    "Élisabeth Borne": "centre",
    "Yaël Braun-Pivet": "centre",
    "Gérald Darmanin": "centre",
    "Bruno Le Maire": "centre",
    "François Bayrou": "centre",
    "Jean Castex": "centre",
    "Xavier Bertrand": "right",
    "Michel Barnier": "right",
    "Jean Lassalle": "other",
    "Natacha Polony": "other",
    "Teddy Riner": "other",
    # 2017 and 2022 campaigns (historical backtest)
    "Emmanuel Macron": "centre",
    "Valérie Pécresse": "right",
    "François Fillon": "right",
    "Anne Hidalgo": "left",
    "Benoît Hamon": "left",
    "Arnaud Montebourg": "left",
    "Christiane Taubira": "left",
    "Jacques Cheminade": "other",
    "Jean-Frédéric Poisson": "far_right",  # rallied to Zemmour in 2022
    "Éric Ciotti": "right",
    "François Baroin": "right",
    "Philippe Juvin": "right",
    "Rachida Dati": "right",
    "Denis Payre": "right",
    "Jean-Christophe Lagarde": "centre",
    "Éric Piolle": "left",
    "Hélène Thouy": "other",
    "Alain Juppé": "right",
    "Nicolas Sarkozy": "right",
    "Jean-François Copé": "right",
    "Nathalie Kosciusko-Morizet": "right",
    "Michèle Alliot-Marie": "right",
    "Henri Guaino": "right",
    "Philippe de Villiers": "far_right",
    "Manuel Valls": "left",
    "Vincent Peillon": "left",
    "Martine Aubry": "left",
    "Cécile Duflot": "left",
    "Eva Joly": "left",
    "Pierre Larrouturou": "left",
    "Sylvia Pinel": "left",
    "Nicolas Hulot": "left",
    "Olivier Besancenot": "radical_left",
    "Rama Yade": "centre",
    "Charlotte Marchandise": "other",
}

# Labels used in poll tables that are not "First Last" or a surname.
NAME_ALIASES = {"NKM": "Nathalie Kosciusko-Morizet", "Villiers": "Philippe de Villiers"}


def bloc_of() -> dict[str, str]:
    """Candidate name -> bloc, for tracked and untracked candidates."""
    return {**EXTRA_BLOCS, **{c.name: c.bloc for c in CANDIDATES}}


def full_name_by_surname() -> dict[str, str]:
    """Map a surname ("Le Pen", "Mélenchon") to the full name.

    Some poll tables only show surnames, so this is used to restore the full
    name. "Le Pen" maps to Marine Le Pen (the only Le Pen candidate polled).
    """
    out: dict[str, str] = {}
    for name in bloc_of():
        _, _, last = name.partition(" ")
        out[last] = name
        out[name] = name
    out.update(NAME_ALIASES)
    return out
