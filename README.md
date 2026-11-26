# French Political Risk 2027

[![tests](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/tests.yml/badge.svg)](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/tests.yml)

**Do markets price the 2027 French presidential election, and does free alternative data see it coming first?**

This project measures how the risk premium on French government debt (the **OAT–Bund spread**) and French bank stocks react to the presidential campaign. It looks at three political signals: voting-intention polls, prediction markets, and online attention (Wikipedia and Google). The 2017 and 2022 campaigns and the June 2024 dissolution serve as out-of-sample backtests.

> Status: data collection pipeline is done and tested. The analysis notebooks are in progress (see [Roadmap](#roadmap)).

---

## 1. Research question and hypotheses

Markets priced a political risk premium on French debt in the 2017 campaign and after the 2024 dissolution. The usual explanation is that candidates with fiscally expansionary or euro-sceptic platforms raise the probability of a fiscal shock. This project makes that claim testable:

| # | Hypothesis | Main test |
|---|---|---|
| **H1** | A higher poll share of "anti-system" candidates (far right and radical left) widens the OAT–Bund spread, beyond what euro-area-wide risk explains. | Regression in first differences with HAC standard errors, rolling betas |
| **H2** | Prediction markets and online attention **lead** polls, and polls lead the spread. | Lead/lag cross-correlations, Granger causality (VAR) |
| **H3** | Campaign events (declarations, withdrawals, debates, legal rulings) move the spread and French banks. | Event study with abnormal changes |
| **H4** | The 2027 relationship looks like 2017 and 2022. | Same models re-estimated on past campaigns |

## 2. Data

All sources are free. Only the official Banque de France API needs a (free) key.

| Signal | Source | Frequency | Collector |
|---|---|---|---|
| French 10y yield (TEC 10) | Banque de France — [Webstat API](https://webstat.banque-france.fr/) (recent) and [DBnomics](https://db.nomics.world/BDF/FM) mirror (history since 2004) | daily | `rates.py` |
| German 10y yield (current Bund) | [Bundesbank SDMX API](https://api.statistiken.bundesbank.de/) | daily | `rates.py` |
| FR / DE / IT 10y (control, fallback) | [ECB Data Portal](https://data.ecb.europa.eu/) — long-term interest rates | monthly | `rates.py` |
| CAC 40, French banks, Euro Stoxx Banks | Yahoo Finance (`yfinance`) | daily | `equities.py` |
| Voting intentions (1st and 2nd round) | English Wikipedia poll pages (2017, 2022, 2027), ~10 pollsters | per poll | `polls.py` |
| Campaign events | Same Wikipedia pages (timeline rows) | per event | `polls.py` |
| Prediction markets | [Polymarket](https://polymarket.com) Gamma and CLOB APIs: winner and 2nd-round qualification | daily | `polymarket.py` |
| Online attention | [Wikimedia pageviews](https://wikimedia.org/api/rest_v1/), French Wikipedia, human traffic only | daily | `pageviews.py` |
| Search interest | Google Trends (`pytrends`), France | daily / weekly | `trends.py` |

Social network audiences (X, Instagram, TikTok) are **deliberately excluded**. Scraping them breaches the platforms' terms of service, and follower counts mostly measure fame rather than voting intention.

## 3. Methodology

### 3.1 Building the variables

**Dependent variables**
- `spread_bp` = (TEC 10 − Bund 10y) × 100, in basis points.
- Excess return of French banks (BNP Paribas, Société Générale, Crédit Agricole) over the Euro Stoxx Banks index.

**Poll index**
1. Each poll scenario becomes a vector of first-round shares, aggregated by **political bloc** (`config.py`). The main variable is the `anti_system` share: far right plus radical left.
2. Several scenarios of the same poll are averaged, so each poll counts once.
3. A daily poll average is built from a **rolling median over 14 days**, dated at the end of fieldwork. The median limits the influence of outlier polls. It is compared with a precision-weighted mean (weights ∝ √n) and a local-level **Kalman filter** that also estimates **house effects** per pollster.

**Market-implied probabilities**
- The Polymarket YES price is read as a probability. Contracts under 50k USD of volume are ignored because their prices are noise.

**Attention**
- Log page views and Google Trends indices, normalised per candidate. Trends batches are chain-linked through a common anchor term (`trends.rescale_batches`), because each request is normalised separately.

### 3.2 Econometrics

| Step | Why |
|---|---|
| ADF and KPSS tests on every series | Yields, spreads and poll shares are persistent. Regressing levels on levels produces **spurious correlations**, so all models use **first differences** at weekly frequency. |
| Δspread_t = α + β·Δpoll_t + γ'·Δcontrols_t + ε_t | Controls: Italy–Germany spread, Euro Stoxx Banks, Bund level. They strip out euro-area and rates-level moves. **Newey–West** standard errors handle autocorrelation. |
| Rolling 26-week β | Is the market more sensitive to polls as the election gets closer? |
| Cross-correlations and **Granger causality** in a VAR (lags chosen by AIC/BIC) | Ordering of Polymarket, attention, polls and spread (H2). |
| **Event study**: constant-mean model, estimation window [−60, −11] days, event window [−1, +3] | Abnormal spread and bank moves around campaign events (H3). |
| Same pipeline on 2017 and 2022, plus the June 2024 dissolution | Out-of-sample check (H4). |

### 3.3 Known limitations

- **Timing mismatch**: TEC 10 is fixed around 10:00 CET while the Bund yield is end-of-day. Weekly aggregation reduces this noise.
- **Polls are not daily**, they have pollster-specific biases, and Wikipedia transcriptions can contain errors. The rolling median and house-effect estimates mitigate but do not remove this.
- **Confounders**: ECB policy (TPI), budget news and rating actions also move the spread. Controls absorb euro-area moves but not French fiscal news. The event study helps separate the two.
- **Polymarket**: limited liquidity on minor candidates, and a bettor population that is mostly non-French (access is restricted in France).
- **Google Trends** is sampled and re-normalised on every request, so daily values are noisy.
- Few independent campaigns (2017, 2022, 2027): results are **evidence, not proof** of a causal effect.

## 4. Repository structure

```
french-political-risk-2027/
├── src/fpr/
│   ├── config.py            # candidates, political blocs, series ids, endpoints
│   ├── http.py              # session with retries and User-Agent
│   ├── storage.py           # incremental CSV upserts in data/raw/
│   └── collect/
│       ├── rates.py         # TEC 10, Bund, ECB monthly, OAT-Bund spread
│       ├── polls.py         # Wikipedia poll tables -> tidy long format + events
│       ├── polymarket.py    # prediction-market price histories
│       ├── pageviews.py     # Wikipedia page views
│       ├── trends.py        # Google Trends with batch chain-linking
│       └── equities.py      # CAC 40, French banks, controls
├── scripts/collect.py       # CLI: collect all or some sources
├── tests/                   # offline tests on real API responses (fixtures)
├── data/raw/                # collected data (updated daily by GitHub Actions)
└── .github/workflows/       # tests and daily data update
```

Each collector separates **pure parsers** (`parse_*`, unit-tested on recorded API responses) from **network fetchers** (`fetch_*`). The test suite therefore runs offline and in CI.

## 5. Quick start

```bash
git clone https://github.com/Charleslez114/french-political-risk-2027.git
cd french-political-risk-2027
pip install -e ".[all]"

# Optional, for the latest French yields (free key at webstat.banque-france.fr)
export WEBSTAT_API_KEY=...

python scripts/collect.py                         # everything
python scripts/collect.py --sources rates polls   # a subset
pytest                                            # offline test suite
```

Outputs go to `data/raw/`: `spread_oat_bund.csv`, `yields_daily.csv`, `polls.csv`, `campaign_events.csv`, `polymarket.csv`, `wikipedia_pageviews.csv`, `google_trends.csv`, `equities.csv`.

## Roadmap

- [x] Data collection: rates, polls, campaign events, Polymarket, Wikipedia, Google Trends, equities
- [x] Offline test suite on real API responses
- [x] Daily automated data update (GitHub Actions)
- [ ] `01_data_quality.ipynb`: coverage, missing data, poll counts by pollster
- [ ] `02_poll_aggregation.ipynb`: rolling median vs Kalman filter, house effects
- [ ] `03_spread_regressions.ipynb`: H1, stationarity, HAC regressions, rolling betas
- [ ] `04_lead_lag.ipynb`: H2, cross-correlations, Granger causality
- [ ] `05_event_study.ipynb`: H3, campaign events and the June 2024 dissolution
- [ ] `06_backtest_2017_2022.ipynb`: H4
- [ ] Streamlit dashboard tracking the campaign until April 2027

## Data licences

Wikipedia content is CC BY-SA 4.0. Banque de France, Bundesbank and ECB data are subject to their re-use terms and must be cited. Polymarket and Yahoo Finance data are used for non-commercial research only.

## Author

Charles, student in quantitative finance. Feedback and issues welcome.
