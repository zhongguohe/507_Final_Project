"""Streamlit title details for the combined score."""

import streamlit as st

from recommend import format_score
from unified_catalog import UnifiedFilm, film_score, filter_unified_films, score_sources


def imdb_credit():
    """Acknowledge the source of the locally loaded IMDb data."""
    st.caption("Information courtesy of IMDb (https://www.imdb.com). Used with permission.")


def show_unified_search(films: tuple[UnifiedFilm, ...]):
    """Find a film and show the same score used in the rankings."""
    query = st.text_input(
        "Movie title",
        value="The Matrix (1999)",
        key="title_query",
        help="Search by part of a display or original title, with or without accents.",
    )
    if not query.strip():
        st.info("Enter a movie title to see its details.")
        return
    matches = filter_unified_films(films, query=query)
    if not matches:
        st.info("No movies matched that title.")
        return

    film = matches[0]
    if len(matches) > 1:
        by_id = {item.id: item for item in matches}
        selected = st.selectbox(
            f"Choose from {len(matches):,} matches",
            list(by_id),
            format_func=lambda identifier: f"{by_id[identifier].title} · {identifier}",
        )
        film = by_id[selected]

    show_film_details(film)
    if film.imdb_rating is not None:
        imdb_credit()


def show_film_details(film: UnifiedFilm):
    """Explain the source scores behind a film's ranking and search result."""
    with st.container(key="title_details", border=True):
        st.subheader(film.title)
        if film.original_title and film.original_title != film.title:
            st.caption(film.original_title)
        st.caption(
            f"Release year {film.release_year or 'Unknown'} · "
            f"Original languages {', '.join(film.languages) or 'Unknown'}"
        )
        standard, weighted = st.columns(2)
        standard.metric("Combined score", format_score(film_score(film)), border=True)
        weighted.metric(
            "Activity-weighted score", format_score(film_score(film, weighted=True)), border=True
        )
        st.caption(f"Score sources · {score_sources(film)}")

        movie = film.movie
        if movie is not None:
            last_rating = movie.last_rating_date.isoformat() if movie.last_rating_date else "N/A"
            st.caption(
                f"MovieLens ID {movie.movie_id} · {', '.join(movie.genres)} · Last rating (UTC) {last_rating}"
            )
        if movie is not None or film.imdb_rating is not None:
            with st.expander("Rating source details"):
                if movie is not None:
                    st.write(
                        f"MovieLens · {format_score(movie.average_rating)} "
                        f"from {movie.rating_count:,} rating records"
                    )
                    if movie.weighted_average_rating is not None:
                        st.write(f"MovieLens with activity weighting · {format_score(movie.weighted_average_rating)}")
                if film.imdb_rating is not None:
                    st.write(f"IMDb · {film.imdb_rating:.1f}/10 from {film.imdb_votes:,} votes")
        if film.imdb_id:
            st.link_button("View on IMDb", f"https://www.imdb.com/title/{film.imdb_id}/")
        if film.film:
            st.link_button("View Wikidata record", film.source_url)
