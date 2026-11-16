# 【実装＆改修レポート】カスタムツアーPDF自動生成システム（全6スポット対応・ピクセルパーフェクト版）

**作成日時**: 2026-11-16  
**対象リポジトリ**: `ai-menter`  
**出力PDF**: [`pdf_template/test_asakusa_tour.pdf`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/test_asakusa_tour.pdf)

---

## 1. マスターからの4つの修正要望と対応内容

### ① タイムライン全スポット（1〜6）の詳細カード出力
- `template.html` に Jinja2 の `batch(2)` フィルタを適用し、全6スポットを **1ページに2スポットずつ** 規則正しくレンダリング。
- 各カードに `page-break-inside: avoid; break-inside: avoid;` を付与し、カード途中での見切れや改ページ割れを完全防止。
- 構成:
  - ページ1: コース概要 ＆ 縦型タイムライン
  - ページ2: スポット1 ＆ スポット2
  - ページ3: スポット3 ＆ スポット4（相撲ちゃんこ ＆ かっぱ橋）
  - ページ4: スポット5 ＆ スポット6（上野公園 ＆ 韻松亭）
  - ページ5: エリア快適ガイド

### ② 1ページ目のタイトル見切れ・タイムライン時間軸の整列
- タイトルの「Day 1」を上品なネイビーバッジとして独立させ、サブタイトルを「＆」で自然に2行折り返し（文字泣き別れを防止）。
- タイムラインを3列グリッド（時間列／ドット＋レール縦線列／スポット内容列）で再構築し、垂直軸をピクセル単位で美しく一直線に整列。

### ③ Googleマップ混入バグの修正
- スポット3（割烹 ちゃんこ 大潮）から浅草文化観光センターのURLを除去し、各スポット（1〜6）自身のマップURLのみを正確に表示。

### ④ 『快適ガイド』の箇条書き装飾の完全統一
- Markdownのアスタリスクやバラバラな記号（•, ●, ■）を完全排除。
- 左端ネイビーアクセントライン＋絵文字アイコン＋太字タイトル＋説明＋Googleマップボタンの「統一デザインカード（`.guide-unified-card`）」へ刷新。
- 緊急連絡先（警察・救急・案内所・ひまわり）の全項目がA4 1枚に美しく収まるよう余白・文字サイズを最適化。

---

## 2. 成果物確認
- 生成されたPDF: [`pdf_template/test_asakusa_tour.pdf`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/test_asakusa_tour.pdf)（全5ページ・Retina高画質）
- スキル定義書: [`skills/custom-tour-generator/SKILL.md`](file:///c:/Users/yusuke_tsuchiya/ai-menter/skills/custom-tour-generator/SKILL.md)
- テンプレート: [`pdf_template/template.html`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/template.html)
- JSONデータ: [`pdf_template/test_asakusa_tour.json`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/test_asakusa_tour.json)
