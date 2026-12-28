"""Catch result window on the sky/water screen, $81:8F24.

The original box shared the swinging fish's coordinates. Long English
names and the hook/lure messages were obscured by the line and the fish.
The game's separate two-row text buffer and built-in arrow are unchanged.
"""
import struct

from lzss import compress, decompress, lo

SRC = (0x21, 0xD97D)
DST = (0x38, 0xE800)
SITE = 0x8F24


def apply(rom, orig):
    old, _ = decompress(orig, lo(*SRC))
    assert len(old) == 32 * 32 * 2
    words = list(struct.unpack('<1024H', old))
    # BG mode $09 gives priority BG3 the front layer. Palette 3 already
    # contains navy and white on this screen. The sky uses palette 0.
    assert orig[0x8F61:0x8F66] == bytes.fromhex('a9098d0521')
    assert orig[0x373D6:0x373DC] == bytes.fromhex('621c0010ff7f')
    assert all((word != 0x100) == (2 <= i//32 < 8 and 3 <= i%32 < 29)
               for i, word in enumerate(words))
    for row in range(2, 8):
        for col in range(3, 29):
            pos = 32*row + col
            words[pos + 18*32] = words[pos] | 0x2C00
            words[pos] = 0x100
    data = struct.pack('<1024H', *words)
    block = compress(data)
    assert decompress(block, 0) == (data, len(block))
    off = lo(*DST)
    assert off + len(block) <= lo(0x38, 0xF000)
    assert set(rom[off:off+len(block)]) == {0xFF}
    rom[off:off+len(block)] = block
    assert orig[SITE:SITE+10] == bytes.fromhex('a97dd9853ea921008540')
    struct.pack_into('<H', rom, SITE+1, DST[1])
    rom[SITE+6] = DST[0]

    # The 128-pixel fish would otherwise cover the bottom of the screen.
    # $81:9640 draws the catch and line. Transform only the two copies of Y
    # passed to those draw routines. Never touch $1EA3, which also controls
    # the keep/release thresholds at $81:85B9. Ease the lift as Y approaches
    # zero so the line remains connected without wrapping.
    def install(addr, data):
        pos = lo(0x38, addr)
        assert pos >= off + len(block) and addr + len(data) <= 0xF000
        assert rom[pos:pos+len(data)] == b'\xff' * len(data)
        rom[pos:pos+len(data)] = data
        return bytes((0x22, addr & 255, addr >> 8, 0x38))

    y = install(0xEA00, bytes.fromhex(
        'ad ec 11 c9 29 00 ad a3 1e '  # CMP maximum length to 41, LDA actor Y
        '90 1f c9 48 00 90 05 '        # small fish unchanged, Y < 72 halves
        'e9 24 00 80 01 4a '           # otherwise SBC #36 (carry set)
        '85 08 ad ec 11 c9 47 00 '     # large fish (max >70): lift one more quarter
        'a5 08 90 08 4a 4a 49 ff ff '
        '38 65 08 85 08 6b'))          # y - floor(y/4) / STA $08 / RTL
    for site in (0x9686, 0x96EA):
        assert orig[site:site+5] == bytes.fromhex('ada31e8508')
        rom[site:site+5] = y + b'\xea'

    # Hide BG3 only for the brief drop and splash. $81:9330 restores it
    # with the original release message. Preserve the drop's starting Y.
    assert orig[0x928A:0x9290] == bytes.fromhex('a950008da31e')
    assert orig[0x92D1:0x92D7] == bytes.fromhex('a917008d2c21')
    assert orig[0x9330:0x9336] == bytes.fromhex('a916008d2c21')
    splash = install(0xEA40, bytes.fromhex(
        'e2 20 a9 12 8d 2c 21 c2 20 '  # SEP / LDA / STA $212C / REP
        'a9 50 00 8d a3 1e 6b'))
    rom[0x928A:0x9290] = splash + b'\xea\xea'
    rom[0x92D2] = 0x13
