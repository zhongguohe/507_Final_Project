# MovieLens Movie Rankings Specification

## 1. System claims

The Streamlit app and command-line program use the same bundled MovieLens ranking rules. Streamlit also joins MovieLens titles and a Wikidata snapshot for title search and optional local IMDb rankings. In the CLI, use `--genre`, `--min-ratings`, and `--k` for recommendations. Add `--compare-weighting` for the ranking comparison, or use `--title` for title search.

| Query | Inputs | Output |
| --- | --- | --- |
| Top K recommendations | A genre, a minimum raw rating count of zero or greater, a positive K, and a ranking algorithm (`sort` by default or `heap`). Streamlit also offers all genres, a ranking criterion, and optional date ranges. | Up to K rated movies with title, ordinary average, and raw rating count. Streamlit also displays the fields used in the chosen order or date filter. Genre matching uses the complete genre label and ignores case and surrounding whitespace. |
| Weighting comparison | A genre, a minimum raw rating count, a positive K, and a ranking algorithm. Streamlit also offers all genres and optional date ranges. | One row per movie in either Top K list, with its raw rating count and rank and score under each scoring rule. A rank shown as `>K` is outside that list's Top K. Streamlit also shows the rank movement for movies in both lists and marks movies that entered or left the weighted Top K. Both lists use the same candidate pool and ranking algorithm. |
| Title search | A nonblank title fragment and, in Streamlit, selection of a matching title | The CLI prints MovieLens details for each match. Streamlit searches both catalogs and shows details for the selected match, including source scores and vote counts when available. Matching ignores case and accent marks. It checks display and original titles and a leading-article form for MovieLens titles that end with `, The`, `, A`, or `, An`, including titles followed by parenthesized alternate titles or release years. MovieLens titles without local ratings show `N/A` for their MovieLens averages. |
| IMDb Top K and comparison | In Streamlit, an optional original-language selection, an inclusive release-year range, a positive minimum IMDb vote count, and a positive K | Up to K locally rated titles per ranking. A comparison row shows a film's rank by IMDb score and its rank by IMDb vote count. A rank shown as `>K` is outside that list's Top K. |
| International & recent films | In Streamlit, an original language, an inclusive release-year range, an optional title fragment, and release-date or title order | A curated set of matching Wikidata films with display title, original title when available, release date, original languages, and source link. Language selection matches any listed original language. Title search checks both title forms. |

The ordinary average gives every rating equal weight. The activity-weighted average multiplies each rating by that user's total number of ratings in the entire dataset, adds these products for the movie, and divides by the sum of those user weights. Each rating from a higher-activity user has more influence on the movie's weighted average. The weight measures rating activity in this dataset.

The ordinary and weighted scoring rules rank by the selected average from highest to lowest. Streamlit Top K also offers rankings by 4+ star rating count, total rating count, release year (earliest or latest first), and date of the last MovieLens rating (least or most recent first). The ranking breaks primary ties by raw rating count from highest to lowest, then MovieLens ID from smallest to largest. Date-based rankings put movies with unknown values last. Sorting uses computed averages before rounding them for display.

Both date filters include their start and end values and select movies with known values in the chosen range. Release year comes from a year in parentheses at the end of the catalog title. Last rating date is the UTC calendar date of the movie's latest user rating in the bundled dataset. The date filters select movies, and the scores use all ratings for those movies.

These rankings summarize the ratings in the bundled dataset. Activity weighting increases the influence of prolific raters, so a movie's change in rank reflects the scoring rule and the users who chose to rate it.

For IMDb rankings, the candidate pool uses each film's release year, published original-language labels, and IMDb vote count. **Chinese languages** matches titles with a Chinese language label such as Mandarin, Cantonese, or Hokkien. The full-range year selection also admits titles of unknown release year. Explicit original-language filters require at least one matching label. Score order uses IMDb score descending, votes descending, then catalog ID ascending. Vote order uses votes descending, score descending, then catalog ID ascending. Release order uses release year first, unknown years last, then the score order. Scores from the two providers retain their original scales. IMDb votes measure the number of ratings and IMDb supplies its own aggregate score.

## 2. Data contract

The MovieLens source is the original `ml-latest-small.zip` archive bundled with this repository, distributed by GroupLens Research at the University of Minnesota. The archive supplies UTF-8 CSV tables with headers under `ml-latest-small/`. The loader assumes the archive contains the published schema and that each rating refers to a movie in the catalog. [GroupLens MovieLens Latest Small README](https://files.grouplens.org/datasets/movielens/ml-latest-small-README.html)

| File | Fields used and assumptions | Transformation |
| --- | --- | --- |
| `movies.csv` | `movieId` is a unique integer, `title` is the source title, and `genres` is a pipe-separated list of labels. | Parse the ID, keep the source title, extract the release year when present, split the genre labels, and join rating aggregates on `movieId`. Keep catalog movies with zero ratings available for title search. |
| `ratings.csv` | `userId` is an integer, `movieId` is an integer foreign key, `rating` is a numeric half-star value from 0.5 to 5.0, and `timestamp` is Unix time in seconds. Each row contributes one rating. | Count all rating rows per user first. Then accumulate the raw count, count of ratings at least four stars, ordinary and weighted aggregates, and latest timestamp per movie. Compute both averages and convert the latest timestamp to a UTC date. |
| `links.csv` | `movieId` maps to the numeric part of `imdbId`. | Pad the numeric ID to at least seven digits and add the `tt` prefix. |

The international snapshot uses the bundled `data/recent_movies.json`. It samples films and documentaries with at least ten Wikimedia sitelinks and includes selected 2026 Chinese-language releases. It chooses the earliest non-deprecated release date with day precision and keeps releases from January 2019 through December 11, 2026. Each record has a Wikidata entity ID, display title, optional original title, one ISO release date, and at least one original language. `data/wikidata_title_ids.json` links those IDs to unambiguous IMDb title IDs. The combined catalog matches titles by exact IMDb ID and retains records that lack a match. A merged record retains both source records and uses Wikidata's display title and release year. [Wikidata data access and licensing](https://www.wikidata.org/wiki/Wikidata:Data_access).

The optional `.local-data/title.ratings.tsv.gz` file is IMDb's non-commercial dataset for personal use. Its `tconst` identifies the title, `averageRating` supplies the IMDb score from 1 to 10, and `numVotes` supplies its vote count. The app reads valid rows for the title IDs it uses. If the file is absent or unreadable, the combined catalog is still available for search. [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/).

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

The international view scans its separate snapshot, then sorts the matches by date or title. With S snapshot entries and F matches, this takes `O(S + F log(F + 1))` worst-case time for bounded field lengths and `O(F)` additional space.

The combined catalog uses hash maps to join the two title catalogs and retains IMDb ratings only for IDs in those catalogs. With `I` rows in the IMDb ratings file, the rating scan and join take `O(M + S + I)` expected time and `O(M + S)` space. IMDb Top K filters the combined entries with a linear scan and then fully sorts its eligible titles. The comparison sorts the same candidates twice, using score order and vote order.

## 4. Falsification line

The system fails its specification if either ranking method returns movie IDs other than `[1, 10]` for the Sci-Fi query with a 100-rating minimum and K of 2 in `test_top_k_applies_tie_breakers_at_cutoff`.
