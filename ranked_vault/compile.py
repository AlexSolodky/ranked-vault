"""Compilation Shorts: several short clips on one theme cut together (Daily Dose of Dogs style).

Light editing on purpose: each clip keeps its own sound, gets a hook title at the top and one short
caption of our own, then the clips are joined with hard cuts. Vertical clips fill the frame; other
shapes sit over a blurred copy of themselves.

compilation.json:
{
  "title": "Dogs who chose violence 😤",   # hook title (top of frame)
  "title_seconds": 0,                       # 0 = title stays the whole video
  "watermark": "@Daily-Dose-of-Dogs-AMS",
  "caption_style": "random",
  "max_seconds": 58,                        # trims the last clips to fit (YouTube Shorts / royalty music)
  "clips": [
    {"file": "clips/a.mp4", "start": 1.0, "end": 7.5, "caption": "he will not forgive this",
     "credit": "@owner", "source_url": "https://www.tiktok.com/@owner/video/123"}
  ]
}
"""
from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from . import captions as cap
from .editor import EditJob, edit
from .render import ff, probe


@dataclass
class CompClip:
    file: Path
    start: float = 0.0
    end: float | None = None
    caption: str = ""
    credit: str = ""
    source_url: str = ""


@dataclass
class Compilation:
    title: str
    clips: list[CompClip]
    watermark: str = ""
    caption_style: str = "random"
    title_style: str = "plain"
    max_seconds: float | None = None
    description: str = ""
    hashtags: list[str] = field(default_factory=list)


def load(path: str | Path) -> Compilation:
    path = Path(path)
    d = json.loads(path.read_text())
    clips = []
    for c in d["clips"]:
        f = Path(c["file"])
        clips.append(CompClip(file=f if f.is_absolute() else path.parent / f, start=float(c.get("start", 0)),
                              end=c.get("end"), caption=c.get("caption", ""), credit=c.get("credit", ""),
                              source_url=c.get("source_url", "")))
    if not clips:
        raise ValueError("a compilation needs at least one clip")
    return Compilation(title=d.get("title", ""), clips=clips, watermark=d.get("watermark", ""),
                       caption_style=d.get("caption_style", "random"), title_style=d.get("title_style", "plain"),
                       max_seconds=d.get("max_seconds"), description=d.get("description", ""),
                       hashtags=d.get("hashtags", []))


def plan(comp: Compilation) -> list[tuple[CompClip, float, float]]:
    """(clip, start, end) for each clip, trimmed so the total fits max_seconds."""
    out, total = [], 0.0
    for c in comp.clips:
        dur = probe(c.file)["duration"]
        start = min(max(c.start, 0), max(dur - 0.5, 0))
        end = min(c.end if c.end is not None else dur, dur)
        if comp.max_seconds:
            left = comp.max_seconds - total
            if left < 1.5:
                break
            end = min(end, start + left)
        if end - start < 0.5:
            continue
        out.append((c, start, end))
        total += end - start
    return out


def description_text(comp: Compilation, used: list[CompClip]) -> str:
    lines = [comp.description or comp.title, ""]
    lines.append("Clips belong to their original creators. Go follow them:")
    for c in used:
        if c.credit:
            lines.append(f"{c.credit} {c.source_url}".strip())
    if comp.hashtags:
        lines += ["", " ".join(comp.hashtags)]
    return "\n".join(lines) + "\n"


def render(comp: Compilation, out: str | Path, log=print) -> Path:
    out = Path(out)
    segs = plan(comp)
    tmp = Path(tempfile.mkdtemp(prefix="rv_comp_"))
    try:
        parts = []
        style = cap.pick(comp.caption_style, seed=comp.title).name  # one caption look per video
        for i, (c, s, e) in enumerate(segs):
            info = probe(c.file)
            w, h = info["width"] or 1080, info["height"] or 1920
            layout = "full" if h / w >= 1.6 else "blurred"
            part = tmp / f"part{i:02d}.mp4"
            words = cap.estimate_words(c.caption, 0.25, min(e - s - 0.4, 2.2 + 0.35 * len(c.caption.split())))\
                if c.caption else []
            edit(EditJob(src=c.file, out=part, layout=layout, title=comp.title, title_style=comp.title_style,
                         caption_style=style, caption_source="none", watermark=comp.watermark,
                         start=s, end=e, words=words), log=lambda *_: None)
            parts.append(part)
            log(f"  {i + 1}. {c.credit or c.file.name}: {e - s:.1f}s ({layout}) {c.caption!r}")
        lst = tmp / "parts.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        out.parent.mkdir(parents=True, exist_ok=True)
        ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)])
        out.with_suffix(".txt").write_text(description_text(comp, [c for c, _, _ in segs]))
        log(f"done: {out} ({sum(e - s for _, s, e in segs):.1f}s, {len(segs)} clips)")
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
