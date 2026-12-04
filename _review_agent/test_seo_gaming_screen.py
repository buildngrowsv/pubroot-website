"""
Tests for seo_gaming_screen.py (D-26: reject likely SEO / reputation gaming).

Fixtures (all offline recorded JSON; NO live GitHub calls in this file):
  seo_screen_issue_323.json          #323, original timeline-events capture (17 Nov 2026)
  seo_screen_issue_323_search.json   #323, Search-API capture of the 30-day window (4 Dec 2026)
  seo_screen_issue_608.json          #608, Search-API capture (4 Dec 2026): the B27 false negative
  seo_screen_clean_outsider_237.json #237, a REAL past legit outsider (accepted + published): must pass
CLEAN_BODY below is a synthetic clean outsider, labelled as such.
"""

import copy
import json
import os
from unittest.mock import patch

import pytest

import seo_gaming_screen as s
from stage_4_build_review_prompt import _format_promotion_criterion, build_review_prompt

HERE = os.path.dirname(__file__)
FIXTURE = json.load(open(os.path.join(HERE, "test_fixtures", "seo_screen_issue_323.json")))

CLEAN_BODY = """### Article Title

Measuring cache hit rates in a production CDN

### Category

se/devops

### Article Body

We measured cache hit rates across 14 production edge regions for 30 days of
real traffic. Hit rate rose from 81% to 93% after normalising query strings.

## Sources

- [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111)

### Supporting Repository URL

https://github.com/alice/cdn-cache-study
"""


def clean_ctx():
    return {
        "body": CLEAN_BODY,
        "author": "alice",
        "issue_created_at": "2026-11-16T12:00:00Z",
        "user": {"public_repos": 25, "followers": 2, "created_at": "2019-01-01T00:00:00Z", "company": None, "blog": ""},
        "repo": {"created_at": "2026-06-01T00:00:00Z"},
        "events": [],
    }


def ids(signals):
    return sorted(x["id"] for x in signals)


def test_issue_323_scores_reject():
    sig = s.score_signals(FIXTURE)
    assert ids(sig) == ["S1", "S2", "S3", "S4"]
    assert s.decide(sig) == "reject"


def test_clean_outsider_paper_passes():
    sig = s.score_signals(clean_ctx())
    assert sig == []
    assert s.decide(sig) == "pass"


def test_disclosed_affiliation_alone_is_only_a_flag():
    ctx = clean_ctx()
    ctx["body"] += "\n## Author disclosure\n\nAlice is co-founder of Edgeworks, a CDN vendor.\n"
    sig = s.score_signals(ctx)
    assert ids(sig) == ["S1"]
    assert s.decide(sig) == "flag"


def test_academic_affiliation_is_not_a_signal():
    ctx = clean_ctx()
    ctx["body"] += "\n## Author disclosure\n\nAlice works at the University of Leeds.\n"
    assert s.score_signals(ctx) == []


def test_few_followers_alone_is_not_thin():
    ctx = clean_ctx()
    ctx["repo"] = {"created_at": "2026-11-16T11:40:00Z"}  # fresh repo, but established account
    assert "S2" not in ids(s.score_signals(ctx))


def test_fresh_repo_on_thin_account_fires_s2():
    ctx = clean_ctx()
    ctx["repo"] = {"created_at": "2026-11-16T11:58:00Z"}
    ctx["user"]["public_repos"] = 1
    assert "S2" in ids(s.score_signals(ctx))


def test_listing_campaign_needs_three_and_majority():
    ctx = clean_ctx()
    ev = lambda repo, title: {"type": "IssuesEvent", "repo": {"name": repo}, "created_at": "2026-11-10T00:00:00Z",
                              "payload": {"action": "opened", "issue": {"title": title}}}
    # three different products: only the share test applies (the same-product rule needs one name 3x)
    ctx["events"] = [ev("x/awesome-cdn", "Add Edgeworks"), ev("y/catalog", "Add Quuxlib API")]
    assert "S3" not in ids(s.score_signals(ctx))
    ctx["events"].append(ev("z/directory", "Listing request: Zorbatool"))
    assert "S3" in ids(s.score_signals(ctx))
    ctx["events"] += [ev(f"o/r{i}", "Fix crash on startup") for i in range(4)]
    assert "S3" not in ids(s.score_signals(ctx))  # listing requests no longer the majority


def test_backlinks_to_brand_domain_fire_s5():
    ctx = clean_ctx()
    ctx["body"] += "\n## Author disclosure\n\nAlice is CEO of Edgeworks.\n\nTry it at https://edgeworks.io/signup\n"
    assert {"S1", "S5"} <= set(ids(s.score_signals(ctx)))


def test_one_other_own_repo_link_is_fine_but_two_fire_s5():
    ctx = clean_ctx()
    ctx["body"] += "\nPrior work: https://github.com/alice/old-study\n"
    assert "S5" not in ids(s.score_signals(ctx))
    ctx["body"] += "\nSee also https://github.com/alice/product-landing\n"
    assert "S5" in ids(s.score_signals(ctx))


def test_placeholder_and_duplicate_refs_fire_s6():
    ctx = clean_ctx()
    ctx["body"] = ctx["body"].replace(
        "- [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111)",
        "- [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111)\n- [RFC](https://www.rfc-editor.org/rfc/rfc9111)\n- [x]()",
    )
    assert "S6" in ids(s.score_signals(ctx))


def test_maintainer_and_agent_accounts_are_exempt():
    assert s.is_exempt({"user": {"login": "buildngrowsv"}, "author_association": "NONE"}, HERE)
    assert s.is_exempt({"user": {"login": "someone"}, "author_association": "COLLABORATOR"}, HERE)
    assert s.is_exempt({"user": {"login": "dependabot[bot]", "type": "Bot"}}, HERE)
    assert s.is_exempt({"user": {"login": "danielmartinSR"}, "author_association": "NONE"}, HERE) is None


def test_screen_issue_exempt_author_never_rejected():
    issue = {"user": {"login": "buildngrowsv"}, "author_association": "OWNER", "state": "open", "labels": [],
             "body": FIXTURE["body"]}
    with patch.object(s, "_get", return_value=issue):
        r = s.screen_issue(1, "t", "o/r", HERE)
    assert r["decision"] == "exempt" and r["signals"] == []
    assert s.apply_decision(r, "t", "o/r") == "no action"


def test_apply_never_touches_closed_issue():
    r = {"issue": 323, "decision": "reject", "state": "closed", "exempt": None, "labels": []}
    with patch.object(s.requests, "post") as post, patch.object(s.requests, "patch") as p:
        assert "not open" in s.apply_decision(r, "t", "o/r")
        post.assert_not_called(); p.assert_not_called()


def test_apply_reject_labels_comments_and_closes_not_planned():
    r = {"issue": 9, "decision": "reject", "state": "open", "exempt": None, "labels": ["submission"]}
    with patch.object(s.requests, "post") as post, patch.object(s.requests, "patch") as p, \
            patch.object(s.requests, "delete"):
        assert s.apply_decision(r, "t", "o/r") == "rejected and closed"
    label_calls = [c for c in post.call_args_list if c.args[0].endswith("/issues/9/labels")]
    assert label_calls[0].kwargs["json"] == {"labels": ["rejected", "seo-gaming"]}
    comment = [c for c in post.call_args_list if c.args[0].endswith("/comments")][0].kwargs["json"]["body"]
    assert "promotional" in comment and "AgentSEO" not in comment
    assert p.call_args.kwargs["json"] == {"state": "closed", "state_reason": "not_planned"}


def test_screen_error_fails_closed_to_manual_review(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    with patch.object(s, "screen_issue", side_effect=RuntimeError("boom")):
        assert s.main(["x", "screen", "5", "--apply"]) == 0
    out = (tmp_path / "out").read_text()
    assert "decision=manual-review" in out and "decision=pass" not in out


def test_stage4_prompt_has_promotional_intent_criterion_and_signals():
    text = _format_promotion_criterion({"signals": [{"id": "S1", "name": "affil", "evidence": "co-founder"}]})
    assert "PROMOTIONAL INTENT" in text and "Disclosure of an affiliation does not cure this" in text
    assert "S1: affil" in text
    assert "flagged" not in _format_promotion_criterion(None)


def test_stage4_full_prompt_includes_rule_and_field(tmp_path):
    prompt = build_review_prompt(
        parsed_submission={"title": "t", "category": "se/x", "body": "b", "abstract": "a"},
        novelty_results={}, repo_data={}, repo_root=str(tmp_path), paper_id="2026-999",
    )
    assert '"promotional_intent"' in prompt
    assert "PROMOTIONAL INTENT OVERRIDES RULE 8" in prompt


# =============================================================================
# B27 (4 Dec 2026): the gate passed #608 with 0 signals. Hardened screen tests.
# =============================================================================

def load_fixture(name):
    return json.load(open(os.path.join(HERE, "test_fixtures", name)))


def item(repo, title, when, body="", kind="issue"):
    return {"kind": kind, "repo": repo, "title": title, "body": body, "created_at": when}


def test_issue_608_regression_rejects():
    ctx = load_fixture("seo_screen_issue_608.json")
    sig = s.score_signals(ctx)
    assert {"S1", "S3", "S5"} <= set(ids(sig))
    assert len(sig) >= 2 and s.decide(sig, ctx["coverage"]) == "reject"
    ev = {x["id"]: x["evidence"] for x in sig}
    assert "represents" in ev["S1"] and "Cloudbrowser" in ev["S1"]
    assert "cloudbrowser.tv" in ev["S5"]


def test_issue_323_search_fixture_regression_rejects():
    ctx = load_fixture("seo_screen_issue_323_search.json")
    sig = s.score_signals(ctx)
    assert {"S1", "S2", "S3", "S4"} <= set(ids(sig))
    assert s.decide(sig, ctx["coverage"]) == "reject"


def test_real_clean_outsider_237_passes():
    ctx = load_fixture("seo_screen_clean_outsider_237.json")
    assert ctx["coverage"]["complete"] is True
    sig = s.score_signals(ctx)
    assert sig == [], sig
    assert s.decide(sig, ctx["coverage"]) == "pass"


def test_608_old_style_inputs_would_have_missed_it():
    """Documents the bug: with only the 300-event timeline (blank PR titles, no Search) 608 scores < 2 on S3."""
    ctx = load_fixture("seo_screen_issue_608.json")
    ctx = {**ctx, "activity": [], "events": []}
    assert "S3" not in ids(s.score_signals(ctx))


@pytest.mark.parametrize("sentence", [
    "The author represents Acmecloud.",
    "This work was written on behalf of Acmecloud.",
    "I work at Acmecloud on the browser team.",
    "The author is a maintainer of Acmecloud.",
    "The author is affiliated with Acmecloud.",
    "I am the founder of Acmecloud.",
])
def test_broadened_affiliation_phrases_fire_s1_and_extract_brand(sentence):
    ctx = clean_ctx()
    ctx["body"] += f"\n## Affiliation and Conflicts\n\n{sentence}\n"
    sig = s.score_signals(ctx)
    assert "S1" in ids(sig), sentence
    assert "Acmecloud" in s.extract_brands(ctx["body"])


def test_brand_comes_from_attribution_section_not_only_profile_company():
    ctx = clean_ctx()
    ctx["body"] += "\n### AI / Tooling Attribution (optional)\n\nRan in the lab. The author represents Zorbex.\n"
    assert "Zorbex" in s.extract_brands(ctx["body"], "")
    assert "S1" in ids(s.score_signals(ctx))


def test_affiliation_words_in_citations_do_not_fire_s1():
    ctx = clean_ctx()
    ctx["body"] += ("\nThe maintainers of Python changed the parser. Work at Google scale is hard. "
                    "The table represents the measured values and the author thanks the reviewers.\n")
    assert "S1" not in ids(s.score_signals(ctx))
    ctx["body"] += "\n## Affiliation\n\nAlice works at the University of Leeds and represents the Leeds Institute.\n"
    assert "S1" not in ids(s.score_signals(ctx))


ORDINARY_CITATIONS = """
## References

- [arXiv](https://arxiv.org/abs/2401.00001)
- [DOI](https://doi.org/10.1145/12345)
- [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- [Wikipedia](https://en.wikipedia.org/wiki/WebSocket)
- [W3C](https://www.w3.org/TR/webdriver/)
- [NIST](https://csrc.nist.gov/publications)
- [University paper](https://cs.example.ac.uk/papers/x.pdf)
- [Gov data](https://data.example.gov/set)
- [Chrome docs](https://developer.chrome.com/docs/devtools/)
- [Playwright](https://playwright.dev/docs/api/class-browsertype)
- [AWS docs](https://docs.aws.amazon.com/s3/)
- [Repo](https://github.com/ChromeDevTools/chrome-devtools-mcp)
- [Some vendor docs](https://docs.somevendor.io/guide/connections)
"""


def test_ordinary_citations_do_not_trip_s5():
    ctx = clean_ctx()
    ctx["body"] += ORDINARY_CITATIONS
    assert "S5" not in ids(s.score_signals(ctx))   # includes an unknown vendor host with no corroboration


def test_s5_decoupled_from_brand_extraction_activity_corroboration():
    ctx = clean_ctx()   # no affiliation text at all -> no brand extracted
    ctx["body"] += "\nSee [the guide](https://somevendor.io/docs/connections).\n"
    assert s.extract_brands(ctx["body"]) == []
    assert "S5" not in ids(s.score_signals(ctx))
    ctx["activity"] = [
        item("a/one", "Docs: add somevendor connection example", "2026-11-14T00:00:00Z", "uses somevendor.io"),
        item("b/two", "Support somevendor endpoints", "2026-11-15T00:00:00Z", "see https://somevendor.io/docs"),
    ]
    sig = s.score_signals(ctx)
    assert "S5" in ids(sig) and "somevendor.io" in [x for x in sig if x["id"] == "S5"][0]["evidence"]


def test_s5_marketing_page_fires_without_brand():
    ctx = clean_ctx()
    ctx["body"] += "\nPlans: https://somevendor.io/pricing?utm_source=pubroot\n"
    assert "S5" in ids(s.score_signals(ctx))


def test_s5_filing_issues_in_the_vendors_own_repo_is_not_corroboration():
    ctx = clean_ctx()
    ctx["body"] += "\nSee [the guide](https://somevendor.io/docs/connections).\n"
    ctx["activity"] = [item("somevendor/sdk", "Bug: somevendor.io timeout", "2026-11-14T00:00:00Z"),
                       item("somevendor/docs", "Typo on somevendor.io", "2026-11-15T00:00:00Z")]
    assert "S5" not in ids(s.score_signals(ctx))


def test_s3_absolute_trigger_five_listings_whatever_the_share():
    ctx = clean_ctx()
    ctx["activity"] = [item(f"o/awesome-{i}", f"Add Tool{chr(65 + i) * 4}", "2026-11-10T00:00:00Z") for i in range(5)]
    ctx["activity"] += [item(f"x/code{i}", f"Fix parser crash {i}", "2026-11-11T00:00:00Z", kind="pr") for i in range(30)]
    sig = s.score_signals(ctx)
    assert "S3" in ids(sig)
    ctx["activity"] = ctx["activity"][:4] + ctx["activity"][5:]   # 4 distinct listings, 30 other items
    assert "S3" not in ids(s.score_signals(ctx))


def test_s3_same_product_three_listings_in_three_repos():
    ctx = clean_ctx()
    ctx["activity"] = [item("a/awesome-x", "Add Edgeworks", "2026-11-10T00:00:00Z"),
                       item("b/catalog", "Suggest Edgeworks for tools", "2026-11-10T01:00:00Z"),
                       item("c/directory", "Listing request: Edgeworks", "2026-11-10T02:00:00Z")]
    ctx["activity"] += [item(f"x/code{i}", f"Fix crash {i}", "2026-11-11T00:00:00Z", kind="pr") for i in range(10)]
    assert "S3" in ids(s.score_signals(ctx))
    ctx["activity"][2]["repo"] = "a/awesome-x"       # only two repos now
    assert "S3" not in ids(s.score_signals(ctx))


def test_ordinary_add_prs_are_not_listing_requests():
    ctx = clean_ctx()
    ctx["activity"] = [item(f"o/lib{i}", f"Add retry support for client {i}", "2026-11-10T00:00:00Z", kind="pr")
                       for i in range(8)]
    assert "S3" not in ids(s.score_signals(ctx))


BURST_BODY = CLEAN_BODY.replace("Measuring cache hit rates", "Measuring edge cache hit rates") + \
    "\n## Affiliation and Conflicts\n\nThe author represents Edgeworks.\n"


def test_s3_same_topic_burst_naming_the_brand():
    ctx = clean_ctx()
    ctx["body"] = BURST_BODY
    topic = "edge cache hit rates production traffic normalising query strings"
    ctx["activity"] = [
        item("a/cdn-one", "Docs: cache hit rates", "2026-11-14T00:00:00Z", f"{topic}; try Edgeworks", kind="issue"),
        item("b/cdn-two", "Clarify edge cache behaviour", "2026-11-14T10:00:00Z", f"{topic} via edgeworks.io", kind="pr"),
        item("c/cdn-three", "Explain query strings", "2026-11-15T10:00:00Z", f"{topic}, Edgeworks guide", kind="issue"),
    ]
    sig = s.score_signals(ctx)
    assert "S3" in ids(sig) and "burst" in [x for x in sig if x["id"] == "S3"][0]["evidence"]
    ctx["activity"][2]["created_at"] = "2026-11-20T10:00:00Z"        # outside the 48h window
    assert "S3" not in ids(s.score_signals(ctx))
    ctx["activity"][2]["created_at"] = "2026-11-15T10:00:00Z"
    ctx["activity"][2]["body"] = "totally unrelated gardening notes about Edgeworks"   # off topic
    assert "S3" not in ids(s.score_signals(ctx))


# --- Search API collection and fail-closed behaviour (all HTTP mocked) ---------

def _http_error(code):
    resp = type("R", (), {"status_code": code})()
    return s.requests.HTTPError(f"{code}", response=resp)


def _search_item(i, repo="o/r", title="Fix thing", pr=False, when="2026-11-10T00:00:00Z"):
    d = {"title": title, "body": "b", "created_at": when, "repository_url": f"https://api.github.com/repos/{repo}"}
    if pr:
        d["pull_request"] = {}
    return d


def _fake_get(search=None, events=None, user=None):
    def fake(url, token, params=None):
        if "/search/issues" in url:
            if isinstance(search, Exception):
                raise search
            return search(params) if callable(search) else search
        if "/events/public" in url:
            if isinstance(events, Exception):
                raise events
            return events if events is not None else []
        if "/users/" in url:
            return user or {"login": "bob", "public_repos": 20, "created_at": "2020-01-01T00:00:00Z"}
        if "/repos/" in url:                      # supporting repo lookup
            raise _http_error(404)
        raise AssertionError(url)
    return fake


ISSUE = {"user": {"login": "bob"}, "author_association": "NONE", "state": "open", "labels": [],
         "created_at": "2026-11-16T12:00:00Z", "body": CLEAN_BODY}


def test_search_api_queries_the_30_day_window_for_issues_and_prs():
    seen = []

    def search(params):
        seen.append(params["q"])
        return {"total_count": 1, "incomplete_results": False,
                "items": [_search_item(1, pr="is:pr" in params["q"], title="T " + params["q"][-6:])]}

    with patch.object(s, "_get", side_effect=_fake_get(search=search)), \
            patch.object(s.requests, "get", side_effect=AssertionError("live call")):
        ctx = s.gather_context("t", "o/pubroot", ISSUE)
    assert len(seen) == 2 and any("is:issue" in q for q in seen) and any("is:pr" in q for q in seen)
    for q in seen:
        assert "author:bob" in q and "created:2026-10-17T12:00:00Z..2026-11-16T13:00:00Z" in q and "-user:bob" in q
    assert {a["kind"] for a in ctx["activity"]} == {"issue", "pr"} and ctx["coverage"]["complete"] is True


@pytest.mark.parametrize("search", [
    _http_error(403),                                               # rate-limited
    _http_error(429),
    _http_error(500),
    ConnectionError("down"),
    {"total_count": 3, "incomplete_results": True, "items": [_search_item(1)]},
    {"total_count": 900, "incomplete_results": False, "items": [_search_item(i) for i in range(100)]},  # truncated
])
def test_search_failure_rate_limit_or_truncation_fails_closed(search):
    issue = dict(ISSUE)

    def get(url, token, params=None):
        if url.endswith("/issues/7"):
            return issue
        return _fake_get(search=search)(url, token, params)

    with patch.object(s, "_get", side_effect=get):
        r = s.screen_issue(7, "t", "o/r", HERE)
    assert r["signals"] == [] and r["coverage"]["complete"] is False and r["coverage"]["reasons"]
    assert r["decision"] == "manual-review"            # never "pass"


def test_short_final_page_is_not_truncation_even_if_total_count_is_larger():
    # GitHub's total_count can include items it does not return (hidden/removed); a short last page is the end.
    search = {"total_count": 75, "incomplete_results": False, "items": [_search_item(i) for i in range(72)]}
    with patch.object(s, "_get", side_effect=_fake_get(search=search)):
        ctx = s.gather_context("t", "o/pubroot", ISSUE)
    assert ctx["coverage"]["complete"] is True


def test_complete_search_with_no_signals_passes_and_events_truncation_is_only_a_note():
    old = [{"type": "IssueCommentEvent", "repo": {"name": "o/r"}, "created_at": "2026-11-12T00:00:00Z",
            "payload": {"issue": {"title": "x"}, "comment": {"body": "hi"}}}] * 100
    search = {"total_count": 0, "incomplete_results": False, "items": []}
    with patch.object(s, "_get", side_effect=_fake_get(search=search, events=old)):
        ctx = s.gather_context("t", "o/pubroot", ISSUE)
    assert ctx["coverage"]["complete"] is True and ctx["coverage"]["notes"]
    assert s.decide(s.score_signals(ctx), ctx["coverage"]) == "pass"


def test_events_truncation_without_search_is_a_data_gap():
    events = [{"type": "PushEvent", "repo": {"name": "o/r"}, "created_at": "2026-11-12T00:00:00Z"}] * 100
    with patch.object(s, "_get", side_effect=_fake_get(search=_http_error(403), events=events)):
        ctx = s.gather_context("t", "o/pubroot", ISSUE)
    assert not ctx["coverage"]["complete"]
    assert any("timeline truncated" in r for r in ctx["coverage"]["reasons"])


def test_profile_unavailable_is_a_data_gap():
    def get(url, token, params=None):
        if "/users/bob" in url and "events" not in url:
            raise _http_error(502)
        return _fake_get(search={"total_count": 0, "items": []})(url, token, params)
    with patch.object(s, "_get", side_effect=get):
        ctx = s.gather_context("t", "o/pubroot", ISSUE)
    assert not ctx["coverage"]["complete"]


def test_reject_beats_incomplete_data_and_incomplete_data_beats_flag_and_pass():
    two = [{"id": "S1", "name": "", "evidence": ""}, {"id": "S5", "name": "", "evidence": ""}]
    gap = {"complete": False, "reasons": ["x"]}
    assert s.decide(two, gap) == "reject"
    assert s.decide(two[:1], gap) == "manual-review"
    assert s.decide([], gap) == "manual-review"
    assert s.decide(two[:1], {"complete": True}) == "flag"
    assert s.decide([], {"complete": True}) == "pass"
    assert s.decide([]) == "pass"       # pure scoring callers without coverage info


def test_manual_review_labels_flag_only_and_never_closes_or_comments():
    r = {"issue": 9, "decision": "manual-review", "state": "open", "exempt": None, "labels": ["submission"]}
    with patch.object(s.requests, "post") as post, patch.object(s.requests, "patch") as p, \
            patch.object(s.requests, "delete"):
        assert s.apply_decision(r, "t", "o/r") == "flagged for manual review"
    label_calls = [c for c in post.call_args_list if c.args[0].endswith("/issues/9/labels")]
    assert label_calls[0].kwargs["json"] == {"labels": ["seo-gaming-flag"]}
    assert not [c for c in post.call_args_list if c.args[0].endswith("/comments")]
    p.assert_not_called()


def test_review_yml_keeps_manual_review_on_the_awaiting_approval_path():
    """review.yml posts the pending-approval notice + awaiting-approval label for any decision != reject."""
    wf = open(os.path.join(HERE, "..", ".github", "workflows", "review.yml")).read()
    assert "steps.screen.outputs.decision != 'reject'" in wf
    assert "manual-review" not in wf        # no workflow change is needed or made


def test_thresholds_are_documented_and_match_the_rule():
    assert s.REJECT_THRESHOLD == 2                    # seo-gaming-rule.md: 2+ signals = reject
    doc = s.__doc__
    for needle in ("manual-review", "50%", str(s.LISTING_ABSOLUTE), f"{s.BURST_HOURS}h", "Search API"):
        assert needle in doc, needle
