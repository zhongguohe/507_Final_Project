# MovieLens Movie Rankings Specification

## 1. System claims

Streamlit ranks and searches a single catalog built from MovieLens and Wikidata, with IMDb scores supplied by an optional local file. The command-line program uses the bundled MovieLens data. In the CLI, use `--genre`, `--min-ratings`, and `--k` for recommendations, add `--compare-weighting` for the ranking comparison, or use `--title` for title search.

| Query | Inputs | Output |
| --- | --- | --- |
| Top K recommendations | A genre, a nonnegative minimum rating count, a positive K, and a ranking algorithm (`sort` by default or `heap`). Streamlit also offers all genres, original-language selection, a ranking criterion, and optional date ranges. Its default is **All genres** and a minimum of 25 ratings. | Up to K films with an available score and their ranking fields. The CLI displays the ordinary MovieLens average and raw rating count. Streamlit displays the combined five-star score and relevant ranking and filtering fields. Genre matching uses a complete MovieLens genre label and ignores case and surrounding whitespace. |
| Weighting comparison | The ranking filters, a positive K, and a ranking algorithm. Streamlit can open details for any displayed film. | One row per film in either Top K, with its score and rank under both scoring rules. A rank shown as `>K` is outside that list's Top K. Streamlit displays rank movement, the weighted score minus the ordinary score, and the scores behind each selected film. Both lists use the same eligible films and algorithm. |
| Title search | A nonblank title fragment and, in Streamlit, selection of a matching title | The CLI prints MovieLens details for each match. Streamlit shows the selected film's details and combined score, with each available provider's score and count in an expandable section. Titles without scores show `N/A`. Matching ignores case and accent marks. It checks display and original titles and a leading-article form for MovieLens titles that end with `, The`, `, A`, or `, An`, including titles followed by parenthesized alternate titles or release years. |
| International & recent films | In Streamlit, an original language, an inclusive release-year range, an optional title fragment, and release-date or title order | A curated set of matching Wikidata films with display title, original title when available, release date, original languages, and source link. Language selection matches any listed original language. Title search checks both title forms. |

The ordinary MovieLens average gives every rating equal weight. The activity-weighted MovieLens average multiplies each rating by that user's total number of ratings in the bundled dataset, adds those products for the movie, and divides by the sum of the weights. The weight measures rating activity in MovieLens.

Streamlit divides the IMDb aggregate score by two and averages the available provider scores on the five-star scale. With both providers present, the combined score gives them equal weight. With one provider present, its score determines the result. In the activity-weighted comparison, the weighted MovieLens average replaces the ordinary MovieLens average and the normalized IMDb score stays fixed. The rating count used for the threshold is the larger of the providers' counts. This avoids adding two counts of audiences that may overlap.

Rankings use unrounded scores. Streamlit Top K also offers ranking by the number of MovieLens ratings of four stars or higher, highest provider count, release year, or last MovieLens rating date. The four-star order requires at least one MovieLens rating because that source supplies individual ratings. The CLI breaks ties by raw rating count, then ascending MovieLens ID. Streamlit breaks ties by highest provider count, then ascending numeric MovieLens ID for entries with one, followed by ascending numeric Wikidata ID. Date-based rankings put unknown dates last.

Both date filters include their start and end values and require a known value in the chosen range. The release year comes from Wikidata where available or the year at the end of the MovieLens title. Last rating date is the UTC calendar date of the film's latest rating in the bundled MovieLens data. The date filters select eligible films and leave the underlying score calculation intact.

**Chinese languages** matches titles with an original-language label such as Mandarin, Cantonese, or Hokkien. A specific language requires a matching Wikidata label. **All languages** keeps films without language metadata, and **All genres** keeps films without a MovieLens genre. The combined rankings reflect the title coverage and audiences of the supplied data.

## 2. Data contract

The MovieLens source is the original `ml-latest-small.zip` archive bundled with this repository, distributed by GroupLens Research at the University of Minnesota. The archive supplies UTF-8 CSV tables with headers under `ml-latest-small/`. The loader assumes the archive contains the published schema and that each rating refers to a movie in the catalog. [GroupLens MovieLens Latest Small README](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html)

| File | Fields used and assumptions | Transformation |
| --- | --- | --- |
| `movies.csv` | `movieId` is a unique integer, `title` is the source title, and `genres` is a pipe-separated list of labels. | Parse the ID, keep the source title, extract the release year when present, split the genre labels, and join rating aggregates on `movieId`. Keep catalog movies with zero ratings available for title search. |
| `ratings.csv` | `userId` is an integer, `movieId` is an integer foreign key, `rating` is a numeric half-star value from 0.5 to 5.0, and `timestamp` is Unix time in seconds. Each row contributes one rating. | Count all rating rows per user first. Then accumulate the raw count, count of ratings at least four stars, ordinary and weighted aggregates, and latest timestamp per movie. Compute both averages and convert the latest timestamp to a UTC date. |
| `links.csv` | `movieId` maps to the numeric part of `imdbId`. | Pad the numeric ID to at least seven digits and add the `tt` prefix. |

The international snapshot uses the bundled `data/recent_movies.json`. It samples films and documentaries with at least ten Wikimedia sitelinks and includes selected 2026 Chinese-language releases. It chooses the earliest non-deprecated release date with day precision and keeps releases from January 2019 through December 11, 2026. Each record has a Wikidata entity ID, display title, optional original title, one ISO release date, and at least one original language. `data/wikidata_title_ids.json` links those IDs to unambiguous IMDb title IDs. The combined catalog matches titles by exact IMDb ID and retains records that lack a match. A merged record retains both source records and uses Wikidata's display title and release year. [Wikidata data access and licensing](https://www.wikidata.org/wiki/Wikidata:Data_access).

The optional `.local-data/title.ratings.tsv.gz` file is IMDb's non-commercial dataset for personal use. Its `tconst` identifies the title, `averageRating` supplies the IMDb aggregate score from 1 to 10, and `numVotes` supplies its vote count. The app keeps valid scores for catalog IDs. The file stays local and Git ignores it. If the file is absent or unreadable, ranks can use the MovieLens scores and the combined catalog remains searchable. [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/).

### Bundled data coverage

| Source or view | Coverage in the committed snapshot |
| --- | --- |
| MovieLens | 9,742 movie records and 100,836 rating records. Of these movies, 9,724 have ratings. The latest recorded rating is September 24, 2018 UTC. |
| Wikidata | 2,291 film records, including 190 with release years in 2026. The earliest and latest recorded release dates in the snapshot are January 3, 2019 and December 3, 2026. The snapshot contains 109 original-language labels. |
| Combined catalog with bundled data | 12,033 searchable records and 9,724 scored films. The current MovieLens and Wikidata records have no exact matching title IDs across the sources. A future overlap joins by IMDb title ID when available. |

The snapshots differ in coverage. Original-language filters use Wikidata labels, and MovieLens supplies release years, genres, and rating activity for its catalog. IMDb supplies an aggregate and vote count when loaded. The combined score cannot establish a shared audience across providers, and popular or newly released titles can be missing from the Wikidata selection.

## 3. Data structure and algorithm decision

The bounded min-heap is a good choice for selecting a small K from a large set of eligible movies. It holds at most K candidates and keeps the lowest-priority one at the root. Once full, it replaces that root only when a better movie arrives, then orders the retained movies for output. Full sorting is the alternative and the CLI default. It sorts the entire eligible set and slices the first K. Both methods share the same priority tuple so filtering, cutoff ties, and final ordering agree. `benchmark.py` compares both methods on the same prefiltered candidates and checks that the results match before timing. With K near the candidate count, the heap maintains more entries and still has to sort its finalists, so the full sort can be faster.

The table uses `M` for MovieLens movies, `C` for entries in the catalog being queried, `R` for MovieLens ratings, `U` for MovieLens users, `N` for eligible films, and `H = min(K, N)`. Loading costs assume bounded field lengths and expected constant-time hash operations. Ranking costs describe worst-case bounds for positive K, including ordering the final results.

| Operation | Full sort | Bounded min-heap |
| --- | --- | --- |
| Load and aggregate both CSVs | `O(R + M)` expected time and `O(M + U)` space | `O(R + M)` expected time and `O(M + U)` space |
| Filter by genre, original language, minimum rating count, and optional dates | `O(C)` time for a bounded number of genre and language labels per film | `O(C)` time for a bounded number of genre and language labels per film |
| Select and order Top K from N eligible movies | `O(N log(N + 1))` time and `O(N)` additional space | `O(N log(H + 1))` time and `O(H)` additional space |
| Compare ordinary and weighted lists | Materialize N candidates, rank twice, and combine up to 2H results. `O(N log(N + 1))` time and `O(N)` additional space. | Materialize N candidates, rank twice, and combine up to 2H results. `O(N log(H + 1))` time and `O(N)` additional space. |
| Search by title | Scan C catalog entries and compare the query with each available title form. Runtime is linear in C when title and query lengths are bounded. | Same title scan. |

The international view scans its separate snapshot, then sorts the matches by date or title. With S snapshot entries and F matches, this takes `O(S + F log(F + 1))` worst-case time for bounded field lengths and `O(F)` additional space.

The combined catalog uses hash maps to join the two title catalogs and retains IMDb ratings only for IDs in those catalogs. With `I` rows in the IMDb ratings file, the rating scan and join take `O(M + S + I)` expected time and `O(M + S)` space. The filters and the two Top K algorithms work on the resulting catalog. Each comparison ranks the same eligible films twice with the selected algorithm.

### Measured trade-off

`python benchmark.py` measures ranking on the bundled MovieLens data. `python benchmark.py --catalog combined` exercises the scoring path used by Streamlit and runs with bundled data. Each case checks that both algorithms return the same movies in the same order. The timed section starts after loading and filtering and reports the median milliseconds per call over five batches of twenty calls, alternating which algorithm goes first.

Sample run on Windows with Python 3.11.9, using all 9,724 rated MovieLens titles.

| K | Full sort (ms) | Bounded min-heap (ms) |
| ---: | ---: | ---: |
| 5 | 1.888 | 1.000 |
| 972 | 1.882 | 2.199 |
| 4,862 | 1.880 | 4.291 |

At K = 5 the heap retained five candidates and was faster in this run. At K = 4,862 it maintained thousands of entries and sorted the finalists, and full sorting was faster. On the smaller set of 33 sci-fi films with at least 100 ratings, full sorting was already faster at K = 5 (0.002 ms versus 0.005 ms). Both the input size and the requested number of results inform the choice. These timings depend on the machine and input order.

### Tests that distinguish incorrect implementations

| Contract | Example of a plausible failure the test can catch |
| --- | --- |
| `test_top_k_applies_tie_breakers_at_cutoff` | Preferring the larger movie ID in a final tie puts ID 20 ahead of ID 10. |
| `test_top_k_preserves_score_precision_at_cutoff` | Rounding before ranking makes two distinct averages appear equal and incorrectly lets the rating count decide the cutoff. |
| `test_weighted_average_counts_all_user_ratings` | Counting user activity only within the selected genre gives the frequent rater the wrong weight. |
| `test_unified_score_averages_sources_on_the_same_scale` | Combining providers before normalizing IMDb scores, or treating a missing provider as zero, moves the result away from the expected score. |
| `test_bundled_catalog_references_can_be_reproduced_offline` | A refreshed crosswalk references a missing film, or the loader silently drops bundled rating records. |

## 4. Falsification line

The system fails its specification if either ranking method returns movie IDs other than `[1, 10]` for the Sci-Fi query with a 100-rating minimum and K of 2 in `test_top_k_applies_tie_breakers_at_cutoff`.
