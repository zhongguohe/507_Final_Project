"""Join catalog sources by IMDb ID and load optional local IMDb scores."""

import csv
import gzip
import json
import re
from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

from load_data import DATA_ARCHIVE, read_records
from recent_catalog import CatalogFilm
from recommend import TRAILING_ARTICLE, Movie, normalize_title


WIKIDATA_IMDB_PATH = Path(__file__).with_name("data") / "wikidata_title_ids.json"
IMDB_RATINGS_PATH = Path(__file__).with_name(".local-data") / "title.ratings.tsv.gz"
LANGUAGE_GROUP = "Chinese languages"
CHINESE_LANGUAGES = frozenset({
    "chinese", "standard chinese", "mandarin", "mandarin chinese", "standard mandarin",
    "putonghua", "taiwanese mandarin", "standard taiwanese mandarin", "cantonese",
    "yue chinese", "teochew", "teochew dialect", "hakka", "hakka chinese", "hokkien",
    "taiwanese hokkien", "min nan", "southern min", "wu chinese", "shanghainese",
    "xiang chinese", "gan chinese", "jin chinese", "sichuanese", "wuhan dialect",
})
IMDB_ID = re.compile(r"tt[0-9]{7,}")
WIKIDATA_ID = re.compile(r"Q[1-9][0-9]*")


@dataclass(frozen=True)
class UnifiedFilm:
    """A catalog entry with a stable ID and at least one metadata source.

    An IMDb ID can exist without ratings. IMDb score and vote count are either
    both absent or a score in [1, 10] paired with a positive vote count.
    """

    id: str
    title: str
    original_title: str | None
    release_year: int | None
    languages: tuple[str, ...]
    movie: Movie | None
    film: CatalogFilm | None
    imdb_id: str | None
    imdb_rating: float | None
    imdb_votes: int | None
    source_url: str


def _read_movielens_ids() -> dict[int, str]:
    """Convert published numeric IMDb IDs to the canonical tt format."""
    ids = {}
    with ZipFile(DATA_ARCHIVE) as archive:
        for row in read_records(archive, "links.csv"):
            imdb_digits = (row["imdbId"] or "").strip()
            if imdb_digits.isascii() and imdb_digits.isdecimal():
                number = imdb_digits.lstrip("0")
                if number:
                    ids[int(row["movieId"])] = "tt" + number.zfill(7)
    return ids


def _read_wikidata_ids() -> dict[str, str]:
    """Read canonical IMDb IDs for Wikidata records in the local snapshot."""
    with WIKIDATA_IMDB_PATH.open(encoding="utf-8") as source:
        ids = json.load(source)
    if not isinstance(ids, dict):
        raise ValueError("Wikidata IMDb crosswalk must be a JSON object")
    return {
        qid: imdb_id
        for qid, imdb_id in ids.items()
        if WIKIDATA_ID.fullmatch(qid)
        and isinstance(imdb_id, str)
        and IMDB_ID.fullmatch(imdb_id)
        and imdb_id[2:].lstrip("0")
    }


def _read_imdb_ratings(
    path: Path | None, known_ids: set[str]
) -> dict[str, tuple[float, int]]:
    """Keep valid scores and vote counts only for IMDb titles in the catalog."""
    if path is None or not path.is_file() or not known_ids:
        return {}

    ratings = {}
    with gzip.open(path, "rt", encoding="utf-8", newline="") as source:
        rows = csv.reader(source, delimiter="\t")
        columns = {name: idx for idx, name in enumerate(next(rows, ()))}
        required = ("tconst", "averageRating", "numVotes")
        if not all(name in columns for name in required):
            raise ValueError("IMDb ratings file must contain tconst, averageRating and numVotes")
        id_column, score_column, votes_column = (columns[name] for name in required)
        last_column = max(id_column, score_column, votes_column)
        for row in rows:
            if len(row) <= last_column:
                continue
            imdb_id = row[id_column]
            if imdb_id not in known_ids:
                continue
            try:
                score = float(row[score_column])
                votes = int(row[votes_column])
            except ValueError:
                continue
            if 1 <= score <= 10 and votes > 0:
                ratings[imdb_id] = score, votes
    return ratings


def _make_record(
    movie: Movie | None,
    film: CatalogFilm | None,
    imdb_id: str | None,
    ratings: dict[str, tuple[float, int]],
) -> UnifiedFilm:
    """Prefer Wikidata for presentation while retaining both source records."""
    if film is not None:
        title = film.title
        year = film.release_date.year
        source = f"https://www.wikidata.org/wiki/{film.id}"
    else:
        assert movie is not None
        title = movie.title
        year = movie.release_year
        source = f"https://movielens.org/movies/{movie.movie_id}"

    if movie is not None:
        record_id = f"movielens:{movie.movie_id}"
    else:
        assert film is not None
        record_id = f"wikidata:{film.id}"
    score, votes = ratings.get(imdb_id, (None, None)) if imdb_id else (None, None)
    return UnifiedFilm(
        id=record_id,
        title=title,
        original_title=film.original_title if film is not None else None,
        release_year=year,
        languages=film.languages if film is not None else (),
        movie=movie,
        film=film,
        imdb_id=imdb_id,
        imdb_rating=score,
        imdb_votes=votes,
        source_url=source,
    )


def build_unified_catalog(
    movies: Iterable[Movie],
    films: Iterable[CatalogFilm],
    *,
    ratings_path: Path | None = IMDB_RATINGS_PATH,
) -> tuple[UnifiedFilm, ...]:
    """Merge by exact IMDb ID, pairing duplicates once and keeping extra rows."""
    movies = tuple(movies)
    films = tuple(films)
    movie_ids = _read_movielens_ids()
    film_ids = _read_wikidata_ids()
    known_ids = {movie_ids[movie.movie_id] for movie in movies if movie.movie_id in movie_ids}
    known_ids.update(film_ids[film.id] for film in films if film.id in film_ids)
    ratings = _read_imdb_ratings(ratings_path, known_ids)

    films_by_imdb: dict[str, deque[CatalogFilm]] = defaultdict(deque)
    for film in films:
        if film.id in film_ids:
            films_by_imdb[film_ids[film.id]].append(film)

    entries = []
    merged_ids = set()
    for movie in movies:
        imdb_id = movie_ids.get(movie.movie_id)
        matches = films_by_imdb.get(imdb_id) if imdb_id else None
        film = matches.popleft() if matches else None
        if film is not None:
            merged_ids.add(film.id)
        entries.append(_make_record(movie, film, imdb_id, ratings))
    entries.extend(
        _make_record(None, film, film_ids.get(film.id), ratings)
        for film in films
        if film.id not in merged_ids
    )
    return tuple(entries)


def film_score(film: UnifiedFilm, *, weighted: bool = False) -> float | None:
    """Average the available source scores on the MovieLens five-star scale."""
    scores = []
    if film.movie is not None:
        score = film.movie.average_rating
        if weighted and film.movie.weighted_average_rating is not None:
            score = film.movie.weighted_average_rating
        if score is not None:
            scores.append(score)
    if film.imdb_rating is not None:
        scores.append(film.imdb_rating / 2)
    return sum(scores) / len(scores) if scores else None


def score_sources(film: UnifiedFilm) -> str:
    """Identify which providers contributed to the combined score."""
    has_movielens = film.movie is not None and film.movie.average_rating is not None
    if film.imdb_rating is not None:
        return "MovieLens + IMDb" if has_movielens else "IMDb"
    return "MovieLens" if has_movielens else "None"


def ranking_catalog(films: tuple[UnifiedFilm, ...]) -> tuple[list[Movie], dict[int, UnifiedFilm]]:
    """Present the combined scores to the existing Top K algorithms."""
    last_movielens_id = max((film.movie.movie_id for film in films if film.movie), default=0)
    candidates = []
    sources = {}
    for film in films:
        movie = film.movie
        if movie is not None:
            rank_id = movie.movie_id
        else:
            assert film.film is not None
            rank_id = last_movielens_id + int(film.film.id[1:])
        sources[rank_id] = film
        candidates.append(
            Movie(
                movie_id=rank_id,
                title=film.title,
                genres=movie.genres if movie is not None else (),
                rating_count=max(movie.rating_count if movie is not None else 0, film.imdb_votes or 0),
                average_rating=film_score(film),
                weighted_average_rating=film_score(film, weighted=True),
                release_year=film.release_year,
                liked_count=movie.liked_count if movie is not None else 0,
                last_rating_date=movie.last_rating_date if movie is not None else None,
            )
        )
    return candidates, sources


def _matches_title(entry: UnifiedFilm, fragment: str) -> bool:
    """Check source titles and the existing MovieLens leading-article alias."""
    movie_title = entry.movie.title if entry.movie is not None else ""
    titles = (entry.title, entry.original_title or "", movie_title)
    if any(fragment in normalize_title(title) for title in titles):
        return True
    trailing = TRAILING_ARTICLE.fullmatch(movie_title)
    if trailing is None:
        return False
    title, article, suffix = trailing.groups()
    return fragment in normalize_title(f"{article} {title}{suffix or ''}")


def filter_unified_films(
    films: Iterable[UnifiedFilm],
    *,
    language: str | None = None,
    years: tuple[int, int] | None = None,
    query: str = "",
) -> list[UnifiedFilm]:
    """Filter by original language, inclusive release years and either title."""
    selected = language.strip().casefold() if language else ""
    languages = CHINESE_LANGUAGES if selected == LANGUAGE_GROUP.casefold() else {selected}
    query = query.strip()
    fragment = normalize_title(query)
    if query and not fragment:
        return []
    return [
        film for film in films
        if (not selected or any(name.casefold() in languages for name in film.languages))
        and (
            years is None
            or (film.release_year is not None and years[0] <= film.release_year <= years[1])
        )
        and (not fragment or _matches_title(film, fragment))
    ]
