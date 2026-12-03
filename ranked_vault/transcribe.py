"""Speech to text with word timings, using faster-whisper (open source, runs locally, free).

The model (default "base.en", ~150 MB) downloads on first use into models/whisper/.
If faster-whisper isn't installed, available() is False and callers fall back to estimated timings.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from .captions import Word

MODEL_DIR = Path(__file__).resolve().parent.parent / "models" / "whisper"


@dataclass
class Segment:
    start: float
    end: float
    text: str
    words: list[Word]


def available() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


@lru_cache(maxsize=2)
def _model(size: str):
    from faster_whisper import WhisperModel
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    return WhisperModel(size, device="auto", compute_type="int8", download_root=str(MODEL_DIR))


def _extract_audio(src: Path, start: float, duration: float | None) -> Path:
    out = Path(tempfile.mkstemp(suffix=".wav", prefix="rv_asr_")[1])
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{start:.3f}"]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(out)]
    subprocess.run(cmd, check=True)
    return out


def transcribe(src: str | Path, start: float = 0.0, duration: float | None = None,
               size: str = "base.en", language: str | None = "en") -> list[Segment]:
    """Transcribe src[start:start+duration]. Times are relative to `start`."""
    wav = _extract_audio(Path(src), start, duration)
    try:
        segs, _info = _model(size).transcribe(str(wav), language=language, word_timestamps=True,
                                              vad_filter=True)
        out = []
        for s in segs:
            words = [Word(w.word.strip(), float(w.start), float(w.end)) for w in (s.words or []) if w.word.strip()]
            out.append(Segment(float(s.start), float(s.end), s.text.strip(), words))
        return out
    finally:
        wav.unlink(missing_ok=True)


def words_of(segments: list[Segment]) -> list[Word]:
    return [w for s in segments for w in s.words]


def save(segments: list[Segment], path: str | Path) -> None:
    Path(path).write_text(json.dumps([
        {"start": s.start, "end": s.end, "text": s.text, "words": [asdict(w) for w in s.words]}
        for s in segments], indent=1))


def load(path: str | Path) -> list[Segment]:
    data = json.loads(Path(path).read_text())
    return [Segment(d["start"], d["end"], d["text"], [Word(**w) for w in d["words"]]) for d in data]
