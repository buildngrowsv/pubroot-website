"""Discover research via public GitHub repositories and arXiv citations.

Run from the repository root. External text is inspected in memory and never
executed, published or used to generate summaries. See research/README.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from collections import Counter
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

if __package__:
    from .research_directory_supplement import records as conference_records
    from .research_related import related
    from .research_directory_journals import NON_RESEARCH, entries as journal_entries
else:
    from research_directory_supplement import records as conference_records
    from research_related import related
    from research_directory_journals import NON_RESEARCH, entries as journal_entries

ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
ARXIV = "https://arxiv.org"
AGENT = "PubrootResearchDirectory/1.0 (+https://pubroot.com/research/)"
MAX_BYTES = 4 * 1024 * 1024
MAX_REQUESTS = 48
MAX_CANDIDATES = 400
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SHA = re.compile(r"[a-f0-9]{40}")
NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_path(path):
    require(all(NAME.fullmatch(part) for part in path.split("/")), f"Invalid path {path!r}")
    return path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def write(path, data):
    if path.is_file() and path.read_bytes() == data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        temporary.write(data)
    Path(temporary.name).replace(path)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class PublicSources:
    """Anonymous, serial requests to the approved hosts only."""

    def __init__(self):
        self.opener = build_opener(NoRedirect())
        self.rules = {}
        self.requests = 0
        self.exhausted = False

    def get(self, url):
        parts = urlsplit(url)
        host = f"{parts.scheme}://{parts.netloc}"
        require(host in (API, RAW, ARXIV), "Unexpected host")
        if host not in self.rules:
            rules = RobotFileParser()
            try:
                rules.parse(self.fetch(host + "/robots.txt").decode().splitlines())
            except HTTPError as error:
                if error.code != 404:
                    raise
                rules.allow_all = True
            self.rules[host] = rules
        rules = self.rules[host]
        require(rules.can_fetch(AGENT, url), f"robots.txt disallows {url}")
        delay = rules.crawl_delay(AGENT) or 0
        rate = rules.request_rate(AGENT)
        if rate:
            delay = max(delay, rate.seconds / rate.requests)
        return self.fetch(url, delay)

    def fetch(self, url, delay=0):
        require(self.requests < MAX_REQUESTS and not self.exhausted, "Request budget exhausted")
        if self.requests:
            time.sleep(max(1, delay))
        self.requests += 1
        request = Request(url, headers={"User-Agent": AGENT})
        with self.opener.open(request, timeout=20) as response:
            self.exhausted = response.headers.get("X-RateLimit-Remaining") == "0"
            data = response.read(MAX_BYTES + 1)
        require(len(data) <= MAX_BYTES, f"Response too large for {url}")
        return data

    def json(self, path):
        return json.loads(self.get(API + "/repos/" + path))


def validate_sources(sources):
    slugs = {"natural-sums"}
    files = set()
    papers = set()
    for repo, group in sources.items():
        require(len(checked_path(repo).split("/")) == 2, f"Invalid repository {repo}")
        checked_path(group["directory"])
        if "catalog" in group:
            checked_path(group["catalog"])
        for item in group["items"]:
            slug = item["slug"]
            require(SLUG.fullmatch(slug) and slug not in slugs, f"Invalid or duplicate slug {slug}")
            slugs.add(slug)
            for key in ("source", "proof", "evidence"):
                if key in item:
                    checked_path(item[key])
            proof = (repo.lower(), item["proof"], item.get("declaration"))
            require(proof not in files, f"Duplicate proof {slug}")
            files.add(proof)
            if "paper" in item:
                paper = item["paper"].split("v")[0]
                require(re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", item["paper"]) and paper not in papers,
                        f"Invalid or duplicate paper {slug}")
                papers.add(paper)
            if item["published"]:
                date.fromisoformat(item["published"])
            require(item["authors"] and all(isinstance(name, str) and name.strip() for name in item["authors"]),
                    f"Missing attribution {slug}")


def declaration_line(data, name):
    text = data.decode()
    match = re.search(r"^(?:public )?(?:theorem|lemma) " + re.escape(name) + r"\b", text, re.M)
    require(match is not None, f"Missing declaration {name}")
    require(not re.search(r"\b(?:sorry|admit)\b", text), f"Placeholder in {name} file")
    return text.count("\n", 0, match.start()) + 1


class Citation(HTMLParser):
    def __init__(self):
        super().__init__()
        self.authors = []
        self.date = ""

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            fields = dict(attrs)
            if fields.get("name") == "citation_author":
                surname, given = fields["content"].split(", ", 1)
                self.authors.append(f"{given} {surname}")
            if fields.get("name") == "citation_date":
                self.date = fields["content"].replace("/", "-")


def inspect_item(item, files):
    source = " ".join(files[item["source"]].decode().split())
    proof = files[item["proof"]]
    evidence = " ".join(files[item.get("evidence", item["source"])].decode().split())
    if "paper" in item:
        require(item["paper"] in source, "Missing original paper reference")
        citation = Citation()
        citation.feed(files["arxiv"].decode())
        require(citation.authors == item["authors"] and citation.date == item["published"],
                "Original citation changed")
    else:
        for author in item["authors"]:
            require(author in source, f"Missing source credit for {author}")
    if "report" in item:
        require(item["report"] in evidence, "Missing source report")
    if item["source"].startswith("preprints/"):
        manuscript = item["source"].replace("README.md", "paper.pdf")
        require(files[manuscript].startswith(b"%PDF-"), "Missing source paper")
    if "declaration" in item:
        line = declaration_line(proof, item["declaration"])
    else:
        require(proof.startswith(b"%PDF-") and item["proof"] in evidence, "Missing manuscript")
        line = None
    return {
        "line": line,
        "hashes": {path: hashlib.sha256(data).hexdigest() for path, data in sorted(files.items()) if path != "arxiv"},
    }


def discover_papers(group, catalog):
    """Only titles and paths inside the configured subject area enter the review queue."""
    indexed = {item["source"].replace("README.md", "paper.pdf") for item in group["items"]}
    found = {}
    links = re.finditer(r"^&emsp;\[([^\[\]\n]{1,200})\]\((preprints/[a-zA-Z0-9_./-]+\.pdf)\)$",
                        catalog.decode(), re.M)
    for match in links:
        title, path = match.groups()
        if path not in indexed and any(term.casefold() in title.casefold() for term in group["title_terms"]):
            found[checked_path(path)] = title
    return found


def crawl(client, sources, previous):
    validate_sources(sources)
    today = datetime.now(timezone.utc).date().isoformat()
    records = {}
    candidates = []
    for repo, group in sources.items():
        metadata = client.json(repo)
        require(metadata["full_name"] == repo and metadata["visibility"] == "public"
                and metadata["private"] is False, f"Not a public source: {repo}")
        branch = checked_path(metadata["default_branch"])
        revision = client.json(f"{repo}/commits/{branch}")["sha"]
        require(SHA.fullmatch(revision), f"Invalid revision for {repo}")
        directory = group["directory"]
        listing = client.json(f"{repo}/contents/{directory}?ref={revision}")
        require(isinstance(listing, list) and len(listing) < 1000, f"Incomplete listing for {repo}")
        known = {item["proof"] for item in group["items"]}
        files = {}
        if "catalog" in group:
            path = group["catalog"]
            files[path] = client.get(f"{RAW}/{repo}/{revision}/{path}")
            for manuscript, title in discover_papers(group, files[path]).items():
                candidates.append({"repo": repo, "revision": revision, "path": manuscript, "title": title})
        for entry in listing:
            path = checked_path(entry["path"])
            require(path.rpartition("/")[0] == directory, f"Unexpected path in {repo}")
            if entry["type"] == "file" and path.endswith(".lean") and path not in known:
                candidates.append({"repo": repo, "revision": revision, "path": path})
        require(len(candidates) <= MAX_CANDIDATES, "Candidate budget exceeded")
        for item in group["items"]:
            paths = [item["source"], item["proof"], item.get("evidence", item["source"])]
            if item["source"].startswith("preprints/"):
                paths.append(item["source"].replace("README.md", "paper.pdf"))
            for path in paths:
                if path not in files:
                    files[path] = client.get(f"{RAW}/{repo}/{revision}/{path}")
            slug = item["slug"]
            evidence = {path: files[path] for path in paths}
            if "paper" in item:
                evidence["arxiv"] = client.get(ARXIV + "/abs/" + item["paper"])
            record = inspect_item(item, evidence)
            old = previous.get(slug, {})
            require(not old or old["hashes"] == record["hashes"],
                    f"Evidence changed for {slug}. Review the new revision {revision} before updating.")
            records[slug] = {
                "repo": repo,
                "revision": revision,
                "discovered_at": old.get("discovered_at", today),
                **record,
            }
    return {"records": records, "candidates": sorted(candidates, key=lambda entry: (entry["repo"], entry["path"]))}


def external_item(item, group, record):
    repo = record["repo"]
    revision = record["revision"]
    require(SHA.fullmatch(revision), f"Invalid revision for {repo}")
    base = f"https://github.com/{repo}/blob/{revision}/"
    source_url = base + item["source"]
    if "paper" in item:
        source_url = "https://arxiv.org/abs/" + item["paper"]
    elif item["source"].startswith("preprints/"):
        source_url = base + item["source"].replace("README.md", "paper.pdf")
    proof_url = base + item["proof"]
    if record["line"]:
        proof_url += "#L" + str(record["line"])
    return {
        **{key: item[key] for key in ("slug", "title", "summary", "authors", "topic", "published", "source_title")},
        "organization": group["organization"],
        "kind": "Formalization" if "declaration" in item else "Preprint",
        "source_type": "paper" if "paper" in item or item["source"].startswith("preprints/") else "github",
        "source_url": source_url,
        "proof_url": proof_url,
        "proof_path": item["proof"],
        "revision": revision,
        "discovered_at": record["discovered_at"],
        "verification": {
            "status": "source_reported" if "report" in item else "not_checked",
            "scope": item["scope"],
            "evidence_url": base + item.get("evidence", item["source"]),
            "receipt_url": "",
        },
    }


def checked_lean(proof, receipt, *, source, declaration, receipt_file):
    """Bind independently authored checks to their exact local declaration and bytes."""
    checked_path(source)
    checked_path(receipt_file)
    require(source.endswith(".lean") and receipt_file.endswith(".json"), "Invalid proof or receipt path")
    require(re.fullmatch(r"Pubroot\.[A-Za-z][A-Za-z0-9_]*", declaration), "Invalid declaration")
    digest = hashlib.sha256(proof).hexdigest()
    require(receipt["schema_version"] == 1 and receipt["status"] == "verified"
            and receipt["source"] == "research/lean/" + source
            and receipt["source_sha256"] == digest
            and receipt["verifier"] == "scripts/verify_lean.py"
            and receipt["lean_version"] == "4.37.1"
            and receipt["declarations"] == [{"name": declaration, "axioms": []}],
            "Receipt does not match the local proof")
    return {
        "status": "pubroot_checked",
        "source_sha256": digest,
        "lean_version": receipt["lean_version"],
        "declaration": declaration,
        "proof_url": "/research-proof/" + source,
        "receipt_url": "/research-proof/" + receipt_file,
    }


def local_item(proof, receipt):
    check = checked_lean(proof, receipt, source="NaturalSums.lean",
                         declaration="Pubroot.sumFirstOdds", receipt_file="natural-sums.json")
    checked = date.fromisoformat(receipt["checked_at"][:10]).isoformat()
    return {
        "slug": "natural-sums",
        "title": "The sum of the first n odd numbers",
        "summary": "For every natural number n, the sum of the first n positive odd numbers equals n². The proof uses induction on n, including the empty sum at n = 0.",
        "authors": ["Pubroot"],
        "organization": "Pubroot",
        "kind": "Lean demonstration",
        "topic": "Arithmetic",
        "published": "",
        "discovered_at": checked,
        "source_type": "pubroot",
        "source_title": "Pubroot’s NaturalSums.lean",
        "source_url": "/research-proof/NaturalSums.lean",
        "proof_url": "/research-proof/NaturalSums.lean",
        "proof_path": "NaturalSums.lean",
        "revision": check["source_sha256"],
        "verification": {
            **check,
            "scope": f"Pubroot checked its own demonstration, Pubroot.sumFirstOdds, in Lean {receipt['lean_version']}. The declaration uses no axioms.",
            "evidence_url": "/research-proof/NaturalSums.lean",
        },
    }


def external_lean(root, assets):
    folder = root / "research/external-lean"
    index = read_json(folder / "verified.json")
    require(index.get("version") == 1, "Invalid Lean index")
    seen = set()
    for entry in index["items"]:
        slug = entry["slug"]
        require(SLUG.fullmatch(slug), "Invalid Lean slug")
        check = entry["verification"]
        identity = (entry["revision"], check["declaration"])
        require(identity not in seen, f"Duplicate checked declaration for {slug}")
        seen.add(identity)
        require(set(check["axioms"]) <= {"propext", "Classical.choice", "Quot.sound"},
                f"Unexpected Lean axiom for {slug}")
        source = f"{slug}.lean"
        receipt_file = f"{slug}.json"
        proof = (folder / "sources" / source).read_bytes()
        receipt_bytes = (folder / "receipts" / receipt_file).read_bytes()
        receipt = json.loads(receipt_bytes)
        require(entry["source_type"] in ("lean_core", "mathlib", "lean_project")
                and check["status"] == "pubroot_checked" and receipt["status"] == "verified"
                and receipt["schema_version"] == 1
                and receipt["source"] == check["source_path"] == f"research/external-lean/sources/{source}"
                and receipt["source_sha256"] == check["source_sha256"] == hashlib.sha256(proof).hexdigest()
                and receipt["lean_version"] == check["lean_version"]
                and receipt["declarations"] == [{"name": check["declaration"], "axioms": check["axioms"]}]
                and receipt.get("declaration_kind") == check.get("declaration_kind")
                and check.get("declaration_kind") in (None, "Theorem", "Proof transformer")
                and receipt.get("statement", "").split(maxsplit=1)[:1] == [check["declaration"]]
                and receipt["scope"] == check["scope"] and receipt["authors"] == entry["authors"]
                and receipt["upstream_url"] == check["upstream_url"] == entry["proof_url"]
                and receipt["revision"] == entry["revision"] and SHA.fullmatch(entry["revision"])
                and check["evidence_url"] == f"/research-proof/{source}"
                and check["receipt_url"] == f"/research-proof/{receipt_file}",
                f"Invalid external Lean receipt for {slug}")
        if entry["source_type"] == "lean_project":
            require(receipt["dependency_count"] == check["dependency_count"] > 0
                    and receipt["license_url"] == check["license_url"], f"Invalid project metadata for {slug}")
            for field, extension in (("dependency_manifest", "json"), ("source_archive", "zip")):
                url = check[field + "_url"]
                require(url == receipt[field + "_url"]
                        and re.fullmatch(rf"/research-proof/[a-z0-9-]+\.{extension}", url),
                        f"Invalid {field} URL for {slug}")
                payload = (root / "_site_theme/static" / url[1:]).read_bytes()
                require(hashlib.sha256(payload).hexdigest() == receipt[field + "_sha256"] == check[field + "_sha256"],
                        f"{field} mismatch for {slug}")
        license_url = check.get("license_url")
        if license_url:
            require(re.fullmatch(r"/research-proof/[a-z0-9-]+-LICENSE\.txt", license_url)
                    and (root / "_site_theme/static" / license_url[1:]).is_file(),
                    f"Missing project license for {slug}")
            if "license_sha256" in receipt:
                license_bytes = (root / "_site_theme/static" / license_url[1:]).read_bytes()
                require(hashlib.sha256(license_bytes).hexdigest() == receipt["license_sha256"],
                        f"License digest mismatch for {slug}")
        assets[source] = proof
        assets[receipt_file] = receipt_bytes
        yield entry


def editorial_notes(root):
    research = root / "research"
    files = [research / "journal-notes.json", research / "editorial.json"]
    files.extend(sorted((research / "editorial").glob("*.json")))
    notes = {}
    for path in files:
        batch = read_json(path)
        require(isinstance(batch, dict) and all(isinstance(note, str) and note.strip()
                for note in batch.values()), f"Invalid editorial collection {path.name}")
        require(not notes.keys() & batch.keys(), f"Duplicate editorial note in {path.name}")
        notes.update(batch)
    return notes


def collect(root, sources, snapshot):
    """Load all candidates for internal review before applying publication scope."""
    validate_sources(sources)
    records = snapshot["records"]
    proof = (root / "research/lean/NaturalSums.lean").read_bytes()
    receipt = (root / "research/receipts/natural-sums.json").read_bytes()
    items = [local_item(proof, json.loads(receipt))]
    assets = {"NaturalSums.lean": proof, "natural-sums.json": receipt}
    for repo, group in sources.items():
        for item in group["items"]:
            record = records[item["slug"]]
            require(record["repo"] == repo and item["proof"] in record["hashes"], "Wrong source snapshot")
            entry = external_item(item, group, record)
            for spec in item.get("related_checks", []):
                source = checked_path(spec["source"])
                receipt_file = checked_path(spec["receipt"])
                require(source not in assets and receipt_file not in assets, "Duplicate local proof or receipt")
                assets[source] = (root / "research/lean" / source).read_bytes()
                assets[receipt_file] = (root / "research/receipts" / receipt_file).read_bytes()
                check = checked_lean(assets[source], json.loads(assets[receipt_file]), source=source,
                                     declaration=spec["declaration"], receipt_file=receipt_file)
                entry.setdefault("related_checks", []).append({**check, "scope": spec["scope"]})
            items.append(entry)
    require(len(items) == len(records) + 1, "Stale snapshot entries")
    items.extend(external_lean(root, assets))
    notes = editorial_notes(root)
    journals, excluded = journal_entries(read_json(root / "research/journals.json"), notes)
    missing = notes.keys() - {item["doi"] for item in journals}
    require(not missing, f"Missing editorial sources: {sorted(missing)}")
    print(f"Journal coverage: {dict(Counter(item['summary_kind'] for item in journals))}")
    for item in journals:
        if item["summary_kind"] == "editorial":
            item["summary_by"] = "Pubroot AI"
        item["pubroot_journal_review"] = False
    items.extend(journals)
    items.extend(conference_records(root, items))
    dois = [item["doi"].casefold() for item in items if item.get("doi")]
    require(len(set(dois)) == len(dois), "Duplicate directory DOI")
    print(f"Journal records: {len(journals)}. Held back: {dict(excluded)}.")
    require(len({item["slug"] for item in items}) == len(items), "Duplicate directory slug")
    require(len({item["source_url"] for item in items}) == len(items), "Duplicate directory source")
    return items, assets


def public_items(root, items):
    """Use the approved order even when the source feed or editorial notes change."""
    approved = read_json(root / "research/first-1000.json")
    require(isinstance(approved, list) and len(approved) == 1000
            and all(isinstance(doi, str) for doi in approved) and len(set(approved)) == 1000,
            "Expected exactly 1,000 distinct approved DOIs")
    journals = {row["doi"]: row for row in items if row["kind"] == "Journal article"}
    require(len(journals) == sum(row["kind"] == "Journal article" for row in items),
            "Duplicate journal DOI")
    selected = [row for row in items if row["kind"] != "Journal article"]
    for doi in approved:
        row = journals.get(doi)
        require(row and row["summary_kind"] == "editorial" and row["summary"].strip()
                and not NON_RESEARCH.search(row["title"]), f"Ineligible approved DOI: {doi}")
        selected.append(row)
    return selected


def build(root, sources, snapshot, *, internal_output=None, check=False):
    items, assets = collect(root, sources, snapshot)
    theme = root / "_site_theme"
    if internal_output is None:
        items = public_items(root, items)
    else:
        destination = internal_output.resolve()
        require(not destination.is_relative_to(root.resolve()) and not check,
                "Internal output must be outside the repository")
        assets.update({p.name: p.read_bytes() for p in (theme / "static/research-proof").iterdir()
                       if p.is_file() and p.name not in assets})
        theme = destination
    journals = [row for row in items if row["kind"] == "Journal article"]
    directory = theme / "content/research"
    index = encode({"version": 1, "items": items})
    pages = {}
    # Keep the original journal sequence starting at weight 27. Insert new
    # discovery records ahead of it without rewriting every article on each crawl.
    weight = 26 - sum(item["kind"] != "Journal article" for item in items)
    for item in items:
        weight += 1
        # Hugo sorts zero-weight pages after all weighted pages.
        page_weight = weight if weight > 0 else weight - 1
        slug = item["slug"]
        title = json.dumps(item["title"], ensure_ascii=False)
        thin = item.get("doi") and (item.get("summary_kind") != "editorial" or NON_RESEARCH.search(item["title"]))
        extra = "noindex: true\nsitemap:\n  disable: true\n" if thin else ""
        pages[slug] = (f"---\ntitle: {title}\nslug: {slug}\nweight: {page_weight}\ntype: research\nresearch_id: {slug}\n{extra}---\n").encode()
    files = {theme / "static/research-proof" / name: data for name, data in assets.items()}
    files.update({directory / f"{slug}.md": page for slug, page in pages.items()})
    files[theme / "data/research_related.json"] = encode(related(
        [row for row in journals if not NON_RESEARCH.search(row["title"])]))
    files[theme / "data/research.json"] = index
    files[theme / "static/research-index.json"] = index
    stale = [page for page in directory.glob("*.md") if page.stem not in pages and page.name != "_index.md"]
    if check:
        require(not stale, f"Unexpected directory page: {stale[0] if stale else ''}")
        for path, expected in files.items():
            require(path.is_file() and path.read_bytes() == expected, f"Stale generated file: {path}")
    else:
        for page in stale:
            require(b"\ntype: research\nresearch_id: " in page.read_bytes(), f"Unexpected file: {page}")
        for path, data in files.items():
            write(path, data)
        for page in stale:
            page.unlink()
    return len(items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crawl", action="store_true", help="Refresh public GitHub sources before building")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Verify generated public files without writing")
    mode.add_argument("--internal-output", type=Path, help="Write all candidates to an isolated theme directory")
    args = parser.parse_args()
    if args.crawl and (args.check or args.internal_output):
        parser.error("--crawl only supports the standard build")
    sources = read_json(ROOT / "research/sources.json")
    path = ROOT / "research/snapshot.json"
    previous = read_json(path) if path.exists() else {"records": {}}
    snapshot = crawl(PublicSources(), sources, previous["records"]) if args.crawl else previous
    count = build(ROOT, sources, snapshot, internal_output=args.internal_output, check=args.check)
    if args.crawl:
        write(path, encode(snapshot))
    print(f"{'Checked' if args.check else 'Built'} {count} entries. {len(snapshot['candidates'])} candidates awaiting review.")


if __name__ == "__main__":
    main()
