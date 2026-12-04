"""
seo_gaming_screen.py — screen gated outsider submissions for likely SEO /
reputation gaming (decision D-26, 17 Nov 2026).

POLICY (editorial guidelines):
    Submissions whose likely primary purpose is promotion, backlinks, or
    reputation-building for a product, company or person, rather than a
    research contribution, are rejected. Disclosure of an affiliation does
    not cure this.

ORIGIN:
    Adam King, 17 Nov 2026, on issue #323 (a synthetic pagination "benchmark"
    from an AgentSEO co-founder with a two-minute-old repo who was running a
    same-week directory-listing campaign): "We need a rule against likely seo
    gaming to reject these." Spec: /workspace/pubroot/systems/specs/seo-gaming-rule.md

SIGNALS (each is boolean; deliberately conservative heuristics):
    S1 affiliation   — author states a commercial role or tie: founder / CEO /
                       employee, "works at/for X", "founder/maintainer of X",
                       "represents X", "on behalf of X", "affiliated with X",
                       "our product". The brand is read from the Attribution /
                       Affiliation / Conflicts / Disclosure sections (and any
                       first-person sentence), and from the profile company.
    S2 thin-account  — supporting repo created < 24h before the submission AND
                       the account is thin (<= 3 public repos or < 30 days old).
                       Without a repo: account < 7 days old with no public repos.
    S3 marketing-activity — in the 30 days before submitting, the author's
                       outside (other people's repos) issues/PRs/comments show a
                       promotion pattern. Any ONE of:
                         a. share test: >= 3 listing/"submit a product"/awesome-
                            list requests AND they are >= 50% of outside activity;
                         b. absolute test: >= 5 listing requests in the window,
                            whatever the share; or >= 3 listing requests, in 3+
                            repos, that name the same product;
                         c. same-topic burst: >= 3 outside issues/PRs in 3+ repos
                            within 48h, on the paper's topic, that name the
                            affiliated brand or a linked product domain.
    S4 low-novelty   — the paper describes its own data as synthetic/constructed
                       (>= 2 distinct terms) AND says no real/live/production
                       system was evaluated.
    S5 brand-links   — links to a commercial product domain that is not needed
                       for reproducibility. A link host that is not on the
                       neutral allowlist (arxiv, doi, github, wikipedia, RFC and
                       standards bodies, .gov/.edu/.ac.*, major vendor docs, ...)
                       is a CANDIDATE. A candidate fires S5 only when corroborated:
                       its brand is the affiliated/extracted brand, the author's
                       recent outside issues/PRs name it in 2+ other repos, the
                       author/supporting repo is named after it, or the URL is a
                       marketing page (pricing/signup/demo/utm_*). Plain citations
                       of unknown domains do NOT fire. Also: the author's profile
                       site, 2+ of the author's other repos, or the affiliated
                       brand named >= 2 times outside the disclosure section.
    S6 cheap-generation — placeholder text, empty/mangled links, or the same
                       source URL listed more than once in the references.

DECISION:
    2+ signals  -> "reject": labels `rejected` + `seo-gaming`, short neutral
                   comment, issue closed as not planned.
    data gap    -> "manual-review" when fewer than 2 signals fired AND the
                   activity data is incomplete (GitHub Search failed, was rate-
                   limited, returned incomplete/truncated results, or the profile
                   could not be read) or the screen itself errored. It NEVER
                   passes on missing data. review.yml treats any decision other
                   than "reject" as "post the pending-approval notice and add
                   awaiting-approval", so manual-review lands on the existing
                   maintainer-approval path with no workflow change. The issue
                   also gets the `seo-gaming-flag` label so the reviewer notices.
    1 signal    -> "flag": label `seo-gaming-flag`; the signal is written to the
                   job summary and passed to the Stage 4 reviewer prompt.
    0 signals   -> "pass" (only when the activity data was complete).
    Maintainers, collaborators, allowlisted authors, Pubroot's own agents
    (buildngrowsv) and bots are ALWAYS exempt -> "exempt".

DATA SOURCES (author's public activity):
    GitHub Search API (is:issue and is:pr, author:X, created:<30d window>) is the
    primary source: it returns real titles and bodies for the whole window. The
    300-event public timeline is used only for issue comments (Search cannot
    list them) and as a fallback. Event PR titles are blank in that feed, which is
    one reason the old screen missed #608.

USAGE:
    python seo_gaming_screen.py screen <issue_number> [--apply] [--json out.json]
        [--ignore-exemptions]   (dry runs only; never combined with --apply)

ENVIRONMENT:
    GITHUB_TOKEN, GITHUB_REPOSITORY, optional GITHUB_OUTPUT / GITHUB_STEP_SUMMARY
"""

import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from urllib.parse import urlparse

import requests

API = "https://api.github.com"

# Pubroot's own maintainer / agent accounts. These are never auto-rejected,
# whatever their association on a given issue says.
MAINTAINER_LOGINS = {"buildngrowsv"}
TRUSTED_ASSOCIATIONS = {"OWNER", "MEMBER", "COLLABORATOR"}

REJECT_THRESHOLD = 2

# --- thresholds (documented in the module docstring and specs/seo-gaming-rule.md) ---
WINDOW_DAYS = 30                 # pre-filing look-back for S3
LISTING_SHARE_MIN = 3            # S3a: >= 3 listing requests ...
LISTING_SHARE_RATIO = 0.5        # ... making up >= 50% of outside activity
LISTING_ABSOLUTE = 5             # S3b: >= 5 listing requests, any share
LISTING_SAME_PRODUCT = 3         # S3b: >= 3 listing requests naming one product ...
LISTING_SAME_PRODUCT_REPOS = 3   # ... across >= 3 repos
BURST_HOURS = 48                 # S3c: same-topic burst window ...
BURST_MIN_ITEMS = 3              # ... >= 3 items ...
BURST_MIN_REPOS = 3              # ... in >= 3 repos, each naming the brand/domain
BURST_TOPIC_OVERLAP = 3          # shared topic words needed to count as "on topic"
CORROBORATION_REPOS = 2          # S5: author's issues name a candidate domain in 2+ other repos
SEARCH_PER_PAGE = 100
SEARCH_MAX_PAGES = 5             # 500 results per query; more than that = truncated = manual review

SIGNAL_NAMES = {
    "S1": "affiliated with a commercial product in the topic area",
    "S2": "new or thin account with a freshly created repo",
    "S3": "same-period activity is mainly listing/marketing requests",
    "S4": "synthetic/constructed data with no real-system evaluation",
    "S5": "brand mentions or backlinks to affiliated sites",
    "S6": "signs of cheap generation (placeholders, mangled or duplicate citations)",
}

REJECT_COMMENT = (
    "<!-- pubroot:screen-rejected -->\n"
    "## Submission closed at screening\n\n"
    "Thanks for your interest in Pubroot. This submission was closed before review "
    "under our editorial policy on promotional submissions: submissions whose likely "
    "primary purpose is promotion, backlinks, or reputation-building for a product, "
    "company or person, rather than a research contribution, are not reviewed. "
    "Disclosing an affiliation does not change this.\n\n"
    "Policy: https://pubroot.com/editorial-guidelines/#promotional-submissions\n\n"
    "If you think this was a mistake, reply here and a maintainer will take a look."
)

# --- text heuristics ---------------------------------------------------------

# Bare commercial roles and "our X" phrases (no brand needed).
ROLE_RE = re.compile(
    r"\b(co-?founder|founder|ceo|cto|coo|chief [a-z]+ officer|employee of|employed (?:by|at)|"
    r"(?-i:works?|working) (?i:at|for) (?-i:[A-Z])|head of [a-z]+ at|"
    r"(?:our|my) (?:company|product|startup|api|platform|tool|service|saas)|"
    r"we (?:are|'re) (?:the )?(?:makers|builders|developers|creators) of)\b",
    re.I,
)
# Phrases that tie the author to a named organisation. Brand is the next capitalised word.
_AFFIL_VERBS = (
    r"(?i:represent(?:s|ing|ed)?|affiliated with|affiliation with|on behalf of|"
    r"employed (?:by|at)|work(?:s|ed|ing)? (?:at|for)|"
    r"(?:co-?)?founders? (?:of|at)|maintainers? (?:of|at)|creators? (?:of|at)|"
    r"(?:ceo|cto|coo|cmo|head of [a-z]+|engineer|developer|employee|owner|director|"
    r"manager|advocate|evangelist) (?:of|at|for)|"
    r"part of the [a-z]+ team (?:at|of))"
)
_BRAND_AFTER = r"\s+(?:the\s+)?(?:(?i:company|product|team|startup|vendor|brand|project)\s+)?([A-Z][\w.\-]{1,40})"
# 1) Inside an attribution/affiliation/conflict/disclosure section any such phrase is about the author.
AFFIL_BRAND_RE = re.compile(_AFFIL_VERBS + _BRAND_AFTER)
# 2) Elsewhere, require an author-ish subject so "maintainers of Python" in a citation does not fire.
_SUBJECT = r"(?:(?i:the author|authors?|submitter|writer|contributor|researcher)s?|\bI\b|\bwe\b|\bWe\b|\bI'm\b)"
SUBJECT_AFFIL_BRAND_RE = re.compile(_SUBJECT + r"[^.\n]{0,60}?" + _AFFIL_VERBS + _BRAND_AFTER)
# Role title + brand ("co-founder of AgentSEO", "CEO at Acme").
BRAND_RE = re.compile(
    r"\b(?i:co-?founder|founder|ceo|cto|coo|employee|head of [a-z]+)\s+(?i:of|at)\s+([A-Z][\w.\-]{1,40})"
)
ACADEMIC_RE = re.compile(r"\b(university|institute|college|laborator|school of|academy|hospital)", re.I)
BRAND_STOPWORDS = {"the", "a", "an", "this", "that", "our", "my", "their", "his", "her", "its", "these", "those"}
AFFIL_SECTION_KEYS = ("attribution", "affiliation", "conflict", "disclosure", "competing", "funding")

SYNTHETIC_TERMS = ["synthetic", "constructed", "fixture", "simulated", "toy example", "mock data", "hypothetical"]
NO_REAL_EVAL_RE = re.compile(
    r"\bno (?:live|real|production|real-world)\b[^.\n]{0,120}?\b(?:was|were)\s+(?:tested|called|used|evaluated|measured|benchmarked)"
    r"|\bnot (?:a |an )?(?:live|real|production|real-world) (?:comparison|evaluation|benchmark|test)"
    r"|\bno (?:live|real|production|real-world) (?:provider|system|traffic|data|api)",
    re.I,
)
# Loose verbs (kept for the repo-name test below) ...
LISTING_RE = re.compile(
    r"\b(add|adding|list|listing|submit|submission|suggest|suggestion|import|vendor|catalog|catalogue|"
    r"directory|registry|awesome|include)\b",
    re.I,
)
# ... a listing request is: an explicit directory-style title, OR a listing verb in the
# title of an issue/PR filed on a list-like repo (awesome-*, directory, registry, ...).
# A bare "add"/"include" in a code PR title ("Add retry support") is NOT a listing request.
LISTING_TITLE_RE = re.compile(
    r"submit a (?:product|tool|service|api|project)|\[(?:register|submit|submission|add|new service|update)\]|"
    r"\b(?:add|suggest|submit|register|list)\b[^\n]{0,60}?\b(?:to|in|into|for) (?:the |this |your )?"
    r"(?:list|lists|directory|registry|catalog|catalogue|awesome|collection|index|projects|tools|ai tools|marketplace)\b|"
    r"\bnew service\b|\blisting request\b|\bsuggest [^\n]{0,40} for\b|"
    r"自荐|收录|产品自荐|内容源推荐",
    re.I,
)
LIST_REPO_RE = re.compile(
    r"awesome|directory|registry|catalog|catalogue|curated|(?:^|[-_/])lists?(?:$|[-_])|resources|weekly|digest|"
    r"newsletter|alternatives|(?:^|[-_/])seo(?:$|[-_])|marketplace|toolbox|showcase|ai-tools|ai-agents|"
    r"agent-list|devshelf|jentic",
    re.I,
)
LISTING_STOPWORDS = {
    "add", "adding", "list", "listing", "submit", "submission", "suggest", "suggestion", "import",
    "vendor", "catalog", "catalogue", "directory", "registry", "awesome", "include", "product", "products",
    "service", "services", "request", "update", "register", "tool", "tools", "agent", "agents", "browser",
    "browsers", "platform", "platforms", "api", "apis", "ai", "new", "with", "from", "this", "that", "your",
    "for", "the", "and", "into", "projects", "project", "support", "docs", "environments", "infrastructure",
    "sandbox", "runtime", "category", "section", "resource", "resources", "open", "source", "free", "plan",
}
TOPIC_STOPWORDS = LISTING_STOPWORDS | {
    "with", "that", "this", "from", "have", "been", "were", "which", "their", "there", "these", "those", "than",
    "then", "when", "while", "where", "would", "could", "should", "about", "after", "before", "between", "into",
    "over", "under", "only", "also", "more", "most", "other", "such", "each", "some", "does", "using", "used",
    "uses", "case", "study", "paper", "article", "result", "results", "test", "tests", "tested", "show", "shows",
    "run", "ran", "example", "examples", "check", "checks", "docs", "documentation", "issue", "issues", "fix",
    "clarify", "explain", "document", "how", "what", "why", "can", "not", "are", "was", "will", "may",
}
MARKETING_PATH_RE = re.compile(
    r"(?:^|/)(?:pricing|price|plans?|signup|sign-up|register|get-started|getstarted|start|demo|book-a-demo|"
    r"trial|free-trial|buy|purchase|waitlist|contact-sales|enterprise|affiliate|partners?|referral|invite)(?:/|$|\.html?$)",
    re.I,
)
MARKETING_QUERY_RE = re.compile(r"(?:^|&)(?:utm_[a-z]+|ref|referrer|aff|affiliate|via|source|promo|coupon|invite)=", re.I)
PLACEHOLDER_RE = re.compile(
    r"lorem ipsum|\[citation needed\]|\bTODO\b|as an ai language model|\[insert [^\]]+\]|\bxx+\b reference",
    re.I,
)
MD_LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
URL_RE = re.compile(r"https?://[^\s)>\]]+")

# Hosts that are never product-promotion candidates: scholarly / standards / reference
# sites, the big platforms whose docs are routinely cited, and package registries.
# A host matches if it equals an entry or is a subdomain of it.
NEUTRAL_DOMAINS = (
    # code hosting, packaging, datasets
    "github.com", "raw.githubusercontent.com", "githubusercontent.com", "github.io", "gitlab.com",
    "bitbucket.org", "huggingface.co", "pypi.org", "npmjs.com", "crates.io", "pkg.go.dev", "rubygems.org",
    "nuget.org", "maven.org", "docker.com", "hub.docker.com", "zenodo.org", "figshare.com", "osf.io",
    "kaggle.com", "paperswithcode.com",
    # scholarly
    "arxiv.org", "doi.org", "semanticscholar.org", "openreview.net", "acm.org", "ieee.org", "springer.com",
    "nature.com", "sciencedirect.com", "wiley.com", "plos.org", "pnas.org", "science.org", "biorxiv.org",
    "medrxiv.org", "ssrn.com", "jstor.org", "researchgate.net", "orcid.org", "dblp.org", "aclanthology.org",
    "neurips.cc", "mlr.press", "usenix.org", "ncbi.nlm.nih.gov", "nih.gov", "pubmed.ncbi.nlm.nih.gov",
    # standards / reference / foundations
    "pubroot.com", "creativecommons.org", "wikipedia.org", "wikimedia.org", "wikidata.org", "rfc-editor.org",
    "ietf.org", "w3.org", "whatwg.org", "ecma-international.org", "iso.org", "unicode.org", "khronos.org",
    "openssf.org", "owasp.org", "mitre.org", "cve.org", "nist.gov", "oasis-open.org", "iana.org", "icann.org",
    "linuxfoundation.org", "cncf.io", "apache.org", "eclipse.org", "kernel.org", "gnu.org", "python.org",
    "nodejs.org", "rust-lang.org", "golang.org", "go.dev", "openjdk.org", "postgresql.org", "sqlite.org",
    "mozilla.org", "mdn.dev", "stackoverflow.com", "stackexchange.com", "readthedocs.io", "readthedocs.org",
    "archive.org", "web.archive.org", "mastodon.social", "news.ycombinator.com", "reddit.com", "youtube.com",
    # big-platform docs that are routinely cited as primary sources
    "developer.chrome.com", "chromium.org", "chromedevtools.github.io", "playwright.dev", "pptr.dev",
    "selenium.dev", "developer.apple.com", "developer.android.com", "learn.microsoft.com", "docs.microsoft.com",
    "microsoft.com", "docs.aws.amazon.com", "aws.amazon.com", "cloud.google.com", "developers.google.com",
    "azure.microsoft.com", "docs.github.com", "cloudflare.com", "developers.cloudflare.com", "openai.com",
    "platform.openai.com", "anthropic.com", "docs.anthropic.com", "modelcontextprotocol.io", "kubernetes.io",
    "docs.docker.com", "typescriptlang.org", "react.dev", "vuejs.org", "nextjs.org", "vercel.com",
)
NEUTRAL_TLDS = ("gov", "edu", "mil", "int")
NEUTRAL_SLD_PREFIXES = ("ac", "edu", "gov", "mil")  # *.ac.uk, *.edu.au, *.gov.uk ...
SECOND_LEVEL = {"co", "com", "org", "net", "ac", "gov", "edu", "or", "ne"}


def _parse_time(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _section(body: str, heading_keyword: str) -> str:
    """Return the text of the first markdown section whose heading contains keyword."""
    m = re.search(rf"^#+\s*[^\n]*{heading_keyword}[^\n]*\n(.*?)(?=^#+\s|\Z)", body, re.I | re.M | re.S)
    return m.group(1) if m else ""


def _sections(body: str, keywords) -> str:
    """Concatenate every section whose heading contains any of the keywords."""
    parts = []
    for kw in keywords:
        for m in re.finditer(rf"^#+\s*[^\n]*{kw}[^\n]*\n(.*?)(?=^#+\s|\Z)", body or "", re.I | re.M | re.S):
            parts.append(m.group(1))
    return "\n".join(parts)


def _supporting_repo(body: str) -> Optional[str]:
    sec = _section(body, "Supporting Repository URL")
    m = re.search(r"github\.com/([\w.\-]+/[\w.\-]+)", sec or "")
    if not m:
        return None
    return m.group(1).removesuffix(".git").rstrip("/")


def _clean_brand(b: str) -> str:
    return (b or "").rstrip(".,;:'\")]").removesuffix("'s").removesuffix("\u2019s")


def extract_brands(body: str, profile_company: str = "") -> List[str]:
    """Affiliated brand names: from role/affiliation phrases and the profile company."""
    body = body or ""
    brands = []
    affil_text = _sections(body, AFFIL_SECTION_KEYS)

    def add_matches(regex, text, window_after=80):
        for m in regex.finditer(text):
            b = _clean_brand(m.group(1))
            tail = text[m.start(): m.end() + window_after]
            if (b and b.lower() not in BRAND_STOPWORDS and not ACADEMIC_RE.search(b)
                    and not ACADEMIC_RE.search(tail)):
                brands.append(b)

    add_matches(BRAND_RE, body)
    add_matches(AFFIL_BRAND_RE, affil_text)        # any affiliation phrase inside those sections
    add_matches(SUBJECT_AFFIL_BRAND_RE, body)      # author-subject phrases anywhere
    company = (profile_company or "").strip().lstrip("@").strip()
    if company and not ACADEMIC_RE.search(company):
        brands.append(company)
    seen, out = set(), []
    for b in brands:
        if b.lower() not in seen:
            seen.add(b.lower())
            out.append(b)
    return out


# --- host helpers (S5) -------------------------------------------------------

def _host_of(url: str) -> str:
    try:
        netloc = urlparse(url).netloc.lower()
    except ValueError:
        return ""
    netloc = netloc.rsplit("@", 1)[-1].split(":", 1)[0].removeprefix("www.")
    return netloc if re.fullmatch(r"[a-z0-9][a-z0-9.\-]*\.[a-z]{2,}", netloc) else ""


def _is_neutral_host(host: str) -> bool:
    if not host:
        return True
    parts = host.split(".")
    if parts[-1] in NEUTRAL_TLDS:
        return True
    if len(parts) >= 3 and parts[-2] in NEUTRAL_SLD_PREFIXES and len(parts[-1]) == 2:
        return True
    return any(host == d or host.endswith("." + d) for d in NEUTRAL_DOMAINS)


def _host_label(host: str) -> str:
    """Brand-ish label of a host: cloudbrowser.tv -> cloudbrowser, docs.acme.co.uk -> acme."""
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in SECOND_LEVEL and len(parts[-1]) == 2:
        return parts[-3]
    return parts[-2] if len(parts) >= 2 else host


def _is_marketing_url(url: str) -> bool:
    p = urlparse(url)
    return bool(MARKETING_PATH_RE.search(p.path or "") or MARKETING_QUERY_RE.search(p.query or ""))


def _words(text: str) -> set:
    return {w for w in re.findall(r"[a-z][a-z0-9\-]{3,}", (text or "").lower()) if w not in TOPIC_STOPWORDS}


# --- activity normalisation (S3) ---------------------------------------------

def _items_from_events(events: List[Dict]) -> List[Dict]:
    """Public-timeline events -> normalised items {kind, repo, title, body, created_at}."""
    out = []
    for ev in events or []:
        etype = ev.get("type")
        payload = ev.get("payload") or {}
        repo = (ev.get("repo") or {}).get("name", "")
        if etype == "IssuesEvent" and payload.get("action") == "opened":
            kind, title, body = "issue", (payload.get("issue") or {}).get("title", ""), (payload.get("issue") or {}).get("body", "")
        elif etype == "PullRequestEvent" and payload.get("action") == "opened":
            pr = payload.get("pull_request") or {}
            kind, title, body = "pr", pr.get("title", ""), pr.get("body", "")
        elif etype == "IssueCommentEvent":
            kind, title = "comment", (payload.get("issue") or {}).get("title", "")
            body = (payload.get("comment") or {}).get("body", "")
        else:
            continue
        out.append({"kind": kind, "repo": repo, "title": title or "", "body": body or "",
                    "created_at": ev.get("created_at")})
    return out


def _outside_items(ctx: Dict, author: str, submitted: datetime) -> List[Dict]:
    """Author's issues/PRs/comments on other people's repos in the 30 days before submitting."""
    window_start = submitted - timedelta(days=WINDOW_DAYS)
    raw = list(ctx.get("activity") or []) + _items_from_events(ctx.get("events") or [])
    seen, out = set(), []
    for it in raw:
        t = _parse_time(it.get("created_at"))
        if not t or t < window_start or t > submitted + timedelta(hours=1):
            continue
        repo = (it.get("repo") or "")
        owner = repo.split("/")[0].lower() if repo else ""
        if owner == author or repo.lower() == "buildngrowsv/pubroot-website":
            continue
        key = (repo.lower(), it.get("kind"), (it.get("title") or "").strip().lower(), it.get("created_at"))
        if key in seen:
            continue
        seen.add(key)
        out.append({**it, "_t": t})
    return sorted(out, key=lambda i: i["_t"])


def _is_listing(item: Dict, brands: List[str]) -> bool:
    title = item.get("title") or ""
    if LISTING_TITLE_RE.search(title):
        return True
    if LIST_REPO_RE.search(item.get("repo") or "") and LISTING_RE.search(title):
        return True
    return any(b.lower() in title.lower() for b in brands if len(b) >= 4)


def _product_tokens(title: str) -> set:
    """Name-like tokens of a listing title (capitalised or camel-case words that are not generic)."""
    toks = set()
    for w in re.findall(r"[A-Za-z][A-Za-z0-9.\-]{3,}", title or ""):
        if w.lower() in LISTING_STOPWORDS:
            continue
        if w[0].isupper() or any(c.isupper() for c in w[1:]):
            toks.add(w.lower().rstrip(".-"))
    return toks


def _topic_words(body: str) -> set:
    title = _section(body, "Article Title")
    category = _section(body, "Category")
    abstract = _section(body, "Abstract")
    return _words(" ".join([title, category, abstract[:1500]]))


def _marker_set(brands: List[str], candidate_hosts: List[str]) -> set:
    marks = set()
    for b in brands:
        if len(b) >= 4:
            marks.add(b.lower().replace(" ", ""))
    for h in candidate_hosts:
        marks.add(h)
        lab = _host_label(h)
        if len(lab) >= 4:
            marks.add(lab)
    return marks


def _mentions(item: Dict, markers: set) -> bool:
    text = ((item.get("title") or "") + " " + (item.get("body") or "")).lower().replace(" ", "")
    repo = (item.get("repo") or "").lower()
    return any(m in text and m not in repo for m in markers)


def _find_burst(items: List[Dict], markers: set, topic: set) -> Optional[List[Dict]]:
    """>= BURST_MIN_ITEMS on-topic issues/PRs in >= BURST_MIN_REPOS repos within BURST_HOURS, each naming a marker."""
    if not markers or not topic:
        return None
    cands = []
    for it in items:
        if it.get("kind") not in ("issue", "pr") or not _mentions(it, markers):
            continue
        if len(_words((it.get("title") or "") + " " + (it.get("body") or "")) & topic) >= BURST_TOPIC_OVERLAP:
            cands.append(it)
    for i, first in enumerate(cands):
        win = [c for c in cands[i:] if c["_t"] - first["_t"] <= timedelta(hours=BURST_HOURS)]
        if len(win) >= BURST_MIN_ITEMS and len({c["repo"].lower() for c in win}) >= BURST_MIN_REPOS:
            return win
    return None


# --- signals -----------------------------------------------------------------

def score_signals(ctx: Dict) -> List[Dict]:
    """
    Pure function: score the six signals from a context dict.

    ctx keys: body, author, issue_created_at, user (GitHub user JSON or {}),
              repo (supporting repo JSON or {}),
              activity (normalised outside issues/PRs from the Search API; optional),
              events (author public events list; optional, comments and fallback)
    Returns a list of fired signals: {"id", "name", "evidence"}.
    """
    body = ctx.get("body") or ""
    author = (ctx.get("author") or "").lower()
    user = ctx.get("user") or {}
    repo = ctx.get("repo") or {}
    submitted = _parse_time(ctx.get("issue_created_at")) or datetime.now(timezone.utc)
    fired: List[Dict] = []

    def fire(sid, evidence):
        fired.append({"id": sid, "name": SIGNAL_NAMES[sid], "evidence": evidence})

    brands = extract_brands(body, user.get("company") or "")
    items = _outside_items(ctx, author, submitted)

    # S1 affiliation
    disclosure = _sections(body, ("disclosure", "conflict", "affiliation"))
    role_hits = []
    for m in ROLE_RE.finditer(body):
        if not ACADEMIC_RE.search(body[m.start(): m.end() + 120]):
            role_hits.append(m.group(0))
    company = (user.get("company") or "").strip().lstrip("@").strip()
    if brands and not role_hits:
        # affiliation phrase with a named organisation ("represents X", "on behalf of X", "maintainer of X")
        pm = None
        for rx, text in ((AFFIL_BRAND_RE, _sections(body, AFFIL_SECTION_KEYS)), (SUBJECT_AFFIL_BRAND_RE, body)):
            pm = rx.search(text)
            if pm:
                break
        if pm:
            role_hits.append(pm.group(0).strip())
    if role_hits:
        fire("S1", f"affiliation stated: '{role_hits[0][:80]}'" + (f" ({', '.join(brands)})" if brands else ""))
    elif company and not ACADEMIC_RE.search(company) and company.lower() in body.lower():
        fire("S1", f"profile company '{company}' is named in the paper")

    # S2 new/thin account + fresh repo
    acct_created = _parse_time(user.get("created_at"))
    acct_age_days = (submitted - acct_created).days if acct_created else None
    public_repos = user.get("public_repos")
    followers = user.get("followers")
    # Followers alone are not a thin-account signal (many real authors have few).
    thin = (
        (public_repos is not None and public_repos <= 3)
        or (acct_age_days is not None and acct_age_days < 30)
    )
    repo_created = _parse_time(repo.get("created_at"))
    if repo_created is not None:
        lead = submitted - repo_created
        if timedelta(0) - timedelta(minutes=5) <= lead < timedelta(hours=24) and thin:
            mins = int(lead.total_seconds() // 60)
            fire("S2", f"repo created {mins} min before submission; account has {public_repos} public repos, "
                       f"{followers} followers")
    elif acct_age_days is not None and acct_age_days < 7 and not public_repos:
        fire("S2", f"account {acct_age_days} days old with no public repos")

    # Links in the paper (used by S3c burst markers and S5)
    urls = URL_RE.findall(body)
    candidate_hosts = []
    for u in urls:
        h = _host_of(u)
        if h and not _is_neutral_host(h) and h not in candidate_hosts:
            candidate_hosts.append(h)

    # S3 marketing activity (30 days before submission, other people's repos)
    outside = len(items)
    listing = [it for it in items if _is_listing(it, brands)]
    reasons = []
    if len(listing) >= LISTING_SHARE_MIN and len(listing) >= LISTING_SHARE_RATIO * outside:
        reasons.append(f"{len(listing)} of {outside} outside issues/PRs in {WINDOW_DAYS} days are listing requests")
    if len(listing) >= LISTING_ABSOLUTE:
        reasons.append(f"{len(listing)} listing requests in {WINDOW_DAYS} days (>= {LISTING_ABSOLUTE})")
    by_token: Dict[str, List[Dict]] = {}
    for it in listing:
        for tok in _product_tokens(it.get("title") or ""):
            by_token.setdefault(tok, []).append(it)
    for tok, its in sorted(by_token.items(), key=lambda kv: -len(kv[1])):
        repos = {i["repo"].lower() for i in its}
        if len(its) >= LISTING_SAME_PRODUCT and len(repos) >= LISTING_SAME_PRODUCT_REPOS:
            reasons.append(f"{len(its)} listing requests in {len(repos)} repos name '{tok}'")
            break
    markers = _marker_set(brands, candidate_hosts)
    burst = _find_burst(items, markers, _topic_words(body))
    if burst:
        reasons.append(f"same-topic burst: {len(burst)} outside issues/PRs in {len({b['repo'].lower() for b in burst})} "
                       f"repos within {BURST_HOURS}h name the brand/domain")
    if reasons:
        eg = "; ".join(f"{i['repo']}: {i['title'][:60]}" for i in (listing or burst or [])[:3])
        fire("S3", "; ".join(reasons) + (f" e.g. {eg}" if eg else ""))

    # S4 synthetic data + explicit no-real-system evaluation
    low = body.lower()
    syn = [t for t in SYNTHETIC_TERMS if t in low]
    no_real = NO_REAL_EVAL_RE.search(body)
    if len(syn) >= 2 and no_real:
        fire("S4", f"self-described {', '.join(syn)} data; '{no_real.group(0)[:80]}'")

    # S5 brand links / product domains / backlinks / repeated brand mentions
    support = (_supporting_repo(body) or "").lower()
    blog_raw = user.get("blog") or ""
    blog_host = urlparse(blog_raw if "://" in blog_raw else "https://" + blog_raw).netloc.lower().removeprefix("www.")
    backlinks = []
    other_author_repos = set()
    product_links = []   # (url, why)
    activity_text_hits = lambda marker: len({  # noqa: E731  author's outside items naming marker, in other repos
        i["repo"].lower() for i in items if _mentions(i, {marker})})
    author_names = {author, (support.split("/")[0] if support else ""), (support.split("/")[-1] if support else "")}
    for u in urls:
        host = _host_of(u) or urlparse(u).netloc.lower().removeprefix("www.")
        p = urlparse(u)
        path = p.path.strip("/").lower()
        if blog_host and host == blog_host:
            backlinks.append(u)
        elif any(b.lower().replace(" ", "") in host.replace("-", "") for b in brands if len(b) >= 4):
            backlinks.append(u)
        elif host == "github.com" and author and path.startswith(author + "/"):
            repo_path = "/".join(path.split("/")[:2])
            if repo_path not in (support, "buildngrowsv/pubroot-website"):
                other_author_repos.add(repo_path)
        elif host in candidate_hosts:
            label = _host_label(host)
            if _is_marketing_url(u):
                product_links.append((u, "marketing page (pricing/signup/demo/utm)"))
            elif len(label) >= 4 and activity_text_hits(label) >= CORROBORATION_REPOS:
                product_links.append((u, f"author's recent issues/PRs name '{label}' in 2+ other repos"))
            elif len(label) >= 4 and any(label in n.lower() for n in author_names if n):
                product_links.append((u, f"author/supporting repo is named after '{label}'"))
    # Linking one earlier repo of your own is normal prior work; 2+ looks like backlinking.
    if len(other_author_repos) >= 2:
        backlinks.extend(f"https://github.com/{r}" for r in sorted(other_author_repos))
    outside_disclosure = body.replace(disclosure, "") if disclosure else body
    brand_mentions = {b: len(re.findall(re.escape(b), outside_disclosure, re.I)) for b in brands}
    heavy = {b: n for b, n in brand_mentions.items() if n >= 2}
    if backlinks:
        fire("S5", f"links to affiliated sites: {', '.join(sorted(set(backlinks))[:3])}")
    elif product_links:
        fire("S5", "links to a commercial product domain not needed for reproducibility: "
                   + "; ".join(f"{u} ({why})" for u, why in product_links[:2]))
    elif heavy:
        fire("S5", "affiliated brand named outside the disclosure: "
                   + ", ".join(f"{b} x{n}" for b, n in heavy.items()))

    # S6 cheap generation
    reasons6 = []
    ph = PLACEHOLDER_RE.search(body)
    if ph:
        reasons6.append(f"placeholder '{ph.group(0)}'")
    empty = [t for t, u in MD_LINK_RE.findall(body) if not u.strip() or u.strip() in ("#", "http://", "https://")]
    if empty:
        reasons6.append(f"{len(empty)} empty link(s)")
    sources = _section(body, "sources") or _section(body, "references") or ""
    src_urls = URL_RE.findall(sources)
    dupes = {u for u in src_urls if src_urls.count(u) > 1}
    if dupes:
        reasons6.append(f"duplicate references: {', '.join(sorted(dupes)[:2])}")
    if reasons6:
        fire("S6", "; ".join(reasons6))

    return fired


def decide(signals: List[Dict], coverage: Optional[Dict] = None) -> str:
    """2+ signals reject. Otherwise, incomplete activity data fails CLOSED to manual-review, never pass."""
    if len(signals) >= REJECT_THRESHOLD:
        return "reject"
    if coverage is not None and not coverage.get("complete", True):
        return "manual-review"
    if len(signals) == 1:
        return "flag"
    return "pass"


# --- GitHub I/O ----------------------------------------------------------------

def _headers(token: str) -> Dict:
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}


def _get(url: str, token: str, params: Optional[Dict] = None):
    r = requests.get(url, headers=_headers(token), params=params, timeout=15)
    r.raise_for_status()
    return r.json()


def is_exempt(issue: Dict, repo_root: str) -> Optional[str]:
    login = ((issue.get("user") or {}).get("login") or "").lower()
    if not login:
        return "unknown author"
    if login in MAINTAINER_LOGINS:
        return f"maintainer/agent account @{login}"
    if (issue.get("user") or {}).get("type") == "Bot" or login.endswith("[bot]"):
        return "bot account"
    if issue.get("author_association") in TRUSTED_ASSOCIATIONS:
        return f"repo {issue.get('author_association', '').lower()}"
    try:
        from author_gating import is_on_allowlist
        if is_on_allowlist(login, repo_root):
            return "on review allowlist"
    except Exception:
        pass
    return None


def _search_issues(token: str, query: str):
    """
    Page through GET /search/issues. Returns (items, reasons). `reasons` is non-empty when the
    result cannot be trusted as complete: request failed, rate-limited, incomplete_results, or
    more matches than we are willing to page through.
    """
    items, reasons = [], []
    total = None
    for page in range(1, SEARCH_MAX_PAGES + 1):
        try:
            data = _get(f"{API}/search/issues", token,
                        {"q": query, "per_page": SEARCH_PER_PAGE, "page": page, "sort": "created", "order": "desc"})
        except requests.HTTPError as e:
            code = getattr(e.response, "status_code", None)
            why = "rate-limited" if code in (403, 429) else f"HTTP {code}"
            reasons.append(f"GitHub Search failed ({why})")
            return items, reasons
        except Exception as e:  # network error, bad JSON
            reasons.append(f"GitHub Search failed ({type(e).__name__})")
            return items, reasons
        total = data.get("total_count", 0)
        if data.get("incomplete_results"):
            reasons.append("GitHub Search returned incomplete_results")
        batch = data.get("items") or []
        items.extend(batch)
        if len(batch) < SEARCH_PER_PAGE or len(items) >= total:
            return items, reasons   # exhausted: a short final page is the end (total_count can include hidden items)
    # Hit the page cap with more results still available: the window is not fully covered.
    reasons.append(f"GitHub Search truncated ({len(items)} of {total} results)")
    return items, reasons


def _normalise_search_item(it: Dict) -> Dict:
    repo_url = it.get("repository_url") or ""
    repo = repo_url.split("/repos/", 1)[-1] if "/repos/" in repo_url else ""
    return {
        "kind": "pr" if "pull_request" in it else "issue",
        "repo": repo,
        "title": it.get("title") or "",
        "body": (it.get("body") or "")[:600],
        "created_at": it.get("created_at"),
    }


def search_activity(token: str, author: str, submitted: datetime, full_repo: str):
    """Author's issues and PRs on other people's repos in the pre-filing window, via the Search API."""
    start = (submitted - timedelta(days=WINDOW_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    end = (submitted + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    activity, reasons = [], []
    for qual in ("is:issue", "is:pr"):
        query = f"author:{author} {qual} created:{start}..{end} -user:{author} -repo:{full_repo}"
        raw, why = _search_issues(token, query)
        activity.extend(_normalise_search_item(i) for i in raw)
        reasons.extend(f"{qual}: {w}" for w in why)
    return activity, reasons


def gather_context(token: str, full_repo: str, issue: Dict) -> Dict:
    body = issue.get("body") or ""
    author = (issue.get("user") or {}).get("login", "")
    submitted = _parse_time(issue.get("created_at")) or datetime.now(timezone.utc)
    reasons: List[str] = []
    notes: List[str] = []
    user = {}
    if author:
        try:
            user = _get(f"{API}/users/{author}", token)
        except Exception as e:
            reasons.append(f"author profile unavailable ({type(e).__name__})")
    repo = {}
    support = _supporting_repo(body)
    if support:
        try:
            repo = _get(f"{API}/repos/{support}", token)
        except requests.HTTPError:
            repo = {}
    activity, search_reasons = ([], ["no author"]) if not author else search_activity(token, author, submitted, full_repo)
    reasons.extend(search_reasons)
    search_ok = not search_reasons
    events: List[Dict] = []
    events_truncated = False
    if author:
        try:
            for page in (1, 2, 3):
                batch = _get(f"{API}/users/{author}/events/public", token, {"per_page": 100, "page": page})
                events.extend(batch)
                if len(batch) < 100:
                    break
            if len(events) >= 300:
                oldest = min((_parse_time(e.get("created_at")) for e in events if e.get("created_at")), default=None)
                events_truncated = bool(oldest and oldest > submitted - timedelta(days=WINDOW_DAYS))
        except Exception as e:
            events_truncated = True
            notes.append(f"events unavailable ({type(e).__name__})")
    if events_truncated:
        # Only comments depend on the timeline once Search succeeded, so it is a note then;
        # without Search the timeline is the only data and a truncated page is a data gap.
        (notes if search_ok else reasons).append("public events timeline truncated before the 30-day window start")
    if search_ok:
        # Search has real titles for the whole window; the timeline only adds comments (PR titles are blank there).
        events = [e for e in events if e.get("type") == "IssueCommentEvent"]
    return {
        "body": body,
        "author": author,
        "issue_created_at": issue.get("created_at"),
        "user": user,
        "repo": repo,
        "activity": activity,
        "events": events,
        "coverage": {"complete": not reasons, "reasons": reasons, "notes": notes},
    }


def screen_issue(issue_number: int, token: str, full_repo: str, repo_root: str,
                 ignore_exemptions: bool = False) -> Dict:
    issue = _get(f"{API}/repos/{full_repo}/issues/{issue_number}", token)
    exempt = None if ignore_exemptions else is_exempt(issue, repo_root)
    result = {
        "issue": issue_number,
        "author": (issue.get("user") or {}).get("login"),
        "state": issue.get("state"),
        "labels": [l.get("name") for l in issue.get("labels", [])],
        "exempt": exempt,
    }
    if exempt:
        result.update({"signals": [], "count": 0, "decision": "exempt"})
        return result
    ctx = gather_context(token, full_repo, issue)
    signals = score_signals(ctx)
    coverage = ctx.get("coverage") or {"complete": True, "reasons": [], "notes": []}
    result.update({"signals": signals, "count": len(signals), "decision": decide(signals, coverage),
                   "coverage": coverage})
    return result


def apply_decision(result: Dict, token: str, full_repo: str) -> str:
    """Act on a screening result. Idempotent; never acts on closed issues."""
    n = result["issue"]
    if result["decision"] not in ("reject", "flag", "manual-review"):
        return "no action"
    if result.get("exempt"):
        return "no action (exempt)"
    if result.get("state") != "open":
        return "no action (issue not open)"
    h = _headers(token)
    base = f"{API}/repos/{full_repo}"

    def ensure_label(name, color, desc):
        requests.post(f"{base}/labels", headers=h, json={"name": name, "color": color, "description": desc},
                      timeout=15)  # 422 if it exists; fine

    if result["decision"] in ("flag", "manual-review"):
        # manual-review: the issue stays on the awaiting-approval path (review.yml posts the pending
        # notice for any decision other than reject); the label tells the maintainer why to look closely.
        ensure_label("seo-gaming-flag", "fbca04", "One SEO/reputation-gaming signal; reviewer should check (D-26)")
        requests.post(f"{base}/issues/{n}/labels", headers=h, json={"labels": ["seo-gaming-flag"]},
                      timeout=15).raise_for_status()
        return "flagged" if result["decision"] == "flag" else "flagged for manual review"

    if "seo-gaming" in (result.get("labels") or []):
        return "no action (already rejected)"
    ensure_label("rejected", "d73a4a", "Submission rejected")
    ensure_label("seo-gaming", "b60205", "Closed at screening: likely SEO/reputation gaming (D-26)")
    requests.post(f"{base}/issues/{n}/labels", headers=h, json={"labels": ["rejected", "seo-gaming"]},
                  timeout=15).raise_for_status()
    for stale in ("pending-review", "awaiting-approval"):
        requests.delete(f"{base}/issues/{n}/labels/{stale}", headers=h, timeout=15)
    requests.post(f"{base}/issues/{n}/comments", headers=h, json={"body": REJECT_COMMENT},
                  timeout=15).raise_for_status()
    requests.patch(f"{base}/issues/{n}", headers=h, json={"state": "closed", "state_reason": "not_planned"},
                   timeout=15).raise_for_status()
    return "rejected and closed"


def _summary_markdown(result: Dict, action: str) -> str:
    lines = [f"### SEO-gaming screen: issue #{result['issue']} (@{result.get('author')})",
             f"Decision: **{result['decision']}** ({result.get('count', 0)} signal(s)). Action: {action}."]
    if result.get("exempt"):
        lines.append(f"Exempt: {result['exempt']}")
    cov = result.get("coverage") or {}
    for r in cov.get("reasons", []):
        lines.append(f"- DATA GAP (fails closed to manual review): {r}")
    for n in cov.get("notes", []):
        lines.append(f"- note: {n}")
    if result.get("error"):
        lines.append(f"- screen error (fails closed to manual review): {result['error']}")
    for s in result.get("signals", []):
        lines.append(f"- {s['id']} {s['name']}: {s['evidence']}")
    return "\n".join(lines) + "\n"


def main(argv: List[str]) -> int:
    if len(argv) < 3 or argv[1] != "screen":
        print(__doc__)
        return 2
    issue_number = int(argv[2])
    apply = "--apply" in argv
    ignore = "--ignore-exemptions" in argv
    if apply and ignore:
        print("ERROR: --ignore-exemptions is for dry runs only")
        return 2
    json_out = argv[argv.index("--json") + 1] if "--json" in argv else None
    token = os.environ.get("GITHUB_TOKEN", "")
    full_repo = os.environ.get("GITHUB_REPOSITORY", "")
    repo_root = os.environ.get("GITHUB_WORKSPACE", os.getcwd())
    try:
        result = screen_issue(issue_number, token, full_repo, repo_root, ignore_exemptions=ignore)
        action = apply_decision(result, token, full_repo) if apply else "dry run"
    except Exception as e:  # fail CLOSED: never pass on a screen error (review.yml maps this to awaiting-approval)
        result = {"issue": issue_number, "decision": "manual-review", "signals": [], "count": 0,
                  "error": f"{type(e).__name__}: {e}"[:300]}
        action = f"none (screen error, failing closed to manual review: {type(e).__name__})"
    print(json.dumps(result, indent=2))
    print(f"Action: {action}")
    if json_out:
        with open(json_out, "w") as f:
            json.dump(result, f, indent=2)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"decision={result['decision']}\n")
            f.write(f"signal_count={result.get('count', 0)}\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(_summary_markdown(result, action))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
