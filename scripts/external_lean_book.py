"""Offline replay of the exact reviewed book Ramsey proof graph.

Run with a trusted official Lean 4.37.1 binary. The author's repository
targets Lean 4.35.0. No Lake files, search scripts or cached modules are used.
"""

import argparse
import hashlib
import io
import json
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .external_lean import BASE, PUBLIC, LEAN_VERSION, REVISION, check_messages, read_pinned, run
else:
    from external_lean import BASE, PUBLIC, LEAN_VERSION, REVISION, check_messages, read_pinned, run

PROJECT = BASE / "book-ramsey"
UPSTREAM_REVISION = "463b65c26bb5c91ba341e7ff4ae1711001d0a556"
UPSTREAM = "https://github.com/anaxia-research/Breakthrough-problems-2/blob/" + UPSTREAM_REVISION
MANIFEST_SHA256 = "25f5d1030170bd75af01d4bedbda68ffb88cc31fc2f8539fbc1365c827f01a39"
ARCHIVE_SHA256 = "dd8922cd1da626355c942927ebd43150f22ad8a4fd3a273b111e1984496d6139"
LICENSE_SHA256 = "16689a550cc7cd0c987a21221877aa3ae3c9ba58b907d67e87fdb88e81182005"
TARGETS = ((58, 231, 71), (67, 267, 40))


def reviewed_sources():
    manifest = json.loads(read_pinned(PROJECT / "manifest.json", MANIFEST_SHA256))
    archive = read_pinned(PROJECT / "source.zip", ARCHIVE_SHA256)
    license_bytes = read_pinned(PROJECT / "LICENSE", LICENSE_SHA256)
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        if sorted(files.namelist()) != sorted([*manifest, "LICENSE"]) or files.read("LICENSE") != license_bytes:
            raise ValueError("Archive contents differ from the reviewed manifest")
        sources = {}
        for name, digest in manifest.items():
            data = files.read(name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"Source mismatch: {name}")
            sources[name] = data
    return sources


def compile_project(lean: Path, work: Path):
    sources = reviewed_sources()
    for name, data in sources.items():
        path = work / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)

    def compile_one(name):
        output = run(lean, work, "--json", "-j1", "-M3072", "-o",
                     str(Path(name).with_suffix(".olean")), name, timeout=360)
        if output:
            raise ValueError(f"Unexpected diagnostics in {name}: {output}")
        print("Checked", name, flush=True)

    # All imports come from the reviewed files or Lean's bundled Init.
    compile_one("BookRamsey/Sums.lean")
    compile_one("BookRamsey/Upper.lean")
    with ThreadPoolExecutor(max_workers=2) as pool:
        for n, _, _ in TARGETS:
            base = f"BookRamsey/N{n}/"
            compile_one(base + "Defs.lean")
            rows = [name for name in sources if name.startswith(base + "Rows")]
            for _ in pool.map(compile_one, rows):
                pass
            compile_one(base + "Main.lean")
    compile_one("BookRamsey/Value.lean")


def check_targets(lean: Path, work: Path, build: str):
    """Read back the named main theorems from a clean build of all 41 modules."""
    sources = reviewed_sources()
    if any((work / name).read_bytes() != data or not (work / name).with_suffix(".olean").is_file()
           for name, data in sources.items()):
        raise ValueError("Missing compiled module or mismatched source")
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    catalog = json.loads((BASE / "verified.json").read_text(encoding="utf-8"))
    records = [item for item in catalog["items"] if item["slug"] not in ("book-ramsey-58", "book-ramsey-67")]
    assets = {
        PUBLIC / "book-ramsey-manifest.json": (PROJECT / "manifest.json").read_bytes(),
        PUBLIC / "book-ramsey-LICENSE.txt": (PROJECT / "LICENSE").read_bytes(),
        PUBLIC / "book-ramsey-source.zip": (PROJECT / "source.zip").read_bytes(),
    }
    proof = sources["BookRamsey/Value.lean"]
    digest = hashlib.sha256(proof).hexdigest()
    for n, value, line in TARGETS:
        slug = f"book-ramsey-{n}"
        name = f"BookRamsey.book_ramsey_{n}"
        statement = f"{name} : BookRamsey.IsBookRamsey {n - 1} {n} {value}"
        checker = f"import BookRamsey.Value\n#check {name}\n#print axioms {name}\n"
        (work / "Check.lean").write_text(checker, encoding="utf-8")
        axioms = check_messages(run(lean, work, "--json", "-j1", "-M3072", "Check.lean"), name, statement)
        path = "lean/BookRamsey/Value.lean"
        upstream_url = f"{UPSTREAM}/{path}#L{line}"
        source_path = f"research/external-lean/sources/{slug}.lean"
        title = f"Book Ramsey number R(B{n - 1}, B{n}) = {value}"
        summary = (f"Every graph on {value} vertices contains a book with {n - 1} pages, "
                   f"or its complement contains a book with {n} pages. "
                   f"The construction on {value - 1} vertices shows that {value} is minimal.")
        scope = (f"Lean checked {name}, including both bounds and minimality. "
                 "A book with k pages consists of k triangles sharing an edge. " + summary)
        authors = ["Deep Bhattacharjee"]
        evidence = {
            "source_sha256": digest, "lean_version": LEAN_VERSION, "upstream_url": upstream_url,
            "scope": scope, "dependency_count": len(sources),
            "dependency_manifest_url": "/research-proof/book-ramsey-manifest.json",
            "dependency_manifest_sha256": MANIFEST_SHA256,
            "source_archive_url": "/research-proof/book-ramsey-source.zip",
            "source_archive_sha256": ARCHIVE_SHA256,
            "license_url": "/research-proof/book-ramsey-LICENSE.txt",
        }
        receipt = {
            **evidence, "schema_version": 1, "status": "verified", "source": source_path,
            "revision": UPSTREAM_REVISION, "authors": authors, "license": "MIT",
            "upstream_license_url": f"{UPSTREAM}/LICENSE",
            "upstream_lean_version": "4.35.0", "lean_build": build, "checked_at": checked_at,
            "verifier": "scripts/external_lean_book.py",
            "declarations": [{"name": name, "axioms": axioms}], "statement": statement,
            "module_imports": ["BookRamsey.Upper", "BookRamsey.N67.Main", "BookRamsey.N58.Main"],
        }
        verification = {
            **evidence, "status": "pubroot_checked", "declaration": name, "axioms": axioms,
            "source_path": source_path, "evidence_url": f"/research-proof/{slug}.lean",
            "receipt_url": f"/research-proof/{slug}.json",
        }
        records.append({
            "slug": slug, "title": title, "summary": summary, "authors": authors,
            "organization": "Anaxia Research", "topic": "Combinatorics", "kind": "Formalization",
            "source_type": "lean_project", "source_title": "Book Ramsey numbers",
            "source_url": f"{UPSTREAM}/README.md#L{27 if n == 58 else 54}",
            "proof_url": upstream_url, "proof_path": path,
            "revision": UPSTREAM_REVISION, "published": "2026-10-21", "discovered_at": "2026-12-27",
            "verification": verification,
        })
        encoded = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode()
        assets[BASE / "receipts" / (slug + ".json")] = encoded
        assets[PUBLIC / (slug + ".json")] = encoded
        assets[PUBLIC / (slug + ".lean")] = proof
        if (BASE / "sources" / (slug + ".lean")).read_bytes() != proof:
            raise ValueError("Local source differs from the reviewed project")
    assets[BASE / "verified.json"] = (json.dumps({"version": 1, "items": records},
                                                ensure_ascii=False, indent=2) + "\n").encode()
    return assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", required=True, type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    lean = args.lean.resolve(strict=True)
    if lean.name != "lean" or any(char in str(lean) for char in '"\\\n'):
        raise ValueError("Expected a trusted official Lean executable")
    with tempfile.TemporaryDirectory(dir="/private/tmp") as temp:
        work = Path(temp)
        build, = run(lean, work, "--version")
        if not build.startswith(f"Lean (version {LEAN_VERSION},") or f"commit {REVISION}," not in build:
            raise ValueError(f"Wrong Lean build: {build}")
        compile_project(lean, work)
        artifacts = check_targets(lean, work, build)
    for path, data in artifacts.items():
        if args.write:
            path.write_bytes(data)
        elif path.name in ("book-ramsey-58.json", "book-ramsey-67.json"):
            actual = json.loads(path.read_bytes())
            expected = json.loads(data)
            for field in ("checked_at", "lean_build"):
                actual.pop(field)
                expected.pop(field)
            if actual != expected:
                raise ValueError(f"Receipt drift: {path}")
        elif path.read_bytes() != data:
            raise ValueError(f"Artifact drift: {path}")
    print("Verified both complete book Ramsey results.")


if __name__ == "__main__":
    main()
