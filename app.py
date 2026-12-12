"""Streamlit interface for the MovieLens ranking and search workflows."""

from base64 import b64encode
from datetime import date
from pathlib import Path
from zipfile import BadZipFile

import streamlit as st

from recent_catalog import filter_films, load_catalog
from recommend import (
    Movie,
    RANKING_KEYS,
    compare_weighting,
    eligible_movies,
    load_movies,
    rank_top_movies,
)
from unified_catalog import IMDB_RATINGS_PATH, UnifiedFilm, build_unified_catalog
from unified_views import show_imdb_rankings, show_unified_search


VIEWS = (
    "Top K recommendations", "Compare rankings", "Search titles", "International & recent films"
)
ALGORITHMS = {"Full sort": "sort", "Bounded min-heap": "heap"}
RANKING_CHOICES = {
    "Highest average rating": "highest_average",
    "Most liked (4+ stars)": "most_liked",
    "Most rated": "most_rated",
    "Highest weighted rating": "weighted",
    "Earliest release": "oldest_release",
    "Latest release": "newest_release",
    "Least recently rated": "oldest_activity",
    "Most recently rated": "newest_activity",
}
RANKING_NOTES = {
    "most_liked": "Ranked by the number of ratings of four stars or higher.",
    "most_rated": "Ranked by the number of ratings at any score.",
    "weighted": "Ranked by average score with more weight for frequent raters.",
    "oldest_release": "Earlier release years come first.",
    "newest_release": "Later release years come first.",
    "oldest_activity": "Movies whose last recorded rating was earliest come first.",
    "newest_activity": "Movies whose last recorded rating was latest come first.",
}
CATALOG_ORDER = {
    "Latest releases": "latest",
    "Earliest releases": "earliest",
    "Title A–Z": "title",
}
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


@st.cache_resource
def international_catalog():
    """Load the independent film metadata snapshot once per app process."""
    return load_catalog()


@st.cache_resource
def unified_catalog(ratings_file_version: int | None):
    """Share the merged catalog and refresh it when the local ratings file changes."""
    movies, films = catalog(), international_catalog()
    if ratings_file_version is not None:
        try:
            return build_unified_catalog(movies, films, ratings_path=IMDB_RATINGS_PATH), False
        except (OSError, EOFError, ValueError):
            return build_unified_catalog(movies, films, ratings_path=None), True
    return build_unified_catalog(movies, films, ratings_path=None), False


def current_unified_catalog():
    """Load the merged catalog and surface errors with the optional file."""
    try:
        ratings_file_version = IMDB_RATINGS_PATH.stat().st_mtime_ns
    except FileNotFoundError:
        ratings_file_version = None
    films, ratings_failed = unified_catalog(ratings_file_version)
    if ratings_failed:
        st.warning("The local IMDb ratings file could not be read. Download a fresh copy to restore IMDb scores.")
    return films


def show_intro(movies: tuple[Movie, ...], films: tuple[UnifiedFilm, ...]):
    """Show the combined catalog size and the available rating coverage."""
    movielens_ratings = sum(movie.rating_count for movie in movies)
    imdb_titles = {film.imdb_id for film in films if film.imdb_rating is not None}
    imdb_stat = (
        f"<strong>{len(imdb_titles):,}</strong> films with IMDb scores"
        if imdb_titles else "IMDb scores available with a local ratings file"
    )
    st.html(
        f"""
        <header class="movie-hero">
            <img src="{cinema_image_url()}" alt="">
            <h1>MovieLens Explorer</h1>
            <p>Find highly rated films, compare scoring rules, and explore recent releases by original language.</p>
            <div class="movie-hero__stats">
                <span><strong>{len(films):,}</strong> films in the combined catalog</span>
                <span>{imdb_stat}</span>
                <span><strong>{movielens_ratings:,}</strong> MovieLens rating records</span>
            </div>
        </header>
        """
    )


def ranking_filters(
    movies: tuple[Movie, ...], *, compare: bool
) -> tuple[str | None, int, int, str, str]:
    """Collect ranking inputs, with the scoring rule fixed for the comparison."""
    genres = ["All genres", *sorted({genre for movie in movies for genre in movie.genres})]
    widths = [1.2, 1.2, 0.8, 1.4] if compare else [1.1, 1.05, 0.7, 1.7, 1.35]
    with st.container(key="query_controls", border=True):
        columns = st.columns(widths)
        genre = columns[0].selectbox(
            "Genre", genres, index=genres.index("Sci-Fi"), key="genre"
        )
        minimum = columns[1].number_input(
            "Minimum ratings", min_value=0, value=100, step=1, key="min_ratings"
        )
        k = columns[2].number_input(
            "Top K", min_value=1, value=5, step=1, key="k"
        )
        order = "highest_average"
        if not compare:
            criterion = columns[3].selectbox(
                "Sort by", tuple(RANKING_CHOICES), key="sort_by",
                help="Choose what determines a movie's rank.",
            )
            order = RANKING_CHOICES[criterion]
        algorithm_label = columns[-1].selectbox(
            "Algorithm", tuple(ALGORITHMS), key="algorithm",
            help="Both algorithms return the same ranking for the selected criterion.",
        )
    genre_filter = None if genre == "All genres" else genre
    return genre_filter, minimum, k, ALGORITHMS[algorithm_label], order


def date_filters(
    movies: tuple[Movie, ...],
) -> tuple[tuple[int, int] | None, tuple[date, date] | None] | None:
    """Collect optional date ranges, pausing results after a partial selection."""
    years = None
    dates = None
    with st.expander("Date filters"):
        year_column, rating_column = st.columns(2)
        if year_column.checkbox("Filter by release year", key="filter_release_year"):
            known_years = [movie.release_year for movie in movies if movie.release_year is not None]
            first_year, last_year = min(known_years), max(known_years)
            years = year_column.slider(
                "Release year range", first_year, last_year, (first_year, last_year),
                key="release_year_range",
                help="Uses known release years from the MovieLens catalog.",
            )
        if rating_column.checkbox("Filter by last rating date", key="filter_rating_date"):
            known_dates = [
                movie.last_rating_date for movie in movies if movie.last_rating_date is not None
            ]
            first_day, last_day = min(known_dates), max(known_dates)
            selected = rating_column.date_input(
                "Last rating date range (UTC)", (first_day, last_day),
                min_value=first_day, max_value=last_day, key="last_rating_range",
                help="Uses the last user rating recorded for each movie. Scores still use all its ratings.",
            )
            if len(selected) != 2:
                rating_column.info("Choose both a start and an end date.")
                return None
            dates = selected
    return years, dates


def show_top_movies(
    candidates: list[Movie], k: int, algorithm: str, order: str, *,
    show_year: bool, show_rating_date: bool,
):
    """Show the chosen Top K and the fields used to rank or filter it."""
    results = rank_top_movies(candidates, k, algorithm, key=RANKING_KEYS[order])
    st.html(
        f'<div class="result-context"><strong>{len(results):,}</strong> shown from '
        f'{len(candidates):,} eligible movies</div>'
    )
    if order in RANKING_NOTES:
        st.caption(RANKING_NOTES[order])
    rows = []
    for rank, movie in enumerate(results, 1):
        row = {
            "Rank": rank,
            "Movie": movie.title,
            "Average rating": movie.average_rating,
            "Ratings": movie.rating_count,
        }
        if order == "most_liked":
            row["4+ star ratings"] = movie.liked_count
        if order == "weighted":
            row["Weighted average"] = movie.weighted_average_rating
        if show_year:
            row["Release year"] = movie.release_year
        if show_rating_date:
            row["Last rating date (UTC)"] = (
                movie.last_rating_date.isoformat() if movie.last_rating_date else "Unknown"
            )
        rows.append(row)
    st.dataframe(
        rows,
        hide_index=True,
        column_config={
            "Movie": st.column_config.TextColumn(width="large"),
            "Average rating": st.column_config.NumberColumn(format="%.3f"),
            "Ratings": st.column_config.NumberColumn(format="%d"),
            "Weighted average": st.column_config.NumberColumn(format="%.3f"),
            "Release year": st.column_config.NumberColumn(format="%d"),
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


def show_international_catalog():
    """Browse the recent snapshot by its release dates and original languages."""
    films = international_catalog()
    first = min(film.release_date.year for film in films)
    last = max(film.release_date.year for film in films)
    languages = sorted({language for film in films for language in film.languages}, key=str.casefold)
    st.write(
        f"Explore {len(films):,} films with recorded releases from {first} to {last}. "
        "Wikidata provides the earliest recorded release dates and original languages."
    )
    with st.container(key="query_controls", border=True):
        language_column, year_column, order_column = st.columns([1, 1.4, 1])
        language = language_column.selectbox(
            "Original language", ["All languages", *languages], key="recent_language"
        )
        years = year_column.slider(
            "Release years", first, last, (first, last), key="recent_years"
        )
        order = order_column.selectbox(
            "Sort by", tuple(CATALOG_ORDER), key="recent_order"
        )
        query = st.text_input(
            "Search title or original title", key="recent_query",
            placeholder="Enter a film title",
        )
    matches = filter_films(
        films,
        language=None if language == "All languages" else language,
        years=years,
        query=query,
        order=CATALOG_ORDER[order],
    )
    if not matches:
        st.info("No films match those filters. Try a wider year range or another language.")
        return
    st.caption(f"{len(matches):,} matching films · Wikidata catalog")
    st.dataframe(
        [
            {
                "Title": film.title,
                "Original title": film.original_title or "",
                "Release date": film.release_date,
                "Original languages": ", ".join(film.languages),
                "Source": f"https://www.wikidata.org/wiki/{film.id}",
            }
            for film in matches
        ],
        hide_index=True,
        column_config={
            "Release date": st.column_config.DateColumn("Recorded release", format="YYYY-MM-DD"),
            "Source": st.column_config.LinkColumn(display_text="Wikidata"),
        },
    )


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
            '<span>MovieLens ratings and Wikidata films</span></div>'
        )
        view = st.radio("Explore", VIEWS, key="view")

    films = current_unified_catalog()
    show_intro(movies, films)
    st.header(view)
    if view == "International & recent films":
        show_international_catalog()
        return
    if view == "Search titles":
        show_unified_search(films)
        return

    compare = view == "Compare rankings"
    if compare:
        comparison_kind = st.radio(
            "Compare", ("MovieLens averages", "IMDb score vs votes"),
            horizontal=True, key="compare_source",
        )
        if comparison_kind == "IMDb score vs votes":
            show_imdb_rankings(films, compare=True)
            return
        st.write("Compare equal-weight ratings with scores that give frequent raters more influence.")
    else:
        ranking_source = st.radio(
            "Rating source", ("MovieLens ratings", "IMDb ratings"),
            horizontal=True, key="top_source",
        )
        if ranking_source == "IMDb ratings":
            show_imdb_rankings(films)
            return
        st.caption(
            "MovieLens Latest Small contains ratings through 2018. "
            "Choose IMDb ratings for combined-catalog rankings on this computer."
        )
    genre, minimum, k, algorithm, order = ranking_filters(movies, compare=compare)
    ranges = date_filters(movies)
    if ranges is None:
        return
    years, dates = ranges
    candidates = list(
        eligible_movies(movies, genre, minimum, release_years=years, rating_dates=dates)
    )
    if not candidates:
        st.info("No rated movies match these filters. Try a wider date range or a lower rating minimum.")
    elif compare:
        show_comparison(candidates, k, algorithm)
    else:
        show_top_movies(
            candidates, k, algorithm, order,
            show_year=years is not None or order.endswith("_release"),
            show_rating_date=dates is not None or order.endswith("_activity"),
        )


if __name__ == "__main__":
    main()
