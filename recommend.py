"""Search MovieLens titles and rank movies by ordinary or weighted rating."""

import argparse
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from heapq import heappush, heapreplace
from pathlib import Path
from unicodedata import combining, normalize
from zipfile import ZipFile

from load_data import DATA_ARCHIVE, read_records


TRAILING_ARTICLE = re.compile(r"^(.+?), (The|An|A)( \(.*\))?$", re.IGNORECASE)
RELEASE_YEAR = re.compile(r"\(([0-9]{4})\)\s*$")
UTC_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Movie:
    """A catalog movie with a unique ID and a nonnegative rating count.

    Unrated titles have no averages. Computed averages are between 0.5 and 5.0.
    Liked ratings are ratings of at least 4.0. Unknown years and dates are None.
    """

    movie_id: int
    title: str
    genres: tuple[str, ...]
    rating_count: int
    average_rating: float | None
    weighted_average_rating: float | None = None
    release_year: int | None = None
    liked_count: int = 0
    last_rating_date: date | None = None


def load_movies(archive_path: Path = DATA_ARCHIVE) -> list[Movie]:
    """Join every catalog title to its scores, rating counts, and latest activity."""
    rating_counts = Counter()
    rating_totals = Counter()
    weighted_totals = Counter()
    weight_totals = Counter()
    liked_counts = Counter()
    latest_timestamps: dict[int, int] = {}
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
            if rating >= 4.0:
                liked_counts[movie_id] += 1

            timestamp_text = row.get("timestamp")
            if timestamp_text and timestamp_text.strip():
                timestamp = int(timestamp_text)
                previous = latest_timestamps.get(movie_id, timestamp)
                latest_timestamps[movie_id] = max(timestamp, previous)

        for row in read_records(archive, "movies.csv"):
            movie_id = int(row["movieId"])
            rating_count = rating_counts[movie_id]
            average = None
            weighted_average = None
            if rating_count:
                average = rating_totals[movie_id] / rating_count
                weighted_average = weighted_totals[movie_id] / weight_totals[movie_id]

            year = RELEASE_YEAR.search(row["title"])
            timestamp = latest_timestamps.get(movie_id)
            movies.append(
                Movie(
                    movie_id=movie_id,
                    title=row["title"],
                    genres=tuple(row["genres"].split("|")),
                    rating_count=rating_count,
                    average_rating=average,
                    weighted_average_rating=weighted_average,
                    release_year=int(year.group(1)) if year is not None else None,
                    liked_count=liked_counts[movie_id],
                    last_rating_date=(
                        (UTC_EPOCH + timedelta(seconds=timestamp)).date()
                        if timestamp is not None else None
                    ),
                )
            )

    return movies


def load_rated_movies(archive_path: Path = DATA_ARCHIVE) -> list[Movie]:
    """Return the catalog entries with at least one rating."""
    return [movie for movie in load_movies(archive_path) if movie.rating_count > 0]


def normalize_title(text: str) -> str:
    """Fold case and remove accent marks for title matching."""
    return "".join(
        character for character in normalize("NFD", text.casefold())
        if not combining(character)
    )


def search_movies(movies: Iterable[Movie], query: str) -> list[Movie]:
    """Find title substrings with flexible accents, case, and leading articles."""
    query = normalize_title(query.strip())
    if not query:
        raise ValueError("title query must contain at least one character")

    matches = []
    for movie in movies:
        if query in normalize_title(movie.title):
            matches.append(movie)
            continue
        trailing_article = TRAILING_ARTICLE.fullmatch(movie.title)
        if trailing_article:
            title, article, suffix = trailing_article.groups()
            if query in normalize_title(f"{article} {title}{suffix or ''}"):
                matches.append(movie)
    return matches


def eligible_movies(
    movies: Iterable[Movie],
    genre: str | None,
    min_ratings: int,
    *,
    release_years: tuple[int, int] | None = None,
    rating_dates: tuple[date, date] | None = None,
) -> Iterable[Movie]:
    """Yield rated movies meeting the count, genre, and optional inclusive ranges."""
    normalized_genre = genre.strip().casefold() if genre is not None else None
    return (
        movie
        for movie in movies
        if movie.rating_count > 0
        and movie.rating_count >= min_ratings
        and (
            normalized_genre is None
            or any(name.casefold() == normalized_genre for name in movie.genres)
        )
        and (
            release_years is None
            or (
                movie.release_year is not None
                and release_years[0] <= movie.release_year <= release_years[1]
            )
        )
        and (
            rating_dates is None
            or (
                movie.last_rating_date is not None
                and rating_dates[0] <= movie.last_rating_date <= rating_dates[1]
            )
        )
    )


def ranking_key(movie: Movie) -> tuple[float, int, int]:
    """Give higher priority to higher averages, higher counts, and smaller IDs."""
    if movie.average_rating is None:
        raise ValueError("Movie must have a computed average")
    return movie.average_rating, movie.rating_count, -movie.movie_id


def weighted_ranking_key(movie: Movie) -> tuple[float, int, int]:
    """Use the weighted average and the ordinary ranking's tie-breakers."""
    if movie.weighted_average_rating is None:
        raise ValueError("Movie must have a computed weighted average")
    return movie.weighted_average_rating, movie.rating_count, -movie.movie_id


def _chronological_key(
    movie: Movie, value: int | date | None, *, oldest_first: bool = False
) -> tuple[float, int, int]:
    """Prioritize known years or dates in the requested direction, then break ties."""
    if isinstance(value, date):
        value = value.toordinal()
    if value is None:
        priority = float("-inf")
    else:
        priority = -value if oldest_first else value
    return priority, movie.rating_count, -movie.movie_id


RANKING_KEYS: dict[str, Callable[[Movie], tuple[float, int, int]]] = {
    "highest_average": ranking_key,
    "most_liked": lambda movie: (movie.liked_count, movie.rating_count, -movie.movie_id),
    "most_rated": lambda movie: (movie.rating_count, movie.rating_count, -movie.movie_id),
    "weighted": weighted_ranking_key,
    "oldest_release": lambda movie: _chronological_key(
        movie, movie.release_year, oldest_first=True
    ),
    "newest_release": lambda movie: _chronological_key(movie, movie.release_year),
    "oldest_activity": lambda movie: _chronological_key(
        movie, movie.last_rating_date, oldest_first=True
    ),
    "newest_activity": lambda movie: _chronological_key(movie, movie.last_rating_date),
}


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


def compare_weighting(
    candidates: list[Movie], k: int, algorithm: str = "sort"
) -> list[tuple[Movie, int | None, int | None]]:
    """Return movies on either Top K list with their ordinary and weighted ranks."""
    ordinary = rank_top_movies(candidates, k, algorithm)
    weighted = rank_top_movies(candidates, k, algorithm, key=weighted_ranking_key)
    ordinary_ranks = {movie.movie_id: rank for rank, movie in enumerate(ordinary, 1)}
    weighted_ranks = {movie.movie_id: rank for rank, movie in enumerate(weighted, 1)}
    movies = {movie.movie_id: movie for movie in [*ordinary, *weighted]}
    return [
        (movie, ordinary_ranks.get(movie_id), weighted_ranks.get(movie_id))
        for movie_id, movie in movies.items()
    ]


def print_weighting_comparison(candidates: list[Movie], k: int, algorithm: str):
    """Print both scores and Top K positions for movies on either list."""
    comparison = compare_weighting(candidates, k, algorithm)
    if not comparison:
        print("No rated movies matched those filters.")
        return

    title_width = max(5, max(len(movie.title) for movie, _, _ in comparison))
    print(f"Movies in either Top {k} ({len(candidates)} eligible)")
    print(f"{'Movie':<{title_width}} | {'Ratings':>7} | {'Ordinary':>12} | {'Weighted':>12}")
    for movie, ordinary_rank, weighted_rank in comparison:
        ordinary_cell = f"{ordinary_rank or f'>{k}'} ({movie.average_rating:.3f})"
        weighted_cell = f"{weighted_rank or f'>{k}'} ({movie.weighted_average_rating:.3f})"
        print(
            f"{movie.title:<{title_width}} | {movie.rating_count:>7,} "
            f"| {ordinary_cell:>12} | {weighted_cell:>12}"
        )


def format_score(score: float | None) -> str:
    """Display an available rating on the five-star scale."""
    return "N/A" if score is None else f"{score:.3f}/5"


def print_movie_details(movies: list[Movie]):
    """Print the catalog and score details for every title match."""
    if not movies:
        print("No movies matched that title.")
        return

    for movie in movies:
        print(
            f"Title: {movie.title}\n"
            f"MovieLens ID: {movie.movie_id}\n"
            f"Genres: {', '.join(movie.genres)}\n"
            f"Ratings: {movie.rating_count:,}\n"
            f"Average rating: {format_score(movie.average_rating)}\n"
            f"Activity-weighted average: {format_score(movie.weighted_average_rating)}\n"
        )


def main():
    """Parse a title search or recommendation query and print its results."""
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--genre", help="MovieLens genre, such as Sci-Fi")
    modes.add_argument("--title", help="Show details for movies matching the title text")
    parser.add_argument(
        "--min-ratings", type=int, help="Minimum number of ratings for a genre query"
    )
    parser.add_argument("--k", type=int, help="Maximum number of results for a genre query")
    parser.add_argument(
        "--algorithm", choices=("sort", "heap"),
        help="Ranking method for a genre query (default: sort)",
    )
    parser.add_argument(
        "--compare-weighting", action="store_true",
        help="Compare ordinary and activity-weighted Top K ranks side by side",
    )
    args = parser.parse_args()

    if args.title is not None:
        ranking_options = (args.min_ratings, args.k, args.algorithm)
        if args.compare_weighting or any(value is not None for value in ranking_options):
            parser.error("--title cannot be combined with ranking options")
        if not args.title.strip():
            parser.error("--title must contain at least one character")
        print_movie_details(search_movies(load_movies(), args.title))
        return

    if args.min_ratings is None or args.k is None:
        parser.error("--genre requires --min-ratings and --k")
    if args.min_ratings < 0:
        parser.error("--min-ratings must be zero or greater")
    if args.k < 1:
        parser.error("--k must be at least 1")

    movies = load_rated_movies()
    algorithm = args.algorithm or "sort"
    if args.compare_weighting:
        candidates = list(eligible_movies(movies, args.genre, args.min_ratings))
        print_weighting_comparison(candidates, args.k, algorithm)
        return

    results = top_movies(movies, args.genre, args.min_ratings, args.k, algorithm)
    if not results:
        print("No rated movies matched those filters.")
        return

    for rank, movie in enumerate(results, start=1):
        print(
            f"{rank}. {movie.title} | {movie.average_rating:.3f}/5 "
            f"| {movie.rating_count:,} ratings"
        )


if __name__ == "__main__":
    # Keep the CLI usable when a redirected stream uses a legacy code page.
    sys.stdout.reconfigure(errors="backslashreplace")
    main()
