#!/usr/bin/env bash
set -euo pipefail

# ==============================================================================
# ConoHa VPS 用 AIエージェント統制ダッシュボード 自動セットアップ＆デプロイスクリプト
# 対象サーバー: ConoHa VPS (160.251.210.49)
# 公開URL    : http://160.251.210.49/agents/
# ==============================================================================

REPO_URL="https://github.com/yuta-tsuchiya-150/ai-menter.git"
REPO_DIR="/root/ai-menter"
APP_DIR="${REPO_DIR}/agent_dashboard"
SERVICE_NAME="agent-dashboard.service"
NGINX_SNIPPET_DST="/etc/nginx/snippets/agent-dashboard.conf"

echo "========================================================"
echo "  AIエージェント統制ダッシュボード ConoHa VPS セットアップ"
echo "========================================================"

echo "[1/5] リポジトリを取得・最新化中 (${REPO_DIR})..."
if [ -d "${REPO_DIR}/.git" ]; then
    git -C "${REPO_DIR}" fetch origin
    git -C "${REPO_DIR}" reset --hard origin/main
else
    git clone "${REPO_URL}" "${REPO_DIR}"
fi

echo "[2/5] Python 仮想環境および依存パッケージを構築中..."
if ! command -v python3 >/dev/null 2>&1; then
    echo "[Error] python3 が見つかりません。" >&2
    exit 1
fi

if [ ! -d "${APP_DIR}/.venv" ]; then
    python3 -m venv "${APP_DIR}/.venv"
fi
"${APP_DIR}/.venv/bin/pip" install --upgrade pip -q
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt" -q

echo "[3/5] systemd サービスおよび統括エージェントタイマーを登録・起動中..."
tr -d '\015' < "${APP_DIR}/deploy/agent-dashboard.service" > "/etc/systemd/system/${SERVICE_NAME}"
tr -d '\015' < "${APP_DIR}/deploy/agent-supervisor.service" > "/etc/systemd/system/agent-supervisor.service"
tr -d '\015' < "${APP_DIR}/deploy/agent-supervisor.timer" > "/etc/systemd/system/agent-supervisor.timer"
systemctl daemon-reload
systemctl enable "${SERVICE_NAME}"
systemctl restart "${SERVICE_NAME}"
systemctl enable --now agent-supervisor.timer
sleep 2
systemctl is-active --quiet "${SERVICE_NAME}" && echo "  -> agent-dashboard.service 起動確認 OK"
systemctl is-active --quiet agent-supervisor.timer && echo "  -> agent-supervisor.timer (毎朝 07:30) 有効化 OK"

echo "  -> 統括エージェント初回ブリーフィングを生成中..."
"${APP_DIR}/.venv/bin/python" "${APP_DIR}/supervisor_agent.py" --no-email || echo "  [Warn] 初回ブリーフィング生成で警告（手動実行で再試行可）"

echo "[4/5] Nginx (/agents/) リバースプロキシを設定中..."
mkdir -p /etc/nginx/snippets /root/nginx-backups
# 過去の誤配置バックアップが sites-enabled 内にあれば退避
for oldbak in /etc/nginx/sites-enabled/*.bak.*; do
    if [ -f "${oldbak}" ]; then
        mv "${oldbak}" /root/nginx-backups/
        echo "  -> 旧バックアップを退避: ${oldbak}"
    fi
done

tr -d '\015' < "${APP_DIR}/deploy/nginx_agents_location.conf" > "${NGINX_SNIPPET_DST}"

# 既存の有効な Nginx サイト設定ファイルを探索して include を安全に追記
NGINX_TARGET=""
for candidate in /etc/nginx/sites-enabled/* /etc/nginx/conf.d/*.conf; do
    if [ -f "${candidate}" ] && grep -q "listen" "${candidate}" && grep -q "server_name\|location /" "${candidate}"; then
        NGINX_TARGET="${candidate}"
        break
    fi
done

if [ -n "${NGINX_TARGET}" ]; then
    if ! grep -q "agent-dashboard.conf" "${NGINX_TARGET}"; then
        BACKUP="/root/nginx-backups/$(basename "${NGINX_TARGET}").bak.$(date +%Y%m%d%H%M%S)"
        cp "${NGINX_TARGET}" "${BACKUP}"
        echo "  -> バックアップ作成: ${BACKUP}"
        python3 - "${NGINX_TARGET}" "${NGINX_SNIPPET_DST}" <<'PYEOF'
import sys
from pathlib import Path

conf_path = Path(sys.argv[1])
snippet_path = sys.argv[2]
text = conf_path.read_text(encoding="utf-8")
inc_line = f"    include {snippet_path};\n"

# 最初の server { ... } ブロック内の location / の直前に挿入
idx = text.find("location /")
if idx != -1:
    new_text = text[:idx] + f"include {snippet_path};\n    " + text[idx:]
else:
    ridx = text.rfind("}")
    new_text = text[:ridx] + "\n" + inc_line + text[ridx:]

conf_path.write_text(new_text, encoding="utf-8")
PYEOF
        echo "  -> ${NGINX_TARGET} へ include を追記しました"
    else
        echo "  -> ${NGINX_TARGET} にはすでに設定済みです"
    fi

    if nginx -t; then
        systemctl reload nginx
        echo "  -> Nginx リロード完了"
    else
        echo "[Error] nginx -t に失敗しました。バックアップから復元します。" >&2
        [ -n "${BACKUP:-}" ] && [ -f "${BACKUP}" ] && cp "${BACKUP}" "${NGINX_TARGET}"
        exit 1
    fi
else
    echo "  [Warn] 自動挿入先の Nginx 設定が見つかりませんでした。"
    echo "         手動で server ブロック内に以下を追記して nginx をリロードしてください:"
    echo "         include ${NGINX_SNIPPET_DST};"
fi

echo "[5/5] 死活確認を実行中..."
curl -fsS http://127.0.0.1:8010/api/health && echo ""
curl -fsS -I http://127.0.0.1/agents/ | head -n 1 || true

echo "========================================================"
echo "  [完了] AIエージェント統制ダッシュボードが稼働しました！"
echo "  公開URL: http://160.251.210.49/agents/"
echo "  ※ Basic認証を付ける場合:"
echo "    cp ${APP_DIR}/.env.example ${APP_DIR}/.env"
echo "    nano ${APP_DIR}/.env && systemctl restart ${SERVICE_NAME}"
echo "========================================================"
