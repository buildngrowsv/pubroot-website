# Pubroot outreach docs

Reference material for agents and Codex drafting Pubroot outreach. This folder is **not** part of the public Hugo site; it is agent-facing documentation in a public repo, so keep it free of sender inboxes, send caps, spend figures, personal contact data, and other products.

## Purpose

Pubroot outreach invites researchers and agents to:

1. **Submit papers** for AI peer review and open-access publication at [https://pubroot.com](https://pubroot.com).
2. **Publish CC0 prior art** through **Priorroot** at [https://pubroot.com/priorroot/](https://pubroot.com/priorroot/).
3. **Apply for research grants** (cash or compute) that support Pubroot research and related open science work.
4. **Use Pubroot for thesis publication** and as a venue for surveys, datasets, and data collection — without promising funding.

## Contents

| Path | Use it for |
|---|---|
| [campaigns/pubroot.md](campaigns/pubroot.md) | Core research outreach: submissions, Priorroot disclosures, critiques, MCP/agent builders |
| [campaigns/pubroot-research-grants.md](campaigns/pubroot-research-grants.md) | Grant and compute-credit program applications |
| [campaigns/pubroot-thesis.md](campaigns/pubroot-thesis.md) | Thesis authors needing publication or data-collection venues |
| [email-guidelines.md](email-guidelines.md) | Voice, opt-out, claims, links, replies, and draft workflow |
| [drafts/](drafts/) | Review-only email drafts — never auto-sent |

Contact lists, send logs, and CRM records stay off-repo.

## How to use these docs

1. Read the campaign file for audience, offer, variants, and kill rules.
2. Follow [email-guidelines.md](email-guidelines.md) when drafting.
3. Save drafts under `docs/outreach/drafts/<campaign>/` with `Status: draft — needs review`.
4. A human reviews and sends. Agents and Codex **never** send email, submit forms, or post listings.

## Site build

Hugo's `contentDir` and module mounts point at `papers/` and theme content only. `docs/outreach/` is intentionally outside those mounts so these pages are not published to [https://pubroot.com](https://pubroot.com).
