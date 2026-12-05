#!/usr/bin/env python3
# Mini clawd crew (subagent mascots) -> one RGB565 C header (src/anims/clawd_mini.h).
#
# Each mini is the canonical clawd (out/clawd_south.png) at 1:1 — no resampling,
# so the blocky silhouette stays crisp — with its own job prop drawn in code:
#   0 builder   yellow hard hat
#   1 explorer  magnifying glass held up in the right claw
#   2 dreamer   propeller beanie (the propeller spins)
#   3 radio     antenna with a blinking bulb
# The header also carries a plain 44x30 clawd for the usage view's icon.
# Every mini has a 4-frame walk cycle (alternating legs, a 1px bob, eyes looking
# the way it walks). Frames face right; the device mirrors them for walking left.
# Composited onto the device background, so the device just redraws in place.
#
#   python3 tools/pixellab/06_mini.py        (run from tools/pixellab or the repo root)
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
BG = (36, 39, 44)            # must match BG_R/G/B in include/config.h
SRC = os.path.join(HERE, "out/clawd_south.png")
OUT = os.path.join(HERE, "out/clawd_mini.h")
MONTAGE = os.path.join(HERE, "out/mini_montage.png")

W, H = 48, 46                # frame size; clawd body is 44x30
CX, CY = 1, 14               # clawd's top-left inside the frame (room for props above)
NCHAR, NFRAME = 4, 4

ORANGE = (213, 82, 56)
EYE = (0, 0, 0)


def to565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


def load_clawd():
    im = Image.open(SRC).convert("RGBA")
    im = im.crop(im.getbbox())
    assert im.size == (44, 30), im.size
    # Flatten PixelLab's tiny colour noise into a clean two-colour sprite.
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (EYE if r + g + b < 120 else ORANGE) + (255,)
    return im


BASE = load_clawd()
# Geometry of the 44x30 sprite (see the ASCII dump in the README of this folder):
#   head y0-6 (x7-36), eyes x11-14 / x29-32 at y3-6, arms y7-14 (x0-43),
#   belly y15-22, legs y23-29 at x7-10, 14-17, 26-29, 33-36.
LEGS = [(7, 10), (14, 17), (26, 29), (33, 36)]
EYES = [(11, 14), (29, 32)]


def clawd_frame(f):
    """Walk frame f (0..3): 1 and 3 lift alternate leg pairs and bob the body."""
    im = BASE.copy()
    d = ImageDraw.Draw(im)
    # eyes look forward (right): shift the 4x4 pupils 1px right
    for (x0, x1) in EYES:
        d.rectangle((x0, 3, x1, 6), fill=ORANGE)
        d.rectangle((x0 + 1, 3, x1 + 1, 6), fill=EYE)
        d.point((x1 + 1, 3), fill=(255, 255, 255))             # catchlight
    lifted = {1: (0, 2), 3: (1, 3)}.get(f, ())
    for i in lifted:                       # a lifted leg is 2px shorter
        x0, x1 = LEGS[i]
        d.rectangle((x0, 28, x1, 29), fill=(0, 0, 0, 0))
    bob = -1 if f in (1, 3) else 0
    return im, bob


def hard_hat(d, ox, oy, f):
    oy -= 1                                      # 1px gap above the eyes
    Y, Yd = (255, 196, 48), (205, 140, 20)
    d.rounded_rectangle((ox + 10, oy - 7, ox + 33, oy + 1), radius=4, fill=Y)
    d.rectangle((ox + 6, oy, ox + 37, oy + 2), fill=Y)           # brim
    d.rectangle((ox + 6, oy + 2, ox + 37, oy + 2), fill=Yd)      # brim underside
    d.rectangle((ox + 20, oy - 7, ox + 23, oy - 1), fill=Yd)     # centre ridge
    d.rectangle((ox + 13, oy - 4, ox + 15, oy - 3), fill=(255, 236, 160))  # shine


def magnifier(d, ox, oy, f):
    # held up in the right claw (x37-43 from y7), beside the head
    cx, cy = ox + 41, oy - 1
    d.rectangle((cx - 1, cy + 4, cx, oy + 7), fill=(90, 55, 30))             # handle
    d.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), fill=(205, 210, 218))         # rim 9x9
    d.arc((cx - 4, cy - 4, cx + 4, cy + 4), 0, 90, fill=(120, 124, 134))      # rim shade
    d.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=(130, 200, 240))         # glass
    d.point((cx - 1, cy - 1), fill=(255, 255, 255))                           # glint


def propeller(d, ox, oy, f):
    R, B = (220, 60, 60), (60, 110, 220)
    box = (ox + 11, oy - 6, ox + 32, oy + 6)
    d.pieslice(box, 180, 270, fill=R)
    d.pieslice(box, 270, 360, fill=B)
    d.rectangle((ox + 21, oy - 6, ox + 22, oy), fill=(240, 200, 60))   # centre seam
    d.rectangle((ox + 11, oy, ox + 32, oy + 1), fill=(240, 200, 60))   # band
    d.rectangle((ox + 21, oy - 10, ox + 22, oy - 6), fill=(90, 90, 96))  # stem
    half = (10, 3, 10, 3)[f]                                        # spinning blades
    d.rectangle((ox + 21 - half, oy - 12, ox + 22 + half, oy - 11), fill=(250, 214, 70))
    d.rectangle((ox + 21, oy - 13, ox + 22, oy - 12), fill=(200, 40, 40))   # hub


def antenna(d, ox, oy, f):
    d.line((ox + 21, oy - 1, ox + 21, oy - 7), fill=(150, 150, 160), width=2)
    lit = f in (0, 1)
    if lit:
        d.ellipse((ox + 18, oy - 13, ox + 25, oy - 6), fill=(60, 230, 120))
        d.rectangle((ox + 20, oy - 11, ox + 21, oy - 10), fill=(220, 255, 230))
    else:
        d.ellipse((ox + 18, oy - 13, ox + 25, oy - 6), fill=(70, 150, 95))
        d.ellipse((ox + 19, oy - 12, ox + 24, oy - 7), fill=(35, 100, 60))
        d.point((ox + 20, oy - 11), fill=(120, 190, 140))
    # radio waves pulse: 1 arc in frame 0, 2 nested arcs in frame 1
    wave = (90, 240, 140)
    for r in ((7,), (7, 10))[f] if lit else ():
        for sgn in (-1, 1):
            x = ox + 21 + (sgn * r if sgn < 0 else 1 + r)
            d.point([(x - sgn, oy - 12), (x, oy - 11), (x, oy - 10), (x, oy - 9), (x - sgn, oy - 8)],
                    fill=wave)


PROPS = [hard_hat, magnifier, propeller, antenna]


def render(ci, f):
    c = Image.new("RGBA", (W, H), BG + (255,))
    cl, bob = clawd_frame(f)
    ox, oy = CX, CY + 1 + bob          # +1 leaves room for the bob
    c.alpha_composite(cl, (ox, oy))
    PROPS[ci](ImageDraw.Draw(c), ox, oy, f)
    return c.convert("RGB")


frames = [[render(ci, f) for f in range(NFRAME)] for ci in range(NCHAR)]

# montage (4x upscale) for eyeballing
S = 4
mon = Image.new("RGB", (NFRAME * W * S, NCHAR * H * S), BG)
for ci in range(NCHAR):
    for f in range(NFRAME):
        mon.paste(frames[ci][f].resize((W * S, H * S), Image.NEAREST), (f * W * S, ci * H * S))
mon.save(MONTAGE)

with open(OUT, "w") as fh:
    fh.write(f"// mini clawd crew (subagent mascots): {NCHAR} characters x {NFRAME} walk frames, "
             f"{W}x{H}, RGB565, facing right.\n")
    fh.write("// Generated by: python3 tools/pixellab/06_mini.py (source out/clawd_south.png)\n")
    fh.write("#pragma once\n#include <Arduino.h>\n")
    fh.write(f"#define CLAWD_MINI_W {W}\n#define CLAWD_MINI_H {H}\n")
    fh.write(f"#define CLAWD_MINI_CHARS {NCHAR}\n#define CLAWD_MINI_FRAMES {NFRAME}\n")
    fh.write("static const uint16_t clawd_mini[CLAWD_MINI_CHARS][CLAWD_MINI_FRAMES]"
             "[CLAWD_MINI_W*CLAWD_MINI_H] = {\n")
    for ci in range(NCHAR):
        fh.write(" {\n")
        for f in range(NFRAME):
            px = frames[ci][f].load()
            vals = [to565(*px[x, y]) for y in range(H) for x in range(W)]
            fh.write("  {" + ",".join(f"0x{v:04X}" for v in vals) + "},\n")
        fh.write(" },\n")
    fh.write("};\n")

# Plain clawd (no prop, eyes centred) for the usage view's top-bar icon.
icon = Image.new("RGBA", BASE.size, BG + (255,))
icon.alpha_composite(BASE)
ipx = icon.convert("RGB").load()
with open(OUT, "a") as fh:
    fh.write(f"// plain clawd icon (usage view top bar): {BASE.width}x{BASE.height}, RGB565.\n")
    fh.write(f"#define CLAWD_ICON_W {BASE.width}\n#define CLAWD_ICON_H {BASE.height}\n")
    fh.write("static const uint16_t clawd_icon[CLAWD_ICON_W*CLAWD_ICON_H] = {")
    fh.write(",".join(f"0x{to565(*ipx[x, y]):04X}" for y in range(BASE.height) for x in range(BASE.width)))
    fh.write("};\n")

kb = NCHAR * NFRAME * W * H * 2 // 1024
print(f"wrote {OUT}  ({NCHAR}x{NFRAME} frames of {W}x{H}, ~{kb} KB flash)")
print(f"wrote {MONTAGE}")
