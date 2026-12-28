"""Redraw the three town plaques and the small shop flag in each outdoor set.

The first five use a 16 x 32 dango banner. Coast uses a different 8 x 16
seaside pennant. Tile positions below are in BG character order, starting
at byte 0x4400 of VRAM. The actual BG tilemap numbers are 32 higher.
"""
import struct
from lzss import decompress, compress, lo

TABLE = (0x74E, 0x756, 0x75E, 0x766, 0x76E, 0x776)
DST = lo(0x3B, 0x8800)
LIMIT = lo(0x3F, 0x8000)  # next bank holds the short names for the map

# First tile of the inn, vertical stride, background, ink, shadow.
# The fish and tackle shop plaques are two and four tiles to the right.
PLAQUES = (
    (0x21E, 14, 1, 5, 3),
    (0x19D, 10, 11, 15, 13),
    (0x1E4, 12, 11, 15, 13),
    (0x1B4, 10, 11, 15, 13),
    (0x201, 12, 11, 15, 13),
    (0x0A1, 15, 1, 15, 6),
)
# One tile pair per row, then the red cloth, ink and shadow indices.
# At Lake the lettering and its shadow both use index 15. Requiring a
# one-to-one colour mapping here used to skip this banner silently.
DANGO = (
    ((0x21A, 0x21B, 0x228, 0x229, 0x236, 0x237, 0x238, 0x239), 7, 5, 4),
    ((0x164, 0x165, 0x173, 0x174, 0x166, 0x167, 0x175, 0x176), 6, 15, 14),
    ((0x19B, 0x19C, 0x1AA, 0x1AB, 0x1B8, 0x1B9, 0x1C6, 0x1C7), 6, 10, 15),
    ((0x1F6, 0x1F7, 0x203, 0x204, 0x20D, 0x20E, 0x214, 0x215), 6, 15, 15),
    ((0x1E5, 0x1E6, 0x1F3, 0x1F4, 0x1FD, 0x1FE, 0x209, 0x20A), 6, 15, 14),
)
COAST = (0x0AD, 0x0BA)
# Occupied pixels only. This catches misplaced tiles and survives palette changes.
KANA = (0, 0, 0x128, 0x3A8, 0x100, 0x360, 0x220, 0x280, 0x260, 0, 0x180, 0x100,
        0x380, 0x380, 0x680, 0x460, 0, 0x50, 0x750, 0x180, 0, 0, 0x780, 0x3E0)

# 12x12 interior art, '#' = ink
ART={
'inn':[
"            ",
"            ",
"            ",
" # #  # #  #",
" # ## # ## #",
" # ## # ## #",
" # # ## # ##",
" # # ## # ##",
" # #  # #  #",
"            ",
"            ",
"            "],
'fish':[
"            ",
"            ",
"            ",
"     ###    ",
" #  ######  ",
" ########## ",
" ####### ###",
" ########## ",
" #  ######  ",
"     ###    ",
"            ",
"            "],
'tackle':[
"     ###    ",
"     # #    ",
"     ###    ",
"      #     ",
"      #     ",
"      #     ",
" #    #     ",
" ##   #     ",
" #    #     ",
" #   #      ",
"  ###       ",
"            "],
}


def pixels(data, indices, columns=2):
    """Read just the selected 4bpp tiles, left to right, top to bottom."""
    rows = []
    for i in range(0, len(indices), columns):
        for y in range(8):
            row = []
            for index in indices[i:i+columns]:
                p = index * 32 + 2*y
                planes = [data[p+offset] for offset in (0, 1, 16, 17)]
                row.extend(sum(((v >> bit) & 1) << k for k, v in enumerate(planes))
                           for bit in range(7, -1, -1))
            rows.append(row)
    return rows


def write(data, indices, image, columns=2):
    for i, index in enumerate(indices):
        row, col = divmod(i, columns)
        for y in range(8):
            line = image[row*8+y][col*8:col*8+8]
            for plane, offset in enumerate((0, 1, 16, 17)):
                data[index*32+2*y+offset] = sum(((v >> plane) & 1) << (7-x)
                                                for x, v in enumerate(line))


def mask(rows, colors):
    return tuple(sum((v in colors) << (len(row)-1-x) for x, v in enumerate(row))
                 for row in rows)


def plaques(data, area):
    start, stride, bg, ink, shade = PLAQUES[area]
    for i, name in enumerate(('inn', 'fish', 'tackle')):
        top = start + i*2
        tiles = (top, top+1, top+stride, top+stride+1)
        image = pixels(data, tiles)
        art = ART[name]
        # Keep the original carved frame, two pixels on every side.
        for y, row in enumerate(art):
            for x, v in enumerate(row):
                shadow = x and y and art[y-1][x-1] == '#'
                image[2+y][2+x] = ink if v == '#' else shade if shadow else bg
        write(data, tiles, image)


def banner(data, area):
    tiles, base, ink, stick = DANGO[area]
    image = pixels(data, tiles)
    if mask(image, (ink, stick)) != KANA + (0,)*8:
        raise ValueError(f'Unexpected shop lettering in area {area+1}')
    # The skewer follows the curve of the cloth. Keep its highlights, the
    # pole, the hanging edge and the scenery underneath each local variant.
    cloth = {6, 7, 8} if area == 0 else {6, 7}
    for y, row in enumerate(image[:25]):
        for x, value in enumerate(row):
            if value in (ink, stick):
                row[x] = base
        if y < 3:
            continue
        xs = [x for x, v in enumerate(row) if v in cloth]
        center = (min(xs) + max(xs)) // 2
        radius = min(abs(y-mid) for mid in (6, 12, 18))
        half = (2, 2, 1)[radius] if radius < 3 else 0
        for x in range(center-half, center+half+1):
            if row[x] not in cloth:
                raise ValueError(f'Skewer outside cloth in area {area+1}')
            row[x] = ink if half else stick
    write(data, tiles, image)


def pennant(data):
    rows = pixels(data, COAST, 1)
    if mask(rows[5:12], (10, 13)) != (0, 24, 126, 126, 28, 62, 40):
        raise ValueError('Unexpected Coast flag')
    # A small ice crystal. Preserve the white field, blue waves, black
    # border and the surrounding scenery in the same tiles.
    for row, bits in zip(rows[5:12], (0x10, 0x54, 0x38, 0xFE, 0x38, 0x54, 0x10)):
        for x, v in enumerate(row):
            if v != 14:
                row[x] = 13 if bits & (128 >> x) else 15
    write(data, COAST, rows, 1)


def apply(rom, orig):
    pos = DST
    report = []
    for area, entry in enumerate(TABLE):
        addr, bank = struct.unpack_from('<HH', orig, entry)
        data = bytearray(decompress(orig, lo(bank, addr))[0])
        if len(data) != 832*32:
            raise ValueError(f'Unexpected field tileset length in area {area+1}')
        plaques(data, area)
        if area == 5:
            pennant(data)
        else:
            banner(data, area)
        blob = compress(bytes(data))
        end = pos + len(blob)
        if end > LIMIT or rom[pos:end] != b'\xff' * len(blob):
            raise ValueError(f'Field graphics overlap at {pos:#x}')
        if decompress(blob, 0) != (data, len(blob)):
            raise ValueError(f'Field graphics failed LZSS round trip in area {area+1}')
        rom[pos:end] = blob
        struct.pack_into('<HH', rom, entry, 0x8000 | (pos & 0x7FFF), pos >> 15)
        report.append((f'{bank:02X}:{addr:04X}', '3 plaques', 'pennant' if area == 5 else 'dango'))
        pos = end
    return report, hex(pos)
