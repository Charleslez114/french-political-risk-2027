"""Bivariate copulas fitted by maximum likelihood on pseudo-observations.

Used to measure **tail dependence** between political shocks and spread
shocks (H6). A Gaussian copula has no tail dependence, so a better fit of a
Student-t or Gumbel copula means extreme political moves and extreme spread
widening tend to happen together.

Families: Gaussian, Student-t, Clayton (lower tail), Gumbel (upper tail).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import optimize, stats


def pseudo_obs(x: pd.Series | np.ndarray) -> np.ndarray:
    """Ranks scaled to (0, 1): u_i = rank_i / (n + 1)."""
    x = np.asarray(x, float)
    return stats.rankdata(x) / (len(x) + 1)


# ---------------------------------------------------------- log-densities
def gaussian_logpdf(u, v, rho):
    x, y = stats.norm.ppf(u), stats.norm.ppf(v)
    r2 = 1 - rho**2
    return -0.5 * np.log(r2) - (rho**2 * (x**2 + y**2) - 2 * rho * x * y) / (2 * r2)


def student_logpdf(u, v, rho, nu):
    x, y = stats.t.ppf(u, nu), stats.t.ppf(v, nu)
    r2 = 1 - rho**2
    from scipy.special import gammaln
    c = gammaln((nu + 2) / 2) + gammaln(nu / 2) - 2 * gammaln((nu + 1) / 2) - 0.5 * np.log(r2)
    q = (x**2 + y**2 - 2 * rho * x * y) / (nu * r2)
    return (c - (nu + 2) / 2 * np.log1p(q)
            + (nu + 1) / 2 * (np.log1p(x**2 / nu) + np.log1p(y**2 / nu)))


def clayton_logpdf(u, v, theta):
    return (np.log1p(theta) - (1 + theta) * (np.log(u) + np.log(v))
            - (2 + 1 / theta) * np.log(u**-theta + v**-theta - 1))


def gumbel_logpdf(u, v, theta):
    lu, lv = -np.log(u), -np.log(v)
    a = (lu**theta + lv**theta) ** (1 / theta)
    return (-a + (theta - 1) * (np.log(lu) + np.log(lv)) - np.log(u) - np.log(v)
            + (1 / theta - 2) * np.log(lu**theta + lv**theta) + np.log(a + theta - 1))


# ------------------------------------------------------------------- fit
def fit_all(x, y) -> pd.DataFrame:
    """Fit the four families; returns parameters, log-likelihood, AIC and
    lower / upper tail dependence coefficients."""
    u, v = pseudo_obs(x), pseudo_obs(y)
    rows = []

    tau = stats.kendalltau(u, v)[0]
    rho0 = np.sin(np.pi * tau / 2)

    res = optimize.minimize_scalar(lambda r: -gaussian_logpdf(u, v, r).sum(), bounds=(-0.99, 0.99), method="bounded")
    rows.append({"family": "gaussian", "param": f"rho={res.x:.3f}", "loglik": -res.fun, "k": 1,
                 "lambda_lower": 0.0, "lambda_upper": 0.0})

    def nll_t(p):
        r, lnu = p
        return -student_logpdf(u, v, np.tanh(r), np.exp(lnu)).sum()
    res = optimize.minimize(nll_t, x0=[np.arctanh(np.clip(rho0, -0.9, 0.9)), np.log(8)], method="Nelder-Mead")
    rho, nu = np.tanh(res.x[0]), np.exp(res.x[1])
    lam = 2 * stats.t.cdf(-np.sqrt((nu + 1) * (1 - rho) / (1 + rho)), nu + 1)
    rows.append({"family": "student_t", "param": f"rho={rho:.3f}, nu={nu:.1f}", "loglik": -res.fun, "k": 2,
                 "lambda_lower": lam, "lambda_upper": lam})

    if tau > 0:
        res = optimize.minimize_scalar(lambda t: -clayton_logpdf(u, v, t).sum(), bounds=(1e-4, 20), method="bounded")
        rows.append({"family": "clayton", "param": f"theta={res.x:.3f}", "loglik": -res.fun, "k": 1,
                     "lambda_lower": 2 ** (-1 / res.x), "lambda_upper": 0.0})
        res = optimize.minimize_scalar(lambda t: -gumbel_logpdf(u, v, t).sum(), bounds=(1.0001, 20), method="bounded")
        rows.append({"family": "gumbel", "param": f"theta={res.x:.3f}", "loglik": -res.fun, "k": 1,
                     "lambda_lower": 0.0, "lambda_upper": 2 - 2 ** (1 / res.x)})

    out = pd.DataFrame(rows)
    out["aic"] = 2 * out["k"] - 2 * out["loglik"]
    out["kendall_tau"] = tau
    out["n"] = len(u)
    return out.sort_values("aic").reset_index(drop=True)


def empirical_tail_dependence(x, y, q: float = 0.9) -> float:
    """P(V > q | U > q) on pseudo-observations: empirical upper tail dependence."""
    u, v = pseudo_obs(x), pseudo_obs(y)
    mask = u > q
    return float((v[mask] > q).mean()) if mask.any() else float("nan")
