"""Write analysis results to ``reports/``: CSV tables, a JSON summary and a
Markdown report (``reports/ANALYSIS.md``) that is regenerated on every run."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from fpr import config

REPORTS = config.ROOT / "reports"


def _md(df: pd.DataFrame, floatfmt: int = 3) -> str:
    """Markdown table without the optional ``tabulate`` dependency."""
    d = df.copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:.{floatfmt}f}")
    head = "| " + " | ".join(map(str, d.columns)) + " |"
    sep = "|" + "|".join(["---"] * len(d.columns)) + "|"
    body = ["| " + " | ".join(map(str, row)) + " |" for row in d.itertuples(index=False)]
    return "\n".join([head, sep, *body])


def save_tables(s1: dict, s2: dict, out: Path = REPORTS) -> dict[str, Path]:
    t = out / "tables"
    t.mkdir(parents=True, exist_ok=True)
    paths = {}

    def put(name, df, index=False):
        if df is None:
            return
        p = t / f"{name}.csv"
        df.to_csv(p, index=index)
        paths[name] = p

    idx = s1["poll_index"]
    put("poll_index_daily", idx["daily"].reset_index())
    put("polls_with_surprises", idx["polls"])
    put("house_effects", pd.concat({k: v for k, v in idx["house_effects"].items()}).rename("house_effect")
        .rename_axis(["election", "firm"]).reset_index())
    if "surprises" in s1:
        put("surprise_regression", s1["surprises"]["regression"]["table"], index=True)
        put("surprise_placebo", s1["surprises"]["placebo"])
    if "cointegration" in s1:
        put("unit_roots", s1["cointegration"]["unit_roots"])
        put("cointegration", s1["cointegration"]["summary"])
    if "first_differences" in s1:
        for k, v in s1["first_differences"].items():
            put(f"first_differences_{k}", v["table"], index=True)
    if "granger" in s1:
        put("granger_pvalues", s1["granger"]["pvalues"], index=True)
    for name in ("local_projections", "event_study", "quantile_regression"):
        if name in s1:
            put(name, s1[name])
    if "copulas" in s1:
        put("copulas_weekly", s1["copulas"]["weekly"])
    if "markov" in s1:
        put("markov_regimes", s1["markov"]["regimes"])
    if "multiple_testing" in s1:
        put("multiple_testing", s1["multiple_testing"], index=True)
    if "walk_forward" in s2:
        put("walk_forward", s2["walk_forward"])
        put("forecast_summary", s2["summary"])
        put("var_backtest", s2["var_backtest"])
    if "scenarios" in s2:
        put("scenario_analogues", s2["scenarios"]["analogues"])
        put("scenario_table", s2["scenarios"]["scenarios"])
        put("scenario_sensitivity", s2["sensitivity"])
    if "dns" in s2:
        put("dns_evaluation", s2["dns"]["summary"])
    return paths


def headline(s1: dict, s2: dict) -> dict:
    """Small JSON summary used by the dashboard and the README badge text."""
    h: dict = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="minutes")}
    w = s1["weekly"]
    sp = w["spread_bp"].dropna()
    h["spread_bp"] = float(sp.iloc[-1])
    h["spread_date"] = sp.index[-1].date().isoformat()
    daily = s1["poll_index"]["daily"]
    h["anti_system_share"] = float(daily["filtered"].iloc[-1])
    h["anti_system_date"] = daily.index[-1].date().isoformat()
    if "surprises" in s1:
        t = s1["surprises"]["regression"]["table"].loc["surprise"]
        h["surprise_coef"], h["surprise_p"] = float(t["coef"]), float(t["p"])
        h["surprise_n"] = s1["surprises"]["regression"]["n"]
    if "scenarios" in s2:
        sc = s2["scenarios"]
        h["scenario_expected_spread"] = sc["expected_spread"]
        h["scenario_p_above_150"] = sc["prob_above"][150]
        h["scenario_weights"] = sc["scenarios"].set_index("scenario")["weight"].to_dict()
    h["errors"] = {**s1.get("errors", {}), **s2.get("errors", {})}
    return h


def write_markdown(s1: dict, s2: dict, head: dict, out: Path = REPORTS) -> Path:
    L = ["# Analysis report", "",
         f"_Generated automatically on {head['generated_at']} UTC by `scripts/run_analysis.py`. "
         f"Do not edit by hand._", "",
         f"Latest spread: **{head['spread_bp']:.0f} bp** ({head['spread_date']}). "
         f"Anti-system first-round share (Kalman, real time): **{head['anti_system_share']:.1f}%** "
         f"({head['anti_system_date']}).", ""]

    L += ["## Stage 1: explaining the spread", ""]
    idx = s1["poll_index"]
    L += ["### Poll aggregation (Kalman filter)", "",
          _md(pd.DataFrame(idx["params"]).T.reset_index().rename(columns={"index": "election"})), ""]
    if "surprises" in s1:
        reg = s1["surprises"]["regression"]
        L += ["### a. Poll surprises (high-frequency identification)", "",
              f"Spread change over [publication − 1, publication + 1] days on the poll surprise "
              f"(percentage points of anti-system share), n = {reg['n']} publication days, R² = {reg['r2']:.3f}.", "",
              _md(reg["table"].reset_index().rename(columns={"index": "variable"})), "",
              "Placebo (surprises moved to other dates):", "", _md(s1["surprises"]["placebo"]), ""]
    if "cointegration" in s1:
        L += ["### b. Cointegration and error-correction model (weekly, by campaign)", "",
              "Long-run relation: spread = α + β·poll + δ·(Italy–Germany spread).", "",
              _md(s1["cointegration"]["summary"]), "",
              "Unit-root tests:", "", _md(s1["cointegration"]["unit_roots"]), ""]
    if "first_differences" in s1:
        fd = s1["first_differences"]["attention"]
        L += ["### First differences with attention terms (H1, H4)", "",
              f"n = {fd['n']} weeks, R² = {fd['r2']:.3f}, Newey–West standard errors.", "",
              _md(fd["table"].reset_index().rename(columns={"index": "variable"})), ""]
    if "granger" in s1:
        g = s1["granger"]
        L += ["### c. Granger causality (p-values, row causes column)", "",
              f"VAR lag order (AIC): {g['lag']}.", "",
              _md(g["pvalues"].reset_index().rename(columns={"index": "cause"})), ""]
    if "local_projections" in s1:
        L += ["### c. Local projections: response of the spread (bp) to +1 pt of anti-system share", "",
              _md(s1["local_projections"]), ""]
    if "event_study" in s1:
        L += ["### d. Event study (CAR over [−1, +3] trading days)", "", _md(s1["event_study"], 2), ""]
    if "quantile_regression" in s1:
        q = s1["quantile_regression"]
        L += ["### e. Quantile regression of weekly spread changes", "",
              _md(q[q["var"] == "d_poll"].astype({"q": str})), ""]
    if "copulas" in s1:
        L += ["### e. Copulas: weekly poll changes vs spread changes net of rates", "",
              _md(s1["copulas"]["weekly"]), "",
              f"Empirical upper tail dependence at the 90th percentile: {s1['copulas']['empirical_upper_90']:.3f} "
              f"(0.10 under independence).", ""]
    if "markov" in s1:
        L += ["### f. Markov-switching regression", "", _md(s1["markov"]["regimes"]), ""]
    if "multiple_testing" in s1:
        L += ["### g. Benjamini–Hochberg correction", "",
              _md(s1["multiple_testing"].reset_index().rename(columns={"index": "test"})), ""]

    L += ["## Stage 2: forecasting the spread", ""]
    if "summary" in s2:
        L += ["### Walk-forward evaluation (origins every 4 weeks since 2019)", "",
              "CRPS is approximated by twice the mean pinball loss over 7 quantiles. "
              "`crps_vs_rw_pct` < 0 means better than the random walk; `dm_p` is the Diebold–Mariano p-value.", "",
              _md(s2["summary"]), "", "VaR (95%, widening side) backtest:", "", _md(s2["var_backtest"]), ""]
    if "dns" in s2:
        L += ["### Dynamic Nelson–Siegel (10-year OAT yield)", "", _md(s2["dns"]["summary"]), ""]
    if "scenarios" in s2:
        sc = s2["scenarios"]
        L += ["### Election-scenario engine", "",
              f"Spread one week after the second round, from {sc['current_spread']:.0f} bp on {sc['as_of_spread']} "
              f"({sc['horizon_weeks']} weeks), weights from Polymarket on {sc['as_of_polymarket']}.", "",
              _md(sc["scenarios"]), "", "Analogues measured from the data:", "",
              _md(sc["analogues"][["key", "name", "shift_bp", "vol_multiplier", "detail"]]), "",
              f"Expected spread: **{sc['expected_spread']:.0f} bp**. "
              + ", ".join(f"P(> {k} bp) = {v:.0%}" for k, v in sc["prob_above"].items()) + ".", "",
              "Sensitivity to the anti-system analogue:", "", _md(s2["sensitivity"]), ""]
    errs = head.get("errors") or {}
    if errs:
        L += ["## Errors", "", *[f"- `{k}`: {v}" for k, v in errs.items()], ""]
    out.mkdir(parents=True, exist_ok=True)
    p = out / "ANALYSIS.md"
    p.write_text("\n".join(L), encoding="utf-8")
    (out / "results.json").write_text(json.dumps(head, indent=2, default=lambda o: float(o) if isinstance(o, np.floating) else str(o)))
    return p
