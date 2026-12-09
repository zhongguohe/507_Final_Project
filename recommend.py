"""Rank MovieLens movies by ordinary or activity-weighted average rating."""

import argparse
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from heapq import heappush, heapreplace
from pathlib import Path
from zipfile import ZipFile

from load_data import DATA_ARCHIVE, read_records


@dataclass(frozen=True)
class Movie:
    """A rated MovieLens movie with a unique ID, at least one rating,
    and averages between 0.5 and 5.0 when computed.
    """

    movie_id: int
    title: str
    genres: tuple[str, ...]
    rating_count: int
    average_rating: float
    weighted_average_rating: float | None = None


def load_rated_movies(archive_path: Path = DATA_ARCHIVE) -> list[Movie]:
    """Join movie details to equal-weight and activity-weighted rating totals."""
    rating_counts = Counter()
    rating_totals = Counter()
    weighted_totals = Counter()
    weight_totals = Counter()
    movies = []

    with ZipFile(archive_path) as archive:
        user_rating_counts = Counter(
            int(row["userId"]) for row in read_records(archive, "ratings.csv")
        )
        for row in read_records(archive, "ratings.csv"):
            movie_id = int(row["movieId"])
            rating = float(row["rating"])
            weight = user_rating_counts[int(row["userId"])]
            rating_counts[movie_id] += 1
            rating_totals[movie_id] += rating
            weighted_totals[movie_id] += rating * weight
            weight_totals[movie_id] += weight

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
                    weighted_average_rating=weighted_totals[movie_id] / weight_totals[movie_id],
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


def weighted_ranking_key(movie: Movie) -> tuple[float, int, int]:
    """Use the weighted average and the ordinary ranking's tie-breakers."""
    if movie.weighted_average_rating is None:
        raise ValueError("Movie must have a computed weighted average")
    return movie.weighted_average_rating, movie.rating_count, -movie.movie_id


def rank_top_movies(
    movies: Iterable[Movie],
    k: int,
    algorithm: str = "sort",
    *,
    key: Callable[[Movie], tuple[float, int, int]] = ranking_key,
) -> list[Movie]:
    """Rank qualifying movies using a full sort or a heap of up to k entries."""
    if k < 0:
        raise ValueError("k must be zero or greater")
    if algorithm not in ("sort", "heap"):
        raise ValueError("algorithm must be 'sort' or 'heap'")
    if k == 0:
        return []
    if algorithm == "sort":
        return sorted(movies, key=key, reverse=True)[:k]

    heap = []
    for position, movie in enumerate(movies):
        # Prefer the earlier input on an identical key and keep Movie out of comparisons.
        entry = (key(movie), -position, movie)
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


def print_weighting_comparison(candidates: list[Movie], k: int, algorithm: str):
    """Print both scores and Top K positions for movies on either list."""
    if not candidates:
        print("No rated movies matched those filters.")
        return

    ordinary = rank_top_movies(candidates, k, algorithm)
    weighted = rank_top_movies(candidates, k, algorithm, key=weighted_ranking_key)
    ordinary_ranks = {movie.movie_id: rank for rank, movie in enumerate(ordinary, 1)}
    weighted_ranks = {movie.movie_id: rank for rank, movie in enumerate(weighted, 1)}
    movies = {movie.movie_id: movie for movie in [*ordinary, *weighted]}

    title_width = max(5, max(len(movie.title) for movie in movies.values()))
    print(f"Movies in either Top {k} ({len(candidates)} eligible)")
    print(f"{'Movie':<{title_width}} | {'Ratings':>7} | {'Ordinary':>12} | {'Weighted':>12}")
    for movie in movies.values():
        ordinary_rank = ordinary_ranks.get(movie.movie_id, f">{k}")
        weighted_rank = weighted_ranks.get(movie.movie_id, f">{k}")
        ordinary_cell = f"{ordinary_rank} ({movie.average_rating:.3f})"
        weighted_cell = f"{weighted_rank} ({movie.weighted_average_rating:.3f})"
        print(
            f"{movie.title:<{title_width}} | {movie.rating_count:>7,} "
            f"| {ordinary_cell:>12} | {weighted_cell:>12}"
        )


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
    parser.add_argument(
        "--compare-weighting", action="store_true",
        help="Compare ordinary and activity-weighted Top K ranks side by side",
    )
    args = parser.parse_args()

    if args.min_ratings < 0:
        parser.error("--min-ratings must be zero or greater")
    if args.k < 1:
        parser.error("--k must be at least 1")

    movies = load_rated_movies()
    if args.compare_weighting:
        candidates = list(eligible_movies(movies, args.genre, args.min_ratings))
        print_weighting_comparison(candidates, args.k, args.algorithm)
        return

    results = top_movies(movies, args.genre, args.min_ratings, args.k, args.algorithm)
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
