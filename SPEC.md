# MovieLens Movie Rankings Specification

## 1. System claims

The Streamlit app and command-line program use the same bundled MovieLens catalog and ranking rules. The app sidebar has three pages, **Top K recommendations**, **Compare rankings**, and **Search titles**. In the CLI, use `--genre`, `--min-ratings`, and `--k` for recommendations. Add `--compare-weighting` for the ranking comparison, or use `--title` for title search.

| Query | Inputs | Output |
| --- | --- | --- |
| Top K recommendations | A genre, a minimum raw rating count of zero or greater, a positive K, and a ranking algorithm (`sort` by default or `heap`). Streamlit also offers all genres, a ranking criterion, and optional date ranges. | Up to K rated movies with title, ordinary average, and raw rating count. Streamlit also displays the fields used in the chosen order or date filter. Genre matching uses the complete genre label and ignores case and surrounding whitespace. |
| Weighting comparison | A genre, a minimum raw rating count, a positive K, and a ranking algorithm. Streamlit also offers all genres and optional date ranges. | One row per movie in either Top K list, with its raw rating count and rank and score under each scoring rule. A rank shown as `>K` is outside that list's Top K. Streamlit also shows the rank movement for movies in both lists and marks movies that entered or left the weighted Top K. Both lists use the same candidate pool and ranking algorithm. |
| Title search | A nonblank title fragment and, in Streamlit, selection of a matching title | Matching catalog records in source order. The CLI prints details for each match. Streamlit shows details for the selected match. Details include the original title, MovieLens ID, genres, raw rating count, and both averages. Matching ignores case and accent marks. It checks both the catalog title and a leading-article form for titles that end with `, The`, `, A`, or `, An`, including those followed by parenthesized alternate titles or release years. Unrated matches show `N/A` for both averages. |

The ordinary average gives every rating equal weight. The activity-weighted average multiplies each rating by that user's total number of ratings in the entire dataset, adds these products for the movie, and divides by the sum of those user weights. Each rating from a higher-activity user has more influence on the movie's weighted average. The weight measures rating activity in this dataset.

The ordinary and weighted scoring rules rank by the selected average from highest to lowest. Streamlit Top K also offers rankings by 4+ star rating count, total rating count, release year (earliest or latest first), and date of the last MovieLens rating (least or most recent first). The ranking breaks primary ties by raw rating count from highest to lowest, then MovieLens ID from smallest to largest. Date-based rankings put movies with unknown values last. Sorting uses computed averages before rounding them for display.

Both date filters include their start and end values and select movies with known values in the chosen range. Release year comes from a year in parentheses at the end of the catalog title. Last rating date is the UTC calendar date of the movie's latest user rating in the bundled dataset. The date filters select movies, and the scores use all ratings for those movies.

These rankings summarize the ratings in the bundled dataset. Activity weighting increases the influence of prolific raters, so a movie's change in rank reflects the scoring rule and the users who chose to rate it.

## 2. Data contract

The runtime source is the original `ml-latest-small.zip` archive bundled with this repository, distributed by GroupLens Research at the University of Minnesota. The archive supplies two UTF-8 CSV tables with headers under `ml-latest-small/`. The loader assumes the archive contains the published schema and that each rating refers to a movie in the catalog. [GroupLens MovieLens Latest Small README](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html)

| File | Fields used and assumptions | Transformation |
| --- | --- | --- |
| `movies.csv` | `movieId` is a unique integer, `title` is the source title, and `genres` is a pipe-separated list of labels. | Parse the ID, keep the source title, extract the release year when present, split the genre labels, and join rating aggregates on `movieId`. Keep catalog movies with zero ratings available for title search. |
| `ratings.csv` | `userId` is an integer, `movieId` is an integer foreign key, `rating` is a numeric half-star value from 0.5 to 5.0, and `timestamp` is Unix time in seconds. Each row contributes one rating. | Count all rating rows per user first. Then accumulate the raw count, count of ratings at least four stars, ordinary and weighted aggregates, and latest timestamp per movie. Compute both averages and convert the latest timestamp to a UTC date. |

## 3. Data structure and algorithm decision

The bounded min-heap is a good choice for selecting a small K from a large set of eligible movies. It holds at most K candidates and keeps the lowest-priority one at the root. Once full, it replaces that root only when a better movie arrives, then orders the retained movies for output. Full sorting is the alternative and the CLI default. It sorts the entire eligible set and slices the first K. Both methods share the same priority tuple so filtering, cutoff ties, and final ordering agree. `benchmark.py` compares both methods on the same prefiltered candidates and checks that the results match before timing. With K near the candidate count, the heap maintains more entries and still has to sort its finalists, so the full sort can be faster.

The table uses `M` for catalog movies, `R` for ratings, `U` for users, `N` for eligible movies after filtering, and `H = min(K, N)`. Loading costs assume constant-sized fields and expected constant-time hash operations. Ranking costs describe worst-case bounds for positive K, including ordering the final results.

| Operation | Full sort | Bounded min-heap |
| --- | --- | --- |
| Load and aggregate both CSVs | `O(R + M)` expected time and `O(M + U)` space | `O(R + M)` expected time and `O(M + U)` space |
| Filter by genre, raw rating count, and optional dates | `O(M)` time for a bounded number of genre labels per movie | `O(M)` time for a bounded number of genre labels per movie |
| Select and order Top K from N eligible movies | `O(N log(N + 1))` time and `O(N)` additional space | `O(N log(H + 1))` time and `O(H)` additional space |
| Compare ordinary and weighted lists | Materialize N candidates, rank twice, and combine up to 2H results. `O(N log(N + 1))` time and `O(N)` additional space. | Materialize N candidates, rank twice, and combine up to 2H results. `O(N log(H + 1))` time and `O(N)` additional space. |
| Search by title | Scan M titles and compare the query with at most two forms of each title. Runtime depends on title and query lengths and is linear in M when those lengths are bounded. | Same title scan. |

## 4. Falsification line

The system fails its specification if either ranking method returns movie IDs other than `[1, 10]` for the Sci-Fi query with a 100-rating minimum and K of 2 in `test_top_k_applies_tie_breakers_at_cutoff`.
