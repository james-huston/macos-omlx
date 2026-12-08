# Story 005: Job-queue coding eval

## Status

Review

<!-- Draft -> Approved -> InProgress -> Review -> Done. Keep README.md table in sync. -->

## Story

**As a** macos-omlx host owner,
**I want** a harder one-shot coding challenge than the idempotent ledger,
**so that** we can discriminate models that all clear the ledger and document
comparative quality/speed on this Studio.

## Acceptance Criteria

1. Challenge prompt + hidden pytest suite exist under `tests/coding_eval/` for a
   visibility-timeout job queue (`queue.py`).
2. `run_eval.py --challenge jobqueue` runs the suite against oMLX model aliases.
3. Full sweep of enabled coding-capable models is recorded in this story’s
   scorecard (pass/fail counts + gen time).
4. `tests/coding_eval/README.md` and `docs/stories/README.md` point at the
   challenge and this story.

## Tasks / Subtasks

- [x] Write `PROMPT_jobqueue.md` + `tests/test_jobqueue.py` (AC: 1)
  - [x] Validate against a local reference implementation (23 tests)
- [x] Extend `run_eval.py` with `--challenge {ledger,jobqueue}` (AC: 2)
  - [x] Qwen4 admin id mapping
- [x] Smoke one model (`qwen4-35b-a3b`) (AC: 2)
- [x] Full model sweep + scorecard (AC: 3)
- [x] Index / README pointers (AC: 4)

## Dev Notes

- Sibling to story 002’s ledger eval. Same harness pattern: models emit one
  module; we score with **our** hidden tests.
- Prompt: [`tests/coding_eval/PROMPT_jobqueue.md`](../../tests/coding_eval/PROMPT_jobqueue.md)
- Tests: [`tests/coding_eval/tests/test_jobqueue.py`](../../tests/coding_eval/tests/test_jobqueue.py)
- Default `--max-tokens` for jobqueue is 12288 (ledger stays 8192).
- Discriminators: delay/FIFO, lease reclaim, wrong-worker ack/nack, nack → DLQ
  at `max_attempts`, cancel edges, clock injection.
- Module name is `queue.py` (shadows stdlib `queue` via `PYTHONPATH=work_dir`).
- Expired-lease `ack` may raise `LeaseError` or `InvalidStateError` depending on
  whether the impl expires-into-pending first; the hidden test accepts either.

### Testing

```bash
# Reference sanity (local queue.py + copied tests)
PYTHONPATH=/path/to/ref .venv/bin/python -m pytest -q /path/to/ref/test_jobqueue.py

# Single model
.venv/bin/python tests/coding_eval/run_eval.py --challenge jobqueue --no-restore-brain \
  qwen4-35b-a3b

# Full sweep
.venv/bin/python tests/coding_eval/run_eval.py --challenge jobqueue --no-restore-brain \
  gpt-oss-120b qwen4-35b-a3b qwen38-flash-next qwen35-122b-a10b qwen35-35b-a3b \
  qwen3-coder-next qwen3-coder-30b glm47-flash glm45-air aris-38-27b \
  muse-glimmer-30b gemma4-12b gemma4-31b inkling2-mini
```

### Scorecard (hidden 23-test job queue, 2026-12-07)

Thinking off for Qwen/GLM/Aris/Muse/Gemma/Inkling (`enable_thinking=false` + `/nothink`). `max_tokens=12288`.

| Model | Result | Gen | Notes |
|-------|--------|-----|-------|
| `qwen4-35b-a3b` | **23/23** | 21.1s | Fastest clean pass |
| `gpt-oss-120b` | **23/23** | 32.7s | |
| `qwen3-coder-next` | **23/23** | 42.4s | |
| `gemma4-31b` | **23/23** | 46.1s | |
| `inkling2-mini` | **23/23** | 55.3s | |
| `qwen35-122b-a10b` | **23/23** | 56.4s | |
| `qwen38-flash-next` | **23/23** | 74.2s | |
| `muse-glimmer-30b` | **23/23** | 108.9s | |
| `qwen35-35b-a3b` | 22/23 | 24.9s | `ack` on pending → `LeaseError` vs `InvalidStateError` |
| `aris-38-27b` | 22/23 | 40.4s | `ack` on pending → `LeaseError` vs `InvalidStateError` |
| `glm45-air` | 22/23 | 60.6s | Payload not isolated (mutates caller dict) |
| `qwen3-coder-30b` | 16/23 | 18.7s | FIFO / lease / DLQ edges |
| `gemma4-12b` | 0 (collect error) | 97.7s | Hit `max_tokens`; invalid/truncated module |
| `glm47-flash` | 0 (collect error) | 167.5s | Hit `max_tokens`; invalid/truncated module |

**8/14 perfect.** Fastest pass: `qwen4-35b-a3b`. Challenge separates the pack vs ledger (where nearly all cleared 13/13).

## Change Log

| Date | Version | Description | Author |
|------|---------|-------------|--------|
| 2026-12-07 | 0.1 | Initial draft + harness | Auto |
| 2026-12-07 | 0.2 | Full 14-model sweep scorecard | Auto |

## Dev Agent Record

### Completion Notes

Full sweep completed in ~15 min wall. Discriminates better than ledger: 8 perfect, 3 near-miss (22/23), 1 partial (16/23), 2 truncated/broken emits.

### File List

- `tests/coding_eval/PROMPT_jobqueue.md`
- `tests/coding_eval/tests/test_jobqueue.py`
- `tests/coding_eval/run_eval.py`
- `tests/coding_eval/README.md`
- `docs/stories/005-jobqueue-coding-eval.md`
- `docs/stories/README.md`

## QA Results

Hidden suite validated 23/23 against a local reference `queue.py` before the model sweep.
