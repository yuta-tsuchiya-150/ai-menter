#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
観光・店舗スポットDB 週次自動巡回＆自動修正バッチ (main.py)

実行例:
  # 1) シートを一切書き換えずに先頭5件だけ差分＆メール本文を標準出力で確認
  python3 main.py --dry-run --limit 5

  # 2) ドライラン結果をテストメールでも送信して確認
  python3 main.py --dry-run --limit 5 --send-mail-on-dry-run

  # 3) 特定シートのみ本番実行
  python3 main.py --target 観光_北海道

  # 4) 全対象シートを本番巡回（crontab からの定期実行用）
  python3 main.py

  # 5) Gmail SMTP 疎通テストのみ実行
  python3 main.py --test-mail
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Dict, List, Optional

from config import AppConfig, BASE_DIR, TargetSpreadsheet, load_config
from diff_engine import SpotEvaluation, evaluate_spot, verify_place_match
from notifier import PatrolReport, build_email_content, report_to_dashboard, send_email_smtp
from places_client import PlaceDetails, PlacesClient
from sheets_client import (
    COL_ADDRESS,
    COL_AREA,
    COL_FEATURES,
    COL_HOURS,
    COL_NAME,
    COL_PLACE_ID,
    CellUpdate,
    SheetsClient,
)
from web_gemini_checker import WebGeminiChecker

JST = timezone(timedelta(hours=9))
LOGS_DIR = BASE_DIR / "logs"


def now_jst_str() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S")


def setup_logging(retention_days: int = 60, verbose: bool = False) -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "spot_patrol.log"

    root = logging.getLogger("spot_patrol")
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    root.handlers.clear()

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    file_handler = TimedRotatingFileHandler(
        filename=str(log_file),
        when="midnight",
        interval=1,
        backupCount=max(7, retention_days),
        encoding="utf-8",
    )
    file_handler.setFormatter(fmt)
    root.addHandler(file_handler)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)
    root.addHandler(console_handler)
    return root


def build_search_query(row: Dict[str, str], area_hint: str) -> str:
    name = row.get(COL_NAME, "").strip()
    addr = row.get(COL_ADDRESS, "").strip()
    area = row.get(COL_AREA, "").strip()
    parts = [name]
    if addr:
        parts.append(addr)
    elif area:
        parts.append(area)
    if area_hint and area_hint not in " ".join(parts):
        parts.append(area_hint)
    return " ".join(p for p in parts if p)


def resolve_place_for_row(
    places: PlacesClient,
    row: Dict[str, str],
    area_hint: str,
) -> tuple[Optional[PlaceDetails], bool, str]:
    """
    キャッシュ済み Place ID があればそれを優先使用し、無ければ Text Search (IDs Only) で解決。
    Returns: (PlaceDetails | None, newly_resolved: bool, note_or_error: str)
    """
    cached_id = row.get(COL_PLACE_ID, "").strip()
    if cached_id:
        details = places.get_place_details(cached_id)
        if details is not None:
            return details, False, ""
        # キャッシュIDが無効化されていた場合は再検索へフォールバック

    query = build_search_query(row, area_hint)
    candidate_ids = places.search_place_ids(query, max_results=3)
    if not candidate_ids:
        return None, False, f"Google Places で候補が見つかりません（検索語: {query}）"

    last_reason = ""
    for cid in candidate_ids:
        details = places.get_place_details(cid)
        if details is None:
            continue
        ok, reason = verify_place_match(row, details, area_hint=area_hint)
        if ok:
            return details, True, ""
        last_reason = reason

    return None, False, f"自動一致せず（要手動確認）: {last_reason or '候補との一致確信度不足'}"


def persist_run_jsonl(report: PatrolReport) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "started_at": report.started_at,
        "finished_at": report.finished_at,
        "dry_run": report.dry_run,
        "spreadsheets": report.spreadsheet_names,
        "total_checked": report.total_checked,
        "auto_updated": len(report.auto_updated_spots),
        "closed_detected": len(report.closed_spots),
        "manual_or_error": len(report.manual_or_error_spots),
        "written_cells": report.total_written_cells,
        "api_calls_search": report.api_calls_search,
        "api_calls_details": report.api_calls_details,
        "gemini_calls": report.gemini_calls,
    }
    with (LOGS_DIR / "runs.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_patrol(
    cfg: AppConfig,
    logger: logging.Logger,
    dry_run: bool = False,
    limit: Optional[int] = None,
    target_filter: str = "",
    send_mail_on_dry_run: bool = False,
) -> int:
    started_at = now_jst_str()
    report = PatrolReport(started_at=started_at, finished_at=started_at, dry_run=dry_run)

    active_targets: List[TargetSpreadsheet] = [
        t for t in cfg.targets
        if t.enabled and (not target_filter or t.name == target_filter)
    ]
    if not active_targets:
        logger.error("実行対象のスプレッドシートが見つかりません（target_filter=%r）", target_filter)
        return 1

    sheets = SheetsClient(cfg.service_account_json)
    places = PlacesClient(
        api_key=cfg.places_api_key,
        timeout_sec=cfg.http_timeout_sec,
        sleep_sec=cfg.request_sleep_sec,
    )
    web_checker = WebGeminiChecker(
        enabled=cfg.enable_web_gemini_check,
        api_key=cfg.gemini_api_key,
        model=cfg.gemini_model,
        timeout_sec=cfg.http_timeout_sec,
    )

    logger.info(
        "巡回開始: mode=%s, targets=%d, limit=%s, web_gemini=%s",
        "DRY-RUN" if dry_run else "PRODUCTION",
        len(active_targets),
        limit if limit is not None else "unlimited",
        web_checker.enabled,
    )

    remaining = limit
    for target in active_targets:
        if remaining is not None and remaining <= 0:
            break
        report.spreadsheet_names.append(target.name)
        logger.info("スプレッドシート読込中: %s (%s)", target.name, target.spreadsheet_id)

        try:
            tabs = sheets.list_tabs(target.spreadsheet_id, exclude_tabs=target.exclude_tabs)
        except Exception as exc:
            logger.exception("タブ一覧取得失敗 (%s): %s", target.name, exc)
            report.evaluations.append(
                SpotEvaluation(
                    spreadsheet_name=target.name,
                    tab_name="（シート全体）",
                    row_number=0,
                    spot_name="スプレッドシート読込エラー",
                    error_message=str(exc),
                )
            )
            continue

        for tab_name in tabs:
            if remaining is not None and remaining <= 0:
                break
            try:
                tab_data = sheets.read_tab(target.spreadsheet_id, target.name, tab_name)
            except Exception as exc:
                logger.exception("タブ読込失敗 (%s / %s): %s", target.name, tab_name, exc)
                report.evaluations.append(
                    SpotEvaluation(
                        spreadsheet_name=target.name,
                        tab_name=tab_name,
                        row_number=0,
                        spot_name="タブ読込エラー",
                        error_message=str(exc),
                    )
                )
                continue

            if tab_data is None:
                continue

            pending_updates: List[CellUpdate] = []
            # 未作成の補助列ヘッダーを追加予約（DRY-RUNでは書き込まない）
            for aux_col in tab_data.missing_aux_cols:
                pending_updates.append(
                    CellUpdate(
                        tab_name=tab_name,
                        row_number=1,
                        col_index=tab_data.col_map[aux_col],
                        value=aux_col,
                    )
                )

            for row_number, row in tab_data.rows:
                if remaining is not None and remaining <= 0:
                    break
                if remaining is not None:
                    remaining -= 1

                spot_name = row.get(COL_NAME, "")
                report.total_checked += 1
                logger.info(
                    "[%d] チェック中: %s / %s / %d行目: %s",
                    report.total_checked,
                    target.name,
                    tab_name,
                    row_number,
                    spot_name,
                )

                try:
                    details, newly_resolved, resolve_note = resolve_place_for_row(
                        places, row, area_hint=target.area_hint
                    )
                    if details is None:
                        ev = SpotEvaluation(
                            spreadsheet_name=target.name,
                            tab_name=tab_name,
                            row_number=row_number,
                            spot_name=spot_name,
                            manual_notes=[resolve_note],
                        )
                        report.evaluations.append(ev)
                        logger.warning("  -> 要確認: %s", resolve_note)
                        continue

                    web_alerts: List[str] = []
                    if web_checker.enabled and details.website_uri:
                        web_alerts = web_checker.check_official_site(
                            spot_name=spot_name,
                            website_url=details.website_uri,
                            current_features=row.get(COL_FEATURES, ""),
                            current_hours=row.get(COL_HOURS, ""),
                        )

                    ev = evaluate_spot(
                        spreadsheet_name=target.name,
                        tab_name=tab_name,
                        row_number=row_number,
                        row=row,
                        details=details,
                        now_str=now_jst_str()[:16],
                        newly_resolved_place_id=newly_resolved,
                        web_alerts=web_alerts,
                    )
                    report.evaluations.append(ev)

                    # セル更新予約（自動修正対象 + 補助列・同一セルは重複排除）
                    row_cell_map: Dict[int, str] = {}
                    for ch in ev.auto_changes:
                        if ch.column_name in tab_data.col_map:
                            row_cell_map[tab_data.col_map[ch.column_name]] = ch.new_value
                    for aux_col, aux_val in ev.aux_updates.items():
                        if aux_col in tab_data.col_map:
                            row_cell_map[tab_data.col_map[aux_col]] = aux_val
                    for c_idx, c_val in row_cell_map.items():
                        pending_updates.append(
                            CellUpdate(
                                tab_name=tab_name,
                                row_number=row_number,
                                col_index=c_idx,
                                value=c_val,
                            )
                        )

                    if ev.auto_changes or ev.closure_status or ev.manual_notes:
                        logger.info(
                            "  -> 変更:%d / 閉業:%s / 要確認:%d",
                            len(ev.auto_changes),
                            ev.closure_status or "なし",
                            len(ev.manual_notes),
                        )
                except Exception as exc:
                    logger.exception("  -> 取得エラー (%s): %s", spot_name, exc)
                    report.evaluations.append(
                        SpotEvaluation(
                            spreadsheet_name=target.name,
                            tab_name=tab_name,
                            row_number=row_number,
                            spot_name=spot_name,
                            error_message=str(exc),
                        )
                    )

            # タブ単位でバッチ書き込み（DRY-RUN時は一切書き込まない）
            if pending_updates:
                if dry_run:
                    logger.info(
                        "[DRY-RUN] [%s / %s] 書き込み予定セル数: %d（実際には書き換えていません）",
                        target.name,
                        tab_name,
                        len(pending_updates),
                    )
                else:
                    written = sheets.batch_update_cells(target.spreadsheet_id, pending_updates)
                    report.total_written_cells += written
                    logger.info("[%s / %s] %d セルを更新しました", target.name, tab_name, written)

    report.finished_at = now_jst_str()
    report.api_calls_search = places.api_calls_search
    report.api_calls_details = places.api_calls_details
    report.gemini_calls = web_checker.gemini_calls

    subject, text_body, html_body = build_email_content(report)
    persist_run_jsonl(report)

    if dry_run:
        print("\n" + "=" * 64)
        print(f"SUBJECT: {subject}")
        print("=" * 64)
        print(text_body)
        print("=" * 64 + "\n")

    # メール送信判定
    has_anything = (report.change_count > 0) or (report.attention_count > 0)
    should_send = (
        send_mail_on_dry_run
        if dry_run
        else (has_anything or cfg.notify_when_no_changes)
    )

    if should_send:
        ok, note = send_email_smtp(cfg, subject, text_body, html_body)
        logger.info("メール通知結果: ok=%s (%s)", ok, note)
    else:
        logger.info("メール通知スキップ（dry_run=%s, has_anything=%s, notify_when_no_changes=%s）",
                    dry_run, has_anything, cfg.notify_when_no_changes)

    if not dry_run:
        dash_ok, dash_note = report_to_dashboard(cfg, report)
        logger.info("統制ダッシュボード報告: ok=%s (%s)", dash_ok, dash_note)

    logger.info(
        "巡回完了: checked=%d, auto_updated=%d, closed=%d, manual_or_error=%d",
        report.total_checked,
        len(report.auto_updated_spots),
        len(report.closed_spots),
        len(report.manual_or_error_spots),
    )
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="観光・店舗スポットDB 週次自動巡回＆自動修正バッチ"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="スプレッドシートを書き換えずに差分とメール本文を標準出力へ表示",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="チェックするスポット総件数の上限（テスト用: 例 --limit 5）",
    )
    parser.add_argument(
        "--target",
        type=str,
        default="",
        help="特定のスプレッドシート名（targets.json の name）のみ巡回",
    )
    parser.add_argument(
        "--targets",
        type=str,
        default="",
        help="targets.json のパス上書き",
    )
    parser.add_argument(
        "--send-mail-on-dry-run",
        action="store_true",
        help="--dry-run 時もテスト通知メールを送信する",
    )
    parser.add_argument(
        "--test-mail",
        action="store_true",
        help="Gmail SMTP 接続テストメールのみ送信して終了",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="DEBUGログも出力する",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(targets_override=args.targets, require_targets=not args.test_mail)
    logger = setup_logging(retention_days=cfg.log_retention_days, verbose=args.verbose)

    if args.test_mail:
        now = now_jst_str()
        ok, note = send_email_smtp(
            cfg,
            subject=f"[観光DB巡回レポート] SMTP接続テスト（{now[:10].replace('-', '/')}）",
            text_body=f"観光DB自動巡回バッチからのSMTP接続テストメールです。\n送信時刻: {now} JST",
            html_body=f"<p>観光DB自動巡回バッチからのSMTP接続テストメールです。<br>送信時刻: {now} JST</p>",
        )
        logger.info("テストメール結果: ok=%s (%s)", ok, note)
        return 0 if ok else 1

    return run_patrol(
        cfg=cfg,
        logger=logger,
        dry_run=args.dry_run,
        limit=args.limit,
        target_filter=args.target,
        send_mail_on_dry_run=args.send_mail_on_dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
