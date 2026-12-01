#!/usr/bin/env bash
# Smoke + coding-style probe against a local Strata Qwen3.8-Flash-Next server.
#
# Assumes:
#   strata launch --family unsloth --model UD-Q4_K_XL --port 8080 --no-tui ...
#
# Usage:
#   ./scripts/flash-next-strata-probe.sh
#   STRATA_URL=http://127.0.0.1:8080 ./scripts/flash-next-strata-probe.sh
#   STRATA_MODEL=<id-from-/v1/models> ./scripts/flash-next-strata-probe.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${STRATA_URL:-http://127.0.0.1:8080}"
BASE="${BASE%/}"
OUT_DIR="${OUT_DIR:-$ROOT/generated/flash-next-strata}"
mkdir -p "$OUT_DIR"

api() {
  local path="$1"; shift
  curl -sS --max-time "${TIMEOUT:-600}" "$@" "${BASE}${path}"
}

echo "flash-next-strata-probe"
echo "  base : $BASE"
echo

echo "== /v1/models =="
api /v1/models -o "$OUT_DIR/models.json"
MODEL="${STRATA_MODEL:-}"
if [[ -z "$MODEL" ]]; then
  MODEL="$(python3 - <<'PY' "$OUT_DIR/models.json"
import json,sys
d=json.load(open(sys.argv[1]))
ids=[m.get("id") for m in d.get("data",[]) if m.get("id")]
print(ids[0] if ids else "")
PY
)"
fi
if [[ -z "$MODEL" ]]; then
  echo "error: no model id from $BASE/v1/models (set STRATA_MODEL)" >&2
  exit 1
fi
echo "  model: $MODEL"
echo "models: $(python3 -c 'import json; print([m.get("id") for m in json.load(open("'"$OUT_DIR"'/models.json")).get("data",[])])')"
echo

echo "== smoke chat =="
t0=$(python3 -c 'import time; print(time.time())')
api /v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d "$(MODEL="$MODEL" python3 - <<'PY'
import json, os
print(json.dumps({
  "model": os.environ["MODEL"],
  "messages": [
    {"role": "system", "content": "Do not use chain-of-thought. Answer with only the requested word."},
    {"role": "user", "content": "Reply with exactly the word: OK\n\n/nothink"},
  ],
  "temperature": 0,
  "max_tokens": 64,
  "chat_template_kwargs": {"enable_thinking": False},
}))
PY
)" -o "$OUT_DIR/smoke.json" || true
t1=$(python3 -c 'import time; print(time.time())')
python3 - <<'PY' "$OUT_DIR/smoke.json" "$t0" "$t1"
import json, sys
resp=json.load(open(sys.argv[1]))
msg=(((resp.get("choices") or [{}])[0].get("message") or {}))
content=(msg.get("content") or "")
reasoning=(msg.get("reasoning_content") or "")
usage=resp.get("usage") or {}
timings=resp.get("timings") or {}
print(f"  reply   : {content!r}")
if reasoning:
    print(f"  reason  : {reasoning[:160]!r}{'…' if len(reasoning)>160 else ''}")
print(f"  wall_s  : {float(sys.argv[3])-float(sys.argv[2]):.2f}")
print(f"  usage   : {usage}")
print(f"  timings : {timings}")
if timings:
    print(f"  decode  : {timings.get('predicted_per_second')} tok/s")
    print(f"  prefill : {timings.get('prompt_per_second')} tok/s")
PY
echo

echo "== ledger coding probe =="
t0=$(python3 -c 'import time; print(time.time())')
api /v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d "$(MODEL="$MODEL" ROOT="$ROOT" python3 - <<'PY'
import json, os, pathlib
prompt = pathlib.Path(os.environ["ROOT"], "tests/coding_eval/PROMPT.md").read_text()
print(json.dumps({
  "model": os.environ["MODEL"],
  "messages": [
    {"role":"system","content":"You are a careful Python engineer. Follow the specification exactly. Do not use chain-of-thought. Output only a single Python code fence containing ledger.py."},
    {"role":"user","content": prompt + "\n\n/nothink\nOutput only a single Python code fence containing ledger.py."},
  ],
  "temperature": 0,
  "max_tokens": 8192,
  "chat_template_kwargs": {"enable_thinking": False},
}))
PY
)" -o "$OUT_DIR/ledger-raw.json"
t1=$(python3 -c 'import time; print(time.time())')

python3 - <<'PY' "$OUT_DIR" "$ROOT" "$t0" "$t1"
import json, re, pathlib, subprocess, sys, os, shutil
out = pathlib.Path(sys.argv[1])
root = pathlib.Path(sys.argv[2])
resp=json.load(open(out / "ledger-raw.json"))
msg=(((resp.get("choices") or [{}])[0].get("message") or {}))
content=(msg.get("content") or "")
reasoning=(msg.get("reasoning_content") or "")
# Prefer final content; if empty, fall back to reasoning (thinking leak).
blob = content if content.strip() else reasoning
(out / "ledger-raw.md").write_text(blob)
print(f"  wall_s  : {float(sys.argv[4])-float(sys.argv[3]):.1f}")
print(f"  usage   : {resp.get('usage')}")
print(f"  timings : {resp.get('timings')}")
timings=resp.get("timings") or {}
if timings:
    print(f"  decode  : {timings.get('predicted_per_second')} tok/s")
    print(f"  prefill : {timings.get('prompt_per_second')} tok/s")
fences=re.findall(r"```(?:python|py)?\s*\n(.*?)```", blob, re.S|re.I)
src=max(fences, key=len).strip()+"\n" if fences else ""
if "class Ledger" not in src:
    print("  result  : PARSE_FAIL")
    # keep a short peek for debugging
    print(f"  peek    : {blob[:240]!r}")
    sys.exit(2)
(out / "ledger.py").write_text(src)
work=out / "pytest-work"
if work.exists(): shutil.rmtree(work)
work.mkdir()
shutil.copy(root / "tests/coding_eval/tests/test_ledger.py", work / "test_ledger.py")
(work / "ledger.py").write_text(src)
# Prefer 3.10+ for scoring (models often emit PEP 604 unions); fall back to sys.executable.
py = sys.executable
for cand in (str(pathlib.Path(root)/".venv/bin/python"), "python3.12", "python3.11", "python3.10"):
    found = shutil.which(cand)
    if found:
        py = found
        break
env=os.environ.copy(); env["PYTHONPATH"]=str(work)
# Ensure pytest is importable for the chosen interpreter.
try:
    subprocess.run([py, "-c", "import pytest"], check=True, capture_output=True)
except Exception:
    py = sys.executable
proc=subprocess.run(
    [py, "-m", "pytest", "-q", str(work / "test_ledger.py")],
    cwd=work, capture_output=True, text=True, env=env, timeout=120,
)
print(f"  pytest  : {py}")
(work / "pytest.out").write_text((proc.stdout or "") + (proc.stderr or ""))
print(proc.stdout)
print(f"  result  : {'PASS' if proc.returncode==0 else 'FAIL'} (exit {proc.returncode})")
sys.exit(proc.returncode)
PY
