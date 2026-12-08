#!/usr/bin/env python3
"""Run coding challenges against one or more oMLX models.

    ./tests/coding_eval/run_eval.py
    ./tests/coding_eval/run_eval.py qwen3-coder-next glm47-flash
    ./tests/coding_eval/run_eval.py --challenge jobqueue qwen4-35b-a3b

For each model: prompt → extract module → pytest our hidden tests → scorecard.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EVAL_DIR = os.path.dirname(os.path.abspath(__file__))
WORK_ROOT = os.path.join(EVAL_DIR, "work")
ENV_FILE = os.path.join(REPO_ROOT, ".env")

CHALLENGES = {
    "ledger": {
        "title": "idempotent ledger",
        "prompt": os.path.join(EVAL_DIR, "PROMPT.md"),
        "tests": os.path.join(EVAL_DIR, "tests", "test_ledger.py"),
        "module": "ledger.py",
        "class_name": "class Ledger",
        "test_filename": "test_ledger.py",
    },
    "jobqueue": {
        "title": "visibility-timeout job queue",
        "prompt": os.path.join(EVAL_DIR, "PROMPT_jobqueue.md"),
        "tests": os.path.join(EVAL_DIR, "tests", "test_jobqueue.py"),
        "module": "queue.py",
        "class_name": "class JobQueue",
        "test_filename": "test_jobqueue.py",
    },
}

DEFAULT_MODELS = [
    "qwen3-coder-30b",
    "glm47-flash",
    "qwen3-coder-next",
    "glm45-air",
]

BRAIN_MODELS = {
    "qwen3-coder-next",
    "glm45-air",
    "qwen35-122b-a10b",
    "gpt-oss-120b",
    "qwen38-flash-next",
    "qwen4-35b-a3b",
}
PRIMARY_BRAIN_ID = "gpt-oss-120b-MXFP4-Q4"

MODEL_ID_MAP = {
    "gpt-oss-120b": "gpt-oss-120b-MXFP4-Q4",
    "qwen3-coder-30b": "Qwen3-Coder-30B-A3B-Instruct-4bit",
    "qwen3-coder-next": "Qwen3-Coder-Next-4bit",
    "glm47-flash": "GLM-4.7-Flash-4bit",
    "glm45-air": "GLM-4.5-Air-4bit",
    "qwen35-35b-a3b": "Qwen3.5-35B-A3B-4bit",
    "qwen35-122b-a10b": "Qwen3.5-122B-A10B-4bit",
    "aris-38-27b": "Aris-3.8-27B-MLX-8bit",
    "muse-glimmer-30b": "Muse-Glimmer-30B-4bit",
    "gemma4-12b": "gemma-4-12B-it-4bit",
    "gemma4-31b": "gemma-4-31b-it-4bit",
    "inkling2-mini": "Inkling-2-Mini-oQ4e-mtp",
    "qwen38-flash-next": "Qwen3.8-Flash-Next-oQ4e-mtp",
    "qwen4-35b-a3b": "Qwen4-35B-A3B-oQ4e-mtp",
}

FENCE_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def load_dotenv(path: str) -> dict[str, str]:
    out: dict[str, str] = {}
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


DOTENV = load_dotenv(ENV_FILE)


def setting(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name) or DOTENV.get(name) or default


def api(method: str, url: str, key: str | None, body: dict | None = None, timeout: float = 600):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            return resp.status, (json.loads(raw) if raw.strip() else None)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        try:
            detail = json.loads(detail)
        except json.JSONDecodeError:
            pass
        return exc.code, detail
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc)


def admin_model_id(base: str, key: str, alias_or_name: str) -> str | None:
    status, payload = api("GET", f"{base}/admin/api/models", key, timeout=30)
    if status != 200 or not isinstance(payload, dict):
        return None
    items = payload if isinstance(payload, list) else payload.get("data") or []
    if isinstance(payload, dict) and not items:
        pass
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        for v in payload.values():
            if isinstance(v, list) and v and isinstance(v[0], dict) and "id" in v[0]:
                items = v
                break
        if not items and all(isinstance(v, dict) for v in payload.values()):
            items = list(payload.values())

    alias_or_name = alias_or_name.lower()
    for m in items or []:
        mid = str(m.get("id") or "")
        alias = str((m.get("settings") or {}).get("model_alias") or m.get("model_alias") or "")
        display = str(m.get("display_name") or m.get("name") or "")
        if alias_or_name in {mid.lower(), alias.lower(), display.lower()}:
            return mid
        if alias_or_name.replace("_", "-") in mid.lower():
            return mid
        if MODEL_ID_MAP.get(alias_or_name) == mid:
            return mid
    return mapping_fallback(alias_or_name)


def mapping_fallback(name: str) -> str | None:
    return MODEL_ID_MAP.get(name)


def ensure_capacity_for(base: str, key: str, model: str) -> None:
    """Make room for brain-sized models. Skip unloading when the target IS gpt-oss."""
    if model not in BRAIN_MODELS:
        return
    target_id = mapping_fallback(model)
    competing = (
        "Qwen3-Coder-Next-4bit",
        "GLM-4.5-Air-4bit",
        "Qwen3.5-122B-A10B-4bit",
        "Qwen3.8-Flash-Next-oQ4e-mtp",
        "Qwen4-35B-A3B-oQ4e-mtp",
    )
    if target_id == PRIMARY_BRAIN_ID:
        print(f"  prep: keep {PRIMARY_BRAIN_ID}; unload competing brains")
        for other in competing:
            api("POST", f"{base}/admin/api/models/{other}/unload", key, timeout=60)
        api("PUT", f"{base}/admin/api/models/{PRIMARY_BRAIN_ID}/settings", key,
            {"is_pinned": True}, timeout=60)
        api("POST", f"{base}/admin/api/models/{PRIMARY_BRAIN_ID}/load", key, timeout=300)
        return
    print(f"  prep: unpin/unload {PRIMARY_BRAIN_ID} for brain-sized model")
    api("PUT", f"{base}/admin/api/models/{PRIMARY_BRAIN_ID}/settings", key,
        {"is_pinned": False}, timeout=60)
    api("POST", f"{base}/admin/api/models/{PRIMARY_BRAIN_ID}/unload", key, timeout=120)
    for other in competing:
        if other != target_id:
            api("POST", f"{base}/admin/api/models/{other}/unload", key, timeout=60)


def restore_primary_brain(base: str, key: str) -> None:
    print("  restore: pin/load primary gpt-oss brain")
    for other in (
        "Qwen3-Coder-Next-4bit",
        "GLM-4.5-Air-4bit",
        "GLM-4.7-Flash-4bit",
        "Qwen3-Coder-30B-A3B-Instruct-4bit",
        "Qwen3.5-35B-A3B-4bit",
        "Qwen3.5-122B-A10B-4bit",
        "Aris-3.8-27B-MLX-8bit",
        "Muse-Glimmer-30B-4bit",
        "gemma-4-12B-it-4bit",
        "gemma-4-31b-it-4bit",
        "Inkling-2-Mini-oQ4e-mtp",
        "Qwen3.8-Flash-Next-oQ4e-mtp",
        "Qwen4-35B-A3B-oQ4e-mtp",
    ):
        api("POST", f"{base}/admin/api/models/{other}/unload", key, timeout=60)
    api("PUT", f"{base}/admin/api/models/{PRIMARY_BRAIN_ID}/settings", key,
        {"is_pinned": True}, timeout=60)
    api("POST", f"{base}/admin/api/models/{PRIMARY_BRAIN_ID}/load", key, timeout=300)


def extract_source(text: str, class_name: str) -> str | None:
    if not text:
        return None
    matches = FENCE_RE.findall(text)
    if matches:
        return max(matches, key=len).strip() + "\n"
    if class_name in text:
        return text.strip() + "\n"
    return None


def _coerce_effort(raw: str | float | None) -> str | float | None:
    """Pass through numeric effort or named preset; None means harness default."""
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip()
    if not s:
        return None
    try:
        return float(s)
    except ValueError:
        return s


def ask_model(
    base: str,
    key: str,
    model: str,
    prompt: str,
    max_tokens: int,
    timeout: float,
    module_name: str,
    reasoning_effort: str | float | None = None,
):
    user_prompt = prompt
    system = (
        "You are a careful Python engineer. Follow the user's specification exactly. "
        f"Output only a single Python code fence containing {module_name}."
    )
    if reasoning_effort is None:
        system = (
            "You are a careful Python engineer. Follow the user's specification exactly. "
            "Do not use chain-of-thought. "
            f"Output only a single Python code fence containing {module_name}."
        )
    body: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.0,
        "max_tokens": max_tokens,
    }
    effort = _coerce_effort(reasoning_effort)
    if effort is not None:
        body["chat_template_kwargs"] = {"reasoning_effort": effort}
        if isinstance(effort, (int, float)) and float(effort) <= 0.0:
            body["chat_template_kwargs"]["enable_thinking"] = False
        elif isinstance(effort, str) and effort.lower() in {"none", "off", "minimal", "low"}:
            if effort.lower() in {"none", "off"}:
                body["chat_template_kwargs"]["enable_thinking"] = False
    elif (
        model.startswith("glm")
        or model.startswith("aris")
        or model.startswith("muse")
        or model.startswith("gemma")
        or model.startswith("qwen")
        or model.startswith("inkling")
    ):
        body["chat_template_kwargs"] = {"enable_thinking": False}
        body["messages"][1]["content"] = user_prompt + "\n\n/nothink"
    t0 = time.time()
    status, resp = api("POST", f"{base}/v1/chat/completions", key, body, timeout=timeout)
    elapsed = time.time() - t0
    return status, resp, elapsed


def run_pytest(work_dir: str, test_filename: str) -> tuple[int, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = work_dir + os.pathsep + env.get("PYTHONPATH", "")
    py = sys.executable
    for cand in ("python3.12", "python3.11", "python3.10"):
        found = shutil.which(cand)
        if found:
            try:
                subprocess.run([found, "-c", "import pytest"], check=True, capture_output=True)
                py = found
                break
            except Exception:
                continue
    proc = subprocess.run(
        [py, "-m", "pytest", "-q", os.path.join(work_dir, test_filename)],
        cwd=work_dir,
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    if py != sys.executable:
        out = f"(pytest via {py})\n" + out
    return proc.returncode, out


def parse_pytest_counts(output: str) -> tuple[int, int]:
    """Return (passed, failed) from pytest -q summary if present."""
    passed = failed = 0
    m = re.search(r"(\d+)\s+passed", output)
    if m:
        passed = int(m.group(1))
    m = re.search(r"(\d+)\s+failed", output)
    if m:
        failed = int(m.group(1))
    m = re.search(r"(\d+)\s+error", output)
    if m:
        failed += int(m.group(1))
    return passed, failed


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("models", nargs="*", default=DEFAULT_MODELS)
    p.add_argument(
        "--challenge",
        choices=sorted(CHALLENGES),
        default="ledger",
        help="coding challenge to run (default: ledger)",
    )
    p.add_argument("--base", default=None, help="oMLX base URL")
    p.add_argument("--max-tokens", type=int, default=None)
    p.add_argument("--timeout", type=float, default=600.0)
    p.add_argument("--keep-work", action="store_true", help="do not wipe work/ beforehand")
    p.add_argument("--no-restore-brain", action="store_true")
    p.add_argument(
        "--reasoning-effort",
        default=None,
        help="Pass chat_template_kwargs.reasoning_effort (e.g. 0.0, 0.3, 0.7, 0.9, medium, high)",
    )
    args = p.parse_args()

    challenge = CHALLENGES[args.challenge]
    max_tokens = args.max_tokens
    if max_tokens is None:
        max_tokens = 12288 if args.challenge == "jobqueue" else 8192

    base = (args.base or setting("OMLX_URL") or setting("UPSTREAM_URL") or "http://localhost:8000")
    base = base.rstrip("/")
    key = setting("OMLX_API_KEY") or setting("MODEL_API_KEY")
    if not key:
        die("set OMLX_API_KEY")

    prompt_path = challenge["prompt"]
    tests_src = challenge["tests"]
    module_name = challenge["module"]
    class_name = challenge["class_name"]
    test_filename = challenge["test_filename"]

    if not os.path.isfile(prompt_path):
        die(f"missing {prompt_path}")
    prompt = open(prompt_path, encoding="utf-8").read()
    if not os.path.isfile(tests_src):
        die(f"missing {tests_src}")

    if not args.keep_work and os.path.isdir(WORK_ROOT):
        shutil.rmtree(WORK_ROOT)
    os.makedirs(WORK_ROOT, exist_ok=True)

    try:
        import pytest  # noqa: F401
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pytest"])

    effort = _coerce_effort(args.reasoning_effort)
    effort_tag = None if effort is None else str(effort).replace("/", "_")

    results = []
    print(f"coding eval — {challenge['title']}")
    print(f"  challenge: {args.challenge}")
    print(f"  endpoint : {base}/v1")
    print(f"  models   : {', '.join(args.models)}")
    print(f"  max_tok  : {max_tokens}")
    if effort is not None:
        print(f"  effort   : {effort}")
    print(f"  work     : {WORK_ROOT}")
    print()

    try:
        for model in args.models:
            label = model if effort_tag is None else f"{model}@effort={effort_tag}"
            print(f"=== {label} ===")
            ensure_capacity_for(base, key, model)
            work_name = model.replace("/", "_")
            if effort_tag is not None:
                work_name = f"{work_name}-effort-{effort_tag}"
            work = os.path.join(WORK_ROOT, work_name)
            os.makedirs(work, exist_ok=True)
            shutil.copy2(tests_src, os.path.join(work, test_filename))

            status, resp, elapsed = ask_model(
                base,
                key,
                model,
                prompt,
                max_tokens,
                args.timeout,
                module_name,
                reasoning_effort=effort,
            )
            raw_path = os.path.join(work, "raw_response.json")
            with open(raw_path, "w", encoding="utf-8") as fh:
                json.dump(
                    {
                        "status": status,
                        "elapsed_s": elapsed,
                        "challenge": args.challenge,
                        "reasoning_effort": effort,
                        "response": resp,
                    },
                    fh,
                    indent=2,
                )

            if status != 200 or not isinstance(resp, dict):
                print(f"  generate: FAIL http {status} ({elapsed:.1f}s)")
                results.append((label, "GEN_FAIL", 0, 0, elapsed, str(resp)[:200]))
                continue

            message = ((resp.get("choices") or [{}])[0].get("message") or {})
            content = message.get("content") or ""
            reasoning = message.get("reasoning_content") or message.get("reasoning") or ""
            with open(os.path.join(work, "raw_content.md"), "w", encoding="utf-8") as fh:
                fh.write(content)
            if reasoning:
                with open(os.path.join(work, "reasoning_content.md"), "w", encoding="utf-8") as fh:
                    fh.write(str(reasoning))

            usage = resp.get("usage") or {}
            completion_tokens = usage.get("completion_tokens")
            if completion_tokens is not None:
                print(f"  usage   : completion_tokens={completion_tokens}")

            src = extract_source(content, class_name)
            if not src or class_name not in src:
                src = extract_source((content or "") + "\n" + str(reasoning or ""), class_name)
            if not src or class_name not in src:
                print(f"  generate: FAIL no {module_name} extract ({elapsed:.1f}s)")
                results.append((label, "PARSE_FAIL", 0, 0, elapsed, f"no {class_name}"))
                continue

            module_path = os.path.join(work, module_name)
            with open(module_path, "w", encoding="utf-8") as fh:
                fh.write(src)
            print(f"  generate: OK  {elapsed:.1f}s  ({len(src)} bytes)")

            code, output = run_pytest(work, test_filename)
            with open(os.path.join(work, "pytest.out"), "w", encoding="utf-8") as fh:
                fh.write(output)
            passed, failed = parse_pytest_counts(output)
            status_label = "PASS" if code == 0 else "FAIL"
            print(f"  pytest  : {status_label}  {passed} passed, {failed} failed"
                  + (f"  (exit {code})" if code else ""))
            if code != 0:
                for line in output.splitlines():
                    if "FAILED" in line or "ERROR" in line:
                        print(f"    {line}")
            results.append((label, status_label, passed, failed, elapsed, ""))
            print()
    finally:
        if not args.no_restore_brain:
            restore_primary_brain(base, key)

    print("=" * 70)
    print(f"{'model':<28} {'status':<10} {'passed':>6} {'failed':>6} {'gen_s':>7}")
    print("-" * 70)
    for model, st, passed, failed, elapsed, _ in results:
        print(f"{model:<28} {st:<10} {passed:>6} {failed:>6} {elapsed:>7.1f}")
    print()
    print(f"artifacts under {WORK_ROOT}/<model>/")


if __name__ == "__main__":
    main()
