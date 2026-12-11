"""Zero-dependency local TTS synthesizer returning standard PCM WAV bytes.

Uses macOS built-in `say` (Samantha for English, Tingting for Chinese) when available,
or `espeak-ng`/`espeak` on Linux. Results are cached in memory so replay and looping
are instantaneous.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from typing import Optional

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _pick_voice(text: str) -> str:
    return "Tingting" if CJK_RE.search(text) else "Samantha"


def is_tts_available() -> bool:
    return bool(shutil.which("say") or shutil.which("espeak-ng") or shutil.which("espeak"))


@lru_cache(maxsize=128)
def synthesize_wav(text: str, base_wpm: int = 160) -> Optional[bytes]:
    """Synthesize `text` into PCM WAV bytes, or return None if no local TTS binary exists."""
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return None
    # Guard against excessively huge inputs
    cleaned = cleaned[:6000]

    say_bin = shutil.which("say")
    if say_bin:
        voice = _pick_voice(cleaned)
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
            cmd = [
                say_bin,
                "-v",
                voice,
                "-r",
                str(max(90, min(260, base_wpm))),
                "-o",
                tmp_path,
                "--data-format=LEI16@22050",
                cleaned,
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            with open(tmp_path, "rb") as f:
                return f.read()
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    espeak_bin = shutil.which("espeak-ng") or shutil.which("espeak")
    if espeak_bin:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
            lang = "zh" if CJK_RE.search(cleaned) else "en-us"
            cmd = [espeak_bin, "-v", lang, "-s", str(max(90, min(260, base_wpm))), "-w", tmp_path, cleaned]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
            with open(tmp_path, "rb") as f:
                return f.read()
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    return None
