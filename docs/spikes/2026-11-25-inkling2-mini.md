# Spike — Inkling 2 Mini on oMLX (2026-11-25)

## Setup

- oMLX **0.8.3** (foreground `omlx serve`; brew LaunchAgent left stopped — had been wedging)
- Checkpoint: `mlx-community/Inkling-2-Mini-oQ4e-mtp` (~16 GB on disk under
  `~/.omlx/models/mlx-community/…`)
- Manifest name / alias: `inkling2-mini`
- LiteLLM: `bingc-studio5-inkling2-mini`
- Speculative path: bundled **DSpark** via Lightning MTP (`mtp_enabled: true`, auto on discover)

## Coding ledger (first pass)

Harness default for Inkling was `enable_thinking=false` → oMLX maps to
`reasoning_effort=none` (0.0).

| Metric | Value |
|--------|-------|
| Hidden pytest | **13/13 PASS** |
| Wall generate | **42.8 s** |
| Server decode | **79.6 tok/s** (3236 tokens / 40.63 s) |
| MTP accept (segments) | ~74% then ~95% after re-entry |
| Resident | ~17.8 GB actual |

## Reasoning-effort A/B (ledger)

Control: `chat_template_kwargs.reasoning_effort` via
`tests/coding_eval/run_eval.py --reasoning-effort …` /
`scripts/inkling-effort-ab.sh`.

Raw rows: `generated/inkling-effort/results.jsonl`.

| Effort | Preset band | Ledger | Gen | Compl. toks | Decode | MTP accept | Finish |
|-------:|-------------|--------|----:|------------:|-------:|-----------:|--------|
| 0.0 | none | **13/13** | 48.0s | 4320 | 90.1 | 77.9% | stop |
| **0.3** | between low/medium | **13/13** | **16.1s** | **1620** | **100.9** | **85.2%** | stop |
| 0.7 | medium | **13/13** | 62.1s | 5488 | 88.4 | 79.0% | stop |
| 0.9 | high (default) | **13/13** | 180.8s | **16384** | 90.6 | 75.5% | **length** |

### Takeaways

- Quality held across the grid on this task (all 13/13).
- Latency/token cost is **not** monotonic: **0.3 was fastest and cheapest**; 0.0
  still emitted a long `reasoning_content` block (~11k chars) despite “none”.
- Default **0.9 hit `max_tokens=16384`** (`finish_reason=length`); visible
  `content` was empty and the ledger was recovered from `reasoning_content`.
  For default-effort coding clients, raise the budget a lot or dial effort down.
- Decode tok/s stayed ~88–101 with DSpark; wall time tracks completion length.

### Lean for this host

Prefer **`reasoning_effort≈0.3`** (or `low`/`medium`) for coding-worker latency
on the ledger-class tasks. Keep **0.9** only when you want max deliberation and
can afford ≥16k–32k completion tokens.

## Notes

- Not DFlash — drafter is `mtp.safetensors` inside the oQ build (oMLX logs also say
  “DFlash drafter attached” with `kind=dflash` for the shared speculative attach path).
- Native `thinkingmachines/Inkling-2-Mini` and tighter `oQ3e-mtp` / `oQ2.5e-mtp` left untested.
- Inkling 2 Small not pursued (too large for this worker lane).

## Lean

Keep as unpinned TTL VLM/worker candidate. Strong mid-size coding pass with solid MTP speed.
For coding eval / worker defaults, set effort explicitly (~0.3) rather than relying on 0.9.
Optional follow-ups: MTP off A/B, oQ3e quality, tool-use suite, 0.9 with higher `max_tokens`.
