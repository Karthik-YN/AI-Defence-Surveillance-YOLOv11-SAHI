"""
alert/audio_generator.py — Text-to-speech alert audio generation.
Tries gTTS (online, MP3 output) first, then pyttsx3 (offline) as fallback.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from datetime import datetime

from utils.logger import get_logger

logger = get_logger("audio")

try:
    from gtts import gTTS
    _GTTS_AVAILABLE = True
except ImportError:
    _GTTS_AVAILABLE = False
    logger.warning("gTTS not available. Trying pyttsx3 fallback.")

try:
    import pyttsx3
    _PYTTSX3_AVAILABLE = True
except ImportError:
    _PYTTSX3_AVAILABLE = False


class AudioGenerator:
    """Generates spoken-word MP3/WAV files for Telegram and local playback."""

    def __init__(self, output_dir: Path):
        self._dir = output_dir
        self._dir.mkdir(parents=True, exist_ok=True)

        if not _GTTS_AVAILABLE and not _PYTTSX3_AVAILABLE:
            logger.warning(
                "No TTS engine available. Audio alerts disabled.\n"
                "Install one: pip install gTTS   OR   pip install pyttsx3"
            )

    # ------------------------------------------------------------------
    def generate(self, text: str) -> Path | None:
        """Generate audio for *text* and return the file path, or None on failure."""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        if _GTTS_AVAILABLE:
            return self._gtts(text, ts)
        if _PYTTSX3_AVAILABLE:
            return self._pyttsx3(text, ts)
        logger.warning("Audio alert skipped — no TTS engine installed.")
        return None

    # ------------------------------------------------------------------
    def _gtts(self, text: str, ts: str) -> Path | None:
        dest = self._dir / f"alert_{ts}.mp3"
        try:
            tts = gTTS(text=text, lang="en", slow=False)
            tts.save(str(dest))
            logger.info(f"Audio saved (gTTS): {dest.name}")
            return dest
        except Exception as e:
            logger.warning(f"gTTS failed ({e}). Falling back to pyttsx3.")
            if _PYTTSX3_AVAILABLE:
                return self._pyttsx3(text, ts)
            return None

    def _pyttsx3(self, text: str, ts: str) -> Path | None:
        dest = self._dir / f"alert_{ts}.wav"
        try:
            engine = pyttsx3.init()
            engine.setProperty("rate", 160)
            engine.save_to_file(text, str(dest))
            engine.runAndWait()
            logger.info(f"Audio saved (pyttsx3): {dest.name}")
            return dest
        except Exception as e:
            logger.warning(f"pyttsx3 failed: {e}")
            return None
