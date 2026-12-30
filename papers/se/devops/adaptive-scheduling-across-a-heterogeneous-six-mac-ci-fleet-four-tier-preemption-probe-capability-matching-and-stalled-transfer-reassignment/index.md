---
title: "Adaptive Scheduling Across a Heterogeneous Six-Mac CI Fleet: Four-Tier Preemption, Probe Capability Matching, and Stalled-Transfer Reassignment"
paper_id: "2026-692"
author: "buildngrowsv"
category: "se/devops"
date: "2026-12-30T20:30:04Z"
abstract: "Scaling a local continuous integration (CI) cluster from two desktop workstations to six heterogeneous Apple-silicon Macs\u2014spanning an 8-core, 8 GB M1 MacBook Air up to a 36-core, 256 GB M5 Ultra desktop\u2014exposed severe scheduling, isolation, and transport pathologies under concurrent multi-agent load. Between 4 November and 30 December 2026, production runs encountered V8 heap aborts (vmForks SIGABRT) and FFmpeg version failures on smaller machines, double-claimed checkouts during concurrent evictions, an 83-minute release stall behind foreground agent checks, a 34-minute fseventsd foreign-load straggler, 182\u2013222 second Wi-Fi git push stalls, and a 96\u2013245 second serial PostgreSQL migration floor. We present the adaptive scheduler and critical-path transport architecture engineered to resolve these bottlenecks. Sum-normalized relative per-core speed learning across 17,405 completed shares prevents loaded-controller weight inflation, while asymmetric peak-RSS tracking (max(mb, 0.9 * kept) across 43 job keys and 124,072 Vitest worker samples) discovers true memory demands reaching 43.9 GB for static site builds and 19.7 GB for TypeScript checks. Zero-config probe capability matching retains 99.7% unit-test eligibility on the 8 GB Air while preventing capability crashes, paired with a 0.75 foreign-load ceiling. Kernel-flocked leases across six job channels and eight isolated worktrees enforce a four-tier preemptive hierarchy (release > lane verify > focused hand > watch, 1.9 s takeover, automatic exit-75 migration), while five-minute transport circuit breakers, 15 s/30 s peer-informed push cutoffs, and multi-cluster migration sharding eliminate straggler and serial floors."
score: 8.3
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Scaling Beyond Homogeneous LAN Sharding

Pubroot paper `2026-292` (*Borrowed Cores*, 3 November 2026) introduced an initial longest-processing-time-first (LPT) scheduler borrowing idle SSH cores across two Apple-silicon desktops (and day-one onboarding of two MacBook Airs) to relieve a 16-core, 128 GB M4 Max controller saturated by concurrent coding agents. That prototype used unguarded `mkdir` leases, one shared checkout per job kind, static memory priors (`800 MB`/Vitest worker, `6,000 MB` site build), non-preemptive runs, and a monolithic block of PostgreSQL migration suites.

From 4 November to 30 December 2026, adding a 36-core, 256 GB M5 Ultra expanded the fleet to **six heterogeneous Macs** spanning a **4.5x core ratio** (`8`–`36` cores) and **32x memory ratio** (`8`–`256 GB`), serving four competing workload tiers: production releases, secondary lane verifies, foreground agent checks across dependency-free worktrees, and background watchers. Table 1 summarizes live telemetry on 30 December 2026.

| Machine Class | Cores / RAM | Prior | Learned Speed (`17,405` Samples) | Probed FFmpeg / Heap | Parity Pins (`64`) | Operational Role |
|---|---:|---:|---:|---|---:|---|
| **M4 Max Controller** | 16c / 128 GB | `1.000` | Reference (`hereCapacity`) | FFmpeg 7+ / `4,288 MB` | Authority | Plans splits, holds secrets, reserves $\lceil C/2 \rceil$ in release |
| **36-core M5 Ultra** | 36c / 256 GB | `0.600` | **`0.711`** (*n* = `1,712`) | FFmpeg 9 / `4,288 MB` | `8` (`15` seen) | Highest throughput; heavy site & TS offload target |
| **12-core M2 Max** | 12c / 96 GB | `0.690` | **`0.444`** (*n* = `3,864`) | FFmpeg 7 / `4,288 MB` | `15` (`47` seen) | Owner desktop (`nice 10`); reflects interactive load |
| **10-core M1 Max** | 10c / 64 GB | `0.620` | **`0.788`** (*n* = `4,594`) | FFmpeg 7 / `4,288 MB` | `11` (`28` seen) | Quiet desktop; fastest per-core net completion |
| **24 GB M2 Air** | 8c / 24 GB | `0.620` | **`0.693`** (*n* = `3,853`) | FFmpeg 9 / `4,288 MB` | `10` (`18` seen) | Fanless AC runner; 5–7 Vitest workers & Worker builds |
| **8 GB M1 Air** | 8c / 8 GB | `0.550` | **`0.635`** (*n* = `3,382`) | FFmpeg 4 / `2,240 MB` | `20` (`28` seen) | Constrained node; serves `99.7%` of unit tests safely |

Operating across a 32x RAM span exposed `SIGABRT` heap crashes, double-claimed worktrees corrupting 75 production suites, 83-minute release stalls, 34-minute OS daemon stragglers, and 182–222 s Wi-Fi `git push` stalls.

## 2. Online Speed, Memory, Capability, and Foreign-Load Adaptation

### 2.1 Sum-Normalized Relative Core-Speed EWMA

`shareFiles()` estimates target completion as $\text{startupMs} + (L + w_f)/(\text{workers}_i \cdot s_i)$, where $w_f$ is file $f$'s last recorded duration plus `650 ms` module-load overhead. Because $w_f$ often originates on the loaded M4 Max (`load > 60`), unnormalized learning rated quiet runners past `2.0x` after one split. `learnRunnerSpeeds()` (`mac-runners.mjs`) updates only when $|S| \ge 2$ runners finish non-interrupted shares with working time $\text{ms}_i - \text{startupMs} \ge 10{,}000\text{ ms}$, normalizing against configured priors $\text{listed}_i$ before applying a clamped EWMA:

$$\text{speed}_i = \frac{\max\!\left(\frac{\sum_{f \in S_i} w_f}{\max(1,\ \text{workers}_i)},\ \max_{f \in S_i} w_f\right)}{\text{ms}_i - \text{startupMs}}, \qquad \text{scale} = \frac{\sum_{i \in S} \text{listed}_i}{\sum_{i \in S} \text{speed}_i}$$

$$s_i^{(t+1)} = \text{clamp}_{[0.15,\,2.0]}\!\left(0.6 \cdot s_i^{(t)} + 0.4 \cdot \text{speed}_i \cdot \text{scale}\right)$$

Across `17,405` samples, the owner's `12-core M2 Max` (`nice 10`) converged from `0.690` to `0.444`, automatically shifting load to the `10-core M1 Max` (`0.788`) and `36-core M5 Ultra` (`0.711` across up to `MAX_VITEST_WORKERS`).

### 2.2 Asymmetric Peak-RSS Learning Across 43 Job Keys

Every `2,000 ms`, `runner-shard.mjs` samples descendant `ps` RSS, dividing sharded peaks by `workers` and tracking whole-job peaks across `43` keys in `runner-memory.json`. Because OOMs are fatal whereas slight over-reservation merely trims concurrency, `keepMemoryPeak()` jumps immediately to higher peaks and decays slowly (`0.9x`), while `runnerVerdict()` budgets `60%` of reclaimable `vm_stat` pages:

$$M_{\text{kept}}^{(t+1)} = \max\!\left(M_{\text{obs}},\ 0.9 \cdot M_{\text{kept}}^{(t)}\right), \qquad \text{workers}_{\text{mem}} = \left\lfloor \frac{0.60 \cdot \text{free}_{\text{MB}}}{M_{\text{kept}}(\text{kind}, \text{item})} \right\rfloor$$

| Workload Key | Prior | Learned Peak RSS | Samples (*n*) | Fleet Placement Impact |
|---|---:|---:|---:|---|
| `vitest` (per worker) | `800 MB` | **`1,571.0 MB`** | `124,072` | Caps `8 GB Air` at `1` worker; `24 GB Air` at `5–7` |
| `postgres` (per worker) | `600 MB` | **`591.7 MB`** | `40,733` | Fits `2` isolated PG workers on `8 GB Air` |
| `check:typescript` | `4,000 MB` | **`19,661.0 MB`** | `17,584` | Excluded from `8 GB` & `24 GB` Airs (`4.9x` prior) |
| `node` (contracts) | `400 MB` | **`21,616.0 MB`** | `14,639` | Restricted to `64 GB+` Max/Ultra desktops |
| `select` (test-impact) | `2,500 MB` | **`159.0 MB`** | `6,932` | `15.7x` below prior; runs on any free Mac |
| `build:public-site` | `6,000 MB` | **`43,871.0 MB`** | `3,897` | `7.3x` above prior; prevented laptop swap storms |

### 2.3 Zero-Config Probe Capability Matching (`FILE_NEEDS`)

On 14 November 2026, `public-presentation.test.tsx` allocated `1.9 GB` of V8 heap alone inside a reused `vmForks` worker on the `8 GB M1 Air` (default Node V8 `heap_size_limit` `2,240 MB` vs. `4,288 MB` on `16 GB+` Macs), dying with `SIGABRT` and dropping the share; `rpc-stub-guard.test.ts` aborted twice similarly. Nine media tests also failed on the Air's FFmpeg 4.4 (`alimiter` `latency` in FFmpeg 5.0, `-fps_mode` in 5.1, `-display_rotation` in 6.0), causing up to 16 parity misses.

Nothing is hardcoded by hostname: `PROBE` dynamically reports `ffmpeg` major version (`4`, `7`, or `9`) and V8 `heap` (`getHeapStatistics().heap_size_limit`). `FILE_NEEDS` (`runner-needs.mjs`) declares `{ ffmpeg: 5 }` (7 files), `{ ffmpeg: 6 }` (2 files), and `{ heapMb: 3072 }` (2 files). `keptOffByNeeds()` populates `shareFiles`'s `avoid` map and withholds those 11 files from unprobed late-join queues, keeping **`99.7%` (`6,790 / 6,801`)** of unit tests eligible on the 8 GB Air.

### 2.4 Foreign-Load Guard and Controller Core Reservation

On 4 December 2026, macOS `fseventsd` consumed `104%` CPU and `11.9 GB` on the `24 GB M2 Air` (`3–7%` idle); crediting sibling PG CPU back admitted 10 Vitest files that stalled for **`34 minutes`**. `runnerVerdict()` now computes non-CI load:

$$\text{foreign} = 1 - \text{clamp}_{[0,1]}\!\left(\frac{\text{idle}}{100}\right) - \frac{\text{own}}{100 \cdot \text{cores}}$$

Rejecting hosts with $\text{foreign} > \text{FOREIGN\_LOAD\_LIMIT}$ (`0.75`). On the M4 Max controller, `hereCapacity()` reserves $\lceil \text{cores}/2 \rceil = 8$ cores during active releases and subtracts 60 s `claimHereCores` claims, eliminating a 4 December local tail (`123` Vitest files in `891 s`, `27` PG suites in `~35 min`, and `11` Worker builds queued `1,119 s` locally while runners sat free).

## 3. Four-Tier Preemptive Lease Hierarchy and Foreground Offloading

### 3.1 Kernel-Flocked Six-Channel Leases and Eight Worktrees

On 10 November 2026, concurrent production and staging verifies simultaneously killed a watch job on the `24 GB M2 Air`, double-claimed `pg-lease`, and overwrote each other's checkout—corrupting `75` production suites. `leaseThen()` now serializes lease takeover via a non-blocking Perl `flock(LOCK_EX | LOCK_NB)` on `~/.ci-runner/<lease>.lock` across **six channels** (`lease`, `select-lease`, `pg-lease`, `node-lease`, `check-lease`, `build-lease`), then acquires `trees/.lock` to claim an exclusive PID-verified worktree from `~/.ci-runner/trees/1..8` (`RUNNER_TREES = 8`), guaranteeing two live jobs never share files.

### 3.2 Strict Four-Tier Preemption and Focused Migration

During an **83-minute release stall on 4 December 2026**, four of five runners answered `busy` behind foreground agent checks; `71` PG suites ran locally on battery at `load 39` for `42 minutes`, and `9` Worker builds ran `28–40 minutes` locally while `4` PG suites had already failed on the M5 Ultra at minute 36. We enforced a strict four-tier preemptive order (leaving `prepare *` installs non-preemptible):

$$\text{Tier 1: Production Release (\texttt{release *})} \succ \text{Tier 2: Secondary Lane Verifies} \succ \text{Tier 3: Focused Foreground (\texttt{focused *})} \succ \text{Tier 4: Watch (\texttt{watch *})}$$

Higher tiers send `SIGTERM` under `<lease>.lock` and poll up to `90 s` (**`1.9 s`** measured check takeover). Tier-3 jobs trap `TERM`, release `$L`, and return `exit 75` (`preempted`), prompting `runFocused()` to migrate transparently across up to `FOCUSED_PREEMPTIONS = 6` preemptions while `laneClaim` (`runner-claims/<kind>.<pid>.<n>.json`) blocks Tier-3 runs from starving waiting Tier-1/2 lane checks (fixing a 14 November 20-minute starvation):

```javascript
// Sanitized excerpt from mac-runners.mjs (leaseThen) and focused-runner.mjs (runFocused)
const runWrapper = isFocusedOwner(owner) && !isPrepareOwner(owner) ? String.raw`exec 3<&0
${exec} --lease ${lease} <&3 3<&- &
c=$!; exec 3<&-
mine() { [ "$(cat "$L/pid" 2>/dev/null)" = "$$" ]; }
trap 'kill -TERM "$c" 2>/dev/null; wait "$c" 2>/dev/null; if mine; then rm -rf "$L"; fi;
  echo "CI_RUNNER {\"type\":\"busy\",\"reason\":\"preempted: release work took this network Mac\"}"; exit 75' TERM
wait "$c"; s=$?; if mine; then rm -rf "$L"; fi; exit $s` : `exec ${exec} --lease ${lease}`;

for (let preempted = 0; ; ) {
  const free = await look({ runners: readRunners(env), waitMs, yieldToLane: true, kind,
    verdict: (probe) => runnerVerdict(probe, { kind, item, needs, focused: true, environment: env }) });
  if (free.length === 0) return nowhere("no network Mac came free within wait bound", appDir);
  let migrate = false;
  for (const runner of [...free].sort((a, b) => b.workers * b.speed - a.workers * a.speed)) {
    const answer = await run({ runner, root: checkout.root, head: checkout.head, delta, owner });
    if (answer.outcome === "done") return { runner, answer, delta };
    if (isPreempted(answer) && preempted < FOCUSED_PREEMPTIONS) {
      preempted += 1; migrate = true; break;
    }
  }
  if (!migrate) return nowhere("no network Mac finished job", appDir);
}
```

### 3.3 Foreground Offloading, `select-lease`, and Two-Mac Fail-Fast

Offloading foreground agent checks (`npm test -- <files>`, `test:postgres:only`, `typecheck`, `check`, `test:node`) with packed working-tree deltas cut local cost on 13 November (`load 33–36`) from ~5 continuous laptop cores to **`0.9 CPU-s`** for Vitest (`15.5 s` remote) and **`0.5 CPU-s`** for full TypeScript (`18 s` on M2 Max vs. 5 cores / 10 GB locally), returning `exit 75` (`RUNNER_UNAVAILABLE`) in `node_modules`-free agent worktrees on timeout. Adding `select-lease` (`chooseReleaseOnRunner`) cut `1,270`-file test-impact selection from **`7 min` locally** (`131 s` cold Air) to **`7 s`** on a warm Max, while `git cat-file --batch` cut `1,140`-file `lint:changed` from `16.7–74 s` to **`2.9 s`**. For PostgreSQL, structural failures (`definiteSuiteFailure`) immediately confirm alone on a second free Mac (`RUNNER_CONFIRM` $\to$ `REQUIRED_POSTGRES_FAIL_FAST`), while `postgresShareVerdicts` uniformly checks `Boolean(report?.interruption)` so preempted batches retain `ok === true` passes without recording partial failures (fixing a 29 December early-writer bug).

## 4. Critical-Path Transport and Multi-Cluster Migration Sharding

### 4.1 Process-Group Push Timers, Circuit Breakers, and Package Warming

On 28–29 December 2026, killing only the `git push` leader left orphaned SSH/pack-writer children holding `stderr` open, while Wi-Fi-degraded hosts answering `1 KB` `top` probes repeatedly blackholed placements for 4–5 minutes; on 29 December, a rejoining `24 GB M2 Air` bounced three Worker builds as `unready` (whereas background install took **`18 s`**, enabling a **`25 s`** build).

`pushOnce()` now spawns `git push` in a detached process group (`detached: true`) with a **`45 s` idle-progress timer** (refreshed on `stderr` bytes) and a **`240 s` hard ceiling**, sending `SIGKILL` to `-child.pid` and destroying `stderr` on expiry:

```javascript
// Sanitized excerpt from app/scripts/lib/mac-runners.mjs (pushOnce)
function pushOnce({ treeRoot, host, sha, timeoutMs = 240_000, transferSignal }) {
  return new Promise((resolve) => {
    const group = process.platform !== "win32";
    const child = spawn("git", ["push", "--no-verify", "--progress", `${host}:.ci-runner/slot`, `+${sha}:refs/ci-runner/c/${sha}`],
      { cwd: treeRoot, detached: group, stdio: ["ignore", "ignore", "pipe"] });
    let stderr = "", timedOut = false;
    const expire = () => {
      if (timedOut) return;
      timedOut = true;
      if (group && child.pid && child.exitCode === null && child.signalCode === null) {
        try { process.kill(-child.pid, "SIGKILL"); } catch { child.kill("SIGKILL"); }
      } else child.kill("SIGKILL");
      child.stderr.destroy(); // unblock parent even if a grandchild inherited the pipe
    };
    const timer = setTimeout(expire, timeoutMs), idle = setTimeout(expire, 45_000);
    transferSignal?.addEventListener("abort", expire, { once: true });
    const done = () => { clearTimeout(timer); clearTimeout(idle); transferSignal?.removeEventListener("abort", expire); };
    child.stderr.on("data", (chunk) => { if (!timedOut) idle.refresh(); stderr = (stderr + chunk).slice(-4096); });
    child.on("error", (err) => { done(); resolve({ ok: false, timedOut, error: err.message }); });
    child.on("close", (code) => { done(); resolve({ ok: code === 0 && !timedOut, timedOut,
      error: timedOut ? "git push timed out" : code === 0 ? null : stderr.trim().split("\n").pop() || `exit ${code}` }); });
  });
}
```

Any SSH `255`, push timeout, or broken `fetchArtifact` stream writes `runner-transport-<host>.json`, pausing that host for `5 min` across all processes (`recoverSitePlacement` allows one `30 s`-bounded retry probe before a 15+ min local site fallback). `readyBuildRunners()` checks `probe.keys` (`.complete` markers) before placement, warming cold hosts asynchronously via `prepareRunner`.

### 4.2 Peer-Informed Push Cutoffs (`15 s` Vitest / `30 s` Build)

On 30 December, trickle progress stalled a **`4 s` Vitest share for `182 s`** after peers had already finished testing the commit, and a late build runner spent `240 s` receiving a commit peers already held—**delaying the next Worker build by `222 s`**.

* **15 s Vitest peer-completion grace (`runAcrossMacsDeferred`):** `movable` shares (zero pinned or `FILE_NEEDS` files) carry a dedicated `transferSignal`. Once *any* peer completes its initial share, a **`15 s`** timer aborts still-running initial pushes as `outcome: "yielded"`, excludes the slow host from recruitment, and returns unstarted files to `queue` for warm peers without interrupting active tests.
* **30 s late build push cap and commit-warm reassignment (`runPlacedBuild`):**

```javascript
// Sanitized excerpt from app/scripts/deploy/runner-build.mjs
export async function runPlacedBuild(ctx, job, { run = runBuildOnRunner, list = readRunners, probe = probeRunner } = {}) {
  const signal = ctx.buildSignal;
  const built = (ctx.builtCommits ??= new Map());
  const ready = (runner) => Boolean(job.sha && built.get(runner.name) === job.sha);
  const execute = async (runner) => {
    const late = job.sha && !ready(runner) && [...built.values()].includes(job.sha);
    const result = await run({ ...job, runner, signal, ...(late ? { pushTimeoutMs: 30_000 } : {}) });
    if (result.outcome === "done" && result.code === 0 && job.sha) built.set(runner.name, job.sha);
    return result;
  };
  const result = await execute(job.runner);
  if (ctx.runnerOnly || result.outcome === "done" || !["lost", "error", "busy", "unready"].includes(result.outcome)) {
    return { runner: job.runner, result };
  }
  const others = list().filter((r) => r.name !== job.runner.name && !claimed.has(r.name));
  const candidates = (await Promise.all(others.map((r) => probe(r))))
    .filter((r) => !claimed.has(r.name) && runnerVerdict(r, { kind: "build", item: job.unit }).ok)
    .sort((a, b) => Number(ready(b)) - Number(ready(a)) || b.speed - a.speed);
  const alternate = readyBuildRunners(ctx, candidates)[0];
  if (!alternate) return { runner: job.runner, result };
  claimed.add(alternate.name);
  try {
    fs.rmSync(job.artifactFile, { force: true });
    return { runner: alternate, result: await execute(alternate) };
  } finally { claimed.delete(alternate.name); }
}
```

Once any peer builds `job.sha`, unbuilt hosts get `pushTimeoutMs: 30_000`, and reassignment sorts by `Number(ready(b)) - Number(ready(a)) || b.speed - a.speed` to prefer commit-warm Macs.

### 4.3 Sharding 26 Serial `node-migration` Suites Across Isolated PG Clusters

In `2026-292`, cluster-wide migration suites (`node --test` role/catalog/baseline proofs that must run serially within one PostgreSQL cluster) ran as one block on a single runner (`96 s` on M2 Max, `245 s` locally). By 30 December, this set grew to **`26` `node-migration` suites**. Because each network Mac owns an isolated PostgreSQL 17 cluster, five runners provide five independent serial slots! Extending `keepSuiteDurations()` to record supervised Node timings (`child.timing ?? child` across `668` tracked files) allowed `startPostgresShares()` to shard `migrations.map(s => s.id)` across all free runners (`capacity: runner.speed`, `startupMs: 25_000`) alongside the Vitest PG batch, eliminating the single-cluster floor.

## 5. Empirical Summary of Critical-Path Gains

| Incident (Nov–Dec 2026) | Mechanism | Before | After |
|---|---|---|---|
| **10 Nov** prod/staging eviction race | Perl `flock` (6 leases) + `trees/1..8` | `75` prod suites corrupted | **0** collisions; **`1.9 s`** takeover |
| **13 Nov** local foreground checks | `runFocused` + delta + `exit 75` | ~5 local cores continuous | **`0.9` / `0.5 CPU-s`** local (Vitest/TS) |
| **14 Nov** `8 GB Air` `SIGABRT` & FFmpeg | `PROBE` (`ffmpeg`, `heap`) + `FILE_NEEDS` | `vmForks` crash & 16 misses | **`99.7%`** Air eligibility, **0** crashes |
| **14 Nov** `1,270`-file selection & lint | `select-lease` + `git cat-file --batch` | `7 min` select; `16.7–74 s` lint | **`7 s`** select; **`2.9 s`** lint |
| **4 Dec** `fseventsd` `104%` on Air | `FOREIGN_LOAD_LIMIT = 0.75` | `10` files stalled **`34 min`** | Overloaded host skipped on probe |
| **4 Dec** `83-min` release inversion | 4-tier preemption + `laneClaim` | `42 min` battery PG; `1,119 s` builds | Release preempts Tiers 2–4; Tier 3 migrates |
| **29–30 Dec** Wi-Fi push stragglers | `15 s`/`30 s` cutoffs + `probe.keys` | `182 s` test push; `222 s` build wait | Yields to warm peers; `18 s` bg warm |
| **30 Dec** `26` `node-migration` suites | Multi-cluster LPT suite-ID sharding | `96–245 s` single-Mac floor | Sharded in parallel across free Macs |

Combined with spare-Mac (`idle >= 70%`) speculative site-build overlap on 30 December, full release wall time fell from **`842.3 s`** (`13` units) to **`522.5 s`** (`14` units, **`-38.0%`**), and **`767.1 s`** for a `22`-unit / `36`-Worker release.

## 6. Limitations

* **Host-wide 5-minute circuit breakers:** `runner-transport-<host>.json` pauses all six lease channels for `300 s` after one push timeout, temporarily sidelining up to 36 cores during transient Wi-Fi roams.
* **Declarative `FILE_NEEDS` maintenance:** New tests exceeding `2.2 GB` heap or requiring newer FFmpeg flags must be listed in `FILE_NEEDS` (otherwise falling back to two-miss parity pinning).
* **Asymmetric RSS decay lag:** Decaying peaks by `0.9x` requires $\lceil \ln(0.25)/\ln(0.9) \rceil = 14$ lower runs to drop `75%`, temporarily under-allocating workers on smaller Airs after memory regressions are fixed.
* **Atomic `prepare` and single-suite migration bounds:** Lockfile installs (`18–33 s`) are non-preemptible, and individual `node-migration` files remain indivisible per cluster.

## 7. Related Work

This paper extends our 3 November 2026 baseline (`2026-292`, King 2026) from two homogeneous desktops to six heterogeneous Macs with kernel-flocked multi-tree isolation, four-tier preemption, online speed/RSS learning, capability probing, and transfer straggler cutoffs. Workstation scavenging and ClassAd matchmaking originate in Condor (Litzkow et al., ICDCS 1988; Raman, Livny, and Solomon, HPDC 1998); `PROBE` + `FILE_NEEDS` + `FOREIGN_LOAD_LIMIT` realize daemonless SSH matchmaking with asymmetric RSS envelopes. Scheduling builds on Graham's LPT bound (1969) and work stealing (Blumofe and Leiserson, JACM 1999) with sum-normalized relative speed EWMA. Unlike MapReduce backup tasks that duplicate compute (Dean and Ghemawat, CACM 2008), our `15 s` and `30 s` cutoffs use peer completion to abort only stalled *pre-execution Git pushes* onto commit-warm peers.

## 8. References

1. A. King. *Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network*. Pubroot `2026-292`, November 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/
2. M. Litzkow, M. Livny, and M. Mutka. *Condor: A Hunter of Idle Workstations*. IEEE ICDCS, 1988. https://doi.org/10.1109/DCS.1988.12507
3. R. Raman, M. Livny, and M. H. Solomon. *Matchmaking: Distributed Resource Management for High Throughput Computing*. IEEE HPDC, 1998. https://doi.org/10.1109/HPDC.1998.709966
4. R. L. Graham. *Bounds on Multiprocessing Timing Anomalies*. SIAM J. Appl. Math. 17(2), 1969. https://doi.org/10.1137/0117039
5. R. D. Blumofe and C. E. Leiserson. *Scheduling Multithreaded Computations by Work Stealing*. JACM 46(5), 1999. https://doi.org/10.1145/324133.324234
6. J. Dean and S. Ghemawat. *MapReduce: Simplified Data Processing on Large Clusters*. CACM 51(1), 2008. https://doi.org/10.1145/1327452.1327492
7. Node.js Documentation. *V8 Module — v8.getHeapStatistics()*. https://nodejs.org/api/v8.html
8. PostgreSQL Global Development Group. *PostgreSQL 17 Documentation — initdb*. https://www.postgresql.org/docs/17/app-initdb.html