#!/usr/bin/env bash
# restic で設定・会話アーカイブ・パスキー関連バックアップを Google Drive へ
# 暗号化バックアップする（R2 版 backup-r2.sh の二次保管）。
# 値は fnox から注入される。秘密値は標準出力に出さない。
set -uo pipefail

export PATH="$HOME/.local/share/mise/shims:$HOME/.local/bin:$PATH"
REPO="rclone:gdrive:dsh-backup"

# Google Drive API のレート制限・500 対策: rclone のペーサーを絞る。
export RCLONE_TPSLIMIT="${RCLONE_TPSLIMIT:-8}"
export RCLONE_TPSLIMIT_BURST="${RCLONE_TPSLIMIT_BURST:-16}"
export RCLONE_DRIVE_CHUNK_SIZE="${RCLONE_DRIVE_CHUNK_SIZE:-32M}"

# バックアップ対象。増やすときはここに足す。
TARGETS=(
  "$HOME/.dsh/cordis.patch.yml"
  "$HOME/.dsh/profiles"
  "$HOME/.dsh/.credentials.yaml"
  "$HOME/.dsh/.env"
  "$HOME/.dsh/plugins"
  "$HOME/.dsh-agentrouter"
  "$HOME/.config/opencode/dsh.env"
  "$HOME/.config/opencode/opencode.jsonc"
  "$HOME/.config/opencode/agents"
  "$HOME/userscripts"
  "$HOME/.agents/AGENTS.md"
  "$HOME/.agents/references"
  "$HOME/antigravity-history"
  "$HOME/document/deepseek-harness/default-workspace/passkey-gateway/backup"
)

# 存在しないパスは黙って飛ばす（restic はエラーにするため）
existing=()
for t in "${TARGETS[@]}"; do
  [ -e "$t" ] && existing+=("$t")
done

if [ "${#existing[@]}" -eq 0 ]; then
  echo "backup-gdrive: no targets exist" >&2
  exit 1
fi

# 3.1GB の一度きりの統合前アーカイブは毎回の転送に載せない（必要時に手動で）。
EXCLUDES=(
  --exclude "dsh-home-consolidation-*"
  --exclude "node_modules"
  --exclude "cache"
  --exclude "attachments"
  --exclude "sessions"
  --exclude "storages"
  --exclude "speech-to-text"
)

fnox exec -- sh -c "restic -r '$REPO' backup ${EXCLUDES[*]} ${existing[*]@Q}" 2>&1 | tail -4

# 保持ポリシー: 直近 7 日 + 週次 4 件 + 月次 3 件
fnox exec -- sh -c "restic -r '$REPO' forget --keep-daily 7 --keep-weekly 4 --keep-monthly 3 --prune" 2>&1 | tail -3

# リポジトリの整合性確認（データ検証は週 1 回 5% のみ）
if [ "$(date +%u)" = "7" ]; then
  fnox exec -- sh -c "restic -r '$REPO' check --read-data-subset=5%" 2>&1 | tail -2
else
  fnox exec -- sh -c "restic -r '$REPO' check" 2>&1 | tail -2
fi
