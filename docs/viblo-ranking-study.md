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

## Other viblo tools (not needed for the ranking channel)

Auto Clipping (long video to vertical clips), Simple Editor, AI Video Editor, AI Voiceover,
Faceless/Explainer video (script to video), Reframe, Upscale, image and video generators
(Kling, Seedance, Veo, etc.), Cinema Studio, UGC Factory, Canvas, Relight, Video Downloader
and an MCP server. Most are paid AI generation. Auto Clipping and Reframe are worth rebuilding
later if a second channel uses long videos.
