"""Stage 1 pipeline: build the panel and run every explanatory analysis.

``run()`` returns a dict of DataFrames / scalars. Each analysis is wrapped so
that a failure (e.g. a source with too little data) is reported in
``results["errors"]`` instead of stopping the whole run.
"""

from __future__ import annotations

import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from fpr import config
from fpr.analysis import copulas, data, events, kalman, surprises, timeseries as ts


def poll_index(base: Path = config.DATA_RAW, value: str = "anti_system") -> dict:
    """Kalman poll index per election, spliced into one daily series."""
    pb = data.poll_blocs(base=base)
    out = {"daily": [], "polls": [], "house_effects": {}, "params": {}}
    for elec in sorted(pb["election"].unique()):
        res = kalman.fit(pb[pb["election"] == elec], value=value)
        out["daily"].append(res.daily.assign(election=elec))
        out["polls"].append(res.polls.assign(election=elec))
        out["house_effects"][int(elec)] = res.house_effects
        out["params"][int(elec)] = {"q": res.q, "tau2": res.tau2, "n_polls": len(res.polls)}
    daily = pd.concat(out["daily"], ignore_index=True)
    # Later campaigns win on overlapping days (a new page starts after the previous election).
    daily = daily.sort_values(["date", "election"]).drop_duplicates("date", keep="last").set_index("date")
    out["daily"] = daily
    out["polls"] = pd.concat(out["polls"], ignore_index=True)
    return out


def bloc_indices(election: int = 2027, base: Path = config.DATA_RAW) -> dict:
    """Kalman index for every bloc of one campaign (dashboard)."""
    pb = data.poll_blocs(election, base=base)
    out = {}
    for bloc in [*config.BLOCS, "anti_system"]:
        if bloc in pb and pb[bloc].notna().sum() >= 10:
            out[bloc] = kalman.fit(pb, value=bloc)
    return out


def weekly_panel(idx: dict, base: Path = config.DATA_RAW) -> pd.DataFrame:
    w = data.weekly_market(base)
    poll = idx["daily"]["filtered"].resample(data.WEEK).last().rename("poll")
    w = w.join(poll, how="left")
    w["campaign"] = idx["daily"]["election"].resample(data.WEEK).last()
    pv = data.pageviews_by_bloc(base)
    pvw = pv.resample(data.WEEK).sum()
    for lang in ("fr", "en"):
        col = f"views_{lang}_anti_system"
        if col in pvw:
            w[f"log_{col}"] = np.log(pvw[col].where(pvw[col] > 0)).reindex(w.index)
    ed = data.edits_by_bloc(base).resample(data.WEEK).sum()
    w["edits_anti_system"] = ed["edits_anti_system"].reindex(w.index)
    pm = data.polymarket_daily(base).resample(data.WEEK).last()
    for c in ("pm_anti_system", "pm_le_pen"):
        if c in pm:
            w[c] = pm[c].reindex(w.index)
    # changes
    w["d_spread"] = w["spread_bp"].diff()
    w["d_bund_bp"] = w["bund_10y"].diff() * 100
    w["d_it_de"] = w["it_de_spread_bp"].diff()
    w["d_eurchf_pct"] = w["eurchf"].pct_change() * 100
    w["d_poll"] = w["poll"].diff().where(w["campaign"] == w["campaign"].shift())  # no jumps across campaigns
    for lang in ("fr", "en"):
        col = f"log_views_{lang}_anti_system"
        if col in w:
            w[f"d_{col}"] = w[col].diff()
    w["post_tpi"] = (w.index >= data.TPI_START).astype(int)
    return w


def _safe(results: dict, name: str, fn):
    try:
        results[name] = fn()
    except Exception as exc:  # keep going, report the error
        results.setdefault("errors", {})[name] = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()


def run(base: Path = config.DATA_RAW) -> dict:
    r: dict = {"errors": {}}
    idx = poll_index(base)
    r["poll_index"] = idx
    _safe(r, "bloc_indices", lambda: bloc_indices(2027, base))
    w = weekly_panel(idx, base)
    r["weekly"] = w
    daily_mkt = data.market_daily(base)
    controls = ["d_bund_bp", "d_it_de", "d_eurchf_pct"]

    # a. poll surprises
    def _surprises():
        s = surprises.daily_surprises(idx["polls"])
        reg = surprises.surprise_regression(s, daily_mkt)
        reg_bank = surprises.surprise_regression(s, daily_mkt, dep="bank_excess")
        return {"daily": s, "regression": reg, "bank_regression": reg_bank,
                "placebo": surprises.placebo(s, daily_mkt)}
    _safe(r, "surprises", _surprises)

    # b. unit roots and cointegration by campaign
    def _coint():
        rows, ecms = [], {}
        roots = {"spread_bp": w["spread_bp"], "bund_10y": w["bund_10y"]}
        for elec in sorted(w["campaign"].dropna().unique()):
            elec = int(elec)
            sub = w[w["campaign"] == elec].dropna(subset=["spread_bp", "poll", "bund_10y", "it_de_spread_bp"])
            if len(sub) < 40:
                continue
            roots[f"poll_{elec}"] = sub["poll"]
            res = ts.engle_granger_ecm(sub, "spread_bp", "poll", controls=("it_de_spread_bp",))
            ecms[elec] = res
            rows.append({"campaign": elec, "weeks": res["n"], "eg_p": res["eg_p"], "cointegrated": res["cointegrated"],
                         "long_run_beta_bp_per_pt": res["long_run_beta"],
                         "ecm_gamma": res["ecm"].loc["ec_lag", "coef"], "ecm_gamma_p": res["ecm"].loc["ec_lag", "p"],
                         "short_run_beta": res["ecm"].loc["poll", "coef"], "short_run_p": res["ecm"].loc["poll", "p"],
                         "half_life_weeks": res["half_life_periods"]})
        return {"unit_roots": ts.unit_root_table(roots), "summary": pd.DataFrame(rows), "ecm": ecms}
    _safe(r, "cointegration", _coint)

    # first differences, pooled, with H4 attention terms
    def _fd():
        base_x = ["d_poll", *controls]
        m1 = ts.ols_hac(w, "d_spread", base_x)
        attn = [c for c in ("d_log_views_fr_anti_system", "d_log_views_en_anti_system") if c in w]
        m2 = ts.ols_hac(w, "d_spread", base_x + attn)
        w2 = w.assign(d_poll_post_tpi=w["d_poll"] * w["post_tpi"])
        m3 = ts.ols_hac(w2, "d_spread", base_x + ["d_poll_post_tpi"])
        return {"base": {"table": ts.coef_table(m1), "n": int(m1.nobs), "r2": m1.rsquared},
                "attention": {"table": ts.coef_table(m2), "n": int(m2.nobs), "r2": m2.rsquared},
                "tpi": {"table": ts.coef_table(m3), "n": int(m3.nobs), "r2": m3.rsquared}}
    _safe(r, "first_differences", _fd)

    _safe(r, "rolling_beta", lambda: ts.rolling_beta(w, "d_spread", "d_poll", window=26, min_x_std=0.3))

    def _granger():
        cols = [c for c in ("d_spread", "d_poll", "d_log_views_fr_anti_system", "d_log_views_en_anti_system") if c in w]
        mat, lag = ts.granger_matrix(w, cols)
        return {"pvalues": mat, "lag": lag}
    _safe(r, "granger", _granger)

    _safe(r, "local_projections", lambda: ts.local_projections(
        w, "spread_bp", "d_poll", horizons=8, controls=("d_bund_bp", "d_it_de")))

    def _events():
        camp = data.read("campaign_events", base) if data.exists("campaign_events", base) else None
        ev = events.all_events(camp)
        d = daily_mkt.dropna(subset=["spread_bp"])
        a = events.event_study(d["spread_bp"].diff(), ev, name="spread_bp")
        b = events.event_study(daily_mkt["bank_excess_ret"] * 100, ev, name="bank_excess_pct")
        return pd.concat([a, b], ignore_index=True)
    _safe(r, "event_study", _events)

    _safe(r, "quantile_regression", lambda: ts.quantile_regression(w, "d_spread", ["d_poll", "d_bund_bp", "d_it_de"]))

    def _copulas():
        d = w[["d_spread", "d_poll", "d_bund_bp", "d_it_de"]].dropna()
        resid = ts.ols_hac(d, "d_spread", ["d_bund_bp", "d_it_de"]).resid  # spread moves not explained by rates
        weekly = copulas.fit_all(d["d_poll"], resid)
        emp = copulas.empirical_tail_dependence(d["d_poll"], resid, 0.9)
        out = {"weekly": weekly, "empirical_upper_90": emp}
        if "surprises" in r:
            sd = r["surprises"]["regression"]["data"].dropna(subset=["d_spread", "surprise"])
            out["surprise_days"] = copulas.fit_all(sd["surprise"], sd["d_spread"])
        return out
    _safe(r, "copulas", _copulas)

    def _markov():
        # d_poll = 0 outside campaigns (no poll news), so regimes cover the whole sample
        return ts.markov_switching(w.assign(d_poll=w["d_poll"].fillna(0.0)), "d_spread", "d_poll")
    _safe(r, "markov", _markov)

    # multiple testing over the headline p-values
    def _bh():
        p = {}
        if "surprises" in r:
            p["surprise -> spread"] = r["surprises"]["regression"]["table"].loc["surprise", "p"]
            p["surprise -> banks"] = r["surprises"]["bank_regression"]["table"].loc["surprise", "p"]
        if "first_differences" in r:
            t = r["first_differences"]["attention"]["table"]
            for c in t.index:
                if c.startswith("d_poll") or c.startswith("d_log_views"):
                    p[f"FD {c}"] = t.loc[c, "p"]
        if "cointegration" in r:
            for row in r["cointegration"]["summary"].itertuples():
                p[f"ECM gamma {row.campaign}"] = row.ecm_gamma_p
        if "local_projections" in r:
            lp = r["local_projections"].set_index("h")
            p["LP h=4"] = lp.loc[4, "p"]
        if "granger" in r:
            g = r["granger"]["pvalues"]
            for cause in g.index:
                if cause != "d_spread":
                    p[f"Granger {cause} -> d_spread"] = g.loc[cause, "d_spread"]
        return ts.benjamini_hochberg(pd.Series(p))
    _safe(r, "multiple_testing", _bh)
    return r
