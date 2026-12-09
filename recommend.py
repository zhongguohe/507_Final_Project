"""Rank MovieLens movies by average rating after applying user filters."""

import argparse
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from heapq import heappush, heapreplace
from zipfile import ZipFile

from load_data import DATA_ARCHIVE, read_records


@dataclass(frozen=True)
class Movie:
    """A rated MovieLens movie with a unique ID, at least one rating,
    and an average between 0.5 and 5.0.
    """

    movie_id: int
    title: str
    genres: tuple[str, ...]
    rating_count: int
    average_rating: float


def load_rated_movies() -> list[Movie]:
    """Join movie details to rating totals and counts by MovieLens movie ID."""
    rating_counts = Counter()
    rating_totals = Counter()
    movies = []

    with ZipFile(DATA_ARCHIVE) as archive:
        for row in read_records(archive, "ratings.csv"):
            movie_id = int(row["movieId"])
            rating_counts[movie_id] += 1
            rating_totals[movie_id] += float(row["rating"])

        for row in read_records(archive, "movies.csv"):
            movie_id = int(row["movieId"])
            rating_count = rating_counts[movie_id]
            if rating_count == 0:
                continue

            movies.append(
                Movie(
                    movie_id=movie_id,
                    title=row["title"],
                    genres=tuple(row["genres"].split("|")),
                    rating_count=rating_count,
                    average_rating=rating_totals[movie_id] / rating_count,
                )
            )

    return movies


def eligible_movies(
    movies: Iterable[Movie], genre: str, min_ratings: int
) -> Iterable[Movie]:
    """Yield movies in the requested genre that meet the rating threshold."""
    normalized_genre = genre.strip().casefold()
    return (
        movie
        for movie in movies
        if movie.rating_count >= min_ratings
        and any(name.casefold() == normalized_genre for name in movie.genres)
    )


def ranking_key(movie: Movie) -> tuple[float, int, int]:
    """Give higher priority to higher averages, higher counts, and smaller IDs."""
    return movie.average_rating, movie.rating_count, -movie.movie_id


def rank_top_movies(
    movies: Iterable[Movie], k: int, algorithm: str = "sort"
) -> list[Movie]:
    """Rank qualifying movies using a full sort or a heap of up to k entries."""
    if k < 0:
        raise ValueError("k must be zero or greater")
    if algorithm not in ("sort", "heap"):
        raise ValueError("algorithm must be 'sort' or 'heap'")
    if k == 0:
        return []
    if algorithm == "sort":
        return sorted(movies, key=ranking_key, reverse=True)[:k]

    heap = []
    for position, movie in enumerate(movies):
        # Prefer the earlier input on an identical key and keep Movie out of comparisons.
        entry = (ranking_key(movie), -position, movie)
        if len(heap) < k:
            heappush(heap, entry)
        elif entry[0] > heap[0][0]:
            heapreplace(heap, entry)

    return [movie for _, _, movie in sorted(heap, reverse=True)]


def top_movies(
    movies: Iterable[Movie], genre: str, min_ratings: int, k: int, algorithm: str = "sort"
) -> list[Movie]:
    """Filter by genre and minimum rating count, then return up to k movies."""
    return rank_top_movies(eligible_movies(movies, genre, min_ratings), k, algorithm)


def main():
    """Parse a recommendation query and print its ranked results."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--genre", required=True, help="MovieLens genre, such as Sci-Fi")
    parser.add_argument(
        "--min-ratings", type=int, required=True, help="Minimum number of ratings"
    )
    parser.add_argument("--k", type=int, required=True, help="Maximum number of results")
    parser.add_argument(
        "--algorithm", choices=("sort", "heap"), default="sort",
        help="Ranking method (default: sort)",
    )
    args = parser.parse_args()

    if args.min_ratings < 0:
        parser.error("--min-ratings must be zero or greater")
    if args.k < 1:
        parser.error("--k must be at least 1")

    results = top_movies(
        load_rated_movies(), args.genre, args.min_ratings, args.k, args.algorithm
    )
    if not results:
        print("No rated movies matched those filters.")
        return

    for rank, movie in enumerate(results, start=1):
        print(
            f"{rank}. {movie.title} | {movie.average_rating:.3f}/5 "
            f"| {movie.rating_count:,} ratings"
        )


if __name__ == "__main__":
    main()
