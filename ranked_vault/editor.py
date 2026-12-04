"""Single-clip Short editor: one source clip -> a finished 1080x1920 Short.

Layouts
  full      clip cropped to fill the whole frame
  blurred   clip fitted to the width over a blurred, darkened copy of itself
  blackbox  clip fitted to the width on black
  split     clip on top, a second "filler" clip (gameplay, satisfying footage) on the bottom

Title card styles (top of frame): whitebox (black on white), plain (white, outlined), blackbox (white on black)
Captions: any caption template; text from the clip's own speech (Whisper) or a given script.
Watermark: text ("@RankVault-Daily") or a PNG.
"""
from __future__ import annotations

import shutil
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path

from . import captions as cap
from . import textclean
from . import transcribe
from .render import FPS, ff, filter_path, is_image, probe

W, H = 1080, 1920
LAYOUTS = ("full", "blurred", "blackbox", "split")
TITLE_STYLES = ("whitebox", "plain", "blackbox", "none")


@dataclass
class EditJob:
    src: Path
    out: Path
    layout: str = "blurred"
    title: str = ""
    title_style: str = "whitebox"
    title_seconds: float | None = None   # show the title only this long (None = whole clip)
    caption_style: str = "random"
    caption_source: str = "clip"     # clip (Whisper) | text | none
    caption_text: str = ""
    watermark: str = ""
    start: float = 0.0
    end: float | None = None
    split_with: Path | None = None   # bottom clip for the split layout
    clean_text: bool = False         # crop out burned-in text (off: cropping zooms the clip; Alex Dec 3)
    words: list[cap.Word] | None = None  # pre-computed caption words (relative to start)

    def __post_init__(self):
        self.src, self.out = Path(self.src), Path(self.out)
        if self.split_with:
            self.split_with = Path(self.split_with)


def _ts(sec: float) -> str:
    return f"{int(sec // 3600)}:{int(sec % 3600 // 60):02d}:{sec % 60:05.2f}"


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def _title_style(style: str) -> str:
    # BorderStyle 3 draws an opaque box in OutlineColour behind the text
    if style == "whitebox":
        return "Style: T,Inter ExtraBold,62,&H00000000,&H00000000,&H00FFFFFF,&H00FFFFFF,0,0,0,0,100,100,0,0,3,18,0,8,60,200,0,1"
    if style == "blackbox":
        return "Style: T,Inter ExtraBold,62,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,3,18,0,8,60,200,0,1"
    return "Style: T,Inter Display Black,70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,7,0,8,60,200,0,1"


def _video_box(layout: str) -> tuple[int, int]:
    """(top, height) of the main clip area."""
    if layout == "full":
        return 0, H
    if layout == "split":
        return 0, H // 2
    return 0, 0  # fitted layouts: computed from the clip


def build_ass(job: EditJob, duration: float, cap_y: int, title_y: int, words: list[cap.Word]) -> str:
    tmpl = cap.pick(job.caption_style, seed=str(job.src))
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{_title_style(job.title_style)}
{cap.style_line(tmpl)}
Style: Mark,Inter ExtraBold,34,&H40FFFFFF,&H40FFFFFF,&H80000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,1,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    if job.title and job.title_style != "none":
        lines = textwrap.wrap(job.title, width=22)[:3]
        t_end = min(duration, job.title_seconds) if job.title_seconds else duration
        ev.append(f"Dialogue: 1,{_ts(0)},{_ts(t_end)},T,,0,0,0,,{{\\fad(0,250)}}{{\\pos({cap.CAPTION_X},{title_y})}}"
                  + "\\N".join(_esc(l) for l in lines))
    if words:
        ev.extend(cap.events(words, tmpl, cap.CAPTION_X, cap_y, clip_end=duration))
    if job.watermark and not is_image(job.watermark):
        ev.append(f"Dialogue: 4,{_ts(0)},{_ts(duration)},Mark,,0,0,0,,{{\\pos({cap.MARK_POS[0]},{cap.MARK_POS[1]})}}{_esc(job.watermark)}")
    return head + "\n".join(ev) + "\n"


def edit(job: EditJob, log=print) -> Path:
    if job.layout not in LAYOUTS:
        raise ValueError(f"layout must be one of {LAYOUTS}")
    info = probe(job.src)
    end = job.end if job.end is not None else info["duration"]
    dur = max(min(end, info["duration"]) - job.start, 0.5)
    tmp = Path(tempfile.mkdtemp(prefix="rv_edit_"))
    try:
        # Caption words
        words = job.words or []
        if not words and job.caption_source == "clip" and info["has_audio"] and transcribe.available():
            try:
                words = transcribe.words_of(transcribe.transcribe(job.src, start=job.start, duration=dur))
            except Exception as e:
                log(f"(whisper failed: {e.__class__.__name__}; no captions)")
        elif not words and job.caption_source == "text" and job.caption_text:
            words = cap.estimate_words(job.caption_text, 0.2, dur - 0.4)

        # Crop away text burned into the source (another creator's captions) so ours stays clean
        ct, cb = textclean.text_crop(job.src, job.start, job.start + dur) if job.clean_text else (0.0, 0.0)
        if ct or cb:
            log(f"(trimming burned-in text: top {ct:.0%}, bottom {cb:.0%})")
        crop = textclean.crop_filter(ct, cb)

        # Geometry
        sw, sh = info["width"] or W, info["height"] or H
        sh = int(sh * (1 - ct - cb))
        if job.layout in ("blurred", "blackbox"):
            fit_h = min(int(W * sh / sw) // 2 * 2, H)
            top = (H - fit_h) // 2
            vid_area = (top, fit_h)
        else:
            vid_area = _video_box(job.layout)
        # Everything stays inside the TikTok/Shorts safe zone (see captions.SAFE_TOP)
        title_y = cap.SAFE_TOP
        cap_y = H // 2 if job.layout == "split" else cap.CAPTION_Y

        ass = tmp / "edit.ass"
        ass.write_text(build_ass(job, dur, cap_y, title_y, words))

        inputs = ["-ss", f"{job.start:.3f}", "-t", f"{dur:.3f}", "-i", str(job.src)]
        idx = 1
        if job.layout == "full":
            if abs(sw / max(sh, 1) - W / H) < 0.03:
                # Already 9:16: show the whole frame, no zoom
                v = f"[0:v]{crop}fps={FPS},scale={W}:{H},setsar=1[base];"
            else:
                # Never crop into the clip: fit it and fill the rest with a blurred copy
                v = (f"[0:v]{crop}fps={FPS},split[a][b];"
                     f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=30,"
                     f"eq=brightness=-0.18[bg];"
                     f"[b]scale={W}:{H}:force_original_aspect_ratio=decrease,setsar=1[fg];"
                     f"[bg][fg]overlay=(W-w)/2:(H-h)/2[base];")
        elif job.layout == "blurred":
            v = (f"[0:v]{crop}fps={FPS},split[a][b];"
                 f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},gblur=sigma=30,"
                 f"eq=brightness=-0.18[bg];"
                 f"[b]scale={W}:{vid_area[1]},setsar=1[fg];[bg][fg]overlay=0:{vid_area[0]}[base];")
        elif job.layout == "blackbox":
            v = (f"color=c=black:s={W}x{H}:r={FPS}:d={dur:.3f}[bg];"
                 f"[0:v]{crop}fps={FPS},scale={W}:{vid_area[1]},setsar=1[fg];"
                 f"[bg][fg]overlay=0:{vid_area[0]}:shortest=1[base];")
        else:  # split
            if not job.split_with:
                raise ValueError("split layout needs split_with (a bottom clip)")
            inputs += ["-stream_loop", "-1", "-t", f"{dur:.3f}", "-i", str(job.split_with)]
            v = (f"[0:v]{crop}fps={FPS},scale={W}:{H // 2}:force_original_aspect_ratio=increase,crop={W}:{H // 2},setsar=1[t];"
                 f"[1:v]fps={FPS},scale={W}:{H // 2}:force_original_aspect_ratio=increase,crop={W}:{H // 2},setsar=1[bt];"
                 f"[t][bt]vstack[base];")
            idx += 1
        if not info["has_audio"]:
            inputs += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
            a_src = f"[{idx}:a]"
            idx += 1
        else:
            a_src = "[0:a]"
        base = "[base]"
        if job.watermark and is_image(job.watermark):
            inputs += ["-loop", "1", "-t", f"{dur:.3f}", "-i", job.watermark]
            v += (f"[{idx}:v]scale=200:-1,format=rgba,colorchannelmixer=aa=0.8[wm];"
                  f"[base][wm]overlay=48:1390-h:shortest=1[base2];")
            base = "[base2]"
            idx += 1
        v += f"{base}subtitles=filename='{filter_path(ass)}',format=yuv420p[v]"
        a = f"{a_src}aresample=48000,aformat=channel_layouts=stereo,atrim=0:{dur:.3f}[a]"
        job.out.parent.mkdir(parents=True, exist_ok=True)
        ff([*inputs, "-filter_complex", f"{v};{a}", "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}",
            "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(job.out)])
        log(f"done: {job.out} ({dur:.1f}s, {job.layout})")
        return job.out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
