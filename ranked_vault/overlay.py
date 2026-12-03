"""Builds the on-screen graphics for one ranked segment as an ASS subtitle file.

Layout (1080x1920):
  - title bar at the top ("RANKING THE BEST DOG MOMENTS")
  - ranking list 1..5 under it; slots fill in as the countdown reaches them,
    the current one highlighted
  - clip in the middle/lower area (placed by ffmpeg, not here)
  - big "#3" pop at the start of each segment
  - word-group captions of the commentary
  - creator credit at the bottom
"""
from __future__ import annotations

from .spec import Clip, VideoSpec

W, H = 1080, 1920
FONT = "Inter"

# ASS colours are &HAABBGGRR
WHITE = "&H00FFFFFF"
BLACK = "&H00000000"
YELLOW = "&H0000D7FF"   # gold-ish
GREY = "&H00B0B0B0"

RANK_COLOURS = {1: "&H0000D7FF", 2: "&H00C0C0C0", 3: "&H003F7FCD"}  # gold, silver, bronze


def _t(sec: float) -> str:
    sec = max(sec, 0)
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


HEADER = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Title,{FONT},74,{BLACK},{BLACK},{WHITE},{WHITE},-1,0,0,0,100,100,0,0,3,18,0,8,40,40,110,1
Style: Rank,{FONT},60,{WHITE},{WHITE},{BLACK},&H80000000,-1,0,0,0,100,100,0,0,1,5,2,7,60,40,0,1
Style: Big,{FONT},300,{YELLOW},{YELLOW},{BLACK},&H80000000,-1,0,0,0,100,100,0,0,1,14,6,5,0,0,0,1
Style: Cap,{FONT},78,{WHITE},{WHITE},{BLACK},&H80000000,-1,0,0,0,100,100,0,0,1,7,3,2,60,60,560,1
Style: Credit,{FONT},40,{WHITE},{WHITE},{BLACK},&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,40,40,60,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

LIST_TOP = 330      # y of rank #1 row
ROW_H = 84


def caption_chunks(text: str, words_per_chunk: int = 3) -> list[str]:
    words = text.split()
    return [" ".join(words[i:i + words_per_chunk]) for i in range(0, len(words), words_per_chunk)]


def segment_ass(spec: VideoSpec, clip: Clip, duration: float,
                narration: str, narration_start: float, narration_dur: float | None) -> str:
    """ASS for one segment. Times are relative to the segment start."""
    end = _t(duration)
    ev: list[str] = []

    def add(layer, start, stop, style, text, extra=""):
        ev.append(f"Dialogue: {layer},{_t(start)},{stop if isinstance(stop, str) else _t(stop)},{style},,0,0,0,,{extra}{text}")

    # Title bar
    add(0, 0, end, "Title", _esc(spec.title.upper()))

    # Ranking list. Countdown goes 5 -> 1, so ranks >= current are revealed.
    n = len(spec.clips)
    by_rank = {c.rank: c for c in spec.clips}
    for r in range(1, n + 1):
        y = LIST_TOP + (r - 1) * ROW_H
        num_col = RANK_COLOURS.get(r, WHITE)
        if r > clip.rank:
            label = _esc(by_rank[r].label)
            add(1, 0, end, "Rank", f"{{\\c{num_col}}}{r}.{{\\c{GREY}}} {label}", f"{{\\pos(60,{y})}}")
        elif r == clip.rank:
            label = _esc(clip.label)
            # pop in after the big number, highlighted
            add(1, 0, 0.6, "Rank", f"{{\\c{num_col}}}{r}.", f"{{\\pos(60,{y})}}")
            add(1, 0.6, end, "Rank", f"{{\\c{num_col}}}{r}. {{\\c{YELLOW}}}{label}",
                f"{{\\pos(60,{y})\\fad(150,0)\\t(0,150,\\fscx115\\fscy115)\\t(150,300,\\fscx100\\fscy100)}}")
        else:
            add(1, 0, end, "Rank", f"{{\\c{num_col}}}{r}.", f"{{\\pos(60,{y})}}")

    # Big rank number pop
    add(3, 0, 0.9, "Big", f"#{clip.rank}",
        f"{{\\pos({W // 2},{H // 2 + 120})\\fscx40\\fscy40\\t(0,180,\\fscx110\\fscy110)\\t(180,300,\\fscx100\\fscy100)\\fad(0,250)}}")

    # Captions: spread word chunks over the narration (or the segment if no voice)
    chunks = caption_chunks(narration)
    if chunks:
        c_start = narration_start
        c_len = narration_dur if narration_dur else max(duration - c_start - 0.3, 1.0)
        weights = [len(c.split()) for c in chunks]
        total = sum(weights)
        t = c_start
        for chunk, w in zip(chunks, weights):
            d = c_len * w / total
            add(2, t, min(t + d, duration), "Cap", _esc(chunk.upper()),
                "{\\fad(60,0)\\t(0,90,\\fscx108\\fscy108)\\t(90,160,\\fscx100\\fscy100)}")
            t += d

    # Credit
    if clip.credit:
        add(1, 0, end, "Credit", _esc(f"via {clip.credit} on {spec.platform}"))

    return HEADER + "\n".join(ev) + "\n"
