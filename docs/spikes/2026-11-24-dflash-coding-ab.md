# Spike: DFlash / DFlash2 coding-ledger A/B across oMLX-compatible models

## Status

Done — drafts downloaded, off/on coding evals recorded (2026-11-23 → 2026-11-24).

## Method

- Task: `tests/coding_eval` (hidden 13-test idempotent ledger)
- Decode tok/s from oMLX `Chat completion: … (N tok/s)` log lines (excludes cold load)
- Drafts under `~/.omlx/dflash-drafts/` (not scanned as servable models)
- Helper: `scripts/dflash-coding-ab.sh` (use `--no-restore-brain` path to avoid gpt-oss pin/409 races)
- Raw rows: `generated/dflash-ab/results.jsonl`

## Supported on this host (oMLX `dflash_compatible`)

| Short | Target | Draft | Kind |
|-------|--------|-------|------|
| `gemma4-12b` | `gemma-4-12B-it-4bit` | `z-lab/gemma4-12B-it-DFlash` (~1.4G) | dflash |
| `gemma4-31b` | `gemma-4-31b-it-4bit` | `z-lab/gemma-4-31B-it-DFlash` (~2.9G) | dflash |
| `aris-38-27b` | `Aris-3.8-27B-MLX-8bit` | `z-lab/Qwen3.8-27B-DFlash2` (~3.6G) | dflash2 |
| `muse-glimmer-30b` | `Muse-Glimmer-30B-4bit` | `z-lab/Muse-Glimmer-30B-DFlash2` (~5.2G) | dflash2 |
| `qwen3-coder-30b` | `Qwen3-Coder-30B-A3B-Instruct-4bit` | `z-lab/Qwen3-Coder-30B-A3B-DFlash` (~0.9G) | dflash |
| `qwen35-35b-a3b` | `Qwen3.5-35B-A3B-4bit` | `z-lab/Qwen3.5-35B-A3B-DFlash` (~0.7G) | dflash |
| `qwen35-122b-a10b` | `Qwen3.5-122B-A10B-4bit` | `z-lab/Qwen3.5-122B-A10B-DFlash` (~1.4G) | dflash |

**Not compatible here:** `gpt-oss-120b`, `glm47-flash`, `glm45-air`, `qwen3-coder-next`, embedding.

## Results (decode tok/s + ledger)

| Model | Off ledger | On ledger | Off tok/s | On tok/s | Speedup | Accept |
|-------|------------|-----------|-----------|----------|---------|--------|
| `aris-38-27b` | 13/13 | 13/13 | 18.2 | **70.9** | **3.90×** | 94.8% |
| `muse-glimmer-30b` | 13/13 | 13/13 | 31.2 | **52.6** | **1.69×** | 86.3% |
| `gemma4-31b` | 13/13 | 13/13 | 26.0 | **42.6** | **1.64×** | 90.7% |
| `qwen35-35b-a3b` | 13/13 | 9/13 | 150.9 | **215.6** | **1.43×** | 92.7% |
| `qwen35-122b-a10b` | 13/13 | 13/13 | 83.3 | **119.4** | **1.43×** | 91.7% |
| `gemma4-12b` | 13/13 | 13/13 | 62.2 | **78.0** | **1.25×** | 83.4% |
| `qwen3-coder-30b` | 4/13 | 13/13 | 129.5 | 133.4 | ~1.03× | 86.7% |

## Takeaways

1. **Aris + DFlash2 is the standout** (~4× decode) with perfect ledger both ways.
2. Muse / Gemma 31B / Qwen3.5 get solid ~1.4–1.7× with high accept.
3. **Coder-30B** is already fast; DFlash barely moves tok/s. Ledger quality is historically flaky (this ON run cleared 13/13; OFF did not).
4. **Qwen3.5-35B** sped up but **failed 4 ledger tests** with DFlash on in this pass — treat as “measure again before promoting DFlash default.”
5. LiteLLM names unchanged; DFlash is an oMLX target setting (`dflash_enabled` + draft path).

## Ops notes

- Keep brew `omlx` LaunchAgent stopped if it wedges; foreground `omlx serve` is reliable.
- Between A/B legs use `run_eval.py … --no-restore-brain` or gpt-oss pin races cause HTTP 409.
- Score ledger with Python ≥3.10 (PEP 604 unions); harness now prefers `python3.12` when pytest is importable.
