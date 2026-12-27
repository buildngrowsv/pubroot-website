"""Replay the TLCA 1 project’s SKI proofs from pinned modules in the macOS sandbox."""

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

PROJECT = BASE / "tlca-strong"
UPSTREAM_REVISION = "ebd62a6edb8da06f77fca7965009b573c023a4f1"
UPSTREAM = "https://github.com/mhenglein/TLCA-1-confluence-strong-reduction/blob/" + UPSTREAM_REVISION
MANIFEST_SHA256 = "8d74c93e01d913ed7b7202cfaec533e4609fdaf7b788c6eec534a7e879864566"
ARCHIVE_SHA256 = "ce0d5cc3f0ed4e60da8b0cc5a0aa1c28a104019fa09155612e03c465cfd917ea"
LICENSE_SHA256 = "ea6f525bc06ebc947ebfeb2cf87fa227484c0aec6e4c55d489224703452d86e6"
CITATION_SHA256 = "05473f02c1990594792b3bd7fb6e4a3471d2d1d24e3d0cb0d3e523c061caad3e"
UPSTREAM_TOOLCHAIN = "4.33.1"
AUTHORS = ["TLCA 1 project contributors"]

# Lean 4.37.1 renamed these lemmas after the upstream toolchain shipped.
# Keep the original files and require exactly these warnings, in source order.
DEPRECATIONS = {
    "Strong/Basic.lean": [(70, "if_pos")],
    "Strong/David/System.lean": [(44, "if_pos")],
    "Strong/David/Substitution.lean": [(line, "if_neg") for line in (77, 96, 96, 98, 116, 128, 128)],
    "Strong/David/Transfer.lean": [(152, "if_true")],
}
REPLACEMENTS = {"if_pos": "ite_eq_left", "if_neg": "ite_eq_right", "if_true": "ite_true"}

TARGETS = [
    (
        "tlca-strong-confluence", "Strong/Minari.lean", 100, "Strong.Minari.confluence",
        "Confluence of strong reduction for SKI combinators",
        "Two finite reduction paths from the same SKI term always lead to terms with a common reduct. "
        "The result covers open, untyped terms. The formalization follows Pierluigi Minari’s argument "
        "by eliminating transitivity from proofs of convertibility.",
        "Strong.Minari.confluence : Strong.Confluent Strong.Step",
        STANDARD_AXIOMS,
    ),
    (
        "tlca-strong-agreement", "Strong/Comparison.lean", 35, "Strong.agreement",
        "Agreement between two proofs of SKI convertibility",
        "For every pair of SKI terms, a cut-free proof in Pierluigi Minari’s system exists exactly "
        "when the marked terms have a common development in the reconstruction of René David’s method.",
        "Strong.agreement {a b : Strong.Term} :\n"
        "  Strong.Minari.Analytic a b ↔ Strong.David.Joined (Strong.David.mark a) (Strong.David.mark b)",
        STANDARD_AXIOMS,
    ),
    (
        "tlca-strong-auxiliary-counterexample", "Strong/David/Peak.lean", 94,
        "Strong.David.Peak.not_confluent",
        "A counterexample to confluence for an auxiliary SKI reduction",
        "The project’s interpretation of René David’s auxiliary rules allows reduction on either "
        "side of an application and includes the η rule. One term reaches two distinct normal forms, "
        "a variable and an application. Neither can reduce further in this auxiliary system.",
        "Strong.David.Peak.not_confluent : ¬Strong.Confluent (Strong.David.Aux true)",
        [],
    ),
    (
        "tlca-strong-repaired-transfer", "Strong/David/Auxiliary.lean", 130,
        "Strong.David.repaired_transfer",
        "A common reduct for marked and original SKI terms",
        "In the project’s reconstruction of René David’s argument, two terms connected by a finite "
        "zigzag of auxiliary steps have a common strong reduct. The same term is reachable by "
        "forward auxiliary steps from both marked expansions of the original terms.",
        "Strong.David.repaired_transfer {a b : Strong.Term} (p : Strong.Converts (Strong.David.Aux true) a b) :\n"
        "  ∃ (d : Strong.Term),\n"
        "    Strong.Red a d ∧\n"
        "      Strong.Red b d ∧\n"
        "        Strong.Star (Strong.David.Aux true) (Strong.David.mark a) d ∧\n"
        "          Strong.Star (Strong.David.Aux true) (Strong.David.mark b) d",
        STANDARD_AXIOMS,
    ),
]


def imports(source):
    return [line.split()[1] for line in source.decode().splitlines() if line.startswith("import ")]


def reviewed_sources():
    manifest = json.loads(read_pinned(PROJECT / "manifest.json", MANIFEST_SHA256))
    license_text = read_pinned(PROJECT / "LICENSE", LICENSE_SHA256)
    archive = read_pinned(PROJECT / "source.zip", ARCHIVE_SHA256)
    sources = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as files:
        if files.namelist() != list(manifest) + ["LICENSE", "CITATION.cff", "lean-toolchain"]:
            raise ValueError("Unexpected source archive entries")
        if files.read("LICENSE") != license_text:
            raise ValueError("Unexpected archive license")
        if hashlib.sha256(files.read("CITATION.cff")).hexdigest() != CITATION_SHA256:
            raise ValueError("Unexpected citation metadata")
        if files.read("lean-toolchain").decode().strip() != f"leanprover/lean4:v{UPSTREAM_TOOLCHAIN}":
            raise ValueError("Unexpected upstream toolchain")
        for name, digest in manifest.items():
            source = files.read(name)
            if hashlib.sha256(source).hexdigest() != digest:
                raise ValueError("Unexpected module bytes: " + name)
            if any(module.replace(".", "/") + ".lean" not in sources for module in imports(source)):
                raise ValueError("Missing or unordered dependency in " + name)
            sources[name] = source
    return sources


def check_compilation(filename, output):
    messages = [json.loads(line) for line in output]
    expected = DEPRECATIONS.get(filename, [])
    if len(messages) != len(expected):
        raise ValueError(f"Unexpected compilation diagnostics in {filename}: {output}")
    warnings = []
    for message, (line, old) in zip(messages, expected):
        replacement = REPLACEMENTS[old]
        text = f"`{old}` has been deprecated: Use `{replacement}` instead"
        if (message["severity"] != "warning" or message["kind"] != "Lean.Linter.deprecatedAttr"
                or message["fileName"] != filename or message["pos"]["line"] != line
                or message["data"].splitlines()[0] != text):
            raise ValueError(f"Unexpected compilation diagnostic in {filename}: {message}")
        warnings.append({"file": filename, "line": line, "message": text})
    return warnings


def check_theorem(output, name, statement, axioms):
    messages = [json.loads(line) for line in output]
    if len(messages) != 3 or any(message["severity"] != "information" for message in messages):
        raise ValueError("Unexpected Lean diagnostics for " + name)
    signature, printed, assumptions = (message["data"] for message in messages)
    if signature != statement:
        raise ValueError("Statement mismatch: " + name)
    if not printed.startswith(f"theorem {name} :"):
        raise ValueError("Expected a theorem declaration: " + name)
    expected = (f"'{name}' depends on axioms: [{', '.join(axioms)}]" if axioms
                else f"'{name}' does not depend on any axioms")
    if assumptions != expected:
        raise ValueError("Unexpected transitive axioms: " + assumptions)


def verify(lean: Path):
    lean = lean.resolve(strict=True)
    if lean.name != "lean" or any(char in str(lean) for char in '"\\\n'):
        raise ValueError("Expected the trusted official Lean executable")
    sources = reviewed_sources()
    artifacts = {
        PUBLIC / "tlca-strong-manifest.json": (PROJECT / "manifest.json").read_bytes(),
        PUBLIC / "tlca-strong-source.zip": (PROJECT / "source.zip").read_bytes(),
        PUBLIC / "tlca-strong-LICENSE.txt": (PROJECT / "LICENSE").read_bytes(),
    }
    records = []
    warnings = []
    with tempfile.TemporaryDirectory(dir="/private/tmp") as temp:
        work = Path(temp)
        build, = run(lean, work, "--version")
        if not build.startswith(f"Lean (version {LEAN_VERSION},") or f"commit {REVISION}," not in build:
            raise ValueError(f"Wrong Lean build: {build}")
        for filename, source in sources.items():
            path = work / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(source)
            output = run(lean, work, "--json", "-j1", "-M1024", "-o",
                         str(Path(filename).with_suffix(".olean")), filename)
            warnings.extend(check_compilation(filename, output))
        for slug, filename, line, name, title, summary, statement, axioms in TARGETS:
            source = sources[filename]
            header = source.decode().splitlines()[line - 1].split()
            if header[:2] != ["theorem", name.rsplit(".", 1)[1]]:
                raise ValueError("Unexpected declaration location: " + name)
            module = filename.removesuffix(".lean").replace("/", ".")
            checker = (f"import {module}\nset_option pp.proofs false\nset_option pp.funBinderTypes true\n"
                       f"#check {name}\n#print {name}\n#print axioms {name}\n")
            (work / "Check.lean").write_text(checker, encoding="utf-8")
            output = run(lean, work, "--json", "-j1", "-M1024", "Check.lean")
            check_theorem(output, name, statement, axioms)
            checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            upstream_url = f"{UPSTREAM}/{filename}#L{line}"
            source_path = f"research/external-lean/sources/{slug}.lean"
            evidence = {
                "source_sha256": hashlib.sha256(source).hexdigest(), "lean_version": LEAN_VERSION,
                "upstream_url": upstream_url, "scope": summary, "declaration_kind": "Theorem",
                "dependency_count": len(sources),
                "dependency_manifest_url": "/research-proof/tlca-strong-manifest.json",
                "dependency_manifest_sha256": MANIFEST_SHA256,
                "source_archive_url": "/research-proof/tlca-strong-source.zip",
                "source_archive_sha256": ARCHIVE_SHA256,
                "license_url": "/research-proof/tlca-strong-LICENSE.txt", "license_sha256": LICENSE_SHA256,
            }
            receipt = {
                **evidence, "schema_version": 1, "status": "verified", "source": source_path,
                "revision": UPSTREAM_REVISION, "authors": AUTHORS, "license": "MIT",
                "upstream_license_url": f"{UPSTREAM}/LICENSE",
                "upstream_citation_url": f"{UPSTREAM}/CITATION.cff", "citation_sha256": CITATION_SHA256,
                "upstream_toolchain_url": f"{UPSTREAM}/lean-toolchain",
                "upstream_lean_version": UPSTREAM_TOOLCHAIN, "lean_build": build, "checked_at": checked_at,
                "verifier": "scripts/external_lean_tlca.py", "compilation_warnings": warnings,
                "declarations": [{"name": name, "axioms": axioms}], "statement": statement,
                "module_imports": imports(source),
            }
            verification = {
                **evidence, "status": "pubroot_checked", "declaration": name, "axioms": axioms,
                "source_path": source_path, "evidence_url": f"/research-proof/{slug}.lean",
                "receipt_url": f"/research-proof/{slug}.json",
            }
            records.append({
                "slug": slug, "title": title, "summary": summary, "authors": AUTHORS,
                "organization": "TLCA 1 project contributors", "topic": "Logic", "kind": "Formalization",
                "source_type": "lean_project", "source_title": "TLCA 1 · Confluence of strong reduction",
                "source_url": upstream_url, "proof_url": upstream_url, "proof_path": filename,
                "revision": UPSTREAM_REVISION, "published": "2026-12-15", "discovered_at": "2026-12-27",
                "verification": verification,
            })
            encoded = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode()
            for folder in (BASE / "sources", PUBLIC):
                artifacts[folder / (slug + ".lean")] = source
            for folder in (BASE / "receipts", PUBLIC):
                artifacts[folder / (slug + ".json")] = encoded
    batch = {"version": 1, "items": records}
    artifacts[PROJECT / "verified.json"] = (json.dumps(batch, ensure_ascii=False, indent=2) + "\n").encode()
    return artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", required=True, type=Path)
    parser.add_argument("--write", action="store_true", help="Write the TLCA 1 batch and its evidence")
    args = parser.parse_args()
    artifacts = verify(args.lean)
    for path, data in artifacts.items():
        if args.write:
            path.write_bytes(data)
        elif path.name in {slug + ".json" for slug, *_ in TARGETS}:
            actual = json.loads(path.read_bytes())
            expected = json.loads(data)
            for field in ("checked_at", "lean_build"):
                actual.pop(field)
                expected.pop(field)
            if actual != expected:
                raise ValueError(f"Receipt drift: {path}")
        elif path.read_bytes() != data:
            raise ValueError(f"Source or catalog drift: {path}")
    print(f"Verified {len(TARGETS)} theorems. Reviewed deprecations are listed in the receipts.")


if __name__ == "__main__":
    main()
