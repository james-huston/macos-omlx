# Story 002: Evaluate coding-specialist models for Hermes / agent workloads

## Status

InProgress

<!-- Draft -> Approved -> InProgress -> Review -> Done. Keep docs/stories/README.md table in sync. -->

## Story

**As a** developer using Hermes (and other agents) against this Mac Studio through LiteLLM,
**I want** to evaluate a short list of coding-specialist MLX models that we do not already host,
**so that** we can pick one or two to add to `models.yaml` (worker and/or alternate brain) with
measured smoke, tool-use, and real coding-task results — without oversubscribing 128 GB unified memory.

## Context / Why

- Current hosted stack (story 001): pinned `gpt-oss-120b` + `qwen35-35b-a3b` + embedding; unpinned
  alt brain `qwen35-122b-a10b`. Strong general/agent models, but no **coding-specialist** lane.
- Buddy recommendation: GLM family for coding. Full GLM-4.6 / 4.7 / 5.x do **not** fit 128 GB
  (~185 GB+ at 4-bit). Practical GLM picks: **Flash** (worker-sized) and **Air** (brain-sized).
- Separate coding gap: **Qwen3-Coder** line (Coder-Next + Coder-30B-A3B) is repeatedly recommended
  for local coding agents on Apple Silicon and is not in our manifest.
- Explicitly **out of scope for this story’s shortlist:** Devstral Small 2 (strong code, weak tool
  calling — poor Hermes fit), MiniMax M2.5 / full GLM flagships / Qwen3-Coder-480B (too large).

### Shortlist (test these)

| Priority | Manifest name (proposed) | HF repo | Role to evaluate | Rough resident size | Notes |
|----------|--------------------------|---------|------------------|---------------------|-------|
| Must | `qwen3-coder-next` | `mlx-community/Qwen3-Coder-Next-4bit` | coding brain / alt | ~45 GB (verify) | Top MLX coding-agent candidate; optional 6bit later |
| Should | `qwen3-coder-30b` | `mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit` | coding worker | ~18 GB (verify) | Compare vs pinned `qwen35-35b-a3b` |
| Should | `glm47-flash` | `mlx-community/GLM-4.7-Flash-4bit` | coding worker | ~17–20 GB (verify) | Buddy family; battlemage already has GGUF flash variants |
| Should | `glm45-air` | `mlx-community/GLM-4.5-Air-4bit` | coding brain / alt | ~60 GB (verify) | Compare vs `gpt-oss-120b` / Coder-Next |
| Follow-up | `aris-38-27b` | `YourAris/Aris-3.8-27B-MLX-8bit` | coding worker | ~28 GB | Arete/Qwen3.8 coding-agent FT (2026-11-20) |
| Follow-up | `muse-glimmer-30b` | `mlx-community/Muse-Glimmer-30B-4bit` | worker / VLM | ~18 GB | Meta dense VLM (2026-11-20) |
| Follow-up | `gemma4-12b` | `mlx-community/gemma-4-12B-it-4bit` | worker / VLM | ~12 GB | Gemma 4 12B IT (2026-11-23) |
| Follow-up | `gemma4-31b` | `mlx-community/gemma-4-31b-it-4bit` | worker / VLM | ~18 GB | Gemma 4 31B IT (~17 GB disk; 2026-11-23) |

Optional follow-up (not required to close this story): `GLM-4.7-Flash-8bit` if 4bit quality is soft
but tool-use passes; `Qwen3-Coder-Next-6bit` if 4bit quality is soft and RAM allows after unload.

## Acceptance Criteria

1. Shortlist models are documented in `models.yaml` as **candidates** (`enabled: false`) or
   temporarily enabled for evaluation, with verified HF `repo` ids, `est_mem_gb`, roles, and notes
   that they must not violate the dual-brain pin rule.
2. Each shortlist model can be downloaded via `make models-apply` (or an explicit one-model apply
   path) without breaking the existing pinned stack’s budget check when left disabled / unpinned.
3. For each downloaded model: smoke via `make test-models MODELS='…'` succeeds when that model is
   loadable (unload conflicting pinned brain first for Air / Coder-Next if needed).
4. For each downloaded LLM: `make tool-use MODELS='…'` (or `./tests/tool_use/run.sh`) records
   agentic-scale + required_tool_choice outcomes in the story Completion Notes (same style as 001).
5. Side-by-side **coding task** notes (Hermes or equivalent) comparing at least:
   - coding worker lane: Flash and/or Coder-30B vs current `qwen35-35b-a3b`
   - coding brain lane: Coder-Next and/or Air vs current `gpt-oss-120b` (one at a time)
6. Bench numbers captured for survivors (`make bench MODELS='…'` after appropriate unload) and
   optionally written back with `UPDATE_MANIFEST=1`.
7. Decision recorded in Completion Notes: **promote / keep candidate / drop** per model, with
   residency plan (pin vs TTL, what to unpin).
8. LiteLLM: only promoted models get a durable sync (`make sync-litellm`); candidates may be synced
   temporarily for Hermes tests then removed or left disabled. Public names use
   `LITELLM_MODEL_PREFIX` (no hostnames hardcoded in tracked files).
9. Hermes / app-config templates updated only if a model is promoted (use
   `${LITELLM_MODEL_PREFIX}…` placeholders; regenerate with `make app-configs`).
10. Story status moves Draft → … → Review with README table updated; no secrets or internal
    hostnames committed.

## Tasks / Subtasks

- [x] Confirm HF ids + on-disk / resident sizes for the shortlist; fill `est_mem_gb` (AC: 1, 2)
  - [x] `Qwen3-Coder-Next-4bit` (~42G disk / ~44 GB est)
  - [x] `Qwen3-Coder-30B-A3B-Instruct-4bit` (~16G disk / ~17 GB est)
  - [x] `GLM-4.7-Flash-4bit` (~16G disk / ~17 GB est)
  - [x] `GLM-4.5-Air-4bit` (~56G disk / ~59 GB est)
- [x] Add shortlist entries to `models.yaml` (enabled, unpinned TTL) (AC: 1)
- [x] Download + Admin reload/settings; never pin two brains (AC: 2, 3)
  - [x] Workers (Flash, Coder-30B) with current pinned stack still up
  - [x] Brains (Coder-Next, Air): unpin/unload `gpt-oss-120b` before load
- [x] Smoke + tool-use suite per model; paste results into Completion Notes (AC: 3, 4)
- [x] Coding challenge matrix (idempotent ledger + hidden pytest) (AC: 5)
- [x] Quick bench survivors (`QUICK=1`); decode_tps noted in yaml (AC: 6)
- [ ] Write final promote/drop decision after Hermes matrix (AC: 7) — provisional below
- [x] Synced all four to LiteLLM for Hermes trials (AC: 8); templates unchanged until promote (AC: 9)
- [ ] Update this story + `docs/stories/README.md` to Review after Hermes matrix (AC: 10)

## Dev Notes

### Memory / residency (128 GB)

From `models.yaml` budget rules:

- Pinned today ≈ 63 + 20 + 1 + reserved/KV headroom — dual **pinned** brains are forbidden.
- Coding **workers** (~18–20 GB) can usually coreside with the current pinned stack.
- Coding **brains** (~45–60 GB) need the primary brain unloaded (same pattern as `qwen35-122b-a10b`).
- Wired limit is already raised on this host; still watch oMLX 507 / dynamic ceiling errors.

### Commands

```bash
# After editing models.yaml
make models-apply DRY_RUN=1
make models-apply

# Smoke (adjust names to manifest `name:`)
make test-models MODELS='glm47-flash qwen3-coder-30b'
# After unpin/unload gpt-oss:
make test-models MODELS='qwen3-coder-next glm45-air'

make tool-use MODELS='…'
make bench MODELS='…'
make sync-litellm DRY_RUN=1 && make sync-litellm   # only when ready
make app-configs
```

Unpin / unload primary brain via oMLX Admin UI or Admin API (`is_pinned: false` then unload)
before loading Air / Coder-Next. Re-pin `gpt-oss-120b` when evaluation is done unless the
decision is to replace it.

### Comparison baselines

| Lane | Baseline already hosted |
|------|-------------------------|
| Worker / fast coding | `qwen35-35b-a3b` |
| Brain / agent coding | `gpt-oss-120b` (and optionally `qwen35-122b-a10b`) |

### Skip list (document, do not download in this story)

- Full `GLM-4.6` / `GLM-4.7` / `GLM-5.x` — do not fit 128 GB
- Devstral Small 2 — tool-calling too weak for Hermes
- Distill / abliterated Flash forks — evaluate only after baseline Flash

### References

- HF: [Qwen3-Coder-Next-4bit](https://huggingface.co/mlx-community/Qwen3-Coder-Next-4bit),
  [Qwen3-Coder-30B-A3B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit),
  [GLM-4.7-Flash-4bit](https://huggingface.co/mlx-community/GLM-4.7-Flash-4bit),
  [GLM-4.5-Air-4bit](https://huggingface.co/mlx-community/GLM-4.5-Air-4bit)
- Sibling patterns: story 001 Completion Notes; `models.yaml` dual-brain rule; LiteLLM prefix +
  `make app-configs` templates

### Testing

- Automated: `make test-models`, `./tests/tool_use/run.sh`, `make bench`
- Manual: one fixed Hermes coding task (multi-file edit + tools) per model under test
- Regressions: existing pinned models still smoke OK after evaluation; LiteLLM foreign/unowned
  models untouched

## Change Log

| Date | Version | Description | Author |
|------|---------|-------------|--------|
| 2026-11-16 | 0.1 | Initial draft — shortlist Qwen3-Coder + GLM Flash/Air | James / Auto |
| 2026-11-16 | 0.2 | Downloads, smoke, tool-use, quick bench; LiteLLM sync; provisional lean | Auto |
| 2026-11-16 | 0.3 | Idempotent-ledger coding eval harness + four-model scorecard | Auto |
| 2026-11-17 | 0.4 | Added gpt-oss-120b ledger baseline (13/13); harness skip-unload for self | Auto |
| 2026-11-20 | 0.5 | Added Aris-3.8-27B + Muse Glimmer 30B; ledger 13/13 both; LiteLLM sync | Auto |
| 2026-11-23 | 0.6 | Added Gemma 4 12B+31B IT; ledger 13/13 both; LiteLLM sync | Auto |
| 2026-11-24 | 0.7 | DFlash/DFlash2 coding A/B across all compatible models; docs + helper script | Auto |

## Dev Agent Record

### Completion Notes

**2026-12-01 — Qwen3.8-Flash-Next on oMLX (oQ4e-mtp) vs Strata**

Downloaded `Jundot/Qwen3.8-Flash-Next-oQ4e-mtp` (~100 GB). LiteLLM:
`bingc-studio5-qwen38-flash-next`. Spike: `docs/spikes/2026-12-01-qwen38-flash-next-omlx.md`.

| Runtime | Ledger | Decode | Notes |
|---------|--------|-------:|-------|
| **Strata** UD-Q4_K_XL + DFlash2 | 13/13 | **~151** | peak |
| **oMLX** oQ4e-mtp + Lightning MTP | 13/13 | **~60** | PLE forced SSD mmap (~2.5× slower warning) |

Same quality on the ledger; Strata wins speed on 128 GB. oMLX still the multi-model host;
Flash-Next there is usable but not a Strata replacement at this memory tier.

**2026-11-25 — Qwen3.8-Flash-Next on Strata (UD-Q4_K_XL + DFlash2)**

Same spike pattern as Hy4. `strata launch --family unsloth --model UD-Q4_K_XL` on `:8080`
(engine auto-bumped to 0.1.69). Probe: `scripts/flash-next-strata-probe.sh`.
Details: `docs/spikes/2026-11-25-qwen38-flash-next-strata.md`.

| Check | Result |
|-------|--------|
| Smoke | PASS (`OK`) |
| Ledger | **13/13 PASS** |
| Decode | **~150.8 tok/s** (DFlash2 accept ~94%) |
| Wall | ~18.2 s / 1070 completion tokens |

Fastest perfect-ledger decode on this Studio so far (beats Hy4 ~109 and oMLX Inkling/Qwen
lanes). Keep as Strata-only candidate; stop oMLX large residents while serving.

**2026-11-25 — Inkling 2 Mini (oQ4e + DSpark MTP)**

oMLX upgraded to **0.8.3**. Downloaded `mlx-community/Inkling-2-Mini-oQ4e-mtp` (~16 GB incl.
bundled `mtp.safetensors`). Auto-selected speculative backend = **DSpark** (`mtp_enabled`).
LiteLLM: `bingc-studio5-inkling2-mini`. Spike: `docs/spikes/2026-11-25-inkling2-mini.md`.

| Model | HF repo | Disk | Ledger | Gen | Decode |
|-------|---------|------|--------|-----|--------|
| `inkling2-mini` | `mlx-community/Inkling-2-Mini-oQ4e-mtp` | ~16 GB | **13/13 PASS** | ~43s | ~79.6 tok/s (MTP accept ~74–95%) |

Competitive mid-size VLM/worker; keep unpinned TTL.

**Reasoning-effort sweep** (`scripts/inkling-effort-ab.sh`, all 13/13): **0.3 best latency**
(~16s / 1620 toks / ~101 tok/s); 0.0 ~48s; 0.7 ~62s; default **0.9** burned 16k toks
(`finish=length`) before code landed in `reasoning_content`. Prefer explicit ~0.3 for coding
worker defaults rather than template default 0.9.

**2026-11-24 — DFlash / DFlash2 coding A/B**

Downloaded matching `z-lab/*-DFlash*` drafts into `~/.omlx/dflash-drafts/` and measured
off vs on decode on the ledger task. Details: `docs/spikes/2026-11-24-dflash-coding-ab.md`,
`scripts/dflash-coding-ab.sh`, `generated/dflash-ab/results.jsonl`.

| Model | Off→On tok/s | Speedup | On ledger |
|-------|--------------|---------|-----------|
| `aris-38-27b` | 18.2 → **70.9** | **3.90×** | 13/13 |
| `muse-glimmer-30b` | 31.2 → 52.6 | 1.69× | 13/13 |
| `gemma4-31b` | 26.0 → 42.6 | 1.64× | 13/13 |
| `qwen35-122b-a10b` | 83.3 → 119.4 | 1.43× | 13/13 |
| `qwen35-35b-a3b` | 150.9 → 215.6 | 1.43× | 9/13 (regress) |
| `gemma4-12b` | 62.2 → 78.0 | 1.25× | 13/13 |
| `qwen3-coder-30b` | 129.5 → 133.4 | ~1.03× | 13/13 this ON / flaky OFF |

**Lean:** keep DFlash2 on **Aris** (and strongly consider Muse / Gemma 31B / Qwen3.5-122B).
Re-check Qwen3.5-35B before defaulting DFlash (speed up, ledger fail this pass).
gpt-oss / GLM / Coder-Next remain non-compatible on this oMLX build.

**2026-11-23 — Gemma 4 12B + 31B IT**

Downloaded + `/admin/api/reload` → aliases applied. LiteLLM:
`bingc-studio5-gemma4-12b`, `bingc-studio5-gemma4-31b`.

| Model | HF repo | Disk | Ledger | Gen |
|-------|---------|------|--------|-----|
| `gemma4-12b` | `mlx-community/gemma-4-12B-it-4bit` | ~6.3 GB | **13/13 PASS** | ~22s |
| `gemma4-31b` | `mlx-community/gemma-4-31b-it-4bit` | ~17 GB | **13/13 PASS** | ~56s |

Both unpinned TTL VLMs (`type: vlm`, `supports_vision: true`). 12B is the fastest
perfect-ledger worker so far after Coder-Next / gpt-oss; 31B sits with Aris speed-wise.

**2026-11-20 — Aris 3.8-27B + Muse Glimmer 30B**

Downloaded + Admin reload → aliases applied. LiteLLM:
`bingc-studio5-aris-38-27b`, `bingc-studio5-muse-glimmer-30b`.

| Model | HF repo | Disk | Smoke | Ledger | Gen |
|-------|---------|------|-------|--------|-----|
| `aris-38-27b` | `YourAris/Aris-3.8-27B-MLX-8bit` | ~27 GB | OK | **13/13 PASS** | ~64s |
| `muse-glimmer-30b` | `mlx-community/Muse-Glimmer-30B-4bit` | ~18 GB | OK | **13/13 PASS** | ~149s |

Both run as unpinned TTL workers (thinking disabled in ledger harness). Aris is the faster
coding-agent lane of the two; Glimmer is slower but still clears the challenge and adds VLM.

**Provisional lean (updated):** worker coding lane now has two perfect ledger survivors —
prefer **`aris-38-27b`** over Flash/Coder-30B for dense mid-size coding; keep Glimmer as
optional VLM/worker. Brain lane unchanged (`qwen3-coder-next` / `gpt-oss-120b`).

**2026-11-16 — automated eval on Studio**

Downloads + `/admin/api/reload` → 8 models discovered. Aliases applied via `make models-apply NO_DOWNLOAD=1`.
LiteLLM: added `bingc-studio5-{qwen3-coder-next,qwen3-coder-30b,glm47-flash,glm45-air}`.
Primary `gpt-oss-120b` re-pinned after brain tests.

| Model | Smoke | Agentic-scale | required_tool_choice | parallel | Decode @1k | Notes |
|-------|-------|---------------|----------------------|----------|------------|-------|
| `qwen3-coder-30b` | OK | PASS | FAIL | PASS | ~146 tok/s | Concurrency@2 ~flat (0.95×) |
| `glm47-flash` | OK | PASS | FAIL | PASS | ~110 tok/s | Concurrency@2 ~1.4× |
| `qwen3-coder-next` | OK | PASS | FAIL | PASS | ~106 tok/s | Needs gpt-oss unloaded; prefix-cache −92% TTFT |
| `glm45-air` | OK | PASS | FAIL | PASS | ~59 tok/s | Slower brain; needs gpt-oss unloaded |

`required_tool_choice` FAIL matches existing gpt-oss / qwen35 workers — mark `supports_tool_choice: false`.

**Provisional promote lean (pending Hermes coding matrix):**
- Brain lane: prefer **`qwen3-coder-next`** over Air (speed + coding-specialist).
- Worker lane: **`glm47-flash`** if concurrency matters; **`qwen3-coder-30b`** if Qwen-family consistency / peak single-stream speed.
- Air: keep as optional alt or drop if Hermes matrix doesn’t beat Coder-Next.

**Coding challenge (2026-11-16 / 2026-11-17):** mid-level *idempotent ledger* (`tests/coding_eval/`).
Hidden oracle: 13 pytest cases. Model must emit `ledger.py` only; we score it.

| Model | Result | Notes |
|-------|--------|-------|
| `qwen3-coder-next` | **13/13 PASS** | Clean; ~20s gen |
| `gpt-oss-120b` | **13/13 PASS** | Clean; ~25s gen (baseline primary brain; 2026-11-17) |
| `aris-38-27b` | **13/13 PASS** | Clean; ~64s gen (2026-11-20; Arete/Qwen3.8 coding-agent FT) |
| `muse-glimmer-30b` | **13/13 PASS** | Clean; ~149s gen (2026-11-20; dense VLM worker) |
| `gemma4-12b` | **13/13 PASS** | Clean; ~22s gen (2026-11-23; Gemma 4 12B IT VLM) |
| `gemma4-31b` | **13/13 PASS** | Clean; ~56s gen (2026-11-23; Gemma 4 31B IT VLM) |
| `qwen38-flash-next` (Strata) | **13/13 PASS** | ~18s gen / **~151 tok/s** (2026-11-25; UD-Q4_K_XL + DFlash2) |
| `inkling2-mini` | **13/13 PASS** | Clean; ~43s gen (2026-11-25; oQ4e + DSpark MTP ~80 tok/s) |
| `qwen35-35b-a3b` | **13/13 PASS** | Clean; ~21s gen (2026-11-24 baseline; DFlash ON later 9/13) |
| `qwen35-122b-a10b` | **13/13 PASS** | Clean; ~35s gen (2026-11-24) |
| `glm45-air` | **13/13 PASS** | Clean; ~78s gen |
| `qwen3-coder-30b` | 4–9/13 FAIL | Flaky across runs; DFlash ON cleared 13/13 once (2026-11-24) |
| `glm47-flash` | 4/13 FAIL* | First run: thinking burned 4096 tokens (PARSE_FAIL). Retry w/ thinking off: code emitted but missing `__init__` (`_idempotency_store`) |

\*Flash / Aris / Muse / Gemma / Qwen need `chat_template_kwargs.enable_thinking=false` (wired into `run_eval.py`).

**Provisional promote lean (updated):**
- Brain: **`qwen3-coder-next`** still strong; **`qwen35-122b-a10b`** clears ledger and gains ~1.4× with DFlash. Keep gpt-oss as general pinned brain.
- Worker: with DFlash2, **`aris-38-27b`** jumps to ~71 tok/s (best dense mid-size). **`gemma4-12b`** remains the small fast lane; Muse/Gemma31 benefit from DFlash. Flash/Coder-30B remain secondary.
- Still open: final promote/drop + Hermes live smoke if desired (AC 7).

### File List

- `models.yaml` (shortlist + Aris/Glimmer/Gemma enabled + measured sizes)
- `docs/spikes/2026-11-24-dflash-coding-ab.md`, `scripts/dflash-coding-ab.sh`
- `docs/stories/002-evaluate-coding-models.md`, `docs/stories/README.md`
- `tests/coding_eval/` (PROMPT, hidden tests, `run_eval.py`)
- `benchmarks/results/2026-11-16-host.jsonl`

## QA Results
