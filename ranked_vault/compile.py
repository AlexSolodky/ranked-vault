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
  "edit_style": "light",                    # "heavy" adds a punch-in zoom and a whoosh on every cut;
                                            # "music" = plain compilation with a music bed, no per-clip captions
  "music": {"file": "music/Carefree.mp3", "credit": "Carefree by Kevin MacLeod (incompetech.com), CC BY 4.0"},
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
    title_seconds: float | None = 2.5   # hook title on the first clip only (None = on every clip)
    max_seconds: float | None = None
    description: str = ""
    hashtags: list[str] = field(default_factory=list)
    edit_style: str = "light"
    music: dict | None = None   # {"file", "credit", "volume" (music, default 0.5), "clip_volume" (default 0.7)}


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
                       title_seconds=d.get("title_seconds", 2.5),
                       max_seconds=d.get("max_seconds"), description=d.get("description", ""),
                       hashtags=d.get("hashtags", []), edit_style=d.get("edit_style", "light"),
                       music=d.get("music"))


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
    if comp.music and comp.music.get("credit"):
        lines += ["", f"Music: {comp.music['credit']}"]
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
                if c.caption and comp.edit_style != "music" else []
            show_title = comp.title_seconds is None or i == 0
            edit(EditJob(src=c.file, out=part, layout=layout, title=comp.title if show_title else "",
                         title_style=comp.title_style, title_seconds=comp.title_seconds,
                         caption_style=style, caption_source="none", watermark=comp.watermark,
                         start=s, end=e, words=words), log=lambda *_: None)
            if comp.edit_style == "heavy":
                part = punch_in(part, tmp / f"zoom{i:02d}.mp4")
            parts.append(part)
            log(f"  {i + 1}. {c.credit or c.file.name}: {e - s:.1f}s ({layout}) {c.caption!r}")
        lst = tmp / "parts.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        out.parent.mkdir(parents=True, exist_ok=True)
        if comp.edit_style == "heavy":
            joined = tmp / "joined.mp4"
            ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
            add_whooshes(joined, out, cuts=_cut_times(segs))
        elif comp.music:
            joined = tmp / "joined.mp4"
            ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
            add_music(joined, out, comp.music)
        else:
            ff(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)])
        out.with_suffix(".txt").write_text(description_text(comp, [c for c, _, _ in segs]))
        log(f"done: {out} ({sum(e - s for _, s, e in segs):.1f}s, {len(segs)} clips)")
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


ZOOM = 0.10       # punch-in size at the start of each clip (heavy style)
ZOOM_SECONDS = 0.35


def punch_in(src: Path, out: Path) -> Path:
    """Start the clip zoomed in a little and ease back to normal, for a snappier cut."""
    z = f"(1+{ZOOM}*max(0,1-t/{ZOOM_SECONDS}))"
    ff(["-i", str(src), "-filter_complex",
        f"[0:v]scale=w='trunc(iw*{z}/2)*2':h=-2:eval=frame,crop=1080:1920,setsar=1[v]",
        "-map", "[v]", "-map", "0:a", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
        "-pix_fmt", "yuv420p", "-c:a", "copy", str(out)])
    return out


def _cut_times(segs) -> list[float]:
    t, out = 0.0, []
    for _, s, e in segs[:-1]:
        t += e - s
        out.append(t)
    return out


def add_music(src: Path, out: Path, music: dict) -> Path:
    """Lay a licensed music track under the clips' own sound, fading out at the end."""
    dur = probe(src)["duration"]
    mv, cv = float(music.get("volume", 0.5)), float(music.get("clip_volume", 0.7))
    fade = max(dur - 1.5, 0)
    ff(["-i", str(src), "-stream_loop", "-1", "-i", str(music["file"]), "-filter_complex",
        f"[0:a]volume={cv}[c];[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{dur:.3f},"
        f"volume={mv},afade=t=in:d=0.5,afade=t=out:st={fade:.3f}:d=1.5[m];"
        f"[c][m]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(out)])
    return out


def add_whooshes(src: Path, out: Path, cuts: list[float]) -> Path:
    """Mix a short synthesized whoosh (our own sound, no library) under each cut."""
    if not cuts:
        ff(["-i", str(src), "-c", "copy", "-movflags", "+faststart", str(out)])
        return out
    whoosh = ("anoisesrc=d=0.4:c=pink:r=48000,highpass=f=500,lowpass=f=4000,"
              "afade=t=in:d=0.18,afade=t=out:st=0.18:d=0.22,volume=0.35,aformat=channel_layouts=stereo")
    n = len(cuts)
    chains = [f"{whoosh},asplit={n}" + "".join(f"[w{i}]" for i in range(n))] if n > 1 else [f"{whoosh}[w0]"]
    for i, c in enumerate(cuts):
        ms = max(int((c - 0.2) * 1000), 0)
        chains.append(f"[w{i}]adelay={ms}|{ms}[d{i}]")
    chains.append("[0:a]" + "".join(f"[d{i}]" for i in range(n)) +
                  f"amix=inputs={n + 1}:duration=first:normalize=0[a]")
    ff(["-i", str(src), "-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[a]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])
    return out
