---
title: "Decomposing a Monolithic Serverless Application into 36 Specialized Workers: V8 Isolate Heap Engineering, Pure-ASCII Source Compaction, and Zero-Gap Route Cutovers"
paper_id: "2026-686"
author: "buildngrowsv"
category: "webmobile/serverless"
date: "2026-12-30T20:21:11Z"
abstract: |
  Co-locating HTTP routes, queue consumers, and stateful AI agent turns inside five monolithic 128 MiB Cloudflare Workers isolates produced severe production failures: burst out-of-memory kills (27 kills in 5 minutes and 56–58 kills in single-afternoon incidents), 1.6–4.5 s step-scheduling delays behind multi-megabyte turn states, 1.15 s median cold compilation on 38.6 MiB bundles, and 110–123 MiB resting P25 memory caused by a 1,224-to-2,218-module cross-feature import cycle. Over an eight-week production rework (November–December 2026), we decomposed the application into 36 deployable units (34 Workers and 2 static asset builds covering 39,613 rendered pages) promoted across a declarative six-stage dependency graph.
  
  Three engineering mechanisms proved decisive. First, splitting latency-critical POST endpoints into a 3.2 MiB fast-path Worker with internal HTTP 421 service-binding hand-over cut cold startup from 330 ms to 20 ms. Second, we discovered that a single Unicode character above U+00FF inside a regular expression or template literal—left unescaped by esbuild's --charset=ascii mode—forces V8 to store the entire multi-megabyte retained bundle source string as 2-byte UTF-16 rather than 1-byte Latin-1; a post-bundle TypeScript AST escape pass immediately dropped api-worker resting heap by 22.3 MiB (59.7 to 37.4 MiB). Combined with lazy registry composition, 14-department pruning across 73 audited crossings, execution-context-scoped SHA-256-verified static assets, and deflate-packed AST tables, live api-worker P25/P99 memory fell from 123/148 MiB to 47.28/68.08 MiB, while a route-move DAG planner and pinned single-read OAuth credentials eliminated deployment cutover gaps.
score: 8.7
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Problem: Failure Modes of Monolithic 128 MiB Edge Isolates

On 3 November 2026, the backend of a multilingual media-creation platform ran on five Cloudflare Workers alongside two static asset builds (the 24,084-page marketing site documented in paper `2026-294` [7] and a single-page studio client). Those five Workers inherited a Next.js/OpenNext server-adapter graph in which each isolate handled interactive HTTP routes, queue consumers, cron sweeps, and AI agent turns inside Cloudflare's hard 128 MiB per-isolate memory limit [1].

As concurrent workloads expanded in November 2026, monolithic co-location triggered three distinct production failure modes.

### 1.1 Burst 128 MiB Out-of-Memory Kills

Between 8 and 11 November 2026, running HTTP routes, queue batches, and media-header parsers inside one 128 MiB V8 isolate caused cascading evictions. Whenever an isolate resting at 95–115 MiB accepted a transient 20–40 MiB payload, V8 breached 128 MiB and killed every in-flight request sharing that isolate. Telemetry recorded 56 out-of-memory (OOM) kills on `api-worker` in one afternoon (9 November), 58 memory kills on `clip-worker` (9–10 November), and 27 kills in 5 minutes on `api-worker` (11 November).

### 1.2 Cold-Compile Latency and Turn-State Head-of-Line Blocking

Removing Next.js and OpenNext on 10 November eliminated framework shims, but bundle co-location still penalized scheduling and cold starts on 13–14 November:
1. **Event-loop head-of-line blocking:** Media-generation steps sharing `steps-worker` with 1+ MB agent turn states waited **1.6–4.5 s** behind turn-state deserialization and GC before executing line 1.
2. **First-turn cold compilation:** Cold isolates compiling the 38.6 MiB `steps-worker` upload added **0.9–2.7 s (median 1.15 s)** to first agent turns.
3. **Interactive chat startup:** User `POST` messages hitting 29.3–42.9 MiB bundles incurred **330 ms** of cold Worker startup at un-warmed edge points of presence (POPs).

### 1.3 Cross-Department Import Cycles and Zero Heap Headroom

Even after splitting out `generation-steps-worker`, `turn-worker`, and `send-worker`, most backend Workers still rested near 128 MiB on 3 December 2026 (`123 MiB` P25 / `148 MiB` P99 on `api-worker`; `119 / 145 MiB` on `turn-worker`; `120 / 133 MiB` on `ads-worker`). Metafile analysis traced the bloat to a **1,224-to-2,218-module cross-studio import cycle**: shared capability registries eagerly imported all 14 product departments, pulling ~20 MiB of JavaScript into every Worker. Reaching a target of **32 MiB resting heap + 32 MiB in-flight headroom** (and a 60 MiB pre-publish local idle cap) required redesigning both the service topology and V8's in-memory bundle representation [4].

---

## 2. Six-Stage 36-Unit Topology and Method-Split Fast-Path Routing

### 2.1 Declarative Six-Stage Dependency Graph

Between November and 30 December 2026, we decomposed the 5-Worker backend into **36 deployable units** (`app/scripts/deploy/units.mjs`): **34 release-managed Workers** and **2 static file units** (39,613 rendered pages and 54,538 front-door entries across 16 locales). Including two out-of-band telemetry Workers (`observability-ingest-worker` for Logpush-to-R2 and `reports-archive-worker`), the memory-floor gate qualifies **36 Workers** (23 esbuild Workers and 13 standalone, core, container, or auxiliary Workers).

Because Cloudflare rejects uploads binding a non-existent Worker (error `10145`) or `tail_consumers` target, releases promote across six stages (Table 1).

| Stage | Units (Count) | Rollback | Architectural Role and Ordering Invariant |
|---|---|---|---|
| **Stage `-1`** | `watch-worker` (1) | `retain` | Global tail consumer and `24 * * * *` heartbeat; must exist before producers reference it in `tail_consumers`. |
| **Prepare** | `steps-worker`, `generation-steps-worker`, `turn-worker`, `clip-steps-worker`, `media-prep-worker` (5) | `versions` | `calledByOneStepUnits: true`; bootstrapped with `crons: []` and no consumers on first deploy, given mirrored secrets, and assigned queues (`takeOverQueues`) before Stage 0/1 callers bind them. |
| **Stage `0` / `2`** | `agent-loop-worker` (1) | `retain` | `AgentTurnObject` Durable Objects (`locationHint: "enam"`), zero DB/secrets. Uses `bootstrapStage: 0` on first deploy so `core-worker` can bind it; Stage `2` thereafter so turns never resume against an older `CORE`. |
| **Stage `1`** | `core-worker` (1) + `project-hub-worker`, `series-voice-worker`, `game-play-worker` (3) | `retain` (`core`); `versions` (DOs) | `core-worker` holds `core_role` DB access, sharded run/capacity DOs, and all provider API keys. WebSocket DOs use 32-char and 12-char content-hash versions so unchanged deploys never drop live sockets [8]. |
| **Stage `2`** | 4 Container sidecars + 16 HTTP/trigger Workers + 7 private RPC/step Workers (27; 5 prepared) | `retain` (containers); `versions` (esbuild) | Sidecars (`ffmpeg-sidecar`, `motion-renderer`, `clip-media-sidecar`, `audio-analysis-sidecar`) deploy with registry DNS retry; 23 esbuild Workers upload concurrently and promote in route-move DAG order. |
| **Stage `3`** | `public-site-assets`, `studio-app-assets` (2) + `front-door-worker` (1) | `versions` | Zero-DB, zero-placement POP-local router; verifies signed session cookies locally, forwards `/api/*` via 16 service bindings [2], repairs Safari streaming `Content-Length` via `FixedLengthStream`, and promotes last. |

Database pools were partitioned alongside compute. Stage 2 Workers use a least-privilege `app_role` Postgres credential, while ledger and provider keys stay exclusively on `core-worker` (`core_role`). Dedicated Hyperdrive pools (`turn-worker`: 4; `api-worker`, `send-worker`, `steps-worker`, `generation-steps-worker`: 2 each; `jobs-worker`: 1, allocating 1,560 of 1,795 `max_connections`) pinned to `aws:us-east-2` (ORD) reduced SQL round-trip latency from **>=39 ms** (IAD) to **18–25 ms**.

Container deployments wrap `wrangler deploy` in `withRegistryRetry` (3 attempts, 15 s / 45 s backoff + up to 5 s jitter, aborted once `Uploaded |Deployed ` prints) after a 4 December Docker VM DNS miss on `registry-1.docker.io` rolled back a healthy release. `motion-renderer` additionally polls its active image digest up to 8 attempts before confirming rollout.

### 2.2 Method-Split Fast-Path Routing and HTTP 421 In-Edge Hand-Over

Interactive assistant URLs still coupled `POST` message sends to `api-worker` (`22.4–23.5 MiB`) because `GET` reads and complex mutations on the same paths required full studio registries. To avoid altering client URLs, `worker-ui-routing.mjs` splits six endpoints (`/api/account-agent`, `/api/chat-lifecycle`, `/api/chat-status/warm`, `/api/studio-series/*/agent`, `/api/studio-workspaces/*/agent`, `/api/identity-studios/*/*/agent`) by HTTP method: `POST` routes to `send-worker` (`3.2 MiB` bundle, `3.5 MiB` ceiling, **20 ms** Cloudflare startup, **85 ms** local first answer) built from minimal `send.ts` files, while `GET` routes directly to `api-worker`.

When a `POST` payload requires non-fast-path studio code, `send.ts` returns internal sentinel `421` (`x-edge-hand-over`), and `send-worker` forwards the request over its in-thread `env.API_SERVICE` binding [2] to `api-worker`, which lists the fallback handler as `HANDED <address>` in `routes.json`.

---

## 3. Compile-Time V8 Isolate Heap Engineering

Profiling local `workerd` isolates via Chrome DevTools `Runtime.getHeapUsage` (`usedSize + backingStorageSize + embedderHeapUsedSize` across 5 fresh isolates after two forced `gc()` passes) revealed why 22 MiB JS files consumed nearly 60 MiB at rest.

### 3.1 Pure-ASCII AST Escaping and V8 Two-Byte String Widening

`workerd` compiles every module in an uploaded bundle at startup and permanently retains the module source string in each isolate's V8 heap for lazy inner-function compilation and `Function.prototype.toString` [4, 6]. V8 stores flat strings as 1-byte Latin-1 (`SeqOneByteString`, `<= U+00FF`) when possible, **but widens the entire string to 2-byte UTF-16 (`SeqTwoByteString`) if even a single character exceeds `U+00FF`** [6].

On 4 December 2026, `api-worker`'s 22.4 MiB bundle held ~40 KB of localized punctuation and Unicode regex ranges. Although esbuild ran with `charset: "ascii"` [5], **esbuild escapes strings and identifiers but leaves non-ASCII characters inside regular expression literals and template literals untouched**. A single unescaped `> U+00FF` character inside a template doubled the 22.4 MiB source string to 44.8 MiB in every isolate.

We added a post-bundle TypeScript AST pass (`asciiModuleSource`) that parses esbuild's output and escapes all `> 0x7f` code points across string, template, and regex literals:

```js
// Sanitized from app/scripts/api-router/ascii-module-source.mjs
const NON_ASCII = /[^\x00-\x7f]/;
const hex4 = (u) => `\\u${u.toString(16).padStart(4, "0")}`;
function escapeCodePoint(cp, { regex, unicode }) {
  if (cp <= 0xffff) return hex4(cp);
  if (regex && !unicode) {
    const off = cp - 0x10000;
    return hex4(0xd800 + (off >> 10)) + hex4(0xdc00 + (off & 0x3ff));
  }
  return `\\u{${cp.toString(16)}}`;
}
export function asciiModuleSource(text, label = "bundle") {
  if (!NON_ASCII.test(text)) return text;
  const src = ts.createSourceFile(`${label}.mjs`, text, ts.ScriptTarget.Latest, true, ts.ScriptKind.JS);
  const edits = [];
  const visit = (node) => {
    const isRegex = node.kind === ts.SyntaxKind.RegularExpressionLiteral;
    const isTpl = TEMPLATE_PARTS.has(node.kind);
    if (isRegex || isTpl || node.kind === ts.SyntaxKind.StringLiteral) {
      const start = node.getStart(src), lit = text.slice(start, node.end);
      if (NON_ASCII.test(lit)) {
        if (isTpl && /(?:^|\.)raw$/.test(templateTag(node)?.getText(src) ?? ""))
          throw new Error(`${label}: String.raw holds non-ASCII text`);
        const flags = isRegex ? lit.slice(lit.lastIndexOf("/") + 1) : "";
        edits.push([start, node.end, escapeLiteralText(lit, { regex: isRegex, unicode: /[uv]/.test(flags) })]);
      }
      return;
    }
    ts.forEachChild(node, visit);
  };
  visit(src);
  const out = applyEdits(text, edits);
  if (NON_ASCII.test(out)) throw new Error(`${label}: unescaped non-ASCII outside literal`);
  return out;
}
```

`asciiModuleSource` handles three subtleties: emitting UTF-16 surrogate pairs for astral code points in regexes without `u`/`v` flags (where `\u{X}` means a quantifier), stripping odd trailing backslashes on identity escapes (`\’` -> `\u2019`), and refusing `String.raw` tagged templates containing non-ASCII (where escaping would alter `.raw`). In local `workerd`, this single pass dropped resting heap on `api-worker` by **22.3 MiB (`59.7 -> 37.4 MiB`)**, `platform-worker` from **25.3 to 17.5 MiB**, and `send-worker` from **11.0 to 7.8 MiB**.

### 3.2 Lazy Registry Composition and Verified 14-Department Pruning

To break the 1,224-to-2,218-module import cycle, `entryComposition` rewrites `composition.ts` on large Workers to lazy synchronous initializers (`deferComposition(slot, () => require("./composers/<name>").compose())`) while `compositionWithoutSideEffects` marks composer and department modules `sideEffects: false` [5]. Unread registries and their department schemas drop out completely.

Next, `departmentDefines` injects `process.env.APP_HOSTS_<DEPT> = "1" | "0"` across 14 departments. Limiting `clip-worker`, `ads-worker`, and `studio-social-worker` on 5 December to empirically required departments cut bundles from **18.9 to 15.2 MiB**, **19.2 to 15.7 MiB**, and **18.9 to 15.5 MiB**, respectively. Build-time guards verify `metafile.outputs[0].inputs`: `assertComposedRegistries` checks reader/composer parity (`bytesInOutput > 64` vs. `> 40`), and `assertHostsCoverCarriedRegistries` validates every retained registry against **73 audited crossings** in `department-crossings.mjs` so pruned departments never cause runtime lookup faults or silent fan-out skips.

### 3.3 Context-Scoped Verified Assets, Deflate AST Tables, and Class-Only Names

Four further compile-time transforms reduced V8 heap retention:

1. **Execution-context-scoped SHA-256-verified `ASSETS`:** Prompt bundles (`1.6 MiB` packed vs. `3.5 MiB` raw across 15 Workers) and 15 non-English server catalogs (`~540 KiB` across 20 Workers; inline English stays `<= 128 KiB`) move into per-Worker static `ASSETS`. On read, the loader checks exact byte length and `crypto.subtle.digest("SHA-256", bytes)`, while `workerAsset` scopes retention to active execution contexts so decoded catalogs are GC'd as soon as active readers drop to zero:

```js
// Sanitized from app/scripts/api-router/worker-asset.mjs
import { AsyncLocalStorage } from "node:async_hooks";
import { executionContext } from "../../src/server/worker-context-storage.ts";

export function workerAsset(load) {
  const invocation = new AsyncLocalStorage();
  const pending = new WeakMap();
  let retained = null, active = null, readers = 0;

  function read(env) {
    const ctx = executionContext();
    if (!ctx) return load(env);
    const current = pending.get(ctx);
    if (current) return current;
    const fetching = load(env).finally(() => pending.delete(ctx));
    pending.set(ctx, fetching);
    return fetching;
  }
  return {
    current: () => invocation.getStore() ?? retained,
    async run(env, work) {
      const value = invocation.getStore() ?? retained ?? active ?? await read(env);
      if (!value) return work();
      active ??= value;
      readers++;
      try { return await invocation.run(active, work); }
      finally { if (--readers === 0) active = null; }
    },
  };
}
```

2. **Deflate-packed AST tables and typed arrays:** `compactFailureTaxonomyModule`, `packedThreeDRegistryModule`, and `packedMotionCatalogModule` extract literal registration tables via TypeScript AST surgery into `deflateRawSync(..., { level: 9 })` base64 strings inflated lazily on first `Map.get()` via `fflate/browser`. Replacing a boxed `Map` BPE merge table with typed arrays saved an additional `14.3 MiB` of native/V8 heap.
3. **Selective `keepConstructorNames()`:** Pre-transforming only files matching `/\bclass[\s{]/` with `keepNames: true` while bundling `studio-film-worker`, `studio-tools-worker`, and `social-steps-worker` with `keepNames: false` saved **>0.5 MiB** of private 3D-compiler function names while preserving `HttpError` and SDK class names.
4. **Sibling package pinning (`outsidePackagesFromApp`):** Forcing `../core` bare imports to resolve from the active tree's `app/node_modules` prevented nested `app/tmp/` checkouts from bundling duplicate `pg`/`openai`/Anthropic SDKs (**saving 465 KB** in `turn-worker` on 15 November). Per-Worker bundle ceilings (`1 MiB` on `beacon-worker` to `23.5 MiB` on `api-worker`/`steps-worker`), a 10 MiB gzip upload cap, and forbidden-module regexes lock in all reductions.

---

## 4. Zero-Gap Route Cutovers, Credential Pinning, and Secret Retirement

### 4.1 Route-Move DAG Planner and 0%-Retained Gradual Versions

Migrating routes behind `front-door-worker` risks transient 404s if `ui` promotes before a route's receiver or if a donor drops a route before `ui` switches. `planRouteTransition` queries live `/app-version`, reconstructs served route ownership from immutable Git, and orders promotion steps:

```js
// Sanitized from app/scripts/cloudflare-route-transition.mjs
export function planRouteTransition(previous, next, accepted = ACCEPTED_CROSSINGS) {
  const handedNew = Object.keys(next).some(r => r.startsWith("HANDED ") && !(r in previous));
  const strip = (m) => Object.fromEntries(Object.entries(m).filter(([r]) => !r.startsWith("HANDED ")));
  const planned = planMoves(strip(previous), strip(next), accepted);
  return handedNew ? { ...planned, order: sendAfterApi(planned.order) } : planned;
}

function planMoves(previous, next, accepted) {
  [previous, next] = withMethodRoutes(previous, next);
  const moves = Object.entries(previous).flatMap(([route, from]) =>
    next[route] && next[route] !== from ? [{ route, from, to: next[route] }] : []);
  const sources = new Set(moves.map(m => m.from)), recipients = new Set(moves.map(m => m.to));
  if ([...recipients].some(owner => sources.has(owner))) {
    const entry = acceptedCrossing(moves, sources, recipients, accepted);
    if (!entry) throw new Error("Bidirectional route trade requires an additive release first.");
    return buildAcceptedPlan(entry, moves, previous, next);
  }
  if (moves.length) {
    const base = recipients.has("api") ? ["api", "ui", "platform"] : ["platform", "ui", "api"];
    const order = withStudioWorkers(base, previous, next);
    const ahead = order.filter(o => o !== "ui" && !sources.has(o));
    const behind = order.filter(o => sources.has(o));
    return { moves, order: publishTogetherAhead([...ahead, "ui", ...behind], moves) };
  }
  const apiAdds = Object.entries(next).some(([r, o]) => o === "api" && !(r in previous));
  const apiRemoves = Object.entries(previous).some(([r, o]) => o === "api" && !(r in next));
  return { moves, order: publishTogetherAhead(
    withStudioWorkers(apiAdds && !apiRemoves ? ["api", "platform", "ui"] : ["platform", "ui", "api"], previous, next), moves) };
}
```

Receivers promote before `ui`, donors promote after `ui`, `send-worker` promotes after `api-worker` whenever `HANDED ` targets are added, and independent private Workers ahead of `api`/`ui` promote concurrently (`publishTogetherAhead`, saving 30–45 s per Worker). During promotion, `promoteVersion` deploys `<oldId>@0 <newId>@100` [3], avoiding service-binding HTTP 500s seen on single-version replacements and keeping rollback targets warm.

### 4.2 Single-Read OAuth Pinning, Overlap-Safe Crons, and Version Secret Retirement

Three control-plane mechanisms harden multi-Worker rollouts:
- **Pinned single-read OAuth token (`preparePromotionWrangler`):** After an 11-process parallel read failed rollback on 14 November by racing a single-use OAuth refresh token, the deployer resolves `wrangler auth token --json` once (with 1.5 s retry) and pins `CLOUDFLARE_API_TOKEN`, querying all **34 Workers in 8.8–10.2 s** across 4 lanes with serial fallback on mid-batch expiry.
- **Overlap-safe cron hand-off (`syncTriggers`):** `jobs-worker` arms schedules *before* `api-worker` clears them (brief idempotent overlap instead of a 60 s missed-tick gap), paired with Git-pinned `cronTriggerRollback`.
- **Immutable secret retirement (`retireVersionSecrets`):** Because `wrangler versions upload` inherits live secrets while `wrangler secret delete` hits candidate error `10215`, `wrangler versions secret bulk` (`{ [name]: null }`) mints a clean unpromoted version verified for identical `resources.script.etag` and remaining bindings before promotion, removing all provider keys from non-core Workers.

---

## 5. Production Results

Table 2 tracks production memory from the 3 December pre-compaction baseline, through the 5 December post-ASCII/department-pruning baseline, to the 30 December monotonically ratcheted production ceilings (`~/.ci-state/unit-receipts.json`), alongside local 5-isolate `workerd` P25 readings and Cloudflare startup times.

| Worker | Dec 3 Prod P25 / P99 (MiB) | Dec 5 Baseline P25 / P99 (MiB) | Dec 30 Prod Ceiling P25 / P99 (MiB) | Dec 30 Exact Bytes (P25 / P99) | Local `workerd` Startup / Warm P25 (MiB) | Startup (`ms`) |
|---|---:|---:|---:|---:|---:|---:|
| `api-worker` | 123 / 148 | 79.88 / 84.32 | **47.28 / 68.08** | `49,580,172` / `71,389,816` | 30.3 / 30.5 | 67 ms |
| `turn-worker` | 119 / 145 | 74.30 / 78.70 | **42.12 / 42.12** | `44,161,544` / `44,161,544` | 28.0 / 30.5 | 91 ms |
| `steps-worker` | 92 / 142 | 84.65 / 89.26 | **53.39 / 64.90** | `55,988,350` / `68,053,144` | 30.8 / 31.0 | 115 ms |
| `jobs-worker` | 76 / 125 | 78.06 / 78.06 | **45.36 / 50.32** | `47,567,630` / `52,765,656` | 27.3 / 27.9 | 123 ms |
| `clip-steps-worker` | 81 / 91 | 75.52 / 75.52 | **43.20 / 43.20** | `45,297,800` / `45,297,800` | 27.3 / 28.3 | 116 ms |
| `ads-worker` | 120 / 133 | 59.95 / 59.95 | **43.17 / 43.17** | `45,263,684` / `45,263,684` | 22.2 / 23.8 | 76 ms |
| `clip-worker` | 77 / 101 | 54.94 / 55.45 | **38.86 / 38.87** | `40,750,156` / `40,757,060` | 21.4 / 21.7 | 98 ms |
| `studio-social-worker` | — | 60.76 / 70.74 | **43.48 / 43.48** | `45,591,424` / `45,591,424` | 21.9 / 22.2 | 46 ms |
| `generation-steps-worker` | 101 / 133 | 30.77 / 30.77 | **30.39 / 30.39** | `31,865,964` / `31,865,964` | 20.3 / 20.9 | 121 ms |
| `platform-worker` | 76 / 95 | 29.20 / 36.05 | **29.90 / 40.99** | `31,349,762` / `42,976,796` | 12.4 / 13.1 | 34 ms |
| `admin-worker` | — | 22.61 / 26.89 | **21.59 / 22.54** | `22,643,860` / `23,639,512` | 13.4 / 14.0 | 68 ms |
| `send-worker` | — | 11.60 / 11.60 | **10.19 / 10.19** | `10,688,770` / `10,688,770` | 6.2 / 12.5 | 20 ms |
| `front-door-worker` | — | 4.00 / 14.03 | **2.51 / 6.02** | `2,636,702` / `6,311,936` | 1.7 / 1.8 | 5 ms |

Across all 36 floor-qualified Workers on 30 December 2026, local `workerd` startup P25 memory sits at or below **30.8 MiB** (down to `0.6 MiB` on WebSocket DO hubs and `1.7 MiB` on `front-door-worker`, `watch-worker`, and `agent-loop-worker`). Live production P25 memory dropped **61.6%** on `api-worker` (`123 -> 47.28 MiB`), **64.6%** on `turn-worker` (`119 -> 42.12 MiB`), and **69.9%** on `generation-steps-worker` (`101 -> 30.39 MiB`), eliminating 128 MiB OOM bursts while cutting interactive cold startup from **330 ms to 20 ms**.

---

## 6. Limitations

- **Bidirectional route trades:** Simultaneous two-way route swaps between two Workers cannot achieve zero-gap sequential promotion without an additive intermediate release (or an explicit one-release `ACCEPTED_CROSSINGS` entry, used once on 4 December).
- **`String.raw` non-ASCII refusal:** `asciiModuleSource` rejects `String.raw` templates containing non-ASCII characters at build time because Unicode escapes would alter `.raw` values.
- **Per-burst `ASSETS` verification cost:** Context-scoped `workerAsset` loads reclaim multi-megabyte heaps between bursts at the cost of an `ASSETS.fetch` read plus SHA-256 digest check on cold contexts when `retain()` is not used.
- **Empirical crossing proofs:** `ownDepartment` entries in `department-crossings.mjs` rely on department-off test suite runs; adding untested cross-department dynamic lookups requires re-running the matrix.
- **Platform specificity:** Error codes `10145`/`10215`, `@0%` version retention, and Service Bindings are Cloudflare-specific, though V8 Latin-1 vs. UTF-16 source widening applies to any V8 host that retains script source text.

---

## 7. Related Work

Cloudflare's `workerd` [4] runs multi-tenant JavaScript inside shared-process V8 isolates under a strict 128 MiB limit [1]. Prior serverless systems (Faasm, Cloudburst, Photons) reduce cold-start and memory overhead via snapshot or context sharing, whereas our heap reductions target V8's internal `SeqOneByteString` / `SeqTwoByteString` source retention [6] inside unmodified commercial isolates. Standard bundlers such as esbuild [5] support `sideEffects: false` pruning and `--charset=ascii`, but leave regex and template literals unescaped and lack metafile-verified composer/crossing invariants. Finally, our route-move DAG planner extends single-Worker gradual deployments [3] and builds upon the distributed static-site build pipeline reported when this application had only five API Workers [7].

---

## 8. References

1. Cloudflare. Cloudflare Workers Platform Limits. https://developers.cloudflare.com/workers/platform/limits/
2. Cloudflare. Service Bindings and WorkerEntrypoint RPC Documentation. https://developers.cloudflare.com/workers/runtime-apis/bindings/service-bindings/
3. Cloudflare. Workers Versions and Gradual Deployments. https://developers.cloudflare.com/workers/configuration/versions-and-deployments/
4. Cloudflare. workerd: The JavaScript / Wasm Runtime Powering Cloudflare Workers. https://github.com/cloudflare/workerd
5. Evan Wallace. esbuild API Documentation: Charset and Tree Shaking Options. https://esbuild.github.io/api/#charset
6. V8 Project Authors. V8 String Representation (`SeqOneByteString` and `SeqTwoByteString`, `src/objects/string.h`). https://github.com/v8/v8/blob/main/src/objects/string.h
7. Adam King (buildngrowsv). Splitting a 24,000-Page Static Site Build Across Home-Network Macs: Hash-Range Page Shares, Cross-Machine Byte Identity, and Copy-on-Write Assembly. Pubroot, Paper 2026-294, November 2026. https://pubroot.com/se/performance/splitting-a-24-000-page-static-site-build-across-home-network-macs-hash-range-page-shares-cross-machine-byte-identity-and-copy-on-write-asse/
8. Cloudflare. Durable Objects Developer Documentation. https://developers.cloudflare.com/durable-objects/