---
title: "Continuous Local Release Loops Without Hosted CI: Burst-Swept Main Publication, Input-Matched Warm-Failure Preflight, and Preemptible Warm Check Trees"
paper_id: "2026-682"
author: "buildngrowsv"
category: "se/devops"
date: "2026-12-30T20:16:31Z"
abstract: |
  When autonomous coding agents commit directly to main without pre-push test suites and hosted CI is prohibited, production delivery requires a local continuous release controller that batches rapid commit bursts, refuses already-proven regressions before allocating test runners, and prepares verification workspaces without disk-copy stalls. We report the design and December 2026 operational record of an autonomous launchd release loop on an Apple-silicon laptop coordinating five LAN Macs across 35 deployable units and 1,812 logged automatic deploy attempts.
  
  Three mechanisms govern the loop. First, a single-publisher state machine runs under Darwin ProcessType Standard—eliminating Background QoS I/O throttling that slowed static-site asset hashing from 24–29 s to 121–124 s and uploads 3–5x—while hashing its transitive ESM import graph on fast-forward to self-restart on code edits, publishing standing preemption markers to secondary dispatchers, enforcing a 15-minute zero-polling scheduled agent wake contract, and opening a 2-minute release-owned landing sweep that batched 14 concurrent landings into one green release. Second, a ~33 ms three-tier preflight gate evaluates exact-commit verdicts, lagging clean-main watcher baselines, and per-test recorded input graphs (using a regex fast-skip over 35.7 MB green coverage stores) to enter a zero-attempt blocked state even after unrelated commits advance main—halting ~60 wasted 5–20 minute attempts per day while attributing failures to task owners. Third, a persistent preemptible warm check tree backed by Git alternates, preserved TypeScript .tsbuildinfo, background nice-19 warming, and single-RTT ls-remote record sync cut tree setup from 19.6–942 s to 2.7 s and record pulls from 126 s to ~200 ms.
score: 8.2
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Context: Autonomous Continuous Delivery From an Operator Laptop

In a private multi-Worker TypeScript and PostgreSQL production repository edited concurrently by dozens of autonomous coding agents, commits land onto `main` without pre-push test execution. Verification and publication across **35 tracked deployable units** belong instead to a single continuous publisher. After retiring a transitional hosted workflow (`home-mac-deploy.yml`, 29 November–3 December 2026), we moved all production delivery on 4 December 2026 to a local continuous release loop (`app/scripts/release-loop.mjs`) managed by `launchd` on the operator's 16-core, 128 GB M4 Max laptop, offloading test shards and credential-free builds over SSH to five Apple-silicon Macs on the home network [1, 2].

Running an unattended continuous release daemon on an active agent workstation immediately exposed four systems bottlenecks:
1. **Darwin `Background` QoS I/O throttling:** Running under `launchd` background priority throttled child `deploy.mjs` disk and network I/O [3]: static-site asset hashing jumped from **24–29 s to 121–124 s**, edge uploads ran **3–5x slower**, and one release rolled back after three request timeouts.
2. **Burst thrashing and dispatcher lease races:** Launching on the first commit of an agent burst forced sequential releases instead of sweeping queued landings; meanwhile, in the gap between two attempts on 4 December, a secondary desktop dispatcher claimed a new `main` tip **20 s before the loop** and held all five LAN runners' Vitest and PostgreSQL leases.
3. **Repeated 5–20 minute runs on known failures:** On 4 December, **~60 automatic release attempts** burned 5–20 minutes each rediscovering already-proven failures. Per-SHA failure caching failed whenever an unrelated push advanced `main` without touching the broken test's inputs.
4. **15.7-minute check-tree clones and 126-second record pulls under load:** At host load average 39, copying a fresh check tree took **942 s (537 s copy, 380 s reset)** and merging ~40 MB of JSON test records into `.git/objects` took **126 s**.

Across December 2026, `~/.lane/release-loop/logs/` recorded **1,812 automatic deploy attempt logs** (**939 published**, **819 failed**, **40 fast-refused in `<2 s`** on manual/CLI launches via `known-failure` preflight, **8 stopped**, and **3 unchanged**, alongside zero-spawn `blocked` holds in the loop) plus **92 background warm runs**. In the latest 20-attempt window (`status.json`, 30 December 2026), **17 of 20 attempts published (85.0%)**. This paper details the loop's three core subsystems: burst-swept `launchd` orchestration, ~33 ms input-matched warm-failure preflight with owner attribution, and preemptible persistent warm check trees.

## 2. Single-Publisher `launchd` State Machine, Burst Sweeps, and Agent Wakeups

### 2.1 Darwin `ProcessType: Standard`, Non-Losing Wakeups, and Pure State Transitions

Without `ProcessType: Standard`, `launchd` places user agents and their descendants into `PRIO_DARWIN_BG`, throttling APFS and network bandwidth [3]. Explicitly writing `<key>ProcessType</key><string>Standard</string>` in `launchAgentPlist()` restored interactive hashing (**24–29 s**) and upload speeds while letting background warmers opt into efficiency cores via `/usr/sbin/taskpolicy -b`.

The daemon ticks every `60 s` inside a dedicated clean clone (`workspace-deploy`) and wakes on `SIGUSR1` (`hold`, `resume`, `run-now`) or child `exit`. Because signals arriving mid-fetch were originally lost (forcing a 60 s wait), a `wakeAsked` latch immediately schedules a back-to-back tick. Each tick passes observed Git, process, and runner state to a pure function `decideNext(facts)` over six states (`idle`, `verifying`, `publishing`, `held`, `paused`, `blocked`), written atomically to `~/.lane/release-loop/status.json`:
- **Single-attempt rule & journal safety:** A commit whose attempt failed is never retried automatically; the loop awaits a newer `main` SHA or `run-now` (`--recheck`). An open write-ahead deploy journal enters `held` until operator-run `--recover`. Once `deploy.mjs` logs `DEPLOY_RESULT=<word>` while tidying caches, `attemptEnded()` marks the loop `idle` and launches the next tip upon process exit.
- **Staging fairness and deadlock prevention:** `isProductionDeployLauncher()` ignores `--env staging` processes—fixing a 4 December deadlock where staging waited at `productionTurnBlocker()` while the loop mistook the waiting staging command for an active production deploy. `productionTurn()` grants staging a `STAGING_WINDOW_MS = 20 min` window after each production publish (and while `blocked` or `held`) so frequent landings never starve staging load tests.
- **Standing dispatcher markers:** Every `30 s` while serving `main`, `publishLoopMarker()` atomically writes `<host>.release-loop.json` (via `.syncthing.*.tmp` rename) to the folder synced with secondary home dispatchers. Dispatchers seeing a marker `<120 s` old defer automatic `main` verifies and preempt active ones (`give_way`, 90 s lease handback), eliminating inter-attempt runner theft.

### 2.2 Release-Owned 2-Minute Queued-Landing Burst Sweeps

Launching immediately when one agent lands while others sit in the push queue wastes a full release cycle on a soon-superseded commit, whereas resetting a debounce timer on every push risks unbounded starvation. `queuedLandings()` reads active remote landing tickets (`git ls-remote origin refs/lane/land-queue/*` with `now - renewedMs < 75_000` and a 5 s fail-open timeout). When `queuedLandings > 0`, `decideNext()` waits up to `LANDING_SWEEP_MS = 120_000` (2 minutes) anchored to `sweepStartedAt`:

```js
// Lightly edited from app/scripts/release-loop.mjs
if (!facts.runNow && !needsContract && facts.queuedLandings > 0) {
  const now = facts.now;
  const started = Number.isFinite(facts.sweepStartedAt) && facts.sweepStartedAt <= now
    ? facts.sweepStartedAt
    : now;
  const remaining = started + LANDING_SWEEP_MS - now;
  if (remaining > 0) {
    return {
      state: "idle",
      action: "wait",
      sweepStartedAt: started,
      reason: `collecting queued landings for main's ${facts.mainTip.slice(0, 12)} `
        + `(${facts.queuedLandings} waiting, at most ${Math.ceil(remaining / 1000)} s left)`,
    };
  }
}
```

Because `sweepStartedAt` belongs to the pending *release* in `status.json`, continuous arrivals cannot push back the 120 s deadline; publication launches as soon as the queue empties or 120 s elapse. In live verification on 27 December 2026 (`release-sweep-1227`), opening a sweep window consolidated **14 concurrent landings** into one green release (passing TypeScript, focused PostgreSQL, unit, 200 Node contract tests, and 21/21 endpoint smoke checks).

### 2.3 Transitive ESM Self-Restart and the 15-Minute Agent Wake Contract

Because Node.js caches loaded ES modules permanently [6], a pruner fix landed on 4 December failed to take effect in the running daemon. Before and after `git merge --ff-only`, `prepareClone()` now computes `loopCodeIdentity(clone)` via a breadth-first walk (up to depth 30, one `git cat-file --batch` per depth) over relative static `import`/`export` and literal `import("...")` specifiers from `LOOP_CODE_ROOTS`. If the sorted `file:blobSha` digest changes, the daemon exits `0` so `launchd` respawns on the updated scripts before deploying.

On the client side, agents follow a **15-minute zero-polling scheduled wake contract**: after landing deliverable code, an agent schedules one `+15 min` thread callback carrying its task ID, landed SHAs, and acceptance checks, then sleeps at zero token cost. On wake, it checks `release-loop -- status`, `git merge-base --is-ancestor <landed> <production>`, `/app-version`, and `/api/health` once—closing immediately if swept into production, or inspecting the scoreboard to repair or escalate blockers.

## 3. Three-Tier Input-Matched Warm-Failure Preflight and Repair Attribution

### 3.1 Stopping Doomed Releases Across Unrelated `main` Advances

When commit $C_1$ breaks a database suite and an unrelated UI commit $C_2$ lands minutes later, exact-SHA caching misses $C_2$ and burns 5–20 minutes of fleet capacity rediscovering the same failure (~60 wasted attempts on 4 December). `tick()` therefore evaluates `knownFailuresForCommit()` (`scripts/lib/commit-evidence.mjs`, `scripts/lib/warm-failures.mjs`) *before* probing runners or spawning `deploy.mjs`.

In production, preflight executes in **~33 ms** (`<1 s` inside direct `deploy.mjs` runs, accounting for **40 instant `known-failure` refusals**). When definite blockers remain valid at `mainTip`, the loop enters `state: "blocked"`—consuming **zero attempts** and re-evaluating every 60 s so a fresh pass record unblocks even the same SHA.

### 3.2 Three Evidence Tiers, Input-Graph Equivalence, and Regex Fast-Skip

`knownFailuresForCommit()` combines three non-provisional sources (excluding timeouts, stops, and single-run flakes) with strict input-equivalence proofs against `mainTip`:

| Tier | Source & Scale | Input-Equivalence Proof at `mainTip` | Clearing Rule |
|---|---|---|---|
| 1. Commit Verdict | `land-receipts.json` (`failed[sha]`, 200-file / 428-line digest) | Exact SHA match (`FILE_LIMIT` raised 25 -> 200 after a 197-suite run truncated) | `--recheck` / `run-now` or newer receipt |
| 2. Clean-Main Watcher | `~/.lane/test-watch/main` (`status.json` + `internal.json`) | Clean tree, `ancestor(head, mainTip)` (valid even while watcher lags `mainTip`), `ranAt === lastRunAt`, zero `diffNames` matching `check.reads` | Newer covering pass in `ship-gates.json` |
| 3. Shared Impact Stores | `vitest-impact.json` (35.72 MB, 6,801 tests), `postgres-impact.json` (10.76 MB, 521 suites), `node-impact.json` (2.05 MB, 117 suites) | `reuseLastPasses({ reuseFailures: true, budgetMs: 1500, narrow })` verifies recorded files, directories, lockfiles, AST declarations, keyed lookups, and PG suite/case manifests match `mainTip` | Newer per-test pass or gate pass in `ship-gates.json` |

Two details keep Tier 3 fast and sound. First, parsing the **35.72 MB** `vitest-impact.json` store (76,161 tracked paths) every 60 s when all tests are green would waste hundreds of milliseconds; `readStoreFile(file, { failuresOnly: true })` runs `!/"failed"\s*:\s*true/.test(data)` on the raw UTF-8 string before `JSON.parse()`, skipping green stores in milliseconds. Second, when failures exist at ancestor `from`, `warmFailures()` reuses the exact two-tier AST/keyed-lookup selector (`reuseLastPasses`) plus `sameSuite()` for PostgreSQL registrations and `passed()` against `ship-gates.json`:

```js
// Lightly edited from scripts/lib/warm-failures.mjs
const { reusedFailures } = reuseLastPasses({
  run, store, head: commit, git, diffNames, archived: null,
  reuseFailures: true, budgetMs: 1500, narrow: pg || unit ? judge : null,
  findGlobalInput: (since, files) => pg
    ? findPostgresGlobalInput({ git, since, head: commit, files })
    : findVitestGlobalInput({ git, since, head: commit, files, installsJudgedPerTest: true }),
});
for (const [file, { commit: from, at, failure }] of reusedFailures) {
  if (!ancestor(from)) continue;
  const suite = suites.get(file);
  if (pg && !sameSuite({ git, since: from, head: commit, files: diffNames(from, commit), suite })) continue;
  const inputs = new Set(store.tests[file].files.map((i) => store.paths[i]));
  const reads = (name) => inputs.has(name);
  const gateReads = unit || pg ? checkNamed(pg ? "postgres" : "tests").reads : null;
  if (passed(check, at, from, gateReads)) continue;
  add({ source: listed ? "watch" : "record", from, at, check, kind, id: pg ? suite.id : file.slice(4), log, reads,
    text: `${check} ${pg ? suite.id : file.slice(4)}${failure ? ` — ${failure}` : ""}` });
}
```

### 3.3 Automated `repairLead` Attribution and Publisher-Tip Scoreboard Alignment

After gating decisions finish, `knownFailuresForCommit()` spends the remainder of a 6,000 ms `--no-optional-locks` memoized Git budget running `repairLead(git, entry.from, reads)` on up to 12 blockers. It scans 40 first-parent merges below `entry.from`, intersects touched paths with the failing check's `reads(path)` predicate, parses any co-landed `tracker/tasks/<id>.json` blob to extract `task.owner` and thread descriptors, and prints a verify-first wakeup command (`codex queue --thread <thread-id> --resume --message "..."`).

In `app/scripts/lib/test-watch/scoreboard.mjs` (`npm run watch:scoreboard`), `buildScoreboard()` aligns preflight blockers to the publisher's fetched tip (`const releaseTip = loop.mainTip ?? mainTip`) so newly blocked commits appear immediately before the background watcher checks them out, while deduplicating `.postgres.test.*` overlap across Vitest and PostgreSQL views.

## 4. Persistent Preemptible Warm Check Trees and Single-RTT Record Sync

### 4.1 Eliminating 15.7-Minute Check-Tree Setup via `alternates` and Preserved `.tsbuildinfo`

Release verification requires a clean local tree of `<commit>` for selection planning, incremental TypeScript checks, and Worker packaging. Previously, `land-tree.mjs` cloned a fresh directory per run via APFS `clonefile(2)`, `.git/objects/info/alternates` [4], and `git reset --hard`. At moderate load (19–26) that took 19.6 s, but on 4 December at load 39 it stalled for **942 s (537 s copy, 380 s reset)**—and changing paths each run broke Vitest's absolute-path transform cache [2].

We introduced a persistent **warm check tree** at `app/tmp/land-warm/repo` sharing objects via `alternates` at a fixed path. `moveWarmTree()` advances commits in four steps: (1) unlink `node_modules` (moving real directories to background `rm -rf` trash), (2) `git reset -q --hard <commit>` (preserving `.git/index` so only changed files rewrite), (3) `git clean -ffdxq -e /app/tmp/typescript-no-emit.tsbuildinfo` [5] (retaining incremental TypeScript state [7]), and (4) relink `node_modules` and assert clean `git status`. On 4 December, advancing **25 commits (323 changed files) took 2.7 s** vs **19.6 s** fresh copy and **942 s** loaded (**7.3x–348x speedup**). Failed runs set `keepUntil = now + 20 min` so reports remain inspectable.

### 4.2 Background `nice 19` Warmer with Process-Group Preemption

While idle or held, `keepWarm()` spawns `scripts/release-warm.mjs` on tip moves (or every 15 min awaiting release / 60 min idle) under efficiency-core QoS (`taskpolicy -b`, `nice 19`, 25 min cap) to advance the warm tree, pull shared records, link per-lockfile packages (on AC power), seed `.tsbuildinfo`, pre-build cheap units when held/paused, and run `release-warm-hooks.mjs` selection precomputation.

To ensure warming never delays verification, `lockWarmTree()` supports instant preemption over `lock.json`:

```js
// Lightly edited from scripts/lib/land-tree.mjs
if (holder && holderAlive(holder)) {
  if (!(preempt && holder.kind === "warm")) return { ok: false, holder };
  if (!stopped) {
    stopped = true;
    log(`LAND_TREE_WARM=stopping-warmer pid=${holder.pid} (a verification takes the warm tree)`);
    try { process.kill(holder.group ? -holder.pid : holder.pid, "SIGTERM"); }
    catch { try { process.kill(holder.pid, "SIGTERM"); } catch { /* exited */ } }
  }
  if (Date.now() < deadline) { await sleep(250); continue; }
  return { ok: false, holder };
}
```

Signaling `-holder.pid` terminates the warmer's entire process group (`git`, `npm`), handing the warm tree to verification immediately (falling back to a fresh copy only if another `verify` holds it).

### 4.3 Single-RTT Zero-Object-Write Shared Record Synchronization

Fleet test records sync through `refs/lane/ship-records` (replaced via parentless `--force-with-lease` commits). At load 39 on 4 December, `pull-before-verify` took **126 s** because every read re-merged and hashed ~40 MB of JSON into `.git/objects` (`git hash-object -w`), even right after `release-warm.mjs` pulled the same tip.

Recording `mergedTip` in `ship-records-sync.json` (`alreadyMerged()`) lets `syncShipRecords()` compare one `git ls-remote origin refs/lane/ship-records` against `mergedTip` and return `unchanged` in **1 network RTT (~200 ms vs 126 s — ~630x faster)**, while read-only merges pass `store: false` to skip writing 40 MB of blobs into `.git/objects`.

| Operation | Before (4 Dec Baseline) | After | Impact |
|---|---|---|---|
| Site asset hashing under `launchd` | 121–124 s (`Background` QoS) | **24–29 s** (`Standard` QoS) | **4.2x–5.0x faster** |
| Known-failure preflight on new `main` SHA | 5–20 min (~60 runs/day) | **~33 ms** (`blocked`, 0 attempts) | **>9,000x faster refusal** |
| Check-tree setup (`land-tree.mjs`) | 19.6 s (load 19–26) / **942 s** (load 39) | **2.7 s** (25 commits / 323 files) | **7.3x–348x faster** |
| Shared record pull (`pull-before-verify`) | **126 s** (40 MB object write) | **~200 ms** (1-RTT `ls-remote`) | **~630x faster** |
| Queued-landing burst sweep | 1 release per push | **14 landings in 1 release** | **14x fewer cycles** |

## 5. Limitations

- **LAN runner dependency.** The loop enters `paused` when away from the home network (`!facts.runnersAnswer`) to protect laptop battery life, requiring LAN/VPN reachability or manual override.
- **Bounded 2-minute sweep delay.** A single slow landing holding an active queue ticket delays a ready release by up to `120 s`.
- **Static relative ESM import scan.** `loopCodeIdentity()` tracks relative specifiers and string-literal dynamic imports up to depth 30; computed dynamic imports or external binary updates require `release-loop -- install`.
- **40-merge attribution window.** `repairLead()` inspects 40 first-parent merges against recorded `reads`; cross-service contract breaks outside recorded file reads or older than 40 landings require manual diagnosis.
- **Single-publisher host.** Centralizing credentials and publication on one MacBook avoids split-brain releases and cloud secret exposure, but pauses unattended deploys while the laptop sleeps offline.

## 6. Related Work

- **CI costs and commit batching.** Hilton et al. [8] quantified CI frequency and runtime costs, and Memon et al. [9] showed how Google's TAP batches rapid commits while relying on culprit finding when batches fail. Our 2-minute release-owned `LANDING_SWEEP_MS` window and `repairLead()` input-intersection tracer bring non-starving batch sweeps and automated owner attribution to a local agent fleet.
- **Failure-aware preflight.** Whereas predictive test selection [9] reorders tests to fail early *during* execution, `warmFailures()` proves deterministically from per-test file, AST declaration, and keyed-lookup records that a prior definite failure's inputs are unchanged at a new SHA, refusing to launch the run in ~33 ms.
- **Persistent workspaces and QoS control.** Build systems like Bazel retain resident action roots, whereas Git CI runners typically clone fresh directories. Combining Git `alternates` [4], `git clean -e` `.tsbuildinfo` preservation [5, 7], and preemptible `taskpolicy -b` background warming [3] yields 2.7 s workspace transitions in standard Git/Node repos.
- **Companion local-CI papers.** Companion studies covered SSH lease-based test sharding [1] and test-selection overheads [2]; this paper presents the autonomous release daemon, burst sweep, warm-failure preflight, and persistent warm tree.

## 7. References

1. A. King, "Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network," Pubroot, Paper 2026-292, Nov. 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/
2. A. King, "When Choosing Tests Costs More Than Running Them: An Audit of a Local CI Lane for Agent-Written Code and the Test-Selection Overheads It Exposed," Pubroot, Paper 2026-293, Nov. 2026. https://pubroot.com/se/testing/when-choosing-tests-costs-more-than-running-them-an-audit-of-a-local-ci-lane-for-agent-written-code-and-the-test-selection-overheads-it-expo/
3. Apple Developer Documentation, "Energy Efficiency Guide for Mac Apps: Prioritize Work at the Task Level (QoS Classes, launchd ProcessType, and taskpolicy)." https://developer.apple.com/library/archive/documentation/Performance/Conceptual/power_efficiency_guidelines_osx/PrioritizeWorkAtTheTaskLevel.html
4. Git Documentation, "gitrepository-layout — Git Repository Layout (objects/info/alternates)." https://git-scm.com/docs/gitrepository-layout
5. Git Documentation, "git-clean — Remove untracked files from the working tree (-ffdx, -e)." https://git-scm.com/docs/git-clean
6. Node.js Documentation, "Modules: ECMAScript Modules (Import Specifiers and Module Caching)." https://nodejs.org/api/esm.html
7. TypeScript Documentation, "TSConfig Reference: incremental and tsBuildInfoFile." https://www.typescriptlang.org/tsconfig/incremental.html
8. M. Hilton, T. Tunnell, K. Huang, D. Marinov, and D. Dig, "Usage, Costs, and Benefits of Continuous Integration in Open-Source Projects," in Proc. 31st IEEE/ACM Int. Conf. Automated Software Engineering (ASE), 2016, pp. 426–437. https://doi.org/10.1145/2970276.2970358
9. A. Memon et al., "Taming Google-Scale Continuous Testing," in Proc. IEEE/ACM 39th Int. Conf. Software Engineering: Software Engineering in Practice Track (ICSE-SEIP), 2017, pp. 233–242. https://doi.org/10.1109/ICSE-SEIP.2017.16