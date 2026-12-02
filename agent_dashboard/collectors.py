#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
エージェント台帳パーサー & ConoHa VPS ライブ状態コレクター (collectors.py)

役割:
1. knowledge/agent_registry.md 内の YAML 台帳ブロックを読み込み、全エージェント定義を取得
2. ConoHa VPS 上で稼働している場合、systemd サービス状態・crontab・実行ログを自動収集
3. cron 式から次回実行予定日時（JST）を自動計算
"""

from __future__ import annotations

import os
import re
import platform
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

try:
    from croniter import croniter
except ImportError:
    croniter = None

JST = timezone(timedelta(hours=9))

# VPS上の既知 systemd サービス名・cron キーワードとのマッピング
VPS_SERVICE_MAP: Dict[str, Dict[str, Any]] = {
    "datasearchhub": {
        "systemd": ["datasearchhub.service", "datasearchhub"],
        "health_url": "http://127.0.0.1:8000/",
    },
    "fx-support-app": {
        "systemd": ["fx_support_app.service", "fx-support-app.service", "fx_support.service"],
        "cron_keywords": ["fx_support_app", "fx_support"],
    },
    "manual-integrity-auditor": {
        "cron_keywords": ["audit_manual_integrity.py"],
        "log_candidates": [
            "/var/log/audit_manual_integrity.log",
            "/root/ai-menter/logs/audit_manual_integrity.log",
            "/root/logs/audit_manual_integrity.log",
        ],
    },
    "agent-control-dashboard": {
        "systemd": ["agent-dashboard.service"],
    },
    "supervisor-agent": {
        "systemd": ["agent-supervisor.timer"],
    },
}


def now_jst_iso() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S")


def normalize_status(raw_status: str) -> str:
    """台帳や外部ログのステータス文字列を UI 標準の 4 区分へ正規化"""
    s = (raw_status or "").strip().lower()
    if any(k in s for k in ("エラー", "error", "failed", "fail", "異常")):
        return "エラー"
    if any(k in s for k in ("稼働", "active", "running", "ok", "success")):
        return "稼働中"
    if any(k in s for k in ("構想", "planned", "draft", "conceptual")):
        return "構想中"
    if any(k in s for k in ("停止", "stopped", "inactive", "dead", "disabled", "廃止")):
        return "停止"
    return "停止"


def parse_agent_registry(registry_path: Path) -> Dict[str, Any]:
    """knowledge/agent_registry.md から YAML ブロックを抽出してパースする"""
    if not registry_path.exists():
        return {"updated_at": "", "agents": []}

    content = registry_path.read_text(encoding="utf-8")
    yaml_blocks = re.findall(r"```yaml\s*\r?\n(.*?)\r?\n```", content, flags=re.DOTALL)
    if not yaml_blocks:
        return {"updated_at": "", "agents": []}

    # 最初の YAML ブロックを正とする
    parsed = yaml.safe_load(yaml_blocks[0]) or {}
    agents_raw = parsed.get("agents", []) or []

    agents: List[Dict[str, Any]] = []
    for item in agents_raw:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        agents.append(
            {
                "id": str(item["id"]),
                "name": str(item.get("name", item["id"])),
                "domain": str(item.get("domain", "")),
                "location": str(item.get("location", "")),
                "location_group": _classify_location(str(item.get("location", ""))),
                "schedule": str(item.get("schedule", "")),
                "output": str(item.get("output", "")),
                "registry_status": normalize_status(str(item.get("status", "停止"))),
            }
        )

    return {
        "registry_version": str(parsed.get("registry_version", "1.0")),
        "updated_at": str(parsed.get("updated_at", "")),
        "agents": agents,
    }


def _classify_location(location: str) -> str:
    loc = location.lower()
    if "vps" in loc and "vps外" not in loc:
        return "VPS"
    if "ローカル" in loc or "local" in loc:
        return "ローカル"
    if "wing" in loc:
        return "ConoHa WING"
    if "render" in loc:
        return "Render"
    return "その他"


def _run_cmd(cmd: List[str], timeout: int = 3) -> Optional[str]:
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()
        return None
    except Exception:
        return None


def _check_systemd_service(service_names: List[str]) -> Optional[Dict[str, Any]]:
    """Linux 上で systemd サービスの状態と起動時刻を確認する"""
    if platform.system().lower() != "linux":
        return None

    for svc in service_names:
        load_state = _run_cmd(["systemctl", "show", svc, "-p", "LoadState", "--value"])
        if not load_state or load_state == "not-found":
            continue

        active_state = _run_cmd(["systemctl", "is-active", svc]) or "unknown"
        timestamp = _run_cmd(
            ["systemctl", "show", svc, "-p", "ActiveEnterTimestamp", "--value"]
        )
        if active_state == "active":
            status = "稼働中"
        elif active_state in ("failed", "deactivating"):
            status = "エラー"
        else:
            status = "停止"

        return {
            "service_name": svc,
            "status": status,
            "active_state": active_state,
            "active_since": timestamp or "",
            "next_run_at": (
                "毎朝 07:30 (JST / systemd timer)"
                if svc.endswith(".timer") and status == "稼働中"
                else "常時稼働（リクエスト応答）" if status == "稼働中" else "停止中"
            ),
        }
    return None


def _read_crontab_lines() -> List[str]:
    if platform.system().lower() != "linux":
        return []
    lines: List[str] = []
    out = _run_cmd(["crontab", "-l"])
    if out:
        lines.extend(out.splitlines())
    cron_d = Path("/etc/cron.d")
    if cron_d.exists():
        for p in sorted(cron_d.iterdir()):
            if p.is_file():
                try:
                    lines.extend(p.read_text(encoding="utf-8", errors="ignore").splitlines())
                except Exception:
                    pass
    return [ln.strip() for ln in lines if ln.strip() and not ln.strip().startswith("#")]


def _next_run_from_cron_expr(expr: str) -> Optional[str]:
    if not croniter:
        return None
    try:
        base = datetime.now(JST)
        itr = croniter(expr, base)
        nxt = itr.get_next(datetime)
        return nxt.strftime("%Y-%m-%d %H:%M") + " (JST)"
    except Exception:
        return None


def _find_cron_info(keywords: List[str], cron_lines: List[str]) -> Optional[Dict[str, str]]:
    for line in cron_lines:
        if any(kw in line for kw in keywords):
            parts = line.split()
            if len(parts) >= 6:
                cron_expr = " ".join(parts[:5])
                next_run = _next_run_from_cron_expr(cron_expr)
                return {
                    "cron_expr": cron_expr,
                    "cron_line": line,
                    "next_run_at": next_run or f"cron ({cron_expr})",
                }
    return None


def _inspect_log_file(candidates: List[str]) -> Optional[Dict[str, str]]:
    for p_str in candidates:
        p = Path(p_str)
        if p.exists() and p.is_file():
            try:
                mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=JST).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                tail_lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()[-10:]
                tail_text = "\n".join(tail_lines)
                has_err = any(
                    tok in tail_text.lower()
                    for tok in ("traceback", "[error]", "exception", "失敗", "fatal")
                )
                return {
                    "log_path": str(p),
                    "last_run_at": mtime,
                    "has_error": "true" if has_err else "false",
                    "excerpt": tail_lines[-1][:180] if tail_lines else "",
                }
            except Exception:
                pass
    return None


def collect_vps_live_status() -> Dict[str, Dict[str, Any]]:
    """
    VPS 上で稼働中であれば、既知エージェントの systemd / crontab / ログ実態を収集。
    ローカル Windows 等で動作している場合は空の情報を安全に返す。
    """
    is_linux = platform.system().lower() == "linux"
    if not is_linux:
        return {}

    cron_lines = _read_crontab_lines()
    collected: Dict[str, Dict[str, Any]] = {}

    for agent_id, spec in VPS_SERVICE_MAP.items():
        info: Dict[str, Any] = {"source": "vps_live"}

        if "systemd" in spec:
            svc_info = _check_systemd_service(spec["systemd"])
            if svc_info:
                info["status"] = svc_info["status"]
                info["next_run_at"] = svc_info["next_run_at"]
                info["detail"] = f"systemd:{svc_info['service_name']} ({svc_info['active_state']})"
                if svc_info.get("active_since"):
                    info["last_run_at"] = svc_info["active_since"]

        if "cron_keywords" in spec:
            cron_info = _find_cron_info(spec["cron_keywords"], cron_lines)
            if cron_info:
                info["cron_expr"] = cron_info["cron_expr"]
                info["next_run_at"] = cron_info["next_run_at"]
                info.setdefault("status", "稼働中")
                prev_detail = info.get("detail", "")
                cron_note = f"cron: {cron_info['cron_expr']}"
                info["detail"] = f"{prev_detail} / {cron_note}".strip(" /")

        if "log_candidates" in spec:
            log_info = _inspect_log_file(spec["log_candidates"])
            if log_info:
                info["last_run_at"] = log_info["last_run_at"]
                info["log_excerpt"] = log_info["excerpt"]
                if log_info["has_error"] == "true":
                    info["status"] = "エラー"

        if len(info) > 1:
            collected[agent_id] = info

    return collected
