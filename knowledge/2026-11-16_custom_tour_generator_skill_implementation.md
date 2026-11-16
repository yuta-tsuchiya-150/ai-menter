# 【実装レポート】カスタムツアーPDF自動生成システム＆スキル（SKILL.md）構築

**作成日時**: 2026-11-16  
**対象リポジトリ**: `ai-menter`  
**配置先**:
- スキル定義: [`skills/custom-tour-generator/SKILL.md`](file:///c:/Users/yusuke_tsuchiya/ai-menter/skills/custom-tour-generator/SKILL.md)
- HTMLテンプレート: [`pdf_template/template.html`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/template.html)
- テスト生成PDF: [`pdf_template/test_asakusa_tour.pdf`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/test_asakusa_tour.pdf)
- テスト用JSON: [`pdf_template/test_asakusa_tour.json`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/test_asakusa_tour.json)

---

## 1. 今回実装した4大機能

### ① スキル定義ファイル（`SKILL.md`）の策定
以下の6つの入力パラメータを受け取り、既存の `sample_data.json` と完全同一のスキーマ構造・キー名でデータを自動生成するAIエージェント用スキルを新設しました。
1. **日程**: 1日〜3日（日数に応じて動的にスケジュール配列を構成）
2. **参加人員・属性**: カップル、ファミリー、シニア等（動線や体験を属性に最適化）
3. **行きたい場所・エリア**: 浅草・上野、京都、秋葉原など任意エリア
4. **価格帯**: 高 / 中 / 低
5. **考慮事項・特別要望**: 食事制限（豚肉NG、ビーガン、ハラル）、相撲見学、歩行短めなど
6. **出力言語**: 日本語、英語など多言語対応

### ② 厳格な品質基準とレイアウト崩れ防止ルール
- 単なる観光案内ではなく、**「混雑回避の時間帯」「予約の裏ワザ」「代替店（プランB）」** などのローカルインサイダーハックを必須化。
- A4印刷時に文字が溢れて改ページ崩れを起こさないよう、各項目（タイトル35文字以内、ストーリー170文字以内、Tips110文字以内等）の文字数制限を厳格に規定。
- 食事制限（豚肉NG等）や価格帯に適合する実在店舗のみを選定するルールを明文化。

### ③ テンプレートの動的対応（`template.html`）
- 単一日（既存構造）と複数日（`days: [...]`）の両方に自動対応する柔軟なループ構造を実装。
- 画像が未指定の場合でもレイアウトが崩れないよう、高品質な和風・観光ベクター画像（`default_polaroid.svg`, `default_spot.svg`）をフォールバックとして自動表示。

### ④ 実機テスト実行（浅草・上野ツアー）
- **条件**: 1日間（10:00〜20:00）/ 海外30代カップル / 浅草・上野 / 中価格帯 / 相撲ゆかりのちゃんこ鍋（豚肉NG）
- **選定店舗**: 浅草「割烹 ちゃんこ 大潮」（元幕内力士創業・鶏ガラ出汁のみの鳥ソップ炊きちゃんこ鍋）
- **出力結果**: [`pdf_template/test_asakusa_tour.pdf`](file:///c:/Users/yusuke_tsuchiya/ai-menter/pdf_template/test_asakusa_tour.pdf)（1.7MB）
- A4 2ページにピクセルパーフェクトで収まり、レイアウト崩れ・文字溢れゼロを確認完了。
