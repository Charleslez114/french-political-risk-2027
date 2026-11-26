import json
from datetime import date

import pandas as pd
import pytest

from fpr.collect import manifold, news, pageviews, rates, youtube


def test_eurchf(fixture_text):
    df = rates.parse_bundesbank_csv(fixture_text("bundesbank_eurchf.csv"), series="eurchf")
    assert len(df) == 3
    assert df["value"].iloc[-1] == pytest.approx(0.9085)


def test_wikipedia_edit_activity(fixture_text):
    revs = pageviews.parse_revisions(json.loads(fixture_text("wikipedia_revisions.json")))
    daily = pageviews.daily_edit_activity(revs).set_index("date")
    nov15 = daily.loc[pd.Timestamp("2026-11-15")]
    assert nov15["edits"] == 2
    assert nov15["editors"] == 2
    assert nov15["reverts"] == 1  # 'Annulation des modifications...'
    assert daily["edits"].sum() == 5


def test_manifold_ignores_cancelled_orders(fixture_text):
    bets = manifold.parse_bets(json.loads(fixture_text("manifold_bets.json")))
    assert len(bets) == 3
    daily = manifold.daily_probability(bets)
    assert daily["date"].is_monotonic_increasing
    assert daily["prob"].notna().all()  # forward-filled between trades
    assert daily["prob"].iloc[-1] == pytest.approx(0.50)


def test_gdelt_volume_and_tone(fixture_text):
    vol = news.parse_timeline(json.loads(fixture_text("gdelt_volraw.json")), "articles")
    tone = news.parse_timeline(json.loads(fixture_text("gdelt_tone.json")), "tone")
    assert vol["articles"].tolist() == [412, 538, 475]
    assert "norm" in vol
    assert tone["tone"].lt(0).all()


def test_gdelt_subdaily_steps_are_aggregated():
    payload = {"timeline": [{"data": [
        {"date": "20261125T000000Z", "value": 10, "norm": 100},
        {"date": "20261125T010000Z", "value": 5, "norm": 90},
    ]}]}
    out = news.parse_timeline(payload, "articles")
    assert out["articles"].tolist() == [15]
    assert out["norm"].tolist() == [190]


def test_gdelt_empty():
    assert news.parse_timeline({}, "articles").empty


def test_youtube_coverage(fixture_text):
    ids = youtube.parse_search_ids(json.loads(fixture_text("youtube_search.json")))
    assert ids == ["vid1", "vid2", "vid3"]
    videos = youtube.parse_video_stats(json.loads(fixture_text("youtube_videos.json")))
    row = youtube.summarize_coverage(videos, date(2026, 11, 25), "Marine Le Pen")
    assert row["videos"] == 3
    assert row["views"] == 173_000
    assert row["comments"] == 940  # missing commentCount counts as 0
    assert row["top_channel"] == "Média A"


def test_youtube_no_video():
    row = youtube.summarize_coverage(youtube.parse_video_stats({}), date(2026, 11, 25), "X")
    assert row["videos"] == 0 and row["views"] == 0


def test_youtube_channels(fixture_text):
    df = youtube.parse_channel_stats(json.loads(fixture_text("youtube_channels.json")))
    assert df.set_index("channel_id").loc["UCk-_PEY3iC6DIGJKuoEe9bw", "subscribers"] == 1_100_000


def test_youtube_requires_key(monkeypatch):
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    with pytest.raises(RuntimeError):
        youtube.fetch_channels()
