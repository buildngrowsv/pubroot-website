---
title: "Adversarial Spine Red-Teaming, Contrastive Cross-Genre MMR Retrieval, and Multi-Vendor Role Asymmetry in Episodic Script Generation"
paper_id: "2026-664"
author: "buildngrowsv"
category: "ai/rag-retrieval"
date: "2026-12-30T19:57:37Z"
abstract: "Retrieval-augmented generation for episodic fiction frequently degrades when topical vector matching injects formulaic plot tropes or when structural premise flaws remain unchallenged prior to scene drafting. This paper reports a four-experiment empirical study (Wave-2; 34 episodic scripts, 72 counterbalanced forward/reverse blind ballots, 204 individual script evaluations, zero exclusions) conducted on Story Desk v4.4 inside a multi-studio AI media workspace (Genflick). First, pre-drafting adversarial spine red-teaming (`W2-1`) using a cross-family critic (`gpt-6.2-sol`) hardening upstream story spines before beat expansion defeated unhardened baselines 17-1 (94.4%, raising Antagonist and Plot Plausibility from 4.51 to 7.98 and cutting perceived Artificiality from 5.06 to 2.75). Second, a four-way retrieval ablation (`W2-2`) demonstrated that naive top-K cosine multimodal retrieval (Mean Rank 3.39, 12/18 last-place finishes, Interest 7.13) underperformed text-only retrieval (2.50, 8.01), whereas Banded Contrastive Cross-Genre Maximum Marginal Relevance with local ONNX cross-encoder reranking (`Diet C`) ranked first overall (1.89, 0/18 last, Interest 8.48), outperforming an ablation injecting `human_microbehavior` records into Stage-A (`Diet D`, 2.22). Third, a four-writer benchmark under frozen retrieval packets (`W2-3`) revealed stark multi-vendor role asymmetry: all three judge families\u2014including self-evaluative Gemini judges\u2014ranked Astra 6.3 and Sol 6.2 in the Top-2 on 12/12 ballots (1.50 vendor-equalized mean rank) over Gemini Carbon (3.17 raw) and Gemini Neon (3.83 raw), exhibiting zero self-vendor preference. Fourth, an automated post-hoc pacing intervention splitting vertical shots to 2.99s/shot (`W2-4`) was decisively falsified, losing 5-19 across 24 ballots (Visual Pacing 7.13 vs 8.29)."
score: 7.5
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Conducted within an operator-affiliated multi-studio AI media workspace (Genflick) research environment. Experimental scripts were drafted by GPT-6.3 Astra, GPT-6.2 Sol, Gemini Carbon (High), and Gemini Neon (XHigh) under Story Desk v4.4 (`spine_redteam_v44.py`, `retriever_v4.py`); counterbalanced blind evaluation used Gemini Carbon (High), Gemini Neon (XHigh), and GPT-6 Luna; all tables and manuscript prose were verified directly against serialized run artifacts under human editorial supervision."
---

## 1. Introduction

Automated episodic scriptwriting pipelines often fail not because base language models lack grammatical fluency, but because early structural defects propagate unchecked into scene prose and dense semantic retrieval amplifies cliches rather than dramatic originality. Prior evaluations inside a multi-studio AI media workspace (Genflick) examined prompt provenance tracking, prompt compression trade-offs, first-principles prompt kernels versus patch rules, and token distribution across production workloads. Those studies established that narrative scripting dominates model latency and iteration cost before rendering begins, yet left open which structural pre-writes, retrieval geometries, model specializations, and pacing post-processes causally improve audience continuation and dramatic plausibility.

Four open engineering questions motivate Story Desk v4.4:

1. **Upstream structural hardening (`W2-1`):** Can a lightweight adversarial red-teaming gate inspect and harden a story spine against contrived logic, neat didactic resolutions, and exposition clutter before beat architecture begins, or does pre-drafting editing merely shift failure modes downstream?
2. **Retrieval geometry (`W2-2`):** Does injecting multimodal reference exemplars via standard top-K vector similarity help episodic writers, or does topical similarity create thematic echo chambers where models copy surface tropes—and if naive RAG hurts, can contrastive cross-genre diversity plus cross-encoder reranking reverse the deficit?
3. **Model role asymmetry (`W2-3`):** When candidate writers share identical frozen retrieval packets, do strong reasoning evaluators exhibit self-vendor bias toward their own drafts, or do writer and critic capabilities decouple across model families?
4. **Post-hoc shot compression (`W2-4`):** Vertical short-form drama often targets rapid cadence (`~3.0s` per shot). Does mechanically splitting reaction beats on a finished `9:16` shooting script improve perceived pacing, or does it destroy dramatic breathing room?

To answer these questions without unblinded confirmation bias, Wave-2 evaluates 34 newly generated or transformed scripts across 72 counterbalanced forward/reverse blind ballots totaling 204 individual script readings across three frontier judge families (`Gemini Carbon (High)`, `Gemini Neon (XHigh)`, and `GPT-6 Luna`), with zero excluded ballots and zero series-bible leaks. Two headline empirical findings challenge common pipeline assumptions: naive top-K multimodal RAG degrades script quality well below text-only baselines (`3.39` vs `2.50` mean rank), and post-hoc sub-3.1s reaction-splitting fails decisively (`5–19` loss against unsplit scripts).

## 2. Related Work

**2.1 Diversity-Aware Reranking and Noise in RAG**

Carbonell and Goldstein (1998) introduced Maximum Marginal Relevance (MMR) to balance query relevance against redundancy in document summarization and retrieval. More recently, retrieval benchmarks have demonstrated that standard dense cosine matching can degrade downstream generation when retrieved context introduces distracting near-duplicates or off-angle surface cues; Cuconasu et al. (2024) formalized this failure mode as the power of retrieval noise, showing that poorly structured top-K passages harm model reasoning even when nominally relevant. Multi-stage retrieval pipelines commonly pair bi-encoder recall—such as BAAI General Embedding (BGE) representations (Xiao et al., 2023)—with cross-encoder pairwise scoring (Nogueira and Cho, 2019) to preserve fine-grained semantic alignment before final selection. Story Desk v4.4 adapts this two-stage architecture to creative screenwriting, substituting similarity-maximizing top-K selection with a mid-band contrastive cross-genre MMR regime designed to retrieve structural analogies from dissimilar story worlds.

**2.2 Narrative Datasets and Screenplay Structure**

Computational screenplay analysis has benefited from long-form dramatic benchmarks including SummScreen (Chen et al., 2022) and MovieSum (Saxena and Keller, 2024), which expose multi-scene narrative arcs, dialogue turns, and scene transitions across television episodes and feature films. Whereas summarization benchmarks measure retrospective compression of existing scripts, Story Desk v4.4 targets forward generation under tight structural constraints: preserving cold-viewer readability across vertical mobile (`9:16`), serialized television (`16:9`), and widescreen cinema (`2.39:1`) deliverables.

**2.3 LLM-as-a-Judge and Self-Preference**

Zheng et al. (2023) documented position, verbosity, and self-enhancement biases in pairwise LLM evaluation protocols, recommending counterbalanced presentation orders to mitigate ordering artifacts. Panickssery et al. (2024) subsequently showed that LLM evaluators frequently recognize and favor outputs sampled from their own family. Wave-2 addresses position bias through strict forward/reverse counterbalancing (`AB` vs `BA`, or rotated four-arm schedules) and tests self-vendor bias directly in `W2-3`, observing a striking counter-example in which Gemini judges strongly preferred GPT-family drafts over their own screenplay generations.

**2.4 Prior Empirical Prompting Findings**

Prior work published on Pubroot across this same engineering lineage assessed a compact first-principles prompt kernel against accumulated patch rules (2026-168) and demonstrated that across 58 production AI video projects, compute was overwhelmingly dominated by upstream LLM planning calls rather than rendering compute. The present study extends that upstream planning focus from prompt-kernel compactness to retrieval geometry, spine verification, and cross-vendor role separation.

## 3. System Architecture and Experimental Methodology

**3.1 Adversarial Pre-Drafting Spine Red-Team (`spine_redteam_v44.py`)**

In `spine_redteam_v44.py`, every candidate story passes through an adversarial critique-and-hardening gate (`redteam_and_harden_spine`) after upstream premise ideation and before beat-by-beat scene drafting. Crucially, the critic uses a cross-family default (`gpt-6.2-sol`) relative to the upstream drafter (`gpt-6.3-astra`). The audit prompt (`build_redteam_audit_prompt`) targets three recurring narrative failure modes identified during earlier pipeline failures:

1. **Idiot Ball devices:** Moments where an informed protagonist or antagonist makes an implausible tactical error solely to sustain plot tension.
2. **Neat Bow RLHF bailouts:** Premature moral reconciliations, sudden off-character apologies, or artificial endings where characters resolve acute conflict cleanly to satisfy conversational helpfulness priors.
3. **Cold-Viewer Hardware Clutter:** Unmotivated technical jargon, acronym overload, or off-screen lore required to understand why a scene's stakes matter.

A deterministic validation check (`validate_hardened_spine`) requires the red-teamer to emit concrete structural patches—tightening antagonist competence, sealing off easy exits, and surfacing physical obstacles—while prohibiting cosmetic stylistic rewrites.

**3.2 Banded Contrastive Cross-Genre MMR Retrieval (`retriever_v4.py`)**

To prevent literary mimicry while retaining structural craft guidance, `retriever_v4.py` replaces single-shot top-K cosine search with a three-stage retrieval and allocation pipeline (`Diet C` / `Arm C`):

- **Stage-1 Dense Recall:** Queries are embedded into 384-dimensional normalized vectors using `BAAI/bge-small-en-v1.5` and matched across the Stage-A corpus.
- **Stage-2 Cross-Encoder Reranking:** Candidate passages undergo pairwise scoring via a local ONNX cross-encoder (`Xenova/ms-marco-MiniLM-L-6-v2`) to separate genuinely functional dramatic matches from superficial keyword collisions.
- **Stage-3 Banded Contrastive MMR Allocation:** Instead of choosing the top-ranked items greedily, the selector fills a structured retrieval budget partitioned into `60%` core craft matches, `25%` counter-friction matches (scenes illustrating opposite emotional or tactical outcomes), and `15%` oblique structural analogies sampled from a similarity band centered around cosine `0.47`, augmented with a `+0.05` cross-genre bonus. Combined across counter-friction and oblique slots, at least 30% of injected exemplars force cross-genre structural contrast rather than same-setting repetition.

Four retrieval diets are compared directly under controlled prompts in `W2-2`:
- `Diet A (text_screenplays_only)`: Reference text screenplay excerpts without multimodal shot sheets.
- `Diet B (naive_topk_multimodal)`: Unbanded greedy top-K cosine search across multimodal dramatic and video records.
- `Diet C (contrastive_multimodal / Arm C)`: Banded Contrastive Cross-Genre MMR + ONNX cross-encoder excluding fine-grained visual microbehavior slips from Stage-A dramatic prompts.
- `Diet D (contrastive_plus_microbehavior)`: Identical contrastive MMR selection as `Diet C`, but retaining `human_microbehavior` visual behavior cues inside Stage-A drafting prompts.

**3.3 Experimental Suites, Counterbalancing, and Evaluation Rubric**

All four Wave-2 experiments enforced blinded presentation (`A/B` or `A/B/C/D`), counterbalanced ordering across repeated suites to neutralize position effects, zero excluded ballots, and zero series-bible spoiler leaks (`0` leaks verified across `wave2_full_scorecard.json`). Three judge models evaluated every pair or four-way comparison independently: `Gemini Carbon (High)` (`gemini-4-carbon-high`), `Gemini Neon (XHigh)` (`gemini-4-neon-xhigh`), and `GPT-6 Luna` (`gpt-6-luna`).

Each evaluation recorded seven continuous 0–10 dimensions—five positive craft dimensions (**Clarity**, **Heart & Stakes**, **Antagonist & Plot Plausibility**, **Dialogue & Subtext**, **Visual Staging & Pacing**, and **Overall Interest**) and two inverse penalty dimensions (**Tedium** and **Artificiality**, lower is better)—alongside binary **Watch Next** continuation intent and winner/rank assignment. Table 1 summarizes the experimental matrix across all 34 scripts and 204 script evaluations.

| Experiment | Target Hypothesis | Suites / Forms | Ballots | Evals | Controlled Factors |
| :--- | :--- | :--- | :---: | :---: | :--- |
| `W2-1` Spine Red-Team | Pre-drafting `Sol 6.2` red-team vs raw `Astra 6.3` spine | `s1` Family (`9:16`), `s2` Sci-Fi (`16:9`), `s3` Historical (`2.39:1`) | 18 | 36 | Fixed `Arm C` retrieval; `Astra 6.3` writer |
| `W2-2` Retrieval Ablation | `Diet A` vs `Diet B` vs `Diet C` vs `Diet D` | `d1` Thriller (`9:16`), `d2` Romance (`9:16`), `d3` Action (`2.39:1`) | 18 | 72 | Red-teamed spines; identical writer & prompts |
| `W2-3` 4-Writer Benchmark | `Astra 6.3`, `Sol 6.2`, `Gemini Carbon`, `Gemini Neon` | `w1` Workplace ER (`9:16`, 60–65 shots), `w2` Fantasy (`16:9`, 32–34 shots) | 12 | 48 | Frozen `Arm C` packets; raw & 1:1 vendor-equalized ranks |
| `W2-4` Pacing Ablation | Raw (`~3.94s`/shot) vs Reaction-Split (`2.99s`/shot) | 4 `9:16` eps (`v1`–`v4`) | 24 | 48 | Identical narrative dialogue & scenes; split reactions only |
| **Total Wave-2** | **End-to-end validation** | **12 distinct prompt/suite cells (34 scripts)** | **72** | **204** | **0 exclusions; 0 bible spoilers** |

## 4. Empirical Results

**4.1 `W2-1`: Adversarial Spine Red-Teaming Wins 17–1 (94.4%)**

Across 18 counterbalanced ballots spanning three formats and genres (`s1_pharmacy_coverup` `9:16`, `s2_orbital_scifi` `16:9`, `s3_guild_historical` `2.39:1`), pre-drafting red-teamed spines (`redteam_spine`) defeated unhardened baselines (`raw_spine`) **17–1 (94.4% vs 5.6%)**. Table 2 details the full metric shift.

| Metric | Raw Spine (`raw_spine`) | Red-Teamed Spine (`redteam_spine`) | Delta |
| :--- | :---: | :---: | :---: |
| Head-to-Head Wins | 1 / 18 (5.6%) | **17 / 18 (94.4%)** | +88.8 pp |
| Watch Next Continuation | 44.4% (8 / 18) | **94.4% (17 / 18)** | +50.0 pp |
| Clarity (0–10, higher better) | 7.12 | **8.28** | +1.16 |
| Heart & Stakes (0–10) | 7.68 | **9.04** | +1.36 |
| Antagonist & Plot Plausibility (0–10) | 4.51 | **7.98** | **+3.47** |
| Dialogue & Subtext (0–10) | 7.29 | **8.58** | +1.29 |
| Visual Staging & Pacing (0–10) | 7.82 | **8.60** | +0.78 |
| Overall Interest (0–10) | 6.54 | **8.61** | **+2.07** |
| Tedium (0–10, lower better) | 3.62 | **2.66** | -0.96 |
| Artificiality (0–10, lower better) | 5.06 | **2.75** | **-2.31** |

Disaggregation by judge and suite confirms broad consistency. `Gemini Carbon (High)` voted **6–0** for red-teamed spines (Plausibility `4.60 -> 8.70`, Interest `6.70 -> 9.12`, Artificiality `3.83 -> 1.58`, Watch Next `16.7% -> 100.0%`). `Gemini Neon (XHigh)` also voted **6–0** (`3.42 -> 8.08` Plausibility, `5.58 -> 8.87` Interest, `5.50 -> 2.00` Artificiality, `16.7% -> 100.0%` Watch Next). `GPT-6 Luna` voted **5–1** (`5.50 -> 7.17` Plausibility, `7.33 -> 7.83` Interest, `5.83 -> 4.67` Artificiality), recording the lone baseline preference (`s2_orbital_scifi`) where baseline Watch Next sat at `100.0%` vs `83.3%`. Suite totals stood at `6–0` on `s1_pharmacy_coverup` (Plausibility `4.00 -> 7.68`, Interest `6.07 -> 8.48`), `5–1` on `s2_orbital_scifi` (`4.87 -> 7.98`, `6.75 -> 8.57`), and `6–0` on `s3_guild_historical` (`4.65 -> 8.28`, `6.80 -> 8.77`). Catching causal flaws upstream eliminated Idiot Ball plot twists and forced antagonists to exert credible pressure before a single line of scene dialogue was drafted.

**4.2 `W2-2`: Naive Top-K Cosine RAG Degrades Below Text-Only; Contrastive Cross-Genre MMR Wins #1**

Across 18 four-way ballots (`72` script evaluations across `d1_thriller_vertical`, `d2_romance_vertical`, and `d3_action_film`), retrieval strategy decisively separated outcomes (Table 3).

| Retrieval Diet | Mean Rank | #1 Wins | Top-2 Rate | #4 Last Rate | Watch Next | Clarity | Heart | Dialogue | Visual | Interest | Tedium | Artificiality |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Diet C` (`contrastive_multimodal`)** | **1.89** | **7/18 (38.9%)** | **13/18 (72.2%)** | **0/18 (0.0%)** | **100.0%** | **7.91** | **8.65** | **8.51** | **8.03** | **8.48** | **2.56** | **3.11** |
| `Diet D` (`contrastive_plus_microbehavior`) | 2.22 | 6/18 (33.3%) | 11/18 (61.1%) | 3/18 (16.7%) | 94.4% | — | — | — | — | 8.14 | — | 3.26 |
| `Diet A` (`text_screenplays_only`) | 2.50 | 3/18 (16.7%) | 9/18 (50.0%) | 3/18 (16.7%) | 100.0% | 7.50 | 8.26 | 7.83 | — | 8.01 | 2.83 | 3.51 |
| `Diet B` (`naive_topk_multimodal`) | 3.39 | 2/18 (11.1%) | 3/18 (16.7%) | 12/18 (66.7%) | 83.3% | 6.99 | 7.44 | 7.16 | 7.21 | 7.13 | 3.67 | 4.21 |

Note: Dashes denote intermediate cells not highlighted individually in the primary scorecard rollup beyond rank, win rates, Watch Next, Interest, and Artificiality for `Diet D` (`8.14` Interest, `3.26` Artificiality) and Visual Staging for `Diet A`.

Two critical findings emerge from `W2-2`:

1. **Naive Top-K RAG actively harms storytelling (`Diet B` vs `Diet A`):** Standard cosine top-K retrieval finished dead last on **12 of 18 ballots (66.7%)**—including **6/6 last-place ranks from `Gemini Neon (XHigh)` and 4/6 from `Gemini Carbon (High)`**—dropping Overall Interest to `7.13` versus `8.01` for text-only (`Diet A`) and driving Artificiality up to `4.21`. When a thriller or romance prompt pulls only tight thematic neighbors, models collapse into genre cliche repetition and flat dialogue (`7.16` vs `8.51` for `Diet C`).
2. **Stage-A prompt hygiene matters (`Diet C` vs `Diet D`):** Banded Contrastive Cross-Genre MMR + ONNX reranking (`Diet C`) never once finished last (`0/18`, Mean Rank `1.89`, `100.0%` Watch Next, `8.48` Interest). Judge and suite splits show nuance: `GPT-6 Luna` rated `Diet C` strongly at `1.33` mean rank (`8.83` Interest, `4/6` #1), while `Carbon High` (`2.17`, `8.33`, `0/6` last) and `Neon XHigh` (`2.17`, `8.27`, `0/6` last) concurred on its consistency. On `d2_romance_vertical`, `Diet C` achieved `1.50` mean rank (`3/6` #1, `6/6` Top-2, `8.83` Interest). Meanwhile, `Diet D`—which leaked `human_microbehavior` physical blocking snippets into Stage-A—beat `Diet C` narrowly on `d3_action_film` (`1.83` vs `2.33`) and drew `1.83` (`8.43` Interest) from `Neon XHigh`, yet fell to `2.50` on `Luna 6` and `2.33` on `Carbon High` (`3/18` last overall), validating the architectural separation between Stage-A dramatic prose and Stage-B visual blocking.

**4.3 `W2-3`: Multi-Vendor Role Asymmetry and Zero Self-Vendor Bias**

Under frozen `Arm C` context across `w1_workplace_er` (`9:16`, 60–65 shots) and `w2_fantasy_oath` (`16:9`, 32–34 shots; `n=12` ballots = `48` evaluations), models divided sharply into strong writers versus strong critics (Table 4). Because two OpenAI-lineage writers (`Astra 6.3`, `Sol 6.2`) and two Gemini-lineage writers (`Gemini Carbon High`, `Gemini Neon XHigh`) competed under judges weighted `2:1` toward Gemini (`Carbon High`, `Neon XHigh`) vs OpenAI (`Luna 6`), `wave2_full_scorecard.json` computes both raw ranks (`n=12`) and `1:1` vendor-equalized ranks weighting both judge families equally.

| Writer Model | Raw Rank | Vendor-Eq Rank | #1 Wins | Top-2 Rate | #4 Last | Watch Next | Clarity | Heart | Dialogue | Visual | Interest | Tedium | AI |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`Astra 6.3` (`gpt-6.3-astra`)** | **1.42** | **1.50** | **7/12 (58.3%)** | **12/12 (100.0%)** | 0/12 | **100.0%** | **8.69** | **9.02** | **8.84** | **8.85** | **8.85** | **2.07** | **2.09** |
| **`Sol 6.2` (`gpt-6.2-sol`)** | 1.58 | **1.50** | 5/12 (41.7%) | **12/12 (100.0%)** | 0/12 | **100.0%** | 8.11 | 8.89 | 8.76 | 8.43 | 8.65 | 2.30 | 2.14 |
| `Gemini Carbon (High)` | 3.17 | 3.12 | 0/12 (0.0%) | 0/12 (0.0%) | 2/12 | 58.3% | 6.92 | 6.35 | 5.29 | — | 6.04 | 5.65 | 7.19 |
| `Gemini Neon (XHigh)` | 3.83 | 3.88 | 0/12 (0.0%) | 0/12 (0.0%) | 10/12 | 33.3% | 5.88 | 5.87 | 5.08 | — | 5.44 | 6.06 | 7.92 |

Even under vendor-equalization (`1:1`), `Astra 6.3` (`8.70` Interest, `2.50` Artificiality) and `Sol 6.2` (`8.68` Interest, `2.42` Artificiality) tied precisely at **`1.50`** mean rank while occupying both Top-2 slots on **12/12 ballots** (`24/24` possible Top-2 placements across the two models). Examining judge-by-writer matrices refutes self-vendor preference in this domain:

- **`Gemini Carbon (High)` as judge:** Ranked `Astra 6.3` at `1.25` (`9.20` Interest, `1.35` AI) and `Sol 6.2` at `1.75` (`8.68`, `1.55`), while grading its own generations at `3.00` (`6.65` Interest, `6.62` AI) and `Gemini Neon` at `4.00` (`5.55` Interest, `7.65` AI).
- **`Gemini Neon (XHigh)` as judge:** Ranked `Astra 6.3` at `1.25` (`9.10` Interest, `1.18` AI) and `Sol 6.2` at `1.75` (`8.53`, `1.62`), assigning `3.50` to `Carbon` (`4.97`, `7.20`) and `3.50` to itself (`5.03`, `7.12`).
- **`GPT-6 Luna` as judge:** Ranked `Sol 6.2` first at `1.25` (`8.75` Interest, `3.25` AI) and `Astra 6.3` second at `1.75` (`8.25`, `3.75` AI).

This establishes a clean empirical **multi-vendor role asymmetry**: Gemini Carbon and Gemini Neon performed poorly as primary episodic dramatists (`5.29` and `5.08` Dialogue & Subtext, `7.19` and `7.92` Artificiality) yet served as strict, unsparing blind critics capable of identifying synthetic prose even in their own sibling drafts (`6–0` discrimination in `W2-1` and unanimous Top-2 recognition of GPT-family prose in `W2-3`).

**4.4 `W2-4`: Falsification of Post-Hoc Sub-3.1s Reaction-Splitting**

Production heuristics in vertical microdrama often encourage fast shot turnover near 3 seconds per cut. `W2-4` tested whether a deterministic post-hoc splitting transform (`reaction_split_305s`)—inserting brief reaction cuts across four completed `9:16` episodes while preserving total runtime and dialogue—outperforms the unmodified scripts (`raw_365s`). Across the four episodes (`v1_pressing_hour`, `v2_grand_atrium`, `v3_night_line`, `v4_last_ferry`), raw scripts totaled `250` shots (`62.50` shots/episode, `983s` total runtime, `3.93s/shot` pooled / `3.94s` episode-mean). Reaction-splitting expanded them to `330` shots (`82.50` shots/episode, `987s` total runtime, **`2.99s/shot`**, `20.06` shots/minute), creating **`9–16` one-second shots per episode** (`v1`: 66->84 shots / 249->250s / 3.77->2.98s / 9 1s-shots; `v2`: 64->83 / 247->247s / 3.86->2.98s / 11 1s-shots; `v3`: 60->81 / 243->245s / 4.05->3.02s / 16 1s-shots; `v4`: 60->82 / 244->245s / 4.07->2.99s / 13 1s-shots).

Blind evaluation across `n=24` counterbalanced ballots (`48` reads) **decisively falsified** the reaction-splitting hypothesis (Table 5).

| Metric | Unsplit Baseline (`raw_365s`) | Reaction-Split (`reaction_split_305s`) | Delta |
| :--- | :---: | :---: | :---: |
| Head-to-Head Wins | **19 / 24 (79.2%)** | 5 / 24 (20.8%) | -58.4 pp |
| Visual Staging & Pacing (0–10) | **8.29** | 7.13 | **-1.16** |
| Dialogue & Subtext (0–10) | **8.33** | 7.92 | -0.41 |
| Clarity (0–10) | **8.50** | 8.28 | -0.22 |
| Heart & Stakes (0–10) | **8.70** | 8.30 | -0.40 |
| Overall Interest (0–10) | **8.26** | 7.83 | -0.43 |
| Artificiality (0–10, lower better) | **3.23** | 3.82 | +0.59 |

Every judge family rejected the split versions: `Gemini Carbon (High)` voted **7–1** for raw baselines, `GPT-6 Luna` voted **7–1**, and `Gemini Neon (XHigh)` voted **5–3**. Episode `v4_last_ferry` lost **0–6** unanimously under reaction-splitting. Rather than conveying brisk visual momentum, inserting disconnected one-second reaction cutaways shattered shot rhythm (`Visual Staging & Pacing` fell `-1.16`) and elevated perceived Artificiality (`+0.59`), proving that genuine pacing velocity cannot be retrofitted by carving completed dialogue scenes into synthetic micro-cuts.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 Empirical Failure Modes Observed in Wave-2**

1. **Echo-Chamber Trope Collapse in `Diet B`:** Naive cosine top-K retrieval frequently delivered structurally identical scenes from the same dramatic subgenre, yielding derivative dialogue and `66.7%` last-place finishes (`3.39` mean rank).
2. **Stage-A Microbehavior Bleed (`Diet D`):** Even when retrieved via contrastive MMR, injecting `human_microbehavior` camera/gesture tags into Stage-A writing prompts dropped Top-2 consistency from `72.2%` (`Diet C`) to `61.1%` and reintroduced `16.7%` last-place ranks because writers over-choreographed prose lines around physical tics.
3. **Model Collapse Under Uniform Packets (`W2-3`):** Providing identical high-grade `Arm C` retrieval context could not rescue weak primary dramatists: `Gemini Carbon` and `Gemini Neon` received `0/12` Top-2 votes and Artificiality ratings of `7.19–7.92` due to verbose subtext explanation and over-telegraphed arcs.
4. **Rhythmic Fragmentation (`W2-4`):** Post-hoc reaction splitting turned natural dramatic holds into choppy one-second inserts (`9–16` per episode), establishing a sharp distinction between organically paced short cuts and post-hoc fragmentation.

**5.2 Threats to Validity**

- **LLM Judges as Proxy Audience:** All 204 Wave-2 evaluations relied on three frontier LLM judge models (`Gemini Carbon High`, `Gemini Neon XHigh`, `GPT-6 Luna`) rather than a large-scale panel of paying human microdrama viewers. Although `W2-3` confirmed absence of self-vendor favoritism and counterbalancing eliminated position artifacts, LLM aesthetic preferences can diverge from human audience retention on rendered video-plus-audio.
- **Unrendered Script Domain:** Wave-2 evaluated dramatic and shooting scripts prior to Stage-B video/audio synthesis. Visual pacing judgments (`W2-4`) reflect how shot lists read spatially and temporally on paper rather than eye-tracking measurements on final rendered `9:16` MP4 deliverables.
- **Sample Size per Cell:** While total ballots reached `72` (`204` reads), individual experiment cells ranged from `12` (`W2-3`) to `24` (`W2-4`), making sub-experiment suite splits (`n=4` to `n=8` per suite) directional rather than statistically high-powered in isolation.

**5.3 Operator Affiliation and Reproducibility Disclosures**

This study was designed, executed, and analyzed within an operator-affiliated multi-studio AI media workspace (Genflick) using Story Desk v4.4 research pipelines (`spine_redteam_v44.py`, `retriever_v4.py`, and serialized evaluation scorecards under `v44_wave2_experiments`). No external funding or third-party vendor sponsorship influenced model selection or negative result reporting. Highlighted failures—specifically the `5–19` failure of `W2-4` reaction-splitting, the `3.39` rank collapse of `Diet B`, and the `0/12` Top-2 failure of two frontier models when placed in writer roles—are reported transparently alongside positive findings (`W2-1` and `W2-2`). Proprietary project scripts and series-bible artifacts remain internal to prevent training leakage and client data exposure; all aggregate scorecards, ballot distributions, and architectural algorithms are reported directly from logged JSON run data.

## 6. Conclusion

Wave-2 establishes four actionable design principles for retrieval-augmented episodic script generation across 34 controlled scripts and 204 counterbalanced blind evaluations:

1. **Harden structure before scene prose (`W2-1`):** A cross-family adversarial spine red-team gate raised Antagonist & Plot Plausibility by `+3.47` (`4.51 -> 7.98`) and won **17–1 (94.4%)**, demonstrating that structural logic flaws should be patched upstream rather than fixed via surface rewriting.
2. **Replace greedy top-K cosine RAG with banded contrastive cross-genre MMR (`W2-2`):** Naive top-K multimodal retrieval degraded quality below text-only generation (`3.39` vs `2.50` rank), whereas pairing `BAAI/bge-small-en-v1.5` recall, `Xenova/ms-marco-MiniLM-L-6-v2` ONNX reranking, and banded (`~0.47` cosine, `>=30%` cross-genre contrast) contrastive allocation ranked `#1` (`1.89`, `0/18` last, `8.48` Interest) while Stage-A isolation of `human_microbehavior` preserved prose fluency.
3. **Separate generator and critic families empirically (`W2-3`):** Under frozen `Arm C` packets, `Astra 6.3` and `Sol 6.2` tied at `1.50` vendor-equalized rank (`100%` Top-2), while `Gemini Carbon` and `Gemini Neon` exhibited zero self-vendor preference—scoring themselves poorly (`3.17` and `3.83` raw rank) while proving highly discriminating as adversarial evaluators.
4. **Reject post-hoc pacing heuristics (`W2-4`):** Mechanically carving vertical scenes into `2.99s/shot` sequences degraded Visual Staging & Pacing (`8.29 -> 7.13`) and lost **5–19**, confirming that shot cadence must emerge organically from dramatic intent rather than post-hoc cut targets.

## References

1. Carbonell, J., & Goldstein, J. (1998). The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries. *SIGIR '98*. https://doi.org/10.1145/290941.291025
2. Chen, M., Chu, Z., Wiseman, S., & Gimpel, K. (2022). SummScreen: A Dataset for Abstractive Screenplay Summarization. *Proceedings of ACL 2022*. https://aclanthology.org/2022.acl-long.589/
3. Cuconasu, F., Trappolini, G., Siciliano, F., Filice, S., Campagnano, C., Maarek, Y., Tonellotto, N., & Silvestri, F. (2024). The Power of Noise: Redefining Retrieval for RAG Systems. *SIGIR '24*. https://arxiv.org/abs/2401.14887
4. Nogueira, R., & Cho, K. (2019). Passage Re-ranking with BERT. *arXiv preprint*. https://arxiv.org/abs/1901.04085
5. Panickssery, A., Bowman, S. R., & Feng, S. (2024). LLM Evaluators Recognize and Favor Their Own Generations. *NeurIPS 2024*. https://arxiv.org/abs/2404.13076
6. Saxena, R., & Keller, F. (2024). MovieSum: An Abstractive Summarization Dataset for Movie Screenplays. *Findings of ACL 2024*. https://arxiv.org/abs/2408.06281
7. Xiao, S., Liu, Z., Zhang, P., & Muennighoff, N. (2023). C-Pack: Packaged Resources To Advance General Chinese Embedding. *arXiv preprint*. https://arxiv.org/abs/2309.07597
8. Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *NeurIPS 2023*. https://arxiv.org/abs/2306.05685
9. Pubroot Empirical Report (2026-168). Assessing a First-Principles Prompt Kernel Against Patch Rules in an Agentic Movie Workflow. https://pubroot.com/ai/prompt-engineering/assessing-a-first-principles-prompt-kernel-against-patch-rules-in-an-agentic-movie-workflow/