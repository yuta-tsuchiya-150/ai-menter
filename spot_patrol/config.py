#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
設定ローダー (config.py)
.env と targets.json を読み込み、実行設定オブジェクトを生成します。
ConoHa VPS 上の既存プロジェクト .env（agent_dashboard / Data_search_engine / fx_support_app）から
未設定の Gmail アプリパスワード・Gemini API キーを自動補完します。
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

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


_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _parse_env_file_safely(path: Path) -> Dict[str, str]:
    """
    BOM・コメント・非KEY=VALUE行を警告なしで安全にスキップする .env パーサー。
    他プロジェクトの .env に書かれた複数行・注釈行で python-dotenv が警告を出すのを防ぐ。
    """
    result: Dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        return result

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not _ENV_KEY_RE.match(key):
            continue
        if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
            val = val[1:-1]
        result[key] = val
    return result


def _load_merged_env() -> Dict[str, str]:
    """
    優先順位付きで非空の環境変数のみマージする:
    1. プロセス環境変数 (os.environ)
    2. spot_patrol/.env
    3. ai-menter/.env
    4. agent_dashboard/.env (GMAIL_APP_PASSWORD / GEMINI_API_KEY 等)
    5. VPS 上の他プロジェクト .env (Data_search_engine / fx_support_app の GEMINI_API_KEY 等)
    """
    merged: Dict[str, str] = {}
    candidates = [
        BASE_DIR / ".env",
        REPO_ROOT / ".env",
        REPO_ROOT / "agent_dashboard" / ".env",
        Path("/root/ojuken_project/Data_search_engine/.env"),
        Path("/root/fx_support_app/.env"),
    ]
    for path in candidates:
        if not path.exists():
            continue
        raw_vals = _parse_env_file_safely(path)
        for k, v in raw_vals.items():
            val = str(v).strip()
            # テンプレートのプレースホルダ文言は未設定扱いにして下位の既存キーへフォールバック
            if not val or "ここに16文字" in val:
                continue
            if k not in merged:
                merged[k] = val

    # プロセス環境変数が明示指定されていれば最優先
    for k, v in os.environ.items():
        if v and str(v).strip():
            merged[k] = str(v).strip()

    return merged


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
    env = _load_merged_env()

    sa_path = _resolve_path(
        env.get("GOOGLE_SERVICE_ACCOUNT_JSON", ""),
        "credentials/service_account.json",
    )
    targets_path = _resolve_path(
        targets_override or env.get("TARGETS_FILE", ""),
        "targets.json",
    )

    # Gmail SMTP 認証は SMTP_PASSWORD -> GMAIL_APP_PASSWORD の順で自動流用
    gmail_addr = env.get("GMAIL_ADDRESS", "t1738315@gmail.com").strip()
    smtp_host = env.get("SPOT_PATROL_SMTP_HOST") or env.get("SMTP_HOST", "smtp.gmail.com")
    smtp_port_raw = env.get("SPOT_PATROL_SMTP_PORT") or env.get("SMTP_PORT", "465")
    smtp_user = env.get("SPOT_PATROL_SMTP_USER") or env.get("SMTP_USER") or gmail_addr
    smtp_password = (
        env.get("SPOT_PATROL_SMTP_PASSWORD")
        or env.get("GMAIL_APP_PASSWORD")
        or env.get("SMTP_PASSWORD")
        or ""
    ).replace(" ", "").strip()

    # agent_dashboard/.env に ConoHa SMTP が入っていても、GMAIL_APP_PASSWORD があれば Gmail SMTP を優先
    if (
        not env.get("SPOT_PATROL_SMTP_HOST")
        and env.get("GMAIL_APP_PASSWORD")
        and smtp_host != "smtp.gmail.com"
    ):
        smtp_host = "smtp.gmail.com"
        smtp_port_raw = "465"
        smtp_user = gmail_addr
        smtp_password = env.get("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()

    gemini_api_key = (
        env.get("GEMINI_API_KEY")
        or env.get("GOOGLE_API_KEY")
        or ""
    ).strip()

    # ENABLE_WEB_GEMINI_CHECK 未指定時は GEMINI_API_KEY が見つかれば自動で有効化
    raw_web_gemini = env.get("ENABLE_WEB_GEMINI_CHECK", "")
    enable_web_gemini = _as_bool(raw_web_gemini, default=bool(gemini_api_key))

    cfg = AppConfig(
        service_account_json=sa_path,
        places_api_key=env.get("GOOGLE_PLACES_API_KEY", "").strip(),
        targets_file=targets_path,
        notify_email_to=env.get("NOTIFY_EMAIL_TO", gmail_addr).strip(),
        smtp_host=smtp_host.strip(),
        smtp_port=int(smtp_port_raw.strip() or "465"),
        smtp_user=smtp_user.strip(),
        smtp_password=smtp_password,
        smtp_from_name=env.get("SMTP_FROM_NAME", "観光DB自動巡回エージェント").strip(),
        notify_when_no_changes=_as_bool(env.get("NOTIFY_WHEN_NO_CHANGES", "true"), True),
        enable_web_gemini_check=enable_web_gemini,
        gemini_api_key=gemini_api_key,
        gemini_model=env.get("GEMINI_MODEL", "gemini-flash-lite-latest").strip(),
        request_sleep_sec=float(env.get("REQUEST_SLEEP_SEC", "0.35").strip() or "0.35"),
        http_timeout_sec=int(env.get("HTTP_TIMEOUT_SEC", "12").strip() or "12"),
        log_retention_days=int(env.get("LOG_RETENTION_DAYS", "60").strip() or "60"),
        dashboard_runs_url=env.get(
            "DASHBOARD_RUNS_URL", "https://ojuken-navi.com/agents/api/runs"
        ).strip(),
        dashboard_agent_id=env.get("DASHBOARD_AGENT_ID", "spot-db-patrol").strip(),
    )
    if require_targets or targets_path.exists():
        cfg.targets = load_targets(targets_path)
    return cfg
