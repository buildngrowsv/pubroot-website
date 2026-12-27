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
        self.assertEqual(len(rows), 4)
        self.assertEqual(len({row["source_url"] for row in rows}), 4)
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

    def test_reject_unexpected_assumption(self):
        def diagnostic(data):
            return json.dumps({"severity": "information", "data": data})
        name = logic.PREFIX + ".consistency"
        with self.assertRaisesRegex(ValueError, "Unexpected transitive axioms"):
            logic.check_target([diagnostic("type"), diagnostic(f"'{name}' depends on axioms: [sorryAx]")],
                               name, "type", [])

if __name__ == "__main__":
    unittest.main()
