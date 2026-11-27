import json

import pandas as pd
import pytest

from fpr.collect import rates


def test_bundesbank_skips_missing_days(fixture_text):
    df = rates.parse_bundesbank_csv(fixture_text("bundesbank_bund10y.csv"))
    assert list(df.columns) == ["date", "series", "value"]
    assert len(df) == 4  # the two weekend rows coded '.' are dropped
    assert df.iloc[-1]["date"] == pd.Timestamp("2026-11-25")
    assert df.iloc[-1]["value"] == pytest.approx(3.22)


def test_dbnomics_skips_na(fixture_text):
    df = rates.parse_dbnomics_json(json.loads(fixture_text("dbnomics_tec10.json")))
    assert len(df) == 6
    assert df["series"].unique().tolist() == ["oat_10y"]
    assert df.iloc[-1]["value"] == pytest.approx(3.65)


def test_webstat(fixture_text):
    df = rates.parse_webstat_json(json.loads(fixture_text("webstat_sample.json")))
    assert len(df) == 2
    assert df["date"].max() == pd.Timestamp("2026-11-25")


def test_ecb_monthly(fixture_text):
    df = rates.parse_ecb_csv(fixture_text("ecb_irs_sample.csv"))
    assert set(df["series"]) == {"fr_10y_monthly", "de_10y_monthly"}  # IT value missing
    assert df["date"].iloc[0] == pd.Timestamp("2026-09-01")


def test_spread_in_basis_points():
    yields = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-11-24", "2026-11-24", "2026-11-25"]),
            "series": ["oat_10y", "bund_10y", "bund_10y"],
            "value": [3.98, 3.27, 3.22],
        }
    )
    spread = rates.build_spread(yields)
    assert len(spread) == 1  # only days with both yields
    assert spread.loc[0, "spread_bp"] == pytest.approx(71.0)


def test_dbnomics_curve(fixture_text):
    df = rates.parse_dbnomics_curve(json.loads(fixture_text("dbnomics_tec_curve.json")))
    assert sorted(df["maturity"].unique()) == [1, 2, 3, 5, 7, 10, 15, 20, 30]
    assert df["value"].notna().all()  # 'NA' strings are dropped
