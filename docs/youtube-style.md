# YouTube house style (both channels), Dec 4 2026

Alex's rules: both YouTube channels are **edited enough to be monetized**. TikTok is a separate account that copies viral videos as closely as possible (see the TikTok section of daily-run.md). None of the TikTok "no edits" rules apply here.

## Why: what YouTube checks before paying
- The reused content policy covers compilations, clips and reactions. Videos that are "reused clips with no meaningful transformation, analysis, or added commentary" don't get monetized. YouTube publishes no exact threshold.
- "Inauthentic content" (renamed in July 2025) is mass-produced or repetitive content, such as template videos with tiny changes. A channel where every video looks the same with new clips is at risk, so vary the formats.
- Every video therefore needs **our own creative input**: our choice and order of clips, our trims, our hook, and our written commentary on screen (captions or labels). Credit creators in the description.
- Eligibility now: 1,000 subs plus 4,000 watch hours (12 months), or 10M Shorts views (90 days). **From Feb 1 2027 new applicants need 8,000 hours or 20M Shorts views**, so apply before Jan 31 2027 if we qualify. From Feb 1 2027, Shorts revenue also needs 10M Shorts views per 90 days.

## Daily Dose of Dogs (YouTube Shorts) — UPDATED Dec 4 8 PM (Alex)
Alex: "for the youtube, we want to add lists, sound effects and edits to the dog videos". Model: **@paikkclips** (Dachshund 10M, Pug 9.8M, Dogs Eating 14M). Alex deleted all Dec 4 low-edit DDoD Shorts. Every DDoD Short now:
1. **Ranking list**, Studio template `ranking`, preset `full` (clip full screen), `order` "list" (ranks count down 7→1, best last), 5-7 clips, 20-45s, `max_seconds` 58, `"fit":"fit"`.
2. Title "Ranking Best *Breed/Theme* Moments" (one highlighted word). Breed and behaviour themes win (dachshund, pug, GSD, golden, chihuahua, pitbull, dogs eating, dogs understanding humans).
3. Each rank fills with a 1-2 word label + emoji ("Mistake 😂", "Thief 🍗", "Cute 🥰"), plus our own funny caption on the clip (bold).
4. **Sound effects + edits** via /mnt/project-files/tools/fx.py: whoosh on every cut, ding when each clip starts, bass boom on the #1 punchline, 8% punch-in zoom on every cut. All sounds synthesized by us.
5. Build: `bash /mnt/project-files/tools/ddod_list_batch.sh <project> <queue-name> "<title>"` (makes the list project from a compilation project, renders, adds fx, copies into the queue). Then write the queue JSON and check a frame sheet.
6. First clip from the proven source; no voiceover, no music. Credit creators in the description.
7. Weekly long video, 8-12 min: "Ranking the funniest dogs of the week", list + fx.
8. **No choppy songs (Alex, Dec 4 9:41 PM: deleted the dachshund list for a "jumbled up song" and clips "too fast").** Never cut clips from a source that has one song running the whole way through. Check with `yt-dlp -j` (named track = skip) AND tools/segment.py, which flags `music_bed` when the audio stays loud across the source's cuts (≥80%). Skip any library segment with `music_bed: true` or from sources 30, 35, 37, 43, 46, 24.
9. **Pacing:** every clip at least 3.5s (prefer 4-7s), 5-7 clips per list.

## RankVault (YouTube Shorts)
Studio template `ranking`, preset `blur`, `max_seconds` 58, `"fit":"fit"`.
1. Title "Ranking Funniest *X*" or similar, with one highlighted word.
2. 5 clips with a rank column. **Every clip gets our own label/punchline**, which is the commentary that makes it ours.
3. Countdown order with the best clip last. Crop only letterbox bars, never the picture.
4. Topics can be anything, dogs included, mixed with other topics (Alex, Dec 4). Ideas come from list-ideas.md and Alex's picks.
5. About 1 in 5 are "pick one" videos: 3-5 numbered options, "Comment your number 👇", 12-50s.
6. Weekly long video: "Ranking the N funniest X on the internet", with labels on every clip and rank cards.

## Before anything is queued
Check frames every 2-3s: hook visible in the first second, captions/labels on screen and inside safe zones, no clash with burned-in text, no blur, ≤58s. Log it in reports/quality-log.md.
