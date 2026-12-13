"""Test integrated five-star scoring and catalog behavior with offline fixtures."""

from dataclasses import replace
from datetime import date
import gzip
import json
from pathlib import Path
from zipfile import ZipFile

import pytest
from streamlit.testing.v1 import AppTest

from load_data import count_records
from recent_catalog import CatalogFilm, load_catalog
from recommend import Movie, load_movies
import unified_catalog
from unified_catalog import LANGUAGE_GROUP, build_unified_catalog, film_score, filter_unified_films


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
        Movie(2, "Duplicate MovieLens listing (1999)", ("Drama",), 5, 3.0, 4.8, release_year=1999),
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
    assert filter_unified_films(entries, query="\u0301") == []
    assert filter_unified_films(entries, query="  ") == list(entries)


def test_bundled_catalog_references_can_be_reproduced_offline():
    movies = load_movies()
    films = load_catalog()
    mappings = json.loads(unified_catalog.WIKIDATA_IMDB_PATH.read_text(encoding="utf-8"))
    with ZipFile(unified_catalog.DATA_ARCHIVE) as archive:
        assert len({movie.movie_id for movie in movies}) == count_records(archive, "movies.csv")
        assert sum(movie.rating_count for movie in movies) == count_records(archive, "ratings.csv")
    assert mappings.keys() <= {film.id for film in films}
    assert len(set(mappings.values())) == len(mappings)

    merged = build_unified_catalog(movies, films, ratings_path=None)
    assert len({entry.id for entry in merged}) == len(merged)
    assert {entry.film.id for entry in merged if entry.film} == {film.id for film in films}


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


def test_unified_score_averages_sources_on_the_same_scale(synthetic_catalog):
    movies, films, ratings_path = synthetic_catalog
    entries = {entry.id: entry for entry in build_unified_catalog(movies, films, ratings_path=ratings_path)}

    joined = entries["movielens:1"]
    assert film_score(joined) == pytest.approx((4.0 + 9.4 / 2) / 2)
    assert film_score(joined, weighted=True) == pytest.approx((4.3 + 9.4 / 2) / 2)
    imdb_only = entries["wikidata:Q2"]
    assert film_score(imdb_only) == film_score(imdb_only, weighted=True) == pytest.approx(3.6)
    movielens_only = entries["movielens:4"]
    assert film_score(movielens_only) == film_score(movielens_only, weighted=True) == 2.5
    assert film_score(entries["wikidata:Q3"]) is None


def test_streamlit_unified_ranking_comparison_and_title_search(synthetic_catalog, monkeypatch):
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

    assert not app.exception
    assert all(radio.key != "top_source" for radio in app.radio)
    rows = app.dataframe[0].value
    assert rows["Movie"].tolist() == [
        "Joined release", "Duplicate MovieLens listing (1999)", "Shared title (2026)",
    ]
    assert rows["Combined score"].tolist() == pytest.approx([4.350, 3.850, 3.600])
    assert rows["Ratings in one source"].tolist() == [100, 100, 500]
    assert rows["Score sources"].tolist() == ["MovieLens + IMDb", "MovieLens + IMDb", "IMDb"]
    app.selectbox(key="algorithm").set_value("Bounded min-heap").run()
    assert not app.exception
    assert app.dataframe[0].value.equals(rows)

    app.number_input(key="min_ratings").set_value(101).run()
    assert app.dataframe[0].value["Movie"].tolist() == ["Shared title (2026)"]
    app.number_input(key="min_ratings").set_value(25)
    app.selectbox(key="original_language").set_value(LANGUAGE_GROUP)
    app.checkbox(key="filter_release_year").check().run()
    app.slider(key="release_year_range").set_range(2026, 2026).run()
    assert not app.exception
    assert app.dataframe[0].value["Movie"].tolist() == ["Shared title (2026)"]

    app.sidebar.radio(key="view").set_value("Compare rankings").run()
    app.selectbox(key="original_language").set_value("All languages")
    app.checkbox(key="filter_release_year").uncheck()
    app.number_input(key="k").set_value(1).run()
    assert not app.exception
    ranks = app.dataframe[0].value.set_index("Movie")
    assert tuple(ranks.loc["Joined release", ["Ordinary rank", "Weighted rank"]]) == ("1", ">1")
    assert tuple(ranks.loc["Duplicate MovieLens listing (1999)", [
        "Ordinary rank", "Weighted rank",
    ]]) == (">1", "1")
    assert ranks.loc["Joined release", "Score change"] == pytest.approx(0.15)
    app.selectbox(key="comparison_title").set_value(1).run()
    assert not app.exception
    assert app.subheader[0].value == "Joined release"
    details = next(expander for expander in app.expander if expander.label == "Rating source details")
    assert "MovieLens with activity weighting · 4.300/5" in [element.value for element in details.markdown]

    app.sidebar.radio(key="view").set_value("Search titles").run()
    app.text_input(key="title_query").set_value("l'ete original").run()
    assert not app.exception
    assert app.subheader[0].value == "Joined release"
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Combined score"] == "4.350/5"
    assert metrics["Activity-weighted score"] == "4.500/5"
    assert "IMDb score" not in metrics
    details = next(expander for expander in app.expander if expander.label == "Rating source details")
    source_text = " ".join(element.value for element in details.markdown)
    assert "MovieLens · 4.000/5 from 54 rating records" in source_text
    assert "IMDb · 9.4/10 from 100 votes" in source_text


def test_most_liked_requires_movie_lens_rating_history(synthetic_catalog, monkeypatch):
    movies, films, ratings_path = synthetic_catalog
    unrated = replace(movies[0], rating_count=0, average_rating=None, weighted_average_rating=None)
    entries = build_unified_catalog((unrated, *movies[1:]), films, ratings_path=ratings_path)
    monkeypatch.setattr(unified_catalog, "build_unified_catalog", lambda *_args, **_kwargs: entries)
    monkeypatch.setattr(unified_catalog, "IMDB_RATINGS_PATH", ratings_path)
    app = AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()

    assert "Joined release" in app.dataframe[0].value["Movie"].tolist()
    app.selectbox(key="sort_by").set_value("Most liked (4+ stars)").run()
    assert not app.exception
    assert app.dataframe[0].value["Movie"].tolist() == ["Duplicate MovieLens listing (1999)"]
