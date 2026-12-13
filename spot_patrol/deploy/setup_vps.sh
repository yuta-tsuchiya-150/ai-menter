#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/root/ai-menter/spot_patrol"
cd "${APP_DIR}"

echo "[1/4] Creating Python virtual environment (.venv)..."
python3 -m venv "${APP_DIR}/.venv"

echo "[2/4] Installing Python dependencies..."
"${APP_DIR}/.venv/bin/pip" install --upgrade pip -q
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt" -q

echo "[3/4] Creating template copies if missing..."
if [ ! -f "${APP_DIR}/.env" ]; then
  cp "${APP_DIR}/.env.example" "${APP_DIR}/.env"
  chmod 600 "${APP_DIR}/.env"
  echo "  -> Created .env from .env.example (edit GOOGLE_PLACES_API_KEY and SMTP_PASSWORD)"
fi

if [ ! -f "${APP_DIR}/targets.json" ]; then
  cp "${APP_DIR}/targets.example.json" "${APP_DIR}/targets.json"
  chmod 600 "${APP_DIR}/targets.json"
  echo "  -> Created targets.json from targets.example.json (edit spreadsheet_id)"
fi

mkdir -p "${APP_DIR}/credentials" "${APP_DIR}/logs"
chmod 700 "${APP_DIR}/credentials"

echo "[4/4] Syntax check..."
"${APP_DIR}/.venv/bin/python" -m py_compile \
  "${APP_DIR}/config.py" \
  "${APP_DIR}/sheets_client.py" \
  "${APP_DIR}/places_client.py" \
  "${APP_DIR}/web_gemini_checker.py" \
  "${APP_DIR}/diff_engine.py" \
  "${APP_DIR}/notifier.py" \
  "${APP_DIR}/main.py"

echo "✅ Setup complete!"
echo "Next steps:"
echo "  1. Upload service_account.json to ${APP_DIR}/credentials/service_account.json (chmod 600)"
echo "  2. Edit ${APP_DIR}/.env (GOOGLE_PLACES_API_KEY, SMTP_PASSWORD)"
echo "  3. Edit ${APP_DIR}/targets.json (spreadsheet_id for 観光_北海道)"
echo "  4. Dry-run test: ${APP_DIR}/.venv/bin/python ${APP_DIR}/main.py --dry-run --limit 5 --send-mail-on-dry-run"
