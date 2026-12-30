"""Offline publication and import checks for the Wall of Shame."""

from datetime import date
import json
from pathlib import Path
from unittest import TestCase

from scripts import wall_candidates, wall_notices as archive

THEME = Path(__file__).resolve().parents[1] / "_site_theme"
WALL = json.loads((THEME / "data/wall.json").read_text())
META = json.loads((THEME / "data/wall_notices.json").read_text())


def record(number, kind, **kwargs):
    return {
        "Record ID": str(number), "Title": "Example", "Journal": "Journal",
        "RetractionNature": kind, "Reason": "Duplication of/in Image;",
        "OriginalPaperDate": "1/1/2023 0:00", "OriginalPaperDOI": "10.1000/TEST",
        "ArticleType": "Research Article;", "Notes": "", "URLS": "",
        "RetractionDate": f"1/{number}/2024 0:00", "RetractionDOI": f"10.1000/notice{number}",
        **kwargs,
    }


class TestWall(TestCase):
    def test_case_sources(self):
        seen = set()
        for case in WALL["cases"]:
            self.assertIn(case["category"], WALL["categories"])
            self.assertTrue(all(case[key].strip() for key in ("paper", "finding", "resolution", "tool")))
            sources = {case["original"], case["story"]["url"], case["evidence"]["url"]}
            self.assertEqual(len(sources), 3)
            self.assertTrue(all(url.startswith("https://") for url in sources))
            self.assertLessEqual(date.fromisoformat(case["story"]["date"]), date.fromisoformat(case["checked"]))
            self.assertEqual(case["category"] == "falsification", case["outcome"] == "Board finding")
            self.assertNotIn(case["original"].lower(), seen)
            seen.add(case["original"].lower())

    def test_all_feeds_match_counts_and_status(self):
        seen = set()
        allowed = {reason for group in META["categories"].values() for reason in group}
        for kind, feed in META["feeds"].items():
            rows = json.loads((THEME / "static" / feed["url"].lstrip("/")).read_text())
            self.assertEqual(len(rows), feed["count"])
            for row in rows:
                self.assertTrue(row["title"] and row["journal"] and row["issues"])
                self.assertEqual(archive.doi(row["doi"]), row["doi"])
                self.assertNotIn(row["doi"], seen)
                seen.add(row["doi"])
                self.assertLessEqual(row["date"], META["snapshot"])
                if kind == "flags":
                    self.assertTrue(row["analysis"].startswith(archive.BLACKLIGHT + "recipes/"))
                    self.assertNotIn("notice", row)
                    continue
                self.assertNotEqual(row["doi"], row["notice"])
                self.assertTrue(archive.doi(row["notice"]))
                self.assertTrue(set(row["issues"]) <= allowed)
                if "report" in row:
                    self.assertEqual(archive.report_url(row["report"]), row["report"])
        overlap = [case["slug"] for case in WALL["cases"]
                   if case["original"].lower().removeprefix("https://doi.org/") in seen]
        self.assertCountEqual(overlap, META["overlap"])

    def test_later_action_beats_concern_even_if_notice_lacks_a_doi(self):
        concern = record(1, "Expression of concern")
        retraction = record(2, "Retraction", Reason="Duplication of/in Image;Objections by Author(s);")
        eligible = archive.select([retraction, concern], date(2026, 1, 1))
        self.assertEqual(eligible["concerns"], [])
        self.assertTrue(eligible["retractions"][0]["objection"])
        for change in (record(3, "Reinstatement"), record(3, "Correction"),
                       record(3, "Retraction", RetractionDOI="Unavailable"),
                       record(3, "Expression of concern", Reason="EOC Lifted;Concerns/Issues about Image;")):
            result = archive.select([change, concern, retraction], date(2026, 1, 1))
            self.assertFalse(any(result.values()))

    def test_only_unannotated_linked_flags(self):
        row = {"title": "Paper", "year": "2026", "journal": "Journal", "note": "",
               "paper_link": "https://doi.org/10.1000/a", "summary": "Figure 1 has a pattern."}
        mapping = {"10.1000/a": "PMC100"}
        result = list(archive.flags([row], mapping, set()))
        self.assertEqual(result[0]["locations"], ["Figure 1"])
        self.assertFalse(list(archive.flags([row], mapping, {"10.1000/a"})))
        self.assertFalse(list(archive.flags([row], {}, set())))
        self.assertFalse(list(archive.flags([dict(row, note="Explanation")], mapping, set())))

    def test_discovery_keeps_leads_out_of_cases(self):
        feed = """<rss><channel><item><title>ImageTwin check</title>
          <link>https://retractionwatch.com/example/</link></item></channel></rss>"""
        self.assertEqual(len(list(wall_candidates.candidates([], feed, ""))), 1)
        existing = [{"original": "https://doi.org/10.1000/a",
                     "story": {"url": "https://retractionwatch.com/example/"}}]
        self.assertEqual(list(wall_candidates.candidates(existing, feed, "")), [])
