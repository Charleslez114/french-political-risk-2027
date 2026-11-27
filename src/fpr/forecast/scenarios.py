"""Election-scenario engine for the OAT-Bund spread.

The spread one week after the second round (25 April 2027) is modelled as a
mixture over election outcomes:

    P(spread) = sum_s  P(outcome s) * P(spread | outcome s)

* Weights P(outcome s) come from the latest Polymarket winner-market prices,
  grouped by bloc (far right, radical left, mainstream).
* P(spread | s) = current spread + base change until the election (bootstrapped
  from the post-2022 TPI regime) + an election shift drawn from historical
  analogues, with volatility scaled as in that analogue.

The analogues are **measured from the data**, not assumed:

* Mainstream win: change from the Friday before the 2017 first round to the
  Monday after the second round (the relief rally after Macron's election).
* Anti-system win: peak widening after the June 2024 dissolution (France) and
  after the May 2018 formation of the M5S-Lega government (Italy, monthly).

Treating a far-right or radical-left presidency like these analogues is an
assumption, stated as such on the dashboard.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from fpr import config
from fpr.analysis import data

ELECTION_DAY = pd.Timestamp("2027-04-25")
RNG = np.random.default_rng(7)
N_SIM = 20000


@dataclass
class Analogue:
    name: str
    shift_bp: float
    vol_multiplier: float
    detail: str


def measure_analogues(base=config.DATA_RAW) -> dict[str, Analogue]:
    d = data.market_daily(base)["spread_bp"].dropna()
    dd = d.diff().dropna()
    out = {}

    # 2017: Friday 21 April -> Monday 8 May 2017
    a, b = d.asof(pd.Timestamp("2017-04-21")), d.asof(pd.Timestamp("2017-05-08"))
    out["mainstream_2017"] = Analogue("Macron elected (2017)", float(b - a), 1.0,
                                      f"spread {a:.0f} -> {b:.0f} bp, 21 Apr -> 8 May 2017")

    # June 2024 dissolution: 7 June -> peak within 20 trading days
    t0 = pd.Timestamp("2024-06-07")
    base_level = d.asof(t0)
    after = d[(d.index > t0)].iloc[:20]
    peak = after.max()
    vol_before = dd[(dd.index <= t0)].iloc[-250:].std()
    vol_after = dd[(dd.index > t0)].iloc[:20].std()
    out["dissolution_2024"] = Analogue("Dissolution (France, June 2024)", float(peak - base_level),
                                       float(vol_after / vol_before),
                                       f"spread {base_level:.0f} -> peak {peak:.0f} bp within 20 trading days")

    # Italy 2018: April -> peak May-December 2018 (monthly IT-DE spread)
    it = data.italy_spread_monthly(base)
    a = it.asof(pd.Timestamp("2018-04-01"))
    peak = it[(it.index >= "2018-05-01") & (it.index <= "2018-12-01")].max()
    it_d = it.diff().dropna()
    vr = it_d["2018-05-01":"2018-12-01"].std() / it_d[:"2018-04-01"].iloc[-36:].std()
    out["italy_2018"] = Analogue("M5S-Lega government (Italy, 2018)", float(peak - a), float(vr),
                                 f"IT-DE spread {a:.0f} -> peak {peak:.0f} bp, Apr -> Dec 2018 (monthly)")
    return out


def scenario_weights(base=config.DATA_RAW) -> tuple[dict[str, float], pd.Timestamp]:
    pm = data.polymarket_daily(base).dropna(how="all")
    last = pm.iloc[-1]
    far = float(last.get("pm_far_right", 0) or 0)
    rad = float(last.get("pm_radical_left", 0) or 0)
    main = float(sum(last.get(f"pm_{b}", 0) or 0 for b in ("centre", "right", "left", "other")))
    tot = far + rad + main
    return {"far_right": far / tot, "radical_left": rad / tot, "mainstream": main / tot}, pm.index[-1]


ANALOGUE_SETS = {
    "both": ("dissolution_2024", "italy_2018"),
    "france_2024_only": ("dissolution_2024",),
    "italy_2018_only": ("italy_2018",),
}


def run(base=config.DATA_RAW, thresholds=(80, 100, 120, 150), anti_analogues=ANALOGUE_SETS["both"]) -> dict:
    spread_w = data.weekly_market(base)["spread_bp"].dropna()
    last_date, last = spread_w.index[-1], float(spread_w.iloc[-1])
    h = max(1, int(np.ceil(((ELECTION_DAY + pd.Timedelta(days=7)) - last_date).days / 7)))

    regime = spread_w[spread_w.index >= data.TPI_START]
    base_changes = (regime.shift(-h) - regime).dropna().to_numpy()
    if len(base_changes) < 20:  # long horizon: scale 1-week changes by sqrt(h)
        base_changes = regime.diff().dropna().to_numpy() * np.sqrt(h)

    an = measure_analogues(base)
    weights, pm_date = scenario_weights(base)
    anti = [an[k] for k in anti_analogues]
    scen = {
        "mainstream": {"weight": weights["mainstream"], "analogues": [an["mainstream_2017"]]},
        "far_right": {"weight": weights["far_right"], "analogues": anti},
        "radical_left": {"weight": weights["radical_left"], "analogues": anti},
    }
    sims, rows = [], []
    for name, s in scen.items():
        n = int(round(N_SIM * s["weight"]))
        if n == 0:
            continue
        pick = RNG.integers(0, len(s["analogues"]), n)        # equal weight across analogues
        shift = np.array([s["analogues"][i].shift_bp for i in pick])
        volm = np.array([s["analogues"][i].vol_multiplier for i in pick])
        draw = last + RNG.choice(base_changes, n) * np.sqrt(volm) + shift
        sims.append(draw)
        rows.append({"scenario": name, "weight": s["weight"],
                     "mean_shift_bp": float(np.mean([a.shift_bp for a in s["analogues"]])),
                     "median_spread": float(np.median(draw)), "q05": float(np.quantile(draw, 0.05)),
                     "q95": float(np.quantile(draw, 0.95))})
    allsim = np.concatenate(sims)
    qs = (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)
    return {
        "as_of_spread": last_date.date().isoformat(), "as_of_polymarket": pm_date.date().isoformat(),
        "current_spread": last, "horizon_weeks": h,
        "analogues": pd.DataFrame([vars(a) | {"key": k} for k, a in an.items()]),
        "scenarios": pd.DataFrame(rows),
        "mixture_quantiles": dict(zip([f"q{int(q * 100):02d}" for q in qs], np.quantile(allsim, qs).tolist())),
        "expected_spread": float(allsim.mean()),
        "prob_above": {t: float((allsim > t).mean()) for t in thresholds},
        "samples": allsim[RNG.integers(0, len(allsim), 4000)],
        "anti_analogues": list(anti_analogues),
    }


def sensitivity(base=config.DATA_RAW) -> pd.DataFrame:
    rows = []
    for name, keys in ANALOGUE_SETS.items():
        r = run(base, anti_analogues=keys)
        rows.append({"anti_system_analogues": name, "expected_spread": r["expected_spread"],
                     "median": r["mixture_quantiles"]["q50"], "q95": r["mixture_quantiles"]["q95"],
                     **{f"p_above_{k}": v for k, v in r["prob_above"].items()}})
    return pd.DataFrame(rows)
