#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
信頼度ベース差分判定エンジン (diff_engine.py)

誤更新防止の原則:
1. 電話番号・住所・営業時間・定休日は正規化して「実質的な変更」のみ検知（表記揺れを無視）
2. 店舗名・エリアの一致確信度が低い候補は Place ID をキャッシュせず「要手動確認」へ回す
3. 季節変動メモ（夏季/冬季/※など）がある営業時間や、市町村が変わる移転疑いの住所は自動上書きせず「要手動確認」
4. 閉業・休業は行削除せず、営業ステータス列へ「閉業（要確認）」「一時休業（要確認）」を記載
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from places_client import PlaceDetails
from sheets_client import (
    COL_ADDRESS,
    COL_AREA,
    COL_CLOSED,
    COL_FEATURES,
    COL_HOURS,
    COL_LAST_CHECKED,
    COL_NAME,
    COL_PHONE,
    COL_PLACE_ID,
    COL_SOURCE_URL,
    COL_STATUS,
    COL_UPDATE_MEMO,
)

PREFECTURE_RE = re.compile(r"(北海道|東京都|(?:京都|大阪)府|.{2,3}県)")
CITY_WARD_RE = re.compile(r"([^\s、,]{1,6}[市区町村郡])")
TIME_RANGE_RE = re.compile(r"(\d{1,2})[:：時](\d{2})\s*[〜～\-ー−–]\s*(\d{1,2})[:：時](\d{2})")
SEASONAL_HINT_RE = re.compile(r"(夏季|冬季|季節|時期|祝|不定|LO|L\.O|ラストオーダー|※|予約|変動)", re.IGNORECASE)
PRICE_HINT_RE = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{3,5})\s*円|¥\s*\d+|無料|入館料|入場料")


@dataclass
class FieldChange:
    column_name: str
    old_value: str
    new_value: str


@dataclass
class SpotEvaluation:
    spreadsheet_name: str
    tab_name: str
    row_number: int
    spot_name: str
    place_id: str = ""
    source_url: str = ""
    auto_changes: List[FieldChange] = field(default_factory=list)
    aux_updates: Dict[str, str] = field(default_factory=dict)
    closure_status: str = ""  # "閉業（要確認）" / "一時休業（要確認）" / ""
    manual_notes: List[str] = field(default_factory=list)
    error_message: str = ""


def _nfkc(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").strip()


def _normalize_name(text: str) -> str:
    s = _nfkc(text).lower()
    s = re.sub(r"[\s　・\-ー_()（）【】「」『』/／.,、。!！?？]+", "", s)
    return s


def _normalize_phone_digits(text: str) -> str:
    return re.sub(r"\D", "", _nfkc(text))


def _normalize_address_key(text: str) -> str:
    s = _nfkc(text)
    s = re.sub(r"^日本[、,\s]*", "", s)
    s = re.sub(r"^〒?\d{3}-?\d{4}\s*", "", s)
    s = s.replace("丁目", "-").replace("番地", "-").replace("番", "-").replace("号", "")
    s = re.sub(r"[‐‑‒–—―ー−]", "-", s)
    s = re.sub(r"\s+", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s


def _extract_municipality(text: str) -> str:
    s = _nfkc(text)
    s = PREFECTURE_RE.sub("", s, count=1)
    m = CITY_WARD_RE.search(s)
    return m.group(1) if m else ""


def _extract_time_ranges(text: str) -> Set[Tuple[str, str]]:
    s = _nfkc(text)
    ranges: Set[Tuple[str, str]] = set()
    for m in TIME_RANGE_RE.finditer(s):
        sh, sm, eh, em = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        ranges.add((f"{sh:02d}:{sm:02d}", f"{eh:02d}:{em:02d}"))
    return ranges


def _extract_closed_days_set(text: str) -> Optional[Set[str]]:
    """定休日文字列から曜日集合を抽出。'無休' -> empty set, 不定休/判定不能 -> None"""
    s = _nfkc(text)
    if not s:
        return None
    if any(k in s for k in ("不定休", "不定", "年末年始", "祝", "第1", "第2", "第3", "第4", "季節")):
        return None
    if any(k in s for k in ("無休", "年中無休", "なし", "無し", "毎日営業")):
        return set()
    days = set(re.findall(r"[月火水木金土日]", s))
    return days if days else None


def verify_place_match(
    row: Dict[str, str],
    details: PlaceDetails,
    area_hint: str = "",
) -> Tuple[bool, str]:
    """
    新規 Text Search で見つけた PlaceDetails がシート行のスポットと同一か検証する。
    """
    sheet_name = _normalize_name(row.get(COL_NAME, ""))
    place_name = _normalize_name(details.display_name)
    if not sheet_name or not place_name:
        return False, "スポット名の照合不可"

    sim = difflib.SequenceMatcher(None, sheet_name, place_name).ratio()
    is_substring = (sheet_name in place_name) or (place_name in sheet_name)

    # エリア・都道府県一致チェック
    place_addr = _nfkc(details.clean_address)
    sheet_addr = _nfkc(row.get(COL_ADDRESS, ""))
    sheet_area = _nfkc(row.get(COL_AREA, ""))
    hint = _nfkc(area_hint)

    region_ok = True
    pref_m = PREFECTURE_RE.search(sheet_addr) or PREFECTURE_RE.search(hint)
    if pref_m and place_addr:
        region_ok = pref_m.group(1) in place_addr
    elif hint and place_addr:
        region_ok = hint in place_addr

    if not region_ok:
        return False, f"地域不一致（候補住所: {details.clean_address}）"

    if is_substring or sim >= 0.48:
        return True, f"一致（類似度 {sim:.2f}）"

    # 電話番号が完全一致していれば名称変更・別表記でも同一スポットとみなす
    s_digits = _normalize_phone_digits(row.get(COL_PHONE, ""))
    p_digits = _normalize_phone_digits(details.national_phone)
    if s_digits and p_digits and s_digits == p_digits:
        return True, "電話番号完全一致"

    # 市町村名＋そこそこの名前類似
    muni = _extract_municipality(sheet_addr) or _extract_municipality(sheet_area)
    if muni and muni in place_addr and sim >= 0.35:
        return True, f"市町村一致＋名称類似（{sim:.2f}）"

    return (
        False,
        f"名称一致確信度が低い（シート: {row.get(COL_NAME)} / 候補: {details.display_name} / 類似度 {sim:.2f}）",
    )


def evaluate_spot(
    spreadsheet_name: str,
    tab_name: str,
    row_number: int,
    row: Dict[str, str],
    details: PlaceDetails,
    now_str: str,
    newly_resolved_place_id: bool = False,
    web_alerts: Optional[List[str]] = None,
) -> SpotEvaluation:
    """
    シート行と Google Places Details (+ Web/Gemini補完アラート) を比較し、
    自動修正項目・補助列更新・閉業アラート・要手動確認項目を分類する。
    """
    ev = SpotEvaluation(
        spreadsheet_name=spreadsheet_name,
        tab_name=tab_name,
        row_number=row_number,
        spot_name=row.get(COL_NAME, ""),
        place_id=details.place_id,
        source_url=details.google_maps_uri or details.website_uri,
    )

    # 1. Place ID キャッシュ
    if newly_resolved_place_id or not row.get(COL_PLACE_ID):
        ev.aux_updates[COL_PLACE_ID] = details.place_id

    # 確認日時・根拠URL
    ev.aux_updates[COL_LAST_CHECKED] = now_str
    src_parts = [u for u in (details.google_maps_uri, details.website_uri) if u]
    if src_parts:
        ev.aux_updates[COL_SOURCE_URL] = " / ".join(src_parts)

    # 2. 営業ステータス（閉業・休業検知時は行を削除せずステータス欄へ記載）
    b_status = details.business_status
    old_status = row.get(COL_STATUS, "")
    if b_status == "CLOSED_PERMANENTLY":
        ev.closure_status = "閉業（要確認）"
        ev.aux_updates[COL_STATUS] = "閉業（要確認）"
        if old_status != "閉業（要確認）":
            ev.auto_changes.append(FieldChange(COL_STATUS, old_status or "（未設定）", "閉業（要確認）"))
    elif b_status == "CLOSED_TEMPORARILY":
        ev.closure_status = "一時休業（要確認）"
        ev.aux_updates[COL_STATUS] = "一時休業（要確認）"
        if old_status != "一時休業（要確認）":
            ev.auto_changes.append(FieldChange(COL_STATUS, old_status or "（未設定）", "一時休業（要確認）"))
    elif b_status == "OPERATIONAL":
        if old_status != "営業中":
            ev.aux_updates[COL_STATUS] = "営業中"
            if old_status in ("閉業（要確認）", "一時休業（要確認）"):
                ev.auto_changes.append(FieldChange(COL_STATUS, old_status, "営業中"))

    # 閉業時は営業時間等の細部上書きを止めてノイズを防ぐ
    if b_status == "CLOSED_PERMANENTLY":
        _append_update_memo(ev, row, now_str)
        return ev

    # 3. 連絡先（電話番号）
    old_phone = row.get(COL_PHONE, "")
    new_phone = details.national_phone
    if new_phone:
        old_digits = _normalize_phone_digits(old_phone)
        new_digits = _normalize_phone_digits(new_phone)
        if new_digits and old_digits != new_digits:
            # 既存値がURLやメモのみで電話番号が無い場合は安全のため手動確認
            if old_phone and not old_digits:
                ev.manual_notes.append(
                    f"連絡先: 既存値「{old_phone}」とPlaces電話番号「{new_phone}」を確認してください"
                )
            else:
                ev.auto_changes.append(FieldChange(COL_PHONE, old_phone or "（空欄）", new_phone))

    # 4. 住所（移転・番地変更）
    old_addr = row.get(COL_ADDRESS, "")
    new_addr = details.clean_address
    if new_addr:
        old_key = _normalize_address_key(old_addr)
        new_key = _normalize_address_key(new_addr)
        if not old_addr:
            ev.auto_changes.append(FieldChange(COL_ADDRESS, "（空欄）", new_addr))
        elif old_key != new_key:
            # 一方が他方の前方一致（ビル名・階数の有無だけ）は自動上書きしない
            if old_key in new_key or new_key in old_key:
                pass
            else:
                old_muni = _extract_municipality(old_addr)
                new_muni = _extract_municipality(new_addr)
                if old_muni and new_muni and old_muni != new_muni:
                    # 市区町村が変わる場合は移転または別店舗混同リスクがあるため要手動確認
                    ev.manual_notes.append(
                        f"住所（移転または別店舗の可能性）: 「{old_addr}」→「{new_addr}」"
                    )
                else:
                    ev.auto_changes.append(FieldChange(COL_ADDRESS, old_addr, new_addr))

    # 5. 営業時間
    old_hours = row.get(COL_HOURS, "")
    new_hours = details.hours_summary
    if new_hours:
        if not old_hours:
            ev.auto_changes.append(FieldChange(COL_HOURS, "（空欄）", new_hours))
        else:
            old_ranges = _extract_time_ranges(old_hours)
            new_ranges = _extract_time_ranges(new_hours)
            if new_ranges and old_ranges != new_ranges:
                if SEASONAL_HINT_RE.search(old_hours):
                    # 季節変動やLO等の補足注記がある場合は破壊を避け手動確認へ
                    ev.manual_notes.append(
                        f"営業時間（補足記載ありのため手動確認）: シート「{old_hours}」 / Google「{new_hours}」"
                    )
                else:
                    ev.auto_changes.append(FieldChange(COL_HOURS, old_hours, new_hours))

    # 6. 定休日
    old_closed = row.get(COL_CLOSED, "")
    new_closed = details.closed_days_summary
    if new_closed:
        if not old_closed:
            ev.auto_changes.append(FieldChange(COL_CLOSED, "（空欄）", new_closed))
        else:
            old_set = _extract_closed_days_set(old_closed)
            new_set = _extract_closed_days_set(new_closed)
            if old_set is not None and new_set is not None:
                if old_set != new_set:
                    ev.auto_changes.append(FieldChange(COL_CLOSED, old_closed, new_closed))
            elif old_set is None and new_set and len(new_set) > 0:
                # シートが不定休・祝日注記ありで、Google側が固定曜日の場合は手動確認のみ
                ev.manual_notes.append(
                    f"定休日（表現差異のため手動確認）: シート「{old_closed}」 / Google「{new_closed}」"
                )

    # 7. 入館料・価格帯（Web＋Gemini補完アラートは常に手動確認扱い）
    for alert in (web_alerts or []):
        ev.manual_notes.append(f"公式サイト検知: {alert}")

    # 特色欄に金額記載があり、Places側で無料判定が出た場合など明らかな矛盾のみ注意喚起
    features = row.get(COL_FEATURES, "")
    if details.price_level == "PRICE_LEVEL_FREE" and PRICE_HINT_RE.search(features) and "無料" not in features:
        ev.manual_notes.append(
            "料金・価格帯の確認: Google上は『無料』ですが特色欄に有料表記があります"
        )

    _append_update_memo(ev, row, now_str)
    return ev


def _append_update_memo(ev: SpotEvaluation, row: Dict[str, str], now_str: str) -> None:
    if not ev.auto_changes:
        return
    date_tag = now_str[:10]
    entries = [f"[{date_tag}] {c.column_name}: {c.old_value} → {c.new_value}" for c in ev.auto_changes]
    new_block = " / ".join(entries)
    prev_memo = row.get(COL_UPDATE_MEMO, "").strip()
    combined = f"{new_block}\n{prev_memo}" if prev_memo else new_block
    ev.aux_updates[COL_UPDATE_MEMO] = combined[:1500]
