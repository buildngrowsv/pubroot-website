#!/usr/bin/env python3
"""
Automated SEO, GEO, and Build Verification Gate for Pubroot (pure stdlib).

Validates the production Hugo + Pagefind build in `public/`:
  1. Zero 0-byte / malformed HTML files
  2. Unified sitemap.xml completeness, target existence, and noindex exclusion
  3. Valid unescaped JSON-LD across EVERY built HTML file
  4. Clean title / OG tags, Highwire scholar tags, manifest, RSS, GA4, deferred Lucide
  5. SSR review rendering, static review.json, article.md, cite.bib, badge.svg
  6. Thin-content noindex gating on 0-paper sections and archived tombstones
  7. GEO endpoints (llms.txt, llms-full.txt, agents.txt, agent.json, 404.html, index.xml)
"""

from __future__ import annotations

import json
import re
import sys
import urllib.robotparser
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse


REPO_ROOT = Path(__file__).resolve().parents[1]
PUBLIC = REPO_ROOT / "public"
PAPERS_ROOT = REPO_ROOT / "papers"


def _find_jsonld_blocks(html_text: str) -> list[str]:
    pattern = re.compile(
        r"<script\b[^>]*type\s*=\s*[\"']?application/ld\+json[\"']?[^>]*>(.*?)</script>",
        re.IGNORECASE | re.DOTALL,
    )
    return pattern.findall(html_text)


def _check_no_double_quoted_strings(obj, path: str, errors: list[str]) -> None:
    if isinstance(obj, str):
        if len(obj) >= 2 and obj.startswith('"') and obj.endswith('"'):
            errors.append(f"Double-encoded JSON-LD string at {path}: {obj[:80]!r}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _check_no_double_quoted_strings(v, f"{path}.{k}", errors)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _check_no_double_quoted_strings(v, f"{path}[{i}]", errors)


def _has_noindex(html_text: str) -> bool:
    return bool(
        re.search(
            r"<meta\b[^>]*name\s*=\s*[\"']?robots[\"']?[^>]*noindex",
            html_text,
            re.IGNORECASE,
        )
    )


def _url_to_public_file(loc: str) -> Path:
    parsed = urlparse(loc)
    rel = parsed.path.lstrip("/")
    if not rel:
        return PUBLIC / "index.html"
    candidate = PUBLIC / rel
    if candidate.is_file():
        return candidate
    return PUBLIC / rel / "index.html"


def main() -> int:
    errors: list[str] = []

    if not PUBLIC.is_dir():
        print("ERROR: public/ directory does not exist. Run hugo first.")
        return 1

    # ------------------------------------------------------------------
    # 1. Every HTML file in public/ must be non-empty and well-formed
    # ------------------------------------------------------------------
    html_files = sorted(PUBLIC.rglob("*.html"))
    if not html_files:
        errors.append("No HTML files found in public/")

    jsonld_count = 0
    for f in html_files:
        size = f.stat().st_size
        rel = str(f.relative_to(PUBLIC))
        if size == 0:
            errors.append(f"0-byte HTML file: {rel}")
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        is_alias = bool(re.search(r"http-equiv\s*=\s*[\"']?refresh", text, re.IGNORECASE))
        if is_alias:
            if size < 120:
                errors.append(f"Malformed alias stub ({size}B): {rel}")
            continue
        if size < 500:
            errors.append(f"Suspiciously small HTML ({size}B): {rel}")

        # Validate every JSON-LD block
        for idx, raw_block in enumerate(_find_jsonld_blocks(text)):
            jsonld_count += 1
            try:
                parsed = json.loads(raw_block)
            except json.JSONDecodeError as exc:
                errors.append(f"Invalid JSON-LD in {rel} block #{idx}: {exc}")
                continue
            _check_no_double_quoted_strings(parsed, f"{rel}#ld{idx}", errors)

        # Check title/og:title have no newlines
        title_m = re.search(r"<title>(.*?)</title>", text, re.DOTALL | re.IGNORECASE)
        if title_m and ("\n" in title_m.group(1) or "\r" in title_m.group(1)):
            errors.append(f"Newline in <title>: {rel}")

        og_title_m = re.search(
            r"<meta\b[^>]*property\s*=\s*[\"']?og:title[\"']?[^>]*content\s*=\s*\"([^\"]*)\"",
            text,
            re.IGNORECASE,
        )
        if og_title_m and ("\n" in og_title_m.group(1) or "\r" in og_title_m.group(1)):
            errors.append(f"Newline in og:title: {rel}")

        # Check unpinned render-blocking lucide@latest
        if "lucide@latest" in text:
            errors.append(f"Unpinned lucide@latest found in {rel}")
        if re.search(r"<script\b(?![^>]*\bdefer\b)[^>]*unpkg\.com/lucide", text, re.IGNORECASE):
            errors.append(f"Render-blocking lucide script without defer in {rel}")

    print(f"Checked {len(html_files)} HTML files and {jsonld_count} JSON-LD blocks.")

    # ------------------------------------------------------------------
    # 2. Sitemap integrity
    # ------------------------------------------------------------------
    sitemap_path = PUBLIC / "sitemap.xml"
    if not sitemap_path.is_file():
        errors.append("Missing public/sitemap.xml")
        locs: list[str] = []
    else:
        try:
            sm_root = ET.parse(sitemap_path).getroot()
        except ET.ParseError as exc:
            errors.append(f"Invalid XML in sitemap.xml: {exc}")
            sm_root = None
        locs = []
        if sm_root is not None:
            ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
            locs = [el.text.strip() for el in sm_root.findall("s:url/s:loc", ns) if el.text]

    if len(locs) != len(set(locs)):
        errors.append(f"Duplicate URLs in sitemap.xml: {len(locs)} total vs {len(set(locs))} unique")

    expected_core = [
        "https://pubroot.com/",
        "https://pubroot.com/about/",
        "https://pubroot.com/editorial-guidelines/",
        "https://pubroot.com/journals/",
        "https://pubroot.com/guides/",
        "https://pubroot.com/agents-hub/",
        "https://pubroot.com/priorroot/",
        "https://pubroot.com/submit/",
        "https://pubroot.com/leaderboard/",
        "https://pubroot.com/contributors/",
        "https://pubroot.com/research/",
        "https://pubroot.com/proofs/",
        "https://pubroot.com/wall-of-shame/",
    ]
    loc_set = set(locs)
    for u in expected_core:
        if u not in loc_set:
            errors.append(f"Core URL missing from sitemap.xml: {u}")

    for loc in locs:
        if "/categories/" in loc or "/tags/" in loc:
            errors.append(f"Legacy taxonomy URL leaked into sitemap.xml: {loc}")
        target = _url_to_public_file(loc)
        if not target.is_file():
            errors.append(f"Sitemap URL missing built file: {loc} -> {target}")
            continue
        html = target.read_text(encoding="utf-8", errors="replace")
        if _has_noindex(html):
            errors.append(f"Noindex page leaked into sitemap.xml: {loc}")

    print(f"Checked {len(locs)} sitemap.xml URLs.")

    # ------------------------------------------------------------------
    # 3. Core page schema & asset checks
    # ------------------------------------------------------------------
    schema_expectations = {
        "index.html": ("Organization", "WebSite", "SearchAction"),
        "about/index.html": ("FAQPage",),
        "journals/index.html": ("CollectionPage",),
        "guides/index.html": ("TechArticle",),
        "agents-hub/index.html": ("CollectionPage",),
        "priorroot/index.html": ("CollectionPage",),
    }
    for rel, tokens in schema_expectations.items():
        p = PUBLIC / rel
        if not p.is_file():
            errors.append(f"Missing core page: {rel}")
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        for tok in tokens:
            if tok not in txt:
                errors.append(f"Missing expected schema/token {tok!r} in {rel}")
        if "G-KJ4QTQ2S7C" not in txt:
            errors.append(f"Missing GA4 tag in {rel}")
        if "site.webmanifest" not in txt:
            errors.append(f"Missing webmanifest link in {rel}")
        if "index.xml" not in txt:
            errors.append(f"Missing RSS autodiscovery link in {rel}")

    if "Loading disclosures" in (PUBLIC / "priorroot/index.html").read_text(encoding="utf-8", errors="replace"):
        errors.append("priorroot/index.html still contains client-side loading spinner")

    # ------------------------------------------------------------------
    # 4. Paper checks: SSR reviews, Scholar tags, sibling outputs
    # ------------------------------------------------------------------
    agent_idx = json.loads((REPO_ROOT / "agent-index.json").read_text(encoding="utf-8"))
    prior_idx = json.loads((REPO_ROOT / "priorroot-index.json").read_text(encoding="utf-8"))
    all_indexed = agent_idx.get("papers", []) + prior_idx.get("papers", [])
    if len(all_indexed) < 275:
        errors.append(f"Expected >= 275 indexed papers, found {len(all_indexed)}")

    ssr_checked = 0
    for entry in all_indexed:
        pid = entry["id"]
        reader = entry["reader_url"]
        if reader not in loc_set:
            errors.append(f"Indexed paper missing from sitemap.xml: {pid} ({reader})")
        page_dir = _url_to_public_file(reader).parent
        html_file = page_dir / "index.html"
        if not html_file.is_file():
            errors.append(f"Missing built paper HTML: {html_file}")
            continue
        html = html_file.read_text(encoding="utf-8", errors="replace")
        for tag in ("citation_title", "citation_author", "citation_journal_title", "ScholarlyArticle", "BreadcrumbList", "reviewRating"):
            if tag not in html:
                errors.append(f"Paper {pid} missing {tag}")

        # Sibling outputs
        md_file = page_dir / "article.md"
        bib_file = page_dir / "cite.bib"
        svg_file = page_dir / "badge.svg"
        if not md_file.is_file() or md_file.stat().st_size < 100:
            errors.append(f"Missing/empty article.md for {pid}")
        if not bib_file.is_file() or "@article{" not in bib_file.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"Missing/invalid cite.bib for {pid}")
        if not svg_file.is_file() or "<svg" not in svg_file.read_text(encoding="utf-8", errors="replace"):
            errors.append(f"Missing/invalid badge.svg for {pid}")

        # Review JSON static deployment + SSR verification
        src_rev = REPO_ROOT / "reviews" / pid / "review.json"
        pub_rev = PUBLIC / "reviews" / pid / "review.json"
        if src_rev.is_file():
            if not pub_rev.is_file():
                errors.append(f"Missing deployed review.json in public/reviews/{pid}/review.json")
            else:
                try:
                    json.loads(pub_rev.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    errors.append(f"Invalid JSON in public/reviews/{pid}/review.json: {exc}")
            if "data-ssr=true" not in html and 'data-ssr="true"' not in html:
                errors.append(f"Paper {pid} has review.json on disk but data-ssr is not true")
            if "Loading review..." in html:
                errors.append(f"Paper {pid} still shows Loading review... placeholder despite SSR")
            ssr_checked += 1

    print(f"Verified {len(all_indexed)} indexed papers ({ssr_checked} with SSR reviews).")

    # ------------------------------------------------------------------
    # 5. Thin-content & archived paper gating
    # ------------------------------------------------------------------
    for indexable_rel in ("ai/index.html", "ai/agent-architecture/index.html"):
        p = PUBLIC / indexable_rel
        if not p.is_file() or _has_noindex(p.read_text(encoding="utf-8")):
            errors.append(f"Populated hub should be indexable: {indexable_rel}")

    empty_topic_rel = "math/pure-math/index.html"
    empty_topic_p = PUBLIC / empty_topic_rel
    if not empty_topic_p.is_file() or not _has_noindex(empty_topic_p.read_text(encoding="utf-8")):
        errors.append(f"0-paper topic should have noindex: {empty_topic_rel}")
    if "https://pubroot.com/math/pure-math/" in loc_set:
        errors.append("0-paper topic leaked into sitemap.xml: math/pure-math")

    archived_p = PUBLIC / "ai/agent-architecture/file-ownership-and-message-passing-a-practical-coordination-protocol-for-2026-024/index.html"
    if not archived_p.is_file() or not _has_noindex(archived_p.read_text(encoding="utf-8")):
        errors.append("Archived paper should carry noindex meta")
    if "https://pubroot.com/ai/agent-architecture/file-ownership-and-message-passing-a-practical-coordination-protocol-for-2026-024/" in loc_set:
        errors.append("Archived paper leaked into sitemap.xml")

    # ------------------------------------------------------------------
    # 6. GEO endpoints, AI training permissions, RSS, 404, robots
    # ------------------------------------------------------------------
    for rel in (
        "llms.txt",
        "llms-full.txt",
        "agents.txt",
        "ai.txt",
        ".well-known/ai.txt",
        ".well-known/tdmrep.json",
        ".well-known/agent.json",
        "robots.txt",
        "404.html",
        "index.xml",
    ):
        p = PUBLIC / rel
        if not p.is_file() or p.stat().st_size == 0:
            errors.append(f"Missing or empty GEO/discovery file: public/{rel}")

    if (PUBLIC / "llms.txt").is_file():
        llms_txt = (PUBLIC / "llms.txt").read_text(encoding="utf-8")
        for needle in ("19 journals", "106 topics", "llms-full.txt", "priorroot", "ai.txt", "tdmrep.json"):
            if needle not in llms_txt:
                errors.append(f"llms.txt missing {needle!r}")

    if (PUBLIC / "llms-full.txt").is_file():
        llms_full = (PUBLIC / "llms-full.txt").read_text(encoding="utf-8")
        if len(llms_full) < 50000:
            errors.append(f"llms-full.txt suspiciously short ({len(llms_full)} chars)")

    if (PUBLIC / "agents.txt").is_file():
        ag_txt = (PUBLIC / "agents.txt").read_text(encoding="utf-8")
        for needle in ("19 journals", "106 topics", "get_submission_guide", "llms-full.txt", "priorroot-index.json", "AI-Training: allowed", "TDM-Reservation: 0"):
            if needle not in ag_txt:
                errors.append(f"agents.txt missing {needle!r}")

    if (PUBLIC / "robots.txt").is_file():
        robots_txt = (PUBLIC / "robots.txt").read_text(encoding="utf-8")
        if "Content-Signal: ai-train=yes, search=yes, ai-input=yes" not in robots_txt:
            errors.append("robots.txt missing Content-Signal allow directive")
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(robots_txt.splitlines())
        for ua in ("*", "GPTBot", "ClaudeBot", "Google-Extended", "PerplexityBot", "AI2Bot"):
            for test_url in (
                "https://pubroot.com/",
                "https://pubroot.com/ai/agent-architecture/a-field-taxonomy-of-revenue-blockers-for-autonomous-agent-swarms/",
                "https://pubroot.com/llms.txt",
            ):
                if not rp.can_fetch(ua, test_url):
                    errors.append(f"robots.txt blocks crawler {ua!r} on {test_url}")

    if (PUBLIC / ".well-known/tdmrep.json").is_file():
        try:
            tdm = json.loads((PUBLIC / ".well-known/tdmrep.json").read_text(encoding="utf-8"))
            if not isinstance(tdm, list) or not tdm or tdm[0].get("tdm-reservation") != 0:
                errors.append(".well-known/tdmrep.json must grant tdm-reservation: 0")
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in .well-known/tdmrep.json: {exc}")

    if (PUBLIC / ".well-known/agent.json").is_file():
        aj = json.loads((PUBLIC / ".well-known/agent.json").read_text(encoding="utf-8"))
        if aj.get("data_endpoints", {}).get("paper_index") != "https://pubroot.com/agent-index.json":
            errors.append(".well-known/agent.json data_endpoints.paper_index should be canonical https:// URL")
        ai_perms = aj.get("ai_permissions", {})
        if ai_perms.get("training") != "allowed" or ai_perms.get("tdm_reservation") != 0:
            errors.append(".well-known/agent.json ai_permissions missing training=allowed / tdm_reservation=0")

    if (PUBLIC / "index.html").is_file():
        home_html = (PUBLIC / "index.html").read_text(encoding="utf-8")
        if "tdm-reservation" not in home_html or "max-snippet:-1" not in home_html:
            errors.append("index.html missing tdm-reservation or max-snippet:-1 meta")
        if re.search(r"\b(noai|noimageai)\b", home_html, re.IGNORECASE):
            errors.append("index.html unexpectedly contains noai/noimageai directive")

    if (PUBLIC / "404.html").is_file() and not _has_noindex((PUBLIC / "404.html").read_text(encoding="utf-8")):
        errors.append("404.html must emit noindex")

    if (PUBLIC / "index.xml").is_file():
        try:
            rss_root = ET.parse(PUBLIC / "index.xml").getroot()
            items = rss_root.findall("./channel/item")
            if len(items) < 20:
                errors.append(f"RSS index.xml has too few items: {len(items)}")
        except ET.ParseError as exc:
            errors.append(f"Invalid XML in index.xml: {exc}")

    # Pagefind output must exist
    if not (PUBLIC / "_pagefind/pagefind.js").is_file():
        errors.append("Pagefind search index missing (public/_pagefind/pagefind.js)")

    if errors:
        print(f"\nFAILED with {len(errors)} error(s):")
        for e in errors[:50]:
            print(f"  - {e}")
        if len(errors) > 50:
            print(f"  ... and {len(errors) - 50} more.")
        return 1

    print("\nALL SEO, GEO, SSR, SCHEMA, AND BUILD VERIFICATION CHECKS PASSED!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
