"""Recheck reviewed upstream Lean modules in a private macOS sandbox.

No downloads, package builders or scripts from upstream projects are run.
Only exact reviewed hashes, declaration names and statements are accepted.
"""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "research/external-lean"
PUBLIC = ROOT / "_site_theme/static/research-proof"
REVISION = "6be762c4573d467cf3159beda61a8e74cc269a36"
UPSTREAM = "https://github.com/leanprover/lean4/blob/" + REVISION
LEAN_VERSION = "4.37.1"
LICENSE_SHA256 = "8b28515ffffc5c0fe2807d8ae3735b00b324d9b7ce807dd63ff6ac8922fbce7e"
STANDARD_AXIOMS = ["propext", "Classical.choice", "Quot.sound"]

# File hashes pin the entire source, including module imports, copyright and proofs.
MODULES = {
    "Nat_Coprime": "05b67b9e50bb0b92ba80dc4a8074580c14a8bdcdbdc150486f4796d104c8426a",
    "Nat_Lcm": "c4accc5e10306750e0c990d43eebf4b02bf8444bb3a56be6c4aef663bcf5018c",
    "Nat_ExtendedGcd": "e23647c75d22cfb3124f0498209a6ad3a784745cc4f2fda7e70d6ce62845bc7c",
    "Nat_Sqrt_Lemmas": "e0527b1ac296129fc01678ef43aef51a170e31f728f1d5747cdb8092a3b6ecdb",
}

# Each expected signature is the exact pretty-printed type from the pinned build.
THEOREMS = [
    (
        "lean-coprime-cancellation", "Nat_Coprime", "Nat.Coprime.dvd_of_dvd_mul_left", 42,
        "Coprime cancellation in a product",
        "If k and m are coprime and k divides m × n, then k divides n. The proof applies to all natural numbers k, m and n.",
        "Nat.Coprime.dvd_of_dvd_mul_left {k m n : Nat} (H1 : k.Coprime m) (H2 : k ∣ m * n) : k ∣ n",
    ),
    (
        "lean-gcd-lcm-product", "Nat_Lcm", "Nat.gcd_mul_lcm", 38,
        "The GCD–LCM product identity",
        "For every pair of natural numbers, including zero, the product of their greatest common divisor and least common multiple equals the product of the two numbers.",
        "Nat.gcd_mul_lcm (m n : Nat) : m.gcd n * m.lcm n = m * n",
    ),
    (
        "lean-coprime-factorization", "Nat_Coprime", "Nat.exists_coprime", 71,
        "Factoring out the greatest common divisor",
        "Any two natural numbers can be written as their greatest common divisor times two coprime factors. This includes the case where both inputs are zero.",
        "Nat.exists_coprime (m n : Nat) : ∃ m' n', m'.Coprime n' ∧ m = m' * m.gcd n ∧ n = n' * m.gcd n",
    ),
    (
        "lean-lcm-characterization", "Nat_Lcm", "Nat.lcm_eq_iff", 150,
        "Characterizing the least common multiple",
        "A natural number is the least common multiple of two inputs exactly when it is a common multiple and divides every common multiple.",
        "Nat.lcm_eq_iff {n m l : Nat} : n.lcm m = l ↔ n ∣ l ∧ m ∣ l ∧ ∀ (c : Nat), n ∣ c → m ∣ c → l ∣ c",
    ),
    (
        "lean-bezout-identity", "Nat_ExtendedGcd", "Nat.extendedGcd_bezout", 128,
        "Bézout’s identity for the extended Euclidean algorithm",
        "For every pair of natural numbers, the signed coefficients returned by Lean’s extended Euclidean algorithm express their greatest common divisor as an integer linear combination of the inputs.",
        "Nat.extendedGcd_bezout (a b : Nat) : ↑(a.gcd b) = ↑a * (a.extendedGcd b).coeffA + ↑b * (a.extendedGcd b).coeffB",
    ),
    (
        "lean-integer-sqrt-lower", "Nat_Sqrt_Lemmas", "Nat.sqrt_le", 97,
        "Lower bound for the integer square root",
        "For every natural number n, the square of Lean’s integer square root is at most n. This is the lower inequality in the integer square root specification.",
        "Nat.sqrt_le (n : Nat) : n.sqrt * n.sqrt ≤ n",
    ),
    (
        "lean-integer-sqrt-upper", "Nat_Sqrt_Lemmas", "Nat.lt_succ_sqrt", 99,
        "Upper bound for the integer square root",
        "For every natural number n, the square of one plus Lean’s integer square root is strictly greater than n. This is the upper inequality in the integer square root specification.",
        "Nat.lt_succ_sqrt (n : Nat) : n < n.sqrt.succ * n.sqrt.succ",
    ),
]


def read_pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unreviewed bytes in {path}")
    return data


def run(lean: Path, work: Path, *args: str, timeout=60) -> list:
    # No shell, user environment, network, subprocesses or writes outside this run.
    # The official binary and bundled Init modules are the trusted toolchain.
    root = lean.parent.parent
    profile = f"""
        (version 1)
        (allow default)
        (deny network*)
        (deny process-fork)
        (deny process-exec)
        (allow process-exec (literal "{lean}"))
        (deny file-read-data
            (require-all (subpath "/Users") (require-not (subpath "{root}"))))
        (deny file-write*)
        (allow file-write* (subpath "{work}"))
    """
    result = subprocess.run(
        ["/usr/bin/sandbox-exec", "-p", profile, str(lean), *args],
        cwd=work, timeout=timeout, capture_output=True, encoding="utf-8",
        stdin=subprocess.DEVNULL,
        env={"PATH": "/usr/bin:/bin", "HOME": str(work), "LEAN_PATH": str(work), "LC_ALL": "C"},
    )
    if result.returncode or result.stderr:
        raise ValueError(f"Lean failed: {result.stderr or result.stdout}")
    return result.stdout.splitlines()


def check_messages(output: list, name: str, signature: str) -> list:
    messages = [json.loads(line) for line in output]
    if len(messages) != 2 or any(m["severity"] != "information" for m in messages):
        raise ValueError("Expected exactly two successful Lean diagnostics")
    actual, assumptions = (m["data"] for m in messages)
    if actual != signature:
        raise ValueError(f"Statement mismatch for {name}: {actual}")
    expected = f"'{name}' depends on axioms: [{', '.join(STANDARD_AXIOMS)}]"
    if assumptions != expected:
        raise ValueError(f"Unexpected transitive axioms: {assumptions}")
    return STANDARD_AXIOMS.copy()


def verify(lean: Path) -> dict:
    lean = lean.resolve(strict=True)
    if lean.name != "lean" or any(char in str(lean) for char in '"\\\n'):
        raise ValueError("Expected the trusted, official Lean executable")
    license_text = read_pinned(BASE / "LICENSE", LICENSE_SHA256)
    source_files = {
        slug: read_pinned(BASE / "sources" / (slug + ".lean"), MODULES[module])
        for slug, module, *_ in THEOREMS
    }
    records = []
    artifacts = {PUBLIC / "lean-core-LICENSE.txt": license_text}
    checked = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    with tempfile.TemporaryDirectory(dir="/private/tmp") as temp:
        work = Path(temp)
        build, = run(lean, work, "--version")
        if not build.startswith(f"Lean (version {LEAN_VERSION},") or f"commit {REVISION}," not in build:
            raise ValueError(f"Wrong Lean build: {build}")
        compiled = set()
        for slug, module, name, line, title, summary, signature in THEOREMS:
            source = source_files[slug]
            text = source.decode("utf-8")
            if "theorem " + name[4:] not in text.splitlines()[line - 1]:
                raise ValueError(f"Unexpected declaration location: {name}")
            if module not in compiled:
                # The original file is byte-for-byte unchanged. Its prelude imports
                # only the official bundled dependencies, without importing itself.
                (work / (module + ".lean")).write_bytes(source)
                output = run(lean, work, "--json", "-j1", "-M1024", "-o",
                             module + ".olean", module + ".lean")
                if output:
                    raise ValueError(f"Unexpected diagnostics compiling {module}: {output}")
                compiled.add(module)

            # Check the fresh module in a second process, with no aggregate Init import.
            checker = f"module\nprelude\nimport {module}\n#check {name}\n#print axioms {name}\n"
            (work / "Check.lean").write_text(checker, encoding="utf-8")
            axioms = check_messages(run(lean, work, "--json", "-j1", "-M1024", "Check.lean"), name, signature)
            authors = re.search(r"^Authors: (.+)$", text, re.MULTILINE).group(1).split(", ")
            proof_path = "src/Init/Data/" + module.replace("_", "/") + ".lean"
            upstream_url = f"{UPSTREAM}/{proof_path}#L{line}"
            source_path = f"research/external-lean/sources/{slug}.lean"
            scope = f"Lean checked the full declaration {name} from the upstream Lean 4 core module. {summary}"
            receipt = {
                "schema_version": 1, "status": "verified", "source": source_path,
                "source_sha256": MODULES[module], "upstream_url": upstream_url,
                "revision": REVISION, "authors": authors, "license": "Apache-2.0",
                "license_url": f"{UPSTREAM}/LICENSE", "lean_version": LEAN_VERSION,
                "lean_build": build, "checked_at": checked, "verifier": "scripts/external_lean.py",
                "declarations": [{"name": name, "axioms": axioms}], "statement": signature,
                "scope": scope, "module_imports": re.findall(r"^(?:public )?import (.+)$", text, re.MULTILINE),
            }
            verification = {
                "status": "pubroot_checked", "scope": scope, "source_sha256": MODULES[module],
                "lean_version": LEAN_VERSION, "declaration": name, "axioms": axioms,
                "upstream_url": upstream_url, "source_path": source_path,
                "license_url": "/research-proof/lean-core-LICENSE.txt",
                "evidence_url": f"/research-proof/{slug}.lean", "receipt_url": f"/research-proof/{slug}.json",
            }
            records.append({
                "slug": slug, "title": title, "summary": summary, "authors": authors,
                "organization": "Lean FRO", "topic": "Arithmetic", "kind": "Formalization",
                "source_type": "lean_core", "source_title": f"Lean 4 core · {proof_path}",
                "source_url": upstream_url, "proof_url": upstream_url, "proof_path": proof_path,
                "revision": REVISION, "published": "2026-12-17", "discovered_at": "2026-12-27",
                "verification": verification,
            })
            encoded = (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode()
            artifacts[BASE / "receipts" / (slug + ".json")] = encoded
            artifacts[PUBLIC / (slug + ".json")] = encoded
            artifacts[PUBLIC / (slug + ".lean")] = source
    # Preserve separately checked research projects on a core-only replay.
    catalog = BASE / "verified.json"
    if catalog.exists():
        existing = json.loads(catalog.read_text(encoding="utf-8"))["items"]
        records.extend(item for item in existing if item["source_type"] != "lean_core")
    artifacts[catalog] = (json.dumps({"version": 1, "items": records},
                                                     ensure_ascii=False, indent=2) + "\n").encode()
    return artifacts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", required=True, type=Path, help="Trusted official Lean 4.37.1 executable")
    parser.add_argument("--write", action="store_true", help="Refresh receipts and public copies after every check passes")
    args = parser.parse_args()
    artifacts = verify(args.lean)
    for path, data in artifacts.items():
        if args.write:
            path.write_bytes(data)
        elif path.suffix == ".json" and path.name != "verified.json":
            actual = json.loads(path.read_bytes())
            expected = json.loads(data)
            for field in ("checked_at", "lean_build"):
                actual.pop(field)
                expected.pop(field)
            if actual != expected:
                raise ValueError(f"Receipt drift: {path}")
        elif path.read_bytes() != data:
            raise ValueError(f"Artifact drift: {path}")
    print(f"Verified {len(THEOREMS)} complete declarations across {len(MODULES)} upstream modules.")


if __name__ == "__main__":
    main()
