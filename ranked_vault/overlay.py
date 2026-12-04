"""On-screen graphics for one ranked segment, as an ASS subtitle file.

Minimal "ranking" layout (1080x1920):
  - solid background, big white title at the top
  - clip full-width in the middle (video_height % of the frame)
  - number column "1. 2. 3. ..." over the clip, top-left; #1 gold, others white with black outline
  - each clip's label slides in next to its number when that clip plays and stays revealed
  - word-group captions of the commentary
  - small creator credit at the bottom
"""
from __future__ import annotations

import textwrap

from . import captions as cap
from .spec import Clip, VideoSpec

W, H = 1080, 1920
TITLE_FONT = "Archivo Black"   # Viblo default (OFL, assets/fonts)
NUM_FONT = "Archivo Black"
LABEL_FONT = "Rubik"           # Viblo default label font
CAP_FONT = "Inter Display Black"

# ASS colours are &HAABBGGRR
WHITE = "&H00FFFFFF"
BLACK = "&H00000000"
GOLD = "&H0000CCFF"     # #FFCC00, Viblo #1
SILVER = "&H00E0E0E0"   # Viblo #2+
YELLOW = "&H0000E5FF"


def layout(spec: VideoSpec) -> dict:
    vh = int(H * spec.video_height / 100) // 2 * 2
    top = (H - vh) // 2
    return {"video_top": top, "video_h": vh, "title_band": top}


def _t(sec: float) -> str:
    sec = max(sec, 0)
    return f"{int(sec // 3600)}:{int(sec % 3600 // 60):02d}:{sec % 60:05.2f}"


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def header(spec: VideoSpec, tmpl: cap.Template | None = None) -> str:
    L = layout(spec)
    title_size = 84 if len(spec.title) <= 24 else 66
    num_size = 140
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,{TITLE_FONT},{title_size},{WHITE},{WHITE},{BLACK},&H00000000,0,0,0,0,100,100,0,0,1,{min(spec.title_stroke, 3)},0,5,40,40,0,1
Style: Num,{NUM_FONT},{num_size},{WHITE},{WHITE},{BLACK},{BLACK},0,0,0,0,100,100,0,0,1,9,4,4,0,0,0,1
Style: Label,{LABEL_FONT},72,{WHITE},{WHITE},{BLACK},&H00000000,-1,0,0,0,100,100,0,0,1,3,0,4,0,0,0,1
{cap.style_line(tmpl or cap.TEMPLATES["bold_white"])}
Style: Mark,{LABEL_FONT},32,&H40FFFFFF,&H40FFFFFF,&H80000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,1,0,0,0,1
Style: Credit,{LABEL_FONT},34,{WHITE},{WHITE},{BLACK},&H00000000,0,0,0,0,100,100,0,0,1,3,0,1,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def segment_ass(spec: VideoSpec, clip: Clip, played_before: set[int], duration: float,
                words: list[cap.Word], tmpl: cap.Template) -> str:
    """ASS for one segment. Times are relative to the segment start.

    played_before: ranks of clips already shown earlier in the video (their labels stay revealed).
    words: caption words with timings relative to the segment start.
    """
    L = layout(spec)
    end = _t(duration)
    ev: list[str] = []

    def add(layer, start, stop, style, text):
        stop_s = stop if isinstance(stop, str) else _t(stop)
        ev.append(f"Dialogue: {layer},{_t(start)},{stop_s},{style},,0,0,0,,{text}")

    # Title, centred in the band above the clip
    # Viblo layout: title centred in the solid band above the clip, sentence case
    lines = textwrap.wrap(spec.title, width=24 if len(spec.title) <= 48 else 30)[:2]
    add(0, 0, end, "Title", f"{{\\pos({W // 2},{int(L['video_top'] * 0.40)})}}" + "\\N".join(_esc(l) for l in lines))

    # Number column over the clip
    n = len(spec.clips)
    by_rank = {c.rank: c for c in spec.clips}
    x0 = 50                          # Viblo: column hugs the left edge of the clip
    y0 = L["video_top"] + 183
    row = 155 if n <= 5 else max(90, 775 // n)
    for r in range(1, n + 1):
        y = y0 + (r - 1) * row
        col = GOLD if r == 1 else SILVER
        add(2, 0, end, "Num", f"{{\\pos({x0},{y})\\c{col}}}{r}.")
        lx = x0 + (172 if r < 10 else 250)
        label = _esc(by_rank[r].label)
        if not label:
            continue
        if r in played_before:
            add(2, 0, end, "Label", f"{{\\pos({lx},{y})}}{label}")
        elif r == clip.rank:
            # fadeInRight: slide in from the right while fading in
            add(2, 0.15, end, "Label",
                f"{{\\move({lx + 120},{y},{lx},{y},0,350)\\fad(350,0)}}{label}")

    # Captions, lower part of the clip
    if words and spec.captions:
        ev.extend(cap.events(words, tmpl, cap.CAPTION_X, cap.CAPTION_Y, clip_end=duration))

    if spec.watermark and not spec.watermark.lower().endswith((".png", ".jpg", ".jpeg")):
        add(4, 0, end, "Mark", f"{{\\pos({cap.MARK_POS[0]},{cap.MARK_POS[1] + 44})}}" + _esc(spec.watermark))

    if clip.credit and spec.extra.get("credit_on_screen", False):  # Viblo shows none; credit goes in the description
        add(1, 0, end, "Credit", f"{{\\pos({cap.MARK_POS[0]},{cap.MARK_POS[1]})}}" + _esc(f"{clip.credit} on {spec.platform}"))

    return header(spec, tmpl) + "\n".join(ev) + "\n"
