# カスタムツアー作成リクエストフォーム 公開情報・PDF最終ページ用素材・運用手順書

**作成日**: 2026-12-04  
**対象ディレクトリ**: [`tours-portal/custom-request/`](../tours-portal/custom-request/)  
**デプロイスクリプト**: [`deploy_conoha.bat`](../deploy_conoha.bat) / [`deploy_conoha.ps1`](../deploy_conoha.ps1)

---

## 1. ConoHa WING デプロイ後のフォーム公開URL

`deploy_conoha.bat` を実行してConoHa WINGへアップロードすると、以下のURLで公開されます。

* **公開URL（HTTP）**:  
  `http://2026091711175w334chu.conohawing.com/tours/custom-request/`
* **公開URL（SSL有効化時・推奨）**:  
  `https://2026091711175w334chu.conohawing.com/tours/custom-request/`

> **メモ（PDFにQRコードを貼る際のポイント）**:  
> ConoHa WINGで無料独自SSL（または独自ドメイン）を有効化している場合は、スマホからの信頼性・セキュリティ警告回避のため **`https://`** 版URLでQRコードを作成してください。

---

## 2. 渋谷基本ツアーPDF 最終ページ掲載用素材（そのままコピペ利用可能）

以下は、渋谷基本ツアーPDF（および今後の各種ツアーPDF）の最終ページにそのまま配置できる、**英語の誘導コピー（CTA）** と **コンパクト版 契約事項・免責事項（Short Terms & Disclaimer）** です。

### A. 英語の誘導コピー（CTAブロック）

```text
============================================================
WANT A PERSONALIZED JAPAN ITINERARY MADE JUST FOR YOU?
============================================================

Loved this guide, or traveling with specific dates, kids,
dietary needs, or hidden-gem goals?

Let us craft a tailor-made Japan Travel Guide PDF designed
around your pace, interests, and preferred language—complete
with crowd-avoidance timing, local insider tips, and backup
spots.

HOW IT WORKS:
1. Submit Your Preferences (Free — no payment required yet)
2. Review & Payment Link (Quote emailed within 24–48 hours)
3. Receive Your Custom PDF (Delivered in your chosen language)

>>> Request Your Free Custom Quote Here:
http://2026091711175w334chu.conohawing.com/tours/custom-request/
[ Scan QR Code on the right to open on your phone ]
```

### B. コンパクト版 契約事項・免責事項（Short Terms & Disclaimer）

PDFの最終ページ下部（フッター枠など）にそのまま掲載できる簡潔・正確な英文です。

```text
TERMS & DISCLAIMER (IMPORTANT)
• Service Scope (Not a Travel Agency): This service provides
  tailor-made digital travel itinerary & guide PDFs (informational
  content only). We do not book, arrange, or guarantee flights,
  hotels, restaurants, tours, or admission tickets.
• Request & Payment: Submitting a request is completely free.
  After reviewing your preferences, we will email a quote and
  payment link. Guide creation starts only after payment is
  confirmed.
• Cancellations & Refunds: Because each guide is a custom digital
  product tailored to your trip, cancellations and refunds are
  generally not available once payment is completed and creation
  has begun.
• Accuracy of Information: Opening hours, prices, seasonal
  closures, and ticket rules may change without notice. Please
  confirm latest details via official websites before visiting.
• Privacy: Information submitted via our form is used solely to
  review your request, communicate regarding your custom plan,
  and deliver your guide PDF.
```

*(※ 日本語確認用サマリー: ①旅行業・予約代行ではなく情報提供PDF作成サービスであること / ②フォーム送信時は無料・見積りと決済リンク送付後に入金確認してから作成開始すること / ③カスタムデジタル資料のため決済完了・着手後のキャンセル返金不可 / ④営業時間や料金等は変動し得るため最終確認は利用者自身で行うこと / ⑤個人情報はプラン提案・連絡・納品のみに使用すること)*

---

## 3. 管理者メールアドレスの設定箇所

通知先メールアドレスや送信元メールアドレスは、以下の **2通りの方法** でいつでも差し替え可能です（方法Aを推奨）。

### 方法A：サーバー上に `.env` ファイルを配置する（推奨・Git管理外）
1. `tours-portal/custom-request/.env.example` をコピーして、ConoHa WINGの同フォルダ（`~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request/.env`）に配置します。
2. 以下の項目を必要に応じて書き換えます：
   ```dotenv
   ADMIN_EMAIL=t1738315@gmail.com
   MAIL_FROM_ADDRESS=noreply@2026091711175w334chu.conohawing.com
   MAIL_FROM_NAME=Japan Custom Tour Concierge
   MAIL_REPLY_TO=t1738315@gmail.com
   ```
   ※ `.htaccess` により `.env` ファイルへの外部HTTPアクセスは完全拒否されます。

### 方法B：`config.php` のデフォルト値を直接編集する
* ファイル: [`tours-portal/custom-request/config.php`](../tours-portal/custom-request/config.php)（67〜76行目付近）
* `'admin_email'`、`'mail_from_address'`、`'mail_reply_to'` の初期値を編集します。
  * 現在の初期設定:
    * `admin_email`: `t1738315@gmail.com`
    * `mail_from_address`: `noreply@2026091711175w334chu.conohawing.com`
    * `mail_reply_to`: `t1738315@gmail.com`

> **メール到達率を高めるコツ（ConoHa WING）**:  
> `MAIL_FROM_ADDRESS` はConoHa WINGで運用中のドメイン配下のアドレス（またはConoHaメール管理で作成した実在アドレス）にしておくと、Gmail等の受信側でSPF/DKIM判定に通りやすく迷惑メールになりにくくなります。

---

## 4. デプロイ前後のテスト手順

### Step 1：デプロイ前チェック（ローカル）
1. `tours-portal/custom-request/config.php` の `admin_email`・`mail_from_address` が希望のアドレスになっているか確認。
2. 必要であれば `tours-portal/custom-request/` 配下の英文・デザインを確認。
3. デプロイ実行（マスター確認後に手動実行）：
   - [`deploy_conoha.bat`](../deploy_conoha.bat) をダブルクリック（または `powershell -NoProfile -ExecutionPolicy Bypass -File .\deploy_conoha.ps1`）。

### Step 2：デプロイ後のサーバー構文・権限チェック（SSH）
ConoHa WINGへSSH接続し、PHP本体の構文チェックとパーミッションを確認します：
```bash
ssh -i ~/.ssh/conoha_wing.pem -p 8022 c6891274@www1211.conoha.ne.jp "
  php -l ~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request/config.php &&
  php -l ~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request/index.php &&
  ls -la ~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request/
"
```
`No syntax errors detected` が表示されればOKです。

### Step 3：ブラウザからの動作確認テスト（スマホ＆PC）
1. **表示確認**:
   - `http://2026091711175w334chu.conohawing.com/tours/custom-request/` をスマホおよびPCブラウザで開く。
   - 上部の3ステップフロー、6つの入力項目、Terms & Disclaimer、同意チェックボックスが崩れず表示されることを確認。
2. **バリデーション確認**:
   - 何も入力せず（または同意チェックを外した状態で）送信ボタンを押し、英語のエラーメッセージが表示されることを確認。
   - `Preferred PDF Language` で `Other (please specify)` を選択すると自由記述欄が現れることを確認。
3. **正常送信＆メール受信テスト**:
   - テスト用の自分のメールアドレスを入力し、全必須項目と同意チェックを入れて送信。
   - 画面に英語のサンクスメッセージと `Reference ID (REQ-...)` が表示されることを確認。
   - **管理者メール**（`ADMIN_EMAIL`）に整形された受付通知が届くこと（かつ返信先 Reply-To が申込者アドレスになっていること）を確認。
   - **申込者メール**（テスト入力したアドレス）に自動返信メールが届くことを確認（※迷惑メールフォルダも確認）。
4. **受付バックアップログの保存確認（SSH）**:
   ```bash
   ssh -i ~/.ssh/conoha_wing.pem -p 8022 c6891274@www1211.conoha.ne.jp "
     ls -la ~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request/data/ &&
     tail -n 1 ~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request/data/requests.jsonl
   "
   ```
   `requests.jsonl` と `requests.csv` にテスト送信1件が記録され、`mail_admin_sent: true` / `mail_user_sent: true` になっていることを確認。
5. **外部アクセス遮断（セキュリティ）テスト**:
   - ブラウザで以下のURLへ直接アクセスし、すべて **403 Forbidden** になることを確認：
     - `http://2026091711175w334chu.conohawing.com/tours/custom-request/data/requests.jsonl`
     - `http://2026091711175w334chu.conohawing.com/tours/custom-request/data/requests.csv`
     - `http://2026091711175w334chu.conohawing.com/tours/custom-request/config.php`
     - `http://2026091711175w334chu.conohawing.com/tours/custom-request/.env`
6. **テストログの削除（本番公開前）**:
   - テスト送信のデータを消したい場合は、サーバー上の `data/requests.jsonl` と `data/requests.csv` を削除すればクリーンな状態から運用開始できます。
