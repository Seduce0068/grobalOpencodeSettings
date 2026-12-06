#!/usr/bin/env python3
"""Meat prompt proxy for DeepAI Code's free models.

DeepAI's API needs a Pro subscription (the free tier only exists inside the
DeepAI Code GUI), so the free workflow is a human relay:

  1. deepai-relay.py new "your prompt"   # copy to clipboard + open the GUI
  2. paste into DeepAI Code and run it
  3. deepai-relay.py save <batch> <response-file|->   # attach the answer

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


def cmd_new(args: argparse.Namespace) -> int:
    prompt = args.prompt.strip()
    if not prompt:
        print("deepai-relay: empty prompt", file=sys.stderr)
        return 2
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
    copied = copy_to_clipboard(prompt) if args.clipboard else ""
    opened = launch_gui() if args.open else ""
    print(path)
    if args.clipboard:
        print(f"clipboard: {copied or 'unavailable (copy the prompt from the file)'}")
    if args.open:
        print(f"gui: {opened or 'unavailable (open DeepAI Code manually)'}")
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

    new = sub.add_parser("new", help="create a batch, copy the prompt and open the GUI")
    new.add_argument("prompt")
    new.add_argument("--model", help="free model name to remember")
    new.add_argument("--no-clipboard", dest="clipboard", action="store_false")
    new.add_argument("--no-open", dest="open", action="store_false")
    new.set_defaults(func=cmd_new)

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
