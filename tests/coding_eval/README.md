# Coding eval — ledger + job queue

One-shot coding challenges for stories 002 / 005. Models implement a single
stdlib module from a prompt; we score them with **our** hidden pytest suite, not
tests they invent.

| Challenge | Flag | Module | Prompt | Hidden tests | Story |
|-----------|------|--------|--------|--------------|-------|
| Idempotent ledger (default) | `--challenge ledger` | `ledger.py` | [`PROMPT.md`](PROMPT.md) | [`tests/test_ledger.py`](tests/test_ledger.py) | [002](../../docs/stories/002-evaluate-coding-models.md) |
| Visibility-timeout job queue | `--challenge jobqueue` | `queue.py` | [`PROMPT_jobqueue.md`](PROMPT_jobqueue.md) | [`tests/test_jobqueue.py`](tests/test_jobqueue.py) | [005](../../docs/stories/005-jobqueue-coding-eval.md) |

```bash
# Default shortlist — ledger (unloads/restores gpt-oss around brain-sized ones)
python3 tests/coding_eval/run_eval.py

# Job-queue challenge (harder; default max_tokens=12288)
.venv/bin/python tests/coding_eval/run_eval.py --challenge jobqueue --no-restore-brain \
  qwen4-35b-a3b qwen35-35b-a3b

# Subset / baseline brain / follow-ups
python3 tests/coding_eval/run_eval.py qwen3-coder-next glm47-flash
python3 tests/coding_eval/run_eval.py gpt-oss-120b --keep-work
python3 tests/coding_eval/run_eval.py aris-38-27b muse-glimmer-30b --keep-work
python3 tests/coding_eval/run_eval.py gemma4-12b gemma4-31b --keep-work
python3 tests/coding_eval/run_eval.py inkling2-mini --no-restore-brain --keep-work

# Inkling reasoning_effort sweep (0.0 / 0.3 / 0.7 / 0.9)
./scripts/inkling-effort-ab.sh
.venv/bin/python tests/coding_eval/run_eval.py inkling2-mini --reasoning-effort 0.3 --no-restore-brain

# Strata spikes (separate :8080 server; not oMLX)
./scripts/hy4-strata-probe.sh
./scripts/flash-next-strata-probe.sh

# DFlash off/on A/B helper (avoids gpt-oss pin races between legs)
./scripts/dflash-coding-ab.sh
./scripts/dflash-coding-ab.sh aris-38-27b gemma4-31b
```

Artifacts land in `work/<model>/` (gitignored): `ledger.py` or `queue.py`, `raw_content.md`, `pytest.out`.

GLM / Aris / Muse / Gemma / Qwen / Inkling are prompted with thinking disabled (`enable_thinking: false` + `/nothink`)
so reasoning does not exhaust `max_tokens` without emitting code. Prefer `.venv/bin/python` (repo venv) or Python 3.12
(PEP 604 unions in model output).

### Scorecard (hidden 13-test ledger, no DFlash unless noted)

| Model | Result | Gen | Date |
|-------|--------|-----|------|
| `qwen3-coder-next` | 13/13 | ~20s | 2026-11-16 |
| `qwen35-35b-a3b` | 13/13 | ~21s | 2026-11-24 |
| `gemma4-12b` | 13/13 | ~22s | 2026-11-23 |
| `gpt-oss-120b` | 13/13 | ~25s | 2026-11-17 |
| `qwen35-122b-a10b` | 13/13 | ~35s | 2026-11-24 |
| `qwen38-flash-next` (Strata UD-Q4_K_XL) | 13/13 | ~18s | 2026-11-25 |
| `qwen38-flash-next` (oMLX oQ4e-mtp) | 13/13 | ~37s | 2026-12-01 |
| `inkling2-mini` | 13/13 | ~43s | 2026-11-25 |
| `gemma4-31b` | 13/13 | ~56s | 2026-11-23 |
| `aris-38-27b` | 13/13 | ~64s | 2026-11-20 |
| `glm45-air` | 13/13 | ~78s | 2026-11-16 |
| `muse-glimmer-30b` | 13/13 | ~149s | 2026-11-20 |
| `qwen3-coder-30b` | 4–9/13 | — | flaky across runs |
| `glm47-flash` | 4/13 | — | 2026-11-16 |

`qwen38-flash-next` **Strata** UD-Q4_K_XL + DFlash2 → **~151 tok/s**, 13/13 in ~18s
([spike](../../docs/spikes/2026-11-25-qwen38-flash-next-strata.md)).
Same model on **oMLX** oQ4e-mtp → **~60 tok/s**, 13/13 in ~37s (PLE SSD mmap on 128 GB)
([spike](../../docs/spikes/2026-12-01-qwen38-flash-next-omlx.md)).

`inkling2-mini` = `mlx-community/Inkling-2-Mini-oQ4e-mtp` on oMLX 0.8.3 with bundled **DSpark** (`mtp_enabled`).
First pass used harness `enable_thinking=false` → effort **0.0**. Effort sweep (all **13/13**):
**0.3 fastest** (~16s / 1620 toks); default **0.9** hit `max_tokens=16384` (`finish=length`) but still passed
via code recovered from `reasoning_content`. Details:
[`docs/spikes/2026-11-25-inkling2-mini.md`](../../docs/spikes/2026-11-25-inkling2-mini.md).

### DFlash / DFlash2 A/B (decode tok/s from oMLX logs)

Full write-up: [`docs/spikes/2026-11-24-dflash-coding-ab.md`](../../docs/spikes/2026-11-24-dflash-coding-ab.md).

| Model | Off | On | Speedup | Accept | On ledger |
|-------|-----|----|---------|--------|-----------|
| `aris-38-27b` | 18.2 | **70.9** | **3.90×** | 95% | 13/13 |
| `muse-glimmer-30b` | 31.2 | **52.6** | **1.69×** | 86% | 13/13 |
| `gemma4-31b` | 26.0 | **42.6** | **1.64×** | 91% | 13/13 |
| `qwen35-35b-a3b` | 150.9 | **215.6** | **1.43×** | 93% | 9/13 |
| `qwen35-122b-a10b` | 83.3 | **119.4** | **1.43×** | 92% | 13/13 |
| `gemma4-12b` | 62.2 | **78.0** | **1.25×** | 83% | 13/13 |
| `qwen3-coder-30b` | 129.5 | 133.4 | ~1.03× | 87% | 13/13 (this ON) |

Drafts live in `~/.omlx/dflash-drafts/`. Same LiteLLM model names; speculation is an oMLX setting.
