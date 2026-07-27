"""
detector/sahi_inference.py — SAHI-powered sliced inference.
Falls back gracefully to standard YOLO if SAHI is unavailable.
"""
import cv2
import numpy as np
from typing import List, Tuple
from pathlib import Path
from datetime import datetime

from config import Config, THREAT_CLASSES
from detector.yolo_model import YOLOModel, Detection
from utils.logger import get_logger

logger = get_logger("sahi")

try:
    from sahi import AutoDetectionModel
    from sahi.predict import get_sliced_prediction
    _SAHI_AVAILABLE = True
    logger.info("SAHI library loaded successfully.")
except ImportError:
    _SAHI_AVAILABLE = False
    logger.warning("SAHI not available — using standard YOLO inference.")


class SAHIDetector:
    """
    Wraps YOLO + SAHI. Provides detect() and draw_detections() methods.
    """

    def __init__(self, config: Config):
        self._config = config
        self._yolo = YOLOModel(config)
        self._sahi_model = None
        self._use_sahi = config.get("detection.use_sahi", True) and _SAHI_AVAILABLE

        if self._use_sahi:
            self._init_sahi()

        self.model_name = self._yolo.model_name
        logger.info(
            f"Detector ready | SAHI={'ON' if self._use_sahi else 'OFF'} | "
            f"Model={self.model_name} | Device={self._yolo.device}"
        )

    # ------------------------------------------------------------------
    def _init_sahi(self):
        conf = self._config.get("detection.confidence", 0.25)
        try:
            self._sahi_model = AutoDetectionModel.from_pretrained(
                model_type="ultralytics",
                model_path=self._yolo.model_name,
                confidence_threshold=conf,
                device=self._yolo.device,
            )
            logger.info("SAHI AutoDetectionModel initialised.")
        except Exception as e:
            logger.warning(f"SAHI model init failed ({e}), falling back to standard YOLO.")
            self._use_sahi = False

    # ------------------------------------------------------------------
    def detect(self, frame_bgr: np.ndarray) -> List[Detection]:
        """Run detection and return list of Detection objects (threats + non-threats)."""
        if self._use_sahi and self._sahi_model:
            return self._detect_sahi(frame_bgr)
        return self._yolo.predict(frame_bgr)

    # ------------------------------------------------------------------
    def _detect_sahi(self, frame_bgr: np.ndarray) -> List[Detection]:
        sh = self._config.get("detection.slice_height", 640)
        sw = self._config.get("detection.slice_width", 640)
        ovr = self._config.get("detection.overlap_ratio", 0.2)

        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

        try:
            result = get_sliced_prediction(
                frame_rgb,
                self._sahi_model,
                slice_height=sh,
                slice_width=sw,
                overlap_height_ratio=ovr,
                overlap_width_ratio=ovr,
                verbose=0,
            )
        except Exception as e:
            logger.warning(f"SAHI inference error ({e}), falling back for this frame.")
            return self._yolo.predict(frame_bgr)

        detections: List[Detection] = []
        for pred in result.object_prediction_list:
            label = pred.category.name
            conf = float(pred.score.value)
            xyxy = pred.bbox.to_xyxy()
            bbox = (int(xyxy[0]), int(xyxy[1]), int(xyxy[2]), int(xyxy[3]))
            detections.append(
                YOLOModel._make_detection(label, conf, bbox)
            )
        return detections

    # ------------------------------------------------------------------
    def draw_detections(
        self,
        frame_bgr: np.ndarray,
        detections: List[Detection],
    ) -> np.ndarray:
        """Draw bounding boxes and labels on a copy of the frame."""
        out = frame_bgr.copy()
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            color = det.color
            thick = 3 if det.is_threat else 1

            cv2.rectangle(out, (x1, y1), (x2, y2), color, thick)

            label_text = (
                f"[{det.threat_level}] {det.threat_name} {det.confidence:.2f}"
                if det.is_threat
                else f"{det.label} {det.confidence:.2f}"
            )

            # Background pill for readability
            (tw, th), _ = cv2.getTextSize(
                label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1
            )
            cv2.rectangle(
                out, (x1, y1 - th - 8), (x1 + tw + 4, y1), color, -1
            )
            cv2.putText(
                out, label_text,
                (x1 + 2, y1 - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                (255, 255, 255), 1, cv2.LINE_AA
            )

        # Overlay: timestamp + mode
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        mode = "SAHI+YOLO" if self._use_sahi else "YOLO"
        cv2.putText(
            out, f"{ts}  [{mode}]",
            (8, out.shape[0] - 10),
            cv2.FONT_HERSHEY_SIMPLEX, 0.45,
            (0, 255, 80), 1, cv2.LINE_AA,
        )
        return out

    # ------------------------------------------------------------------
    def save_detection_frame(
        self,
        frame: np.ndarray,
        label: str,
        images_dir: Path,
    ) -> Path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        fname = f"detect_{label.replace(' ', '_')}_{ts}.jpg"
        dest = images_dir / fname
        cv2.imwrite(str(dest), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return dest
