"""Build patches/scenes.ips from the original cartridge and two English sheets.

The text in these pictures is tile art. Preserve the GB and GBC palettes, VRAM
transfers and map sizes. Reuse only tiles freed by the changed lettering.
Run from src/ after make_font.py and the colour title redraw.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from zlib import crc32

from PIL import Image

import letter
from make_font import KEEP, NEW, gfx
from rhtk import patch
from sheet import Sheet, styled

GB = "2bpp_gb"


def tiles(path):
    with Image.open("gfx/edit/" + path + ".png") as im:
        return gfx.pack(im, GB)


class Scene(Sheet):
    """Paint a visible 20 x 18 background in colour indices, then repack it.

    All these screens load two consecutive tile ranges into $9000 then $8800
    (or just the first). No flipped tiles or bank 1 in these areas. The tile
    number is therefore also the tile's index in the cartridge chunk.
    """

    w, h = 160, 144

    def __init__(self, rom, base, bg, count, protect=()):
        self.rom, self.base, self.bg, self.count = rom, base, bg, count
        self.protected = set()
        for other in protect:
            self.protected.update(rom[other:other + 1024])
        self.ids = bytes(rom[bg:bg + 1024])
        self.grid = [[0] * self.w for _ in range(self.h)]
        self.changed = set()
        for y in range(18):
            for x in range(20):
                addr = base + 16 * self.ids[y * 32 + x]
                for j, row in enumerate(gfx.decode_tile(rom[addr:addr + 16], GB)):
                    self.grid[y * 8 + j][x * 8:x * 8 + 8] = row

    def put(self, x, y, v):
        if not (0 <= x < self.w and 0 <= y < self.h and 0 <= v <= 3):
            raise ValueError((x, y, v))
        if self.grid[y][x] != v:
            self.changed.add(y // 8 * 32 + x // 8)
            self.grid[y][x] = v

    def get(self, x, y):
        return self.grid[y][x]

    def finish(self):
        # A slot is writable only if every cell referring to it is being
        # redrawn, including offscreen cells and the alternate maps above.
        groups = defaultdict(list)
        held = set(self.protected)
        for pos, n in enumerate(self.ids):
            if pos not in self.changed:
                held.add(n)
                continue
            if self.rom[self.bg + 1024 + pos] & 0x68 or n >= self.count:
                raise ValueError(f"unsupported tile at {self.bg + pos:#x}")
            x, y = (pos % 32) * 8, (pos // 32) * 8
            key = gfx.encode_tile([row[x:x + 8] for row in self.grid[y:y + 8]], GB)
            if self.read(n) == key:
                held.add(n)
            else:
                groups[key].append(pos)
        free = {self.ids[p] for ps in groups.values() for p in ps} - held
        fixed = {self.read(n): n for n in sorted(held) if n < self.count}
        if len(set(groups) - fixed.keys()) > len(free):
            raise ValueError(f"{self.bg:#x} needs {len(set(groups) - fixed.keys())} tiles, "
                             f"only {len(free)} free")
        for key, positions in groups.items():
            if key in fixed:
                n = fixed[key]
            else:
                n = next((self.ids[p] for p in positions if self.ids[p] in free), min(free))
                free.remove(n)
                start = self.base + 16 * n
                self.rom[start:start + 16] = key
            for pos in positions:
                self.rom[self.bg + pos] = n

    def read(self, n):
        start = self.base + 16 * n
        return bytes(self.rom[start:start + 16])


# Five-pixel lettering for small sound effects, seven for the stage signs.
SMALL = {
    "K": (5, 5, 6, 5, 5), "I": (7, 2, 2, 2, 7),
    "C": (3, 4, 4, 4, 3), "H": (5, 5, 7, 5, 5),
    "A": (2, 5, 7, 5, 5), "E": (7, 4, 6, 4, 7), "L": (4, 4, 4, 4, 7),
    "O": (2, 5, 5, 5, 2), "P": (6, 5, 6, 4, 4), "R": (6, 5, 6, 5, 5),
    "S": (3, 4, 2, 1, 6), "T": (7, 2, 2, 2, 2), "!": (2, 2, 2, 0, 2),
    "F": (7, 4, 6, 4, 4),
}
SIGN = {
    "A": (14, 17, 17, 31, 17, 17, 17), "H": (17, 17, 17, 31, 17, 17, 17),
    "N": (17, 25, 25, 21, 19, 19, 17), "M": (17, 27, 21, 21, 17, 17, 17),
    "G": (14, 17, 16, 23, 17, 17, 14), "I": (31, 4, 4, 4, 4, 4, 31),
    "B": (30, 17, 17, 30, 17, 17, 30), "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30), "E": (31, 16, 16, 30, 16, 16, 31),
    "L": (16, 16, 16, 16, 16, 16, 31), "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16), "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30), "U": (17, 17, 17, 17, 17, 17, 14),
    "'": (8, 8, 16, 0, 0, 0, 0), " ": (0,) * 7,
}


def bitmap(word, small=False):
    font, width, height = (SMALL, 3, 5) if small else (SIGN, 5, 7)
    return [[bit for ch in word for bit in
             [(font[ch][y] >> i) & 1 for i in reversed(range(width))] + [0]][:-1]
            for y in range(height)]


def stack(pic, word, x, y, step, colour, shifts=(), **options):
    for i, ch in enumerate(word):
        mask = letter.render(ch, **options)
        pic.paint(mask, x + (shifts[i] if shifts else 0) - len(mask[0]) // 2,
                  y + i * step, colour)


def title(rom):
    # DMG uses a separate logo. Match by screen position, as the original
    # colour map splits some repeated DMG tiles into two palette variants.
    cgb = tiles("art/title_logo_bg9000")
    dmg = rom[0x74800:0x74C00]
    band = {32 * y + x for y in range(1, 7) for x in range(20)}
    used = {v for pos, v in enumerate(dmg) if pos not in band}
    redraw = {}
    for pos in sorted(band):
        t, s = dmg[pos], rom[0xE4F10 + pos]
        data = cgb[s * 16:s * 16 + 16]
        if len(data) != 16 or redraw.setdefault(t, data) != data:
            raise ValueError("colour title does not fit the monochrome tiles")
        start = 0x6C000 + 16 * t
        if t in used and rom[start:start + 16] != data:
            raise ValueError("DMG title would affect another cell")
        rom[start:start + 16] = data


def stages(rom):
    for base, bg, count, row, other in (
        (0xBE8D0, 0xA7000, 0xB0, 2, (0xB6000, 0xB6800)),
        (0xB0000, 0xA7800, 0x9E, 1, (0xAC000, 0xB7000)),
    ):
        s = Scene(rom, base, bg, count, other)
        s.fill(40, row * 8, 120, row * 8 + 8, 3)
        s.paint(bitmap("BREEDERS'"), 44, row * 8 + 1, 0)
        s.paint(bitmap("CUP"), 99, row * 8 + 1, 0)
        s.finish()


def birth(rom):
    # The cries still show through above and below the alternate birth panel.
    # Both layouts use the same pair of tiles each time.
    s = Scene(rom, 0xC6570, 0x60000, 0x51)
    for pos, n in enumerate(s.ids):
        if n not in (3, 4):
            continue
        x, y = pos % 32 * 8, pos // 32 * 8
        s.fill(x, y, x + 8, y + 8, 0)
        s.paint(bitmap("EE" if n == 3 else "P!", True), x + (n == 4), y + 1, 3)
    s.finish()
    if rom[0x60000:0x60400] != s.ids:
        raise ValueError("birth layout no longer shares the cry tiles")


def cage(rom):
    s = Scene(rom, 0x59A20, 0x57000, 0x7A)
    s.fill(16, 96, 144, 128, 0)
    font = tiles("font")
    codes = {**KEEP, **NEW}
    for row, text in [(13, "You got the"), (15, "Gorgeous Cage!")]:
        for col, ch in enumerate(text, (20 - len(text)) // 2):
            if ch == " ":
                continue
            addr = codes[ch] * 16
            s.paint(gfx.decode_tile(font[addr:addr + 16], GB), col * 8, row * 8, 3)
    s.finish()


def care(rom):
    s = Scene(rom, 0xCEF90, 0xCB000, 0x6D)
    for x, y in [(32, 8), (112, 8), (8, 24), (136, 32)]:
        s.fill(x, y, x + 16, y + 32, 0)
        stack(s, "NOM", x + 8, y + 1, 10, 3, (-1, 1, 0),
              cap=7, width=6, weight=1.8, slant=0.16)
    s.finish()

    s = Scene(rom, 0xC53A0, 0xC1800, 0x71)
    for x, y in [(40, 8), (32, 32)]:
        s.fill(x + 5, y + 5, x + 15, y + 16, 1)
        s.paint(bitmap("PL", True), x + 6, y + 5, 3)
        s.paint(bitmap("OP", True), x + 7, y + 11, 3)
    s.finish()

    s = Scene(rom, 0xCE8B0, 0xCA800, 0x6E)
    s.fill(90, 8, 136, 32, 0)
    for x, y, h in [(91, 16, 11), (105, 12, 9), (120, 9, 6)]:
        s.paint(letter.render("Z", cap=h, width=h - 2, weight=2, slant=0.1), x, y, 3)
    s.finish()

    s = Scene(rom, 0xCC720, 0xD3800, 0x7A)
    for x, y in [(80, 8), (64, 64)]:
        s.fill(x + 1, y, x + 15, y + 28, 1)
        s.fill(x + 5, y + 28, x + 14, y + 32, 1)
        stack(s, "RIP", x + 8, y, 11, 3, (-2, 0, 1),
              cap=8, weight=1.8, slant=0.18)
    s.finish()

    s = Scene(rom, 0xCCEC0, 0xD3000, 0x6D)
    s.fill(113, 9, 151, 28, 0)
    s.paint(letter.render("KICK!", cap=9, width=5, weight=2, slant=0.22,
                          angle=-6, bounce=0.6), 113, 12, 3)
    s.finish()

    s = Scene(rom, 0xC4640, 0xC0000, 0x7C)
    for x, y in [(8, 56), (128, 48), (24, 80), (112, 80)]:
        s.fill(x, y, x + 24, y + 16, 0)
        mask = [row[:16] + row[17:22] for row in bitmap("ROLL")]
        styled(s, mask, x + 1, y + 4, 1, outline=3)
    s.finish()


def stories(rom):
    # The rival's huff of frustration on losing the Special Cup.
    s = Scene(rom, 0x58880, 0x56000, 0xA7)
    s.replace(64, 0, 80, 8, (1,), 0)
    s.replace(64, 8, 80, 88, (1,), 3)
    stack(s, "GRRR!", 72, 9, 16, 1, (0, 0, 0, 1, -2),
          cap=11, width=9, slant=0.13, weight=2.6)
    s.finish()

    # 再チャレンジ / はい スタートボタン おして〜 and a groan.
    s = Scene(rom, 0x673A0, 0x55800, 0x9D)
    s.fill(132, 8, 149, 88, 1)
    stack(s, "RETRY!", 140, 10, 13, 3, (0, -1, 0, 1, 1, 1),
          cap=9, width=8, weight=2.3, slant=0.12)
    s.fill(49, 8, 71, 40, 0)
    s.fill(60, 40, 71, 46, 0)
    for i, ch in enumerate("PRESS"):
        s.paint(bitmap(ch, True), 49 + i * 4, 11 + i // 2, 3)
    for i, ch in enumerate("START!"):
        s.paint(bitmap(ch, True), 48 + i * 4, 19 + i // 2, 3)
    s.fill(70, 65, 78, 80, 0)
    for i, ch in enumerate("OOF"):
        s.paint(bitmap(ch, True), 71 + i, 65 + 6 * i, 3)
    s.finish()

    # ずし〜ん. Keep a clean gap between the lettering and the ears.
    s = Scene(rom, 0x73070, 0xDD000, 0xD8, (0xDD800,))
    s.fill(22, 0, 127, 14, 1)
    s.fill(22, 14, 60, 18, 1)
    s.fill(28, 18, 49, 31, 1)
    s.fill(60, 14, 80, 16, 1)
    s.fill(56, 16, 80, 18, 0)
    s.fill(112, 20, 117, 22, 0)
    s.fill(80, 14, 106, 16, 1)
    s.fill(112, 14, 146, 22, 1)
    s.fill(117, 22, 146, 26, 1)
    mask = letter.render("THOOM!", cap=10, width=12, weight=2.7, slant=0.2, spacing=3)
    styled(s, mask, 30, 2, 3, outline=0)
    s.finish()

    s = Scene(rom, 0x5B580, 0xDE000, 0x84, (0xDE800,))
    s.fill(97, 8, 127, 80, 0)
    stack(s, "CHOMP!", 111, 9, 12, 3, (-4, -2, 0, 1, 1, 4),
          cap=9, width=8, weight=2.1, slant=0.13)
    s.finish()


def gnaw(rom):
    # ガリガリ. Repair the cage bars behind five repetitions of the sound.
    s = Scene(rom, 0xD6880, 0xD2800, 0x56)
    for x in (8, 120):
        s.fill(x, 8, x + 24, 56, 0)
        for dx in (5, 7, 21, 23):
            s.fill(x + dx, 8, x + dx + 1, 56, 3)
    # Above the left ear.
    s.fill(48, 8, 72, 22, 0)
    for y, edge in enumerate([68, 66, 66, 65, 65, 65, 65, 65, 65, 64,
                              64, 64, 63, 62, 61, 60], 22):
        s.fill(48, y, edge, y + 1, 0)
        if y > 23:
            s.put(edge, y, 3)
    s.fill(58, 39, 61, 49, 2)
    s.put(58, 38, 0)
    s.put(58, 39, 0)
    s.put(58, 40, 3)
    # Lower copies straddle the red rim.
    for x in (32, 104):
        for y in range(49, 64):
            left = x if x == 32 else (108 if y < 59 else 109)
            right = 52 if x == 32 else 125
            s.fill(left, y, right, y + 1, 0)
        for y in range(64, 96):
            v = 3 if y in (64, 79) else 0 if y in (66, 77) else 2
            left = 36 if x == 32 else (110 if y < 67 else 108)
            s.fill(left, y, x + (20 if y >= 67 else 19), y + 1, v)
    s.fill(126, 56, 127, 58, 0)
    # Restore the hamster contour and the left paw at the rim.
    for y, x in enumerate([53, 53, 53, 52, 52, 51, 51, 51, 51, 50, 49], 49):
        s.fill(x - 1, y, 54, y + 1, 2)
        s.put(x - 1, y, 0)
        s.put(x, y, 3)
    s.fill(51, 59, 55, 63, 0)
    s.fill(50, 61, 56, 64, 0)
    s.fill(105, 60, 110, 63, 2)
    for x, y in [(50, 59), (51, 60), (52, 60), (53, 61), (54, 62)]:
        s.put(x, y, 3)
    for x, y in [(107, 59), (108, 60), (108, 61), (108, 62), (105, 62), (106, 61)]:
        s.put(x, y, 3)
    # Ink fits between the bars. The lower copies clear both dark rim lines.
    glyphs = (
        (0x3E, 0x63, 0x60, 0x6F, 0x63, 0x63, 0x3E),  # G
        (0x63, 0x73, 0x73, 0x6B, 0x67, 0x67, 0x63),  # N
        (0x1C, 0x36, 0x63, 0x63, 0x7F, 0x63, 0x63),  # A
        (0x63, 0x63, 0x63, 0x6B, 0x6B, 0x3E, 0x36),  # W
    )
    for x, y, gap in [(19, 12, 11), (131, 12, 11), (49, 10, 9),
                      (41, 49, 8), (113, 49, 8)]:
        for i, rows in enumerate(glyphs):
            mask = [[(bits >> a) & 1 for a in range(6, -1, -1)] for bits in rows]
            top = y + gap * i + (4 if y == 49 and i >= 2 else 0)
            s.paint(mask, x, top, 3)
    s.finish()


def twitch(rom):
    # Trick 56 alternates between two full backgrounds. Only the second
    # one carries the little ぴくっ above the hamster's ear.
    s = Scene(rom, 0x17E580, 0x1F6000, 0xCA, (0x1F5800,))
    s.fill(81, 20, 115, 51, 0)
    mask = letter.render("TWITCH", cap=6, width=3.8, weight=1.5, slant=0.08,
                         angle=-32, spacing=1.3)
    s.paint(mask, 80, 21, 3)
    s.finish()


def main():
    original = Path("rom/original.gbc").read_bytes()
    if crc32(original) != 0x8A4D86A0:
        raise SystemExit("Expected Hamster Club (Japan) CRC32 8A4D86A0")
    rom = bytearray(original)
    for redraw in (title, stages, birth, cage, care, gnaw, stories, twitch):
        redraw(rom)
    Path("patches").mkdir(exist_ok=True)
    Path("patches/scenes.ips").write_bytes(patch.ips_create(original, bytes(rom)))
    print("Wrote patches/scenes.ips")


if __name__ == "__main__":
    main()
