"""Recover the original CD quest checks and five-digit EXP thresholds.

The two battle overlays use different addresses for accumulated EXP. The
second is an older copy, so guard both the routine and its data before writing.
"""
from asm6280 import asm

# sector, start of comparison, total EXP, threshold table, padding
LEVELS = ((22, 0x9CB9, 0x27F5, 0x9D67, 0xFF),
          (30, 0x9B9A, 0x27C0, 0x9C4A, 0xFF),
          (990, 0x9AAD, 0x27F5, 0x9B5B, 0))
ROW = 0x9FD0

# 5 <= max HP <= 110. Four times the zero-based index needs nine bits.
# Add the fifth copy, then the table address. Keep all carries.
ADDRESS = """
    lda $27db
    sec
    sbc #5
    sta $00
    stz $01
    asl
    asl
    rol $01
    clc
    adc $00
    bcc addbase
    inc $01
addbase:
    clc
    adc #LO
    sta $00
    lda $01
    adc #HI
    sta $01
    rts
"""
COMPARE = """
    lda $00
    pha
    lda $01
    pha
    jsr ROW
    cly
digit:
    lda EXP,y
    cmp ($00),y
    bne done
    iny
    cpy #5
    bcc digit
done:                       ; carry set iff EXP >= threshold
    pla
    sta $01
    pla
    sta $00
    bcc RETURN
    bra CHECK_CAP
"""


def apply(t):
    # The full-creel notice must not bypass the three quest tests at $81E2.
    assert t.read(990, 0x1CC, 6) == bytes.fromhex('20 d0 82 4c 06 82')
    assert t.read(990, 0x1E2, 5) == bytes.fromhex('20 60 a0 e0 02')
    t.write(990, 0x1CF, asm('jmp $81e2', 0x81CF))
    for sector, pc, total, table, fill in LEVELS:
        check = pc + 34
        old = bytes.fromhex('c2 ad db 27 38 e9 05 85 00 0a 0a 18 65 00 aa b9')
        old += total.to_bytes(2, 'little') + b'\xdd' + table.to_bytes(2, 'little')
        old += bytes.fromhex('90 1b f0 03 4c') + check.to_bytes(2, 'little') + bytes.fromhex('e8 c8 c0 05 90 ed')
        assert t.read(sector + 3, pc & 2047, 34) == old
        assert t.read(sector + 3, check & 2047, 7) == bytes.fromhex('ad db 27 c9 6e b0 09')
        helper = asm(ADDRESS, ROW, dict(LO=table & 255, HI=table >> 8))
        assert ROW + len(helper) <= 0xA000
        assert t.read(sector + 3, ROW & 2047, len(helper)) == bytes([fill]) * len(helper)
        routine = asm(COMPARE, pc, dict(ROW=ROW, EXP=total, RETURN=pc + 50, CHECK_CAP=check))
        assert len(routine) <= 34
        t.write(sector, ROW - 0x8000, helper)
        t.write(sector, pc - 0x8000, routine.ljust(34, b'\xea'))
