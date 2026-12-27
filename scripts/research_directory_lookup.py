"""Inspect selected original records in memory for editorial review.

Usage: python3 scripts/research_directory_lookup.py 10.5070/c61055360
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time
from urllib.robotparser import RobotFileParser

from research_directory_journals import AGENT, HOST, SNAPSHOT, UNSUITABLE, abstract_text, fetch


def lookup(dois):
    snapshot = json.loads(SNAPSHOT.read_text())
    selected = {row["doi"]: row for row in snapshot["records"] if row["doi"] in dois}
    if set(selected) != dois:
        raise ValueError("Unknown or excluded DOI")
    rules = RobotFileParser()
    rules.parse(fetch(HOST + "/robots.txt").decode().splitlines())
    pending = set(selected)
    for page in snapshot["page_sources"]:
        url = page["url"]
        if not pending:
            break
        if not url.startswith(HOST + "/works?") or not rules.can_fetch(AGENT, url):
            raise ValueError("Unapproved metadata URL")
        time.sleep(max(2, rules.crawl_delay(AGENT) or 0))
        for record in json.loads(fetch(url))["results"]:
            doi = (record.get("doi") or "").removeprefix("https://doi.org/").lower()
            if doi in pending:
                source = selected[doi]
                if record["id"] != source["openalex"] or record["primary_location"]["license"] != "cc-by":
                    raise ValueError("Source changed")
                abstract = abstract_text(record)
                if hashlib.sha256(abstract.encode()).hexdigest() != source["abstract_sha256"]:
                    raise ValueError(f"Abstract has changed for {doi}")
                if UNSUITABLE.search(abstract):
                    raise ValueError(f"Out-of-scope source {doi}")
                yield doi, {"title": source["title"], "abstract": abstract, "journal": source["journal"]}
                pending.remove(doi)
    if pending:
        raise ValueError("Missing source records")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("doi", nargs="*")
    parser.add_argument("--local-review-cache", type=Path)
    args = parser.parse_args()
    if args.local_review_cache:
        destination = args.local_review_cache.resolve()
        if SNAPSHOT.parents[1] in destination.parents:
            parser.error("The review cache must be outside the repository.")
        if args.doi:
            parser.error("Select a cache or individual DOIs.")
        records = json.loads(SNAPSHOT.read_text())["records"]
        reviewed = dict(lookup({row["doi"] for row in records}))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False, mode="w", encoding="utf-8") as out:
            json.dump(reviewed, out, ensure_ascii=False)
        Path(out.name).replace(destination)
        print(f"Saved {len(reviewed)} selected abstracts to the local review cache.")
    else:
        if not args.doi:
            parser.error("Provide one or more DOIs.")
        for doi, source in lookup(set(args.doi)):
            print(doi, source["title"], "https://doi.org/" + doi, source["abstract"], sep="\n")
