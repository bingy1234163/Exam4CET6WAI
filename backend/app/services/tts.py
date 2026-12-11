"""Zero-dependency local TTS synthesizer returning compact AAC (.m4a) or PCM WAV bytes.

Uses macOS built-in `say` (Samantha for English, Tingting for Chinese) + `afconvert`
to produce small `audio/mp4` (AAC 48kbps, ~7x smaller than raw WAV) so full 2-minute
CET-6 listening tracks stay under 1 MB and stream reliably over proxies.
Falls back to WAV (or `espeak-ng`/`espeak` on Linux). Results are cached in memory.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from typing import Optional, Tuple

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _pick_voice(text: str) -> str:
    return "Tingting" if CJK_RE.search(text) else "Samantha"


def is_tts_available() -> bool:
    return bool(shutil.which("say") or shutil.which("espeak-ng") or shutil.which("espeak"))


@lru_cache(maxsize=128)
def synthesize_audio(text: str, base_wpm: int = 160) -> Optional[Tuple[bytes, str]]:
    """Synthesize `text` into `(audio_bytes, media_type)` or return None if unavailable."""
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return None
    cleaned = cleaned[:6000]
    wpm = str(max(90, min(260, base_wpm)))

    say_bin = shutil.which("say")
    afconvert_bin = shutil.which("afconvert")
    if say_bin:
        voice = _pick_voice(cleaned)
        tmp_in = None
        tmp_out = None
        try:
            if afconvert_bin:
                with tempfile.NamedTemporaryFile(suffix=".aiff", delete=False) as f_in:
                    tmp_in = f_in.name
                with tempfile.NamedTemporaryFile(suffix=".m4a", delete=False) as f_out:
                    tmp_out = f_out.name
                subprocess.run(
                    [say_bin, "-v", voice, "-r", wpm, "-o", tmp_in, cleaned],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                )
                subprocess.run(
                    [afconvert_bin, "-f", "m4af", "-d", "aac", "-b", "48000", tmp_in, tmp_out],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                )
                with open(tmp_out, "rb") as f:
                    return (f.read(), "audio/mp4")

            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f_wav:
                tmp_in = f_wav.name
            subprocess.run(
                [say_bin, "-v", voice, "-r", wpm, "-o", tmp_in, "--data-format=LEI16@22050", cleaned],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            with open(tmp_in, "rb") as f:
                return (f.read(), "audio/wav")
        finally:
            for path in (tmp_in, tmp_out):
                if path and os.path.exists(path):
                    try:
                        os.unlink(path)
                    except OSError:
                        pass

    espeak_bin = shutil.which("espeak-ng") or shutil.which("espeak")
    if espeak_bin:
        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                tmp_path = tmp.name
            lang = "zh" if CJK_RE.search(cleaned) else "en-us"
            subprocess.run(
                [espeak_bin, "-v", lang, "-s", wpm, "-w", tmp_path, cleaned],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            with open(tmp_path, "rb") as f:
                return (f.read(), "audio/wav")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    return None
