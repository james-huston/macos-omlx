# Spike: Gemma 4 12B DFlash vs baseline (coding ledger)

## Setup

- Target: `gemma-4-12B-it-4bit` (oMLX / ExtyTwo)
- Draft: `~/.omlx/dflash-drafts/gemma4-12B-it-DFlash` (`z-lab/gemma4-12B-it-DFlash`, ~1.4 GB BF16)
- Task: `tests/coding_eval` hidden 13-test ledger
- Note: brew `omlx` LaunchAgent was wedged; used foreground `omlx serve`

## Results (2026-11-23)

| Mode | Ledger | Wall gen (`run_eval`) | Server decode | Notes |
|------|--------|------------------------|---------------|-------|
| DFlash **off** | **13/13** | 37.3s | **62.2 tok/s** (1054 tok / 16.95s) | cold load included in wall |
| DFlash **on** | **13/13** | 36.0s | **78.0 tok/s** (1088 tok / 13.95s) | draft attached; accept **83.4%**, ~2.54 tok/cycle |

Decode speedup ≈ **1.25×** on this prompt. Wall times are close because load (target ± draft) dominates a single short job.

## LiteLLM

Unchanged public name (`bingc-studio5-gemma4-12b`). DFlash is an oMLX setting on the target, not a separate model.

## Settings left on

`dflash_enabled: true` + draft path written under `~/.omlx/model_settings.json` for `gemma-4-12B-it-4bit`. Turn off in Admin / settings if undesired.
