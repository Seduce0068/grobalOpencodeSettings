---
type: Todo
title: "TODO"
description: "タスク管理用のTODOリスト。"
tags:
  - todo
  - tasks
generated:
  by: Claude Sonnet 5.5
  at: "2026-10-31T00:10:46+09:00"
---

## 進行中

- [ ] タスクA
- [ ] タスクB

## 未着手

### 優先度: 高

- [x] Windows パーティション削除（同一 NVMe SSD / 完了・実リブート確認済み）
  - 現状: Windows は未使用だが `Users/` に個人データ 140G が残存。EFI は Kubuntu と共有。
  - 段階 1（退避 8.3G・差分 0 検証済み）と段階 2（GPT/EFI/efibootmgr バックアップ）は完了。
  - **再レビュー結果: 条件付き承認**（3視点一致）。初回の Critical は全て解消。
  - 手順書: [windows-removal-plan-r3-20261122.md](../deepseek-harness/default-workspace/passkey-gateway/docs/windows-removal-plan-r3-20261122.md)
  - 詳細: [review-report-windows-removal.md](review-report-windows-removal.md)
  - 実行前ゲート: すべて完了（退避範囲=追加不要 / ブラウザ資格情報=退避済み / blkdiscard=実行しない）。
  - 2026-11-22 14:50 に p4 削除・EFI/Microsoft 削除・update-grub を実行。15:03 にユーザーが再起動し、BootCurrent=0005 / root rw / dmesg エラー0 / サービス active を確認。
  - 2026-11-22 19:44 に GParted Live USB で p7 を左移動＋拡張（596.9G → 930.2G、333GiB の空きを統合）。19:59 に確認: ルート 520G/915G・60%、未割当なし。当初の目的を完全達成。
  - 実証レポート: passkey-gateway/docs/boot-readiness-report-20261122.md
- [ ] タスクC

### 優先度: 中

- [x] RustXNG `full` の検索元（naver / keenable / fynd）の利用規約を一次情報で確認し、公開可否を決める
  - 背景: 2026-12-03 に `rustxng` MCP を opencode / DSH へ `--profile full` で接続。§16 は私的利用のみ許可。
  - 2026-12-04: `full` は公開不可（naver は私的利用でも不可、keenable は内部利用のみ、fynd は大量利用に事前連絡）。公開用は Kagi 第一候補、Brave 次点。
  - 公開ホスト `search.serpent.pp.ua` と opencode / DSH の設定を `--profile standard` へ変更。`rustxng-search.service` は再起動済み。DSH は次回再起動で適用。
- [ ] タスクD

### 優先度: 低

- [x] `~/.agents/AGENTS.md` が 15KB を超過（2026-12-03: 195行 / 15,371B）。references への分離を検討する
  - 2026-12-04: 197行 / 14,728B を確認。200 行 / 15 KB の目安内のため完了。
- [ ] タスクE

## 完了

- [x] 完了したタスク例

## メモ

- 補足事項や気づきをここに書く。
- 2026-12-01: opencode-go の `hungerg-free` が廃止（410）し、無料代替に選んだ `hy4-flash-free` も Go プラン非収録（400）だった。Go の収録モデルは `GET https://opencode.ai/inference/go/openai/v1/models` が正本（2026-12-01 の chat は deepseek-v4.1-flash / beam-free / iceman-contributor-free / step-5 / hy4-flash の5件）。DSH の既定は `deepseek-v4.1-flash` に変更し、両ホームのモデル表から廃止 ID を除去した。台帳は `~/.agents/references/model-registry/` を更新。
- 2026-11-18: Windows 削除手順のクロスレビューを実施（セキュリティ / アーキテクチャ / 運用の3視点、全員がマージブロック判定）。詳細は [review-report-windows-removal.md](review-report-windows-removal.md) を参照。削除は未実行。
