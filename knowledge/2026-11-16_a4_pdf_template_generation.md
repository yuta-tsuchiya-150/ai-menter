# 【設計書＆マニュアル】A4縦サイズ・印刷用ツアーPDFテンプレート生成システム

**作成日時**: 2026-11-16  
**対象リポジトリ**: `ai-menter`  
**配置先ディレクトリ**: [`pdf_template/`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/)

---

## 1. 概要
`sample.pdf`（インバウンド向け渋谷ツアー・快適ガイド）のデザイン・レイアウト・配色・タイポグラフィをピクセルパーフェクトに再現した、A4縦型印刷用HTML/CSSテンプレート（Jinja2対応）およびPlaywrightによる高解像度PDF生成スクリプト群です。

テキストや画像URLはすべて変数化（`{{ spot_name }}` など）されており、Pythonスクリプトから任意のツアーデータ（JSON等）を流し込むだけで、プロ仕様の高品質なツアーPDFを瞬時に量産できます。

---

## 2. 成果物構成

```text
pdf_template/
├── template.html          # A4縦・2ページ印刷用HTML/CSSテンプレート（Jinja2）
├── sample_data.json       # sample.pdf の全内容を再現したテストデータ
├── generate_pdf.py        # Jinja2レンダリング ＋ Playwright PDF出力スクリプト
├── generate_pdf.bat       # ダブルクリックで実行できるWindowsバッチ
├── output.pdf             # 生成された高解像度PDF（2ページ）
└── images/                # PDFから抽出・整備した実体画像アセット
    ├── polaroid_photo.png     # ポラロイド用抹茶スイーツ写真
    ├── spot_main_photo.png    # メインスポット用SHIBUYA SKY写真
    ├── reservation_stamp.png  # ご予約席スタンプ画像
    └── ...
```

---

## 3. template.html の設計ポイント

### ① A4印刷用CSS仕様
- `@page { size: A4 portrait; margin: 0; }`: A4縦（210mm × 297mm）に完全フィット。
- `.page`: `width: 210mm; height: 297mm; padding: 15mm 16mm; page-break-after: always;` により、意図しない改ページやズレを完全防止。
- 背景色: `#FAF6ED`（和紙を想起させる温かみのあるアイボリー）。
- `-webkit-print-color-adjust: exact;`: 背景グラデーションや色付きカプセルバーの印刷抜けを防止。

### ② デザインの完全再現
- **ページ1**:
  - メイン見出し（ネイビー `#0B435B`、24pt）
  - 左カラム: ポラロイド風写真（赤いチェック柄マスキングテープ、青いお花スマイルステッカー、DAY 2 ラベル）
  - 右カラム: 縦型タイムライン（テラコッタレッド `#E0533C` の縦線＆丸マーカー、時間・カテゴリ・スポット名）
  - 中段: カプセル型見出しバー（スポット1：渋谷スクランブル交差点＆SHIBUYA SKY...）
  - 下段: スポット詳細（メイン写真、ジャンル・特徴、滞在時間、Googleマップリンク、手書き風赤い矢印 ＋ Reservation onry / ご予約席、ローカルストーリー、Tips）
- **ページ2**:
  - 渋谷快適ガイド（角丸カプセルバッジ）
  - コインロッカー、交通系IC、公衆トイレ、マナー、緊急連絡先の5大セクション（絵文字アイコン、太字タイトル、Googleマップリンク、点線区切り）

---

## 4. 実行方法

### コマンドラインから実行する場合
```bash
python generate_pdf.py --data sample_data.json --template template.html --output output.pdf
```

### バッチファイルから実行する場合
`pdf_template/generate_pdf.bat` をダブルクリックするだけで自動実行されます。
