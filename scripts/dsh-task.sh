#!/usr/bin/env bash
# One-shot task on DeepSeek Harness headless. Prints the final message.
#
# Usage:
#   dsh-task.sh "run the tests and report failures"
#   echo "summarize this log" | dsh-task.sh
#
# Environment:
#   DSH_PROFILE          profile to boot (default: headless)
#   DSH_JSON=1           emit newline-delimited JSON events instead of the final message
#   DSH_TIMEOUT          seconds before the task is killed (default: 300)
#   DSH_CWD              working directory to cd into before running dsh
#   DSH_PERMISSION_MODE  passed as --permission-mode <preset> when non-empty
#   DSH_MODEL            recorded with a warning if set (dsh headless has no --model flag)
set -euo pipefail

profile="${DSH_PROFILE:-headless}"
timeout_s="${DSH_TIMEOUT:-300}"

# Headless does not read ~/.dsh/.env on its own. Load only the provider keys
# that the selected model needs, without sourcing the whole file.
load_env_key() {
  local name="$1" file="${DSH_ENV_FILE:-$HOME/.dsh/.env}" value
  if [ -n "${!name:-}" ] || [ ! -f "$file" ]; then
    return 0
  fi
  value="$(grep -m1 "^${name}=" "$file" 2>/dev/null | cut -d= -f2- | tr -d '\r')"
  if [ -n "$value" ]; then
    export "$name=$value"
  fi
}
load_key_file() {
  local name="$1" file="$2" value
  if [ -n "${!name:-}" ] || [ ! -f "$file" ]; then
    return 0
  fi
  value="$(tr -d '\r\n' < "$file" | sed '1s/^\xEF\xBB\xBF//')"
  if [ -n "$value" ]; then
    export "$name=$value"
  fi
}

load_env_key RADEON_API_KEY
load_key_file RADEON_API_KEY "$HOME/.config/opencode/secrets/radeon.key"
load_env_key LOGFARE_API_KEY
load_key_file LOGFARE_API_KEY "$HOME/.config/opencode/secrets/logfare.key"
load_env_key NVIDIA_API_KEY
load_env_key ZAI_API_KEY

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
if [ -n "${DSH_PATCH:-}" ]; then
  args+=(--patch "$DSH_PATCH")
fi
if [ "${DSH_JSON:-0}" = "1" ]; then
  args+=(--json)
fi
if [ -n "${DSH_PERMISSION_MODE:-}" ]; then
  args+=(--permission-mode "$DSH_PERMISSION_MODE")
fi
if [ -n "${DSH_MODEL:-}" ]; then
  echo "dsh-task: warning: DSH_MODEL='$DSH_MODEL' is unsupported by dsh --profile $profile and will be ignored" >&2
fi
if [ -n "${DSH_CWD:-}" ]; then
  if [ ! -d "$DSH_CWD" ]; then
    echo "dsh-task: DSH_CWD does not exist or is not a directory: $DSH_CWD" >&2
    exit 2
  fi
  cd "$DSH_CWD"
fi

set +e
timeout "$timeout_s" dsh "${args[@]}" "$prompt"
rc=$?
set -e
if [ "$rc" -eq 124 ]; then
  echo "dsh-task: timed out after ${timeout_s}s (profile=$profile)" >&2
fi
exit "$rc"
