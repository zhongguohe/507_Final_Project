"""Test the unified catalog and optional IMDb display with offline fixtures."""

from datetime import date
import gzip
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from recent_catalog import CatalogFilm
from recommend import Movie
import unified_catalog
from unified_catalog import LANGUAGE_GROUP, build_unified_catalog, filter_unified_films


@pytest.fixture
def synthetic_catalog(tmp_path: Path, monkeypatch):
    """Create two toy catalogs and a local ratings file with invented scores."""
    archive_path = tmp_path / "ml-latest-small.zip"
    with ZipFile(archive_path, "w") as archive:
        archive.writestr(
            "ml-latest-small/links.csv",
            "movieId,imdbId,tmdbId\n1,0000123,1\n2,123,2\n3,7654321,3\n4,unknown,4\n",
        )
    mapping_path = tmp_path / "wikidata_title_ids.json"
    mapping_path.write_text(
        json.dumps({"Q1": "tt0000123", "Q2": "tt0000456", "Q3": "tt9999999", "Q4": "tt0000000"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(unified_catalog, "DATA_ARCHIVE", archive_path)
    monkeypatch.setattr(unified_catalog, "WIKIDATA_IMDB_PATH", mapping_path)

    ratings_path = tmp_path / "title.ratings.tsv.gz"
    with gzip.open(ratings_path, "wt", encoding="utf-8") as ratings:
        ratings.write(
            "tconst\taverageRating\tnumVotes\n"
            "tt0000123\t9.4\t100\n"
            "tt0000456\t7.2\t500\n"
            "tt7654321\t11\t100\n"
            "tt7654321\tNaN\t100\n"
            "tt9999999\t8\t0\n"
            "tt9999999\tbad\t99\n"
        )
    movies = (
        Movie(1, "Alias, The (1999)", ("Drama",), 54, 4.0, 4.3, release_year=1999),
        Movie(2, "Duplicate MovieLens listing (1999)", ("Drama",), 5, 3.0, 3.0, release_year=1999),
        Movie(3, "Shared title (2026)", ("Drama",), 15, 4.0, 4.0, release_year=2026),
        Movie(4, "Local title (2010)", ("Drama",), 1, 2.5, 2.5, release_year=2010),
    )
    films = (
        CatalogFilm("Q1", "Joined release", "L'Été original", date(1999, 1, 1), ("Mandarin",)),
        CatalogFilm("Q2", "Shared title (2026)", None, date(2026, 6, 1), ("Cantonese",)),
        CatalogFilm("Q3", "Another release", None, date(2026, 12, 1), ("Hakka",)),
        CatalogFilm("Q4", "Japanese release", None, date(2026, 12, 1), ("Japanese",)),
    )
    return movies, films, ratings_path


def test_unified_catalog_joins_exact_ids_and_preserves_both_catalogs(synthetic_catalog):
    movies, films, ratings_path = synthetic_catalog
    entries = build_unified_catalog(movies, films, ratings_path=ratings_path)

    assert len(entries) == len(movies) + len(films) - 1
    assert len({entry.id for entry in entries}) == len(entries)
    joined, = (entry for entry in entries if entry.movie and entry.film)
    assert (joined.movie, joined.film, joined.imdb_id) == (movies[0], films[0], "tt0000123")
    assert (joined.imdb_rating, joined.imdb_votes) == (9.4, 100)
    assert [entry.movie for entry in entries if entry.imdb_id == "tt0000123"] == list(movies[:2])
    shared_title = filter_unified_films(entries, query="shared title")
    assert len(shared_title) == 2
    assert {entry.imdb_id for entry in shared_title} == {"tt7654321", "tt0000456"}
    assert {entry.imdb_rating for entry in shared_title} == {None, 7.2}
    assert {entry.imdb_votes for entry in shared_title} == {None, 500}
    assert next(entry for entry in entries if entry.film == films[2]).imdb_rating is None
    assert next(entry for entry in entries if entry.film == films[3]).imdb_id is None


def test_unified_filters_search_aliases_and_match_chinese_languages(synthetic_catalog):
    movies, films, _ = synthetic_catalog
    entries = build_unified_catalog(movies, films, ratings_path=None)

    assert [entry.title for entry in filter_unified_films(entries, query="The Alias (1999)")] == [
        "Joined release",
    ]
    assert [entry.title for entry in filter_unified_films(entries, query="L'ETE ORIGINAL")] == [
        "Joined release",
    ]
    selected = filter_unified_films(entries, language="  chinese LANGUAGES ", years=(2026, 2026))
    assert [entry.languages for entry in selected] == [("Cantonese",), ("Hakka",)]
    assert [entry.title for entry in filter_unified_films(entries, language="mAnDaRiN")] == [
        "Joined release",
    ]
    assert filter_unified_films(entries, language="Canto") == []


def test_optional_ratings_file_can_be_missing_but_has_a_validated_header(synthetic_catalog):
    movies, films, ratings_path = synthetic_catalog
    entries = build_unified_catalog(
        movies, films, ratings_path=ratings_path.with_name("missing.tsv.gz")
    )
    assert entries and all(entry.imdb_rating is None and entry.imdb_votes is None for entry in entries)
    with gzip.open(ratings_path, "wt", encoding="utf-8") as ratings:
        ratings.write("tconst\taverageRating\ntt0000123\t8.2\n")
    with pytest.raises(ValueError, match="numVotes"):
        build_unified_catalog(movies, films, ratings_path=ratings_path)


def test_streamlit_imdb_ranking_comparison_and_title_search(synthetic_catalog, monkeypatch):
    movies, films, ratings_path = synthetic_catalog
    entries = build_unified_catalog(movies, films, ratings_path=ratings_path)
    monkeypatch.setattr(
        unified_catalog, "build_unified_catalog", lambda *_args, **_kwargs: entries
    )
    monkeypatch.setattr(unified_catalog, "IMDB_RATINGS_PATH", ratings_path)
    app = AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()

    hero = next(
        element.proto.body for element in app.get("html")
        if 'class="movie-hero"' in element.proto.body
    )
    assert "<strong>7</strong> films in the combined catalog" in hero
    assert "<strong>2</strong> films with IMDb scores" in hero
    assert "<strong>100,836</strong> MovieLens rating records" in hero

    app.radio(key="top_source").set_value("IMDb ratings").run()
    app.selectbox(key="imdb_language").set_value(LANGUAGE_GROUP).run()
    assert not app.exception
    assert app.dataframe[0].value["Film"].tolist() == ["Joined release", "Shared title (2026)"]
    app.selectbox(key="imdb_order").set_value("Most IMDb votes").run()
    assert not app.exception
    assert app.dataframe[0].value["Film"].iloc[0] == "Shared title (2026)"

    app.sidebar.radio(key="view").set_value("Compare rankings").run()
    app.radio(key="compare_source").set_value("IMDb score vs votes").run()
    app.selectbox(key="imdb_language").set_value(LANGUAGE_GROUP)
    app.number_input(key="imdb_k").set_value(1).run()
    assert not app.exception
    ranks = app.dataframe[0].value.set_index("Film")
    assert tuple(ranks.loc["Joined release", ["Score rank", "Vote rank"]]) == ("1", ">1")
    assert tuple(ranks.loc["Shared title (2026)", ["Score rank", "Vote rank"]]) == (">1", "1")

    app.sidebar.radio(key="view").set_value("Search titles").run()
    app.text_input(key="title_query").set_value("l'ete original").run()
    assert not app.exception
    assert app.subheader[0].value == "Joined release"
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Ratings"] == "54"
    assert metrics["IMDb score"] == "9.4/10"
    assert metrics["IMDb votes"] == "100"
