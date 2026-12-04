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
- [x] `~/.config/opencode/service.json` の 43 文字パスワードをローテーションし、履歴から purge する
  - 2026-12-04: 43 文字の URL-safe パスワードへローテーションし、`service.json` を Git 履歴から除去して force push。`betterleaks git` は 0 件。サービス再起動で新パスワードが反映される。
  - 背景: Betterleaks が private リポジトリの履歴で `generic-password` を検出。ignore には戻さない。
  - 手順: サービスの特定 → 値のローテーション → `git filter-repo` で履歴消去 → force push（承認後）。
- [ ] タスクC

### 優先度: 中

- [x] RustXNG `full` の検索元（naver / keenable / fynd）の利用規約を一次情報で確認し、公開可否を決める
  - 背景: 2026-12-03 に `rustxng` MCP を opencode / DSH へ `--profile full` で接続。§16 は私的利用のみ許可。
  - 2026-12-04: `full` は公開不可（naver は私的利用でも不可、keenable は内部利用のみ、fynd は大量利用に事前連絡）。公開用は Kagi 第一候補、Brave 次点。
  - 公開ホスト `search.serpent.pp.ua` と opencode / DSH の設定を `--profile standard` へ変更。`rustxng-search.service` は再起動済み。DSH は次回再起動で適用。
- [ ] 秘密情報管理をローカル寄りへ移行する（第一候補: fnox + age）
  - 2026-12-04: `fnox 1.51.0` / `age 1.4.0` をユーザー領域に導入し、ダミー秘密でプロトタイプを検証（24項目 PASS）。age 1.4 の既定 PQ 鍵は fnox で復号不可のため `-pq=false` の classic 鍵を使う。ライブ移行（実鍵・復旧演習・dsh.env import・canary・旧平文削除）は未実施。
  - 背景: `bws` のセルフホストは Enterprise のみ、`op` は完全オフライン不可。
  - 候補: fnox + age（MIT、`fnox exec` / MCP / proxy / offline cache）、SOPS + age（最小構成）、OpenBao（動的資格情報が必要な場合）。
  - 詳細: 2026-12-04 の調査メモ（`bws` / `op` / fnox / SOPS / OpenBao / Infisical / Vaultwarden の比較）。
- [ ] Gemini Notebook MCP をエージェント補助前提で導入する
  - 背景: 公式 MCP `https://notebook.googleapis.com/mcp`。個人 Google アカウント限定、Workspace 不可。
  - 手順: GCP プロジェクト → Notebook API 有効化 → `notebook` スコープ ADC → MCP 設定 → 疎通確認。
- [ ] Muse の定期タスクの状態ファイル肥大化を監査する
  - 背景: `seen.md` 493KB → 17KB（96.6% 削減）の実例。異種モデル監査と「1 イン 1 アウト」で整理する。
- [ ] 動画ワークフロー（gflow-cli + Colab + Editroom）を小規模検証する
  - 制約: Editroom は Mac 限定、Flow はクレジット制、`gflow-cli` は Google 非公認。
- [ ] タスクD

### 優先度: 低

- [x] `~/.agents/AGENTS.md` が 15KB を超過（2026-12-03: 195行 / 15,371B）。references への分離を検討する
  - 2026-12-04: 197行 / 14,728B を確認。200 行 / 15 KB の目安内のため完了。
- [ ] タスクE

### 2026-12-04 セッション由来

#### 高

- [x] passkey-gateway の未 push 分を整理する（80+ commits ahead、履歴に 43 文字トークン）
  - 2026-12-04: 承認に基づき `inbox/dsh-launch-url-web.txt` を全履歴から除去し、force push。`.betterleaksignore` に誤検知5件を記録。トークンの失効はサービス未特定のため未実施。
  - 承認後: 履歴 rewrite かトークン失効確認 → push。
- [ ] WAF Managed Rules を Log から Block へ切り替える（2026-12-05 以降）
- [ ] Muse kit Phase 0-1 の採否を判断する（2026-12-11 まで）
  - 2026-12-04: `docs/muse-kit-catalog-eval-2026-12-04.md` に Top-MuseAi-Projects の評価を記録。カタログは発見用で、推薦としては未成熟（データ 2026-12-01 停止、逆方向 API・Bypass 系が混在）。採用候補は `muse4ai` / `muse-api` / `muse-cli` / `MuseAI-Skills` / `awesome-muse-skills`。公式 API・OAuth・MCP の範囲に限定する方針。

#### 中

- [x] 残作業をエージェント実行・ユーザー操作待ち・承認待ちに再分類する
  - 2026-12-05: `docs/remaining-work-classification-2026-12-05.md` に分類表、ユーザー操作コマンド、受入条件、承認待ちを記録。AMD/Logfare キー、zcode/qoder ログイン、サービス再起動、GUI 再撮影を1つのチェックリストに集約。
- [ ] 反復する注意書きを lint / test / CI gate へ移す監査を行う
  - 対象: `~/.agents/AGENTS.md` と各リポジトリの `AGENTS.md`。同じ指摘が2回出た規則を列挙し、機械化できるものをゲートへ移す。判断が必要なものだけチェックリスト化。考え方は `~/.agents/references/harness-codebase-quality.md`。
- [x] 無料・追加プロバイダと外部ハーネスを整備する
  - 2026-12-04: `small_model` を `opencode/deepseek-v4.1-flash-free` に設定。`free-explore`（無料）と `nvidia-reviewer`（NVIDIA Kimi K3.1 Pro）を追加。Gemini の不正キーを `secrets/gemini.key` の有効キーへ差し替え。DSH `headless` と Antigravity `agy -p` の指示投入を実測。`zcode` / `qodercli` を導入（ログイン待ち）。`~/.agents/references/providers.md` に手順を記録。
- [ ] AMD / Logfare の API キーを設定して疎通確認する（キー受領待ち）
  - `~/.config/opencode/scripts/set-provider-keys.sh` → `check-providers.sh`
- [ ] jarvis の `admin_token` を注入し、デプロイで fail-closed を確認する
- [ ] `workflows` の `v1` タグを更新し、呼び出し側へ修正を反映する（承認後）
- [x] ADR scaffold を作成する
  - 2026-12-04: `~/.agents/references/adr-scaffold.md` を追加し、AGENTS.md にトリガーを接続（`cec8ada`）。
- [ ] dsh-mobile 1.0.21 を実機で確認する
- [ ] モデルのクォータを実測する
- [ ] Gemini → memory-gw の OAuth を再実測する
- [ ] バックアップの実リストア試験を行う（非破壊ドリルは完了済み）

#### 低

- [x] AnyDoc / Firecrawl Parse を評価する（ローカル変換 vs マネージド）
  - 2026-12-04: `docs/anydoc-firecrawl-parse-eval-2026-12-04.md` に評価をまとめた。既定はローカル anydoc、OCR が必要なスキャン PDF のみ条件付きで Parse。数値の再現条件と未確認事項を明記。
- [ ] muse-tan の `x_thread.py` を単体 CLI として評価する
- [x] harness engineering の 8 リポジトリを学習順に試す
  - 2026-12-04: `docs/harness-engineering-learning-plan-2026-12-04.md` に学習計画を作成。教材の P01〜P08 を順に進め、P07/P08 は設計演習として代替する。
- [x] UserScripts fork を archive するか削除するか決める
  - 2026-12-04: 判断材料を `docs/userscripts-fork-decision-2026-12-04.md` に記録。**維持**を選択（上流に無い秘密除去・CI 強化・テストがあり、参照 0 件。archive は独自価値の還元/退避後、削除は非推奨）。

## 完了

- [x] 完了したタスク例

## メモ

- 補足事項や気づきをここに書く。
- 2026-12-04: 全個人リポジトリ監査の残り 23 項目は
  `/home/koppe/document/deepseek-harness/default-workspace/todo.md` に証跡付きで保管。
  第 5 波まで完了し、承認待ち・ユーザー操作待ち・大規模設計に分類済み。
- 2026-12-04: X 投稿レビューで得た実行可能項目（fnox、Gemini Notebook MCP、
  Muse 状態ファイル、動画ワークフロー）は上の「未着手」に追加した。
- 2026-12-01: opencode-go の `hungerg-free` が廃止（410）し、無料代替に選んだ `hy4-flash-free` も Go プラン非収録（400）だった。Go の収録モデルは `GET https://opencode.ai/inference/go/openai/v1/models` が正本（2026-12-01 の chat は deepseek-v4.1-flash / beam-free / iceman-contributor-free / step-5 / hy4-flash の5件）。DSH の既定は `deepseek-v4.1-flash` に変更し、両ホームのモデル表から廃止 ID を除去した。台帳は `~/.agents/references/model-registry/` を更新。
- 2026-11-18: Windows 削除手順のクロスレビューを実施（セキュリティ / アーキテクチャ / 運用の3視点、全員がマージブロック判定）。詳細は [review-report-windows-removal.md](review-report-windows-removal.md) を参照。削除は未実行。
