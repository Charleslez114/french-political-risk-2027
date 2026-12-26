# Analysis report

_Generated automatically on 2026-12-26T01:21+00:00 UTC by `scripts/run_analysis.py`. Do not edit by hand._

Latest spread: **70 bp** (2026-06-19). Anti-system first-round share (Kalman, real time): **57.1%** (2026-12-16).

## Stage 1: explaining the spread

### Poll aggregation (Kalman filter)

| election | q | tau2 | n_polls |
|---|---|---|---|
| 2017 | 0.200 | 0.000 | 251.000 |
| 2022 | 0.200 | 0.000 | 333.000 |
| 2027 | 0.050 | 2.000 | 84.000 |

### a. Poll surprises (high-frequency identification)

Spread change over [publication − 1, publication + 1] days on the poll surprise (percentage points of anti-system share), n = 298 publication days, R² = 0.026.

| variable | coef | se | t | p | ci_low | ci_high |
|---|---|---|---|---|---|---|
| surprise | 0.013 | 0.081 | 0.162 | 0.872 | -0.146 | 0.172 |
| d_bund | -0.018 | 0.048 | -0.381 | 0.703 | -0.113 | 0.076 |
| d_eurchf_pct | -1.019 | 0.601 | -1.696 | 0.090 | -2.196 | 0.159 |

Placebo (surprises moved to other dates):

| shift_days | coef | p | n |
|---|---|---|---|
| -20 | -0.082 | 0.338 | 297 |
| -10 | -0.018 | 0.731 | 295 |
| 10 | -0.006 | 0.933 | 293 |
| 20 | 0.026 | 0.695 | 293 |

### b. Cointegration and error-correction model (weekly, by campaign)

Long-run relation: spread = α + β·poll + δ·(Italy–Germany spread).

| campaign | weeks | eg_p | cointegrated | long_run_beta_bp_per_pt | ecm_gamma | ecm_gamma_p | short_run_beta | short_run_p | half_life_weeks |
|---|---|---|---|---|---|---|---|---|---|
| 2017 | 67 | 0.003 | True | -1.456 | -0.425 | 0.000 | -0.399 | 0.363 | 1.254 |
| 2022 | 233 | 0.571 | False | -0.160 | -0.097 | 0.012 | 0.202 | 0.375 | 6.795 |
| 2027 | 168 | 0.008 | True | -2.005 | -0.181 | 0.000 | -0.059 | 0.844 | 3.465 |

Unit-root tests:

| series | form | n | adf_p | kpss_p | verdict |
|---|---|---|---|---|---|
| spread_bp | level | 546 | 0.358 | 0.010 | unit root |
| spread_bp | diff | 545 | 0.000 | 0.100 | stationary |
| bund_10y | level | 573 | 0.966 | 0.010 | unit root |
| bund_10y | diff | 572 | 0.000 | 0.100 | stationary |
| poll_2017 | level | 68 | 0.279 | 0.100 | ambiguous |
| poll_2017 | diff | 67 | 0.000 | 0.100 | stationary |
| poll_2022 | level | 234 | 0.164 | 0.010 | unit root |
| poll_2022 | diff | 233 | 0.000 | 0.100 | stationary |
| poll_2027 | level | 169 | 0.060 | 0.010 | unit root |
| poll_2027 | diff | 168 | 0.000 | 0.100 | stationary |

### First differences with attention terms (H1, H4)

n = 468 weeks, R² = 0.104, Newey–West standard errors.

| variable | coef | se | t | p | ci_low | ci_high |
|---|---|---|---|---|---|---|
| d_poll | -0.000 | 0.164 | -0.003 | 0.998 | -0.323 | 0.322 |
| d_bund_bp | -0.055 | 0.028 | -1.953 | 0.051 | -0.109 | 0.000 |
| d_it_de | 0.085 | 0.022 | 3.898 | 0.000 | 0.042 | 0.127 |
| d_eurchf_pct | -0.950 | 0.362 | -2.624 | 0.009 | -1.659 | -0.240 |
| d_log_views_fr_anti_system | 0.103 | 0.604 | 0.171 | 0.864 | -1.081 | 1.288 |
| d_log_views_en_anti_system | 1.006 | 0.841 | 1.196 | 0.232 | -0.643 | 2.655 |

### c. Granger causality (p-values, row causes column)

VAR lag order (AIC): 2.

| cause | d_spread | d_poll | d_log_views_fr_anti_system | d_log_views_en_anti_system |
|---|---|---|---|---|
| d_spread |  | 0.441 | 0.203 | 0.014 |
| d_poll | 0.188 |  | 0.211 | 0.001 |
| d_log_views_fr_anti_system | 0.445 | 0.464 |  | 0.118 |
| d_log_views_en_anti_system | 0.314 | 0.050 | 0.685 |  |

### c. Local projections: response of the spread (bp) to +1 pt of anti-system share

| h | coef | se | low | high | p | n |
|---|---|---|---|---|---|---|
| 0 | 0.040 | 0.174 | -0.302 | 0.381 | 0.821 | 462 |
| 1 | 0.341 | 0.258 | -0.164 | 0.846 | 0.186 | 461 |
| 2 | 0.038 | 0.256 | -0.465 | 0.541 | 0.882 | 460 |
| 3 | 0.059 | 0.326 | -0.581 | 0.698 | 0.857 | 459 |
| 4 | -0.040 | 0.342 | -0.711 | 0.631 | 0.907 | 458 |
| 5 | -0.056 | 0.450 | -0.938 | 0.826 | 0.901 | 457 |
| 6 | -0.037 | 0.508 | -1.033 | 0.958 | 0.941 | 456 |
| 7 | 0.030 | 0.512 | -0.973 | 1.033 | 0.953 | 455 |
| 8 | -0.068 | 0.519 | -1.085 | 0.948 | 0.895 | 454 |

### d. Event study (CAR over [−1, +3] trading days)

| date | event | series | car | t | p |
|---|---|---|---|---|---|
| 2017-04-23 | 2017 presidential, first round (Macron and Le Pen qualify) | spread_bp | -19.94 | -2.56 | 0.01 |
| 2017-05-07 | 2017 presidential, second round (Macron elected) | spread_bp | -2.05 | -0.28 | 0.78 |
| 2022-04-10 | 2022 presidential, first round | spread_bp | -6.00 | -1.31 | 0.19 |
| 2022-04-24 | 2022 presidential, second round (Macron re-elected) | spread_bp | 1.30 | 0.26 | 0.80 |
| 2024-06-09 | Dissolution of the National Assembly announced | spread_bp | 13.90 | 4.90 | 0.00 |
| 2024-06-30 | 2024 legislative election, first round | spread_bp | -11.30 | -2.03 | 0.04 |
| 2024-07-07 | 2024 legislative election, second round | spread_bp | -6.30 | -1.13 | 0.26 |
| 2024-12-04 | Barnier government brought down by a censure motion | spread_bp | -9.30 | -1.79 | 0.07 |
| 2025-03-31 | Marine Le Pen is barred from running for public office for five years. | spread_bp | 5.10 | 1.12 | 0.26 |
| 2025-09-08 | Bayrou government loses a confidence vote | spread_bp | -6.20 | -2.14 | 0.03 |
| 2026-05-22 | Gabriel Attal announces his candidacy. | spread_bp | -2.90 | -0.43 | 0.67 |
| 2017-04-23 | 2017 presidential, first round (Macron and Le Pen qualify) | bank_excess_pct | 3.42 | 1.87 | 0.06 |
| 2017-05-07 | 2017 presidential, second round (Macron elected) | bank_excess_pct | -2.08 | -1.15 | 0.25 |
| 2022-04-10 | 2022 presidential, first round | bank_excess_pct | 3.84 | 1.52 | 0.13 |
| 2022-04-24 | 2022 presidential, second round (Macron re-elected) | bank_excess_pct | 3.39 | 1.12 | 0.26 |
| 2024-06-09 | Dissolution of the National Assembly announced | bank_excess_pct | -6.37 | -4.76 | 0.00 |
| 2024-06-30 | 2024 legislative election, first round | bank_excess_pct | 2.84 | 1.30 | 0.19 |
| 2024-07-07 | 2024 legislative election, second round | bank_excess_pct | -0.07 | -0.03 | 0.97 |
| 2024-12-04 | Barnier government brought down by a censure motion | bank_excess_pct | 3.61 | 1.84 | 0.07 |
| 2025-03-31 | Marine Le Pen is barred from running for public office for five years. | bank_excess_pct | 0.26 | 0.16 | 0.87 |
| 2025-09-08 | Bayrou government loses a confidence vote | bank_excess_pct | 1.67 | 1.18 | 0.24 |
| 2026-05-22 | Gabriel Attal announces his candidacy. | bank_excess_pct | 1.04 | 0.61 | 0.54 |
| 2026-07-07 | An appeals court rules that Le Pen can run for public office again. Le Pen announces her candidacy. | bank_excess_pct | -2.19 | -1.39 | 0.17 |
| 2026-08-23 | Glucksmann announces his candidacy. | bank_excess_pct | -6.22 | -4.78 | 0.00 |
| 2026-08-27 | First debate of 7 candidates: Retailleau, Glucksmann, Le Pen, Philippe, Mélenchon, Tondelier and Attal on LCI. | bank_excess_pct | -2.06 | -1.62 | 0.11 |
| 2026-08-30 | Faure announces his candidacy and will participate in the PS primary. | bank_excess_pct | 0.98 | 0.76 | 0.44 |
| 2026-09-06 | Roussel announces his candidacy. | bank_excess_pct | 0.35 | 0.26 | 0.80 |
| 2026-09-16 | Faure, Glucksmann, Guedj, Maurel and Royal are the 5 candidates of the Socialist Primary. | bank_excess_pct | -0.56 | -0.34 | 0.74 |
| 2026-09-19 | Dupont-Aignan announces his candidacy. | bank_excess_pct | -0.72 | -0.44 | 0.66 |
| 2026-10-11 | Glucksmann wins the Socialist Primary. | bank_excess_pct | 0.50 | 0.32 | 0.75 |
| 2026-10-13 | Natacha Polony announces her candidacy. | bank_excess_pct | 0.20 | 0.13 | 0.90 |
| 2026-10-17 | 17 October riots | bank_excess_pct | -1.76 | -1.12 | 0.26 |
| 2026-11-09 | Teddy Riner announces his candidacy. | bank_excess_pct | 1.54 | 1.00 | 0.32 |
| 2026-11-10 | Florian Philippot and Éric Zemmour make their candidacy official. | bank_excess_pct | 0.00 | 0.00 | 1.00 |
| 2026-11-16 | Second debate of 5 candidates: Attal, Glucksmann, Le Pen, Mélenchon and Retailleau on LCI. | bank_excess_pct | 1.66 | 1.05 | 0.29 |
| 2026-11-18 | Marine Tondelier announces openness to uniting around Mélenchon. | bank_excess_pct | 1.73 | 1.09 | 0.28 |
| 2026-11-20 | Dominique de Villepin makes his candidacy official. | bank_excess_pct | 2.30 | 1.72 | 0.09 |
| 2026-11-21 | François Ruffin withdraws from the race. | bank_excess_pct | 2.00 | 1.43 | 0.15 |
| 2026-12-03 | Karim Bouamrane withdraws from the race and endorses Glucksmann. | bank_excess_pct | 3.54 | 2.43 | 0.02 |
| 2026-12-04 | Third debate of 5 candidates: Le Pen, Retailleau, Attal, Philippe and Glucksmann on BFM. | bank_excess_pct | 1.57 | 1.09 | 0.28 |
| 2026-12-13 | Marine Tondelier withdraws from the race and endorses Mélenchon. | bank_excess_pct | 1.12 | 0.74 | 0.46 |
| 2026-12-14 | Gabriel Attal confirms that the primary of the 4 candidates of the centre and centre-right won't happen, and they will maintain their candidacies. | bank_excess_pct | 1.12 | 0.74 | 0.46 |

### e. Quantile regression of weekly spread changes

| q | var | coef | low | high | p |
|---|---|---|---|---|---|
| 0.05 | d_poll | 0.005 | -1.291 | 1.301 | 0.994 |
| 0.1 | d_poll | 0.111 | -0.745 | 0.967 | 0.799 |
| 0.25 | d_poll | -0.029 | -0.431 | 0.374 | 0.889 |
| 0.5 | d_poll | -0.085 | -0.432 | 0.263 | 0.633 |
| 0.75 | d_poll | -0.144 | -0.483 | 0.194 | 0.401 |
| 0.9 | d_poll | -0.333 | -1.087 | 0.420 | 0.385 |
| 0.95 | d_poll | 0.144 | -1.024 | 1.312 | 0.809 |
| ols | d_poll | 0.056 | -0.268 | 0.380 | 0.737 |

### e. Copulas: weekly poll changes vs spread changes net of rates

| family | param | loglik | k | lambda_lower | lambda_upper | aic | kendall_tau | n |
|---|---|---|---|---|---|---|---|---|
| gumbel | theta=1.024 | 0.423 | 1 | 0.000 | 0.032 | 1.154 | 0.010 | 468 |
| gaussian | rho=0.013 | 0.029 | 1 | 0.000 | 0.000 | 1.942 | 0.010 | 468 |
| clayton | theta=0.000 | -0.000 | 1 | 0.000 | 0.000 | 2.000 | 0.010 | 468 |
| student_t | rho=0.013, nu=28.0 | 0.267 | 2 | 0.000 | 0.000 | 3.466 | 0.010 | 468 |

Empirical upper tail dependence at the 90th percentile: 0.130 (0.10 under independence).

### f. Markov-switching regression

| regime | slope | slope_p | sigma | share_of_time | label |
|---|---|---|---|---|---|
| 0 | -0.080 | 0.572 | 2.001 | 0.747 | calm |
| 1 | 0.269 | 0.652 | 6.298 | 0.253 | stress |

### g. Benjamini–Hochberg correction

| test | p | p_bh | significant |
|---|---|---|---|
| ECM gamma 2017 | 0.000 | 0.000 | True |
| ECM gamma 2027 | 0.000 | 0.001 | True |
| ECM gamma 2022 | 0.012 | 0.048 | True |
| Granger d_poll -> d_spread | 0.188 | 0.538 | False |
| FD d_log_views_en_anti_system | 0.232 | 0.538 | False |
| surprise -> banks | 0.304 | 0.538 | False |
| Granger d_log_views_en_anti_system -> d_spread | 0.314 | 0.538 | False |
| Granger d_log_views_fr_anti_system -> d_spread | 0.445 | 0.668 | False |
| FD d_log_views_fr_anti_system | 0.864 | 0.989 | False |
| surprise -> spread | 0.872 | 0.989 | False |
| LP h=4 | 0.907 | 0.989 | False |
| FD d_poll | 0.998 | 0.998 | False |

## Stage 2: forecasting the spread

### Walk-forward evaluation (origins every 4 weeks since 2019)

CRPS is approximated by twice the mean pinball loss over 7 quantiles. `crps_vs_rw_pct` < 0 means better than the random walk; `dm_p` is the Diebold–Mariano p-value.

| h | model | n | crps | mae | rmse | coverage90 | var95_hit_rate | dm_stat | dm_p | crps_vs_rw_pct |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | arima_garch | 98 | 1.562 | 2.422 | 3.591 | 0.878 | 0.051 | -1.617 | 0.109 | -4.013 |
| 1 | bvar | 98 | 1.569 | 2.376 | 3.513 | 0.888 | 0.071 | -1.714 | 0.090 | -3.578 |
| 1 | quantile_gbm | 98 | 1.580 | 2.470 | 3.679 | 0.847 | 0.092 | -0.773 | 0.442 | -2.896 |
| 1 | random_walk | 98 | 1.627 | 2.459 | 3.653 | 0.878 | 0.082 |  |  | 0.000 |
| 1 | ar1 | 98 | 1.669 | 2.614 | 3.727 | 0.898 | 0.071 | 1.205 | 0.231 | 2.555 |
| 1 | historical_mean | 98 | 5.603 | 10.695 | 13.330 | 0.837 | 0.163 | 10.208 | 0.000 | 244.316 |
| 4 | arima_garch | 97 | 2.699 | 4.530 | 6.161 | 0.948 | 0.031 | -1.227 | 0.223 | -3.025 |
| 4 | bvar | 97 | 2.712 | 4.365 | 5.946 | 0.938 | 0.041 | -0.656 | 0.513 | -2.577 |
| 4 | random_walk | 97 | 2.784 | 4.506 | 6.150 | 0.897 | 0.062 |  |  | 0.000 |
| 4 | ar1 | 97 | 2.873 | 4.584 | 6.408 | 0.887 | 0.093 | 0.827 | 0.410 | 3.206 |
| 4 | quantile_gbm | 97 | 2.957 | 4.814 | 6.389 | 0.814 | 0.103 | 1.723 | 0.088 | 6.220 |
| 4 | historical_mean | 97 | 5.784 | 10.495 | 13.468 | 0.794 | 0.206 | 3.527 | 0.001 | 107.796 |
| 13 | random_walk | 95 | 4.154 | 6.824 | 8.704 | 0.916 | 0.032 |  |  | 0.000 |
| 13 | bvar | 95 | 4.257 | 6.780 | 8.845 | 0.947 | 0.032 | 0.607 | 0.545 | 2.474 |
| 13 | arima_garch | 95 | 4.263 | 6.889 | 9.070 | 0.968 | 0.021 | 0.934 | 0.353 | 2.618 |
| 13 | quantile_gbm | 95 | 4.318 | 7.632 | 9.858 | 0.895 | 0.042 |  |  | 3.949 |
| 13 | ar1 | 95 | 4.731 | 8.189 | 10.241 | 0.884 | 0.105 | 0.808 | 0.421 | 13.899 |
| 13 | historical_mean | 95 | 6.548 | 11.794 | 14.571 | 0.779 | 0.221 | 1.356 | 0.178 | 57.638 |

VaR (95%, widening side) backtest:

| h | model | n | hits | hit_rate | lr_pof | p_pof | lr_ind | p_ind | lr_cc | p_cc |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ar1 | 98 | 7 | 0.071 | 0.841 | 0.359 | 0.456 | 0.499 | 1.298 | 0.523 |
| 1 | arima_garch | 98 | 5 | 0.051 | 0.002 | 0.963 | 0.544 | 0.461 | 0.546 | 0.761 |
| 1 | bvar | 98 | 7 | 0.071 | 0.841 | 0.359 | 0.456 | 0.499 | 1.298 | 0.523 |
| 1 | historical_mean | 98 | 16 | 0.163 | 17.047 | 0.000 | 12.467 | 0.000 | 29.514 | 0.000 |
| 1 | quantile_gbm | 98 | 9 | 0.092 | 2.927 | 0.087 | 4.667 | 0.031 | 7.594 | 0.022 |
| 1 | random_walk | 98 | 8 | 0.082 | 1.748 | 0.186 | 2.300 | 0.129 | 4.047 | 0.132 |
| 4 | ar1 | 97 | 9 | 0.093 | 3.018 | 0.082 | 1.865 | 0.172 | 4.884 | 0.087 |
| 4 | arima_garch | 97 | 3 | 0.031 | 0.855 | 0.355 | 0.194 | 0.660 | 1.048 | 0.592 |
| 4 | bvar | 97 | 4 | 0.041 | 0.166 | 0.683 | 0.348 | 0.555 | 0.514 | 0.773 |
| 4 | historical_mean | 97 | 20 | 0.206 | 29.010 | 0.000 | 25.634 | 0.000 | 54.644 | 0.000 |
| 4 | quantile_gbm | 97 | 10 | 0.103 | 4.465 | 0.035 | 0.002 | 0.963 | 4.468 | 0.107 |
| 4 | random_walk | 97 | 6 | 0.062 | 0.268 | 0.605 | 0.861 | 0.354 | 1.128 | 0.569 |
| 13 | ar1 | 95 | 10 | 0.105 | 4.700 | 0.030 | 7.021 | 0.008 | 11.721 | 0.003 |
| 13 | arima_garch | 95 | 2 | 0.021 | 2.123 | 0.145 | 0.087 | 0.768 | 2.210 | 0.331 |
| 13 | bvar | 95 | 3 | 0.032 | 0.777 | 0.378 | 0.198 | 0.656 | 0.974 | 0.614 |
| 13 | historical_mean | 95 | 21 | 0.221 | 33.047 | 0.000 | 33.258 | 0.000 | 66.305 | 0.000 |
| 13 | quantile_gbm | 95 | 4 | 0.042 | 0.131 | 0.717 | 2.279 | 0.131 | 2.410 | 0.300 |
| 13 | random_walk | 95 | 3 | 0.032 | 0.777 | 0.378 | 0.198 | 0.656 | 0.974 | 0.614 |

### Dynamic Nelson–Siegel (10-year OAT yield)

| h | n | rmse_dns_bp | rmse_rw_bp | dm_stat | dm_p |
|---|---|---|---|---|---|
| 4 | 97 | 26.947 | 23.823 | 2.886 | 0.005 |
| 13 | 95 | 42.208 | 36.969 | 1.840 | 0.069 |

### Election-scenario engine

Spread one week after the second round, from 70 bp on 2026-06-19 (46 weeks), weights from Polymarket on 2026-12-10.

| scenario | weight | mean_shift_bp | median_spread | q05 | q95 |
|---|---|---|---|---|---|
| mainstream | 0.497 | -21.100 | 51.900 | 40.900 | 74.900 |
| far_right | 0.394 | 104.850 | 227.298 | 90.439 | 283.273 |
| radical_left | 0.109 | 104.850 | 153.807 | 90.439 | 284.919 |

Analogues measured from the data:

| key | name | shift_bp | vol_multiplier | detail |
|---|---|---|---|---|
| mainstream_2017 | Macron elected (2017) | -21.100 | 1.000 | spread 64 -> 43 bp, 21 Apr -> 8 May 2017 |
| dissolution_2024 | Dissolution (France, June 2024) | 31.000 | 3.098 | spread 49 -> peak 80 bp within 20 trading days |
| italy_2018 | M5S-Lega government (Italy, 2018) | 178.700 | 2.710 | IT-DE spread 129 -> peak 308 bp, Apr -> Dec 2018 (monthly) |

Expected spread: **120 bp**. P(> 80 bp) = 50%, P(> 100 bp) = 43%, P(> 120 bp) = 33%, P(> 150 bp) = 26%.

Sensitivity to the anti-system analogue:

| anti_system_analogues | expected_spread | median | q95 | p_above_80 | p_above_100 | p_above_120 | p_above_150 |
|---|---|---|---|---|---|---|---|
| both | 120.527 | 83.900 | 275.041 | 0.502 | 0.427 | 0.324 | 0.266 |
| france_2024_only | 82.950 | 78.900 | 139.725 | 0.496 | 0.348 | 0.139 | 0.024 |
| italy_2018_only | 157.123 | 227.298 | 284.919 | 0.508 | 0.503 | 0.503 | 0.503 |
