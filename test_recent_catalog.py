"""Check independent film metadata filtering and the Streamlit catalog view."""

import json
from datetime import date
from pathlib import Path

from streamlit.testing.v1 import AppTest

from recent_catalog import filter_films, load_catalog


def test_catalog_filters_original_language_and_accent_insensitive_titles(tmp_path: Path):
    records = [
        {
            "id": "Q1", "title": "Beyond the Summer", "original_title": "L'Été",
            "release_date": "2026-01-01", "languages": ["French", "English"],
        },
        {
            "id": "Q2", "title": "Éclipse", "original_title": "Éclipse",
            "release_date": "2025-12-31", "languages": ["French"],
        },
        {
            "id": "Q3", "title": "A Long Night", "original_title": "Una noche larga",
            "release_date": "2026-12-31", "languages": ["Spanish"],
        },
        {
            "id": "Q4", "title": "Before the Rain",
            "release_date": "2024-12-31", "languages": ["French"],
        },
    ]
    path = tmp_path / "recent_movies.json"
    path.write_text(json.dumps(records, ensure_ascii=False), encoding="utf-8")
    films = list(load_catalog(path))

    assert films[0].release_date == date(2026, 1, 1)
    assert films[0].languages == ("French", "English")
    assert films[3].original_title is None
    assert filter_films(films, language="fReNcH", years=(2025, 2026)) == films[:2]
    assert filter_films(films, language="French", years=(2026, 2026)) == films[:1]
    assert filter_films(films, language="Fr") == []
    assert filter_films(films, language="English", query="  l'ete  ") == films[:1]
    assert filter_films(films, query="ECLIPSE") == [films[1]]
    assert filter_films(films, query="\u0301") == []
    assert filter_films(films, order="earliest") == [films[3], films[1], films[0], films[2]]
    assert filter_films(films, order="latest") == [films[2], films[0], films[1], films[3]]
    assert filter_films(films, order="title") == [films[2], films[3], films[0], films[1]]


def test_bundled_catalog_includes_2026_releases_and_multiple_languages():
    films = load_catalog()
    assert {film.release_date.year for film in films} == set(range(2019, 2027))
    recent_languages = {
        language
        for film in filter_films(films, years=(2026, 2026))
        for language in film.languages
    }
    assert {"Korean", "Hindi"}.issubset(recent_languages)
    assert filter_films(films, query="流浪地球")
    assert len({film.id for film in films}) == len(films)


def test_streamlit_catalog_filters_recent_releases_and_searches_titles():
    app = AppTest.from_file(str(Path(__file__).with_name("app.py"))).run()
    app.sidebar.radio(key="view").set_value("International & recent films").run()
    assert not app.exception

    available_languages = app.selectbox(key="recent_language").options
    language = next(
        name for film in filter_films(load_catalog(), years=(2026, 2026))
        for name in film.languages if name in available_languages and name != "English"
    )
    app.selectbox(key="recent_language").set_value(language)
    app.slider(key="recent_years").set_range(2026, 2026)
    app.selectbox(key="recent_order").set_value("Earliest releases").run()
    assert not app.exception

    table = app.dataframe[0].value
    assert list(table.columns) == [
        "Title", "Original title", "Release date", "Original languages", "Source",
    ]
    assert not table.empty
    assert table["Release date"].astype(str).str.contains("2026", regex=False).all()
    assert table["Release date"].is_monotonic_increasing
    assert table["Original languages"].str.contains(language, case=False, regex=False).all()

    title = table.iloc[0]["Title"]
    app.text_input(key="recent_query").set_value(title).run()
    assert not app.exception
    assert title in app.dataframe[0].value["Title"].tolist()
