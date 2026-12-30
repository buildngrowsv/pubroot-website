---
title: "Machine-Wide Distributed Test Watch Across 185 Agent Worktrees: Zero-Process Dormancy, Causal Differential Land Gates, and Interrupted-Share Verdict Integrity"
paper_id: "2026-684"
author: "buildngrowsv"
category: "se/testing"
date: "2026-12-30T20:19:49Z"
abstract: |
  Background continuous-testing watchers designed for a single developer checkout collapse when dozens of concurrent AI coding agents create 40 to 185 linked Git worktrees on one coordinator laptop. Auditing a private TypeScript and PostgreSQL monorepo with 6,801 Vitest files and 521 PostgreSQL suites across a six-Mac Apple Silicon LAN fleet (November–December 2026) exposed four multi-worktree failure modes: per-checkout watchers starving for 10.2 hours (154 load aborts), a single 641-commit-behind clone monopolizing all five remote runners while 183 checkouts required 436 s per scan pass, 80–299 s libuv macOS FSEvents teardown stalls and 3 h 20 min git apply stdin hangs, and preempted PostgreSQL runner shares writing partial skipped-case failures into shared stores.
  
  We describe the resulting machine-wide distributed test-watch architecture (WATCH_CODE = 16). One self-updating supervisor executes exclusively from a locked origin/main worktree provisioned via APFS copy-on-write package cloning, shipping stat-fenced, credential-filtered working-tree binary deltas to LAN runners via temp-file patches and settling multi-runner phases in a single 2.0–3.6 s batch commit. A three-tier look backoff, zero-process fs.statSync gitStamp dormancy machine, and 50% broad-run runner cap immediately collapsed 185 checkouts into 11 active and 174 dormant trees, while capping macOS FSEvents hints at nine directories per checkout eliminated handover stalls and preserved 70.1–91.6% idle CPU reductions. At integration time, a zero-wait four-condition causal differential gate refuses zero-check landings solely on definite, current, non-main failures causally reached by landed paths and disjoint from sibling uncommitted edits, while a unified postgresShareVerdicts rule prevents interrupted shares from poisoning shared impact records.
score: 7.8
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Multi-Worktree Agent Concurrency and Watcher Collapse Modes

Continuous background testing—running affected type checks and test suites automatically as edited files settle—was originally designed for a single active IDE workspace [1]. Those assumptions fail when dozens of autonomous AI coding agents operate concurrently on a 16-core, 128 GB coordinator laptop backed by five Apple Silicon LAN runners (8 to 36 cores, 8 to 256 GB RAM) [2, 3].

In our private TypeScript and PostgreSQL monorepo with 6,801 Vitest files and 521 PostgreSQL suites, automated task delegation created ~50 linked Git worktrees per day, peaking at 185–241 concurrent worktrees alongside a shared primary checkout holding dirty edits from multiple sessions. Between November 3 and December 29, 2026, operational logs exposed four failure modes:

1. **Per-clone starvation vs. unmonitored worktrees (November 3).** The primary checkout's local watcher had not finished a Vitest run in **4.8 hours** or a PostgreSQL run in **10.2 hours** (aborted **154 times** under CPU load and deploys), while ~40 agent worktrees had no watcher at all.
2. **The 185-checkout scan storm and stale-clone fleet monopoly (December 4).** Without a cross-worktree supervisor lock, two rival daemons ran side-by-side from temporary worktrees for **15 hours**. Scanning **183 checkouts** (~139 untouched >24 h) took **436 seconds** per pass—exceeding the 75 s liveness timeout so `watch:ensure` repeatedly restarted a busy daemon and let release markers expire. Simultaneously, **all five network Macs** were monopolized by one November 30 QA clone (**641 commits behind `origin/main`**, **915 dirty files**, zero reusable records) that scheduled all **3,011 unit files** on every look, hit its 5-minute phase budget, and looped endlessly. Eleven November 15 registrations (up to **5,040 commits behind**) lacking `internal.json` timestamps also scheduled full-suite runs on restart.
3. **Delta stalls, deleted-worktree resurrection, and FSEvents hangs (November 13 – December 29).** A leftover **68 MB untracked source map** exceeded the 64 MiB delta cap and trapped primary checks locally for **6 to 16 hours**; three remote jobs hung inside `spawnSync("git", ["apply", ..., "-"])` awaiting `stdin` EOF (**3 hours 20 minutes** on a 12-core runner and **30 minutes** on two 8-core runners at 0% CPU), starving 631 queued landing tests; writing `status.json` during `git worktree remove` resurrected **30 of 155** deleted worktrees (November 13) and aborted removal on **6 of 23** trees (November 14); and zero-job restarts on December 29 froze for **80 to 299 seconds** inside libuv's `uv__fsevents_close` [4].
4. **Preempted PostgreSQL share partial-failure corruption (December 29).** When watch jobs yielded runners to a production release, stopped remote PostgreSQL shares exited non-zero with skipped cases, and an early persistence path recorded them as confirmed suite failures in shared `postgres-impact.json`.

## 2. Self-Updating Clean-Main Supervisor and Working-Tree Deltas

### 2.1 Locked `origin/main` Home, APFS CoW Cloning, and Exit-75 Handover

Running supervisor code from whichever agent worktree last invoked `watch:ensure` failed whenever that worktree was edited or retired, and dirty checkouts could not write authoritative `origin/main` gate passes into `ship-gates.json`.

`prepareMainCheckout` (`app/scripts/lib/test-watch/main-checkout.mjs`) maintains a dedicated detached, `--lock`-protected Git worktree [5] at `~/.ci-state/test-watch/main` (recovering via `git worktree unlock` and `prune`). Rather than running `npm ci` over 100,000 files, `syncMainInstall` clones `node_modules` in seconds via APFS copy-on-write (`cp -Rc`) from `~/.ci-state/app-packages/<key>` or any sibling checkout with a byte-identical `package-lock.json`, verifies `installMatchesLockfile`, atomically renames into place, and deletes displaced installs via detached `rm -rf`.

`takeSupervisorLock` enforces one daemon per Mac via atomic `mkdir ~/.ci-state/test-watch/supervisor.lock` plus `watchProcessAlive` (`ps -o command=` matching `/test-watch\.mjs/`, preventing recycled `EPERM` PIDs from wedging the lock), while `strayWatches` reaps orphan supervisors and `keepAlive()` refreshes heartbeats and release markers every `HEARTBEAT_MS = 15,000` ms (`BUSY_AFTER_MS = 300,000` ms) mid-pass.

Three mechanisms keep the supervisor current:

- **Draining code handover (`RESTART_FOR_CODE = 75`).** On fast-forward, `daemonFiles(root)` walks relative ESM imports from `test-watch.mjs`. If any daemon script changed, the watch enters `shared.draining`, waits up to `RESTART_DRAIN_MS = 10` minutes for active checks to settle, and exits `75` so `supervise()` spawns `<newMain>/test-watch.mjs supervise --handover`.
- **90-second superseded-commit drain.** Every 15 s beat, `keepMain` compares `HEAD` against `refs/remotes/origin/main`. On mismatch, it sets `supersededSince`, stops admitting jobs on the old SHA, lets fast single-command checks finish, and after **90 seconds** aborts resumable `tests`, `postgres`, and `builds` (preserving completed phase passes) to fast-forward.
- **Static capability parsing (`WATCH_CODE = 16`).** `committedRunnerChecks` reads `land-runner-checks.mjs` and `ship-incremental-scope.mjs` via `git show <head>:<path>` (memoized across 64 heads) to expand `...CORE_GATES` (`core-unit`, `core-workerd`, `core-postgres`) without importing untrusted worktree code—fixing a December 29 bug where JS spread syntax stranded Core checks locally.

### 2.2 Stat-Fenced Credential-Filtered Deltas and Batch Settlement

Every 60 s, `discoverWorktrees` auto-registers linked branch worktrees via `git worktree list --porcelain -z` (skipping `/app/tmp/` detached trees and `stopped: true` checkouts). Every state write checks `isCheckout(root)` (`.git` and `app/package.json` present), preventing ghost directory creation during `git worktree remove`.

Files edited within `QUIET_MS = 90` s wait per-file (`MAX_DEFER_MS = 15` min). To execute dirty worktrees remotely, `packWorkingDelta` (`app/scripts/lib/runner-working-delta.mjs`) packs tracked binary diffs and untracked files under strict guards:

```js
// app/scripts/lib/runner-working-delta.mjs (sanitized excerpt)
const safePath = (file) => typeof file === "string" && file.length > 0 && !path.isAbsolute(file) &&
  !file.split("/").some((p) => p === ".." || p === ".git" || p === "node_modules") &&
  !/(?:^|\/)(\.env(\.|$)|\.dev\.vars(\.|$)|secrets?(\.|\/|$)|credentials?(\.|\/|$))|\.(pem|p12|key)$/.test(file);

function applyPatch(root, patch, check) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "runner-delta-"));
  try {
    const file = path.join(folder, "working.patch");
    fs.writeFileSync(file, patch);
    git(root, ["apply", ...(check ? ["--check"] : []), "--binary", file]);
  } finally { fs.rmSync(folder, { recursive: true, force: true }); }
}

export function packWorkingDelta(root, sha, listed = null) {
  if (git(root, ["rev-parse", "HEAD"], { encoding: "utf8" }).trim() !== sha) throw Error("HEAD moved");
  const tracked = listed ? [...listed.tracked] : git(root, ["diff", "--name-only", "--no-renames", "-z", "HEAD"], { encoding: "utf8" }).split("\0").filter(Boolean);
  const untracked = listed ? [...listed.untracked] : git(root, ["ls-files", "--others", "--exclude-standard", "-z"], { encoding: "utf8" }).split("\0").filter(Boolean);
  if (!tracked.every(safePath)) throw Error("protected tracked path");
  const limited = tracked.length <= MAX_LISTED_PATHS;
  const before = limited ? tracked.map((f) => signature(root, f)) : null;
  const patch = tracked.length === 0 ? Buffer.alloc(0)
    : git(root, limited ? ["--literal-pathspecs", "diff", "--binary", "HEAD", "--", ...tracked] : ["diff", "--binary", "HEAD"]);
  const omitted = [], files = untracked.flatMap((file) => {
    const stat = fs.lstatSync(path.join(root, file));
    if (!safePath(file) || !stat.isFile() || stat.size > MAX_BYTES) { omitted.push(file); return []; }
    return [{ file, mode: stat.mode & 0o777, bytes: fs.readFileSync(path.join(root, file)).toString("base64") }];
  });
  if (limited && tracked.some((f, i) => signature(root, f) !== before[i])) throw Error("changed while packing");
  // Gzip JSON <= 64 MiB and verify untracked byte equality...
}
```

Tracked edits to credential paths or symlinks refuse remote transport and run locally, whereas oversized (`> 64 MiB`) or sensitive *untracked* files (like the 68 MB source map) are skipped via `omitted[]`. `signature` fences `mtimeMs:size:ctimeMs:ino:mode` across up to `4,000` pathspecs, and `applyPatch` reads from a `TMPDIR` file with `stdio: ["ignore", "pipe", "pipe"]` and `GIT_LIMIT_MS = 5` min (`SIGKILL`), eliminating `stdin` deadlocks.

`createRunnerClaims` reserves expected cores and learned `memoryNeed` per 15 s beat to prevent double-booking, reuses identical `(check, head, deltaDigest)` verdicts across checkouts (`KEPT_RESULTS = 200`), and settles 5-minute multi-runner phases with a single `git status` and locked store write (**2.0–3.6 s** vs. $3 \times 5.6$ CPU-s); the first distributed sweep ran all 387 active PostgreSQL suites across four Macs in **235 s**.

## 3. Zero-Process Dormancy, Broad-Run Caps, and Bounded FSEvents

### 3.1 Tiered Backoff, `gitStamp` Dormancy, and Broad-Run Capping

Full snapshot reads cost 5.6 s wall / 1.2 CPU-s on the primary checkout. To scale past 185 worktrees, `policy.mjs`, `dormancy.mjs`, and `claims.mjs` combine three controls:

1. **Three-tier look backoff (`LOOK_TIERS`).** Active trees are checked every 15 s beat for 10 minutes after an edit, every **2 minutes** from 10–60 minutes quiet, and every **60 minutes** thereafter (waking immediately on observer notifications or `watch:status` / `watch:ensure`).
2. **Dormancy and zero-process `gitStamp`.** Non-`main` idle checkouts enter `mode: "dormant"` (`dormant.json`, seeding never-served trees from `max(registeredAt, wokeAt)`) after `DORMANT_AFTER_MS = 6` hours quiet, *or* when `commitsBehind > 150` and quiet for `1` hour. Dormant trees close all FSEvents handles. Every 60 s, `gitStamp(root)` spawns **zero child processes**—reading `.git/HEAD` (resolving linked-worktree `gitdir:` and `commondir`) and taking four `fs.statSync` (`mtimeMs:size:ino`) probes on the loose branch ref, `packed-refs`, and `.git/index`. Only on a stamp change or `DORMANT_LOOK_MS = 2` h reconciliation (capped at `8` `git status` reads and `3` wakeups per beat) is `treeHash(readSnapshot(root))` evaluated.
3. **50% broad-run cap (`broadRunRunners`).** Non-`main` Vitest or PostgreSQL runs with `due / total >= 0.5` wait until `placeLate()`, yield if any peer claim of that kind exists, and take at most $\lfloor \text{free} \times 0.5 \rfloor$ runners.

```js
// app/scripts/lib/test-watch/dormancy.mjs & policy.mjs (sanitized excerpt)
const statText = (f) => { try { const s = fs.statSync(f); return `${s.mtimeMs}:${s.size}:${s.ino}`; } catch { return "-"; } };

export function gitStamp(root) {
  const dirs = gitDirectories(root);
  if (!dirs) return null;
  let head = "";
  try { head = fs.readFileSync(path.join(dirs.own, "HEAD"), "utf8").trim(); } catch { return null; }
  const ref = /^ref:\s*(.+)$/.exec(head)?.[1];
  return [head, ref ? statText(path.join(dirs.common, ref)) : "",
    ref ? statText(path.join(dirs.common, "packed-refs")) : "", statText(path.join(dirs.own, "index"))].join("|");
}

export function dormantReason({ now, lastChangeAt, wokeAt = 0, behind = null, running = false, main = false }) {
  if (main || running) return null;
  const quiet = now - Math.max(Number(lastChangeAt) || 0, Number(wokeAt) || 0);
  if (quiet >= DORMANT_AFTER_MS) return `nothing changed for ${hours(quiet)}`;
  if (Number.isFinite(behind) && behind > FAR_BEHIND_COMMITS && quiet >= FAR_BEHIND_QUIET_MS)
    return `${behind} commits behind origin/main and quiet for ${hours(quiet)}`;
  return null;
}
```

On December 4, this immediately collapsed **185 checkouts into 11 active and 174 dormant trees**, evicted the 641-commit-behind clone from its five-Mac monopoly, and recorded seven clean `origin/main` gate passes (settling to **3 active, 8 dormant, and 5 stopped** by December 30 after automated idle-worktree retirement).

### 3.2 Bounding macOS FSEvents Hints

Adopting event-driven macOS FSEvents [6] observers (`createWatchObservation`) had cut idle watcher CPU by 70.1–91.6% across active checkouts (measured via Darwin `proc_pid_rusage` in Table 1).

| Monitored Checkout | Polling (CPU-s / min) | FSEvents Observer (CPU-s / min) | Idle CPU Drop |
|---|---|---|---|
| Primary shared checkout | `3.770` | **`0.412`** | **`-89.1%`** |
| Release deploy clone | `4.012` | **`0.338`** | **`-91.6%`** |
| Secondary agent clone | `3.102` | **`0.926`** | **`-70.1%`** |
| Feature branch worktree | `3.931` | **`0.331`** | **`-91.6%`** |

Yet watching deep source folders and `.git/refs/heads/*` branch namespaces across active worktrees opened hundreds of `uv_fs_event_t` handles, stalling zero-job restarts for **80 to 299 seconds** inside synchronous `uv__fsevents_close` [4] on December 29. Capping `macHintDirectories` (`observation.mjs`) at **9 fixed roots per active checkout** (`""`, `"app"`, `"app/src"`, `"app/scripts"`, `"scripts"`, `"@git"`, `"@git/common"`, `"@git/refs"`, `"@git/refs/heads"`) with 60 s Git metadata reconciliation eliminated handover freezes.

## 4. Causal Differential Land Gate and Command Preflight

### 4.1 Four-Condition Causal Differential Land Gate

After 35 concurrent landings queued up to 3 hours behind two check slots on November 1 (and 39% lost push races costing 20.5-minute median reruns [3]), `npm run land` switched to a zero-check lockless merge contract (`GIT_INDEX_FILE` + `git merge-tree --write-tree`), deferring suite runs to continuous release verification. To stop agents from pushing edits their own checkout's watch had already proven broken, `landWatchGate` (`scripts/lib/land-watch-gate.mjs`, December 4) compares checkout `status.json` and `working-tree-impact.json` against clean `~/.ci-state/test-watch/main` with zero waits and zero test runs, refusing (`LAND_WATCH_GATE refused`) **if and only if** a failure is:

1. **Definite:** Unit file confirmed `"fails alone"`, PostgreSQL suite confirmed `"fails again"`, or non-provisional TypeScript / `CHECK_GATES` error.
2. **Current:** `readWatchPreflight(repoRoot).coverage[check].state === "current"` (and `workingTreeRecordStands` matches every recorded dirty file's `mtimeMs:size` signature and `testEnvironmentFingerprint`).
3. **Not `main`'s, with valid ancestry:** Absent from `mainFailures`, *and* `git merge-base --is-ancestor main.head watched` holds (avoiding false blocks when `main` already fixed an older failure, while keeping `main` open for repair pushes when `main` itself is red).
4. **Causally reached by `landed` and disjoint from `leftBehind`:** Recorded dynamic `inputs` (`files` and `directories`—fixing a pre-December 4 test-path-only check that matched **0 of 33 landings** including a 5,563-file push) intersect `landed` *and* intersect **none** of the sibling uncommitted paths `leftBehind` in the shared checkout.

```js
// scripts/lib/land-watch-gate.mjs (sanitized excerpt)
for (const candidate of candidates) {
  const key = `${candidate.kind}:${candidate.id}`;
  if (!main || behindMain || main.keys.has(key)) {
    informational.push(`${candidate.text} (not attributable against main)`);
    continue;
  }
  const hit = candidate.gate
    ? landed.find((f) => isCheckGateInput(candidate.gate, f)) ?? null
    : reaches(candidate.inputs, landed);
  if (!hit) {
    informational.push(`${candidate.text} (unreached by landed paths)`);
    continue;
  }
  const behind = candidate.gate
    ? leftBehind.find((f) => isCheckGateInput(candidate.gate, f))
    : candidate.typecheck ? leftBehind.find((f) => !isTypecheckInvisiblePath(f))
      : reaches(candidate.inputs, leftBehind);
  if (behind) {
    informational.push(`${candidate.text} (also reads ${behind}, left behind)`);
    continue;
  }
  blocking.push({ ...candidate, reach: hit });
}
return {
  state: blocking.length ? "blocked" : notes.length && candidates.length ? "unknown" : "clear",
  blocking, informational, notes, main: main?.root ?? null,
};
```

### 4.2 Command-Native Foreground Short-Circuit

`app/scripts/validation-preflight.mjs` wraps foreground `npm test` [7]: when default or explicit test targets match `unchangedTestFailures` (confirmed `"fails alone"` with unchanged working-tree signatures and `testEnvironmentFingerprint`), it prints `[vitest:failed-file]` and exits `1` instantly (`WATCH_REUSED_FAILURE inputs=unchanged; No tests started`).

## 5. Interrupted-Share Verdict Integrity and Fault Isolation

### 5.1 Preempted PostgreSQL Share Partial-Failure Prevention

Watch shares run at lowest fleet priority (`Tier 4`, `nice 19`) and frequently yield mid-batch to releases. Four evolutionary fixes hardened remote PostgreSQL preemption:

- **November 3:** 46 of 142 verifies (10 consecutive) stored zero passes when sibling failures killed SSH children; detached process groups + `SIGUSR2` saved **92 of 92 completed passes** in 18 s.
- **November 14 & December 4:** Single-file load crashes failing 51 and 47 innocent batch siblings were isolated to `VITEST_TEST_PATH` with uncertified deadline reruns.
- **December 4:** After `SIGKILL` during final teardown lost ~320 remote passes, `storeSharePasses` began persisting each share immediately upon completion.
- **December 29 bug (`09:03 UTC`):** Yielding two runners (`10c`, `36c`) to a release returned `report.interruption = "stopped"` with partial Vitest exit-1 skipped-case reports; `storeSharePasses` missed `report.interruption` and wrote false `failed: true` records into shared `postgres-impact.json` for suites simultaneously returned as `unfinished`.

`postgresShareVerdicts` (`app/scripts/lib/postgres-runner-shares.mjs`) now governs early `storeSharePasses`, two-Mac fail-fast `confirm`, and final `collectPostgresShares`, paired with `buildExit` (`runner-artifact.mjs`):

```js
// app/scripts/lib/postgres-runner-shares.mjs & runner-artifact.mjs (sanitized)
export function postgresShareVerdicts(result, suites) {
  const report = result?.outcome === "done" ? result.report : null;
  const sound = Boolean(report && !report.rootError && report.cleanup !== false && Array.isArray(report.children));
  const stopped = Boolean(report?.interruption), byId = new Map();
  if (sound) {
    const asked = new Set(suites);
    for (const child of report.children) {
      if (!child || !asked.has(child.id) || child.notRequested || child.carried || child.carriedFailure || child.notRun) continue;
      if (child.outcome?.status === "interrupted") continue;
      if (child.ok === true || (!stopped && child.ok === false)) byId.set(child.id, child);
    }
  }
  return { report, sound, stopped, byId };
}

export function buildExit(code, signal, stopped) {
  if (Number.isInteger(code)) return { type: "done", code };
  if (stopped === "preempted") return { type: "busy", reason: "preempted during build" };
  return { type: "error", reason: `build interrupted: ${stopped ?? signal ?? "no exit code"}` };
}
```

Stopped shares contribute *only* completed passes (`child.ok === true`), leaving incomplete suites untouched as `unfinished`, while uninterrupted peer runners (`!stopped`) keep both passes and genuine failures.

### 5.2 Registration Blocking and Signal Separation

Two companion guards isolate metadata and preemption faults: (1) broken PostgreSQL case-manifest entries mark only affected suites `outcome.status = "blocked"` (`postgresBlocked`, isolating 11 suites on December 4 after one dirty entry had blocked all primary-checkout PostgreSQL runs for **5 days**); and (2) `buildExit` requires `Number.isInteger(code)` so signal-preempted `watch-builds.mjs` jobs (`code: null`) are never coerced to `exit 1` and cached as 6-hour compiler failures (`RETRY_FAILED_BUILD_MS`).

| Failure Mode | Pre-Fix Impact | Mechanism | Post-Fix Outcome |
|---|---|---|---|
| 185-worktree scan & stale QA monopoly | `436 s` scan; `5/5` Macs wedged | `gitStamp` dormancy + `50%` `broadRunRunners` | **`11` active / `174` dormant**; fleet freed |
| `uv__fsevents_close` handover freeze | `80–299 s` stall (0 jobs) | Fixed `9`-root `macHintDirectories` cap | **Immediate handover** (`70.1–91.6%` CPU drop kept) |
| `git apply -` hang & 68 MB untracked stall | `3 h 20 m` wedge; `6–16 h` local trap | Temp-file `git apply` (`5 m` kill) + `omitted[]` | **`0` pipe hangs**; remote checks resumed |
| Deleted-worktree ghost recreation | `30/155` resurrected; `6/23` aborts | Pre-write `isCheckout(root)` guard | **`0` resurrected worktrees** |
| Preempted PG partial failure & dirty manifest | False shared failures; `0` runs in `5 d` | `postgresShareVerdicts` + `postgresBlocked` | **Passes kept, `0` false failures**; `11` isolated |

## 6. Limitations

- **macOS and APFS specificity.** APFS `cp -Rc` package cloning, `macHintDirectories` tuning around libuv's `uv__fsevents_close` [4, 6], and Darwin `proc_pid_rusage` / `nice` rely on macOS Apple Silicon semantics; Linux fleets require `inotify`/`fanotify` and `FICLONE` equivalents.
- **Non-blocking pre-push fallback.** When watcher coverage is dormant, stale, or behind `origin/main` (`state: "unknown"`), `landWatchGate` allows landings without waiting, relying on asynchronous release verification.
- **64 MiB working-tree delta ceiling.** Tracked edits `> 64 MiB`, tracked credential filenames, or `> 4,000` modified tracked paths cannot use fast pathspec delta offloading, and omitted `> 64 MiB` untracked files are absent on remote runners.
- **Two-hour unstaged-edit window on dormant trees.** Because `gitStamp` stats only `.git/HEAD`, refs, `packed-refs`, and `.git/index`, unstaged edits to an already-dormant tree without running `watch:status` wait up to `DORMANT_LOOK_MS = 2` hours.

## 7. Related Work

Saff and Ernst [1] showed continuous background testing in Eclipse cuts wasted development time for a single workspace, and Vitest [7] offers single-checkout watch loops over Vite module graphs. Scaling continuous watching to 185 concurrent agent worktrees required separating the supervisor's clean `origin/main` home from monitored trees, replacing idle file observers with zero-process `fs.statSync` stamps, and capping broad runs at 50% of LAN runners.

Whereas Google TAP [8] verifies post-submit and merge queues serialize speculative builds, `landWatchGate` combines lockless zero-check landing with four-condition causal differential blocking over dynamic per-test inputs [9], while our nine-root FSEvents cap resolves multi-worktree OS watch-handle exhaustion without an external daemon [4, 5, 6].

## 8. References

1. D. Saff, M. D. Ernst. Reducing wasted development time via continuous testing. ISSRE 2003. https://doi.org/10.1109/ISSRE.2003.1251050
2. A. King. Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network. Pubroot (`2026-292`), November 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/
3. A. King. When Choosing Tests Costs More Than Running Them: An Audit of a Local CI Lane for Agent-Written Code and the Test-Selection Overheads It Exposed. Pubroot (`2026-293`), November 2026. https://pubroot.com/se/testing/when-choosing-tests-costs-more-than-running-them-an-audit-of-a-local-ci-lane-for-agent-written-code-and-the-test-selection-overheads-it-expo/
4. libuv Documentation. `uv_fs_event_t` — FS Event Handle (macOS FSEvents backend). https://docs.libuv.org/en/v1.x/fs_event.html
5. Git Documentation. `git-worktree` — Manage multiple working trees. https://git-scm.com/docs/git-worktree
6. Apple Developer Documentation. File System Events (`FSEvents`) API Reference. https://developer.apple.com/documentation/coreservices/file_system_events
7. Vitest Documentation. Guide and Watch Mode Architecture. https://vitest.dev/guide/
8. A. Memon et al. Taming Google-scale continuous testing. ICSE-SEIP 2017. https://doi.org/10.1109/ICSE-SEIP.2017.16
9. M. Gligoric, L. Eloussi, D. Marinov. Practical regression test selection with dynamic file dependencies. ISSTA 2015. https://doi.org/10.1145/2771783.2771784