"""
config.py — Auto-generated config loader.
Creates config.json with safe defaults on first run.
Import `cfg` anywhere to access settings.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.resolve()
CONFIG_FILE = BASE_DIR / "config.json"

_DEFAULTS = {
    "telegram": {
        "bot_token": "YOUR_BOT_TOKEN_HERE",
        "chat_id": "YOUR_CHAT_ID_HERE",
        "enabled": False
    },
    "video": {
        "source": "data/sample_video.mp4",
        "frame_skip": 3,
        "display": False,
        "max_width": 1280
    },
    "detection": {
        "model": "yolo11n.pt",
        "fallback_model": "yolov8n.pt",
        "confidence": 0.25,
        "iou_threshold": 0.45,
        "use_sahi": True,
        "slice_height": 640,
        "slice_width": 640,
        "overlap_ratio": 0.2,
        "persistence_frames": 3
    },
    "gps": {
        "latitude": 28.6139,
        "longitude": 77.2090,
        "location_name": "Defence HQ, New Delhi, India"
    },
    "alert": {
        "cooldown_seconds": 30,
        "audio_enabled": True,
        "save_images": True
    },
    "dashboard": {
        "enabled": True,
        "port": 5000,
        "host": "0.0.0.0"
    },
    "output": {
        "images_dir": "outputs/images",
        "logs_dir": "outputs/logs"
    }
}

# Threat class definitions mapped from COCO labels to defence contexts
THREAT_CLASSES = {
    "person": {
        "threat_name": "Intruder",
        "threat_level": "HIGH",
        "color": (0, 0, 255),
        "audio_msg": "Warning! Intruder detected in secured area."
    },
    "knife": {
        "threat_name": "Armed Threat - Knife",
        "threat_level": "CRITICAL",
        "color": (0, 0, 180),
        "audio_msg": "Critical! Armed intruder with knife detected."
    },
    "scissors": {
        "threat_name": "Sharp Object",
        "threat_level": "MEDIUM",
        "color": (0, 140, 255),
        "audio_msg": "Warning! Suspicious sharp object detected."
    },
    "truck": {
        "threat_name": "Military Vehicle",
        "threat_level": "HIGH",
        "color": (0, 0, 200),
        "audio_msg": "Warning! Unidentified military vehicle detected."
    },
    "car": {
        "threat_name": "Suspicious Vehicle",
        "threat_level": "MEDIUM",
        "color": (0, 100, 220),
        "audio_msg": "Warning! Suspicious vehicle in restricted area."
    },
    "motorcycle": {
        "threat_name": "Suspicious Motorcycle",
        "threat_level": "MEDIUM",
        "color": (0, 80, 240),
        "audio_msg": "Warning! Suspicious motorcycle detected."
    },
    "bus": {
        "threat_name": "Large Transport",
        "threat_level": "HIGH",
        "color": (0, 0, 200),
        "audio_msg": "Warning! Large unidentified transport detected."
    },
    "airplane": {
        "threat_name": "Aerial Threat / Drone",
        "threat_level": "CRITICAL",
        "color": (255, 0, 0),
        "audio_msg": "Critical! Aerial threat or drone detected."
    },
    "bird": {
        "threat_name": "Possible UAV / Drone",
        "threat_level": "LOW",
        "color": (200, 50, 50),
        "audio_msg": "Alert! Unidentified flying object detected."
    },
    "backpack": {
        "threat_name": "Suspicious Package",
        "threat_level": "MEDIUM",
        "color": (0, 140, 255),
        "audio_msg": "Warning! Suspicious package detected."
    },
    "suitcase": {
        "threat_name": "Suspicious Luggage",
        "threat_level": "HIGH",
        "color": (0, 120, 255),
        "audio_msg": "Warning! Suspicious unattended luggage detected."
    },
    "bicycle": {
        "threat_name": "Suspicious Bicycle",
        "threat_level": "LOW",
        "color": (0, 200, 255),
        "audio_msg": "Alert! Suspicious bicycle in restricted zone."
    },
    "boat": {
        "threat_name": "Suspicious Watercraft",
        "threat_level": "MEDIUM",
        "color": (255, 100, 0),
        "audio_msg": "Warning! Suspicious watercraft detected."
    },
}

THREAT_LEVEL_COLORS = {
    "CRITICAL": (0, 0, 255),
    "HIGH": (0, 80, 255),
    "MEDIUM": (0, 165, 255),
    "LOW": (0, 255, 255),
}


class Config:
    def __init__(self, config_path: str | None = None):
        path = Path(config_path) if config_path else CONFIG_FILE
        if not path.is_absolute():
            path = BASE_DIR / path

        if path.exists():
            try:
                with open(path, "r") as f:
                    loaded = json.load(f)
                self._data = self._merge(_DEFAULTS, loaded)
            except (json.JSONDecodeError, OSError):
                self._data = _DEFAULTS.copy()
        else:
            self._data = _DEFAULTS.copy()
            try:
                with open(path, "w") as f:
                    json.dump(self._data, f, indent=2)
                print(f"[Config] Created default config at {path}")
            except OSError as e:
                print(f"[Config] Warning: could not save config: {e}")

    def _merge(self, base: dict, override: dict) -> dict:
        result = base.copy()
        for k, v in override.items():
            if k in result and isinstance(result[k], dict) and isinstance(v, dict):
                result[k] = self._merge(result[k], v)
            else:
                result[k] = v
        return result

    def get(self, key: str, default=None):
        parts = key.split(".")
        val = self._data
        for p in parts:
            if isinstance(val, dict) and p in val:
                val = val[p]
            else:
                return default
        return val

    def set(self, key: str, value):
        parts = key.split(".")
        d = self._data
        for p in parts[:-1]:
            d = d.setdefault(p, {})
        d[parts[-1]] = value

    def is_telegram_configured(self) -> bool:
        token = self.get("telegram.bot_token", "")
        chat_id = self.get("telegram.chat_id", "")
        return (
            token not in ("", "YOUR_BOT_TOKEN_HERE")
            and chat_id not in ("", "YOUR_CHAT_ID_HERE")
        )

    def abs_path(self, rel_key: str) -> Path:
        rel = self.get(rel_key, "")
        p = Path(rel)
        if not p.is_absolute():
            p = BASE_DIR / p
        return p
