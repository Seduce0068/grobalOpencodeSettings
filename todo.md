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
  - 2026-12-05: 未再起動を確認。`opencode.service` の起動は 2026-11-23 15:06、
    `service.json` の更新は 2026-12-04 17:09。
  - 2026-12-05 22:23: `opencode service restart` で CLI バックグラウンドサーバ
    （127.0.0.1:49374）が再起動し、新パスワードでセッションが再接続。
  - 2026-12-05 23:05 検証: 49374 の `/api/config` は新パスワードで **200**、
    旧パスワードで **401**。ローテーションの反映を確認。
  - 残: systemd の `opencode.service` は別インスタンス（PID 2218206、
    127.0.0.1:49375、2026-11-23 起動、旧バイナリ）で未再起動。unit ファイルの
    ExecStart は 49374 を指すため、そのまま restart すると CLI サーバと衝突する。
    journal に旧 43 文字パスワードが 4 回出力されている。停止/無効化と journal の
    整理は sudo と方針判断が必要。
  - 背景: Betterleaks が private リポジトリの履歴で `generic-password` を検出。ignore には戻さない。
  - 手順: サービスの特定 → 値のローテーション → `git filter-repo` で履歴消去 → force push（承認後）。

### 優先度: 中

- [x] RustXNG `full` の検索元（naver / keenable / fynd）の利用規約を一次情報で確認し、公開可否を決める
  - 背景: 2026-12-03 に `rustxng` MCP を opencode / DSH へ `--profile full` で接続。§16 は私的利用のみ許可。
  - 2026-12-04: `full` は公開不可（naver は私的利用でも不可、keenable は内部利用のみ、fynd は大量利用に事前連絡）。公開用は Kagi 第一候補、Brave 次点。
  - 公開ホスト `search.serpent.pp.ua` と opencode / DSH の設定を `--profile standard` へ変更。`rustxng-search.service` は再起動済み。DSH は次回再起動で適用。
- [ ] 秘密情報管理をローカル寄りへ移行する（第一候補: fnox + age）
  - 2026-12-04: `fnox 1.51.0` / `age 1.4.0` をユーザー領域に導入し、ダミー秘密でプロトタイプを検証（24項目 PASS）。age 1.4 の既定 PQ 鍵は fnox で復号不可のため `-pq=false` の classic 鍵を使う。ライブ移行（実鍵・復旧演習・dsh.env import・canary・旧平文削除）は未実施。
  - 2026-12-05: `mise use -g fnox age` でグローバル化し、shim を有効化。再確認では
    classic 鍵の `fnox exec` 注入が成功、誤鍵と既定 PQ 鍵は exit 1（fail-closed）。
  - 2026-12-06: **ライブ移行の第 1 段を実施**。
    - `age-keygen -pq=false` で classic 鍵を `~/.config/fnox/age.txt` に生成（既定の PQ 鍵は fnox で復号不可）。
    - `fnox provider add age age --global` で `~/.config/fnox/config.toml` を作成。
    - `fnox import env --input dsh.env --provider age --global --force` で **15 秘密を暗号化**。
    - `fnox exec` で 5 つの主要キーが正しい長さで注入されることを実測。誤鍵は fail-closed。
    - `dsh.env` は `dsh.env.bak-fnox-20261206-152416` に退避（**まだ平文のまま残している**）。
  - 残作業: systemd の `EnvironmentFile=` を `fnox exec` 経由へ切り替える。切り替え後、
    `dsh.env` の平文を削除する。ロールバックは退避ファイルを戻すだけ。
  - 背景: `bws` のセルフホストは Enterprise のみ、`op` は完全オフライン不可。
  - 候補: fnox + age（MIT、`fnox exec` / MCP / proxy / offline cache）、SOPS + age（最小構成）、OpenBao（動的資格情報が必要な場合）。
  - 詳細: 2026-12-04 の調査メモ（`bws` / `op` / fnox / SOPS / OpenBao / Infisical / Vaultwarden の比較）。
- [x] Gemini Notebook MCP をエージェント補助前提で導入する
  - 2026-12-06: `notebooklm-mcp-cli 0.16.10` を pipx で導入。`nlm login` で
    OAuth 認証（Cookie 46 + CSRF）、DSH の profile に `mcp-notebooklm`（stdio）を追加。
    55 ツールが使える（notebook / source / chat / studio / research / 共有）。
    認証情報は `~/.notebooklm-mcp-cli/profiles/default`（保護は `nlm auth storage set protected`）。
  - 背景: 公式 MCP `https://notebook.googleapis.com/mcp`。個人 Google アカウント限定、Workspace 不可。
  - 手順: GCP プロジェクト → Notebook API 有効化 → `notebook` スコープ ADC → MCP 設定 → 疎通確認。
- [ ] Muse の定期タスクの状態ファイル肥大化を監査する
  - 背景: `seen.md` 493KB → 17KB（96.6% 削減）の実例。異種モデル監査と「1 イン 1 アウト」で整理する。
  - 2026-12-05: 対象は **Muse 側の `~/workspace/ops/`**。PC の `/home/<user>/muse-kit/ops/`
    は読み取り専用の控えで、`seen.md` / `~/.muse` は PC に無い。
    監査は Muse ランタイムへアクセスできる状態で実行する。
    手順: Muse の `~/workspace/ops/` で `du -h` と行数を取り、`seen.md` の最終更新と
    追記単位を確認する。1 イン 1 アウトの候補は「同じ URL の再出現」「解決済みの
    通知」「90 日超の低頻度項目」。削減はバックアップを取ってから行う。
- [ ] 動画ワークフロー（gflow-cli + Colab + Editroom）を小規模検証する
  - 制約: Editroom は Mac 限定、Flow はクレジット制、`gflow-cli` は Google 非公認。
  - 2026-12-05: Colab の全ランタイムに `agy` 1.5.5 が同梱済み（無料枠を含む）。
    動画ジョブの依存導入やノートブック操作は、Colab UI の `agy` に任せられる。
    ただし認証はランタイムごとで、`colab exec` からは OAuth を完了できない。
- [ ] Colab の `agy` にサインインし、T4 で小規模検証する（ユーザー操作）
  - 背景: 2026-12-02 に Colab 全プランへ Antigravity CLI が同梱された。
    無料は Gemini 4 Hydrogen、Google AI Pro / Ultra は Carbon・Neon・Orchestrator。
    Colab の計算資源と Antigravity のモデル枠は別。
  - 手順: Colab で T4 に接続 → ターミナルで `agy` → Google OAuth でサインイン
    （データ収集の同意はオフ）→ 小さなノートブック操作を依頼 → `colab stop`。
  - 注意: 無料枠の SSH・リモートデスクトップは規約違反。OAuth トークンを VM から
    持ち出さない。`~/.gemini` の自作ファイルはランタイム終了で消える。

- [x] セッション由来の X リンクと文書を棚卸しする
  - 2026-12-05: 2026-12-02〜05 のセッションから X 103 件（ユーザー投入 90 件）と
    外部文書 410 件を `~/.local/share/session-archive/2026-12-05/` に TSV で保存。
    索引は `notes/2026-12-05-session-link-inventory.md`（Policy）。
    再生成は `~/.config/opencode/scripts/session-links-export.py`。
  - 棚卸しはテーマ別: Antigravity/Neon、Muse、記憶・ナレッジ、ハーネス、
    品質・法規、Colab/agy。

- [x] 所有スクリプトの Rust 化パイロットを実施する
  - Phase 1（2026-12-06）: `tools/ai-env` に `models snapshot` / `inventory` / `references` を実装。
    テスト 18 件、clippy 0。`/home/<user>/references/INDEX.md` を自動生成（40 SKILL.md）。
  - **Phase 2（2026-12-06）**: `ai-env signals` を追加し、`ai-env-signal-scan.py` を移植。
    同一ネットワークで **Python 10.5 秒 → Rust 5.2 秒**。digest は 15 releases / 3 issues。
    テスト 21 件、clippy 0。
  - 2026-12-04 に `passkey-gateway/docs/rust-conversion-assessment.md` で設計・承認済み。
    2026-12-05 時点で `tools/ai-env/` は未作成、パイロット未着手。
  - 最初は `ai-env inventory` と `ai-env models snapshot`。旧 Python の `--json` を
    fixture にし、2 週間並行実行して差分を確認する。Shell と外部 skill は対象外。
  - 新規 Python（gemini-proxy / session-links-export / jev-score）は仕様が固まるまで残す。
  - 2026-12-06: 前提が崩れている。設計書が対象とする `ai-env-inventory.py` と
    `model-catalog-snapshot.py` がホスト上に存在しない（`find` で 0 件）。設計時の
    スクリプトが移動・削除された可能性。再開には対象の再特定が必要。

- [x] Antigravity の 5 時間・週次枠を守る運用を試す
  - 2026-12-06: `agy-usage-log.py`（既存）を `dsh-agy-usage.timer` で **6 時間ごと**に自動記録。
    `~/.local/share/agy-usage-log/usage.jsonl` に残量の割合とリセット時刻のみを保存
    （会話 ID・トークン・アカウント識別子は記録しない設計）。
  - 2026-12-05: `templates/antigravityignore` を追加。軽い確認は Hydrogen / Low、
    設計・監査だけ Neon / High にする。
  - 2026-12-05: `.antigravityignore` を主作業場（Policy リポジトリ）へ配置（ac2ba4a、push 済み）。
    記録先 `~/.local/share/agy-usage-log/`（README と本日分の雛形）を作成。
    agy セッション起動自体が枠を消すかは未確認のため、エージェントの勝手な起動はしない。
    初回 `/usage` はユーザー操作で記録する。
  - 2026-12-05 訂正: `agy usage --json` は **CLI サブコマンドとして存在**した
    （前回「TUI 内スラッシュコマンド」と記録したのは誤り）。`agy-usage-log.py` で
    自動記録に置き換えた。実測: Gemini weekly 99.7%（reset 12-11）、5h 99.9%、
    Claude/GPT 100%（未使用）。ACP 実証 1 回（入力 25,120 トークン）で約 0.3% 消費。
    クォータは 2 グループ（Gemini 系 / Claude・GPT）× weekly・5h の 4 バケット。
  - `gemini-proxy.py relay-dir --root <Drive>/neon-relay` で HANDOFF / in / out を作り、
    `relay --surface task` で Gemini アプリの Task（Gemini 4 Neon）へ渡す。
  - 記事の「カスタムエージェント 4 倍」「週次 30〜50%」は未検証。1 週間 `/usage` を
    記録して判断する。`.antigravityignore` と `useG1Credits` はローカルで確認済み。

- [x] ハーネス設計の検討調査を棚卸しする（2026-12-05 完了）
  - 2026-12-05: 対象は `document/deepseek-harness/default-workspace/docs/` の
    `*harness*.md` 15 本。索引と作業仮説を Policy の
    `notes/2026-12-05-harness-orchestration-hypothesis.md` に置いた。
  - 仮説: オーケストレーターは Gemini（Task + Gemini 4 Neon / Antigravity Neon）。
    Claude の役割は未定（レビュー・推敲・リリーフ候補）、GPT は未契約。
    親（Go）は実行・統合・最終検証に残す。
  - 2026-12-05 棚卸し完了: 重複 P1〜P10・不整合 V2〜V10（V1 は誤検知）を原文照合し、
    Policy の `notes/2026-12-05-harness-docs-consolidation.md` に統合（e76dc43、push 済み）。
    採用候補 9 件、保留 6 件、Gemini 役割表（仮説）と次の 3 タスクを確定。
    15 本からオーケストレーションの直接記述は無し（P6）— 役割表は比較試験で判断する。
  - 残: 次の 3 タスク（共通定義の作成と 15 本の差し替え / V8・V9・V10 の修正 /
    オーケストレーター比較試験）。詳細は Policy の `todo.md` と棚卸し Note を参照。

- [x] DSH web の subagent-codex / subagent-claude-code を更新する
  - 2026-12-06: **0.2.3-alpha.3 対応版が公開済み**だった。`dsh plugin --profile web add` で
    両方を 0.2.3-alpha.3 に更新。再起動後 `dsh plugin --profile web list` で警告 0 を確認。
  - **実体の CLI は使えない（2026-12-06 に確定）**:
    - **`claude` は課金プランが必須**で、無料ではログインすらできない（ユーザー確認）。
      `subagent_claude_code` は `stage: query-run, category: invalid-result, exit 1`。
      → **Claude 系は `agy --model claude-opus-5-5-high` 経由で使う**。AGENTS.md §7 に明記。
    - **`codex` も課金プラン必須**（ユーザー確認）。`subagent_codex` も使えない。
      ChatGPT アカウントでは 10 モデルすべてが「not supported」。**GPT 系はこの環境に経路がない**
      （`agy` のモデル一覧にも GPT は無い）。
    - `~/.codex/config.toml` の `mcp_servers.tavily.type` は削除済み（警告が消えた）。
    - **使える経路は Gemini と Claude（agy 経由）だけ**。DSH 内蔵の `subagent` は
      `opencode-go/deepseek-v4.1-flash` などの無料枠で動く。

### 優先度: 低

- [x] `~/.agents/AGENTS.md` が 15KB を超過（2026-12-03: 195行 / 15,371B）。references への分離を検討する
  - 2026-12-04: 197行 / 14,728B を確認。200 行 / 15 KB の目安内のため完了。

### 2026-12-04 セッション由来

#### 高

- [x] passkey-gateway の未 push 分を整理する（80+ commits ahead、履歴に 43 文字トークン）
  - 2026-12-04: 承認に基づき `inbox/dsh-launch-url-web.txt` を全履歴から除去し、force push。`.betterleaksignore` に誤検知5件を記録。トークンの失効はサービス未特定のため未実施。
  - 承認後: 履歴 rewrite かトークン失効確認 → push。
- [x] WAF Managed Rules を Log から Block へ切り替える（2026-12-05 以降 / 2026-12-06: Log 維持で確定）
  - 2026-12-04 23:04 JST 時点ではゲート前。12-05 以降に wrangler で実施する。
  - **2026-12-06 完了: Log のまま確定（ユーザー判断）。** Log には特にデメリットがない。
    Block に変える目的が記録されておらず、誤遮断の危険だけを負うため変更しない。
    WAF は検知と記録の役割に限定し、遮断が必要になったら目的とセットで再検討する。
- [x] Muse kit Phase 0-1 の採否を判断する（2026-12-11 まで）
  - **2026-12-06 完了: 採用。** 5 リポジトリを導入し、`MuseAI-Skills` の正体も判明した。
  - `muse-cli` 0.3.25 を導入・認証済み（vm_id `4e4cf459`）。`muse4ai` をビルド。
  - **`muse-hub`（Private）を新設**: X リンク 96 件を台帳化し、Muse が `github` コネクタで読む。
    Muse 自身が tool 16 件から 3 件を選定（`last30days-skill` / `rederive` / `duckdb`）、
    4 件を除外。`last30days-skill` の「API キー不要」は誤りで、X・YouTube にはキーが要ると訂正された。
  - **`MuseAI-Skills` の正体**: リンク集ではなく、Muse/Hatch の内蔵スキル 68 件と
    実行環境スナップショット（Node.js/npm/bwrap、コード 114 件）。ライセンスなし。
    Muse の VM 内にもともとあるので、再投入する意味はない。参照のみ。
  - レポート: `reports/2026-12-06-muse-knowledge-base.md`
  - **2026-12-06 仕上げ（agy の判断で実施）**:
    - `muse-hub` を agy に評価させ、**4 件の致命的な破綻**を指摘された。
      `primary_checked` が全 77 件 true（未検証の knowhow/case も含む）、`classified.raw.txt` に本文が無い、
      tweet と repo のリネージが無い、未作成パスへの参照。すべて修正済み。
    - スキーマを `kind` / `target` / `signal_quality` / `verification_stage` / `action_status` の 4 軸へ移行。
      `rejected.jsonl` を分離。`tools.jsonl` を正本に `tool-candidates.md` を自動生成。
      `context.md`（Muse の導入可能形式・既導入・信頼境界）を新設。
      `scripts/validate.py` でパス存在・重複・列挙値・リネージを機械検証。
    - `last30days-skill`（v4.9.0 / MIT）の `SKILL.md` を `muse-hub/skills/` に配置。
      キーなしで Reddit / HN / Polymarket / GitHub が動く。X / YouTube はキーが必要。
    - **`x-ingest` を Rust で実装**（std のみ、外部クレート 0、テスト 8 件、clippy 0）。
      Issue のコメントから URL を拾い FxTwitter で本文取得、`records.jsonl` へ追記。
      E2E: 初回 `new=1`、2 回目 `new=0 skipped=1`。`dsh-x-ingest.timer`（毎日 19:10）。
  - **2026-12-06 採否: 保留。** 根拠は 3 点。
    (1) `~/muse-kit/` の評価文書は「カタログは発見用で推薦として未成熟」と結論している。
    (2) データが 2026-12-01 で停止している。
    (3) 逆方向 API・Bypass 系が混在し、採用候補を公式 API・OAuth・MCP の範囲に絞る作業が残る。
    12-11 までに「採用候補 5 件のどれを試すか」を決められなければ、そのまま中止（アーカイブ）にする。
  - 2026-12-04: `docs/muse-kit-catalog-eval-2026-12-04.md` に Top-MuseAi-Projects の評価を記録。カタログは発見用で、推薦としては未成熟（データ 2026-12-01 停止、逆方向 API・Bypass 系が混在）。採用候補は `muse4ai` / `muse-api` / `muse-cli` / `MuseAI-Skills` / `awesome-muse-skills`。公式 API・OAuth・MCP の範囲に限定する方針。

#### 中

- [x] 残作業をエージェント実行・ユーザー操作待ち・承認待ちに再分類する
  - 2026-12-05: `docs/remaining-work-classification-2026-12-05.md` に分類表、ユーザー操作コマンド、受入条件、承認待ちを記録。AMD/Logfare キー、zcode/qoder ログイン、サービス再起動、GUI 再撮影を1つのチェックリストに集約。
- [x] zcode の Z.AI API キーをローテーションする（診断出力への露出）
  - `~/.zcode/v2/provider_config.json` の `apiKey` が 2026-12-05 の設定ダンプに表示された。
  - **2026-12-06: 対処不要（ユーザー判断）。** 露出の判定基準は「外部へ送信されたか」。
    ローカルでエージェントが読んだだけでは、値を外部で再生成・再利用できない。
    公開サイト・リポジトリ・外部サービスへアップロードした場合のみローテーションする。
- [x] 反復する注意書きを lint / test / CI gate へ移す監査を行う
  - 2026-12-06: `passkey-gateway` の `docs/` **781 件の lint エラーを 0 にした**。
    605 件は `--fix`、176 件は折り返し・フェンス言語・重複 H1 の手修正。87 ファイル。
    `.markdownlintignore` を削除し、CI が `README.md` と `docs/` 全体を検査する。
    `~/.agents` と `Policy` にも markdownlint の CI ゲートを導入済み。
  - 対象: `~/.agents/AGENTS.md` と各リポジトリの `AGENTS.md`。同じ指摘が2回出た規則を列挙し、機械化できるものをゲートへ移す。判断が必要なものだけチェックリスト化。考え方は `~/.agents/references/harness-codebase-quality.md`。
  - 2026-12-04: Policy リポジトリで OKF frontmatter 検証をゲート化。
    `scripts/okf-validate.rs`（必須キー・RFC 3339 オフセット・tags・型・
    予約ファイルの形）を追加し、pre-commit と AGENTS.md の検証手順へ接続。
    58 文書 OK、markdownlint 0、`f8a5ab7` を push。他リポジトリは未着手。
  - 2026-12-06: ゲート化の棚卸し。Policy は okf-validate + markdownlint + pre-commit が稼働。
  - 2026-12-06: `~/.agents` に `.markdownlint.jsonc`（120 文字）と CI ゲートを追加。
    長行 46 行を折り返し、テーブルの未エスケープパイプ・見出し前の空行・重複見出しを修正。
    `references/*.md` のみ対象（ベンダーツリーは除外）。`abf1f62`。
    passkey-gateway / agents / 各個人リポジトリは secret-gates + rust-gates へ委譲済みだが、
    OKF 相当の文書ゲートは未展開。次の対象は agents（AGENTS.md の 12,000 トークン上限）と
    passkey-gateway（docs/ のリンク検証）。
- [x] 無料・追加プロバイダと外部ハーネスを整備する
  - 2026-12-04: `small_model` を `opencode/deepseek-v4.1-flash-free` に設定。
    `free-explore`（無料）と `nvidia-reviewer`（NVIDIA Kimi K3.1 Pro）を追加。
    Gemini の不正キーを `secrets/gemini.key` の有効キーへ差し替え。
    DSH `headless` と Antigravity `agy -p` の指示投入を実測。
    `zcode` / `qodercli` を導入（ログイン待ち）。
    `~/.agents/references/providers.md` に手順を記録。
  - 2026-12-05: zcode（Z.AI）・qodercli・wrangler・npm のログイン完了。bitwarden は
    ログイン済みで vault は locked。qoder は認証済みだが推論は 403（pricing）。
    DeepAI Code は GUI ログインのみで CLI から確認できない。
  - 2026-12-05 追記: DeepAI GUI はログイン完了（ユーザー確認）。bitwarden は
    ユーザーのシェルで `bw unlock` 済み（`bw status` が `unlocked`）。
    エージェントのシェルは `BW_SESSION` を持たないため `locked` に見える。
    `bw` をエージェントから使うには、`BW_SESSION` を export した
    シェルで起動する必要がある。
    qoder デスクトップ版は 2026-12-05 にインストール済み
    （`qoder 1:0.6.2`）。zcode と qoder は無料モデルが実質使えない（ユーザー確認）。
    無料枠は opencode の `opencode/*-free` / `aihubmix/*-free` /
    `console-openrouter/*:free` / ローカル Ollama と、DeepAI Code GUI の無料モデルを使う。
  - 2026-12-05: DeepAI のキーを正規化（BOM 除去、600）。API の `text2img` は
    402（Pro 必須）で、無料枠は GUI 内のみ。
  - 2026-12-05: **無料運用はミートプロンプトプロキシ方式**。`scripts/deepai-relay.py` が
    プロンプトを `~/.local/share/deepai-relay/` にバッチ保存し、クリップボードへコピーして
    GUI を開く。回答は `deepai-relay.py save <batch> <file|->` で同じバッチへ追記する。
    ネットワーク呼び出しはしない。`deepai-image.sh` は Pro 加入後のみ使う。
- [x] AMD / Logfare の API キーを設定して疎通確認する
  - `~/.config/opencode/scripts/set-provider-keys.sh` → `check-providers.sh`
  - 2026-12-05: 両方 `chat/completions` 200。AMD の Base URL は
    `https://api.tokenlab.amd.com/v1`（旧 `developer.amd.com.cn/radeon/api/v1` から変更）。
    Logfare は `logfare/auto` で 200。opencode からも両方の応答を確認。
    キー末尾の空白が 401 / curl 43 の原因だったため、キーを正規化し、
    スクリプトはヘッダーを一時ファイル経由で渡すよう修正。
- [x] jarvis の `admin_token` を注入し、デプロイで fail-closed を確認する
  - 2026-12-05: ローカル検証は完了。トークン無し/wrong は `401`、正トークンは
    policy まで到達、空白トークンは起動時に `admin_token is set but blank` で exit 1。
  - 2026-12-05: 実機へ注入済み。`/etc/jarvis/jarvis-mcp-gw.env` に 64 hex を追記し
    `jarvis-mcp-gw` を再起動。`/health` 200、`/v1/execute` 無トークン 401・誤トークン
    401・正トークン 403（認証通過）、`/mcp` 無トークン 401。プロセス env にも
    `JARVIS_MCP_GW_ADMIN_TOKEN`（64）を確認。
  - opencode 側は `secrets/jarvis-admin-token`（600）と
    `opencode.jsonc` の `x-jarvis-admin-token` ヘッダを追加。
    `opencode mcp list` で `jarvis-gateway connected` を確認。
    稼働中の TUI へ反映するには opencode の再起動が必要。
- [x] `workflows` の `v1` タグを更新し、呼び出し側へ修正を反映する
  - 2026-12-05: `Seduce0068/workflows` の `v1` を main（`3367f29`）へ移動。
    呼び出し側 6 リポジトリは全て `@v1` 参照のため変更不要。入力検証の許可リストが
    既存 caller の `rust_toolchain` / `env_vars` を拒否しないことを確認。
    ローカルの gpui-task-manager worktree だけは旧 SHA 固定のまま（未 push branch）。
- [x] ADR scaffold を作成する
  - 2026-12-04: `~/.agents/references/adr-scaffold.md` を追加し、AGENTS.md にトリガーを接続（`cec8ada`）。
- [ ] dsh-mobile 1.0.21 を実機で確認する
  - **2026-12-06 採否: 対象を 1.0.20-fork に変更。** 最新のアーティファクトは 1.0.20-fork で、
    1.0.21 は存在しない。`adb push` で `/sdcard/Download/` へ転送済み（1,022,849 bytes）。
    接続中の端末は `emulator-5554` のみで、**実機は未接続**。実機での確認は未実施。
- [x] モデルのクォータを実測する
  - 2026-12-05: Hugging Face は `hf auth login` OAuth 完了。`/v1/models` は 200 だが、
    `chat/completions` は 402（pre-paid credits / PRO が必要）。無料のチャット推論には
    使えないため、モデル探索・データセット用途に限定。
  - 2026-12-05: Google AI Pro の Colab 特典を実測。`colab usage` で
    **199.76 compute units**（usage rate 0.00/hr）。Colab の GPU/TPU 用で、
    Antigravity のモデル枠・Gemini API クレジットとは別。
  - 2026-12-05: OpenCode Go usage を実測。rolling 5%、weekly 83%、monthly 56%
    （2026-12-04T16:07Z 時点、weekly は 12-07 00:00Z リセット）。Jev 1.14 の
    systemone は Go の allowance 内で `cost=0`、`list_cost=1.709e-05`。
  - 2026-12-06: 全プロバイダを再測定。Google 200 / NVIDIA 200 / AMD chat 200 /
    Logfare models 200（chat は 000 = タイムアウト）。AMD は `models` が 401 で
    `chat/completions` が 200 のため、モデル一覧ではなく推論で確認する。

- [x] Gemini → memory-gw の OAuth を再実測する
  - 2026-12-05: サーバ側を再実測。`/.well-known/oauth-protected-resource` 200、
    `/.well-known/oauth-authorization-server` 200（authorize/token/register、S256）、
    トークンなし `/mcp` は 401 + `WWW-Authenticate`。DCR は 201 で client を発行し、
    `/authorize` は 200 の承認コード入力画面、偽 code の `/token` は 400 `invalid_grant`。
  - 承認コードは入力していない。Gemini アプリ側の再認証はユーザー操作。
    記録: `passkey-gateway/docs/mcp-relay.md`。
- [ ] バックアップの実リストア試験を行う（非破壊ドリルは完了済み）
  - **2026-12-06 採否: ドリルで止める（本番適用しない）。** 根拠は 2 点。
    (1) `/mnt/timeshift` の読み取りに sudo が必要で、エージェントからは実行できない。
    (2) 本番へ適用すると稼働中の Pocket ID / DSH を停止する必要があり、復旧失敗時の影響が大きい。
  - **2026-12-06 実測（R2 側、sudo 不要）**: `restic restore latest --target /tmp/restore-r2` で
    49 ファイル / 463 KiB を復元。**ハッシュが 3 件すべて現在のファイルと一致**。
    - `AGENTS.md`: 209 行（一致）
    - `cordis.patch.yml`: 203,414 bytes（一致）
    - `dsh.env`: 15 キー（一致）
    - `references`: 28 本（一致）
    オフサイト側の復元は実証済み。
  - **2026-12-06 追記: `/mnt/timeshift` 側のドリルも完了（sudo 不要だった）。**
    - パスは `/mnt/timeshift/dsh-passkey-backup/`（`backup/` は入らない）。`.tar.gz` ではなく
      `auto-YYYYMMDD-HHMMSS/` という世代ディレクトリ。
    - `sha256sum -c SHA256SUMS` で **11 件すべて OK**（`config.tar.gz` 6.5GB / `repos.tar.gz` 186MB /
      `pocket-id.db` 5.7MB / `secrets.tar.gz.gpg` / `state.txt` / `cloudflared/*` 6 件）。
    - `sqlite3 pocket-id.db 'PRAGMA integrity_check;'` → **`ok`**（5.7MB の実データ）。
      テーブル: `users` / `user_groups` / `apis` / `oidc_clients...` など。
    - `tar -tzf config.tar.gz` で `cordis.patch.yml` と systemd unit が含まれることを確認。
    - **注意**: このバックアップは会話履歴と秘密を含む。`README-RESTORE.txt` に
      「共有・アップロード禁止」と明記。`repos.tar.gz` は `*.env*` 除外済み。
  - 両系統のドリルが完了し、同一拠点と別拠点のどちらからも復元できることを実証した。
  - 2026-12-05: 最新セット `onoderakeita-systemproductname-20261204-002455` は
    COMPLETE、verify `ok=17 fail=0`（PG dump 3471B、Qdrant snapshot 247296B）。
    非 root の dry-run は `BACKUP_DIR_UNREADABLE` で停止。`--apply` は
    `opencode` 自身を停止するため、このセッションからは実行できない。
  - 2026-11-23 の実機演習は PG 6テーブル復元・Qdrant upload 200 まで成功したが、
    本番 Qdrant が `points_count=0` のため fail-closed ガードで exit 1。
    2026-12-05 再確認でも `points_count=0`。
  - 次: 作業の切れ目に外部 TTY で次を実行し、PG/config の復元を完了させる。

    ```bash
    sudo env BACKUP_ROOT=/var/lib/postgresql/jarvis-backups \
      bash infra/scripts/restore-local.sh --latest --skip-qdrant --apply
    ```

    Qdrant を含めるには collection に1点入れるか、空を許容する設計判断が必要。

#### 低

- [x] AnyDoc / Firecrawl Parse を評価する（ローカル変換 vs マネージド）
  - 2026-12-04: `docs/anydoc-firecrawl-parse-eval-2026-12-04.md` に評価をまとめた。
    既定はローカル anydoc、OCR が必要なスキャン PDF のみ条件付きで Parse。
    数値の再現条件と未確認事項を明記。
- [x] muse-tan の `x_thread.py` を単体 CLI として評価する
  - 2026-12-05: `nyanshiba/muse-tan`（MIT、457 stars）を clone して評価。
    `workspace/custom-connectors/custom.x_thread/bin/x_thread.py` は標準ライブラリのみで動作。
    `--mode thread` は長文全文、`--mode post` は長文を切り詰める。引用・他人の返信も取得。
    X の非公式 syndication / 未認証 HTML 依存。大量取得・ポーリング・再配布は
    作者が禁止。
    `--media` は画像のみ（動画/GIF 非対応）。
- [x] harness engineering の 8 リポジトリを学習順に試す
  - 2026-12-04: `docs/harness-engineering-learning-plan-2026-12-04.md` に学習計画を作成。教材の P01〜P08 を順に進め、P07/P08 は設計演習として代替する。
- [x] UserScripts fork を archive するか削除するか決める
  - 2026-12-04: 判断材料を `docs/userscripts-fork-decision-2026-12-04.md` に記録。**維持**を選択（上流に無い秘密除去・CI 強化・テストがあり、参照 0 件。archive は独自価値の還元/退避後、削除は非推奨）。


### 2026-12-06 Claude Opus による補充

- [x] `system-diag-watch.service` を直すか退役させる（2026-11-22 から 203/EXEC で失敗）
  - 2026-12-06: `system-diag-tool` を `cargo build --release` でビルドし、ユニットを再起動。active (running)。
- [x] 日次 `dsh-health-report` に failed unit / 動いていない timer の検知を追加する
  - 2026-12-06: `~/.dsh/scripts/health-report.sh` を新規作成。ディスク閾値（80% 注意 / 85% 超過）、failed unit、enabled だが inactive な timer を検知。`dsh-health-report.timer`（毎日 07:30）を有効化。実測で 81% 警告と failed unit 11 件を検出。
- [x] `dsh-plugin-update.timer` を復旧し、停止原因を記録する
  - 2026-12-06: `systemctl --user start` で active (waiting)。次回 03:34。enabled だが停止していた原因は未特定（手動 stop の可能性）。
- [x] ディスク使用量の増加原因を調査し、閾値警告を追加する（81% / 702G）
  - 2026-12-06: 内訳を特定。`~/ドキュメント` 203G、`~/document` 91G、`~/.cache` 40G（rust-script 5.9G ほか）、`~/.local` 41G。閾値警告は未実装（別タスク）。
- [x] `~/.agents/AGENTS.md` を 200 行 / 15KB 以内へ再分割する（現在 240 行 / 19,300B）
  - 2026-12-06: 240 行 / 19,300B → **202 行 / 15,414B**。`scripting-rust.md` を新設し、§3/§7/§9/§12/§13/§14/§15/§16 の詳細を references へ移した。全参照の到達性を検証済み。`21b2b84`。
- [x] `GEMINI.md` の自己矛盾（web_search と Grounding 禁止、Python 原則禁止と実運用）を整理する
  - 2026-12-06: §4 の `google_web_search` を外し、4 系統（標準検索 / Context7 / Tavily / Exa）の
    役割分担を明記。§5 を「Rust 第一候補、既存 Python/Bash は維持、実験は許容」に緩和。§7 と整合。
    訂正: 当初「Tavily に統一」と誤修正したが、役割分離を壊すため差し戻した。
- [x] `~/references` の鮮度を監査し更新手順を自動化する（INDEX が 2026-06-29 のまま）
  - 2026-12-06: `ai-env references` サブコマンドを追加。`SKILL.md` 40 件を走査し `INDEX.md` を再生成（70 行 / 3,431B）。ベンダーツリー（`.git` / `node_modules` / `target` / `.mintlify`）は除外。テスト 18 件通過、clippy 0。`f50bd46f`。
  - 2026-12-06: 実測。`INDEX.md` は手動生成で、生成スクリプトは存在しない。8.4GB、`SKILL.md` 40 件。
    自動化には SKILL.md を走査してツリーを再生成するスクリプトが必要。
- [x] NotebookLM の認証情報を保護モードへ移行し Cookie 期限切れを検知する
  - 2026-12-06: `nlm auth storage set protected` で暗号化。`cookies.json` は暗号化コピーに置換。期限切れ検知は `nlm login --check` を定期実行する形で未実装。
- [ ] NotebookLM に入れてよい文書の公開範囲ポリシーを決める
- [x] 同地点でない暗号化リモートバックアップを用意する（現状は sdb2 で同一拠点 / 2026-12-06 構成済み）
  - **2026-12-06 採否: Cloudflare R2 を使う。** 根拠は 3 点。
    (1) 既に Cloudflare を Tunnel・WAF で使っており、認証の追加が最小。
    (2) 10GB まで無料で、設定ファイル程度なら余裕がある。
    (3) `rclone` と `restic` は導入済み（v1.76.0 / 0.18.1）。
  - **2026-12-06 完了**: R2 バケット `dsh-backup` を作成し、`restic` で暗号化バックアップを開始。
    - リポジトリ `32f046fea4`、スナップショット `a196bbe0` / `6d68ec3d`（49 ファイル / 463 KiB）。
    - `restic check` で `no errors were found`。
    - `dsh-backup-r2.timer`（毎日 04:40）を有効化。保持は daily 7 / weekly 4 / monthly 3。
      12-07 の初回定刻実行確認は別タスクで追跡。
    - 秘密値は `fnox`（`R2_ACCESS_KEY` / `R2_SECRET_KEY` / `RESTIC_PASSWORD`）に保存。
      `RESTIC_PASSWORD` はパスワードマネージャーにも控え済み（ユーザー確認）。
    - **`rclone.conf` に `no_check_bucket = true` が必須**。無いと restic が `CreateBucket` を試みて 403。
    - 記録: `~/.config/opencode/scripts/backup-r2/`（スクリプト・unit・README）。`1c31b89`。
- [x] DSH ハーネスのゼロからの再構築手順書を作る
  - 2026-12-06: `notes/2026-12-06-harness-rebuild-runbook.md`（9 章、3.5〜5 時間）。
    各章で「コピー / 再生成」を区別し、罠と検証手順を明記。`okf-validate` 74 件 OK。`87987a6`。
- [x] 行動回帰テスト 5 ケースを定期実行に組み込む
  - 2026-12-06: `~/.dsh/scripts/behavioral-evals.sh` を作成。agy（`gemini-4-neon`）で 5 ケースを実行し PASS/FAIL を判定。**PASS=5 / FAIL=0**。`dsh-behavioral-evals.timer`（毎週日曜 08:00）を有効化。レポートは `~/.local/share/behavioral-evals/`。
- [ ] 2026-12-07 に初回実行される 4 timer の結果を確認する
  - **2026-12-06 事前検証**: `dsh-selftest.service` を手動実行し **RESULT: PASS** を確認
    （compose config 4 件 OK、unit test 2 件 OK、`verify-gate.sh` OK、11.5 秒 / 273MB）。
  - `dsh-ai-env-signals.timer` は新規作成（毎週月曜 08:10）。手動実行で 15 releases / 3 issues。
  - `dsh-backup-r2.timer` は新規作成（毎日 04:40）。初回バックアップと復元を実証済み。
  - 残る確認は 12-07 の定刻実行そのもの（出力先と通知の届き方）。
- [x] Tavily / Exa / Context7 の残クレジット記録とログローテーションを追加する（2026-12-06 完了）
  - 2026-12-06: journal が **786MB → 1.2GB → 499.5M** に整理。`SystemMaxUse=500M` /
    `SystemMaxFileSize=50M` / `MaxRetentionSec=30day` を `/etc/systemd/journald.conf.d/` に適用。
    `journalctl --vacuum-size=500M` を **sudoers に NOPASSWD で登録**（引数固定）し、
    `health-report.sh` が sudo なしで vacuum できるようにした（`~/.dsh/root-setup/apply.sh`）。
  - 残クレジット: **Tavily は API で取得できる**（`https://api.tavily.com/usage`）。
    Researcher プラン 230/1000（残り 770）。**Exa は usage API を提供していない**（404）。
    Context7 は API キーを導入したが残量の概念なし。
  - 2026-12-06: `health-report.sh` に journal サイズ・Colab・Tavily 残量・Exa 案内を追加。毎日 07:30 に記録。
  - Colab は `colab --auth adc` で ADC を使えば OAuth 不要。残高 **199.76 compute units**。
  - Tavily CLI は `tvly`（`$HOME/.npm-global/bin/tvly`、`@tavily/cli@1.0.2`）。
    Context7 の CLI は未導入（MCP のみ）。

## 完了

- [x] mcp-relay 全 MCP 集約ハブの設計ノートを作成（`2026-12-06-mcp-relay-hub-design.md`、4 要件 + R4 指摘 4 件） — 2026-12-06


- [x] Policy_discussion_casualconversation の最適化（ローカルパス 24 件、外部リンク 10 件、okf-validate 拡張、todo.md 215 件をアーカイブ） — 2026-12-05
- [x] GitHub アカウント Seduce0068 の最適化（Description 7 件、Topics 15 件、CI 4 リポジトリ、プロフィール作成） — 2026-12-05
- [x] ~/.agents/AGENTS.md に memory MCP の参照起点を追記 — 2026-12-05
- [x] ハーネス最小行動回帰テスト（5 ケース）の定義書を作成 — 2026-12-05
- [x] gpui-task-manager と openIllustration の履歴から大容量を削除（104MB→24MB、703MB→6.6MB） — 2026-12-05
- [x] openclaw-workspace にシークレットスキャン CI を追加 — 2026-12-05


- [x] 完了したタスク例
- [x] DSH をメインにし、AMD / Logfare を登録する
  - 2026-12-05: `~/.dsh/.credentials.yaml` の `refs` に `RADEON_API_KEY` /
    `LOGFARE_API_KEY` を保存。headless 用に `~/.dsh/patches/model-amd.yml` と
    `model-logfare.yml` を追加し、`dsh-task.sh` の `DSH_PATCH` で切り替える。
  - 実測: AMD 19〜90 秒、Logfare 2 分 12 秒。Logfare はツール非対応のことがある。
  - 主作業場を Policy リポジトリにし、引き継ぎプロンプトを
    `~/.agents/profile/handover/2026-12-05/dsh-main-handoff.md` に置いた。
- [x] サブエージェントの一部を DSH headless へ投げられるようにする
  - 2026-12-05: `dsh-task.sh` に `DSH_PROFILE` / `DSH_JSON` / `DSH_TIMEOUT` を追加。
    headless は 10〜12 秒で応答（`opencode-go/deepseek-v4.1-flash`、Go 枠）。
  - `trial` は 120 秒応答なし、`agentrouter` は headless アプリではない。
    headless の agent preset は未活性なので、レビューは opencode の無料ワーカーへ。
  - 使い分け: DSH のセッション・スキル・権限が要るときだけ。量産は無料ワーカー。
- [x] lint/CI gate を他リポジトリへ展開する
  - 2026-12-05: `scripts/repo-gate-audit.sh` で 31 リポジトリを棚卸し。
    コード系は `Seduce0068/workflows` の再利用ゲートに集約済み。文書ゲートの穴は
    Policy だけで、`.github/workflows/docs.yml` を追加（markdownlint・OKF・索引 check）。
    監査結果: `document/deepseek-harness/default-workspace/docs/lint-ci-gate-audit-2026-12-05.md`。
- [x] Jev を採点ステップに組み込む PoC を作る
  - 2026-12-05: `scripts/jev-score.py` を追加。`keep` / `kind` / `expand` / `quality` を
    TSV/JSON で返し、内容ハッシュでキャッシュする。Policy の notes 14 本を採点し、
    合計 `list_cost=0.002090`。既定 UA は WAF 1010 のため `opencode/1.0` を明示。
    記録: `docs/jev-scoring-poc-2026-12-05.md`。
- [x] Gemini 系のプロンプトプロキシを整備する
  - 2026-12-05: `scripts/gemini-proxy.py` を追加。`api` / `antigravity` / `colab` /
    `app` の 4 経路を判定し、人手が要るものは `~/.local/share/gemini-proxy/` に
    バッチ化する。`--profile` は review / research / writing / plan / extract。
  - 実測: API `gemini-3.6-flash` 2.69 秒、Antigravity `hydrogen-low` 34.2 秒
    （入力 22k トークン）。`gemini-4-hydrogen` と `3.8-flash` は 503 のことがある。
  - 記録: `docs/gemini-prompt-proxy-2026-12-05.md`。
- [x] Gemini 系の規約とクォータ境界を再確認する
  - 2026-12-05: Gemini アプリ / Antigravity の Gemini 枠・Claude 枠 / Gemini API は別枠。
    Antigravity の OAuth トークンを外部ツールへ持ち出すのは禁止、CLI headless や
    サブエージェントとしての呼び出しは許可。Policy に
    `notes/2026-12-05-gemini-quota-boundaries.md` を追加。

## メモ

- 補足事項や気づきをここに書く。
- 2026-12-04: 全個人リポジトリ監査の残り 23 項目は
  `/home/<user>/document/deepseek-harness/default-workspace/todo.md` に証跡付きで保管。
  第 5 波まで完了し、承認待ち・ユーザー操作待ち・大規模設計に分類済み。
- 2026-12-04: X 投稿レビューで得た実行可能項目（fnox、Gemini Notebook MCP、
  Muse 状態ファイル、動画ワークフロー）は上の「未着手」に追加した。
- 2026-12-01: opencode-go の `hungerg-free` が廃止（410）し、無料代替に選んだ
  `hy4-flash-free` も Go プラン非収録（400）だった。Go の収録モデルは
  `GET https://opencode.ai/inference/go/openai/v1/models` が正本
  （2026-12-01 の chat は deepseek-v4.1-flash / beam-free / iceman-contributor-free /
  step-5 / hy4-flash の5件）。DSH の既定は `deepseek-v4.1-flash` に変更し、
  両ホームのモデル表から廃止 ID を除去した。台帳は
  `~/.agents/references/model-registry/` を更新。
- 2026-11-18: Windows 削除手順のクロスレビューを実施（セキュリティ / アーキテクチャ /
  運用の3視点、全員がマージブロック判定）。詳細は
  [review-report-windows-removal.md](review-report-windows-removal.md) を参照。
  削除は未実行。
