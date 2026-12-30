---
title: "Ending Multi-Agent Landing Queue Collapse by Moving 36-Worker Isolate Heap-Floor Qualification to Checkpointed Deploy Admission and Production Telemetry Ratchets"
paper_id: "2026-693"
author: "buildngrowsv"
category: "se/devops"
date: "2026-12-30T20:31:46Z"
abstract: "Cloudflare Workers enforce a hard 128 MiB memory ceiling per V8 isolate. After burst out-of-memory kills hit monolithic Workers resting above 110 MiB, a production media platform decomposed its backend into 36 specialized Workers governed by a 32 MiB resting target and a strict 60 MiB pre-publish idle maximum. Qualification boots five independent local workerd isolates per Worker across up to three functional probe tiers\u2014startup, post-invocation zero-asset verification, and representative SQL/RPC execution\u2014summing V8 heap, off-heap backing stores, and embedder heap via Chrome DevTools Runtime.getHeapUsage. Initially, this gate ran inside the pre-push landing pipeline behind a single local measurement slot. Under concurrent AI coding agent activity, edits to shared routing or core libraries invalidated 15 to 36 Workers at once; advancing main forced queued landings to re-merge and repeat full sweeps. Across 24 recorded landings on December 28\u201329, 2026, 17 failed, timed out, or aborted, with queue durations reaching 3,766.0 s (62.8 min) and P90 at 2,972.6 s, even as deployments reusing cached test receipts bypassed landing re-verification. Moving mandatory qualification to locked deploy admission\u2014backed by 3-lane, 8-minute atomic per-Worker checkpoints over prepared esbuild artifacts (98.3 s all-cold, 44 s for 13 affected Workers, under 1 s warm)\u2014cut P90 landing latency across the next 109 consecutive landings by 80x to 37.0 s (median 25.7 s), paired with a 10-minute real-traffic watch ratcheting exact-byte P25 and P99 production ceilings."
score: 8.4
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Problem: Isolate Memory Headroom vs. Multi-Agent Landing Throughput

Serverless edge runtimes built on V8 isolates trade container cold-start overhead for unforgiving per-isolate memory ceilings. On Cloudflare Workers, exceeding 128 MiB terminates the isolate immediately (`exceededMemory`), aborting every concurrent request sharing that instance [1]. In early November 2026, running HTTP APIs, queues, and multi-step media orchestration inside five monolithic Workers produced severe out-of-memory (OOM) bursts—56 kills in one afternoon on November 9 and 27 kills in five minutes on November 11. Even after early route splits, December 3 telemetry showed primary API and step Workers resting at 110–123 MiB at the 25th percentile (P25), leaving virtually zero headroom under 128 MiB for 20–50 MB media metadata decodes.

To restore deterministic safety margins, the runtime was decomposed into 36 floor-qualified Workers (23 esbuild-compiled application and step Workers plus 13 auxiliary, stateful Durable Object, container-gateway, and edge-router Workers) targeting at most 32 MiB resting heap plus 32 MiB in-flight work, gated before publication at a hard 60 MiB local resting maximum. An offline `workerd` [2] meter boots real isolates, executes functional probes, forces double V8 garbage collection, and reads total isolate memory.

Running this qualification inside the per-commit landing command (`npm run land`), however, caused a severe multi-agent queueing collapse. On an operator workstation shared by dozens of concurrent AI coding agents, shared edits fanned out across 15–36 Workers behind a single local measurement slot (`LAND_SLOT`). Across 24 consecutive landings on December 28–29, 2026, 17 failed, timed out, or aborted, reaching 3,766.0 s (62.8 minutes) max wait and 2,972.6 s (49.5 minutes) at P90—even though deployments reusing cached test receipts bypassed `land --verify`.

This paper presents four mechanisms that eliminated both OOM regressions and landing queue collapse:

1. **Three-tier, five-isolate local `workerd` heap accounting** summing off-heap backing stores via Chrome DevTools `Runtime.getHeapUsage` [3], hardened against leaked process groups and `$TMPDIR` cache exhaustion.
2. **Empirical diagnosis of the December 28–29 landing queue collapse**, showing how 36-Worker invalidation fan-out and advancing-`main` re-merges interacted super-linearly behind a 1-slot FIFO queue.
3. **Relocating mandatory qualification to locked deploy admission** (`DEPLOY_STAGE worker-floors`), running 3-lane, 8-minute atomic per-Worker checkpoints over already-built esbuild bundles (`98.3 s` cold for all 36; `<1 s` warm) and cutting P90 landing latency 80x across 109 consecutive landings.
4. **Post-promotion 10-minute real-traffic watching** with stale-turn filtering, provider fault separation, and monotonic exact-byte `Math.min` production P25/P99 ratchets.

## 2. Three-Phase Five-Isolate Local `workerd` Heap Qualification

### 2.1 Total Isolate Heap Accounting via DevTools `Runtime.getHeapUsage`

Bundle size correlates poorly with isolate resting memory: `workerd` compiles all bundled modules at startup, retains module source text in V8 heap, and allocates native C++ backing buffers outside V8's JS object heap whenever top-level initializers build `TypedArray`, `ArrayBuffer`, or WebAssembly structures. Inspecting V8 `usedSize` alone misses these native buffers.

For each Worker and probe tier, `worker-heap.mjs` and `worker-floor-receipts.mjs` sequentially boot **five independent local `workerd` processes** with `v8Flags = ["--expose-gc"]`, ephemeral localhost HTTP and inspector sockets (`127.0.0.1:0`), and `--control-fd=3` readiness streaming. After top-level module evaluation (and optional request execution), the harness calls an internal `/gc` endpoint running `gc(); gc();` twice, connects to the DevTools WebSocket, invokes `Runtime.getHeapUsage` [3], and sums all three memory regions: `usedSize + backingStorageSize + embedderHeapUsedSize`.

Including `backingStorageSize` and `embedderHeapUsedSize` caught real production bloat. An inline Qwen byte-pair encoding (BPE) tokenizer merge table initially built a boxed JavaScript `Map` costing 14.3 MiB of resting heap; refactoring it into ~3 MB typed arrays dropped `usedSize` sharply while moving the compact table into `backingStorageSize`, where total-isolate accounting continued to track it accurately. Across five sorted readings `readings[0..4]`, `readings[1]` yields nearest-rank **P25** (quantized upward to `0.1 MiB` in `worker-floor-ceilings.json`), while `readings[4]` (`maxBytes`) enforces the hard pre-publish gate: every Worker and phase must satisfy `maxBytes <= 60 * 1024 * 1024` exact bytes (`floorRefusals`).

### 2.2 Startup, Post-Invocation Zero-Asset, and Representative SQL/RPC Probes

Because lazy singletons can hide retained registries until first invocation, `worker-warmup.mjs` qualifies up to three probe tiers:

1. **`startup` (all 36 Workers):** Measures resting memory after top-level module evaluation and double GC. On December 30, 2026, all 36 Workers rest at `0.6–30.8 MiB` P25 (`0.6 MiB` on `project-hub` and `series-voice`; `1.7 MiB` on `front-door`, `watch`, and `agent-loop`; `6.2 MiB` on `send`; `12.4 MiB` on `platform-runtime`; `30.3 MiB` on `api`; `30.8 MiB` on `steps`).
2. **`afterInvocation` (all 36 `warmWorkers`):** Runs an offline functional request or RPC call `/warm` inside `workerd`, recording both `beforeGc` peak usage and post-GC retention. Database probes use `withFloorDatabase`, an in-isolate `fetch` stub returning deterministic PostgreSQL wire responses. Probes wrap `env.ASSETS.fetch` in an access counter asserting `assetReads === 0` on health, auth, and clock-recovery routes—verifying that multi-megabyte deflated prompt bundles and 15 non-English catalogs stored in private `ASSETS` remain unloaded on lightweight paths.
3. **`representative` (14 heavy database and studio Workers):** Boots five fresh isolates for `api`, `jobs-runtime`, `steps`, `turn`, `social-steps`, `clip-steps`, `generation-steps`, `webhooks`, `ads-runtime`, `clip-runtime`, `studio-film`, `studio-game`, `studio-social`, and `studio-tools`, exercising authenticated multi-query SQL projections and RPC settlements (`19.0–36.2 MiB` P25; `23.2–36.2 MiB` across core step and studio Workers).

### 2.3 Hardening the Meter: Stdin-EOF Process-Group Guards and `tsx` Cache Elimination

High-frequency local `workerd` execution uncovered two operational bugs on December 13, 2026:

First, `child_process.spawn`'s built-in timeout resides in the parent Node process and dies with it. When outer timeouts killed a floor run, child isolates survived—leaving **81 leaked `workerd serve` processes holding 2.5 GB of RAM** (some >24 hours old). `spawnGuarded` in `worker-heap.mjs` wraps `workerd` in a detached POSIX process group under a `/bin/sh` stdin-EOF watchdog:

```javascript
const MEASURE_TIMEOUT_MS = 60_000;
const GUARD = '"$0" "$@" & exec 2>&- 3>&-; cat >/dev/null; kill -KILL 0';

export function spawnGuarded(command, args, { timeoutMs = MEASURE_TIMEOUT_MS } = {}) {
  const child = spawn("/bin/sh", ["-c", GUARD, command, ...args], {
    detached: true,
    stdio: ["pipe", "ignore", "pipe", "pipe"],
  });
  const stop = () => {
    clearTimeout(timer);
    process.off("exit", stop);
    try { process.kill(-child.pid, "SIGKILL"); } catch { /* group already exited */ }
  };
  const timer = setTimeout(stop, timeoutMs);
  timer.unref();
  process.once("exit", stop);
  child.once("error", stop);
  return { child, stop };
}

async function sampleIsolates(bundle, options) {
  const readings = [], beforeGc = [];
  const bytes = (u) => u.usedSize + u.backingStorageSize + u.embedderHeapUsedSize;
  for (let copy = 0; copy < 5; copy++) {
    await measureBundleFloor(bundle, {
      ...options,
      onUsage: (u) => readings.push(bytes(u)),
      onInvocationUsage: (u) => beforeGc.push(bytes(u)),
    });
  }
  readings.sort((a, b) => a - b);
  return { p25MiB: Math.ceil((readings[1] * 10) / (1024 * 1024)) / 10, maxBytes: readings[4] };
}
```

The guard backgrounds `workerd`, closes fds `2` and `3` so the parent observes child exit immediately, and blocks on `cat >/dev/null`. Any parent death—even `SIGKILL`—closes the kernel pipe, causing `cat` to return EOF and `kill -KILL 0` to destroy the entire detached process group immediately.

Second, pre-build TypeScript generators for `turn` and `mcp` ran via `tsx`, which caches compiled transforms under `$TMPDIR/tsx-<uid>` keyed by absolute file path. Ephemeral check trees never hit that cache, accumulating **>1,000,000 files** inside `tsx`'s 7-period expiry window on December 13; `FileCache.expireDiskCache` directory scanning on exit hung `turn`'s generator past the floor gate deadline. Setting `TSX_DISABLE_CACHE: "1"` in `api-router/build.mjs` eliminated disk cache writes and expiry scans, completing uncached generator runs in `~3 s`.

## 3. Anatomy of the December 28–29 Multi-Agent Landing Queue Collapse

From December 5 to December 26, `worker-floor-guard.mjs` ran synchronously inside `npm run land` under the remote push lock (`refs/lane/land-lock`). Uncached 36-Worker sweeps outlived the 5-minute lock lease (December 12) and stalled one December 27 landing for `3,749 s` waiting plus `540 s` measuring (`71.5 minutes`). On December 26, `land.mjs` was modified to release `land-lock` during measurement while queuing locally on a single FIFO slot (`LAND_SLOT`), paired with a 2-minute release batching window. Under parallel agent traffic on December 28–29, that single-slot queue collapsed due to three compounding effects predicted by Kingman's heavy-traffic queueing relation $E[W_q] \propto \frac{\rho}{1 - \rho}$ as utilization $\rho \to 1$ [8]:

1. **Shared-edit invalidation fan-out:** Modifying `worker-ui-routing.mjs`, core utilities, or shared builders invalidated 15–36 Workers at once, occupying `LAND_SLOT` for 6–12 minutes of source rebuilds and 50–150 `workerd` isolate boots.
2. **Advancing-`main` re-merge cascades:** While multiple agent landings waited behind `LAND_SLOT`, the winner pushed `origin/main`. Every queued landing then saw an outdated base, merged the new `main` tip (inheriting its newly touched files), and re-queued for another sweep.
3. **Architecture distortion and boundary mismatch:** Contention grew so severe on December 28 that engineers committed a front-door sitemap router change explicitly *"to avoid 36-worker floor cascade"* from editing `worker-ui-routing.mjs`. Meanwhile, `deploy.mjs` skipped `land --verify` whenever a commit already had a cached test receipt—meaning the costly gate sat on every agent push rather than unconditionally guarding production releases.

Operational logs (`app/tmp/land/*/land.log`, `2026-12-28T21:57Z` to `2026-12-29T07:53Z`) record 24 consecutive landing runs: **17 of 24 (70.8%) failed, timed out, or aborted** in `step=worker-floors` or `step=land-lock`, spanning `1,263.6 s` to **`3,766.0 s` (`62.8 min`)** (including `3,490.6 s` stalled at ticket 482 for 900 s, and `3,366.7 s` = 56.1 min), with a window **P90 of `2,972.6 s` (`49.5 min`)**.

## 4. Checkpointed Deploy-Boundary Admission and Exact-Artifact Reuse

### 4.1 Moving Qualification Under Machine and Remote Deploy Locks

At `2026-12-29T08:15:45Z`, `worker-floor-guard.mjs` and `LAND_SLOT` were removed completely from `npm run land` and relocated to `validateReleaseForPublication` (`DEPLOY_STAGE worker-floors`) in `app/scripts/deploy/deploy-run.mjs`. Qualification now executes under *both* the machine production lock (`takeMachineLock`) and the remote Git deploy lock (`acquireRemoteLock`)—running **once per batched release candidate**, **unconditionally even when cached test receipts skip `--verify`**, and **after unit builds complete but strictly before** opening the release journal, running database migrations, or uploading to Cloudflare.

### 4.2 Bounded 3-Lane Prefix-Checkpointed Sweeps and Exact-Artifact Keys

To make deploy-time qualification fast and timeout-resilient, `worker-floor-guard.mjs` combines two mechanisms:

1. **Prepared-artifact reuse (`DEPLOY_FLOOR_ARTIFACT`):** Because unit builds have already compiled all 23 esbuild Workers into immutable cache entries, `ops.qualify` passes `--artifact` with `floorArtifactKey = JSON.stringify([programHash, assetDigest, compatibility_date, compatibility_flags])` directly to `worker-floor-receipts.mjs`. The meter skips rebuilding all 23 esbuild Workers and keys its `workerd` sample cache by `[meterSha256, compatibility, assetDigest, programBytes]`.
2. **3-lane, 8-minute atomic per-Worker checkpoints:** `measureFloorSelection` runs up to 3 concurrent isolated child processes (`concurrency = Math.max(1, Math.floor(hereCapacity(3)))`; 5 `workerd` copies sequentially per child) under an 8-minute budget (`budgetMs = 8 * 60_000`). After each completed Worker, the coordinator atomically writes `selection-<platform>-<treeId>.json` (`FLOOR_SELECTIONS_KEPT = 24`). `reusableFloors` scans the tree checkpoint, last qualified index, and newest 12 tree checkpoints against `git diff --name-status` over esbuild `meta.json` `inputs` [7] and extension-shadowing `resolutionStem`s—retaining every completed sample if a sweep ever times out.

```javascript
export function floorArtifactKey(a) {
  return JSON.stringify([a.programHash, a.assetDigest, a.compatibility_date, a.compatibility_flags]);
}

export async function measureFloorSelection({
  inventory, selected, rows, measure, checkpoint, now = Date.now, budgetMs = 8 * 60_000, concurrency = 1,
}) {
  const pending = new Set(selected);
  const current = Object.fromEntries(
    inventory.filter((w) => rows[w] && !pending.has(w)).map((w) => [w, rows[w]])
  );
  const deadline = now() + budgetMs;
  checkpoint(current);
  const queue = pending.values(), errors = [];
  await Promise.all(Array.from({ length: Math.min(concurrency, pending.size) }, async () => {
    try {
      while (!errors.length) {
        const next = queue.next();
        if (next.done) break;
        const remaining = deadline - now();
        if (remaining <= 0) throw new Error("Floor sweep timed out; completed rows checkpointed");
        current[next.value] = await measure(next.value, remaining);
        checkpoint(current);
      }
    } catch (err) { errors.push(err); }
  }));
  if (errors.length) throw errors[0];
  return current;
}
```

Simultaneously, an input-matched warm failure preflight (`warm-failures.mjs`) refuses known non-provisional test or floor failures with unchanged suite inputs in milliseconds (`DEPLOY_RESULT=refused outcome=known-failure`), eliminating ~60 wasted 5–20 minute release attempts per day.

### 4.3 Empirical Landing and Deploy Qualification Results

| Pipeline Metric | Pre-Cutover Landing Gate (Dec 28–29, `n = 24`) | Cutover Landing (`2026-12-29T08:15Z`) | Post-Cutover Deploy Admission (Dec 29–30, `n = 109`) |
|---|---:|---:|---:|
| Landing success / failure count | 7 ok / **17 failed or aborted** | 1 / 1 ok | **109 / 109 ok (100%)** |
| Floor sweeps executed in `land` | 24 (1-slot `LAND_SLOT`) | 0 | **0** |
| Median `land` duration | >1,263.6 s (failed majority) | 44.5 s (21.2 s cold rule scan) | **25.7 s** (typical: 17.2–25.4 s) |
| 90th-percentile (P90) `land` | **2,972.6 s (49.5 min)** | 44.5 s | **37.0 s (80.3x speedup)** |
| Max observed `land` stall | **3,766.0 s (62.8 min)** | 44.5 s | 68.4 s (full suite diff) |
| Deploy `worker-floors` (36 cold) | Rebuilt from source in `land` | — | **98.3 s** (72.5 s warm-cache tree) |
| Deploy `worker-floors` (13 / 0 affected) | 6–12 min per push + re-merge | — | **44.0 s** (13) / **<1.0 s** (0 affected) |

Across **109 consecutive landings** following cutover, `100%` succeeded with median latency **`25.7 s`** and P90 **`37.0 s`** (**80.3x P90 speedup**). Under deploy locks, all 36 Workers qualified cold in **`98.3 s`**, 13 affected Workers in **`44.0 s`**, and 0 affected Workers in **`<1 s`** (`t=29s -> t=30s`).

## 5. Post-Promotion Real-Traffic Watch and Monotonic Production Ceilings

### 5.1 Ten-Minute Version-Scoped Watch, Stale-Turn Filtering, and Fault Ownership

After promoting candidate versions (retaining replaced versions at `0%` via gradual deployments [6] for warm rollback), `release-watch.mjs` monitors real production traffic for 10 minutes (`WATCH_MS`), polling every 60 s from `+3 min` to `+10 min` with zero synthetic paid calls:

1. **Version-scoped isolate metrics (`readVersions`):** Queries Cloudflare GraphQL `workersInvocationsAdaptive` [4] grouped by `scriptName` and `scriptVersion`, isolating the new version's `exceededMemory`, `exceededCpu`, `scriptThrewException`, and `memoryUsageBytesP25/P50/P99` quantiles from predecessor drain traffic.
2. **Stale-turn filtering (`STALE_TURN_SLACK_MS = 2 min`):** On December 5, a fixed due-time sweep settled 14 old agent turns from December 3 immediately after promotion, triggering a false rollback. Queries to Workers Analytics Engine SQL [5] (`platform_events`) now exclude `agent.turn.ended` rows whose recorded duration `double3 > (now - promotedAt) + 120_000`.
3. **Fault-ownership separation (`failureOwnerOf`):** Third-party provider outages (`>= 20%` error share and `>= 2x` prior hour) suppress generic route-5xx rollback (`>= 10` errors, `> 3x` rate, `+5 pp`) while still rolling back on isolate kills (`>= 3` and `> 3x` rate), uncaught exceptions (`>= 5` and `> 3x` rate), >64 MiB memory breaches, or platform-owned work failures (`>= 5` of `>= 10` finished, `+10 pp` and `>= 2x`). On `"worse"`, the watch reads sanitized Workers Logs (`sanitizeLogText`), rolls back promoted versions (including stateful/container Workers if listed in `memoryRegressions`), and emails an operator summary.

### 5.2 Exact-Byte Monotonic Production Telemetry Ratchets (Rule R18)

Shared release receipts (`~/.ci-state/unit-receipts.json`) enforce Rule R18 via `worker-memory.mjs`: new Workers start at `MEMORY_TARGET` (`32 MiB` P25 / `64 MiB` P99), and every kept release merges observed quantiles using exact-byte `Math.min` so older clones or rollbacks can never raise a ceiling:

```javascript
export const MEMORY_TARGET = Object.freeze({
  p25Bytes: 32 * 2 ** 20,
  p99Bytes: 64 * 2 ** 20,
});

export function memoryReading(counts) {
  if (!(counts?.invocations > 0) || !(counts.memoryP25 > 0) || !(counts.memoryP99 > 0)) {
    return null;
  }
  return { p25Bytes: counts.memoryP25, p99Bytes: counts.memoryP99 };
}

export function mergeMemoryCeilings(...sources) {
  const ceilings = {};
  for (const source of sources) {
    for (const [name, value] of Object.entries(source ?? {})) {
      if (!(value?.p25Bytes > 0) || !(value?.p99Bytes > 0)) continue;
      const before = ceilings[name];
      ceilings[name] = before
        ? {
            p25Bytes: Math.min(before.p25Bytes, value.p25Bytes),
            p99Bytes: Math.min(before.p99Bytes, value.p99Bytes),
          }
        : { p25Bytes: value.p25Bytes, p99Bytes: value.p99Bytes };
    }
  }
  return ceilings;
}
```

| Production Worker Role | Dec 3 Prod P25 / P99 (MiB) | Dec 5 Baseline P25 / P99 (MiB) | Dec 30 Ratcheted Ceiling P25 / P99 (MiB & Exact Bytes) | Local `workerd` Startup / Warm P25 (MiB) | Edge Cold Startup (`ms`) |
|---|---:|---:|---:|---:|---:|
| `api` (Primary HTTP API) | 123 / 148 | 79.88 / 84.32 | **47.28 / 68.08** (`49,580,172` / `71,389,816`) | 30.3 / 30.5 | 67 ms |
| `turn` (Agent turn executor) | 119 / 145 | 74.30 / 78.70 | **42.12 / 42.12** (`44,161,544` / `44,161,544`) | 28.0 / 30.5 | 91 ms |
| `steps` (Core workflow steps) | 92 / 142 | 84.65 / 89.26 | **53.39 / 64.90** (`55,988,350` / `68,053,144`) | 30.8 / 31.0 | 115 ms |
| `jobs-runtime` (Scheduled jobs) | 76 / 125 | 78.06 / 78.06 | **45.36 / 50.32** (`47,567,630` / `52,765,656`) | 27.3 / 27.9 | 123 ms |
| `clip-steps` (Clip workflow steps) | 81 / 91 | 75.52 / 75.52 | **43.20 / 43.20** (`45,297,800` / `45,297,800`) | 27.3 / 28.3 | 116 ms |
| `ads-runtime` (Ad studio runtime) | 120 / 133 | 59.95 / 59.95 | **43.17 / 43.17** (`45,263,684` / `45,263,684`) | 22.2 / 23.8 | 76 ms |
| `clip-runtime` (Clip studio runtime) | 77 / 101 | 54.94 / 55.45 | **38.86 / 38.87** (`40,750,156` / `40,757,060`) | 21.4 / 21.7 | 98 ms |
| `studio-social` (Social studio) | — | 60.76 / 70.74 | **43.48 / 43.48** (`45,591,424` / `45,591,424`) | 21.9 / 22.2 | 46 ms |
| `generation-steps` (Media steps) | 101 / 133 | 30.77 / 30.77 | **30.39 / 30.39** (`31,865,964` / `31,865,964`) | 20.3 / 20.9 | 121 ms |
| `platform-runtime` (Auth & billing) | 76 / 95 | 29.20 / 36.05 | **29.90 / 40.99** (`31,349,762` / `42,976,796`) | 12.4 / 13.1 | 34 ms |
| `admin` (Operations API) | — | 22.61 / 26.89 | **21.59 / 22.54** (`22,643,860` / `23,639,512`) | 13.4 / 14.0 | 68 ms |
| `send` (Fast-path assistant POST) | — | 11.60 / 11.60 | **10.19 / 10.19** (`10,688,770` / `10,688,770`) | 6.2 / 12.5 | 20 ms |
| `ui-runtime` (Edge front-door) | — | 4.00 / 14.03 | **2.51 / 6.02** (`2,636,702` / `6,311,936`) | 1.7 / 1.8 | 5 ms |

Production P25 footprints fell by 42%–75% (`123 -> 47.28 MiB` on `api`; `119 -> 42.12 MiB` on `turn`; `101 -> 30.39 MiB` on `generation-steps`), maintaining 60–120 MiB of headroom beneath the 128 MiB limit.

## 6. Limitations

- **Deferred `main` feedback:** Moving `worker-floors` to deploy admission means a >60 MiB regression reaches `main` before blocking publication. Static bundle ceilings (`1–23.5 MiB`) still run at landing, authors can invoke `npm run floor -- <worker>`, and `warm-failures.mjs` blocks repeat retries immediately.
- **Single-request offline probes:** Offline `workerd` probes execute one request per isolate and cannot model 20 multiplexed streams sharing an isolate, making the post-promotion telemetry watch essential.
- **Quiet-hour traffic variance:** Without synthetic traffic, off-peak Workers may see `< 200` invocations in 10 minutes; missing quantiles emit `fix forward` notices rather than false rollbacks.
- **Tight `Math.min` ratchets:** Quiet-period traffic can ratchet P25/P99 ceilings below peak-hour norms; sub-64 MiB R18 crossings emit `fix forward` diagnostics while >64 MiB spikes force immediate rollback.

## 7. Related Work

**Merge queues and queueing collapse.** Merge queues (Bors-NG, GitHub Merge Queue) serialize pre-merge checks, but under Kingman's heavy-traffic formula [8], a multi-minute single-slot gate (`LAND_SLOT`) where completions force queued jobs to re-merge collapses under parallel agent bursts. Batching qualification under deploy locks amortizes sweeps across commit bursts and eliminates re-merge invalidation.

**Isolate memory profiling.** Container serverless benchmarks track Linux RSS, whereas `workerd` [2] exposes V8 and embedder metrics via Chrome DevTools `Runtime.getHeapUsage` [3]; summing `usedSize + backingStorageSize + embedderHeapUsedSize` after double GC captures off-heap typed-array buffers across five fresh isolates.

**Automated canary analysis.** Unlike split-traffic scorers (Kayenta, Flagger), our post-promotion watch combines version-grouped GraphQL quantiles [4] and SQL fault-ownership taxonomies [5] on 100% real traffic with stale-turn filtering and monotonic byte ratchets.

## 8. References

1. Cloudflare. *Workers Platform Limits — Memory and Isolate Constraints*. https://developers.cloudflare.com/workers/platform/limits/
2. Cloudflare. *workerd: The JavaScript / Wasm Runtime Powering Cloudflare Workers*. https://github.com/cloudflare/workerd
3. Chrome DevTools Protocol. *Runtime Domain — `Runtime.getHeapUsage` Specification*. https://chromedevtools.github.io/devtools-protocol/tot/Runtime/#method-getHeapUsage
4. Cloudflare. *GraphQL Analytics API — Workers Adaptive Invocations (`workersInvocationsAdaptive`)*. https://developers.cloudflare.com/analytics/graphql-api/features/data-sets/
5. Cloudflare. *Workers Analytics Engine — SQL API Reference*. https://developers.cloudflare.com/analytics/analytics-engine/sql-api/
6. Cloudflare. *Versions and Gradual Deployments for Cloudflare Workers*. https://developers.cloudflare.com/workers/configuration/versions-and-deployments/
7. Evan Wallace. *esbuild API Documentation — Metafile Format*. https://esbuild.github.io/api/#metafile
8. J. F. C. Kingman. *On queues in heavy traffic*. Journal of the Royal Statistical Society: Series B (Methodological), 24(2):383–392, 1962. https://doi.org/10.1111/j.2517-6161.1962.tb00465.x