"""Video spec: what a single top 5 ranking Short is made of.

A spec is a JSON file like examples/dog_moments.json. Clip paths are
relative to the spec file.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Clip:
    file: Path
    rank: int                 # 1 = best. Shown last.
    label: str                # short name shown in the ranking list
    credit: str               # creator handle, e.g. "@doglover22"
    commentary: str           # narration / caption line for this clip
    start: float = 0.0        # trim start in seconds
    end: float | None = None  # trim end in seconds (None = up to max_clip_seconds)
    source_url: str = ""      # original link, for the description credits


@dataclass
class VideoSpec:
    title: str                      # e.g. "Ranking the best dog moments"
    hook: str                       # first line of narration
    clips: list[Clip]
    outro: str = ""                 # optional last line after #1
    voice: str = "af_heart"         # Kokoro voice id; "none" disables voiceover
    max_clip_seconds: float = 9.0
    platform: str = "TikTok"        # used in credit text
    extra: dict = field(default_factory=dict)

    @property
    def ordered(self) -> list[Clip]:
        """Countdown order: #5 first, #1 last."""
        return sorted(self.clips, key=lambda c: -c.rank)


def load_spec(path: str | Path) -> VideoSpec:
    path = Path(path)
    data = json.loads(path.read_text())
    base = path.parent
    clips = []
    for c in data["clips"]:
        clips.append(Clip(
            file=(base / c["file"]).resolve(),
            rank=int(c["rank"]),
            label=c["label"],
            credit=c.get("credit", ""),
            commentary=c.get("commentary", ""),
            start=float(c.get("start", 0.0)),
            end=(float(c["end"]) if c.get("end") is not None else None),
            source_url=c.get("source_url", ""),
        ))
    ranks = sorted(c.rank for c in clips)
    if ranks != list(range(1, len(clips) + 1)):
        raise ValueError(f"Ranks must be 1..{len(clips)} with no gaps, got {ranks}")
    missing = [c for c in clips if not c.commentary.strip()]
    if missing:
        # Transformative commentary is required on every clip (fair use + YouTube reused-content policy).
        raise ValueError("Every clip needs a commentary line: " + ", ".join(f"#{c.rank}" for c in missing))
    return VideoSpec(
        title=data["title"],
        hook=data.get("hook", ""),
        clips=clips,
        outro=data.get("outro", ""),
        voice=data.get("voice", "af_heart"),
        max_clip_seconds=float(data.get("max_clip_seconds", 9.0)),
        platform=data.get("platform", "TikTok"),
        extra={k: v for k, v in data.items() if k not in {
            "title", "hook", "clips", "outro", "voice", "max_clip_seconds", "platform"}},
    )


def description_text(spec: VideoSpec) -> str:
    """YouTube description with every creator credited."""
    lines = [spec.title, "", "Clips featured (go follow them):"]
    for c in spec.ordered:
        src = f" {c.source_url}" if c.source_url else ""
        lines.append(f"#{c.rank} {c.label}: {c.credit} on {spec.platform}{src}")
    lines += ["", "Ranking and commentary by Ranked Vault.", "#shorts #ranking #top5"]
    return "\n".join(lines)
