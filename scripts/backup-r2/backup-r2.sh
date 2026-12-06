#!/usr/bin/env bash
# restic で設定ファイルを Cloudflare R2 へ暗号化バックアップする。
# 値は fnox から注入される。秘密値は標準出力に出さない。
set -uo pipefail

export PATH="$HOME/.local/share/mise/shims:$HOME/.local/bin:$PATH"
REPO="rclone:r2:dsh-backup"

# バックアップ対象。増やすときはここに足す。
TARGETS=(
  "$HOME/.dsh/cordis.patch.yml"
  "$HOME/.dsh/profiles/web/cordis.patch.yml"
  "$HOME/.config/opencode/dsh.env"
  "$HOME/.agents/AGENTS.md"
  "$HOME/.agents/references"
)

# 存在しないパスは黙って飛ばす（restic はエラーにするため）
existing=()
for t in "${TARGETS[@]}"; do
  [ -e "$t" ] && existing+=("$t")
done

if [ "${#existing[@]}" -eq 0 ]; then
  echo "backup-r2: no targets exist" >&2
  exit 1
fi

fnox exec -- sh -c "restic -r '$REPO' backup ${existing[*]@Q}" 2>&1 | tail -4

# 保持ポリシー: 直近 7 日 + 週次 4 件 + 月次 3 件
fnox exec -- sh -c "restic -r '$REPO' forget --keep-daily 7 --keep-weekly 4 --keep-monthly 3 --prune" 2>&1 | tail -3

# リポジトリの整合性確認（月 1 回程度にしたいが、軽いので毎回）
fnox exec -- sh -c "restic -r '$REPO' check --read-data-subset=1%" 2>&1 | tail -2
