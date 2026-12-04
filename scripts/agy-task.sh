#!/usr/bin/env bash
# One-shot task on Antigravity's CLI (agy). Prints the final text.
# Usage: agy-task.sh "review the diff in this repo"
set -euo pipefail
if [ "$#" -eq 0 ]; then
  echo "usage: agy-task.sh <prompt...>" >&2
  exit 2
fi
exec agy -p "$*" --output-format text
