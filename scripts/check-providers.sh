#!/usr/bin/env bash
# Probe configured providers. Prints HTTP status only; never prints keys.
set -uo pipefail

OPENCODE_DIR="${HOME}/.config/opencode"
SECRETS_DIR="${OPENCODE_DIR}/secrets"
DSH_ENV="${OPENCODE_DIR}/dsh.env"

get_env() {
  local name="$1" file
  for file in "$DSH_ENV" "${HOME}/.dsh/.env" "${OPENCODE_DIR}/.env"; do
    [ -f "$file" ] || continue
    local v
    v="$(sed -n "s/^${name}=//p" "$file" | head -1)"
    if [ -n "$v" ]; then printf '%s' "$v"; return 0; fi
  done
  return 1
}

status() { printf '%s' "$1"; }

echo "provider            check                         status"
amd_hint=""
logfare_hint=""

gemini="$(get_env GEMINI_API_KEY || true)"
if [ -n "${gemini:-}" ]; then
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 \
    -H "x-goog-api-key: ${gemini}" \
    'https://generativelanguage.googleapis.com/v1beta/models')"
  printf '%-19s %-29s %s\n' google models "$(status "$code")"
else
  printf '%-19s %-29s %s\n' google models "no key"
fi

nvidia="$(get_env NVIDIA_API_KEY || true)"
if [ -n "${nvidia:-}" ]; then
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 \
    -H "Authorization: Bearer ${nvidia}" \
    'https://integrate.api.nvidia.com/v1/models')"
  printf '%-19s %-29s %s\n' nvidia models "$(status "$code")"
else
  printf '%-19s %-29s %s\n' nvidia models "no key"
fi

amd="$(tr -d '[:space:]' < "${SECRETS_DIR}/radeon.key" 2>/dev/null || true)"
amd="${amd:-$(get_env RADEON_API_KEY || true)}"
if [ -n "${amd:-}" ]; then
  amd_header="$(mktemp)"
  printf 'Authorization: Bearer %s\n' "$amd" > "$amd_header"
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 25 \
    -X POST 'https://api.tokenlab.amd.com/v1/chat/completions' \
    -H @"$amd_header" -H 'Content-Type: application/json' \
    -d '{"model":"DeepSeek-V4.1-Flash","messages":[{"role":"user","content":"ping"}],"max_tokens":1}')"
  rm -f "$amd_header"
  printf '%-19s %-29s %s\n' amd chat.completions "$(status "$code")"
  [ "$code" = "000" ] && amd_hint="endpoint timed out; check the network or proxy"
else
  printf '%-19s %-29s %s\n' amd chat.completions "no key"
fi

logfare="$(tr -d '[:space:]' < "${SECRETS_DIR}/logfare.key" 2>/dev/null || true)"
logfare="${logfare:-$(get_env LOGFARE_API_KEY || true)}"
if [ -n "${logfare:-}" ]; then
  logfare_header="$(mktemp)"
  printf 'Authorization: Bearer %s\n' "$logfare" > "$logfare_header"
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 25 \
    -X POST 'https://logfare.ai/v1/chat/completions' \
    -H @"$logfare_header" -H 'Content-Type: application/json' \
    -d '{"model":"logfare/auto","messages":[{"role":"user","content":"ping"}],"max_tokens":1}')"
  rm -f "$logfare_header"
  printf '%-19s %-29s %s\n' logfare chat.completions "$(status "$code")"
  [ "$code" = "401" ] && logfare_hint="key may be valid: /v1/models accepts it; chat needs Discord linking or /migrate"
else
  printf '%-19s %-29s %s\n' logfare chat.completions "no key"
fi

[ -n "$amd_hint" ] && echo "amd: $amd_hint"
[ -n "$logfare_hint" ] && echo "logfare: $logfare_hint"
echo
echo "200/201 = reachable, 401/403 = key rejected, 404 = endpoint/model mismatch, 000 = network/timeout"
