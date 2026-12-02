# インフラ構成・サーバー使い分け整理メモ

**更新日**: 2026-12-02  
**目的**: 複数PC・複数プロジェクト間で、ローカル環境・GitHub・ConoHa VPS・ConoHa WING・Render の役割分担を明確に把握するための構成メモ。

---

## 1. 全体構成と役割分担

| 環境 / サービス | 主な役割・用途 | 稼働している主なプロジェクト |
| :--- | :--- | :--- |
| **ローカルPC（Windows / Antigravity）** | コード作成、AIエージェント（Antigravity）実行、PDF生成、Git操作 | `ai-menter` 等すべてのローカル開発 |
| **GitHub** | ソースコードおよび `knowledge/` ナレッジの中央同期リポジトリ（2台のPC間連携） | `ai-menter`, `Data_search_engine`, `corporate_site`, `ai-starter-pack`, `fx_support_app` |
| **ConoHa VPS** (`160.251.210.49`) | Python（FastAPI/Uvicorn）やDB、定期巡回バッチ（cron）など **24時間常時稼働させるバックエンドアプリ** の本番サーバー | ・`DataSearchHub` (`/root/ojuken_project/Data_search_engine`)<br>・`fx_support_app` (`/root/fx_support_app`)<br>・各種自動巡回・監査スクリプト |
| **ConoHa WING** (`2026091711175w334chu.conohawing.com`) | HTML/CSS/JS/PHP/PDF などの **静的Webサイト・ポータル・資料配布サイト** の公開サーバー | ・コーポレートサイト（ルート）<br>・`ai-starter-pack` (`/ai-starter-pack/`)<br>・インバウンドツアー資料ポータル (`/tours/`) |
| **Render** | クラウドPaaS（旧検証・開発環境として利用。現在の `ai-menter` とは未接続） | （旧 `Data_search_engine` の `develop` 環境等） |

---

## 2. ConoHa VPS の詳細構成

- **IPアドレス**: `160.251.210.49`
- **Webサーバー / アプリ管理**: `Nginx` ＋ `systemd`（`datasearchhub.service` 等）
- **VS Code Remote-SSH 接続**:
  - デスクトップの `ojuken_project.code-workspace` は `ssh-remote+conoha-vps` 経由で VPS 内の `/root/ojuken_project` を開く設定。
  - ローカル `~/.ssh/config` にはポート `2222`（Host `160.251.210.49`）とポート `22222`（Host `conoha-vps`）の定義が存在（2026-12-02時点でポート `2222` が応答）。
- **移行経緯**:
  - 2026-09-24 に `DataSearchHub`（お受験検索アプリ）の本番環境を ConoHa WING から ConoHa VPS へ完全移行し、WING 側の旧アプリは停止済み。

---

## 3. ConoHa WING との使い分け指針

- **ConoHa WING に置くもの**: 静的HTML、PDF配布ページ、LP、PHPサイトなど（軽量・手軽・SCPやファイルマネージャーで即反映）
- **ConoHa VPS に置くもの**: FastAPI/Pythonサーバー、SQLite/DB、Playwrightや定期スクレイピング/自動巡回エージェントなど（自由な常駐プロセス・cron運用）
