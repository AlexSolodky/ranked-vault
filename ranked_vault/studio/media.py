"""ffmpeg helpers: find the binaries, probe files, find the real picture inside a clip.

Works with a system ffmpeg/ffprobe or, on a fresh Mac, the static ffmpeg from imageio-ffmpeg
(which has no ffprobe, so probing falls back to parsing `ffmpeg -i`).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, asdict
from functools import lru_cache
from pathlib import Path

import numpy as np


@lru_cache(maxsize=1)
def ffmpeg_bin() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # pragma: no cover
        raise RuntimeError("ffmpeg not found. Install it (brew install ffmpeg) or pip install imageio-ffmpeg") from e


def run_ffmpeg(args: list[str], timeout: float | None = None) -> None:
    proc = subprocess.run([ffmpeg_bin(), "-hide_banner", "-loglevel", "error", "-y", *args],
                          capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + proc.stderr[-3000:])


@dataclass
class Probe:
    duration: float
    width: int
    height: int
    fps: float
    has_audio: bool
    rotation: int = 0

    @property
    def aspect(self) -> float:
        return self.width / self.height if self.height else 1.0


@lru_cache(maxsize=512)
def _probe_cached(path: str, mtime: float) -> Probe:
    if shutil.which("ffprobe"):
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                              "format=duration:stream=codec_type,width,height,avg_frame_rate:stream_side_data=rotation",
                              "-of", "json", path], capture_output=True, text=True)
        if out.returncode == 0:
            d = json.loads(out.stdout)
            v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
            num, _, den = (v.get("avg_frame_rate") or "30/1").partition("/")
            fps = float(num) / float(den or 1) if float(den or 1) else 30.0
            rot = 0
            for sd in v.get("side_data_list", []) or []:
                rot = int(sd.get("rotation", 0) or 0)
            w, h = int(v.get("width") or 0), int(v.get("height") or 0)
            if abs(rot) in (90, 270):
                w, h = h, w
            return Probe(float(d.get("format", {}).get("duration") or 0), w, h, fps or 30.0,
                         any(s.get("codec_type") == "audio" for s in d.get("streams", [])), rot)
    # Fallback: parse ffmpeg -i
    err = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    duration = int(dur.group(1)) * 3600 + int(dur.group(2)) * 60 + float(dur.group(3)) if dur else 0.0
    vm = re.search(r"Video: .*?, (\d{2,5})x(\d{2,5})", err)
    fm = re.search(r"([\d.]+) fps", err)
    rm = re.search(r"rotate\s*:\s*(-?\d+)|rotation of (-?[\d.]+)", err)
    w, h = (int(vm.group(1)), int(vm.group(2))) if vm else (0, 0)
    rot = int(float(rm.group(1) or rm.group(2))) if rm else 0
    if abs(rot) in (90, 270):
        w, h = h, w
    return Probe(duration, w, h, float(fm.group(1)) if fm else 30.0, "Audio:" in err, rot)


def probe(path: str | Path) -> Probe:
    p = Path(path)
    return _probe_cached(str(p.resolve()), p.stat().st_mtime)


def grab_gray(path: str | Path, times: list[float], w: int = 216, h: int = 384) -> np.ndarray:
    """Grayscale frames (len(times), h, w) as float32, sampled at the given times."""
    frames = []
    a, b = min(times), max(times)
    if len(times) > 2 and b - a <= 30:
        # one decode of the span is much faster than one seek per frame
        n = len(times)
        step = (b - a) / max(n - 1, 1)
        out = subprocess.run([ffmpeg_bin(), "-v", "error", "-ss", f"{max(a - step / 2, 0):.3f}", "-t",
                              f"{b - a + step:.3f}", "-i", str(path), "-vf",
                              f"fps={1 / max(step, 0.04):.4f},scale={w}:{h}:flags=area,format=gray",
                              "-frames:v", str(n), "-f", "rawvideo", "-"], capture_output=True)
        k = len(out.stdout) // (w * h)
        if k >= max(2, n // 2):
            return np.frombuffer(out.stdout[:k * w * h], np.uint8).reshape(k, h, w).astype(np.float32)
    for t in times:
        out = subprocess.run([ffmpeg_bin(), "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", str(path),
                              "-frames:v", "1", "-vf", f"scale={w}:{h}:flags=area,format=gray",
                              "-f", "rawvideo", "-"], capture_output=True)
        if len(out.stdout) == w * h:
            frames.append(np.frombuffer(out.stdout, np.uint8).reshape(h, w))
    if not frames:
        raise RuntimeError(f"could not read frames from {path}")
    return np.stack(frames).astype(np.float32)


def grab_rgb(path: str | Path, t: float, w: int, h: int) -> np.ndarray:
    out = subprocess.run([ffmpeg_bin(), "-v", "error", "-ss", f"{max(t, 0):.3f}", "-i", str(path),
                          "-frames:v", "1", "-vf", f"scale={w}:{h}", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                         capture_output=True)
    return np.frombuffer(out.stdout, np.uint8).reshape(h, w, 3)


@dataclass
class Box:
    x: int
    y: int
    w: int
    h: int

    def as_dict(self) -> dict:
        return asdict(self)

    @property
    def aspect(self) -> float:
        return self.w / self.h if self.h else 1.0


def _bars(g: np.ndarray, axis: int) -> tuple[int, int]:
    """Black/static bars along one axis: leading/trailing lines that are dark and never change."""
    # median, so burned-in text sitting in a bar doesn't count as picture
    mean = np.median(g.mean(axis=0), axis=axis - 1)
    tstd = np.median(g.std(axis=0), axis=axis - 1)
    flat = (mean < 24) & (tstd < 4)
    n = len(flat)
    a = 0
    while a < n and flat[a]:
        a += 1
    b = n
    while b > a and flat[b - 1]:
        b -= 1
    return a, b


def _soft_band_edge(g: np.ndarray, lo: float, hi: float) -> int | None:
    """A fixed horizontal line between lo..hi (fractions of height) where a blurred copy meets
    the real picture. Returns the row index or None."""
    f, H, W = g.shape
    e = np.abs(np.diff(g, axis=1))                         # (f, H-1, W)
    frac = (e > 5).mean(axis=2)
    pers = np.percentile(frac, 25, axis=0)                 # must be there in most frames
    a, b = int(H * lo), int(H * hi)
    i = a + int(np.argmax(pers[a:b]))
    med = float(np.median(pers))
    if pers[i] < 0.55 or pers[i] < 2.2 * max(med, 0.05):
        return None
    hf = np.abs(g[:, :, 2:] + g[:, :, :-2] - 2 * g[:, :, 1:-1]).mean(axis=(0, 2))   # detail per row
    band = hf[:i] if i < H / 2 else hf[i + 1:]
    body = hf[i + 1:] if i < H / 2 else hf[:i]
    if len(band) == 0 or np.percentile(band, 90) > 0.25 * np.median(body):  # a blurred copy has almost no fine detail
        return None
    return i + 1 if i < H / 2 else i


_BOX_CACHE: dict | None = None


def _box_cache_file() -> Path:
    import os
    d = Path(os.environ.get("RV_STUDIO_CACHE", Path.home() / ".cache" / "rankvault-studio"))
    d.mkdir(parents=True, exist_ok=True)
    return d / "boxes.json"


def content_box(path: str | Path, start: float = 0.0, end: float | None = None, samples: int = 9) -> Box:
    """Cached wrapper around detect_box (keyed by file, size, mtime and range)."""
    global _BOX_CACHE
    p = Path(path)
    st = p.stat()
    key = f"{p.resolve()}|{st.st_size}|{int(st.st_mtime)}|{start:.2f}|{end if end is None else round(end, 2)}|v3"
    if _BOX_CACHE is None:
        try:
            _BOX_CACHE = json.loads(_box_cache_file().read_text())
        except Exception:
            _BOX_CACHE = {}
    if key in _BOX_CACHE:
        return Box(**_BOX_CACHE[key])
    box = detect_box(path, start, end, samples)
    _BOX_CACHE[key] = box.as_dict()
    try:
        _box_cache_file().write_text(json.dumps(_BOX_CACHE))
    except Exception:
        pass
    return box


def detect_box(path: str | Path, start: float = 0.0, end: float | None = None, samples: int = 9) -> Box:
    """The rectangle of real picture inside a clip, ignoring black bars and blurred padding.

    Reposted TikToks often put a landscape or square video inside a 9:16 frame with black bars or a
    blurred copy behind it. Scaling the whole frame makes the real picture tiny; cropping to 9:16
    makes it look zoomed. This finds the real picture so templates can place it properly.
    """
    p = probe(path)
    end = min(end if end is not None else p.duration, p.duration) or p.duration
    span = max(end - start, 0.1)
    times = [start + span * (i + 0.5) / samples for i in range(samples)]
    W = 216
    H = max(int(W * p.height / max(p.width, 1)), 64)
    g = grab_gray(path, times, W, H)
    r0, r1 = _bars(g, 2)
    c0, c1 = _bars(g, 1)
    if r0 == 0:
        t = _soft_band_edge(g, 0.04, 0.4)
        r0 = t or 0
    if r1 == H:
        b = _soft_band_edge(g, 0.6, 0.96)
        r1 = b or H
    # a one-sided "bar" is usually just a dark wall or a dark dog at the edge: require it to be
    # pitch black and substantial, or mirrored on the other side like real padding
    def _sane(a, b, n, axis):
        lead, trail = a, n - b
        if lead and trail:
            return a, b
        side = slice(0, a) if lead else slice(b, n)
        band = g[:, side, :] if axis == "rows" else g[:, :, side]
        if max(lead, trail) < n * 0.08 or float(np.median(band)) > 12:
            return 0, n
        return a, b
    r0, r1 = _sane(r0, r1, H, "rows") if (r0 or r1 < H) and _bars(g, 2) == (r0, r1) else (r0, r1)
    c0, c1 = _sane(c0, c1, W, "cols")
    # ignore tiny trims: cutting under 10% would only zoom the clip a little for nothing
    if (r1 - r0) >= H * 0.9 and (c1 - c0) >= W * 0.9:
        r0, r1, c0, c1 = 0, H, 0, W
    if r1 - r0 < H * 0.25:
        r0, r1 = 0, H
    if c1 - c0 < W * 0.25:
        c0, c1 = 0, W
    sx, sy = p.width / W, p.height / H
    x, y = int(round(c0 * sx)) // 2 * 2, int(round(r0 * sy)) // 2 * 2
    w = (int(round(c1 * sx)) - x) // 2 * 2
    h = (int(round(r1 * sy)) - y) // 2 * 2
    return Box(x, y, max(w, 2), max(h, 2))


def scene_cuts(path: str | Path, threshold: float = 0.32, min_gap: float = 0.6) -> list[float]:
    """Times (s) where a viral compilation cuts to its next shot."""
    err = subprocess.run([ffmpeg_bin(), "-hide_banner", "-i", str(path), "-vf",
                          f"scale=216:-2,select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    cuts, last = [], -10.0
    for m in re.finditer(r"pts_time:([\d.]+)", err):
        t = float(m.group(1))
        if t - last >= min_gap:
            cuts.append(round(t, 3))
            last = t
    return cuts


def shots(path: str | Path, threshold: float = 0.32) -> list[tuple[float, float]]:
    d = probe(path).duration
    cuts = [0.0] + [c for c in scene_cuts(path, threshold) if 0.3 < c < d - 0.3] + [d]
    return [(round(a, 3), round(b, 3)) for a, b in zip(cuts, cuts[1:]) if b - a >= 0.5]


def sharpness(path: str | Path, start: float = 0.0, end: float | None = None) -> float:
    """Variance of the Laplacian on a few frames at 1080 wide (higher = sharper). <60 looks soft."""
    p = probe(path)
    end = end or p.duration
    times = [start + (end - start) * f for f in (0.2, 0.5, 0.8)]
    h = int(1080 * p.height / max(p.width, 1)) // 2 * 2
    g = grab_gray(path, times, 1080, max(h, 2))
    lap = g[:, 1:-1, 1:-1] * 4 - g[:, :-2, 1:-1] - g[:, 2:, 1:-1] - g[:, 1:-1, :-2] - g[:, 1:-1, 2:]
    return float(np.median([l.var() for l in lap]))
