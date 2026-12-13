#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
設定ローダー (config.py)
.env と targets.json を読み込み、実行設定オブジェクトを生成します。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent


@dataclass
class TargetSpreadsheet:
    name: str
    spreadsheet_id: str
    area_hint: str = ""
    enabled: bool = True
    exclude_tabs: List[str] = field(default_factory=list)


@dataclass
class AppConfig:
    service_account_json: Path
    places_api_key: str
    targets_file: Path
    notify_email_to: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str
    smtp_from_name: str
    notify_when_no_changes: bool
    enable_web_gemini_check: bool
    gemini_api_key: str
    gemini_model: str
    request_sleep_sec: float
    http_timeout_sec: int
    log_retention_days: int
    dashboard_runs_url: str
    dashboard_agent_id: str
    targets: List[TargetSpreadsheet] = field(default_factory=list)


def _as_bool(val: str, default: bool = False) -> bool:
    s = (val or "").strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    return default


def _resolve_path(raw: str, default_rel: str) -> Path:
    val = (raw or "").strip() or default_rel
    p = Path(val)
    return p if p.is_absolute() else (BASE_DIR / p).resolve()


def _load_env_cascade() -> None:
    """spot_patrol/.env を最優先に読み込み、未設定の Gemini キー等は既存 .env から任意補完"""
    candidates = [
        BASE_DIR / ".env",
        REPO_ROOT / ".env",
        REPO_ROOT / "agent_dashboard" / ".env",
    ]
    for path in candidates:
        if path.exists():
            load_dotenv(path, override=False)


def load_targets(targets_path: Path) -> List[TargetSpreadsheet]:
    if not targets_path.exists():
        raise FileNotFoundError(
            f"監視対象設定ファイルが見つかりません: {targets_path}\n"
            f"targets.example.json を {targets_path.name} にコピーし、spreadsheet_id を設定してください。"
        )
    with targets_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    items = raw.get("spreadsheets") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise ValueError("targets.json の形式が不正です（spreadsheets 配列が必要です）。")

    targets: List[TargetSpreadsheet] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        sheet_id = str(entry.get("spreadsheet_id") or "").strip()
        if not name or not sheet_id:
            continue
        targets.append(
            TargetSpreadsheet(
                name=name,
                spreadsheet_id=sheet_id,
                area_hint=str(entry.get("area_hint") or "").strip(),
                enabled=bool(entry.get("enabled", True)),
                exclude_tabs=[str(t).strip() for t in (entry.get("exclude_tabs") or []) if str(t).strip()],
            )
        )
    return targets


def load_config(targets_override: str = "", require_targets: bool = True) -> AppConfig:
    _load_env_cascade()

    sa_path = _resolve_path(
        os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", ""),
        "credentials/service_account.json",
    )
    targets_path = _resolve_path(
        targets_override or os.getenv("TARGETS_FILE", ""),
        "targets.json",
    )

    cfg = AppConfig(
        service_account_json=sa_path,
        places_api_key=os.getenv("GOOGLE_PLACES_API_KEY", "").strip(),
        targets_file=targets_path,
        notify_email_to=os.getenv("NOTIFY_EMAIL_TO", "t1738315@gmail.com").strip(),
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com").strip(),
        smtp_port=int(os.getenv("SMTP_PORT", "465").strip() or "465"),
        smtp_user=os.getenv("SMTP_USER", "t1738315@gmail.com").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip(),
        smtp_from_name=os.getenv("SMTP_FROM_NAME", "観光DB自動巡回エージェント").strip(),
        notify_when_no_changes=_as_bool(os.getenv("NOTIFY_WHEN_NO_CHANGES", "true"), True),
        enable_web_gemini_check=_as_bool(os.getenv("ENABLE_WEB_GEMINI_CHECK", "false"), False),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip(),
        request_sleep_sec=float(os.getenv("REQUEST_SLEEP_SEC", "0.35").strip() or "0.35"),
        http_timeout_sec=int(os.getenv("HTTP_TIMEOUT_SEC", "12").strip() or "12"),
        log_retention_days=int(os.getenv("LOG_RETENTION_DAYS", "60").strip() or "60"),
        dashboard_runs_url=os.getenv(
            "DASHBOARD_RUNS_URL", "https://ojuken-navi.com/agents/api/runs"
        ).strip(),
        dashboard_agent_id=os.getenv("DASHBOARD_AGENT_ID", "spot-db-patrol").strip(),
    )
    if require_targets or targets_path.exists():
        cfg.targets = load_targets(targets_path)
    return cfg
