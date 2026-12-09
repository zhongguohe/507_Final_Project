"""Read the two MovieLens tables used by the movie-ranking project."""

import csv
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile


DATA_ARCHIVE = Path(__file__).with_name("ml-latest-small.zip")


def read_records(archive, filename):
    """Yield MovieLens CSV records keyed by their column names."""
    with archive.open(f"ml-latest-small/{filename}") as raw:
        with TextIOWrapper(raw, encoding="utf-8", newline="") as table:
            yield from csv.DictReader(table)


def count_records(archive, filename):
    """Count CSV records in a MovieLens table, excluding the header."""
    return sum(1 for _ in read_records(archive, filename))


def main():
    with ZipFile(DATA_ARCHIVE) as archive:
        movie_count = count_records(archive, "movies.csv")
        rating_count = count_records(archive, "ratings.csv")

    print(f"movies.csv: {movie_count:,} movies")
    print(f"ratings.csv: {rating_count:,} ratings")


if __name__ == "__main__":
    main()
