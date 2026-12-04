"""Text graphics drawn with Pillow: titles with highlighted words, rank numbers, labels, captions.

Everything is drawn as transparent PNG layers at 1080x1920 and laid over the video by ffmpeg, so
the preview in the app and the final render are the same pixels. Colour emoji are drawn from
Google's Noto emoji images (Apache 2.0), fetched once and cached.
"""
from __future__ import annotations

import os
import re
import urllib.request
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    import emoji as _emoji
except ImportError:  # pragma: no cover
    _emoji = None

W, H = 1080, 1920
ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = ROOT / "assets" / "fonts"
CACHE = Path(os.environ.get("RV_STUDIO_CACHE", Path.home() / ".cache" / "rankvault-studio"))
EMOJI_URL = "https://cdn.jsdelivr.net/npm/emoji-datasource-google@15.1.2/img/google/64/{}.png"

FONTS = {
    "Montserrat Black": "Montserrat-Black.ttf",
    "Montserrat Black Italic": "Montserrat-BlackItalic.ttf",
    "Montserrat ExtraBold": "Montserrat-ExtraBold.ttf",
    "Montserrat ExtraBold Italic": "Montserrat-ExtraBoldItalic.ttf",
    "Archivo Black": "ArchivoBlack-Regular.ttf",
    "Rubik Bold": "Rubik-Bold.ttf",
    "Poppins ExtraBold": "Poppins-ExtraBold.ttf",
    "Bangers": "Bangers.ttf",
    "Anton": "Anton.ttf",
    "Inter SemiBold": "Inter-SemiBold.ttf",
    "Inter Bold": "Inter-Bold.ttf",
    "Tinos Bold": "Tinos-Bold.ttf",
}


@lru_cache(maxsize=128)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    f = FONTS.get(name, name)
    path = FONT_DIR / f
    if not path.exists():
        path = FONT_DIR / FONTS["Montserrat Black"]
    return ImageFont.truetype(str(path), size)


def hex_rgba(c: str, alpha: int = 255) -> tuple[int, int, int, int]:
    c = c.lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) == 8:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4, 6))  # type: ignore[return-value]
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


# --------------------------------------------------------------------------- emoji

_EMOJI_RE = re.compile("(?:[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\u231A-\u23FF]"
                       "[\uFE0F\U0001F3FB-\U0001F3FF]*(?:\u200D[\U0001F300-\U0001FAFF\u2600-\u27BF][\uFE0F]*)*)")

def _split_emoji(text: str) -> list[tuple[str, bool]]:
    """[(chunk, is_emoji)]"""
    if not _emoji:
        # fallback without the emoji package: common emoji blocks (+ variation selectors / ZWJ joins)
        out, pos = [], 0
        for m in _EMOJI_RE.finditer(text):
            if m.start() > pos:
                out.append((text[pos:m.start()], False))
            out.append((m.group(0), True))
            pos = m.end()
        if pos < len(text):
            out.append((text[pos:], False))
        return out or [(text, False)]
    out, pos = [], 0
    for e in _emoji.emoji_list(text):
        if e["match_start"] > pos:
            out.append((text[pos:e["match_start"]], False))
        out.append((e["emoji"], True))
        pos = e["match_end"]
    if pos < len(text):
        out.append((text[pos:], False))
    return out


@lru_cache(maxsize=256)
def emoji_image(ch: str) -> Image.Image | None:
    codes = [f"{ord(c):x}" for c in ch]
    names = ["-".join(codes), "-".join(c for c in codes if c != "fe0f")]
    d = CACHE / "emoji"
    d.mkdir(parents=True, exist_ok=True)
    for n in dict.fromkeys(names):
        p = d / f"{n}.png"
        if not p.exists():
            try:
                with urllib.request.urlopen(EMOJI_URL.format(n), timeout=10) as r:
                    p.write_bytes(r.read())
            except Exception:
                continue
        try:
            return Image.open(p).convert("RGBA")
        except Exception:
            continue
    return None


# --------------------------------------------------------------------------- rich text

@dataclass
class TextStyle:
    font: str = "Montserrat Black"
    size: int = 80
    color: str = "#FFFFFF"
    highlight: str = "#FFD21F"          # colour for *marked* words
    highlight2: str = ""                # second marked colour for **double** marks
    stroke: int = 0
    stroke_color: str = "#000000"
    shadow: int = 0                     # drop shadow blur radius (0 = none)
    shadow_offset: tuple[int, int] = (0, 4)
    shadow_alpha: int = 200
    gradient: tuple[str, str] | None = None   # top -> bottom fill
    box: str = ""                       # background box colour ("" = none), TikTok-style caption
    box_pad: tuple[int, int] = (22, 12)
    box_radius: int = 16
    line_gap: float = 1.08
    align: str = "center"
    letter: int = 0


Run = tuple[str, str]   # (text, colour)


def parse_marks(text: str, st: TextStyle) -> list[Run]:
    """'Ranking Funniest *Dog* Videos' -> runs with the marked word in the highlight colour.
    '**word**' uses highlight2 when set."""
    runs: list[Run] = []
    for m in re.finditer(r"\*\*(.+?)\*\*|\*(.+?)\*|([^*]+)", text):
        if m.group(1):
            runs.append((m.group(1), st.highlight2 or st.highlight))
        elif m.group(2):
            runs.append((m.group(2), st.highlight))
        elif m.group(3):
            runs.append((m.group(3), st.color))
    return runs


def _wrap(runs: list[Run], st: TextStyle, max_w: int) -> list[list[Run]]:
    """Word-wrap runs into lines no wider than max_w. A literal '\\n' or '|' forces a break."""
    words: list[tuple[str, str] | None] = []
    for txt, col in runs:
        for part in re.split(r"(\n|\|)", txt):
            if part in ("\n", "|"):
                words.append(None)
                continue
            if part[:1].isspace() and words and words[-1] is not None and not words[-1][0].endswith(" "):
                words[-1] = (words[-1][0] + " ", words[-1][1])
            for w in re.findall(r"\S+\s*", part):
                words.append((w, col))
    lines: list[list[Run]] = [[]]
    for w in words:
        if w is None:
            lines.append([])
            continue
        trial = lines[-1] + [w]
        if lines[-1] and _runs_width(trial, st) > max_w:
            lines.append([w])
        else:
            lines[-1] = trial
    lines = [l for l in lines if l]
    if len(lines) == 2 and None not in words:
        flat = lines[0] + lines[1]
        best = min(range(1, len(flat)), key=lambda k: max(_runs_width(flat[:k], st), _runs_width(flat[k:], st)))
        if _runs_width(flat[:best], st) <= max_w and _runs_width(flat[best:], st) <= max_w:
            lines = [flat[:best], flat[best:]]
    return lines


def _chunk_width(txt: str, st: TextStyle) -> int:
    f = font(st.font, st.size)
    w = 0
    for chunk, is_e in _split_emoji(txt):
        if is_e:
            w += int(st.size * 1.1)
        else:
            w += int(f.getlength(chunk)) + st.letter * len(chunk)
    return w


def _runs_width(runs: list[Run], st: TextStyle) -> int:
    text_w = sum(_chunk_width(t, st) for t, _ in runs)
    # trailing space of the last word doesn't count
    if runs and runs[-1][0].endswith(" "):
        text_w -= int(font(st.font, st.size).getlength(" "))
    return text_w


def render_text(text: str, st: TextStyle, max_w: int = 960) -> Image.Image:
    """Draw (possibly multi-line, multi-colour, emoji) text; returns a tight RGBA image."""
    runs = parse_marks(text, st)
    lines = _wrap(runs, st, max_w)
    f = font(st.font, st.size)
    asc, desc = f.getmetrics()
    line_h = int((asc + desc) * st.line_gap)
    pad = st.stroke + st.shadow * 2 + max(abs(st.shadow_offset[0]), abs(st.shadow_offset[1])) + 4
    bpx, bpy = st.box_pad if st.box else (0, 0)
    widths = [_runs_width(l, st) for l in lines]
    tw = max(widths) if widths else 1
    th = line_h * len(lines)
    img_w, img_h = tw + 2 * (pad + bpx), th + 2 * (pad + bpy)
    fill_layer = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    mask_layer = Image.new("L", (img_w, img_h), 0)        # glyph coverage incl. stroke (for shadow)
    box_layer = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(fill_layer)
    dm = ImageDraw.Draw(mask_layer)
    db = ImageDraw.Draw(box_layer)
    emojis: list[tuple[Image.Image, int, int]] = []
    for li, (line, lw) in enumerate(zip(lines, widths)):
        if st.align == "left":
            x = pad + bpx
        elif st.align == "right":
            x = img_w - pad - bpx - lw
        else:
            x = (img_w - lw) // 2
        y = pad + bpy + li * line_h
        if st.box:
            db.rounded_rectangle([x - bpx, y - bpy + 2, x + lw + bpx, y + line_h + bpy - 2],
                                 radius=st.box_radius, fill=hex_rgba(st.box))
        for txt, col in line:
            if txt is lines[-1][-1][0] and li == len(lines) - 1:
                txt = txt.rstrip()
            for chunk, is_e in _split_emoji(txt):
                if is_e:
                    e = emoji_image(chunk)
                    es = int(st.size * 1.0)
                    if e is not None:
                        emojis.append((e.resize((es, es), Image.LANCZOS), x + int(st.size * 0.05),
                                       y + (asc - es) // 2 + int(st.size * 0.1)))
                    x += int(st.size * 1.1)
                    continue
                kw = dict(font=f, stroke_width=st.stroke, stroke_fill=hex_rgba(st.stroke_color)) if st.stroke else dict(font=f)
                d.text((x, y), chunk, fill=hex_rgba(col), **kw)
                dm.text((x, y), chunk, fill=255, font=f, stroke_width=st.stroke)
                x += int(f.getlength(chunk)) + st.letter * len(chunk)
    if st.gradient:
        top, bot = hex_rgba(st.gradient[0]), hex_rgba(st.gradient[1])
        grad = Image.new("RGBA", (1, img_h))
        y0, y1 = pad + bpy, pad + bpy + th
        for yy in range(img_h):
            t = min(max((yy - y0) / max(y1 - y0, 1), 0), 1)
            grad.putpixel((0, yy), tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(4)))
        grad = grad.resize((img_w, img_h))
        # glyph interior only (not the stroke): draw glyphs without stroke as mask
        inner = Image.new("L", (img_w, img_h), 0)
        di = ImageDraw.Draw(inner)
        for li, (line, lw) in enumerate(zip(lines, widths)):
            x = (img_w - lw) // 2 if st.align == "center" else pad + bpx
            y = pad + bpy + li * line_h
            for txt, _ in line:
                di.text((x, y), txt.rstrip() if li == len(lines) - 1 else txt, fill=255, font=f)
                x += int(f.getlength(txt))
        fill_layer.paste(grad, (0, 0), inner)
    out = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    if st.shadow:
        sh = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
        sh.putalpha(mask_layer.point(lambda v: v * st.shadow_alpha // 255))
        sh = sh.filter(ImageFilter.GaussianBlur(st.shadow))
        out.alpha_composite(sh, (st.shadow_offset[0], st.shadow_offset[1]))
    out.alpha_composite(box_layer)
    out.alpha_composite(fill_layer)
    for e, ex, ey in emojis:
        out.alpha_composite(e, (ex, ey))
    return out


def place(canvas: Image.Image, layer: Image.Image, cx: int, cy: int, anchor: str = "center") -> tuple[int, int]:
    """Paste `layer` on canvas. anchor: 'center' (cx, cy is the middle) or 'left' (cx is the left edge,
    cy the vertical middle). Returns the top-left used."""
    if anchor == "left":
        x, y = cx, cy - layer.height // 2
    else:
        x, y = cx - layer.width // 2, cy - layer.height // 2
    canvas.alpha_composite(layer, (max(x, -layer.width), max(y, -layer.height)))
    return x, y


def blank(w: int = W, h: int = H) -> Image.Image:
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))
