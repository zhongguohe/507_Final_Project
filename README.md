# MovieLens Movie Rankings

SI 507 capstone project. I plan to compare full sorting and a size-k min-heap for ranking movies, and investigate how the results change when frequent raters receive more weight.

## Get movie recommendations

From the repository folder, run this command with Python 3.10 or newer.

```sh
python recommend.py --genre Sci-Fi --min-ratings 100 --k 5
```

The program prints each movie's title, average rating, and rating count. It matches genres regardless of capitalization and only includes movies that have ratings. Movies are sorted by average rating from highest to lowest, then by rating count from highest to lowest. If both match, the smaller MovieLens ID comes first.

## Run the test suite

```sh
python -m pip install pytest
python -m pytest
```

## Run the December 8 check-in

From the repository folder, run the following command with Python 3. It reads `movies.csv` and `ratings.csv` from the included GroupLens archive and prints the number of records in each. It runs offline with the Python standard library.

```sh
python load_data.py
```

The original archive includes the dataset description and usage license in `ml-latest-small/README.txt`. [MovieLens Latest Small, GroupLens Research](https://grouplens.org/datasets/movielens/latest/).

F. Maxwell Harper and Joseph A. Konstan (2015). [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872).
