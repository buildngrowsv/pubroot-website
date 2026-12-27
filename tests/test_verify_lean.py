"""Run with PUBROOT_LEAN pointing to a trusted Lean 4.37.1 executable."""

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import verify_lean


TARGET = "Pubroot.sumFirstOdds"


@unittest.skipUnless(os.environ.get("PUBROOT_LEAN"), "Set PUBROOT_LEAN for real Lean checks")
class LeanChecks(unittest.TestCase):
    def setUp(self):
        self.lean = Path(os.environ["PUBROOT_LEAN"])
        self.proof = verify_lean.PROOFS / "NaturalSums.lean"

    def test_induction(self):
        digest = hashlib.sha256(self.proof.read_bytes()).hexdigest()
        receipt = verify_lean.verify(self.lean, self.proof, TARGET, digest)
        self.assertEqual(receipt["source_sha256"], digest)
        self.assertEqual(receipt["declarations"], [{"name": TARGET, "axioms": []}])
        self.assertEqual(receipt["status"], "verified")

    def test_wrong_digest(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            verify_lean.verify(self.lean, self.proof, TARGET, "0" * 64)

    def test_bad_proofs(self):
        cases = [
            ("theorem Pubroot.other : True := trivial", "Lean failed:.*sumFirstOdds"),
            ("def Pubroot.sumFirstOdds : Nat := 1", "Expected a theorem"),
            ("theorem Pubroot.sumFirstOdds : False := by rfl", "Lean failed:.*rfl"),
            ("theorem Pubroot.sumFirstOdds : False := by sorry", "self-contained"),
            ("theorem Pubroot.sumFirstOdds : False := by admit", "self-contained"),
            ("theorem Pubroot.sumFirstOdds : False := missingLemma", "Lean failed:.*missingLemma"),
            ("import Mathlib\ntheorem Pubroot.sumFirstOdds : True := trivial", "self-contained"),
            ("axiom helper : False\ntheorem Pubroot.sumFirstOdds : False := helper", "self-contained"),
            (
                "theorem helper : True = True := propext Iff.rfl\n"
                "theorem Pubroot.sumFirstOdds : True = True := helper",
                "zero transitive axioms.*propext",
            ),
        ]
        with tempfile.TemporaryDirectory() as directory:
            proof = Path(directory).resolve() / "Test.lean"
            for text, error in cases:
                with self.subTest(proof=text), patch.object(verify_lean, "PROOFS", proof.parent):
                    proof.write_text(text, encoding="utf-8")
                    digest = hashlib.sha256(proof.read_bytes()).hexdigest()
                    with self.assertRaisesRegex(ValueError, error):
                        verify_lean.verify(self.lean, proof, TARGET, digest)


if __name__ == "__main__":
    unittest.main()
