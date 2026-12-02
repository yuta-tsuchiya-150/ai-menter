# 【AI引き継ぎ書】開発環境・インフラ構成・運用ルール一覧

> **用途**: 別のGemini（Web版Gemini、別チャット、別PCのAntigravity等）へ現在の開発環境・サーバー構成・運用ルールを正確に引き継ぐためのブリーフィング資料です。このままコピー＆ペーストしてプロンプトの冒頭に渡して使用してください。  
> **最終更新日**: 2026-12-02（※パスワード・APIキー等の機密情報は含まれていません）

---

## 1. コミュニケーション・開発の基本ルール
- **呼び方・言語**: ユーザーのことは「**マスター**」と呼び、回答はすべて**日本語**で行うこと。
- **複数PC開発体制**: 自宅の2台のWindows PCからVS Codeでシームレスに開発している。
- **GitHub自動同期（必須）**: ファイルを改修・追加・更新したら、必ず該当するGitHubリポジトリへ `git add` / `git commit` / `git push` を実施すること。
- **ナレッジ永続化（必須）**: 分析結果・設計メモ・調査記録はチャット画面に出すだけでなく、必ず各リポジトリの `knowledge/` フォルダ配下にMarkdownファイルとして保存し、GitHubへプッシュすること。

---

## 2. インフラ全体像（5つの環境の役割分担）

| 環境 / サービス | 役割・位置づけ | 特徴・使い分け方針 |
| :--- | :--- | :--- |
| **① ローカルPC（Windows 2台）** | 開発作業場・AI実行・PDF生成 | VS Code / Antigravity が動作している実体環境。コーディング、PlaywrightによるPDF生成、Git同期、デプロイ操作を行う。 |
| **② GitHub** | ソースコード＆ナレッジの中央倉庫 | 2台のPC間での同期およびサーバーへのコード配布元。 |
| **③ ConoHa VPS** | **常時稼働アプリ・バッチの本番サーバー** | Python（FastAPI/Uvicorn）、データベース、cron自動巡回など、24時間サーバー上で動かし続けるバックエンドシステムを配置。 |
| **④ ConoHa WING** | **静的Webサイト・配布ポータルの公開サーバー** | HTML / CSS / JS / PHP / PDF などのWebサイト、LP、資料ダウンロードページを公開。 |
| **⑤ Render** | クラウドPaaS（旧検証・開発環境） | 過去に `Data_search_engine` の `develop` 環境として利用。現在の `ai-menter` プロジェクトとは未接続。 |

---

## 3. 各環境の詳細設定一覧

### ① ローカルPC（Windows）
- **OS / 実行環境**: Windows（ホスト名例: `DESKTOP-3RBIIRA`）
- **IDE / エージェント**: VS Code ＋ Antigravity（※Render上ではなくローカルPC上で動作し、AI推論のみGoogleサーバーと通信）
- **主要ローカル作業フォルダ**:
  - `c:\Users\yusuke_tsuchiya\ai-menter`（現在のメイン作業リポジトリ）
  - `D:\Program Files\Antigravity\outband_test_tool\Data search engine`（お受験アプリのローカル環境・Python仮想環境 `.venv` あり）
- **主要スクリプト（`ai-menter` 内）**:
  - PC切り替え同期: `sync_push.bat`（VS Codeでは `Ctrl+Shift+B`）/ `sync_pull.bat`
  - ConoHa WINGデプロイ: `deploy_conoha.bat`（内部で `deploy_conoha.ps1` を実行）
  - カスタムツアーPDF生成: `pdf_template/generate_pdf.py`（Jinja2 ＋ Playwright Chromium でA4縦PDFを自動生成）
- **Python実行環境（Jinja2 / Playwright / pypdf / Pillow 導入済み）**:
  - `D:\Program Files\Antigravity\outband_test_tool\Data search engine\.venv\Scripts\python.exe`

### ② GitHub（管理リポジトリ一覧）
- **ai-menter**: `https://github.com/yuta-tsuchiya-150/ai-menter.git`
  - 役割: インバウンドツアーポータル、Redditトレンド分析、カスタムツアーPDF自動生成テンプレート＆スキル（`SKILL.md`）、マニュアル監査スクリプト
- **Data_search_engine**: `https://github.com/yuta-tsuchiya-150/Data_search_engine.git`
  - 役割: お受験・学校情報検索アプリ（DataSearchHub / FastAPI）
- **fx_support_app**: `https://github.com/yuta-tsuchiya-150/fx_support_app.git`
  - 役割: FXサポートアプリ
- **corporate_site**: `https://github.com/yuta-tsuchiya-150/corporate_site.git`
  - 役割: コーポレートサイト
- **ai-starter-pack**: `https://github.com/yuta-tsuchiya-150/ai-starter-pack.git`
  - 役割: AIスターターパック教材サイト

### ③ ConoHa VPS（常時稼働バックエンド本番）
- **IPアドレス**: `160.251.210.49`
- **公開URL**: `http://160.251.210.49/`
- **SSH接続設定**:
  - ユーザー名: `root`
  - SSHポート: `2222`（※ローカル `~/.ssh/config` には `conoha-vps` 用の `22222` 記述も残っているが、現在応答するのは `2222`）
  - VS Code Remote-SSH用ファイル: `Desktop/ojuken_project.code-workspace`（`/root/ojuken_project` を開く設定）
- **サーバー内構成・稼働システム**:
  - **DataSearchHub**: `/root/ojuken_project/Data_search_engine`（`Nginx` ＋ `systemd: datasearchhub.service` で常時稼働中）
  - **FXサポートアプリ**: `/root/fx_support_app`
  - **定期巡回・監査バッチ**: `audit_manual_integrity.py` などのcron定期実行基盤

### ④ ConoHa WING（静的サイト・ポータル本番）
- **ドメイン**: `2026091711175w334chu.conohawing.com`
- **SSH / SCP接続設定**:
  - ホスト名: `www1211.conoha.ne.jp`
  - SSHポート: `8022`
  - ユーザー名: `c6891274`
  - 秘密鍵保存先（ローカル）: `~/.ssh/conoha_wing.pem`（元ファイル: `Downloads/key-2026-11-09-16-10.pem`）
- **公開ルートディレクトリ**:
  - `~/public_html/2026091711175w334chu.conohawing.com/`
- **公開中のサイト・URL**:
  - **コーポレートサイト（ルート）**: `http://2026091711175w334chu.conohawing.com/`
  - **AIスターターパック**: `http://2026091711175w334chu.conohawing.com/ai-starter-pack/`
  - **インバウンドツアー資料ポータル**: `http://2026091711175w334chu.conohawing.com/tours/`
    - 渋谷2Dayダウンロードページ: `.../tours/tours/shibuya-2day-ja.html`
    - Redditインバウンドトレンド分析: `.../tours/trends.html`
    - 配布PDF格納先: `.../tours/assets/pdf/`
- **デプロイ方法**:
  - 自動: ローカルの `deploy_conoha.bat` を実行（SCP転送＋`chmod 755`）
  - 手動: ConoHa WING管理画面「サイト管理 ＞ ファイルマネージャー」からドラッグ＆ドロップ

### ⑤ Render（クラウドPaaS）
- **現状の扱い**: 過去に `Data_search_engine` の検証環境（`develop` ブランチ等）として利用していた（デスクトップに `DataSearchHub_PushToRender.lnk` が存在）。
- **注意点**: 現在のメイン開発（`ai-menter` やインバウンドツアー事業）およびAntigravity自体はRender上にはない。

---

## 4. 引き継ぎ時の重要な注意事項（過去の経緯）
1. **DataSearchHub の移行済み事実**:
   - 以前はConoHa WING上でPython（FastAPI）を動かしていたが、**2026年9月24日にConoHa VPS（`160.251.210.49`）へ完全移行済み**。ConoHa WING側の旧FastAPIプロセス・cron監視はすべて停止済み。
2. **「AI速報・トレンド自律巡回エージェント」について**:
   - `ai-menter/main.py` にUIモックが存在するが、マスターの指示により定期稼働は不要・停止扱い。
3. **インバウンドツアーPDF自動生成の最新仕様（`ai-menter`）**:
   - `skills/custom-tour-generator/SKILL.md` のルールに従い、6項目（日程・属性・エリア・価格帯・特別要望・言語）からJSONを生成し、`pdf_template/template.html` ＋ `generate_pdf.py` でA4縦PDF（1ページ目: 概要＆タイムライン / 2ページ目〜: 1ページ2スポット詳細 / 最終ページ: エリア快適ガイド）を出力する仕組みが完成済み。
