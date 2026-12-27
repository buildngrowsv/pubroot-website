"""Exercise the TLCA proof archive, theorem checks and public evidence binding."""

import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import external_lean_tlca as tlca


class TLCAStrongEvidence(unittest.TestCase):
    def test_bound_theorem_receipts(self):
        sources = tlca.reviewed_sources()
        self.assertEqual(len(sources), 19)
        self.assertEqual((tlca.PUBLIC / "tlca-strong-source.zip").read_bytes(),
                         (tlca.PROJECT / "source.zip").read_bytes())
        self.assertEqual((tlca.PUBLIC / "tlca-strong-manifest.json").read_bytes(),
                         (tlca.PROJECT / "manifest.json").read_bytes())
        license_bytes = (tlca.PUBLIC / "tlca-strong-LICENSE.txt").read_bytes()
        self.assertEqual(hashlib.sha256(license_bytes).hexdigest(), tlca.LICENSE_SHA256)
        rows = json.loads((tlca.PROJECT / "verified.json").read_bytes())["items"]
        self.assertEqual([row["slug"] for row in rows], [target[0] for target in tlca.TARGETS])
        self.assertEqual(len({row["source_url"] for row in rows}), len(rows))
        for row, target in zip(rows, tlca.TARGETS):
            slug, filename, line, name, _, _, statement, axioms = target
            with self.subTest(slug=slug):
                check = row["verification"]
                receipt_bytes = (tlca.BASE / "receipts" / (slug + ".json")).read_bytes()
                receipt = json.loads(receipt_bytes)
                source = (tlca.BASE / "sources" / (slug + ".lean")).read_bytes()
                self.assertEqual(source, sources[filename])
                self.assertEqual(source, (tlca.PUBLIC / (slug + ".lean")).read_bytes())
                self.assertEqual(receipt_bytes, (tlca.PUBLIC / (slug + ".json")).read_bytes())
                self.assertEqual(receipt["declarations"], [{"name": name, "axioms": axioms}])
                self.assertEqual(receipt["statement"], statement)
                self.assertEqual(receipt["revision"], tlca.UPSTREAM_REVISION)
                self.assertEqual(receipt["upstream_url"], f"{tlca.UPSTREAM}/{filename}#L{line}")
                self.assertEqual(receipt["module_imports"], tlca.imports(source))
                self.assertEqual(receipt["license_sha256"], tlca.LICENSE_SHA256)
                self.assertEqual(receipt["citation_sha256"], tlca.CITATION_SHA256)
                self.assertEqual(receipt["authors"], tlca.AUTHORS)
                self.assertEqual(receipt["declaration_kind"], "Theorem")
                self.assertEqual(len(receipt["compilation_warnings"]), 10)
                self.assertEqual(check["declaration"], name)
                self.assertEqual(check["axioms"], axioms)
                for key in ("declaration_kind", "source_sha256", "upstream_url", "scope",
                            "dependency_manifest_sha256", "source_archive_sha256", "license_sha256"):
                    self.assertEqual(check[key], receipt[key])

    def test_reject_changed_archive_before_compilation(self):
        with patch.object(tlca, "ARCHIVE_SHA256", "0" * 64), patch.object(tlca, "run") as compiler, \
                patch.object(Path, "resolve", return_value=Path("/tmp/lean")):
            with self.assertRaisesRegex(ValueError, "Unreviewed bytes"):
                tlca.verify(Path("/tmp/lean"))
            compiler.assert_not_called()

    def test_reject_definition_wrong_type_and_axiom_drift(self):
        def diagnostic(data):
            return json.dumps({"severity": "information", "data": data})

        name = "Strong.David.Peak.not_confluent"
        signature = name + " : ¬Strong.Confluent (Strong.David.Aux true)"
        theorem = diagnostic("theorem " + signature + " :=\n⋯")
        no_axioms = diagnostic(f"'{name}' does not depend on any axioms")
        tlca.check_theorem([diagnostic(signature), theorem, no_axioms], name, signature, [])
        with self.assertRaisesRegex(ValueError, "Expected a theorem"):
            tlca.check_theorem([diagnostic(signature), diagnostic("def " + signature), no_axioms],
                               name, signature, [])
        with self.assertRaisesRegex(ValueError, "Statement mismatch"):
            tlca.check_theorem([diagnostic(name + " : True"), theorem, no_axioms], name, signature, [])
        with self.assertRaisesRegex(ValueError, "Unexpected transitive axioms"):
            bad = diagnostic(f"'{name}' depends on axioms: [sorryAx]")
            tlca.check_theorem([diagnostic(signature), theorem, bad], name, signature, [])

    def test_allow_only_expected_deprecations(self):
        filename = "Strong/Basic.lean"
        warning = {"severity": "warning", "kind": "Lean.Linter.deprecatedAttr", "fileName": filename,
                   "pos": {"line": 70}, "data": "`if_pos` has been deprecated: Use `ite_eq_left` instead"}
        self.assertEqual(len(tlca.check_compilation(filename, [json.dumps(warning)])), 1)
        for change in [{"severity": "error"}, {"pos": {"line": 71}}, {"data": "uses sorry"}]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "Unexpected compilation"):
                tlca.check_compilation(filename, [json.dumps({**warning, **change})])
        with self.assertRaisesRegex(ValueError, "Unexpected compilation"):
            tlca.check_compilation(filename, [])


if __name__ == "__main__":
    unittest.main()
