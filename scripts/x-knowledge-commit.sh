#!/usr/bin/env bash
# x-ingest 後の x-knowledge を betterleaks ゲート付きで commit/push する。
# 秘密が検出されたら commit せず、ステージも戻す。
set -uo pipefail
repo="${X_KNOWLEDGE_REPO:-$HOME/muse-hub}"
log() { printf '[%s] %s\n' "$(date -Is)" "$*"; }

cd "$repo" || { log "repo missing: $repo"; exit 1; }
if [ -z "$(git status --porcelain -- x-knowledge)" ]; then
  log "x-knowledge: no changes"
  exit 0
fi

git add -- x-knowledge
leaks_out="$(mktemp)"
if ! betterleaks git --staged --no-banner --redact . >"$leaks_out" 2>&1; then
  log "x-knowledge: betterleaks reported leaks; refusing to commit"
  tail -5 "$leaks_out"
  rm -f "$leaks_out"
  git reset -q -- x-knowledge
  exit 1
fi
rm -f "$leaks_out"

if ! git commit -q -m "chore(x-knowledge): ingest X links ($(date +%Y-%m-%d))" -- x-knowledge; then
  log "x-knowledge: commit failed"
  exit 1
fi
if git push -q 2>/dev/null; then
  log "x-knowledge: pushed"
else
  log "x-knowledge: push failed; retrying after rebase"
  if git pull -q --rebase --autostash && git push -q; then
    log "x-knowledge: pushed after rebase"
  else
    log "x-knowledge: push failed"
    exit 1
  fi
fi
