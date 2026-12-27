"""Replay the reviewed, unchanged G3 intuitionistic sequent calculus project offline."""

import argparse
import hashlib
import io
import json
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .external_lean import BASE, PUBLIC, LEAN_VERSION, REVISION, STANDARD_AXIOMS, read_pinned, run
else:
    from external_lean import BASE, PUBLIC, LEAN_VERSION, REVISION, STANDARD_AXIOMS, read_pinned, run

PROJECT = BASE / "g3-logic"
UPSTREAM_REVISION = "0306ca4d96254ed9a30edaf4b07b77775a0a55d0"
UPSTREAM = "https://github.com/unpingable/lean/blob/" + UPSTREAM_REVISION
MANIFEST_SHA256 = "760c37e5dcedccc0799376e53aa8bf8b22849faebb6352d6c4534b7c862fa717"
LICENSE_SHA256 = "daf85dd251c45a0c88446c612396eb0bc812dee770519dcef1c06be0b7f1bd26"
ARCHIVE_SHA256 = "7770d7fcebe92bce179334f93afcddb76d3b35dc02b0cfb9a236ea517eec6ed5"
PREFIX = "LeanProofs.ProofTheory.MembershipG3"
DIRECTORY = PREFIX.replace(".", "/")
MODULES = ["Specimen", "TextbookG3ip"]
TARGETS = [
    (
        "g3-cut-admissibility", "Specimen", "cut_admissible", 525, 48,
        "Cut admissibility in an intuitionistic sequent calculus",
        "A proof of A from assumptions Γ and a proof of C from Γ together with A give a proof of C from Γ alone. The calculus has no primitive cut rule.",
        "{Γ : $.Ctx}\n  {A C : $.Formula} (d : $.Deriv Γ A)\n  (e : $.Deriv (A :: Γ) C) : Nonempty ($.Deriv Γ C)",
        STANDARD_AXIOMS,
    ),
    (
        "g3-consistency", "Specimen", "consistency", 535, 50,
        "Consistency of the membership-based G3 calculus",
        "In this intuitionistic propositional calculus, no derivation from an empty list of assumptions proves falsity.",
        "\n  (d : $.Deriv [] $.Formula.bot) : False", [],
    ),
    (
        "g3-disjunction-property", "Specimen", "disjunction_property", 546, 51,
        "The disjunction property for closed intuitionistic proofs",
        "If a proof from no assumptions establishes A or B, then there is a proof from no assumptions of A or a proof from no assumptions of B.",
        "{A B : $.Formula}\n  (d : $.Deriv [] (A.or B)) :\n  Nonempty ($.Deriv [] A) ∨ Nonempty ($.Deriv [] B)", [],
    ),
    (
        "g3-derivability-equivalence", "TextbookG3ip", "textbook_iff_membership", 673, 72,
        "Equivalent derivability in two intuitionistic calculi",
        "The membership-based calculus and a textbook-style G3ip calculus that tracks repetitions derive exactly the same sequents. This holds for every finite list of assumptions and every formula in the formalized language.",
        "{Γ : $.Ctx}\n  {C : $.Formula} :\n  Nonempty ($.DerivT Γ C) ↔ Nonempty ($.Deriv Γ C)",
        STANDARD_AXIOMS,
    ),
]


def reviewed_sources():
    manifest = json.loads(read_pinned(PROJECT / "manifest.json", MANIFEST_SHA256))
    license_text = read_pinned(PROJECT / "LICENSE", LICENSE_SHA256)
    archive = read_pinned(PROJECT / "source.zip", ARCHIVE_SHA256)
    expected = [f"{DIRECTORY}/{name}.lean" for name in MODULES]
    if list(manifest) != expected:
        raise ValueError("Unexpected module list")
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        if files.namelist() != expected + ["LICENSE"] or files.read("LICENSE") != license_text:
            raise ValueError("Archive does not match the reviewed sources")
        sources = {}
        for name, digest in manifest.items():
            data = files.read(name)
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("Unexpected module bytes: " + name)
            sources[name] = data
    return sources


def check_target(output, name, signature, axioms):
    messages = [json.loads(line) for line in output]
    if len(messages) != 2 or any(m["severity"] != "information" for m in messages):
        raise ValueError("Unexpected Lean diagnostics")
    if messages[0]["data"] != signature:
        raise ValueError("Statement mismatch: " + name)
    expected = (f"'{name}' depends on axioms: [{', '.join(axioms)}]" if axioms
                else f"'{name}' does not depend on any axioms")
    if messages[1]["data"] != expected:
        raise ValueError("Unexpected transitive axioms: " + messages[1]["data"])


def verify(lean: Path):
    lean = lean.resolve(strict=True)
    if lean.name != "lean" or any(char in str(lean) for char in '"\\\n'):
        raise ValueError("Expected the trusted official Lean executable")
    sources = reviewed_sources()
    records = []
    artifacts = {
        PUBLIC / "g3-logic-manifest.json": (PROJECT / "manifest.json").read_bytes(),
        PUBLIC / "g3-logic-source.zip": (PROJECT / "source.zip").read_bytes(),
        PUBLIC / "g3-logic-LICENSE.txt": (PROJECT / "LICENSE").read_bytes(),
    }
    with tempfile.TemporaryDirectory(dir="/private/tmp") as temp:
        work = Path(temp)
        build, = run(lean, work, "--version")
        if not build.startswith(f"Lean (version {LEAN_VERSION},") or f"commit {REVISION}," not in build:
            raise ValueError(f"Wrong Lean build: {build}")
        (work / DIRECTORY).mkdir(parents=True)
        for filename, data in sources.items():
            (work / filename).write_bytes(data)
            output = run(lean, work, "--json", "-j1", "-M1024", "-o",
                         str(Path(filename).with_suffix(".olean")), filename)
            if output:
                raise ValueError(f"Unexpected diagnostics in {filename}: {output}")
        for slug, module, declaration, line, readme_line, title, summary, body, axioms in TARGETS:
            name = PREFIX + "." + declaration
            statement = name + ("" if body.startswith("\n") else " ") + body.replace("$", PREFIX)
            filename = f"{DIRECTORY}/{module}.lean"
            source = sources[filename]
            if not source.decode().splitlines()[line - 1].startswith("theorem " + declaration):
                raise ValueError("Unexpected declaration location: " + name)
            checker = f"import {PREFIX}.{module}\n#check {name}\n#print axioms {name}\n"
            (work / "Check.lean").write_text(checker, encoding="utf-8")
            check_target(run(lean, work, "--json", "-j1", "-M1024", "Check.lean"), name, statement, axioms)
            checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            upstream_url = f"{UPSTREAM}/{filename}#L{line}"
            source_path = f"research/external-lean/sources/{slug}.lean"
            scope = f"Lean checked {name} in the original intuitionistic proof theory project. {summary}"
            authors = ["James Beck"]
            evidence = {
                "source_sha256": hashlib.sha256(source).hexdigest(), "lean_version": LEAN_VERSION,
                "upstream_url": upstream_url, "scope": scope, "dependency_count": len(sources),
                "dependency_manifest_url": "/research-proof/g3-logic-manifest.json",
                "dependency_manifest_sha256": MANIFEST_SHA256,
                "source_archive_url": "/research-proof/g3-logic-source.zip",
                "source_archive_sha256": ARCHIVE_SHA256,
                "license_url": "/research-proof/g3-logic-LICENSE.txt",
            }
            receipt = {
                **evidence, "schema_version": 1, "status": "verified", "source": source_path,
                "revision": UPSTREAM_REVISION, "authors": authors, "license": "Apache-2.0",
                "upstream_license_url": f"{UPSTREAM}/LICENSE",
                "upstream_lean_version": "4.29.0", "lean_build": build, "checked_at": checked_at,
                "verifier": "scripts/external_lean_logic.py",
                "declarations": [{"name": name, "axioms": axioms}], "statement": statement,
                "module_imports": [PREFIX + ".Specimen"] if module == "TextbookG3ip" else [],
            }
            verification = {
                **evidence, "status": "pubroot_checked", "declaration": name, "axioms": axioms,
                "source_path": source_path, "evidence_url": f"/research-proof/{slug}.lean",
                "receipt_url": f"/research-proof/{slug}.json",
            }
            records.append({
                "slug": slug, "title": title, "summary": summary, "authors": authors,
                "organization": "The Unpingable Project", "topic": "Logic", "kind": "Formalization",
                "source_type": "lean_project", "source_title": "Intuitionistic sequent calculus",
                "source_url": f"{UPSTREAM}/LeanProofs/ProofTheory/README.md#L{readme_line}",
                "proof_url": upstream_url, "proof_path": filename, "revision": UPSTREAM_REVISION,
                "published": "2026-09-25", "discovered_at": "2026-12-27", "verification": verification,
            })
            encoded = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode()
            artifacts[BASE / "sources" / (slug + ".lean")] = source
            artifacts[BASE / "receipts" / (slug + ".json")] = encoded
            artifacts[PUBLIC / (slug + ".lean")] = source
            artifacts[PUBLIC / (slug + ".json")] = encoded
    batch = {"version": 1, "items": records}
    artifacts[PROJECT / "verified.json"] = (json.dumps(batch, ensure_ascii=False, indent=2) + "\n").encode()
    return artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", required=True, type=Path)
    parser.add_argument("--write", action="store_true", help="Write only the G3 batch and evidence")
    args = parser.parse_args()
    artifacts = verify(args.lean)
    for path, data in artifacts.items():
        if args.write:
            path.write_bytes(data)
        elif path.name.startswith("g3-") and path.suffix == ".json" and not path.name.endswith("-manifest.json"):
            actual = json.loads(path.read_bytes())
            expected = json.loads(data)
            for field in ("checked_at", "lean_build"):
                actual.pop(field)
                expected.pop(field)
            if actual != expected:
                raise ValueError(f"Receipt drift: {path}")
        elif path.read_bytes() != data:
            raise ValueError(f"Source or catalog drift: {path}")
    print(f"Verified {len(TARGETS)} full theorem declarations across {len(MODULES)} upstream modules.")


if __name__ == "__main__":
    main()
