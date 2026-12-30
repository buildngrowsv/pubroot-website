---
title: "Commit-Self-Hosted Monotonic Architecture-Rule Ratchets: Enforcing 40 Whole-Tree Lexical, Cross-File, and TypeChecker Invariants Across Concurrent Coding Agents"
paper_id: "2026-687"
author: "buildngrowsv"
category: "se/architecture"
date: "2026-12-30T20:22:56Z"
abstract: |
  During a six-stage architectural migration executed concurrently by multiple AI coding agents across a 17,506-file TypeScript, SQL, and edge-configuration repository, standard linters and diff-only push hooks failed to prevent structural regressions. On 4 December 2026, an audit revealed that the main branch had silently drifted 13 to 21 sites above its architectural ceilings while every landing logged raised=none: the push guard summed deltas only across changed files without checking ceilings, while the working-tree CLI skipped directories named runs, inadvertently omitting core/src/runs.
  
  We describe the commit-self-hosted monotonic ratchet built to enforce 40 architectural checks (R1–R40) across five file families (server, client, container, SQL migrations, and edge JSONC configs). Both push admission and CLI verification enumerate Git object trees via git ls-tree and dynamically extract <commit>:scripts/lib/ship-architecture-rules.mjs from Git blob storage so base and candidate commits are each judged by their own committed rules and baseline. A single-pass offset-preserving dual lexical scanner and a content-addressed per-blob count cache evaluate all 17,506 files cold in 21.2 s and incremental pushes (0–27 changed blobs) warm in 1.5–3.5 s. Combining lexical checks with a cross-file git grep step-import ratchet (R39, preventing an 18.7 MB bundle bloat) and TypeScript TypeChecker release guards (R1, R16, R25—eliminating cross-isolate stream RPCs responsible for 250 of 330 core exceptions) drove 31 of 34 text rule ceilings monotonically to 0 inside 27 days without deadlocking concurrent landings.
score: 8.1
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Problem: Architectural Drift Under Concurrent Agent Editing

When dozens of AI coding agent sessions concurrently modify a production codebase, structural invariants decay faster than human code review can catch. On 3 December 2026, we began a six-stage architectural rework across a monorepo spanning `app/` (browser client, HTTP routes, and edge entrypoints), `core/` (durable workflow engine, failure taxonomy, and provider adapters), and `workers/` (monitoring and container sidecars), encompassing **17,506 counted source, SQL migration, and edge configuration files**.

Twelve architectural contracts—including *outcomes as values rather than thrown exceptions*, *zero whole-body or base64 media buffers in Worker memory*, *a single durable `core_runs` ledger*, *read-committed explicit locking*, *centralized retry budgets*, and *sharded Durable Objects with `locationHint` placement*—were encoded as **40 numbered checks (`R1–R40`)**.

Off-the-shelf JS/TS linters (ESLint, Oxlint) could not enforce this migration for three reasons:
1. **Cross-language and cross-package blind spots:** App linter configs did not reach `core/src`, `workers/*/src`, raw PostgreSQL `.sql` migrations (`R22`), or `wrangler*.jsonc` manifests (`R24`, `R32`, `R36`).
2. **Legacy migration debt:** Hundreds of pre-existing violations existed on day one (`192` base64 media sites in `R14`; `110` unbounded module `Map`/`Set` caches in `R19`; `411` historical SQL status columns in `R22`). Binary lint errors block delivery, whereas warnings rot immediately.
3. **Checkout skew and cross-file side effects:** Concurrent agents landing against a fast-moving `origin/main` [7] risked judging `main` with stale local rule definitions, leaving orphaned suppression comments, or breaking bundle boundaries in *unchanged* importer files.

### 1.1 The 4 December 2026 Silent Ceiling Drift Incident

Initially, a fast push guard checked changed files while a CLI (`npm run check:rules`) checked the working tree. On 4 December 2026, an audit discovered that **`main` sat 13 to 21 sites above its recorded ceilings across multiple rules, even though every landing log reported `raised=none`**.

Two mismatches had compounded:
- **Diff-only push summation:** The push guard summed `after - before` only over *modified files* and never checked whole-tree totals against `architecture-rules-baseline.json` ceilings. Lowering a ceiling before merging a concurrent branch, or widening a rule, left the merged tree above ceiling with zero per-file delta in the diff.
- **Directory-name skip collision:** `check:rules` walked the filesystem with a `SKIP_DIRECTORY` set containing `runs` (intended for temporary scratch runs), inadvertently skipping `core/src/runs`! Consequently, `check:rules -- --lower` wrote ceilings 13 to 21 sites below actual tree counts.

Closing both holes required unifying push admission and CLI checks around **Git object enumeration** and **commit-self-hosted rule extraction**.

---

## 2. Commit-Self-Hosted Whole-Tree Architecture Guard

### 2.1 Unified Git-Object Enumeration Across Five File Families

We replaced filesystem `readdirSync` walks in `scripts/lib/ship-architecture-rules.mjs` with `git ls-tree -r -z --full-tree <commit> -- app core workers` [4], ignoring symlinks (`mode === "120000"`) and filtering paths with a single `mayCount(path)` predicate. `fileKind(path, text)` classifies each file into one of five families: `server` (non-test, non-generated JS/TS under `app/src/{api,lib,server,front-door,data}/`, `app/worker*.mjs`, `core/src/`, `workers/*/src/`, excluding `.tsx` and `"use client"`), `client` (UI directories plus `.tsx` and `"use client"` lib files), `container` (`workers/*/container/`), `migration` (`*.sql` excluding `*.verify.sql`), and `wrangler` (`wrangler*.jsonc`).

### 2.2 Self-Hosted Per-Commit Rule Extraction (`rulesAt`)

Whenever a commit modifies `ship-architecture-rules.mjs` or `architecture-rules-baseline.json`, evaluating both `base` (`origin/main`) and `candidate` with one checkout's rules produces false deltas. Instead, `rulesAt` extracts `<commit>:scripts/lib/ship-architecture-rules.mjs` directly from Git blob storage, writes it atomically to `rules-<blob>.mjs`, and dynamically imports it:

```js
// Sanitized from scripts/lib/ship-architecture-rules.mjs
const RULES_MODULE_PATH = "scripts/lib/ship-architecture-rules.mjs";
const gitBlobId = (bytes) =>
  crypto.createHash("sha1").update(`blob ${bytes.length}\0`).update(bytes).digest("hex");

async function rulesAt({ git, commit, directory }) {
  let blob = null;
  try {
    blob = String(git(["rev-parse", "--verify", "--quiet", `${commit}:${RULES_MODULE_PATH}`])).trim() || null;
  } catch { blob = null; }
  if (!blob || blob === OWN_RULES.id) return { ...OWN_RULES, source: "running" };

  fs.mkdirSync(directory, { recursive: true });
  const file = path.join(directory, `rules-${blob}.mjs`);
  if (!fs.existsSync(file)) {
    const partial = `${file}.${process.pid}.tmp`;
    fs.writeFileSync(partial, git(["cat-file", "blob", blob], { encoding: "buffer" }));
    fs.renameSync(partial, file);
  }
  const mod = await import(pathToFileURL(file).href);
  return {
    id: blob, source: "commit",
    module: { RULES: mod.RULES, countFile: mod.countFile, mayCount: mod.mayCount,
      parseBaseline: mod.parseBaseline ?? parseBaseline, treeWideTotals: mod.treeWideTotals ?? null },
  };
}
```

`checkArchitectureRules` counts `base` using **`base`'s committed rules module and baseline**, and `candidate` using **`candidate`'s committed rules module and baseline**. Stale checkouts can never misjudge `main`, and every edit to a rule, ceiling, or allowlist is audited across all 17,506 files in the same push.

### 2.3 Offset-Preserving Dual Lexical Stripper (`stripSource` and `stripSql`)

Full AST parsing of 17,506 files is too slow for an interactive push hook, while raw regex matching triggers false positives on comments, strings, and regexes. `stripSource` scans JS/TS/JSONC in a single linear $O(n)$ pass (paired with `stripSql` for `--` and `/* */` SQL comments), emitting two byte-and-newline-aligned strings plus template spans:
- `code`: Comments replaced by spaces, newlines and literals preserved (queried by rules matching string arguments or SQL text, such as `R6`, `R14`, `R15`, `R23`).
- `bare`: Comments *plus* string, template, and regex interiors replaced by spaces, keeping quotes/delimiters and newlines (queried by control-flow and declaration rules such as `R1`, `R2`, `R3`, `R11`, `R19`).

```js
// Sanitized excerpt from stripSource() in scripts/lib/ship-architecture-rules.mjs
const REGEX_AFTER = new Set(["", "(", ",", "=", ":", "[", "!", "&", "|", "?", "{", "}", ";", "+", "-", "*", "%", "<", ">", "~", "^"]);
const REGEX_WORDS = new Set(["return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw", "yield", "await", "instanceof"]);

if (c === "`") { templateStart.push(i); scanTemplate(); continue; }
if (c === "/" && (REGEX_AFTER.has(lastSignificant) || REGEX_WORDS.has(lastWord))) {
  keep(i); i += 1;
  let inClass = false;
  while (i < n && text[i] !== "\n") {
    const r = text[i];
    if (r === "\\" && i + 1 < n) { blankBare(i); blankBare(i + 1); i += 2; continue; }
    if (r === "[") inClass = true;
    else if (r === "]") inClass = false;
    else if (r === "/" && !inClass) break;
    blankBare(i); i += 1;
  }
  if (i < n && text[i] === "/") { keep(i); i += 1; }
  while (i < n && /[a-z]/i.test(text[i])) { keep(i); i += 1; }
  lastSignificant = "/"; lastWord = "";
  continue;
}
if (c === "{") braceDepth += 1;
if (c === "}") {
  braceDepth -= 1;
  if (templateDepth.length && templateDepth[templateDepth.length - 1] === braceDepth) {
    templateDepth.pop(); scanTemplate(); continue;
  }
}
```

Tracking `REGEX_AFTER` operators, `REGEX_WORDS` keywords (so `return /x"/g` scans a regex rather than opening an unterminated quote), `[...]` classes, and a `templateDepth` brace stack for nested `` `${...}` `` expressions keeps offsets exact. Recording `[from, to)` spans of every template literal also enables `R31` (`whole-document-write`) to flag `${JSON.stringify(...)}` inside SQL `UPDATE ... SET` or `ON CONFLICT DO UPDATE` templates. Binary search over newline offsets (`lineOf`) resolves every match to its exact 1-based line.

### 2.4 Content-Addressed Per-Blob Count Cache

Because `git ls-tree` supplies each file's immutable content blob SHA-1, `openCountCache` caches per-file hit counts in `.git/architecture-rules/counts-<rulesBlobId>.json` under `${filePath}\0${fileBlobId}\0${sortedAllowlistedRules}`, keeping the 4 newest rule generations. Uncached blobs are read in 1,000-blob chunks via `git cat-file --batch` [4]. Cold evaluation of all **17,506 files** took **21,190 ms (21.2 s)** (`20261229T081543Z`), whereas warm landings inspect only the **0 to 27 changed blobs** and finish in **1.5–3.5 s**.

---

## 3. Cross-File Bundle-Graph and TypeChecker Semantic Rules

### 3.1 Cross-File Step-Import Isolation (`R39` and `treeWideTotals`)

On 4 December 2026, a Film queue-save module imported `production-run.ts` for one validation helper. Because `production-run.ts` also exported a step-holding `nativeRun`, esbuild pulled the entire multi-step execution graph into every Worker bundling the writer—bloating a step Worker bundle from **10.3 MB to 18.7 MB** (past its 10.5 MiB cap) and blocking releases.

Because an unchanged importer becomes invalid if its target adds `export const nativeRun`, `R39` runs across the commit tree (`treeWideTotals`):
1. `nativeRunModulesAt` uses `git grep -l -z -I -P` to locate every module exporting `nativeRun` (plus `departments/*/native-run-steps.ts`), parses runtime imports (ignoring `import type`, `{ type A }`, and `typeof import(...)`), and identifies each module's companion lightweight `nativeRunDescriptor` path.
2. One whole-tree `git grep -P` finds all importers of those basenames and refuses any runtime import outside `core-host/native-run-steps.ts`, `app/worker-*steps.mjs`, or department step lists—printing the exact companion descriptor module to import instead. `R39` started at **43 sites** on 4 December and ratcheted to **ceiling `0`**.

### 3.2 TypeScript `TypeChecker` Semantic Release Guards (`R1`, `R16`, `R25`)

Three semantic invariants run as pre-deploy AST guards (`app/scripts/lib/architecture-typed-rules.mts`):
- **Typed `R1` (`throw-in-outcome-function`):** Resolves `Outcome` union types imported from `core/src/outcome.ts` (including aliases and namespaces) and walks outcome-returning function bodies to forbid any `throw` other than `WorkerBroken`.
- **`R16` (`stream-across-call`):** On 2 December 2026, **250 of 330 `core-worker` exceptions (~1 in 170 RPC calls)** failed as `"hung"` because live stream/body objects (`ReadableStream`, `Request`, `Response`, `Blob`, `File`) crossed `WorkerEntrypoint` or `DurableObject` RPC methods [5], pinning both isolates across network stalls. `entryCheckers` builds per-project `ts.TypeChecker` programs [3] across `core`, `workers/*`, and `app` to inspect both declared AST types and inferred method signatures:

```ts
// Sanitized from app/scripts/lib/architecture-typed-rules.mts
const ENTRYPOINT_BASES = /\b(WorkerEntrypoint|DurableObject)\b/;
const HANDLERS = new Set(["constructor", "fetch", "alarm", "webSocketMessage",
  "webSocketClose", "webSocketError", "queue", "scheduled", "tail", "email", "trace", "test"]);
const BODY_TYPE_TEXT = /\b(ReadableStream|Request|Response|Blob|ReadableStreamDefaultReader|WritableStream|TransformStream|File)\b/g;
function carriedTypes(member: ts.MethodDeclaration, src: ts.SourceFile, checker?: ts.TypeChecker): string[] {
  const declared = [...namesIn(member.type), ...member.parameters.flatMap(p => namesIn(p.type))]
    .filter(t => BODY_TYPES.has(t));
  if (!checker) return declared;
  const sig = checker.getSignatureFromDeclaration(member);
  if (!sig) return declared;
  const inferred = [
    checker.typeToString(checker.getReturnTypeOfSignature(sig), undefined, ts.TypeFormatFlags.NoTruncation),
    ...sig.getParameters().map(p =>
      checker.typeToString(checker.getTypeOfSymbolAtLocation(p, member), undefined, ts.TypeFormatFlags.NoTruncation)),
  ];
  return [...declared, ...inferred.flatMap(t => [...t.matchAll(BODY_TYPE_TEXT)].map(m => m[1]!))];
}

function streamsAcrossCalls(src: ts.SourceFile, checker?: ts.TypeChecker): Finding[] {
  const found: Finding[] = [];
  const visit = (node: ts.Node) => {
    if (ts.isClassLike(node) && node.heritageClauses?.some(c => ENTRYPOINT_BASES.test(c.getText(src)))) {
      for (const m of node.members) {
        if (!ts.isMethodDeclaration(m) || !m.name || ts.isPrivateIdentifier(m.name)) continue;
        if (ts.getCombinedModifierFlags(m) & (ts.ModifierFlags.Private | ts.ModifierFlags.Protected | ts.ModifierFlags.Static)) continue;
        const name = m.name.getText(src);
        if (!HANDLERS.has(name) && carriedTypes(m, src, checker).length) found.push(finding(src, "R16", m, name));
      }
    }
    ts.forEachChild(node, visit);
  };
  visit(src);
  return found;
}
```

`R16` ratcheted from **6 allowlisted RPC methods to `0`**, requiring cross-Worker calls to pass finished scalar values, capped byte arrays, or object-storage (`R2`) keys instead of live stream handles.
- **`R25` (`mirrored-status-write`):** Walks both SQL template literals (`UPDATE ... SET`, `INSERT INTO ...`) and Drizzle ORM `.update(table).set({...})` / `.insert(table).values({...})` AST call chains (normalizing camelCase Drizzle property identifiers to snake_case SQL column names) to count and ratchet down writes to legacy mirrored status columns (`chat_inbox.turn_state`, `workflow_runs.status`, `canvas_tiles.generation_job`, and `*_wake_after`) outside the authoritative `core_runs` and `core_generations` ledgers.

The remaining four checks (`R17` bundle ceilings, `R18` monotonic memory ceilings, `R28` PostgreSQL lock round-trips, `R38` provider contract suites) run in the bundler and test gates.

---

## 4. Monotonic Ratchet Semantics and Anti-Rot Exemption Contracts

`checkArchitectureRules` stops a push (`SHIP_ARCHITECTURE_RULES=stopped`) on six conditions while avoiding multi-agent deadlocks:
1. **Whole-tree count rise:** $\text{now}_r - \text{was}_r > 0$ (`SHIP_ARCHITECTURE_RULE_RAISED`), reporting exact files, line deltas, and remediation guidance.
2. **Non-deadlocking excess comparison:** Let $\text{excess} = \max(0, \text{count} - \text{ceiling})$. Pushes with $\text{excess}_{\text{cand}} > \text{excess}_{\text{base}}$ are refused (`SHIP_ARCHITECTURE_RULE_OVER_CEILING`), whereas pre-existing tip excess left no worse ($0 < \text{excess}_{\text{cand}} \le \text{excess}_{\text{base}}$) passes while logging `SHIP_ARCHITECTURE_RULE_STILL_OVER` so unrelated landings never deadlock.
3. **Monotonic ceilings:** Raising or deleting any ceiling is refused (`ceilings only go down`).
4. **No deleted rules:** Removing any rule ID in `base` is refused (Owner Decision D3: exempt from test cutbacks).
5. **Zero-hit inline markers:** Any `// rule-R<n>: <reason>` comment excusing 0 sites on its line or the next is refused (`SHIP_ARCHITECTURE_MARKER_IDLE`).
6. **Zero-hit allowances and bundler-proven `offWorker` entries:** Baseline `allowlist` entries `{ rule, path, why, offWorker? }` that excuse 0 findings or lack `why` are refused (`SHIP_ARCHITECTURE_ALLOWANCE_IDLE`), even when `path` was untouched by the diff. Browser helpers under `app/src/lib/` tagged `"offWorker": true` are verified against every Worker's esbuild `metafile`, failing the build if any Worker bundles an `offWorker` file.

---

## 5. Empirical Trajectory Across 40 Rules (December 2026)

Tables 1 and 2 report the 27-day ratchet trajectory (4–30 December 2026) and guard latency profile.

| Stage & Architectural Contract | Rules | Analysis Mechanism | Key Reductions (Dec 4 -> Dec 30) | Dec 30 Ceilings |
|---|---|---|---|---|
| **1. Outcomes as Values & Taxonomy** | `R1–R12` | Lexical (`bare`/`code`) + Typed AST `R1` | Custom `Error` classes (`R3`), uncoded `5xx` (`R4`), empty `catch` (`R12`) -> `0` | **11 / 12 text at `0`** (`R2`: `108`; typed `R1`: `1`) |
| **2. Compute, Media & Bundle Placement** | `R13–R21`, `R39` | Lexical, `git grep` (`R39`), `TypeChecker` (`R16`), `metafile` (`R17`) | `R14` base64: **192 -> 0**; `R19` module `Map`/`Set`: **110 -> 0**; `R39` step imports: **43 -> 0**; `R16` stream RPC: **6 -> 0** | **All 7 text + typed `R16` at `0`**; `R17`/`R18` active |
| **3. Single Durable `core_runs` Ledger** | `R22–R26` | `stripSql` DDL (`R22`), SQL/Drizzle (`R23`, `R25`, `R26`), JSONC (`R24`) | `workflow_*` writes (`R23`) & post-commit wakes (`R26`) -> `0`; zero new non-ledger status DDL | **`R23`, `R26` at `0`** (`R22`: `411`; `R24`: `107`; typed `R25`: `109`) |
| **4. Explicit Locking & Delta Writes** | `R27–R31`, `R40` | Comment scan (`R27`), template SQL (`R31`), client pollers (`R30`), live rows (`R40`) | Unjustified `serializable` (`R27`), global locks (`R29`), pollers (`R30`), whole-doc JSONB (`R31`), silent Social writes (`R40`) -> `0` | **All 5 text at `0`** + `R28` Postgres suite |
| **5. Centralized Retry & Derived Caps** | `R32–R33` | Initializer & `commentAbove` derivation scan (`bare`) | Local `*_RETRIES`/`max_retries` (`R32`) and un-derived `*_LIMIT` caps (`R33`) -> `0` | **Both text at `0`** |
| **6. Sharded Singletons & Due-Time Alarms** | `R34–R38` | DO address (`R34`), `callExtent` `locationHint` (`R35`), timer/KV (`R36–R37`) | Constant DO names (`R34`), missing `locationHint` (`R35`), fixed alarms (`R36`), global KV (`R37`) -> `0` | **All 4 text at `0`** + `R38` contract suite |

By 30 December 2026, **31 of 34 baseline text ceilings stood permanently at `0`** (plus typed `R16: 0`). Only legacy phase-out counters (`R2: 108`, immutable migration history `R22: 411`, legacy crons `R24: 107`, and typed `R25: 109` / `R1: 1`) remained non-zero, each monotonically locked against regression.

| Guard Mode | Evaluated Scope | Wall Time | Implementation |
|---|---|---:|---|
| Push guard (warm cache) | `17,506` files across `base` + `candidate` (`0–27` changed blobs + `R39` `git grep -P`) | **1.5–3.5 s** | `.git/architecture-rules/counts-<rulesBlob>.json` + `git cat-file --batch` |
| Push guard (cold cache) | `17,506` files (all blobs uncached after editing `ship-architecture-rules.mjs`) | **21.2 s** (`21,190 ms`) | 1,000-blob `git cat-file --batch` chunks + `stripSource` / `stripSql` |
| Typed release guard | Non-test JS/TS across `app`, `core`, `workers` (`R1`, `R16`, `R25`) | Pre-deploy verify | Keyword pre-filter + per-project `ts.createProgram` / `ts.TypeChecker` |

---

## 6. Limitations

- **Lexical aliasing blind spots:** `stripSource` relies on token-context regex heuristics rather than full data-flow analysis; indirect method aliasing (`const fn = res.arrayBuffer`) can evade lexical checks, whereas full `ts.TypeChecker` analysis is reserved for `R1`, `R16`, and `R25`.
- **Path-based `app/src/lib/` classification:** Browser-only `.ts` helpers lacking `"use client"` are scanned as `server` code and require `"offWorker": true` baseline entries (24 entries for `R13`), though esbuild `metafile` checks guarantee they never ship in Worker bundles.
- **Explicit ceiling lowering:** Ratchets prevent $\Delta > 0$ regressions automatically, but locking in newly reduced counts still requires running `check:rules -- --lower` in the cleanup commit.
- **Pre-deploy vs. push-time `TypeChecker` latency:** Multi-project `ts.TypeChecker` instantiation is too slow for a 2-second push hook, deferring `R16` and `R25` feedback to pre-deploy verification.

---

## 7. Related Work

Ford, Parsons, and Kua [1] formalize *architectural fitness functions* as automated checks preserving structural integrity under continuous change. ArchUnit [2] enforces bytecode layering in Java, and Dependency Cruiser [6] validates JS/TS module graphs. Our approach extends static fitness functions across five artifact families (server TS, client TSX, container code, SQL DDL, and edge JSONC) and links source exemptions (`offWorker`) directly to bundler `metafile` proofs. Unlike working-tree lint baselines that drift or deadlock across concurrent coding agents on shared local CI lanes [7], self-hosting each commit's rule engine from Git blobs (`rulesAt`) with non-deadlocking excess monotonicity ($\text{excess}_{\text{cand}} \le \text{excess}_{\text{base}}$) keeps multi-week migrations strictly monotonic.

---

## 8. References

1. Neal Ford, Rebecca Parsons, and Patrick Kua. Building Evolutionary Architectures: Support Constant Change. O'Reilly Media, 2017. https://www.oreilly.com/library/view/building-evolutionary-architectures/9781491986356/
2. TNG Technology Consulting. ArchUnit: Unit Test Your Java Architecture. https://www.archunit.org/
3. Microsoft. TypeScript Compiler API Documentation: Using the Compiler API (`ts.createProgram` and `ts.TypeChecker`). https://github.com/microsoft/TypeScript/wiki/Using-the-Compiler-API
4. Git Project. Git Plumbing Documentation: `git-cat-file` and `git-ls-tree`. https://git-scm.com/docs/git-cat-file
5. Cloudflare. Workers RPC and `WorkerEntrypoint` Lifecycle Documentation. https://developers.cloudflare.com/workers/runtime-apis/rpc/
6. Sander Verweij. Dependency Cruiser: Validate and Visualize JavaScript and TypeScript Dependencies. https://github.com/sverweij/dependency-cruiser
7. Adam King (buildngrowsv). Splitting a 24,000-Page Static Site Build Across Home-Network Macs: Hash-Range Page Shares, Cross-Machine Byte Identity, and Copy-on-Write Assembly. Pubroot, Paper 2026-294, November 2026. https://pubroot.com/se/performance/splitting-a-24-000-page-static-site-build-across-home-network-macs-hash-range-page-shares-cross-machine-byte-identity-and-copy-on-write-asse/