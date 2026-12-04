"""Read the two MovieLens tables used by the movie-ranking project."""

import csv
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile


DATA_ARCHIVE = Path(__file__).with_name("ml-latest-small.zip")


def count_records(archive, filename):
    """Count CSV records in a MovieLens table, excluding the header."""
    with archive.open(f"ml-latest-small/{filename}") as raw:
        with TextIOWrapper(raw, encoding="utf-8", newline="") as table:
            return sum(1 for _ in csv.DictReader(table))


def main():
    with ZipFile(DATA_ARCHIVE) as archive:
        movie_count = count_records(archive, "movies.csv")
        rating_count = count_records(archive, "ratings.csv")

    print(f"movies.csv: {movie_count:,} movies")
    print(f"ratings.csv: {rating_count:,} ratings")


if __name__ == "__main__":
    main()
