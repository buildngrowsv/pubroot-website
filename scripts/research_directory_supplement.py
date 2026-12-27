"""Discover SoCG geometry papers and recheck approved metadata without storing source text."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.request import Request, build_opener
from urllib.robotparser import RobotFileParser

if __package__:
    from .research_directory_journals import AGENT, NON_RESEARCH, UNSUITABLE, WORK_ID, NoRedirect
else:
    from research_directory_journals import AGENT, NON_RESEARCH, UNSUITABLE, WORK_ID, NoRedirect

ROOT = Path(__file__).resolve().parents[1]
FOLDER = Path("research/supplement")
SNAPSHOT = FOLDER / "socg-2025.json"
NOTES = FOLDER / "socg-2025-briefs.json"
DROPS = "https://drops.dagstuhl.de"
OPENALEX = "https://api.openalex.org"
VOLUME = DROPS + "/entities/volume/LIPIcs-volume-332"
PAPER = DROPS + "/entities/document/"
DOI = re.compile(r"10\.4230/LIPIcs\.SoCG\.2025\.[1-9]\d?")
VENUE = "41st International Symposium on Computational Geometry (SoCG 2025)"
PUBLISHER = "Schloss Dagstuhl – Leibniz-Zentrum für Informatik"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
NOTICE = re.compile(r"\b(?:withdraw\w*|retract\w*|erratum|corrigendum|expression of concern)\b", re.I)
MAX_PAPERS = 10


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(row):
    return sha256(json.dumps(row, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def title_key(title):
    return re.sub(r"[\W_]+", "", title.casefold())


class Crawler:
    """Only the volume, its selected landing pages and their OpenAlex work records."""

    def __init__(self):
        self.opener = build_opener(NoRedirect())
        self.rules = {}
        self.requests = 0

    def fetch(self, url, delay=1):
        require(self.requests < 3 + 2 * MAX_PAPERS, "Request budget exhausted")
        if self.requests:
            time.sleep(max(1, delay))
        self.requests += 1
        with self.opener.open(Request(url, headers={"User-Agent": AGENT}), timeout=20) as response:
            require(response.headers.get("X-RateLimit-Remaining") != "0", "Rate limit exhausted")
            data = response.read(4 * 1024 * 1024 + 1)
        require(len(data) <= 4 * 1024 * 1024, f"Response too large: {url}")
        return data.decode("utf-8")

    def get(self, host, url):
        require(host in (DROPS, OPENALEX) and url.startswith(host + "/"), "Unexpected host")
        if host not in self.rules:
            rules = RobotFileParser()
            rules.parse(self.fetch(host + "/robots.txt").splitlines())
            self.rules[host] = rules
        rules = self.rules[host]
        require(rules.can_fetch(AGENT, url), f"robots.txt disallows {url}")
        delay = rules.crawl_delay(AGENT) or 0
        rate = rules.request_rate(AGENT)
        if rate:
            delay = max(delay, rate.seconds / rate.requests)
        return self.fetch(url, delay)


class Metadata(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.fields = {}
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            attributes = dict(attrs)
            name = attributes.get("name", "")
            if name.startswith(("DC.", "citation_")):
                self.fields.setdefault(name, []).append(attributes.get("content", ""))

    def one(self, name):
        values = self.fields.get(name, [])
        require(len(values) == 1 and values[0], f"Missing or ambiguous {name}")
        return values[0]


def discover(page):
    """List candidates for review. Links from the page never drive requests."""
    pattern = re.compile(r'<a href="' + re.escape(PAPER) + r'(' + DOI.pattern + r')">\s*([^<]+?)\s*</a>')
    pairs = pattern.findall(page)
    require(len(pairs) == 85 and len(dict(pairs)) == 85, "Incomplete or duplicate volume listing")
    return {doi: title for doi, title in pairs if not (UNSUITABLE.search(title) or NON_RESEARCH.search(title))}


def publisher_record(doi, title, page):
    require(DOI.fullmatch(doi) and not NOTICE.search(page), f"Invalid or flagged source: {doi}")
    meta = Metadata(page)
    for key, expected in {
        "DC.Title": title, "citation_title": title, "citation_doi": doi,
        "citation_abstract_html_url": PAPER + doi, "DC.Source": VENUE, "DC.Source.URI": VOLUME,
        "DC.Publisher": PUBLISHER, "DC.Type": "InProceedings", "DC.Language": "en",
        "DC.Rights": LICENSE + "legalcode",
    }.items():
        require(meta.one(key) == expected, f"{doi}: unexpected {key}")
    names = meta.fields.get("DC.Creator.PersonalName", [])
    require(names and names == meta.fields.get("citation_author"), f"Author mismatch: {doi}")
    authors = []
    for name in names:
        family, separator, given = name.partition(", ")
        require(separator and family and given, f"Unclear author credit: {doi}")
        authors.append(f"{given} {family}")
    abstract = meta.one("DC.Description")
    require(not UNSUITABLE.search(title + " " + abstract), f"Outside scope: {doi}")
    return {
        "doi": doi, "title": title, "authors": authors, "published": meta.one("DC.Date.issued"),
        "modified": meta.one("DC.Date.modified"), "license": meta.one("DC.Rights"),
        "pages": meta.one("citation_firstpage") + "–" + meta.one("citation_lastpage"),
        "abstract_sha256": sha256(abstract.encode()).hexdigest(),
    }


def published_location(doi, work):
    """Use the publisher location, since a work may also include earlier preprints."""
    require(work.get("doi", "").lower() == ("https://doi.org/" + doi).lower()
            and WORK_ID.fullmatch(work.get("id", "")) and work.get("is_retracted") is False
            and not NOTICE.search(work.get("title", "")), f"Invalid or flagged OpenAlex work: {doi}")
    locations = [loc for loc in work["locations"] if loc.get("landing_page_url") == PAPER + doi]
    require(len(locations) == 1, f"Missing publisher location: {doi}")
    location = locations[0]
    require(location.get("version") == "publishedVersion" and location.get("is_published") is True
            and location.get("is_oa") is True and location.get("license") == "cc-by",
            f"Invalid publication or rights: {doi}")
    return {"openalex": work["id"], "version": location["version"], "is_retracted": work["is_retracted"]}


def crawl(client, catalog, dois):
    require(0 < len(dois) <= MAX_PAPERS, "Invalid selection size")
    sources = []
    for doi in dois:
        require(DOI.fullmatch(doi) and doi in catalog, f"Unapproved DOI: {doi}")
        source = publisher_record(doi, catalog[doi], client.get(DROPS, PAPER + doi))
        work = json.loads(client.get(OPENALEX, OPENALEX + "/works/https://doi.org/" + doi))
        source.update(published_location(doi, work))
        sources.append(source)
    return sources


def records(root, existing):
    """Build only the reviewed set and reject collisions with either Pubroot catalog."""
    snapshot = json.loads((root / SNAPSHOT).read_text())
    briefs = json.loads((root / NOTES).read_text())
    sources = snapshot["records"]
    indexed = date.fromisoformat(snapshot["indexed"])
    require(snapshot["version"] == 1 and snapshot["volume"] == VOLUME and indexed <= date.today()
            and 0 < len(sources) <= MAX_PAPERS and len(sources) == len(briefs)
            and {row["doi"] for row in sources} == briefs.keys(), "Invalid approved supplement")
    journal = json.loads((root / "agent-index.json").read_text())["papers"]
    known = [*existing, *journal]
    titles = {title_key(row["title"]) for row in known}
    dois = {row.get("doi", "").casefold() for row in known}
    works = set()
    items = []
    for row in sources:
        doi = row["doi"]
        note = briefs[doi]
        summary = note["summary"]
        require(DOI.fullmatch(doi) and row["is_retracted"] is False and row["version"] == "publishedVersion"
                and row["license"] == LICENSE + "legalcode" and WORK_ID.fullmatch(row["openalex"])
                and date.fromisoformat(row["published"]) <= date.fromisoformat(row["modified"]) <= indexed
                and row["authors"] and all(row["authors"]) and re.fullmatch("[0-9a-f]{64}", row["abstract_sha256"])
                and note["source_sha256"] == fingerprint(row), f"Review source changes: {doi}")
        require(doi.casefold() not in dois and title_key(row["title"]) not in titles
                and row["openalex"] not in works, f"Duplicate supplement: {doi}")
        require(len(summary.split()) >= 20 and not NON_RESEARCH.search(row["title"])
                and not UNSUITABLE.search(row["title"] + " " + summary), f"Invalid editorial brief: {doi}")
        titles.add(title_key(row["title"]))
        dois.add(doi.casefold())
        works.add(row["openalex"])
        items.append({
            "slug": "doi-" + re.sub(r"[^a-z0-9]+", "-", doi.lower()), "doi": doi,
            "title": row["title"], "source_title": row["title"], "authors": row["authors"],
            "organization": "LIPIcs · SoCG 2025", "publisher": PUBLISHER, "conference": VENUE,
            "kind": "Conference paper", "topic": "Geometry", "source_type": "paper",
            "source_url": "https://doi.org/" + doi, "version": row["version"],
            "published": row["published"], "discovered_at": snapshot["indexed"],
            "volume": "332", "issue": "", "pages": row["pages"],
            "license": "CC BY 4.0", "license_url": LICENSE,
            "summary": summary, "summary_kind": "editorial", "summary_by": "Pubroot AI",
            "pubroot_journal_review": False, "source_excerpt": "", "revision": "",
            "proof_url": "", "proof_path": "",
            "verification": {
                "status": "not_checked", "scope": "The published paper appears in the SoCG 2025 proceedings.",
                "evidence_url": PAPER + doi, "receipt_url": "",
            },
        })
    return items


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--discover", action="store_true", help="List volume candidates for editorial review")
    mode.add_argument("--check", action="store_true", help="Recheck the approved papers live without writing")
    args = parser.parse_args()
    client = Crawler()
    catalog = discover(client.get(DROPS, VOLUME))
    if args.discover:
        for doi, title in catalog.items():
            print(doi, title)
        return
    snapshot = json.loads((ROOT / SNAPSHOT).read_text())
    source_rows = snapshot["records"]
    live = crawl(client, catalog, [row["doi"] for row in source_rows])
    require(live == source_rows, "Source drift. Review the changed paper before publication.")
    records(ROOT, json.loads((ROOT / "research/journals.json").read_text())["records"])
    print(f"Checked {len(live)} papers, {client.requests} requests, {datetime.now(timezone.utc).isoformat()}")


if __name__ == "__main__":
    main()
