"""Rebuild the frozen film sample from Wikidata's CC0 structured statements.

Run with Python 3 from any directory. Requires internet access only for refresh.
The snapshot includes films with at least ten Wikimedia sitelinks, an English
display label, a named original language, and an exact release day. It is a
sample of cataloged films, not an exhaustive list of releases.
"""

import json
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


START = date(2019, 1, 1)
AS_OF = date(2026, 12, 11)
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "recent_movies.json"
ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "SI507FilmCatalog/1.0 (https://github.com/zhongguohe/507_Final_Project)"


def query(sparql):
    """Read one bounded SPARQL result, pacing calls and respecting rate limits."""
    url = ENDPOINT + "?" + urlencode({"query": sparql, "format": "json"})
    request = Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        time.sleep(1)
        try:
            with urlopen(request, timeout=75) as response:
                return json.load(response)["results"]["bindings"]
        except HTTPError as error:
            if error.code not in (429, 502, 503, 504) or attempt == 2:
                raise
            time.sleep(int(error.headers.get("Retry-After", 5 * (attempt + 1))))


def candidate_ids(year, classes="wd:Q11424 wd:Q202866 wd:Q24869 wd:Q93204"):
    """Find films, animated films, feature films and documentaries by release year."""
    rows = query(f"""
        SELECT DISTINCT ?film WHERE {{
            ?film wdt:P577 ?release . hint:Prior hint:rangeSafe true .
            FILTER(?release >= "{year}-01-01T00:00:00Z"^^xsd:dateTime &&
                   ?release < "{year + 1}-01-01T00:00:00Z"^^xsd:dateTime)
            VALUES ?type {{ {classes} }}
            ?film wdt:P31 ?type ; wdt:P364 ?language ; wikibase:sitelinks ?links .
            FILTER(?links >= 10)
        }}
    """)
    return {row["film"]["value"].rsplit("/", 1)[1] for row in rows}


def fetch_details(ids):
    """Read titles, original languages, and non-deprecated release statements."""
    values = " ".join(f"wd:{film_id}" for film_id in ids)
    return query("""
        SELECT DISTINCT ?film ?title ?field ?value WHERE {
            VALUES ?film { """ + values + """ }
            ?film rdfs:label ?title . FILTER(LANG(?title) = "en")
            {
                ?film p:P577 ?statement . ?statement psv:P577 ?node .
                FILTER NOT EXISTS { ?statement wikibase:rank wikibase:DeprecatedRank }
                ?node wikibase:timeValue ?value ; wikibase:timePrecision ?precision .
                BIND(IF(?precision >= 11, "day", "approximate") AS ?field)
            } UNION {
                ?film wdt:P364 ?language . ?language rdfs:label ?value .
                FILTER(LANG(?value) = "en") BIND("language" AS ?field)
            } UNION {
                ?film wdt:P1476 ?value . BIND("original" AS ?field)
            }
        }
    """)


def build_records(rows):
    """Keep the earliest known exact day and avoid misdating older re-releases."""
    titles = {}
    facts = defaultdict(lambda: defaultdict(set))
    for row in rows:
        film_id = row["film"]["value"].rsplit("/", 1)[1]
        titles[film_id] = row["title"]["value"]
        facts[film_id][row["field"]["value"]].add(row["value"]["value"])
    for film_id, fields in facts.items():
        if not fields["day"] or not fields["language"]:
            continue
        release = date.fromisoformat(min(fields["day"])[:10])
        if not START <= release <= AS_OF:
            continue
        if any(int(value[:4]) < release.year for value in fields["approximate"]):
            continue
        title = titles[film_id]
        # Some items list both an English and a local-language P1476 title.
        originals = sorted(fields["original"], key=lambda text: (text == title, text))
        yield {
            "id": film_id,
            "title": title,
            "original_title": originals[0] if originals else None,
            "release_date": release.isoformat(),
            "languages": sorted(fields["language"]),
        }


def main():
    ids = set()
    for year in range(START.year, AS_OF.year + 1):
        ids.update(candidate_ids(year))
    ids = sorted(ids)
    records = []
    for offset in range(0, len(ids), 100):
        records.extend(build_records(fetch_details(ids[offset:offset + 100])))
    if not records:
        raise RuntimeError("Wikidata returned no qualifying films")
    records.sort(key=lambda film: (film["release_date"], film["id"]))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(".tmp")
    temporary.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(OUTPUT)
    print(f"Wrote {len(records):,} films to {OUTPUT.name}")


if __name__ == "__main__":
    main()
