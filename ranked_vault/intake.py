"""Clip intake: shortlist -> downloaded files -> render-ready spec.

We don't scrape or bulk-download TikTok. Clips are saved one at a time with TikTok's own
"Save video" button (only offered where the creator allows downloads), which drops an MP4 in
~/Downloads. `ingest` then finds those files, matches them to the shortlist, copies them into the
video's folder and writes spec.json.

shortlist.json:
{
  "title": "Ranking the funniest dog moments",
  "hook": "...", "outro": "...",
  "clips": [
    {"rank": 1, "label": "...", "credit": "@handle", "url": "https://www.tiktok.com/@handle/video/123",
     "commentary": "...", "views": "6.1M"}
  ]
}
"""
from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm")


def video_id(url: str) -> str | None:
    m = re.search(r"/video/(\d+)", url or "")
    return m.group(1) if m else None


def handle(url: str) -> str | None:
    m = re.search(r"tiktok\.com/@([^/]+)/", url or "")
    return m.group(1).lower() if m else None


def find_downloads(folder: Path, since_minutes: float | None) -> list[Path]:
    cutoff = time.time() - since_minutes * 60 if since_minutes else 0
    files = [p for p in folder.iterdir() if p.suffix.lower() in VIDEO_EXT and p.stat().st_mtime >= cutoff]
    return sorted(files, key=lambda p: p.stat().st_mtime)


def match(shortlist: dict, files: list[Path]) -> dict[int, Path]:
    """Match clips to files by TikTok video id, then by @handle, then by save order."""
    clips = shortlist["clips"]
    out: dict[int, Path] = {}
    free = list(files)
    for key in (lambda c: video_id(c.get("url", "")), lambda c: handle(c.get("url", ""))):
        for c in clips:
            if c["rank"] in out:
                continue
            k = key(c)
            if not k:
                continue
            hit = next((f for f in free if k in f.name.lower()), None)
            if hit:
                out[c["rank"]] = hit
                free.remove(hit)
    # Remaining clips: assume they were saved in shortlist order (#5 first ... #1 last, as listed)
    for c in clips:
        if c["rank"] not in out and free:
            out[c["rank"]] = free.pop(0)
    return out


def ingest(shortlist_path: str | Path, downloads: str | Path, since_minutes: float | None = 180,
           log=print) -> Path:
    sl_path = Path(shortlist_path)
    sl = json.loads(sl_path.read_text())
    folder = sl_path.parent
    clips_dir = folder / "clips"
    clips_dir.mkdir(exist_ok=True)
    files = find_downloads(Path(downloads).expanduser(), since_minutes)
    mapping = match(sl, files)
    missing = [c["rank"] for c in sl["clips"] if c["rank"] not in mapping]
    if missing:
        raise SystemExit(f"No downloaded file found for rank(s) {missing}. Save them from TikTok and re-run.")
    spec_clips = []
    for c in sorted(sl["clips"], key=lambda c: -c["rank"]):
        src = mapping[c["rank"]]
        dst = clips_dir / f"rank{c['rank']}{src.suffix.lower()}"
        shutil.copy2(src, dst)
        log(f"#{c['rank']} {c['label']}: {src.name} -> {dst.relative_to(folder)}")
        spec_clips.append({k: v for k, v in {
            "file": str(dst.relative_to(folder)), "rank": c["rank"], "label": c["label"],
            "credit": c.get("credit", ""), "commentary": c.get("commentary", ""),
            "source_url": c.get("url", ""), "start": c.get("start"), "end": c.get("end"),
        }.items() if v is not None})
    spec = {k: v for k, v in sl.items() if k != "clips"}
    spec.setdefault("watermark", "@RankVault-Daily")
    spec["clips"] = spec_clips
    out = folder / "spec.json"
    out.write_text(json.dumps(spec, indent=2))
    log(f"wrote {out}")
    return out
