# Spike: Qwen3.8-Flash-Next on oMLX (oQ4e-mtp) vs Strata UD-Q4_K_XL

## Status

Done — oMLX ledger **13/13 PASS** at **~60 tok/s** (PLE mmap). Strata remains faster.

## Why

Strata Flash-Next UD-Q4_K_XL cleared the ledger at **~151 tok/s / 13/13**. Goal: same
model line inside **oMLX** (multi-model host) for a fair A/B and a path to one-engine
fleet hosting.

## Setup

- oMLX **0.8.4** (foreground serve); Strata stopped first
- Pack: `Jundot/Qwen3.8-Flash-Next-oQ4e-mtp` (~100 GB on disk / ~105 GB discovery size)
- Manifest: `qwen38-flash-next` / alias `flash-next`
- Path: `~/.omlx/models/Jundot/Qwen3.8-Flash-Next-oQ4e-mtp` (ExtyTwo)
- `mtp_enabled: true` (auto + confirmed)
- LiteLLM: `bingc-studio5-qwen38-flash-next`
- gpt-oss unpinned during load

## Results (2026-12-01)

| Metric | oMLX oQ4e-mtp | Strata UD-Q4_K_XL + DFlash2 |
|--------|---------------|----------------------------|
| Ledger | **13/13 PASS** | **13/13 PASS** |
| Wall (eval) | **37.3 s** (incl. cold load) | **~18.2 s** (already loaded) |
| Steady decode | **~60.1 tok/s** (1101 tok / 18.32 s) | **~150.8 tok/s** |
| Draft accept | MTP ~93–98% | DFlash2 ~94% |
| Resident | ~71 GB actual (PLE mmap) | ~96 GB RSS |

### Important oMLX caveat

```
Qwen4-Exp PLE forced to SSD … resident 113.1GB leaves no room to serve prompts
under the 112.6GB memory ceiling (mmap needs 79.5GB).
Decode will be roughly 2.5x slower than a resident load.
```

On this **128 GB** Studio, oMLX cannot keep the full Flash-Next + n-gram PLE resident
under the memory guard. PLE streams from SSD → large speed gap vs Strata (which was
built for this memory profile). Raising Metal wired limit / relaxing ceiling might
help a bit, but full resident oQ4e+PLE is tight on 128 GB.

## Lean

| Goal | Recommendation |
|------|----------------|
| Peak Flash-Next coding speed | Keep **Strata** UD-Q4_K_XL |
| One multi-model engine for the fleet | **oMLX** — Flash-Next works, but ~2.5× slower here |
| Both | LiteLLM dual-upstream; don’t co-load |

Quality matched (13/13). Speed did not. For a unified oMLX-only future on 128 GB,
treat Flash-Next as a large TTL brain, not a Strata replacement — or revisit on more
unified memory / tighter quant without PLE-resident requirement.

## Commands

```bash
strata launch --stop
hf download Jundot/Qwen3.8-Flash-Next-oQ4e-mtp \
  --local-dir ~/.omlx/models/Jundot/Qwen3.8-Flash-Next-oQ4e-mtp
omlx serve
.venv/bin/python tests/coding_eval/run_eval.py qwen38-flash-next --no-restore-brain
```
