#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Google Places API (New) クライアント (places_client.py)
- 初回のみ Text Search (IDs Only: Essentials 無料枠 10,000回/月) で Place ID を解決
- 以降はキャッシュ済み Place ID に対し Place Details (Enterprise 無料枠 1,000回/月) を 1リクエストで取得
- レート制限スリープ & 指数バックオフ自動リトライ対応
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import requests
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

logger = logging.getLogger("spot_patrol.places")

PLACES_SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
PLACES_DETAIL_URL = "https://places.googleapis.com/v1/places/{place_id}"

DETAIL_FIELD_MASK = ",".join(
    [
        "id",
        "displayName",
        "businessStatus",
        "formattedAddress",
        "regularOpeningHours",
        "nationalPhoneNumber",
        "websiteUri",
        "googleMapsUri",
        "priceLevel",
    ]
)

DAY_SHORT_MAP = {
    "月曜日": "月",
    "火曜日": "火",
    "水曜日": "水",
    "木曜日": "木",
    "金曜日": "金",
    "土曜日": "土",
    "日曜日": "日",
}

PRICE_LEVEL_JA = {
    "PRICE_LEVEL_FREE": "無料",
    "PRICE_LEVEL_INEXPENSIVE": "リーズナブル（¥）",
    "PRICE_LEVEL_MODERATE": "標準（¥¥）",
    "PRICE_LEVEL_EXPENSIVE": "やや高め（¥¥¥）",
    "PRICE_LEVEL_VERY_EXPENSIVE": "高級（¥¥¥¥）",
}


class PlacesTransientError(Exception):
    """429 / 5xx / タイムアウトなどリトライ対象の一時エラー"""


@dataclass
class PlaceDetails:
    place_id: str
    display_name: str
    business_status: str  # OPERATIONAL / CLOSED_TEMPORARILY / CLOSED_PERMANENTLY / ""
    formatted_address: str
    clean_address: str
    national_phone: str
    website_uri: str
    google_maps_uri: str
    price_level: str
    price_level_ja: str
    weekday_descriptions: List[str] = field(default_factory=list)
    hours_summary: str = ""
    closed_days_summary: str = ""


def strip_japan_address_prefix(address: str) -> str:
    """Google Places API の '日本、〒060-0001 北海道...' から '北海道...' 部分を綺麗に抽出"""
    s = (address or "").strip()
    s = re.sub(r"^日本[、,\s]*", "", s)
    s = re.sub(r"^〒?\d{3}-?\d{4}\s*", "", s)
    return s.strip()


def summarize_opening_hours(weekday_descriptions: List[str]) -> Tuple[str, str]:
    """
    Google Places API の weekdayDescriptions（月〜日）を
    シート記載しやすい「営業時間」「定休日」の簡潔な文字列に整形する。
    """
    if not weekday_descriptions:
        return "", ""

    open_groups: Dict[str, List[str]] = {}
    closed_days: List[str] = []

    for line in weekday_descriptions:
        if ":" in line:
            day_raw, time_raw = line.split(":", 1)
        elif "：" in line:
            day_raw, time_raw = line.split("：", 1)
        else:
            continue

        day_label = DAY_SHORT_MAP.get(day_raw.strip(), day_raw.strip())
        time_str = time_raw.strip()
        if not time_str:
            continue

        if "定休日" in time_str or "休業" in time_str or time_str.lower() == "closed":
            closed_days.append(day_label)
        else:
            # '10時00分～20時00分' -> '10:00〜20:00' に正規化
            norm_time = re.sub(r"(\d{1,2})時(\d{2})分", r"\1:\2", time_str)
            norm_time = norm_time.replace("～", "〜").replace(" - ", "〜")
            open_groups.setdefault(norm_time, []).append(day_label)

    # 営業時間サマリー
    if not open_groups:
        hours_summary = ""
    elif len(open_groups) == 1:
        only_time = next(iter(open_groups.keys()))
        hours_summary = only_time
    else:
        parts = [f"{'・'.join(days)} {t}" for t, days in open_groups.items()]
        hours_summary = " / ".join(parts)

    # 定休日サマリー
    if not closed_days:
        closed_summary = "無休" if open_groups else ""
    elif len(closed_days) == 7:
        closed_summary = "全日休業"
    else:
        closed_summary = "・".join(f"{d}曜" for d in closed_days)

    return hours_summary, closed_summary


class PlacesClient:
    def __init__(self, api_key: str, timeout_sec: int = 12, sleep_sec: float = 0.35):
        if not api_key:
            raise ValueError("GOOGLE_PLACES_API_KEY が .env に設定されていません。")
        self.api_key = api_key
        self.timeout_sec = timeout_sec
        self.sleep_sec = max(0.0, sleep_sec)
        self.session = requests.Session()
        self.api_calls_search = 0
        self.api_calls_details = 0

    def _throttle(self) -> None:
        if self.sleep_sec > 0:
            time.sleep(self.sleep_sec)

    @retry(
        retry=retry_if_exception_type((PlacesTransientError, requests.RequestException)),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1.5, min=1.5, max=15),
        reraise=True,
    )
    def search_place_ids(self, text_query: str, max_results: int = 3) -> List[str]:
        """
        Text Search (IDs Only): Essentials 無料枠（10,000回/月）で Place ID 候補のみ取得
        """
        self._throttle()
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": "places.id",
        }
        payload = {
            "textQuery": text_query,
            "languageCode": "ja",
            "regionCode": "JP",
            "pageSize": max(1, min(max_results, 5)),
        }
        resp = self.session.post(
            PLACES_SEARCH_URL, headers=headers, json=payload, timeout=self.timeout_sec
        )
        self.api_calls_search += 1

        if resp.status_code in (429, 500, 502, 503, 504):
            raise PlacesTransientError(f"Places searchText HTTP {resp.status_code}: {resp.text[:200]}")
        if resp.status_code >= 400:
            raise RuntimeError(f"Places searchText error HTTP {resp.status_code}: {resp.text[:300]}")

        data = resp.json()
        return [
            str(p.get("id")).strip()
            for p in (data.get("places") or [])
            if p.get("id")
        ]

    @retry(
        retry=retry_if_exception_type((PlacesTransientError, requests.RequestException)),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=1.5, min=1.5, max=15),
        reraise=True,
    )
    def get_place_details(self, place_id: str) -> Optional[PlaceDetails]:
        """
        Place Details (Enterprise): 営業状態・住所・営業時間・電話・URL・価格帯を一括取得
        """
        self._throttle()
        url = PLACES_DETAIL_URL.format(place_id=place_id)
        headers = {
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": DETAIL_FIELD_MASK,
        }
        resp = self.session.get(
            url, headers=headers, params={"languageCode": "ja"}, timeout=self.timeout_sec
        )
        self.api_calls_details += 1

        if resp.status_code == 404:
            return None
        if resp.status_code in (429, 500, 502, 503, 504):
            raise PlacesTransientError(f"Places details HTTP {resp.status_code}: {resp.text[:200]}")
        if resp.status_code >= 400:
            raise RuntimeError(f"Places details error HTTP {resp.status_code}: {resp.text[:300]}")

        d = resp.json()
        display_name = str((d.get("displayName") or {}).get("text") or "").strip()
        business_status = str(d.get("businessStatus") or "").strip()
        formatted_addr = str(d.get("formattedAddress") or "").strip()
        clean_addr = strip_japan_address_prefix(formatted_addr)
        phone = str(d.get("nationalPhoneNumber") or "").strip()
        website = str(d.get("websiteUri") or "").strip()
        maps_uri = str(d.get("googleMapsUri") or "").strip()
        price_level = str(d.get("priceLevel") or "").strip()
        price_ja = PRICE_LEVEL_JA.get(price_level, "")

        reg_hours = d.get("regularOpeningHours") or {}
        weekday_desc = [str(x).strip() for x in (reg_hours.get("weekdayDescriptions") or []) if str(x).strip()]
        hours_summary, closed_summary = summarize_opening_hours(weekday_desc)

        return PlaceDetails(
            place_id=str(d.get("id") or place_id).strip(),
            display_name=display_name,
            business_status=business_status,
            formatted_address=formatted_addr,
            clean_address=clean_addr,
            national_phone=phone,
            website_uri=website,
            google_maps_uri=maps_uri,
            price_level=price_level,
            price_level_ja=price_ja,
            weekday_descriptions=weekday_desc,
            hours_summary=hours_summary,
            closed_days_summary=closed_summary,
        )
