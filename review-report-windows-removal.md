---
type: Review Report
title: "Windows パーティション削除手順 クロスレビュー"
description: "同一 NVMe SSD 上の Windows 削除・データ退避手順に対する3視点並列レビューの統合結果"
tags:
  - review
  - disk
  - windows
  - kubuntu
generated:
  by: DeepSeek Harness (cross-review skill)
  at: "2026-11-18T01:31:04+09:00"
status: completed
verified:
  at: "2026-11-22T15:13:30+09:00"
  note: "実リブートで起動成功を確認。boot-readiness-report-20261122.md 参照。"
---

## 判定

**マージブロック**。3視点（セキュリティ / アーキテクチャ / 運用）すべてが一致してブロック判定とした。削除は未実行。

## レビュー対象

- 手順書: `/tmp/windows-removal-plan-review.md`
- 対象: Windows パーティション削除とデータ退避の手順（方針 A）
- 実施日時: 2026-11-18T01:31:04+09:00

## 統合発見事項

重複指摘をマージし、重要度順に再編した。`[S]` セキュリティ / `[A]` アーキテクチャ / `[O]` 運用。

### Critical

| # | 視点 | 内容 | 是正 |
|---|---|---|---|
| C1 | A / S / O | ステップ4の `resize2fs` だけでは p7 を拡張できない。p4/p5 は p7 の**前方**にあり、削除で生じる空きは前方。`resize2fs` はパーティション境界を動かさない | 物理順序を `parted print free` で確認。前方のみなら GParted で p7 を**左へ移動＋拡張**するか、空きを別パーティションとして使う。p7 全体のイメージ取得が必須 |
| C2 | S / A / O | ロールバック手段が皆無。`parted rm` は GPT エントリを即時書き換え、`efibootmgr -B` も即時反映 | 実行前に `sfdisk -d /dev/nvme0n1 > pt.txt`、`sgdisk -b`、`efibootmgr -v > before.txt`、`EFI/Microsoft` の tarball を保存。p4 は `ntfsclone`（232G）を別ディスクへ取得するか「イメージなし」を明示受認 |
| C3 | S / A / O | AppData 129G を「キャッシュ中心と推測（未検証）」で全面除外。ブラウザ保存パスワード / Cookie、PowerShell 履歴、OST/PST、資格情報、ゲームセーブが含まれ得る | 除外前に `du -ah` と拡張子走査（`.PST/.OST/.kdbx/.sqlite` 等）で実体を確認。が必要。除外するなら p4 全体イメージを必須化 |
| C4 | O | `parted /dev/nvme0n1 ---> rm 1 ...` の `--->` はシェル構文として不成立（リダイレクト解釈）。parted は確認なしで適用する | `sudo parted -s /dev/nvme0n1 rm 4` 等に修正し、1件ずつ `print free` で目視確認しながら実行 |

### High

| # | 視点 | 内容 | 是正 |
|---|---|---|---|
| H1 | A / O | rm/resizepart 後にカーネルがパーティションテーブルを再読込しない。旧テーブル参照のまま `resize2fs` を実行する | `sudo partprobe /dev/nvme0n1` → `udevadm settle` → `/sys/block/nvme0n1/nvme0n1p7/size` で反映確認 |
| H2 | S | Windows の高速スタートアップ / 休止状態（dirty bit）下では NTFS が dirty のままコピーされ、最新データが退避されない | 退避前に Windows を通常シャットダウンし `powercfg /h off`、NTFS が clean であることを確認 |
| H3 | S | 退避先 `/mnt/timeshift` は平文 ext4、`mkdir` は umask 依存、既定 755 なら他ユーザーが個人データを読める | `umask 077` で 700/600 作成。可能なら LUKS 暗号化メディアを退避先にする |
| H4 | O | `umount` の成否確認と `fuser` / `lsof` による競合チェックが欠如。マウント残りのまま rm すると不整合 | `mountpoint -q` で失敗時停止、`fuser -vm`、`lsof +f --` でプロセス競合を確認 |
| H5 | S | `parted rm` はテーブルエントリのみを消し p4 データは残存。DPAPI クレデンシャルや学生IDが読める状態で残る | 検証後に `sudo blkdiscard /dev/nvme0n1p4` を検討（譲渡予定なら必須）。全ディスク操作は事前確認 |

### Medium

| # | 視点 | 内容 | 是正 |
|---|---|---|---|
| M1 | A / O | `update-grub` が無く、EFI 側を消しても `grub.cfg` の Windows メニューが残る | p4 削除後に `sudo update-grub`。sda1 に Windows が残る場合は `GRUB_DISABLE_OS_PROBER=true` を検討 |
| M2 | A | `EFI/Boot/bootx64.efi` は Windows 由来の可能性があり、フォールバック起動で復活し得る | 削除前後で `efibootmgr -v` を比較し Boot0005 が `\EFI\UBUNTU\SHIMX64.EFI` のままか確認。`EFI/Boot/` の出自も確認 |
| M3 | S / O | 退避の成功条件（差分ゼロ）と検証ゲートが未定義。クラウド同期フォルダの実体サイズも未計測 | `rsync -a --checksum --dry-run` で差分ゼロを確認し sha256 マニフェスト保存。全退避対象を `du -sh` で合計し容量比較 |
| M4 | A / O | p5 の正体（WinRE か）が未確認。sda1 の内容も未確認 | `blkid` と一時マウントで確認。実行直前に `lsblk` でデバイス名を再確認 |

### Low

| # | 視点 | 内容 | 是正 |
|---|---|---|---|
| L1 | O | 構成表が p5 → p7 と飛んでおり p6 が未説明。p1/p3/p5 の削除は目的に不要で、誤操作面を広げる | `parted print free` で欠番を確認。削除対象を p4 に限定することを検討 |
| L2 | O | ユーザー提示コマンドが「確認 → 修正 → 再確認」の1ブロック構成になっていない | AGENTS.md 方針に従い、各行の前に `echo` 見出しを付け、破壊コマンド直前に絶対パスを再表示 |

## 採用した指摘 / 却下した指摘

- **採用**: 全 Critical / High / Medium / Low を採用。3視点で重複した C1 / C2 / C3 / C4 はマージして一元化した。
- **却下**: なし。ただし「p7 を左へ移動＋拡張」は**技術的に可能だが 597G の移動で長時間・高リスク**のため、レビュー結果としては「空きを別パーティションとして使う」案を優先候補として残す（設計判断はユーザーに委ねる）。

## 次のアクション（今回は実行しない）

ユーザーは「まずはレビューとTODO記録だけでいい」と明言しているため、以下は未実行。

1. p7 の物理レイアウト確認（`parted print free`）
2. 退避対象の実体サイズと AppData 走査
3. GPT / EFI / efibootmgr のバックアップ取得
4. 修正版手順書の作成と再レビュー
5. ユーザー承認後の削除実行

## 再レビュー（2026-11-22）

### 実施内容

- 対象: `passkey-gateway/docs/windows-removal-plan-r2-20261122.md`
- 3視点（security-reviewer-r2 / arch-reviewer-r2 / ops-reviewer-r2）を並列実行
- **3視点すべてが「条件付き承認」で一致**

### 判定の推移

| 項目 | 初回 (11/18) | 再レビュー (11/22) |
|---|---|---|
| 総合判定 | マージブロック（3視点一致） | 条件付き承認（3視点一致） |
| C1 p7 拡張 | Critical | **解消**（p7 拡張を廃止し未割当維持） |
| C2 ロールバック | Critical | **解消**（段階 2 で保存済み） |
| C3 AppData | Critical | 条件付き（走査済み、資格情報は「GPT 復元時のみ」と明記が必要） |
| C4 parted 構文 | Critical | **解消**（`parted -s ... rm 4`） |
| H1 partprobe | High | **解消** |
| H2 dirty bit | High | **解消**（`ntfsfix -n`） |
| H3 権限 | High | **解消**（700/600） |
| H4 umount 競合 | High | 一部解消 → デバイス単位確認を追加 |
| H5 データ残存 | High | 条件付き（消去と復元のトレードオフを明記） |

### 再レビューで追加された主な指摘と反映

| 指摘 | 重要度 | 反映先 |
|---|---|---|
| ステップ5に承認ゲートが無い | High | r3「ステップ 5a / 5b」に分割、`wait_agent` で承認待ち |
| マウント確認がパス固定 | High | `findmnt -S /dev/nvme0n1p4` を追加 |
| os-prober が sda1 を再検出 | Medium | ステップ6に確認・分岐を追加 |
| `rm -rI` が非対話で停止 | Medium | `rm -rf --` + `realpath` 検証に変更 |
| sysfs 再確認が無い | Low | `cat /sys/block/nvme0n1/nvme0n1p7/size` を追加 |
| 権限・完全性の実効性未検証 | Medium | `stat -c %a` / `sha256sum -c` を追加 |
| blkdiscard は p4 削除後は実行不能 | Medium | 範囲外欄に明記 |

### 成果物

- 改訂版 r2: `passkey-gateway/docs/windows-removal-plan-r2-20261122.md`
- 改訂版 r3（指摘反映済み・`status: conditional-approved`）: `passkey-gateway/docs/windows-removal-plan-r3-20261122.md`

### 現在の status

**条件付き承認**。削除は未実行。r3 の「ステップ 5a 実行前ゲート」で以下をユーザー確認してからステップ 5b へ進む:

1. 退避 8.3 GiB で十分か — **閉じた（追加退避不要）**。残る AppData はゲーム系（再ログイン可）・開発ツールキャッシュ・LINE（Google バックアップ済み）・Thunderbird（未使用）で、ユーザーが不要と判断（2026-11-22 14:28 JST）
2. Edge/Firefox プロファイルを追加退避するか — **実行済み**（Edge 2.7 GiB + Firefox 121 MiB、`--checksum` 差分 0、権限 700）
3. `blkdiscard` を今実行するか — **実行しない**（ユーザー決定・2026-11-22 14:39 JST。GPT 復元経路を残す）

段階 1（退避）と段階 2（バックアップ）、ゲート 1〜3 はすべて完了。2026-11-22 14:39 JST にユーザーが「4A に進んで」と指示。破壊的操作（EFI エントリ削除・p4 削除）の直前には再度明示承認を求める二段構え。
