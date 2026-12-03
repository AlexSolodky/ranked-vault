# Viblo Video Ranking: feature study (Dec 3, 2026)

Notes from using viblo's Video Ranking tool on Alex's trial account. Nothing was generated and no
credits were spent. This records **what the tool does and how its output looks**, so we can build
the same workflow with our own code, fonts and graphics. None of viblo's code or assets are used.

## Output layout (from the live preview)

- **Background:** a solid color (default `#2B2A2A`, dark grey). No blur.
- **Title:** at the top over the background, in a heavy display font (default Archivo Black), white,
  all caps, wrapping onto two lines, with an optional stroke and highlight color. It can be dragged.
- **Video:** fills the full width and a set share of the height (**default 80%**), cropped to fill and
  centered under the title. There's a thin empty band of background below it.
- **Rank numbers:** a column ("1.", "2.", ...) at the top left, **on top of the video**. #1 is gold,
  and the others are white with a thick black outline. The numbers can be dragged and resized.
- **Per-clip label ("Video Title"):** optional text shown next to its number (default font Rubik
  20px) with a text animation (default `fadeInRight`, 1.0s, 0s delay).
- The creator's own burned-in TikTok text stays visible. Viblo doesn't remove it.

## Global settings

| Setting | Options / default |
|---|---|
| Title | font, size (28px preview), bold, italic, align, text color, highlight color, emoji, stroke, drag |
| Video height | % of frame, default 80 |
| Background | hex color, default #2B2A2A |
| Enable Caption | auto captions with ~22 templates plus Random and Custom; font (default Bangers), size, stroke, background color, position (default Center), drag |
| Playback order | separate from ranking: Manual, Shuffle, or Sync All (play in rank order) |
| Number drag | enable drag and resize of the number column |

## Per-clip settings ("Video Rank N")

- **Source:** paste a TikTok, Instagram or YouTube link (viblo downloads it), or upload an MP4 up to 500 MB.
- **Trim:** start and end times, a volume slider, a timeline, and drag/reposition of the video.
- **Video Title:** label text and style (font, size, colors, stroke, emoji).
- **Number Appearance:** font (default Archivo Black) and stroke.
- **Size & Position:** top, right, left and bottom offsets for the video.
- **Voiceover:** enable, a script (typed or AI-written from Topic + Opening Hook), voice
  (e.g. "Alice - Clear, Engaging Educator"), tone (Professional, Casual, Energetic, Serious, ...),
  length (45s, 1m, 1m 20s), and an ending call to action ("Follow me for ...").
- **Animation & Transition:** text animation type, duration and delay, plus a video transition
  (default **No Transition**, with options like sliding doors).
- **Sound Effect:** pick from a library or upload, with a volume control.
- Rows can be reordered, deleted, and added with "Add More Video". You can save a draft or generate.

## The style in one line

A dark solid background, a big white title, a full-width clip, and a gold/white "1. 2. 3." column over
the clip. There are no transitions by default, plus optional captions and an optional AI voiceover.
It's deliberately minimal.

## How our rebuild maps to it

| Viblo | Ranked Vault |
|---|---|
| Paste TikTok link, viblo downloads | Claude shortlists on TikTok, and clips are saved with TikTok's own Save button (we don't scrape) |
| Title, background, video height | `title`, `background`, `video_height` in the spec |
| Number column, #1 gold | same look, drawn with our own fonts (Inter Black) |
| Per-clip Video Title | `label`, revealed with a slide-in when its clip plays |
| Playback order | `order`: countdown (default), countup, shuffle, or an explicit list |
| Captions with templates | word-group captions of our commentary (a Whisper option comes later) |
| AI voiceover with voice, tone, hook, CTA | free Kokoro voice with a hook, a per-clip line and an outro CTA |
| Transitions, sound effects | none by default; an optional hit sound between clips comes later |

**One difference on purpose:** viblo lets you post clips with no commentary. YouTube's reused-content
policy says compilations like that aren't eligible for monetization, so Ranked Vault keeps a short
original line (voice and caption) on every clip.

## The rest of viblo, tool by tool

Every tool below was opened on the trial and its inputs and settings recorded. Nothing was generated.
"AI-gen" means the output comes from a paid generative model, so rebuilding it means paying an API
or running a heavy open model.

### Shorts tools (editing real footage)

**Auto Clipping** (long video to vertical clips). Three steps: Upload, Instruction, Review.
- Upload: a YouTube link ("Download from URL") or a file. Tips: must have speech, 1 minute to 1.5 hours long.
- Instruction: "What clips do you want to create?" (up to 100 words, or "Use default": find 5 viral
  moments of 1-2 minutes each), plus an optional "Describe your video content" (100 words).
- "Find Viral Moments" analyzes for 3-5 minutes, then Review lists the clips, already reframed to
  vertical with captions, ready for the Simple Editor.
- How it likely works: transcribe the video, have an LLM score segments for hook and payoff, cut,
  face-track to crop to 9:16, and add captions.

**Simple Editor** (one clip to a finished Short). Six steps:
1. Upload: a link (YouTube, TikTok, Instagram) or a file (MP4, AVI, MOV, WMV up to 500 MB).
2. Style Subtitles: templates (Custom, Random, then about 22 presets). The presets include plain white
   bold, yellow glow, lime outline, black text on a yellow box, pink italic, gold serif, white with one
   word highlighted in blue, white with one word on a red box, red script, and blue outline. Settings:
   font, size, stroke, background color, scaling, and position.
3. Edit Subtitles: the auto transcript, editable line by line.
4. Edit Video: layout presets **Full Video, Split Screen, Streamer Blurred** (the clip over a blurred
   copy of itself), **Black Box** (the clip in a black frame), plus video configuration.
5. Edit Title: three title-card styles: black text on a white box, plain white text, white text on a black box.
6. Edit Watermark: upload a PNG or JPG, or pick a template (an @handle text, a Kick/Twitch-style badge, brand logos).

**AI Video Editor / Advance Editor** (a full timeline editor)
- Left rail: Media (Upload, AI Gen, Library, Assets), Import, Add Logo, Text, Shape, Properties,
  Animation & Transition, Volume, Subtitles, Record, Speech.
- A canvas preset (SHORTS/REELS), background color, a multi-track timeline, undo and redo, save as draft, and Render.

**Reframe Video**: upload 4s to 5 min of video. Model "Viblo Smart Reframe", choose the aspect ratio
(16:9 shown, plus 9:16 and others) and resolution (1080p). The subject is tracked so it stays in frame.

**Video Downloader**: paste a YouTube, Instagram or TikTok URL and get download links.

**Generate AI Voiceover**: a script (typed, from the Library, or uploaded) and a voice, then Generate.
The voice list (Adam, Alice, Bella, Bill, Brian, Callum, Charlie, Chris, Daniel, Eric, George, Harry,
Jessica, Laura, Liam, Lily, Matilda, River, Roger, Sarah, Will) is ElevenLabs' standard voice set,
so viblo resells ElevenLabs here.

### Script-to-video tools (AI-gen)

**Faceless Video**: one prompt or pasted script ("5 tech facts with voiceover"), with preset
categories History, Educational, Storytelling and Gaming. It makes an AI narrator, stock visuals and dynamic captions.

**Explainer Video**: a prompt, link or document, with visual styles Stickman Cartoon, 3D Papercraft,
Watercolor Chronicle and Editorial Motion Graphics. The output is structured scenes with voiceover and motion graphics.

**UGC Factory**: AI avatar "creator" videos for ads (digital actors reading a script).

### Generation tools (AI-gen)

- **AI Video Generator**: a prompt plus up to 9 images, 3 videos and 3 audio references. Models include
  Seedance 2.5 (4-30s, 480p-1080p), Kling, Veo, MiniMax, Grok Imagine and Wan. Options: bitrate, 1-4 videos,
  duration, aspect ratio, resolution, and Extend Video.
- **Cinema Studio**: scene direction with Film Setup, Camera, Color Palette and Lighting (each on Auto or set),
  up to 50 reference elements, #tags and @references, 1080p, 16:9, 5s, 1-4 outputs.
- **Image Generator / Image Editor / Relight / Canvas**: image models (Nano Banana Pro, GPT Image 2,
  Seedream, FLUX.2, Qwen, Ideogram), edits, relighting, and an infinite canvas for prompt-based editing.
- **Image Upscale / Video Upscale**: upscale to 2K-4K images, or video to 1080p-8K (ByteDance Upscale,
  "UGC" preset).
- **Supercomputer**: an agent workspace ("research, plan, and create") with project templates such as
  "Create a faceless YouTube short explaining AI history".

### Account and other

- **Library**: all your outputs grouped as Videos, Image, Voices, Projects and Draft.
- **Free Course: "The Blueprint: YouTube Shorts Success"**: 8 sections, 18 lectures, 2h 33m.
  Foundations, Mindset, Niche Mastery (with live niche scouting), the Shorts algorithm, Channel Setup
  (branding, description, warming up), Scaling (a Shorts framework), Content Theory, Monetization
  (YPP payouts, music royalties), and a bonus on hiring editors. **Worth Alex watching before cancelling.**
- **Viblo MCP**: connects viblo to Claude (Creator plan and up).
- Tutorial, Help Center, Discord and Affiliate links. Credits are one shared balance across every tool.

## What we rebuild, and in what order

| Order | Feature | Why | Cost to run |
|---|---|---|---|
| 1 | **Video Ranking** (done: layout, numbers, labels, order, captions, voice) | The core of Ranked Vault | Free |
| 2 | **Caption templates** (5-6 styles: white bold, yellow, word-highlight box, etc.) | The biggest visual upgrade, and it rotates styles to avoid the "template" look | Free |
| 3 | **Whisper transcription** of clip audio for real captions | Matches viblo's auto captions | Free (local) |
| 4 | **Simple Editor layouts**: Blurred, Black Box, Split Screen; title cards; watermark (@RankVault-Daily) | Gives variety between uploads | Free |
| 5 | **Clip download helper** (TikTok's own Save button where creators allow it) | Replaces viblo's link import within TikTok's terms | Free |
| 6 | **Voice options**: several Kokoro voices with tone presets, plus hook and CTA | Matches viblo's voiceover panel | Free |
| 7 | **Auto Clipping and Reframe** (transcribe, have Claude pick moments, crop to 9:16) | For a second channel built from long videos | Free (local) |
| Later / skip | Faceless and Explainer video, UGC avatars, AI video and image generation, upscaling | These are paid AI models. Rebuilding means paying an API (often more than viblo), and none of them is needed for a ranking channel | Paid |
