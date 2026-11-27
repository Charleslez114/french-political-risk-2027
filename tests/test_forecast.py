"""Tests of the Stage 2 models, scores and forecast tests."""

import numpy as np
import pandas as pd
import pytest

from fpr.forecast import QUANTILES, evaluation, models, nelson_siegel


@pytest.fixture(scope="module")
def panel():
    rng = np.random.default_rng(0)
    n = 330
    idx = pd.date_range("2019-01-04", periods=n, freq="W-FRI")
    d_spread = rng.normal(0, 2, n)
    p = pd.DataFrame({
        "spread_bp": 50 + np.cumsum(d_spread), "d_poll": rng.normal(0, 1, n),
        "d_bund_bp": rng.normal(0, 5, n), "d_it_de": rng.normal(0, 3, n),
    }, index=idx)
    p["d_spread"] = p["spread_bp"].diff()
    return p


@pytest.mark.parametrize("model", models.all_models(), ids=lambda m: m.name)
def test_models_return_ordered_quantiles(model, panel):
    model.fit(panel)
    q = model.predict(4, QUANTILES)
    assert len(q) == len(QUANTILES)
    assert np.all(np.diff(q) >= -1e-9)
    assert np.all(np.isfinite(q))


def test_walk_forward_has_no_look_ahead(panel):
    fc = evaluation.walk_forward(panel, [models.RandomWalk()], horizons=(1,), start="2024-01-05", step=10)
    for row in fc.itertuples():
        pos = panel.index.get_loc(row.origin)
        assert row.realized == panel["spread_bp"].iloc[pos + 1]


def test_pinball_and_score():
    assert evaluation.pinball(10, 8, 0.9) == pytest.approx(1.8)
    assert evaluation.pinball(10, 12, 0.9) == pytest.approx(0.2)
    fc = pd.DataFrame({"origin": [1], "model": ["m"], "h": [1], "realized": [5.0],
                       **{f"q{int(round(a * 100)):02d}": [5.0] for a in QUANTILES}})
    s = evaluation.score(fc)
    assert s.loc[0, "crps_approx"] == 0 and bool(s.loc[0, "covered90"])


def test_diebold_mariano_detects_better_model():
    rng = np.random.default_rng(1)
    a = rng.normal(1.0, 0.2, 200)
    b = a + 0.3 + rng.normal(0, 0.1, 200)
    res = evaluation.diebold_mariano(a, b, h=1)
    assert res["dm_stat"] < 0 and res["dm_p"] < 0.01


def test_kupiec_and_christoffersen():
    hits = np.zeros(200, bool)
    hits[::20] = True  # 5% hit rate, evenly spread
    k = evaluation.kupiec(hits, 0.05)
    assert k["hit_rate"] == pytest.approx(0.05) and k["p_pof"] > 0.9
    c = evaluation.christoffersen(hits, 0.05)
    assert c["p_cc"] > 0.1
    clustered = np.zeros(200, bool)
    clustered[100:110] = True
    assert evaluation.christoffersen(clustered, 0.05)["p_ind"] < 0.01


def test_nelson_siegel_recovers_factors():
    mats = [1, 2, 3, 5, 7, 10, 15, 20, 30]
    L = nelson_siegel.loadings(mats)
    idx = pd.date_range("2020-01-03", periods=60, freq="W-FRI")
    true = np.c_[np.linspace(3, 4, 60), np.full(60, -1.0), np.full(60, 0.5)]
    curve = pd.DataFrame(true @ L.T, index=idx, columns=mats)
    f = nelson_siegel.fit_factors(curve)
    assert np.allclose(f[["level", "slope", "curvature"]].to_numpy(), true, atol=1e-8)
    assert f["rmse_bp"].max() < 1e-6
    m = nelson_siegel.DynamicNelsonSiegel(mats).fit(curve)
    assert m.forecast_curve(4, [10]).shape == (1,)
