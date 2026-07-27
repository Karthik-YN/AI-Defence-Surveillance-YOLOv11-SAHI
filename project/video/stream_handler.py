"""
video/stream_handler.py — OpenCV-based video reader.
Handles file paths, webcam index, and RTSP URLs.
Performs frame skipping and optional resize for performance.
"""
import cv2
import time
from pathlib import Path
from typing import Union

from config import Config, BASE_DIR
from detector.sahi_inference import SAHIDetector
from alert.alert_manager import AlertManager
from dashboard.server import stats
from utils.logger import get_logger

logger = get_logger("video")


class VideoStream:
    def __init__(self, source: Union[str, int], config: Config):
        self._config = config
        self._source = self._resolve_source(source)
        self._frame_skip = max(1, config.get("video.frame_skip", 3))
        self._max_width = config.get("video.max_width", 1280)
        self._display = config.get("video.display", False)

        logger.info(f"VideoStream source: {self._source}")

    # ------------------------------------------------------------------
    def _resolve_source(self, source) -> Union[str, int]:
        if isinstance(source, int):
            return source  # webcam
        s = str(source)
        if s.lower() == "webcam":
            return 0
        if s.startswith("rtsp://") or s.startswith("rtmp://"):
            return s
        # File path — make absolute if relative
        p = Path(s)
        if not p.is_absolute():
            p = BASE_DIR / p
        if not p.exists():
            logger.error(
                f"Video file not found: {p}\n"
                "Run the system once to auto-download the sample video,\n"
                "or place your own MP4 at: data/sample_video.mp4"
            )
        return str(p)

    # ------------------------------------------------------------------
    def _resize(self, frame):
        if self._max_width and frame.shape[1] > self._max_width:
            scale = self._max_width / frame.shape[1]
            new_h = int(frame.shape[0] * scale)
            return cv2.resize(frame, (self._max_width, new_h))
        return frame

    # ------------------------------------------------------------------
    def process(
        self,
        detector: SAHIDetector,
        alert_manager: AlertManager,
        display: bool = False,
    ):
        cap = cv2.VideoCapture(self._source)
        if not cap.isOpened():
            logger.error(f"Cannot open video source: {self._source}")
            stats.update(is_running=False)
            return

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        video_fps = cap.get(cv2.CAP_PROP_FPS) or 25
        logger.info(
            f"Video opened | frames={total_frames} | fps={video_fps:.1f} | "
            f"frame_skip={self._frame_skip}"
        )

        stats.update(
            is_running=True,
            source=str(self._source),
            model_name=detector.model_name,
        )

        frame_idx = 0
        fps_start = time.time()
        fps_count = 0

        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    logger.info("End of video stream.")
                    break

                frame_idx += 1
                stats.increment("frames_processed")

                # Skip frames for performance
                if frame_idx % self._frame_skip != 0:
                    continue

                frame = self._resize(frame)

                # Detect
                detections = detector.detect(frame)
                annotated = detector.draw_detections(frame, detections)

                # Count all detections for stats
                if detections:
                    stats.increment("total_detections", len(detections))
                    for det in detections:
                        stats.increment_class(det.label)

                # Process threat alerts
                alert_manager.process_detections(detections, annotated, detector)

                # FPS tracking
                fps_count += 1
                elapsed = time.time() - fps_start
                if elapsed >= 1.0:
                    stats.update(current_fps=round(fps_count / elapsed, 1))
                    fps_count = 0
                    fps_start = time.time()

                # Display window (optional)
                if display or self._display:
                    cv2.imshow("DRDO Surveillance — Press Q to quit", annotated)
                    if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"), 27):
                        logger.info("User quit display window.")
                        break

        except KeyboardInterrupt:
            logger.info("Interrupted by user.")
        finally:
            cap.release()
            if display or self._display:
                cv2.destroyAllWindows()
            stats.update(is_running=False)
            logger.info(
                f"Processing finished | frames={frame_idx} | "
                f"detections={stats.total_detections} | "
                f"alerts={stats.total_alerts}"
            )
