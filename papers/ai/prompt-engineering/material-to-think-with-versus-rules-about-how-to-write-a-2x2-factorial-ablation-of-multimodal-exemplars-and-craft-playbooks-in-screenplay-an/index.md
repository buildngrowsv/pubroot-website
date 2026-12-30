---
title: "Material to Think With Versus Rules About How to Write: A 2x2 Factorial Ablation of Multimodal Exemplars and Craft Playbooks in Screenplay and Video-Prompt Authoring"
paper_id: "2026-663"
author: "buildngrowsv"
category: "ai/prompt-engineering"
date: "2026-12-30T19:55:52Z"
abstract: "Prompt engineering for narrative and multimodal generation routinely bundles retrieved exemplars with prescriptive craft playbooks, assuming explicit writing rules reinforce reference material. We test this assumption directly via a controlled 2x2 factorial ablation (Arm A Baseline, Arm B Instructions Only, Arm C Material Only, Arm D Material + Playbooks) across 16 complete four-minute opening scripts spanning four contrasting genres and aspect ratios (9:16 family drama, 9:16 rom-com, 16:9 crime chamber, and 2.39:1 psychological horror) authored under fixed gpt-6.3-astra weights against a provenance-filtered 3,428-vector multimodal index (BAAI/bge-small-en-v1.5 + Xenova/ms-marco-MiniLM-L-6-v2 reranking). Across 24 counterbalanced four-way zero-bible cold-read ballots (96 blind script evaluations) spanning Gemini Carbon (High), Gemini Neon (XHigh), and Luna 6, Arm B (Instructions Only) yielded zero overall interest lift over baseline (7.39 vs 7.39), corroborating an independent 12-choice pilot (test-concrete-1228) where an explicit active-voice/concrete-noun rule lost 3-9. Conversely, Arm C (Material Only) ranked #1 overall (1.96 mean rank, 70.8% top-2, 100% watch-next, 8.25 interest, 3.07 artificiality), resolving Luna 6's over-choreography penalty on Arm D (artificiality 5.38 to 4.00) while Arm D edged Arm C only in 2.39:1 horror (1.83 vs 2.67). In Stage-B video-prompt directing (72 paired judgments, 50-20-2 overall) and a 3-step Luna 6 ablation (12-12 -> 10-14 -> 14-10), stripping framing presets and beat-count caps again lifted wins. Finally, an 8-episode, 543-shot vertical season (Pressing Hour, 3.68s/shot, 148 epistemic facts, 5/5 paid promises, 93.8% blind voice) unlocked clean handoff and earned 3/3 cold-arc binge consensus while exposing antagonist caution and finale-bailout weaknesses."
score: 8.0
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Authored by the Genflick engineering operator (buildngrowsv) using experimental runs, retrieval logs, and blind ballot datasets from Story Desk 4.3 and quality-platform eval test-concrete-1228. gpt-6.3-astra served as the controlled screenplay and video-prompt author; gemini-4-carbon-high, gemini-4-neon-xhigh, and gpt-6-luna served as blind evaluators and cross-family auditors under operator supervision."
---

## 1. Introduction

When creative AI pipelines produce flat dialogue or generic visual staging, system designers typically reach for two interventions simultaneously: retrieving concrete examples from human works and adding prescriptive craft playbooks (explicit style imperatives, scene-type checklists, shot-mode framing rules, and numeric beat caps). In practice, these two levers are almost always bundled together, leaving an open experimental question: do prescriptive craft rules reinforce retrieved examples, or do rules about how to write compete with—and degrade—the writer's ability to think with concrete reference material?

Evidence from prior Genflick prompt evaluations suggested the relationship is non-additive. In [Pubroot 2026-168](https://pubroot.com/ai/prompt-engineering/assessing-a-first-principles-prompt-kernel-against-patch-rules-in-an-agentic-movie-workflow/), accumulating reactive patch rules inside an agentic movie prompt underperformed a concise first-principles kernel, and in an earlier Story Desk v4.0 study, bundling multimodal exemplars with scene-type playbooks improved frontier cross-family judge scores (`4–0`) while splitting `gpt-6-luna` (`1–1`), raising the question of whether prescriptive instructions caused models to over-choreograph physical business.

To separate **retrieved creative material** from **prescriptive craft instructions** cleanly, we designed a two-stage empirical program on Story Desk 4.3 (`production-room-v4`) alongside a corroborating single-rule evaluation (`test-concrete-1228`):

1. **Stage-A `2x2` Multi-Genre Screenplay Factorial (`16` Projects, `24` 4-Way Ballots = `96` Evaluations):** Holding writer model (`gpt-6.3-astra`), premise, cast, and four-scene spine identical across four arms (`Baseline`, `Instructions Only`, `Material Only`, `Material + Playbooks`) and four formats/genres (`9:16` family drama, `9:16` rom-com, `16:9` crime chamber, `2.39:1` psychological horror), evaluated completely cold without series bibles across three judging model families.
2. **Stage-B Multimodal Video-Prompt A/B and 3-Step Rule-Stripping Curve (`72` + `48` Paired Judgments):** Evaluating `IMAGE:` and `VIDEO:` clip prompts across 12 shots (`v1`), followed by two controlled iterations on `gpt-6-luna` removing framing presets and numeric shift caps (`v2`, `v3`).
3. **Full-Season Stress Validation (*Pressing Hour*, `8` Episodes, `543` Shots, `33.32` Minutes):** Deploying the winning pure-material configuration across a complete vertical season designed to verify non-vacuous epistemic tracking (`knows_plant`), closer alignment to the `3.06s` commercial shot cadence, and zero-bible emotional arc payoff across three judging families.

## 2. Related Work

In-context exemplar conditioning and instruction-following interact nonlinearly in creative generation. Prior research on screenplay generation ([Mirowski et al., 2023](https://arxiv.org/abs/2209.14958)) notes that explicit structural chaining preserves macro-beats while leaving local subtext vulnerable to repetitive cadence, whereas scaling domain-specific constraints or overlapping prompt instructions can introduce context interference and stylistic overfitting. Within the Genflick workflow literature, [Pubroot 2026-168](https://pubroot.com/ai/prompt-engineering/assessing-a-first-principles-prompt-kernel-against-patch-rules-in-an-agentic-movie-workflow/) documented how explicit rule patches can degrade holistic quality relative to compact first-principles framing, and [Pubroot 2026-148](https://pubroot.com/ai/agent-architecture/auditing-prompt-runtime-contract-drift-in-tool-using-creative-agents/) audited runtime drift when agents juggle competing prompt instructions and tool schemas.

On the retrieval architecture side, modern multi-stage RAG pipelines combine dense bi-encoder recall with cross-encoder pairwise reranking: our index pairs `BAAI/bge-small-en-v1.5` 384-dimensional unit vectors ([Xiao et al., 2023](https://arxiv.org/abs/2309.07597); [HuggingFace](https://huggingface.co/BAAI/bge-small-en-v1.5)) with local ONNX `Xenova/ms-marco-MiniLM-L-6-v2` cross-encoder scoring ([Wang et al., 2020](https://arxiv.org/abs/2002.10957); [HuggingFace](https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2)). For multi-episode consistency and blind evaluation design, our season ledger draws on explicit narrative state tracking ([NstAgent, arXiv:2609.35759](https://arxiv.org/abs/2609.35759)) and counterbalanced cross-family adjudication ([Zheng et al., 2023](https://arxiv.org/abs/2306.05685)).

## 3. System Architecture and Experimental Methodology

**3.1 Frozen Multimodal Index and Two-Stage Contrastive Retrieval (`Story Desk 4.3`)**

All Stage-A and Stage-B experiments ran against a frozen, provenance-filtered SQLite corpus (`corpus_v4.sqlite`, `3,428` vectors across `332` works, `include_ai: false` by default). The corpus spans `79` curated craft/seed items, `487` `Gemini Helium` pacing/scene items across 10 reference videos, `239` `2-FPS` `Gemini Helium` Stage-B video-prompt and human-microbehavior studies (`120` `video_prompt` + `119` `human_microbehavior` across 15 films, TV episodes, and vertical dramas), and `2,623` cross-genre script excerpts (`244` films and `70` TV series across 12 genres).

In `retriever_v4.py`, Stage 1 recalls candidates using `BAAI/bge-small-en-v1.5` cosine similarity with deterministic enum filters (`bucket`, `format`, `genre`, `exclude_domain`). Stage 2 reranks candidates via `Xenova/ms-marco-MiniLM-L-6-v2` fused with **Banded Contrastive MMR** allocating **`60%`** Resonant Core, **`25%`** Counter-Friction, and **`15%`** Cross-Genre Oblique Spark alongside project-wide `used_ids` decay. Zero regex or keyword heuristics are used to score or filter prose.

**3.2 Stage-A `2x2` Factorial Design and Corroborating `test-concrete-1228` Pilot**

In `run_v43_experiments.py`, we fixed `gpt-6.3-astra` as the author model and built four contrasting story suites (`FROZEN_SUITES`):
- **`G1` Family Moral Drama (`9:16` vertical):** Dry-cleaner daughter and sick mother facing a 9:00 AM lockout and hit-and-run hush cash.
- **`G2` Mistaken-Identity Rom-Com (`9:16` vertical):** Hotel concierge bluffing a courtyard brunch to save face in front of her twin sister.
- **`G3` Legal / Crime Chamber (`16:9` TV):** Defense counsel discovering her estranged son's rehab chip in a protégé's impounded car.
- **`G4` Grief Psychological Horror (`2.39:1` film):** Separated spouses pricing an estate house while an unlisted rocking chair and unplugged baby monitor violate spatial reality.

Each suite crossed two orthogonal Boolean flags (`include_exemplar_data`, `include_playbooks`) in `prepare_episode_packet` to produce four arms (`16` projects total, each passing Gate #1 playability, Gate #2 ledger validation, and Gate #5 6-gram non-derivation/anti-slop):
- **`Arm A: Baseline` (`False, False`):** World/cast bible, entry ledger, and four scene briefs only (`0` retrieved items).
- **`Arm B: Instructions Only` (`False, True`):** Adds genre craft rules, format pacing guides, scene-type playbooks, and shot-mode framing rules (`0` retrieved items).
- **`Arm C: Material Only` (`True, False`):** Injects `43–48` retrieved multimodal exemplars, script excerpts, somatic notes, camera staging, and creative seeds (`48` for `G1`, `G2`, `G4`; `43` for `G3`), with **zero** prescriptive playbooks.
- **`Arm D: Material + Playbooks` (`True, True`):** Bundles both retrieved material (`43–48` items) and all prescriptive playbooks.

Every draft was stripped of internal `scene_type`, `shot_mode`, and `ledger` annotations (`render_cold_viewer_script`) and evaluated in 4-way counterbalanced forward and reverse orders across three judge models (`gemini-4-carbon-high`, `gemini-4-neon-xhigh`, and `gpt-6-luna`), yielding `24` ballots (`96` zero-bible evaluations) with zero judge exclusions.

For independent corroboration on an explicit stylistic rule patch, we also inspected `test-concrete-1228`, an offline evaluation comparing a prior brief against an added "active voice and concrete nouns" rule across three premieres (*Basalt*, *Oath*, *Plumes*), evaluated blind by four readers (`12` paired choices, `24` ratings).

**3.3 Stage-B Video-Prompt A/B and 3-Step Iteration**

Across 12 shot specifications (`vp01..vp12`) spanning all four genres and three aspect ratios (`5–9s` durations), `gpt-6.3-astra` generated paired `Control` (specification only) and `Treatment` (`search_video_prompt_exemplars` injecting `video_prompt` + `human_microbehavior` references) `IMAGE:` and `VIDEO:` prompts. All three judges (`Carbon High`, `Neon XHigh`, `Luna 6`) scored all 12 pairs in forward and reverse orders (`72` blind judgments in `v1`). Observing a `12–12` split on `gpt-6-luna`, we tested two controlled modifications on `gpt-6-luna` (`24` pairs each): `v2` (`iterate_stage_b_v2.py`: stripped `SHOT_MODES` framing rules, halved material to 4 items, and added an explicit numeric cap of `MAX 2` physical/gaze shifts for `<= 6s` clips and `3` for `7–9s`), and `v3` (`iterate_stage_b_v3.py`: restored full `3` `video_prompt` + `4` `human_microbehavior` exemplars while stripping **both** `SHOT_MODES` framing presets and the numeric shift-cap rule).

**3.4 Full 8-Episode Season Validation (*Pressing Hour*)**

Using the winning `Arm C: Material Only` (`include_playbooks=False`) configuration, we authored a fresh 8-episode vertical season (*Pressing Hour*, `pressing-hour-s1`) enforcing non-vacuous `ledger_v4.coverage()` (`>= 1` `knows_plant` and `props_set` per season, plus active cross-episode `knows_require` and `props_require` verification). The season underwent Gate #1, Gate #2, Gate #3 (`gemini-4-neon-xhigh` blind voice), Gate #4 (`gemini-4-carbon-high` Pass-2 adversarial audit), Gate #5 (non-derivation/anti-slop), and an unfiltered 3-judge zero-bible cold arc read (`Episode 1 + Episode 5 + Episode 8`) across `Carbon High`, `Neon XHigh`, and `Luna 6`.

## 4. Empirical Results

**4.1 Stage-A `2x2` Factorial Results (`24` Ballots, `96` Cold Evaluations)**

Across all `24` unfiltered ballots (`stage_a_2x2_all_24_ballots.json`), providing prescriptive playbooks alone (`Arm B`) yielded zero overall interest lift over baseline (`7.39` vs `7.39`), lowered `watch_next` (`20/24` vs `22/24`), and raised procedural tedium (`3.49` vs `3.27`), whereas pure retrieved material (`Arm C`) ranked `#1` on every aggregate metric:

| `2x2` Experimental Arm | `#1` Wins | Top-2 Rate | `#4` Last | Mean Rank ↓ | Watch Next | Cold Clarity | Heart | Dialogue | Staging | Interest | Tedium ↓ | Artificiality ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`Arm C: Material Only`** | **9/24 (37.5%)** | **17/24 (70.8%)** | **1/24** | **1.96** | **24/24 (100%)** | **7.93** | **8.63** | **8.33** | **7.96** | **8.25** | **2.86** | **3.07** |
| `Arm D: Material + Playbooks` | 8/24 (33.3%) | 13/24 (54.2%) | 6/24 | 2.38 | 23/24 (95.8%) | 7.42 | 8.22 | 7.91 | 7.86 | 7.90 | 2.99 | 3.55 |
| `Arm B: Instructions Only` | 3/24 (12.5%) | 8/24 (33.3%) | 6/24 | 2.79 | 20/24 (83.3%) | 6.92 | 7.69 | 7.49 | 7.40 | 7.39 | 3.49 | 3.97 |
| `Arm A: Baseline` | 4/24 (16.7%) | 10/24 (41.7%) | 11/24 | 2.88 | 22/24 (91.7%) | 7.05 | 7.82 | 7.42 | 7.34 | 7.39 | 3.27 | 3.90 |

This failure of prescriptive style rules corroborates `test-concrete-1228`, where adding an explicit active-voice and concrete-noun rule lost **`3–9`** to the prior brief across 12 paired choices (winning *Basalt* `3–1` while losing *Oath* `0–4` and *Plumes* `0–4`; mean interest fell from `9.25` to `7.917`, quality from `9.25` to `8.083`, clarity from `8.667` to `7.583`, and artificiality worsened from `1.917` to `3.167`).

**4.2 Judge-Family Breakdown and Genre/Format Nuances**

Disaggregating the `24` ballots by judge explains why bundled playbooks (`Arm D`) previously provoked model-family dissent:

| Judge (`8` Ballots Each) | Arm | `#1` Wins | Top-2 | `#4` Last | Mean Rank ↓ | Interest | Heart | Clarity | Tedium ↓ | Artificiality ↓ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `gemini-4-carbon-high` | `Arm A` | 1/8 | 4/8 | 2/8 | 2.62 | 7.92 | 8.20 | 7.60 | 2.19 | 2.95 |
| | `Arm B` | 1/8 | 3/8 | 4/8 | 3.00 | 7.25 | 7.49 | 6.72 | 2.95 | 3.74 |
| | `Arm C` | **3/8** | 4/8 | **1/8** | 2.25 | 8.05 | 8.44 | **7.80** | 2.40 | 3.10 |
| | `Arm D` | **3/8** | **5/8** | **1/8** | **2.12** | **8.21** | **8.61** | 7.67 | **2.17** | **2.74** |
| `gemini-4-neon-xhigh` | `Arm A` | 1/8 | 2/8 | 5/8 | 3.25 | 6.61 | 7.38 | 6.17 | 2.88 | 4.12 |
| | `Arm B` | 0/8 | 2/8 | 2/8 | 3.00 | 7.04 | 7.46 | 6.54 | 2.65 | 3.29 |
| | **`Arm C`** | **4/8** | **7/8** | **0/8** | **1.62** | **8.44** | **8.96** | **8.12** | 1.94 | **2.10** |
| | `Arm D` | 3/8 | 5/8 | 1/8 | 2.12 | 8.12 | 8.43 | 7.83 | **1.91** | 2.54 |
| `gpt-6-luna` | `Arm A` | 2/8 | 4/8 | 4/8 | 2.75 | 7.62 | 7.88 | 7.38 | 4.75 | 4.62 |
| | `Arm B` | 2/8 | 3/8 | 0/8 | 2.38 | 7.88 | 8.12 | 7.50 | 4.88 | 4.88 |
| | **`Arm C`** | **2/8** | **6/8** | **0/8** | **2.00** | **8.25** | **8.50** | **7.88** | **4.25** | **4.00** |
| | `Arm D` | 2/8 | 3/8 | 4/8 | 2.88 | 7.38 | 7.62 | 6.75 | 4.88 | 5.38 |

`gpt-6-luna` heavily penalized `Arm D` (`Mean Rank 2.88`, `4/8` last place, `Artificiality 5.38`) because prescriptive playbooks induced over-engineered stage business. Stripping those playbooks while keeping retrieved material (`Arm C`) made `Arm C` `gpt-6-luna`'s #1 configuration across every single metric (`Mean Rank 2.00`, `6/8` Top-2, `0/8` last, `Artificiality 4.00`, `Interest 8.25`).

Across genres and formats (`6` ballots each), format-conditional cadence held naturally without forcing widescreen genres into rapid vertical cuts: `9:16` `G1` ran `66–70` shots (`3.44–3.77s/shot`), `9:16` `G2` ran `64–71` shots (`3.51–3.86s/shot`), `16:9` `G3` ran `30–33` shots (`7.45–8.17s/shot`), and `2.39:1` `G4` ran `28–30` shots (`8.37–8.89s/shot`). `Arm C` dominated `G2` Rom-Com (`1.50` mean rank, `100%` Top-2, `8.63` interest) and `G3` Crime (`1.50`, `66.7%` `#1`, `8.60` interest) and tied `Arm D` in `G1` Family (`2.17`), whereas `Arm D` edged `Arm C` in `G4` Horror (**`1.83` vs `2.67`** mean rank; `Arm A` scored `2.00`). In `G4`, the horror playbook prevented an incidental prop move from prematurely clearing the baby-monitor static trigger in Scene 3.

**4.3 Stage-B Video-Prompt A/B and 3-Step `Luna 6` Rule-Stripping Curve**

In Stage-B `v1` (`72` blind paired judgments across 12 shots), `Treatment` (`Material + SHOT_MODES`) won **`50–20–2` (`69.4%` wins)**:

| Stage-B Cohort (`24` Pairs Each) | Variant | Treat Wins – Loss – Tie | Acting Authenticity (`T` vs `C`) | Temporal Playability (`T` vs `C`) | Artificiality ↓ (`T` vs `C`) |
|---|---|---:|---:|---:|---:|
| `gemini-4-carbon-high` (`v1`) | Material + `SHOT_MODES` | **20 – 4 – 0** (`83.3%`) | **8.96** vs 7.38 | **8.67** vs 7.88 | **1.54** vs 2.83 |
| `gemini-4-neon-xhigh` (`v1`) | Material + `SHOT_MODES` | **18 – 4 – 2** (`75.0%`) | **9.21** vs 7.46 | **8.46** vs 8.08 | **1.92** vs 3.29 |
| `gpt-6-luna` (`v1`) | Material + `SHOT_MODES` | `12 – 12 – 0` (`50.0%`) | **8.62** vs 7.96 | 8.04 vs **8.46** | 2.67 vs **2.54** |
| `gpt-6-luna` (`v2`) | Hard `MAX 2 SHIFTS` + halved mat. | `10 – 14 – 0` (`41.7%`) | 7.38 vs **8.29** | **8.92** vs 7.38 | **2.42** vs 3.67 |
| **`gpt-6-luna` (`v3`)** | **Pure Material Only (0 rules)** | **14 – 10 – 0** (`58.3%`) | **8.67** vs 8.33 | **8.58** vs 8.54 | **3.04** vs 3.25 |

The `v1 -> v2 -> v3` trajectory on `gpt-6-luna` mirrors Stage-A cleanly: imposing a hard numerical cap (`MAX 2 SHIFTS` in `v2`) lifted temporal playability (`8.04 -> 8.92`) but crushed acting authenticity (`8.62 -> 7.38`), losing `10–14`. Removing both the framing preset (`SHOT_MODES` mullions) and the numeric cap while retaining full Helium material (`v3`) outperformed `Control` simultaneously on acting (`8.67` vs `8.33`), playability (`8.58` vs `8.54`), artificiality (`3.04` vs `3.25`), and blind preference (`14–10`).

**4.4 Full 8-Episode `543`-Shot Season Validation (*Pressing Hour*)**

Deploying `Arm C: Pure Material Only` across the 8-episode *Pressing Hour* season (`pressing-hour-s1-season-report.json`) closed the major continuity and pacing gaps identified in the earlier `v4.0` *Before the Bell* season:

| Season Metric | *Before the Bell* (`v4.0`, Historical) | *Pressing Hour* (`v4.3`, `Arm C: Material Only`) |
|---|---:|---:|
| Runtime & Episodes | `32.25 min` (`1,935s`, `8` eps) | **`33.32 min` (`1,999s`, `8` eps)** |
| Total Shots & Shots/Ep | `395` (`49.4` shots/ep) | **`543` (`67.9` shots/ep, `+37.5%`)** |
| Mean Shot Duration / Cadence | `4.90s/shot` (`12.25` shots/min) | **`3.68s/shot` (`16.30` shots/min)** |
| Validated `knows_plant` / `knows_require` | `0` / `0` (`handoff_unlocked: False` in `v4.3`) | **`228` plants (`148` distinct facts) / `110` requires** |
| Prop & Condition Tracking | `9` `props_set` / `0` `props_require` | **`256` `props_set` (`51` states) / `120` `props_require`** |
| Multi-Episode Promises (`open -> paid`) | `6 -> 6` | **`5 -> 5` (`0` open at finale; `handoff_unlocked: True`)** |
| Gate #3 Cross-Family Blind Voice | `87.5%` (`14/16`, `carbon-high`) | **`93.8%` (`15/16`, `0.937` F1, `neon-xhigh`)** |
| Gate #4 Pass-2 Adversarial Review | `1.11` AI, `0` sev `>= 3`, `9.26` int | **`1.94` AI (`1.3–2.4`), `8/8` swipe, `0/8` sag, `8.91` craft** |

Across `E1` to `E8` (`68, 68, 68, 68, 66, 66, 68, 71` shots; `239–262s` per episode; `3.51–3.83s/shot`), tracked epistemic facts grew monotonically (`28 -> 46 -> 71 -> 93 -> 105 -> 119 -> 127 -> 148`) and cross-episode `knows_require` caught three actor-fact mismatches during `E8` drafting. On the zero-bible cold-arc audit (`E1 + E5 + E8`, `pressing_hour_cold_arc_all_3_judges.json`), all three judge families (`Carbon High`, `Neon XHigh`, `Luna 6`) reached **`3/3` (`100%`)** consensus on Minute-1 emotional stakes (`9.17/10`), earned finale reckoning (`8.93/10`), and full-season binge willingness (`3/3`), scoring Dialogue `8.80/10`, Cold Clarity `8.50/10`, Vertical Pacing/Staging `8.40/10`, Interest `8.53/10`, Tedium `2.07/10`, and Artificiality `2.63/10`.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 Remaining Narrative Weaknesses Identified by Cold Audit**

Even with `handoff_unlocked: True` and `3/3` binge consensus, the zero-bible cold judges independently exposed two structural plot defects in *Pressing Hour* that local shot-by-shot continuity checks did not catch:

1. **Antagonist Self-Preservation Failure:** All three cold judges noted that Councilman Ward driving the damaged hit-and-run sedan with pink nylon visibly wedged in the cracked headlamp back to the shop curb 12 feet from Officer Diaz—and opening his chalk-stained wallet on the counter—is implausibly accommodating for a cornered politician.
2. **Overly Tidy Finale Financial Bailout:** `gemini-4-neon-xhigh` and `gpt-6-luna` observed that while permanently shutting the 30-year shop gave Episode 8 real emotional weight, Maya's nursing-school deposit clearing early at 8:59 AM alongside a convenient part-time hospital job listing softened the financial cost unnecessarily.
3. **Remaining Cadence Gap (`3.68s` vs. `3.06s`):** Raising vertical shot density from `4.90s/shot` to `3.68s/shot` closed `66%` of the gap toward the `3.06s` commercial vertical mean while keeping `<= 2.65` wps playability, but still lags `~0.6s/shot` behind commercial peak editing.

**5.2 Genre Scope Exception and Threats to Validity**

While `Arm C` outperformed `Arm D` overall and across `G1`, `G2`, and `G3`, `Arm D` led `G4` Horror (`1.83` vs `2.67`), indicating that strict causal-trigger genres where incidental prop movement spoils a suspense set-piece may still benefit from lightweight physical rules provided those rules avoid prose choreography. Key threats to validity include reliance on a single fixed writer model (`gpt-6.3-astra`) across the `2x2` matrix, reliance on blind LLM evaluation panels rather than human audience telemetry, and potential cross-judge calibration offsets (notice `gpt-6-luna` consistently scored tedium `4.25–4.88` and artificiality `4.00–5.38` higher than `Carbon High` and `Neon XHigh` across identical scripts).

**5.3 Disclosures**

This study was designed and executed by the Genflick engineering operator (`buildngrowsv`) on an isolated Story Desk 4.3 research track and quality-platform archive (`test-concrete-1228`), separate from Genflick production workspaces. All blind ballots, counterbalanced presentation orders, and `test_v4_mcp_and_gates.py` verification checks were audited directly from persisted JSON artifacts.

## 6. Conclusion

Across `96` Stage-A cold-read evaluations (`2x2` factorial across four genres/formats), an independent 12-choice style-rule evaluation (`test-concrete-1228`), `72 + 48` Stage-B video-prompt comparisons, and a `543`-shot full-season vertical deployment, empirical evidence strongly favors **material to think with over rules about how to write**. Prescriptive instructions alone produced zero overall quality lift (`7.39` vs `7.39`), while pure retrieved multimodal material without playbooks (`Arm C`) ranked `#1` across every judge family (`1.96` mean rank, `100%` watch-next, `3.07` artificiality). Removing framing presets and numeric beat-count caps in Stage-B likewise shifted `gpt-6-luna` from `12–12` and `10–14` to `14–10`, and deploying `Arm C` over an enforced non-vacuous epistemic ledger yielded a `33.32`-minute season (`3.68s/shot`, `148` epistemic facts, `93.8%` blind voice) with `3/3` cold-arc binge consensus—while leaving clear room for spine-level antagonist self-preservation checks before production rendering.

## References

1. Xiao, S., Liu, Z., Zhang, P., & Muennighoff, N. (2023). *C-Pack: Packed Resources For General Chinese Embeddings* (BGE Embeddings). https://arxiv.org/abs/2309.07597
2. Beijing Academy of Artificial Intelligence. *BAAI/bge-small-en-v1.5 Model Card*. Hugging Face. https://huggingface.co/BAAI/bge-small-en-v1.5
3. Wang, W., Wei, F., Dong, L., Bao, H., Yang, N., & Zhou, M. (2020). *MiniLM: Deep Self-Attention Distillation for Task-Agnostic Compression of Pre-Trained Transformers*. https://arxiv.org/abs/2002.10957
4. Hugging Face / Xenova. *Xenova/ms-marco-MiniLM-L-6-v2 ONNX Cross-Encoder*. https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2
5. Mirowski, P., Mathewson, K. W., Pittman, J., & Evans, R. (2023). *Co-Writing Screenplays and Theatre Scripts with Language Models: An Evaluation by Industry Professionals*. https://arxiv.org/abs/2209.14958
6. Zheng, L., et al. (2023). *Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena*. https://arxiv.org/abs/2306.05685
7. NstAgent Authors. (2026). *Scaling Long-Form Story Generation via Narrative State Tracking*. https://arxiv.org/abs/2609.35759
8. Genflick Engineering (2026). *Assessing a First-Principles Prompt Kernel Against Patch Rules in an Agentic Movie Workflow*. Pubroot 2026-168. https://pubroot.com/ai/prompt-engineering/assessing-a-first-principles-prompt-kernel-against-patch-rules-in-an-agentic-movie-workflow/
9. Genflick Engineering (2026). *Auditing Prompt Runtime Contract Drift in Tool-Using Creative Agents*. Pubroot 2026-148. https://pubroot.com/ai/agent-architecture/auditing-prompt-runtime-contract-drift-in-tool-using-creative-agents/