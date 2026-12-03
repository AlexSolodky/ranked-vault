"""Quality gate: keep every upload sharp (Alex: "high quality, not blurry").

  source_problems(clip)  -> reasons a downloaded source clip should be skipped (under 1080 wide, too soft)
  video_problems(video)  -> reasons a finished Short should not be posted
Both return [] when the file is fine.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

MIN_SOURCE_WIDTH = 1080
MIN_BITRATE = 3_000_000      # finished video, bits/s
MAX_BLUR = 8.0               # ffmpeg blurdetect mean; our sharp clips score 5-7.5


def probe(path: str | Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,bit_rate:format=bit_rate,duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    s, f = d["streams"][0], d["format"]
    return {"width": int(s["width"]), "height": int(s["height"]),
            "bitrate": int(s.get("bit_rate") or f.get("bit_rate") or 0), "duration": float(f.get("duration", 0))}


def blur_score(path: str | Path) -> float:
    """Mean blurdetect score on 2 frames/s at 1080 wide (higher = blurrier)."""
    err = subprocess.run(["ffmpeg", "-v", "info", "-i", str(path), "-vf",
                          "fps=2,scale=1080:-2,blurdetect=block_width=32:block_height=32", "-an", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    m = re.findall(r"blur mean: ([0-9.]+)", err)
    return float(m[-1]) if m else 0.0


def source_problems(path: str | Path) -> list[str]:
    i = probe(path)
    out = []
    if i["width"] < MIN_SOURCE_WIDTH:
        out.append(f"source is only {i['width']}x{i['height']} (need {MIN_SOURCE_WIDTH} wide)")
    b = blur_score(path)
    if b > MAX_BLUR:
        out.append(f"source looks soft (blur {b:.1f} > {MAX_BLUR})")
    return out


def video_problems(path: str | Path) -> list[str]:
    i = probe(path)
    out = []
    if (i["width"], i["height"]) != (1080, 1920):
        out.append(f"video is {i['width']}x{i['height']}, not 1080x1920")
    if i["bitrate"] < MIN_BITRATE:
        out.append(f"bitrate {i['bitrate'] // 1000} kb/s is under {MIN_BITRATE // 1000}")
    b = blur_score(path)
    if b > MAX_BLUR:
        out.append(f"looks blurry (blur {b:.1f} > {MAX_BLUR})")
    return out
