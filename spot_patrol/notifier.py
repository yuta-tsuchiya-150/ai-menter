#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
レポート生成・Gmail SMTP通知・統制ダッシュボード報告 (notifier.py)
"""

from __future__ import annotations

import html
import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.header import Header
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Tuple

import requests

from config import AppConfig
from diff_engine import SpotEvaluation

logger = logging.getLogger("spot_patrol.notifier")


@dataclass
class PatrolReport:
    started_at: str
    finished_at: str
    dry_run: bool
    spreadsheet_names: List[str] = field(default_factory=list)
    total_checked: int = 0
    total_written_cells: int = 0
    api_calls_search: int = 0
    api_calls_details: int = 0
    gemini_calls: int = 0
    evaluations: List[SpotEvaluation] = field(default_factory=list)

    @property
    def auto_updated_spots(self) -> List[SpotEvaluation]:
        return [e for e in self.evaluations if e.auto_changes]

    @property
    def closed_spots(self) -> List[SpotEvaluation]:
        return [e for e in self.evaluations if e.closure_status]

    @property
    def manual_or_error_spots(self) -> List[SpotEvaluation]:
        return [e for e in self.evaluations if e.manual_notes or e.error_message]

    @property
    def change_count(self) -> int:
        ids = {
            (e.spreadsheet_name, e.tab_name, e.row_number)
            for e in (self.auto_updated_spots + self.closed_spots)
        }
        return len(ids)

    @property
    def attention_count(self) -> int:
        return len(self.manual_or_error_spots)


def build_email_content(report: PatrolReport) -> Tuple[str, str, str]:
    """件名・プレーンテキスト本文・HTML本文を生成"""
    date_label = report.started_at[:10].replace("-", "/")
    dry_prefix = "[DRY-RUN] " if report.dry_run else ""
    subject = (
        f"{dry_prefix}[観光DB巡回レポート] "
        f"変更検知 {report.change_count}件 / 要確認 {report.attention_count}件（{date_label}）"
    )

    sheets_str = "、".join(report.spreadsheet_names) if report.spreadsheet_names else "なし"
    mode_label = "DRY-RUN（スプレッドシート未書き換え）" if report.dry_run else "本番実行（自動修正反映済み）"

    # --- Plain Text ---
    lines: List[str] = [
        "観光・店舗スポットDB 週次自動巡回レポート",
        "====================================================",
        f"実行モード         : {mode_label}",
        f"実行日時 (JST)     : {report.started_at} 〜 {report.finished_at}",
        f"対象スプレッドシート: {sheets_str}",
        f"チェック総件数     : {report.total_checked}件",
        f"自動修正スポット   : {len(report.auto_updated_spots)}件（更新セル数: {report.total_written_cells}）",
        f"閉店・休業検知     : {len(report.closed_spots)}件",
        f"要手動確認・エラー : {len(report.manual_or_error_spots)}件",
        f"API使用回数        : Search={report.api_calls_search} / Details={report.api_calls_details} / Gemini={report.gemini_calls}",
        "====================================================",
        "",
    ]

    lines.append("■ 1. 自動修正したスポット一覧")
    if not report.auto_updated_spots:
        lines.append("  （該当なし）")
    else:
        for ev in report.auto_updated_spots:
            lines.append(f"  - [{ev.spreadsheet_name} / {ev.tab_name} / {ev.row_number}行目] {ev.spot_name}")
            for ch in ev.auto_changes:
                lines.append(f"      ・{ch.column_name}: {ch.old_value} → {ch.new_value}")
            if ev.source_url:
                lines.append(f"      ・根拠URL: {ev.source_url}")
    lines.append("")

    lines.append("■ 2. 閉店・休業を検知したスポット一覧（行は削除せずステータス記載）")
    if not report.closed_spots:
        lines.append("  （該当なし）")
    else:
        for ev in report.closed_spots:
            lines.append(
                f"  - [{ev.spreadsheet_name} / {ev.tab_name} / {ev.row_number}行目] "
                f"{ev.spot_name} → {ev.closure_status}"
            )
            if ev.source_url:
                lines.append(f"      ・根拠URL: {ev.source_url}")
    lines.append("")

    lines.append("■ 3. 要手動確認・取得エラーのスポット一覧（自動上書きなし）")
    if not report.manual_or_error_spots:
        lines.append("  （該当なし）")
    else:
        for ev in report.manual_or_error_spots:
            lines.append(f"  - [{ev.spreadsheet_name} / {ev.tab_name} / {ev.row_number}行目] {ev.spot_name}")
            if ev.error_message:
                lines.append(f"      ・[エラー] {ev.error_message}")
            for note in ev.manual_notes:
                lines.append(f"      ・[要確認] {note}")
            if ev.source_url:
                lines.append(f"      ・参考URL: {ev.source_url}")
    lines.append("")
    lines.append("統制ダッシュボード: https://ojuken-navi.com/agents/")
    text_body = "\n".join(lines)

    # --- HTML ---
    def _esc(val: str) -> str:
        return html.escape(str(val or ""))

    def _render_auto_html() -> str:
        if not report.auto_updated_spots:
            return '<p style="color:#64748b;font-size:13px;">該当なし</p>'
        blocks = []
        for ev in report.auto_updated_spots:
            items = "".join(
                f"<li><strong>{_esc(c.column_name)}</strong>: "
                f"<span style='color:#64748b;'>{_esc(c.old_value)}</span> &rarr; "
                f"<span style='color:#0f766e;font-weight:bold;'>{_esc(c.new_value)}</span></li>"
                for c in ev.auto_changes
            )
            url_html = (
                f"<div style='font-size:12px;margin-top:4px;'><a href='{_esc(ev.source_url)}'>根拠URLを開く</a></div>"
                if ev.source_url
                else ""
            )
            blocks.append(
                f"<div style='border:1px solid #cbd5e1;border-left:4px solid #0d9488;border-radius:6px;padding:10px 12px;margin-bottom:8px;background:#fff;'>"
                f"<div style='font-size:12px;color:#475569;'>{_esc(ev.spreadsheet_name)} / {_esc(ev.tab_name)}（{ev.row_number}行目）</div>"
                f"<div style='font-weight:bold;font-size:14px;margin:2px 0 6px;'>{_esc(ev.spot_name)}</div>"
                f"<ul style='margin:0;padding-left:18px;font-size:13px;'>{items}</ul>{url_html}</div>"
            )
        return "".join(blocks)

    def _render_closed_html() -> str:
        if not report.closed_spots:
            return '<p style="color:#64748b;font-size:13px;">該当なし</p>'
        blocks = []
        for ev in report.closed_spots:
            url_html = (
                f" (<a href='{_esc(ev.source_url)}'>Googleマップで確認</a>)"
                if ev.source_url
                else ""
            )
            blocks.append(
                f"<div style='border:1px solid #fecaca;border-left:4px solid #dc2626;border-radius:6px;padding:10px 12px;margin-bottom:8px;background:#fef2f2;'>"
                f"<strong>{_esc(ev.spot_name)}</strong> — <span style='color:#b91c1c;font-weight:bold;'>{_esc(ev.closure_status)}</span>"
                f"<div style='font-size:12px;color:#475569;margin-top:3px;'>{_esc(ev.spreadsheet_name)} / {_esc(ev.tab_name)}（{ev.row_number}行目）{url_html}</div>"
                f"</div>"
            )
        return "".join(blocks)

    def _render_manual_html() -> str:
        if not report.manual_or_error_spots:
            return '<p style="color:#64748b;font-size:13px;">該当なし</p>'
        blocks = []
        for ev in report.manual_or_error_spots:
            msgs = []
            if ev.error_message:
                msgs.append(f"<li style='color:#b91c1c;'>[エラー] {_esc(ev.error_message)}</li>")
            for n in ev.manual_notes:
                msgs.append(f"<li>{_esc(n)}</li>")
            url_html = (
                f"<div style='font-size:12px;margin-top:4px;'><a href='{_esc(ev.source_url)}'>参考URL</a></div>"
                if ev.source_url
                else ""
            )
            blocks.append(
                f"<div style='border:1px solid #fde68a;border-left:4px solid #d97706;border-radius:6px;padding:10px 12px;margin-bottom:8px;background:#fffbeb;'>"
                f"<div style='font-size:12px;color:#475569;'>{_esc(ev.spreadsheet_name)} / {_esc(ev.tab_name)}（{ev.row_number}行目）</div>"
                f"<div style='font-weight:bold;font-size:14px;margin:2px 0 6px;'>{_esc(ev.spot_name)}</div>"
                f"<ul style='margin:0;padding-left:18px;font-size:13px;'>{''.join(msgs)}</ul>{url_html}</div>"
            )
        return "".join(blocks)

    html_body = f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8"></head>
<body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f8fafc;color:#0f172a;padding:16px;">
  <div style="max-width:720px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;">
    <div style="background:#0f172a;color:#fff;padding:16px 20px;">
      <div style="font-size:12px;color:#94a3b8;">{_esc(mode_label)}</div>
      <h2 style="margin:4px 0 0;font-size:18px;">観光・店舗スポットDB 週次巡回レポート</h2>
    </div>
    <div style="padding:18px 20px;">
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-bottom:16px;">
        <tr><td style="padding:4px 0;color:#475569;width:160px;">実行日時 (JST)</td><td>{_esc(report.started_at)} 〜 {_esc(report.finished_at)}</td></tr>
        <tr><td style="padding:4px 0;color:#475569;">対象シート</td><td>{_esc(sheets_str)}</td></tr>
        <tr><td style="padding:4px 0;color:#475569;">チェック総件数</td><td><strong>{report.total_checked}件</strong>（自動修正: {len(report.auto_updated_spots)}件 / 閉店休業: {len(report.closed_spots)}件 / 要確認: {len(report.manual_or_error_spots)}件）</td></tr>
        <tr><td style="padding:4px 0;color:#475569;">APIコール数</td><td>Text Search: {report.api_calls_search} / Place Details: {report.api_calls_details} / Gemini: {report.gemini_calls}</td></tr>
      </table>

      <h3 style="font-size:15px;margin:18px 0 8px;border-bottom:1px solid #e2e8f0;padding-bottom:4px;">1. 自動修正したスポット一覧</h3>
      {_render_auto_html()}

      <h3 style="font-size:15px;margin:18px 0 8px;border-bottom:1px solid #e2e8f0;padding-bottom:4px;">2. 閉店・休業を検知したスポット一覧</h3>
      {_render_closed_html()}

      <h3 style="font-size:15px;margin:18px 0 8px;border-bottom:1px solid #e2e8f0;padding-bottom:4px;">3. 要手動確認・取得エラーのスポット一覧</h3>
      {_render_manual_html()}

      <p style="margin-top:20px;text-align:center;">
        <a href="https://ojuken-navi.com/agents/" style="display:inline-block;background:#2563eb;color:#fff;text-decoration:none;padding:9px 18px;border-radius:8px;font-weight:bold;font-size:13px;">AIエージェント統制ダッシュボードを開く</a>
      </p>
    </div>
  </div>
</body></html>"""

    return subject, text_body, html_body


def send_email_smtp(cfg: AppConfig, subject: str, text_body: str, html_body: str) -> Tuple[bool, str]:
    if not cfg.smtp_user or not cfg.smtp_password:
        return False, "SMTP_USER または SMTP_PASSWORD が未設定のため送信スキップ"
    if not cfg.notify_email_to:
        return False, "NOTIFY_EMAIL_TO が未設定のため送信スキップ"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = f"{Header(cfg.smtp_from_name, 'utf-8')} <{cfg.smtp_user}>"
    msg["To"] = cfg.notify_email_to
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    try:
        ctx = ssl.create_default_context()
        if cfg.smtp_port == 465:
            with smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, context=ctx, timeout=15) as server:
                server.login(cfg.smtp_user, cfg.smtp_password)
                server.sendmail(cfg.smtp_user, [cfg.notify_email_to], msg.as_string())
        else:
            with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=15) as server:
                server.ehlo()
                server.starttls(context=ctx)
                server.ehlo()
                server.login(cfg.smtp_user, cfg.smtp_password)
                server.sendmail(cfg.smtp_user, [cfg.notify_email_to], msg.as_string())
        return True, f"{cfg.notify_email_to} へ送信完了"
    except Exception as exc:
        return False, f"SMTP送信エラー: {exc}"


def report_to_dashboard(cfg: AppConfig, report: PatrolReport) -> Tuple[bool, str]:
    """AIエージェント統制ダッシュボード (/api/runs) へ週次実行結果を報告"""
    if not cfg.dashboard_runs_url or report.dry_run:
        return False, "skipped"

    summary = (
        f"対象: {'、'.join(report.spreadsheet_names)} / チェック {report.total_checked}件 / "
        f"自動修正 {len(report.auto_updated_spots)}件 / 閉店休業 {len(report.closed_spots)}件 / "
        f"要確認 {len(report.manual_or_error_spots)}件"
    )
    has_only_errors = report.total_checked == 0 and len(report.manual_or_error_spots) > 0
    payload = {
        "agent_id": cfg.dashboard_agent_id or "spot-db-patrol",
        "agent_name": "観光スポットDB週次自動巡回エージェント",
        "status": "error" if has_only_errors else "success",
        "summary": summary[:900],
        "started_at": report.started_at,
        "finished_at": report.finished_at,
        "next_run_at": "毎週日曜 03:00 (JST)",
    }
    try:
        resp = requests.post(cfg.dashboard_runs_url, json=payload, timeout=8)
        if 200 <= resp.status_code < 300:
            return True, f"HTTP {resp.status_code}"
        return False, f"HTTP {resp.status_code}: {resp.text[:120]}"
    except Exception as exc:
        return False, str(exc)
