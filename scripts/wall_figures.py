"""Index bibliographic pointers in public notice abstracts from Europe PMC."""

import argparse
from collections import Counter
from html import unescape
import json
from pathlib import Path
import re
from time import sleep
from urllib.parse import urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
SEARCH = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
# Extract a locator and a named type of evidence only. A figure may be from a
# comparison paper, so do not say it was manipulated or even belongs to the DOI.
FIGURE = re.compile(r"\bFig(?:ure|s?[.])s?\s+([1-9][0-9]?[a-zA-Z]?)\b", re.I)
EVIDENCE = {
    r"western blot": "western blots",
    r"flow cytometr": "flow cytometry data",
    r"wound[ -]healing": "wound healing experiments",
    r"transwell": "Transwell experiments",
    r"tumou?r images": "tumor images",
    r"cell invasion": "cell invasion experiments",
    r"cell migration": "cell migration experiments",
    r"colony formation": "colony formation experiments",
    r"immunohistochem": "tissue staining",
    r"immunofluorescen": "immunofluorescence",
    r"fluorescence (?:micrographs|images)": "fluorescence images",
    r"protein bands": "protein bands",
}


def pointer(abstract):
    text = " ".join(unescape(re.sub("<[^>]+>", "", abstract)).split())
    if not re.search(r"retract|expression of concern|editor|publisher", text, re.I):
        return None
    match = FIGURE.search(text)
    if not match:
        return None
    vicinity = text[max(0, match.start() - 100):match.end() + 80]
    topic = next((label for pattern, label in EVIDENCE.items() if re.search(pattern, vicinity, re.I)), "")
    return {"figure": match[1], "topic": topic}


def fetch(notices):
    for offset in range(0, len(notices), 40):
        batch = notices[offset:offset + 40]
        params = urlencode(dict(query=" OR ".join(f'DOI:"{doi}"' for doi in batch),
                                format="json", resultType="core", pageSize=50))
        with urlopen(SEARCH + "?" + params, timeout=40) as response:
            results = json.load(response)["resultList"]["result"]
        for result in results:
            doi = result.get("doi", "").lower()
            if doi in batch and result.get("abstractText"):
                yield doi, result["abstractText"]
        sleep(1)


def index(records, abstracts):
    counts = Counter(row["notice"] for row in records)
    items = {}
    for row in records:
        notice = row["notice"]
        if counts[notice] == 1 and notice in abstracts:
            found = pointer(abstracts[notice])
            if found:
                items[notice] = dict(doi=row["doi"], **found)
    return items


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Write proposed figure references for review")
    args = parser.parse_args()
    records = [row for name in ("retractions", "concerns")
               for row in json.loads((ROOT / f"_site_theme/static/wall-data/{name}.json").read_text())]
    notices = list(dict.fromkeys(row["notice"] for row in records
                                 if any("image" in issue or "data" in issue for issue in row["issues"])))
    items = index(records, dict(fetch(notices)))
    args.output.write_text(json.dumps(items, indent=2, sort_keys=True) + "\n")
