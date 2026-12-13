"""Compare full sorting and a bounded min-heap on the same scored catalogs."""

import argparse
from platform import python_version, system
from statistics import median
from timeit import Timer

from recent_catalog import load_catalog
from recommend import Movie, eligible_movies, load_movies, load_rated_movies, rank_top_movies
from unified_catalog import IMDB_RATINGS_PATH, build_unified_catalog, ranking_catalog


REPEATS = 5
CALLS_PER_REPEAT = 20


def compare(movies: list[Movie], k: int) -> tuple[float, float]:
    """Check ranking equality and return the median milliseconds per call."""
    sorted_results = rank_top_movies(movies, k, algorithm="sort")
    heap_results = rank_top_movies(movies, k, algorithm="heap")
    if sorted_results != heap_results:
        raise AssertionError(f"Rankings disagree for {len(movies)} candidates and K={k}")

    sort_times = []
    heap_times = []
    runs = [
        (Timer(lambda: rank_top_movies(movies, k, algorithm="sort")), sort_times),
        (Timer(lambda: rank_top_movies(movies, k, algorithm="heap")), heap_times),
    ]
    for _ in range(REPEATS):
        for timer, times in runs:
            times.append(timer.timeit(number=CALLS_PER_REPEAT))
        runs.reverse()
    return (
        median(sort_times) * 1000 / CALLS_PER_REPEAT,
        median(heap_times) * 1000 / CALLS_PER_REPEAT,
    )


def main():
    """Compare ranking times for small, medium, and large outputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", choices=("movielens", "combined"), default="movielens")
    parser.add_argument(
        "--with-local-imdb", action="store_true",
        help="Use the local IMDb ratings file with --catalog combined",
    )
    args = parser.parse_args()
    if args.with_local_imdb and args.catalog != "combined":
        parser.error("--with-local-imdb requires --catalog combined")
    ratings_path = IMDB_RATINGS_PATH if args.with_local_imdb else None
    if ratings_path is not None and not ratings_path.is_file():
        parser.error(f"Optional IMDb ratings file is missing: {ratings_path.name}")

    print(f"Python {python_version()} | {system()}")
    if args.catalog == "combined":
        try:
            films = build_unified_catalog(load_movies(), load_catalog(), ratings_path=ratings_path)
        except (OSError, EOFError, ValueError) as exc:
            parser.error(f"Could not load the combined catalog: {exc}")
        scored_movies, _ = ranking_catalog(films)
        movies = list(eligible_movies(scored_movies, None, min_ratings=0))
        mode = "with local IMDb" if args.with_local_imdb else "bundled data only"
        print(f"Combined catalog | {mode} | {len(films):,} catalog entries")
    else:
        movies = load_rated_movies()

    sci_fi = list(eligible_movies(movies, "Sci-Fi", min_ratings=100))
    print(f"Ranking only, median of {REPEATS} runs of {CALLS_PER_REPEAT} calls (ms per call)")
    print(f"{'Candidate set':<24} {'Movies':>6} {'K':>6} {'Sort':>9} {'Heap':>9}")

    for name, candidates in (("All rated movies", movies), ("Sci-Fi with 100+ ratings", sci_fi)):
        n = len(candidates)
        # Keep the medium point distinct where 10% would fall below K=5.
        sizes = {min(5, n), max(10, n // 10), n // 2}
        for k in sorted(k for k in sizes if 1 <= k <= n):
            sort_ms, heap_ms = compare(candidates, k)
            print(f"{name:<24} {n:>6} {k:>6} {sort_ms:>9.3f} {heap_ms:>9.3f}")


if __name__ == "__main__":
    main()
