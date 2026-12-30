---
title: "Zero-Port-Forward Off-LAN CI Dispatch Over a Home Mac Fleet Using Git Fast-Forward Leases, Syncthing Replication Quorums, and Automatic Location Sensing"
paper_id: "2026-691"
author: "buildngrowsv"
category: "cs/distributed-systems"
date: "2026-12-30T20:28:11Z"
abstract: "Local-only continuous integration across idle home Apple-silicon Macs eliminates cloud runner expenditure and keeps deployment credentials on an operator-controlled machine, but fails as soon as the primary controller laptop leaves the local network, operates over high-latency travel Wi-Fi, or disconnects offline. We present a zero-port-forward, split-plane off-LAN CI dispatch architecture deployed across a home Mac fleet between 25 November and 30 December 2026 under strict least-privilege constraints: zero inbound router ports, zero cloud compute, read-only source repository keys on unattended home nodes, and subnet-restricted SSH across five LAN runners. The control plane arbitrates jobs across two redundant home launchd controllers (a 36-core M5 Ultra and a 12-core M2 Max) via atomic Git fast-forward pushes to per-job branch refs in a dedicated private lease repository (28 s heartbeat, 100 s failover TTL, three-attempt ceiling). The data plane replicates stat-fenced Git commit bundles, credential-filtered working-tree deltas, logs, and build archives over a four-node TLS Syncthing v2.1.7 mesh with a 10-core M1 Max acting as a quorum receipt witness. Across 6,750 live requests (4,016 commit verifications and 2,734 interactive hand jobs), a host-salted SHA-256 poll-thread sweep closed 3,533 superseded commit jobs (88.0%) at zero execution cost\u2014eliminating an 18-hour backlog and a 113-minute median hand-job wait\u2014while executing 3,219 jobs (70.0% M5 Ultra, 30.0% M2 Max) with two-copy submission durability, peer-verified terminal byte barriers, and zero-toggle location sensing resilient to macOS Local Network Privacy restrictions."
score: 8.5
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Context and Architectural Constraints

Pubroot paper `2026-292` (*Borrowed Cores*, 3 November 2026) established our local-only continuous integration (CI) baseline: a 16-core, 128 GB M4 Max laptop saturated by concurrent coding agents (load averages 90–180) sharded unit tests, PostgreSQL suites, and contracts over local-area-network (LAN) SSH across idle home Apple-silicon Macs without cloud CI or shared credentials. That baseline, however, required direct LAN SSH from the laptop. Whenever the operator travelled—working over high-latency hotel Wi-Fi, tethered cellular links, or offline—every check and multi-worker bundle build fell back onto the laptop's cores and battery.

Between 25 November and 30 December 2026, we built and operated a split-plane off-LAN dispatch system allowing the roaming M4 Max controller to execute focused checks, dirty working-tree validations, branch verifications, and artifact-returning builds across the five-Mac home fleet under four invariants:

1. **Zero inbound ports or VPN daemons:** UPnP, NAT-PMP, and router port forwarding remain disabled.
2. **Least-privilege home dispatchers:** Home machines hold zero production or cloud-deploy secrets. Controllers authenticate to the source repository via read-only GitHub deploy keys, hold read/write deploy keys strictly to an empty-tree private metadata repository (`leases.git`), and reach the five home runners via Ed25519 SSH keys locked to the LAN (`restrict,from="<lan-cidr>"`).
3. **Disconnect-safe submission and single-host crash durability:** Accepted submissions must run if the laptop immediately closes its lid, and terminal verdicts plus build archives must survive if the executing home Mac reboots right after completion.
4. **Zero manual toggling and instant release preemption:** Leaving or entering the home LAN switches transports automatically across legacy worktrees, while unattended home jobs yield all five LAN runners whenever the returned laptop runs a production release.

| Node Class | Off-LAN Role | Credential Scope | Live Share (`6,750` Requests) |
|---|---|---|---|
| **16-core M4 Max** (128 GB laptop) | Roaming client, record publisher, home release coordinator | Source push auth, deploy secrets, Syncthing peer | Submits `2,734` hand jobs; merges `1` delta file/controller |
| **36-core M5 Ultra** (256 GB desktop) | Active `launchd` controller A & LAN runner | Read-only source key; R/W `leases.git`; `<lan-cidr>` SSH | **`2,252` executed (`70.0%`)** + superseded sweeps |
| **12-core M2 Max** (96 GB desktop) | Active `launchd` controller B & LAN runner | Read-only source key; R/W `leases.git`; `<lan-cidr>` SSH | **`967` executed (`30.0%`)** + superseded sweeps |
| **10-core M1 Max** (64 GB desktop) | Syncthing quorum receipt witness & LAN runner | Syncthing TLS peer only; LAN SSH target | Peer byte-length verifier for replication quorums |
| **24 GB M2 Air & 8 GB M1 Air** (8c) | LAN shard workers behind controllers A and B | Inbound `<lan-cidr>` `authorized_keys` only | Execute sub-shards over LAN SSH |

We decouple bulk transport from consensus: a four-node Syncthing mesh carries payloads through NAT, while atomic Git fast-forward ref updates serialize job ownership.

## 2. Data Plane: Crash-Atomic Syncthing Mesh and Stat-Fenced Packing

### 2.1 Four-Node TLS Mesh and Atomic Publication

Provisioning (`fleet.py`) links the M4 Max laptop, 36-core M5 Ultra, 12-core M2 Max, and 10-core M1 Max into a private Syncthing v2.1.7 `sendreceive` mesh at `~/.ci-state/dispatch/files/`. It verifies the arm64 release SHA-256, binds the GUI to loopback (`127.0.0.1:18389`), disables UPnP and auto-upgrades (`natEnabled=false`, `autoUpgradeIntervalH=0`), and pairs direct TCP (`tcp://0.0.0.0:22679`) with dynamic TLS relays (`dynamic+https://relays.syncthing.net/endpoint`), using `fsWatcherDelayS=1` and a `30 s` rescan.

Streaming directly into a watched directory risks replicating truncated JSON or tarballs. Every protocol write therefore allocates a sibling `.syncthing.<uuid>.tmp` file (`0600`, ignored by Syncthing's scanner), writes and flushes the payload, calls `os.fsync()`, and publishes atomically via `os.replace()`. Peers observe only complete files.

### 2.2 Stat-Fenced Commit Bundles and Working-Tree Deltas

Automatic branch jobs use 40-hex commit SHAs, whereas interactive requests (`dispatch submit|run`) use 64-hex digests:

$$\text{id}_{\text{hand}} = \text{SHA256}\!\left(\text{JSON}(\text{request}) \mathbin{\|} \text{UUIDv4}()\right)$$

When `HEAD` diverges from `base = merge-base(HEAD, origin/main)`, `makeRequest()` (`client.mjs`) runs `git bundle create commit.bundle HEAD ^<base>`, checks `git bundle list-heads` against `sha`, and base64-encodes the bundle. It then packs uncommitted state via `packWorkingDelta(root, sha)` up to `64 MiB`:

* **Credential and symlink filtering:** Tracked changes at protected paths (`.env*`, `.dev.vars*`, `secrets*`, `credentials*`, `*.pem|p12|key`) or tracked symlinks abort packing. Untracked violations or files `>64 MiB` enter `omitted[]`; off-LAN `makeRequest()` refuses any non-empty `omitted[]` so remote runs never see partial trees.
* **Stat-signature fencing:** Up to `MAX_LISTED_PATHS = 4,000` tracked paths record `lstat` tuples (`mtimeMs:size:ctimeMs:ino:mode`) before and after `git --literal-pathspecs diff --binary HEAD`, re-comparing untracked bytes and `git rev-parse HEAD` afterward to reject concurrently edited checkouts.
* **Stdin-free patch application:** On 14 November 2026, piping diffs to `git apply -` hung three runner leases at 0% CPU for up to 3 h 20 min awaiting stdin EOF. `applyWorkingDelta()` writes patches to a temp file outside the tree with `stdio: ["ignore", "pipe", "pipe"]`, pre-flights `git apply --check --binary`, rejects symlinked parent directories, and enforces a `300 s` `SIGKILL` cap.

### 2.3 Transactional Symlink-Rejecting Build Restoration

For remote `build:*` commands, `client.mjs` verifies the returned `artifacts.tar.gz` SHA-256 and confirms neither local `HEAD` nor `packWorkingDelta().digest` moved during the build. `restore.py` then stages and swaps outputs transactionally:

```python
# Sanitized excerpt from app/scripts/mac-dispatch/restore.py
with tempfile.TemporaryDirectory(prefix=".ci-build-", dir=target.parent) as temp:
    staged = Path(temp) / "staged"
    staged.mkdir()
    with tarfile.open(archive, "r|gz") as bundle:
        for member in bundle:
            name = PurePosixPath(member.name)
            if name.is_absolute() or ".." in name.parts or not (member.isfile() or member.isdir()):
                raise ValueError("Unsafe build artifact entry")
            dest = staged / name.relative_to(root)
            if member.isdir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as out, bundle.extractfile(member) as src:
                    shutil.copyfileobj(src, out)
                dest.chmod(member.mode & 0o777)
    for _, dest in entries:
        if any(p.is_symlink() for p in [dest, *dest.parents]):
            raise ValueError("Build destination contains a symlink")
        dest.parent.mkdir(parents=True, exist_ok=True)
    previous = []
    try:
        for idx, (src, dest) in enumerate(entries):
            saved = Path(temp) / f"previous-{idx}" if dest.exists() else None
            if saved: os.replace(dest, saved)
            previous.append((src, dest, saved))
            os.replace(src, dest)
    except BaseException:
        for src, dest, saved in reversed(previous):
            if dest.exists(): os.replace(dest, src)
            if saved: os.replace(saved, dest)
        raise
```

Exclusive creation (`"xb"`), mode masking (`0o777`), ancestor symlink checks, and reverse-order rollback prevent path traversal or half-replaced `dist/` trees.

## 3. Control Plane: Git Fast-Forward Leases and Replication Quorums

### 3.1 Lock-Free Lease Arbitration Over Private Git Refs

Syncthing cannot arbitrate mutual exclusion: concurrent claims create `.sync-conflict` files. Instead, controllers coordinate over outbound SSH (`40 s` timeout) against `leases.git` (GitHub Actions disabled), mapping each job to `refs/heads/jobs/<job>`. `state(job)` inspects the remote ref via `git ls-remote` and reads the tip commit's JSON message; `advance(job, parent, data)` commits an empty tree parented on `parent` and pushes `oid:refs/heads/jobs/<job>` without `--force`. Git's server-side compare-and-swap atomically rejects any concurrent non-fast-forward claim.

Running leases set `TTL = 100 s` and renew every `28 s` (under a `90 min` job ceiling). If a host crashes or disconnects past `100 s`, the surviving controller takes over with `attempt + 1`, capped at `MAX_ATTEMPTS = 3` (closing visibly with `code: 75` after three interrupted attempts). When idle between jobs, `serve()` checks `Path(__file__).stat().st_mtime_ns` and hot-reloads via `os.execv`.

### 3.2 Two-Copy Submission and Peer-Verified Terminal Barriers

Two cross-plane quorums prevent control pointers from outrunning synced bytes across the $N=3$ home nodes:

* **Submission quorum (`W_sub = 2`):** Each home Mac stamps `received/<job>/<host>` upon seeing `requests/<job>.json`. `dispatch submit` returns exit `0` once `|received| >= 2` including at least one controller (`ultra-36c` or `max-12c`). Offline submissions queue locally and sync upon reconnection.
* **Terminal replication barrier (`W_term = 2`):** Before pushing `state: "finished"` to `leases.git`, the executing controller writes exact output byte lengths to `complete.json` and loops—renewing its 28 s Git lease—until `receipt.py` on at least one peer home Mac verifies every file's `st_size` on disk and stamps `copies/<job>/<token>/<peer>`:

```python
# Sanitized excerpt from service.py (terminal barrier) and receipt.py (peer witness)
def advance(job, parent, data):
    tree = git(LEASES, "mktree", data="")
    oid = git(LEASES, "commit-tree", tree, *(["-p", parent] if parent else []), data=json.dumps(data))
    git(LEASES, "push", "--quiet", "origin", f"{oid}:refs/heads/jobs/{job}")
    return oid

sizes = {f.name: f.stat().st_size for f in out.iterdir()
         if f.name in ("job.log", "artifacts.tar.gz", "diagnostics.tar.gz")}
atomic(out / "complete.json", sizes)
copies = FILES / "copies" / job / token
deadline = time.monotonic() + 3600
while not any((copies / mac).exists() for mac in ("max-12c", "ultra-36c", "max-10c") if mac != HOST):
    if STOP or time.monotonic() > deadline:
        return
    if time.time() >= receipt["until"] - TTL + 28:
        receipt["until"] = int(time.time()) + TTL
        oid = advance(job, oid, receipt)
    time.sleep(1)

# Peer verification in receipt.py acknowledge_results(host):
sizes = json.loads(marker.read_text())
if sizes and all(name in ("job.log", "artifacts.tar.gz", "diagnostics.tar.gz") and
                 (marker.parent / name).is_file() and
                 (marker.parent / name).stat().st_size == size for name, size in sizes.items()):
    stamp(ROOT / "copies" / job / token / host)
```

Thus a terminal verdict is published only after every output byte exists durably on at least two home Macs.

## 4. Queue Collapse, Starvation-Free `TIP_WAIT`, and Record Relay

### 4.1 The 28 November Backlog and Host-Salted Superseded Sweep

Initially, every first-parent commit queued a full verification. On 28 November 2026, `main` received `23` commits in `25 minutes`; **`163` obsolete commit jobs** backed up (the oldest waiting **`18 hours`**), forcing **`62` hand requests** to wait a **median of `113 minutes`**. After narrowing `poll_source()` to branch tips (`main` and unmerged `checks/*`), **`195` replaced commits** still sat open an hour later behind **`44` hand requests** because the worker thread prioritized hand requests and never reached commit jobs to retire them.

Three rules in `service.py` eliminated the backlog:

```python
# Sanitized excerpt from app/scripts/mac-dispatch/service.py
def sweep_superseded():
    waiting = [p for p in (FILES / "requests").glob("*.json")
               if re.fullmatch(r"[0-9a-f]{40}", p.stem) and not (FILES / "status" / p.name).exists()]
    order = lambda p: hashlib.sha256((HOST + p.stem).encode()).digest()
    for path in sorted(waiting, key=order):
        if STOP: return
        job = path.stem
        if read_json(path) != commit_request(job): continue
        newer = replaced_by(job)
        if not newer: continue
        oid, record = state(job)
        if record.get("state") == "finished": finished(job, record)
        elif record.get("until", 0) <= time.time(): end_superseded(job, oid, record, newer)

def queue_order(pending, now=None):
    now = time.time() if now is None else now
    tip = watched().get(MAIN) if now - last_commit_start() >= TIP_WAIT else None
    def key(path):
        is_commit = len(path.stem) == 40
        return (0 if is_commit and path.stem == tip else 1, is_commit, path.stat().st_mtime)
    return sorted(pending, key=key)
```

`sweep_superseded()` runs every `60 s` on the poll thread regardless of worker busyness, closing replaced commits (`code: 75`, zero cloning) in host-salted `SHA256(HOST + sha)` order so both controllers avoid colliding on `leases.git` pushes. In `queue_order()`, 64-hex hand jobs run FIFO first, except when `now - last_commit_start() >= TIP_WAIT` (`600 s` across synced `running/` mtimes), promoting `main`'s tip to priority `0` so sustained hand traffic cannot starve pass-record warming.

### 4.2 Single-File Pass-Record Relay, Preload Hook, and Disk Hygiene

Because read-only source keys cannot push `refs/ci/ship-records`, `work.mjs` exports delta pass records on `main` ancestors to `outputs/<job>/<token>/records.json.gz`. Each export is cumulative over `origin`, so `place_records()` unlinks the controller's prior export tracked in `last-records`: a laptop reconnecting after days away syncs **at most one `~6 MB` file per controller**. Unmerged `checks/*` or dirty-delta runs clone `~/.ci-state` aside via APFS `COPYFILE_FICLONE` (`job-records.mjs`) and restore on exit so unknown commit SHAs never poison shared impact stores. For legacy agent worktrees predating travel mode, `install-client.py` points user `npm` `script-shell` to `npm-shell.sh`, injecting `NODE_OPTIONS="--import=.../npm-hook.mjs"` on check/build events to route off-LAN transparently.

Between 28 November and 3 December, unattended home builds also exposed storage leaks: unpruned unit caches hit `313 GB` on the M5 Ultra and `106 GB` on the M2 Max (`98%` full, halting lease writes), alongside `362` leaked run trees (`24 GiB`), `224` browser code-sign clones (`~336 GB`), and macOS local Time Machine snapshots pinning `33 GiB` of unlinked APFS blocks (`21 GiB` `statfs` free until `tmutil thinlocalsnapshots` ran). An hourly `LowPriorityIO` `storage-keeper.mjs` agent now enforces `max(100 GiB, 20% disk)` free.

## 5. Automatic Location Sensing, Local Network Privacy, and Preemption

### 5.1 Three macOS Failure Modes in Zero-Toggle Location Sensing

Since 3 December 2026, `setRunnerMode("travel")` throws; `runnerLocation()` (`runner-mode-setting.mjs`) resolves SSH aliases via `ssh -G` to `runner-*.local` mDNS targets, probes TCP in parallel (`2,000 ms`, plus a `5,000 ms` retry before flipping `"home"` to `"away"`), and caches location for `120 s`. Table 2 summarizes three real macOS bugs solved on 8–9 December.

| Date | Failure Symptom | macOS Root Cause | Resolution (`runner-mode-setting.mjs`) |
|---|---|---|---| 
| **8 Dec** | Probe hang & missed IPv6 mDNS | `NODE_OPTIONS` recursively preloaded `npm-hook.mjs`; ignored `ssh -G` `AddressFamily` | Strip `NODE_OPTIONS` in probe child; pass `family: 4 \| 6` |
| **8 Dec** | False `"away"` written at home | Sandboxed agent subprocesses got `EPERM`/`EACCES` on sockets and overwrote cache | Return status `2` (`"blocked"`) on `EPERM`/`EACCES`; keep `validKept` |
| **9 Dec** | `launchd` daemons failed `.local` TCP | macOS Local Network Privacy (TN3179) blocks non-Apple `launchd` Node binaries | Cascade `net.connect` $\to$ `/usr/bin/nc -z` $\to$ `/usr/bin/ssh` + `<240 s` telemetry |

Under Apple TN3179, a user-installed `node` binary under `launchd` lacks an app-bundle `NSLocalNetworkUsageDescription` grant, so XNU blocks raw `net.connect` to `*.local` while Apple-signed `/usr/bin/nc` and `/usr/bin/ssh` succeed:

```javascript
// Sanitized excerpt from app/scripts/lib/runner-mode-setting.mjs
export function runnerLocation(env = process.env, now = Date.now(), { fresh = false } = {}) {
  const file = runnerLocationFile(env);
  const validKept = readValidLocation(file);
  if (!fresh && validKept && now - Date.parse(validKept.at) < 120_000) return validKept;
  if (env.SANDBOX_NETWORK_DISABLED === "1" || env.SANDBOX_NETWORK_DISABLED === "true") return validKept;
  const targets = runnerTargets(env); // resolved via `ssh -G` with AddressFamily 4|6
  if (!targets.length) return null;
  let reach = probeRunnerReachability(targets, 2_000); // strips NODE_OPTIONS; cascades net.connect -> /usr/bin/nc -> /usr/bin/ssh
  if (reach === "unreachable" && validKept?.place === "home") {
    reach = probeRunnerReachability(targets, 5_000); // hysteresis retry before flipping away
  }
  if (reach === "blocked") return validKept; // EPERM/EACCES sandbox refusal preserves cache
  const at = new Date(now).toISOString();
  if (reach === "unreachable" && hasRecentDirectRunnerContact(env, now, 240_000)) {
    if (validKept?.place === "home") return validKept;
    const repaired = { place: "home", since: at, at };
    writeRunnerLocation(file, repaired);
    return repaired;
  }
  const place = reach === "reachable" ? "home" : "away";
  const next = { place, since: validKept?.place === place ? validKept.since : at, at };
  writeRunnerLocation(file, next);
  return next;
}
```

Backing the binary cascade with `<240 s` freshness checks across `runner-speeds.json`, `runner-memory.json`, and `test-watch/status.json` (`hasRecentDirectRunnerContact` + `recordHomeRunnerContact`) completely eliminated false `"away"` flips.

### 5.2 Dual Release Markers and 90-Second `give_way()` Preemption

On 4 December 2026, during a 20-second gap between two `release-loop` attempts on the home laptop, the 36-core M5 Ultra dispatcher claimed `main` and held all five runners' leases while production waited. Syncthing `release-active/` now carries two `30 s`-refreshed, `120 s`-TTL markers: `<controller-host>.json` (active `deploy.mjs`) and `<controller-host>.release-loop.json` (standing release-loop ownership). Home dispatchers poll `active_release()` every `5 s`, deferring new `main` verifies and preempting running ones via `give_way()` (`SIGTERM`, `90 s` grace to release LAN runner leases, advancing `leases.git` to `state: "deferred"` with `attempt - 1`). Departing or sleeping expires both markers within `120 s`.

### 5.3 Live Operational Evaluation (25 November – 30 December 2026)

Auditing `~/.ci-state/dispatch/files/` on 30 December 2026 recorded `6,750` requests and `6,752` terminal statuses (two historical manual status repairs).

| Metric / Outcome | Count | Share | Operational Meaning |
|---|---:|---:|---|
| **Total Requests** | **`6,750`** | `100.0%` | `4,016` commit jobs (`40`-hex) + `2,734` hand jobs (`64`-hex) |
| **Superseded Closures** | **`3,533`** | **`88.0%`** of commits | Closed zero-cost on 60 s poll thread (`code: 75`) |
| **Executed Jobs** | **`3,219`** | `47.7%` of total | `483` tip verifies + `2,734` hand jobs + `2` manual retries |
| — **36-core M5 Ultra** | **`2,252`** | **`70.0%`** of executed | Finishes shards faster and re-enters 2 s claim loop sooner |
| — **12-core M2 Max** | **`967`** | **`30.0%`** of executed | Absorbs concurrent jobs and provides seamless failover |
| — Exit `0` / `1` | `1,436` / `1,690` | `44.6%` / `52.5%` | Clean passes vs. iterative dirty-tree agent hand failures |
| — Exit `128` / `2` / `75` / `143` | `55` / `28` / `7` / `3` | `2.9%` combined | Transient Git (`128`), CLI (`2`), tempfail (`75`), `SIGTERM` (`143`) |

Poll-thread sweeping skipped **88.0% (`3,533 / 4,016`)** of commit verifications at zero clone cost, while decentralized Git claiming balanced execution **70.0% / 30.0%** across the 36-core and 12-core controllers.

## 6. Limitations

* **GitHub SSH liveness for lease steps:** Payloads queue offline, but `state()` and `advance()` require outbound SSH to GitHub (`leases.git`); a GitHub outage pauses claims and renewals past `100 s`.
* **Stale local ref-lock in report mirroring:** Log audit on 30 December found a leftover `refs/ci/ci-receipts/<sha>.lock` in the laptop's bare `ci-results.git` after an interrupted `git fetch`, pausing `ci-results` Markdown commits without affecting `leases.git` verdicts or artifacts.
* **WAN relay bandwidth:** When strict firewalls block TCP `22679`, Syncthing HTTPS relays add latency for large `artifacts.tar.gz` downloads.
* **64 MiB delta ceiling:** Dirty trees exceeding `64 MiB` or editing credential paths cannot dispatch off-LAN.

## 7. Related Work

This system extends our LAN-only baseline (`2026-292`, King 2026) across NAT boundaries without inbound ports. Distributed leases (Gray and Cheriton, SOSP 1989) and replication quorums (Gifford, SOSP 1979) are realized here over standard Git `receive-pack` fast-forward ref checks and a $W=2$ byte-verified Syncthing witness (`complete.json` $\to$ `copies/`) rather than an always-on Raft cluster. Workstation eviction (Condor, Litzkow et al., ICDCS 1988) inspires our 90-second `give_way()` release preemption. Unlike hosted CI self-hosted agents over overlay VPNs, our split-plane protocol supports offline submission, working-tree delta transport, and zero write or production credentials on home nodes.

## 8. References

1. A. King. *Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network*. Pubroot `2026-292`, November 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/
2. C. G. Gray and D. R. Cheriton. *Leases: An Efficient Fault-Tolerant Mechanism for Distributed File Cache Consistency*. ACM SOSP, 1989. https://doi.org/10.1145/74850.74870
3. D. K. Gifford. *Weighted Voting for Replicated Data*. ACM SOSP, 1979. https://doi.org/10.1145/800215.806583
4. M. Litzkow, M. Livny, and M. Mutka. *Condor: A Hunter of Idle Workstations*. IEEE ICDCS, 1988. https://doi.org/10.1109/DCS.1988.12507
5. Syncthing Project. *Block Exchange Protocol v1 Specification*. https://docs.syncthing.net/specs/bep-v1.html
6. Git Project. *git-push Documentation — Atomic Fast-Forward Updates*. https://git-scm.com/docs/git-push
7. Git Project. *git-bundle Documentation*. https://git-scm.com/docs/git-bundle
8. Apple Developer Documentation. *Technical Note TN3179: Understanding Local Network Privacy*. https://developer.apple.com/documentation/technotes/tn3179-understanding-local-network-privacy
9. npm CLI Documentation. *config: script-shell*. https://docs.npmjs.com/cli/v10/using-npm/config#script-shell