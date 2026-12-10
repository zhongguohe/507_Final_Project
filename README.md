# MovieLens Movie Rankings

SI 507 capstone project. The program ranks movies, compares ordinary and activity-weighted ratings, and lets users look up movie details by title.

## Setup and data

Clone the repository and run commands from its top folder with Python 3.10 or newer. The command-line program and benchmark use the Python standard library and the bundled `ml-latest-small.zip`. Run `python load_data.py` to verify that the archive contains 9,742 movie records and 100,836 rating records.

## Get movie recommendations

```sh
python recommend.py --genre Sci-Fi --min-ratings 100 --k 5
```

The program prints each movie's title, average rating, and rating count. It matches genres regardless of capitalization and only includes movies that have ratings. Movies are sorted by average rating from highest to lowest, then by rating count from highest to lowest. If both match, the smaller MovieLens ID comes first.

Full sorting is the default. Run the same query with a bounded min-heap by passing `--algorithm heap`.

```sh
python recommend.py --genre Sci-Fi --min-ratings 100 --k 5 --algorithm heap
```

## Compare ordinary and activity-weighted rankings

```sh
python recommend.py --genre Sci-Fi --min-ratings 100 --k 5 --compare-weighting
```

For the weighted score, each rating gets a weight equal to the total number of ratings that user submitted in the dataset. The movie's weighted average is the sum of its ratings multiplied by their weights, divided by the sum of those weights. Both rankings use the same eligible movies, minimum raw rating count, and tie-breakers. The comparison shows the rank and score for each movie that appears on either list. A rank such as `>5` means the movie is outside that Top K. Add `--algorithm heap` to select both lists with the min-heap.

## Search a title and view movie details

```sh
python recommend.py --title "The Matrix (1999)"
```

Search accepts part of a title and ignores capitalization and accent marks. For example, `The Matrix (1999)` also matches the catalog title `Matrix, The (1999)`. Results show the MovieLens ID, genres, raw rating count, and both averages. Titles with zero ratings show `N/A` for both averages. See [SPEC.md](SPEC.md) for the data contract and ranking rules.

When redirecting output from a terminal with a legacy encoding, use `python -X utf8 recommend.py` with your query options to preserve all title characters in the output.

## Compare ranking methods

```sh
python benchmark.py
```

The benchmark verifies that both methods return the same results on the same candidate lists before timing. It times ranking after loading and filtering, alternates which algorithm runs first, and reports the median per call. With `n` eligible movies and `m = min(k, n)`, the full sort takes `O(n log(n + 1))` worst-case time and `O(n)` additional space. The min-heap keeps at most `m` movies, replacing its lowest-priority entry when a better movie arrives. Including sorting its finalists, it takes `O(n log(m + 1))` worst-case time and `O(m)` additional space for positive `k`. Measured times depend on candidate order, `k`, and the Python environment.

## Run the test suite

```sh
python -m pip install pytest
python -m pytest
```

## Dataset credit

The original archive includes the dataset description and usage license in `ml-latest-small/README.txt`. [MovieLens Latest Small, GroupLens Research](https://grouplens.org/datasets/movielens/latest/).

F. Maxwell Harper and Joseph A. Konstan (2015). [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872).
