# Scheduled run playbook

Three scheduled runs a day (9:17 AM, 1:17 PM and 7:17 PM Central) follow this. Each run posts one
video per account and makes one new one per account, so the queue never runs dry. Nobody needs to
approve anything, and Alex's laptop is not involved.

Accounts (see `/mnt/project-files/queue/accounts.json`):

| account | brand | posts to | Upload-Post profile |
|---|---|---|---|
| `ddod` | Daily Dose of Dogs | YouTube @Daily-Dose-of-Dogs-AMS, TikTok @daily_dose_of_dogs2 (from Dec 8) | `default` |
| `rankvault` | RankVaultDaily | YouTube | `rankvault` |

## 0. Setup (fresh container)

```
cd ranked-vault && git fetch origin claude/project-thread-ct508g && git checkout claude/project-thread-ct508g
pip install -q requests yt-dlp rapidocr-onnxruntime
export PYTHONPATH=$PWD
```

## 1. Post

```
python -m ranked_vault post-next ddod
python -m ranked_vault post-next rankvault
```

`post-next` runs the quality gate first (1080x1920, bitrate, blur), posts through Upload-Post, logs the
result to `queue/posted.jsonl` and moves the file to `queue/<account>/posted/`. A failed target is
retried on the next run without re-posting the targets that already worked. If a run fails twice in a
row for the same reason, tell Alex in the thread.

## 2. Restock (one new video per account per run)

Rules from Alex (project memory has the details):
- Sources: only compilation videos whose likes + comments + shares total over 500K. Use
  `yt-dlp --flat-playlist -j https://www.tiktok.com/@handle` for counts and
  `yt-dlp -o "NN-handle-%(id)s.%(ext)s"` to download into `daily-dose-of-dogs/clips/`.
- Quality: `python -m ranked_vault check --source clip.mp4` must pass (1080 wide and sharp). Skip 720p
  sources even if the clip is great.
- DDoD: about a 45-60s themed compilation, 8-10 clips, no voiceover, `python -m ranked_vault compile`.
  Open with the same first one or two clips, in the same order, as the proven source compilation (Alex's rule);
  the rest can come from other sources or be reordered. Our hook, captions and trims always go on top.
  Mix of styles (Alex, Dec 3): about 1 in 5 is a plain @cute.dogs222-style compilation,
  `"edit_style": "music"` with a credited `"music"` track from `daily-dose-of-dogs/music/` (Kevin MacLeod,
  CC BY 4.0, credit goes in the description automatically) and no per-clip captions. Keep these under 60s:
  YouTube blocks monetization on Shorts over a minute with claimed audio. Of the rest, about 1 in 3 is
  `"edit_style": "heavy"` for the A/B test. Music test (Alex, Dec 3): about half of the light-edit videos
  also get a `"music"` bed, so reports can tell whether background music helps or hurts. Log `edit_style`
  and `"music": true/false` in the queue JSON so reports can compare.
- RankVault: top-5 ranking, `python -m ranked_vault render`, every clip gets a commentary line.
- Never reuse a clip segment already used on the same channel (check `posted.jsonl` and the specs).
- Captions and titles must read like a person wrote them: lowercase is fine, one specific detail from the
  clip, no "you won't believe", no emoji spam, 3-5 hashtags.
- Credit the source creators in the description.

Write the video to `queue/<account>/NNNN-slug.mp4` and the metadata next to it as `NNNN-slug.json`:
`{"title", "description", "tiktok_caption", "edit_style"}`. Keep the spec or compilation JSON under
`/mnt/project-files/<brand>/videos/NNN-slug/` with the render.

## 2b. Scout clips (first run of the day, at least 20 minutes)

Alex (Dec 3): spend at least 20 minutes a day going through proven compilations and pulling clips.
- Watch list (also followed on the DDoD TikTok by Alex): @cute.dogs222, @funnycatoftiktok6, @doggyvibe2,
  @the_zignsug_show, @ducktollerbrothers, @christine.lynch32, @adrian_peru, @geo__harris1202.
  Check every new post from them; add new dog compilation accounts you find to this list.
- Only compilations with 500K+ likes + comments + shares; download them in full (best format) into
  `daily-dose-of-dogs/clips/`.
- Prioritise the first few clips of each compilation: creators put their strongest moments first.
- Cut candidate moments and log each one in `/mnt/project-files/clip-library.jsonl`
  (`{"file", "start", "end", "theme", "position_in_source", "source_url", "engagement", "used_on": []}`),
  so restocking picks from a ready library instead of searching from scratch.
- Run `check --source` on every source; anything under 1080 wide or soft never enters the library.

## 3. Learn (evening run only)

1. Pick 2 top-performing compilation Shorts in our niche from the last 2 weeks (500K+ engagement).
2. Pull frames from theirs and ours at the same moments and compare sharpness (`quality.blur_score`), text
   placement, caption style, cut pacing (seconds per clip), hook in the first 2 seconds, and length.
3. Append the gaps and the fix to `/mnt/project-files/reports/quality-log.md`. Make the fix in the editor
   on this branch when it's a code change, and say which videos got it.

## 4. Report (every 3 days, evening run)

Pull views, likes, average view duration and subscribers per video (Upload-Post analytics or YouTube
Studio data), compare light vs heavy edits and themes, and post a short report to Alex in the thread:
what's working, what's not, what changes next. Keep it under 150 words, with numbers. Save it under
`/mnt/project-files/reports/`.

Otherwise runs are silent: only message Alex for a result worth knowing, a blocker, or the report.
