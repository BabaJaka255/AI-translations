"""Keep the native sort and units. Give English names and event titles room.

The six boards share two tilemaps. The original reuses the second glyph
of 順位 after each place, which in English printed '1nk', '2nk', etc.
The name DMA also used to stop after eight English letters.
"""
import struct

from lzss import lo, compress, decompress
from note_headings import strip

BANK = 0x34
MAPS = {0x21AE1E: 0xA800, 0x21BE1C: 0xAC00}
TITLES = tuple(0xB000 + i * 0x300 for i in range(6))


def board(data):
    result = bytearray(data)
    assert len(result) == 0x800

    def put(x, y, tile, n):
        struct.pack_into(f'<{n}H', result, y*64 + x*2, *range(tile, tile+n))

    for half in range(2):
        # BG3 tiles $180..$1AB = one centered strip. Rank/Name/Best
        # are still rendered on the fly by the existing text routine.
        put(5, 7+half, 0x180+22*half, 22)
        for y in range(9+half, 23, 2):
            result[y*64+10:y*64+54] = bytes(44)
        for i, x in enumerate((5, 10, 22)):
            put(x, 9+half, 0x160+4*i+16*half, 4)
        for row in range(6):
            y = 11 + 2*row + half
            result[y*64+14:y*64+16] = data[y*64+14:y*64+16]  # place
            put(10, y, 0x80+32*row+16*half, 11)
            result[y*64+50:y*64+54] = data[y*64+46:y*64+50]  # cm or count
    return bytes(result)


def apply(rom, orig, en):
    def store(address, data):
        p = lo(BANK, address)
        assert rom[p:p+len(data)] == b'\xff' * len(data)
        rom[p:p+len(data)] = data

    def edit(p, before, after):
        before, after = bytes.fromhex(before), bytes.fromhex(after)
        assert len(before) == len(after) and rom[p:p+len(before)] == before, hex(p)
        rom[p:p+len(after)] = after

    for old, new in MAPS.items():
        data = board(decompress(orig, lo(old >> 16, old))[0])
        packed = compress(data)
        assert len(packed) <= 0x400 and decompress(packed, 0)[0] == data
        store(new, packed)
    for i, addr in enumerate(TITLES):
        store(addr, strip(en[282+i], 176))
        p = 0xDE09 + 4*i
        old = struct.unpack_from('<I', orig, p)[0]
        struct.pack_into('<I', rom, p, BANK << 16 | MAPS[old])
    store(0xC200, struct.pack('<6H', *TITLES))
    store(0xC300, b'\xff\x00' * 88)    # empty entries, both halves

    # Preserve the area index in X. Replace only the old title render
    # and DMA, then fall through the unchanged column-heading renderer.
    assert orig[0xD8CF:0xD8D9] == bytes.fromhex('ad5a083a0aaabffddd01')
    code = bytes.fromhex(
        'bf 00 c2 34 85 42 a9 34 00 85 44 '
        'a9 00 2c 85 46 a9 c0 02 85 3e 22 52 da 00 4c 08 d9')
    rom[0xD8D5:0xD8D5+len(code)] = code

    # 16 tile slots per half in word-addressed VRAM $2400..$29FF.
    # Sixth row displays sixth place or the current player's lower rank.
    assert struct.unpack_from('<9H', orig, 0xDD7F) == (
        0x2C00, 0x2C40, 0x2D00, 0x2D40, 0x2E00, *([0x2E40]*4))
    struct.pack_into('<9H', rom, 0xDD7F, *(0x2400+min(i, 5)*0x100 for i in range(9)))
    edit(0xDBD2, 'a9 80 f0 85 42 a9 7f 00', 'a9 00 c3 85 42 a9 34 00')
    edit(0xDBED, 'a9 80 f1 85 42 a9 7f 00', 'a9 00 c3 85 42 a9 34 00')
    for p in (0xDBDC, 0xDBF7, 0xDC14, 0xDC2F):
        edit(p, 'a9 80 00', 'a9 b0 00')

    # Move all three digits two columns right, including both paths
    # through the sixth-row routine. Leave the place digit in column 7.
    for p in (0xDA56, 0xDAA8):
        edit(p, '9f 68 a5 7f', '9f 6c a5 7f')
        edit(p+9, '9f a8 a5 7f', '9f ac a5 7f')
    edit(0xDABC, 'a9 e8 a2', 'a9 ec a2')
    edit(0xDAC6, 'a9 28 a3', 'a9 2c a3')
