"""Full-screen and label pictures that carried Japanese text (found by the 2026-11-24 graphics audit).

The picture sets are LZSS streams that decode to {u16 w, u16 h, 16 x RGBA5551, CI4 pixels}; the big pages
are stored bottom-up.  Each stream is followed (4-byte aligned) by its record {u16 length, u16 0, u32 RAM
pointer}; the loaders find a picture through a table of record pointers, so a picture can be replaced in
place as long as the new stream is not longer than the old one (the record's length is rewritten).

  0x957D54  tournament invitation (288x216): the notice pinned up for the Sea King tournament
  0x95B5C4  Taku's handwritten letter (288x216), drawn over the story background
  0x1702F8  report card frame (288x216): title and the four row labels
  0x13A54C  "big catch" stamp (32x16) of the Fishing Note
  0x166570  "Pause" label (64x16)

  python3 tools/pages.py        -> build/pages/*.png  (original | English, 3x)
"""
import os, random, struct, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from hud import lzenc
import hud_letters

GAME = os.path.dirname(HERE)
ROM = os.path.join(GAME, 'rom', 'original.z64')


def lz(src, start, outlen):
    out = bytearray(); i = start; flags = 0
    while len(out) < outlen:
        flags >>= 1
        if not flags & 0x100:
            flags = src[i] | 0xFF00; i += 1
        if flags & 1:
            out.append(src[i]); i += 1
        else:
            b0, b1 = src[i], src[i + 1]; i += 2
            pos = b0 | ((b1 & 0xF0) << 4); ln = (b1 & 0xF) + 3
            s = len(out) - (((len(out) - pos) & 0xFFF) or 0x1000)
            for k in range(ln):
                out.append(out[s + k] if s + k >= 0 else 0)
    return bytes(out[:outlen]), i


def lzpack(data):
    """LZSS with an optimal parse (a literal costs 9 bits, a match 17): a few percent tighter than the
    greedy packer in hud.py, which matters because a picture must fit in its old slot"""
    n = len(data)
    best = [(0, 0)] * n                       # longest match (length, source) at each position
    heads = {}
    for i in range(n):
        key = data[i:i + 3]
        if len(key) == 3:
            bl, bj = 0, 0
            lst = heads.get(key, ())
            maxlen = min(18, n - i)
            for j in reversed(lst):
                if i - j > 4095: break
                l = 3
                while l < maxlen and data[j + l] == data[i + l]: l += 1
                if l > bl:
                    bl, bj = l, j
                    if l == maxlen: break
            best[i] = (bl, bj)
            heads.setdefault(key, []).append(i)
    cost = [0] * (n + 1); step = [1] * n
    for i in range(n - 1, -1, -1):
        c, st = 9 + cost[i + 1], 1
        for l in range(3, best[i][0] + 1):
            if 17 + cost[i + l] < c: c, st = 17 + cost[i + l], l
        cost[i], step[i] = c, st
    out = bytearray(); i = 0
    while i < n:
        fp = len(out); out.append(0); flags = 0
        for bit in range(8):
            if i >= n: break
            if step[i] == 1:
                flags |= 1 << bit; out.append(data[i]); i += 1
            else:
                pos = best[i][1] & 0xFFF
                out.append(pos & 0xFF); out.append(((pos >> 8) << 4) | (step[i] - 3)); i += step[i]
        out[fp] = flags
    return bytes(out)


class Pic:
    """one picture: px[y][x] palette indices in display order (top row first when flip is set)"""
    def __init__(self, rom, off, flip=True):
        self.off = off; self.flip = flip
        head, _ = lz(rom, off, 4)
        self.w, self.h = struct.unpack('>HH', head)
        data, end = lz(rom, off, 36 + self.w * self.h // 2)
        self.clen = end - off
        rec = (end + 3) & ~3
        assert struct.unpack('>H', rom[rec:rec + 2])[0] == self.clen, hex(off)
        self.rec = rec
        self.pal = list(struct.unpack('>16H', data[4:36]))
        flat = []
        for b in data[36:]:
            flat += [b >> 4, b & 15]
        rows = [flat[y * self.w:(y + 1) * self.w] for y in range(self.h)]
        self.px = rows[::-1] if flip else rows

    def rgb(self, bg=(70, 90, 120)):
        im = Image.new('RGB', (self.w, self.h)); p = im.load()
        cols = []
        for v in self.pal:
            cols.append((((v >> 11) & 31) * 255 // 31, ((v >> 6) & 31) * 255 // 31, ((v >> 1) & 31) * 255 // 31)
                        if v & 1 else bg)
        for y in range(self.h):
            for x in range(self.w):
                p[x, y] = cols[self.px[y][x]]
        return im

    def stream(self):
        rows = self.px[::-1] if self.flip else self.px
        body = bytearray()
        for r in rows:
            for x in range(0, self.w, 2):
                body.append(r[x] << 4 | r[x + 1])
        return lzpack(struct.pack('>HH16H', self.w, self.h, *self.pal) + bytes(body))

    def patch(self, rom, slot=None):
        """write the picture back; `slot` = (ROM offset, size) of a dead stream in the same block to use
        instead when the picture no longer fits its own place (the record is pointed at it)"""
        s = self.stream()
        off, room = slot if slot else (self.off, self.clen)
        assert len(s) <= room, 'picture 0x%X grew: %d > %d bytes' % (self.off, len(s), room)
        rom[off:off + len(s)] = s
        ptr = struct.unpack('>I', rom[self.rec + 4:self.rec + 8])[0] + off - self.off
        rom[self.rec:self.rec + 8] = struct.pack('>HHI', len(s), 0, ptr)
        return len(s)


# ---------------------------------------------------------------- lettering helpers
EXTRA = {
    ':': ['', '', '', '', '#', '', '', '', '', '#'],
    '!': ['#', '#', '#', '#', '#', '#', '#', '', '', '#'],
    '?': ['.###.', '#...#', '....#', '....#', '...#.', '..#..', '..#..', '', '', '..#..'],
}


def printed_font():
    f = dict(hud_letters.font())
    for c, r in EXTRA.items():
        f[c] = hud_letters.glyph(r)
    return f


def measure(font, text, gap=1, space=4):
    w = 0
    for c in text:
        w += space if c == ' ' else len(font[c][0]) + gap
    return w - gap


def draw_text(px, font, text, x, y, ink, soft=None, gap=1, space=4):
    """1 px printed lettering; `soft` (a palette index) rounds the inside corners like the original's
    slightly blurred print"""
    on = set()
    for c in text:
        if c == ' ':
            x += space; continue
        g = font[c]
        for r, row in enumerate(g):
            for k, v in enumerate(row):
                if v: on.add((x + k, y + r))
        x += len(g[0]) + gap
    if soft is not None:
        for (a, b) in list(on):
            for dx, dy in ((1, 1), (-1, 1)):
                q = (a + dx, b + dy)
                if q in on:
                    for c2 in ((a + dx, b), (a, b + dy)):
                        if c2 not in on: px[c2[1]][c2[0]] = soft
    for (a, b) in on:
        px[b][a] = ink
    return x


def centre(px, font, text, cx, y, ink, soft=None):
    return draw_text(px, font, text, cx - measure(font, text) // 2, y, ink, soft)


def unprint(px, box, level, seed=1, reach=3, tol=2):
    """Take dark lettering off a lighter textured ground inside box (x0, y0, x1, y1): every pixel clearly
    darker than the ground around it is replaced by a clean pixel copied from close by, so the paper's own
    grain and shading stay.  `level` maps a palette index to its brightness rank."""
    x0, y0, x1, y1 = box
    H, W = len(px), len(px[0])
    val = [[level[v] for v in row] for row in px]

    def filt(src, fn):
        out = [row[:] for row in src]
        for y in range(max(0, y0 - reach), min(H, y1 + reach)):
            for x in range(max(0, x0 - reach), min(W, x1 + reach)):
                out[y][x] = fn(src[yy][xx] for yy in range(max(0, y - reach), min(H, y + reach + 1))
                               for xx in range(max(0, x - reach), min(W, x + reach + 1)))
        return out
    closed = filt(filt(val, max), min)
    bad = set()
    for y in range(y0, y1):
        for x in range(x0, x1):
            if closed[y][x] - val[y][x] >= tol:
                bad.add((x, y))
    grown = set(bad)
    for (x, y) in bad:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                grown.add((x + dx, y + dy))
    rnd = random.Random(seed)
    src = [row[:] for row in px]
    for (x, y) in sorted(grown):
        want = closed[y][x]
        pick = None
        for _ in range(60):
            xx = x + rnd.randint(-9, 9); yy = y + rnd.randint(-9, 9)
            if 0 <= xx < W and 0 <= yy < H and (xx, yy) not in grown and abs(val[yy][xx] - want) <= 1 \
               and closed[yy][xx] - val[yy][xx] < tol:
                pick = src[yy][xx]; break
        if pick is None:
            pick = min(range(16), key=lambda i: abs(level[i] - want) if level[i] >= 0 else 99)
        px[y][x] = pick


# ---------------------------------------------------------------- tournament invitation
INVITE_TITLE = 'Tournament Invitation'
INVITE = ['The Mayor is holding',
          'a fishing tournament.',
          'The target this time is a Beakfish',
          'grown to about 90 cm, the fish',
          'known as the legendary Sea King.',
          'The first to land it wins.',
          'Bring your catch to the Mayor.',
          'We look forward to seeing you there.']
INVITE_SIGN = 'The Tournament Committee'


def invitation(rom):
    p = Pic(rom, 0x957D54)
    # greys 7..15 by brightness; 2 (the darkest) is also used as ink
    level = {i: -1 for i in range(16)}
    for i in range(7, 16): level[i] = i - 6
    level[2] = 0
    for i in (0, 1, 3, 4, 5, 6): level[i] = 20          # seal and frame colours: never treated as ink
    f = printed_font()
    unprint(p.px, (14, 34, 272, 178), level)
    unprint(p.px, (140, 184, 235, 206), level, seed=3)   # signature, up to the seal
    # the signature's last kana ran over the seal: take the grey ink out of the seal and close the red
    # strokes it had cut (a gap with red on both sides becomes red again); the seal itself is untouched
    gone = []
    for y in range(182, 205):
        for x in range(235, 268):
            if p.px[y][x] in (2, 7, 8, 9, 10, 11, 12, 13):
                p.px[y][x] = 15; gone.append((x, y))
    for _ in range(2):
        for (x, y) in gone:
            if p.px[y][x] != 15: continue
            if (p.px[y][x - 1] < 2 and p.px[y][x + 1] < 2) or (p.px[y - 1][x] < 2 and p.px[y + 1][x] < 2):
                p.px[y][x] = 0
    centre(p.px, f, INVITE_TITLE, 144, 38, 7, 10)
    for i, line in enumerate(INVITE):
        centre(p.px, f, line, 144, 59 + 14 * i, 7, 10)
    w = measure(f, INVITE_SIGN)
    draw_text(p.px, f, INVITE_SIGN, 233 - w, 189, 7, 10)
    return p


# ---------------------------------------------------------------- Taku's letter (pen hand)
# The Japanese is written with a thin pen: 1 px strokes whose pixels vary in shade (palette 0 dark .. 4
# light) like ink skipping on paper, loose baselines, letters leaning right.  The English is written the
# same way: each letter is a pen path (units: x-height 6, ascender 10, descender -3, baseline 0), traced
# with a 1 px nib, sheared to the right, with a little bounce and size change per letter.
import math


def _arc(cx, cy, rx, ry, a0, a1):
    n = max(6, int(abs(a1 - a0) / 10))
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _L(*pts): return list(pts)
def _bowl(cx, cy, rx, ry, a=100): return _arc(cx, cy, rx, ry, a, a - 360)


HAND = {
    'a': (5.0, [_bowl(2.2, 2.9, 2.2, 2.9, 30), _L((4.4, 6.0), (4.4, 1.0)) + _arc(5.3, 1.0, 0.9, 1.0, 180, 280)]),
    'b': (4.8, [_L((0.2, 10), (0, 0)), _arc(2.4, 2.9, 2.3, 2.9, 170, -170)]),
    'c': (4.2, [_arc(2.4, 3.0, 2.4, 3.0, 50, 310)]),
    'd': (5.0, [_bowl(2.3, 2.9, 2.3, 2.9, 30), _L((4.8, 10), (4.6, 1.0)) + _arc(5.5, 1.0, 0.9, 1.0, 180, 280)]),
    'e': (4.6, [_L((0.3, 3.1), (4.3, 3.4)) + _arc(2.3, 3.0, 2.2, 3.0, 8, 300)]),
    'f': (3.4, [_arc(2.6, 8.4, 1.6, 1.6, 20, 180) + _L((1.0, 0)), _L((0, 5.8), (3.2, 6.1))]),
    'g': (4.8, [_bowl(2.3, 3.1, 2.3, 2.9, 30), _L((4.6, 6), (4.6, -1.0)) + _arc(2.4, -1.0, 2.2, 2.0, 0, -160)]),
    'h': (4.8, [_L((0.2, 10), (0, 0)), _L((0, 3.2)) + _arc(2.3, 3.6, 2.3, 2.4, 180, 0) + _L((4.6, 0.8)) + _arc(5.4, 0.9, 0.8, 0.9, 180, 270)]),
    'i': (1.4, [_L((0.4, 6), (0.4, 1.0)) + _arc(1.3, 1.0, 0.9, 1.0, 180, 280), _L((0.5, 8.4), (0.6, 8.6))]),
    'j': (2.2, [_L((1.8, 6), (1.8, -1.2)) + _arc(0.4, -1.2, 1.4, 1.8, 0, -140), _L((1.9, 8.4), (2.0, 8.6))]),
    'k': (4.4, [_L((0.2, 10), (0, 0)), _L((3.8, 6), (0.1, 2.4)), _L((1.4, 3.6), (4.2, 0))]),
    'l': (1.2, [_L((0.3, 10), (0.1, 0.6), (0.5, 0))]),
    'm': (7.4, [_L((0, 6), (0, 0)), _L((0, 3.6)) + _arc(1.8, 4.0, 1.8, 2.0, 180, 0) + _L((3.6, 0)), _L((3.6, 3.8)) + _arc(5.4, 4.0, 1.8, 2.0, 180, 0) + _L((7.2, 0.8)) + _arc(8.0, 0.9, 0.8, 0.9, 180, 270)]),
    'n': (4.8, [_L((0, 6), (0, 0)), _L((0, 3.2)) + _arc(2.3, 3.6, 2.3, 2.4, 180, 0) + _L((4.6, 0.8)) + _arc(5.4, 0.9, 0.8, 0.9, 180, 270)]),
    'o': (4.8, [_bowl(2.4, 3.0, 2.4, 3.0, 110)]),
    'p': (4.8, [_L((0, 6), (0.1, -3)), _arc(2.4, 3.1, 2.3, 2.9, 170, -170)]),
    'q': (4.8, [_bowl(2.3, 3.1, 2.3, 2.9, 30), _L((4.6, 6), (4.6, -3))]),
    'r': (3.6, [_L((0, 6), (0, 0)), _L((0, 3.2)) + _arc(2.4, 3.4, 2.4, 2.6, 180, 60)]),
    's': (4.0, [_arc(2.1, 4.5, 1.9, 1.5, 25, 270) + _arc(2.1, 1.5, 2.0, 1.5, 90, -160)]),
    't': (3.4, [_L((1.1, 9), (1.0, 1.4)) + _arc(2.4, 1.4, 1.4, 1.4, 180, 285), _L((0, 5.9), (3.2, 6.2))]),
    'u': (4.8, [_L((0, 6), (0, 2.4)) + _arc(2.3, 2.4, 2.3, 2.4, 180, 360) + _L((4.6, 6)), _L((4.6, 6), (4.6, 1.0)) + _arc(5.5, 1.0, 0.9, 1.0, 180, 280)]),
    'v': (4.6, [_L((0, 6), (2.2, 0), (4.6, 6.2))]),
    'w': (6.6, [_L((0, 6), (1.6, 0), (3.3, 4.8), (5.0, 0), (6.6, 6.2))]),
    'x': (4.4, [_L((0, 6), (4.4, 0)), _L((4.4, 6), (0, 0))]),
    'y': (4.8, [_L((0, 6), (2.4, 0.6)), _L((4.8, 6), (2.0, -2.4), (0.6, -3.0))]),
    'z': (4.2, [_L((0, 6), (4.2, 6), (0, 0), (4.4, 0))]),
    'A': (6.2, [_L((0, 0), (3.2, 10), (6.2, 0)), _L((1.4, 3.6), (5.0, 3.8))]),
    'B': (5.4, [_L((0, 0), (0, 10), (2.6, 10)) + _arc(2.6, 7.6, 2.4, 2.4, 90, -90) + _L((0, 5.2), (2.8, 5.2)) + _arc(2.8, 2.6, 2.6, 2.6, 90, -90) + _L((0, 0))]),
    'D': (6.0, [_L((0, 0), (0, 10), (2.0, 10)) + _arc(2.0, 5, 3.8, 5, 90, -90) + _L((0, 0))]),
    'H': (5.8, [_L((0.2, 0), (0, 10)), _L((5.8, 0), (5.6, 10)), _L((0, 5.0), (5.8, 5.4))]),
    'I': (3.2, [_L((1.6, 0), (1.6, 10)), _L((0, 10), (3.2, 10)), _L((0, 0), (3.2, 0))]),
    'K': (5.6, [_L((0.2, 0), (0, 10)), _L((5.4, 10), (0, 3.6)), _L((1.8, 5.6), (5.8, 0))]),
    'R': (5.8, [_L((0, 0), (0, 10), (2.8, 10)) + _arc(2.8, 7.4, 2.7, 2.6, 90, -90) + _L((0, 4.8)), _L((2.6, 4.8), (5.8, 0))]),
    'S': (5.4, [_arc(2.8, 7.5, 2.6, 2.5, 25, 270) + _arc(2.8, 2.5, 2.7, 2.5, 90, -155)]),
    'T': (6.2, [_L((0, 9.8), (6.4, 10.2)), _L((3.2, 10), (3.0, 0))]),
    'U': (6.0, [_L((0, 10), (0, 3.2)) + _arc(3.0, 3.2, 3.0, 3.2, 180, 360) + _L((6.0, 10))]),
    'W': (8.4, [_L((0, 10), (2.0, 0), (4.2, 7.2), (6.4, 0), (8.4, 10))]),
    'C': (6.2, [_arc(3.4, 5, 3.4, 5, 45, 315)]),
    'G': (6.6, [_arc(3.3, 5, 3.3, 5, 45, 335) + _L((6.4, 4.4), (3.8, 4.4))]),
    'N': (6.0, [_L((0, 0), (0.2, 10), (5.8, 0), (6.0, 10))]),
    'Y': (6.0, [_L((0, 10), (3.0, 5.0), (6.0, 10)), _L((3.0, 5.0), (2.8, 0))]),
    '.': (1.2, [_L((0.3, 0.3), (0.5, 0.5))]),
    ',': (1.4, [_L((0.6, 0.6), (0.5, 0.0), (0.0, -1.4))]),
    "'": (1.2, [_L((0.6, 10), (0.3, 8.2))]),
    '?': (4.2, [_arc(2.1, 7.6, 2.0, 2.3, 170, -60) + _L((2.0, 4.2), (2.0, 2.8)), _L((2.0, 0.3), (2.1, 0.5))]),
    '!': (1.2, [_L((0.5, 10), (0.4, 2.8)), _L((0.4, 0.3), (0.5, 0.5))]),
    '-': (3.0, [_L((0, 3.4), (3.0, 3.6))]),
}


def hand_width(text, size=1.0, track=1.3, space=3.4):
    w = 0
    for c in text:
        w += space * size if c == ' ' else (HAND[c][0] + track) * size
    return w


def hand_write(px, text, x, y, rnd, size=1.0, slant=0.18, track=1.3, space=3.4, shades=(0, 0, 0, 1, 1, 1, 2),
               drift=0.0, edge=(1, 2, 2, 3, 3, 4), body=0.6, clear=5):
    """write `text` with its baseline at row y, starting at column x; returns the end column"""
    H, W = len(px), len(px[0])
    for c in text:
        if c == ' ':
            x += space * size + rnd.uniform(-0.4, 0.6); continue
        wdt, strokes = HAND[c]
        sz = size * rnd.uniform(0.94, 1.06)
        by = y + rnd.uniform(-0.5, 0.5)
        sl = slant + rnd.uniform(-0.04, 0.04)
        last = None
        for st in strokes:
            pts = [(x + (u + v * sl) * sz, by - v * sz) for u, v in st]
            if len(pts) == 1: pts = pts * 2
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                n = max(1, int(max(abs(x1 - x0), abs(y1 - y0)) * 2))
                for k in range(n + 1):
                    qx = int(round(x0 + (x1 - x0) * k / n)); qy = int(round(y0 + (y1 - y0) * k / n))
                    if (qx, qy) != last and 0 <= qx < W - 1 and 0 <= qy < H:
                        px[qy][qx] = rnd.choice(shades)
                        # the pen is a little over 1 px wide: a paler pixel beside most of the stroke
                        if px[qy][qx + 1] == clear and rnd.random() < body:
                            px[qy][qx + 1] = rnd.choice(edge)
                        last = (qx, qy)
        x += (wdt + track) * sz
        y += drift
    return x


LETTER = ["It's been a while. How are you?",
          "The other day I read in a book about",
          "a fish that nests in clean rivers,",
          "the pair raising their young together.",
          "I forget its name, but they say it is",
          "also called the River King.",
          "It must be a lovely fish.",
          "Work at the dam keeps me",
          "busy, but I'd love to see it."]
LETTER_Y = [24, 39, 55, 69, 85, 99, 114, 130, 146]      # baselines: the original's nine lines
LETTER_X = [30, 22, 18, 20, 26, 18, 28, 20, 18]
LETTER_END = ('Until next time...', 42, 186)
LETTER_SIGN = ('Taku', 186, 187)


def letter(rom):
    p = Pic(rom, 0x95B5C4)
    px = p.px
    # the handwriting is every pixel of shade 0..3 plus the shade-4 pixels touching it; the frost
    # speckles are shade 4 only and stay, like the bellflowers (indices 6..14)
    gone = set()
    for y in list(range(10, 150)) + list(range(163, 192)):
        for x in range(p.w):
            if px[y][x] <= 3: gone.add((x, y))
    for _ in range(2):
        add = set()
        for (x, y) in gone:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    xx, yy = x + dx, y + dy
                    if 0 <= xx < p.w and 0 <= yy < p.h and px[yy][xx] == 4 and (xx, yy) not in gone:
                        add.add((xx, yy))
        gone |= add
    for (x, y) in gone:
        px[y][x] = 5
    rnd = random.Random(64)
    for line, y, x in zip(LETTER, LETTER_Y, LETTER_X):
        hand_write(px, line, x, y, rnd, size=1.2, drift=rnd.uniform(-0.012, 0.012))
    t, x, y = LETTER_END
    hand_write(px, t, x, y, rnd, size=1.2)
    t, x, y = LETTER_SIGN
    hand_write(px, t, x, y, rnd, size=1.5)
    return p


# ---------------------------------------------------------------- report card frame
# Title: heavy 2 px gothic between two diamonds on the grey bar.  Row labels: the game's 1 px lettering
# in maroon (12) with a pale shadow (11) right of and below each stroke, on slate cells 34 px wide.
RC_BOLD = {
    'R': ['#######..', '########.', '##....###', '##.....##', '##.....##', '##....###', '########.', '#######..',
          '##..###..', '##...###.', '##....###', '##.....##'],
    'C': ['..#####..', '.#######.', '###...###', '##.....##', '##.......', '##.......', '##.......', '##.......',
          '##.....##', '###...###', '.#######.', '..#####..'],
    'e': ['', '', '', '', '..####..', '.######.', '##....##', '########', '########', '##......', '.######.',
          '..#####.'],
    'p': ['', '', '', '', '##.###..', '#######.', '###..###', '##....##', '##....##', '###..###', '#######.',
          '##.###..', '##......', '##......', '##......'],
    'o': ['', '', '', '', '..####..', '.######.', '###..###', '##....##', '##....##', '###..###', '.######.',
          '..####..'],
    'r': ['', '', '', '', '##.###', '######', '###...', '##....', '##....', '##....', '##....', '##....'],
    't': ['', '.##...', '.##...', '.##...', '######', '######', '.##...', '.##...', '.##...', '.##...', '.#####',
          '..####'],
    'a': ['', '', '', '', '.#####..', '#######.', '.....###', '.#######', '########', '##...###', '########',
          '.####.##'],
    'd': ['......##', '......##', '......##', '......##', '..###.##', '.#######', '###..###', '##....##',
          '##....##', '###..###', '.#######', '..###.##'],
}
RC_ROWS = [(17, 'Fish'), (65, 'Animal'), (113, 'Bug'), (161, 'Plant')]     # first inside row of each label


def report_card(rom):
    p = Pic(rom, 0x1702F8)
    px = p.px
    rnd = random.Random(7)
    # title bar: lift the right diamond, clear the kanji back to the bar's own column shading (row 15 is
    # clean), write the title and set the diamond down after it
    dia = [[px[y][x] for x in range(108, 121)] for y in range(0, 10)]
    for y in range(0, 15):
        for x in range(32, 122):
            px[y][x] = px[15][min(287, max(0, x + rnd.choice((-1, 0, 0, 1))))]
    x = 36
    for c in 'Report Card':
        if c == ' ':
            x += 6; continue
        g = RC_BOLD[c]
        w = max(len(r) for r in g)
        for r, row in enumerate(g):
            for k, ch in enumerate(row):
                if ch == '#': px[1 + r][x + k] = 10
        x += w + 2
    x += 3
    for y in range(10):
        for k in range(13):
            if dia[y][k] in (10, 6, 7): px[y][x + k] = dia[y][k]
    # row labels
    f = printed_font()
    for top, word in RC_ROWS:
        for y in range(top, top + 15):
            for xx in range(11, 45):
                if px[y][xx] in (11, 12): px[y][xx] = 8
        w = measure(f, word)
        on = set()
        x0 = 11 + (34 - w) // 2
        tmp = [[0] * 64 for _ in range(16)]
        draw_text(tmp, f, word, 2, 1, 1)
        for y in range(16):
            for xx in range(64):
                if tmp[y][xx]: on.add((x0 - 2 + xx, top + 1 + y))
        for (a, b) in on:
            for q in ((a + 1, b), (a, b + 1)):
                if q not in on and px[q[1]][q[0]] == 8: px[q[1]][q[0]] = 11
        for (a, b) in on:
            px[b][a] = 12
    return p


# ---------------------------------------------------------------- small labels
BIG = ['#####....###...####.',
       '#....#....#...#....#',
       '#....#....#...#.....',
       '#....#....#...#.....',
       '#....#....#...#.....',
       '#####.....#...#..###',
       '#....#....#...#....#',
       '#....#....#...#....#',
       '#....#....#...#....#',
       '#....#....#...#....#',
       '#####....###...####.']


def big_stamp(rom):
    """Fishing Note stamp for a trophy-size catch: red frame kept, the two kanji become BIG"""
    p = Pic(rom, 0x13A54C)
    for y in range(1, 15):
        for x in range(3, 29):
            p.px[y][x] = 1
    for y, row in enumerate(BIG):
        for x, ch in enumerate(row):
            if ch == '#': p.px[2 + y][6 + x] = 0
    return p


PAUSE_GLYPHS = [
    ['.#####...', '.#....##.', '.#......#', '.#......#', '.#......#', '.#.....##', '.######..', '.#.......',
     '.#.......', '.#.......', '.#.......', '.#.......', '##.......'],
    ['........', '........', '........', '........', '.####...', '#....#..', '.....#..', '.....#..', '..####..',
     '.##..#..', '#....#..', '#...##..', '.###..##'],
    ['.......', '.......', '.......', '.......', '#....#.', '#....#.', '#....#.', '#....#.', '#....#.', '#....#.',
     '#....#.', '#...##.', '.###.##'],
    ['......', '......', '......', '......', '.####.', '#....#', '#.....', '.##...', '...##.', '.....#', '.....#',
     '#...##', '.####.'],
    ['.......', '.......', '.......', '.......', '..###..', '.#...#.', '#.....#', '#.....#', '######.', '#......',
     '#......', '.#...##', '..###..'],
]


def pause_label(rom):
    """the white brush kana on the green button, in the same hand as the title screen's Start"""
    p = Pic(rom, 0x166570)
    for y in range(1, 15):
        for x in range(2, 62):
            if p.px[y][x] == 1: p.px[y][x] = 2
    rows = [''.join(g[y] + '..' for g in PAUSE_GLYPHS)[:-2] for y in range(13)]
    x0 = (64 - len(rows[0])) // 2 + 1
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == '#': p.px[1 + y][x0 + x] = 1
    return p


# ---------------------------------------------------------------- postcard pictures
# Greeting pictures the player can put on a postcard.  Four carry a written greeting; the two red New Year
# seals (0x1880A8, 0x188588) and the paper fan with its one brushed kanji (0x18B980) are left as the
# Japanese objects they are.  The greetings are brush writing drawn soft over a 15-step ramp (index 0 =
# full ink, 14 = palest, 15 = clear), so the English is brushed the same way: the pen paths of HAND with a
# round brush that swells in mid-stroke and thins at both ends.
def brush_write(cov, text, x, y, rnd, size=1.6, width=1.4, slant=0.22, track=1.6, space=3.6):
    H, W = len(cov), len(cov[0])
    for c in text:
        if c == ' ':
            x += space * size; continue
        wdt, strokes = HAND[c]
        sz = size * rnd.uniform(0.95, 1.05)
        by = y + rnd.uniform(-0.7, 0.7)
        sl = slant + rnd.uniform(-0.04, 0.04)
        for st in strokes:
            pts = [(x + (u + v * sl) * sz, by - v * sz) for u, v in st]
            if len(pts) == 1: pts = pts * 2
            seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
            total = sum(seg) or 1.0
            done = 0.0
            for (a, b), ln in zip(zip(pts, pts[1:]), seg):
                n = max(1, int(ln * 3))
                for k in range(n + 1):
                    t = (done + ln * k / n) / total
                    r = width * (0.35 + 0.75 * math.sin(math.pi * min(1.0, t * 1.15 + 0.05)) ** 0.8)
                    if total < 2.5: r = width * 0.9                      # dots
                    cx = a[0] + (b[0] - a[0]) * k / n; cy = a[1] + (b[1] - a[1]) * k / n
                    for yy in range(int(cy - r - 1), int(cy + r + 2)):
                        for xx in range(int(cx - r - 1), int(cx + r + 2)):
                            if 0 <= xx < W and 0 <= yy < H:
                                v = r + 0.5 - math.hypot(xx - cx, yy - cy)
                                if v > cov[yy][xx]: cov[yy][xx] = min(1.0, v)
                done += ln
        x += (wdt + track) * sz
    return x


def brush_width(text, size, track=1.6, space=3.6):
    return sum(space * size if c == ' ' else (HAND[c][0] + track) * size for c in text) - track * size


def _greeting(rom, off, keep, lines, size, width, seed, levels=None):
    """clear the old writing (every ink pixel for which keep(x, y) is false) and brush `lines`
    [(text, baseline)] centred on the picture"""
    p = Pic(rom, off)
    for y in range(p.h):
        for x in range(p.w):
            if p.px[y][x] != 15 and not keep(x, y): p.px[y][x] = 15
    cov = [[0.0] * p.w for _ in range(p.h)]
    rnd = random.Random(seed)
    for text, base in lines:
        w = brush_width(text, size)
        brush_write(cov, text, (p.w - w) / 2 - 1, base, rnd, size, width)
    for y in range(p.h):
        for x in range(p.w):
            c = cov[y][x]
            if c >= 0.08:
                idx = 14 - int(round(c * 14))
                if levels: idx = min(levels, key=lambda v: abs(v - idx))     # fewer shades pack tighter
                if idx < p.px[y][x]: p.px[y][x] = idx
    return p


def _ring_keeper(rom, off, depth=0.1):
    """keep-test for a brushed ring with writing inside that touches it: at every angle the ring is the
    outermost ink, so a pixel is kept when it lies within `depth` (as a fraction of the radius) of the
    outermost ink pixel in its direction.  The hand-drawn ring stays exactly as it is, wobbles and all."""
    p = Pic(rom, off)
    ink = [(x, y) for y in range(p.h) for x in range(p.w) if p.px[y][x] != 15]
    xs = [x for x, y in ink]; ys = [y for x, y in ink]
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    rx, ry = (max(xs) - min(xs)) / 2.0, (max(ys) - min(ys)) / 2.0

    def polar(x, y):
        u, v = (x - cx) / rx, (y - cy) / ry
        return int(math.degrees(math.atan2(v, u)) % 360 / 2), math.hypot(u, v)
    far = [0.0] * 180
    for x, y in ink:
        a, r = polar(x, y)
        far[a] = max(far[a], r)
    far = [max(far[(a - 1) % 180], far[a], far[(a + 1) % 180]) for a in range(180)]

    def keep(x, y):
        a, r = polar(x, y)
        return r >= far[a] - depth
    return keep


def card_newyear_oval(rom):       # "welcoming spring", brushed inside a brushed oval
    return _greeting(rom, 0x187238, _ring_keeper(rom, 0x187238),
                     [("New Year's", 27), ('Greetings', 46)], 1.25, 1.1, 5, levels=(0, 5, 10, 14))


def card_newyear_frame(rom):      # the formal four-kanji New Year greeting in a red frame
    return _greeting(rom, 0x18789C, lambda x, y: not (6 <= x <= 121 and 6 <= y <= 57),
                     [('Happy', 28), ('New Year', 52)], 1.7, 1.5, 9)


def card_reunion(rom):            # "class reunion" in green brush
    return _greeting(rom, 0x18BE60, lambda x, y: False, [('Class', 28), ('Reunion', 55)], 1.9, 1.9, 4)


def card_bear(rom):
    """the waving bear's crayon "hoi...": flat coral crayon (index 3), loose 2 px strokes climbing towards
    the paw, the trailing dots drifting up and away"""
    p = Pic(rom, 0x17C380)
    for y in range(0, 36):
        for x in range(0, 62):
            if p.px[y][x] == 3: p.px[y][x] = 15
    cov = [[0.0] * p.w for _ in range(p.h)]
    rnd = random.Random(12)
    x, y = 6.0, 31.0
    for c in 'Hey':
        x = brush_write(cov, c, x, y, rnd, 2.0, 1.5, slant=0.12, track=2.0); y -= 3.0
    for k in range(3):
        brush_write(cov, '.', x + 1 + 6 * k, y - 8 - 2 * k, rnd, 2.0, 1.5, slant=0.0)
    for yy in range(p.h):
        for xx in range(p.w):
            if cov[yy][xx] >= 0.5 and p.px[yy][xx] == 15: p.px[yy][xx] = 3
    return p


PAGES = {'invitation': invitation, 'letter': letter, 'report_card': report_card, 'big_stamp': big_stamp,
         'pause': pause_label, 'card_newyear_oval': card_newyear_oval, 'card_newyear_frame': card_newyear_frame,
         'card_reunion': card_reunion, 'card_bear': card_bear}


# The English Pause label packs to more than the kana did.  Picture 7 of the same set (the title screen's
# Japanese Start button, 0x1649C4, 194 bytes) is no longer read: tools/title.py draws that button in the
# engine.  The Pause record is pointed at that slot.
SLOTS = {'pause': (0x1649C4, 0xC2)}


def patch(rom):
    out = {}
    for name, fn in PAGES.items():
        out[name] = fn(bytes(rom)).patch(rom, SLOTS.get(name))
    return out


def preview(outdir=None):
    outdir = outdir or os.path.join(GAME, 'build', 'pages')
    os.makedirs(outdir, exist_ok=True)
    rom = open(ROM, 'rb').read()
    for name, fn in PAGES.items():
        new = fn(rom)
        old = Pic(rom, new.off, new.flip)
        a, b = old.rgb(), new.rgb()
        im = Image.new('RGB', (a.width * 2 + 4, a.height), (0, 0, 0))
        im.paste(a, (0, 0)); im.paste(b, (a.width + 4, 0))
        im.resize((im.width * 3, im.height * 3), Image.NEAREST).save(os.path.join(outdir, name + '.png'))
        print(name, 'stream', len(new.stream()), 'of', SLOTS[name][1] if name in SLOTS else old.clen)


if __name__ == '__main__':
    preview()
