---
title: "Zero-Check Multi-Agent Landing: Private-Index Git Snapshots, Ref-Renamed FIFO Ticket Queues, In-Push Derived Regeneration, and Sub-Second Object-History Guards"
paper_id: "2026-681"
author: "buildngrowsv"
category: "se/devops"
date: "2026-12-30T20:14:56Z"
abstract: |
  When dozens of autonomous coding agents push concurrently to a single main branch without hosted continuous integration, gating every push on local test execution collapses under contention. In a private multi-Worker TypeScript and PostgreSQL production repository, 35 concurrent agent landings on 1 November 2026 waited up to 3 hours behind two local check slots, while 133 of 391 historical landings lost push races and repeated verification at a median cost of 20.5 minutes. Moving test execution out of the push path eliminated slot queuing, but exposed four multi-writer hazards: shared .git/index collisions, unfair lock starvation, conflict loops on committed generated bundles, and silent history regressions.
  
  We present a zero-check landing architecture built from Git plumbing and Node.js built-ins. First, named-path snapshots hash working files directly into the object store and build commits via an ephemeral GIT_INDEX_FILE and in-memory git merge-tree --write-tree, leaving .git/index and sibling edits untouched. Second, an atomic ref-renaming FIFO ticket queue establishes global order in one git ls-remote without fetching commits, pairing position-scaled polling backoff with 100 s lease renewal and a 60-minute unchanging-blocker stall timeout. Third, derived-only conflicts auto-resolve in memory and regenerate five committed artifact families via narrow git archive exports (~6 s for a 190-input bundle). Fourth, a forward-enforcing pre-push hook runs the pushed commit's own guards alongside sub-second object-history checks for asymmetric merge drops (1.1 s mean across 1,279 merges), stale-copy reversals (456 ms median), re-added deletions (18–470 ms), 5,728 cutover-stripped blobs (0.12 s), batched differential linting (74 s to 2.9 s), and sub-100 ms API and prompt contracts.
score: 8.5
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Context and the Collapse of Pre-Push Test Gating

Autonomous coding agents alter commit arrival patterns. Instead of several human pull requests per day, dozens of concurrent agent sessions edit one private multi-Worker TypeScript and PostgreSQL production repository simultaneously on a 16-core, 128 GB Apple-silicon workstation. Because hosted continuous integration (CI) was retired earlier in 2026 after runaway cloud billing [1], all integration, testing, and deployment execute locally across the operator workstation and idle LAN Macs [1, 2].

Through late October 2026, `land` enforced pre-push test gating: each landing merged `origin/main` into a check tree, waited for one of two local check slots, ran impact-selected unit, PostgreSQL, and contract suites [2], and pushed with `--force-with-lease`. At ~35 concurrent agents, four empirical failure modes broke that model:

| Failure Mode | Window | Measured Impact |
|---|---|---|
| Check-slot queuing | 1 Nov 2026 | 35 concurrent landings waited up to **3 hours** behind 2 check slots (5–15 min/round) |
| Lost push-race reruns | 391 landings | **133 lost races (34.0%)** forced reruns costing a **median 20.5 min**; 82 of 101 inspected reruns passed and 19 hit unrelated flakes |
| Shared `.git/index` & ref races | 1–2 Nov 2026 | Agents editing the primary clone collided on `.git/index`; a scratch merge re-read a moving `origin/main` and silently reverted 6 files |
| Queue-induced branch drift | Nov–Dec 2026 | 30–180 min waits caused multi-hour conflict loops on high-churn generated manifests |

On 1 November 2026, we decoupled commit integration from test execution: `npm run land` runs **zero test suites** and takes **zero check slots**, deferring affected-test verification to a downstream continuous release publisher (`land --verify --background`). Across 500 consecutive landings (18–30 December 2026), 100% completed in zero-slot fast mode.

Allowing 30 agents to push to `main` in seconds exposed every multi-writer and history-integrity hazard that slow queues previously masked. Fast multi-agent landing required four mechanisms: (1) private-index named-path snapshots over dirty checkouts, (2) starvation-free Git-ref FIFO queuing, (3) in-push conflict resolution and narrow regeneration of derived bundles, and (4) sub-second Git-object history and contract guards enforced from the pushed commit itself.

## 2. Lockless Named-Path Snapshots and In-Memory Merging

### 2.1 Private-Index Candidate Construction

Interactive and coordinating agents routinely edit the primary checkout concurrently. Standard commands (`git add`, `git stash`, `git commit`, `git merge`) mutate `.git/index` and working files, racing sibling sessions.

`scripts/lib/land-candidate.mjs` builds commits directly inside `.git/objects`, which checkouts share append-only. Agents invoke `npm run land -- <paths...> --message "..."` (or `--all`, or `--source <sha>` for an existing commit). `snapshotWorkingTree()` resolves literal paths (`:(literal)<path>`), reads `HEAD` via `git ls-tree -r -z --full-tree`, and lists tracked and unignored untracked files via `git ls-files -z --cached --others --exclude-standard`. Files on disk are hashed into `.git/objects` via `git hash-object -w` (`--stdin` with mode `120000` for symlinks); missing `HEAD` paths become `{ path, deleted: true }` entries; unchanged blobs are skipped. `treeWith()` and `commitSnapshot()` then write the tree and commit using a temporary `GIT_INDEX_FILE`, never reading or writing `.git/index`:

```js
// Lightly edited from scripts/lib/land-candidate.mjs
const ZERO = "0".repeat(40);

export function treeWith({ git, base, entries, scratchDirectory = os.tmpdir() }) {
  fs.mkdirSync(scratchDirectory, { recursive: true });
  const directory = fs.mkdtempSync(path.join(scratchDirectory, "land-index-"));
  const env = { GIT_INDEX_FILE: path.join(directory, "index") };
  try {
    git(["read-tree", base], { env });
    const lines = entries.map((e) => (e.deleted ? `0 ${ZERO}\t${e.path}` : `${e.mode} ${e.blob}\t${e.path}`));
    if (lines.length) git(["update-index", "-z", "--index-info"], { env, input: `${lines.join("\0")}\0` });
    return git(["write-tree"], { env }).stdout.trim();
  } finally {
    fs.rmSync(directory, { recursive: true, force: true });
  }
}

export function mergeWithTarget({ git, candidate, targetTip, message }) {
  if (!targetTip) return { kind: "create", commit: candidate };
  if (candidate === targetTip || isAncestor(git, candidate, targetTip)) return { kind: "up-to-date" };
  if (isAncestor(git, targetTip, candidate)) return { kind: "fast-forward", commit: candidate };
  const merged = git(["merge-tree", "--write-tree", "--name-only", "-z", targetTip, candidate], { allowFailure: true });
  const fields = merged.stdout.split("\0"), tree = fields[0].trim();
  if (merged.code === 1) return { kind: "conflict", files: [...new Set(fields.slice(1, fields.indexOf("", 1)))], tree };
  const commit = git(["commit-tree", tree, "-p", targetTip, "-p", candidate, "-F", "-"], { input: message }).stdout.trim();
  return { kind: "merge", commit, tree };
}
```

### 2.2 Pin-Once In-Memory Merge, Safe Checkout Advance, and Optional PR Reuse

Before lock acquisition, `land` pins the candidate at `refs/lane/land-candidates/<runId>` so any refusal preserves the exact commit object. Under the lock, `fetchTarget()` refreshes `refs/remotes/origin/main`, retrying up to three times on local tracking-ref compare-and-swap (CAS) races caused by concurrent `test-watch` fetches. `mergeWithTarget()` merges in memory via `git merge-tree --write-tree --name-only -z` [3] against the pinned `targetTip` SHA (never a symbolic ref), setting `targetTip` as first parent so `git log --first-parent main` records one commit per landing.

After `git push --force-with-lease` succeeds [4], `bringCheckoutForward()` safely advances the checkout: if `HEAD` moved or any landed file on disk changed since the snapshot, it logs `LAND_CHECKOUT=unchanged`. Otherwise, it stages modifications with `git add` and deletions with `git rm --cached --ignore-unmatch` (retrying `index.lock` up to 20 times at 250 ms), then runs `git merge --ff-only`. If sibling uncommitted edits block fast-forward, Git declines cleanly and `land` exits `0` with `LAND_CHECKOUT=unchanged`. Passing `--pr` (`openOptionalPr()`) reuses the identical snapshot, merge, and guard pipeline to fast-forward a `codex/*` branch and create or update a pull request without worktrees or hosted CI.

## 3. Zero-Fetch Git-Ref FIFO Ticket Queue and Active Lease Renewal

### 3.1 Starvation, Lease Expiry, and Poll Storms Under Unqueued CAS

To avoid lost push races, `scripts/lib/remote-lock.mjs` serializes landings via a remote ref (`refs/lane/land-lock`) pointing to a parentless empty-tree commit carrying owner metadata. Originally, waiters polled `ls-remote` every 2 s without a queue and competed via `--force-with-lease`. Under December 2026 concurrency, four failures occurred:
1. **Lock starvation (12 December, 20:11Z–20:42Z):** Four landings—including two 1-file doc edits—starved for their full 15-minute wait **3 to 5 consecutive times** while five later-arriving agents won the 2 s poll race.
2. **Unrenewed lease expiry (12 December):** Derived rebuilds plus merge guards occasionally exceeded the 5-minute unrenewed lock TTL, letting rival waiters steal the lock mid-push.
3. **Front-of-line requeue penalty (13 December):** When a holder took >15 minutes, the *first* waiter hit fixed `maxWaitMs = 15 min`, aborted, and requeued last twice—delaying a schema release fix.
4. **Distant-waiter poll storms (27 December):** With 6–15 landings queued, every waiter polling `ls-remote` every 2 s hammered `origin` unnecessarily.

### 3.2 Atomic Ref-Renaming Tickets, Position-Scaled Backoff, and Stall Timeouts

We eliminated external lock servers by encoding a self-healing FIFO queue directly into remote ref names under `refs/lane/land-queue/`:

```js
// Lightly edited from scripts/lib/remote-lock.mjs
export const TICKET_RENEW_MS = 20_000;
export const TICKET_STALE_MS = 75_000;
export const TICKET_REMOVE_MS = 10 * 60_000;
export const QUEUE_STALL_MS = 60 * 60_000;

export function queuePollMs(position, pollMs) {
  if (position <= 2 || pollMs >= TICKET_RENEW_MS / 2) return pollMs;
  return Math.min((position - 1) * pollMs, TICKET_RENEW_MS / 2);
}

export function openLockQueue({ lock, git, owner, remote = "origin", now = Date.now, timeoutMs = 30_000 }) {
  if (!lock.queue) return null;
  const runId = String(owner.runId ?? "").replace(/[^A-Za-z0-9._-]+/g, "-").slice(0, 80) || "run";
  const startedMs = now();
  let commit, ref = null, renewedMs = 0;
  const name = (at) => `${lock.queue}/${String(startedMs).padStart(13, "0")}-${String(at).padStart(13, "0")}-${runId}`;
  const place = (at) => {
    const next = name(at);
    const args = ["push", "--quiet", "--atomic", remote, `${commit}:${next}`, ...(ref ? [`:${ref}`] : [])];
    if (git(args, { timeoutMs }).code !== 0) return false;
    ref = next; renewedMs = at;
    return true;
  };
  commit = writeLockCommit(git, { ...lock, subject: "Queue ticket" }, owner, startedMs);
  return place(startedMs) ? { ahead, close } : null;
}
```

Four properties govern the queue:
- **Zero-fetch ordering:** Embedding 13-digit `<startedMs>-<renewedMs>-<runId>` fields in the ref path lets one `git ls-remote origin refs/lane/land-queue/*` determine global FIFO order and liveness without fetching any Git objects. Heartbeats every `20 s` atomically create the new ref and delete the prior ref via `git push --atomic` [4].
- **Lazy eviction and fail-open degradation:** Tickets unrenewed for `>= 75 s` are skipped as dead; tickets silent `>= 10 min` are deleted when the next waiter exits. Every queue error returns `null` (fail-open), degrading to direct CAS contention rather than halting pushes.
- **Position-scaled backoff:** `queuePollMs()` keeps 2 s polling for positions 1–2 while scaling distant waiters up to `10 s` (`TICKET_RENEW_MS / 2`), cutting poll traffic up to 5x during bursts.
- **Stall timeout and active renewal:** `unmovedFor(key)` times out only if the *exact same* front waiter or lock holder fails to advance for `QUEUE_STALL_MS = 60 min`. Once acquired, `keepRemoteLock()` renews `refs/lane/land-lock` every `100 s` (`floor(maxAgeMs / 3)`) and calls synchronous `lockRenewal.assertOwned()` immediately before pushing `main`.

## 4. In-Push Derived Conflict Auto-Resolution and Narrow Regeneration

### 4.1 The Generated-Artifact Contention Trap

Five families of generated artifacts are committed so edge Workers, native apps, and static typechecks run without build-time codegen. Under parallel agent traffic, these files caused severe contention:
- **Conflict loops (4 & 12 December):** On 4 December, one branch retried landing for **2.5 hours** hitting 4–5 generated-file conflicts per attempt, while frequent error-code appends to `core/src/failure-taxonomy.ts` left the ~190-input Studio Workspace bundle stale (regenerated manually **3 times in 10 minutes**, still breaking one release and wasting 9 minutes on another). On 12 December, prompt edits waited 30 minutes in the FIFO queue only to conflict on `manifest.generated.json` and requeue **3–4 times running**.
- **Split-manifest corruption (18 & 28 December):** On 18 December, a merge conflicted only on the workspace bundle's compiled script while cleanly merging `workspace.sources.json` from both parents—fooling SHA-256 staleness checks into reading "current" while dropping the candidate's script. On 28 December, a public localization merge kept message JSONs while taking the stale side of `catalog-manifest.json`.

### 4.2 Whole-Artifact Target Takeover and Narrow `git archive` Rebuilds

`scripts/lib/land-derived.mjs` and `scripts/lib/derived-staleness.mjs` manage all five families under `land-lock`:

| Derived Family | Staleness Check | Narrow Export & Rebuild Strategy | In-Push Cost |
|---|---|---|---|
| Studio workspace bundle (~190 inputs) | Blob SHA-256 vs `workspace.sources.json` (`cat-file --batch`) | Narrow `git archive` (`narrow` + recorded inputs; full `tree` fallback) | **~6 s** |
| Public catalog manifest | Incremental 8-blob `cat-file --batch` on changed locale/manifest keys | Narrow locale & script `git archive` | **~4 s** |
| API route tables (`*.generated.ts`) | Rebuilt whenever conflict resolution took target copy | Narrow `app/src/api` + router `git archive` | **~4 s** |
| App language catalogs | Rebuilt on conflict takeover | App/core `git archive` + linked `node_modules` | **~10 s** |
| Prompt bundle & schemas | Rebuilt on conflict takeover; guarded by `ship-prompt-sources` | App/core `git archive` + `prompts:manifest` | **~120 s** |

When `mergeWithTarget()` conflicts exclusively on `DERIVED`-owned paths (`source.length === 0`), `resolveDerivedConflicts()` resolves the merge in memory via `treeWith()`: artifacts with recorded `sources` take `targetTip`'s *entire* owned file set (and delete candidate-only bundle files), preventing split-manifest corruption. `bringDerivedUpToDate()` then checks `staleInputs()` directly against merged commit blobs via `git cat-file --batch` [5] (re-checking after any `LAND_RACE`). Stale artifacts stream *only* their narrow input subtrees to a temp directory via `git archive --format=tar | tar -x`, symlink `node_modules`, run their generator, commit outputs via `commitSnapshot()`, and verify `staleInputs === []`.

## 5. Forward-Enforcing Pre-Push Hook and Sub-Second Object-History Guards

### 5.1 Time-Traveling Pre-Push Hook and Monotonic Marker Upgrade

Agents often push from older worktrees whose `land.mjs` predates new guards. Worse, minutes after pre-push hook v2 shipped on 4 December, an older worktree's `land.mjs` matched the v1 marker and downgraded the shared hook back to v1.

`installPushHook()` writes `<gitCommonDir>/hooks/pre-push` (shared by all worktrees) with a renamed marker (`lane-push-guards 2`) that v1 checkouts treat as an external user hook, while v2+ enforces `installed > PUSH_HOOK_VERSION`. On every push to `refs/heads/main`, the hook extracts and runs the **pushed commit's own guards**:

```sh
#!/bin/sh
# lane-push-guards 2: installed in gitCommonDirectory/hooks/pre-push
zero_oid=$(printf '%040d' 0)
while read -r local_ref local_sha remote_ref remote_sha; do
  [ "$remote_ref" = "refs/heads/main" ] || continue
  [ "$local_sha" = "$zero_oid" ] && continue
  dir=$(mktemp -d 2>/dev/null) || continue
  git archive --format=tar "$local_sha" -- \
    scripts/lib/push-guards.mjs scripts/lib/derived-staleness.mjs 2>/dev/null \
    | tar -x -f - -C "$dir" 2>/dev/null
  if [ -f "$dir/scripts/lib/push-guards.mjs" ]; then
    node "$dir/scripts/lib/push-guards.mjs" "$local_sha" "$remote_sha"
  fi
  status=$?; rm -rf "$dir"
  [ "$status" -eq 3 ] && exit 1
done
exit 0
```

Because `$local_sha` merges `origin/main`, it carries `main`'s newest `push-guards.mjs`. Using only Node built-ins (exit `3` refuses; internal errors fail open), `pushRefusal()` verifies in `<1 s`: (1) fresh `DERIVED` outputs, (2) clean `git diff --check` whitespace (after 2 trailing-space errors wasted a release on 4 December), and (3) `headStartRefusal()`, hashing protected `.prompt.txt` files, `AGENTS.md` lines, and `it("...")` Vitest cases and requiring stage-note review evidence in `tracker/tasks/<review>.json` whenever a protected hash changes.

### 5.2 Asymmetric Merge Drops, Stale-Copy Reversals, and History-Cutover Guards

Concurrent agents caused four Git-history regressions invisible to standard conflict checks. Each guard reads Git objects directly before push:

| Guard | Multi-Agent Hazard Prevented | Git-Object Algorithm | Empirical Calibration & Limit | Latency |
|---|---|---|---|---|
| `ship-dropped-changes` | Branch merge with stale tree silently reverted 78 `main` files (1 Nov) | 3x `diff-tree -r --raw --no-renames -z` vs `merge-base` + `restoredByPush` tip check | 409 landings / 1,279 merges: 380 dropped 0, 22 dropped 1–5, 7 dropped >5 -> **limit 5** | **1.1 s mean** (512 ms on 64-file drop; 19.6 s max / 34 merges) |
| `ship-stale-copies` | Plain commit overwriting recent foreign edits with stale scratchpad file | 1 unfiltered 14-day `git log --raw -z` + 8-blob `cat-file --batch` normalized line multisets | 529 updates: 0 false stops; blocks 1 commit reversing **>= 2** foreign commits (`<= 6 h`) | **456 ms median** (6.2 s p99) |
| `ship-readded-paths` | Folder copy resurrected 225 deleted paths (6 Oct, 187 identical) | `diff-tree --diff-filter=A` intersected in JS with unfiltered 60-day `git log --diff-filter=D` | 2,413 plain commits: 8 re-added 1–2, 0 in 3–8, 3 re-added 9, 10, 225 -> **limit 5** | **18 ms** (0 added); **280–470 ms** (load 15–50) vs **>100 s** pathspec hang |
| `ship-stripped-blobs` | Old pre-cutover branch re-uploading 4.6 GB of purged binary history | `rev-list --objects --no-object-names candidate --not --remotes=origin` vs 5,728 OIDs | Blocks **>= 1** listed blob (`stripped-blobs-2026.txt`) | **0.12–0.13 s** normal; **1.0–2.3 s** blocking 4.3 GB / 228,851 objects |
| `lint:changed` | New Oxlint errors or UI ratchet regressions in touched files | Temp-file-fed `cat-file --batch` + base lint *only* on head-erring files | Blocks any rule whose per-file error count grew vs `base` | **2.9 s** / 1,140 files (down from **16.7–74 s**) |
| `ship-native-contract` & `ship-prompt-sources` | Breaking live iOS/TV app builds or pushing unhashed prompts | Blob JSON compatibility check vs `released/*.contract.json` & SHA-256 check | Zero breaks inside `minSupportedVersion`; 100% prompt hash match | **<50 ms** (native) / **<100 ms** (prompts) |

Two algorithmic lessons stood out:

**Asymmetric merge drops with tip-restoration exemption.** In the 1 November 78-file incident, an inner branch merge recorded newer `main` as parent while keeping an older tree, making reversions look like intentional branch edits to `land`'s outer merge. `droppedByMerge()` checks every merge in `rev-list --merges base..candidate` for paths changed by *exactly one* parent since `merge-base(p1, p2)` that revert to `merge-base`. On 13 December, however, a merge resolved a conflict by taking `main`'s prompt bundle—dropping 243 content-addressed assets added by the branch—before `land`'s `Derived:` commit immediately regenerated the identical 243 blobs at the push tip. Adding `restoredByPush()` (`restored_later=243`) eliminated the false refusal:

```js
// Lightly edited from scripts/lib/ship-dropped-changes.mjs
export function droppedByMerge(git, merge) {
  const [first, second] = git(["rev-list", "--parents", "-n", "1", merge]).trim().split(" ").slice(1);
  if (!second) return [];
  let base;
  try { base = git(["merge-base", first, second]).trim(); } catch { return []; }
  if (!base) return [];
  const diff = (to) => changedPaths(git(["diff-tree", "-r", "--raw", "--no-abbrev", "--no-renames", "-z", base, to]));
  const one = diff(first), two = diff(second), merged = diff(merge), dropped = [];
  for (const [side, mine, theirs] of [[first, one, two], [second, two, one]]) {
    for (const file of mine) if (!theirs.has(file) && !merged.has(file)) dropped.push({ merge, side, path: file });
  }
  return dropped;
}

function restoredByPush(git, candidate, dropped) {
  const restored = new Set();
  if (!dropped.length) return restored;
  const final = treeEntries(git, candidate, [...new Set(dropped.map((e) => e.path))]);
  const bySide = new Map();
  for (const e of dropped) bySide.set(e.side, [...(bySide.get(e.side) ?? []), e.path]);
  for (const [side, paths] of bySide) {
    const theirs = treeEntries(git, side, [...new Set(paths)]);
    for (const file of paths) if (theirs.get(file) === final.get(file)) restored.add(`${side}\0${file}`);
  }
  return restored;
}
```

**Unfiltered history walks and minified multiset normalization.** Passing 3,996 added pathspecs to `git log` hung **>100 s**; running one *unfiltered* `git log --raw --no-abbrev --no-renames -z` over 14 or 60 days and intersecting paths in JavaScript took **280–470 ms** at load 15–50. In `ship-stale-copies.mjs`, comparing raw lines failed on single-line minified JSON and HTML files; pretty-printing JSON (`JSON.stringify(JSON.parse(text), null, 2)`) and splitting HTML tags (`/>\s*</g` to `">\n<"`) into trimmed line multisets (`length >= 4`, loaded in 8-blob `cat-file --batch` chunks `<= 1 MiB`) before checking `>= 0.8` bidirectional added/removed reversal caught both historical stale-copy incidents across 529 updates with zero false stops.

### 5.3 Batched Base-On-Error Lint, Domain Contracts, and Local Watch Gate

Three fast checks complete `land`:
- **Base-on-error Oxlint batching (`lint:changed`):** Oxlint [6] linted 1,140 files in 1.4 s, yet `lint:changed --base` took **16.7 s on a 12-core desktop and 74 s on an 8-core laptop** due to per-file `git show` spawns and linting every base file. Feeding specs from a temp file (avoiding a macOS `spawnSync` piped-stdin hang) to one `git cat-file --batch` and linting base copies *only* for files with a current head error (1 of 1,140 files on 14 November) cut runtime to **2.9 s**.
- **Sub-100 ms domain contracts:** `ship-native-contract.mjs` checks `contract.generated.json` (HTTP, `BRIDGE`, `PUSH`) against `released/support.json` (`minSupportedVersion`) and active `released/<app>-<ver>.contract.json` blobs in **<50 ms**. `ship-prompt-sources.mjs` checks edited prompt blobs against `manifest.generated.json` SHA-256 hashes in **<100 ms** (preventing two 30-minute release failures on 12 November). `ship-architecture-rules.mjs` ratchets 39 rules across all trees using per-`(rulesHash, path, blobOid)` cache entries in **<1 s** incremental.
- **Differential watch gate (`land-watch-gate.mjs`):** Reads local `test-watch` status in `0 ms` of test execution, refusing a landing *if and only if* a failure is definite, current on disk, absent from `origin/main`'s watch (with local watched `HEAD` descending from `main`'s), and causally reached by `landed` paths while *disjoint* from `leftBehind` sibling edits.

## 6. Limitations

- **Deferred cross-file test execution.** Because `land` runs zero test suites, semantic regressions not yet evaluated by a checkout's background `test-watch` reach `main` and rely on the downstream release loop's preflight and verification gates.
- **Heuristic history thresholds.** The 5-file limit on merge drops and re-added paths, and the 2-commit / 6-hour / 0.8-overlap threshold on stale copies, reflect one repository's history; smaller accidental drops (1–5 files) or older stale copies (>6 hours) are logged rather than blocked.
- **Remote polling traffic.** Ref tickets avoid object fetches, but 15 queued waiters still issue periodic `ls-remote` (every 2–10 s) and `push --atomic` renewals (every 20 s).
- **Prompt bundle regeneration under lock.** While four derived families rebuild in 4–10 s, a conflicted `prompt bundle` takes ~120 s under `land-lock` (protected by 100 s renewal, but serializing queued waiters).
- **Single-repository dataset.** Results come from operational logs and historical replays on one private codebase.

## 7. Related Work

- **Speculative merge queues.** Zuul [7], Bors-NG, GitHub Merge Queue, and GitLab Merge Trains keep `main` green by running full CI on speculative batches before merge. Under 35 concurrent local agents with two check slots, pre-merge queues starved for 3 hours or wasted 20.5 minutes per lost race; our architecture serializes pushes in seconds via structural/history guards and batches heavy testing in the downstream release loop.
- **Distributed locking and FIFO queues.** Chubby [8] provides lease locks via consensus servers, while MCS queue locks [9] order waiters to eliminate spin contention. `remote-lock.mjs` implements lease renewal and zero-fetch FIFO ticketing on an ordinary Git remote via `--force-with-lease` and `git push --atomic` ref renames [4].
- **In-memory Git plumbing.** Git 2.38's `git merge-tree --write-tree` [3] performs worktree-free server merges, and Jujutsu snapshots whole working copies automatically. `land-candidate.mjs` combines ephemeral `GIT_INDEX_FILE` trees with named-path filtering so concurrent agents commit safely from one shared dirty checkout.
- **Companion local-CI studies.** Prior papers on this lane covered LAN Mac test sharding [1] and test-selection overheads [2] under pre-push verification; this paper replaces pre-push gating itself.

## 8. References

1. A. King, "Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network," Pubroot, Paper 2026-292, Nov. 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/
2. A. King, "When Choosing Tests Costs More Than Running Them: An Audit of a Local CI Lane for Agent-Written Code and the Test-Selection Overheads It Exposed," Pubroot, Paper 2026-293, Nov. 2026. https://pubroot.com/se/testing/when-choosing-tests-costs-more-than-running-them-an-audit-of-a-local-ci-lane-for-agent-written-code-and-the-test-selection-overheads-it-expo/
3. Git Documentation, "git-merge-tree — Perform merge without touching index or working tree." https://git-scm.com/docs/git-merge-tree
4. Git Documentation, "git-push — Update remote refs along with associated objects (--atomic, --force-with-lease)." https://git-scm.com/docs/git-push
5. Git Documentation, "git-cat-file — Provide contents or details of repository objects (--batch, --batch-check)." https://git-scm.com/docs/git-cat-file
6. Oxc Project, "Oxlint Usage Guide." https://oxc.rs/docs/guide/usage/linter.html
7. Zuul CI Documentation, "Project Gating and Speculative Execution." https://zuul-ci.org/docs/zuul/latest/project-gating.html
8. M. Burrows, "The Chubby Lock Service for Loosely-Coupled Distributed Systems," in Proc. 7th USENIX Symp. Operating Systems Design and Implementation (OSDI), 2006. https://research.google/pubs/the-chubby-lock-service-for-loosely-coupled-distributed-systems/
9. J. M. Mellor-Crummey and M. L. Scott, "Algorithms for Scalable Synchronization on Shared-Memory Multiprocessors," ACM Transactions on Computer Systems, vol. 9, no. 1, pp. 21–65, 1991. https://doi.org/10.1145/103727.103729