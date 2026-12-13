#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
公式サイトHTML取得 ＋ Gemini API 補完チェッカー (web_gemini_checker.py)

方針（誤更新防止）:
- Google Places API では拾えない「入館料・料金改定」「移転・休業のお知らせ」を公式サイトから検知する。
- ハルシネーションによる誤書き換えを防ぐため、ここで検知した内容は自動上書きせず、
  常に「要手動確認」アラートとしてメール通知のみ行う。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Dict, List, Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger("spot_patrol.web_gemini")

GEMINI_ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)

FALLBACK_GEMINI_MODELS = [
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-2.5-flash",
]


class WebGeminiChecker:
    def __init__(
        self,
        enabled: bool,
        api_key: str,
        model: str = "gemini-flash-lite-latest",
        timeout_sec: int = 12,
    ):
        self.enabled = bool(enabled and api_key)
        self.api_key = api_key
        self.model = model or "gemini-flash-lite-latest"
        self.timeout_sec = timeout_sec
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (compatible; TourSpotPatrolBot/1.0; "
                    "+https://ojuken-navi.com/agents/)"
                )
            }
        )
        self.gemini_calls = 0
        self._resolved_model: Optional[str] = None
        self._dead_models: set[str] = set()

    def _fetch_page_text(self, url: str, max_chars: int = 4500) -> Optional[str]:
        if not url or not re.match(r"^https?://", url, flags=re.IGNORECASE):
            return None
        try:
            resp = self.session.get(url, timeout=self.timeout_sec, allow_redirects=True)
            if resp.status_code >= 400:
                return None
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" not in ctype and "text/plain" not in ctype:
                return None
            resp.encoding = resp.apparent_encoding or resp.encoding or "utf-8"
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg", "iframe"]):
                tag.decompose()
            text = re.sub(r"\s+", " ", soup.get_text(separator=" ")).strip()
            return text[:max_chars] if text else None
        except Exception as exc:
            logger.debug("Web取得スキップ (%s): %s", url, exc)
            return None

    def check_official_site(
        self,
        spot_name: str,
        website_url: str,
        current_features: str,
        current_hours: str,
    ) -> List[str]:
        """
        公式サイト本文から「明らかな入館料・価格変更」「閉店・移転・長期休業」のみを抽出。
        問題なければ空リスト、要確認事項があれば人間向けの簡潔な指摘リストを返す。
        """
        if not self.enabled or not website_url:
            return []

        page_text = self._fetch_page_text(website_url)
        if not page_text:
            return []

        prompt = f"""あなたは観光スポットDBの品質監査アシスタントです。
以下の「既存DB記載内容」と「公式サイトの最新テキスト」を比較し、
【確実な根拠がテキスト内にある場合のみ】以下の2点を検知してください。
1. 閉業・閉店・移転・長期休業に関する明確なお知らせ
2. 入館料・入場料・価格帯の明らかな改定（DB記載の金額と公式サイトの金額が明確に食い違う場合のみ）

推測や曖昧な違いは無視し、必ず以下のJSON形式のみで返答してください。
{{"alerts": ["簡潔な指摘文（根拠となる数値や日付を明記）"]}}
明確な変更や異常がなければ {{"alerts": []}} を返してください。

【スポット名】{spot_name}
【既存DBの営業時間】{current_hours or "記載なし"}
【既存DBの特色・料金メモ】{current_features or "記載なし"}
【公式サイト本文抜粋】
{page_text}
"""
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1},
        }

        # 動作実績のあるモデルを優先し、404/429 時は自動でフォールバック（成功モデルをキャッシュ）
        candidates: List[str] = []
        if self._resolved_model:
            candidates.append(self._resolved_model)
        for m_name in [self.model, *FALLBACK_GEMINI_MODELS]:
            if m_name and m_name not in candidates and m_name not in self._dead_models:
                candidates.append(m_name)

        for model_name in candidates:
            url = GEMINI_ENDPOINT.format(model=model_name)
            try:
                resp = self.session.post(
                    url,
                    params={"key": self.api_key},
                    json=payload,
                    timeout=max(self.timeout_sec, 18),
                )
                self.gemini_calls += 1
                if resp.status_code == 404:
                    logger.info("Gemini モデル %s は 404 のため別モデルへフォールバックします", model_name)
                    self._dead_models.add(model_name)
                    continue
                if resp.status_code == 429:
                    logger.warning("Gemini モデル %s がレート制限(429)のためフォールバックします", model_name)
                    continue
                if resp.status_code >= 400:
                    logger.warning("Gemini API HTTP %s (%s / model=%s)", resp.status_code, spot_name, model_name)
                    return []

                self._resolved_model = model_name
                body = resp.json()
                raw_text = (
                    body.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                m = re.search(r"\{.*\}", raw_text, flags=re.DOTALL)
                if not m:
                    return []
                parsed: Dict[str, object] = json.loads(m.group(0))
                alerts = parsed.get("alerts")
                if isinstance(alerts, list):
                    return [str(a).strip() for a in alerts if str(a).strip()][:3]
                return []
            except Exception as exc:
                logger.warning("Gemini補完チェック失敗 (%s / model=%s): %s", spot_name, model_name, exc)
                return []
        return []
