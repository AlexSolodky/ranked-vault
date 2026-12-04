"""Render a Studio project to a 1080x1920 Short, or one preview frame of it.

Rules (Alex, Dec 3-4): never zoom or crop into the sides of a clip; find the real picture first
(sources often carry their own bars or blurred padding); the clip always spans the full width;
9:16 clips in the full-screen look play untouched. Text is drawn by graphics.py so the preview and
the render match.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PIL import Image

from . import graphics as gx
from .. import textclean
from .media import Box, content_box, probe, run_ffmpeg
from .project import NUM_COLORS, ClipRef, Project, description_text

FPS = 30
W, H = 1080, 1920
Log = Callable[[str, float], None]


def _noop(msg: str, frac: float = 0.0) -> None:
    print(msg)


# --------------------------------------------------------------------------- planning

@dataclass
class Seg:
    clip: ClipRef
    start: float
    dur: float
    box: Box
    index: int        # position in playback
    src_dur: float
    text: tuple[float, float] = (0.0, 0.0)   # burned-in source text: share of height at top / bottom


def plan(p: Project, crops: dict | None = None, auto_text: bool = True) -> list[Seg]:
    """Trim times and picture boxes for every clip in playback order (fits max_seconds)."""
    segs: list[Seg] = []
    for i, c in enumerate(p.playback()):
        info = probe(c.file)
        start = min(max(float(c.start or 0), 0), max(info.duration - 0.5, 0))
        end = min(float(c.end) if c.end else info.duration, info.duration)
        dur = max(end - start, 0.5)
        if c.crop:
            box = Box(int(c.crop["x"]), int(c.crop["y"]), int(c.crop["w"]), int(c.crop["h"]))
        else:
            box = content_box(c.file, start, end)     # cached on disk
        segs.append(Seg(c, start, dur, box, i, info.duration))
    # cards between clips count toward the cap too
    cards = p.cards or {}
    card_total = (float(cards.get("seconds", 0.67)) * (len(segs) - (0 if cards.get("before_first") else 1))
                  if cards.get("enabled") and segs else 0.0)
    cap = (p.max_seconds - card_total) if p.max_seconds else None
    total = sum(s.dur for s in segs)
    if cap and total > cap:
        if p.template == "ranking":
            # every rank must stay: shorten each clip by the same share, never below 2s
            k = cap / total
            for s in segs:
                s.dur = max(2.0, round(s.dur * k, 2))
        else:
            left, kept = cap, []
            for s in segs:
                if left < 1.5:
                    break
                s.dur = min(s.dur, left)
                left -= s.dur
                kept.append(s)
            segs = kept
    return segs


# --------------------------------------------------------------------------- graphics layers

def _num_style(look: dict, rank: int, size: int) -> gx.TextStyle:
    cols = NUM_COLORS.get(look.get("num_colors", "medal"), NUM_COLORS["medal"])
    top, bot = cols[min(rank - 1, len(cols) - 1)]
    return gx.TextStyle(font=look["num_font"], size=size, color=top, gradient=(top, bot),
                        stroke=int(look.get("num_stroke", 5)), shadow=4, shadow_offset=(0, 4))


def _label_style(look: dict, size: int | None = None) -> gx.TextStyle:
    return gx.TextStyle(font=look["label_font"], size=size or int(look["label_size"]), color=look["label_color"],
                        stroke=int(look.get("label_stroke", 0)), shadow=4, shadow_offset=(0, 3),
                        shadow_alpha=230, align="left")


def _title_style(look: dict) -> gx.TextStyle:
    return gx.TextStyle(font=look["title_font"], size=int(look["title_size"]), color=look["title_color"],
                        highlight=look.get("highlight", "#FFD21F"), highlight2=look.get("highlight2", ""),
                        stroke=int(look.get("title_stroke", 0)), shadow=int(look.get("title_shadow", 0)),
                        shadow_offset=(0, 5), box=look.get("title_box", ""), box_pad=(26, 10), line_gap=1.12)


def caption_layer(text: str, look: dict) -> Image.Image:
    img = gx.blank(look['canvas_w'], look['canvas_h'])
    if not text:
        return img
    if look.get("caption_style", "box") == "box":
        st = gx.TextStyle(font=look.get("caption_font", "Inter SemiBold"), size=int(look.get("caption_size", 46)),
                          color="#000000", box="#FFFFFF", box_pad=(24, 8), box_radius=14, line_gap=1.18)
    else:
        st = gx.TextStyle(font=look.get("caption_font", "Montserrat Black"), size=int(look.get("caption_size", 56)),
                          color="#FFFFFF", highlight=look.get("highlight", "#FFE11F"), stroke=5, shadow=5)
    gx.place(img, gx.render_text(text, st, 820), look['canvas_w'] // 2, int(look.get("caption_y", 1280)))
    return img


def ranking_layers(p: Project, look: dict, seg_index: int, segs: list[Seg]) -> tuple[Image.Image, Image.Image]:
    """(static layer, animated current-label layer) for one ranking segment."""
    static, anim = gx.blank(look['canvas_w'], look['canvas_h']), gx.blank(look['canvas_w'], look['canvas_h'])
    if p.title and not float(look.get("title_seconds", 0) or 0):
        title = gx.render_text(p.title, _title_style(look), 1000)
        gx.place(static, title, look['canvas_w'] // 2, int(look["title_y"]))
    if look.get("rank_tag") and segs:
        r = segs[seg_index].clip.rank
        tag = gx.render_text(f"Rank|# {r}", gx.TextStyle(font="Montserrat Black Italic", size=40, stroke=3,
                                                          shadow=4, line_gap=0.95, align="left"))
        gx.place(static, tag, int(look["col_x"]), int(look.get("tag_y", 1120)), "left")
    if look.get("column", True) is False:
        if p.watermark:
            _watermark(static, p, look)
        return static, anim
    n = max(c.rank for c in p.clips) if p.clips else 5
    top, bottom = int(look["col_top"]), int(look["col_bottom"])
    spacing = min(175, (bottom - top) / max(n - 1, 1))
    size = int(look.get("num_size") or min(110, spacing * 0.60))
    by_rank = {c.rank: c for c in p.clips}
    played = {s.clip.rank for s in segs[:seg_index]}
    current = segs[seg_index].clip.rank if segs else None
    dot = "." if look.get("num_dot", True) else ""
    label_size = int(look["label_size"])
    for r in range(1, n + 1):
        y = int(top + (r - 1) * spacing)
        num = gx.render_text(f"{r}{dot}", _num_style(look, r, size))
        x0, _ = gx.place(static, num, int(look["col_x"]) - 6, y, "left")
        c = by_rank.get(r)
        if not c or not c.label:
            continue
        lx = x0 + num.width - 4 + int(look.get("label_gap", 14))
        max_w = look['canvas_w'] - 160 - lx              # stay clear of TikTok's right-side buttons
        st = _label_style(look, label_size)
        lab = gx.render_text(c.label, st, 10_000)
        while lab.width > max_w and st.size > 18:
            st.size -= 2
            lab = gx.render_text(c.label, st, 10_000)
        ly = y + int(size * 0.04)
        if r in played:
            gx.place(static, lab, lx, ly, "left")
        elif r == current:
            gx.place(anim, lab, lx, ly, "left")
    if p.watermark:
        _watermark(static, p, look)
    return static, anim


def _watermark(img: Image.Image, p: Project, look: dict) -> None:
    wm = gx.render_text(p.watermark, gx.TextStyle(font="Montserrat ExtraBold", size=30, color="#FFFFFFA0",
                                                  shadow=3, shadow_alpha=120))
    gx.place(img, wm, look['canvas_w'] // 2, int(look.get("watermark_y", 1600)))


def title_layer(p: Project, look: dict) -> Image.Image:
    img = gx.blank(look['canvas_w'], look['canvas_h'])
    if p.title:
        gx.place(img, gx.render_text(p.title, _title_style(look), 980), look['canvas_w'] // 2, int(look["title_y"]))
    return img


def comp_layers(p: Project, look: dict, seg: Seg) -> tuple[Image.Image, Image.Image]:
    """(title layer shown for the first title_seconds of the video, static layer)."""
    title, static = gx.blank(look['canvas_w'], look['canvas_h']), gx.blank(look['canvas_w'], look['canvas_h'])
    if p.title and seg.index == 0:
        gx.place(title, gx.render_text(p.title, _title_style(look), 900), look['canvas_w'] // 2, int(look["title_y"]))
    if p.watermark:
        wm = gx.render_text(p.watermark, gx.TextStyle(font="Montserrat ExtraBold", size=30, color="#FFFFFFA0",
                                                      shadow=3, shadow_alpha=120))
        gx.place(static, wm, look['canvas_w'] // 2, int(look.get("watermark_y", 1600)))
    return title, static


# --------------------------------------------------------------------------- video graph

_TEXT_CACHE: dict = {}


def _burned_text(file: str, start: float, end: float) -> tuple[float, float]:
    """Burned-in source text (top, bottom share of height). Only computed when a trim could hide it."""
    key = (file, round(start, 1), round(end, 1))
    if key not in _TEXT_CACHE:
        _TEXT_CACHE[key] = textclean.text_crop(file, start, end) if textclean.available() else (0.0, 0.0)
    return _TEXT_CACHE[key]


def video_graph(look: dict, seg: Seg, layout: str | None = None) -> tuple[str, str]:
    """Filtergraph from input 0 (the clip) to [base]. Returns (graph, note)."""
    layout = layout or look.get("layout", "blur")
    W, H = look["canvas_w"], look["canvas_h"]
    b = seg.box
    c = seg.clip
    if layout == "full":
        by, bh = 0, H
    else:
        by, bh = int(look.get("box_top", 270)), int(look.get("box_height", 1380))
    a = b.w / b.h
    sh = int(round(W / a)) // 2 * 2           # picture height at full width
    fit = c.fit
    if layout == "full" and abs(sh - H) <= H * 0.04:
        fit = "fill"                           # same shape as the canvas (within 4%): plays full screen as is
    elif fit == "auto" and sh > bh and (sh - bh) / sh > 0.30:
        fit = "fit"                            # filling would cut more than the 19.3M reference does (28%)
    note = ""
    crop0 = f"crop={b.w}:{b.h}:{b.x}:{b.y},fps={FPS},setsar=1"
    if fit == "fit" and sh > bh:
        # whole picture visible: scale to the box height, centred (narrower than the frame)
        fw = int(round(bh * a)) // 2 * 2
        fg = f"scale={fw}:{bh}:flags=lanczos"
        ox, oy = (W - fw) // 2, by
        note = "fit"
    elif sh >= bh:
        # taller than the box: full width, trim top/bottom around the focus point (never the sides)
        spare = sh - bh
        if c.focus is not None:
            ycut = int(spare * min(max(c.focus, 0), 1))
        elif spare <= 0:
            ycut = 0
        else:
            ycut = int(spare * 0.42)
            top_t, bot_t = _burned_text(c.file, seg.start, seg.start + seg.dur)
            # the box crop already removed rows above b.y; text fractions are of the full source height
            src_h = probe(c.file).height
            top_px = max(top_t * src_h - b.y, 0) * sh / b.h
            bot_px = max(bot_t * src_h - (src_h - b.y - b.h), 0) * sh / b.h
            if top_px and top_px <= spare:
                ycut = int(top_px)
                note = "hid source text at top; "
            elif bot_px and bot_px <= spare:
                ycut = int(spare - bot_px)
                note = "hid source text at bottom; "
        ycut = ycut // 2 * 2
        fg = f"scale={W}:{sh}:flags=lanczos,crop={W}:{bh}:0:{ycut}"
        ox, oy = 0, by
        note += f"fill (trims {100 * (sh - bh) / sh:.0f}% top/bottom)" if sh > bh else "exact"
    else:
        # wider than the box: full width, centred in the box, background shows above and below
        fg = f"scale={W}:{sh}:flags=lanczos"
        ox, oy = 0, by + ((bh - sh) // 2 if look.get("valign", "center") == "center" else 0)
        note = "letterboxed"
    bgcol = look.get("background", "#000000").lstrip("#")
    if layout in ("blur", "full"):
        sw, shh = W // 4 // 2 * 2, H // 4 // 2 * 2
        bg = (f"[src]scale={sw}:{shh}:force_original_aspect_ratio=increase,crop={sw}:{shh},"
              f"boxblur=12:3,eq=brightness=-0.06:saturation=1.15,scale={W}:{H}:flags=bicubic[bg]")
        graph = f"[0:v]{crop0},split=2[src][f0];{bg};[f0]{fg}[fg];[bg][fg]overlay={ox}:{oy}[base]"
    else:
        graph = (f"color=c=0x{bgcol}:s={W}x{H}:r={FPS}[bg];"
                 f"[0:v]{crop0},{fg}[fg];[bg][fg]overlay={ox}:{oy}:shortest=1[base]")
    return graph, note


def _audio_graph(has_audio: bool, idx: int, vol: float, dur: float) -> str:
    out = max(dur - 0.06, 0)
    if has_audio:
        return (f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol:.2f},"
                f"loudnorm=I=-15:TP=-1.5:LRA=11,aresample=48000,"
                f"afade=t=in:d=0.03,afade=t=out:st={out:.3f}:d=0.06,apad,atrim=0:{dur:.3f}[a]")
    return f"[{idx}:a]atrim=0:{dur:.3f}[a]"


def render_segment(p: Project, look: dict, segs: list[Seg], i: int, out: Path, tmp: Path,
                   preview_at: float | None = None, fast: bool = False) -> str:
    seg = segs[i]
    info = probe(seg.clip.file)
    graph, note = video_graph(look, seg)
    layers: list[tuple[Path, str]] = []           # (png, overlay options)
    if p.template == "ranking":
        static, anim = ranking_layers(p, look, i, segs)
        if preview_at is not None:
            static.alpha_composite(anim)
            anim = None
        layers.append((static, ""))
        if anim is not None:
            layers.append((anim, "anim"))
        secs = float(look.get("title_seconds", 0) or 0)
        if secs and seg.index == 0 and p.title:
            layers.append((title_layer(p, look), f"until:{secs}" if preview_at is None else ""))
    else:
        title, static = comp_layers(p, look, seg)
        layers.append((static, ""))
        if seg.index == 0 and p.title:
            secs = float(look.get("title_seconds", 2.5) or 0)
            layers.append((title, f"until:{secs}" if secs and preview_at is None else ""))
    if seg.clip.caption:
        layers.append((caption_layer(seg.clip.caption, look), ""))

    dur = seg.dur
    if preview_at is not None:
        t0 = seg.start + min(max(preview_at, 0), max(dur - 0.1, 0))
        inputs = ["-ss", f"{t0:.3f}", "-i", seg.clip.file]
    else:
        inputs = ["-ss", f"{seg.start:.3f}", "-t", f"{dur:.3f}", "-i", seg.clip.file]
    idx = 1
    chain = graph
    last = "[base]"
    for k, (img, opt) in enumerate(layers):
        png = tmp / f"seg{i}_l{k}.png"
        img.save(png)
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur + 0.2:.3f}", "-i", str(png)]
        lab = f"[l{k}]"
        if opt == "anim":
            chain += (f";[{idx}:v]format=rgba,fade=t=in:st=0.2:d=0.3:alpha=1{lab};"
                      f"{last}{lab}overlay=x='-40*max(0\\,1-max(0\\,t-0.2)/0.3)':y=0:eval=frame:shortest=1[o{k}]")
        elif opt.startswith("until:"):
            secs = float(opt.split(":")[1])
            chain += f";{last}[{idx}:v]overlay=0:0:enable='lt(t\\,{secs:.2f})':shortest=1[o{k}]"
        else:
            chain += f";{last}[{idx}:v]overlay=0:0:shortest=1[o{k}]"
        last = f"[o{k}]"
        idx += 1
    if preview_at is not None:
        chain += f";{last}format=rgb24[v]"
        run_ffmpeg([*inputs, "-filter_complex", chain, "-map", "[v]", "-frames:v", "1", str(out)])
        return note
    pad = max(dur - (info.duration - seg.start), 0)
    if pad > 0.05:
        chain += f";{last}tpad=stop_mode=clone:stop_duration={pad:.3f}[pd]"
        last = "[pd]"
    chain += f";{last}format=yuv420p[v]"
    if not info.has_audio:
        inputs += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    chain += ";" + _audio_graph(info.has_audio, idx, seg.clip.volume, dur)
    run_ffmpeg([*inputs, "-filter_complex", chain, "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
                "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast" if fast else "medium",
                "-crf", "20" if fast else "17", "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "60",
                "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(out)])
    return note


def render_card(text: str, look: dict, out: Path, tmp: Path, fast: bool = False) -> None:
    """A short black card with centred text between clips (the @blakecore.0 format)."""
    cw, ch = look["canvas_w"], look["canvas_h"]
    img = gx.blank(cw, ch)
    if text:
        st = gx.TextStyle(font=look.get("card_font", "Tinos Bold"), size=int(look.get("card_size", 72)),
                          color=look.get("card_color", "#FFFFFF"), highlight=look.get("highlight", "#FFD21F"))
        gx.place(img, gx.render_text(text, st, int(cw * 0.8)), cw // 2, ch // 2)
    png = tmp / f"card_{abs(hash(text)) % 10**8}.png"
    img.save(png)
    dur = float(look.get("card_seconds", 0.67))
    bg = look.get("card_background", "#000000").lstrip("#")
    run_ffmpeg(["-f", "lavfi", "-i", f"color=c=0x{bg}:s={cw}x{ch}:r={FPS}:d={dur:.3f}", "-loop", "1",
                "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(png),
                "-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo",
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]",
                "-map", "[v]", "-map", "2:a", "-t", f"{dur:.3f}", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "veryfast" if fast else "medium", "-crf", "17",
                "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", "60",
                "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(out)])


# --------------------------------------------------------------------------- entry points

def report_path(video: Path) -> Path:
    """Render report next to the video. Never `<name>.json`: that is where projects live."""
    return Path(video).with_name(Path(video).stem + ".report.json")


def render(p: Project, out_path: str | Path, log: Log = _noop, fast: bool = False,
           keep: str | Path | None = None) -> dict:
    """Render the whole project. Returns a report dict (also written next to the video as .json)."""
    out_path = Path(out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(keep) if keep else Path(tempfile.mkdtemp(prefix="rvstudio_"))
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        if not p.clips:
            raise ValueError("add at least one clip")
        look = p.look()
        log("finding the real picture in each clip", 0.02)
        segs = plan(p)
        parts, notes, jobs = [], [], []
        cards = p.cards or {}
        card_secs = 0.0
        made_cards: dict[str, Path] = {}
        for i, s in enumerate(segs):
            card_text = s.clip.card if s.clip.card is not None else cards.get("text", "")
            if cards.get("enabled") and (i > 0 or cards.get("before_first")):
                clook = {**look, **{f"card_{k}": v for k, v in cards.items() if k not in ("enabled", "text")}}
                if card_text not in made_cards:          # identical cards are rendered once
                    made_cards[card_text] = tmp / f"card{len(made_cards):03d}.mkv"
                    jobs.append(("card", card_text, clook, made_cards[card_text]))
                parts.append(made_cards[card_text])
                card_secs += float(clook.get("card_seconds", 0.67))
            part = tmp / f"part{i:03d}.mkv"
            jobs.append(("clip", i, None, part))
            parts.append(part)
        from concurrent.futures import ThreadPoolExecutor
        done = [0]
        results: dict[int, str] = {}

        def work(job):
            kind, a, clook, out = job
            if kind == "card":
                render_card(a, clook, out, tmp, fast=fast)
            else:
                results[a] = render_segment(p, look, segs, a, out, tmp, fast=fast)
            done[0] += 1
            log(f"rendered {done[0]}/{len(jobs)}", 0.05 + 0.85 * done[0] / len(jobs))
        # two ffmpeg processes at once keeps every core busy on short clips
        with ThreadPoolExecutor(max_workers=2) as ex:
            list(ex.map(work, jobs))
        for i, s in enumerate(segs):
            notes.append({"file": s.clip.file, "rank": s.clip.rank, "start": s.start, "dur": round(s.dur, 2),
                          "box": s.box.as_dict(), "placement": results.get(i, "")})
        log("joining", 0.93)
        lst = tmp / "parts.txt"
        lst.write_text("".join(f"file '{x}'\n" for x in parts))
        # video copied as is; audio (PCM in the parts) encoded once, so 60+ clips never drift
        run_ffmpeg(["-f", "concat", "-safe", "0", "-i", str(lst), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(out_path)])
        report = {"video": str(out_path), "seconds": round(sum(s.dur for s in segs) + card_secs, 2), "clips": notes,
                  "project": p.to_json()}
        warnings = []
        if look["canvas_h"] > look["canvas_w"] and report["seconds"] > 58.05:
            warnings.append(f"vertical video is {report['seconds']}s: over 58s, YouTube blocks Shorts with claimed "
                            f"clips past 60s. Set max_seconds to 58 or trim clips.")
        report["warnings"] = warnings
        for w in warnings:
            log("WARNING: " + w, 0.99)
        out_path.with_suffix(".txt").write_text(description_text(p))
        report_path(out_path).write_text(json.dumps(report, indent=1, ensure_ascii=False))
        log(f"done: {report['seconds']}s", 1.0)
        return report
    finally:
        if not keep:
            shutil.rmtree(tmp, ignore_errors=True)


def preview(p: Project, clip_index: int, out_png: str | Path, at: float | None = None,
            crops: dict | None = None) -> Path:
    """One finished-looking frame of the clip at playback position clip_index (all labels so far shown)."""
    out_png = Path(out_png)
    tmp = Path(tempfile.mkdtemp(prefix="rvprev_"))
    try:
        look = p.look()
        segs = plan(p, crops=crops if crops is not None else {})
        i = min(max(clip_index, 0), len(segs) - 1)
        render_segment(p, look, segs, i, out_png, tmp, preview_at=at if at is not None else segs[i].dur * 0.5)
        return out_png
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
