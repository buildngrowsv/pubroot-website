"""Generate a review queue of 1,000 summaries of externally published articles.

This offline operation never submits a journal paper or changes publication state.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import argparse
import re

if __package__:
    from .research_directory_gate import PIN, ROOT, audit, editorial_notes, encode, fingerprint, read_json, write
else:
    from research_directory_gate import PIN, ROOT, audit, editorial_notes, encode, fingerprint, read_json, write


def priority(row):
    # Defer formula-heavy or very short records so their typesetting and source
    # can be checked separately. Within each group, show recent work first.
    needs_review = (re.search(r"[\\^_{}<>�]|(?:\b\w\s+){3,}", row["title"]) is not None
                    or len(row["summary"].split()) < 18)
    return (needs_review, -int(row["published"].replace("-", "")), row["doi"])


def slate(index, report, count=1000):
    if not report["passed"] or count <= 0:
        raise ValueError("Publication checks must pass before selection")
    rows = [row for row in index["items"]
            if row["kind"] == "Journal article" and row["summary_kind"] == "editorial"
            and row["doi"] not in report["excluded_rows"]]
    if (len(rows) < count or len(rows) != report["eligible_doi_drafts"]
            or len({row["doi"] for row in rows}) != len(rows)):
        raise ValueError("Incomplete or duplicate publication queue")
    rows.sort(key=priority)
    selected = rows[:count]
    return {
        "stage": "local editorial review",
        "scope": "Summaries of journal articles published elsewhere. All publication dates and bylines refer to the original source.",
        "index_date": report["index_date"],
        "directory_sha256": fingerprint(index),
        "count": count,
        "by_journal": dict(Counter(row["organization"] for row in selected)),
        "queue": [{**{key: row[key] for key in (
            "slug", "title", "authors", "organization", "published", "topic", "summary",
            "doi", "source_url", "license", "license_url")},
            "metadata_url": row["verification"]["evidence_url"],
            "lean_status": row["verification"]["status"],
        } for row in selected],
        "reserve_dois": [row["doi"] for row in rows[count:]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    index = read_json(ROOT / "_site_theme/static/research-index.json")
    if index != read_json(ROOT / "_site_theme/data/research.json"):
        raise ValueError("Site data differs from the public index")
    report = audit(index, read_json(ROOT / "research/journals.json"), read_json(PIN), editorial_notes(ROOT))
    result = slate(index, report)
    write(args.output, encode(result))
    print(f"{result['count']} selected, {len(result['reserve_dois'])} reserve, {result['by_journal']}")


if __name__ == "__main__":
    main()
