# R2 への暗号化バックアップ

設定ファイルを Cloudflare R2 へ restic で暗号化して送る。同一拠点の `/mnt/timeshift` とは別系統。

## 構成

| ファイル | 役割 |
| --- | --- |
| `backup-r2.sh` | `restic backup` → `forget --prune` → `check` |
| `dsh-backup-r2.service` | oneshot。スクリプトを実行 |
| `dsh-backup-r2.timer` | 毎日 04:40 |

## 前提

- `restic` / `rclone` が導入済み
- `~/.config/rclone/rclone.conf` に `[r2]` がある
- `fnox` に `R2_ACCESS_KEY` / `R2_SECRET_KEY` / `RESTIC_PASSWORD` がある

## rclone の設定

```toml
[r2]
type = s3
provider = Cloudflare
access_key_id = （fnox から注入）
secret_access_key = （fnox から注入）
endpoint = https://<ACCOUNT_ID>.r2.cloudflarestorage.com
no_check_bucket = true
```

**`no_check_bucket = true` が必須。** これが無いと restic が
`CreateBucket` を試みて 403 で落ちる。

## 保持ポリシー

`--keep-daily 7 --keep-weekly 4 --keep-monthly 3 --prune`

## 実測（2026-12-06）

| 項目 | 値 |
| --- | --- |
| 対象 | 49 ファイル / 463 KiB |
| 初回 | `created restic repository 32f046fea4` |
| スナップショット | `a196bbe0` / `6d68ec3d` |
| 整合性 | `no errors were found` |

## 復元

```bash
export PATH="$HOME/.local/share/mise/shims:$HOME/.local/bin:$PATH"
cd ~/.config/opencode

# スナップショット一覧
fnox exec -- sh -c 'restic -r rclone:r2:dsh-backup snapshots'

# 特定のスナップショットから復元（/tmp へ）
fnox exec -- sh -c 'restic -r rclone:r2:dsh-backup restore latest --target /tmp/restore-r2'

# 個別ファイル
fnox exec -- sh -c 'restic -r rclone:r2:dsh-backup dump latest /home/<user>/.dsh/cordis.patch.yml'
```

## 注意

**`RESTIC_PASSWORD` を失うと復元できません。** fnox 以外（パスワードマネージャー等）にも控えてください。
