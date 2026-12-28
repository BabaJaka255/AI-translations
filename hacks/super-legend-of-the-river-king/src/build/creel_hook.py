"""Creel window: the fish name is copied from [$06] (bank 5) into $1A29 at $82:A9CA and $82:A9FF without going
through the translation lookup. Replace 'LDA $120A / STA $06 / LDA #5 / STA $08' with a JSL to a helper that
runs the lookup and returns the (possibly relocated) pointer in $06/$08."""
SITES=(0xA9CA,0xA9FF)
OLD=bytes([0xAD,0x0A,0x12,0x85,0x06,0xA9,0x05,0x00,0x85,0x08])
def apply(rom,orig,lo,xl,names,at=0xFD00):
    import fishery
    # Up to 16 letters fit before a three-digit length. For longer names,
    # reuse the fishery's compact forms. Both lookups return $0A/$0C.
    wide=[p for p,name in sorted(names.items()) if len(name)>16]
    code=bytearray.fromhex('da a50a 48 a50c 48 ad0a12')  # save X, pointer, bank
    for i,p in enumerate(wide):
        jump=5*(len(wide)-1-i)+12
        assert jump<128 and p in names and names[p] in fishery.SHORT
        code.extend((0xC9,p&255,p>>8,0xF0,jump))  # CMP #p / BEQ compact
    code.extend((0x85,0x0A,0xA9,5,0,0x85,0x0C,0x20,xl&255,xl>>8,0x80,4))
    code.extend((0x22,fishery.CODE_A&255,fishery.CODE_A>>8,fishery.BANK))
    code.extend(bytes.fromhex('a50a 8506 a50c 8508 68 850c 68 850a fa 6b'))
    assert at+len(code)<=0xFD80 and rom[lo(at):lo(at)+len(code)]==b'\xff'*len(code)
    rom[lo(at):lo(at)+len(code)]=code
    for s in SITES:
        assert orig[lo(s):lo(s)+10]==OLD,hex(s)
        rom[lo(s):lo(s)+10]=bytes([0x22,at&255,at>>8,0x02])+b'\xEA'*6
