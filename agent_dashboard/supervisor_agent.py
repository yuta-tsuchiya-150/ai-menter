#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
フェーズ1 統括エージェント (supervisor_agent.py)

役割:
1. 全エージェント（台帳 + VPS systemd/cron ライブ状態 + 実行ログ）、
   t1738315@gmail.com の未確認メール、未承認・差し戻しアウトプットを横断収集
2. Gemini AI（未設定・レート制限時はルールベース自動フォールバック）で
   「全体の健康状態」と「今日マスターが判断すべきこと（優先度順）」を要約生成
3. 結果を SQLite (briefings / run_logs / outputs) へ保存し、
   必要に応じて ConoHa WING SMTP 経由で管理者メールへ朝ブリーフィングを配信

実行例:
  python3 supervisor_agent.py                 # 標準実行（.env の設定に従いメール送信可否を判定）
  python3 supervisor_agent.py --no-email      # ダッシュボード保存のみ
  python3 supervisor_agent.py --send-email    # 強制的に日報メールも送信
"""

from __future__ import annotations

import argparse
import json
import os
import re
import smtplib
import ssl
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from dotenv import load_dotenv

from collectors import collect_vps_live_status, now_jst_iso, parse_agent_registry
from mail_watcher import GmailMailWatcher
from storage import DashboardStorage

JST = timezone(timedelta(hours=9))
BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent

GEMINI_MODELS = [
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-2.5-flash",
]


def _load_env_cascade() -> None:
    """agent_dashboard/.env を優先しつつ、VPS 上の既存プロジェクト .env から不足キーを補完"""
    candidates = [
        BASE_DIR / ".env",
        REPO_ROOT / ".env",
        Path("/root/ojuken_project/Data_search_engine/.env"),
        Path("/root/fx_support_app/.env"),
    ]
    for p in candidates:
        if p.exists():
            load_dotenv(p, override=False)


def _call_gemini_json(prompt: str, api_key: str) -> Optional[Tuple[Dict[str, Any], str]]:
    if not api_key:
        return None
    for model in GEMINI_MODELS:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                text = body["candidates"][0]["content"]["parts"][0]["text"]
                m = re.search(r"\{.*\}", text, flags=re.DOTALL)
                if not m:
                    continue
                parsed = json.loads(m.group(0))
                if isinstance(parsed, dict) and parsed.get("executive_summary"):
                    return parsed, f"gemini:{model}"
        except urllib.error.HTTPError as e:
            if e.code == 429:
                continue
        except Exception:
            continue
    return None


def _build_rule_based_briefing(context: Dict[str, Any]) -> Dict[str, Any]:
    """Gemini API 未設定または接続不可時の確実な構造化フォールバック生成"""
    errors = context["error_agents"]
    pending_tours = context.get("pending_tour_requests", [])
    unread_mails = context["unread_mails"]
    pending_outputs = context["pending_outputs"]
    rejected_outputs = context["rejected_outputs"]
    active_count = context["counts"]["active"]
    total_count = context["counts"]["total"]

    if errors:
        health = "要即時対応"
    elif pending_tours or unread_mails or rejected_outputs or pending_outputs:
        health = "要注意"
    else:
        health = "正常"

    actions: List[Dict[str, str]] = []

    for tr in pending_tours[:3]:
        price_str = f"${tr.get('invoice_amount_usd')} USD" if tr.get("invoice_amount_usd") else "要確認"
        actions.append(
            {
                "priority": "高",
                "target": f"カスタムツアー申込 {tr['request_id']} ({price_str})",
                "reason": f"未対応の新規申込あり（{tr.get('itinerary_days') or ''} / {tr.get('preferred_language') or ''} / {tr.get('email') or ''}）",
                "recommended_action": "24〜48時間以内に受領連絡と決済用URLを送付し、ダッシュボードの対応ステータスを更新してください。",
            }
        )

    for ag in errors[:3]:
        actions.append(
            {
                "priority": "高",
                "target": ag["name"],
                "reason": f"エラー状態を検知（{ag.get('last_message') or '詳細ログ確認要'}）",
                "recommended_action": "ConoHa VPS のサービス状態・直近ログを確認し、復旧対応を実施してください。",
            }
        )

    for m in unread_mails[:3]:
        actions.append(
            {
                "priority": "高" if m.get("category") in ("マニュアル監査", "サーバー・インフラ", "決済・Stripe") else "中",
                "target": f"メール [{m.get('category', '関連')}] {m['subject'][:48]}",
                "reason": f"未確認メールあり（From: {m['sender']} / {m['received_at']}）",
                "recommended_action": "ダッシュボードの受信メールパネルまたは Gmail で本文を確認し、必要に応じて承認ボードへ転記してください。",
            }
        )

    for o in rejected_outputs[:2]:
        actions.append(
            {
                "priority": "中",
                "target": f"差し戻し: {o['title'][:45]}",
                "reason": f"差し戻しメモ: {o.get('master_memo') or '修正対応待ち'}",
                "recommended_action": "対象エージェントでの再生成・修正方針を指示してください。",
            }
        )

    for o in pending_outputs[:2]:
        actions.append(
            {
                "priority": "中",
                "target": f"未確認成果物: {o['title'][:45]}",
                "reason": f"{o.get('agent_name') or o['agent_id']} からの最新アウトプットが未確認です。",
                "recommended_action": "ダッシュボードで内容を確認し、「承認／保留／差し戻し」とメモを記録してください。",
            }
        )

    if not actions:
        actions.append(
            {
                "priority": "低",
                "target": "全体監視",
                "reason": "エラー・未確認メール・未確認アウトプットは検出されていません。",
                "recommended_action": "通常通り安定稼働中です。構想中エージェントの次フェーズ検討を進められます。",
            }
        )

    lines = [
        f"全{total_count}エージェントのうち稼働中 {active_count}件・停止 {context['counts']['stopped']}件・エラー {len(errors)}件です。",
        f"未対応のカスタムツアー申込は {len(pending_tours)}件、未確認メールは {len(unread_mails)}件、未確認アウトプットは {len(pending_outputs)}件（差し戻し {len(rejected_outputs)}件）あります。",
    ]
    if errors:
        err_names = "、".join(a["name"] for a in errors)
        lines.append(f"最優先でエラー検知中の「{err_names}」を確認してください。")
    elif pending_tours:
        lines.append(f"新規カスタムツアー申込「{pending_tours[0]['request_id']}」ほか {len(pending_tours)}件が未対応です。内容確認と決済URL送付を優先してください。")
    elif unread_mails:
        lines.append(f"まず未確認メール「{unread_mails[0]['subject']}」ほか {len(unread_mails)}件のチェックを推奨します。")
    elif pending_outputs:
        lines.append("エラーはありません。未確認アウトプットの承認・メモ付けを進めるとスムーズです。")
    else:
        lines.append("緊急対応が必要な項目はなく、すべての稼働中システムは正常です。")

    return {
        "health_level": health,
        "title": f"統括ブリーフィング ({datetime.now(JST).strftime('%Y/%m/%d %H:%M')})",
        "executive_summary": "\n".join(lines),
        "priority_actions": actions[:5],
    }


def _build_gemini_prompt(context: Dict[str, Any]) -> str:
    compact_ctx = {
        "timestamp_jst": context["timestamp"],
        "counts": context["counts"],
        "error_agents": [
            {"name": a["name"], "message": a.get("last_message", ""), "last_run_at": a.get("last_run_at", "")}
            for a in context["error_agents"]
        ],
        "active_agents": [
            {"name": a["name"], "location": a["location_group"], "next_run_at": a.get("next_run_at", "")}
            for a in context["active_agents"]
        ],
        "pending_tour_requests": [
            {
                "request_id": t.get("request_id", ""),
                "submitted_at": t.get("submitted_at", ""),
                "itinerary_days": t.get("itinerary_days", ""),
                "invoice_amount_usd": t.get("invoice_amount_usd", ""),
                "preferred_language": t.get("preferred_language", ""),
                "ref": t.get("ref", ""),
            }
            for t in context.get("pending_tour_requests", [])[:8]
        ],
        "unread_mails": [
            {
                "category": m.get("category", ""),
                "sender": m.get("sender", ""),
                "subject": m.get("subject", ""),
                "snippet": m.get("snippet", "")[:140],
                "received_at": m.get("received_at", ""),
            }
            for m in context["unread_mails"][:10]
        ],
        "pending_outputs": [
            {"agent": o.get("agent_name", ""), "title": o.get("title", ""), "summary": o.get("summary", "")[:120]}
            for o in context["pending_outputs"][:8]
        ],
        "rejected_outputs": [
            {"agent": o.get("agent_name", ""), "title": o.get("title", ""), "memo": o.get("master_memo", "")}
            for o in context["rejected_outputs"][:5]
        ],
        "recent_errors_in_logs": [
            {"agent": r.get("agent_name", ""), "summary": r.get("summary", ""), "at": r.get("finished_at", "")}
            for r in context["recent_error_logs"][:5]
        ],
    }

    return f"""あなたは複数のAIエージェントとWebサービスを束ねる「統括エージェント（フェーズ1）」です。
ユーザー（マスター）が朝30秒で全体状況を把握し、今日判断すべきことを即決できるよう、以下の稼働データから簡潔で実務的な日本語ブリーフィングを作成してください。

【収集データ (JSON)】
{json.dumps(compact_ctx, ensure_ascii=False, indent=2)}

【出力ルール】
1. 必ず以下のJSONオブジェクト形式のみで出力すること（余計な前置き禁止）。
2. health_level は必ず "正常" / "要注意" / "要即時対応" のいずれかにする。
3. priority_actions は最大4件、優先度が高い順（"高" / "中" / "低"）に並べる。
4. 事実ベースで簡潔に書き、推測や架空のエラーは作らないこと。

```json
{{
  "health_level": "正常 | 要注意 | 要即時対応",
  "title": "統括ブリーフィング（YYYY/MM/DD 朝）など短い見出し",
  "executive_summary": "3〜4行で全体の稼働状況・メール・承認待ちの要点を要約",
  "priority_actions": [
    {{
      "priority": "高 | 中 | 低",
      "target": "対象エージェント名またはメール/成果物名",
      "reason": "なぜ確認・判断が必要か（1文）",
      "recommended_action": "マスターが取るべき具体的アクション（1文）"
    }}
  ]
}}
```
"""


def _send_briefing_email(briefing: Dict[str, Any], engine: str) -> Tuple[bool, str]:
    smtp_host = os.getenv("SMTP_HOST", "mail1061.conoha.ne.jp").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "465"))
    smtp_user = os.getenv("SMTP_USER", "").strip()
    smtp_pass = os.getenv("SMTP_PASSWORD", "").strip()
    admin_email = os.getenv("ADMIN_EMAIL", "t1738315@gmail.com").strip()

    if not smtp_user or not smtp_pass:
        return False, "SMTP未設定のためメール送信スキップ"

    health = briefing["health_level"]
    subject = f"【統括ブリーフィング:{health}】{briefing['title']}"
    actions = briefing.get("priority_actions", [])

    text_lines = [
        f"総合判定: {health}（エンジン: {engine}）",
        "",
        "■ 全体サマリー",
        briefing["executive_summary"],
        "",
        "■ 今日マスターが判断すべきこと",
    ]
    for i, act in enumerate(actions, 1):
        text_lines.append(
            f"{i}. [{act.get('priority', '中')}] {act.get('target', '')}\n"
            f"   理由: {act.get('reason', '')}\n"
            f"   推奨アクション: {act.get('recommended_action', '')}"
        )
    text_lines.append("\nダッシュボード: https://ojuken-navi.com/agents/")

    actions_html = "".join(
        f"""
        <div style="background:#fff;border:1px solid #e2e8f0;border-left:4px solid {'#dc2626' if a.get('priority')=='高' else '#f59e0b' if a.get('priority')=='中' else '#16a34a'};padding:10px 12px;border-radius:6px;margin-bottom:8px;">
          <div style="font-weight:bold;color:#0f172a;">[{a.get('priority','中')}] {a.get('target','')}</div>
          <div style="font-size:13px;color:#475569;margin-top:4px;">{a.get('reason','')}</div>
          <div style="font-size:13px;color:#1d4ed8;margin-top:4px;"><strong>推奨:</strong> {a.get('recommended_action','')}</div>
        </div>
        """
        for a in actions
    )

    badge_bg = "#dc2626" if health == "要即時対応" else "#d97706" if health == "要注意" else "#16a34a"
    html_body = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f8fafc;padding:16px;color:#0f172a;">
  <div style="max-width:660px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
    <div style="background:#0f172a;color:#fff;padding:16px 20px;">
      <span style="display:inline-block;background:{badge_bg};color:#fff;font-size:12px;font-weight:bold;padding:2px 10px;border-radius:999px;">{health}</span>
      <h2 style="margin:8px 0 0;font-size:18px;">{briefing['title']}</h2>
    </div>
    <div style="padding:18px 20px;">
      <p style="white-space:pre-line;font-size:14px;line-height:1.6;margin-top:0;">{briefing['executive_summary']}</p>
      <h3 style="font-size:15px;margin:18px 0 10px;">今日マスターが判断すべきこと</h3>
      {actions_html}
      <p style="margin-top:18px;text-align:center;">
        <a href="https://ojuken-navi.com/agents/" style="display:inline-block;background:#2563eb;color:#fff;text-decoration:none;padding:10px 18px;border-radius:8px;font-weight:bold;font-size:14px;">統制ダッシュボードを開く</a>
      </p>
    </div>
  </div>
</body></html>"""

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = Header(subject, "utf-8")
        msg["From"] = f"{Header('AI統括エージェント', 'utf-8')} <{smtp_user}>"
        msg["To"] = admin_email
        msg.attach(MIMEText("\n".join(text_lines), "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))

        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL(smtp_host, smtp_port, context=ctx, timeout=15) as server:
            server.login(smtp_user, smtp_pass)
            server.sendmail(smtp_user, [admin_email], msg.as_string())
        return True, f"{admin_email} へ送信完了"
    except Exception as e:
        return False, f"メール送信失敗: {e}"


def run_supervisor_briefing(
    storage: Optional[DashboardStorage] = None,
    mail_watcher: Optional[GmailMailWatcher] = None,
    registry_path: Optional[Path] = None,
    send_email: Optional[bool] = None,
    sync_mail_first: bool = True,
) -> Dict[str, Any]:
    """統括エージェント（フェーズ1）のブリーフィング収集・要約・保存を実行"""
    _load_env_cascade()

    reg_path = registry_path or Path(
        os.getenv("AGENT_REGISTRY_PATH", str(REPO_ROOT / "knowledge" / "agent_registry.md"))
    )
    db_path = Path(os.getenv("DASHBOARD_DB_PATH", str(BASE_DIR / "data" / "dashboard.db")))

    st = storage or DashboardStorage(db_path)
    mw = mail_watcher or GmailMailWatcher(st)

    # 1. Gmail が設定済みなら最新メールを同期
    mail_sync_result = None
    if sync_mail_first and mw.is_configured():
        mail_sync_result = mw.sync_now()

    # 2. 全エージェント状況の横断収集
    registry = parse_agent_registry(reg_path)
    live_map = collect_vps_live_status()
    runtime_map = st.get_all_runtimes()
    latest_run_map = st.get_latest_run_by_agent()

    merged_agents: List[Dict[str, Any]] = []
    for ag in registry["agents"]:
        aid = ag["id"]
        live = live_map.get(aid, {})
        rt = runtime_map.get(aid, {})
        latest = latest_run_map.get(aid, {})
        eff_status = rt.get("status_override") or live.get("status") or ag["registry_status"]
        merged_agents.append(
            {
                **ag,
                "status": eff_status,
                "last_run_at": rt.get("last_run_at") or live.get("last_run_at") or latest.get("finished_at") or "—",
                "next_run_at": rt.get("next_run_at") or live.get("next_run_at") or latest.get("next_run_at") or ag["schedule"],
                "last_message": rt.get("last_message") or live.get("log_excerpt") or live.get("detail") or latest.get("summary") or "",
            }
        )

    outputs = st.list_outputs(limit=100)
    run_logs = st.list_run_logs(limit=40)
    mails = st.list_mail_alerts(limit=50)
    tour_requests = st.list_tour_requests(limit=50)

    error_agents = [a for a in merged_agents if a["status"] == "エラー"]
    active_agents = [a for a in merged_agents if a["status"] == "稼働中"]
    unread_mails = [m for m in mails if int(m.get("is_read", 0)) == 0]
    pending_tour_requests = [t for t in tour_requests if t.get("status") == "未対応"]
    pending_outputs = [o for o in outputs if o.get("review_status") == "未確認"]
    rejected_outputs = [o for o in outputs if o.get("review_status") == "差し戻し"]
    recent_error_logs = [r for r in run_logs if r.get("status") == "error"]

    counts = {
        "total": len(merged_agents),
        "active": len(active_agents),
        "stopped": sum(1 for a in merged_agents if a["status"] == "停止"),
        "error": len(error_agents),
        "planned": sum(1 for a in merged_agents if a["status"] == "構想中"),
        "pending_tour_requests": len(pending_tour_requests),
        "unread_mails": len(unread_mails),
        "pending_outputs": len(pending_outputs),
        "rejected_outputs": len(rejected_outputs),
    }

    context = {
        "timestamp": now_jst_iso(),
        "counts": counts,
        "error_agents": error_agents,
        "active_agents": active_agents,
        "pending_tour_requests": pending_tour_requests,
        "unread_mails": unread_mails,
        "pending_outputs": pending_outputs,
        "rejected_outputs": rejected_outputs,
        "recent_error_logs": recent_error_logs,
    }

    # 3. Gemini AI 要約（失敗・未設定時はルールベースへ安全にフォールバック）
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    ai_res = _call_gemini_json(_build_gemini_prompt(context), api_key)
    if ai_res:
        briefing_data, engine = ai_res
        if briefing_data.get("health_level") not in ("正常", "要注意", "要即時対応"):
            briefing_data["health_level"] = "要注意" if (error_agents or unread_mails) else "正常"
        if not isinstance(briefing_data.get("priority_actions"), list):
            briefing_data["priority_actions"] = []
    else:
        briefing_data = _build_rule_based_briefing(context)
        engine = "rule_based"

    # 4. SQLite 保存（briefings + run_logs + outputs）
    saved = st.add_briefing(
        health_level=briefing_data["health_level"],
        title=briefing_data.get("title") or f"統括ブリーフィング ({datetime.now(JST).strftime('%Y/%m/%d %H:%M')})",
        executive_summary=briefing_data["executive_summary"],
        priority_actions_json=json.dumps(briefing_data.get("priority_actions", []), ensure_ascii=False),
        engine=engine,
        stats_json=json.dumps(counts, ensure_ascii=False),
    )

    next_morning = (datetime.now(JST) + timedelta(days=1)).strftime("%Y-%m-%d 07:30 (JST)")
    st.add_run_log(
        agent_id="supervisor-agent",
        agent_name="AI統括エージェント（フェーズ1）",
        status="success",
        summary=f"[{saved['health_level']}] {briefing_data['executive_summary'].splitlines()[0][:140]} (engine={engine})",
        next_run_at=next_morning,
    )

    # メール配信（オプション）
    if send_email is None:
        send_email = os.getenv("SUPERVISOR_SEND_EMAIL", "false").strip().lower() in ("1", "true", "yes")
    email_sent, email_note = (False, "送信オフ")
    if send_email:
        email_sent, email_note = _send_briefing_email(briefing_data, engine)

    return {
        "ok": True,
        "briefing": {
            **saved,
            "priority_actions": briefing_data.get("priority_actions", []),
            "stats": counts,
        },
        "engine": engine,
        "mail_sync": mail_sync_result,
        "email_sent": email_sent,
        "email_note": email_note,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="フェーズ1 AI統括エージェント（統合ブリーフィング生成）")
    parser.add_argument("--send-email", action="store_true", help="ブリーフィングを管理者メールへも送信")
    parser.add_argument("--no-email", action="store_true", help="メール送信を行わずダッシュボード保存のみ")
    parser.add_argument("--skip-mail-sync", action="store_true", help="Gmail同期をスキップ")
    args = parser.parse_args()

    flag_email: Optional[bool] = None
    if args.send_email:
        flag_email = True
    elif args.no_email:
        flag_email = False

    res = run_supervisor_briefing(send_email=flag_email, sync_mail_first=not args.skip_mail_sync)
    print(f"[OK] Supervisor briefing generated ({res['engine']}): {res['briefing']['health_level']}")
    print(res["briefing"]["executive_summary"])
    if res["email_note"]:
        print(f"[Mail] {res['email_note']}")
