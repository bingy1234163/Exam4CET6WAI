"""Cross-platform TTS synthesizer with named voice personas and multi-voice dialogue support.

Engine resolution (`TTS_ENGINE=auto|edge|say|espeak`, default `auto`):
- On macOS (`auto`): uses built-in `say` + `afconvert` (offline, fast, ~48 kbps AAC `audio/mp4`).
- On Linux / Docker (`auto`, or when `TTS_ENGINE=edge`): uses `edge-tts` neural voices
  returning compact `audio/mpeg` MP3 (~48 kbps), with `espeak-ng`/`espeak` WAV as offline fallback.
Results are cached in memory so replay and single-sentence looping are instantaneous.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
DIALOGUE_TURN_RE = re.compile(r"^\s*(M|W|Man|Woman|Speaker\s*[AB])\s*:\s*(.+)$", re.IGNORECASE)

VOICE_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "helen",
        "name": "Helen",
        "sex": "Female",
        "age": "Adult",
        "accent": "US",
        "characteristics": "Clear, steady exam narrator",
        "edge_en": "en-US-AriaNeural",
        "edge_zh": "zh-CN-XiaoxiaoNeural",
        "pitch": "+0Hz",
        "macos_en": "Samantha",
        "macos_zh": "Tingting",
    },
    {
        "id": "arthur",
        "name": "Arthur",
        "sex": "Male",
        "age": "Senior",
        "accent": "UK",
        "characteristics": "Calm, authoritative British professor",
        "edge_en": "en-GB-RyanNeural",
        "edge_zh": "zh-CN-YunyangNeural",
        "pitch": "-4Hz",
        "macos_en": "Daniel",
        "macos_zh": "Tingting",
    },
    {
        "id": "john",
        "name": "John",
        "sex": "Male",
        "age": "Adult",
        "accent": "US",
        "characteristics": "Warm, encouraging mentor",
        "edge_en": "en-US-GuyNeural",
        "edge_zh": "zh-CN-YunxiNeural",
        "pitch": "+0Hz",
        "macos_en": "Alex",
        "macos_zh": "Tingting",
    },
    {
        "id": "clara",
        "name": "Clara",
        "sex": "Female",
        "age": "Adult",
        "accent": "UK",
        "characteristics": "Sharp, articulate British narrator",
        "edge_en": "en-GB-SoniaNeural",
        "edge_zh": "zh-CN-XiaoyiNeural",
        "pitch": "+0Hz",
        "macos_en": "Kate",
        "macos_zh": "Tingting",
    },
    {
        "id": "anna",
        "name": "Anna",
        "sex": "Female",
        "age": "Young",
        "accent": "US",
        "characteristics": "Bright, energetic campus peer",
        "edge_en": "en-US-JennyNeural",
        "edge_zh": "zh-CN-XiaoyiNeural",
        "pitch": "+4Hz",
        "macos_en": "Samantha",
        "macos_zh": "Tingting",
    },
    {
        "id": "peter",
        "name": "Peter",
        "sex": "Male",
        "age": "Young",
        "accent": "US",
        "characteristics": "Casual, friendly podcast host",
        "edge_en": "en-US-ChristopherNeural",
        "edge_zh": "zh-CN-YunjianNeural",
        "pitch": "+2Hz",
        "macos_en": "Alex",
        "macos_zh": "Tingting",
    },
    {
        "id": "mia",
        "name": "Mia",
        "sex": "Female",
        "age": "Adult",
        "accent": "AU",
        "characteristics": "Upbeat Australian accent",
        "edge_en": "en-AU-NatashaNeural",
        "edge_zh": "zh-CN-XiaoxiaoNeural",
        "pitch": "+0Hz",
        "macos_en": "Karen",
        "macos_zh": "Tingting",
    },
    {
        "id": "morgan",
        "name": "Morgan",
        "sex": "Male",
        "age": "Deep",
        "accent": "US",
        "characteristics": "Deep, cinematic film narrator",
        "edge_en": "en-US-SteffanNeural",
        "edge_zh": "zh-CN-YunjianNeural",
        "pitch": "-8Hz",
        "macos_en": "Alex",
        "macos_zh": "Tingting",
    },
]

VOICE_PRESET_MAP: Dict[str, Dict[str, Any]] = {p["id"]: p for p in VOICE_PRESETS}


def list_voice_presets() -> List[Dict[str, str]]:
    return [
        {
            "id": p["id"],
            "name": p["name"],
            "sex": p["sex"],
            "age": p["age"],
            "accent": p["accent"],
            "characteristics": p["characteristics"],
        }
        for p in VOICE_PRESETS
    ]


def get_voice_preset(voice_preset: Optional[str] = None) -> Dict[str, Any]:
    key = (voice_preset or "helen").strip().lower()
    return VOICE_PRESET_MAP.get(key, VOICE_PRESET_MAP["helen"])


def _normalize_speaker_tag(raw_tag: str) -> str:
    tag = raw_tag.strip().lower()
    if tag in ("m", "man"):
        return "M"
    if tag in ("w", "woman"):
        return "W"
    return raw_tag.strip().upper()


def parse_dialogue_turns(text: str) -> List[Tuple[str, str]]:
    """Parse `M:` / `W:` style dialogue lines into `(speaker_tag, utterance)` tuples."""
    turns: List[Tuple[str, str]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        m = DIALOGUE_TURN_RE.match(line)
        if m:
            turns.append((_normalize_speaker_tag(m.group(1)), m.group(2).strip()))
    # Only treat as dialogue if we have at least 2 distinct speakers or explicit M:/W: turns
    if len(turns) >= 2 and len({t[0] for t in turns}) >= 2:
        return turns
    return []


def infer_dialogue_cast(text: str, overrides: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Infer distinct, identity-matched voice preset IDs for each speaker in a conversation."""
    turns = parse_dialogue_turns(text)
    if not turns:
        return {}

    spoken_by: Dict[str, str] = {}
    addressed_to: Dict[str, str] = {}
    speakers = sorted({tag for tag, _ in turns})
    for tag, utt in turns:
        spoken_by[tag] = spoken_by.get(tag, "") + " " + utt
        for other in speakers:
            if other != tag:
                addressed_to[other] = addressed_to.get(other, "") + " " + utt

    senior_re = re.compile(r"\b(professor|prof\.|dr\.|advisor|director|dean|manager|supervisor|chief)\b", re.I)
    young_re = re.compile(r"\b(undergraduate|student|fellowship|finals|campus|dorm|semester|homework|classmate)\b", re.I)

    cast: Dict[str, str] = {}
    for tag in speakers:
        if overrides and tag in overrides and overrides[tag].lower() in VOICE_PRESET_MAP:
            cast[tag] = overrides[tag].lower()
            continue

        own_text = spoken_by.get(tag, "")
        other_text = addressed_to.get(tag, "")
        is_senior = bool(senior_re.search(other_text))
        is_young = bool(young_re.search(own_text)) and not is_senior

        if tag == "M":
            if is_senior:
                cast[tag] = "arthur"
            elif is_young:
                cast[tag] = "peter"
            else:
                cast[tag] = "john"
        elif tag == "W":
            if is_senior:
                cast[tag] = "clara"
            elif is_young:
                cast[tag] = "anna"
            else:
                cast[tag] = "helen"
        else:
            cast[tag] = "john" if len(cast) % 2 == 0 else "helen"

    return cast


def _pick_macos_voice(text: str, preset: Dict[str, Any]) -> str:
    return preset["macos_zh"] if CJK_RE.search(text) else preset["macos_en"]


def _pick_edge_voice(text: str, preset: Dict[str, Any]) -> str:
    return preset["edge_zh"] if CJK_RE.search(text) else preset["edge_en"]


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


def _wpm_to_edge_rate(base_wpm: int) -> str:
    pct = max(-40, min(50, round((base_wpm - 160) / 160 * 100)))
    return f"+{pct}%" if pct >= 0 else f"{pct}%"


def _synthesize_edge_tts_single(text: str, base_wpm: int, preset: Dict[str, Any]) -> Optional[Tuple[bytes, str]]:
    try:
        import edge_tts
    except ImportError:
        return None

    voice = _pick_edge_voice(text, preset)
    rate_str = _wpm_to_edge_rate(base_wpm)
    pitch_str = preset.get("pitch", "+0Hz")

    async def _run() -> bytes:
        communicate = edge_tts.Communicate(text, voice=voice, rate=rate_str, pitch=pitch_str)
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


def _synthesize_edge_tts_dialogue(
    turns: List[Tuple[str, str]],
    cast: Dict[str, str],
    base_wpm: int,
) -> Optional[Tuple[bytes, str]]:
    try:
        import edge_tts
    except ImportError:
        return None

    rate_str = _wpm_to_edge_rate(base_wpm)

    async def _synth_turn(speaker: str, utterance: str) -> bytes:
        preset = get_voice_preset(cast.get(speaker))
        voice = _pick_edge_voice(utterance, preset)
        pitch_str = preset.get("pitch", "+0Hz")
        communicate = edge_tts.Communicate(utterance, voice=voice, rate=rate_str, pitch=pitch_str)
        chunks = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                chunks.append(chunk["data"])
        return b"".join(chunks)

    async def _run_all() -> bytes:
        sem = asyncio.Semaphore(4)

        async def _guarded(speaker: str, utterance: str) -> bytes:
            async with sem:
                return await _synth_turn(speaker, utterance)

        parts = await asyncio.gather(*(_guarded(s, u) for s, u in turns))
        return b"".join(parts)

    try:
        audio_bytes = asyncio.run(_run_all())
        return (audio_bytes, "audio/mpeg") if audio_bytes else None
    except Exception:
        return None


def _synthesize_macos_say(text: str, base_wpm: int, preset: Dict[str, Any]) -> Optional[Tuple[bytes, str]]:
    say_bin = shutil.which("say")
    if not say_bin:
        return None
    afconvert_bin = shutil.which("afconvert")
    wpm = str(max(90, min(260, base_wpm)))
    voice = _pick_macos_voice(text, preset)
    # Strip M:/W: speaker prefixes so macOS say does not speak "M colon"
    spoken_text = re.sub(r"(?m)^\s*(?:M|W|Man|Woman|Speaker\s*[AB])\s*:\s*", "", text)
    tmp_in = None
    tmp_out = None
    try:
        if afconvert_bin:
            with tempfile.NamedTemporaryFile(suffix=".aiff", delete=False) as f_in:
                tmp_in = f_in.name
            with tempfile.NamedTemporaryFile(suffix=".m4a", delete=False) as f_out:
                tmp_out = f_out.name
            try:
                subprocess.run(
                    [say_bin, "-v", voice, "-r", wpm, "-o", tmp_in, spoken_text],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=30,
                )
            except subprocess.CalledProcessError:
                # Fall back to default system voice if named macOS voice isn't installed
                subprocess.run(
                    [say_bin, "-r", wpm, "-o", tmp_in, spoken_text],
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
            [say_bin, "-r", wpm, "-o", tmp_in, "--data-format=LEI16@22050", spoken_text],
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
    spoken_text = re.sub(r"(?m)^\s*(?:M|W|Man|Woman|Speaker\s*[AB])\s*:\s*", "", text)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        lang = "zh" if CJK_RE.search(spoken_text) else "en-us"
        subprocess.run(
            [espeak_bin, "-v", lang, "-s", wpm, "-w", tmp_path, spoken_text],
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


@lru_cache(maxsize=192)
def _synthesize_cached(
    raw_text: str,
    base_wpm: int,
    voice_preset: str,
    dialogue_mode: bool,
    speaker_voices_json: str,
) -> Optional[Tuple[bytes, str]]:
    preset = get_voice_preset(voice_preset)
    overrides: Dict[str, str] = json.loads(speaker_voices_json) if speaker_voices_json else {}
    turns = parse_dialogue_turns(raw_text) if dialogue_mode else []
    cast = infer_dialogue_cast(raw_text, overrides=overrides) if turns else {}

    # Single-line dialogue utterance like "M: Hello..." -> strip prefix & use speaker override if given
    single_text = raw_text
    single_match = DIALOGUE_TURN_RE.match(raw_text.strip()) if not turns else None
    if single_match:
        tag = _normalize_speaker_tag(single_match.group(1))
        single_text = single_match.group(2).strip()
        if tag in overrides and overrides[tag].lower() in VOICE_PRESET_MAP:
            preset = get_voice_preset(overrides[tag])

    cleaned = " ".join(single_text.split()).strip()[:6000]
    if not cleaned:
        return None

    engine = os.environ.get("TTS_ENGINE", "auto").strip().lower()

    def _run_edge() -> Optional[Tuple[bytes, str]]:
        if turns and cast:
            return _synthesize_edge_tts_dialogue(turns, cast, base_wpm)
        return _synthesize_edge_tts_single(cleaned, base_wpm, preset)

    if engine == "edge":
        return _run_edge() or _synthesize_macos_say(raw_text[:6000], base_wpm, preset) or _synthesize_espeak(cleaned, base_wpm)
    if engine == "say":
        return _synthesize_macos_say(raw_text[:6000], base_wpm, preset)
    if engine == "espeak":
        return _synthesize_espeak(cleaned, base_wpm)

    # auto: prefer offline macOS say+afconvert when on macOS, else edge-tts (Linux/Docker), else espeak
    return (
        _synthesize_macos_say(raw_text[:6000], base_wpm, preset)
        or _run_edge()
        or _synthesize_espeak(cleaned, base_wpm)
    )


def synthesize_audio(
    text: str,
    base_wpm: int = 160,
    voice_preset: str = "helen",
    dialogue_mode: bool = True,
    speaker_voices: Optional[Dict[str, str]] = None,
) -> Optional[Tuple[bytes, str]]:
    """Synthesize `text` into `(audio_bytes, media_type)` or return None if unavailable."""
    raw = (text or "").strip()[:6000]
    if not raw:
        return None
    overrides_json = json.dumps(speaker_voices or {}, sort_keys=True) if speaker_voices else ""
    return _synthesize_cached(raw, base_wpm, (voice_preset or "helen").strip().lower(), dialogue_mode, overrides_json)
