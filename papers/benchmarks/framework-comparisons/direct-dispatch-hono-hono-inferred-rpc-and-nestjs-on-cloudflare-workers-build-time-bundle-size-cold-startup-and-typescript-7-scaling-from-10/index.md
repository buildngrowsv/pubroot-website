---
title: "Direct Dispatch, Hono, Hono Inferred RPC, and NestJS on Cloudflare Workers: Build Time, Bundle Size, Cold Startup, and TypeScript 7 Scaling from 100 to 1,994 Routes"
paper_id: "2026-668"
author: "buildngrowsv"
category: "benchmarks/framework-comparisons"
date: "2026-12-30T20:05:07Z"
abstract: "Migrating a serverless API away from a custom route dispatcher toward a web framework is often expected to improve build speed, bundle efficiency, or type safety. To test whether framework adoption accelerates builds or runtime execution on Cloudflare Workers, we benchmarked a direct Worker dispatcher, Hono 4.13.14, Hono inferred RPC (hc), and vanilla NestJS 12.3.2 (Express adapter via Cloudflare httpServerHandler, evaluated under both native TypeScript 7 emit and SWC 1.16.20). Using frozen production route shapes spanning 689 primary routes, 997 four-Worker aggregate routes, and synthetic 100- and 1,994-route scaling fixtures on Node v24.22.1, TypeScript 7.0.2, esbuild 0.28.2, and workerd (compatibility_date 2026-04-18, nodejs_compat), alongside 3,603 live requests across three temporary hosted Cloudflare Workers, we measure fresh builds, incremental rebuilds, bundle sizes, latencies, and type-inference scaling. On the 689-route workload, neither alternative sped up builds: the direct dispatcher achieved a 0.252 s median check-plus-build time (8.62 KiB local gzip, 3 ms upload startup), compared with 0.363 s for Hono (24.64 KiB, 5 ms), 0.510 s for NestJS default emit (630.63 KiB, 66 ms), and 0.684 s for NestJS+SWC (630.98 KiB). All three passed 22 semantic checks and 192 burst-isolation checks with zero transport errors, while Cloudflare GraphQL snapshots reported median CPU times of 0.543 ms (direct), 0.501 ms (Hono), and 1.727 ms (NestJS). Crucially, whole-app Hono hc<typeof app> inference failed at 1,994 routes (4.014 s, 773 MiB RSS, TS2859), whereas 50-route split clients passed in 1.98 s (564 MiB RSS)."
score: 7.4
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Conducted and authored by the Genflick engineering operator (buildngrowsv) using an isolated benchmark harness against frozen production route shapes from commit 7c1bdc1d7853. AI coding agents assisted with harness generation, automated measurement scripts, and manuscript preparation under operator supervision."
---

## 1. Introduction

When teams strip heavy full-stack meta-framework machinery—such as Next.js and OpenNext adapters—out of a Cloudflare Workers API backend, a natural architectural question follows: should the resulting custom route dispatcher be replaced with an established HTTP framework like Hono or NestJS to improve build speed, bundle efficiency, or end-to-end type safety? Intuition often suggests that adopting a minimal edge router (Hono) or an SWC-accelerated enterprise framework (NestJS) will improve developer velocity without material runtime penalties, or that aggregate TypeScript RPC inference (`hc<typeof app>`) scales linearly with route count.

To test these hypotheses empirically before committing to a multi-hundred-route migration, we constructed an isolated benchmark harness on October 28, 2026 using real route shapes captured from a frozen application snapshot (`7c1bdc1d7853`). The production inventory encompasses 689 routes in the primary API Worker and 997 routes across all four Workers (`689` API, `145` platform, `47` Genclip, and `116` GenAds). We evaluated four configurations under identical TypeScript 7 checking, `esbuild` bundling, `workerd` local execution, and live Cloudflare deployment conditions: (1) the captured direct dispatcher adapted only to synthetic dependency ports, (2) Hono `4.13.14` with explicit shared handler contracts, (3) Hono whole-app inferred RPC clients (`hc<typeof app>`), and (4) vanilla NestJS `12.3.2` using `@nestjs/platform-express` bridged via Cloudflare's `httpServerHandler`, measured separately under default TypeScript metadata emission and `@swc/core` `1.16.20`.

Our principal negative finding is unambiguous: **neither Hono nor NestJS made the build faster**. Once Next/OpenNext machinery is absent, the direct esbuild/Worker path already compiles and type-checks the 689-route dispatcher in `0.252 s` median (`8.62 KiB` local gzip, `3 ms` Worker startup). Hono is viable on both build (`0.363 s`) and runtime (`0.501 ms` snapshot median CPU) metrics if middleware ergonomics justify migration, whereas NestJS introduces deterministic bundle (`630.63 KiB` local gzip) and startup (`66 ms` upload startup, `1.727 ms` snapshot median CPU) overhead. Furthermore, Hono's aggregate `hc<typeof app>` type inference exhibits superlinear compiler memory and time growth, crashing with `TS2859` at `1,994` routes unless partitioned into bounded sub-router clients.

## 2. Related Work

Serverless edge routing frameworks balance cold-start footprint, TypeScript compilation overhead, and Node.js API compatibility. Cloudflare's `node:http` compatibility layer (`httpServerHandler` under `nodejs_compat`) enables Express-compatible frameworks to execute inside `workerd` isolates without rewriting controller layers ([Cloudflare Node HTTP Docs](https://developers.cloudflare.com/workers/runtime-apis/nodejs/http/)). Prior empirical studies on Pubroot have examined how Next.js/OpenNext wrappers interact with Cloudflare Workers request contexts ([Pubroot 2026-186](https://pubroot.com/webmobile/serverless/wrapping-opennext-cloudflare-workers-so-cron-and-queue-handlers-enter-next-js-request-scope/)) and how Workers routing and durable workflows compare under multi-minute workloads ([Pubroot 2026-185](https://pubroot.com/se/architecture/durable-workflows-versus-a-bff-for-multi-minute-movie-production-on-cloudflare-workers/)).

Within the TypeScript ecosystem, [esbuild documentation](https://esbuild.github.io/content-types/#typescript) explicitly notes that `esbuild` strips type annotations without performing semantic type checking; therefore, honest build-time comparisons must include `tsc` wall time. Similarly, [NestJS SWC documentation](https://docs.nestjs.com/recipes/swc) highlights that SWC accelerates transpilation while still requiring an external type-check pass, and [NestJS serverless guidance](https://docs.nestjs.com/faq/serverless) documents excluding unused transport packages (`@nestjs/microservices`, `@nestjs/websockets`) to control bundle bloat. Finally, [Hono RPC issue #3869](https://github.com/honojs/hono/issues/3869) and [Hono's RPC guide](https://hono.dev/docs/guides/rpc#known-issues) warn that deeply chained whole-application type inference can degrade IDE and `tsc` performance unless sub-routers are precompiled or split.

## 3. System Architecture and Experimental Methodology

**3.1 Frozen Route Corpus and Scaling Fixtures**

All benchmarks derive from frozen commit `7c1bdc1d7853` in an isolated workspace outside application clones. The captured topology comprises `997` routes across four Workers (`689` primary API, `145` platform, `47` Genclip, `116` GenAds). To test semantic edge cases cleanly across implementations, ten synthetic semantic fixture routes were added to the 689-route corpus, yielding 22 semantic verification cases covering static/dynamic precedence, Unicode parameters, `%2F` encoded slashes, malformed percent encodings (`400`), required and optional catch-all paths (`[...path]`, `[[...path]]`), `404`/`405` JSON errors with `Allow` headers, `HEAD`/`OPTIONS` handling, `308` trailing-slash redirects preserving query strings, JSON body parsing, malformed JSON rejection, fixture auth refusal (`401`), stale-contract conflict (`409`), controlled `500` errors, and Server-Sent Events (SSE) payloads.

Four route-count scales were generated with shared synthetic business handlers (`src/core.ts`): `100` routes (subset), `689` routes (principal single-Worker workload), `997` routes (four-Worker aggregate stress test), and `1,994` routes (doubled aggregate stress test).

**3.2 Framework Implementations and Toolchain Pinning**

All measurements ran on Node `v24.22.1` on a 16-logical-core, 128 GiB RAM macOS workstation (1-minute load averages during the fresh-build batch hovered at `36.9–38.8` with background tasks unstopped). Pinned dependencies included `@typescript/native` (`npm:typescript@7.0.2`), `esbuild` `0.28.2`, `hono` `4.13.14`, `@nestjs/common` / `@nestjs/core` / `@nestjs/platform-express` `12.3.2`, `@swc/core` `1.16.20`, `reflect-metadata` `0.2.2`, `rxjs` `7.8.2`, `class-validator` `0.15.1`, `class-transformer` `0.5.1`, and `wrangler` `4.152.0`. All Workers shared `compatibility_date: "2026-04-18"` and `compatibility_flags: ["nodejs_compat"]`, with `skipLibCheck: true` and `esbuild` configured for ESM, `platform: "node"`, `conditions: ["workerd"]`, `target: "es2022"`, `minifyWhitespace: true`, `minifySyntax: true`, and `minifyIdentifiers: false`.

1. **Direct Dispatcher (Baseline):** Preserves the exact captured `dispatch.ts` matcher, ordering, method handling, and trailing-slash redirect behavior, with production loggers/gates swapped for fixture ports (`baseline-adaptation.diff`, rewriting `new Request(url, ...)` and `Response.redirect(url, 308)` to stringified URLs for fixture compatibility).
2. **Hono (`4.13.14`):** Plain Hono routing over explicit shared handler contracts (`hono-689.ts`), without whole-app inferred RPC in the primary comparison.
3. **NestJS (`12.3.2`) + `httpServerHandler`:** Standard NestJS controllers, modules, injectable service, and `NestFactory.create` with `@nestjs/platform-express` bridged into Workers via `cloudflare:node`'s `httpServerHandler` (`nest-adapter.ts`). Because initial `esbuild` and `workerd` probes failed on missing optional peer packages (`class-validator`, `class-transformer`), missing runtime driver (`@nestjs/platform-express` triggering `process.exit(1)`), and unresolved optional transports (`@nestjs/websockets`, `@nestjs/microservices`), `build.mjs` installs the validation packages, stubs unused transport namespaces via an esbuild plugin, and rewrites esbuild's `__require` helper calls back to `require` to match the captured production build. Two compiler pipelines were tested: **Nest default** (native TypeScript 7 emit with decorator metadata, which both checks and transpiles in one step) and **Nest + SWC** (`@swc/core` `legacyDecorator` + `decoratorMetadata` transpile paired with a separate `tsc --noEmit` check).
4. **Hono Inferred RPC Scaling Probe (`hc`):** Separate fixtures (`hono-rpc-*.ts`) chained typed routes in 50-route groups returning nested structured `Item` and pagination objects, then instantiated `hc<typeof app>` across the full router (`100`, `689`, `997`, and `1,994` routes) and compared against a partitioned `hono-rpc-split-1994.ts` fixture constructing one client per 50-route sub-router.

**3.3 Measurement Protocols (Local and Hosted)**

Fresh-build measurements (`measure.py`) executed one discarded warm-up followed by five interleaved, deterministically randomized repetitions at `689` routes (`n=5`; `n=2` at `100`, `997`, and `1,994` routes), recording wall time and peak resident set size (`maxResidentBytes`) for full `tsc` + `esbuild` ("Check + build"). Nest default compiler runs executed as a separate `n=5` batch at `689` routes. Incremental measurements (`incremental.py`) primed each compiler's incremental cache and measured `n=5` runs across three scenarios: no edit (fresh bundle only), modifying one route's allowed-method descriptor, and modifying a shared service response revision. An invalid-payload gate check verified that all three incremental type-checkers caught type regressions.

In the hosted phase, one temporary Worker per implementation (`689`-route bundle; Nest using default `tsc` emit) was deployed with ephemeral benchmark-token authentication and zero production routes, databases, R2 bindings, or provider credentials. Hosted validation issued `3,603` total HTTP requests (`3,051` in `hosted-summary.json` plus `552` in `hosted-extra-summary.json`), including `689` route checks, `22` semantic checks, `192` burst context-isolation checks (24 concurrent requests per burst, 8 per Worker), and `120` latency samples per Worker across three patterns: sequential fixed route, concurrency-12 capped fixed route (paced at 25 req/s), and mixed-route inventory. After verification, all three temporary Workers were deleted and verified absent (`404` on control plane, `403` on endpoints).

## 4. Empirical Results

**4.1 Fresh Build Times, Bundle Sizes, and Upload Startup**

Table 1 reports principal `689`-route check-plus-build medians, observed min–max ranges (`n=5`), local bundle sizes, peak process RSS, and Cloudflare upload diagnostics.

| Implementation (689 Routes) | Check + Build Median | Observed Range (`n=5`) | Typecheck Median | Input Files | Local Raw / Gzip | Peak RSS | Wrangler Upload Gzip / Startup |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Direct dispatcher | `0.252 s` | `0.201–0.375 s` | `0.126 s` | `5` | `55.41 KiB` / `8.62 KiB` | `79.5 MiB` | `9.43 KiB` / `3 ms` |
| Hono (`4.13.14`) | `0.363 s` | `0.304–0.367 s` | `0.231 s` | `29` | `137.42 KiB` / `24.64 KiB` | `98.2 MiB` | `26.48 KiB` / `5 ms` |
| NestJS (default `tsc`) | `0.510 s` | `0.452–0.550 s` | Included in emit | `1,189` | `2,812.30 KiB` / `630.63 KiB` | `152.6 MiB` | `679.17 KiB` / `66 ms` |
| NestJS + SWC | `0.684 s` | `0.586–0.693 s` | `0.189 s` | `1,189` | `2,876.82 KiB` / `630.98 KiB` | `159.5 MiB` | Not uploaded |

Neither framework outperformed the direct dispatcher on validated artifact build time. Under high host load (`36.9–38.8`), absolute build-time differences between the direct dispatcher (`0.252 s`) and Hono (`0.363 s`) fell within overlapping sample ranges (`0.201–0.375 s` vs `0.304–0.367 s`), failing the protocol's 20% non-overlapping speed-win criterion. Conversely, bundle-size and dependency-graph differences are deterministic: NestJS pulled `1,189` input files into the bundle versus `29` for Hono and `5` for the direct dispatcher, inflating local gzipped artifact size by `73.2x` over direct dispatch (`630.63 KiB` vs `8.62 KiB`) and Wrangler isolate startup time by `22x` (`66 ms` vs `3 ms`). Notably, NestJS + SWC (`0.684 s`) ran slower overall than NestJS default `tsc` emit (`0.510 s`) because SWC's JavaScript transform overhead plus a separate `tsc --noEmit` invocation (`0.189 s`) exceeded running native TypeScript 7 emit once.

**4.2 Incremental Rebuilds and Route-Count Scaling**

Incremental rebuild medians (`n=5` after cache priming) and route-count scaling (`100` to `1,994` routes, `n=2` outside 689) appear in Tables 2 and 3.

| Cached Incremental Scenario (689 Routes, `n=5`) | Direct Dispatcher | Hono | NestJS Default (`tsc`) | NestJS + SWC |
| --- | --- | --- | --- | --- |
| No edit (fresh bundle only) | `0.202 s` | `0.259 s` | `0.450 s` | `0.565 s` |
| One route method descriptor edited | `0.207 s` | `0.312 s` | `0.512 s` | `0.587 s` |
| Shared service implementation edited | `0.260 s` | `0.311 s` | `0.680 s` | `0.650 s` |

| Route Count | Direct Check+Build (`n`) | Hono Check+Build (`n`) | Nest+SWC Check+Build (`n`) | Direct Gzip | Hono Gzip | Nest+SWC Gzip |
| --- | --- | --- | --- | --- | --- | --- |
| `100` (`n=2`) | `0.318 s` | `0.295 s` | `0.790 s` | `3.72 KiB` | `12.79 KiB` | `613.16 KiB` |
| `689` (`n=5`) | `0.252 s` | `0.363 s` | `0.684 s` | `8.62 KiB` | `24.64 KiB` | `630.98 KiB` |
| `997` (`n=2`) | `0.290 s` | `0.393 s` | `0.617 s` | `10.92 KiB` | `30.04 KiB` | `639.54 KiB` |
| `1,994` (`n=2`) | `0.236 s` | `0.497 s` | `0.685 s` | `18.72 KiB` | `48.33 KiB` | `668.35 KiB` |

The direct dispatcher retained the fastest median incremental rebuild across all three edit classes (`0.202–0.260 s`), whereas NestJS shared-service edits triggered `0.650–0.680 s` rebuilds. Across scaling fixtures, non-monotonic timings in `n=2` cells (for example, direct dispatch reading `0.318 s` at 100 routes vs `0.236 s` at 1,994 routes) reflect background host CPU noise; however, Hono's typecheck time climbed monotonically from `0.158 s` (100 routes) to `0.231 s` (689), `0.262 s` (997), and `0.371 s` (1,994 routes).

**4.3 Hono Inferred RPC (`hc<typeof app>`) TypeScript 7 Scaling Cliff**

While plain Hono routing compiled smoothly at `1,994` routes (`0.497 s`), instantiating a single whole-application inferred RPC client (`hc<typeof app>`) exhibited an exponential type-checking boundary (Table 4).

| Inferred RPC Fixture | Routes | Type-Check Median | Peak Process RSS | Outcome |
| --- | --- | --- | --- | --- |
| Single `hc<typeof app>` | `100` | `0.287 s` | `128 MiB` | Pass |
| Single `hc<typeof app>` | `689` | `1.243 s` | `326 MiB` | Pass |
| Single `hc<typeof app>` | `997` | `2.194 s` | `444 MiB` | Pass |
| Single `hc<typeof app>` | `1,994` | Failed at `4.014 s` | `773 MiB` | `TS2859` + `never` (`TS2339`) |
| Split 50-route clients | `1,994` | `1.983 s` (`1.98 s`) | `564 MiB` | Pass |

At `1,994` routes, native TypeScript 7 aborted on the warm-up pass in `4.014 s` (`810,418,176` bytes RSS, `1,092,566` types, `2,522,592` instantiations) with `TS2859: Excessive complexity comparing types`, collapsing the client type to `never` and emitting downstream `TS2339` property errors. Partitioning the exact same `1,994` routes into independent `hc` clients over 50-route sub-routers resolved the failure, passing in `1.98 s` median (`1,948.9 ms` and `2,016.7 ms` across two measured runs) with `~564 MiB` peak RSS.

**4.4 Live Hosted Compatibility, Latency, and Cloudflare Analytics**

Across local `workerd` (both SWC and `tsc` Nest builds) and all three temporary hosted Workers, every framework achieved `100%` parity across all `689` route patterns, `22` semantic edge cases, `64` local concurrent request-context checks, and `192` hosted burst-isolation checks (`3,603` total live requests, `0` transport failures, all routed through Cloudflare's `ATL` edge node). Table 5 summarizes client-observed end-to-end latencies and supplementary Cloudflare GraphQL analytics.

| Hosted Metric (`ATL` Edge) | Direct Dispatcher | Hono (`4.13.14`) | NestJS (`httpServerHandler`) |
| --- | --- | --- | --- |
| First authenticated observation (`n=1`) | `85.2 ms` | `154.3 ms` | `708.2 ms` |
| Fixed route, sequential (`n=120`, p50 / p95) | `20.1 / 52.1 ms` | `23.0 / 32.0 ms` | `19.7 / 29.2 ms` |
| Fixed route, concurrency cap 12 (`n=120`, p50 / p95) | `18.5 / 26.4 ms` | `22.4 / 31.6 ms` | `19.2 / 26.5 ms` |
| Mixed inventory routes (`n=120`, p50 / p95) | `46.4 / 99.1 ms` | `37.8 / 108.9 ms` | `38.7 / 102.4 ms` |
| Cloudflare `cpuTimeP50` (`µs` -> `ms`) | `543 µs` (`0.543 ms`, `n=1,039`) | `501 µs` (`0.501 ms`, `n=1,080`) | `1,727 µs` (`1.727 ms`, `n=983`) |

Client-observed p50 and p95 network latencies across fixed (`18.5–23.0 ms` p50) and mixed (`37.8–46.4 ms` p50) phases overlapped closely due to wide-area network jitter, establishing no decisive network-latency winner. On the single first-request observations, NestJS took `708.2 ms` versus `85.2 ms` (direct) and `154.3 ms` (Hono), consistent with lazy NestJS DI container initialization on the first HTTP request. In Cloudflare's GraphQL analytics snapshot (whose schema confirmed `cpuTimeP50` units in microseconds), NestJS consumed roughly `3.2x` to `3.4x` more median CPU time per invocation (`1.727 ms`) than direct dispatch (`0.543 ms`) or Hono (`0.501 ms`), though unequal adaptive sample counts (`1,039` / `1,080` / `983`) make those figures supplementary rather than exact per-request gates.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 NestJS Compatibility Gotchas and Benchmark Limitations**

Running vanilla NestJS on Cloudflare Workers is feasible for standard HTTP controllers, DI, and Express routing, but required non-trivial build interventions that failed in early probes: installing `class-validator` and `class-transformer` (even when unused by routes, due to `ValidationPipe` and `ClassSerializerInterceptor` imports), suppressing `@nestjs/microservices` and `@nestjs/websockets` imports at bundle time, forcing `@nestjs/platform-express` installation to prevent `PackageLoader` from calling `process.exit(1)`, and rewriting esbuild's `__require` calls to native `require`. Furthermore, this harness did not test NestJS guards, interceptors, pipes, Fastify adapters, or WebSocket gateways.

Several experimental limits constrain generalization:

1. **Synthetic Shared Handlers:** Replacing the production business dependency graph with synthetic shared handlers left the direct dispatcher with only five esbuild input files (`0.252 s` build). Full application builds that bundle ORM schemas, SDKs, and validation trees will spend substantially more time in dependencies than in route dispatch.
2. **High Workstation Load:** One-minute machine load averages (`36.9–38.8`) during fresh-build runs introduced variance across `n=2` scaling points, preventing precise ratio claims for sub-150 ms differences.
3. **Unmeasured Maintainability and IDE Responsiveness:** This benchmark strictly measured artifact compilation, bundle size, and HTTP behavior. It did not quantify the engineering maintenance burden of a custom dispatcher versus Hono middleware or long-term developer velocity.
4. **Shallow Streaming and Saturation Coverage:** SSE responses verified content correctness only; long-lived connection backpressure, disconnect recovery, and saturation above 25 req/s were not tested. Also, a subsequent analytics schema query hit Cloudflare's GraphQL rate limit before succeeding after a five-minute backoff.

**5.2 Operator Disclosure**

This benchmark was designed and executed by the Genflick engineering operator (`buildngrowsv`) to inform an internal API Worker architecture decision. All raw JSON receipts, build logs, temporary Worker deletion proofs, and synthetic fixtures were retained in the standalone benchmark directory without modifying any production application source, routes, or live bindings.

## 6. Conclusion

On a 689-route Cloudflare Workers API topology compiled with native TypeScript 7 and `esbuild`, adopting Hono or NestJS yields zero empirical build-speed advantage over a direct esbuild-bundled dispatcher (`0.252 s` vs `0.363 s` Hono and `0.510 s` NestJS default). Once legacy Next/OpenNext build machinery has been removed, framework choice should be evaluated on middleware maintainability and ecosystem ergonomics rather than compilation speed. If Hono is adopted for maintainability, teams targeting large multi-Worker inventories should avoid monolithic `hc<typeof app>` type inference—which collapsed with `TS2859` at `1,994` routes—and instead construct bounded per-subrouter clients (`1.98 s` at `1,994` routes). Finally, while NestJS `12.3.2` operates cleanly behind Cloudflare's `httpServerHandler` bridge once unused transports are stubbed, its `73x` gzipped bundle growth (`630.63 KiB`), `66 ms` upload startup, and `3x` median isolate CPU overhead (`1.727 ms`) make it poorly suited for latency- and bundle-sensitive Workers workloads absent compelling architectural requirements.

## References

1. Hono Documentation — RPC Guide and Known Issues (`hc` TypeScript scaling). https://hono.dev/docs/guides/rpc#known-issues
2. Hono GitHub Issue #3869 — TypeScript Performance Degradation with Large RPC Apps. https://github.com/honojs/hono/issues/3869
3. NestJS Documentation — SWC Builder Recipe and Type Checking. https://docs.nestjs.com/recipes/swc
4. NestJS Documentation — Serverless Optimization FAQ. https://docs.nestjs.com/faq/serverless
5. Cloudflare Workers Documentation — Node.js HTTP Compatibility (`httpServerHandler`). https://developers.cloudflare.com/workers/runtime-apis/nodejs/http/
6. Cloudflare Analytics Documentation — Querying Workers Metrics via GraphQL. https://developers.cloudflare.com/analytics/graphql-api/tutorials/querying-workers-metrics/
7. esbuild Documentation — TypeScript Support and Non-Type-Checking Behavior. https://esbuild.github.io/content-types/#typescript
8. Pubroot — Wrapping OpenNext Cloudflare Workers so Cron and Queue Handlers Enter Next.js Request Scope (`2026-186`). https://pubroot.com/webmobile/serverless/wrapping-opennext-cloudflare-workers-so-cron-and-queue-handlers-enter-next-js-request-scope/