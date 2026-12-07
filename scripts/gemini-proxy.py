#!/usr/bin/env python3
"""Route a prompt to the right Gemini surface.

Surfaces:
  api          Gemini API (AI Studio key). Good for cheap, repeatable text.
  antigravity  Local Antigravity CLI (`agy -p`). Allowed as a tool/subagent.
  colab        Colab's bundled `agy`. Needs a human sign-in per runtime.
  app          Gemini app. Human relay only; no API, no automation.

The proxy never extracts OAuth tokens. For `app` and `colab` it writes a
batch file and copies the prompt to the clipboard, like a meat prompt proxy.

Usage:
  gemini-proxy.py route "prompt"
  gemini-proxy.py run --route auto --profile review "prompt"
  gemini-proxy.py run --route antigravity --cwd ~/repo "prompt"
  gemini-proxy.py run --route api --model gemini-3.6-flash "prompt"
  gemini-proxy.py relay --surface app "prompt"
  gemini-proxy.py save 20261205-... answer.txt
  gemini-proxy.py list
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODELS = ["gemini-2.5-flash-lite", "gemini-3.6-flash", "gemini-4-hydrogen", "gemini-3.8-flash"]
DEFAULT_KEY_FILE = Path.home() / ".config" / "opencode" / "secrets" / "gemini.key"
STORE = Path(os.environ.get("GEMINI_PROXY_DIR", Path.home() / ".local" / "share" / "gemini-proxy"))
RUN_LOG = STORE / "runs.jsonl"
RESPONSE_MARK = "## Response"

PROFILES = {
    "none": "",
    "review": (
        "You are a strict code reviewer. Prioritize correctness, security, and failure modes over style. "
        "Cite files and lines when the context provides them. Output findings ordered by severity, "
        "then open questions. Do not invent code that is not in the context."
    ),
    "research": (
        "You are a research assistant. Separate facts, inferences, and unknowns. Give source URLs with "
        "dates when you have them. If a source is missing, say so instead of guessing. Prefer primary "
        "sources over summaries."
    ),
    "writing": (
        "You write concise Japanese technical documents. Preserve the user's meaning and constraints. "
        "Avoid decoration, vague subjects, and copied marketing tone. Use headings and tables only when "
        "they make the content easier to scan."
    ),
    "plan": (
        "You produce an implementation plan. List assumptions, ordered steps, risks, rollback, and how to "
        "verify each step. Do not write production code unless the user asks for it."
    ),
    "extract": (
        "Return only JSON that matches the requested schema. No prose outside the JSON. If a value is "
        "unknown, use null rather than guessing."
    ),
    "orchestrator": (
        "You are the orchestrator. Decompose the goal into independent work packages. For each package, "
        "state the worker (free-explore, nvidia-fast, amd-long-context, Antigravity, Colab, or a human), "
        "the inputs, the expected output, and how to verify it. Keep the plan minimal and ordered. "
        "Do not write production code. Call out assumptions and the first failing check."
    ),
}


def slug(text: str, limit: int = 40) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    text = re.sub(r"[\s_]+", "-", text)
    return (text[:limit].strip("-") or "prompt")


def copy_to_clipboard(text: str) -> str:
    for command in (["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"]):
        if shutil.which(command[0]) is None:
            continue
        try:
            subprocess.run(
                command,
                input=text.encode(),
                check=True,
                timeout=5,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return command[0]
        except (subprocess.SubprocessError, OSError):
            continue
    return ""


def open_url(url: str) -> bool:
    if shutil.which("xdg-open") is None:
        return False
    try:
        subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def api_keys() -> list[str]:
    keys: list[str] = []
    if DEFAULT_KEY_FILE.exists():
        file_key = DEFAULT_KEY_FILE.read_text(encoding="utf-8").strip().lstrip("\ufeff")
        if file_key:
            keys.append(file_key)
    env_key = os.environ.get("GEMINI_API_KEY", "").strip().lstrip("\ufeff")
    if env_key and env_key not in keys:
        keys.append(env_key)
    return keys


def log_run(record: dict) -> None:
    STORE.mkdir(parents=True, exist_ok=True)
    with RUN_LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def recommend(prompt: str, confidential: bool) -> tuple[str, str]:
    text = prompt.lower()
    if confidential:
        return "api", "機密扱い。有料の Gemini API か、データ管理を確認した surface だけを使う"
    if any(word in text for word in ["colab", "notebook", ".ipynb", "gpu", "tpu", "kaggle", "dataset"]):
        return "colab", "Colab のノートブックと GPU が前提。ランタイム内の agy が向く"
    if any(
        word in text
        for word in [
            "repo",
            "repository",
            "codebase",
            "git",
            "test",
            "build",
            "typescript",
            "rust",
            "コード",
            "ファイル",
            "リポジトリ",
            "テスト",
            "実装",
            "修正",
            "デバッグ",
            "ビルド",
            "依存",
        ]
    ):
        return "antigravity", "ローカルのファイルとコマンドを見る必要がある。agy をサブエージェントとして使う"
    if any(word in text for word in ["最新", "ニュース", "調べ", "検索", "web", "比較", "市場", "出典"]):
        return "task", "Web 参照と調査。Gemini アプリの Task + Gemini 4 Neon に渡す"
    return "api", "短いテキスト処理。API が最も再現性が高い"


def call_api(prompt: str, model: str, profile: str, max_tokens: int, key: str, timeout: float) -> dict:
    body: dict = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2},
    }
    if profile:
        body["systemInstruction"] = {"parts": [{"text": profile}]}
    request = urllib.request.Request(
        f"{API_BASE}/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key, "User-Agent": "gemini-proxy/1.0"},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        detail = error.read().decode(errors="replace")
        try:
            message = json.loads(detail).get("error", {}).get("message", detail)
        except ValueError:
            message = detail
        raise ApiError(error.code, message) from None
    elapsed = time.monotonic() - started
    candidates = payload.get("candidates") or []
    parts = ((candidates[0] if candidates else {}).get("content") or {}).get("parts") or []
    text = "".join(part.get("text", "") for part in parts).strip()
    return {
        "text": text,
        "model": payload.get("modelVersion", model),
        "usage": payload.get("usageMetadata", {}),
        "latency": round(elapsed, 2),
        "finish": (candidates[0] if candidates else {}).get("finishReason"),
    }


class ApiError(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def run_api(prompt: str, models: list[str], profile: str, max_tokens: int, timeout: float, json_out: bool) -> int:
    keys = api_keys()
    if not keys:
        print("gemini-proxy: GEMINI_API_KEY is not set and secrets/gemini.key is missing", file=sys.stderr)
        return 2
    errors: list[str] = []
    for key_index, key in enumerate(keys):
        for model in models:
            try:
                result = call_api(prompt, model, profile, max_tokens, key, timeout)
            except ApiError as error:
                errors.append(f"key{key_index + 1}/{model}: HTTP {error.code} {error.message[:160]}")
                if error.code == 400 and "API key not valid" in error.message:
                    break  # try the next key
                if error.code in (400, 401, 403):
                    return 1
                continue
            return _finish_api(result, prompt, json_out)
    print("gemini-proxy: all API models failed:\n  " + "\n  ".join(errors), file=sys.stderr)
    return 1


def _finish_api(result: dict, prompt: str, json_out: bool) -> int:
    if not result["text"]:
        print(f"gemini-proxy: empty response ({result['finish']})", file=sys.stderr)
        return 1
    if json_out:
        print(json.dumps({"route": "api", **result}, ensure_ascii=False))
    else:
        print(result["text"])
        usage = result["usage"]
        print(
            f"[gemini-proxy] api {result['model']} {result['latency']}s "
            f"in={usage.get('promptTokenCount', '?')} out={usage.get('candidatesTokenCount', '?')}",
            file=sys.stderr,
        )
    log_run(
        {
            "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "route": "api",
            "model": result["model"],
            "latency": result["latency"],
            "usage": result["usage"],
            "chars": len(prompt),
        }
    )
    return 0


def run_antigravity(prompt: str, model: str | None, effort: str | None, cwd: str | None, timeout: float, unsafe: bool, json_out: bool) -> int:
    if shutil.which("agy") is None:
        print("gemini-proxy: agy is not installed", file=sys.stderr)
        return 2
    command = ["agy", "-p", prompt, "--output-format", "json", "--print-timeout", f"{int(timeout)}s"]
    if model:
        command += ["--model", model]
    if effort:
        command += ["--effort", effort]
    if unsafe:
        command.append("--dangerously-skip-permissions")
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=Path(cwd).expanduser() if cwd else None,
            capture_output=True,
            text=True,
            timeout=timeout + 30,
        )
    except subprocess.TimeoutExpired:
        print(f"gemini-proxy: agy did not finish within {int(timeout) + 30}s", file=sys.stderr)
        return 1
    elapsed = round(time.monotonic() - started, 2)
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout).strip()[-500:]
        hint = ""
        if "sign in" in detail.lower():
            hint = "\n  hint: run `agy` once in a terminal and sign in"
        print(f"gemini-proxy: agy exited {completed.returncode}: {detail}{hint}", file=sys.stderr)
        return 1
    raw = completed.stdout.strip()
    try:
        payload = json.loads(raw)
    except ValueError:
        payload = {"response": raw}
    text = (payload.get("response") or "").strip()
    if not text:
        print("gemini-proxy: agy returned an empty response", file=sys.stderr)
        return 1
    if json_out:
        print(json.dumps({"route": "antigravity", "latency": elapsed, **payload}, ensure_ascii=False))
    else:
        print(text)
        usage = payload.get("usage") or {}
        print(
            f"[gemini-proxy] antigravity {payload.get('duration_seconds', elapsed)}s "
            f"in={usage.get('input_tokens', '?')} out={usage.get('output_tokens', '?')}",
            file=sys.stderr,
        )
    log_run(
        {
            "at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "route": "antigravity",
            "latency": elapsed,
            "usage": payload.get("usage", {}),
            "chars": len(prompt),
            "model": model or "",
        }
    )
    return 0


def create_relay(surface: str, prompt: str, profile: str, open_window: bool, clipboard: bool) -> int:
    STORE.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = STORE / f"{stamp}-{surface}-{slug(prompt)}.md"
    model = "Gemini 4 Neon" if surface == "task" else ""
    instruction = PROFILES.get(profile, "")
    path.write_text(
        f"# Gemini relay {surface} {stamp}\n\n"
        f"- surface: {surface}\n"
        + (f"- model: {model}\n" if model else "")
        + f"- profile: {profile or 'none'}\n"
        f"- copied: {'yes' if clipboard else 'no'}\n"
        f"- created: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}\n\n"
        + (f"## System instruction\n\n{instruction}\n\n" if instruction else "")
        + f"## Prompt\n\n{prompt}\n",
        encoding="utf-8",
    )
    clipboard_text = f"{instruction}\n\n{prompt}" if instruction else prompt
    copied = copy_to_clipboard(clipboard_text) if clipboard else ""
    opened = False
    if open_window:
        opened = open_url(
            "https://colab.research.google.com/"
            if surface == "colab"
            else "https://gemini.google.com/app"
        )
    print(path)
    if clipboard:
        print(f"clipboard: {copied or 'unavailable (copy from the file)'}")
    if open_window:
        print(f"opened: {'yes' if opened else 'no'}")
    target = {
        "app": "Gemini app",
        "task": "Gemini app (select Gemini 4 Neon, then switch the composer to Task mode)",
        "colab": "Colab notebook terminal running agy",
    }[surface]
    print(
        f"next: paste into the {target}, then run: "
        f"gemini-proxy.py save {path.name} <answer-file|->",
        file=sys.stderr,
    )
    return 0


HANDOFF_TEMPLATE = """# HANDOFF

## 現在の進捗

## 次にやってほしいこと

## 守るルール

## 参照ファイル

"""


def create_relay_dir(root: Path, force: bool) -> int:
    root = root.expanduser()
    (root / "in").mkdir(parents=True, exist_ok=True)
    (root / "out").mkdir(parents=True, exist_ok=True)
    handoff = root / "HANDOFF.md"
    if handoff.exists() and not force:
        print(f"keep: {handoff} (exists)", file=sys.stderr)
    else:
        handoff.write_text(HANDOFF_TEMPLATE, encoding="utf-8")
    print(root)
    print(f"handoff: {handoff}")
    print(f"in: {root / 'in'}")
    print(f"out: {root / 'out'}")
    print(
        "note: keep .git, node_modules and build outputs out of the synced folder",
        file=sys.stderr,
    )
    return 0


def batches() -> list[Path]:
    return sorted(STORE.glob("*.md"))


def resolve(target: str) -> Path:
    path = Path(target).expanduser()
    if path.exists():
        return path
    matches = [batch for batch in batches() if batch.name.startswith(target)]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f"gemini-proxy: no batch matches {target!r}")
    raise SystemExit(f"gemini-proxy: ambiguous batch {target!r}: " + ", ".join(m.name for m in matches))


def main() -> int:
    parser = argparse.ArgumentParser(description="Route prompts to the right Gemini surface.")
    sub = parser.add_subparsers(dest="command", required=True)

    route = sub.add_parser("route", help="recommend a surface without calling it")
    route.add_argument("prompt")
    route.add_argument("--confidential", action="store_true")

    run = sub.add_parser("run", help="send the prompt to one surface")
    run.add_argument("prompt", nargs="?")
    run.add_argument("--stdin", action="store_true", help="read prompt text from stdin")
    run.add_argument("--route", default="auto", choices=["auto", "api", "antigravity", "colab", "app", "task"])
    run.add_argument("--profile", default="none", choices=sorted(PROFILES))
    run.add_argument("--model", help="API model or agy model")
    run.add_argument("--effort", help="agy reasoning effort (low|medium|high|xhigh|max)")
    run.add_argument("--cwd", help="working directory for agy")
    run.add_argument("--max-tokens", type=int, default=2048)
    run.add_argument("--timeout", type=float, default=180.0)
    run.add_argument("--confidential", action="store_true", help="refuse the free/unknown API route")
    run.add_argument("--paid", action="store_true", help="confirm the API key is billed for confidential data")
    run.add_argument("--unsafe", action="store_true", help="pass --dangerously-skip-permissions to agy")
    run.add_argument("--json", action="store_true")
    run.add_argument("--no-open", dest="open_window", action="store_false")
    run.add_argument("--no-clipboard", dest="clipboard", action="store_false")
    run.set_defaults(open_window=True, clipboard=True)

    relay = sub.add_parser("relay", help="create a human relay batch")
    relay.add_argument("prompt")
    relay.add_argument("--surface", required=True, choices=["app", "colab", "task"])
    relay.add_argument("--profile", default="none", choices=sorted(PROFILES))
    relay.add_argument("--no-open", dest="open_window", action="store_false")
    relay.add_argument("--no-clipboard", dest="clipboard", action="store_false")
    relay.set_defaults(open_window=True, clipboard=True)

    relay_dir = sub.add_parser("relay-dir", help="create a Google Drive handoff folder")
    relay_dir.add_argument("--root", required=True, help="e.g. ~/Google Drive/My Drive/neon-relay")
    relay_dir.add_argument("--force", action="store_true", help="overwrite HANDOFF.md")
    relay_dir.set_defaults(func=None)

    save = sub.add_parser("save", help="attach an answer to a relay batch")
    save.add_argument("batch")
    save.add_argument("response")

    listing = sub.add_parser("list", help="list relay batches")
    show = sub.add_parser("show", help="print a relay batch")
    show.add_argument("batch")

    args = parser.parse_args()

    if args.command == "route":
        surface, reason = recommend(args.prompt, args.confidential)
        print(json.dumps({"surface": surface, "reason": reason}, ensure_ascii=False))
        return 0
    if args.command == "relay":
        return create_relay(args.surface, args.prompt, args.profile, args.open_window, args.clipboard)
    if args.command == "relay-dir":
        return create_relay_dir(Path(args.root), args.force)
    if args.command == "save":
        path = resolve(args.batch)
        response = sys.stdin.read() if args.response == "-" else Path(args.response).expanduser().read_text(encoding="utf-8")
        response = response.strip()
        if not response:
            print("gemini-proxy: empty response", file=sys.stderr)
            return 2
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"\n{RESPONSE_MARK}\n\n{response}\n")
        print(path)
        return 0
    if args.command == "list":
        for path in batches():
            text = path.read_text(encoding="utf-8")
            status = "answered" if RESPONSE_MARK in text else "pending"
            print(f"{status}\t{path.name}")
        return 0
    if args.command == "show":
        print(resolve(args.batch).read_text(encoding="utf-8"))
        return 0

    if args.stdin and args.prompt is not None:
        print("gemini-proxy: cannot combine --stdin with prompt argument", file=sys.stderr)
        return 2
    prompt_text = sys.stdin.read().strip() if args.stdin else (args.prompt or "").strip()
    if not prompt_text:
        print("gemini-proxy: empty prompt (pass prompt or --stdin)", file=sys.stderr)
        return 2

    surface = args.route
    if surface == "auto":
        surface, reason = recommend(prompt_text, args.confidential)
        print(f"[gemini-proxy] route={surface}: {reason}", file=sys.stderr)
    if surface in ("app", "colab", "task"):
        return create_relay(surface, prompt_text, args.profile, args.open_window, args.clipboard)
    if args.confidential and not args.paid:
        print("gemini-proxy: --confidential needs --paid (or use app/colab with data controls checked)", file=sys.stderr)
        return 2
    profile = PROFILES[args.profile]
    if surface == "api":
        models = [args.model] if args.model else DEFAULT_MODELS
        return run_api(prompt_text, models, profile, args.max_tokens, args.timeout, args.json)
    if surface == "antigravity":
        return run_antigravity(prompt_text, args.model, args.effort, args.cwd, args.timeout, args.unsafe, args.json)
    print(f"gemini-proxy: unsupported route {surface}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
