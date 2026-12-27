"""Check a reviewed, self-contained Lean proof. Lean can execute code. No sandbox."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PROOFS = ROOT / "research" / "lean"
LEAN_VERSION = "4.37.1"


def run_lean(lean: Path, directory: Path, *args: str) -> str:
    result = subprocess.run(
        [str(lean), *args],
        cwd=directory,
        env={"PATH": "/usr/bin:/bin", "HOME": str(directory), "LC_ALL": "C"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    if result.returncode or result.stderr:
        raise ValueError(f"Lean failed: {result.stderr or result.stdout}")
    return result.stdout


def verify(lean: Path, source: Path, target: str, trusted_sha256: str) -> dict:
    if not lean.is_absolute():
        raise ValueError("Provide the absolute path to a trusted Lean binary")
    source = source.resolve(strict=True)
    if source.suffix != ".lean" or source.parent != PROOFS:
        raise ValueError("Expected a local .lean file under research/lean")
    if not re.fullmatch(r"Pubroot\.[A-Za-z][A-Za-z0-9_]*", target):
        raise ValueError("Expected a qualified Pubroot theorem name")
    data = source.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != trusted_sha256:
        raise ValueError("Source differs from the reviewed SHA-256")
    proof = data.decode("utf-8")
    if re.search(r"\b(import|module|prelude|axiom|axioms|sorry|sorryAx|admit|native_decide)\b", proof):
        raise ValueError("Only self-contained, axiom-free Lean core proofs are accepted")

    # Check the exact bytes hashed above. Never load project modules or run Lake.
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        version = run_lean(lean, directory, "--version").strip()
        if not version.startswith(f"Lean (version {LEAN_VERSION},"):
            raise ValueError(f"Expected Lean {LEAN_VERSION}, got {version}")
        checks = f"\n#print {target}\n#print axioms {target}\n"
        (directory / "Proof.lean").write_bytes(data + checks.encode())
        output = run_lean(lean, directory, "--json", "-j1", "-M1024", "Proof.lean")

    messages = [json.loads(line) for line in output.splitlines()]
    if len(messages) != 2 or any(msg["severity"] != "information" for msg in messages):
        raise ValueError(f"Expected only the two theorem checks: {output}")
    declaration, axioms = (msg["data"] for msg in messages)
    if not declaration.startswith(f"theorem {target} "):
        raise ValueError(f"Expected a theorem named {target}")
    if axioms != f"'{target}' does not depend on any axioms":
        raise ValueError(f"Expected zero transitive axioms, got: {axioms}")
    return {
        "schema_version": 1,
        "status": "verified",
        "lean_version": LEAN_VERSION,
        "lean_build": version,
        "source": source.relative_to(ROOT).as_posix(),
        "source_sha256": digest,
        "declarations": [{"name": target, "axioms": []}],
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "verifier": "scripts/verify_lean.py",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean", type=Path, required=True, help="Absolute path to trusted Lean 4.37.1")
    parser.add_argument("--trusted-sha256", required=True, help="Digest of previously reviewed local source")
    parser.add_argument("source", type=Path)
    parser.add_argument("target")
    args = parser.parse_args()
    try:
        receipt = verify(args.lean, args.source, args.target, args.trusted_sha256)
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
