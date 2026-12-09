"""Check the activity-weighted averages and their effect on movie rankings."""

from pathlib import Path
from zipfile import ZipFile

import pytest

from recommend import (
    eligible_movies,
    load_rated_movies,
    rank_top_movies,
    weighted_ranking_key,
)


@pytest.fixture
def activity_archive(tmp_path: Path) -> Path:
    """Create two Sci-Fi movies rated by one frequent and two occasional users."""
    path = tmp_path / "ml-latest-small.zip"
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "ml-latest-small/movies.csv",
            "movieId,title,genres\n"
            "1,First Sci-Fi (2001),Sci-Fi\n"
            "2,Second Sci-Fi (2002),Sci-Fi\n"
            "3,Comedy One (2003),Comedy\n"
            "4,Comedy Two (2004),Comedy\n"
            "5,Drama One (2005),Drama\n",
        )
        archive.writestr(
            "ml-latest-small/ratings.csv",
            "userId,movieId,rating,timestamp\n"
            "1,1,4.0,1700000000\n"
            "1,2,3.0,1700000000\n"
            "1,3,3.5,1700000000\n"
            "1,4,4.0,1700000000\n"
            "1,5,4.5,1700000000\n"
            "2,1,1.0,1700000000\n"
            "3,2,5.0,1700000000\n",
        )
    return path


def test_weighted_average_counts_all_user_ratings(activity_archive: Path):
    movies = {movie.movie_id: movie for movie in load_rated_movies(activity_archive)}
    first, second = movies[1], movies[2]

    # User 1 rated five movies, including three outside Sci-Fi.
    assert first.weighted_average_rating == pytest.approx((4.0 * 5 + 1.0) / 6)
    assert second.weighted_average_rating == pytest.approx((3.0 * 5 + 5.0) / 6)
    assert (first.average_rating, second.average_rating) == (2.5, 4.0)
    assert (first.rating_count, second.rating_count) == (2, 2)


@pytest.mark.parametrize("algorithm", ["sort", "heap"])
def test_weighted_average_can_change_the_top_movie(activity_archive: Path, algorithm: str):
    movies = load_rated_movies(activity_archive)
    candidates = list(eligible_movies(movies, "Sci-Fi", min_ratings=2))

    ordinary = rank_top_movies(candidates, 1, algorithm=algorithm)
    weighted = rank_top_movies(
        candidates, 1, algorithm=algorithm, key=weighted_ranking_key
    )

    assert [movie.movie_id for movie in ordinary] == [2]
    assert [movie.movie_id for movie in weighted] == [1]
