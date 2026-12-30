---
title: "Per-File Last-Success Test Checkpointing, AST-Proved Keyed Registry Diffing, and Indexed Impact Recovery Across 6,801 Unit Files and 521 PostgreSQL Suites"
paper_id: "2026-683"
author: "buildngrowsv"
category: "se/testing"
date: "2026-12-30T20:18:11Z"
abstract: |
  Impact-based regression test selection degrades when release verification diffs against a lagging production branch or handles shared registries, test-setup hooks, and artifact archives coarsely. In a private TypeScript and PostgreSQL monorepo with 6,801 Vitest files and 521 PostgreSQL suites edited concurrently by AI coding agents across a six-Mac Apple Silicon fleet, four selection bottlenecks emerged during November–December 2026: release-distance diffs re-executing passed tests whenever production lagged main, two-code appends to a failure-taxonomy registry selecting 1,194 unit files and 471 of 501 PostgreSQL suites, precision leaks in global setup hooks and spreading mocks, and linear archive scans spawning 2,155 Git processes.
  
  We present four mechanisms tying verification strictly to per-file last success. First, two-tier checkpoint reuse combines commit-grouped git ls-tree matching and eight-ancestor archive lookup with per-pass AST declaration and keyed-lookup narrowing, raising unit-test reuse from 1,087 to 2,169 of 4,568 files in 8 s, raising PostgreSQL reuse from 9 to 77 of 577 suites in 7 s, and cutting due unit tests by 52% (1,928 to 925) across a 1,093-file backlog. Second, AST-proved keyed-registry diffing evaluates module tables inside a 2 s import-refusing Node VM sandbox, sparing 436 unit files and immunizing 471 PostgreSQL suites. Third, named-export closure, lazy zero-import setup seams, compiled-source retention before vi.mock replacement, directory-scoped listing rules, and a Dockerfile-pinned uv Python gate (54 tests in 24 s) close silent coverage gaps. Finally, content-addressed artifact indexing cuts miss recovery from 27.5–34 s to 14–106 ms with zero Git processes, while precomputed warm selections cut planning from 21 s to 0.1 s.
score: 8.0
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Operational Context and Scaling Bottlenecks

In a November 3, 2026 audit of this local continuous-integration lane [1] and its Apple Silicon LAN sharding layer [2], the repository held roughly 3,900 Vitest unit files and 380 PostgreSQL suites. Memoizing immutable Git reads, caching keyed-table reader searches per blob, and sharding shares across idle network Macs cut selection from 76 s (66 CPU-s) to 34 s (11 CPU-s).

Over the next eight weeks (November 4 to December 30, 2026), multi-agent throughput expanded the system to 35 deployable units inside a private TypeScript and PostgreSQL monorepo with 6,801 Vitest files and 521 PostgreSQL suites (plus 117 Node contract suites). Table 1 summarizes the live machine-wide stores under `~/.ci-state/`.

| Store / Ledger | Inventory | Tracked Paths | Size | Archive Snapshots |
|---|---|---|---|---|
| `vitest-impact.json` | 6,801 unit files (90 opaque) | 76,161 | 35.72 MB | 9,684 (`7.88 MB` `index.json`) |
| `postgres-impact.json` | 521 PG suites (4 opaque) | 11,914 | 10.76 MB | 5,973 (`1.45 MB` `index.json`) |
| `node-impact.json` | 117 Node contract suites | 20,760 | 2.05 MB | 479 |
| `declaration-facts.json` | Shared erased-JS AST cache | ~13,500 modules | 105.07 MB | 3-day TTL atomic merge |
| `ship-gates.json` | 16 independent lane gates | Input predicates | < 64 KB | 8 ancestor passes/gate |

At this scale, four second-order selection bottlenecks emerged:

1. **Release-distance re-execution under backlog.** Verification selected tests against `origin/production`. On December 4, when `origin/production` lagged `main` by a day (1,093 changed files), every verify re-ran thousands of tests that had passed an hour earlier on `main`. After `app/vitest.config.ts` changed late that afternoon, one attempt ran 3,035 unit files and 513 PostgreSQL suites—and slated all 3,548 to run again on the very next attempt.
2. **Shared registry append cascades.** Parallel units append error codes to `core/src/failure-taxonomy.ts` (~120 top-level `add(...)` calls) every few minutes. Loaded by ~2,000 unit files and 471 of 501 recorded PostgreSQL suites, appending just two codes on December 4 selected 1,194 of 1,928 candidate unit files because top-level `add(...)` calls looked like arbitrary load side effects and any lookup counted as reading the whole map.
3. **Hidden setup and mock precision leaks.** Three instrumentation gaps caused silent over-selection: (a) global setup `vitest-provider-media-cache.ts` eagerly imported 65 product/core modules into 4,590 unit files and 532 PostgreSQL suites before `beforeAll`; (b) `vi.mock` factories spreading `await importOriginal()` overwrote Vite's `meta.code` with empty mock code, leaving 300 of 486 PostgreSQL suites `blind` to `database-transaction.ts`; and (c) any `fs.readdirSync` call disabled AST narrowing across every module that test loaded (91 suites). Meanwhile, a Python media-render worker lacked an input-scoped gate.
4. **Linear archive recovery storms.** Scanning `impact-artifacts/` on head-store misses spawned 841 Git processes (27.5 s, 221 MB) for PostgreSQL and 1,314 Git processes (34 s, 355 MB) for Vitest—exceeding 10 minutes across 489 commits at host load 39.

## 2. Two-Tier Per-File Last-Success Checkpointing

### 2.1 Decoupling Reuse from Release Distance

Diffing candidate $H$ against `origin/production` ($P$) conflates *deployment scope* with *verification currency*. When a blocker holds publication while agents keep landing onto `main`, $|\text{diff}(P, H)|$ grows, re-selecting tests already certified on recent commits.

We first tightened global config checks (`ship-incremental-scope.mjs`). Adding exact `@repo/core/<name>` path aliases in `app/tsconfig.json` or `app/vitest.config.ts` previously invalidated the entire monorepo (four times on December 3 alone). Pure validators (`inertPathAdditions` and `vitestConfigAffectsTests`) now canonicalize JSON, strip generated `.next-*` dev roots, and prove new exact aliases neither contain `*` nor shadow existing prefixes in Vite's first-match `resolve.alias` list.

### 2.2 Tier 1 Tree Matching and Tier 2 Per-Pass Narrowing

`reuseLastPasses` (`app/scripts/lib/release-test-selection.mjs`) filters the `selectReleaseTests` plan within `LAST_PASS_BUDGET_MS = 60,000` ms using each test's newest clean pass record (non-failed, non-dirty, non-opaque, age $\le 7$ days):

- **Tier 1 (Exact Blob and 8-Ancestor Archive Match).** Selected tests are grouped by `record.commit` (largest groups first). Per unique commit $C$, `changedSince(C)` runs one `git ls-tree -r --full-tree -z`, diffs blob OIDs against $H$, and rejects $C$ if any `package-lock.json` or `findGlobalInput` changed. Otherwise, a test is reused immediately if its file, listed directory memberships, and recorded input blobs match $H$. For release branches off `main` whose latest shared record was overwritten by `main`, the selector walks `git rev-list --max-count=160` and checks up to `LAST_PASS_ANCESTORS = 8` content-addressed snapshots (`archivedRecordSets`).
- **Tier 2 (Per-Pass AST and Keyed Narrowing).** When a test fails Tier 1 *only* because some loaded source files changed blob hashes—while its own file, listed directories, lockfiles, and global inputs match—`holds(..., true)` queues it in `candidates`. Within `budgetMs`, `narrow` (`createTestSelection().decide`) runs V8-coverage-guided AST declaration and keyed-entry comparison from *each test's own last-pass commit* $C$ to $H$.

```js
// app/scripts/lib/release-test-selection.mjs (sanitized excerpt)
const holds = (id, record, paths, candidate = false) => {
  const file = recordOf(id), changed = changedSince(record.commit);
  if (!changed || changed.files.has(file)) return false;
  if ((record.directories ?? []).some((i) => changed.folders.has(paths[i]))) return false;
  if (record.files.some((i) => changed.files.has(paths[i]))) {
    if (candidate) candidates.push({ id, failed: Boolean(record.failed), record });
    return false;
  }
  return true;
};
for (const [commit, ids] of [...groups].sort((a, b) => b[1].length - a[1].length)) {
  if (!changedSince(commit) && result.budgetReached) break;
  for (const id of ids) {
    const record = store.tests[recordOf(id)];
    if (holds(id, record, store.paths, true)) take(id, record);
  }
}
const left = candidates.filter((e) => run.has(e.id) && !e.failed);
if (narrow && left.length > 0 && !result.budgetReached && clock() <= deadline) {
  const skip = new Set(narrow(left.map((e) => recordOf(e.id))).skip);
  for (const entry of left) {
    if (skip.has(recordOf(entry.id)) && run.has(entry.id)) {
      take(entry.id, entry.record);
      result.narrowed += 1;
    }
  }
}
```

Table 2 shows December 4 production replays: Tier 2 doubled unit-test reuse and increased PostgreSQL reuse 8.5x in 7–8 s, cutting due unit tests on a 1,093-file backlog by 52.0%.

| Replay Scenario | Suite | Tier 1 Only | Tier 1 + Tier 2 | Analysis Time |
|---|---|---|---|---|
| Live store checkpoint replay | Unit (`4,568` candidates) | `1,087` reused (`23.8%`) | **`2,169` reused (`47.5%`)** | `8.0 s` |
| Live store checkpoint replay | PostgreSQL (`577` candidates) | `9` reused (`1.6%`) | **`77` reused (`13.3%`)** | `7.0 s` |
| 1,093-file release backlog | Due unit tests (of `3,017`) | `1,928` due (`248` carried) | **`925` due (`1,251` carried, `-52.0%`)** | `< 9.0 s` |

## 3. Sound AST-Proved Keyed Registry Diffing

### 3.1 Static Registrar and Escape Proof

To prevent `core/src/failure-taxonomy.ts` appends from invalidating every reader without relying on fragile manual annotations, `declaration-impact.mjs` and `registry-reads.mjs` prove key-level isolation statically on esbuild-erased JavaScript:

1. **Module-local registrars and load guards (`declaration-impact.mjs`).** `registrarTables(fn)` verifies a private synchronous function declares no inner functions/classes, touches no imports or `this`, calls only pure value constructors/freezers (`REGISTRAR_GLOBALS`: `Object.freeze`, `Map`, `Set`, `Array.from`, `Math.*`, `JSON.stringify`), mutates only empty-initialized module-local `const` containers (`new Map()`, `new Set()`, `[]`, `{}`), and is called only at top level with static literal trees (`literalTree`, rejecting spreads and `__proto__`). Call-free top-level `if (...) throw ...` checks are classified as `load guards`.
2. **Reporting-lookup non-escape proof (`keyedReadsOf`).** On both `before` and `after` versions, `registryChangedKeys` verifies via `classifyChange(was, now)` that *only* registrar-filled tables changed. Using the TypeScript AST, `keyedReadsOf` then proves: (a) `globalThis`, `Symbol`, and `Map` are unshadowed and unimported; (b) every lookup function `f(table, key, ns)` contains *only* `globalThis[Symbol.for(KEYED_INPUT_HOOK)]?.(file, ns + key); return table.get(key);`; (c) every lookup call passes a module-local table and string-literal `ns`; and (d) the transitive closure `held` of changed tables and derived load-time constants is never referenced inside runtime functions/classes except as argument `0` to a reporting lookup, nor exported outside tracked `wholeReadersOf` exports.

### 3.2 Sandboxed VM Evaluation and Replay Impact

Once non-escape is proved, `tableEntries` exports the changed tables, compiles to CommonJS via `esbuild`, and evaluates both versions inside `vm.runInNewContext` [3] (`EVALUATION_TIMEOUT_MS = 2,000` ms) with `require` bound to an import-refusing `Proxy`:

```js
// app/scripts/lib/registry-reads.mjs (sanitized excerpt)
function tableEntries(file, text, tables) {
  const names = [...tables.keys()];
  const code = tools().esbuild.transformSync(
    `${text}\n;export const __keyedRegistryTables__ = [${names.join(", ")}];\n`,
    { loader: loaderOf(file), format: "cjs", target: "es2022" }
  ).code;
  const refuse = new Proxy({}, {
    get: (_t, k) => (k === "__esModule" ? undefined : () => {
      throw new Error("registry_evaluation_called_an_import");
    }),
  });
  const [values, mapProto, untouched] = vm.runInNewContext(
    `(() => {
      const get = Map.prototype.get;
      const desc = JSON.stringify(Object.getOwnPropertyNames(Map.prototype));
      var module = { exports: {} }, exports = module.exports, require = __refuse;
      ${code}
      return [module.exports.__keyedRegistryTables__, Map.prototype,
        Map.prototype.get === get &&
        JSON.stringify(Object.getOwnPropertyNames(Map.prototype)) === desc];
    })()`,
    { __refuse: () => refuse }, { timeout: EVALUATION_TIMEOUT_MS, filename: file }
  );
  if (!untouched || !Array.isArray(values) || values.length !== names.length) return null;
  // Validate plain-JSON Map entries via plainText() and diff namespace + key...
}
```

Post-execution checks verify `Map.prototype` was untouched and every entry is pure data (`plainText`, rejecting functions, getters, symbols, custom prototypes, and cycles). Tests rerun only if their recorded `KEYED_INPUT_HOOK` keys intersect the changed key set (plus one minimal-footprint `loadCheck` witness). Replayed on December 4 records, `registryChangedKeys` immediately spared **436 unit files** and **12 PostgreSQL suites**, while recording key traces across **471 of 501 PostgreSQL suites** to immunize them against future taxonomy appends.

## 4. Closing Hidden Precision Leaks and Polyglot Gaps

### 4.1 Export Closure and Zero-Import Setup Seams

In direct-import release planning (`scripts/lib/focused-release-checks.mjs`), `changedNamedExports(file, before, after)` computes the fixed-point closure over `current.statements` (`loadIds`, `bodyIds`) of `classifyChange(old, current)` so tests with named imports `import { a } from "shared"` skip untouched exports while `loadCovered` retains one load witness per changed module (alongside targeted `@remotion/bundler` pin checks).

A larger leak sat in Vitest's `setupFiles` [4]. Until November 28, `vitest-provider-media-cache.ts` eagerly imported the app's media cache before `beforeAll`, pulling **65 core and app modules** into **4,590 of 5,960 unit files** and **532 of 552 PostgreSQL suites**—causing a 5-file provider key cleanup to select **4,389 unit files and 533 PostgreSQL suites**. Rewriting the setup file to zero static product imports installed `Symbol.for` `globalThis` descriptors backed by `Proxy` stand-ins; `fileLoadsProviderCode()` inspects `vitestModuleGraph().idToModuleMap` (skipping `mock:` and unevaluated placeholders) and dynamically `import()`s the 65 modules *only* when a test evaluates `provider-fetch.ts` or `media-cache.ts`, enforced permanently by a setup-footprint test.

### 4.2 Spreading-Mock Source Retention and Scoped Directory Rules

On December 4, **300 of 486 PostgreSQL suites** loading `database-transaction.ts` were marked `blind` because partial spreading mocks (`vi.mock(..., async (orig) => ({ ...await orig(), ... }))`) ran the real module in V8 but replaced Vite's `node.meta.code` with empty mock text, preventing byte-offset-to-line mapping. Wrapping `node.meta` via `Object.defineProperty` (`keepCompiledCode` in `vitest-impact-recorder.ts`) preserves the original compiled JS string before mock replacement (`account-erasure` immediately recorded 15 exact executed lines instead of `blind`).

Two `fs.readdirSync` fixes landed alongside it: (1) `underWalked(file)` in `declaration-impact.mjs` restricts whole-file fallback strictly to files *inside* listed directories rather than disabling AST narrowing across all loaded modules (fixing 91 suites loading deploy scripts); and (2) `treeMemberships` (`directoryEntries: 1` in `vitest-impact.mjs`) compares immediate `<mode> <type> <name>` entries via `git ls-tree -r -t -z` rather than deep descendant file bytes.

### 4.3 Dockerfile-Pinned Polyglot Python Gate

To cover Python media-rendering suites invisible to JS import graphs without Docker build overhead, `app/scripts/check-render-kit.mjs` (December 13) extracts `/opt/py/bin/pip install ... pkg==ver` wheel pins directly from the worker's Debian 12 `Dockerfile`, provisions a content-addressed Python 3.11 `uv` [5] virtualenv (`--only-binary :all:`, atomic `mkdtempSync` + `.complete` + `renameSync`), and runs **54 Python tests in 24 s** when `isCheckGateInput` triggers. Its first run caught an `arm64` Apple Silicon NEON versus `linux/amd64` container FFmpeg float-to-PCM16 audio rounding divergence before image build.

## 5. Indexed Impact-Artifact Recovery, Warm Selections, and Gate Ledgers

### 5.1 Content-Addressed Artifact Indexing

`saveImpactStore` archives clean passes as immutable `<commit>-<sha256>.json` snapshots in `impact-artifacts/<store>/`. With 15,601 Vitest archives (9.6 GB) and 2,304 PostgreSQL archives (2.3 GB) on December 4, linear recovery (`recoverCompatibleImpactRecords`) took **27.5 s / 841 Git processes** for PostgreSQL and **34.0 s / 1,314 Git processes** for Vitest (2,155 Git processes total, finding zero needed records; >10 min under load 39).

Adding `impact-artifacts/<store>/index.json` maps interned `tests[]` and each content-hashed filename to `[newestRecoverableMs, newestAnyMs, count, ...testIndices]`. Background warm runs bulk-index archives via `indexImpactArtifacts` (initial build: 44 s Vitest, 10 s PG; inline foreground cap `ARTIFACT_INDEX_INLINE = 64`; hard `RECOVERY_BUDGET_MS = 30,000` ms; `pendingJournalNames` directory stat cache avoiding quadratic `.pending-holds` listings). Artifacts are opened or diffed *only* when `index.json` shows a fresh record for a needed test—cutting recovery to **14 ms (PG) and 106 ms (Vitest) with 0 Git processes**. Concurrently, atomic merge-on-save fixed `declaration-facts.json` clobbering (saving 51–80 s re-parses of 10,912 files), 2-minute debouncing eliminated Vitest store lock contention, and immediate per-share `storeSharePasses` prevented `SIGKILL` teardown losses (~320 PG passes).

### 5.2 Precomputed Warm Selections and 16-Gate Pass Ledger

Background warmers (`nice 19`, `taskpolicy -b`) precompute `warm-selections/<suite>-<head>-<base>.json` in 21 s (`14 s` Vitest, `7 s` PG; keeping 24 files $\le 48$ h). `readWarmSelection` verifies rule version, candidate digest, hold digest, and per-due-test `commit@at` identities in **0.1 s**:

```js
// app/scripts/lib/warm-selection.mjs (sanitized excerpt)
export function readWarmSelection({
  recordsDirectory, suite, head, base, foldersOnly = false,
  store, candidates, recordOf = (k) => k, now = Date.now(),
}) {
  let value;
  try { value = JSON.parse(fs.readFileSync(warmSelectionFile(recordsDirectory, suite, head, base), "utf8")); }
  catch { return { miss: "none made ahead" }; }
  if (value?.version !== WARM_SELECTION_VERSION || value.suite !== suite ||
      value.head !== head || (value.base ?? null) !== (base ?? null))
    return { miss: "rule mismatch" };
  if (Boolean(value.foldersOnly) !== Boolean(foldersOnly)) return { miss: "scope mismatch" };
  const age = now - Date.parse(value.at);
  if (!(age >= 0 && age <= WARM_SELECTION_MAX_AGE_MS)) return { miss: "too old" };
  if (value.hold !== digest(store?.distrusted ?? null)) return { miss: "hold changed" };
  if (value.candidates !== digest(candidates)) return { miss: "other candidates" };
  const run = Array.isArray(value.chosen?.run) ? value.chosen.run : null;
  if (!run || !value.records) return { miss: "unreadable" };
  const newer = run.filter(([k]) => value.records[k] !== identity(store, recordOf(k))).length;
  if (newer > 0) return { miss: `${newer} due test(s) gained newer records` };
  return { chosen: { ...value.chosen, run: new Map(run) }, madeAt: value.at, ms: value.ms };
}
```

Skipped tests rely on immutable passes that remain valid; only hold changes, candidate changes, or newer records on *due* tests force recomputation.

Finally, `ship-gates.json` persists 8 ancestor pass commits independently across **16 lane gates**: `typescript` (`typecheckPassHolds` reuses passes across sibling/rebased commits when diffs touch only `isTypecheckInvisiblePath`), `vitest`, `required-postgres`, `TOOLING_GATES` (`database-migrations`, `release-contracts`), `CORE_GATES` (410 unit, 22 `workerd`, 284 PG tests wired in November 20), and seven `CHECK_GATES` (`whitespace`, `prompts`, `localization`, `lint`, `product-naming`, `test-contracts`, `render-kit`), eliminating repeated 146–647-file gate reruns across failed release attempts.

| Subsystem Optimization | Before | After | Improvement |
|---|---|---|---|
| Vitest `impact-artifacts/` recovery | `34.0 s`, `1,314` Git procs (`355 MB`) | **`106 ms`, `0` Git procs** | **320x faster** |
| PostgreSQL `impact-artifacts/` recovery | `27.5 s`, `841` Git procs (`221 MB`) | **`14 ms`, `0` Git procs** | **1,964x faster** |
| Verification planning (`warm-selections/`) | `21.0 s` (`14 s` unit + `7 s` PG) | **`0.1 s` validated read** | **210x faster** |
| Cold-to-warm PostgreSQL selection replay | `262.0 s` | **`3.0 s`** | **87x faster** |
| Taxonomy 2-code append (Dec 4 replay) | `1,194` unit, `471/501` PG suites | **`-436` unit; `471` PG immunized** | Key-exact diff |
| Setup 5-file edit blast radius | `4,389` unit, `533` PG suites | **Direct provider readers only** | 65-module leak shut |

## 6. Limitations

- **Single-monorepo empirical scope.** Measurements reflect one private TypeScript, Python, and PostgreSQL monorepo on a six-Mac Apple Silicon fleet under real host loads (12 to 370), evaluated via deterministic replays over frozen production stores rather than multi-repository benchmarks.
- **Conservative static proof fallbacks.** `declaration-impact.mjs` and `registry-reads.mjs` do not track mutations through aliased function parameters, abort `vm.runInNewContext` after `2,000 ms` or on any `require()`, and fall back to whole-file selection on dynamic `import()`, `eval`, non-JSON map entries, or unproven table escapes.
- **Wall-clock budgets and 7-day window.** `IMPACT_MAX_AGE_DAYS = 7`, `LAST_PASS_BUDGET_MS = 60,000` ms, and `RECOVERY_BUDGET_MS = 30,000` ms bound planning latency; budget expiry under heavy I/O safely over-selects touched folders.
- **Native vs. container runtime.** Running Debian-pinned Python wheels on macOS `arm64` via `uv` caught FFmpeg SIMD rounding drift in 24 s without Docker, but cannot detect Linux kernel or glibc-specific container faults.

## 7. Related Work

Ekstazi [6] demonstrated that dynamic file-level RTS often beats finer method-level tracking once analysis cost is counted, while Legunsen et al. [7] quantified static RTS tradeoffs in Java. Under high-frequency multi-agent edits to shared TypeScript hub modules (`failure-taxonomy.ts`, `database-transaction.ts`), pure file dependencies selected 60–94% of suites, motivating our combination of V8 coverage statement slicing, `vi.mock` compiled-source retention, and AST-proved VM table diffing.

Unlike cloud-cluster systems such as Google TAP [8] and Meta's predictive selection [9], or Vitest's static `--changed` graph [4], our per-file last-success checkpoints, content-addressed `index.json` recovery, and validated `warm-selections/` build directly on our November 3 baseline [1, 2] to deliver sub-second sound planning on local hardware.

## 8. References

1. A. King. When Choosing Tests Costs More Than Running Them: An Audit of a Local CI Lane for Agent-Written Code and the Test-Selection Overheads It Exposed. Pubroot (`2026-293`), November 2026. https://pubroot.com/se/testing/when-choosing-tests-costs-more-than-running-them-an-audit-of-a-local-ci-lane-for-agent-written-code-and-the-test-selection-overheads-it-expo/
2. A. King. Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network. Pubroot (`2026-292`), November 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/
3. Node.js Documentation. VM (Executing JavaScript) — `vm.runInNewContext`. https://nodejs.org/api/vm.html
4. Vitest Documentation. Command Line Interface and Configuration (`setupFiles`, `vi.mock`, `--changed`). https://vitest.dev/guide/cli
5. Astral Documentation. `uv`: An extremely fast Python package and project manager. https://docs.astral.sh/uv/
6. M. Gligoric, L. Eloussi, D. Marinov. Practical regression test selection with dynamic file dependencies. ISSTA 2015. https://doi.org/10.1145/2771783.2771784
7. O. Legunsen, F. Hariri, A. Shi, Y. Lu, L. Zhang, D. Marinov. An extensive study of static regression test selection in modern software evolution. FSE 2016. https://doi.org/10.1145/2950290.2950361
8. A. Memon et al. Taming Google-scale continuous testing. ICSE-SEIP 2017. https://doi.org/10.1109/ICSE-SEIP.2017.16
9. M. Machalica, A. Samylkin, M. Porth, S. Chandra. Predictive test selection. ICSE-SEIP 2019. https://doi.org/10.1109/ICSE-SEIP.2019.00018