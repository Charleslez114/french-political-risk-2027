"""Stage 2 pipeline: walk-forward evaluation, latest forecasts, Nelson-Siegel
and the election-scenario engine."""

from __future__ import annotations

import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from fpr import config
from fpr.analysis import data
from fpr.forecast import QUANTILES, evaluation, models, nelson_siegel, scenarios

HORIZONS = (1, 4, 13)


def _safe(results: dict, name: str, fn):
    try:
        results[name] = fn()
    except Exception as exc:
        results.setdefault("errors", {})[name] = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()


def walk_forward_cached(panel: pd.DataFrame, cache: Path | None) -> pd.DataFrame:
    """Re-use the cached walk-forward when no new spread data has arrived."""
    last = panel["spread_bp"].last_valid_index()
    if cache is not None and cache.exists():
        old = pd.read_csv(cache, parse_dates=["origin"])
        meta = cache.with_suffix(".last")
        if meta.exists() and meta.read_text().strip() == str(last.date()):
            return old
    fc = evaluation.walk_forward(panel, models.all_models(), horizons=HORIZONS)
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        fc.to_csv(cache, index=False)
        cache.with_suffix(".last").write_text(str(last.date()))
    return fc


def latest_forecasts(panel: pd.DataFrame) -> pd.DataFrame:
    p = panel.loc[: panel["spread_bp"].last_valid_index()]
    rows = []
    for m in models.all_models():
        m.fit(p)
        for h in HORIZONS:
            q = m.predict(h, QUANTILES)
            rows.append({"model": m.name, "h": h, "target_date": (p.index[-1] + pd.Timedelta(weeks=h)).date().isoformat(),
                         **{f"q{int(round(a * 100)):02d}": v for a, v in zip(QUANTILES, q)}})
    return pd.DataFrame(rows)


def dns_block(base: Path) -> dict:
    curve = data.read("tec_curve", base).pivot_table(index="date", columns="maturity", values="value")
    curve = curve.resample(data.WEEK).last().dropna()
    factors = nelson_siegel.fit_factors(curve)
    ev = nelson_siegel.evaluate_10y(curve)
    rows = []
    for h, g in ev.groupby("h"):
        e_d, e_r = (g["dns"] - g["realized"]) ** 2, (g["rw"] - g["realized"]) ** 2
        dm = evaluation.diebold_mariano(e_d, e_r, h)
        rows.append({"h": h, "n": len(g), "rmse_dns_bp": float(np.sqrt(e_d.mean()) * 100),
                     "rmse_rw_bp": float(np.sqrt(e_r.mean()) * 100), **dm})
    return {"curve": curve, "factors": factors, "evaluation": ev, "summary": pd.DataFrame(rows)}


def run(panel: pd.DataFrame, base: Path = config.DATA_RAW, cache: Path | None = None) -> dict:
    r: dict = {"errors": {}}

    def _wf():
        fc = walk_forward_cached(panel, cache)
        scored = evaluation.score(fc)
        r["summary"] = evaluation.summary(scored)
        r["var_backtest"] = evaluation.var_backtest(scored)
        return fc
    _safe(r, "walk_forward", _wf)
    _safe(r, "latest", lambda: latest_forecasts(panel))
    if data.exists("tec_curve", base):
        _safe(r, "dns", lambda: dns_block(base))
    _safe(r, "scenarios", lambda: scenarios.run(base))
    _safe(r, "sensitivity", lambda: scenarios.sensitivity(base))
    return r
