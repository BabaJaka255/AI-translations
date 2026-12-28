# The Fishing Note marks captures at or above the species threshold (81:D35F).
# BG tiles $3E8..$3EB and $3F8..$3FB. Preserve the cart's red border and palette.
from gear_placeholders import rd, wr
from lzss import decompress, lo, replace_tail

SRC = (0x20, 0x9B9E)
OFFSET = 0x3D00
LETTERING = (
    "#####   ####   ####   ##",
    "##  ##   ##   ##  ##  ##",
    "##  ##   ##   ##      ##",
    "##  ##   ##   ##      ##",
    "#####    ##   ## ###  ##",
    "##  ##   ##   ##  ##  ##",
    "##  ##   ##   ##  ##  ##",
    "##  ##   ##   ##  ##    ",
    "##  ##   ##   ##  ##  ##",
    "#####   ####   ####   ##",
)


def redraw(data):
    assert all(len(row) == 24 for row in LETTERING)
    for ty in range(2):
        for tx in range(4):
            offset = OFFSET + ty * 512 + tx * 32
            tile = rd(data, offset)
            for y, line in enumerate(tile):
                for x, color in enumerate(line):
                    assert color in (9, 12)
                    i, j = 8 * ty + y, 8 * tx + x
                    if 1 <= i <= 14 and 3 <= j <= 28:
                        ink = 3 <= i < 13 and 4 <= j < 28 and LETTERING[i-3][j-4] == '#'
                        line[x] = 12 if ink else 9
            wr(data, offset, tile)


def apply(rom, orig):
    start = lo(*SRC)
    before, size = decompress(orig, start)
    assert len(before) == 0x4000 and size == 11873
    assert orig[0xD35F:0xD366] == bytes.fromhex('a9e80b8f44a87f')
    data = bytearray(before)
    redraw(data)
    blob = replace_tail(orig, start, data, OFFSET)
    rom[start:start+len(blob)] = blob
