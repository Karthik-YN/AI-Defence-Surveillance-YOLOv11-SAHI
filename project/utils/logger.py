"""
utils/logger.py — Centralised logging with rotating file + console handlers.
"""
import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from config import BASE_DIR

_LOG_DIR = BASE_DIR / "outputs" / "logs"
_INITIALIZED = False


def _ensure_log_dir():
    _LOG_DIR.mkdir(parents=True, exist_ok=True)


def get_logger(name: str = "drdo") -> logging.Logger:
    global _INITIALIZED
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)

    fmt = logging.Formatter(
        "[%(asctime)s] %(levelname)-8s %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler (INFO and above)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    # File handler (DEBUG and above, rotating 5 MB × 3 files)
    try:
        _ensure_log_dir()
        fh = RotatingFileHandler(
            _LOG_DIR / "surveillance.log",
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except OSError:
        pass  # log dir not yet ready — file logging disabled silently

    logger.propagate = False
    return logger
