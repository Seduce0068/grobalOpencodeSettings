#!/usr/bin/env bash
# One-shot task on DeepSeek Harness headless. Prints the final message.
# Usage: dsh-task.sh "run the tests and report failures"
set -euo pipefail
if [ "$#" -eq 0 ]; then
  echo "usage: dsh-task.sh <prompt...>" >&2
  exit 2
fi
exec dsh --profile headless "$*"
