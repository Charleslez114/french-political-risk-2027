"""Walk-forward evaluation, scoring rules and forecast tests."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from fpr.forecast import QUANTILES


def walk_forward(panel: pd.DataFrame, models, horizons=(1, 4, 13), start: str = "2019-01-04",
                 step: int = 4, quantiles=QUANTILES) -> pd.DataFrame:
    """Re-fit each model at every origin with data up to that origin only."""
    p = panel[panel["spread_bp"].notna()]
    origins = p.index[(p.index >= start)][::step]
    rows = []
    for t in origins:
        hist = panel.loc[:t]
        for m in models:
            try:
                m.fit(hist)
            except Exception as exc:  # pragma: no cover - logged and skipped
                print(f"[walk_forward] {m.name} failed at {t.date()}: {exc}")
                continue
            for h in horizons:
                pos = p.index.get_loc(t) + h
                if pos >= len(p):
                    continue
                q = m.predict(h, quantiles)
                row = {"origin": t, "model": m.name, "h": h, "realized": p["spread_bp"].iloc[pos]}
                row.update({f"q{int(round(a * 100)):02d}": v for a, v in zip(quantiles, q)})
                rows.append(row)
    return pd.DataFrame(rows)


def pinball(y, qhat, alpha):
    diff = y - qhat
    return np.maximum(alpha * diff, (alpha - 1) * diff)


def score(fc: pd.DataFrame, quantiles=QUANTILES) -> pd.DataFrame:
    """Per-forecast losses: mean pinball (~ CRPS / 2), absolute error of the median,
    and 90% interval coverage."""
    cols = [f"q{int(round(a * 100)):02d}" for a in quantiles]
    out = fc.copy()
    out["pinball"] = np.mean([pinball(out["realized"], out[c], a) for c, a in zip(cols, quantiles)], axis=0)
    out["crps_approx"] = 2 * out["pinball"]
    out["abs_err"] = (out["realized"] - out["q50"]).abs()
    out["sq_err"] = (out["realized"] - out["q50"]) ** 2
    out["covered90"] = (out["realized"] >= out["q05"]) & (out["realized"] <= out["q95"])
    out["var95_hit"] = out["realized"] > out["q95"]
    return out


def summary(scored: pd.DataFrame, benchmark: str = "random_walk") -> pd.DataFrame:
    g = scored.groupby(["h", "model"])
    s = pd.DataFrame({
        "n": g.size(), "crps": g["crps_approx"].mean(), "mae": g["abs_err"].mean(),
        "rmse": np.sqrt(g["sq_err"].mean()), "coverage90": g["covered90"].mean(),
        "var95_hit_rate": g["var95_hit"].mean(),
    }).reset_index()
    rows = []
    for h, grp in scored.groupby("h"):
        bench = grp[grp["model"] == benchmark].set_index("origin")
        for m, mg in grp.groupby("model"):
            mg = mg.set_index("origin")
            common = mg.index.intersection(bench.index)
            if m == benchmark or len(common) < 10:
                rows.append({"h": h, "model": m, "dm_stat": np.nan, "dm_p": np.nan})
                continue
            dm = diebold_mariano(mg.loc[common, "crps_approx"], bench.loc[common, "crps_approx"], h)
            rows.append({"h": h, "model": m, **dm})
    s = s.merge(pd.DataFrame(rows), on=["h", "model"])
    base = s[s["model"] == benchmark].set_index("h")["crps"]
    s["crps_vs_rw_pct"] = (s["crps"] / s["h"].map(base) - 1) * 100
    return s.sort_values(["h", "crps"]).reset_index(drop=True)


def diebold_mariano(loss_a, loss_b, h: int = 1) -> dict:
    """DM test of equal predictive accuracy, with the Harvey-Leybourne-Newbold
    small-sample correction. Negative statistic: model A is better.

    With forecast origins every ``step`` weeks and h > step, losses overlap;
    the HAC variance uses h-1 lags as is standard."""
    d = np.asarray(loss_a, float) - np.asarray(loss_b, float)
    n = len(d)
    dbar = d.mean()
    lags = max(0, h - 1)
    gamma = [np.mean((d[k:] - dbar) * (d[:n - k] - dbar)) for k in range(lags + 1)]
    var = (gamma[0] + 2 * sum(gamma[1:])) / n
    if var <= 0:
        return {"dm_stat": np.nan, "dm_p": np.nan}
    dm = dbar / np.sqrt(var)
    corr = np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n) if n > 2 * h else 1.0
    stat = dm * corr
    return {"dm_stat": float(stat), "dm_p": float(2 * stats.t.sf(abs(stat), n - 1))}


def kupiec(hits, p: float = 0.05) -> dict:
    """Unconditional coverage (proportion of failures) likelihood-ratio test."""
    hits = np.asarray(hits, bool)
    n, x = len(hits), hits.sum()
    pi = x / n if n else np.nan
    if x in (0, n):
        lr = -2 * (x * np.log(p) + (n - x) * np.log(1 - p)) if x == 0 else np.inf
    else:
        lr = -2 * ((n - x) * np.log(1 - p) + x * np.log(p) - (n - x) * np.log(1 - pi) - x * np.log(pi))
    return {"n": int(n), "hits": int(x), "hit_rate": float(pi), "lr_pof": float(lr), "p_pof": float(stats.chi2.sf(lr, 1))}


def christoffersen(hits, p: float = 0.05) -> dict:
    """Independence test and conditional coverage (Kupiec + independence)."""
    h = np.asarray(hits, int)
    n00 = np.sum((h[:-1] == 0) & (h[1:] == 0)); n01 = np.sum((h[:-1] == 0) & (h[1:] == 1))
    n10 = np.sum((h[:-1] == 1) & (h[1:] == 0)); n11 = np.sum((h[:-1] == 1) & (h[1:] == 1))
    pi0 = n01 / (n00 + n01) if n00 + n01 else 0.0
    pi1 = n11 / (n10 + n11) if n10 + n11 else 0.0
    pi = (n01 + n11) / max(n00 + n01 + n10 + n11, 1)

    def ll(a, b, q):
        q = min(max(q, 1e-12), 1 - 1e-12)
        return a * np.log(1 - q) + b * np.log(q)
    lr_ind = -2 * (ll(n00 + n10, n01 + n11, pi) - ll(n00, n01, pi0) - ll(n10, n11, pi1))
    pof = kupiec(hits, p)
    lr_cc = pof["lr_pof"] + lr_ind
    return {"lr_ind": float(lr_ind), "p_ind": float(stats.chi2.sf(lr_ind, 1)),
            "lr_cc": float(lr_cc), "p_cc": float(stats.chi2.sf(lr_cc, 2))}


def var_backtest(scored: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (h, m), g in scored.groupby(["h", "model"]):
        g = g.sort_values("origin")
        rows.append({"h": h, "model": m, **kupiec(g["var95_hit"]), **christoffersen(g["var95_hit"])})
    return pd.DataFrame(rows)
