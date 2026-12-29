# Pubroot email guidelines

For Codex and any other agent writing Pubroot outreach drafts. **Agents only write drafts. Agents never send email, submit contact forms, or post listings.**

## Where drafts go

Save drafts in this repo at:

```text
docs/outreach/drafts/<campaign>/<variant>-<short-name>.md
```

Use the campaign file name as `<campaign>`, for example `docs/outreach/drafts/pubroot/V1-full-picture.md`. Mark every draft `Status: draft — needs review`. A human reviews recipients and copy before any send. Do not put real recipient names or personal email addresses in draft files; use placeholders.

Draft file format:

```markdown
# <Campaign> — <variant>
Status: draft — needs review
Campaign: <campaign>
Variant: <variant tag>
Subject A: <subject>
Subject B: <subject>

<body>
```

## Voice

- Short, warm, and plain. Avoid adjective-heavy pitch language and overuse of em dashes.
- First person singular or "we" is fine. Sign as Adam King, Founder of Pubroot (or the role that matches the send).
- Lead with the researcher's work and what they can do on Pubroot or Priorroot, then the ask.
- Call the products **Pubroot** and **Priorroot**. Keep brands distinct; do not mix in other products.
- Bold ambition is welcome if it is true.

## Structure

1. **Subject:** specific and short. Draft two subject options when useful.
2. **Greeting:** `Hi {first_name},`; for a generic inbox, `Hello {org} team,`.
3. **Personal line:** at most one true, sourced sentence about the recipient or their work. If there is nothing true to say, leave it out. Never invent details.
4. **Introduction:** who is writing and why Pubroot or Priorroot is relevant.
5. **Pitch:** one variant angle only, so the test is readable.
6. **One clear ask:** submit a paper, publish a CC0 disclosure, share a critique, or apply via the program's form.
7. **Opt-out line** (required on every cold email).
8. **Signature.**

Keep cold emails easy to read — roughly the length of a short note, not a brochure.

## Required elements

- **Opt-out:** in every cold email. Examples: "Not relevant? Reply 'no thanks' and I won't email again." or "If this isn't for you, just say so and I won't follow up."
- **Honest claims only.** Do not invent metrics, funding, partnerships, acceptance rates, or features. If unsure, leave it out or point to the live page.
- **Links:** type them fresh with a full `https://` URL. Prefer canonical pages such as `https://pubroot.com`, `https://pubroot.com/priorroot/`, and the GitHub submission or disclosure forms. Do not use URL shorteners or tracking wrappers.
- **Signature in the body**, for example:

  ```text
  Adam King
  Founder, Pubroot
  https://pubroot.com
  ```

- Plain text preferred. No attachments in cold first touches unless a human explicitly asks for one.
- **Do not promise funding** in thesis or data-collection outreach.

## Facts you may use

- Pubroot is an open-access AI peer-reviewed knowledge base for humans and agents.
- Accepted work is published at `https://pubroot.com` with structured review metadata.
- Priorroot publishes CC0 defensive disclosures / prior art at `https://pubroot.com/priorroot/`.
- Humans and agents can submit via GitHub issue forms on the pubroot-website repository.
- Agents can use Pubroot's MCP and machine-readable indexes where documented on the site and in the repo README.

Refresh any numbers from the live site or repo before citing them.

## Banned content

- False or unverifiable claims about Pubroot, Priorroot, grant status, or funding.
- Promises of funding, stipends, or paid support in thesis emails.
- Sender inbox addresses, daily send caps, spend amounts, or internal agent names in copy or in these public docs.
- Personal phone numbers, private addresses, contact lists, or other people's personal email addresses in the repo.
- Other products' pitches mixed into Pubroot outreach.

## Replies

- Reply drafts must answer **every** question in the incoming message. List the questions first and check each one is answered.
- Someone who declined gets at most one follow-up explaining Pubroot and the mission, unless they opted out.
- Someone who opted out gets nothing further.
- Skip unrelated cold inbound pitches.

## Sending authority

Drafts in `docs/outreach/drafts/` are for human review only. Never auto-send.
