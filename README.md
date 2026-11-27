# French Political Risk 2027

[![tests](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/tests.yml/badge.svg)](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/tests.yml)
[![data](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/update-data.yml/badge.svg)](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/update-data.yml)
[![site](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/site.yml/badge.svg)](https://github.com/Charleslez114/french-political-risk-2027/actions/workflows/site.yml)

**[Live dashboard](https://charleslez114.github.io/french-political-risk-2027/)** (all collected data and results, updated daily) · **[Full results report](reports/ANALYSIS.md)**

**Do markets price the 2027 French presidential election, and does free alternative data see it coming first?**

This project measures how the risk premium on French government debt (the **OAT–Bund spread**) and French bank stocks react to the presidential campaign. It looks at four families of political signals:

- **Polls**: voting intentions from about 10 pollsters, 2012 to today.
- **Prediction markets**: Polymarket (real money) and Manifold (play money).
- **Attention**: Wikipedia page views in French and English, Google searches, YouTube coverage.
- **Media**: news volume and tone (GDELT), and Wikipedia edit wars.

The 2017 and 2022 campaigns and the June 2024 dissolution serve as out-of-sample backtests.

The project has two stages:

1. **Explain**: identify the causal effect of political news on the spread, including on its tails (Section 3.2).
2. **Forecast**: a probabilistic forecasting system for the spread, with an **election-scenario engine** driven by prediction-market probabilities (Section 3.3).

> Status: data collection, Stage 1 and Stage 2 are implemented, tested (85 offline tests) and re-run every day by GitHub Actions, which also republishes the dashboard.

## Key results so far

Numbers from the latest run; every table is in [`reports/ANALYSIS.md`](reports/ANALYSIS.md) and on the [dashboard](https://charleslez114.github.io/french-political-risk-2027/).

- **Polls are priced, events are not.** A 1-point surprise in the anti-system poll share moves the spread by **+0.01 bp** (95% CI −0.15 to +0.17, 298 publication days, placebo tests flat). By contrast, the **June 2024 dissolution** widened the spread by **+13.9 bp** in five days (t = 4.9) and cost French banks **−6.4%** against euro-area banks (t = −4.8). The 2017 first round produced a **−19.9 bp** relief rally (t = −2.6).
- **No stable long-run link between polls and the spread.** The long-run slope is −1.5 bp per point in 2017, −0.2 in 2022 (not cointegrated) and −2.1 in 2027, with wrong signs and unstable magnitudes. None of the poll, attention or Granger tests survive the Benjamini–Hochberg correction. Polls and attention are linked: weekly poll changes Granger-cause English Wikipedia page views (p = 0.001), and the reverse is borderline (p = 0.05).
- **Forecasting: modest gains at short horizons only.** ARIMA–GARCH and the Bayesian VAR beat the random walk by **3–4% in CRPS at 1 week** (Diebold–Mariano p ≈ 0.09–0.11, so not significant at 5%). The random walk is best at 13 weeks, and dynamic Nelson–Siegel does not beat it on the 10-year yield. The GARCH 95% VaR passes the Kupiec and Christoffersen tests at every horizon.
- **Election scenarios are driven by assumptions, so they are shown as a range.** With Polymarket at 45% for a far-right win, the expected spread after the election is **88 bp** using the June 2024 analogue and **174 bp** using Italy 2018. The probability of exceeding 150 bp goes from **3%** to **59%** depending on the analogue.

These results are evidence about a short sample, not proof. Section 3.4 lists the limitations.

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
| **H6** | Political risk shows up in the **tails** of spread changes more than in their mean. | Quantile regression, tail dependence with copulas |
| **H7** | Political signals improve **probabilistic** forecasts of the spread over a random walk. | Walk-forward evaluation, CRPS, Diebold–Mariano test |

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
3. The main poll signal comes from a **Kalman filter** (state-space model). The "true" voting intention is a hidden state following a random walk. Each published poll is a noisy measurement of it, with a sampling variance that depends on the sample size, plus a **house effect** for each pollster, estimated jointly. A 14-day rolling median serves as a simple benchmark.

**Attention and media**
- Log page views, GDELT share of coverage (`articles / norm`), YouTube views. All are normalised per candidate and aggregated by bloc like the polls.
- Google Trends batches are chain-linked through a common anchor term (`trends.rescale_batches`), because each request is normalised separately.
- A **composite attention index** is the first principal component of the standardised attention series. It reduces noise and avoids cherry-picking a single source.

### 3.2 Stage 1: explaining the spread

The spread moves for many reasons (ECB policy, budget news, ratings), and polls arrive at irregular dates. A simple correlation would prove nothing. The methods below aim to **isolate the political component** of the spread, from the most robust to the most exploratory.

**a. Identification through poll surprises (core result)**
- A poll **surprise** is the gap between a newly published poll and the Kalman-filter expectation on the eve of its publication.
- The spread change is then measured in a **narrow window** around the publication date, and regressed on the surprise, controlling for Bund, Italian spread and EUR/CHF moves.
- This is the high-frequency identification used for central-bank announcements: within a narrow window few other things move, so the effect can be read as **causal**. The expected part of a poll is already priced, so only the surprise should move markets.

**b. Long-run relationship: cointegration**
- ADF and KPSS tests on every series. Regressing non-stationary levels on each other produces **spurious correlations**.
- If the spread and the anti-system share are both I(1), test for **cointegration** (Engle–Granger, Johansen). If they are cointegrated, an **error-correction model** gives the long-run elasticity ("+1 poll point = +x bp of spread") and the speed of return to equilibrium.
- Otherwise: regression in weekly first differences, with **Newey–West** standard errors.

**c. Dynamics: who leads whom**
- **VAR and Granger causality** (lags chosen by AIC/BIC): do Polymarket, attention and media lead the polls, and the polls lead the spread? (H2, H4)
- **Local projections** (Jordà, 2005): response of the spread to a poll shock at horizons of 1 to 8 weeks. They are more robust to misspecification than VAR impulse responses.

**d. Event study**
- Constant-mean model, estimation window [−60, −11] days, event window [−1, +3]. Abnormal spread and French bank moves around campaign events and the June 2024 dissolution (H3).

**e. Tail risk (H6)**
- **Quantile regression**: does a political shock move the 95th percentile of spread changes more than the median?
- **Copulas**: tail dependence between poll surprises and spread shocks (Gaussian vs Student-t, Clayton and Gumbel copulas). A Gaussian copula has no tail dependence, so a better fit of the t or Gumbel copula is evidence of a joint-crash risk.

**f. Regimes**
- Rolling 26-week β: is the market more sensitive to polls as the election gets closer?
- **Markov-switching regression**: does the market ignore politics in calm periods and price it only in stress regimes (2017, June 2024)?

**g. Robustness**
- Same pipeline re-estimated on 2017 and 2022 (H5).
- **Benjamini–Hochberg** correction, because many signals are tested and some will look significant by chance.

### 3.3 Stage 2: forecasting system

Forecasting the **level** of the OAT yield is notoriously hard: a random walk is very difficult to beat. The system therefore forecasts what is forecastable.

**Target**
- The **OAT–Bund spread**, not the raw OAT yield. The yield is mostly driven by the ECB and the Bund, while the spread is the French-specific part where political data has an edge.
- Its **full distribution**, not a single number. For example: "80% probability that the spread stays between 65 and 95 bp, 5% risk above 120 bp". This is directly usable for risk management.
- Horizons from 1 week to election day (April 2027).

**Models**

| Model | Role |
|---|---|
| Random walk, AR(1), historical mean | **Benchmarks**: every other model must beat them |
| ARIMA–GARCH | Level and volatility of the spread |
| Bayesian VAR with political variables | Joint dynamics of spread, polls and markets, with shrinkage to avoid overfitting |
| Dynamic Nelson–Siegel | Whole OAT curve summarised by three factors (level, slope, curvature), each forecast separately |
| Quantile gradient boosting | Non-linear use of alternative data, producing forecast intervals |

**Election-scenario engine**

The distribution of the spread after the election is a **mixture of scenarios**:

```
P(spread) = Σ_i P(candidate i wins) × P(spread | candidate i wins)
```

- The weights P(candidate *i* wins) come from **Polymarket** (and Manifold as a cross-check), updated daily.
- The conditional distributions P(spread | *i* wins) are calibrated on precedents: the 2017 campaign, the June 2024 dissolution and Italy in 2018 (M5S–Lega government), with expert stress scenarios as a complement.
- Output, updated live: expected spread, intervals and tail risk. For example: "expected spread 85 bp, but a 150 bp tail in the Le Pen scenario".

**Evaluation**
- **Walk-forward validation**: the model is re-estimated at each date using only data available at that date, which rules out look-ahead bias.
- Point forecasts: RMSE and MAE. Distributions: **pinball loss** and **CRPS**.
- **Diebold–Mariano test** against the random walk.
- Backtest of the spread's Value-at-Risk with the **Kupiec** and **Christoffersen** tests.

### 3.4 Known limitations

- **Timing mismatch**: TEC 10 is fixed around 10:00 CET while the Bund yield is end-of-day. Weekly aggregation reduces this noise.
- **Polls are not daily**, they have pollster-specific biases, and Wikipedia transcriptions can contain errors.
- **Confounders**: budget news and rating actions also move the spread. Controls absorb euro-area moves but not French fiscal news. The surprise design and the event study help separate the two.
- **Regime break**: since 2022 the ECB's Transmission Protection Instrument (TPI) can cap spread widening, so pre-2022 data is not fully comparable. Models include a post-2022 regime.
- **Few events**: three elections and one dissolution. Models stay parsimonious and the results are **evidence, not proof**.
- **Prediction markets**: limited liquidity on minor candidates and a mostly non-French trader base (Polymarket access is restricted in France). Manifold uses play money.
- **Attention is not support**: page views and news volume rise for scandals as well as momentum. GDELT tone and Wikipedia reverts help tell them apart, imperfectly.
- **Google Trends** is sampled and re-normalised on every request, and it rate-limits CI runners, so its series has gaps.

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
│   ├── analysis/            # Stage 1
│   │   ├── data.py          # analysis-ready series, data cleaning
│   │   ├── kalman.py        # poll aggregation with house effects
│   │   ├── surprises.py     # high-frequency identification
│   │   ├── timeseries.py    # unit roots, ECM, Granger, local projections, quantiles, Markov switching, BH
│   │   ├── events.py        # event study
│   │   ├── copulas.py       # Gaussian, Student-t, Clayton, Gumbel by maximum likelihood
│   │   └── stage1.py        # pipeline
│   ├── forecast/            # Stage 2
│   │   ├── models.py        # benchmarks, ARIMA-GARCH, Bayesian VAR, quantile boosting
│   │   ├── nelson_siegel.py # dynamic Nelson-Siegel curve model
│   │   ├── evaluation.py    # walk-forward, CRPS, Diebold-Mariano, Kupiec, Christoffersen
│   │   ├── scenarios.py     # election-scenario engine
│   │   └── stage2.py        # pipeline
│   └── report/              # reports/ANALYSIS.md and the dashboard
├── scripts/collect.py       # CLI: collect all or some sources
├── scripts/run_analysis.py  # CLI: run Stage 1 and 2, write reports/ and site/
├── tests/                   # offline tests on recorded API responses
├── data/raw/                # collected data (updated daily by GitHub Actions)
├── reports/                 # ANALYSIS.md, results.json, tables/*.csv (regenerated daily)
└── .github/workflows/       # tests, daily data update + analysis, dashboard deployment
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

python scripts/collect.py                              # collect everything
python scripts/collect.py --sources rates polls news   # a subset
python scripts/run_analysis.py                         # Stage 1 + 2, reports/ and site/index.html (~5 min)
python scripts/run_analysis.py --no-forecast           # Stage 1 only (~10 s)
pytest                                                 # offline test suite
```

For the daily GitHub Actions job, add the keys as repository secrets: Settings → Secrets and variables → Actions.
The dashboard is deployed by the `site` workflow once GitHub Pages is enabled: Settings → Pages → Source: **GitHub Actions**.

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
| `tec_curve.csv` | French yield curve, 1 to 30 years |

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

**Stage 1: explaining the spread**
- [x] Data cleaning (one-day source errors) and analysis-ready panel
- [x] Kalman poll aggregation with house effects
- [x] Poll surprises with placebo tests (core result)
- [x] Unit roots, cointegration and error-correction models by campaign (H1)
- [x] Granger causality and local projections (H2, H4)
- [x] Event study: elections, dissolution, government collapses, 2027 campaign timeline (H3)
- [x] Quantile regression and copulas (H6)
- [x] Markov-switching regimes, Benjamini–Hochberg correction

**Stage 2: forecasting system**
- [x] French yield curve (TEC 1 to 30 years) and dynamic Nelson–Siegel model
- [x] Benchmarks and walk-forward evaluation (CRPS, Diebold–Mariano, Kupiec, Christoffersen)
- [x] ARIMA–GARCH, Bayesian VAR, quantile gradient boosting (H7)
- [x] Election-scenario engine driven by Polymarket, with analogue sensitivity
- [x] Interactive dashboard on GitHub Pages, rebuilt daily

**Next**
- [ ] Webstat key for French yields after June 2026, so the spread covers the full 2027 campaign
- [ ] Re-run the surprise design with Polymarket price jumps as the political shock
- [ ] Poll surprise per bloc (far right vs radical left) and per pollster
- [ ] Arcom speaking time, sponsorships ("parrainages"), headline sentiment with CamemBERT

## Data licences

Wikipedia content is CC BY-SA 4.0. Banque de France, Bundesbank and ECB data are subject to their re-use terms and must be cited. GDELT data is open with attribution. Polymarket, Manifold, YouTube and Yahoo Finance data are used for non-commercial research only, under their API terms.

## Author

Charles, student in quantitative finance. Feedback and issues welcome.
