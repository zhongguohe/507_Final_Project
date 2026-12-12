"""Streamlit views for the combined catalog and optional local IMDb ratings."""

import streamlit as st

from recommend import format_score
from unified_catalog import LANGUAGE_GROUP, UnifiedFilm, filter_unified_films


IMDB_ORDERS = ("Highest IMDb rating", "Most IMDb votes", "Latest release", "Earliest release")


def imdb_score_key(film: UnifiedFilm):
    """Sort by rating, breaking ties by votes and then catalog ID."""
    return -film.imdb_rating, -film.imdb_votes, film.id


def imdb_vote_key(film: UnifiedFilm):
    """Sort by votes, breaking ties by rating and then catalog ID."""
    return -film.imdb_votes, -film.imdb_rating, film.id


def imdb_credit():
    """Show the source and intended local use of imported scores."""
    st.caption("Information courtesy of IMDb (https://www.imdb.com). Used with permission.")


def imdb_link(film: UnifiedFilm) -> str:
    """Build a reference to the original IMDb title page."""
    return f"https://www.imdb.com/title/{film.imdb_id}/"


def show_imdb_rankings(films: tuple[UnifiedFilm, ...], *, compare: bool = False):
    """Use the same combined film pool for score-based and vote-based rankings."""
    if not any(film.imdb_rating is not None for film in films):
        st.info(
            "Load the official IMDb ratings file for personal, non-commercial analysis "
            "on this computer. The README shows where to put it."
        )
        return

    years_known = [film.release_year for film in films if film.release_year is not None]
    lower, upper = min(years_known), max(years_known)
    languages = sorted({name for film in films for name in film.languages}, key=str.casefold)
    with st.container(key="imdb_filters", border=True):
        language_column, year_column, count_column, limit_column = st.columns([1.15, 1.5, 1, .7])
        language = language_column.selectbox(
            "Original language", ["All languages", LANGUAGE_GROUP, *languages],
            key="imdb_language",
            help="Chinese languages groups recorded labels such as Mandarin, Cantonese, and Hokkien.",
        )
        years = year_column.slider("Release years", lower, upper, (lower, upper), key="imdb_years")
        minimum = count_column.number_input(
            "Minimum IMDb votes", min_value=1, value=25, step=1, key="imdb_min_votes",
        )
        k = limit_column.number_input("Top K", min_value=1, value=5, step=1, key="imdb_k")
        order = IMDB_ORDERS[0] if compare else st.selectbox("Sort by", IMDB_ORDERS, key="imdb_order")

    selected = filter_unified_films(
        films,
        language=None if language == "All languages" else language,
        years=None if years == (lower, upper) else years,
    )
    candidates = [
        film for film in selected
        if film.imdb_rating is not None and film.imdb_votes is not None and film.imdb_votes >= minimum
    ]
    if not candidates:
        st.info("No IMDb-rated titles meet these filters. Try a wider year range or fewer required votes.")
        imdb_credit()
        return

    if compare:
        st.caption("Compare the highest scores with the most votes in the same filtered set.")
        show_imdb_comparison(candidates, k)
    else:
        st.caption(f"{len(candidates):,} eligible IMDb-rated films from {len(selected):,} matching titles.")
        if order == "Highest IMDb rating":
            ranked = sorted(candidates, key=imdb_score_key)
        elif order == "Most IMDb votes":
            ranked = sorted(candidates, key=imdb_vote_key)
        else:
            direction = -1 if order == "Latest release" else 1
            ranked = sorted(
                candidates,
                key=lambda film: (
                    film.release_year is None, direction * (film.release_year or 0),
                    *imdb_score_key(film),
                ),
            )
        rows = [
            {"Rank": rank, **imdb_row(film)} for rank, film in enumerate(ranked[:k], start=1)
        ]
        imdb_table(rows)
    imdb_credit()


def imdb_row(film: UnifiedFilm) -> dict:
    """Provide comparable IMDb score fields and link to the source."""
    return {
        "Film": film.title,
        "Original title": film.original_title or "",
        "Year": film.release_year,
        "Original languages": ", ".join(film.languages) or "Unknown",
        "IMDb score": film.imdb_rating,
        "IMDb votes": film.imdb_votes,
        "IMDb": imdb_link(film),
    }


def imdb_table(rows: list[dict]):
    """Render the score as a number with a consistent scale."""
    st.dataframe(
        rows,
        hide_index=True,
        column_config={
            "IMDb score": st.column_config.NumberColumn("IMDb score / 10", format="%.1f"),
            "Year": st.column_config.NumberColumn(format="%d"),
            "IMDb": st.column_config.LinkColumn(display_text="IMDb"),
        },
    )


def show_imdb_comparison(candidates: list[UnifiedFilm], k: int):
    """Display the rank by score alongside the rank by number of votes."""
    by_score = sorted(candidates, key=imdb_score_key)[:k]
    by_votes = sorted(candidates, key=imdb_vote_key)[:k]
    score_ranks = {film.id: rank for rank, film in enumerate(by_score, 1)}
    vote_ranks = {film.id: rank for rank, film in enumerate(by_votes, 1)}
    union = {film.id: film for film in [*by_score, *by_votes]}
    imdb_table(
        [
            {
                "Score rank": str(score_ranks.get(film.id, f">{k}")),
                "Vote rank": str(vote_ranks.get(film.id, f">{k}")),
                **imdb_row(film),
            }
            for film in union.values()
        ]
    )


def show_unified_search(films: tuple[UnifiedFilm, ...]):
    """Find the same film across catalogs and show each available rating source."""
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

    with st.container(key="title_details", border=True):
        st.subheader(film.title)
        if film.original_title and film.original_title != film.title:
            st.caption(film.original_title)
        st.caption(
            f"Release year {film.release_year or 'Unknown'} · "
            f"Original languages {', '.join(film.languages) or 'Unknown'}"
        )
        if film.movie:
            movie = film.movie
            last_rating = movie.last_rating_date.isoformat() if movie.last_rating_date else "N/A"
            st.caption(
                f"MovieLens ID {movie.movie_id} · {', '.join(movie.genres)} · Last rating (UTC) {last_rating}"
            )
            ratings, ordinary, weighted = st.columns(3)
            ratings.metric("Ratings", f"{movie.rating_count:,}", border=True)
            ordinary.metric("Ordinary average", format_score(movie.average_rating), border=True)
            weighted.metric("Weighted average", format_score(movie.weighted_average_rating), border=True)
        if film.imdb_rating is not None:
            imdb, votes = st.columns(2)
            imdb.metric("IMDb score", f"{film.imdb_rating:.1f}/10", border=True)
            votes.metric("IMDb votes", f"{film.imdb_votes:,}", border=True)
            imdb_credit()
        elif film.film:
            st.caption("No IMDb score is available for this title in the local catalog.")
        if film.imdb_id:
            st.link_button("View on IMDb", imdb_link(film))
        if film.film:
            st.link_button("View Wikidata record", film.source_url)
