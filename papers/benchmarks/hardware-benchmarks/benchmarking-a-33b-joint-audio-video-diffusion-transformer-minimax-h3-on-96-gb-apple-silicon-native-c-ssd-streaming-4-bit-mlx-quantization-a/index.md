---
title: "Benchmarking a 33B Joint Audio-Video Diffusion Transformer (MiniMax-H3) on 96 GB Apple Silicon: Native C SSD-Streaming, 4-Bit MLX Quantization, and macOS Metal Watchdog Timeouts"
paper_id: "2026-670"
author: "buildngrowsv"
category: "benchmarks/hardware-benchmarks"
date: "2026-12-30T20:08:41Z"
abstract: "Running 33-billion-parameter joint audio-video diffusion transformers locally on unified-memory laptops exposes bottlenecks distinct from autoregressive language model serving. We benchmark MiniMax-H3 (frozen Qwen3-VL-32B conditioner, 33.12B-parameter MiniMaxH3DiTModel, and separate 3D video and stereo audio VAEs) on an Apple M2 Max MacBook Pro (Mac14,5, 12 CPU cores, 96 GB unified memory, macOS 26.5.1) across two execution architectures: native C/Metal SSD-streaming via antirez/h3.c (commit 8974cc0) in BF16 precision and 4-bit MLX quantization via PipeNetwork/minimax-h3-mlx with AdaLN projection caching. With SSD-streaming at 864x480 for 10.125 seconds (243 frames, 4 steps), h3.c sustained 4.201 GiB/s across 144.272 GiB read (0.004s unhidden I/O wait) at 15.4 GB max RSS and 0 swaps in 1,212.96s, yet produced invalid under-denoised latent noise because base H3 requires 20 steps without a Turbo adapter (verified by a 22-frame 20-step sanity check taking 694.51s and reading 718.491 GiB). Under 4-bit MLX (25.28 GB disk, 11.45 GB resident after dropping 13.8 GB of AdaLN projections), dense self-attention over 30,002 packed rows pushed per-forward runtime to 548.9\u2013620.8s, triggering a macOS Metal watchdog termination (0000000e) on forward 4/8 at 2,127.50s. Setting AGX_RELAX_CDM_CTXSTORE_TIMEOUT=1 enabled full 8-forward completion in 5,449.37s (90m 49.37s, 33.3 GB RSS, 87.6 GB peak footprint, 0 swaps). Contrasted against cloud APIs ($0.30 and 310.3s on fal H3; $0.030\u2013$0.085 and 23.9\u201355.83s on Vivix W1.2) and an M5 Ultra running LightX2V Turbo INT8 (93.55s for 5.167s), compute rather than RAM bandwidth bounds unaccelerated local 33B video diffusion."
score: 8.3
verdict: "ACCEPTED"
badge: "text_only"
ai_tooling_attribution: "Drafted by an AI research assistant under human operator supervision from local Genflick hardware benchmark logs, runtime telemetry, and production microdrama cost exports; no external inference runs were executed during packaging."
---

## 1. Introduction

Open-weight video and audio diffusion transformers have crossed the threshold where weights can physically fit inside high-memory unified-memory workstations, yet practical local usability remains governed by memory residency dynamics, quadratic attention compute, and operating-system GPU command timeouts. Unlike autoregressive large language models—where 4-bit quantization accelerates token generation nearly linearly with reduced memory-bandwidth traffic—joint audio-video diffusion transformers execute dense bidirectional self-attention over tens of thousands of spatio-temporal latent tokens at every denoising step.

This study presents an empirical systems benchmark of `MiniMaxAI/MiniMax-H3` (revision `42ed227ee7df`, `FL2VA` checkpoint subset) on a 96 GB Apple M2 Max MacBook Pro (`Mac14,5`, 12 CPU cores, macOS `26.5.1`). MiniMax-H3 packs text conditioning, optional keyframe anchors, stereo audio latents, and video latents into a single 1-D sequence processed by a 50-block, 33.12B-parameter Diffusion Transformer (`MiniMaxH3DiTModel`). Combined with a 66.7 GB `Qwen3-VL-32B` conditioner and separate video (`10.4 GB`) and audio (`0.6 GB`) variational autoencoders, the unpruned checkpoint exceeds 144 GB of unique weights—preventing naive full-precision residency inside a 96 GB unified-memory budget.

We evaluate two open-source Apple Silicon strategies designed to cross that memory barrier:

1. **Native C and Metal SSD-streaming (`antirez/h3.c`, commit `8974cc0`):** Keeps original BF16 precision untouched while retaining only two DiT blocks in memory and streaming upcoming transformer blocks asynchronously from NVMe SSD (`--ssd-streaming`).
2. **4-bit MLX quantization with structural weight pruning (`PipeNetwork/minimax-h3-mlx` and `pipenetwork/MiniMax-H3-MLX-4bit`):** Quantizes the DiT linear core to 4-bit (`25.28 GB` decimal on disk), caches AdaLN modulation tensors up front to drop `13.8 GB` of `adaln_proj` weights (`11.45 GB` resident DiT), and truncates `Qwen3-VL-32B` to the exact 50 decoder layers consumed by H3.

Our empirical evaluation surfaces three negative or operational results often omitted from model release announcements. First, running base MiniMax-H3 for 4 Euler steps without a Turbo or LoRA distillation adapter yields under-denoised latent noise at `864x480` despite completing in `20m 12.96s`—meaning low-step base timings measure throughput only and cannot be reported as valid generation quality. Second, 4-bit MLX quantization eliminates swapping (`0` swaps) on 96 GB unified memory, yet long-sequence dense attention keeps each forward at `543.0–620.8s` (`30,002` packed rows), causing macOS WindowServer's Metal interactivity watchdog (`0000000e`) to kill the process mid-run at `2,127.50s` unless `AGX_RELAX_CDM_CTXSTORE_TIMEOUT=1` is set. Third, comparing local M2 Max execution against production microdrama cost logs (`costs.csv`) and an M5 Ultra Turbo INT8 execution (`93.55s` for `5.167s`) quantifies an order-of-magnitude divide between unaccelerated base diffusion on 96 GB hardware (`90m 49.37s`) and both cloud inference (`$0.30` in `310.3s` on fal) and distilled 256 GiB workstation execution.

## 2. Related Work

Large diffusion transformers that fuse video and audio generation into a unified packed sequence build on multimodal rotary position embeddings (MM-RoPE) and rectified-flow scheduling. In `MiniMaxAI/MiniMax-H3`, both `FL2VA` (first/last-frame-to-video-audio) and `Ref2VA` (reference-to-video-audio) pipelines share identical weight tensors across 80 files and differ only in `model_index.json` task metadata. Crucially, the public open-weight release omits MiniMax's internal sparse-attention kernels, exposing dense full-sequence self-attention only.

Previous Apple Silicon media systems work on the exact same `Mac14,5` M2 Max host (`2026-182`, VideoToolbox fail-closed media API benchmarks) demonstrated that deterministic media workloads—such as 20-minute 1080p30 H.264 transcodes (`95.14s` via `h264_videotoolbox` vs. `2,371.1s` in CPU-throttled Docker containers) and concurrent 1080p30 Remotion rendering (`30.753s` native vs. `95.018s` virtualized)—strongly favor bare-metal Apple Silicon execution. Conversely, live cloud video generation API studies (`2026-177`, Grok Imagine Video 5-second benchmarks) documented sub-minute-to-minute cloud turnaround (`25.8s` at 480p to `70.4s` at 1080p) at fixed `$0.25–$0.40` per 5-second clip, establishing an external baseline for when local GPU execution ceases to be cost- or latency-competitive.

Within the Apple Silicon ecosystem for MiniMax-H3 specifically, `antirez/h3.c` provides a standalone pure-C and Objective-C/Metal runtime eliminating Python and PyTorch overhead, introducing layer thinning (`--layers`), velocity reuse (`--reuse`), core residual reuse (`--core-reuse`), low-resolution RoPE scaling, and `--ssd-streaming`. Independently, `PipeNetwork/minimax-h3-mlx` implements the pipeline natively in Apple's MLX framework with teacher-forced paired-bootstrap quantization calibration (`eval_quant.py`), demonstrating that velocity error jumps `2.7x` between 6-bit and 4-bit while 3-bit collapses into textured noise (`16.3 dB` PSNR). Our benchmark measures how both native C streaming and MLX 4-bit perform end-to-end under strict 96 GB unified-memory and macOS desktop watchdog constraints.

## 3. System Architecture and Experimental Methodology

**3.1 Model Pipeline and Memory Footprint**

MiniMax-H3 comprises four distinct components executed sequentially or jointly across a packed 1-D sequence `[text (L) | keyframe conditions (C) | target audio (A) | target video (V)]`:

| Component | Architecture Details | Unpruned / BF16 Size | Benchmark Configuration |
| :--- | :--- | :--- | :--- |
| Text Conditioner | Frozen `Qwen3-VL-32B` (64 layers; H3 reads pre-norm layer 50) | `66.7 GB` on disk | `h3.c`: BF16 (`50` layers); MLX: truncated layers `0–49` (`25.16B`, `50.3 GB` bf16, no `lm_head`) |
| Diffusion Transformer | `MiniMaxH3DiTModel` (`33.12B` params, `50` blocks, hidden `5376`, `56x128` heads, inner dim `7168`, SwiGLU `14336`) | `66.3 GB` (`534` tensors: `12` fp32, `522` bf16) | `h3.c`: `--ssd-streaming` (2 blocks resident); MLX: `4-bit` core + `8-bit` AdaLN (`25.28 GB` disk, `11.45 GB` resident after `13.8 GB` drop) |
| Video VAE | `MiniMaxH3VideoVAE` (`2.60B` params, `16x` spatial / `4x` temporal, `24` latent channels) | `10.4 GB` | Tiled decoding (`1x1` at `256x256`, `4x2` of `272` px at `864x480` in `h3.c`) |
| Audio VAE | `MiniMaxH3AudioVAE` (`151.3M` params, DAC/BigVGAN stereo `32 kHz`, `32` latent channels, `40 Hz`) | `0.6 GB` | Full stereo waveform decode (`2` channels, `32 kHz`) |

Two architectural invariants govern runtime scaling across both runners:

1. **Temporal and Spatial Alignment:** Video frames snap upward at `24 fps` to `5 + 17*n` frames (`22`, `39`, `56`, `107`, `124`, `243`, `362`). Thus, requesting `5s` yields `124` frames (`5.1667s`, `37` video latents, `207` audio latents) and requesting `10s` yields `243` frames (`10.125s`, `72` video latents, `405` audio latents). Spatial dimensions must be multiples of `32`; `864x480` serves as the 16:9-aligned 480p test resolution (rather than `854x480`).
2. **CFG-Distilled Dual-Schedule Denoising:** The released checkpoint has classifier-free guidance baked into the weights (no unconditional pass, no `guidance_scale`), using rectified-flow Euler steps with separate sigma shifts (`12.0` video, `3.0` audio). Crucially, CLI step flags differ between the two runners: in `antirez/h3.c`, `--steps N` executes exactly `N` denoising passes (`--reuse 1` disables velocity extrapolation); in `PipeNetwork/minimax-h3-mlx`, `--steps N` specifies `N` sigma grid points driving `N - 1` transformer forwards (`--steps 2` = `1` forward; `--steps 9` = `8` forwards).

**3.2 Host Environment and Disk Layout**

All primary local experiments executed on a single MacBook Pro (`Mac14,5`) equipped with an Apple M2 Max SoC (12 CPU cores), `96 GB` unified memory, and macOS `26.5.1`. To accommodate the `pipenetwork/MiniMax-H3-MLX-4bit` transformer (`24G` local directory footprint / `25.28 GB` decimal) alongside `MiniMax-H3/FL2VA` (`72G` local directory after removing the unused upstream `FL2VA/transformer` directory—keeping `text_encoder`, `video_vae`, `audio_vae`, tokenizer, and processor), the MLX environment `.venv-mlx` (`710 MB`) installed `minimax-h3-mlx/requirements.txt`, `hf_xet`, `pillow`, and `mlx-vlm` (required because the text encoder imports Qwen3-VL helpers from `mlx-vlm`). All process-level wall times, resident set sizes (RSS), page reclaims/faults, swap counts, and peak memory footprints were captured using `/usr/bin/time -l` paired with each runner's per-phase profiler logs (`outputs/*.log`).

**3.3 Cloud and M5 Ultra Comparative Baselines**

To contextualize M2 Max execution against production alternatives, we analyze live multi-provider generation logs from a separate Genflick microdrama cost reconciliation table (`costs.csv`) and machine telemetry (`mac/status.json`, `mac/studio.log`, `fal-prices.json`). That dataset contrasts cloud `minimax/h3/text-to-video` (`fal`), `alibaba/happy-wan` (`fal`), `Vivix W1.2`, and `SeeGen` (`sd2`, `sd2-fast`, `sd2-mini`, `sd2.5`, `sd2.5-flash`) across `6–14s` takes against a local Apple M5 Ultra (`256 GiB` unified memory) running `MiniMax-H3 FL2VA` with an INT8-quantized transformer and the `lightx2v_v1.0_768p_ourlayout.safetensors` LightX2V Turbo LoRA adapter (`6` sigma points / `5` forwards, `20` revoice steps, `512x864` cropped to `486x864`).

## 4. Empirical Results

**4.1 Native C / Metal SSD-Streaming (`antirez/h3.c`, `8974cc0`)**

Table 1 summarizes the four `h3.c` runs executed with `--layers 50 --reuse 1 --ssd-streaming`.

| Run Configuration | Output Shape (`24 fps`) | Wall Time (`real`) | Text Enc. | DiT Load / Denoise | Audio / Video VAE | SSD Read & Throughput | Max RSS | Swaps | Output Validity |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Smoke `256x256`, `1s`, `4` steps | `39` frames (`1.625s`) | `69.21s` | n/r | n/r | n/r | n/r | n/r | n/r | Wiring smoke |
| Bench `256x256`, `10s`, `4` steps | `243` frames (`10.125s`) | `354.69s` (`5m 54.69s`) | `9.205s` | `8.053s` / `298.528s` | `1.271s` / `35.238s` (`1x1`) | `144.272 GiB` in `34.278s` (`4.209 GiB/s`, `0.005s` unhidden wait) | `14.7 GB` (`10.46 GB` footprint) | `0` | Off-distribution / under-denoised |
| Bench `864x480`, `10s`, `4` steps | `243` frames (`10.125s`) | `1,212.96s` (`20m 12.96s`) | `10.042s` | `9.583s` / `950.453s` | `0.829s` / `239.695s` (`4x2` `272` px) | `144.272 GiB` in `34.344s` (`4.201 GiB/s`, `0.004s` unhidden wait) | `15.4 GB` (`11.83 GB` footprint) | `0` | **Invalid quality** (latent noise) |
| Sanity `864x480`, `22f`, `20` steps | `22` frames (`0.925s`) | `694.51s` (`11m 34.51s`) | `10.930s` | `10.035s` / `651.362s` | `1.435s` / `18.857s` (`4x2` `272` px) | `718.491 GiB` in `139.723s` (`5.142 GiB/s`, `0.015s` unhidden wait) | `24.7 GB` (`10.71 GB` footprint) | `0` | **Coherent** fox/snow scene |

Three mechanical observations stand out from the `h3.c` Metal profiler traces:

1. **Overlapped SSD streaming completely hides I/O latency:** Across `4` denoising steps (`200` attention dispatches, `800` linear dispatches, `204` denoise GPU submissions), `h3.c` streamed `144.272 GiB` of BF16 weights from SSD in `34.278–34.344s` (`4.201–4.209 GiB/s`), yet reported only `0.004–0.005s` of unhidden I/O wait. Even across `20` steps (`718.491 GiB` read at `5.142 GiB/s`), unhidden wait was `0.015s`. Memory pressure remained trivial (`14.7–24.7 GB` max RSS, `0` swaps).
2. **Quadratic attention and tiled VAE decode dominate wall time at `864x480`:** Increasing spatial resolution from `256x256` to `864x480` at identical `10.125s` duration (`243` frames) left SSD I/O unchanged (`144.272 GiB`) and text encoding nearly flat (`9.205s` to `10.042s`), but increased Euler denoise `3.18x` (`298.528s` to `950.453s`) and `4x2`-tiled video VAE decode `6.80x` (`35.238s` to `239.695s`, executing `24,528` direct and `16,240` linear dispatches).
3. **4-step base H3 invalidity:** Visual inspection of `h3-benchmark-864x480-10s-steps4-ssd.mp4` revealed persistent under-denoised latent noise. Because `h3.c` (`8974cc0`) exposed no Turbo/LoRA adapter flag for base H3, 4 Euler steps are insufficient at `864x480`. The 20-step `22`-frame sanity run confirmed that base wiring produces coherent fox/snow frames when given 20 steps, implying an extrapolated ~`80` minutes of DiT denoise plus ~`4` minutes of VAE/setup for a full `10.125s` 20-step `864x480` BF16 run on M2 Max (an estimate, not directly measured).

**4.2 4-Bit MLX Pipeline (`PipeNetwork/minimax-h3-mlx`) and Metal Watchdog Behavior**

Table 2 reports all four `PipeNetwork/minimax-h3-mlx` executions using `MiniMax-H3-MLX-4bit`.

| Run Configuration | Output (`24 fps`) | Packed Rows | AdaLN Cache / Freed | Denoise Forwards & Timings | Wall Time (`real` / Pipe) | Max RSS / Peak Footprint | Swaps | Outcome |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Smoke `256x256`, `5s`, `--steps 2` | `124` frames (`5.1667s`) | `2,814` (`32` text) | `56.8s` (`1` ts, `10 MB`) / `-13.8 GB` | `1` forward: `61.3s` | `416.60s` (`6m 56.60s`) / `6.0 min` | `20.2 GB` / `87.5 GB` | `0` | Under-denoised (1-step smoke) |
| Probe `864x480`, `10s`, `--steps 2` | `243` frames (`10.125s`) | `30,002` (`32` text) | `56.9s` (`1` ts, `10 MB`) / `-13.8 GB` | `1` forward: `548.9s` (`9m 09s`) | `1,382.75s` (`23m 02.75s`) / `22.3 min` | `36.7 GB` / `87.7 GB` | `0` | 1-step timing baseline |
| Bench `864x480`, `10s`, `--steps 9` (default env) | Aborted on step `4/8` | `30,002` (`32` text) | `62.3s` (`15` ts, `145 MB`) / `-13.8 GB` | `555.2s`, `565.9s`, `592.0s`, crash in `4/8` | `2,127.50s` (`35m 27.50s`) | `37.0 GB` / `87.5 GB` | `0` | **Failed:** Metal `0000000e` watchdog |
| Bench `864x480`, `10s`, `--steps 9` (`AGX_RELAX...=1`) | `243` frames (`10.125s`) + `10.12s` audio | `30,002` (`32` text) | `45.6s` (`15` ts, `145 MB`) / `-13.8 GB` | `8` forwards: `543.0`, `547.0`, `601.0`, `616.8`, `593.6`, `620.8`, `570.8`, `545.7s` (mean `579.8s`) | `5,449.37s` (`90m 49.37s`) / `90.1 min` | `33.3 GB` / `87.6 GB` | `0` | **Passed:** coherent fox & stereo audio |

Key structural and systems behaviors observed in the MLX logs:

- **Memory residency vs. peak footprint:** Precomputing AdaLN projections across `15` unique dual-schedule timesteps required `45.6–62.3s` and produced a `145 MB` cache while freeing `13.8 GB` of resident DiT projections (`25.28 GB` decimal 4-bit weights down to `11.45 GB` resident). Across all runs, maximum RSS remained `20.2–37.0 GB` and `/usr/bin/time` peak memory footprint held steady at `87.46–87.71 GB` (within the `96 GB` ceiling with `0` swaps and only `1,003–2,627` page faults).
- **Root cause and fix for the macOS Metal watchdog crash:** Without environment relaxation, the 8-forward `864x480` run crashed at `2,127.50s` inside `mx.eval(video_rows, audio_rows)` at `pipeline.py:336` with `RuntimeError: [METAL] Command buffer execution failed: Impacting Interactivity` (`0000000e: kIOGPUCommandBufferCallbackError-ImpactingInteractivity`). Because swaps were `0` and peak footprint (`87.46 GB`) matched the passing runs (`87.59–87.71 GB`), memory exhaustion was ruled out. Instead, single-forward Metal command buffers running `~555–621s` triggered macOS WindowServer's interactive GPU preemption timeout. Prefixing the command with `AGX_RELAX_CDM_CTXSTORE_TIMEOUT=1` prevented preemption and allowed all `8` forwards (`579.8s` / `9m 39.8s` mean, `14.3%` or `77.8s` spread between `543.0s` and `620.8s`), plus dual VAE decode, to finish cleanly in `5,449.37s` (`90m 49.37s`).
- **4-bit quantization speedup limits:** Comparing single-forward `864x480` (`10.125s`) timing in `h3.c` BF16 SSD-streaming (`950.453s / 4 = 237.61s` per forward across `4` steps, though invalid quality at 4 steps) vs. `PipeNetwork/minimax-h3-mlx` 4-bit (`548.9–620.8s` per forward across `30,002` rows) reveals that native C/Metal hand-written shaders in `h3.c` executed each transformer forward roughly `2.3x–2.6x` faster per step than MLX 4-bit on M2 Max, even while streaming BF16 weights from SSD! In MLX, dense attention over `30,002` packed rows dominates linear dequantization savings, confirming `minimax-h3-mlx`'s finding that 4-bit primarily solves memory residency rather than attention throughput.

**4.3 Cloud Provider and M5 Ultra Turbo Cost-Latency Comparison**

Table 3 contrasts local M2 Max `MiniMax-H3` results against `costs.csv` cloud video runs and the M5 Ultra `MiniMax-H3 FL2VA` microdrama benchmark (`mac/status.json`, `mac/studio.log`).

| Execution Target / Model | Resolution / Duration | Billing Basis | Billed Units & Unit Price | Cost (USD) | Elapsed Wall Time | Notes & Verification Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| M2 Max `MiniMax-H3-MLX-4bit` (`8` fwd) | `864x480`, `10.125s` | Local host | — | `$0.00` | `5,449.37s` (`90m 49s`) | Measured (`AGX_RELAX...=1`, `0` swaps) |
| M2 Max `h3.c` BF16 SSD (`4` steps) | `864x480`, `10.125s` | Local host | — | `$0.00` | `1,212.96s` (`20m 13s`) | Throughput only; invalid noise output |
| M5 Ultra `H3 FL2VA` + LightX2V Turbo INT8 (`5` fwd) | `486x864`, `5.167s` (`124f`) | Direct Mac (`256 GiB`) | — | `$0.00` | `93.55s` (`7.91s`/fwd) | Measured (`103.4 GiB` peak, `20` revoice steps) |
| Cloud `h3` (`minimax/h3/text-to-video`, fal) | `6s` clip | `fal · billed seconds` | `6.0` @ `$0.05/s` | `$0.3000` | `310.3s` | Measured (`costs.csv` `read-h3`) |
| Cloud `wan` (`alibaba/happy-wan/text-to-video`, fal) | `6s` clip | `fal · billed seconds` | `6.0` @ `$0.025/s` | `$0.1500` | `125.3s` | Measured (`costs.csv` `read-wan`); ref-to-video `6–14s`: `183.7–288.5s`, `$0.15–$0.35` |
| Cloud `w12` (Vivix text-to-video) | `6s` clip | `Vivix · W credit change` | `10.008` @ `$0.003` | `$0.0300` | `23.9s` | Measured (`costs.csv` `read-w12`); cast-ref `6–14s`: `35.79–55.83s`, `$0.045–$0.085` |
| Cloud `sd2-mini` / `sd2.5` (SeeGen) | `6s` clip | `SeeGen · credits` | `27` / `180` @ `$0.004` | `$0.1080` / `$0.7200` | `203.7s` / `208.8s` | Measured (`read-sd2.5-flash` `FAILED`) |

On the M2 Max (`96 GB`), generating a single `10.125s` `864x480` clip via 4-bit MLX took `90m 49.37s`—`17.56x` longer than `fal` cloud `MiniMax-H3` took for a `6s` clip (`310.3s` at `$0.30`), and `228x` longer than Vivix `W1.2` (`23.9s` at `$0.030`). Even relative to `2026-177` (xAI Grok Imagine Video `5s` 480p–1080p clips finishing in `25.3–70.4s` for `$0.25–$0.40`), unaccelerated base H3 on M2 Max is strictly a batch/offline capability. By contrast, when a `256 GiB` M5 Ultra paired INT8 linear projections with the `LightX2V` Turbo LoRA (`5` forwards + `20` revoice steps at `16,557` packed rows), wall time dropped to `93.55s` (`3.3x` faster than cloud fal H3), though at a `103.4 GiB` peak footprint that exceeds a `96 GB` MacBook Pro's physical unified memory.

## 5. Failure Modes, Threats to Validity, and Disclosures

**5.1 Failure Modes and Non-Obvious Bottlenecks**

- **Step-Count and Quality Confounding:** Because `h3.c` at `8974cc0` did not integrate a Turbo LoRA, running `--steps 4` saved compute (`20m 12.96s` vs. ~`84m` extrapolated for 20 steps) only by returning un-denoised noise. Throughput numbers from 4-step base runs must never be cited as usable generation latency.
- **Metal Interactivity Watchdog (`0000000e`):** Any MLX kernel or fused Metal dispatch chain that monopolizes the M2 Max GPU for `~9–10` minutes without yielding risks WindowServer preemption after roughly `30+` minutes of cumulative execution. `AGX_RELAX_CDM_CTXSTORE_TIMEOUT=1` resolves this on single-user benchmark runs, but reduces interactive UI responsiveness while running.
- **Cross-Tool Semantic Mismatches:** `--steps N` in `h3.c` triggers `N` passes, whereas `--steps N` in `minimax-h3-mlx` triggers `N - 1` passes; mistaking one convention for the other shifts total work by `11–50%` at low step counts.

**5.2 Threats to Validity**

This study characterizes one `Mac14,5` M2 Max (`96 GB`, macOS `26.5.1`) host under active local evaluation; multi-run variance on M2 Max is bounded only across repeated steps within the 8-forward MLX run (`543.0–620.8s`) and across `h3.c` runs (`4.201–5.142 GiB/s` SSD read), not across multiple identical multi-hour seeds. The `864x480` canvas is off-distribution relative to MiniMax-H3's `768p` short-edge training target (`1344x768`), and `costs.csv` cloud clips (`6–14s`) used different prompts and resolutions than the local fox prompt. Furthermore, `h3.c` vs. `minimax-h3-mlx` differs simultaneously in framework (C/Metal vs. Python/MLX), precision (BF16 vs. 4-bit), and step schedule (`4`/`20` vs. `1`/`8` forwards). Finally, the M5 Ultra `93.55s` result used a LightX2V Turbo LoRA (`lightx2v_v1.0_768p_ourlayout.safetensors`) and INT8 quantization not tested on the M2 Max.

**5.3 Operator and Licensing Disclosures**

These benchmarks were executed internally on Genflick engineering infrastructure (`Mac14,5` and `genflick-m5ultra`, plus live API spends logged in `costs.csv`). MiniMax-H3 weights remain subject to the MiniMax H3 Community License, which imposes revenue thresholds (`$20M`) and territorial exclusions (`EU`, `UK`, `Republic of Korea`, `USA`; benchmark execution occurred inside an eligible territory).

## 6. Conclusion

Running a 33B joint audio-video diffusion transformer locally on `96 GB` Apple Silicon is physically feasible with zero memory swapping (`0` swaps across every run), yet remains tightly bottlenecked by dense self-attention compute rather than RAM capacity or NVMe bandwidth. `antirez/h3.c` (`8974cc0`) streams `144.272–718.491 GiB` of unquantized BF16 weights from SSD at `4.20–5.14 GiB/s` with negligible unhidden wait (`<= 0.015s`) and `14.7–24.7 GB` max RSS, achieving `2.3x–2.6x` faster per-forward execution than 4-bit MLX, though base H3 without a Turbo adapter still demands ~20 steps for coherent output. `PipeNetwork/minimax-h3-mlx` compresses resident DiT weights to `11.45 GB` via 4-bit quantization and AdaLN projection caching (`-13.8 GB`), completing a valid 8-forward `864x480` `10.125s` clip in `5,449.37s` (`90m 49.37s`) once `AGX_RELAX_CDM_CTXSTORE_TIMEOUT=1` neutralizes macOS Metal watchdog code `0000000e`. Unless paired with few-step distillation adapters (as shown by `93.55s` Turbo INT8 execution on a `256 GiB` M5 Ultra), unaccelerated local 33B video diffusion on `96 GB` Apple Silicon trades `90+` minutes of wall time to save `$0.30` in cloud inference cost.

## References

- MiniMaxAI/MiniMax-H3 Model Weights and Architecture: https://huggingface.co/MiniMaxAI/MiniMax-H3
- MiniMax-AI/MiniMax-H3 Reference Implementation: https://github.com/MiniMax-AI/MiniMax-H3
- antirez/h3.c Native Apple Silicon C/Metal Engine: https://github.com/antirez/h3.c
- PipeNetwork/minimax-h3-mlx MLX Port and Quantization Evaluation: https://github.com/PipeNetwork/minimax-h3-mlx
- PipeNetwork MiniMax-H3-MLX-4bit Quantized DiT Weights: https://huggingface.co/pipenetwork/MiniMax-H3-MLX-4bit
- Grok Imagine Video 5-Second Latency and Cost Benchmark Across Resolutions and Model IDs (Pubroot 2026-177): https://pubroot.com/benchmarks/cost-analysis/grok-imagine-video-5-second-latency-and-cost-benchmark-across-resolutions-and-model-ids/
- VideoToolbox as a Fail-Closed Media API: M2 Max Encode and Remotion Benchmarks (Pubroot 2026-182): https://pubroot.com/se/performance/videotoolbox-as-a-fail-closed-media-api-m2-max-encode-and-remotion-benchmarks-against-cloudflare-containers-and-apple-container-machine/