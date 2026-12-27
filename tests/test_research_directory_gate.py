from copy import deepcopy
import unittest

from scripts import research_directory_gate as gate


class TestResearchGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        items, _ = gate.collect(gate.ROOT, gate.read_json(gate.ROOT / "research/sources.json"),
                                gate.read_json(gate.ROOT / "research/snapshot.json"))
        cls.index = {"version": 1, "items": items}
        cls.snapshot = gate.read_json(gate.ROOT / "research/journals.json")
        cls.pins = gate.read_json(gate.PIN)
        cls.notes = gate.editorial_notes(gate.ROOT)

    def setUp(self):
        self.item = deepcopy(next(row for row in self.index["items"] if row.get("summary_kind") == "editorial"))
        self.doi = self.item["doi"]
        self.source = deepcopy(next(row for row in self.snapshot["records"] if row["doi"] == self.doi))
        self.pin = deepcopy(self.pins["records"][self.doi])
        self.date = gate.date.fromisoformat(self.snapshot["indexed"])

    def test_offline_publication_gate(self):
        report = gate.audit(self.index, self.snapshot, self.pins, self.notes)
        self.assertTrue(report["passed"])
        self.assertGreaterEqual(report["eligible_doi_drafts"], gate.MINIMUM)
        self.assertEqual(report["eligible_doi_drafts"], sum(report["by_journal"].values()))
        self.assertEqual(report["journal_publications_by_pubroot"], 0)
        approved = gate.public_items(gate.ROOT, self.index["items"])
        self.assertEqual(approved, gate.read_json(gate.ROOT / "_site_theme/static/research-index.json")["items"])
        self.assertEqual(report["eligible_doi_drafts"], gate.MINIMUM)
        self.assertEqual(self.notes.keys(), set(gate.read_json(gate.ROOT / "research/first-1000.json")))
        self.assertEqual(len(self.index["items"]), report["eligible_doi_drafts"]
                         + sum(report["other_rows"].values()) + len(report["excluded_rows"]))

    def test_retracted_or_changed_metadata_never_counts(self):
        self.assertFalse(gate.candidate_problems(self.item, self.source, self.pin, self.date))
        for key, value in (("is_retracted", True), ("license", "unknown"),
                           ("record_sha256", "0" * 64), ("version", "submittedVersion")):
            bad = dict(self.pin, **{key: value})
            self.assertTrue(gate.candidate_problems(self.item, self.source, bad, self.date))
        for key, value in (("authors", []), ("source_url", "https://example.com"),
                           ("summary", "A paper on cryptography."), ("published", "2050-01-01")):
            bad = dict(self.item, **{key: value})
            self.assertTrue(gate.candidate_problems(bad, self.source, self.pin, self.date))

    def test_duplicate_identifier_stops_release(self):
        duplicate = dict(self.index, items=[self.item, self.item])
        with self.assertRaisesRegex(ValueError, "Duplicate DOI"):
            gate.audit(duplicate, self.snapshot, self.pins, self.notes)

    def test_similar_titles_are_flagged_without_inventing_duplicates(self):
        rows = [{"title": "A very long paper on graph theory", "doi": "one"},
                {"title": "A very long paper on graph theory II", "doi": "two"},
                {"title": "A distinct paper on graph theory", "doi": "three"}]
        self.assertEqual(gate.near_duplicates(rows), [["one", "two"]])

    def test_short_summary_is_excluded(self):
        item = dict(self.item, summary="Thin.")
        result = gate.audit(dict(self.index, items=[item]), self.snapshot, self.pins, {self.doi: "Thin."})
        self.assertFalse(result["passed"])
        self.assertEqual(result["eligible_doi_drafts"], 0)
        self.assertIn("missing or thin original summary", result["excluded_rows"][self.doi])
