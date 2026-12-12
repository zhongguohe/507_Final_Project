# MovieLens Movie Rankings

SI 507 capstone project. The Streamlit app and command-line program rank MovieLens movies, compare ordinary and activity-weighted ratings, and look up movie details by title. Streamlit combines MovieLens and recent international titles for search and can rank the combined catalog using a local IMDb ratings file.

## Setup and data

Clone the repository and run commands from its top folder. The Streamlit app and test suite require Python 3.11 or newer. The standalone command-line program and benchmark use the standard library and run on Python 3.10 or newer. All modes use the bundled `ml-latest-small.zip`. Run `python load_data.py` to verify that the archive contains 9,742 movie records and 100,836 rating records.

## Launch the Streamlit app

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Use the sidebar to switch between the MovieLens rating tools and the international film catalog.

1. **Top K recommendations.** Set the genre to **Sci-Fi**, the minimum rating count to **100**, and K to **5**. Switch the algorithm between full sorting and the min-heap to see that the order stays the same.
2. **Compare rankings.** Use **Sci-Fi**, **100** ratings, and **K = 5** again. The table shows rank movement and marks movies that entered or left the Top 5 after weighting. *Inception* enters and *Eternal Sunshine of the Spotless Mind* leaves.
3. **Search titles.** Enter `The Matrix`, then select `Matrix, The (1999)` from the matches to see its genres, MovieLens ID, rating count, and both averages.
4. **International & recent films.** Choose an original language and a release-year range, or search using a display or original title. Sort by release date or title. The bundled Wikidata snapshot covers a selection of 2019–2026 films and includes a source link for every record.

In **Top K recommendations**, use **Sort by** to choose the order. **Most liked (4+ stars)** counts ratings of at least four stars. **Most rated** counts ratings at any score. You can also use either average, release year, or last rating date. Choose **All genres** for a catalog-wide ranking. The **Algorithm** control selects how the app finds the Top K for the chosen order.

Open **Date filters** on either ranking page to select an inclusive release-year range or a range for each film's last recorded MovieLens rating in UTC. For example, choose release years **1990–1999** and sort by **Most liked (4+ stars)**. The rating-date filter chooses eligible films, and scores still use each film's full rating history.

## Explore IMDb ratings for the combined catalog

For personal, non-commercial use on your computer, download the [official IMDb ratings file](https://datasets.imdbws.com/title.ratings.tsv.gz) and save it as `.local-data/title.ratings.tsv.gz` in the repository folder. Keep the file compressed. Streamlit picks up the file on its next rerun. Git ignores the file, and the repository includes only the title IDs and film metadata used for matching. [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/) · [IMDb data usage terms](https://help.imdb.com/article/imdb/general-information/can-i-use-imdb-data-in-my-software/G5JTRESSHJBBHTGX)

1. **Top K recommendations.** Select **IMDb ratings**, choose **Chinese languages** under **Original language**, and set both release-year endpoints to **2026**. Choose **Highest IMDb rating**. Adjust **Minimum IMDb votes** to decide how much rating activity a film needs to appear.
2. **Compare rankings.** Select **IMDb score vs votes** and use the same filters. The two rank columns compare average score and total vote count for the same eligible films. **MovieLens averages** compares ordinary and activity-weighted scores from the bundled data.
3. **Search titles.** Try `给阿嬷的情书` or `Dear You`. The search includes both catalogs and checks both display and original titles. A detail page can show a MovieLens score out of 5 and an IMDb score out of 10 when both sources have ratings for the same title. Titles without a matching score remain searchable.

Original-language filters use the Wikidata metadata in the snapshot. Films without that metadata are available under **All languages**. The snapshot represents a selection of recent releases, so its rankings reflect the titles covered by the project.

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
