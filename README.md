# French Political Risk 2027

[![tests](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/tests.yml/badge.svg)](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/tests.yml)
[![data](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/update-data.yml/badge.svg)](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/update-data.yml)

**Do markets price the 2027 French presidential election, and does free alternative data see it coming first?**

This project measures how the risk premium on French government debt (the **OAT–Bund spread**) and French bank stocks react to the presidential campaign. It looks at four families of political signals:

- **Polls**: voting intentions from about 10 pollsters, 2012 to today.
- **Prediction markets**: Polymarket (real money) and Manifold (play money).
- **Attention**: Wikipedia page views in French and English, Google searches, YouTube coverage.
- **Media**: news volume and tone (GDELT), and Wikipedia edit wars.

The 2017 and 2022 campaigns and the June 2024 dissolution serve as out-of-sample backtests.

> Status: the data pipeline is done, tested, and updated daily by GitHub Actions. The analysis notebooks are in progress (see [Roadmap](#roadmap)).

---

## 1. Research question and hypotheses

Markets priced a political risk premium on French debt in the 2017 campaign and after the 2024 dissolution. The usual explanation is that candidates with fiscally expansionary or euro-sceptic platforms raise the probability of a fiscal shock. This project makes that claim testable:

| # | Hypothesis | Main test |
|---|---|---|
| **H1** | A higher poll share of "anti-system" candidates (far right and radical left) widens the OAT–Bund spread, beyond what euro-area-wide risk explains. | Regression in first differences with HAC standard errors, rolling betas |
| **H2** | Prediction markets and attention data **lead** polls, and polls lead the spread. | Lead/lag cross-correlations, Granger causality (VAR) |
| **H3** | Campaign events (declarations, withdrawals, debates, legal rulings) move the spread and French banks. | Event study with abnormal changes |
| **H4** | International attention (English Wikipedia) matters more for the spread than domestic attention, because foreign investors hold about half of French debt. | Compare FR vs EN page-view coefficients |
| **H5** | The 2027 relationship looks like 2017 and 2022. | Same models re-estimated on past campaigns |

## 2. Data

All sources are free. Two optional keys (both free) unlock the official French yield API and YouTube.

### Market data

| Series | Source | Frequency |
|---|---|---|
| French 10y yield (TEC 10) | Banque de France: [Webstat API](https://webstat.banque-france.fr/) for recent data, [DBnomics](https://db.nomics.world/BDF/FM) mirror for history since 2004 | daily |
| German 10y yield (current Bund) | [Bundesbank SDMX API](https://api.statistiken.bundesbank.de/) | daily |
| EUR/CHF (flight-to-safety control) | ECB reference rate via Bundesbank | daily |
| FR / DE / IT 10y | [ECB Data Portal](https://data.ecb.europa.eu/), long-term interest rates | monthly |
| CAC 40, BNP Paribas, Société Générale, Crédit Agricole, Euro Stoxx Banks | Yahoo Finance | daily |

### Political and alternative data

| Signal | Source | Frequency | Why it matters |
|---|---|---|---|
| Voting intentions, 1st and 2nd round (2017, 2022, 2027) | English Wikipedia poll pages | per poll | The reference signal |
| Campaign events timeline | Same pages | per event | Event-study dates |
| Winner and qualification probabilities | [Polymarket](https://polymarket.com) Gamma and CLOB APIs | daily | Real-money, forward-looking |
| Le Pen win probability | [Manifold](https://manifold.markets) API | daily | Independent second market |
| Page views, French and English Wikipedia | [Wikimedia API](https://wikimedia.org/api/rest_v1/), human traffic only | daily | Domestic vs international attention |
| Edits, editors, reverts on candidate pages | MediaWiki API | daily | Edit wars flag controversies |
| News volume and tone, French-language press | [GDELT DOC 2.0](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/) | daily | Media salience and sentiment |
| Videos mentioning each candidate and their views | YouTube Data API v3 | daily | Covers news creators, now under Arcom's speaking-time rules |
| Official YouTube channel statistics | YouTube Data API v3 | daily snapshots | Audience growth |
| Search interest | Google Trends (`pytrends`) | daily / weekly | Voter curiosity |

### Design choices for alternative data

- **Legal and reproducible only.** Every source is an official API or open data. Scraping X, Instagram or TikTok would breach their terms of service, so those platforms are excluded.
- **Bluesky excluded.** Its post search requires authentication, and right-wing parties are largely absent from it, so it would give a biased sample.
- **YouTube channels identified by id, not by handle.** Handles can be squatted: `@ZemmourEric`, for example, is a parody channel. Only hand-checked channel ids are listed in `config.py`. The main YouTube measure is keyword-based coverage, which does not depend on channel lists.
- **History is accumulated.** GDELT only serves about 3 months and YouTube coverage is collected day by day. The daily job upserts new rows into `data/raw/`, so the dataset grows over the campaign.
- **Volume filters.** Polymarket contracts under 50k USD of volume are ignored, and cancelled Manifold limit orders are discarded.

## 3. Methodology

### 3.1 Building the variables

**Dependent variables**
- `spread_bp` = (TEC 10 − Bund 10y) × 100, in basis points.
- Excess return of French banks over the Euro Stoxx Banks index.

**Poll index**
1. Each poll scenario becomes a vector of first-round shares, aggregated by **political bloc** (`config.py`, 77 candidates mapped since 2012). The main variable is the `anti_system` share: far right, Frexit sovereignists and radical left.
2. Several scenarios of the same poll are averaged, so each poll counts once.
3. A daily poll average is built from a **rolling median over 14 days**, dated at the end of fieldwork. It is compared with a precision-weighted mean (weights ∝ √n) and a local-level **Kalman filter** that also estimates **house effects** per pollster.

**Attention and media**
- Log page views, GDELT share of coverage (`articles / norm`), YouTube views. All are normalised per candidate and aggregated by bloc like the polls.
- Google Trends batches are chain-linked through a common anchor term (`trends.rescale_batches`), because each request is normalised separately.
- A **composite attention index** is the first principal component of the standardised attention series. It reduces noise and avoids cherry-picking a single source.

### 3.2 Econometrics

| Step | Why |
|---|---|
| ADF and KPSS tests on every series | Yields, spreads and poll shares are persistent. Regressing levels on levels produces **spurious correlations**, so all models use **first differences** at weekly frequency. |
| Δspread_t = α + β·Δpoll_t + γ'·Δcontrols_t + ε_t | Controls: Italy–Germany spread, Euro Stoxx Banks, EUR/CHF, Bund level. They strip out euro-area and rates-level moves. **Newey–West** standard errors handle autocorrelation. |
| Rolling 26-week β | Is the market more sensitive to polls as the election gets closer? |
| Cross-correlations and **Granger causality** in a VAR (lags chosen by AIC/BIC) | Ordering of prediction markets, attention, media, polls and spread (H2). |
| **Event study**: constant-mean model, estimation window [−60, −11] days, event window [−1, +3] | Abnormal spread and bank moves around campaign events (H3). |
| Same pipeline on 2017 and 2022, plus the June 2024 dissolution | Out-of-sample check (H5). |
| Multiple-testing correction (Benjamini–Hochberg) | Many signals are tested, so some will look significant by chance. |

### 3.3 Known limitations

- **Timing mismatch**: TEC 10 is fixed around 10:00 CET while the Bund yield is end-of-day. Weekly aggregation reduces this noise.
- **Polls are not daily**, they have pollster-specific biases, and Wikipedia transcriptions can contain errors.
- **Confounders**: ECB policy (TPI), budget news and rating actions also move the spread. Controls absorb euro-area moves but not French fiscal news. The event study helps separate the two.
- **Prediction markets**: limited liquidity on minor candidates and a mostly non-French trader base (Polymarket access is restricted in France). Manifold uses play money.
- **Attention is not support**: page views and news volume rise for scandals as well as momentum. GDELT tone and Wikipedia reverts help tell them apart, imperfectly.
- **Google Trends** is sampled and re-normalised on every request, and it rate-limits CI runners, so its series has gaps.
- Few independent campaigns (2017, 2022, 2027): results are **evidence, not proof** of a causal effect.

## 4. Repository structure

```
french-political-risk-2027/
├── src/fpr/
│   ├── config.py            # candidates, blocs, series ids, endpoints, channel ids
│   ├── http.py              # session with retries and User-Agent
│   ├── storage.py           # incremental CSV upserts in data/raw/
│   └── collect/
│       ├── rates.py         # TEC 10, Bund, EUR/CHF, ECB monthly, OAT-Bund spread
│       ├── polls.py         # Wikipedia poll tables -> tidy long format + events
│       ├── polymarket.py    # Polymarket price histories
│       ├── manifold.py      # Manifold bets -> daily probability
│       ├── pageviews.py     # Wikipedia page views (FR, EN) and edit activity
│       ├── news.py          # GDELT news volume and tone
│       ├── youtube.py       # YouTube coverage and channel statistics
│       ├── trends.py        # Google Trends with batch chain-linking
│       └── equities.py      # CAC 40, French banks, controls
├── scripts/collect.py       # CLI: collect all or some sources
├── tests/                   # offline tests on recorded API responses
├── data/raw/                # collected data (updated daily by GitHub Actions)
└── .github/workflows/       # tests and daily data update
```

Each collector separates **pure parsers** (`parse_*`, unit-tested on recorded API responses, see `tests/fixtures/README.md`) from **network fetchers** (`fetch_*`). The test suite therefore runs offline and in CI. The poll parser is validated on the full 2017, 2022 and 2027 pages: about 17,000 rows, every candidate mapped to a bloc, first-round scenarios summing to between 93% and 106%.

## 5. Quick start

```bash
git clone https://github.com/Charleslez114/french-political-risk-2027.git
cd french-political-risk-2027
pip install -e ".[all]"

# Optional free keys
export WEBSTAT_API_KEY=...   # webstat.banque-france.fr, for French yields after mid-2026
export YOUTUBE_API_KEY=...   # Google Cloud console, YouTube Data API v3

python scripts/collect.py                              # everything
python scripts/collect.py --sources rates polls news   # a subset
pytest                                                 # offline test suite
```

For the daily GitHub Actions job, add the keys as repository secrets: Settings → Secrets and variables → Actions.

| Output in `data/raw/` | Content |
|---|---|
| `spread_oat_bund.csv`, `yields_daily.csv`, `fx_eurchf.csv`, `yields_monthly_ecb.csv` | Rates and controls |
| `equities.csv` | Daily closes |
| `polls.csv`, `campaign_events.csv` | Polls (long format) and event timeline |
| `polymarket.csv`, `manifold.csv` | Market-implied probabilities |
| `wikipedia_pageviews.csv`, `wikipedia_edits.csv` | Attention and controversy |
| `news_gdelt.csv` | Article counts, total French-language volume, tone |
| `youtube_coverage.csv`, `youtube_channels.csv` | Video coverage and channel statistics |
| `google_trends.csv` | Search interest |

## Roadmap

**Data**
- [x] Rates, equities, FX control
- [x] Polls and campaign events (2017, 2022, 2027)
- [x] Polymarket, Manifold
- [x] Wikipedia page views (FR and EN) and edit activity
- [x] GDELT news volume and tone, YouTube coverage, Google Trends
- [x] Offline test suite and daily automated update
- [ ] Arcom speaking time of candidates on TV and radio (open data on data.gouv.fr: 2022 available for the backtest, 2027 once published)
- [ ] Sponsorships ("parrainages") published by the Conseil constitutionnel (February–March 2027)
- [ ] Headline sentiment with a French language model (CamemBERT) on GDELT article titles, compared with GDELT's dictionary-based tone
- [ ] "Fiscal promise index": cost of each programme from published costings, and an NLP score of fiscal commitments in manifestos

**Analysis**
- [ ] `01_data_quality.ipynb`: coverage, missing data, poll counts by pollster
- [ ] `02_poll_aggregation.ipynb`: rolling median vs Kalman filter, house effects
- [ ] `03_spread_regressions.ipynb`: H1 and H4
- [ ] `04_lead_lag.ipynb`: H2, cross-correlations, Granger causality
- [ ] `05_event_study.ipynb`: H3, campaign events and the June 2024 dissolution
- [ ] `06_backtest_2017_2022.ipynb`: H5
- [ ] Streamlit dashboard tracking the campaign until April 2027

## Data licences

Wikipedia content is CC BY-SA 4.0. Banque de France, Bundesbank and ECB data are subject to their re-use terms and must be cited. GDELT data is open with attribution. Polymarket, Manifold, YouTube and Yahoo Finance data are used for non-commercial research only, under their API terms.

## Author

Charles, student in quantitative finance. Feedback and issues welcome.
