"""
utils/setup.py — Zero-friction bootstrap:
  * Creates required directories
  * Downloads sample video (multiple fallbacks → synthetic fallback)
  * Config file is created by config.py on first import
"""
import sys
import time
import threading
import numpy as np
from pathlib import Path

from config import BASE_DIR
from utils.logger import get_logger

logger = get_logger("setup")

# Directories that must exist before the pipeline runs
_REQUIRED_DIRS = [
    BASE_DIR / "data",
    BASE_DIR / "outputs" / "images",
    BASE_DIR / "outputs" / "logs",
    BASE_DIR / "outputs" / "audio",
]

# Publicly accessible sample videos (surveillance / outdoor scenes)
_VIDEO_URLS = [
    "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
    "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/SubaruOutbackOnStreetAndDirt.mp4",
    "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
    "https://www.w3schools.com/html/mov_bbb.mp4",
]

_SAMPLE_VIDEO = BASE_DIR / "data" / "sample_video.mp4"


# ---------------------------------------------------------------------------
# Directory creation
# ---------------------------------------------------------------------------

def _create_directories():
    for d in _REQUIRED_DIRS:
        d.mkdir(parents=True, exist_ok=True)
    logger.info("Required directories verified.")


# ---------------------------------------------------------------------------
# Video download helpers
# ---------------------------------------------------------------------------

def _download_file(url: str, dest: Path, timeout: int = 30) -> bool:
    try:
        import requests
        from tqdm import tqdm

        resp = requests.get(url, stream=True, timeout=timeout)
        resp.raise_for_status()
        total = int(resp.headers.get("content-length", 0))
        with open(dest, "wb") as f, tqdm(
            total=total, unit="B", unit_scale=True,
            desc=dest.name, leave=False
        ) as bar:
            for chunk in resp.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)
                    bar.update(len(chunk))
        return True
    except Exception as e:
        logger.debug(f"Download failed from {url}: {e}")
        if dest.exists() and dest.stat().st_size == 0:
            dest.unlink()
        return False


def _create_synthetic_video(dest: Path):
    """
    Generates a synthetic surveillance-style video using OpenCV.
    Moving bounding-box-shaped objects simulate a scene.
    Note: a COCO-trained neural network will not detect these as real objects
    — this exists solely so the pipeline runs end-to-end without a real video.
    """
    try:
        import cv2

        W, H, FPS, DURATION = 640, 480, 20, 30
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out = cv2.VideoWriter(str(dest), fourcc, FPS, (W, H))
        total = FPS * DURATION
        rng = np.random.default_rng(42)

        for i in range(total):
            frame = np.full((H, W, 3), (20, 30, 20), dtype=np.uint8)

            # Simulated moving objects
            for j, (base_x, base_y, w, h, color) in enumerate([
                (80, 180, 35, 90, (180, 120, 80)),   # person-shaped
                (400, 200, 60, 40, (100, 100, 180)),  # vehicle-shaped
                (250, 100, 20, 20, (200, 200, 50)),   # small object
            ]):
                dx = int(60 * np.sin((i + j * 30) / 40))
                dy = int(20 * np.cos((i + j * 20) / 25))
                x1 = max(0, base_x + dx)
                y1 = max(0, base_y + dy)
                x2 = min(W - 1, x1 + w)
                y2 = min(H - 1, y1 + h)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, -1)

            # Camera noise
            noise = rng.integers(0, 15, (H, W, 3), dtype=np.uint8)
            frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

            # Timestamp overlay
            ts = time.strftime("%Y-%m-%d %H:%M:%S")
            cv2.putText(
                frame, f"CAM-01  {ts}",
                (10, H - 12), cv2.FONT_HERSHEY_SIMPLEX,
                0.45, (0, 255, 0), 1, cv2.LINE_AA
            )

            # Scanline effect (every other row dimmed)
            frame[::2, :] = (frame[::2, :] * 0.85).astype(np.uint8)

            out.write(frame)

        out.release()
        logger.info(f"Synthetic demo video created: {dest}")
    except Exception as e:
        logger.error(f"Could not create synthetic video: {e}")


def _ensure_sample_video():
    if _SAMPLE_VIDEO.exists() and _SAMPLE_VIDEO.stat().st_size > 10_000:
        logger.info(f"Sample video already present: {_SAMPLE_VIDEO}")
        return

    logger.info("Sample video not found — attempting download...")
    for url in _VIDEO_URLS:
        logger.info(f"  Trying: {url}")
        if _download_file(url, _SAMPLE_VIDEO):
            logger.info(f"Sample video downloaded successfully.")
            return

    logger.warning("All downloads failed. Generating synthetic demo video...")
    _create_synthetic_video(_SAMPLE_VIDEO)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run_setup():
    """Call this once at startup — idempotent and fast on subsequent runs."""
    print("=" * 60)
    print("  DRDO Surveillance System — Initialising")
    print("=" * 60)

    _create_directories()
    _ensure_sample_video()

    print("[Setup] Initialisation complete.\n")
