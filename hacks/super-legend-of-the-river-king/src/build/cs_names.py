"""Restore the four relationships dropped by the earlier English character select."""
import struct

from lzss import compress, decompress, lo


SRC = (0x21, 0x9674)
DST = (0x38, 0xD000)
SITE = 0xA664
ROLES = ('BRO', 'SIS', 'PA', 'MA')


def role_tiles():
    # A compact role tag leaves eight tiles for the name and one full
    # tile before the portrait, even on the hat's widest frame.
    glyphs = {
        'B': (14, 9, 9, 14, 9, 9, 9, 14),
        'R': (14, 9, 9, 14, 12, 10, 9, 9),
        'O': (2, 5, 5, 5, 5, 5, 5, 2),
        'S': (7, 8, 8, 6, 1, 1, 1, 14),
        'I': (7, 2, 2, 2, 2, 2, 2, 7),
        'P': (14, 9, 9, 14, 8, 8, 8, 8),
        'M': (9, 15, 15, 9, 9, 9, 9, 9),
        'A': (6, 9, 9, 9, 15, 9, 9, 9),
    }
    result = bytearray(b'\xff\x00'*256)
    for i, word in enumerate(ROLES):
        for row in range(3, 13):
            mask = 0xFFFE  # retain a clear pixel before even a wide W
            if 4 <= row <= 11:
                x = 1 if len(word) == 3 else 3
                for c in word:
                    width = 3 if c in 'IO' else 4
                    mask ^= glyphs[c][row-4] << (16-x-width)
                    x += width + 1
            p = (row//8)*256 + 32*i + (row%8)*2 + 1
            result[p] = mask >> 8
            result[p+16] = mask & 255
    return result


def panels(orig):
    # The first map has HP / Yen / EXP. The second has age and New Game.
    data = bytearray(decompress(orig, lo(*SRC))[0])
    assert len(data) == 4096

    def get(i):
        return struct.unpack_from('<H', data, 2*i)[0]

    def put(i, tile):
        struct.pack_into('<H', data, 2*i, (get(i) & 0xFC00) | tile)

    for i in range(4):
        top = (2 + (i//2)*11)*32 + (i%2)*16 + 1
        for row in (top, top+1024):
            assert get(row) & 1023 == 0x180+2*i and get(row+2) & 1023 == 0x20
            for half in range(2):
                r = row + half*32
                for col in range(2):
                    put(r+col, 0x1C0 + half*16 + i*2 + col)
                for col in range(2, 10):
                    put(r+col, get(r+col+1) & 1023)
                put(r+10, 0)
        # The localized four-tile label already contains its colon.
        age = top + 1024 + 64
        assert get(age) & 1023 == 0x12C and get(age+4) & 1023 == 0x20
        for half in range(2):
            loc = age+4+32*half
            put(loc, 0)
    return bytes(data)


def apply(rom, orig):
    tilemap = panels(orig)
    blob = compress(tilemap)
    assert decompress(blob, 0) == (tilemap, len(blob))
    o = lo(*DST)
    assert o+len(blob) <= lo(0x38, 0xE300) and set(rom[o:o+len(blob)]) == {255}
    rom[o:o+len(blob)] = blob
    assert orig[SITE:SITE+10] == bytes.fromhex('a9 74 96 85 3e a9 21 00 85 40')
    struct.pack_into('<H', rom, SITE+1, DST[1])
    rom[SITE+6] = DST[0]
    # Replace the render of ID 3 (兄妹父母) only. The original eight
    # tiles per name remain available, including on the resume screen.
    o = lo(0x34, 0xC400)
    assert rom[o:o+512] == b'\xff'*512
    rom[o:o+512] = role_tiles()
    assert orig[0xA409:0xA40F] == bytes.fromhex('a0 06 00 20 ea b6')
    assert orig[0xA452:0xA458] == bytes.fromhex('a0 08 00 20 ea b6')
    code = bytes.fromhex(
        'a9 00 2e 85 46 a9 00 c4 85 42 a9 34 00 85 44 '
        'a9 00 02 85 3e 22 52 da 00 4c 52 a4')
    rom[0xA409:0xA409+len(code)] = code
