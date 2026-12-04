#!/usr/bin/env bash
# Set AMD Radeon Cloud and Logfare API keys without echoing them.
# Writes:
#   ~/.config/opencode/secrets/radeon.key   (opencode)
#   ~/.config/opencode/secrets/logfare.key  (opencode)
#   ~/.config/opencode/dsh.env              (DSH web)
#   ~/.dsh/.env                             (DSH headless/agentrouter)
set -euo pipefail

OPENCODE_DIR="${HOME}/.config/opencode"
SECRETS_DIR="${OPENCODE_DIR}/secrets"
DSH_ENV="${OPENCODE_DIR}/dsh.env"
DSH_DOTENV="${HOME}/.dsh/.env"

mkdir -p "$SECRETS_DIR"
chmod 700 "$SECRETS_DIR"

upsert_env() {
  local file="$1" name="$2" value="$3"
  touch "$file"
  chmod 600 "$file"
  python3 - "$file" "$name" "$value" <<'PY'
import sys
from pathlib import Path
path, name, value = sys.argv[1], sys.argv[2], sys.argv[3]
p = Path(path)
lines = p.read_text().splitlines()
out, replaced = [], False
for line in lines:
    if line.startswith(f"{name}=") or line.startswith(f"# {name}="):
        if not replaced:
            out.append(f"{name}={value}")
            replaced = True
        continue
    out.append(line)
if not replaced:
    out.append(f"{name}={value}")
p.write_text("\n".join(out).rstrip("\n") + "\n")
PY
}

read_secret() {
  local prompt="$1" var
  read -rsp "$prompt" var
  echo
  if [ -z "$var" ]; then
    echo "  skipped (empty)"
    return 1
  fi
  printf '%s' "$var"
}

echo "AMD Radeon Cloud (key starts with rc-). Leave empty to skip."
if amd_key="$(read_secret '  RADEON_API_KEY: ')"; then
  printf '%s' "$amd_key" > "$SECRETS_DIR/radeon.key"
  chmod 600 "$SECRETS_DIR/radeon.key"
  upsert_env "$DSH_ENV" RADEON_API_KEY "$amd_key"
  upsert_env "$DSH_DOTENV" RADEON_API_KEY "$amd_key"
  echo "  wrote radeon.key and RADEON_API_KEY"
fi

echo "Logfare (https://logfare.ai). Leave empty to skip."
if logfare_key="$(read_secret '  LOGFARE_API_KEY: ')"; then
  printf '%s' "$logfare_key" > "$SECRETS_DIR/logfare.key"
  chmod 600 "$SECRETS_DIR/logfare.key"
  upsert_env "$DSH_ENV" LOGFARE_API_KEY "$logfare_key"
  upsert_env "$DSH_DOTENV" LOGFARE_API_KEY "$logfare_key"
  echo "  wrote logfare.key and LOGFARE_API_KEY"
fi

echo "Done. Verify with: ~/.config/opencode/scripts/check-providers.sh"
