"""Select specific allegations and findings from a checkout of Crossref's Retraction Watch data."""

import argparse
import csv
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

if __package__:
    from . import wall_summaries
else:
    import wall_summaries

ROOT = Path(__file__).resolve().parents[1] / "_site_theme"
SOURCE = "https://gitlab.com/crossref/retraction-watch-data"
KINDS = {"Retraction": "retractions", "Expression of concern": "concerns"}
PAPERS = {"Research Article", "Clinical Study", "Meta-Analysis", "Review Article",
          "Case Report", "Conference Abstract/Paper", "Preprint"}
SKIP = {"EOC Lifted", "No Further Action", "Temporary Removal", "Retract and Replace",
        "Updated to Retraction", "Updated to Correction", "Updated to Expression of Concern",
        "Date of Article and/or Notice Unknown", "Duplication of Content through Error by Journal/Publisher",
        "Doing the Right Thing", "Notice - Lack of", "Notice - Limited or No Information",
        "Notice - Unable to Access via current resources"}
# Exact Retraction Watch reasons only. A notice type, investigation, unreliable
# result, duplication or generic concern by itself never qualifies a paper.
ISSUES = {
    "peer-review": {
        "Compromised Peer Review": "compromised peer review",
        "Rogue Editor": "subverted editorial oversight",
        "Taken via Peer Review": "stolen peer-review material",
    },
    "falsification": {
        "Falsification/Fabrication of Data": "data fabrication or falsification",
        "Falsification/Fabrication of Image": "image fabrication or falsification",
        "Falsification/Fabrication of Results": "fabrication or falsification of results",
    },
    "manipulation": {
        "Manipulation of Data": "data manipulation",
        "Manipulation of Images": "image manipulation",
        "Manipulation of Results": "manipulation of results",
    },
    "plagiarism": {
        "Plagiarism of Data": "data plagiarism",
        "Plagiarism of Image": "image plagiarism",
        "Plagiarism of Text": "text plagiarism",
        "Plagiarism of/in Article": "plagiarism in the article",
    },
    "forgery": {
        "False/Forged Authorship": "false or forged authorship",
        "False/Forged Affiliation": "a false or forged affiliation",
    },
    "paper-mills": {"Paper Mill": "paper mill involvement"},
}
REASONS = {key: label for values in ISSUES.values() for key, label in values.items()}
# Context can explain a qualifying record but can never qualify one on its own.
CONTEXT = {
    "Duplication of/in Image": "duplicated images",
    "Duplication of Data": "duplicated data",
    "Original Data and/or Images not Provided and/or not Available": "unavailable source data or images",
    "Concerns/Issues about Referencing/Attributions": "questions about citations or attribution",
    "Concerns/Issues about Authorship/Affiliation": "questions about authorship or affiliations",
    "Conflict of Interest": "undisclosed conflicts of interest",
    "Computer-Aided Content or Computer-Generated Content": "computer-generated or AI-assisted content",
}
CLEARED = re.compile(
    r"reinstat|retracted in error|retraction (?:was )?reversed|no (?:evidence of )?misconduct|exonerat|unfounded",
    re.I,
)


def doi(value):
    value = value.strip().lower()
    return value if re.fullmatch(r"10\.\d{4,9}/[-._;()/:a-z0-9+]+", value) else ""


def parse_date(value):
    return datetime.strptime(value.split()[0], "%m/%d/%Y").date()


def report_url(value):
    for url in value.strip().split(";"):
        url = url.strip()
        parsed = urlsplit(url)
        if (parsed.netloc == "retractionwatch.com" and parsed.scheme in ("http", "https")
                and re.fullmatch(r"/\d{4}/\d\d/\d\d/[a-zA-Z0-9%_-]+/?", parsed.path)):
            return "https://retractionwatch.com" + parsed.path
    return ""


def select(rows, cutoff):
    # Resolve every history *before* checking a notice's eligibility. Otherwise
    # a missing DOI on a replacement can cause an obsolete accusation to reappear.
    latest, exclude = {}, set()
    for row in rows:
        key = doi(row["OriginalPaperDOI"])
        if not key:
            continue
        if (row["RetractionNature"] == "Reinstatement" or "EOC Lifted" in row["Reason"]
                or CLEARED.search(row["Notes"])):
            exclude.add(key)
            continue
        try:
            when = parse_date(row["RetractionDate"])
        except (ValueError, IndexError):
            exclude.add(key)
            continue
        if when > cutoff:
            exclude.add(key)
            continue
        # Corrections take precedence on a tie, then retractions, then concerns.
        priority = {"Expression of concern": 0, "Retraction": 1}.get(row["RetractionNature"], 2)
        rank = (when, priority, int(row["Record ID"]))
        if key not in latest or rank > latest[key][0]:
            latest[key] = rank, row

    groups = {name: [] for name in KINDS.values()}
    for key, (rank, row) in sorted(latest.items(), key=lambda item: item[1][0], reverse=True):
        kind = KINDS.get(row["RetractionNature"])
        reasons = set(row["Reason"].split(";"))
        notice = doi(row["RetractionDOI"])
        if (key in exclude or not kind or not notice or notice == key or reasons & SKIP
                or any(reason.startswith("Error ") for reason in reasons)
                or not PAPERS.intersection(row["ArticleType"].split(";"))):
            continue
        try:
            published = parse_date(row["OriginalPaperDate"])
        except (ValueError, IndexError):
            continue
        title, venue = (" ".join(row[field].split()) for field in ("Title", "Journal"))
        issues = [label for reason, label in REASONS.items() if reason in reasons]
        if not issues or not title or not venue or published > rank[0]:
            continue
        entry = dict(id=rank[2], title=title, journal=venue, year=published.year, doi=key,
                     date=rank[0].isoformat(), notice=notice, issues=issues)
        context = [label for reason, label in CONTEXT.items() if reason in reasons]
        if context:
            entry["context"] = context
        if "Objections by Author(s)" in reasons:
            entry["objection"] = True
        report = report_url(row["URLS"])
        if report:
            entry["report"] = report
        discussion = re.fullmatch(r"see also: (https://pubpeer[.]com/publications/[a-f0-9]{30})/?;?",
                                  row["Notes"].strip(), re.I)
        if discussion:
            entry["discussion"] = discussion[1]
        wall_summaries.describe(entry, reasons)
        groups[kind].append(entry)
    return groups


def catalog(groups, curated):
    """Count each paper once per offense, including case files with a journal notice."""
    by_paper = {}
    for items in groups.values():
        for record in items:
            key = "https://doi.org/" + record["doi"]
            by_paper[key] = {group for group, labels in ISSUES.items()
                             if set(labels.values()).intersection(record["issues"])}
    overlap = []
    for case in curated:
        key = case["original"].lower()
        if key in by_paper:
            overlap.append(case["slug"])
        by_paper.setdefault(key, set()).add(case["category"])
    counts = {key: sum(key in topics for topics in by_paper.values()) for key in ISSUES}
    return dict(total=len(by_paper), counts=counts, overlap=sorted(overlap))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help=SOURCE)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = args.checkout / "retraction_watch.csv"
    readme = (args.checkout / "README.md").read_text(encoding="utf-8")
    cutoff = date.fromisoformat(re.search(r"generated on (\d{4}-\d\d-\d\d)", readme)[1])
    with source.open(encoding="utf-8-sig", newline="") as handle:
        groups = select(csv.DictReader(handle), cutoff)
    if not all(groups.values()):
        raise ValueError("Incomplete source, refusing to replace the archive")
    wall_summaries.add_details(groups)
    meta = dict(source=SOURCE, snapshot=cutoff.isoformat(), sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                categories={group: list(values.values()) for group, values in ISSUES.items()}, feeds={})
    wall = json.loads((ROOT / "data/wall.json").read_text(encoding="utf-8"))
    if wall["categories"].keys() != ISSUES.keys():
        raise ValueError("Wall and importer categories must agree")
    meta.update(catalog(groups, wall["cases"]))
    files = {}
    for kind, items in groups.items():
        url = f"/wall-data/{kind}.json"
        path = ROOT / "static" / url.lstrip("/")
        files[path] = "[\n" + ",\n".join(
            json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in items) + "\n]\n"
        digest = hashlib.sha256(files[path].encode()).hexdigest()
        meta["feeds"][kind] = dict(count=len(items), url=url, sha256=digest)
    files[ROOT / "data/wall_notices.json"] = json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
    for path, data in files.items():
        if args.check:
            if path.read_text(encoding="utf-8") != data:
                raise ValueError(f"Archive is out of date: {path}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data, encoding="utf-8")
    print(meta["snapshot"], meta["feeds"])


if __name__ == "__main__":
    main()
