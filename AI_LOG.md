# AI Use Log

## December 4, 2026 | Proposal and data-loading check-in

For my check-in, I used an AI-assisted CSV reader and the accompanying run instructions. I narrowed the implementation to counting movies and rating records so I could show a working first step. For my planned ranking comparison, I will identify frequent raters by counting how many ratings each MovieLens user has submitted. The ranking algorithms are still in the planning stage.

## December 8, 2026 | First Top K recommendation prototype

I decided to build a command-line program that returns the top K movies for a selected genre and minimum number of ratings. My existing `load_data.py` could read both CSV files and count their records. I used AI to help join the two files by `movieId` and build the query so it returns each movie's title, average rating, and rating count.

I chose full sorting for the first version so I could check the ranking rules before comparing algorithms. I used AI to help write a test for tied movies competing for the last spot. I chose a query for the top five sci-fi movies with at least 100 ratings to check the program on MovieLens data.

## December 8, 2026 | Sorting and min-heap comparison

I kept full sorting as my baseline and added a bounded min-heap to see how the number of requested movies affects ranking time. I used AI to help implement the heap, check the existing data loader and ranking rules, and write tests and a benchmark. I kept the same ranking key for both methods so the comparison measures how they select movies under the same rules. I compared several values of K on the same MovieLens candidates and checked that both methods returned the same movies in the same order.
