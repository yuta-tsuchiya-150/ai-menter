# AI統括エージェント・マルチエージェント運用アーキテクチャ設計書

- **作成日**: 2026-12-02
- **対象リポジトリ**: `ai-menter`
- **関連台帳**: [agent_registry.md](agent_registry.md)
- **関連運用書**: [2026-12-02_agent_dashboard_design_and_deploy.md](2026-12-02_agent_dashboard_design_and_deploy.md)

---

## 1. 全体像（司令塔と現場エージェントの階層構造）

複数プロジェクト（お受験アプリ、FX、教材監査、インバウンドツアー、コーポレートサイト）に分散した個別エージェントを、**1体の統括エージェント（Supervisor Agent）**と**統制ダッシュボード（SQLite + Web UI）**で束ねる構成を採用する。

```mermaid
flowchart TD
    Master["マスター（最終意思決定）"]
    Dash["統制ダッシュボード<br>http://160.251.210.49/agents/"]
    Sup["AI統括エージェント<br>(supervisor_agent.py / 毎朝07:30 JST)"]
    DB[("SQLite<br>dashboard.db")]
    Mail["Gmail監視<br>(t1738315@gmail.com)"]

    subgraph Field["個別エージェント・稼働アプリ"]
        A1["DataSearchHub (VPS)"]
        A2["fx_support_app (VPS)"]
        A3["audit_manual_integrity.py (VPS)"]
        A4["custom-tour-generator (Local)"]
    end

    Master <--> Dash
    Dash <--> DB
    Sup <--> DB
    Sup --> Mail
    Sup -->|横断監視・状態集約| Field
    Sup -->|朝ブリーフィング配信| Master
```

---

## 2. 段階的ロールアウト設計（フェーズ1〜3）

### フェーズ1：毎朝の統合ブリーフィング統括【実装済み・運用開始】
- **実体**: `agent_dashboard/supervisor_agent.py`
- **実行基盤**: ConoHa VPS `systemd` タイマー（`agent-supervisor.timer` / **毎朝 07:30 JST** 自動実行）＋ ダッシュボード画面からの即時実行（`POST /api/supervisor/run`）
- **実行フロー**:
  1. `t1738315@gmail.com` の最新メールを IMAP 同期（`GMAIL_APP_PASSWORD` 設定時）
  2. `knowledge/agent_registry.md` ＋ VPS `systemd` / `crontab` ライブ状態 ＋ SQLite（実行ログ・未確認メール・未確認/差し戻しアウトプット）を横断収集
  3. **Gemini AI**（`GEMINI_API_KEY` 未設定・上限時はルールベース自動フォールバック）により以下を生成：
     - 総合健康判定（`正常` / `要注意` / `要即時対応`）
     - 全体サマリー（3〜4行）
     - **今日マスターが判断・確認すべきこと（優先度順・推奨アクション付き）**
  4. SQLite（`briefings` / `run_logs`）へ永続化し、ダッシュボード最上位へ表示（`SUPERVISOR_SEND_EMAIL=true` 時は ConoHa WING SMTP 経由で `t1738315@gmail.com` へ HTML 日報メールも送信）

### フェーズ2：異常検知・一次トリアージ自動化（次期計画）
- `systemd` 停止・ログエラー・緊急問い合わせメールを検知した瞬間に、統括エージェントが原因仮説・修正案・返信下書きを自動生成してアウトプット承認ボードへ起票。

### フェーズ3：マスターの「承認／差し戻し」連動タスク振り分け（将来計画）
- ダッシュボード上でマスターが「差し戻し＋メモ」を保存すると、統括エージェントがメモ内容を解釈し、対象エージェントのタスクキューへ再実行指示を自動配信。

---

## 3. 運用・保守コマンド（ConoHa VPS）

```bash
# タイマー稼働状況と次回実行時刻の確認
systemctl list-timers agent-supervisor.timer

# 直近の実行ログ確認
journalctl -u agent-supervisor.service -n 50 --no-pager

# 手動即時テスト（ダッシュボード保存のみ）
/root/ai-menter/agent_dashboard/.venv/bin/python /root/ai-menter/agent_dashboard/supervisor_agent.py --no-email

# 手動即時テスト（メール送信あり）
/root/ai-menter/agent_dashboard/.venv/bin/python /root/ai-menter/agent_dashboard/supervisor_agent.py --send-email
```
