"""Verify the three MovieLens exploration views through Streamlit widgets."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


@pytest.fixture
def app() -> AppTest:
    """Start a fresh session on the default recommendations view."""
    return AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()


def test_recommendation_view_returns_same_movies_when_algorithm_switches(app: AppTest):
    assert not app.exception
    assert app.sidebar.radio(key="view").value == "Top K recommendations"
    full_sort = app.dataframe[0].value
    assert list(full_sort.columns) == ["Rank", "Movie", "Average rating", "Ratings"]
    assert full_sort["Rank"].tolist() == [1, 2, 3, 4, 5]
    assert full_sort["Ratings"].tolist() == [251, 211, 278, 131, 196]
    assert "A New Hope" in full_sort.iloc[0]["Movie"]

    app.selectbox(key="algorithm").set_value("Bounded min-heap").run()

    assert not app.exception
    assert app.dataframe[0].value.equals(full_sort)


def test_comparison_view_shows_movies_entering_and_leaving_top_five(app: AppTest):
    app.sidebar.radio(key="view").set_value("Compare rankings").run()

    assert not app.exception
    comparison = app.dataframe[0].value.set_index("Movie")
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
    assert metrics["Ratings"] == "278"
    assert "4.192" in metrics["Ordinary average"]
    assert "4.179" in metrics["Weighted average"]

    app.text_input(key="title_query").set_value("no movie should match this phrase").run()

    assert not app.exception
    assert not app.metric
