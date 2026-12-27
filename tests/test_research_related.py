import unittest
from scripts.research_related import related


class ReadingTest(unittest.TestCase):
    def row(self, slug, title):
        return dict(slug=slug, title=title, doi="10.1/" + slug, summary_kind="editorial",
                    topic="Math", organization="Example")

    def test_never_promotes_metadata_or_merely_shared_topic(self):
        first = self.row("a", "A note on harmonic maps")
        second = self.row("b", "Energy minimizing harmonic maps")
        other = self.row("c", "Another new result on maps")
        incomplete = dict(second, slug="d", summary_kind="metadata")
        rows = [first, other, second, incomplete]
        links = related(rows)
        self.assertEqual(links, related(reversed(rows)))
        self.assertEqual(set(links), {"a", "b"})
        self.assertEqual([r["slug"] for r in links["a"]], ["b"])

    def test_stable_limit(self):
        items = [self.row(str(i), "Weighted eigenvalue problem") for i in range(8)]
        links = related(items)
        self.assertEqual([r["slug"] for r in links["0"]], ["1", "2", "3"])
