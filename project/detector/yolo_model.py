"""
detector/yolo_model.py — YOLO model loader.
Tries YOLOv11 first, falls back to YOLOv8 if unavailable.
"""
import torch
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Tuple

from config import Config, THREAT_CLASSES
from utils.logger import get_logger

logger = get_logger("yolo")


@dataclass
class Detection:
    label: str           # COCO class name
    threat_name: str     # Human-readable threat label
    threat_level: str    # CRITICAL / HIGH / MEDIUM / LOW
    confidence: float
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    color: Tuple[int, int, int]      # BGR draw color
    audio_msg: str = ""
    is_threat: bool = False


class YOLOModel:
    def __init__(self, config: Config):
        self._config = config
        self._model = None
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model_name = ""
        self._load_model()

    # ------------------------------------------------------------------
    def _load_model(self):
        primary = self._config.get("detection.model", "yolo11n.pt")
        fallback = self._config.get("detection.fallback_model", "yolov8n.pt")

        for name in (primary, fallback):
            try:
                from ultralytics import YOLO
                logger.info(f"Loading {name} on {self._device} …")
                self._model = YOLO(name)
                self._model.to(self._device)
                self.model_name = name
                logger.info(f"Model loaded: {name}")
                return
            except Exception as e:
                logger.warning(f"Could not load {name}: {e}")

        raise RuntimeError(
            "Failed to load any YOLO model. "
            "Run: pip install ultralytics"
        )

    # ------------------------------------------------------------------
    def predict(self, frame_bgr) -> List[Detection]:
        """Run standard (non-SAHI) YOLO inference on a BGR numpy frame."""
        conf = self._config.get("detection.confidence", 0.25)
        iou = self._config.get("detection.iou_threshold", 0.45)

        results = self._model(
            frame_bgr,
            conf=conf,
            iou=iou,
            verbose=False,
            device=self._device,
        )

        detections: List[Detection] = []
        for r in results:
            for box in r.boxes:
                cls_id = int(box.cls[0])
                label = self._model.names[cls_id]
                conf_score = float(box.conf[0])
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                detections.append(
                    self._make_detection(label, conf_score, (x1, y1, x2, y2))
                )
        return detections

    # ------------------------------------------------------------------
    @staticmethod
    def _make_detection(label: str, conf: float, bbox) -> Detection:
        info = THREAT_CLASSES.get(label)
        is_threat = info is not None
        return Detection(
            label=label,
            threat_name=info["threat_name"] if info else label.title(),
            threat_level=info["threat_level"] if info else "LOW",
            confidence=conf,
            bbox=bbox,
            color=info["color"] if info else (0, 255, 0),
            audio_msg=info.get("audio_msg", "") if info else "",
            is_threat=is_threat,
        )

    # ------------------------------------------------------------------
    @property
    def model(self):
        return self._model

    @property
    def device(self):
        return self._device
