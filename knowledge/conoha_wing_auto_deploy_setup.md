# ConoHa WING 自動デプロイ（GitHub Actions）設定ガイド

**作成日**: 2026-12-04  
**ワークフローファイル**: [`.github/workflows/deploy_wing.yml`](../.github/workflows/deploy_wing.yml)

---

## 1. 仕組み（`deploy_conoha.bat` の手動実行が不要になります）

`tours-portal/` 配下のファイル（HTML / CSS / PHP / PDF等）を更新して GitHub の `main` ブランチへプッシュすると、**GitHub Actions が自動的に起動して ConoHa WING へ差分同期（rsync over SSH）**を行います。

* **2台のPCどちらからプッシュしても自動で本番反映**されます。
* **本番データの保護**: サーバー上の `.env` および顧客受付ログ（`custom-request/data/*.jsonl`, `*.csv`, `*.log`）は `--exclude` で保護されるため、自動デプロイで消えることはありません。
* **デプロイ後の自動検証**: パーミッション最適化（`755` / `data/` は `705`）と `php -l` 構文チェックも自動実行されます。

---

## 2. 初回1回だけの設定手順（GitHub Secrets に鍵を登録・約1分）

GitHub Actions から ConoHa WING へSSH接続するため、秘密鍵を **1つだけ** GitHub に登録してください。

### Step 1：秘密鍵の中身をコピーする
PowerShellで以下を実行すると、秘密鍵（`conoha_wing.pem`）の中身がそのままクリップボードにコピーされます：
```powershell
Get-Content "$HOME\.ssh\conoha_wing.pem" -Raw | Set-Clipboard
```
（※ あるいはメモ帳等で `C:\Users\yusuke_tsuchiya\.ssh\conoha_wing.pem` を開き、`-----BEGIN ...-----` から `-----END ...-----` まで全文をコピー）

### Step 2：GitHub の Secrets に登録する
1. GitHubリポジトリを開く：  
   https://github.com/yuta-tsuchiya-150/ai-menter/settings/secrets/actions
2. 右上の緑ボタン **「New repository secret」** をクリック。
3. 以下のように入力して **「Add secret」** をクリック：
   * **Name**: `WING_SSH_KEY`
   * **Secret**: Step 1 でコピーした秘密鍵の中身を貼り付け

*(※ ホスト名 `www1211.conoha.ne.jp`、ポート `8022`、ユーザー `c6891274`、配置先パスはワークフローにデフォルト設定済みのため、`WING_SSH_KEY` だけの登録で即動作します。将来サーバーを変更する場合のみ `WING_HOST` / `WING_PORT` / `WING_USER` / `WING_REMOTE_DIR` を追加登録すれば上書きできます。)*

### Step 3：動作テスト
1. GitHub の **「Actions」** タブ → **「Deploy Tour Portal to ConoHa WING」** を開く。
2. 右上の **「Run workflow」** → 緑色の **「Run workflow」** を押して、緑のチェックマーク（✅）になれば設定完了！

以降はマスターが `.\deploy_conoha.bat` を実行する必要は一切なく、`git push`（またはAntigravityの自動プッシュ）だけで本番へ反映されます。
