"""Compare full sorting and a bounded min-heap on MovieLens candidates."""

from statistics import median
from timeit import repeat

from recommend import Movie, eligible_movies, load_rated_movies, rank_top_movies


REPEATS = 5
CALLS_PER_REPEAT = 20


def compare(movies: list[Movie], k: int) -> tuple[float, float]:
    """Check ranking equality and return the median milliseconds per call."""
    sorted_results = rank_top_movies(movies, k, algorithm="sort")
    heap_results = rank_top_movies(movies, k, algorithm="heap")
    if sorted_results != heap_results:
        raise AssertionError(f"Rankings disagree for {len(movies)} candidates and K={k}")

    sort_times = repeat(
        lambda: rank_top_movies(movies, k, algorithm="sort"),
        repeat=REPEATS,
        number=CALLS_PER_REPEAT,
    )
    heap_times = repeat(
        lambda: rank_top_movies(movies, k, algorithm="heap"),
        repeat=REPEATS,
        number=CALLS_PER_REPEAT,
    )
    return (
        median(sort_times) * 1000 / CALLS_PER_REPEAT,
        median(heap_times) * 1000 / CALLS_PER_REPEAT,
    )


def main():
    """Compare ranking times for two candidate sets and two values of K."""
    movies = load_rated_movies()
    sci_fi = list(eligible_movies(movies, "Sci-Fi", min_ratings=100))
    print(f"Ranking only, median of {REPEATS} runs of {CALLS_PER_REPEAT} calls (ms per call)")
    print(f"{'Candidate set':<24} {'Movies':>6} {'K':>6} {'Sort':>9} {'Heap':>9}")

    for name, candidates in (("All rated movies", movies), ("Sci-Fi with 100+ ratings", sci_fi)):
        for k in (5, len(candidates) // 2):
            sort_ms, heap_ms = compare(candidates, k)
            print(f"{name:<24} {len(candidates):>6} {k:>6} {sort_ms:>9.3f} {heap_ms:>9.3f}")


if __name__ == "__main__":
    main()
