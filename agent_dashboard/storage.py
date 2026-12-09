#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SQLite ストレージ層 (storage.py)

管理するテーブル:
1. agent_runtime : エージェントごとの最終実行日時・次回予定・稼働状態オーバーライド・メモ
2. run_logs      : エージェント実行ログ履歴
3. outputs       : 最新アウトプット一覧とマスターの「承認／保留／差し戻し」レビュー＆メモ
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

JST = timezone(timedelta(hours=9))

VALID_AGENT_STATUSES = {"稼働中", "停止", "エラー", "構想中"}
VALID_REVIEW_STATUSES = {"未確認", "承認", "保留", "差し戻し"}
VALID_RUN_STATUSES = {"success", "error", "running"}
VALID_TOUR_STATUSES = {"未対応", "決済URL送付済", "制作中", "納品済", "キャンセル"}


def now_jst() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S")


class DashboardStorage:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_initial_data_if_empty()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS agent_runtime (
                    agent_id TEXT PRIMARY KEY,
                    status_override TEXT DEFAULT '',
                    last_run_at TEXT DEFAULT '',
                    next_run_at TEXT DEFAULT '',
                    last_message TEXT DEFAULT '',
                    updated_at TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS run_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    agent_name TEXT DEFAULT '',
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT DEFAULT '',
                    summary TEXT DEFAULT '',
                    next_run_at TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS outputs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_id TEXT NOT NULL,
                    agent_name TEXT DEFAULT '',
                    title TEXT NOT NULL,
                    summary TEXT DEFAULT '',
                    link_url TEXT DEFAULT '',
                    review_status TEXT NOT NULL DEFAULT '未確認',
                    master_memo TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    reviewed_at TEXT DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS mail_alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message_id TEXT UNIQUE NOT NULL,
                    sender TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    snippet TEXT DEFAULT '',
                    received_at TEXT NOT NULL,
                    category TEXT DEFAULT 'エージェント・サイト関連',
                    source TEXT DEFAULT 'gmail_imap',
                    matched_keyword TEXT DEFAULT '',
                    is_read INTEGER NOT NULL DEFAULT 0,
                    read_at TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS briefings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    health_level TEXT NOT NULL DEFAULT '正常',
                    title TEXT NOT NULL,
                    executive_summary TEXT NOT NULL,
                    priority_actions_json TEXT NOT NULL DEFAULT '[]',
                    engine TEXT NOT NULL DEFAULT 'rule_based',
                    stats_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tour_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    request_id TEXT UNIQUE NOT NULL,
                    submitted_at TEXT NOT NULL,
                    itinerary_days TEXT DEFAULT '',
                    invoice_amount_usd TEXT DEFAULT '',
                    discount_applied INTEGER NOT NULL DEFAULT 0,
                    discount_code TEXT DEFAULT '',
                    travel_dates TEXT DEFAULT '',
                    group_size_ages TEXT DEFAULT '',
                    must_visit_interests TEXT DEFAULT '',
                    dietary_restrictions TEXT DEFAULT '',
                    preferred_language TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    ref TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT '未対応',
                    master_memo TEXT DEFAULT '',
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT DEFAULT ''
                );
                """
            )

    def _seed_initial_data_if_empty(self) -> None:
        """初回起動時に既存実績の初期アウトプット・ランタイム情報をシード"""
        with self._conn() as conn:
            output_count = conn.execute("SELECT COUNT(*) FROM outputs").fetchone()[0]
            if output_count == 0:
                seed_outputs = [
                    (
                        "antigravity-dev-ops",
                        "Antigravity 開発・運用エージェント",
                        "AIエージェント・自動化システム統合台帳 (agent_registry.md)",
                        "リポジトリ全体（AGENTS.md / scripts / knowledge）をスキャンし、稼働中5件・停止中4件・構想中5件をMarkdown＋YAML台帳に集約・GitHub同期済み。",
                        "https://github.com/yuta-tsuchiya-150/ai-menter/blob/main/knowledge/agent_registry.md",
                        "承認",
                        "台帳の初回版として確認済み。VPS側の実crontab時刻も反映していく。",
                        "2026-12-02 16:26:00",
                        "2026-12-02 16:30:00",
                    ),
                    (
                        "datasearchhub",
                        "DataSearchHub（お受験・学校情報検索アプリ）",
                        "お受験・学校情報検索Webアプリ 本番稼働エンドポイント",
                        "ConoHa VPS（Nginx + systemd: datasearchhub.service）上で24時間常時稼働中。2026-09-24にConoHa WINGから完全移行済み。",
                        "http://160.251.210.49/",
                        "承認",
                        "本番安定稼働中。",
                        "2026-12-02 09:00:00",
                        "2026-12-02 09:05:00",
                    ),
                    (
                        "manual-integrity-auditor",
                        "初心者マニュアル自動巡回・整合性監査エージェント",
                        "初心者マニュアル外部リンク＆公式ドキュメント整合性監査レポート",
                        "Render / Google AI Studio / GitHub 公式サイトと初心者マニュアルの乖離をGemini AIで照合し、ズレ検知時に管理者宛てメールを自動送信。",
                        "",
                        "未確認",
                        "",
                        "2026-12-02 07:00:00",
                        "",
                    ),
                    (
                        "custom-tour-pdf-generator",
                        "カスタムツアーPDF自動生成エージェント",
                        "浅草・上野カスタムツアー A4印刷用PDF（全5ページ・6スポット対応）",
                        "SKILL.md準拠JSONからJinja2＋Playwright ChromiumでRetina高解像度PDFを出力。ConoHa WINGポータルへの公開導線も整備済み。",
                        "http://2026091711175w334chu.conohawing.com/tours/",
                        "未確認",
                        "",
                        "2026-11-16 18:00:00",
                        "",
                    ),
                ]
                conn.executemany(
                    """
                    INSERT INTO outputs (
                        agent_id, agent_name, title, summary, link_url,
                        review_status, master_memo, created_at, reviewed_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    seed_outputs,
                )

            run_count = conn.execute("SELECT COUNT(*) FROM run_logs").fetchone()[0]
            if run_count == 0:
                seed_runs = [
                    (
                        "antigravity-dev-ops",
                        "Antigravity 開発・運用エージェント",
                        "success",
                        "2026-12-02 16:13:39",
                        "2026-12-02 16:26:50",
                        "knowledge/agent_registry.md を作成し GitHub (main) へ同期完了",
                        "オンデマンド（指示実行時）",
                        "2026-12-02 16:26:50",
                    ),
                    (
                        "datasearchhub",
                        "DataSearchHub（お受験・学校情報検索アプリ）",
                        "success",
                        "2026-12-02 00:00:00",
                        "2026-12-02 00:00:01",
                        "systemd (datasearchhub.service) 常時稼働中",
                        "常時稼働（24時間365日）",
                        "2026-12-02 00:00:01",
                    ),
                    (
                        "manual-integrity-auditor",
                        "初心者マニュアル自動巡回・整合性監査エージェント",
                        "success",
                        "2026-12-02 07:00:00",
                        "2026-12-02 07:01:12",
                        "リンク死活・公式ドキュメント照合 初期シード記録（実cron接続後に自動更新）",
                        "次回VPS cronスケジュール",
                        "2026-12-02 07:01:12",
                    ),
                ]
                conn.executemany(
                    """
                    INSERT INTO run_logs (
                        agent_id, agent_name, status, started_at, finished_at,
                        summary, next_run_at, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    seed_runs,
                )

    # ---------- Agent Runtime ----------
    def get_all_runtimes(self) -> Dict[str, Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM agent_runtime").fetchall()
            return {row["agent_id"]: dict(row) for row in rows}

    def upsert_runtime(
        self,
        agent_id: str,
        status_override: Optional[str] = None,
        last_run_at: Optional[str] = None,
        next_run_at: Optional[str] = None,
        last_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        ts = now_jst()
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT * FROM agent_runtime WHERE agent_id = ?", (agent_id,)
            ).fetchone()
            cur = dict(existing) if existing else {
                "agent_id": agent_id,
                "status_override": "",
                "last_run_at": "",
                "next_run_at": "",
                "last_message": "",
            }
            if status_override is not None:
                if status_override != "" and status_override not in VALID_AGENT_STATUSES:
                    raise ValueError(f"Invalid status: {status_override}")
                cur["status_override"] = status_override
            if last_run_at is not None:
                cur["last_run_at"] = last_run_at
            if next_run_at is not None:
                cur["next_run_at"] = next_run_at
            if last_message is not None:
                cur["last_message"] = last_message

            conn.execute(
                """
                INSERT INTO agent_runtime (
                    agent_id, status_override, last_run_at, next_run_at, last_message, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                    status_override = excluded.status_override,
                    last_run_at = excluded.last_run_at,
                    next_run_at = excluded.next_run_at,
                    last_message = excluded.last_message,
                    updated_at = excluded.updated_at
                """,
                (
                    agent_id,
                    cur["status_override"],
                    cur["last_run_at"],
                    cur["next_run_at"],
                    cur["last_message"],
                    ts,
                ),
            )
            row = conn.execute(
                "SELECT * FROM agent_runtime WHERE agent_id = ?", (agent_id,)
            ).fetchone()
            return dict(row)

    # ---------- Run Logs ----------
    def list_run_logs(self, limit: int = 40) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM run_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_latest_run_by_agent(self) -> Dict[str, Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT r.* FROM run_logs r
                INNER JOIN (
                    SELECT agent_id, MAX(id) AS max_id FROM run_logs GROUP BY agent_id
                ) latest ON r.id = latest.max_id
                """
            ).fetchall()
            return {row["agent_id"]: dict(row) for row in rows}

    def add_run_log(
        self,
        agent_id: str,
        agent_name: str,
        status: str,
        summary: str = "",
        started_at: Optional[str] = None,
        finished_at: Optional[str] = None,
        next_run_at: str = "",
    ) -> Dict[str, Any]:
        if status not in VALID_RUN_STATUSES:
            raise ValueError(f"Invalid run status: {status}")
        ts = now_jst()
        s_at = started_at or ts
        f_at = finished_at or ts
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO run_logs (
                    agent_id, agent_name, status, started_at, finished_at,
                    summary, next_run_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (agent_id, agent_name, status, s_at, f_at, summary, next_run_at, ts),
            )
            new_id = cur.lastrowid
            row = conn.execute("SELECT * FROM run_logs WHERE id = ?", (new_id,)).fetchone()

        # ランタイム状態も自動更新
        mapped_status = "エラー" if status == "error" else "稼働中"
        self.upsert_runtime(
            agent_id=agent_id,
            status_override=mapped_status,
            last_run_at=f_at,
            next_run_at=next_run_at if next_run_at else None,
            last_message=summary,
        )
        return dict(row)

    # ---------- Outputs & Master Review ----------
    def list_outputs(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM outputs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def add_output(
        self,
        agent_id: str,
        agent_name: str,
        title: str,
        summary: str = "",
        link_url: str = "",
        review_status: str = "未確認",
        master_memo: str = "",
    ) -> Dict[str, Any]:
        if review_status not in VALID_REVIEW_STATUSES:
            raise ValueError(f"Invalid review_status: {review_status}")
        ts = now_jst()
        reviewed_at = ts if review_status != "未確認" else ""
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO outputs (
                    agent_id, agent_name, title, summary, link_url,
                    review_status, master_memo, created_at, reviewed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    agent_id,
                    agent_name,
                    title,
                    summary,
                    link_url,
                    review_status,
                    master_memo,
                    ts,
                    reviewed_at,
                ),
            )
            new_id = cur.lastrowid
            row = conn.execute("SELECT * FROM outputs WHERE id = ?", (new_id,)).fetchone()
            return dict(row)

    def update_output_review(
        self,
        output_id: int,
        review_status: str,
        master_memo: str,
    ) -> Optional[Dict[str, Any]]:
        if review_status not in VALID_REVIEW_STATUSES:
            raise ValueError(f"Invalid review_status: {review_status}")
        ts = now_jst()
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT id FROM outputs WHERE id = ?", (output_id,)
            ).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE outputs
                SET review_status = ?, master_memo = ?, reviewed_at = ?
                WHERE id = ?
                """,
                (review_status, master_memo, ts, output_id),
            )
            row = conn.execute("SELECT * FROM outputs WHERE id = ?", (output_id,)).fetchone()
            return dict(row)

    def delete_output(self, output_id: int) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM outputs WHERE id = ?", (output_id,))
            return cur.rowcount > 0

    # ---------- Mail Alerts (t1738315@gmail.com) ----------
    def list_mail_alerts(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM mail_alerts ORDER BY is_read ASC, received_at DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def count_unread_mail_alerts(self) -> int:
        with self._conn() as conn:
            row = conn.execute("SELECT COUNT(*) FROM mail_alerts WHERE is_read = 0").fetchone()
            return int(row[0]) if row else 0

    def upsert_mail_alert(
        self,
        message_id: str,
        sender: str,
        subject: str,
        snippet: str = "",
        received_at: Optional[str] = None,
        category: str = "エージェント・サイト関連",
        source: str = "gmail_imap",
        matched_keyword: str = "",
    ) -> bool:
        """新規メールを登録。すでに存在する message_id なら無視して False を返す"""
        ts = now_jst()
        recv = received_at or ts
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO mail_alerts (
                    message_id, sender, subject, snippet, received_at,
                    category, source, matched_keyword, is_read, read_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, '', ?)
                """,
                (message_id, sender, subject, snippet, recv, category, source, matched_keyword, ts),
            )
            return cur.rowcount > 0

    def mark_mail_alert_read(self, alert_id: int, is_read: bool = True) -> Optional[Dict[str, Any]]:
        ts = now_jst() if is_read else ""
        val = 1 if is_read else 0
        with self._conn() as conn:
            existing = conn.execute("SELECT id FROM mail_alerts WHERE id = ?", (alert_id,)).fetchone()
            if not existing:
                return None
            conn.execute(
                "UPDATE mail_alerts SET is_read = ?, read_at = ? WHERE id = ?",
                (val, ts, alert_id),
            )
            row = conn.execute("SELECT * FROM mail_alerts WHERE id = ?", (alert_id,)).fetchone()
            return dict(row)

    def mark_all_mail_alerts_read(self) -> int:
        ts = now_jst()
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE mail_alerts SET is_read = 1, read_at = ? WHERE is_read = 0",
                (ts,),
            )
            return cur.rowcount

    # ---------- Supervisor Briefings ----------
    def add_briefing(
        self,
        health_level: str,
        title: str,
        executive_summary: str,
        priority_actions_json: str,
        engine: str,
        stats_json: str,
    ) -> Dict[str, Any]:
        ts = now_jst()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT INTO briefings (
                    health_level, title, executive_summary,
                    priority_actions_json, engine, stats_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (health_level, title, executive_summary, priority_actions_json, engine, stats_json, ts),
            )
            new_id = cur.lastrowid
            row = conn.execute("SELECT * FROM briefings WHERE id = ?", (new_id,)).fetchone()
            return dict(row)

    def list_briefings(self, limit: int = 10) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM briefings ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # ---------- Custom Tour Requests ----------
    def list_tour_requests(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT * FROM tour_requests
                ORDER BY CASE WHEN status = '未対応' THEN 0 ELSE 1 END, id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def count_pending_tour_requests(self) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM tour_requests WHERE status = '未対応'"
            ).fetchone()
            return int(row[0]) if row else 0

    def upsert_tour_request(
        self,
        request_id: str,
        submitted_at: str,
        itinerary_days: str = "",
        invoice_amount_usd: str = "",
        discount_applied: bool = False,
        discount_code: str = "",
        travel_dates: str = "",
        group_size_ages: str = "",
        must_visit_interests: str = "",
        dietary_restrictions: str = "",
        preferred_language: str = "",
        email: str = "",
        ref: str = "",
    ) -> tuple[bool, Dict[str, Any]]:
        ts = now_jst()
        with self._conn() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO tour_requests (
                    request_id, submitted_at, itinerary_days, invoice_amount_usd,
                    discount_applied, discount_code, travel_dates, group_size_ages,
                    must_visit_interests, dietary_restrictions, preferred_language,
                    email, ref, status, master_memo, is_read, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '未対応', '', 0, ?, '')
                """,
                (
                    request_id,
                    submitted_at or ts,
                    itinerary_days,
                    invoice_amount_usd,
                    1 if discount_applied else 0,
                    discount_code,
                    travel_dates,
                    group_size_ages,
                    must_visit_interests,
                    dietary_restrictions,
                    preferred_language,
                    email,
                    ref,
                    ts,
                ),
            )
            inserted = cur.rowcount > 0
            row = conn.execute(
                "SELECT * FROM tour_requests WHERE request_id = ?", (request_id,)
            ).fetchone()
            return inserted, dict(row)

    def update_tour_request(
        self,
        req_row_id: int,
        status: str,
        master_memo: str = "",
    ) -> Optional[Dict[str, Any]]:
        if status not in VALID_TOUR_STATUSES:
            raise ValueError(f"Invalid tour request status: {status}")
        ts = now_jst()
        is_read = 0 if status == "未対応" else 1
        with self._conn() as conn:
            existing = conn.execute(
                "SELECT id FROM tour_requests WHERE id = ?", (req_row_id,)
            ).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE tour_requests
                SET status = ?, master_memo = ?, is_read = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, master_memo, is_read, ts, req_row_id),
            )
            row = conn.execute(
                "SELECT * FROM tour_requests WHERE id = ?", (req_row_id,)
            ).fetchone()
            return dict(row)

    def get_tour_request(self, req_row_id: int) -> Optional[Dict[str, Any]]:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM tour_requests WHERE id = ?", (req_row_id,)
            ).fetchone()
            return dict(row) if row else None
