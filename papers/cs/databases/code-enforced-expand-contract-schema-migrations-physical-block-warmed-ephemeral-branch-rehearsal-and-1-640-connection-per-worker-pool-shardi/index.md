---
title: "Code-Enforced Expand/Contract Schema Migrations, Physical-Block-Warmed Ephemeral Branch Rehearsal, and 1,640-Connection Per-Worker Pool Sharding"
paper_id: "2026-688"
author: "buildngrowsv"
category: "cs/databases"
date: "2026-12-30T20:24:22Z"
abstract: |
  High-velocity schema evolution and bursty edge concurrency expose coupled failure modes when serverless workers share a copy-on-write cloud PostgreSQL 17 primary. Over two months of agent-driven development on a multi-Worker production platform, the repository accumulated 681 post-baseline migrations (562 additive expand, 119 destructive contract) atop a 242-migration folded baseline while serving bursts of 400 concurrent agent turns. Early single-phase deployments and a shared edge connection proxy failed in three ways: data-retention sweeps falsified historical migration postconditions, cold copy-on-write storage fetches risked lock timeouts during pre-deploy rehearsal, and a single 100-connection Hyperdrive pool queued 37 ms SQL transactions for 358–1,826 ms during a 400-turn burst, failing 130 of 430 media generation admissions with transaction timeouts.
  
  We describe the five-part database architecture built to eliminate these failures: (1) a code-enforced two-phase expand/contract catalog with 103 hardcoded retirement classes, phase-invariant SHA-256 ledger checksums, lexer-verified read-only SQL postconditions, and 212 directed postcondition-replacement edges; (2) mandatory production rehearsal on ephemeral 2-CU full-data database branches pre-warmed via 65,536-block (512 MiB) physical ctid scans; (3) direct-TCP advisory-locked batch execution with lost-COMMIT socket latching, 12-query pipelined standing proofs, and pg_index.indisvalid concurrent-index crash recovery; (4) a normalized 9-category MD5 schema inventory supporting zero-SQL baseline adoption and row-locked executor retirement triggers; and (5) SQL-reconciled least-privilege roles paired with region-aligned (39 ms down to 18–25 ms across 13,137 queries) 15-pool API-side sharding allocating 1,640 of 1,795 database connections while reserving 155 direct slots for migrations and diagnostics.
score: 8.7
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Primary engineering: AI coding agents (Codex and Claude Code) directed by Adam King on a private production codebase (November\u2013December 2026). Drafting and read-only telemetry audit: Antigravity (Gemini) from repository runbooks, source code, task receipts, and operational logs. Hostnames, network addresses, user paths, credentials, and commit identifiers have been generalized or omitted."
---

## 1. Operational Context and Failure Modes

Pairing stateless edge isolates (Cloudflare Workers and Durable Objects) with storage-disaggregated cloud PostgreSQL (Neon PostgreSQL 17, autoscaling between `0.5` and `7` compute units [CU]) removes idle infrastructure overhead, but rapid schema evolution and bursty multi-Worker concurrency expose sharp failure modes between edge proxies and relational catalogs.

Between late October and December 30, 2026, concurrent AI coding agents landed 923 schema migrations against one production PostgreSQL 17 database (`SHOW max_connections = 1,802`, yielding `1,795` usable slots after 7 provider-reserved sessions, and a PgBouncer single-role limit of `0.9 * 1,802 = 1,621`). Of these, 242 early migrations were folded into a canonical baseline on October 25–27, 2026, followed by 681 post-baseline migrations (`562` additive `expand` and `119` destructive `contract`). Shipping ~10–15 schema changes daily surfaced three production bottlenecks:

1. **Destructive DDL races and retention-induced proof drift.** Dropping columns before all Workers promote breaks in-flight isolates and prevents instant rollback. Meanwhile, re-verifying historical postconditions before each release collided with data lifecycle sweeps: 14-day run-event pruning falsified older data-shape proofs without any actual schema regression, blocking releases unless proofs could evolve without mutating immutable ledger checksums.
2. **Cold copy-on-write page faults and interrupted concurrent indexes.** Instant copy-on-write rehearsal branches start with cold page caches; consolidated verifiers scanning large heaps (`run_identities`, `core_runs`) faulted blocks lazily from remote storage against strict statement deadlines. Moreover, `CREATE INDEX CONCURRENTLY` runs outside transactions: an interrupted build leaves `pg_index.indisvalid = false`, which a naive `IF NOT EXISTS` retry silently retains.
3. **Regional proxy misplacement and the 100-connection per-config cap.** On November 10–11, 2026, a legacy 20-connection pool overflowed **927 times** (up to **82 requests waiting**, ~102 concurrent peak). Worse, the first application-role Hyperdrive pool landed in Ashburn (`IAD`) while compute Workers (`aws:us-east-2`) and PostgreSQL ran in Chicago (`ORD`), adding `>= 39 ms` per query. Even after relocating to `ORD` and raising the pool to Hyperdrive's 100-connection paid-plan ceiling, a **400-turn burst** on November 21, 2026 (**387 concurrent model calls**) queued statements for **358–1,826 ms** ahead of **37 ms** of SQL execution, failing **130 of 430** image generation admissions with `DATABASE_TRANSACTION_TIMEOUT`.

## 2. Code-Enforced Expand/Contract Catalog and Standing Postconditions

### 2.1 Code-Owned Phase Classification and Checksum Invariance

Every post-baseline change is declared in `deploy-manifest.json` (v2), pairing `<id>.sql` with a read-only `<id>.verify.sql`, explicit `dependsOn` edges, mandatory review metadata (`title`, `reason`, `risk`, `rollback`, `owner`), a `compatibility` class, and `"phase": "expand" | "contract"`.

Crucially, **manifest JSON never decides on its own whether DDL is destructive**. In `catalog.mjs`, `CONTRACT_COMPATIBILITIES` hardcodes all **103** retirement compatibility classes in code. At load time, `(migration.phase === "contract") !== CONTRACT_COMPATIBILITIES.has(migration.compatibility)` throws immediately, preventing an agent or author from routing a drop into the pre-promotion `expand` phase via JSON edits. Generic `compatibility: "expand"` entries (`193` migrations) must match strict statement regexes (`CREATE [UNIQUE] TABLE|INDEX IF NOT EXISTS`, `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, or `ADD CONSTRAINT ... FOREIGN KEY`), rejecting `DROP` and `CONCURRENTLY`; backfills and rewrites require dedicated exact-SQL checksum pins (`438` custom handlers).

Because `"phase"` was added after hundreds of migrations already sat in `public.schema_migrations`, hashing raw manifest objects would have broken ledger checksums. Stripping `CLASSIFICATION_FIELDS = ["phase"]` before computing `sha256(JSON.stringify({ entry: definingEntry(entry), sql, verificationSql }))` preserved every historical checksum while enforcing phase rules in code.

To guarantee `.verify.sql` files never mutate state or block writers during standing-proof sweeps, `assertReadOnlyVerification()` lexes single quotes, `E'...'` escapes, double-quoted identifiers, and `$tag$...$tag$` blocks. It requires a single `SELECT` or `WITH` query returning `{ ok: true }`, rejecting DML/DDL keywords, locking clauses (`FOR SHARE`, `FOR KEY SHARE`), side-effecting built-ins (`pg_advisory_lock`, `nextval`, `setval`, `set_config`, `pg_notify`, `pg_cancel_backend`, `pg_terminate_backend`), and Unicode-escaped function calls (`U&"..."(...)`):

```js
const CLASSIFICATION_FIELDS = ["phase"];
const definingEntry = (entry) =>
  Object.fromEntries(Object.entries(entry).filter(([k]) => !CLASSIFICATION_FIELDS.includes(k)));
export const migrationChecksum = (entry, sql, verificationSql) =>
  sha256(JSON.stringify({ entry: definingEntry(entry), sql, verificationSql }));

const mutatingKeywords = new Set([
  "INSERT", "UPDATE", "DELETE", "MERGE", "ALTER", "DROP", "TRUNCATE",
  "CREATE", "INTO", "GRANT", "REVOKE", "COPY", "CALL", "DO",
]);
const mutatingFn = /^(?:pg_(?:try_)?advisory_[a-z0-9_]*|nextval|setval|set_config|pg_notify|pg_cancel_backend|pg_terminate_backend|pg_stat_reset(?:_[a-z0-9_]*)?)$/i;

// In loadCatalog(): code, never manifest JSON alone, owns destructive phase assignment
const mustContract = CONTRACT_COMPATIBILITIES.has(migration.compatibility);
if (!MIGRATION_PHASES.includes(migration.phase) || (migration.phase === "contract") !== mustContract) {
  throw new Error(`${migration.id}: phase must be "${mustContract ? "contract" : "expand"}"`);
}
const lateDep = migration.dependsOn.find((id) => phaseOf.get(id) === "contract");
if (migration.phase === "expand" && lateDep) {
  throw new Error(`${migration.id}: expand migration cannot depend on contract ${lateDep}`);
}
```

### 2.2 Directed Postcondition Replacements and Post-Promotion Contract Fencing

An `expand` migration cannot list a `contract` migration in `dependsOn`. Cross-release dependencies on already-completed contracts must use `requiresApplied`, which `verifyAppliedPrerequisites()` validates read-only against both ledger checksums and live postconditions before planning.

When later table retirements or 14-day retention sweeps invalidate an older migration's verifier without breaking current invariants, editing applied SQL is forbidden. Instead, `deploy-manifest.json` declares `postconditionReplacements` (**212** directed edges). Each replacement must name a dependent successor; `activeProof(migration, appliedIds)` substitutes the successor's `verificationSql` **only after** that successor's receipt is committed in `schema_migrations`.

Manual `apply --phase=contract` invocations are blocked by `assertContractRunsInLiveRelease()`, which requires both an active production release lock for the exact `origin/main` commit and `CONTRACT_RELEASE_LIVE === DEPLOY_RUN_ID`—set by the deployer *only* after all Workers for that commit promote live. Grant-owning contracts also verify HTTP `503` on `/api/internal/migration-maintenance` before revoking legacy privileges.

| Catalog / Execution Metric | Production Value (2026-12-30) | Enforcement Mechanism |
|---|---|---|
| Folded baseline migrations | `242` (`schema-baseline-2026-10-25.sql`) | SHA-256 byte pin + 9-kind MD5 catalog inventory |
| Active post-baseline migrations | `681` (`562` expand, `119` contract) | `CONTRACT_COMPATIBILITIES` (`103` retirement classes) |
| Migration handler breakdown | `193` generic expand, `438` exact-SQL, `50` concurrent index | Regex whitelist + SHA-256 command map |
| Non-transactional index entries | `51` (`45` build, `5` drop, `1` hybrid) | Post-commit direct session + `pg_index.indisvalid` |
| Directed proof replacements | `212` edges (`347` frozen `fixtureSources`) | `activeProof()` gated on committed successor receipt |
| Server / lock / batch timeouts | `60 s` stmt, `5 s` lock (`1–30 s`), `10 min` txn | `SET LOCAL` + `75 s` client timeout + `25 min` hard exit |

## 3. Block-Warmed Copy-on-Write Branch Rehearsal and Crash-Safe Batch Execution

### 3.1 Ephemeral 2-CU Child-Branch Rehearsal with Physical Heap Pre-Warming

Production `apply` never trusts static human review files. Whenever `plan.pending.length > 0`, `rehearseProduction()` calls `POST /api/v2/projects/<id>/branches` to fork the primary (`init_source: "parent-data"`, 2-hour `expires_at` safety TTL) with an isolated `read_write` endpoint fixed at **2 CU** (`autoscaling_limit_min_cu: 2, autoscaling_limit_max_cu: 2`) so repeated catalog and heap scans stay memory-resident without resizing production. Before writing, it verifies that the endpoint host is disjoint from production hosts and checks `SELECT current_setting('neon.branch_id'), current_database()`.

On a cold copy-on-write child branch, consolidated retirement proofs (`2026-12-06-retired-workflow-runs`) scanning `run_identities` and `core_runs` risked hitting the 60-second `statement_timeout` on lazy storage fetches while holding DDL locks. Before `BEGIN`, `warmWorkflowProof()` pre-faults up to `65,536` 8-KiB pages (**512 MiB** per table) by scanning physical tuple identifiers (`ctid`) without reading user columns, rehearses the full `applyMigrations()` batch, checks planner compatibility via `EXPLAIN` on three hot queries, and tears down the branch in `finally`:

```js
export async function warmWorkflowProof(client, trial, catalog, log) {
  const id = "2026-12-06-retired-workflow-runs";
  if (!trial.pending.length) return;
  const applied = new Set(trial.applied.map((row) => row.id));
  if (!applied.has(id)) return;
  const proof = catalog.migrations.find((entry) => entry.id === id);
  if (!proof || proof.supersedingPostconditions?.some((e) => applied.has(e.id))) return;
  // Pre-fault up to 65,536 8-KiB pages (512 MiB) per heap without reading user payload columns
  for (const table of ["run_identities", "core_runs"]) {
    const start = Date.now();
    await client.query(`SELECT count(ctid) FROM public.${table} WHERE ctid < '(65536,0)'::tid`);
    log(`MIGRATION_REHEARSAL_WARM relation=${table} elapsed_ms=${Date.now() - start}`);
  }
}

// Inside rehearseProduction() after applyMigrations() commits on the child branch:
for (const query of [
  "SELECT id, state, due_at FROM core_runs WHERE ended_at IS NULL ORDER BY due_at LIMIT 25",
  "SELECT production_document->'finish_movie_queue' FROM film_projects WHERE project_id = ''",
  "SELECT id, credits_held, credits_charged FROM credit_allowance_holds WHERE idempotency_key = ''",
]) {
  await client.query("EXPLAIN " + query);
}
```

### 3.2 Direct-TCP Lost-Commit Latch, 12-Way Batched Proofs, and Concurrent Index Recovery

Migrations connect over direct TCP (`hostname.replace("-pooler.", ".")`, `max: 1`) wrapped by `connectMigrationSession()`, which latches socket errors on both `pool` and checked-out `raw` client (`raw.release(true)`) so a dropped `COMMIT` acknowledgement is never automatically replayed. Inside `BEGIN`, the runner sets `60 s` `statement_timeout`, `5 s` default `lock_timeout` (`1–30 s` per-migration override, e.g., `20 s` on four busy-table migrations), and `30 s` `idle_in_transaction_session_timeout`, then calls `pg_try_advisory_xact_lock(178866, 906)` (failing closed if held). Deadlocks (`40P01`) and lock timeouts (`55P03`)—which abort prior to `COMMIT`—retry the rolled-back batch up to `5` times (`2,000–6,000 ms` jitter).

To avoid ~500 sequential round-trips inside the 10-minute transaction budget, `verifyStandingProofs()` deduplicates active `verificationSql` strings in catalog order and sends **12 read-only proofs per PostgreSQL simple-query request** (`sql.join("\n;\n")`), cutting round-trips 12x and reporting *all* drifted contracts together.

Post-commit `transactional: false` index operations open a fresh direct session under session-level `pg_try_advisory_lock(178866, 906)` and inspect `pg_index.indisvalid`:

```js
for (const statement of statements) {
  const build = concurrentIndexStep(migration, statement);
  await withLockRetry(async () => {
    const { rows: [left] } = await client.query(
      `SELECT i.indisvalid AS valid FROM pg_index i
         JOIN pg_class c ON c.oid = i.indexrelid
        WHERE c.relnamespace = 'public'::regnamespace AND c.relname = $1`,
      [build.index],
    );
    // Interrupted CREATE INDEX CONCURRENTLY leaves an invalid index that IF NOT EXISTS would keep
    if (build.kind === "build" && left && !left.valid) {
      log(`MIGRATION_INDEX_REBUILD id=${migration.id} index=${build.index} reason=invalid`);
      await client.query(`DROP INDEX CONCURRENTLY IF EXISTS public.${build.index}`);
    }
    await client.query(build.sql);
  }, build.index);
}
if (!(await verifyMigration(client, migration, appliedIds))) {
  throw new Error(`Migration postcondition failed: ${migration.id}`);
}
```

Dropping invalid remnants before `CREATE INDEX CONCURRENTLY IF NOT EXISTS` makes index builds crash-idempotent while preserving the already-committed transactional batch. In CI (`2026-12-30`), we similarly broke the single-runner serial migration floor noted in `2026-292` (`96 s` on M2 Max, `~245 s` locally) by distributing the **26 cluster-wide `node-migration` suites** across isolated PostgreSQL 17 clusters on free LAN Macs weighted by recorded durations (`668` tracked suites).

## 4. Normalized Schema Baselines and Database-Level Concurrency Fences

### 4.1 9-Category Normalized MD5 Inventory and Zero-SQL Baseline Adoption

In late October 2026, 242 historical migrations, 67 hand-applied scripts, and 75-table retirement DDL were folded into a ~3,000-statement transaction (`schema-baseline-2026-10-25.sql`) pinned by SHA-256. Because PostgreSQL deparses equivalent expressions differently (`IN ('a','b')` vs `= ANY (ARRAY['a'::text,'b'::text])`) and assigns cluster-specific `pg_language` OIDs, `schema-inventory.mjs` computes normalized MD5 digests across **9 catalog kinds** (`table`, `column`, `constraint`, `index`, `trigger`, `function`, `view`, `sequence`, `extension`), stripping whitespace, parentheses, brackets, `public.`, `::charactervarying`, `::text`, and `ARRAY`, mapping `=ANY` to `IN`, hashing languages by `lanname`, and excluding extension-owned objects (`deptype = 'e'`) and `schema_migrations`.

`planBaseline()` runs in `install` mode on empty ledgers (~3,000 statements + session reset + MD5 check), runs **zero SQL** in `adopt` mode when all 242 superseded IDs exist (adopted in production October 27, 2026 after reconciling ~130 drift items), and refuses partial ledgers. `schema-baseline.mjs recut` folds newly settled migrations via loopback dump-reload fixed-point verification.

### 4.2 Uncached PITR Data-Incarnation Fencing and Row-Lock Executor Retirement

To fence browser caches across point-in-time restores (PITR), database history identity (`DATA_INCARNATION`, default `initial-v1`, rotated out-of-band on restore) is separated from `BROWSER_DATA_CONTRACT_VERSION` and commit SHA. Serving `/api/browser-data-contract` directly from edge front-door memory (`cache-control: private, no-store`, zero SQL) eliminated `~20,000` weekly cold API starts and `4 s` hydration stalls (November 28, 2026) while API middleware blocks stale-incarnation writes.

Inside PostgreSQL, eight triggers call `assert_workflow_executor_pool_open()`, acquiring `FOR SHARE` on `workflow_executor_pools` during job/call/artifact admission while pool retirement takes the conflicting `FOR UPDATE` lock to stamp `retired_at`—aborting concurrent repeatable-read transactions (`ERRCODE 23514`) rather than admitting work into retired pools. Generation-fenced R2 garbage-collection markers (`8,746` markers and `21` queue rows migrated before contract drop on November 18) and online `pg_repack 1.5.2` (`-k --no-kill-backend --wait-timeout=60`, verifying unchanged OID and rotated `relfilenode`) prevent storage bloat without downtime.

## 5. Least-Privilege SQL Roles and 1,640-Connection Per-Worker Pool Sharding

### 5.1 Non-Superuser SQL Role Reconciliation and Regional Pool Alignment

Because cloud-console roles inherit `neon_superuser` (`pg_write_all_data`) and bypass `REVOKE`, `database-roles.mjs apply` reconciles three pure-SQL roles after every migration run (refusing any role holding `neon_superuser`): `core_role` (owns nothing, exact orchestration grants), `app_role` (default read/write on `public`, revoked write/delete on core's append-only run/generation/model-call tables, read-only on `schema_migrations`), and `read_role` (`READ ONLY` sessions, `SELECT` on `public`). Pre-upload checks refuse owner credentials and snapshot bindings per Worker version for zero-step rollback.

After the 20-connection pool overflowed **927 times** (November 10–11) and `IAD` Hyperdrive placement added `>= 39 ms/query` to `ORD` Workers, provisioning an `ORD`-colocated `app_role` pool on November 13 cut latency to **18–25 ms/query** across all **13,137 queries** of its initial production read (`caching.disabled = true` on all writer pools for read-after-write lease and billing safety).

### 5.2 Breaking the 100-Connection Per-Config Ceiling Under 400-Turn Bursts

During the November 21 **400-turn burst** (**387 concurrent model calls**), Hyperdrive's **100-connection per-configuration ceiling** queued statements on the shared `app-pool` for **358–1,826 ms** against **37 ms** of SQL time, failing **130 of 430** image starts (`30.2%`) with `DATABASE_TRANSACTION_TIMEOUT` (and exposing an unraised `10`-connection limit on `core-pool`, now guarded by `checkRolePoolLimits()`). Because Workers can bind multiple Hyperdrive configurations (`HYPERDRIVE_NEON`..`_8`), we sharded `1,640` of `1,795` usable connections across failure-isolated per-Worker pools:

| Pool Group & SQL Role | Bound Workers & Purpose | Configs x Limit | Pooled Ceiling |
|---|---|---|---|
| `turn` writer pools (`app_role`) | `turn-worker`: 400 concurrent 5-RTT admissions (down from 43 RTTs) | `4 x 100` (uncached) | `400` |
| `send` writer pools (`app_role`) | `send-worker`: ~200 ms concurrent message-send transactions | `2 x 100` (uncached) | `200` |
| `api` writer pools (`app_role`) | `api-worker` + `studio-film`: interactive UI reads & writes | `2 x 100` (uncached) | `200` |
| `steps` writer pools (`app_role`) | `steps-worker`: asynchronous tool-step transactions | `2 x 100` (uncached) | `200` |
| `generation-steps` (`app_role`) | `generation-steps`: media admissions (eliminating 130/430 timeouts) | `2 x 100` (uncached) | `200` |
| `jobs` writer pool (`app_role`) | `jobs-worker`: cron sweeps isolated from interactive bursts | `1 x 100` (uncached) | `100` |
| Retained replacement (`app_role`) | Unbound trial/replacement `app` pool kept for rollback parity | `1 x 100` (uncached) | `100` |
| Core & owner pools (`core`/`owner`) | `core-worker` ledger txns (`100`) + unbound owner rollback pool (`60`) | `1 x 100 + 1 x 60` | `160` |
| `HYPERDRIVE_READ` (`read_role`) | Bound on all 6 API-side Workers for declared read-only routes | `1 x 60` (uncached) | `60` |
| `HYPERDRIVE_PUBLIC` (`read_role`) | Bound on `api-worker` for person-free public queries (`60s` + `15s` SWR) | `1 x 20` (cached) | `20` |
| **Total Pooled / Direct Reserve** | **15 active API-side pools (18 total configs) of 1,795 usable slots** | **1,400 `app_role` (< 1,621)** | **1,640 (155 direct)** |

Total `app_role` allocation (`1,400`) stays safely under PgBouncer's `1,621` single-role cap; capping pooled slots at `1,640` permanently reserves **155 direct connections** for migrations, role reconciliation, and operator sessions (costing zero idle backends since Hyperdrive connects on demand); and `workerPoolBindings()` falls back atomically to `[appPoolId]` unless a Worker's full pool array is recorded.

## 6. Limitations

- **Single-writer primary and bounded `ctid` pre-warming.** Multi-pool sharding removes proxy queue head-of-line blocking, but writes still share one `0.5–7 CU` primary. Furthermore, `warmWorkflowProof()` pre-faults at most `65,536` pages (`512 MiB`) per named relation; multi-tens-of-gigabytes tables can still incur cold storage reads past block 65,535 during branch rehearsal.
- **Standing-proof count and strict transaction deadlines.** Twelve-way batching cut round-trips 12x, yet total proof evaluation still grows with active post-baseline entries (`681`) between `recut` folds. The `60 s` statement and `10 min` transaction caps intentionally prohibit monolithic multi-gigabyte in-transaction backfills.
- **Tier-coupled connection ceiling and observational data.** The `1,640`-connection plan assumes `max_connections = 1,802`; downsizing the compute tier requires shrinking pool limits first. Measurements come from production telemetry on a private codebase rather than synthetic A/B benchmarks.

## 7. Related Work

- **Online schema evolution.** MySQL tools (`gh-ost`, `pt-online-schema-change`) shadow-copy tables, while PostgreSQL's `pgroll` maintains dual per-version `search_path` view schemas and Flyway/Prisma track linear checksums. We retain a single zero-indirection `public` schema and enforce two-phase safety via code-owned `CONTRACT_COMPATIBILITIES`, live-release tokens, and `postconditionReplacements`.
- **Copy-on-write branching and serverless pooling.** Neon's disaggregated page server enables fast branches typically used for dev previews; we repurpose fixed-2-CU full-data branches as mandatory, `ctid`-pre-warmed production DDL gates. Alongside PgBouncer, RDS Proxy, and Hyperdrive, our per-Worker multi-config sharding overcomes per-pool connection caps (`100`) while guaranteeing unpooled migration headroom.

## 8. References

1. PostgreSQL Global Development Group. PostgreSQL 17 Documentation: `CREATE INDEX` (`CONCURRENTLY` and Building Indexes Concurrently). https://www.postgresql.org/docs/17/sql-createindex.html
2. PostgreSQL Global Development Group. PostgreSQL 17 Documentation: System Catalog `pg_index` (`indisvalid` and `indisready`). https://www.postgresql.org/docs/17/catalog-pg-index.html
3. PostgreSQL Global Development Group. PostgreSQL 17 Documentation: Explicit Locking and Advisory Locks. https://www.postgresql.org/docs/17/explicit-locking.html
4. Neon Inc. Neon Documentation: Database Branching and Copy-on-Write Storage Architecture. https://neon.tech/docs/introduction/branching
5. Cloudflare Inc. Cloudflare Hyperdrive Documentation: How Hyperdrive Works and Limits. https://developers.cloudflare.com/hyperdrive/concepts/how-hyperdrive-works/
6. `pg_repack` Contributors. `pg_repack`: Reorganize Tables in PostgreSQL Databases with Minimal Locks. https://reorg.github.io/pg_repack/
7. Xata Inc. `pgroll`: Zero-Downtime, Reversible Schema Migrations for Postgres. https://github.com/xataio/pgroll
8. A. King. Borrowed Cores: Lease-Based, Fall-Back-Local Sharding of a Local-Only CI Lane Across Idle Apple-Silicon Macs on a Home Network. Pubroot `2026-292`, November 2026. https://pubroot.com/se/devops/borrowed-cores-lease-based-fall-back-local-sharding-of-a-local-only-ci-lane-across-idle-apple-silicon-macs-on-a-home-network/