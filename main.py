"""Cutest Cat Photo Contest — entry program (pure standard library).

Draws, with the Python standard library only — no third-party package,
no randomness, no network and no clock — a single picture of a tiny
blue-grey kitten sitting on a rug in warm afternoon light, looking
straight at you with huge round eyes, one front paw raised in a little
wave, a pink bow on one ear and a red toy fish waiting beside it. The
kitten is the whole point of the frame: big head, big eyes, nothing
crowded around it.

Writes ``entry.png`` (1024x1024, RGB) into ``$MAKEFUN_OUTPUT_DIR``
(default ``/output``).  Runs byte-identically every time: every
coordinate is a literal and the PNG is encoded by hand with fixed
zlib settings.  The picture is painted into one RGB bytearray with
per-row span fills (slice assignment, C speed), so it runs in seconds.

Lesson from the sibling cat and dog entries: the grading sandbox is a
bare python:3.13 image with NO network and NO Pillow, so this program
imports only ``math``, ``os``, ``struct`` and ``zlib``.
"""

import math
import os
import struct
import zlib

W = 1024        # final width / height
H = 1024
STRIDE = W * 3  # bytes per row

# The canvas: one RGB bytearray, row-major, top to bottom.
_buf = bytearray(W * H * 3)


def _c(r, g, b):
    return bytes((r, g, b))


WALL_TOP = _c(255, 236, 224)
WALL_BOT = _c(255, 214, 188)
SUN = _c(255, 216, 140)
SUN_INNER = _c(255, 230, 170)
DOT = _c(255, 205, 155)
FLOOR = _c(240, 196, 160)
FLOOR_LINE = _c(232, 180, 142)
RUG = _c(238, 196, 202)
RUG_INNER = _c(246, 214, 218)
SHADOW = _c(214, 172, 178)

FUR = _c(178, 192, 207)
FUR_DARK = _c(138, 156, 178)
FUR_LIGHT = _c(246, 242, 234)
EAR_INNER = _c(255, 178, 190)
EYE = _c(52, 40, 32)
WHITE = _c(255, 255, 255)
BLUSH = _c(255, 186, 198)
NOSE = _c(236, 118, 140)
BOW = _c(244, 114, 153)
BOW_DARK = _c(220, 80, 125)
WHISKER = _c(120, 105, 100)
FISH = _c(236, 108, 88)
FISH_DARK = _c(200, 80, 62)
HEART = _c(244, 114, 153)
PAD = _c(255, 178, 190)


def _span(y, x0, x1, rgb):
    """Fill pixels [x0, x1) on row y with the 3-byte colour rgb."""
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x1 <= x0:
        return
    i = y * STRIDE + x0 * 3
    _buf[i:i + (x1 - x0) * 3] = rgb * (x1 - x0)


def _rect(x0, y0, x1, y1, rgb):
    """Fill the axis-aligned rectangle [x0, x1) x [y0, y1)."""
    for y in range(max(0, y0), min(H, y1)):
        _span(y, x0, x1, rgb)


def _ellipse(cx, cy, rx, ry, rgb):
    """Fill an ellipse centred at (cx, cy) with radii rx, ry."""
    if rx <= 0 or ry <= 0:
        return
    y0 = max(0, int(math.ceil(cy - ry)))
    y1 = min(H, int(math.floor(cy + ry)) + 1)
    for y in range(y0, y1):
        dy = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
        _span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)) + 1, rgb)


def _disc(cx, cy, r, rgb):
    """Fill a disc of radius r (floats allowed) centred at (cx, cy)."""
    _ellipse(cx, cy, r, r, rgb)


def _poly(points, rgb):
    """Fill a polygon (even-odd scanline fill, y down)."""
    ys = [p[1] for p in points]
    y0 = max(0, min(ys))
    y1 = min(H, max(ys) + 1)
    n = len(points)
    for y in range(y0, y1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x0, yy0 = points[i]
            x1, yy1 = points[(i + 1) % n]
            if (yy0 <= yc < yy1) or (yy1 <= yc < yy0):
                t = (yc - yy0) / (yy1 - yy0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            _span(y, int(math.ceil(xs[k])), int(math.ceil(xs[k + 1])), rgb)


def _round_rect(x0, y0, x1, y1, r, rgb):
    """Fill a rectangle with corners rounded by radius r."""
    mid_y0 = y0 + r
    mid_y1 = y1 - r
    for y in range(max(0, y0), min(H, y1)):
        if y < mid_y0:
            t = (y + 0.5 - mid_y0) / r
            dx = r * math.sqrt(max(0.0, 1.0 - t * t))
            _span(y, int(math.ceil(x0 + r - dx)),
                  int(math.floor(x1 - r + dx)) + 1, rgb)
        elif y >= mid_y1:
            t = (y + 0.5 - mid_y1) / r
            dx = r * math.sqrt(max(0.0, 1.0 - t * t))
            _span(y, int(math.ceil(x0 + r - dx)),
                  int(math.floor(x1 - r + dx)) + 1, rgb)
        else:
            _span(y, x0, x1, rgb)


def _line(x0, y0, x1, y1, w, rgb):
    """Draw a thick line by stamping discs along the segment."""
    dx = x1 - x0
    dy = y1 - y0
    length = math.hypot(dx, dy)
    if length == 0:
        _disc(x0, y0, w / 2, rgb)
        return
    step = max(1.0, w / 3.0)
    n = int(length / step) + 1
    r = w / 2
    for i in range(n + 1):
        t = i / n
        _disc(int(round(x0 + dx * t)), int(round(y0 + dy * t)), r, rgb)


def _arc(cx, cy, rx, ry, start_deg, end_deg, w, rgb):
    """Draw a thick arc (angles in degrees, 0 = 3 o'clock, clockwise)."""
    a0 = math.radians(start_deg)
    a1 = math.radians(end_deg)
    if a1 <= a0:
        a1 += 2 * math.pi
    arc_len = max(rx, ry) * (a1 - a0)
    steps = max(8, int(arc_len / max(1.0, w / 3.0)))
    r = w / 2
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        _disc(int(round(cx + rx * math.cos(a))),
              int(round(cy + ry * math.sin(a))), r, rgb)


def _heart(cx, cy, size, rgb):
    """A small heart centred at (cx, cy): two discs + a triangle."""
    r = size // 2
    _disc(cx - r // 2, cy, r // 2, rgb)
    _disc(cx + r // 2, cy, r // 2, rgb)
    _poly([(cx - r, cy), (cx + r, cy), (cx, cy + size)], rgb)


def _background():
    # Vertical warm gradient, drawn row by row (deterministic).
    for y in range(H):
        t = y / (H - 1)
        col = bytes((
            int(WALL_TOP[0] + (WALL_BOT[0] - WALL_TOP[0]) * t),
            int(WALL_TOP[1] + (WALL_BOT[1] - WALL_TOP[1]) * t),
            int(WALL_TOP[2] + (WALL_BOT[2] - WALL_TOP[2]) * t),
        ))
        _span(y, 0, W, col)
    # Soft sun, top left.
    _disc(140, 140, 95, SUN)
    _disc(140, 140, 62, SUN_INNER)
    # Faint dots drifting down the wall.
    for (x, y, r) in [(300, 90, 10), (880, 110, 12), (760, 210, 8),
                      (180, 300, 9), (900, 330, 10), (120, 470, 8)]:
        _disc(x, y, r, DOT)
    # Wooden floor band.
    _rect(0, 800, W, H, FLOOR)
    _rect(0, 798, W, 802, FLOOR_LINE)
    _rect(0, 880, W, 884, FLOOR_LINE)
    _rect(0, 960, W, 964, FLOOR_LINE)
    # Round rug under the kitten.
    _ellipse(512, 925, 400, 92, RUG)
    _ellipse(512, 925, 330, 70, RUG_INNER)


def _tail():
    # Striped tail curling out from behind the body on the right, its
    # tip resting on the rug beside the kitten.
    _arc(700, 880, 130, 90, 300, 60, 46, FUR)
    _arc(700, 880, 130, 90, 330, 350, 46, FUR_DARK)
    _arc(700, 880, 130, 90, 10, 30, 46, FUR_DARK)
    _disc(806, 838, 24, FUR_LIGHT)


def _body():
    # Sitting body, big and round, with a cream chest patch.
    _ellipse(512, 800, 205, 170, FUR)
    _ellipse(512, 815, 115, 105, FUR_LIGHT)
    # Soft shadow under the body on the rug.
    _ellipse(512, 962, 225, 24, SHADOW)


def _ears():
    # Pointed ears (drawn before the head so the head covers the joint).
    _poly([(372, 330), (398, 210), (452, 315)], FUR)
    _poly([(572, 315), (626, 210), (652, 330)], FUR)
    # Pink inner ears.
    _poly([(392, 312), (404, 238), (432, 302)], EAR_INNER)
    _poly([(592, 302), (620, 238), (632, 312)], EAR_INNER)


def _head():
    cx, cy, r = 512, 470, 200
    # Head.
    _disc(cx, cy, r, FUR)
    # Forehead stripes: three short darker marks on top.
    _arc(cx, cy - 30, 60, 46, 250, 290, 10, FUR_DARK)
    _arc(cx, cy - 30, 92, 70, 255, 285, 10, FUR_DARK)
    _arc(cx, cy - 30, 28, 22, 250, 290, 8, FUR_DARK)
    # Cream muzzle patch.
    _ellipse(cx, cy + 108, 112, 66, FUR_LIGHT)
    # Blush.
    _ellipse(cx - 140, cy + 92, 32, 18, BLUSH)
    _ellipse(cx + 140, cy + 92, 32, 18, BLUSH)
    # Eyes: huge, round, glossy — the cuteness anchor.
    for ex in (cx - 82, cx + 82):
        _disc(ex, cy - 18, 46, EYE)
        _disc(ex - 15, cy - 36, 17, WHITE)
        _disc(ex + 26, cy + 6, 8, WHITE)
    # Nose: a small pink triangle.
    _poly([(cx - 22, cy + 58), (cx + 22, cy + 58), (cx, cy + 84)], NOSE)
    # Mouth: two small curves from the nose down to the chin.
    _arc(cx - 24, cy + 84, 24, 24, 10, 170, 4, FUR_DARK)
    _arc(cx + 24, cy + 84, 24, 24, 10, 170, 4, FUR_DARK)
    # Whiskers.
    for (x0, y0, x1, y1) in [(cx - 150, cy + 78, cx - 235, cy + 62),
                             (cx - 150, cy + 100, cx - 235, cy + 100),
                             (cx - 150, cy + 122, cx - 235, cy + 138),
                             (cx + 150, cy + 78, cx + 235, cy + 62),
                             (cx + 150, cy + 100, cx + 235, cy + 100),
                             (cx + 150, cy + 122, cx + 235, cy + 138)]:
        _line(x0, y0, x1, y1, 3, WHISKER)


def _bow():
    # A small pink bow on the right ear.
    bx, by = 640, 252
    _poly([(bx - 52, by - 22), (bx - 6, by), (bx - 52, by + 22)], BOW)
    _poly([(bx + 52, by - 22), (bx + 6, by), (bx + 52, by + 22)], BOW)
    _disc(bx, by, 12, BOW_DARK)


def _paws():
    # Left front paw resting on the rug in front of the body.
    _round_rect(418, 872, 512, 958, 36, FUR_DARK)
    _round_rect(420, 874, 510, 956, 34, FUR_LIGHT)
    # Toe lines on the resting paw.
    for x in (445, 468):
        _rect(x - 1, 926, x + 2, 952, FUR_DARK)
    # Raised right paw, waving hello: foreleg as a thick line out of the
    # body, paw as a rounded pad with pink toes, held up clear of the
    # body so the wave reads at a glance.
    _line(655, 815, 722, 700, 46, FUR)
    _ellipse(738, 660, 52, 58, FUR)
    _ellipse(738, 660, 40, 46, FUR_LIGHT)
    _disc(720, 618, 11, PAD)
    _disc(738, 610, 11, PAD)
    _disc(756, 618, 11, PAD)


def _fish():
    # The red toy fish waiting on the rug, bottom right.
    _ellipse(848, 928, 62, 30, FISH)
    _poly([(902, 928), (948, 900), (948, 956)], FISH_DARK)
    _disc(812, 920, 7, WHITE)
    _disc(812, 920, 4, EYE)
    _arc(848, 928, 34, 16, 200, 340, 4, FISH_DARK)


def draw():
    _background()
    _heart(255, 295, 46, HEART)
    _tail()
    _body()
    _ears()
    _head()
    _bow()
    _paws()
    _fish()


def _chunk(tag, data):
    """One PNG chunk: length + type + data + CRC32 (deterministic)."""
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def _png_bytes():
    """Encode the canvas as a PNG (colour type 2, RGB, 8 bit)."""
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none, on every row
        raw += _buf[y * STRIDE:(y + 1) * STRIDE]
    out = bytearray(b"\x89PNG\r\n\x1a\n")
    out += _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    out += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    out += _chunk(b"IEND", b"")
    return bytes(out)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    draw()
    with open(path, "wb") as f:
        f.write(_png_bytes())
    print("wrote", path)


if __name__ == "__main__":
    main()
