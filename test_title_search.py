"""Check title search against MovieLens names and missing ratings."""

import os
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile

import pytest

from recommend import load_movies, load_rated_movies, search_movies


@pytest.fixture
def title_archive(tmp_path: Path) -> Path:
    """Create a MovieLens archive with rated and unrated search matches."""
    path = tmp_path / "ml-latest-small.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "ml-latest-small/movies.csv",
            'movieId,title,genres\n'
            '2,"Matrix, The (1999)",Action|Sci-Fi\n'
            '1,Matrix Reloaded (2003),Action|Sci-Fi\n'
            '3,Other Movie (2000),Drama\n',
        )
        archive.writestr(
            "ml-latest-small/ratings.csv",
            "userId,movieId,rating,timestamp\n"
            "1,2,4.0,1700000000\n",
        )
    return path


def test_title_search_matches_alias_and_preserves_source_order(title_archive: Path):
    movies = load_movies(title_archive)

    assert [movie.movie_id for movie in search_movies(movies, "  mAtRiX  ")] == [2, 1]
    assert [movie.movie_id for movie in search_movies(movies, "The Matrix (1999)")] == [2]
    assert [movie.movie_id for movie in search_movies(movies, "Matrix, The")] == [2]
    assert search_movies(movies, "No matching title") == []
    with pytest.raises(ValueError):
        search_movies(movies, " \t ")


def test_title_search_includes_movies_without_ratings(title_archive: Path):
    movies = load_movies(title_archive)
    unrated, = search_movies(movies, "Matrix Reloaded")

    assert unrated.rating_count == 0
    assert unrated.average_rating is None
    assert unrated.weighted_average_rating is None
    assert [movie.movie_id for movie in load_rated_movies(title_archive)] == [2]


def test_title_search_accepts_unaccented_queries_and_articles_before_alternate_titles():
    movies = load_movies()

    assert [movie.movie_id for movie in search_movies(movies, "Leon: The Professional")] == [293]
    assert [movie.movie_id for movie in search_movies(movies, "The City of Lost Children")] == [29]


def test_title_search_cli_displays_matrix_details():
    command = [
        sys.executable, "-B", str(Path(__file__).with_name("recommend.py")),
        "--title", "The Matrix (1999)",
    ]
    result = subprocess.run(command, check=True, capture_output=True, text=True)

    assert {
        "Title: Matrix, The (1999)",
        "MovieLens ID: 2571",
        "Genres: Action, Sci-Fi, Thriller",
        "Ratings: 278",
        "Average rating: 4.192/5",
        "Activity-weighted average: 4.179/5",
    }.issubset(result.stdout.splitlines())


def test_title_search_keeps_legacy_encoded_output_readable():
    command = [
        sys.executable, "-B", str(Path(__file__).with_name("recommend.py")),
        "--title", "Ghost in the Shell",
    ]
    result = subprocess.run(
        command,
        check=True,
        capture_output=True,
        encoding="gbk",
        env={**os.environ, "PYTHONIOENCODING": "gbk"},
    )

    assert r"Title: Ghost in the Shell (K\xf4kaku kid\xf4tai) (1995)" in result.stdout
    assert "MovieLens ID: 741" in result.stdout
