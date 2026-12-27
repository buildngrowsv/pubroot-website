"""Replay five reviewed Pekopuzzle modules without fetching or executing project scripts."""

import argparse
import hashlib
import io
import json
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .external_lean import BASE, LEAN_VERSION, REVISION, check_messages, read_pinned, run
else:
    from external_lean import BASE, LEAN_VERSION, REVISION, check_messages, read_pinned, run

PROJECT = BASE / "star-battle"
UPSTREAM_REVISION = "6b774b3ba466d78ded674434e1223b6b1933f918"
UPSTREAM = "https://github.com/conao3/lean-pekopuzzle/blob/" + UPSTREAM_REVISION
MANIFEST_SHA256 = "15dfced02759fb835bf0592d1d2e583a21a593708837d519d207eccf522018e2"
LICENSE_SHA256 = "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30"
ARCHIVE_SHA256 = "2ce78979d69e02f7908e02769f7ffa514dc56b0db64e3589189e540377604e46"
MODULES = ["Model", "State", "Rules", "Soundness", "Solver"]
TARGETS = [
    (
        "star-battle-solver-uniqueness", "Solver", "solveBoard_unique", 663, 174,
        "Uniqueness of a Star Battle solver’s answer",
        "For any board size and region assignment, whenever the deduction solver returns a candidate, that candidate is a valid solution and every valid solution equals it.",
        "Pekopuzzle.solveBoard_unique {n : Nat} (maxLevel : Nat) (b : Pekopuzzle.Board n) (cand : Pekopuzzle.Solution n)\n"
        "  (h : (Pekopuzzle.solveBoard maxLevel b).solution = some cand) : Pekopuzzle.HasUniqueSolution b cand",
    ),
    (
        "star-battle-deduction-soundness", "Soundness", "step_sound", 77, 167,
        "Soundness of Star Battle deductions",
        "Each allowed deduction preserves compatibility with every valid solution compatible with the original board state. The rules include Hall exclusions for disjoint groups and capacity-one slots.",
        "Pekopuzzle.step_sound {n : Nat} {b : Pekopuzzle.Board n} {st₁ st₂ : Pekopuzzle.BoardState n}\n"
        "  (hstep : Pekopuzzle.Step b st₁ st₂) {sol : Pekopuzzle.Solution n} (hval : Pekopuzzle.ValidSolution b sol)\n"
        "  (hcomp : Pekopuzzle.Compatible st₁ sol) : Pekopuzzle.Compatible st₂ sol",
    ),
    (
        "star-battle-contradiction", "Soundness", "deduction_contradiction_unsat", 240, 171,
        "When Star Battle deductions rule out every solution",
        "If a chain of allowed deductions from the empty board excludes every cell in a row, column or region, the board has no valid solution.",
        "Pekopuzzle.deduction_contradiction_unsat {n : Nat} {b : Pekopuzzle.Board n} {st : Pekopuzzle.BoardState n}\n"
        "  (hsteps : Pekopuzzle.Steps b (Pekopuzzle.initState n) st) (hcontra : Pekopuzzle.IsContradiction b st) :\n"
        "  ¬∃ sol, Pekopuzzle.ValidSolution b sol",
    ),
    (
        "star-battle-neighbor-counterexample", "Soundness", "buggy_common_neighbor_unsound", 277, 172,
        "A counterexample to treating a cell as its own neighbor",
        "A four-by-four Star Battle board has a valid placement that the weakened common-neighbor rule would exclude. The counterexample uses a rule that counts a cell as adjacent to itself.",
        "Pekopuzzle.buggy_common_neighbor_unsound :\n"
        "  ∃ b st st' sol,\n"
        "    Pekopuzzle.ValidSolution b sol ∧\n"
        "      Pekopuzzle.Compatible st sol ∧ Pekopuzzle.BuggyCommonNeighborStep b st st' ∧ ¬Pekopuzzle.Compatible st' sol",
    ),
]


def reviewed_sources():
    manifest = json.loads(read_pinned(PROJECT / "manifest.json", MANIFEST_SHA256))
    license_text = read_pinned(PROJECT / "LICENSE", LICENSE_SHA256)
    archive = read_pinned(PROJECT / "source.zip", ARCHIVE_SHA256)
    expected = [f"Pekopuzzle/{name}.lean" for name in MODULES]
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


def verify(lean: Path):
    lean = lean.resolve(strict=True)
    if lean.name != "lean" or any(char in str(lean) for char in '"\\\n'):
        raise ValueError("Expected the trusted official Lean executable")
    sources = reviewed_sources()
    records = []
    artifacts = {}
    with tempfile.TemporaryDirectory(dir="/private/tmp") as temp:
        work = Path(temp)
        build, = run(lean, work, "--version")
        if not build.startswith(f"Lean (version {LEAN_VERSION},") or f"commit {REVISION}," not in build:
            raise ValueError(f"Wrong Lean build: {build}")
        (work / "Pekopuzzle").mkdir()
        for filename, data in sources.items():
            (work / filename).write_bytes(data)
            output = run(lean, work, "--json", "-j1", "-M1024", "-o",
                         str(Path(filename).with_suffix(".olean")), filename)
            if output:
                raise ValueError(f"Unexpected diagnostics in {filename}: {output}")
        for slug, module, declaration, line, readme_line, title, summary, statement in TARGETS:
            name = "Pekopuzzle." + declaration
            filename = f"Pekopuzzle/{module}.lean"
            source = sources[filename]
            if not source.decode().splitlines()[line - 1].startswith("theorem " + declaration):
                raise ValueError("Unexpected declaration location: " + name)
            checker = f"import Pekopuzzle.{module}\n#check {name}\n#print axioms {name}\n"
            (work / "Check.lean").write_text(checker, encoding="utf-8")
            axioms = check_messages(run(lean, work, "--json", "-j1", "-M1024", "Check.lean"), name, statement)
            checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            upstream_url = f"{UPSTREAM}/{filename}#L{line}"
            source_path = f"research/external-lean/sources/{slug}.lean"
            scope = f"Lean checked the full declaration {name} in the original Pekopuzzle project. {summary}"
            authors = ["Naoya Yamashita"]
            evidence = {
                "source_sha256": hashlib.sha256(source).hexdigest(), "lean_version": LEAN_VERSION,
                "upstream_url": upstream_url, "scope": scope, "dependency_count": len(sources),
                "dependency_manifest_url": "/research-proof/star-battle-manifest.json",
                "dependency_manifest_sha256": MANIFEST_SHA256,
                "source_archive_url": "/research-proof/star-battle-source.zip",
                "source_archive_sha256": ARCHIVE_SHA256,
                "license_url": "/research-proof/star-battle-LICENSE.txt",
            }
            receipt = {
                **evidence, "schema_version": 1, "status": "verified", "source": source_path,
                "revision": UPSTREAM_REVISION, "authors": authors, "license": "Apache-2.0",
                "upstream_license_url": f"{UPSTREAM}/LICENSE",
                "upstream_lean_version": "4.35.0", "lean_build": build, "checked_at": checked_at,
                "verifier": "scripts/external_lean_star_battle.py",
                "declarations": [{"name": name, "axioms": axioms}], "statement": statement,
                "module_imports": ["Pekopuzzle.Soundness" if module == "Solver" else "Pekopuzzle.Rules"],
            }
            verification = {
                **evidence, "status": "pubroot_checked", "declaration": name, "axioms": axioms,
                "source_path": source_path, "evidence_url": f"/research-proof/{slug}.lean",
                "receipt_url": f"/research-proof/{slug}.json",
            }
            records.append({
                "slug": slug, "title": title, "summary": summary, "authors": authors,
                "organization": "Pekopuzzle", "topic": "Combinatorics", "kind": "Formalization",
                "source_type": "lean_project", "source_title": "Pekopuzzle · 1-Star Star Battle",
                "source_url": f"{UPSTREAM}/README.md#L{readme_line}", "proof_url": upstream_url,
                "proof_path": filename, "revision": UPSTREAM_REVISION,
                "published": "2026-12-26", "discovered_at": "2026-12-27", "verification": verification,
            })
            artifacts[BASE / "sources" / (slug + ".lean")] = source
            artifacts[BASE / "receipts" / (slug + ".json")] = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode()
    artifacts[PROJECT / "verified.json"] = (json.dumps({"version": 1, "items": records}, ensure_ascii=False, indent=2) + "\n").encode()
    return artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", required=True, type=Path)
    parser.add_argument("--write", action="store_true", help="Refresh the separate reviewed batch")
    args = parser.parse_args()
    artifacts = verify(args.lean)
    for path, data in artifacts.items():
        if args.write:
            path.write_bytes(data)
        elif path.parent.name == "receipts":
            actual = json.loads(path.read_bytes())
            expected = json.loads(data)
            for field in ("checked_at", "lean_build"):
                actual.pop(field)
                expected.pop(field)
            if actual != expected:
                raise ValueError(f"Receipt drift: {path}")
        elif path.read_bytes() != data:
            raise ValueError(f"Source or catalog drift: {path}")
    print(f"Verified {len(TARGETS)} complete declarations across {len(MODULES)} upstream modules.")


if __name__ == "__main__":
    main()
