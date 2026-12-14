"""Cross-platform TTS synthesizer returning compact AAC (.m4a), MP3, or PCM WAV bytes.

Engine resolution (`TTS_ENGINE=auto|edge|say|espeak`, default `auto`):
- On macOS (`auto`): uses built-in `say` + `afconvert` (offline, fast, ~48 kbps AAC `audio/mp4`).
- On Linux / Docker (`auto`, or when `TTS_ENGINE=edge`): uses `edge-tts` neural voices
  (`en-US-AriaNeural` for English, `zh-CN-XiaoxiaoNeural` for Chinese) returning compact
  `audio/mpeg` MP3 (~48 kbps), with `espeak-ng`/`espeak` WAV as offline fallback.
Results are cached in memory so replay and single-sentence looping are instantaneous.
"""

from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from typing import Optional, Tuple

CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def _pick_macos_voice(text: str) -> str:
    return "Tingting" if CJK_RE.search(text) else "Samantha"


def _pick_edge_voice(text: str) -> str:
    return "zh-CN-XiaoxiaoNeural" if CJK_RE.search(text) else "en-US-AriaNeural"


def _has_edge_tts() -> bool:
    try:
        import edge_tts  # noqa: F401
        return True
    except ImportError:
        return False


def is_tts_available() -> bool:
    return bool(
        shutil.which("say")
        or _has_edge_tts()
        or shutil.which("espeak-ng")
        or shutil.which("espeak")
    )


def _synthesize_edge_tts(text: str, base_wpm: int) -> Optional[Tuple[bytes, str]]:
    try:
        import edge_tts
    except ImportError:
        return None

    voice = _pick_edge_voice(text)
    pct = max(-40, min(50, round((base_wpm - 160) / 160 * 100)))
    rate_str = f"+{pct}%" if pct >= 0 else f"{pct}%"

    async def _run() -> bytes:
        communicate = edge_tts.Communicate(text, voice=voice, rate=rate_str)
        chunks = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)

    try:
        audio_bytes = asyncio.run(_run())
        return (audio_bytes, "audio/mpeg") if audio_bytes else None
    except Exception:
        return None


def _synthesize_macos_say(text: str, base_wpm: int) -> Optional[Tuple[bytes, str]]:
    say_bin = shutil.which("say")
    if not say_bin:
        return None
    afconvert_bin = shutil.which("afconvert")
    wpm = str(max(90, min(260, base_wpm)))
    voice = _pick_macos_voice(text)
    tmp_in = None
    tmp_out = None
    try:
        if afconvert_bin:
            with tempfile.NamedTemporaryFile(suffix=".aiff", delete=False) as f_in:
                tmp_in = f_in.name
            with tempfile.NamedTemporaryFile(suffix=".m4a", delete=False) as f_out:
                tmp_out = f_out.name
            subprocess.run(
                [say_bin, "-v", voice, "-r", wpm, "-o", tmp_in, text],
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
            [say_bin, "-v", voice, "-r", wpm, "-o", tmp_in, "--data-format=LEI16@22050", text],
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


def _synthesize_espeak(text: str, base_wpm: int) -> Optional[Tuple[bytes, str]]:
    espeak_bin = shutil.which("espeak-ng") or shutil.which("espeak")
    if not espeak_bin:
        return None
    wpm = str(max(90, min(260, base_wpm)))
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        lang = "zh" if CJK_RE.search(text) else "en-us"
        subprocess.run(
            [espeak_bin, "-v", lang, "-s", wpm, "-w", tmp_path, text],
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


@lru_cache(maxsize=128)
def synthesize_audio(text: str, base_wpm: int = 160) -> Optional[Tuple[bytes, str]]:
    """Synthesize `text` into `(audio_bytes, media_type)` or return None if unavailable."""
    cleaned = " ".join(text.split()).strip()
    if not cleaned:
        return None
    cleaned = cleaned[:6000]

    engine = os.environ.get("TTS_ENGINE", "auto").strip().lower()
    if engine == "edge":
        return _synthesize_edge_tts(cleaned, base_wpm) or _synthesize_macos_say(cleaned, base_wpm) or _synthesize_espeak(cleaned, base_wpm)
    if engine == "say":
        return _synthesize_macos_say(cleaned, base_wpm)
    if engine == "espeak":
        return _synthesize_espeak(cleaned, base_wpm)

    # auto: prefer offline macOS say+afconvert when on macOS, else edge-tts (Linux/Docker), else espeak
    return (
        _synthesize_macos_say(cleaned, base_wpm)
        or _synthesize_edge_tts(cleaned, base_wpm)
        or _synthesize_espeak(cleaned, base_wpm)
    )
