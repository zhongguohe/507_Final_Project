"""Read official Wikidata P345 title identifiers for the bundled film catalog.

Run after refresh_recent_movies.py. Only unambiguous, one-to-one identifiers
are emitted. A film with no such identifier remains available in the catalog.
"""

import json
import re
from collections import Counter, defaultdict

from refresh_recent_movies import OUTPUT, query


def title_ids(films):
    """Return QID-to-title-ID pairs without guessing IDs from similar titles."""
    matches = defaultdict(set)
    for offset in range(0, len(films), 150):
        values = " ".join("wd:" + film["id"] for film in films[offset:offset + 150])
        rows = query("""
            SELECT DISTINCT ?film ?imdb WHERE {
                VALUES ?film { """ + values + """ }
                ?film wdt:P345 ?imdb .
            }
        """)
        for row in rows:
            film_id = row["film"]["value"].rsplit("/", 1)[1]
            imdb_id = row["imdb"]["value"]
            if re.fullmatch(r"tt[0-9]{7,}", imdb_id):
                matches[film_id].add(imdb_id)

    use_counts = Counter(imdb for ids in matches.values() for imdb in ids)
    return {
        film_id: imdb
        for film_id, ids in matches.items() if len(ids) == 1
        for imdb in ids if use_counts[imdb] == 1
    }


def main():
    films = json.loads(OUTPUT.read_text(encoding="utf-8"))
    mappings = title_ids(films)
    if not mappings:
        raise RuntimeError("Wikidata returned no usable title identifiers")
    destination = OUTPUT.with_name("wikidata_title_ids.json")
    temporary = destination.with_suffix(".tmp")
    temporary.write_text(json.dumps(mappings, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(destination)
    print(f"Wrote {len(mappings):,} verified title IDs for {len(films):,} films")


if __name__ == "__main__":
    main()
