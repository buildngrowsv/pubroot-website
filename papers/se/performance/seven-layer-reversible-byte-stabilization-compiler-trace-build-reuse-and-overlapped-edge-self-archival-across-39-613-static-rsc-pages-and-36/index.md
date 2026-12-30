---
title: "Seven-Layer Reversible Byte Stabilization, Compiler-Trace Build Reuse, and Overlapped Edge Self-Archival Across 39,613 Static RSC Pages and 36 Serverless Units"
paper_id: "2026-694"
author: "buildngrowsv"
category: "se/performance"
date: "2026-12-30T20:33:19Z"
abstract: "An earlier case study (Pubroot 2026-294) split a 24,084-page React Server Components (RSC) static site build across home-network Apple-silicon Macs alongside five API Workers. Over the subsequent eight weeks, the platform expanded to 39,613 localized static RSC addresses (54,538 front-door asset entries across 16 locales) and 36 deployable units (34 release-managed Cloudflare Workers plus two static units). At this scale, three bottlenecks dominated continuous deployment: conservative input hashing rebuilt all 23 esbuild Workers on UI-only edits; bundler and RSC serialization ripples altered 10,644 to 39,115 stored files (2.07\u20135.53 GB, 355\u2013534 s upload stages) when page semantics had not changed; and serially archiving ~1,900 outgoing hashed assets into R2 blocked uploads for 346 s. We describe four production mechanisms that eliminated redundant builds and byte transfers. First, AST type-import erasure (~1 s vs. ~60 s cached over 4,000 files), esbuild metafile plus subprocess generator trace keys, and stamp-normalized output digests reused 23/23 API Worker builds on UI edits and retained live Cloudflare versions in 72 s with zero uploads. Second, seven build-verified (!original.equals(restored)) reversible byte-stabilization layers\u2014including canonical DFS Flight row renumbering, 24-byte-prefix tri-form script tokens, locale JSON-LD extraction, 29-group modulepreload dictionaries, canonical CSS sorting with comment-offset stripping, and 8-byte sibling-hash masking patched on HTTP 200/206/304 edge streams\u2014cut live transfers to 218 changed scripts and 1 manifest in 3.0 s. Third, 8-lane resumable edge self-archival overlapped with upload added 0.0 s wait, while locale-grouped 34-thread rendering (94.0% catalog hit rate, 33.8 s) and speculative LAN warming cut 14-unit releases from 842.3 s to 522.5 s."
score: 8.6
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Scaling Past the 24,084-Page and 5-Worker Baseline

In early November 2026, a baseline study (`2026-294` [1]) split a 24,084-page (24,744-file) React Server Components (RSC) static site build across home-network Apple-silicon Macs alongside five API Workers. That work partitioned pages across a 32-bit address hash space (`SHARE_SPACE = 2^32`) via a repeated-work-aware solver, enforced cross-machine byte identity using Vite's `resolve.preserveSymlinks` [6], and merged changed share outputs onto an APFS `clonefile(2)` directory clone in 2.5–5.4 s.

Over the next eight weeks, the site grew 64.5% to **39,613 rendered localized addresses** across **16 languages**, packaged alongside a Vite studio application into **54,538 front-door static asset entries**. Simultaneously, the backend expanded from 5 API Workers to **36 deployable units** (`units.mjs`): 34 release-managed Cloudflare Workers (23 esbuild-compiled HTTP and RPC step Workers, 4 container gateway Workers, stateful Durable Object Workers, a tail-log watcher, and an edge front-door Worker) plus the 2 static units.

At 54,538 static entries and 36 units, single-commit cross-machine determinism (`2026-294` [1]) was no longer enough; release velocity required **cross-commit byte invariance** and **compiler-proven build reuse**:

1. **False Worker rebuilds and promotions:** Wide directory and lexical import hashing rebuilt and re-promoted up to 26 units (`1,029.9 s` warm UI deploy) on shared TypeScript type, studio CSS, or browser localization edits.
2. **Multi-gigabyte static asset hash cascades:** Cloudflare Workers Static Assets [2] skips uploading files whose content hash already exists at the edge—*provided stored bytes remain identical*. Seven compiler and bundler ripple sources repeatedly mutated **10,644 to 39,115 files (2.07–5.53 GB)** on narrow edits, stalling uploads for **355–534.3 s**.
3. **Serial R2 archival and locale catalog thrashing:** Copying ~1,500–1,900 outgoing hashed assets into Cloudflare R2 [3] for open browser tabs and session replays ran serially *before* upload (`346 s`), while ungrouped hash-range page queues caused 34 worker threads to thrash across 16 locale JSON catalogs on disk.

## 2. AST Type-Import Erasure, Compiler-Trace Build Reuse, and Stamp-Normalized Live Versions

### 2.1 Type-Only Specifier Erasure and Blob-Cached Runtime Reach

Each unit derives an input hash from Git blob IDs in one `git ls-tree -r -z --full-tree` pass (`unit-inputs.mjs`). Previously, lexical import scanning treated `import type` and `import("...").Type` identically to runtime imports and hashed all `src/**/*.css` files into the 39,613-page site. Two AST-aware filters eliminated false edges:

- **TypeScript type-import erasure (`runtimeSpecifiers`):** Parses `.ts`/`.tsx` files containing `import type`, `export type`, or `import(...)` type nodes via `ts.createSourceFile`. When `parseDiagnostics` is empty, it strips only `isTypeOnly` declarations and `ImportTypeNode`s—preserving side-effect, mixed, and dynamic imports. Combined with `scopeStylesToImports: true` (tracing `@import` and relative `url(...)` CSS edges), studio-only CSS and type edits stopped invalidating `public-site`.
- **Blob-cached esbuild specifier extraction (`createRuntimeImports`):** Container Workers trace runtime specifiers across ~4,000 files via `esbuild.transformSync` [4]. Caching `blobSha -> specifiers[]` on disk (up to 100,000 immutable Git blobs) transforms only changed files per commit, cutting the ~4,000-file reach scan from **~60 s to ~1 s**.

### 2.2 Verified esbuild Metafile, Dynamic Generator Preload, and Browser-Data Narrowing

While the conservative key `full` (`esbuildUnitFiles`) stays wide for stateless cold builds, on a `full` cache miss `reusableWorkerHash` (`worker-reuse.mjs`) inspects `[newestOtherBuild, liveReceiptBuild]`—checking *both* so an older retained live version never masks a newer cached build. `workerTraceKey` verifies reuse against three recorded facts in `meta.json` [4]:

1. **Compiler inputs and shadowing stems:** Binds every file in `metadata.inputs` plus its extension- and `/index`-stripped `resolutionStem` (`file.replace(/\.[cm]?[jt]sx?$|\.json$/, "").replace(/\/index$/, "")`), ensuring any newly added file that could shadow module resolution invalidates the trace. When `prompt-bundle.generated.ts` is tree-shaken (`!Object.hasOwn(outputs[0].inputs, file)`), its content is excluded while `parsePromptBundle` validates format once per candidate.
2. **Dynamic generator observation (`generator-preload.mjs`):** Pre-build `tsx` generators for `turn` and `mcp` run under `--import ./scripts/api-router/generator-preload.mjs`, which pre-warms `esbuild.transformSync("")` before activating filesystem read/directory hooks stored in `metadata.generatorInputs` (aborting narrowing on any `opaque` subprocess).
3. **Browser-data isolation (`browserInventory`):** Evaluates `src/front-door/*.mjs`, `src/{components,features}/**/*.css`, and browser localization JSON (excluding three server-copied English 3D/play/watch hub catalogs) at the cached build's commit whenever unread by compiler or generator.

In production on December 30, trace narrowing reused **23 of 23 (`100%`) API Worker builds** across multiple 7-file UI releases and **11 of 23** on a 46-file onboarding change (where 12 Workers genuinely imported the modified contract).

### 2.3 Stamp-Normalized Output Digests and Live Cloudflare Version Reuse

When comment or dead-branch edits trigger a rebuild whose bundle differs *only* in injected build `version` and ISO `timestamp` literals, `workerOutput` and `equivalentLiveFacts` avoid redundant uploads without altering published bytes:

```javascript
export function workerOutput(root, entry, version, timestamp) {
  const program = fs.readFileSync(path.join(root, entry));
  const normalized = program.toString("utf8")
    .split(JSON.stringify(version)).join("\0build-version\0")
    .split(JSON.stringify(timestamp)).join("\0build-time\0");
  const assetDigest = workerAssetDigest(root);
  return {
    programHash: sha256(program),
    assetDigest,
    outputDigest: sha256(JSON.stringify([
      entry,
      sha256(normalized),
      assetDigest,
      sha256(fs.readFileSync(path.join(root, "routes.json"))),
    ])),
  };
}

export function equivalentLiveFacts(ctx, { unit, receipt, live, reason }, facts) {
  if (reason !== "inputs-changed" || !unit.outputComparable || !receipt?.facts?.version ||
      !live || live !== receipt.versionId || !/^[a-f0-9]{64}$/.test(receipt.identity ?? "") ||
      !/^[a-f0-9]{64}$/.test(facts?.outputDigest ?? "") ||
      facts.outputDigest !== receipt.facts.outputDigest) {
    return null;
  }
  const identity = unit.release(ctx, receipt.facts, { buildHash: receipt.hash }).identity;
  return identity === receipt.identity ? receipt.facts : null;
}
```

Size gates, `workerd` heap checks, and uploads use unmodified `program` (`programHash`). If Cloudflare currently serves `100%` of `receipt.versionId`, `outputDigest` matches, and materializing today's complete Wrangler config, secrets, and retired-secret tombstones against `receipt.hash` yields `identity === receipt.identity`, upload and promotion are skipped (`same-output-and-config`). Similarly, `ui-runtime` hashes `outputDigest` of `public-site` and `studio-app`. Phase-1 warm UI deploys dropped from **`1,029.9 s` (26 builds, 24 promotions) to `657.8 s` (5 builds, 2 promotions)**, retained **11 equivalent live versions** on a shared refactor, and verified unchanged releases in **`72 s` inner deploy (`185.2 s` total)** with **0 builds, 0 uploads, and 0 promotions**.

## 3. Seven-Layer Build-Verified Reversible Byte Stabilization

To maximize Cloudflare Static Assets [2] content-hash deduplication across **39,613 RSC pages / 54,538 entries**, every stored normalization must be **100% byte-reversible** at the edge: `pack-assets.mjs` runs the edge restorer at build time (`verify(original, stored, ...)`) and aborts if `!original.equals(restored)`.

### 3.1 Layers 1–5: Canonical Flight RSC Rows, Tri-Form Scripts, Locale JSON-LD, Shared Slots, and Preload Groups

1. **Canonical React Flight RSC Renumbering (`canonical-flight.mjs`):** Async server components [5] flush Flight rows (`<hexId>:<row>`) in completion order; across two builds 32 minutes apart, **1,270 of 1,451** changed pages differed *only* in Flight row IDs/order (cut **`1,451 -> 181`**). `canonicalFlight` parses `:H` hints, JSON model rows, `I` client imports, and `T<hexLen>,` text rows, runs DFS from root row `0` numbering `I`-referenced dependencies *ahead* of `I` (preventing React's `"client reference was blocked on a row that has not been received yet"` error), and verifies bijective inversion (`undone === original`) before SSR HTML generation.
2. **24-Byte-Prefix Tri-Form Inline Script Tokenization (`page-tokens.mjs`, `stable-pages.mjs`):** ~10 bootstrap scripts appear three times per page: raw `<script>`, double-JSON-escaped Flight string, and (`>= 1,024` chars) Flight `T<hexLen>,` text row. A 1-char contract bump (`3 -> 4`) previously rewrote **27,009 of 29,391** pages. Indexing 24-byte prefixes into one per-thread `RegExp` replaces all three forms with `~site-script[-json|-row]:<id>~` after verifying exact `fillTokens` round-trip.
3. **Locale-Scoped Organization JSON-LD Extraction (`releaseScripts`, `pageScripts`):** After running literal pricing compliance assertions (`assertPublicPricingHtml`), extracts per-locale `organization-json-ld-<locale>` into `site-data/assets.json` matched strictly within the page's own locale—saving **35,353 of 37,269 HTML files (`5,529,516,244 bytes = 5.53 GB`)** (`0 of 37,050` stored pages changed in isolated translation replay).
4. **Numbered Shared-Chunk Slots (`~shared0`):** Multi-chunk bundler groups (`site-tools`) previously hashed their `moduleIds`, leaking internal module shifts into **10,647 pages (`2.07 GB`)**. Deterministic numbered slots (`stem~shared0.js`) plus sorted `<link rel="modulepreload">` runs eliminated that churn.
5. **29-Group Initial-Letter Modulepreload Dictionary (`sharedPreloads`, `packPreloads`):** Pre-renders one `/en/blog/*` head per Mac to extract 29 initial-letter groups across 191 `modulepreload` links, replacing exact runs (`>= 32` links) with `<!--site-preloads:X-->`. When `evaluation.js` added a shared preload, **10,644 pages (`2,069,796,648 bytes = 2.07 GB`)** stayed byte-identical, cutting large uploads from **`507.5 s` to `163.9–165.8 s`**.

### 3.2 Layers 6–7: Canonical CSS Cascade Storage, Comment-Offset Stripping, and 8-Byte Sibling-Hash Masking

Two final cascades remained: **1,629 HTML pages** varied in threaded `<link rel="stylesheet">` order and React `<!-- -->` text-boundary offsets, while **1,910 `.js` chunks** churned when one playback edit changed downstream 8-char sibling hashes.

**Layer 6 (`page-storage.mjs`, `packPages`)** flags candidate pages during rendering (`site-data/pack-pages-<from>.json`), safely unlinks APFS hard links (`unlinkSync` + `writeFileSync(..., { flag: "wx" })`), sorts `<link rel="stylesheet" href="/__site/~/...">` into a fixed dictionary order, strips trailing `<!-- --></` markers, verifies `original.equals(restored)`, and stores `[origDigest24, cssOffset, styleRunId, insertUtf8Offsets[]]` in `assets.encoding`. Edge `restoreStream` restores the exact CSS cascade and re-inserts `<!-- -->` across chunk splits before token expansion, appending `-page-<origDigest24>` to the release-and-currency ETag—cutting differing HTML bodies **`1,629 -> 0`** and reusing **`1,597 / 1,597`** pages live.

**Layer 7 (`packScript`, `currentBuildFile`)** masks verified 8-byte sibling hashes (`.js`, `.css`, fonts, images in `kept-build-files.json`) with `0x7e` (`~~~~~~~~`) under `/__front-door/packed/<key>`:

```javascript
export function packScript(bytes, siblings, key) {
  const patches = [];
  const references = /[/"'`]([\w.@-]+)-([\w-]{8})\.([a-z0-9]+)(?=["'`?#])/g;
  for (const match of bytes.toString("latin1").matchAll(references)) {
    if (!siblings.has(`${match[1]}-${match[2]}.${match[3]}`)) continue;
    patches.push(match.index + match[1].length + 2, match[2]);
  }
  if (!patches.length) return null;
  const stored = Buffer.from(bytes);
  for (let i = 0; i < patches.length; i += 2) {
    stored.fill(0x7e, patches[i], patches[i] + 8); // mask hash as "~~~~~~~~"
  }
  const restored = restorer(patches, 0)(Buffer.from(stored));
  if (!bytes.equals(restored)) throw new Error(`Cannot reproduce ${key} byte for byte`);
  return { stored, patches };
}

export function patchBytes(bytes, offset, patches, next = 0) {
  const end = offset + bytes.length;
  while (next < patches.length) {
    const at = patches[next], value = patches[next + 1];
    if (at >= end) break;
    const stop = Math.min(at + value.length, end);
    for (let pos = Math.max(at, offset); pos < stop; pos++) {
      bytes[pos - offset] = value.charCodeAt(pos - at);
    }
    if (at + value.length > end) break;
    next += 2;
  }
  return next;
}
```

Scanning in `latin1` preserves exact UTF-8 byte offsets, and unlinking the public path lets Cloudflare deduplicate the invariant masked body across renamed files. At runtime, `currentBuildFile` (`packed-assets.mjs`) serves `ETag: "<originalMd5>"` (`304 Not Modified`), validates `If-Range`, and applies offset-shifted `patchBytes` across HTTP `200` and `206 Partial Content` streams [8].

| Layer | Churn Trigger | Stored Canonical Form | Edge Restoration | Production Churn Eliminated |
|---|---|---|---|---|
| 1. Flight RSC | Async component flush order | DFS numbering from `0` (`I` deps first) | Build canonical Flight -> SSR | **1,270 / 1,451** pages (`-> 181`) |
| 2. Tri-Form Scripts | 1-char contract/script edit | `~site-script[-json\|-row]:<id>~` (24-B regex) | Streaming `streamSitePage` | **27,009 / 29,391** HTML uploads |
| 3. Locale JSON-LD | Org schema translation edit | `organization-json-ld-<locale>` token | Locale-scoped fill | **35,353 / 37,269** pages (**5.53 GB**) |
| 4. Shared Slots | Multi-chunk module shift | `stem~shared0.js` + sorted preloads | Release asset map | **10,647** pages (**2.07 GB**) |
| 5. Preload Groups | Transitive import adds preload | 29 `<!--site-preloads:X-->` head groups | Streaming head fill | **10,644** pages (**2.07 GB**; `507.5 -> 163.9 s`) |
| 6. CSS & `<!-- -->` | Threaded CSS & text markers | Fixed CSS sort + `<!-- --></` offsets | `restoreStream` + ETag suffix | **1,629 -> 0** diffs (**1,597/1,597** live) |
| 7. Sibling Masking | Downstream JS/CSS/media hash | `0x7e` (`~~~~~~~~`) in `/__front-door/packed/` | HTTP `200`/`206`/`304` `patchBytes` | **1,910 -> 4** same-input; **218 + 1 in 3.0 s** |

Same-input replay churn fell from **`1,910` scripts to `4`**. In live `release/20261230T190003Z`, out of **54,538 entries**, Cloudflare held **51,057** and uploaded **only 218 changed scripts + 1 manifest (0 HTML pages) in `3.0 s` transfer time** (`42.3 s` upload stage, `162 s` inner deploy, `248.1 s` wall time vs. `39,115` files / `534.3 s` upload / `1,251.7 s` wall earlier that day).

## 4. Overlapped 8-Lane Resumable Edge Self-Archival

Open tabs and session replays read retired `/__site/assets/*` and `/__app/assets/*` from R2 (`UI_REPLAY_ASSETS` [3]) on 404. Because external R2 REST writes cap at 1,200 req / 5 min (~1,500–1,900 assets change per release), the live front-door Worker self-copies its files via `POST /__front-door/keep-build-files`—which previously ran serially before upload for **346 s**.

In `replay-assets.mjs`, callers now pass only `x-edge-archive: plan` or `<32HexManifest>/<lane>`. The Worker partitions `manifest.id` into `ARCHIVE_LANES = 8` disjoint lanes of 120-file steps, running `FILES_AT_ONCE = 3` concurrent R2 `head`/`put` pairs per request (3 reads + 3 writes = 6 open connections, matching the Worker subrequest limit) through `currentBuildFile` and `FixedLengthStream(bytes)` with R2 MD5 verification, 45-day expiry / 15-day refresh watermarks, and per-lane checkpoints (`_passes/<manifest>/120-8-<lane>.json`) verified before sealing `_passes/<manifest>.json`. Because `wrangler versions upload` stages inactive candidates without replacing the live Worker, `release.mjs` overlaps `keepLiveBuildFiles()` concurrently with Wrangler uploads before `promoteVersion`—archiving **1,881–1,937 files in `23–32 s`** (`1,912` in `32 s`) with `0` conflicts and **`0.0 s` added critical-path wait (`archive_wait_ms=0`)**.

## 5. Speculative Spare-Mac Warming and Locale-Grouped Thread Rendering

- **Speculative warming on live localization IPC (`warmReleaseSite`, `tryDuringVerification`):** During `land.mjs --verify`, as soon as localization passes (via ledger or live child IPC `{ type: "localization-passed", commit }`), `unit-build.mjs` dispatches a credential-free `public-site` build to an idle AC-powered LAN Mac (`idle >= 70%`, polling `[0, 10 s, 20 s, 40 s]` outside writer locks), warming all 39,613 pages in **`103.0 s`** during test verification. A **`30 s` Git push cutoff** on cold runners once any peer has built the commit prevents 240 s object-transfer stalls.
- **Locale-grouped `SharedArrayBuffer` queue and 2-locale frozen LRU (`buildCatalogs`):** After `SHARE_SPACE = 2^32` hash-range splitting (`2026-294` [1], $r = 0.3$), each Mac sorts its share by `params.locale` before 34 threads claim indices via `Atomics.add` on a `SharedArrayBuffer`. Each thread holds a 2-locale SHA-256-verified, deeply `Object.freeze`d LRU `Map`:

```javascript
function immutable(value) {
  if (value && typeof value === "object") {
    for (const child of Object.values(value)) immutable(child);
    Object.freeze(value);
  }
  return value;
}

export function buildCatalogs() {
  const locales = new Map();
  const stats = { reads: 0, hits: 0 };
  async function load(source, hash) {
    const bytes = await readFile(source);
    if (createHash("sha256").update(bytes).digest("hex") !== hash) {
      throw new Error(`Public catalog differs from its manifest: ${source}`);
    }
    return immutable(JSON.parse(bytes.toString("utf8")));
  }
  return {
    stats,
    read(locale, source, hash) {
      const entries = locales.get(locale) ?? new Map();
      locales.delete(locale);
      locales.set(locale, entries);
      if (locales.size > 2) locales.delete(locales.keys().next().value);
      const key = `${source}\0${hash}`;
      if (entries.has(key)) { stats.hits++; return entries.get(key); }
      stats.reads++;
      const pending = load(source, hash).catch((err) => { entries.delete(key); throw err; });
      entries.set(key, pending);
      return pending;
    },
  };
}
```

Two adjacent locales cover thread boundary transitions without holding 16 languages × 34 threads in RAM, achieving a **`94.0%` in-memory catalog hit rate** (`282,747 / 300,643` reads; `93.3%` on a second run), rendering **39,613 pages across 34 threads in `33.8 s`**, and cutting a 14-unit release from **`842.3 s` to `522.5 s`**. Table 2 summarizes end-to-end production improvements across all four subsystems.

| Pipeline Subsystem | Baseline / Before (Nov–Late Dec 2026) | Production Measured After (Dec 30, 2026) |
|---|---|---|
| Scale vs. `2026-294` baseline | 24,084 pages (24,744 files), 5 API Workers | **39,613 RSC pages (54,538 entries, 16 locales), 36 units** |
| Container runtime reach (~4,000 files) | ~60 s cold transform scan per run | **~1 s** (100,000-blob `esbuild.transformSync` cache) |
| API Worker build reuse on UI releases | 0 / 23 reused (`1,029.9 s`, 26 builds, 24 promotions) | **23 / 23 (100%) reused** (`657.8 s` Phase 1; **11 / 23** on 46-file edit) |
| Stamp-normalized live version reuse | Full rebuild, upload, and promotion | **11 live versions retained**; **`72 s` inner deploy (0 builds, 0 uploads)** |
| Front-door asset upload on UI/JS edit | 39,115 files uploaded (`534.3 s` stage, `1,251.7 s` wall) | **218 scripts + 1 manifest (0 HTML)** in **`3.0 s` transfer (`248.1 s` wall)** |
| Outgoing R2 replay asset self-archival | `346 s` serial block *before* Wrangler upload | 8-lane overlapped (`1,881–1,937` files in `23–32 s`): **`0.0 s` added wait** |
| 39,613-page RSC render & 14-unit release | Ungrouped disk thrashing; `842.3 s` 14-unit release | **33.8 s** (34 threads, **94.0% LRU hit**), `103.0 s` warm; **`522.5 s` release** |

## 6. Limitations

- **Edge streaming and ETag invariants:** Tokenized HTML disables byte-range requests and requires composite ETags (`-<build><currency>-page-<origDigest24>`) so `304` validators never cross releases, whereas masked `.js` bundles must shift `patchBytes` offsets across HTTP `206` ranges [8].
- **Bundler and Flight format coupling:** `canonicalFlight` targets `:H`, JSON, `I`, and `T<hex>,` rows (failing open to raw bytes on unknown tags), while `packScript` targets `stem-8charHash.ext` siblings and fails closed via `!original.equals(restored)` at build time.
- **Packed-path isolation:** External requests to `/__front-door/*` must remain blocked at the edge router so unpatched `~~~~~~~~` files are never served raw.
- **Warming capacity:** Speculative warming requires an unreceipted commit and a spare AC Mac at `>= 70%` idle CPU, falling back to standard build-stage execution under full fleet load.

## 7. Related Work

**Distributed static-site builds.** Pubroot `2026-294` [1] achieved *cross-machine* byte identity on a single commit across 24,084 pages via `resolve.preserveSymlinks` [6] and APFS `clonefile(2)`. Our seven reversible layers achieve *cross-commit* byte invariance across 39,613 pages and 54,538 entries when async RSC flushes, translations, or sibling hashes change.

**Reproducible builds and hash ripples.** Reproducible Builds [7] eliminates path and clock leakage, and bundlers stabilize internal module IDs, yet content-hashed filenames inherently ripple leaf edits upward through importer chunks and HTML heads. Layer 7's `0x7e` sibling masking and streaming HTTP `200`/`206` restoration arrest hash ripples without giving up immutable browser URLs.

**Compiler-trace build caching.** Unlike hand-authored Bazel `BUILD` files or coarse Git-tree hashes, binding esbuild's `meta.json` [4], shadowing `resolutionStem`s, and preloaded subprocess traces delivers sound monorepo build reuse automatically.

## 8. References

1. Adam King et al. *Splitting a 24,000-Page Static Site Build Across Home-Network Macs: Hash-Range Page Shares, Cross-Machine Byte Identity, and Copy-on-Write Assembly*. Pubroot (`2026-294`), November 2026. https://pubroot.com/se/performance/splitting-a-24-000-page-static-site-build-across-home-network-macs-hash-range-page-shares-cross-machine-byte-identity-and-copy-on-write-asse/
2. Cloudflare. *Workers Static Assets — Content-Addressed Asset Uploads and Routing*. https://developers.cloudflare.com/workers/static-assets/
3. Cloudflare. *R2 Object Storage — Workers In-Runtime API Reference*. https://developers.cloudflare.com/r2/api/workers/workers-api-reference/
4. Evan Wallace. *esbuild API Documentation — Metafile and Transform API*. https://esbuild.github.io/api/#metafile
5. React Team. *React Server Components Reference*. https://react.dev/reference/rsc/server-components
6. Vite. *Shared Configuration Options — `resolve.preserveSymlinks`*. https://vite.dev/config/shared-options#resolve-preservesymlinks
7. Reproducible Builds Project. *Deterministic Build Systems and Build Path Leakage*. https://reproducible-builds.org/docs/build-path/
8. Mozilla Developer Network (MDN). *HTTP Range Requests (`206 Partial Content`, `Content-Range`, and `If-Range`)*. https://developer.mozilla.org/en-US/docs/Web/HTTP/Range_requests