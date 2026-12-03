"""Caption templates with per-word highlighting, rendered as ASS events.

Words come with timings, either from Whisper (real speech timing) or estimated from the text.
Each template is our own design. Pick one by name, or "random" to rotate styles between uploads
(variety helps avoid the "template" look YouTube's inauthentic-content policy targets).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

# ASS colours are &HAABBGGRR
WHITE = "&H00FFFFFF"
BLACK = "&H00000000"
YELLOW = "&H0000E5FF"
LIME = "&H0000FF9A"
CYAN = "&H00FFE000"
PINK = "&H00B469FF"
RED = "&H003030E8"
NAVY = "&H00502010"


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class Template:
    name: str
    font: str
    size: int
    colour: str           # normal word colour
    outline: str          # outline / box colour
    outline_w: int
    highlight: str | None  # colour of the word being spoken (None = no per-word highlight)
    boxed: bool = False    # opaque box behind the whole line
    upper: bool = True
    pop: bool = True       # small scale pop on each new chunk
    words_per_chunk: int = 3


TEMPLATES: dict[str, Template] = {
    "bold_white": Template("bold_white", "Inter Display Black", 84, WHITE, BLACK, 8, None),
    "yellow_pop": Template("yellow_pop", "Inter Display Black", 88, YELLOW, BLACK, 9, None),
    "highlight_lime": Template("highlight_lime", "Inter Display Black", 84, WHITE, BLACK, 8, LIME),
    "highlight_yellow": Template("highlight_yellow", "Inter Display Black", 84, WHITE, BLACK, 8, YELLOW),
    "boxed": Template("boxed", "Inter ExtraBold", 70, WHITE, "&H20000000", 14, YELLOW, boxed=True,
                      upper=False, pop=False, words_per_chunk=4),
    "pink_italic": Template("pink_italic", "Inter Display Black", 84, PINK, BLACK, 7, WHITE),
    "one_word": Template("one_word", "Inter Display Black", 120, WHITE, BLACK, 10, None,
                         words_per_chunk=1),
}


def pick(name: str, seed: str = "") -> Template:
    if name in ("random", "", None):
        return TEMPLATES[random.Random(seed).choice(sorted(TEMPLATES))]
    if name not in TEMPLATES:
        raise ValueError(f"Unknown caption style {name!r}. Options: random, " + ", ".join(sorted(TEMPLATES)))
    return TEMPLATES[name]


def estimate_words(text: str, start: float, duration: float) -> list[Word]:
    """Spread words over [start, start+duration], weighted by length (used when there's no Whisper)."""
    toks = text.split()
    if not toks:
        return []
    weights = [len(t) + 2 for t in toks]
    total = sum(weights)
    out, t = [], start
    for tok, w in zip(toks, weights):
        d = duration * w / total
        out.append(Word(tok, t, t + d))
        t += d
    return out


# TikTok / Shorts safe zone on a 1080x1920 frame: the apps draw their own UI over the top ~15%
# (status bar, search), the bottom ~25% (username, caption, music) and the right ~15% (buttons).
SAFE_TOP = 300            # first y for text (title top edge / title centre band)
CAPTION_Y = 1230          # caption centre, ~64% down
CAPTION_X = 470           # caption centre, shifted left of the right-side buttons
MARK_POS = (48, 1390)     # watermark / credit bottom-left anchor, ~72% down
SAFE_MARGIN_L, SAFE_MARGIN_R = 60, 200


def style_line(t: Template, name: str = "Cap") -> str:
    border_style = 3 if t.boxed else 1
    back = t.outline if t.boxed else "&H00000000"
    return (f"Style: {name},{t.font},{t.size},{t.colour},{t.colour},{t.outline},{back},0,0,0,0,"
            f"100,100,1,0,{border_style},{t.outline_w},0,5,{SAFE_MARGIN_L},{SAFE_MARGIN_R},0,1")


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")")


def _ts(sec: float) -> str:
    sec = max(sec, 0)
    return f"{int(sec // 3600)}:{int(sec % 3600 // 60):02d}:{sec % 60:05.2f}"


def events(words: list[Word], t: Template, x: int, y: int, clip_end: float | None = None,
           style: str = "Cap", layer: int = 3) -> list[str]:
    """Dialogue lines: words grouped into chunks; with a highlight colour, one event per word."""
    out: list[str] = []
    n = t.words_per_chunk
    chunks = [words[i:i + n] for i in range(0, len(words), n)]
    for ci, chunk in enumerate(chunks):
        c_start = chunk[0].start
        # hold the chunk until the next one starts (no flicker between chunks)
        c_end = chunks[ci + 1][0].start if ci + 1 < len(chunks) else chunk[-1].end + 0.25
        if clip_end is not None:
            c_end = min(c_end, clip_end)
        if c_end <= c_start:
            continue
        texts = [(w.text.upper() if t.upper else w.text) for w in chunk]
        pos = f"\\pos({x},{y})"
        if t.highlight is None:
            pop = "\\fscx85\\fscy85\\t(0,90,\\fscx106\\fscy106)\\t(90,160,\\fscx100\\fscy100)" if t.pop else ""
            out.append(f"Dialogue: {layer},{_ts(c_start)},{_ts(c_end)},{style},,0,0,0,,"
                       f"{{{pos}{pop}}}{_esc(' '.join(texts))}")
            continue
        for wi, w in enumerate(chunk):
            w_start = c_start if wi == 0 else w.start
            w_end = chunk[wi + 1].start if wi + 1 < len(chunk) else c_end
            if w_end <= w_start:
                continue
            parts = []
            for j, txt in enumerate(texts):
                if j == wi:
                    parts.append(f"{{\\c{t.highlight}\\fscx110\\fscy110}}{_esc(txt)}{{\\c{t.colour}\\fscx100\\fscy100}}")
                else:
                    parts.append(_esc(txt))
            pop = "\\fscx90\\fscy90\\t(0,80,\\fscx100\\fscy100)" if (t.pop and wi == 0) else ""
            out.append(f"Dialogue: {layer},{_ts(w_start)},{_ts(w_end)},{style},,0,0,0,,"
                       f"{{{pos}{pop}}}" + " ".join(parts))
    return out
