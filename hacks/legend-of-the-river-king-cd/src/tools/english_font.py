"""Resident dialogue font and title overlay menu font for the original 64 KiB CD-ROM².

The $B732 intro now lives in the tail of the already-loaded house overlay.
This gives us room for two ASCII pointer tables and the first font block.
The smaller tile writer frees the second block. No bank switching while drawing.
"""
from pathlib import Path
from asm6280 import asm

FONT = Path(__file__).resolve().parents[1] / 'data' / 'font_en.bin'
INTRO = ((0xB732, 0xB598), (0xB7F2, 0xB5A3), (0xB88E, 0xB5AE))
HOUSE = 106
OPENING = 0x7ED2                 # MPR3 during the intro, MPR4 ($9ED2) during the ending
INTRO_SIZE = 100
FIRST, LAST = 32, 122
COUNT = LAST - FIRST + 1
LOW, HIGH = 0xB732, 0xB732 + COUNT
TILES = 0xBCA7
END = 0xBFBC
MENU_FONT = 0x9010              # sector 36, after 11 bytes of title code
MENU_SLOTS = 112            # 224 tiles at $7000..$7DFF, below battle tiles

DRAW = """
glyph:
    lda $f9
    bmi system
    lda $f8
    clx
    jsr half
    lda $f9
    ldx #1
half:
    tay
    lda LOW-32,y
    sta $fa
    lda HIGH-32,y
    sta $fb
    stz $c12e,x
    stz $c130,x
    cly
copyrow:
    lda ($fa),y
    sta $c132,x
    inx
    inx
    iny
    cpy #14
    bne copyrow
    rts
system:                     ; full-width digits still use the card font
    lda #$2e
    sta $fa
    lda #$c1
    sta $fb
    stz $ff
    jmp $e060

fish:
    lda ($1c),y            ; low byte of the catch-name marker
    cmp #$d2
    bne outcome
    cmp $26d0              ; landed a measured fish
    bne outcome
    jmp $c2cc              ; finish the name, then print Landed! and length together
outcome:
    jsr $c578              ; original hook loss, escape and bonus catch strings
suffix:                    ; $1c + Y now points to plain text after the name
    phy
    ldx $45
measure:
    lda ($1c),y
    beq fits
    iny
    iny
    inx
    cpx #13
    bcc measure
    ply
    lda $90
    and #1
    sta $3c                ; don't stop in the middle of a two-line animal name + verb
    lda #12
    sta $45
    jmp $c2a1              ; take the normal end-of-line path before the suffix
fits:
    ply
    jmp $c280
"""

MENU = """
    php
    sei
    stz $f7
    stz !$0000
    stz !$0002
    lda #$70
    sta !$0003
    lda #$02
    sta $f7
    sta !$0000
    lda #FONT_LO
    sta $fa
    lda #FONT_HI
    sta $fb
    ldx #TILES
tile:
    cly
planes01:
    lda ($fa),y
    sta !$0002
    sta !$0003
    iny
    cpy #$08
    bne planes01
    cly
planes23:
    lda #$ff
    sta !$0002
    lda ($fa),y
    sta !$0003
    iny
    cpy #$08
    bne planes23
    clc
    lda $fa
    adc #$08
    sta $fa
    bcc no_carry
    inc $fb
no_carry:
    dex
    bne tile
    plp
    rts
"""


def move_intro(t, addr, data):
    """Move one message, keeping the game's three separate print calls."""
    i = [p for p, _ in INTRO].index(addr)
    call = INTRO[i][1]
    ptr = OPENING + i * INTRO_SIZE
    assert len(data) <= INTRO_SIZE, (hex(addr), len(data), INTRO_SIZE)
    assert t.read(HOUSE + 3, ptr & 2047, INTRO_SIZE) == bytes(INTRO_SIZE)
    t.write(HOUSE, ptr - 0x6000, data)
    def load(p):
        return bytes([0xa9, p >> 8, 0x85, 0x13, 0xa9, p & 255, 0x85, 0x12])
    t.write_main(call, load(ptr), expect=load(addr))


def install(t, writer, chars):
    font = FONT.read_bytes()
    code = asm(writer + DRAW, TILES, dict(LOW=LOW, HIGH=HIGH))
    symbols = asm.syms
    # Both insertions are at the very start of a line. Only the following
    # plain text varies in width. Never let the last word straddle the edge.
    t.write_main(0xC20C, asm('jmp %d' % symbols['fish'], 0xC20C),
                 expect=bytes.fromhex('2078c54c80c2'))
    t.write_main(0xC269, asm('jmp %d' % symbols['suffix'], 0xC269),
                 expect=bytes.fromhex('4c80c2'))
    stub = asm('jsr %d\n bra $bbf3' % symbols['glyph'], 0xBBE4)
    t.write_main(0xBBE4, stub.ljust(15, b'\xea'), expect=bytes.fromhex('a92e85faa9c185fba90085ff2060e0'))
    t.write_main(TILES, code, expect=bytes.fromhex('a90085f78d0000'))

    # Every glyph has two empty rows at the top. Store the remaining 14 unchanged.
    slots = [p for lo, hi in ((HIGH + COUNT, 0xB91C), (TILES + len(code), END))
             for p in range(lo, hi - 13, 14)]
    chars = sorted(set(chars) | {32})
    if len(chars) > len(slots):
        raise ValueError(f'{len(chars)} glyphs, room for {len(slots)}')
    ptr = [slots[0]] * COUNT
    for c, p in zip(chars, slots):
        if not FIRST <= c <= LAST:
            raise ValueError(f'unprintable dialogue byte {c:#x}')
        rows = font[(c - FIRST)*16:(c - FIRST + 1)*16]
        assert len(rows) == 16 and rows[:2] == b'\0\0'
        ptr[c - FIRST] = p
        t.write_main(p, rows[2:])
    t.write_main(LOW, bytes(p & 255 for p in ptr))
    t.write_main(HIGH, bytes(p >> 8 for p in ptr))
    for p in slots[len(chars):]:
        t.write_main(p, bytes(14))
    print('resident glyphs', len(chars), 'of', len(slots))


# At the inn and the fish buyer a 10x6 prompt was drawn over the 12x9
# command window, leaving "Items" visible as an apparent third option.
# Restore the right background from VRAM just as the close routine does
# at $B03C, then draw Yes/No. Only these two calls use this wrapper.
QUESTION = 0xDFE0              # padding beyond the last area name
PROMPT = """
    stz $02
    lda #$59
    sta $03
    lda $7d
    sta $04
    lda $7e
    sta $05
    ldx #6
    ldy #9
    jsr $b079
    jmp $d656
"""


def install_menu(t, pixels):
    assert len(pixels) == MENU_SLOTS * 16
    # A failed BRAM read can copy the area byte before reporting a bad
    # checksum. A nonzero area makes $C173 restart the glyph buffer at
    # $2200 for each row. Line two then overwrites line one. Restore the
    # title-screen area in scratch RAM on the error path only.
    assert t.read(34, 0x1BD, 7) == bytes.fromhex('62853aa9008518')
    clear = asm('stz $3a\n stz $27e5\n stz $18', 0x81BD)
    assert len(clear) == 7
    t.write(34, 0x1BD, clear)
    code = asm(PROMPT, QUESTION)
    assert QUESTION + len(code) <= 0xE000
    t.write_main(QUESTION, code, expect=bytes(len(code)))
    for addr in (0x80DE, 0x8398):
        assert t.read(18, addr - 0x8000, 3) == bytes.fromhex('20ffa0')
        t.write(18, addr - 0x8000, asm('jsr %d' % QUESTION, addr))
    # All three callers load $8000 from sector 34. Include the third sector
    # of the same bank at boot, when reloading the title and leaving Guide.
    for addr in (0xA2EF, 0xB216, 0xB5F8):
        t.write_main(addr, b'\xa9\x03', expect=bytes.fromhex('a90285f82093ba'))
    addr = 0x8403
    code = asm(MENU, addr, dict(FONT_LO=MENU_FONT & 255, FONT_HI=MENU_FONT >> 8, TILES=MENU_SLOTS * 2))
    assert len(code) <= 128
    assert t.read(36, MENU_FONT - 0x9000, len(pixels)) == bytes(len(pixels))
    t.write(36, MENU_FONT - 0x9000, pixels)
    t.write(34, addr - 0x8000, code.ljust(128, b'\0'))
    t.write(34, 0x37D, asm('jsr $8403\n jmp $83c9', 0x837D))
