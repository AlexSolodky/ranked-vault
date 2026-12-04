"""Studio projects: one JSON file per video, shared by the app UI, the CLI and the scheduled runs.

{
  "name": "Funniest dog moments",
  "template": "ranking",                 # ranking | compilation
  "preset": "blur",                      # look preset, see PRESETS (ranking) / COMP_PRESETS
  "title": "Ranking Funniest *Dog* Videos",   # *word* = highlight colour, | = line break
  "style": {...},                        # optional overrides of the preset (any key in PRESETS)
  "order": "countdown",                  # ranking: countdown | countup | list (play in clip order)
  "watermark": "@RankVault-Daily",
  "max_seconds": 58,                    # Shorts over 60s with claimed clips get blocked; null = no cap (long-form)
  "clips": [
    {"file": "library/clips/x.mp4", "url": "https://www.tiktok.com/...", "start": 0, "end": 6.5,
     "rank": 1, "label": "Get tf outta here 😜", "caption": "", "volume": 1.0,
     "crop": null, "focus": 0.45, "credit": "@creator"}
  ]
}
"""
from __future__ import annotations

import copy
import json
import re
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path

# Looks measured from real viral ranking videos (Dec 4, 2026) and Viblo's own render.
# Units are pixels on the 1080x1920 frame.
PRESETS: dict[str, dict] = {
    # @d1_clipper, 19.3M views: blurred copy fills the frame, clip full width in the middle,
    # italic title with one yellow word, gold/silver/bronze numbers, small labels.
    "blur": {
        "layout": "blur", "box_top": 270, "box_height": 1380, "background": "#000000",
        "title_font": "Montserrat Black Italic", "title_size": 80, "title_color": "#FFFFFF",
        "highlight": "#FFD21F", "highlight2": "#4FC3F7", "title_stroke": 3, "title_shadow": 8, "title_y": 200,
        "num_font": "Montserrat Black Italic", "num_colors": "medal", "num_stroke": 5, "num_dot": True,
        "col_x": 62, "col_top": 440, "col_bottom": 1470, "num_size": 0,
        "label_font": "Montserrat ExtraBold", "label_size": 34, "label_color": "#FFFFFF",
        "label_stroke": 2, "label_gap": 14,
        "caption_font": "Inter SemiBold", "caption_size": 46, "caption_style": "box", "caption_y": 1300,
        "watermark_y": 1600,
    },
    # @tierrank1, 3.1M views (also Viblo's default structure): black band with the title,
    # clip full width below, red/orange/yellow/grey/white numbers, mid-size labels.
    "band": {
        "layout": "band", "box_top": 236, "box_height": 1444, "background": "#000000",
        "title_font": "Montserrat ExtraBold", "title_size": 64, "title_color": "#FFFFFF",
        "highlight": "#2ED3F2", "highlight2": "#FFD21F", "title_stroke": 0, "title_shadow": 0, "title_y": 118,
        "num_font": "Archivo Black", "num_colors": "heat", "num_stroke": 6, "num_dot": True,
        "col_x": 50, "col_top": 420, "col_bottom": 1100, "num_size": 0,
        "label_font": "Rubik Bold", "label_size": 46, "label_color": "#FFFFFF",
        "label_stroke": 0, "label_gap": 22,
        "caption_font": "Inter SemiBold", "caption_size": 46, "caption_style": "box", "caption_y": 1380,
        "watermark_y": 1640,
    },
    # @xiroranks, 2.3M views: the clip plays full screen, title over the top, two highlight colours.
    "full": {
        "layout": "full", "box_top": 0, "box_height": 1920, "background": "#000000",
        "title_font": "Montserrat Black", "title_size": 70, "title_color": "#FFFFFF",
        "highlight": "#FFE11F", "highlight2": "#3D8BFF", "title_stroke": 5, "title_shadow": 6, "title_y": 290,
        "num_font": "Montserrat Black", "num_colors": "gold_white", "num_stroke": 5, "num_dot": False,
        "col_x": 52, "col_top": 520, "col_bottom": 1140, "num_size": 0,
        "label_font": "Montserrat ExtraBold", "label_size": 32, "label_color": "#FFFFFF",
        "label_stroke": 2, "label_gap": 12,
        "caption_font": "Montserrat Black", "caption_size": 58, "caption_style": "bold", "caption_y": 1250,
        "watermark_y": 1600,
    },
    # @caintrent, 53M views: black band like Viblo, clip at 75% height, small two-tone title
    # (white "Ranking" + coral topic), gold/silver/bronze italic numbers, mid-size labels.
    "cain": {
        "layout": "band", "box_top": 240, "box_height": 1440, "background": "#000000",
        "title_font": "Rubik Bold", "title_size": 62, "title_color": "#FFFFFF",
        "highlight": "#FF5A4E", "highlight2": "#FFD21F", "title_stroke": 4, "title_shadow": 0, "title_y": 300,
        "num_font": "Montserrat Black Italic", "num_colors": "medal", "num_stroke": 5, "num_dot": True,
        "col_x": 70, "col_top": 500, "col_bottom": 1540, "num_size": 0,
        "label_font": "Rubik Bold", "label_size": 44, "label_color": "#FFFFFF",
        "label_stroke": 3, "label_gap": 16,
        "caption_font": "Inter SemiBold", "caption_size": 46, "caption_style": "box", "caption_y": 1380,
        "watermark_y": 1640,
    },
    # @ranking_king01, 18.7M views: landscape clip in the lower part; blurred top holds the title and
    # the numbers. Best for 16:9 / 4:5 sources (streams, interviews, sports).
    "stack": {
        "layout": "blur", "box_top": 735, "box_height": 1185, "background": "#000000", "valign": "top",
        "title_font": "Anton", "title_size": 76, "title_color": "#FFFFFF",
        "highlight": "#FFC21A", "highlight2": "#FF7A1A", "title_stroke": 5, "title_shadow": 4, "title_y": 110,
        "num_font": "Archivo Black", "num_colors": "white", "num_stroke": 5, "num_dot": True,
        "col_x": 46, "col_top": 230, "col_bottom": 670, "num_size": 54,
        "label_font": "Anton", "label_size": 52, "label_color": "#FFE14D",
        "label_stroke": 4, "label_gap": 22,
        "caption_font": "Inter SemiBold", "caption_size": 46, "caption_style": "box", "caption_y": 1450,
        "watermark_y": 1640,
    },
    # @joclip5, 42M views: clip full screen, big red sticker title only for the first 3s,
    # then just a small "Rank #N" tag on the left. No number column.
    "sticker": {
        "layout": "full", "box_top": 0, "box_height": 1920, "background": "#000000",
        "title_font": "Montserrat Black Italic", "title_size": 84, "title_color": "#FFFFFF",
        "title_box": "#E8131B", "highlight": "#FFE11F", "highlight2": "#FFFFFF", "title_stroke": 5,
        "title_shadow": 0, "title_y": 300, "title_seconds": 3.0, "column": False, "rank_tag": True,
        "num_font": "Montserrat Black Italic", "num_colors": "white", "num_stroke": 4, "num_dot": True,
        "col_x": 52, "col_top": 520, "col_bottom": 1140, "num_size": 0,
        "label_font": "Montserrat ExtraBold", "label_size": 32, "label_color": "#FFFFFF",
        "label_stroke": 2, "label_gap": 12, "tag_y": 1120,
        "caption_font": "Montserrat Black", "caption_size": 58, "caption_style": "bold", "caption_y": 1250,
        "watermark_y": 1600,
    },
    # Viblo "Video Ranking" defaults (matched to a real Viblo render): grey band, clip at 80% height.
    "viblo": {
        "layout": "band", "box_top": 192, "box_height": 1536, "background": "#2B2A2A",
        "title_font": "Archivo Black", "title_size": 64, "title_color": "#FFFFFF",
        "highlight": "#FFCC00", "highlight2": "#4FC3F7", "title_stroke": 0, "title_shadow": 0, "title_y": 96,
        "num_font": "Archivo Black", "num_colors": "viblo", "num_stroke": 7, "num_dot": True,
        "col_x": 50, "col_top": 470, "col_bottom": 1090, "num_size": 0,
        "label_font": "Rubik Bold", "label_size": 44, "label_color": "#FFFFFF",
        "label_stroke": 3, "label_gap": 22,
        "caption_font": "Inter SemiBold", "caption_size": 46, "caption_style": "box", "caption_y": 1380,
        "watermark_y": 1640,
    },
}

# Compilations (Daily Dose of Dogs): the clip plays full screen like the top compilation accounts.
COMP_PRESETS: dict[str, dict] = {
    "native": {   # TikTok's own text look: white box, black text
        "layout": "full", "background": "#000000",
        "title_font": "Inter Bold", "title_size": 52, "title_color": "#000000", "title_box": "#FFFFFF",
        "highlight": "#E0245E", "highlight2": "#1D9BF0", "title_stroke": 0, "title_shadow": 0, "title_y": 360,
        "title_seconds": 2.5,
        "caption_font": "Inter SemiBold", "caption_size": 46, "caption_style": "box", "caption_y": 1250,
        "watermark_y": 1600,
    },
    "bold": {     # big white text with a black outline
        "layout": "full", "background": "#000000",
        "title_font": "Montserrat Black", "title_size": 74, "title_color": "#FFFFFF", "title_box": "",
        "highlight": "#FFE11F", "highlight2": "#3D8BFF", "title_stroke": 6, "title_shadow": 6, "title_y": 360,
        "title_seconds": 2.5,
        "caption_font": "Montserrat ExtraBold", "caption_size": 52, "caption_style": "bold", "caption_y": 1250,
        "watermark_y": 1600,
    },
}

# Long-form YouTube (1920x1080): the clip fills the frame height; vertical clips sit over a blurred fill.
LANDSCAPE = {
    "layout": "blur", "box_top": 0, "box_height": 1080, "valign": "center",
    "title_y": 90, "title_size": 60, "col_x": 60, "col_top": 230, "col_bottom": 880, "num_size": 0,
    "label_size": 40, "caption_y": 930, "caption_size": 48, "watermark_y": 1040, "card_size": 84,
}

NUM_COLORS = {
    # (top, bottom) gradient per rank; the last entry repeats for lower ranks
    "medal": [("#FFE66B", "#F0A400"), ("#FFFFFF", "#9AA1A8"), ("#F0904A", "#8A3A10"), ("#FFFFFF", "#FFFFFF")],
    "heat": [("#FF3B30", "#D9161B"), ("#FF9533", "#F26B12"), ("#FFD43B", "#F5B700"),
             ("#D5D9DE", "#9AA1A8"), ("#FFFFFF", "#FFFFFF")],
    "gold_white": [("#FFE14D", "#F3B700"), ("#FFFFFF", "#FFFFFF")],
    "viblo": [("#FFCC00", "#FFCC00"), ("#E0E0E0", "#E0E0E0")],
    "white": [("#FFFFFF", "#FFFFFF")],
}


@dataclass
class ClipRef:
    file: str
    start: float = 0.0
    end: float | None = None
    rank: int = 0
    label: str = ""
    caption: str = ""
    volume: float = 1.0
    crop: dict | None = None        # {"x","y","w","h"} in source pixels; None = auto-detect
    focus: float | None = None      # when a tall clip is trimmed top/bottom: 0 keeps the top, 1 the bottom;
                                    # None = auto (hide the source's burned-in text if the trim allows, else 0.42)
    card: str | None = None         # text of the black card shown before this clip (None = the project's text)
    fit: str = "fit"                # fit (whole picture, never trimmed) | auto (may fill the box, trimming up to 30% top/bottom)
    credit: str = ""
    url: str = ""


@dataclass
class Project:
    name: str = "Untitled"
    template: str = "ranking"
    preset: str = "blur"
    title: str = ""
    style: dict = field(default_factory=dict)
    order: str = "countdown"
    watermark: str = ""
    max_seconds: float | None = 58.0
    clips: list[ClipRef] = field(default_factory=list)
    description: str = ""
    hashtags: list[str] = field(default_factory=list)
    id: str = ""
    created: float = 0.0
    updated: float = 0.0
    notes: str = ""
    canvas: str = "9:16"            # 9:16 (Shorts/TikTok, 1080x1920) or 16:9 (long-form YouTube, 1920x1080)
    cards: dict = field(default_factory=dict)   # {"enabled", "text", "seconds" (0.67), "font", "size", "color", "background", "before_first"}

    # ------------------------------------------------------------------ helpers
    def look(self) -> dict:
        base = (PRESETS if self.template == "ranking" else COMP_PRESETS)
        preset = base.get(self.preset) or next(iter(base.values()))
        out = copy.deepcopy(preset)
        if self.canvas == "16:9":
            out.update(LANDSCAPE)
            out["canvas_w"], out["canvas_h"] = 1920, 1080
        else:
            out["canvas_w"], out["canvas_h"] = 1080, 1920
        out.update({k: v for k, v in (self.style or {}).items() if v is not None and v != ""})
        return out

    def playback(self) -> list[ClipRef]:
        """Clips in the order they play."""
        if self.template != "ranking":
            return list(self.clips)
        if self.order == "countdown":
            return sorted(self.clips, key=lambda c: -c.rank)
        if self.order == "countup":
            return sorted(self.clips, key=lambda c: c.rank)
        return list(self.clips)

    def to_json(self) -> dict:
        return asdict(self)

    @classmethod
    def from_json(cls, d: dict, base: Path | None = None) -> "Project":
        if "project" in d and "video" in d:      # a render report: recover the project inside it
            d = d["project"]
        d = dict(d)
        clips = []
        for i, c in enumerate(d.pop("clips", []) or []):
            c = {k: v for k, v in c.items() if k in ClipRef.__dataclass_fields__}
            f = Path(c["file"]).expanduser()
            if base and not f.is_absolute():
                f = (base / f)
            c["file"] = str(f)
            ref = ClipRef(**c)
            if not ref.rank:
                ref.rank = i + 1
            clips.append(ref)
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(clips=clips, **known)

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        now = time.time()
        self.created = self.created or now
        self.updated = now
        self.id = self.id or path.stem
        path.write_text(json.dumps(self.to_json(), indent=1, ensure_ascii=False))
        return path


def load(path: str | Path) -> Project:
    path = Path(path)
    return Project.from_json(json.loads(path.read_text()), base=path.parent)


def new_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "video"
    return f"{time.strftime('%m%d-%H%M')}-{slug}-{uuid.uuid4().hex[:4]}"


def description_text(p: Project) -> str:
    lines = [p.description or re.sub(r"[*|]", "", p.title or p.name), ""]
    credits = []
    for c in p.playback():
        if c.credit and c.credit not in credits:
            credits.append(c.credit)
    if credits:
        lines.append("Clips belong to their original creators. Go follow them:")
        for c in credits:
            src = next((x.url for x in p.clips if x.credit == c and x.url), "")
            lines.append(f"{c} {src}".strip())
    if p.hashtags:
        lines += ["", " ".join(p.hashtags)]
    return "\n".join(lines).strip() + "\n"
