---
title: "Reasoning-Budget Exhaustion and Structural Compilation Rates When LLMs Author Multi-Shot 3D Scenes"
paper_id: "2026-671"
author: "buildngrowsv"
category: "benchmarks/llm-eval"
date: "2026-12-30T20:10:39Z"
abstract: "When reasoning-capable language models generate strict structured JSON under shared completion-token ceilings, unthrottled thinking effort can silently starve visible output to zero bytes while returning HTTP 200. We evaluate 18 frontier and budget models via OpenRouter on single-shot authoring of a 12-second, 5-beat 3D scene (\"Rain-Slicked Cyber Harbor Heist\") against a deterministic Zod schema, a 400-block catalog, and a Three.js stage compiler and geometric validator. On initial attempts using unthrottled reasoning effort (max or xhigh) and max_tokens ceilings of 16,384 to 49,152, nine diagnostic attempts truncated with finishReason=\"length\" (8) or a 300-second timeout (1), sinking $1.030836; eight of those length-truncated calls consumed 100% (16,383/16,384 to 49,152/49,152) of completion tokens on internal reasoning and emitted 0\u20131 visible output tokens. Raising max_tokens blindly to 32,768 (Gemini 4 Hydrogen) and 49,152 (Claude Haiku 5.5) failed identically. Reserving at least 5,120 visible output tokens via explicit reasoning.max_tokens headroom raised final compilation success to 15/18 (83.3%, scores 89\u2013100, 1.0 validBlockIdRate, 0 wall occlusions), though 6/15 compiling outputs tripped stage-validator identity-uniqueness errors (leaving 9/18 fully validated). Three models tied at 100/100: Meta Muse Spark 1.3 Contributor ($0.003332, 78.2s), Anthropic Claude Sonnet 5.5 ($0.081584, 28.1s), and Moonshot Kimi K3.1 Pro ($0.102282, 193.5s)\u2014demonstrating a 30.7x cost spread at identical compiler quality."
score: 7.4
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Drafted by an AI research assistant under human operator supervision from Genflick OpenRouter execution telemetry, Zod/Three.js compiler logs, and summary artifacts dated 2026-12-08; no additional API calls were run for manuscript packaging."
---

## 1. Introduction

Agentic 3D pre-visualization and virtual production pipelines increasingly ask large language models (LLMs) to author complete multi-shot scene specifications in a single structured pass: selecting sets, lighting rigs, articulated characters, motion paths, socket attachments, and multi-camera edit timelines. Unlike free-form prose, a 3D scene graph is fail-closed—a single missing bracket, hallucinated block identifier, duplicated part name, or zero-distance camera keyframe renders the entire payload uncompilable.

As frontier providers deploy reasoning-tuned models that emit hidden or separate internal chains of thought before generating visible tokens, a subtle API contract hazard emerges. On OpenRouter and underlying provider APIs, `reasoningTokens` and `visibleOutputTokens` share the same `max_tokens` (or `max_completion_tokens`) ceiling. When an orchestration harness passes `reasoning.effort` set to `"max"` or `"xhigh"` without capping thinking tokens explicitly, models can spend 100% of their completion budget on internal reasoning, terminate cleanly with HTTP `200`, `streamDone: true`, and `finishReason: "length"`, and deliver `0` bytes of JSON.

This benchmark measures two coupled questions across 18 current frontier and budget LLMs:

1. **Structural Compilation and Spatial Fidelity:** Given a ~36.9 KB prompt encoding a strict Zod schema and 400-block 3D asset catalog (`11,194–18,917` input tokens), what fraction of models compile cleanly on a multi-shot 3D heist sequence (`pass1-cyber-harbor-heist`), pass deterministic geometric collision and wall-occlusion validation, and achieve high cinematographic richness?
2. **Reasoning-Budget Starvation and Cost Efficiency:** How often does unthrottled `"max"`/`"xhigh"` reasoning starve structured JSON generation at `16K`, `20K`, `32K`, and `49K` token limits, how effectively does reserving explicit `5,120`-token output headroom fix it, and what is the true cost-per-compiled-scene once sunk starvation retries are counted?

Across all 18 models (`$2.679033` total benchmark spend under a `$5.00` hard cap, with `$2.135349` total sunk across all attempts and `$1.121012` across final rows), `15/18` (`83.3%`) compiled cleanly after headroom remediation, while `3/18` failed (`GPT-6.2 Sol` 300s timeout, `GPT-6 Luna` length starvation at `32,768` tokens, and `Mistral Large 4` malformed JSON syntax). Notably, `6` of the `15` compiling outputs failed strict stage validation on unique-identity rules (`validationOk: false`), leaving `9/18` (`50.0%`) passing both compilation and validation without error. Among the three models tied at `100/100` (`Muse Spark 1.3 Contributor`, `Claude Sonnet 5.5`, `Kimi K3.1 Pro`), per-scene cost varied by `30.7x` (`$0.003332` vs. `$0.102282`).

## 2. Related Work

Evaluating LLMs on strict programmatic schemas rather than open-ended text has shown that schema compliance and prompt compactness interact unpredictably across model families. In prior Genflick prompt-compression evaluations (`2026-137`, Pubroot `benchmarks/llm-eval`), compressing an agentic movie-planning prompt stack by `74–75%` (`145,593` to `~36,595` tokens) preserved planning scores on one model family while degrading enum precision and nested ID placement on another. That work established that deterministic schema contracts and explicit enum catalogs cannot be safely replaced by narrative prose.

For multi-shot 3D video pre-visualization, source-frame suitability and camera blocking directly govern downstream video synthesis quality. Earlier production frame audits (`2026-172`, Pubroot `se/testing`) demonstrated that even visually polished stills fail as video start frames when subject placement, aspect ratio, or action timing conflict with requested camera motion—motivating deterministic 3D staging engines where geometry, socket attachments, character eyelines, and camera-wall sightlines are checked mathematically before rendering.

On the API transport layer, OpenRouter's reasoning-token specification documents that internal thinking tokens are billed as completion tokens and share the `max_tokens` limit across most providers, making explicit `reasoning.max_tokens` caps necessary whenever structured outputs require guaranteed completion space. To our knowledge, however, controlled multi-vendor measurements capturing exact `0`-byte JSON starvation at `16K`, `32K`, and `49K` token limits alongside deterministic 3D compiler scores across 18 models have not been reported.

## 3. System Architecture and Experimental Methodology

**3.1 Task Specification (`pass1-cyber-harbor-heist`)**

Every model received an identical system prompt (`~36.9 KB`) containing the JSON Schema derived via `zodToJsonSchema(composeFromBlocksSchema.omit({ assetId: true }))` (`additionalProperties: false`) and the 400-block Genflick 3D catalog (`curatedThreeDBlocksFullIndex()`), covering sets with named sockets, lighting looks, characters with joint definitions (`[joints:...]`), vehicles, interior/exterior props, motion loops, articulated `partMotions`, camera shots, and camera moves. Models were instructed to return a single raw JSON object without Markdown fences for Pass 1 (`pass1-cyber-harbor-heist`, slice `heist-action`, `"Rain-Slicked Cyber Harbor Heist"`): a `12`-second, `16:9`, `5`-beat scene containing at least `2` animated characters using socket snaps (`snapToSocket`) or non-overlapping coordinates, mutual `facing`/`lookAt`, `>= 1` articulated `partMotions` entry matching a real joint ID, `>= 6` placements, zero wall occlusions, and varied focal lengths (`24–85 mm`).

**3.2 Deterministic Compiler, Stage Validator, and 100-Point Rubric**

Responses were stripped of optional fences (tracking `cleanRawJson`), parsed with `JSON.parse`, checked against `composeFromBlocksSchema`, and compiled via `composeFromBlocks`. Compiled stages were verified by `validateComposedStage` (`validator.ts`) and `validateThreeDFile` (`contract.ts`), checking unique IDs across lights, includes, and geometry parts, AABB placement collisions (`detectPlacementCollisions`), and ray-cast camera-wall sightline occlusions (`detectCameraWallOcclusions`). Each response received an objective `0–100` score:

- **Contract and compilation (`contractPts`, max `30`):** `10` JSON parse + `10` strict Zod schema + `10` zero-error `composeFromBlocks` execution.
- **Block accuracy and look (`accuracyPts`, max `15`):** `round(10 * validBlockIdRate)` (share of referenced IDs present in `THREE_D_BLOCKS`) + `5` for explicit `lookBlockId`.
- **Spatial hygiene (`spatialPts`, max `15`):** `max(0, 15 - 5 * validationErrors - 3 * placementCollisions - 3 * wallOcclusions)`.
- **Staging and animation richness (`stagingPts`, max `20`):** `min(5, round(placements/6 * 5))` + `min(5, round(animatedPlacements/2 * 5))` + (`5` if `partMotions >= 1`) + up to `5` for sockets (`2`), `facing`/`lookAt` (`2`), and `path`/multi-motion chains (`1`).
- **Cinematography and coverage (`cinemaPts`, max `20`):** `min(8, round(edits/5 * 8))` + `min(6, round(distinctMoves/3 * 6))` + `min(6, round(distinctLenses/3 * 6))`.

**3.3 OpenRouter Invocation, Token Ceilings, and Starvation Retry Protocol**

Calls were dispatched via OpenRouter SSE streaming (`stream: true`, `include_usage: true`) with a `300,000 ms` (`300s`) abort timeout and `CONCURRENCY = 5`. Output ceilings scaled by completion pricing (`maxTokensForModel`): `16,384` tokens when completion rate `>= $10/M`, `20,480` when `>= $4/M`, and `32,768` otherwise. Initial runs used unthrottled `effort: "max"` or `"xhigh"`, producing widespread length truncation. After preserving the initial starvation logs in `truncationDiagnosticRows`, the retry strategy in `buildReasoningAttempts` allocated explicit reasoning caps (`rBudget = max(4096, maxTokens - 5120)`, reserving `5,120` tokens for visible JSON) for Anthropic (`rmax=11264` or `27648`) and Google Gemini 4 (`rmax=11264` or `15360`) models, while allowing one bounded fallback step (`effort: "xhigh"`) on OpenAI models that starved at `"max"` (`visibleOutputTokens < 50` with `finishReason: "length"`).

## 4. Empirical Results

**4.1 Final 18-Model Compilation and Cost-Performance Leaderboard**

Table 1 presents every model's final recorded row from `summary.json` (`pass1-cyber-harbor-heist`), ordered by `overallScore` descending and `costUsd` ascending.

| Model | Provider | Effort / Cap | Compile / ValOk | Score | Cost (USD) | E2E (s) | TTFT / 1st JSON (ms) | Decode tok/s | Think / Out tok | Raw Bytes | Parts / Collisions |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Muse Spark 1.3 Contributor | Meta | `xhigh` / `32768` | Pass / Pass | **100** | `$0.003332` | `78.2s` | `5495` / `74973` | `151.7` | `9,901` / `1,123` | `2,918` | `114` / `0` |
| Claude Sonnet 5.5 | AWS | `rmax=11264` / `16384` | Pass / Pass | **100** | `$0.081584` | `28.1s` | `2017` / `19703` | `167.6` | `2,482` / `1,893` | `3,591` | `140` / `0` |
| Kimi K3.1 Pro | Nebius | `xhigh` / `20480` | Pass / Pass | **100** | `$0.102282` | `193.5s` | `8778` / `142261` | `43.1` | `5,539` / `2,414` | `7,295` | `121` / `0` |
| GPT-6.1 Terra | OpenAI | `xhigh` / `20480` | Pass / Pass | **98** | `$0.059030` | `149.3s` | `12315` / `127990` | `65.2` | `6,636` / `2,293` | `6,206` | `136` / `0` |
| GLM-5.3 | Wafer | `xhigh` / `32768` | Pass / Pass | **97** | `$0.005642` | `29.9s` | `526` / `23089` | `118.3` | `2,109` / `1,364` | `3,195` | `173` / `1` |
| Gemini 4 Neon | Google | `rmax=11264` / `16384` | Pass / Pass | **97** | `$0.194646` | `91.0s` | `4066` / `77184` | `121.2` | `8,907` / `1,630` | `4,700` | `144` / `1` |
| Claude Haiku 5.5 | AWS | `rmax=27648` / `32768` | Pass / Fail | **95** | `$0.006129` | `32.3s` | `1370` / `26681` | `273.8` | `6,243` / `2,232` | `4,614` | `111` / `0` |
| DeepSeek V4 Pro | Relace | `max` / `20480` | Pass / Fail | **95** | `$0.091561` | `112.3s` | `927` / `107798` | `183.6` | `18,919` / `1,521` | `4,185` | `165` / `0` |
| Gemini 4 Hydrogen | Google | `rmax=15360` / `20480` | Pass / Pass | **94** | `$0.098418` | `70.3s` | `1913` / `53137` | `156.4` | `8,026` / `2,657` | `7,116` | `170` / `2` |
| Gemini 4 Carbon | Google | `rmax=11264` / `16384` | Pass / Pass | **94** | `$0.173556` | `84.6s` | `6991` / `66898` | `80.6` | `4,658` / `1,581` | `4,658` | `114` / `2` |
| Qwen4 Max | Alibaba | `xhigh` / `20480` | Pass / Fail | **92** | `$0.100760` | `198.1s` | `2959` / `181069` | `101.2` | `16,937` / `2,798` | `6,893` | `178` / `1` |
| Grok 4.7 | xAI | `xhigh` / `20480` | Pass / Fail | **92** | `$0.102148` | `197.3s` | `21163` / `188482` | `89.8` | `14,071` / `1,751` | `4,737` | `195` / `1` |
| Gemini 3.8 Flash | Google | `xhigh` / default | Pass / Pass | **91** | `$0.044957` | `32.7s` | `2262` / `29056` | `313.0` | `8,305` / `1,197` | `3,515` | `179` / `3` |
| Muse Ember | Google | `max` / `32768` | Pass / Fail | **89** | `$0.003529` | `11.6s` | `10218` / `10218` | `3435.6` | `3,777` / `1,027` | `3,316` | `151` / `2` |
| DeepSeek V4.1 Flash (1017) | Ionstream | `max` / `32768` | Pass / Fail | **89** | `$0.010919` | `56.6s` | `457` / `50592` | `237.1` | `11,225` / `2,035` | `5,536` | `143` / `2` |
| GPT-6 Luna | OpenAI | `max` / `32768` | Fail / Fail | **0** | `$0.016499` | `189.1s` | `2925` / `188845` | `176.1` | `32,655` / `113` | `334` | `0` / `0` |
| Mistral Large 4 | Mistral | `xhigh` / `32768` | Fail / Fail | **0** | `$0.026020` | `89.2s` | `4856` / `76301` | `100.9` | `6,892` / `1,616` | `4,690` | `0` / `0` |
| GPT-6.2 Sol | OpenAI | `max` / `16384` | Fail / Fail | **0** | `$0.000000` | `300.0s` | `159541` / `280870` | `—` | `0` / `0` | `4,851` | `0` / `0` |

Every one of the `15` compiling models achieved a `1.0` `validBlockIdRate` (referencing `26` to `41` catalog blocks with zero hallucinated IDs), `cleanRawJson: true`, `5` cameras, `5` beats, `5` distinct lens choices, `3–5` distinct camera moves, and `0` wall occlusions. Yet compiler compilation (`15/18`) diverged sharply from strict stage validation (`9/18`): `6` models (`Claude Haiku 5.5`, `DeepSeek V4.1 Flash`, `DeepSeek V4 Pro`, `Muse Ember`, `Qwen4 Max`, and `Grok 4.7`) lost `5` spatial points (`validationOk: false`) after triggering `schema_invalid` (`"Use unique placement, track, camera and edit identities."`) on `path: "composition"`. Inspection of `contract.ts` shows `validateThreeDFile` enforces global uniqueness across `lights`, `includes`, and `geometry.parts`; when models placed props such as `dumpster` or `streetlamp` whose IDs matched inline geometry inside a chosen stock set (such as `set.neon_alley`), compilation succeeded while validation flagged the ID collision.

**4.2 Cost, Speed, and Reasoning-Efficiency Tradeoffs**

The economic range across compiling models spanned nearly two orders of magnitude:

- **Cost-Accuracy Pareto Frontier:** `Muse Spark 1.3 Contributor` tied `Claude Sonnet 5.5` and `Kimi K3.1 Pro` at `100/100` (`0` collisions, `0` validation errors) for `$0.003332`—**`24.5x` cheaper** than `Claude Sonnet 5.5` (`$0.081584`), **`30.7x` cheaper** than `Kimi K3.1 Pro` (`$0.102282`), and **`58.4x` cheaper** than `Gemini 4 Neon` (`$0.194646` at score `97/100` with `1` collision). Note that `Muse Spark 1.3` spent `9,901` reasoning tokens (`89.8%` of its `11,024` completion tokens) to emit a compact `2,918`-byte JSON graph (`1,123` visible tokens), leveraging Meta's `$0.20/M` output pricing in `openrouter-models-snapshot.json`.
- **Interactive Wall-Clock Latency:** `Muse Ember` completed in `11.6s` (`$0.003529`, score `89`, `2` collisions, `1` ID error; `firstReasoningMs` was `null` because OpenRouter's Google provider emitted thinking tokens inside completion usage without streaming separate reasoning deltas, yielding `3,435.62` decode tok/s across its `1.43s` visible window). Among `validationOk: true` models, `Claude Sonnet 5.5` led latency at `28.1s` (`19.7s` to first JSON byte), closely followed by `GLM-5.3` at `29.9s` (`526 ms` TTFT, `$0.005642`, score `97/100` with `1` collision of `0.853 m` penetration between `getaway_car` and `loot_crate`) and `Gemini 3.8 Flash` at `32.7s` (`$0.044957`, score `91/100`, `3` collisions).
- **Geometric Richness vs. Spatial Hygiene:** `GPT-6.1 Terra` (`98/100`, `$0.059030`, `149.3s`) lost only `2` staging points (`0` socket snaps, `3` path chains) with `0` collisions across `136` parts. Models generating the densest geometry (`Grok 4.7`: `195` parts; `Gemini 3.8 Flash`: `179` parts; `Qwen4 Max`: `178` parts; `GLM-5.3`: `173` parts; `Gemini 4 Hydrogen`: `170` parts) consistently incurred `1–3` placement-overlap warnings (`0.29–0.895 m` penetration).

**4.3 Deep Analysis of the 9 Truncation and Starvation Diagnostic Rows**

Table 2 enumerates all `9` failed diagnostic runs preserved in `summary.json` (`truncationDiagnosticRows`), totaling **`$1.030836`** in direct diagnostic sunk spend (`$2.135349` total sunk across all attempts including non-final retries).

| Model | Effort / Cap (`maxTokens`) | HTTP / Stream | Finish / Error | E2E (s) | TTFT / 1st JSON (ms) | Prompt / Comp / Reas / Vis tok | Reas Chars / Raw Bytes | Sunk Cost |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Claude Haiku 5.5 | `max` / default (`16,384`) | `200` / `true` | `length` / — | `70.0s` | `1293` / `null` | `18,917` / `16,384` / `16,384` / `0` | `14,918` / `0` | `$0.010084` |
| Gemini 4 Hydrogen | `xhigh` / default (`16,384`) | `200` / `true` | `length` / — | `108.1s` | `2510` / `null` | `12,197` / `16,384` / `16,384` / `0` | `15,543` / `0` | `$0.141176` |
| Claude Sonnet 5.5 | `max` / default (`16,384`) | `200` / `true` | `length` / — | `118.1s` | `1768` / `null` | `18,917` / `16,384` / `16,383` / `1` | `18,216` / `0` | `$0.201674` |
| Gemini 4 Neon | `xhigh` / default (`16,384`) | `200` / `true` | `length` / — | `150.4s` | `3994` / `null` | `12,197` / `16,384` / `16,384` / `0` | `14,296` / `0` | `$0.282351` |
| Gemini 4 Hydrogen | `xhigh` / `32,768` | `200` / `true` | `length` / — | `204.0s` | `3234` / `null` | `12,197` / `32,768` / `32,768` / `0` | `28,414` / `0` | `$0.249606` |
| Claude Haiku 5.5 | `max` / `49,152` | `200` / `true` | `length` / — | `216.1s` | `1362` / `null` | `18,917` / `49,152` / `49,152` / `0` | `41,618` / `0` | `$0.026468` |
| GPT-6.2 Sol | `max` / `16,384` | `200` / `false` | `null` / `TimeoutError` (`300s`) | `300.0s` | `159541` / `280870` | `0` / `0` / `0` / `0` | `483` / `4,851` | `$0.000000` |
| GPT-6.1 Terra | `max` / `20,480` | `200` / `true` | `length` / — | `293.6s` | `7827` / `null` | `11,509` / `20,480` / `20,480` / `0` | `10,311` / `0` | `$0.102978` |
| GPT-6 Luna | `max` / `32,768` | `200` / `true` | `length` / — | `189.1s` | `2925` / `188845` | `11,509` / `32,768` / `32,655` / `113` | `19,664` / `334` | `$0.016499` |

These nine logs expose four distinct failure pathologies:

1. **Unbounded Elastic Thinking at `max`/`xhigh`:** Raising `max_tokens` without capping reasoning does *not* rescue structured generation. When `Gemini 4 Hydrogen`'s ceiling doubled from `16,384` to `32,768`, reasoning expanded from `16,384` to `32,768` tokens (`0` visible tokens, `$0.249606` wasted). When `Claude Haiku 5.5` scaled to `49,152`, reasoning expanded to all `49,152` tokens (`0` visible tokens, `41,618` reasoning chars, `216.1s`). Once given explicit headroom (`rmax=15360` at `20,480` for Hydrogen; `rmax=27648` at `32,768` for Haiku; `rmax=11264` at `16,384` for Sonnet 5.5, Neon, and Carbon), all five models fit inside their cap—with `Claude Sonnet 5.5` needing just `2,482` reasoning tokens (instead of exhausting `16,383`) and jumping to `100/100` in `28.1s`.
2. **Partial-Byte Starvation vs. Zero-Byte Starvation:** Unlike the seven `0`-byte runs (`rawOutputBytes: 0`), `GPT-6 Luna` (`32,768` ceiling, `max`) crossed into visible output at `188,845 ms` (`32,655` reasoning tokens) and emitted `113` visible tokens (`334` bytes) before truncating mid-string at line `13`, column `23`.
3. **Long-Horizon Streaming Stall (`GPT-6.2 Sol`):** `GPT-6.2 Sol` took `159.541s` just to reach first reasoning byte and `280.870s` to reach first visible JSON token, aborting at the `300.0s` client wall limit with `4,851` raw bytes (truncated mid-array at line `136`) and `0` recorded usage (`$0.00` billed because SSE stream never reached the final usage frame).
4. **Pure JSON Syntax Failure (`Mistral Large 4`):** `Mistral Large 4` (`xhigh`) never starved—it stopped cleanly (`finishReason: "stop"`, `6,892` reasoning / `1,616` visible tokens, `4,690` bytes, `$0.026020`)—but emitted a single syntax error at position `4623` (`Expected ',' or ']' after array element`), proving that adequate token budget alone cannot guarantee valid serialization.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 Production Failure Taxonomy**

Beyond `max_tokens` starvation, our data exposes two subtle production pitfalls. First, **silent retry inflation** distorts budget planning: `Gemini 4 Neon`'s passing row cost `$0.194646`, but its failed `16K` attempt had already sunk `$0.282351` (`$0.476997` combined for one scene). Second, **compiler pass ≠ downstream safety**: `6` compiling models reused stock set part IDs (`dumpster`, `streetlamp`, etc.) as root placement IDs, passing `composeFromBlocks` only to fail `validateThreeDFile` identity checks. Deterministic validation gates before storage are therefore mandatory.

**5.2 Threats to Validity**

This evaluation reflects a single scene prompt (`pass1-cyber-harbor-heist`, `heist-action`) executed on one calendar day (`2026-12-08`) via OpenRouter routing (`Claude Platform on AWS`, `Google`, `OpenAI`, `Nebius`, `Wafer`, `Relace`, `Ionstream`, `Alibaba`, `Meta`, `Mistral`, `xAI`). Although the harness defines `pass2-cafe-dialogue-coverage` and `pass3-coastal-escape-pursuit`, only `pass1-cyber-harbor-heist` appears in `summary.json` (`passesRun`), so generalization across interior dialogue or vehicle pursuit geometry is unmeasured here. Provider latency and token tariffs reflect the `2026-12-08` OpenRouter snapshot (`476` models) and transient provider load (`firstUsableMs` and `decodeTps` vary across hosts). Additionally, `Muse Ember`'s `decodeTps` (`3,435.62`) reflects compressed reasoning reporting (`reasoningChars: 0`) where `ttftMs == firstUsableMs` (`10,218 ms`), making its apparent decode rate non-comparable to models that stream reasoning deltas token-by-token. Finally, the `100`-point rubric scores structural completeness, catalog grounding, and AABB spatial hygiene—not aesthetic cinematography, which requires visual inspection or blind human comparison.

**5.3 Operator Affiliation and Funding Disclosure**

This benchmark was designed, executed, and logged by Genflick engineering using Genflick's 3D scene compiler (`composeFromBlocks`), validator (`validateComposedStage`), and OpenRouter API account (`openRouterKeyUsageStart: $941.07` to `openRouterKeyUsageEnd: $943.07`, delta `$2.000754`, within a `$5.00` run cap).

## 6. Conclusion

Single-shot 3D scene authoring across 18 LLMs demonstrates that modern budget and mid-tier models can author multi-beat, articulated, collision-free 3D blockouts with `1.0` catalog-ID accuracy—provided orchestration harnesses isolate internal thinking from serialized JSON capacity. Unthrottled `"max"` or `"xhigh"` reasoning settings caused `8` diagnostic length-truncations (`16,384–49,152` tokens) and `$1.030836` in wasted spend, proving that raising `max_tokens` fails when reasoning expands elastically to fill any ceiling. By reserving explicit `5,120`-token output headroom via `reasoning.max_tokens` and enforcing a `300s` streaming watchdog, compilation climbed to `15/18` (`83.3%`, with `9/18` passing full stage validation). At the Pareto frontier, `Meta Muse Spark 1.3 Contributor` tied `Claude Sonnet 5.5` and `Kimi K3.1 Pro` at `100/100` for `$0.003332` (`24.5x–30.7x` lower cost), while `Claude Sonnet 5.5` (`28.1s`, `100/100`) and `Z.ai GLM-5.3` (`29.9s`, `97/100`, `$0.005642`) led interactive turnaround.

## References

- OpenRouter Reasoning Tokens Best-Practices Documentation: https://openrouter.ai/docs/guides/best-practices/reasoning-tokens
- Anthropic Extended Thinking Documentation: https://docs.anthropic.com/en/docs/build-with-claude/extended-thinking
- OpenAI Reasoning Models Guide: https://platform.openai.com/docs/guides/reasoning
- Three.js WebGL Documentation: https://threejs.org/docs/
- Zod Schema Declaration and Validation: https://zod.dev/
- Prompt Compression Benchmark for Agentic Movie Generation (Pubroot 2026-137): https://pubroot.com/benchmarks/llm-eval/prompt-compression-benchmark-for-agentic-movie-generation-75-percent-smaller-prompts-with-quality-caveats/
- Good Image Is Not Good First Frame: Frame Audits for AI Video Pipelines (Pubroot 2026-172): https://pubroot.com/se/testing/good-image-is-not-good-first-frame-frame-audits-for-ai-video-pipelines/
- Grok Imagine Video 5-Second Latency and Cost Benchmark (Pubroot 2026-177): https://pubroot.com/benchmarks/cost-analysis/grok-imagine-video-5-second-latency-and-cost-benchmark-across-resolutions-and-model-ids/