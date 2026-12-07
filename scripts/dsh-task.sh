#!/usr/bin/env bash
# One-shot task on DeepSeek Harness headless. Prints the final message.
#
# Usage:
#   dsh-task.sh "run the tests and report failures"
#   echo "summarize this log" | dsh-task.sh
#
# Environment:
#   DSH_PROFILE          profile to boot (default: headless)
#   DSH_PATCH            patch path or short name (subq|iceman|nvidia|hy4|amd|logfare)
#   DSH_JSON=1           emit newline-delimited JSON events instead of the final message
#   DSH_TIMEOUT          seconds before the task is killed (default: 300)
#   DSH_CWD              working directory to cd into before running dsh
#   DSH_SESSION_ID       persist/resume a specific session id (--session-id)
#   DSH_PERMISSION_MODE  passed as --permission-mode <preset> when non-empty
#   DSH_APPROVAL_POLICY  approval behavior: ask or never (--approval-policy)
#   DSH_DRY_RUN=1        print resolved cwd and dsh command without executing
#   DSH_MODEL            recorded with a warning if set (dsh headless has no --model flag)
set -euo pipefail

profile="${DSH_PROFILE:-headless}"
timeout_s="${DSH_TIMEOUT:-300}"

# Headless does not read ~/.dsh/.env on its own. Load only the provider keys
# that the selected model needs, without sourcing the whole file.
load_env_key() {
  local name="$1" file="${2:-${DSH_ENV_FILE:-$HOME/.dsh/.env}}" value
  if [ -n "${!name:-}" ] || [ ! -f "$file" ]; then
    return 0
  fi
  value="$(grep -m1 "^${name}=" "$file" 2>/dev/null | cut -d= -f2- | tr -d '\r' || true)"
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

resolve_dsh_patch() {
  local raw="$1" patch_dir="$HOME/.dsh/patches" candidate=""
  if [ -z "$raw" ]; then
    return 0
  fi
  if [ -f "$raw" ]; then
    printf '%s\n' "$raw"
    return 0
  fi
  case "$raw" in
    free|subq|subq-free)
      candidate="$patch_dir/model-subq-free.yml"
      ;;
    iceman|iceman-free)
      candidate="$patch_dir/model-iceman-free.yml"
      ;;
    nvidia|glm)
      candidate="$patch_dir/model-nvidia.yml"
      ;;
    hy4|hy4-flash)
      candidate="$patch_dir/model-hy4.yml"
      ;;
    amd)
      candidate="$patch_dir/model-amd.yml"
      ;;
    logfare)
      candidate="$patch_dir/model-logfare.yml"
      ;;
    *)
      if [ -f "$patch_dir/model-${raw}.yml" ]; then
        candidate="$patch_dir/model-${raw}.yml"
      elif [ -f "$patch_dir/${raw}.yml" ]; then
        candidate="$patch_dir/${raw}.yml"
      fi
      ;;
  esac
  if [ -n "$candidate" ] && [ -f "$candidate" ]; then
    printf '%s\n' "$candidate"
    return 0
  fi
  echo "dsh-task: unknown or missing DSH_PATCH: $raw" >&2
  return 2
}

load_env_key RADEON_API_KEY
load_key_file RADEON_API_KEY "$HOME/.config/opencode/secrets/radeon.key"
load_env_key LOGFARE_API_KEY
load_key_file LOGFARE_API_KEY "$HOME/.config/opencode/secrets/logfare.key"
load_env_key NVIDIA_API_KEY
load_env_key ZAI_API_KEY
load_env_key OPENCODE_CONSOLE_TOKEN
load_env_key OPENCODE_CONSOLE_TOKEN "$HOME/.config/opencode/dsh.env"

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
  patch_file="$(resolve_dsh_patch "$DSH_PATCH")"
  args+=(--patch "$patch_file")
fi
if [ "${DSH_JSON:-0}" = "1" ]; then
  args+=(--json)
fi
if [ -n "${DSH_SESSION_ID:-}" ]; then
  args+=(--session-id "$DSH_SESSION_ID")
fi
if [ -n "${DSH_PERMISSION_MODE:-}" ]; then
  args+=(--permission-mode "$DSH_PERMISSION_MODE")
fi
if [ -n "${DSH_APPROVAL_POLICY:-}" ]; then
  case "$DSH_APPROVAL_POLICY" in
    ask|never)
      args+=(--approval-policy "$DSH_APPROVAL_POLICY")
      ;;
    *)
      echo "dsh-task: invalid DSH_APPROVAL_POLICY='$DSH_APPROVAL_POLICY' (expected: ask or never)" >&2
      exit 2
      ;;
  esac
fi
if [ -n "${DSH_MODEL:-}" ]; then
  echo "dsh-task: warning: DSH_MODEL='$DSH_MODEL' is unsupported by dsh --profile $profile and will be ignored (use DSH_PATCH=subq|iceman|nvidia|hy4|amd|logfare instead)" >&2
fi
if [ -n "${DSH_CWD:-}" ]; then
  if [ ! -d "$DSH_CWD" ]; then
    echo "dsh-task: DSH_CWD does not exist or is not a directory: $DSH_CWD" >&2
    exit 2
  fi
  cd "$DSH_CWD"
fi

if [ "${DSH_DRY_RUN:-0}" = "1" ]; then
  prompt_bytes="$(printf '%s' "$prompt" | wc -c | tr -d ' ')"
  printf 'cwd: %s\n' "$(pwd)"
  printf 'cmd: dsh'
  printf ' %q' "${args[@]}"
  printf ' -  # prompt via stdin (%s bytes)\n' "$prompt_bytes"
  exit 0
fi

# Prefer IPv6 on dual-stack endpoints (e.g., opencode.ai) so IPv4 transport
# stalls do not hang Node.js clients; IPv4-only hosts still fall back to A records.
case " ${NODE_OPTIONS:-} " in
  *" --dns-result-order="*) ;;
  *) export NODE_OPTIONS="${NODE_OPTIONS:+${NODE_OPTIONS} }--dns-result-order=ipv6first" ;;
esac

set +e
printf '%s' "$prompt" | timeout "$timeout_s" dsh "${args[@]}" -
rc=$?
set -e
if [ "$rc" -eq 124 ]; then
  echo "dsh-task: timed out after ${timeout_s}s (profile=$profile)" >&2
fi
exit "$rc"
