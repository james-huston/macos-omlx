#!/usr/bin/env bash
# A/B Inkling 2 Mini reasoning_effort on the coding ledger.
#
#   ./scripts/inkling-effort-ab.sh
#   ./scripts/inkling-effort-ab.sh 0.0 0.3 0.7 0.9
#
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
# shellcheck disable=SC1091
set -a; source .env; set +a

export PATH="${HOME}/.local/bin:/opt/homebrew/bin:/usr/bin:/bin:${PATH}"
PY="${ROOT}/.venv/bin/python"
[[ -x "$PY" ]] || PY="$(command -v python3.12 || command -v python3)"

MODEL="${MODEL:-inkling2-mini}"
LOG_DIR="${LOG_DIR:-/tmp/macos-omlx-logs}"
OUT_DIR="${ROOT}/generated/inkling-effort"
SERVER_LOG="${SERVER_LOG:-$LOG_DIR/omlx-serve-fg.log}"
RESULTS="${OUT_DIR}/results.jsonl"
mkdir -p "$LOG_DIR" "$OUT_DIR"

EFFORTS=("$@")
if [[ ${#EFFORTS[@]} -eq 0 ]]; then
  EFFORTS=(0.0 0.3 0.7 0.9)
fi

echo "inkling-effort-ab model=$MODEL efforts=${EFFORTS[*]}"
echo "results -> $RESULTS"

: >"$RESULTS"
for effort in "${EFFORTS[@]}"; do
  tag="${effort}"
  echo
  echo "======== effort=${tag} ========"
  start_lines=$(wc -l <"$SERVER_LOG" 2>/dev/null || echo 0)
  # Higher effort can emit long thinking traces before code.
  max_tokens=16384
  if awk "BEGIN{exit !(${effort}+0 <= 0.2)}"; then
    max_tokens=8192
  fi

  eval_log="${LOG_DIR}/coding-eval-${MODEL}-effort-${tag}.log"
  set +e
  "$PY" "$ROOT/tests/coding_eval/run_eval.py" "$MODEL" \
    --reasoning-effort "$effort" \
    --max-tokens "$max_tokens" \
    --no-restore-brain \
    --keep-work \
    2>&1 | tee "$eval_log"
  rc=${PIPESTATUS[0]}
  set -e

  "$PY" - <<PY
import json, re, time
from pathlib import Path

effort = """${effort}"""
model = """${MODEL}"""
eval_log = Path("""${eval_log}""")
server_log = Path("""${SERVER_LOG}""")
start_lines = int("""${start_lines}""")
out_path = Path("""${RESULTS}""")

text = eval_log.read_text(errors="replace")
status = "UNKNOWN"
passed = failed = 0
gen_s = None
m = re.search(r"pytest\s*:\s*(PASS|FAIL)\s+(\d+)\s+passed,\s+(\d+)\s+failed", text)
if m:
    status, passed, failed = m.group(1), int(m.group(2)), int(m.group(3))
elif "PARSE_FAIL" in text:
    status = "PARSE_FAIL"
elif "GEN_FAIL" in text:
    status = "GEN_FAIL"
m = re.search(r"generate:\s+OK\s+([\d.]+)s", text)
if m:
    gen_s = float(m.group(1))
m = re.search(r"completion_tokens=(\d+)", text)
completion_tokens = int(m.group(1)) if m else None

decode_tps = None
accept = None
chunk = []
if server_log.is_file():
    lines = server_log.read_text(errors="replace").splitlines()
    chunk = lines[start_lines:]
for ln in reversed(chunk):
    if "Chat completion: model=Inkling" in ln or "Chat completion: model=inkling" in ln:
        m = re.search(r"([\d.]+)\s+tok/s", ln)
        if m:
            decode_tps = float(m.group(1))
        break
for ln in reversed(chunk):
    m = re.search(r"accept=(\d+)/(\d+)\s+\(([\d.]+)%\)", ln)
    if m:
        accept = float(m.group(3))
        break

row = {
    "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "model": model,
    "reasoning_effort": float(effort) if re.fullmatch(r"-?\d+(\.\d+)?", effort) else effort,
    "status": status,
    "passed": passed,
    "failed": failed,
    "gen_s": gen_s,
    "completion_tokens": completion_tokens,
    "decode_tps": decode_tps,
    "mtp_accept_pct": accept,
    "max_tokens": ${max_tokens},
    "eval_rc": ${rc},
}
with out_path.open("a", encoding="utf-8") as fh:
    fh.write(json.dumps(row) + "\n")
print(json.dumps(row, indent=2))
PY
done

echo
echo "summary:"
"$PY" - <<'PY'
import json
from pathlib import Path
p = Path("generated/inkling-effort/results.jsonl")
rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
print(f"{'effort':>8} {'status':<10} {'pass':>5} {'gen_s':>7} {'tok/s':>7} {'compl':>7} {'accept':>7}")
for r in rows:
    print(
        f"{str(r.get('reasoning_effort')):>8} "
        f"{str(r.get('status')):<10} "
        f"{r.get('passed') or 0:>2}/{13} "
        f"{(r.get('gen_s') or 0):>7.1f} "
        f"{(r.get('decode_tps') or 0):>7.1f} "
        f"{(r.get('completion_tokens') or 0):>7} "
        f"{(r.get('mtp_accept_pct') or 0):>6.1f}%"
    )
PY
