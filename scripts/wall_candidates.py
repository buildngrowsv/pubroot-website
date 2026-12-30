"""Find public reports to read. Nothing from this script enters the website."""

from html import unescape
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree

WALL = Path(__file__).resolve().parents[1] / "_site_theme/data/wall.json"
NEWS = "https://retractionwatch.com/feed/"
ALLEGATION = re.compile(
    r"\b(?:fraud\w*|falsif\w*|fabricat\w*|plagiari\w*|forg(?:ed|ery)|paper[- ]mills?|"
    r"(?:image|data|result)s? manipulation|manipulat\w* (?:images?|data|results?))\b", re.I,
)


def read(url):
    with urlopen(Request(url, headers={"User-Agent": "Pubroot editorial research (pubroot.com)"}), timeout=20) as response:
        data = response.read(4_000_001)
        if len(data) > 4_000_000:
            raise ValueError(f"Source too large: {url}")
        return data.decode("utf-8-sig")


def candidates(cases, feed):
    seen = {url.rstrip("/").lower() for case in cases for url in (case["original"], case["story"]["url"])}
    for item in ElementTree.fromstring(feed).findall("channel/item"):
        url = item.findtext("link", "").strip()
        body = item.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or item.findtext("description", "")
        title = unescape(item.findtext("title", ""))
        if not url.startswith("https://retractionwatch.com/") or url.rstrip("/").lower() in seen:
            continue
        if ALLEGATION.search(title + " " + re.sub(r"<[^>]*>", " ", unescape(body))):
            seen.add(url.rstrip("/").lower())
            yield {"source": "Retraction Watch", "title": title, "report": url}


if __name__ == "__main__":
    wall = json.loads(WALL.read_text(encoding="utf-8"))
    leads = list(candidates(wall["cases"], read(NEWS)))
    print(json.dumps({"unreviewed": leads}, indent=2, ensure_ascii=False))
