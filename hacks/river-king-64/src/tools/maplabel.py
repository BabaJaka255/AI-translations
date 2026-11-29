#!/usr/bin/env python3
"""Fishing Note map labels: hand-drawn 9-row micro lettering + short names.

The overlay routine 0x8020742C (ov1970c0) drew each fish name in an 8x9 katakana font onto the
note's 288 px text layer (0x80363680, 0x90 bytes a row, palette index 2 = tag, 4 = ink).
The engine's map_label() replaces it: it expands the name token, swaps in a short map name when
the full one is too wide (SHORT below) and draws it with this font.  Writes engine/maplabel.h.

Rows 0-6 = capitals/ascenders, x-height rows 2-6, descenders rows 7-8."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

G = {}
def g(ch, *rows, top=0):
    rows = list(rows)
    rows = ['.' * len(rows[0])] * top + rows
    rows += ['.' * len(rows[0])] * (9 - len(rows))
    assert len(rows) == 9 and len({len(r) for r in rows}) == 1, ch
    G[ch] = rows

# capitals
g('A', '.##.', '#..#', '#..#', '####', '#..#', '#..#', '#..#')
g('B', '###.', '#..#', '#..#', '###.', '#..#', '#..#', '###.')
g('C', '.##.', '#..#', '#...', '#...', '#...', '#..#', '.##.')
g('D', '###.', '#..#', '#..#', '#..#', '#..#', '#..#', '###.')
g('E', '####', '#...', '#...', '###.', '#...', '#...', '####')
g('F', '####', '#...', '#...', '###.', '#...', '#...', '#...')
g('G', '.##.', '#..#', '#...', '#.##', '#..#', '#..#', '.###')
g('H', '#..#', '#..#', '#..#', '####', '#..#', '#..#', '#..#')
g('I', '###', '.#.', '.#.', '.#.', '.#.', '.#.', '###')
g('J', '..##', '...#', '...#', '...#', '#..#', '#..#', '.##.')
g('K', '#..#', '#..#', '#.#.', '##..', '#.#.', '#..#', '#..#')
g('L', '#...', '#...', '#...', '#...', '#...', '#...', '####')
g('M', '#...#', '##.##', '#.#.#', '#.#.#', '#...#', '#...#', '#...#')
g('N', '#..#', '##.#', '##.#', '#.##', '#.##', '#..#', '#..#')
g('O', '.##.', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.')
g('P', '###.', '#..#', '#..#', '###.', '#...', '#...', '#...')
g('Q', '.##.', '#..#', '#..#', '#..#', '#..#', '#.#.', '.#.#')
g('R', '###.', '#..#', '#..#', '###.', '#.#.', '#..#', '#..#')
g('S', '.##.', '#..#', '#...', '.##.', '...#', '#..#', '.##.')
g('T', '#####', '..#..', '..#..', '..#..', '..#..', '..#..', '..#..')
g('U', '#..#', '#..#', '#..#', '#..#', '#..#', '#..#', '.##.')
g('V', '#...#', '#...#', '#...#', '.#.#.', '.#.#.', '.#.#.', '..#..')
g('W', '#...#', '#...#', '#...#', '#.#.#', '#.#.#', '##.##', '#...#')
g('X', '#...#', '#...#', '.#.#.', '..#..', '.#.#.', '#...#', '#...#')
g('Y', '#...#', '#...#', '.#.#.', '..#..', '..#..', '..#..', '..#..')
g('Z', '####', '...#', '..#.', '..#.', '.#..', '#...', '####')
# lower case
g('a', '.##.', '...#', '.###', '#..#', '.###', top=2)
g('b', '#...', '#...', '###.', '#..#', '#..#', '#..#', '###.')
g('c', '.##', '#..', '#..', '#..', '.##', top=2)
g('d', '...#', '...#', '.###', '#..#', '#..#', '#..#', '.###')
g('e', '.##.', '#..#', '####', '#...', '.##.', top=2)
g('f', '.##', '#..', '###', '#..', '#..', '#..', '#..')
g('g', '.###', '#..#', '#..#', '#..#', '.###', '...#', '.##.', top=2)
g('h', '#...', '#...', '###.', '#..#', '#..#', '#..#', '#..#')
g('i', '#', '.', '#', '#', '#', '#', '#')
g('j', '.#', '..', '.#', '.#', '.#', '.#', '.#', '.#', '#.')
g('k', '#...', '#...', '#..#', '#.#.', '##..', '#.#.', '#..#')
g('l', '#', '#', '#', '#', '#', '#', '#')
g('m', '####.', '#.#.#', '#.#.#', '#.#.#', '#.#.#', top=2)
g('n', '###.', '#..#', '#..#', '#..#', '#..#', top=2)
g('o', '.##.', '#..#', '#..#', '#..#', '.##.', top=2)
g('p', '###.', '#..#', '#..#', '#..#', '###.', '#...', '#...', top=2)
g('q', '.###', '#..#', '#..#', '#..#', '.###', '...#', '...#', top=2)
g('r', '#.#', '##.', '#..', '#..', '#..', top=2)
g('s', '.##', '#..', '.#.', '..#', '##.', top=2)
g('t', '.#.', '.#.', '###', '.#.', '.#.', '.#.', '..#')
g('u', '#..#', '#..#', '#..#', '#..#', '.###', top=2)
g('v', '#.#', '#.#', '#.#', '#.#', '.#.', top=2)
g('w', '#...#', '#...#', '#.#.#', '#.#.#', '.#.#.', top=2)
g('x', '#.#', '#.#', '.#.', '#.#', '#.#', top=2)
g('y', '#..#', '#..#', '#..#', '#..#', '.###', '...#', '.##.', top=2)
g('z', '####', '...#', '.##.', '#...', '####', top=2)
# punctuation and digits
g('-', '###', top=4)
g('.', '#', top=6)
g("'", '#', '#')
g('0', '.##.', '#..#', '#.##', '#..#', '##.#', '#..#', '.##.')
g('1', '.#', '##', '.#', '.#', '.#', '.#', '.#')
g('2', '.##.', '#..#', '...#', '..#.', '.#..', '#...', '####')
g('3', '###.', '...#', '...#', '.##.', '...#', '...#', '###.')
g('4', '..#.', '.##.', '#.#.', '#.#.', '####', '..#.', '..#.')
g('5', '####', '#...', '###.', '...#', '...#', '#..#', '.##.')
g('6', '.##.', '#...', '###.', '#..#', '#..#', '#..#', '.##.')
g('7', '####', '...#', '..#.', '..#.', '.#..', '.#..', '.#..')
g('8', '.##.', '#..#', '#..#', '.##.', '#..#', '#..#', '.##.')
g('9', '.##.', '#..#', '#..#', '.###', '...#', '...#', '.##.')
SPACE = 3
GAP = 1
MAXW = 64          # list mode puts tags 68 px apart (tag = text + 2)

# map names for fish whose full English name is wider than MAXW
SHORT = {
}

def width(s):
    w = 0
    for i, c in enumerate(s):
        w += SPACE if c == ' ' else len(G[c][0])
        if i < len(s) - 1 and c != ' ' and s[i + 1] != ' ':
            w += GAP
    return w

def fish_names():
    d = json.load(open(os.path.join(ROOT, 'script', 'fish_guide.json')))
    # the guide table at ROM 0xC1538 has 0x28-byte records; the name pointer is the first word
    out = []
    for e in d['entries']:
        if any(r.startswith('word:') and (int(r[5:], 16) - 0xC1538) % 0x28 == 0 for r in e['refs']):
            out.append(e)
    return out

def label_for(en):
    if en.startswith('Big '): en = en[4:]   # the original tag skipped the kanji 大 too
    return SHORT.get(en, en)

def main():
    names = fish_names()
    bad = []
    for e in names:
        s = label_for(e['en'])
        w = width(s)
        if w > MAXW:
            bad.append((w, e['en'], e['jp']))
    if '--check' in sys.argv:
        for e in names: print('%3d %-24s %s' % (width(label_for(e['en'])), e['en'], e['jp']))
    for b in bad: print('TOO WIDE', b)
    write_header()
    return bad

def write_header():
    chars = sorted(G)
    out = ['/* generated by tools/maplabel.py */']
    out.append('static const u8 ML_W[96] = {%s};' % ','.join(
        str(SPACE if c == ' ' else (len(G[c][0]) if c in G else 0)) for c in map(chr, range(32, 128))))
    rows = []
    for c in map(chr, range(32, 128)):
        if c in G:
            bits = []
            for r in G[c]:
                v = 0
                for k, p in enumerate(r):
                    if p == '#': v |= 0x80 >> k
                bits.append('0x%02X' % v)
            rows.append('{%s}' % ','.join(bits))
        else:
            rows.append('{0}')
    out.append('static const u8 ML_G[96][9] = {\n  %s};' % ',\n  '.join(rows))
    # short-name table: full English -> map name (matched on the expanded string)
    out.append('static const char *const ML_SHORT[][2] = {')
    for k, v in SHORT.items():
        out.append('  {"%s", "%s"},' % (k, v))
    out.append('  {0, 0}};')
    open(os.path.join(ROOT, 'engine', 'maplabel.h'), 'w').write('\n'.join(out) + '\n')

if __name__ == '__main__':
    main()


OV19 = 0x8004AD30   # ov1970c0: RAM = ROM + OV19
def patch(rom, sym):
    import struct
    jal = lambda t: 0x0C000000 | ((t >> 2) & 0x3FFFFFF)
    j = lambda t: 0x08000000 | ((t >> 2) & 0x3FFFFFF)
    o = 0x8020742C - OV19
    assert rom[o:o + 4] == bytes.fromhex('27bdffe8'), rom[o:o + 4].hex()
    rom[o:o + 8] = struct.pack('>2I', j(sym['map_label']), 0)
    o = 0x802065C4 - OV19
    assert rom[o:o + 16] == bytes.fromhex('8fc2012c8fc301240043102190430000'), rom[o:o + 16].hex()
    rom[o:o + 16] = struct.pack('>4I', 0x8FC4012C, jal(sym['ml_more']), 0x8FC50124, 0x00401821)
    # fish detail page: the description label is copied as a cell stream (see en_desc)
    o = 0x8020A858 - OV19
    assert struct.unpack('>I', rom[o:o + 4])[0] == jal(0x8003E508)
    rom[o:o + 4] = struct.pack('>I', jal(sym['en_desc']))
    # fish detail page: "Use" line (14 cells free) and the page title (centred by its cell count)
    # bug note (delta 0x7FF22FA0) and animal/plant note (0x7FC617B0) detail pages
    for ram, fn, dl in ((0x8020AFD0, 'en_wide14', OV19), (0x8020B1A0, 'en_wide16', OV19),
                        # 0x8020F2C0 (newspaper fish name) is patched by newsmast.patch_head -> news_name
                        (0x80216628, 'en_desc3', 0x7FF22FA0), (0x80216C18, 'en_wide16', 0x7FF22FA0),
                        (0x801FDE58, 'en_desc8', 0x7FC617B0), (0x801FE2E8, 'en_diet', 0x7FC617B0),
                        (0x801FE438, 'en_wide8', 0x7FC617B0)):
        o = ram - dl
        assert struct.unpack('>I', rom[o:o + 4])[0] == jal(0x8003E508)
        rom[o:o + 4] = struct.pack('>I', jal(sym[fn]))
    # bug note map (overlay 0x2BEE50) and animal/plant note map (0x580640): same tag routine
    INS, ANI = 0x7FF22FA0, 0x7FC617B0
    for ram, dl, fn in ((0x802143EC, INS, 'map_label_i'), (0x801FABBC, ANI, 'map_label')):
        o = ram - dl
        assert rom[o:o + 4] == bytes.fromhex('27bdffe8'), (hex(ram), rom[o:o + 4].hex())
        rom[o:o + 8] = struct.pack('>2I', j(sym[fn]), 0)
    o = 0x802136FC - INS
    assert rom[o:o + 16] == bytes.fromhex('8fc201288fc301240043102190430000'), rom[o:o + 16].hex()
    rom[o:o + 16] = struct.pack('>4I', 0x8FC40128, jal(sym['ml_more_i']), 0x8FC50124, 0x00401821)
