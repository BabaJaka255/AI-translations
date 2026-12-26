"""Localize the independent 128x128 trick pictures sent to the Game Boy Printer.

Run from src with the original cartridge. Each card occupies 16 by 16 tiles
in row order. The serial routine supplies the paper margins separately.
Coordinates below are half-open pixel rectangles inside the picture.
"""
from pathlib import Path
from zlib import crc32

from make_animations import GB, Sheet, bitmap, gfx, letter, patch, sleepy, styled, vanilla, word
from sheet import warm

TABLE = 0x32E8E
COUNT = 88
SIZE = 4096


def locations(rom):
    addresses = []
    for i in range(COUNT):
        bank, lo, hi = rom[TABLE + 3 * i:TABLE + 3 * i + 3]
        ptr = hi * 256 + lo
        start = bank * 0x4000 + ptr - 0x4000
        if not (0x4000 <= ptr <= 0x7000 and start + SIZE <= len(rom)):
            raise ValueError(f"bad printer pointer for trick {i + 1}")
        if any(abs(other - start) < SIZE for other in addresses):
            raise ValueError(f"overlapping printer picture {i + 1}")
        addresses.append(start)
    return addresses


class Picture(Sheet):
    def __init__(self, rom, base):
        self.w = self.h = 128
        self.grid = [[0] * 128 for _ in range(128)]
        for t in range(256):
            at = base + t * 16
            x, y = t % 16 * 8, t // 16 * 8
            for j, row in enumerate(gfx.decode_tile(rom[at:at + 16], GB)):
                self.grid[y + j][x:x + 8] = row

    def pack(self):
        return b"".join(gfx.encode_tile([r[x:x + 8] for r in self.grid[y:y + 8]], GB)
                        for y in range(0, 128, 8) for x in range(0, 128, 8))

    def put(self, x, y, v):
        if min(x, y) < 0 or max(x, y) >= 128:
            raise ValueError(f"out of bounds at {x},{y}")
        self.grid[y][x] = v

    def get(self, x, y):
        return self.grid[y][x]

    def ink(self, text, box, tone=3, edge=None, cap=11, weight=2, **opts):
        x, y, right, bottom = box
        word(self, text, tone, edge, (x, y, right - x, bottom - y), cap=cap, weight=weight, **opts)

    def label(self, text, box, paper=0, **kw):
        self.fill(*box, paper)
        self.ink(text, box, **kw)

    def column(self, text, x, y, step, cap=7, width=5, weight=1.6, dx=0, tone=3, edge=None):
        for k, ch in enumerate(text):
            mask = letter.trim(letter.render(ch, cap=cap, width=width, weight=weight,
                                             slant=.1, seed=k))
            styled(self, mask, x + dx * k - len(mask[0]) // 2, y + step * k, tone, outline=edge)

    def background(self, rom, tiles, bg, offset, box):
        """Restore scenery exposed by removing a caption in front of it."""
        dx, dy = offset
        x0, y0, x1, y1 = box
        cache = {}
        for y in range(y0, y1):
            for x in range(x0, x1):
                u, v = (x + dx) % 256, (y + dy) % 256
                p = bg + (v // 8) * 32 + u // 8
                at, attr = tiles + 16 * rom[p], rom[p + 0x400]
                if at not in cache:
                    cache[at] = gfx.decode_tile(rom[at:at + 16], GB)
                self.put(x, y, cache[at][(v % 8) ^ (7 if attr & 64 else 0)][(u % 8) ^ (7 if attr & 32 else 0)])

    def strips(self, text, paper, tone, repeats=4, left=False, rows=(0, 96), cap=9, length=128):
        for pos in rows:
            if left:
                self.fill(pos, 0, pos + 16, length, paper)
            else:
                self.fill(0, pos, 128, pos + 16, paper)
            for i in range(repeats):
                start, stop = length * i // repeats, length * (i + 1) // repeats
                pitch = stop - start
                if left:
                    mask = letter.trim(letter.render(text, cap=cap, width=4, weight=1.65,
                                                     spacing=1, slant=.1, seed=i))
                    mask = list(zip(*mask[::-1]))
                    if len(mask) > pitch or len(mask[0]) > 16:
                        raise ValueError(f"oversized strip: {text}")
                    self.paint(mask, pos + (16 - len(mask[0])) // 2, start + (pitch - len(mask)) // 2, tone)
                else:
                    self.ink(text, (start + 1, pos, stop - 1, pos + 16), tone,
                             cap=cap, weight=1.85, bounce=.65, seed=i)


def early(i, p, rom):
    if i == 1:
        # Retain the bright vertical speed lines and restore them behind POW.
        for box in [(0, 7, 32, 32), (0, 39, 9, 57), (104, 7, 120, 24)]:
            x0, y0, x1, y1 = box
            for y in range(y0, y1):
                p.grid[y][x0:x1] = p.grid[0][x0:x1]
        p.ink("POW", (0, 8, 32, 31), edge=0, cap=14, angle=12, weight=2.8)
        p.ink("!", (0, 40, 9, 56), edge=0)
        p.ink("!", (105, 7, 119, 25), edge=0, angle=-17)
        p.fill(104, 64, 128, 88, 0)
        for y in range(64, 88):
            p.fill(104, y, min(108 + (y - 62) // 2, 113), y + 1, 2)
            p.grid[y][112:116] = p.grid[0][112:116]
        p.ink("POW", (103, 64, 128, 88), edge=0, cap=14, angle=14, weight=2.4)
    elif i in (2, 6, 7):
        p.strips({2: "DIG", 6: "SLIP", 7: "FLAIL"}[i], 1 if i == 6 else 2, 0, repeats=4 if i == 2 else 3)
    elif i == 3:
        for box in [(0, 6, 128, 24), (0, 46, 37, 63), (89, 46, 128, 63),
                    (0, 89, 24, 100), (0, 100, 23, 103), (96, 89, 128, 100)]:
            p.fill(*box, 0)
        for x, y, angle in [(0, 8, -9), (25, 13, 0), (50, 9, 9), (77, 7, -8), (103, 13, 0),
                            (3, 50, 12), (98, 49, 6), (0, 90, -10), (102, 90, 6)]:
            p.ink("NOM", (x, y, min(128, x + 24), y + 11), cap=6, weight=1.6, angle=angle)
    elif i == 4:
        p.fill(7, 39, 51, 73, 0)
        p.fill(54, 46, 75, 72, 0)
        for k, ch in enumerate("HUG"):
            x = 8 + 23 * k
            p.ink(ch, (x, 40 + k * 2, x + 20, 71), tone=2, cap=22, width=13, weight=3.5)
    elif i == 5:
        # Rebuild the bevel of the inset behind the freeze effect.
        p.fill(0, 0, 78, 47, 0)
        for y in range(16, 47):
            x = max(57, 73 - (y - 16))
            p.fill(x, y, 78, y + 1, 3)
            if y >= 19:
                p.fill(x + (3 if x == 57 else 4), y, 78, y + 1, 1)
            if y >= 32:
                p.fill(max(67, 79 - (y - 32)), y, 78, y + 1, 2)
        p.ink("FREEZE!", (1, 1, 83, 45), 1, 3, cap=25, width=9, weight=3.2,
              slant=.10, bounce=1.3, seed=5, spacing=3)
    elif i == 8:
        p.fill(0, 0, 128, 39, 0)
        p.fill(0, 39, 19, 49, 0)
        p.fill(65, 39, 88, 46, 0)
        p.fill(113, 39, 128, 73, 0)
        for x in range(13, 128, 16):
            for u in [x, x + 2]:
                p.fill(u, 8, u + 1, 39 if x < 125 else 73, 3)
        for y in (18, 20):
            p.fill(0, y, 128, y + 1, 3)
        p.ink("GIM", (1, 21, 32, 46), edge=0, cap=17, angle=8)
        p.ink("~", (31, 26, 62, 40), edge=0, width=25)
        p.ink("ME!", (61, 4, 93, 38), edge=0, cap=22, angle=-15)
        p.column("GIM", 119, 28, 13, cap=9, width=7, edge=0)
    elif i == 9:
        for y in range(38, 59):
            p.grid[y][56:108] = p.grid[0][56:108]
        p.ink("NAH...", (55, 37, 108, 58), 2, 0, cap=13, weight=2.9, bounce=1.2)
    elif i == 10:
        p.label("FROZEN!", (23, 14, 106, 35), tone=1, edge=3, cap=12, weight=2, bounce=.8, spacing=3)
    elif i == 11:
        p.label("SH", (31, 7, 50, 25), tone=2, edge=3, cap=12, weight=2.65)
        p.label("SH!", (54, 7, 90, 25), tone=2, edge=3, cap=12, weight=2.65)
    elif i == 12:
        for x in (0, 96):
            p.fill(x, 16, x + 32, 40, 0)
        p.fill(0, 40, 17, 48, 0)
        p.fill(112, 40, 128, 48, 0)
        p.ink("FLIP", (0, 17, 32, 41), 2, 3, angle=15, weight=2.3)
        p.ink("FLIP", (96, 17, 128, 41), 2, 3, angle=-15, weight=2.3)
    elif i == 13:
        p.label("AH", (26, 35, 45, 51), cap=7, angle=25, weight=1.6)
    elif i == 14:
        p.label("STARE...", (30, 14, 112, 33), paper=1, cap=12, spacing=2, weight=2.7)
    elif i == 15:
        p.background(rom, 0x15BAC0, 0x1C2000, (-8, 0), (80, 24, 104, 40))
        for box in [(15, 39, 42, 56), (79, 22, 105, 39), (103, 103, 128, 120)]:
            if box[0] != 79:
                p.fill(*box, 0)
            p.ink("PLOP", box, 1, 3, cap=9, weight=1.8)
    elif i == 16:
        p.fill(7, 8, 30, 79, 0)
        for j in range(4):
            p.ink("UH", (7 + j * 4, 10 + j * 13, 20 + j * 4, 21 + j * 13), cap=7, weight=1.4)
        for y in range(63, 78):
            p.put(23 + (y - 63) // 3, y, 3)


def middle(i, p, rom):
    if i == 17:
        p.fill(19, 3, 38, 36, 0)
        p.fill(0, 38, 20, 76, 0)
        for x, y in ((24, 3), (6, 39)):
            p.column("NOM", x, y, 11, dx=2, cap=8, width=7, weight=2.15)
    elif i == 18:
        p.label("HUP", (38, 14, 58, 35), cap=7, weight=1.45, angle=-9)
    elif i == 20:
        p.fill(9, 59, 29, 78, 1)
        p.fill(18, 78, 31, 105, 1)
        for y in range(97, 105):
            p.put(127 - y, y, 3)
        p.fill(31, 105, 40, 111, 1)
        for k in range(3):
            x, y = 9 + 10 * k, 59 + 18 * k
            p.ink("Z", (x, y, x + 18 - k * 2, y + 17 - k * 2),
                  cap=12 - k * 2, width=10 - k, weight=2.5 - k * .25, angle=9)
    elif i == 21:
        p.replace(22, 37, 43, 59, (3,), 2)
        p.replace(29, 59, 43, 73, (3,), 2)
        for k, ch in enumerate("GRIP"):
            p.paint(bitmap(ch), 25 + k * 3, 39 + k * 8, 0)
    elif i == 23:
        for x, y in ((6, 30), (102, 22)):
            p.fill(x, y, x + 12, y + 27, 0)
            p.column("RUB", x + 5, y, 10, tone=1, edge=3, width=5, weight=1.8)
    elif i == 24:
        p.label("BO", (40, 0, 74, 31), tone=1, edge=3, cap=16, angle=-19, weight=2.5)
        p.fill(82, 70, 104, 81, 0)
        p.fill(95, 81, 104, 85, 0)
        p.ink("ING", (84, 68, 111, 82), 1, 3, cap=10, weight=2, angle=-7)
    elif i == 25:
        p.fill(22, 40, 50, 53, 1)
        p.fill(32, 35, 41, 41, 1)
        p.fill(40, 53, 47, 58, 1)
        p.ink("PLOP!", (21, 40, 51, 53), cap=8, weight=1.65, width=3.8, angle=6)
    elif i == 26:
        p.label("?", (17, 27, 27, 45), cap=14, width=6, weight=2.4, slant=0)
    elif i == 28:
        p.background(rom, 0x169370, 0x1D0000, (16, 8), (27, 20, 109, 55))
        p.ink("SPLAT", (27, 21, 107, 55), 3, 0, cap=22, width=11, weight=4.2,
              angle=-7, bounce=1.5, spacing=3)
    elif i == 29:
        p.background(rom, 0x168DC0, 0x1D1000, (32, 8), (38, 62, 123, 95))
        p.ink("ROLL", (38, 62, 123, 95), 2, 3, cap=21, width=14, weight=4.5, bounce=1.6, spacing=4)
    elif i == 30:
        for x, y in ((16, 17), (80, 33)):
            p.background(rom, 0x168000, 0x1D1800, (8, 8), (x, y, x + 32, y + 48))
            p.ink("Z", (x + 1, y + 1, x + 23, y + 24), 3, 1, cap=16, width=13, weight=3.8)
            p.ink("Z", (x + 10, y + 24, x + 30, y + 44), 3, 1, cap=12, width=10, weight=3)
    elif i == 31:
        p.fill(92, 66, 118, 92, 0)
        for y, half in enumerate((5, 7, 8, 9, 10, 11, 11, 12, 12, 12, 12, 12,
                                  12, 12, 12, 11, 11, 10, 9, 8, 7, 5), 68):
            p.fill(106 - half, y, 107 + half, y + 1, 3)
            if 68 < y < 89:
                p.fill(107 - half, y, 106 + half, y + 1, 1)
        for x, y in ((92, 84), (93, 83), (94, 82), (95, 81), (93, 84), (94, 84), (95, 84), (96, 85)):
            p.put(x, y, 3)
        p.ink("ZIP", (96, 72, 117, 86), 0, 3, cap=8, width=4, weight=1.85)



def more(i, p, rom):
    if i == 33:
        p.strips("FLAIL", 2, 0, left=True, rows=(0, 112))
        for x in (0, 15, 112, 127):
            p.fill(x, 0, x + 1, 128, 3)
    elif i == 34:
        for x, y, x1, y1 in ((18, 33, 24, 38), (15, 37, 30, 52), (26, 44, 37, 55),
                             (18, 53, 31, 65), (21, 65, 28, 85), (25, 86, 34, 94)):
            p.replace(x, y, x1, y1, (1, 3), 2)
        for j, c in enumerate("CURL!"):
            p.ink(c, (15 + j, 34 + j * 12, 29 + j, 45 + j * 12),
                  0, 3, cap=7, width=6, weight=1.85)
    elif i == 36:
        for x, y in ((0, 66), (88, 9)):
            p.background(rom, 0x166D20, 0x1CF000, (16, 8), (x, y, x + 26, y + 47))
            p.ink("Z", (x + 1, y + 1, x + 23, y + 24), 3, 1, cap=16, width=13, weight=3.8)
            p.ink("Z", (x + 6, y + 24, x + 26, y + 44), 3, 1, cap=12, width=10, weight=3)
    elif i == 37:
        p.fill(59, 0, 101, 41, 0)
        p.ink("WHA", (59, 0, 92, 21), cap=14, weight=2.5, angle=-8)
        p.ink("CK!", (76, 20, 107, 42), cap=13, weight=2.4, angle=-9)
    elif i == 38:
        for x, y in ((5, 0), (79, 7)):
            p.background(rom, 0x13C000, 0x1C9000, (8, 16), (x, y, x + 29, y + 39))
            p.ink("GIM", (x, y, x + 23, y + 17), 3, 0, cap=10, weight=1.85, angle=-11)
            p.ink("ME!", (x + 5, y + 17, x + 31, y + 35), 3, 0, cap=10, weight=1.85, angle=-11)
    elif i == 39:
        for y in (0, 112):
            p.fill(0, y, 128, y + 16, 1)
            for x in range(0, 128, 32):
                p.ink("POW!", (x, y, x + 32, y + 16), 3, 0, cap=10, weight=2)
    elif i == 40:
        p.label("AH!", (14, 23, 40, 41), tone=1, edge=3, cap=10, weight=2, angle=-8)
    elif i == 42:
        p.label("BOING", (0, 0, 43, 41), cap=16, width=5, weight=2.3, angle=-5)
        p.fill(18, 40, 37, 45, 0)
        p.fill(17, 110, 28, 128, 0)
    elif i == 43:
        p.fill(0, 0, 128, 32, 0)
        for x in (0, 64):
            p.ink("WAD", (x, 0, x + 33, 18), 2, cap=11, weight=2.3, angle=-8)
            p.ink("DLE", (x + 32, 12, x + 64, 32), cap=11, weight=2.3, angle=9)
    elif i == 44:
        # The print is based on the left-leaning cup.
        p.fill(50, 51, 73, 63, 0)
        vanilla(p, 49, 54, -1)
        for x, y in ((6, 24), (104, 24), (0, 80), (110, 80)):
            p.fill(x, y, x + 18, y + 24, 0)
            p.ink("OH", (x, y, x + 18, y + 12), cap=8, weight=2.05)
            p.ink("NO", (x, y + 12, x + 18, y + 24), cap=8, weight=2.05)
    elif i == 45:
        p.label("BOI", (41, 4, 75, 35), tone=3, edge=1, cap=15, weight=2.45, angle=-18)
        p.label("NG", (82, 75, 105, 91), tone=3, edge=1, cap=10, weight=2.25, angle=-11)
    elif i == 46:
        for x, y in ((56, 0), (90, 8)):
            p.label("NOM", (x, y, x + 31, y + 19), cap=10, weight=2.35, angle=-7, spacing=2)
    elif i == 47:
        for y in range(6, 40):
            p.grid[y][36:76] = p.grid[y][:4] * 10
        p.fill(94, 62, 105, 72, 0)
        p.ink("SL", (38, 4, 64, 22), cap=12, weight=2.8, angle=-12)
        p.ink("IP!", (54, 22, 83, 39), cap=12, weight=2.8, angle=-10)
    elif i == 48:
        for x in (8, 80):
            p.background(rom, 0x175740, 0x1EB000, (16, 8), (x, 0, x + 48, 50))
            for k, ch in enumerate("RUB"):
                p.ink(ch, (x + k * 14, k * 13, x + k * 14 + 19, k * 13 + 21),
                      1, 3, cap=15, width=11, weight=3.5)



def last(i, p, rom):
    if i == 49:
        p.background(rom, 0x138000, 0x1EA800, (8, 16), (0, 0, 52, 72))
        p.ink("SMA", (2, 11, 41, 36), 1, 3, cap=16, width=9, weight=3.2, angle=-12)
        p.ink("CK!", (14, 39, 51, 66), 1, 3, cap=16, width=10, weight=3.2, angle=-12)
    elif i == 51:
        p.background(rom, 0x139DF0, 0x1EE800, (0, 16), (6, 10, 39, 55))
        p.fill(14, 18, 23, 29, 0)
        p.ink("O", (7, 12, 30, 35), 3, 0, cap=16, width=12, weight=3.4, angle=12)
        p.ink("W", (14, 33, 40, 56), 3, 0, cap=15, width=15, weight=3.4, angle=11)
    elif i == 53:
        p.label("ROLL...", (89, 17, 128, 40), cap=9, width=4.6, angle=-19, weight=1.8)
    elif i == 54:
        p.background(rom, 0x178F90, 0x1F7800, (16, 0), (47, 17, 128, 55))
        p.ink("HUH", (41, 18, 91, 53), 3, 0, cap=17, weight=3.2, angle=14, spacing=3)
        p.ink("~", (90, 20, 127, 43), cap=15, width=33, angle=-13, weight=3.5)
    elif i == 55:
        p.fill(8, 16, 63, 32, 0)
        for x in (9, 37):
            p.ink("NOM", (x, 16, x + 27, 32), cap=10, weight=2.2, angle=-6)
    elif i == 56:
        p.fill(82, 21, 106, 39, 0)
        p.fill(97, 39, 115, 52, 0)
        p.fill(109, 52, 115, 57, 0)
        p.ink("TWITCH", (76, 16, 119, 50), cap=9, width=5, weight=1.95, angle=-33, spacing=1.6)
    elif i == 58:
        p.label("SLIP!", (80, 0, 128, 33), cap=13, weight=2.5, angle=-11)
        p.label("SQUIRM", (0, 79, 52, 126), cap=15, width=6, weight=2.3, angle=-25)
    elif i == 60:
        p.background(rom, 0x187520, 0x1FE800, (16, 16), (56, 32, 96, 63))
        p.ink("BONK", (52, 31, 100, 63), 1, 3, cap=15, weight=3.1, angle=-11, spacing=2)
    elif i == 61:
        for x, y, text in ((0, 40, "NIB"), (7, 16, "NIB"), (39, 0, "NIB"),
                           (63, 8, "NOM"), (103, 7, "NOM"), (111, 31, "NOM")):
            p.background(rom, 0x180000, 0x1FF000, (16, 0), (x, y, x + 16, y + 14))
            p.ink(text, (x, y, x + 17, y + 14), cap=6, weight=1.4, angle=8 if x < 63 else -8)
    elif i == 62:
        p.label("FLOP", (45, 22, 90, 38), cap=11, weight=2.5, angle=-3, spacing=2)
    elif i == 63:
        p.label("POP!", (20, 22, 56, 59), cap=14, weight=2.55, angle=-26, spacing=2)
    elif i == 64:
        p.label("STREEETCH", (14, 22, 106, 42), tone=2, edge=3, cap=12, width=7, weight=2.4, spacing=2)



def ribbons(p):
    # Find the exposed paper, respecting the black outline of the hand.
    exposed = set()
    pending = [(0, 0)]
    while pending:
        x, y = pending.pop()
        if not (0 <= x < 128 and 0 <= y < 112) or (x, y) in exposed or p.get(x, y) > 1:
            continue
        exposed.add((x, y))
        p.put(x, y, 1)
        pending.extend([(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)])
    for y, direction in [(19, -1), (41, 1), (67, -1), (89, 1)]:
        for x in range(0, 128, 16):
            for k, ch in enumerate("SLIP"):
                t = (x + k * 4) % 64
                wave = (0, 2, 4, 6, 8, 10, 10, 9, 7, 5, 2, 0, -3, -5, -4, -2)[t // 4]
                bits = {"S": (3, 4, 2, 1, 6), "L": (4, 4, 4, 4, 7),
                        "I": (7, 2, 2, 2, 7), "P": (6, 5, 6, 4, 4)}[ch]
                for j, row in enumerate(bits):
                    for c in range(3):
                        point = (x + k * 4 + c, y + direction * wave + j)
                        if point in exposed and row & (4 >> c):
                            p.put(*point, 0)


def end(i, p, rom):
    if i == 67:
        p.label("HUH...", (23, 45, 107, 67), cap=13, angle=-2, weight=2.7, spacing=3)
    elif i == 70:
        p.label("SWAY", (17, 21, 55, 41), cap=11, weight=2.2, angle=-3)
    elif i == 73:
        # Keep the speed lines behind each printed cry.
        for x, y in ((0, 0), (88, 8), (0, 80), (112, 64)):
            right = min(x + 23, 128)
            p.background(rom, 0x148000, 0x19C000, (16, 16), (x, y, right, y + 24))
            p.ink("CHI" if x < 112 else "!", (x, y, right, y + 24),
                  3, 0, cap=11, width=5, weight=2.15, angle=-10)
        for x, y, right in [(0, 32, 8), (112, 32, 127), (23, 96, 39), (88, 88, 105)]:
            p.background(rom, 0x148000, 0x19C000, (16, 16), (x, y, right, y + 16))
            p.ink("!", (x, y, right, y + 16), 3, 0, cap=11, width=3, weight=2.35, angle=-10)
    elif i == 74:
        p.strips("HAH", 2, 1, repeats=4)
    elif i == 75:
        p.strips("GRR", 3, 1, repeats=5)
    elif i == 76:
        ribbons(p)
    elif i == 77:
        # Reconstruct the shallow shadow below the track.
        for y in range(0, 29):
            p.grid[y][24:104] = p.grid[y][8:24] * 5
        p.fill(24, 29, 46, 32, 0)
        p.ink("YAA", (24, 0, 64, 30), 3, 0, cap=20, width=9, weight=3.3, angle=-11)
        p.ink("AWN", (63, 4, 105, 30), 3, 0, cap=16, width=10, weight=3.1, angle=-9)
    elif i == 79:
        p.strips("ROLL", 1, 0)
    elif i == 85:
        p.strips("SWING", 2, 1, repeats=3, left=True, rows=(0, 112), length=112)
    elif i == 86:
        # Use the last animation pose for the heating pad and the sleeper.
        r = bytearray(rom)
        sleepy(r, rom)
        p.background(r, 0x14A4E0, 0x197800, (16, 16), (32, 47, 96, 78))
        for x, y in [(64, 40), (16, 64), (112, 56), (0, 80), (48, 96), (104, 88)]:
            p.background(r, 0x14A4E0, 0x197800, (16, 16), (x, y, x + 8, y + 16))
            styled(p, warm(), x + 1, y, 3, outline=0,
                   clip=lambda u, v: x <= u < x + 8 and y <= v < y + 16)
    elif i == 87:
        p.fill(10, 24, 32, 105, 0)
        p.column("WHO", 22, 23, 15, cap=9, width=9, weight=2.2, tone=1, edge=3, dx=-1)
        p.ink("A", (9, 86, 29, 105), 1, 3, cap=14, width=10, weight=2.7)
        for y in range(66, 86):
            x = 20 - (y - 66) // 8
            p.fill(x - 1, y, x + 3, y + 1, 3)
            p.fill(x, y, x + 2, y + 1, 1)



# The remaining cards have no lettering. This includes the sweat drops
# in 19 and 65, the pain symbol in 57 and the shutter lines in 84.
NO_TEXT = frozenset((19, 22, 27, 32, 35, 41, 50, 52, 57, 59, 65, 66, 68, 69, 71,
                     72, 78, 80, 81, 82, 83, 84, 88))


def render(rom, i, base):
    src = rom[base:base + SIZE]
    p = Picture(rom, base)
    if p.pack() != src:
        raise ValueError(f"printer tile round trip failed at {i}")
    for draw in (early, middle, more, last, end):
        draw(i, p, rom)
    data = p.pack()
    if len(data) != SIZE or (data == src) != (i in NO_TEXT):
        raise ValueError(f"unexpected changes for printer picture {i}")
    return data


def main():
    original = Path("rom/original.gbc").read_bytes()
    if crc32(original) != 0x8A4D86A0:
        raise SystemExit("Expected Hamster Club (Japan) CRC32 8A4D86A0")
    rom = bytearray(original)
    for i, a in enumerate(locations(original), 1):
        rom[a:a + SIZE] = render(original, i, a)
    Path("patches").mkdir(exist_ok=True)
    Path("patches/prints.ips").write_bytes(patch.ips_create(original, bytes(rom)))
    print(f"Wrote patches/prints.ips with {COUNT - len(NO_TEXT)} English pictures")


if __name__ == "__main__":
    main()
