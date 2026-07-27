"""
alert/telegram_service.py — Telegram Bot API client.
Uses raw requests (no extra library) for maximum compatibility.

Setup (2 steps):
  1. Message @BotFather on Telegram → /newbot → copy the token
  2. Message your bot once, then visit:
       https://api.telegram.org/bot<TOKEN>/getUpdates
     Copy the "chat" → "id" value.
  Set both in config.json under telegram.bot_token and telegram.chat_id.
"""
from __future__ import annotations

import requests
from pathlib import Path

from utils.logger import get_logger

logger = get_logger("telegram")

_BASE = "https://api.telegram.org/bot{token}/{method}"
_TIMEOUT = 20  # seconds


class TelegramService:
    def __init__(self, token: str, chat_id: str):
        self._token = token
        self._chat_id = str(chat_id)
        self._ok = bool(token and chat_id)

    # ------------------------------------------------------------------
    def _url(self, method: str) -> str:
        return _BASE.format(token=self._token, method=method)

    # ------------------------------------------------------------------
    def send_text(self, text: str) -> bool:
        if not self._ok:
            return False
        try:
            resp = requests.post(
                self._url("sendMessage"),
                json={
                    "chat_id": self._chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": False,
                },
                timeout=_TIMEOUT,
            )
            data = resp.json()
            if not data.get("ok"):
                logger.warning(f"Telegram sendMessage failed: {data.get('description')}")
                return False
            logger.info("Telegram text alert sent.")
            return True
        except Exception as e:
            logger.warning(f"Telegram sendMessage error: {e}")
            return False

    # ------------------------------------------------------------------
    def send_photo(self, image_path: Path | None, caption: str = "") -> bool:
        if not self._ok or not image_path or not image_path.exists():
            return False
        try:
            with open(image_path, "rb") as f:
                resp = requests.post(
                    self._url("sendPhoto"),
                    data={"chat_id": self._chat_id, "caption": caption[:1024]},
                    files={"photo": f},
                    timeout=_TIMEOUT,
                )
            data = resp.json()
            if not data.get("ok"):
                logger.warning(f"Telegram sendPhoto failed: {data.get('description')}")
                return False
            logger.info("Telegram image alert sent.")
            return True
        except Exception as e:
            logger.warning(f"Telegram sendPhoto error: {e}")
            return False

    # ------------------------------------------------------------------
    def send_audio(self, audio_path: Path | None, caption: str = "") -> bool:
        if not self._ok or not audio_path or not audio_path.exists():
            return False
        try:
            with open(audio_path, "rb") as f:
                resp = requests.post(
                    self._url("sendAudio"),
                    data={"chat_id": self._chat_id, "caption": caption[:1024]},
                    files={"audio": f},
                    timeout=_TIMEOUT,
                )
            data = resp.json()
            if not data.get("ok"):
                logger.warning(f"Telegram sendAudio failed: {data.get('description')}")
                return False
            logger.info("Telegram audio alert sent.")
            return True
        except Exception as e:
            logger.warning(f"Telegram sendAudio error: {e}")
            return False

    # ------------------------------------------------------------------
    def send_full_alert(
        self,
        text: str,
        image_path: Path | None = None,
        audio_path: Path | None = None,
    ) -> dict[str, bool]:
        results = {
            "text": self.send_text(text),
            "image": self.send_photo(image_path) if image_path else False,
            "audio": self.send_audio(audio_path) if audio_path else False,
        }
        return results
