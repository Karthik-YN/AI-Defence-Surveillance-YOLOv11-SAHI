#!/usr/bin/env python3
"""
main.py — DRDO Real-Time Surveillance System
YOLOv11 + SAHI | Telegram Alerts | GPS | Web Dashboard

Usage:
  python main.py                      # default: data/sample_video.mp4
  python main.py --source webcam      # webcam
  python main.py --source rtsp://...  # IP camera
  python main.py --display            # show OpenCV window
  python main.py --no-dashboard       # disable web dashboard
"""

import sys
import argparse
import threading
from pathlib import Path

# Ensure project root is on sys.path regardless of how main.py is invoked
_ROOT = Path(__file__).parent.resolve()
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# ---------------------------------------------------------------------------
# Minimum Python version check
# ---------------------------------------------------------------------------
if sys.version_info < (3, 9):
    print(
        f"[ERROR] Python 3.9+ required (you have {sys.version})\n"
        "Download Python 3.11 from https://python.org"
    )
    sys.exit(1)

# ---------------------------------------------------------------------------
# Dependency check (friendly message before any deep import)
# ---------------------------------------------------------------------------
def _check_deps():
    missing = []
    for pkg in ("cv2", "ultralytics", "flask", "requests", "numpy"):
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(
            "\n[ERROR] Missing dependencies: " + ", ".join(missing) + "\n"
            "Fix: pip install -r requirements.txt\n"
        )
        sys.exit(1)

_check_deps()

# ---------------------------------------------------------------------------
# Now safe to import project modules
# ---------------------------------------------------------------------------
import torch
from config import Config, BASE_DIR
from utils.setup import run_setup
from utils.logger import get_logger
from detector.sahi_inference import SAHIDetector
from video.stream_handler import VideoStream
from alert.alert_manager import AlertManager
from dashboard.server import stats, start_dashboard

logger = get_logger("main")


# ---------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="DRDO Surveillance System — YOLOv11 + SAHI",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    p.add_argument(
        "--source", default=None,
        help=(
            "Video source:\n"
            "  (none)       → data/sample_video.mp4\n"
            "  webcam       → default webcam\n"
            "  /path/to.mp4 → specific file\n"
            "  rtsp://...   → IP camera stream"
        ),
    )
    p.add_argument("--display", action="store_true", help="Show OpenCV window")
    p.add_argument("--no-dashboard", action="store_true", help="Disable web dashboard")
    p.add_argument("--no-audio", action="store_true", help="Disable audio alerts")
    p.add_argument("--config", default="config.json", help="Config JSON file path")
    return p.parse_args()


# ---------------------------------------------------------------------------
def main():
    args = parse_args()

    # ── Step 1: Bootstrap ─────────────────────────────────────────────────
    run_setup()

    # ── Step 2: Load config ───────────────────────────────────────────────
    config = Config(args.config)

    if args.no_audio:
        config.set("alert.audio_enabled", False)

    gpu_flag = "GPU (CUDA)" if torch.cuda.is_available() else "CPU"
    logger.info(f"Compute device: {gpu_flag}")
    stats.update(gpu_available=torch.cuda.is_available())

    # ── Step 3: Determine video source ────────────────────────────────────
    if args.source is None:
        source = config.get("video.source", "data/sample_video.mp4")
    elif args.source.lower() == "webcam":
        source = 0
    else:
        source = args.source

    logger.info(f"Video source: {source}")

    # ── Step 4: Start web dashboard (background daemon thread) ────────────
    if not args.no_dashboard and config.get("dashboard.enabled", True):
        port = config.get("dashboard.port", 5000)
        host = config.get("dashboard.host", "0.0.0.0")
        dash_thread = threading.Thread(
            target=start_dashboard,
            kwargs={"host": host, "port": port},
            daemon=True,
            name="Dashboard",
        )
        dash_thread.start()
        print(f"\n[Dashboard] Open in browser → http://localhost:{port}\n")

    # ── Step 5: Initialise detector ───────────────────────────────────────
    logger.info("Initialising detection pipeline …")
    try:
        detector = SAHIDetector(config)
    except RuntimeError as e:
        logger.error(str(e))
        sys.exit(1)

    # ── Step 6: Initialise alert manager ──────────────────────────────────
    alert_manager = AlertManager(config)

    # ── Step 7: Initialise video stream ───────────────────────────────────
    video = VideoStream(source, config)

    # ── Step 8: Run ───────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  DRDO Surveillance System — RUNNING")
    print(f"  Source : {source}")
    print(f"  Model  : {detector.model_name}")
    print(f"  Device : {gpu_flag}")
    print(f"  Display: {'ON' if args.display else 'OFF'}")
    print("  Press Ctrl+C to stop")
    print("=" * 60 + "\n")

    video.process(detector, alert_manager, display=args.display)

    print("\n[Done] Surveillance run complete.")
    print(f"  Frames processed : {stats.frames_processed}")
    print(f"  Total detections : {stats.total_detections}")
    print(f"  Alerts fired     : {stats.total_alerts}")
    print(f"  Images saved at  : {BASE_DIR / 'outputs' / 'images'}")


# ---------------------------------------------------------------------------
if __name__ == "__main__":
    main()
