"""Build the notice archive from a checkout of Crossref's Retraction Watch data."""

import argparse
import csv
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1] / "_site_theme"
SOURCE = "https://gitlab.com/crossref/retraction-watch-data"
BLACKLIGHT = "https://blacklight.science/posts/papers-report-rng-data/"
KINDS = {"Retraction": "retractions", "Expression of concern": "concerns"}
PAPERS = {"Research Article", "Clinical Study", "Meta-Analysis", "Review Article",
          "Case Report", "Conference Abstract/Paper", "Preprint"}
SKIP = {"EOC Lifted", "No Further Action", "Temporary Removal", "Retract and Replace",
        "Updated to Retraction", "Updated to Correction", "Updated to Expression of Concern",
        "Date of Article and/or Notice Unknown", "Duplication of Content through Error by Journal/Publisher"}
# Use issue descriptions, never an inference about who did what or about intent.
ISSUES = {
    "Data": {
        "Falsification/Fabrication of Data": "possible data fabrication or falsification",
        "Manipulation of Data": "data manipulation",
        "Duplication of Data": "duplicated data",
        "Unreliable Data": "unreliable data",
        "Original Data and/or Images not Provided and/or not Available": "missing source data or images",
        "Concerns/Issues about Data": "data integrity",
    },
    "Images": {
        "Falsification/Fabrication of Image": "possible image fabrication or falsification",
        "Manipulation of Images": "image manipulation",
        "Duplication of/in Image": "image duplication",
        "Unreliable Image": "unreliable images",
        "Concerns/Issues about Image": "image integrity",
    },
    "Results and methods": {
        "Falsification/Fabrication of Results": "possible fabrication or falsification of results",
        "Manipulation of Results": "manipulation of results",
        "Results Not Reproducible": "results that could not be reproduced",
        "Unreliable Results and/or Conclusions": "unreliable findings or conclusions",
        "Concerns/Issues about Methods": "research methods",
        "Concerns/Issues about Results and/or Conclusions": "validity of the findings",
    },
    "Peer review": {
        "Compromised Peer Review": "compromised peer review",
        "Concerns/Issues about Peer Review": "the review process",
    },
    "Plagiarism and duplication": {
        "Plagiarism of Data": "possible plagiarism of data",
        "Plagiarism of Image": "possible image plagiarism",
        "Plagiarism of Text": "possible text plagiarism",
        "Plagiarism of/in Article": "possible plagiarism",
        "Duplication of Text": "repeated text",
        "Duplication of/in Article": "duplicate publication or overlapping content",
        "Concerns/Issues about Referencing/Attributions": "citations or attribution",
    },
    "Paper mills": {"Paper Mill": "possible paper mill involvement"},
    "Authorship": {
        "False/Forged Authorship": "potentially false authorship",
        "False/Forged Affiliation": "potentially false affiliations",
        "Concerns/Issues about Authorship/Affiliation": "authorship or affiliations",
    },
    "Research ethics": {
        "Lack of IRB/IACUC Approval and/or Compliance": "ethics approval or compliance",
        "Informed/Patient Consent - None/Withdrawn": "missing or withdrawn consent",
        "Concerns/Issues about Human Subject Welfare": "participant welfare",
        "Concerns/Issues about Animal Welfare": "animal welfare",
        "Conflict of Interest": "conflicts of interest",
    },
}
REASONS = {key: (group, label) for group, values in ISSUES.items() for key, label in values.items()}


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
                or re.search(r"reinstat|retracted in error|retraction (?:was )?reversed", row["Notes"], re.I)):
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
                or not PAPERS.intersection(row["ArticleType"].split(";"))):
            continue
        try:
            published = parse_date(row["OriginalPaperDate"])
        except (ValueError, IndexError):
            continue
        title, venue = (" ".join(row[field].split()) for field in ("Title", "Journal"))
        issues = [label for reason, (_, label) in REASONS.items() if reason in reasons]
        if not issues or not title or not venue or published > rank[0]:
            continue
        entry = dict(id=rank[2], title=title, journal=venue, year=published.year, doi=key,
                     date=rank[0].isoformat(), notice=notice, issues=issues)
        if "Objections by Author(s)" in reasons:
            entry["objection"] = True
        report = report_url(row["URLS"])
        if report:
            entry["report"] = report
        groups[kind].append(entry)
    return groups


def flags(csv_rows, recipes, exclude):
    """Link to public calculations. Suppress annotated cases pending individual review."""
    for row in csv_rows:
        key = doi(row["paper_link"].removeprefix("https://doi.org/"))
        recipe = recipes.get(key)
        if not key or key in exclude or not recipe or row["note"].strip():
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", recipe) or recipe.startswith("."):
            raise ValueError(f"Invalid recipe for {key}")
        # Only extract bibliographic locators, never copy a report's narrative.
        locations = re.findall(r"\b(?:Supplementary |Extended Data )?(?:Fig(?:ure)?s?[.]?|Tables?) +S?\d+[a-zA-Z]?\b",
                               row["summary"], flags=re.I)
        locations = list(dict.fromkeys(re.sub(r"(Figure|Table|Fig)s ", r"\1 ", text)
                                      for text in locations))[:3]
        topics = [kind for kind in ("Figures", "Tables")
                  if any(kind[:3].lower() in text.lower() for text in locations)]
        yield dict(title=row["title"], journal=row["journal"], year=int(row["year"]), doi=key,
                   date="2026-12-10", issues=topics or ["Other data"], locations=locations,
                   analysis=BLACKLIGHT + "recipes/" + recipe + "/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help=SOURCE)
    parser.add_argument("blacklight", type=Path, help="Directory containing the Blacklight report HTML and CSV")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = args.checkout / "retraction_watch.csv"
    readme = (args.checkout / "README.md").read_text(encoding="utf-8")
    cutoff = date.fromisoformat(re.search(r"generated on (\d{4}-\d\d-\d\d)", readme)[1])
    with source.open(encoding="utf-8-sig", newline="") as handle:
        groups = select(csv.DictReader(handle), cutoff)
    if not all(groups.values()):
        raise ValueError("Incomplete source, refusing to replace the archive")
    meta = dict(source=SOURCE, snapshot=cutoff.isoformat(), sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                categories={group: list(values.values()) for group, values in ISSUES.items()}, feeds={})
    curated = json.loads((ROOT / "data/wall.json").read_text(encoding="utf-8"))["cases"]
    covered = {"https://doi.org/" + record["doi"] for rows in groups.values() for record in rows}
    meta["overlap"] = sorted(record["slug"] for record in curated if record["original"].lower() in covered)
    index = args.blacklight / "black.html"
    table = args.blacklight / "black.csv"
    recipes = json.loads(index.read_text(encoding="utf-8").split("const RECIPE_REPORTS = ", 1)[1].split(";", 1)[0])
    exclude = {row["original"].lower().removeprefix("https://doi.org/") for row in curated}
    with source.open(encoding="utf-8-sig", newline="") as handle:
        exclude.update(doi(row["OriginalPaperDOI"]) for row in csv.DictReader(handle))
    with table.open(encoding="utf-8-sig", newline="") as handle:
        groups["flags"] = list(flags(csv.DictReader(handle), {k.lower(): v for k, v in recipes.items()}, exclude))
    if not groups["flags"]:
        raise ValueError("No public analyses found")
    meta["blacklight"] = dict(source=BLACKLIGHT, published="2026-12-10",
                              sha256=hashlib.sha256(table.read_bytes()).hexdigest())
    files = {}
    for kind, items in groups.items():
        url = f"/wall-data/{kind}.json"
        meta["feeds"][kind] = dict(count=len(items), url=url)
        files[ROOT / "static" / url.lstrip("/")] = "[\n" + ",\n".join(
            json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in items) + "\n]\n"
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
