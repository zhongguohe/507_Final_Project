"""Verify the three MovieLens exploration views through Streamlit widgets."""

from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import unified_catalog


@pytest.fixture
def app(tmp_path: Path, monkeypatch) -> AppTest:
    """Start the recommendations view without an optional IMDb ratings file."""
    monkeypatch.setattr(unified_catalog, "IMDB_RATINGS_PATH", tmp_path / "missing.tsv.gz")
    return AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()


def set_scifi_query(app: AppTest):
    """Select the established MovieLens-only regression example."""
    app.selectbox(key="genre").set_value("Sci-Fi")
    app.number_input(key="min_ratings").set_value(100).run()


def test_recommendation_view_returns_same_movies_when_algorithm_switches(app: AppTest):
    assert not app.exception
    assert app.sidebar.radio(key="view").value == "Top K recommendations"
    assert app.selectbox(key="genre").value == "All genres"
    assert app.number_input(key="min_ratings").value == 25
    assert app.number_input(key="k").value == 5
    set_scifi_query(app)
    full_sort = app.dataframe[0].value
    assert list(full_sort.columns)[:5] == [
        "Rank", "Movie", "Combined score", "Ratings in one source", "Score sources",
    ]
    assert full_sort["Rank"].tolist() == [1, 2, 3, 4, 5]
    assert full_sort["Ratings in one source"].tolist() == [251, 211, 278, 131, 196]
    assert full_sort["Score sources"].tolist() == ["MovieLens"] * 5
    assert "A New Hope" in full_sort.iloc[0]["Movie"]

    app.selectbox(key="algorithm").set_value("Bounded min-heap").run()

    assert not app.exception
    assert app.dataframe[0].value.equals(full_sort)


@pytest.mark.parametrize("view", ["Top K recommendations", "Compare rankings"])
def test_ranking_explains_unscored_titles_separately_from_high_minimum(app: AppTest, view):
    app.sidebar.radio(key="view").set_value(view).run()
    assert app.selectbox(key="genre").value == "All genres"
    app.selectbox(key="original_language").set_value("Chinese languages")
    app.checkbox(key="filter_release_year").check().run()
    app.slider(key="release_year_range").set_range(2026, 2026).run()

    assert not app.exception
    assert not app.dataframe
    info = " ".join(message.value for message in app.info).casefold()
    assert "matching films have no bundled scores" in info
    assert "international & recent films" in info
    assert "local imdb ratings file" in info

    app.selectbox(key="genre").set_value("Sci-Fi")
    app.selectbox(key="original_language").set_value("All languages")
    app.checkbox(key="filter_release_year").uncheck().run()
    assert not app.exception
    assert app.dataframe

    app.number_input(key="min_ratings").set_value(1_000_000).run()

    assert not app.exception
    assert not app.dataframe
    info = " ".join(message.value for message in app.info).casefold()
    assert "no rated movies match these filters" in info
    assert "matching films have no bundled scores" not in info


@pytest.mark.parametrize(
    ("sort_by", "column", "expected_first_three"),
    [
        ("Most rated", "Ratings in one source", [278, 251, 238]),
        ("Highest weighted rating", "Movie", [
            "Star Wars: Episode V - The Empire Strikes Back (1980)",
            "Star Wars: Episode IV - A New Hope (1977)",
            "Inception (2010)",
        ]),
        ("Earliest release", "Release year", [1968, 1971, 1977]),
        ("Latest release", "Release year", [2010, 2008, 2006]),
        ("Least recently rated", "Last rating date (UTC)", [
            "2018-01-05", "2018-02-21", "2018-05-05",
        ]),
        ("Most recently rated", "Last rating date (UTC)", [
            "2018-09-17", "2018-09-17", "2018-09-17",
        ]),
    ],
)
def test_sort_control_ranks_the_default_scifi_selection(
    app: AppTest, sort_by, column, expected_first_three
):
    set_scifi_query(app)
    app.selectbox(key="sort_by").set_value(sort_by).run()
    assert not app.exception
    results = app.dataframe[0].value
    assert results[column].head(3).tolist() == expected_first_three


def test_most_liked_with_inclusive_release_and_rating_date_filters(app: AppTest):
    set_scifi_query(app)
    app.selectbox(key="sort_by").set_value("Most liked (4+ stars)")
    app.checkbox(key="filter_release_year").check()
    app.checkbox(key="filter_rating_date").check().run()

    app.slider(key="release_year_range").set_range(1993, 1998)
    app.date_input(key="last_rating_range").set_value(
        (date(2018, 8, 10), date(2018, 8, 18))
    ).run()

    assert not app.exception
    results = app.dataframe[0].value
    assert results["Movie"].tolist() == [
        "Jurassic Park (1993)", "Truman Show, The (1998)", "Stargate (1994)",
    ]
    assert results["4+ star ratings"].tolist() == [145, 78, 53]
    assert results["Release year"].tolist() == [1993, 1998, 1994]
    assert results["Last rating date (UTC)"].tolist() == [
        "2018-08-11", "2018-08-10", "2018-08-18",
    ]

    app.selectbox(key="algorithm").set_value("Bounded min-heap").run()
    assert not app.exception
    assert app.dataframe[0].value.equals(results)


def test_comparison_view_shows_movies_entering_and_leaving_top_five(app: AppTest):
    app.sidebar.radio(key="view").set_value("Compare rankings").run()
    set_scifi_query(app)

    assert not app.exception
    comparison = app.dataframe[0].value.set_index("Movie")
    assert {"Combined score", "Activity-weighted score"} <= set(comparison.columns)
    inception = comparison.loc["Inception (2010)"]
    assert (inception["Ordinary rank"], inception["Weighted rank"], inception["Change"]) == (
        ">5", "3", "Entered",
    )
    eternal_sunshine = comparison.loc["Eternal Sunshine of the Spotless Mind (2004)"]
    assert (
        eternal_sunshine["Ordinary rank"],
        eternal_sunshine["Weighted rank"],
        eternal_sunshine["Change"],
    ) == ("4", ">5", "Left")


def test_search_view_shows_matrix_details_and_handles_missing_title(app: AppTest):
    app.sidebar.radio(key="view").set_value("Search titles").run()

    assert not app.exception
    assert app.text_input(key="title_query").value == "The Matrix (1999)"
    assert any("Matrix" in heading.value for heading in app.subheader)
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Combined score"] == "4.192/5"
    assert metrics["Activity-weighted score"] == "4.179/5"

    app.text_input(key="title_query").set_value("no movie should match this phrase").run()

    assert not app.exception
    assert not app.metric
