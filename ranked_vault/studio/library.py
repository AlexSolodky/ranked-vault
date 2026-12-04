"""The Studio library: paste a TikTok / Instagram / YouTube link, get a clean clip with its stats.

Files live under the Studio home folder:
  library/clips/<platform>-<creator>-<id>.mp4   the video (best quality, no watermark when offered)
  library/clips/<...>.json                      stats, picture box, sharpness, shot list
  library/thumbs/<...>.jpg
  projects/<id>.json, renders/<id>.mp4
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Callable

from .media import content_box, probe, run_ffmpeg, sharpness, shots


def home() -> Path:
    h = Path(os.environ.get("RV_STUDIO_HOME", Path.home() / "RankVault Studio")).expanduser()
    for d in ("library/clips", "library/thumbs", "projects", "renders"):
        (h / d).mkdir(parents=True, exist_ok=True)
    return h


def clips_dir() -> Path:
    return home() / "library" / "clips"


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "", s or "")[:40] or "clip"


def analyse(path: Path, meta: dict | None = None) -> dict:
    """Probe a clip and write its .json sidecar (picture box, sharpness, shots, thumbnail)."""
    meta = dict(meta or {})
    info = probe(path)
    meta.update({"file": str(path), "name": path.name, "width": info.width, "height": info.height,
                 "duration": round(info.duration, 2), "fps": round(info.fps, 2), "has_audio": info.has_audio})
    try:
        meta["box"] = content_box(path).as_dict()
    except Exception as e:
        meta["box"] = {"x": 0, "y": 0, "w": info.width, "h": info.height}
        meta["box_error"] = str(e)
    try:
        meta["sharpness"] = round(sharpness(path), 1)
    except Exception:
        meta["sharpness"] = None
    try:
        meta["shots"] = shots(path) if info.duration > 8 else [(0.0, round(info.duration, 2))]
    except Exception:
        meta["shots"] = [(0.0, round(info.duration, 2))]
    b = meta["box"]
    meta["quality"] = quality_note(meta)
    thumb = home() / "library" / "thumbs" / (path.stem + ".jpg")
    try:
        run_ffmpeg(["-ss", f"{min(1.0, info.duration / 3):.2f}", "-i", str(path), "-frames:v", "1",
                    "-vf", f"crop={b['w']}:{b['h']}:{b['x']}:{b['y']},scale=270:-2", "-q:v", "4", str(thumb)])
        meta["thumb"] = str(thumb)
    except Exception:
        pass
    meta.setdefault("added", time.time())
    path.with_suffix(".json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    return meta


def quality_note(m: dict) -> str:
    b = m.get("box") or {}
    w = b.get("w") or m.get("width") or 0
    notes = []
    if w and w < 1080:
        notes.append(f"picture is {w}px wide (under 1080, will look soft)")
    if m.get("sharpness") is not None and m["sharpness"] < 40:
        notes.append("looks soft")
    return "; ".join(notes) or "ok"


def import_url(url: str, log: Callable[[str], None] = print) -> dict:
    """Download one video link with yt-dlp and analyse it. Returns the clip's metadata."""
    import yt_dlp

    out_dir = clips_dir()
    holder: dict = {}

    def hook(d):
        if d.get("status") == "finished":
            holder["file"] = d.get("filename")

    opts = {
        "outtmpl": str(out_dir / "%(extractor_key)s-%(uploader)s-%(id)s.%(ext)s"),
        # best picture first, prefer H.264 for compatibility; TikTok's no-watermark "play" format wins on res
        "format": "bv*+ba/b",
        "format_sort": ["res", "vcodec:h264", "br"],
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "noprogress": True,
        "no_warnings": True,
        "progress_hooks": [hook],
        "restrictfilenames": True,
    }
    log(f"downloading {url}")
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        fn = Path(ydl.prepare_filename(info)).with_suffix(".mp4")
    if not fn.exists():
        cand = sorted(out_dir.glob(f"*{info.get('id')}*"), key=lambda p: p.stat().st_mtime)
        cand = [c for c in cand if c.suffix in (".mp4", ".mkv", ".webm", ".mov")]
        if not cand:
            raise RuntimeError("download finished but the file was not found")
        fn = cand[-1]
    if fn.suffix != ".mp4":
        mp4 = fn.with_suffix(".mp4")
        run_ffmpeg(["-i", str(fn), "-c", "copy", str(mp4)])
        fn.unlink(missing_ok=True)
        fn = mp4
    likes, comments, shares = (info.get("like_count") or 0, info.get("comment_count") or 0,
                               info.get("repost_count") or 0)
    meta = {
        "url": info.get("webpage_url") or url, "platform": info.get("extractor_key", ""),
        "creator": "@" + (info.get("uploader") or info.get("uploader_id") or "").lstrip("@"),
        "title": info.get("title") or info.get("description") or "",
        "views": info.get("view_count"), "likes": likes, "comments": comments, "shares": shares,
        "engagement": likes + comments + shares, "posted": info.get("upload_date"),
    }
    log("analysing picture area, sharpness and shots")
    return analyse(fn, meta)


def add_file(path: str | Path) -> dict:
    """Add a local video file (an upload) to the library."""
    src = Path(path)
    dst = clips_dir() / ("upload-" + _slug(src.stem) + src.suffix.lower())
    if src.resolve() != dst.resolve():
        dst.write_bytes(src.read_bytes())
    return analyse(dst, {"platform": "upload", "creator": "", "title": src.stem})


def list_clips() -> list[dict]:
    out = []
    for j in sorted(clips_dir().glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            m = json.loads(j.read_text())
            if Path(m.get("file", "")).exists():
                out.append(m)
        except Exception:
            continue
    return out


def clip_meta(file: str | Path) -> dict | None:
    j = Path(file).with_suffix(".json")
    if j.exists():
        try:
            return json.loads(j.read_text())
        except Exception:
            return None
    return None
