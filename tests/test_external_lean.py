"""Verify the receipt binding and reject changed files or unexpected Lean diagnostics."""

import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import external_lean
from scripts import external_lean_book
from scripts import external_lean_star_battle


def diagnostic(data):
    return json.dumps({"severity": "information", "data": data})


class ExternalLean(unittest.TestCase):
    def test_star_battle_batch_pins_complete_source_and_receipts(self):
        project = external_lean_star_battle
        sources = project.reviewed_sources()
        self.assertEqual(len(sources), 5)
        items = json.loads((project.PROJECT / "verified.json").read_bytes())["items"]
        self.assertEqual(len(items), 4)
        self.assertEqual(len({item["source_url"] for item in items}), len(items))
        for item in items:
            with self.subTest(slug=item["slug"]):
                check = item["verification"]
                receipt = json.loads((project.BASE / "receipts" / (item["slug"] + ".json")).read_bytes())
                source = (external_lean.ROOT / receipt["source"]).read_bytes()
                self.assertEqual(source, sources[item["proof_path"]])
                self.assertEqual(hashlib.sha256(source).hexdigest(), check["source_sha256"])
                self.assertEqual(receipt["source_sha256"], check["source_sha256"])
                self.assertEqual(receipt["upstream_url"], item["proof_url"])
                self.assertEqual(receipt["revision"], item["revision"])
                self.assertEqual(receipt["dependency_manifest_sha256"], project.MANIFEST_SHA256)
                self.assertEqual(receipt["source_archive_sha256"], project.ARCHIVE_SHA256)
                self.assertEqual(receipt["declarations"], [{"name": check["declaration"], "axioms": check["axioms"]}])

    def test_source_and_receipt_bindings(self):
        root = external_lean.ROOT
        index = json.loads((external_lean.BASE / "verified.json").read_bytes())
        for item in index["items"]:
            with self.subTest(slug=item["slug"]):
                check = item["verification"]
                receipt = json.loads((external_lean.PUBLIC / Path(check["receipt_url"]).name).read_bytes())
                source = (root / receipt["source"]).read_bytes()
                self.assertEqual(source, (external_lean.PUBLIC / Path(check["evidence_url"]).name).read_bytes())
                self.assertEqual(hashlib.sha256(source).hexdigest(), check["source_sha256"])
                self.assertEqual(receipt["source_sha256"], check["source_sha256"])
                self.assertEqual(receipt["revision"], item["revision"])
                self.assertEqual(receipt["upstream_url"], item["proof_url"])
                self.assertEqual(receipt["declarations"], [{"name": check["declaration"], "axioms": check["axioms"]}])

    def test_changed_source_rejected_before_lean(self):
        with patch.object(external_lean, "MODULES", {key: "0" * 64 for key in external_lean.MODULES}):
            with patch.object(external_lean, "run") as compiler, patch.object(Path, "resolve", return_value=Path("/tmp/lean")):
                with self.assertRaisesRegex(ValueError, "Unreviewed bytes"):
                    external_lean.verify(Path("/tmp/lean"))
                compiler.assert_not_called()

    def test_reject_wrong_statement_and_unexpected_axioms(self):
        name = "Nat.gcd_mul_lcm"
        expected = "Nat.gcd_mul_lcm (m n : Nat) : m.gcd n * m.lcm n = m * n"
        valid = diagnostic(f"'{name}' depends on axioms: [propext, Classical.choice, Quot.sound]")
        with self.assertRaisesRegex(ValueError, "Statement mismatch"):
            external_lean.check_messages([diagnostic(name + " : True"), valid], name, expected)
        for axiom in ("sorryAx", "extra", "_native"):
            with self.subTest(axiom=axiom), self.assertRaisesRegex(ValueError, "Unexpected transitive axioms"):
                external_lean.check_messages([diagnostic(expected), diagnostic(f"'{name}' depends on axioms: [{axiom}]")],
                                             name, expected)

    def test_reviewed_book_module_set(self):
        sources = external_lean_book.reviewed_sources()
        self.assertEqual(len(sources), 41)
        for n in (58, 67):
            rows = [name for name in sources if name.startswith(f"BookRamsey/N{n}/Rows")]
            self.assertEqual(len(rows), 17)
            self.assertIn(f"BookRamsey/N{n}/Main.lean", sources)
        self.assertIn("BookRamsey/Value.lean", sources)


if __name__ == "__main__":
    unittest.main()
