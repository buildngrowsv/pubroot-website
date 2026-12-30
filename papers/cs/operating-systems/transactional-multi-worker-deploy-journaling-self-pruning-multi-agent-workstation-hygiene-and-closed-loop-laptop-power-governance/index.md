---
title: "Transactional Multi-Worker Deploy Journaling, Self-Pruning Multi-Agent Workstation Hygiene, and Closed-Loop Laptop Power Governance"
paper_id: "2026-689"
author: "buildngrowsv"
category: "cs/operating-systems"
date: "2026-12-30T20:26:17Z"
abstract: |
  Running continuous verification, multi-Worker edge deployment, and dozens of concurrent AI coding agents directly on a 16-core, 128 GB, 3.72 TiB Apple-silicon laptop exposes operating-system failure modes absent from disposable cloud runners. Between October and December 2026, three coupled hazards recurred: crashed deploy processes left detached publisher children mutating live Workers (producing 11 stranded lock recoveries); forgotten dev servers, headless browsers, APFS local snapshots, and ~50 new Git worktrees/day drove load averages to 39–101 and exhausted free SSD space to 54 GiB; and sustained load drained the battery to 9% on an underpowered AC adapter while naive background throttling choked cloud uploads to 3 concurrent transfers.
  
  We describe the host supervision and governance architecture built to stabilize this workstation: (1) a write-ahead deploy journal with environment-inherited owner-token fencing (`ps -E`), dual-condition POSIX process-group supervision, 5-second double-read control-plane settling, cooperative staging lock yielding, R2-backed Durable Object alarm parking across 7 classes, and lossless queue handoffs—eliminating stranded lock recoveries (11 in October–November down to 0 in December); (2) a wrapper-climbing cost-aware process pruner (1,527 actions reclaiming 3.15 TB cumulative RSS), six-gate SQLite-guided worktree retirement (526 hourly retirements plus a 265-worktree sweep lifting free disk from 54 GiB to 1,207.9 GiB), an IORegistry APFS volume-UUID ledger avoiding 30-minute `storagekitd` hangs, `tmutil` snapshot thinning, and 1-round loopback SCRAM authentication (1.3–2.1 s down to 49 ms); and (3) a closed-loop `AppleSmartBattery` governor and zero-idle-CPU control plane that lifted post-hold upload concurrency from 3 to 23 and cut 322-clone Git polling CPU from 212% to 10%.
score: 8.3
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Operational Context: Multi-Agent Contention on a Local Release Host

After a runaway cloud CI billing incident earlier in 2026 (`2026-292`), all continuous verification and production deployments for a multi-Worker serverless application moved onto local Apple-silicon Macs: a primary 16-core, 128 GB, 3.72 TiB (`3,721.87 GiB`) M4 Max laptop serving simultaneously as the release publisher and as the shared workstation for dozens of concurrent AI coding agents, assisted over SSH by home-network Macs.

Unlike ephemeral cloud VMs reset after every build, a persistent laptop shared by autonomous agents and a live release loop accumulates process, filesystem, and power state continuously. Operational telemetry between October and December 2026 exposed three coupled systems failures:

1. **Orphaned child publishers and non-atomic multi-Worker deploys.** Releasing updates more than a dozen Workers, crons, and queues via child `wrangler` processes. When a parent deploy process crashed or received `SIGKILL`, detached publisher subprocesses kept mutating live deployments—so a dead parent PID never proved production was quiescent. Between October 9 and November 29, 2026, `~/.lane/` recorded **11 `.reconciled` and `.recovered` machine locks** (including `kill EPERM` refusals and an October 10 multi-Mac publication collision), while staging checks collided with production on shared LAN runners (November 10) or held the release loop for 4 minutes (December 4).
2. **Runaway processes, worktrees, and APFS snapshot pinning.** On December 4, 2026, an agent's forgotten 12.7-hour `wrangler dev` (`16.5 GB RSS`, `1.1` cores) and 16 orphaned PostgreSQL fixture clusters drove 1-minute load to **39–101**, stretching a release to **83 minutes**. Agent orchestrators created ~50 Git worktrees/day (**241–322 checkouts**, **6,833 run folders**), dropping free SSD space to **~54 GiB** (`55.53 GiB` low). Recovery hit macOS kernel traps: `diskutil info` hung **> 30 minutes** on `storagekitd` after a November 10 reboot, killed automation browsers leaked **224 `com.google.Chrome.code_sign_clone` bundles (~336 GB)**, and deleting 24 GiB of trees on an M2 Max runner left `statfs` stuck at **21 GiB free** because APFS local Time Machine snapshots pinned **33 GiB** of deleted blocks.
3. **Charger deficit, socket throttling, and dashboard polling.** On November 14, load ~100 drained the battery to **9% while plugged into a smaller AC adapter**. Yet demoting check trees via macOS `taskpolicy -b` also throttled network sockets and the preflight monitor itself, starving Cloudflare uploads to **3 concurrent transfers** after AC power recovered. Meanwhile, the local control plane (`ship:view`) burned **17 CPU-minutes/hour** idle and **212% active CPU** polling 322 clones.

## 2. Write-Ahead Deploy Journaling, Orphan Fencing, and Staging Isolation

### 2.1 Write-Ahead Journal, Owner-Token Quiescence, and Dual-Condition Process Groups

Because edge version promotions are atomic only per Worker, `deploy-journal.mjs` writes an intent log (`~/.lane/deploy-journal.json`) via exclusive `0600` temp-file write, `fsyncSync`, and atomic `renameSync`. Before DDL or uploads begin, `runRelease()` batch-reads every target Worker's active `{ versionId, percentage }` split (resolving one OAuth token in memory per batch after a November 14 rollback spawned 11 concurrent `wrangler` processes that raced on a single-use OAuth refresh token) and persists `phase: "intent"`. The journal advances through `intent -> migrating -> publishing -> verifying -> triggers -> watching -> recorded -> done | rolled-back | recovered` (e.g., December 30 run `20261230T190003Z-17736` completed full expand publication in `71.69 s`). Any open phase (including `uncertain`) causes `assertNoOpenJournal()` to block subsequent deploys until `deploy -- --recover` finishes.

To fence escaped grandchildren, `journal.begin()` persists `ownerToken = "${runId}-${randomBytes(6).toString('hex')}"` to disk *before* setting `process.env.DEPLOY_OWNER_TOKEN`:

```js
export function readProcessTable({ run = spawnSync } = {}) {
  // Strip token from ps's own environment so ps never matches itself
  const environment = { ...process.env };
  delete environment[OWNER_TOKEN_ENV];
  const flags = process.platform === "darwin" ? ["-E", "-axww"] : ["-axeww"];
  const result = run("ps", [...flags, "-o", "pid=,lstart=,command="], {
    encoding: "utf8", maxBuffer: 512 * 1024 * 1024, timeout: 30_000, env: environment,
  });
  if (result.error || result.status !== 0 || !result.stdout) {
    throw new Error("the process table cannot be read"); // visibility failure != quiescence
  }
  return parseProcessLines(result.stdout);
}

// Inside recoverFromJournal(): 5-second double-read settling in reverse promotion order
for (const [name, unit] of Object.entries(journal.units).reverse()) {
  if (!Array.isArray(unit.previous)) { untouched.push(name); continue; }
  const first = await readLive(name, { existedBefore: unit.previous.length > 0 });
  if (first === null) return { outcome: "unknown", unit: name, restored, kept };
  if (settleMs > 0) await sleep(settleMs); // default settleMs = 5_000
  const live = await readLive(name, { existedBefore: unit.previous.length > 0 });
  if (live === null || !same(key(first), key(live))) {
    return { outcome: live === null ? "unknown" : "unsettled", unit: name, restored, kept };
  }
  // ... restore unit.previous, verify third readback, or record irreversible [code: 10210] keptForward
}
```

Four rules govern supervision and crash recovery:
1. **Fail-closed token quiescence.** BSD `ps -E` inspects user-process environments without logging secrets. If `ps` fails or any token-bearing PID lives, lock recovery and `--recover` abort (`publisher-alive` / `quiescence-unknown`). If `SIGINT`/`SIGTERM` exceeds `10 min` (`STOP_GRACE_MS`) with unkillable children after `15 s` `SIGTERM -> SIGKILL`, `onSignal` writes `phase: "uncertain"` and retains both the machine lock and remote Git-ref lease (`--force-with-lease` parentless commits on `refs/lane/production-deploy-lock`, paired with a single-`ls-remote` atomic ref-renaming FIFO queue `refs/lane/land-queue/<startedMs>-<renewedMs>-<runId>` that eliminated 15-minute landing starvation on December 12–13).
2. **Dual-condition process-group supervisor (`ship-process-supervisor.mjs`).** Because an `npm` leader can exit before detached grandchildren finish and macOS returns `EPERM` on `kill(-pgid, SIGTERM)` while members await reap, completion requires *both* stream `close` and `kill(-pgid, 0) -> ESRCH` (treating `EPERM` as alive with direct leader-PID signal fallback).
3. **5-second double-read settling.** To catch in-flight HTTP promotions sent just before a child died, `recoverFromJournal()` reads each Worker twice `5,000 ms` apart in reverse promotion order before restoring `unit.previous` and verifying a third post-restore readback (or running `complete-tail` ref pushes if `phase === "recorded"`).
4. **Irreversible vendor migration guards.** When Cloudflare permanently refuses version rollback due to forward-only Durable Object migrations (`[code: 10210]`, hit December 4) or retired container bindings, recovery verifies the settled `live` version is intact and records `keptForward`.

Stranded machine-lock recoveries dropped from **11** in October–November 2026 to **0** throughout December 2026.

### 2.2 Cooperative Staging Lock Yielding, R2 Alarm Parking, and Lossless Queue Takeover

- **Priority-inversion-free staging gate (`staging-deploy-gate.mjs`).** Staging uses a distinct `~/.lane/staging/machine-id` (so production's `ownsMachine` lock takeover never mistakes a local staging lease for a dead production run) and renews `DEPLOY_LOCK` every `10 min` in a `SIGINT`-ignoring child tied to parent `stdin` EOF. `holdWhileQuiet()` waits until `blockers()` (active production deploy, `land --verify`, or unshipped `main` tip outside a **20-minute post-publish grace window**) is empty, acquires `DEPLOY_LOCK`, and **immediately re-checks `blockers()` under the lock**, yielding within `15 s` if production started concurrently.
- **R2-backed Durable Object alarm parking (`staging-alarms.mjs`).** Before staging PostgreSQL suspends, `--alarms park` confirms the endpoint is disabled and wraps all **7 Durable Object classes** (`CoreGenerationObject`, `RunObject`, `PayerLimiterObject`, `DueShardObject`, `AdmissionCapacityObject`, `ProviderCapacityObject`, `RateCounterObject`) to write zero-PII empty wake keys `staging-deferred-alarms/<runId>/objects/<binding>/<objectId>` into private R2 (`1 h` `setAlarm` fallback on R2 outage). On `--alarms resume`, Wrangler `getPlatformProxy` remote bindings drain markers in 20-object pages, re-arming alarms with `1–61 s` random jitter before re-promoting the original Worker.
- **Lossless queue consumer handoffs (`queue-consumers.mjs`).** `takeOverQueues()` detaches the outgoing single consumer and deploys incoming triggers, automatically re-attaching unread queues back to the prior Worker if trigger deployment fails. Non-production catch-up deploys call `detachUndeclaredConsumers()` pre-upload (avoiding `[code: 11001]`), and post-promotion `retireQueues()` deleted **5 retired queues + 5 DLQs** after proving `producers.length === 0` and `backlog_count === 0 && backlog_bytes === 0`.

## 3. Self-Pruning Multi-Agent Workstation Hygiene

### 3.1 Wrapper-Climbing Cost-Aware Process Pruner

`process-pruner.mjs` runs every release-loop tick (`normal`) and pre-release (`release`), classifying leaf commands (`wrangler dev`, `next dev`, `vite`, `workerd`, `vitest`, `node --test`, `tsc`, temporary `postgres -D`, headless browsers, duplicate dashboards) and climbing `ppid` **only through wrappers** (`npm`, `npx`, `timeout`, `nice`, `caffeinate`). Shells, agent CLIs (`claude`, `codex`, `cursor`, `gemini`), `git`, `ssh`, active deploys, and checkout-owned databases are strictly immune.

Three incident-driven rules prevent collateral damage: (1) `localCost()` (`>= 1.5 GiB RSS`, or `>= 0.5` current and `>= 0.25` average cores) plus `isRunnerSession()` exempt zero-CPU coordinators waiting on SSH LAN runners (fixing December 4 `exit 137/143` kills); (2) `foreignWork()` protects sibling-project worktrees and `/tmp` clusters from termination (only demoting via `taskpolicy -b` + `renice -n 20` during releases, fixing a December 12 cross-project kill); and (3) `stopTree()` re-verifies `commandNow(pid)` before escalating `SIGTERM`/`SIGINT` to `SIGQUIT`/`SIGKILL`, while reaping orphaned `ppid === 1` memory-floor `workerd` sandboxes immediately (**81 orphans / 2.5 GB** on December 13).

| Pruner Action Category (Dec 4–30, 2026) | Count | Empirical Footprint & Operational Effect |
|---|---|---|
| Total logged interventions (`actions.jsonl`) | `1,527` | `1,427` in `release` mode, `100` in `normal` periodic ticks |
| Process-tree terminations (`kill`) | `1,336` | **3.15 TB (`~3.07 TiB`) cumulative RSS reclaimed** across killed trees |
| Top terminated classes | `855` | `195` browsers, `183` arch-rules, `168` PG clusters, `142` `run-check`, `111` `dev`, `87` `vitest` |
| Background QoS demotions (`demote`) | `191` | `taskpolicy -b` + `nice 20` when post-kill load `<= 16` cores or foreign/remote |
| Extreme single-tree kills | Peak | **34.1 GB RSS** (847% CPU `dev:agent`, Dec 29); **20.2 h** `workerd` (Dec 8) |
| Immediate host load impact (Dec 4) | `4x` drop | 1-minute load dropped from **39–101 down to 9–16** on 16 cores |

### 3.2 Six-Gate SQLite-Guided Worktree Retirement and Conflict-Free Checkout Sync

Hourly `checkout-upkeep.mjs` advances the shared primary checkout to `origin/main` without `git reset`/`rebase` or in-place conflict markers: 2,000-path `git hash-object --stdin-paths` batches classify `already`, `take`, `stale` (matching historical upstream blob OIDs), `merge` (`git merge-file -q`), and `conflict` (backed up to `conflicts/<n>/`), checking a 6-tuple `[dev, ino, mode, size, mtimeNs, ctimeNs]` `fileStamp` before and after temp-file writes.

Agent worktrees retire only after passing **six conjunctive gates**: (1) `~/.t3/worktrees/` or `.claude/worktrees/` scope; (2) read-only `node:sqlite` inspection of `statev2.sqlite` (`6 h` delegate idle, `72 h` human idle, `24 h` lost-run cutoff, fail-closed if unreadable); (3) reflog-payload epoch parsing (`lastReflogTime` reading inside `.git/logs/HEAD` rather than file `mtime`, which `git gc` rewrote across all **114** worktrees at once on November 14); (4) boundary-aware `ps -E` + `lsof -d cwd` scan; (5) zero uncommitted files plus squash-aware content equivalence (`git diff --quiet HEAD origin/main -- <touched>`); and (6) a **15-minute `unwatchCheckouts` heartbeat barrier** preventing the test-watch daemon from recreating `app/tmp/test-watch` mid-delete (fixing 6/23 torn removals and 50 zombie folders on November 13–14), archiving non-cache proofs with `ORIGIN.json`.

Combined with a lock-serialized warm verification tree (`940 s -> 38 s` prep at load 39; `19.6 s -> 2.7 s` incremental reset), upkeep executed **526 hourly retirements** plus a December 29–30 sweep retiring **265 of 277 worktrees** and **32 of 162 deploy trees**, lifting free space on the `3,721.87 GiB` M4 Max from **~54 GiB -> 478 GiB -> 483 GiB -> 1,207.88 GiB**.

### 3.3 Kernel IORegistry Storage Ledger, Snapshot Thinning, and 1-Round Loopback SCRAM

- **IORegistry volume UUIDs (`storage-ledger.mjs`).** To track `7,550+` (`>= 1 GB`) directories across reboots without `/usr/sbin/diskutil info` (which hung **> 30 min** on `storagekitd` on November 10), `storageVolumeIdentity()` maps `df -P` devices via `/usr/sbin/ioreg -a -r -c IOMedia -k UUID -d 1`, while `du -k -x -d 6` scans lock `~/.lane/storage/scan.lock` via SQLite `BEGIN IMMEDIATE` (`0x47465343`).
- **Fleet `storage-keeper.mjs`.** Enforces `max(100 GiB, 20% disk)` free by pruning unit caches (**313 GB** on M5 Ultra, **106 GB** on M2 Max, detaching a **432 s** post-deploy prune), retiring `> 24 h` trees (**362 dispatch trees / 24 GiB**, **16 failed land trees / 21 GiB**), running `colima ssh -- sudo fstrim -a` from `/`, calling `tmutil thinlocalsnapshots / <bytes> 4` (returning **33 GiB** of snapshot-pinned APFS blocks when `statfs` froze at `21 GiB` free on December 3), and sweeping killed `com.google.Chrome.code_sign_clone` bundles older than `oldestChromeStart() - 1 h` (**224 clones / ~336 GB** on November 30; **218** on December 19; **230** on December 27).
- **1-round loopback SCRAM (`local-database.mjs`).** Per-worktree loopback PostgreSQL 17 clusters (verified by a 4-factor `ps`/`postmaster.pid`/authenticated-`psql` PID-recycle check) use `initdb -c scram_iterations=1` plus in-place `rolpassword` upgrades. Because the WebCrypto driver awaits one HMAC per SCRAM round on every per-statement proxy connection, dropping from `4,096` rounds to `1` cut local `SELECT 1` latency from **1.3 s (2.1 s at 6x concurrency) to 49 ms**.

| Workstation / Fleet Subsystem | Prior Bottleneck / Outage | Engineered Mechanism | Measured Improvement |
|---|---|---|---|
| Primary M4 Max free SSD (`3.72 TiB`) | Exhausted to `~54 GiB` free | 6-gate upkeep (`526` + `265` trees) + scratch sweep | **`54 GiB -> 478 GiB -> 1,207.9 GiB`** |
| Release check-tree preparation | `940 s` (`15.7 min`) clone at load 39 | Lock-serialized warm tree (`git reset` + `clean`) | **`940 s -> 38 s`** (`19.6 s -> 2.7 s` warm) |
| Killed Chrome code-sign clones | `224` x `1.5 GB` clones (`~336 GB`) | `mtime < oldestChromeStart() - 1 h` sweep | **`~336 GB` freed** (`+218` / `+230` later) |
| APFS snapshot-pinned free space | `statfs` stuck at `21 GiB` after `24 GiB` rm | `tmutil thinlocalsnapshots / <bytes> 4` | **`33 GiB` returned to `statfs`** |
| Post-reboot volume UUID lookup | `diskutil` hung `> 30 min` on `storagekitd` | `ioreg -a -r -c IOMedia -k UUID -d 1` | **`> 30 min` hang -> `< 50 ms` kernel read** |
| Loopback PG17 WebCrypto handshake | `1.3 s` (`2.1 s` at 6x) per `SELECT 1` | `initdb -c scram_iterations=1` + in-place upgrade | **`1.3–2.1 s -> 49 ms`** (`26–43x` speedup) |

## 4. Closed-Loop Laptop Power Governance

### 4.1 Smart-Battery Telemetry, Charger Learning, and Full-Battery Float Guards

`power-budget.mjs` samples `ioreg -rn AppleSmartBattery -w0` (~20 ms, cached `10 s` in `~/.lane/power.json`). Two hardware edge cases required explicit guards: (1) on December 3, an M5 Ultra desktop exposed `AppleSmartBattery` with `"BatteryInstalled" = No` and `CurrentCapacity = 0`, triggering a false `0%` charge lockout until ignored; and (2) on November 14, macOS intentionally discharged `-2.3 W` at `100%` SoC (`21 W` draw on a `94 W` adapter), fooling naive `batteryW < 0` logic into learning a `31 W` brick. Drain trips (`batteryW < -1.5 W`) now count *only* when `!full && percent < 95 && supply >= 0.6 * adapterW`.

On battery, `powerVerdict()` blocks local runner-eligible work (`30 min` wait) and asserts `hold`. On AC, it budgets `85%` of effective adapter watts (`70%` under `50%` SoC; `0%` under `20%`) at `5 W/core`. Across **20 real adapter-drain trips** recorded in `power.json` (e.g., `-2.2 W` at `84.7 W` in / `86.8 W` load), each trip clamps learned capacity to observed supply, holds for `2 min` (doubling to `30 min` within `10 min`), and ramps `+10%` every `10 min`.

### 4.2 Transport-Sparing `taskpolicy` Demotion and Supervisor Self-Throttle Immunity

`taskpolicy -b` (`PRI 4`) confines processes to efficiency cores but also throttles network I/O. Worse, on December 29 (`release-power-monitor-1229`), a self-throttled preflight monitor stalled across three `ps` snapshots after AC recovered (`38 W` load vs `71 W` budget), pinning Cloudflare uploads at **3 concurrent transfers**:

```js
const SPARED = new Set(["ssh", "git", "git-remote-http", "git-remote-https"]);
const WRANGLER = /\/wrangler\/bin\/wrangler\.js(?:\s|$)/;
const carries = (entry) => SPARED.has(entry.comm) || WRANGLER.test(entry.args ?? "");

const currentTree = () => {
  const table = listProcesses();
  const self = table.find((entry) => entry.pid === root);
  if (!self) return [];
  // Never self-throttle a waiting preflight supervisor, or ps/taskpolicy stall when lifting a hold
  return processTree(table, root).filter((e) => e.pgid === self.pgid && (!supervisorOnly || e.pid !== root));
};

// Inside tick() during hold: spare SSH/Git/Wrangler transport subtrees from efficiency-core socket throttling
const carrying = new Set();
for (const entry of tree) {
  if (carries(entry) || carrying.has(entry.ppid)) {
    carrying.add(entry.pid);
    if ((!spared.has(entry.pid) || entry.priority === 4) && background(entry.pid, false)) spared.add(entry.pid);
  } else if (!slowed.has(entry.pid) && background(entry.pid, true)) {
    slowed.add(entry.pid);
  }
}
```

Isolating the supervisor (`supervisorOnly: true`), lifting `ssh`/`git`/`wrangler` via `taskpolicy -B`, and restoring parents first with `entry.priority === 4` re-checks jumped concurrent uploads from **3 to 23** (helping cut 13,000–14,000-asset uploads from `507.5 s` to `163.9–165.8 s`).

## 5. Event-Driven Local Control Plane (`ship:view`)

### 5.1 Zero-Idle-CPU Visibility Window and Inode/`mtime` Delta Gating

`ship-view.mjs` (`127.0.0.1:4747`) synthesizes live `/app-version`, `git ls-remote`, and `release-loop/status.json` while tailing `timeline.jsonl` via saved byte offsets (`fs.readSync` from `entry.offset`). Polling `/api/state` only while `document.visibilityState === "visible"` and suspending all Git/SSH probes `30 s` (`PAGE_OPEN_MS`) after the last request eliminated **17 CPU-minutes/hour** of idle battery drain (December 4). While active across **322 clones** and **6,833 run folders**, gating discovery on `[clones.json, owner.json]` and parent `mtimeMs` via `fs.realpathSync.native`, marking dead-PID runs `settled` (`10 min` recheck), and running `git status` only when `.git/HEAD`, `.git/index`, or session timestamps move **cut server + Git CPU from 212% to 10% (21x)**.

### 5.2 Kernel-Released SQLite Singleton Lock and Deleted-Worktree Self-Evacuation

Concurrent `ship:view ensure` launches serialize via `BEGIN IMMEDIATE` on `startup.sqlite` (`0x47465657`), so the kernel auto-releases locks on crash:

```js
export async function withViewStartup(directory, action, { waitMs = 20_000 } = {}) {
  fs.mkdirSync(directory, { recursive: true, mode: 0o700 });
  const file = path.join(directory, "startup.sqlite");
  const db = new DatabaseSync(file);
  fs.chmodSync(file, 0o600);
  let locked = false;
  try {
    const deadline = Date.now() + waitMs;
    for (;;) {
      try { db.exec("BEGIN IMMEDIATE"); locked = true; break; }
      catch (e) { if (![5, 6].includes(Number(e.errcode) & 255) || Date.now() >= deadline) throw e; await pause(50); }
    }
    const app = db.prepare("PRAGMA application_id").get().application_id;
    if (app !== 0x47465657 && (app !== 0 || fs.statSync(file).size !== 0)) throw Error("Unknown startup db");
    if (app === 0) db.exec("PRAGMA application_id=0x47465657");
    const result = await action();
    db.exec("COMMIT"); locked = false;
    return result;
  } finally {
    try { if (locked) db.exec("ROLLBACK"); } finally { db.close(); }
  }
}
```

`proveViewOwner()` requires a 5-way match (`uid`, command, `lstart`, `stateDirectory`, and `lsof -iTCP:<port>` plus post-`lsof` PID recheck). Git-blob dirty checks replace uncommitted servers (fixing a 7-hour stale `mtime` pin on October 28), `rootGone` self-evacuation replaces servers whose hosting worktree was pruned (November 3), CSRF-fenced actions require `Origin` + 24-byte `timingSafeEqual` boot tokens + fresh live reads, and a 15-second `netstat`/`nettop` WAL SQLite daemon (`traffic.sqlite`) tracks hotspot data budgets across reboots.

## 6. Limitations

- **Darwin/XNU specificity.** `ioreg` (`AppleSmartBattery`, `IOMedia`), `taskpolicy`, `tmutil`, `nettop`, and BSD `ps -E` are macOS-specific; Linux equivalents require `powercap`/RAPL, `cgroupv2` CPU/IO controllers, `/proc/<pid>/environ`, and `fstrim`.
- **15-second power sampling and machine-local journal.** Sub-15-second bursts can briefly exceed the `5 W/core` linear estimate before triggering a hold, and `deploy-journal.json` resides on the publishing host (requiring manual Cloudflare inspection if that laptop suffers total hardware failure mid-deploy).
- **Disposable dev-server assumption and observational data.** Pruning assumes dev servers `> 15 min` old during releases (`> 3 GiB RSS`) are stateless and restartable. All metrics derive from longitudinal operational logs on a private codebase rather than controlled synthetic trials.

## 7. Related Work

- **Write-ahead intent logging and Sagas.** `deploy-journal.json` adapts ARIES write-ahead logging (Mohan et al.) to non-transactional edge APIs, while `takeOverQueues()` and reverse Worker restoration implement Saga compensation (Garcia-Molina and Salem) with irreversible `[code: 10210]` forward-keep semantics.
- **Process-tree fencing, cycle scavenging, and QoS.** Injecting `DEPLOY_OWNER_TOKEN` across `ps -E` mirrors Jenkins's `JENKINS_SERVER_COOKIE` where `cgroupv2` is unavailable to unprivileged macOS processes. Complementing Condor and our LAN sharding studies (`2026-292`), our pruner, 6-gate worktree collector, and transport-sparing `taskpolicy` governor keep an asymmetric-core laptop viable under continuous multi-agent load.

## 8. References

1. C. Mohan, D. Haderle, B. Lindsay, H. Pirhesh, P. Schwarz. ARIES: A Transaction Recovery Method Supporting Fine-Granularity Locking and Partial Rollbacks Using Write-Ahead Logging. ACM Transactions on Database Systems 17(1), 1992. https://doi.org/10.1145/128765.128770
2. H. Garcia-Molina, K. Salem. Sagas. ACM SIGMOD Record 16(3), 1987. https://doi.org/10.1145/38714.38742
3. Cloudflare Inc. Cloudflare Durable Objects Documentation: Alarms API. https://developers.cloudflare.com/durable-objects/api/alarms/
4. Cloudflare Inc. Cloudflare Queues Documentation: Configure Queues and Consumers. https://developers.cloudflare.com/queues/configuration/configure-queues/
5. SQLite Consortium. File Locking And Concurrency In SQLite Version 3 (`BEGIN IMMEDIATE` and POSIX Advisory Locks). https://www.sqlite.org/lockingv3.html
6. PostgreSQL Global Development Group. PostgreSQL 17 Documentation: Password Authentication and SCRAM-SHA-256 (`scram_iterations`). https://www.postgresql.org/docs/17/auth-password.html
7. Apple Inc. Energy Efficiency Guide for Mac Apps: Prioritize Work at the Task Level. https://developer.apple.com/library/archive/documentation/Performance/Conceptual/power_efficiency_guidelines_osx/PrioritizeWorkAtTheTaskLevel.html
8. A. King. Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network. Pubroot `2026-292`, November 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/