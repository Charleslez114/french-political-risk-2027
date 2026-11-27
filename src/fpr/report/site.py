"""Static dashboard (``site/index.html``) built with Plotly and published on
GitHub Pages. One self-contained page: data collected, Stage 1 results,
Stage 2 forecasts. Plotly.js is loaded from its CDN."""

from __future__ import annotations

import html
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from fpr import config
from fpr.analysis import data, events

SITE = config.ROOT / "site"
REPO = "https://github.com/Charleslez114/french-political-risk-2027"

BLOC_COLORS = {
    "far_right": "#1f3b73", "radical_left": "#c0392b", "left": "#e67e9a", "centre": "#f0a500",
    "right": "#2e86c1", "other": "#8e8e8e", "anti_system": "#6c3483",
}
CAMPAIGN_COLORS = {2017: "#7f8c8d", 2022: "#16a085", 2027: "#6c3483"}
LAYOUT = dict(template="plotly_white", margin=dict(l=50, r=20, t=40, b=40), height=380,
              font=dict(family="Inter, system-ui, -apple-system, Segoe UI, Roboto, sans-serif", size=12),
              legend=dict(orientation="h", y=-0.18), hovermode="x unified")


def _fig(fig: go.Figure, title: str, **kw) -> go.Figure:
    fig.update_layout(**{**LAYOUT, **kw}, title=dict(text=title, x=0, font=dict(size=14)))
    return fig


def _html(fig: go.Figure | None) -> str:
    if fig is None:
        return "<p class='na'>Not available yet.</p>"
    return fig.to_html(full_html=False, include_plotlyjs=False,
                       config={"displaylogo": False, "responsive": True})


def _table(df: pd.DataFrame | None, digits: int = 3, max_rows: int = 60) -> str:
    if df is None or len(df) == 0:
        return "<p class='na'>Not available yet.</p>"
    d = df.head(max_rows).copy()
    for c in d.columns:
        if pd.api.types.is_float_dtype(d[c]):
            d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:,.{digits}f}")
    return d.to_html(index=False, classes="tbl", border=0, escape=True)


# ---------------------------------------------------------------- data charts
def coverage_table(base: Path) -> pd.DataFrame:
    sources = {
        "spread_oat_bund": "Banque de France (TEC 10) + Bundesbank", "yields_daily": "Banque de France, Bundesbank",
        "tec_curve": "Banque de France via DBnomics", "fx_eurchf": "ECB via Bundesbank",
        "yields_monthly_ecb": "ECB Data Portal", "equities": "Yahoo Finance", "polls": "Wikipedia",
        "campaign_events": "Wikipedia", "polymarket": "Polymarket", "manifold": "Manifold",
        "wikipedia_pageviews": "Wikimedia", "wikipedia_edits": "MediaWiki", "google_trends": "Google Trends",
        "news_gdelt": "GDELT", "youtube_coverage": "YouTube Data API", "youtube_channels": "YouTube Data API",
    }
    rows = []
    for name, src in sources.items():
        if not data.exists(name, base):
            rows.append({"dataset": name, "source": src, "rows": 0, "first": "", "last": "", "status": "pending"})
            continue
        df = data.read(name, base)
        col = "date" if "date" in df else ("fieldwork_end" if "fieldwork_end" in df else None)
        first = df[col].min().date().isoformat() if col else ""
        last = df[col].max().date().isoformat() if col else ""
        rows.append({"dataset": name, "source": src, "rows": len(df), "first": first, "last": last, "status": "ok"})
    return pd.DataFrame(rows)


def fig_spread(base: Path, s1: dict) -> go.Figure:
    d = data.market_daily(base)
    fig = go.Figure()
    fig.add_scatter(x=d.index, y=d["spread_bp"], name="OAT–Bund spread (daily)", line=dict(color="#1f3b73", width=1.4))
    try:
        fm = data.france_spread_monthly(base)
        fig.add_scatter(x=fm.index, y=fm, name="FR–DE spread (ECB, monthly)", line=dict(color="#aab7c4", dash="dot"))
    except Exception:
        pass
    if "markov" in s1:
        p = s1["markov"]["p_stress"]
        fig.add_scatter(x=p.index, y=p * 100, name="P(stress regime) %", yaxis="y2", fill="tozeroy",
                        line=dict(width=0), fillcolor="rgba(192,57,43,0.12)")
    for date, label in events.KEY_EVENTS:
        if pd.Timestamp(date) >= d.index.min():
            fig.add_vline(x=pd.Timestamp(date), line=dict(color="rgba(0,0,0,0.2)", width=1, dash="dot"))
            fig.add_annotation(x=pd.Timestamp(date), y=1, yref="paper", text=label.split(",")[0][:28],
                               showarrow=False, textangle=-90, xanchor="right", yanchor="top",
                               font=dict(size=9, color="#666"))
    return _fig(fig, "OAT–Bund 10-year spread (bp) and Markov stress regime", height=460,
                yaxis=dict(title="bp"), yaxis2=dict(overlaying="y", side="right", range=[0, 100], showgrid=False,
                                                       title="P(stress) %"))


def fig_yields(base: Path) -> go.Figure:
    d = data.market_daily(base)
    fig = go.Figure()
    fig.add_scatter(x=d.index, y=d["oat_10y"], name="France 10y (TEC 10)", line=dict(color="#1f3b73"))
    fig.add_scatter(x=d.index, y=d["bund_10y"], name="Germany 10y (Bund)", line=dict(color="#f0a500"))
    return _fig(fig, "10-year government bond yields (%)")


def fig_curve(s2: dict) -> go.Figure | None:
    if "dns" not in s2:
        return None
    c = s2["dns"]["curve"]
    fig = go.Figure()
    for lag, name, color in ((0, "Latest", "#1f3b73"), (52, "1 year before", "#7f8c8d"), (104, "2 years before", "#bdc3c7")):
        if len(c) > lag:
            row = c.iloc[-1 - lag]
            fig.add_scatter(x=list(c.columns), y=row.values, name=f"{name} ({row.name.date()})",
                            mode="lines+markers", line=dict(color=color))
    return _fig(fig, "French yield curve (TEC, %)", xaxis=dict(title="maturity (years)"), hovermode="closest")


def fig_dns_factors(s2: dict) -> go.Figure | None:
    if "dns" not in s2:
        return None
    f = s2["dns"]["factors"]
    fig = go.Figure()
    for c, col in (("level", "#1f3b73"), ("slope", "#c0392b"), ("curvature", "#16a085")):
        fig.add_scatter(x=f.index, y=f[c], name=c, line=dict(color=col))
    return _fig(fig, "Nelson–Siegel factors of the French curve (weekly)")


def fig_poll_index(s1: dict) -> go.Figure:
    idx = s1["poll_index"]
    fig = go.Figure()
    for elec, g in idx["daily"].groupby("election"):
        col = CAMPAIGN_COLORS.get(int(elec), "#333")
        up, lo = g["filtered"] + 2 * g["filtered_sd"], g["filtered"] - 2 * g["filtered_sd"]
        fig.add_scatter(x=np.r_[g.index, g.index[::-1]], y=np.r_[up, lo[::-1]], fill="toself", line=dict(width=0),
                        fillcolor="rgba(108,52,131,0.10)", hoverinfo="skip", showlegend=False)
        fig.add_scatter(x=g.index, y=g["filtered"], name=f"Kalman index ({int(elec)} campaign)", line=dict(color=col))
        p = idx["polls"][idx["polls"]["election"] == elec]
        fig.add_scatter(x=p["date"], y=p["adjusted"], mode="markers", name=f"polls, house-adjusted ({int(elec)})",
                        marker=dict(size=4, color=col, opacity=0.35), text=p["firm"],
                        hovertemplate="%{text}: %{y:.1f}%<extra></extra>")
    return _fig(fig, "Anti-system first-round share (far right + radical left), %", height=440, hovermode="closest")


def fig_blocs(s1: dict) -> go.Figure | None:
    bi = s1.get("bloc_indices")
    if not bi:
        return None
    fig = go.Figure()
    for bloc, res in bi.items():
        if bloc == "anti_system":
            continue
        d = res.daily
        fig.add_scatter(x=d["date"], y=d["smoothed"], name=config.BLOCS.get(bloc, bloc).split(" (")[0],
                        line=dict(color=BLOC_COLORS.get(bloc, "#333")))
    return _fig(fig, "2027 campaign: first-round share by bloc (Kalman smoother, %)", height=420)


def fig_house(s1: dict) -> go.Figure | None:
    he = s1["poll_index"]["house_effects"].get(2027)
    if he is None:
        return None
    he = he.sort_values()
    fig = go.Figure(go.Bar(x=he.values, y=he.index, orientation="h",
                           marker_color=["#c0392b" if v > 0 else "#2e86c1" for v in he.values]))
    return _fig(fig, "House effects on the anti-system share, 2027 (pp vs average pollster)",
                height=max(260, 28 * len(he)), hovermode="closest", xaxis=dict(title="percentage points"))


def fig_markets(base: Path) -> go.Figure | None:
    if not data.exists("polymarket", base):
        return None
    pm = data.read("polymarket", base)
    win = pm[pm["event_slug"] == config.POLYMARKET_EVENTS[0]]
    top = win.sort_values("date").groupby("candidate")["prob"].last().nlargest(6).index
    fig = go.Figure()
    for c in top:
        g = win[win["candidate"] == c]
        fig.add_scatter(x=g["date"], y=g["prob"] * 100, name=f"{c} (Polymarket)",
                        line=dict(color=BLOC_COLORS.get(config.bloc_of().get(c, "other"), "#333")))
    if data.exists("manifold", base):
        m = data.manifold_daily(base)
        m = m[m.index >= win["date"].min()]
        fig.add_scatter(x=m.index, y=m * 100, name="Marine Le Pen (Manifold)", line=dict(color="#1f3b73", dash="dot"))
    return _fig(fig, "Prediction markets: probability of winning the 2027 election (%)", height=420)


def fig_attention(base: Path) -> go.Figure | None:
    if not data.exists("wikipedia_pageviews", base):
        return None
    pv = data.pageviews_by_bloc(base).resample(data.WEEK).sum()
    pv = pv[pv.index >= "2022-01-01"]
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    for col, name, color in (("views_fr_anti_system", "French Wikipedia, anti-system candidates", "#6c3483"),
                             ("views_fr_total", "French Wikipedia, all candidates", "#bbb"),
                             ("views_en_anti_system", "English Wikipedia, anti-system (right axis)", "#16a085")):
        if col in pv:
            fig.add_scatter(x=pv.index, y=pv[col], name=name, line=dict(color=color),
                            secondary_y=col.startswith("views_en"))
    return _fig(fig, "Online attention: weekly Wikipedia page views", height=400)


def fig_edits(base: Path) -> go.Figure | None:
    if not data.exists("wikipedia_edits", base):
        return None
    e = data.edits_by_bloc(base).resample(data.WEEK).sum()
    e = e[e.index >= "2022-01-01"]
    fig = go.Figure()
    fig.add_bar(x=e.index, y=e["edits_total"], name="edits (all candidates)", marker_color="#aab7c4")
    fig.add_bar(x=e.index, y=e["reverts_total"], name="reverts", marker_color="#c0392b")
    return _fig(fig, "Wikipedia edit activity on candidate pages (weekly)", barmode="overlay")


def fig_trends(base: Path) -> go.Figure | None:
    if not data.exists("google_trends", base):
        return None
    t = data.read("google_trends", base)
    t = t[t["timeframe"] == t["timeframe"].iloc[-1]]
    top = t.groupby("term")["interest"].mean().nlargest(8).index
    fig = go.Figure()
    for term in top:
        g = t[t["term"] == term]
        fig.add_scatter(x=g["date"], y=g["interest"], name=term)
    return _fig(fig, "Google searches in France (last 3 months, chain-linked index)")


def fig_banks(base: Path) -> go.Figure | None:
    if not data.exists("equities", base):
        return None
    eq = data.read("equities", base).pivot_table(index="date", columns="ticker", values="close")
    eq = eq[eq.index >= "2023-01-01"].ffill()
    eq = eq / eq.iloc[0] * 100
    fig = go.Figure()
    for tk, color in (("BNP.PA", "#16a085"), ("GLE.PA", "#c0392b"), ("ACA.PA", "#2e86c1"),
                      ("EXV1.DE", "#333333"), ("^FCHI", "#f0a500")):
        if tk in eq:
            fig.add_scatter(x=eq.index, y=eq[tk], name=config.EQUITY_TICKERS.get(tk, tk), line=dict(color=color))
    fig.add_vline(x=pd.Timestamp("2024-06-10"), line=dict(color="rgba(0,0,0,0.3)", dash="dot"))
    return _fig(fig, "French banks vs euro-area banks (rebased to 100, Jan 2023)")


# ---------------------------------------------------------- analysis charts
def fig_surprise(s1: dict) -> go.Figure | None:
    if "surprises" not in s1:
        return None
    reg = s1["surprises"]["regression"]
    d = reg["data"].dropna(subset=["d_spread", "surprise"])
    b = reg["table"].loc["surprise", "coef"]
    x = np.linspace(d["surprise"].min(), d["surprise"].max(), 2)
    fig = go.Figure()
    fig.add_scatter(x=d["surprise"], y=d["d_spread"], mode="markers", name="publication days",
                    marker=dict(size=6, color="#6c3483", opacity=0.5), text=d["date"].dt.date.astype(str),
                    hovertemplate="%{text}<br>surprise %{x:.1f} pp<br>Δspread %{y:.1f} bp<extra></extra>")
    fig.add_scatter(x=x, y=d["d_spread"].mean() + b * (x - d["surprise"].mean()), name=f"slope {b:.2f} bp/pp",
                    line=dict(color="#c0392b"))
    return _fig(fig, "Poll surprise vs spread change around publication", hovermode="closest",
                xaxis=dict(title="surprise in anti-system share (pp)"), yaxis=dict(title="Δ spread (bp)"))


def fig_lp(s1: dict) -> go.Figure | None:
    if "local_projections" not in s1:
        return None
    lp = s1["local_projections"]
    fig = go.Figure()
    fig.add_scatter(x=np.r_[lp["h"], lp["h"][::-1]], y=np.r_[lp["high"], lp["low"][::-1]], fill="toself",
                    line=dict(width=0), fillcolor="rgba(31,59,115,0.15)", name="95% CI", hoverinfo="skip")
    fig.add_scatter(x=lp["h"], y=lp["coef"], name="response", line=dict(color="#1f3b73"), mode="lines+markers")
    fig.add_hline(y=0, line=dict(color="#999"))
    return _fig(fig, "Local projections: spread response (bp) to +1 pp anti-system share",
                xaxis=dict(title="weeks after the shock"), hovermode="closest")


def fig_events(s1: dict, series: str) -> go.Figure | None:
    if "event_study" not in s1:
        return None
    e = s1["event_study"]
    e = e[e["series"] == series].copy()
    if e.empty:
        return None
    unit, color, title = (("bp", "#1f3b73", "OAT–Bund spread") if series == "spread_bp"
                          else ("%", "#16a085", "French banks, excess return vs euro-area banks"))
    e["label"] = e["date"] + "  " + e["event"].str.slice(0, 70)
    e["color"] = np.where(e["p"] < 0.05, color, "#c8ccd2")
    fig = go.Figure(go.Bar(x=e["car"], y=e["label"], orientation="h", marker_color=e["color"],
                           customdata=np.c_[e["t"], e["p"]],
                           hovertemplate="%{y}<br>CAR %{x:.2f} " + unit + " (t = %{customdata[0]:.2f}, "
                                         "p = %{customdata[1]:.3f})<extra></extra>"))
    fig.add_vline(x=0, line=dict(color="#999"))
    return _fig(fig, f"Event study: {title}, cumulative abnormal change over [−1, +3] days ({unit}); "
                     f"coloured bars: p < 0.05", height=max(300, 24 * len(e) + 110), hovermode="closest",
                margin=dict(l=470, r=20, t=50, b=40), yaxis=dict(autorange="reversed", tickfont=dict(size=10)))


def fig_quantile(s1: dict) -> go.Figure | None:
    if "quantile_regression" not in s1:
        return None
    q = s1["quantile_regression"]
    q = q[(q["var"] == "d_poll") & (q["q"] != "ols")]
    fig = go.Figure()
    fig.add_scatter(x=q["q"], y=q["coef"], error_y=dict(type="data", symmetric=False,
                    array=q["high"] - q["coef"], arrayminus=q["coef"] - q["low"]),
                    mode="markers+lines", line=dict(color="#6c3483"), name="coefficient")
    fig.add_hline(y=0, line=dict(color="#999"))
    return _fig(fig, "Quantile regression: effect of Δ anti-system share across the distribution of Δ spread",
                xaxis=dict(title="quantile"), hovermode="closest")


def fig_rolling(s1: dict) -> go.Figure | None:
    if "rolling_beta" not in s1:
        return None
    rb = s1["rolling_beta"]
    fig = go.Figure()
    fig.add_scatter(x=np.r_[rb.index, rb.index[::-1]], y=np.r_[rb["high"], rb["low"][::-1]], fill="toself",
                    line=dict(width=0), fillcolor="rgba(108,52,131,0.15)", hoverinfo="skip", name="95% CI")
    fig.add_scatter(x=rb.index, y=rb["beta"], line=dict(color="#6c3483"), name="26-week β")
    fig.add_hline(y=0, line=dict(color="#999"))
    return _fig(fig, "Rolling sensitivity of weekly spread changes to poll changes (bp per pp)")


def fig_forecast_skill(s2: dict) -> go.Figure | None:
    if "summary" not in s2:
        return None
    s = s2["summary"]
    s = s[s["model"] != "historical_mean"]
    fig = go.Figure()
    for h, color in zip(sorted(s["h"].unique()), ("#1f3b73", "#16a085", "#f0a500")):
        g = s[s["h"] == h]
        fig.add_bar(x=g["model"], y=g["crps_vs_rw_pct"], name=f"h = {h} week(s)", marker_color=color)
    fig.add_hline(y=0, line=dict(color="#999"))
    return _fig(fig, "Forecast skill: CRPS relative to the random walk (%, lower is better)", barmode="group",
                hovermode="closest")


def fig_fan(s1: dict, s2: dict) -> go.Figure | None:
    if "latest" not in s2:
        return None
    y = s1["weekly"]["spread_bp"].dropna()
    y = y[y.index >= y.index[-1] - pd.Timedelta(weeks=104)]
    lt = s2["latest"]
    best = s2["summary"][s2["summary"]["h"] == 4].iloc[0]["model"] if "summary" in s2 else "arima_garch"
    f = lt[lt["model"] == best].sort_values("h")
    dates = pd.to_datetime(f["target_date"])
    x = [y.index[-1], *dates]

    def path(col):
        return [y.iloc[-1], *f[col]]
    fig = go.Figure()
    fig.add_scatter(x=y.index, y=y, name="spread", line=dict(color="#1f3b73"))
    for lo, hi, alpha in (("q05", "q95", 0.12), ("q25", "q75", 0.25)):
        fig.add_scatter(x=x + x[::-1], y=path(hi) + path(lo)[::-1], fill="toself", line=dict(width=0),
                        fillcolor=f"rgba(108,52,131,{alpha})", name=f"{lo[1:]}–{hi[1:]}% band", hoverinfo="skip")
    fig.add_scatter(x=x, y=path("q50"), name=f"median ({best})", line=dict(color="#6c3483", dash="dash"))
    return _fig(fig, f"Spread forecast fan chart (best model at 4 weeks: {best})")


def fig_scenarios(s2: dict) -> go.Figure | None:
    if "scenarios" not in s2:
        return None
    sc = s2["scenarios"]
    fig = go.Figure()
    fig.add_histogram(x=sc["samples"], nbinsx=80, histnorm="probability", marker_color="#6c3483", name="mixture")
    fig.add_vline(x=sc["current_spread"], line=dict(color="#1f3b73"), annotation_text="current")
    fig.add_vline(x=sc["expected_spread"], line=dict(color="#c0392b", dash="dash"), annotation_text="expected")
    return _fig(fig, "Spread one week after the 2027 second round: scenario mixture (bp)",
                hovermode="closest", xaxis=dict(title="bp"), yaxis=dict(title="probability"))


# ------------------------------------------------------------------- page
CSS = """
:root{--ink:#1d2433;--muted:#667085;--line:#e6e8ec;--accent:#6c3483;--bg:#fafbfc}
*{box-sizing:border-box}body{margin:0;font-family:Inter,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
color:var(--ink);background:var(--bg);line-height:1.55}
header{background:#141b2d;color:#fff;padding:36px 24px 28px}header .wrap{max-width:1180px;margin:auto}
header h1{margin:0 0 6px;font-size:28px;letter-spacing:-.3px}header p{margin:0;color:#c9cfdb;max-width:820px}
header a{color:#c7b3e6}
nav{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--line);z-index:10}
nav .wrap{max-width:1180px;margin:auto;display:flex;gap:18px;padding:10px 24px;overflow-x:auto;font-size:14px}
nav a{color:var(--muted);text-decoration:none;white-space:nowrap}nav a:hover{color:var(--accent)}
main{max-width:1180px;margin:auto;padding:12px 24px 60px}
section{margin-top:34px}h2{font-size:21px;margin:0 0 4px}h3{font-size:16px;margin:22px 0 4px}
.lead{color:var(--muted);margin:0 0 14px;max-width:860px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-top:20px}
.kpi{background:#fff;color:var(--ink);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.kpi b{display:block;font-size:24px;letter-spacing:-.3px}.kpi span{color:var(--muted);font-size:12.5px}
.card{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin:12px 0}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:900px){.grid2{grid-template-columns:1fr}}
.tbl{border-collapse:collapse;width:100%;font-size:12.5px}.tbl th,.tbl td{padding:6px 8px;border-bottom:1px solid var(--line);
text-align:right}.tbl th{background:#f5f6f8;font-weight:600}.tbl td:first-child,.tbl th:first-child{text-align:left}
.scroll{overflow-x:auto}.na{color:var(--muted);font-style:italic}
.note{background:#f6f1fa;border-left:3px solid var(--accent);padding:10px 14px;border-radius:6px;font-size:14px;margin:12px 0}
footer{color:var(--muted);font-size:13px;text-align:center;padding:30px}
"""


def build(base: Path, s1: dict, s2: dict, head: dict, out: Path = SITE) -> Path:
    def card(fig):
        return f"<div class='card'>{_html(fig)}</div>"

    def tcard(df, digits=3):
        return f"<div class='card scroll'>{_table(df, digits)}</div>"

    sc = s2.get("scenarios")
    w = (sc or {}).get("scenarios")
    weights = w.set_index("scenario")["weight"].to_dict() if w is not None else {}
    kpis = [
        (f"{head['spread_bp']:.0f} bp", f"OAT–Bund spread ({head['spread_date']})"),
        (f"{head['anti_system_share']:.1f}%", f"Anti-system share, Kalman ({head['anti_system_date']})"),
        (f"{weights.get('far_right', float('nan')):.0%}", "Far-right win probability (Polymarket)"),
        (f"{sc['expected_spread']:.0f} bp" if sc else "–", "Expected spread after the election (scenarios)"),
        (f"{sc['prob_above'][150]:.0%}" if sc else "–", "P(spread > 150 bp) after the election"),
    ]
    kpi_html = "".join(f"<div class='kpi'><b>{html.escape(v)}</b><span>{html.escape(k)}</span></div>" for v, k in kpis)

    surprise_txt = ""
    if "surprises" in s1:
        t = s1["surprises"]["regression"]["table"].loc["surprise"]
        surprise_txt = (f"A 1-point surprise in the anti-system share moves the spread by <b>{t['coef']:+.2f} bp</b> "
                        f"(95% CI {t['ci_low']:+.2f} to {t['ci_high']:+.2f}, p = {t['p']:.2f}, "
                        f"{s1['surprises']['regression']['n']} publication days).")
    stale = ""
    if head["spread_date"] < (pd.Timestamp.today() - pd.Timedelta(days=21)).date().isoformat():
        stale = ("<div class='note'>The French yield stops on " + head["spread_date"] +
                 ": the free DBnomics mirror lags the Banque de France. Adding the free <code>WEBSTAT_API_KEY</code> "
                 "secret to the repository brings it up to date.</div>")

    body = f"""
<header><div class="wrap">
<h1>French Political Risk 2027</h1>
<p>Do markets price the 2027 French presidential election, and does free alternative data see it coming first?
Data collected daily from 15 free sources, analysed with time-series econometrics and probabilistic forecasting.
<a href="{REPO}">Code and methodology on GitHub</a>.</p>
<div class="kpis">{kpi_html}</div>
</div></header>
<nav><div class="wrap"><a href="#markets">Markets</a><a href="#polls">Polls</a><a href="#altdata">Alternative data</a>
<a href="#stage1">Stage 1: explaining</a><a href="#stage2">Stage 2: forecasting</a><a href="#scenarios">Election scenarios</a>
<a href="#coverage">Data coverage</a></div></nav>
<main>
{stale}
<section id="markets"><h2>Markets</h2><p class="lead">The OAT–Bund spread is the extra yield investors demand to hold
French rather than German 10-year debt: the market price of French-specific risk.</p>
{card(fig_spread(base, s1))}<div class="grid2">{card(fig_yields(base))}{card(fig_banks(base))}</div>
<div class="grid2">{card(fig_curve(s2))}{card(fig_dns_factors(s2))}</div></section>

<section id="polls"><h2>Polls</h2><p class="lead">Every published poll since 2012, aggregated with a Kalman filter that
corrects each pollster's house effect. The shaded band is ±2 standard deviations of the real-time estimate.</p>
{card(fig_poll_index(s1))}<div class="grid2">{card(fig_blocs(s1))}{card(fig_house(s1))}</div></section>

<section id="altdata"><h2>Alternative data</h2><p class="lead">Prediction markets, online attention and controversy
signals, collected every day.</p>
{card(fig_markets(base))}<div class="grid2">{card(fig_attention(base))}{card(fig_edits(base))}</div>
{card(fig_trends(base))}</section>

<section id="stage1"><h2>Stage 1: explaining the spread</h2>
<p class="lead">Can political information explain the spread once rates and euro-area risk are controlled for?</p>
<div class="note">{surprise_txt} Polls alone do not move the spread in a measurable way, while institutional
events (the June 2024 dissolution, government collapses) do. See the <a href="{REPO}/blob/main/reports/ANALYSIS.md">full report</a>.</div>
<div class="grid2">{card(fig_surprise(s1))}{card(fig_lp(s1))}</div>
{card(fig_events(s1, "spread_bp"))}{card(fig_events(s1, "bank_excess_pct"))}
<div class="grid2">{card(fig_quantile(s1))}{card(fig_rolling(s1))}</div>
<h3>Cointegration and error-correction model, by campaign</h3>{tcard(s1.get("cointegration", {}).get("summary"))}
<h3>Tail dependence (copulas)</h3>{tcard(s1.get("copulas", {}).get("weekly"))}
<h3>Markov-switching regimes</h3>{tcard(s1.get("markov", {}).get("regimes"))}
<h3>Multiple-testing correction (Benjamini–Hochberg)</h3>
{tcard(s1["multiple_testing"].reset_index().rename(columns={"index": "test"}) if "multiple_testing" in s1 else None)}
</section>

<section id="stage2"><h2>Stage 2: forecasting the spread</h2>
<p class="lead">Every model is re-estimated at each forecast origin with past data only (walk-forward since 2019) and
scored on full predictive distributions against a random walk.</p>
<div class="grid2">{card(fig_fan(s1, s2))}{card(fig_forecast_skill(s2))}</div>
<h3>Forecast evaluation</h3>{tcard(s2.get("summary"))}
<h3>Value-at-Risk backtest (95%, widening side)</h3>{tcard(s2.get("var_backtest"))}
<h3>Dynamic Nelson–Siegel vs random walk, 10-year OAT</h3>{tcard((s2.get("dns") or {}).get("summary"))}
</section>

<section id="scenarios"><h2>Election-scenario engine</h2>
<p class="lead">Spread one week after the second round, as a mixture of outcomes weighted by Polymarket. Shifts come from
historical analogues measured in the data; mapping a 2027 outcome to an analogue is an assumption, so the
sensitivity table shows how much it matters.</p>
{card(fig_scenarios(s2))}
<div class="grid2"><div>{"<h3>Scenarios</h3>" + tcard(w)}</div>
<div>{"<h3>Analogues</h3>" + tcard(sc["analogues"][["name", "shift_bp", "vol_multiplier", "detail"]] if sc else None)}</div></div>
<h3>Sensitivity to the anti-system analogue</h3>{tcard(s2.get("sensitivity"))}
</section>

<section id="coverage"><h2>Data coverage</h2>{tcard(coverage_table(base), 0)}</section>
</main>
<footer>Updated {head['generated_at']} UTC · <a href="{REPO}">github.com/Charleslez114/french-political-risk-2027</a>
· Not investment advice.</footer>"""

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>French Political Risk 2027 — dashboard</title>
<meta name="description" content="OAT-Bund spread, polls, prediction markets and alternative data for the 2027 French presidential election.">
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js" charset="utf-8"></script>
<style>{CSS}</style></head><body>{body}</body></html>"""
    out.mkdir(parents=True, exist_ok=True)
    p = out / "index.html"
    p.write_text(page, encoding="utf-8")
    (out / ".nojekyll").write_text("")
    return p
