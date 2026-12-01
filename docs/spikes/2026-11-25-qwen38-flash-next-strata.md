# Spike: Qwen3.8-Flash-Next via Strata (UD-Q4_K_XL) on Studio M5 Max 128 GB

## Status

Done — downloaded, served on `:8080`, smoke + ledger **13/13 PASS**.

## Why

Hy4-Flash on Strata already cleared the coding ledger (~109 tok/s decode, 13/13).
**Qwen3.8-Flash-Next** is the higher-profile Flash-Next / Qwen4-arch preview in the
same Strata lane (125B MoE / ~6B active + n-gram + MTP/DFlash2). On 128 GB, Unsloth
**UD-Q4_K_XL** is the quality/speed default that should stay Metal-resident.

Goal: smoke + hidden ledger vs Hy4 Strata and our oMLX workers (Inkling / Qwen3.5-122B).

## Setup

- Hardware: Apple M5 Max, 128 GB unified memory
- Engine: Strata Terminal 0.2.20 → engine **0.1.69** macos-arm64-metal (auto-updated on launch)
- Family / model: `unsloth` / `UD-Q4_K_XL` → `unsloth/Qwen3.8-Flash-Next-GGUF`
- Drafter: **DFlash2** auto (`qwen3.8-flash-next-dflash2…pack`, 0.34 GB)
- Data dir: `~/strata-models` (alongside Hy4 packs)
- Model id: `qwen3.8-flash-next-unsloth-ud-q4_k_xl`
- Serve: `http://127.0.0.1:8080` (DFlash2 forces `--parallel 1`)
- oMLX stopped during this spike to free unified memory

## Commands

```bash
strata launch --stop 2>/dev/null || true
# free oMLX residents if needed
pkill -9 -f omlx-server || true

strata launch \
  --family unsloth --model UD-Q4_K_XL \
  --context 128k --vision off \
  --drafting auto --mtp on \
  --tune skip --access local --port 8080 \
  --data-dir ~/strata-models --yes --no-tui

./scripts/flash-next-strata-probe.sh
# or: STRATA_MODEL=qwen3.8-flash-next-unsloth-ud-q4_k_xl ./scripts/flash-next-strata-probe.sh
```

## Results

**2026-11-25 (bingc-studio5):** download ~111.3 GB model + 0.34 GB DFlash2 (~19 min wall at
~100+ MB/s). Cold load then answering. Probe:
`./scripts/flash-next-strata-probe.sh` with `/nothink` + `enable_thinking: false`.

| Check | Result | Notes |
|-------|--------|-------|
| Engine | OK | 0.1.69 metal (was 0.1.66) |
| Pack download | OK | `~/strata-models/models/unsloth-UD-Q4_K_XL` (~104 GB on disk after pack) |
| Total `~/strata-models` | ~304 GB | includes prior Hy4 (~121 GB) |
| Smoke `OK` | PASS | wall 0.33s; decode ~45.5 tok/s (2-token reply) |
| Ledger decode | **~150.8 tok/s** | DFlash2 `draft_n_accepted` **872/923** (~94%) |
| Ledger prefill | ~73.5 tok/s | cold; 816 prompt tokens |
| Ledger wall | **~18.2 s** | 1070 completion tokens |
| Ledger pytest | **13/13 PASS** | via `.venv` Python 3.12 |

### Comparison (same Studio, same ledger)

| Runtime | Model | Decode | Wall gen | Ledger |
|---------|-------|-------:|---------:|--------|
| Strata | **Flash-Next UD-Q4_K_XL + DFlash2** | **151** | **18s** | **13/13** |
| Strata | Hy4-Flash SQ-64 + DFly2 | ~109 | (longer) | 13/13 |
| oMLX | Inkling Mini oQ4e @ effort 0.3 | ~101 | ~16s | 13/13 |
| oMLX | qwen35-122b + DFlash | ~119 | ~35s | 13/13 |
| oMLX | aris-38-27b + DFlash2 | ~71 | ~64s baseline | 13/13 |

## Notes / caveats

- Not integrated into oMLX / LiteLLM; separate OpenAI/Anthropic-compatible server on `:8080`.
- License: Qwen community (not Apache) — fine for local eval.
- DFlash2 ⇒ single concurrency (`parallel=1`).
- Prefer internal SSD for Strata packs / n-gram / expert mmap.
- Stop with `strata launch --stop`. Artifacts: `generated/flash-next-strata/` (gitignored).
- Engine log: `~/.local/state/strata/launch/ud-q4_k_xl-128k.engine.log`

## Lean

**Flash-Next on Strata is the strongest coding-throughput lane we’ve measured on this
host** for the ledger task (13/13 @ ~151 tok/s). Keep as a dedicated Strata spike /
optional brain-alt path; do not co-load with large oMLX brains. Optional follow-ups:
tool-use suite, vision on, IQ3_S speed A/B, LiteLLM upstream wrapper if we want Hermes
to see it.
