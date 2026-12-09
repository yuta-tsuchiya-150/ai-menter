#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gmail IMAP 新着メール監視モジュール (mail_watcher.py)

機能:
1. t1738315@gmail.com へ IMAP over SSL (imap.gmail.com:993) で接続（Googleアプリパスワード使用）
2. BODY.PEEK を用いて Gmail 側の未読状態を維持したまま直近メールを取得
3. 稼働中エージェント・運営サイト関連のキーワードで自動フィルタ＆カテゴリ分類
4. SQLite (mail_alerts) へ重複なく保存し、ダッシュボード上で新着通知を表示
"""

from __future__ import annotations

import email
import email.header
import email.utils
import imaplib
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from html import unescape
from typing import Any, Dict, List, Optional, Tuple

JST = timezone(timedelta(hours=9))

DEFAULT_KEYWORDS = [
    "AI教材品質監査システム",
    "初心者マニュアル",
    "audit_manual_integrity",
    "DataSearchHub",
    "ojuken",
    "お受験",
    "fx_support",
    "FXサポート",
    "ai-starter-pack",
    "conohawing",
    "ConoHa",
    "160.251.210.49",
    "mail1061.conoha.ne.jp",
    "tours",
    "Custom Tour Request",
    "カスタムツアー",
    "REQ-",
    "インバウンド",
    "お問い合わせ",
    "問い合わせ",
    "contact",
    "Stripe",
    "決済",
    "申込",
    "GitHub",
    "Render",
    "エラー",
    "異常",
    "要確認",
    "アラート",
    "cron",
    "systemd",
]

CATEGORY_RULES: List[Tuple[str, List[str]]] = [
    ("カスタムツアー申込", ["Custom Tour Request", "カスタムツアー", "REQ-"]),
    ("マニュアル監査", ["AI教材品質監査システム", "初心者マニュアル", "audit_manual_integrity", "要確認"]),
    ("サイト・問い合わせ", ["お問い合わせ", "問い合わせ", "contact", "申込", "tours", "インバウンド", "ai-starter-pack"]),
    ("お受験アプリ", ["DataSearchHub", "ojuken", "お受験"]),
    ("FXアプリ", ["fx_support", "FXサポート", "FX"]),
    ("決済・Stripe", ["Stripe", "決済", "invoice", "payment", "receipt"]),
    ("サーバー・インフラ", ["ConoHa", "conohawing", "160.251.210.49", "Render", "cron", "systemd", "SSL", "ドメイン"]),
    ("GitHub・開発", ["GitHub", "pull request", "workflow", "commit", "dependabot"]),
]


def _now_jst() -> str:
    return datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S")


def decode_mime_header(raw_value: Optional[str]) -> str:
    if not raw_value:
        return ""
    parts = email.header.decode_header(raw_value)
    decoded_chunks: List[str] = []
    for chunk, charset in parts:
        if isinstance(chunk, bytes):
            enc = charset or "utf-8"
            try:
                decoded_chunks.append(chunk.decode(enc, errors="replace"))
            except LookupError:
                decoded_chunks.append(chunk.decode("utf-8", errors="replace"))
        else:
            decoded_chunks.append(str(chunk))
    return "".join(decoded_chunks).strip()


def _strip_html(html_text: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html_text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def extract_snippet(msg: email.message.Message, max_len: int = 240) -> str:
    plain_text = ""
    html_text = ""

    if msg.is_multipart():
        for part in msg.walk():
            ctype = (part.get_content_type() or "").lower()
            disp = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disp:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="replace")
            except LookupError:
                decoded = payload.decode("utf-8", errors="replace")
            if ctype == "text/plain" and not plain_text:
                plain_text = decoded
            elif ctype == "text/html" and not html_text:
                html_text = decoded
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="replace")
            except LookupError:
                decoded = payload.decode("utf-8", errors="replace")
            if (msg.get_content_type() or "").lower() == "text/html":
                html_text = decoded
            else:
                plain_text = decoded

    raw = plain_text.strip() if plain_text.strip() else _strip_html(html_text)
    cleaned = re.sub(r"\s+", " ", raw).strip()
    if len(cleaned) > max_len:
        return cleaned[: max_len - 1] + "…"
    return cleaned


def parse_mail_date_jst(raw_date: Optional[str]) -> str:
    if not raw_date:
        return _now_jst()
    try:
        dt = email.utils.parsedate_to_datetime(raw_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(JST).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return _now_jst()


def classify_category(subject: str, sender: str, snippet: str) -> str:
    hay = f"{subject} {sender} {snippet}".lower()
    for category, words in CATEGORY_RULES:
        if any(w.lower() in hay for w in words):
            return category
    return "エージェント・サイト関連"


class GmailMailWatcher:
    def __init__(self, storage):
        self.storage = storage
        self.gmail_address = os.getenv("GMAIL_ADDRESS", "t1738315@gmail.com").strip()
        self.gmail_app_password = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
        self.imap_host = os.getenv("GMAIL_IMAP_HOST", "imap.gmail.com").strip()
        self.imap_port = int(os.getenv("GMAIL_IMAP_PORT", "993"))
        self.filter_mode = os.getenv("GMAIL_FILTER_MODE", "related_only").strip().lower()
        self.lookback_days = int(os.getenv("GMAIL_LOOKBACK_DAYS", "7"))
        self.max_fetch = int(os.getenv("GMAIL_MAX_FETCH", "30"))
        self.poll_interval_sec = int(os.getenv("GMAIL_POLL_INTERVAL_SEC", "180"))

        extra_kw = os.getenv("GMAIL_EXTRA_KEYWORDS", "").strip()
        self.keywords = list(DEFAULT_KEYWORDS)
        if extra_kw:
            self.keywords.extend([k.strip() for k in extra_kw.split(",") if k.strip()])

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self.last_sync_at: str = ""
        self.last_sync_status: str = "unconfigured" if not self.is_configured() else "idle"
        self.last_sync_error: str = ""
        self.last_fetched_count: int = 0

    def is_configured(self) -> bool:
        return bool(self.gmail_address and self.gmail_app_password)

    def get_status(self) -> Dict[str, Any]:
        return {
            "configured": self.is_configured(),
            "gmail_address": self.gmail_address,
            "filter_mode": self.filter_mode,
            "poll_interval_sec": self.poll_interval_sec,
            "last_sync_at": self.last_sync_at,
            "last_sync_status": self.last_sync_status,
            "last_sync_error": self.last_sync_error,
            "last_fetched_count": self.last_fetched_count,
        }

    def _matches_filter(self, subject: str, sender: str, snippet: str) -> Tuple[bool, str]:
        if self.filter_mode == "all_inbox":
            return True, "all_inbox"
        hay = f"{subject} {sender} {snippet}".lower()
        for kw in self.keywords:
            if kw.lower() in hay:
                return True, kw
        return False, ""

    def sync_now(self) -> Dict[str, Any]:
        """Gmail IMAP へ接続して新着メールを同期（BODY.PEEK で既読化しない）"""
        if not self.is_configured():
            self.last_sync_status = "unconfigured"
            self.last_sync_error = "GMAIL_APP_PASSWORD が未設定です（agent_dashboard/.env に設定してください）"
            return {
                "ok": False,
                "configured": False,
                "inserted": 0,
                "checked": 0,
                "message": self.last_sync_error,
            }

        with self._lock:
            imap = None
            try:
                imap = imaplib.IMAP4_SSL(self.imap_host, self.imap_port, timeout=15)
                imap.login(self.gmail_address, self.gmail_app_password)
                imap.select("INBOX", readonly=True)

                since_str = (datetime.now(JST) - timedelta(days=self.lookback_days)).strftime("%d-%b-%Y")
                typ, data = imap.uid("search", None, f'(SINCE "{since_str}")')
                if typ != "OK" or not data or not data[0]:
                    self.last_sync_at = _now_jst()
                    self.last_sync_status = "ok"
                    self.last_sync_error = ""
                    self.last_fetched_count = 0
                    return {"ok": True, "configured": True, "inserted": 0, "checked": 0, "message": "新着メールなし"}

                uids = data[0].split()
                recent_uids = uids[-self.max_fetch :]
                inserted = 0
                checked = 0

                for uid_bytes in reversed(recent_uids):
                    uid_str = uid_bytes.decode("ascii", errors="ignore")
                    checked += 1
                    ftyp, msg_data = imap.uid("fetch", uid_str, "(BODY.PEEK[])")
                    if ftyp != "OK" or not msg_data:
                        continue
                    raw_bytes = None
                    for item in msg_data:
                        if isinstance(item, tuple) and len(item) >= 2:
                            raw_bytes = item[1]
                            break
                    if not raw_bytes:
                        continue

                    msg = email.message_from_bytes(raw_bytes)
                    message_id = (msg.get("Message-ID") or f"gmail-uid-{uid_str}").strip()
                    subject = decode_mime_header(msg.get("Subject")) or "（件名なし）"
                    sender = decode_mime_header(msg.get("From")) or "（送信元不明）"
                    received_at = parse_mail_date_jst(msg.get("Date"))
                    snippet = extract_snippet(msg)

                    matched, matched_kw = self._matches_filter(subject, sender, snippet)
                    if not matched:
                        continue

                    category = classify_category(subject, sender, snippet)
                    was_inserted = self.storage.upsert_mail_alert(
                        message_id=message_id,
                        sender=sender,
                        subject=subject,
                        snippet=snippet,
                        received_at=received_at,
                        category=category,
                        source="gmail_imap",
                        matched_keyword=matched_kw,
                    )
                    if was_inserted:
                        inserted += 1

                self.last_sync_at = _now_jst()
                self.last_sync_status = "ok"
                self.last_sync_error = ""
                self.last_fetched_count = inserted
                return {
                    "ok": True,
                    "configured": True,
                    "inserted": inserted,
                    "checked": checked,
                    "message": f"{checked}件スキャンし、新規{inserted}件を取り込みました",
                }
            except Exception as e:
                self.last_sync_at = _now_jst()
                self.last_sync_status = "error"
                self.last_sync_error = str(e)
                return {
                    "ok": False,
                    "configured": True,
                    "inserted": 0,
                    "checked": 0,
                    "message": f"Gmail接続エラー: {e}",
                }
            finally:
                if imap is not None:
                    try:
                        imap.logout()
                    except Exception:
                        pass

    def start_background_polling(self) -> None:
        if not self.is_configured():
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()

        def _loop():
            # 起動直後に初回同期
            self.sync_now()
            while not self._stop_event.wait(self.poll_interval_sec):
                self.sync_now()

        self._thread = threading.Thread(target=_loop, name="gmail-mail-watcher", daemon=True)
        self._thread.start()

    def stop_background_polling(self) -> None:
        self._stop_event.set()
