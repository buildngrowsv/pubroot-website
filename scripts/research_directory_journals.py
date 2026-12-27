"""Collect attributed journal records from OpenAlex, without fetching papers.

The only text retained from a source is bibliographic metadata and selected
short subject terms. No abstracts, personal contacts, full texts or code.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import time
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "research/journals.json"
HOST = "https://api.openalex.org"
AGENT = "PubrootResearchDirectory/1.0 (+https://pubroot.com/research/)"
JOURNALS = {
    "2589-5486": ("Algebraic Combinatorics", "10.5802/alco.", 3),
    "1778-3569": ("Comptes Rendus. Mathématique", "10.5802/crmath.", 5),
    "2766-1334": ("Combinatorial Theory", "10.5070/c", 2),
}
DOI = re.compile(r"10\.(?:5802/(?:alco|crmath)\.\d+|5070/c\d+)")
WORK_ID = re.compile(r"https://openalex.org/W\d+")
NON_RESEARCH = re.compile(
    r"\b(?:addendum|corrigendum|erratum|errata|editorial|supplement|retraction|withdrawn|"
    r"obituary|in memoriam|correction|rejoinder)\b", re.I
)
WITHHELD = {"10.5802/crmath.547", "10.5802/crmath.605"}
AUTHOR_CORRECTIONS = {
    "10.5070/c65265409": (["Moxuan"], ["Jasper Moxuan Liu"], "https://mathweb.ucsd.edu/~mol008/"),
}
UNSUITABLE = re.compile(
    r"\b(?:bio\w*|medicin\w*|population\w*|species|ecolog\w*|"
    r"genetic\w*|epidem\w*|cellular|neural|epigen\w*|metabol\w*|drug\w*|tumo[u]?r\w*|"
    r"molecule\w*|virus\w*|crypt\w*|cyber\w*|cipher\w*|passwords?|attack\w*|"
    r"security|information theory|coding|codes?|finite fields?|discrete log\w*|"
    r"encryption|hashing|error[- ]correct\w*|quantum information|bacteri\w*|pathogen\w*|genom\w*|"
    r"malware|hacking|exploit\w*|rsa|sieve methods?|vulnerabilit\w*|military|weapons?|"
    r"prime\w*|factorization of integers|integer factorization|primality|"
    r"lattice[- ]based|private keys?|public keys?|field extensions?|quantum comput\w*|"
    r"elliptic curves?|arithmetic geometry|analytic number theory|number fields?|"
    r"modular arithmetic|class fields?|modular forms?|p-adic|Galois|Diophantine)\b", re.I
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    request = Request(url, headers={"User-Agent": AGENT})
    with build_opener(NoRedirect()).open(request, timeout=35) as response:
        data = response.read(18 * 1024 * 1024 + 1)
        if len(data) > 18 * 1024 * 1024:
            raise ValueError("Response too large")
        return data


def pages():
    rules = RobotFileParser()
    rules.parse(fetch(HOST + "/robots.txt").decode().splitlines())
    delay = max(2, rules.crawl_delay(AGENT) or 0)
    for issn, (journal, _, limit) in JOURNALS.items():
        for page in range(1, limit + 1):
            url = f"{HOST}/works?filter=primary_location.source.issn:{issn}"
            if issn == "1778-3569":
                url += ",primary_location.license:cc-by"
            url += "&per_page=200"
            if page > 1:
                url += f"&page={page}"
            if not rules.can_fetch(AGENT, url):
                raise ValueError(f"robots.txt disallows {url}")
            time.sleep(delay)
            data = fetch(url)
            payload = json.loads(data)
            items = payload["results"]
            if len(items) > 200 or not items:
                raise ValueError(f"Invalid page for {journal}")
            print(f"{journal} page {page} · {len(items)} records", flush=True)
            yield issn, url, hashlib.sha256(data).hexdigest(), items


def clean(value):
    return " ".join(html.unescape(value).split())


def abstract_text(record):
    inverted = record.get("abstract_inverted_index") or {}
    return " ".join(word for _, word in sorted((i, word) for word, positions in inverted.items()
                                                  for i in positions))


def source_excerpt(abstract):
    """One complete, self-contained result sentence, or no excerpt."""
    choices = []
    for sentence in re.split(r"(?<=[.!?])\s+", abstract):
        count = len(sentence.split())
        if not 7 <= count <= 20 or not sentence.endswith("."):
            continue
        if not re.fullmatch(r"[A-Z][\wÀ-ž ’'(),–—\-]+[.]", sentence) or any(ch.isdigit() for ch in sentence):
            continue
        if (sentence.count("(") != sentence.count(")") or re.search(r"[\w][A-Z]|(?:^| )\w{1,2}\.", sentence)
                or re.search(r"\b(?:this|that is|these|those|our|it|its|itsel\w*|therefore|then|also|here|such|them|they|their|both|above|below|former|latter|respectively|following)\b", sentence, re.I)):
            continue
        if re.search(r"\b(?:first|second|secondly|finally|further|additionally|thereby|same|approach|"
                     r"other hand|along the way|among other|the result|the rule|the series|the solution|"
                     r"the subgroup|the bounds|of the two|complementary result|one-sided|several|"
                     r"additional|new estimates|a series of|solutions? (?:assuming|to the))\b", sentence, re.I):
            continue
        if re.search(r"^(?:In |For |As |Furthermore|Moreover|Hence|Thus|Consequently|Indeed|However|We (?:also|then))", sentence):
            continue
        if re.search(r"\b(?:prove|show|establish|demonstrate|determine|classify|derive|obtain|compute|construct|characterize|exhibit|solve)\b", sentence):
            choices.append(sentence)
    return max(choices, key=len, default="")


def normalized(record, issn, today):
    journal, prefix, _ = JOURNALS[issn]
    doi = (record.get("doi") or "").removeprefix("https://doi.org/").lower()
    site = record.get("primary_location") or {}
    source = site.get("source") or {}
    title = clean(record.get("title") or "")
    authors = [clean((author.get("author") or {}).get("display_name") or "")
               for author in record.get("authorships", [])]
    abstract = abstract_text(record)
    topics = record.get("primary_topic") or {}
    subject = (topics.get("subfield") or {}).get("display_name", "")
    keywords = [clean(term["display_name"]) for term in record.get("keywords") or []]
    if (not DOI.fullmatch(doi) or not doi.startswith(prefix) or not WORK_ID.fullmatch(record["id"])
            or source.get("display_name") != journal or issn not in source.get("issn", [])
            or site.get("license") != "cc-by" or site.get("version") != "publishedVersion"
            or not site.get("is_oa") or record.get("type") != "article" or record.get("is_retracted")
            or record.get("language") != "en" or not authors or not all(authors)
            or not 15 <= len(title) <= 230 or len(abstract.split()) < 24):
        return None, "insufficient metadata"
    published = date.fromisoformat(record["publication_date"]).isoformat()
    if published > today:
        return None, "future date"
    if ((topics.get("field") or {}).get("display_name") != "Mathematics"
            or UNSUITABLE.search(" ".join([title, abstract, subject, *keywords]))):
        return None, "outside scope"
    if re.search(r"editorial|errat(?:a|um)|corrigendum|correction|retraction|obituary|in memoriam", title, re.I):
        return None, "non-research"
    if re.search(r"[<>]|\\[a-zA-Z]|[\x00-\x1f]", title) or any(
            re.search(r"[<>]|[\x00-\x1f]", author) for author in authors):
        return None, "unsafe display"
    return {
        "doi": doi, "openalex": record["id"], "published": published, "title": title,
        "authors": authors, "journal": journal, "subject": subject,
        "volume": (record.get("biblio") or {}).get("volume") or "",
        "issue": (record.get("biblio") or {}).get("issue") or "",
        "keywords": keywords, "license": site["license"],
        "source_excerpt": source_excerpt(abstract),
        "abstract_sha256": hashlib.sha256(abstract.encode()).hexdigest(),
    }, None


def collect():
    today = datetime.now(timezone.utc).date().isoformat()
    records = {}
    rejected = Counter()
    page_sources = []
    for issn, url, digest, items in pages():
        page_sources.append({"url": url, "sha256": digest, "count": len(items)})
        for item in items:
            record, reason = normalized(item, issn, today)
            if reason:
                rejected[reason] += 1
                continue
            doi = record["doi"]
            if doi in records:
                rejected["duplicate DOI"] += 1
                continue
            records[doi] = record
    snapshot = {"version": 1, "indexed": today, "page_sources": page_sources,
                "excluded": dict(rejected), "records": [records[key] for key in sorted(records)]}
    print(f"{len(records)} eligible records, exclusions: {dict(rejected)}")
    return snapshot


def plain(text):
    text = text.replace(r"\(", "").replace(r"\)", "").replace("$", "")
    text = text.replace(r"\{", "{").replace(r"\}", "}")
    return " ".join(text.split())


def topic_for(record):
    subject = record["subject"]
    if subject == "Discrete Mathematics and Combinatorics":
        return "Graph theory" if re.search(r"\bgraphs?\b", record["title"], re.I) else "Combinatorics"
    if subject == "Geometry and Topology":
        return "Topology" if re.search(r"\b(?:topolog\w*|homotop\w*|homolog\w*|knots?)\b", record["title"], re.I) else "Geometry"
    return {
        "Algebra and Number Theory": "Algebra",
        "Statistics and Probability": "Probability",
        "Mathematical Physics": "Mathematical physics",
        "Applied Mathematics": "Applied mathematics",
        "Modeling and Simulation": "Mathematical modeling",
        "Numerical Analysis": "Numerical analysis",
        "Computational Mathematics": "Computational mathematics",
    }.get(subject)


def subject_terms(record):
    terms = {}
    for raw in record["keywords"]:
        value = plain(raw)
        if not 3 <= len(value) <= 70 or re.search(r"[<>\\\{\}\[\]$]|(?:^| )\d{2,}(?: |$)", value):
            continue
        key = value.casefold().replace("–", "-")
        if key not in {"mathematics", "combinatorics", "algebra", "research", "proof", "theorem"}:
            terms.setdefault(key, value)
    return list(terms.values())


def entries(snapshot, notes=None):
    if snapshot.get("version") != 1:
        raise ValueError("Unsupported journal snapshot")
    notes = notes or {}
    items = []
    excluded = Counter()
    seen = set()
    titles = set()
    for record in sorted(snapshot["records"], key=lambda row: row["doi"]):
        doi = record["doi"]
        if doi in WITHHELD:
            excluded["outside scope"] += 1
            continue
        if not DOI.fullmatch(doi) or not WORK_ID.fullmatch(record["openalex"]) or record["license"] != "cc-by":
            raise ValueError("Invalid journal provenance")
        title = plain(record["title"])
        title_key = re.sub(r"[\W_]+", "", title.casefold())
        if doi in seen or title_key in titles:
            excluded["duplicate"] += 1
            continue
        if UNSUITABLE.search(" ".join([title, *record["keywords"]])):
            excluded["outside scope"] += 1
            continue
        terms = subject_terms(record)
        topic = topic_for(record)
        if not topic or not terms or not record["authors"] or not all(record["authors"]):
            excluded["thin metadata"] += 1
            continue
        seen.add(doi)
        titles.add(title_key)
        summary = notes.get(doi, "")
        excerpt = "" if summary else record.get("source_excerpt", "")
        if excerpt and source_excerpt(excerpt) != excerpt:
            excerpt = ""
        summary_kind = "editorial" if summary else "excerpt" if excerpt else "metadata"
        journal = record["journal"]
        authors = record["authors"]
        if doi in AUTHOR_CORRECTIONS:
            original, authors, credit = AUTHOR_CORRECTIONS[doi]
            if original != record["authors"]:
                raise ValueError(f"Review author correction for {doi}")
        license_url = "https://creativecommons.org/licenses/by/4.0/" if journal != "Combinatorial Theory" else ""
        items.append({
            "slug": "doi-" + re.sub(r"[^a-z0-9]+", "-", doi),
            "title": title, "summary": summary, "authors": authors,
            "organization": journal, "kind": "Journal article", "topic": topic,
            "published": record["published"], "discovered_at": snapshot["indexed"],
            "source_type": "paper", "source_url": "https://doi.org/" + doi,
            "source_title": record["title"], "doi": doi,
            "volume": record["volume"], "issue": record["issue"],
            "license": "CC BY 4.0" if license_url else "CC BY", "license_url": license_url,
            "summary_kind": summary_kind, "source_excerpt": excerpt,
            **({"author_source": credit} if doi in AUTHOR_CORRECTIONS else {}),
            "proof_url": "", "proof_path": "", "revision": "",
            "verification": {
                "status": "not_checked", "scope": "The DOI links to the original article. OpenAlex supplies the bibliographic record.",
                "evidence_url": record["openalex"], "receipt_url": "",
            },
        })
    items.sort(key=lambda item: (item["summary_kind"] != "editorial",
                                 item["summary_kind"] == "metadata", item["doi"]))
    return items, excluded


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crawl", action="store_true", required=True)
    parser.parse_args()
    data = collect()
    SNAPSHOT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
