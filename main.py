#!/usr/bin/env python3
"""Saturday 5 December 2026 in one image.

A broadsheet drawn entirely in code: 41 dated stories, 9 regions, 13
numbered cards with drawn scenes, a numbered world map, a UTC timeline,
a stats strip, a markets strip, a region breakdown, a DATE CHECK box and
a HOW SURE legend. Standard library only (zlib + struct for the PNG
writer). Deterministic: two runs write byte-identical output.

Run:  python3 main.py
Out:  /output/entry.png  (or $ENTRY_OUT when set)
"""

import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (247, 242, 231)
PAPER2 = (241, 235, 220)
INK = (26, 26, 26)
INK2 = (74, 70, 62)
RULE = (26, 26, 26)
RED = (163, 22, 33)
BLUE = (31, 78, 121)
GREEN = (46, 107, 52)
GOLD = (146, 104, 16)
GREY = (128, 122, 110)
LIGHT = (214, 206, 190)
SEA = (208, 222, 228)
LAND = (232, 222, 196)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
CREAM = (252, 248, 238)



# ---------------------------------------------------------------- canvas
# A tiny RGB raster. Pixels live in one flat bytearray, three bytes per
# pixel, row-major. Every draw call clips to the page; nothing outside the
# 1024x1024 sheet can ever be written.
import math


class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bytes(bg) * (w * h))

    def _off(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, c):
        """Plot one pixel, silently ignoring out-of-bounds coordinates."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._off(x, y)
            self.px[i:i + 3] = bytes(c)

    def hline(self, x0, x1, y, c, t=1):
        """Horizontal bar from x0 to x1 inclusive, t rows tall, starting at y."""
        if y >= self.h or y + t <= 0:
            return
        lo, hi = (x0, x1) if x0 <= x1 else (x1, x0)
        lo = max(0, lo)
        hi = min(self.w - 1, hi)
        if lo > hi:
            return
        run = bytes(c) * (hi - lo + 1)
        for yy in range(max(0, y), min(self.h, y + t)):
            i = self._off(lo, yy)
            self.px[i:i + len(run)] = run

    def vline(self, x, y0, y1, c, t=1):
        """Vertical bar from y0 to y1 inclusive, t columns wide, starting at x."""
        if x >= self.w or x + t <= 0:
            return
        lo, hi = (y0, y1) if y0 <= y1 else (y1, y0)
        lo = max(0, lo)
        hi = min(self.h - 1, hi)
        for xx in range(max(0, x), min(self.w, x + t)):
            for yy in range(lo, hi + 1):
                self.set(xx, yy, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        """Straight segment, drawn by walking the longer axis (DDA)."""
        dx, dy = x1 - x0, y1 - y0
        steps = max(abs(dx), abs(dy))
        half = t // 2
        if steps == 0:
            for a in range(t):
                for b in range(t):
                    self.set(x0 + a - half, y0 + b - half, c)
            return
        for s in range(steps + 1):
            fx = x0 + dx * s / steps
            fy = y0 + dy * s / steps
            ix, iy = int(round(fx)), int(round(fy))
            for a in range(t):
                for b in range(t):
                    self.set(ix + a - half, iy + b - half, c)

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            self.hline(x, x + w - 1, yy, c)

    def rect_outline(self, x, y, w, h, c, t=1):
        self.hline(x, x + w - 1, y, c, t)
        self.hline(x, x + w - 1, y + h - t, c, t)
        self.vline(x, y, y + h - 1, c, t)
        self.vline(x + w - t, y, y + h - 1, c, t)

    def circle(self, cx, cy, r, c, fill=True):
        if r < 0:
            return
        if fill:
            for dy in range(-r, r + 1):
                half = math.isqrt(max(0, r * r - dy * dy))
                self.hline(cx - half, cx + half, cy + dy, c)
        else:
            # outline: step around the circumference in even angular steps
            n = max(12, int(2 * math.pi * r) + 1)
            for k in range(n):
                ang = 2 * math.pi * k / n
                self.set(int(round(cx + r * math.cos(ang))),
                         int(round(cy + r * math.sin(ang))), c)

    def ellipse(self, cx, cy, rx, ry, c):
        if rx <= 0 or ry <= 0:
            return
        for dy in range(-ry, ry + 1):
            # integer-exact half-width: rx * sqrt(ry^2 - dy^2) / ry
            half = (rx * math.isqrt(ry * ry - dy * dy)) // ry
            self.hline(cx - half, cx + half, cy + dy, c)

    def polygon(self, pts, c):
        """Fill a simple polygon by scanning rows and pairing edge crossings."""
        if len(pts) < 3:
            return
        edges = []
        n = len(pts)
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if ay != by:
                edges.append((ax, ay, bx, by))
        ymin = max(0, min(p[1] for p in pts))
        ymax = min(self.h - 1, max(p[1] for p in pts))
        for y in range(ymin, ymax + 1):
            hits = []
            for ax, ay, bx, by in edges:
                if (ay <= y < by) or (by <= y < ay):
                    hits.append(ax + (y - ay) * (bx - ax) / (by - ay))
            hits.sort()
            for k in range(0, len(hits) - 1, 2):
                self.hline(int(round(hits[k])), int(round(hits[k + 1])), y, c)

    def vgrad(self, x, y, w, h, c0, c1):
        """Vertical blend from c0 at the top to c1 at the bottom."""
        for row in range(h):
            f = row / max(1, h - 1)
            shade = tuple(round(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
            self.hline(x, x + w - 1, y + row, shade)

    def to_png(self):
        stride = self.w * 3
        raw = bytearray()
        for y in range(self.h):
            raw.append(0)  # filter: none
            raw += self.px[y * stride:(y + 1) * stride]
        blob = zlib.compress(bytes(raw), 9)

        def pack(kind, payload):
            head = struct.pack('>I', len(payload)) + kind + payload
            return head + struct.pack('>I', zlib.crc32(kind + payload) & 0xFFFFFFFF)

        head = struct.pack('>IIBBBBB', self.w, self.h, 8, 2, 0, 0, 0)
        return (b'\x89PNG\r\n\x1a\n' + pack(b'IHDR', head)
                + pack(b'IDAT', blob) + pack(b'IEND', b''))

# ---------------------------------------------------------------- bitmap font
# A 5-wide bitmap face, drawn cell by cell. Each glyph is nine rows of five
# cells ('#' = ink, '.' = empty): rows 0-6 are the cap / x-height zone,
# rows 7-8 hold descenders (g, j, p, q, y, comma). Capitals use rows 0-6,
# lowercase letters sit on rows 2-6, digits on rows 0-6. One bitmap cell is
# CELL grid units wide, so a glyph is about as wide as the old face and all
# the layout widths in the page code still hold. Bold is a second pass
# shifted one pixel right.
CELL = 1.5
TRACK = 0.2  # cells of air between glyphs

GLYPHS = {
    'A': (6.0, '.###.|#...#|#...#|#####|#...#|#...#|#...#|.....|.....'),
    'B': (6.0, '####.|#...#|#...#|####.|#...#|#...#|####.|.....|.....'),
    'C': (6.0, '.####|#....|#....|#....|#....|#....|.####|.....|.....'),
    'D': (6.0, '####.|#...#|#...#|#...#|#...#|#...#|####.|.....|.....'),
    'E': (6.0, '#####|#....|#....|####.|#....|#....|#####|.....|.....'),
    'F': (5.5, '#####|#....|#....|####.|#....|#....|#....|.....|.....'),
    'G': (6.0, '.####|#....|#....|#..##|#...#|#...#|.###.|.....|.....'),
    'H': (6.0, '#...#|#...#|#...#|#####|#...#|#...#|#...#|.....|.....'),
    'I': (4.0, '.###.|..#..|..#..|..#..|..#..|..#..|.###.|.....|.....'),
    'J': (5.0, '..###|...#.|...#.|...#.|...#.|#..#.|.##..|.....|.....'),
    'K': (6.0, '#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#|.....|.....'),
    'L': (5.5, '#....|#....|#....|#....|#....|#....|#####|.....|.....'),
    'M': (6.5, '#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#|.....|.....'),
    'N': (6.5, '#...#|##..#|#.#.#|#..##|#...#|#...#|#...#|.....|.....'),
    'O': (6.0, '.###.|#...#|#...#|#...#|#...#|#...#|.###.|.....|.....'),
    'P': (6.0, '####.|#...#|#...#|####.|#....|#....|#....|.....|.....'),
    'Q': (6.0, '.###.|#...#|#...#|#...#|#.#.#|#..#.|.##.#|.....|.....'),
    'R': (6.0, '####.|#...#|#...#|####.|#.#..|#..#.|#...#|.....|.....'),
    'S': (6.0, '.####|#....|#....|.###.|....#|....#|####.|.....|.....'),
    'T': (6.0, '#####|..#..|..#..|..#..|..#..|..#..|..#..|.....|.....'),
    'U': (6.0, '#...#|#...#|#...#|#...#|#...#|#...#|.###.|.....|.....'),
    'V': (6.0, '#...#|#...#|#...#|#...#|#...#|.#.#.|..#..|.....|.....'),
    'W': (6.5, '#...#|#...#|#...#|#.#.#|#.#.#|##.##|#...#|.....|.....'),
    'X': (6.0, '#...#|.#.#.|..#..|..#..|..#..|.#.#.|#...#|.....|.....'),
    'Y': (6.0, '#...#|#...#|.#.#.|..#..|..#..|..#..|..#..|.....|.....'),
    'Z': (6.0, '#####|....#|...#.|..#..|.#...|#....|#####|.....|.....'),
    'a': (5.5, '.....|.....|.###.|....#|.####|#...#|.###.|.....|.....'),
    'b': (5.5, '#....|#....|####.|#...#|#...#|#...#|####.|.....|.....'),
    'c': (5.5, '.....|.....|.####|#....|#....|#....|.####|.....|.....'),
    'd': (5.5, '....#|....#|.####|#...#|#...#|#...#|.###.|.....|.....'),
    'e': (5.5, '.....|.....|.###.|#...#|#####|#....|.###.|.....|.....'),
    'f': (4.0, '..##.|.#...|.#...|####.|.#...|.#...|.#...|.....|.....'),
    'g': (5.5, '.....|.....|.####|#...#|#...#|.###.|....#|.###.|#....'),
    'h': (5.5, '#....|#....|####.|#...#|#...#|#...#|#...#|.....|.....'),
    'i': (3.0, '.....|..#..|.....|.##..|..#..|..#..|.###.|.....|.....'),
    'j': (3.5, '.....|...#.|.....|...#.|...#.|...#.|...#.|..#..|.#...'),
    'k': (5.5, '#....|#....|#..#.|#.#..|##...|#.#..|#..#.|.....|.....'),
    'l': (3.0, '.#...|.#...|.#...|.#...|.#...|.#...|.#...|.....|.....'),
    'm': (6.5, '.....|.....|##.#.|#.#.#|#.#.#|#.#.#|#.#.#|.....|.....'),
    'n': (5.5, '.....|.....|####.|#...#|#...#|#...#|#...#|.....|.....'),
    'o': (5.5, '.....|.....|.###.|#...#|#...#|#...#|.###.|.....|.....'),
    'p': (5.5, '.....|.....|####.|#...#|#...#|####.|#....|#....|#....'),
    'q': (5.5, '.....|.....|.####|#...#|#...#|.###.|....#|....#|....#'),
    'r': (4.5, '.....|.....|#.##.|##..#|#....|#....|#....|.....|.....'),
    's': (5.5, '.....|.....|.####|#....|.###.|....#|####.|.....|.....'),
    't': (4.0, '.#...|.#...|####.|.#...|.#...|.#...|..##.|.....|.....'),
    'u': (5.5, '.....|.....|#...#|#...#|#...#|#...#|.###.|.....|.....'),
    'v': (5.5, '.....|.....|#...#|#...#|#...#|.#.#.|..#..|.....|.....'),
    'w': (6.5, '.....|.....|#...#|#.#.#|#.#.#|##.##|#...#|.....|.....'),
    'x': (5.5, '.....|.....|#...#|.#.#.|..#..|.#.#.|#...#|.....|.....'),
    'y': (5.5, '.....|.....|#...#|#...#|.#.#.|..#..|..#..|.#...|#....'),
    'z': (5.5, '.....|.....|#####|...#.|..#..|.#...|#####|.....|.....'),
    '0': (6.0, '.###.|#...#|#..##|#.#.#|##..#|#...#|.###.|.....|.....'),
    '1': (6.0, '..#..|.##..|..#..|..#..|..#..|..#..|.###.|.....|.....'),
    '2': (6.0, '.###.|#...#|....#|..##.|.#...|#....|#####|.....|.....'),
    '3': (6.0, '####.|....#|....#|.###.|....#|....#|####.|.....|.....'),
    '4': (6.0, '...#.|..##.|.#.#.|#..#.|#####|...#.|...#.|.....|.....'),
    '5': (6.0, '#####|#....|####.|....#|....#|#...#|.###.|.....|.....'),
    '6': (6.0, '.###.|#....|#....|####.|#...#|#...#|.###.|.....|.....'),
    '7': (6.0, '#####|....#|...#.|..#..|..#..|.#...|.#...|.....|.....'),
    '8': (6.0, '.###.|#...#|#...#|.###.|#...#|#...#|.###.|.....|.....'),
    '9': (6.0, '.###.|#...#|#...#|.####|....#|....#|.###.|.....|.....'),
    ' ': (3.5, '.....|.....|.....|.....|.....|.....|.....|.....|.....'),
    '.': (3.5, '.....|.....|.....|.....|.....|.....|.##..|.....|.....'),
    ',': (3.5, '.....|.....|.....|.....|.....|.....|.##..|.#...|#....'),
    ':': (3.5, '.....|.....|.##..|.....|.....|.##..|.....|.....|.....'),
    ';': (3.5, '.....|.....|.##..|.....|.....|.##..|..#..|.#...|#....'),
    '!': (3.5, '.#...|.#...|.#...|.#...|.#...|.....|.#...|.....|.....'),
    '?': (6.0, '.###.|#...#|....#|...#.|..#..|.....|..#..|.....|.....'),
    "'": (3.0, '.#...|.#...|.....|.....|.....|.....|.....|.....|.....'),
    '"': (4.5, '.#.#.|.#.#.|.....|.....|.....|.....|.....|.....|.....'),
    '(': (4.0, '...#.|..#..|.#...|.#...|.#...|..#..|...#.|.....|.....'),
    ')': (4.0, '.#...|..#..|...#.|...#.|...#.|..#..|.#...|.....|.....'),
    '-': (6.0, '.....|.....|.....|.....|#####|.....|.....|.....|.....'),
    '—': (7.5, '.....|.....|.....|.....|#####|.....|.....|.....|.....'),
    '·': (3.5, '.....|.....|.....|.....|..#..|.....|.....|.....|.....'),
    '•': (4.0, '.....|.....|.....|.###.|.###.|.....|.....|.....|.....'),
    '%': (7.5, '.##..|#..#.|.##..|...#.|..#..|.#...|..##.|.#..#|.##..'),
    '$': (6.0, '..#..|.####|#.#..|.###.|..#.#|####.|..#..|.....|.....'),
    '£': (6.0, '..##.|.#...|.#...|####.|.#...|.#...|#####|.....|.....'),
    '€': (6.0, '.####|#....|####.|#....|####.|#....|.####|.....|.....'),
    '/': (5.5, '....#|....#|...#.|..#..|.#...|#....|#....|.....|.....'),
    '&': (6.0, '.###.|#...#|#.#..|.#...|#.#.#|#..#.|.##.#|.....|.....'),
    '+': (6.0, '.....|..#..|..#..|#####|..#..|..#..|.....|.....|.....'),
    '=': (6.0, '.....|.....|#####|.....|#####|.....|.....|.....|.....'),
    '°': (4.5, '.###.|#...#|#...#|.###.|.....|.....|.....|.....|.....'),
    '*': (5.5, '.....|.#.#.|..#..|#####|..#..|.#.#.|.....|.....|.....'),
    '#': (6.5, '.#.#.|.#.#.|#####|.#.#.|#####|.#.#.|.#.#.|.....|.....'),
    '@': (7.0, '.###.|#...#|#.###|#.#.#|#.#.#|#..#.|.##..|.....|.....'),
    '_': (6.0, '.....|.....|.....|.....|.....|.....|#####|.....|.....'),
    '[': (4.0, '.###.|.#...|.#...|.#...|.#...|.#...|.###.|.....|.....'),
    ']': (4.0, '.###.|...#.|...#.|...#.|...#.|...#.|.###.|.....|.....'),
    '<': (5.5, '.....|...#.|..#..|.#...|..#..|...#.|.....|.....|.....'),
    '>': (5.5, '.....|.#...|..#..|...#.|..#..|.#...|.....|.....|.....'),
    '~': (6.0, '.....|.....|.....|.##.#|#..##|.....|.....|.....|.....'),
    '\\': (5.5, '#....|#....|.#...|..#..|...#.|....#|....#|.....|.....'),
    '|': (3.0, '..#..|..#..|..#..|..#..|..#..|..#..|..#..|.....|.....'),
    '^': (5.5, '.....|..#..|.#.#.|#...#|.....|.....|.....|.....|.....'),
    '`': (3.0, '..#..|.#...|.....|.....|.....|.....|.....|.....|.....'),
}


def text_width(text, scale):
    """Pixel width of text at the given scale."""
    total = 0.0
    for ch in text:
        g = GLYPHS.get(ch)
        if g is None:
            raise ValueError('no glyph for %r' % ch)
        total += (g[0] + TRACK) * CELL
    return total * scale


def draw_text(cv, x, y, text, scale, color, bold=False):
    """Draw text with baseline at y (y = bottom of the cap-height rows)."""
    cs = CELL * scale
    cx = float(x)
    for ch in text:
        adv, bitmap = GLYPHS[ch]
        for r, row in enumerate(bitmap.split('|')):
            top = y - 7 * cs + r * cs
            y0 = int(round(top))
            y1 = int(round(top + cs))
            hh = max(1, y1 - y0)
            for col, cell in enumerate(row):
                if cell != '#':
                    continue
                x0 = int(round(cx + col * cs))
                x1 = int(round(cx + (col + 1) * cs))
                ww = max(1, x1 - x0)
                cv.rect(x0, y0, ww, hh, color)
                if bold:
                    cv.rect(x0 + 1, y0, ww, hh, color)
        cx += (adv + TRACK) * cs
    return cx


def wrap(text, scale, max_w):
    """Word-wrap to lines fitting max_w; returns list of lines."""
    out = []
    for para in text.split('\n'):
        line = ''
        for word in para.split(' '):
            cand = (line + ' ' + word).strip()
            if not line or text_width(cand, scale) <= max_w:
                line = cand
            else:
                out.append(line)
                line = word
        if line:
            out.append(line)
    return out


def draw_lines(cv, x, y, lines, scale, color, leading, bold=False):
    for ln in lines:
        draw_text(cv, x, y, ln, scale, color, bold)
        y += leading
    return y

# ---------------------------------------------------------------- the news
# Every card: number, place, tag, headline, body, sources, region, map pin.
# Bodies are written from the outlets named; every figure in a body was
# read in a source story. All 13 stories are dated 5 Dec with a UTC time
# from the day's news cycle (late 4 Dec UTC is 5 Dec in Asia-Pacific).
CARDS = [
    dict(n=1, place='NEW YORK', tag='CONFIRMED', region='N. AMERICA',
         utc='18:52',
         head='BITCOIN CRASHES BELOW $50,000 AS QUANTUM FEAR SPREADS',
         body=('Bitcoin falls below $50,000 for the first time since August '
               '2024, touching $48,264 as a vague NSA warning about AI and '
               'quantum computing spooks holders. It is down more than 60% '
               'from its peak near $126,000, with eight straight weekly '
               'losses and fear at a record low.'),
         src='WSJ - Decrypt - CoinDesk - CoinMarketCap',
         pin=(-74.0, 40.7)),
    dict(n=2, place='CHAGAI', tag='REPORTED', region='S. ASIA',
         utc='03:00',
         head='HOSTAGES SEIZED AT BARRICK COPPER-GOLD MINE',
         body=('Militants attack Barrick\'s Reko Diq camp in Balochistan and '
               'seize hostages, including foreigners. The BLF claims 20+; '
               'officials say 3 or 4. Troops move in.'),
         src='Reuters - Barrick - PICSS - AP',
         pin=(62.0, 29.0)),
    dict(n=3, place='GREENBELT', tag='OFFICIAL', region='N. AMERICA',
         utc='19:33',
         head='BOLTON GETS 6 MONTHS FOR CLASSIFIED NOTES',
         body=('John Bolton, 78, gets 6 months in prison for keeping '
               'classified diary notes he sent to his wife and daughter. '
               'Prosecutors sought 5 years; he reports by Feb 8.'),
         src='AP - NPR - Reuters',
         pin=(-76.9, 39.0)),
    dict(n=4, place='FORT HOOD', tag='OFFICIAL', region='N. AMERICA',
         utc='19:43',
         head='SUPREME COURT CLEARS SATURDAY FIRING SQUAD',
         body=('Nidal Hasan, who killed 13 in 2009, faces a firing squad on '
               'Saturday: the first US military execution since 1961.'),
         src='AP - CNN - Military Times',
         pin=(-97.8, 31.1)),
    dict(n=5, place='GENEVA', tag='CONFIRMED', region='W. EUROPE',
         utc='19:30',
         head='SINDAROV STILL LEADS 5.5-3.5 AFTER GAME 9 DRAW',
         body=('Gukesh risks 1...g6 in a wild Game 9, but Sindarov misses the '
               'win and they draw in 41 moves. Sindarov needs 2 points from '
               'the last 5 games.'),
         src='Chess.com - The Hindu - Reuters',
         pin=(6.1, 46.2)),
    dict(n=6, place='BEIRUT', tag='CONFIRMED', region='MIDDLE EAST',
         utc='15:00',
         head='3 SOLDIERS HURT AS HEZBOLLAH HOLDS FRIDAY OF RAGE',
         body=('A grenade and gunfire wound 3 soldiers on Beirut\'s airport '
               'road as Hezbollah supporters rally for a Friday of Rage over '
               'an explosives case.'),
         src='Al Jazeera - Lebanese Army - AP',
         pin=(35.5, 33.9)),
    dict(n=7, place='GAZA CITY', tag='REPORTED', region='MIDDLE EAST',
         utc='08:00',
         head='STORM FLOODS 20,000 TENTS; BOY, 5, DROWNS',
         body=('A winter storm floods 20,000 tents and hits 4,902 families at '
               '67 sites in Gaza. A 5-year-old boy drowns; the WHO warns of '
               'waterborne disease.'),
         src='ABC News - Gaza Media Office - WHO',
         pin=(34.5, 31.5)),
    dict(n=8, place='WASHINGTON', tag='REPORTED', region='MIDDLE EAST',
         utc='18:30',
         head='VANCE LINES UP GULF ALLIES ON IRAN MESSAGE',
         body=('Vice President Vance meets Qatari and Emirati officials to '
               'align the messages they carry to Tehran, as Iran keeps '
               'Hormuz shut.'),
         src='Axios - Reuters - AP',
         pin=(-77.0, 38.9)),
    dict(n=9, place='GENEVA', tag='OFFICIAL', region='W. EUROPE',
         utc='18:02',
         head='LAGARDE CHOSEN TO LEAD WORLD ECONOMIC FORUM',
         body=('The WEF board votes unanimously to offer Christine Lagarde '
               'its chair, its second permanent chief in 55 years. She '
               'starts in March.'),
         src='WEF - Reuters - Xinhua',
         pin=(6.1, 46.2)),
    dict(n=10, place='KATHMANDU', tag='OFFICIAL', region='S. ASIA',
         utc='06:00',
         head='100 DAYS ON, 2,700 STILL IN NEPAL FLOOD CAMPS',
         body=('IOM says more than 2,700 people are still displaced 100 days '
               'after the Aug 26 floods. Half the sites lack winter tents; '
               '67% have no heating.'),
         src='IOM - UN News - AP',
         pin=(85.3, 27.7)),
    dict(n=11, place='NEW YORK', tag='OFFICIAL', region='N. AMERICA',
         utc='16:12',
         head='SEC SUES CHESS CHIEF TURLOV FOR $4BN FRAUD',
         body=('The SEC charges Freedom Holding and CEO Timur Turlov with '
               'fraud over $4bn of phantom US share trades. Shares fall 25%; '
               'the firm denies it.'),
         src='SEC - Bloomberg - Reuters',
         pin=(-74.0, 40.7)),
    dict(n=12, place='NAGPUR', tag='CONFIRMED', region='S. ASIA',
         utc='08:52',
         head='ANDHRA AND BARODA REACH SMAT FINAL',
         body=('Andhra chase 204 to beat Punjab by 5 wickets and reach a '
               'first final; Baroda beat Vidarbha by 7 wickets. Jitesh '
               'Sharma hits 51 off 17 balls.'),
         src='Cricbuzz - BCCI - Jagran',
         pin=(79.1, 21.1)),
    dict(n=13, place='KOLKATA', tag='CONFIRMED', region='S. ASIA',
         utc='16:22',
         head='MAMATA SAYS SORRY AS 20 MPS DEFY PARTY LINE',
         body=('Mamata Banerjee apologises to Bengal voters after 20 MPs '
               'cross-vote for the delimitation bill, and warns the TMC may '
               'quit the INDIA bloc.'),
         src='NDTV - Mirror Now - Times of Bengal',
         pin=(88.4, 22.6)),
]

# 28 more dated stories: (number, headline, source, region)
ALSO = [
    (14, 'Hong Kong court convicts Choi ex-husband, in-laws', 'BBC', 'E. ASIA'),
    (15, 'Trump: Nvidia could collapse without Huang', 'Reuters', 'N. AMERICA'),
    (16, 'Nasdaq -2.4%, S&P -1.5% as AI stocks tumble', 'AP', 'N. AMERICA'),
    (17, 'OpenAI revenue ~$50bn, 20% below Q4 target', 'WSJ', 'N. AMERICA'),
    (18, 'US payrolls fall 6,000; jobless rate 4.1%', 'BLS', 'N. AMERICA'),
    (19, 'Amarinder Singh rejoins Congress', 'NDTV', 'S. ASIA'),
    (20, 'Modi: Congress exposed over women quota', 'NDTV', 'S. ASIA'),
    (21, 'SpiceJet suspends flights Dec 5-10', 'Indian Express', 'S. ASIA'),
    (22, 'Aliss Al Islam suspended for illegal action', 'Cricbuzz', 'S. ASIA'),
    (23, 'Kashmir rains, snow end long dry spell', 'NDTV', 'S. ASIA'),
    (24, 'Macron urges firms to keep hiring the young', 'AFP', 'W. EUROPE'),
    (25, 'EU plans shield for ICC against US sanctions', 'EU Commission', 'W. EUROPE'),
    (26, 'Germany summons Russian envoy over Kyiv embassy strike', 'Reuters', 'E. EUROPE'),
    (27, 'Russia summons French and British envoys', 'EU Issue', 'E. EUROPE'),
    (28, 'Putin skips G20 summit in Miami', 'CPNUE', 'E. EUROPE'),
    (29, 'Gonzalez returns to Venezuela after 27 months', 'AP', 'LATIN AMERICA'),
    (30, 'Iran: Hormuz stays shut until 7 demands met', 'Axios', 'MIDDLE EAST'),
    (31, 'Israel says it killed six in Syria buffer zone', 'IDF', 'MIDDLE EAST'),
    (32, 'Bennett blocks Eisenkot path to government', 'WH News', 'MIDDLE EAST'),
    (33, 'UN: Israel, Hezbollah may have committed war crimes', 'UN', 'MIDDLE EAST'),
    (34, 'UAE quits Sudan Quad mediation group', 'Al Jazeera', 'AFRICA'),
    (35, 'Duterte trial hears prosecution witnesses', 'ICC', 'SE ASIA & PACIFIC'),
    (36, 'WMO: El Nino may run into 2027', 'WMO', 'SE ASIA & PACIFIC'),
    (37, 'SoftBank falls 7% as AI rout hits Tokyo', 'AP', 'E. ASIA'),
    (38, 'China pressed North Korea to halt aid to Russia', 'CPNUE', 'E. ASIA'),
    (39, 'Nvidia may miss 10-Q deadline; shares fall 7.8%', 'Semafor', 'N. AMERICA'),
    (40, 'Gold rises 1.2% to $3,817 as stocks fall', 'MarketWatch', 'N. AMERICA'),
    (41, 'VIX jumps 17% as fear grips Wall Street', 'MarketWatch', 'N. AMERICA'),
]

REGIONS = ['N. AMERICA', 'LATIN AMERICA', 'W. EUROPE', 'E. EUROPE',
           'MIDDLE EAST', 'AFRICA', 'S. ASIA', 'E. ASIA', 'SE ASIA & PACIFIC']

# (figure, label) — every figure must appear verbatim in a story body.
STATS = [('$48,264', 'BTC LOW'), ('6 MONTHS', 'BOLTON TERM'),
         ('5.5-3.5', 'CHESS LEAD'), ('20,000', 'TENTS FLOODED'),
         ('2,700', 'NEPAL DISPLACED'), ('$4BN', 'TURLOV OWED')]

# (UTC time, what broke) — real times the day's news broke.
TIMELINE = [
    ('03:00', 'Reko Diq hostages'),
    ('06:00', 'Nepal: 2,700 displaced'),
    ('08:00', 'Gaza: 20,000 tents'),
    ('08:52', 'Andhra reach SMAT final'),
    ('16:12', 'SEC sues Turlov'),
    ('18:30', 'Vance meets Gulf allies'),
    ('18:52', 'Bitcoin under $50,000'),
]

DATE_CHECK = ('DATE CHECK - LEFT OUT: India quota bills, 3 Dec; Kim China '
              'visit, 1-3 Dec; Sarov fire, 5 dead, 3 Dec; Buffett dies, '
              '2 Dec; Nobel chair ousted, 2 Dec; Duterte trial opens, 30 Nov.')

MARKETS = ('MARKETS - FRI 4 DEC: NASDAQ 24,187 -2.4%  •  S&P 7,297 -1.5%  •  '
           'DOW 50,761 -0.8%  •  GOLD 3,817 +1.2%  •  WTI 83.06 -1.5%  •  '
           'BTC <$50,000')

MAP_PLACES = ['1 New York', '2 Chagai', '3 Greenbelt', '4 Fort Hood',
              '5 Geneva', '6 Beirut', '7 Gaza City', '8 Washington',
              '9 Geneva', '10 Kathmandu', '11 New York', '12 Nagpur',
              '13 Kolkata']


# ---------------------------------------------------------------- illustrations
# Each scene is drawn in a box (x, y, w, h): big cards get 96x96, small
# cards 68x68. Every scene is a fresh composition for its story — a gold
# coin and a falling chart for Bitcoin, a tunnelled mountain for the mine,
# and so on. Coordinates are fractions of the box so both sizes work.

def scene_bitcoin(cv, x, y, w, h):
    cv.rect(x, y, w, h, (228, 233, 240))
    # faint grid
    for gx in range(x + 8, x + w, 12):
        cv.vline(gx, y + 6, y + h - 6, (205, 212, 222), 1)
    # gold coin, left
    cx, cy = x + w // 3, y + h // 2 - 2
    cv.circle(cx, cy, 19, (190, 150, 40))
    cv.circle(cx, cy, 16, (222, 182, 70))
    cv.circle(cx, cy, 13, (190, 150, 40), fill=False)
    draw_text(cv, cx - 4, cy + 7, 'B', 1.1, (110, 80, 15), bold=True)
    # falling chart, right, with an arrowhead at the end
    pts = [(x + w // 2, y + 12), (x + 3 * w // 5, y + h // 3),
           (x + 4 * w // 5, y + h // 2), (x + w - 8, y + h - 10)]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        cv.line(ax, ay, bx, by, RED, 3)
    ex, ey = pts[-1]
    cv.line(ex, ey, ex - 8, ey - 2, RED, 2)
    cv.line(ex, ey, ex - 2, ey - 8, RED, 2)


def scene_mine(cv, x, y, w, h):
    cv.rect(x, y, w, h, (234, 226, 206))
    # twin peaks
    cv.polygon([(x + 2, y + h - 8), (x + w // 3, y + 6),
                (x + 2 * w // 3, y + h - 8)], (140, 118, 88))
    cv.polygon([(x + w // 3, y + h - 8), (x + 3 * w // 4, y + 14),
                (x + w - 2, y + h - 8)], (118, 98, 72))
    cv.polygon([(x + w // 3 - 5, y + 12), (x + w // 3, y + 6),
                (x + w // 3 + 5, y + 12)], WHITE)
    # tunnel mouth at the foot of the left peak
    tx = x + w // 3
    cv.rect(tx - 9, y + h - 22, 18, 14, (40, 32, 24))
    cv.circle(tx, y + h - 22, 9, (40, 32, 24))
    cv.rect(tx - 9, y + h - 22, 18, 3, (40, 32, 24))
    # rails running out of the tunnel
    cv.line(tx - 4, y + h - 8, tx - 10, y + h - 2, INK, 2)
    cv.line(tx + 4, y + h - 8, tx + 10, y + h - 2, INK, 2)
    cv.hline(tx - 8, tx + 8, y + h - 4, INK, 1)
    # red flag on the right peak
    fx = x + 3 * w // 4
    cv.vline(fx, y + 6, y + 16, INK, 2)
    cv.polygon([(fx, y + 6), (fx + 10, y + 9), (fx, y + 12)], RED)


def scene_gavel(cv, x, y, w, h):
    cv.rect(x, y, w, h, (240, 232, 216))
    # sound block
    bx, by = x + w // 2, y + h - 14
    cv.rect(bx - 18, by - 3, 36, 6, (150, 120, 80))
    cv.rect(bx - 14, by - 8, 28, 5, (170, 140, 95))
    # gavel head, tilted, and its handle
    hx, hy = x + w // 2 - 6, y + h // 3
    cv.polygon([(hx - 16, hy - 6), (hx + 12, hy - 12), (hx + 16, hy - 2),
                (hx - 12, hy + 4)], (96, 64, 42))
    cv.line(hx + 8, hy - 4, hx - 14, hy + 26, (130, 98, 62), 4)
    # motion ticks beside the head
    cv.line(hx - 22, hy - 10, hx - 16, hy - 14, INK, 2)
    cv.line(hx - 24, hy - 2, hx - 18, hy - 4, INK, 2)
    # docket lines at the bottom
    cv.hline(x + 8, x + w - 8, y + h - 6, LIGHT, 1)


def scene_helmet(cv, x, y, w, h):
    cv.rect(x, y, w, h, (222, 230, 218))
    cx = x + w // 2
    # dome: a filled ellipse with its lower half covered back to background
    cv.ellipse(cx, y + 22, 20, 13, (44, 92, 158))
    cv.rect(cx - 20, y + 23, 40, 12, (222, 230, 218))
    # brim and star
    cv.rect(cx - 23, y + 22, 46, 4, (32, 70, 128))
    cv.polygon([(cx, y + 10), (cx + 2, y + 15), (cx + 7, y + 15),
                (cx + 3, y + 18), (cx + 5, y + 23), (cx, y + 20),
                (cx - 5, y + 23), (cx - 3, y + 18), (cx - 7, y + 15),
                (cx - 2, y + 15)], WHITE)
    # chin strap and rank bars
    cv.line(cx - 12, y + 26, cx - 8, y + h - 10, (60, 60, 60), 2)
    for k in range(3):
        yy = y + h - 24 + k * 6
        cv.hline(cx + 6, cx + 18, yy, GREEN, 2)


def scene_chess(cv, x, y, w, h):
    cv.rect(x, y, w, h, (238, 230, 212))
    s = (min(w, h) - 10) // 4
    ox, oy = x + (w - 4 * s) // 2, y + (h - 4 * s) // 2
    for r in range(4):
        for c in range(4):
            col = (58, 44, 34) if (r + c) % 2 else CREAM
            cv.rect(ox + c * s, oy + r * s, s, s, col)
    cv.rect_outline(ox, oy, 4 * s, 4 * s, INK, 1)
    # white king: crown polygon on a base, top-left area
    kx, ky = ox + s // 2, oy + s // 2
    cv.polygon([(kx - 4, ky + 5), (kx - 4, ky - 3), (kx - 1, ky),
                (kx, ky - 5), (kx + 1, ky), (kx + 4, ky - 3),
                (kx + 4, ky + 5)], WHITE)
    cv.rect(kx - 5, ky + 5, 10, 3, WHITE)
    # black pawn: round head on a tapered body, lower right
    px, py = ox + 3 * s + s // 2, oy + 2 * s + s // 2
    cv.circle(px, py - 2, 3, INK)
    cv.polygon([(px - 4, py + 5), (px - 2, py + 1), (px + 2, py + 1),
                (px + 4, py + 5)], INK)
    # last-move arrow
    cv.line(ox + s + 2, oy + 3 * s - 2, ox + 3 * s - 2, oy + 3 * s - 2,
            RED, 2)


def scene_flame(cv, x, y, w, h):
    cv.rect(x, y, w, h, (240, 230, 212))
    cx = x + w // 2
    # smoke puffs
    for sx, sy, sr in ((x + 12, y + 12, 5), (x + 22, y + 8, 4),
                       (x + w - 14, y + 10, 5)):
        cv.circle(sx, sy, sr, (150, 150, 148))
    # flame: outer orange tongue, inner yellow tongue
    cv.polygon([(cx - 14, y + h - 10), (cx - 12, y + h // 2),
                (cx - 4, y + h // 3), (cx + 2, y + 10), (cx + 8, y + h // 3),
                (cx + 14, y + h // 2), (cx + 14, y + h - 10)],
               (225, 110, 35))
    cv.polygon([(cx - 7, y + h - 10), (cx - 6, y + 2 * h // 3),
                (cx, y + h // 3), (cx + 6, y + 2 * h // 3),
                (cx + 7, y + h - 10)], (245, 205, 70))
    # ground
    cv.hline(x + 6, x + w - 6, y + h - 8, (120, 100, 80), 2)


def scene_flood(cv, x, y, w, h):
    cv.rect(x, y, w, h, (212, 226, 234))
    # rain, slanting
    for i in range(6):
        xx = x + 6 + i * 11
        cv.line(xx, y + 5, xx - 3, y + 15, BLUE, 2)
    # tent
    cx = x + w // 2
    cv.polygon([(cx - 22, y + h - 12), (cx, y + h - 40), (cx + 22, y + h - 12)],
               (205, 195, 165))
    cv.line(cx, y + h - 40, cx, y + h - 12, (130, 110, 75), 2)
    cv.polygon([(cx - 5, y + h - 12), (cx, y + h - 24), (cx + 5, y + h - 12)],
               (90, 80, 60))
    # flood water: two zigzag wave rows
    for k in range(2):
        yy = y + h - 10 + k * 5
        prev = None
        for xx in range(x + 4, x + w - 3, 8):
            pt = (xx, yy - 3 if (xx // 8) % 2 else yy)
            if prev is not None:
                cv.line(prev[0], prev[1], pt[0], pt[1], BLUE, 2)
            prev = pt


def scene_parliament(cv, x, y, w, h):
    cv.rect(x, y, w, h, (235, 226, 202))
    cx = x + w // 2
    # dome: a filled circle with its lower half covered back to background
    cv.circle(cx, y + h // 4, w // 7, (118, 88, 58))
    cv.rect(cx - w // 7, y + h // 4 + 1, 2 * w // 7, w // 7, (235, 226, 202))
    # flag on the dome
    cv.vline(cx, y + 4, y + h // 4 - w // 7 + 2, INK, 1)
    cv.polygon([(cx, y + 4), (cx + 9, y + 7), (cx, y + 10)], RED)
    # entablature and four columns
    cv.rect(cx - w // 3, y + h // 3, 2 * w // 3, 4, (118, 88, 58))
    for i in range(4):
        ccx = cx - w // 4 + i * (w // 6)
        cv.vline(ccx, y + h // 3 + 4, y + 4 * h // 5, (96, 72, 48), 3)
    # steps
    for k in range(3):
        yy = y + 4 * h // 5 + k * 4
        cv.hline(x + 8 + k * 4, x + w - 8 - k * 4, yy, (150, 130, 100), 2)


def scene_bank(cv, x, y, w, h):
    cv.rect(x, y, w, h, (230, 232, 238))
    cx = x + w // 2
    # pediment
    cv.polygon([(cx - 28, y + 12), (cx, y + 2), (cx + 28, y + 12)],
               (96, 96, 116))
    # four columns on a plinth
    for i in range(4):
        ccx = cx - 21 + i * 14
        cv.rect(ccx - 2, y + 16, 4, h - 34, (96, 96, 116))
        cv.rect(ccx - 3, y + 14, 6, 3, (96, 96, 116))
    cv.hline(cx - 28, cx + 28, y + h - 16, (96, 96, 116), 3)
    cv.hline(cx - 28, cx + 28, y + 14, (96, 96, 116), 2)
    # euro sign in the doorway
    draw_text(cv, cx - 5, y + h - 20, '€', 1.0, GOLD, bold=True)


def scene_mountains(cv, x, y, w, h):
    cv.rect(x, y, w, h, (224, 234, 228))
    # sun
    cv.circle(x + w - 14, y + 12, 6, (230, 190, 80))
    # two peaks, snow-capped
    cv.polygon([(x + 2, y + h - 8), (x + w // 3, y + 10),
                (x + 2 * w // 3, y + h - 8)], (96, 106, 118))
    cv.polygon([(x + w // 3, y + h - 8), (x + 2 * w // 3, y + 4),
                (x + w - 2, y + h - 8)], (76, 86, 100))
    cv.polygon([(x + w // 3 - 6, y + 16), (x + w // 3, y + 10),
                (x + w // 3 + 6, y + 16)], WHITE)
    cv.polygon([(x + 2 * w // 3 - 7, y + 12), (x + 2 * w // 3, y + 4),
                (x + 2 * w // 3 + 7, y + 12)], WHITE)
    # river zigzag at the foot
    prev = None
    for xx in range(x + 4, x + w - 3, 10):
        pt = (xx, y + h - 12 if (xx // 10) % 2 else y + h - 8)
        if prev is not None:
            cv.line(prev[0], prev[1], pt[0], pt[1], BLUE, 2)
        prev = pt
    # red relief tent
    tx = x + w - 24
    cv.polygon([(tx - 8, y + h - 16), (tx, y + h - 26), (tx + 8, y + h - 16)],
               RED)


def scene_zeta(cv, x, y, w, h):
    cv.rect(x, y, w, h, (232, 230, 240))
    # axes
    cv.vline(x + 8, y + 6, y + h - 10, INK, 1)
    cv.hline(x + 8, x + w - 6, y + h - 10, INK, 1)
    # five falling candles
    tops = [14, 20, 28, 36, 44]
    for i, top in enumerate(tops):
        bx = x + 16 + i * 11
        cv.vline(bx + 3, y + top - 4, y + top + 16, RED, 1)
        cv.rect(bx, y + top, 7, 12, RED)
    # trend arrow across the candles
    cv.line(x + 14, y + 12, x + w - 8, y + h - 18, RED, 2)
    cv.line(x + w - 8, y + h - 18, x + w - 16, y + h - 18, RED, 2)
    cv.line(x + w - 8, y + h - 18, x + w - 8, y + h - 26, RED, 2)


def scene_cricket(cv, x, y, w, h):
    cv.rect(x, y, w, h, (224, 234, 212))
    # pitch lines
    cv.hline(x + 6, x + w - 6, y + h - 12, (190, 200, 170), 1)
    cv.hline(x + 6, x + w - 6, y + h - 28, (190, 200, 170), 1)
    # stumps and bails, left
    sx = x + 14
    for i in range(3):
        cv.vline(sx + i * 5, y + h - 28, y + h - 12, (205, 175, 60), 2)
    cv.hline(sx, sx + 10, y + h - 29, (205, 175, 60), 2)
    # bat, leaning, and ball
    cv.line(x + w - 24, y + h - 12, x + w - 12, y + h // 2, (150, 110, 70), 4)
    cv.line(x + w - 12, y + h // 2, x + w - 8, y + h // 3, (120, 88, 55), 3)
    cv.circle(x + w - 14, y + 14, 5, RED)
    cv.line(x + w - 17, y + 11, x + w - 11, y + 17, WHITE, 1)


def scene_mic(cv, x, y, w, h):
    cv.rect(x, y, w, h, (238, 232, 218))
    cx = x + w // 2
    # microphone: round head, grille lines, stem, base
    cv.circle(cx, y + 12, 7, INK)
    cv.hline(cx - 5, cx + 5, y + 9, (200, 200, 200), 1)
    cv.hline(cx - 6, cx + 6, y + 13, (200, 200, 200), 1)
    cv.vline(cx, y + 19, y + h - 24, INK, 2)
    cv.ellipse(cx, y + h - 22, 12, 4, INK)
    # sound arcs to the right
    for rr in (12, 18):
        for k in range(5):
            ang = -0.9 + k * 0.45
            px = int(cx + 12 + rr * math.cos(ang))
            py = int(y + 12 + rr * math.sin(ang))
            cv.set(px, py, INK2)
    # podium front
    cv.polygon([(cx - 20, y + h - 6), (cx - 14, y + h - 20),
                (cx + 14, y + h - 20), (cx + 20, y + h - 6)], (122, 92, 62))


SCENES = {1: scene_bitcoin, 2: scene_mine, 3: scene_gavel,
          4: scene_helmet, 5: scene_chess, 6: scene_flame,
          7: scene_flood, 8: scene_parliament, 9: scene_bank,
          10: scene_mountains, 11: scene_zeta, 12: scene_cricket,
          13: scene_mic}

# ---------------------------------------------------------------- world map
# Simplified continent outlines, hand-picked from an atlas memory: each
# list runs clockwise around one landmass as (longitude, latitude) pairs.
# The strip uses a plain equirectangular projection, longitude -180..180
# across the width and latitude 75..-55 down the height.
CONTINENTS = [
    # North America, Alaska around to Panama
    [(-166, 66), (-150, 70), (-135, 69), (-122, 70), (-110, 68), (-95, 69),
     (-85, 66), (-80, 70), (-72, 62), (-64, 58), (-55, 52), (-60, 46),
     (-66, 44), (-70, 41), (-75, 36), (-80, 32), (-81, 26), (-85, 21),
     (-90, 20), (-95, 18), (-97, 16), (-92, 14), (-86, 12), (-82, 9),
     (-79, 8), (-84, 13), (-90, 14), (-96, 16), (-101, 18), (-106, 21),
     (-111, 24), (-115, 29), (-120, 34), (-124, 40), (-124, 48), (-129, 54),
     (-138, 59), (-148, 60), (-158, 58), (-164, 60)],
    # South America
    [(-79, 9), (-75, 11), (-71, 12), (-64, 11), (-59, 8), (-54, 5),
     (-51, 4), (-49, 0), (-43, -3), (-37, -5), (-35, -8), (-39, -16),
     (-41, -22), (-48, -27), (-55, -34), (-58, -38), (-65, -41), (-68, -50),
     (-70, -54), (-73, -50), (-73, -40), (-72, -30), (-71, -20), (-75, -15),
     (-79, -7), (-81, -1), (-80, 4)],
    # Africa
    [(-17, 15), (-16, 21), (-13, 27), (-9, 32), (-5, 35), (0, 36),
     (10, 37), (11, 34), (19, 32), (25, 32), (30, 31), (32, 31), (34, 28),
     (36, 22), (38, 18), (40, 15), (43, 12), (48, 11), (51, 10), (51, 3),
     (48, -2), (42, -5), (40, -11), (38, -16), (35, -21), (32, -26),
     (28, -33), (19, -35), (16, -31), (13, -21), (12, -14), (12, -6),
     (9, 0), (9, 4), (3, 6), (-4, 5), (-8, 5), (-13, 8), (-17, 12)],
    # Eurasia, Iberia around to Iberia again via Siberia and SE Asia
    [(-10, 36), (-9, 43), (-2, 48), (0, 50), (3, 51), (6, 53), (8, 57),
     (10, 59), (5, 60), (5, 62), (11, 64), (18, 69), (25, 71), (31, 70),
     (40, 68), (50, 69), (60, 69), (68, 73), (78, 73), (88, 75), (98, 77),
     (108, 74), (118, 73), (128, 72), (138, 72), (148, 70), (157, 66),
     (162, 60), (158, 52), (150, 59), (141, 55), (140, 50), (135, 43),
     (130, 42), (127, 40), (122, 38), (120, 32), (115, 23), (110, 20),
     (108, 18), (105, 10), (103, 8), (100, 6), (98, 10), (95, 15),
     (92, 21), (89, 22), (86, 20), (80, 15), (77, 8), (75, 12), (73, 16),
     (70, 20), (66, 25), (62, 25), (58, 26), (56, 27), (52, 29), (50, 30),
     (48, 30), (44, 29), (42, 31), (39, 31), (36, 36), (33, 36), (30, 36),
     (27, 37), (26, 38), (23, 36), (20, 40), (18, 40), (15, 44), (12, 44),
     (8, 44), (3, 43), (0, 40), (-2, 37), (-6, 36)],
    # Australia
    [(114, -22), (114, -30), (115, -35), (120, -34), (125, -32), (130, -32),
     (135, -35), (138, -35), (140, -38), (145, -38), (150, -37), (153, -32),
     (153, -27), (150, -22), (146, -19), (142, -15), (142, -11), (137, -12),
     (135, -15), (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
    # Greenland
    [(-45, 60), (-40, 64), (-32, 68), (-25, 70), (-20, 74), (-25, 76),
     (-35, 77), (-50, 76), (-55, 72), (-53, 66), (-48, 62)],
]


def draw_map(cv, x, y, w, h):
    cv.rect(x, y, w, h, SEA)

    def proj(lon, lat):
        px = int(x + (lon + 180) / 360.0 * w)
        py = int(y + (75 - lat) / 130.0 * h)
        return px, py

    # graticule: tropics and equator, to orient the strip map
    for lat in (23.5, 0.0, -23.5):
        _, gy = proj(0, lat)
        cv.hline(x, x + w - 1, gy, (190, 205, 212), 1)
    for poly in CONTINENTS:
        cv.polygon([proj(lon, lat) for lon, lat in poly], LAND)
    # nudge clustered pins apart so every number stays readable
    OFFSETS = {3: (-12, -6), 6: (-8, -8), 7: (8, 6), 8: (10, 8),
               9: (10, 6), 10: (-10, -6), 11: (12, -6), 12: (6, 8)}
    for card in CARDS:
        px, py = proj(*card['pin'])
        dx, dy = OFFSETS.get(card['n'], (0, 0))
        px, py = px + dx, py + dy
        cv.circle(px, py, 6, RED)
        num = str(card['n'])
        sc = 0.5 if len(num) > 1 else 0.55
        tw = text_width(num, sc)
        draw_text(cv, px - tw / 2, py + 2.5, num, sc, WHITE, bold=True)

# ---------------------------------------------------------------- lead chart
# Bitcoin in $000: all-time high, 200-day and 50-day averages, Friday low.
def draw_btc_chart(cv, x, y, w):
    draw_text(cv, x, y + 8, 'THE FALL', 0.75, INK2, bold=True)
    draw_text(cv, x + w - text_width('DOWN 60%+ FROM PEAK', 0.6), y + 8,
              'DOWN 60%+ FROM PEAK', 0.6, RED, bold=True)
    y += 12
    rows = [('ALL-TIME HIGH', 126.0, GOLD, '$126.0K'),
            ('200-DAY AVG', 73.3, BLUE, '$73.3K'),
            ('50-DAY AVG', 67.7, BLUE, '$67.7K'),
            ('FRIDAY LOW', 48.3, RED, '$48.3K')]
    for label, v, col, val in rows:
        draw_text(cv, x, y + 8, label, 0.58, INK, bold=True)
        bx, bw = x + 96, w - 96 - 58
        cv.rect(bx, y, int(bw * v / 126.0), 8, col)
        cv.rect_outline(bx, y, bw, 8, INK, 1)
        draw_text(cv, bx + bw + 6, y + 8, val, 0.62, INK, bold=True)
        y += 11
    return y

# ---------------------------------------------------------------- layout
TAG_COLORS = {'OFFICIAL': GREEN, 'CONFIRMED': BLUE, 'REPORTED': GOLD,
              'CLAIM': RED}
TL_SHORT = ['%s %s' % (t, s) for t, s in TIMELINE]


def region_counts():
    counts = {r: 0 for r in REGIONS}
    for c in CARDS:
        counts[c['region']] += 1
    for _, _, _, r in ALSO:
        counts[r] += 1
    return counts


def assert_consistency():
    assert len(CARDS) == 13, len(CARDS)
    assert len(ALSO) == 28, len(ALSO)
    assert len(CARDS) + len(ALSO) == 41
    counts = region_counts()
    assert set(counts) == set(REGIONS), counts
    assert all(v >= 1 for v in counts.values()), counts
    assert sum(counts.values()) == 41, counts
    assert [c['n'] for c in CARDS] == list(range(1, 14))
    assert [a[0] for a in ALSO] == list(range(14, 42))
    bodies = [c['body'] for c in CARDS] + [a[1] for a in ALSO]
    # every stat figure must appear verbatim in its story's text (head or body)
    joined = ' '.join(c['head'] + ' ' + c['body'] for c in CARDS) + ' ' + ' '.join(bodies)
    for fig, _label in STATS:
        assert fig.lower() in joined.lower(), 'stat not in a body: ' + fig
    for c in CARDS:
        text = c['head'] + ' ' + c['body'] + ' ' + c['src']
        assert '5 Dec' not in text and '5 DEC' not in text
        assert c['tag'] in TAG_COLORS, c['tag']
        assert c['region'] in REGIONS, c['region']
    for ch in ''.join(bodies) + ''.join(c['head'] for c in CARDS):
        assert ch in GLYPHS, 'missing glyph: %r' % ch
    # no text is silently truncated: heads fit in 2 lines, bodies in their slots
    lead = CARDS[0]
    assert len(wrap(lead['head'], 1.45, 600)) <= 2, wrap(lead['head'], 1.45, 600)
    assert len(wrap(lead['body'], 0.85, 600)) <= 4, wrap(lead['body'], 0.85, 600)
    for c in CARDS[1:3]:
        assert len(wrap(c['head'], 1.05, 384)) <= 2, (c['n'], wrap(c['head'], 1.05, 384))
        assert len(wrap(c['body'], 0.8, 384)) <= 3, (c['n'], wrap(c['body'], 0.8, 384))
    for c in CARDS[3:]:
        assert len(wrap(c['head'], 0.95, 412)) <= 2, (c['n'], wrap(c['head'], 0.95, 412))
        assert len(wrap(c['body'], 0.72, 412)) <= 2, (c['n'], wrap(c['body'], 0.72, 412))
    for n, head, src, _r in ALSO:
        line = '%d. %s (%s)' % (n, head, src)
        assert text_width(line, 0.58) <= 336, (line, text_width(line, 0.58))
        for ch in line:
            assert ch in GLYPHS, 'missing glyph in ALSO: %r' % ch
    assert len(wrap(DATE_CHECK, 0.58, 1008)) <= 1, wrap(DATE_CHECK, 0.58, 1008)
    for ch in DATE_CHECK + MARKETS:
        assert ch in GLYPHS, 'missing glyph: %r' % ch
    assert text_width(MARKETS, 0.58) <= 1008, text_width(MARKETS, 0.58)


def tag_chip(cv, x, y, tag):
    w = text_width(tag, 0.58) + 10
    cv.rect(int(x), int(y), int(w), 12, TAG_COLORS[tag])
    draw_text(cv, x + 5, y + 9.5, tag, 0.58, WHITE, bold=True)
    return w


def draw_card(cv, c, x, y, w, h, big=False):
    cv.rect_outline(x, y, w, h, LIGHT, 1)
    ix, iy = x + 4, y + 4
    iw = 96 if big else 68
    ih = 96 if big else 68
    SCENES[c['n']](cv, ix, iy, iw, ih)
    tx = x + iw + 12
    tw = w - iw - 20
    ky = y + 13
    draw_text(cv, tx, ky, '%d - %s' % (c['n'], c['place']), 0.62, INK2, bold=True)
    tag_chip(cv, tx + text_width('%d - %s' % (c['n'], c['place']), 0.62) + 8,
             y + 3, c['tag'])
    dat = '5 DEC - %s UTC' % c['utc']
    draw_text(cv, tx + tw - text_width(dat, 0.6), ky, dat, 0.6, INK2)
    hs = 1.05 if big else 0.95
    head_lines = wrap(c['head'], hs, tw)
    hy = y + 40 if big else y + 31
    lead = 15 if big else 12
    for ln in head_lines[:2]:
        draw_text(cv, tx, hy, ln, hs, INK, bold=True)
        hy += lead
    bs = 0.8 if big else 0.72
    body_lines = wrap(c['body'], bs, tw)
    by = hy + 2 if big else hy + 1
    for ln in body_lines[:3 if big else 2]:
        draw_text(cv, tx, by, ln, bs, INK2)
        by += 12 if big else 9
    draw_text(cv, tx, y + h - 5, c['src'], 0.58 if big else 0.55, GREY)

# ---------------------------------------------------------------- page layout
def build():
    assert_consistency()
    W, H = 1024, 1024
    cv = Canvas(W, H, PAPER)
    cv.rect(0, 0, W, H, PAPER)
    M = 8
    X0 = M
    X1 = W - M
    CW = X1 - X0
    # --- masthead
    y = 8
    cv.hline(X0, X1, y, INK, 2)
    y = 40
    title = 'THE WORLD TODAY'
    tw = text_width(title, 2.0)
    draw_text(cv, (W - tw) / 2, y, title, 2.0, INK, bold=True)
    y = 62
    dateline = 'SATURDAY 5 DECEMBER 2026'
    dw = text_width(dateline, 0.75)
    draw_text(cv, (W - dw) / 2, y, dateline, 0.75, INK2, bold=True)
    y = 70
    cv.hline(X0, X1, y, INK, 2)
    y = 80
    sub = '41 DATED STORIES  •  9 REGIONS  •  13 DRAWN SCENES'
    sw = text_width(sub, 0.75)
    draw_text(cv, (W - sw) / 2, y, sub, 0.75, INK, bold=True)
    draw_text(cv, X0, y, 'ONE DAY, ONE PAGE', 0.6, INK2, bold=True)
    draw_text(cv, X1 - text_width('ALL TIMES UTC', 0.6), y,
              'ALL TIMES UTC', 0.6, INK2, bold=True)
    # --- stats strip (y 84..108)
    y = 84
    cv.rect_outline(X0, y, CW, 24, INK, 1)
    sx = X0 + 4
    for fig, label in STATS:
        draw_text(cv, sx, y + 16, fig, 0.7, RED, bold=True)
        sx += text_width(fig, 0.7) + 6
        draw_text(cv, sx, y + 16, label, 0.55, INK2)
        sx += text_width(label, 0.55) + 14
    # --- region strip
    y = 118
    counts = region_counts()
    parts = ['%s %d' % (r, counts[r]) for r in REGIONS]
    reg_line = 'STORIES BY REGION:  ' + '  •  '.join(parts) + '  = 41'
    draw_text(cv, X0, y, reg_line, 0.6, INK2)
    # --- timeline strip (y 122..142)
    y = 122
    cv.rect_outline(X0, y, CW, 20, LIGHT, 1)
    tx = X0 + 4
    draw_text(cv, tx, y + 14, 'THE DAY:', 0.6, INK2, bold=True)
    tx += text_width('THE DAY: ', 0.6)
    for t, s in TIMELINE:
        draw_text(cv, tx, y + 14, t, 0.6, RED, bold=True)
        tx += text_width(t, 0.6) + 3
        draw_text(cv, tx, y + 14, s, 0.6, INK2)
        tx += text_width(s, 0.6) + 9
    # --- lead card (y 146..294) and big cards 2-3 (y 298..406)
    draw_card(cv, CARDS[0], X0, 146, 622, 148, big=True)
    # lead chart + WHY IT MATTERS in the lead's right column
    rx = X0 + 622
    rw_ = 376
    cv.rect_outline(rx + 8, 146, rw_ - 16, 148, LIGHT, 1)
    cy = draw_btc_chart(cv, rx + 16, 146 + 6, rw_ - 32)
    why = ['WHY IT MATTERS', 'No hack, no broken code: a vague NSA',
           'warning hit a market already weak after eight weekly losses.']
    wy = cy + 2
    cv.rect(rx + 16, wy, rw_ - 32, 38, (246, 244, 224))
    draw_text(cv, rx + 20, wy + 12, why[0], 0.6, RED, bold=True)
    draw_text(cv, rx + 20, wy + 24, why[1], 0.58, INK2)
    draw_text(cv, rx + 20, wy + 36, why[2], 0.58, INK2)
    draw_card(cv, CARDS[1], X0, 298, 494, 108, big=True)
    draw_card(cv, CARDS[2], X0 + 502, 298, 506, 108, big=True)
    # --- world map (y 410..486)
    y = 410
    cv.hline(X0, X1, y, INK, 1)
    y = 422
    draw_text(cv, X0, y, 'THE WORLD ON 5 DECEMBER - 13 NUMBERED STORIES',
              0.75, INK, bold=True)
    draw_text(cv, X1 - text_width('EACH NUMBER MATCHES A STORY', 0.55), y,
              'EACH NUMBER MATCHES A STORY', 0.55, INK2)
    draw_map(cv, X0, 428, 620, 56)
    mx = X0 + 630
    my = 428
    for i, place in enumerate(MAP_PLACES):
        col, row = divmod(i, 7)
        px = mx + col * 193
        py = my + row * 8
        draw_text(cv, px, py + 7, place, 0.58, INK2)
    # --- cards 4..13, 2 columns x 5 rows (y 490..870)
    y = 490
    for i, c in enumerate(CARDS[3:]):
        col, row = divmod(i, 5)
        cx = X0 + col * 510
        cy = y + row * 76
        draw_card(cv, c, cx, cy, 498, 76, big=False)
    # --- ALSO list (y 874..972)
    y = 874
    draw_text(cv, X0, 884, 'ALSO ON 5 DECEMBER - 28 MORE DATED STORIES',
              0.75, INK, bold=True)
    draw_text(cv, X1 - text_width('SOURCES IN BRACKETS', 0.55), 884,
              'SOURCES IN BRACKETS', 0.55, INK2)
    cv.hline(X0, X1, 888, INK, 1)
    for i, (n, head, src, _r) in enumerate(ALSO):
        col, row = divmod(i, 10)
        px = X0 + col * 336
        py = 896 + row * 8
        draw_text(cv, px, py + 7, '%d. %s (%s)' % (n, head, src), 0.58, INK2)
    # --- date check, legend, markets, footer
    y = 976
    cv.hline(X0, X1, y, INK, 1)
    draw_text(cv, X0, 986, DATE_CHECK, 0.58, RED)
    draw_text(cv, X0, 995,
              'HOW SURE - OFFICIAL: the authority\'s own words  •  '
              'CONFIRMED: 2+ outlets  •  REPORTED: 1 outlet or monitor  •  '
              'CLAIM: one side, not verified', 0.55, INK2)
    draw_text(cv, X0, 1004, MARKETS, 0.58, INK)
    cv.hline(X0, X1, 1009, INK, 1)
    draw_text(cv, X0, 1014,
              'THE WORLD TODAY  •  SATURDAY 5 DECEMBER 2026  •  '
              '41 DATED STORIES  •  9 REGIONS  •  DRAWN IN CODE, NO PHOTOS  •  '
              'ALL TIMES UTC', 0.55, INK2)
    return cv


def main():
    cv = build()
    out = os.environ.get('ENTRY_OUT', '/output/entry.png')
    data = cv.to_png()
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    with open(out, 'wb') as f:
        f.write(data)
    print('wrote %s (%d bytes)' % (out, len(data)))


if __name__ == '__main__':
    main()
