#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Google Sheets API v4 クライアント (sheets_client.py)
- サービスアカウント認証
- 全タブ巡回（除外タブ指定可）
- 補助列（Place ID / 営業ステータス / 最終確認日 / 確認ソースURL / 更新メモ）の自動追加
- RAW モードによる安全なバッチ更新（電話番号の先頭0落ち防止）
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

logger = logging.getLogger("spot_patrol.sheets")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

# 既存の基本列（1行目ヘッダー）
COL_AREA = "エリア詳細"
COL_NAME = "店舗・スポット名"
COL_TYPE = "種別"
COL_GENRE = "ジャンル"
COL_ADDRESS = "住所"
COL_ACCESS = "アクセス情報"
COL_HOURS = "営業時間"
COL_CLOSED = "定休日"
COL_PHONE = "連絡先"
COL_FEATURES = "特色・おすすめ内容"

# 自動追加する補助列
COL_PLACE_ID = "Place ID"
COL_STATUS = "営業ステータス"
COL_LAST_CHECKED = "最終確認日"
COL_SOURCE_URL = "確認ソースURL"
COL_UPDATE_MEMO = "更新メモ"

AUX_COLUMNS = [
    COL_PLACE_ID,
    COL_STATUS,
    COL_LAST_CHECKED,
    COL_SOURCE_URL,
    COL_UPDATE_MEMO,
]


def col_index_to_letter(idx_zero_based: int) -> str:
    """0-based 列番号を A1 表記の列文字（A, B, ..., Z, AA, ...）へ変換"""
    result = ""
    n = idx_zero_based + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        result = chr(65 + rem) + result
    return result


def _is_retryable_http_error(exc: BaseException) -> bool:
    if isinstance(exc, HttpError):
        status = getattr(exc.resp, "status", None)
        return status in (429, 500, 502, 503, 504)
    return False


@dataclass
class CellUpdate:
    tab_name: str
    row_number: int  # 1-based
    col_index: int   # 0-based
    value: str

    def to_a1_range(self) -> str:
        col_letter = col_index_to_letter(self.col_index)
        safe_tab = self.tab_name.replace("'", "''")
        return f"'{safe_tab}'!{col_letter}{self.row_number}"


@dataclass
class SheetTabData:
    spreadsheet_id: str
    spreadsheet_name: str
    tab_name: str
    headers: List[str]
    col_map: Dict[str, int]
    rows: List[Tuple[int, Dict[str, str]]]  # (1-based row_number, {header: value})
    missing_aux_cols: List[str]


class SheetsClient:
    def __init__(self, service_account_json: Path):
        if not service_account_json.exists():
            raise FileNotFoundError(
                f"サービスアカウントJSONが見つかりません: {service_account_json}"
            )
        creds = service_account.Credentials.from_service_account_file(
            str(service_account_json), scopes=SCOPES
        )
        self._service = build("sheets", "v4", credentials=creds, cache_discovery=False)

    @retry(
        retry=retry_if_exception(_is_retryable_http_error),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1.5, min=2, max=20),
        reraise=True,
    )
    def list_tabs(self, spreadsheet_id: str, exclude_tabs: Optional[List[str]] = None) -> List[str]:
        excluded = set(exclude_tabs or [])
        meta = (
            self._service.spreadsheets()
            .get(spreadsheetId=spreadsheet_id, fields="sheets(properties(title,hidden))")
            .execute()
        )
        tabs: List[str] = []
        for s in meta.get("sheets", []):
            props = s.get("properties", {})
            title = str(props.get("title") or "").strip()
            is_hidden = bool(props.get("hidden", False))
            if not title or is_hidden or title in excluded:
                continue
            tabs.append(title)
        return tabs

    @retry(
        retry=retry_if_exception(_is_retryable_http_error),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1.5, min=2, max=20),
        reraise=True,
    )
    def read_tab(
        self,
        spreadsheet_id: str,
        spreadsheet_name: str,
        tab_name: str,
    ) -> Optional[SheetTabData]:
        safe_tab = tab_name.replace("'", "''")
        resp = (
            self._service.spreadsheets()
            .values()
            .get(spreadsheetId=spreadsheet_id, range=f"'{safe_tab}'!A1:ZZ")
            .execute()
        )
        values = resp.get("values", [])
        if not values:
            logger.info("[%s / %s] 空のタブのためスキップ", spreadsheet_name, tab_name)
            return None

        raw_headers = [str(h).strip() for h in values[0]]
        col_map: Dict[str, int] = {}
        for idx, h in enumerate(raw_headers):
            if h and h not in col_map:
                col_map[h] = idx

        if COL_NAME not in col_map:
            logger.info(
                "[%s / %s] '%s' 列が存在しないため巡回対象外としてスキップ",
                spreadsheet_name,
                tab_name,
                COL_NAME,
            )
            return None

        headers = list(raw_headers)
        missing_aux: List[str] = []
        for aux in AUX_COLUMNS:
            if aux not in col_map:
                col_map[aux] = len(headers)
                headers.append(aux)
                missing_aux.append(aux)

        rows: List[Tuple[int, Dict[str, str]]] = []
        for offset, raw_row in enumerate(values[1:], start=2):
            row_dict: Dict[str, str] = {}
            for h_name, c_idx in col_map.items():
                val = str(raw_row[c_idx]).strip() if c_idx < len(raw_row) else ""
                row_dict[h_name] = val
            # スポット名が空の行はスキップ
            if not row_dict.get(COL_NAME):
                continue
            rows.append((offset, row_dict))

        return SheetTabData(
            spreadsheet_id=spreadsheet_id,
            spreadsheet_name=spreadsheet_name,
            tab_name=tab_name,
            headers=headers,
            col_map=col_map,
            rows=rows,
            missing_aux_cols=missing_aux,
        )

    @retry(
        retry=retry_if_exception(_is_retryable_http_error),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1.5, min=2, max=20),
        reraise=True,
    )
    def batch_update_cells(
        self,
        spreadsheet_id: str,
        updates: List[CellUpdate],
        chunk_size: int = 200,
    ) -> int:
        """RAW モードで安全にセルをバッチ更新し、更新セル数を返す"""
        if not updates:
            return 0

        total_written = 0
        for i in range(0, len(updates), chunk_size):
            chunk = updates[i : i + chunk_size]
            body = {
                "valueInputOption": "RAW",
                "data": [
                    {"range": u.to_a1_range(), "values": [[u.value]]}
                    for u in chunk
                ],
            }
            self._service.spreadsheets().values().batchUpdate(
                spreadsheetId=spreadsheet_id, body=body
            ).execute()
            total_written += len(chunk)
        return total_written
