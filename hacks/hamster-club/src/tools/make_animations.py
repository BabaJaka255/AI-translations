"""Second pass for moving captions, including poses absent from the art rips.

Build from src/ after make_art.py. The input to this IPS is the cartridge
with the existing English trick PNGs inserted (the order used by rhtk).
The offsets below are tile-sheet starts, never addresses in a save state.
The grids come from the game's OAM or BG maps while playing without skips.
"""
from pathlib import Path
from zlib import crc32
import json

from PIL import Image

import letter
from make_scenes import GB, Scene, bitmap, gfx, stack
from rhtk import patch
from sheet import Sheet, styled


class Cells(Sheet):
    """A small, possibly non-contiguous rectangle of 8 x 8 tiles.

    rows contains tile numbers in display order, not file order. Gaps
    (None) and out-of-bounds ink are errors. Zero is transparent on OBJ.
    """

    def __init__(self, rom, base, rows, source=None):
        self.rom, self.base, self.rows = rom, base, rows
        self.w, self.h = len(rows[0]) * 8, len(rows) * 8
        data = rom if source is None else source
        self.grid = [[0] * self.w for _ in range(self.h)]
        for x, y, a in self.addresses():
            for j, row in enumerate(gfx.decode_tile(data[a:a + 16], GB)):
                self.grid[y + j][x:x + 8] = row

    def addresses(self):
        seen = set()
        for y, row in enumerate(self.rows):
            if len(row) * 8 != self.w:
                raise ValueError("ragged tile layout")
            for x, t in enumerate(row):
                if t is None:
                    continue
                if t in seen:
                    raise ValueError(f"repeated tile {t:#x}")
                seen.add(t)
                yield 8 * x, 8 * y, self.base + 16 * t

    def put(self, x, y, v):
        if 0 <= x < self.w and 0 <= y < self.h and self.rows[y // 8][x // 8] is not None:
            self.grid[y][x] = v
        elif v != 0:
            raise ValueError(f"{self.base:#x} no tile for ink {x},{y} in {self.w}x{self.h}")

    def get(self, x, y):
        return self.grid[y][x]

    def clear(self, value=0):
        self.fill(0, 0, self.w, self.h, value)

    def finish(self):
        for x, y, a in self.addresses():
            self.rom[a:a + 16] = gfx.encode_tile([r[x:x + 8] for r in self.grid[y:y + 8]], GB)


def rect(rom, base, start, w, h, pitch=16, source=None):
    return Cells(rom, base, [[start + y * pitch + x for x in range(w)] for y in range(h)], source)


def pairs(rom, base, *rows, source=None):
    """Rows of 8 x 16 sprites. Tile n+1 is directly under tile n."""
    ids = []
    for r in rows:
        ids.append(r)
        ids.append([t + 1 if t is not None else None for t in r])
    return Cells(rom, base, ids, source)


def word(s, text, colour=3, outline=None, box=None, cap=9, width=None, weight=2,
         slant=0.12, **opts):
    """Centre the ink including the outline. Shrink until every pixel fits."""
    x, y, w, h = box or (0, 0, s.w, s.h)
    pad = int(outline is not None)
    width = width or max(3, cap * .70)
    for step in range(40):
        mask = letter.trim(letter.render(text, cap=cap, width=width, weight=weight,
                                         slant=slant, **opts))
        mw, mh = len(mask[0]), len(mask)
        if mw + pad * 2 <= w and mh + pad * 2 <= h:
            styled(s, mask, x + (w - mw) // 2, y + (h - mh) // 2, colour, outline=outline)
            return
        if mw + pad * 2 > w:
            width -= .25
        if mh + pad * 2 > h:
            cap -= .5
        if width < 2 or cap < 3:
            break
    raise ValueError(f"{text} does not fit {w}x{h}")


def borders(rom, original):
    # 1. The small 16x16 オラ can appear alongside the large POW.
    # 0x90 is the independent dust cloud.
    s = rect(rom, 0xF9450, 12, 2, 2, 2)
    s.clear()
    # Compress horizontally to leave a bright pixel on both sides.
    mask = ["##...#..#...#", "#.#.#.#.#...#", "#.#.#.#.#...#", "##..#.#.#.#.#",
            "#...#.#.#.#.#", "#...#.#.#.#.#", "#....#...#.#."]
    # Stagger the three letters so the small caption remains visible
    # when it crosses directly behind the large one.
    for k, (lo, hi) in enumerate([(0, 3), (4, 7), (8, 13)]):
        styled(s, [[ch == "#" for ch in row[lo:hi]] for row in mask],
               1 + lo, 6 - 2 * k, 3, outline=1)
    s.finish()

    # The game writes these two-by-two repeats into both tilemaps at
    # run time, so inspecting the static map misses both strips.
    for base, bottom, text, paper in [
        (0xEC570, 0x11, "KICK", 2), (0x14C620, 0x18, "ROLL", 1)
    ]:
        s = Cells(rom, base, [[15, 16], [bottom, bottom + 1]])
        s.clear(paper)
        mask = bitmap(text, small=True)
        s.paint([row for row in mask for _ in range(2)], 0, 3, 0)
        s.finish()
    # 74. かっ as the hamster winds up for a big gulp.
    s = rect(rom, 0x14F620, 10, 2, 2, 2)
    s.clear(2)
    s.paint([row for row in bitmap("HAH", True) for _ in range(2)], 2, 3, 1)
    s.finish()


def gimme(rom, original):
    # 9. ちょ〜 / だいっ / イラン… The punch line has its own strip.
    s = pairs(rom, 0x14BD20, range(0x10, 0x1C, 2))
    s.clear()
    word(s, "NAH...", 2, outline=3, cap=10, width=6, weight=2.25, bounce=.6)
    s.finish()

    # 38. Both frames of the request above the bars.
    for i in (0x11, 0x15):
        s = rect(rom, 0x15F9E0, i, 3, 5)
        s.clear()
        shift = int(i == 0x15)
        word(s, "GIM", 3, 1, (0, 1 + shift, 23, 16), cap=10, width=4.4, weight=1.7)
        word(s, "ME!", 3, 1, (2, 16 + shift, 22, 16), cap=10, width=5, weight=1.9)
        s.finish()


def stretches(rom, original):
    # 12. Two vertically offset pairs. The last pair ends on a half tile.
    s = Cells(rom, 0x151950, [[None, None, 0xC8, 0xCC], [0xC0, 0xC4, 0xC9, 0xCD],
                              [0xC1, 0xC5, 0xCA, 0xCE], [0xC2, 0xC6, 0xCB, None],
                              [0xC3, 0xC7, None, None]])
    s.clear()
    word(s, "FLIP", 2, 3, (0, 8, 32, 16), cap=10, weight=2.2, bounce=.6)
    s.finish()

    # 13. Three sizes of the strained ん. The first two are sprites
    # and the last is in the background. Retain both rising trails.
    s = pairs(rom, 0x151310, [0, 2])
    s.clear()
    s.paint(bitmap("AH", True), 6, 9, 3)
    s.finish()
    s = Cells(rom, 0x151310, [[None, 0x34, 0x3D], [0x2E, 0x35, 0x3E],
                              [0x2F, 0x36, None]])
    s.fill(4, 4, 21, 18, 0)
    s.paint(bitmap("A"), 5, 10, 3)
    s.paint(bitmap("H"), 12, 5, 3)
    s.finish()
    s = Scene(rom, 0x156960, 0x1BC000, 0x51, (0x1C3800,))
    s.fill(30, 55, 46, 70, 0)
    s.paint(bitmap("A"), 31, 63, 3)
    s.paint(bitmap("H"), 38, 57, 3)
    s.finish()


def stare(rom, original):
    # 14 and 26. じ → じ〜 → じ〜… is gradually extended by adding
    # sprites on the right. Keep the three separately animated dots.
    for base, bgbase, bg, count in [(0x150D90, 0x1560A0, 0x1C3000, 0x8C),
                                    (0x15C000, 0x16A870, 0x1D6800, 0x9F)]:
        for start, w, text in [(0x10, 2, "ST"), (0x40, 5, "STARE"), (0x13, 8, "STARE")]:
            s = rect(rom, base, start, w, 2)
            s.clear()
            word(s, text, cap=11, width=5 if w == 2 else 6 if w == 5 else 9,
                 weight=2.2, spacing=1 if w < 8 else 3)
            s.finish()
        s = Scene(rom, bgbase, bg, count, (bg - 0x800,))
        s.fill(33, 35, 42, 53, 0)
        word(s, "?", box=(33, 35, 9, 17), cap=14, width=6, weight=2.4, slant=0)
        s.finish()


def munch(rom, original):
    # 15. Orange プリ between the pink PLOPs.
    s = pairs(rom, 0x150740, [0x54, 0x56, 0x58])
    s.clear()
    word(s, "PLOP", 2, 3, cap=9, width=3.4, weight=1.55)
    s.finish()

    # 17. Both versions of むしゃ change as the leaves move.
    for frame, (bg, other) in enumerate([(0x1C0000, 0x1C0800), (0x1C0800, 0x1C0000)]):
        s = Scene(rom, 0x154820, bg, 0xF4, (other,))
        for x, y in [(32, 0), (8, 32)]:
            s.fill(x, y, x + 24, y + 40, 0)
            if x == 8:
                s.fill(16, 72, 24, 76, 0)
            for k, ch in enumerate("NOM"):
                mask = bitmap(ch)
                bold = [row + [0] for row in mask]
                for row in bold:
                    row[1:] = [a | b for a, b in zip(row, row[1:])]
                s.paint(bold, x + 4 + 2 * ((k + frame) % 2), y + 3 + k * 11 + frame, 3)
        s.finish()


def squeeze(rom, original):
    # 18. The second よじ alternates with the first HUP and reaches
    # into the next pair of sprites as the hamster moves up the palm.
    for j, s in enumerate([pairs(rom, 0x157840, [0x5A, 0x5C]),
                           pairs(rom, 0x157840, [0x5E, 0x62], [0x60, 0x64])]):
        s.clear()
        for k, rows in enumerate(((9, 9, 9, 15, 9, 9, 9), (9, 9, 9, 9, 9, 9, 6),
                                  (14, 9, 9, 14, 8, 8, 8))):
            mask = [[(n >> x) & 1 for x in range(3, -1, -1)] for n in rows]
            s.paint(mask, 1 + k * 5, (5 - k if not j else 7 + k), 3)
        s.finish()

    # 21. Keep the dotted transition to the solid heart and its outline.
    for start in (0, 4, 8):
        s = rect(rom, 0x15F220, start, 4, 8, source=original)
        edge, fill = (2, 1) if start == 0 else (3, 2)
        s.replace(6, 14, 26, 42, (edge,), fill)
        s.replace(10, 42, 27, 45, (edge,), fill)
        s.replace(17, 45, 27, 49, (edge,), fill)
        for j, ch in enumerate("GRIP"):
            s.paint(bitmap(ch), 9 + j * 3, 14 + j * 8, edge)
        s.finish()

    # 25. The ぼたっ balloon flashes only when the hamster loses its grip.
    # These sprites live in the second tile range, above the hamster poses.
    s = pairs(rom, 0x164000, [0xDE, 0xE2, 0xE6, 0xEA, 0xEE],
              [0xE0, 0xE4, 0xE8, 0xEC, 0xF0])
    s.fill(6, 8, 34, 21, 1)
    s.fill(16, 3, 25, 9, 1)
    s.fill(24, 21, 31, 26, 1)
    word(s, "PLOP!", 3, box=(5, 8, 30, 13), cap=8, weight=1.65, width=3.8, angle=6)
    s.finish()

    # 28. Only the text uses OBJ palette 1 here. Its original outline
    # was almost the same grey as the wall behind it.
    a = 0x13FD20 + 8 + 2
    if rom[a:a + 2] != b"\xac\x31":
        raise ValueError("unexpected Splat palette")
    rom[a:a + 2] = b"\xff\x7f"

    # 31. Tail flick. Replace both versions of the little speech bubble.
    for start in (3, 7):
        s = rect(rom, 0x162070, start, 4, 4)
        s.clear()
        for y, half in enumerate((5, 7, 8, 9, 10, 11, 11, 12, 12, 12, 12, 12,
                                  12, 12, 12, 11, 11, 10, 9, 8, 7, 5), 6):
            outer = min(half, 10) if start == 3 else half
            s.fill(17 - outer, y, 18 + outer, y + 1, 3)
            if 6 < y < 27:
                s.fill(18 - outer, y, 17 + outer, y + 1, 1)
        for x, y in ((3, 17), (4, 17), (5, 17), (4, 18), (5, 19), (6, 20), (7, 20)):
            s.put(x, y, 3)
        word(s, "ZIP", 2, 3, (8, 10, 19, 14), cap=7, width=4, weight=1.8)
        s.finish()

    # 34. Preserve the curling outline through both palette steps.
    for start in (0x70, 0x74):
        s = rect(rom, 0x1594D0, start, 4, 9)
        for top, bottom, left, right in [(4, 8, 11, 15), (7, 12, 7, 22),
                                         (12, 15, 7, 22), (15, 24, 7, 29),
                                         (24, 28, 10, 26), (28, 38, 9, 23),
                                         (37, 56, 13, 20), (56, 65, 17, 25)]:
            s.fill(left, top, right, bottom, 2)
        for j, c in enumerate("CURL!"):
            word(s, c, 1, 3, (6 + j * 2, 5 + j * 12, 15, 12),
                 cap=8, width=7, weight=2.1, slant=.1)
        s.finish()


def snooze(rom, original):
    for base, starts, edge in [(0x1625A0, [(0, 4, 6), (4, 4, 6)], 1),
                               (0x1584C0, [(0x11, 4, 5), (5, 3, 5), (9, 3, 6)], 2)]:
        for k, (start, cols, rows) in enumerate(starts):
            s = rect(rom, base, start, cols, rows)
            s.clear()
            word(s, "Z", 3, edge, (1 + k, 1, 20, 20), cap=14, width=12, weight=3.2)
            word(s, "Z", 3, edge, (s.w - 16 - k, 21, 16, 16), cap=10, width=9, weight=2.5)
            s.finish()


def vanilla(s, x, y, arc=0, clip=0):
    """Upside-down バニラ label on the overturned cup, including printed art."""
    letters = {
        "V": (5, 5, 5, 5, 2), "A": (2, 5, 7, 5, 5),
        "N": (9, 13, 11, 9, 9), "I": (1,) * 5, "L": (4, 4, 4, 4, 7)
    }
    k = 0
    for ch in reversed("VANILLA"):
        width = {"N": 4, "I": 1}.get(ch, 3)
        lift = arc * round((k + (width - 1) / 2 - 12) / 7)
        for col in range(width):
            for row, bits in enumerate(reversed(letters[ch])):
                if (bits >> col) & 1 and x + k >= clip:
                    s.put(x + k, y + lift + row, 3)
            k += 1
        k += 1


def ribbon_and_cup(rom, original):
    # 40. The reaction precedes the rising heart.
    s = pairs(rom, 0x161310, [0x9E, 0xA0, 0xA2])
    s.clear()
    word(s, "AH!", 1, 3, cap=10, width=5, weight=2, angle=-8)
    s.finish()

    # 44. Two tiles (16 and 2f) are shared by the falling and landed
    # cups, with precisely 16 pixels between the two label positions.
    for bg, base, count, x, y, tilt, box in (
            (0x189000, 0x140000, 0xC1, 60, 38, 0, (59, 35, 92, 46)),
            (0x188800, 0x140000, 0xC1, 60, 22, 0, (65, 20, 86, 30)),
            (0x188000, 0x156E70, 0x9D, 70, 47, 1, (71, 42, 94, 54)),
            (0x18F800, 0x156E70, 0x9D, 65, 46, -1, (66, 43, 89, 55))):
        s = Scene(rom, base, bg, count)
        s.fill(*box, 0)
        vanilla(s, x, y, tilt, clip=box[0] if bg == 0x188800 else 0)
        s.finish()


def leaps(rom, original):
    # 42. The last Japanese small っ and the dakuten were still visible
    # above and below the old "BOI". Keep the long stretching stroke.
    s = Scene(rom, 0x16C8C0, 0x1DD800, 0xD8, (0x1DE000,))
    s.fill(0, 0, 43, 48, 0)
    s.fill(17, 118, 28, 136, 0)
    word(s, "BOING", box=(0, 18, 42, 27), cap=16, width=5, weight=2.3, angle=-5)
    s.finish()

    # 44. Midway through the POP! the balloon disappears one frame
    # before its text. Then the hamster panics on alternating sides.
    s = rect(rom, 0x13DCF0, 10, 4, 2)
    s.clear()
    word(s, "POP!", 2, 3, cap=10, width=5)
    s.finish()
    for start in (0, 2):
        s = rect(rom, 0x13DCF0, start, 2, 3)
        s.clear()
        word(s, "OH", cap=8, box=(0, 1, 16, 11), weight=1.7)
        word(s, "NO", cap=8, box=(0, 12, 16, 11), weight=1.7)
        s.finish()

    # 45. Remove the remaining marks at the edges of the first syllable.
    s = Scene(rom, 0x177AD0, 0x1E2000, 0x4B, (0x1E2800,))
    s.fill(72, 4, 80, 23, 0)
    s.fill(91, 4, 102, 8, 0)
    s.fill(95, 32, 102, 34, 0)
    s.fill(132, 88, 135, 89, 0)
    s.finish()

    # 46. Restore the hamster's contour under the second NOM from
    # the original, then reletter both variations above the ear.
    base = 0x17D070
    rom[base:base + 0xDC0] = original[base:base + 0xDC0]
    for shift, bg in enumerate((0x1E7800, 0x1E7000)):
        s = Scene(rom, base, bg, 0xDC, (bg ^ 0x800,))
        s.fill(72, 0, 136, 31, 0)
        s.fill(117, 31, 132, 37, 0)
        for x, y in [(72, 8), (104, 16)]:
            word(s, "NOM", box=(x + shift, y, 30, 15), cap=10, width=7, angle=-7 + shift * 14, spacing=2)
        s.finish()


def slips(rom, original):
    # 47. よじよじ ... つつ〜. The fall draws a diagonal, with
    # the top 24x16 block attached to two offset rows of 8x16 sprites.
    s = pairs(rom, 0x176D20, [0xA0, 0xA2, 0xA4, None, None],
              [None, 0xA6, 0xA8, 0xAA, 0xAC])
    s.clear()
    word(s, "SL", box=(0, 0, 24, 16), cap=11, width=8, weight=2.6, angle=-12)
    word(s, "IP!", box=(10, 16, 29, 16), cap=11, width=7, weight=2.6, angle=-12)
    s.finish()
    s = pairs(rom, 0x176D20, [0xAE, 0xB0, 0xB2, 0xB4, 0xB6])
    s.clear()
    s.finish()

    # 48. Three sizes of ぐり. The last two slots of the bottom row
    # are outside the transfer and must not be written.
    for n, w in [(0, 6), (6, 5), (11, 5)]:
        s = rect(rom, 0x176640, n, w, 6)
        s.clear()
        for j, ch in enumerate("RUB"):
            x = (w * 8 - 18) * j // 2
            y = (0 if n != 11 else 2) + j * 14
            word(s, ch, 2, 3, (x, y, 18, 18), cap=13, width=11, weight=3.2, slant=.05)
        s.finish()
    s = rect(rom, 0x176640, 0x6B, 3, 1)
    s.clear()
    s.finish()

    # 49. Two sizes of ばしっ over the hand.
    s = Cells(rom, 0x174F90, [
        [None, None, 7, 8, 9, 10, None], [0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, None],
        [0x25, 0x26, 0x27, 0x28, 0x29, None, None], [None, 0x36, 0x37, 0x38, 0x39, None, None],
        [None, 0x46, 0x47, 0x48, 0x49, 0x4A, None], [None, 0x56, 0x57, 0x58, 0x59, 0x5A, None],
        [None, None, 0x67, 0x68, 0x69, 0x6A, 0x6B], [None, None, None, 0x78, 0x79, 0x7A, None],
    ])
    s.clear()
    word(s, "SMA", 2, 3, (9, 8, 31, 21), cap=14, width=7, weight=2.6)
    word(s, "CK!", 2, 3, (16, 32, 31, 21), cap=14, width=7, weight=2.6)
    s.finish()


def drowsy(rom, original):
    # 53. The lower right of the Japanese exclamation shares the
    # last two sprites in the OH! caption. Leave the motion streak.
    for i, colour in [(0x50, 3), (0x60, 2)]:
        s = pairs(rom, 0x17A980, [i, i + 2, i + 6], [None, i + 4, i + 8])
        s.clear()
        word(s, "OH!", colour, box=(0, 2, 24, 14), cap=10, width=5, weight=2)
        s.finish()

    # 54. Brief and drawn-out ぬぼ〜 share the initial two syllables.
    # Palette indices 3, 2 and 1 form the three successive fade frames.
    for offset, colour, tail in [(0, 3, 0x60), (0x20, 2, 0x66), (0x40, 1, 0x70)]:
        base = 0x17F220 + offset * 16
        s = Cells(rom, base, [[None, None, None, 12, 16], [None, 4, 8, 13, 17],
                               [0, 5, 9, 14, 18], [1, 6, 10, 15, 19],
                               [2, 7, 11, None, None], [3, None, None, None, None]])
        s.clear()
        word(s, "HUH", colour, box=(8, 13, 32, 19), cap=11, width=8, weight=2.4,
             angle=9, spacing=2)
        s.finish()
        s = pairs(rom, 0x17F220, [tail, tail + 2, tail + 4])
        s.clear()
        s.finish()
        s = pairs(rom, base, [20], [22])
        s.clear()
        s.finish()

    # 55. The second mouthful is arranged as five offset pairs.
    s = Cells(rom, 0x153210, [
        [0x9A, 0x9E, None, None, None, None, None],
        [0x9B, 0x9F, 0xA2, 0xA4, 0xA6, 0xAA, 0xAC],
        [0x9C, 0xA0, 0xA3, 0xA5, 0xA7, 0xAB, 0xAD],
        [0x9D, 0xA1, None, None, 0xA8, None, None],
        [None, None, None, None, 0xA9, None, None],
    ])
    s.clear()
    for x in (0, 28):
        word(s, "NOM", box=(x + 1, 8, 26, 16), cap=10, width=6, angle=-6, spacing=2)
    s.finish()

    # 58. The り extends into three more sprites beyond SLIP.
    s = pairs(rom, 0x138F30, [0xB8, 0xBC, 0xC0, 0xC4, 0xC8, 0xCC],
              [0xBA, 0xBE, 0xC2, 0xC6, 0xCA, 0xCE])
    s.clear()
    word(s, "SLIP!", box=(0, 0, 40, 23), cap=13, width=6, weight=2.2, angle=-10)
    s.finish()


def late(rom, original):
    # 60. ゴッ appears during the return cut to the cage bars.
    s = pairs(rom, 0x13ED50, range(0x90, 0xA4, 4), range(0x92, 0xA4, 4))
    s.clear()
    word(s, "BONK", 1, 3, cap=13, width=7, angle=-11, spacing=2, weight=2.5)
    s.finish()

    # 61. Six little bites in two groups of three.
    for n in range(0, 12, 2):
        s = rect(rom, 0x187BF0, n, 2, 2)
        s.clear()
        word(s, "NIB" if n < 6 else "NOM", 3, cap=6, width=3.2, weight=1.35,
             angle=(0, 7, -7)[(n // 2) % 3])
        s.finish()

    # 63. Give each sniff its own legible two-line caption. Never write
    # into the arrow sprites or the ellipsis balloon in the last frame.
    for n in (2, 4, 6):
        s = rect(rom, 0x1427A0, n, 2, 3)
        s.clear()
        word(s, "SN", box=(0, 0, 16, 12), cap=8, width=5, weight=1.8, angle=(n - 4) * 4)
        word(s, "IFF", box=(0, 12, 16, 12), cap=7, width=3.6, weight=1.55, angle=(4 - n) * 4)
        s.finish()
    s = rect(rom, 0x1427A0, 0x36, 1, 1)
    s.clear()
    s.finish()
    s = rect(rom, 0x1427A0, 8, 6, 3)
    s.clear()
    word(s, "SNIFF", box=(0, 0, 45, 16), cap=11, width=6, weight=2.3, angle=-5, spacing=2)
    s.finish()
    s = Cells(rom, 0x1427A0, [[0x3C, 0x3D, 0x3E, None], [0x4C, 0x4D, 0x4E, None],
                              [0x5C, 0x5D, 0x5E, None], [None, 0x6D, 0x6E, 0x6F],
                              [None, None, 0x7E, 0x7F]])
    s.clear()
    word(s, "POP", 3, 1, (0, 3, 24, 17), cap=11, width=5, weight=2)
    word(s, "!", 3, 1, (16, 17, 8, 16), cap=11, width=3, weight=2)
    s.finish()

    # 64. ぐ → ぐにー → ぐにーん. The eighth column skips a tile.
    s = Cells(rom, 0x167CF0, [[3, 4, 5, 6, 7, 8, 9, 11, 12, 13],
                              [19, 20, 21, 22, 23, 24, 25, 27, 28, 29]])
    s.clear()
    for x, w, text in [(0, 24, "STR"), (24, 40, "EEEET"), (64, 16, "CH")]:
        word(s, text, 2, 3, (x, 0, w, 16), cap=10, width=5, weight=2, spacing=2)
    s.finish()

    # 66. The first part of the long ん〜 is only one 8x8 sprite.
    s = rect(rom, 0x187DB0, 0, 1, 1)
    s.clear()
    s.paint(bitmap("AH", True), 0, 1, 3)
    s.finish()

    # 67. The trick is named うふっ♡. The caption ぬぼ〜 is the same
    # dazed look as trick 54. Keep the swaying line.
    s = rect(rom, 0x143D90, 0, 6, 2)
    s.clear()
    word(s, "HUH", 3, 2, cap=10, width=9, weight=2.6, spacing=3)
    s.finish()

    # 69. The medium-sized squeak was still ぢ between CHI and !.
    s = pairs(rom, 0x13CA70, [0xBA, 0xBC])
    s.clear()
    word(s, "CHI", 3, 1, cap=7, width=3, weight=1.35)
    s.finish()

    # 70. Three separate ゆら〜っ phases. In the last, the top
    # five empty tiles to the right are really one shared blank tile.
    for phase in range(3):
        if phase == 2:
            s = Cells(rom, 0x17DE30, [
                [0x4A, 0x4B, 0x4C, 0x4D, 0x4E, None, None, None, None, None],
                [0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x60, 0x61, 0x62, 0x63, 0x64],
                [0x6A, 0x6B, 0x6C, 0x6D, 0x6E, 0x70, 0x71, 0x72, 0x73, 0x74],
            ])
        else:
            s = rect(rom, 0x17DE30, phase * 0x30, 10, 3)
        s.clear()
        word(s, "SWAY", 3, 2, (0, 0, 40, 23), cap=13, width=6, weight=2.4,
             spacing=2, angle=(0, 7, -7)[phase])
        for x in range((25, 33, 39)[phase]):
            y = (13, 14, 15, 15, 15, 14, 13, 13)[(x // 3 + phase) % 8]
            s.put(40 + x, y, 3)
            s.put(40 + x, y + 1, 3)
        s.finish()


def sleepy(rom, original):
    # 86. Four layouts in the same map bank. The last two are swapped
    # in by the animation routine after the regular pair of map loads.
    # Restore the lines of the room and the silhouette under とろ〜ん.
    base = 0x14A4E0
    maps = [0x196000, 0x196800, 0x197000, 0x197800]
    corner = Scene(original, base, maps[3], 0xF1)
    for k, bg in enumerate(maps[1:]):
        s = Scene(rom, base, bg, 0xF1, [p for p in maps if p != bg])
        y0 = (56, 64, 72)[k]
        for y in range(y0, 72):
            for x in range(56, 104):
                s.put(x, y, corner.get(x, y))
        if k == 0:
            s.fill(64, 72, 96, 78, 1)
            for y in range(78, 86):
                s.fill(65, y, 96, y + 1, 2)
            s.fill(65, 86, 72, 87, 2)
            # Ears folding down into the stripe.
            for y, row in enumerate((
                    "-----####-------------------------",
                    "----#++++##-----------######------",
                    "---#+++++++#----######++++++##----",
                    "--#+++++++++####+####+++++++++####",
                    "--#+++++++#++#######++++++++++++++",
                    "-#++++++##++######++++++++++++++++",
                    "-#++++++++++###+++++++++++++++++++",
                    "-#++++++++++##++++++++++++++++++++",
                    "-#++++++++++++++++#####+++++++++++",
                    "-#+++++++++++++++#+++++##+++++++++"), 76):
                for x, ch in enumerate(row, 60):
                    s.put(x, y, {"-": 1, "+": 2, "#": 3}[ch])
        elif k == 1:
            s.fill(56, 72, 104, 83, 1)
            for y, x, x2 in [(83, 75, 81), (84, 67, 90), (85, 60, 99)]:
                s.fill(56, y, 104, y + 1, 1)
                s.fill(x, y, x2 + 1, y + 1, 3)
            s.fill(64, 85, 82, 86, 2)
            s.fill(59, 86, 77, 87, 2)
            s.fill(63, 87, 71, 88, 2)
        else:
            s.fill(49, 72, 111, 84, 1)
            for y, x, x2 in [(84, 77, 83), (85, 74, 87), (86, 73, 89), (87, 71, 92)]:
                s.fill(52, y, 111, y + 1, 1)
                s.fill(x, y, x2 + 1, y + 1, 3)
                if y > 84:
                    s.fill(x + (1 if y == 86 else 3), y, x2 - (1 if y == 86 else 3), y + 1, 2)
            s.fill(61, 87, 68, 88, 3)
            s.fill(63, 87, 66, 88, 2)
            s.fill(93, 87, 105, 88, 3)
        for n in range(k + 1):
            x = (75, 62, 57)[k] + n * 16
            y = (64, 67, 73)[k]
            size = (7, 9, 7)[k] - n * (k != 2)
            mask = letter.render("Z", cap=size, width=size - 1, weight=2.4, slant=.12)
            styled(s, mask, x, y, 3, outline=0)
        s.finish()


def input_rom(original):
    rom = bytearray(original)
    for g in json.loads(Path("project.json").read_text(encoding="utf-8"))["gfx"]:
        if g["name"].startswith("trick"):
            with Image.open(g["png"]) as im:
                data = gfx.pack(im, GB, g["count"], g["order"])
            a = int(g["offset"], 16)
            rom[a:a + len(data)] = data
    return bytes(rom)


def draw(rom, original):
    for f in [borders, gimme, stretches, stare, munch, squeeze, snooze,
              ribbon_and_cup, leaps, slips, drowsy,
              late, sleepy]:
        f(rom, original)


def main():
    original = Path("rom/original.gbc").read_bytes()
    if crc32(original) != 0x8A4D86A0:
        raise SystemExit("Expected Hamster Club (Japan) CRC32 8A4D86A0")
    before = input_rom(original)
    rom = bytearray(before)
    draw(rom, original)
    Path("patches/animations.ips").write_bytes(patch.ips_create(before, bytes(rom)))
    print("Wrote patches/animations.ips")


if __name__ == "__main__":
    main()
