"""Auto Clipping: long video (podcast, stream, interview) -> several vertical Shorts.

1. transcribe   Whisper transcript with word timings (saved as transcript.json)
2. candidates   score windows of 20-60s: hooks, questions, exclamations, laughter, punchy pace
3. picks        Claude reviews candidates.md and writes picks.json (title + start/end per clip);
                without picks.json the top-scoring candidates are used
4. render       reframe each pick to 9:16 around the speaker's face, add captions + title + watermark
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from . import captions as cap
from . import transcribe
from .editor import EditJob, edit
from .reframe import reframe

HOOK_WORDS = re.compile(
    r"\b(never|nobody|craziest|insane|secret|truth|actually|wait|what|why|how|crazy|wild|"
    r"best|worst|biggest|mistake|unbelievable|honestly|literally|imagine)\b", re.I)
LAUGH = re.compile(r"\b(haha+|lol|laugh(s|ing)?|\[laughter\])\b", re.I)


@dataclass
class Candidate:
    start: float
    end: float
    score: float
    text: str
    title: str = ""


def score_window(segs: list[transcribe.Segment]) -> float:
    text = " ".join(s.text for s in segs)
    dur = max(segs[-1].end - segs[0].start, 1)
    words = len(text.split())
    pace = words / dur                               # ~2.5-3.5 w/s is lively speech
    s = min(pace, 4) * 2
    s += 3 * len(HOOK_WORDS.findall(segs[0].text))   # a strong first line matters most
    s += 1 * len(HOOK_WORDS.findall(text))
    s += 2 * text.count("?") + 1.5 * text.count("!")
    s += 4 * len(LAUGH.findall(text))
    return round(s / (dur / 30) ** 0.3, 2)           # mild preference for shorter clips


def candidates(segs: list[transcribe.Segment], min_len: float = 20, max_len: float = 60,
               top: int = 8) -> list[Candidate]:
    pool = []
    for i in range(len(segs)):
        for j in range(i, len(segs)):
            d = segs[j].end - segs[i].start
            if d > max_len:
                break
            if d >= min_len:
                win = segs[i:j + 1]
                pool.append(Candidate(win[0].start, win[-1].end, score_window(win),
                                      " ".join(s.text for s in win)))
    pool.sort(key=lambda c: -c.score)
    chosen: list[Candidate] = []
    for c in pool:  # greedy, no overlaps
        if all(c.end <= o.start or c.start >= o.end for o in chosen):
            chosen.append(c)
        if len(chosen) >= top:
            break
    return sorted(chosen, key=lambda c: c.start)


def write_review(cands: list[Candidate], folder: Path) -> Path:
    """candidates.json + candidates.md (for Claude or a person to pick from)."""
    (folder / "candidates.json").write_text(json.dumps([asdict(c) for c in cands], indent=1))
    lines = ["# Clip candidates", "",
             "Pick the best 3-5. Write picks.json as a list of {\"start\", \"end\", \"title\"} "
             "(seconds; tighten start/end to the hook and the payoff; title = on-screen hook, max 8 words).", ""]
    for n, c in enumerate(cands, 1):
        lines += [f"## {n}. {c.start:.1f}s - {c.end:.1f}s ({c.end - c.start:.0f}s, score {c.score})", "", c.text, ""]
    md = folder / "candidates.md"
    md.write_text("\n".join(lines))
    return md


def run(src: str | Path, folder: str | Path, picks: str | Path | None = None, top: int = 5,
        caption_style: str = "random", watermark: str = "@RankVault-Daily", whisper_size: str = "base.en",
        log=print) -> list[Path]:
    src, folder = Path(src), Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tpath = folder / "transcript.json"
    if tpath.exists():
        segs = transcribe.load(tpath)
    else:
        if not transcribe.available():
            raise SystemExit("Auto Clipping needs faster-whisper: pip install faster-whisper")
        log("transcribing (first run downloads the Whisper model)...")
        segs = transcribe.transcribe(src, size=whisper_size)
        transcribe.save(segs, tpath)
    cands = candidates(segs, top=max(top, 8))
    write_review(cands, folder)
    if picks:
        chosen = [Candidate(p["start"], p["end"], 0, "", p.get("title", ""))
                  for p in json.loads(Path(picks).read_text())]
    else:
        chosen = sorted(cands, key=lambda c: -c.score)[:top]
        log(f"no picks.json: using top {len(chosen)} by score (see candidates.md)")
    words_all = transcribe.words_of(segs)
    outs = []
    for n, c in enumerate(chosen, 1):
        vert = folder / f"clip{n:02d}_vertical.mp4"
        reframe(src, vert, c.start, c.end, log=log)
        words = [cap.Word(w.text, w.start - c.start, w.end - c.start)
                 for w in words_all if c.start <= w.start < c.end]
        out = folder / f"clip{n:02d}.mp4"
        edit(EditJob(src=vert, out=out, layout="full", title=c.title, title_style="whitebox",
                     caption_style=caption_style, caption_source="none", watermark=watermark,
                     words=words), log=log)
        vert.unlink(missing_ok=True)
        outs.append(out)
    return outs
