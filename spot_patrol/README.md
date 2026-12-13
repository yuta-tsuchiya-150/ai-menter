# 観光・店舗スポットDB 週次自動巡回＆自動修正バッチ (`spot_patrol`)

ConoHa VPS 上で週1回（毎週日曜 03:00 JST）自動実行し、Google スプレッドシートの観光・店舗スポット一覧を **Google Places API (New)**（＋任意の公式サイト＋Gemini補完）で巡回チェックし、明確な変更を自動修正して `t1738315@gmail.com` へレポートメールを送信する Python バッチです。

## 1. ConoHa VPS 初回セットアップ手順

### Step 1: VPS 上でリポジトリを最新化し仮想環境を構築
```bash
ssh -p 2222 root@160.251.210.49 "
  git -C /root/ai-menter pull origin main &&
  bash /root/ai-menter/spot_patrol/deploy/setup_vps.sh
"
```

### Step 2: ローカルPCから `service_account.json` を VPS へ安全に転送
（※ `service_account.json` は `.gitignore` 除外のため Git 経由ではなく `scp` で転送します）
```powershell
scp -P 2222 C:\Users\user\ai-menter\spot_patrol\credentials\service_account.json root@160.251.210.49:/root/ai-menter/spot_patrol/credentials/service_account.json
ssh -p 2222 root@160.251.210.49 "chmod 600 /root/ai-menter/spot_patrol/credentials/service_account.json"
```

### Step 3: VPS 上で `.env` と `targets.json` を編集
```bash
ssh -p 2222 root@160.251.210.49 "nano /root/ai-menter/spot_patrol/.env"
ssh -p 2222 root@160.251.210.49 "nano /root/ai-menter/spot_patrol/targets.json"
```
- **Google スプレッドシート共有設定**: `観光_北海道` の「共有」に `tour-sheet-bot@tour-db-checker.iam.gserviceaccount.com` を **「編集者」** として追加してください。

---

## 2. 安全なテスト実行（本番前に必ず実施）

```bash
# 1) Gmail SMTP 疎通テストのみ
/root/ai-menter/spot_patrol/.venv/bin/python /root/ai-menter/spot_patrol/main.py --test-mail

# 2) シート未書き換えで先頭5件だけ差分とメール本文を画面確認（--dry-run --limit 5）
/root/ai-menter/spot_patrol/.venv/bin/python /root/ai-menter/spot_patrol/main.py --dry-run --limit 5

# 3) 先頭5件のドライラン結果をテストメールでも送信して確認
/root/ai-menter/spot_patrol/.venv/bin/python /root/ai-menter/spot_patrol/main.py --dry-run --limit 5 --send-mail-on-dry-run

# 4) 問題なければ先頭5件だけ本番反映（Place IDキャッシュ＆補助列作成を確認）
/root/ai-menter/spot_patrol/.venv/bin/python /root/ai-menter/spot_patrol/main.py --limit 5
```

---

## 3. crontab 登録手順（毎週日曜 03:00 JST）

```bash
ssh -p 2222 root@160.251.210.49 "
  (crontab -l 2>/dev/null | grep -v 'spot_patrol/main.py'; echo 'CRON_TZ=Asia/Tokyo'; echo '0 3 * * 0 cd /root/ai-menter/spot_patrol && /root/ai-menter/spot_patrol/.venv/bin/python /root/ai-menter/spot_patrol/main.py >> /root/ai-menter/spot_patrol/logs/cron_stdout.log 2>&1') | awk '!seen[\$0]++' | crontab -
  crontab -l
"
```

---

## 4. 新しいエリアのスプレッドシートを増やす方法

コードの修正は不要です。VPS 上の `/root/ai-menter/spot_patrol/targets.json` の `spreadsheets` 配列に1ブロック追加し、そのスプレッドシートへ `tour-sheet-bot@tour-db-checker.iam.gserviceaccount.com` を「編集者」共有するだけで次回の巡回から自動対象になります。
