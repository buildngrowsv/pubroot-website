import unittest
from shutil import copytree
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts import research_directory as directory
from scripts import research_directory_journals as journals


class FixtureSource:
    def __init__(self):
        self.revision = "a" * 40
        self.proof = b"-- Authors: Pat\npublic theorem Example : True := by trivial"
        self.public = True

    def json(self, path):
        if path == "owner/repo":
            return {"full_name": path, "visibility": "public", "private": not self.public,
                    "default_branch": "main"}
        if path.endswith("/commits/main"):
            return {"sha": self.revision}
        return [{"type": "file", "path": "proof/Main.lean"},
                {"type": "file", "path": "proof/New.lean"}]

    def get(self, url):
        return self.proof


class ResearchDirectoryTest(unittest.TestCase):
    def setUp(self):
        self.client = FixtureSource()
        self.item = {
            "slug": "example", "title": "Example", "summary": "A proof",
            "authors": ["Pat"], "topic": "Math", "published": "", "source_title": "Project",
            "source": "proof/Main.lean", "proof": "proof/Main.lean",
            "declaration": "Example", "scope": "Only Example",
        }
        self.sources = {"owner/repo": {"directory": "proof", "organization": "Example",
                                       "items": [self.item]}}

    def test_discovery_and_refresh(self):
        first = directory.crawl(self.client, self.sources, {})
        self.assertEqual([c["path"] for c in first["candidates"]], ["proof/New.lean"])
        self.client.revision = "b" * 40
        second = directory.crawl(self.client, self.sources, first["records"])
        record = second["records"]["example"]
        self.assertEqual(record["discovered_at"], first["records"]["example"]["discovered_at"])
        self.assertEqual(record["revision"], self.client.revision)
        item = directory.external_item(self.item, self.sources["owner/repo"], record)
        self.assertTrue(item["proof_url"].endswith("/proof/Main.lean#L2"))
        self.assertEqual(item["verification"]["status"], "not_checked")
        self.client.proof += b"\n-- new content"
        with self.assertRaisesRegex(ValueError, "Evidence changed"):
            directory.crawl(self.client, self.sources, first["records"])

    def test_reject_private_duplicate_and_unsafe_paths(self):
        self.client.public = False
        with self.assertRaisesRegex(ValueError, "Not a public source"):
            directory.crawl(self.client, self.sources, {})
        self.sources["owner/repo"]["items"].append(dict(self.item, slug="copy"))
        with self.assertRaisesRegex(ValueError, "Duplicate proof"):
            directory.validate_sources(self.sources)
        self.item["source"] = "../outside"
        with self.assertRaisesRegex(ValueError, "Invalid path"):
            directory.validate_sources(self.sources)

    def test_reject_incomplete_or_misattributed_proofs(self):
        for proof in [b"-- Authors: Pat\ntheorem Example : True := by sorry",
                      b"-- Authors: Pat\ntheorem Other : True := by trivial",
                      b"-- Authors: Other\ntheorem Example : True := by trivial"]:
            self.client.proof = proof
            with self.assertRaises(ValueError):
                directory.crawl(self.client, self.sources, {})

    def test_discovery_scoped_to_new_manuscripts(self):
        group = {"title_terms": ["Ramsey"], "items": [{"source": "preprints/known/README.md"}]}
        catalog = b"""&emsp;[Ramsey result](preprints/known/paper.pdf)
&emsp;[New Ramsey result](preprints/new/paper.pdf)
&emsp;[Other](preprints/other/paper.pdf)
&emsp;[Ramsey](https://example.org/file.pdf)
"""
        self.assertEqual(directory.discover_papers(group, catalog),
                         {"preprints/new/paper.pdf": "New Ramsey result"})

    def test_invalid_receipt(self):
        proof = (directory.ROOT / "research/lean/NaturalSums.lean").read_bytes()
        receipt = directory.read_json(directory.ROOT / "research/receipts/natural-sums.json")
        with self.assertRaises(ValueError):
            directory.local_item(proof + b" ", receipt)
        for field, value in [("declarations", []), ("status", "failed"), ("source", "wrong")]:
            with self.assertRaises(ValueError):
                directory.local_item(proof, dict(receipt, **{field: value}))

    def test_related_check_drift(self):
        proof = (directory.ROOT / "research/lean/HypercubeSquare.lean").read_bytes()
        receipt = directory.read_json(directory.ROOT / "research/receipts/hypercube-square.json")
        spec = {"source": "HypercubeSquare.lean", "declaration": "Pubroot.cubeSquareWitness",
                "receipt_file": "hypercube-square.json"}
        check = directory.checked_lean(proof, receipt, **spec)
        self.assertEqual(check["status"], "pubroot_checked")
        with self.assertRaises(ValueError):
            directory.checked_lean(proof + b" ", receipt, **spec)
        for field, value in [("source_sha256", "0" * 64), ("status", "failed"),
                             ("declarations", [{"name": "Pubroot.other", "axioms": []}]),
                             ("declarations", [{"name": spec["declaration"], "axioms": ["propext"]}])]:
            with self.assertRaises(ValueError):
                directory.checked_lean(proof, dict(receipt, **{field: value}), **spec)

    def test_offline_build_and_static_assets(self):
        root = directory.ROOT
        sources = directory.read_json(root / "research/sources.json")
        snapshot = directory.read_json(root / "research/snapshot.json")
        with TemporaryDirectory() as tmp:
            destination = Path(tmp)
            copytree(root / "research/supplement", destination / "research/supplement")
            copytree(root / "research/external-lean", destination / "research/external-lean")
            if (root / "research/editorial").is_dir():
                copytree(root / "research/editorial", destination / "research/editorial")
            for asset in (root / "_site_theme/static/research-proof").iterdir():
                directory.write(destination / "_site_theme/static/research-proof" / asset.name, asset.read_bytes())
            for file in ["agent-index.json", "research/lean/NaturalSums.lean", "research/receipts/natural-sums.json",
                         "research/journals.json", "research/journal-notes.json", "research/editorial.json",
                         "research/first-1000.json",
                         "research/lean/HypercubeSquare.lean", "research/receipts/hypercube-square.json",
                         "_site_theme/content/research/_index.md"]:
                directory.write(destination / file, (root / file).read_bytes())
            directory.build(destination, sources, snapshot)
            for path in ["data/research.json", "data/research_related.json", "static/research-index.json",
                         "static/research-proof/NaturalSums.lean", "static/research-proof/natural-sums.json",
                         "static/research-proof/HypercubeSquare.lean", "static/research-proof/hypercube-square.json",
                         "content/research/_index.md"]:
                self.assertEqual((destination / "_site_theme" / path).read_bytes(),
                                 (root / "_site_theme" / path).read_bytes())
            items = directory.read_json(destination / "_site_theme/data/research.json")["items"]
            for item in items:
                page = "_site_theme/content/research/" + item["slug"] + ".md"
                self.assertEqual((destination / page).read_bytes(), (root / page).read_bytes())
                if item["source_type"] in ("github", "paper") and item["kind"] not in ("Journal article", "Conference paper"):
                    self.assertIn(item["revision"], item["proof_url"])
                    self.assertNotEqual(item["verification"]["status"], "pubroot_checked")
                    self.assertFalse(item["verification"]["receipt_url"])
            approved = directory.read_json(root / "research/first-1000.json")
            published = [item for item in items if item["kind"] == "Journal article"]
            self.assertEqual([item["doi"] for item in published], approved)
            self.assertEqual(len(approved), 1000)
            self.assertTrue(all(item["summary_by"] == "Pubroot AI" and not item["pubroot_journal_review"]
                                for item in published))
            self.assertFalse((destination / "_site_theme/content/research/doi-10-5070-c65365553.md").exists())
            directory.build(destination, sources, snapshot, check=True)
            reserved = destination / "_site_theme/content/research/reserved.md"
            reserved.write_text("---\ntype: research\nresearch_id: reserved\n---\n")
            with self.assertRaisesRegex(ValueError, "Unexpected directory page"):
                directory.build(destination, sources, snapshot, check=True)
            hypercube = next(item for item in items if item["slug"] == "hypercube-ramsey-number")
            self.assertEqual(hypercube["verification"]["status"], "not_checked")
            self.assertEqual(hypercube["related_checks"][0]["declaration"], "Pubroot.cubeSquareWitness")

    def test_approval_fails_closed(self):
        root = directory.ROOT
        items = directory.read_json(root / "_site_theme/data/research.json")["items"]
        approved = directory.read_json(root / "research/first-1000.json")
        with TemporaryDirectory() as tmp:
            destination = Path(tmp)
            for invalid in (approved[:-1], approved[:-1] + approved[:1], approved[:-1] + ["missing"]):
                directory.write(destination / "research/first-1000.json", directory.encode(invalid))
                with self.assertRaises(ValueError):
                    directory.public_items(destination, items)

    def test_journal_sources_and_deduplication(self):
        snapshot = directory.read_json(directory.ROOT / "research/journals.json")
        notes = directory.read_json(directory.ROOT / "research/journal-notes.json")
        items, _ = journals.entries(snapshot, notes)
        self.assertGreaterEqual(len(items), 1000)
        self.assertEqual(len(items), len({item["doi"] for item in items}))
        self.assertEqual(len(items), len({item["slug"] for item in items}))
        repeated = dict(snapshot, records=list(reversed(snapshot["records"])) + snapshot["records"][:2])
        rerun, excluded = journals.entries(repeated, notes)
        self.assertEqual(excluded["duplicate"], 2)
        self.assertEqual(rerun, items)
        for item in items:
            self.assertTrue(item["authors"])
            self.assertEqual(item["source_url"], "https://doi.org/" + item["doi"])
            self.assertEqual(item["verification"]["status"], "not_checked")
            self.assertFalse(item["proof_url"])
            self.assertFalse(item["verification"]["receipt_url"])
            self.assertFalse(item["summary"] and item["source_excerpt"])
            if item["summary_kind"] == "editorial":
                self.assertEqual(item["summary"], notes[item["doi"]])
            if item["summary_kind"] == "excerpt":
                self.assertLessEqual(len(item["source_excerpt"].split()), 20)
                self.assertEqual(journals.source_excerpt(item["source_excerpt"]), item["source_excerpt"])
            if item["summary_kind"] == "metadata":
                self.assertFalse(item["summary"] or item["source_excerpt"])

    def test_multiple_editorial_collections_and_conflicts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, note in [("journal-notes.json", {}), ("editorial.json", {}),
                               ("editorial/math.json", {"one": "A note."}),
                               ("editorial/geometry.json", {"two": "Another note."})]:
                directory.write(root / "research" / name, directory.encode(note))
            self.assertEqual(len(directory.editorial_notes(root)), 2)
            directory.write(root / "research/editorial/duplicate.json", directory.encode({"one": "Conflict."}))
            with self.assertRaisesRegex(ValueError, "Duplicate editorial note"):
                directory.editorial_notes(root)

    def test_excerpts_reject_truncation_or_markup(self):
        self.assertEqual(journals.source_excerpt("We prove a new bound for planar graphs."), "We prove a new bound for planar graphs.")
        for text in ["We prove a new bound for planar graphs",
                     "We prove that this inequality holds for every graph.",
                     "We prove a new bound of $n$ for planar graphs.",
                     "We establish a bound in the first case and show that the bound is much tighter for a wide range of inputs."]:
            self.assertFalse(journals.source_excerpt(text))

    def test_journal_scope_and_provenance(self):
        snapshot = directory.read_json(directory.ROOT / "research/journals.json")
        row = snapshot["records"][0]
        for title in ("Cryptography", "Epidemiology", "Computer security"):
            items, excluded = journals.entries(dict(snapshot, records=[dict(row, title=title)]))
            self.assertEqual(items, [])
            self.assertEqual(excluded["outside scope"], 1)
        for field, value in [("doi", "bad"), ("license", "unknown"), ("openalex", "http://example.com")]:
            with self.assertRaises(ValueError):
                journals.entries(dict(snapshot, records=[dict(row, **{field: value})]))
