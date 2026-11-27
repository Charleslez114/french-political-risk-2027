"""Tests of the Stage 1 methods on synthetic data with known answers."""

import numpy as np
import pandas as pd
import pytest

from fpr.analysis import copulas, data, events, kalman, surprises
from fpr.analysis import timeseries as ts


def synthetic_polls(seed=0, n=300, house=None):
    rng = np.random.default_rng(seed)
    house = house or {"A": 2.0, "B": -1.0, "C": -1.0}
    days = pd.date_range("2025-01-01", periods=400, freq="D")
    truth = 40 + np.cumsum(rng.normal(0, 0.15, len(days)))
    idx = np.sort(rng.integers(0, len(days), n))
    firms = rng.choice(list(house), n)
    share = truth[idx] + np.array([house[f] for f in firms]) + rng.normal(0, 1.0, n)
    polls = pd.DataFrame({"date": days[idx], "firm": firms, "sample_size": 1000, "share": share})
    return polls, pd.Series(truth, index=days)


def test_kalman_recovers_house_effects_and_level():
    polls, truth = synthetic_polls()
    res = kalman.fit(polls)
    assert res.house_effects["A"] == pytest.approx(2.0, abs=0.4)
    assert res.house_effects["B"] == pytest.approx(-1.0, abs=0.4)
    sm = res.daily.set_index("date")["smoothed"]
    err = (sm - truth.reindex(sm.index)).abs().mean()
    assert err < 0.8                       # tracks the hidden state
    assert (res.daily["filtered_sd"] > 0).all()


def test_kalman_surprise_uses_only_the_past():
    polls, _ = synthetic_polls(seed=1)
    res = kalman.fit(polls)
    p = res.polls
    first = p.iloc[0]
    # prior mean of the very first poll is the initial guess, not the poll itself
    assert first["surprise"] == pytest.approx(first["adjusted"] - first["prior_mean"])
    assert p["surprise"].abs().mean() < 3


def test_window_changes_uses_trading_days():
    idx = pd.bdate_range("2026-01-01", periods=10)
    m = pd.DataFrame({"spread_bp": np.arange(10.0), "bund_10y": 2.0, "eurchf": 1.0}, index=idx)
    w = surprises.window_changes(m, pd.Series([pd.Timestamp("2026-01-07")]))
    # last close before 6 Jan is 5 Jan (value 2), last close on or before 8 Jan is value 5
    assert w.loc[0, "d_spread"] == pytest.approx(3.0)


def test_remove_reversed_spikes():
    x = pd.Series([50, 51, 20, 52, 53, 30, 31.0])  # 20 is a reversed spike; the fall to 30 is a real shock
    out = data.remove_reversed_spikes(x)
    assert np.isnan(out.iloc[2])
    assert out.iloc[5] == 30


def test_benjamini_hochberg():
    p = pd.Series({"a": 0.001, "b": 0.02, "c": 0.04, "d": 0.5})
    bh = ts.benjamini_hochberg(p)
    assert bh.loc["a", "p_bh"] == pytest.approx(0.004)
    assert bh.loc["c", "p_bh"] == pytest.approx(0.0533, abs=1e-3)
    assert bh["significant"].tolist() == [True, True, False, False]


def test_local_projections_recover_effect():
    rng = np.random.default_rng(3)
    n = 600
    shock = rng.normal(0, 1, n)
    y = np.cumsum(2.0 * shock + rng.normal(0, 0.5, n))  # permanent effect of 2 per unit
    df = pd.DataFrame({"y": y, "s": shock})
    lp = ts.local_projections(df, "y", "s", horizons=4, lags=1)
    assert lp["coef"].between(1.7, 2.3).all()


def test_rolling_beta_drops_flat_windows():
    rng = np.random.default_rng(4)
    x = np.r_[np.zeros(60), rng.normal(0, 1, 100)]
    df = pd.DataFrame({"x": x, "y": 3 * x + rng.normal(0, 0.1, 160)})
    rb = ts.rolling_beta(df, "y", "x", window=26, min_x_std=0.3)
    assert rb.index.min() >= 60
    assert rb["beta"].iloc[-1] == pytest.approx(3, abs=0.2)


def test_engle_granger_on_cointegrated_series():
    rng = np.random.default_rng(5)
    x = np.cumsum(rng.normal(0, 1, 400))
    y = 1.5 * x + rng.normal(0, 1, 400)
    res = ts.engle_granger_ecm(pd.DataFrame({"y": y, "x": x}), "y", "x")
    assert res["cointegrated"]
    assert res["long_run_beta"] == pytest.approx(1.5, abs=0.05)
    assert res["ecm"].loc["ec_lag", "coef"] < 0


def test_copula_densities_match_statsmodels():
    from statsmodels.distributions.copula.api import ClaytonCopula, GaussianCopula, GumbelCopula, StudentTCopula
    rng = np.random.default_rng(0)
    u, v = rng.uniform(0.02, 0.98, 40), rng.uniform(0.02, 0.98, 40)
    uv = np.c_[u, v]
    assert np.allclose(copulas.gaussian_logpdf(u, v, 0.4), GaussianCopula(0.4).logpdf(uv))
    assert np.allclose(copulas.student_logpdf(u, v, 0.4, 5), StudentTCopula(0.4, df=5).logpdf(uv))
    assert np.allclose(copulas.clayton_logpdf(u, v, 2.0), ClaytonCopula(2.0).logpdf(uv))
    assert np.allclose(copulas.gumbel_logpdf(u, v, 1.7), GumbelCopula(1.7).logpdf(uv))


def test_copula_fit_selects_gumbel_for_upper_tail_dependence():
    from statsmodels.distributions.copula.api import GumbelCopula
    s = GumbelCopula(2.0).rvs(2000, random_state=np.random.default_rng(1))
    fit = copulas.fit_all(s[:, 0], s[:, 1])
    assert fit.iloc[0]["family"] == "gumbel"
    assert fit.iloc[0]["lambda_upper"] == pytest.approx(2 - 2 ** 0.5, abs=0.06)


def test_event_study_detects_a_jump():
    idx = pd.bdate_range("2024-01-01", periods=200)
    x = pd.Series(np.random.default_rng(2).normal(0, 1, 200), index=idx)
    x.iloc[120] += 15
    ev = pd.DataFrame({"date": [idx[120]], "event": ["shock"]})
    out = events.event_study(x, ev)
    assert out.loc[0, "car"] > 10 and out.loc[0, "p"] < 0.01
