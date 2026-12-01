# Spike: Hy4-Flash via Strata (SQ-64) on Studio M5 Max 128 GB

## Status

Done — packs verified, served on `:8080`, smoke + ledger probe recorded.

## Why

Community reports (Strata Metal on M5 Max 128 GB) show Hy4-Flash **SQ-64** as the
practical pack (~65–86 tok/s with DFly2), while SQ-96/128 hit Metal buffer limits and
fall into cold-expert mode. This spike checks that claim on bingc-studio5 and compares
coding quality to our oMLX ledger eval.

## Setup

- Hardware: Apple M5 Max, 128 GB unified memory
- Engine: Strata Terminal 0.1.66 + `strata-hy4` 0.1.66 macos-arm64-metal
- Pack: `strata-engine/Hy4-Flash-Strata` → `Hy4-Flash-SQ-64.strata` + `Hy4-Flash-Engram-Q8.strata`
- Data dir: `~/strata-models`
- Serve: `strata launch --model sq-64 --family hy4-flash --context 128k --vision off --tune skip --access local --port 8080 --data-dir ~/strata-models --yes --no-tui`

## Commands

```bash
# install (once)
curl -fsSL https://github.com/Niko1221/Strata/releases/latest/download/install.sh -o /tmp/strata-install.sh && sh /tmp/strata-install.sh

# download packs (resumable)
HF_XET_HIGH_PERFORMANCE=1 hf download strata-engine/Hy4-Flash-Strata \
  Hy4-Flash-SQ-64.strata Hy4-Flash-Engram-Q8.strata \
  --local-dir ~/strata-models/models/hy4-flash

# serve
strata launch --model sq-64 --family hy4-flash --context 128k --vision off \
  --tune skip --access local --port 8080 --data-dir ~/strata-models --yes --no-tui

# probe
./scripts/hy4-strata-probe.sh
```

## Results

**2026-11-23 (bingc-studio5):** download verified (SHA-256 match), `strata launch` →
`http://127.0.0.1:8080`, model id `hy4-flash-sq-64`. Probe: `./scripts/hy4-strata-probe.sh`
(use `/nothink` + `enable_thinking: false`; without it answers land in `reasoning_content`).

| Check | Result | Notes |
|-------|--------|-------|
| Engine install | OK | `strata-hy4` 0.1.66 metal |
| Pack download | OK | SQ-64 58G + Engram-Q8 63G = **121G** on disk (`~/strata-models/models/hy4-flash`) |
| Smoke `OK` | PASS | wall ~0.4s |
| Decode tok/s | ~46 smoke / **~109 ledger** | draft accept high on longer gen (`draft_n_accepted` 812/919) |
| Prefill tok/s | ~142 smoke / **~718 ledger** | |
| Peak memory | not sampled | load ~3.5 min cold |
| Ledger 13 tests | **13/13 PASS** on Python 3.12 | System `/usr/bin/python3` (3.9) collection ERROR on `object \| None` — same code |

SHA-256:
- `Hy4-Flash-SQ-64.strata` `b2cc38fe4bded35df82a701f9e868ea09c6fcd9be52c8446289e394f804417b2`
- `Hy4-Flash-Engram-Q8.strata` `ab0cf9b3f9c64bd25f6212d4508e7443ab8b9bc133fbccc7bdfb83510a20c2c1`

## Notes / caveats

- Not integrated into oMLX / LiteLLM; separate Anthropic/OpenAI-compatible server on `:8080`.
- SQ-64 trades some KL closeness to BF16 (esp. tool-calling) for Metal-resident speed.
- Engram is a large on-disk lookup; keep packs on internal SSD.
- Stop with `strata launch --stop`. Ledger artifacts under `generated/hy4-strata/` (gitignored).
