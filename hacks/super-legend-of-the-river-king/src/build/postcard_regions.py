"""Restore the regional part of the nine two-part postcard addresses.

The sender and recipient each have sixteen 8-pixel cells for town names.
Use the blank cells to the right of the postal codes for the district.
Do not touch the postal icon, stamps, postmark or any saved address data.
"""
import struct
from lzss import lo

BANK = 0x34
FONT = 0x9400
TABLE = 0x9C00
# Original order from $81:F90C, including the doctor's return address.
ORDER = (290, 291, 292, 293, 294, 295, 290, 529, 532, 535)
IDS = frozenset(ORDER)
WIDTH = 13


def parts(address):
    lines = address.split('\n')
    if (len(lines) != 2 or not all(t.strip() for t in lines)
            or len(lines[0]) > WIDTH or len(lines[1]) > 16):
        raise ValueError(f'Postcard needs a region (1..13) and town (1..16): {address!r}')
    return lines


def letters(en):
    chars = sorted(set(' ' + ''.join(parts(en[i])[0] for i in IDS)))
    if len(chars) > 64:
        raise ValueError('Postcard regions can use 64 distinct characters in total')
    return chars


def apply(rom, orig, glyph, en):
    assert struct.unpack_from('<10H', orig, 0xF90C) == tuple(i*2 for i in ORDER)

    def store(addr, data):
        off = lo(BANK, addr)
        assert rom[off:off+len(data)] == b'\xff' * len(data)
        rom[off:off+len(data)] = data
        return bytes((0x22, addr & 255, addr >> 8, BANK))

    # BG3 tiles $C0..$13F are unused on both address screens. The editor
    # has its own tilemaps. Match the two bitplanes of the original towns.
    chars = letters(en)
    font = bytearray(0x800)
    for k, ch in enumerate(chars):
        for y, bits in enumerate(glyph(ch)):
            p = (k + 64*(y//8))*16 + (y%8)*2
            font[p:p+2] = bytes((0xff, bits))
    store(FONT, font)
    table = bytearray()
    for i in ORDER:
        label = parts(en[i])[0].ljust(16)
        table.extend(struct.pack('<16H', *(0xc0 + chars.index(c) for c in label)))
    store(TABLE, table)

    def copy(at):
        # A = one-based address index. Map the strip into the two WRAM
        # tile rows. The callers replace X, Y and the $0A pointer next.
        def put(pos):
            return bytes((0x9f, pos & 255, pos >> 8, 0x7f))  # STA long,X
        body = (bytes.fromhex('b7 0a') + put(at) + bytes.fromhex('18 69 40 00')
                + put(at+64) + bytes.fromhex('e8 e8 c8 c8 e0 1a 00'))
        return (bytes.fromhex(
            '48 3a 0a 0a 0a 0a 0a 18 69 00 9c 85 0a '  # $9C00 + (A - 1)*32
            'a9 34 00 85 0c a2 00 00 a0 00 00')
            + body + bytes((0x90, 254-len(body), 0x68, 0x6b)))

    def hook(site, old, dest):
        assert orig[site:site+len(dest)] == bytes.fromhex(old)
        rom[site:site+len(dest)] = dest

    # Load the small alphabet once while blanked, before drawing the sender.
    sender = bytes.fromhex(
        'a9 00 26 85 46 a9 00 94 85 42 a9 34 00 85 44 '
        'a9 00 08 85 3e 22 52 da 00 af 86 2b 7f')
    hook(0xE597, 'af862b7f', store(0x9E00, sender + copy(0xABA2)))
    hook(0xE0DA, 'af8a2b7f', store(0x9E60, bytes.fromhex('af8a2b7f') + copy(0xA914)))
    # The posting animation writes the recipient address a pair of tiles
    # at a time. Include the region in its existing postal-code pass.
    hook(0xF4CA, '8f8a2b7f', store(0x9EA0, bytes.fromhex('8f8a2b7f') + copy(0xA914)))
    # The animation uses two independent tile-copy loops. Without the
    # second change the sender region appears only on the delivered card.
    for site in (0xF5E3, 0xF68B):
        hook(site, 'a90a008516', bytes.fromhex('a926008516'))

    # The last stroke of the short recipient name parks the pencil
    # one line high, covering the middle of longer town names. Drop it
    # beside the name before the game's normal wait-for-input routine.
    park = bytes.fromhex(
        '9c 3e 13 a9 40 00 8d 40 13 22 1a da 00 5c 8a da 00')
    hook(0xE739, '228ada00', store(0x9F00, park))

    # The sender name was uploaded and mapped in two 8-tile halves, which
    # cut off "Moon Bear" after the A. There are 16 tiles per row available
    # from $3000/$3080, with eight empty cells after the old row in the map.
    from lzss import compress, decompress
    tilemap = bytearray(decompress(orig, lo(0x21, 0xB06F))[0])
    assert len(tilemap) == 0x800
    for row, tile in ((18, 0x200), (19, 0x210)):
        offset = (row*32 + 13)*2
        assert struct.unpack_from('<16H', tilemap, offset) == tuple(range(tile, tile+8)) + (0,)*8
        struct.pack_into('<16H', tilemap, offset, *range(tile, tile+16))
    block = compress(bytes(tilemap))
    assert decompress(block, 0) == (bytes(tilemap), len(block))
    assert len(block) <= 0x800  # contest tilemaps start at $34:A800
    store(0xA000, block)
    hook(0xE57F, 'a96fb0853ea921008540', bytes.fromhex('a900a0853ea934008540'))
    for site in (0xE678, 0xE690):
        hook(site, 'a98000853e', bytes.fromhex('a90001853e'))
