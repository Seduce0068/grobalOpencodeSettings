#!/usr/bin/env bash
# Mount low-frequency MCP servers as a read-only filesystem (openai/mcpfs).
#
# The mount stays in the foreground; run it under systemd or a terminal session.
# Tools are Bash scripts under <mount>/tools. Read the schema with `head`, then run.
#
# Usage:
#   mcpfs-mount.sh          # mount at ~/.local/share/mcpfs/mnt
#   mcpfs-mount.sh --umount # unmount
#
# The memory MCP bearer token is read from ~/.dsh/cordis.patch.yml at runtime and
# is never printed. No secret is copied into this script or a new file.
set -euo pipefail

# systemd user units start with a minimal PATH; npx/node live under ~/.local/bin.
export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:/usr/local/bin:/usr/bin:/bin:${PATH:-}"

MP="${MCPFS_MOUNT:-$HOME/.local/share/mcpfs/mnt}"
BIN="$HOME/.local/share/mcpfs/bin/mcpfs-fusefs"
CONFIG="${DSH_CONFIG:-$HOME/.dsh/cordis.patch.yml}"
FIREFOX_BIN="${FIREFOX_BIN:-$HOME/downloads/firefox/firefox}"

if [ "${1:-}" = "--umount" ]; then
  if mountpoint -q "$MP"; then
    fusermount3 -u -- "$MP"
    echo "unmounted: $MP"
  else
    echo "not mounted: $MP"
  fi
  exit 0
fi

if [ ! -x "$BIN" ]; then
  echo "mcpfs-fusefs not found at $BIN" >&2
  exit 2
fi
if mountpoint -q "$MP"; then
  echo "already mounted: $MP" >&2
  exit 0
fi

# Pull the memory bearer token without echoing it.
MEM_TOKEN=""
if [ -f "$CONFIG" ]; then
  MEM_TOKEN="$(grep -A 7 'serverName: memory' "$CONFIG" 2>/dev/null \
    | grep -oE 'Bearer [A-Za-z0-9_.-]+' | head -1 | sed 's/^Bearer //' || true)"
fi

mkdir -p "$MP"

remote_reachable() {
  local url="$1"
  local code
  code="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 4 "$url" 2>/dev/null || true)"
  [ -n "$code" ] && [ "$code" != "000" ]
}

mounted_names=(firefox playwright)

servers=(
  --server firefox stdio://
  --command npx -y '@mozilla/firefox-mcp@latest' --headless --viewport 1280x720
  --firefox-path "$FIREFOX_BIN"
  --profile-path "$HOME/document/deepseek-harness/default-workspace/.firefox-mcp-profile"
  --server playwright stdio://
  --command npx -y '@playwright/mcp@latest' --browser chromium --headless
)

if remote_reachable "https://mcp.exa.ai/mcp"; then
  servers+=(--server exa https://mcp.exa.ai/mcp)
  mounted_names+=(exa)
else
  echo "warning: exa endpoint unreachable; skipping exa" >&2
fi

if [ -n "$MEM_TOKEN" ]; then
  if remote_reachable "https://memory-mcp.serpent.pp.ua/mcp"; then
    export MCPFS_MEM_TOKEN="$MEM_TOKEN"
    servers+=(--server memory https://memory-mcp.serpent.pp.ua/mcp --bearer-token-env MCPFS_MEM_TOKEN)
    mounted_names+=(memory)
  else
    echo "warning: memory endpoint unreachable; skipping memory" >&2
  fi
else
  echo "warning: memory token not found in $CONFIG; skipping memory" >&2
fi

echo "mounting: ${mounted_names[*]} -> $MP"
exec "$BIN" mount "$MP" "${servers[@]}"
