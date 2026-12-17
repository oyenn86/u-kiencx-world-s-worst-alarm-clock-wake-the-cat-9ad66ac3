"""World's Worst Alarm Clock: Wake the Cat.

Draws one caption-free cartoon with the Python standard library only:
a giant orange cat sleeps blissfully using a panicking alarm clock as
its pillow. The clock is squashed flat, bells bent yet still ringing,
arms flailing, while the cat dreams of fish. No text anywhere.

Writes a 1024x1024 PNG to /output/entry.png when that folder exists,
otherwise to ./entry.png for local testing.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2  # supersampling factor, downsampled for anti-aliasing
W = SIZE * SS

# Palette (R, G, B)
INK = (35, 32, 58)          # cartoon outline
WALL_TOP = (24, 33, 72)
WALL_BOT = (52, 64, 112)
FLOOR = (74, 51, 88)
MOON = (255, 238, 170)
STAR = (255, 246, 200)
BLANKET = (42, 157, 143)
BLANKET_DK = (31, 120, 110)
PILLOW = (255, 240, 214)
CAT = (245, 155, 60)
CAT_DK = (217, 119, 20)
CAT_CREAM = (255, 232, 199)
PINK = (244, 143, 177)
CLOCK = (230, 57, 70)
CLOCK_DK = (190, 40, 55)
FACE = (255, 243, 214)
GOLD = (255, 201, 60)
GOLD_DK = (232, 160, 32)
WHITE = (255, 255, 255)
SWEAT = (140, 220, 255)
DREAM = (214, 240, 255)
FISH = (90, 170, 230)
MEGA = (120, 130, 200)

buf = bytearray(W * W * 3)


def put(x, y, color):
    if 0 <= x < W and 0 <= y < W:
        i = (y * W + x) * 3
        buf[i:i + 3] = bytes(color)


def span(y, x0, x1, color):
    if y < 0 or y >= W:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def S(v):
    return int(round(v * SS))


def ellipse(cx, cy, rx, ry, color):
    cx, cy, rx, ry = S(cx), S(cy), S(rx), S(ry)
    for y in range(cy - ry, cy + ry + 1):
        t = (y - cy) / ry if ry else 0
        if abs(t) > 1:
            continue
        dx = int(rx * math.sqrt(1 - t * t))
        span(y, cx - dx, cx + dx, color)


def ellipse_out(cx, cy, rx, ry, color, w=7):
    ellipse(cx, cy, rx + w, ry + w, INK)
    ellipse(cx, cy, rx, ry, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def circle_out(cx, cy, r, color, w=7):
    ellipse_out(cx, cy, r, r, color, w)


def polygon(points, color):
    pts = [(S(x), S(y)) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(min(ys), max(ys) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(int(x1 + (y - y1) * (x2 - x1) / (y2 - y1)))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], color)


def thick_line(x1, y1, x2, y2, r, color):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist / max(2.0, r * 0.45)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)


def thick_line_out(x1, y1, x2, y2, r, color, w=6):
    thick_line(x1, y1, x2, y2, r + w, INK)
    thick_line(x1, y1, x2, y2, r, color)


def curve(p0, p1, p2, r, color, taper=0.0):
    """Quadratic Bezier stroke; taper shrinks the radius toward the end."""
    steps = 60
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        circle(x, y, max(1.5, r * (1 - taper * t)), color)


def curve_out(p0, p1, p2, r, color, w=6, taper=0.0):
    curve(p0, p1, p2, r + w, INK, taper)
    curve(p0, p1, p2, r, color, taper)


def arc(cx, cy, r, a0, a1, width, color):
    steps = max(8, int(abs(a1 - a0) * r / 4))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        circle(cx + r * math.cos(a), cy + r * math.sin(a), width, color)


def rounded_rect(x0, y0, x1, y1, r, color):
    for y in range(S(y0), S(y1) + 1):
        yy = y / SS
        inset = 0
        if yy < y0 + r:
            d = (y0 + r) - yy
            inset = r - math.sqrt(max(0, r * r - d * d))
        elif yy > y1 - r:
            d = yy - (y1 - r)
            inset = r - math.sqrt(max(0, r * r - d * d))
        span(y, S(x0 + inset), S(x1 - inset), color)


def rounded_rect_out(x0, y0, x1, y1, r, color, w=7):
    rounded_rect(x0 - w, y0 - w, x1 + w, y1 + w, r + w, INK)
    rounded_rect(x0, y0, x1, y1, r, color)


def star(cx, cy, r, color=STAR):
    polygon([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy),
             (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
             (cx - r * 0.28, cy + r * 0.28), (cx - r, cy),
             (cx - r * 0.28, cy - r * 0.28)], color)


def background():
    for y in range(W):
        t = y / W
        color = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                      for i in range(3))
        span(y, 0, W - 1, color)
    # floor
    for y in range(S(812), W):
        span(y, 0, W - 1, FLOOR)
    thick_line(0, 812, SIZE, 812, 5, INK)
    # round window with moon, top-left
    circle_out(138, 138, 92, (18, 26, 60), 9)
    circle(112, 112, 40, MOON)
    circle(132, 100, 36, (18, 26, 60))  # crescent bite
    for x, y, r in [(180, 90, 10), (196, 160, 8), (86, 186, 8), (160, 196, 6)]:
        star(x, y, r)
    for x, y, r in [(330, 80, 9), (920, 70, 10), (960, 300, 8), (70, 360, 8),
                    (880, 560, 7), (60, 600, 7)]:
        star(x, y, r)


def bed():
    # mattress and blanket the pair sprawls on
    rounded_rect_out(70, 716, 966, 848, 46, BLANKET, 8)
    rounded_rect(70, 716, 966, 772, 40, BLANKET_DK)
    for x in range(150, 940, 110):  # blanket stitch dots
        circle(x, 806, 9, BLANKET_DK)
    # squashed pillow under the clock
    ellipse_out(306, 716, 238, 58, PILLOW, 7)
    ellipse(306, 700, 210, 42, WHITE)


def clock():
    cx, cy = 298, 556
    # kicking legs first (behind body)
    thick_line_out(222, 696, 164, 768, 17, CLOCK_DK)
    ellipse_out(148, 780, 40, 22, INK, 4)          # shoe
    thick_line_out(384, 698, 458, 746, 17, CLOCK_DK)
    ellipse_out(482, 752, 42, 22, INK, 4)          # other shoe, mid-kick
    # flailing left arm, waving for help
    curve_out((142, 548), (74, 476), (72, 384), 19, CLOCK)
    circle_out(74, 362, 36, FACE, 6)               # glove hand
    circle_out(44, 336, 17, FACE, 5)               # thumb
    circle_out(76, 322, 18, FACE, 5)               # fingers
    circle_out(108, 336, 17, FACE, 5)
    # right arm shoving at the cat's paw
    curve_out((454, 568), (540, 548), (566, 470), 19, CLOCK)
    circle_out(572, 454, 32, FACE, 6)
    # bells, bent under the cat, still ringing
    ellipse_out(162, 400, 78, 52, GOLD, 7)
    ellipse_out(438, 400, 78, 52, GOLD, 7)
    thick_line(142, 376, 184, 418, 8, GOLD_DK)
    thick_line(418, 376, 460, 418, 8, GOLD_DK)
    # hammer between the bells, mid-swing
    thick_line_out(cx, 436, cx - 44, 364, 9, INK, 3)
    circle_out(cx - 52, 354, 24, GOLD, 6)
    # ringing motion arcs around both bells
    for bx, flip in [(162, -1), (438, 1)]:
        for r in (102, 136):
            a0 = math.radians(150 if flip < 0 else -60)
            a1 = math.radians(215 if flip < 0 else 5)
            arc(bx, 400, r, a0, a1, 7, GOLD)
    # squashed body and face
    ellipse_out(cx, cy, 196, 168, CLOCK, 9)
    ellipse_out(cx, cy + 6, 156, 130, FACE, 6)
    # hour ticks, no numerals (no text in the picture)
    for k in range(12):
        a = k * math.pi / 6
        x1 = cx + 132 * math.cos(a)
        y1 = cy + 6 + 108 * math.sin(a)
        x2 = cx + 146 * math.cos(a)
        y2 = cy + 6 + 120 * math.sin(a)
        thick_line(x1, y1, x2, y2, 6 if k % 3 else 9, INK)
    # hands pointing up in surrender, trembling
    thick_line(cx, cy + 6, cx - 58, cy - 74, 11, INK)
    thick_line(cx, cy + 6, cx + 66, cy - 60, 11, INK)
    circle(cx, cy + 6, 15, CLOCK)
    # bulging eyes staring up at the cat
    for ex in (cx - 74, cx + 74):
        ellipse_out(ex, cy - 44, 34, 40, WHITE, 6)
        circle(ex, cy - 62, 13, INK)
        circle(ex + 5, cy - 68, 5, WHITE)
    # raised panicked brows
    thick_line(cx - 112, cy - 104, cx - 44, cy - 88, 9, INK)
    thick_line(cx + 112, cy - 104, cx + 44, cy - 88, 9, INK)
    # screaming mouth
    ellipse_out(cx, cy + 78, 46, 38, (120, 30, 45), 6)
    ellipse(cx, cy + 94, 28, 18, PINK)
    # sweat drops flying off
    for x, y, r in [(104, 478, 15), (76, 552, 12), (506, 486, 14),
                    (532, 562, 11)]:
        if r:
            polygon([(x, y - r * 1.7), (x + r, y + r * 0.6),
                     (x - r, y + r * 0.6)], SWEAT)
            circle(x, y + r * 0.4, r * 0.92, SWEAT)


def cat():
    # tail curling around the right side, striped
    curve_out((880, 640), (990, 520), (936, 372), 42, CAT)
    for x, y in [(958, 560), (972, 472), (952, 398)]:
        thick_line(x - 34, y + 16, x + 30, y - 22, 13, CAT_DK)
    circle_out(932, 356, 46, CAT, 7)               # tail tip
    # huge body sprawled across the bed
    ellipse_out(702, 512, 298, 238, CAT, 9)
    ellipse(730, 576, 188, 138, CAT_CREAM)         # belly
    # back stripes
    for x, y, ln in [(560, 330, 66), (668, 306, 76), (776, 330, 66),
                      (862, 392, 54)]:
        curve((x, y), (x + 8, y + ln * 0.55), (x, y + ln), 13, CAT_DK)
    # hind paw kicked up in the air, toe beans showing
    curve_out((852, 640), (930, 660), (946, 756), 44, CAT)
    ellipse_out(946, 782, 56, 44, CAT, 7)
    ellipse(946, 790, 26, 18, PINK)
    for dx in (-32, 0, 32):
        circle(946 + dx, 752, 11, PINK)
    # head resting right on top of the clock
    hx, hy = 430, 272
    # ears
    polygon([(hx - 168, hy - 96), (hx - 196, hy - 226), (hx - 62, hy - 158)],
            INK)
    polygon([(hx - 156, hy - 104), (hx - 178, hy - 204), (hx - 76, hy - 150)],
            CAT)
    polygon([(hx - 148, hy - 118), (hx - 160, hy - 182), (hx - 96, hy - 144)],
            PINK)
    polygon([(hx + 168, hy - 96), (hx + 196, hy - 226), (hx + 62, hy - 158)],
            INK)
    polygon([(hx + 156, hy - 104), (hx + 178, hy - 204), (hx + 76, hy - 150)],
            CAT)
    polygon([(hx + 148, hy - 118), (hx + 160, hy - 182), (hx + 96, hy - 144)],
            PINK)
    ellipse_out(hx, hy, 196, 168, CAT, 9)
    # forehead stripes
    for dx in (-62, 0, 62):
        curve((hx + dx, hy - 158), (hx + dx, hy - 112), (hx + dx, hy - 82),
              11, CAT_DK)
    # cream muzzle
    ellipse(hx, hy + 74, 108, 74, CAT_CREAM)
    # blissfully closed eyes (happy arcs)
    arc(hx - 84, hy - 6, 42, math.radians(15), math.radians(165), 10, INK)
    arc(hx + 84, hy - 6, 42, math.radians(15), math.radians(165), 10, INK)
    # pink nose and contented smile
    polygon([(hx - 22, hy + 34), (hx + 22, hy + 34), (hx, hy + 58)], PINK)
    arc(hx - 26, hy + 52, 30, math.radians(20), math.radians(140), 8, INK)
    arc(hx + 26, hy + 52, 30, math.radians(40), math.radians(160), 8, INK)
    # rosy cheeks
    ellipse(hx - 138, hy + 52, 34, 20, PINK)
    ellipse(hx + 138, hy + 52, 34, 20, PINK)
    # whiskers
    for sgn in (-1, 1):
        for dy, tilt in [(-8, -16), (16, 2), (40, 20)]:
            thick_line(hx + sgn * 108, hy + 44 + dy,
                       hx + sgn * 216, hy + 44 + dy + tilt, 5, WHITE)
    # front paw draped down beside the clock, pinning its arm
    curve_out((592, 420), (624, 540), (580, 648), 46, CAT)
    ellipse_out(572, 676, 58, 46, CAT, 7)
    for dx in (-30, 0, 30):
        thick_line(572 + dx, 646, 572 + dx, 678, 6, CAT_DK)
    # second paw tucked under the chin like a pillow corner
    ellipse_out(238, 432, 62, 42, CAT, 7)
    for dx in (-26, 4):
        thick_line(238 + dx, 406, 238 + dx, 436, 6, CAT_DK)


def dream():
    # thought bubbles rising from the cat's head to a fish daydream
    circle_out(646, 196, 17, DREAM, 5)
    circle_out(694, 146, 26, DREAM, 5)
    ellipse_out(806, 108, 104, 74, DREAM, 6)
    # fish inside the bubble
    ellipse_out(796, 108, 52, 32, FISH, 5)
    polygon([(842, 108), (884, 76), (884, 140)], FISH)
    polygon([(842, 108), (884, 76), (884, 140)], FISH)
    circle(766, 98, 7, INK)
    arc(786, 108, 20, math.radians(-70), math.radians(70), 5, WHITE)
    for x, y in [(726, 76), (748, 140)]:
        circle_out(x, y, 9, WHITE, 4)


def megaphone():
    # the clock's megaphone, knocked to the floor, useless
    polygon([(96, 884), (96, 952), (216, 990), (216, 846)], INK)
    polygon([(104, 890), (104, 946), (208, 978), (208, 858)], MEGA)
    ellipse_out(216, 918, 20, 72, GOLD, 6)
    thick_line_out(140, 950, 140, 992, 11, INK, 3)
    # faint, failing sound arcs
    arc(252, 918, 44, math.radians(-50), math.radians(50), 6, GOLD)
    arc(252, 918, 78, math.radians(-42), math.radians(42), 5, GOLD_DK)


def downsample():
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            i = (y * SIZE + x) * 3
            for c in range(3):
                total = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3 + c
                    for dx in range(SS):
                        total += buf[base + dx * 3]
                out[i + c] = total // (SS * SS)
    return bytes(out)


def write_png(path, pixels):
    raw = bytearray()
    row = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw.extend(pixels[y * row:(y + 1) * row])

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    background()
    bed()
    clock()
    cat()
    dream()
    megaphone()
    pixels = downsample()
    target = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    size = write_png(target, pixels)
    print(f"wrote {target}: {SIZE}x{SIZE}, {size} bytes")


if __name__ == "__main__":
    main()
