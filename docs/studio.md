# RankVault Studio

The editing app (Viblo-style). Alex opens it on the Mac; Claude runs the same engine headless in
the cloud for the scheduled posts.

## Open it

- **Mac:** double-click `RankVault Studio.command` (or the RankVault Studio app). First launch installs
  Python, ffmpeg and the rest by itself, then the app opens at http://127.0.0.1:8765.
- **Anywhere else:** `pip install -r studio-requirements.txt && python -m ranked_vault studio`.
- Files live in `~/RankVault Studio` (override with `RV_STUDIO_HOME`): `library/`, `projects/`, `renders/`.

## What it does

| Viblo feature | Studio |
|---|---|
| Paste a TikTok / Instagram / YouTube link | Import box (several links at once). Downloads the best quality with yt-dlp and records views, likes, comments, shares and the creator for credits. |
| Video Ranking template | 7 looks measured from real viral ranking videos: Blurred frame (@d1_clipper, 19.3M), Black band small title (@caintrent, 53M), Black band bold colours (@tierrank1, 3.1M), Full screen (@xiroranks, 2.3M), Landscape clip below (@ranking_king01, 18.7M), Sticker title + "Rank #N" (@joclip5, 42M), and Viblo's own default. |
| Title with colours | `*word*` = first highlight colour, `**word**` = second, `|` = line break. Two-line titles are balanced automatically. |
| Per-rank Video Title | Label next to each number, colour emoji supported, slides in when its clip plays and stays. Too-long labels shrink to stay clear of TikTok's buttons. |
| Trim / volume / reposition | Start, end, volume per clip; "Shots" buttons jump to each shot of a compilation (scene detection). Picture placement: Auto, Whole picture, keep Top / Middle / Bottom. |
| Playback order | Countdown (default, #1 last), count up, or as listed. |
| Live preview | The phone preview is a real rendered frame from the engine, so it matches the final video. |
| Captions | Optional per-clip caption in TikTok's native white-box style (or bold outline). |
| Compilation (Daily Dose of Dogs) | Full-screen clips, hook title for the first 2.5s (TikTok box or bold outline), per-clip captions, hard cuts, max length. |
| Library | Every imported clip with stats, picture size, sharpness warning and shot list. |

## Picture rules (Alex, Dec 3-4)

- The sides of a clip are never cropped and nothing is zoomed. The clip always spans the full width.
- Sources often carry their own black bars or a blurred copy around a smaller picture. `media.content_box`
  finds the real picture first (checked on 30+ real clips; only crops when it's sure: real bars are pitch black
  or mirrored, a blurred band has almost no fine detail).
- When a tall clip is trimmed top/bottom to fit the clip area (like the 19.3M reference does), the trim
  hides the source creator's burned-in text when it can, so it doesn't fight our title.
- Full-screen looks play 9:16 clips untouched.

## Headless (scheduled runs)

```
export RV_STUDIO_HOME=/mnt/project-files/studio
python -m ranked_vault studio-import https://www.tiktok.com/@x/video/123     # prints file, stats, shots
python -m ranked_vault studio-render project.json -o out.mp4                # writes out.mp4, out.txt (description), out.json (report)
python -m ranked_vault studio-render project.json -o frame.png --preview 0  # check a frame first
```

Project JSON format: see the docstring in `ranked_vault/studio/project.py`. Presets: `blur`, `cain`, `band`,
`full`, `stack`, `sticker`, `viblo` (ranking) and `native`, `bold` (compilation). Any preset key can be
overridden under `"style"`.
