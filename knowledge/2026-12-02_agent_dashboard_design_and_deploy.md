# 【設計・運用書】AIエージェント統制ダッシュボード（ConoHa VPS版）

- **作成日**: 2026-12-02
- **対象リポジトリ**: `ai-menter`（`agent_dashboard/` 配下）
- **配置サーバー**: ConoHa VPS（`160.251.210.49` / `/root/ai-menter/agent_dashboard`）
- **公開URL**: `http://160.251.210.49/agents/`（内部ポート: `127.0.0.1:8010`、`Nginx` リバースプロキシ ＋ `systemd: agent-dashboard.service`）

---

## 1. システム概要と機能一覧

`knowledge/agent_registry.md` の YAML 台帳と、ConoHa VPS 上の `systemd` / `crontab` / 実行ログ、および SQLite（`agent_dashboard/data/dashboard.db`）を統合し、ブラウザから AI エージェント全体を統制するための Web ダッシュボード。

### 画面に表示・操作できる情報
1. **KPI サマリーカード**: 稼働中 / 停止 / エラー / 未確認アウトプット件数（クリックで一覧フィルター連動）
2. **エージェント一覧・スケジュールテーブル**:
   - エージェント名・担当領域・稼働ステータス（稼働中 / 停止 / エラー / 構想中）
   - 稼働場所（VPS / ローカル / ConoHa WING / Render）
   - **最終実行日時** および **次回予定**（VPS 上の `cron` 式を `croniter` で解釈し次回 JST 時刻を自動計算）
   - ブラウザ上からステータス・最終実行日時・次回予定の手動上書きおよび実行ログ記録が可能
3. **最新アウトプット一覧 ＆ マスター判断ボード**:
   - 各エージェントが作成したアウトプットのタイトル・要約・リンクURLをカード一覧表示
   - ワンクリックで **「承認」「保留」「差し戻し」「未確認」** を切り替え、**マスターメモ** を SQLite に即永続化
4. **直近の実行ログタイムライン**:
   - 成功／エラー／実行中の実行履歴を時系列で一覧表示

---

## 2. ディレクトリ・ファイル構成

```text
ai-menter/
├── agent_dashboard/
│   ├── app.py                              # FastAPI アプリ本体（API + 静的UI + 任意Basic認証）
│   ├── collectors.py                       # agent_registry.md YAMLパーサー + VPS systemd/cron/ログ収集
│   ├── storage.py                          # SQLite ストレージ層（agent_runtime / run_logs / outputs）
│   ├── requirements.txt                    # Python依存パッケージ
│   ├── .env.example                        # Basic認証等の環境変数テンプレート
│   ├── static/
│   │   ├── index.html                      # レスポンシブUI（ネイティブ <dialog>・table-wrapper採用）
│   │   ├── styles.css                      # @container レスポンシブテーブル・ステータスバッジスタイル
│   │   └── app.js                          # 相対パスAPI連携・フィルター・承認メモ保存ロジック
│   └── deploy/
│       ├── agent-dashboard.service         # systemd 常駐ユニット定義
│       ├── nginx_agents_location.conf      # Nginx /agents/ リバースプロキシ設定スニペット
│       └── install_on_vps.sh               # ConoHa VPS ワンコマンド自動セットアップスクリプト
├── scripts/
│   └── report_agent_run.py                 # 各cron/エージェントから実行結果＆アウトプットをPOSTする軽量ヘルパー
├── deploy_vps_dashboard.ps1                # ローカルPCからVPSへSSHデプロイするPowerShellスクリプト
└── deploy_vps_dashboard.bat                # ダブルクリック起動用ラッパー
```

---

## 3. ConoHa VPS デプロイ手順

### 方法A：ローカルPCからワンクリック実行（推奨）
1. `ai-menter` リポジトリが GitHub（`main`）へ最新プッシュ済みであることを確認。
2. ローカルの `deploy_vps_dashboard.bat` をダブルクリック（または PowerShell で `.\deploy_vps_dashboard.ps1` を実行）。
3. SSH パスワード入力を求められたら ConoHa VPS（`root@160.251.210.49` / ポート `2222`）のパスワードを入力。
4. 自動で `git clone/pull` → `.venv` 作成 → `systemd` 起動 → `Nginx` `/agents/` 組み込み＆リロード → 死活確認まで完了。

### 方法B：ConoHa VPS に SSH ログインして直接実行
```bash
ssh -p 2222 root@160.251.210.49
# VPS 側で以下を1回実行
if [ -d /root/ai-menter/.git ]; then git -C /root/ai-menter pull --ff-only origin main; else git clone https://github.com/yuta-tsuchiya-150/ai-menter.git /root/ai-menter; fi
sed -i 's/\r$//' /root/ai-menter/agent_dashboard/deploy/install_on_vps.sh
bash /root/ai-menter/agent_dashboard/deploy/install_on_vps.sh
```

### セキュリティ設定（Basic 認証を有効にする場合）
ConoHa VPS はパブリックIP公開のため、運用開始時に Basic 認証の設定を推奨する。
```bash
cp /root/ai-menter/agent_dashboard/.env.example /root/ai-menter/agent_dashboard/.env
# DASHBOARD_USER / DASHBOARD_PASSWORD を任意の強固な値に書き換える
nano /root/ai-menter/agent_dashboard/.env
systemctl restart agent-dashboard.service
```

---

## 4. 各エージェント（cron等）からの自動ログ・アウトプット連携方法

VPS 上の任意のスクリプトや cron 実行末尾に `scripts/report_agent_run.py` を1行追加するだけで、最終実行日時・エラー検知・最新アウトプットがダッシュボードへ自動反映される。

```bash
python3 /root/ai-menter/scripts/report_agent_run.py \
  --agent-id manual-integrity-auditor \
  --status success \
  --summary "外部リンク28件・公式3サービス照合完了（ズレ0件）" \
  --next-run "翌朝 07:00 (JST)" \
  --output-title "初心者マニュアル定期監査レポート" \
  --output-summary "全リンク正常、公式サイトとの重大乖離なし"
```
