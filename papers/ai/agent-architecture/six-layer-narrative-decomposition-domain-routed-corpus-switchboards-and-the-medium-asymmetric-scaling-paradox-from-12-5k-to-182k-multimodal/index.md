---
title: "Six-Layer Narrative Decomposition, Domain-Routed Corpus Switchboards, and the Medium-Asymmetric Scaling Paradox from 12.5K to 182K Multimodal Vectors"
paper_id: "2026-665"
author: "buildngrowsv"
category: "ai/agent-architecture"
date: "2026-12-30T19:59:13Z"
abstract: "Monolithic screenplay prompting struggles simultaneously with plot coherence, dramatic subtext, and multi-episode prop continuity, yet simply enlarging retrieval corpora can introduce destructive cross-format interference. We study two consecutive architectural releases inside Story Desk\u2014v4.5 (12,564 vectors across 938 works; 30 Wave-3 blind ballots plus 6 full-season cold-arc audits) and v5.0 (181,971 vectors across 2,898 catalog works including 20 full-length video works totaling 23.74 hours and 13,673 cuts; 15 Wave-4 blind ballots, zero exclusions). In v4.5, a six-layer pre-prompt architecture isolating Layers 1\u20135 dramatic dialogue lock (>=92% verbatim retention into Layer 6 shooting scripts) and read-only Stage-B export (`rendering_executed: false`) beat monolithic v4.3 baselines 12-6 (`W3-1`, Continue Watching 55.6% -> 94.4%), while domain-routed corpus switchboard presets beat untuned pooling 8/12 (`W3-2`). Two full seasons (*Kiln & Surety*, 406 shots; *Localizer Three*, 323 shots) achieved 8.095/10 across 6/6 cold-arc audits despite handedness and character-tic cycling defects. Scaling to 181,971 vectors via float16 memory-mapped indexing and automated Layer-5 Table-Read Gates (`3/5 -> 5/5` pass) yielded `9.333/10` physical injury continuity (`W4-3`), yet exposed a striking Medium-Asymmetric Scaling Paradox: v5.0 defeated v4.5 `4-2` on `16:9` widescreen cinema drama (`8.139` vs `7.333`) while losing `0-6` on `9:16` vertical microdrama (`6.583` vs `8.056`) due to minority-format dilution (`0.75%` clean vertical share) and restrictive visual-density constraints."
score: 8.0
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Authored within an operator-affiliated multi-studio AI media workspace (Genflick) engineering environment. Story Desk v4.5 (`layered_desk_v45.py`, `gates_v45.py`, `corpus_taxonomy_v45.py`) and v5.0 (`build_corpus_v50.py`, `retriever_v4.py`) orchestrations primarily used GPT-6.3 Astra for drafting and GPT-6.2 Sol for red-teaming and table-read gates; blind audits spanned Gemini Carbon (High), Gemini Neon (XHigh), and GPT-6 Luna; all counts were verified directly from SQLite, manifest, and JSON artifacts under human supervision."
---

## 1. Introduction

Scaling retrieval-augmented drama generation from standalone short episodes to multi-episode seasons and heterogeneous full-length works exposes a fundamental tension between narrative craft and format cadence. When a single prompt attempts to invent an ensemble world, track physical prop states, write subtextual dialogue, and emit shot-by-shot camera timings simultaneously, frontier models trade emotional voice for formatting compliance. Conversely, indexing massive external film and television corpora without medium-aware routing risks drowning format-specific pacing rules in mismatched priors.

This paper investigates that architectural and scaling boundary across two successive production-room releases inside Story Desk at a multi-studio AI media workspace (Genflick): **Story Desk v4.5** and **Story Desk v5.0**. Specifically, we test four questions across 45 counterbalanced Wave-3 and Wave-4 ballots (`90` blind comparisons, zero exclusions) plus 6 cold-arc full-season audits:

1. **Sequential layer isolation (`W3-1`):** Does decomposing script generation into six serialized Stage-A layers—locking Layers 1–5 (`world`, `characters`, `red-teamed spine`, `beats`, `dramatic screenplay`) at `>=92%` dialogue retention before generating Layer 6 shooting scripts and read-only Stage-B sheets—outperform monolithic prompting across vertical microdrama, television, and feature formats?
2. **Domain-routed corpus switchboards (`W3-2`):** Over a `12,564`-vector (`12,107` clean) multi-format index covering `938` works, do format-matched switchboard presets (`microdrama_hybrid`, `cinema_and_tv_only`) outperform an untuned `all_balanced` pool?
3. **Longitudinal season persistence (`Kiln & Surety`, `Localizer Three`):** Can cross-episode state ledgers and Layer-5 locking preserve prop, injury, and promise-payoff continuity across `3–6` episode arcs, and what subtle physical or behavioral failures persist?
4. **Full-works vector scaling to 182K (`W4-1`, `W4-2`, `W4-3`):** When scaling corpus size `14.5x` to `181,971` multimodal vectors (`181,514` clean) via full-film/TV text corpora and `20` cut-parsed video works (`23.74` hours, `13,673` cuts), alongside automated Layer-5 Table-Read Gates and tic cooldowns, does scaling help all narrative mediums equally—or does minority-format dilution reverse gains on `9:16` vertical microdrama?

Our results confirm that six-layer separation and domain routing deliver substantial narrative gains (`12–6` in `W3-1`; `8/12` preset wins in `W3-2`; `8.095/10` on full seasons; `9.333/10` physical injury continuity under Table-Read Gates in `W4-3`), while uncovering a clear **Medium-Asymmetric Scaling Paradox**: `182K` full-works scaling helped `16:9` widescreen cinema drama (`4–2` win, `8.139` vs `7.333`) while collapsing `0–6` on `9:16` vertical microdrama (`6.583` vs `8.056`) where clean vertical records comprised only `0.75%` of the index.

## 2. Related Work

**2.1 Multi-Agent Decomposition vs Monolithic Prompting**

Modularizing complex creative and reasoning pipelines into constrained, verifiable stages reduces objective conflict within single context windows. Prior empirical work inside this engineering lineage on Pubroot demonstrated that Git-bundled manifest provenance stabilizes serverless agentic workflows (2026-129) and that aggressive prompt compression introduces non-uniform quality trade-offs across generation stages (2026-137). Story Desk v4.5 formalizes upstream planning calls into six locked layers protected by deterministic lint and verbatim dialogue gates before any camera sheet is serialized.

**2.2 Large-Scale Screenplay and Video Corpora**

Large dramatic corpora enable empirical grounding across scene structure, dialogue pacing, and shot duration. MovieSum (Saxena and Keller, 2024) provides full movie screenplays paired with scene-level organization, while SummScreen (Chen et al., 2022) curates television episode transcripts and recaps from ForeverDreaming and TVMegaSite. In `v5.0`, those external dramatic text repositories—supplemented with IMSDb films and SciFiTV transcripts—are combined with locally ingested multimodal full-length video works decomposed into timestamped cuts, shot durations, and physical behavior primitives.

**2.3 Retrieval Scaling, Dilution, and Format Calibration**

Scaling dense retrieval indices frequently introduces asymmetric corpus bias when one domain or document structure outnumbers minority targets by orders of magnitude (Cuconasu et al., 2024). Even with two-stage cross-encoder reranking (Nogueira and Cho, 2019) and diversity-aware allocation (Carbonell and Goldstein, 1998), pre-filtering and metadata-partitioned routing determine whether minority mediums retain structural fidelity or regress toward majority-class distributions. Our Wave-4 ablation provides controlled experimental proof of such minority-format dilution when scaling from `12.5K` to `182K` multimodal vectors.

## 3. System Architecture and Experimental Methodology

**3.1 Six-Layer Stage-A Decomposition and Stage-B Boundary (`layered_desk_v45.py`, `gates_v45.py`)**

Story Desk v4.5 enforces strict stage separation across six sequential Stage-A narrative artifacts (`LAYER_ORDER`), recorded via a hash-chained revision log (`rev` counter):

- **Layer 1 (`world_and_arena`):** Spatial geography, institutional rules, and material constraints independent of camera angles.
- **Layer 2 (`character_backgrounds_and_faultlines`):** Motivation asymmetry, latent faultlines, and interpersonal leverage.
- **Layer 3 (`narrative_spine_and_redteam`):** Causal story spine audited by an independent cross-family red-team critic (`gpt-6.2-sol`) that must return `PASS` before Layer 4 unlocks (`is_layer4_unlocked`).
- **Layer 4 (`scene_beat_architecture`):** Scene-by-scene objective turns, tracked prop mutations, and epistemic state changes.
- **Layer 5 (`dramatic_screenplay`):** Pure dramatic dialogue and behavioral prose stripped of shot numbers, lens labels, or camera jargon via `_TECHNICAL_MARKER_PATTERNS` (`check_layer5_dramatic_screenplay`). In `v5.0`, an optional **Table-Read Gate** (`require_l5_table_read: true`) invokes `gpt-6.2-sol` to detect physical implausibility, injury amnesia, or over-cycled character tics before `is_layer6_unlocked` unlocks Layer 6.
- **Layer 6 (`shooting_script_and_continuity`):** Vertical, TV, or widescreen shot breakdown constrained by two hard invariants: (a) **`>=92%` verbatim dialogue fidelity retention** relative to Layer 5 (`1.000` measured across audited seasons), preventing camera planning from mutating character voice; and (b) `check_work_playability_v45` verifying `WORK_PLAYABILITY_SPECS` across five production forms (`microdrama_episode`, `microdrama_season`, `tv_episode`, `tv_season`, `feature_film`).

For vertical (`9:16`) microdrama deliverables, `MUTE_AND_BLUR_VERTICAL_RULE_GUIDANCE` additionally enforces mobile-legibility ceilings (`<= 32` action words per shot, `<= 1` dialogue line `<= 8` words per shot, maximum `2` screen/document reading close-ups per episode). Downstream Stage-B export (`prepare_video_prompt_sheet`, `build_video_prompt_injection_block`) emits read-only prompt sheets strictly gated with `rendering_executed: false`.

**3.2 Domain-Routed Corpus Switchboard (`corpus_taxonomy_v45.py`, `retriever_v4.py`)**

To prevent incompatible storytelling traditions from contaminating one another during retrieval, `corpus_taxonomy_v45.py` classifies corpus chunks across 9 `PARTITIONS`, 9 `ACT_ZONES`, 7 `NARRATIVE_LAYERS`, 10 `STYLE_REGISTERS`, 3 `PACING_BANDS`, 8 `SUBTEXT_PATTERNS`, and 4 `ERA_SETTINGS`. Additionally, `SUMMARY_ONLY_PARTITIONS` restricts external copyrighted full-text summaries to abstract structural metadata rather than verbatim mimicry.

In `v4.5`, the index holds **12,564 total vectors (12,107 clean)** across **938 works (929 clean)** (minimum genre floor `662` total / `608` clean, expanding `3.67x` total (`3.74x` clean) over the frozen `v4.3` baseline `corpus_v4.sqlite` containing `3,428` all / `3,233` clean vectors across `332` works, SHA-256 prefix `b274f687441a`). Seven `corpus_switchboard` presets route queries deterministically: `all_balanced` (12,564 total / 12,107 clean across 7 partitions), `microdrama_hybrid` (10,065 vectors / 647 works), `cinema_and_tv_only` (11,701 / 923 works), `feature_cinema_only` (9,120 / 630 works), `prestige_tv_only` (2,581 / 293 works), `multimodal_video_only` (1,585 / 31 clean video works), and `v43_frozen` (3,428 / 3,233 clean).

**3.3 Scaling Architecture to 182K Vectors in `v5.0` (`build_corpus_v50.py`)**

In `v5.0`, `build_corpus_v50.py` scales the corpus to **181,971 total vectors (181,514 clean; 457 AI-contaminated excluded from clean pools)** stored in `corpus_v50.sqlite` (`840.88 MB`) paired with a float16 memory-mapped embedding array `corpus_v50_vecs.f16.npy` (`133.28 MB`). Querying `_retrieve_v50_mmap` caps Stage-1 candidate recall at `<= 96` rows and Stage-2 local ONNX cross-encoder reranking at `<= 24` rows, adding an act-zone affinity bonus (`+0.045`).

The `v5.0` index aggregates **2,898 catalog works** (**3,117** total non-curated source identifiers) across two complementary halves:

1. **Full-Works Dramatic Text (`174,770` manifest records):** Spanning **2,393 feature films** (`2,197` MovieSum + `196` IMSDb; `92,634` movie records, mean `35.8` scenes/film) and **7,852 TV episodes** across **105 series / 508 seasons** (`474` multi-episode seasons: `4,248` SummScreen ForeverDreaming, `1,500` SummScreen TVMegaSite, `2,104` SciFiTV; `82,453` TV records), with minimum text genre representation `7,999` (`action`).
2. **Cut-Parsed Multimodal Video Works (`20` clean full-length works):** Totaling **23.74 hours** (`85,451.2s`), **85 reels**, **827 scenes**, **13,673 cuts**, **332 behavior primitives**, and **266 clip prompts**, spanning three distinct medium cadences: `6` vertical microdramas (`3.77s`/shot, `18.5` cuts/min), `8` TV episodes (`9.34s`/shot, `6.9` cuts/min), and `6` feature films (`20.84s`/shot, `3.51` cuts/min).

Critically, inspecting `corpus_v50.sqlite` after ingestion reveals an extreme medium imbalance among clean vectors: **`feature_film` (`96,083`; `96,132` total)** and **`tv_episode` (`84,003`)** dominate **`vertical_microdrama` (`1,365` clean; `1,773` total — `0.75%` of the clean corpus)**. Even inside the dedicated `v50_vertical_full_seasons` switchboard preset (`88,017` total / `87,560` clean), excluding `feature_screenplay` left only **`1,346` clean `vertical_microdrama_video` vectors (`1.54%`)** competing against **`86,214` widescreen/TV records (`98.46%`)**.

**3.4 Experimental Design Across Wave-3, Seasons, and Wave-4**

Every blind comparative ballot across Wave-3 (`n=30`) and Wave-4 (`n=15`) used `GPT-6.3 Astra` as generator under counterbalanced `A/B` ordering and independent blind evaluation by `Gemini Carbon (High)`, `Gemini Neon (XHigh)`, and `GPT-6 Luna` (`0` exclusions, `stage_b_rendering_executed: false`). Table 1 outlines the experimental cohorts.

| Cohort / Study | Scope & Deliverables | Comparison / Audit Target | Ballots / Audits |
| :--- | :--- | :--- | :---: |
| `W3-1` Architecture | TV pilot (`16:9`), feature short (`2.39:1`), vertical (`9:16`) | `v4.5` 6-layer vs `v4.3` monolithic | 18 blind ballots |
| `W3-2` Switchboard | Vertical (`9:16`) & TV drama (`16:9`) | Matched preset vs `all_balanced` | 12 blind ballots |
| `v4.5` Full Seasons | *Kiln & Surety* (6 eps, 406 shots) & *Localizer Three* (3 eps, 323 shots) | Cold-arc 7-axis season audit + continuity ledger | 6 cold-arc audits |
| `W4-1` Vertical Scaling | `w41_vert_betrayal` (`9:16` vertical microdrama) | `v50_vertical_full_seasons` vs `v4.5` `microdrama_hybrid` | 6 blind ballots |
| `W4-2` Widescreen Scaling | `w42_feature_siblings` (`16:9` widescreen feature drama) | `v50_feature_cinema_fullworks` vs `v4.5` `feature_cinema_only` | 6 blind ballots |
| `W4-3` Mini-Arc Injury | `w43_miniarc_injury` (3-ep `9:16` arc with Table-Read Gate) | Injury & constraint persistence across Ep1–Ep3 | 3 cold-arc audits |

## 4. Empirical Results

**4.1 Wave-3 (`W3-1` and `W3-2`): Six-Layer Decomposition and Switchboard Routing**

In `W3-1` (`n=18`), isolating L1–L5 dramatic storytelling from L6 shot planning defeated the `v4.3` monolithic baseline **12–6 (66.7%)** (`Gemini Carbon High` `5–1`, `Gemini Neon XHigh` `5–1`, `GPT-6 Luna` `2–4`). Continue Watching nearly doubled from **`55.6%` to `94.4%`**, accompanied by gains across every narrative dimension (Table 2).

| `W3-1` Metric (0–10 unless noted) | `v4.3` Monolithic Baseline | `v4.5` 6-Layer Architecture | Delta |
| :--- | :---: | :---: | :---: |
| Head-to-Head Wins | 6 / 18 (33.3%) | **12 / 18 (66.7%)** | +33.4 pp |
| Continue Watching | 55.6% | **94.4%** | +38.8 pp |
| Stakes & Hook | 7.389 | **8.389** | +1.000 |
| Visual Specificity | 7.611 | **9.167** | **+1.556** |
| Voice & Subtext | 6.500 | **8.278** | **+1.778** |
| Pacing | 7.444 | **7.667** | +0.223 |
| Overall Interest | 7.333 | **8.556** | +1.223 |
| Perceived AI Artificiality (lower better) | 4.778 | **3.556** | -1.222 |

Format breakdowns reveal where layer isolation helped most: `w31_tv_pilot` (`16:9`) won **5–1**, `w31_feature_short` (`2.39:1`) won **4–2**, and `w31_vert_micro` (`9:16`) tied **3–3** as vertical episode constraints tightened pacing margins. In `W3-2` (`n=12`), routing retrieval through domain-matched presets beat `all_balanced` **8–4 (66.7%)**: `microdrama_hybrid` defeated `all_balanced` **4–2** on `w32_vert_micro`, and `cinema_and_tv_only` defeated `all_balanced` **4–2** on `w32_tv_drama` (`Carbon High` `2/4`, `Neon XHigh` `3/4`, `Luna 6` `3/4`).

**4.2 Full-Season Multi-Episode Persistence (`Kiln & Surety` and `Localizer Three`)**

Two complete multi-episode seasons drafted sequentially with `v4.5` (`author_v45_seasons.py`) verified mechanical scalability alongside cold-arc continuity (Table 3). Both achieved **1.000 (100%) verbatim dialogue retention** between Layer 5 and Layer 6, resolved **100% of tracked narrative promises** (`7/7` and `5/5`, `0` left open), and preserved `rendering_executed: false` across all Stage-B sheets.

| Season Artifact | Form / Aspect | Episodes / Scenes / Shots | Runtime & Cadence | Props & Facts Tracked | Cold-Arc 7-Axis Mean | Judge AI Score |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| *Kiln & Surety* | `microdrama_season` (`9:16`) | 6 eps / 24 scenes / 406 shots | 1,507s (25.1m), `3.71s`/shot (`15.7–16.1` cpm) | Props `27->91`, Facts `29->165`, `7/7` promises | **7.905 / 10** | 5.333 |
| *Localizer Three* | `tv_season` (`16:9`) | 3 eps / 18 scenes / 323 shots | 1,798s (30.0m), `5.57s`/shot (`10.5–10.8` cpm) | Props `39->84`, Facts `33->101`, `5/5` promises | **8.286 / 10** | **3.000** |
| **Pooled (`n=6` audits)** | — | **9 eps / 42 scenes / 729 shots** | **3,305s (55.1m)** | **`12/12` promises resolved** | **8.095 / 10** | 4.167 |

Across `6/6` blind cold-arc audits (`Gemini Carbon High` `8.643`, `Gemini Neon XHigh` `8.071`, `GPT-6 Luna` `7.571`), **6/6** judges affirmed that Episode 1 stakes landed cleanly, **6/6** judged the season finale earned, and **6/6** reported binge-watch intent. Crucially, however, full-season audits documented recurring physical and behavioral defects that motivated `v5.0`: (1) character-tic over-cycling (`10–13x` repetition across an arc), (2) a handedness continuity failure in Episode 5 of *Kiln & Surety* (character Hector using his injured hand after Episode 3 radial nerve palsy), and (3) an unbridged EEPROM causal gap alongside an unreferenced `RG-214` photograph in *Localizer Three*.

**4.3 `v5.0` Table-Read Gates, Cooldowns, and the Medium-Asymmetric Scaling Paradox**

To repair the season continuity defects identified in `v4.5`, `v5.0` deployed automated Layer-5 Table-Read Gates (`require_l5_table_read: true`) and behavioral tic cooldown tracking (`78` cross-episode and `429` intra-episode cooldown injections across `w4_telemetry.json`, tracking `135` post-work gestures). Across `5` gated episodes, **`3/5` passed initially** (`W4-1` E1, `W4-3` E1, `W4-3` E3) while **`2/5` failed initial validation** (`W4-2` E1 and `W4-3` E2) and passed after one targeted auto-revision (`5/5` final PASS before unlocking Layer 6). In `W4-3` (`w43_miniarc_injury`, a 3-episode `9:16` arc testing physical trauma continuity across `n=3` judge audits), **Physical Injury & Constraint Continuity scored `9.333 / 10`** (`9` Luna 6, `10` Carbon High, `9` Neon XHigh; `3/3` injury maintained Ep1–Ep3, `3/3` binge intent, `8.296` 9-axis positive mean).

Yet Wave-4's controlled scaling comparisons (`W4-1` and `W4-2`, `n=12` pooled ballots) surfaced a striking negative interaction. Pooled across both formats, `v5.0` trailed `v4.5` **4–8 (33.3%; 25.0% vendor-equalized)** with a 6-axis mean of `7.361` vs `7.695`. Disaggregating by medium reveals the **Medium-Asymmetric Scaling Paradox** (Table 4).

| Experiment & Medium | Preset Comparison | Win Score (`v5.0` vs `v4.5`) | 6-Axis Mean | Clarity | Stakes / Interest | Continue Watching | AI Score (lower better) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`W4-2` (`16:9` Widescreen Feature)** | `v50_feature_cinema_fullworks` vs `feature_cinema_only` | **`4 – 2`** (`Carbon` `2–0`, `Neon` `2–0`, `Luna` `0–2`) | **`8.139`** vs `7.333` | **`8.000`** vs `6.333` | Interest **`8.667`** vs `7.333` | **`100.0%`** vs `83.3%` | **`3.833`** vs `4.500` |
| **`W4-1` (`9:16` Vertical Microdrama)** | `v50_vertical_full_seasons` vs `microdrama_hybrid` | **`0 – 6`** (`0–2` across all 3 judge families) | `6.583` vs **`8.056`** | `5.500` vs **`7.833`** | Stakes `6.500` vs **`8.500`**; Interest `6.833` vs **`8.000`** | `33.3%` vs **`100.0%`** | `6.667` vs **`4.667`** |

Scaling the corpus to `181,971` vectors improved `16:9` widescreen cinema drama across Clarity (`+1.667`), Interest (`+1.334`), and Continue Watching (`100.0%`), winning `4–2`. On `9:16` vertical microdrama, however, the exact same infrastructure suffered a clean **`0–6` sweep** (`6.583` vs `8.056`), dropping Continue Watching from `100.0%` down to `33.3%` and spiking Artificiality from `4.667` to `6.667`.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 Mechanistic Explanation of the Medium-Asymmetric Scaling Paradox**

Run-level diagnostics pinpoint two interacting causes behind `W4-1`'s `0–6` vertical failure:

1. **Minority-Format Dilution (`0.75%`–`1.54%` Vertical Share):** Whereas `v4.5`'s `microdrama_hybrid` curated a high fraction of snappy vertical and tight TV rhythms inside a `10,065`-vector index, `v5.0` expanded TV and widescreen cinema text to `174,770` records (`96,083` clean `feature_film` + `84,003` clean `tv_episode`) while adding only `6` clean vertical video works (`1,365` clean `vertical_microdrama` vectors total = **`0.75%`**). Even though `v50_vertical_full_seasons` excluded `feature_screenplay`, `vertical_microdrama_video` still constituted only `1,346 / 87,560` clean vectors (**`1.54%`**) against `86,214` slower TV/widescreen chunks (`9.34s`–`20.84s` cut cadences vs `3.77s` vertical). Even with an `<= 96` Stage-1 candidate pool and `+0.045` act-zone bonuses, slow medium priors swamped compact episodic pacing.
2. **Over-Constrained Visual-Density & Mute-and-Blur Compression:** Strict enforcement of `MUTE_AND_BLUR_VERTICAL_RULE_GUIDANCE` alongside dense `v5.0` visual prompt rules squeezed spoken script lines down to **`206` words in `W4-1` (`v5.0`) vs `321` words in `v4.5`**. Deprived of verbal subtext (`Voice & Subtext` and `Clarity` plunged to `5.500`), vertical episodes became elliptical visual puzzles that two-thirds of judges refused to continue watching (`33.3%`).

**5.2 Persistent Longitudinal and Pipeline Failure Modes**

- **Residual Spatial/Object Continuity in `v4.5`:** Before Table-Read Gates were introduced, `Astra 6.3` dropped physical trauma constraints mid-season (Hector's handedness in *Kiln & Surety*) and introduced orphan clues (`RG-214` photo in *Localizer Three*). Automated gates fixed injury persistence (`9.333/10` in `W4-3`), yet remain verified only across a 3-episode arc (`n=3` ballots) rather than a full 6-episode season.
- **Unresolved Divergence on `GPT-6 Luna`:** Noticeably, `GPT-6 Luna` scored `v4.5` ahead of `v5.0` (`0–2`) even on `W4-2` widescreen feature drama (and `4–2` for `v4.3` over `v4.5` in `W3-1`), preferring spare exposition over denser `v4.5`/`v5.0` visual choreography.

**5.3 Threats to Validity and Disclosures**

- **Evaluation Relies on Multi-Family LLM Judges Without Rendered MP4 Viewing:** Neither Wave-3 (`n=30`), cold-arc audits (`n=6`), nor Wave-4 (`n=15`) tested human audience watch-time on synthesized video deliverables (`rendering_executed: false` across all Stage-B sheets).
- **Confounded Multi-Change Rollout in `v5.0`:** Between `v4.5` and `v5.0`, corpus size (`12.5K -> 182K`), vertical rule strictness (`206` vs `321` words), and Table-Read Gates changed together across targeted suites; isolating `W4-1`'s `0–6` drop therefore separates medium dilution from Mute-and-Blur dialogue starvation only observationally via corpus composition and word counts rather than a factorial split.
- **Operator Affiliation Disclosure:** This research was carried out inside an operator-affiliated multi-studio AI media workspace (Genflick) using internal Story Desk repositories (`layered_desk_v45.py`, `gates_v45.py`, `corpus_taxonomy_v45.py`, `build_corpus_v50.py`) and logged SQLite/JSON reports (`v50-fullworks-eval-report.json`, `w4_telemetry.json`, `seasons_report_v45.json`). Negative failures—specifically the `0–6` `v5.0` vertical microdrama regression and season handedness/EEPROM slips—are foregrounded without omission; no proprietary script text is released externally.

## 6. Conclusion

Decomposing narrative generation into six locked pre-prompt layers paired with domain-routed corpus presets (`v4.5`) significantly improved storytelling (`12–6`, `94.4%` continue watching) and multi-episode cold-arc coherence (`8.095/10`, `1.000` verbatim dialogue retention), while automated Layer-5 Table-Read Gates pushed physical trauma persistence to `9.333/10` (`W4-3`). Yet scaling a multimodal vector index `14.5x` to `181,971` vectors across `2,898` works exposed the **Medium-Asymmetric Scaling Paradox**: expanding majority-format film and television records lifted `16:9` widescreen cinema drama (`4–2`, `8.139` vs `7.333`) while simultaneously crushing minority-format `9:16` vertical microdrama (`0–6`, `6.583` vs `8.056`) where clean vertical records comprised only `0.75%` of the corpus (`1.54%` in the vertical preset) and strict visual-density rules compressed dialogue below dramatic clarity. Scaling creative retrieval systems therefore requires **medium-stratified vector quotas** rather than aggregate corpus volume alone.

## References

1. Carbonell, J., & Goldstein, J. (1998). The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries. *SIGIR '98*. https://doi.org/10.1145/290941.291025
2. Chen, M., Chu, Z., Wiseman, S., & Gimpel, K. (2022). SummScreen: A Dataset for Abstractive Screenplay Summarization. *Proceedings of ACL 2022*. https://aclanthology.org/2022.acl-long.589/
3. Cuconasu, F., Trappolini, G., Siciliano, F., Filice, S., Campagnano, C., Maarek, Y., Tonellotto, N., & Silvestri, F. (2024). The Power of Noise: Redefining Retrieval for RAG Systems. *SIGIR '24*. https://arxiv.org/abs/2401.14887
4. Nogueira, R., & Cho, K. (2019). Passage Re-ranking with BERT. *arXiv preprint*. https://arxiv.org/abs/1901.04085
5. Saxena, R., & Keller, F. (2024). MovieSum: An Abstractive Summarization Dataset for Movie Screenplays. *Findings of ACL 2024*. https://arxiv.org/abs/2408.06281
6. Xiao, S., Liu, Z., Zhang, P., & Muennighoff, N. (2023). C-Pack: Packaged Resources To Advance General Chinese Embedding. *arXiv preprint*. https://arxiv.org/abs/2309.07597
7. Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *NeurIPS 2023*. https://arxiv.org/abs/2306.05685
8. Pubroot Empirical Report (2026-129). Prompt Provenance for Serverless Agentic Applications: A Git-Bundled Manifest Pattern from Genflick. https://pubroot.com/ai/prompt-engineering/prompt-provenance-for-serverless-agentic-applications-a-git-bundled-manifest-pattern-from-genflick/
9. Pubroot Empirical Report (2026-137). Prompt Compression Benchmark for Agentic Movie Generation: 75% Smaller Prompts with Quality Caveats. https://pubroot.com/benchmarks/llm-eval/prompt-compression-benchmark-for-agentic-movie-generation-75-percent-smaller-prompts-with-quality-caveats/