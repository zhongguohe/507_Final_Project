# MovieLens Movie Rankings

SI 507 capstone project. Streamlit ranks a single catalog of MovieLens and recent international films, compares scoring rules, and looks up titles. The command-line program explores the bundled MovieLens data.

## Setup and data

Clone the repository and run commands from its top folder. The Streamlit app and test suite require Python 3.11 or newer. The standalone command-line program and benchmark use the standard library and run on Python 3.10 or newer. All modes use the bundled `ml-latest-small.zip`. Run `python load_data.py` to verify that the archive contains 9,742 movie records and 100,836 rating records.

## Launch the Streamlit app

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Use the sidebar to choose an explorer view.

1. **Top K recommendations.** Start with **All genres** and the default minimum of **25** ratings. With the optional IMDb file loaded, choose **Chinese languages**, open **Date filters**, turn on **Filter by release year**, and set both ends of **Release year range** to **2026**. Select **Highest combined rating**. Switch between **Full sort** and **Bounded min-heap** to check that the order stays the same.
2. **Compare rankings.** Rank one set of films using the ordinary combined score and again after weighting the MovieLens component by user activity. The table shows which films moved, entered, or left the Top K.
3. **Search titles.** Search for `The Matrix`, `给阿嬷的情书`, or `Dear You`. Choose a match to see the combined score and open the source details to inspect each provider's score and rating count. Titles with no score remain searchable and show `N/A`.
4. **International & recent films.** Browse the 2019–2026 Wikidata snapshot by original language, release year, or title.

Both ranking views let you use a MovieLens genre, an original language, and inclusive date ranges. **All genres** keeps films without a recorded MovieLens genre. **All languages** keeps films without recorded original-language metadata. The **Last rating date range (UTC)** and **Most liked (4+ stars)** use MovieLens ratings. Date filters choose eligible films, and scores use each film's full available rating history.

### Combined ratings

The app divides the IMDb score by two to put it on the MovieLens five-star scale. When both sources are available, it averages the two scores with equal weight. When only one source is available, the app uses that source's score on the five-star scale. The minimum-rating filter uses the higher count reported by either source because the same person could have rated a film on both platforms. In **Compare rankings**, weighting changes the MovieLens component and leaves the IMDb score fixed.

### Optional local IMDb file

For personal, non-commercial use on your computer, download the official compressed ratings file and save it as `.local-data/title.ratings.tsv.gz` in the repository folder. Streamlit loads the file on its next rerun. The ratings file stays local and Git ignores it. With the bundled files alone, Streamlit can rank titles with MovieLens scores and search the full combined catalog. [IMDb ratings download](https://datasets.imdbws.com/title.ratings.tsv.gz) · [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/) · [IMDb data usage terms](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX)

Information courtesy of IMDb (https://www.imdb.com). Used with permission.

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
python -m pip install -r requirements.txt pytest
python -m pytest
```

## Dataset credit

The original archive includes the dataset description and usage license in `ml-latest-small/README.txt`. [MovieLens Latest Small, GroupLens Research](https://grouplens.org/datasets/movielens/latest/).

The international catalog is an offline metadata snapshot in `data/recent_movies.json`, with a release cutoff of December 11, 2026. It samples Wikidata films with at least ten Wikimedia sitelinks and adds selected 2026 Chinese-language releases. The records have a display title, at least one recorded original language, and a release date precise to the day. A date may be a festival premiere or a regional opening. `data/wikidata_title_ids.json` maps Wikidata records with an unambiguous IMDb title ID to that ID. MovieLens scores and activity dates come from the original ratings archive. [Wikidata data access and licensing](https://www.wikidata.org/wiki/Wikidata:Data_access) · [IMDb ID property](https://www.wikidata.org/wiki/Property:P345).

To refresh the snapshot for the same release window, run `python scripts/refresh_recent_movies.py`, then `python scripts/refresh_title_ids.py`. Both scripts require internet access. The app loads the bundled snapshots directly.

F. Maxwell Harper and Joseph A. Konstan (2015). [The MovieLens Datasets: History and Context](https://doi.org/10.1145/2827872).

The Streamlit banner uses [Felix Mooneeram's cinema photograph](https://unsplash.com/photos/red-cinema-chair-evlkOfkQ5rE), provided under the [Unsplash License](https://unsplash.com/license).
