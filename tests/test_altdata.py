import json

import pandas as pd
import pytest

from fpr.collect import pageviews, polymarket, trends
from fpr.storage import upsert_csv


def test_pageviews(fixture_text):
    df = pageviews.parse_pageviews(json.loads(fixture_text("wikimedia_pageviews.json")))
    assert df["date"].tolist()[0] == pd.Timestamp("2026-11-15")
    assert df["views"].sum() == 3123 + 7871 + 7758 + 5129


def test_pageviews_empty():
    assert pageviews.parse_pageviews({}).empty


def test_polymarket_markets(fixture_text):
    event = json.loads(fixture_text("polymarket_event.json"))[0]
    markets = polymarket.parse_event_markets(event, min_volume=5_000_000)
    assert "Marine Le Pen" in markets["candidate"].tolist()
    assert "Jordan Bardella" not in markets["candidate"].tolist()  # below volume threshold
    le_pen = markets.set_index("candidate").loc["Marine Le Pen"]
    assert le_pen["yes_token"].startswith("5576421221")
    assert 0 <= le_pen["last_price"] <= 1


def test_polymarket_history(fixture_text):
    df = polymarket.parse_price_history(json.loads(fixture_text("polymarket_prices.json")))
    assert df["prob"].between(0, 1).all()
    assert df["date"].is_monotonic_increasing
    assert (df["date"] == df["date"].dt.normalize()).all()


def test_trends_rescaling():
    idx = pd.date_range("2026-11-01", periods=3)
    b1 = pd.DataFrame({"Marine Le Pen": [50.0, 60, 70], "A": [10.0, 20, 30]}, index=idx)
    b2 = pd.DataFrame({"Marine Le Pen": [100.0, 120, 140], "B": [40.0, 40, 40]}, index=idx)
    out = trends.rescale_batches([b1, b2])
    assert out["B"].tolist() == pytest.approx([20.0, 20.0, 20.0])  # anchor twice as high in b2


def test_upsert_is_idempotent(tmp_path):
    df = pd.DataFrame({"date": pd.to_datetime(["2026-11-24", "2026-11-25"]), "series": ["x", "x"],
                       "value": [1.0, None]})
    upsert_csv(df, "t", keys=["date", "series"], base=tmp_path)
    upsert_csv(df, "t", keys=["date", "series"], base=tmp_path)
    df2 = pd.DataFrame({"date": pd.to_datetime(["2026-11-25"]), "series": ["x"], "value": [2.0]})
    upsert_csv(df2, "t", keys=["date", "series"], base=tmp_path)
    out = pd.read_csv(tmp_path / "t.csv")
    assert len(out) == 2
    assert out["value"].tolist() == [1.0, 2.0]
