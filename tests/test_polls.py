from datetime import date

import pytest

from fpr.collect import polls


@pytest.mark.parametrize(
    "text, expected",
    [
        ("27–29 Oct 2026", (date(2026, 10, 27), date(2026, 10, 29))),
        ("30 Sep – 1 Oct 2025", (date(2025, 9, 30), date(2025, 10, 1))),
        ("28 Dec 2026 – 3 Jan 2027", (date(2026, 12, 28), date(2027, 1, 3))),
        ("10 Apr 2022", (date(2022, 4, 10), date(2022, 4, 10))),
        ("18–19 Nov 2026[a]", (date(2026, 11, 18), date(2026, 11, 19))),
        ("not a date", None),
    ],
)
def test_parse_fieldwork(text, expected):
    assert polls.parse_fieldwork(text) == expected


@pytest.mark.parametrize(
    "text, expected",
    [("18%", 18.0), ("0.5%", 0.5), ("<1%", 0.5), ("<0.5%", 0.25), ("–", None), ("", None), (float("nan"), None)],
)
def test_parse_share(text, expected):
    assert polls.parse_share(text) == expected


@pytest.mark.parametrize("text, expected", [("2088", 2088), ("1.393", 1393), ("2101.0", 2101), ("–", None)])
def test_parse_sample_size(text, expected):
    assert polls.parse_sample_size(text) == expected


@pytest.mark.parametrize(
    "label, expected",
    [("Le Pen RN", "Marine Le Pen"), ("Mélenchon LFI", "Jean-Luc Mélenchon"),
     ("Jean-Luc Mélenchon (LFI)", "Jean-Luc Mélenchon"), ("Éric Zemmour (R!)", "Éric Zemmour"),
     ("Philippe HOR", "Édouard Philippe"), ("Olivier Faure", "Olivier Faure")],
)
def test_normalize_candidate(label, expected):
    assert polls.normalize_candidate(label) == expected


@pytest.fixture
def parsed(fixture_text):
    return polls.parse_poll_page(fixture_text("wikipedia_polls_2027.html"))


def test_page_rounds_and_sections(parsed):
    df, _ = parsed
    assert set(df["round"]) == {1, 2}  # 'Scenario polling' tables are ignored
    assert df.loc[df["round"] == 2, "matchup"].unique().tolist() == ["Jean-Luc Mélenchon vs. Marine Le Pen"]


def test_page_known_values(parsed):
    df, _ = parsed
    # Harris Interactive, 18-19 Nov 2026, second round: Mélenchon 35% vs Le Pen 65%
    r2 = df[(df["round"] == 2) & (df["firm"] == "Harris Interactive")
            & (df["fieldwork_end"] == date(2026, 11, 19))].set_index("candidate")["share"]
    assert r2["Jean-Luc Mélenchon"] == 35.0
    assert r2["Marine Le Pen"] == 65.0
    # Shares of a first-round scenario add up to ~100%
    first = df[df["round"] == 1].groupby(["firm", "fieldwork_end", "scenario"])["share"].sum()
    assert first.between(95, 105).all()


def test_page_scenarios_are_numbered(parsed):
    df, _ = parsed
    harris = df[(df["round"] == 1) & (df["firm"] == "Harris Interactive")
                & (df["fieldwork_end"] == date(2026, 11, 19))]
    assert harris["scenario"].nunique() > 1
    assert harris.groupby(["scenario", "candidate"]).size().max() == 1


def test_page_events(parsed):
    _, events = parsed
    assert "François Ruffin withdraws from the race." in events["event"].tolist()


def test_bloc_shares(parsed):
    df, _ = parsed
    blocs = polls.bloc_shares(df)
    assert (blocs["anti_system"] == blocs["far_right"] + blocs["radical_left"]).all()
    assert blocs["anti_system"].between(30, 80).all()


@pytest.mark.parametrize(
    "label, expected",
    [("Bayrou MoDem", "François Bayrou"), ("Lassalle Résistons!", "Jean Lassalle"),
     ("Cheminade S&P", "Jacques Cheminade"), ("NKM", "Nathalie Kosciusko-Morizet"),
     ("Dupont- Aignan", "Nicolas Dupont-Aignan")],
)
def test_normalize_2017_style_labels(label, expected):
    assert polls.normalize_candidate(label) == expected


def test_scenarios_are_unique_across_tables():
    table = (
        '<table class="wikitable"><tr><th>Polling firm</th><th>Fieldwork date</th>'
        '<th>Sample size</th><th>{a}</th><th>{b}</th></tr>'
        '<tr><td>Ifop</td><td>14–17 Jun 2016</td><td>1858</td><td>60%</td><td>40%</td></tr></table>'
    )
    html = "<h2>First round</h2>" + table.format(a="Juppé", b="Marine Le Pen") \
        + table.format(a="Sarkozy", b="Marine Le Pen")
    df, _ = polls.parse_poll_page(html)
    assert sorted(df["scenario"].unique()) == [1, 2]
    assert df.groupby("scenario")["share"].sum().tolist() == [100.0, 100.0]


@pytest.mark.parametrize(
    "raw, expected",
    [("BVA Archived 12 April 2017 at the Wayback Machine", "BVA"), ("Odoxa*", "Odoxa"),
     ("Ifop-Fiducial Archived 5 May 2017 at the Wayback Machine", "Ifop"), ("Le Terrain***", "Le Terrain"),
     ("Harris-Interactive", "Harris Interactive"), ("Ipsos-Sopra Steria", "Ipsos"), ("Cluster17", "Cluster17")],
)
def test_normalize_firm(raw, expected):
    assert polls.normalize_firm(raw) == expected
