#!/usr/bin/env bash
# One-shot task on Antigravity's CLI (agy). Prints the final text.
# Defaults to plan mode (no edits). Set AGY_MODE=accept-edits or auto to allow changes.
# Usage: agy-task.sh "review the diff in this repo"
set -euo pipefail
if [ "$#" -eq 0 ]; then
  echo "usage: agy-task.sh <prompt...>" >&2
  exit 2
fi
exec agy --mode "${AGY_MODE:-plan}" -p "$*" --output-format text
