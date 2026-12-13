"""Load and explore the bundled collection of recent Wikidata films."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from recommend import normalize_title


CATALOG_PATH = Path(__file__).with_name("data") / "recent_movies.json"


@dataclass(frozen=True)
class CatalogFilm:
    """A separate film record with a Wikidata ID, release date, and original languages."""

    id: str
    title: str
    original_title: str | None
    release_date: date
    languages: tuple[str, ...]


def load_catalog(path: Path = CATALOG_PATH) -> tuple[CatalogFilm, ...]:
    """Read the offline snapshot and parse each release date."""
    with path.open(encoding="utf-8") as source:
        records = json.load(source)
    return tuple(
        CatalogFilm(
            id=item["id"],
            title=item["title"],
            original_title=item.get("original_title"),
            release_date=date.fromisoformat(item["release_date"]),
            languages=tuple(item["languages"]),
        )
        for item in records
    )


def filter_films(
    films: Iterable[CatalogFilm],
    *,
    language: str | None = None,
    years: tuple[int, int] | None = None,
    query: str = "",
    order: str = "latest",
) -> list[CatalogFilm]:
    """Filter by original language, inclusive years, and either title form."""
    if order not in ("latest", "earliest", "title"):
        raise ValueError("order must be 'latest', 'earliest', or 'title'")
    requested_language = language.strip().casefold() if language else None
    query = query.strip()
    fragment = normalize_title(query)
    if query and not fragment:
        return []
    matches = [
        film
        for film in films
        if (
            requested_language is None
            or any(name.casefold() == requested_language for name in film.languages)
        )
        and (years is None or years[0] <= film.release_date.year <= years[1])
        and (
            fragment in normalize_title(film.title)
            or fragment in normalize_title(film.original_title or "")
        )
    ]
    if order == "title":
        return sorted(matches, key=lambda film: (normalize_title(film.title), film.id))
    direction = -1 if order == "latest" else 1
    return sorted(
        matches,
        key=lambda film: (
            direction * film.release_date.toordinal(), normalize_title(film.title), film.id
        ),
    )
