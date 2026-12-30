"""Offline publication and import checks for the Wall of Shame."""

from datetime import date
import hashlib
import json
from pathlib import Path
from unittest import TestCase

from scripts import wall_candidates, wall_figures, wall_notices as archive, wall_summaries

THEME = Path(__file__).resolve().parents[1] / "_site_theme"
WALL = json.loads((THEME / "data/wall.json").read_text())
META = json.loads((THEME / "data/wall_notices.json").read_text())


def record(number, kind, **kwargs):
    return {
        "Record ID": str(number), "Title": "Example", "Journal": "Journal",
        "RetractionNature": kind, "Reason": "Manipulation of Images;",
        "OriginalPaperDate": "1/1/2023 0:00", "OriginalPaperDOI": "10.1000/TEST",
        "ArticleType": "Research Article;", "Notes": "", "URLS": "",
        "RetractionDate": f"1/{number}/2024 0:00", "RetractionDOI": f"10.1000/notice{number}",
        **kwargs,
    }


class TestWall(TestCase):
    def test_case_sources(self):
        seen = set()
        self.assertGreaterEqual(len(WALL["cases"]), 14)
        for case in WALL["cases"]:
            self.assertIn(case["category"], WALL["categories"])
            self.assertTrue(all(case[key].strip() for key in ("paper", "finding", "resolution")))
            if "tool" in case:
                self.assertTrue(case["tool"].strip())
            if case.get("objection"):
                self.assertTrue(case.get("response"))
            sources = {case["original"], case["story"]["url"], case["evidence"]["url"]}
            self.assertEqual(len(sources), 3)
            self.assertTrue(all(url.startswith("https://") for url in sources))
            self.assertLessEqual(date.fromisoformat(case["story"]["date"]), date.fromisoformat(case["checked"]))
            self.assertIn(case["status"], {"Reported", "Board finding"})
            self.assertEqual(case["status"] == "Board finding", case["outcome"] == "Board finding")
            self.assertNotIn(case["outcome"], {"Counterexample", "Author acknowledgment"})
            self.assertNotIn(case["original"].lower(), seen)
            seen.add(case["original"].lower())

    def test_all_feeds_match_counts_and_status(self):
        seen = set()
        self.assertEqual(META["feeds"].keys(), {"retractions", "concerns"})
        self.assertFalse((THEME / "static/wall-data/flags.json").exists())
        self.assertEqual(WALL["categories"].keys(), archive.ISSUES.keys())
        self.assertEqual(META["categories"], {k: list(v.values()) for k, v in archive.ISSUES.items()})
        self.assertEqual(
            set(archive.ISSUES),
            {"peer-review", "falsification", "manipulation", "plagiarism", "forgery", "paper-mills"},
        )
        allowed = set(archive.REASONS.values())
        groups = {}
        for kind, feed in META["feeds"].items():
            data = (THEME / "static" / feed["url"].lstrip("/")).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), feed["sha256"])
            groups[kind] = rows = json.loads(data)
            self.assertEqual(len(rows), feed["count"])
            for row in rows:
                self.assertTrue(row["title"] and row["journal"] and row["issues"])
                self.assertIn(row["basis"], {"case", "record"})
                self.assertNotIn(row["headline"], [row["title"], *row["issues"]])
                self.assertGreater(len(row["explanation"]), 30)
                self.assertNotIn("The journal retracted the paper on", row["explanation"])
                if row.get("objection"):
                    self.assertTrue(row["response"])
                if row.get("groupNote"):
                    self.assertTrue(row.get("report") in wall_summaries.BATCH_REPORTS
                                    or row["notice"] in wall_summaries.BATCH_NOTICES)
                if "discussion" in row:
                    self.assertRegex(row["discussion"], r"^https://pubpeer[.]com/publications/[0-9a-fA-F]{30}$")
                self.assertEqual(archive.doi(row["doi"]), row["doi"])
                self.assertNotIn(row["doi"], seen)
                seen.add(row["doi"])
                self.assertLessEqual(row["date"], META["snapshot"])
                self.assertTrue(set(row.get("context", [])) <= set(archive.CONTEXT.values()))
                self.assertNotEqual(row["doi"], row["notice"])
                self.assertTrue(archive.doi(row["notice"]))
                self.assertTrue(set(row["issues"]) <= allowed)
                if "report" in row:
                    self.assertEqual(archive.report_url(row["report"]), row["report"])
        for key, value in archive.catalog(groups, WALL["cases"]).items():
            self.assertEqual(META[key], value)
        overlap = [case["slug"] for case in WALL["cases"]
                   if case["original"].lower().removeprefix("https://doi.org/") in seen]
        self.assertCountEqual(overlap, META["overlap"])

    def test_case_summaries_follow_the_right_paper_and_notice(self):
        by_doi = {r["doi"]: r for r in json.loads((THEME / "static/wall-data/retractions.json").read_text())}
        self.assertIn("Figure 4", by_doi["10.3390/nano9020187"]["headline"])
        apnea = by_doi["10.1016/j.anl.2025.12.003"]
        self.assertIn("two names", apnea["headline"])
        self.assertIn("disputed", apnea["response"])
        pepper = by_doi["10.1016/j.jenvman.2023.119759"]
        self.assertIn("Figure 1B", pepper["explanation"])
        self.assertTrue(pepper["objection"])
        self.assertEqual(pepper["basis"], "case")
        griep = by_doi["10.1177/10596011231208924"]
        self.assertEqual(griep["basis"], "case")
        self.assertIn("editor-in-chief", griep["headline"])
        jmg = by_doi["10.1136/jmedgenet-2018-105439"]
        self.assertIn("improbable device use", jmg["headline"])
        with self.assertRaisesRegex(ValueError, "updated journal notice"):
            wall_summaries.add_details({"retractions": [dict(pepper, notice="10.1000/later")]})

    def test_peer_review_fraud_and_every_category_covered(self):
        case_cats = {case["category"] for case in WALL["cases"]}
        self.assertEqual(case_cats, set(WALL["categories"]))

        both, = archive.select(
            [record(1, "Retraction", Reason="Rogue Editor;Compromised Peer Review;Paper Mill;")],
            date(2026, 1, 1),
        )["retractions"]
        self.assertIn("compromised peer review", both["headline"])
        self.assertEqual(both["explanation"].count("subverted editorial handling"), 1)
        self.assertIn("paper mill involvement", both["explanation"])

        conflicted, = archive.select(
            [record(2, "Retraction", Reason="Rogue Editor;Conflict of Interest;")],
            date(2026, 1, 1),
        )["retractions"]
        self.assertIn("conflicted editor", conflicted["headline"])
        self.assertNotIn("The record also notes undisclosed conflicts of interest", conflicted["explanation"])

    def test_notice_pointers_do_not_infer_findings(self):
        abstract = "The editor asked a question about western blots in Fig. 2A."
        self.assertEqual(wall_figures.pointer(abstract), {"figure": "2A", "topic": "western blots"})
        self.assertIsNone(wall_figures.pointer("The original study discusses Fig. 2."))
        self.assertIsNone(wall_figures.pointer("The editors withdrew the article."))
        paper = {"doi": "10.1000/paper", "notice": "10.1000/notice"}
        self.assertFalse(wall_figures.index([paper, dict(paper, doi="10.1000/other")],
                                           {paper["notice"]: abstract}))

    def test_issue_explanations_keep_group_evidence_separate(self):
        article = record(1, "Retraction", Reason="Paper Mill;Compromised Peer Review;",
                         RetractionDOI="10.1177/10641246251331509")
        item, = archive.select([article], date(2026, 1, 1))["retractions"]
        self.assertEqual(item["basis"], "record")
        self.assertIn("review", item["headline"])
        self.assertIn("across the group", item["groupNote"])
        self.assertNotIn("coordination", item["explanation"])
        regular, = archive.select([record(1, "Expression of concern", Reason="Plagiarism of Text;")],
                                   date(2026, 1, 1))["concerns"]
        self.assertIn("copied passages", regular["headline"])
        self.assertNotIn("groupNote", regular)
        self.assertNotIn("response", regular)

    def test_later_action_beats_concern_even_if_notice_lacks_a_doi(self):
        concern = record(1, "Expression of concern")
        retraction = record(2, "Retraction", Reason="Manipulation of Images;Objections by Author(s);")
        eligible = archive.select([retraction, concern], date(2026, 1, 1))
        self.assertEqual(eligible["concerns"], [])
        self.assertTrue(eligible["retractions"][0]["objection"])
        for change in (record(3, "Reinstatement"), record(3, "Correction"),
                       record(3, "Retraction", RetractionDOI="Unavailable"),
                       record(3, "Retraction", Reason="Unreliable Data;"),
                       record(3, "Expression of concern", Reason="EOC Lifted;Concerns/Issues about Image;")):
            result = archive.select([change, concern, retraction], date(2026, 1, 1))
            self.assertFalse(any(result.values()))

    def test_no_routine_retractions_or_vague_warnings(self):
        generic = ["Unreliable Data", "Concerns/Issues about Data", "Concerns/Issues about Image",
                   "Results Not Reproducible", "Duplication of/in Image", "Duplication of/in Article",
                   "Unreliable Results and/or Conclusions", "Investigation by Journal/Publisher",
                   "Lack of IRB/IACUC Approval and/or Compliance", "Misconduct by Author",
                   "Misconduct - Official Investigation(s) and/or Finding(s)",
                   "Computer-Aided Content or Computer-Generated Content", "Euphemisms for Plagiarism",
                   "Concerns/Issues about Peer Review", "Conflict of Interest", *archive.CONTEXT]
        for kind in archive.KINDS:
            for reason in [*generic, ";".join(generic), "Error in Image;Manipulation of Images",
                           "Error by Journal/Publisher;Compromised Peer Review",
                           "Error by Journal/Publisher;Rogue Editor",
                           "Paper Mill;Notice - Limited or No Information", "Doing the Right Thing;Plagiarism of Text"]:
                row = record(1, kind, Reason=reason + ";")
                self.assertFalse(any(archive.select([row], date(2026, 1, 1)).values()), reason)
            for notes in ["No evidence of misconduct", "Accusation unfounded", "All authors exonerated"]:
                row = record(1, kind, Notes=notes)
                self.assertFalse(any(archive.select([row], date(2026, 1, 1)).values()))

    def test_qualifying_offenses_and_distinct_counts(self):
        for kind, feed in archive.KINDS.items():
            for reason, label in archive.REASONS.items():
                row = record(1, kind, Reason=reason + ";Conflict of Interest;")
                entry, = archive.select([row], date(2026, 1, 1))[feed]
                self.assertEqual(entry["issues"], [label])
                self.assertEqual(entry["context"], ["undisclosed conflicts of interest"])
        row = record(1, "Retraction", Reason="Paper Mill;Manipulation of Images;Manipulation of Data;")
        groups = archive.select([row], date(2026, 1, 1))
        catalog = archive.catalog(groups, [{"slug": "case", "original": "https://doi.org/10.1000/TEST",
                                            "category": "manipulation"}])
        self.assertEqual(catalog["total"], 1)
        self.assertEqual(catalog["overlap"], ["case"])
        self.assertEqual(catalog["counts"]["manipulation"], 1)
        self.assertEqual(catalog["counts"]["paper-mills"], 1)

    def test_discovery_keeps_leads_out_of_cases(self):
        feed = """<rss><channel><item><title>ImageTwin flags image manipulation</title>
          <link>https://retractionwatch.com/example/</link></item></channel></rss>"""
        self.assertEqual(len(list(wall_candidates.candidates([], feed))), 1)
        self.assertFalse(list(wall_candidates.candidates([], feed.replace("image manipulation", "an error"))))
        existing = [{"original": "https://doi.org/10.1000/a",
                     "story": {"url": "https://retractionwatch.com/example/"}}]
        self.assertEqual(list(wall_candidates.candidates(existing, feed)), [])
