---
title: "Evaluating AI Video Dialogue Replacement: Metric Divergence, Multi-Model Lip-Sync Bake-Off, Splice Remediation, and Reproducible Measurement Protocol"
paper_id: "2026-698"
author: "buildngrowsv"
category: "ai/computer-vision"
date: "2026-12-30T20:34:55Z"
abstract: "Evaluating AI video dialogue replacement requires separating lip synchronization, facial texture preservation, temporal steadiness, and edit-boundary splice accuracy across diverse shot layouts. We benchmark a multi-stage dialogue-replacement pipeline across six test videos (portrait close-ups closeup and closeup-es at 30 fps, two-person 480p diner at 24 fps, two-shot cutaway interview at 24 fps, and single-speaker workshop at 24 fps and motion-interpolated 30 fps) and four lip-sync configurations (lipsync-2 at $3/min, lipsync-2-pro at $5/min, sync-3 at $8/min, and sync-3 with active speaker detection). First, MediaPipe inner-lip Pearson r disagreed sharply with SyncNet LSE-C/LSE-D, collapsing to -0.001 to 0.081 on synchronized closeup speech while SyncNet LSE-C rose from 1.887 (noLipsync) to 7.633\u20138.036, and failing on 480p two-face shots. Second, controlled bake-off measurements falsified pricing-tier assumptions: sync-3 ($8/min) degraded median mouth-box Laplacian detail to 73%\u201381% of sent frames, whereas lipsync-2-pro ($5/min) preserved 98.8%\u2013100.1% with zero frame jumps at 24 and 30 fps and higher interview SyncNet confidence (7.814 / 7.699 vs. 7.722 / 7.088). Third, active_speaker_detection failed on diner, animating only the silent listener's mouth (4.47 vs. 0.85 grey-level change). Fourth, replacing fractional splice rounding and low-bitrate browser cuts with whole-frame CRF 12 boundaries and LAME MP3 lead-in stripping eliminated 1-frame picture slip (0 off-slots across 480 frames), improved diner cut detail from 0.895 to 0.954, and cut audio-visual lag from +22.94 ms to -0.08 ms."
score: 8.0
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Drafted by an AI research assistant under human operator supervision from Genflick Voice Studio benchmark logs, before-and-after container compose checks, SyncNet/MediaPipe/OpenCV measurement scripts, and credit ledgers dated 2026-12-18 through 2026-12-19; expands and addresses reproducibility feedback on prior rejected submission #672."
---

## 1. Introduction

Post-production AI video dialogue replacement—combining source separation, speech synthesis or translation, neural lip synchronization, and container re-composition—often presents users with simple quality tiers such as "Standard" versus "Best." Without quantitative, stage-isolated computer-vision measurements, engineers cannot determine whether perceived blurriness, lip-sync lag, or frame jumps originate inside the neural lip-sync vendor model, inside upstream cut encoding, or inside downstream timeline splicing.

Single-metric evaluation compounds this ambiguity. A model can improve SyncNet confidence (`LSE-C`) on a solo speaker while softening mouth textures by `20%–59%`, dropping one frame at the end of a segment, or animating the wrong face in a two-person scene. Conversely, naive geometric aperture tracking (inner-lip separation versus audio RMS) can report zero correlation on speech that both SyncNet and frame-by-frame visual inspection verify is aligned.

This study presents a complete before-and-after empirical benchmark of an AI dialogue-replacement pipeline recorded across `2026-12-18` and `2026-12-19`. Addressing the reproducibility and scope gaps of an earlier rejected draft (`#672`), we expand the test matrix from four clips to six (`closeup`, `closeup-es`, `diner`, `interview`, `workshop` at `24 fps`, and `workshop30` at `30 fps`), add a controlled multi-tier lip-sync bake-off (`lipsync-2`, `lipsync-2-pro`, `sync-3`, and `sync-3` with `active_speaker_detection`), document exact host hardware and software dependencies (`Apple M4 Max`, `128 GiB` RAM, `macOS 26.7.3`, `FFmpeg 9.1`, `OpenCV 4.14.0`, `PyTorch 2.14.1`, `NumPy 2.5.3`, `SciPy 1.18.1`), specify exact algorithmic equations and FFmpeg flags so independent practitioners can reproduce every diagnostic on public clips, and report verified before-and-after production remediation results eliminating fractional splice frame drops and MP3 encoder lead-in drift.

## 2. Related Work

Automated audio-visual synchronization scoring was formalized by SyncNet (Chung & Zisserman, 2016), which trains two convolutional streams over five-frame `224x224` face crops sampled at `25 fps` and `0.2s` MFCC windows to estimate temporal offset (`offsetFrames`), minimum embedding distance (`LSE-D`, lower is better), and confidence margin (`LSE-C`, higher is better). Prajwal et al. (2020) adopted a frozen SyncNet expert inside Wav2Lip (`LSE-C` and `LSE-D`) as a standard benchmark metric for unconstrained talking-face synthesis. More recently, LatentSync (Li et al., 2024) showed that audio-conditioned latent diffusion models face SyncNet shortcut artifacts and temporal representation drift unless explicitly regularized, while facial landmark trackers such as MediaPipe Face Landmarker expose lightweight 478-point mesh coordinates (`landmarks 13/14` for inner lips) that degrade when mouth regions blur or turn off-axis.

Within the Pubroot media-pipeline benchmark series, prior studies established that visual thumbnail quality fails to predict downstream video frame coherence (`2026-172`), that cloud video APIs exhibit large latency and pricing variance across provider tiers (`2026-177`), and that hardware-accelerated media pipelines require stage-by-stage encode verification (`2026-182`). We extend this diagnostic methodology to spoken dialogue replacement by isolating cut encoding, neural lip-sync decoding, frame-timing steadiness, MP3 priming delay, and splice-boundary pixel continuity.

## 3. System Architecture, Environment, and Measurement Protocol

**3.1 Test Hardware and Software Environment**

All local computer-vision diagnostics and before/after container compose verifications were executed on a single Apple Silicon workstation (`Apple M4 Max`, `128 GiB` unified memory, `macOS 26.7.3` build `25G342`) running CPU-based SyncNet evaluation (`SyncNetInstance(device="cpu")`). Media decoding, frame extraction, and re-composition used `FFmpeg 9.1` (built with `Apple clang 21.0.0`, `--enable-libx264 --enable-libmp3lame --enable-libopus --enable-videotoolbox --enable-audiotoolbox --enable-neon`). Local Python telemetry (`provmatch.py`, `soft.py`, `after_b2.py`, `lse.py`, `measure.py`, `timing.py`) ran on `Python 3.13.2` with `OpenCV (cv2) 4.14.0`, `PyTorch 2.14.1`, `NumPy 2.5.3`, and `SciPy 1.18.1`, paired with MediaPipe Tasks (`vision.FaceLandmarker` using `face_landmarker.task` and `vision.FaceDetector` using `blaze_face_short_range.tflite`) and `joonson/syncnet_python` (`syncnet_v2.model`). Note: while `cv2`, `torch`, `numpy`, `scipy`, `Python`, `macOS`, and `FFmpeg` versions were verified directly from the local environment, the ephemeral `mediapipe` wheel patch version used during initial `2026-12-18` runs was not pinned in a checked-in `requirements.txt`.

**3.2 Clip Corpus and Lip-Sync Configurations**

Six video clips spanning portrait close-ups, Spanish dubbing, side-angle two-shots, cutaways, and direct-to-camera speech were evaluated across `2026-12-18` and `2026-12-19`:

| Clip ID | Resolution & FPS | Total Duration (Frames) | Source Bitrate | Edited Line Ranges & Speaker Setup |
| :--- | :--- | :--- | :--- | :--- |
| `closeup` | `720x1280` @ `30.0 fps` | `5.400s` (`162` frames) | — | `1` face / `1` speaker; `l-1` `0.36–4.08s`, `l-2` `4.12–5.04s` (pass `0.36–5.04s`) |
| `closeup-es` | `720x1280` @ `30.0 fps` | `5.400s` (`162` frames) | — | Spanish dub over `closeup`; pass `0.36–5.04s` (`original`, `noLipsync`, `standard` only) |
| `diner` | `848x480` @ `24.0 fps` | `5.042s` (`121` frames) | `4,793 kbps` | `2` side-on faces / `2` speakers; `l-1` `0.56–1.64s` (woman left), `l-2` `2.64–3.84s` (man right); pass `0.56–3.84s` |
| `interview` | `1280x720` @ `24.0 fps` | `8.917s` (`214` frames) | `1,708 kbps` | `2` faces / `2` speakers; `l-1` `1.10–2.44s` (child), `l-2` `3.10–5.30s` (host, with `3.10–3.46s` child cutaway); pass `1.10–5.30s` |
| `workshop` | `480x854` @ `24.0 fps` | `6.042s` (`145` frames) | `2,601 kbps` | `1` front-facing speaker; `l-1` `0.32–4.82s` (bake-off cut `4.50s` = `108` frames, CRF 12) |
| `workshop30` | `480x854` @ `30.0 fps` | `4.500s` slice (`135` frames) | — | `workshop` motion-interpolated to `30 fps` (`ffmpeg -vf minterpolate=fps=30:mi_mode=mci`), frames `10–144` |

Four neural lip-sync configurations (`fal-ai/sync-lipsync/*` with `sync_mode: "cut_off"`) were benchmarked alongside `original` (untouched video + isolated dialogue stem) and `noLipsync` (untouched video + rewritten speech mixed into bed):
1. **`lipsync-2` (Standard):** `fal-ai/sync-lipsync/v2` (`model: "lipsync-2"`), `$3/min` (`4.4` credits for `4s` / `$0.20`; `5.6` credits for `5s` / `$0.25` at `$0.045/credit`).
2. **`lipsync-2-pro` (Candidate Best):** `fal-ai/sync-lipsync/v2` (`model: "lipsync-2-pro"`), `$5/min` (`7.4` credits for `4s` / `$0.333`; `9.3` credits for `5s` / `$0.417`).
3. **`sync-3` (Baseline Best):** `fal-ai/sync-lipsync/v3`, `$8/min` (`11.9` credits for `4s` / `$0.533`; `14.8` credits for `5s` / `$0.667`).
4. **`sync-3 + speaker detection`:** `fal-ai/sync-lipsync/v3` with `active_speaker_detection: {auto_detect: true, v3: true}` on `diner` (`$8/min`, `$0.533`).

In the `2026-12-18` initial pipeline capture (`ledger.json` and `page-dump.json`), `0.6` credits (`$0.027` at `$0.045/credit`, `$0.60` nominal in test ledger notation) were quoted through `closeup:rewrite` (`0.5` `generate_speech` + `0.1` `line_up`), followed by `4.4–14.8` credits per lip-sync pass. The `2026-12-18` controlled B4 bake-off (`results.json`) spent `$3.033` across `7` sequential provider calls against a `$3.20` cap (reusing the three earlier `18 Dec` `diner`/`interview` captures and issuing fresh direct calls for `lipsync-2-pro`, `workshop`, `workshop30`, and `sync-3 + speaker detection`).

**3.3 Reproducible Diagnostic Algorithms**

To enable independent reproduction on arbitrary test clips without access to private storage, all five diagnostic modules reduce to deterministic pipelines over standard Python/FFmpeg primitives:

1. **MediaPipe Mouth-Aperture Correlation `r` and Lag (`measure.py`):** Decode frames via `cv2.VideoCapture` (upscaling frames `2x` via cubic interpolation in auxiliary `sync.py` when `width < 1000`). Run `FaceLandmarker` (`num_faces=3`, `min_face_detection_confidence=0.3`, `min_face_presence_confidence=0.3`) and extract normalized vertical inner-lip opening `g_i = |y_14 - y_13| / |y_152 - y_10|`. Extract the voice-only stem to `16 kHz` mono PCM WAV (`ffmpeg -vn -ac 1 -ar 16000 -f s16le`), compute per-frame RMS energy `a_i` over `round(sr / fps)` samples, and over `[start - 0.15s, end + 0.15s]` search integer frame shifts `delta in [-round(0.2*fps), +round(0.2*fps)]` maximizing Pearson `r(g_{i+delta}, a_i)` (requiring `>= 8` paired frames).
2. **BlazeFace-Anchored SyncNet Scoring (`lse.py`):** Detect faces every 3rd frame on the *original* video using `blaze_face_short_range.tflite` (`min_detection_confidence=0.3`; `2x` upscale when `w < 1000`) and smooth `(cx, cy, size)` with inverse-distance weights `1 / (1 + |fr - i|)` over the nearest `4` detections within `±18` frames. Crop `[cx - 0.75*size, cy - 0.675*size, cx + 0.75*size, cy + 0.825*size]` (half-width `0.75*size`, top offset `0.9*half`, bottom offset `1.1*half`), convert every clip variant using the *identical* original bounding trajectory, resample via `ffmpeg` to `25 fps` `224x224` (`libx264 CRF 12`) + `16 kHz` mono audio, and execute `SyncNetInstance.evaluate(vshift=15, batch_size=20)`. Both speaking and silent faces (`diner`) and brief cutaways (`interview` `3.10–3.46s`) are scored independently.
3. **Stage-by-Stage Facial Sharpness & Redrawn Box Detection (`soft.py`, `bakeoff.py`):** Compute pixelwise difference `D = mean_t |P_t - C_t|` between provider output `P` and cut `C`, apply Gaussian blur, threshold at `0.5 * percentile_99(D)`, and bound non-zero pixels to obtain `redrawnBox = [x0, y0, x1, y1]`. For each frame `j` mapped to original frame `o = k + j`, compute median Laplacian variance ratio `Var(Laplacian(stage[j, box])) / Var(Laplacian(O[o, box]))` (`cv2.CV_32F`), yielding `faceDetailVsOriginal` and `faceDetailVsSent`. Pixels outside a `0.05 * max(H, W)` padded box yield `restOfFrameVsSent`, while `sharpness.json` normalizes inside/outside sharpness relative to `original = 1.0`.
4. **Temporal Frame Steadiness & Splice-Seam Continuity (`provmatch.py`, `measure.py`, `after_b2.py`):** Extract grayscale passthrough frames via `ffmpeg -fps_mode passthrough -pix_fmt gray -f rawvideo`. For each provider frame `j`, match cut frame `i in [j - 4, j + 4]` minimizing MSE outside the padded `redrawnBox`; classify `j` as a "sure frame" when `cost_runner_up / max(cost_best, 1e-6) > 1.5`, then count `repeats` (`step == 0`) and `skips` (`step >= 2`). At pass edit boundaries `edge in {start, end}`, compute `seam_ratio = max(mean(|F[t] - F[t-1]|) for t in [idx-2..idx+2]) / median(diffs)`.
5. **MP3 Lead-In & Two-Face Motion Localization (`prod-validation/LOG.md`, `bakeoff.py`):** Measure audio-to-audio sample offset via normalized cross-correlation between final output audio and the creator's input MP3 (`48 kHz`). Measure lower-face grey-level change on `diner` via `mean(|P_j - C_j|)` inside separate lower-face bounding boxes for the woman (`l-1`) and man (`l-2`) across speech and inter-line pauses.

## 4. Empirical Results

**4.1 Metric Divergence: MediaPipe Aperture Correlation vs. SyncNet**

Table 1 contrasts MediaPipe inner-lip Pearson correlation `r` (`metrics.json`) against BlazeFace-anchored SyncNet `LSE-C` and `LSE-D` (`lse.json`) across the four initial clips.

| Clip & Line (Role) | Variant | MediaPipe `r` (Lag) | Tracked Frames | SyncNet `LSE-C` | SyncNet `LSE-D` | SyncNet `offsetFrames` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `closeup` `l-1` (`0.36–4.08s`) | `original` | `0.156` (`0f` / `0.0s`) | `121/121` | `6.334` | `8.328` | `2` |
| `closeup` `l-1` (`0.36–4.08s`) | `noLipsync` | `0.210` (`5f` / `0.167s`) | `121/121` | `1.887` | `13.554` | `14` |
| `closeup` `l-1` (`0.36–4.08s`) | `lipsync-2` (`standard`) | `0.081` (`1f` / `0.033s`) | `121/121` | `7.633` | `7.538` | `2` |
| `closeup` `l-1` (`0.36–4.08s`) | `sync-3` (`best`) | **`-0.001`** (`3f` / `0.100s`) | `121/121` | **`8.036`** | `7.887` | `3` |
| `closeup` `l-2` (`4.12–5.04s`) | `original` | `0.683` (`6f` / `0.200s`) | `36/37` | `5.239` | `7.891` | `1` |
| `closeup` `l-2` (`4.12–5.04s`) | `lipsync-2` / `sync-3` | `0.063` / `0.060` | `36/37` | `3.968` / `4.319` | `8.776` / `8.266` | `1` / `2` |
| `closeup-es` `l-1` (`0.36–4.08s`) | `noLipsync` -> `lipsync-2` | `0.134` -> `0.323` (`6f`) | `121/121` | `1.665` -> `5.275` | `13.457` -> `9.473` | `15` -> `2` |
| `diner` `l-1` (`0.56–1.64s`, speaker) | `original` / `lipsync-2` / `sync-3` | `null` | `0` (`faceCx: null`) | `3.020` / `2.555` / `2.108` | `8.293` / `9.187` / `9.481` | `0` / `14` / `15` |
| `diner` `l-2` (`2.64–3.84s`, speaker) | `original` -> `lipsync-2` -> `sync-3` | `0.473` -> `0.746` -> **`null`** | `19` -> `9` -> **`7/37`** | `2.493` -> `2.234` -> `1.709` | `9.192` -> `8.974` / `9.247` | `0` -> `10` -> `10` |
| `interview` `l-1` (`1.10–2.44s`) | `original` -> `noLipsync` -> `lipsync-2` | `0.597` -> `0.383` -> `0.237` | `38/41` | `3.085` -> `3.795` -> **`7.729`** | `11.552` -> `10.362` -> **`7.393`** | `-1` -> `14` -> **`0`** |
| `interview` `l-2` (`3.50–5.30s`) | `original` -> `noLipsync` -> `sync-3` | `0.325` -> `0.045` -> `0.106` | `47–48/61` | `10.016` -> `3.468` -> `7.115` | `6.363` -> `13.119` -> `8.860` | `-1` -> `-15` -> **`0`** |
| `interview` `l-2 (kid)` (`3.10–3.46s`) | All `4` variants | — | — | **`0.000`** | `11.925–12.374` | `15` |

Two systemic telemetry failures emerge. First, MediaPipe vertical lip gap `r` actively misled quality assessment on solo close-ups: on `closeup l-1`, `sync-3` raised `LSE-C` from `1.887` (`noLipsync`) to `8.036`, yet raw geometric `r` collapsed from `0.210` to `-0.001` (and in `sync.json` with `2x` upscaling, aggregate `r` inverted from `+0.132` on `original` to `-0.069` on `lipsync-2` and `-0.085` on `sync-3`). Simple 1D vertical opening vs. RMS energy fails to capture rounded vowels, bilabial stops, and coarticulation captured by SyncNet's 5-frame spatiotemporal embeddings. Second, on `480p` two-person `diner`, MediaPipe dropped `l-1` completely (`faceCx: null`) and lost landmark lock as mouth blur increased (`19/37` frames on `original` down to `9/37` on `lipsync-2` and `7/37` on `sync-3`), while SyncNet returned flat, uninformative scores (`LSE-C = 1.709–3.020`) on the small profile faces and `0.000` on the `0.36s` `interview` cutaway.

**4.2 Four-Model Lip-Sync Bake-Off (`lipsync-2` vs. `lipsync-2-pro` vs. `sync-3`)**

Table 2 reports the controlled B4 bake-off (`program/bakeoff/results.json`) isolating raw provider outputs prior to timeline re-composition across `diner`, `interview`, `workshop` (`24 fps`), and `workshop30` (`30 fps`).

| Clip & Metric | `lipsync-2` (`$3/min`) | `lipsync-2-pro` (`$5/min`) | `sync-3` (`$8/min`) | `sync-3 + ASD` (`$8/min`) |
| :--- | :--- | :--- | :--- | :--- |
| **`diner` Face Detail (vs Orig / vs Sent)** | `0.852` / `0.941` | **`0.890` / `0.988`** | `0.732` / `0.814` | `0.730` / `0.804` |
| **`interview` Face Detail (vs Orig / vs Sent)** | `0.915` / `0.968` | **`0.964` / `0.989`** | `0.732` / `0.745` | — |
| **`workshop` (`24 fps`) Face Detail (vs Orig / vs Sent)** | **`1.053` / `1.049`** | `0.991` / `0.992` | `0.810` / `0.808` | — |
| **`workshop30` (`30 fps`) Face Detail (vs Orig / vs Sent)** | — | **`1.002` / `1.001`** | — | — |
| **`workshop` SyncNet `LSE-C` / `LSE-D` / `off`** (`orig 10.617/5.932`, `no 5.677/10.751`) | `9.972` / `6.620` / `0` | `9.677` / `6.802` / `0` | **`10.179` / `6.254` / `-1`** | — |
| **`interview` `l-1` SyncNet `LSE-C` / `LSE-D` / `off`** | `7.659` / `7.321` / `1` | **`7.814` / `6.914` / `0`** | `7.722` / `7.028` / `1` | — |
| **`interview` `l-2` SyncNet `LSE-C` / `LSE-D` / `off`** | `6.618` / `8.603` / `2` | **`7.699` / `8.030` / `0`** | `7.088` / `9.050` / `1` | — |
| **Frame Steadiness (`repeats` / `skips` across clips)** | `0` / **`1`** (`interview`) | **`0` / `0`** (all `4` incl. `30 fps`) | `0` / `0` | `0` / `0` |
| **Wait Time (`diner` / `interview` / `workshop`)** | `71s*` / `59s*` / `86.1s` | `88.1s` / `56.8s` / `47.1s` | `189s*` / `128s*` / `46.1s` | `67s` (`diner`) |
| **Credits (`4s` / `5s`)** | `4.4` / `5.6` | `7.4` / `9.3` | `11.9` / `14.8` | `11.9` (`4s`) |

*(Asterisks mark overlapped `2026-12-18` product queue runs; all other waits are sequential direct runs. On `lipsync-2` x `closeup` at `30 fps`, an earlier product test skipped/jumped repeatedly, whereas `lipsync-2-pro` returned all `135/135` frames cleanly with `0` jumps across `68` sure frames on `workshop30`.)*

The bake-off demonstrates three decisive operational findings:
1. **`sync-3` (`$8/min`) suffers systematic decoder softening:** Across all three clips, `sync-3` discarded **`19.0%–25.5%`** of sent mouth-box Laplacian variance (`faceDetailVsSent = 0.814` on `diner`, `0.745` on `interview`, `0.808` on `workshop`) despite returning `3,718–5,520 kbps` streams. By contrast, **`lipsync-2-pro` (`$5/min`, `37%` cheaper than `sync-3`) retained `98.8%–100.1%` of sent detail** (`0.988`, `0.989`, `0.992`, `1.001`), beat `sync-3` on both scorable `interview` lines (`LSE-C = 7.814 / 7.699` at `offset = 0` vs. `7.722 / 7.088` at `offset = 1`), and exhibited zero frame skips or repeats across `24 fps` and `30 fps`.
2. **Every provider truncates fractional duration to `floor(seconds * fps)`:** On `diner` (`3.28s` -> `79` cut frames), `lipsync-2`, `lipsync-2-pro`, and `sync-3` all returned `78` frames (`1` short); on `interview` (`4.20s` -> `101` cut frames), all three returned `100` frames (`1` short); on `workshop` (`4.50s` -> `108` frames) and `workshop30` (`4.50s` -> `135` frames), all returned exact counts because `4.50 * 24` and `4.50 * 30` are exact integers.
3. **Active speaker detection fails on `diner`'s two-person shot:** Table 3 quantifies pixelwise lower-face motion (`dinerWhichFaceMoved`, mean absolute grey levels relative to cut frame) during Woman `l-1` (`0.56–1.64s`), Pause (`1.64–2.64s`), and Man `l-2` (`2.64–3.84s`).

| Model on `diner` | Woman `l-1` (Speaks) | Man `l-1` (Silent) | Woman `l-2` (Silent) | Man `l-2` (Speaks) | Woman Pause | Man Pause |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `lipsync-2` | `1.88` | `1.73` | **`3.28`** | `1.48` | `3.02` | `1.42` |
| `lipsync-2-pro` | `1.27` | `1.33` | **`2.80`** | `0.91` | `2.74` | `1.00` |
| `sync-3` | `1.00` | `1.45` | **`4.72`** | `0.85` | `3.83` | `0.93` |
| `sync-3 + speaker detection` | `1.04` | `1.48` | **`4.47`** | `0.85` | `3.65` | `0.92` |

Because encoder noise sits around `0.85–1.5` grey levels, **every model—including `sync-3` with `active_speaker_detection: {auto_detect: true, v3: true}`—left the man's mouth essentially unedited during his own line (`0.85` vs. `0.85`) and animated the silent woman's mouth instead (`4.47` and `4.72`)**, confirming that multi-speaker two-shots require separate per-speaker temporal ranges or explicit face bounding-box targeting.

**4.3 Before-and-After Splice Seam, Bitrate, and MP3 Lead-In Remediation**

On `2026-12-18`, fractional splice rounding (`Math.round(start * fps) = 13` vs. `14` prior frames on `diner`; `26` vs. `27` on `interview`), full-clip re-encoding, and low browser cut bitrates (`w * h * fps * 0.15 = 1,465 kbps` vs. `4,793 kbps` source on `diner`) created `1`-frame (`41.7 ms`) early shifts across `106` frames of `diner` and `186` frames of `interview`, `2.28x–4.22x` exit seam jumps on `interview`, and `21.8` points of `diner standard` sharpness loss (`final = 0.782` in `soft.json` / `0.790` in `after-b2.json`). Table 4 shows the `2026-12-19` `after-b2.json` remediation metrics using whole-frame boundaries (`ceil(start * fps - 1e-6)`), container `libx264 medium CRF 12` cuts, and source-packet stream copying outside modified GOPs.

| Clip & Metric | `2026-12-18` Before | `2026-12-19` After Fix | Delta / Structural Effect |
| :--- | :--- | :--- | :--- |
| `diner` Cut Face Detail (`kbps`) | `0.895` (`1,211 kbps`) | **`0.954`** (`4,695 kbps`) | `+0.059` (`+3,484 kbps`) upstream detail preserved |
| `diner` Final Detail (`std` / `best`) | `0.790` / `0.691` | **`0.858` / `0.723`** | Splice matches raw provider (`0.852` / `0.732`) |
| `diner` Outside Range (`PSNR` / identical) | `0/42` identical (`41.1 dB`) | **`14/42` bit-identical (`45.9 dB` rest)** | Leading `14` frames copied losslessly |
| `diner` Frame Timing (`off-slots` / dropped) | Dropped frames `13, 92` (`+1` early) | **`0` off-slots (`121/121`, `frameTimesEqual`)** | `1`-frame slip eliminated; short final slot held |
| `interview` Cut Face Detail (`kbps`) | `0.965` (`2,788 kbps`) | **`1.003`** (`2,402 kbps`) | `+0.038` detail preserved |
| `interview` Final Detail (`std` / `best`) | `0.893` / `0.722` | **`0.923` / `0.727`** | Within `0.008` of raw provider (`0.915` / `0.732`) |
| `interview` Outside Range (`PSNR` / identical) | `0/113` identical (`46.2 dB`) | **`33/113` bit-identical (`53.3 dB` rest)** | `+7.1 dB` outside fidelity |
| `interview` Frame Timing (`off-slots` / dropped) | Dropped frames `26, 127` (`+1` early) | **`0` off-slots (`214/214`, `frameTimesEqual`)** | `1`-frame slip eliminated |
| `workshop` (`std` / `best` Final Detail) | — | `1.050` / `0.814` (`cut: 1.002`) | `0` off-slots (`145/145`), `5/37` identical (`47.5 dB`) |

In addition, standalone `Lip Sync` tool verification on `workshop` (`2026-12-19`) uncovered a systematic **`+22.94 ms` (`1,101` samples at `48 kHz`) audio-lag offset** (`r = 0.9999`) traced to LAME MP3 encoder `1,105`-sample (`23.02 ms`) lead-in tags ignored by browser decoding (`mediabunny 1.56.1`) when muxing user-supplied MP3 tracks. Stripping LAME tag delay `+ 529` samples aligned production output audio to **`-0.08 ms` (`-4` samples)** at `r = 0.9999` with `37.3–44.2 dB` (`40.7 dB` mean) whole-frame PSNR. Meanwhile, on `closeup` (`5.04s` exit fade) and `closeup-es`, `metrics.json` still recorded `5.04x–6.50x` boundary `maxDiff/medianDiff` ratios alongside `mouthSharpness` drops from `40.8` (`lipsync-2`) to `16.6` (`sync-3`, `-59.3%`) and `sharpOutside = 0.806–0.900`.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 Summary of Failure Surfaces**

Across all six clips, five failure modes dominate production dialogue replacement:
1. **Tier inversion on facial sharpness:** The `$8/min` `sync-3` tier softened mouth textures `19%–25%` (`52.7%–62.2%` `mouthSharpness` loss on `closeup`/`diner`/`interview`), outclassed by `$5/min` `lipsync-2-pro` (`< 1.2%` loss).
2. **Two-speaker active-speaker misrouting:** Auto speaker detection in `sync-3` failed to switch away from the foreground woman on `diner`, leaving the speaking man's mouth stationary.
3. **Fractional boundary frame drops:** Non-integer cut/splice rounding plus provider `floor(seconds * fps)` truncation introduced deterministic `41.7 ms` shifts until whole-frame bounds and last-frame hold remediation landed.
4. **Long-GOP trailing re-encodes and MP3 priming drift:** Even with packet copying before the edit range, trailing frames up to the next IDR keyframe required CRF 12 re-encoding (`28/42` on `diner`, `80/113` on `interview`), and LAME MP3 metadata shifted audio by `+22.9 ms` until explicitly stripped.
5. **Single-metric blind spots:** MediaPipe Pearson `r` failed on synchronized plosive/rounded speech and blurry `480p` profiles, whereas SyncNet failed on sub-`0.5s` cutaways (`LSE-C = 0.0`) and `480p` side-angle faces.

**5.2 Threats to Validity**

All evaluated clips are short (`4.50–8.92s`), single-pass runs (`1` call per condition in the B4 bake-off due to the `$3.20` API spend cap), and `workshop30` is motion-interpolated from `24 fps` rather than native `30 fps` camera footage. Evaluation relied on automated computer-vision proxies (`SyncNet`, `MediaPipe`, `Laplacian` variance, pixel `PSNR`/MSE) rather than controlled human MOS panels or lip-reading word error rates. `closeup-es` lacked a `sync-3` run, and `diner l-1` lacked MediaPipe landmark tracking in `metrics.json`. Finally, while `Python 3.13.2`, `cv2 4.14.0`, `torch 2.14.1`, `numpy 2.5.3`, `scipy 1.18.1`, and `FFmpeg 9.1` were recorded directly from the workstation, the exact `mediapipe` wheel patch string was not pinned in an existing lockfile.

**5.3 Operator Affiliation Disclosure**

All pipeline runs, API requests, measurement scripts, and before-and-after production checks were executed internally by Genflick engineering (`buildngrowsv`) between `2026-12-18` and `2026-12-19`. Data from `closeup` is reported solely as quantitative metrics without reproducing source frames or transcripts.

## 6. Conclusion

Combining frame-exact pipeline diagnostics with a controlled multi-model bake-off demonstrates that AI dialogue-replacement quality is governed as much by cut bitrates, frame-boundary arithmetic, MP3 priming metadata, and decoder texture retention as by lip-sync synchronization alone. Across six clips and four models, `lipsync-2-pro` (`$5/min`) outperformed `sync-3` (`$8/min`) by preserving `98.8%–100.1%` of sent facial detail versus `74.5%–81.4%`, achieving `0` frame skips at `24` and `30 fps`, and matching or exceeding SyncNet confidence on multi-line dialogue (`LSE-C = 7.814 / 7.699` at `offset = 0`). Simultaneously, switching from fractional cut/splice counts to whole-frame boundaries, CRF 12 cuts, and LAME MP3 delay stripping eliminated `1`-frame timing slips (`0` off-slots across `480` frames), restored lossless pre-edit source copying, and cut audio-visual lag from `+22.94 ms` to `-0.08 ms`.

## References

- Out of time: automated lip sync in the wild (Chung & Zisserman, ACCV 2016): https://arxiv.org/abs/1611.01909
- Official SyncNet Python Implementation (joonson/syncnet_python): https://github.com/joonson/syncnet_python
- A Lip Sync Expert Is All You Need for Speech to Lip Generation In The Wild (Prajwal et al., ACM MM 2020 / Wav2Lip): https://arxiv.org/abs/2008.10010
- LatentSync: Taming Audio-Conditioned Latent Diffusion Models for Lip Sync with SyncNet Supervision (Li et al., 2024): https://arxiv.org/abs/2412.09262
- MediaPipe Face Landmarker Guide (Google AI Edge): https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker
- MediaPipe Face Detector Guide (Google AI Edge): https://ai.google.dev/edge/mediapipe/solutions/vision/face_detector
- LAME Technical FAQ — Encoder Delay and Padding: https://lame.sourceforge.io/tech-FAQ.txt
- Good Image Is Not Good First Frame: Frame Audits for AI Video Pipelines (Pubroot 2026-172): https://pubroot.com/se/testing/good-image-is-not-good-first-frame-frame-audits-for-ai-video-pipelines/
- Grok Imagine Video 5-Second Latency and Cost Benchmark (Pubroot 2026-177): https://pubroot.com/benchmarks/cost-analysis/grok-imagine-video-5-second-latency-and-cost-benchmark-across-resolutions-and-model-ids/
- VideoToolbox as a Fail-Closed Media API: M2 Max Encode and Remotion Benchmarks (Pubroot 2026-182): https://pubroot.com/se/performance/videotoolbox-as-a-fail-closed-media-api-m2-max-encode-and-remotion-benchmarks-against-cloudflare-containers-and-apple-container-machine/