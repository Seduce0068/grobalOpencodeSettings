#!/usr/bin/env bash
# One-shot task on DeepSeek Harness headless. Prints the final message.
#
# Usage:
#   dsh-task.sh "run the tests and report failures"
#   echo "summarize this log" | dsh-task.sh
#
# Environment:
#   DSH_PROFILE  profile to boot (default: headless)
#   DSH_JSON=1   emit newline-delimited JSON events instead of the final message
#   DSH_TIMEOUT  seconds before the task is killed (default: 300)
set -euo pipefail

profile="${DSH_PROFILE:-headless}"
timeout_s="${DSH_TIMEOUT:-300}"

if [ "$#" -gt 0 ]; then
  prompt="$*"
else
  prompt="$(cat)"
fi
if [ -z "${prompt//[[:space:]]/}" ]; then
  echo "usage: dsh-task.sh <prompt...>  (or pipe the prompt on stdin)" >&2
  exit 2
fi

args=(--profile "$profile")
if [ "${DSH_JSON:-0}" = "1" ]; then
  args+=(--json)
fi

set +e
timeout "$timeout_s" dsh "${args[@]}" "$prompt"
rc=$?
set -e
if [ "$rc" -eq 124 ]; then
  echo "dsh-task: timed out after ${timeout_s}s (profile=$profile)" >&2
fi
exit "$rc"
