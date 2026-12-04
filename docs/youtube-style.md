# YouTube house style (both channels), Dec 4 2026

Alex's rules: both YouTube channels are **edited enough to be monetized**. TikTok is a separate account that copies viral videos as closely as possible (see the TikTok section of daily-run.md). None of the TikTok "no edits" rules apply here.

## Why: what YouTube checks before paying
- The reused content policy covers compilations, clips and reactions. Videos that are "reused clips with no meaningful transformation, analysis, or added commentary" don't get monetized. YouTube publishes no exact threshold.
- "Inauthentic content" (renamed in July 2025) is mass-produced or repetitive content, such as template videos with tiny changes. A channel where every video looks the same with new clips is at risk, so vary the formats.
- Every video therefore needs **our own creative input**: our choice and order of clips, our trims, our hook, and our written commentary on screen (captions or labels). Credit creators in the description.
- Eligibility now: 1,000 subs plus 4,000 watch hours (12 months), or 10M Shorts views (90 days). **From Feb 1 2027 new applicants need 8,000 hours or 20M Shorts views**, so apply before Jan 31 2027 if we qualify. From Feb 1 2027, Shorts revenue also needs 10M Shorts views per 90 days.

## Daily Dose of Dogs (YouTube Shorts)
Studio template `compilation`, preset `native`, `max_seconds` 58, `"fit":"fit"`. Every video has:
1. **Hook title** at the top: one theme, one highlighted word, plus a pull-through such as "wait for the last one" or "watch till the end".
2. **Our own caption on every clip that has no burned-in text.** It's a short, funny, human line about what the dog is doing, never a description ("dramatic floor roll for no reason", not "dog rolls on floor"). Skip clips that already have source text, so nothing clashes. Use `"style": {"caption_size": 54}` so captions read on a phone.
3. **Trims**: cut dead starts and ends. Clips run 3-7s, 9-15 per video, 45-58s total.
4. **Order**: the first 1-2 clips come from the proven source compilation in the same order. Mix the rest from at least 2 creators, and put the funniest clip last.
5. Watermark "Daily Dose of Dogs". No voiceover, no music (Alex), no zoom or crop, no cats yet.
6. Vary the theme every video (breeds, behaviours, situations), and vary the hook wording and pull-through.
7. A/B test: about 1 in 3 videos uses the "heavy" variant, with a clip counter in the caption ("3/10 …") and `caption_style` "bold". Keep it if it doesn't do worse.
8. Weekly long video, 8-12 min: "Funniest dogs of the week", with a caption on every clip and chapter cards between themes.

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
