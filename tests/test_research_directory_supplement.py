import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import research_directory_supplement as supplement


class SupplementTests(unittest.TestCase):
    def setUp(self):
        self.rows = supplement.records(supplement.ROOT, [])
        self.row = self.rows[0]
        self.doi = self.row["doi"]
        self.work = {
            "id": "https://openalex.org/W123",
            "doi": self.row["source_url"].lower(),
            "is_retracted": False,
            "locations": [{
                "landing_page_url": self.row["verification"]["evidence_url"],
                "version": "publishedVersion", "license": "cc-by",
                "is_published": True, "is_oa": True,
            }],
        }

    def test_editorial_status_and_credit(self):
        for row in self.rows:
            self.assertEqual(row["kind"], "Conference paper")
            self.assertEqual(row["summary_by"], "Pubroot AI")
            self.assertFalse(row["pubroot_journal_review"])
            self.assertEqual(row["verification"]["status"], "not_checked")
            self.assertEqual(row["source_url"], "https://doi.org/" + row["doi"])
            self.assertEqual(row["license_url"], supplement.LICENSE)
            self.assertTrue(row["authors"])
            self.assertFalse(row["source_excerpt"])

    def test_duplicate_doi_and_title(self):
        for existing in ({"title": "Different title", "doi": self.doi.lower()},
                         {"title": self.row["title"].upper() + "."}):
            with self.assertRaisesRegex(ValueError, "Duplicate supplement"):
                supplement.records(supplement.ROOT, [existing])

    def test_published_location_must_match(self):
        supplement.published_location(self.doi, self.work)
        for retracted in (True, None):
            with self.assertRaisesRegex(ValueError, "flagged OpenAlex"):
                supplement.published_location(self.doi, dict(self.work, is_retracted=retracted))
        for change in ({"version": "submittedVersion"}, {"license": None}, {"is_oa": False},
                       {"landing_page_url": "https://example.com"}):
            location = dict(self.work["locations"][0], **change)
            with self.assertRaises(ValueError):
                supplement.published_location(self.doi, dict(self.work, locations=[location]))

    def test_changed_author_credit_requires_review(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / supplement.FOLDER).mkdir(parents=True)
            for path in (supplement.NOTES, Path("agent-index.json")):
                (root / path).write_bytes((supplement.ROOT / path).read_bytes())
            snapshot = json.loads((supplement.ROOT / supplement.SNAPSHOT).read_text())
            snapshot["records"][0]["authors"] = ["Unverified credit"]
            (root / supplement.SNAPSHOT).write_text(json.dumps(snapshot))
            with self.assertRaisesRegex(ValueError, "Review source changes"):
                supplement.records(root, [])

    def test_withdrawal_notice_and_incomplete_volume_stop_crawl(self):
        with self.assertRaisesRegex(ValueError, "flagged source"):
            supplement.publisher_record(self.doi, self.row["title"], "<p>Withdrawn by the authors</p>")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            supplement.discover("<html></html>")
