"""Tests for recommendation filters and rank order."""

import pytest

from recommend import Movie, eligible_movies, load_rated_movies, rank_top_movies, top_movies


@pytest.mark.parametrize("algorithm", ["sort", "heap"])
def test_top_k_applies_tie_breakers_at_cutoff(algorithm):
    movies = [
        Movie(1, "Higher average", ("Sci-Fi",), 100, 4.5),
        Movie(2, "Fewer ratings", ("Sci-Fi",), 120, 4.0),
        Movie(20, "Higher ID", ("Sci-Fi",), 150, 4.0),
        Movie(10, "Cutoff winner", ("Action", "Sci-Fi"), 150, 4.0),
        Movie(3, "Below threshold", ("Sci-Fi",), 99, 5.0),
        Movie(4, "Different genre", ("Drama",), 200, 5.0),
    ]

    ranked = top_movies(movies, genre="Sci-Fi", min_ratings=100, k=2, algorithm=algorithm)

    assert [movie.movie_id for movie in ranked] == [1, 10]


@pytest.mark.parametrize("algorithm", ["sort", "heap"])
def test_top_k_preserves_score_precision_at_cutoff(algorithm):
    movies = [
        Movie(1, "More ratings", ("Sci-Fi",), 300, 4.3211),
        Movie(2, "Slightly higher score", ("Sci-Fi",), 100, 4.3214),
        Movie(3, "Highest score", ("Sci-Fi",), 100, 4.5),
    ]

    for candidates in (movies, list(reversed(movies))):
        ranked = top_movies(candidates, "Sci-Fi", min_ratings=100, k=2, algorithm=algorithm)
        assert [movie.movie_id for movie in ranked] == [3, 2]


def test_heap_matches_sort_on_movielens_candidates():
    movies = load_rated_movies()
    sci_fi = list(eligible_movies(movies, "sci-fi", 100))
    assert len(sci_fi) == 33
    expected = rank_top_movies(sci_fi, 5)
    assert [(movie.movie_id, movie.rating_count) for movie in expected] == [
        (260, 251), (1196, 211), (2571, 278), (7361, 131), (1210, 196)
    ]

    for candidates in (movies, sci_fi, []):
        for k in (0, 1, 5, len(candidates) // 2, len(candidates) + 1):
            assert rank_top_movies(iter(candidates), k, "heap") == rank_top_movies(
                candidates, k, "sort"
            )
