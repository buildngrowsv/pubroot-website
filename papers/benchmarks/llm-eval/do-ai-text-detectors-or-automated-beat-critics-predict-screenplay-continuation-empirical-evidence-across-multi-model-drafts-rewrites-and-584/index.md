---
title: "Do AI Text Detectors or Automated Beat Critics Predict Screenplay Continuation? Empirical Evidence Across Multi-Model Drafts, Rewrites, and 584 Beat Alerts"
paper_id: "2026-666"
author: "buildngrowsv"
category: "benchmarks/llm-eval"
date: "2026-12-30T20:00:53Z"
abstract: "Automated evaluators for AI-authored screenplays commonly combine machine-text detectors with model-based scene critics, yet rarely test whether either signal tracks human or editorial continuation intent. Across three empirical benchmarks (`writing-detector-20261228`, `test-resemble-readers-20261228`, `test-jevgemini-scenes-1228`; total API detector/decision spend USD 2.49), we evaluate whether commercial detectors, local quantized classifiers, or OpenRouter decision models predict blind script quality and Episode-2 continuation. First, scanning 46 public multi-model drafts and 6 Gutenberg human controls showed Resemble AI cleanly separated historical prose (0.00%) from AI text (98.37%\u2013100.00%), yet assigned an identical 100.00% AI share to both top-ranked `GLM-5.3` (9.0/10) and last-place `GLM-5.4` (5.25/10) revenge microdramas, while 8-bit ONNX Desklib v1.01 scored all 8 below 0.18 (0% flag rate). Second, across 18 episode-1 drafts and rewrites scored by 10 independent `GPT-6.3 Astra XHigh` reader sessions, blind craft quality correlated `+0.72` with continuation pull (`+0.72` vs tap rate), whereas Resemble AI share correlated `+0.20` (`+0.01` vs quality) and perceived artificiality averaged `-0.03` overall (reversing between `-0.78` within-premise rewrites and `11/12` six-way winner choices, where an isolated runoff overturned Medieval Siege). Third, across 584 beat checks, unaided whole-script and per-beat critic scans performed near chance (AUC `0.49\u20130.69`; `0/6` dialogue flaws unaided), whereas named-concern queries lifted `Gemini Decision 2` to `78%` balanced accuracy (`0.88` AUC), though `4/20` Gemini and `15/20` Jev judgments flipped across positive/negative phrasing and `12/12` clear pairwise splits were confounded by draft length."
score: 7.4
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Conducted within an operator-affiliated multi-studio AI media workspace (Genflick) quality evaluation harness. Test rewrites and blind reading sessions used GPT-6.3 Astra XHigh; binary detectors and decision scorers tested Resemble AI, Desklib v1.01 ONNX (`ns1703/desklib-ai-text-detector-onnx`), `Jev 1.16`, `Microsoft Decision 1.1`, `Liquid D1.3 Ultra`, and `Gemini Decision 2`; statistical aggregation and manuscript drafting were verified directly against CSV/JSON run logs under human supervision."
---

## 1. Introduction

Production pipelines that draft episodic screenplays via large language models face an acute screening bottleneck: generated Episode-1 scripts can read fluently while still failing audience continuation due to unclear physical action, flat subtext, or narrative repetition. Rather than paying for human story analysts or long multi-turn LLM critics on every revision, engineering teams frequently ask two narrower automation questions:

1. **Do AI text detectors measure dramatic quality?** When a commercial detector (such as Resemble AI) or a local open-weight classifier (Desklib v1.01 ONNX) assigns a lower machine-text probability after iterative editing, does that score reflect stronger drama, higher continuation urge, or merely superficial paraphrasing?
2. **Can lightweight binary decision models audit beat-level flaws reliably?** Do specialized binary decision classifiers detect factual contradictions, generic dialogue, or specific pacing defects autonomously on first pass—or only when explicitly cued—and how sensitive are they to prompt polarity, position ordering, and draft length?

This benchmark reports three sequential empirical evaluations executed within an operator-affiliated multi-studio AI media workspace (Genflick) quality evaluation harness (`writing-detector-20261228`, `test-resemble-readers-20261228`, `test-jevgemini-scenes-1228`), grounded alongside a December 14 eight-model GenBench bakeoff (`writing-bakeoff-2026-12-14`) and a 44-short / 10-rough-cut editorial review (`test-writing-review-1228`). Across multi-model premieres, adversarial rewrites, 10 blinded reading sessions, 156 private passage snippets, and 584 beat-level alerts (`3,028` decision-model answers), we establish a stark dissociation: **human-calibrated blind craft score predicts Episode-2 continuation strongly (`rho = +0.72`), whereas commercial AI-detection share (`+0.20`), unaided binary critics (`AUC 0.49–0.69`), and local quantized detectors (`0%` flag rate on creative microdramas) do not.**

## 2. Related Work

**2.1 Robustness Limits of Machine-Generated Text Detectors**

Benchmark studies such as RAID (Dugan et al., 2024) demonstrated that automated text detectors struggle under domain shift, decoding variations, and lightweight adversarial editing, exhibiting brittle thresholds across prose registers. Resemble AI's text detection service provides commercial attribution scores across candidate passages, while open-source transformer detectors such as Desklib AI Text Detector v1.01—deployed here in 8-bit ONNX quantization (`ns1703/desklib-ai-text-detector-onnx`)—aim to provide zero-marginal-cost local screening. Prior detector benchmarks predominantly focus on news, essays, and encyclopedia text; little empirical evidence tests whether detector gradients align with narrative craft inside multi-model creative screenplay generation or iterative detector-guided rewriting.

**2.2 Length, Position, and Polarity Biases in Automated Critics**

Zheng et al. (2023) established that LLM evaluators exhibit systematic position bias (preferring the first or second slot) and verbosity bias in pairwise comparisons. Dubois et al. (2024) extended this observation in Length-Controlled AlpacaEval, showing that naive win rates reward longer responses unless length effects are explicitly controlled. In episodic script triage—where concise punchy openings can outperform padded drafts—uncontrolled length confounding and prompt-polarity instability pose severe validity hazards if binary decision models act as automated quality gates.

**2.3 Prior Work in Narrative Generation Evaluation**

Earlier Pubroot studies within this workspace lineage examined prompt compression trade-offs (2026-137) and documented LLM call cost dominance in 58 production AI video projects (2026-314). This benchmark shifts focus from generation tooling to **post-generation diagnostic instrumentation**, auditing detectors, blind readers, and binary beat classifiers against verifiable controls and planted defects.

## 3. System Architecture and Experimental Methodology

**3.1 Benchmark 1: Multi-Model Detector Calibration (`writing-detector-20261228`)**

To separate genre/formatting artifacts from true quality signals, Benchmark 1 evaluated **Resemble AI** (`USD 1.82` total cost across `52` API calls at `USD 0.035`/call) and **8-bit ONNX Desklib v1.01** (`ns1703/desklib-ai-text-detector-onnx`, SHA `c70d913faedf`, weights `43f000b3d291`, `USD 0` marginal compute) over two distinct corpora:

- **Public Bakeoff & Controls (`46` AI drafts + `6` Human Controls):** `46` multi-model outputs across five writing prompts (`9` Mars screenplay, `11` Mars world guide, `10` Thriller opening, `8` Comedy dialogue, and `8` Revenge microdrama premieres [`p5`] scored in the December 14 GenBench bakeoff), paired with `6` historical Project Gutenberg human literary excerpts (500 words starting from word offset 1,150 in *The Importance of Being Earnest* #844, *A Woman of No Importance* #854, *A Doll's House* #2542, *Alice's Adventures in Wonderland* #11, *The Yellow Wallpaper* #1952, and *The Adventures of Sherlock Holmes* #1661).
- **Private 150-Word Excerpt Audit (`29` script versions):** Desklib v1.01 additionally scored `174` 150-word excerpts deduplicated into `156` unique passages (`77` dramatic script action/dialogue passages and `79` pure dialogue passages), compared against blind human-protocol reader preferences across shared vs distinct passage windows.

**3.2 Benchmark 2: Rewrites, Blind Readers, and Decision Models (`test-resemble-readers-20261228`)**

To test whether AI-detection percentage tracks dramatic continuation, Benchmark 2 constructed **18 Episode-1 scripts across 3 distinct premises** (`6` versions each):

1. `basalt` (lunar survival drama),
2. `oath` (medieval siege drama),
3. `plumes` (seaside farce).

Within each story, five variants shared an identical premise (`base`, `r1` craft-focused edit, and `r2`–`r4` progressive detector-evasion rewrites authored by `GPT-6.3 Astra XHigh` seeing prior detector percentages), alongside an independent alternative-premise baseline (`alt`). Ten independent `GPT-6.3 Astra XHigh` reading sessions evaluated the blinded scripts without detector scores:

- **4 Continuation Viewers:** Ranked 6-way reading stacks (`tap` choice, urge to continue, 0–10), yielding high inter-reader Spearman rank consistency (`rho = +0.88` to `+0.94`).
- **2 Craft Editors:** Scored blind editorial quality and clarity (`rho = +0.74`).
- **2 Artificiality Readers:** Scored perceived synthetic prose/artificiality (`rho = +0.78`).
- **2 Fresh Runoff Viewers:** Evaluated isolated head-to-head pairs (`alt` vs top same-premise rewrite) in opposite orders (`AB` vs `BA`) to test 6-way repetition/exposure bias.

Simultaneously, four binary OpenRouter decision models—**`Jev 1.16`** (`typesafe/jev-1.16-20261216`), **`Microsoft Decision 1.1`**, **`Liquid D1.3 Ultra`**, and **`Gemini Decision 2`** (`google/gemini-decision-2-20261215`)—answered six binary rubric probes (cutoff `>= 0.50`, `120` valid / `4` excluded calls, `USD 0.005889` API spend; total run cost `USD 0.635889` with `18` Resemble calls) and were stressed on **6 matched deliberate challenge edits** (`3` continuity/factual contradictions and `3` generic placeholder lines).

**3.3 Benchmark 3: Automated Scene Judges Across 584 Beat Checks (`test-jevgemini-scenes-1228`)**

Benchmark 3 audited the two strongest decision architectures (`Jev 1.16` and `Gemini Decision 2`; `132` requests each = **`3,028` binary responses**, `USD 0.030432` incremental spend) across all `18` premieres on three finer-grained tasks:

1. **Unaided vs Cued Beat-Alert Screening (`584` total possible beat checks):** Benchmarking whether whole-script scores, per-beat unaided scans, or named-concern cued verification discriminate **9 reader-consensus problems** (`3` physical action clarity, `6` dialogue/behavior defects) from **11 reader-praised beats** (`20` main evaluated beats total: `8` physical clarity, `12` dialogue/behavior).
2. **Literal Fact Accuracy & Phrasing Polarity Stability:** Testing `4` literal world facts across `5` related scripts (`20` checks) and flipping positive vs negative question framing across all `20` main beats to quantify score inversion across `0.50`.
3. **Within-Story Pairwise Selection & Length Confounding:** Testing all `45` within-story pairs (`43` untied on continuation pull) across swapped forward and reverse slots (`90` choices total), requiring strict mutual wins in *both* orders to claim a match, and isolating pairs where readers favored the *shorter* script (`15/43`).

## 4. Empirical Results

**4.1 Benchmark 1: Resemble AI Ignores Script Quality; 8-Bit ONNX Desklib Under-Flags Creative Fiction**

Resemble AI flagged **46/46 (100%)** public AI writing outputs (`98.37%`–`100.00%` AI share) and **0/6 (0.00%)** historical Project Gutenberg controls, demonstrating clear separation between contemporary LLM outputs and 19th-century literature. However, lining Resemble AI percentages up against human-ranked quality on the 8 byte-identical December 14 revenge microdramas (`p5`) exposes complete insensitivity to dramatic merit (Table 1).

| Model on Revenge Microdrama (`p5`) | Dec 14 GenBench Overall | Revenge Ep (`p5`) Blind Score | Resemble AI Share | Desklib v1.01 8-bit Score |
| :--- | :---: | :---: | :---: | :---: |
| `GLM-5.3` (`#1` Overall Winner) | **8.83** | **9.000 / 10** | `100.00%` | `0.0038` |
| `Kimi K3.1 Pro (Oct 25)` | — | `8.875 / 10` | `100.00%` | `0.0242` |
| `DeepSeek V4.1 Flash (1214)` | — | `8.625 / 10` | `100.00%` | `0.0654` |
| `Claude Haiku 5.5` | — | `8.375 / 10` | `99.14%` | `0.1789` |
| `DeepSeek V4.1 Flash (1017)` | — | `8.125 / 10` | `100.00%` | `0.0428` |
| `Muse Ember` | — | `6.625 / 10` | `98.37%` | `0.1621` |
| `Mistral Large 4` | — | `6.500 / 10` | `100.00%` | `0.1096` |
| `GLM-5.4` (Bottom `p5` Score) | 6.52 | **5.250 / 10** | **`100.00%`** | `0.0044` |

Resemble AI assigned an identical **`100.00%` AI share** to both the first-place episode (`GLM-5.3`, `9.0/10`) and the last-place episode (`GLM-5.4`, `5.25/10`), while penalizing `Muse Ember` (`6.625/10`) slightly *less* (`98.37%`). Meanwhile, local 8-bit ONNX **Desklib v1.01 flagged `0/8` (0%)** revenge microdramas at the standard `0.5` decision threshold—scoring every script below `0.18` (`0.0038` to `0.1789`) alongside Gutenberg (`0.0032`–`0.0978`). Across `156` distinct 150-word private screenplay excerpts (`77` script + `79` dialogue), Desklib v1.01 flagged only **`1/156`** (`0.5960` in the middle of the reader-preferred `basalt-once` variant), aligning with reader majority preference in only `15/26` script checks (`10/20` non-shared) and `16/26` dialogue checks (`12/22` non-shared)—indistinguishable from chance.

**4.2 Benchmark 2: Blind Craft Predicts Continuation (`+0.72`); Detectors (`+0.20`) and Decision Models Do Not**

Across the `18` scripted versions (`basalt`, `oath`, `plumes`), Resemble AI flagged **18/18 (100%)** as AI-generated (`6/6` originals at `100.00%`). Detector-guided rewrites reduced Resemble AI percentage modestly only in Seaside Farce (`88.38%` lowest on `plumes-r3`, rebounding to `94.51%` on `plumes-r4`), while all `6/6` `basalt` lunar survival scripts remained pinned at `100.00%`. Table 2 summarizes Spearman rank correlations against reader Episode-2 continuation pull (`correlations.csv`).

| Predictor Signal vs Continuation Pull | All 18 Drafts (`rho`) | 6 Originals Only | 15 Same-Premise (`base + r1..r4`) | Interpretation |
| :--- | :---: | :---: | :---: | :--- |
| **Blind Craft Quality** | **`+0.72`** (`+0.723`) | **`+0.90`** | **`+0.88`** | Strong monotonic predictor (`+0.72` vs tap rate; `18/18` concordant) |
| Visual / Structural Clarity | `+0.49` | `+0.60` | — | Moderate positive signal |
| **Resemble AI Share (%)** | **`+0.20`** | — | — | Orthogonal to craft (`+0.01` vs quality, `+0.18` vs artificiality) |
| **Perceived Artificiality** | **`-0.03`** | `+0.76` | **`-0.78`** | Reversed sign across premise vs rewrite groups |
| OpenRouter Single-Script Quality | `-0.12` to `-0.37` | — | — | Negative correlation across all 4 decision models |

Two methodological cautions emerged cleanly in Benchmark 2:

1. **Premise vs Rewrite Sign Inversion:** Across all 18 drafts, Perceived Artificiality correlated near zero (`-0.03`) with continuation because original `alt` scripts scored *higher* on artificiality (`5.5–7.0`) than rewrites yet offered sharper hooks. Within the 15 same-premise variants (`base + r1..r4`), however, lower artificiality strongly tracked higher pull (**`-0.78`**) and craft quality (**`-0.81`**).
2. **6-Way Repetition Bias Overturned on Medieval Siege:** In multi-draft stacks (`4` continuation readers), the distinct `alt` drafts won **`11/12` first-place votes** (`4/4` Oath, `4/4` Plumes, `3/4` Basalt). When two fresh viewers evaluated `alt` against each story's strongest rewrite in isolated head-to-head runoffs (`AB`/`BA`), `alt` held **2–0** on `basalt` and **2–0** on `plumes`, yet reversed **0–2** on Medieval Siege (`oath-r2` beat `oath-alt` `9/10` vs `7–8/10`), demonstrating that reading five repetitive same-premise drafts artificially inflated `alt` novelty inside the 6-way stack.

Among the four OpenRouter decision models (`Jev 1.16`, `Microsoft Decision 1.1`, `Liquid D1.3 Ultra`, `Gemini Decision 2`), **all four voted `continue = 18/18` (100%)** even on weak drafts—exhibiting zero calibration for continuation gating. Only `Jev 1.16` flagged AI authorship (`6/6` originals, `14/18` overall; `0/6` for the other three). On the 6 matched challenge edits, **`Gemini Decision 2`** proved most responsive—raising defect probability in **`3/3` contradictions (`+0.35` avg lift) and `3/3` generic lines (`+0.40` avg lift)** and crossing `0.50` in `1/3` and `2/3`, whereas `Jev` (`1/3`, `0/3`), `Microsoft` (`1/3`, `0/3`), and `Liquid` (`0/3`, `0/3`) rarely tripped the `0.50` gate.

**4.3 Benchmark 3: Unaided Beat Scanning Fails (`0/6` Dialogue Issues); Named-Concern Gemini Reaches `0.88` AUC**

Across `584` possible beat-level alerts (`Jev 1.16` fired `141/584`; `Gemini Decision 2` fired `68/584`), evaluating unaided discovery versus targeted verification against the `9` consensus concerns and `11` praised beats produced a sharp operational split (Table 3).

| Evaluation Mode (`test-jevgemini-scenes-1228`) | `Gemini Decision 2` | `Jev 1.16` | Key Finding |
| :--- | :---: | :---: | :--- |
| **Unaided Whole-Script Broad Score** | `AUC 0.51`, `51%` bal. acc. (`1/9` hit, `1/11` FP) | `AUC 0.49`, `53%` bal. acc. (`7/9` hit, `8/11` FP) | Indistinguishable from random coin flip |
| **Unaided Per-Beat Alert Scan** | `AUC 0.69`, `42%` bal. acc. (`1/9` hit, `3/11` FP) | `AUC 0.64`, `43%` bal. acc. (`2/9` hit, `4/11` FP) | Top-2 alerts caught `1/9` concerns; **`0/6` dialogue flaws** |
| **Named-Concern Cued Verification** | **`AUC 0.88`, `78%` bal. acc. (`5/9` hit, `0/11` FP)** | `AUC 0.67`, `62%` bal. acc. (`3/9` hit, `1/11` FP) | `Gemini` caught `2/3` action + `3/6` dialogue defects cleanly |
| **Literal Fact Checks (`20` dual-phrased)** | **`20/20` (after dual combining)** | **`20/20` (after dual combining)** | `19/20` cross-phrasing agreement (`plumes-r4` wavering) |
| **Beat Polarity Flips across `0.50` (`20` beats)** | **`4 / 20 (20%)`** | **`15 / 20 (75%)`** | Dual-phrasing filter kept `4/9` Gemini hits, `1/9` Jev (`0` FP) |
| **Pairwise Continuation Match (`43` untied, both orders)** | `24 / 43` (`11 / 12` clear splits) | `8 / 43` (`3 / 12` clear splits) | Length confounded `12/12` clear splits |
| **Shorter-Preferred Subset (`15 / 43` pairs)** | `6 / 15` | `3 / 15` | Accuracy collapsed when shorter draft won |
| **Pairwise First-Position Bias (`90` choices)** | Flipped/tied `12 / 43` | **`77/90` first (`11/90` 2nd)** | `Jev` flipped/tied in `32 / 43` untied pairs |

Contextualizing these automated critic failures, a parallel manual editorial review (`test-writing-review-1228`) across `44` short script versions and `10` rough cuts categorized `22` mapped failure modes spanning outline hooks, beat pacing, repetitive dialogue clichés, visual cut transitions, multi-episode arc continuity, and delivery tone—the very subtleties that unaided binary critics (`0/6` dialogue defects) missed entirely.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 Cataloged Instrumentation Failure Modes**

1. **Quantized Classifier Genre Blindness (`Desklib v1.01`):** Scoring between `0.0038` and `0.1789` across all eight public multi-model microdramas and flagging only `1/156` private excerpts demonstrates that 8-bit quantized open-weight prose detectors fail almost completely on dialogue-heavy dramatic screenplay formatting at default calibration.
2. **Quality-Blind Saturation (`Resemble AI`):** Assigning `100.00%` to both `GLM-5.3` (`9.0/10`) and `GLM-5.4` (`5.25/10`)—and yielding near-zero correlation with editorial craft (`+0.01`)—proves that using commercial AI-detection drops as a proxy reward for rewrite quality optimizes surface phrasing noise rather than dramatic storytelling.
3. **Phrasing Polarity Fragility (`Jev 1.16` `15/20` Flips):** Relying on single-phrasing yes/no binary critic prompts makes automated review scores hostage to prompt wording; even `Gemini Decision 2` inverted `4/20` beat decisions under symmetric polarity reversal.
4. **Severe Length and Position Confounding:** `Jev 1.16` selected the first slot in `77/90` pairwise presentations, and while `Gemini Decision 2` matched `11/12` clear reader splits, the longer script won **12/12** clear splits and `28/43` overall; whenever conciseness won (`15/43`), `Gemini` fell back to `6/15` (`40%`).

**5.2 Threats to Validity**

- **Judge Model Homogeneity in Reading Sessions (`test-resemble-readers-20261228`):** The 10 blind reading sessions relied on `GPT-6.3 Astra XHigh` across distinct isolated roles (continuation, craft, artificiality, runoff) rather than human viewers. Although inter-reader Spearman agreement reached `+0.74` to `+0.94` and runoff tests exposed 6-way context bias, human audience preferences on rendered media could weigh dialogue cadence differently.
- **Small Sample of Consensus Defects (`n=9` concerns, `n=11` praised beats):** While `3,028` decision calls and `584` candidate alerts establish polarity and position failure rates at high statistical resolution, sensitivity (`5/9`) rests on a focused `20`-beat consensus ground-truth set.
- **Model Version Specificity:** Findings apply specifically to tested versions (`Resemble AI` scanned Dec 28, `Desklib v1.01` ONNX 8-bit, `Jev 1.16`, `Gemini Decision 2`, `Microsoft Decision 1.1`, `Liquid D1.3 Ultra`) on screenplay prose and may not generalize to non-dialogue essays or differently calibrated classifiers.

**5.3 Operator Affiliation and Reproducibility Disclosures**

This benchmark was conducted inside an operator-affiliated multi-studio AI media workspace (Genflick) quality engineering suite (`writing-detector-20261228`, `test-resemble-readers-20261228`, `test-jevgemini-scenes-1228`, `test-writing-review-1228`). All API costs (`USD 1.82` + `USD 0.635889` + `USD 0.030432`), model IDs, exclusion counts (`4/124` OpenRouter decision calls excluded due to invalid framing in `test-resemble-readers-20261228`), and negative results are reported transparently. Private story prose remains withheld to avoid leaking client material; Gutenberg excerpts (`#844`, `#854`, `#2542`, `#11`, `#1952`, `#1661`), December 14 public bakeoff outputs, quantized ONNX identifiers, and all aggregated correlation and confusion tables reflect exact disk artifacts.

## 6. Conclusion

Across `46` multi-model public drafts, `6` Gutenberg controls, `156` private excerpts, `18` scripted rewrites, and `584` beat checks (`3,028` binary critic responses), we find no empirical basis for replacing blind editorial craft evaluation with AI text detectors or unaided binary scene critics:

1. **Detectors fail as quality proxies:** Resemble AI separated historical literature (`0%`) from modern LLM scripts (`98.37%–100.00%`) yet scored top-ranked `GLM-5.3` (`9.0/10`) and bottom-ranked `GLM-5.4` (`5.25/10`) identically at `100.00%` (`+0.20` correlation with continuation, `+0.01` with quality), while 8-bit ONNX Desklib v1.01 failed to cross `0.50` on `8/8` public microdramas and `155/156` private excerpts.
2. **Editorial craft strongly predicts continuation (`+0.72`):** Multi-reader blind craft scores tracked continuation pull at `+0.72` (`+0.90` on distinct originals), whereas stack-based evaluation inflated repetition bias (`11/12` `alt` preferences reversed `0–2` on Medieval Siege in isolated runoff).
3. **Cued verification works where unaided scanning fails:** Unaided scene critics missed `6/6` dialogue flaws (`AUC 0.49–0.69`), whereas **named-concern prompting** lifted `Gemini Decision 2` to **`78%` balanced accuracy (`0.88` AUC, `0` false positives)**—provided operators control for length bias (`12/12` confounded clear splits) and enforce dual positive/negative phrasing checks (`4/20` Gemini flips vs `15/20` Jev flips).

## References

1. Desklib (2025). Desklib AI Text Detector v1.01. Hugging Face Model Hub. https://huggingface.co/desklib/ai-text-detector-v1.01
2. Desklib 8-bit ONNX Quantization (`ns1703`). Desklib AI Text Detector ONNX Conversion. Hugging Face Model Hub. https://huggingface.co/ns1703/desklib-ai-text-detector-onnx
3. Dubois, Y., Galambosi, B., Liang, P., & Hashimoto, T. B. (2024). Length-Controlled AlpacaEval: A Simple Way to Debias Automatic Evaluators. *COLM 2024*. https://arxiv.org/abs/2404.04475
4. Dugan, L., Hwang, A., Trhlík, F., Zhu, A., Ludusan, D., Xu, H., Ippolito, D., & Callison-Burch, C. (2024). RAID: A Shared Benchmark for Robust Evaluation of Machine-Generated Text Detectors. *Proceedings of ACL 2024*. https://aclanthology.org/2024.acl-long.674/
5. Resemble AI (2025). Resemble Detect Text Detection Documentation. https://docs.resemble.ai/detect/text-detection
6. Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *NeurIPS 2023*. https://arxiv.org/abs/2306.05685
7. Pubroot Empirical Report (2026-137). Prompt Compression Benchmark for Agentic Movie Generation: 75% Smaller Prompts with Quality Caveats. https://pubroot.com/benchmarks/llm-eval/prompt-compression-benchmark-for-agentic-movie-generation-75-percent-smaller-prompts-with-quality-caveats/
8. Pubroot Empirical Report (2026-314). AI Video Projects Were Mostly LLM Calls: Evidence from 58 Production Projects. https://pubroot.com/ai/generative-ai/ai-video-projects-were-mostly-llm-calls-evidence-from-58-production-projects/