"""Text painted into shop interiors -> English, hand-drawn (same conventions as the Shiokaze patch).

  python3 tools/shopart.py            before/after PNGs in build/shopart/

The building interiors are the 320x240 pictures at ROM 0x8221E0-0x92F440 (same LZSS {w, h, palette,
CI4} streams as tools/pages.py, stored bottom-up). Three shops have lettering in them:

  dango shop     だんご nobori (three banners: 0x82AA1C, two in 0x82CEF0) -> DANGO, stacked brush
                 capitals in the cream of the old strokes; the dango skewer under the word is original
  souvenir shop  みやげ nobori (0x8B5FC0) -> GIFT; the diamond crest under it is original
  sushi bar      鮨 board (0x8F36D8, 0x8F609C) -> SU / SHI on two lines in the same ink (a nigiri
                 icon was tried first and read as a burger)
Everything else in these pictures was checked at 2x (2026-11-24): price tags, calendars, notices and
wall scrolls are marks, not letters.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pages  # noqa: E402

# Brush capitals, 8 rows: '#' stroke, '+' soft end of a stroke.
BRUSH = {
    'D': ["+#####+...",
          ".##..+##+.",
          ".##...+##.",
          ".##....##.",
          ".##....##.",
          ".##...+##.",
          ".##..+##+.",
          "+#####+..."],
    'A': ["....+#+...",
          "...+###...",
          "...##+##..",
          "..+#+.##..",
          "..##..+#+.",
          ".+######+.",
          ".##....##.",
          "+#+....+##"],
    'N': ["##+....+#.",
          "###+...##.",
          "##+#+..##.",
          "##.+#+.##.",
          "##..+#+##.",
          "##...+###.",
          "##....+##.",
          "#+.....+#."],
    'G': ["..+####+..",
          ".+##..+##.",
          "+##.....+.",
          "##+.......",
          "##+..+###.",
          "+##....##.",
          ".+##..+##.",
          "..+####+#."],
    'O': ["..+####+..",
          ".+##..##+.",
          "+#+....+#+",
          "##......##",
          "##......##",
          "+#+....+#+",
          ".+##..##+.",
          "..+####+.."],
    'I': [".+####+.",
          "...##...",
          "...##...",
          "...##...",
          "...##...",
          "...##...",
          "...##...",
          ".+####+."],
    'F': ["+######+",
          ".##...+.",
          ".##.....",
          ".#####+.",
          ".##..+..",
          ".##.....",
          ".##.....",
          "+##+...."],
    'T': ["+#######+.",
          "#+.##..+#.",
          "...##.....",
          "...##.....",
          "...##.....",
          "...##.....",
          "...##.....",
          "..+##+...."],
}
_S4 = [".###", "#...", "#...", ".##.", "...#", "...#", "###."]
_U4 = ["#..#", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."]
_H4 = ["#..#", "#..#", "#..#", "####", "#..#", "#..#", "#..#"]
_I1 = ["#"] * 7
# 鮨 -> SU / SHI on two lines, plain 4x7 capitals in the board's own ink (13 wide, 15 tall)
SUSHI = (['..' + a + '.' + b + '..' for a, b in zip(_S4, _U4)] + ['.' * 13] +
         ['.' + a + '.' + b + '.' + c + '.' for a, b, c in zip(_S4, _H4, _I1)])


def stack(px, text, x0, x1, y0, y1, ink, soft, gap):
    """letters under one another, centred in the cloth x0..x1 and in rows y0..y1 (inclusive)"""
    total = 8 * len(text) + gap * (len(text) - 1)
    y = y0 + (y1 - y0 + 1 - total) // 2
    for c in text:
        g = BRUSH[c]
        x = x0 + (x1 - x0 + 1 - len(g[0])) // 2
        for dy, row in enumerate(g):
            for dx, ch in enumerate(row):
                if ch == '#':
                    px[y + dy][x + dx] = ink
                elif ch == '+':
                    px[y + dy][x + dx] = soft
        y += 8 + gap


def wipe(px, x0, x1, y0, y1, inks, cloth):
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if px[y][x] in inks:
                px[y][x] = cloth


def find(px, tpl):
    th, tw = len(tpl), len(tpl[0])
    out = []
    for y in range(len(px) - th + 1):
        for x in range(len(px[0]) - tw + 1):
            if px[y][x:x + tw] == tpl[0] and all(px[y + k][x:x + tw] == tpl[k] for k in range(1, th)):
                out.append((x, y))
    return out


# the cloth of the first dango banner (0x82AA1C): columns 240..256, the three kana in rows 153..199
DANGO_BOX = (240, 256, 153, 199)
GIFT_BOX = (139, 155, 177, 216)
SUSHI_BOX = (241, 253, 36, 52)


def _dango_tpl(rom):
    """the first kana of the first banner: every banner has it, whatever hangs next to the cloth"""
    p = pages.Pic(rom, 0x82AA1C)
    return [p.px[y][243:254] for y in range(155, 167)]


def dango(rom, off, tpl, count):
    p = pages.Pic(rom, off)
    x0, x1, y0, y1 = DANGO_BOX
    hits = find(p.px, tpl)
    assert len(hits) == count, (hex(off), hits)
    for hx, hy in hits:
        hx, hy = hx - 3, hy - 2                      # template corner -> cloth corner
        wipe(p.px, hx, hx + x1 - x0, hy, hy + y1 - y0, (1, 3, 0xB), 8)
        stack(p.px, 'DANGO', hx, hx + x1 - x0, hy, hy + y1 - y0, 1, 0xB, 1)
    return p


def gift(rom):
    p = pages.Pic(rom, 0x8B5FC0)
    x0, x1, y0, y1 = GIFT_BOX
    wipe(p.px, x0, x1, y0, y1, (1, 3, 0xD), 8)
    stack(p.px, 'GIFT', x0, x1, y0, y1, 1, 0xD, 2)
    return p


def sushi(rom, off, dx=0, dy=0):
    p = pages.Pic(rom, off)
    x0, x1, y0, y1 = (SUSHI_BOX[0] + dx, SUSHI_BOX[1] + dx, SUSHI_BOX[2] + dy, SUSHI_BOX[3] + dy)
    wipe(p.px, x0, x1, y0, y1, (8, 0xD), 1)
    ax = x0 + (x1 - x0 + 1 - len(SUSHI[0])) // 2
    ay = y0 + (y1 - y0 + 1 - len(SUSHI)) // 2
    for r, row in enumerate(SUSHI):
        for c, ch in enumerate(row):
            if ch == '#':
                p.px[ay + r][ax + c] = 0xD
            elif ch == '+':
                p.px[ay + r][ax + c] = 8
    return p


def edits(rom):
    tpl = _dango_tpl(rom)
    return [
        ('dango_1', dango(rom, 0x82AA1C, tpl, 1)),
        ('dango_2', dango(rom, 0x82CEF0, tpl, 2)),
        ('gift', gift(rom)),
        ('sushi_1', sushi(rom, 0x8F36D8)),
        ('sushi_2', sushi(rom, 0x8F609C, -7, 173)),
    ]


def patch(rom):
    out = {}
    for name, p in edits(rom):
        out[name] = p.patch(rom)
    return out


def preview(outdir=None):
    from PIL import Image
    rom = bytearray(open(os.path.join(HERE, '..', 'rom', 'original.z64'), 'rb').read())
    outdir = outdir or os.path.join(HERE, '..', 'build', 'shopart')
    os.makedirs(outdir, exist_ok=True)
    crops = {'dango_1': (226, 140, 270, 220), 'dango_2': None, 'gift': (126, 166, 170, 240),
             'sushi_1': (226, 26, 270, 60), 'sushi_2': (219, 199, 263, 233)}
    for name, p in edits(rom):
        o = pages.Pic(rom, p.off)
        a, b = o.rgb(), p.rgb()
        box = crops[name]
        if box is None:
            diff = [(x, y) for y in range(p.h) for x in range(p.w) if o.px[y][x] != p.px[y][x]]
            box = (min(x for x, _ in diff) - 8, min(y for _, y in diff) - 8,
                   max(x for x, _ in diff) + 9, max(y for _, y in diff) + 9)
        a, b = a.crop(box), b.crop(box)
        sh = Image.new('RGB', (a.width * 2 + 4, a.height), (40, 40, 40))
        sh.paste(a, (0, 0)); sh.paste(b, (a.width + 4, 0))
        sh = sh.resize((sh.width * 5, sh.height * 5), Image.NEAREST)
        sh.save(os.path.join(outdir, name + '.png'))
        print(name, 'stream', len(p.stream()), 'of', p.clen)


if __name__ == '__main__':
    preview()
