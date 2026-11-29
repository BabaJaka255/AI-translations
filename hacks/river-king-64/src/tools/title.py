"""Title screen: English "Start" button and copyright line.

The title overlay (ROM 0x2BEE50, RAM 0x801E1DF0) loads its images through 0x8037D000(idx, set, dst, pal).
Image 7 is the "はじめる" button (CI4 64x16) and image 8 the copyright line (CI4 192x10); both come
from a compressed archive.  The build points those two calls at the engine's title_tex(), which copies
the CI4 pixels and the 16-colour palette generated here (palettes kept as the originals:
0 clear, 1 white text, 2 box / background).  The logo stays as it is."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CALLS = {7: 0x801E2DCC, 8: 0x801E2DEC}     # jal 0x8037D000 sites (title overlay RAM)
OVL_DELTA = 0x7FF22FA0                      # RAM - ROM for the title overlay
PAL = {7: [0x0000, 0xFFFF, 0x02C1] + [0x0001] * 13,
       8: [0x0001, 0xFFFF, 0x02C0] + [0x0001] * 13}

def draw(px, w, rows, x0, y0):
    for y, r in enumerate(rows):
        for x, v in enumerate(r):
            if v and 0 <= y0 + y < len(px) // w and 0 <= x0 + x < w:
                px[(y0 + y) * w + x0 + x] = 1


# Hand-drawn lettering (the project lead: no stock fonts in redrawn graphics).  The original はじめる is thin,
# rounded white brush kana with a few 2-px swells and flicked stroke ends; "Start" follows that.
START_GLYPHS = [
    ['.....###..',     # S: brush stroke, heavier spine, flicked top end
     '...##...##',
     '..#......#',
     '.##.......',
     '.#........',
     '.##.......',
     '..###.....',
     '....###...',
     '......##..',
     '.......##.',
     '........#.',
     '#......##.',
     '.######...'],
    ['......',         # t
     '..#...',
     '..#...',
     '..#...',
     '######',
     '..#...',
     '..#...',
     '..#...',
     '..#...',
     '..#...',
     '..#...',
     '..##.#',
     '...##.'],
    ['........',       # a: open bowl with a kana-like tail
     '........',
     '........',
     '........',
     '.####...',
     '#....#..',
     '.....#..',
     '.....#..',
     '..####..',
     '.##..#..',
     '#....#..',
     '#...##..',
     '.###..##'],
    ['.......',        # r
     '.......',
     '.......',
     '.......',
     '#..###.',
     '#.#...#',
     '##.....',
     '##.....',
     '#......',
     '#......',
     '#......',
     '#......',
     '#......'],
    ['......',
     '..#...',
     '..#...',
     '..#...',
     '######',
     '..#...',
     '..#...',
     '..#...',
     '..#...',
     '..#...',
     '..#...',
     '..##.#',
     '...##.'],
]
START = [''.join(g[y] + '..' for g in START_GLYPHS)[:-2] for y in range(13)]

# small rounded lettering for the copyright line (the original kana there are 1-px, rounded, 8 rows)
SMALL = {
    '©': ['.#####.', '#.....#', '#..##.#', '#.#...#', '#..##.#', '#.....#', '.#####.'],
    '1': ['.#.', '##.', '.#.', '.#.', '.#.', '.#.', '###'],
    '9': ['.##.', '#..#', '#..#', '.###', '...#', '..#.', '##..'],
    '8': ['.##.', '#..#', '#..#', '.##.', '#..#', '#..#', '.##.'],
    'V': ['#...#', '#...#', '#...#', '.#.#.', '.#.#.', '.#.#.', '..#..'],
    'I': ['###', '.#.', '.#.', '.#.', '.#.', '.#.', '###'],
    'S': ['.###', '#...', '#...', '.##.', '...#', '...#', '###.'],
    'i': ['#', '.', '#', '#', '#', '#', '#'],
    'c': ['...', '...', '.##', '#..', '#..', '#..', '.##'],
    't': ['.#.', '.#.', '###', '.#.', '.#.', '.#.', '..#'],
    'o': ['....', '....', '.##.', '#..#', '#..#', '#..#', '.##.'],
    'r': ['...', '...', '#.#', '##.', '#..', '#..', '#..'],
    'n': ['....', '....', '#.#.', '##.#', '#..#', '#..#', '#..#'],
    'e': ['....', '....', '.##.', '#..#', '####', '#...', '.###'],
    'a': ['....', '....', '.##.', '...#', '.###', '#..#', '.###'],
    'v': ['.....', '.....', '#...#', '#...#', '.#.#.', '.#.#.', '..#..'],
    'f': ['..##', '.#..', '###.', '.#..', '.#..', '.#..', '.#..'],
    'w': ['.......', '.......', '#.....#', '#.....#', '#..#..#', '#.#.#.#', '.#...#.'],
}


def rows_of(art):
    return [[1 if ch == '#' else 0 for ch in r] for r in art]


def start_button():
    w, h = 64, 16
    px = [2] * (w * h)
    for x in (0, 1, w - 2, w - 1):            # rounded corners as in the original
        px[x] = px[(h - 1) * w + x] = 0
    for y in (1, h - 2):
        px[y * w] = px[y * w + w - 1] = 0
    r = rows_of(START)
    draw(px, w, r, (w - len(r[0])) // 2 + 1, 1)
    return w, h, px


def copyright_line(text='©1998 Victor Interactive Software'):
    w, h = 192, 10
    px = [2] * (w * h)
    gap, space = 1, 4
    width = sum(space if c == ' ' else len(SMALL[c][0]) + gap for c in text) - gap
    x = (w - width) // 2
    for c in text:
        if c == ' ':
            x += space; continue
        draw(px, w, rows_of(SMALL[c]), x, 1)
        x += len(SMALL[c][0]) + gap
    return w, h, px


def ci4(px, w):
    # the title draws these textures bottom-up: store the rows reversed
    rows = [px[y:y + w] for y in range(0, len(px), w)][::-1]
    px = [v for r in rows for v in r]
    return bytes((px[i] << 4) | px[i + 1] for i in range(0, len(px), 2))


def images():
    out = {}
    for idx, (w, h, px) in ((7, start_button()), (8, copyright_line())):
        out[idx] = (w, h, px, ci4(px, w))
    return out


def write_header(path):
    lines = ['/* generated by tools/title.py */']
    for idx, (w, h, px, data) in images().items():
        lines.append('static const unsigned char TITLE_TEX%d[%d] __attribute__((aligned(8))) = {%s};'
                     % (idx, len(data), ','.join(str(b) for b in data)))
        lines.append('static const unsigned short TITLE_PAL%d[16] __attribute__((aligned(8))) = {%s};'
                     % (idx, ','.join('0x%04X' % v for v in PAL[idx])))
    open(path, 'w').write('\n'.join(lines) + '\n')


def patch(rom, sym):
    import struct
    for idx, ram in CALLS.items():
        o = ram - OVL_DELTA
        assert rom[o:o + 4] == struct.pack('>I', 0x0C000000 | ((0x8037D000 >> 2) & 0x3FFFFFF)), hex(ram)
        rom[o:o + 4] = struct.pack('>I', 0x0C000000 | ((sym['title_tex'] >> 2) & 0x3FFFFFF))


def preview(path):
    from PIL import Image
    cols = {0: (40, 90, 40), 1: (255, 255, 255), 2: (10, 60, 10)}
    ims = []
    for idx, (w, h, px, _) in images().items():
        im = Image.new('RGB', (w, h)); im.putdata([cols[v] for v in px]); ims.append(im.resize((w * 4, h * 4), Image.NEAREST))
    W = max(i.size[0] for i in ims); H = sum(i.size[1] + 8 for i in ims)
    g = Image.new('RGB', (W, H), (0, 0, 0)); y = 0
    for i in ims: g.paste(i, (0, y)); y += i.size[1] + 8
    g.save(path)


if __name__ == '__main__':
    preview(sys.argv[1] if len(sys.argv) > 1 else 'title_preview.png')
