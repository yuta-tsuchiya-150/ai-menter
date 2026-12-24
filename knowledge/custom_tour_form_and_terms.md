# カスタムツアー作成リクエストフォーム 料金・割引コード・PDF最終ページ用素材・運用手順書

**最終更新日**: 2026-12-24（独自ドメイン `https://clearpathjp.com/tour/` へ移行＆旧URL 301リダイレクト完了）  
**公式公開URL**: **`https://clearpathjp.com/tour/`**（旧URL `https://2026091711175w334chu.conohawing.com/tours/custom-request/` は自動的に 301 転送）  
**対象ディレクトリ**: [`tours-portal/custom-request/`](../tours-portal/custom-request/)  
**自動デプロイ**: [`.github/workflows/deploy_clearpath.yml`](../.github/workflows/deploy_clearpath.yml)（`clearpath-site/` および `tours-portal/custom-request/` 変更時に `clearpathjp.com/tour/` へ自動同期＋`php -l` 構文チェック）  
**手動デプロイ**: [`deploy_clearpath.bat`](../deploy_clearpath.bat) / [`deploy_clearpath.ps1`](../deploy_clearpath.ps1)

---

## 1. 料金体系・フックツアー購入者割引・HTTPS専用運用

| 商品 / 区分 | 価格 (USD) | 内容・適用条件 |
| :--- | :---: | :--- |
| **フックツアー PDF（基本ガイド）** | **$5** | 渋谷基本ツアー等の既製ガイド。最終ページにカスタムツアー申込URL（HTTPS）と「合言葉（割引コード）」を記載。 |
| **カスタムツアー PDF（2日間工程・通常）** | **$35** | 2日間工程の基本料金（顧客ごとの要望・言語に合わせたオーダーメイドA4ガイドPDF）。 |
| **追加日程（3日目以降）** | **+$15 / 1日** | 2日間工程を超えた場合、1日追加ごとに $15 追加（例：3日間 $50 / 4日間 $65 / 5日間 $80）。 |
| **カスタムツアー PDF（割引コード適用）** | **$30**（2日間基本 / $5 OFF） | フックツアー最終ページの合言葉（初期設定: `SHIBUYA5`）を入力・一致で基本料金が $30 に割引（3日目以降は +$15/日）。 |

> **HTTPS 専用運用（HTTP 遮断・強制リダイレクト）**:  
> `tours-portal/.htaccess` および `tours-portal/custom-request/.htaccess` により、平文 `http://` アクセスはすべて **`https://`** へ 301 強制リダイレクトされ、HSTS ヘッダーも付与されます。公式URLは **`https://2026091711175w334chu.conohawing.com/tours/custom-request/`** のみをご案内します。

### 販売・決済の運用フロー
1. 申込者がカスタムツアー申込画面（`https://2026091711175w334chu.conohawing.com/tours/custom-request/`）から行程日数（2日間〜）・要望・（フック購入者は）割引コードを送信。
   - URL に `?code=SHIBUYA5` を付けて誘導すると、割引コード欄に自動入力されます。
   - 割引コードは PHP サーバー側（`hash_equals`）で安全に照合され、誤入力時はエラー表示でスペルミスを防止します。
2. 販売側（`t1738315@gmail.com`）に日数と計算済み金額（例：`[$30 USD / 2 Days / 割引: SHIBUYA5]` や `[$50 USD / 3 Days / 通常]`）の件名付きで通知メールが届きます。
   - 管理者メール下部には、そのまま顧客へ返信（Reply-To）できる **「受領連絡＋請求金額に応じた決済用URL送付」英文返信テンプレート** が自動生成されます。
3. 販売側が内容を確認し、受領連絡と一緒に該当金額の請求書・決済用URLを送付します。
   - （※ `.env` に `PAYMENT_URL_STANDARD` / `PAYMENT_URL_DISCOUNTED` を設定した場合は、2日間工程の申込直後の自動受領メールおよび完了画面にも該当金額の決済用URLを自動同梱できます。）
4. 入金確認後、カスタムツアーPDFを作成して納品します。

---

## 2. フックツアーPDF 最終ページ掲載用素材（そのままコピペ利用可能）

フックツアーPDF（$5）の最終ページにそのまま配置できる、**カスタムツアー申込画面のリンク・合言葉（`SHIBUYA5`）・$5割引（$35 → $30）案内** と **コンパクト版 Terms & Disclaimer** です。

> `pdf_template/template.html` にも `hook_upsell` 変数として同じデザインボックスを組み込み済みです。

### A. 英語の誘導コピー（CTAブロック・リンク＋合言葉入り）

```text
============================================================
WANT A CUSTOM JAPAN ITINERARY MADE JUST FOR YOU?
SPECIAL THANK-YOU OFFER FOR $5 GUIDE BUYERS: $30 (REGULAR $35)
============================================================

Loved this $5 guide, or traveling with specific dates, kids,
dietary needs, or hidden-gem goals?

Let us craft a tailor-made Japan Travel Guide PDF designed
around your pace, interests, and preferred language—complete
with crowd-avoidance timing, local insider tips, and backup
spots.

EXCLUSIVE $5 OFF — YOUR $5 GUIDE PAYS FOR ITSELF!
• Standard 2-Day Custom Tour PDF : $35 USD (+$15 per additional day)
• Your Special 2-Day Price       : $30 USD (Save $5! +$15 per additional day)
• Secret Discount Code           : SHIBUYA5

HOW IT WORKS:
1. Choose Your Trip Length & Enter Code "SHIBUYA5" (No charge today)
2. Receive Confirmation & Payment Link (Emailed within 24–48h)
3. Receive Your Custom PDF (Delivered in your chosen language)

>>> Request Your Custom Tour (2 Days $30 with code SHIBUYA5):
https://2026091711175w334chu.conohawing.com/tours/custom-request/
[ Scan QR Code on the right to open on your phone ]
```

### B. コンパクト版 契約事項・免責事項（Short Terms & Disclaimer）

```text
TERMS & DISCLAIMER (IMPORTANT)
• Service Scope (Not a Travel Agency): This service provides
  tailor-made digital travel itinerary & guide PDFs (informational
  content only). We do not book, arrange, or guarantee flights,
  hotels, restaurants, tours, or admission tickets.
• Pricing & Payment: A 2-day Custom Tour PDF is $35 USD ($30 USD
  with the valid discount code from our $5 guide), plus $15 USD
  for each additional day. Submitting a request does not charge
  you automatically. After receiving your request, we email a
  confirmation and secure payment URL. Guide creation starts only
  after payment is confirmed.
• Cancellations & Refunds: Because each guide is a custom digital
  product tailored to your trip, cancellations and refunds are
  generally not available once payment is completed and creation
  has begun.
• Accuracy of Information: Opening hours, prices, seasonal
  closures, and ticket rules may change without notice. Please
  confirm latest details via official websites before visiting.
• Privacy: Information submitted via our form is used solely to
  review your request, send your confirmation & payment link,
  communicate regarding your custom plan, and deliver your PDF.
```

---

## 3. 割引コード（合言葉）・決済用URL・メール設定箇所

設定は以下の **2通りの方法** でいつでも差し替え可能です（方法Aを推奨）。

### 方法A：ConoHa WING 上に `.env` ファイルを配置する（推奨・Git管理外）
`~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request/.env` に以下を設定：

```dotenv
ADMIN_EMAIL=t1738315@gmail.com
MAIL_FROM_ADDRESS=t1738315@gmail.com
MAIL_FROM_NAME=Japan Custom Tour Concierge
MAIL_REPLY_TO=t1738315@gmail.com

# 本番検証済み SMTP 設定（Google 正規 SMTP 経由で SPF/DKIM/DMARC すべて合格）
SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=t1738315@gmail.com
SMTP_PASSWORD=<16文字のGoogleアプリパスワード（スペースなし）>

HOOK_TOUR_PRICE_USD=5
STANDARD_PRICE_USD=35
DISCOUNTED_PRICE_USD=30

# フックツアー最終ページに載せる合言葉（カンマ区切りで複数可・大文字小文字不問）
DISCOUNT_CODES=SHIBUYA5

# 決済用URL（Stripe Payment Link 等）
# 空欄のまま = 販売側で確認後、管理者メール内の返信テンプレに決済URLを貼って送付
# URLを設定  = 申込直後の自動受領メールにも該当金額($35/$30)の決済URLを自動同梱
PAYMENT_URL_STANDARD=
PAYMENT_URL_DISCOUNTED=

# Google スプレッドシート連携（GAS ウェブアプリ Webhook）
# ConoHa WING 上の .env にのみ設定する（Git にはコミットしない）
GAS_WEBHOOK_URL=https://script.google.com/macros/s/<YOUR_DEPLOYMENT_ID>/exec
GAS_SECRET_TOKEN=<YOUR_SECRET_TOKEN>
```

※ `.htaccess` により `.env` および `data/` への外部アクセスは遮断されます。

### 方法B：`config.php` のデフォルト値を直接編集する
- ファイル: [`tours-portal/custom-request/config.php`](../tours-portal/custom-request/config.php)

---

## 4. デプロイ後の動作確認チェックリスト
1. **HTTP 閉鎖・HTTPS 強制確認**: `http://2026091711175w334chu.conohawing.com/tours/custom-request/` へアクセスした際、`301` で自動的に `https://` へ切り替わること。
2. **料金表示**: `https://2026091711175w334chu.conohawing.com/tours/custom-request/` を開き、「2日間工程 $35 USD / 追加1日ごとに +$15 USD / 割引コード適用で2日間 $30 USD」と日数プルダウン・割引コード欄が表示されること。
2. **割引コード一致テスト**: 割引コード欄に `SHIBUYA5`（小文字 `shibuya5` でも可）を入れて送信 → 完了画面に **`$30 USD ($5 OFF Applied!)`** と表示され、管理者メール件名に `[$30 割引適用 / Code: SHIBUYA5]` が付くこと。
3. **割引コード不一致テスト**: 誤ったコード（例：`WRONG123`）を入れて送信 → エラーメッセージが表示され、意図せず `$35` で通ってしまうのを防ぐこと。
4. **割引コード未入力テスト**: 空欄のまま送信 → **`$35 USD`** として受付され、管理者メール件名に `[$35 通常]` と返信テンプレートが付くこと。
5. **ログ記録**: `data/requests.jsonl` / `data/requests.csv` に `invoice_amount_usd`・`discount_applied`・`discount_code`・`mail_admin_method: "smtp"`・`mail_user_method: "smtp"` が保存されていること。

---

## 5. トラブルシューティング・運用知見（2026-12-09 検証記録）

### 1. メール到達性（ConoHa WING 初期ドメイン vs Gmail SMTP）
- **事象**:
  - PHP 標準の `mb_send_mail()` では `MIME-Version` / `Content-Transfer-Encoding` が重複付与され、Gmail 宛てのお客様自動返信が届かないケースがあった。
  - ConoHa WING の初期ドメイン（`*.conohawing.com`）は DKIM / DMARC が未設定のため、`mail1061.conoha.ne.jp:465` 経由で送信受付（`250 OK`）されても Gmail 側で配送ブロック／隔離される現象が発生した。
- **対処・結論**:
  - `tours-portal/custom-request/index.php` に SSL（465）/ STARTTLS（587）対応のネイティブ SMTP 送信（`send_via_smtp()`）とクリーンな LF-only `mail()` フォールバックを実装し、`.env` の UTF-8 BOM 除去も追加した。
  - ConoHa WING 上の `.env` に **`smtp.gmail.com:465` + Google アプリパスワード** を設定したところ、ConoHa WING から `smtp.gmail.com:465` への疎通が正常に通り、管理者宛（`t1738315@gmail.com`）・お客様宛（外部 Gmail）の両方が `method: "smtp"` で確実に届くことを確認済み。
  - 将来的に独自ドメインへ移行する際は、ConoHa WING 側で SPF / DKIM / DMARC を有効化した上で独自ドメインの SMTP へ切替可能。

### 2. ハニーポットの Chrome 自動入力誤判定
- **事象**:
  - テキスト型隠し項目 `<input type="text" name="company_website" autocomplete="off">` に対し、Chrome のオートフィルが自動で値を入力してしまい、正規の送信がスパムトラップ（`is_spam_trap: true` / 受付IDに `-XXXX` なし / メール送信＆ログ保存スキップ）に誤判定された。
- **対処**:
  - ブラウザの自動入力が絶対に反応しない **チェックボックス型ハニーポット（`<input type="checkbox" name="ctr_hp_opt" value="1">`）** に変更し、再発を根絶した（コミット `981deed`）。

### 3. ConoHa WING 自動デプロイ（海外IP制限回避）
- **事象**: GitHub Actions（米国ランナー）から ConoHa WING への直接 SSH は海外IP制限により `exit 255` で拒否される。
- **対処**: `.github/workflows/deploy_wing.yml` で日本の ConoHa VPS（`160.251.210.49`）を中継し、`tar` over SSH で `.env` と `data/*.jsonl` を保護しつつデプロイ＋`php -l` 構文チェック＋HTTPS 疎通確認を自動実行する構成に変更済み。

### 4. お客様自動返信メール文面の調整
- 要望に基づき、お客様自動返信メールの `IMPORTANT REMINDER` から料金説明行・サービス形態説明行・返信による詳細更新案内行を削除済み。

### 5. Google スプレッドシート（GAS ウェブアプリ）自動追記連携
- `tours-portal/custom-request/index.php` に `send_to_gas_webhook()`（PHP cURL POST / `CURLOPT_FOLLOWLOCATION` 有効 / 接続5秒・全体10秒タイムアウト）を追加。
- `.env` に `GAS_WEBHOOK_URL` と `GAS_SECRET_TOKEN` を設定すると、バリデーション通過後に以下の9項目 JSON ペイロードを GAS へ自動 POST する：
  - `token`, `submitted_at`（`YYYY/MM/DD HH:MM:SS` JST）, `travel_dates`, `group_size_ages`, `must_visit_interests`, `dietary_restrictions`, `preferred_language`, `email`, `ref`（URLパラメータ `?ref=...` を hidden input で保持、未指定時は `""`）。
- GAS 側の通信障害やエラー時も、既存の「管理者通知メール」「お客様自動返信メール」「`data/requests.jsonl` / `requests.csv` 保存」は必ず継続し、連携結果（`gas_sent` / `gas_http_code` / `gas_error`）をログおよび管理者通知メール上部へ記録する。
- 秘密情報保護：`.gitignore`（`tours-portal/custom-request/.env`）、`.htaccess`（`.env` 直接アクセス拒否）、`deploy_wing.yml`（`tar --exclude='custom-request/.env'`）の3重ガードで Git 漏洩およびデプロイ時の上書きを防止。
- **検証済みポイント（2026-12-09）**:
  - GAS 側の `SECRET_TOKEN` は数字のみの場合でも必ず半角クォート付きの文字列（例：`const SECRET_TOKEN = '...';`）にする必要がある（数値リテラルだと JSON 文字列との `!==` 比較で `Unauthorized` になる）。
  - GAS コード修正後は「保存」だけでなく「デプロイ → デプロイを管理 → 編集 → 新バージョン → デプロイ」を行うことで URL を変えずに反映できる。本番にて管理者メール・自動返信メール・スプレッドシート追記（`?ref=shibuya_pdf` 含む）すべて正常動作を確認済み。

### 6. AIエージェント統制ダッシュボード（`https://ojuken-navi.com/agents/`）リアルタイム申込通知連携
- **リアルタイム Webhook 連携**:
  - ConoHa WING の `tours-portal/custom-request/index.php` から申込受付直後に `https://ojuken-navi.com/agents/api/tour-requests/ingest` へ cURL POST（`send_to_dashboard_webhook()`・タイムアウト6秒・非ブロッキング）。
  - 統制ダッシュボード（`agent_dashboard/`）では専用テーブル `tour_requests` に保存すると同時に、`mail_alerts`（カテゴリ：`カスタムツアー申込`）と `run_logs` にも自動登録。
- **ダッシュボード UI・統括ブリーフィング連携**:
  - 未対応の申込がある間、画面最上部に目立つ **「新着・未対応のカスタムツアー申込」アラートバナー** が点灯し、ブラウザタブにも未対応件数 `(N)` を表示。
  - KPI カード「カスタムツアー申込（未対応）」と専用パネル「カスタムツアー申込一覧（リアルタイム通知・対応管理）」から、受付内容の確認・対応ステータス管理（`未対応` / `決済URL送付済` / `制作中` / `納品済` / `キャンセル`）・メモ保存・メール返信がワンストップで可能。
  - AI統括エージェント（`supervisor_agent.py`）の毎朝ブリーフィングおよび Gmail IMAP 監視（`mail_watcher.py`）もカスタムツアー申込を優先度「高」で自動検知する二重ガード構成。
