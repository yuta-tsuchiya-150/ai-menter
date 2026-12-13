# AIエージェント・自動化システム統合台帳 (Agent Registry)

- **作成・更新日**: 2026-12-13
- **対象リポジトリ**: `ai-menter`（および `AGENTS.md` / `knowledge/` で連携管理している関連リポジトリ・インフラ一式）
- **スキャン対象**: `AGENTS.md`, `main.py`, `scripts/*`, `skills/*`, `pdf_template/*`, `deploy_conoha.*`, `sync_*.*`, `tours-portal/*`, `knowledge/*`
- **目的**: ローカルPC・ConoHa VPS・ConoHa WING 等に分散しているエージェント、常駐アプリ、自動巡回スクリプト、および構想中エージェントの稼働状況と役割を一元管理するための台帳。

---

## 1. ステータス別サマリー

| 状態 | 件数 | 主な対象 |
| :--- | :---: | :--- |
| **稼働中** | 8 | AI統括エージェント（フェーズ1）、AIエージェント統制ダッシュボード、観光スポットDB週次自動巡回エージェント（`spot_patrol`）、DataSearchHub、fx_support_app、初心者マニュアル整合性監査、Antigravity開発・運用エージェント、カスタムツアーPDF自動生成 |
| **停止中** | 4 | AI速報エージェント（`main.py` モック）、Reddit収集スクリプト（モック）、旧WING版DataSearchHub、旧Render検証環境 |
| **構想中** | 5 | 小学校受験AIメンター、願書AI生成＆添削、父親模擬面接シミュレーター、声かけ変換＆併願シミュレーター、Reddit自動巡回バッチ本稼働 |

---

## 2. エージェント・自動化システム一覧台帳

### 2-1. 稼働中（Active）

| エージェント名 | 担当領域 | 稼働場所 | 実行タイミング | 出力先 | 状態 | 根拠・参照ファイル |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **DataSearchHub**<br>（お受験・学校情報検索アプリ） | 小学校受験・学校情報の検索、データベース参照・Webアプリ提供（FastAPI / Uvicorn） | **VPS**<br>（ConoHa VPS `160.251.210.49` / `/root/ojuken_project/Data_search_engine`、`Nginx` + `systemd: datasearchhub.service`） | 常時稼働（24時間365日・HTTPリクエスト応答） | Web UI / API<br>`http://160.251.210.49/` | **稼働中** | `AGENTS.md`, `knowledge/infrastructure_overview.md`, `knowledge/gemini_handover_infrastructure.md` |
| **fx_support_app**<br>（FXサポートアプリ） | FXトレード支援・分析バックエンド処理 | **VPS**<br>（ConoHa VPS `160.251.210.49` / `/root/fx_support_app`） | 常時稼働 / 定期実行（※VPS上の `systemd` / `crontab` 詳細は要実機確認） | FXサポートアプリ出力・通知先（※詳細は `fx_support_app` リポジトリ管理） | **稼働中** | `AGENTS.md`, `scripts/audit_manual_integrity.py`, `knowledge/infrastructure_overview.md` |
| **初心者マニュアル自動巡回・整合性監査エージェント**<br>（`audit_manual_integrity.py`） | `ai-starter-pack` 初心者マニュアル（`prep-*.php`, `step*.php`）の外部リンク・YouTube動画死活確認、および Render / Google AI Studio / GitHub 公式サイトとの Gemini AI 乖離監査 | **VPS**<br>（ConoHa VPS `160.251.210.49` の cron 実行基盤 / ソースは `ai-menter/scripts/audit_manual_integrity.py`） | 定期実行（VPS `cron` ※実行時刻はVPS側 `crontab -l` 確認要。手動実行時は `--test` / `--force-report` 対応） | 管理者宛て HTML/テキスト通知メール（ConoHa WING SMTP `mail1061.conoha.ne.jp:465` 経由 → `t1738315@gmail.com` ※ズレ検知時のみ自動通知） | **稼働中** | `scripts/audit_manual_integrity.py`, `knowledge/gemini_handover_infrastructure.md` |
| **AI統括エージェント（フェーズ1）**<br>（`supervisor_agent.py`） | 全エージェント稼働状況・エラー・`t1738315@gmail.com` 未確認メール・未承認アウトプットを横断集約し、Gemini AI（＋ルールベースフォールバック）で総合判定と「今日マスターが判断すべきこと」を毎朝ブリーフィング生成 | **VPS**<br>（ConoHa VPS `160.251.210.49` / `/root/ai-menter/agent_dashboard/supervisor_agent.py`、`systemd: agent-supervisor.timer`） | 定期実行（毎朝 07:30 JST）＋ ダッシュボード画面からオンデマンド即時実行 | 統制ダッシュボード（`#briefingSection` / SQLite）＋ 任意で管理者メール（`t1738315@gmail.com`） | **稼働中** | `agent_dashboard/supervisor_agent.py`, `agent_dashboard/deploy/agent-supervisor.timer`, `knowledge/20261202_agent_design.md` |
| **AIエージェント統制ダッシュボード**<br>（`agent_dashboard/app.py`） | 全エージェントの台帳（`agent_registry.md`）・VPSライブ稼働状況・実行ログ・最新アウトプットとマスターの「承認／保留／差し戻し」メモを一元可視化・管理 | **VPS**<br>（ConoHa VPS `160.251.210.49` / `/root/ai-menter/agent_dashboard`、`Nginx: /agents/` + `systemd: agent-dashboard.service`） | 常時稼働（24時間365日・画面アクセス／再スキャン／Webhook受信時更新） | Webダッシュボード<br>`http://160.251.210.49/agents/`（SQLite永続化） | **稼働中** | `agent_dashboard/app.py`, `agent_dashboard/deploy/install_on_vps.sh`, `knowledge/2026-12-02_agent_dashboard_design_and_deploy.md` |
| **Antigravity 開発・運用エージェント**<br>（＋同期・デプロイスクリプト群） | コード改修、調査・ナレッジの `knowledge/` 永続化、GitHub 5リポジトリ自動同期、ConoHa WING 静的サイトデプロイ補助 | **ローカル**<br>（Windows PC 2台 / VS Code + Antigravity ※AI推論のみGoogleサーバー通信） | オンデマンド（指示実行時 / PC切替時は `sync_push.bat`・`sync_pull.bat`、公開時は `deploy_conoha.bat`） | ローカルファイル、GitHub 5リポジトリ、`http://2026091711175w334chu.conohawing.com/tours/` 等 | **稼働中** | `AGENTS.md`, `sync_push.ps1`, `sync_pull.ps1`, `deploy_conoha.ps1` |
| **カスタムツアーPDF自動生成エージェント**<br>（`custom-tour-generator` + `generate_pdf.py`） | 顧客の6項目要望からA4印刷用構造化JSONを生成し、Jinja2 ＋ Playwright Chromium で高解像度ツアーガイドPDF（全スポット詳細＋快適ガイド）を生成 | **ローカル**<br>（Windows PC / `skills/custom-tour-generator/SKILL.md`, `pdf_template/generate_pdf.py`） | オンデマンド（スキル呼び出し / `generate_pdf.bat` または CLI 手動実行） | ローカルPDF（`pdf_template/output.pdf` 等）→ `deploy_conoha.bat` 経由で ConoHa WING（`.../tours/assets/pdf/`）へ公開 | **稼働中** | `skills/custom-tour-generator/SKILL.md`, `pdf_template/generate_pdf.py`, `knowledge/2026-11-16_custom_tour_generator_skill_implementation.md` |
| **観光スポットDB週次自動巡回エージェント**<br>（`spot_patrol/main.py`） | Googleスプレッドシート（`観光_北海道` ほか `targets.json` で拡張可能）の観光・店舗スポットを Places API (New) ＋ 公式サイト・Gemini補完で週次巡回し、閉業・営業時間変更等を自動修正＆メール通知 | **VPS**<br>（ConoHa VPS `/root/ai-menter/spot_patrol` / Python `.venv` + `cron`） | 週1回（毎週日曜 03:00 JST / `crontab` 稼働中・`--dry-run` / `--limit` 手動実行対応） | Googleスプレッドシート自動更新 ＋ Gmailレポート（`t1738315@gmail.com`）＋ 統制ダッシュボード（`/api/runs`） | **稼働中** | `spot_patrol/main.py`, `knowledge/2026-12-13_spot_patrol_design.md` |

> **補足（配信基盤・静的Webサイト）**: ConoHa WING（`http://2026091711175w334chu.conohawing.com/`）上では、コーポレートサイト（ルート）、`ai-starter-pack`（`/ai-starter-pack/`）、インバウンドツアー資料ポータル（`/tours/`、`trends.html`、PDF群）が静的公開中。自律エージェントではなく公開・配信先として位置付けられる。

---

### 2-2. 停止中（Stopped / Mock / Legacy）

| エージェント名 | 担当領域 | 稼働場所 | 実行タイミング | 出力先 | 状態 | 根拠・停止理由 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **AI速報・トレンド自律巡回エージェント**<br>（`ai-menter/main.py` モック） | 50代向け自律AI活用・トレンド速報の自動巡回およびWebカード表示（FastAPI HTMLモック） | **ローカル**<br>（`ai-menter/main.py` にモックコードのみ残存・サーバー未デプロイ） | なし（UI文言上は「毎朝 07:00 自動巡回・更新」と記載あるが未実装・非稼働） | FastAPI ローカルHTML（`/`） | **停止中** | `main.py`, `knowledge/gemini_handover_infrastructure.md`（マスター指示により定期稼働不要・停止扱い） |
| **Reddit インバウンド旅行トレンド収集スクリプト**<br>（`fetch_reddit_japan_travel.py` モック） | Reddit（`r/JapanTravel`）の地域別・期間別投稿取得および3分類感情分析（Positive / Regret / Frustrated） | **ローカル**<br>（`ai-menter/scripts/fetch_reddit_japan_travel.py`） | なし（定期実行未設定。現状はエンドポイントURL出力のみのモック実装） | 標準出力（※構想上は JSON / Markdown 出力 → `tours-portal/trends.html` 連携。現状 `trends.html` は静的データ表示） | **停止中** | `scripts/fetch_reddit_japan_travel.py`, `knowledge/2026-11-09_reddit_inbound_trends_feature.md` |
| **旧 ConoHa WING 版 DataSearchHub & cron 監視** | 移行前の小学校受験検索アプリ（FastAPI）および WING 側プロセス監視 cron | **VPS外（旧 ConoHa WING）** | なし（全プロセス・cron 停止済み） | なし（廃止） | **停止中** | `knowledge/infrastructure_overview.md`, `knowledge/gemini_handover_infrastructure.md`（2026-09-24 に ConoHa VPS へ完全移行済み） |
| **旧 Render 検証環境**<br>（`Data_search_engine` develop 環境） | 過去の開発・検証用クラウドPaaSホスティング | **VPS外（Render）** | なし（現在の `ai-menter` とは未接続・休止扱い） | 旧検証環境URL | **停止中** | `knowledge/infrastructure_overview.md`, `knowledge/gemini_handover_infrastructure.md` |

---

### 2-3. 構想中（Planned / Conceptual）

| エージェント名 | 担当領域 | 稼働場所（想定） | 実行タイミング（想定） | 出力先（想定） | 状態 | 根拠・進捗状況 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **小学校受験 AIメンター**<br>（統合オーケストレーション / Level 1 サブスク） | 保護者の悩み相談に対し、①共感・ペイン特定（`voc_knowledge.md`）→ ②客観ファクト逆質問 → ③戦略的処方箋提示（`strategy_knowledge.md`）の3ステップ循環で中立伴走 | **VPS**<br>（ConoHa VPS 常時稼働バックエンド想定） | 24時間365日 オンデマンド対話 ＋ 共働き向け週次最低限タスクのプッシュ配信 | WebチャットUI / LINE 通知 | **構想中** | `knowledge/README.md`, `knowledge/voc_knowledge.md`, `knowledge/strategy_knowledge.md`, `knowledge/business_model_and_product_ladder.md`（ナレッジ基盤整備済み・アプリ未実装） |
| **願書AI自動生成＆壁打ち添削エージェント**<br>（Level 2 高単価スポット） | 志望校の建学理念×家庭方針を「3部構成・時間軸モデル」で統合し、願書下書き生成・壁打ち添削を支援 | **VPS**<br>（ConoHa VPS 想定） | オンデマンド（主力需要期：8月〜10月 出願・直前期） | Webアプリ / 願書ドラフト文書 | **構想中** | `knowledge/business_model_and_product_ladder.md`, `knowledge/willingness_to_pay_voc.md`, `knowledge/strategy_knowledge.md` |
| **父親特化型 模擬面接AIシミュレーター**<br>（Level 2 高単価スポット） | 父親の「面接クラッシャー」回避に向けた、面接官心理シミュレーション・想定問答生成・AI採点 | **VPS**<br>（ConoHa VPS 想定） | オンデマンド（主力需要期：夏〜秋） | Webアプリ / 模擬面接スコア・改善フィードバック | **構想中** | `knowledge/business_model_and_product_ladder.md`, `knowledge/willingness_to_pay_voc.md` |
| **怒らない親の声かけ変換AI ＆ 年間受験ナビ群**<br>（Level 1〜2 機能群） | 家庭学習の怒声防止「声かけ変換bot」、共働き・属性別併願＆年間予算シミュレーター、夏期講習仕分け診断、補欠繰り上がり動向・嘆願状支援、全落ち後リカバリー設計 | **VPS**<br>（ConoHa VPS 想定） | オンデマンド / 12ヶ月カレンダー連動（新年度・春・夏・秋・冬の各節目） | Webアプリ / 診断シート・ロードマップレポート | **構想中** | `knowledge/business_model_and_product_ladder.md`, `knowledge/willingness_to_pay_voc.md` |
| **Reddit トレンド定期自動巡回・感情分析バッチ**<br>（`fetch_reddit_japan_travel.py` 本稼働化） | `r/JapanTravel` / `r/JapanTravelTips` の実データ自動取得 ＋ LLM感情スコアリングによるダッシュボード自動更新 | **VPS**<br>（ConoHa VPS `cron` 想定） | 定期バッチ（週次または月次） | JSON / Markdown → ConoHa WING `tours-portal/trends.html` へ自動反映 | **構想中** | `scripts/fetch_reddit_japan_travel.py`, `knowledge/2026-11-09_reddit_inbound_trends_feature.md` |

> **メモ**: `knowledge/20261202_agent_design.md` が空のドラフトファイルとして存在するため、今後のエージェント詳細設計（マルチエージェント連携・タスク分割等）の記載先として活用可能。

---

## 3. 稼働場所別アーキテクチャ俯瞰

```mermaid
flowchart LR
    subgraph Local["ローカルPC (Windows 2台 / VS Code + Antigravity)"]
        AG["Antigravity 開発・運用エージェント<br>(稼働中)"]
        PDF["カスタムツアーPDF自動生成<br>(稼働中 / オンデマンド)"]
        MOCK1["ai-menter/main.py<br>(停止中 / モック)"]
        MOCK2["fetch_reddit_japan_travel.py<br>(停止中 / モック)"]
    end

    subgraph GH["GitHub (中央同期リポジトリ)"]
        REPOS["ai-menter / Data_search_engine /<br>fx_support_app / corporate_site /<br>ai-starter-pack"]
    end

    subgraph VPS["ConoHa VPS (160.251.210.49)"]
        DSH["DataSearchHub<br>(稼働中 / systemd)"]
        FX["fx_support_app<br>(稼働中)"]
        AUDIT["audit_manual_integrity.py<br>(稼働中 / cron)"]
        PLAN["構想中: 小学校受験AIメンター群 /<br>Reddit定期巡回バッチ"]
    end

    subgraph WING["ConoHa WING (静的公開・SMTP)"]
        PORTAL["tours-portal / corporate_site /<br>ai-starter-pack (公開中)"]
        SMTP["SMTP (mail1061.conoha.ne.jp:465)"]
    end

    AG -->|git push / pull| REPOS
    PDF -->|deploy_conoha.bat| PORTAL
    AUDIT -->|ズレ検知メール通知| SMTP
```

---

## 4. 機械可読台帳（YAML 形式）

将来的なダッシュボード自動生成や別エージェントからの参照用に、同内容を構造化 YAML として併記する。

```yaml
registry_version: "1.0"
updated_at: "2026-12-13"
repository: "ai-menter"

agents:
  - id: "datasearchhub"
    name: "DataSearchHub（お受験・学校情報検索アプリ）"
    domain: "小学校受験・学校情報検索バックエンド（FastAPI / Uvicorn）"
    location: "VPS (ConoHa VPS 160.251.210.49:/root/ojuken_project/Data_search_engine)"
    schedule: "常時稼働（systemd: datasearchhub.service + Nginx）"
    output: "Web UI / API (http://160.251.210.49/)"
    status: "稼働中"

  - id: "fx-support-app"
    name: "fx_support_app（FXサポートアプリ）"
    domain: "FXトレード支援・バックエンド処理"
    location: "VPS (ConoHa VPS 160.251.210.49:/root/fx_support_app)"
    schedule: "常時稼働 / 定期実行（VPS実機でsystemd/cron詳細要確認）"
    output: "FXサポートアプリ出力・通知先"
    status: "稼働中"

  - id: "manual-integrity-auditor"
    name: "初心者マニュアル自動巡回・整合性監査エージェント (audit_manual_integrity.py)"
    domain: "初心者マニュアルのリンク・YouTube死活監視、公式サイトとのGemini AI乖離検知"
    location: "VPS (ConoHa VPS cron / ソース: ai-menter/scripts/audit_manual_integrity.py)"
    schedule: "定期実行（VPS cron ※時刻要確認 / 手動実行可）"
    output: "管理者宛てメール通知 (ConoHa WING SMTP -> t1738315@gmail.com)"
    status: "稼働中"

  - id: "supervisor-agent"
    name: "AI統括エージェント（フェーズ1 / supervisor_agent.py）"
    domain: "全エージェント稼働・未確認メール・承認待ちの横断集約と毎朝ブリーフィング自動生成"
    location: "VPS (ConoHa VPS 160.251.210.49:/root/ai-menter/agent_dashboard/supervisor_agent.py)"
    schedule: "毎朝 07:30 (JST / systemd: agent-supervisor.timer) ＋ オンデマンド実行"
    output: "統制ダッシュボード ブリーフィングパネル ＋ 管理者メール（任意）"
    status: "稼働中"

  - id: "agent-control-dashboard"
    name: "AIエージェント統制ダッシュボード (agent_dashboard)"
    domain: "全エージェント台帳・VPS稼働状態・実行ログ・アウトプット承認メモの一元管理Web UI"
    location: "VPS (ConoHa VPS 160.251.210.49:/root/ai-menter/agent_dashboard)"
    schedule: "常時稼働（systemd: agent-dashboard.service + Nginx /agents/）"
    output: "Webダッシュボード (http://160.251.210.49/agents/)"
    status: "稼働中"

  - id: "antigravity-dev-ops"
    name: "Antigravity 開発・運用エージェント"
    domain: "コード開発、knowledge/永続化、GitHub自動同期、ConoHa WINGデプロイ補助"
    location: "ローカル (Windows PC 2台 / VS Code + Antigravity)"
    schedule: "オンデマンド（sync_push.bat / sync_pull.bat / deploy_conoha.bat 含む）"
    output: "ローカルリポジトリ、GitHub 5リポジトリ、ConoHa WING本番サイト"
    status: "稼働中"

  - id: "custom-tour-pdf-generator"
    name: "カスタムツアーPDF自動生成エージェント (custom-tour-generator + generate_pdf.py)"
    domain: "インバウンド・国内カスタムツアーのJSON生成およびA4高解像度PDF生成"
    location: "ローカル (ai-menter/skills/custom-tour-generator & pdf_template/)"
    schedule: "オンデマンド（スキル実行 / CLI / generate_pdf.bat）"
    output: "ローカルPDF -> ConoHa WING (/tours/assets/pdf/)"
    status: "稼働中"

  - id: "spot-db-patrol"
    name: "観光スポットDB週次自動巡回エージェント (spot_patrol/main.py)"
    domain: "Googleスプレッドシート観光スポット（観光_北海道 等）の閉業・営業時間・住所・電話・料金変更をPlaces API＋Web補完で週次巡回・自動修正"
    location: "VPS (ConoHa VPS 160.251.210.49:/root/ai-menter/spot_patrol)"
    schedule: "毎週日曜 03:00 (JST / VPS cron 稼働中・--dry-run / --limit 対応)"
    output: "Googleスプレッドシート自動更新 ＋ Gmailレポート (t1738315@gmail.com) ＋ 統制ダッシュボード"
    status: "稼働中"

  - id: "ai-news-mock"
    name: "AI速報・トレンド自律巡回エージェント (ai-menter/main.py)"
    domain: "50代向けAIトレンド速報の自動巡回・Web表示（UIモック）"
    location: "ローカル (ai-menter/main.py)"
    schedule: "なし（画面記載は毎朝07:00だが未稼働）"
    output: "FastAPI ローカルHTML (/)"
    status: "停止中"

  - id: "reddit-travel-scraper-mock"
    name: "Reddit インバウンド旅行トレンド収集スクリプト (fetch_reddit_japan_travel.py)"
    domain: "r/JapanTravel 投稿取得・感情分析（モック）"
    location: "ローカル (ai-menter/scripts/fetch_reddit_japan_travel.py)"
    schedule: "なし（手動実行のみ・実API未接続）"
    output: "標準出力（構想上は JSON/Markdown -> trends.html）"
    status: "停止中"

  - id: "legacy-wing-datasearchhub"
    name: "旧 ConoHa WING 版 DataSearchHub & cron 監視"
    domain: "移行前の小学校受験検索アプリ"
    location: "ConoHa WING（旧環境）"
    schedule: "なし（2026-09-24 停止・VPSへ移行済み）"
    output: "なし（廃止）"
    status: "停止中"

  - id: "legacy-render-develop"
    name: "旧 Render 検証環境 (Data_search_engine develop)"
    domain: "旧検証・開発ホスティング環境"
    location: "Render"
    schedule: "なし（未接続・休止）"
    output: "旧検証URL"
    status: "停止中"

  - id: "ojuken-ai-mentor"
    name: "小学校受験 AIメンター（統合オーケストレーション）"
    domain: "VOC共感・客観逆質問・戦略処方箋の3ステップ伴走（月額サブスク基盤）"
    location: "VPS（想定）"
    schedule: "常時オンデマンド対話 ＋ 週次タスクプッシュ配信（想定）"
    output: "WebチャットUI / LINE（想定）"
    status: "構想中"

  - id: "gansho-ai-reviewer"
    name: "願書AI自動生成＆壁打ち添削エージェント"
    domain: "志望校理念×家庭方針の時間軸モデル願書生成・添削"
    location: "VPS（想定）"
    schedule: "オンデマンド（8〜10月需要集中）"
    output: "Webアプリ / 願書ドラフト文書（想定）"
    status: "構想中"

  - id: "father-interview-simulator"
    name: "父親特化型 模擬面接AIシミュレーター"
    domain: "父親向け面接官心理シミュレーション・想定問答＆AI採点"
    location: "VPS（想定）"
    schedule: "オンデマンド（夏〜秋需要集中）"
    output: "Webアプリ / 模擬面接フィードバック（想定）"
    status: "構想中"

  - id: "parent-coaching-and-simulators"
    name: "怒らない親の声かけ変換AI ＆ 年間受験ナビ群"
    domain: "家庭学習声かけ変換、共働き併願・予算試算、講習仕分け、補欠・全落ち対応"
    location: "VPS（想定）"
    schedule: "オンデマンド / 年間カレンダー連動（想定）"
    output: "Webアプリ / 診断レポート（想定）"
    status: "構想中"

  - id: "reddit-travel-cron-batch"
    name: "Reddit トレンド定期自動巡回・感情分析バッチ"
    domain: "r/JapanTravel 自動収集・LLM感情スコアリングによるポータル自動更新"
    location: "VPS（想定: ConoHa VPS cron）"
    schedule: "週次または月次定期実行（想定）"
    output: "JSON/Markdown -> ConoHa WING (tours-portal/trends.html)"
    status: "構想中"
```

---

## 5. 台帳メンテ用の次回確認チェックリスト（VPS実機確認推奨）

リポジトリ内のドキュメントおよびソースコードから一覧化したが、ConoHa VPS（`160.251.210.49` / SSHポート `2222`）上の実稼働設定と100%同期させるため、次回VPS接続時に以下を確認して本台帳の「実行タイミング」欄を更新することを推奨する。

- [ ] `crontab -l`：`audit_manual_integrity.py` や `fx_support_app` 関連の正確な cron スケジュール（曜日・時刻）およびログ出力先の確認
- [ ] `systemctl list-units --type=service --state=running`：`datasearchhub.service` 以外の常駐サービス（`fx_support_app` 用の systemd サービス名等）の確認
- [ ] VPS 上の `audit_manual_integrity.py` の配置パスおよび `--manuals-dir` の参照先確認
