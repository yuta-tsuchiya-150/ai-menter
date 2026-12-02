#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
各エージェント・cron スクリプトから AIエージェント統制ダッシュボードへ
実行ログおよび最新アウトプットを送信するための軽量ヘルパー (標準ライブラリのみ)

使用例:
  python3 scripts/report_agent_run.py \
    --agent-id manual-integrity-auditor \
    --status success \
    --summary "外部リンク28件・公式3サービス照合完了（ズレ0件）" \
    --next-run "毎朝 07:00 (JST)" \
    --output-title "初心者マニュアル定期監査レポート" \
    --output-summary "重大な乖離なし"
"""

import argparse
import base64
import json
import os
import sys
import urllib.request
import urllib.error


def main():
    parser = argparse.ArgumentParser(description="エージェント実行結果を統制ダッシュボードへ送信")
    parser.add_argument("--url", default=os.getenv("AGENT_DASHBOARD_URL", "http://127.0.0.1:8010/api/runs"))
    parser.add_argument("--agent-id", required=True, help="agent_registry.md 内のエージェントID")
    parser.add_argument("--agent-name", default=None, help="エージェント名（省略時は台帳から解決）")
    parser.add_argument("--status", choices=["success", "error", "running"], default="success")
    parser.add_argument("--summary", required=True, help="実行結果サマリー")
    parser.add_argument("--next-run", default="", help="次回実行予定テキスト")
    parser.add_argument("--output-title", default=None, help="同時に登録するアウトプット名")
    parser.add_argument("--output-summary", default=None, help="アウトプット要約")
    parser.add_argument("--output-link", default=None, help="アウトプットURL")
    args = parser.parse_args()

    payload = {
        "agent_id": args.agent_id,
        "agent_name": args.agent_name,
        "status": args.status,
        "summary": args.summary,
        "next_run_at": args.next_run,
        "output_title": args.output_title,
        "output_summary": args.output_summary,
        "output_link_url": args.output_link,
    }

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {"Content-Type": "application/json; charset=utf-8"}

    user = os.getenv("DASHBOARD_USER", "").strip()
    pw = os.getenv("DASHBOARD_PASSWORD", "").strip()
    if user and pw:
        token = base64.b64encode(f"{user}:{pw}".encode("utf-8")).decode("ascii")
        headers["Authorization"] = f"Basic {token}"

    req = urllib.request.Request(args.url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8")
            print(f"[OK] Dashboard updated: {body}")
    except urllib.error.HTTPError as e:
        print(f"[Error] HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"[Error] Failed to reach dashboard: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
