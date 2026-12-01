#!/usr/bin/env bash
# DFlash off/on coding-ledger A/B for oMLX-compatible targets.
# Usage:
#   ./scripts/dflash-coding-ab.sh                 # all remaining defaults
#   ./scripts/dflash-coding-ab.sh gemma4-31b muse-glimmer-30b
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck disable=SC1091
set -a; source "$ROOT/.env"; set +a
export PATH="/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"

OMLX_URL="${OMLX_URL:-http://localhost:8000}"
DRAFT_ROOT="${DRAFT_ROOT:-$HOME/.omlx/dflash-drafts}"
SETTINGS="$HOME/.omlx/model_settings.json"
LOG_DIR="${LOG_DIR:-/tmp/macos-omlx-logs}"
RESULTS="$ROOT/generated/dflash-ab/results.jsonl"
mkdir -p "$LOG_DIR" "$(dirname "$RESULTS")" "$DRAFT_ROOT"

# short_name|omlx_model_id|hf_draft_repo|draft_dirname|is_brain(0/1)
DEFAULT_TARGETS=(
  "gemma4-31b|gemma-4-31b-it-4bit|z-lab/gemma-4-31B-it-DFlash|gemma-4-31B-it-DFlash|0"
  "muse-glimmer-30b|Muse-Glimmer-30B-4bit|z-lab/Muse-Glimmer-30B-DFlash2|Muse-Glimmer-30B-DFlash2|0"
  "qwen3-coder-30b|Qwen3-Coder-30B-A3B-Instruct-4bit|z-lab/Qwen3-Coder-30B-A3B-DFlash|Qwen3-Coder-30B-A3B-DFlash|0"
  "qwen35-35b-a3b|Qwen3.5-35B-A3B-4bit|z-lab/Qwen3.5-35B-A3B-DFlash|Qwen3.5-35B-A3B-DFlash|0"
  "qwen35-122b-a10b|Qwen3.5-122B-A10B-4bit|z-lab/Qwen3.5-122B-A10B-DFlash|Qwen3.5-122B-A10B-DFlash|1"
)

api() {
  local method="$1" path="$2"; shift 2
  curl -sS --max-time "${TIMEOUT:-120}" -X "$method" \
    -H "Authorization: Bearer ${OMLX_API_KEY}" \
    -H "Content-Type: application/json" \
    "$@" "${OMLX_URL}${path}"
}

wait_omlx() {
  local i code
  for i in $(seq 1 60); do
    code=$(curl -sS --max-time 5 -o /dev/null -w '%{http_code}' \
      -H "Authorization: Bearer ${OMLX_API_KEY}" "${OMLX_URL}/v1/models" || echo x)
    if [[ "$code" == "200" ]]; then
      echo "omlx ready ($i)"
      return 0
    fi
    echo "wait omlx $i code=$code"
    sleep 2
  done
  echo "error: oMLX not ready at ${OMLX_URL}" >&2
  return 1
}

ensure_omlx() {
  if curl -sS --max-time 3 -o /dev/null -H "Authorization: Bearer ${OMLX_API_KEY}" "${OMLX_URL}/v1/models"; then
    return 0
  fi
  echo "starting omlx serve (brew stopped to avoid wedged LaunchAgent)"
  brew services stop omlx >/dev/null 2>&1 || true
  pkill -9 -f omlx-server >/dev/null 2>&1 || true
  pkill -9 -f 'omlx serve' >/dev/null 2>&1 || true
  sleep 2
  # Prefer unpinned gpt-oss during A/B so pin-preload doesn't hang startup.
  python3 - <<'PY'
import json
from pathlib import Path
p=Path.home()/".omlx"/"model_settings.json"
d=json.loads(p.read_text())
d["models"]["gpt-oss-120b-MXFP4-Q4"]["is_pinned"]=False
p.write_text(json.dumps(d, indent=2)+"\n")
print("gpt-oss is_pinned=False for A/B window")
PY
  nohup omlx serve >>"$LOG_DIR/omlx-serve-fg.log" 2>&1 &
  echo $! > /tmp/omlx-fg.pid
  wait_omlx
}

set_dflash() {
  local mid="$1" enabled="$2" draft="$3"
  local en_json="false" en_py="False"
  if [[ "$enabled" == "true" || "$enabled" == "1" ]]; then
    en_json="true"; en_py="True"
  fi
  python3 - <<PY
import json
from pathlib import Path
mid="$mid"; enabled=$en_py; draft="$draft"
p=Path("$SETTINGS")
d=json.loads(p.read_text())
e=d["models"][mid]
e["dflash_enabled"]=bool(enabled)
e["dflash_draft_model"]=draft
e["dflash_draft_quant_enabled"]=False
p.write_text(json.dumps(d, indent=2)+"\n")
print(f"settings {mid}: dflash_enabled={enabled} draft={draft}")
PY
  # Live apply + unload so next load picks the flag.
  api PUT "/admin/api/models/${mid}/settings" \
    -d "{\"dflash_enabled\": ${en_json}, \"dflash_draft_model\": \"${draft}\", \"dflash_draft_quant_enabled\": false}" \
    >/dev/null || true
  api POST "/admin/api/models/${mid}/unload" >/dev/null || true
}

parse_eval() {
  local log="$1"
  python3 - <<PY
import re, pathlib
t=pathlib.Path("$log").read_text()
m=re.search(r"^(?P<model>\S+)\s+(?P<status>\S+)\s+(?P<passed>\d+)\s+(?P<failed>\d+)\s+(?P<gen>[0-9.]+)", t, re.M)
if not m:
  # table line like: gemma4-31b             PASS           13      0    37.3
  m=re.search(r"^(\S+)\s+(PASS|GEN_FAIL|FAIL|PARSE_FAIL)\s+(\d+)\s+(\d+)\s+([0-9.]+)", t, re.M)
  if not m:
    print("{}")
  else:
    print('{"model":"%s","status":"%s","passed":%s,"failed":%s,"wall_s":%s}' % m.groups())
else:
  print('{"model":"%(model)s","status":"%(status)s","passed":%(passed)s,"failed":%(failed)s,"wall_s":%(gen)s}' % m.groupdict())
PY
}

parse_server_metrics() {
  local mid="$1" after_ts="$2"
  python3 - <<PY
import re, pathlib
log=pathlib.Path("$LOG_DIR/omlx-serve-fg.log")
text=log.read_text(errors="ignore") if log.exists() else ""
# last chat completion for this model after marker
pat=re.compile(r"Chat completion: model=%s, (?P<tok>\d+) tokens in (?P<sec>[0-9.]+)s \((?P<tps>[0-9.]+) tok/s\)" % re.escape("$mid"))
hits=list(pat.finditer(text))
accept=None
for m in re.finditer(r"accept=(\d+)/(\d+) \(([0-9.]+)%\).*tok/cycle=([0-9.]+)", text):
  accept={"accepted":int(m.group(1)),"proposed":int(m.group(2)),"pct":float(m.group(3)),"tok_cycle":float(m.group(4))}
last=hits[-1].groupdict() if hits else {}
import json
print(json.dumps({"decode": last, "accept": accept}))
PY
}

download_draft() {
  local repo="$1" dest="$2"
  if [[ -f "$dest/model.safetensors" || -f "$dest/model.safetensors.index.json" ]]; then
    echo "draft have: $dest"
    return 0
  fi
  echo "downloading $repo -> $dest"
  HF_XET_HIGH_PERFORMANCE=1 hf download "$repo" --local-dir "$dest" \
    2>&1 | tee "$LOG_DIR/dl-$(basename "$dest").log"
  du -sh "$dest"
}

run_one() {
  local short="$1" mid="$2" repo="$3" dname="$4" is_brain="$5"
  local draft="$DRAFT_ROOT/$dname"
  local off_log="$LOG_DIR/coding-eval-${short}-nodflash.log"
  local on_log="$LOG_DIR/coding-eval-${short}-dflash.log"

  download_draft "$repo" "$draft"
  ensure_omlx

  local meta_dir="$ROOT/generated/dflash-ab/$short"
  mkdir -p "$meta_dir"

  echo "==== $short OFF ===="
  set_dflash "$mid" "false" "$draft"
  # Avoid re-pinning gpt-oss between A/B legs (causes HTTP 409 races).
  python3 "$ROOT/tests/coding_eval/run_eval.py" "$short" --keep-work --no-restore-brain 2>&1 | tee "$off_log"
  parse_eval "$off_log" >"$meta_dir/off.json"
  parse_server_metrics "$mid" "" >"$meta_dir/off_metrics.json"

  echo "==== $short ON ===="
  ensure_omlx
  set_dflash "$mid" "true" "$draft"
  # Give DFlash attach / prior unload a moment before the next generate.
  sleep 5
  python3 "$ROOT/tests/coding_eval/run_eval.py" "$short" --keep-work --no-restore-brain 2>&1 | tee "$on_log"
  parse_eval "$on_log" >"$meta_dir/on.json"
  parse_server_metrics "$mid" "" >"$meta_dir/on_metrics.json"

  python3 - <<PY
import json, time
from pathlib import Path
base=Path("$meta_dir")
row={
  "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
  "short": "$short",
  "model_id": "$mid",
  "draft": "$draft",
  "draft_repo": "$repo",
  "is_brain": bool(int("$is_brain")),
  "off": json.loads(base.joinpath("off.json").read_text() or "{}"),
  "on": json.loads(base.joinpath("on.json").read_text() or "{}"),
  "off_metrics": json.loads(base.joinpath("off_metrics.json").read_text() or "{}"),
  "on_metrics": json.loads(base.joinpath("on_metrics.json").read_text() or "{}"),
}
with open("$RESULTS","a") as f:
  f.write(json.dumps(row)+"\n")
print(json.dumps(row, indent=2))
PY
}

# Resolve which targets to run
TARGETS=()
if [[ $# -gt 0 ]]; then
  for want in "$@"; do
    found=0
    for row in "${DEFAULT_TARGETS[@]}"; do
      IFS='|' read -r short mid repo dname brain <<<"$row"
      if [[ "$short" == "$want" ]]; then
        TARGETS+=("$row"); found=1; break
      fi
    done
    if [[ $found -eq 0 ]]; then
      echo "unknown target: $want" >&2
      exit 2
    fi
  done
else
  TARGETS=("${DEFAULT_TARGETS[@]}")
fi

echo "dflash-coding-ab"
echo "  results -> $RESULTS"
echo "  targets : ${#TARGETS[@]}"
echo

for row in "${TARGETS[@]}"; do
  IFS='|' read -r short mid repo dname brain <<<"$row"
  run_one "$short" "$mid" "$repo" "$dname" "$brain"
done

echo
echo "done. appended to $RESULTS"
