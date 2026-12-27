"""Check externally published journal references before a directory release.

Run offline by default. --pin checks the same API pages against the stored
records and writes only source identities, eligibility flags and hashes.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
import unicodedata

if __package__:
    from .research_directory_journals import AUTHOR_CORRECTIONS, WITHHELD, NON_RESEARCH
    from .research_directory import ROOT, collect, editorial_notes, public_items, read_json, write, encode
    from .research_directory_journals import DOI, WORK_ID, UNSUITABLE, JOURNALS, normalized, pages, plain, abstract_text
else:
    from research_directory_journals import AUTHOR_CORRECTIONS, WITHHELD, NON_RESEARCH
    from research_directory import ROOT, collect, editorial_notes, public_items, read_json, write, encode
    from research_directory_journals import DOI, WORK_ID, UNSUITABLE, JOURNALS, normalized, pages, plain, abstract_text

PIN = ROOT / "research/journal-provenance.json"
MINIMUM = 1000



def fingerprint(row):
    payload = json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def pin_sources(snapshot):
    """Bind each row to its source page, including the original retraction field."""
    originals = {row["doi"]: row for row in snapshot["records"]}
    pinned = {}
    observed = []
    for number, (issn, url, digest, works) in enumerate(pages()):
        page = snapshot["page_sources"][number]
        if url != page["url"]:
            raise ValueError(f"Unexpected source page: {url}")
        observed.append({"url": url, "sha256": digest, "count": len(works)})
        for work in works:
            doi = (work.get("doi") or "").removeprefix("https://doi.org/").lower()
            if doi not in originals:
                continue
            row, reason = normalized(work, issn, snapshot["indexed"])
            if row and originals[doi]["source_excerpt"] in abstract_text(work):
                row["source_excerpt"] = originals[doi]["source_excerpt"]
            if reason or row != originals[doi] or doi in pinned:
                raise ValueError(f"Source metadata drift: {doi}")
            if work.get("is_retracted") is not False:
                raise ValueError(f"Missing explicit retraction status for {doi}")
            location = work["primary_location"]
            pinned[doi] = {
                "page": number, "issn": issn, "record_sha256": fingerprint(row),
                "is_retracted": work["is_retracted"], "type": work["type"],
                "license": location["license"], "version": location["version"],
            }
    if pinned.keys() != originals.keys():
        raise ValueError("Incomplete source coverage")
    return {"version": 1, "pages_sha256": fingerprint(snapshot["page_sources"]),
            "observed_pages": observed, "records": pinned}


def normalized_title(title):
    return " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", title).casefold()))


def near_duplicates(rows):
    """Find related or repeated titles without merging distinct works."""
    groups = defaultdict(list)
    pairs = []
    for row in rows:
        title = normalized_title(row["title"])
        key = title[:18]
        for other_title, other_doi in groups[key]:
            similarity = SequenceMatcher(None, title, other_title).ratio()
            if similarity >= .90 or title.startswith(other_title + " ") or other_title.startswith(title + " "):
                pairs.append([other_doi, row["doi"]])
        groups[key].append((title, row["doi"]))
    return pairs


def candidate_problems(item, source, pin, indexed):
    problems = []
    doi = item["doi"]
    if not DOI.fullmatch(doi) or not WORK_ID.fullmatch(source["openalex"]):
        problems.append("invalid identity")
    if (pin["record_sha256"] != fingerprint(source) or pin["type"] != "article"
            or pin["is_retracted"] is not False or pin["version"] != "publishedVersion"):
        problems.append("changed or ineligible original")
    journal, prefix, _ = JOURNALS[pin["issn"]]
    if (not doi.startswith(prefix) or item["organization"] != journal or source["journal"] != journal
            or item["source_url"] != "https://doi.org/" + doi
            or item["verification"]["evidence_url"] != source["openalex"]
            or item["source_title"] != source["title"] or item["title"] != plain(source["title"])):
        problems.append("source mismatch")
    expected_authors = source["authors"]
    if doi in AUTHOR_CORRECTIONS:
        original, expected_authors, credit = AUTHOR_CORRECTIONS[doi]
        if original != source["authors"] or item.get("author_source") != credit:
            problems.append("author correction mismatch")
    if (item["authors"] != expected_authors or not item["authors"] or
            not all(name.strip() for name in item["authors"])):
        problems.append("missing or changed author credit")
    if (pin["license"] != "cc-by" or source["license"] != "cc-by" or
            item["license"] not in ("CC BY", "CC BY 4.0") or
            item["license_url"] != ("https://creativecommons.org/licenses/by/4.0/"
                                    if item["license"] == "CC BY 4.0" else "")):
        problems.append("license mismatch")
    if (item["published"] != source["published"] or date.fromisoformat(item["published"]) > indexed
            or item["discovered_at"] != indexed.isoformat()
            or item["volume"] != source["volume"] or item["issue"] != source["issue"]):
        problems.append("date or issue mismatch")
    if (item["verification"]["status"] != "not_checked" or item["proof_url"] or
            item["verification"]["receipt_url"] or item["source_type"] != "paper"):
        problems.append("unsubstantiated verification")
    if doi in WITHHELD or UNSUITABLE.search(" ".join([item["title"], item["summary"], *source["keywords"]])):
        problems.append("out of scope")
    if NON_RESEARCH.search(item["title"]):
        problems.append("non-research item")
    return problems


def audit(index, snapshot, provenance, notes):
    if index.get("version") != 1 or snapshot["version"] != 1 or provenance["version"] != 1:
        raise ValueError("Unsupported schema")
    if provenance["pages_sha256"] != fingerprint(snapshot["page_sources"]):
        raise ValueError("Provenance page list changed")
    sources = {row["doi"]: row for row in snapshot["records"]}
    pins = provenance["records"]
    if len(sources) != len(snapshot["records"]) or pins.keys() != sources.keys():
        raise ValueError("Duplicate or missing source rows")
    if len({row["openalex"] for row in sources.values()}) != len(sources):
        raise ValueError("Duplicate OpenAlex identities")
    indexed = date.fromisoformat(snapshot["indexed"])
    drafts = []
    issues = {}
    counts = Counter()
    seen = set()
    titles = set()
    summaries = set()
    for item in index["items"]:
        if item["kind"] != "Journal article":
            counts["other_directory_records"] += 1
            continue
        doi = item["doi"]
        if doi in seen:
            raise ValueError(f"Duplicate DOI: {doi}")
        seen.add(doi)
        source = sources[doi]
        pin = pins[doi]
        if not 0 <= pin["page"] < len(provenance["observed_pages"]):
            raise ValueError(f"Invalid page index for {doi}")
        observed = provenance["observed_pages"][pin["page"]]
        if observed["url"] != snapshot["page_sources"][pin["page"]]["url"]:
            raise ValueError(f"Unexpected page for {doi}")
        problems = candidate_problems(item, source, pin, indexed)
        key = normalized_title(item["title"])
        if key in titles:
            raise ValueError(f"Duplicate title: {doi}")
        titles.add(key)
        kind = item["summary_kind"]
        if kind not in ("editorial", "metadata", "excerpt"):
            raise ValueError(f"Unrecognized editorial scope: {doi}")
        if kind == "editorial":
            summary = item["summary"].strip()
            if (summary != notes.get(doi) or len(summary) < 65 or len(summary.split()) < 10
                    or item["source_excerpt"] or normalized_title(summary) == key):
                problems.append("missing or thin original summary")
            if summary in summaries:
                raise ValueError(f"Duplicate editorial summary: {doi}")
            summaries.add(summary)
        elif item["summary"] or doi in notes:
            problems.append("incorrect editorial scope")
        if problems:
            issues[doi] = problems
        elif kind == "editorial":
            drafts.append(item)
        else:
            counts[kind] += 1
    if notes.keys() - seen:
        raise ValueError("Editorial records missing from the directory")
    pairs = near_duplicates(drafts)
    return {
        "index_date": indexed.isoformat(),
        "source_rows": len(sources),
        "withheld_before_indexing": sorted(sources.keys() - seen),
        "eligible_doi_drafts": len(drafts),
        "minimum": MINIMUM,
        "by_journal": dict(Counter(row["organization"] for row in drafts)),
        "other_rows": dict(counts),
        "excluded_rows": issues,
        "near_duplicate_titles_for_review": pairs,
        "journal_publications_by_pubroot": 0,
        "scope": "Externally published articles indexed as directory drafts. Pubroot journal publication is a separate process.",
        "passed": len(drafts) >= MINIMUM,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pin", action="store_true", help="Confirm upstream snapshot and create local provenance")
    parser.add_argument("--report", type=Path, help="Save the audit JSON to a separate file")
    args = parser.parse_args()
    snapshot = read_json(ROOT / "research/journals.json")
    if args.pin:
        write(PIN, encode(pin_sources(snapshot)))
    items, _ = collect(ROOT, read_json(ROOT / "research/sources.json"), read_json(ROOT / "research/snapshot.json"))
    result = audit({"version": 1, "items": items}, snapshot, read_json(PIN), editorial_notes(ROOT))
    selected = public_items(ROOT, items)
    published = {"version": 1, "items": selected}
    if published != read_json(ROOT / "_site_theme/static/research-index.json") or published != read_json(
            ROOT / "_site_theme/data/research.json"):
        raise ValueError("Generated public directory differs from the approved selection")
    approved = {row["doi"] for row in selected if row["kind"] == "Journal article"}
    if approved & result["excluded_rows"].keys():
        raise ValueError("An approved DOI failed the source audit")
    result["conference_briefs"] = sum(row["kind"] == "Conference paper" for row in selected)
    result["external_declarations"] = sum(row["source_type"] != "pubroot" and
                                          row["verification"]["status"] == "pubroot_checked" for row in selected)
    result["approved_briefs"] = len(approved)
    result["reserve_drafts"] = result["eligible_doi_drafts"] - len(approved)
    if args.report:
        write(args.report, encode(result))
    print(encode(result).decode())
    if not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
