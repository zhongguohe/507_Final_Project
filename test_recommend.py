"""Tests for recommendation filters and rank order."""

from recommend import Movie, top_movies


def test_top_k_applies_tie_breakers_at_cutoff():
    movies = [
        Movie(1, "Higher average", ("Sci-Fi",), 100, 4.5),
        Movie(2, "Fewer ratings", ("Sci-Fi",), 120, 4.0),
        Movie(20, "Higher ID", ("Sci-Fi",), 150, 4.0),
        Movie(10, "Cutoff winner", ("Action", "Sci-Fi"), 150, 4.0),
        Movie(3, "Below threshold", ("Sci-Fi",), 99, 5.0),
        Movie(4, "Different genre", ("Drama",), 200, 5.0),
    ]

    ranked = top_movies(movies, genre="Sci-Fi", min_ratings=100, k=2)

    assert [movie.movie_id for movie in ranked] == [1, 10]
