"""
alert/alert_manager.py — Threat alert orchestrator.

Features:
  * Per-class persistence counter (object must appear N consecutive
    processed frames before triggering an alert)
  * Per-class cooldown (no repeat alert within cooldown window)
  * Saves annotated detection image
  * Generates audio
  * Sends Telegram text + image + audio
  * Updates dashboard stats
"""
from __future__ import annotations

import time
import threading
from datetime import datetime
from pathlib import Path
from typing import List

from config import Config, BASE_DIR
from detector.yolo_model import Detection
from detector.sahi_inference import SAHIDetector
from alert.audio_generator import AudioGenerator
from alert.telegram_service import TelegramService
from utils.gps import GPSProvider
from dashboard.server import stats
from utils.logger import get_logger

logger = get_logger("alert")


class AlertManager:
    def __init__(self, config: Config):
        self._config = config
        self._cooldown = config.get("alert.cooldown_seconds", 30)
        self._persistence = config.get("detection.persistence_frames", 3)
        self._audio_enabled = config.get("alert.audio_enabled", True)
        self._save_images = config.get("alert.save_images", True)

        self._images_dir: Path = config.abs_path("output.images_dir")
        self._audio_dir: Path = BASE_DIR / "outputs" / "audio"
        self._images_dir.mkdir(parents=True, exist_ok=True)
        self._audio_dir.mkdir(parents=True, exist_ok=True)

        self._gps = GPSProvider(config)
        self._audio = AudioGenerator(self._audio_dir)
        self._telegram = TelegramService(
            token=config.get("telegram.bot_token", ""),
            chat_id=config.get("telegram.chat_id", ""),
        )

        # Per-class state (all mutations under _lock)
        self._persistence_counts: dict[str, int] = {}
        self._last_alert_times: dict[str, float] = {}
        self._pending_alert: dict[str, bool] = {}  # label → fire flag
        self._lock = threading.Lock()

        if not config.is_telegram_configured():
            logger.warning(
                "Telegram NOT configured — alerts logged locally only.\n"
                "Edit config.json → telegram.bot_token and telegram.chat_id."
            )

    # ------------------------------------------------------------------
    def process_detections(
        self,
        detections: List[Detection],
        annotated_frame,
        detector: SAHIDetector,
    ):
        threats = [d for d in detections if d.is_threat]
        detected_labels = {d.label for d in threats}

        fire_list: List[Detection] = []

        with self._lock:
            now = time.time()

            # Decay persistence for absent classes
            for lbl in list(self._persistence_counts):
                if lbl not in detected_labels:
                    self._persistence_counts[lbl] = max(
                        0, self._persistence_counts[lbl] - 1
                    )

            for det in threats:
                lbl = det.label
                self._persistence_counts[lbl] = (
                    self._persistence_counts.get(lbl, 0) + 1
                )

                # Gate 1: persistence
                if self._persistence_counts[lbl] < self._persistence:
                    continue

                # Gate 2: cooldown
                if now - self._last_alert_times.get(lbl, 0) < self._cooldown:
                    continue

                self._last_alert_times[lbl] = now
                fire_list.append(det)

        if fire_list:
            # Copy frame once; all alert threads in this batch share the snapshot
            import numpy as np
            frame_copy = np.array(annotated_frame)
            for det in fire_list:
                threading.Thread(
                    target=self._fire_alert,
                    args=(det, frame_copy, detector),
                    daemon=True,
                ).start()

    # ------------------------------------------------------------------
    def _fire_alert(self, det: Detection, frame, detector: SAHIDetector):
        gps = self._gps.get_fix()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # 1) Save image
        image_path: Path | None = None
        if self._save_images:
            try:
                image_path = detector.save_detection_frame(
                    frame, det.threat_name, self._images_dir
                )
                stats.add_image(image_path.name)
            except Exception as e:
                logger.warning(f"Image save failed: {e}")

        # 2) Generate audio
        audio_path: Path | None = None
        if self._audio_enabled:
            try:
                audio_path = self._audio.generate(det.audio_msg)
            except Exception as e:
                logger.warning(f"Audio generation failed: {e}")

        # 3) Build alert text
        alert_text = (
            f"⚠️ <b>DEFENCE ALERT — Threat Detected</b>\n\n"
            f"\U0001f3af Object      : {det.threat_name}\n"
            f"\U0001f6a8 Threat Level : {det.threat_level}\n"
            f"\U0001f4ca Confidence  : {det.confidence:.1%}\n"
            f"\U0001f4cd Location    : {gps.location_name}\n"
            f"\U0001f5fa Maps Link   : {gps.maps_url}\n"
            f"\U0001f550 Time        : {ts}\n"
            f"\U0001f4e1 Coordinates : {gps.latitude:.6f}, {gps.longitude:.6f}"
        )

        logger.warning(
            f"ALERT FIRED | {det.threat_name} | "
            f"conf={det.confidence:.2f} | level={det.threat_level}"
        )

        # 4) Send Telegram
        telegram_results = self._telegram.send_full_alert(
            text=alert_text,
            image_path=image_path,
            audio_path=audio_path,
        )

        # 5) Update dashboard
        alert_record = {
            "time": ts,
            "object": det.threat_name,
            "level": det.threat_level,
            "confidence": f"{det.confidence:.1%}",
            "location": gps.location_name,
            "maps_url": gps.maps_url,
            "image": image_path.name if image_path else None,
            "telegram_sent": any(telegram_results.values()),
        }
        stats.add_alert(alert_record)
        stats.increment("total_alerts")

        logger.info(
            f"Alert complete | telegram={telegram_results} | "
            f"image={image_path.name if image_path else 'none'}"
        )
