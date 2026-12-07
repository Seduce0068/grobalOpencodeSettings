#!/usr/bin/env python3
"""Meat prompt proxy for DeepAI Code's free models.

DeepAI's API needs a Pro subscription (the free tier only exists inside the
DeepAI Code GUI), so the free workflow is a human-in-the-loop (HITL) relay:

  1. deepai-relay.py new "your prompt"         # save batch + copy 1-line trigger + notify/open GUI
  2. Paste the 1-line trigger into a fresh DeepAI Code chat
  3. Or inspect / emit triggers via `next` and `trigger`, and attach answers via `save`

Batches live in ~/.local/share/deepai-relay/ as markdown files, so a long
session can be replayed or reviewed later. No network calls are made here.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

STORE = Path(os.environ.get("DEEPAI_RELAY_DIR", Path.home() / ".local" / "share" / "deepai-relay"))
DESKTOP_ID = "org.deepai.code.desktop"
APPIMAGE_GLOB = "DeepAI-Code-*.AppImage"
RESPONSE_MARK = "## Response"

_BOUNDARY_PREFIX = r"(?:^|(?<![A-Za-z0-9_-]))"
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "API secret key (sk-*)",
        re.compile(_BOUNDARY_PREFIX + "(?:sk-" + "proj-|sk-" + "ant-|s" + "k-)[A-Za-z0-9_-]{20,}"),
    ),
    (
        "Google API key",
        re.compile(_BOUNDARY_PREFIX + "AI" + "za[A-Za-z0-9_-]{30,}"),
    ),
    (
        "GitHub token",
        re.compile(
            _BOUNDARY_PREFIX
            + "(?:"
            + "gh" + "p_|"
            + "gh" + "o_|"
            + "gh" + "u_|"
            + "gh" + "s_|"
            + "github_" + "pat_"
            + ")[A-Za-z0-9_]{20,}"
        ),
    ),
    (
        "AWS access key",
        re.compile(_BOUNDARY_PREFIX + "AK" + "IA[A-Z0-9]{16}(?![A-Za-z0-9])"),
    ),
    (
        "Slack token",
        re.compile(_BOUNDARY_PREFIX + "(?:xox" + "b-|xox" + "p-|xap" + "p-)[A-Za-z0-9-]{16,}"),
    ),
    (
        "NVIDIA API key",
        re.compile(_BOUNDARY_PREFIX + "nv" + "api-[A-Za-z0-9_-]{20,}"),
    ),
)
_ENV_ASSIGN_RE = re.compile(
    r"(?:^|\s)(?:"
    + "RADEON_" + "API_KEY|"
    + "LOGFARE_" + "API_KEY|"
    + "NVIDIA_" + "API_KEY|"
    + "OPENCODE_" + "CONSOLE_TOKEN|"
    + "DEEPAI_" + "API_KEY"
    + r")=([^\s]+)"
)


def is_placeholder_secret(val: str) -> bool:
    if len(val) < 8:
        return True
    if val.startswith("<") or val.startswith("$"):
        return True
    low = val.lower()
    if any(tok in low for tok in ("your_", "example", "placeholder", "changeme", "redacted", "dummy")):
        return True
    return all(ch in ("x", "X", "*") for ch in val)


def scan_for_secrets(text: str) -> str | None:
    if not text:
        return None
    if "-----BEGIN " in text and "PRIVATE KEY-----" in text:
        return "PEM private key"
    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            return label
    for match in _ENV_ASSIGN_RE.finditer(text):
        raw_val = match.group(1).strip("\"'")
        if not is_placeholder_secret(raw_val):
            return "provider key environment assignment"
    return None


def slug(text: str, limit: int = 40) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    text = re.sub(r"[\s_]+", "-", text)
    return text[:limit].strip("-") or "prompt"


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


def send_notification(title: str, body: str) -> bool:
    if shutil.which("notify-send") is None:
        return False
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        subprocess.run(
            ["notify-send", "-a", "DeepAI Relay", title, body],
            check=True,
            timeout=3,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def launch_gui() -> str:
    app_link = Path.home() / ".deepai-code" / "bin" / "DeepAI-Code.AppImage"
    if app_link.exists() and os.access(app_link, os.X_OK):
        subprocess.Popen([str(app_link)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return str(app_link)
    if shutil.which("gtk-launch") and desktop_file_exists():
        subprocess.Popen(["gtk-launch", DESKTOP_ID], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return DESKTOP_ID
    appimages = sorted((Path.home() / "Applications").glob(APPIMAGE_GLOB))
    if appimages:
        subprocess.Popen([str(appimages[-1])], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return str(appimages[-1])
    return ""


def desktop_file_exists() -> bool:
    roots = [Path.home() / ".local" / "share" / "applications", Path("/usr/share/applications")]
    return any((root / f"{DESKTOP_ID}.desktop").exists() for root in roots)


def batches() -> list[Path]:
    return sorted(STORE.glob("*.md"))


def pending_batches() -> list[Path]:
    return [
        path
        for path in batches()
        if RESPONSE_MARK not in path.read_text(encoding="utf-8", errors="replace")
    ]


def build_trigger_prompt(batch_path: Path) -> str:
    relay_script = Path(__file__).resolve()
    return (
        f"次の未回答バッチファイルを読み、プロンプトに回答した結果を "
        f"`{relay_script} save {batch_path} -` で保存してください。"
        f"元のプロジェクトファイル編集・外部送信・無関係なコマンド実行は禁止です。"
        f" バッチ: {batch_path}"
    )


def resolve(target: str) -> Path:
    path = Path(target).expanduser()
    if path.exists():
        return path
    matches = [batch for batch in batches() if batch.name.startswith(target)]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f"deepai-relay: no batch matches {target!r}")
    raise SystemExit(f"deepai-relay: ambiguous batch {target!r}: " + ", ".join(m.name for m in matches))


def resolve_prompt_input(args: argparse.Namespace) -> str:
    if args.stdin and args.prompt is not None:
        print("deepai-relay: cannot combine --stdin with prompt argument", file=sys.stderr)
        raise SystemExit(2)
    if args.stdin:
        prompt = sys.stdin.read().strip()
    else:
        prompt = (args.prompt or "").strip()
    if not prompt:
        print("deepai-relay: empty prompt", file=sys.stderr)
        raise SystemExit(2)
    return prompt


def cmd_new(args: argparse.Namespace) -> int:
    prompt = resolve_prompt_input(args)
    secret_kind = scan_for_secrets(prompt)
    if secret_kind is not None:
        print(
            f"deepai-relay secret-guard: blocked prompt matching {secret_kind} "
            f"(never send secrets to DeepAI free GUI)",
            file=sys.stderr,
        )
        return 3

    STORE.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    path = STORE / f"{stamp}-{slug(prompt)}.md"
    model = args.model or "(choose a free model in the GUI)"
    path.write_text(
        f"# DeepAI relay {stamp}\n\n"
        f"- model: {model}\n"
        f"- copied: {'yes' if args.clipboard else 'no'}\n"
        f"- created: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}\n\n"
        f"## Prompt\n\n{prompt}\n",
        encoding="utf-8",
    )

    trigger_text = build_trigger_prompt(path)
    to_copy = trigger_text if args.copy_mode == "trigger" else prompt
    copied = copy_to_clipboard(to_copy) if args.clipboard else ""
    opened = launch_gui() if args.open else ""
    if args.notify:
        send_notification("DeepAI Relay Ready", path.name)

    print(path)
    if args.copy_mode == "trigger":
        print(f"trigger: {trigger_text}")
    if args.clipboard:
        fallback = "unavailable (copy manually)" if args.copy_mode == "trigger" else "unavailable (copy the prompt from the file)"
        print(f"clipboard: {copied or fallback}")
    if args.open:
        print(f"gui: {opened or 'unavailable (open DeepAI Code manually)'}")
    return 0


def cmd_next(args: argparse.Namespace) -> int:
    pending = pending_batches()
    if not pending:
        print("deepai-relay: no pending batches", file=sys.stderr)
        return 1
    if args.all:
        for path in pending:
            print(path)
    else:
        print(pending[-1])
    return 0


def cmd_trigger(args: argparse.Namespace) -> int:
    if args.batch is not None:
        path = resolve(args.batch)
    else:
        pending = pending_batches()
        if not pending:
            print("deepai-relay: no pending batches", file=sys.stderr)
            return 1
        path = pending[-1]

    trigger_text = build_trigger_prompt(path)
    print(trigger_text)
    if args.clipboard:
        copy_to_clipboard(trigger_text)
    if args.open:
        launch_gui()
    if args.notify:
        send_notification("DeepAI Relay Trigger Ready", path.name)
    return 0


def cmd_save(args: argparse.Namespace) -> int:
    path = resolve(args.batch)
    if args.response == "-":
        response = sys.stdin.read()
    else:
        response = Path(args.response).expanduser().read_text(encoding="utf-8", errors="replace")
    response = response.strip()
    if not response:
        print("deepai-relay: empty response; nothing saved", file=sys.stderr)
        return 2
    with path.open("a", encoding="utf-8") as handle:
        handle.write(f"\n{RESPONSE_MARK}\n\n{response}\n")
    print(path)
    return 0


def cmd_list(_: argparse.Namespace) -> int:
    for path in batches():
        text = path.read_text(encoding="utf-8", errors="replace")
        status = "answered" if RESPONSE_MARK in text else "pending"
        first = next((line for line in text.splitlines() if line.startswith("- model:")), "")
        print(f"{status}\t{path.name}\t{first.removeprefix('- model:').strip()}")
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    print(resolve(args.batch).read_text(encoding="utf-8", errors="replace"))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Relay prompts to DeepAI Code's free GUI models.")
    sub = parser.add_subparsers(dest="command", required=True)

    new = sub.add_parser("new", help="create a batch, copy trigger/prompt and open the GUI")
    new.add_argument("prompt", nargs="?")
    new.add_argument("--stdin", action="store_true", help="read prompt text from stdin")
    new.add_argument("--model", help="free model name to remember")
    new.add_argument(
        "--copy-mode",
        choices=("trigger", "raw"),
        default="trigger",
        help="what to copy to clipboard (default: trigger)",
    )
    new.add_argument("--no-clipboard", dest="clipboard", action="store_false")
    new.add_argument("--no-open", dest="open", action="store_false")
    new.add_argument("--no-notify", dest="notify", action="store_false")
    new.set_defaults(func=cmd_new)

    nxt = sub.add_parser("next", help="print pending batch path(s)")
    nxt.add_argument("--all", action="store_true", help="list all pending batches instead of latest")
    nxt.set_defaults(func=cmd_next)

    trig = sub.add_parser("trigger", help="emit and optionally copy a safe 1-line HITL trigger")
    trig.add_argument("batch", nargs="?", help="batch id prefix or path (default: latest pending)")
    trig.add_argument("--no-clipboard", dest="clipboard", action="store_false")
    trig.add_argument("--open", action="store_true", help="also launch DeepAI Code GUI")
    trig.add_argument("--notify", action="store_true", help="also send desktop notification")
    trig.set_defaults(func=cmd_trigger)

    save = sub.add_parser("save", help="attach the GUI response to a batch")
    save.add_argument("batch", help="batch id prefix or path")
    save.add_argument("response", help="response file, or - for stdin")
    save.set_defaults(func=cmd_save)

    listing = sub.add_parser("list", help="list batches and their status")
    listing.set_defaults(func=cmd_list)

    show = sub.add_parser("show", help="print a batch")
    show.add_argument("batch")
    show.set_defaults(func=cmd_show)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
