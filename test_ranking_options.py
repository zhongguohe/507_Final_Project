"""Test MovieLens year and rating-activity filters and alternate rank orders."""

from datetime import date, datetime, timezone
from pathlib import Path
from zipfile import ZipFile

import pytest

from recommend import RANKING_KEYS, Movie, eligible_movies, load_movies, rank_top_movies


@pytest.fixture
def dated_archive(tmp_path: Path) -> Path:
    """Create rated catalog entries at the date bounds and one day beyond."""
    archive_path = tmp_path / "ml-latest-small.zip"
    first_day = int(datetime(2017, 1, 2, tzinfo=timezone.utc).timestamp())
    last_second = int(datetime(2018, 12, 31, 23, 59, 59, tzinfo=timezone.utc).timestamp())
    with ZipFile(archive_path, "w") as archive:
        archive.writestr(
            "ml-latest-small/movies.csv",
            "movieId,title,genres\n"
            "1,Oldest (1990),Sci-Fi\n"
            "2,Newest (2020),Drama\n"
            "3,Unknown release year,Sci-Fi\n"
            "4,Unrated (2010),Drama\n"
            "5,More recent activity (2020),Sci-Fi\n",
        )
        archive.writestr(
            "ml-latest-small/ratings.csv",
            "userId,movieId,rating,timestamp\n"
            f"1,1,5.0,{first_day}\n"
            f"1,2,4.0,{last_second}\n"
            f"1,3,5.0,{first_day}\n"
            f"1,5,4.5,{last_second + 1}\n"
            f"2,1,3.5,{first_day - 1}\n"
            f"2,2,4.5,{first_day}\n"
            f"2,3,2.0,{first_day}\n",
        )
    return archive_path


def test_loads_release_year_likes_and_latest_utc_rating_date(dated_archive: Path):
    movies = {movie.movie_id: movie for movie in load_movies(dated_archive)}

    assert movies[1].release_year == 1990
    assert movies[1].liked_count == 1
    assert movies[1].last_rating_date == date(2017, 1, 2)
    assert movies[2].release_year == 2020
    assert movies[2].liked_count == 2
    assert movies[2].last_rating_date == date(2018, 12, 31)
    assert movies[3].release_year is None
    assert movies[4].liked_count == 0
    assert movies[4].last_rating_date is None


def test_date_filters_keep_inclusive_endpoints_and_allow_all_genres(dated_archive: Path):
    movies = load_movies(dated_archive)
    movies.append(
        Movie(6, "Unknown activity date", ("Sci-Fi",), 1, 5.0, 5.0,
              release_year=2010, liked_count=1)
    )
    release_years = (1990, 2020)
    rating_dates = (date(2017, 1, 2), date(2018, 12, 31))

    def result_ids(**filters):
        return [m.movie_id for m in eligible_movies(movies, None, 1, **filters)]

    assert result_ids() == [1, 2, 3, 5, 6]
    assert result_ids(release_years=release_years) == [1, 2, 5, 6]
    assert result_ids(rating_dates=rating_dates) == [1, 2, 3]
    assert result_ids(release_years=release_years, rating_dates=rating_dates) == [1, 2]


@pytest.mark.parametrize(
    ("method", "expected"),
    [
        ("highest_average", [1, 4, 2, 5, 3]),
        ("most_liked", [4, 2, 5, 1, 3]),
        ("most_rated", [3, 2, 5, 4, 1]),
        ("weighted", [2, 3, 5, 4, 1]),
        ("oldest_release", [3, 2, 5, 1, 4]),
        ("newest_release", [1, 3, 2, 5, 4]),
        ("oldest_activity", [1, 3, 2, 5, 4]),
        ("newest_activity", [3, 2, 5, 1, 4]),
    ],
)
def test_alternate_sort_methods_share_tie_rules_and_match_heap(method, expected):
    earlier_activity = date(2020, 1, 1)
    later_activity = date(2022, 1, 1)
    movies = [
        Movie(5, "Later ID", ("Drama",), 10, 3.75, 4.2, release_year=2000,
              liked_count=3, last_rating_date=later_activity),
        Movie(4, "Most likes", ("Drama",), 7, 4.0, 4.0, liked_count=6),
        Movie(1, "Highest average", ("Drama",), 6, 25 / 6, 3.8, release_year=2010,
              liked_count=3, last_rating_date=earlier_activity),
        Movie(2, "Highest weighted score", ("Drama",), 10, 3.85, 4.9, release_year=2000,
              liked_count=3, last_rating_date=later_activity),
        Movie(3, "Most ratings", ("Drama",), 12, 3.5, 4.5, release_year=2000,
              liked_count=2, last_rating_date=later_activity),
    ]

    for algorithm in ("sort", "heap"):
        for k in (3, len(movies)):
            ranked = rank_top_movies(movies, k, algorithm, key=RANKING_KEYS[method])
            assert [movie.movie_id for movie in ranked] == expected[:k]
