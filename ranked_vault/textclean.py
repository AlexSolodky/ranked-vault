"""Find text burned into a source clip (another creator's captions) so we can crop it out.

Our own title and captions go on top of the clip; when the source already has text in the same
place, the frame looks messy (Alex, Dec 3). `text_crop` samples a few frames, keeps text boxes that
stay put across most of them (overlay text, not a sign in the background moving with the camera),
and returns how much to trim from the top and bottom of the source.

Needs rapidocr-onnxruntime; without it nothing is cropped.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

EDGE = 0.42        # only text in the top or bottom 42% of the frame is cropped
MAX_CROP = 0.38    # never trim more than this share of the height in total
PAD = 0.015

_ocr = None


def available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def _engine():
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR
        _ocr = RapidOCR()
    return _ocr


def _boxes(img: Path) -> list[tuple[float, float, float, float]]:
    """Text boxes as (x0, y0, x1, y1) in 0-1 frame units."""
    import cv2  # rapidocr depends on opencv
    im = cv2.imread(str(img))
    h, w = im.shape[:2]
    res, _ = _engine()(str(img), use_cls=False)
    out = []
    for pts, text, score in res or []:
        if float(score) < 0.6 or len(str(text).strip()) < 3:
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append((min(xs) / w, min(ys) / h, max(xs) / w, max(ys) / h))
    return out


def _overlap(a, b) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def text_crop(src: str | Path, start: float, end: float, samples: int = 5) -> tuple[float, float]:
    """(top, bottom) fractions of the source height to trim. (0, 0) when there is no burned-in text."""
    if not available() or end - start < 0.3:
        return 0.0, 0.0
    tmp = Path(tempfile.mkdtemp(prefix="rv_ocr_"))
    frames = []
    for i in range(samples):
        t = start + (end - start) * (i + 0.5) / samples
        f = tmp / f"f{i}.jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                        "-vf", "scale=720:-2", str(f)], check=False)
        if f.exists():
            frames.append(_boxes(f))
    if not frames:
        return 0.0, 0.0
    need = max(2, (len(frames) + 1) // 2)
    steady = [b for b in {b for fr in frames for b in fr}
              if sum(any(_overlap(b, o) for o in fr) for fr in frames) >= need]
    top = max([b[3] for b in steady if b[3] <= EDGE] or [0.0])
    bottom = max([1 - b[1] for b in steady if b[1] >= 1 - EDGE] or [0.0])
    top = top + PAD if top else 0.0
    bottom = bottom + PAD if bottom else 0.0
    if top + bottom > MAX_CROP:  # keep the side that costs less, drop the other
        top, bottom = (top, 0.0) if top <= bottom else (0.0, bottom)
        if max(top, bottom) > MAX_CROP:
            return 0.0, 0.0
    return round(top, 3), round(bottom, 3)


def crop_filter(top: float, bottom: float) -> str:
    """ffmpeg filter prefix ('' when nothing to trim)."""
    if not top and not bottom:
        return ""
    keep = 1 - top - bottom
    return f"crop=iw:trunc(ih*{keep:.4f}/2)*2:0:trunc(ih*{top:.4f}/2)*2,"
