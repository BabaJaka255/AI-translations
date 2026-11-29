"""Shop plaques and banners painted into the outdoor maps -> English, hand-drawn.

  python3 tools/fieldart.py            before/after sheet in build/fieldart/

The outdoor maps are not in the picture format of tools/pages.py. Each of the 10 areas has, per
season, an LZHUF file (tools/lzhuf.py) of 16x16 CI4 tiles in 64x32 sheets; the events overlay holds
the start/end ROM tables (RAM 0x80264370 = ROM 0x9FD420, 6 tables x 40 entries, ends at +0x3C0):
  table 0  object tiles   {0x40 header, 16 palettes, palette number per tile, pixels}; spring and
                          winter carry pixels, summer and autumn only palettes (they use spring's)
  table 2  objects        770-byte records {w, h, 24 columns x 16 tile numbers}
A plaque is a dark face inside a frame on a roof. It is found from a hint point by flooding the face
colours, wiped to the face, and repainted in the plaque's own ink:
  魚 fish icon, 釣 hook icon, 宿 INN (series convention), 船 boat icon, 船宿 boat + INN,
  八百屋 GROCER, 寿司 SUSHI,
  土産 GIFTS, 宝 LOTTO (the lottery booth), 釣堀 hook + POND, 料理 COOKING (the cook-off hall)
Three grocer plaques and one sushi plaque are 1-2 px too narrow for the word; their frame is moved
out by one pixel. The red nobori banners (ボート, だんご) become BOAT and DANGO in stacked capitals;
the shrine banner 大明神 by the six Jizo stays.
Notice boards, grave stones and post boxes carry marks, not letters (checked at 8x, 2026-11-24).
"""
import os
import random
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lzhuf  # noqa: E402

T0 = 0x9FD420            # start table of the object tile files; +0xA0 per table, ends at +0x3C0


def table(rom, i):
    o = T0 + i * 0xA0
    return (struct.unpack('>40I', rom[o:o + 160]), struct.unpack('>40I', rom[o + 0x3C0:o + 0x3C0 + 160]))


class TileFile:
    def __init__(self, data):
        self.d = bytearray(data)
        self.nsheet, self.ntile, self.npal = struct.unpack('>3H', data[4:10])
        self.o_pal, _, self.o_idx, _, self.o_pix, _ = struct.unpack('>6I', data[0x0C:0x24])

    def pal(self, n):
        o = self.o_pal + n * 32
        out = []
        for i in range(16):
            v = struct.unpack('>H', self.d[o + i * 2:o + i * 2 + 2])[0]
            out.append((((v >> 11) & 31) * 8, ((v >> 6) & 31) * 8, ((v >> 1) & 31) * 8, v & 1))
        return out

    def palno(self, t):
        return self.d[self.o_idx + t] if t < self.ntile else 0

    def _at(self, t, x, y):
        sh, k = divmod(t, 8)
        ty, tx = divmod(k, 4)
        return self.o_pix + sh * 0x400 + (ty * 16 + y) * 32 + tx * 8 + x // 2

    def get(self, t, x, y):
        b = self.d[self._at(t, x, y)]
        return b >> 4 if x % 2 == 0 else b & 15

    def put(self, t, x, y, v):
        o = self._at(t, x, y)
        self.d[o] = (self.d[o] & 0x0F) | (v << 4) if x % 2 == 0 else (self.d[o] & 0xF0) | v


def objects(d):
    out = []
    for o in range(0, len(d) - 769, 770):
        w, h = d[o], d[o + 1]
        out.append((w, h, [list(struct.unpack('>16H', d[o + 2 + i * 32:o + 34 + i * 32])[:h]) for i in range(w)]))
    return out


class Canvas:
    """one object as pixels: rgb[y][x] (None = no tile / see-through), written back by nearest palette colour"""

    def __init__(self, tf, ob):
        self.tf = tf
        w, h, cols = ob
        self.w, self.h = w * 16, h * 16
        self.src = [[None] * self.w for _ in range(self.h)]
        self.rgb = [[None] * self.w for _ in range(self.h)]
        for cx, c in enumerate(cols):
            for cy, t in enumerate(c):
                if t == 0xFFFF or t >= tf.nsheet * 8:
                    continue
                p = tf.pal(tf.palno(t))
                for y in range(16):
                    for x in range(16):
                        v = tf.get(t, x, y)
                        self.src[cy * 16 + y][cx * 16 + x] = (t, x, y)
                        if p[v][3]:
                            self.rgb[cy * 16 + y][cx * 16 + x] = p[v][:3]
        self.orig = [r[:] for r in self.rgb]

    def tiles(self, box):
        x0, y0, x1, y1 = box
        return {self.src[y][x][0] for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if self.src[y][x]}

    def flush(self):
        n = 0
        for y in range(self.h):
            for x in range(self.w):
                c = self.rgb[y][x]
                if c == self.orig[y][x] or c is None or self.src[y][x] is None:
                    continue
                t, tx, ty = self.src[y][x]
                p = self.tf.pal(self.tf.palno(t))
                best = min((i for i in range(16) if p[i][3]),
                           key=lambda i: sum((a - b) ** 2 for a, b in zip(p[i][:3], c)))
                self.tf.put(t, tx, ty, best)
                n += 1
        return n


def lum(c):
    return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]


def find_face(cv, hx, hy, T):
    """the dark face round the hint point: (x0, y0, x1, y1) and its colours"""
    G, W, H = cv.rgb, cv.w, cv.h
    F = set()
    seeds = []
    for y in range(hy - 3, hy + 4):
        for x in range(hx - 3, hx + 4):
            if 0 <= y < H and 0 <= x < W and G[y][x] and lum(G[y][x]) < T:
                F.add(G[y][x])
                seeds.append((x, y))
    seen = set(seeds)
    st = list(seeds)
    while st:
        x, y = st.pop()
        for a, b in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= a < W and 0 <= b < H and (a, b) not in seen and G[b][a] in F:
                seen.add((a, b))
                st.append((a, b))
    xs = [p[0] for p in seen]
    ys = [p[1] for p in seen]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    ink = {G[y][x] for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) if G[y][x] and G[y][x] not in F and lum(G[y][x]) >= 90}

    def ok(cells):
        cs = [G[y][x] if 0 <= y < H and 0 <= x < W else None for x, y in cells]
        if any(c is None or (c not in F and c not in ink) for c in cs):
            return False
        return sum(c in F for c in cs) >= 0.3 * len(cs)
    ch = True
    while ch:                   # rows the flood could not reach because a stroke runs along them
        ch = False
        if ok([(x, y0 - 1) for x in range(x0, x1 + 1)]):
            y0 -= 1; ch = True
        if ok([(x, y1 + 1) for x in range(x0, x1 + 1)]):
            y1 += 1; ch = True
        if ok([(x0 - 1, y) for y in range(y0, y1 + 1)]):
            x0 -= 1; ch = True
        if ok([(x1 + 1, y) for y in range(y0, y1 + 1)]):
            x1 += 1; ch = True
    return (x0, y0, x1, y1), F


# ---------------------------------------------------------------------------------------------
# lettering: '#' ink, '.' face. Drawn for these plaques (7-row capitals, 5-row for the low boards).
def _g(*rows):
    return list(rows)


CAP4 = {
    'G': _g(".##.", "#..#", "#...", "#.##", "#..#", "#..#", ".###"),
    'R': _g("###.", "#..#", "#..#", "###.", "#.#.", "#..#", "#..#"),
    'O': _g(".##.", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."),
    'C': _g(".##.", "#..#", "#...", "#...", "#...", "#..#", ".##."),
    'E': _g("###", "#..", "#..", "##.", "#..", "#..", "###"),
    'S': _g(".###", "#...", "#...", ".##.", "...#", "...#", "###."),
    'U': _g("#..#", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."),
    'H': _g("#..#", "#..#", "#..#", "####", "#..#", "#..#", "#..#"),
    'I': _g("###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"),
    'N': _g("#..#", "##.#", "##.#", "#.##", "#.##", "#..#", "#..#"),
    'P': _g("###.", "#..#", "#..#", "###.", "#...", "#...", "#..."),
    'D': _g("###.", "#..#", "#..#", "#..#", "#..#", "#..#", "###."),
}
CAP3 = {
    'G': _g(".##", "#..", "#..", "#.#", "#.#", "#.#", ".##"),
    'R': _g("##.", "#.#", "#.#", "##.", "#.#", "#.#", "#.#"),
    'O': _g(".#.", "#.#", "#.#", "#.#", "#.#", "#.#", ".#."),
    'C': _g(".##", "#..", "#..", "#..", "#..", "#..", ".##"),
    'E': _g("###", "#..", "#..", "##.", "#..", "#..", "###"),
    'K': _g("#.#", "#.#", "##.", "#..", "##.", "#.#", "#.#"),
    'I': _g("#", "#", "#", "#", "#", "#", "#"),
    'N': _g("#..#", "##.#", "##.#", "#.##", "#.##", "#..#", "#..#"),
    'S': _g(".##", "#..", "#..", ".#.", "..#", "..#", "##."),
    'F': _g("###", "#..", "#..", "##.", "#..", "#..", "#.."),
    'T': _g("###", ".#.", ".#.", ".#.", ".#.", ".#.", ".#."),
    'n': _g("...", "...", "##.", "#.#", "#.#", "#.#", "#.#"),
    'U': _g("#.#", "#.#", "#.#", "#.#", "#.#", "#.#", ".#."),
    'H': _g("#.#", "#.#", "#.#", "###", "#.#", "#.#", "#.#"),
}
CAP5 = {
    'G': _g(".##", "#..", "#.#", "#.#", ".##"),
    'R': _g("##.", "#.#", "##.", "#.#", "#.#"),
    'O': _g(".#.", "#.#", "#.#", "#.#", ".#."),
    'C': _g(".##", "#..", "#..", "#..", ".##"),
    'E': _g("###", "#..", "##.", "#..", "###"),
    'L': _g("#..", "#..", "#..", "#..", "###"),
    'T': _g("###", ".#.", ".#.", ".#.", ".#."),
}
BAN5 = {    # banner capitals, 5 wide
    'B': _g("####.", "#...#", "####.", "#...#", "####."),
    'O': _g(".###.", "#...#", "#...#", "#...#", ".###."),
    'A': _g("..#..", ".#.#.", "#...#", "#####", "#...#"),
    'T': _g("#####", "..#..", "..#..", "..#..", "..#.."),
}
BAN4 = {    # 4-row banner capitals for the five-letter word
    'D': _g("###.", "#..#", "#..#", "###."),
    'A': _g(".##.", "#..#", "####", "#..#"),
    'N': _g("#..#", "##.#", "#.##", "#..#"),
    'G': _g(".###", "#...", "#..#", ".###"),
    'O': _g(".##.", "#..#", "#..#", ".##."),
}
FISH = {
    12: _g(".....####...",
           "#...#######.",
           "##.#######.#",
           "############",
           "##.#########",
           "#...#######.",
           ".....####..."),
    9: _g("....###..",
          "#..#####.",
          "#######.#",
          "#########",
          "#..#####.",
          "....###.."),
    7: _g("#..###.",
          "#####.#",
          "#######",
          "#..###."),
}
BOAT = _g(".....#.....",
          "....##.....",
          "...###.....",
          "..####.....",
          ".#####.....",
          ".....#.....",
          "###########",
          ".#########.",
          "..#######..")
BOAT_S = _g("...#...",
            "..##...",
            ".###...",
            "...#...",
            "#######",
            ".#####.")
def hook(rows):
    """a fishhook, eye at the top, point and barb up the left"""
    shank = rows - 8
    return (["...###.", "...#.#.", "...###."] + ["....#.."] * shank
            + ["#...#..", "##..#..", "#...#..", "#..##..", ".###..."])


def word(text, font, gap=1):
    h = max(len(font[c]) for c in text)
    rows = [''] * h
    for i, c in enumerate(text):
        g = font[c]
        g = ['.' * len(g[0])] * (h - len(g)) + g
        for y in range(h):
            rows[y] += ('.' * gap if i else '') + g[y]
    return rows


def beside(a, b, gap=2):
    h = max(len(a), len(b))

    def pad(g):
        top = (h - len(g)) // 2
        return ['.' * len(g[0])] * top + g + ['.' * len(g[0])] * (h - len(g) - top)
    a, b = pad(a), pad(b)
    return [a[y] + '.' * gap + b[y] for y in range(h)]


def stacked(a, b, gap=2):
    w = max(len(a[0]), len(b[0]))

    def pad(g):
        l = (w - len(g[0])) // 2
        return ['.' * l + r + '.' * (w - len(g[0]) - l) for r in g]
    return pad(a) + ['.' * w] * gap + pad(b)


def art(kind, w, h):
    if kind == 'fish':
        return FISH[12] if w >= 14 else FISH[9] if w >= 11 else FISH[7]
    if kind == 'hook':
        return hook(min(12, h - 2))
    if kind == 'inn':
        return word('INN', {**CAP4, 'I': CAP3['I']}) if w >= 13 else word('Inn', {'I': CAP3['I'], 'n': CAP3['n']})
    if kind == 'boat':
        return BOAT
    if kind == 'lotto':
        return stacked(word('LOT', CAP5), word('TO', CAP5))
    if kind == 'grocer':
        if h <= 10:
            return word('GROCER', CAP5)
        return word('GROCER', CAP4) if w >= 30 else word('GROCER', CAP3 | {'R': CAP3['R']})
    if kind == 'sushi':
        return word('SUSHI', CAP4) if w >= 25 else word('SUSHI', CAP3)
    if kind == 'pond':
        return beside(hook(9)[0:9], word('POND', CAP4))
    if kind == 'cooking':
        return word('COOKING', CAP3)
    if kind == 'boatinn':
        return beside(BOAT_S, art('inn', 13 if w >= 24 else 11, h))
    if kind == 'gifts':
        return word('GIFTS', CAP3)
    raise KeyError(kind)


# (area, object) -> (hint x, hint y, what, [face box if the flood needs help])
SIGNS = {
    (0, 26): (64, 24, 'pond'), (0, 27): (24, 8, 'fish'), (0, 50): (40, 8, 'inn'), (0, 61): (24, 8, 'boat'),
    (0, 72): (24, 8, 'hook'), (0, 77): (32, 8, 'grocer'), (0, 78): (24, 8, 'lotto'), (0, 80): (32, 24, 'cooking'),
    (0, 113): (32, 24, 'sushi'),
    (1, 6): (39, 11, 'fish'), (1, 7): (24, 8, 'grocer'), (1, 9): (40, 8, 'inn', (33, 2, 46, 15)),
    (1, 11): (26, 8, 'hook'), (1, 12): (28, 8, 'boatinn'),
    (2, 8): (38, 11, 'hook'), (2, 18): (29, 9, 'inn'), (2, 41): (33, 9, 'fish'),
    (3, 5): (32, 18, 'fish'), (3, 6): (36, 20, 'inn'), (3, 7): (31, 22, 'hook'),
    (4, 13): (31, 9, 'fish'), (4, 14): (25, 8, 'grocer'), (4, 15): (29, 9, 'inn'), (4, 19): (38, 10, 'hook'),
    (5, 19): (24, 23, 'fish'), (5, 29): (36, 20, 'inn'), (5, 42): (32, 10, 'hook'),
    (6, 6): (40, 6, 'fish'), (6, 7): (33, 10, 'sushi'), (6, 8): (40, 8, 'inn', (33, 2, 46, 15)),
    (6, 11): (31, 22, 'boatinn'), (6, 12): (32, 20, 'hook'), (6, 13): (26, 8, 'gifts'), (6, 14): (36, 20, 'grocer'),
    (7, 6): (33, 9, 'fish'), (7, 14): (26, 9, 'inn', (20, 6, 32, 17)), (7, 60): (35, 13, 'hook'),
    (7, 65): (28, 6, 'grocer'),
    (8, 41): (31, 9, 'fish'), (8, 45): (31, 8, 'hook'), (8, 46): (38, 6, 'inn'), (8, 47): (25, 7, 'inn'),
    (9, 42): (24, 7, 'fish'), (9, 45): (32, 8, 'inn'), (9, 46): (33, 21, 'inn'), (9, 76): (24, 8, 'hook', (18, 3, 29, 15)),
    (9, 135): (30, 7, 'grocer'),
}
WINTER_BOX = {(2, 41): (26, 6, 35, 15)}        # the snow set moves this plaque; its face touches black roof lines
WIDEN = {(1, 7): (1, 1), (4, 14): (0, 1), (7, 65): (0, 1), (6, 7): (0, 1)}      # move the frame out: (left, right) pixels
BANNERS = {(4, 9): 'BOAT', (4, 10): 'DANGO', (7, 3): 'DANGO'}
# the third red banner (area 7, object 51) stands at the little shrine by the six Jizo and reads 大明神: kept


def widen(cv, box, F, left, right):
    x0, y0, x1, y1 = box
    G = cv.rgb
    face = max(F, key=lambda c: sum(r.count(c) for r in G[y0:y1 + 1]))
    for y in range(max(0, y0 - 2), min(cv.h, y1 + 3)):
        inside = y0 <= y <= y1
        if right:
            G[y][x1 + 3] = G[y][x1 + 2]
            G[y][x1 + 2] = G[y][x1 + 1]
            G[y][x1 + 1] = face if inside else G[y][x1]
        if left:
            G[y][x0 - 3] = G[y][x0 - 2]
            G[y][x0 - 2] = G[y][x0 - 1]
            G[y][x0 - 1] = face if inside else G[y][x0]
    return (x0 - left, y0, x1 + right, y1)


def paint_sign(cv, key, rnd, season=0):
    spec = SIGNS[key]
    hx, hy, kind = spec[:3]
    box, F = find_face(cv, hx, hy, 72 if key[0] == 0 else 40)
    if len(spec) > 3:
        box = spec[3]
    if season == 3 and key in WINTER_BOX:
        box = WINTER_BOX[key]
        F = {c for c in F if c == cv.rgb[hy][hx] or lum(c) < 20}
    x0, y0, x1, y1 = box
    G = cv.rgb
    cnt = {}
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            assert G[y][x] is not None, (key, box, x, y)
            cnt[G[y][x]] = cnt.get(G[y][x], 0) + 1
    inks = sorted((c for c in cnt if c not in F and lum(c) >= 90), key=lambda c: -cnt[c])
    if not inks:
        return None                     # already English (a tile shared with a plaque done before)
    main = inks[0]
    second = inks[1] if len(inks) > 1 and cnt[inks[1]] >= 0.25 * cnt[main] and abs(lum(inks[1]) - lum(main)) < 40 else None
    faces = [c for c in F for _ in range(cnt.get(c, 0))]
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if G[y][x] not in F:
                G[y][x] = rnd.choice(faces)
    if key in WIDEN:
        box = widen(cv, box, F, *WIDEN[key])
        x0, y0, x1, y1 = box
    w, h = x1 - x0 + 1, y1 - y0 + 1
    a = art(kind, w, h)
    aw, ah = len(a[0]), len(a)
    assert aw <= w - 2 and ah <= h - 2, (key, kind, (w, h), (aw, ah))
    ox = x0 + (w - aw) // 2
    oy = y0 + (h - ah + 1) // 2
    for r, row in enumerate(a):
        for c, ch in enumerate(row):
            if ch == '#':
                G[oy + r][ox + c] = second if second and rnd.random() < 0.3 else main
    return box, kind


def paint_banner(cv, text, rnd):
    """white brush marks on the red cloth -> stacked capitals that follow the cloth down the pole"""
    G = cv.rgb

    def white(c):
        return c is not None and max(c) - min(c) < 40 and lum(c) >= 120

    def red(c):          # the cloth, lit or in shade; not the brown pole
        return c is not None and c[0] >= 96 and (c[1] < 0.45 * c[0] or c[2] > c[1]) and c[0] - c[1] >= 60
    marks = [(x, y) for y in range(cv.h) for x in range(cv.w) if white(G[y][x])]
    if not marks:
        return None
    shades = sorted({G[y][x] for x, y in marks}, key=lum, reverse=True)
    ink, dim = shades[0], shades[min(1, len(shades) - 1)]
    rows = {}
    for y in range(cv.h):
        xs = [x for x in range(cv.w) if red(G[y][x]) or white(G[y][x])]
        if len(xs) >= 7:
            rows[y] = (min(xs), max(xs))
    for x, y in marks:                  # wipe: the nearest red of the same row
        for d in range(1, cv.w):
            for xx in (x - d, x + d):
                if 0 <= xx < cv.w and red(G[y][xx]):
                    G[y][x] = G[y][xx]
                    break
            else:
                continue
            break
    font = BAN5 if len(text) == 4 else BAN4
    gh = len(font[text[0]])
    total = gh * len(text) + (len(text) - 1)
    ys = sorted(rows)
    top = ys[0] + max(1, (len(ys) - total) // 2)
    y = top
    for ch in text:
        g = font[ch]
        span = [rows[yy] for yy in range(y, y + gh) if yy in rows]
        lo = max(s[0] for s in span)
        hi = min(s[1] for s in span)
        x = lo + max(1, (hi - lo + 1 - len(g[0]) + 1) // 2)
        for r, row in enumerate(g):
            for c, px in enumerate(row):
                if px == '#' and red(G[y + r][x + c]):
                    G[y + r][x + c] = ink if G[y + r][x + c][0] >= 0xE0 else dim
        y += gh + 1
    return (min(s[0] for s in rows.values()), ys[0], max(s[1] for s in rows.values()), ys[-1]), text


def edit(rom):
    """-> [(slot start, slot end, new data, [(area, season, object, box, what, before, after)])]"""
    st, en = table(rom, 0)
    st2, _ = table(rom, 2)
    out = []
    for area in range(10):
        for season in (0, 3):
            tf = TileFile(lzhuf.decode(rom, st[area * 4 + season])[0])
            objs = objects(lzhuf.decode(rom, st2[area * 4])[0])       # same objects all year
            log = []
            done = set()
            for key in sorted(k for k in list(SIGNS) + list(BANNERS) if k[0] == area):
                rnd = random.Random(key[0] * 1000 + key[1])
                cv = Canvas(tf, objs[key[1]])
                before = [r[:] for r in cv.rgb]
                res = paint_sign(cv, key, rnd, season) if key in SIGNS else paint_banner(cv, BANNERS[key], rnd)
                if res is None:
                    print('nothing to paint', area, season, key)
                    continue
                box, what = res
                assert not (cv.tiles(box) & done), key
                cv.flush()
                done |= cv.tiles(box)
                after = Canvas(tf, objs[key[1]]).rgb
                log.append((area, season, key[1], box, what, before, after))
            assert len(log) == sum(1 for k in list(SIGNS) + list(BANNERS) if k[0] == area), (area, season, len(log))
            out.append((st[area * 4 + season], en[area * 4 + season], bytes(tf.d), log))
    return out


def patch(rom):
    n = 0
    for a, b, data, log in edit(bytes(rom)):
        e = lzhuf.encode(data)
        assert lzhuf.decode(e, 0)[0] == data
        assert len(e) <= b - a, (hex(a), len(e), b - a)
        rom[a:a + len(e)] = e
        rom[a + len(e):b] = bytes(b - a - len(e))
        n += len(log)
    return n


def preview(outdir=None):
    from PIL import Image
    rom = open(os.path.join(HERE, '..', 'rom', 'original.z64'), 'rb').read()
    outdir = outdir or os.path.join(HERE, '..', 'build', 'fieldart')
    os.makedirs(outdir, exist_ok=True)
    for season, name in ((0, 'spring'), (3, 'winter')):
        cells = []
        for a, b, data, log in edit(rom):
            for area, s, obj, box, what, before, after in log:
                if s != season:
                    continue
                x0, y0, x1, y1 = box
                cx0, cy0 = max(0, x0 - 12), max(0, y0 - 8)
                cx1, cy1 = min(len(before[0]), x1 + 13), min(len(before), y1 + 9)
                im = Image.new('RGB', ((cx1 - cx0) * 2 + 2, cy1 - cy0), (40, 40, 40))
                for k, src in enumerate((before, after)):
                    for y in range(cy0, cy1):
                        for x in range(cx0, cx1):
                            im.putpixel((k * (cx1 - cx0 + 2) + x - cx0, y - cy0), src[y][x] or (90, 140, 60))
                cells.append(im.resize((im.width * 4, im.height * 4), Image.NEAREST))
        W = 1800
        x = y = rh = 0
        pos = []
        for im in cells:
            if x + im.width > W:
                x = 0; y += rh + 6; rh = 0
            pos.append((x, y)); x += im.width + 6; rh = max(rh, im.height)
        sh = Image.new('RGB', (W, y + rh), (25, 25, 25))
        for im, p in zip(cells, pos):
            sh.paste(im, p)
        sh.save(os.path.join(outdir, name + '.png'))
        print(name, len(cells), 'signs')


if __name__ == '__main__':
    preview()
