# Spike: Aris 3.8-27B DFlash2 vs baseline (coding ledger)

## Setup

- Target: `Aris-3.8-27B-MLX-8bit` (`YourAris`, Qwen3.8-family FT)
- Draft: `~/.omlx/dflash-drafts/Qwen3.8-27B-DFlash2` (`z-lab/Qwen3.8-27B-DFlash2`, ~3.6 GB BF16)
- `dflash_draft_quant_enabled: false`
- Task: `tests/coding_eval` hidden 13-test ledger
- gpt-oss unpinned during A/B so startup wasn’t blocked by 61 GB pin preload

## Results (2026-11-23)

| Mode | Ledger | Wall gen | Server decode | Accept |
|------|--------|----------|---------------|--------|
| DFlash **off** | **13/13** | 74.4s | **18.2 tok/s** (1155 tok / 63.6s) | — |
| DFlash2 **on** | **13/13** | 46.0s | **70.9 tok/s** (1145 tok / 16.2s) | **94.8%** (~5.94 tok/cycle) |

Decode speedup ≈ **3.9×**. Much stronger than Gemma 4 12B’s ~1.25× on the same task.

## LiteLLM

Same public name (`bingc-studio5-aris-38-27b`). DFlash is an oMLX target setting.

## Left on

`dflash_enabled: true` for Aris in `~/.omlx/model_settings.json`. gpt-oss `is_pinned` restored to true in settings (restart/`make models-apply` to apply pin live if needed).
