#!/usr/bin/env bash
# Generate one image through the DeepAI API and save it locally.
# NOTE: the API needs DeepAI Pro; the free tier is GUI-only. Use deepai-relay.py
# for the free meat-prompt-proxy workflow.
# Usage: deepai-image.sh "<prompt>" [output.jpg]
# Requires a DeepAI Pro API key in ~/.config/opencode/deepai.key.
set -euo pipefail

key_file="${DEEPAI_KEY_FILE:-$HOME/.config/opencode/deepai.key}"
prompt="${1:-}"
output="${2:-$HOME/Pictures/deepai/$(date +%Y%m%d-%H%M%S).jpg}"

if [ -z "$prompt" ]; then
  echo "usage: deepai-image.sh \"<prompt>\" [output.jpg]" >&2
  exit 2
fi
if [ ! -s "$key_file" ]; then
  echo "deepai-image: missing key file: $key_file" >&2
  exit 2
fi

header="$(mktemp)"
response="$(mktemp)"
cleanup() { rm -f "$header" "$response"; }
trap cleanup EXIT
chmod 600 "$header"
printf 'api-key: %s\n' "$(tr -d '\r\n' < "$key_file")" > "$header"

status="$(curl -sS -o "$response" -w '%{http_code}' --max-time 120 \
  -X POST https://api.deepai.org/api/text2img \
  -H @"$header" -F "text=$prompt")"

if [ "$status" != "200" ]; then
  message="$(jq -r '.status // .err // "unknown error"' "$response" 2>/dev/null || true)"
  echo "deepai-image: HTTP $status: $message" >&2
  if [ "$status" = "402" ]; then
    echo "deepai-image: the API needs DeepAI Pro. Free models are only in the DeepAI Code GUI." >&2
  fi
  exit 1
fi

url="$(jq -r '.output_url // empty' "$response")"
if [ -z "$url" ]; then
  echo "deepai-image: response has no output_url" >&2
  exit 1
fi

mkdir -p "$(dirname "$output")"
curl -sS -L --max-time 120 -o "$output" "$url"
echo "$output"
