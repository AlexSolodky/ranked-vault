# Ranked Vault

Makes "top 5" ranking YouTube Shorts (1080x1920) from five clips, entirely with free tools:
ffmpeg for editing, Kokoro (open source) for the voiceover, and Claude for picking clips and
writing commentary.

## What a video looks like

- Title bar at the top ("RANKING THE BEST DOG MOMENTS")
- A 1 to 5 list that fills in as the countdown goes from #5 to #1, with the current one highlighted
- Each clip fitted over a blurred copy of itself, so any aspect ratio works
- A big "#3" pop at the start of each clip
- Word-by-word captions of the commentary
- "via @handle on TikTok" credit on every clip, plus a description file listing all creators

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
`max_clip_seconds`, and five `clips`, each with `file`, `rank` (1 = best), `label`, `credit`,
`commentary`, and optional `start`, `end` and `source_url`. See `examples/demo/spec.json`.

## Roadmap

1. Renderer (this) ✅
2. Review page to approve clips, order and script
3. Clip scout: scheduled Claude run that shortlists TikTok clips on the project account
4. YouTube upload on a schedule (YouTube Data API)
5. Daily analytics loop that feeds winning themes, hooks and post times back into picks
