"""Free, local text-to-speech.

Order of preference:
1. Kokoro (open-source, Apache-2.0) via kokoro-onnx. Model files are downloaded
   once into models/ by scripts/get_models.sh.
2. espeak-ng command line, if installed (robotic but free).
3. No voice: the video still renders with captions and the original clip audio.
"""
from __future__ import annotations

import shutil
import subprocess
import wave
from functools import lru_cache
from pathlib import Path

MODELS = Path(__file__).resolve().parent.parent / "models"
KOKORO_MODEL = MODELS / "kokoro-v1.0.onnx"
KOKORO_VOICES = MODELS / "voices-v1.0.bin"

# A curated set of Kokoro voices (all free). Names are Kokoro's ids.
VOICES = {
    "af_heart": "Heart - warm, friendly female (US)",
    "af_bella": "Bella - bright, energetic female (US)",
    "af_nicole": "Nicole - soft, close-mic female (US)",
    "af_sky": "Sky - light, playful female (US)",
    "am_michael": "Michael - steady, trustworthy male (US)",
    "am_fenrir": "Fenrir - deep, punchy male (US)",
    "am_puck": "Puck - upbeat, quirky male (US)",
    "am_adam": "Adam - firm, dominant male (US)",
    "bf_emma": "Emma - clear, polished female (UK)",
    "bm_george": "George - warm storyteller male (UK)",
    "bm_lewis": "Lewis - calm broadcaster male (UK)",
}

# Tone presets map to speaking speed (Kokoro has no emotion control; pace does most of the work).
TONES = {"energetic": 1.18, "casual": 1.08, "professional": 1.0, "serious": 0.94, "calm": 0.9}


@lru_cache(maxsize=1)
def _kokoro():
    if not (KOKORO_MODEL.exists() and KOKORO_VOICES.exists()):
        return None
    try:
        from kokoro_onnx import Kokoro
    except ImportError:
        return None
    return Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))


def backend() -> str:
    if _kokoro() is not None:
        return "kokoro"
    if shutil.which("espeak-ng"):
        return "espeak-ng"
    return "none"


def speak(text: str, out_wav: Path, voice: str = "af_heart", speed: float | None = None,
          tone: str = "energetic") -> float | None:
    """Write narration for `text` to out_wav. Returns duration in seconds, or None if no TTS."""
    text = text.strip()
    if not text or voice == "none":
        return None
    if speed is None:
        speed = TONES.get(tone, 1.1)
    k = _kokoro()
    if k is not None:
        import soundfile as sf
        samples, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
        sf.write(str(out_wav), samples, sr)
        return len(samples) / sr
    if shutil.which("espeak-ng"):
        subprocess.run(["espeak-ng", "-s", "175", "-w", str(out_wav), text], check=True)
        with wave.open(str(out_wav)) as w:
            return w.getnframes() / w.getframerate()
    return None
