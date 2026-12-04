"""Render a top 5 ranking Short (1080x1920, 30fps, H.264/AAC) with ffmpeg."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import captions as cap
from . import textclean
from . import transcribe, tts
from .overlay import layout, segment_ass
from .spec import VideoSpec, description_text

FPS = 30
CLIP_VOL_WITH_VOICE = 0.25
CLIP_VOL_NO_VOICE = 1.0
NARRATION_START = 0.3


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
         "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    info = json.loads(out)
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), {})
    return {
        "duration": float(info["format"]["duration"]),
        "has_audio": any(s["codec_type"] == "audio" for s in info.get("streams", [])),
        "width": v.get("width"), "height": v.get("height"),
    }


def ff(args: list[str]) -> None:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("ffmpeg failed:\n" + proc.stderr[-3000:])


def filter_path(p: Path) -> str:
    """Escape a path for use inside an ffmpeg filtergraph option."""
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def is_image(p: str) -> bool:
    return p.lower().endswith((".png", ".jpg", ".jpeg"))


def timed_words(text: str, wav: Path | None, start: float, dur: float | None, fallback_len: float,
                log=print) -> list[cap.Word]:
    """Word timings for `text` spoken in `wav` (Whisper when installed, else estimated)."""
    if wav is not None and dur and transcribe.available():
        try:
            words = transcribe.words_of(transcribe.transcribe(wav))
            if words:
                return [cap.Word(w.text, w.start + start, w.end + start) for w in words]
        except Exception as e:  # model download failure etc.
            log(f"  (whisper unavailable, estimating caption timing: {e.__class__.__name__})")
    return cap.estimate_words(text, start, dur or fallback_len)


def render(spec: VideoSpec, out_path: str | Path, workdir: str | Path | None = None,
           log=print) -> Path:
    out_path = Path(out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = (Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="rv_"))).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    tmpl = cap.pick(spec.caption_style, seed=spec.title)
    log(f"voice: {tts.backend() if spec.voice != 'none' else 'off'} | captions: {tmpl.name} "
        f"({spec.caption_source}) | whisper: {'yes' if transcribe.available() else 'no'}")

    ordered = spec.ordered
    L = layout(spec)
    bg = spec.background.lstrip("#")
    segments: list[Path] = []
    total = 0.0
    played: set[int] = set()
    for i, clip in enumerate(ordered):
        info = probe(clip.file)
        avail = max(info["duration"] - clip.start, 0.5)
        want = (clip.end - clip.start) if clip.end is not None else spec.max_clip_seconds
        clip_len = min(avail, want)

        # Narration: hook goes before the first clip's line, outro after #1.
        narration = clip.commentary
        if i == 0 and spec.hook:
            narration = f"{spec.hook} {narration}"
        if i == len(ordered) - 1 and spec.outro:
            narration = f"{narration} {spec.outro}"
        vo_wav = tmp / f"vo_{i}.wav"
        vo_dur = tts.speak(narration, vo_wav, voice=spec.voice, tone=spec.tone)

        seg_dur = clip_len
        if vo_dur:
            seg_dur = max(clip_len, NARRATION_START + vo_dur + 0.35)
        pad = max(seg_dur - clip_len, 0)

        # Caption words
        fallback = max(clip_len - NARRATION_START - 0.3, 1.0)
        if not spec.captions:
            words = []
        elif spec.caption_source == "clip" and info["has_audio"] and transcribe.available():
            try:
                words = transcribe.words_of(
                    transcribe.transcribe(clip.file, start=clip.start, duration=clip_len))
            except Exception as e:
                log(f"  (clip transcription failed: {e.__class__.__name__}); captioning narration")
                words = timed_words(narration, vo_wav if vo_dur else None, NARRATION_START, vo_dur,
                                    fallback, log)
        else:
            words = timed_words(narration, vo_wav if vo_dur else None, NARRATION_START, vo_dur,
                                fallback, log)

        ass = tmp / f"seg_{i}.ass"
        ass.write_text(segment_ass(spec, clip, set(played), seg_dur, words, tmpl))
        played.add(clip.rank)

        # Inputs: 0 = clip, then optional silence, voice, watermark image
        inputs = ["-ss", f"{clip.start:.3f}", "-t", f"{clip_len:.3f}", "-i", str(clip.file)]
        idx = 1
        if info["has_audio"]:
            vol = CLIP_VOL_WITH_VOICE if vo_dur else CLIP_VOL_NO_VOICE
            a_clip = f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},apad[ca]"
        else:
            inputs += ["-f", "lavfi", "-t", f"{seg_dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
            a_clip = f"[{idx}:a]anull[ca]"
            idx += 1
        vo_idx = None
        if vo_dur:
            inputs += ["-i", str(vo_wav)]
            vo_idx, idx = idx, idx + 1
        wm_idx = None
        if spec.watermark and is_image(spec.watermark):
            inputs += ["-loop", "1", "-t", f"{seg_dur:.3f}", "-i", spec.watermark]
            wm_idx, idx = idx, idx + 1

        vh = L["video_h"]
        # Viblo keeps the creator's burned-in text; cropping it out zoomed the clip (Alex, Dec 3)
        ct, cb = (textclean.text_crop(clip.file, clip.start, clip.start + clip_len)
                  if spec.extra.get("clean_text", False) else (0.0, 0.0))
        crop = textclean.crop_filter(ct, cb)
        v = (
            f"color=c=0x{bg}:s=1080x1920:r={FPS}:d={seg_dur:.3f}[bg];"
            f"[0:v]{crop}fps={FPS},scale=1080:{vh}:force_original_aspect_ratio=increase,"
            f"crop=1080:{vh},setsar=1,tpad=stop_mode=clone:stop_duration={pad:.3f}[fg];"
            f"[bg][fg]overlay=0:{L['video_top']}:shortest=1[base];"
        )
        base = "[base]"
        if wm_idx is not None:
            v += (f"[{wm_idx}:v]scale=200:-1,format=rgba,colorchannelmixer=aa=0.8[wm];"
                  f"[base][wm]overlay=W-w-30:{L['video_top'] + vh}-h-30:shortest=1[base2];")
            base = "[base2]"
        v += f"{base}subtitles=filename='{filter_path(ass)}',format=yuv420p[v]"

        if vo_idx is not None:
            ms = int(NARRATION_START * 1000)
            a = (f"{a_clip};[{vo_idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
                 f"adelay={ms}|{ms},apad[vo];"
                 f"[ca][vo]amix=inputs=2:duration=longest:normalize=0,"
                 f"atrim=0:{seg_dur:.3f}[a]")
        else:
            a = f"{a_clip};[ca]atrim=0:{seg_dur:.3f}[a]"

        seg = tmp / f"seg_{i}.mp4"
        ff([*inputs, "-filter_complex", f"{v};{a}", "-map", "[v]", "-map", "[a]",
            "-t", f"{seg_dur:.3f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", str(seg)])
        segments.append(seg)
        total += seg_dur
        log(f"  #{clip.rank} {clip.label}: {seg_dur:.1f}s")

    concat = tmp / "concat.txt"
    concat.write_text("".join(f"file '{s}'\n" for s in segments))
    ff(["-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy",
        "-movflags", "+faststart", str(out_path)])

    out_path.with_suffix(".txt").write_text(description_text(spec) + "\n")
    log(f"done: {out_path} ({total:.1f}s)")
    if total > 60:
        log("WARNING: over 60s. Trim clips or commentary so it stays a Short.")
    if not workdir:
        shutil.rmtree(tmp, ignore_errors=True)
    return out_path
