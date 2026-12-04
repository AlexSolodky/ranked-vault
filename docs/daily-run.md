# Scheduled run playbook

Ten scheduled runs a day (8:17, 9:17, 11:17 AM, 12:17, 2:17, 3:17, 5:17, 6:17, 8:17, 9:17 PM Central; Alex, Dec 4 10:13 AM:
"Ramp up to 10 videos daily for each account") follow this. Each run posts one
video per account and restocks, and the nightly run (9:37 PM) makes sure each queue holds 10 for the next day. Nobody needs to
approve anything, and Alex's laptop is not involved.

Accounts (see `/mnt/project-files/queue/accounts.json`):

| account | brand | posts to | Upload-Post profile |
|---|---|---|---|
| `ddod` | Daily Dose of Dogs | YouTube @Daily-Dose-of-Dogs-AMS, TikTok @daily_dose_of_dogs2 (from Dec 8) | `default` |
| `rankvault` | RankVaultDaily | YouTube | `rankvault` |


## Style
Every YouTube video follows docs/youtube-style.md (edited enough to be monetized). TikTok is separate: it copies viral videos as closely as possible, and Claude schedules those posts.

## HARD RULE: every Short is 58 seconds or less (Dec 4)
YouTube blocks any Short over 60s that contains copyrighted material ("Blocked · Copyright"). It is not a strike, but the video gets no views. Render every Short with `"max_seconds": 58`, check with ffprobe before queueing, and never queue anything over 58s. Also set `"fit":"fit"` on every clip so nothing gets cropped.

## 0. Setup (fresh container)

```
cd ranked-vault && git fetch origin claude/project-thread-ct508g && git checkout claude/project-thread-ct508g
pip install -q requests yt-dlp rapidocr-onnxruntime
mkdir -p ~/.fonts && cp assets/fonts/*.ttf ~/.fonts/ && fc-cache -f
# only for voiceover (V) RankVault videos:
pip install -q kokoro-onnx soundfile && ./scripts/get_models.sh
export PYTHONPATH=$PWD
```

## Goals per platform (Alex, Dec 3)

- **YouTube (both channels): monetization.** Everything should move toward YPP: 1,000 subscribers and
  10M Shorts views in a rolling 90 days, with content a reviewer sees as transformative. Free to try new
  things if they serve that goal.
- **TikTok: views and followers.** Monetization doesn't matter there; the account becomes a TikTok Shop account
  later. More creative freedom (trends, hooks, formats), but never anything that risks a ban: no
  engagement automation, no unedited reposts, credit creators.

## Quality bar (Alex, Dec 3 evening: the first videos weren't good enough)

What went wrong: clips looked zoomed in (an auto text-crop blew the frame up), the moments weren't funny,
and they didn't open the way proven videos do. Rules from now on:
- **Copy what already went viral.** For DDoD, start from a proven compilation (Alex's Liked tab first, then
  the watch list, highest views first) and keep its opening clips with their original trims, in order.
  The first clip makes or breaks the video. Add or swap later clips only for ones that are just as strong.
- **Never zoom or crop into a clip.** 9:16 sources play full frame; other shapes are fitted over a blurred
  copy. Burned-in creator text stays (Viblo keeps it too). `clean_text` is off by default.
- **RankVault = Viblo's Video Ranking look**, matched against a real Viblo render
  (`/mnt/project-files/ranked-vault/viblo-reference/`): dark band with a sentence-case Archivo Black title,
  clip at 80% height, gold "1." and silver "2.-5." column with Rubik labels, no captions, no on-screen
  credit (credit goes in the description). Fonts are in `assets/fonts/`: copy them to `~/.fonts` and run
  `fc-cache -f` during setup.
- Watch each render as frames before queueing it. If it doesn't look like something that would get posted
  by the accounts we study, don't queue it.
- RankVault format, from viral rankings (`/mnt/project-files/ranked-vault/viral-ranking-study.md`): 8-15s per
  clip so the payoff lands (50-80s total), labels are the clip's punchline or quote plus one emoji, a two-tone
  title, countdown from #5, original audio. Human reactions and personalities beat animals.
- Learn step: for every one of our videos, compare it with the viral video it was modelled on (views,
  first 2 seconds, pacing, text) and write down why theirs works and what ours lacks.

## Platform formats (Alex, Dec 3 night; research in /mnt/project-files/reports/top-accounts-monetization.md)

- **TikTok (after warm-up): copy @blakecore.0**, Alex's model account (35.6K followers from 12 videos, top video 12.4M).
  45-55s, 8-9 full-frame dog clips of about 5s, each separated by a 0.67s black card with tiny white text ("Lovely Puppy 😂").
  No hook title, the source captions stay, and the caption is one short line with an emoji. Goal: go viral, 10-50K followers, then Alex
  turns the account into their personal one.
- **YouTube: make money from views and engagement, within the monetization rules.** The animal channels that earn
  (Ginger Cat ~$18K a month, Petflix ~$5K, PetsFun ~$2K) earn from **long-form compilations**. Shorts barely pay.
  Plan (Alex approved Dec 3, 8:31 PM): 5+ Shorts a day per channel (aim 5-10), and research successful accounts the rest of the day, plus one long video a week per channel (DDoD 10-15 minute "funniest dogs" compilation,
  RankVault: a few long videos a week, 8-15 minute top 10-20 rankings; educational with voiceover first (Top Fives model), and sports or celebrity rankings only with commentary on every entry). Posting resumes only once the Studio app is in use (Alex, Dec 3, 7:50 PM).

**RankVault topic rule (Alex correction, Dec 4 9:45 AM): RankVault can be anything, dogs included, as long as it mixes in other topics. Ideas come from /mnt/project-files/ranked-vault/list-ideas.md and Alex's picks.**

## Engagement "pick one" Shorts (Alex, Dec 3 night)
YouTube strategy, RankVault only, never DDoD. TikTok strategy gets planned separately later (TikTok only needs to go viral, no monetization). Mix in about 1 in 5 RankVault Shorts that ask viewers to choose, so the comments fill up.
- Format: a question as the title ("Which car are you picking for your mom?", "Which house are you living in for the rest of your life?"). Then 3 to 5 numbered options, each shown for 2 to 3 seconds with a big number and a short label. End on a still that shows all the options plus "Comment your number 👇". Total 12 to 20 seconds so it loops.
- RankVault: cars for your mom, houses, dream cities, NBA teammates, superpowers, vacation spots.
- Footage: Wikimedia Commons and archive.org clips (both reachable from the cloud), or 1080p TikTok clips with no logos. Never crop or zoom.
- Caption: "be honest 👀 which one?" style, sounding human. Pin a first comment with our own pick to start the thread.
- Track comments per 1K views against our normal Shorts. Keep the format if it beats them.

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
- DDoD: a 60-90s themed compilation (every top dog account posts 60s+, built for TikTok Creator Rewards; see reports/top-accounts-monetization.md), 12-20 clips, no voiceover, `python -m ranked_vault compile`.
  Open with the same first one or two clips, in the same order, as the proven source compilation (Alex's rule);
  the rest can come from other sources or be reordered. Our hook, captions and trims always go on top.
  Style (Alex, Dec 3, latest): edited compilations only, no music for now (the `"music"` option in
  compile.json stays available but unused). Edit-style A/B test: rotate `light`, `heavy` (punch-in + whoosh) and `tight` (hard cuts, every clip
  trimmed to start on the action and end right after the payoff, 3-5s each, like the top compilations in
  Alex's TikTok likes). The hook title shows only for the first 2.5s (`title_seconds`).
  Log `edit_style` in the queue JSON so reports can compare. Alex (Dec 3): don't settle on one method yet.
  Also vary hook wording, video length (25-60s), clip count, theme type (reactions, fails, puppies,
  breeds, owner POV) and the opening clip, and log each choice so the reports can pick winners.
- RankVault: top-5 ranking, `python -m ranked_vault render`. Topics are NOT limited to dogs (Alex, Dec 3):
  pick from `/mnt/project-files/ranked-vault/categories.md` (Alex's picks 101-107 first, then the rest), rotate, and log the category
  in the queue JSON so reports can rank categories. Source clips from YouTube (`yt-dlp "ytsearch20:..."`)
  or TikTok, best format, 1080p+ where possible. **E** categories (entertainment/funny): keep the clips'
  own audio, short labels, `"voice": "none"`. **V** categories (educational/explaining/storytelling):
  write a script and use the Kokoro voiceover. High-risk (sports leagues, big podcasts, movies): keep
  under 50s, short clips, commentary labels, and watch for claims in the reports.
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
  @the_zignsug_show, @ducktollerbrothers, @christine.lynch32, @adrian_peru, @geo__harris1202,
  @driftkingsunited7 (Alex's pick for occasional inspiration; its uploads are often 720p, so use it for
  ideas and pacing, and only take clips when a 1080p copy exists; look only at its pinned videos and
  ones over 500K views, per Alex. Its uploads average 2.3-2.8s per shot). Also check Alex's Liked tab on the DDoD
  TikTok (browser) when the laptop is online: Alex drops inspiration there.
  Check every new post from them; add new dog compilation accounts you find to this list.
- Only compilations with 500K+ likes + comments + shares; download them in full (best format) into
  `daily-dose-of-dogs/clips/`.
- Prioritise the first few clips of each compilation: creators put their strongest moments first.
- Cut candidate moments and log each one in `/mnt/project-files/clip-library.jsonl`
  (`{"file", "start", "end", "theme", "position_in_source", "source_url", "engagement", "used_on": []}`),
  so restocking picks from a ready library instead of searching from scratch.
- Run `check --source` on every source; anything under 1080 wide or soft never enters the library.

## 2c. Scout RankVault clips (first run of the day, alongside 2b)

Alex (Dec 3): RankVault clips take more digging than dog clips, so give them real search time every day.
Not research-heavy topics: the point is effort spent finding proven, sharp clips.
- YouTube downloads fail from the cloud ("confirm you're not a bot"), so source from TikTok.
  Find accounts with the TikTok search page in the browser when the laptop is online
  (`tiktok.com/search/video?q=...`), then rank their uploads with `yt-dlp --flat-playlist -j`.
- Same rules as dogs: 500K+ likes + comments + shares, `check --source` must pass, favour the first clips.
- Download into `/mnt/project-files/ranked-vault/clips/<category-key>-<handle>-<id>.mp4`; failures go
  to `clips/rejected/`. Log segments in `/mnt/project-files/ranked-vault/clip-library.jsonl`
  (`category` instead of `theme`), so restock renders from a ready library.
- Watch list so far: @courtside.films (youth/HS top-10s, sharp), @streetballers_official (street football
  skills), @basket._.aura (streetball edits). Mascot accounts (@sportz_editz230, @baseball023,
  @lemmah774, @lacek.spannenberg) only had 720p or soft copies: ideas only.

## 2d. Grow the TikTok account database (8:17 AM run)
No TikTok posting until Alex and Claude plan the TikTok style together. Each morning, add new dog/cat accounts to /mnt/project-files/tiktok/account-db/ (README explains how). Keep the ones with at least 1,000 followers per video, then refresh videos.jsonl with their videos so the most viral ones are ready to copy.

## 3. Learn (8:17 PM run only)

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

## Studio options (Dec 4)
- Black text cards between clips (blakecore.0 style): `"cards": {"enabled": true, "text": "Lovely Puppy 😂", "seconds": 0.67}`, with `"before_first": true` to add one before the first clip and a per-clip `"card": "..."` override. Leave `"title"` empty for no hook title.
- Weekly long videos: `"canvas": "16:9"` (1920x1080) and `"max_seconds": null` for 10-15 minutes.
