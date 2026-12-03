# Ranked Vault

Makes "top 5" ranking YouTube Shorts (1080x1920) from five clips, entirely with free tools:
ffmpeg for editing, Kokoro (open source) for the voiceover, and Claude for picking clips and
writing commentary.

## What a video looks like

Minimal "ranking" style (see `docs/viblo-ranking-study.md`):

- Solid dark background with a big white title at the top
- The clip full-width in the middle (80% of the height by default)
- A "1. 2. 3. 4. 5." column over the clip, #1 in gold; each clip's label slides in next to its
  number when it plays and stays on screen
- Countdown from #5 to #1 by default (or count up, shuffle, or a custom order)
- Captions of the commentary, a small creator credit, and a description file listing all creators

Every clip must have a commentary line. That is what makes the video transformative and keeps it
in line with YouTube's reused-content policy.

## Setup (Mac, Windows or Linux)

1. Install Python 3.11+ and ffmpeg (`brew install ffmpeg` on Mac).
2. `pip install -r requirements.txt`
3. `./scripts/get_models.sh` to download the free Kokoro voice (~330 MB). Without it the video
   renders with captions only.

## Make a video

```
./scripts/make_test_clips.sh            # optional: synthetic test clips
python -m ranked_vault render examples/demo/spec.json -o out/demo.mp4
```

This writes `out/demo.mp4` and `out/demo.txt` (the YouTube description with credits).

A spec is a JSON file: `title`, `hook`, `outro`, `voice` (a Kokoro voice id or `"none"`),
`max_clip_seconds`, `background`, `video_height`, `captions`, `order`, and five `clips`, each with `file`, `rank` (1 = best), `label`, `credit`,
`commentary`, and optional `start`, `end` and `source_url`. See `examples/demo/spec.json`.

## Roadmap

1. Renderer (this) ✅
2. Review page to approve clips, order and script
3. Clip scout: scheduled Claude run that shortlists TikTok clips on the project account
4. YouTube upload on a schedule (YouTube Data API)
5. Daily analytics loop that feeds winning themes, hooks and post times back into picks
