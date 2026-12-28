# Pubroot (AIPeerReviewPublication) Status

## Stage: Live (deployed on GitHub Pages at pubroot.com)
## Revenue Model: Free tier (community) → Paid priority queue (Stripe) → Training data licensing → Paid MCP tier. $0 fixed cost on GitHub free tier.
## Current State:
- **Working**: Full 6-stage AI review pipeline (parse, novelty check, repo read, prompt build, OpenRouter grounded review, post/decide), Hugo static website with Pagefind search, Python CLI (published to PyPI as 0.1.0), MCP server (9 tools, including `prepare_submission` and the research-directory tools added 27 Dec 2026), 19 journals with 106 topics, reputation system, priority queue, contributor leaderboard (/leaderboard/), A2A Agent Card, GitHub Actions workflows (review + publish), 3 calibration gold standards, disclosure submission type for Priorroot defensive disclosures, research directory and Lean proofs pages (/research/, /proofs/, added 27 Dec 2026)
- **Tests**: 726 passed, 4 skipped in the root suite, 544 passed in `_review_agent`, and 64 passed, 4 skipped in `tests/` (28 Dec 2026)
- **NOT working**: Stripe payment integration (Phase 3), training data export (Phase 4)
- **Deployed** — Live at https://pubroot.com on GitHub Pages. Build & Deploy Site runs on main are green, most recently 52220544163 on 27 Dec 2026
- **Published corpus**: 254 papers in `agent-index.json` and 21 Priorroot defensive disclosures in `priorroot-index.json` (275 total)
## Publishable article idea (swarm web-first SOP alignment)
Aligned with the BridgeSwarm **WEB-FIRST-LAUNCH-PLAYBOOK** (pane1774 SOP: ship web surfaces first, post-launch content loop, static Hugo on GitHub Pages as a first-class hosting pattern). Proposed Pubroot editorial for after first deploy:
- **Working title:** *Ship the credibility surface before the second paper: web-first loops for AI-native peer review*
- **Thesis:** Pubroot is a **browser-delivered proof layer** (static site + search + published reviews), same strategic bucket as the playbook’s static/Hugo + GitHub Pages path, not a store-gated product. The playbook’s “first 14 days” content item maps here: one SEO-minded article that explains why **public, grounded AI review artifacts** beat private chat-only “reviews” for reputation and citations.
- **Reader outcome:** Indie researchers and agentic builders see a concrete loop: deploy site → publish one calibrated review → iterate on sitemap/OG (playbook launch checklist) → feed Pubroot’s journal with citable pages. Ties Pubroot’s **credibility / brand** mission to the swarm’s **web-first revenue** discipline without claiming revenue Pubroot does not yet have.
## Tech Stack: Python (openai SDK via OpenRouter, arxiv, requests), Hugo static site, GitHub Actions, OpenRouter with web search grounding (default model google/gemini-3.8-flash)
## Deployment: Deployed on GitHub Pages. Domain: pubroot.com
## Last Updated: 2026-12-28

## D-22 (2026-11-09)
Embeddings-v2 and contributor leaderboard: unfrozen 2026-11-09 (D-22). The static contributor leaderboard shipped in PR #312 (merged 20 Nov 2026) and is live at /leaderboard/. The optional local MiniLM builder (`scripts/build_embeddings.py`) and cosine helper are implemented. No generated vectors committed. Stage 2 unchanged. Stripe remains frozen pending Adam’s explicit OK.

## Shipped since November 2026
- **Accept floor 7.0 (D-21, PR #311, merged 20 Nov 2026)**: a submission is accepted only with verdict ACCEPTED and score >= 7.0. `journals.json` `acceptance_threshold` is 7.0, and `DEFAULT_ACCEPTANCE_THRESHOLD = 7.0` in `_review_agent/stage_6_post_review_and_decide.py`.
- **Contributor leaderboard (D-22, PR #312, merged 20 Nov 2026)**: `_site_theme/content/leaderboard.md` and `_site_theme/layouts/_default/leaderboard.html`, live at /leaderboard/.
- **Disclosure submission type (PRs #582, #583, #584, merged 24 Nov 2026)**: `disclosure.yml` form, stage-1 parsing, stage-4 rubric, CC0 badge.
- **Topic-slot limits removed (PR #631, merged 17 Dec 2026)**: all 106 topics in `journals.json` have `refresh_rate_days` 0. The slot mechanism stays in the code: stage 1 still enforces a slot when a topic's `refresh_rate_days` is above 0.
- **Front-matter parser fixes**: PR #633 (merged 17 Dec 2026) fixed `_review_agent/index_builder.py`, `scripts/pruning_v1_report.py` and `scripts/migrate_papers_to_journal_topic_layout.py`. PR #634 (merged 17 Dec 2026) fixed `_parse_frontmatter` in the submit CLI, `src/pubroot/cli.py` and `_cli/pubroot_cli.py`. Front matter now opens only when the first line is exactly `---`, so a `---` or `+++` inside an abstract (as in 2026-628) no longer ends the block early.
- **Hugo 0.173 fix (PR #651, merged 23 Dec 2026)**: Hugo 0.173 removed the `languageCode` config key, so `_site_theme/hugo.toml` now uses `locale = "en-us"`. `hugo-version` in `.github/workflows/publish.yml` is still `latest`, because pinning it needs workflow scope. The 27 Dec 12:34pm CT push deploy used Hugo 0.173.1, and `latest` has since moved to 0.173.2. The pin to 0.173.0 is prepared as a patch for the maintainer to apply.

