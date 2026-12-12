"""Streamlit interface for the MovieLens ranking and search workflows."""

from base64 import b64encode
from pathlib import Path
from zipfile import BadZipFile

import streamlit as st

from recommend import (
    Movie,
    compare_weighting,
    eligible_movies,
    format_score,
    load_movies,
    rank_top_movies,
    search_movies,
)


VIEWS = ("Top K recommendations", "Compare rankings", "Search titles")
ALGORITHMS = {"Full sort": "sort", "Bounded min-heap": "heap"}
ASSETS = Path(__file__).with_name("assets")


@st.cache_resource
def catalog() -> tuple[Movie, ...]:
    """Load the bundled catalog once and share its immutable movie records."""
    return tuple(load_movies())


@st.cache_data(show_spinner=False)
def cinema_image_url() -> str:
    """Embed the bundled photograph so the interface works offline."""
    encoded = b64encode((ASSETS / "cinema.jpg").read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def show_intro(movies: tuple[Movie, ...]):
    """Show the catalog title, purpose, and dataset size."""
    ratings = sum(movie.rating_count for movie in movies)
    st.html(
        f"""
        <header class="movie-hero">
            <img src="{cinema_image_url()}" alt="">
            <h1>MovieLens Explorer</h1>
            <p>Find highly rated films and see how different scoring rules change the rankings.</p>
            <div class="movie-hero__stats">
                <span><strong>{len(movies):,}</strong> movies</span>
                <span><strong>{ratings:,}</strong> ratings</span>
            </div>
        </header>
        """
    )


def ranking_filters(movies: tuple[Movie, ...]) -> tuple[str, int, int, str]:
    """Collect the same filter and algorithm inputs for either ranking view."""
    genres = sorted({genre for movie in movies for genre in movie.genres})
    with st.container(key="query_controls", border=True):
        genre_column, ratings_column, limit_column, algorithm_column = st.columns(
            [1.2, 1.2, 0.8, 1.4]
        )
        genre = genre_column.selectbox(
            "Genre", genres, index=genres.index("Sci-Fi"), key="genre"
        )
        minimum = ratings_column.number_input(
            "Minimum ratings", min_value=0, value=100, step=1, key="min_ratings"
        )
        k = limit_column.number_input(
            "Top K", min_value=1, value=5, step=1, key="k"
        )
        algorithm_label = algorithm_column.selectbox(
            "Ranking method", tuple(ALGORITHMS), key="algorithm"
        )
    return genre, minimum, k, ALGORITHMS[algorithm_label]


def show_top_movies(candidates: list[Movie], k: int, algorithm: str):
    """Show the ordinary-average Top K and the size of its candidate set."""
    results = rank_top_movies(candidates, k, algorithm)
    st.html(
        f'<div class="result-context"><strong>{len(results):,}</strong> shown from '
        f'{len(candidates):,} eligible movies</div>'
    )
    rows = [
        {
            "Rank": rank,
            "Movie": movie.title,
            "Average rating": movie.average_rating,
            "Ratings": movie.rating_count,
        }
        for rank, movie in enumerate(results, 1)
    ]
    st.dataframe(
        rows,
        hide_index=True,
        column_config={
            "Movie": st.column_config.TextColumn(width="large"),
            "Average rating": st.column_config.NumberColumn(format="%.3f"),
            "Ratings": st.column_config.NumberColumn(format="%d"),
        },
    )


def rank_change(ordinary: int | None, weighted: int | None) -> str:
    """Describe a movie's movement between the two Top K lists."""
    if ordinary is None:
        return "Entered"
    if weighted is None:
        return "Left"
    difference = ordinary - weighted
    if difference > 0:
        return f"Up {difference}"
    if difference < 0:
        return f"Down {-difference}"
    return "No change"


def show_comparison(candidates: list[Movie], k: int, algorithm: str):
    """Show ranks, scores, and movement for movies on either Top K list."""
    comparison = compare_weighting(candidates, k, algorithm)
    eligible, shared, entered = st.columns(3)
    eligible.metric("Eligible movies", len(candidates), border=True)
    shared.metric(
        "On both lists",
        sum(ordinary is not None and weighted is not None for _, ordinary, weighted in comparison),
        border=True,
    )
    entered.metric(
        "Entered with weighting",
        sum(ordinary is None for _, ordinary, _ in comparison),
        border=True,
    )
    rows = [
        {
            "Movie": movie.title,
            "Ratings": movie.rating_count,
            "Ordinary rank": str(ordinary or f">{k}"),
            "Ordinary score": movie.average_rating,
            "Weighted rank": str(weighted or f">{k}"),
            "Weighted score": movie.weighted_average_rating,
            "Change": rank_change(ordinary, weighted),
        }
        for movie, ordinary, weighted in comparison
    ]
    st.dataframe(
        rows,
        hide_index=True,
        column_config={
            "Movie": st.column_config.TextColumn(width="large"),
            "Ordinary score": st.column_config.NumberColumn(format="%.3f"),
            "Weighted score": st.column_config.NumberColumn(format="%.3f"),
        },
    )
    st.caption(f"A rank of >{k} means the movie is outside that list’s Top {k}.")


def show_search(movies: tuple[Movie, ...]):
    """Find movies by title and show the selected match's catalog details."""
    query = st.text_input(
        "Movie title",
        value="The Matrix (1999)",
        key="title_query",
        help="Search by part of a title, with or without accents.",
    )
    if not query.strip():
        st.info("Enter a movie title to see its details.")
        return
    try:
        matches = search_movies(movies, query)
    except ValueError:
        st.info("Enter searchable text from a movie title.")
        return
    if not matches:
        st.info("No movies matched that title.")
        return

    movie = matches[0]
    if len(matches) > 1:
        by_id = {match.movie_id: match for match in matches}
        movie_id = st.selectbox(
            f"Choose from {len(matches):,} matches",
            list(by_id),
            format_func=lambda match_id: f"{by_id[match_id].title} · {match_id}",
        )
        movie = by_id[movie_id]

    with st.container(key="title_details", border=True):
        st.subheader(movie.title)
        st.caption(f"MovieLens ID {movie.movie_id} · {', '.join(movie.genres)}")
        ratings, ordinary, weighted = st.columns(3)
        ratings.metric("Ratings", f"{movie.rating_count:,}", border=True)
        ordinary.metric("Ordinary average", format_score(movie.average_rating), border=True)
        weighted.metric("Weighted average", format_score(movie.weighted_average_rating), border=True)


def main():
    """Render the active MovieLens exploration view."""
    st.set_page_config(page_title="MovieLens Explorer", layout="wide")
    st.html(ASSETS / "interface.css")
    try:
        movies = catalog()
    except (FileNotFoundError, BadZipFile):
        st.error("The bundled MovieLens archive could not be opened. Restore ml-latest-small.zip and reload.")
        return

    with st.sidebar:
        st.html(
            '<div class="sidebar-brand"><strong>MovieLens</strong>'
            '<span>Latest Small · GroupLens Research</span></div>'
        )
        view = st.radio("Explore", VIEWS, key="view")

    show_intro(movies)
    st.header(view)
    if view == "Search titles":
        show_search(movies)
        return

    if view == "Compare rankings":
        st.write("Compare equal-weight ratings with scores that give frequent raters more influence.")
    genre, minimum, k, algorithm = ranking_filters(movies)
    candidates = list(eligible_movies(movies, genre, minimum))
    if not candidates:
        st.info("No rated movies match these filters. Try a lower minimum or another genre.")
    elif view == "Compare rankings":
        show_comparison(candidates, k, algorithm)
    else:
        show_top_movies(candidates, k, algorithm)


if __name__ == "__main__":
    main()
