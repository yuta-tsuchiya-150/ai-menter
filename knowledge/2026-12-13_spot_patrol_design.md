# 観光・店舗スポットDB 週次自動巡回＆自動修正バッチ 設計書

- **作成日:** 2026-12-13
- **ステータス:** 本番稼働中（2026-12-13 `--dry-run` / 本番5件テスト・`crontab` 毎週日曜 03:00 JST 登録まで完了）
- **稼働予定環境:** ConoHa VPS（`160.251.210.49` / Python 3 + `venv` + `cron`）
- **配置ディレクトリ:** `spot_patrol/`（`ai-menter` リポジトリ直下）
- **通知先:** `t1738315@gmail.com`（Gmail SMTP + 任意で統制ダッシュボード `https://ojuken-navi.com/agents/` 連携）

---

## 1. ディレクトリ構成案

```text
ai-menter/
├── .gitignore                          # 秘密情報（.env / credentials / targets.json / logs）を除外
├── knowledge/
│   └── 2026-12-13_spot_patrol_design.md # 本設計書
└── spot_patrol/
    ├── README.md                       # セットアップ・手動実行・cron登録手順
    ├── requirements.txt                # Python依存ライブラリ
    ├── .env.example                    # 環境変数テンプレート（Git管理対象）
    ├── .env                            # 実認証情報（Git管理外・VPS上のみ配置）
    ├── targets.example.json            # 監視対象スプレッドシート設定テンプレート（Git管理対象）
    ├── targets.json                    # 実スプレッドシートID設定（Git管理外・VPS上のみ配置）
    ├── credentials/                    # GoogleサービスアカウントJSON格納（Git管理外）
    │   └── .gitkeep
    ├── logs/                           # 日付別・ローテーション実行ログ（Git管理外）
    │   └── .gitkeep
    ├── main.py                         # CLIエントリポイント（--dry-run / --limit N / --target / --test-mail）
    ├── config.py                       # .env & targets.json ローダー・バリデーション
    ├── sheets_client.py                # Google Sheets API 読み書き・補助列自動追加・バッチ更新
    ├── places_client.py                # Google Places API (New) Text Search (IDs Only) & Place Details + レート制御/リトライ
    ├── web_gemini_checker.py           # 公式サイトHTML取得＋Gemini構造化抽出（入館料・価格帯・曖昧情報の補完判定）
    ├── diff_engine.py                  # 信頼度ベース差分判定（自動修正 vs 閉業マーク vs 要手動確認）
    ├── notifier.py                     # Gmail SMTP レポート送信（HTML＋テキスト）＆ 統制ダッシュボードWebhook通知
    └── deploy/
        ├── setup_vps.sh                # VPS用 venv作成・依存導入スクリプト
        └── cron_example.txt            # 毎週日曜 03:00 JST 実行用 crontab 定義例
```

---

## 2. 使用ライブラリ（`requirements.txt`）

| ライブラリ | 用途 |
| :--- | :--- |
| `google-api-python-client` / `google-auth` | Google Sheets API v4 の公式クライアント＆サービスアカウント認証 |
| `requests` | Google Places API (New) REST 呼び出し・公式サイトHTTP取得・統制ダッシュボード通知 |
| `beautifulsoup4` | 公式サイトHTMLから本文テキストのみ抽出（入館料・価格帯・お知らせ確認用） |
| `python-dotenv` | `.env` ファイル読み込み |
| `tenacity` | APIレート制限（429）・一時ネットワーク障害時の指数バックオフ自動リトライ |

※ Gemini API は軽量・依存最小化のため `requests` 経由で REST API を直接呼び出し、Gmail SMTP およびログローテーション（`logging.handlers.TimedRotatingFileHandler`）は Python 標準ライブラリ（`smtplib`, `email`, `logging`）を使用します。

---

## 3. 使用するAPIと想定月額コスト

### 3.1 コスト最小化設計（Places API (New) FieldMask 最適化）
1. **初回のみ `Place ID` 解決**: `Text Search (IDs Only)`（`X-Goog-FieldMask: places.id`）を使用 → **Essentials 無料枠（月10,000回）** で実行し、取得した `Place ID` をシートの補助列にキャッシュ。2回目以降は Text Search 呼び出し **0回**。
2. **定期詳細取得**: キャッシュ済み `Place ID` に対し `Place Details`（`businessStatus`, `formattedAddress`, `regularOpeningHours`, `nationalPhoneNumber`, `websiteUri`, `googleMapsUri`, `priceLevel`）を 1リクエストで一括取得 → **Enterprise 無料枠（月1,000回）**。
3. **公式サイト＋Gemini 補完（任意ON/OFF可）**: Places API で取れる営業時間・電話番号・住所・閉業は公式構造化データを最優先し、入館料・価格帯など Places API で不足する項目のみ `websiteUri` を取得して Gemini（`gemini-2.5-flash-lite` 等）で低コスト判定（確信度が低いものは自動上書きせず「要手動確認」へ分類）。

### 3.2 想定月額コスト試算（週1回＝月4回巡回）

| 利用API | 無料枠（月間） | 超過単価（目安） | 100スポット/月4回 (400回) | 250スポット/月4回 (1,000回) | 500スポット/月4回 (2,000回) |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **Google Sheets API** | 無料（クォータ内） | 無料 | $0 | $0 | $0 |
| **Places Text Search (IDs Only)** | 10,000回/月 (Essentials) | 約 $5 / 1,000回 | $0 | $0 | $0 |
| **Places Place Details (Enterprise)** | 1,000回/月 (Enterprise) | 約 $20〜35 / 1,000回 | **$0** | **$0** | **約 $20〜35** |
| **Gemini API（価格・補完用）** | 無料枠あり（Flash系） | 極小（数円〜数十円/月） | $0〜数円 | $0〜数十円 | 数十円〜数百円 |
| **Gmail SMTP** | 無料（1日500通迄） | 無料 | $0 | $0 | $0 |
| **合計想定月額** | — | — | **$0（無料枠内）** | **$0（無料枠内）** | **約 $20〜35/月** |

※ もし将来スポット数が 250件を超えて無料枠（1,000回/月）内に収めたい場合は、「営業ステータス・住所のみ Pro 枠（5,000回/月無料）で毎週チェックし、営業時間・電話番号の Enterprise 枠チェックは隔週（月2回）にする」といった省コストモードへの拡張も容易です。

---

## 4. 補助列と誤更新防止ルール

### 4.1 既存列（A〜J列）＋自動追加する補助列（K〜O列）
- **既存列（1行目ヘッダー）:** `エリア詳細` / `店舗・スポット名` / `種別` / `ジャンル` / `住所` / `アクセス情報` / `営業時間` / `定休日` / `連絡先` / `特色・おすすめ内容`
- **自動追加する補助列（存在しない場合のみ右端に自動追加）:**
  1. `Place ID`（初回取得後にキャッシュし2回目以降の検索コストを削減）
  2. `営業ステータス`（`営業中` / `一時休業（要確認）` / `閉業（要確認）` / `要手動確認`）
  3. `最終確認日`（`YYYY-MM-DD HH:MM` JST）
  4. `確認ソースURL`（Googleマップ公式URL・公式サイトURL）
  5. `更新メモ`（`[2026-12-13] 営業時間: 旧値 → 新値` のように変更履歴を追記）

### 4.2 信頼度ベースの自動修正ルール（ハルシネーション対策）
- **高信頼（自動修正OK）**: Google Places API の `Place ID` 一致＋店舗名/住所の類似確認が取れたデータからの「電話番号」「住所」「営業時間」「定休日」の明確な変更。
- **閉業・休業検知**: `CLOSED_PERMANENTLY` → 行は絶対に削除せず `営業ステータス` に `閉業（要確認）` を記録＋メール通知。`CLOSED_TEMPORARILY` → `一時休業（要確認）` を記録＋メール通知。
- **低信頼・曖昧情報（自動修正しない）**: 複数候補がヒットして一致確信度が低い、入館料・価格帯の変更をWebテキストから推定したが表記揺れがある、Places API が取得不能 → セルは上書きせず「要手動確認」としてメール通知のみ。

---

## 5. ユーザー側で用意いただく認証情報一覧

1. **Google Cloud プロジェクト ＆ サービスアカウント JSON 鍵**
   - 対象プロジェクトで **Google Sheets API** を有効化
   - サービスアカウントを作成し、JSONキーをダウンロード（VPS上の `spot_patrol/credentials/service_account.json` へ配置）
   - 対象スプレッドシート（`観光_北海道` など）の「共有」設定で、そのサービスアカウントのメールアドレス（`xxx@xxx.iam.gserviceaccount.com`）を **「編集者」** として追加
2. **Google Places API (New) の APIキー**
   - 同じ Google Cloud プロジェクトで **Places API (New)** を有効化し、APIキーを発行（念のため「APIの制限」で Places API (New) のみに制限＋予算アラート設定を推奨）
3. **対象スプレッドシートの ID**
   - `観光_北海道` のURL（`https://docs.google.com/spreadsheets/d/【ここがID】/edit`）の ID 部分
4. **Gmail アプリパスワード（`t1738315@gmail.com`）**
   - ※ すでにカスタムツアーフォームや VPS 監視で発行済みの 16文字アプリパスワードをそのまま流用可能
5. **Gemini API キー（任意：入館料・価格帯のWeb補完チェックを使う場合）**
   - ※ VPS上の既存プロジェクト `.env` に設定済みのものを流用可能（未設定でも Places API のみの高信頼チェックが安全に動作）

---

## 6. 本番検証・トラブルシューティング知見（2026-12-13）

- **VPS 既存 `.env` からの認証情報自動流用**: `spot_patrol/config.py` に `_parse_env_file_safely()` と優先順位マージを実装し、VPS 上の `agent_dashboard/.env`（`GMAIL_APP_PASSWORD`）および `Data_search_engine` / `fx_support_app` の `.env`（`GEMINI_API_KEY`）を警告なしで自動流用可能にした。
- **Gemini モデル 404 回避**: `gemini-2.5-flash-lite` がエンドポイントで 404 を返すため、`spot_patrol/web_gemini_checker.py` で `gemini-flash-lite-latest` → `gemini-flash-latest` → `gemini-2.5-flash` の自動フォールバック＋成功モデルキャッシュを実装し解消。
- **本番稼働確認済み**: ConoHa VPS（`/root/ai-menter/spot_patrol`）にて `--dry-run --limit 5`、本番 `--limit 5`（補助5列追加・`Place ID` キャッシュ・Gmail レポート送信・統制ダッシュボード反映）、および `crontab`（`CRON_TZ=Asia/Tokyo` / `0 3 * * 0`）登録まで完了。
- **今後のシート追加手順**: コード修正不要。VPS の `/root/ai-menter/spot_patrol/targets.json` にスプレッドシート名と ID を追記し、対象シートへ `tour-sheet-bot@tour-db-checker.iam.gserviceaccount.com` を「編集者」共有するだけで次週から自動巡回対象になる。
