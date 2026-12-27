import unittest
from scripts.research_slate import slate, audit, read_json, ROOT, PIN, editorial_notes


class TestSlate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = read_json(ROOT / "_site_theme/static/research-index.json")
        cls.report = audit(cls.index, read_json(ROOT / "research/journals.json"), read_json(PIN), editorial_notes(ROOT))

    def test_known_sources_only(self):
        result = slate(self.index, self.report)
        queue = {r["doi"] for r in result["queue"]}
        self.assertEqual(len(queue), 1000)
        self.assertTrue(queue.isdisjoint(result["reserve_dois"]))
        self.assertTrue(queue.isdisjoint(self.report["excluded_rows"]))
        self.assertTrue(all(r["lean_status"] == "not_checked" for r in result["queue"]))
        other = slate(dict(self.index, items=list(reversed(self.index["items"]))), self.report)
        self.assertEqual(result["queue"], other["queue"])

    def test_no_filler_on_error(self):
        with self.assertRaises(ValueError):
            slate(self.index, dict(self.report, passed=False))
        with self.assertRaises(ValueError):
            slate(self.index, self.report, self.report["eligible_doi_drafts"] + 1)
