# カスタムツアー作成リクエストフォーム 料金・割引コード・PDF最終ページ用素材・運用手順書

**最終更新日**: 2026-12-06  
**対象ディレクトリ**: [`tours-portal/custom-request/`](../tours-portal/custom-request/)  
**自動デプロイ**: [`.github/workflows/deploy_wing.yml`](../.github/workflows/deploy_wing.yml)（`tours-portal/` 変更プッシュ時に ConoHa WING へ自動同期＋`php -l` 構文チェック）  
**手動デプロイ**: [`deploy_conoha.bat`](../deploy_conoha.bat) / [`deploy_conoha.ps1`](../deploy_conoha.ps1)

---

## 1. 料金体系・フックツアー購入者割引・決済フロー

| 商品 / 区分 | 価格 (USD) | 内容・適用条件 |
| :--- | :---: | :--- |
| **フックツアー PDF（基本ガイド）** | **$5** | 渋谷基本ツアー等の既製ガイド。最終ページにカスタムツアー申込URLと「合言葉（割引コード）」を記載。 |
| **カスタムツアー PDF（通常）** | **$35** | 顧客ごとの日程・人数・興味・食事制限・言語に合わせたオーダーメイドA4ガイドPDF。 |
| **カスタムツアー PDF（フック購入者割引）** | **$30**（$5 OFF） | カスタム申込画面の「割引コード」欄にフックツアー最終ページの合言葉（初期設定: `SHIBUYA5`）を入力し、サーバー側照合が一致した場合に適用。 |

### 販売・決済の運用フロー
1. 申込者がカスタムツアー申込画面（`http://2026091711175w334chu.conohawing.com/tours/custom-request/`）から要望＋（フック購入者は）割引コードを送信。
   - URL に `?code=SHIBUYA5` を付けて誘導すると、割引コード欄に自動入力されます。
   - 割引コードは PHP サーバー側（`hash_equals`）で安全に照合され、誤入力時はエラー表示でスペルミスを防止します。
2. 販売側（`t1738315@gmail.com`）に **`[$30 割引適用 / Code: SHIBUYA5]`** または **`[$35 通常]`** の件名付きで通知メールが届きます。
   - 管理者メール下部には、そのまま顧客へ返信（Reply-To）できる **「受領連絡＋$30/$35決済用URL送付」英文返信テンプレート** が自動生成されます。
3. 販売側が内容を確認し、受領連絡と一緒に該当金額（$30 または $35）の請求書・決済用URLを送付します。
   - （※ `.env` に `PAYMENT_URL_STANDARD` / `PAYMENT_URL_DISCOUNTED` を設定した場合は、申込直後の自動受領メールおよび完了画面にも該当金額の決済用URLを自動同梱できます。）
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
• Standard Custom Tour PDF : $35 USD
• Your Special Price       : $30 USD (Save $5!)
• Secret Discount Code     : SHIBUYA5

HOW IT WORKS:
1. Submit Your Request & Enter Code "SHIBUYA5" (No charge today)
2. Receive Confirmation & $30 Payment Link (Emailed within 24–48h)
3. Receive Your Custom PDF (Delivered in your chosen language)

>>> Request Your Custom Tour ($30 with code SHIBUYA5):
http://2026091711175w334chu.conohawing.com/tours/custom-request/
[ Scan QR Code on the right to open on your phone ]
```

### B. コンパクト版 契約事項・免責事項（Short Terms & Disclaimer）

```text
TERMS & DISCLAIMER (IMPORTANT)
• Service Scope (Not a Travel Agency): This service provides
  tailor-made digital travel itinerary & guide PDFs (informational
  content only). We do not book, arrange, or guarantee flights,
  hotels, restaurants, tours, or admission tickets.
• Pricing & Payment: Standard Custom Tour PDF is $35 USD ($30 USD
  with the valid discount code from our $5 tour guide). Submitting
  a request does not charge you automatically. After receiving your
  request, we email a confirmation and secure payment URL. Guide
  creation starts only after payment is confirmed.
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
MAIL_FROM_ADDRESS=noreply@2026091711175w334chu.conohawing.com
MAIL_FROM_NAME=Japan Custom Tour Concierge
MAIL_REPLY_TO=t1738315@gmail.com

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
```

※ `.htaccess` により `.env` および `data/` への外部アクセスは遮断されます。

### 方法B：`config.php` のデフォルト値を直接編集する
- ファイル: [`tours-portal/custom-request/config.php`](../tours-portal/custom-request/config.php)

---

## 4. デプロイ後の動作確認チェックリスト
1. **料金表示**: `http://2026091711175w334chu.conohawing.com/tours/custom-request/` を開き、通常 `$35 USD`・フック購入者 `$30 USD（$5 OFF）` の料金バナーと割引コード入力欄が表示されること。
2. **割引コード一致テスト**: 割引コード欄に `SHIBUYA5`（小文字 `shibuya5` でも可）を入れて送信 → 完了画面に **`$30 USD ($5 OFF Applied!)`** と表示され、管理者メール件名に `[$30 割引適用 / Code: SHIBUYA5]` が付くこと。
3. **割引コード不一致テスト**: 誤ったコード（例：`WRONG123`）を入れて送信 → エラーメッセージが表示され、意図せず `$35` で通ってしまうのを防ぐこと。
4. **割引コード未入力テスト**: 空欄のまま送信 → **`$35 USD`** として受付され、管理者メール件名に `[$35 通常]` と返信テンプレートが付くこと。
5. **ログ記録**: `data/requests.jsonl` / `data/requests.csv` に `invoice_amount_usd`・`discount_applied`・`discount_code` が保存されていること。
