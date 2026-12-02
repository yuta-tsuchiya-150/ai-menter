#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AIエージェント統制ダッシュボード FastAPI バックエンド (app.py)

起動例:
  uvicorn app:app --host 127.0.0.1 --port 8010
"""

from __future__ import annotations

import json
import os
import secrets
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from collectors import collect_vps_live_status, now_jst_iso, parse_agent_registry
from mail_watcher import GmailMailWatcher, classify_category
from storage import DashboardStorage
from supervisor_agent import run_supervisor_briefing

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent
STATIC_DIR = BASE_DIR / "static"

load_dotenv(BASE_DIR / ".env")
load_dotenv(REPO_ROOT / ".env")

REGISTRY_PATH = Path(
    os.getenv("AGENT_REGISTRY_PATH", str(REPO_ROOT / "knowledge" / "agent_registry.md"))
)
DB_PATH = Path(os.getenv("DASHBOARD_DB_PATH", str(BASE_DIR / "data" / "dashboard.db")))
DASHBOARD_USER = os.getenv("DASHBOARD_USER", "").strip()
DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD", "").strip()

storage = DashboardStorage(DB_PATH)
mail_watcher = GmailMailWatcher(storage)
security = HTTPBasic(auto_error=False)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    mail_watcher.start_background_polling()
    try:
        yield
    finally:
        mail_watcher.stop_background_polling()


app = FastAPI(
    title="AIエージェント統制ダッシュボード",
    version="1.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def verify_auth(credentials: Optional[HTTPBasicCredentials] = Depends(security)) -> None:
    """DASHBOARD_USER / DASHBOARD_PASSWORD が .env に設定されている場合のみ Basic 認証を要求"""
    if not DASHBOARD_USER or not DASHBOARD_PASSWORD:
        return
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": 'Basic realm="AI Agent Dashboard"'},
        )
    ok_user = secrets.compare_digest(credentials.username.encode("utf-8"), DASHBOARD_USER.encode("utf-8"))
    ok_pass = secrets.compare_digest(credentials.password.encode("utf-8"), DASHBOARD_PASSWORD.encode("utf-8"))
    if not (ok_user and ok_pass):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": 'Basic realm="AI Agent Dashboard"'},
        )


# ---------- Pydantic Models ----------
class AgentUpdatePayload(BaseModel):
    status_override: Optional[str] = Field(default=None, description="稼働中 / 停止 / エラー / 構想中 / 空文字(自動)")
    last_run_at: Optional[str] = None
    next_run_at: Optional[str] = None
    last_message: Optional[str] = None


class RunLogCreatePayload(BaseModel):
    agent_id: str = Field(..., min_length=1, max_length=100)
    agent_name: Optional[str] = None
    status: str = Field(..., description="success / error / running")
    summary: str = Field(default="", max_length=1000)
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    next_run_at: str = Field(default="", max_length=120)
    # 同時にアウトプットも登録したい場合
    output_title: Optional[str] = None
    output_summary: Optional[str] = None
    output_link_url: Optional[str] = None


class OutputCreatePayload(BaseModel):
    agent_id: str = Field(..., min_length=1, max_length=100)
    agent_name: Optional[str] = None
    title: str = Field(..., min_length=1, max_length=200)
    summary: str = Field(default="", max_length=2000)
    link_url: str = Field(default="", max_length=1000)
    review_status: str = Field(default="未確認")
    master_memo: str = Field(default="", max_length=2000)


class OutputReviewPayload(BaseModel):
    review_status: str = Field(..., description="未確認 / 承認 / 保留 / 差し戻し")
    master_memo: str = Field(default="", max_length=2000)


class MailIngestPayload(BaseModel):
    message_id: Optional[str] = None
    sender: str = Field(..., min_length=1, max_length=300)
    subject: str = Field(..., min_length=1, max_length=400)
    snippet: str = Field(default="", max_length=2000)
    received_at: Optional[str] = None
    category: Optional[str] = None
    source: str = Field(default="agent_webhook", max_length=80)


class MailReadPayload(BaseModel):
    is_read: bool = True


class SupervisorRunPayload(BaseModel):
    send_email: bool = False
    sync_mail_first: bool = True


# ---------- Helper ----------
def _build_merged_agents() -> Dict[str, Any]:
    registry = parse_agent_registry(REGISTRY_PATH)
    live_map = collect_vps_live_status()
    runtime_map = storage.get_all_runtimes()
    latest_run_map = storage.get_latest_run_by_agent()

    merged: List[Dict[str, Any]] = []
    for ag in registry["agents"]:
        aid = ag["id"]
        live = live_map.get(aid, {})
        rt = runtime_map.get(aid, {})
        latest = latest_run_map.get(aid, {})

        # ステータス優先順: 手動/Webhookランタイム > VPS実機ライブ状態 > 台帳記載
        effective_status = (
            rt.get("status_override")
            or live.get("status")
            or ag["registry_status"]
        )

        # 最終実行日時
        last_run_at = (
            rt.get("last_run_at")
            or live.get("last_run_at")
            or latest.get("finished_at")
            or latest.get("started_at")
            or "—"
        )

        # 次回予定
        next_run_at = (
            rt.get("next_run_at")
            or live.get("next_run_at")
            or latest.get("next_run_at")
            or _infer_default_next_run(ag["schedule"], effective_status)
        )

        last_message = (
            rt.get("last_message")
            or live.get("log_excerpt")
            or live.get("detail")
            or latest.get("summary")
            or ""
        )

        merged.append(
            {
                **ag,
                "status": effective_status,
                "last_run_at": last_run_at,
                "next_run_at": next_run_at,
                "last_message": last_message,
                "vps_live_detail": live.get("detail", ""),
                "cron_expr": live.get("cron_expr", ""),
                "has_override": bool(rt.get("status_override")),
            }
        )

    counts = {
        "total": len(merged),
        "active": sum(1 for a in merged if a["status"] == "稼働中"),
        "stopped": sum(1 for a in merged if a["status"] == "停止"),
        "error": sum(1 for a in merged if a["status"] == "エラー"),
        "planned": sum(1 for a in merged if a["status"] == "構想中"),
    }

    return {
        "registry_updated_at": registry.get("updated_at", ""),
        "vps_live_detected": bool(live_map),
        "agents": merged,
        "counts": counts,
    }


def _infer_default_next_run(schedule_text: str, status_val: str) -> str:
    if status_val == "停止":
        return "停止中"
    if status_val == "構想中":
        return "未定（構想中）"
    if "常時" in schedule_text:
        return "常時稼働（24時間365日）"
    if "オンデマンド" in schedule_text:
        return "オンデマンド実行"
    if "cron" in schedule_text.lower() or "定期" in schedule_text:
        return "VPS cron 定期実行"
    return "—"


def _resolve_agent_name(agent_id: str, provided_name: Optional[str]) -> str:
    if provided_name:
        return provided_name
    registry = parse_agent_registry(REGISTRY_PATH)
    for ag in registry["agents"]:
        if ag["id"] == agent_id:
            return ag["name"]
    return agent_id


# ---------- Routes ----------
@app.get("/", dependencies=[Depends(verify_auth)])
def serve_index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "timestamp": now_jst_iso(),
        "registry_exists": REGISTRY_PATH.exists(),
    }


def _hydrate_briefings(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    hydrated: List[Dict[str, Any]] = []
    for r in rows:
        try:
            actions = json.loads(r.get("priority_actions_json") or "[]")
        except Exception:
            actions = []
        try:
            stats = json.loads(r.get("stats_json") or "{}")
        except Exception:
            stats = {}
        hydrated.append({**r, "priority_actions": actions, "stats": stats})
    return hydrated


@app.get("/api/overview", dependencies=[Depends(verify_auth)])
def get_overview():
    merged_data = _build_merged_agents()
    outputs = storage.list_outputs(limit=100)
    run_logs = storage.list_run_logs(limit=40)
    mail_alerts = storage.list_mail_alerts(limit=50)
    unread_mails = storage.count_unread_mail_alerts()
    briefings = _hydrate_briefings(storage.list_briefings(limit=5))

    pending_reviews = sum(1 for o in outputs if o["review_status"] == "未確認")
    return {
        "generated_at": now_jst_iso(),
        "auth_enabled": bool(DASHBOARD_USER and DASHBOARD_PASSWORD),
        "registry_path": str(REGISTRY_PATH),
        "registry_updated_at": merged_data["registry_updated_at"],
        "vps_live_detected": merged_data["vps_live_detected"],
        "counts": {
            **merged_data["counts"],
            "outputs_total": len(outputs),
            "pending_reviews": pending_reviews,
            "unread_mails": unread_mails,
            "mails_total": len(mail_alerts),
        },
        "agents": merged_data["agents"],
        "outputs": outputs,
        "run_logs": run_logs,
        "mail_alerts": mail_alerts,
        "mail_watcher": mail_watcher.get_status(),
        "latest_briefing": briefings[0] if briefings else None,
        "briefings": briefings,
    }


@app.post("/api/refresh", dependencies=[Depends(verify_auth)])
def refresh_overview():
    return get_overview()


@app.patch("/api/agents/{agent_id}", dependencies=[Depends(verify_auth)])
def update_agent_runtime(agent_id: str, payload: AgentUpdatePayload):
    try:
        updated = storage.upsert_runtime(
            agent_id=agent_id,
            status_override=payload.status_override,
            last_run_at=payload.last_run_at,
            next_run_at=payload.next_run_at,
            last_message=payload.last_message,
        )
        return {"ok": True, "runtime": updated}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/runs", dependencies=[Depends(verify_auth)])
def create_run_log(payload: RunLogCreatePayload):
    try:
        resolved_name = _resolve_agent_name(payload.agent_id, payload.agent_name)
        log = storage.add_run_log(
            agent_id=payload.agent_id,
            agent_name=resolved_name,
            status=payload.status,
            summary=payload.summary,
            started_at=payload.started_at,
            finished_at=payload.finished_at,
            next_run_at=payload.next_run_at,
        )
        created_output = None
        if payload.output_title:
            created_output = storage.add_output(
                agent_id=payload.agent_id,
                agent_name=resolved_name,
                title=payload.output_title,
                summary=payload.output_summary or payload.summary,
                link_url=payload.output_link_url or "",
            )
        return {"ok": True, "run_log": log, "output": created_output}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/outputs", dependencies=[Depends(verify_auth)])
def create_output(payload: OutputCreatePayload):
    try:
        resolved_name = _resolve_agent_name(payload.agent_id, payload.agent_name)
        item = storage.add_output(
            agent_id=payload.agent_id,
            agent_name=resolved_name,
            title=payload.title,
            summary=payload.summary,
            link_url=payload.link_url,
            review_status=payload.review_status,
            master_memo=payload.master_memo,
        )
        return {"ok": True, "output": item}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.patch("/api/outputs/{output_id}/review", dependencies=[Depends(verify_auth)])
def review_output(output_id: int, payload: OutputReviewPayload):
    try:
        updated = storage.update_output_review(
            output_id=output_id,
            review_status=payload.review_status,
            master_memo=payload.master_memo,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not updated:
        raise HTTPException(status_code=404, detail="Output not found")
    return {"ok": True, "output": updated}


@app.delete("/api/outputs/{output_id}", dependencies=[Depends(verify_auth)])
def delete_output(output_id: int):
    ok = storage.delete_output(output_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Output not found")
    return {"ok": True}


# ---------- Mail Alert Routes (t1738315@gmail.com) ----------
@app.post("/api/mail/sync", dependencies=[Depends(verify_auth)])
def sync_gmail_now():
    result = mail_watcher.sync_now()
    return {
        **result,
        "mail_watcher": mail_watcher.get_status(),
        "unread_mails": storage.count_unread_mail_alerts(),
    }


@app.post("/api/mail/ingest", dependencies=[Depends(verify_auth)])
def ingest_mail_alert(payload: MailIngestPayload):
    msg_id = payload.message_id or f"webhook-{uuid.uuid4().hex}"
    cat = payload.category or classify_category(payload.subject, payload.sender, payload.snippet)
    inserted = storage.upsert_mail_alert(
        message_id=msg_id,
        sender=payload.sender,
        subject=payload.subject,
        snippet=payload.snippet,
        received_at=payload.received_at,
        category=cat,
        source=payload.source,
        matched_keyword="webhook",
    )
    return {
        "ok": True,
        "inserted": inserted,
        "unread_mails": storage.count_unread_mail_alerts(),
    }


@app.patch("/api/mail/{alert_id}/read", dependencies=[Depends(verify_auth)])
def mark_mail_read(alert_id: int, payload: MailReadPayload):
    updated = storage.mark_mail_alert_read(alert_id, is_read=payload.is_read)
    if not updated:
        raise HTTPException(status_code=404, detail="Mail alert not found")
    return {"ok": True, "mail_alert": updated}


@app.post("/api/mail/read-all", dependencies=[Depends(verify_auth)])
def mark_all_mails_read():
    count = storage.mark_all_mail_alerts_read()
    return {"ok": True, "marked_count": count}


@app.post("/api/mail/{alert_id}/to-output", dependencies=[Depends(verify_auth)])
def promote_mail_to_output(alert_id: int):
    alerts = storage.list_mail_alerts(limit=200)
    target = next((m for m in alerts if m["id"] == alert_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Mail alert not found")
    output = storage.add_output(
        agent_id="gmail-mail-watcher",
        agent_name=f"メール通知 ({target['category']})",
        title=target["subject"],
        summary=f"送信元: {target['sender']}\n受信日時: {target['received_at']}\n\n{target['snippet']}",
        link_url="https://mail.google.com/mail/u/0/#inbox",
        review_status="未確認",
    )
    storage.mark_mail_alert_read(alert_id, is_read=True)
    return {"ok": True, "output": output}


# ---------- Supervisor Agent (Phase 1) ----------
@app.post("/api/supervisor/run", dependencies=[Depends(verify_auth)])
def trigger_supervisor(payload: Optional[SupervisorRunPayload] = None):
    opts = payload or SupervisorRunPayload()
    result = run_supervisor_briefing(
        storage=storage,
        mail_watcher=mail_watcher,
        registry_path=REGISTRY_PATH,
        send_email=opts.send_email,
        sync_mail_first=opts.sync_mail_first,
    )
    return result
