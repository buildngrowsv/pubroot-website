"""Test the pinned source archive plus per-declaration receipts for the G3 replay."""
import hashlib
import json
import unittest
from pathlib import Path

from scripts import external_lean_logic as logic


class G3Evidence(unittest.TestCase):
    def test_complete_source_and_bound_receipts(self):
        source = logic.reviewed_sources()
        self.assertEqual(len(source), 2)
        rows = json.loads((logic.PROJECT / "verified.json").read_bytes())["items"]
        self.assertEqual([row["slug"] for row in rows], [target[0] for target in logic.TARGETS])
        self.assertEqual(len({row["source_url"] for row in rows}), len(rows))
        self.assertEqual(len({row["verification"]["declaration"] for row in rows}), len(rows))
        index = json.loads((logic.BASE / "verified.json").read_bytes())["items"]
        self.assertEqual([row for row in index if row["revision"] == logic.UPSTREAM_REVISION], rows)
        for row in rows:
            check = row["verification"]
            receipt = json.loads((logic.PUBLIC / Path(check["receipt_url"]).name).read_bytes())
            data = (logic.PUBLIC / Path(check["evidence_url"]).name).read_bytes()
            self.assertEqual(data, source[row["proof_path"]])
            self.assertEqual(hashlib.sha256(data).hexdigest(), check["source_sha256"])
            self.assertEqual(receipt["source_sha256"], check["source_sha256"])
            self.assertEqual(receipt["revision"], row["revision"])
            self.assertEqual(receipt["upstream_url"], row["proof_url"])
            self.assertEqual(receipt["declarations"], [{"name": check["declaration"], "axioms": check["axioms"]}])
            line = int(row["proof_url"].split("#L")[1])
            kind = logic.declaration_kind(data, line, check["declaration"].split(".")[-1])
            self.assertEqual(check.get("declaration_kind", "Theorem"), kind)
            self.assertEqual(receipt.get("declaration_kind", "Theorem"), kind)
            self.assertTrue(receipt["statement"].startswith(check["declaration"] + " ") or
                            receipt["statement"].startswith(check["declaration"] + "\n"))

    def test_transformer_witness_types_and_exact_declaration(self):
        for slug, witness in [("g3-disjunction-inversion", "DerivT (B :: Δ) C"),
                              ("g3-bounded-contraction", "DerivT (X :: Δ) C")]:
            receipt = json.loads((logic.BASE / "receipts" / (slug + ".json")).read_bytes())
            self.assertIn(witness, receipt["statement"])
            self.assertIn("≤ d.sizeT", receipt["statement"])
        with self.assertRaisesRegex(ValueError, "Unexpected declaration location"):
            logic.declaration_kind(b"def invOrExtra : True := trivial", 1, "invOr")

    def test_reject_unexpected_assumption(self):
        def diagnostic(data):
            return json.dumps({"severity": "information", "data": data})
        name = logic.PREFIX + ".consistency"
        with self.assertRaisesRegex(ValueError, "Unexpected transitive axioms"):
            logic.check_target([diagnostic("type"), diagnostic(f"'{name}' depends on axioms: [sorryAx]")],
                               name, "type", [])

if __name__ == "__main__":
    unittest.main()
