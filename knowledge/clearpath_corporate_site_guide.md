# ClearPath（クリアパス）公式コーポレートサイト 設計・公開手順書

**作成日**: 2026-12-23（**最終更新**: 2026-12-24 HTTPS常時SSL化・本番公開完了）  
**対象ドメイン**: `https://clearpathjp.com/`（常時SSL / HTTP→HTTPS 301リダイレクト有効）  
**ソース格納先**: [`clearpath-site/`](../clearpath-site/)  
**ConoHa WING 公開ディレクトリ**: `~/public_html/clearpathjp.com/`

---

## 1. ディレクトリ構成

```text
clearpath-site/
├── index.html                   # 1ページ完結LP型トップ（ENデフォルト / JP切替）
├── privacy.html                 # プライバシーポリシー（EN / JP切替・状態保持対応）
├── .htaccess                    # HTTPS強制・セキュリティヘッダー・Gzip・キャッシュ設定
└── assets/
    ├── css/
    │   └── style.css            # 白ベース × ネイビー(#0F172A) × ブルー(#2563EB)
    ├── js/
    │   └── main.js              # 日英切り替え(localStorage / ?lang=ja 対応)・モバイルメニュー・メールコピー
    └── images/
        ├── favicon.svg          # ClearPath SVGファビコン
        └── og-image.svg         # OGP共有用画像
```

---

## 2. デザイン・設計方針
- **カラー設計**: 清潔感と信頼感を重視し、白背景（`#FFFFFF`）＋ 極淡いセクション背景（`#F8FAFC`）をベースに、見出し・ブランド色としてディープネイビー（`#0F172A`）、CTAおよびリンクのアクセントにブルー（`#2563EB`）を採用。
- **日英切り替え（EN / JP）**:
  - デフォルト表示は訪日外国人向けに **英語（EN）**。
  - ヘッダー右上の `[ EN | JP ]` トグルでワンクリック切替が可能。選択言語は `localStorage` に保持されるため、`index.html` と `privacy.html` を行き来しても言語が維持されます。
  - URLパラメータ `https://clearpathjp.com/?lang=ja` で日本語初期表示として共有することも可能です。
- **カスタムツアー申込フォーム連携（完了）**:
  - `tours-portal/custom-request/` のフォーム一式を独自ドメイン配下の **`https://clearpathjp.com/tour/`** として展開済み。
  - `clearpath-site/index.html` のサービスカード1「Custom Japan Travel Guides」のボタン（`id="customTourCta"`）から `/tour/` へ直接リンク済み。
  - 旧URL（`https://2026091711175w334chu.conohawing.com/tours/custom-request/`）からのアクセスは、クエリパラメータ（`?code=SHIBUYA5` 等）を保持したまま `https://clearpathjp.com/tour/` へ **301恒久リダイレクト** されます。

---

## 3. ConoHa WING への公開手順

### 方法A：自動デプロイ（GitHub Actions / 推奨）
- [`.github/workflows/deploy_clearpath.yml`](../.github/workflows/deploy_clearpath.yml) により、`clearpath-site/**` を更新して `main` ブランチへプッシュすると、ConoHa VPS（日本IP中継）経由で自動的に `~/public_html/clearpathjp.com/` へ反映されます。

### 方法B：ローカルからワンクリックデプロイ（SSH/SCP）
- プロジェクト直下の [`deploy_clearpath.bat`](../deploy_clearpath.bat) をダブルクリックするだけで、`~/public_html/clearpathjp.com/` へ全ファイル転送・権限設定が完了します。

### 方法C：ConoHa WING ファイルマネージャー / FTP・SFTP で手動アップロード
1. ConoHa WING コントロールパネルへログインし、左メニュー **「サイト管理」 ＞ 「ファイルマネージャー」** を開く（または FileZilla / WinSCP 等のSFTPクライアントで `www1211.conoha.ne.jp` ポート `8022` へ接続）。
2. `public_html/clearpathjp.com/` ディレクトリを開く。
3. ローカルの `clearpath-site/` 内にある以下の全ファイル・フォルダをそのまま配置する：
   - `index.html`
   - `privacy.html`
   - `.htaccess`
   - `assets/`（`css/style.css`, `js/main.js`, `images/favicon.svg`, `images/og-image.svg`）
4. ConoHa WING コントロールパネル **「サイト管理」 ＞ 「サイトセキュリティ」 ＞ 「SSL」** で、`clearpathjp.com` の **「無料独自SSL」がON** になっていることを確認する。
5. ブラウザで `https://clearpathjp.com/` および `https://clearpathjp.com/privacy.html` を開き、表示・EN/JP切替・`tour@clearpathjp.com` リンクを確認する。
