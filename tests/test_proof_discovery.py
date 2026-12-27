"""Check the published Lean directory and its evidence offline, without executing Lean."""

import hashlib
import json
import re
import unittest
from collections import defaultdict
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from scripts import research_directory as directory


ROOT = directory.ROOT
THEME = ROOT / "_site_theme"
PUBLIC = THEME / "static"
BASE = ROOT / "research/external-lean"


class ProofDiscovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reuse the catalogue's receipt, source hash, provenance and dependency checks.
        cls.assets = {}
        cls.records = list(directory.external_lean(ROOT, cls.assets))
        cls.projects = defaultdict(list)
        for record in cls.records:
            manifest = record["verification"].get("dependency_manifest_url")
            if manifest:
                name = Path(manifest).name.removesuffix("-manifest.json")
                cls.projects[name].append(record)

    def test_public_directory_matches_verified_declarations(self):
        index = PUBLIC / "research-index.json"
        self.assertEqual(index.read_bytes(), (THEME / "data/research.json").read_bytes())
        published = [
            item for item in directory.read_json(index)["items"]
            if item["verification"]["status"] == "pubroot_checked" and item["source_type"] != "pubroot"
        ]
        self.assertTrue(self.records)
        self.assertCountEqual(published, self.records)
        for name, payload in self.assets.items():
            with self.subTest(asset=name):
                self.assertEqual((PUBLIC / "research-proof" / name).read_bytes(), payload)

    def test_project_indexes_match_their_full_batches(self):
        for path in BASE.glob("*/verified.json"):
            with self.subTest(project=path.parent.name):
                batch = directory.read_json(path)
                self.assertEqual(batch["version"], 1)
                self.assertTrue(batch["items"])
                self.assertCountEqual(batch["items"], self.projects.get(path.parent.name, []))

    def check_archive_metadata(self, files, records):
        expected = ["LICENSE"]
        if "CITATION.cff" in files.namelist():
            expected.append("CITATION.cff")
            citation_hash = hashlib.sha256(files.read("CITATION.cff")).hexdigest()
        if "lean-toolchain" in files.namelist():
            expected.append("lean-toolchain")
            toolchain = files.read("lean-toolchain").decode().strip()
        for record in records:
            receipt = json.loads(self.assets[Path(record["verification"]["receipt_url"]).name])
            upstream = record["proof_url"].partition("#L")[0].removesuffix(record["proof_path"])
            self.assertEqual("citation_sha256" in receipt, "CITATION.cff" in expected)
            self.assertEqual("upstream_toolchain_url" in receipt, "lean-toolchain" in expected)
            if "CITATION.cff" in expected:
                self.assertEqual(receipt["citation_sha256"], citation_hash)
                self.assertEqual(receipt["upstream_citation_url"], upstream + "CITATION.cff")
            if "lean-toolchain" in expected:
                self.assertEqual(toolchain, "leanprover/lean4:v" + receipt["upstream_lean_version"])
                self.assertEqual(receipt["upstream_toolchain_url"], upstream + "lean-toolchain")
        return expected

    def test_archives_bind_every_module_and_license_to_receipts(self):
        for name, records in self.projects.items():
            with self.subTest(project=name):
                project = BASE / name
                artifacts = {
                    "dependency_manifest_url": (project / "manifest.json").read_bytes(),
                    "source_archive_url": (project / "source.zip").read_bytes(),
                    "license_url": (project / "LICENSE").read_bytes(),
                }
                manifest = json.loads(artifacts["dependency_manifest_url"])
                for record in records:
                    check = record["verification"]
                    self.assertEqual(check["dependency_count"], len(manifest))
                    for key, expected in artifacts.items():
                        self.assertEqual((PUBLIC / check[key][1:]).read_bytes(), expected, check[key])
                    # Upstream paths may include a project directory such as lean/.
                    proof_path = "/" + record["proof_path"]
                    modules = [path for path in manifest if proof_path.endswith("/" + path)]
                    self.assertEqual(len(modules), 1, record["slug"])
                    self.assertEqual(manifest[modules[0]], check["source_sha256"])

                # Inspect only the archive already matched to the published receipt hashes.
                with ZipFile(BytesIO(artifacts["source_archive_url"])) as files:
                    metadata = self.check_archive_metadata(files, records)
                    self.assertCountEqual(files.namelist(), [*manifest, *metadata])
                    self.assertEqual(files.read("LICENSE"), artifacts["license_url"])
                    for module, digest in manifest.items():
                        directory.checked_path(module)
                        self.assertEqual(hashlib.sha256(files.read(module)).hexdigest(), digest, module)

    def test_named_declaration_matches_upstream_line_and_imports(self):
        for record in self.records:
            with self.subTest(slug=record["slug"]):
                check = record["verification"]
                receipt = json.loads(self.assets[Path(check["receipt_url"]).name])
                source = self.assets[Path(check["evidence_url"]).name].decode()
                name = check["declaration"]
                imports = re.findall(r"^(?:public )?import (.+)$", source, re.M)
                self.assertEqual(receipt["module_imports"], imports)
                url, _, line = record["proof_url"].partition("#L")
                self.assertTrue(url.endswith("/" + record["proof_path"]))
                self.assertIn("/" + record["revision"] + "/", url)
                self.assertGreater(int(line), 0)
                header = source.splitlines()[int(line) - 1]
                match = re.search(r"\b(theorem|lemma|def)\s+([^\s({:\[]+)", header)
                self.assertIsNotNone(match, header)
                self.assertTrue(("." + name).endswith("." + match.group(2)), header)
                if match.group(1) == "def":
                    self.assertEqual(check["declaration_kind"], "Proof transformer")
