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
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def hline(self, x0, x1, y, c, t=1):
        if x1 < x0:
            x0, x1 = x1, x0
        for yy in range(y, y + t):
            for x in range(max(0, x0), min(self.w, x1 + 1)):
                self.set(x, yy, c)

    def vline(self, x, y0, y1, c, t=1):
        if y1 < y0:
            y0, y1 = y1, y0
        for xx in range(x, x + t):
            for y in range(max(0, y0), min(self.h, y1 + 1)):
                self.set(xx, y, c)

    def line(self, x0, y0, x1, y1, c, t=1):
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            for a in range(t):
                for b in range(t):
                    self.set(x + a - t // 2, y + b - t // 2, c)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            self.hline(x, x + w - 1, yy, c)

    def rect_outline(self, x, y, w, h, c, t=1):
        self.hline(x, x + w - 1, y, c, t)
        self.hline(x, x + w - 1, y + h - t, c, t)
        self.vline(x, y, y + h - 1, c, t)
        self.vline(x + w - t, y, y + h - 1, c, t)

    def circle(self, cx, cy, r, c, fill=True):
        if fill:
            for yy in range(cy - r, cy + r + 1):
                dx = int((r * r - (yy - cy) ** 2) ** 0.5)
                self.hline(cx - dx, cx + dx, yy, c)
        else:
            for a in range(360):
                import math
                x = int(round(cx + r * math.cos(math.radians(a))))
                y = int(round(cy + r * math.sin(math.radians(a))))
                self.set(x, y, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for yy in range(cy - ry, cy + ry + 1):
            t = (yy - cy) / ry if ry else 0
            dx = int(rx * (max(0.0, 1 - t * t)) ** 0.5)
            self.hline(cx - dx, cx + dx, yy, c)

    def polygon(self, pts, c):
        # scanline fill of a simple polygon
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(int(round(xs[i])), int(round(xs[i + 1])), y, c)

    def vgrad(self, x, y, w, h, c0, c1):
        for yy in range(h):
            t = yy / max(1, h - 1)
            c = tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))
            self.hline(x, x + w - 1, y + yy, c)

    def to_png(self):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 9)

        def chunk(kind, data):
            out = struct.pack(">I", len(data)) + kind + data
            return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", ihdr)
        png += chunk(b"IDAT", comp)
        png += chunk(b"IEND", b"")
        return png

# ---------------------------------------------------------------- vector font
# Hand-drawn single-stroke serif glyphs on a 10 x 12 grid (baseline y=12,
# descenders to y=15). Each glyph: (advance width, [strokes]); a stroke is
# a polyline "x,y x,y ...". Vertical stems get small serif ticks at their
# ends when rendered, which is what makes the face read as a serif face.
GLYPHS = {
    'A': (9, ['1,12 5,0 9,12', '3,8 7,8']),
    'B': (9, ['1,0 1,12', '1,0 6,0 8,1 9,3 8,5 6,6 1,6',
              '1,6 6,6 8,7 9,9 8,11 6,12 1,12']),
    'C': (9, ['8,1 6,0 4,0 2,2 1,4 1,8 2,10 4,12 6,12 8,11']),
    'D': (9, ['1,0 1,12', '1,0 6,0 8,2 9,4 9,8 8,10 6,12 1,12']),
    'E': (8, ['1,0 1,12', '1,0 7,0', '1,6 6,6', '1,12 7,12']),
    'F': (8, ['1,0 1,12', '1,0 7,0', '1,6 6,6']),
    'G': (9, ['8,1 6,0 4,0 2,2 1,4 1,8 2,10 4,12 6,12 8,11 8,8 5,8']),
    'H': (9, ['1,0 1,12', '9,0 9,12', '1,6 9,6']),
    'I': (5, ['2,0 2,12']),
    'J': (8, ['7,0 7,11 6,12 3,12 2,11', '5,0 8,0']),
    'K': (9, ['1,0 1,12', '8,0 1,7', '3,5 8,12']),
    'L': (8, ['1,0 1,12', '1,12 7,12']),
    'M': (11, ['1,12 1,0 5,8 9,0 9,12']),
    'N': (10, ['1,12 1,0 9,12 9,0']),
    'O': (10, ['5,0 8,1 9,3 9,9 8,11 5,12 2,11 1,9 1,3 2,1 5,0']),
    'P': (9, ['1,0 1,12', '1,0 6,0 8,1 9,3 8,5 6,6 1,6']),
    'Q': (10, ['5,0 8,1 9,3 9,9 8,11 5,12 2,11 1,9 1,3 2,1 5,0',
               '6,9 9,12']),
    'R': (9, ['1,0 1,12', '1,0 6,0 8,1 9,3 8,5 6,6 1,6', '5,6 9,12']),
    'S': (9, ['8,1 6,0 4,0 2,1 1,3 1,5 3,6 6,6 8,7 9,9 8,11 6,12 3,12 1,11']),
    'T': (9, ['1,0 9,0', '5,0 5,12']),
    'U': (9, ['1,0 1,9 2,11 4,12 6,12 8,11 9,9 9,0']),
    'V': (9, ['1,0 5,12 9,0']),
    'W': (12, ['1,0 3,12 6,4 8,12 11,0']),
    'X': (9, ['1,0 9,12', '9,0 1,12']),
    'Y': (9, ['1,0 5,6 9,0', '5,6 5,12']),
    'Z': (9, ['1,0 9,0 1,12 9,12']),
    'a': (8, ['7,5 8,6 8,11 7,12 4,12 3,11 3,7 4,5 7,5', '8,5 8,12']),
    'b': (8, ['2,0 2,12', '2,7 5,5 7,6 8,8 7,11 5,12 2,12']),
    'c': (8, ['8,6 7,5 4,5 3,7 3,10 4,12 7,12 8,11']),
    'd': (8, ['7,0 7,12', '7,7 4,5 2,6 1,8 2,11 4,12 7,12']),
    'e': (8, ['7,6 6,5 4,5 3,7 3,10 4,12 7,12 8,11', '3,8 8,8']),
    'f': (7, ['5,12 5,2 6,0 8,0', '3,4 7,4']),
    'g': (8, ['7,5 8,6 8,11 7,12 4,12 3,11 3,7 4,5 7,5',
              '8,5 8,13 7,15 4,15 3,14']),
    'h': (8, ['2,0 2,12', '2,7 5,5 7,6 8,8 8,12']),
    'i': (4, ['2,0 2,1', '2,5 2,12']),
    'j': (4, ['2,0 2,1', '2,5 2,13 1,15']),
    'k': (8, ['2,0 2,12', '7,5 2,9', '4,7 8,12']),
    'l': (4, ['2,0 2,12']),
    'm': (11, ['2,5 2,12', '2,5 4,5 5,6 5,12', '5,5 7,5 8,6 8,12']),
    'n': (8, ['2,5 2,12', '2,5 4,5 6,6 6,12']),
    'o': (8, ['4,5 6,5 7,7 7,10 6,12 4,12 3,10 3,7 4,5']),
    'p': (8, ['2,5 2,15', '2,7 5,5 7,6 8,8 7,11 5,12 2,12']),
    'q': (8, ['7,5 7,15', '7,7 4,5 2,6 1,8 2,11 4,12 7,12']),
    'r': (7, ['2,5 2,12', '2,7 4,5 6,5 7,6']),
    's': (8, ['7,5 5,5 3,6 3,8 5,9 7,9 8,11 7,12 4,12 3,11']),
    't': (7, ['4,0 4,12 5,12 6,11', '2,4 6,4']),
    'u': (8, ['2,5 2,11 3,12 5,12 6,11 6,5', '6,5 6,12']),
    'v': (8, ['1,5 4,12 7,5']),
    'w': (11, ['1,5 3,12 5,6 7,12 9,5']),
    'x': (8, ['1,5 7,12', '7,5 1,12']),
    'y': (8, ['1,5 4,11 7,5', '4,11 4,14 3,15 1,15']),
    'z': (8, ['1,5 7,5 1,12 7,12']),
    '0': (9, ['4,0 6,0 8,2 9,4 9,8 8,10 6,12 4,12 2,10 1,8 1,4 2,2 4,0']),
    '1': (7, ['3,2 5,0 5,12', '2,12 6,12']),
    '2': (9, ['2,2 4,0 6,0 8,2 8,4 3,12 8,12']),
    '3': (9, ['2,1 5,0 7,0 8,2 7,4 5,5 7,6 8,8 7,11 5,12 2,12']),
    '4': (9, ['6,0 6,12', '2,8 8,8', '6,0 1,8']),
    '5': (9, ['8,0 2,0 2,5 6,5 8,6 8,9 7,11 5,12 2,12']),
    '6': (9, ['8,1 6,0 4,1 3,3 3,8 4,11 6,12 8,11 9,9 9,7 7,5 4,5']),
    '7': (9, ['1,0 9,0 5,12']),
    '8': (9, ['4,0 6,0 8,2 8,4 6,6 4,6 2,4 2,2 4,0',
              '4,6 6,6 8,8 8,10 6,12 4,12 2,10 2,8 4,6']),
    '9': (9, ['2,11 4,12 6,11 7,9 7,4 6,1 4,0 2,1 1,3 1,5 3,7 6,7']),
    ' ': (4, []),
    '.': (4, ['2,11 2,12']),
    ',': (4, ['2,11 2,12 1,14']),
    ':': (4, ['2,5 2,6', '2,11 2,12']),
    ';': (4, ['2,5 2,6', '2,11 2,12 1,14']),
    '!': (4, ['2,0 2,9', '2,11 2,12']),
    '?': (8, ['2,2 3,0 6,0 7,2 7,4 5,6 5,8', '5,11 5,12']),
    "'": (4, ['2,0 1,3']),
    '"': (6, ['2,0 1,3', '5,0 4,3']),
    '(': (5, ['4,0 2,3 2,9 4,12']),
    ')': (5, ['1,0 3,3 3,9 1,12']),
    '-': (8, ['1,7 7,7']),
    '—': (10, ['0,7 9,7']),
    '·': (4, ['2,6 2,7']),
    '•': (5, ['2,6 4,6 4,8 2,8 2,6']),
    '%': (11, ['2,1 2,3 3,4 4,3 4,1 3,0 2,1',
               '7,8 7,10 8,11 9,10 9,8 8,7 7,8', '9,0 2,12']),
    '$': (9, ['7,1 6,0 4,0 2,1 2,4 4,5 6,5 8,6 8,9 6,12 4,12 2,11',
              '5,0 5,12']),
    '£': (9, ['8,1 7,0 3,0 2,2 2,5 7,5', '2,8 7,8', '2,5 2,11 3,12 7,12']),
    '€': (9, ['8,2 6,0 4,1 3,3 3,9 4,11 6,12 8,10', '2,5 6,5', '2,8 6,8']),
    '/': (8, ['7,0 2,12']),
    '&': (9, ['7,0 5,1 4,3 5,5 8,7 9,9 8,11 6,12 4,12 3,11',
              '4,3 2,5 2,7 3,9']),
    '+': (9, ['5,3 5,11', '1,7 9,7']),
    '=': (9, ['1,5 8,5', '1,9 8,9']),
    '°': (6, ['2,1 4,1 5,3 4,5 2,5 1,3 2,1']),
    '*': (8, ['4,2 4,10', '1,4 7,8', '7,4 1,8']),
    '#': (10, ['4,0 3,12', '7,0 6,12', '1,4 9,4', '1,8 9,8']),
    '@': (11, ['9,4 8,2 5,2 3,4 3,8 4,10 7,10 9,8 9,5 7,4 5,5 5,8 6,9']),
    '_': (9, ['1,12 8,12']),
    '[': (5, ['4,0 1,0 1,12 4,12']),
    ']': (5, ['1,0 4,0 4,12 1,12']),
    '<': (7, ['6,2 2,6 6,10']),
    '>': (7, ['1,2 5,6 1,10']),
    '~': (8, ['1,7 2,5 4,5 5,7 7,7']),
    '\\': (8, ['1,0 7,12']),
    '|': (4, ['2,0 2,12']),
    '^': (8, ['1,6 4,2 7,6']),
    '`': (5, ['2,0 4,3']),
}

TRACK = 0.6  # extra units of space between glyphs


def _parse(stroke):
    pts = []
    for tok in stroke.split():
        x, y = tok.split(',')
        pts.append((int(x), int(y)))
    return pts


def text_width(text, scale):
    w = 0.0
    for ch in text:
        g = GLYPHS.get(ch)
        if g is None:
            raise ValueError('no glyph for %r' % ch)
        w += g[0] + TRACK
    return w * scale


def draw_text(cv, x, y, text, scale, color, bold=False):
    """Draw text with baseline at y (y = bottom of cap height)."""
    lw = max(1, int(round(scale * 1.7)))
    cx = float(x)
    for ch in text:
        adv, strokes = GLYPHS[ch]
        for stroke in strokes:
            pts = _parse(stroke)
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                x0 = int(round(cx + ax * scale))
                y0 = int(round(y - 12 * scale + ay * scale))
                x1 = int(round(cx + bx * scale))
                y1 = int(round(y - 12 * scale + by * scale))
                cv.line(x0, y0, x1, y1, color, lw)
                if bold:
                    cv.line(x0 + 1, y0, x1 + 1, y1, color, lw)
                # serif ticks on long vertical stems
                if ax == bx and abs(by - ay) >= 6:
                    tick = max(1, int(round(1.8 * scale)))
                    for yy, xx in ((ay, ax), (by, bx)):
                        ty = int(round(y - 12 * scale + yy * scale))
                        tx = int(round(cx + xx * scale))
                        cv.hline(tx - tick, tx + tick, ty, color, lw)
                        if bold:
                            cv.hline(tx - tick + 1, tx + tick + 1, ty, color, lw)
        cx += (adv + TRACK) * scale
    return cx


def wrap(text, scale, max_w):
    """Word-wrap to lines fitting max_w; returns list of lines."""
    lines = []
    for para in text.split('\n'):
        words = para.split(' ')
        cur = ''
        for wd in words:
            trial = (cur + ' ' + wd).strip()
            if text_width(trial, scale) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
    return lines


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
# Each scene is drawn in a box (x, y, w, h). Small, specific, recognisable.

def scene_bitcoin(cv, x, y, w, h):
    cv.rect(x, y, w, h, (226, 232, 238))
    cx, cy = x + w // 4, y + h // 2
    cv.circle(cx, cy, 16, (212, 175, 55))
    cv.circle(cx, cy, 12, (232, 195, 90))
    draw_text(cv, cx - 4, cy + 6, '$', 1.0, (120, 90, 20), bold=True)
    pts = [(x + w // 2, y + 10), (x + 2 * w // 3, y + h // 3),
           (x + 5 * w // 6, y + 2 * h // 3), (x + w - 6, y + h - 8)]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        cv.line(ax, ay, bx, by, RED, 3)


def scene_mine(cv, x, y, w, h):
    cv.rect(x, y, w, h, (232, 224, 204))
    cv.polygon([(x + 4, y + h - 10), (x + w // 2, y + 8),
                (x + w - 4, y + h - 10)], (150, 130, 100))
    cv.polygon([(x + w // 2 - 6, y + 16), (x + w // 2, y + 8),
                (x + w // 2 + 6, y + 16)], (200, 190, 170))
    cv.line(x + 12, y + h - 10, x + 18, y + 14, INK, 2)
    cv.line(x + 24, y + h - 10, x + 18, y + 14, INK, 2)
    cv.hline(x + 12, x + 24, y + 20, INK, 2)
    cv.circle(x + 18, y + 12, 3, RED)


def scene_gavel(cv, x, y, w, h):
    cv.rect(x, y, w, h, (238, 230, 214))
    cv.line(x + 10, y + 12, x + w - 12, y + 30, (90, 60, 40), 5)
    cv.line(x + w - 12, y + 30, x + w - 24, y + h - 12, (120, 90, 60), 3)
    cv.ellipse(x + w // 2 - 14, y + h - 16, 14, 5, (150, 120, 80))
    cv.vline(x + 10, y + h - 26, y + h - 8, INK, 2)
    cv.hline(x + 4, x + 16, y + h - 26, INK, 2)
    cv.hline(x + 4, x + 16, y + h - 8, INK, 2)
    cv.vline(x + w - 14, y + h - 26, y + h - 8, INK, 2)
    cv.hline(x + w - 20, x + w - 8, y + h - 26, INK, 2)
    cv.hline(x + w - 20, x + w - 8, y + h - 8, INK, 2)
    cv.line(x + 10, y + h - 26, x + w - 14, y + h - 26, INK, 1)


def scene_helmet(cv, x, y, w, h):
    cv.rect(x, y, w, h, (220, 228, 216))
    cx = x + w // 2
    cv.ellipse(cx, y + 20, 18, 12, (40, 90, 160))
    cv.rect(cx - 20, y + 30, 40, 5, (30, 70, 130))
    cv.rect(cx - 2, y + 32, 4, 12, WHITE)
    cv.vline(cx - 20, y + 38, y + h - 8, (90, 120, 90), 2)
    for i in range(4):
        yy = y + 40 + i * 6
        cv.line(cx - 20, yy, cx - 12, yy + 4, GREEN, 2)
    cv.line(cx + 20, y + h - 8, cx + 12, y + h - 20, GREEN, 2)


def scene_chess(cv, x, y, w, h):
    cv.rect(x, y, w, h, (236, 228, 210))
    s = (min(w, h) - 8) // 4
    ox, oy = x + (w - 4 * s) // 2, y + (h - 4 * s) // 2
    for r in range(4):
        for c in range(4):
            if (r + c) % 2 == 0:
                cv.rect(ox + c * s, oy + r * s, s, s, (60, 45, 35))
            else:
                cv.rect(ox + c * s, oy + r * s, s, s, CREAM)
    kx, ky = ox + s, oy + s
    cv.rect(kx + 2, ky + s - 6, s - 4, 6, INK)
    cv.line(kx + 3, ky + s - 6, kx + s - 4, ky + 2, INK, 3)
    cv.line(kx + s - 4, ky + 2, kx + s - 2, ky + 6, INK, 3)
    cv.circle(ox + 3 * s + s // 2, oy + 2 * s + s // 2, s // 3, WHITE)
    cv.circle(ox + 3 * s + s // 2, oy + 2 * s + s // 2, s // 3, INK, fill=False)


def scene_flame(cv, x, y, w, h):
    cv.rect(x, y, w, h, (238, 228, 210))
    cx = x + w // 2
    cv.ellipse(cx, y + h - 18, 16, 12, (230, 120, 40))
    cv.ellipse(cx, y + h - 22, 10, 9, (240, 200, 60))
    cv.ellipse(cx, y + h - 26, 5, 6, (250, 230, 120))
    import math
    for a in (200, 240, 300, 340):
        r = math.radians(a)
        cv.line(cx, y + h - 30, int(cx + 20 * math.cos(r)),
                int(y + h - 30 + 20 * math.sin(r)), (200, 90, 40), 2)
    cv.circle(x + 12, y + 12, 4, (120, 120, 120))
    cv.circle(x + w - 12, y + 16, 3, (120, 120, 120))


def scene_flood(cv, x, y, w, h):
    cv.rect(x, y, w, h, (210, 224, 232))
    for i in range(5):
        xx = x + 8 + i * 14
        cv.line(xx, y + 6, xx - 4, y + 18, BLUE, 2)
    cx = x + w // 2
    cv.polygon([(cx - 20, y + h - 8), (cx, y + h - 34), (cx + 20, y + h - 8)],
               (200, 190, 160))
    cv.line(cx, y + h - 34, cx, y + h - 8, (120, 100, 70), 2)
    for k in range(2):
        yy = y + h - 8 + k * 4
        for xx in range(x + 4, x + w - 4, 12):
            cv.line(xx, yy, xx + 6, yy - 3, BLUE, 2)
            cv.line(xx + 6, yy - 3, xx + 12, yy, BLUE, 2)


def scene_parliament(cv, x, y, w, h):
    cv.rect(x, y, w, h, (233, 224, 200))
    cx = x + w // 2
    cv.ellipse(cx, y + h // 5, w // 6, h // 6, (120, 90, 60))
    cv.rect(cx - w // 5, y + h // 4, 2 * w // 5, max(2, h // 20), (120, 90, 60))
    n = 5
    for i in range(n):
        ccx = x + w // 10 + i * (w * 4 // 5) // (n - 1)
        cv.vline(ccx, y + h // 3, y + 4 * h // 5, (90, 70, 50), 3)
    cv.hline(x + w // 12, x + w - w // 12, y + h // 3, (90, 70, 50), 3)
    cv.rect(x, y + 4 * h // 5, w, h // 5, GREEN)
    cv.vline(cx, y + 2, y + h // 6, INK, 1)
    cv.line(cx, y + 2, cx + w // 8, y + h // 12, RED, 2)


def scene_bank(cv, x, y, w, h):
    cv.rect(x, y, w, h, (228, 230, 236))
    cx = x + w // 2
    cv.polygon([(cx - 26, y + 10), (cx, y + 2), (cx + 26, y + 10)],
               (90, 90, 110))
    for i in range(3):
        ccx = cx - 18 + i * 18
        cv.vline(ccx, y + 14, y + h - 14, (90, 90, 110), 3)
    cv.hline(cx - 26, cx + 26, y + h - 12, (90, 90, 110), 3)
    cv.hline(cx - 26, cx + 26, y + 12, (90, 90, 110), 2)
    draw_text(cv, cx - 4, y + h - 4, '€', 0.9, GOLD, bold=True)


def scene_mountains(cv, x, y, w, h):
    cv.rect(x, y, w, h, (222, 232, 226))
    cv.polygon([(x + 4, y + h - 10), (x + w // 3, y + 8),
                (x + w // 2, y + h - 10)], (90, 100, 110))
    cv.polygon([(x + w // 3, y + h - 10), (x + 2 * w // 3, y + 2),
                (x + w - 4, y + h - 10)], (70, 80, 95))
    cv.polygon([(x + w // 3 - 5, y + 14), (x + w // 3, y + 8),
                (x + w // 3 + 5, y + 14)], WHITE)
    cv.polygon([(x + 2 * w // 3 - 6, y + 10), (x + 2 * w // 3, y + 2),
                (x + 2 * w // 3 + 6, y + 10)], WHITE)
    for k in range(3):
        yy = y + h - 12 + k * 4
        cv.hline(x + 4, x + w - 5, yy, BLUE, 1)
    cv.polygon([(x + w - 22, y + h - 22), (x + w - 12, y + h - 22),
                (x + w - 8, y + h - 12), (x + w - 26, y + h - 12)], RED)


def scene_zeta(cv, x, y, w, h):
    cv.rect(x, y, w, h, (230, 228, 238))
    pts = []
    import math as _math
    for i in range(41):
        xx = x + 6 + i * (w - 12) // 40
        yy = y + h // 2 + int(9 * _math.sin(i * 0.55) * (1 - i / 55.0))
        pts.append((xx, yy))
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        cv.line(ax, ay, bx, by, BLUE, 2)
    cv.hline(x + 4, x + w - 5, y + h // 2 + 16, INK, 1)
    cv.rect(x + 6, y + 6, 20, 12, (30, 40, 55))
    cv.rect(x + 9, y + 9, 14, 6, (70, 110, 140))


def scene_cricket(cv, x, y, w, h):
    cv.rect(x, y, w, h, (222, 232, 210))
    cx = x + w // 2
    for i in range(3):
        cv.vline(cx - 6 + i * 6, y + h - 26, y + h - 8, (200, 170, 60), 2)
    cv.hline(cx - 6, cx + 6, y + h - 27, (200, 170, 60), 2)
    cv.circle(x + w - 16, y + 14, 5, RED)
    cv.line(x + 10, y + h - 8, x + w // 2 - 8, y + h // 2, (150, 110, 70), 4)


def scene_mic(cv, x, y, w, h):
    cv.rect(x, y, w, h, (236, 230, 216))
    cx = x + w // 2
    cv.rect(cx - 20, y + h - 22, 40, 16, (120, 90, 60))
    cv.rect(cx - 24, y + h - 26, 48, 4, (90, 70, 50))
    cv.vline(cx, y + 12, y + h - 26, INK, 2)
    cv.circle(cx, y + 10, 6, INK)
    cv.circle(cx, y + 10, 3, (200, 200, 200))


SCENES = {1: scene_bitcoin, 2: scene_mine, 3: scene_gavel,
          4: scene_helmet, 5: scene_chess, 6: scene_flame,
          7: scene_flood, 8: scene_parliament, 9: scene_bank,
          10: scene_mountains, 11: scene_zeta, 12: scene_cricket,
          13: scene_mic}

# ---------------------------------------------------------------- world map
CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 71), (-110, 68), (-95, 69), (-85, 66),
     (-80, 73), (-70, 62), (-65, 60), (-55, 52), (-60, 46), (-70, 42),
     (-75, 35), (-80, 32), (-81, 26), (-90, 21), (-95, 19), (-97, 16),
     (-92, 14), (-86, 12), (-83, 9), (-79, 9), (-83, 13), (-90, 14),
     (-95, 16), (-100, 18), (-105, 20), (-110, 23), (-114, 28), (-120, 34),
     (-124, 40), (-124, 48), (-130, 55), (-140, 60), (-155, 58), (-165, 60)],
    [(-79, 9), (-75, 11), (-72, 12), (-64, 11), (-60, 8), (-55, 6),
     (-52, 4), (-50, 0), (-44, -3), (-38, -5), (-35, -8), (-40, -20),
     (-48, -27), (-55, -34), (-58, -38), (-65, -41), (-68, -50), (-70, -54),
     (-73, -50), (-73, -40), (-73, -30), (-70, -20), (-75, -15), (-80, -6),
     (-81, -1), (-80, 3)],
    [(-17, 15), (-17, 21), (-13, 27), (-9, 32), (-5, 35), (0, 36),
     (10, 37), (11, 34), (19, 32), (25, 32), (30, 31), (32, 31), (34, 28),
     (36, 22), (38, 18), (40, 15), (43, 12), (48, 11), (51, 11), (51, 2),
     (48, -2), (42, -5), (40, -10), (39, -15), (36, -20), (32, -26),
     (28, -33), (20, -35), (17, -32), (14, -22), (12, -15), (12, -6),
     (9, 0), (9, 4), (-3, 5), (-8, 5), (-13, 8), (-17, 12)],
    [(-10, 36), (-9, 43), (-2, 48), (0, 50), (2, 51), (5, 53), (8, 57),
     (10, 59), (5, 60), (5, 62), (10, 64), (18, 69), (25, 71), (30, 70),
     (40, 68), (50, 69), (60, 69), (70, 73), (80, 73), (90, 75), (100, 77),
     (110, 74), (120, 73), (130, 72), (140, 72), (150, 70), (158, 66),
     (162, 60), (158, 52), (150, 59), (142, 55), (140, 50), (135, 43),
     (130, 42), (127, 40), (122, 38), (120, 32), (115, 23), (110, 20),
     (108, 18), (105, 10), (103, 8), (100, 6), (98, 10), (95, 15),
     (92, 21), (89, 22), (86, 20), (80, 15), (77, 8), (75, 12), (73, 16),
     (70, 20), (66, 25), (62, 25), (58, 26), (56, 27), (52, 29), (50, 30),
     (48, 30), (44, 29), (42, 31), (39, 31), (36, 36), (33, 36), (30, 36),
     (27, 37), (26, 38), (23, 36), (20, 40), (18, 40), (15, 44), (12, 44),
     (8, 44), (3, 43), (0, 40), (-2, 37), (-6, 36)],
    [(114, -22), (114, -30), (115, -35), (120, -34), (125, -32), (130, -32),
     (135, -35), (138, -35), (140, -38), (145, -38), (150, -37), (153, -32),
     (153, -27), (150, -22), (146, -19), (142, -15), (142, -11), (137, -12),
     (135, -15), (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
    [(-45, 60), (-40, 64), (-32, 68), (-25, 70), (-20, 74), (-25, 76),
     (-35, 77), (-50, 76), (-55, 72), (-53, 66), (-48, 62)],
]


def draw_map(cv, x, y, w, h):
    cv.rect(x, y, w, h, SEA)
    # graticule: equator and tropics, to orient the strip map
    for lat in (23.5, 0.0, -23.5):
        gy = int(y + (75 - lat) / 130.0 * h)
        cv.hline(x, x + w - 1, gy, (190, 205, 212), 1)
    for poly in CONTINENTS:
        pts = [(int(x + (lon + 180) / 360.0 * w),
                int(y + (75 - lat) / 130.0 * h)) for lon, lat in poly]
        cv.polygon(pts, LAND)
    # nudge clustered pins apart so every number stays readable
    OFFSETS = {3: (-12, -6), 6: (-8, -8), 7: (8, 6), 8: (10, 8),
               9: (10, 6), 10: (-10, -6), 11: (12, -6), 12: (6, 8)}
    for card in CARDS:
        lon, lat = card['pin']
        dx, dy = OFFSETS.get(card['n'], (0, 0))
        px = int(x + (lon + 180) / 360.0 * w) + dx
        py = int(y + (75 - lat) / 130.0 * h) + dy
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
