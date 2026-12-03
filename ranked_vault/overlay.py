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

from .spec import Clip, VideoSpec

W, H = 1080, 1920
TITLE_FONT = "Inter Display Black"
NUM_FONT = "Inter Display Black"
LABEL_FONT = "Inter ExtraBold"
CAP_FONT = "Inter Display Black"

# ASS colours are &HAABBGGRR
WHITE = "&H00FFFFFF"
BLACK = "&H00000000"
GOLD = "&H0021C2FF"     # #FFC221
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


def header(spec: VideoSpec) -> str:
    L = layout(spec)
    title_size = 84 if len(spec.title) <= 30 else 70
    num_size = 104
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,{TITLE_FONT},{title_size},{WHITE},{WHITE},{BLACK},&H00000000,0,0,0,0,100,100,1,0,1,{spec.title_stroke},0,5,40,40,0,1
Style: Num,{NUM_FONT},{num_size},{WHITE},{WHITE},{BLACK},&H00000000,0,0,0,0,100,100,0,0,1,9,0,4,0,0,0,1
Style: Label,{LABEL_FONT},62,{WHITE},{WHITE},{BLACK},&H00000000,0,0,0,0,100,100,0,0,1,7,0,4,0,0,0,1
Style: Cap,{CAP_FONT},84,{WHITE},{WHITE},{BLACK},&H00000000,0,0,0,0,100,100,1,0,1,8,0,5,60,60,0,1
Style: Credit,{LABEL_FONT},34,{WHITE},{WHITE},{BLACK},&H00000000,0,0,0,0,100,100,0,0,1,3,0,2,40,40,{max((H - L['video_top'] - L['video_h']) // 2 - 20, 12)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def caption_chunks(text: str, words_per_chunk: int = 3) -> list[str]:
    words = text.split()
    return [" ".join(words[i:i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]


def segment_ass(spec: VideoSpec, clip: Clip, played_before: set[int], duration: float,
                narration: str, narration_start: float, narration_dur: float | None) -> str:
    """ASS for one segment. Times are relative to the segment start.

    played_before: ranks of clips already shown earlier in the video (their labels stay revealed).
    """
    L = layout(spec)
    end = _t(duration)
    ev: list[str] = []

    def add(layer, start, stop, style, text):
        stop_s = stop if isinstance(stop, str) else _t(stop)
        ev.append(f"Dialogue: {layer},{_t(start)},{stop_s},{style},,0,0,0,,{text}")

    # Title, centred in the band above the clip
    lines = textwrap.wrap(spec.title.upper(), width=22 if len(spec.title) > 22 else 30)[:2]
    add(0, 0, end, "Title", f"{{\\pos({W // 2},{L['title_band'] // 2})}}" + "\\N".join(_esc(l) for l in lines))

    # Number column over the clip
    n = len(spec.clips)
    by_rank = {c.rank: c for c in spec.clips}
    x0 = 44
    y0 = L["video_top"] + 90
    row = 132 if n <= 5 else max(84, 660 // n)
    for r in range(1, n + 1):
        y = y0 + (r - 1) * row
        col = GOLD if r == 1 else WHITE
        add(2, 0, end, "Num", f"{{\\pos({x0},{y})\\c{col}}}{r}.")
        lx = x0 + (150 if r < 10 else 200)
        label = _esc(by_rank[r].label)
        if not label:
            continue
        if r in played_before:
            add(2, 0, end, "Label", f"{{\\pos({lx},{y})}}{label}")
        elif r == clip.rank:
            # fadeInRight: slide in from the right while fading in
            add(2, 0.15, end, "Label",
                f"{{\\move({lx + 120},{y},{lx},{y},0,350)\\fad(350,0)}}{label}")

    # Captions of the commentary, lower third of the clip
    chunks = caption_chunks(narration)
    if chunks and spec.captions:
        cap_y = L["video_top"] + int(L["video_h"] * 0.72)
        c_len = narration_dur if narration_dur else max(duration - narration_start - 0.3, 1.0)
        weights = [len(c.split()) for c in chunks]
        total = sum(weights)
        t = narration_start
        for chunk, w in zip(chunks, weights):
            d = c_len * w / total
            add(3, t, min(t + d, duration), "Cap",
                f"{{\\pos({W // 2},{cap_y})\\fscx85\\fscy85\\t(0,90,\\fscx105\\fscy105)\\t(90,160,\\fscx100\\fscy100)}}"
                + _esc(chunk.upper()))
            t += d

    if clip.credit:
        add(1, 0, end, "Credit", _esc(f"{clip.credit} on {spec.platform}"))

    return header(spec) + "\n".join(ev) + "\n"
