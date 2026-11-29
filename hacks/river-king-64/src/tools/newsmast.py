"""Fishing newspaper masthead: hand-lettered "Fishing NEWS" in place of つり新聞.

The newspaper reader (ov19 0x8020ECD8) loads its 288x216 CI4 background (stored bottom-up) with
0x8037D000(0, 3, 0x8035AD20, 0x80363660).  The masthead is part of that picture: yellow ink with a
1 px black outline on a dithered brown plaque (rows 14..46, cols 14..125 counted from the top).
つり is a flowing brush stroke, 新聞 blocky 3 px strokes; the English keeps that contrast: a brush
"Fishing" and a blocky "NEWS".  The build points the loader call at the engine's news_bg(), which
runs the original loader and then repaints the plaque from the run list generated here.

Colours (palette indices): 0 outline, 14 light ink, 8 dark ink (checker dither), 10/11 plaque."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CALL = 0x8020F264           # jal 0x8037D000 (ov19 RAM), newspaper background
X0, Y0, W, H = 15, 15, 110, 31          # canvas inside the plaque (top-down coordinates)
IMG_W, IMG_H = 288, 216

# Hand-drawn ink masks ('#' = ink).  Outline and dither are added by render().
GLYPHS = {
 'F': (0, 1, [                       # brush F: heavy head, thin bar with an upturned flick,
  '............##',                  # stem swelling then sweeping left into a tail
  '.##.......####',
  '############..',
  '###########...',
  '.####.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###....##...',
  '..#########...',
  '..########....',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '..###.........',
  '.###..........',
  '.###..........',
  '###...........',
  '##............',
  ]),
 'i': (0, 9, [
  '.##.',
  '####',
  '.##.',
  '....',
  '....',
  '.##.',
  '###.',
  '.##.',
  '.##.',
  '.##.',
  '.##.',
  '.##.',
  '.##.',
  '.##.',
  '.###',
  '..##',
  ]),
 's': (0, 14, [
  '...####',
  '.######',
  '###...#',
  '###....',
  '####...',
  '.####..',
  '..####.',
  '...####',
  '....###',
  '.....##',
  '#....##',
  '######.',
  '#####..',
  ]),
 'h': (0, 3, [
  '.##.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.###.',
  '#######.',
  '####.###',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '##....##',
  ]),
 'n': (0, 14, [
  '.##.###.',
  '#######.',
  '####.###',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...##',
  '###...###',
  '##.....##',
  ]),
 'g': (0, 14, [
  '..#######',
  '.########',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '.#######.',
  '..####.##',
  '.......##',
  '.......##',
  '##....###',
  '#######..',
  '.#####...',
  ]),
 # blocky capitals after 新聞: straight 3 px strokes, square ends, 21 rows like the kanji
 'N': (0, 8, [
  '####..###',
  '####..###',
  '#####.###',
  '#####.###',
  '###.#####',
  '###.#####',
  '###..####',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  '###...###',
  ]),
 'E': (0, 8, [
  '#######',
  '#######',
  '#######',
  '###....',
  '###....',
  '###....',
  '###....',
  '###....',
  '######.',
  '######.',
  '######.',
  '###....',
  '###....',
  '###....',
  '###....',
  '###....',
  '###....',
  '###....',
  '#######',
  '#######',
  '#######',
  ]),
 'W': (0, 8, [
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '###..###..###',
  '#############',
  '#############',
  '#############',
  ]),
 'S': (0, 8, [
  '.#######',
  '########',
  '###..###',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '###.....',
  '########',
  '########',
  '########',
  '.....###',
  '.....###',
  '.....###',
  '.....###',
  '.....###',
  '.....###',
  '.....###',
  '###..###',
  '########',
  '#######.',
  ]),
}

# (glyph, x of its left column on the canvas)
LAYOUT = [('F', 2), ('i', 14), ('s', 19), ('h', 27), ('i', 35), ('n', 40), ('g', 49),
          ('N', 61), ('E', 73), ('W', 83), ('S', 99)]


def ink_mask():
    m = [[0] * W for _ in range(H)]
    for g, x in LAYOUT:
        _, y, rows = GLYPHS[g]
        for dy, r in enumerate(rows):
            for dx, c in enumerate(r):
                if c == '#':
                    assert 1 <= x + dx < W - 1 and 1 <= y + dy < H - 1, (g, x + dx, y + dy)
                    m[y + dy][x + dx] = 1
    return m


def render():
    """Canvas of palette indices (top-down), None where the plaque shows."""
    m = ink_mask()
    out = [[None] * W for _ in range(H)]
    for y in range(H):
        for x in range(W):
            if m[y][x]:
                X, Y = X0 + x, Y0 + y
                dark = (X + Y) & 1 and (X * 7 + Y * 3) % 11 != 0
                out[y][x] = 8 if dark else 14
            elif any(0 <= y + j < H and 0 <= x + i < W and m[y + j][x + i]
                     for j in (-1, 0, 1) for i in (-1, 0, 1)):
                out[y][x] = 0
    return out


def plaque(X, Y):
    """Brown plaque dither (10/11) for a pixel that the Japanese ink used to cover."""
    return 11 if ((X + Y) & 1) ^ ((X * 5 + Y * 9) % 7 == 0) else 10


def full_canvas():
    c = render()
    return [[c[y][x] if c[y][x] is not None else plaque(X0 + x, Y0 + y) for x in range(W)]
            for y in range(H)]


def apply(bgpx):
    """bgpx: list of 216 top-down rows of 288 palette indices; repaint the plaque in place."""
    c = full_canvas()
    for y in range(H):
        bgpx[Y0 + y][X0:X0 + W] = c[y]
    return bgpx


def runs():
    """Canvas packed as CI4 bytes (W even): rows top-down."""
    c = full_canvas()
    b = bytearray()
    for r in c:
        for x in range(0, W, 2):
            b.append(r[x] << 4 | r[x + 1])
    return bytes(b)


def write_header(path):
    b = runs()
    with open(path, 'w') as f:
        f.write('/* generated by tools/newsmast.py */\n#define NM_X0 %d\n#define NM_Y0 %d\n#define NM_W %d\n'
                '#define NM_H %d\n#define NM_IMG_W %d\n#define NM_IMG_H %d\n' % (X0, Y0, W, H, IMG_W, IMG_H))
        f.write('static const unsigned char NM_PIX[%d] = {%s};\n' % (len(b), ','.join(str(v) for v in b)))


def patch(rom, sym, delta=0x8004AD30):
    import struct
    o = CALL - delta
    assert rom[o:o + 4] == struct.pack('>I', 0x0C000000 | ((0x8037D000 >> 2) & 0x3FFFFFF)), hex(o)
    rom[o:o + 4] = struct.pack('>I', 0x0C000000 | ((sym['news_bg'] >> 2) & 0x3FFFFFF))


def patch_head(rom, sym, delta=0x8004AD30):
    """Header text: the fish name label call -> news_name, the 2-cell status paste -> news_status."""
    import struct
    def jal(t): return struct.pack('>I', 0x0C000000 | ((t >> 2) & 0x3FFFFFF))
    o = 0x8020F2C0 - delta
    assert rom[o:o + 4] == jal(0x8003E508), hex(o)
    rom[o:o + 4] = jal(sym['news_name'])
    o = 0x8020F590 - delta
    assert rom[o:o + 4] == jal(0x8002C6C8) and rom[o + 8:o + 12] == bytes.fromhex('3c02801b'), hex(o)
    rom[o:o + 4] = jal(sym['news_status'])
    rom[o + 8:o + 16] = struct.pack('>II', 0x08000000 | ((0x8020F818 >> 2) & 0x3FFFFFF), 0)


def preview(bgfile, out, scale=6):
    from PIL import Image
    d = open(bgfile, 'rb').read()
    px = []
    for b in d[:0x7980]:
        px += [b >> 4, b & 15]
    rows = [px[y * IMG_W:(y + 1) * IMG_W] for y in range(IMG_H)][::-1]
    p = d[0x7980:0x79A0]
    pal = []
    for i in range(16):
        v = int.from_bytes(p[2 * i:2 * i + 2], 'big')
        pal.append(((v >> 11 & 31) * 255 // 31, (v >> 6 & 31) * 255 // 31, (v >> 1 & 31) * 255 // 31))
    crop = (8, 8, 132, 52)
    before = [r[crop[0]:crop[2]] for r in rows[crop[1]:crop[3]]]
    apply(rows)
    after = [r[crop[0]:crop[2]] for r in rows[crop[1]:crop[3]]]
    w, h = crop[2] - crop[0], crop[3] - crop[1]
    im = Image.new('RGB', (w, h * 2 + 2))
    for y in range(h):
        for x in range(w):
            im.putpixel((x, y), pal[before[y][x]])
            im.putpixel((x, y + h + 2), pal[after[y][x]])
    im.resize((w * scale, (h * 2 + 2) * scale), Image.NEAREST).save(out)


if __name__ == '__main__':
    preview(sys.argv[1], sys.argv[2])
