"""Generates the Ranked Vault profile picture (800x800) and banner (2560x1440)."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).parent
BLACK = "/usr/share/fonts/opentype/inter/InterDisplay-Black.otf"
XB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
GOLD = (255, 196, 42)
GOLD_D = (200, 140, 20)
BG1, BG2 = (14, 16, 26), (32, 26, 60)

def gradient(w, h):
    img = Image.new("RGB", (w, h), BG1)
    px = img.load()
    cx, cy, r = w / 2, h / 2, math.hypot(w, h) / 2
    for y in range(h):
        for x in range(0, w):
            t = min(math.hypot(x - cx, y - cy) / r, 1)
            px[x, y] = tuple(int(BG2[i] * (1 - t) + BG1[i] * t) for i in range(3))
    return img

def dial(draw, cx, cy, r, width):
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GOLD, width=width)
    for k in range(40):
        a = 2 * math.pi * k / 40
        r1 = r - width - (r * 0.07 if k % 5 == 0 else r * 0.035)
        r2 = r - width - r * 0.01
        draw.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a),
                   cx + r2 * math.cos(a), cy + r2 * math.sin(a)],
                  fill=GOLD if k % 5 == 0 else GOLD_D, width=max(2, width // 3))

def glow_text(img, xy, text, font, fill, anchor="mm", blur=18):
    g = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(g).text(xy, text, font=font, fill=fill + (170,), anchor=anchor)
    img.alpha_composite(g.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(img).text(xy, text, font=font, fill=fill, anchor=anchor)

# Profile picture
S = 800
av = gradient(S, S).convert("RGBA")
d = ImageDraw.Draw(av)
dial(d, S / 2, S / 2, 330, 18)
glow_text(av, (S / 2, S / 2 - 18), "RV", ImageFont.truetype(BLACK, 300), GOLD)
d = ImageDraw.Draw(av)
f = ImageFont.truetype(XB, 64)
d.rounded_rectangle([S / 2 - 120, S / 2 + 135, S / 2 + 120, S / 2 + 215], 40, fill=GOLD)
d.text((S / 2, S / 2 + 175), "TOP 5", font=f, fill=BG1, anchor="mm")
av.convert("RGB").save(OUT / "profile.png")

# Banner (safe area for all devices: 1546x423 centered)
W, H = 2560, 1440
bn = gradient(W, H).convert("RGBA")
d = ImageDraw.Draw(bn)
# faint big dial on the right, decorative
deco = Image.new("RGBA", (W, H), (0, 0, 0, 0))
dial(ImageDraw.Draw(deco), W / 2 + 1080, H / 2, 520, 14)
deco.putalpha(deco.getchannel('A').point(lambda v: v * 45 // 255))
bn.alpha_composite(deco)
d = ImageDraw.Draw(bn)
sx0, sy0 = (W - 1546) // 2, (H - 423) // 2
# ranking bars 5..1 at left of safe area
bar_x = sx0 + 10
for i, r in enumerate([5, 4, 3, 2, 1]):
    y = sy0 + 20 + i * 78
    length = 120 + (5 - r) * 45
    col = GOLD if r == 1 else (230, 230, 240)
    d.text((bar_x, y + 30), f"{r}", font=ImageFont.truetype(XB, 52), fill=col, anchor="lm")
    d.rounded_rectangle([bar_x + 50, y + 12, bar_x + 50 + length, y + 50], 14,
                        fill=GOLD if r == 1 else (70, 70, 100))
tx = sx0 + 520
glow_text(bn, (tx, sy0 + 150), "RANKED VAULT", ImageFont.truetype(BLACK, 150), GOLD, anchor="lm", blur=22)
d = ImageDraw.Draw(bn)
d.text((tx + 6, sy0 + 290), "DAILY TOP 5 RANKINGS OF THE INTERNET'S BEST MOMENTS",
       font=ImageFont.truetype(XB, 38), fill=(235, 235, 245), anchor="lm")
d.text((tx + 6, sy0 + 355), "New countdown every day", font=ImageFont.truetype(XB, 34),
       fill=GOLD_D, anchor="lm")
bn.convert("RGB").save(OUT / "banner.png", optimize=True)
print("ok")
