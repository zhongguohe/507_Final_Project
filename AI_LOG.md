# AI Use Log

## December 4, 2026 | Proposal and data-loading check-in

For my check-in, I used an AI-assisted CSV reader and the accompanying run instructions. I narrowed the implementation to counting movies and rating records so I could show a working first step. For my planned ranking comparison, I will identify frequent raters by counting how many ratings each MovieLens user has submitted. The ranking algorithms are still in the planning stage.

## December 8, 2026 | First Top K recommendation prototype

I decided to build a command-line program that returns the top K movies for a selected genre and minimum number of ratings. My existing `load_data.py` could read both CSV files and count their records. I used AI to help join the two files by `movieId` and build the query so it returns each movie's title, average rating, and rating count.

I chose full sorting for the first version so I could check the ranking rules before comparing algorithms. I used AI to help write a test for tied movies competing for the last spot. I chose a query for the top five sci-fi movies with at least 100 ratings to check the program on MovieLens data.

## December 8, 2026 | Sorting and min-heap comparison

I kept full sorting as my baseline and added a bounded min-heap to see how the number of requested movies affects ranking time. I used AI to help implement the heap, check the existing data loader and ranking rules, and write tests and a benchmark. I kept the same ranking key for both methods so the comparison measures how they select movies under the same rules. I compared several values of K on the same MovieLens candidates and checked that both methods returned the same movies in the same order.

## December 9, 2026 | Weighting ratings by user activity

I chose each user's total number of MovieLens ratings as their weight so I could compare rankings when frequent raters have more influence. I used AI to help implement the weighted average, show the two rankings side by side, and write a test with scores I could check by hand. I kept the same genre filter, minimum raw rating count, and tie-breakers in both rankings so I could see what changed when I changed the scoring rule.

I used the sci-fi query with at least 100 ratings and a Top 5 cutoff. In the weighted ranking, Inception moved from seventh to third and entered the Top 5. Eternal Sunshine of the Spotless Mind moved from fourth to sixth.

## December 9, 2026 | Title search and project specification

I added title search and movie details as the third way to explore the data. I chose to keep titles in their MovieLens form in the results while accepting familiar search terms like The Matrix. I included movies with no ratings in the search so I could still look up their catalog details.

I used AI to help implement and test the search and draft `SPEC.md`. I kept the same ranking and weighted-average rules and documented them against the working program. I used The Matrix to check that a title search returns the movie ID, genres, rating count, and both scores.

## December 11, 2026 | Streamlit interface

I added a Streamlit interface with three views for Top K recommendations, ordinary and activity-weighted rankings, and title search with movie details. I used AI to help build the interface, share the ranking and search logic with the command line, and write interface tests.

I kept the same filters, ordering rules, and command-line commands so that the two interfaces explore the same data. I chose to show which movies enter or leave the weighted Top K and used the Sci-Fi example and The Matrix to check the results.

## December 11, 2026 | Streamlit visual redesign

I wanted a cinema-inspired look for MovieLens Explorer. I used AI to help design the CSS, refine the interface layout, and find a cinema photo. I used a dark sidebar and warm colors to connect the photo and the data views, and credited the photographer in the README.

## December 11, 2026 | Ranking choices and date filters

I wanted to explore favorite movies, older releases, and recent rating activity with different ranking criteria. I used AI to help add the ranking controls and tests. I separated the criterion from the sorting algorithm and used the number of ratings of four stars or higher as the measure of how many people liked a movie. I added separate filters for release year and last recorded rating date because those dates describe different events.

## December 11, 2026 | Recent and international releases

I wanted to explore films released after the MovieLens ratings archive ends and to filter by original language. I used AI to help source and verify a small Wikidata snapshot and add a separate catalog view. I kept the MovieLens rating calculations tied to their original data and used the new catalog for release dates, original languages, and title lookup.

## December 11, 2026 | Combined catalog and IMDb ratings

I wanted to check which 2026 Chinese-language films had the highest scores and find the same titles in the comparison and search views. I used AI to help expand the Wikidata snapshot, match titles by their IMDb IDs, add the language and year filters, and test the three views. I kept both rating scales visible in title details and used IMDb vote counts to compare audience participation with score rank. I kept the IMDb ratings file local and published the open film metadata and title IDs with the code.

## December 11, 2026 | One five-star score for both sources

I wanted MovieLens and IMDb titles to appear in the same ranking. I used AI to help implement and test a five-star score that halves the IMDb rating and averages it with the MovieLens score when both exist. I kept the MovieLens activity-weighted comparison by replacing only the MovieLens component in the second ranking. I checked that the Top K view and the title details showed the same result for a 2026 Chinese-language film.

## December 12, 2026 | Evaluation and reproducible findings

I asked AI to help improve the repository before submission. I wanted the algorithm choice to be reproducible from a clean clone, so I used AI to extend the benchmark across more K values, document the observed trade-off, and add tests for ranking precision and the bundled data. I kept the MovieLens-only example in the README because anyone can repeat it using the repository files. I added score changes and film details to Compare so I could trace a change in rank back to the scores that produced it.

## December 12, 2026 | Empty ranking guidance

I asked AI to help clarify why recent films can be found in the catalog even when their scores are unavailable. I added a message that points readers using the bundled data to the recent-film browser or local IMDb setup. I kept the existing filter guidance for cases where scores are available and the filters exclude them.
