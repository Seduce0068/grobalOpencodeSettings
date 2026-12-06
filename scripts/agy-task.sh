#!/usr/bin/env bash
# One-shot task on Antigravity's CLI (agy). Prints the final text (or JSON when schema is set).
# Defaults to plan mode (no edits).
# Optional env vars:
#   AGY_MODE=plan|accept-edits|auto   (default: plan)
#   AGY_MODEL=<model-id>
#   AGY_EFFORT=low|medium|high|xhigh|max
#   AGY_JSON_SCHEMA=<json-or-path>    (forces --output-format json unless AGY_OUTPUT_FORMAT is json/stream-json)
#   AGY_OUTPUT_FORMAT=text|json|stream-json (default: text, or json when AGY_JSON_SCHEMA is set)
#   AGY_DISABLE_SLASH=0|1             (default: 0 in plan mode, 1 otherwise; note: agy ignores --mode plan when slash commands are disabled)
#   AGY_TIMEOUT=<duration>            (e.g. 90s)
# Usage: agy-task.sh "review the diff in this repo"
set -euo pipefail
if [ "$#" -eq 0 ]; then
  echo "usage: agy-task.sh <prompt...>" >&2
  exit 2
fi

mode="${AGY_MODE:-plan}"
out_fmt="${AGY_OUTPUT_FORMAT:-}"
if [ -z "$out_fmt" ]; then
  if [ -n "${AGY_JSON_SCHEMA:-}" ]; then
    out_fmt="json"
  else
    out_fmt="text"
  fi
fi

args=(--mode "$mode" --output-format "$out_fmt")

if [ -n "${AGY_MODEL:-}" ]; then
  args+=(--model "$AGY_MODEL")
fi
if [ -n "${AGY_EFFORT:-}" ]; then
  args+=(--effort "$AGY_EFFORT")
fi
if [ -n "${AGY_JSON_SCHEMA:-}" ]; then
  args+=(--json-schema "$AGY_JSON_SCHEMA")
fi
if [ -n "${AGY_TIMEOUT:-}" ]; then
  args+=(--print-timeout "$AGY_TIMEOUT")
fi

disable_slash="${AGY_DISABLE_SLASH:-}"
if [ -z "$disable_slash" ]; then
  if [ "$mode" = "plan" ]; then
    disable_slash="0"
  else
    disable_slash="1"
  fi
fi
if [ "$disable_slash" = "1" ]; then
  args+=(--disable-slash-commands)
fi

exec agy "${args[@]}" -p "$*"
