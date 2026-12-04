#!/usr/bin/env bash
# Report which user-side login / install steps are still pending.
# Never prints secrets.
set -uo pipefail

row() { printf '%-22s %-10s %s\n' "$1" "$2" "$3"; }
echo "item                   state      detail"
echo "---------------------- ---------- ----------------------------------------"

# zcode
if [ -f "$HOME/.zcode/cli/setup-pending" ]; then
  row "zcode" "PENDING" "run: zcode login zai"
else
  row "zcode" "ok?" "check: zcode doctor"
fi

# qoder
qout="$(timeout 15 qodercli auth status 2>&1 || true)"
if printf '%s' "$qout" | grep -q 'Not logged in'; then
  row "qodercli" "PENDING" "run: qodercli  then /login"
else
  row "qodercli" "ok" "authenticated"
fi

# DeepAI Code (GUI login cannot be checked from CLI)
if [ -x "$HOME/Applications/DeepAI-Code-0.3.56-x86_64.AppImage" ]; then
  row "DeepAI Code" "GUI" "launch and sign in (Google/Apple/email)"
else
  row "DeepAI Code" "MISSING" "download AppImage to ~/Applications"
fi

# AMD / Logfare keys
for pair in "amd:radeon" "logfare:logfare"; do
  name="${pair%%:*}"; file="${pair##*:}"
  size="$(wc -c < "$HOME/.config/opencode/secrets/${file}.key" 2>/dev/null || echo 0)"
  if [ "${size:-0}" -gt 0 ]; then
    row "$name key" "ok" "${size} bytes"
  else
    row "$name key" "PENDING" "run: ~/.config/opencode/scripts/set-provider-keys.sh"
  fi
done

# wrangler
wout="$(timeout 20 wrangler whoami 2>&1 || true)"
if printf '%s' "$wout" | grep -q 'not authenticated'; then
  row "wrangler" "PENDING" "run: wrangler login"
else
  row "wrangler" "ok" "authenticated"
fi

# bitwarden
if command -v bw >/dev/null 2>&1; then
  bout="$(timeout 10 bw status 2>&1 || true)"
  st="$(printf '%s' "$bout" | sed -n 's/.*"status":"\([^"]*\)".*/\1/p')"
  if [ "$st" = "unauthenticated" ] || [ -z "$st" ]; then
    row "bitwarden" "PENDING" "run: bw login  (then bw unlock)"
  else
    row "bitwarden" "ok" "$st"
  fi
else
  row "bitwarden" "MISSING" "install bw"
fi

# npm publish auth
if timeout 15 npm whoami >/dev/null 2>&1; then
  row "npm" "ok" "logged in"
else
  row "npm" "PENDING" "run: npm login (publish only)"
fi

# GitHub CLI account
ghout="$(timeout 15 gh auth status 2>&1 || true)"
gh_user="$(printf '%s' "$ghout" | sed -n 's/.*account \([^ ]*\).*/\1/p' | head -1)"
if [ -n "$gh_user" ]; then
  row "gh" "ok" "account: $gh_user"
else
  row "gh" "PENDING" "run: gh auth login"
fi

# Antigravity
aout="$(timeout 15 agy usage 2>&1 || true)"
if printf '%s' "$aout" | grep -q 'Limit Remaining'; then
  row "antigravity" "ok" "agy authenticated"
else
  row "antigravity" "PENDING" "open the app and sign in"
fi

# Colab CLI (first successful auth creates sessions.json)
if [ -f "$HOME/.config/colab-cli/sessions.json" ]; then
  row "colab" "ok" "authenticated or has sessions"
else
  row "colab" "PENDING" "run: colab sessions (OAuth once)"
fi

# Google Cloud
gout="$(timeout 15 gcloud auth list --format='value(account)' 2>&1 || true)"
if printf '%s' "$gout" | grep -q .; then
  row "gcloud" "ok" "account present"
else
  row "gcloud" "PENDING" "run: gcloud auth login"
fi
