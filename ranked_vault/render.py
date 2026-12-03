"""Render a top 5 ranking Short (1080x1920, 30fps, H.264/AAC) with ffmpeg."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import tts
from .overlay import segment_ass
from .spec import VideoSpec, description_text

FPS = 30
VIDEO_TOP, VIDEO_H = 780, 1000      # area the clip is fitted into
CLIP_VOL_WITH_VOICE = 0.25
CLIP_VOL_NO_VOICE = 1.0


def _probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
         "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    return {
        "duration": float(info["format"]["duration"]),
        "has_audio": any(s["codec_type"] == "audio" for s in info.get("streams", [])),
    }


def _ff(args: list[str]) -> None:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + proc.stderr[-3000:])


def _filter_path(p: Path) -> str:
    # escape for use inside an ffmpeg filtergraph option
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def render(spec: VideoSpec, out_path: str | Path, workdir: str | Path | None = None,
           log=print) -> Path:
    out_path = Path(out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = (Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="rv_"))).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    log(f"voice backend: {tts.backend() if spec.voice != 'none' else 'off'}")

    ordered = spec.ordered
    segments: list[Path] = []
    total = 0.0
    for i, clip in enumerate(ordered):
        info = _probe(clip.file)
        avail = max(info["duration"] - clip.start, 0.5)
        want = (clip.end - clip.start) if clip.end is not None else spec.max_clip_seconds
        clip_len = min(avail, want)

        # Narration: hook goes before the first clip's line, outro after #1.
        narration = clip.commentary
        if i == 0 and spec.hook:
            narration = f"{spec.hook} {narration}"
        if i == len(ordered) - 1 and spec.outro:
            narration = f"{narration} {spec.outro}"
        narration_start = 0.7  # after the big number pop
        vo_wav = tmp / f"vo_{i}.wav"
        vo_dur = tts.speak(narration, vo_wav, voice=spec.voice)

        seg_dur = clip_len
        if vo_dur:
            seg_dur = max(clip_len, narration_start + vo_dur + 0.35)
        pad = max(seg_dur - clip_len, 0)

        ass = tmp / f"seg_{i}.ass"
        ass.write_text(segment_ass(spec, clip, seg_dur, narration, narration_start, vo_dur))

        v = (
            f"[0:v]fps={FPS},scale={1080}:{1920}:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,gblur=sigma=28,eq=brightness=-0.22:saturation=0.8[bg];"
            f"[0:v]fps={FPS},scale=1040:{VIDEO_H}:force_original_aspect_ratio=decrease,setsar=1[fg];"
            f"[bg][fg]overlay=(W-w)/2:{VIDEO_TOP}+({VIDEO_H}-h)/2,"
            f"tpad=stop_mode=clone:stop_duration={pad:.3f},"
            f"subtitles=filename='{_filter_path(ass)}',format=yuv420p[v]"
        )
        inputs = ["-ss", f"{clip.start:.3f}", "-t", f"{clip_len:.3f}", "-i", str(clip.file)]
        vol = CLIP_VOL_WITH_VOICE if vo_dur else CLIP_VOL_NO_VOICE
        if info["has_audio"]:
            a_clip = f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},apad[ca]"
        else:
            inputs += ["-f", "lavfi", "-t", f"{seg_dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
            a_clip = "[1:a]anull[ca]"
        if vo_dur:
            vo_idx = 1 if info["has_audio"] else 2
            inputs += ["-i", str(vo_wav)]
            ms = int(narration_start * 1000)
            a = (f"{a_clip};[{vo_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                 f"adelay={ms}|{ms},apad[vo];"
                 f"[ca][vo]amix=inputs=2:duration=longest:normalize=0,"
                 f"atrim=0:{seg_dur:.3f}[a]")
        else:
            a = f"{a_clip};[ca]atrim=0:{seg_dur:.3f}[a]"

        seg = tmp / f"seg_{i}.mp4"
        _ff([*inputs, "-filter_complex", f"{v};{a}", "-map", "[v]", "-map", "[a]",
             "-t", f"{seg_dur:.3f}", "-r", str(FPS),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", str(seg)])
        segments.append(seg)
        total += seg_dur
        log(f"  #{clip.rank} {clip.label}: {seg_dur:.1f}s")

    concat = tmp / "concat.txt"
    concat.write_text("".join(f"file '{s}'\n" for s in segments))
    _ff(["-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy",
         "-movflags", "+faststart", str(out_path)])

    out_path.with_suffix(".txt").write_text(description_text(spec) + "\n")
    log(f"done: {out_path} ({total:.1f}s)")
    if total > 60:
        log("WARNING: over 60s. Trim clips or commentary so it stays a Short.")
    if not workdir:
        shutil.rmtree(tmp, ignore_errors=True)
    return out_path
