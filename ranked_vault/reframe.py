"""Smart reframe: turn a horizontal video into 9:16 by following the main face.

Samples frames with OpenCV's face detector, smooths the face position over time, and drives
ffmpeg's crop with a piecewise-linear x(t). Falls back to a centre crop when no face is found.
"""
from __future__ import annotations

from pathlib import Path

from .render import FPS, ff, probe


def face_track(src: Path, start: float, dur: float, step: float = 0.5) -> list[tuple[float, float]]:
    """[(t, centre_x_fraction)] sampled every `step` seconds (t relative to start)."""
    import cv2
    cap = cv2.VideoCapture(str(src))
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    pts: list[tuple[float, float]] = []
    t = 0.0
    while t <= dur:
        cap.set(cv2.CAP_PROP_POS_MSEC, (start + t) * 1000)
        ok, frame = cap.read()
        if not ok:
            break
        h, w = frame.shape[:2]
        scale = 480 / w
        small = cv2.resize(frame, (480, int(h * scale)))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        faces = det.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=5, minSize=(30, 30))
        if len(faces):
            x, y, fw, fh = max(faces, key=lambda f: f[2] * f[3])
            pts.append((t, (x + fw / 2) / 480))
        t += step
    cap.release()
    return pts


def smooth(pts: list[tuple[float, float]], dur: float, step: float = 0.5, alpha: float = 0.35,
           deadzone: float = 0.04) -> list[tuple[float, float]]:
    """Fill gaps, ignore small jitters, and ease toward new positions."""
    if not pts:
        return [(0.0, 0.5), (dur, 0.5)]
    out, cur, j = [], pts[0][1], 0
    t = 0.0
    while t <= dur + 1e-6:
        while j + 1 < len(pts) and pts[j + 1][0] <= t:
            j += 1
        target = pts[j][1]
        if abs(target - cur) > deadzone:
            cur = cur + alpha * (target - cur)
        out.append((round(t, 3), cur))
        t += step
    return out


def x_expr(track: list[tuple[float, float]], src_w: int, crop_w: int) -> str:
    """ffmpeg expression for the crop's left edge as a function of t."""
    def px(c: float) -> int:
        return int(min(max(c * src_w - crop_w / 2, 0), src_w - crop_w))
    # keep it short: at most ~150 keyframes
    k = max(1, len(track) // 150)
    kf = track[::k]
    if kf[-1] != track[-1]:
        kf.append(track[-1])
    expr = str(px(kf[-1][1]))
    for (t0, c0), (t1, c1) in reversed(list(zip(kf, kf[1:]))):
        x0, x1 = px(c0), px(c1)
        seg = f"{x0}+({x1 - x0})*(t-{t0})/{max(t1 - t0, 1e-3):.3f}" if x1 != x0 else f"{x0}"
        expr = f"if(lt(t,{t1}),{seg},{expr})"
    return expr


def reframe(src: str | Path, out: str | Path, start: float = 0.0, end: float | None = None,
            log=print) -> Path:
    src, out = Path(src), Path(out)
    info = probe(src)
    dur = (end if end is not None else info["duration"]) - start
    sw, sh = info["width"], info["height"]
    crop_w = min(int(sh * 9 / 16) // 2 * 2, sw)
    try:
        track = smooth(face_track(src, start, dur), dur)
    except (ImportError, AttributeError):
        log("(opencv 4.x with Haar cascades not available: centre crop)")
        track = [(0.0, 0.5), (dur, 0.5)]
    expr = x_expr(track, sw, crop_w)
    out.parent.mkdir(parents=True, exist_ok=True)
    audio = ["-map", "0:a?", "-c:a", "aac", "-b:a", "160k"]
    ff(["-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
        "-vf", f"fps={FPS},crop={crop_w}:{sh}:'{expr}':0,scale=1080:1920,setsar=1",
        "-map", "0:v", *audio, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
        "-pix_fmt", "yuv420p", str(out)])
    log(f"reframed: {out} ({dur:.1f}s, {len(track)} track points)")
    return out
