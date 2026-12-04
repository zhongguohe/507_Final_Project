# MovieLens Movie Rankings

SI 507 capstone project. I plan to compare full sorting and a size-k min-heap for ranking movies, and investigate how the results change when frequent raters receive more weight.

## Run the December 8 check-in

From the repository folder, run the following command with Python 3. It reads `movies.csv` and `ratings.csv` from the included GroupLens archive and prints the number of records in each. It runs offline with the Python standard library.

```sh
python load_data.py
```

The original archive includes the dataset description and usage license in `ml-latest-small/README.txt`. [MovieLens Latest Small, GroupLens Research](https://grouplens.org/datasets/movielens/latest/).

F. Maxwell Harper and Joseph A. Konstan (2015). [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872).
